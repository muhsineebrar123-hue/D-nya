Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
  python -m venv .venv
}

& .\.venv\Scripts\python -m pip install -r requirements-dev.txt
& .\.venv\Scripts\python -m playwright install chromium

$env:PYTHONPATH = "src"
$env:RUN_BROWSER_SMOKE = "1"
& .\.venv\Scripts\python -m pytest -q tests/test_frontend_browser_smoke.py
