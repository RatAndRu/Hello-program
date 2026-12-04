"""V17 CENTER CAD and export regressions; not physical or electrical validation."""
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
from export_clover_led_v11_slim import make_3mf, same_3mf
from collect_clover_led_v17_center_diagnostics import PROBES
import export_clover_led_v17_center as exp
import make_clover_led_v17_center as maker


def built(path: Path, **overrides):
    result = build(path.read_text(encoding='utf-8'), base_dir=path.parent,
                   overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def vol(solid):
    return abs(solid.volume())


def overlap(a, b):
    return vol(a ^ b)


def difference(a, b):
    return vol(a - b) + vol(b - a)


def cube(low, high):
    return mf.Manifold.cube([high[i] - low[i] for i in range(3)]).translate(low)


def bounds(solid):
    return np.asarray(solid.bounding_box()).reshape(2, 3)


class CenterV17CADTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = built(maker.SOURCE)
        cls.new = built(maker.ASSEMBLY)
        cls.plate = built(maker.PLATE)
        cls.coupon = built(maker.LED_TEST)

    def obj(self, name, scene=None):
        return (scene or self.new).scene.objects[name].manifold

    def test_01_sources_are_pinned_and_scenes_are_editable(self):
        self.assertEqual(hashlib.sha256(maker.SOURCE.read_bytes()).hexdigest(), maker.SOURCE_SHA256)
        self.assertEqual(hashlib.sha256(maker.REFERENCE.read_bytes()).hexdigest(), maker.REFERENCE_SHA256)
        side = maker.EXAMPLES / 'clover_keychain_led_v16_side.forma'
        self.assertEqual(hashlib.sha256(side.read_bytes()).hexdigest(),
                         '3707cd645fb792b378355b7a7b0c1275d3657684bcbaa76a327ccb4da7510034')
        generated = maker.outputs()
        self.assertEqual(set(generated), {maker.ASSEMBLY, maker.PLATE, maker.LED_TEST})
        for path, text in generated.items():
            self.assertEqual(path.read_text(encoding='utf-8'), text)
            self.assertIn('param led_exit_d=5.10', text)
        text = maker.ASSEMBLY.read_text(encoding='utf-8')
        self.assertIn('import file=clover_v12_reference_electronics.stl', text)
        self.assertIn('ножки STL ПЕРЕСЕКАЮТ отсек', text)
        self.assertIn('hide скрытые_концы_LED', text)
        for path in (maker.PLATE, maker.LED_TEST):
            self.assertNotIn('import file=', path.read_text(encoding='utf-8'))
        self.assertEqual(len(self.new.visible_solids()), 17)

    def test_02_only_local_center_geometry_and_electronics_changed(self):
        old_names = {o.name for o in self.old.visible_solids()}
        self.assertEqual(old_names, {o.name for o in self.new.visible_solids()})
        changed = {'корпус_клевера', 'макет_LED', 'макет_резистора'}
        for name in old_names - changed:
            self.assertLess(difference(self.obj(name), self.obj(name, self.old)), 1e-6, name)
        for name in ('ушко', 'кольцо_ушка', 'ромб_ушка', 'D_вырез', 'камера',
                     'LED_буртик_вырез', 'лицевой_канал', 'клеймо'):
            self.assertLess(difference(self.obj(name), self.obj(name, self.old)), 1e-6, name)
        self.assertLess(difference(self.obj('макет_LED_целый'),
                                   self.obj('макет_LED_целый', self.old).translate([0, 0, -1.6])), 1e-6)
        self.assertLess(difference(self.obj('макет_резистора'),
                                   self.obj('макет_резистора', self.old).translate([0, .4, 0])), 1e-6)
        body, original = self.obj('корпус_клевера'), self.obj('корпус_клевера', self.old)
        delta = (body-original) + (original-body)
        self.assertGreater(vol(delta), 30)
        self.assertLess(vol(delta-cube([-9, -6, -.001], [9, 6, 4.201])), 1e-6)
        self.assertEqual(len(body.decompose()), 1)
        np.testing.assert_allclose(bounds(body), bounds(original), atol=1e-7)

    def test_03_outlet_is_narrower_and_reference_led_is_deeper(self):
        hole, pocket = self.obj('LED_сквозное'), self.obj('LED_буртик_вырез')
        np.testing.assert_allclose(bounds(hole), [[-2.55, -2.55, 2.75], [2.55, 2.55, 4.25]], atol=1e-6)
        np.testing.assert_allclose(bounds(pocket), [[-2.85, -2.85, .24], [2.85, 2.85, 2.85]], atol=1e-6)
        old_led, led = self.obj('макет_LED_целый', self.old), self.obj('макет_LED_целый')
        self.assertAlmostEqual(bounds(old_led)[1, 2], 11.9, delta=1e-6)
        self.assertAlmostEqual(bounds(led)[1, 2], 10.3, delta=1e-6)
        self.assertAlmostEqual(bounds(led)[1, 2] - bounds(self.obj('корпус_клевера'))[1, 2], 6.1, delta=1e-6)
        old_xy = np.concatenate(old_led.slice(4.2).to_polygons())
        new_xy = np.concatenate(led.slice(4.2).to_polygons())
        # Compare at the same top face. The LED STL has an off-center/flat side.
        old_gap_x = 2.85 - old_xy[:, 0].max()
        new_gap_x = 2.55 - new_xy[:, 0].max()
        self.assertGreater(old_gap_x, .27)
        self.assertTrue(.13 < new_gap_x < .15)
        self.assertLess(new_gap_x, old_gap_x * .55)

    def test_04_nominal_capture_and_conditional_insertion_not_flex_proof(self):
        body = self.obj('корпус_клевера')
        claws = self.obj('лапка_LED_п') + self.obj('лапка_LED_л')
        fixed = body-claws  # A diagnostic idealization, not real deformation.
        gauge = self.obj('калибр_LED', self.coupon).translate([0, 0, .8])
        self.assertLess(overlap(gauge, body), 1e-7)
        self.assertGreater(overlap(gauge.translate([0, 0, .1]), fixed), .02)  # front stop
        self.assertGreater(overlap(gauge.translate([0, 0, -.1]), claws), .02)  # rear teeth
        self.assertLess(overlap(gauge.translate([0, 0, -.1]), fixed), 1e-7)
        led = self.obj('макет_LED_целый')
        self.assertGreater(overlap(led.translate([0, 0, .1]), fixed), .004)
        self.assertGreater(overlap(led.translate([0, 0, -.1]), claws), .01)
        self.assertAlmostEqual((5.2 - 5.1) / 2, .05, delta=1e-9)  # very small lip
        # Bounding cylinders (Ø5.22 and Ø5.02) conservatively cover the
        # printed nominal gauge. Their full straight swept volumes from the
        # open back are clear only with the claws removed. The installed
        # holder blocks the path. No snap bending or force is simulated.
        parts = (mf.Manifold.cylinder(2, 2.61, 2.61, 128).translate([0, 0, .8]),
                 mf.Manifold.cylinder(7.5, 2.51, 2.51, 128).translate([0, 0, 2.8]))
        for part in parts:
            swept = mf.Manifold.batch_hull([part.translate([0, 0, -8]), part])
            self.assertLess(overlap(swept, fixed), 1e-6)
            self.assertGreater(overlap(swept, claws), .01)
            self.assertGreater(overlap(swept, self.obj('макет_отсека')), 1)

    def test_05_nearby_resistor_and_the_unresolved_pin_collision(self):
        led, whole = self.obj('макет_LED'), self.obj('макет_LED_целый')
        omitted, holder = self.obj('скрытые_концы_LED'), self.obj('макет_отсека')
        resistor, body, pocket = (self.obj(n) for n in ('макет_резистора', 'корпус_клевера', 'карман_резистора'))
        self.assertLess(difference(led + omitted, whole), 1e-6)
        self.assertLess(overlap(led, holder), 1e-7)
        self.assertTrue(.180 < overlap(whole, holder) < .183)  # straight pins, deliberately unresolved
        self.assertTrue(.180 < overlap(omitted, holder) < .183)
        self.assertAlmostEqual(led.min_gap(holder, 1), .1, delta=.001)
        head = whole ^ cube([-5, -5, .8], [5, 5, 12])
        self.assertLess(overlap(head, holder), 1e-7)
        self.assertAlmostEqual(head.min_gap(holder, 2), .8, delta=.001)
        self.assertLess(overlap(whole, resistor), 1e-7)
        self.assertTrue(.299 < whole.min_gap(resistor, 1) < .302)
        self.assertLess(overlap(body, resistor), 1e-7)
        self.assertLess(vol(resistor-pocket), 1e-7)
        self.assertAlmostEqual(resistor.min_gap(body, 1), .2, delta=.001)
        self.assertGreater(overlap(pocket, self.obj('LED_буртик_вырез')), .3)  # not insulating
        # All 17 visible components have no volume intersections at the
        # default pose. The full pins above are intentionally hidden, not fixed.
        for a, b in combinations(self.new.visible_solids(), 2):
            self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (a.name, b.name))

    def test_06_exit_parameter_range_keeps_nominal_test_gauge_clear_at_rest(self):
        gauge = self.obj('калибр_LED', self.coupon).translate([0, 0, .8])
        for diameter in (5.05, 5.15):
            scene = built(maker.ASSEMBLY, led_exit_d=diameter)
            body = self.obj('корпус_клевера', scene)
            opening = self.obj('LED_сквозное', scene)
            self.assertAlmostEqual(bounds(opening)[1, 0] * 2, diameter, delta=1e-6)
            self.assertLess(overlap(gauge, body), 1e-6)
            self.assertLess(overlap(self.obj('макет_LED', scene), body), 1e-6)
            self.assertGreater(overlap(gauge.translate([0, 0, .1]), body), .01)
        # At 5.15 the nominal radial lip is only .025 mm, NOT a robust fit.
        self.assertAlmostEqual((5.2 - 5.15) / 2, .025, delta=1e-9)

    def test_07_print_layout_and_coupon_match_exact_updated_body(self):
        body = self.obj('корпус_клевера')
        self.assertEqual(len(self.plate.visible_solids()), 13)
        self.assertEqual(len(self.coupon.visible_solids()), 3)
        for scene in (self.plate, self.coupon):
            self.assertLess(difference(self.obj('корпус_клевера', scene), body), 1e-6)
            for item in scene.visible_solids():
                self.assertEqual(item.manifold.status(), mf.Error.NoError)
                self.assertEqual(len(item.manifold.decompose()), 1, item.name)
                self.assertAlmostEqual(bounds(item.manifold)[0, 2], 0, delta=1e-5)
            for a, b in combinations(scene.visible_solids(), 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (a.name, b.name))
        placed = body.rotate([180, 0, 0]).translate([27, 33, 4.2])
        self.assertLess(difference(self.obj('на_столе_корпус', self.plate), placed), 1e-6)
        cropped = body ^ cube([-11, -6, -.1], [11, 10, 4.2])
        on_bed = cropped.rotate([180, 0, 0]).translate([13, 12, 4.2])
        self.assertLess(difference(self.obj('на_столе_LED_фрагмент', self.coupon), on_bed), 1e-6)
        np.testing.assert_allclose(bounds(self.obj('калибр_LED', self.coupon)),
                                   [[-2.6, -2.6, 0], [2.6, 2.6, 9.5]], atol=.008)

    def test_08_exported_3mf_and_stl_match_scenes_no_gcode(self):
        for scene, dest, names, title, directory in exp.LAYOUTS:
            result = self.plate if scene == maker.PLATE else self.coupon
            solids = result.visible_solids()
            self.assertEqual({o.name for o in solids}, set(names))
            self.assertTrue(same_3mf(dest.read_bytes(), make_3mf(solids, names, title, exp.DESCRIPTION)))
            self.assertEqual({p.name for p in directory.glob('*.stl')}, {n+'.stl' for n in names.values()})
            for o in solids:
                self.assertTrue(exp.same_stl((directory/(names[o.name]+'.stl')).read_bytes(),
                                              exp.individual_stl(o)), o.name)
            with zipfile.ZipFile(dest) as archive:
                self.assertIsNone(archive.testzip())
                self.assertFalse(any(n.lower().endswith(('.gcode', '.gco')) for n in archive.namelist()))
                root = ET.fromstring(archive.read('3D/3dmodel.model'))
            ns = '{' + CORE + '}'
            self.assertEqual(root.get('unit'), 'millimeter')
            objects = {o.get('name') for o in root.find(ns+'resources').findall(ns+'object')
                       if o.find(ns+'mesh') is not None}
            self.assertEqual(objects, set(names.values()))
            self.assertEqual(len(root.find(ns+'build')), len(names))

    @unittest.skipIf(lib3mf is None, 'install lib3mf for independent 3MF readback')
    def test_09_lib3mf_readback_manifold_and_oriented(self):
        total = 0
        for _, path, names, _, _ in exp.LAYOUTS:
            model = lib3mf.get_wrapper().CreateModel()
            reader = model.QueryReader('3mf'); reader.ReadFromFile(str(path))
            self.assertEqual(reader.GetWarningCount(), 0, path.name)
            meshes = model.GetMeshObjects(); count = 0
            while meshes.MoveNext():
                mesh = meshes.GetCurrentMeshObject()
                self.assertTrue(mesh.IsManifoldAndOriented(), (path.name, mesh.GetName()))
                count += 1
            self.assertEqual(count, len(names)); total += count
        self.assertEqual(total, 16)

    @unittest.skipIf(cgal is None, 'install libigl for independent self-intersection tests')
    def test_10_cgal_all_exported_3mf_meshes(self):
        ns = '{' + CORE + '}'; total = 0
        for _, path, _, _, _ in exp.LAYOUTS:
            with zipfile.ZipFile(path) as archive:
                root = ET.fromstring(archive.read('3D/3dmodel.model'))
            for obj in root.find(ns+'resources').findall(ns+'object'):
                mesh = obj.find(ns+'mesh')
                if mesh is None:
                    continue
                vertices = np.asarray([[float(a.attrib[k]) for k in ('x','y','z')]
                                       for a in mesh.find(ns+'vertices')], dtype=np.float64)
                faces = np.asarray([[int(a.attrib[k]) for k in ('v1','v2','v3')]
                                    for a in mesh.find(ns+'triangles')], dtype=np.int64)
                area2 = np.linalg.norm(np.cross(vertices[faces[:,1]]-vertices[faces[:,0]],
                                                vertices[faces[:,2]]-vertices[faces[:,0]]), axis=1)
                self.assertFalse(np.any(area2 < 1e-12), obj.get('name'))
                _, _, pairs, _, _ = cgal.remesh_self_intersections(vertices, faces, detect_only=True, first_only=False)
                self.assertEqual(len(pairs), 0, (path.name, obj.get('name')))
                total += 1
        self.assertEqual(total, 16)

    def test_11_diagnostics_reference_current_scenes_and_3mf(self):
        report = json.loads((ROOT/'docs'/'clover_v17_center_diagnostics.json').read_text(encoding='utf-8'))
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(report['source_v16_center_sha256'], maker.SOURCE_SHA256)
        self.assertEqual(report['reference_stl_sha256'], maker.REFERENCE_SHA256)
        self.assertEqual(report['scenes_sha256'], {p.name: sha(p) for p in maker.outputs()})
        self.assertEqual(report['3mf_sha256'], {p.name: sha(p) for _, p, _, _, _ in exp.LAYOUTS})
        self.assertEqual(set(report['probes']), set(PROBES))
        for label, result in report['probes'].items():
            self.assertEqual(result['process_exit_code'], 0, label)
            self.assertEqual(result['status'], 'completed_without_reported_warning', label)
            self.assertFalse(result['warnings'], label)
            self.assertEqual(result['profile'], 'buildplate', label)
            self.assertGreater(result['layer_count'], 0, label)


