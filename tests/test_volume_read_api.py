from __future__ import annotations

import gzip
import json
from io import BytesIO
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from world_twin.api.main import app


client = TestClient(app)


def _create_volume_run(tmp_path: Path) -> tuple[str, Path]:
    scenario_path = tmp_path / "scenario_volume_read.json"
    era5_path = tmp_path / "era5_volume_read.nc"
    outputs_root = tmp_path / "outputs"

    scenario_path.write_text(
        json.dumps({"scenario_id": "volume-read-api", "steps": 4, "interventions": []}),
        encoding="utf-8",
    )
    era5_path.write_text("mock era5 content", encoding="utf-8")

    payload = {
        "scenario_path": str(scenario_path),
        "seed": 505,
        "mode": "volume3d",
        "volume": {"nz": 4, "steps": 4, "zarr_version": 3, "append_supported": True},
        "inputs": {"era5_path": str(era5_path)},
        "outputs": {"outputs_root": str(outputs_root)},
    }
    response = client.post("/twin/run", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["run_id"]
    return body["run_id"], outputs_root


def test_volume_read_endpoints_return_expected_shapes(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)

    field_response = client.get(
        "/volume/field",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t": 1,
            "z": 2,
            "outputs_root": str(outputs_root),
        },
    )
    assert field_response.status_code == 200
    field_payload = field_response.json()
    assert field_payload["field"] == "tracer"
    assert field_payload["t_index"] == 1
    assert field_payload["z_index"] == 2
    assert field_payload["shape"]["y"] == len(field_payload["y_coords"])
    assert field_payload["shape"]["x"] == len(field_payload["x_coords"])
    assert len(field_payload["values"]) == field_payload["shape"]["y"]
    assert len(field_payload["values"][0]) == field_payload["shape"]["x"]

    profile_response = client.get(
        "/volume/profile",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t": 1,
            "y": 1,
            "x": 2,
            "outputs_root": str(outputs_root),
        },
    )
    assert profile_response.status_code == 200
    profile_payload = profile_response.json()
    assert profile_payload["field"] == "tracer"
    assert profile_payload["t_index"] == 1
    assert profile_payload["y_index"] == 1
    assert profile_payload["x_index"] == 2
    assert len(profile_payload["z_coords"]) == 4
    assert len(profile_payload["values"]) == 4

    cube_response = client.get(
        "/volume/cube",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t_start": 0,
            "t_stop": 2,
            "z_start": 1,
            "z_stop": 3,
            "y_start": 0,
            "y_stop": 2,
            "x_start": 0,
            "x_stop": 3,
            "outputs_root": str(outputs_root),
        },
    )
    assert cube_response.status_code == 200
    cube_payload = cube_response.json()
    assert cube_payload["shape"] == {"t": 2, "z": 2, "y": 2, "x": 3}
    assert cube_payload["slices"] == {"t": [0, 2], "z": [1, 3], "y": [0, 2], "x": [0, 3]}
    assert len(cube_payload["values"]) == 2
    assert len(cube_payload["values"][0]) == 2
    assert len(cube_payload["values"][0][0]) == 2
    assert len(cube_payload["values"][0][0][0]) == 3


def test_volume_profile_supports_lat_lon_nearest_selector(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)

    field_response = client.get(
        "/volume/field",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t": 0,
            "z": 0,
            "outputs_root": str(outputs_root),
        },
    )
    assert field_response.status_code == 200
    field_payload = field_response.json()
    lat = field_payload["y_coords"][3]
    lon = field_payload["x_coords"][5]

    profile_response = client.get(
        "/volume/profile",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t": 0,
            "lat": lat,
            "lon": lon,
            "outputs_root": str(outputs_root),
        },
    )
    assert profile_response.status_code == 200
    profile_payload = profile_response.json()
    assert profile_payload["y_index"] == 3
    assert profile_payload["x_index"] == 5
    assert len(profile_payload["values"]) == 4


