from __future__ import annotations

import json
import re
from pathlib import Path

from world_twin.data_pipeline.manifest import build_run_manifest


SHA256_PATTERN = re.compile(r"^sha256:[a-f0-9]{64}$")


def test_build_run_manifest_writes_hash_chain(tmp_path: Path) -> None:
    run_id = "run-xyz"
    raw_run_dir = tmp_path / "raw" / run_id
    raw_run_dir.mkdir(parents=True, exist_ok=True)
    (raw_run_dir / "manifest.json").write_text(json.dumps({"request": {"bbox": [0, 0, 1, 1]}}), encoding="utf-8")
    (raw_run_dir / "gbif.json").write_text(
        json.dumps([{"decimalLatitude": 10, "decimalLongitude": 20}]),
        encoding="utf-8",
    )

    processed_features_dir = tmp_path / "processed" / run_id
    processed_features_dir.mkdir(parents=True, exist_ok=True)
    processed_features_file = processed_features_dir / "features.json"
    processed_features_file.write_text(
        json.dumps(
            {
                "run_id": run_id,
                "generated_at": "2026-02-16T00:00:00Z",
                "source_dir": str(raw_run_dir.as_posix()),
                "contract_version": "1.0.0",
                "cells": [
                    {
                        "cell_id": "N10_E020",
                        "gbif_observations": 1,
                        "worldcover_tiles": 0,
                        "temperature_c": 20.0,
                        "precipitation_mm": 100.0,
                        "habitat_suitability": 0.5,
                        "biodiversity_index": 0.3,
                        "human_pressure": 0.4,
                        "uncertainty": 0.2,
                    }
                ],
                "summary": {
                    "cell_count": 1,
                    "gbif_records": 1,
                    "worldcover_features": 0,
                    "era5_available": False,
                },
            }
        ),
        encoding="utf-8",
    )

    scenario_spec = tmp_path / "scenario_spec.json"
    scenario_spec.write_text(
        json.dumps(
            {
                "scenario_id": "s1",
                "region_id": "r1",
                "grid_resolution_deg": 1.0,
                "timeline": {"steps": 12},
                "deterministic_init": {"seed": 42, "mode": "processed_features"},
                "interventions": [],
                "compare": {
                    "habitat_weight": 0.35,
                    "biodiversity_weight": 0.35,
                    "human_pressure_weight": 0.2,
                    "uncertainty_weight": 0.1,
                    "cost_weight": 0.0,
                },
            }
        ),
        encoding="utf-8",
    )

    intervention_catalog = tmp_path / "intervention_catalog.json"
    intervention_catalog.write_text(
        json.dumps(
            {
                "catalog_version": "1.0.0",
                "interventions": [],
            }
        ),
        encoding="utf-8",
    )

    out_file = build_run_manifest(
        raw_run_dir=raw_run_dir,
        processed_features_file=processed_features_file,
        scenario_spec=scenario_spec,
        intervention_catalog=intervention_catalog,
        runs_root=tmp_path / "runs",
        project_root=tmp_path,
        engine_version="test-engine-sha",
        stac_items=["stac/item-1.json"],
        auto_generate_stac=False,
        auto_generate_cog=False,
        reports=["runs/report-1.json"],
    )
    assert out_file.exists()

    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["run_id"] == run_id
    assert payload["hashes"]["engine_version"] == "test-engine-sha"
    assert SHA256_PATTERN.match(payload["hashes"]["raw_dataset_hash"])
    assert SHA256_PATTERN.match(payload["hashes"]["processed_features_hash"])
    assert SHA256_PATTERN.match(payload["hashes"]["config_hash"])
    assert payload["inputs"]["intervention_catalog"] == intervention_catalog.as_posix()
    assert payload["outputs"]["stac_items"] == ["stac/item-1.json"]
    assert payload["outputs"]["rasters"] == []
    assert payload["outputs"]["reports"] == ["runs/report-1.json"]


def test_build_run_manifest_auto_generates_stac_and_links_item(tmp_path: Path) -> None:
    run_id = "run-stac"
    raw_run_dir = tmp_path / "raw" / run_id
    raw_run_dir.mkdir(parents=True, exist_ok=True)
    (raw_run_dir / "manifest.json").write_text(json.dumps({"request": {"bbox": [0, 0, 1, 1]}}), encoding="utf-8")

    processed_features_dir = tmp_path / "processed" / run_id
    processed_features_dir.mkdir(parents=True, exist_ok=True)
    processed_features_file = processed_features_dir / "features.json"
    processed_features_file.write_text(
        json.dumps(
            {
                "run_id": run_id,
                "generated_at": "2026-02-16T00:00:00Z",
                "source_dir": str(raw_run_dir.as_posix()),
                "contract_version": "1.0.0",
                "cells": [
                    {
                        "cell_id": "N10_E020",
                        "gbif_observations": 1,
                        "worldcover_tiles": 0,
                        "temperature_c": 20.0,
                        "precipitation_mm": 100.0,
                        "habitat_suitability": 0.5,
                        "biodiversity_index": 0.3,
                        "human_pressure": 0.4,
                        "uncertainty": 0.2,
                    }
                ],
                "summary": {
                    "cell_count": 1,
                    "gbif_records": 1,
                    "worldcover_features": 0,
                    "era5_available": False,
                },
            }
        ),
        encoding="utf-8",
    )

    scenario_spec = tmp_path / "scenario_spec.json"
    scenario_spec.write_text(
        json.dumps(
            {
                "scenario_id": "s1",
                "region_id": "r1",
                "grid_resolution_deg": 1.0,
                "timeline": {"steps": 12},
                "deterministic_init": {"seed": 42, "mode": "processed_features"},
                "interventions": [],
                "compare": {
                    "habitat_weight": 0.35,
                    "biodiversity_weight": 0.35,
                    "human_pressure_weight": 0.2,
                    "uncertainty_weight": 0.1,
                    "cost_weight": 0.0,
                },
            }
        ),
        encoding="utf-8",
    )

    runs_root = tmp_path / "runs"
    out_file = build_run_manifest(
        raw_run_dir=raw_run_dir,
        processed_features_file=processed_features_file,
        scenario_spec=scenario_spec,
        runs_root=runs_root,
        project_root=tmp_path,
        engine_version="test-engine-sha",
        auto_generate_cog=False,
    )

    payload = json.loads(out_file.read_text(encoding="utf-8"))
    stac_items = payload["outputs"]["stac_items"]
    assert stac_items == [f"runs/{run_id}/stac/items/{run_id}-processed-features.json"]
    assert payload["outputs"]["rasters"] == []

    catalog_path = runs_root / run_id / "stac" / "catalog.json"
    collection_path = runs_root / run_id / "stac" / "collection.json"
    item_path = runs_root / run_id / "stac" / "items" / f"{run_id}-processed-features.json"
    assert catalog_path.exists()
    assert collection_path.exists()
    assert item_path.exists()

    item_payload = json.loads(item_path.read_text(encoding="utf-8"))
    assert "processed_features" in item_payload["assets"]
