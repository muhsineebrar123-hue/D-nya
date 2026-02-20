#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path


def _rel_err(a: float, b: float) -> float:
    if a == b:
        return 0.0
    denom = max(1e-12, abs(b))
    return abs(a - b) / denom


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", required=True)
    parser.add_argument("--expected", required=True)
    parser.add_argument("--tolerance", type=float, default=0.02)
    parser.add_argument(
        "--tolerances-file",
        default=None,
        help="Optional JSON file mapping metric->relative tolerance override.",
    )
    args = parser.parse_args()

    runs = Path(args.runs)
    expected = Path(args.expected)
    tolerance = args.tolerance
    metric_tolerances: dict[str, float] = {}
    if args.tolerances_file:
        tolerance_file = Path(args.tolerances_file)
        if not tolerance_file.exists():
            print(f"[golden] missing tolerances file: {tolerance_file}")
            return 1
        payload = json.loads(tolerance_file.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            print("[golden] tolerances file must be an object")
            return 1
        for key, value in payload.items():
            if not isinstance(key, str):
                print("[golden] tolerance keys must be strings")
                return 1
            if not isinstance(value, (int, float)):
                print(f"[golden] tolerance value for '{key}' must be numeric")
                return 1
            metric_tolerances[key] = float(value)

    ok = True
    failure_count = 0
    for metrics_path in runs.rglob("metrics.json"):
        scenario_id = metrics_path.parent.name
        expected_path = expected / f"{scenario_id}_expected_metrics.json"
        if not expected_path.exists():
            print(f"[golden] missing expected: {expected_path}")
            ok = False
            failure_count += 1
            continue

        got_payload = json.loads(metrics_path.read_text(encoding="utf-8"))
        expected_payload = json.loads(expected_path.read_text(encoding="utf-8"))

        for key in expected_payload:
            if key not in got_payload:
                print(f"[golden] {scenario_id} missing metric: {key}")
                ok = False
                continue

            got = got_payload[key]
            exp = expected_payload[key]
            if isinstance(got, (int, float)) and isinstance(exp, (int, float)):
                err = _rel_err(float(got), float(exp))
                metric_tol = metric_tolerances.get(key, tolerance)
                if err > metric_tol:
                    print(
                        f"[golden] FAIL {scenario_id}:{key} got={got} expected={exp} "
                        f"rel_err={err:.4f} > {metric_tol}"
                    )
                    ok = False
                    failure_count += 1
            elif got != exp:
                print(f"[golden] FAIL {scenario_id}:{key} got={got} expected={exp}")
                ok = False
                failure_count += 1

    if not ok:
        print(f"[golden] total failures: {failure_count}")
        return 1

    print("[golden] OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