class IndividualV17STLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meshes = []
        dtype = np.dtype([('normal', '<f4', (3,)), ('vertices', '<f4', (3,3)), ('attribute', '<u2')])
        for _, _, names, _, directory in exp.LAYOUTS:
            expected = {name + '.stl' for name in names.values()}
            actual = {p.name for p in directory.glob('*.stl')}
            if actual != expected:
                raise AssertionError((directory, expected, actual))
            for name in sorted(expected):
                path = directory/name; data = path.read_bytes()
                if len(data) < 84:
                    raise AssertionError(f'Truncated STL: {path}')
                count = struct.unpack_from('<I', data, 80)[0]
                if not count or len(data) != 84 + 50*count:
                    raise AssertionError(f'Invalid STL length: {path}')
                facets = np.frombuffer(data, dtype=dtype, count=count, offset=84)
                if not np.isfinite(facets['vertices']).all() or not np.isfinite(facets['normal']).all():
                    raise AssertionError(f'Non-finite STL: {path}')
                vertices, inverse = np.unique(facets['vertices'].reshape(-1, 3), axis=0, return_inverse=True)
                cls.meshes.append((path, vertices.astype(np.float64), inverse.reshape(-1,3).astype(np.int64)))

    def test_01_trimesh_independent_watertight_oriented_stls(self):
        self.assertEqual(len(self.meshes), 16)
        for path, vertices, faces in self.meshes:
            with self.subTest(path=path.name):
                mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
                self.assertTrue(mesh.is_watertight)
                self.assertTrue(mesh.is_winding_consistent)
                self.assertTrue(mesh.is_volume)
                self.assertAlmostEqual(float(vertices[:,2].min()), 0, delta=1e-5)
                area2 = np.linalg.norm(np.cross(vertices[faces[:,1]]-vertices[faces[:,0]],
                                                vertices[faces[:,2]]-vertices[faces[:,0]]), axis=1)
                self.assertFalse(np.any(area2 < 1e-12))

    @unittest.skipIf(cgal is None, 'install libigl for independent STL self-intersection tests')
    def test_02_cgal_individual_stl_self_intersections(self):
        self.assertEqual(len(self.meshes), 16)
        for path, vertices, faces in self.meshes:
            with self.subTest(path=path.name):
                _, _, pairs, _, _ = cgal.remesh_self_intersections(vertices, faces,
                                                                   detect_only=True, first_only=False)
                self.assertEqual(len(pairs), 0)


if __name__ == '__main__':
    unittest.main()
