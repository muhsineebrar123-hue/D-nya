from __future__ import annotations

from world_twin.models.state import ScenarioRequest
from world_twin.simulation.engine import SimulationEngine


def test_simulation_outputs_stay_bounded_and_finite() -> None:
    engine = SimulationEngine()
    request = ScenarioRequest(
        scenario_id="invariants",
        seed=101,
        steps=48,
        interventions=[
            {"type": "climate_shock", "intensity": 0.45, "start_step": 10, "duration_steps": 8},
            {"type": "restoration", "intensity": 0.35, "start_step": 25, "duration_steps": 10},
        ],
        meta={"band": "high"},
    )
    timeline = engine.run_timeline(request)

    assert timeline.points, "Timeline must produce at least one point."
    for point in timeline.points:
        assert 0.0 <= point.mean_habitat <= 1.0
        assert 0.0 <= point.mean_biodiversity <= 1.0
        assert 0.0 <= point.mean_human_pressure <= 1.0
        assert 0.0 <= point.mean_uncertainty <= 1.0
        assert point.cumulative_intervention_cost >= 0.0

    final = timeline.final
    assert 0.0 <= final.mean_habitat <= 1.0
    assert 0.0 <= final.mean_biodiversity <= 1.0
    assert 0.0 <= final.mean_human_pressure <= 1.0
    assert 0.0 <= final.mean_uncertainty <= 1.0
    assert final.total_intervention_cost >= 0.0
