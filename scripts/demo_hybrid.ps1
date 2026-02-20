Param(
    [string]$PythonExe = "",
    [string]$ApiRoot = "http://127.0.0.1:8000",
    [switch]$SkipLiveIngest
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

Write-Host "[demo-hybrid] running offline baseline package"
$packagePath = & (Join-Path $ProjectRoot "scripts/demo_offline.ps1") -PythonExe $PythonExe | Select-Object -Last 1

if (-not (Test-Path $packagePath)) {
    throw "Offline package not found: $packagePath"
}

$liveStatusPath = Join-Path $packagePath "live_ingest_status.json"
$liveResultPath = Join-Path $packagePath "live_ingest_result.json"

if ($SkipLiveIngest) {
    $status = @{
        attempted = $false
        success = $false
        reason = "skip flag"
        api_root = $ApiRoot
    }
    $status | ConvertTo-Json -Depth 10 | Out-File -FilePath $liveStatusPath -Encoding utf8
    Write-Host "[demo-hybrid] live ingest skipped"
    Write-Output $packagePath
    exit 0
}

Write-Host "[demo-hybrid] attempting live ingest against $ApiRoot"
$ingestPayloadPath = Join-Path $ProjectRoot "examples/ingest_request.json"
$body = Get-Content -Raw -Encoding utf8 $ingestPayloadPath

try {
    $response = Invoke-RestMethod `
        -Uri ($ApiRoot.TrimEnd("/") + "/data/ingest") `
        -Method Post `
        -ContentType "application/json" `
        -Body $body `
        -TimeoutSec 120

    $response | ConvertTo-Json -Depth 20 | Out-File -FilePath $liveResultPath -Encoding utf8
    $status = @{
        attempted = $true
        success = $true
        api_root = $ApiRoot
        response_file = "live_ingest_result.json"
    }
    $status | ConvertTo-Json -Depth 10 | Out-File -FilePath $liveStatusPath -Encoding utf8
    Write-Host "[demo-hybrid] live ingest succeeded"
}
catch {
    $status = @{
        attempted = $true
        success = $false
        api_root = $ApiRoot
        error = $_.Exception.Message
        fallback = "offline package remains valid"
    }
    $status | ConvertTo-Json -Depth 10 | Out-File -FilePath $liveStatusPath -Encoding utf8
    Write-Warning "[demo-hybrid] live ingest failed, offline fallback preserved: $($_.Exception.Message)"
}

Write-Output $packagePath
