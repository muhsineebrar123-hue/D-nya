param(
  [string]$PythonExe = ".\.venv\Scripts\python.exe",
  [int]$ApiPort = 8000,
  [switch]$SkipApi
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Push-Location $repoRoot

$apiProcess = $null
try {
  if (-not (Test-Path $PythonExe)) {
    throw "Python executable not found: $PythonExe"
  }

  $env:PYTHONPATH = (Join-Path $repoRoot "src")
  $env:BIOTWIN_API_BASE = "http://127.0.0.1:$ApiPort"

  if (-not $SkipApi) {
    $apiProcess = Start-Process -FilePath $PythonExe -ArgumentList @(
      "-m", "uvicorn", "world_twin.api.main:app", "--host", "127.0.0.1", "--port", "$ApiPort"
    ) -PassThru
    Start-Sleep -Seconds 2
  }

  & $PythonExe -m workbench.main
}
finally {
  if ($null -ne $apiProcess -and -not $apiProcess.HasExited) {
    Stop-Process -Id $apiProcess.Id -Force
  }
  Pop-Location
}
