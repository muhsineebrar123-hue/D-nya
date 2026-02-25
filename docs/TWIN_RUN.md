# Twin Run v0

`POST /twin/run` endpointi, deterministik kimlikli bir twin cycle artefakt seti uretir.
`POST /runs` endpointi ayni davranisin alias'idir.

## Request

```json
{
  "scenario_path": "golden/scenarios/all2300_global_mid.json",
  "seed": 42,
  "overrides_patch": [],
  "inputs": {
    "era5_path": "data/raw/example/era5.nc"
  },
  "outputs": {
    "outputs_root": "outputs"
  }
}
```

Volume3D mode request:

```json
{
  "scenario_path": "golden/scenarios/all2300_global_mid.json",
  "seed": 42,
  "mode": "volume3d",
  "volume": {
    "nz": 4,
    "steps": 3,
    "zarr_version": 3,
    "append_supported": true
  },
  "overrides_patch": [],
  "inputs": {
    "era5_path": "data/raw/example/era5.nc"
  },
  "outputs": {
    "outputs_root": "outputs"
  }
}
```

Volume3D + ROI (bbox) request:

```json
{
  "scenario_path": "golden/scenarios/all2300_global_mid.json",
  "seed": 42,
  "mode": "volume3d",
  "volume": {
    "nz": 6,
    "steps": 8,
    "zarr_version": 3,
    "append_supported": true
  },
  "roi": {
    "type": "bbox",
    "crs": "EPSG:4326",
    "bounds": [28.8, 40.9, 29.4, 41.3],
    "z_bounds": [0.0, 1500.0],
    "t_bounds": [1.0, 6.0]
  },
  "overrides_patch": [],
  "inputs": {
    "era5_path": "data/raw/example/era5.nc"
  },
  "outputs": {
    "outputs_root": "outputs"
  }
}
```

## Response

```json
{
  "run_id": "....",
  "semantic_id": "....",
  "artifact_root": "outputs/runs/<run_id>",
  "manifest_path": "outputs/runs/<run_id>/manifest.json",
  "features_path": "outputs/runs/<run_id>/features.json",
  "qa_path": "outputs/runs/<run_id>/qa.json",
  "checksums_path": "outputs/runs/<run_id>/checksums.json",
  "volume_store_path": "outputs/runs/<run_id>/fields.zarr",
  "volume_index_path": "outputs/runs/<run_id>/fields_index.json",
  "roi_applied": true,
  "roi": {
    "type": "bbox",
    "crs": "EPSG:4326",
    "bounds": [28.8, 40.9, 29.4, 41.3]
  }
}
```

## Artifact set

- `outputs/runs/<run_id>/features.json`
- `outputs/runs/<run_id>/qa.json`
- `outputs/runs/<run_id>/manifest.json`
- `outputs/runs/<run_id>/checksums.json`
- `outputs/runs/<run_id>/logs/run.log`
- `outputs/runs/<run_id>/fields.zarr` (mode=`volume3d`)
- `outputs/runs/<run_id>/fields_index.json` (mode=`volume3d`)

ROI notu:
- `roi` sadece `mode=volume3d` icin dikkate alinir.
- `roi.type="bbox"` su anda tam desteklidir.
- ROI uygulandiginda `fields.zarr` attrs icinde `roi` yazilir ve response'ta `roi_applied=true` doner.

## Volume read endpoints

- `GET /volume/field`
  - Query: `run_id`, `field`, `t` (default `0`), `z` (default `0`), `y_stride` (default `1`), `x_stride` (default `1`), `outputs_root` (default `outputs`)
  - Returns a 2D `y,x` slice for one `t,z` position.
- `GET /volume/profile`
  - Query: `run_id`, `field`, `t` (default `0`), `y` (default `0`), `x` (default `0`), optional `lat` + `lon` (nearest `y/x` selector), `z_stride` (default `1`), `outputs_root`
  - Returns vertical profile (`z` axis) values for one `t,y,x` position (or nearest `lat/lon` cell).
- `GET /volume/cube`
  - Query: `run_id`, `field`, `*_start`, `*_stop` for `t,z,y,x`, optional `lat+lon+radius` (coordinate-window selector), optional decimation `t_stride/z_stride/y_stride/x_stride` (default `1`), `max_values` (default `200000`), `outputs_root`
  - Returns a sub-cube in `t,z,y,x` order.
- `GET /volume/cube/binary`
  - Query: same as `/volume/cube` +
    - `binary_format` (`npz` default, or `npy`)
    - `value_dtype` (`float32` default, `float16` optional)
    - `quantization` (`none` default, `scale_offset` optional)
    - `compression` (`none` default, `gzip` optional)
    - `chunk_bytes` (stream chunk size, default `1048576`)
  - Returns `application/octet-stream` payload for large-volume workflows.

## Determinism contract

- Ayni `scenario_sha + seed + overrides_patch + era5_sha + grid_signature` => ayni `semantic_id`.
- Ayni `semantic_id + code_sha` => ayni `run_id`.
