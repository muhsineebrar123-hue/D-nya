# Twin Run v0

`POST /twin/run` endpointi, deterministik kimlikli bir twin cycle artefakt seti uretir.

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

## Response

```json
{
  "run_id": "....",
  "semantic_id": "....",
  "artifact_root": "outputs/runs/<run_id>",
  "manifest_path": "outputs/runs/<run_id>/manifest.json",
  "features_path": "outputs/runs/<run_id>/features.json",
  "qa_path": "outputs/runs/<run_id>/qa.json",
  "checksums_path": "outputs/runs/<run_id>/checksums.json"
}
```

## Artifact set

- `outputs/runs/<run_id>/features.json`
- `outputs/runs/<run_id>/qa.json`
- `outputs/runs/<run_id>/manifest.json`
- `outputs/runs/<run_id>/checksums.json`
- `outputs/runs/<run_id>/logs/run.log`

## Determinism contract

- Ayni `scenario_sha + seed + overrides_patch + era5_sha + grid_signature` => ayni `semantic_id`.
- Ayni `semantic_id + code_sha` => ayni `run_id`.
