#!/usr/bin/env bash
# Diagnostic collection ONLY. Exit zero is not evidence of printability.
# PYTHON=python ./forma/tools/diagnose_clover_led_v14_side.sh ENGINE_JS DEFS_DIR WORK_DIR
set -euo pipefail
if [[ $# -ne 3 ]]; then
  echo 'Usage: ENGINE_JS DEFINITIONS_DIR WORK_DIR' >&2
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
"$PYTHON" forma/tools/make_clover_led_v14_side.py --check
"$PYTHON" forma/tools/export_clover_led_v14_side.py --check --probe "$WORK/probes"

# ROI box coordinates are in Cura's machine XY (+110 from the print plate).
# Segment/window counts are not extrusion area, contact or removability tests.
BODY_ROIS='[{"name":"heart_cavity","bounds":[129.5,145.5,142.5,160.8],"layers":[0,67]},{"name":"lower_wedge_window","bounds":[130.55,153.3,132.65,154.5],"layers":[55,67]},{"name":"upper_wedge_window","bounds":[130.55,156.7,132.65,157.7],"layers":[55,67]},{"name":"battery_roof_center","bounds":[132,127,142,145],"layers":[0,41]},{"name":"LED_socket","bounds":[134.3,156.3,139.7,161.85],"layers":[0,40]}]'
COUPON_ROIS='[{"name":"heart_cavity","bounds":[116.5,113.0,129.5,128.3],"layers":[0,36]},{"name":"lower_wedge_window","bounds":[117.55,120.8,119.65,122.0],"layers":[24,36]},{"name":"upper_wedge_window","bounds":[117.55,124.2,119.65,125.2],"layers":[24,36]}]'
LED_ROIS='[{"name":"LED_socket","bounds":[123.3,113.3,128.7,118.85],"layers":[0,40]}]'
run_slice() {
  local name="$1" mesh="$2" profile="$3" code=0
  echo "Diagnosing $name ($profile)"
  rm -f "$WORK/slices/${name}.json"
  case "$mesh" in
    body) export CLOVER_ROIS="$BODY_ROIS" ;;
    button_body) export CLOVER_ROIS="$COUPON_ROIS" ;;
    led_body) export CLOVER_ROIS="$LED_ROIS" ;;
    *) unset CLOVER_ROIS || true ;;
  esac
  "$NODE" --max-old-space-size=4096 forma/tools/slice_clover_led_v14_side_probe.mjs \
      "$ENGINE" "$DEFS" "$WORK/probes/clover45_v14_${mesh}_probe.stl" \
      "$WORK/slices/${name}.json" "$profile" >"$WORK/slices/${name}.log" 2>&1 || code=$?
  echo "$code" >"$WORK/slices/${name}.status"
  if [[ $code -ne 0 ]]; then echo "Process exited $code; see ${name}.log"; fi
}
for label in body lid slider heart spring button_body slider_lid slider_gauge \
             led_body led_gauge holder_body holder_lid holder_gauge screw thread_1 thread_2 thread_3; do
  run_slice "${label}_buildplate" "$label" buildplate
done
for label in body button_body led_body; do
  run_slice "${label}_standard" "$label" standard
  run_slice "${label}_no_support" "$label" no_support
done
run_slice screw_fine_no_support screw fine_no_support
"$PYTHON" forma/tools/collect_clover_led_v14_side_diagnostics.py \
    --probes "$WORK/probes" --slices "$WORK/slices" --output "$WORK/clover_v14_side_diagnostics.json"
echo 'Inspect all engine warnings, statuses and support windows: this is not a print profile.'
