from __future__ import annotations

import gzip
import hashlib
from io import BytesIO
import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import xarray as xr

from world_twin.artifacts.checksums import sha256_file
from world_twin.artifacts.ids import make_run_ids
from world_twin.artifacts.store import ArtifactStore
from world_twin.io.json_canonical import canonical_dumps
from world_twin.models.roi import RoiBBox
from world_twin.models.state import (
    ScenarioRequest,
    TwinRunRequest,
    TwinRunResponse,
    VolumeCubeResponse,
    VolumeFieldResponse,
    VolumeProfileResponse,
)
from world_twin.qa.card import build_qa_card
from world_twin.simulation.engine import SimulationEngine
from world_twin.twin_engine.context import CycleContext
from world_twin.twin_engine.tasks import build_features, load_scenario_request, simulate_forward
from world_twin.volume import Grid3D, State3D
from world_twin.volume.roi import apply_bbox_roi
from world_twin.volume.io import VolumeSink, get_resume_info


def _git_sha() -> str:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        sha = completed.stdout.strip()
        return sha if sha else "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def _is_dirty() -> bool:
    try:
        subprocess.run(["git", "diff", "--quiet"], check=True, capture_output=True)
        return False
    except Exception:  # noqa: BLE001
        return True


def _logical_volume_checksum(tracer_last_step: np.ndarray) -> str:
    digest = hashlib.sha256(np.ascontiguousarray(tracer_last_step).tobytes()).hexdigest()
    return f"sha256:{digest}"


