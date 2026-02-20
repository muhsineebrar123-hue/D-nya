from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_SCRIPT = PROJECT_ROOT / "scripts" / "generate_run_report.py"


def test_generate_run_report_writes_json_and_markdown(tmp_path: Path) -> None:
    manifest_path = tmp_path / "fixture-run" / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(
            {
                "run_id": "fixture-run-001",
                "generated_at": "2026-02-20T00:00:00Z",
                "hashes": {
                    "raw_dataset_hash": "sha256:raw",
                    "processed_features_hash": "sha256:features",
                    "config_hash": "sha256:config",
                    "engine_version": "git:testsha",
                },
                "inputs": {
                    "raw_run_dir": "tests/fixtures/raw/fixture-run-001",
                    "scenario_spec": "examples/scenario_spec.json",
                    "intervention_catalog": "examples/intervention_catalog.json",
                },
                "outputs": {
                    "processed_features_file": "tests/fixtures/processed/fixture-run-001/features.json",
                    "stac_items": ["runs/fixture/stac/item.json"],
                    "rasters": ["runs/fixture/rasters/habitat.tif"],
                    "reports": [],
                },
                "metrics": {
                    "mean_habitat": 0.5,
                    "mean_biodiversity": 0.4,
                },
            }
        ),
        encoding="utf-8",
    )

    subprocess.run(
        [sys.executable, str(REPORT_SCRIPT), "--manifest", str(manifest_path)],
        check=True,
    )

    out_json = manifest_path.parent / "reports" / "run_report.json"
    out_md = manifest_path.parent / "reports" / "run_report.md"
    assert out_json.exists()
    assert out_md.exists()

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["run_id"] == "fixture-run-001"
    assert payload["output_counts"]["stac_items"] == 1
    assert payload["output_counts"]["rasters"] == 1

    md_content = out_md.read_text(encoding="utf-8")
    assert "Run Report" in md_content
    assert "fixture-run-001" in md_content
