Param(
    [string]$PythonExe = ""
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$GoldenScenarios = Join-Path $ProjectRoot "golden/scenarios"
$GoldenExpected = Join-Path $ProjectRoot "golden/expected"
$GoldenRuns = Join-Path $ProjectRoot "artifacts/golden_runs"
$ToleranceFile = Join-Path $ProjectRoot "golden/tolerances.json"

if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    if (Test-Path (Join-Path $ProjectRoot ".venv/Scripts/python.exe")) {
        $PythonExe = Join-Path $ProjectRoot ".venv/Scripts/python.exe"
    } else {
        $PythonExe = "python"
    }
}

if (Test-Path $GoldenRuns) {
    Remove-Item -Recurse -Force $GoldenRuns
}
New-Item -ItemType Directory -Force -Path $GoldenRuns | Out-Null

Write-Host "[golden] running scenarios..."
$scenarioFiles = Get-ChildItem -Path $GoldenScenarios -Filter "*.json" | Sort-Object Name
if ($scenarioFiles.Count -lt 8) {
    throw "Expected at least 8 golden scenarios, found $($scenarioFiles.Count)"
}
$scenarioFiles | ForEach-Object {
    $id = [System.IO.Path]::GetFileNameWithoutExtension($_.Name)
    $outdir = Join-Path $GoldenRuns $id
    New-Item -ItemType Directory -Force -Path $outdir | Out-Null
    $metrics = Join-Path $outdir "metrics.json"
    Write-Host "  - run $id"
    & $PythonExe (Join-Path $ProjectRoot "tools/run_golden.py") `
        --scenario $_.FullName `
        --out $outdir `
        --deterministic `
        --emit-metrics $metrics
    if ($LASTEXITCODE -ne 0) {
        throw "run_golden failed for $id"
    }
}

Write-Host "[golden] compare with expected..."
& $PythonExe (Join-Path $ProjectRoot "tools/compare_golden.py") `
    --runs $GoldenRuns `
    --expected $GoldenExpected `
    --tolerance "0.02" `
    --tolerances-file $ToleranceFile
if ($LASTEXITCODE -ne 0) {
    throw "compare_golden failed"
}

Write-Host "OK: test_golden.ps1"
