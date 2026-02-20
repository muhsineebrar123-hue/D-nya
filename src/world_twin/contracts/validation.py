from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _validate_odcs_contract(path: Path) -> list[str]:
    errors: list[str] = []
    payload = _load_yaml(path)
    required_top_level = ["dataContractSpecification", "id", "info", "models"]
    for key in required_top_level:
        if key not in payload:
            errors.append(f"{path.name}: missing top-level key '{key}'")

    info = payload.get("info", {})
    for key in ["title", "version", "owner"]:
        if key not in info:
            errors.append(f"{path.name}: info.{key} is required")

    models = payload.get("models", {})
    processed_features = models.get("processed_features", {})
    if not processed_features:
        errors.append(f"{path.name}: models.processed_features is required")
        return errors

    fields = processed_features.get("fields", {})
    required_fields = [
        "cell_id",
        "temperature_c",
        "precipitation_mm",
        "habitat_suitability",
        "biodiversity_index",
        "human_pressure",
        "uncertainty",
    ]
    for key in required_fields:
        if key not in fields:
            errors.append(f"{path.name}: models.processed_features.fields.{key} is required")

    return errors


def validate_contract_bundle(project_root: Path) -> list[str]:
    contracts_dir = project_root / "contracts"
    examples_dir = project_root / "examples"
    errors: list[str] = []

    required_contract_files = [
        contracts_dir / "processed_features.odcs.yaml",
        contracts_dir / "processed_features.schema.json",
        contracts_dir / "scenario_spec.schema.json",
        contracts_dir / "intervention_catalog.schema.json",
        contracts_dir / "run_manifest.schema.json",
    ]
    for path in required_contract_files:
        if not path.exists():
            errors.append(f"Missing required contract file: {path.as_posix()}")
    if errors:
        return errors

    errors.extend(_validate_odcs_contract(contracts_dir / "processed_features.odcs.yaml"))

    schema_example_pairs = [
        ("processed_features.schema.json", "processed_features_contract_sample.json"),
        ("scenario_spec.schema.json", "scenario_spec.json"),
        ("intervention_catalog.schema.json", "intervention_catalog.json"),
        ("run_manifest.schema.json", "run_manifest_sample.json"),
    ]
    for schema_name, example_name in schema_example_pairs:
        schema_path = contracts_dir / schema_name
        example_path = examples_dir / example_name

        if not example_path.exists():
            errors.append(f"Missing example file for {schema_name}: {example_path.as_posix()}")
            continue

        schema_payload = _load_json(schema_path)
        example_payload = _load_json(example_path)

        try:
            Draft202012Validator.check_schema(schema_payload)
            Draft202012Validator(schema_payload).validate(example_payload)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{schema_name} validation failed with {example_name}: {type(exc).__name__}: {exc}")

    return errors
