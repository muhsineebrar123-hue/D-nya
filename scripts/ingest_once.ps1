Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
  python -m venv .venv
}

& .\.venv\Scripts\python -m pip install -r requirements.txt
Start-Process -FilePath .\.venv\Scripts\python.exe -ArgumentList "-m uvicorn world_twin.api.main:app --port 8000" -WindowStyle Hidden
Start-Sleep -Seconds 2

curl.exe -s -X POST http://localhost:8000/data/ingest `
  -H "Content-Type: application/json" `
  --data-binary "@examples/ingest_request.json"
