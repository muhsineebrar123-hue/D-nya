#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: bash scripts/add_submodules.sh [--core|--all] [--cesium] [--mitgcm] [--wrf] [--wps] [--cesm] [--madingley]

--core installs: cesium + mitgcm + wrf
--all installs:  core + wps + cesm + madingley

Examples:
  bash scripts/add_submodules.sh --core
  bash scripts/add_submodules.sh --all
EOF
}

if ! command -v git >/dev/null 2>&1; then
  echo "git not found in PATH"
  exit 1
fi

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Current directory is not a git repository."
  exit 1
fi

MODE=""
INSTALL_CESIUM=0
INSTALL_MITGCM=0
INSTALL_WRF=0
INSTALL_WPS=0
INSTALL_CESM=0
INSTALL_MADINGLEY=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --core) MODE="core";;
    --all) MODE="all";;
    --cesium) INSTALL_CESIUM=1;;
    --mitgcm) INSTALL_MITGCM=1;;
    --wrf) INSTALL_WRF=1;;
    --wps) INSTALL_WPS=1;;
    --cesm) INSTALL_CESM=1;;
    --madingley) INSTALL_MADINGLEY=1;;
    -h|--help) usage; exit 0;;
    *) echo "Unknown argument: $1"; usage; exit 1;;
  esac
  shift
done

if [[ -z "$MODE" && $INSTALL_CESIUM -eq 0 && $INSTALL_MITGCM -eq 0 && $INSTALL_WRF -eq 0 && $INSTALL_WPS -eq 0 && $INSTALL_CESM -eq 0 && $INSTALL_MADINGLEY -eq 0 ]]; then
  MODE="core"
fi

if [[ "$MODE" == "core" ]]; then
  INSTALL_CESIUM=1
  INSTALL_MITGCM=1
  INSTALL_WRF=1
elif [[ "$MODE" == "all" ]]; then
  INSTALL_CESIUM=1
  INSTALL_MITGCM=1
  INSTALL_WRF=1
  INSTALL_WPS=1
  INSTALL_CESM=1
  INSTALL_MADINGLEY=1
fi

mkdir -p external

add_sm() {
  local url="$1"
  local path="$2"
  if [[ -d "$path" ]]; then
    echo "Skip (exists): $path"
    return 0
  fi
  echo "Adding submodule: $url -> $path"
  git submodule add --depth 1 "$url" "$path" || git submodule add "$url" "$path"
}

if [[ $INSTALL_CESIUM -eq 1 ]]; then
  add_sm "https://github.com/CesiumGS/cesium.git" "external/cesiumjs"
fi
if [[ $INSTALL_MITGCM -eq 1 ]]; then
  add_sm "https://github.com/MITgcm/MITgcm.git" "external/mitgcm"
fi
if [[ $INSTALL_WRF -eq 1 ]]; then
  add_sm "https://github.com/wrf-model/WRF.git" "external/wrf"
fi
if [[ $INSTALL_WPS -eq 1 ]]; then
  add_sm "https://github.com/wrf-model/WPS.git" "external/wps"
fi
if [[ $INSTALL_CESM -eq 1 ]]; then
  add_sm "https://github.com/ESCOMP/CESM.git" "external/cesm"
fi
if [[ $INSTALL_MADINGLEY -eq 1 ]]; then
  add_sm "https://github.com/Madingley/C-sharp-version-of-Madingley.git" "external/madingley"
fi

echo "Done. Next step:"
echo "  git submodule update --init --recursive"

