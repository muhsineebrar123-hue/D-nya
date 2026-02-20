Param(
    [string]$PythonExe = ""
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$RunId = "fixture-run-001"
$OutRoot = Join-Path $ProjectRoot "artifacts/fixture_runs"
$RunDir = Join-Path $OutRoot $RunId

if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    if (Test-Path (Join-Path $ProjectRoot ".venv/Scripts/python.exe")) {
        $PythonExe = Join-Path $ProjectRoot ".venv/Scripts/python.exe"
    } else {
        $PythonExe = "python"
    }
}

Write-Host "[fixture] checking geo dependencies"
& $PythonExe (Join-Path $ProjectRoot "tools/check_geo_deps.py") --require-rio-cogeo --context fixture-pipeline
if ($LASTEXITCODE -ne 0) {
    throw "Missing geo profile dependencies. Install with: .\scripts\bootstrap_geo.ps1 or pip install --only-binary=:all: --upgrade --force-reinstall -r requirements-geo.txt"
}

if (Test-Path $OutRoot) {
    Remove-Item -Recurse -Force $OutRoot
}
New-Item -ItemType Directory -Force -Path $OutRoot | Out-Null

Write-Host "[fixture] generating strict manifest + STAC + COG"
& $PythonExe (Join-Path $ProjectRoot "scripts/generate_run_manifest.py") `
    --run-id $RunId `
    --raw-root (Join-Path $ProjectRoot "tests/fixtures/raw") `
    --processed-root (Join-Path $ProjectRoot "tests/fixtures/processed") `
    --runs-root $OutRoot `
    --scenario-spec (Join-Path $ProjectRoot "examples/scenario_spec.json") `
    --intervention-catalog (Join-Path $ProjectRoot "examples/intervention_catalog.json") `
    --strict-cog
if ($LASTEXITCODE -ne 0) {
    throw "generate_run_manifest failed for fixture run"
}

Write-Host "[fixture] validating STAC and COG outputs"
& $PythonExe (Join-Path $ProjectRoot "tools/validate_stac.py") $RunDir --require-files --strict-deps
if ($LASTEXITCODE -ne 0) {
    throw "validate_stac failed for fixture run"
}
& $PythonExe (Join-Path $ProjectRoot "tools/validate_cog.py") $RunDir --require-files --strict
if ($LASTEXITCODE -ne 0) {
    throw "validate_cog failed for fixture run"
}

Write-Host "[fixture] asserting manifest output arrays"
& $PythonExe (Join-Path $ProjectRoot "tools/assert_manifest_outputs.py") `
    --manifest (Join-Path $RunDir "manifest.json") `
    --min-stac-items 1 `
    --min-rasters 1
if ($LASTEXITCODE -ne 0) {
    throw "manifest output assertion failed for fixture run"
}

Write-Host "OK: test_fixture_pipeline.ps1"
