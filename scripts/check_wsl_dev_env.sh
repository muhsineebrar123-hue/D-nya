#!/usr/bin/env bash
set -euo pipefail

echo "[check-wsl-dev] git"
git --version

echo "[check-wsl-dev] ripgrep"
rg --version | head -n 1

echo "[check-wsl-dev] fd/fdfind"
if command -v fd >/dev/null 2>&1; then
  fd --version
else
  fdfind --version
fi

echo "[check-wsl-dev] jq"
jq --version

echo "[check-wsl-dev] python"
python3 --version

echo "[check-wsl-dev] codex"
codex --version
