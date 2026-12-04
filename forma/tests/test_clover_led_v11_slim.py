"""Geometric regression tests for the unprinted V11 concept.

Rigid CAD collision checks and prescribed animation do not prove physical fit,
flex, fatigue, removal of supports, electrical isolation or safety. A known
straight-LED-lead/holder collision is explicitly asserted rather than hidden.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import json
import shutil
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
    import igl.copyleft.cgal as cgal
except ImportError:
    cgal = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.run import build  # noqa: E402
from forma.geometry import export_stl  # noqa: E402
from export_clover_led_threaded_prototype import CORE  # noqa: E402
from collect_clover_led_v9_cleaned_diagnostics import oriented_facet_sha256  # noqa: E402
import make_clover_led_v11_slim as maker  # noqa: E402
import export_clover_led_v11_slim as exp  # noqa: E402

DIRECTIONS = (("верх", 0), ("право", -90), ("низ", 180), ("лево", 90))


def built(path, **overrides):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent,
                   overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def overlap(a, b):
    return abs((a ^ b).volume())


def difference(a, b):
    return abs((a-b).volume()) + abs((b-a).volume())


def extents(m):
    b = np.asarray(m.bounding_box()).reshape(2, 3)
    return b[1] - b[0]


class SlimV11Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly = built(maker.ASSEMBLY)
        cls.scenes = {scene: built(scene) for scene, *_ in exp.LAYOUTS}

    def obj(self, name):
        return self.assembly.scene.objects[name].manifold

    def test_pinned_v10_stl_and_reproducible_sources(self):
        self.assertEqual(hashlib.sha256(maker.SOURCE.read_bytes()).hexdigest(), maker.SOURCE_SHA256)
        self.assertEqual(hashlib.sha256(maker.ELECTRONICS.read_bytes()).hexdigest(), maker.ELECTRONICS_SHA256)
        self.assertEqual(maker.REFERENCE.read_bytes(), maker.ELECTRONICS.read_bytes())
        self.assertEqual(len(maker.outputs()), 7)
        for path, expected in maker.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), expected, path.name)
        assembly = maker.ASSEMBLY.read_text(encoding="utf-8")
        self.assertIn("ПРЯМЫЕ ВЫВОДЫ LED ИЗ STL ПЕРЕСЕКАЮТ ОТСЕК", assembly)
        self.assertIn("НЕ ПЕЧАТАТЬ", assembly)
        for path, *_ in exp.LAYOUTS:
            self.assertNotIn("import file=clover_v11_reference_electronics.stl", path.read_text(encoding="utf-8"))

    def test_reference_resolves_for_cli_directory_and_gui_imports(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cli_dir, gui_dir = root / "scenarios", root / "gui_data"
            cli_dir.mkdir()
            (gui_dir / "imports").mkdir(parents=True)
            for directory in (cli_dir, gui_dir / "imports"):
                shutil.copyfile(maker.REFERENCE, directory / maker.REFERENCE.name)
            # CLI uses the directory containing the scenario as base_dir.
            cli = build(maker.ASSEMBLY.read_text(encoding="utf-8"), base_dir=cli_dir, analyze_model=False)
            self.assertTrue(cli.ok, cli.error)
            # Local GUI resolves relative imports from its data/imports folder.
            gui = build(maker.ASSEMBLY.read_text(encoding="utf-8"), base_dir=gui_dir, analyze_model=False)
            self.assertTrue(gui.ok, gui.error)
            self.assertAlmostEqual(gui.scene.objects["макет_отсека"].manifold.volume(),
                                   cli.scene.objects["макет_отсека"].manifold.volume(), delta=1e-6)

    def test_dimensions_contact_and_the_unresolved_lead_interference(self):
        body, lid, holder, led = (self.obj(n) for n in
                                  ("корпус_клевера", "крышка_клевера", "макет_отсека", "макет_LED"))
        self.assertAlmostEqual(extents(body)[2], 12.0, delta=1e-5)
        self.assertAlmostEqual(extents(lid)[2], 1.2, delta=1e-5)
        self.assertAlmostEqual(extents(self.obj("сердце_оболочка"))[2], 1.6, delta=1e-5)
        np.testing.assert_allclose(extents(holder), [24, 31, 6.5], atol=1e-4)
        np.testing.assert_allclose(extents(self.obj("макет_штатного_рычага")), [3, 1.999, 2], atol=1e-4)
        self.assertAlmostEqual(lid.bounding_box()[5], holder.bounding_box()[2], delta=1e-6)
        self.assertLess(overlap(lid, holder), 1e-7)
        self.assertAlmostEqual(lid.min_gap(holder, .5), 0, delta=1e-6)
        area = (holder.slice(-6.4999) ^ lid.slice(-6.5001)).area()
        self.assertGreater(area, 650)  # sampled nominal flat contact, not pressure
        self.assertLess(overlap(holder, body), 1e-7)
        self.assertLess(overlap(led, body), 1e-7)
        led_body = led ^ mf.Manifold.cube([8, 8, 15]).translate([-4, -4, .8])
        legs = led - led_body
        self.assertLess(overlap(led_body, holder), 1e-7)
        self.assertAlmostEqual(overlap(legs, holder), .181018, delta=.0001)
        self.assertAlmostEqual(led_body.bounding_box()[2] - holder.bounding_box()[5], .8, delta=1e-5)
        # This FAILS a complete electrical assembly by design and must stay visible.
        self.assertIn("прямые ножки", maker.ASSEMBLY.read_text(encoding="utf-8").lower())

    def test_flat_recesses_and_deep_screw_cross(self):
        lid = self.obj("крышка_заг")
        for name in ("клеймо", "стрелка_лев", "стрелка_прав", "дорожка"):
            recess = self.obj(name) ^ lid
            z = recess.bounding_box()
            self.assertAlmostEqual(z[2], -7.7, delta=1e-5, msg=name)
            self.assertAlmostEqual(z[5], -7.3, delta=1e-5, msg=name)
            self.assertLess(overlap(recess, self.obj("крышка_клевера")), 1e-7)
        for name in ("стрелка_лев", "стрелка_прав"):
            self.assertAlmostEqual(overlap(self.obj(name), lid), .68, delta=1e-4)
            self.assertLess(overlap(self.obj(name), self.obj("дорожка")), 1e-7)
        slot = self.obj("шлиц1") ^ self.obj("винт_заг")
        self.assertAlmostEqual(slot.bounding_box()[2], -7.7, delta=1e-5)
        self.assertAlmostEqual(slot.bounding_box()[5], -6.1, delta=1e-5)
        self.assertLess(overlap(slot, self.obj("винт_Р3_мест")), 1e-7)
        self.assertEqual(len(self.obj("винт_Р3_мест").decompose()), 1)

    def test_beam_dimensions_and_distinguish_hook_width_from_projection(self):
        for name in ("ножка_л", "ножка_п", "ножка_щелчка"):
            section = self.obj(name).slice(2.0)
            bounds = np.asarray(section.bounds()).reshape(2, 2)
            np.testing.assert_allclose(bounds[1]-bounds[0], [1.6, 1.6], atol=1e-4, err_msg=name)
        for name in ("фиксатор_сердца", "пята"):
            self.assertGreaterEqual(min(extents(self.obj(name))[:2]), 1.6-1e-5, name)
        for name in ("лапка_л", "лапка_п"):
            section = self.obj(name).slice(-7.0)
            bounds = np.asarray(section.bounds()).reshape(2, 2)
            np.testing.assert_allclose(bounds[1]-bounds[0], [1.6, 1.6], atol=1e-5, err_msg=name)
            self.assertLess(overlap(self.obj(name), self.obj("вилка")), 1e-7)
            self.assertGreater(self.obj(name).min_gap(self.obj("вилка"), 2), .09)
        for name in ("вилка_ствол_л", "вилка_ствол_п"):
            np.testing.assert_allclose(extents(self.obj(name))[:2], [1.6, 1.6], atol=1e-5)
        for suffix in ("", "2"):
            beam, tooth = self.obj("балка_отсека_п"+suffix), self.obj("зуб_отсека_п"+suffix)
            np.testing.assert_allclose(extents(beam)[:2], [1.6, 2.0], atol=1e-5)
            self.assertAlmostEqual(extents(tooth)[0], 2.0, delta=1e-5)
            self.assertAlmostEqual(beam.bounding_box()[0]-tooth.bounding_box()[0], .4, delta=1e-5)
            for side in ("л", "п"):
                clip = self.obj("лапка_отсека_"+side+suffix)
                self.assertGreater(overlap(clip, self.obj("корпус_пазы")), 1)
                self.assertLess(abs((clip-self.obj("корпус_клевера")).volume()), .01)
                self.assertLess(overlap(clip, self.obj("макет_отсека")), 1e-7)
                self.assertLess(overlap(clip, self.obj("крышка_клевера")), 1e-7)
        led_beam, led_tooth = self.obj("балка_LED_п"), self.obj("зуб_LED_п")
        np.testing.assert_allclose(extents(led_beam)[:2], [1.6, 1.8], atol=1e-5)
        self.assertAlmostEqual(extents(led_tooth)[0], 2.0, delta=1e-5)
        self.assertAlmostEqual(led_beam.bounding_box()[0]-led_tooth.bounding_box()[0], .4, delta=1e-5)
        self.assertGreater(overlap(self.obj("лапка_LED_п"), self.obj("корпус_пазы")), .5)
        # Projection is deliberately NOT 2 mm; no claim of a 2-mm overhang.

    def test_known_assembly_pairs(self):
        allowed = frozenset(("макет_LED", "макет_отсека"))
        colliding = []
        for a, b in combinations(self.assembly.visible_solids(), 2):
            value = overlap(a.manifold, b.manifold)
            if value > 1e-6:
                colliding.append(frozenset((a.name, b.name)))
                self.assertEqual(frozenset((a.name, b.name)), allowed, (a.name, b.name, value))
        self.assertEqual(colliding, [allowed])
        self.assertLess(overlap(self.obj("ползунок"), self.obj("макет_штатного_рычага")), 1e-7)
        self.assertAlmostEqual(self.obj("ползунок").min_gap(self.obj("макет_штатного_рычага"), 1), .2, delta=1e-5)

    def test_slider_selected_positions_and_discrete_snap_retention(self):
        for position in (-.6, -.3, 0, .3, .6):
            r = built(maker.ASSEMBLY, slider_pos=position)
            obj = lambda n: r.scene.objects[n].manifold
            slider = obj("ползунок")
            for obstacle in ("корпус_клевера", "крышка_клевера", "макет_отсека", "макет_штатного_рычага"):
                self.assertLess(overlap(slider, obj(obstacle)), 1e-6, (position, obstacle))
            self.assertGreaterEqual(slider.min_gap(obj("макет_штатного_рычага"), 1), .0999)
        # A rigid pull towards the outside intersects the lid at the hooks;
        # this is not a strength/elasticity or actual switch-travel test.
        self.assertGreater(overlap(self.obj("ползунок").translate([0, 0, -.2]), self.obj("крышка_клевера")), .05)

    def test_heart_spring_prescribed_poses_and_capture(self):
        for press in (0, .25, .4, .5, .75, 1):
            r = built(maker.ASSEMBLY, **{f"press_{n}": press for n in ("top", "right", "bottom", "left")})
            obj = lambda n: r.scene.objects[n].manifold
            for direction, _angle in DIRECTIONS:
                body, leaf, spring, ridge = (obj(n) for n in
                    ("корпус_клевера", "лист_"+direction, "пружина_"+direction, "гребень_"+direction))
                self.assertLess(overlap(spring, body), 1e-6, (direction, press))
                self.assertLess(overlap(spring, leaf), 1e-6, (direction, press))
                contact = leaf ^ body
                self.assertLess(abs((contact-ridge).volume()), 1e-6, (direction, press))
                if press == .4:
                    # Rigid animation intersects the click ridge: no flex was solved.
                    self.assertGreater(abs(contact.volume()), .006, direction)
                    self.assertLess(abs(contact.volume()), .009, direction)
        spring, heart, body = self.obj("пружина_верх_мест"), self.obj("сердце_мест"), self.obj("корпус_клевера")
        self.assertGreater(overlap(spring.translate([.3, 0, 0]), heart), .01)
        self.assertGreater(overlap(spring.translate([-.2, 0, 0]), body), .1)
        for z in (0, 1, 2, 3, 4, 5):
            self.assertLess(overlap(spring.translate([1.9, 0, z]), body), 1e-6)
        self.assertGreater(overlap(heart.translate([0, 0, .5]), body), .05)
        control = self.scenes[maker.BUTTON].scene.objects["контроль_V7_прорезной"].manifold
        self.assertLess(overlap(control, body), 1e-6)
        self.assertLess(overlap(control, heart), 1e-6)
        self.assertGreater(control.volume(), spring.volume()+3)

    def test_custom_thread_samples_in_body_and_coupon(self):
        coupon = self.scenes[maker.THREAD].scene.objects
        for index, gap in enumerate((.15, .20, .25), 1):
            r = built(maker.ASSEMBLY, thread_gap=gap)
            obj = lambda n: r.scene.objects[n].manifold
            for side, x in (("левый", -15.6), ("правый", 15.6)):
                for dz in np.linspace(-3.2, 0, 17):
                    screw = obj("винт_"+side).translate([-x,0,0]).rotate([0,0,450*float(dz)]).translate([x,0,float(dz)])
                    self.assertLess(overlap(screw, obj("корпус_клевера")), 1e-6, (gap, side, dz))
                    self.assertLess(overlap(screw, obj("крышка_клевера")), 1e-6, (gap, side, dz))
            x = (5,15,25)[index-1]
            block = coupon[f"на_столе_блок_{index}"].manifold
            screw = coupon["винт_Р3_мест"].manifold.rotate([180,0,0]).translate([x,5,.01])
            for dz in np.linspace(0, 4, 21):
                moved = screw.translate([-x,-5,0]).rotate([0,0,450*float(dz)]).translate([x,5,float(dz)])
                self.assertLess(overlap(moved, block), 1e-6, (gap, dz))
            self.assertGreater(overlap(screw.translate([0,0,.3]), block), .5)

    def test_plate_orientation_and_separation(self):
        expected = {maker.PLATE: 13, maker.BUTTON: 4, maker.SLIDER: 3,
                    maker.LED: 2, maker.HOLDER: 3, maker.THREAD: 6}
        for path, count in expected.items():
            solids = self.scenes[path].visible_solids()
            self.assertEqual(len(solids), count, path.name)
            for obj in solids:
                mesh = obj.manifold
                self.assertEqual(mesh.status(), mf.Error.NoError, obj.name)
                self.assertEqual(len(mesh.decompose()), 1, obj.name)
                self.assertGreater(mesh.volume(), 0)
                self.assertAlmostEqual(mesh.bounding_box()[2], 0, delta=1e-5, msg=obj.name)
            for a, b in combinations(solids, 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (path.name, a.name, b.name))
        plate_lid = self.scenes[maker.PLATE].scene.objects["на_столе_крышка"].manifold
        self.assertLess(difference(plate_lid, self.obj("крышка_клевера").translate([78,32,7.7])), 1e-6)
        self.assertGreater(overlap(self.obj("крышка_клевера").translate([78,32,7.7]), plate_lid), 1000)

    def test_exported_3mf_matches_scenes_and_build_items(self):
        for scene, path, names, title in exp.LAYOUTS:
            objects = self.scenes[scene].visible_solids()
            data = path.read_bytes()
            self.assertTrue(exp.same_3mf(data, exp.make_3mf(objects, names, title, exp.DESCRIPTION)), path.name)
            with zipfile.ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                self.assertFalse(any(n.lower().endswith((".gcode", ".gco")) for n in archive.namelist()))
                model = ET.fromstring(archive.read("3D/3dmodel.model"))
            self.assertEqual(model.get("unit"), "millimeter")
            ns = "{"+CORE+"}"
            resources = model.find(ns+"resources")
            mesh_names = {n.get("name") for n in resources.findall(ns+"object") if n.find(ns+"mesh") is not None}
            self.assertEqual(mesh_names, set(names.values()))
            self.assertEqual(len(model.find(ns+"build")), len(names))

    def test_thread_coupon_vertices_do_not_coincide_when_rounded_to_one_micron(self):
        # This targets a former Cura overlapping-faces warning. It checks one
        # quantization rule, not all sliver triangles or all slicers' behavior.
        ns = "{"+CORE+"}"
        with zipfile.ZipFile(exp.THREAD_3MF) as archive:
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
        blocks = 0
        for obj in model.find(ns+"resources").findall(ns+"object"):
            if not obj.get("name", "").startswith("BLOCK_"):
                continue
            mesh = obj.find(ns+"mesh")
            verts = np.asarray([[float(n.attrib[d]) for d in ("x", "y", "z")]
                                for n in mesh.find(ns+"vertices")])
            faces = np.asarray([[int(n.attrib[d]) for d in ("v1", "v2", "v3")]
                                for n in mesh.find(ns+"triangles")])
            triangles = np.rint(verts[faces] * 1000).astype(np.int64)
            repeated = np.any(np.all(triangles == np.roll(triangles, 1, axis=1), axis=2), axis=1)
            self.assertFalse(repeated.any(), obj.get("name"))
            blocks += 1
        self.assertEqual(blocks, 3)

    def test_diagnostic_report_identifies_current_parts_and_preserves_issues(self):
        path = ROOT / "docs" / "clover_v11_slim_diagnostics.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        sha = lambda data: hashlib.sha256(data).hexdigest()
        self.assertEqual(report["v10_source_sha256"], maker.SOURCE_SHA256)
        self.assertEqual(report["provided_stl_sha256"], maker.ELECTRONICS_SHA256)
        self.assertEqual(report["assembly_sha256"], sha(maker.ASSEMBLY.read_bytes()))
        for _scene, plate, _names, _title in exp.LAYOUTS:
            self.assertEqual(report["plates_sha256"][plate.name], sha(plate.read_bytes()), plate.name)
        self.assertEqual(set(report["standard_probes"]), set(exp.PROBE_OBJECTS))
        for label, (scene, name) in exp.PROBE_OBJECTS.items():
            item = report["standard_probes"][label]
            mesh = export_stl([self.scenes[scene].scene.objects[name]])
            self.assertEqual(item["oriented_facet_sha256"], oriented_facet_sha256(mesh), label)
        self.assertEqual(report["standard_probes"]["body"]["status"], "completed_with_engine_warning")
        self.assertTrue(report["standard_probes"]["body"]["warnings"])
        self.assertEqual(report["fine_screw_attempt"]["status"], "engine_reported_error_not_a_clean_slice")
        self.assertTrue(any(w.startswith("[error]") for w in report["fine_screw_attempt"]["warnings"]))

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

    @unittest.skipIf(cgal is None, "install libigl for independent self-intersection detection")
    def test_exported_meshes_have_no_detected_self_intersections(self):
        ns = "{"+CORE+"}"
        total = 0
        for _scene, path, _names, _title in exp.LAYOUTS:
            with zipfile.ZipFile(path) as archive:
                model = ET.fromstring(archive.read("3D/3dmodel.model"))
            for obj in model.find(ns+"resources").findall(ns+"object"):
                mesh = obj.find(ns+"mesh")
                if mesh is None:
                    continue
                vertices = np.asarray([[float(n.attrib[d]) for d in ("x","y","z")]
                                       for n in mesh.find(ns+"vertices")], dtype=np.float64)
                faces = np.asarray([[int(n.attrib[d]) for d in ("v1","v2","v3")]
                                    for n in mesh.find(ns+"triangles")], dtype=np.int64)
                _, _, pairs, _, _ = cgal.remesh_self_intersections(
                    vertices, faces, detect_only=True, first_only=False)
                self.assertEqual(len(pairs), 0, (path.name, obj.get("name")))
                total += 1
        self.assertEqual(total, 31)


if __name__ == "__main__":
    unittest.main()
