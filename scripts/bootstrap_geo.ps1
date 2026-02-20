Param(
    [string]$PythonExe = "",
    [switch]$InstallCore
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

if ($InstallCore) {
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

Write-Host "[bootstrap-geo] validating imports"
& $PythonExe -c "import rasterio, rio_cogeo; print('rasterio', rasterio.__version__); print('rio_cogeo', rio_cogeo.__version__)"
if ($LASTEXITCODE -ne 0) {
    throw "geo dependency import check failed"
}

Write-Host "OK: bootstrap_geo.ps1"
