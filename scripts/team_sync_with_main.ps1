param(
  [string]$BaseBranch = "main",
  [switch]$UseMerge
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Assert-CleanTree {
  $dirty = git status --porcelain
  if ($dirty) {
    throw "Working tree is not clean. Commit or stash changes before syncing with main."
  }
}

Push-Location (Resolve-Path (Join-Path $PSScriptRoot ".."))
try {
  Assert-CleanTree
  git fetch origin

  if ($UseMerge) {
    git merge --no-edit "origin/$BaseBranch"
    Write-Host "[ok] Synced current branch via merge from origin/$BaseBranch"
  }
  else {
    git rebase "origin/$BaseBranch"
    Write-Host "[ok] Synced current branch via rebase on origin/$BaseBranch"
  }
}
finally {
  Pop-Location
}

