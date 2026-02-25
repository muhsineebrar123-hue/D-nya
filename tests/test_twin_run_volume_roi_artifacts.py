from __future__ import annotations

import json
from pathlib import Path

import xarray as xr
from fastapi.testclient import TestClient

from world_twin.api.main import app


client = TestClient(app)


def test_twin_run_volume3d_roi_bbox_contract(tmp_path: Path) -> None:
    scenario_path = tmp_path / "scenario_volume_roi.json"
    era5_path = tmp_path / "era5_volume_roi.nc"
    outputs_root = tmp_path / "outputs"

    scenario_path.write_text(
        json.dumps({"scenario_id": "volume-roi-contract", "steps": 6, "interventions": []}),
        encoding="utf-8",
    )
    era5_path.write_text("mock era5 content", encoding="utf-8")

    payload = {
        "scenario_path": str(scenario_path),
        "seed": 909,
        "mode": "volume3d",
        "roi": {"type": "bbox", "crs": "EPSG:4326", "bounds": [20.0, 20.0, 80.0, 80.0]},
        "volume": {"nz": 4, "steps": 6, "zarr_version": 3, "append_supported": True},
        "inputs": {"era5_path": str(era5_path)},
        "outputs": {"outputs_root": str(outputs_root)},
    }

    response = client.post("/twin/run", json=payload)
    assert response.status_code == 200
    body = response.json()

    assert body["roi_applied"] is True
    assert body["roi"]["type"] == "bbox"
    assert Path(body["volume_store_path"]).exists()

    manifest = json.loads(Path(body["manifest_path"]).read_text(encoding="utf-8"))
    assert manifest["outputs"]["volume_roi_applied"] is True
    assert manifest["outputs"]["volume_roi"]["type"] == "bbox"

    ds = xr.open_zarr(body["volume_store_path"], consolidated=False, chunks=None)
    try:
        assert int(ds.sizes["y"]) < 9
        assert int(ds.sizes["x"]) < 18
        assert ds.attrs["roi"]["type"] == "bbox"
    finally:
        ds.close()

