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
    TimelinePoint,
)
from world_twin.simulation.components import CompareScorer, StateInitializer, compile_timeline, score, step
from world_twin.simulation.grid import Grid
from world_twin.simulation.run_artifacts import RunArtifactWriter


class SimulationEngine:
    def __init__(
        self,
        grid: Grid | None = None,
        processed_root: Path | None = None,
        artifact_root: Path | None = None,
    ) -> None:
        self.grid = grid or Grid()
        self.processed_root = processed_root or Path("data/processed")
        self.state_initializer = StateInitializer(grid=self.grid, processed_root=self.processed_root)
        self.compare_scorer = CompareScorer()
        self.artifact_writer = RunArtifactWriter(output_root=artifact_root)

    def run_timeline(self, request: ScenarioRequest) -> ScenarioTimelineResult:
        rng = np.random.default_rng(request.seed)
        state, init_note = self.state_initializer.initialize_state(rng=rng, request=request)
        timeline = compile_timeline(request=request, grid=self.grid)

        causal_trace: list[str] = []
        if init_note:
            causal_trace.append(init_note)

        cumulative_intervention_cost = 0.0
        applied_interventions = 0
        points: list[TimelinePoint] = []
        final_metrics: dict[str, float] = {
            "mean_habitat": 0.0,
            "mean_biodiversity": 0.0,
            "mean_human_pressure": 0.0,
            "mean_uncertainty": 0.0,
        }

        for tick in timeline.ticks:
            state, step_cost, step_applied, step_notes = step(
                state=state,
                env=tick.env,
                grid=self.grid,
                params=tick.params,
                rng=rng,
                interventions=request.interventions,
                step_index=tick.step,
            )
            metrics, _layer_summaries = score(state=state, env=tick.env, grid=self.grid, tick=tick.step)
            final_metrics = metrics
            cumulative_intervention_cost += step_cost
            applied_interventions += step_applied
            for note in step_notes:
                causal_trace.append(f"step={tick.step}: {note} [cost+{step_cost:.3f}]")

            points.append(
                TimelinePoint(
                    step=tick.step,
                    mean_habitat=metrics["mean_habitat"],
                    mean_biodiversity=metrics["mean_biodiversity"],
                    mean_human_pressure=metrics["mean_human_pressure"],
                    mean_uncertainty=metrics["mean_uncertainty"],
                    cumulative_intervention_cost=float(cumulative_intervention_cost),
                )
            )

        final = ScenarioResult(
            scenario_id=request.scenario_id,
            mean_habitat=final_metrics["mean_habitat"],
            mean_biodiversity=final_metrics["mean_biodiversity"],
            mean_human_pressure=final_metrics["mean_human_pressure"],
            mean_uncertainty=final_metrics["mean_uncertainty"],
            total_intervention_cost=float(cumulative_intervention_cost),
            applied_interventions=applied_interventions,
            causal_trace=causal_trace[:20],
        )
        return ScenarioTimelineResult(scenario_id=request.scenario_id, points=points, final=final)

    def run(self, request: ScenarioRequest) -> ScenarioResult:
        return self.run_timeline(request).final

    def run_with_artifacts(self, request: ScenarioRequest) -> ScenarioResult:
        result = self.run(request)
        metadata = self.artifact_writer.write(request=request, result=result, grid=self.grid)
        return result.model_copy(
            update={
                "semantic_id": metadata.semantic_id,
                "run_id": metadata.run_id,
                "manifest_file": metadata.manifest_file.as_posix(),
                "artifact_root": metadata.artifact_root.as_posix(),
            }
        )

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
