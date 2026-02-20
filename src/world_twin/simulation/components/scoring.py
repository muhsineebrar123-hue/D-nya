from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from world_twin.models.state import CompareRequest, ScenarioResult
from world_twin.simulation.grid import Grid
from world_twin.simulation.state import GROUP_BIODIVERSITY, GROUP_HABITAT, GROUP_HUMAN_PRESSURE, SimulationState


@dataclass
class CompareScoreBreakdown:
    baseline_score: float
    candidate_score: float
    score_delta: float
    weights_used: dict[str, float]
    baseline_intervention_cost: float
    candidate_intervention_cost: float
    delta_intervention_cost: float
    recommendation: str


class CompareScorer:
    @staticmethod
    def _normalize_cost(total_cost: float) -> float:
        # Keep cost penalty bounded in [0, 1) so long timelines do not numerically dominate.
        return float(total_cost / (1.0 + total_cost))

    def score(
        self,
        baseline: ScenarioResult,
        candidate: ScenarioResult,
        request: CompareRequest,
    ) -> CompareScoreBreakdown:
        raw_weights = {
            "habitat": request.habitat_weight,
            "biodiversity": request.biodiversity_weight,
            "human_pressure": request.human_pressure_weight,
            "uncertainty": request.uncertainty_weight,
            "cost": request.cost_weight,
        }
        weight_sum = sum(raw_weights.values())
        if weight_sum <= 0.0:
            weights = {
                "habitat": 0.35,
                "biodiversity": 0.35,
                "human_pressure": 0.2,
                "uncertainty": 0.1,
                "cost": 0.0,
            }
        else:
            weights = {k: v / weight_sum for k, v in raw_weights.items()}

        baseline_cost_penalty = self._normalize_cost(baseline.total_intervention_cost)
        candidate_cost_penalty = self._normalize_cost(candidate.total_intervention_cost)

        baseline_score = (
            weights["habitat"] * baseline.mean_habitat
            + weights["biodiversity"] * baseline.mean_biodiversity
            - weights["human_pressure"] * baseline.mean_human_pressure
            - weights["uncertainty"] * baseline.mean_uncertainty
            - weights["cost"] * baseline_cost_penalty
        )
        candidate_score = (
            weights["habitat"] * candidate.mean_habitat
            + weights["biodiversity"] * candidate.mean_biodiversity
            - weights["human_pressure"] * candidate.mean_human_pressure
            - weights["uncertainty"] * candidate.mean_uncertainty
            - weights["cost"] * candidate_cost_penalty
        )
        score_delta = candidate_score - baseline_score

        recommendation = (
            "Candidate scenario is preferred under current objective weights."
            if score_delta > 0.0
            else "Baseline remains preferred under current objective weights."
        )

        return CompareScoreBreakdown(
            baseline_score=float(baseline_score),
            candidate_score=float(candidate_score),
            score_delta=float(score_delta),
            weights_used={k: float(v) for k, v in weights.items()},
            baseline_intervention_cost=float(baseline.total_intervention_cost),
            candidate_intervention_cost=float(candidate.total_intervention_cost),
            delta_intervention_cost=float(candidate.total_intervention_cost - baseline.total_intervention_cost),
            recommendation=recommendation,
        )


def score(
    state: SimulationState,
    env: dict[str, np.ndarray | float | str],
    grid: Grid,
    tick: int,
) -> tuple[dict[str, float], dict[str, float]]:
    del grid, tick  # reserved for future spatial and temporal weighting

    habitat = np.clip(state.N[:, GROUP_HABITAT], 0.0, 1.0)
    biodiversity = np.clip(state.N[:, GROUP_BIODIVERSITY], 0.0, 1.0)
    human_pressure = np.clip(state.N[:, GROUP_HUMAN_PRESSURE], 0.0, 1.0)
    uncertainty = np.clip(state.V.mean(axis=(1, 2)), 0.0, 1.0)
    trait_target = np.array(env.get("trait_target", np.array([0.5, 0.5], dtype=np.float64)), dtype=np.float64)
    trait_target = trait_target.reshape(1, 1, -1)
    adaptation_gap = np.abs(state.Z - trait_target).mean(axis=(1, 2))

    metrics = {
        "mean_habitat": float(habitat.mean()),
        "mean_biodiversity": float(biodiversity.mean()),
        "mean_human_pressure": float(human_pressure.mean()),
        "mean_uncertainty": float(uncertainty.mean()),
        "endemism_proxy": float(np.clip((biodiversity * (1.0 - human_pressure)).mean(), 0.0, 1.0)),
        "adaptation_risk": float(np.clip(adaptation_gap.mean(), 0.0, 1.0)),
        "collapse_ratio": float(np.mean(habitat < 0.2)),
    }
    layer_summaries = {
        "habitat_p10": float(np.percentile(habitat, 10)),
        "habitat_p50": float(np.percentile(habitat, 50)),
        "habitat_p90": float(np.percentile(habitat, 90)),
        "uncertainty_p50": float(np.percentile(uncertainty, 50)),
    }
    return metrics, layer_summaries
