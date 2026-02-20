# Policy Scoring

## Objectives
Comparison scoring is multi-objective and weight-driven:
- habitat
- biodiversity
- human_pressure
- uncertainty
- cost

## Current output fields
- `baseline_score`
- `candidate_score`
- `score_delta`
- `weights_used`
- intervention cost deltas

## Next hardening targets
- Pareto front export (`pareto.json`)
- weight sensitivity report (`sensitivity.json`)
- policy report artifact (`policy_report.json`)

## Acceptance criteria
- Same input + same seed gives same score output.
- Any weight schema drift is blocked by contract validation.
