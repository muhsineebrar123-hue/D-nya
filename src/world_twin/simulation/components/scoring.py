from __future__ import annotations

from dataclasses import dataclass

from world_twin.models.state import CompareRequest, ScenarioResult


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
