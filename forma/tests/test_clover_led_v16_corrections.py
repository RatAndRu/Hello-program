"""CAD/mesh regressions for V16, NOT physical or electrical qualification."""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import json
import struct
import sys
import unittest
from xml.etree import ElementTree as ET
import zipfile

import manifold3d as mf
import numpy as np
import trimesh
try:
    import lib3mf
except ImportError:
    lib3mf = None
try:
    import igl.copyleft.cgal as cgal
except ImportError:
    cgal = None

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.run import build
from export_clover_led_threaded_prototype import CORE
import export_clover_led_v16_corrections as exp
import make_clover_led_v16_corrections as maker


def built(path: Path, **overrides):
    r = build(path.read_text(encoding='utf-8'), base_dir=path.parent,
              overrides=overrides, analyze_model=False)
    if not r.ok:
        raise AssertionError(r.error)
    return r


def from_text(text: str):
    r = build(text, base_dir=maker.EXAMPLES, analyze_model=False)
    if not r.ok:
        raise AssertionError(r.error)
    return r


def vol(m):
    return abs(m.volume())


def overlap(a, b):
    return vol(a ^ b)


def difference(a, b):
    return vol(a - b) + vol(b - a)


def bounds(solid):
    return np.asarray(solid.bounding_box()).reshape(2, 3)


def extents(solid):
    return np.diff(bounds(solid), axis=0)[0]


def cube(low, high):
    return mf.Manifold.cube([high[i]-low[i] for i in range(3)]).translate(low)


def y_crossings(solid, z, x):
    out = []
    for poly in solid.slice(float(z)).to_polygons():
        for a, b in zip(poly, np.roll(poly, -1, axis=0)):
            if (a[0] <= x < b[0]) or (b[0] <= x < a[0]):
                out.append(a[1] + (b[1]-a[1])*(x-a[0])/(b[0]-a[0]))
    return sorted(out)


