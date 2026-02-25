Param(
    [ValidateSet("quick", "full")]
    [string]$Profile = "quick",
    [string]$PythonExe = "",
    [string]$OutputRoot = "",
    [switch]$SkipBrowserSmoke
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

if ([string]::IsNullOrWhiteSpace($OutputRoot)) {
    $stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
    $OutputRoot = Join-Path $ProjectRoot ("artifacts/release_gate/" + $stamp)
}

$LogsRoot = Join-Path $OutputRoot "logs"
New-Item -ItemType Directory -Force -Path $LogsRoot | Out-Null

$steps = New-Object System.Collections.Generic.List[object]
$overallSuccess = $true

function Invoke-GateStep {
    Param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$CommandText,
        [Parameter(Mandatory = $true)][scriptblock]$Runner
    )

    $safeName = ($Name -replace "[^a-zA-Z0-9._-]", "_")
    $logPath = Join-Path $LogsRoot ($safeName + ".log")
    $started = Get-Date
    $exitCode = 1
    $success = $false
    $errorText = ""

    Write-Host "[release-gate][$Profile] $Name"
    Write-Host "  -> $CommandText"
    $global:LASTEXITCODE = 0
    try {
        $captured = & $Runner *>&1
        if ($captured) {
            $captured | Tee-Object -FilePath $logPath | Out-Null
        } else {
            "" | Out-File -FilePath $logPath -Encoding utf8
        }
        if ($null -eq $LASTEXITCODE) {
            $exitCode = 0
        } else {
            $exitCode = [int]$LASTEXITCODE
        }
        $success = ($exitCode -eq 0)
    }
    catch {
        $errorText = $_.Exception.Message
        $_ | Out-File -FilePath $logPath -Append -Encoding utf8
        $exitCode = 1
        $success = $false
    }

    $durationSec = [math]::Round(((Get-Date) - $started).TotalSeconds, 3)
    $stepRecord = @{
        name = $Name
        command = $CommandText
        success = $success
        exit_code = $exitCode
        duration_sec = $durationSec
        log_file = $logPath
    }
    if (-not [string]::IsNullOrWhiteSpace($errorText)) {
        $stepRecord["error"] = $errorText
    }

    if ($success) {
        Write-Host "  OK ($durationSec s)"
    } else {
        Write-Host "  FAIL ($durationSec s)"
    }

    return $stepRecord
}

function Add-StepResult {
    Param([hashtable]$Step)
    $steps.Add($Step) | Out-Null
    if (-not $Step.success) {
        $script:overallSuccess = $false
    }
}

$startedAt = (Get-Date).ToUniversalTime().ToString("o")

Add-StepResult (Invoke-GateStep `
    -Name "ruff" `
    -CommandText "$PythonExe -m ruff check src tests scripts tools" `
    -Runner { & $PythonExe -m ruff check src tests scripts tools })

Add-StepResult (Invoke-GateStep `
    -Name "contracts" `
    -CommandText "$PythonExe scripts/validate_contracts.py" `
    -Runner { & $PythonExe (Join-Path $ProjectRoot "scripts/validate_contracts.py") })

Add-StepResult (Invoke-GateStep `
    -Name "pytest-core" `
    -CommandText "$PythonExe -m pytest -q tests/test_api.py tests/test_workbench_algorithms.py tests/test_workbench_job_lifecycle.py tests/test_frontend_smoke.py" `
    -Runner {
        & $PythonExe -m pytest -q `
            tests/test_api.py `
            tests/test_workbench_algorithms.py `
            tests/test_workbench_job_lifecycle.py `
            tests/test_frontend_smoke.py
    })

if ($Profile -eq "full") {
    Add-StepResult (Invoke-GateStep `
        -Name "fixture-pipeline" `
        -CommandText "scripts/test_fixture_pipeline.ps1 -PythonExe $PythonExe" `
        -Runner { & (Join-Path $ProjectRoot "scripts/test_fixture_pipeline.ps1") -PythonExe $PythonExe })

    Add-StepResult (Invoke-GateStep `
        -Name "golden" `
        -CommandText "scripts/test_golden.ps1 -PythonExe $PythonExe" `
        -Runner { & (Join-Path $ProjectRoot "scripts/test_golden.ps1") -PythonExe $PythonExe })

    Add-StepResult (Invoke-GateStep `
        -Name "determinism-and-perf" `
        -CommandText "$PythonExe -m pytest -q tests/test_determinism.py tests/test_determinism_sim.py tests/test_performance_budget.py" `
        -Runner {
            & $PythonExe -m pytest -q `
                tests/test_determinism.py `
                tests/test_determinism_sim.py `
                tests/test_performance_budget.py
        })

    if (-not $SkipBrowserSmoke) {
        Add-StepResult (Invoke-GateStep `
            -Name "browser-smoke" `
            -CommandText "scripts/run_browser_smoke.ps1" `
            -Runner { & (Join-Path $ProjectRoot "scripts/run_browser_smoke.ps1") })
    }

    Add-StepResult (Invoke-GateStep `
        -Name "demo-offline-package" `
        -CommandText "scripts/demo_offline.ps1 -PythonExe $PythonExe -OutputRoot <release output>/demo_offline_package" `
        -Runner {
            $demoOut = Join-Path $OutputRoot "demo_offline_package"
            & (Join-Path $ProjectRoot "scripts/demo_offline.ps1") -PythonExe $PythonExe -OutputRoot $demoOut
        })
}

$finishedAt = (Get-Date).ToUniversalTime().ToString("o")
$failedSteps = @($steps | Where-Object { -not $_.success } | ForEach-Object { $_.name })
$report = @{
    generated_at_utc = $finishedAt
    started_at_utc = $startedAt
    profile = $Profile
    python_exe = $PythonExe
    output_root = $OutputRoot
    overall_success = $overallSuccess
    failed_steps = $failedSteps
    step_count = $steps.Count
    steps = $steps
    suggested_next_step = if ($overallSuccess) {
        "Go for packaging/demo rehearsal and branch freeze."
    } else {
        "Open logs under output_root/logs and fix failing steps before release candidate."
    }
}

$jsonReportPath = Join-Path $OutputRoot "release_gate_report.json"
$report | ConvertTo-Json -Depth 10 | Out-File -FilePath $jsonReportPath -Encoding utf8

$markdown = @(
    "# Release Gate Report"
    ""
    "- generated_at_utc: $($report.generated_at_utc)"
    "- profile: $($report.profile)"
    "- overall_success: $($report.overall_success)"
    "- failed_steps: $([string]::Join(', ', $failedSteps))"
    ""
    "## Steps"
)
foreach ($step in $steps) {
    $markdown += "- $($step.name): success=$($step.success), exit=$($step.exit_code), duration_sec=$($step.duration_sec), log=$($step.log_file)"
}
$markdown += ""
$markdown += "## Next"
$markdown += "- $($report.suggested_next_step)"

$mdReportPath = Join-Path $OutputRoot "release_gate_report.md"
$markdown | Out-File -FilePath $mdReportPath -Encoding utf8

Write-Host "[release-gate] report: $jsonReportPath"
Write-Host "[release-gate] markdown: $mdReportPath"

if (-not $overallSuccess) {
    throw "Release gate failed. Inspect logs under: $LogsRoot"
}

Write-Output $OutputRoot
