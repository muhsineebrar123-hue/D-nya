#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: validate_scenario_instances.py <schema_path> <instances_dir>")
        return 2

    schema_path = Path(sys.argv[1])
    instances_dir = Path(sys.argv[2])
    if not schema_path.exists():
        print(f"[schema] missing schema file: {schema_path}")
        return 1
    if not instances_dir.exists():
        print(f"[schema] instances dir not found: {instances_dir}")
        return 0

    schema_payload = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema_payload)

    instance_files = sorted(instances_dir.glob("*.json"))
    if not instance_files:
        print("[schema] no scenario instances found (skipping)")
        return 0

    ok = True
    for instance_path in instance_files:
        print(f"[schema] validating instance: {instance_path.name}")
        payload = json.loads(instance_path.read_text(encoding="utf-8"))
        try:
            validator.validate(payload)
        except Exception as exc:  # noqa: BLE001
            ok = False
            print(f"[schema] FAIL {instance_path}: {type(exc).__name__}: {exc}")

    if not ok:
        return 1

    print("[schema] OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
