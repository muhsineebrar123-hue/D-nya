from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from world_twin.data_pipeline.manifest import build_run_manifest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_fixture_pipeline_generates_non_empty_rasters_and_stac_assets(tmp_path: Path) -> None:
    pytest.importorskip("rasterio")
    pytest.importorskip("rio_cogeo")

    run_id = "fixture-run-001"
    raw_src = PROJECT_ROOT / "tests" / "fixtures" / "raw" / run_id
    processed_src = PROJECT_ROOT / "tests" / "fixtures" / "processed" / run_id

    raw_dst = tmp_path / "raw" / run_id
    processed_dst = tmp_path / "processed" / run_id
    shutil.copytree(raw_src, raw_dst)
    shutil.copytree(processed_src, processed_dst)

    scenario_spec = PROJECT_ROOT / "examples" / "scenario_spec.json"
    intervention_catalog = PROJECT_ROOT / "examples" / "intervention_catalog.json"

    out_file = build_run_manifest(
        raw_run_dir=raw_dst,
        processed_features_file=processed_dst / "features.json",
        scenario_spec=scenario_spec,
        intervention_catalog=intervention_catalog,
        runs_root=tmp_path / "runs",
        project_root=tmp_path,
        strict_cog=True,
    )

    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert len(payload["outputs"]["stac_items"]) >= 1
    assert len(payload["outputs"]["rasters"]) >= 1

    item_path = tmp_path / "runs" / run_id / "stac" / "items" / f"{run_id}-processed-features.json"
    item_payload = json.loads(item_path.read_text(encoding="utf-8"))
    layer_assets = [key for key in item_payload["assets"] if key.startswith("layer_")]
    assert layer_assets, "Expected at least one layer_* asset in STAC item"
