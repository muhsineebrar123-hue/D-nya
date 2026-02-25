param(
  [Parameter(Mandatory = $true)]
  [string]$BranchName,
  [string]$BaseBranch = "main",
  [switch]$NoRemote
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Assert-CleanTree {
  $dirty = git status --porcelain
  if ($dirty) {
    throw "Working tree is not clean. Commit or stash changes before starting a new feature branch."
  }
}

Push-Location (Resolve-Path (Join-Path $PSScriptRoot ".."))
try {
  Assert-CleanTree
  if (-not $NoRemote) {
    git fetch origin
  }

  git checkout $BaseBranch
  if (-not $NoRemote) {
    git pull --ff-only origin $BaseBranch
  }

  git checkout -b $BranchName
  Write-Host "[ok] Branch created: $BranchName (base=$BaseBranch)"
}
finally {
  Pop-Location
}

