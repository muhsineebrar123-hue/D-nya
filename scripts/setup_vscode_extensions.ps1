Param(
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$extensions = @(
    "ms-vscode-remote.remote-wsl",
    "openai.codex",
    "usernamehw.errorlens",
    "eamodio.gitlens",
    "hbenl.vscode-test-explorer",
    "streetsidesoftware.code-spell-checker",
    "streetsidesoftware.code-spell-checker-turkish",
    "ms-python.python",
    "ms-python.vscode-pylance",
    "charliermarsh.ruff",
    "dbaeumer.vscode-eslint",
    "esbenp.prettier-vscode"
)

$codeCmd = Get-Command code -ErrorAction SilentlyContinue
if (-not $codeCmd) {
    throw "VS Code 'code' command not found. Enable Shell Command: Install 'code' command in PATH."
}

$installed = @{}
if (-not $Force) {
    foreach ($ext in (& code --list-extensions)) {
        $installed[$ext.Trim()] = $true
    }
}

foreach ($ext in $extensions) {
    if (-not $Force -and $installed.ContainsKey($ext)) {
        Write-Host "[extensions] already installed: $ext"
        continue
    }
    Write-Host "[extensions] installing: $ext"
    & code --install-extension $ext
    if ($LASTEXITCODE -ne 0) {
        throw "failed to install extension: $ext"
    }
}

Write-Host "OK: setup_vscode_extensions.ps1"
