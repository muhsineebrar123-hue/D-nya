param(
  [string]$Repo = "",
  [string]$Branch = "main",
  [int]$RequiredApprovals = 1,
  [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Resolve-RepoFromOrigin {
  $remote = git remote get-url origin
  if (-not $remote) {
    throw "origin remote not found."
  }

  # Supports:
  # - https://github.com/owner/repo.git
  # - git@github.com:owner/repo.git
  # - ssh://git@github.com/owner/repo.git
  $normalized = $remote
  $normalized = $normalized -replace "^git@github.com:", "https://github.com/"
  $normalized = $normalized -replace "^ssh://git@github.com/", "https://github.com/"
  $normalized = $normalized -replace "\.git$", ""

  if ($normalized -notmatch "^https://github\.com/([^/]+)/([^/]+)$") {
    throw "Could not parse GitHub owner/repo from origin: $remote"
  }
  return "$($matches[1])/$($matches[2])"
}

function Assert-GhReady {
  $null = (Get-Command gh -ErrorAction Stop)
  try {
    gh auth status | Out-Null
  }
  catch {
    throw "GitHub CLI is not authenticated. Run: gh auth login"
  }
}

Push-Location (Resolve-Path (Join-Path $PSScriptRoot ".."))
try {
  Assert-GhReady

  $targetRepo = $Repo
  if (-not $targetRepo.Trim()) {
    $targetRepo = Resolve-RepoFromOrigin
  }

  if ($RequiredApprovals -lt 1) {
    throw "RequiredApprovals must be >= 1."
  }

  $payload = @{
    required_status_checks = @{
      strict = $true
      contexts = @("ci")
    }
    enforce_admins = $true
    required_pull_request_reviews = @{
      dismiss_stale_reviews = $true
      require_code_owner_reviews = $false
      required_approving_review_count = $RequiredApprovals
      require_last_push_approval = $false
    }
    restrictions = $null
    required_linear_history = $true
    allow_force_pushes = $false
    allow_deletions = $false
    block_creations = $false
    required_conversation_resolution = $true
    lock_branch = $false
    allow_fork_syncing = $true
  }

  $json = $payload | ConvertTo-Json -Depth 10

  Write-Host "[info] Repo: $targetRepo"
  Write-Host "[info] Branch: $Branch"
  Write-Host "[info] Required approvals: $RequiredApprovals"

  if ($DryRun) {
    Write-Host "[dry-run] Payload:"
    Write-Host $json
    exit 0
  }

  $applyOutput = $json | gh api --method PUT "/repos/$targetRepo/branches/$Branch/protection" --input - 2>&1
  if ($LASTEXITCODE -ne 0) {
    $applyText = ($applyOutput | Out-String).Trim()
    if ($applyText -match "Upgrade to GitHub Pro or make this repository public") {
      throw (
        "Branch protection is unavailable for this repository plan. " +
        "Use GitHub Pro/Team for private repos or make the repository public."
      )
    }
    throw "Failed to apply branch protection: $applyText"
  }
  Write-Host "[ok] Branch protection updated for ${targetRepo}:$Branch"

  $verifyOutput = gh api "/repos/$targetRepo/branches/$Branch/protection" --jq '{
    required_status_checks: .required_status_checks.contexts,
    required_approvals: .required_pull_request_reviews.required_approving_review_count,
    enforce_admins: .enforce_admins.enabled
  }' 2>&1
  if ($LASTEXITCODE -ne 0) {
    $verifyText = ($verifyOutput | Out-String).Trim()
    throw "Branch protection verification failed: $verifyText"
  }
  Write-Output $verifyOutput
}
finally {
  Pop-Location
}
