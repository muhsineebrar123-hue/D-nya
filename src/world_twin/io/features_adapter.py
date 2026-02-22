from __future__ import annotations

from world_twin.models.state import ScenarioResult


def scenario_result_to_canonical_features(result: ScenarioResult, *, ny: int, nx: int, crs: str = "EPSG:4326") -> dict:
    def _grid_fill(value: float) -> list[list[float]]:
        return [[float(value) for _ in range(nx)] for _ in range(ny)]

    values = {
        "habitat_suitability": _grid_fill(result.mean_habitat),
        "biodiversity_index": _grid_fill(result.mean_biodiversity),
        "human_pressure": _grid_fill(result.mean_human_pressure),
        "uncertainty": _grid_fill(result.mean_uncertainty),
    }
    fields = [
        {"name": "habitat_suitability", "dtype": "float64", "units": "1", "nodata": None},
        {"name": "biodiversity_index", "dtype": "float64", "units": "1", "nodata": None},
        {"name": "human_pressure", "dtype": "float64", "units": "1", "nodata": None},
        {"name": "uncertainty", "dtype": "float64", "units": "1", "nodata": None},
    ]
    return {
        "grid": {"ny": ny, "nx": nx, "crs": crs},
        "fields": fields,
        "values": values,
        "summary": {"cell_count": ny * nx, "scenario_id": result.scenario_id},
    }

