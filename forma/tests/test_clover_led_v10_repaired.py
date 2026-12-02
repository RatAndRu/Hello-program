"""Geometry, assembly-path and export checks for the unprinted V10 prototype.

A collision-free sampled rigid path or prescribed deformation is not a
physical assembly, spring-force, fatigue, electrical-safety or print test.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

import manifold3d as mf
import numpy as np
try:
    import lib3mf
except ImportError:
    lib3mf = None
try:
    import trimesh
    from trimesh.ray.ray_pyembree import RayMeshIntersector
except ImportError:
    trimesh = None
    RayMeshIntersector = None
try:
    import igl.copyleft.cgal as cgal
except ImportError:
    cgal = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
from forma.geometry import _indexed_3mf_arrays, export_stl, manifold_mesh  # noqa: E402
from forma.run import build  # noqa: E402
from export_clover_led_threaded_prototype import CORE  # noqa: E402
from test_clover_led_v9_cleaned import bend_heart, bend_holder, bend_slider  # noqa: E402
import make_clover_led_v8_lightened as v8  # noqa: E402
import make_clover_led_v10_repaired as maker  # noqa: E402
import export_clover_led_v10_repaired as exp  # noqa: E402
from collect_clover_led_v10_repaired_diagnostics import LABELS, oriented_facet_sha256  # noqa: E402

DIRECTIONS = (("верх", 0), ("право", -90), ("низ", 180), ("лево", 90))


def built(text, **overrides):
    result = build(text, overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def overlap(a, b):
    return abs((a ^ b).volume())


def difference(a, b):
    return abs((a-b).volume()) + abs((b-a).volume())


def self_intersection_count_arrays(vertices, faces):
    _, _, pairs, _, _ = cgal.remesh_self_intersections(
        vertices.astype(np.float64), faces.astype(np.int64), detect_only=True, first_only=False)
    return len(pairs)


def self_intersection_count(manifold):
    """CGAL checks the indexed export arrays, not the renderer's split normals."""
    return self_intersection_count_arrays(*_indexed_3mf_arrays(manifold, "diagnostic"))


def radial_samples(manifold, points, z_origin):
    """Radius and number of positive-axis hits; excludes crest seams by jitter."""
    v, f = manifold_mesh(manifold)
    mesh = trimesh.Trimesh(vertices=v, faces=f, process=False)
    directions = np.column_stack((np.cos(points[:, 0]), np.sin(points[:, 0]), np.zeros(len(points))))
    origins = directions * 2.4
    origins[:, 2] = points[:, 1] + z_origin
    tri, ray, locations = RayMeshIntersector(mesh).intersects_id(
        origins, -directions, multiple_hits=True, return_locations=True)
    distance = np.einsum("ij,ij->i", locations[:, :2], directions[ray, :2])
    ray, distance = ray[distance > 0], distance[distance > 0]
    counts = np.bincount(ray, minlength=len(points))
    radii = np.full(len(points), np.nan)
    radii[ray] = distance
    return radii, counts


