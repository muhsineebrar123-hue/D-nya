from __future__ import annotations

from pathlib import Path

import numpy as np

from world_twin.models.state import (
    AdaptiveRiskRequest,
    AdaptiveRiskResult,
    CompareRequest,
    CompareResult,
    CounterfactualRequest,
    CounterfactualResult,
    DataGapRecommendation,
    DataGapResult,
    Intervention,
    MigrationImpactSummary,
    ScenarioRequest,
    ScenarioResult,
    ScenarioTimelineResult,
    SpeciesEmergenceSignal,
    SpeciesIntroductionImpact,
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

    @staticmethod
    def _clamp01(value: float) -> float:
        return max(0.0, min(1.0, float(value)))

    def assess_adaptive_risk(self, request: AdaptiveRiskRequest) -> AdaptiveRiskResult:
        baseline = self.run(request.scenario)
        region_id = (request.region_id or "global").strip() or "global"
        candidate_species = (request.candidate_species or "candidate_species").strip() or "candidate_species"

        intro_scenario = request.scenario.model_copy(deep=True)
        intro_duration = max(1, min(request.scenario.steps, max(2, request.scenario.steps // 3)))
        intro_scenario.interventions.append(
            Intervention(
                type="introduce_species",
                intensity=float(request.introduction_intensity),
                start_step=0,
                duration_steps=intro_duration,
                side_effect_factor=0.2,
                cost_factor=1.1,
            )
        )
        intro_result = self.run(intro_scenario)

        delta_habitat = float(intro_result.mean_habitat - baseline.mean_habitat)
        delta_biodiversity = float(intro_result.mean_biodiversity - baseline.mean_biodiversity)
        delta_human_pressure = float(intro_result.mean_human_pressure - baseline.mean_human_pressure)
        delta_uncertainty = float(intro_result.mean_uncertainty - baseline.mean_uncertainty)
        base_cost_norm = baseline.total_intervention_cost / (1.0 + baseline.total_intervention_cost)
        intro_cost_norm = intro_result.total_intervention_cost / (1.0 + intro_result.total_intervention_cost)
        cost_penalty_delta = float(intro_cost_norm - base_cost_norm)

        net_ecological_score_delta = float(
            (0.35 * delta_habitat)
            + (0.35 * delta_biodiversity)
            - (0.2 * delta_human_pressure)
            - (0.1 * delta_uncertainty)
            - (0.1 * cost_penalty_delta)
        )
        if net_ecological_score_delta >= 0.03 and delta_uncertainty <= 0.02:
            intro_risk_level = "low"
            intro_recommendation = "Proceed in phased rollout and monitor biodiversity/pressure deltas weekly."
        elif net_ecological_score_delta >= -0.02:
            intro_risk_level = "moderate"
            intro_recommendation = "Run pilot in limited cells and add uncertainty-focused field verification."
        else:
            intro_risk_level = "high"
            intro_recommendation = "Do not scale introduction yet; prioritize containment and data acquisition."

        emergence_score = self._clamp01(
            (0.4 * baseline.mean_habitat)
            + (0.35 * baseline.mean_biodiversity)
            + (0.2 * (1.0 - baseline.mean_human_pressure))
            - (0.25 * baseline.mean_uncertainty)
            + (0.1 * float(request.introduction_intensity))
        )
        if emergence_score < 0.35:
            emergence_label = "unlikely"
            emergence_rationale = "Environmental suitability and uncertainty profile do not support emergence."
        elif emergence_score < 0.65:
            emergence_label = "watch"
            emergence_rationale = "Emergence is plausible; maintain watchlist and targeted sampling."
        else:
            emergence_label = "probable"
            emergence_rationale = "Conditions are favorable for emergence; activate proactive classification pipeline."

        migration_scenario = request.scenario.model_copy(deep=True)
        sea_factor = self._clamp01(float(request.sea_level_rise_m) / 2.0)
        migration_intensity = self._clamp01(float(request.migration_push_intensity) + (0.25 * sea_factor))
        climate_intensity = self._clamp01(0.2 + (0.4 * sea_factor))
        coastal_intensity = self._clamp01(0.15 + (0.5 * sea_factor))
        migration_duration = max(1, min(request.scenario.steps, max(2, request.scenario.steps // 2)))
        migration_scenario.interventions.extend(
            [
                Intervention(
                    type="migration_push",
                    intensity=migration_intensity,
                    start_step=0,
                    duration_steps=migration_duration,
                    side_effect_factor=0.35,
                    cost_factor=1.2,
                ),
                Intervention(
                    type="climate_shock",
                    intensity=climate_intensity,
                    start_step=0,
                    duration_steps=migration_duration,
                    side_effect_factor=0.4,
                    cost_factor=1.3,
                ),
                Intervention(
                    type="coastal_salinity",
                    intensity=coastal_intensity,
                    start_step=0,
                    duration_steps=migration_duration,
                    side_effect_factor=0.45,
                    cost_factor=1.25,
                ),
            ]
        )
        migration_result = self.run(migration_scenario)
        migration_pressure_score = self._clamp01(
            (0.55 * migration_result.mean_human_pressure)
            + (0.25 * migration_result.mean_uncertainty)
            + (0.2 * max(0.0, migration_result.mean_human_pressure - baseline.mean_human_pressure))
        )
        displaced_population_index = self._clamp01(migration_pressure_score * (0.45 + (0.55 * sea_factor)))
        receiving_region_stress_index = self._clamp01(
            (0.6 * displaced_population_index) + (0.4 * migration_result.mean_human_pressure)
        )
        if receiving_region_stress_index < 0.35:
            migration_risk_level = "low"
            migration_rationale = "Migration pressure remains manageable under current adaptation capacity."
        elif receiving_region_stress_index < 0.65:
            migration_risk_level = "moderate"
            migration_rationale = "Prepare contingency housing/infrastructure and monitor displacement corridors."
        else:
            migration_risk_level = "high"
            migration_rationale = (
                "High displacement stress likely; prioritize urgent adaptation "
                "and relocation planning."
            )

        return AdaptiveRiskResult(
            scenario_id=request.scenario.scenario_id,
            species_introduction=SpeciesIntroductionImpact(
                region_id=region_id,
                candidate_species=candidate_species,
                net_ecological_score_delta=net_ecological_score_delta,
                delta_habitat=delta_habitat,
                delta_biodiversity=delta_biodiversity,
                delta_human_pressure=delta_human_pressure,
                delta_uncertainty=delta_uncertainty,
                risk_level=intro_risk_level,
                recommendation=intro_recommendation,
            ),
            species_emergence=SpeciesEmergenceSignal(
                region_id=region_id,
                emergence_score=emergence_score,
                class_label=emergence_label,
                rationale=emergence_rationale,
            ),
            migration_impact=MigrationImpactSummary(
                region_id=region_id,
                migration_pressure_score=migration_pressure_score,
                displaced_population_index=displaced_population_index,
                receiving_region_stress_index=receiving_region_stress_index,
                risk_level=migration_risk_level,
                rationale=migration_rationale,
            ),
            notes=[
                "Adaptive-risk result is a policy-screening proxy, not a full agent-based forecast.",
                "Use emergence class and migration stress together before irreversible interventions.",
                "Calibrate thresholds with observed regional data for operational deployment.",
            ],
        )
