"""V18 CENTER CAD and export regressions, not physical/electrical validation."""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import json
import math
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
from collect_clover_led_v18_center_diagnostics import PROBES
import export_clover_led_v18_center as exp
import make_clover_led_v18_center as maker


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


class CenterV18CADTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = built(maker.SOURCE)
        cls.new = built(maker.ASSEMBLY)
        cls.plate = built(maker.PLATE)
        cls.coupon = built(maker.LED_TEST)

    def obj(self, name, scene=None):
        return (scene or self.new).scene.objects[name].manifold

    def test_01_pinned_inputs_and_editable_scenes(self):
        self.assertEqual(hashlib.sha256(maker.SOURCE.read_bytes()).hexdigest(), maker.SOURCE_SHA256)
        self.assertEqual(hashlib.sha256(maker.REFERENCE.read_bytes()).hexdigest(), maker.REFERENCE_SHA256)
        side = maker.EXAMPLES / 'clover_keychain_led_v16_side.forma'
        self.assertEqual(hashlib.sha256(side.read_bytes()).hexdigest(),
                         '3707cd645fb792b378355b7a7b0c1275d3657684bcbaa76a327ccb4da7510034')
        for path, text in maker.outputs().items():
            self.assertEqual(path.read_text(encoding='utf-8'), text)
            self.assertIn('param led_exit_d=5.10', text)
        assembly = maker.ASSEMBLY.read_text(encoding='utf-8')
        self.assertIn('import file=clover_v12_reference_electronics.stl', assembly)
        self.assertIn('hide прямые_ножки_STL', assembly)
        self.assertIn('НЕ инструкция их резать или гнуть', assembly)
        self.assertIn('заканчиваются внутри карманов', assembly)
        for path in (maker.PLATE, maker.LED_TEST):
            self.assertNotIn('import file=', path.read_text(encoding='utf-8'))
        self.assertEqual(len(self.new.visible_solids()), 19)

    def test_02_only_local_central_body_and_conditional_led_change(self):
        old_names = {o.name for o in self.old.visible_solids()}
        new_names = {o.name for o in self.new.visible_solids()}
        self.assertEqual(new_names, old_names | {'условный_провод_п', 'условный_провод_л'})
        for name in old_names - {'корпус_клевера', 'макет_LED'}:
            self.assertLess(difference(self.obj(name), self.obj(name, self.old)), 1e-6, name)
        for name in ('ушко', 'кольцо_ушка', 'ромб_ушка', 'D_вырез', 'камера',
                     'лицевой_канал', 'клеймо', 'карман_резистора'):
            self.assertLess(difference(self.obj(name), self.obj(name, self.old)), 1e-6, name)
        self.assertLess(difference(self.obj('макет_LED_целый'),
                                   self.obj('макет_LED_целый', self.old).translate([0, 0, 1.2])), 1e-6)
        body, previous = self.obj('корпус_клевера'), self.obj('корпус_клевера', self.old)
        delta = (body-previous) + (previous-body)
        self.assertGreater(vol(delta), 40)
        self.assertLess(vol(delta-cube([-5, -6, -.002], [5, 6, 5.403])), 1e-6)
        self.assertEqual(len(body.decompose()), 1)
        self.assertAlmostEqual(bounds(body)[1, 2], 5.4, delta=1e-7)
        clips = self.obj('лапка_LED_п') + self.obj('лапка_LED_л')
        self.assertLess(vol(clips-body), 1e-6)
        # Subtracting coincident clip surfaces can leave a zero-volume boolean
        # remnant. Count material components rather than degenerate slivers.
        fixed_parts = [part for part in (body-clips).decompose() if vol(part) > 1e-6]
        self.assertEqual(len(fixed_parts), 1)

    def test_03_exact_gap_measured_from_actual_rim_not_trimmed_leads(self):
        full, head = self.obj('макет_LED_целый'), self.obj('головка_LED')
        holder, body = self.obj('макет_отсека'), self.obj('корпус_клевера')
        self.assertAlmostEqual(bounds(holder)[1, 2], 0, delta=1e-7)
        self.assertAlmostEqual(bounds(head)[0, 2], 2, delta=1e-7)
        self.assertAlmostEqual(head.min_gap(holder, 3), 2, delta=1e-6)
        # The STL underside is hollow: the rim starts at Z=2, but the central
        # underside is at Z=3. Prove an OUTER shell patch, not a cut pin,
        # actually reaches Z=2 and is 2 mm above the holder.
        outer_rim = full ^ cube([2.48, -.2, 1.9], [2.65, .2, 2.1])
        self.assertGreater(vol(outer_rim), .001)
        self.assertAlmostEqual(bounds(outer_rim)[0, 2], 2, delta=1e-7)
        self.assertAlmostEqual(outer_rim.min_gap(holder, 3), 2, delta=1e-6)
        straight = self.obj('прямые_ножки_STL')
        self.assertLess(difference(head + straight, full), 1e-6)
        self.assertTrue(.112 < overlap(straight, holder) < .115)
        self.assertTrue(.112 < overlap(full, holder) < .115)
        self.assertNotIn('прямые_ножки_STL', {o.name for o in self.new.visible_solids()})
        # Empty reference space before inserting the conditional leads/wires.
        space = mf.Manifold.cylinder(2, 2.3, 2.3, 128)
        for obstacle in (body, holder, self.obj('макет_резистора')):
            self.assertLess(overlap(space, obstacle), 1e-7)
        # No claim that this volume is sufficient for real insulation or solder.

    def test_04_schematic_leads_short_wires_and_joint_envelopes(self):
        body, holder, resistor = (self.obj(n) for n in ('корпус_клевера', 'макет_отсека', 'макет_резистора'))
        led = self.obj('макет_LED')
        self.assertAlmostEqual(led.min_gap(holder, 2), .9, delta=.002)
        self.assertTrue(.582 < led.min_gap(resistor, 1) < .585)
        for sign, suffix in ((1, 'п'), (-1, 'л')):
            points = maker.lead_path(sign)
            self.assertAlmostEqual(sum(math.dist(a, b) for a, b in zip(points, points[1:])), 4.05, delta=1e-5)
            lead, wire, pocket = (self.obj('условный_вывод_'+suffix), self.obj('условный_провод_'+suffix),
                                  self.obj('LED_окно_соединения_'+suffix))
            self.assertLess(overlap(lead, body), 1e-7)
            self.assertLess(overlap(lead, holder), 1e-7)
            self.assertLess(overlap(wire, body), 1e-7)
            self.assertLess(overlap(wire, holder), 1e-7)
            self.assertAlmostEqual(wire.min_gap(led, 1), 0, delta=1e-7)  # touch is NOT a solder joint
            self.assertGreater(wire.min_gap(body, 1), .29)
            self.assertGreater(wire.min_gap(holder, 1), .59)
            self.assertLess(vol(wire-pocket), 1e-6)  # it ends inside the pocket, not at contacts
            self.assertAlmostEqual(bounds(wire)[0, 1], -5, delta=1e-6)
            # Ø1 × 1.6 mm test envelope only; no model of insulation or actual joint.
            envelope = mf.Manifold.cylinder(1.6, .5, .5, 64).rotate([90, 0, 0]).translate([1.3*sign, -2.9, 1])
            for obstacle in (body, holder, resistor, self.obj('лапка_LED_п'), self.obj('лапка_LED_л')):
                self.assertLess(overlap(envelope, obstacle), 1e-7)
            self.assertGreater(envelope.min_gap(body, 1), .24)
        # Neutral pose only, with the simplified bent leads, not the original pins.
        for a, b in combinations(self.new.visible_solids(), 2):
            self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (a.name, b.name))

    def test_05_exit_boss_depth_and_conditional_retention(self):
        hole, pocket, body = (self.obj(n) for n in ('LED_сквозное', 'LED_буртик_вырез', 'корпус_клевера'))
        np.testing.assert_allclose(bounds(hole), [[-2.55, -2.55, 4.05], [2.55, 2.55, 5.55]], atol=1e-6)
        np.testing.assert_allclose(bounds(pocket), [[-2.85, -2.85, .24], [2.85, 2.85, 4.06]], atol=1e-6)
        self.assertAlmostEqual(bounds(self.obj('макет_LED_целый'))[1, 2] - 5.4, 6.1, delta=1e-6)
        self.assertAlmostEqual(bounds(self.obj('макет_LED_целый'))[1, 2] - 4.2, 7.3, delta=1e-6)
        clips = self.obj('лапка_LED_п') + self.obj('лапка_LED_л')
        fixed = body-clips  # diagnostic idealization, NOT snap deformation
        gauge = self.obj('калибр_LED', self.coupon).translate([0, 0, 2])
        self.assertLess(overlap(gauge, body), 1e-7)
        self.assertGreater(overlap(gauge.translate([0, 0, .1]), fixed), .02)
        self.assertGreater(overlap(gauge.translate([0, 0, -.1]), clips), .02)
        self.assertLess(overlap(gauge.translate([0, 0, -.1]), fixed), 1e-7)
        self.assertAlmostEqual((5.2-5.1)/2, .05, delta=1e-9)  # tiny FDM lip
        # Full translational gauge envelopes: clear of *fixed* body only if
        # clips are removed; the installed holder blocks the insertion path.
        for part in (mf.Manifold.cylinder(2, 2.61, 2.61, 128).translate([0, 0, 2]),
                     mf.Manifold.cylinder(7.5, 2.51, 2.51, 128).translate([0, 0, 4])):
            swept = mf.Manifold.batch_hull([part.translate([0, 0, -8]), part])
            self.assertLess(overlap(swept, fixed), 1e-6)
            self.assertGreater(overlap(swept, clips), .01)
            self.assertGreater(overlap(swept, self.obj('макет_отсека')), 1)

    def test_06_both_windows_and_leaves_at_11_sampled_positions(self):
        current, previous = self.obj('корпус_клевера'), self.obj('корпус_клевера', self.old)
        delta = (current-previous) + (previous-current)
        new_parts = [self.obj(name) for name in ('LED_окно_соединения_п', 'LED_окно_соединения_л',
                                                 'условный_провод_п', 'условный_провод_л', 'макет_LED')]
        for direction in ('верх', 'право', 'низ', 'лево'):
            heart = self.obj('лист_'+direction)
            existing_max = 0
            for press in np.linspace(0, 1, 11):
                moved = heart.translate([0, 0, -float(press)])
                self.assertLess(overlap(delta, moved), 1e-6, (direction, press))
                for part in new_parts:
                    self.assertLess(overlap(part, moved), 1e-6, (direction, press))
                old_intersection = overlap(previous, moved)
                self.assertAlmostEqual(overlap(current, moved), old_intersection, delta=1e-7)
                existing_max = max(existing_max, old_intersection)
            # Existing V17 rigid translation intersects the body slightly;
            # do not misrepresent this check as a continuous flex simulation.
            self.assertTrue(.007 < existing_max < .008)

    def test_07_parameter_limits_and_exact_print_coupon(self):
        gauge = self.obj('калибр_LED', self.coupon).translate([0, 0, 2])
        for diameter in (5.05, 5.15):
            scene = built(maker.ASSEMBLY, led_exit_d=diameter)
            body = self.obj('корпус_клевера', scene)
            self.assertAlmostEqual(bounds(self.obj('LED_сквозное', scene))[1, 0]*2, diameter, delta=1e-6)
            self.assertLess(overlap(gauge, body), 1e-6)
            self.assertLess(overlap(self.obj('макет_LED', scene), body), 1e-6)
            self.assertGreater(overlap(gauge.translate([0, 0, .1]), body), .01)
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
        placed = body.rotate([180, 0, 0]).translate([27, 33, 5.4])
        self.assertLess(difference(self.obj('на_столе_корпус', self.plate), placed), 1e-6)
        cropped = body ^ cube([-11, -6, -.2], [11, 10, 5.4])
        on_bed = cropped.rotate([180, 0, 0]).translate([13, 12, 5.4])
        self.assertLess(difference(self.obj('на_столе_LED_фрагмент', self.coupon), on_bed), 1e-6)

    def test_08_exported_3mf_stls_match_scenes_without_gcode(self):
        for scene, dest, names, title, directory in exp.LAYOUTS:
            result = self.plate if scene == maker.PLATE else self.coupon
            solids = result.visible_solids()
            self.assertEqual({o.name for o in solids}, set(names))
            self.assertTrue(same_3mf(dest.read_bytes(), make_3mf(solids, names, title, exp.DESCRIPTION)))
            self.assertEqual({p.name for p in directory.glob('*.stl')}, {n+'.stl' for n in names.values()})
            for obj in solids:
                self.assertTrue(exp.same_stl((directory/(names[obj.name]+'.stl')).read_bytes(),
                                              exp.individual_stl(obj)), obj.name)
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
    def test_09_lib3mf_all_meshes_manifold_and_oriented(self):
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
                vertices = np.asarray([[float(a.attrib[k]) for k in ('x', 'y', 'z')]
                                       for a in mesh.find(ns+'vertices')], dtype=np.float64)
                faces = np.asarray([[int(a.attrib[k]) for k in ('v1', 'v2', 'v3')]
                                    for a in mesh.find(ns+'triangles')], dtype=np.int64)
                area2 = np.linalg.norm(np.cross(vertices[faces[:, 1]]-vertices[faces[:, 0]],
                                                vertices[faces[:, 2]]-vertices[faces[:, 0]]), axis=1)
                self.assertFalse(np.any(area2 < 1e-12), obj.get('name'))
                _, _, pairs, _, _ = cgal.remesh_self_intersections(vertices, faces, detect_only=True, first_only=False)
                self.assertEqual(len(pairs), 0, (path.name, obj.get('name')))
                total += 1
        self.assertEqual(total, 16)

    def test_11_diagnostics_are_bound_to_current_scenes(self):
        report = json.loads((ROOT/'docs'/'clover_v18_center_diagnostics.json').read_text(encoding='utf-8'))
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(report['source_v17_center_sha256'], maker.SOURCE_SHA256)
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


class IndividualV18STLTests(unittest.TestCase):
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
