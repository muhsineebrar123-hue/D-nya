# Data Contract

## Purpose
`processed_features` is the single trusted input for simulation initialization.
This contract keeps feature names, units, allowed ranges, and null semantics stable.

## Source files
- `contracts/processed_features.odcs.yaml`
- `contracts/processed_features.schema.json`

## Validation gates
- Contract bundle validation: `python scripts/validate_contracts.py`
- Optional shell gate (ODCS/STAC/COG + scenario instances): `bash scripts/validate_contracts.sh`

## Required provenance
Each feature should stay traceable as:
- source dataset
- transform rule
- contract version

## Change policy
If a feature name, unit, or semantic changes:
1. Update contract files.
2. Update examples and tests.
3. Record impact in `PROJECT_NOTES.md`.