def test_volume_profile_requires_lat_lon_pair(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/profile",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t": 0,
            "lat": 10.0,
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 400
    assert "Both 'lat' and 'lon'" in response.json()["detail"]


def test_volume_field_supports_decimation_strides(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)

    full = client.get(
        "/volume/field",
        params={"run_id": run_id, "field": "tracer", "t": 0, "z": 0, "outputs_root": str(outputs_root)},
    )
    decimated = client.get(
        "/volume/field",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t": 0,
            "z": 0,
            "y_stride": 2,
            "x_stride": 3,
            "outputs_root": str(outputs_root),
        },
    )
    assert full.status_code == 200
    assert decimated.status_code == 200
    full_payload = full.json()
    decimated_payload = decimated.json()

    expected_y = len(range(0, full_payload["shape"]["y"], 2))
    expected_x = len(range(0, full_payload["shape"]["x"], 3))
    assert decimated_payload["shape"] == {"y": expected_y, "x": expected_x}
    assert len(decimated_payload["values"]) == expected_y
    assert len(decimated_payload["values"][0]) == expected_x


def test_volume_cube_supports_decimation_strides(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/cube",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t_start": 0,
            "t_stop": 4,
            "z_start": 0,
            "z_stop": 4,
            "y_start": 0,
            "y_stop": 5,
            "x_start": 0,
            "x_stop": 7,
            "t_stride": 2,
            "z_stride": 2,
            "y_stride": 2,
            "x_stride": 3,
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["shape"] == {"t": 2, "z": 2, "y": 3, "x": 3}
    assert len(payload["values"]) == 2
    assert len(payload["values"][0]) == 2
    assert len(payload["values"][0][0]) == 3
    assert len(payload["values"][0][0][0]) == 3


def test_volume_cube_supports_lat_lon_radius_window(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    field_response = client.get(
        "/volume/field",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t": 0,
            "z": 0,
            "outputs_root": str(outputs_root),
        },
    )
    assert field_response.status_code == 200
    field_payload = field_response.json()
    lat = field_payload["y_coords"][4]
    lon = field_payload["x_coords"][5]

    response = client.get(
        "/volume/cube",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t_start": 0,
            "t_stop": 2,
            "z_start": 0,
            "z_stop": 2,
            "lat": lat,
            "lon": lon,
            "radius": 1,
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["shape"] == {"t": 2, "z": 2, "y": 3, "x": 3}


def test_volume_cube_rejects_incomplete_coordinate_window(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/cube",
        params={
            "run_id": run_id,
            "field": "tracer",
            "lat": 10.0,
            "lon": 20.0,
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 400
    assert "Coordinate window requires" in response.json()["detail"]


def test_volume_cube_rejects_mixed_coordinate_and_index_window(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/cube",
        params={
            "run_id": run_id,
            "field": "tracer",
            "lat": 10.0,
            "lon": 20.0,
            "radius": 1,
            "y_start": 1,
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 400
    assert "Do not combine 'lat/lon/radius'" in response.json()["detail"]


def test_volume_field_rejects_non_positive_stride(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/field",
        params={
            "run_id": run_id,
            "field": "tracer",
            "y_stride": 0,
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 400
    assert "'y_stride' must be > 0." in response.json()["detail"]


def test_volume_cube_enforces_max_values(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/cube",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t_start": 0,
            "t_stop": 4,
            "z_start": 0,
            "z_stop": 4,
            "y_start": 0,
            "y_stop": 2,
            "x_start": 0,
            "x_stop": 2,
            "max_values": 10,
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 400
    assert "exceeds max_values" in response.json()["detail"]


def test_volume_field_rejects_unknown_field(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/field",
        params={
            "run_id": run_id,
            "field": "unknown_field",
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 400
    assert "not declared in fields_index.json" in response.json()["detail"]


def test_volume_field_returns_404_for_missing_run(tmp_path: Path) -> None:
    response = client.get(
        "/volume/field",
        params={
            "run_id": "missing-run",
            "field": "tracer",
            "outputs_root": str(tmp_path / "outputs"),
        },
    )
    assert response.status_code == 404


def test_volume_cube_binary_npz_response(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/cube/binary",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t_start": 0,
            "t_stop": 2,
            "z_start": 0,
            "z_stop": 2,
            "y_start": 0,
            "y_stop": 3,
            "x_start": 0,
            "x_stop": 4,
            "binary_format": "npz",
            "value_dtype": "float16",
            "chunk_bytes": 512,
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 200
    assert response.headers["x-volume-binary-format"] == "npz"
    assert response.headers["x-volume-value-dtype"] == "float16"
    assert response.headers["x-volume-quantization"] == "none"
    assert response.headers["x-volume-compression"] == "none"
    assert response.headers["x-volume-chunk-bytes"] == "512"
    assert "attachment; filename=" in response.headers["content-disposition"]

    with np.load(BytesIO(response.content), allow_pickle=False) as payload:
        assert {"values", "t_coords", "z_coords", "y_coords", "x_coords", "meta_json"}.issubset(payload.files)
        values = payload["values"]
        assert values.shape == (2, 2, 3, 4)
        assert values.dtype == np.float16


def test_volume_cube_binary_npy_response(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/cube/binary",
        params={
            "run_id": run_id,
            "field": "tracer",
            "t_start": 0,
            "t_stop": 2,
            "z_start": 0,
            "z_stop": 2,
            "y_start": 0,
            "y_stop": 2,
            "x_start": 0,
            "x_stop": 3,
            "binary_format": "npy",
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 200
    assert response.headers["x-volume-binary-format"] == "npy"
    arr = np.load(BytesIO(response.content), allow_pickle=False)
    assert arr.shape == (2, 2, 2, 3)


def test_volume_cube_binary_scale_offset_quantization(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/cube/binary",
        params={
            "run_id": run_id,
            "field": "tracer",
            "binary_format": "npz",
            "quantization": "scale_offset",
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 200
    assert response.headers["x-volume-quantization"] == "scale_offset"
    assert response.headers["x-volume-stored-dtype"] == "uint16"
    assert "x-volume-scale" in response.headers
    assert "x-volume-offset" in response.headers

    with np.load(BytesIO(response.content), allow_pickle=False) as payload:
        values = payload["values"]
        assert values.dtype == np.uint16
        meta = json.loads(str(payload["meta_json"]))
        assert meta["quantization"] == "scale_offset"
        assert meta["stored_dtype"] == "uint16"


def test_volume_cube_binary_gzip_compression(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/cube/binary",
        params={
            "run_id": run_id,
            "field": "tracer",
            "binary_format": "npy",
            "compression": "gzip",
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 200
    assert response.headers["x-volume-compression"] == "gzip"
    assert response.headers["content-encoding"] == "gzip"
    decompressed = (
        gzip.decompress(response.content)
        if response.content.startswith(b"\x1f\x8b")
        else response.content
    )
    arr = np.load(BytesIO(decompressed), allow_pickle=False)
    assert arr.ndim == 4


def test_volume_cube_binary_rejects_unknown_format(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/cube/binary",
        params={
            "run_id": run_id,
            "field": "tracer",
            "binary_format": "csv",
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 400
    assert "binary_format must be one of" in response.json()["detail"]


def test_volume_cube_binary_rejects_invalid_chunk_bytes(tmp_path: Path) -> None:
    run_id, outputs_root = _create_volume_run(tmp_path)
    response = client.get(
        "/volume/cube/binary",
        params={
            "run_id": run_id,
            "field": "tracer",
            "chunk_bytes": 0,
            "outputs_root": str(outputs_root),
        },
    )
    assert response.status_code == 400
    assert "chunk_bytes must be > 0." in response.json()["detail"]
