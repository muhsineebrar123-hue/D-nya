from __future__ import annotations

import json
from pathlib import Path

import xarray as xr
from fastapi.testclient import TestClient

from world_twin.api.main import app


client = TestClient(app)


def test_twin_run_volume3d_resume_same_run_id(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario_volume_resume.json"
    era5_path = tmp_path / "era5_volume_resume.nc"
    outputs_root = tmp_path / "outputs"

    scenario_path.write_text(
        json.dumps({"scenario_id": "volume-resume", "steps": 4, "interventions": []}),
        encoding="utf-8",
    )
    era5_path.write_text("mock era5 content", encoding="utf-8")

    payload = {
        "scenario_path": str(scenario_path),
        "seed": 404,
        "mode": "volume3d",
        "volume": {"nz": 4, "steps": 4, "zarr_version": 3, "append_supported": True},
        "inputs": {"era5_path": str(era5_path)},
        "outputs": {"outputs_root": str(outputs_root)},
    }

    first = client.post("/twin/run", json=payload)
    second = client.post("/twin/run", json=payload)
    assert first.status_code == 200
    assert second.status_code == 200

    first_body = first.json()
    second_body = second.json()
    assert first_body["run_id"] == second_body["run_id"]

    ds = xr.open_zarr(second_body["volume_store_path"], consolidated=False, chunks=None)
    try:
        assert int(ds.sizes["t"]) == 4
    finally:
        ds.close()
