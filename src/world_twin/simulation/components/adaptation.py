from __future__ import annotations

import numpy as np

from world_twin.simulation.state import SimulationState


def apply_adaptation(
    state: SimulationState,
    env: dict[str, np.ndarray | float | str],
    params: dict[str, float],
    rng: np.random.Generator,
) -> None:
    eta = float(params.get("adaptation_rate", 0.06))
    noise_sigma = float(params.get("adaptation_noise", 0.01))
    disturbance = float(env.get("disturbance", 0.02))
    trait_target = np.array(env.get("trait_target", np.array([0.5, 0.5], dtype=np.float64)), dtype=np.float64)

    target = trait_target.reshape(1, 1, -1)
    noise = rng.normal(0.0, noise_sigma, size=state.Z.shape)
    state.Z += eta * (target - state.Z) + noise

    variance_decay = max(0.0, 1.0 - eta * 0.5)
    variance_inflation = disturbance * 0.04
    state.V = state.V * variance_decay + variance_inflation
    state.clamp_()

