"""Export V14's individual unsliced parts and fit coupons, never the assembly.

An electronic circuit, real switch shape, insulation, snap flex, accessible
supports, durability and physical printability remain unverified.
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
import export_clover_led_v12_centered as v12
import make_clover_led_v11_slim as v11
import make_clover_led_v14_side as maker

EXAMPLES = ROOT / 'examples'
PRINT_3MF = EXAMPLES / 'clover_45_V14_SIDE_SEPARATE_PARTS.3mf'
BUTTON_3MF = EXAMPLES / 'clover_45_V14_SIDE_BUTTON_SPRING_TEST.3mf'
LED_3MF = EXAMPLES / 'clover_45_V14_SIDE_LED_INTERNAL_TEST.3mf'
SLIDER_3MF = EXAMPLES / 'clover_45_V14_SIDE_SLIDER_SWITCH_TEST.3mf'
HOLDER_3MF = EXAMPLES / 'clover_45_V14_SIDE_HOLDER_LID_TEST.3mf'
THREAD_3MF = EXAMPLES / 'clover_45_V14_SIDE_THREE_THREAD_TESTS.3mf'

PRINT_NAMES = dict(v12.PRINT_NAMES)
PRINT_NAMES['на_столе_корпус'] = '01_V14_BODY_BACK_ON_BED_INTERNAL_LED_SNAPS'
for direction, english, _angle, _color in v11.KEYS:
    PRINT_NAMES[f'на_столе_пружина_{direction}'] = f'SPRING_{english.upper()}_V14_BEVELED_ROOT'
BUTTON_NAMES = {'на_столе_фрагмент': '01_BODY_BUTTON_WEDGE_COUPON',
                'на_столе_сердце': '02_HEART_COUPON',
                'на_столе_пружина': '03_SPRING_BEVELED_ROOT'}
LED_NAMES = {'на_столе_LED_фрагмент': '01_BODY_INTERNAL_LED_AND_RESISTOR_COUPON',
             'на_столе_LED_калибр': '02_APPROXIMATE_LED_GAUGE_NOT_ELECTRONIC'}
SLIDER_NAMES, HOLDER_NAMES, THREAD_NAMES = dict(v12.SLIDER_NAMES), dict(v12.HOLDER_NAMES), dict(v12.THREAD_NAMES)
DESCRIPTION = ('V14 SIDE is an UNPRINTED experimental prototype, not a validated product. '
               'Print BODY BACK ON BED. LED lies horizontally and uses two internal flexing '
               'latches; their material, force, assembly and durability are unverified. '
               'The battery-bay roof is flat. The LED, resistor, wiring, insulation and '
               'actual switch contacts are not included and NOT validated. '
               'Small clearances and possible inaccessible supports require printed coupons '
               'and slicer inspection before assembly without power. '
               'Screw thread is custom P3 x 0.8, NOT ISO M3. '
               'Separate parts only, no G-code or printer settings.')
LAYOUTS = (
    (maker.PLATE, PRINT_3MF, PRINT_NAMES, 'V14 SIDE - 13 SEPARATE EXPERIMENTAL PARTS'),
    (maker.BUTTON, BUTTON_3MF, BUTTON_NAMES, 'V14 BUTTON AND BEVELED ROOT SPRING'),
    (maker.LED, LED_3MF, LED_NAMES, 'V14 INTERNAL LED SEAT AND NOMINAL GAUGE'),
    (maker.SLIDER, SLIDER_3MF, SLIDER_NAMES, 'V14 CENTERED SLIDER AND ASSUMED LEVER'),
    (maker.HOLDER, HOLDER_3MF, HOLDER_NAMES, 'V14 HOLDER CLIPS AND LID COUPON'),
    (maker.THREAD, THREAD_3MF, THREAD_NAMES, 'V14 THREE CUSTOM THREADS'),
)
PROBE_OBJECTS = {
    'body': (maker.PLATE, 'на_столе_корпус'),
    'lid': (maker.PLATE, 'на_столе_крышка'),
    'slider': (maker.PLATE, 'на_столе_ползунок'),
    'heart': (maker.PLATE, 'на_столе_сердце_верх'),
    'spring': (maker.BUTTON, 'на_столе_пружина'),
    'button_body': (maker.BUTTON, 'на_столе_фрагмент'),
    'slider_lid': (maker.SLIDER, 'на_столе_фрагмент_щели'),
    'slider_gauge': (maker.SLIDER, 'на_столе_калибр_рычага'),
    'led_body': (maker.LED, 'на_столе_LED_фрагмент'),
    'led_gauge': (maker.LED, 'на_столе_LED_калибр'),
    'holder_body': (maker.HOLDER, 'на_столе_фрагмент_отсека'),
    'holder_lid': (maker.HOLDER, 'на_столе_фрагмент_крышки'),
    'holder_gauge': (maker.HOLDER, 'на_столе_имитация'),
    'screw': (maker.THREAD, 'на_столе_винт_1'),
    **{f'thread_{i}': (maker.THREAD, f'на_столе_блок_{i}') for i in (1,2,3)},
}


def verify_sources():
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding='utf-8') != expected:
            raise ValueError(f'Scene missing or stale: {path}')
    if maker.REFERENCE.read_bytes() != maker.ELECTRONICS.read_bytes():
        raise ValueError('Assembly reference STL differs from supplied source')


def build_objects(path: Path, **overrides):
    result = build(path.read_text(encoding='utf-8'), base_dir=path.parent,
                   overrides=overrides, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    return result.visible_solids()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='compare existing 3MF geometry and metadata')
    parser.add_argument('--probe', type=Path, help='write temporary individual diagnostic STLs')
    parser.add_argument('--switch-width', type=float, help='measured lever width in mm (0.6–1.8)')
    parser.add_argument('--switch-x', type=float, help='measured midpoint X in scene (3.3–3.7 mm)')
    parser.add_argument('--switch-stroke', type=float, help='measured total travel in mm (0.2–2.4)')
    parser.add_argument('--thread-gap', type=float, choices=(.15,.20,.25), help='radial thread clearance')
    parser.add_argument('--variant-dir', type=Path, help='separate output directory for parameter variants')
    args = parser.parse_args()
    options = {'switch_width': args.switch_width, 'switch_x': args.switch_x,
               'switch_stroke': args.switch_stroke, 'thread_gap': args.thread_gap}
    overrides = {key: value for key,value in options.items() if value is not None}
    if bool(overrides) != bool(args.variant_dir):
        parser.error('use --variant-dir together with at least one parameter override')
    if args.variant_dir and (args.check or args.probe):
        parser.error('variant export cannot be combined with --check or --probe')
    if args.switch_width is not None and not .6 <= args.switch_width <= 1.8:
        parser.error('--switch-width must be 0.6–1.8 mm; otherwise redesign')
    if args.switch_x is not None and not 3.3 <= args.switch_x <= 3.7:
        parser.error('--switch-x must be 3.3–3.7 mm; otherwise redesign')
    if args.switch_stroke is not None and not .2 <= args.switch_stroke <= 2.4:
        parser.error('--switch-stroke must be 0.2–2.4 mm; otherwise redesign')
    width = args.switch_width if args.switch_width is not None else 1.0
    x = args.switch_x if args.switch_x is not None else 3.5
    stroke = args.switch_stroke if args.switch_stroke is not None else 2.0
    if args.variant_dir and stroke > 3 - width - 2 * abs(x - 3.5) + 1e-9:
        parser.error('stroke/width/X do not fit the assumed 3-mm envelope; measure and redesign')
    verify_sources()
    if args.variant_dir:
        args.variant_dir.mkdir(parents=True,exist_ok=True)
        gap = args.thread_gap if args.thread_gap is not None else .20
        description = DESCRIPTION + (f' Variant: lever width {width:g} mm, midpoint X {x:g} mm, '
                                     f'total stroke {stroke:g} mm, radial thread gap {gap:g} mm.')
        for scene,names,suffix in ((maker.PLATE,PRINT_NAMES,'PARTS'),(maker.SLIDER,SLIDER_NAMES,'SLIDER_TEST')):
            dest = args.variant_dir / f'clover_V14_SIDE_VARIANT_{suffix}.3mf'
            dest.write_bytes(make_3mf(build_objects(scene,**overrides),names,'V14 SIDE PARAMETER VARIANT',description))
            print('Wrote',dest)
        return 0
    ok, scenes = True, {}
    for source,dest,names,title in LAYOUTS:
        objects = build_objects(source)
        scenes[source] = {o.name:o for o in objects}
        data = make_3mf(objects,names,title,DESCRIPTION)
        if args.check:
            good = dest.is_file() and same_3mf(dest.read_bytes(),data)
            ok &= good
            print(('Up to date: ' if good else 'Out of date: ') + str(dest))
        else:
            dest.write_bytes(data)
            print(f'Wrote {dest} ({len(data)} bytes)')
    if args.probe:
        args.probe.mkdir(parents=True,exist_ok=True)
        (args.probe/'NOT_FOR_PRINTING.txt').write_text('Individual CAD diagnostics, not print plates or safe parts.\n',encoding='utf-8')
        for label,(scene,name) in PROBE_OBJECTS.items():
            path = args.probe/f'clover45_v14_{label}_probe.stl'
            path.write_bytes(export_stl([scenes[scene][name]]))
            print('Wrote diagnostic mesh',path)
    return 0 if ok else 1
if __name__ == '__main__': raise SystemExit(main())
