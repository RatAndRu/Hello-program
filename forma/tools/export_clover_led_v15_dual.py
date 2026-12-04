"""Export the two unsliced V15 print layouts and mechanical fit coupons.

The assembly scene is never printed. No G-code, physical print, contacts,
wiring, removable supports or reliable snap deformation is implied.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'tools')]
from forma.geometry import export_stl
from forma.run import build
from export_clover_led_v11_slim import make_3mf, same_3mf
import export_clover_led_v14_side as v14
import make_clover_led_v15_dual as maker

PRINT_NAMES = dict(v14.PRINT_NAMES)
PRINT_NAMES['на_столе_корпус'] = '01_V15_BODY_BACK_ON_BED_EXPERIMENTAL'
for key in list(PRINT_NAMES):
    PRINT_NAMES[key] = PRINT_NAMES[key].replace('_V14_', '_V15_')
BUTTON_NAMES = dict(v14.BUTTON_NAMES)
WALL_NAMES = {'на_столе_фрагмент':'01_LOWER_HEART_AND_BAY_WALL_COUPON',
              'на_столе_сердце':'02_EXPERIMENTAL_HEART',
              'на_столе_пружина':'03_EXPERIMENTAL_SPRING'}
LED_NAMES = {'на_столе_LED_фрагмент':'01_LED_SEAT_WITH_INTEGRAL_SNAPS_COUPON',
             'на_столе_LED_калибр':'02_APPROXIMATE_LED_GAUGE_NOT_ELECTRONIC'}
SLIDER_NAMES = dict(v14.SLIDER_NAMES)
HOLDER_NAMES = dict(v14.HOLDER_NAMES)
THREAD_NAMES = dict(v14.THREAD_NAMES)

DESCRIPTION = ('Unprinted V15 dual-layout experimental clover. All units assumed millimeters. '
               'Print separate parts only, body rear face on bed. The 0.65 mm curved partitions, '
               'narrower heart feet, enclosed LED retention, switch and all support removal require '
               'physical tests. 0.4 mm grooves do not control the slicer seam. '
               'LEDs, battery and resistor are not print parts; wiring, contacts and electrical '
               'insulation are NOT designed or validated. Start with unpowered test coupons. '
               'Custom P3 x 0.8 thread is NOT ISO M3. No G-code or printer profile included.')


def layouts():
    out = []
    for kind in ('side','center'):
        prefix=f'clover_keychain_led_v15_{kind}'
        for scene_suffix, file_suffix, names, title in (
            ('print_plate','SEPARATE_PARTS',PRINT_NAMES,'13 SEPARATE PARTS'),
            ('button_test','BUTTON_TEST',BUTTON_NAMES,'UPPER BUTTON AND SPRING COUPON'),
            ('wall_test','HEART_BAY_WALL_TEST',WALL_NAMES,'LOWER HEART AND WALL COUPON'),
            ('led_test','LED_TEST',LED_NAMES,'LED SEAT AND GAUGE'),
            ('slider_test','SLIDER_TEST',SLIDER_NAMES,'SLIDER AND ASSUMED LEVER'),
            ('holder_test','HOLDER_LID_TEST',HOLDER_NAMES,'HOLDER AND LID COUPON'),
        ):
            scene=maker.EXAMPLES/f'{prefix}_{scene_suffix}.forma'
            dest=maker.EXAMPLES/f'clover_V15_{kind.upper()}_{file_suffix}.3mf'
            out.append((kind,scene,dest,names,f'V15 {kind.upper()} - {title}'))
    out.append(('common',maker.EXAMPLES/'clover_keychain_led_v15_thread_test.forma',
                maker.EXAMPLES/'clover_V15_COMMON_THREAD_TEST.3mf',THREAD_NAMES,
                'V15 - CUSTOM PRINTED THREAD COUPONS'))
    return tuple(out)

LAYOUTS = layouts()


def verify_sources():
    for path, text in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding='utf-8') != text:
            raise ValueError(f'Generated scene missing or stale: {path}')
    if maker.REFERENCE.read_bytes() != maker.v14.ELECTRONICS.read_bytes():
        raise ValueError('Reference STL does not match original electronics')


def build_objects(path: Path):
    result=build(path.read_text(encoding='utf-8'),base_dir=path.parent,analyze_model=False)
    if not result.ok: raise ValueError(result.error)
    return result.visible_solids()


def main() -> int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check',action='store_true')
    ap.add_argument('--probe',type=Path,help='write diagnostic individual STL meshes to this directory')
    args=ap.parse_args();verify_sources();ok=True
    if args.probe:
        args.probe.mkdir(parents=True,exist_ok=True)
        (args.probe/'NOT_FOR_PRINTING.txt').write_text('Individual diagnostic meshes, not prepared build plates.\n')
    for kind,scene,dest,names,title in LAYOUTS:
        objects=build_objects(scene)
        data=make_3mf(objects,names,title,DESCRIPTION)
        if args.check:
            good=dest.is_file() and same_3mf(dest.read_bytes(),data)
            ok &= good
            print(('Up to date: ' if good else 'Out of date: ')+str(dest),flush=True)
        else:
            dest.write_bytes(data);print('Wrote',dest,len(data),'bytes',flush=True)
        if args.probe and kind!='common':
            suffix=scene.stem.removeprefix(f'clover_keychain_led_v15_{kind}_')
            if suffix in ('print_plate','led_test','wall_test'):
                chosen={'print_plate':'на_столе_корпус',
                        'led_test':'на_столе_LED_фрагмент',
                        'wall_test':'на_столе_фрагмент'}[suffix]
                obj=next(x for x in objects if x.name==chosen)
                path=args.probe/f'v15_{kind}_{suffix}.stl'
                path.write_bytes(export_stl([obj]));print('Diagnostic',path,flush=True)
    return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())
