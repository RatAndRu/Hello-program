#!/usr/bin/env bash
# Generic Cura WASM single-mesh slices, NOT printer settings or a physical test.
# PYTHON=python ./forma/tools/diagnose_clover_led_v17_center.sh ENGINE_JS DEFS_DIR WORK_DIR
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
"$PYTHON" forma/tools/make_clover_led_v17_center.py --check
"$PYTHON" forma/tools/export_clover_led_v17_center.py --check --probe "$WORK/probes"
unset CLOVER_ROIS || true
for name in body led_resistor_coupon individual_body individual_led_resistor_coupon; do
  case "$name" in
    body) input="$WORK/probes/v17_center_body.stl";;
    led_resistor_coupon) input="$WORK/probes/v17_center_led_resistor_coupon.stl";;
    individual_body) input="$ROOT/forma/examples/clover_V17_CENTER_individual_parts/01_V17_CENTER_BODY_FACE_ON_BED.stl";;
    individual_led_resistor_coupon) input="$ROOT/forma/examples/clover_V17_CENTER_individual_parts/LED_RESISTOR_TEST/01_V17_LED_RESISTOR_BODY_COUPON.stl";;
  esac
  echo "Diagnosing $name"
  code=0
  rm -f "$WORK/slices/${name}.json"
  "$NODE" --max-old-space-size=4096 forma/tools/slice_clover_led_v14_side_probe.mjs \
    "$ENGINE" "$DEFS" "$input" "$WORK/slices/${name}.json" buildplate \
    > "$WORK/slices/${name}.log" 2>&1 || code=$?
  echo "$code" > "$WORK/slices/${name}.status"
  if [[ "$code" -ne 0 ]]; then echo "Process failed: $name (see log)" >&2; fi
done
"$PYTHON" forma/tools/collect_clover_led_v17_center_diagnostics.py \
  --probes "$WORK/probes" --slices "$WORK/slices" --output "$WORK/clover_v17_center_diagnostics.json"
echo 'Inspect every status, warning and support; this does not prove physical printability.'
