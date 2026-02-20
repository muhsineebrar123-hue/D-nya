from __future__ import annotations

import hashlib
import json
from pathlib import Path

from world_twin.models.state import ScenarioRequest
from world_twin.simulation.engine import SimulationEngine


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCENARIO_FILE = PROJECT_ROOT / "golden" / "scenarios" / "all2300_global_mid.json"


def _as_request(path: Path) -> ScenarioRequest:
    payload = json.loads(path.read_text(encoding="utf-8"))
    deterministic = payload.get("deterministic_init", {})
    return ScenarioRequest(
        scenario_id=payload["scenario_id"],
        seed=int(deterministic.get("seed", 42)),
        steps=int(payload.get("timeline", {}).get("steps", 12)),
        interventions=payload.get("interventions", []),
        meta=payload.get("all2300", {}),
    )


def _checksum(result_payload: dict) -> str:
    canonical = json.dumps(result_payload, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_deterministic_timeline_checksum_for_all2300_reference() -> None:
    request = _as_request(SCENARIO_FILE)
    engine = SimulationEngine()

    first = engine.run_timeline(request).model_dump(mode="json")
    second = engine.run_timeline(request).model_dump(mode="json")

    assert _checksum(first) == _checksum(second)
