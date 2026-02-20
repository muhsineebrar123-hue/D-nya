Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
  python -m venv .venv
}

& .\.venv\Scripts\python -m pip install -U pip
& .\.venv\Scripts\python -m pip install -e .
& .\.venv\Scripts\python -m uvicorn world_twin.api.main:app --reload --port 8000

