# Agent Rules For This Repository

This file is a persistent instruction set for any future session.

## Mandatory routine before finishing any task
1. Update `PROJECT_NOTES.md`.
2. Add a new entry to the "Session Log" section with:
   - Date (YYYY-MM-DD)
   - What changed
   - Why it changed
   - Which files were touched
   - Next suggested step
3. Keep folder structure stable. Do not rename core folders unless explicitly requested.

## Message to the next reader/agent
- Read `PROJECT_NOTES.md` first.
- Preserve structure and naming.
- Extend existing modules instead of creating duplicate alternatives.
- If you add a new module, document it in `PROJECT_NOTES.md` immediately.

## Core folders that must remain stable
- `src/world_twin/api`
- `src/world_twin/simulation`
- `src/world_twin/models`
- `src/world_twin/data_pipeline`
- `frontend`
- `docs`
- `examples`
- `scripts`