class RepairedV10Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = maker.ASSEMBLY.read_text(encoding="utf-8")
        cls.assembly = built(cls.text)
        cls.old = built(maker.SOURCE.read_text(encoding="utf-8"))
        cls.old_control = built(v8.SOURCE.read_text(encoding="utf-8"))
        cls.scenes = {path: built(path.read_text(encoding="utf-8")) for path, *_ in exp.LAYOUTS}

    def obj(self, name):
        return self.assembly.scene.objects[name].manifold

    def oldobj(self, name):
        return self.old.scene.objects[name].manifold

    def test_pinned_source_and_seven_reproducible_scenes(self):
        self.assertEqual(hashlib.sha256(maker.SOURCE.read_bytes()).hexdigest(), maker.SOURCE_SHA256)
        self.assertEqual(len(maker.outputs()), 7)
        for path, text in maker.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), text, path.name)
        for phrase in ("НЕ ПЕЧАТАТЬ её целиком", "изоляция", "НЕ стандартный ISO M3"):
            self.assertIn(phrase, self.text)
        self.assertNotIn("стенка_открыть =", self.text)
        self.assertNotIn("навес_открыть =", self.text)

    def test_restored_partition_lug_and_wire_route(self):
        body, wall = self.obj("корпус_клевера"), self.obj("перегородка")
        self.assertEqual(len(body.decompose()), 1)
        self.assertLess(abs((wall-body).volume()), 1e-6)
        self.assertLess(overlap(wall, self.obj("защёлки_камера")), 1e-6)
        self.assertLess(abs((self.obj("ушко")-body).volume()), 1e-6)
        # This band is a straight 1.2-mm-thick wall outside the slider opening.
        band = mf.Manifold.cube([18, 1.1, 5]).translate([-9, 16.45, -9.8])
        self.assertAlmostEqual(band.volume(), 99, places=5)
        self.assertLess(overlap(band, self.oldobj("корпус_клевера")), 1e-6)
        self.assertLess(abs((band-body).volume()), 1e-6)
        # A representative path remains open from the camera toward the LED;
        # it is not a validated path for any measured or insulated real wire.
        route = mf.Manifold.cube([2, 9.3, .8]).translate([-1, 7, -3.8])
        self.assertLess(overlap(route, body), 1e-6)
        # Unlike the short route above, the full historical cutter is NOT empty:
        # the restored wall intentionally occupies part of its remote end.
        # Record that fact rather than asserting an unobstructed wiring channel.
        channel = self.obj("лицевой_канал")
        self.assertAlmostEqual(overlap(wall, channel), 10.75978, delta=.001)
        self.assertGreater(overlap(body, channel), 14.4)
        for name in ("плюс_отсека", "минус_отсека", "макет_отсека", "макет_крышечки"):
            self.assertLess(overlap(body, self.obj(name)), 1e-6, name)
        # Minimal CAD clearance to the nominal holder is much smaller than a
        # robust real-world tolerance; absence of overlap is not a fit proof.
        self.assertLess(body.min_gap(self.obj("макет_отсека"), 1), .04)

    def test_thin_web_is_removed_locally_and_shelf_anchors_remain_connected(self):
        # This sample lies in V9's ~0.1-mm fin between two adjacent openings.
        web = mf.Manifold.cube([.9, .12, .9]).translate([-6, 17.49, 1.7])
        self.assertGreater(overlap(web, self.oldobj("корпус_клевера")), .075)
        for direction, angle in DIRECTIONS:
            self.assertLess(overlap(web.rotate([0, 0, angle]), self.obj("корпус_клевера")), 1e-6, direction)
            for piece in self.obj("полки_"+direction).decompose():
                self.assertGreater(overlap(piece, self.obj("корпус_пазы")), .05)
        for suffix, shelf in (("нижний", "нижняя"), ("верхний", "верхняя")):
            anchor = self.obj("анкер_"+suffix)
            self.assertGreater(overlap(anchor, self.obj("корпус_пазы")), .06)
            self.assertGreater(overlap(anchor, self.obj("полка_"+shelf)), .015)
            self.assertLess(overlap(anchor, self.obj("пружина_верх_мест")), 1e-6)

    def test_holder_beams_preserved_and_rib_top_is_flush(self):
        for suffix in ("", "2"):
            beam = self.obj("балка_отсека_п"+suffix)
            rib = self.obj("ребро_отсека_п"+suffix)
            self.assertLess(difference(beam, self.oldobj("балка_отсека_п"+suffix)), 1e-6)
            np.testing.assert_allclose(np.subtract(beam.bounding_box()[3:], beam.bounding_box()[:3]),
                                       [.8, 2, 6.3], atol=1e-5)
            self.assertAlmostEqual(rib.bounding_box()[5], beam.bounding_box()[5], delta=1e-5)
            self.assertGreater(overlap(rib, beam), .8)
            self.assertGreater(overlap(rib, self.obj("корпус_пазы")), .8)
            for side in ("л", "п"):
                clip = self.obj("лапка_отсека_"+side+suffix)
                self.assertGreater(overlap(clip, self.obj("корпус_пазы")), 1.4)
                self.assertLess(overlap(clip, self.obj("макет_отсека")), 1e-6)
                self.assertLess(overlap(clip, self.obj("макет_крышечки")), 1e-6)

    def test_spring_root_stop_at_both_ends_and_attached_to_cap(self):
        body, heart, spring = self.obj("корпус_клевера"), self.obj("сердце_мест"), self.obj("пружина_верх_мест")
        stop = self.obj("фиксатор_сердца")
        np.testing.assert_allclose(np.subtract(stop.bounding_box()[3:], stop.bounding_box()[:3]),
                                   [.8, .8, 3.0], atol=1e-5)
        self.assertGreater(overlap(stop, self.obj("сердце_оболочка")), .25)
        self.assertEqual(len(heart.decompose()), 1)
        self.assertAlmostEqual(spring.min_gap(body, 1), .1, delta=1e-5)
        self.assertAlmostEqual(spring.min_gap(heart, 1), .05, delta=1e-5)
        for direction, angle in DIRECTIONS:
            cap = heart.rotate([0, 0, angle])
            self.assertLess(overlap(spring.rotate([0, 0, angle]), body), 1e-6)
            self.assertLess(overlap(cap, body), 1e-6)
            for dx in (-.15, 0, .15):
                moved = spring.translate([dx, 0, 0]).rotate([0, 0, angle])
                self.assertLess(overlap(moved, body), 1e-6, (direction, dx))
                self.assertLess(overlap(moved, cap), 1e-6, (direction, dx))
            self.assertGreater(overlap(spring.translate([-.2, 0, 0]).rotate([0, 0, angle]), body), .1)
            self.assertGreater(overlap(spring.translate([.2, 0, 0]).rotate([0, 0, angle]), cap), .01)
            # The cap is deliberately needed to block +X after insertion.
            self.assertLess(overlap(spring.translate([1.9, 0, 0]).rotate([0, 0, angle]), body), 1e-6)
        # These are rigid-geometry contacts, not a proof of retention force.

    def test_spring_insertion_and_v7_comparison(self):
        body, heart = self.obj("корпус_клевера"), self.obj("сердце_мест")
        v8spring = self.obj("пружина_верх_мест")
        control = self.scenes[maker.BUTTON_TEST].scene.objects["контроль_V7_прорезной"].manifold
        self.assertLess(difference(control, self.old_control.scene.objects["пружина_верх_мест"].manifold), 1e-7)
        self.assertLess(v8spring.volume(), control.volume()-3.5)
        for spring in (v8spring, control):
            self.assertEqual(len(spring.decompose()), 1)
            self.assertLess(overlap(spring, heart), 1e-6)
            for direction, angle in DIRECTIONS:
                for z in np.linspace(0, 5, 11):
                    shifted = spring.translate([1.9, 0, float(z)]).rotate([0, 0, angle])
                    self.assertLess(overlap(shifted, body), 1e-6, (direction, z))
                for dx in np.linspace(0, 1.9, 20):
                    shifted = spring.translate([float(dx), 0, 0]).rotate([0, 0, angle])
                    self.assertLess(overlap(shifted, body), 1e-6, (direction, dx))

    def test_heart_retention_and_prescribed_insertion(self):
        body = self.obj("корпус_клевера")
        flex = bend_heart(self.obj("сердце_мест"))
        self.assertEqual(len(flex.decompose()), 1)
        for direction, angle in DIRECTIONS:
            leaf, ridge = self.obj("лист_"+direction), self.obj("гребень_"+direction)
            spring = self.obj("пружина_верх_мест").rotate([0, 0, angle])
            peak = 0.0
            for z in np.linspace(0, 1, 21):
                contact = leaf.translate([0, 0, -float(z)]) ^ body
                self.assertLess(abs((contact-ridge).volume()), 1e-6, (direction, z))
                peak = max(peak, abs(contact.volume()))
            self.assertGreater(peak, .001)
            self.assertLess(peak, .02)
            self.assertGreater(overlap(leaf.translate([0, 0, -1.06]), body), .5)
            for leg in ("ножка_л", "ножка_п"):
                rotated = self.obj(leg).rotate([0, 0, angle])
                for z in (.25, .5, 1, 1.5):
                    self.assertGreater(overlap(rotated.translate([0, 0, z]), body), .005)
            for z in np.linspace(0, 6, 31):
                cap = flex.translate([0, 0, float(z)]).rotate([0, 0, angle])
                self.assertLess(overlap(cap, body), 1e-6, (direction, z))
                self.assertLess(overlap(cap, spring), 1e-6, (direction, z))
        # The 0.18-mm leg deformation is imposed, not an elasticity calculation.

    def test_all_four_prescribed_press_poses(self):
        for press in (0, .25, .5, .75, 1):
            r = built(self.text, **{f"press_{d}": press for d in ("top", "right", "bottom", "left")})
            get = lambda n: r.scene.objects[n].manifold
            for direction, _angle in DIRECTIONS:
                body, leaf, spring, ridge = (get(n) for n in
                    ("корпус_клевера", "лист_"+direction, "пружина_"+direction, "гребень_"+direction))
                self.assertEqual(len(spring.decompose()), 1)
                self.assertLess(overlap(spring, body), 1e-6, (direction, press))
                self.assertLess(overlap(spring, leaf), 1e-6, (direction, press))
                self.assertLess(abs(((leaf ^ body)-ridge).volume()), 1e-6, (direction, press))

    def test_holder_insertion_under_prescribed_clip_bend(self):
        fixed_names = ["корпус_пазы", "ушко", "перегородка", "гребень_верх", "гребень_право",
                       "гребень_низ", "гребень_лево", "полки_верх", "полки_право", "полки_низ",
                       "полки_лево", "лапка_LED_п", "лапка_LED_л"]
        fixed = mf.Manifold()
        for name in fixed_names:
            fixed += self.obj(name)
        clips = [self.obj("лапка_отсека_"+side+suffix) for suffix in ("", "2") for side in ("л", "п")]
        original = fixed
        for clip in clips:
            original += clip
        self.assertLess(difference(original, self.obj("корпус_клевера")), .001)
        target = self.obj("макет_отсека") + self.obj("макет_крышечки")
        for amount in (.25, .4):
            shape = fixed
            for clip, sign in zip(clips, (-1, 1, -1, 1)):
                bent = bend_holder(clip, sign, amount)
                self.assertGreater(overlap(bent, fixed), 1.4)
                shape += bent
            self.assertEqual(len(shape.decompose()), 1)
            for z in np.linspace(-15, 0, 61):
                self.assertLess(overlap(target.translate([0, 0, float(z)]), shape), 1e-6)

    def test_slider_positions_and_prescribed_insertion(self):
        for switch in (-2, -1.5, 0, 1.5, 2):
            for pos in (-.6, 0, .6):
                r = built(self.text, switch_x=switch, slider_pos=pos)
                obj = lambda n: r.scene.objects[n].manifold
                slider = obj("ползунок")
                self.assertEqual(len(slider.decompose()), 1)
                for obstacle in ("корпус_клевера", "крышка_клевера", "макет_отсека", "макет_штатного_рычага"):
                    self.assertLess(overlap(slider, obj(obstacle)), 1e-6, (switch, pos, obstacle))
                self.assertGreater(slider.min_gap(obj("макет_штатного_рычага"), 2), .3)
            r = built(self.text, switch_x=switch)
            obj = lambda n: r.scene.objects[n].manifold
            base = obj("ручка_очищ") + obj("вилка") + obj("косынка_л") + obj("косынка_п")
            bent = base + bend_slider(obj("лапка_л"), 1, .3) + bend_slider(obj("лапка_п"), -1, .3)
            self.assertEqual(len(bent.decompose()), 1)
            for x in (-.6, 0, .6):
                for z in np.linspace(-5, 0, 51):
                    self.assertLess(overlap(bent.translate([x, 0, float(z)]), obj("крышка_клевера")), 1e-6)

    def test_threads_match_and_screw_along_helix(self):
        self.assertIn("height=4.8 twist=2160 divisions=192", self.text)
        self.assertIn("height=5.6 twist=2520 divisions=224", self.text)
        coupon = self.scenes[maker.THREAD_TEST].scene.objects
        for index, gap in enumerate((.15, .2, .25), 1):
            r = built(self.text, thread_gap=gap)
            obj = lambda n: r.scene.objects[n].manifold
            self.assertLess(difference(coupon[f"проба_резец_{index}"].manifold, obj("резьба_внутр_резец")), 2e-6)
            self.assertLess(difference(coupon["винт_Р3_мест"].manifold, obj("винт_Р3_мест")), 1e-6)
            for side, x in (("левый", -15.6), ("правый", 15.6)):
                for dz in np.linspace(-3.2, 0, 17):
                    screw = obj("винт_"+side).translate([-x, 0, 0]).rotate([0, 0, 450*float(dz)]).translate([x, 0, float(dz)])
                    self.assertLess(overlap(screw, obj("корпус_клевера")), 1e-6, (gap, side, dz))
                    self.assertLess(overlap(screw, obj("крышка_клевера")), 1e-6, (gap, side, dz))
            x = (5, 15, 25)[index-1]
            block = coupon[f"на_столе_блок_{index}"].manifold
            screw = coupon["винт_Р3_мест"].manifold.rotate([180, 0, 0]).translate([x, 5, -4.79])
            for dz in np.linspace(0, 4, 21):
                moved = screw.translate([-x, -5, 0]).rotate([0, 0, 450*float(dz)]).translate([x, 5, float(dz)])
                self.assertLess(overlap(moved, block), 1e-6, (gap, dz))
            self.assertGreater(overlap(screw.translate([0, 0, .3]), block), .5)
        # The wrong, non-rotating translation collides: this is a helix, not rings.

    @unittest.skipIf(trimesh is None or RayMeshIntersector is None, "trimesh/embreex required for ray samples")
    def test_thread_radial_sections_and_periodicity(self):
        n, m = 48, 50
        a, z = np.meshgrid((np.arange(n)+.31)*2*np.pi/n, (np.arange(m)+.37)*(3.4-.3)/m+.3)
        samples = np.column_stack((a.ravel(), z.ravel()))
        shifted = samples.copy()
        shifted[:, 1] += .8  # exclude the intentional 0.4-mm tip cone
        for gap in (.15, .20, .25):
            r = built(self.text, thread_gap=gap)
            male = r.scene.objects["резьба_наруж"].manifold
            female = r.scene.objects["резьба_внутр_резец"].manifold
            ma, mc = radial_samples(male, samples, -11.6)
            fe, fc = radial_samples(female, samples, 0)
            mb, _ = radial_samples(male, shifted, -11.6)
            fb, _ = radial_samples(female, shifted, 0)
            self.assertTrue(np.all(mc == 1) and np.all(fc == 1))
            self.assertLess(np.max(np.abs((fe-ma)-gap)), .005)
            self.assertLess(np.max(np.abs(ma-mb)), .005)
            self.assertLess(np.max(np.abs(fe-fb)), .005)
        # Radial samples do not prove the absence of every possible mesh defect.

    @unittest.skipIf(cgal is None, "install optional libigl for independent self-intersection check")
    def test_exported_meshes_have_no_detected_self_intersections(self):
        # Check every actual exported mesh, not the renderer's split normals.
        ns = "{" + CORE + "}"
        total = 0
        for _scene, path, _names, _title in exp.LAYOUTS:
            with zipfile.ZipFile(path) as archive:
                model = ET.fromstring(archive.read("3D/3dmodel.model"))
            for obj in model.find(ns + "resources").findall(ns + "object"):
                mesh = obj.find(ns + "mesh")
                if mesh is None:
                    continue
                vertices = np.array([[float(n.attrib[d]) for d in ("x", "y", "z")]
                                     for n in mesh.find(ns + "vertices")], dtype=np.float64)
                faces = np.array([[int(n.attrib[d]) for d in ("v1", "v2", "v3")]
                                  for n in mesh.find(ns + "triangles")], dtype=np.int64)
                self.assertEqual(self_intersection_count_arrays(vertices, faces), 0, (path.name, obj.get("name")))
                total += 1
        self.assertEqual(total, 29)
        for gap in (.15, .20, .25):
            r = built(self.text, thread_gap=gap)
            body = r.scene.objects["корпус_клевера"].manifold.rotate([180, 0, 0]).translate([27, 33, 4.2])
            self.assertEqual(self_intersection_count(body), 0, gap)
        # This is CGAL's result on the export mesh, not a guarantee of printing.

    def test_resting_pairs_except_inherited_mock_electrical_contacts(self):
        known = {frozenset(("макет_LED", "катод_LED")), frozenset(("минус_отсека", "катод_LED"))}
        for a, b in combinations(self.assembly.visible_solids(), 2):
            maximum = .001 if frozenset((a.name, b.name)) in known else 1e-6
            self.assertLess(overlap(a.manifold, b.manifold), maximum, (a.name, b.name))

    def test_scenes_are_separate_on_bed_and_one_component_per_part(self):
        expected = {maker.PLATE: 13, maker.BUTTON_TEST: 4, maker.SLIDER_TEST: 2,
                    maker.LED_TEST: 2, maker.HOLDER_TEST: 2, maker.THREAD_TEST: 6}
        self.assertEqual(len(self.assembly.visible_solids()), 23)
        for obj in self.assembly.visible_solids():
            self.assertEqual(obj.manifold.status(), mf.Error.NoError, obj.name)
            self.assertEqual(len(obj.manifold.decompose()), 1, obj.name)
        for path, count in expected.items():
            objects = self.scenes[path].visible_solids()
            self.assertEqual(len(objects), count, path.name)
            for obj in objects:
                mesh = obj.manifold
                self.assertEqual(mesh.status(), mf.Error.NoError, obj.name)
                self.assertEqual(len(mesh.decompose()), 1, obj.name)
                self.assertGreater(mesh.volume(), 0)
                self.assertAlmostEqual(mesh.bounding_box()[2], 0, delta=1e-5)
            for a, b in combinations(objects, 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (path.name, a.name, b.name))

    def test_3mf_matches_each_scene_and_build_items(self):
        for scene, path, names, title in exp.LAYOUTS:
            objects = self.scenes[scene].visible_solids()
            data = path.read_bytes()
            self.assertTrue(exp.same_3mf(data, exp.make_3mf(objects, names, title, exp.DESCRIPTION)), path.name)
            with zipfile.ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                self.assertFalse(any(n.lower().endswith((".gcode", ".gco")) for n in archive.namelist()))
                model = ET.fromstring(archive.read("3D/3dmodel.model"))
            self.assertEqual(model.get("unit"), "millimeter")
            resources = model.find(f"{{{CORE}}}resources")
            mesh_names = {n.get("name") for n in resources.findall(f"{{{CORE}}}object") if n.find(f"{{{CORE}}}mesh") is not None}
            self.assertEqual(mesh_names, set(names.values()))
            self.assertEqual(len(model.find(f"{{{CORE}}}build")), len(names))

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF readback")
    def test_independent_3mf_readback(self):
        for _scene, path, names, _title in exp.LAYOUTS:
            model = lib3mf.get_wrapper().CreateModel()
            reader = model.QueryReader("3mf")
            reader.ReadFromFile(str(path))
            self.assertEqual(reader.GetWarningCount(), 0, path.name)
            meshes, count = model.GetMeshObjects(), 0
            while meshes.MoveNext():
                mesh = meshes.GetCurrentMeshObject()
                self.assertTrue(mesh.IsManifoldAndOriented(), mesh.GetName())
                count += 1
            self.assertEqual(count, len(names))
            items, count = model.GetBuildItems(), 0
            while items.MoveNext():
                count += 1
            self.assertEqual(count, len(names))

    def test_configured_export_is_separate(self):
        before = hashlib.sha256(exp.PRINT_3MF.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable, str(ROOT / "tools" / "export_clover_led_v10_repaired.py"),
                            "--variant-dir", temp, "--switch-x", "0.8", "--thread-gap", "0.15"],
                           cwd=ROOT.parent, check=True, capture_output=True, text=True)
            paths = list(Path(temp).glob("*.3mf"))
            self.assertEqual(len(paths), 2)
            slider = next(p for p in paths if "SLIDER" in p.name)
            with zipfile.ZipFile(slider) as archive:
                model = ET.fromstring(archive.read("3D/3dmodel.model"))
            resources = model.find(f"{{{CORE}}}resources")
            meshes = {n.get("name"): n for n in resources.findall(f"{{{CORE}}}object")}
            node = meshes[exp.SLIDER_NAMES["на_столе_пробный_ползунок"]]
            vertices = node.find(f"{{{CORE}}}mesh/{{{CORE}}}vertices")
            xs = [float(v.get("x")) for v in vertices if float(v.get("z")) > 6]
            self.assertAlmostEqual(min(xs), 34+.8-1.8, delta=.005)
            self.assertAlmostEqual(max(xs), 34+.8+1.8, delta=.005)
        self.assertEqual(before, hashlib.sha256(exp.PRINT_3MF.read_bytes()).hexdigest())

    def test_diagnostic_report_is_bound_to_current_print_meshes(self):
        report = json.loads((ROOT / "docs" / "clover_v10_repaired_diagnostics.json").read_text(encoding="utf-8"))
        self.assertEqual(report["source_v9_sha256"], maker.SOURCE_SHA256)
        self.assertEqual(report["assembly_sha256"], hashlib.sha256(maker.ASSEMBLY.read_bytes()).hexdigest())
        for _scene, path, _names, _title in exp.LAYOUTS:
            self.assertEqual(report["plates_sha256"][path.name], hashlib.sha256(path.read_bytes()).hexdigest())
        for label in LABELS:
            scene, name = exp.PROBE_OBJECTS[label]
            obj = self.scenes[scene].scene.objects[name]
            self.assertEqual(oriented_facet_sha256(export_stl([obj])), report["probes"][label]["oriented_facet_sha256"])
        self.assertEqual(report["fine_screw"]["profile"], "fine_no_support")
        self.assertEqual(report["fine_screw"]["oriented_facet_sha256"], report["probes"]["screw"]["oriented_facet_sha256"])
        for label in ("body", "holder_body"):
            for window in report["probes"][label]["regions"]:
                start, end = window["layers"]
                self.assertEqual(len(window["model_segments_by_layer"]), end-start+1)
                self.assertFalse(window["support_segments_by_layer"])
        windows = {r["name"]: r for r in report["probes"]["spring_v8"]["regions"]}
        for name in ("rail_1", "rail_2"):
            self.assertEqual(len(windows[name]["model_segments_by_layer"]), 4)
        self.assertFalse(windows["slot"]["model_segments_by_layer"])


if __name__ == "__main__":
    unittest.main()
