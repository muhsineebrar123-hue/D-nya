from __future__ import annotations

import json
from pathlib import Path

from world_twin.models.state import CompareRequest, ScenarioRequest
from world_twin.simulation.engine import SimulationEngine


def test_compare_returns_weighted_scores() -> None:
    engine = SimulationEngine()
    request = CompareRequest(
        baseline=ScenarioRequest(
            scenario_id="baseline",
            seed=42,
            steps=24,
            interventions=[{"type": "climate_shock", "intensity": 0.7, "duration_steps": 4}],
        ),
        candidate=ScenarioRequest(
            scenario_id="candidate",
            seed=42,
            steps=24,
            interventions=[
                {"type": "climate_shock", "intensity": 0.4, "duration_steps": 2},
                {"type": "introduce_species", "intensity": 0.3, "duration_steps": 3},
            ],
        ),
        habitat_weight=0.4,
        biodiversity_weight=0.35,
        human_pressure_weight=0.15,
        uncertainty_weight=0.1,
        cost_weight=0.2,
    )

    result = engine.compare(request)
    assert set(result.weights_used.keys()) == {"habitat", "biodiversity", "human_pressure", "uncertainty", "cost"}
    assert abs(sum(result.weights_used.values()) - 1.0) < 1e-9
    assert isinstance(result.baseline_score, float)
    assert isinstance(result.candidate_score, float)
    assert abs(result.score_delta - (result.candidate_score - result.baseline_score)) < 1e-9
    assert isinstance(result.delta_intervention_cost, float)


def test_run_uses_processed_features(tmp_path: Path) -> None:
    run_id = "testrun-001"
    processed_dir = tmp_path / "data" / "processed" / run_id
    processed_dir.mkdir(parents=True, exist_ok=True)
    feature_payload = {
        "run_id": run_id,
        "cells": [
            {
                "cell_id": "N36_E030",
                "habitat_suitability": 0.8,
                "biodiversity_index": 0.7,
                "human_pressure": 0.2,
                "uncertainty": 0.15,
            }
        ],
    }
    (processed_dir / "features.json").write_text(json.dumps(feature_payload), encoding="utf-8")

    engine = SimulationEngine(processed_root=tmp_path / "data" / "processed")
    request = ScenarioRequest(
        scenario_id="with-features",
        seed=11,
        steps=2,
        feature_run_id=run_id,
    )
    result = engine.run(request)
    assert any("Initialized from processed features" in note for note in result.causal_trace)


def test_delayed_intervention_starts_at_configured_step() -> None:
    engine = SimulationEngine()
    baseline = ScenarioRequest(
        scenario_id="baseline-delay",
        seed=123,
        steps=5,
        interventions=[],
    )
    delayed = ScenarioRequest(
        scenario_id="delayed-shock",
        seed=123,
        steps=5,
        interventions=[
            {
                "type": "climate_shock",
                "intensity": 0.8,
                "start_step": 2,
                "duration_steps": 1,
            }
        ],
    )

    baseline_timeline = engine.run_timeline(baseline)
    delayed_timeline = engine.run_timeline(delayed)

    assert baseline_timeline.points[0].mean_habitat == delayed_timeline.points[0].mean_habitat
    assert baseline_timeline.points[1].mean_habitat == delayed_timeline.points[1].mean_habitat
    assert delayed_timeline.points[2].mean_habitat < baseline_timeline.points[2].mean_habitat
    assert any(note.startswith("step=2:") for note in delayed_timeline.final.causal_trace)


def test_intervention_cost_is_tracked_in_result() -> None:
    engine = SimulationEngine()
    request = ScenarioRequest(
        scenario_id="portfolio",
        seed=9,
        steps=6,
        interventions=[
            {
                "type": "restoration",
                "intensity": 0.7,
                "start_step": 0,
                "duration_steps": 2,
                "side_effect_factor": 0.2,
                "cost_factor": 1.4,
            },
            {
                "type": "quarantine",
                "intensity": 0.4,
                "start_step": 2,
                "duration_steps": 2,
                "side_effect_factor": 0.3,
                "cost_factor": 1.1,
            },
        ],
    )
    result = engine.run(request)
    assert result.total_intervention_cost > 0.0
    assert result.applied_interventions == 4
    assert any("cost+" in note for note in result.causal_trace)


def test_compare_cost_weight_penalizes_expensive_candidate() -> None:
    engine = SimulationEngine()
    baseline = ScenarioRequest(
        scenario_id="baseline-no-cost",
        seed=7,
        steps=12,
        interventions=[],
    )
    candidate = ScenarioRequest(
        scenario_id="candidate-expensive",
        seed=7,
        steps=12,
        interventions=[
            {
                "type": "restoration",
                "intensity": 1.0,
                "start_step": 0,
                "duration_steps": 12,
                "side_effect_factor": 0.15,
                "cost_factor": 3.0,
            }
        ],
    )

    no_cost_weight = engine.compare(
        CompareRequest(
            baseline=baseline,
            candidate=candidate,
            habitat_weight=0.4,
            biodiversity_weight=0.35,
            human_pressure_weight=0.15,
            uncertainty_weight=0.1,
            cost_weight=0.0,
        )
    )
    high_cost_weight = engine.compare(
        CompareRequest(
            baseline=baseline,
            candidate=candidate,
            habitat_weight=0.4,
            biodiversity_weight=0.35,
            human_pressure_weight=0.15,
            uncertainty_weight=0.1,
            cost_weight=0.9,
        )
    )

    assert no_cost_weight.delta_intervention_cost > 0.0
    assert high_cost_weight.score_delta < no_cost_weight.score_delta


def test_run_with_artifacts_writes_manifest(tmp_path: Path) -> None:
    engine = SimulationEngine(
        processed_root=tmp_path / "data" / "processed",
        artifact_root=tmp_path / "artifacts" / "simulation_runs",
    )
    request = ScenarioRequest(
        scenario_id="artifact-run",
        seed=42,
        steps=4,
        interventions=[],
        meta={"stac_items": ["runs/source/stac/items/a.json"]},
    )

    result = engine.run_with_artifacts(request)
    assert isinstance(result.run_id, str) and result.run_id
    assert isinstance(result.semantic_id, str) and result.semantic_id
    assert isinstance(result.manifest_file, str) and result.manifest_file

    manifest_path = Path(result.manifest_file)
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["run_id"] == result.run_id
    assert manifest["semantic_id"] == result.semantic_id
    assert manifest["rng"]["seed"] == request.seed
    assert manifest["grid"]["cells"] == engine.grid.size()
    assert manifest["state_schema"]["N_shape"] == [engine.grid.size(), 3]
    assert manifest["checksums"]["request"].startswith("sha256:")
