#!/usr/bin/env bash
# Repeat the V11 virtual Cura diagnostics. No G-code is saved.
# Usage: PYTHON=python3 NODE=node ./forma/tools/diagnose_clover_led_v11_slim.sh \
#        /absolute/path/to/CuraEngine.js /path/to/Cura-5.11-definitions /tmp/v11-diagnostics
# A zero shell exit means JSON was collected, NOT that slicing was clean:
# the report must be inspected for [warning] and [error] messages.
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
"$PYTHON" forma/tools/make_clover_led_v11_slim.py --check
# --check keeps the committed 3MF files untouched; --probe writes temporary STL.
"$PYTHON" forma/tools/export_clover_led_v11_slim.py --check --probe "$WORK/probes"

run_slice() {
  local name="$1" mesh="$2" profile="$3"
  printf 'Diagnosing %s (%s)\n' "$name" "$profile"
  if ! "$NODE" --max-old-space-size=4096 forma/tools/slice_clover_led_threaded_probe.mjs \
       "$ENGINE" "$DEFS" "$WORK/probes/clover45_v11_${mesh}_probe.stl" \
       "$WORK/slices/${name}.json" "$profile" >"$WORK/slices/${name}.log" 2>&1; then
    echo "Cura process failed; inspect $WORK/slices/${name}.log" >&2
    return 1
  fi
}

unset CLOVER_ROIS || true
for label in body lid slider heart spring_v8 spring_v7 button_body slider_lid \
             led_body led_gauge holder_body holder_lid holder_gauge screw thread_1 thread_2 thread_3; do
  run_slice "${label}_standard" "$label" standard
done
run_slice screw_fine_no_support screw fine_no_support

# These machine-XY windows refer to the exact standard profile and oriented
# probe meshes above. They count crossing segments, not deposited width.
export CLOVER_ROIS='[{"name":"right_beam_near","bounds":[144.65,121.35,145.45,122.35],"layers":[20,50]},{"name":"right_beam_far","bounds":[144.65,118.4,145.45,119.4],"layers":[20,50]},{"name":"left_beam_near","bounds":[118.55,121.35,119.35,122.35],"layers":[20,50]},{"name":"left_beam_far","bounds":[118.55,118.4,119.35,119.4],"layers":[20,50]},{"name":"right_gap_near","bounds":[146.0,121.35,146.4,122.35],"layers":[20,50]},{"name":"right_gap_far","bounds":[146.0,118.4,146.4,119.4],"layers":[20,50]},{"name":"left_gap_near","bounds":[117.6,121.35,117.95,122.35],"layers":[20,50]},{"name":"left_gap_far","bounds":[117.6,118.4,117.95,119.4],"layers":[20,50]}]'
run_slice holder_body_regions holder_body standard
export CLOVER_ROIS='[{"name":"right_tooth_near","bounds":[143.9,121.35,144.22,122.35],"layers":[52,56]},{"name":"right_tooth_far","bounds":[143.9,118.4,144.22,119.4],"layers":[52,56]},{"name":"left_tooth_near","bounds":[119.78,121.35,120.1,122.35],"layers":[52,56]},{"name":"left_tooth_far","bounds":[119.78,118.4,120.1,119.4],"layers":[52,56]}]'
run_slice holder_teeth_regions holder_body standard
export CLOVER_ROIS='[{"name":"right_led_beam","bounds":[122.2,118.5,123.0,119.5],"layers":[2,15]},{"name":"left_led_beam","bounds":[115.0,118.5,115.8,119.5],"layers":[2,15]},{"name":"right_outer_gap","bounds":[123.48,118.5,123.85,119.5],"layers":[2,15]},{"name":"left_outer_gap","bounds":[114.15,118.5,114.52,119.5],"layers":[2,15]}]'
run_slice led_body_regions led_body standard
export CLOVER_ROIS='[{"name":"right_led_tooth","bounds":[121.43,118.5,121.78,119.5],"layers":[15,19]},{"name":"left_led_tooth","bounds":[116.22,118.5,116.57,119.5],"layers":[15,19]}]'
run_slice led_teeth_regions led_body standard
export CLOVER_ROIS='[{"name":"rail_1","bounds":[153,139.0,154,139.5],"layers":[0,3]},{"name":"rail_2","bounds":[153,140.5,154,141.0],"layers":[0,3]},{"name":"slot","bounds":[153,139.8,154,140.2],"layers":[0,3]}]'
run_slice spring_regions spring_v8 standard
unset CLOVER_ROIS
"$PYTHON" forma/tools/collect_clover_led_v11_slim_diagnostics.py \
    --probes "$WORK/probes" --slices "$WORK/slices" --output "$WORK/clover_v11_slim_diagnostics.json"
echo "Inspect statuses and warnings in $WORK/clover_v11_slim_diagnostics.json; this is not a print profile."