class CorrectedV16Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.new = {k: built(p) for k, p in maker.ASSEMBLIES.items()}
        cls.old = {'side': built(maker.SIDE_SOURCE), 'center': built(maker.CENTER_SOURCE)}
        cls.layouts = {scene: built(scene) for _, scene, _, _, _ in exp.LAYOUTS}

    def obj(self, which, name, *, old=False):
        scene = self.old[which] if old else self.new[which]
        return scene.scene.objects[name].manifold

    def test_01_pinned_inputs_and_editable_outputs(self):
        for path, sha in ((maker.SIDE_SOURCE, maker.SIDE_SOURCE_SHA256),
                          (maker.CENTER_SOURCE, maker.CENTER_SOURCE_SHA256)):
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), sha)
        generated = maker.outputs()
        self.assertEqual(len(generated), 16)
        for path, text in generated.items():
            self.assertEqual(path.read_text(encoding='utf-8'), text, path.name)
        side = maker.ASSEMBLIES['side'].read_text(encoding='utf-8')
        center = maker.ASSEMBLIES['center'].read_text(encoding='utf-8')
        self.assertIn('import file=clover_v15_reference_electronics.stl', side)
        self.assertIn('import file=clover_v12_reference_electronics.stl', center)
        self.assertIn('СООБЩАЕТСЯ с карманом верхнего сердца', side)
        self.assertIn('ОСНОВА — ИМЕННО V12', center)
        for kind in ('side', 'center'):
            self.assertEqual(len(self.new[kind].visible_solids()), 17)
            for _, scene, _, _, _ in exp.LAYOUTS:
                if scene != exp.LAYOUTS[-1][1]:
                    self.assertNotIn('import file=', scene.read_text(encoding='utf-8'), scene.name)

    def test_02_center_is_exactly_v12_except_lug_and_lug_groove(self):
        original = self.old['center']
        changed = self.new['center']
        old_names = {x.name for x in original.visible_solids()}
        self.assertEqual(old_names, {x.name for x in changed.visible_solids()})
        for name in old_names - {'корпус_клевера'}:
            self.assertLess(difference(self.obj('center', name), self.obj('center', name, old=True)),
                            1e-6, name)
        for name in ('заготовка_корпуса', 'D_вырез', 'камера', 'карман_резистора',
                     'LED_сквозное', 'LED_буртик_вырез', 'клеймо'):
            self.assertLess(difference(self.obj('center', name), self.obj('center', name, old=True)),
                            1e-6, name)
        body, previous = self.obj('center', 'корпус_клевера'), self.obj('center', 'корпус_клевера', old=True)
        changed_volume = (body - previous) + (previous - body)
        allowed = self.obj('center', 'ушко') + self.obj('center', 'ушко', old=True) + self.obj('center', 'ромб_ушка')
        self.assertGreater(vol(changed_volume), 200)
        self.assertLess(vol(changed_volume - allowed), 1e-5)
        self.assertEqual(len(body.decompose()), 1)
        np.testing.assert_allclose(extents(body), [44.775, 52.3875, 12.0], atol=.002)
        self.assertLess(difference(self.obj('center', 'кольцо_ушка'),
                                   self.obj('center', 'кольцо_ушка', old=True).translate([0, 0, 2.55])), 1e-6)
        self.assertLess(difference(self.obj('center', 'мостик_ушка'),
                                   self.obj('center', 'мостик_ушка', old=True).translate([0, 0, 2.55])), 1e-6)
        ring = bounds(self.obj('center', 'кольцо_ушка'))
        self.assertAlmostEqual(np.mean(ring[:, 0]), 0, delta=1e-7)
        self.assertAlmostEqual(np.mean(ring[:, 2]), -1.8, delta=1e-7)
        bore = mf.Manifold.cylinder(3.4, 2.48, 2.48, 128).translate([0, 25, -3.5])
        self.assertLess(overlap(body, bore), 1e-6)

    def test_03_center_diamond_depth_and_ear_clearance(self):
        text = maker.ASSEMBLIES['center'].read_text(encoding='utf-8')
        cut = 'корпус_клевера = difference [корпус_клевера,ромб_ушка]'
        self.assertEqual(text.count(cut), 1)
        before = from_text(text.replace(cut, 'корпус_клевера = translate [корпус_клевера] offset=[0,0,0]'))
        old = before.scene.objects['корпус_клевера'].manifold
        body = self.obj('center', 'корпус_клевера')
        diamond = self.obj('center', 'ромб_ушка')
        self.assertLess(overlap(diamond, self.obj('center', 'ушко_сырец')), 1e-6)
        self.assertGreater(overlap(diamond, self.obj('center', 'заготовка_корпуса')), 5)
        self.assertGreater(vol(old-body), 5)
        self.assertLess(vol(body-old), 1e-6)
        for x in np.linspace(.03, 8, 50):
            for sx in (-1, 1):
                for sz in (-1, 1):
                    z = -1.8 + sz*5.1*(1-x/8.15)
                    a, b = y_crossings(old, z, sx*x), y_crossings(body, z, sx*x)
                    self.assertTrue(a and b, (x, sx, sz))
                    self.assertGreater(a[-1]-b[-1], .395, (x, sx, sz))
                    self.assertLess(a[-1]-b[-1], .49, (x, sx, sz))
        for press in np.linspace(0, 1, 11):
            heart = self.obj('center', 'лист_верх').translate([0, 0, -float(press)])
            self.assertLess(vol((heart ^ body) - self.obj('center', 'гребень_верх')), 1e-6)

    def test_04_side_logo_and_non_target_parts(self):
        old_logo = self.obj('side', 'клеймо', old=True)
        new_logo = self.obj('side', 'клеймо')
        self.assertLess(difference(new_logo, old_logo.rotate([0, 0, 180])), 1e-6)
        self.assertGreater(difference(new_logo, old_logo), 1)
        old_lid, lid = self.obj('side', 'крышка_клевера', old=True), self.obj('side', 'крышка_клевера')
        delta = (lid-old_lid) + (old_lid-lid)
        self.assertGreater(vol(delta), 1)
        self.assertLess(vol(delta - (old_logo + new_logo)), 1e-6)
        for name in ('ушко', 'макет_LED', 'макет_отсека', 'макет_условного_рычага',
                     'ползунок', 'винт_левый', 'винт_правый',
                     *(f'лист_{d}' for d in ('верх', 'право', 'низ', 'лево')),
                     *(f'пружина_{d}' for d in ('верх', 'право', 'низ', 'лево'))):
            self.assertLess(difference(self.obj('side', name), self.obj('side', name, old=True)), 1e-6, name)

    def test_05_side_LED_continuous_interior_path_conditional_on_snap_flex(self):
        g = lambda n: self.obj('side', n)
        body, led, claws, chamber = (g(n) for n in ('корпус_клевера', 'макет_LED', 'LED_защёлки', 'LED_камера'))
        fixed = body - claws  # NOT a physical flex simulation
        np.testing.assert_allclose(extents(chamber), [5.6, 16.85, 5.6], atol=.01)
        self.assertAlmostEqual(bounds(chamber)[0, 1], 6, delta=1e-6)
        self.assertAlmostEqual(np.mean(bounds(chamber)[:, 2]), -1.9, delta=1e-6)
        self.assertLess(overlap(chamber, fixed), 1e-6)
        self.assertLess(vol(claws-body), 1e-6)
        self.assertLess(overlap(led, body), 1e-6)
        # A small local relief removes a near-coincident edge at the LED/
        # heart-pocket transition. It is absent from the final body and does
        # not remove a snap or obstruct the LED; this is not a physical test.
        cleanup = g('LED_очистка_перехода')
        self.assertLess(overlap(cleanup, body), 1e-6)
        self.assertLess(overlap(cleanup, claws), 1e-6)
        self.assertLess(overlap(cleanup, led), 1e-6)
        self.assertGreater(led.min_gap(body, 1), .045)
        self.assertLess(led.min_gap(body, 1), .06)  # outlet is very tight for FDM
        # Conservative continuous swept convex hulls of actual STL head/lens
        # and each lead. The overlap is split at the 22.85-mm chamber exit.
        head = led ^ cube([-10, 20.8, -10], [10, 35, 10])
        lens = led ^ cube([-10, 22.85, -10], [10, 35, 10])
        pins_raw = led ^ cube([-10, 0, -10], [10, 20.8, 10])
        pins = [p for p in pins_raw.decompose() if vol(p) > 1e-5]
        self.assertEqual(len(pins), 2)
        inside = mf.Manifold.batch_hull([head.translate([0, -14, 0]), head]) ^ cube([-10, 0, -10], [10, 22.85, 10])
        outside = mf.Manifold.batch_hull([lens.translate([0, -14, 0]), lens]) ^ cube([-10, 22.85, -10], [10, 40, 10])
        self.assertLess(overlap(inside, fixed), 1e-6)
        self.assertLess(overlap(outside, fixed), 1e-6)
        for part in pins:
            self.assertLess(overlap(mf.Manifold.batch_hull([part.translate([0, -14, 0]), part]), fixed), 1e-6)
        for part in (head, *pins):
            start = part.translate([0, -14, 0])
            lift = mf.Manifold.batch_hull([start.translate([0, 0, -12]), start])
            self.assertLess(overlap(lift, fixed), 1e-6)
        # Installed heart obstructs the path; real snaps are NOT removed and
        # must bend. This check is deliberately not called an assembly proof.
        self.assertGreater(overlap(led.translate([0, -7, 0]), g('лист_верх')), .1)
        self.assertGreater(overlap(led.translate([0, -3, 0]), claws), .01)
        self.assertLess(overlap(led.translate([0, -.2, 0]), fixed), 1e-6)
        self.assertGreater(overlap(led.translate([0, .2, 0]), fixed), .01)  # stop at flange
        free_pocket = max((g('рез_кнопка_верх')-body).decompose(), key=vol)
        self.assertGreater(overlap(free_pocket, g('LED_канал')), 1)  # not an insulating partition

    def test_06_full_resistor_pocket_and_conditional_path(self):
        g = lambda n: self.obj('side', n)
        body, led, claws, resistor, pocket = (g(n) for n in (
            'корпус_клевера', 'макет_LED', 'LED_защёлки', 'макет_резистора', 'карман_резистора_у_LED'))
        fixed = body-claws
        np.testing.assert_allclose(extents(pocket), [18.4, 2.4, 3.0], atol=1e-6)
        np.testing.assert_allclose(extents(resistor), [16, 2, 2], atol=.001)
        self.assertLess(vol(resistor-pocket), 1e-6)
        self.assertLess(overlap(resistor, body), 1e-6)
        self.assertLess(overlap(resistor, led), 1e-6)
        self.assertGreater(resistor.min_gap(body, 1), .19)
        self.assertGreater(resistor.min_gap(g('ползунок'), 1), .19)
        free_pocket = max((g('рез_кнопка_верх')-body).decompose(), key=vol)
        self.assertGreater(free_pocket.min_gap(pocket, 1), .30)
        # Three conservative swept hulls: body, left lead, right lead. Holder,
        # slider and heart are not installed during this *conditional* path.
        parts = [resistor ^ cube([lo, 0, -10], [hi, 30, 10])
                 for lo, hi in ((-10, .29), (.29, 6.31), (6.31, 15))]
        for part in parts:
            start = part.translate([0, -5.5, 0])
            for sweep in (mf.Manifold.batch_hull([start, part]),
                          mf.Manifold.batch_hull([start.translate([0, 0, -12]), start])):
                self.assertLess(overlap(sweep, fixed), 1e-6)
                self.assertLess(overlap(sweep, led), 1e-6)

    def test_07_default_visible_objects_and_heart_motion(self):
        for kind in ('side', 'center'):
            for a, b in combinations(self.new[kind].visible_solids(), 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (kind, a.name, b.name))
        side_path = maker.ASSEMBLIES['side']
        for press in (0, .25, .5, .75, 1):
            r = built(side_path, press_top=press)
            g = lambda n: r.scene.objects[n].manifold
            heart, spring, body = (g(n) for n in ('лист_верх', 'пружина_верх', 'корпус_клевера'))
            self.assertLess(vol((heart ^ body) - g('гребень_верх')), 1e-6, press)
            self.assertLess(overlap(spring, body), 1e-6, press)
            self.assertLess(overlap(spring, heart), 1e-6, press)
            for part in ('макет_LED', 'макет_резистора'):
                self.assertLess(overlap(heart, g(part)), 1e-6, (press, part))
                self.assertLess(overlap(spring, g(part)), 1e-6, (press, part))
        for position in (-1, 0, 1):
            r = built(side_path, slider_pos=position)
            g = lambda n: r.scene.objects[n].manifold
            self.assertLess(overlap(g('ползунок'), g('макет_резистора')), 1e-6, position)

    def test_08_layouts_are_distinct_connected_on_bed_and_use_exact_body(self):
        total = 0
        for kind, scene, _, names, _ in exp.LAYOUTS:
            r = self.layouts[scene]; solids = r.visible_solids(); total += len(solids)
            self.assertEqual({x.name for x in solids}, set(names), scene.name)
            for o in solids:
                self.assertEqual(o.manifold.status(), mf.Error.NoError, (scene.name, o.name))
                self.assertEqual(len(o.manifold.decompose()), 1, (scene.name, o.name))
                self.assertGreater(o.manifold.volume(), 0)
                self.assertAlmostEqual(bounds(o.manifold)[0, 2], 0, delta=1e-5, msg=(scene.name, o.name))
            for a, b in combinations(solids, 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (scene.name, a.name, b.name))
            if kind != 'common':
                self.assertLess(difference(r.scene.objects['корпус_клевера'].manifold,
                                           self.obj(kind, 'корпус_клевера')), 1e-6, scene.name)
            if scene.stem.endswith('_print_plate'):
                body = r.scene.objects['на_столе_корпус'].manifold
                target = (self.obj(kind, 'корпус_клевера').translate([27, 30, 7.8]) if kind == 'side'
                          else self.obj(kind, 'корпус_клевера').rotate([180, 0, 0]).translate([27, 33, 4.2]))
                self.assertLess(difference(body, target), 1e-6, scene.name)
                for o in solids:
                    target = exp.INDIVIDUALS/kind.upper()/(names[o.name] + '.stl')
                    self.assertTrue(exp.same_stl(target.read_bytes(), exp.individual_stl(o)), target.name)
        self.assertEqual(total, 61)

    def test_09_3mf_matches_scenes_and_has_no_gcode(self):
        ns = '{'+CORE+'}'
        for _, scene, dest, names, title in exp.LAYOUTS:
            data = dest.read_bytes()
            self.assertTrue(exp.same_3mf(data, exp.make_3mf(self.layouts[scene].visible_solids(), names,
                                                            title, exp.DESCRIPTION)), dest.name)
            with zipfile.ZipFile(dest) as z:
                self.assertIsNone(z.testzip())
                self.assertFalse(any(x.lower().endswith(('.gcode', '.gco')) for x in z.namelist()))
                model = ET.fromstring(z.read('3D/3dmodel.model'))
            self.assertEqual(model.get('unit'), 'millimeter')
            meshes = {o.get('name') for o in model.find(ns+'resources').findall(ns+'object')
                      if o.find(ns+'mesh') is not None}
            self.assertEqual(meshes, set(names.values()))
            self.assertEqual(len(model.find(ns+'build')), len(names))

    @unittest.skipIf(lib3mf is None, 'install lib3mf for independent readback')
    def test_10_lib3mf_independent_readback(self):
        total = 0
        for _, _, path, names, _ in exp.LAYOUTS:
            model = lib3mf.get_wrapper().CreateModel(); reader = model.QueryReader('3mf')
            reader.ReadFromFile(str(path)); self.assertEqual(reader.GetWarningCount(), 0, path.name)
            meshes = model.GetMeshObjects(); count = 0
            while meshes.MoveNext():
                mesh = meshes.GetCurrentMeshObject()
                self.assertTrue(mesh.IsManifoldAndOriented(), (path.name, mesh.GetName()))
                count += 1
            self.assertEqual(count, len(names), path.name); total += count
        self.assertEqual(total, 61)

    def test_11_binary_stl_comparison_preserves_geometry_and_winding(self):
        sample = (exp.INDIVIDUALS / 'SIDE' / '03_CENTERED_SLIDER_ASSUMED_SWITCH_WIDTH_1MM.stl').read_bytes()
        self.assertTrue(exp.same_stl(sample, sample))
        # Reordering the fixed-length facet records or cyclically rotating a
        # facet is harmless; reversing it, editing it or truncating is not.
        records = [sample[i:i+50] for i in range(84, len(sample), 50)]
        reordered = sample[:84] + b''.join(reversed(records))
        self.assertTrue(exp.same_stl(sample, reordered))
        first = bytearray(records[0]); first[12:48] = first[24:48] + first[12:24]
        cyclic = sample[:84] + bytes(first) + b''.join(records[1:])
        self.assertTrue(exp.same_stl(sample, cyclic))
        first = bytearray(records[0]); first[12:36] = first[24:36] + first[12:24]
        reversed_winding = sample[:84] + bytes(first) + b''.join(records[1:])
        self.assertFalse(exp.same_stl(sample, reversed_winding))
        first = bytearray(records[0]); first[0] ^= 1
        self.assertFalse(exp.same_stl(sample, sample[:84] + bytes(first) + b''.join(records[1:])))
        self.assertFalse(exp.same_stl(sample, sample[:-1]))

    @unittest.skipIf(cgal is None, 'install libigl for independent self-intersection tests')
    def test_12_cgal_checks_mesh_intersections_and_degenerate_triangles(self):
        ns = '{'+CORE+'}'; total = 0
        for _, _, path, _, _ in exp.LAYOUTS:
            with zipfile.ZipFile(path) as archive:
                model = ET.fromstring(archive.read('3D/3dmodel.model'))
            for obj in model.find(ns+'resources').findall(ns+'object'):
                mesh = obj.find(ns+'mesh')
                if mesh is None:
                    continue
                vertices = np.asarray([[float(a.attrib[d]) for d in ('x', 'y', 'z')]
                                       for a in mesh.find(ns+'vertices')], dtype=np.float64)
                faces = np.asarray([[int(a.attrib[d]) for d in ('v1', 'v2', 'v3')]
                                    for a in mesh.find(ns+'triangles')], dtype=np.int64)
                areas = np.linalg.norm(np.cross(vertices[faces[:, 1]]-vertices[faces[:, 0]],
                                                 vertices[faces[:, 2]]-vertices[faces[:, 0]]), axis=1)
                self.assertFalse(np.any(areas < 1e-12), (path.name, obj.get('name')))
                _, _, pairs, _, _ = cgal.remesh_self_intersections(vertices, faces, detect_only=True, first_only=False)
                self.assertEqual(len(pairs), 0, (path.name, obj.get('name')))
                total += 1
        self.assertEqual(total, 61)

    def test_13_diagnostic_report_is_bound_to_current_files(self):
        from collect_clover_led_v16_corrections_diagnostics import PROBES
        path = ROOT / 'docs' / 'clover_v16_corrections_diagnostics.json'
        report = json.loads(path.read_text(encoding='utf-8'))
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(report['source_side_v15_sha256'], maker.SIDE_SOURCE_SHA256)
        self.assertEqual(report['source_center_v12_sha256'], maker.CENTER_SOURCE_SHA256)
        self.assertEqual(report['assembly_sha256'], {k: sha(p) for k, p in maker.ASSEMBLIES.items()})
        self.assertEqual(report['plates_sha256'], {p.name: sha(p) for _, _, p, _, _ in exp.LAYOUTS})
        self.assertEqual(set(report['probes']), set(PROBES))
        for label, result in report['probes'].items():
            self.assertEqual(result['process_exit_code'], 0, label)
            self.assertEqual(result['status'], 'completed_without_reported_warning', label)
            self.assertFalse(result['warnings'], label)
            self.assertEqual(result['profile'], 'buildplate', label)
            self.assertGreater(result['layer_count'], 0, label)


