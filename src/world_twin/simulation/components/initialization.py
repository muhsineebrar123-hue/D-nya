from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from world_twin.models.state import ScenarioRequest
from world_twin.simulation.grid import Grid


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

    def initialize(
        self, rng: np.random.Generator, request: ScenarioRequest
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, str | None]:
        cells = self._load_feature_cells(request)
        if cells:
            mean_habitat = float(np.mean([float(c["habitat_suitability"]) for c in cells]))
            mean_biodiversity = float(np.mean([float(c["biodiversity_index"]) for c in cells]))
            mean_pressure = float(np.mean([float(c["human_pressure"]) for c in cells]))
            mean_uncertainty = float(np.mean([float(c["uncertainty"]) for c in cells]))

            habitat = np.clip(rng.normal(mean_habitat, 0.03, size=(self.grid.lat_cells, self.grid.lon_cells)), 0.0, 1.0)
            biodiversity = np.clip(
                rng.normal(mean_biodiversity, 0.03, size=(self.grid.lat_cells, self.grid.lon_cells)), 0.0, 1.0
            )
            human_pressure = np.clip(
                rng.normal(mean_pressure, 0.03, size=(self.grid.lat_cells, self.grid.lon_cells)), 0.0, 1.0
            )
            uncertainty = np.clip(
                rng.normal(mean_uncertainty, 0.02, size=(self.grid.lat_cells, self.grid.lon_cells)), 0.0, 1.0
            )
            note = f"Initialized from processed features ({len(cells)} cells)."
            return habitat, biodiversity, human_pressure, uncertainty, note

        habitat = self.grid.random_field(rng, 0.3, 0.9)
        biodiversity = self.grid.random_field(rng, 0.2, 0.95)
        human_pressure = self.grid.random_field(rng, 0.05, 0.7)
        uncertainty = self.grid.random_field(rng, 0.1, 0.6)
        return habitat, biodiversity, human_pressure, uncertainty, None
