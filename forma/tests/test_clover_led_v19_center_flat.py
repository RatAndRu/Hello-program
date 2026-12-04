"""V19 flat-center CAD/export regressions, NOT physical or electrical tests."""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import io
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
from collect_clover_led_v19_center_flat_diagnostics import PROBES
import export_clover_led_v19_center_flat as exp
import make_clover_led_v19_center_flat as maker
import package_clover_led_v19_center_flat as pack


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
    return mf.Manifold.cube([high[i]-low[i] for i in range(3)]).translate(low)


def bounds(solid):
    return np.asarray(solid.bounding_box()).reshape(2, 3)


class CenterV19CADTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = built(maker.SOURCE)
        cls.new = built(maker.ASSEMBLY)
        cls.plate = built(maker.PLATE)
        cls.coupon = built(maker.COUPON)

    def obj(self, name, scene=None):
        return (scene or self.new).scene.objects[name].manifold

    def test_01_pinned_inputs_no_heart_parts_and_unchanged_prior_models(self):
        self.assertEqual(hashlib.sha256(maker.SOURCE.read_bytes()).hexdigest(), maker.SOURCE_SHA256)
        self.assertEqual(hashlib.sha256(maker.REFERENCE.read_bytes()).hexdigest(), maker.REFERENCE_SHA256)
        side = maker.EXAMPLES/'clover_keychain_led_v16_side.forma'
        self.assertEqual(hashlib.sha256(side.read_bytes()).hexdigest(),
                         '3707cd645fb792b378355b7a7b0c1275d3657684bcbaa76a327ccb4da7510034')
        for path, content in maker.outputs().items():
            self.assertEqual(path.read_text(encoding='utf-8'), content)
            self.assertIn('param led_exit_d=5.10', content)
        scene_text = maker.ASSEMBLY.read_text(encoding='utf-8')
        self.assertIn('import file=clover_v12_reference_electronics.stl', scene_text)
        self.assertIn('hide прямые_ножки_STL', scene_text)
        self.assertIn('нет проводов', scene_text)
        self.assertNotIn('param press_', scene_text)
        self.assertNotIn('preset heart_demo', scene_text)
        self.assertNotIn('LED_обод', self.new.scene.objects)
        # "серд" also occurs in the unrelated Russian thread-core names.
        self.assertFalse(any(name.startswith(('карман_сердца', 'вход_сердца', 'сердце_',
                                              'лист_', 'пружина_', 'ход_пружины'))
                             for name in self.new.scene.objects))
        self.assertEqual(len(self.new.visible_solids()), 12)
        for path in (maker.PLATE, maker.COUPON):
            self.assertNotIn('import file=', path.read_text(encoding='utf-8'))
        # Prior switch mock, holder, full reference LED, lid, slider and screws
        # are unchanged. Neither this nor the source hash is a real measurement.
        for name in ('макет_отсека', 'макет_условного_рычага', 'макет_LED_целый',
                     'крышка_клевера', 'ползунок', 'винт_левый', 'винт_правый',
                     'кольцо_ушка', 'мостик_ушка', 'ромб_ушка'):
            self.assertLess(difference(self.obj(name), self.obj(name, self.old)), 1e-6, name)
        ref = trimesh.load_mesh(maker.REFERENCE, process=True)
        self.assertEqual(len(ref.split(only_watertight=False)), 3)

    def test_02_flat_face_with_only_central_aperture(self):
        body, stock, opening = (self.obj(name) for name in
                                ('корпус_клевера', 'заготовка_корпуса', 'LED_буртик_вырез'))
        self.assertEqual(body.status(), mf.Error.NoError)
        self.assertEqual(len(body.decompose()), 1)
        self.assertAlmostEqual(bounds(body)[0, 2], -7.8, delta=1e-7)
        self.assertAlmostEqual(bounds(body)[1, 2], 4.2, delta=1e-7)
        self.assertAlmostEqual(bounds(stock)[1, 2], 4.2, delta=1e-7)
        self.assertLess(overlap(body, cube([-40, -40, 4.2], [40, 40, 20])), 1e-7)
        expected = stock-opening
        # Actual sections very close to the top match the unperforated clover
        # minus ONE central cut; the loop is below this plane, not a face boss.
        for z in (4.151, 4.19, 4.199, 4.19999):
            face, simple = body.slice(z), expected.slice(z)
            self.assertEqual(len(face.to_polygons()), 2)
            delta = abs((face-simple).area()) + abs((simple-face).area())
            self.assertLess(delta, 1e-6, z)
        for name in ('лапка_LED_п', 'лапка_LED_л'):
            self.assertLess(vol(self.obj(name)-body), 1e-6, name)
        # The holder pocket has always trimmed ~0.008 mm³ from each raw clip.
        # Compare the actual retained material to V18 rather than ignoring that cut.
        old_body = self.obj('корпус_клевера', self.old)
        for name in ('лапка_отсека_п', 'лапка_отсека_л', 'лапка_отсека_п2', 'лапка_отсека_л2'):
            actual = self.obj(name) ^ body
            previous = self.obj(name, self.old) ^ old_body
            self.assertAlmostEqual(vol(self.obj(name)-body), .008, delta=1e-6, msg=name)
            self.assertLess(difference(actual, previous), 1e-6, name)

    def test_03_real_rim_gap_and_original_straight_lead_conflict(self):
        full, head, holder, body = (self.obj(n) for n in
                                    ('макет_LED_целый', 'головка_LED', 'макет_отсека', 'корпус_клевера'))
        self.assertAlmostEqual(bounds(holder)[1, 2], 0, delta=1e-7)
        self.assertAlmostEqual(bounds(head)[0, 2], 2, delta=1e-7)
        self.assertAlmostEqual(head.min_gap(holder, 3), 2, delta=1e-6)
        self.assertAlmostEqual(bounds(head)[1, 2]-4.2, 7.3, delta=1e-6)
        rim = full ^ cube([2.48, -.2, 1.9], [2.65, .2, 2.1])
        self.assertGreater(vol(rim), .001)
        self.assertAlmostEqual(bounds(rim)[0, 2], 2, delta=1e-7)
        self.assertAlmostEqual(rim.min_gap(holder, 3), 2, delta=1e-6)
        self.assertLess(overlap(head, body), 1e-7)
        self.assertTrue(.02 < head.min_gap(body, 1) < .05)
        straight = self.obj('прямые_ножки_STL')
        self.assertLess(difference(head+straight, full), 1e-6)
        self.assertTrue(.112 < overlap(straight, holder) < .115)
        self.assertTrue(.112 < overlap(full, holder) < .115)
        self.assertNotIn('прямые_ножки_STL', {o.name for o in self.new.visible_solids()})

    def test_04_tapered_internal_retention_is_only_nominal(self):
        body = self.obj('корпус_клевера')
        clips = self.obj('лапка_LED_п')+self.obj('лапка_LED_л')
        gauge = self.obj('калибр_LED', self.coupon).translate([0, 0, 2])
        self.assertLess(overlap(gauge, body), 1e-7)
        self.assertGreater(overlap(gauge.translate([0, 0, .2]), body-clips), .05)
        self.assertGreater(overlap(gauge.translate([0, 0, -.1]), clips), .02)
        self.assertAlmostEqual((5.2-5.1)/2, .05, delta=1e-9)  # very small FDM stop
        # Removing the clips is a rigid diagnostic only. Inserting an actual
        # LED requires clip flex, and an already-installed holder blocks it.
        for part in (mf.Manifold.cylinder(2, 2.61, 2.61, 128).translate([0, 0, 2]),
                     mf.Manifold.cylinder(7.5, 2.51, 2.51, 128).translate([0, 0, 4])):
            swept = mf.Manifold.batch_hull([part.translate([0, 0, -8]), part])
            self.assertLess(overlap(swept, body-clips), 1e-6)
            self.assertGreater(overlap(swept, clips), .01)
            self.assertGreater(overlap(swept, self.obj('макет_отсека')), 1)
        for diameter in (5.05, 5.15):
            scene = built(maker.ASSEMBLY, led_exit_d=diameter)
            body2 = self.obj('корпус_клевера', scene)
            self.assertAlmostEqual(bounds(self.obj('LED_сквозное', scene))[1, 0]*2, diameter, delta=1e-6)
            self.assertLess(overlap(self.obj('головка_LED', scene), body2), 1e-6)
            self.assertLess(overlap(gauge, body2), 1e-6)
            self.assertGreater(overlap(gauge.translate([0, 0, .2]), body2), .02)

    def test_05_route_is_connected_with_holder_and_resistor_seated(self):
        body, holder, resistor, head = (self.obj(n) for n in
                                        ('корпус_клевера', 'макет_отсека', 'макет_резистора', 'головка_LED'))
        obstacles = (body+holder+resistor+head+self.obj('макет_условного_рычага')+self.obj('ползунок'))
        # Positive-volume overlaps of the actual cut volumes after subtracting
        # the installed nominal obstacles, on BOTH branches to the end chamber.
        edges = (
            ('LED_буртик_вырез', 'канал_п', 1),
            ('канал_п', 'вход_п', 1),
            ('вход_п', 'камера', .05),
            ('LED_буртик_вырез', 'канал_л_LED', 1),
            ('канал_л_LED', 'карман_резистора', 1),
            ('карман_резистора', 'вход_л', 1),
            ('вход_л', 'камера', .05),
        )
        for a, b, minimum in edges:
            self.assertGreater(overlap(self.obj(a)-obstacles, self.obj(b)-obstacles), minimum, (a, b))
        # Each swept 1.2-mm envelope is continuous and avoids modeled material,
        # including the installed holder, resistor, clips and neutral slider.
        # This cannot prove the real terminal location, bend or solder joint.
        for name in maker.paths():
            probe = self.obj('проверка_прохода_'+name)
            wire = self.obj('условный_провод_'+name)
            self.assertEqual(len(probe.decompose()), 1, name)
            for obstacle in (body, holder, resistor, self.obj('макет_условного_рычага'),
                             self.obj('лапка_LED_п'), self.obj('лапка_LED_л'),
                             self.obj('ползунок'), self.obj('крышка_клевера')):
                self.assertLess(overlap(probe, obstacle), 1e-7, name)
                self.assertLess(overlap(wire, obstacle), 1e-7, name)
            self.assertGreater(probe.min_gap(body, 1), .34)
        self.assertEqual(maker.direct_path()[-1], [8.5, 12.85, -2.2])
        self.assertEqual(maker.resistor_to_switch_path()[-1], [-8.61, 12.85, -2.2])
        self.assertAlmostEqual(bounds(holder)[1, 1], 12.85, delta=1e-6)
        for name in ('п', 'л_отсек'):
            wire = self.obj('условный_провод_'+name)
            self.assertAlmostEqual(wire.min_gap(holder, 1), 0, delta=1e-6)
            self.assertGreater(overlap(self.obj('проверка_прохода_'+name), self.obj('камера')), .01)
        self.assertAlmostEqual(self.obj('условный_провод_п').min_gap(self.obj('условный_вывод_п'), 1), 0, delta=1e-7)
        self.assertAlmostEqual(self.obj('условный_провод_л_LED').min_gap(self.obj('условный_вывод_л'), 1), 0, delta=1e-7)
        for name in ('л_LED', 'л_отсек'):
            # Tiny deliberate graphical gap: the STL contains no joints.
            self.assertAlmostEqual(self.obj('условный_провод_'+name).min_gap(resistor, .1), .01, delta=.0001)
        self.assertAlmostEqual(resistor.min_gap(holder, 1), .4, delta=1e-5)
        self.assertGreater(self.obj('условный_провод_п').min_gap(self.obj('условный_провод_л_LED'), 3), 1.8)
        for sign in (-1, 1):
            path = maker.lead_path(sign)
            self.assertAlmostEqual(sum(math.dist(a, b) for a, b in zip(path, path[1:])), 4.05, delta=1e-5)

    def test_06_underside_access_and_holder_insertion_are_distinct(self):
        body, holder = self.obj('корпус_клевера'), self.obj('макет_отсека')
        # At sampled points, an 0.8-mm vertical pin from the open holder/side
        # cavity reaches the proposed wire centerline with the holder removed.
        # This is not a continuous sweep, assembly force or support-removal test.
        parts = (('п', maker.direct_path()[:54]),
                 ('л_LED', maker.led_to_resistor_path()),
                 ('л_отсек', maker.resistor_to_switch_path()[:21]))
        for name, path in parts:
            for x, y, z in path:
                pin = mf.Manifold.cylinder(z+1, .4, .4, 32).translate([x, y, -1])
                self.assertLess(overlap(pin, body), 1e-7, (name, x, y, z))
        probes = [self.obj('проверка_прохода_'+name) for name in maker.paths()]
        for z in np.linspace(-14, 0, 57):
            moved = holder.translate([0, 0, float(z)])
            for probe in probes:
                self.assertLess(overlap(moved, probe), 1e-7, z)
        clips = sum((self.obj('лапка_отсека_'+n) for n in ('п', 'л', 'п2', 'л2')), mf.Manifold())
        moved = holder.translate([0, 0, -3])
        self.assertGreater(overlap(moved, body), .46)  # retained clips require unmodeled flex
        self.assertGreater(overlap(moved, clips), .47)
        self.assertLess(overlap(moved, body-clips), 1e-7)
        self.assertLess(overlap(holder, body), 1e-7)

    def test_07_slider_motion_samples_do_not_block_hypothetical_route(self):
        for pos in np.linspace(-1, 1, 11):
            scene = built(maker.ASSEMBLY, slider_pos=float(pos))
            slider = self.obj('ползунок', scene)
            lever = self.obj('макет_условного_рычага', scene)
            for name in maker.paths():
                probe = self.obj('проверка_прохода_'+name, scene)
                self.assertLess(overlap(probe, slider), 1e-7, (pos, name))
                self.assertLess(overlap(probe, lever), 1e-7, (pos, name))
            obstacles = (self.obj('корпус_клевера', scene)+self.obj('макет_отсека', scene)
                         +self.obj('макет_резистора', scene)+self.obj('головка_LED', scene)
                         +slider+lever)
            chamber = self.obj('камера', scene)-obstacles
            # A fully enclosed negative-volume shell can appear for the mock
            # lever; count positive material regions, not void boundary shells.
            regions = [part for part in chamber.decompose() if part.volume() > 1e-5]
            self.assertEqual(len(regions), 1, pos)
            for name in ('п', 'л_отсек'):
                self.assertGreater(overlap(regions[0], self.obj('проверка_прохода_'+name, scene)), .01)
        # These are only sampled rigid mock positions, not real switch motion.

    def test_08_print_layout_and_exact_route_coupon(self):
        body = self.obj('корпус_клевера')
        self.assertEqual(len(self.plate.visible_solids()), 5)
        self.assertEqual(len(self.coupon.visible_solids()), 3)
        for scene in (self.plate, self.coupon):
            self.assertLess(difference(self.obj('корпус_клевера', scene), body), 1e-6)
            for item in scene.visible_solids():
                self.assertEqual(item.manifold.status(), mf.Error.NoError, item.name)
                self.assertEqual(len(item.manifold.decompose()), 1, item.name)
                self.assertAlmostEqual(bounds(item.manifold)[0, 2], 0, delta=1e-5)
            for a, b in combinations(scene.visible_solids(), 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (a.name, b.name))
        placed = body.rotate([180, 0, 0]).translate([27, 33, 4.2])
        self.assertLess(difference(self.obj('на_столе_корпус', self.plate), placed), 1e-6)
        cropped = body ^ cube([-10.5, -3.5, -3], [10.5, 16.5, 4.2])
        on_bed = cropped.rotate([180, 0, 0]).translate([12, 18, 4.2])
        self.assertLess(difference(self.obj('на_столе_пробник', self.coupon), on_bed), 1e-6)

    def test_09_exports_match_scenes_and_have_no_gcode(self):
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
            ns = '{'+CORE+'}'
            self.assertEqual(root.get('unit'), 'millimeter')
            objects = {o.get('name') for o in root.find(ns+'resources').findall(ns+'object')
                       if o.find(ns+'mesh') is not None}
            self.assertEqual(objects, set(names.values()))
            self.assertEqual(len(root.find(ns+'build')), len(names))

    @unittest.skipIf(lib3mf is None, 'install lib3mf for independent 3MF readback')
    def test_10_lib3mf_independent_meshes(self):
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
        self.assertEqual(total, 8)

    @unittest.skipIf(cgal is None, 'install libigl for independent self-intersection tests')
    def test_11_cgal_all_exported_3mf_meshes(self):
        ns = '{'+CORE+'}'; total = 0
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
        self.assertEqual(total, 8)

    def test_12_cura_reports_bound_to_current_geometry(self):
        report = json.loads((ROOT/'docs'/'clover_v19_center_flat_diagnostics.json').read_text(encoding='utf-8'))
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(report['source_v18_center_sha256'], maker.SOURCE_SHA256)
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

    def test_13_archive_matches_deliverables_and_hash_manifest(self):
        data = pack.ARCHIVE.read_bytes()
        expected = pack.content()
        pack.verify(data, expected)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            lines = archive.read('SHA256SUMS').decode('utf-8').splitlines()
            for line in lines:
                digest, name = line.split('  ', 1)
                self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), digest, name)
        self.assertEqual(len(lines), len(expected)-1)


class IndividualV19STLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meshes = []
        dtype = np.dtype([('normal', '<f4', (3,)), ('vertices', '<f4', (3,3)), ('attribute', '<u2')])
        for _, _, names, _, directory in exp.LAYOUTS:
            expected = {name+'.stl' for name in names.values()}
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

    def test_01_trimesh_watertight_oriented(self):
        self.assertEqual(len(self.meshes), 8)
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
        self.assertEqual(len(self.meshes), 8)
        for path, vertices, faces in self.meshes:
            with self.subTest(path=path.name):
                _, _, pairs, _, _ = cgal.remesh_self_intersections(vertices, faces,
                                                                   detect_only=True, first_only=False)
                self.assertEqual(len(pairs), 0)


if __name__ == '__main__':
    unittest.main()
