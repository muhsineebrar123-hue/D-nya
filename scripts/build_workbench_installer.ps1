Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

param(
  [string]$PythonExe = ".\.venv\Scripts\python.exe",
  [switch]$OneDir
)

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Push-Location $repoRoot

try {
  if (-not (Test-Path $PythonExe)) {
    throw "Python executable not found: $PythonExe"
  }

  & $PythonExe -m pip install -U pyinstaller

  $modeArg = if ($OneDir) { "--onedir" } else { "--onefile" }
  & $PythonExe -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    $modeArg `
    --name "BioTwinWorkbench" `
    --paths "src" `
    "src/workbench/main.py"

  Write-Host "Build completed. Binary output is under dist/BioTwinWorkbench*"
}
finally {
  Pop-Location
}
