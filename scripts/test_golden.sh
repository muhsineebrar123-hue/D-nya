#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ART="$ROOT/artifacts/golden_runs"
mkdir -p "$ART"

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

echo "[golden] running scenarios..."
shopt -s nullglob
scenario_files=("$ROOT/golden/scenarios/"*.json)
if [ "${#scenario_files[@]}" -lt 8 ]; then
  echo "[golden] expected at least 8 scenario files, found ${#scenario_files[@]}"
  exit 1
fi
for s in "${scenario_files[@]}"; do
  id="$(basename "$s" .json)"
  outdir="$ART/$id"
  mkdir -p "$outdir"
  s_py="$(to_py_path "$s")"
  outdir_py="$(to_py_path "$outdir")"
  metrics_py="$(to_py_path "$outdir/metrics.json")"

  echo "  - run $id"
  "$PY_BIN" "$(to_py_path "$ROOT/tools/run_golden.py")" \
    --scenario "$s_py" \
    --out "$outdir_py" \
    --deterministic \
    --emit-metrics "$metrics_py"
done
shopt -u nullglob

echo "[golden] compare with expected..."
"$PY_BIN" "$(to_py_path "$ROOT/tools/compare_golden.py")" \
  --runs "$(to_py_path "$ART")" \
  --expected "$(to_py_path "$ROOT/golden/expected")" \
  --tolerance "0.02" \
  --tolerances-file "$(to_py_path "$ROOT/golden/tolerances.json")"

echo "OK: test_golden.sh"
