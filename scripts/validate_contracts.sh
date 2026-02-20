#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

PY_BIN="${PY_BIN:-}"
if [ -z "$PY_BIN" ]; then
  if [ -x "$ROOT/.venv/Scripts/python.exe" ]; then
    PY_BIN="$ROOT/.venv/Scripts/python.exe"
  elif [ -x "$ROOT/.venv/bin/python" ]; then
    PY_BIN="$ROOT/.venv/bin/python"
  elif command -v python3 >/dev/null 2>&1; then
    PY_BIN="$(command -v python3)"
  elif command -v python >/dev/null 2>&1; then
    PY_BIN="$(command -v python)"
  else
    echo "python executable not found"
    exit 1
  fi
fi

to_py_path() {
  local p="$1"
  if [[ "$PY_BIN" == *.exe ]] && command -v wslpath >/dev/null 2>&1; then
    wslpath -w "$p"
  else
    echo "$p"
  fi
}

STAC_STRICT_DEPS="${STAC_STRICT_DEPS:-0}"
STAC_FLAGS=()
if [ "$STAC_STRICT_DEPS" = "1" ]; then
  STAC_FLAGS+=("--strict-deps")
fi

echo "[1/4] Contract bundle validation"
"$PY_BIN" "$(to_py_path "$ROOT/scripts/validate_contracts.py")"

echo "[2/4] ODCS lint (optional)"
if command -v datacontract >/dev/null 2>&1; then
  datacontract lint "$ROOT/contracts/processed_features.odcs.yaml"
else
  echo "  - datacontract CLI not found; skipping ODCS CLI lint"
fi

echo "[3/4] JSON instance validation (golden scenarios)"
if "$PY_BIN" -c "import jsonschema" >/dev/null 2>&1; then
  "$PY_BIN" "$(to_py_path "$ROOT/tools/validate_scenario_instances.py")" \
    "$(to_py_path "$ROOT/contracts/scenario_spec.schema.json")" \
    "$(to_py_path "$ROOT/golden/scenarios")"
else
  echo "  - jsonschema Python package not found for selected interpreter; skipping explicit scenario instance validation"
fi

echo "[4/4] STAC + COG validation (artifacts, optional)"
checked_any=0
if [ -d "$ROOT/artifacts" ]; then
  checked_any=1
  "$PY_BIN" "$(to_py_path "$ROOT/tools/validate_stac.py")" "$(to_py_path "$ROOT/artifacts")" "${STAC_FLAGS[@]}"
  "$PY_BIN" "$(to_py_path "$ROOT/tools/validate_cog.py")" "$(to_py_path "$ROOT/artifacts")" --strict
fi
if [ -d "$ROOT/runs" ]; then
  checked_any=1
  "$PY_BIN" "$(to_py_path "$ROOT/tools/validate_stac.py")" "$(to_py_path "$ROOT/runs")" "${STAC_FLAGS[@]}"
  "$PY_BIN" "$(to_py_path "$ROOT/tools/validate_cog.py")" "$(to_py_path "$ROOT/runs")" --strict
fi
if [ "$checked_any" -eq 0 ]; then
  echo "  - artifacts/ and runs/ not found; skipping STAC/COG checks"
fi

echo "OK: validate_contracts.sh"
