#!/usr/bin/env bash
# V13 generic diagnostics, no G-code saved. Exit zero means collection only;
# inspect each status and engine warning/error. NOT a printer profile.
# PYTHON=python3 ./forma/tools/diagnose_clover_led_v13_edge.sh ENGINE_JS DEF_DIR WORK_DIR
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
"$PYTHON" forma/tools/make_clover_led_v13_edge.py --check
"$PYTHON" forma/tools/export_clover_led_v13_edge.py --check --probe "$WORK/probes"

# With Cura's 220x220 machine and uncentered supplied placement these are
# machine-XY windows (+110 from plate coordinates). The wider heart window
# overlaps the narrow two wedge windows. Layers are inclusive; z=0 differs for
# full body versus cropped coupon. A segment intersection is not a material-
# width, accessibility, support removal or connectivity test.
COUPON_ROIS='[{"name":"heart_cavity","bounds":[116.5,113.0,129.5,128.3],"layers":[0,36]},{"name":"lower_wedge_window","bounds":[117.55,120.8,119.65,122.0],"layers":[24,36]},{"name":"upper_wedge_window","bounds":[117.55,124.2,119.65,125.2],"layers":[24,36]}]'
BODY_ROIS='[{"name":"heart_cavity","bounds":[129.5,145.5,142.5,160.8],"layers":[0,54]},{"name":"lower_wedge_window","bounds":[130.55,153.3,132.65,154.5],"layers":[42,54]},{"name":"upper_wedge_window","bounds":[130.55,156.7,132.65,157.7],"layers":[42,54]}]'

run_slice() {
  local name="$1" mesh="$2" profile="$3" code=0
  echo "Diagnosing $name ($profile)"
  rm -f "$WORK/slices/${name}.json"
  case "$mesh" in
    body) export CLOVER_ROIS="$BODY_ROIS" ;;
    button_body) export CLOVER_ROIS="$COUPON_ROIS" ;;
    *) unset CLOVER_ROIS || true ;;
  esac
  "$NODE" --max-old-space-size=4096 forma/tools/slice_clover_led_v13_edge_probe.mjs \
      "$ENGINE" "$DEFS" "$WORK/probes/clover45_v13_${mesh}_probe.stl" \
      "$WORK/slices/${name}.json" "$profile" >"$WORK/slices/${name}.log" 2>&1 || code=$?
  echo "$code" >"$WORK/slices/${name}.status"
  if [[ $code -ne 0 ]]; then echo "Process exited $code; see ${name}.log"; fi
}
for label in body lid slider heart spring button_body slider_lid slider_gauge \
             led_body led_gauge led_clip holder_body holder_lid holder_gauge resistor_body \
             screw thread_1 thread_2 thread_3; do
  run_slice "${label}_buildplate" "$label" buildplate
done
for label in body button_body; do
  run_slice "${label}_standard" "$label" standard
  run_slice "${label}_no_support" "$label" no_support
done
run_slice screw_fine_no_support screw fine_no_support
"$PYTHON" forma/tools/collect_clover_led_v13_edge_diagnostics.py \
    --probes "$WORK/probes" --slices "$WORK/slices" --output "$WORK/clover_v13_edge_diagnostics.json"
echo "Inspect every process status and warning in the report; this is not a print profile."
