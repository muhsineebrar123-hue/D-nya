# Uncertainty

## Goal
Move from deterministic point output to uncertainty-aware decision support.

## Planned artifacts
- ensemble summary (`mean`, `variance`, quantiles)
- calibration report (`calibration.json`)
- data-gap report linked to uncertainty reduction per cost

## Current baseline
Simulation already returns `mean_uncertainty`.
Golden tests keep this metric regression-safe.

## Next implementation steps
1. Add ensemble runner (N configurable).
2. Export uncertainty layers into artifacts.
3. Add calibration stage and report.
