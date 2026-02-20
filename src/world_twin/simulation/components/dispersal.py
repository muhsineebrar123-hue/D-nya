from __future__ import annotations

import numpy as np

from world_twin.simulation.grid import Grid
from world_twin.simulation.state import SimulationState


def apply_dispersal(state: SimulationState, grid: Grid, params: dict[str, float]) -> None:
    rate = float(params.get("dispersal_rate", 0.08))
    if rate <= 0.0:
        return

    ptr = grid.neighbor_ptr
    idx = grid.neighbor_index
    row_ids = grid.neighbor_row_ids
    degree = np.diff(ptr).astype(np.float64)

    neighbor_values = state.N[idx]
    neighbor_sums = np.zeros_like(state.N)
    np.add.at(neighbor_sums, row_ids, neighbor_values)
    neighbor_means = neighbor_sums / degree[:, None]

    state.N = (1.0 - rate) * state.N + rate * neighbor_means
    np.clip(state.N, 0.0, 1.0, out=state.N)

