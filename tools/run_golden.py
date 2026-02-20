#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from world_twin.models.state import ScenarioRequest  # noqa: E402
from world_twin.simulation.engine import SimulationEngine  # noqa: E402


def _as_scenario_request(payload: dict) -> ScenarioRequest:
    if "timeline" in payload and "deterministic_init" in payload:
        deterministic_init = payload.get("deterministic_init", {})
        mode = deterministic_init.get("mode")
        feature_run_id = deterministic_init.get("feature_run_id") if mode == "processed_features" else None
        feature_file = deterministic_init.get("feature_file") if mode == "processed_features" else None
        meta: dict[str, object] = {}
        if isinstance(payload.get("all2300"), dict):
            meta.update(payload["all2300"])
        mapped = {
            "scenario_id": payload["scenario_id"],
            "seed": int(deterministic_init.get("seed", 42)),
            "steps": int(payload.get("timeline", {}).get("steps", 12)),
            "interventions": payload.get("interventions", []),
            "feature_run_id": feature_run_id,
            "feature_file": feature_file,
            "meta": meta,
        }
        return ScenarioRequest(**mapped)

    return ScenarioRequest(**payload)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one golden scenario and emit metrics.json.")
    parser.add_argument("--scenario", required=True, help="Path to scenario json payload.")
    parser.add_argument("--out", required=True, help="Output directory.")
    parser.add_argument("--deterministic", action="store_true", help="Reserved flag for compatibility.")
    parser.add_argument("--emit-metrics", default=None, help="Optional explicit output file path.")
    args = parser.parse_args()

    scenario_path = Path(args.scenario)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = Path(args.emit_metrics) if args.emit_metrics else out_dir / "metrics.json"

    payload = json.loads(scenario_path.read_text(encoding="utf-8"))
    request = _as_scenario_request(payload)
    engine = SimulationEngine()
    result = engine.run(request)

    metrics = {
        "scenario_id": result.scenario_id,
        "mean_habitat": round(result.mean_habitat, 6),
        "mean_biodiversity": round(result.mean_biodiversity, 6),
        "mean_human_pressure": round(result.mean_human_pressure, 6),
        "mean_uncertainty": round(result.mean_uncertainty, 6),
        "total_intervention_cost": round(result.total_intervention_cost, 6),
        "applied_interventions": int(result.applied_interventions),
    }
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=True, indent=2), encoding="utf-8")
    print(f"[golden] metrics written: {metrics_path.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
