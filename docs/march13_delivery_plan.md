# March 13 Delivery Plan (2026-03-13)

## Goal
Ship a stable, demo-ready world-twin package by **Friday, March 13, 2026**.

## Must-Ship Items
1. Release gate green on local machine (`quick`) and one full pass (`full`).
2. Offline demo package reproducible with traceable artifacts.
3. Desktop Workbench flow stable for `Twin Volume3D Run` with processed-feature selection.
4. Core API + volume read endpoints regression-safe.

## Big Work Packages

### WP1 - Release Readiness Gate
- Scope:
  - single command quality gate (`scripts/release_gate.ps1`)
  - json + markdown go/no-go report
  - quick/full profiles for daily checks and final freeze checks
- Acceptance:
  - `.\scripts\release_gate.ps1 -Profile quick` passes
  - `.\scripts\release_gate.ps1 -Profile full` passes at least once before freeze

### WP2 - Demo Reliability
- Scope:
  - keep offline package as guaranteed fallback (`scripts/demo_offline.ps1`)
  - keep hybrid ingest attempt with graceful fallback (`scripts/demo_hybrid.ps1`)
  - verify report chain (`manifest -> run_report -> summary`)
- Acceptance:
  - demo package path contains expected files in `docs/demo_runbook.md`
  - live ingest failure still leaves valid offline package

### WP3 - Workbench Operator Speed
- Scope:
  - processed run selector (`feature_run_id`) + live metadata preview
  - one-click latest processed run
  - form persistence and path browse stability
- Acceptance:
  - operator can run from Workbench without manual path hunting
  - selected run is auditable from preview text and run logs

### WP4 - Regression Safety Net
- Scope:
  - keep API/Workbench critical tests green
  - keep contracts + fixture/golden gates available for full checks
- Acceptance:
  - quick profile tests pass daily
  - full profile checks pass before cut

## Added Scope (User Note Integration)
- Species intervention impact estimation:
  - estimate likely outcomes before introducing a species into a region
  - provide risk/benefit summary before intervention choice
- Species emergence pre-classification:
  - classify probable new-species emergence patterns early
  - support proactive ordering/prioritization before direct action
- Mass migration impact modeling:
  - estimate climate/disaster-driven migration waves
  - include displacement from submerged or high-risk regions
- Evolution/adaptation module option:
  - support integrated mode with main simulation
  - keep optional standalone analysis path if needed

## Expected Outcome Focus (From User Note)
- Build a data-driven 3D world-twin flow that produces operational decisions.
- On map/timeline playback, show combined impacts of climate/disaster dynamics on:
  - human movement pressure
  - species invasion risk
  - biodiversity change
  - long-horizon adaptation/evolution signals
- Keep outputs interpretable for both macro-level and micro-level analysis.

## Date-Oriented Execution (Absolute Dates)
- **2026-02-25 to 2026-03-01**:
  - stabilize release gate + quick profile daily green
  - close highest-frequency Workbench UX blockers
- **2026-03-02 to 2026-03-07**:
  - full profile green pass, fix fixture/golden regressions
  - freeze new feature intake unless critical
- **2026-03-08 to 2026-03-11**:
  - demo rehearsal runs (offline + hybrid)
  - generate and archive release gate reports + demo artifacts
- **2026-03-12**:
  - final full gate run and packaging check
- **2026-03-13**:
  - delivery day execution with fallback-ready offline package

## Daily Rule
- Every day before ending work:
  1. run quick release gate
  2. record result path
  3. add blockers/fixes into `PROJECT_NOTES.md`