class TwinEngine:
    def __init__(self, simulation_engine: SimulationEngine | None = None) -> None:
        self.simulation_engine = simulation_engine or SimulationEngine()

    @staticmethod
    def _resolve_roi(request: TwinRunRequest) -> RoiBBox | None:
        if request.roi is None:
            return None
        if isinstance(request.roi, RoiBBox):
            return request.roi
        raise ValueError("Only bbox ROI is supported in this version. Use roi.type='bbox'.")

    @staticmethod
    def _resolve_source_steps(source_nt: int, roi: RoiBBox | None) -> list[int]:
        steps = list(range(int(source_nt)))
        if roi is None or roi.t_bounds is None:
            return steps
        t_min = int(np.ceil(min(float(roi.t_bounds[0]), float(roi.t_bounds[1]))))
        t_max = int(np.floor(max(float(roi.t_bounds[0]), float(roi.t_bounds[1]))))
        filtered = [idx for idx in steps if t_min <= idx <= t_max]
        if not filtered:
            raise ValueError("ROI t_bounds produced empty timestep selection.")
        return filtered

    @staticmethod
    def _find_data_var_name(dataset: xr.Dataset, candidates: tuple[str, ...]) -> str | None:
        lowered = {name.lower(): name for name in dataset.data_vars.keys()}
        for candidate in candidates:
            match = lowered.get(candidate.lower())
            if match:
                return match
        for name in dataset.data_vars.keys():
            lower_name = name.lower()
            if any(candidate.lower() in lower_name for candidate in candidates):
                return name
        return None

    @staticmethod
    def _mean_value(data_array: xr.DataArray) -> float | None:
        try:
            values = np.asarray(data_array.values, dtype=np.float64)
        except Exception:  # noqa: BLE001
            return None
        if values.size == 0:
            return None
        finite = np.isfinite(values)
        if not finite.any():
            return None
        return float(np.nanmean(values))

    @staticmethod
    def _to_celsius(value: float, units: str | None) -> float:
        unit_text = (units or "").strip().lower()
        if "k" in unit_text and "kg" not in unit_text:
            return float(value - 273.15)
        if "c" in unit_text:
            return float(value)
        if value > 170.0:
            return float(value - 273.15)
        return float(value)

    @staticmethod
    def _to_precip_mm(value: float, units: str | None) -> float:
        unit_text = (units or "").strip().lower().replace(" ", "")
        if "kgm-2s-1" in unit_text or "kg/m^2/s" in unit_text:
            return float(value * 86400.0)
        if "mm" in unit_text:
            return float(value)
        if "m" in unit_text and "kg" not in unit_text:
            return float(value * 1000.0)
        return float(value)

    def _read_era5_summary(self, era5_path: Path) -> dict[str, Any]:
        summary: dict[str, Any] = {
            "available": False,
            "source": "fallback",
            "temperature_var": None,
            "temperature_c_mean": None,
            "precipitation_var": None,
            "precipitation_mm_mean": None,
            "notes": [],
        }
        dataset: xr.Dataset | None = None
        try:
            dataset = xr.open_dataset(era5_path, decode_times=False, chunks=None)
        except Exception as exc:  # noqa: BLE001
            summary["notes"].append(f"open_failed:{exc.__class__.__name__}")
            return summary

        try:
            temp_var = self._find_data_var_name(
                dataset,
                ("t2m", "tas", "temperature", "air_temperature", "surface_temperature"),
            )
            if temp_var is not None:
                temp_da = dataset[temp_var]
                temp_mean = self._mean_value(temp_da)
                if temp_mean is not None:
                    summary["temperature_var"] = temp_var
                    summary["temperature_c_mean"] = round(
                        self._to_celsius(temp_mean, str(temp_da.attrs.get("units", ""))),
                        4,
                    )

            precip_var = self._find_data_var_name(
                dataset,
                ("tp", "pr", "precipitation", "total_precipitation"),
            )
            if precip_var is not None:
                precip_da = dataset[precip_var]
                precip_mean = self._mean_value(precip_da)
                if precip_mean is not None:
                    summary["precipitation_var"] = precip_var
                    summary["precipitation_mm_mean"] = round(
                        self._to_precip_mm(precip_mean, str(precip_da.attrs.get("units", ""))),
                        4,
                    )
        finally:
            try:
                dataset.close()
            except Exception:  # noqa: BLE001
                pass

        if summary["temperature_c_mean"] is not None or summary["precipitation_mm_mean"] is not None:
            summary["available"] = True
            summary["source"] = "era5_netcdf"
        else:
            summary["notes"].append("no_supported_numeric_vars")
        return summary

    @staticmethod
    def _build_volume_state_step(
        *,
        source_step: int,
        stored_t: float,
        source_nt: int,
        seed: int,
        grid3d: Grid3D,
        base: np.ndarray,
        z_axis: np.ndarray,
        y_axis: np.ndarray,
        x_axis: np.ndarray,
        temp_base: np.float32,
        attrs: dict[str, Any],
    ) -> State3D:
        phase = 0.0 if source_nt <= 1 else source_step / (source_nt - 1)
        sin_term = np.float32(np.sin(2.0 * np.pi * phase))
        cos_term = np.float32(np.cos(2.0 * np.pi * phase))
        rng = np.random.default_rng(seed + source_step)
        nz, ny, nx = grid3d.shape_zyx
        noise = rng.normal(loc=0.0, scale=0.001, size=(nz, ny, nx)).astype(np.float32)
        tracer_step = np.clip(
            base + (np.float32(0.02) * sin_term) + noise,
            np.float32(0.0),
            np.float32(1.0),
        )
        temp_step = (
            temp_base
            + (np.float32(4.0) * z_axis)
            + (np.float32(0.0) * y_axis)
            + (np.float32(0.0) * x_axis)
            + (np.float32(0.5) * cos_term)
        )
        return State3D(
            grid=grid3d,
            t=np.array([stored_t], dtype=np.float64),
            fields={
                "tracer": tracer_step[None, :, :, :],
                "temp": temp_step[None, :, :, :],
            },
            attrs=attrs,
        )

    def _write_volume_artifacts(
        self,
        *,
        store: ArtifactStore,
        paths,
        request: TwinRunRequest,
        scenario_request: ScenarioRequest,
        context: CycleContext,
        result,
        era5_summary: dict[str, Any],
    ) -> dict[str, Any]:
        cfg = request.volume
        source_nt = int(cfg.steps or scenario_request.steps)
        if source_nt < 1:
            raise ValueError("volume3d run requires at least one timestep.")

        roi = self._resolve_roi(request)
        roi_spatial = None if roi is None else roi.model_copy(update={"t_bounds": None})
        source_steps = self._resolve_source_steps(source_nt, roi)
        nt = len(source_steps)
        if nt < 1:
            raise ValueError("ROI selection produced zero timesteps.")

        nz = int(cfg.nz)
        global_ny = int(context.ny)
        global_nx = int(context.nx)
        zarr_store = Path(paths.fields_zarr)
        index_path = Path(paths.fields_index_json)

        grid3d = Grid3D(
            origin_xyz=(-180.0, -90.0, 0.0),
            spacing_xyz=(360.0 / global_nx, 180.0 / global_ny, 1.0),
            shape_zyx=(nz, global_ny, global_nx),
            crs=context.crs,
        )
        z_axis = np.linspace(0.0, 1.0, nz, dtype=np.float32)[:, None, None]
        y_axis = np.linspace(-1.0, 1.0, global_ny, dtype=np.float32)[None, :, None]
        x_axis = np.linspace(-1.0, 1.0, global_nx, dtype=np.float32)[None, None, :]

        base = np.clip(
            np.float32(result.mean_biodiversity)
            + np.float32(0.08) * z_axis
            - np.float32(0.04) * y_axis
            + np.float32(0.03) * x_axis,
            np.float32(0.0),
            np.float32(1.0),
        )
        precip_mm_mean = era5_summary.get("precipitation_mm_mean")
        if isinstance(precip_mm_mean, (float, int)):
            precip_adjust = np.float32((float(precip_mm_mean) - 800.0) * 0.00005)
            base = np.clip(base + precip_adjust, np.float32(0.0), np.float32(1.0))

        temp_c_mean = era5_summary.get("temperature_c_mean")
        if isinstance(temp_c_mean, (float, int)):
            temp_base = np.float32(273.15 + float(temp_c_mean))
        else:
            temp_base = np.float32(273.15 + 12.0 + (6.0 * result.mean_habitat))

        attrs = {
            "mode": "volume3d",
            "run_id": context.ids.run_id,
            "scenario_id": scenario_request.scenario_id,
            "era5": {
                "available": bool(era5_summary.get("available", False)),
                "temperature_c_mean": era5_summary.get("temperature_c_mean"),
                "precipitation_mm_mean": era5_summary.get("precipitation_mm_mean"),
            },
        }
        if roi is not None:
            attrs["roi"] = roi.model_dump(mode="json")

        template_state = self._build_volume_state_step(
            source_step=source_steps[0],
            stored_t=0.0,
            source_nt=source_nt,
            seed=request.seed,
            grid3d=grid3d,
            base=base,
            z_axis=z_axis,
            y_axis=y_axis,
            x_axis=x_axis,
            temp_base=temp_base,
            attrs=attrs,
        )
        effective_template = apply_bbox_roi(template_state, roi_spatial) if roi_spatial is not None else template_state
        effective_grid = effective_template.grid
        eff_nz, eff_ny, eff_nx = effective_grid.shape_zyx
        chunks = {
            "t": min(int(cfg.chunk_t), nt),
            "z": min(int(cfg.chunk_z), eff_nz),
            "y": min(int(cfg.chunk_y), eff_ny),
            "x": min(int(cfg.chunk_x), eff_nx),
        }

        fields_index = {
            "schema_version": 1,
            "store": "fields.zarr",
            "volume_format": f"zarr-v{cfg.zarr_version}",
            "dims_order": ["t", "z", "y", "x"],
            "dims": {"t": nt, "z": eff_nz, "y": eff_ny, "x": eff_nx},
            "chunks": chunks,
            "fields": [
                {"name": "tracer", "dtype": "float32", "kind": "4d"},
                {"name": "temp", "dtype": "float32", "kind": "4d"},
            ],
            "grid": effective_grid.to_dict(),
        }
        if roi is not None:
            fields_index["roi"] = roi.model_dump(mode="json")
        store.atomic_write_text(index_path, canonical_dumps(fields_index))

        sink = VolumeSink(
            store_path=zarr_store,
            index_path=index_path,
            zarr_version=cfg.zarr_version,
        )
        resume_info = get_resume_info(zarr_store)
        start_step = min(resume_info.nt, nt)
        if cfg.append_supported:
            for step_idx in range(start_step, nt):
                source_step = source_steps[step_idx]
                state_step = self._build_volume_state_step(
                    source_step=source_step,
                    stored_t=float(step_idx),
                    source_nt=source_nt,
                    seed=request.seed,
                    grid3d=grid3d,
                    base=base,
                    z_axis=z_axis,
                    y_axis=y_axis,
                    x_axis=x_axis,
                    temp_base=temp_base,
                    attrs=attrs,
                )
                if roi_spatial is not None:
                    state_step = apply_bbox_roi(state_step, roi_spatial)
                sink.append(state_step, chunks=chunks)
        else:
            # Fallback single-shot store write when append mode is disabled.
            tracer_steps: list[np.ndarray] = []
            temp_steps: list[np.ndarray] = []
            for local_idx, source_step in enumerate(source_steps):
                state_step = self._build_volume_state_step(
                    source_step=source_step,
                    stored_t=float(local_idx),
                    source_nt=source_nt,
                    seed=request.seed,
                    grid3d=grid3d,
                    base=base,
                    z_axis=z_axis,
                    y_axis=y_axis,
                    x_axis=x_axis,
                    temp_base=temp_base,
                    attrs=attrs,
                )
                if roi_spatial is not None:
                    state_step = apply_bbox_roi(state_step, roi_spatial)
                tracer_steps.append(state_step.fields["tracer"][0])
                temp_steps.append(state_step.fields["temp"][0])

            sink.append(
                State3D(
                    grid=effective_grid,
                    t=np.arange(nt, dtype=np.float64),
                    fields={
                        "tracer": np.stack(tracer_steps, axis=0),
                        "temp": np.stack(temp_steps, axis=0),
                    },
                    attrs=attrs,
                ),
                chunks=chunks,
            )

        sink.validate_index_vs_store()
        ds = xr.open_zarr(
            str(zarr_store),
            consolidated=(False if cfg.zarr_version == 3 else None),
            chunks=None,
        )
        try:
            if int(ds.sizes.get("t", 0)) < 1:
                raise ValueError("Volume store was created with zero timesteps.")
            tracer_last_step = ds["tracer"].isel(t=int(ds.sizes["t"]) - 1).values
            ds_dims = {
                "t": int(ds.sizes.get("t", 0)),
                "z": int(ds.sizes.get("z", 0)),
                "y": int(ds.sizes.get("y", 0)),
                "x": int(ds.sizes.get("x", 0)),
            }
            if roi is not None:
                roi_attr = ds.attrs.get("roi")
                if not roi_attr:
                    raise ValueError("ROI was requested but volume store attrs do not include ROI metadata.")
                if ds_dims["x"] > global_nx or ds_dims["y"] > global_ny:
                    raise ValueError("ROI run produced invalid dimensions larger than global grid.")
        finally:
            ds.close()

        return {
            "store_path": paths.fields_zarr.replace("\\", "/"),
            "index_path": paths.fields_index_json.replace("\\", "/"),
            "index_sha256": sha256_file(paths.fields_index_json),
            "logical_checksum": _logical_volume_checksum(tracer_last_step),
            "zarr_version": cfg.zarr_version,
            "append_supported": bool(cfg.append_supported),
            "dims": ds_dims,
            "resumed_from_t": resume_info.nt,
            "roi_applied": roi is not None,
            "roi": (roi.model_dump(mode="json") if roi is not None else None),
        }

    def run_cycle(self, request: TwinRunRequest) -> TwinRunResponse:
        scenario_path = Path(request.scenario_path)
        era5_path = Path(request.inputs.era5_path)
        if not scenario_path.exists():
            raise FileNotFoundError(f"Scenario file not found: {scenario_path.as_posix()}")
        if not era5_path.exists():
            raise FileNotFoundError(f"ERA5 file not found: {era5_path.as_posix()}")

        scenario_sha = sha256_file(scenario_path)
        era5_sha = sha256_file(era5_path)
        era5_summary = self._read_era5_summary(era5_path)
        code_sha = _git_sha()
        grid_signature = {
            "ny": self.simulation_engine.grid.lat_cells,
            "nx": self.simulation_engine.grid.lon_cells,
            "crs": "EPSG:4326",
        }
        roi = self._resolve_roi(request)
        extra_signature: dict[str, Any] = {"mode": request.mode}
        if request.mode == "volume3d":
            extra_signature["volume"] = request.volume.model_dump(mode="json")
        if roi is not None:
            extra_signature["roi"] = roi.model_dump(mode="json")

        ids = make_run_ids(
            scenario_sha=scenario_sha,
            seed=request.seed,
            overrides_patch=request.overrides_patch,
            era5_sha=era5_sha,
            grid_signature=grid_signature,
            code_sha=code_sha,
            extra_signature=extra_signature,
        )
        store = ArtifactStore(outputs_root=request.outputs.outputs_root)
        paths = store.run_paths(ids.run_id)
        store.ensure_dirs(paths)

        context = CycleContext(
            ids=ids,
            paths=paths,
            ny=self.simulation_engine.grid.lat_cells,
            nx=self.simulation_engine.grid.lon_cells,
            crs="EPSG:4326",
        )

        started_at = datetime.now(timezone.utc).isoformat()
        start_perf = perf_counter()
        scenario_request = load_scenario_request(
            scenario_path=request.scenario_path,
            seed=request.seed,
            overrides_patch=request.overrides_patch,
        )
        result = simulate_forward(self.simulation_engine, scenario_request)
        features = build_features(result, ny=context.ny, nx=context.nx, crs=context.crs)
        volume_info: dict[str, Any] | None = None
        if request.mode == "volume3d":
            volume_info = self._write_volume_artifacts(
                store=store,
                paths=paths,
                request=request,
                scenario_request=scenario_request,
                context=context,
                result=result,
                era5_summary=era5_summary,
            )

        store.atomic_write_text(paths.features_json, canonical_dumps(features))
        feature_sha = sha256_file(paths.features_json)

        run_log = [
            f"run_id={ids.run_id}",
            f"semantic_id={ids.semantic_id}",
            f"scenario={request.scenario_path}",
            f"seed={request.seed}",
            f"era5_summary={canonical_dumps(era5_summary)}",
            f"feature_sha={feature_sha}",
        ]
        if volume_info is not None:
            run_log.append(f"volume_store={volume_info['store_path']}")
            run_log.append(f"volume_logical_sha256={volume_info['logical_checksum']}")
            if volume_info.get("roi") is not None:
                run_log.append(f"volume_roi={canonical_dumps(volume_info['roi'])}")
        store.atomic_write_text(paths.run_log, "\n".join(run_log))

        finished_at = datetime.now(timezone.utc).isoformat()
        manifest: dict[str, Any] = {
            "ids": {
                "semantic_id": ids.semantic_id,
                "run_id": ids.run_id,
            },
            "scenario": {
                "path": request.scenario_path.replace("\\", "/"),
                "sha256": scenario_sha,
            },
            "rng": {
                "seed": request.seed,
                "member_index": 0,
            },
            "overrides": {
                "json_patch": request.overrides_patch,
            },
            "inputs": {
                "era5": {
                    "path": request.inputs.era5_path.replace("\\", "/"),
                    "sha256": era5_sha,
                    "summary": era5_summary,
                }
            },
            "grid": {
                "type": "uniform_latlon",
                "ny": context.ny,
                "nx": context.nx,
                "cell_deg": [360.0 / context.nx, 180.0 / context.ny],
                "crs": context.crs,
                "origin": [-180.0, 90.0],
                "row_order": "north_to_south",
            },
            "state_schema": {
                "N": {"shape": [context.ny * context.nx, 3], "dtype": "float64"},
                "Z": {"shape": [context.ny * context.nx, 3, 2], "dtype": "float64"},
                "V": {"shape": [context.ny * context.nx, 3, 2], "dtype": "float64"},
            },
            "engine": {
                "components": ["initialization", "demography", "dispersal", "adaptation", "step"],
                "steps": scenario_request.steps,
            },
            "metrics": {
                "mean_habitat": result.mean_habitat,
                "mean_biodiversity": result.mean_biodiversity,
                "mean_human_pressure": result.mean_human_pressure,
                "mean_uncertainty": result.mean_uncertainty,
                "total_intervention_cost": result.total_intervention_cost,
                "applied_interventions": result.applied_interventions,
            },
            "artifacts": {
                "features": {"path": paths.features_json.replace("\\", "/"), "sha256": feature_sha},
                "qa": {"path": paths.qa_json.replace("\\", "/")},
                "checksums": {"path": paths.checksums_json.replace("\\", "/")},
                "logs": {"path": paths.run_log.replace("\\", "/")},
            },
            "code": {
                "git_sha": code_sha,
                "dirty": _is_dirty(),
                "python": platform.python_version(),
            },
            "timestamps": {
                "started_at": started_at,
                "finished_at": finished_at,
            },
        }
        if volume_info is not None:
            manifest["volume_store"] = "fields.zarr"
            manifest["volume_format"] = f"zarr-v{volume_info['zarr_version']}"
            manifest["volume_dims"] = ["t", "z", "y", "x"]
            manifest["outputs"] = {
                "volume_store": "fields.zarr",
                "volume_index": "fields_index.json",
                "volume_format": f"zarr-v{volume_info['zarr_version']}",
                "volume_dims": ["t", "z", "y", "x"],
                "volume_roi_applied": bool(volume_info.get("roi_applied", False)),
                "volume_roi": volume_info.get("roi"),
            }
            manifest["artifacts"]["volume"] = {
                "path": volume_info["store_path"],
                "index_path": volume_info["index_path"],
                "logical_checksum": volume_info["logical_checksum"],
                "dims": volume_info["dims"],
            }
            if volume_info.get("roi") is not None:
                manifest["artifacts"]["volume"]["roi"] = volume_info["roi"]
        store.atomic_write_text(paths.manifest_json, canonical_dumps(manifest))
        manifest_sha = sha256_file(paths.manifest_json)

        runtime_seconds = perf_counter() - start_perf
        qa_card = build_qa_card(
            run_id=ids.run_id,
            semantic_id=ids.semantic_id,
            result=result,
            runtime_seconds=runtime_seconds,
            features_sha256=feature_sha,
            manifest_sha256=manifest_sha,
            volume_backend=(
                {
                    "status": "ok",
                    "pass": True,
                    "store": volume_info["store_path"],
                    "zarr_version": volume_info["zarr_version"],
                    "consolidated": False,
                    "append_supported": volume_info["append_supported"],
                    "roi_applied": bool(volume_info.get("roi_applied", False)),
                }
                if volume_info is not None
                else None
            ),
        )
        store.atomic_write_text(paths.qa_json, canonical_dumps(qa_card))
        qa_sha = sha256_file(paths.qa_json)

        checksums = {
            "scenario_sha256": scenario_sha,
            "era5_sha256": era5_sha,
            "features_sha256": feature_sha,
            "manifest_sha256": manifest_sha,
            "qa_sha256": qa_sha,
        }
        if volume_info is not None:
            checksums["fields_index_sha256"] = volume_info["index_sha256"]
            checksums["volume_logical_sha256"] = volume_info["logical_checksum"]
        store.atomic_write_text(paths.checksums_json, canonical_dumps(checksums))
        return TwinRunResponse(
            run_id=ids.run_id,
            semantic_id=ids.semantic_id,
            artifact_root=paths.root.replace("\\", "/"),
            manifest_path=paths.manifest_json.replace("\\", "/"),
            features_path=paths.features_json.replace("\\", "/"),
            qa_path=paths.qa_json.replace("\\", "/"),
            checksums_path=paths.checksums_json.replace("\\", "/"),
            volume_store_path=(volume_info["store_path"] if volume_info is not None else None),
            volume_index_path=(volume_info["index_path"] if volume_info is not None else None),
            roi_applied=(bool(volume_info.get("roi_applied", False)) if volume_info is not None else False),
            roi=(volume_info.get("roi") if volume_info is not None else None),
        )

    @staticmethod
    def _volume_paths(*, run_id: str, outputs_root: str) -> tuple[Path, Path]:
        store = ArtifactStore(outputs_root=outputs_root)
        store_path = store.volume_store_path(run_id)
        index_path = store.volume_index_path(run_id)
        if not store_path.exists():
            raise FileNotFoundError(
                f"Volume store not found for run '{run_id}': {store_path.as_posix()}"
            )
        if not index_path.exists():
            raise FileNotFoundError(
                f"Volume index not found for run '{run_id}': {index_path.as_posix()}"
            )
        return store_path, index_path

    @staticmethod
    def _load_fields_index(index_path: Path) -> dict[str, Any]:
        try:
            payload = json.loads(index_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid fields_index.json at {index_path.as_posix()}: {exc.msg}") from exc
        if not isinstance(payload, dict):
            raise ValueError(f"Invalid fields_index.json at {index_path.as_posix()}: root must be JSON object.")
        fields = payload.get("fields")
        if not isinstance(fields, list):
            raise ValueError(f"Invalid fields_index.json at {index_path.as_posix()}: missing 'fields' list.")
        return payload

    @staticmethod
    def _index_fields(payload: dict[str, Any]) -> set[str]:
        names: set[str] = set()
        for item in payload.get("fields", []):
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            if isinstance(name, str) and name:
                names.add(name)
        return names

    @staticmethod
    def _validate_index(value: int, *, size: int, dim: str) -> None:
        if size <= 0:
            raise ValueError(f"Volume dimension '{dim}' is empty.")
        if value < 0 or value >= size:
            raise ValueError(f"'{dim}' index out of range: {value} (valid range: 0..{size - 1}).")

    @staticmethod
    def _validate_stride(value: int, *, name: str) -> int:
        if value <= 0:
            raise ValueError(f"'{name}' must be > 0.")
        return int(value)

    @staticmethod
    def _normalize_longitude(value: float) -> float:
        return ((float(value) + 180.0) % 360.0) - 180.0

    @staticmethod
    def _nearest_index(coords: np.ndarray, target: float, *, cyclic: bool = False) -> int:
        if coords.ndim != 1 or coords.size == 0:
            raise ValueError("Coordinate axis must be a non-empty 1D array.")
        deltas = np.abs(coords - target)
        if cyclic:
            deltas = np.minimum(deltas, 360.0 - deltas)
        return int(np.argmin(deltas))

    def _resolve_xy_indices(
        self,
        ds: xr.Dataset,
        *,
        y: int,
        x: int,
        lat: float | None,
        lon: float | None,
    ) -> tuple[int, int]:
        sizes = ds.sizes
        y_size = int(sizes.get("y", 0))
        x_size = int(sizes.get("x", 0))
        if (lat is None) ^ (lon is None):
            raise ValueError("Both 'lat' and 'lon' must be provided together for coordinate-based selection.")
        if lat is None and lon is None:
            self._validate_index(y, size=y_size, dim="y")
            self._validate_index(x, size=x_size, dim="x")
            return y, x

        if "y" not in ds.coords or "x" not in ds.coords:
            raise ValueError("Volume store is missing 'y'/'x' coordinates.")

        y_coords = np.asarray(ds["y"].values, dtype=np.float64)
        x_coords = np.asarray(ds["x"].values, dtype=np.float64)
        lon_norm = self._normalize_longitude(float(lon))
        y_idx = self._nearest_index(y_coords, float(lat), cyclic=False)
        x_idx = self._nearest_index(x_coords, lon_norm, cyclic=True)
        return y_idx, x_idx

    def _resolve_xy_window(
        self,
        ds: xr.Dataset,
        *,
        y_start: int,
        y_stop: int | None,
        x_start: int,
        x_stop: int | None,
        lat: float | None,
        lon: float | None,
        radius: int | None,
    ) -> tuple[int, int, int, int]:
        sizes = ds.sizes
        y_size = int(sizes.get("y", 0))
        x_size = int(sizes.get("x", 0))

        has_geo_window = lat is not None or lon is not None or radius is not None
        if not has_geo_window:
            y0, y1 = self._normalize_slice(y_start, y_stop, size=y_size, dim="y")
            x0, x1 = self._normalize_slice(x_start, x_stop, size=x_size, dim="x")
            return y0, y1, x0, x1

        if lat is None or lon is None or radius is None:
            raise ValueError("Coordinate window requires 'lat', 'lon', and 'radius' together.")
        if radius < 0:
            raise ValueError("'radius' must be >= 0.")
        if y_start != 0 or y_stop is not None or x_start != 0 or x_stop is not None:
            raise ValueError("Do not combine 'lat/lon/radius' with explicit 'y_*' or 'x_*' bounds.")

        y_center, x_center = self._resolve_xy_indices(ds, y=0, x=0, lat=lat, lon=lon)
        radius_i = int(radius)
        y0 = max(0, y_center - radius_i)
        y1 = min(y_size, y_center + radius_i + 1)
        x0 = max(0, x_center - radius_i)
        x1 = min(x_size, x_center + radius_i + 1)
        return y0, y1, x0, x1

    @staticmethod
    def _normalize_slice(start: int, stop: int | None, *, size: int, dim: str) -> tuple[int, int]:
        if size <= 0:
            raise ValueError(f"Volume dimension '{dim}' is empty.")
        if start < 0:
            raise ValueError(f"'{dim}_start' must be >= 0.")
        effective_stop = size if stop is None else stop
        if effective_stop > size:
            raise ValueError(f"'{dim}_stop' must be <= {size}.")
        if start >= size:
            raise ValueError(f"'{dim}_start' must be < {size}.")
        if effective_stop <= start:
            raise ValueError(f"'{dim}_stop' must be greater than '{dim}_start'.")
        return start, effective_stop

    @staticmethod
    def _open_volume_dataset(store_path: Path) -> xr.Dataset:
        info = get_resume_info(store_path)
        if not info.exists:
            raise FileNotFoundError(f"Volume store missing at {store_path.as_posix()}")
        consolidated = False if info.zarr_format == 3 else None
        return xr.open_zarr(str(store_path), consolidated=consolidated, chunks=None)

    def _read_volume_cube_dense(
        self,
        *,
        run_id: str,
        field: str,
        t_start: int,
        t_stop: int | None,
        z_start: int,
        z_stop: int | None,
        y_start: int,
        y_stop: int | None,
        x_start: int,
        x_stop: int | None,
        lat: float | None,
        lon: float | None,
        radius: int | None,
        t_stride: int,
        z_stride: int,
        y_stride: int,
        x_stride: int,
        max_values: int,
        outputs_root: str,
    ) -> dict[str, Any]:
        if not field:
            raise ValueError("'field' is required.")
        if max_values <= 0:
            raise ValueError("'max_values' must be > 0.")

        store_path, index_path = self._volume_paths(run_id=run_id, outputs_root=outputs_root)
        fields_index = self._load_fields_index(index_path)
        expected_fields = self._index_fields(fields_index)
        if expected_fields and field not in expected_fields:
            raise ValueError(f"Field '{field}' is not declared in fields_index.json for run '{run_id}'.")

        ds = self._open_volume_dataset(store_path)
        try:
            if field not in ds.data_vars:
                raise ValueError(f"Field '{field}' not found in volume store for run '{run_id}'.")
            sizes = ds.sizes
            t0, t1 = self._normalize_slice(t_start, t_stop, size=int(sizes.get("t", 0)), dim="t")
            z0, z1 = self._normalize_slice(z_start, z_stop, size=int(sizes.get("z", 0)), dim="z")
            y0, y1, x0, x1 = self._resolve_xy_window(
                ds,
                y_start=y_start,
                y_stop=y_stop,
                x_start=x_start,
                x_stop=x_stop,
                lat=lat,
                lon=lon,
                radius=radius,
            )

            t_stride = self._validate_stride(t_stride, name="t_stride")
            z_stride = self._validate_stride(z_stride, name="z_stride")
            y_stride = self._validate_stride(y_stride, name="y_stride")
            x_stride = self._validate_stride(x_stride, name="x_stride")
            t_slice = slice(t0, t1, t_stride)
            z_slice = slice(z0, z1, z_stride)
            y_slice = slice(y0, y1, y_stride)
            x_slice = slice(x0, x1, x_stride)

            value_count = (
                len(range(t0, t1, t_stride))
                * len(range(z0, z1, z_stride))
                * len(range(y0, y1, y_stride))
                * len(range(x0, x1, x_stride))
            )
            if value_count > max_values:
                raise ValueError(
                    f"Requested cube has {value_count} values, exceeds max_values={max_values}."
                )

            cube = (
                ds[field]
                .isel(
                    t=t_slice,
                    z=z_slice,
                    y=y_slice,
                    x=x_slice,
                )
                .transpose("t", "z", "y", "x")
                .values
            )
            t_coords = np.asarray(ds["t"].isel(t=t_slice).values, dtype=np.float64)
            z_coords = np.asarray(ds["z"].isel(z=z_slice).values, dtype=np.float64)
            y_coords = np.asarray(ds["y"].isel(y=y_slice).values, dtype=np.float64)
            x_coords = np.asarray(ds["x"].isel(x=x_slice).values, dtype=np.float64)
        finally:
            ds.close()

        return {
            "run_id": run_id,
            "field": field,
            "slices": {
                "t": [t0, t1],
                "z": [z0, z1],
                "y": [y0, y1],
                "x": [x0, x1],
            },
            "shape": {
                "t": int(t_coords.size),
                "z": int(z_coords.size),
                "y": int(y_coords.size),
                "x": int(x_coords.size),
            },
            "t_coords": t_coords,
            "z_coords": z_coords,
            "y_coords": y_coords,
            "x_coords": x_coords,
            "values": np.asarray(cube, dtype=np.float32),
        }

    def get_volume_field(
        self,
        *,
        run_id: str,
        field: str,
        t: int = 0,
        z: int = 0,
        y_stride: int = 1,
        x_stride: int = 1,
        outputs_root: str = "outputs",
    ) -> VolumeFieldResponse:
        if not field:
            raise ValueError("'field' is required.")
        store_path, index_path = self._volume_paths(run_id=run_id, outputs_root=outputs_root)
        fields_index = self._load_fields_index(index_path)
        expected_fields = self._index_fields(fields_index)
        if expected_fields and field not in expected_fields:
            raise ValueError(f"Field '{field}' is not declared in fields_index.json for run '{run_id}'.")

        ds = self._open_volume_dataset(store_path)
        try:
            if field not in ds.data_vars:
                raise ValueError(f"Field '{field}' not found in volume store for run '{run_id}'.")
            for coord in ("y", "x"):
                if coord not in ds.coords:
                    raise ValueError(f"Volume store is missing '{coord}' coordinates.")
            sizes = ds.sizes
            t_size = int(sizes.get("t", 0))
            z_size = int(sizes.get("z", 0))
            self._validate_index(t, size=t_size, dim="t")
            self._validate_index(z, size=z_size, dim="z")
            y_stride = self._validate_stride(y_stride, name="y_stride")
            x_stride = self._validate_stride(x_stride, name="x_stride")

            y_slice = slice(0, None, y_stride)
            x_slice = slice(0, None, x_stride)
            field_2d = ds[field].isel(t=t, z=z, y=y_slice, x=x_slice).values
            y_coords = ds["y"].isel(y=y_slice).values.tolist()
            x_coords = ds["x"].isel(x=x_slice).values.tolist()
        finally:
            ds.close()

        values = np.asarray(field_2d, dtype=np.float64).tolist()
        return VolumeFieldResponse(
            run_id=run_id,
            field=field,
            t_index=t,
            z_index=z,
            shape={"y": len(y_coords), "x": len(x_coords)},
            y_coords=y_coords,
            x_coords=x_coords,
            values=values,
        )

    def get_volume_profile(
        self,
        *,
        run_id: str,
        field: str,
        t: int = 0,
        y: int = 0,
        x: int = 0,
        lat: float | None = None,
        lon: float | None = None,
        z_stride: int = 1,
        outputs_root: str = "outputs",
    ) -> VolumeProfileResponse:
        if not field:
            raise ValueError("'field' is required.")
        store_path, index_path = self._volume_paths(run_id=run_id, outputs_root=outputs_root)
        fields_index = self._load_fields_index(index_path)
        expected_fields = self._index_fields(fields_index)
        if expected_fields and field not in expected_fields:
            raise ValueError(f"Field '{field}' is not declared in fields_index.json for run '{run_id}'.")

        ds = self._open_volume_dataset(store_path)
        try:
            if field not in ds.data_vars:
                raise ValueError(f"Field '{field}' not found in volume store for run '{run_id}'.")
            if "z" not in ds.coords:
                raise ValueError("Volume store is missing 'z' coordinates.")
            sizes = ds.sizes
            t_size = int(sizes.get("t", 0))
            self._validate_index(t, size=t_size, dim="t")
            y, x = self._resolve_xy_indices(ds, y=y, x=x, lat=lat, lon=lon)
            z_stride = self._validate_stride(z_stride, name="z_stride")

            z_slice = slice(0, None, z_stride)
            profile = ds[field].isel(t=t, y=y, x=x, z=z_slice).values
            z_coords = ds["z"].isel(z=z_slice).values.tolist()
        finally:
            ds.close()

        return VolumeProfileResponse(
            run_id=run_id,
            field=field,
            t_index=t,
            y_index=y,
            x_index=x,
            z_coords=z_coords,
            values=np.asarray(profile, dtype=np.float64).tolist(),
        )

    def get_volume_cube(
        self,
        *,
        run_id: str,
        field: str,
        t_start: int = 0,
        t_stop: int | None = None,
        z_start: int = 0,
        z_stop: int | None = None,
        y_start: int = 0,
        y_stop: int | None = None,
        x_start: int = 0,
        x_stop: int | None = None,
        lat: float | None = None,
        lon: float | None = None,
        radius: int | None = None,
        t_stride: int = 1,
        z_stride: int = 1,
        y_stride: int = 1,
        x_stride: int = 1,
        max_values: int = 200_000,
        outputs_root: str = "outputs",
    ) -> VolumeCubeResponse:
        cube_data = self._read_volume_cube_dense(
            run_id=run_id,
            field=field,
            t_start=t_start,
            t_stop=t_stop,
            z_start=z_start,
            z_stop=z_stop,
            y_start=y_start,
            y_stop=y_stop,
            x_start=x_start,
            x_stop=x_stop,
            lat=lat,
            lon=lon,
            radius=radius,
            t_stride=t_stride,
            z_stride=z_stride,
            y_stride=y_stride,
            x_stride=x_stride,
            max_values=max_values,
            outputs_root=outputs_root,
        )

        return VolumeCubeResponse(
            run_id=cube_data["run_id"],
            field=cube_data["field"],
            slices=cube_data["slices"],
            shape=cube_data["shape"],
            t_coords=cube_data["t_coords"].tolist(),
            z_coords=cube_data["z_coords"].tolist(),
            y_coords=cube_data["y_coords"].tolist(),
            x_coords=cube_data["x_coords"].tolist(),
            values=np.asarray(cube_data["values"], dtype=np.float64).tolist(),
        )

    def get_volume_cube_binary(
        self,
        *,
        run_id: str,
        field: str,
        t_start: int = 0,
        t_stop: int | None = None,
        z_start: int = 0,
        z_stop: int | None = None,
        y_start: int = 0,
        y_stop: int | None = None,
        x_start: int = 0,
        x_stop: int | None = None,
        lat: float | None = None,
        lon: float | None = None,
        radius: int | None = None,
        t_stride: int = 1,
        z_stride: int = 1,
        y_stride: int = 1,
        x_stride: int = 1,
        max_values: int = 200_000,
        binary_format: str = "npz",
        value_dtype: str = "float32",
        quantization: str = "none",
        compression: str = "none",
        outputs_root: str = "outputs",
    ) -> tuple[bytes, str, dict[str, str]]:
        if binary_format not in {"npz", "npy"}:
            raise ValueError("binary_format must be one of: npz, npy.")
        if value_dtype not in {"float32", "float16"}:
            raise ValueError("value_dtype must be one of: float32, float16.")
        if quantization not in {"none", "scale_offset"}:
            raise ValueError("quantization must be one of: none, scale_offset.")
        if compression not in {"none", "gzip"}:
            raise ValueError("compression must be one of: none, gzip.")

        cube_data = self._read_volume_cube_dense(
            run_id=run_id,
            field=field,
            t_start=t_start,
            t_stop=t_stop,
            z_start=z_start,
            z_stop=z_stop,
            y_start=y_start,
            y_stop=y_stop,
            x_start=x_start,
            x_stop=x_stop,
            lat=lat,
            lon=lon,
            radius=radius,
            t_stride=t_stride,
            z_stride=z_stride,
            y_stride=y_stride,
            x_stride=x_stride,
            max_values=max_values,
            outputs_root=outputs_root,
        )

        values_f32 = np.asarray(cube_data["values"], dtype=np.float32)
        values_typed = (
            values_f32.astype(np.float16, copy=False)
            if value_dtype == "float16"
            else values_f32.astype(np.float32, copy=False)
        )
        stored_values: np.ndarray
        scale = 1.0
        offset = 0.0
        stored_dtype = value_dtype
        if quantization == "scale_offset":
            min_v = float(np.nanmin(values_typed))
            max_v = float(np.nanmax(values_typed))
            if not np.isfinite(min_v) or not np.isfinite(max_v):
                raise ValueError("scale_offset quantization requires finite values.")
            scale = (max_v - min_v) / 65535.0 if max_v > min_v else 1.0
            offset = min_v
            if scale == 0.0:
                scale = 1.0
            stored_values = np.clip(np.rint((values_typed - offset) / scale), 0, 65535).astype(np.uint16)
            stored_dtype = "uint16"
        else:
            stored_values = values_typed

        filename = f"{run_id}_{field}_cube.{binary_format}"
        buffer = BytesIO()
        if binary_format == "npy":
            np.save(buffer, stored_values, allow_pickle=False)
        else:
            meta = {
                "run_id": cube_data["run_id"],
                "field": cube_data["field"],
                "slices": cube_data["slices"],
                "shape": cube_data["shape"],
                "value_dtype": value_dtype,
                "quantization": quantization,
                "stored_dtype": stored_dtype,
                "scale": scale,
                "offset": offset,
            }
            np.savez_compressed(
                buffer,
                values=stored_values,
                t_coords=cube_data["t_coords"],
                z_coords=cube_data["z_coords"],
                y_coords=cube_data["y_coords"],
                x_coords=cube_data["x_coords"],
                meta_json=np.asarray(json.dumps(meta), dtype=np.str_),
            )
        payload = buffer.getvalue()
        if compression == "gzip":
            payload = gzip.compress(payload)
            filename = f"{filename}.gz"

        headers = {
            "x-volume-binary-format": binary_format,
            "x-volume-value-dtype": value_dtype,
            "x-volume-quantization": quantization,
            "x-volume-stored-dtype": stored_dtype,
            "x-volume-compression": compression,
        }
        if quantization == "scale_offset":
            headers["x-volume-scale"] = f"{scale:.12g}"
            headers["x-volume-offset"] = f"{offset:.12g}"
        return payload, filename, headers

    def get_run_manifest(self, *, run_id: str, outputs_root: str = "outputs") -> dict[str, Any]:
        manifest_path = Path(outputs_root) / "runs" / run_id / "manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError(f"Run manifest not found: {manifest_path.as_posix()}")
        with manifest_path.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        if not isinstance(payload, dict):
            raise ValueError("Run manifest must be a JSON object.")
        return payload
