# Reproducibility Notes

## Goal
Make every run traceable and reproducible by locking data/config/model contracts.

## Contract files
- `contracts/processed_features.odcs.yaml`
- `contracts/processed_features.schema.json`
- `contracts/scenario_spec.schema.json`
- `contracts/intervention_catalog.schema.json`
- `contracts/run_manifest.schema.json`

## Dependency profiles
- Core/dev:
  - `requirements.txt`
  - `requirements-dev.txt`
- Geo (COG strict gate):
  - `requirements-geo.txt`
  - or package extra: `pip install -e ".[geo]"`

Windows bootstrap helper:
- `scripts/bootstrap_geo.ps1 -InstallCore`

## Validation command
```bat
set PYTHONPATH=src
python scripts/validate_contracts.py
```

Extended gate (bash):
```bash
bash scripts/validate_contracts.sh
```

## Run manifest generation
```bat
set PYTHONPATH=src
python scripts/generate_run_manifest.py --run-id <run_id>
```
Default output:
- `runs/<run_id>/manifest.json`
- `runs/<run_id>/stac/catalog.json`
- `runs/<run_id>/stac/collection.json`
- `runs/<run_id>/stac/items/<run_id>-processed-features.json`
- `runs/<run_id>/rasters/*.tif` (COG dependencies available ise)

Optional:
- Disable auto STAC generation with `--skip-auto-stac`.
- Disable auto COG generation with `--skip-auto-cog`.
- Force COG stage to fail on missing deps/errors with `--strict-cog`.

## Hash strategy (run manifest)
Each run manifest should carry:
- `raw_dataset_hash`
- `processed_features_hash`
- `config_hash`
- `engine_version`

Current schema template lives in:
- `contracts/run_manifest.schema.json`
- sample payload: `examples/run_manifest_sample.json`

## CI gate
Contract validation is part of CI `lint` job.
If schema or example payloads are inconsistent, merge is blocked.

Golden regression is part of CI `golden` job:
- `bash scripts/test_golden.sh`
- `./scripts/test_golden.ps1` (Windows)
- artifacts uploaded from `artifacts/golden_runs/`
- tolerances: `golden/tolerances.json`

Strict fixture validation is part of CI `cog-validation` job:
- `bash scripts/test_fixture_pipeline.sh`
- `./scripts/test_fixture_pipeline.ps1` (Windows)
- Enforces:
  - STAC catalogs exist and validate
  - COG files exist and pass strict validation
  - manifest has non-empty `outputs.stac_items` and `outputs.rasters`
