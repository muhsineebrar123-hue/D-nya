from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from world_twin.api.main import app
import world_twin.processing.algorithms.twin_volume3d as twin_volume3d_module


client = TestClient(app)


def test_workbench_job_uses_default_input_paths_when_missing(tmp_path: Path) -> None:
    outputs_root = tmp_path / "outputs"
    payload = {
        "algorithm_id": "twin.volume3d.run",
        "compute_profile": "fast",
        "outputs_root": str(outputs_root),
        "params": {},
    }

    create_response = client.post("/workbench/jobs", json=payload)
    assert create_response.status_code == 200
    created = create_response.json()
    job_id = created["job_id"]

    final = created
    for _ in range(60):
        status_response = client.get(f"/workbench/jobs/{job_id}", params={"outputs_root": str(outputs_root)})
        assert status_response.status_code == 200
        final = status_response.json()
        if final["status"] in {"done", "failed"}:
            break
        time.sleep(0.1)

    assert final["status"] == "done", f"job failed: {final.get('error')}"
    assert final["result"] is not None


def test_workbench_job_accepts_json_string_params(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario_json_string.json"
    era5_path = tmp_path / "era5_json_string.nc"
    outputs_root = tmp_path / "outputs"

    scenario_path.write_text(
        json.dumps({"scenario_id": "workbench-json-string", "steps": 3, "interventions": []}),
        encoding="utf-8",
    )
    era5_path.write_text("mock era5 content", encoding="utf-8")

    payload = {
        "algorithm_id": "twin.volume3d.run",
        "compute_profile": "fast",
        "outputs_root": str(outputs_root),
        "params": {
            "scenario_path": str(scenario_path),
            "era5_path": str(era5_path),
            "seed": 505,
            "overrides_patch": "[]",
            "volume": '{"steps": 3, "zarr_version": 3, "append_supported": true}',
        },
    }

    create_response = client.post("/workbench/jobs", json=payload)
    assert create_response.status_code == 200
    created = create_response.json()
    job_id = created["job_id"]

    final = created
    for _ in range(60):
        status_response = client.get(f"/workbench/jobs/{job_id}", params={"outputs_root": str(outputs_root)})
        assert status_response.status_code == 200
        final = status_response.json()
        if final["status"] in {"done", "failed"}:
            break
        time.sleep(0.1)

    assert final["status"] == "done", f"job failed: {final.get('error')}"
    assert final["result"] is not None
    assert final["result"]["compute_plan"]["effective_steps"] >= 1


def test_workbench_job_accepts_feature_run_id(tmp_path: Path, monkeypatch) -> None:
    scenario_path = tmp_path / "scenario_feature_init.json"
    era5_path = tmp_path / "era5_feature_init.nc"
    outputs_root = tmp_path / "outputs"
    processed_root = tmp_path / "data" / "processed"
    feature_run_id = "feature-run-001"
    feature_dir = processed_root / feature_run_id

    scenario_path.write_text(
        json.dumps({"scenario_id": "workbench-feature-init", "steps": 3, "interventions": []}),
        encoding="utf-8",
    )
    era5_path.write_text("mock era5 content", encoding="utf-8")
    feature_dir.mkdir(parents=True, exist_ok=True)
    (feature_dir / "features.json").write_text(
        json.dumps(
            {
                "run_id": feature_run_id,
                "cells": [
                    {
                        "cell_id": "c-1",
                        "habitat_suitability": 0.72,
                        "biodiversity_index": 0.66,
                        "human_pressure": 0.33,
                        "uncertainty": 0.21,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(twin_volume3d_module, "_DEFAULT_PROCESSED_ROOT", processed_root)

    payload = {
        "algorithm_id": "twin.volume3d.run",
        "compute_profile": "fast",
        "outputs_root": str(outputs_root),
        "params": {
            "scenario_path": str(scenario_path),
            "era5_path": str(era5_path),
            "feature_run_id": feature_run_id,
            "seed": 505,
        },
    }

    create_response = client.post("/workbench/jobs", json=payload)
    assert create_response.status_code == 200
    created = create_response.json()
    job_id = created["job_id"]

    final = created
    for _ in range(60):
        status_response = client.get(f"/workbench/jobs/{job_id}", params={"outputs_root": str(outputs_root)})
        assert status_response.status_code == 200
        final = status_response.json()
        if final["status"] in {"done", "failed"}:
            break
        time.sleep(0.1)

    assert final["status"] == "done", f"job failed: {final.get('error')}"
    assert final["result"] is not None
    assert final["result"]["feature_init"]["feature_run_id"] == feature_run_id
    assert Path(final["result"]["feature_init"]["feature_file"]).name == "features.json"


def test_workbench_job_lifecycle_volume_roi(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario_workbench.json"
    era5_path = tmp_path / "era5_workbench.nc"
    outputs_root = tmp_path / "outputs"

    scenario_path.write_text(
        json.dumps({"scenario_id": "workbench-volume", "steps": 4, "interventions": []}),
        encoding="utf-8",
    )
    era5_path.write_text("mock era5 content", encoding="utf-8")

    payload = {
        "algorithm_id": "twin.volume3d.run",
        "compute_profile": "fast",
        "outputs_root": str(outputs_root),
        "roi": {"type": "bbox", "crs": "EPSG:4326", "bounds": [20.0, 20.0, 80.0, 80.0]},
        "params": {
            "scenario_path": str(scenario_path),
            "era5_path": str(era5_path),
            "seed": 707,
            "volume": {"steps": 4, "zarr_version": 3, "append_supported": True},
        },
    }

    create_response = client.post("/workbench/jobs", json=payload)
    assert create_response.status_code == 200
    created = create_response.json()
    job_id = created["job_id"]
    assert created["algorithm_id"] == "twin.volume3d.run"
    assert created["status"] in {"queued", "running"}

    # Poll until done/failed. Workbench runner is async.
    final = created
    for _ in range(60):
        status_response = client.get(f"/workbench/jobs/{job_id}", params={"outputs_root": str(outputs_root)})
        assert status_response.status_code == 200
        final = status_response.json()
        if final["status"] in {"done", "failed"}:
            break
        time.sleep(0.1)

    assert final["status"] == "done", f"job failed: {final.get('error')}"
    assert final["result"] is not None
    assert final["result"]["roi_applied"] is True
    assert final["result"]["compute_plan"]["profile"] == "fast"
    assert final["result"]["compute_plan"]["effective_steps"] >= 1
    assert isinstance(final["result"]["layers"], list)
    assert any(layer["kind"] == "volume3d" for layer in final["result"]["layers"])
    assert Path(final["result"]["volume_store_path"]).exists()
    assert Path(final["result"]["manifest_path"]).exists()

    list_response = client.get("/workbench/jobs", params={"outputs_root": str(outputs_root)})
    assert list_response.status_code == 200
    listed = list_response.json()
    assert any(item["job_id"] == job_id for item in listed)

    logs_response = client.get(f"/workbench/jobs/{job_id}/logs", params={"outputs_root": str(outputs_root)})
    assert logs_response.status_code == 200
    logs = logs_response.json()["log"]
    assert "running" in logs.lower()
    assert "progress=" in logs.lower()


def test_workbench_cancel_unknown_job_returns_404(tmp_path: Path) -> None:
    outputs_root = tmp_path / "outputs"
    response = client.post("/workbench/jobs/does-not-exist/cancel", params={"outputs_root": str(outputs_root)})
    assert response.status_code == 404


def test_workbench_job_cancel_flow(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario_cancel.json"
    era5_path = tmp_path / "era5_cancel.nc"
    outputs_root = tmp_path / "outputs"

    scenario_path.write_text(
        json.dumps({"scenario_id": "workbench-cancel", "steps": 20, "interventions": []}),
        encoding="utf-8",
    )
    era5_path.write_text("mock era5 content", encoding="utf-8")

    payload = {
        "algorithm_id": "twin.volume3d.run",
        "compute_profile": "heavy",
        "outputs_root": str(outputs_root),
        "params": {
            "scenario_path": str(scenario_path),
            "era5_path": str(era5_path),
            "steps": 80,
            "seed": 919,
            "volume": {"steps": 120, "nz": 16, "append_supported": True, "zarr_version": 3},
        },
    }

    create_response = client.post("/workbench/jobs", json=payload)
    assert create_response.status_code == 200
    created = create_response.json()
    job_id = created["job_id"]

    cancel_response = client.post(f"/workbench/jobs/{job_id}/cancel", params={"outputs_root": str(outputs_root)})
    assert cancel_response.status_code == 200
    canceled = cancel_response.json()
    assert canceled["job_id"] == job_id
    assert canceled["status"] in {"canceled", "running", "queued", "done"}

    final = canceled
    for _ in range(120):
        status_response = client.get(f"/workbench/jobs/{job_id}", params={"outputs_root": str(outputs_root)})
        assert status_response.status_code == 200
        final = status_response.json()
        if final["status"] in {"done", "failed", "canceled"}:
            break
        time.sleep(0.1)

    assert final["status"] in {"canceled", "done"}

    logs_response = client.get(f"/workbench/jobs/{job_id}/logs", params={"outputs_root": str(outputs_root)})
    assert logs_response.status_code == 200
    logs = logs_response.json()["log"].lower()
    if final["status"] == "canceled":
        assert "cancel" in logs
