Param(
    [string]$PythonExe = "",
    [string]$OutputRoot = ""
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    if (Test-Path (Join-Path $ProjectRoot ".venv/Scripts/python.exe")) {
        $PythonExe = Join-Path $ProjectRoot ".venv/Scripts/python.exe"
    } else {
        $PythonExe = "python"
    }
}

if ([string]::IsNullOrWhiteSpace($OutputRoot)) {
    $stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
    $OutputRoot = Join-Path $ProjectRoot ("artifacts/demo_package/" + $stamp)
}

Write-Host "[demo-offline] running fixture pipeline"
& (Join-Path $ProjectRoot "scripts/test_fixture_pipeline.ps1") -PythonExe $PythonExe

Write-Host "[demo-offline] running golden suite"
& (Join-Path $ProjectRoot "scripts/test_golden.ps1") -PythonExe $PythonExe

$fixtureSource = Join-Path $ProjectRoot "artifacts/fixture_runs/fixture-run-001"
$goldenSource = Join-Path $ProjectRoot "artifacts/golden_runs"

if (-not (Test-Path $fixtureSource)) {
    throw "Fixture output not found: $fixtureSource"
}
if (-not (Test-Path $goldenSource)) {
    throw "Golden output not found: $goldenSource"
}

$fixtureManifest = Join-Path $fixtureSource "manifest.json"
if (-not (Test-Path $fixtureManifest)) {
    throw "Fixture manifest not found: $fixtureManifest"
}

Write-Host "[demo-offline] generating fixture run report"
& $PythonExe (Join-Path $ProjectRoot "scripts/generate_run_report.py") --manifest $fixtureManifest
if ($LASTEXITCODE -ne 0) {
    throw "generate_run_report failed for fixture manifest"
}

New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null
Copy-Item -Recurse -Force $fixtureSource (Join-Path $OutputRoot "fixture_run")
Copy-Item -Recurse -Force $goldenSource (Join-Path $OutputRoot "golden_runs")

$summary = @{
    created_at_utc = (Get-Date).ToUniversalTime().ToString("o")
    mode = "offline"
    fixture_run_id = "fixture-run-001"
    contents = @(
        "fixture_run/manifest.json",
        "fixture_run/reports/run_report.json",
        "fixture_run/reports/run_report.md",
        "fixture_run/stac",
        "fixture_run/rasters",
        "golden_runs/*/metrics.json"
    )
}
$summary | ConvertTo-Json -Depth 10 | Out-File -FilePath (Join-Path $OutputRoot "summary.json") -Encoding utf8

Write-Host "[demo-offline] package created: $OutputRoot"
Write-Output $OutputRoot
