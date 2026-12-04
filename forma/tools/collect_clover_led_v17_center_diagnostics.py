"""Bind four diagnostic Cura single-mesh slices to the current V17 files.

These are generic virtual slices, not printer settings, G-code, physical fit,
retention, flexure, support-removal, wiring or electrical-safety tests.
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
import export_clover_led_v17_center as exporter
import make_clover_led_v17_center as maker

OUTPUT = ROOT / 'docs' / 'clover_v17_center_diagnostics.json'
PROBES = {
    'body': (maker.PLATE, 'на_столе_корпус', 'plate'),
    'led_resistor_coupon': (maker.LED_TEST, 'на_столе_LED_фрагмент', 'plate'),
    'individual_body': (maker.PLATE, 'на_столе_корпус', 'individual'),
    'individual_led_resistor_coupon': (maker.LED_TEST, 'на_столе_LED_фрагмент', 'individual'),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect(probes: Path, slices: Path) -> dict:
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding='utf-8') != expected:
            raise ValueError(f'Generated scene missing or stale: {path}')
    scenes = {scene: {o.name: o for o in exporter.build_objects(scene)}
              for scene in (maker.PLATE, maker.LED_TEST)}
    report = {
        'diagnostic_only': 'Four generic Cura WASM single-mesh virtual slices. G-code discarded. '
                           'NOT a physical print, fit, retainer, electrical or assembly test.',
        'interpretation': 'The two plate-position STL meshes and two XY-centered individual STLs '
                          'are sliced separately. Engine statuses and warnings are retained. '
                          'None proves deposited widths, dimensions or removable supports.',
        'source_v16_center_sha256': maker.SOURCE_SHA256,
        'reference_stl_sha256': maker.REFERENCE_SHA256,
        'scenes_sha256': {path.name: sha(path.read_bytes()) for path in maker.outputs()},
        '3mf_sha256': {dest.name: sha(dest.read_bytes()) for _, dest, _, _, _ in exporter.LAYOUTS},
        'probes': {},
    }
    for label, (scene, name, variant) in PROBES.items():
        obj = scenes[scene][name]
        if variant == 'plate':
            mesh = (probes / f'v17_center_{label}.stl').read_bytes()
            expected = export_stl([obj])
        else:
            layout = next(row for row in exporter.LAYOUTS if row[0] == scene)
            mesh = (layout[4] / (layout[2][name] + '.stl')).read_bytes()
            expected = exporter.individual_stl(obj)
        actual_hash = oriented_facet_sha256(mesh)
        if actual_hash != oriented_facet_sha256(expected):
            raise ValueError(f'{label}: slice mesh differs from the current scene')
        report['probes'][label] = collect_one(slices, label, 'buildplate', mesh,
                                               actual_hash, scene.name, name)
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
