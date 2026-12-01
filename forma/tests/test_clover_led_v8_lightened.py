"""Geometric regression checks for experimental clover V8.

V8 is based on the saved V7 slotted *reconstruction*, not the lost original.
Sampled poses and prescribed clip warps are not elasticity, fatigue, printing,
component-fit, electronics or safety tests. Physical coupons remain essential.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import json
import struct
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
from forma.run import build  # noqa: E402
from forma.geometry import export_stl  # noqa: E402
from export_clover_led_threaded_prototype import CORE  # noqa: E402
from make_clover_led_hidden_clicker_prototype import ellipse_profile  # noqa: E402
import make_clover_led_open_chamber_v7_restored as v7  # noqa: E402
import make_clover_led_v8_lightened as maker  # noqa: E402
import export_clover_led_v8_lightened as exp  # noqa: E402


def built(text: str, **overrides):
    result = build(text, overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def overlap(a, b):
    return abs((a ^ b).volume())


def difference(a, b):
    return abs((a-b).volume()) + abs((b-a).volume())


def oriented_facet_sha256(stl: bytes) -> str:
    """Hash float32 triangle vertices, preserving winding but not facet order.

    Binary STL serialization can reorder facets between builds of the exact
    same solid. Rotate each triangle cyclically to its least vertex, then sort
    all triangles lexicographically. Normals are derived and are not hashed.
    """
    if len(stl) < 84:
        raise ValueError("short binary STL")
    count = struct.unpack_from("<I", stl, 80)[0]
    if len(stl) != 84 + 50 * count:
        raise ValueError("binary STL has an invalid triangle count")
    records = np.frombuffer(stl, offset=84,
                            dtype=[("normal", "<f4", (3,)), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")])
    vertices = records["vertices"].copy()
    if not np.isfinite(vertices).all():
        raise ValueError("binary STL has non-finite coordinates")
    vertices[vertices == 0] = 0  # unify positive and negative IEEE zero
    first = np.lexsort((vertices[:, :, 2], vertices[:, :, 1], vertices[:, :, 0]), axis=1)[:, 0]
    cyclic = (first[:, None] + np.array([0, 1, 2])) % 3
    oriented = np.take_along_axis(vertices, cyclic[:, :, None], axis=1).reshape(-1, 9)
    order = np.lexsort(tuple(oriented[:, i] for i in range(8, -1, -1)))
    canonical = np.ascontiguousarray(oriented[order], dtype="<f4")
    return hashlib.sha256(canonical.tobytes()).hexdigest()


def bend_holder(clip, sign, amount):
    """A prescribed visual warp, NOT an elastic solution."""
    def warp(points):
        p = points.copy()
        t = np.clip((-5.4-p[:, 2])/4.8, 0, 1)
        p[:, 0] += sign*amount*t*t*(3-2*t)
        return p
    return clip.refine(3).warp_batch(warp)


def bend_slider(clip, sign, amount):
    """A prescribed visual warp, NOT an elastic solution."""
    def warp(points):
        p = points.copy()
        t = np.clip((p[:, 2]+13.6)/2.5, 0, 1)
        p[:, 1] += sign*amount*t*t*(3-t)/2
        return p
    return clip.refine(2).warp_batch(warp)


class LightenedV8Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = maker.ASSEMBLY.read_text(encoding="utf-8")
        cls.assembly = built(cls.text)
        cls.old = built(v7.ASSEMBLY_SLOTTED.read_text(encoding="utf-8"))
        cls.scenes = {path: built(path.read_text(encoding="utf-8")) for path, *_ in exp.LAYOUTS}

    def obj(self, name):
        return self.assembly.scene.objects[name].manifold

    def oldobj(self, name):
        return self.old.scene.objects[name].manifold

    def test_pinned_slotted_source_and_generated_scenes(self):
        self.assertEqual(hashlib.sha256(maker.SOURCE.read_bytes()).hexdigest(), maker.SOURCE_SHA256)
        self.assertEqual(maker.SOURCE, v7.ASSEMBLY_SLOTTED)
        for path, text in maker.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), text, path.name)
        self.assertIn("V7 RESTORED SLOTTED", self.text)
        self.assertIn("НЕ ПЕЧАТАТЬ целиком", self.text)
        self.assertIn("не стандартный M3", self.text)

    def test_scenes_contain_separate_connected_solids_on_the_bed(self):
        expected = {maker.PLATE: 13, maker.BUTTON_TEST: 4, maker.SLIDER_TEST: 2,
                    maker.LED_TEST: 2, maker.HOLDER_TEST: 2, maker.THREAD_TEST: 6}
        self.assertEqual(len(self.assembly.visible_solids()), 23)
        for part in self.assembly.visible_solids():
            self.assertEqual(part.manifold.status(), mf.Error.NoError, part.name)
            self.assertEqual(len(part.manifold.decompose()), 1, part.name)
        for path, count in expected.items():
            parts = self.scenes[path].visible_solids()
            self.assertEqual(len(parts), count, path.name)
            for part in parts:
                with self.subTest(scene=path.name, part=part.name):
                    m = part.manifold
                    self.assertEqual(m.status(), mf.Error.NoError)
                    self.assertEqual(len(m.decompose()), 1)
                    self.assertGreater(m.volume(), 0)
                    self.assertAlmostEqual(m.bounding_box()[2], 0, delta=1e-5)
            for a, b in combinations(parts, 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (path.name, a.name, b.name))

    def test_end_bar_removed_and_lug_is_unchanged(self):
        tool = self.obj("перемычка_удалить")
        self.assertGreater(overlap(tool, self.oldobj("корпус_клевера")), 160)
        self.assertLess(overlap(tool, self.obj("корпус_клевера")), 1e-6)
        self.assertLess(overlap(tool, self.obj("ушко")), 1e-6)
        self.assertLess(difference(self.obj("ушко"), self.oldobj("ушко")), 1e-6)
        self.assertLess(overlap(tool, self.obj("рез_кнопка_верх")), 1e-6)
        self.assertLess(self.obj("корпус_клевера").volume(), self.oldobj("корпус_клевера").volume())

    def test_perimeter_pocket_masks_preserve_geometric_guards(self):
        patch = self.obj("карманы_облегчения").slice(-10)
        oldbody = self.oldobj("корпус_клевера")
        self.assertGreater(overlap(self.obj("карманы_облегчения"), oldbody), 100)
        self.assertLess(overlap(self.obj("карманы_облегчения"), self.obj("корпус_клевера")), 1e-6)
        j = mf.JoinType.Round
        # Allow small errors from profile simplification and 6-decimal output.
        outside = self.oldobj("заготовка_корпуса").slice(-11).offset(-2.48, j, 2, 64)
        self.assertLess(abs((patch-outside).area()), .03)
        seat = self.oldobj("D_вырез").slice(-10).offset(1.23, j, 2, 64)
        self.assertLess(abs((patch ^ seat).area()), .03)
        previous = mf.CrossSection()
        for name in ("вес_верх", "вес_право", "вес_низ", "вес_лево"):
            previous += self.oldobj(name).slice(-10)
        self.assertLess(abs((patch ^ previous.offset(1.23, j, 2, 32)).area()), .03)
        for x in (-15.6, 15.6):
            screw = mf.CrossSection.circle(3.88, 64).translate([x, 0])
            self.assertLess(abs((patch ^ screw).area()), .03)
        for x in (-12.3, 12.3):
            guard = mf.CrossSection.square([4.58, 7.78], True).translate([x, 9.625])
            self.assertLess(abs((patch ^ guard).area()), .03)
        self.assertAlmostEqual(self.obj("карманы_облегчения").bounding_box()[5], -9.79, delta=1e-5)
        # Protection of footprints is not a proof that every wall is strong.

    def test_holder_roots_are_simpler_and_clip_beams_unchanged(self):
        root = self.obj("корпус_пазы")
        for suffix, y in (("", 8.15), ("2", 11.1)):
            beam = self.obj("балка_отсека_п"+suffix)
            self.assertLess(difference(beam, self.oldobj("балка_отсека_п"+suffix)), 1e-6)
            b = beam.bounding_box()
            np.testing.assert_allclose([b[3]-b[0], b[4]-b[1], b[5]-b[2]], [.8, 2, 6.3], atol=1e-6)
            self.assertAlmostEqual((b[1]+b[4])/2, y, delta=1e-6)
            rib = self.obj("ребро_отсека_п"+suffix).bounding_box()
            self.assertAlmostEqual(rib[4]-rib[1], 2, delta=1e-6)
            for side in ("л", "п"):
                clip = self.obj("лапка_отсека_"+side+suffix)
                self.assertGreater(overlap(clip, root), 1.5)
                for target in ("макет_отсека", "макет_крышечки"):
                    self.assertLess(overlap(clip, self.obj(target)), 1e-6)

    def test_led_walls_reinforced_without_filling_slots_or_mock_components(self):
        self.assertLess(difference(self.obj("пазы_LED"), self.oldobj("пазы_LED")), 1e-6)
        for side in ("л", "п"):
            self.assertLess(difference(self.obj("лапка_LED_"+side), self.oldobj("лапка_LED_"+side)), 1e-6)
        for sign in (-1, 1):
            x = 5.15 if sign == 1 else -6.05
            window = mf.Manifold.cube([.9, .8, 1.4]).translate([x, -.4, -2.5])
            self.assertGreater(overlap(self.obj("корпус_клевера"), window),
                               overlap(self.oldobj("корпус_клевера"), window) + .5)
        for name in ("макет_LED", "макет_отсека", "макет_крышечки", "плюс_отсека", "минус_отсека",
                     "анод_LED", "катод_LED", "макет_резистора", "крышка_клевера", "ползунок"):
            self.assertLess(overlap(self.obj("корпус_клевера"), self.obj(name)), 1e-6, name)
        self.assertGreater(self.obj("плюс_отсека").min_gap(self.obj("минус_отсека"), 1), .3)

    def test_heart_seat_mouth_and_internal_cap_transitions(self):
        self.assertGreater(self.obj("вход_сердца_мест").volume(), 50)
        self.assertGreater(self.obj("вход_ножки_л").volume(), 1)
        old, new = self.oldobj("сердце_мест"), self.obj("сердце_мест")
        self.assertGreater((old-new).volume(), .35)  # flared spring-root recess
        self.assertGreater((new-old).volume(), .04)  # small guide-root transitions
        for name in ("ножка_л", "ножка_п", "ножка_щелчка"):
            self.assertLess(difference(self.obj(name), self.oldobj(name)), 1e-6, name)
        for d in ("верх", "право", "низ", "лево"):
            leaf, ridge, body = self.obj("лист_"+d), self.obj("гребень_"+d), self.obj("корпус_клевера")
            for press in np.linspace(0, 1, 11):
                collision = leaf.translate([0, 0, -float(press)]) ^ body
                self.assertLess(abs((collision-ridge).volume()), 1e-6, (d, press))
        # The little tooth/ridge interference remains intentional and untested.

    def test_slider_is_a_recessed_oval_with_supported_roots(self):
        old, new = self.oldobj("ползунок"), self.obj("ползунок")
        self.assertLess((new-old).volume(), 1e-6)  # no change outside old oval/parts
        self.assertGreater((old-new).volume(), 9)
        np.testing.assert_allclose(old.bounding_box(), new.bounding_box(), atol=1e-6)
        removed = old-new
        self.assertLess(abs((removed-self.obj("корыто_сырец")).volume()), 1e-6)
        inner = mf.CrossSection([ellipse_profile(5.4, 2.6)]).offset(-.84, mf.JoinType.Round, 2, 48)
        outside = removed.slice(-13.0).translate([0, -15.4])-inner
        self.assertLess(abs(outside.area()), .02)
        self.assertAlmostEqual(self.obj("корыто_сырец").bounding_box()[2], -13.25, delta=1e-6)
        for name in ("вилка", "косынка_л", "косынка_п", "лапка_л", "лапка_п"):
            self.assertGreater(overlap(self.obj("ручка_очищ"), self.obj(name)), .04, name)
        # Floor is about .85 mm before existing outside grip notches.

    def test_spring_is_hollow_rounded_and_control_is_exact_v7(self):
        old, spring = self.oldobj("пружина_верх_мест"), self.obj("пружина_верх_мест")
        control = self.scenes[maker.BUTTON_TEST].scene.objects["контроль_V7_прорезной"].manifold
        self.assertLess(difference(old, control), 1e-7)
        self.assertLess(spring.volume(), old.volume()-3.5)
        self.assertEqual(len(spring.decompose()), 1)
        cross = spring ^ mf.Manifold.cube([.1, 4, 2]).translate([-.05, 13.8, 1.5])
        rails = sorted(cross.decompose(), key=lambda x: x.bounding_box()[1])
        self.assertEqual(len(rails), 2)
        for rail in rails:
            b = rail.bounding_box()
            self.assertAlmostEqual(b[4]-b[1], .8, delta=1e-5)
            self.assertAlmostEqual(b[5]-b[2], .8, delta=1e-5)
        slot = self.obj("прорезь_верх").bounding_box()
        self.assertAlmostEqual(slot[3]-slot[0], 9, delta=1e-5)
        self.assertAlmostEqual(slot[4]-slot[1], .6, delta=1e-5)
        for d in ("верх", "право", "низ", "лево"):
            self.assertEqual(len(self.obj("пружина_"+d).decompose()), 1)
            self.assertLess(overlap(self.obj("пружина_"+d), self.obj("корпус_клевера")), 1e-6)
        for press in (0, .25, .5, .75, 1):
            r = built(self.text, press_top=press)
            flex = r.scene.objects["пружина_верх"].manifold
            self.assertEqual(len(flex.decompose()), 1)
            self.assertLess(overlap(flex, r.scene.objects["корпус_клевера"].manifold), 1e-6)
        # Connected CAD geometry does not prove spring return or fatigue life.

    def test_slider_sampled_positions_and_prescribed_insertion(self):
        for switch in (-2, -1.5, 0, 1.5, 2):
            for position in (-.6, 0, .6):
                r = built(self.text, switch_x=switch, slider_pos=position)
                obj = lambda n: r.scene.objects[n].manifold
                slider = obj("ползунок")
                self.assertEqual(len(slider.decompose()), 1)
                for obstacle in ("корпус_клевера", "крышка_клевера", "макет_отсека", "макет_штатного_рычага"):
                    self.assertLess(overlap(slider, obj(obstacle)), 1e-6, (switch, position, obstacle))
                self.assertGreater(slider.min_gap(obj("макет_штатного_рычага"), 2), .3)
            r = built(self.text, switch_x=switch)
            obj = lambda n: r.scene.objects[n].manifold
            base = obj("ручка_очищ") + obj("вилка") + obj("косынка_л") + obj("косынка_п")
            bent = base + bend_slider(obj("лапка_л"), 1, .30) + bend_slider(obj("лапка_п"), -1, .30)
            self.assertEqual(len(bent.decompose()), 1)
            for x in (-.6, 0, .6):
                for z in np.linspace(-5, 0, 51):
                    self.assertLess(overlap(bent.translate([x, 0, float(z)]), obj("крышка_клевера")), 1e-6,
                                    (switch, x, z))
        # Prescribing .30 mm deflection does not prove an actual installation.

    def test_holder_sampled_insertion_with_prescribed_clip_warp(self):
        fixed_names = ["корпус_пазы", "ушко", "гребень_верх", "гребень_право", "гребень_низ", "гребень_лево",
                       "полки_верх", "полки_право", "полки_низ", "полки_лево", "лапка_LED_п", "лапка_LED_л"]
        fixed = mf.Manifold()
        for name in fixed_names:
            fixed += self.obj(name)
        clips = [self.obj("лапка_отсека_"+side+suffix) for suffix in ("", "2") for side in ("л", "п")]
        original = fixed
        for clip in clips:
            original += clip
        self.assertLess(difference(original, self.obj("корпус_клевера")), 1e-6)
        target = self.obj("макет_отсека") + self.obj("макет_крышечки")
        for amount in (.25, .4):
            flex = fixed
            for clip, side in zip(clips, (-1, 1, -1, 1)):
                deformed = bend_holder(clip, side, amount)
                self.assertGreater(overlap(deformed, fixed), 1.5)
                flex += deformed
            self.assertEqual(len(flex.decompose()), 1)
            for z in np.linspace(-15, 0, 61):
                self.assertLess(overlap(target.translate([0, 0, float(z)]), flex), 1e-6, (amount, z))

    def test_nonstandard_thread_profile_and_sampled_mating(self):
        for name in ("резьба_внутр_гребень", "резьба_наруж_гребень"):
            self.assertLess(difference(self.obj(name), self.oldobj(name)), 1e-6)
        for gap in (.15, .20, .25):
            r = built(self.text, thread_gap=gap)
            obj = lambda n: r.scene.objects[n].manifold
            for side, x in (("левый", -15.6), ("правый", 15.6)):
                screw = obj("винт_"+side)
                for dz in np.linspace(-3.2, 0, 9):
                    moved = screw.translate([-x, 0, 0]).rotate([0, 0, 450*float(dz)]).translate([x, 0, float(dz)])
                    self.assertLess(overlap(moved, obj("корпус_клевера")), 1e-6, (gap, side, dz))
                    self.assertLess(overlap(moved, obj("крышка_клевера")), 1e-6, (gap, side, dz))

    def test_oriented_facet_hash_ignores_order_but_not_winding(self):
        dtype = [("normal", "<f4", (3,)), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")]
        records = np.zeros(2, dtype=dtype)
        records["vertices"] = [[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
                               [[0, 0, 0], [0, 1, 0], [0, 0, 1]]]
        def stl(rec):
            return b" " * 80 + struct.pack("<I", len(rec)) + rec.tobytes()
        original = oriented_facet_sha256(stl(records))
        reordered = records[::-1].copy()
        reordered["vertices"] = np.roll(reordered["vertices"], 1, axis=1)
        self.assertEqual(original, oriented_facet_sha256(stl(reordered)))
        reordered["vertices"][0] = reordered["vertices"][0][::-1]
        self.assertNotEqual(original, oriented_facet_sha256(stl(reordered)))

    def test_published_cura_diagnostics_match_final_meshes(self):
        report = json.loads((ROOT / "docs" / "clover_v8_lightened_diagnostics.json").read_text(encoding="utf-8"))
        self.assertEqual(report["source_v7_slotted_sha256"], maker.SOURCE_SHA256)
        for label, key in (("body", "v8_body"), ("slider", "v8_slider"), ("spring_v8", "v8_slotted_spring"),
                           ("spring_v7_control", "v7_control_in_v8_coupon"), ("holder_body", "v8_four_clip_coupon_body"),
                           ("led_body", "v8_led_coupon_body"), ("heart", "v8_heart"),
                           ("button_body", "v8_button_coupon_body")):
            scene, name = exp.PROBE_OBJECTS[label]
            obj = self.scenes[scene].scene.objects[name]
            actual = oriented_facet_sha256(export_stl([obj]))
            self.assertEqual(actual, report["probes"][key]["oriented_facet_sha256"], label)
        p = report["probes"]
        self.assertGreater(p["v8_body"]["material_estimate_mm3"], p["v7_body"]["material_estimate_mm3"])
        self.assertGreater(p["v8_body"]["print_time_from_engine_log_seconds"], p["v7_body"]["print_time_from_engine_log_seconds"])
        self.assertEqual(p["v7_control_in_v8_coupon"]["source_mesh_sha256"], p["v7_slotted_spring"]["source_mesh_sha256"])
        for window in p["v8_body"]["regions"]:
            start, end = window["layers"]
            self.assertEqual(len(window["model_segments_by_layer"]), end-start+1)
            self.assertFalse(window["support_segments_by_layer"])
        windows = {r["name"]: r for r in p["v8_slotted_spring"]["regions"]}
        for name in ("rail_1", "rail_2"):
            self.assertEqual(len(windows[name]["model_segments_by_layer"]), 4)
        self.assertFalse(windows["slot"]["model_segments_by_layer"])

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF validation")
    def test_3mf_independent_readback(self):
        for _scene, path, names, _title in exp.LAYOUTS:
            with self.subTest(path=path.name):
                with zipfile.ZipFile(path) as zf:
                    self.assertIsNone(zf.testzip())
                model = lib3mf.get_wrapper().CreateModel()
                reader = model.QueryReader("3mf")
                reader.ReadFromFile(str(path))
                self.assertEqual(reader.GetWarningCount(), 0)
                meshes = model.GetMeshObjects()
                n = 0
                while meshes.MoveNext():
                    mesh = meshes.GetCurrentMeshObject()
                    self.assertTrue(mesh.IsManifoldAndOriented(), mesh.GetName())
                    n += 1
                self.assertEqual(n, len(names))
                items, n = model.GetBuildItems(), 0
                while items.MoveNext():
                    n += 1
                self.assertEqual(n, len(names))

    def test_configured_export_is_separate_and_moves_fork(self):
        before = hashlib.sha256(exp.PRINT_3MF.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable, str(ROOT / "tools" / "export_clover_led_v8_lightened.py"),
                            "--variant-dir", temp, "--switch-x", "0.8", "--thread-gap", "0.15"],
                           cwd=ROOT.parent, check=True, capture_output=True, text=True)
            paths = list(Path(temp).glob("*.3mf"))
            self.assertEqual(len(paths), 2)
            slider = next(p for p in paths if "SLIDER" in p.name)
            with zipfile.ZipFile(slider) as zf:
                model = ET.fromstring(zf.read("3D/3dmodel.model"))
            resources = model.find(f"{{{CORE}}}resources")
            meshes = {n.get("name"): n for n in resources.findall(f"{{{CORE}}}object")}
            node = meshes[exp.SLIDER_NAMES["на_столе_пробный_ползунок"]]
            verts = node.find(f"{{{CORE}}}mesh/{{{CORE}}}vertices")
            xs = [float(v.get("x")) for v in verts if float(v.get("z")) > 6.0]
            self.assertTrue(xs)
            self.assertAlmostEqual(min(xs), 34+.8-1.8, delta=.005)
            self.assertAlmostEqual(max(xs), 34+.8+1.8, delta=.005)
        self.assertEqual(before, hashlib.sha256(exp.PRINT_3MF.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
