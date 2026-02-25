from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from world_twin.api.main import app
from world_twin.processing.algorithms.twin_volume3d import TwinVolume3DAlgorithm
import world_twin.processing.algorithms.twin_volume3d as twin_volume3d_module


client = TestClient(app)


def test_workbench_algorithms_list_and_schema() -> None:
    response = client.get("/workbench/algorithms")
    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload, list)
    assert payload
    algo_ids = {item["id"] for item in payload}
    assert "twin.volume3d.run" in algo_ids

    schema_response = client.get("/workbench/algorithms/twin.volume3d.run/schema")
    assert schema_response.status_code == 200
    schema_payload = schema_response.json()
    assert schema_payload["algorithm_id"] == "twin.volume3d.run"
    assert schema_payload["schema"]["type"] == "object"
    props = schema_payload["schema"]["properties"]
    assert "scenario_path" in props
    assert "era5_path" in props
    assert "feature_run_id" in props
    assert props["scenario_path"]["default"] == "examples/workbench_scenario.json"
    assert props["era5_path"]["default"] == "examples/workbench_era5.nc"
    assert props["feature_run_id"]["default"] == ""


def test_twin_volume3d_schema_lists_available_feature_runs(tmp_path: Path, monkeypatch) -> None:
    processed_root = tmp_path / "data" / "processed"
    (processed_root / "run-b").mkdir(parents=True, exist_ok=True)
    (processed_root / "run-a").mkdir(parents=True, exist_ok=True)
    (processed_root / "run-b" / "features.json").write_text(
        '{"generated_at":"2026-02-25T00:00:00Z","summary":{"cell_count":7}}',
        encoding="utf-8",
    )
    (processed_root / "run-a" / "features.json").write_text(
        '{"cells":[{"cell_id":"c1"},{"cell_id":"c2"}]}',
        encoding="utf-8",
    )

    monkeypatch.setattr(twin_volume3d_module, "_DEFAULT_PROCESSED_ROOT", processed_root)

    schema = TwinVolume3DAlgorithm().schema()
    feature_prop = schema["properties"]["feature_run_id"]
    assert feature_prop["enum"] == ["", "run-a", "run-b"]
    metadata = feature_prop["x-run-metadata"]
    assert metadata["run-b"]["cell_count"] == 7
    assert metadata["run-b"]["generated_at"] == "2026-02-25T00:00:00Z"
    assert metadata["run-a"]["cell_count"] == 2
    assert metadata["run-a"]["feature_file"].endswith("run-a/features.json")


def test_workbench_unknown_algorithm_schema_returns_404() -> None:
    response = client.get("/workbench/algorithms/unknown-algo/schema")
    assert response.status_code == 404
