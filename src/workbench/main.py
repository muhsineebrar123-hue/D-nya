from __future__ import annotations

from collections import OrderedDict, deque
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
import sys
from time import perf_counter
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QAction, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QToolBar,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)
from world_twin.twin_engine.tasks import apply_overrides_patch

API_BASE_URL = os.getenv("BIOTWIN_API_BASE", "http://localhost:8000")
PALETTE_CHOICES = ("viridis", "turbo", "plasma", "magma", "inferno", "cividis", "coolwarm")
PLAYBACK_SPEED_MIN = 0.25
PLAYBACK_SPEED_MAX = 8.0
PLAYBACK_BASE_INTERVAL_MS = 900
LAYER_SLICE_CACHE_LIMIT = 24
PLAYBACK_PREFETCH_RADIUS_DEFAULT = 1
PLAYBACK_PREFETCH_RADIUS_MIN = 0
PLAYBACK_PREFETCH_RADIUS_MAX = 4
PREFETCH_LATENCY_WINDOW = 256
DIAGNOSTICS_REFRESH_INTERVAL_MS = 1500
REPO_ROOT = Path(__file__).resolve().parents[2]
WORKBENCH_FORM_VALUES_PATH = REPO_ROOT / "outputs" / "workbench_form_values.json"
WORKBENCH_REQUIRED_PATH_DEFAULTS = {
    "scenario_path": Path("examples") / "workbench_scenario.json",
    "era5_path": Path("examples") / "workbench_era5.nc",
}
WORKBENCH_PROCESSED_ROOT = REPO_ROOT / "data" / "processed"
WORKBENCH_LANDMASK_GEOJSON_PATH = REPO_ROOT / "examples" / "world_landmask_coarse.geojson"
WORKBENCH_LANDMASK_NATURAL_EARTH_50M_PATH = (
    REPO_ROOT / "examples" / "world_landmask_natural_earth_50m.geojson"
)
EARTH_STYLE_STYLIZED = "stylized"
EARTH_STYLE_DATA_DRIVEN = "data-driven"
EARTH_STYLE_LABEL_TO_ID = {
    "Stylized": EARTH_STYLE_STYLIZED,
    "Data-driven": EARTH_STYLE_DATA_DRIVEN,
}
EARTH_STYLE_ID_TO_LABEL = {
    EARTH_STYLE_STYLIZED: "Stylized",
    EARTH_STYLE_DATA_DRIVEN: "Data-driven",
}
EARTH_ANIMATION_INTERVAL_MS = 70
EARTH_ROTATION_STEP_DEG = 0.18
EARTH_CLOUD_PHASE_STEP = 0.05
EARTH_CLOUD_RADIUS = 1.023
EARTH_CLOUD_OPACITY_MAX = 0.42
EARTH_CLOUD_OPACITY_CAP_MAX = EARTH_CLOUD_OPACITY_MAX * 1.8
CLOUD_SPEED_MIN = 0.0
CLOUD_SPEED_MAX = 4.0
CLOUD_SPEED_DEFAULT = 1.0
CLOUD_INTENSITY_MIN = 0.25
CLOUD_INTENSITY_MAX = 2.0
CLOUD_INTENSITY_DEFAULT = 1.0
DAY_NIGHT_ENABLED_DEFAULT = True
DAY_NIGHT_NIGHT_FLOOR = 0.20
DAY_NIGHT_TWILIGHT_WIDTH = 0.18
DAY_NIGHT_SUN_LON_DEG = -20.0
DAY_NIGHT_SUN_LAT_DEG = 14.0
COASTLINE_ENABLED_DEFAULT = True
COASTLINE_RADIUS = 1.006
COASTLINE_MAX_RING_POINTS = 220


