Param(
    [string]$PythonExe = "",
    [switch]$InstallCore,
    [switch]$SkipCore,
    [switch]$SkipFixture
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

$env:PIP_DEFAULT_TIMEOUT = "120"
$env:PIP_RETRIES = "10"

Write-Host "[bootstrap-geo] using python: $PythonExe"

$ShouldInstallCore = $InstallCore -or -not $SkipCore
if ($ShouldInstallCore) {
    Write-Host "[bootstrap-geo] installing core/dev dependencies"
    & $PythonExe -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed" }
    & $PythonExe -m pip install -r (Join-Path $ProjectRoot "requirements-dev.txt")
    if ($LASTEXITCODE -ne 0) { throw "requirements-dev installation failed" }
    & $PythonExe -m pip install -e (Join-Path $ProjectRoot ".") --no-deps
    if ($LASTEXITCODE -ne 0) { throw "editable install failed" }
}

Write-Host "[bootstrap-geo] installing geo profile with binary-only wheels"
& $PythonExe -m pip install --only-binary=:all: --upgrade --force-reinstall -r (Join-Path $ProjectRoot "requirements-geo.txt")
if ($LASTEXITCODE -ne 0) {
    throw "geo dependency install failed (binary-only)"
}

Write-Host "[bootstrap-geo] validating geo profile"
& $PythonExe (Join-Path $ProjectRoot "tools/check_geo_deps.py") --require-rio-cogeo --context bootstrap-geo
if ($LASTEXITCODE -ne 0) {
    throw "geo dependency import check failed"
}

if (-not $SkipFixture) {
    Write-Host "[bootstrap-geo] running strict fixture pipeline"
    & (Join-Path $ProjectRoot "scripts/test_fixture_pipeline.ps1") -PythonExe $PythonExe
    if ($LASTEXITCODE -ne 0) {
        throw "fixture pipeline failed after geo bootstrap"
    }
}

Write-Host "OK: bootstrap_geo.ps1"
