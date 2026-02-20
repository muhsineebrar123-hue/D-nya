from __future__ import annotations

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
