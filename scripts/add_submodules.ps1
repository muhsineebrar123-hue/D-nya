param(
    [switch]$Core,
    [switch]$All,
    [switch]$Cesium,
    [switch]$MITgcm,
    [switch]$WRF,
    [switch]$WPS,
    [switch]$CESM,
    [switch]$Madingley
)

$ErrorActionPreference = "Stop"

function Ensure-Git {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        throw "git not found in PATH."
    }
    git rev-parse --is-inside-work-tree *> $null
    if ($LASTEXITCODE -ne 0) {
        throw "Current directory is not a git repository."
    }
}

function Add-Submodule {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [Parameter(Mandatory = $true)][string]$Path
    )
    if (Test-Path $Path) {
        Write-Host "Skip (exists): $Path"
        return
    }

    Write-Host "Adding submodule: $Url -> $Path"
    try {
        git submodule add --depth 1 $Url $Path | Out-Null
    }
    catch {
        git submodule add $Url $Path | Out-Null
    }
}

Ensure-Git

if (-not ($Core -or $All -or $Cesium -or $MITgcm -or $WRF -or $WPS -or $CESM -or $Madingley)) {
    $Core = $true
}

if ($Core) {
    $Cesium = $true
    $MITgcm = $true
    $WRF = $true
}

if ($All) {
    $Cesium = $true
    $MITgcm = $true
    $WRF = $true
    $WPS = $true
    $CESM = $true
    $Madingley = $true
}

New-Item -ItemType Directory -Force -Path "external" | Out-Null

if ($Cesium) { Add-Submodule -Url "https://github.com/CesiumGS/cesium.git" -Path "external/cesiumjs" }
if ($MITgcm) { Add-Submodule -Url "https://github.com/MITgcm/MITgcm.git" -Path "external/mitgcm" }
if ($WRF) { Add-Submodule -Url "https://github.com/wrf-model/WRF.git" -Path "external/wrf" }
if ($WPS) { Add-Submodule -Url "https://github.com/wrf-model/WPS.git" -Path "external/wps" }
if ($CESM) { Add-Submodule -Url "https://github.com/ESCOMP/CESM.git" -Path "external/cesm" }
if ($Madingley) { Add-Submodule -Url "https://github.com/Madingley/C-sharp-version-of-Madingley.git" -Path "external/madingley" }

Write-Host "Done. Next step:"
Write-Host "  git submodule update --init --recursive"

