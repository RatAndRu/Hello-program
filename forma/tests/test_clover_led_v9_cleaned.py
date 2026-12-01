"""Regression checks for the unprinted V9 geometry and its separate 3MFs.

Cutter coverage is in model coordinates, not an automatic interpretation of
user annotations. Sampled poses and prescribed warps do NOT establish elastic
strain, force, fatigue, real component fit, electrical safety or print success.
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.geometry import export_stl  # noqa: E402
from forma.run import build  # noqa: E402
from export_clover_led_threaded_prototype import CORE, zip_fixed  # noqa: E402
import make_clover_led_v8_lightened as v8  # noqa: E402
import make_clover_led_v9_cleaned as maker  # noqa: E402
import export_clover_led_v9_cleaned as exp  # noqa: E402
from collect_clover_led_v9_cleaned_diagnostics import LABELS, oriented_facet_sha256  # noqa: E402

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


def bend_heart(cap, amount=.18):
    """Prescribe inward/outward tip motion, not an elasticity solution."""
    def warp(points):
        p = points.copy()
        x, y, z = (p[:, i].copy() for i in range(3))
        t = np.clip((4.05-z)/5.75, 0, 1)
        delta = amount*t*t*(3-t)/2
        legs = (np.abs(x)>4.5) & (np.abs(x)<6.6) & (y>18.199) & (y<19.201) & (z<4.05)
        detent = (x>2.6) & (x<3.8) & (y>18.549) & (y<19.551) & (z<4.05)
        p[legs, 0] -= np.sign(x[legs])*delta[legs]
        p[detent, 0] += delta[detent]
        return p
    return cap.refine(3).warp_batch(warp)


def bend_holder(clip, sign, amount):
    def warp(points):
        p = points.copy()
        t = np.clip((-5.4-p[:, 2])/4.8, 0, 1)
        p[:, 0] += sign*amount*t*t*(3-2*t)
        return p
    return clip.refine(3).warp_batch(warp)


def bend_slider(clip, sign, amount):
    def warp(points):
        p = points.copy()
        t = np.clip((p[:, 2]+13.6)/2.5, 0, 1)
        p[:, 1] += sign*amount*t*t*(3-t)/2
        return p
    return clip.refine(2).warp_batch(warp)


class ThreeMFSignatureTests(unittest.TestCase):
    @staticmethod
    def fixture(reordered=False, *, flip=False, move=False, color=False, transform=False):
        ns = "{" + CORE + "}"
        root = ET.Element(ns+"model", {"unit": "millimeter"})
        res = ET.SubElement(root, ns+"resources")
        obj = ET.SubElement(res, ns+"object", {"id": "2", "name": "test", "type": "model"})
        mesh = ET.SubElement(obj, ns+"mesh")
        vn, tn = ET.SubElement(mesh, ns+"vertices"), ET.SubElement(mesh, ns+"triangles")
        v = [[0,0,0], [1,0,0], [0,1,0], [0,0,1]]
        t = [(0,2,1), (0,1,3), (1,2,3), (2,0,3)]
        if move:
            v[0][0] = .001
        if flip:
            t[0] = tuple(reversed(t[0]))
        colors = [0, 0, 1, 1]
        if color:
            colors[0] = 1
        if reordered:
            order = [3,1,0,2]
            inverse = {old: new for new, old in enumerate(order)}
            v = [v[i] for i in order]
            t = [(inverse[b], inverse[c], inverse[a]) for a,b,c in t]
            t, colors = t[::-1], colors[::-1]
        for p in v:
            ET.SubElement(vn, ns+"vertex", dict(zip(("x", "y", "z"), map(str, p))))
        for indices, index in zip(t, colors):
            attrs = dict(zip(("v1", "v2", "v3"), map(str, indices)))
            ET.SubElement(tn, ns+"triangle", {**attrs, "pid": "1", "p1": str(index)})
        build = ET.SubElement(root, ns+"build")
        item = {"objectid": "2"}
        if transform:
            item["transform"] = "1 0 0 0 1 0 0 0 1 0 0 1"
        ET.SubElement(build, ns+"item", item)
        return zip_fixed({"3D/3dmodel.model": ET.tostring(root, encoding="utf-8"), "other": b"test"})

    def test_mesh_order_is_irrelevant_but_geometry_winding_colors_and_build_are_not(self):
        source = self.fixture()
        self.assertTrue(exp.same_3mf(source, self.fixture(reordered=True)))
        for change in ("flip", "move", "color", "transform"):
            with self.subTest(change=change):
                self.assertFalse(exp.same_3mf(source, self.fixture(**{change: True})))
        self.assertFalse(exp.same_3mf(source, b"not a 3mf"))


class CleanedV9Tests(unittest.TestCase):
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

    def test_pinned_source_and_seven_generated_files(self):
        self.assertEqual(hashlib.sha256(maker.SOURCE.read_bytes()).hexdigest(), maker.SOURCE_SHA256)
        self.assertEqual(maker.SOURCE, v8.ASSEMBLY)
        self.assertEqual(len(maker.outputs()), 7)
        for path, text in maker.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), text, path.name)
        for fragment in ("НЕ ПЕЧАТАТЬ её целиком", "изоляция проводов", "нестандартная"):
            self.assertIn(fragment, self.text)

    def test_assemblies_and_print_scenes_have_one_component_per_part(self):
        expected = {maker.PLATE: 13, maker.BUTTON_TEST: 4, maker.SLIDER_TEST: 2,
                    maker.LED_TEST: 2, maker.HOLDER_TEST: 2, maker.THREAD_TEST: 6}
        visible = self.assembly.visible_solids()
        self.assertEqual(len(visible), 23)
        for obj in visible:
            self.assertEqual(obj.manifold.status(), mf.Error.NoError, obj.name)
            self.assertEqual(len(obj.manifold.decompose()), 1, obj.name)
        for path, count in expected.items():
            objects = self.scenes[path].visible_solids()
            self.assertEqual(len(objects), count, path.name)
            for obj in objects:
                with self.subTest(scene=path.name, part=obj.name):
                    mesh = obj.manifold
                    self.assertEqual(mesh.status(), mf.Error.NoError)
                    self.assertEqual(len(mesh.decompose()), 1)
                    self.assertGreater(mesh.volume(), 0)
                    self.assertAlmostEqual(mesh.bounding_box()[2], 0, delta=1e-5)
            for a, b in combinations(objects, 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (path.name, a.name, b.name))

    def test_end_cuts_cover_both_intended_box_volumes_after_all_unions(self):
        # These deliberately specified boxes are our interpretation of the
        # screenshot; covering them cannot prove that interpretation is correct.
        boxes = (([-10.8, 16.2, -11.5], [21.6, 2.1, 9], "стенка_открыть"),
                 ([-5, 11.95, -2.51], [10, 6.35, 5.66], "навес_открыть"))
        for origin, size, tool_name in boxes:
            target = mf.Manifold.cube(size).translate(origin)
            self.assertLess(abs((target-self.obj(tool_name)).volume()), 1e-6, tool_name)
            self.assertGreater(overlap(target, self.oldobj("корпус_клевера")), 150)
            self.assertLess(overlap(target, self.obj("корпус_клевера")), 1e-6)
        tool = self.obj("перекрытие_удалить")
        self.assertLess(overlap(tool, self.obj("корпус_клевера")), 1e-6)
        self.assertGreater(overlap(tool, self.obj("мостик_ушка")), 10)
        self.assertGreater(overlap(tool, self.obj("рез_кнопка_верх")), 1)
        self.assertEqual(len(self.obj("корпус_клевера").decompose()), 1)
        self.assertLess(self.obj("корпус_клевера").volume(), self.oldobj("корпус_клевера").volume()-400)
        # Opening into the button and trimming the bridge are significant:
        # this test says nothing about strength, isolation, or visual fidelity.

    def test_internal_roundovers_shelf_anchors_and_leg_gussets(self):
        for name in ("ход_пружины_мест", "гнездо_корня_мест", "ход_фиксатора_мест",
                     "направляющая_л", "направляющая_п", "ход_щелчка"):
            self.assertGreater(difference(self.obj(name), self.oldobj(name)), .01, name)
        for name in ("стык_дна_низ", "стык_дна_верх"):
            self.assertGreater(self.obj(name).volume(), .1)
        for name in ("полка_нижняя", "полка_верхняя", "опора_нижняя", "опора_верхняя"):
            self.assertGreater(difference(self.obj(name), self.oldobj(name)), .01, name)
        for suffix in ("нижний", "верхний"):
            anchor = self.obj("анкер_"+suffix)
            shelf = self.obj("полка_"+("нижняя" if suffix == "нижний" else "верхняя"))
            self.assertGreater(overlap(anchor, self.obj("корпус_пазы")), .05)
            self.assertGreater(overlap(anchor, shelf), .015)
            self.assertLess(overlap(anchor, self.obj("пружина_верх_мест")), 1e-6)
        for d, _angle in DIRECTIONS:
            pieces = self.obj("полки_"+d).decompose()
            self.assertEqual(len(pieces), 2)
            for piece in pieces:
                self.assertGreater(overlap(piece, self.obj("корпус_пазы")-self.obj("перекрытие_удалить")), .05)
        for side in ("л", "п"):
            leg = self.obj("ножка_"+side)
            gusset = self.obj("переход_ножки_"+side)
            self.assertGreater(difference(leg, self.oldobj("ножка_"+side)), .01)
            self.assertGreater(overlap(gusset, leg), .02)
            self.assertGreater(overlap(gusset, self.obj("сердце_оболочка")), .04)
        self.assertEqual(len(self.obj("сердце_мест").decompose()), 1)

    def test_four_holder_beams_are_preserved_and_ribs_are_changed(self):
        for suffix in ("", "2"):
            beam = self.obj("балка_отсека_п"+suffix)
            self.assertLess(difference(beam, self.oldobj("балка_отсека_п"+suffix)), 1e-6)
            b = beam.bounding_box()
            np.testing.assert_allclose([b[3]-b[0], b[4]-b[1], b[5]-b[2]], [.8, 2, 6.3], atol=1e-5)
            rib = self.obj("ребро_отсека_п"+suffix)
            self.assertGreater(difference(rib, self.oldobj("ребро_отсека_п"+suffix)), .2)
            self.assertGreater(overlap(rib, beam), .5)
            self.assertGreater(overlap(rib, self.obj("корпус_пазы")), .5)
            for side in ("л", "п"):
                clip = self.obj("лапка_отсека_"+side+suffix)
                self.assertGreater(overlap(clip, self.obj("корпус_пазы")), 1.4)
                self.assertLess(overlap(clip, self.obj("макет_отсека")), 1e-6)
                self.assertLess(overlap(clip, self.obj("макет_крышечки")), 1e-6)

    def test_separate_v8_spring_and_exact_v7_slotted_control(self):
        spring = self.obj("пружина_верх_мест")
        self.assertLess(difference(spring, self.oldobj("пружина_верх_мест")), 1e-7)
        control = self.scenes[maker.BUTTON_TEST].scene.objects["контроль_V7_прорезной"].manifold
        self.assertLess(difference(control, self.old_control.scene.objects["пружина_верх_мест"].manifold), 1e-7)
        self.assertLess(spring.volume(), control.volume()-3.5)
        for d, _angle in DIRECTIONS:
            self.assertEqual(len(self.obj("пружина_"+d).decompose()), 1)
            self.assertLess(overlap(self.obj("пружина_"+d), self.obj("корпус_клевера")), 1e-6)
        for press in (0, .25, .5, .75, 1):
            r = built(self.text, press_top=press)
            flex = r.scene.objects["пружина_верх"].manifold
            self.assertEqual(len(flex.decompose()), 1)
            self.assertLess(overlap(flex, r.scene.objects["корпус_клевера"].manifold), 1e-6)
            self.assertLess(overlap(flex, r.scene.objects["лист_верх"].manifold), 1e-6)

    def test_four_hearts_sampled_motion_retention_and_spring_insertion(self):
        body = self.obj("корпус_клевера")
        spring = self.obj("пружина_верх_мест")
        for d, angle in DIRECTIONS:
            leaf, ridge = self.obj("лист_"+d), self.obj("гребень_"+d)
            peak = 0
            for z in np.linspace(0, 1, 21):
                contact = leaf.translate([0, 0, -float(z)]) ^ body
                self.assertLess(abs((contact-ridge).volume()), 1e-6, (d, z))
                peak = max(peak, abs(contact.volume()))
            self.assertGreater(peak, .001)
            self.assertLess(peak, .02)
            self.assertGreater(overlap(leaf.translate([0, 0, -1.06]), body), .5)
            for name in ("ножка_л", "ножка_п"):
                leg = self.obj(name).rotate([0, 0, angle])
                self.assertLess(overlap(leg, body), 1e-6)
                for z in (.25, .5, 1.0, 1.5):
                    self.assertGreater(overlap(leg.translate([0, 0, z]), body), .005, (d, name, z))
            for z in np.linspace(0, 5, 11):
                self.assertLess(overlap(spring.translate([1.9, 0, float(z)]).rotate([0, 0, angle]), body), 1e-6)
            for x in np.linspace(0, 1.9, 20):
                self.assertLess(overlap(spring.translate([float(x), 0, 0]).rotate([0, 0, angle]), body), 1e-6)
        # The narrow rigid detent collision and retained hook do not prove a click.

    def test_heart_insertion_under_prescribed_deflection(self):
        flex = bend_heart(self.obj("лист_верх"))
        self.assertEqual(flex.status(), mf.Error.NoError)
        self.assertEqual(len(flex.decompose()), 1)
        for d, angle in DIRECTIONS:
            spring = self.obj("пружина_верх").rotate([0, 0, angle])
            for z in np.linspace(0, 6, 31):
                cap = flex.translate([0, 0, float(z)]).rotate([0, 0, angle])
                self.assertLess(overlap(cap, self.obj("корпус_клевера")), 1e-6, (d, z))
                self.assertLess(overlap(cap, spring), 1e-6, (d, z))
        # A prescribed 0.18-mm smooth warp is not material behavior or proof of assembly.

    def test_holder_sampled_path_under_prescribed_deflection(self):
        fixed_names = ["корпус_пазы", "ушко", "гребень_верх", "гребень_право", "гребень_низ", "гребень_лево",
                       "полки_верх", "полки_право", "полки_низ", "полки_лево", "лапка_LED_п", "лапка_LED_л"]
        fixed = mf.Manifold()
        for name in fixed_names:
            fixed += self.obj(name)
        fixed -= self.obj("перекрытие_удалить")
        clips = [self.obj("лапка_отсека_"+side+suffix) for suffix in ("", "2") for side in ("л", "п")]
        original = fixed
        for clip in clips:
            original += clip
        self.assertLess(difference(original, self.obj("корпус_клевера")), .001)
        target = self.obj("макет_отсека") + self.obj("макет_крышечки")
        for amount in (.25, .40):
            flex = fixed
            for clip, sign in zip(clips, (-1, 1, -1, 1)):
                bent = bend_holder(clip, sign, amount)
                self.assertGreater(overlap(bent, fixed), 1.4)
                flex += bent
            self.assertEqual(len(flex.decompose()), 1)
            for z in np.linspace(-15, 0, 61):
                self.assertLess(overlap(target.translate([0, 0, float(z)]), flex), 1e-6, (amount, z))

    def test_slider_sampled_positions_and_prescribed_insertions(self):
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
            straight = base + obj("лапка_л") + obj("лапка_п")
            self.assertGreater(overlap(straight.translate([0, 0, -1]), obj("крышка_клевера")), .05)
            bent = base + bend_slider(obj("лапка_л"), 1, .3) + bend_slider(obj("лапка_п"), -1, .3)
            self.assertEqual(len(bent.decompose()), 1)
            for x in (-.6, 0, .6):
                for z in np.linspace(-5, 0, 51):
                    self.assertLess(overlap(bent.translate([x, 0, float(z)]), obj("крышка_клевера")), 1e-6)
        # The nominal +/-0.6 parameter is not claimed to be a physical stop.

    def test_nonstandard_threads_and_selected_mating_poses(self):
        for name in ("резьба_внутр_гребень", "резьба_наруж_гребень"):
            self.assertLess(difference(self.obj(name), self.oldobj(name)), 1e-6)
        for gap in (.15, .20, .25):
            r = built(self.text, thread_gap=gap)
            obj = lambda n: r.scene.objects[n].manifold
            for side, x in (("левый", -15.6), ("правый", 15.6)):
                screw = obj("винт_"+side)
                for dz in np.linspace(-3.2, 0, 9):
                    moved = screw.translate([-x, 0, 0]).rotate([0, 0, 450*float(dz)]).translate([x, 0, float(dz)])
                    self.assertLess(overlap(moved, obj("корпус_клевера")), 1e-6)
                    self.assertLess(overlap(moved, obj("крышка_клевера")), 1e-6)

    def test_resting_pairs_except_tiny_inherited_mock_electrical_contacts(self):
        known = {frozenset(("макет_LED", "катод_LED")), frozenset(("минус_отсека", "катод_LED"))}
        for a, b in combinations(self.assembly.visible_solids(), 2):
            maximum = .001 if frozenset((a.name, b.name)) in known else 1e-6
            self.assertLess(overlap(a.manifold, b.manifold), maximum, (a.name, b.name))

    def test_all_3mf_objects_match_current_sources_and_have_build_items(self):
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
    def test_3mf_independent_readback(self):
        for _scene, path, names, _title in exp.LAYOUTS:
            with self.subTest(path=path.name):
                model = lib3mf.get_wrapper().CreateModel()
                reader = model.QueryReader("3mf")
                reader.ReadFromFile(str(path))
                self.assertEqual(reader.GetWarningCount(), 0)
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

    def test_configured_export_is_separate_and_moves_fork(self):
        before = hashlib.sha256(exp.PRINT_3MF.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable, str(ROOT / "tools" / "export_clover_led_v9_cleaned.py"),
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
            xs = [float(v.get("x")) for v in vertices if float(v.get("z")) > 6.0]
            self.assertTrue(xs)
            self.assertAlmostEqual(min(xs), 34+.8-1.8, delta=.005)
            self.assertAlmostEqual(max(xs), 34+.8+1.8, delta=.005)
        self.assertEqual(before, hashlib.sha256(exp.PRINT_3MF.read_bytes()).hexdigest())

    def test_report_is_bound_to_current_print_meshes(self):
        report = json.loads((ROOT / "docs" / "clover_v9_cleaned_diagnostics.json").read_text(encoding="utf-8"))
        self.assertEqual(report["source_v8_sha256"], maker.SOURCE_SHA256)
        self.assertEqual(report["assembly_sha256"], hashlib.sha256(maker.ASSEMBLY.read_bytes()).hexdigest())
        for _scene, path, _names, _title in exp.LAYOUTS:
            self.assertEqual(report["plates_sha256"][path.name], hashlib.sha256(path.read_bytes()).hexdigest())
        for label in LABELS:
            scene, name = exp.PROBE_OBJECTS[label]
            obj = self.scenes[scene].scene.objects[name]
            self.assertEqual(oriented_facet_sha256(export_stl([obj])), report["probes"][label]["oriented_facet_sha256"])
        for label in ("body", "holder_body"):
            for window in report["probes"][label]["regions"]:
                start, end = window["layers"]
                self.assertEqual(len(window["model_segments_by_layer"]), end-start+1)
                self.assertFalse(window["support_segments_by_layer"])
        windows = {r["name"]: r for r in report["probes"]["spring_v8"]["regions"]}
        for name in ("rail_1", "rail_2"):
            self.assertEqual(len(windows[name]["model_segments_by_layer"]), 4)
        self.assertFalse(windows["slot"]["model_segments_by_layer"])
        # A line merely intersecting a window is not evidence of strength.


if __name__ == "__main__":
    unittest.main()
