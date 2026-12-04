"""Export separate V16 print parts and coupons, not the electronics assemblies.

These are unsliced experimental meshes. They do not validate wiring, material
strength, flexure, real dimensions, electrical insulation or removable supports.
"""
from __future__ import annotations

import argparse
from copy import copy
import hashlib
from pathlib import Path
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.geometry import export_stl
from forma.run import build
from export_clover_led_v11_slim import make_3mf, same_3mf
import export_clover_led_v12_centered as v12
import export_clover_led_v15_dual as v15
import make_clover_led_v16_corrections as maker

EXAMPLES = maker.EXAMPLES
INDIVIDUALS = EXAMPLES / 'clover_V16_individual_parts'

SIDE_PRINT = {key: value.replace('_V15_', '_V16_') for key, value in v15.PRINT_NAMES.items()}
SIDE_PRINT['на_столе_корпус'] = '01_V16_SIDE_BODY_BACK_ON_BED'
CENTER_PRINT = dict(v12.PRINT_NAMES)
CENTER_PRINT['на_столе_корпус'] = '01_V16_CENTER_BODY_FACE_ON_BED_FROM_V12'
LED_RES_NAMES = {
    'на_столе_LED_фрагмент': '01_SIDE_LED_AND_LONG_RESISTOR_COUPON',
    'на_столе_LED_калибр': '02_LED_GAUGE_WITHOUT_PINS_NOT_ELECTRONIC',
    'на_столе_резистор_калибр': '03_RESISTOR_GAUGE_NOT_ELECTRONIC',
}
EAR_NAMES = {'на_столе_ушко': '01_CENTER_LUG_AND_DIAMOND_COUPON'}
DESCRIPTION = (
    'Unprinted V16 prototype, millimeters assumed. SIDE: LED enters from the open '
    'bay and shares a cavity with the upper heart; it is not an insulation barrier. '
    'CENTER: V12 unchanged apart from lug position/clearance and the lug diamond. '
    'Physical printing, fit, snap flex, supports, wire routing, connections and '
    'electrical insulation are NOT validated. Test unpowered coupons first. '
    'Custom P3 x 0.8 thread is NOT ISO M3. No electronics, G-code or profile.'
)


def layouts():
    rows = []
    for kind, definitions in (
        ('side', (
            ('print_plate', 'SEPARATE_PARTS', SIDE_PRINT, '13 SEPARATE PARTS'),
            ('button_test', 'BUTTON_TEST', v15.BUTTON_NAMES, 'BUTTON AND SPRING'),
            ('wall_test', 'HEART_BAY_WALL_TEST', v15.WALL_NAMES, 'LOWER HEART AND BAY WALL'),
            ('led_resistor_test', 'LED_RESISTOR_INTERNAL_TEST', LED_RES_NAMES, 'INSIDE LED AND RESISTOR COUPON'),
            ('slider_test', 'SLIDER_TEST', v15.SLIDER_NAMES, 'SLIDER AND ASSUMED LEVER'),
            ('holder_test', 'HOLDER_LID_TEST', v15.HOLDER_NAMES, 'HOLDER AND LID'),
        )),
        ('center', (
            ('print_plate', 'SEPARATE_PARTS', CENTER_PRINT, '13 SEPARATE PARTS FROM V12'),
            ('ear_test', 'LUG_DIAMOND_TEST', EAR_NAMES, 'CENTERED LUG AND DIAMOND'),
            ('button_test', 'BUTTON_TEST', v12.BUTTON_NAMES, 'BUTTON AND TWO ALTERNATIVE SPRINGS'),
            ('led_test', 'LED_TEST', v12.LED_NAMES, 'V12 LED SEAT'),
            ('slider_test', 'SLIDER_TEST', v12.SLIDER_NAMES, 'SLIDER AND ASSUMED LEVER'),
            ('holder_test', 'HOLDER_LID_TEST', v12.HOLDER_NAMES, 'HOLDER AND LID'),
            ('resistor_test', 'RESISTOR_TEST', v12.RESISTOR_NAMES, 'V12 RESISTOR POCKET'),
        )),
    ):
        for scene_suffix, file_suffix, names, title in definitions:
            scene = EXAMPLES / f'clover_keychain_led_v16_{kind}_{scene_suffix}.forma'
            dest = EXAMPLES / f'clover_V16_{kind.upper()}_{file_suffix}.3mf'
            rows.append((kind, scene, dest, names, f'V16 {kind.upper()} - {title}'))
    rows.append(('common', EXAMPLES / 'clover_keychain_led_v16_thread_test.forma',
                 EXAMPLES / 'clover_V16_COMMON_THREAD_TEST.3mf', v12.THREAD_NAMES,
                 'V16 - THREE CUSTOM P3 x 0.8 THREAD COUPONS'))
    return tuple(rows)