class IndividualSTLTests(unittest.TestCase):
    """Read the 26 separate float32 STLs independently, not only the 3MFs."""

    @classmethod
    def setUpClass(cls):
        cls.meshes = []
        dtype = np.dtype([('normal', '<f4', (3,)), ('vertices', '<f4', (3, 3)),
                          ('attribute', '<u2')])
        for kind, names in (('SIDE', exp.SIDE_PRINT), ('CENTER', exp.CENTER_PRINT)):
            directory = exp.INDIVIDUALS / kind
            expected = {name + '.stl' for name in names.values()}
            actual = {p.name for p in directory.glob('*.stl')}
            if len(expected) != 13 or actual != expected:
                raise AssertionError((kind, expected, actual))
            for name in sorted(expected):
                path = directory / name
                data = path.read_bytes()
                if len(data) < 84:
                    raise AssertionError(f'Truncated STL: {path}')
                count = struct.unpack_from('<I', data, 80)[0]
                if not count or len(data) != 84 + 50 * count:
                    raise AssertionError(f'Invalid STL length: {path}')
                facets = np.frombuffer(data, dtype=dtype, count=count, offset=84)
                if not np.isfinite(facets['vertices']).all() or not np.isfinite(facets['normal']).all():
                    raise AssertionError(f'Non-finite STL: {path}')
                # STL is triangle soup: weld only exactly equal coordinates.
                vertices, inverse = np.unique(facets['vertices'].reshape(-1, 3), axis=0, return_inverse=True)
                cls.meshes.append((path, vertices.astype(np.float64), inverse.reshape(-1, 3).astype(np.int64)))

    def test_01_trimesh_independent_watertight_oriented_stls(self):
        self.assertEqual(len(self.meshes), 26)
        for path, vertices, faces in self.meshes:
            with self.subTest(path=path.name):
                mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
                self.assertTrue(mesh.is_watertight)
                self.assertTrue(mesh.is_winding_consistent)
                self.assertTrue(mesh.is_volume)
                self.assertAlmostEqual(float(vertices[:, 2].min()), 0, delta=1e-5)
                area2 = np.linalg.norm(np.cross(vertices[faces[:, 1]] - vertices[faces[:, 0]],
                                                vertices[faces[:, 2]] - vertices[faces[:, 0]]), axis=1)
                self.assertFalse(np.any(area2 < 1e-12))

    @unittest.skipIf(cgal is None, 'install libigl for independent self-intersection tests')
    def test_02_cgal_individual_stl_self_intersections(self):
        self.assertEqual(len(self.meshes), 26)
        for path, vertices, faces in self.meshes:
            with self.subTest(path=path.name):
                _, _, pairs, _, _ = cgal.remesh_self_intersections(vertices, faces,
                                                                   detect_only=True, first_only=False)
                self.assertEqual(len(pairs), 0)


if __name__ == '__main__':
    unittest.main()
