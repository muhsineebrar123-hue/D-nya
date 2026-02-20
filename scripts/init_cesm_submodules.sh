#!/usr/bin/env bash
set -euo pipefail

CESM_ROOT="external/cesm"
LIST_FILE="docs/cesm_submodules_manual.txt"
LIST_ONLY=0
REWRITE_SSH=0
DEPTH_ONE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --cesm-root) CESM_ROOT="$2"; shift;;
    --list-file) LIST_FILE="$2"; shift;;
    --list-only) LIST_ONLY=1;;
    --rewrite-ssh-to-https) REWRITE_SSH=1;;
    --depth-1) DEPTH_ONE=1;;
    -h|--help)
      cat <<'EOF'
Usage: bash scripts/init_cesm_submodules.sh [options]
  --list-only                Print module list and exit
  --rewrite-ssh-to-https     Rewrite git@github.com URLs in external/cesm/.gitmodules
  --depth-1                  Use depth-1 during submodule init
  --cesm-root <path>         CESM repository root (default: external/cesm)
  --list-file <path>         Module list file (default: docs/cesm_submodules_manual.txt)
EOF
      exit 0
      ;;
    *)
      echo "Unknown argument: $1"
      exit 1
      ;;
  esac
  shift
done

if ! command -v git >/dev/null 2>&1; then
  echo "git not found in PATH"
  exit 1
fi

if [[ ! -d "$CESM_ROOT" ]]; then
  echo "CESM directory not found: $CESM_ROOT"
  exit 1
fi

if [[ ! -f "$LIST_FILE" ]]; then
  echo "List file not found: $LIST_FILE"
  exit 1
fi

readarray -t ENTRIES < <(grep -vE '^\s*#|^\s*$' "$LIST_FILE")
echo "[cesm-submodule] list file: $LIST_FILE"
echo "[cesm-submodule] module count: ${#ENTRIES[@]}"

if [[ $LIST_ONLY -eq 1 ]]; then
  printf '%s\n' "${ENTRIES[@]}"
  exit 0
fi

if [[ $REWRITE_SSH -eq 1 ]]; then
  echo "[cesm-submodule] rewriting git@github.com URLs to https"
  while IFS= read -r line; do
    key="${line%% *}"
    url="${line#* }"
    if [[ "$url" =~ ^git@github\.com:(.+)$ ]]; then
      suffix="${BASH_REMATCH[1]}"
      https="https://github.com/${suffix}"
      echo "[cesm-submodule] rewrite $url -> $https"
      git -C "$CESM_ROOT" config -f .gitmodules "$key" "$https"
    fi
  done < <(git -C "$CESM_ROOT" config -f .gitmodules --get-regexp '^submodule\..*\.url$')
  git -C "$CESM_ROOT" submodule sync --recursive
fi

for entry in "${ENTRIES[@]}"; do
  echo "[cesm-submodule] init: $entry"
  if [[ $DEPTH_ONE -eq 1 ]]; then
    git -C "$CESM_ROOT" submodule update --init --depth 1 -- "$entry"
  else
    git -C "$CESM_ROOT" submodule update --init -- "$entry"
  fi
done

echo "[cesm-submodule] done"
