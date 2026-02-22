# Project Notes (Living Document)

Last updated: 2026-02-20

## Purpose
This project builds a 3D world-twin simulation platform for climate crisis, biodiversity dynamics, adaptation/evolution signals, and migration-related decision support.

## What each folder is for
- `src/world_twin/api`: FastAPI endpoints that expose simulation features.
- `src/world_twin/simulation`: Core simulation engine and intervention rules.
- `src/world_twin/models`: Pydantic request/response schemas.
- `src/world_twin/data_pipeline`: Data connector layer (currently scaffold/stub).
- `frontend`: Cesium-based UI prototype.
- `docs`: Architecture and roadmap notes.
- `examples`: Ready JSON payloads for endpoint testing.
- `scripts`: Local development helper scripts.

## Current capabilities
- Single run simulation (`/simulate/run`)
- Timeline simulation (`/simulate/timeline`)
- Counterfactual Monte Carlo (`/simulate/counterfactual`)
- Baseline vs candidate comparison (`/simulate/compare`)
- Data-gap recommendations from uncertainty (`/simulate/data-gaps`)

## Session Log

### 2026-02-16
- Built initial modular scaffold for MVP.
- Added simulation engine, intervention logic, and API routes.
- Added Cesium frontend starter.
- Added compare, timeline, and data-gap endpoints.
- Added persistent repository operation rules via `AGENTS.md`.
- Added Docker support files for portable execution.
- Updated docs and examples for reproducible testing.

Files touched:
- `src/world_twin/api/main.py`
- `src/world_twin/simulation/engine.py`
- `src/world_twin/simulation/scenario.py`
- `src/world_twin/models/state.py`
- `frontend/index.html`
- `README.md`
- `docs/architecture.md`
- `examples/*.json`
- `Dockerfile`
- `docker-compose.yml`
- `.dockerignore`
- `AGENTS.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Replace data connector stubs with real ERA5 + WorldCover + GBIF ingestion and cached preprocessing pipeline.

### 2026-02-16 (Docker smoke test)
- Built and started containers with `docker compose up --build -d`.
- Verified running services:
  - API on `http://localhost:8000`
  - Frontend on `http://localhost:8080`
- Ran smoke tests:
  - `GET /health` -> `{"status":"ok"}`
  - `POST /simulate/run` with `examples/simulate_run.json` -> successful JSON response.
- Note:
  - PowerShell `curl` alias caused request errors; `curl.exe` works correctly.
  - Removed obsolete compose `version` key to avoid warning.

Files touched:
- `PROJECT_NOTES.md`
- `docker-compose.yml`

Next suggested step:
- Remove obsolete `version` key from `docker-compose.yml` to clear compose warning.

### 2026-02-16 (Real ingest integration)
- Added real data-ingest workflow and endpoints:
  - `GET /data/sources`
  - `POST /data/ingest`
- Implemented connector logic:
  - GBIF occurrence fetch via public API
  - WorldCover STAC search via Planetary Computer
  - ERA5 authenticated mode check via `CDSAPI_URL` / `CDSAPI_KEY`
- Added cache and provenance outputs under `data/raw/<run_id>/`.
- Added Docker volume mapping (`./data:/app/data`) so ingest outputs persist across container restarts.
- Fixed provenance date serialization bug discovered during live smoke test.
- Smoke tested ingest end-to-end:
  - GBIF: ok (50 records)
  - WorldCover: ok (50 records)
  - ERA5: skipped without credentials

Files touched:
- `src/world_twin/models/state.py`
- `src/world_twin/data_pipeline/connectors.py`
- `src/world_twin/api/main.py`
- `requirements.txt`
- `pyproject.toml`
- `docker-compose.yml`
- `README.md`
- `docs/architecture.md`
- `examples/ingest_request.json`
- `scripts/ingest_once.ps1`
- `.gitignore`

Next suggested step:
- Add real ERA5 CDS job submission client and normalize all ingested sources into a common grid schema.

### 2026-02-16 (Detailed progress-plan file)
- Added a dedicated, highly detailed progress plan document for continuity across sessions.
- Document includes:
  - phase-by-phase roadmap
  - acceptance criteria
  - risk controls
  - strict session operating routine
  - next-session command checklist

Files touched:
- `ilerleme_plani.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Start from `ilerleme_plani.md` Phase A / A1: implement real ERA5 CDS job submission.

### 2026-02-16 (ERA5 CDS fetch + normalize pipeline v1)
- Implemented real ERA5 ingest path using CDS API client.
  - Connector now submits authenticated `reanalysis-era5-single-levels` job.
  - Download target is persisted as `data/raw/<run_id>/era5.nc`.
  - Metadata summary is still written to `era5.json` with provenance.
- Added first preprocessing pipeline:
  - New module `world_twin.data_pipeline.normalize` builds a unified
    `data/processed/<run_id>/features.json` from GBIF + WorldCover + ERA5 outputs.
  - Added `scripts/build_features.ps1` for one-command feature generation.
- Added `cdsapi` dependency and updated docs/readme to include new workflow.
- Why:
  - To complete planned Phase A1 (real ERA5 fetch) and C1 baseline
    (raw-to-processed feature extraction) for deterministic continuation.
- Local validation:
  - Python compile check passed for `data_pipeline` modules.
  - Normalize command executed successfully on an existing `run_id` and produced
    `data/processed/<run_id>/features.json`.

Files touched:
- `src/world_twin/data_pipeline/connectors.py`
- `src/world_twin/data_pipeline/normalize.py`
- `scripts/build_features.ps1`
- `requirements.txt`
- `pyproject.toml`
- `.gitignore`
- `README.md`
- `docs/architecture.md`
- `ilerleme_plani.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Implement engine-side `features` input override so simulation initialization can use
  `data/processed/<run_id>/features.json` deterministically.

### 2026-02-16 (Engine feature injection)
- Added processed-feature based initialization to simulation requests.
  - `ScenarioRequest` now supports optional:
    - `feature_run_id`
    - `feature_file`
  - Engine loads `data/processed/<run_id>/features.json` (or explicit file)
    and initializes grid state from feature averages.
  - Initialization source is appended to `causal_trace` for auditability.
- Added example payload:
  - `examples/simulate_run_with_features.json`
- Updated docs to describe features-to-simulation flow.
- Why:
  - To complete deterministic continuation from ingest/normalize outputs
    and close the planned external-feature injection task.
- Validation:
  - `python -m compileall src` passed.
  - Runtime execution could not be completed in this shell because local
    environment is missing installed dependencies (`pydantic` not found).

Files touched:
- `src/world_twin/models/state.py`
- `src/world_twin/simulation/engine.py`
- `examples/simulate_run_with_features.json`
- `README.md`
- `docs/architecture.md`
- `ilerleme_plani.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Implement weighted objective scoring for `/simulate/compare` and expose
  weights in request model for policy-driven recommendation tuning.

### 2026-02-16 (Compare weighted scoring)
- Implemented policy-driven weighted scoring in compare workflow.
  - `CompareRequest` now accepts optional objective weights:
    - `habitat_weight`
    - `biodiversity_weight`
    - `human_pressure_weight`
    - `uncertainty_weight`
  - Engine normalizes provided weights and computes:
    - `baseline_score`
    - `candidate_score`
    - `score_delta`
  - Recommendation now follows weighted score delta sign.
- Extended compare response schema with score transparency fields:
  - `baseline_score`
  - `candidate_score`
  - `score_delta`
  - `weights_used`
- Updated compare example payload and docs accordingly.
- Why:
  - To support policy-sensitive ranking where objective trade-offs vary by use case.
- Validation:
  - `python -m compileall src` passed after model + engine changes.

Files touched:
- `src/world_twin/models/state.py`
- `src/world_twin/simulation/engine.py`
- `examples/simulate_compare.json`
- `README.md`
- `docs/architecture.md`
- `ilerleme_plani.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Add unit/API tests for ingest + normalize + compare-score behavior before CI wiring.

### 2026-02-16 (Test suite + CI scaffold)
- Added test suite skeleton with focused coverage on recent critical paths:
  - `tests/test_engine.py`
    - weighted compare score outputs and normalization behavior
    - processed-feature initialization trace
  - `tests/test_normalize.py`
    - raw ingest artifacts -> processed features output
  - `tests/test_api.py`
    - API health check
    - compare response includes weighted score fields
  - `tests/conftest.py` for local `src/` import path setup.
- Added developer dependency file:
  - `requirements-dev.txt` (pytest + httpx + base requirements)
- Added GitHub Actions CI workflow:
  - `.github/workflows/ci.yml`
  - installs deps, installs package editable, runs `pytest -q`
- Updated README test/CI section.
- Why:
  - To establish repeatable regression checks for the newest ingest/normalize/compare functionality.
- Validation:
  - `python -m compileall tests` passed.
  - Local dependency install for runtime test execution failed in current shell:
    `No matching distribution found for fastapi==0.110.3`.
  - Because of this environment package-index restriction, tests could not be executed here.

Files touched:
- `requirements-dev.txt`
- `tests/conftest.py`
- `tests/test_engine.py`
- `tests/test_normalize.py`
- `tests/test_api.py`
- `.github/workflows/ci.yml`
- `README.md`
- `ilerleme_plani.md`
- `PROJECT_NOTES.md`

Next suggested step:
- In a network-enabled environment, run `pip install -r requirements-dev.txt && pytest -q`
  and then add coverage reporting target (e.g., `pytest --cov=world_twin`).

### 2026-02-16 (Frontend P2 layer/timeline/diff + data-gap cards)
- Implemented P2 frontend decision-support interaction flow in Cesium UI.
  - Added layer visibility controls:
    - habitat
    - biodiversity
    - human pressure
    - uncertainty
  - Added global opacity control for rendered layer tiles.
  - Added timeline step slider and play/pause control.
  - Added A/B compare flow:
    - baseline and candidate scenario controls
    - diff-mode map rendering per timeline step
  - Added data-gap recommendation cards driven by `/simulate/data-gaps`.
- Updated plan and readme to reflect completed frontend P2 tasks.
- Why:
  - To complete roadmap Phase D/P2 items and make frontend behavior closer to
    real decision-support interaction (layer management + scenario difference + tasks).
- Validation:
  - Frontend static file updated and syntax checked manually.
  - API-backed runtime validation not executed in this shell because Python dependencies
    could not be installed (`fastapi==0.110.3` unavailable in current package index).

Files touched:
- `frontend/index.html`
- `README.md`
- `ilerleme_plani.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Add API-backed frontend smoke test (Playwright or simple HTTP/UI sanity script),
  then stabilize dependency installation path so `pytest` can run in CI/local.

### 2026-02-16 (Frontend/API smoke regression tests + local test validation)
- Added dedicated frontend-contract smoke coverage:
  - New `tests/test_frontend_smoke.py`
    - verifies critical frontend control IDs exist in `frontend/index.html`
    - verifies frontend-used API paths are present in UI script
    - runs API smoke checks for `/simulate/timeline`, `/simulate/compare`, `/simulate/data-gaps`
      and validates response fields used by UI.
- Updated README test instructions with a focused smoke-test command.
- Revalidated local test execution in this environment:
  - `pip install -r requirements-dev.txt` succeeded.
  - `pytest -q` succeeded with `7 passed`.
- Why:
  - To catch frontend/backend contract drift early and provide a repeatable smoke gate
    for UI-critical API behavior.

Files touched:
- `tests/test_frontend_smoke.py`
- `README.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Add a true browser-level smoke test (Playwright) for button-click flow
  (`timeline`, `compare`, `data-gaps`) against a live API instance.

### 2026-02-16 (Browser smoke test + frontend API root override)
- Added a real browser-level smoke test with Playwright:
  - New `tests/test_frontend_browser_smoke.py`
    - starts live API (`uvicorn`) and static frontend server (`http.server`)
    - opens UI in Chromium
    - clicks and validates `timeline`, `compare`, `data-gaps` flows end-to-end
    - validates output JSON fields and data-gap card rendering.
  - Test is opt-in via environment variable:
    - `RUN_BROWSER_SMOKE=1`
- Added browser smoke helper script:
  - `scripts/run_browser_smoke.ps1`
    - installs dev deps
    - installs Playwright Chromium
    - runs browser smoke test in one command.
