from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from world_twin.models.state import ScenarioRequest
from world_twin.simulation.grid import Grid
from world_twin.simulation.state import (
    GROUP_BIODIVERSITY,
    GROUP_HABITAT,
    GROUP_HUMAN_PRESSURE,
    SimulationState,
)


class StateInitializer:
    def __init__(self, grid: Grid, processed_root: Path) -> None:
        self.grid = grid
        self.processed_root = processed_root

    def _load_feature_cells(self, request: ScenarioRequest) -> list[dict[str, float]] | None:
        feature_path: Path | None = None
        if request.feature_file:
            feature_path = Path(request.feature_file)
        elif request.feature_run_id:
            feature_path = self.processed_root / request.feature_run_id / "features.json"

        if not feature_path or not feature_path.exists():
            return None

        with feature_path.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        cells = payload.get("cells", []) if isinstance(payload, dict) else []
        if not isinstance(cells, list):
            return None
        valid_cells = [
            c
            for c in cells
            if isinstance(c, dict)
            and all(k in c for k in ("habitat_suitability", "biodiversity_index", "human_pressure", "uncertainty"))
        ]
        return valid_cells or None

    def initialize_state(
        self,
        rng: np.random.Generator,
        request: ScenarioRequest,
    ) -> tuple[SimulationState, str | None]:
        cell_count = self.grid.size()
        group_count = 3
        trait_count = 2
        cells = self._load_feature_cells(request)

        if cells:
            mean_habitat = float(np.mean([float(c["habitat_suitability"]) for c in cells]))
            mean_biodiversity = float(np.mean([float(c["biodiversity_index"]) for c in cells]))
            mean_pressure = float(np.mean([float(c["human_pressure"]) for c in cells]))
            mean_uncertainty = float(np.mean([float(c["uncertainty"]) for c in cells]))

            habitat = np.clip(rng.normal(mean_habitat, 0.03, size=cell_count), 0.0, 1.0)
            biodiversity = np.clip(rng.normal(mean_biodiversity, 0.03, size=cell_count), 0.0, 1.0)
            human_pressure = np.clip(rng.normal(mean_pressure, 0.03, size=cell_count), 0.0, 1.0)
            uncertainty = np.clip(
                rng.normal(mean_uncertainty, 0.02, size=(cell_count, group_count, trait_count)),
                0.0,
                1.0,
            )
            note = f"Initialized from processed features ({len(cells)} cells)."
        else:
            habitat = self.grid.random_field(rng, 0.3, 0.9).reshape(-1)
            biodiversity = self.grid.random_field(rng, 0.2, 0.95).reshape(-1)
            human_pressure = self.grid.random_field(rng, 0.05, 0.7).reshape(-1)
            uncertainty = self.grid.random_field(rng, 0.1, 0.6).reshape(-1)
            uncertainty = np.repeat(uncertainty[:, None, None], group_count * trait_count, axis=1).reshape(
                cell_count, group_count, trait_count
            )
            note = None

        N = np.zeros((cell_count, group_count), dtype=np.float64)
        N[:, GROUP_HABITAT] = habitat
        N[:, GROUP_BIODIVERSITY] = biodiversity
        N[:, GROUP_HUMAN_PRESSURE] = human_pressure

        Z = np.zeros((cell_count, group_count, trait_count), dtype=np.float64)
        Z[:, :, 0] = np.clip(0.5 + 0.15 * (N - 0.5), 0.0, 1.0)
        Z[:, :, 1] = np.clip(rng.normal(0.5, 0.08, size=(cell_count, group_count)), 0.0, 1.0)

        V = np.array(uncertainty, dtype=np.float64, copy=True)
        state = SimulationState(N=N, Z=Z, V=V)
        state.clamp_()
        return state, note

    def initialize(
        self, rng: np.random.Generator, request: ScenarioRequest
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, str | None]:
        """Backward-compatible initializer for existing tests and adapters."""
        state, note = self.initialize_state(rng=rng, request=request)
        habitat = state.N[:, GROUP_HABITAT].reshape(self.grid.lat_cells, self.grid.lon_cells)
        biodiversity = state.N[:, GROUP_BIODIVERSITY].reshape(self.grid.lat_cells, self.grid.lon_cells)
        human_pressure = state.N[:, GROUP_HUMAN_PRESSURE].reshape(self.grid.lat_cells, self.grid.lon_cells)
        uncertainty = state.V.mean(axis=(1, 2)).reshape(self.grid.lat_cells, self.grid.lon_cells)
        return habitat, biodiversity, human_pressure, uncertainty, note
