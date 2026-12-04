#!/usr/bin/env bash
# Diagnostic-only Cura WASM single-mesh slices; NOT a printer profile.
# PYTHON=python ./forma/tools/diagnose_clover_led_v16_corrections.sh ENGINE_JS DEFS_DIR WORK_DIR
set -euo pipefail
if [[ $# -ne 3 ]]; then
  echo 'Usage: ENGINE_JS DEFINITIONS_DIR WORK_DIR' >&2
  exit 2
fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENGINE="$(realpath "$1")"; DEFS="$(realpath "$2")"
mkdir -p "$3"; WORK="$(cd "$3" && pwd)"
PYTHON="${PYTHON:-python3}"; NODE="${NODE:-node}"
export PYTHONPATH="$ROOT/forma:$ROOT/forma/tools${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS=1
mkdir -p "$WORK/probes" "$WORK/slices"
cd "$ROOT"
"$PYTHON" forma/tools/make_clover_led_v16_corrections.py --check
"$PYTHON" forma/tools/export_clover_led_v16_corrections.py --check --probe "$WORK/probes"
unset CLOVER_ROIS || true
for name in side_print_plate side_button_test side_led_resistor_test side_wall_test \
            center_print_plate center_ear_test center_button_test; do
  echo "Diagnosing $name"
  code=0
  rm -f "$WORK/slices/${name}.json"
  "$NODE" --max-old-space-size=4096 forma/tools/slice_clover_led_v14_side_probe.mjs \
    "$ENGINE" "$DEFS" "$WORK/probes/v16_${name}.stl" \
    "$WORK/slices/${name}.json" buildplate > "$WORK/slices/${name}.log" 2>&1 || code=$?
  echo "$code" > "$WORK/slices/${name}.status"
  if [[ "$code" -ne 0 ]]; then echo "Process failed: $name (see log)" >&2; fi
done
"$PYTHON" forma/tools/collect_clover_led_v16_corrections_diagnostics.py \
  --probes "$WORK/probes" --slices "$WORK/slices" --output "$WORK/clover_v16_corrections_diagnostics.json"
echo 'Inspect all statuses, warnings and supports; this is not proof of printability.'