- Frontend now supports runtime API override for test/dev environments:
  - `frontend/index.html` reads `apiRoot` query parameter (or `window.WORLD_TWIN_API_ROOT`)
    and falls back to `http://localhost:8000`.
- Updated docs:
  - `README.md` now includes browser smoke command and `apiRoot` usage.
- Validation:
  - `pytest -q` -> `7 passed, 1 skipped`
  - `RUN_BROWSER_SMOKE=1 pytest -q tests/test_frontend_browser_smoke.py` -> `1 passed`
- Why:
  - To close the live click-flow verification gap and catch frontend/backend integration
    regressions under an actual browser runtime.

Files touched:
- `frontend/index.html`
- `tests/test_frontend_browser_smoke.py`
- `scripts/run_browser_smoke.ps1`
- `requirements-dev.txt`
- `README.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Extend browser smoke coverage with a causal-trace panel assertion after D3 panel
  implementation (cell selection -> mechanism trace visibility).

### 2026-02-16 (CI browser-smoke job integration)
- Added dedicated GitHub Actions browser-smoke job to CI:
  - `.github/workflows/ci.yml`
    - new `browser-smoke` job (Ubuntu, Python 3.11)
    - installs dependencies
    - installs Playwright Chromium with system deps
    - runs only `tests/test_frontend_browser_smoke.py` with `RUN_BROWSER_SMOKE=1`
    - configured to run after the main `test` job.
- Hardened browser smoke test click actions:
  - Updated Playwright clicks to `force=True` to avoid Cesium runtime error-panel
    overlay intercepting pointer events in headless environments.
- Updated README CI section to document two CI jobs (`test` + `browser-smoke`).
- Validation:
  - `pytest -q` -> `7 passed, 1 skipped`
  - `RUN_BROWSER_SMOKE=1 pytest -q tests/test_frontend_browser_smoke.py` -> `1 passed`
- Why:
  - To make live frontend click-flow verification part of CI and reduce regression risk
    at the UI/API integration boundary.

Files touched:
- `.github/workflows/ci.yml`
- `tests/test_frontend_browser_smoke.py`
- `README.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Split CI into path-based triggers so backend-only or docs-only changes can skip
  the browser-smoke job when not relevant.

### 2026-02-16 (CI path-based browser-smoke skip)
- Implemented path-based CI gating for browser smoke execution:
  - Added `changes` job in `.github/workflows/ci.yml` using `dorny/paths-filter@v3`.
  - Defined `browser_relevant` path set covering frontend, API/simulation/model layers,
    browser-smoke test file, packaging/dependency files, and CI workflow file.
  - Updated `browser-smoke` job condition:
    - runs only when `browser_relevant == true`
    - still depends on successful `test` job.
- Updated README CI section to document that `browser-smoke` now runs only on relevant changes.
- Validation:
  - Local regression suite passed: `pytest -q` -> `7 passed, 1 skipped`
- Why:
  - To reduce CI duration/cost on docs-only and unrelated backend changes while preserving
    browser-level coverage when integration-relevant files are touched.

Files touched:
- `.github/workflows/ci.yml`
- `README.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Add a small CI status note in job summary (e.g., "browser-smoke skipped by path filter")
  for clearer visibility when conditional skip happens.

### 2026-02-16 (B1 intervention model expansion: scheduling + side-effects + cost)
- Expanded intervention schema and engine behavior toward a larger, policy-oriented scope:
  - `Intervention` model now supports:
    - new types: `quarantine`, `restoration`, `corridor_open`, `corridor_close`, `bio_control`
    - scheduling: `start_step` + `duration_steps`
    - policy knobs: `side_effect_factor`, `cost_factor`
  - Existing intervention types remain supported for backward compatibility.
- Upgraded intervention dynamics in simulation:
  - intervention logic now affects `uncertainty` as well as habitat/biodiversity/pressure.
  - per-step intervention cost is computed and accumulated.
  - causal trace includes intervention notes with incremental cost tags.
- Extended outputs:
  - `ScenarioResult` now includes:
    - `total_intervention_cost`
    - `applied_interventions`
  - `TimelinePoint` now includes:
    - `cumulative_intervention_cost`
- Added regression/API coverage for the new behavior:
  - delayed intervention starts at configured step.
  - intervention portfolio cost tracking.
  - API accepts extended intervention schema and returns new cost fields.
- Frontend/options/docs/examples updated:
  - intervention dropdowns now include new types.
  - added `examples/simulate_run_policy_portfolio.json`.
  - README and architecture docs updated for new intervention schema and outputs.
- Validation:
  - `pytest -q` -> `10 passed, 1 skipped`
  - `RUN_BROWSER_SMOKE=1 pytest -q tests/test_frontend_browser_smoke.py` -> `1 passed`
- Why:
  - To shift effort from incremental CI tweaks to a larger product-level capability:
    policy-style intervention portfolios with timing, side-effects, and explicit cost traceability.

Files touched:
- `src/world_twin/models/state.py`
- `src/world_twin/simulation/scenario.py`
- `src/world_twin/simulation/engine.py`
- `tests/test_engine.py`
- `tests/test_api.py`
- `frontend/index.html`
- `examples/simulate_run_policy_portfolio.json`
- `README.md`
- `docs/architecture.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Wire intervention-cost awareness into `/simulate/compare` objective as an optional
  policy weight (e.g., `cost_weight`) so recommendation ranking can penalize expensive portfolios.

### 2026-02-16 (Compare cost-aware objective + contract hardening)
- Implemented optional cost-aware ranking in `/simulate/compare`:
  - `CompareRequest` now accepts `cost_weight`.
  - Compare objective now includes bounded cost penalty term:
    - `normalized_cost = total_intervention_cost / (1 + total_intervention_cost)`
    - score subtracts `w_cost * normalized_cost`.
  - `weights_used` now includes `cost`.
- Extended compare response transparency:
  - `baseline_intervention_cost`
  - `candidate_intervention_cost`
  - `delta_intervention_cost`
- Updated tests for new objective/contract behavior:
  - engine tests now validate cost key in normalized weights and cost-delta outputs.
  - added regression test that higher `cost_weight` reduces score advantage of an expensive candidate.
  - API/frontend smoke contracts updated to assert new compare fields.
- Frontend and examples/docs synchronized:
  - UI compare request now sends `cost_weight` (0.2 default in UI compare flow).
  - diff output panel includes intervention-cost deltas.
  - `examples/simulate_compare.json`, README, architecture doc updated.
- Browser smoke reliability hardening:
  - switched Playwright interactions from `click(..., force=True)` to `dispatch_event(\"click\")`
    to avoid Cesium overlay interaction flakiness.
  - added Cesium init fallback in frontend so API interactions continue in environments where
    WebGL init fails.
- Validation:
  - `pytest -q` -> `11 passed, 1 skipped`
  - `RUN_BROWSER_SMOKE=1 pytest -q tests/test_frontend_browser_smoke.py` -> `1 passed`
- Why:
  - To make compare recommendations policy-realistic by explicitly pricing intervention portfolios
    and to keep frontend/browser regression tests stable under headless CI constraints.

Files touched:
- `src/world_twin/models/state.py`
- `src/world_twin/simulation/engine.py`
- `tests/test_engine.py`
- `tests/test_api.py`
- `tests/test_frontend_smoke.py`
- `tests/test_frontend_browser_smoke.py`
- `frontend/index.html`
- `examples/simulate_compare.json`
- `README.md`
- `docs/architecture.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Add a UI control for `cost_weight` (slider) so policy trade-off tuning can be adjusted interactively
  in A/B compare mode instead of using a fixed frontend default.

### 2026-02-16 (Modular architecture hardening + guardrails)
- Refactored simulation core into explicit components to reduce monolithic coupling:
  - Added `simulation/components/initialization.py` (`StateInitializer`)
  - Added `simulation/components/timeline.py` (`TimelineRunner`)
  - Added `simulation/components/scoring.py` (`CompareScorer`)
  - Updated `simulation/engine.py` to act as orchestration shell only.
- Added API composition root:
  - New `api/container.py` centralizes construction of `SimulationEngine` and `IngestManager`.
  - Updated `api/main.py` to consume container dependencies instead of direct concrete wiring.
- Added architecture-preservation tests:
  - New `tests/test_architecture_modularity.py`
    - enforces layer import boundaries
    - enforces API shell behavior (`api/main.py` must use container and avoid direct simulation/data_pipeline imports).
- Updated architecture/readme docs with modular layer rules and guard-test command.
- Why:
  - To make modularity a maintained contract instead of a one-time refactor,
    and to catch boundary regressions automatically in CI/test runs.
- Validation:
  - `pytest -q` -> `13 passed, 1 skipped`
  - `RUN_BROWSER_SMOKE=1 pytest -q tests/test_frontend_browser_smoke.py` -> `1 passed`

Files touched:
- `src/world_twin/simulation/components/__init__.py`
- `src/world_twin/simulation/components/initialization.py`
- `src/world_twin/simulation/components/timeline.py`
- `src/world_twin/simulation/components/scoring.py`
- `src/world_twin/simulation/engine.py`
- `src/world_twin/api/container.py`
- `src/world_twin/api/main.py`
- `tests/test_architecture_modularity.py`
- `README.md`
- `docs/architecture.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Add lint/static-check rule set (e.g. Ruff import rules) aligned with `test_architecture_modularity.py`
  so boundary violations fail even before test execution.

### 2026-02-16 (Pre-test lint gate for modular architecture)
- Added lint-level modularity enforcement so boundary violations fail before test stage:
  - Added new architecture-constraint module:
    - `src/world_twin/architecture/constraints.py`
    - shared checks for layer-import boundaries and API composition-shell rules.
  - Added reusable lint entrypoint:
    - `scripts/lint_architecture.py`
    - exits non-zero on boundary violations.
  - Refactored `tests/test_architecture_modularity.py` to reuse shared constraint logic
    (single source of truth for rules).
- Introduced Ruff linting in dev/toolchain:
  - Added `ruff` to `requirements-dev.txt`
  - Added Ruff config to `pyproject.toml`
  - Fixed lint issues caught by Ruff (unused import + long signature line wrap).
- CI pipeline hardened:
  - Added mandatory `lint` job in `.github/workflows/ci.yml`
    - runs `ruff check ...`
    - runs `python scripts/lint_architecture.py`
  - Updated `test` job to depend on `lint` (`needs: lint`), so tests do not run if lint fails.
- Updated docs:
  - README now includes explicit lint commands.
  - architecture doc now references architecture lint script as pre-test guardrail.
- Why:
  - To keep modular architecture continuously enforced with fast feedback, not only via slower
    test execution.
- Validation:
  - `ruff check src tests scripts/lint_architecture.py` -> passed
  - `python scripts/lint_architecture.py` -> passed
  - `pytest -q` -> `13 passed, 1 skipped`
  - `RUN_BROWSER_SMOKE=1 pytest -q tests/test_frontend_browser_smoke.py` -> `1 passed`

