from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from world_twin.models.state import ScenarioRequest, TimelinePoint
from world_twin.simulation.scenario import apply_ecological_feedback, apply_intervention


@dataclass
class TimelineRunResult:
    points: list[TimelinePoint]
    causal_trace: list[str]
    total_intervention_cost: float
    applied_interventions: int
    mean_habitat: float
    mean_biodiversity: float
    mean_human_pressure: float
    mean_uncertainty: float


class TimelineRunner:
    def run(
        self,
        request: ScenarioRequest,
        rng: np.random.Generator,
        habitat: np.ndarray,
        biodiversity: np.ndarray,
        human_pressure: np.ndarray,
        uncertainty: np.ndarray,
        init_note: str | None,
    ) -> TimelineRunResult:
        causal_trace: list[str] = []
        if init_note:
            causal_trace.append(init_note)

        cumulative_intervention_cost = 0.0
        applied_interventions = 0
        points: list[TimelinePoint] = []

        for step in range(request.steps):
            habitat = np.clip(habitat + rng.normal(0.0, 0.01, habitat.shape), 0.0, 1.0)
            biodiversity = np.clip(biodiversity + rng.normal(0.0, 0.008, biodiversity.shape), 0.0, 1.0)
            human_pressure = np.clip(human_pressure + rng.normal(0.0, 0.01, human_pressure.shape), 0.0, 1.0)
            uncertainty = np.clip(uncertainty + rng.normal(0.0, 0.005, uncertainty.shape), 0.0, 1.0)

            habitat, biodiversity, human_pressure = apply_ecological_feedback(
                habitat, biodiversity, human_pressure
            )

            for intervention in request.interventions:
                habitat, biodiversity, human_pressure, uncertainty, cost_delta, applied, note = apply_intervention(
                    habitat,
                    biodiversity,
                    human_pressure,
                    uncertainty,
                    intervention,
                    step,
                )
                if applied:
                    cumulative_intervention_cost += cost_delta
                    applied_interventions += 1
                    causal_trace.append(f"step={step}: {note} [cost+{cost_delta:.3f}]")

            points.append(
                TimelinePoint(
                    step=step,
                    mean_habitat=float(habitat.mean()),
                    mean_biodiversity=float(biodiversity.mean()),
                    mean_human_pressure=float(human_pressure.mean()),
                    mean_uncertainty=float(uncertainty.mean()),
                    cumulative_intervention_cost=float(cumulative_intervention_cost),
                )
            )

        return TimelineRunResult(
            points=points,
            causal_trace=causal_trace[:20],
            total_intervention_cost=float(cumulative_intervention_cost),
            applied_interventions=applied_interventions,
            mean_habitat=float(habitat.mean()),
            mean_biodiversity=float(biodiversity.mean()),
            mean_human_pressure=float(human_pressure.mean()),
            mean_uncertainty=float(uncertainty.mean()),
        )
