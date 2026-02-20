# Case Studies

## Purpose
Case studies make simulation behavior auditable and reproducible for external review.

## Minimal structure
For each case:
- input scenario spec
- intervention set
- expected outputs and metrics
- interpretation notes

## Suggested initial set
1. Baseline ecological stability case.
2. Species introduction intervention case.

## Storage
- scenarios: `golden/scenarios/*.json`
- expected metrics: `golden/expected/*_expected_metrics.json`
- run outputs: `artifacts/golden_runs/<scenario_id>/`
