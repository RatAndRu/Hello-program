/* Generic V13 CuraEngine WASM diagnostic. NOT printer G-code or proof of fit.
 *
 * node slice_clover_led_threaded_probe.mjs ENGINE_JS DEF_DIR INPUT_STL OUTPUT_JSON standard|buildplate|no_support|fine|fine_no_support
 *
 * "standard": 0.4 mm nozzle, 0.2 mm layers, no adhesion, support enabled.
 * "buildplate": standard profile, supports only touching the build plate.
 * "no_support": standard profile without any supports.
 * "fine": 0.2 mm nozzle, 0.08 mm layers, brim, slow printing, support on.
 * "fine_no_support": same but support off, for comparison only. The fine
 * profiles are diagnostics, not tested printer profiles.
 * The engine's in-memory G-code is discarded; only aggregate statistics and
 * a hash of the diagnostic STL are written to JSON. Optional CLOVER_ROIS is
 * a JSON array of {name, bounds:[xmin,ymin,xmax,ymax], layers:[first,last]}.
 * It counts model/support segments intersecting selected machine-XY windows,
 * not actual deposited widths, connectivity, part quality or printability.
 */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';

const [enginePath, definitionsDir, inputPath, outputPath, profile] = process.argv.slice(2);
if (!enginePath || !definitionsDir || !inputPath || !outputPath || !['standard', 'buildplate', 'no_support', 'fine', 'fine_no_support'].includes(profile)) {
  throw new Error('Usage: node slice_clover_led_threaded_probe.mjs ENGINE_JS DEF_DIR INPUT_STL OUTPUT_JSON standard|buildplate|no_support|fine|fine_no_support');
}
if (!outputPath.endsWith('.json')) throw new Error('Output must be diagnostic JSON, never G-code');
globalThis.window = globalThis;
let engineInfo = null, sliceInfo = null, logPrintTimeSeconds = null;
const warnings = [];
function recordEngineLog(line) {
  const match = line.match(/Print time \(s\):\s*([\d.]+)/);
  if (match) logPrintTimeSeconds = Number(match[1]);
  // Cura's WASM build can emit warnings/errors on stdout as well as stderr.
  // Store the stable severity + text, not a nondeterministic log timestamp.
  const issue = line.match(/\[(warning|error)\]\s*(.*)/i);
  if (issue) warnings.push(`[${issue[1].toLowerCase()}] ${issue[2].trim()}`);
}
globalThis.clover_progress = () => {};
globalThis.clover_engine = (info) => { engineInfo = info; };
globalThis.clover_slice = (info) => { sliceInfo = info; };
globalThis.clover_header = () => {};
const {default: createEngine} = await import(pathToFileURL(path.resolve(enginePath)).href);
const engine = await createEngine({
  noInitialRun: true,
  print: (line) => { recordEngineLog(line); if (!line.includes('All settings:')) console.log(line); },
  printErr: (line) => {
    recordEngineLog(line);
    if (!line.includes('All settings:')) console.error(line);
  },
});
const printer = JSON.parse(fs.readFileSync(path.join(definitionsDir, 'fdmprinter.def.json'), 'utf8'));
const extruder = fs.readFileSync(path.join(definitionsDir, 'fdmextruder.def.json'));
let patched = 0;
function patchResetDefault(value) {
  if (!value || typeof value !== 'object') return;
  for (const [key, child] of Object.entries(value)) {
    if (key === 'reset_flow_duration') {
      if (child.value !== 2 || child.default_value !== undefined) throw new Error('Unexpected definition');
      child.default_value = 2; patched++;
    }
    patchResetDefault(child);
  }
}
patchResetDefault(printer);
if (patched !== 1) throw new Error('Expected one definition patch');
const mesh = fs.readFileSync(inputPath);
const meshSha256 = crypto.createHash('sha256').update(mesh).digest('hex');
// Print input provenance before invoking WASM, so even an aborted run can be
// tied to the exact STL and profile using its raw log. Never leave a stale
// success JSON behind if this invocation fails.
console.log(`Diagnostic input SHA-256: ${meshSha256}; profile: ${profile}`);
fs.rmSync(outputPath, {force: true});
engine.FS.writeFile('/fdmprinter.def.json', JSON.stringify(printer));
engine.FS.writeFile('/fdmextruder.def.json', extruder);
engine.FS.writeFile('/probe.stl', mesh);
const common = {
  machine_width: 220, machine_depth: 220, machine_height: 220,
  machine_center_is_zero: false, machine_extruder_count: 1,
  machine_start_gcode: '', machine_end_gcode: '', material_diameter: 1.75,
  wall_line_count: 2, top_layers: 4, bottom_layers: 4,
  infill_sparse_density: 20, infill_line_distance: 4,
  support_enable: true, support_type: 'everywhere', support_angle: 50,
  support_structure: 'normal', support_z_seam_min_distance: 0,
  support_z_distance: 0.2, support_top_distance: 0.2, support_bottom_distance: 0.2,
};
const standard = {
  machine_nozzle_size: 0.4, layer_height: 0.2, layer_height_0: 0.2,
  line_width: 0.4, wall_line_width: 0.4, wall_line_width_0: 0.4, wall_line_width_x: 0.4,
  support_infill_sparse_thickness: 0.2, adhesion_type: 'none', speed_print: 50,
};
const fine = {
  machine_nozzle_size: 0.2, layer_height: 0.08, layer_height_0: 0.12,
  line_width: 0.2, wall_line_width: 0.2, wall_line_width_0: 0.2, wall_line_width_x: 0.2,
  support_infill_sparse_thickness: 0.08, adhesion_type: 'brim', brim_width: 2,
  brim_line_count: 10, skirt_brim_line_width: 0.2, skirt_brim_minimal_length: 0,
  speed_print: 20, speed_wall_0: 15, speed_wall_x: 20,
  cool_min_layer_time: 8, cool_min_speed: 5, cool_lift_head: true,
};
const isStandard = ['standard', 'buildplate', 'no_support'].includes(profile);
const settings = {...common, ...(isStandard ? standard : fine)};
if (profile === 'buildplate') settings.support_type = 'buildplate';
if (profile === 'no_support' || profile === 'fine_no_support') settings.support_enable = false;
const args = [
  'slice', '--progress_cb', 'clover_progress', '--engine_info_cb', 'clover_engine',
  '--gcode_header_cb', 'clover_header', '--slice_info_cb', 'clover_slice',
  '-m1', '--force-read-parent', '-j', '/fdmprinter.def.json',
];
for (const [key, value] of Object.entries(settings)) args.push('-s', `${key}=${value}`);
args.push('-e0', '-j', '/fdmextruder.def.json', '-s', 'material_diameter=1.75',
          '-l', '/probe.stl', '-o', '/probe.gcode');
