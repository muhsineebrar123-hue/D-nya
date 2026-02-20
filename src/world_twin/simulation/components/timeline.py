from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from world_twin.models.state import ScenarioRequest
from world_twin.simulation.grid import Grid


@dataclass(frozen=True)
class TimelineTick:
    step: int
    env: dict[str, np.ndarray | float | str]
    params: dict[str, float]


@dataclass(frozen=True)
class CompiledTimeline:
    ticks: tuple[TimelineTick, ...]


def _infer_band(request: ScenarioRequest) -> str:
    raw_band = request.meta.get("band", "mid")
    band = str(raw_band).strip().lower()
    if band not in {"low", "mid", "high"}:
        return "mid"
    return band


def compile_timeline(request: ScenarioRequest, grid: Grid) -> CompiledTimeline:
    band = _infer_band(request)
    warming_rate = {"low": 0.0025, "mid": 0.005, "high": 0.008}[band]
    step_denominator = max(request.steps - 1, 1)

    ticks: list[TimelineTick] = []
    for step in range(request.steps):
        t = step / step_denominator
        warming_shift = warming_rate * t
        disturbance = 0.01 + (0.03 * t) + warming_shift
        carrying_capacity = max(0.35, 0.95 - 0.2 * t - warming_shift)
        trait_target = np.array(
            [
                0.50 + 0.18 * t + warming_shift,
                0.50 - 0.08 * t,
            ],
            dtype=np.float64,
        )

        params = {
            "demography_rate": 0.06,
            "mortality_rate": 0.03 + (0.02 * t),
            "dispersal_rate": float(request.meta.get("dispersal_rate", 0.08)),
            "adaptation_rate": float(request.meta.get("adaptation_rate", 0.06)),
            "adaptation_noise": float(request.meta.get("adaptation_noise", 0.008)),
        }
        env = {
            "band": band,
            "warming_shift": float(warming_shift),
            "disturbance": float(disturbance),
            "carrying_capacity": float(carrying_capacity),
            "trait_target": trait_target,
            "cell_count": float(grid.size()),
        }
        ticks.append(TimelineTick(step=step, env=env, params=params))

    return CompiledTimeline(ticks=tuple(ticks))