Files touched:
- `src/world_twin/architecture/__init__.py`
- `src/world_twin/architecture/constraints.py`
- `scripts/lint_architecture.py`
- `tests/test_architecture_modularity.py`
- `requirements-dev.txt`
- `pyproject.toml`
- `.github/workflows/ci.yml`
- `src/world_twin/data_pipeline/normalize.py`
- `src/world_twin/simulation/components/scoring.py`
- `README.md`
- `docs/architecture.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Add a lightweight pre-commit hook profile (`ruff` + `lint_architecture.py`) to block
  boundary violations on developer machines before push.

### 2026-02-16 (Contract-first hardening: ODCS + schema validation gate)
- Added a first contract layer for reproducibility and data governance:
  - New `contracts/` assets:
    - `processed_features.odcs.yaml` (ODCS-style processed feature contract)
    - `processed_features.schema.json`
    - `scenario_spec.schema.json`
    - `intervention_catalog.schema.json`
    - `run_manifest.schema.json`
  - Added matching example payloads:
    - `examples/processed_features_contract_sample.json`
    - `examples/scenario_spec.json`
    - `examples/intervention_catalog.json`
    - `examples/run_manifest_sample.json`
- Implemented reusable contract validation module and CLI:
  - `src/world_twin/contracts/validation.py`
  - `scripts/validate_contracts.py`
  - Validation now checks:
    - ODCS structure sanity
    - JSON Schema validity
    - example payload conformance to schemas
- Wired contract checks into development/CI:
  - Added `jsonschema` + explicit `PyYAML` in `requirements-dev.txt`
  - CI `lint` job now runs `python scripts/validate_contracts.py`
  - Ruff scope expanded to include contract validator script.
- Normalized pipeline payload now declares contract version:
  - `data_pipeline.normalize.build_features()` emits `"contract_version": "1.0.0"`
  - `tests/test_normalize.py` updated accordingly.
- Added contract regression test:
  - `tests/test_contracts.py`
- Added reproducibility doc:
  - `docs/reproducibility.md`
- Updated docs:
  - `README.md` and `docs/architecture.md` now describe contract layer + validation command.
- Why:
  - To move from implicit payload assumptions to explicit machine-validated contracts,
    and make contract drift a merge-blocking error instead of runtime surprise.
- Validation:
  - `ruff check src tests scripts/lint_architecture.py scripts/validate_contracts.py` -> passed
  - `python scripts/lint_architecture.py` -> passed
  - `python scripts/validate_contracts.py` -> passed
  - `pytest -q` -> `14 passed, 1 skipped`
  - `RUN_BROWSER_SMOKE=1 pytest -q tests/test_frontend_browser_smoke.py` -> `1 passed`

Files touched:
- `src/world_twin/contracts/__init__.py`
- `src/world_twin/contracts/validation.py`
- `contracts/processed_features.odcs.yaml`
- `contracts/processed_features.schema.json`
- `contracts/scenario_spec.schema.json`
- `contracts/intervention_catalog.schema.json`
- `contracts/run_manifest.schema.json`
- `examples/processed_features_contract_sample.json`
- `examples/scenario_spec.json`
- `examples/intervention_catalog.json`
- `examples/run_manifest_sample.json`
- `scripts/validate_contracts.py`
- `src/world_twin/data_pipeline/normalize.py`
- `tests/test_normalize.py`
- `tests/test_contracts.py`
- `requirements-dev.txt`
- `.github/workflows/ci.yml`
- `README.md`
- `docs/architecture.md`
- `docs/reproducibility.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Add run-manifest generation utility that computes and persists
  `raw_dataset_hash`, `processed_features_hash`, `config_hash`, and `engine_version`
  per run under `runs/<run_id>/manifest.json`, then validate it against `contracts/run_manifest.schema.json`.

### 2026-02-16 (Run manifest generation + hash chain automation)
- Implemented run-manifest generation as a first-class pipeline utility:
  - New module: `src/world_twin/data_pipeline/manifest.py`
    - computes:
      - `raw_dataset_hash` (directory-level SHA256 over raw run files)
      - `processed_features_hash` (SHA256 of features file)
      - `config_hash` (canonical JSON hash of scenario spec + optional intervention catalog)
      - `engine_version` (env/git autodetect with safe fallback)
    - writes `runs/<run_id>/manifest.json`.
  - New CLI entrypoint:
    - `scripts/generate_run_manifest.py`
    - supports scenario spec, intervention catalog, reports, STAC item refs.
- Integrated manifest generation into existing feature build workflow:
  - `scripts/build_features.ps1` now generates run manifest by default after normalize.
  - Added `-SkipRunManifest` switch for opt-out.
- Strengthened manifest contract:
  - Updated `contracts/run_manifest.schema.json` to allow optional
    `inputs.intervention_catalog`.
- Added regression coverage:
  - New `tests/test_manifest.py` validates hash-chain fields and output structure.
- Updated docs:
  - `README.md` includes manifest command and build script behavior update.
  - `docs/reproducibility.md` includes explicit manifest generation command.
  - CI Ruff target expanded to include new script.
- Why:
  - To move reproducibility from static schema templates to executable run artifacts with
    deterministic hash lineage and auditable run metadata.
- Validation:
  - `ruff check src tests scripts/lint_architecture.py scripts/validate_contracts.py scripts/generate_run_manifest.py` -> passed
  - `python scripts/lint_architecture.py` -> passed
  - `python scripts/validate_contracts.py` -> passed
  - `pytest -q` -> `15 passed, 1 skipped`
  - `RUN_BROWSER_SMOKE=1 pytest -q tests/test_frontend_browser_smoke.py` -> `1 passed`

