#!/usr/bin/env bash
set -euo pipefail

if ! command -v apt >/dev/null 2>&1; then
  echo "[setup-wsl-dev] This script expects Ubuntu/Debian (apt not found)."
  exit 1
fi

echo "[setup-wsl-dev] Installing base dev tools"
sudo apt update
sudo apt install -y git curl ripgrep fd-find fzf jq make python3 python3-pip

if ! grep -q "alias fd=fdfind" "$HOME/.bashrc" 2>/dev/null; then
  echo "alias fd=fdfind" >> "$HOME/.bashrc"
fi

if [ ! -d "$HOME/.nvm" ]; then
  echo "[setup-wsl-dev] Installing nvm"
  curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/master/install.sh | bash
fi

export NVM_DIR="$HOME/.nvm"
# shellcheck source=/dev/null
[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"

echo "[setup-wsl-dev] Installing Node.js LTS"
nvm install --lts
nvm use --lts

echo "[setup-wsl-dev] Installing Codex CLI"
npm i -g @openai/codex

mkdir -p "$HOME/.codex"
cat > "$HOME/.codex/config.toml" <<'EOF'
sandbox_mode = "workspace-write"
approval_policy = "on-request"
EOF

echo "[setup-wsl-dev] OK"
echo "Versions:"
git --version
rg --version | head -n 1
if command -v fd >/dev/null 2>&1; then
  fd --version
else
  fdfind --version
fi
jq --version
python3 --version
pip3 --version | head -n 1
node --version
npm --version
codex --version
