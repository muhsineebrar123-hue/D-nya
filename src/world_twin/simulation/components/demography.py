from __future__ import annotations

import numpy as np

from world_twin.simulation.state import SimulationState


def apply_demography(
    state: SimulationState,
    env: dict[str, np.ndarray | float | str],
    params: dict[str, float],
) -> None:
    growth_rate = float(params.get("demography_rate", 0.05))
    mortality_rate = float(params.get("mortality_rate", 0.03))
    carrying_capacity = float(env.get("carrying_capacity", 0.9))
    disturbance = float(env.get("disturbance", 0.02))

    growth = growth_rate * state.N * (1.0 - (state.N / max(carrying_capacity, 1e-6)))
    mortality = (mortality_rate + disturbance * 0.25) * state.N
    state.N += growth - mortality
    np.clip(state.N, 0.0, 1.0, out=state.N)
