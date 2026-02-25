from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from world_twin.api.main import app


client = TestClient(app)


def test_twin_run_volume3d_artifact_contract(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario_volume_contract.json"
    era5_path = tmp_path / "era5_volume_contract.nc"
    outputs_root = tmp_path / "outputs"

    scenario_path.write_text(
        json.dumps({"scenario_id": "volume-contract", "steps": 3, "interventions": []}),
        encoding="utf-8",
    )
    era5_path.write_text("mock era5 content", encoding="utf-8")

    payload = {
        "scenario_path": str(scenario_path),
        "seed": 303,
        "mode": "volume3d",
        "volume": {"nz": 4, "steps": 3, "zarr_version": 3, "append_supported": True},
        "inputs": {"era5_path": str(era5_path)},
        "outputs": {"outputs_root": str(outputs_root)},
    }

    response = client.post("/twin/run", json=payload)
    assert response.status_code == 200
    body = response.json()

    assert body["run_id"]
    assert body["volume_store_path"]
    assert body["volume_index_path"]
    assert Path(body["volume_store_path"]).exists()
    assert Path(body["volume_store_path"], "zarr.json").exists()
    assert Path(body["volume_index_path"]).exists()

    manifest = json.loads(Path(body["manifest_path"]).read_text(encoding="utf-8"))
    assert manifest["outputs"]["volume_store"] == "fields.zarr"
    assert manifest["outputs"]["volume_index"] == "fields_index.json"
    assert manifest["outputs"]["volume_format"] == "zarr-v3"
    assert manifest["outputs"]["volume_dims"] == ["t", "z", "y", "x"]

    qa = json.loads(Path(body["qa_path"]).read_text(encoding="utf-8"))
    assert qa["gates"]["volume_backend"]["status"] == "ok"
    assert qa["gates"]["volume_backend"]["zarr_version"] == 3
    assert qa["gates"]["volume_backend"]["append_supported"] is True
