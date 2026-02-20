from __future__ import annotations

import json
from pathlib import Path

from world_twin.data_pipeline.normalize import build_features


def test_build_features_generates_processed_file(tmp_path: Path) -> None:
    run_id = "run-abc"
    raw_run = tmp_path / "raw" / run_id
    raw_run.mkdir(parents=True, exist_ok=True)

    manifest = {"request": {"bbox": [26.0, 36.0, 45.0, 42.5]}}
    gbif = [
        {"decimalLatitude": 36.7, "decimalLongitude": 30.5},
        {"decimalLatitude": 36.75, "decimalLongitude": 30.52},
    ]
    worldcover = [{"bbox": [30.0, 36.0, 31.0, 37.0]}]
    era5 = [{"temperature_c_mean": 18.2, "precipitation_mm_total": 512.5}]

    (raw_run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (raw_run / "gbif.json").write_text(json.dumps(gbif), encoding="utf-8")
    (raw_run / "worldcover.json").write_text(json.dumps(worldcover), encoding="utf-8")
    (raw_run / "era5.json").write_text(json.dumps(era5), encoding="utf-8")

    out_file = build_features(raw_run_dir=raw_run, processed_root=tmp_path / "processed")
    assert out_file.exists()

    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["run_id"] == run_id
    assert payload["contract_version"] == "1.0.0"
    assert payload["summary"]["cell_count"] >= 1
    assert payload["summary"]["era5_available"] is True
