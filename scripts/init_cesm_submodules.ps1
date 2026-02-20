Param(
    [string]$CesmRoot = "external/cesm",
    [string]$ListFile = "docs/cesm_submodules_manual.txt",
    [switch]$ListOnly,
    [switch]$RewriteSshToHttps,
    [switch]$DepthOne
)

$ErrorActionPreference = "Stop"

function Assert-GitRepo {
    param([string]$Path)
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        throw "git not found in PATH."
    }
    git -C $Path rev-parse --is-inside-work-tree *> $null
    if ($LASTEXITCODE -ne 0) {
        throw "Not a git repository: $Path"
    }
}

function Load-Entries {
    param([string]$Path)
    if (-not (Test-Path $Path)) {
        throw "List file not found: $Path"
    }
    return Get-Content $Path | Where-Object {
        -not [string]::IsNullOrWhiteSpace($_) -and -not $_.Trim().StartsWith("#")
    } | ForEach-Object { $_.Trim() }
}

function Rewrite-SshUrls {
    param([string]$RepoPath)
    $lines = git -C $RepoPath config -f .gitmodules --get-regexp "^submodule\\..*\\.url$"
    foreach ($line in $lines) {
        $parts = $line -split "\s+", 2
        if ($parts.Count -ne 2) {
            continue
        }
        $key = $parts[0]
        $url = $parts[1]
        if ($url -match "^git@github\\.com:(.+)$") {
            $suffix = $Matches[1]
            $https = "https://github.com/$suffix"
            Write-Host "[cesm-submodule] rewrite $url -> $https"
            git -C $RepoPath config -f .gitmodules $key $https | Out-Null
        }
    }
    git -C $RepoPath submodule sync --recursive | Out-Null
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$resolvedCesmRoot = Join-Path $projectRoot $CesmRoot
$resolvedListFile = Join-Path $projectRoot $ListFile

if (-not (Test-Path $resolvedCesmRoot)) {
    throw "CESM directory not found: $resolvedCesmRoot"
}

Assert-GitRepo -Path $resolvedCesmRoot
$entries = Load-Entries -Path $resolvedListFile

Write-Host "[cesm-submodule] list file: $resolvedListFile"
Write-Host "[cesm-submodule] module count: $($entries.Count)"

if ($ListOnly) {
    $entries | ForEach-Object { Write-Host $_ }
    exit 0
}

if ($RewriteSshToHttps) {
    Write-Host "[cesm-submodule] rewriting git@github.com URLs to https"
    Rewrite-SshUrls -RepoPath $resolvedCesmRoot
}

foreach ($entry in $entries) {
    Write-Host "[cesm-submodule] init: $entry"
    if ($DepthOne) {
        git -C $resolvedCesmRoot submodule update --init --depth 1 -- $entry
    } else {
        git -C $resolvedCesmRoot submodule update --init -- $entry
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to initialize submodule: $entry"
    }
}

Write-Host "[cesm-submodule] done"
