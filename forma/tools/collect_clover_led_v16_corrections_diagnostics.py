"""Bind seven diagnostic-only Cura virtual slices to the current V16 CAD.

No G-code is retained. A clean report does not prove fit, removable supports,
strength, assembly, wire routing or electrical safety.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.geometry import export_stl
from collect_clover_led_v9_cleaned_diagnostics import oriented_facet_sha256
from collect_clover_led_v13_edge_diagnostics import collect_one
import export_clover_led_v16_corrections as exporter
import make_clover_led_v16_corrections as maker

OUTPUT = ROOT / 'docs' / 'clover_v16_corrections_diagnostics.json'
PROBES = {
    'side_print_plate': ('side', 'print_plate', 'на_столе_корпус'),
    'side_button_test': ('side', 'button_test', 'на_столе_фрагмент'),
    'side_led_resistor_test': ('side', 'led_resistor_test', 'на_столе_LED_фрагмент'),
    'side_wall_test': ('side', 'wall_test', 'на_столе_фрагмент'),
    'center_print_plate': ('center', 'print_plate', 'на_столе_корпус'),
    'center_ear_test': ('center', 'ear_test', 'на_столе_ушко'),
    'center_button_test': ('center', 'button_test', 'на_столе_фрагмент'),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect(probes: Path, slices: Path) -> dict:
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding='utf-8') != expected:
            raise ValueError(f'Scene missing or stale: {path}')
    report = {
        'diagnostic_only': 'Seven generic Cura WASM virtual single-mesh slices; G-code discarded. '
                           'NOT an actual print, validated profile, mechanical test or circuit.',
        'interpretation': 'These slices do not establish deposited widths, continuity, removable '
                          'supports, dimensional fit, snap flex, wiring or insulation. All engine '
                          'warnings and process statuses are retained. Oriented facet hashes ignore '
                          'ordering while preserving triangle winding.',
        'source_side_v15_sha256': maker.SIDE_SOURCE_SHA256,
        'source_center_v12_sha256': maker.CENTER_SOURCE_SHA256,
        'reference_stl_sha256': {v: sha((maker.EXAMPLES / f'clover_v{v}_reference_electronics.stl').read_bytes())
                                 for v in ('12', '15')},
        'assembly_sha256': {k: sha(p.read_bytes()) for k, p in maker.ASSEMBLIES.items()},
        'plates_sha256': {path.name: sha(path.read_bytes()) for _, _, path, _, _ in exporter.LAYOUTS},
        'probes': {},
    }
    for label, (kind, suffix, name) in PROBES.items():
        scene = maker.EXAMPLES / f'clover_keychain_led_v16_{kind}_{suffix}.forma'
        objects = {o.name: o for o in exporter.build_objects(scene)}
        mesh = (probes / f'v16_{label}.stl').read_bytes()
        actual = oriented_facet_sha256(mesh)
        expected = oriented_facet_sha256(export_stl([objects[name]]))
        if actual != expected:
            raise ValueError(f'{label}: sliced STL differs from current source')
        report['probes'][label] = collect_one(slices, label, 'buildplate', mesh, actual, scene.name, name)
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--probes', type=Path, required=True)
    ap.add_argument('--slices', type=Path, required=True)
    ap.add_argument('--output', type=Path, default=OUTPUT)
    args = ap.parse_args()
    report = collect(args.probes, args.slices)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Wrote', args.output, 'statuses:', {k: v['status'] for k, v in report['probes'].items()})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