try {
  engine.callMain(args);
} catch (error) {
  // Preserve the actual engine messages and nonzero status without Node
  // dumping a multi-megabyte minified WASM loader line into the raw log.
  console.error(`${error?.name ?? 'Error'}: ${error?.message ?? String(error)}`);
  process.exit(1);
}
if (engineInfo?.version !== '5.11.0-alpha.0' || !sliceInfo) throw new Error('Incomplete engine result');
const text = engine.FS.readFile('/probe.gcode', {encoding: 'utf8'});
if (!text.includes(';LAYER:0') || !text.includes('M82') || text.includes('\nM83')) throw new Error('Unsupported output');
let layer = null, type = '', x = 0, y = 0, e = 0, layerCount = 0, xyExtrusion = 0;
const counts = {}, supports = new Set();
const regions = process.env.CLOVER_ROIS ? JSON.parse(process.env.CLOVER_ROIS) : null;
if (regions !== null && (!Array.isArray(regions) || regions.some((r) =>
  !r || typeof r.name !== 'string' || !r.name || !Array.isArray(r.bounds) || r.bounds.length !== 4 ||
  !r.bounds.every(Number.isFinite) || r.bounds[0] >= r.bounds[2] || r.bounds[1] >= r.bounds[3] ||
  !Array.isArray(r.layers) || r.layers.length !== 2 || !r.layers.every(Number.isInteger) ||
  r.layers[0] < 0 || r.layers[0] > r.layers[1]) ||
  new Set(regions.map((r) => r.name)).size !== regions.length)) {
  throw new Error('Invalid CLOVER_ROIS; expected distinct named XY bounds and inclusive layer ranges');
}
if (regions) console.log(`Diagnostic windows (machine XY): ${JSON.stringify(regions)}`);
const regionCounts = regions?.map((r) => ({...r, model_segments_by_layer: {}, support_segments_by_layer: {}}));
// Segment/rectangle clipping; a mere intersection is counted, including a
// short endpoint touch. It does not assert the whole beam was laid down.
function intersectsBox(x0, y0, x1, y1, bounds) {
  const [xmin, ymin, xmax, ymax] = bounds;
  const dx = x1 - x0, dy = y1 - y0;
  let lo = 0, hi = 1;
  for (const [p, q] of [[-dx, x0-xmin], [dx, xmax-x0], [-dy, y0-ymin], [dy, ymax-y0]]) {
    if (p === 0) { if (q < 0) return false; continue; }
    const t = q / p;
    if (p < 0) lo = Math.max(lo, t); else hi = Math.min(hi, t);
    if (lo > hi) return false;
  }
  return true;
}
const number = /([XYZE])(-?(?:\d+(?:\.\d*)?|\.\d+))/g;
for (const line of text.split('\n')) {
  if (line.startsWith(';LAYER_COUNT:')) layerCount = Number(line.slice(13));
  else if (line.startsWith(';LAYER:')) layer = Number(line.slice(7));
  else if (line.startsWith(';TYPE:')) type = line.slice(6).trim();
  else if (line.startsWith('G92')) {
    const match = line.match(/\bE(-?(?:\d+(?:\.\d*)?|\.\d+))/);
    if (match) e = Number(match[1]);
  } else if (line.startsWith('G0 ') || line.startsWith('G1 ')) {
    const values = Object.fromEntries([...line.matchAll(number)].map((m) => [m[1], Number(m[2])]));
    const nx = values.X ?? x, ny = values.Y ?? y, ne = values.E ?? e;
    if (layer !== null && ne > e + 1e-6 && Math.hypot(nx-x, ny-y) > 1e-8) {
      counts[type] = (counts[type] ?? 0) + 1;
      xyExtrusion += ne - e;
      const isSupport = type === 'SUPPORT' || type.startsWith('SUPPORT-');
      if (isSupport) supports.add(layer);
      if (regionCounts && type !== 'SKIRT') {
        for (const region of regionCounts) {
          if (layer < region.layers[0] || layer > region.layers[1] ||
              !intersectsBox(x, y, nx, ny, region.bounds)) continue;
          const selected = isSupport ? region.support_segments_by_layer : region.model_segments_by_layer;
          selected[layer] = (selected[layer] ?? 0) + 1;
        }
      }
    }
    x = nx; y = ny; e = ne;
  }
}
if (!layerCount || !counts['WALL-OUTER']) throw new Error('No model extrusion paths');
const output = {
  diagnostic_only: 'Generic virtual slice, NOT FOR PRINTING OR USE. G-code discarded.',
  source_mesh_sha256: meshSha256,
  engine: '@mosaicslicer/curaengine 0.0.3 / Cura_SteamEngine 5.11.0-alpha.0 (WASM)',
  definitions: 'UltiMaker Cura 5.11.0; reset_flow_duration default patched to literal value 2',
  profile, settings, warnings, layer_count: layerCount, segment_counts: counts,
  support_layers: [...supports].sort((a, b) => a-b),
  // Engine's log includes minimum-layer-time dwell; category totals may not.
  print_time_from_engine_log_seconds: logPrintTimeSeconds,
  time_estimates_seconds: sliceInfo.time_estimates,
  material_estimate_mm3: sliceInfo.material_estimates['0'],
  xy_extrusion_estimate_mm3: xyExtrusion * Math.PI * (settings.material_diameter / 2) ** 2,
};
if (regionCounts) {
  output.region_diagnostic = 'Segment intersection with selected machine-XY windows only; not deposited-width or connectivity analysis.';
  output.regions = regionCounts;
}
fs.writeFileSync(outputPath, JSON.stringify(output, null, 2) + '\n');
console.log(`Saved diagnostic: ${outputPath}; layers=${layerCount}; support segments=${counts.SUPPORT ?? 0}`);
