#!/usr/bin/env bash
# Generic V12 Cura diagnostics; no G-code is saved. A shell exit of zero means
# the report was collected, NOT that the engine completed without issues.
# PYTHON=python3 ./forma/tools/diagnose_clover_led_v12_centered.sh ENGINE_JS DEF_DIR WORK_DIR
set -euo pipefail
if [[ $# -ne 3 ]]; then
  echo "Usage: $0 ENGINE_JS DEFINITIONS_DIR WORK_DIR" >&2
  exit 2
fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENGINE="$(realpath "$1")"
DEFS="$(realpath "$2")"
mkdir -p "$3"
WORK="$(cd "$3" && pwd)"
PYTHON="${PYTHON:-python3}"
NODE="${NODE:-node}"
export PYTHONPATH="$ROOT/forma:$ROOT/forma/tools${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS=1
mkdir -p "$WORK/probes" "$WORK/slices"
cd "$ROOT"
"$PYTHON" forma/tools/make_clover_led_v12_centered.py --check
# --check keeps final 3MF files untouched; --probe creates temporary meshes.
"$PYTHON" forma/tools/export_clover_led_v12_centered.py --check --probe "$WORK/probes"

run_slice() {
  local name="$1" mesh="$2" profile="$3" code=0
  echo "Diagnosing $name ($profile)"
  rm -f "$WORK/slices/${name}.json"
  "$NODE" --max-old-space-size=4096 forma/tools/slice_clover_led_threaded_probe.mjs \
      "$ENGINE" "$DEFS" "$WORK/probes/clover45_v12_${mesh}_probe.stl" \
      "$WORK/slices/${name}.json" "$profile" >"$WORK/slices/${name}.log" 2>&1 || code=$?
  echo "$code" >"$WORK/slices/${name}.status"
  if [[ $code -ne 0 ]]; then echo "Process exited $code; see ${name}.log"; fi
}
unset CLOVER_ROIS || true
for label in body lid slider heart spring_v8 spring_v7 button_body slider_lid slider_gauge \
             led_body led_gauge holder_body holder_lid holder_gauge resistor_body \
             screw thread_1 thread_2 thread_3; do
  run_slice "${label}_standard" "$label" standard
done
run_slice screw_fine_no_support screw fine_no_support
"$PYTHON" forma/tools/collect_clover_led_v12_centered_diagnostics.py \
    --probes "$WORK/probes" --slices "$WORK/slices" --output "$WORK/clover_v12_centered_diagnostics.json"
echo "Inspect every process status and warning in the report; this is not a print profile."
