"""Export V18 CENTER as separate unsliced 3MF/STL parts and a fit coupon.

No physical fit, strength, assembly or electrical safety is demonstrated.
The separate assembly scene and its reference electronics must not be printed.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.geometry import export_stl
from forma.run import build
from export_clover_led_v11_slim import make_3mf, same_3mf
from export_clover_led_v16_corrections import CENTER_PRINT, individual_stl, same_stl
import make_clover_led_v18_center as maker

EXAMPLES = maker.EXAMPLES
INDIVIDUALS = EXAMPLES / 'clover_V18_CENTER_individual_parts'
TEST_STLS = INDIVIDUALS / 'LED_RESISTOR_TEST'
PRINT_NAMES = dict(CENTER_PRINT)
PRINT_NAMES['на_столе_корпус'] = '01_V18_CENTER_BODY_FACE_ON_BED'
TEST_NAMES = {
    'на_столе_LED_фрагмент': '01_V18_LED_RESISTOR_BODY_COUPON',
    'на_столе_LED_калибр': '02_NOMINAL_LED_GAUGE_NO_PINS_NOT_ELECTRONICS',
    'на_столе_резистор_калибр': '03_RESISTOR_GAUGE_NOT_ELECTRONICS',
}
DESCRIPTION = (
    'Unprinted V18 CENTER prototype. Reference LED head is 2 mm above holder; '
    'the short bent leads and wires in the assembly are only schematic. '
    'Full straight reference leads intersect the holder. No complete wiring, '
    'soldering, real LED dimensions, insulation or safe assembly is proven. '
    'The 5.1-mm exit nominally captures a 5.2-mm flange by 0.05 mm radially; '
    'fit, snap deformation and retention are not validated. Test without power. '
    'Millimeters assumed. No electronics, G-code, printer profile or supports.'
)
LAYOUTS = (
    (maker.PLATE, EXAMPLES / 'clover_V18_CENTER_SEPARATE_PARTS.3mf', PRINT_NAMES,
     'V18 CENTER - 13 SEPARATE PROTOTYPE PARTS', INDIVIDUALS),
    (maker.LED_TEST, EXAMPLES / 'clover_V18_CENTER_LED_RESISTOR_TEST.3mf', TEST_NAMES,
     'V18 CENTER - LED AND RESISTOR FIT COUPON, TWO ASSUMED GAUGES', TEST_STLS),
)


def build_objects(path: Path):
    result = build(path.read_text(encoding='utf-8'), base_dir=path.parent, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    return result.visible_solids()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='compare files without rewriting')
    ap.add_argument('--probe', type=Path, help='write diagnostic STL meshes to this directory')
    args = ap.parse_args()
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding='utf-8') != expected:
            raise ValueError(f'Generated scene missing or stale: {path}')
    if args.probe:
        args.probe.mkdir(parents=True, exist_ok=True)
        (args.probe / 'NOT_FOR_PRINTING.txt').write_text(
            'Diagnostic meshes only. No physical fit, printer profile or G-code.\n', encoding='utf-8')
    good = True
    for scene, dest, names, title, directory in LAYOUTS:
        objects = build_objects(scene)
        if {o.name for o in objects} != set(names):
            raise ValueError(f'Unexpected solids in {scene.name}')
        data = make_3mf(objects, names, title, DESCRIPTION)
        if args.check:
            same = dest.is_file() and same_3mf(dest.read_bytes(), data)
            good &= same
            print(('Up to date: ' if same else 'Out of date: ') + str(dest), flush=True)
            expected = {v + '.stl' for v in names.values()}
            actual = {p.name for p in directory.glob('*.stl')}
            if expected != actual:
                print(f'STL list differs in {directory}: expected {expected}, found {actual}', flush=True)
                good = False
        else:
            dest.write_bytes(data)
            directory.mkdir(parents=True, exist_ok=True)
            print('Wrote', dest, len(data), 'bytes', flush=True)
        for obj in objects:
            target = directory / (names[obj.name] + '.stl')
            mesh = individual_stl(obj)
            if args.check:
                same = target.is_file() and same_stl(target.read_bytes(), mesh)
                good &= same
                if not same:
                    print('Out of date:', target, flush=True)
            else:
                target.write_bytes(mesh)
        print(f'{scene.name}: {len(objects)} separate STL files', flush=True)
        if args.probe:
            name, diagnostic = (('на_столе_корпус', 'v18_center_body.stl') if scene == maker.PLATE
                                else ('на_столе_LED_фрагмент', 'v18_center_led_resistor_coupon.stl'))
            obj = next(o for o in objects if o.name == name)
            path = args.probe / diagnostic
            path.write_bytes(export_stl([obj]))
            print('Diagnostic:', path, flush=True)
    return 0 if good else 1


if __name__ == '__main__':
    raise SystemExit(main())
