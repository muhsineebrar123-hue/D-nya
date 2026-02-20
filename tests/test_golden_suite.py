from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCENARIOS_DIR = PROJECT_ROOT / "golden" / "scenarios"
EXPECTED_DIR = PROJECT_ROOT / "golden" / "expected"
TOLERANCES_FILE = PROJECT_ROOT / "golden" / "tolerances.json"
SCENARIO_SCHEMA = PROJECT_ROOT / "contracts" / "scenario_spec.schema.json"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_golden_scenarios_have_expected_snapshots() -> None:
    scenario_files = sorted(SCENARIOS_DIR.glob("*.json"))
    assert len(scenario_files) >= 8, "At least 8 golden scenarios are required for delivery gating"

    for scenario_path in scenario_files:
        expected_path = EXPECTED_DIR / f"{scenario_path.stem}_expected_metrics.json"
        assert expected_path.exists(), f"Missing expected metrics snapshot: {expected_path.as_posix()}"


def test_golden_scenarios_validate_against_schema() -> None:
    schema = _load_json(SCENARIO_SCHEMA)
    validator = Draft202012Validator(schema)

    scenario_files = sorted(SCENARIOS_DIR.glob("*.json"))
    assert scenario_files, "No golden scenario files found"

    for scenario_path in scenario_files:
        payload = _load_json(scenario_path)
        validator.validate(payload)


def test_golden_tolerances_file_exists() -> None:
    assert TOLERANCES_FILE.exists(), f"Missing golden tolerances file: {TOLERANCES_FILE.as_posix()}"
