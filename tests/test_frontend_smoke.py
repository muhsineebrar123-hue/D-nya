from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from world_twin.api.main import app


client = TestClient(app)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_HTML = PROJECT_ROOT / "frontend" / "index.html"


def _scenario_payload(scenario_id: str, steps: int = 5) -> dict:
    return {
        "scenario_id": scenario_id,
        "seed": 42,
        "steps": steps,
        "interventions": [
            {
                "type": "climate_shock",
                "intensity": 0.4,
                "duration_steps": 1,
            }
        ],
    }


def test_frontend_html_has_expected_controls_and_endpoints() -> None:
    html = FRONTEND_HTML.read_text(encoding="utf-8")

    required_ids = [
        'id="runTimelineBtn"',
        'id="runCompareBtn"',
        'id="runDataGapBtn"',
        'id="runVolumeBtn"',
        'id="frameInput"',
        'id="playBtn"',
        'id="output"',
        'id="wbAlgorithmSelect"',
        'id="wbQueueJobBtn"',
        'id="wbJobsList"',
        'id="wbLayersList"',
        'id="wbParamForm"',
    ]
    for token in required_ids:
        assert token in html

    required_endpoints = [
        "/simulate/timeline",
        "/simulate/compare",
        "/simulate/data-gaps",
        "/workbench/algorithms",
        "/workbench/jobs",
    ]
    for endpoint in required_endpoints:
        assert endpoint in html


def test_frontend_api_smoke_contract() -> None:
    timeline_steps = 6
    timeline_response = client.post("/simulate/timeline", json=_scenario_payload("ui-timeline", steps=timeline_steps))
    assert timeline_response.status_code == 200
    timeline_body = timeline_response.json()
    assert timeline_body["scenario_id"] == "ui-timeline"
    assert len(timeline_body["points"]) == timeline_steps
    for key in ["mean_habitat", "mean_biodiversity", "mean_human_pressure", "mean_uncertainty"]:
        assert key in timeline_body["final"]

    compare_payload = {
        "baseline": _scenario_payload("ui-baseline", steps=5),
        "candidate": _scenario_payload("ui-candidate", steps=5),
    }
    compare_response = client.post("/simulate/compare", json=compare_payload)
    assert compare_response.status_code == 200
    compare_body = compare_response.json()
    for key in [
        "recommendation",
        "score_delta",
        "weights_used",
        "baseline_intervention_cost",
        "candidate_intervention_cost",
        "delta_intervention_cost",
    ]:
        assert key in compare_body

    data_gap_response = client.post("/simulate/data-gaps", json=_scenario_payload("ui-data-gap", steps=5))
    assert data_gap_response.status_code == 200
    data_gap_body = data_gap_response.json()
    assert data_gap_body["scenario_id"] == "ui-data-gap"
    assert isinstance(data_gap_body["recommendations"], list)
    assert data_gap_body["recommendations"]
    assert {"focus_layer", "rationale", "suggested_action"} <= set(data_gap_body["recommendations"][0].keys())
