# Two-Person Collaboration Guide (Two PCs)

This guide is the project-default workflow when two people work in parallel.

## 1) Model
- Each person works on a separate branch from `main`.
- No direct push to `main`.
- Every change lands via Pull Request.
- Before opening PR: sync with latest `origin/main`.

## 2) Role split (recommended)
- Person A (model core):
  - `src/world_twin/simulation/**`
  - `src/world_twin/models/**`
  - spread/evolution/migration algorithms
- Person B (operator experience):
  - `src/workbench/**`
  - `frontend/**`
  - UI/visualization and tooling
- Shared hot files (`src/world_twin/api/main.py`, `src/world_twin/models/state.py`, `src/workbench/main.py`):
  - touch only with explicit coordination in the same day.

## 3) Why same-file edits are risky
- Merge conflict:
  - both edits hit same lines; merge blocks until manual conflict resolution.
- Silent logic conflict:
  - merge succeeds but assumptions diverge; behavior regresses later.
- Typical hotspots in this repo:
  - `src/workbench/main.py`
  - `src/world_twin/models/state.py`
  - `src/world_twin/api/main.py`

## 4) Daily command routine
- Start feature branch:
```powershell
.\scripts\team_start_feature.ps1 -BranchName "feat/your-topic"
```
- Sync current branch with `main` before PR:
```powershell
.\scripts\team_sync_with_main.ps1
```
- Optional merge-based sync (instead of rebase):
```powershell
.\scripts\team_sync_with_main.ps1 -UseMerge
```

## 5) PR quality gate
- Required before merge:
  - CI green on `.github/workflows/ci.yml`
  - reviewer approval
  - `PROJECT_NOTES.md` session entry present
- PR template enforces checklist:
  - `.github/PULL_REQUEST_TEMPLATE.md`

## 6) Project notes conflict policy
- `PROJECT_NOTES.md` is mandatory and frequently appended by both people.
- `.gitattributes` sets:
  - `PROJECT_NOTES.md merge=union`
- This reduces append/append conflict frequency, but both people still must review final merged note.

## 7) GitHub repository settings (manual, one time)
- Enable branch protection on `main`:
  - Require pull request before merging
  - Require status checks to pass (select `ci`)
  - Require at least 1 approval
  - Include administrators (recommended)
- Plan note:
  - GitHub Free on private repos may return `403` for branch-protection API.
  - In that case, make the repo public or upgrade to GitHub Pro/Team.

CLI shortcut (after `gh auth login`):
```powershell
.\scripts\set_main_branch_protection.ps1
```

Dry-run payload preview:
```powershell
.\scripts\set_main_branch_protection.ps1 -DryRun
```

## 8) Hourly snapshot policy
- Workflow file:
  - `.github/workflows/hourly-snapshot.yml`
- Behavior:
  - Runs hourly (`0 * * * *`) and on manual trigger.
  - Stores snapshot artifact with:
    - `meta.txt`
    - `last_commit.txt`
    - `repo_<sha>.tar.gz`
- Note:
  - GitHub scheduled workflows are best-effort; execution can drift slightly from exact hour under platform load.
