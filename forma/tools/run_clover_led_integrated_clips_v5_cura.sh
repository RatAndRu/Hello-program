#!/usr/bin/env bash
# Repeat the generic virtual probes, NOT a printer profile or G-code generator.
# Usage: bash this-script /absolute/path/CuraEngine.js /absolute/path/defs /tmp/work
set -euo pipefail
if [ "$#" -ne 3 ]; then
  echo "Usage: $0 ENGINE.js CURA_DEFINITIONS_DIR WORK_DIR" >&2
  exit 2
fi
ENGINE=$(realpath "$1")
DEFS=$(realpath "$2")
mkdir -p "$3"
WORK=$(realpath "$3")
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
mkdir -p "$WORK/probes" "$WORK/slices"
PYTHON=${PYTHON:-python}
PYTHONPATH=forma:forma/tools "$PYTHON" forma/tools/export_clover_led_integrated_clips_v5.py \
  --check --probe "$WORK/probes"
SLICER=forma/tools/slice_clover_led_threaded_probe.mjs
run_probe() {
  local key=$1 part=$2 profile=$3 rc
  # Remove only this run's prior result so a failure cannot masquerade as success.
  rm -f "$WORK/slices/${key}.json"
  if node "$SLICER" "$ENGINE" "$DEFS" "$WORK/probes/clover45_v5_${part}_probe.stl" \
       "$WORK/slices/${key}.json" "$profile" > "$WORK/slices/${key}.log" 2>&1; then
    rc=0
  else
    rc=$?
  fi
  echo "$rc" > "$WORK/slices/${key}.exit"
  echo "$key exit=$rc; log: $WORK/slices/${key}.log"
  return "$rc"
}
# Unset any external window selection so only the explicit tests use it.
unset CLOVER_ROIS || true
for part in body slider heart spring button_body slider_body led_gauge holder_dummy screw thread_015 thread_020 thread_025; do
  run_probe "${part}_04" "$part" standard
done
export CLOVER_ROIS='[{"name":"logo_centre","bounds":[187.5,141.5,188.5,142.5],"layers":[0,6]},{"name":"unengraved_lid","bounds":[196.5,141.5,197.5,142.5],"layers":[0,6]}]'
run_probe lid_04 lid standard
export CLOVER_ROIS='[{"name":"right_led_beam","bounds":[122.4,118.5,122.9,119.5],"layers":[10,21]},{"name":"left_led_beam","bounds":[115.1,118.5,115.6,119.5],"layers":[10,21]},{"name":"outer_gap_right","bounds":[123.25,118.5,123.65,119.5],"layers":[10,21]},{"name":"outer_gap_left","bounds":[114.35,118.5,114.75,119.5],"layers":[10,21]}]'
run_probe led_body_04 led_body standard
export CLOVER_ROIS='[{"name":"right_holder_beam","bounds":[143.9,121.35,144.5,122.35],"layers":[50,72]},{"name":"left_holder_beam","bounds":[119.5,121.35,120.1,122.35],"layers":[50,72]},{"name":"outer_gap_right","bounds":[144.8,121.35,145.3,122.35],"layers":[50,72]},{"name":"outer_gap_left","bounds":[118.7,121.35,119.2,122.35],"layers":[50,72]}]'
run_probe holder_body_04 holder_body standard
unset CLOVER_ROIS
for part in led_body holder_body; do
  # A zero exit does NOT mean error-free: preserve and inspect engine messages.
  run_probe "${part}_fine_no_support" "$part" fine_no_support
  # Expected to fail for the recorded engine; preserve its nonzero exit and log.
  run_probe "${part}_fine" "$part" fine || echo "$part fine/support failed; inspect log" >&2
done
PYTHONPATH=forma:forma/tools "$PYTHON" forma/tools/collect_clover_led_integrated_clips_v5_diagnostics.py \
  --input "$WORK" --output "$WORK/report.json" --logs "$WORK/logs"
echo "Diagnostics only: $WORK/report.json"