LAYOUTS = layouts()


def build_objects(path: Path):
    result = build(path.read_text(encoding='utf-8'), base_dir=path.parent, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    return result.visible_solids()


def individual_stl(obj) -> bytes:
    # Retain the intended print orientation and Z height, but center every
    # individual STL around XY=0 so it is convenient to import on its own.
    part = copy(obj)
    b = part.manifold.bounding_box()
    part.manifold = part.manifold.translate([-(b[0]+b[3])/2, -(b[1]+b[4])/2, 0])
    return export_stl([part])


def canonical_stl_signature(data: bytes) -> tuple:
    """Compare binary STLs without depending on the kernel's facet order.

    Retain the header, every float32 vertex and normal, winding and facet
    attributes. Only the ordering of facets and cyclic triangle rotations are
    ignored. There is no tolerance, mesh repair or implicit unit conversion.
    """
    if len(data) < 84:
        raise ValueError('Truncated binary STL header')
    count = struct.unpack_from('<I', data, 80)[0]
    if not count or len(data) != 84 + 50 * count:
        raise ValueError('Invalid binary STL length or facet count')
    dtype = np.dtype([('normal', '<f4', (3,)), ('vertices', '<f4', (3, 3)),
                      ('attributes', '<u2')])
    facets = np.frombuffer(data, dtype=dtype, count=count, offset=84)
    vertices, normals = facets['vertices'].copy(), facets['normal'].copy()
    if not np.isfinite(vertices).all() or not np.isfinite(normals).all():
        raise ValueError('Non-finite binary STL')
    vertices[vertices == 0] = 0
    normals[normals == 0] = 0
    first = np.lexsort((vertices[:, :, 2], vertices[:, :, 1], vertices[:, :, 0]), axis=1)[:, 0]
    cyclic = (first[:, None] + np.array([0, 1, 2])) % 3
    vertices = np.take_along_axis(vertices, cyclic[:, :, None], axis=1).reshape(-1, 9)
    records = np.column_stack((vertices, normals, facets['attributes'])).astype('<f4', copy=False)
    order = np.lexsort(tuple(records[:, i] for i in range(records.shape[1] - 1, -1, -1)))
    digest = hashlib.sha256(np.ascontiguousarray(records[order]).tobytes()).hexdigest()
    return data[:80], count, digest


def same_stl(actual: bytes, expected: bytes) -> bool:
    try:
        return canonical_stl_signature(actual) == canonical_stl_signature(expected)
    except (ValueError, struct.error, OverflowError):
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='compare all exported files without rewriting')
    ap.add_argument('--probe', type=Path, help='write diagnostic STL meshes to a temporary directory')
    args = ap.parse_args()
    for path, content in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding='utf-8') != content:
            raise ValueError(f'Generated scene missing or stale: {path}')
    if args.probe:
        args.probe.mkdir(parents=True, exist_ok=True)
        (args.probe / 'NOT_FOR_PRINTING.txt').write_text(
            'Diagnostic meshes only, not printer profiles or physical tests.\n', encoding='utf-8')
    good = True
    for kind, scene, dest, names, title in LAYOUTS:
        objects = build_objects(scene)
        data = make_3mf(objects, names, title, DESCRIPTION)
        if args.check:
            same = dest.is_file() and same_3mf(dest.read_bytes(), data)
            good &= same
            print(('Up to date: ' if same else 'Out of date: ') + str(dest), flush=True)
        else:
            dest.write_bytes(data)
            print('Wrote', dest, len(data), 'bytes', flush=True)
        if kind != 'common' and scene.stem.endswith('_print_plate'):
            directory = INDIVIDUALS / kind.upper()
            if not args.check:
                directory.mkdir(parents=True, exist_ok=True)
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
            print(f'{kind}: {len(objects)} separate STL files', flush=True)
        if args.probe:
            probe_targets = {
                ('side', 'print_plate'): 'на_столе_корпус',
                ('side', 'button_test'): 'на_столе_фрагмент',
                ('side', 'led_resistor_test'): 'на_столе_LED_фрагмент',
                ('side', 'wall_test'): 'на_столе_фрагмент',
                ('center', 'print_plate'): 'на_столе_корпус',
                ('center', 'ear_test'): 'на_столе_ушко',
                ('center', 'button_test'): 'на_столе_фрагмент',
            }
            for (expected_kind, suffix), name in probe_targets.items():
                if kind == expected_kind and scene.stem.endswith('_' + suffix):
                    obj = next(o for o in objects if o.name == name)
                    path = args.probe / f'v16_{kind}_{suffix}.stl'
                    path.write_bytes(export_stl([obj]))
                    print('Diagnostic', path, flush=True)
    return 0 if good else 1


if __name__ == '__main__':
    raise SystemExit(main())
