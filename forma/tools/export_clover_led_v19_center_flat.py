"""Export V19 flat-center printable parts and route coupon, never electronics.

These are unsliced prototypes. Geometry alone does not validate the real wire
endpoints, soldering, insulation, snap flexibility, retention or support removal.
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
from export_clover_led_v16_corrections import individual_stl, same_stl
import make_clover_led_v19_center_flat as maker

EXAMPLES = maker.EXAMPLES
INDIVIDUALS = EXAMPLES / 'clover_V19_CENTER_FLAT_individual_parts'
TEST_STLS = INDIVIDUALS / 'ROUTE_FIT_TEST'
PRINT_NAMES = {
    'на_столе_корпус': '01_V19_FLAT_BODY_FACE_ON_BED',
    'на_столе_крышка': '02_LID_BACK_ON_BED',
    'на_столе_ползунок': '03_SLIDER_ASSUMED_SWITCH',
    'на_столе_винт1': '04_CUSTOM_P3_08_SCREW_1_NOT_ISO_M3',
    'на_столе_винт2': '05_CUSTOM_P3_08_SCREW_2_NOT_ISO_M3',
}
TEST_NAMES = {
    'на_столе_пробник': '01_V19_LED_AND_ROUTE_BODY_COUPON',
    'на_столе_LED_калибр': '02_NOMINAL_LED_GAUGE_NO_PINS_NOT_ELECTRONICS',
    'на_столе_резистор_калибр': '03_RESISTOR_GAUGE_NOT_ELECTRONICS',
}
DESCRIPTION = (
    'Unprinted V19 CENTER FLAT prototype, millimeters assumed. The flat front '
    'has a 5.1-mm LED opening; no hearts or external LED boss. Separate internal '
    'routing from the switch end is based on hypothetical wires and contacts. '
    'Reference has no wires. Actual straight LED leads hit the holder. '
    'Soldering, real terminals, wire insulation, tolerances, retention, clip '
    'flexibility and physical fit are not validated. Test unpowered first. '
    'Custom P3 x 0.8 is NOT ISO M3. No electronics, G-code or printer profile.'
)
LAYOUTS = (
    (maker.PLATE, EXAMPLES / 'clover_V19_CENTER_FLAT_SEPARATE_PARTS.3mf', PRINT_NAMES,
     'V19 CENTER FLAT - FIVE SEPARATE PROTOTYPE PARTS', INDIVIDUALS),
    (maker.COUPON, EXAMPLES / 'clover_V19_CENTER_FLAT_ROUTE_FIT_TEST.3mf', TEST_NAMES,
     'V19 CENTER FLAT - ROUTE AND LED COUPON WITH TWO ASSUMED GAUGES', TEST_STLS),
)


def build_objects(path: Path):
    result = build(path.read_text(encoding='utf-8'), base_dir=path.parent, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    return result.visible_solids()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='compare exports without writing')
    parser.add_argument('--probe', type=Path, help='write diagnostic meshes to a temporary directory')
    args = parser.parse_args()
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
        if {obj.name for obj in objects} != set(names):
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
            data = individual_stl(obj)
            if args.check:
                same = target.is_file() and same_stl(target.read_bytes(), data)
                good &= same
                if not same:
                    print('Out of date:', target, flush=True)
            else:
                target.write_bytes(data)
        print(f'{scene.name}: {len(objects)} separate STL files', flush=True)
        if args.probe:
            name, diagnostic = (('на_столе_корпус', 'v19_flat_body.stl') if scene == maker.PLATE
                                else ('на_столе_пробник', 'v19_flat_route_coupon.stl'))
            obj = next(obj for obj in objects if obj.name == name)
            path = args.probe / diagnostic
            path.write_bytes(export_stl([obj]))
            print('Diagnostic:', path, flush=True)
    return 0 if good else 1


if __name__ == '__main__':
    raise SystemExit(main())
