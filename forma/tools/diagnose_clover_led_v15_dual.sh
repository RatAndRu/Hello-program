#!/usr/bin/env bash
# Six diagnostic-only Cura WASM single-mesh slices; NOT a printer profile.
# PYTHON=python ./forma/tools/diagnose_clover_led_v15_dual.sh ENGINE_JS DEFS_DIR WORK_DIR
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
"$PYTHON" forma/tools/make_clover_led_v15_dual.py --check
"$PYTHON" forma/tools/export_clover_led_v15_dual.py --check --probe "$WORK/probes"
# Windows count XY segment intersections, NOT deposited widths or removability.
for kind in side center; do
  for mesh in print_plate led_test wall_test; do
    name="${kind}_${mesh}"; code=0
    if [[ "$mesh" == print_plate ]]; then
      if [[ "$kind" == side ]]; then
        export CLOVER_ROIS='[{"name":"heart_cavity","bounds":[129.5,145.5,142.5,160.8],"layers":[0,59]},{"name":"battery_roof_center","bounds":[132,127,142,145],"layers":[0,48]},{"name":"LED_socket","bounds":[131.8,158,142.2,165],"layers":[0,59]}]'
      else
        export CLOVER_ROIS='[{"name":"heart_cavity","bounds":[129.5,145.5,142.5,160.8],"layers":[0,64]},{"name":"battery_roof_center","bounds":[132,127,142,145],"layers":[0,48]},{"name":"LED_socket","bounds":[131.8,134.8,142.2,145.2],"layers":[0,64]}]'
      fi
    else
      unset CLOVER_ROIS || true
    fi
    echo "Diagnosing $name"
    rm -f "$WORK/slices/${name}.json"
    "$NODE" --max-old-space-size=4096 forma/tools/slice_clover_led_v14_side_probe.mjs \
      "$ENGINE" "$DEFS" "$WORK/probes/v15_${name}.stl" \
      "$WORK/slices/${name}.json" buildplate >"$WORK/slices/${name}.log" 2>&1 || code=$?
    echo "$code" >"$WORK/slices/${name}.status"
    if [[ "$code" -ne 0 ]]; then echo "Process failed: $name (see log)" >&2; fi
  done
done
"$PYTHON" forma/tools/collect_clover_led_v15_dual_diagnostics.py \
  --probes "$WORK/probes" --slices "$WORK/slices" --output "$WORK/clover_v15_dual_diagnostics.json"
echo 'Inspect all process statuses, warnings and supports; this is not proof of printability.'
