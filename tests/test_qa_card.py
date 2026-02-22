from __future__ import annotations

from world_twin.models.state import ScenarioResult
from world_twin.qa.card import build_qa_card


def test_qa_card_reports_invariants_and_checksums() -> None:
    result = ScenarioResult(
        scenario_id="qa-check",
        mean_habitat=0.6,
        mean_biodiversity=0.5,
        mean_human_pressure=0.4,
        mean_uncertainty=0.2,
        total_intervention_cost=1.2,
        applied_interventions=3,
        causal_trace=[],
    )
    qa = build_qa_card(
        run_id="abcd1234abcd1234",
        semantic_id="efgh5678efgh5678",
        result=result,
        runtime_seconds=0.1234,
        features_sha256="1" * 64,
        manifest_sha256="2" * 64,
    )

    assert qa["ids"]["run_id"] == "abcd1234abcd1234"
    assert qa["gates"]["determinism"]["pass"] is True
    assert qa["gates"]["invariants"]["pass"] is True
    assert qa["gates"]["invariants"]["violation_count"] == 0
    assert qa["repro"]["manifest_sha256"] == "2" * 64
    assert qa["repro"]["artifacts_sha256"]["features"] == "1" * 64