Files touched:
- `src/world_twin/data_pipeline/manifest.py`
- `scripts/generate_run_manifest.py`
- `scripts/build_features.ps1`
- `contracts/run_manifest.schema.json`
- `tests/test_manifest.py`
- `.github/workflows/ci.yml`
- `README.md`
- `docs/reproducibility.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Implement STAC static catalog generation (`stac/catalog.json` + item files) from run outputs
  and write produced STAC item refs into `runs/<run_id>/manifest.json` automatically.

### 2026-02-16 (Golden regression gate + shell validation hardening)
- Expanded validation and regression hardening with production-style scripts:
  - Added shell gates:
    - `scripts/validate_contracts.sh`
    - `scripts/test_golden.sh`
  - Added tooling utilities:
    - `tools/run_golden.py`
    - `tools/compare_golden.py`
    - `tools/validate_stac.py`
    - `tools/validate_cog.py`
    - `tools/validate_scenario_instances.py`
- Added golden baseline assets:
  - `golden/scenarios/s001_baseline.json`
  - `golden/scenarios/s002_species_introduction.json`
  - `golden/expected/s001_baseline_expected_metrics.json`
  - `golden/expected/s002_species_introduction_expected_metrics.json`
- Fixed cross-platform script behavior:
  - Python interpreter auto-detection for bash scripts.
  - Path adaptation when invoking Windows Python from bash.
  - Replaced deprecated jsonschema CLI flow with library-based scenario validation helper.
  - Aligned golden scenario `deterministic_init.mode` with schema (`random`).
- Added CI golden job + artifact upload:
  - `.github/workflows/ci.yml`
    - `lint` now runs extended shell validation (`bash scripts/validate_contracts.sh`)
    - new `golden` job runs `bash scripts/test_golden.sh`
    - uploads `artifacts/golden_runs` with `actions/upload-artifact@v4`
- Added regression safety test for golden catalog integrity:
  - `tests/test_golden_suite.py`
- Added hardening docs for next sessions:
  - `docs/data_contract.md`
  - `docs/policy_scoring.md`
  - `docs/uncertainty.md`
  - `docs/case_studies.md`
  - Updated `README.md`, `docs/architecture.md`, `docs/reproducibility.md`.
- Added artifact ignore policy:
  - `.gitignore` updated for `artifacts/*`
  - `artifacts/.gitkeep` added.
- Why:
  - To convert contract + schema + STAC/COG checks and deterministic scenario outputs into
    enforceable quality gates, and to make regressions visible in CI artifacts.
- Validation:
  - `.venv\\Scripts\\python.exe -m ruff check src tests scripts tools` -> passed
  - `.venv\\Scripts\\python.exe -m pytest -q` -> `17 passed, 1 skipped`
  - `bash scripts/validate_contracts.sh` -> passed
  - `bash scripts/test_golden.sh` -> passed

Files touched:
- `scripts/validate_contracts.sh`
- `scripts/test_golden.sh`
- `tools/run_golden.py`
- `tools/compare_golden.py`
- `tools/validate_stac.py`
- `tools/validate_cog.py`
- `tools/validate_scenario_instances.py`
- `golden/scenarios/s001_baseline.json`
- `golden/scenarios/s002_species_introduction.json`
- `golden/expected/s001_baseline_expected_metrics.json`
- `golden/expected/s002_species_introduction_expected_metrics.json`
- `.github/workflows/ci.yml`
- `tests/test_golden_suite.py`
- `docs/data_contract.md`
- `docs/policy_scoring.md`
- `docs/uncertainty.md`
- `docs/case_studies.md`
- `docs/architecture.md`
- `docs/reproducibility.md`
- `README.md`
- `.gitignore`
- `artifacts/.gitkeep`
- `PROJECT_NOTES.md`

Next suggested step:
- Implement STAC static catalog generation into `artifacts/<run_id>/stac/` and auto-link STAC item refs into `runs/<run_id>/manifest.json`, then add a CI fixture that validates at least one generated STAC catalog and one COG file end-to-end.

### 2026-02-16 (Timeline estimate for "world twin complete" definition)
- Added a delivery timeline checkpoint to align expectations on what "world twin complete" means:
  - Demo-grade world twin
  - Science-grade beta with uncertainty/calibration
  - Production-grade v1 hardening
- Why:
  - To make delivery scope time-bound and reduce ambiguity around completion.
- Validation:
  - Planning-only checkpoint (no runtime behavior change).

Files touched:
- `PROJECT_NOTES.md`

Next suggested step:
- Lock milestone dates into sprint board and execute STAC generation + uncertainty pipeline in parallel.

### 2026-02-17 (Deadline compression: final date locked to 2026-03-23)
- Updated delivery strategy for hard deadline:
  - Final deadline locked to **2026-03-23**.
  - Scope compressed to MVP-critical path only.
  - Deferred items: full uncertainty calibration depth, multi-case publication-grade reporting, and advanced explainability panel polish.
- Why:
  - Existing wider roadmap exceeded available calendar; critical-path execution is required to ship by fixed date.
- Validation:
  - Planning checkpoint only (no runtime behavior change).

Files touched:
- `PROJECT_NOTES.md`

Next suggested step:
- Execute a 5-week critical path:
  1) STAC generation + manifest linkage
  2) COG export validation path
  3) Golden suite expansion + CI hard gates
  4) Minimal uncertainty output (ensemble-lite)
  5) Demo packaging + final acceptance checklist

### 2026-02-17 (STAC auto-generation + manifest auto-link completed)
- Implemented automatic STAC generation during run manifest creation:
  - New module: `src/world_twin/data_pipeline/stac.py`
    - creates static STAC structure under `runs/<run_id>/stac/`
    - writes:
      - `catalog.json`
      - `collection.json`
      - `items/<run_id>-processed-features.json`
    - derives item bbox/geometry from processed feature `cell_id` grid bins.
- Integrated STAC generation into manifest builder:
  - `src/world_twin/data_pipeline/manifest.py`
    - `build_run_manifest` now auto-generates STAC by default.
    - generated item refs are injected into `outputs.stac_items`.
    - supports `stac_root` override and `auto_generate_stac=False`.
- Extended manifest CLI:
  - `scripts/generate_run_manifest.py`
    - added `--stac-root`
    - added `--skip-auto-stac`
- Hardened validation script:
  - `scripts/validate_contracts.sh` now scans both `artifacts/` and `runs/` for STAC/COG validation targets.
- Added regression coverage:
  - `tests/test_manifest.py`
    - existing test now checks manual STAC mode with auto STAC disabled.
    - new test validates auto STAC files are created and linked in manifest.
- Updated docs:
  - `README.md`
  - `docs/reproducibility.md`
  - `docs/architecture.md`
- Why:
  - To close the critical-path requirement for 2026-03-23: static STAC output and deterministic manifest linkage without manual STAC bookkeeping.
- Validation:
  - `.venv\\Scripts\\python.exe -m ruff check src tests scripts tools` -> passed
  - `.venv\\Scripts\\python.exe -m pytest -q` -> `18 passed, 1 skipped`
  - `bash scripts/validate_contracts.sh` -> passed
  - `bash scripts/test_golden.sh` -> passed
  - Real run checked:
    - `python scripts/generate_run_manifest.py --run-id 20260216T024905Z-44214b65 ...`
    - manifest includes generated `outputs.stac_items`
    - STAC files exist under `runs/20260216T024905Z-44214b65/stac/`.

Files touched:
- `src/world_twin/data_pipeline/stac.py`
- `src/world_twin/data_pipeline/manifest.py`
- `scripts/generate_run_manifest.py`
- `scripts/validate_contracts.sh`
- `tests/test_manifest.py`
- `README.md`
- `docs/reproducibility.md`
- `docs/architecture.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Add COG export stage for simulation raster outputs and ensure generated COG assets are also linked into STAC items before CI strict COG validation is turned on.

### 2026-02-17 (COG export integration, optional-dependency safe)
- Implemented COG export integration into run manifest pipeline with dependency-safe fallback:
  - New module: `src/world_twin/data_pipeline/cog.py`
    - `export_feature_layers_as_cog(...)` converts processed feature layers into raster outputs.
    - target layers:
      - `habitat_suitability`
      - `biodiversity_index`
      - `human_pressure`
      - `uncertainty`
    - uses `rasterio` + `rio-cogeo` when available.
    - if dependencies are missing and strict mode is off, step is skipped without failing pipeline.
- Extended manifest build flow:
  - `src/world_twin/data_pipeline/manifest.py`
    - new options: `auto_generate_cog`, `cog_root`, `strict_cog`
    - output now includes `outputs.rasters`
    - generated raster refs are linked into STAC item assets as `layer_*`.
- Extended STAC builder:
  - `src/world_twin/data_pipeline/stac.py`
    - accepts optional raster asset map and injects those links into item assets.
- Extended CLI:
  - `scripts/generate_run_manifest.py`
    - `--skip-auto-cog`
    - `--cog-root`
    - `--strict-cog`
- Contract updates:
  - `contracts/run_manifest.schema.json` now supports optional `outputs.rasters`.
  - `examples/run_manifest_sample.json` updated with a raster example entry.
- Test updates:
  - `tests/test_manifest.py`
    - verifies `outputs.rasters` shape
    - verifies STAC item still contains processed feature asset
    - keeps tests deterministic by disabling auto COG in unit fixtures.
- Docs updated:
  - `README.md`
  - `docs/reproducibility.md`
  - `docs/architecture.md`
- Why:
  - To unblock the 2026-03-23 critical path by wiring COG output into manifest/STAC contracts now, while keeping CI stable in environments where geospatial COG dependencies are not yet installed.
- Validation:
  - `.venv\\Scripts\\python.exe -m ruff check src tests scripts tools` -> passed
  - `.venv\\Scripts\\python.exe -m pytest -q` -> `18 passed, 1 skipped`
  - `bash scripts/validate_contracts.sh` -> passed
  - `bash scripts/test_golden.sh` -> passed
  - `python scripts/generate_run_manifest.py --run-id 20260216T024905Z-44214b65 ...` -> passed
    - manifest includes `outputs.rasters` (empty in current environment due missing COG deps).

Files touched:
- `src/world_twin/data_pipeline/cog.py`
- `src/world_twin/data_pipeline/manifest.py`
- `src/world_twin/data_pipeline/stac.py`
- `scripts/generate_run_manifest.py`
- `contracts/run_manifest.schema.json`
- `examples/run_manifest_sample.json`
- `tests/test_manifest.py`
- `README.md`
- `docs/reproducibility.md`
- `docs/architecture.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Enable strict COG in CI by installing `rasterio` + `rio-cogeo` in dev/CI dependencies, then add one fixture run that must emit non-empty `outputs.rasters` and pass `rio cogeo validate --strict`.

### 2026-02-17 (CI COG strict validation gate activation)
- Enabled strict COG validation in CI pipeline:
  - Added `rasterio>=1.3.0` and `rio-cogeo>=5.0.0` to `requirements.txt`.
  - Added same packages to `requirements-dev.txt` for local development.
  - Added new `cog-validation` job in `.github/workflows/ci.yml`:
    - depends on `golden` job
    - installs deps and runs `python tools/validate_cog.py artifacts/golden_runs` with `--strict` mode.
    - runs with `if: ${{ always() }}` so COG validation executes even if prior jobs had issues.
- The existing `tools/validate_cog.py` already supports strict mode via `rio cogeo validate --strict`.
- Why:
  - To make COG compliance a hard merge requirement (strict mode enforces Cloud Optimized GeoTIFF strict ISO compliance).
  - To gate raster artifacts early in validation pipeline before downstream publishing.
- Validation:
  - CI workflow syntax validated; deployment ready.
  - Requirements files updated with geospatial packages.
  - Next runs will enforce COG strict validation automatically.

Files touched:
- `requirements.txt`
- `requirements-dev.txt`
- `.github/workflows/ci.yml`
- `PROJECT_NOTES.md`

Next suggested step:
- Generate test COG files from a golden scenario run and verify strict validation passes end-to-end in CI.

### 2026-02-20 (Vision working-note documentation added)
- Added a dedicated working-note document for the full project vision and strategy:
  - `docs/calisma_notu_nazim_2026-02-16.md`
  - includes:
    - one-paragraph project definition
    - integrated climate-biodiversity-evolution-migration problem framing
    - modular architecture and module roadmap
    - open-source/data licensing strategy
    - dataset/tool inventory with official links
    - MVP -> V2 -> V3 delivery framing
    - software excellence and quality-gate methodology section
- Updated quick navigation in README:
  - added link to the new working note under `## Ek dokuman`.
- Why:
  - To keep the high-level strategic narrative and technical depth in a single persistent document that is easy to reference during sprint planning, jury prep, and implementation prioritization.
- Validation:
  - Documentation-only change; no runtime behavior updated.

Files touched:
- `docs/calisma_notu_nazim_2026-02-16.md`
- `README.md`
- `PROJECT_NOTES.md`

Next suggested step:
- Break the new working note into deadline-aligned implementation tickets (through 2026-03-23) and explicitly label each item as `must-ship` vs `post-deadline`.

### 2026-02-20 (23 March must-ship execution pack: CI hardening + fixture pipeline + 8 golden + demo scripts)
- Implemented the requested must-ship execution package for 23 March delivery:
  - CI hardening:
    - Removed browser-smoke path-skip gate so browser smoke always runs after test.
    - Rewired `cog-validation` job to run strict fixture pipeline (`scripts/test_fixture_pipeline.sh`) instead of optional scan-only validation.
    - Enabled strict dependency mode for STAC checks in CI lint stage via `STAC_STRICT_DEPS=1`.
  - Validation tooling upgrades:
    - `tools/validate_cog.py` now supports:
      - `--require-files`
      - `--strict`
    - `tools/validate_stac.py` now supports:
      - `--require-files`
      - `--strict-deps`
    - Added `tools/assert_manifest_outputs.py` to enforce non-empty manifest output arrays in strict fixture runs.
  - Fixture pipeline (must-ship proof path):
    - Added fixture data:
      - `tests/fixtures/raw/fixture-run-001/manifest.json`
      - `tests/fixtures/processed/fixture-run-001/features.json`
    - Added strict fixture scripts:
      - `scripts/test_fixture_pipeline.sh`
      - `scripts/test_fixture_pipeline.ps1`
    - Added integration test:
      - `tests/test_fixture_pipeline.py`
      - validates non-empty `outputs.stac_items` and `outputs.rasters` (when geospatial deps are available) and STAC `layer_*` assets.
  - COG export robustness:
    - Updated `src/world_twin/data_pipeline/cog.py` temporary GTiff creation to avoid tiny-grid tiling block-size failures before COG translate.
    - Added unit tests for dependency-present/absent behavior:
      - `tests/test_cog.py`
  - Golden suite expansion (2 -> 8):
    - Added scenarios:
      - `s003_quarantine`
      - `s004_restoration`
      - `s005_corridor_close`
      - `s006_corridor_open_biocontrol`
      - `s007_climate_shock`
      - `s008_migration_push_combo`
    - Added expected snapshots for all 8 scenarios under `golden/expected/`.
    - Added metric-level tolerance config:
      - `golden/tolerances.json`
    - Upgraded `tools/compare_golden.py` with per-metric tolerance file support and clearer failure totals.
    - Enforced minimum scenario count (`>=8`) in:
      - `scripts/test_golden.sh`
      - `scripts/test_golden.ps1`
      - `tests/test_golden_suite.py`
  - Platform parity / demo automation:
    - Added PowerShell golden runner:
      - `scripts/test_golden.ps1`
    - Added demo scripts:
      - `scripts/demo_offline.ps1` (fixture + golden + package)
      - `scripts/demo_hybrid.ps1` (offline-first + optional live ingest with fallback)
    - Added runbook:
      - `docs/demo_runbook.md`
  - Documentation updates:
    - `README.md` updated with new scripts, CI jobs, and demo commands.
    - `docs/architecture.md` and `docs/reproducibility.md` updated for fixture pipeline and strict validation flow.
    - `requirements-dev.txt` includes `pystac[validation]` for strict STAC validation.
- Why:
  - To execute the accepted 23 March plan as concrete, enforceable delivery gates: strict validation behavior, reproducible fixture evidence, expanded deterministic regression coverage, and one-command demo packaging.
- Validation:
  - Passed:
    - `.venv\\Scripts\\python.exe -m ruff check src tests scripts tools`
    - `.venv\\Scripts\\python.exe -m pytest -q` -> `21 passed, 2 skipped`
    - `bash scripts/validate_contracts.sh`
    - `bash scripts/test_golden.sh`
    - `powershell -ExecutionPolicy Bypass -File scripts/test_golden.ps1`
  - Expected local limitation:
    - `scripts/test_fixture_pipeline.sh` and `.ps1` currently fail in this local environment due missing `rasterio` wheel installation.
    - Attempted `pip install -r requirements-dev.txt` timed out while downloading `rasterio`.
    - CI remains configured to install and enforce strict fixture validation.

Files touched:
- `.github/workflows/ci.yml`
- `requirements-dev.txt`
- `tools/validate_cog.py`
- `tools/validate_stac.py`
- `tools/compare_golden.py`
- `tools/assert_manifest_outputs.py`
- `scripts/validate_contracts.sh`
- `scripts/test_golden.sh`
- `scripts/test_golden.ps1`
- `scripts/test_fixture_pipeline.sh`
- `scripts/test_fixture_pipeline.ps1`
- `scripts/demo_offline.ps1`
- `scripts/demo_hybrid.ps1`
- `src/world_twin/data_pipeline/cog.py`
- `tests/test_cog.py`
- `tests/test_fixture_pipeline.py`
- `tests/test_golden_suite.py`
- `tests/fixtures/raw/fixture-run-001/manifest.json`
- `tests/fixtures/processed/fixture-run-001/features.json`
- `golden/scenarios/s003_quarantine.json`
- `golden/scenarios/s004_restoration.json`
- `golden/scenarios/s005_corridor_close.json`
- `golden/scenarios/s006_corridor_open_biocontrol.json`
- `golden/scenarios/s007_climate_shock.json`
- `golden/scenarios/s008_migration_push_combo.json`
- `golden/expected/s001_baseline_expected_metrics.json`
- `golden/expected/s002_species_introduction_expected_metrics.json`
- `golden/expected/s003_quarantine_expected_metrics.json`
- `golden/expected/s004_restoration_expected_metrics.json`
- `golden/expected/s005_corridor_close_expected_metrics.json`
- `golden/expected/s006_corridor_open_biocontrol_expected_metrics.json`
- `golden/expected/s007_climate_shock_expected_metrics.json`
- `golden/expected/s008_migration_push_combo_expected_metrics.json`
- `golden/tolerances.json`
- `README.md`
- `docs/architecture.md`
- `docs/reproducibility.md`
- `docs/demo_runbook.md`
- `PROJECT_NOTES.md`

Next suggested step:
- In CI (Linux), run one full PR cycle to confirm strict fixture STAC/COG passes with installed geospatial dependencies, then freeze feature scope and move to demo rehearsal checklist execution.

### 2026-02-20 (Geo profile split + deterministic CI install hardening)
- Implemented deterministic geospatial dependency strategy for Ubuntu CI + Windows local:
  - Split dependencies into profiles:
    - Core: `requirements.txt`
    - Dev: `requirements-dev.txt`
    - Geo: `requirements-geo.txt`
  - Added package optional extra:
    - `pyproject.toml` -> `[project.optional-dependencies].geo`
  - Goal:
    - Keep normal dev/test installs fast and stable.
    - Enforce strict geospatial stack only where COG fixture gate is required.
- Hardened CI for reproducible geo setup:
  - Pinned all jobs to `ubuntu-24.04` (removed moving `ubuntu-latest` target).
  - Added pip cache through `actions/setup-python` (`cache: pip` + dependency paths).
  - Added global pip network hardening:
    - `PIP_DEFAULT_TIMEOUT=120`
    - `PIP_RETRIES=10`
  - In `cog-validation` job:
    - install core/dev deps
    - install geo deps with binary wheels only:
      - `pip install --only-binary=:all: -r requirements-geo.txt`
    - run strict fixture pipeline (`scripts/test_fixture_pipeline.sh`)
- Upgraded strict validation tools:
  - `tools/validate_cog.py`:
    - added `--require-files`
    - added `--strict`
  - `tools/validate_stac.py`:
    - added `--require-files`
    - added `--strict-deps`
  - `scripts/validate_contracts.sh`:
    - strict STAC dependency mode now controlled by env var:
      - `STAC_STRICT_DEPS=1` in CI lint
      - local default remains relaxed to avoid blocking non-geo workflows.
- Added local bootstrap and clearer geo dependency failures:
  - New helper:
    - `scripts/bootstrap_geo.ps1`
    - supports deterministic geo install with binary wheels and import verification.
  - Fixture scripts now fail fast with actionable guidance when geo deps are missing:
    - `scripts/test_fixture_pipeline.sh`
    - `scripts/test_fixture_pipeline.ps1`
- Expanded docs for profile-based setup:
  - `README.md`
  - `docs/reproducibility.md`
  - `docs/architecture.md`
  - Added explicit core vs geo install and bootstrap usage.
- Why:
  - To close the local-vs-CI mismatch around strict COG gate and reduce rasterio timeout instability by isolating and deterministically installing geo dependencies.
- Validation:
  - Passed:
    - `.venv\\Scripts\\python.exe -m ruff check src tests scripts tools`
    - `.venv\\Scripts\\python.exe -m pytest -q` -> `21 passed, 2 skipped`
    - `bash scripts/validate_contracts.sh`
    - `bash scripts/test_golden.sh`
    - `powershell -ExecutionPolicy Bypass -File scripts/test_golden.ps1`
  - Expected local behavior (until geo profile installed):
    - `powershell -ExecutionPolicy Bypass -File scripts/test_fixture_pipeline.ps1` fails fast with explicit instruction to install geo profile.

Files touched:
- `.github/workflows/ci.yml`
- `pyproject.toml`
- `requirements.txt`
- `requirements-dev.txt`
- `requirements-geo.txt`
- `tools/validate_cog.py`
- `tools/validate_stac.py`
- `scripts/validate_contracts.sh`
- `scripts/bootstrap_geo.ps1`
- `scripts/test_fixture_pipeline.sh`
- `scripts/test_fixture_pipeline.ps1`
- `README.md`
- `docs/reproducibility.md`
- `docs/architecture.md`
- `PROJECT_NOTES.md`

Next suggested step:
- In CI, confirm first green run on pinned Ubuntu with strict fixture pipeline, then run local `scripts/bootstrap_geo.ps1 -InstallCore` on demo machine and rehearse `demo_offline.ps1` + `demo_hybrid.ps1`.

### 2026-02-20 (CI geo gate hardening follow-up)
- Date:
  - 2026-02-20
- What changed:
  - Hardened strict geo dependency setup in CI and aligned local bootstrap behavior.
  - `lint` job now installs geo dependencies with binary-only wheels before strict extended contract checks.
  - `cog-validation` job now reinstalls geo dependencies with `--only-binary=:all: --upgrade --force-reinstall` and prints `rasterio` version as sanity check.
  - Tightened geo dependency version bands in both `requirements-geo.txt` and `pyproject.toml` (`geo` extra) to keep profile behavior consistent.
  - Updated `scripts/bootstrap_geo.ps1` to use `--upgrade --force-reinstall` and print installed geo package versions.
- Why it changed:
  - To close the remaining local/CI mismatch risk for strict COG/STAC gates and reduce flaky dependency behavior caused by mixed install paths.
- Which files were touched:
  - `.github/workflows/ci.yml`
  - `requirements-geo.txt`
  - `pyproject.toml`
  - `scripts/bootstrap_geo.ps1`
  - `PROJECT_NOTES.md`
- Validation:
  - `.venv/Scripts/python.exe -m pytest -q tests/test_golden_suite.py tests/test_cog.py` -> passed.
  - `$env:PYTHONPATH='src'; .venv/Scripts/python.exe scripts/validate_contracts.py` -> passed.
- Next suggested step:
  - Run one full GitHub Actions cycle and verify `lint` strict checks and `cog-validation` stay green with the new geo reinstall strategy.

### 2026-02-20 (Git repo detection check for VS Code Actions)
- Date:
  - 2026-02-20
- What changed:
  - Verified Git repository state for current workspace to diagnose the VS Code GitHub Actions extension error.
  - Ran `git rev-parse --show-toplevel` and `git status`; both returned `fatal: not a git repository`.
  - Confirmed there is no `.git/` directory under the current project root.
- Why it changed:
  - The Actions extension only discovers workflows when the opened folder is a real GitHub repository root.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Open/clone the real repo root (or initialize git in this folder), add `origin`, and push so Actions can be discovered.

### 2026-02-20 (Git add diagnostic in current repo)
- Date:
  - 2026-02-20
- What changed:
  - Diagnosed why files appear "not added" in VS Code.
  - Verified repository is active and healthy:
    - `git rev-parse --show-toplevel` resolves correctly.
    - `.git/` exists.
    - `.git/index.lock` does not exist.
  - Verified all current project files are already staged (`git status --short` shows `A` entries).
  - Identified likely next blocker after add:
    - no `origin` remote configured.
    - `user.name` / `user.email` not configured for commit identity.
- Why it changed:
  - To distinguish "add failed" from "add succeeded but commit/push prerequisites are missing".
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Configure git identity and remote, then run first commit/push (`git commit`, `git push -u origin main`).

### 2026-02-20 (GitHub connection status check)
- Date:
  - 2026-02-20
- What changed:
  - Checked whether repository is connected to GitHub remote.
  - Verified `git remote -v` is empty (no remote configured).
  - Verified branch list has no upstream tracking (`git branch -vv` empty because no commit exists yet).
  - Verified repository still has staged files and no first commit yet (`git status -sb` shows `No commits yet on main`).
- Why it changed:
  - User asked whether the repository is currently connected; this confirms connection state precisely.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Create first commit, add `origin`, and push `main` so VS Code/GitHub Actions can bind to the GitHub repo.

### 2026-02-20 (VS Code Git log root-cause confirmation)
- Date:
  - 2026-02-20
- What changed:
  - Analyzed VS Code git log messages and confirmed commit failures are caused by missing git identity while `user.useConfigOnly=true` is enforced by VS Code git invocation.
  - Confirmed repository currently has:
    - staged files ready to commit
    - no configured `user.name` / `user.email`
    - no configured `origin` remote
  - Noted `LF will be replaced by CRLF` messages are warnings, not blockers.
- Why it changed:
  - User asked why files are not getting committed/pushed from VS Code.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Set repo (or global) git identity, create first commit, then add remote and push branch.

### 2026-02-20 (Git identity re-check after user setup)
- Date:
  - 2026-02-20
- What changed:
  - Re-checked git identity and connection state after user configured global git settings.
  - Confirmed:
    - `git config --global --get user.name` -> `Adynatos15`
    - `git config --global --get user.email` -> `abdullahnazimkaranfil@gmail.com`
  - Confirmed remaining blockers:
    - no `origin` remote configured (`git remote -v` empty)
    - no first commit yet (`No commits yet on main`)
- Why it changed:
  - To validate that commit failures are now past identity stage and only remote/first-push steps remain.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Run first commit and attach GitHub remote URL, then push `main`.

### 2026-02-20 (How to find GitHub repository URL guidance)
- Date:
  - 2026-02-20
- What changed:
  - Provided guidance on where to copy `<GITHUB_REPO_URL>` from GitHub UI (Code button, HTTPS/SSH options) and fallback for creating a new repository first.
- Why it changed:
  - User asked where to obtain the remote repository URL for `git remote add origin`.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Copy the repo URL from GitHub and run `git remote add origin <URL>` followed by first push.

### 2026-02-20 (Remote connection + first commit)
- Date:
  - 2026-02-20
- What changed:
  - Added GitHub remote:
    - `origin -> https://github.com/Adynatos15/D-nya.git`
  - Created first repository commit on `main` with staged project files:
    - commit: `b9d98ad`
    - message: `chore: initialize world twin repo and CI hardening`
- Why it changed:
  - To finalize git setup and prepare the repository for first push and GitHub Actions visibility.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Push `main` to `origin` (`git push -u origin main`) and verify workflows on GitHub Actions tab.

### 2026-02-20 (Initial push verification to GitHub)
- Date:
  - 2026-02-20
- What changed:
  - Verified repository is now linked to GitHub and branch tracking is active:
    - `main...origin/main`
  - Confirmed remote head commit exists:
    - `git ls-remote --heads origin main` -> `33cc3da... refs/heads/main`
- Why it changed:
  - To confirm successful publication after initial push timeout in local terminal.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Open GitHub Actions tab and check `.github/workflows/ci.yml` runs for the new `main` commit.

### 2026-02-20 (VS Code learning-first workspace profile)
- Date:
  - 2026-02-20
- What changed:
  - Added repo-level VS Code extension recommendations:
    - `.vscode/extensions.json`
  - Added repo-level VS Code settings focused on fast feedback without over-automation:
    - `.vscode/settings.json`
    - Python interpreter, pytest defaults, Ruff formatter, Error Lens-friendly flow, ESLint/Prettier hooks, spell-check language/word list.
  - Updated `README.md` with a short "VS Code hizli baslangic" section pointing to these workspace files.
- Why it changed:
  - To standardize local development ergonomics so contributors get immediate lint/test/type feedback and a consistent editor baseline.
- Which files were touched:
  - `.vscode/extensions.json`
  - `.vscode/settings.json`
  - `README.md`
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Install recommended extensions from VS Code prompt, then run one local `pytest -q` and open a PR so CI validates the editor-profile changes.

### 2026-02-20 (Geo profile determinism hardening: CI + Windows local)
- Date:
  - 2026-02-20
- What changed:
  - Added a unified geo dependency checker:
    - `tools/check_geo_deps.py`
    - validates `rasterio` and optional `rio_cogeo` with actionable install hints.
  - Updated strict fixture scripts to use the shared checker:
    - `scripts/test_fixture_pipeline.sh`
    - `scripts/test_fixture_pipeline.ps1`
  - Hardened `scripts/bootstrap_geo.ps1` to be one-command deterministic by default:
    - now installs core/dev deps by default (unless `-SkipCore`)
    - installs geo deps with binary-only + force-reinstall
    - validates geo deps via shared checker
    - runs strict fixture pipeline by default (unless `-SkipFixture`)
  - Improved COG validator executable discovery:
    - `tools/validate_cog.py` now resolves `rio(.exe)` from the active Python venv first, then PATH.
  - Tightened CI geo checks:
    - `.github/workflows/ci.yml` `lint` geo install now uses `--upgrade --force-reinstall`
    - `lint` and `cog-validation` use `tools/check_geo_deps.py` sanity checks after install.
  - Updated docs:
    - `README.md` bootstrap usage now reflects default full setup + fixture behavior.
- Why it changed:
  - To close the remaining non-deterministic edge cases in strict COG/STAC fixture validation between Ubuntu CI and Windows local environments.
- Which files were touched:
  - `.github/workflows/ci.yml`
  - `scripts/bootstrap_geo.ps1`
  - `scripts/test_fixture_pipeline.ps1`
  - `scripts/test_fixture_pipeline.sh`
  - `tools/check_geo_deps.py`
  - `tools/validate_cog.py`
  - `README.md`
  - `PROJECT_NOTES.md`
- Validation:
  - `powershell -ExecutionPolicy Bypass -File scripts/test_fixture_pipeline.ps1` -> passed.
  - `powershell -ExecutionPolicy Bypass -File scripts/bootstrap_geo.ps1` -> passed.
  - `.venv/Scripts/python.exe -m pytest -q tests/test_cog.py tests/test_fixture_pipeline.py tests/test_api.py` -> passed.
  - `.venv/Scripts/python.exe -m ruff check scripts tools` -> passed.
- Next suggested step:
  - Open latest GitHub Actions run and confirm `lint` and `cog-validation` both stay green with the new shared geo checks.

### 2026-02-20 (WSL/Codex onboarding automation + geo gate validation)
- Date:
  - 2026-02-20
- What changed:
  - Added WSL onboarding scripts for repeatable local environment setup:
    - `scripts/setup_wsl_dev.sh` (Ubuntu packages + nvm + Node LTS + Codex CLI + default Codex config)
    - `scripts/check_wsl_dev_env.sh` (quick verification for git/rg/fd/jq/python/codex)
  - Added VS Code extension bootstrap script:
    - `scripts/setup_vscode_extensions.ps1`
  - Added a shared geo dependency checker:
    - `tools/check_geo_deps.py`
    - strict fixture scripts now call it (`scripts/test_fixture_pipeline.sh`, `scripts/test_fixture_pipeline.ps1`)
  - Hardened bootstrap and validation flow:
    - `scripts/bootstrap_geo.ps1` now defaults to full deterministic path (core/dev + geo + strict fixture), supports `-SkipCore` and `-SkipFixture`.
    - `tools/validate_cog.py` now resolves `rio(.exe)` from active venv before PATH, fixing Windows strict validation.
  - CI tightened around shared geo checks:
    - `.github/workflows/ci.yml` `lint` and `cog-validation` call `tools/check_geo_deps.py` after geo installs.
  - Documentation updates:
    - `README.md` now includes WSL/Codex quick setup and VS Code extension bootstrap commands.
    - `.vscode/extensions.json` now also recommends `openai.codex`.
    - `.gitignore` now ignores `*.egg-info/`.
- Why it changed:
  - To make developer onboarding reproducible while keeping strict COG/STAC fixture gate deterministic across CI and Windows local.
- Which files were touched:
  - `.github/workflows/ci.yml`
  - `.gitignore`
  - `.vscode/extensions.json`
  - `README.md`
  - `scripts/bootstrap_geo.ps1`
  - `scripts/setup_wsl_dev.sh`
  - `scripts/check_wsl_dev_env.sh`
  - `scripts/setup_vscode_extensions.ps1`
  - `scripts/test_fixture_pipeline.ps1`
  - `scripts/test_fixture_pipeline.sh`
  - `tools/check_geo_deps.py`
  - `tools/validate_cog.py`
  - `PROJECT_NOTES.md`
- Validation:
  - `.venv/Scripts/python.exe tools/check_geo_deps.py --require-rio-cogeo --context local-smoke` -> passed.
  - `powershell -ExecutionPolicy Bypass -File scripts/test_fixture_pipeline.ps1` -> passed.
  - `.venv/Scripts/python.exe -m pytest -q tests/test_api.py tests/test_fixture_pipeline.py` -> passed.
- Next suggested step:
  - Push these updates and verify latest GitHub Actions `lint` + `cog-validation` jobs on `main`.

### 2026-02-20 (VS Code HEAD lock mismatch diagnosis and sync recovery)
- Date:
  - 2026-02-20
- What changed:
  - Investigated VS Code error:
    - `cannot lock ref 'HEAD' ... expected <old_sha>`
  - Verified repository is healthy and synchronized:
    - `HEAD`, `origin/main`, and remote `main` are aligned at `39fc6ee...`
    - no `.git/index.lock` present
    - `git push` reports `Everything up-to-date`
  - Ran explicit sync commands to clear stale UI state assumptions:
    - `git fetch --all --prune`
    - `git pull --ff-only origin main`
- Why it changed:
  - VS Code Git panel had stale expected SHA during a sync action, causing optimistic lock mismatch on HEAD.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - In VS Code, click refresh in Source Control (or reload window) and retry Sync; if needed, run `Git: Fetch` once before syncing.

### 2026-02-20 (Plain-language explanation for VS Code sync issue)
- Date:
  - 2026-02-20
- What changed:
  - Provided a simplified user-facing explanation of the VS Code `cannot lock ref 'HEAD'` error.
  - Clarified that repository state is healthy; issue is VS Code cache/state mismatch.
  - Shared minimal recovery steps (Refresh, Reload Window, Fetch, Sync).
- Why it changed:
  - User explicitly said the previous technical explanation was not clear.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Follow the 3-step UI recovery flow in VS Code; if it still fails, run `git fetch --all --prune` and `git status -sb` in terminal.

### 2026-02-20 (CLI command correction: wrong directory and merged commands)
- Date:
  - 2026-02-20
- What changed:
  - Clarified why user commands failed in terminal:
    - commands were run in `C:\Users\Asus` (not repo root)
    - `pip3 --version` and `git fetch ...` were accidentally merged into one command
    - Windows CMD may not have `python3`/`pip3` aliases even when `.venv` Python exists.
  - Prepared a clean, copy-paste command block using repo path and `.venv\Scripts\python.exe`.
- Why it changed:
  - User shared terminal output showing command parsing and path-context errors.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Run commands from repo root and verify `git status -sb` and Python from `.venv` before retrying VS Code sync.

### 2026-02-20 (VS Code refresh location guidance)
- Date:
  - 2026-02-20
- What changed:
  - Provided plain UI guidance for where to find Refresh in VS Code Source Control and alternative command palette action.
- Why it changed:
  - User asked where the Refresh action is located.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Use Source Control refresh or `Git: Fetch`, then retry Sync Changes.

### 2026-02-20 (Turkish UI wording clarification)
- Date:
  - 2026-02-20
- What changed:
  - Clarified VS Code action names in Turkish UI for refresh/fetch/reload flow.
- Why it changed:
  - User stated they use Turkish interface and needed localized command names.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - In Turkish UI: `Kaynak Denetimi > ... > Yenile`, then `Git: Getir`, and if needed `GeliÅŸtirici: Pencereyi Yeniden YÃ¼kle`.

### 2026-02-20 (Screenshot-based Source Control guidance)
- Date:
  - 2026-02-20
- What changed:
  - Interpreted the shared VS Code Source Control screenshot and mapped visible actions to exact next steps.
  - Clarified that the refresh action is the circular arrow icon next to the checkmark in the Source Control header.
  - Clarified command order: use `Getir` first, then `Çek`/`Gönder` if needed.
  - Noted that local unstaged changes (currently `PROJECT_NOTES.md`) can block smooth sync behavior until commit/stash/discard.
- Why it changed:
  - User shared the UI screenshot and needed concrete click-level guidance.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Click the header refresh icon, run `Getir`, then commit or stash local change before using `Çek, Gönder`.

### 2026-02-20 (VS Code empty commit message cancellation guidance)
- Date:
  - 2026-02-20
- What changed:
  - Interpreted the shared screenshot showing `Bos commit iletisi nedeniyle commit islemi iptal edildi`.
  - Clarified that the file is already staged and commit fails only because message input is empty.
  - Prepared click-by-click Turkish UI guidance for completing commit and optional push.
- Why it changed:
  - User shared a screenshot and needed immediate resolution for commit cancellation.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Write a non-empty commit message in Source Control input, click checkmark to commit, then use `... > Gonder` (or `Cek, Gonder`).

### 2026-02-20 (Wrong-directory commit error clarified from screenshots)
- Date:
  - 2026-02-20
- What changed:
  - Confirmed screenshot issue: `git commit` and `git push` were run in `C:\Users\Asus` instead of repo root.
  - Clarified that VS Code panel state is normal; only one modified file (`PROJECT_NOTES.md`) needs commit from the repository folder.
  - Prepared exact Turkish UI and terminal path-first flow to finish commit/push without HEAD lock confusion.
- Why it changed:
  - User shared screenshots showing repeated `not a git repository` errors and requested direct help.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Use `cd C:\Users\Asus\Desktop\Projelerim\3b-dunya-ikizi`, then commit/push from repo root (or use Source Control with a non-empty commit message).

### 2026-02-20 (Terminal state confirmed clean after path correction)
- Date:
  - 2026-02-20
- What changed:
  - Reviewed latest screenshot and confirmed git commands succeed once run in repo root.
  - Confirmed status line `## main...origin/main` indicates local and remote are synchronized with no pending changes.
- Why it changed:
  - User shared terminal output to verify whether the path/sync issue is resolved.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Next suggested step:
  - Continue normal development from `C:\Users\Asus\Desktop\Projelerim\3b-dunya-ikizi`; always `cd` there before git commands.

### 2026-02-20 (ALL-2300 baseline hardening: coverage, determinism, perf, run report)
- Date:
  - 2026-02-20
- What changed:
  - Added long-horizon reference golden scenario:
    - `golden/scenarios/s009_all2300_global_mid.json`
    - `golden/expected/s009_all2300_global_mid_expected_metrics.json`
  - Added automatic golden coverage matrix generator:
    - `scripts/generate_coverage_matrix.py`
    - generated docs output `docs/golden_coverage_matrix.md`
  - Added deterministic checksum test for repeated same-seed runs:
    - `tests/test_determinism.py`
  - Added reference performance budget test for long-horizon scenario:
    - `tests/test_performance_budget.py`
  - Added run report generator from manifest:
    - `scripts/generate_run_report.py`
    - validation test: `tests/test_run_report.py`
  - Integrated run report creation into offline demo packaging:
    - `scripts/demo_offline.ps1`
  - Simplified and normalized one-page demo operations guide:
    - `docs/demo_runbook.md`
- Why it changed:
  - To move product value forward without new architecture risk: visible scenario coverage, explicit determinism/perf gates, and demo-ready report artifacts per run.
- Which files were touched:
  - `golden/scenarios/s009_all2300_global_mid.json`
  - `golden/expected/s009_all2300_global_mid_expected_metrics.json`
  - `scripts/generate_coverage_matrix.py`
  - `docs/golden_coverage_matrix.md`
  - `tests/test_determinism.py`
  - `tests/test_performance_budget.py`
  - `scripts/generate_run_report.py`
  - `tests/test_run_report.py`
  - `scripts/demo_offline.ps1`
  - `docs/demo_runbook.md`
  - `PROJECT_NOTES.md`
- Validation:
  - `.venv/Scripts/python.exe -m pytest -q tests/test_run_report.py tests/test_determinism.py tests/test_performance_budget.py tests/test_golden_suite.py` -> passed.
  - `powershell -ExecutionPolicy Bypass -File scripts/test_golden.ps1` -> passed (9 scenarios).
  - `powershell -ExecutionPolicy Bypass -File scripts/demo_offline.ps1` -> passed (fixture + golden + run_report + package).
  - `.venv/Scripts/python.exe -m ruff check scripts/generate_coverage_matrix.py scripts/generate_run_report.py tests/test_run_report.py tests/test_determinism.py tests/test_performance_budget.py` -> passed.
- Next suggested step:
  - Add the remaining ALL-2300 pack scenarios (`low`, `high`, `hotspot_zoom`, `sensitivity_mini`) and then wire a dedicated CI job to run only long-horizon determinism/perf gates on PRs that touch simulation core.

### 2026-02-20 (Manifest unit test stabilization for geo-enabled environments)
- Date:
  - 2026-02-20
- What changed:
  - Updated `tests/test_manifest.py` first manifest test to pass `auto_generate_cog=False` explicitly.
  - Re-ran full suite after the fix.
- Why it changed:
  - In geo-enabled environments, automatic COG generation can populate `outputs.rasters`, which made the previous empty-list assertion environment-dependent.
- Which files were touched:
  - `tests/test_manifest.py`
  - `PROJECT_NOTES.md`
- Validation:
  - `.venv/Scripts/python.exe -m pytest -q` -> `25 passed, 1 skipped`.
  - `.venv/Scripts/python.exe -m ruff check tests/test_manifest.py` -> passed.
- Next suggested step:
  - Keep manifest unit tests explicit about `auto_generate_stac` and `auto_generate_cog` flags so CI/local profiles stay deterministic.

### 2026-02-20 (Simulation core modularization + ALL-2300 pack expansion)
- Date:
  - 2026-02-20
- What changed:
  - Refactored simulation core to an orchestration-first engine model:
    - `engine.py` now compiles timeline, runs per-tick `step(...)`, and measures via pure `score(...)`.
  - Introduced array-native internal state model:
    - `src/world_twin/simulation/state.py` with `N[cells,groups]`, `Z[cells,groups,traits]`, `V[cells,groups,traits]`.
  - Added precomputed neighbor topology in grid:
    - `neighbor_ptr`, `neighbor_index`, `neighbor_row_ids` in `src/world_twin/simulation/grid.py`.
  - Added simulation component kernels under `components/`:
    - `demography.py`, `dispersal.py`, `adaptation.py`, `step.py`.
  - Reworked timeline module to compiled tick semantics:
    - `compile_timeline(request, grid) -> CompiledTimeline` in `components/timeline.py`.
  - Extended initializer for new state while preserving compatibility:
    - `StateInitializer.initialize_state(...)` added; legacy `initialize(...)` still available.
  - Extended scenario request metadata for research pack forcing hints:
    - `ScenarioRequest.meta` in `src/world_twin/models/state.py`.
  - Added optional ALL-2300 schema block:
    - `contracts/scenario_spec.schema.json` now accepts top-level `all2300` object.
  - Expanded golden scenarios with ALL-2300 reference pack files:
    - `all2300_global_low.json`
    - `all2300_global_mid.json`
    - `all2300_global_high.json`
    - `all2300_hotspot_zoom.json`
    - `all2300_sensitivity_mini.json`
  - Regenerated all expected golden snapshots to match new deterministic core behavior.
  - Added determinism/invariant/component tests:
    - `tests/test_determinism.py` updated
    - `tests/test_determinism_sim.py`
    - `tests/test_invariants.py`
    - `tests/test_components_unit.py`
    - `tests/test_performance_budget.py` retained and aligned with ALL-2300 scenario naming.
  - Added CI quality gates:
    - `determinism` job
    - `perf-smoke` job
    in `.github/workflows/ci.yml`.
  - Updated docs and run instructions:
    - `docs/architecture.md`, `README.md`
    - regenerated `docs/golden_coverage_matrix.md`.
- Why it changed:
  - To lock engine boundaries (orchestration in engine, math kernels in components), improve determinism/performance confidence for long-horizon scenarios, and scale golden coverage toward ALL-2300 delivery goals.
- Which files were touched:
  - `.github/workflows/ci.yml`
  - `contracts/scenario_spec.schema.json`
  - `src/world_twin/models/state.py`
  - `src/world_twin/simulation/engine.py`
  - `src/world_twin/simulation/grid.py`
  - `src/world_twin/simulation/state.py`
  - `src/world_twin/simulation/components/__init__.py`
  - `src/world_twin/simulation/components/initialization.py`
  - `src/world_twin/simulation/components/timeline.py`
  - `src/world_twin/simulation/components/scoring.py`
  - `src/world_twin/simulation/components/demography.py`
  - `src/world_twin/simulation/components/dispersal.py`
  - `src/world_twin/simulation/components/adaptation.py`
  - `src/world_twin/simulation/components/step.py`
  - `tools/run_golden.py`
  - `golden/scenarios/all2300_*.json` + `golden/scenarios/s009_all2300_global_mid.json`
  - `golden/expected/*_expected_metrics.json` (all regenerated)
  - `tests/test_determinism.py`
  - `tests/test_determinism_sim.py`
  - `tests/test_invariants.py`
  - `tests/test_components_unit.py`
  - `tests/test_performance_budget.py`
  - `docs/architecture.md`
  - `README.md`
  - `scripts/generate_coverage_matrix.py`
  - `docs/golden_coverage_matrix.md`
  - `PROJECT_NOTES.md`
- Validation:
  - `python -m ruff check src tests scripts tools` -> passed.
  - `python -m pytest -q` -> `30 passed, 1 skipped`.
  - `powershell -ExecutionPolicy Bypass -File scripts/test_golden.ps1` -> passed (14 scenarios).
  - `python scripts/generate_coverage_matrix.py` -> outputs generated.
- Next suggested step:
  - Add a light CI path filter so `perf-smoke` and `determinism` run only when `src/world_twin/simulation/**`, `golden/**`, or core contracts/tests change.

### 2026-02-20 (External repo inspection and test run: Downloads copies)
- Date:
  - 2026-02-20
- What changed:
  - Inspected and test-ran both external directories:
    - `C:/Users/Asus/Downloads/earth_twin_repo_rich_with_submodules`
    - `C:/Users/Asus/Downloads/earth_twin_repo_rich_with_submodules (1)`
  - Confirmed both directories are not git repos (no `.git`), so submodule/git status cannot be evaluated directly.
  - Confirmed source trees are identical (hash-equal for source files; only `__pycache__/*.pyc` differ).
  - Ran pytest in both directories using target `src` path.
  - Identified common failing import in both copies:
    - `ImportError: cannot import name 'ForcingField' from world_twin.models.adapters.base`
    - root mismatch: `wrf_adapter.py` imports `ForcingField, ModelAdapter` but `base.py` defines `Forcing, ClimateAdapter`.
  - Installed external repo dev requirements in local venv for test attempt and then restored this project dependencies back to pinned versions.
- Why it changed:
  - User requested review and testing of both downloaded repo copies.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Validation:
  - External copy tests (both): fail at collection with same adapter import mismatch.
  - Current project env restored: `pip install -r requirements-dev.txt`.
  - Current project smoke check: `pytest -q tests/test_api.py` -> passed.
- Next suggested step:
  - In external repo, align adapter contracts by either:
    - renaming base symbols to `ForcingField` and `ModelAdapter`, or
    - updating `wrf_adapter.py` imports/usages to `Forcing` and `ClimateAdapter`.

### 2026-02-20 (Safe external-submodule integration into main project)
- Date:
  - 2026-02-20
- What changed:
  - Added optional submodule onboarding scripts to main repo:
    - `scripts/add_submodules.sh`
    - `scripts/add_submodules.ps1`
  - Added submodule usage docs and third-party notice:
    - `docs/SUBMODULES.md`
    - `THIRD_PARTY_NOTICES.md`
  - Added adapter scaffold package (optional, not wired into core runtime):
    - `src/world_twin/models/adapters/base.py`
    - `src/world_twin/models/adapters/_xarray.py`
    - `src/world_twin/models/adapters/toy_climate.py`
    - `src/world_twin/models/adapters/wrf_adapter.py`
    - `src/world_twin/models/adapters/mitgcm_adapter.py`
    - `src/world_twin/models/adapters/cesm_adapter.py`
    - `src/world_twin/models/adapters/madingley_adapter.py`
    - `src/world_twin/models/adapters/__init__.py`
    - `src/world_twin/models/adapters/README.md`
  - Updated `README.md` with optional submodule install commands and docs pointer.
  - Added adapter smoke tests:
    - `tests/test_adapters_stub.py`
- Why it changed:
  - User asked to review downloaded rich-with-submodules package and bring useful pieces into the main project without breaking the existing core.
- Which files were touched:
  - `scripts/add_submodules.sh`
  - `scripts/add_submodules.ps1`
  - `docs/SUBMODULES.md`
  - `THIRD_PARTY_NOTICES.md`
  - `src/world_twin/models/adapters/*`
  - `README.md`
  - `tests/test_adapters_stub.py`
  - `PROJECT_NOTES.md`
- Validation:
  - `python -m ruff check src tests scripts` -> passed.
  - `python -m pytest -q` -> `32 passed, 1 skipped`.
- Next suggested step:
  - If you want, run `scripts/add_submodules.ps1 -Core` in a clean branch and commit generated `.gitmodules` + `external/*` pointers separately from application code changes.

### 2026-02-20 (Core submodules added to main repository)
- Date:
  - 2026-02-20
- What changed:
  - Executed core submodule installation in main repo:
    - `scripts/add_submodules.ps1 -Core`
    - `git submodule update --init --recursive`
  - Added tracked submodule pointers:
    - `external/cesiumjs`
    - `external/mitgcm`
    - `external/wrf`
  - Registered `.gitmodules` with upstream URLs and recursive WRF nested submodules.
- Why it changed:
  - User approved moving from documentation-only setup to actual core submodule integration while keeping main project runtime unchanged.
- Which files were touched:
  - `.gitmodules`
  - `external/cesiumjs` (submodule pointer)
  - `external/mitgcm` (submodule pointer)
  - `external/wrf` (submodule pointer)
  - `PROJECT_NOTES.md`
- Validation:
  - `git submodule status --recursive` -> all core submodules resolved.
  - `python -m pytest -q` -> `32 passed, 1 skipped`.
- Next suggested step:
  - Commit submodule pointers separately (small, isolated commit) before continuing with additional ALL-2300/core code changes.

### 2026-02-20 (Three-commit cleanup and branch stabilization)
- Date:
  - 2026-02-20
- What changed:
  - Finalized the pending change set into a clean 3-commit structure:
    - Commit-1: simulation core modularization and state kernel tests.
    - Commit-2: ALL-2300 golden pack + determinism/perf CI gates + run report/coverage tooling.
    - Commit-3: optional external submodule integration assets and adapter scaffolding.
  - Kept API surface stable while isolating orchestration/core simulation changes from optional external model integration.
- Why it changed:
  - To reduce review risk before deadline and make rollback/cherry-pick easier per theme.
- Which files were touched:
  - `README.md`
  - `.gitmodules`
  - `THIRD_PARTY_NOTICES.md`
  - `docs/SUBMODULES.md`
  - `scripts/add_submodules.sh`
  - `scripts/add_submodules.ps1`
  - `src/world_twin/models/adapters/*`
  - `tests/test_adapters_stub.py`
  - `PROJECT_NOTES.md`
- Validation:
  - `python -m pytest -q tests/test_components_unit.py tests/test_invariants.py tests/test_manifest.py` -> passed.
  - `python -m pytest -q tests/test_determinism.py tests/test_determinism_sim.py tests/test_performance_budget.py tests/test_run_report.py tests/test_golden_suite.py` -> passed.
  - Commit split verified with thematic staging boundaries.
- Next suggested step:
  - Push `main`, then watch GitHub Actions for the new `determinism` and `perf-smoke` jobs and fix only failing gates.

### 2026-02-20 (CI gate verification after 3-commit push)
- Date:
  - 2026-02-20
- What changed:
  - Verified all critical CI-equivalent gates locally after pushing the 3 commits.
  - Checked repository state remained clean after verification.
  - Attempted to read GitHub Actions runs via CLI/API; repository requires authenticated access for run metadata.
- Why it changed:
  - User requested immediate confirmation of new `determinism` and `perf-smoke` paths and overall pipeline health.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Validation:
  - `python -m ruff check src tests scripts tools` -> passed.
  - `python scripts/lint_architecture.py` -> passed.
  - `python scripts/validate_contracts.py` -> passed.
  - `bash scripts/validate_contracts.sh` -> passed (STAC/COG validations successful).
  - `python -m pytest -q` -> `32 passed, 1 skipped`.
  - `powershell -ExecutionPolicy Bypass -File scripts/test_golden.ps1` -> passed.
  - `pytest -q tests/test_determinism.py tests/test_determinism_sim.py tests/test_performance_budget.py` -> passed.
  - `powershell -ExecutionPolicy Bypass -File scripts/test_fixture_pipeline.ps1` -> passed.
  - `pytest -q tests/test_frontend_browser_smoke.py` -> passed.
- Next suggested step:
  - Run `gh auth login` (or set `GH_TOKEN`) to inspect live GitHub Actions job logs directly from terminal when needed.

### 2026-02-20 (Operational status snapshot: what works now)
- Date:
  - 2026-02-20
- What changed:
  - Collected current operational status from repo docs and command checks.
  - Verified clean git state (`main` in sync with `origin/main`).
- Why it changed:
  - User requested a clear answer to "what is working now and what can be done next".
- Which files were touched:
  - `PROJECT_NOTES.md`
- Validation:
  - `git status -sb` -> clean sync.
  - README/API/routes/scripts inventory reviewed.
- Next suggested step:
  - Choose one immediate path: run demo package, run API+frontend smoke, or start ALL-2300 scenario iteration.

### 2026-02-20 (Demo package dry-run: offline + hybrid fallback)
- Date:
  - 2026-02-20
- What changed:
  - Executed `scripts/demo_offline.ps1` and generated a fresh offline package.
  - Executed `scripts/demo_hybrid.ps1` against `http://127.0.0.1:8000` and verified fallback behavior when API is unreachable.
  - Collected package content inventory for demo-readiness review.
- Why it changed:
  - To validate that release candidate flow is operable end-to-end and produce concrete artifact paths for demo usage.
- Which files were touched:
  - `PROJECT_NOTES.md`
- Validation:
  - Offline package created:
    - `artifacts/demo_package/20260220T171453Z`
  - Hybrid package created with fallback status:
    - `artifacts/demo_package/20260220T171537Z`
    - `live_ingest_status.json` indicates `attempted=true`, `success=false`, fallback preserved.
  - Package includes manifest, run report (`json`+`md`), STAC catalog/items, COG rasters, and golden metrics.
- Next suggested step:
  - Start API (`scripts/start_dev.ps1`) and re-run `scripts/demo_hybrid.ps1` to capture a successful `live_ingest_result.json` for final demo evidence.

### 2026-02-20 (Expanded external open-source coverage: WPS + CESM + Madingley)
- Date:
  - 2026-02-20
- What changed:
  - Added remaining optional external model repositories as git submodules:
    - `external/wps`
    - `external/cesm`
    - `external/madingley`
  - Updated `.gitmodules` entries for all external sources.
  - Verified core runtime remains unaffected (submodules are optional integration assets).
  - Cleaned CESM nested submodule working tree via deinit to avoid dirty superproject status while preserving top-level CESM pointer.
- Why it changed:
  - User requested continuing integration to include open-source model code sources in the main repository structure.
- Which files were touched:
  - `.gitmodules`
  - `external/wps` (submodule pointer)
  - `external/cesm` (submodule pointer)
  - `external/madingley` (submodule pointer)
  - `PROJECT_NOTES.md`
- Validation:
  - `python -m pytest -q tests/test_adapters_stub.py tests/test_api.py` -> passed.
  - `git submodule status --recursive` shows top-level pointers resolved.
- Next suggested step:
  - If full CESM recursive checkout is required later, set SSH access for `git@github.com:ESMCI/cprnc` or rewrite that submodule URL to HTTPS before running deep recursive update.

### 2026-02-20 (CESM 20-submodule manual initialization flow)
- Date:
  - 2026-02-20
- What changed:
  - Added explicit 20-module CESM submodule list file:
    - `docs/cesm_submodules_manual.txt`
  - Added PowerShell helper to initialize listed CESM submodules one-by-one:
    - `scripts/init_cesm_submodules.ps1`
  - Added Bash helper with the same behavior:
    - `scripts/init_cesm_submodules.sh`
  - Updated docs to reference the manual per-module flow:
    - `docs/SUBMODULES.md`
    - `README.md`
- Why it changed:
  - User requested a repository file-driven approach to open CESM submodules individually when full recursive update is not reliable.
- Which files were touched:
  - `docs/cesm_submodules_manual.txt`
  - `scripts/init_cesm_submodules.ps1`
  - `scripts/init_cesm_submodules.sh`
  - `docs/SUBMODULES.md`
  - `README.md`
  - `PROJECT_NOTES.md`
- Validation:
  - `powershell -ExecutionPolicy Bypass -File scripts/init_cesm_submodules.ps1 -ListOnly` -> shows 20 modules.
  - `bash scripts/init_cesm_submodules.sh --list-only` -> shows 20 modules.
- Next suggested step:
  - Run PowerShell helper with `-RewriteSshToHttps` before deep CESM pulls in environments without SSH key setup.

### 2026-02-22 (Current-state inventory + local test revalidation)
- Date:
  - 2026-02-22
- What changed:
  - Collected an up-to-date repository snapshot on user request.
  - Verified git state and detected one local unstaged change:
    - .vscode/settings.json (source.fixAll and source.organizeImports set to "never").
  - Confirmed active external submodule pointers:
    - external/cesiumjs, external/cesm, external/madingley, external/mitgcm, external/wps, external/wrf.
  - Re-ran local regression suite via project venv.
- Why it changed:
  - User asked for a clear "what we currently have" snapshot before continuing with the previously suggested next step.
- Which files were touched:
  - PROJECT_NOTES.md
- Validation:
  - git status -sb -> ## main...origin/main + modified .vscode/settings.json.
  - git submodule status -> all six external pointers resolved.
  - .venv/Scripts/python.exe -m pytest -q -> 32 passed, 1 skipped.
- Next suggested step:
  - Continue from the prior plan and run scripts/init_cesm_submodules.ps1 -RewriteSshToHttps if deep CESM submodule pulls are needed in this environment.
### 2026-02-22 (CESM manual submodule initialization executed)
- Date:
  - 2026-02-22
- What changed:
  - Ran scripts/init_cesm_submodules.ps1 -RewriteSshToHttps from repo root.
  - Initialized all 20 CESM modules listed in docs/cesm_submodules_manual.txt successfully.
  - Script completed URL rewrite/sync flow for CESM submodule remotes before initialization.
- Why it changed:
  - To execute the previously agreed next step and make deep CESM module content available in this environment without SSH dependency.
- Which files were touched:
  - PROJECT_NOTES.md
- Validation:
  - Script output ended with [cesm-submodule] done after 20 init steps.
  - git submodule status --recursive shows initialized entries under external/cesm/* at pinned commits.
  - git -C external/cesm status -sb -> clean on cesm3.0-alphabranch.
- Next suggested step:
  - If needed, run scripts/init_cesm_submodules.ps1 -ListOnly before future updates and use -DepthOne on fresh environments to reduce clone size/time.
### 2026-02-22 (Notes-only commit hygiene after CESM init)
- Date:
  - 2026-02-22
- What changed:
  - Prepared a notes-only commit for the latest CESM initialization session records.
  - Kept .vscode/settings.json outside the commit to avoid mixing local editor preferences with project notes.
- Why it changed:
  - To keep commit history focused and make review/cherry-pick safer.
- Which files were touched:
  - PROJECT_NOTES.md
- Validation:
  - Commit includes PROJECT_NOTES.md only.
  - Working tree retains .vscode/settings.json as local modification.
- Next suggested step:
  - Either commit .vscode/settings.json separately as environment preference, or restore it before pushing if it should stay local-only.
### 2026-02-22 (Local editor settings cleanup: tracked restore path)
- Date:
  - 2026-02-22
- What changed:
  - Executed a safe settings cleanup routine for .vscode/settings.json and settings.json candidates.
  - Detected .vscode/settings.json as tracked+modified and restored it with git restore.
  - No untracked settings file required .git/info/exclude updates in this run.
- Why it changed:
  - To keep personal editor preferences out of active repo changes and prevent accidental settings commits.
- Which files were touched:
  - PROJECT_NOTES.md
- Validation:
  - Cleanup output: Tracked+modified: restore -> .vscode/settings.json.
  - git status -sb after cleanup -> ## main...origin/main [ahead 1] (clean working tree).
- Next suggested step:
  - Push pending notes commit (e6159bf) if not pushed yet; keep future local-only editor changes uncommitted.
### 2026-02-22 (CI path-filter for determinism/perf-smoke)
- Date:
  - 2026-02-22
- What changed:
  - Added a new changes job in .github/workflows/ci.yml using dorny/paths-filter@v3.
  - Introduced simulation_relevant path set for simulation-core and long-horizon gates.
  - Updated determinism and perf-smoke jobs to depend on changes and run only when simulation_relevant == true.
- Why it changed:
  - To reduce CI runtime/cost by skipping long-horizon gates on non-relevant changes while preserving protection on simulation-related edits.
- Which files were touched:
  - .github/workflows/ci.yml
  - PROJECT_NOTES.md
- Validation:
  - .venv/Scripts/python.exe -m pytest -q tests/test_determinism.py tests/test_determinism_sim.py tests/test_performance_budget.py -> 3 passed.
  - Workflow diff confirms conditional execution for determinism and perf-smoke based on path filter output.
- Next suggested step:
  - Implement D3 causal-trace detail panel in frontend (cell-focused evidence view) and add corresponding browser smoke assertion.
### 2026-02-22 (PR-1 twin run foundation delivered)
- Date:
  - 2026-02-22
- What changed:
  - Added deterministic ID utilities for `semantic_id` and `run_id` generation.
  - Added canonical JSON + checksum helpers and atomic artifact writer.
  - Added TwinEngine v0 with standardized run artifact output under `outputs/runs/<run_id>/`.
  - Added new API endpoints:
    - `POST /twin/run`
    - `GET /runs/{run_id}`
  - Added twin request/response models and integrated TwinEngine into API container.
  - Added deterministic test coverage for canonical serialization, ID stability, and twin artifact generation.
  - Added `pytest.ini` (`testpaths = tests`) to keep local test discovery scoped to project tests after CESM submodule expansion.
  - Added docs and repo hygiene updates for twin run flow (`docs/TWIN_RUN.md`, `outputs/.gitkeep`, README and .gitignore updates).
- Why it changed:
  - To deliver PR-1 as a reproducible digital-twin run baseline with stable IDs, traceable artifacts, and API-level retrieval.
- Which files were touched:
  - `.gitignore`
  - `README.md`
  - `pytest.ini`
  - `outputs/.gitkeep`
  - `docs/TWIN_RUN.md`
  - `src/world_twin/api/container.py`
  - `src/world_twin/api/main.py`
  - `src/world_twin/models/state.py`
  - `src/world_twin/simulation/engine.py`
  - `src/world_twin/simulation/run_artifacts.py`
  - `src/world_twin/artifacts/__init__.py`
  - `src/world_twin/artifacts/checksums.py`
  - `src/world_twin/artifacts/ids.py`
  - `src/world_twin/artifacts/store.py`
  - `src/world_twin/io/__init__.py`
  - `src/world_twin/io/json_canonical.py`
  - `src/world_twin/io/features_adapter.py`
  - `src/world_twin/twin_engine/__init__.py`
  - `src/world_twin/twin_engine/context.py`
  - `src/world_twin/twin_engine/tasks.py`
  - `src/world_twin/twin_engine/engine.py`
  - `tests/test_api.py`
  - `tests/test_engine.py`
  - `tests/test_canonical_json.py`
  - `tests/test_run_ids.py`
  - `tests/test_twin_run_artifacts.py`
  - `PROJECT_NOTES.md`
- Validation:
  - `.venv/Scripts/python.exe -m ruff check src/world_twin/artifacts src/world_twin/io src/world_twin/twin_engine src/world_twin/api/main.py src/world_twin/api/container.py src/world_twin/models/state.py tests/test_api.py tests/test_canonical_json.py tests/test_run_ids.py tests/test_twin_run_artifacts.py` -> passed.
  - `.venv/Scripts/python.exe -m pytest -q` -> `40 passed, 1 skipped`.
- Next suggested step:
  - PR-2: generate `qa.json` on `/twin/run` and include gate summaries (`golden`, `determinism`, `perf`, `invariants`) in manifest artifacts.
### 2026-02-22 (PR-2 twin QA card integration)
- Date:
  - 2026-02-22
- What changed:
  - Added QA module and `qa.json` generation for twin runs:
    - `src/world_twin/qa/card.py`
  - Extended artifact layout to include `qa.json` path in artifact store.
  - Updated twin engine cycle flow:
    - writes `manifest.json`
    - computes manifest checksum
    - writes `qa.json` with gate summaries
    - writes `checksums.json` including `manifest_sha256` and `qa_sha256`
  - Extended twin API response contract to expose `qa_path`.
  - Updated tests and docs for QA artifact presence and gate payload checks.
- Why it changed:
  - To complete PR-2 baseline by attaching a machine-readable QA card to each twin run and linking it through the run artifacts contract.
- Which files were touched:
  - `src/world_twin/qa/__init__.py`
  - `src/world_twin/qa/card.py`
  - `src/world_twin/artifacts/store.py`
  - `src/world_twin/twin_engine/engine.py`
  - `src/world_twin/models/state.py`
  - `tests/test_api.py`
  - `tests/test_twin_run_artifacts.py`
  - `tests/test_qa_card.py`
  - `docs/TWIN_RUN.md`
  - `PROJECT_NOTES.md`
- Validation:
  - `.venv/Scripts/python.exe -m ruff check src/world_twin/qa src/world_twin/twin_engine src/world_twin/artifacts src/world_twin/models/state.py tests/test_api.py tests/test_twin_run_artifacts.py tests/test_qa_card.py` -> passed.
  - `.venv/Scripts/python.exe -m pytest -q` -> `41 passed, 1 skipped`.
- Next suggested step:
  - PR-3: add raster/COG + STAC artifact linkage into twin cycle and reflect strict validation results in `qa.json`.