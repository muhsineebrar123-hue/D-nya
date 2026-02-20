from __future__ import annotations

import hashlib
import json
from pathlib import Path

from world_twin.models.state import ScenarioRequest
from world_twin.simulation.engine import SimulationEngine


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_SCENARIOS = PROJECT_ROOT / "golden" / "scenarios"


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


def _checksum_result(result_payload: dict) -> str:
    canonical = json.dumps(result_payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_same_seed_same_manifest_yields_same_result_checksum() -> None:
    engine = SimulationEngine()
    request = _load_request("all2300_global_mid.json")

    result_first = engine.run(request).model_dump(mode="json")
    result_second = engine.run(request).model_dump(mode="json")

    first_checksum = _checksum_result(result_first)
    second_checksum = _checksum_result(result_second)

    assert first_checksum == second_checksum