class BioTwinWorkbench(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Dunya Ikizi - Workbench")
        self.resize(1400, 900)

        self.earth_surface_style = EARTH_STYLE_STYLIZED
        self.landmask_polygons_cache: list[list[tuple[float, float]]] | None = None
        self.landmask_polygon_bboxes_cache: list[tuple[float, float, float, float]] | None = None
        self.landmask_source_label: str = "none"
        self.earth_style_combo: QComboBox | None = None
        self.earth_rotate_checkbox: QCheckBox | None = None
        self.earth_cloud_checkbox: QCheckBox | None = None
        self.earth_day_night_checkbox: QCheckBox | None = None
        self.earth_coastline_checkbox: QCheckBox | None = None
        self.cloud_speed_spinbox: QDoubleSpinBox | None = None
        self.cloud_intensity_spinbox: QDoubleSpinBox | None = None
        self.earth_rotate_enabled = True
        self.earth_clouds_enabled = True
        self.earth_day_night_enabled = DAY_NIGHT_ENABLED_DEFAULT
        self.earth_coastline_enabled = COASTLINE_ENABLED_DEFAULT
        self.cloud_speed_multiplier = CLOUD_SPEED_DEFAULT
        self.cloud_intensity_multiplier = CLOUD_INTENSITY_DEFAULT
        self.earth_cloud_phase = 0.0
        self.base_earth_actor: Any | None = None
        self.atmosphere_actor: Any | None = None
        self.cloud_actor: Any | None = None
        self.cloud_mesh: pv.PolyData | None = None
        self.coastline_actor: Any | None = None
        self.coastline_mesh_cache: pv.PolyData | None = None
        self.coastline_mesh_source_label: str = ""

        self.plotter = QtInteractor(self)
        self.setCentralWidget(self.plotter)
        self._setup_viewport()

        self.layer_tree = QTreeWidget()
        self.layer_tree.setHeaderLabels(["Layers"])
        self.layer_tree.itemChanged.connect(self.on_layer_item_changed)
        self.layer_tree.itemClicked.connect(self.on_layer_tree_item_clicked)
        self.layer_tree.itemSelectionChanged.connect(self.on_layer_tree_selection_changed)

        self.toolbox = QListWidget()

        self.properties_scroll = QScrollArea()
        self.properties_scroll.setWidgetResizable(True)
        self.properties_container = QWidget()
        self.properties_scroll.setWidget(self.properties_container)

        self.current_inputs: dict[str, tuple[str, QWidget]] = {}
        self.current_algorithm_id: str | None = None
        self.adaptive_risk_controls: dict[str, QWidget] = {}
        self.adaptive_risk_context_locks: dict[str, QCheckBox] = {}
        self.form_values_path = WORKBENCH_FORM_VALUES_PATH
        self.saved_form_values_by_algo = self._load_saved_form_values()
        self._set_properties_message("Algorithm properties and schema details will appear here.")

        self.jobs_container = QWidget()
        self.jobs_layout = QHBoxLayout(self.jobs_container)
        self.jobs_layout.setContentsMargins(0, 0, 0, 0)
        self.jobs_layout.setSpacing(8)

        self.jobs_left_panel = QWidget()
        self.jobs_left_layout = QVBoxLayout(self.jobs_left_panel)
        self.jobs_left_layout.setContentsMargins(0, 0, 0, 0)
        self.jobs_left_layout.setSpacing(6)

        self.jobs_list = QListWidget()
        self.jobs_list.itemClicked.connect(self.on_job_selected)

        self.cancel_job_btn = QPushButton("Cancel Selected Job")
        self.cancel_job_btn.clicked.connect(self.cancel_selected_job)

        self.jobs_left_layout.addWidget(self.jobs_list, 1)
        self.jobs_left_layout.addWidget(self.cancel_job_btn, 0)

        self.jobs_logs = QTextEdit()
        self.jobs_logs.setReadOnly(True)
        self.jobs_logs.setPlainText("Job logs will appear here.")
        self.diagnostics_text = QTextEdit()
        self.diagnostics_text.setReadOnly(True)
        self.diagnostics_text.setPlainText("Diagnostics will appear here.")
        self.diagnostics_compare_text = QTextEdit()
        self.diagnostics_compare_text.setReadOnly(True)
        self.diagnostics_compare_text.setPlainText("Diagnostics compare report will appear here.")
        self.adaptive_risk_text = QTextEdit()
        self.adaptive_risk_text.setReadOnly(True)
        self.adaptive_risk_text.setPlainText("Adaptive risk screen output will appear here.")

        self.jobs_layout.addWidget(self.jobs_left_panel, 1)
        self.jobs_layout.addWidget(self.jobs_logs, 2)

        self._add_dock("Layer Tree", self.layer_tree, Qt.LeftDockWidgetArea)
        self._add_dock("Processing Toolbox", self.toolbox, Qt.LeftDockWidgetArea)
        self._add_dock("Properties", self.properties_scroll, Qt.RightDockWidgetArea)
        self._add_dock("Diagnostics", self.diagnostics_text, Qt.RightDockWidgetArea)
        self._add_dock("Diagnostics Compare", self.diagnostics_compare_text, Qt.RightDockWidgetArea)
        self._add_dock("Adaptive Risk Screen", self.adaptive_risk_text, Qt.RightDockWidgetArea)
        self._add_dock("Job Manager & Logs", self.jobs_container, Qt.BottomDockWidgetArea)

        self.toolbox.itemClicked.connect(self.on_algorithm_clicked)

        self.job_item_by_id: dict[str, QListWidgetItem] = {}
        self.job_outputs_root: dict[str, str] = {}
        self.job_algo_name: dict[str, str] = {}
        self.job_submitted_params: dict[str, dict[str, Any]] = {}
        self.active_job_ids: set[str] = set()
        self.last_status_by_job: dict[str, str] = {}
        self.last_logs_by_job: dict[str, str] = {}
        self.selected_job_id: str | None = None

        self.layer_item_by_id: dict[str, QTreeWidgetItem] = {}
        self.layer_spec_by_id: dict[str, dict[str, Any]] = {}
        self.layer_state_by_id: dict[str, dict[str, Any]] = {}
        self.layer_limits_by_id: dict[str, tuple[int, int]] = {}
        self.layer_mesh_by_id: dict[str, pv.StructuredGrid] = {}
        self.layer_mesh_key_by_id: dict[str, tuple[int, int]] = {}
        self.layer_slice_cache_by_id: dict[str, OrderedDict[tuple[int, int], pv.StructuredGrid]] = {}
        self.layer_actor_by_id: dict[str, Any] = {}
        self.layer_outputs_root_by_id: dict[str, str] = {}
        self.job_layers_registered: set[str] = set()
        self.selected_layer_id: str | None = None
        self.layer_inspector_widgets: dict[str, Any] = {}
        self.layer_cache_hits = 0
        self.layer_cache_misses = 0
        self.prefetch_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="wb-prefetch")
        self.prefetch_futures_by_key: dict[tuple[str, int, int], Future[pv.StructuredGrid]] = {}
        self.prefetch_started_at_by_key: dict[tuple[str, int, int], float] = {}
        self.prefetch_latency_samples_ms: deque[float] = deque(maxlen=PREFETCH_LATENCY_WINDOW)
        self.prefetch_done_count = 0
        self.prefetch_failed_count = 0

        self.playback_layer_id: str | None = None
        self.playback_timer = QTimer(self)
        self.playback_timer.setInterval(PLAYBACK_BASE_INTERVAL_MS)
        self.playback_timer.timeout.connect(self._tick_layer_playback)

        self.roi_widget_active = False
        self.roi_bounds_xyz: tuple[float, float, float, float, float, float] | None = None
        self.current_roi_payload: dict[str, Any] | None = None
        self._build_toolbar()

        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(2000)
        self.poll_timer.timeout.connect(self.poll_jobs)
        self.poll_timer.start()

        self.prefetch_status_label = QLabel("Prefetch Q:0 D:0 F:0")
        self.statusBar().addPermanentWidget(self.prefetch_status_label)
        self._refresh_prefetch_summary_label()

        self.diagnostics_timer = QTimer(self)
        self.diagnostics_timer.setInterval(DIAGNOSTICS_REFRESH_INTERVAL_MS)
        self.diagnostics_timer.timeout.connect(self._refresh_diagnostics_panel)
        self.diagnostics_timer.start()
        self._refresh_diagnostics_panel()

        self.earth_animation_timer = QTimer(self)
        self.earth_animation_timer.setInterval(EARTH_ANIMATION_INTERVAL_MS)
        self.earth_animation_timer.timeout.connect(self._tick_earth_animation)
        self._sync_earth_animation_timer()

        self.fetch_algorithms()

    def _setup_viewport(self) -> None:
        self._render_earth_base(reset_camera=True)
        self.plotter.set_background("#1c1f24")
        self.plotter.add_axes()

    def _render_earth_base(self, *, reset_camera: bool) -> None:
        sphere = pv.Sphere(radius=1.0, theta_resolution=96, phi_resolution=96)
        if self.earth_surface_style == EARTH_STYLE_DATA_DRIVEN:
            surface_rgb = self._build_data_driven_earth_surface_rgb(sphere)
        else:
            surface_rgb = self._build_stylized_earth_surface_rgb(sphere)
        if self.earth_day_night_enabled:
            surface_rgb = self._apply_day_night_shading(base_rgb=surface_rgb, sphere=sphere)
        sphere.point_data["surface_rgb"] = surface_rgb

        self.base_earth_actor = self.plotter.add_mesh(
            sphere,
            scalars="surface_rgb",
            rgb=True,
            smooth_shading=True,
            specular=0.12,
            specular_power=12.0,
            name="base_earth",
        )
        atmosphere = pv.Sphere(radius=1.04, theta_resolution=96, phi_resolution=96)
        self.atmosphere_actor = self.plotter.add_mesh(
            atmosphere,
            color="#72b7ff",
            opacity=0.14,
            smooth_shading=True,
            specular=0.05,
            name="atmosphere_shell",
        )

        cloud_shell = pv.Sphere(radius=EARTH_CLOUD_RADIUS, theta_resolution=96, phi_resolution=96)
        cloud_alpha = self._build_cloud_alpha(
            cloud_shell,
            phase=self.earth_cloud_phase,
            intensity_scale=self.cloud_intensity_multiplier,
        )
        cloud_shell.point_data["cloud_alpha"] = cloud_alpha
        self.cloud_mesh = cloud_shell
        self.cloud_actor = self.plotter.add_mesh(
            cloud_shell,
            scalars="cloud_alpha",
            cmap="Greys",
            clim=[0.0, self._cloud_opacity_cap()],
            opacity=cloud_alpha,
            smooth_shading=True,
            ambient=0.95,
            diffuse=0.05,
            specular=0.0,
            show_scalar_bar=False,
            name="cloud_shell",
        )

        coastline_mesh = self._build_coastline_mesh()
        if coastline_mesh is not None:
            self.coastline_actor = self.plotter.add_mesh(
                coastline_mesh,
                color="#f3efd7",
                line_width=1.1,
                opacity=0.72,
                lighting=False,
                show_scalar_bar=False,
                name="coastline_overlay",
            )
        else:
            self.coastline_actor = None

        self._apply_cloud_visibility()
        self._apply_coastline_visibility()
        self._sync_earth_animation_timer()
        if reset_camera:
            self.plotter.reset_camera()
        else:
            self.plotter.render()

    @staticmethod
    def _build_cloud_alpha(sphere: pv.PolyData, *, phase: float, intensity_scale: float) -> np.ndarray:
        points = np.asarray(sphere.points, dtype=np.float64)
        if points.size == 0:
            return np.zeros((0,), dtype=np.float32)

        lengths = np.linalg.norm(points, axis=1)
        safe_lengths = np.where(lengths <= 1e-9, 1.0, lengths)
        unit = points / safe_lengths[:, np.newaxis]
        lon = np.arctan2(unit[:, 1], unit[:, 0])
        lat = np.arcsin(np.clip(unit[:, 2], -1.0, 1.0))

        banding = np.sin((lon + (phase * 1.7)) * 3.1)
        swirl = np.cos((lat * 5.3) - (phase * 2.1))
        eddy = np.sin((lon * 7.4) + (lat * 3.6) + (phase * 2.7))
        intensity = 0.46 + (0.22 * banding) + (0.17 * swirl) + (0.15 * eddy)
        mask = np.clip((intensity - 0.40) / 0.34, 0.0, 1.0)
        mask = np.power(mask, 1.8)
        mask = np.clip(mask * max(0.0, float(intensity_scale)), 0.0, 1.0)

        polar_damping = 1.0 - (
            np.clip(np.abs(lat) - np.deg2rad(70.0), 0.0, np.deg2rad(20.0)) / np.deg2rad(20.0) * 0.25
        )
        opacity_cap = EARTH_CLOUD_OPACITY_MAX * np.clip(0.5 + (0.5 * float(intensity_scale)), 0.2, 1.8)
        cloud_alpha = np.clip(mask * polar_damping * opacity_cap, 0.0, opacity_cap)
        return cloud_alpha.astype(np.float32)

    def _cloud_opacity_cap(self) -> float:
        return float(
            np.clip(
                EARTH_CLOUD_OPACITY_MAX * (0.5 + (0.5 * self.cloud_intensity_multiplier)),
                0.08,
                EARTH_CLOUD_OPACITY_CAP_MAX,
            )
        )

    def _refresh_cloud_alpha(self, *, render: bool) -> None:
        if self.cloud_mesh is None:
            return
        cloud_alpha = self._build_cloud_alpha(
            self.cloud_mesh,
            phase=self.earth_cloud_phase,
            intensity_scale=self.cloud_intensity_multiplier,
        )
        self.cloud_mesh.point_data["cloud_alpha"] = cloud_alpha
        self.cloud_mesh.Modified()
        if self.cloud_actor is not None:
            mapper = self.cloud_actor.GetMapper()
            mapper.SetScalarRange(0.0, self._cloud_opacity_cap())
        if render:
            self.plotter.render()

    @staticmethod
    def _apply_day_night_shading(*, base_rgb: np.ndarray, sphere: pv.PolyData) -> np.ndarray:
        points = np.asarray(sphere.points, dtype=np.float64)
        if points.size == 0:
            return base_rgb

        lengths = np.linalg.norm(points, axis=1)
        safe_lengths = np.where(lengths <= 1e-9, 1.0, lengths)
        unit = points / safe_lengths[:, np.newaxis]

        sun_lon = np.deg2rad(DAY_NIGHT_SUN_LON_DEG)
        sun_lat = np.deg2rad(DAY_NIGHT_SUN_LAT_DEG)
        sun_dir = np.array(
            [
                np.cos(sun_lat) * np.cos(sun_lon),
                np.cos(sun_lat) * np.sin(sun_lon),
                np.sin(sun_lat),
            ],
            dtype=np.float64,
        )
        sun_dir /= np.linalg.norm(sun_dir)

        incidence = unit @ sun_dir
        twilight = np.clip((incidence + DAY_NIGHT_TWILIGHT_WIDTH) / (2.0 * DAY_NIGHT_TWILIGHT_WIDTH), 0.0, 1.0)
        lit_strength = DAY_NIGHT_NIGHT_FLOOR + ((1.0 - DAY_NIGHT_NIGHT_FLOOR) * twilight)

        base = np.asarray(base_rgb, dtype=np.float64)
        night_tint = np.array([10.0, 18.0, 34.0], dtype=np.float64)
        shaded = (base * lit_strength[:, np.newaxis]) + ((1.0 - lit_strength)[:, np.newaxis] * night_tint)
        return np.clip(np.rint(shaded), 0.0, 255.0).astype(np.uint8)

    def _build_coastline_mesh(self) -> pv.PolyData | None:
        polygons = self._load_landmask_polygons()
        if not polygons:
            return None
        if self.coastline_mesh_cache is not None and self.coastline_mesh_source_label == self.landmask_source_label:
            return self.coastline_mesh_cache

        points_list: list[tuple[float, float, float]] = []
        lines_data: list[int] = []
        offset = 0
        for ring in polygons:
            sampled = self._decimate_ring(ring)
            if len(sampled) < 3:
                continue
            xyz = self._ring_to_xyz(sampled, radius=COASTLINE_RADIUS)
            if xyz.shape[0] < 3:
                continue
            points_list.extend((float(p[0]), float(p[1]), float(p[2])) for p in xyz)
            count = int(xyz.shape[0])
            lines_data.append(count)
            lines_data.extend(range(offset, offset + count))
            offset += count

        if not points_list or not lines_data:
            self.coastline_mesh_cache = None
            self.coastline_mesh_source_label = self.landmask_source_label
            return None

        mesh = pv.PolyData(np.asarray(points_list, dtype=np.float64))
        mesh.lines = np.asarray(lines_data, dtype=np.int64)
        self.coastline_mesh_cache = mesh
        self.coastline_mesh_source_label = self.landmask_source_label
        return self.coastline_mesh_cache

    @staticmethod
    def _decimate_ring(ring: list[tuple[float, float]]) -> list[tuple[float, float]]:
        if len(ring) <= COASTLINE_MAX_RING_POINTS:
            return ring
        stride = max(1, len(ring) // COASTLINE_MAX_RING_POINTS)
        sampled = ring[::stride]
        if sampled and sampled[0] != sampled[-1]:
            sampled.append(sampled[0])
        return sampled

    @staticmethod
    def _ring_to_xyz(ring: list[tuple[float, float]], *, radius: float) -> np.ndarray:
        lon_lat = np.asarray(ring, dtype=np.float64)
        lon_rad = np.radians(lon_lat[:, 0])
        lat_rad = np.radians(lon_lat[:, 1])
        cos_lat = np.cos(lat_rad)
        x = radius * cos_lat * np.cos(lon_rad)
        y = radius * cos_lat * np.sin(lon_rad)
        z = radius * np.sin(lat_rad)
        return np.column_stack((x, y, z))

    def _apply_cloud_visibility(self) -> None:
        if self.cloud_actor is None:
            return
        self.cloud_actor.SetVisibility(1 if self.earth_clouds_enabled else 0)

    def _apply_coastline_visibility(self) -> None:
        if self.coastline_actor is None:
            return
        self.coastline_actor.SetVisibility(1 if self.earth_coastline_enabled else 0)

    def _sync_earth_animation_timer(self) -> None:
        timer = getattr(self, "earth_animation_timer", None)
        if timer is None:
            return
        cloud_motion_active = self.earth_clouds_enabled and (self.cloud_speed_multiplier > 0.0)
        should_run = bool(self.earth_rotate_enabled or cloud_motion_active)
        if should_run and not timer.isActive():
            timer.start()
        if not should_run and timer.isActive():
            timer.stop()

    def _tick_earth_animation(self) -> None:
        updated = False
        if self.earth_rotate_enabled:
            for actor in (self.base_earth_actor, self.atmosphere_actor, self.cloud_actor, self.coastline_actor):
                if actor is None:
                    continue
                actor.RotateZ(EARTH_ROTATION_STEP_DEG)
                updated = True

        if self.earth_clouds_enabled and self.cloud_mesh is not None and self.cloud_speed_multiplier > 0.0:
            step = EARTH_CLOUD_PHASE_STEP * self.cloud_speed_multiplier
            self.earth_cloud_phase = (self.earth_cloud_phase + step) % (2.0 * np.pi)
            self._refresh_cloud_alpha(render=False)
            updated = True

        if updated:
            self.plotter.render()

    @staticmethod
    def _build_stylized_earth_surface_rgb(sphere: pv.PolyData) -> np.ndarray:
        points = np.asarray(sphere.points, dtype=np.float64)
        if points.size == 0:
            return np.zeros((0, 3), dtype=np.uint8)

        lengths = np.linalg.norm(points, axis=1)
        safe_lengths = np.where(lengths <= 1e-9, 1.0, lengths)
        unit = points / safe_lengths[:, np.newaxis]

        lon = np.arctan2(unit[:, 1], unit[:, 0])
        lat = np.arcsin(np.clip(unit[:, 2], -1.0, 1.0))
        abs_lat = np.abs(lat)

        # A deterministic pseudo-continent field for fast local rendering.
        continent_signal = (
            (0.62 * np.sin(1.7 * lon))
            + (0.46 * np.cos(2.5 * lat))
            + (0.34 * np.sin(2.9 * (lon + lat)))
            + (0.22 * np.cos(4.2 * (lon - lat)))
        )
        land_mask = continent_signal > 0.28

        ocean_deep = np.array([18.0, 56.0, 108.0], dtype=np.float64)
        ocean_shallow = np.array([42.0, 128.0, 178.0], dtype=np.float64)
        land_low = np.array([94.0, 136.0, 78.0], dtype=np.float64)
        land_high = np.array([169.0, 146.0, 93.0], dtype=np.float64)
        snow_color = np.array([228.0, 233.0, 238.0], dtype=np.float64)

        ocean_mix = 0.5 + 0.5 * np.sin((2.3 * lon) + (1.2 * lat))
        ocean_mix = np.clip(ocean_mix, 0.0, 1.0)
        ocean_rgb = ((1.0 - ocean_mix)[:, np.newaxis] * ocean_deep) + (
            ocean_mix[:, np.newaxis] * ocean_shallow
        )

        land_mix = 0.5 + 0.5 * np.sin((3.1 * lon) - (1.6 * lat))
        land_mix = np.clip(land_mix, 0.0, 1.0)
        land_rgb = ((1.0 - land_mix)[:, np.newaxis] * land_low) + (
            land_mix[:, np.newaxis] * land_high
        )

        polar_snow = np.clip((abs_lat - 1.05) / 0.45, 0.0, 1.0)
        land_rgb = ((1.0 - polar_snow)[:, np.newaxis] * land_rgb) + (
            polar_snow[:, np.newaxis] * snow_color
        )

        rgb = np.where(land_mask[:, np.newaxis], land_rgb, ocean_rgb)
        return np.clip(np.rint(rgb), 0.0, 255.0).astype(np.uint8)

    def _build_data_driven_earth_surface_rgb(self, sphere: pv.PolyData) -> np.ndarray:
        points = np.asarray(sphere.points, dtype=np.float64)
        if points.size == 0:
            return np.zeros((0, 3), dtype=np.uint8)

        lengths = np.linalg.norm(points, axis=1)
        safe_lengths = np.where(lengths <= 1e-9, 1.0, lengths)
        unit = points / safe_lengths[:, np.newaxis]

        lon = np.arctan2(unit[:, 1], unit[:, 0])
        lat = np.arcsin(np.clip(unit[:, 2], -1.0, 1.0))
        lon_deg = np.degrees(lon)
        lat_deg = np.degrees(lat)
        abs_lat = np.abs(lat)

        polygons = self._load_landmask_polygons()
        if not polygons:
            return self._build_stylized_earth_surface_rgb(sphere)
        bboxes = self.landmask_polygon_bboxes_cache or []

        land_mask = np.zeros(len(points), dtype=bool)
        for idx, (point_lon, point_lat) in enumerate(zip(lon_deg, lat_deg)):
            point_lon_f = float(point_lon)
            point_lat_f = float(point_lat)
            for polygon, bbox in zip(polygons, bboxes):
                min_lon, max_lon, min_lat, max_lat = bbox
                if point_lon_f < min_lon or point_lon_f > max_lon:
                    continue
                if point_lat_f < min_lat or point_lat_f > max_lat:
                    continue
                if self._point_in_polygon(point_lon_f, point_lat_f, polygon):
                    land_mask[idx] = True
                    break

        ocean_deep = np.array([13.0, 44.0, 92.0], dtype=np.float64)
        ocean_shallow = np.array([48.0, 138.0, 191.0], dtype=np.float64)
        land_low = np.array([100.0, 140.0, 80.0], dtype=np.float64)
        land_high = np.array([170.0, 148.0, 97.0], dtype=np.float64)
        snow_color = np.array([229.0, 235.0, 240.0], dtype=np.float64)

        ocean_mix = 0.5 + 0.5 * np.sin((2.0 * lon) + (1.4 * lat))
        ocean_mix = np.clip(ocean_mix, 0.0, 1.0)
        ocean_rgb = ((1.0 - ocean_mix)[:, np.newaxis] * ocean_deep) + (
            ocean_mix[:, np.newaxis] * ocean_shallow
        )

        land_mix = 0.5 + 0.5 * np.sin((2.7 * lon) - (1.5 * lat))
        land_mix = np.clip(land_mix, 0.0, 1.0)
        land_rgb = ((1.0 - land_mix)[:, np.newaxis] * land_low) + (
            land_mix[:, np.newaxis] * land_high
        )

        polar_snow = np.clip((abs_lat - 1.05) / 0.45, 0.0, 1.0)
        land_rgb = ((1.0 - polar_snow)[:, np.newaxis] * land_rgb) + (
            polar_snow[:, np.newaxis] * snow_color
        )

        rgb = np.where(land_mask[:, np.newaxis], land_rgb, ocean_rgb)
        return np.clip(np.rint(rgb), 0.0, 255.0).astype(np.uint8)

    def _load_landmask_polygons(self) -> list[list[tuple[float, float]]]:
        if self.landmask_polygons_cache is not None:
            return self.landmask_polygons_cache

        for candidate in (
            WORKBENCH_LANDMASK_NATURAL_EARTH_50M_PATH,
            WORKBENCH_LANDMASK_GEOJSON_PATH,
        ):
            if not candidate.exists():
                continue
            try:
                with candidate.open("r", encoding="utf-8") as f:
                    payload = json.load(f)
            except Exception:  # noqa: BLE001
                continue

            polygons: list[list[tuple[float, float]]] = []
            bboxes: list[tuple[float, float, float, float]] = []
            features = payload.get("features") if isinstance(payload, dict) else None
            if isinstance(features, list):
                for feature in features:
                    if not isinstance(feature, dict):
                        continue
                    geometry = feature.get("geometry")
                    if not isinstance(geometry, dict):
                        continue
                    geom_type = geometry.get("type")
                    coordinates = geometry.get("coordinates")
                    if geom_type == "Polygon" and isinstance(coordinates, list) and coordinates:
                        ring = self._normalize_polygon_ring(coordinates[0])
                        if ring is not None:
                            polygons.append(ring)
                            bboxes.append(self._polygon_bbox(ring))
                    elif geom_type == "MultiPolygon" and isinstance(coordinates, list):
                        for polygon_coords in coordinates:
                            if not isinstance(polygon_coords, list) or not polygon_coords:
                                continue
                            ring = self._normalize_polygon_ring(polygon_coords[0])
                            if ring is not None:
                                polygons.append(ring)
                                bboxes.append(self._polygon_bbox(ring))
            if polygons:
                self.landmask_polygons_cache = polygons
                self.landmask_polygon_bboxes_cache = bboxes
                self.landmask_source_label = candidate.name
                return self.landmask_polygons_cache

        self.landmask_polygons_cache = []
        self.landmask_polygon_bboxes_cache = []
        self.landmask_source_label = "none"
        return self.landmask_polygons_cache

    @staticmethod
    def _polygon_bbox(ring: list[tuple[float, float]]) -> tuple[float, float, float, float]:
        lons = [point[0] for point in ring]
        lats = [point[1] for point in ring]
        return (min(lons), max(lons), min(lats), max(lats))

    @staticmethod
    def _normalize_polygon_ring(ring: Any) -> list[tuple[float, float]] | None:
        if not isinstance(ring, list) or len(ring) < 4:
            return None

        normalized: list[tuple[float, float]] = []
        for point in ring:
            if not isinstance(point, (list, tuple)) or len(point) < 2:
                continue
            try:
                lon = float(point[0])
                lat = float(point[1])
            except (TypeError, ValueError):
                continue
            lon = max(-180.0, min(180.0, lon))
            lat = max(-89.999, min(89.999, lat))
            normalized.append((lon, lat))

        if len(normalized) < 4:
            return None
        if normalized[0] != normalized[-1]:
            normalized.append(normalized[0])
        return normalized

    @staticmethod
    def _point_in_polygon(lon: float, lat: float, polygon: list[tuple[float, float]]) -> bool:
        inside = False
        j = len(polygon) - 1
        for i in range(len(polygon)):
            xi, yi = polygon[i]
            xj, yj = polygon[j]
            intersects = ((yi > lat) != (yj > lat)) and (
                lon < ((xj - xi) * (lat - yi) / ((yj - yi) + 1e-12)) + xi
            )
            if intersects:
                inside = not inside
            j = i
        return inside

    def _on_earth_style_changed(self, label: str) -> None:
        next_style = EARTH_STYLE_LABEL_TO_ID.get(label, EARTH_STYLE_STYLIZED)
        if next_style == self.earth_surface_style:
            return
        self.earth_surface_style = next_style
        self._render_earth_base(reset_camera=False)
        if next_style == EARTH_STYLE_DATA_DRIVEN:
            source = self.landmask_source_label
            self.statusBar().showMessage(f"Earth style set to {label} ({source}).")
            return
        self.statusBar().showMessage(f"Earth style set to {label}.")

    def _on_earth_rotate_toggled(self, checked: bool) -> None:
        self.earth_rotate_enabled = bool(checked)
        self._sync_earth_animation_timer()
        state = "ON" if checked else "OFF"
        self.statusBar().showMessage(f"Earth auto-rotate {state}.")

    def _on_earth_clouds_toggled(self, checked: bool) -> None:
        self.earth_clouds_enabled = bool(checked)
        self._apply_cloud_visibility()
        self._sync_earth_animation_timer()
        if checked:
            self._refresh_cloud_alpha(render=False)
        self.plotter.render()
        state = "ON" if checked else "OFF"
        self.statusBar().showMessage(f"Cloud layer {state}.")

    def _on_day_night_toggled(self, checked: bool) -> None:
        self.earth_day_night_enabled = bool(checked)
        self._render_earth_base(reset_camera=False)
        state = "ON" if checked else "OFF"
        self.statusBar().showMessage(f"Day/Night shading {state}.")

    def _on_coastline_toggled(self, checked: bool) -> None:
        self.earth_coastline_enabled = bool(checked)
        self._apply_coastline_visibility()
        self.plotter.render()
        state = "ON" if checked else "OFF"
        self.statusBar().showMessage(f"Coastline overlay {state}.")

    def _on_cloud_speed_changed(self, value: float) -> None:
        self.cloud_speed_multiplier = max(CLOUD_SPEED_MIN, min(CLOUD_SPEED_MAX, float(value)))
        self._sync_earth_animation_timer()
        self.statusBar().showMessage(f"Cloud speed x{self.cloud_speed_multiplier:.2f}")

    def _on_cloud_intensity_changed(self, value: float) -> None:
        self.cloud_intensity_multiplier = max(
            CLOUD_INTENSITY_MIN,
            min(CLOUD_INTENSITY_MAX, float(value)),
        )
        self._refresh_cloud_alpha(render=self.earth_clouds_enabled)
        self.statusBar().showMessage(f"Cloud intensity x{self.cloud_intensity_multiplier:.2f}")

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Workbench Tools", self)
        self.addToolBar(Qt.TopToolBarArea, toolbar)

        toggle_roi_action = QAction("Toggle ROI Box", self)
        toggle_roi_action.triggered.connect(self.toggle_roi_drawing)
        toolbar.addAction(toggle_roi_action)

        clear_roi_action = QAction("Clear ROI", self)
        clear_roi_action.triggered.connect(self.clear_roi)
        toolbar.addAction(clear_roi_action)

        reset_all_cache_action = QAction("Reset All Caches", self)
        reset_all_cache_action.triggered.connect(self.reset_all_caches)
        toolbar.addAction(reset_all_cache_action)

        export_diag_action = QAction("Export Diagnostics JSON", self)
        export_diag_action.triggered.connect(self.export_diagnostics_json)
        toolbar.addAction(export_diag_action)
        compare_diag_action = QAction("Compare Diagnostics JSON", self)
        compare_diag_action.triggered.connect(self.compare_diagnostics_json)
        toolbar.addAction(compare_diag_action)

        toolbar.addSeparator()
        self.roi_status_label = QLabel("ROI: Global")
        toolbar.addWidget(self.roi_status_label)
        toolbar.addSeparator()
        self.cache_stats_label = QLabel("Cache H:0 M:0")
        toolbar.addWidget(self.cache_stats_label)
        toolbar.addSeparator()
        toolbar.addWidget(QLabel("Earth:"))
        self.earth_style_combo = QComboBox()
        self.earth_style_combo.addItems(list(EARTH_STYLE_LABEL_TO_ID.keys()))
        self.earth_style_combo.setCurrentText(EARTH_STYLE_ID_TO_LABEL[self.earth_surface_style])
        self.earth_style_combo.currentTextChanged.connect(self._on_earth_style_changed)
        toolbar.addWidget(self.earth_style_combo)
        toolbar.addSeparator()
        self.earth_rotate_checkbox = QCheckBox("Auto Rotate")
        self.earth_rotate_checkbox.setChecked(self.earth_rotate_enabled)
        self.earth_rotate_checkbox.toggled.connect(self._on_earth_rotate_toggled)
        toolbar.addWidget(self.earth_rotate_checkbox)
        self.earth_cloud_checkbox = QCheckBox("Clouds")
        self.earth_cloud_checkbox.setChecked(self.earth_clouds_enabled)
        self.earth_cloud_checkbox.toggled.connect(self._on_earth_clouds_toggled)
        toolbar.addWidget(self.earth_cloud_checkbox)
        self.earth_day_night_checkbox = QCheckBox("Day/Night")
        self.earth_day_night_checkbox.setChecked(self.earth_day_night_enabled)
        self.earth_day_night_checkbox.toggled.connect(self._on_day_night_toggled)
        toolbar.addWidget(self.earth_day_night_checkbox)
        self.earth_coastline_checkbox = QCheckBox("Coastlines")
        self.earth_coastline_checkbox.setChecked(self.earth_coastline_enabled)
        self.earth_coastline_checkbox.toggled.connect(self._on_coastline_toggled)
        toolbar.addWidget(self.earth_coastline_checkbox)
        toolbar.addWidget(QLabel("Cloud Speed"))
        self.cloud_speed_spinbox = QDoubleSpinBox()
        self.cloud_speed_spinbox.setDecimals(2)
        self.cloud_speed_spinbox.setRange(CLOUD_SPEED_MIN, CLOUD_SPEED_MAX)
        self.cloud_speed_spinbox.setSingleStep(0.1)
        self.cloud_speed_spinbox.setValue(self.cloud_speed_multiplier)
        self.cloud_speed_spinbox.valueChanged.connect(self._on_cloud_speed_changed)
        self.cloud_speed_spinbox.setToolTip("Cloud animation speed multiplier.")
        toolbar.addWidget(self.cloud_speed_spinbox)
        toolbar.addWidget(QLabel("Cloud Intensity"))
        self.cloud_intensity_spinbox = QDoubleSpinBox()
        self.cloud_intensity_spinbox.setDecimals(2)
        self.cloud_intensity_spinbox.setRange(CLOUD_INTENSITY_MIN, CLOUD_INTENSITY_MAX)
        self.cloud_intensity_spinbox.setSingleStep(0.1)
        self.cloud_intensity_spinbox.setValue(self.cloud_intensity_multiplier)
        self.cloud_intensity_spinbox.valueChanged.connect(self._on_cloud_intensity_changed)
        self.cloud_intensity_spinbox.setToolTip("Cloud opacity and coverage multiplier.")
        toolbar.addWidget(self.cloud_intensity_spinbox)

    def _add_dock(self, title: str, widget: QWidget, area: Qt.DockWidgetArea) -> None:
        dock = QDockWidget(title, self)
        dock.setWidget(widget)
        dock.setFeatures(QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable)
        self.addDockWidget(area, dock)

    def _set_properties_message(self, message: str) -> None:
        text = QTextEdit()
        text.setReadOnly(True)
        text.setPlainText(message)
        self.properties_scroll.setWidget(text)

    def _normalize_schema(self, payload: Any) -> dict[str, Any]:
        if isinstance(payload, dict):
            schema = payload.get("schema")
            if isinstance(schema, dict):
                return schema
            definition = payload.get("definition")
            if isinstance(definition, dict):
                return definition
            return payload
        raise ValueError("Schema response must be a JSON object.")

    @staticmethod
    def _json_safe_param_value(value: Any) -> Any:
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, list):
            return [BioTwinWorkbench._json_safe_param_value(item) for item in value]
        if isinstance(value, dict):
            return {
                str(key): BioTwinWorkbench._json_safe_param_value(item)
                for key, item in value.items()
            }
        return str(value)

    def _load_saved_form_values(self) -> dict[str, dict[str, Any]]:
        if not self.form_values_path.exists():
            return {}
        try:
            with self.form_values_path.open("r", encoding="utf-8") as f:
                payload = json.load(f)
        except Exception:  # noqa: BLE001
            return {}
        if not isinstance(payload, dict):
            return {}

        normalized: dict[str, dict[str, Any]] = {}
        for algo_id, params in payload.items():
            if not isinstance(algo_id, str) or not isinstance(params, dict):
                continue
            normalized[algo_id] = {
                str(key): self._json_safe_param_value(value)
                for key, value in params.items()
            }
        return normalized

    def _save_form_values(self) -> None:
        try:
            self.form_values_path.parent.mkdir(parents=True, exist_ok=True)
            with self.form_values_path.open("w", encoding="utf-8") as f:
                json.dump(self.saved_form_values_by_algo, f, ensure_ascii=True, indent=2)
        except Exception:  # noqa: BLE001
            return

    def _persist_form_values_for_algorithm(self, *, algorithm_id: str, params: dict[str, Any]) -> None:
        algo_key = algorithm_id.strip()
        if not algo_key:
            return
        normalized = {
            str(key): self._json_safe_param_value(value)
            for key, value in params.items()
        }
        self.saved_form_values_by_algo[algo_key] = normalized
        self._save_form_values()

    @staticmethod
    def _apply_saved_input_value(*, widget: QWidget, field_type: str, value: Any) -> None:
        if field_type == "integer" and isinstance(widget, QSpinBox):
            try:
                widget.setValue(int(value))
            except (TypeError, ValueError):
                return
            return
        if field_type == "number" and isinstance(widget, QDoubleSpinBox):
            try:
                widget.setValue(float(value))
            except (TypeError, ValueError):
                return
            return
        if field_type == "boolean" and isinstance(widget, QCheckBox):
            widget.setChecked(bool(value))
            return
        if isinstance(widget, QComboBox):
            widget.setCurrentText("" if value is None else str(value))
            return
        if isinstance(widget, QLineEdit):
            if field_type in {"array", "object"}:
                try:
                    widget.setText(json.dumps(value, ensure_ascii=True))
                except TypeError:
                    widget.setText(str(value))
                return
            widget.setText("" if value is None else str(value))
            return

    @staticmethod
    def _default_required_param_value(param_name: str) -> str | None:
        relative = WORKBENCH_REQUIRED_PATH_DEFAULTS.get(param_name)
        if relative is None:
            return None
        target = (REPO_ROOT / relative).resolve()
        if not target.exists():
            return None
        return str(target)

    @staticmethod
    def _parse_json_field_value(*, key: str, field_type: str, raw_text: str) -> tuple[bool, Any, str]:
        text = raw_text.strip()
        if not text:
            default_empty = [] if field_type == "array" else {}
            return True, default_empty, ""
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return False, None, f"`{key}` must be valid JSON."
        if field_type == "array" and not isinstance(parsed, list):
            return False, None, f"`{key}` must be a JSON array."
        if field_type == "object" and not isinstance(parsed, dict):
            return False, None, f"`{key}` must be a JSON object."
        return True, parsed, ""

    @staticmethod
    def _is_safe_feature_run_id(candidate: str) -> bool:
        value = candidate.strip()
        if not value:
            return False
        if value in {".", ".."}:
            return False
        if "/" in value or "\\" in value:
            return False
        return True

    def _read_feature_run_preview_from_disk(self, run_id: str) -> dict[str, Any] | None:
        if not self._is_safe_feature_run_id(run_id):
            return None
        processed_root = WORKBENCH_PROCESSED_ROOT.resolve()
        run_dir = (processed_root / run_id.strip()).resolve()
        try:
            run_dir.relative_to(processed_root)
        except ValueError:
            return None

        feature_file = run_dir / "features.json"
        if not feature_file.exists():
            return None

        metadata: dict[str, Any] = {
            "feature_file": str(feature_file),
        }
        try:
            metadata["modified_at"] = datetime.fromtimestamp(
                feature_file.stat().st_mtime,
                tz=timezone.utc,
            ).isoformat()
        except OSError:
            pass

        try:
            with feature_file.open("r", encoding="utf-8") as f:
                payload = json.load(f)
        except Exception:  # noqa: BLE001
            return metadata

        if isinstance(payload, dict):
            generated_at = payload.get("generated_at")
            if isinstance(generated_at, str) and generated_at.strip():
                metadata["generated_at"] = generated_at.strip()

            summary = payload.get("summary")
            cell_count: int | None = None
            if isinstance(summary, dict):
                summary_count = summary.get("cell_count")
                if isinstance(summary_count, (int, float)):
                    cell_count = max(0, int(summary_count))
            if cell_count is None:
                cells = payload.get("cells")
                if isinstance(cells, list):
                    cell_count = len(cells)
            if cell_count is not None:
                metadata["cell_count"] = cell_count
        return metadata

    def _feature_run_preview_text(
        self,
        *,
        run_id: str,
        schema_metadata: dict[str, dict[str, Any]] | None = None,
    ) -> str:
        selected = run_id.strip()
        if not selected:
            return "No processed feature run selected."

        metadata: dict[str, Any] | None = None
        if isinstance(schema_metadata, dict):
            candidate = schema_metadata.get(selected)
            if isinstance(candidate, dict):
                metadata = dict(candidate)
        if metadata is None:
            metadata = self._read_feature_run_preview_from_disk(selected)
        if metadata is None:
            return f"Feature run '{selected}' not found under data/processed."

        cell_count_text = "unknown"
        cell_count = metadata.get("cell_count")
        if isinstance(cell_count, (int, float)):
            cell_count_text = str(max(0, int(cell_count)))

        generated_at = metadata.get("generated_at")
        generated_text = (
            str(generated_at).strip()
            if isinstance(generated_at, str) and str(generated_at).strip()
            else "-"
        )
        modified_at = metadata.get("modified_at")
        modified_text = (
            str(modified_at).strip()
            if isinstance(modified_at, str) and str(modified_at).strip()
            else "-"
        )
        return (
            f"run_id={selected} | cells={cell_count_text} | "
            f"generated_at={generated_text} | modified_at={modified_text}"
        )

    def _latest_processed_feature_run_id(self) -> str | None:
        processed_root = WORKBENCH_PROCESSED_ROOT.resolve()
        if not processed_root.exists():
            return None

        candidates: list[tuple[float, str]] = []
        for run_dir in processed_root.iterdir():
            if not run_dir.is_dir():
                continue
            run_id = run_dir.name.strip()
            if not self._is_safe_feature_run_id(run_id):
                continue
            feature_file = run_dir / "features.json"
            if not feature_file.exists():
                continue
            try:
                modified_at = float(feature_file.stat().st_mtime)
            except OSError:
                continue
            candidates.append((modified_at, run_id))

        if not candidates:
            return None
        candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return candidates[0][1]

    def _collect_form_payload(self) -> tuple[bool, dict[str, Any], str]:
        payload: dict[str, Any] = {}
        for key, (field_type, widget) in self.current_inputs.items():
            if field_type == "integer" and isinstance(widget, QSpinBox):
                payload[key] = int(widget.value())
                continue
            if field_type == "number" and isinstance(widget, QDoubleSpinBox):
                payload[key] = float(widget.value())
                continue
            if field_type == "boolean" and isinstance(widget, QCheckBox):
                payload[key] = widget.isChecked()
                continue
            if isinstance(widget, QComboBox):
                payload[key] = widget.currentText().strip()
                continue
            if isinstance(widget, QLineEdit):
                raw_value = widget.text().strip()
                if field_type in {"array", "object"}:
                    ok, parsed, error = self._parse_json_field_value(
                        key=key,
                        field_type=field_type,
                        raw_text=raw_value,
                    )
                    if not ok:
                        return False, {}, error
                    payload[key] = parsed
                else:
                    payload[key] = raw_value
                continue
            if isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                payload[key] = widget.value()
                continue
            if isinstance(widget, QCheckBox):
                payload[key] = widget.isChecked()
                continue
        return True, payload, ""

    @staticmethod
    def _resolve_repo_path(raw_path: str) -> Path:
        candidate = Path(raw_path.strip())
        if candidate.is_absolute():
            return candidate.resolve()
        return (REPO_ROOT / candidate).resolve()

    @staticmethod
    def _extract_adaptive_context_from_scenario_payload(payload: Any) -> dict[str, str]:
        if not isinstance(payload, dict):
            return {}

        meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
        adaptive_meta = meta.get("adaptive_risk") if isinstance(meta.get("adaptive_risk"), dict) else {}

        result: dict[str, str] = {}
        region_candidate = adaptive_meta.get("region_id")
        if not isinstance(region_candidate, str) or not region_candidate.strip():
            region_candidate = meta.get("region_id")
        if isinstance(region_candidate, str) and region_candidate.strip():
            result["region_id"] = region_candidate.strip()

        species_candidate = adaptive_meta.get("candidate_species")
        if not isinstance(species_candidate, str) or not species_candidate.strip():
            species_candidate = meta.get("candidate_species")
        if isinstance(species_candidate, str) and species_candidate.strip():
            result["candidate_species"] = species_candidate.strip()
        return result

    def _load_adaptive_context_defaults_from_scenario_path(
        self,
        scenario_path_raw: str,
    ) -> dict[str, str]:
        scenario_path = scenario_path_raw.strip()
        if not scenario_path:
            return {}
        scenario_file = self._resolve_repo_path(scenario_path)
        if not scenario_file.exists() or not scenario_file.is_file():
            return {}
        try:
            with scenario_file.open("r", encoding="utf-8") as f:
                payload = json.load(f)
        except Exception:  # noqa: BLE001
            return {}
        return self._extract_adaptive_context_from_scenario_payload(payload)

    def _current_scenario_path_from_form(self) -> str:
        scenario_input = self.current_inputs.get("scenario_path")
        if not isinstance(scenario_input, tuple) or len(scenario_input) != 2:
            return ""
        _field_type, scenario_widget = scenario_input
        if isinstance(scenario_widget, QLineEdit):
            return scenario_widget.text().strip()
        if isinstance(scenario_widget, QComboBox):
            return scenario_widget.currentText().strip()
        return ""

    def _is_adaptive_context_locked(self, field_key: str) -> bool:
        lock_widget = self.adaptive_risk_context_locks.get(field_key)
        return bool(isinstance(lock_widget, QCheckBox) and lock_widget.isChecked())

    def _apply_adaptive_context_defaults(self, defaults: dict[str, str]) -> None:
        region_widget = self.adaptive_risk_controls.get("region_id")
        if isinstance(region_widget, QLineEdit) and not self._is_adaptive_context_locked("region_id"):
            region_widget.setText(defaults.get("region_id", "global"))

        species_widget = self.adaptive_risk_controls.get("candidate_species")
        if isinstance(species_widget, QLineEdit) and not self._is_adaptive_context_locked(
            "candidate_species"
        ):
            species_widget.setText(defaults.get("candidate_species", "candidate_species"))

    def reload_adaptive_context_from_scenario(self) -> None:
        scenario_path = self._current_scenario_path_from_form()
        locked_fields: list[str] = []
        if self._is_adaptive_context_locked("region_id"):
            locked_fields.append("region_id")
        if self._is_adaptive_context_locked("candidate_species"):
            locked_fields.append("candidate_species")

        defaults = self._load_adaptive_context_defaults_from_scenario_path(scenario_path)
        self._apply_adaptive_context_defaults(defaults)
        suffix = ""
        if locked_fields:
            suffix = f" Locked fields kept: {', '.join(locked_fields)}."
        if defaults:
            self.statusBar().showMessage(f"Adaptive context reloaded from scenario metadata.{suffix}")
            return
        if scenario_path:
            self.statusBar().showMessage(
                f"Scenario metadata has no adaptive context; defaults restored.{suffix}"
            )
            return
        self.statusBar().showMessage(f"Scenario path is empty; adaptive context defaults restored.{suffix}")

    def _build_adaptive_risk_request(
        self,
        *,
        form_payload: dict[str, Any],
        ui_overrides: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        scenario_path_raw = form_payload.get("scenario_path")
        scenario_path = ""
        if isinstance(scenario_path_raw, str):
            scenario_path = scenario_path_raw.strip()
        if not scenario_path:
            raise ValueError("Adaptive risk screen requires `scenario_path`.")

        scenario_file = self._resolve_repo_path(scenario_path)
        if not scenario_file.exists():
            raise FileNotFoundError(f"Scenario file not found: {scenario_file}")

        try:
            with scenario_file.open("r", encoding="utf-8") as f:
                scenario_payload = json.load(f)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Scenario JSON parse failed: {exc.msg}") from exc

        if not isinstance(scenario_payload, dict):
            raise ValueError("Scenario file root must be a JSON object.")

        overrides = form_payload.get("overrides_patch")
        if isinstance(overrides, list) and overrides:
            scenario_payload = apply_overrides_patch(scenario_payload, overrides)
        elif overrides not in (None, "", []):
            raise ValueError("`overrides_patch` must be a JSON array.")

        if "seed" in form_payload:
            try:
                scenario_payload["seed"] = int(form_payload["seed"])
            except (TypeError, ValueError):
                raise ValueError("`seed` must be an integer.") from None

        feature_run_id = form_payload.get("feature_run_id")
        if isinstance(feature_run_id, str) and feature_run_id.strip():
            scenario_payload["feature_run_id"] = feature_run_id.strip()

        if not isinstance(scenario_payload.get("scenario_id"), str) or not scenario_payload.get("scenario_id"):
            scenario_payload["scenario_id"] = "adaptive-risk-workbench"

        context_defaults = self._extract_adaptive_context_from_scenario_payload(scenario_payload)
        meta = scenario_payload.get("meta") if isinstance(scenario_payload.get("meta"), dict) else {}
        adaptive_meta = meta.get("adaptive_risk") if isinstance(meta.get("adaptive_risk"), dict) else {}
        ui_values = ui_overrides or {}

        def _float_or_default(value: Any, default: float) -> float:
            try:
                return float(value)
            except (TypeError, ValueError):
                return float(default)

        def _pick_value(key: str, default: Any) -> Any:
            if key in ui_values:
                return ui_values[key]
            if key in adaptive_meta:
                return adaptive_meta[key]
            return default

        introduction_intensity = self._clamp_float(
            _float_or_default(_pick_value("introduction_intensity", 0.35), 0.35),
            min_value=0.0,
            max_value=1.0,
        )
        migration_push_intensity = self._clamp_float(
            _float_or_default(_pick_value("migration_push_intensity", 0.45), 0.45),
            min_value=0.0,
            max_value=1.0,
        )
        sea_level_rise_m = self._clamp_float(
            _float_or_default(_pick_value("sea_level_rise_m", 0.5), 0.5),
            min_value=0.0,
            max_value=10.0,
        )

        region_id_raw = _pick_value("region_id", context_defaults.get("region_id") or "global")
        region_id = str(region_id_raw).strip() if region_id_raw is not None else ""
        if not region_id:
            region_id = "global"

        candidate_species_raw = _pick_value(
            "candidate_species",
            context_defaults.get("candidate_species") or "candidate_species",
        )
        candidate_species = (
            str(candidate_species_raw).strip() if candidate_species_raw is not None else ""
        )
        if not candidate_species:
            candidate_species = "candidate_species"

        return {
            "scenario": scenario_payload,
            "region_id": str(region_id),
            "candidate_species": str(candidate_species),
            "introduction_intensity": float(introduction_intensity),
            "migration_push_intensity": float(migration_push_intensity),
            "sea_level_rise_m": float(sea_level_rise_m),
        }

    def _collect_adaptive_risk_overrides(self) -> dict[str, Any]:
        overrides: dict[str, Any] = {}
        for key, widget in self.adaptive_risk_controls.items():
            if isinstance(widget, QDoubleSpinBox):
                overrides[key] = float(widget.value())
            elif isinstance(widget, QSpinBox):
                overrides[key] = int(widget.value())
            elif isinstance(widget, QLineEdit):
                value = widget.text().strip()
                if value:
                    overrides[key] = value
            elif isinstance(widget, QComboBox):
                value = widget.currentText().strip()
                if value:
                    overrides[key] = value
        return overrides

    @staticmethod
    def _format_adaptive_risk_report(request_payload: dict[str, Any], response_payload: dict[str, Any]) -> str:
        scenario = response_payload.get("scenario_id", "-")
        species_intro = response_payload.get("species_introduction", {})
        emergence = response_payload.get("species_emergence", {})
        migration = response_payload.get("migration_impact", {})
        notes = response_payload.get("notes", [])

        lines = [
            f"Adaptive Risk Screen | {datetime.now(timezone.utc).isoformat()}",
            "",
            f"Scenario: {scenario}",
            f"Region: {species_intro.get('region_id', request_payload.get('region_id', '-'))}",
            (
                "Candidate species: "
                f"{species_intro.get('candidate_species', request_payload.get('candidate_species', '-'))}"
            ),
            "",
            "[Species Introduction]",
            f"Risk: {species_intro.get('risk_level', '-')}",
            f"Net ecological delta: {species_intro.get('net_ecological_score_delta', '-')}",
            (
                "Delta habitat/biodiversity: "
                f"{species_intro.get('delta_habitat', '-')}/{species_intro.get('delta_biodiversity', '-')}"
            ),
            (
                "Delta pressure/uncertainty: "
                f"{species_intro.get('delta_human_pressure', '-')}/{species_intro.get('delta_uncertainty', '-')}"
            ),
            f"Recommendation: {species_intro.get('recommendation', '-')}",
            "",
            "[Species Emergence]",
            f"Class: {emergence.get('class_label', '-')}",
            f"Score: {emergence.get('emergence_score', '-')}",
            f"Rationale: {emergence.get('rationale', '-')}",
            "",
            "[Migration Impact]",
            f"Risk: {migration.get('risk_level', '-')}",
            f"Pressure score: {migration.get('migration_pressure_score', '-')}",
            f"Displaced index: {migration.get('displaced_population_index', '-')}",
            f"Receiving-region stress: {migration.get('receiving_region_stress_index', '-')}",
            f"Rationale: {migration.get('rationale', '-')}",
        ]

        if isinstance(notes, list) and notes:
            lines.append("")
            lines.append("[Notes]")
            for note in notes:
                lines.append(f"- {note}")
        return "\n".join(lines)

    def run_adaptive_risk_screen(self, algo_id: str) -> None:
        if self.current_algorithm_id != algo_id:
            self.statusBar().showMessage("Adaptive risk run skipped: algorithm context changed.")
            return

        ok, payload, error = self._collect_form_payload()
        if not ok:
            QMessageBox.warning(self, "Adaptive Risk", error)
            return

        try:
            ui_overrides = self._collect_adaptive_risk_overrides()
            request_payload = self._build_adaptive_risk_request(
                form_payload=payload,
                ui_overrides=ui_overrides,
            )
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Adaptive Risk", f"Request build failed:\n{exc}")
            return

        self.statusBar().showMessage("Running adaptive risk screening...")
        try:
            response = httpx.post(
                f"{API_BASE_URL}/simulate/adaptive-risk",
                json=request_payload,
                timeout=30.0,
            )
            response.raise_for_status()
            response_payload = response.json()
            if not isinstance(response_payload, dict):
                raise ValueError("Adaptive risk response must be a JSON object.")
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text.strip()
            if not detail:
                detail = str(exc)
            QMessageBox.warning(self, "Adaptive Risk", f"Backend rejected request:\n{detail}")
            return
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Adaptive Risk", f"Request failed:\n{exc}")
            return

        report = self._format_adaptive_risk_report(
            request_payload=request_payload,
            response_payload=response_payload,
        )
        self.adaptive_risk_text.setPlainText(report)
        self.statusBar().showMessage("Adaptive risk screen completed.")

    def _browse_param_path(self, *, key: str, target: QLineEdit) -> None:
        current_text = target.text().strip()
        start_dir = REPO_ROOT
        if current_text:
            candidate = Path(current_text)
            if not candidate.is_absolute():
                candidate = (REPO_ROOT / candidate).resolve()
            if candidate.is_file():
                start_dir = candidate.parent
            elif candidate.is_dir():
                start_dir = candidate
            elif candidate.parent.exists():
                start_dir = candidate.parent

        file_filter = "All Files (*.*)"
        if key == "scenario_path":
            file_filter = "JSON Files (*.json);;All Files (*.*)"
        elif key == "era5_path":
            file_filter = "NetCDF Files (*.nc *.nc4 *.cdf);;All Files (*.*)"

        selected_path, _ = QFileDialog.getOpenFileName(
            self,
            f"Select file for {key}",
            str(start_dir),
            file_filter,
        )
        if selected_path:
            target.setText(selected_path)

    @staticmethod
    def _normalize_bounds(candidate: Any) -> tuple[float, float, float, float, float, float] | None:
        raw = candidate
        if hasattr(candidate, "bounds"):
            raw = candidate.bounds
        if not isinstance(raw, (list, tuple)) or len(raw) != 6:
            return None
        try:
            values = tuple(float(v) for v in raw)
        except (TypeError, ValueError):
            return None
        return values

    @staticmethod
    def _bounds_to_roi_bbox(
        bounds: tuple[float, float, float, float, float, float],
    ) -> list[float] | None:
        xmin, xmax, ymin, ymax, zmin, zmax = bounds
        corners = np.array(
            [
                [xmin, ymin, zmin],
                [xmin, ymin, zmax],
                [xmin, ymax, zmin],
                [xmin, ymax, zmax],
                [xmax, ymin, zmin],
                [xmax, ymin, zmax],
                [xmax, ymax, zmin],
                [xmax, ymax, zmax],
            ],
            dtype=np.float64,
        )
        lons: list[float] = []
        lats: list[float] = []
        for x, y, z in corners:
            hypot_xy = float(np.hypot(x, y))
            if hypot_xy < 1e-9 and abs(z) < 1e-9:
                continue
            lon = float(np.degrees(np.arctan2(y, x)))
            lat = float(np.degrees(np.arctan2(z, max(hypot_xy, 1e-9))))
            lons.append(max(-180.0, min(180.0, lon)))
            lats.append(max(-89.999, min(89.999, lat)))

        if not lons or not lats:
            return None

        min_lon = float(min(lons))
        max_lon = float(max(lons))
        min_lat = float(min(lats))
        max_lat = float(max(lats))
        if max_lon <= min_lon or max_lat <= min_lat:
            return None
        return [round(min_lon, 6), round(min_lat, 6), round(max_lon, 6), round(max_lat, 6)]

    @staticmethod
    def _normalize_palette(value: Any) -> str:
        candidate = str(value or "").strip().lower()
        if candidate in PALETTE_CHOICES:
            return candidate
        return "viridis"

    @staticmethod
    def _clamp_int(value: int, *, min_value: int, max_value: int) -> int:
        return max(min_value, min(max_value, int(value)))

    @staticmethod
    def _clamp_float(value: float, *, min_value: float, max_value: float) -> float:
        return max(min_value, min(max_value, float(value)))

    @staticmethod
    def _next_t_index(current_t: int, *, t_max: int) -> int:
        if t_max <= 0:
            return 0
        return (int(current_t) + 1) % (t_max + 1)

    @staticmethod
    def _neighbor_t_indices(center_t: int, *, t_max: int, radius: int) -> list[int]:
        if t_max <= 0 or radius <= 0:
            return []
        total = t_max + 1
        neighbors: list[int] = []
        for offset in range(1, radius + 1):
            backward = (int(center_t) - offset) % total
            forward = (int(center_t) + offset) % total
            if backward not in neighbors:
                neighbors.append(backward)
            if forward not in neighbors:
                neighbors.append(forward)
        return neighbors

    def _normalize_playback_speed(self, value: Any) -> float:
        try:
            parsed = float(value)
        except (TypeError, ValueError):
            parsed = 1.0
        return self._clamp_float(parsed, min_value=PLAYBACK_SPEED_MIN, max_value=PLAYBACK_SPEED_MAX)

    def _normalize_prefetch_radius(self, value: Any) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            parsed = PLAYBACK_PREFETCH_RADIUS_DEFAULT
        return self._clamp_int(
            parsed,
            min_value=PLAYBACK_PREFETCH_RADIUS_MIN,
            max_value=PLAYBACK_PREFETCH_RADIUS_MAX,
        )

    def _playback_interval_ms(self, speed: float) -> int:
        normalized = self._normalize_playback_speed(speed)
        return max(60, int(round(PLAYBACK_BASE_INTERVAL_MS / normalized)))

    def _is_layer_playing(self, layer_id: str) -> bool:
        return self.playback_timer.isActive() and self.playback_layer_id == layer_id

    def _resolve_layer_limits(self, layer_id: str) -> tuple[int, int]:
        cached = self.layer_limits_by_id.get(layer_id)
        if cached is not None:
            return cached

        t_count = 1
        z_count = 1
        spec = self.layer_spec_by_id.get(layer_id, {})
        index_path_raw = spec.get("index_path")

        if isinstance(index_path_raw, str) and index_path_raw.strip():
            index_path = Path(index_path_raw)
            if index_path.exists():
                try:
                    with index_path.open("r", encoding="utf-8") as f:
                        index_payload = json.load(f)
                    dims = index_payload.get("dims", {})
                    if isinstance(dims, dict):
                        t_count = int(dims.get("t", t_count))
                        z_count = int(dims.get("z", z_count))
                except Exception:  # noqa: BLE001
                    pass

        if t_count <= 0 or z_count <= 0:
            run_id = str(spec.get("run_id", "")).strip()
            outputs_root = self.layer_outputs_root_by_id.get(layer_id, "outputs")
            if run_id:
                try:
                    response = httpx.get(
                        f"{API_BASE_URL}/runs/{run_id}",
                        params={"outputs_root": outputs_root},
                        timeout=8.0,
                    )
                    response.raise_for_status()
                    manifest = response.json()
                    if isinstance(manifest, dict):
                        artifacts = manifest.get("artifacts", {})
                        if isinstance(artifacts, dict):
                            volume = artifacts.get("volume", {})
                            if isinstance(volume, dict):
                                dims = volume.get("dims", {})
                                if isinstance(dims, dict):
                                    t_count = int(dims.get("t", t_count))
                                    z_count = int(dims.get("z", z_count))
                except Exception:  # noqa: BLE001
                    pass

        limits = (max(0, t_count - 1), max(0, z_count - 1))
        self.layer_limits_by_id[layer_id] = limits
        return limits

    def _ensure_layer_state(self, layer_id: str) -> dict[str, Any]:
        t_max, z_max = self._resolve_layer_limits(layer_id)
        state = self.layer_state_by_id.get(layer_id)
        if state is None:
            spec = self.layer_spec_by_id.get(layer_id, {})
            style = spec.get("style", {})
            palette_raw = style.get("palette") if isinstance(style, dict) else None
            opacity_raw = spec.get("opacity", 0.8)
            try:
                opacity_value = float(opacity_raw)
            except (TypeError, ValueError):
                opacity_value = 0.8
            state = {
                "t": 0,
                "z": 0,
                "opacity": self._clamp_float(opacity_value, min_value=0.05, max_value=1.0),
                "palette": self._normalize_palette(palette_raw),
                "playback_speed": 1.0,
                "prefetch_neighbors": True,
                "prefetch_radius": PLAYBACK_PREFETCH_RADIUS_DEFAULT,
            }
            self.layer_state_by_id[layer_id] = state

        try:
            t_value = int(state.get("t", 0))
        except (TypeError, ValueError):
            t_value = 0
        try:
            z_value = int(state.get("z", 0))
        except (TypeError, ValueError):
            z_value = 0
        try:
            opacity_value = float(state.get("opacity", 0.8))
        except (TypeError, ValueError):
            opacity_value = 0.8
        playback_speed = self._normalize_playback_speed(state.get("playback_speed", 1.0))
        prefetch_neighbors = bool(state.get("prefetch_neighbors", True))
        prefetch_radius = self._normalize_prefetch_radius(
            state.get("prefetch_radius", PLAYBACK_PREFETCH_RADIUS_DEFAULT)
        )

        state["t"] = self._clamp_int(t_value, min_value=0, max_value=t_max)
        state["z"] = self._clamp_int(z_value, min_value=0, max_value=z_max)
        state["opacity"] = self._clamp_float(opacity_value, min_value=0.05, max_value=1.0)
        state["palette"] = self._normalize_palette(state.get("palette"))
        state["playback_speed"] = playback_speed
        state["prefetch_neighbors"] = prefetch_neighbors
        state["prefetch_radius"] = prefetch_radius
        return state

    def on_layer_tree_selection_changed(self) -> None:
        selected_items = self.layer_tree.selectedItems()
        if not selected_items:
            return
        item = selected_items[0]
        layer_id = str(item.data(0, Qt.UserRole) or "")
        if not layer_id or layer_id not in self.layer_spec_by_id:
            return
        self.selected_layer_id = layer_id
        self._show_layer_inspector(layer_id)

    def on_layer_tree_item_clicked(self, item: QTreeWidgetItem, _column: int) -> None:
        layer_id = str(item.data(0, Qt.UserRole) or "")
        if not layer_id or layer_id not in self.layer_spec_by_id:
            return
        self.selected_layer_id = layer_id
        self._show_layer_inspector(layer_id)

    def _show_layer_inspector(self, layer_id: str) -> None:
        spec = self.layer_spec_by_id.get(layer_id)
        if not isinstance(spec, dict):
            return

        state = self._ensure_layer_state(layer_id)
        t_max, z_max = self.layer_limits_by_id.get(layer_id, (0, 0))

        panel = QWidget()
        layout = QFormLayout(panel)

        layout.addRow("Layer ID", QLabel(layer_id))
        layout.addRow("Run ID", QLabel(str(spec.get("run_id", "-"))))
        layout.addRow("Field", QLabel(str(spec.get("field", "-"))))

        t_spin = QSpinBox()
        t_spin.setRange(0, t_max)
        t_spin.setValue(int(state["t"]))
        layout.addRow(f"t (0..{t_max})", t_spin)

        z_spin = QSpinBox()
        z_spin.setRange(0, z_max)
        z_spin.setValue(int(state["z"]))
        layout.addRow(f"z (0..{z_max})", z_spin)

        opacity_spin = QDoubleSpinBox()
        opacity_spin.setRange(0.05, 1.0)
        opacity_spin.setSingleStep(0.05)
        opacity_spin.setDecimals(2)
        opacity_spin.setValue(float(state["opacity"]))
        layout.addRow("Opacity", opacity_spin)

        palette_combo = QComboBox()
        palette_combo.addItems(list(PALETTE_CHOICES))
        palette = self._normalize_palette(state["palette"])
        palette_index = palette_combo.findText(palette)
        if palette_index >= 0:
            palette_combo.setCurrentIndex(palette_index)
        layout.addRow("Palette", palette_combo)

        speed_spin = QDoubleSpinBox()
        speed_spin.setRange(PLAYBACK_SPEED_MIN, PLAYBACK_SPEED_MAX)
        speed_spin.setSingleStep(0.25)
        speed_spin.setDecimals(2)
        speed_spin.setValue(float(state.get("playback_speed", 1.0)))
        speed_spin.valueChanged.connect(
            lambda value, selected=layer_id: self._on_playback_speed_changed(selected, float(value))
        )
        layout.addRow("Playback Speed (x)", speed_spin)

        prefetch_box = QCheckBox("Prefetch adjacent t slices")
        prefetch_box.setChecked(bool(state.get("prefetch_neighbors", True)))
        prefetch_box.toggled.connect(
            lambda checked, selected=layer_id: self._on_prefetch_toggle(selected, bool(checked))
        )
        layout.addRow("Playback Prefetch", prefetch_box)

        prefetch_radius_spin = QSpinBox()
        prefetch_radius_spin.setRange(PLAYBACK_PREFETCH_RADIUS_MIN, PLAYBACK_PREFETCH_RADIUS_MAX)
        prefetch_radius_spin.setValue(int(state.get("prefetch_radius", PLAYBACK_PREFETCH_RADIUS_DEFAULT)))
        prefetch_radius_spin.valueChanged.connect(
            lambda value, selected=layer_id: self._on_prefetch_radius_changed(selected, int(value))
        )
        layout.addRow("Prefetch Radius (t)", prefetch_radius_spin)

        playback_btn = QPushButton("Pause Playback" if self._is_layer_playing(layer_id) else "Play Timeline")
        playback_btn.clicked.connect(
            lambda _checked=False, selected=layer_id: self._toggle_layer_playback(selected)
        )
        layout.addRow("", playback_btn)

        reset_cache_btn = QPushButton("Reset Cache")
        reset_cache_btn.clicked.connect(
            lambda _checked=False, selected=layer_id: self._reset_cache_state(layer_id=selected, reset_stats=True)
        )
        layout.addRow("", reset_cache_btn)

        apply_btn = QPushButton("Apply Inspector")
        apply_btn.clicked.connect(
            lambda _checked=False, selected=layer_id: self._apply_layer_controls(
                selected,
                t_spin=t_spin,
                z_spin=z_spin,
                opacity_spin=opacity_spin,
                palette_combo=palette_combo,
                force_reload=False,
            )
        )
        layout.addRow("", apply_btn)

        reload_btn = QPushButton("Reload Slice")
        reload_btn.clicked.connect(
            lambda _checked=False, selected=layer_id: self._apply_layer_controls(
                selected,
                t_spin=t_spin,
                z_spin=z_spin,
                opacity_spin=opacity_spin,
                palette_combo=palette_combo,
                force_reload=True,
            )
        )
        layout.addRow("", reload_btn)

        self.layer_inspector_widgets = {
            "layer_id": layer_id,
            "t_spin": t_spin,
            "z_spin": z_spin,
            "opacity_spin": opacity_spin,
            "palette_combo": palette_combo,
            "speed_spin": speed_spin,
            "prefetch_box": prefetch_box,
            "prefetch_radius_spin": prefetch_radius_spin,
            "playback_btn": playback_btn,
            "reset_cache_btn": reset_cache_btn,
        }
        self.properties_scroll.setWidget(panel)

    def _apply_layer_controls(
        self,
        layer_id: str,
        *,
        t_spin: QSpinBox,
        z_spin: QSpinBox,
        opacity_spin: QDoubleSpinBox,
        palette_combo: QComboBox,
        force_reload: bool,
    ) -> None:
        if layer_id not in self.layer_spec_by_id:
            return

        state = self._ensure_layer_state(layer_id)
        t_max, z_max = self.layer_limits_by_id.get(layer_id, (0, 0))

        next_t = self._clamp_int(int(t_spin.value()), min_value=0, max_value=t_max)
        next_z = self._clamp_int(int(z_spin.value()), min_value=0, max_value=z_max)
        next_opacity = self._clamp_float(float(opacity_spin.value()), min_value=0.05, max_value=1.0)
        next_palette = self._normalize_palette(palette_combo.currentText())
        if t_spin.value() != next_t:
            t_spin.setValue(next_t)
        if z_spin.value() != next_z:
            z_spin.setValue(next_z)
        if abs(opacity_spin.value() - next_opacity) > 1e-9:
            opacity_spin.setValue(next_opacity)
        palette_idx = palette_combo.findText(next_palette)
        if palette_idx >= 0 and palette_combo.currentIndex() != palette_idx:
            palette_combo.setCurrentIndex(palette_idx)

        prev_t = int(state["t"])
        prev_z = int(state["z"])

        state["t"] = next_t
        state["z"] = next_z
        state["opacity"] = next_opacity
        state["palette"] = next_palette

        spec = self.layer_spec_by_id.get(layer_id, {})
        if isinstance(spec, dict):
            spec["opacity"] = next_opacity
            style = spec.get("style")
            if not isinstance(style, dict):
                style = {}
            style["palette"] = next_palette
            spec["style"] = style

        reload_field = force_reload or prev_t != next_t or prev_z != next_z or layer_id not in self.layer_mesh_by_id
        layer_item = self.layer_item_by_id.get(layer_id)
        is_checked = layer_item is not None and layer_item.checkState(0) == Qt.Checked
        should_render = is_checked or layer_id in self.layer_actor_by_id

        try:
            if should_render:
                self._render_layer(layer_id, reload_field=reload_field, force_fetch=force_reload)
                self._set_layer_visibility(layer_id, is_checked)
            else:
                self.statusBar().showMessage(f"Layer settings saved for {layer_id}.")
            self._sync_layer_inspector_widgets(layer_id)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Layer Update Error", f"Failed to update layer {layer_id}:\n{exc}")

    def _on_playback_speed_changed(self, layer_id: str, value: float) -> None:
        if layer_id not in self.layer_spec_by_id:
            return
        state = self._ensure_layer_state(layer_id)
        speed = self._normalize_playback_speed(value)
        state["playback_speed"] = speed
        if self._is_layer_playing(layer_id):
            self.playback_timer.setInterval(self._playback_interval_ms(speed))

    def _on_prefetch_toggle(self, layer_id: str, checked: bool) -> None:
        if layer_id not in self.layer_spec_by_id:
            return
        state = self._ensure_layer_state(layer_id)
        state["prefetch_neighbors"] = bool(checked)
        if checked:
            self._prefetch_neighbor_slices(layer_id, center_t=int(state["t"]), center_z=int(state["z"]))

    def _on_prefetch_radius_changed(self, layer_id: str, value: int) -> None:
        if layer_id not in self.layer_spec_by_id:
            return
        state = self._ensure_layer_state(layer_id)
        state["prefetch_radius"] = self._normalize_prefetch_radius(value)
        if bool(state.get("prefetch_neighbors", True)) and int(state["prefetch_radius"]) > 0:
            self._prefetch_neighbor_slices(layer_id, center_t=int(state["t"]), center_z=int(state["z"]))

    def _sync_layer_inspector_widgets(self, layer_id: str) -> None:
        refs = self.layer_inspector_widgets
        if refs.get("layer_id") != layer_id:
            return
        state = self._ensure_layer_state(layer_id)

        t_spin = refs.get("t_spin")
        if isinstance(t_spin, QSpinBox):
            prev = t_spin.blockSignals(True)
            t_spin.setValue(int(state["t"]))
            t_spin.blockSignals(prev)

        z_spin = refs.get("z_spin")
        if isinstance(z_spin, QSpinBox):
            prev = z_spin.blockSignals(True)
            z_spin.setValue(int(state["z"]))
            z_spin.blockSignals(prev)

        opacity_spin = refs.get("opacity_spin")
        if isinstance(opacity_spin, QDoubleSpinBox):
            prev = opacity_spin.blockSignals(True)
            opacity_spin.setValue(float(state["opacity"]))
            opacity_spin.blockSignals(prev)

        palette_combo = refs.get("palette_combo")
        if isinstance(palette_combo, QComboBox):
            palette = self._normalize_palette(state["palette"])
            index = palette_combo.findText(palette)
            if index >= 0:
                prev = palette_combo.blockSignals(True)
                palette_combo.setCurrentIndex(index)
                palette_combo.blockSignals(prev)

        speed_spin = refs.get("speed_spin")
        if isinstance(speed_spin, QDoubleSpinBox):
            prev = speed_spin.blockSignals(True)
            speed_spin.setValue(float(state["playback_speed"]))
            speed_spin.blockSignals(prev)

        prefetch_box = refs.get("prefetch_box")
        if isinstance(prefetch_box, QCheckBox):
            prev = prefetch_box.blockSignals(True)
            prefetch_box.setChecked(bool(state["prefetch_neighbors"]))
            prefetch_box.blockSignals(prev)

        prefetch_radius_spin = refs.get("prefetch_radius_spin")
        if isinstance(prefetch_radius_spin, QSpinBox):
            prev = prefetch_radius_spin.blockSignals(True)
            prefetch_radius_spin.setValue(int(state["prefetch_radius"]))
            prefetch_radius_spin.blockSignals(prev)

        playback_btn = refs.get("playback_btn")
        if isinstance(playback_btn, QPushButton):
            playback_btn.setText("Pause Playback" if self._is_layer_playing(layer_id) else "Play Timeline")

    def _toggle_layer_playback(self, layer_id: str) -> None:
        if layer_id not in self.layer_spec_by_id:
            return

        previous_layer = self.playback_layer_id
        if self._is_layer_playing(layer_id):
            self._stop_layer_playback(show_message=True)
            self._sync_layer_inspector_widgets(layer_id)
            return

        self._start_layer_playback(layer_id)
        if previous_layer and previous_layer != layer_id:
            self._sync_layer_inspector_widgets(previous_layer)
        self._sync_layer_inspector_widgets(layer_id)

    def _start_layer_playback(self, layer_id: str) -> None:
        if layer_id not in self.layer_spec_by_id:
            return
        state = self._ensure_layer_state(layer_id)
        t_max, _ = self.layer_limits_by_id.get(layer_id, (0, 0))
        if t_max <= 0:
            QMessageBox.information(
                self,
                "Playback",
                "Timeline playback requires at least 2 t slices.",
            )
            return

        if self.playback_layer_id and self.playback_layer_id != layer_id:
            self._stop_layer_playback(show_message=False)

        speed = self._normalize_playback_speed(state.get("playback_speed", 1.0))
        state["playback_speed"] = speed

        layer_item = self.layer_item_by_id.get(layer_id)
        if layer_item is not None and layer_item.checkState(0) != Qt.Checked:
            self.layer_tree.blockSignals(True)
            layer_item.setCheckState(0, Qt.Checked)
            self.layer_tree.blockSignals(False)
        try:
            self._ensure_layer_loaded(layer_id)
            self._set_layer_visibility(layer_id, True)
            self.playback_layer_id = layer_id
            self.playback_timer.setInterval(self._playback_interval_ms(speed))
            self.playback_timer.start()
            if bool(state.get("prefetch_neighbors", True)):
                self._prefetch_neighbor_slices(layer_id, center_t=int(state["t"]), center_z=int(state["z"]))
            self.statusBar().showMessage(
                f"Playback started for {layer_id} ({speed:.2f}x)."
            )
        except Exception as exc:  # noqa: BLE001
            self.playback_layer_id = None
            QMessageBox.warning(self, "Playback Error", f"Failed to start playback for {layer_id}:\n{exc}")

    def _stop_layer_playback(self, *, show_message: bool) -> None:
        layer_id = self.playback_layer_id
        if self.playback_timer.isActive():
            self.playback_timer.stop()
        self.playback_layer_id = None
        if layer_id:
            self._sync_layer_inspector_widgets(layer_id)
            if show_message:
                self.statusBar().showMessage(f"Playback stopped for {layer_id}.")

    def _tick_layer_playback(self) -> None:
        layer_id = self.playback_layer_id
        if layer_id is None or layer_id not in self.layer_spec_by_id:
            self._stop_layer_playback(show_message=False)
            return

        layer_item = self.layer_item_by_id.get(layer_id)
        if layer_item is not None and layer_item.checkState(0) != Qt.Checked:
            self._stop_layer_playback(show_message=True)
            return

        state = self._ensure_layer_state(layer_id)
        t_max, _ = self.layer_limits_by_id.get(layer_id, (0, 0))
        if t_max <= 0:
            self._stop_layer_playback(show_message=True)
            return
        state["t"] = self._next_t_index(int(state["t"]), t_max=t_max)

        try:
            self._render_layer(layer_id, reload_field=True, force_fetch=False)
            self._set_layer_visibility(layer_id, True)
            self._sync_layer_inspector_widgets(layer_id)
        except Exception as exc:  # noqa: BLE001
            self._stop_layer_playback(show_message=False)
            QMessageBox.warning(self, "Playback Error", f"Playback failed for {layer_id}:\n{exc}")

    def toggle_roi_drawing(self) -> None:
        if self.roi_widget_active:
            self.plotter.clear_box_widgets()
            self.roi_widget_active = False
            self.statusBar().showMessage("ROI widget disabled.")
            return

        self.plotter.add_box_widget(
            callback=self._on_roi_box_changed,
            bounds=(-1.2, 1.2, -1.2, 1.2, -1.2, 1.2),
            color="tomato",
            rotation_enabled=False,
        )
        self.roi_widget_active = True
        self.statusBar().showMessage("ROI widget enabled. Resize the box to define a region.")

    def clear_roi(self) -> None:
        self.plotter.clear_box_widgets()
        self.roi_widget_active = False
        self.roi_bounds_xyz = None
        self.current_roi_payload = None
        self.roi_status_label.setText("ROI: Global")
        self.statusBar().showMessage("ROI cleared.")

    def _on_roi_box_changed(self, widget_or_bounds: Any) -> None:
        bounds = self._normalize_bounds(widget_or_bounds)
        if bounds is None:
            return
        bbox = self._bounds_to_roi_bbox(bounds)
        if bbox is None:
            return

        self.roi_bounds_xyz = bounds
        self.current_roi_payload = {"type": "bbox", "crs": "EPSG:4326", "bounds": bbox}
        self.roi_status_label.setText(f"ROI: {bbox[0]:.2f},{bbox[1]:.2f} -> {bbox[2]:.2f},{bbox[3]:.2f}")

    def _update_job_list_item(self, *, job_id: str, status: str, progress: float) -> None:
        item = self.job_item_by_id.get(job_id)
        if item is None:
            return
        algo = self.job_algo_name.get(job_id, "job")
        pct = int(round(max(0.0, min(1.0, progress)) * 100))
        short_id = job_id[:8]
        item.setText(f"{algo} [{status}] {pct}% ({short_id})")

    def _layer_cache_size(self, layer_id: str) -> int:
        cache = self.layer_slice_cache_by_id.get(layer_id)
        return 0 if cache is None else len(cache)

    def _update_layer_tooltip(self, layer_id: str) -> None:
        item = self.layer_item_by_id.get(layer_id)
        spec = self.layer_spec_by_id.get(layer_id)
        if item is None or not isinstance(spec, dict):
            return
        cache_size = self._layer_cache_size(layer_id)
        cache_bytes = self._layer_cache_bytes(layer_id)
        cache_mb = cache_bytes / (1024.0 * 1024.0)
        pending = sum(1 for future_key in self.prefetch_futures_by_key if future_key[0] == layer_id)
        run_id = str(spec.get("run_id", "-"))
        field = str(spec.get("field", "-"))
        item.setToolTip(
            0,
            (
                f"run_id={run_id}, field={field}, cache_slices={cache_size}, "
                f"cache_mb={cache_mb:.2f}, pending_prefetch={pending}"
            ),
        )

    def _update_all_layer_tooltips(self) -> None:
        for layer_id in list(self.layer_item_by_id.keys()):
            self._update_layer_tooltip(layer_id)

    def _register_layers_from_result(self, *, job_id: str, payload: dict[str, Any]) -> None:
        result = payload.get("result")
        if not isinstance(result, dict):
            return
        layers = result.get("layers")
        if not isinstance(layers, list):
            return
        if job_id in self.job_layers_registered:
            return

        outputs_root = self.job_outputs_root.get(job_id, "outputs")
        for layer in layers:
            if not isinstance(layer, dict):
                continue
            if str(layer.get("kind", "")) != "volume3d":
                continue

            layer_id = str(layer.get("id", "")).strip()
            if not layer_id or layer_id in self.layer_item_by_id:
                continue

            layer_name = str(layer.get("name", layer_id))
            item = QTreeWidgetItem([layer_name])
            item.setData(0, Qt.UserRole, layer_id)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable | Qt.ItemIsEnabled)

            self.layer_spec_by_id[layer_id] = layer
            self.layer_item_by_id[layer_id] = item
            self.layer_outputs_root_by_id[layer_id] = outputs_root
            self._ensure_layer_state(layer_id)
            self.layer_tree.addTopLevelItem(item)
            self._update_layer_tooltip(layer_id)

            visible = bool(layer.get("visible", False))
            self.layer_tree.blockSignals(True)
            item.setCheckState(0, Qt.Checked if visible else Qt.Unchecked)
            self.layer_tree.blockSignals(False)

            if visible:
                try:
                    self._ensure_layer_loaded(layer_id)
                    self._set_layer_visibility(layer_id, True)
                except Exception as exc:  # noqa: BLE001
                    self.statusBar().showMessage(f"Layer load failed for {layer_id}: {exc}")

        self.job_layers_registered.add(job_id)

    def _slice_cache_for_layer(self, layer_id: str) -> OrderedDict[tuple[int, int], pv.StructuredGrid]:
        cache = self.layer_slice_cache_by_id.get(layer_id)
        if cache is None:
            cache = OrderedDict()
            self.layer_slice_cache_by_id[layer_id] = cache
        return cache

    def _refresh_cache_stats_label(self) -> None:
        self.cache_stats_label.setText(f"Cache H:{self.layer_cache_hits} M:{self.layer_cache_misses}")

    def _refresh_prefetch_summary_label(self) -> None:
        queued = len(self.prefetch_futures_by_key)
        self.prefetch_status_label.setText(
            f"Prefetch Q:{queued} D:{self.prefetch_done_count} F:{self.prefetch_failed_count}"
        )

    def _prefetch_latency_percentiles_ms(self) -> tuple[float | None, float | None]:
        if not self.prefetch_latency_samples_ms:
            return None, None
        samples = np.asarray(list(self.prefetch_latency_samples_ms), dtype=np.float64)
        p50 = float(np.percentile(samples, 50))
        p95 = float(np.percentile(samples, 95))
        return p50, p95

    def _build_diagnostics_snapshot(self) -> dict[str, Any]:
        layer_ids = sorted(self.layer_item_by_id.keys())
        total_slices = sum(self._layer_cache_size(layer_id) for layer_id in layer_ids)
        total_bytes = sum(self._layer_cache_bytes(layer_id) for layer_id in layer_ids)
        p50_ms, p95_ms = self._prefetch_latency_percentiles_ms()

        layers: list[dict[str, Any]] = []
        for layer_id in layer_ids:
            cache_size = self._layer_cache_size(layer_id)
            util_pct = float(100.0 * cache_size / max(1, LAYER_SLICE_CACHE_LIMIT))
            layer_mb = self._layer_cache_bytes(layer_id) / (1024.0 * 1024.0)
            pending = sum(1 for future_key in self.prefetch_futures_by_key if future_key[0] == layer_id)
            layers.append(
                {
                    "layer_id": layer_id,
                    "cache_slices": cache_size,
                    "cache_limit": LAYER_SLICE_CACHE_LIMIT,
                    "cache_utilization_pct": round(util_pct, 2),
                    "cache_mb": round(layer_mb, 4),
                    "pending_prefetch": pending,
                    "playing": self._is_layer_playing(layer_id),
                }
            )

        return {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "prefetch": {
                "queued": len(self.prefetch_futures_by_key),
                "done": self.prefetch_done_count,
                "failed": self.prefetch_failed_count,
                "latency_p50_ms": None if p50_ms is None else round(p50_ms, 3),
                "latency_p95_ms": None if p95_ms is None else round(p95_ms, 3),
                "latency_samples": len(self.prefetch_latency_samples_ms),
            },
            "cache": {
                "hits": self.layer_cache_hits,
                "misses": self.layer_cache_misses,
                "total_slices": total_slices,
                "total_mb": round(total_bytes / (1024.0 * 1024.0), 4),
                "layers": layers,
            },
        }

    @staticmethod
    def _as_int(value: Any, *, default: int = 0) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _as_float(value: Any, *, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    def _build_diagnostics_compare_report(
        self,
        *,
        baseline: dict[str, Any],
        candidate: dict[str, Any],
        baseline_name: str,
        candidate_name: str,
    ) -> str:
        base_prefetch = baseline.get("prefetch", {})
        cand_prefetch = candidate.get("prefetch", {})
        base_cache = baseline.get("cache", {})
        cand_cache = candidate.get("cache", {})

        base_done = self._as_int(base_prefetch.get("done"))
        cand_done = self._as_int(cand_prefetch.get("done"))
        base_failed = self._as_int(base_prefetch.get("failed"))
        cand_failed = self._as_int(cand_prefetch.get("failed"))
        base_p50 = self._as_float(base_prefetch.get("latency_p50_ms"), default=float("nan"))
        cand_p50 = self._as_float(cand_prefetch.get("latency_p50_ms"), default=float("nan"))
        base_p95 = self._as_float(base_prefetch.get("latency_p95_ms"), default=float("nan"))
        cand_p95 = self._as_float(cand_prefetch.get("latency_p95_ms"), default=float("nan"))

        base_hits = self._as_int(base_cache.get("hits"))
        cand_hits = self._as_int(cand_cache.get("hits"))
        base_misses = self._as_int(base_cache.get("misses"))
        cand_misses = self._as_int(cand_cache.get("misses"))
        base_slices = self._as_int(base_cache.get("total_slices"))
        cand_slices = self._as_int(cand_cache.get("total_slices"))
        base_mb = self._as_float(base_cache.get("total_mb"))
        cand_mb = self._as_float(cand_cache.get("total_mb"))

        base_layers_raw = base_cache.get("layers", [])
        cand_layers_raw = cand_cache.get("layers", [])
        base_layers = base_layers_raw if isinstance(base_layers_raw, list) else []
        cand_layers = cand_layers_raw if isinstance(cand_layers_raw, list) else []

        base_layer_map: dict[str, dict[str, Any]] = {}
        cand_layer_map: dict[str, dict[str, Any]] = {}
        for layer in base_layers:
            if not isinstance(layer, dict):
                continue
            layer_id = str(layer.get("layer_id", "")).strip()
            if layer_id:
                base_layer_map[layer_id] = layer
        for layer in cand_layers:
            if not isinstance(layer, dict):
                continue
            layer_id = str(layer.get("layer_id", "")).strip()
            if layer_id:
                cand_layer_map[layer_id] = layer

        lines = [
            "Diagnostics Snapshot Compare",
            f"Baseline : {baseline_name}",
            f"Candidate: {candidate_name}",
            (
                "Timestamps: "
                f"{baseline.get('timestamp_utc', '-')} -> {candidate.get('timestamp_utc', '-')}"
            ),
            "",
            "Global deltas (candidate - baseline):",
            f"- prefetch.done: {cand_done - base_done:+d} ({base_done} -> {cand_done})",
            f"- prefetch.failed: {cand_failed - base_failed:+d} ({base_failed} -> {cand_failed})",
            f"- cache.hits: {cand_hits - base_hits:+d} ({base_hits} -> {cand_hits})",
            f"- cache.misses: {cand_misses - base_misses:+d} ({base_misses} -> {cand_misses})",
            f"- cache.total_slices: {cand_slices - base_slices:+d} ({base_slices} -> {cand_slices})",
            f"- cache.total_mb: {cand_mb - base_mb:+.3f} ({base_mb:.3f} -> {cand_mb:.3f})",
        ]

        if np.isnan(base_p50) or np.isnan(cand_p50):
            lines.append("- prefetch.latency_p50_ms: unavailable")
        else:
            lines.append(
                f"- prefetch.latency_p50_ms: {cand_p50 - base_p50:+.3f} "
                f"({base_p50:.3f} -> {cand_p50:.3f})"
            )
        if np.isnan(base_p95) or np.isnan(cand_p95):
            lines.append("- prefetch.latency_p95_ms: unavailable")
        else:
            lines.append(
                f"- prefetch.latency_p95_ms: {cand_p95 - base_p95:+.3f} "
                f"({base_p95:.3f} -> {cand_p95:.3f})"
            )

        lines.extend(["", "Per-layer deltas (candidate - baseline):"])
        all_layer_ids = sorted(set(base_layer_map) | set(cand_layer_map))
        if not all_layer_ids:
            lines.append("- no layers in either snapshot")
        else:
            for layer_id in all_layer_ids:
                base_layer = base_layer_map.get(layer_id, {})
                cand_layer = cand_layer_map.get(layer_id, {})
                base_layer_slices = self._as_int(base_layer.get("cache_slices"))
                cand_layer_slices = self._as_int(cand_layer.get("cache_slices"))
                base_layer_mb = self._as_float(base_layer.get("cache_mb"))
                cand_layer_mb = self._as_float(cand_layer.get("cache_mb"))
                base_pending = self._as_int(base_layer.get("pending_prefetch"))
                cand_pending = self._as_int(cand_layer.get("pending_prefetch"))
                base_util = self._as_float(base_layer.get("cache_utilization_pct"))
                cand_util = self._as_float(cand_layer.get("cache_utilization_pct"))
                lines.append(
                    (
                        f"- {layer_id}: slices={cand_layer_slices - base_layer_slices:+d} "
                        f"({base_layer_slices}->{cand_layer_slices}), "
                        f"mb={cand_layer_mb - base_layer_mb:+.3f} ({base_layer_mb:.3f}->{cand_layer_mb:.3f}), "
                        f"pending={cand_pending - base_pending:+d} ({base_pending}->{cand_pending}), "
                        f"util={cand_util - base_util:+.2f}% ({base_util:.2f}->{cand_util:.2f})"
                    )
                )
        return "\n".join(lines)

    def _refresh_diagnostics_panel(self) -> None:
        snapshot = self._build_diagnostics_snapshot()
        prefetch = snapshot["prefetch"]
        cache = snapshot["cache"]
        layers = cache["layers"]
        p50_ms = prefetch["latency_p50_ms"]
        p95_ms = prefetch["latency_p95_ms"]
        if p50_ms is None or p95_ms is None:
            latency_line = "Prefetch latency(ms): p50=- p95=- samples=0"
        else:
            latency_line = (
                f"Prefetch latency(ms): p50={p50_ms:.1f} "
                f"p95={p95_ms:.1f} samples={prefetch['latency_samples']}"
            )

        lines = [
            "Workbench Diagnostics",
            (
                f"Prefetch: queued={prefetch['queued']} "
                f"done={prefetch['done']} failed={prefetch['failed']}"
            ),
            latency_line,
            f"Cache hits/misses: {cache['hits']}/{cache['misses']}",
            f"Cache total: slices={cache['total_slices']} mb={cache['total_mb']:.2f}",
            "",
            "Per-layer cache utilization:",
        ]

        if not layers:
            lines.append("- no layers loaded")
        else:
            for layer in layers:
                is_playing = "yes" if bool(layer["playing"]) else "no"
                lines.append(
                    (
                        f"- {layer['layer_id']}: cache={layer['cache_slices']}/{layer['cache_limit']} "
                        f"({layer['cache_utilization_pct']:.0f}%) mb={layer['cache_mb']:.2f} "
                        f"pending={layer['pending_prefetch']} playing={is_playing}"
                    )
                )

        self.diagnostics_text.setPlainText("\n".join(lines))

    @staticmethod
    def _estimate_mesh_bytes(mesh: pv.StructuredGrid) -> int:
        total = 0
        try:
            points = np.asarray(mesh.points)
            total += int(points.nbytes)
        except Exception:  # noqa: BLE001
            pass

        for data_attrs in (mesh.point_data, mesh.cell_data):
            try:
                names = list(data_attrs.keys())
            except Exception:  # noqa: BLE001
                names = []
            for name in names:
                try:
                    total += int(np.asarray(data_attrs[name]).nbytes)
                except Exception:  # noqa: BLE001
                    continue
        return total

    def _layer_cache_bytes(self, layer_id: str) -> int:
        cache = self.layer_slice_cache_by_id.get(layer_id)
        if cache is None:
            return 0
        seen: set[int] = set()
        total = 0
        for mesh in cache.values():
            identity = id(mesh)
            if identity in seen:
                continue
            seen.add(identity)
            total += self._estimate_mesh_bytes(mesh)
        return total

    def _record_cache_hit(self) -> None:
        self.layer_cache_hits += 1
        self._refresh_cache_stats_label()

    def _record_cache_miss(self) -> None:
        self.layer_cache_misses += 1
        self._refresh_cache_stats_label()

    def _reset_cache_state(self, *, layer_id: str | None = None, reset_stats: bool) -> None:
        if layer_id is not None and layer_id not in self.layer_spec_by_id:
            return

        if layer_id is None:
            self.layer_slice_cache_by_id.clear()
            self.layer_mesh_by_id.clear()
            self.layer_mesh_key_by_id.clear()
        else:
            self.layer_slice_cache_by_id.pop(layer_id, None)
            self.layer_mesh_by_id.pop(layer_id, None)
            self.layer_mesh_key_by_id.pop(layer_id, None)

        pending_keys = [
            future_key
            for future_key in self.prefetch_futures_by_key
            if layer_id is None or future_key[0] == layer_id
        ]
        for future_key in pending_keys:
            future = self.prefetch_futures_by_key.pop(future_key, None)
            if future is not None:
                future.cancel()
            self.prefetch_started_at_by_key.pop(future_key, None)

        if reset_stats:
            self.layer_cache_hits = 0
            self.layer_cache_misses = 0
            self.prefetch_done_count = 0
            self.prefetch_failed_count = 0
            self.prefetch_latency_samples_ms.clear()
        self._refresh_cache_stats_label()
        self._refresh_prefetch_summary_label()
        if layer_id is None:
            self._update_all_layer_tooltips()
        else:
            self._update_layer_tooltip(layer_id)
        self._refresh_diagnostics_panel()

        scope = "all layers" if layer_id is None else layer_id
        self.statusBar().showMessage(f"Layer cache reset: {scope}.")

    def reset_all_caches(self) -> None:
        self._reset_cache_state(layer_id=None, reset_stats=True)

    def export_diagnostics_json(self) -> None:
        default_name = f"workbench_diagnostics_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
        default_path = str(Path("outputs") / default_name)
        selected_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Diagnostics Snapshot",
            default_path,
            "JSON Files (*.json)",
        )
        if not selected_path:
            return
        target = Path(selected_path)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            snapshot = self._build_diagnostics_snapshot()
            with target.open("w", encoding="utf-8") as f:
                json.dump(snapshot, f, ensure_ascii=True, indent=2)
            self.statusBar().showMessage(f"Diagnostics exported: {target}")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Export Diagnostics", f"Failed to export diagnostics:\n{exc}")

    def compare_diagnostics_json(self) -> None:
        baseline_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Baseline Diagnostics JSON",
            str(Path("outputs")),
            "JSON Files (*.json)",
        )
        if not baseline_path:
            return
        candidate_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Candidate Diagnostics JSON",
            str(Path("outputs")),
            "JSON Files (*.json)",
        )
        if not candidate_path:
            return

        base_file = Path(baseline_path)
        cand_file = Path(candidate_path)
        try:
            with base_file.open("r", encoding="utf-8") as f:
                baseline = json.load(f)
            with cand_file.open("r", encoding="utf-8") as f:
                candidate = json.load(f)
            if not isinstance(baseline, dict) or not isinstance(candidate, dict):
                raise ValueError("Diagnostics files must contain top-level JSON objects.")
            report = self._build_diagnostics_compare_report(
                baseline=baseline,
                candidate=candidate,
                baseline_name=base_file.name,
                candidate_name=cand_file.name,
            )
            self.diagnostics_compare_text.setPlainText(report)
            self.statusBar().showMessage(
                f"Diagnostics compare loaded: {base_file.name} vs {cand_file.name}"
            )
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Compare Diagnostics", f"Failed to compare diagnostics:\n{exc}")

    def _cache_layer_mesh_slice(self, layer_id: str, key: tuple[int, int], mesh: pv.StructuredGrid) -> None:
        cache = self._slice_cache_for_layer(layer_id)
        cache[key] = mesh
        cache.move_to_end(key)
        while len(cache) > LAYER_SLICE_CACHE_LIMIT:
            cache.popitem(last=False)
        self._update_layer_tooltip(layer_id)

    def _get_cached_layer_mesh_slice(
        self,
        layer_id: str,
        key: tuple[int, int],
        *,
        track_stats: bool = True,
    ) -> pv.StructuredGrid | None:
        cache = self.layer_slice_cache_by_id.get(layer_id)
        if cache is None:
            if track_stats:
                self._record_cache_miss()
            return None
        mesh = cache.get(key)
        if mesh is not None:
            cache.move_to_end(key)
            if track_stats:
                self._record_cache_hit()
        elif track_stats:
            self._record_cache_miss()
        return mesh

    def _queue_prefetch_fetch(self, layer_id: str, key: tuple[int, int]) -> None:
        future_key = (layer_id, key[0], key[1])
        existing = self.prefetch_futures_by_key.get(future_key)
        if existing is not None and not existing.done():
            return
        if self._get_cached_layer_mesh_slice(layer_id, key, track_stats=False) is not None:
            return
        try:
            future = self.prefetch_executor.submit(self._fetch_layer_mesh, layer_id, t=key[0], z=key[1])
        except RuntimeError:
            return
        self.prefetch_futures_by_key[future_key] = future
        self.prefetch_started_at_by_key[future_key] = perf_counter()
        self._refresh_prefetch_summary_label()
        self._update_layer_tooltip(layer_id)
        self._refresh_diagnostics_panel()

    def _collect_prefetch_results(self, *, max_items: int = 6) -> None:
        processed = 0
        completed_keys: list[tuple[str, int, int]] = []
        for future_key, future in list(self.prefetch_futures_by_key.items()):
            if not future.done():
                continue
            completed_keys.append(future_key)
            start_ts = self.prefetch_started_at_by_key.pop(future_key, None)
            if start_ts is not None:
                elapsed_ms = max(0.0, (perf_counter() - start_ts) * 1000.0)
                self.prefetch_latency_samples_ms.append(elapsed_ms)
            try:
                mesh = future.result()
            except Exception:  # noqa: BLE001
                mesh = None
            if mesh is not None:
                layer_id, t_idx, z_idx = future_key
                self._cache_layer_mesh_slice(layer_id, (t_idx, z_idx), mesh)
                self.prefetch_done_count += 1
            else:
                self.prefetch_failed_count += 1
            processed += 1
            if processed >= max_items:
                break
        for future_key in completed_keys:
            self.prefetch_futures_by_key.pop(future_key, None)
            self._update_layer_tooltip(future_key[0])
        if completed_keys:
            self._refresh_prefetch_summary_label()
            self._refresh_diagnostics_panel()

    def _prefetch_neighbor_slices(self, layer_id: str, *, center_t: int, center_z: int) -> None:
        if layer_id not in self.layer_spec_by_id:
            return
        t_max, z_max = self.layer_limits_by_id.get(layer_id, (0, 0))
        if t_max <= 0 or z_max < 0:
            return
        state = self._ensure_layer_state(layer_id)
        if not bool(state.get("prefetch_neighbors", True)):
            return
        radius = self._normalize_prefetch_radius(state.get("prefetch_radius", PLAYBACK_PREFETCH_RADIUS_DEFAULT))
        if radius <= 0:
            return
        neighbors = self._neighbor_t_indices(
            center_t,
            t_max=t_max,
            radius=radius,
        )
        for neighbor_t in neighbors:
            key = (neighbor_t, center_z)
            if self._get_cached_layer_mesh_slice(layer_id, key, track_stats=False) is not None:
                continue
            self._queue_prefetch_fetch(layer_id, key)

    @staticmethod
    def _build_spherical_field_mesh(
        *,
        y_coords: np.ndarray,
        x_coords: np.ndarray,
        values_2d: np.ndarray,
    ) -> pv.StructuredGrid:
        if values_2d.ndim != 2:
            raise ValueError("Volume field values must be a 2D matrix.")
        if values_2d.shape != (y_coords.size, x_coords.size):
            raise ValueError("Volume field shape does not match coordinate lengths.")

        finite_mask = np.isfinite(values_2d)
        if finite_mask.any():
            fill_value = float(np.nanmean(values_2d[finite_mask]))
        else:
            fill_value = 0.0
        values = np.where(finite_mask, values_2d, fill_value).astype(np.float32, copy=False)

        min_v = float(values.min())
        max_v = float(values.max())
        if max_v > min_v:
            normalized = (values - min_v) / (max_v - min_v)
        else:
            normalized = np.zeros_like(values, dtype=np.float32)

        lon_rad, lat_rad = np.meshgrid(np.deg2rad(x_coords), np.deg2rad(y_coords))
        radius = np.float32(1.02) + np.float32(0.06) * normalized
        xs = radius * np.cos(lat_rad) * np.cos(lon_rad)
        ys = radius * np.cos(lat_rad) * np.sin(lon_rad)
        zs = radius * np.sin(lat_rad)

        grid = pv.StructuredGrid(xs, ys, zs)
        grid["value"] = values.ravel(order="F")
        return grid

    def _fetch_layer_mesh(self, layer_id: str, *, t: int | None = None, z: int | None = None) -> pv.StructuredGrid:
        spec = self.layer_spec_by_id.get(layer_id)
        if not isinstance(spec, dict):
            raise ValueError(f"Missing layer spec for {layer_id}.")
        if str(spec.get("kind")) != "volume3d":
            raise ValueError("Only volume3d layers are currently renderable in desktop mode.")

        run_id = str(spec.get("run_id", "")).strip()
        field = str(spec.get("field", "")).strip()
        if not run_id or not field:
            raise ValueError("Layer spec is missing run_id or field.")
        outputs_root = self.layer_outputs_root_by_id.get(layer_id, "outputs")
        t_max, z_max = self._resolve_layer_limits(layer_id)
        if t is None or z is None:
            state = self._ensure_layer_state(layer_id)
            target_t = int(state["t"]) if t is None else self._clamp_int(int(t), min_value=0, max_value=t_max)
            target_z = int(state["z"]) if z is None else self._clamp_int(int(z), min_value=0, max_value=z_max)
        else:
            target_t = self._clamp_int(int(t), min_value=0, max_value=t_max)
            target_z = self._clamp_int(int(z), min_value=0, max_value=z_max)

        response = httpx.get(
            f"{API_BASE_URL}/volume/field",
            params={
                "run_id": run_id,
                "field": field,
                "t": target_t,
                "z": target_z,
                "outputs_root": outputs_root,
            },
            timeout=15.0,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("Unexpected volume field response.")

        y_coords = np.asarray(payload.get("y_coords", []), dtype=np.float64)
        x_coords = np.asarray(payload.get("x_coords", []), dtype=np.float64)
        values_2d = np.asarray(payload.get("values", []), dtype=np.float32)
        return self._build_spherical_field_mesh(y_coords=y_coords, x_coords=x_coords, values_2d=values_2d)

    def _render_layer(self, layer_id: str, *, reload_field: bool, force_fetch: bool) -> None:
        self._collect_prefetch_results()
        state = self._ensure_layer_state(layer_id)
        key = (int(state["t"]), int(state["z"]))
        current_key = self.layer_mesh_key_by_id.get(layer_id)
        mesh = self.layer_mesh_by_id.get(layer_id)

        needs_mesh_refresh = (
            mesh is None
            or reload_field
            or current_key != key
            or force_fetch
        )

        if needs_mesh_refresh:
            if force_fetch:
                mesh = self._fetch_layer_mesh(layer_id, t=key[0], z=key[1])
                self._cache_layer_mesh_slice(layer_id, key, mesh)
            else:
                cached = self._get_cached_layer_mesh_slice(layer_id, key)
                if cached is None:
                    cached = self._fetch_layer_mesh(layer_id, t=key[0], z=key[1])
                    self._cache_layer_mesh_slice(layer_id, key, cached)
                mesh = cached
            self.layer_mesh_by_id[layer_id] = mesh
            self.layer_mesh_key_by_id[layer_id] = key

        name = f"layer:{layer_id}"
        try:
            self.plotter.remove_actor(name)
        except Exception:  # noqa: BLE001
            pass

        actor = self.plotter.add_mesh(
            mesh,
            scalars="value",
            name=name,
            cmap=self._normalize_palette(state["palette"]),
            opacity=self._clamp_float(float(state["opacity"]), min_value=0.05, max_value=1.0),
            show_scalar_bar=False,
        )
        self.layer_actor_by_id[layer_id] = actor
        self.plotter.render()

        if bool(state.get("prefetch_neighbors", True)):
            self._prefetch_neighbor_slices(layer_id, center_t=key[0], center_z=key[1])

    def _ensure_layer_loaded(self, layer_id: str) -> None:
        if layer_id in self.layer_actor_by_id and layer_id in self.layer_mesh_by_id:
            return
        self._render_layer(layer_id, reload_field=True, force_fetch=False)

    def _set_layer_visibility(self, layer_id: str, visible: bool) -> None:
        actor = self.layer_actor_by_id.get(layer_id)
        if actor is None:
            return
        actor.SetVisibility(1 if visible else 0)
        self.plotter.render()

    def on_layer_item_changed(self, item: QTreeWidgetItem, _column: int) -> None:
        layer_id = str(item.data(0, Qt.UserRole) or "")
        if not layer_id:
            return
        visible = item.checkState(0) == Qt.Checked
        if visible:
            try:
                self._ensure_layer_loaded(layer_id)
                self._set_layer_visibility(layer_id, True)
            except Exception as exc:  # noqa: BLE001
                self.layer_tree.blockSignals(True)
                item.setCheckState(0, Qt.Unchecked)
                self.layer_tree.blockSignals(False)
                QMessageBox.warning(self, "Layer Load Error", f"Failed to load layer {layer_id}:\n{exc}")
        else:
            if self._is_layer_playing(layer_id):
                self._stop_layer_playback(show_message=True)
            self._set_layer_visibility(layer_id, False)

    def _poll_job_status(self, *, job_id: str, outputs_root: str) -> None:
        response = httpx.get(
            f"{API_BASE_URL}/workbench/jobs/{job_id}",
            params={"outputs_root": outputs_root},
            timeout=5.0,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("Job status response must be a JSON object.")

        status = str(payload.get("status", "unknown"))
        progress = float(payload.get("progress", 0.0))
        message = str(payload.get("message", "")).strip()
        payload_outputs_root = payload.get("outputs_root")
        if isinstance(payload_outputs_root, str) and payload_outputs_root.strip():
            self.job_outputs_root[job_id] = payload_outputs_root

        last_status = self.last_status_by_job.get(job_id)
        if last_status != status:
            algo = self.job_algo_name.get(job_id, "job")
            self.jobs_logs.append(f"[status] {algo} ({job_id}): {status}")
        if message:
            self.statusBar().showMessage(f"{job_id[:8]} {status}: {message}")

        if status == "done" and last_status != "done":
            algo_id = str(payload.get("algorithm_id", self.job_algo_name.get(job_id, ""))).strip()
            params_payload = payload.get("params")
            if isinstance(params_payload, dict):
                self._persist_form_values_for_algorithm(algorithm_id=algo_id, params=params_payload)
            else:
                fallback_params = self.job_submitted_params.get(job_id)
                if isinstance(fallback_params, dict):
                    self._persist_form_values_for_algorithm(algorithm_id=algo_id, params=fallback_params)

        if status in {"done", "failed", "canceled"}:
            self.active_job_ids.discard(job_id)
            self.job_submitted_params.pop(job_id, None)
        else:
            self.active_job_ids.add(job_id)

        self.last_status_by_job[job_id] = status
        self._update_job_list_item(job_id=job_id, status=status, progress=progress)
        self._register_layers_from_result(job_id=job_id, payload=payload)

    def _poll_job_logs(self, *, job_id: str, outputs_root: str) -> None:
        response = httpx.get(
            f"{API_BASE_URL}/workbench/jobs/{job_id}/logs",
            params={"outputs_root": outputs_root},
            timeout=5.0,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            return
        log_text = str(payload.get("log", ""))
        if self.last_logs_by_job.get(job_id) != log_text:
            self.last_logs_by_job[job_id] = log_text
            self.jobs_logs.setPlainText(log_text)
            cursor = self.jobs_logs.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.jobs_logs.setTextCursor(cursor)

    def poll_jobs(self) -> None:
        self._collect_prefetch_results()
        if not self.active_job_ids:
            return

        for job_id in list(self.active_job_ids):
            outputs_root = self.job_outputs_root.get(job_id, "outputs")
            try:
                self._poll_job_status(job_id=job_id, outputs_root=outputs_root)
            except Exception as exc:  # noqa: BLE001
                self.statusBar().showMessage(f"Job polling failed for {job_id[:8]}: {exc}")

        if not self.active_job_ids:
            return

        if self.selected_job_id and self.selected_job_id in self.active_job_ids:
            selected = self.selected_job_id
        else:
            selected = next(iter(self.active_job_ids))

        outputs_root = self.job_outputs_root.get(selected, "outputs")
        try:
            self._poll_job_logs(job_id=selected, outputs_root=outputs_root)
        except Exception as exc:  # noqa: BLE001
            self.statusBar().showMessage(f"Log polling failed for {selected[:8]}: {exc}")

    def fetch_algorithms(self) -> None:
        self.toolbox.clear()
        self.toolbox.addItem("Loading algorithms...")
        try:
            response = httpx.get(f"{API_BASE_URL}/workbench/algorithms", timeout=5.0)
            response.raise_for_status()
            payload = response.json()
            self.toolbox.clear()
            if not payload:
                self.toolbox.addItem("No algorithms found.")
                return
            for algorithm in payload:
                algo_id = str(algorithm.get("id", "unknown"))
                name = str(algorithm.get("name", algo_id))
                item = QListWidgetItem(name)
                item.setData(Qt.UserRole, algo_id)
                item.setToolTip(str(algorithm.get("description", "")))
                self.toolbox.addItem(item)
            self.statusBar().showMessage(f"Loaded {len(payload)} algorithm(s) from {API_BASE_URL}.")
        except Exception as exc:  # noqa: BLE001
            self.toolbox.clear()
            self.toolbox.addItem("Algorithm fetch failed.")
            self._set_properties_message(
                "Algorithms could not be loaded from backend.\n"
                f"URL: {API_BASE_URL}/workbench/algorithms\n\n"
                f"Error:\n{exc}"
            )
            self.statusBar().showMessage("Workbench algorithm fetch failed.")

    def on_algorithm_clicked(self, item: QListWidgetItem) -> None:
        algo_id = str(item.data(Qt.UserRole) or "")
        if not algo_id:
            return

        try:
            response = httpx.get(
                f"{API_BASE_URL}/workbench/algorithms/{algo_id}/schema",
                timeout=5.0,
            )
            response.raise_for_status()
            schema = self._normalize_schema(response.json())
            self.build_dynamic_form(algo_id, schema)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Warning", f"Schema fetch failed for {algo_id}:\n{exc}")

    def build_dynamic_form(self, algo_id: str, schema: dict[str, Any]) -> None:
        form_widget = QWidget()
        layout = QFormLayout(form_widget)
        self.current_inputs.clear()
        self.adaptive_risk_controls.clear()
        self.adaptive_risk_context_locks.clear()
        self.current_algorithm_id = algo_id
        saved_values = self.saved_form_values_by_algo.get(algo_id, {})

        properties = schema.get("properties", {})
        if not isinstance(properties, dict):
            properties = {}

        for key, props in properties.items():
            if not isinstance(props, dict):
                continue

            field_type = str(props.get("type", "string"))
            title = str(props.get("title", key))
            control_widget: QWidget
            field_run_metadata: dict[str, dict[str, Any]] = {}

            if field_type == "integer":
                widget = QSpinBox()
                widget.setRange(-999999, 999999)
                if "default" in props:
                    widget.setValue(int(props["default"]))
                control_widget = widget
            elif field_type == "number":
                widget = QDoubleSpinBox()
                widget.setRange(-999999.0, 999999.0)
                widget.setDecimals(6)
                if "default" in props:
                    widget.setValue(float(props["default"]))
                control_widget = widget
            elif field_type == "boolean":
                widget = QCheckBox()
                if "default" in props:
                    widget.setChecked(bool(props["default"]))
                control_widget = widget
            elif field_type in {"array", "object"}:
                widget = QLineEdit()
                default_value = props.get("default")
                if default_value is not None:
                    try:
                        widget.setText(json.dumps(default_value, ensure_ascii=True))
                    except TypeError:
                        widget.setText(str(default_value))
                control_widget = widget
            else:
                if str(key) == "feature_run_id":
                    raw_run_metadata = props.get("x-run-metadata")
                    if isinstance(raw_run_metadata, dict):
                        for run_id, metadata in raw_run_metadata.items():
                            if not isinstance(run_id, str) or not isinstance(metadata, dict):
                                continue
                            field_run_metadata[run_id] = {
                                str(meta_key): meta_value
                                for meta_key, meta_value in metadata.items()
                                if isinstance(meta_key, str)
                            }
                enum_values = props.get("enum")
                enum_items = (
                    list(enum_values)
                    if isinstance(enum_values, list)
                    and all(not isinstance(item, (dict, list)) for item in enum_values)
                    else None
                )
                if enum_items is not None:
                    combo = QComboBox()
                    combo.setEditable(True)
                    for enum_item in enum_items:
                        combo.addItem("" if enum_item is None else str(enum_item))
                    default_value = props.get("default")
                    if default_value is not None:
                        combo.setCurrentText(str(default_value))
                    widget = combo
                    control_widget = combo
                else:
                    widget = QLineEdit()
                    default_value = props.get("default")
                    if isinstance(default_value, str) and default_value.strip():
                        default_text = default_value.strip()
                        if key in WORKBENCH_REQUIRED_PATH_DEFAULTS:
                            default_path = Path(default_text)
                            if not default_path.is_absolute():
                                default_path = (REPO_ROOT / default_path).resolve()
                            else:
                                default_path = default_path.resolve()
                            widget.setText(str(default_path))
                        else:
                            widget.setText(default_text)
                    elif default_value is not None:
                        widget.setText(str(default_value))
                    else:
                        fallback = self._default_required_param_value(str(key))
                        if fallback is not None:
                            widget.setText(fallback)
                    if str(key) in WORKBENCH_REQUIRED_PATH_DEFAULTS:
                        browse_btn = QPushButton("...")
                        browse_btn.setFixedWidth(34)
                        browse_btn.setToolTip(f"Browse file for {key}")
                        browse_btn.clicked.connect(
                            lambda _checked=False, field_key=str(key), target=widget: self._browse_param_path(
                                key=field_key,
                                target=target,
                            )
                        )
                        path_container = QWidget()
                        path_layout = QHBoxLayout(path_container)
                        path_layout.setContentsMargins(0, 0, 0, 0)
                        path_layout.setSpacing(6)
                        path_layout.addWidget(widget, 1)
                        path_layout.addWidget(browse_btn, 0)
                        control_widget = path_container
                    else:
                        control_widget = widget

            description = props.get("description")
            if isinstance(description, str) and description.strip():
                widget.setToolTip(description)
                control_widget.setToolTip(description)

            saved_value = saved_values.get(str(key))
            if saved_value is not None:
                self._apply_saved_input_value(
                    widget=widget,
                    field_type=field_type,
                    value=saved_value,
                )

            layout.addRow(title, control_widget)
            self.current_inputs[str(key)] = (field_type, widget)
            if str(key) == "feature_run_id" and isinstance(widget, (QComboBox, QLineEdit)):
                preview_label = QLabel()
                preview_label.setWordWrap(True)
                if isinstance(widget, QComboBox):
                    schema_meta = dict(field_run_metadata)

                    def _update_combo_preview(_text: str, *, combo: QComboBox = widget) -> None:
                        preview_label.setText(
                            self._feature_run_preview_text(
                                run_id=combo.currentText(),
                                schema_metadata=schema_meta,
                            )
                        )

                    widget.currentTextChanged.connect(_update_combo_preview)
                    preview_label.setText(
                        self._feature_run_preview_text(
                            run_id=widget.currentText(),
                            schema_metadata=field_run_metadata,
                        )
                    )
                else:
                    schema_meta = dict(field_run_metadata)

                    def _update_line_preview(_text: str, *, line: QLineEdit = widget) -> None:
                        preview_label.setText(
                            self._feature_run_preview_text(
                                run_id=line.text(),
                                schema_metadata=schema_meta,
                            )
                        )

                    widget.textChanged.connect(_update_line_preview)
                    preview_label.setText(
                        self._feature_run_preview_text(
                            run_id=widget.text(),
                            schema_metadata=field_run_metadata,
                        )
                    )
                layout.addRow("Feature Preview", preview_label)

                latest_btn = QPushButton("Use Latest Processed Run")
                latest_btn.setToolTip(
                    "Auto-select most recently updated data/processed/<run_id>/features.json."
                )

                def _set_latest_feature_run(_checked: bool = False, *, target: QWidget = widget) -> None:
                    latest_run_id = self._latest_processed_feature_run_id()
                    if not latest_run_id:
                        QMessageBox.information(
                            self,
                            "Feature Run",
                            "No processed feature runs found under data/processed.",
                        )
                        return
                    if isinstance(target, QComboBox):
                        target.setCurrentText(latest_run_id)
                    elif isinstance(target, QLineEdit):
                        target.setText(latest_run_id)
                    self.statusBar().showMessage(f"feature_run_id set to latest: {latest_run_id}")

                latest_btn.clicked.connect(_set_latest_feature_run)
                layout.addRow("", latest_btn)

        if "scenario_path" in self.current_inputs:
            adaptive_context_defaults = self._load_adaptive_context_defaults_from_scenario_path(
                self._current_scenario_path_from_form()
            )

            adaptive_intro = QDoubleSpinBox()
            adaptive_intro.setRange(0.0, 1.0)
            adaptive_intro.setDecimals(3)
            adaptive_intro.setSingleStep(0.05)
            adaptive_intro.setValue(0.35)
            adaptive_intro.setToolTip("Adaptive risk override: species introduction intensity (0-1).")
            layout.addRow("Adaptive intro intensity", adaptive_intro)
            self.adaptive_risk_controls["introduction_intensity"] = adaptive_intro

            adaptive_migration = QDoubleSpinBox()
            adaptive_migration.setRange(0.0, 1.0)
            adaptive_migration.setDecimals(3)
            adaptive_migration.setSingleStep(0.05)
            adaptive_migration.setValue(0.45)
            adaptive_migration.setToolTip("Adaptive risk override: migration push intensity (0-1).")
            layout.addRow("Adaptive migration intensity", adaptive_migration)
            self.adaptive_risk_controls["migration_push_intensity"] = adaptive_migration

            adaptive_sea_level = QDoubleSpinBox()
            adaptive_sea_level.setRange(0.0, 10.0)
            adaptive_sea_level.setDecimals(3)
            adaptive_sea_level.setSingleStep(0.1)
            adaptive_sea_level.setValue(0.5)
            adaptive_sea_level.setToolTip("Adaptive risk override: sea level rise assumption in meters.")
            layout.addRow("Adaptive sea level rise (m)", adaptive_sea_level)
            self.adaptive_risk_controls["sea_level_rise_m"] = adaptive_sea_level

            adaptive_region = QLineEdit()
            adaptive_region.setText(adaptive_context_defaults.get("region_id", "global"))
            adaptive_region.setPlaceholderText("global")
            adaptive_region.setToolTip("Adaptive risk context override: region identifier.")
            layout.addRow("Adaptive region id", adaptive_region)
            self.adaptive_risk_controls["region_id"] = adaptive_region
            lock_region = QCheckBox("Keep Manual Value")
            lock_region.setToolTip("Prevent scenario reload from overwriting region_id.")
            layout.addRow("", lock_region)
            self.adaptive_risk_context_locks["region_id"] = lock_region

            adaptive_species = QLineEdit()
            adaptive_species.setText(
                adaptive_context_defaults.get("candidate_species", "candidate_species")
            )
            adaptive_species.setPlaceholderText("candidate_species")
            adaptive_species.setToolTip("Adaptive risk context override: candidate species id/name.")
            layout.addRow("Adaptive candidate species", adaptive_species)
            self.adaptive_risk_controls["candidate_species"] = adaptive_species
            lock_species = QCheckBox("Keep Manual Value")
            lock_species.setToolTip("Prevent scenario reload from overwriting candidate_species.")
            layout.addRow("", lock_species)
            self.adaptive_risk_context_locks["candidate_species"] = lock_species

            reload_adaptive_context_btn = QPushButton("Reload Context From Scenario")
            reload_adaptive_context_btn.setToolTip(
                "Re-read scenario_path and refresh region/species defaults from scenario metadata."
            )
            reload_adaptive_context_btn.clicked.connect(
                lambda _checked=False: self.reload_adaptive_context_from_scenario()
            )
            layout.addRow("", reload_adaptive_context_btn)

            adaptive_btn = QPushButton("Run Adaptive Risk Screen")
            adaptive_btn.setStyleSheet(
                "background-color: #1f6aa5; color: white; font-weight: bold; padding: 8px; margin-top: 8px;"
            )
            adaptive_btn.clicked.connect(
                lambda _checked=False, selected=algo_id: self.run_adaptive_risk_screen(selected)
            )
            layout.addRow("", adaptive_btn)

        run_btn = QPushButton("Run Job")
        run_btn.setStyleSheet(
            "background-color: #2e8b57; color: white; font-weight: bold; padding: 8px; margin-top: 10px;"
        )
        run_btn.clicked.connect(lambda _checked=False, selected=algo_id: self.submit_job(selected))
        layout.addRow("", run_btn)

        self.properties_scroll.setWidget(form_widget)
        self.statusBar().showMessage(f"Loaded schema for {algo_id}.")

    def submit_job(self, algo_id: str) -> None:
        ok, payload, error = self._collect_form_payload()
        if not ok:
            QMessageBox.warning(self, "Invalid Parameter", error)
            return

        job_request: dict[str, Any] = {"algorithm_id": algo_id, "params": payload}
        if self.current_roi_payload is not None:
            job_request["roi"] = self.current_roi_payload

        try:
            response = httpx.post(f"{API_BASE_URL}/workbench/jobs", json=job_request, timeout=10.0)
            response.raise_for_status()
            job_data = response.json()
            job_id = "unknown"
            outputs_root = "outputs"
            status = "queued"

            if isinstance(job_data, dict):
                job_id = str(job_data.get("job_id", job_data.get("id", "unknown")))
                outputs_root = str(job_data.get("outputs_root", "outputs"))
                status = str(job_data.get("status", "queued"))

            self.jobs_logs.append(f"[+] Job Queued: {algo_id} (ID: {job_id})")
            job_item = QListWidgetItem(f"{algo_id} [{status}] 0% ({job_id[:8]})")
            job_item.setData(Qt.UserRole, job_id)
            self.jobs_list.addItem(job_item)
            self.jobs_list.setCurrentItem(job_item)

            self.selected_job_id = job_id
            self.job_item_by_id[job_id] = job_item
            self.job_outputs_root[job_id] = outputs_root
            self.job_algo_name[job_id] = algo_id
            self.job_submitted_params[job_id] = dict(payload)
            self.active_job_ids.add(job_id)
            self.last_status_by_job[job_id] = status
            self.last_logs_by_job[job_id] = self.jobs_logs.toPlainText()

            self.poll_jobs()
            self.statusBar().showMessage(f"Job queued: {job_id}")
            QMessageBox.information(self, "Success", f"Job successfully queued.\nJob ID: {job_id}")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Error", f"Failed to start job:\n{exc}")

    def cancel_selected_job(self) -> None:
        current = self.jobs_list.currentItem()
        if current is None:
            QMessageBox.information(self, "Cancel Job", "Select a job first.")
            return

        job_id = str(current.data(Qt.UserRole) or "")
        if not job_id:
            return
        outputs_root = self.job_outputs_root.get(job_id, "outputs")

        try:
            response = httpx.post(
                f"{API_BASE_URL}/workbench/jobs/{job_id}/cancel",
                params={"outputs_root": outputs_root},
                timeout=10.0,
            )
            response.raise_for_status()
            payload = response.json()
            if isinstance(payload, dict):
                status = str(payload.get("status", "canceled"))
                progress = float(payload.get("progress", 1.0))
            else:
                status = "canceled"
                progress = 1.0
            self.last_status_by_job[job_id] = status
            self._update_job_list_item(job_id=job_id, status=status, progress=progress)
            self.jobs_logs.append(f"[cancel] requested for {job_id}")
            self.statusBar().showMessage(f"Cancel requested for {job_id[:8]}")
            self.poll_jobs()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Cancel Job", f"Failed to cancel job {job_id}:\n{exc}")

    def on_job_selected(self, item: QListWidgetItem) -> None:
        job_id = str(item.data(Qt.UserRole) or "")
        if not job_id:
            return
        self.selected_job_id = job_id
        self.statusBar().showMessage(f"Selected job: {job_id[:8]}")
        outputs_root = self.job_outputs_root.get(job_id, "outputs")
        try:
            self._poll_job_logs(job_id=job_id, outputs_root=outputs_root)
        except Exception as exc:  # noqa: BLE001
            self.statusBar().showMessage(f"Failed to load logs for {job_id[:8]}: {exc}")

    def closeEvent(self, event: Any) -> None:  # noqa: N802
        self._stop_layer_playback(show_message=False)
        if self.poll_timer.isActive():
            self.poll_timer.stop()
        if self.diagnostics_timer.isActive():
            self.diagnostics_timer.stop()
        if self.earth_animation_timer.isActive():
            self.earth_animation_timer.stop()
        self.prefetch_executor.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    window = BioTwinWorkbench()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
