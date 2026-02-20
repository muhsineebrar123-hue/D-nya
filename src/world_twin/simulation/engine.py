from __future__ import annotations

from pathlib import Path

import numpy as np

from world_twin.models.state import (
    CompareRequest,
    CompareResult,
    CounterfactualRequest,
    CounterfactualResult,
    DataGapRecommendation,
    DataGapResult,
    ScenarioRequest,
    ScenarioResult,
    ScenarioTimelineResult,
)
from world_twin.simulation.components import CompareScorer, StateInitializer, TimelineRunner
from world_twin.simulation.grid import Grid


class SimulationEngine:
    def __init__(self, grid: Grid | None = None, processed_root: Path | None = None) -> None:
        self.grid = grid or Grid()
        self.processed_root = processed_root or Path("data/processed")
        self.state_initializer = StateInitializer(grid=self.grid, processed_root=self.processed_root)
        self.timeline_runner = TimelineRunner()
        self.compare_scorer = CompareScorer()

    def run_timeline(self, request: ScenarioRequest) -> ScenarioTimelineResult:
        rng = np.random.default_rng(request.seed)
        habitat, biodiversity, human_pressure, uncertainty, init_note = self.state_initializer.initialize(rng, request)
        timeline_result = self.timeline_runner.run(
            request=request,
            rng=rng,
            habitat=habitat,
            biodiversity=biodiversity,
            human_pressure=human_pressure,
            uncertainty=uncertainty,
            init_note=init_note,
        )

        final = ScenarioResult(
            scenario_id=request.scenario_id,
            mean_habitat=timeline_result.mean_habitat,
            mean_biodiversity=timeline_result.mean_biodiversity,
            mean_human_pressure=timeline_result.mean_human_pressure,
            mean_uncertainty=timeline_result.mean_uncertainty,
            total_intervention_cost=timeline_result.total_intervention_cost,
            applied_interventions=timeline_result.applied_interventions,
            causal_trace=timeline_result.causal_trace,
        )
        return ScenarioTimelineResult(scenario_id=request.scenario_id, points=timeline_result.points, final=final)

    def run(self, request: ScenarioRequest) -> ScenarioResult:
        return self.run_timeline(request).final

    def run_counterfactual(self, request: CounterfactualRequest) -> CounterfactualResult:
        habitats: list[float] = []
        biodiversities: list[float] = []

        for i in range(request.variants):
            variant = request.base.model_copy(deep=True)
            variant.seed = request.base.seed + i
            result = self.run(variant)
            habitats.append(result.mean_habitat)
            biodiversities.append(result.mean_biodiversity)

        h = np.array(habitats)
        b = np.array(biodiversities)
        return CounterfactualResult(
            base_scenario_id=request.base.scenario_id,
            variants=request.variants,
            mean_habitat=float(h.mean()),
            p10_habitat=float(np.percentile(h, 10)),
            p90_habitat=float(np.percentile(h, 90)),
            mean_biodiversity=float(b.mean()),
            p10_biodiversity=float(np.percentile(b, 10)),
            p90_biodiversity=float(np.percentile(b, 90)),
            notes=[
                "Counterfactual set executed with Monte Carlo seed variation.",
                "Use p10-p90 spread as uncertainty indicator.",
            ],
        )

    def compare(self, request: CompareRequest) -> CompareResult:
        baseline = self.run(request.baseline)
        candidate = self.run(request.candidate)

        delta_habitat = candidate.mean_habitat - baseline.mean_habitat
        delta_biodiversity = candidate.mean_biodiversity - baseline.mean_biodiversity
        delta_human_pressure = candidate.mean_human_pressure - baseline.mean_human_pressure
        delta_uncertainty = candidate.mean_uncertainty - baseline.mean_uncertainty
        score = self.compare_scorer.score(baseline=baseline, candidate=candidate, request=request)

        return CompareResult(
            baseline=baseline,
            candidate=candidate,
            delta_habitat=float(delta_habitat),
            delta_biodiversity=float(delta_biodiversity),
            delta_human_pressure=float(delta_human_pressure),
            delta_uncertainty=float(delta_uncertainty),
            baseline_intervention_cost=score.baseline_intervention_cost,
            candidate_intervention_cost=score.candidate_intervention_cost,
            delta_intervention_cost=score.delta_intervention_cost,
            baseline_score=score.baseline_score,
            candidate_score=score.candidate_score,
            score_delta=score.score_delta,
            weights_used=score.weights_used,
            recommendation=score.recommendation,
        )

    def recommend_data_collection(self, request: ScenarioRequest) -> DataGapResult:
        timeline = self.run_timeline(request)
        uncertainty = timeline.final.mean_uncertainty

        recommendations: list[DataGapRecommendation] = []
        if uncertainty > 0.55:
            recommendations.append(
                DataGapRecommendation(
                    focus_layer="climate",
                    rationale="Uncertainty is high; forcing inputs likely under-constrained.",
                    suggested_action="Increase station/satellite temporal coverage for temperature and precipitation.",
                )
            )
            recommendations.append(
                DataGapRecommendation(
                    focus_layer="biodiversity",
                    rationale="Biotic response uncertainty is amplified by sparse observations.",
                    suggested_action="Plan seasonal field surveys and eDNA sampling in hotspot cells.",
                )
            )
        else:
            recommendations.append(
                DataGapRecommendation(
                    focus_layer="human_mobility",
                    rationale="Core climate uncertainty is moderate; migration assumptions dominate residual error.",
                    suggested_action="Refine mobility and infrastructure capacity data at sub-regional scale.",
                )
            )

        return DataGapResult(
            scenario_id=request.scenario_id,
            uncertainty_score=float(uncertainty),
            recommendations=recommendations,
        )
