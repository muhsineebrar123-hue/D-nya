from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from world_twin.api.main import app


client = TestClient(app)


def test_health_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_compare_includes_weighted_scores() -> None:
    payload = {
        "baseline": {"scenario_id": "b", "seed": 42, "steps": 4, "interventions": []},
        "candidate": {"scenario_id": "c", "seed": 43, "steps": 4, "interventions": []},
        "habitat_weight": 0.4,
        "biodiversity_weight": 0.3,
        "human_pressure_weight": 0.2,
        "uncertainty_weight": 0.1,
        "cost_weight": 0.25,
    }
    response = client.post("/simulate/compare", json=payload)
    assert response.status_code == 200
    body = response.json()
    for key in [
        "baseline_score",
        "candidate_score",
        "score_delta",
        "weights_used",
        "baseline_intervention_cost",
        "candidate_intervention_cost",
        "delta_intervention_cost",
    ]:
        assert key in body


def test_run_accepts_extended_intervention_schema() -> None:
    payload = {
        "scenario_id": "policy-portfolio",
        "seed": 42,
        "steps": 6,
        "interventions": [
            {
                "type": "restoration",
                "intensity": 0.6,
                "start_step": 1,
                "duration_steps": 3,
                "side_effect_factor": 0.2,
                "cost_factor": 1.5,
            }
        ],
    }
    response = client.post("/simulate/run", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert "total_intervention_cost" in body
    assert "applied_interventions" in body
    assert body["applied_interventions"] >= 1
    assert isinstance(body.get("run_id"), str) and body["run_id"]
    assert isinstance(body.get("semantic_id"), str) and body["semantic_id"]
    assert isinstance(body.get("manifest_file"), str) and body["manifest_file"]
    assert Path(body["manifest_file"]).exists()


def test_twin_run_creates_artifacts_and_is_queryable(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario.json"
    era5_path = tmp_path / "era5.nc"
    outputs_root = tmp_path / "outputs"

    scenario_path.write_text(
        json.dumps({"scenario_id": "twin-api", "steps": 4, "interventions": []}),
        encoding="utf-8",
    )
    era5_path.write_text("mock era5 content", encoding="utf-8")

    payload = {
        "scenario_path": str(scenario_path),
        "seed": 101,
        "overrides_patch": [{"op": "replace", "path": "/steps", "value": 3}],
        "inputs": {"era5_path": str(era5_path)},
        "outputs": {"outputs_root": str(outputs_root)},
    }
    run_response = client.post("/twin/run", json=payload)
    assert run_response.status_code == 200
    run_body = run_response.json()
    assert run_body["run_id"]
    assert run_body["semantic_id"]
    assert Path(run_body["manifest_path"]).exists()
    assert Path(run_body["features_path"]).exists()
    assert Path(run_body["qa_path"]).exists()
    assert Path(run_body["checksums_path"]).exists()

    fetch_response = client.get(f"/runs/{run_body['run_id']}", params={"outputs_root": str(outputs_root)})
    assert fetch_response.status_code == 200
    manifest = fetch_response.json()
    assert manifest["ids"]["run_id"] == run_body["run_id"]
    assert manifest["artifacts"]["qa"]["path"].endswith("/qa.json")
