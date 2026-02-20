#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_ID="fixture-run-001"
OUT_ROOT="$ROOT/artifacts/fixture_runs"
RUN_DIR="$OUT_ROOT/$RUN_ID"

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

if ! "$PY_BIN" -c "import rasterio, rio_cogeo" >/dev/null 2>&1; then
  echo "[fixture] missing geo profile dependencies (rasterio/rio_cogeo)."
  echo "[fixture] install with: pip install --only-binary=:all: -r requirements-geo.txt"
  echo "[fixture] or: pip install -e \".[geo]\""
  exit 1
fi

rm -rf "$OUT_ROOT"
mkdir -p "$OUT_ROOT"

echo "[fixture] generating strict manifest + STAC + COG"
"$PY_BIN" "$(to_py_path "$ROOT/scripts/generate_run_manifest.py")" \
  --run-id "$RUN_ID" \
  --raw-root "$(to_py_path "$ROOT/tests/fixtures/raw")" \
  --processed-root "$(to_py_path "$ROOT/tests/fixtures/processed")" \
  --runs-root "$(to_py_path "$OUT_ROOT")" \
  --scenario-spec "$(to_py_path "$ROOT/examples/scenario_spec.json")" \
  --intervention-catalog "$(to_py_path "$ROOT/examples/intervention_catalog.json")" \
  --strict-cog

echo "[fixture] validating STAC and COG outputs"
"$PY_BIN" "$(to_py_path "$ROOT/tools/validate_stac.py")" "$(to_py_path "$RUN_DIR")" --require-files --strict-deps
"$PY_BIN" "$(to_py_path "$ROOT/tools/validate_cog.py")" "$(to_py_path "$RUN_DIR")" --require-files --strict

echo "[fixture] asserting manifest output arrays"
"$PY_BIN" "$(to_py_path "$ROOT/tools/assert_manifest_outputs.py")" \
  --manifest "$(to_py_path "$RUN_DIR/manifest.json")" \
  --min-stac-items 1 \
  --min-rasters 1

echo "OK: test_fixture_pipeline.sh"
