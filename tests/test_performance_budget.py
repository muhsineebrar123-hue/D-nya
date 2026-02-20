from __future__ import annotations

import json
import time
from pathlib import Path

from world_twin.models.state import ScenarioRequest
from world_twin.simulation.engine import SimulationEngine


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_SCENARIOS = PROJECT_ROOT / "golden" / "scenarios"
REFERENCE_SCENARIO = "all2300_global_mid.json"
MAX_SECONDS = 6.0


def _load_request(scenario_file: str) -> ScenarioRequest:
    payload = json.loads((GOLDEN_SCENARIOS / scenario_file).read_text(encoding="utf-8"))
    deterministic_init = payload.get("deterministic_init", {})
    mode = deterministic_init.get("mode")
    feature_run_id = deterministic_init.get("feature_run_id") if mode == "processed_features" else None
    feature_file = deterministic_init.get("feature_file") if mode == "processed_features" else None

    return ScenarioRequest(
        scenario_id=payload["scenario_id"],
        seed=int(deterministic_init.get("seed", 42)),
        steps=int(payload.get("timeline", {}).get("steps", 12)),
        interventions=payload.get("interventions", []),
        feature_run_id=feature_run_id,
        feature_file=feature_file,
        meta=payload.get("all2300", {}),
    )


def test_long_horizon_reference_run_stays_within_budget() -> None:
    engine = SimulationEngine()
    request = _load_request(REFERENCE_SCENARIO)

    started = time.perf_counter()
    engine.run(request)
    elapsed = time.perf_counter() - started

    assert (
        elapsed <= MAX_SECONDS
    ), f"Performance budget exceeded for {REFERENCE_SCENARIO}: {elapsed:.3f}s > {MAX_SECONDS:.3f}s"
