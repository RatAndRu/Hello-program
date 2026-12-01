"""Virtual checks for the unprinted V2 clover and its one-button coupon.

These tests sample ideal CAD geometry. They do not establish printability,
strength, spring forces, snap/return, electrical fit, fatigue or battery safety.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import json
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.geometry import export_stl  # noqa: E402
from forma.run import build  # noqa: E402
from make_clover_led_inset_clicker_prototype import (  # noqa: E402
    ASSEMBLY, PLATE, COUPON, V1, KEYS, assembly_content, plate_content, coupon_content,
)
from export_clover_led_inset_clicker_prototype import (  # noqa: E402
    ALL, RECOMMENDED, PREVIEW, ONE_BUTTON, PRINT_NAMES, COUPON_NAMES, CORE,
)
from collect_clover_led_threaded_diagnostics import canonical_stl_sha  # noqa: E402
from collect_clover_led_inset_clicker_diagnostics import log_issues, check_log_input  # noqa: E402

REPORT = ROOT / "docs" / "clover_45_v2_cura_diagnostics.json"
DIRECTIONS = {d: (p, angle) for d, p, angle, _color in KEYS}
CAPS = {f"лист_{d}" for d in DIRECTIONS}
SPRINGS = {f"пружина_{d}" for d in DIRECTIONS}
MOCK = {"макет_LED", "макет_отсека", "макет_батареи", "макет_крышечки",
        "макет_штатного_рычага", "плюс_отсека", "минус_отсека", "анод_LED",
        "катод_LED", "макет_резистора"}
VISIBLE = CAPS | SPRINGS | MOCK | {"корпус_клевера", "крышка_клевера", "ползунок",
                                   "винт_левый", "винт_правый"}


def built(script: str, **overrides):
    result = build(script, overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def solids(result):
    return {o.name: o.manifold for o in result.visible_solids()}


def overlap(a, b):
    return abs((a ^ b).volume())


def difference(a, b):
    return abs((a - b).volume()) + abs((b - a).volume())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def overall_size(parts, names):
    boxes = [parts[name].bounding_box() for name in names]
    return [max(b[i+3] for b in boxes) - min(b[i] for b in boxes) for i in range(3)]


def turn_slider(slider, angle):
    return slider.translate([0, -13.8, 0]).rotate([0, 0, angle]).translate([0, 13.8, 0])


class InsetClickerPrototypeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = ASSEMBLY.read_text(encoding="utf-8")
        cls.plate_text = PLATE.read_text(encoding="utf-8")
        cls.coupon_text = COUPON.read_text(encoding="utf-8")
        cls.assembly = built(cls.script)
        cls.scene = cls.assembly.scene
        cls.s = solids(cls.assembly)
        cls.layout_result = built(cls.plate_text)
        cls.layout_objects = cls.layout_result.visible_solids()
        cls.layout = solids(cls.layout_result)
        cls.coupon_result = built(cls.coupon_text)
        cls.coupon_objects = cls.coupon_result.visible_solids()
        cls.coupon = solids(cls.coupon_result)

    def test_sources_and_visible_components(self):
        self.assertEqual(self.script, assembly_content(V1.read_text(encoding="utf-8")))
        self.assertEqual(self.plate_text, plate_content(self.script))
        self.assertEqual(self.coupon_text, coupon_content(self.script))
        self.assertEqual(set(self.s), VISIBLE)
        self.assertEqual(len(self.s), 23)
        for name, part in self.s.items():
            with self.subTest(name=name):
                self.assertEqual(part.status(), mf.Error.NoError)
                self.assertEqual(len(part.decompose()), 1)
                self.assertGreater(part.volume(), 0)
        for old_feature in ("упор_л1", "упор_л2", "упор_п1", "упор_п2", "рельс_лев", "рельс_прав"):
            self.assertNotIn(old_feature, self.scene.objects)

    def test_nominal_outline_lug_inset_and_mock_holder_clearance(self):
        body, lid = self.s["корпус_клевера"], self.s["крышка_клевера"]
        b = body.bounding_box()
        np.testing.assert_allclose(b, [-22.5, -22.5, -12.9, 22.5, 30, 3.4], atol=1e-5)
        lug = self.scene.objects["ушко"].manifold.bounding_box()
        self.assertAlmostEqual((lug[2] + lug[5]) / 2, (b[2] + b[5]) / 2, delta=1e-6)
        self.assertAlmostEqual(lug[5] - lug[2], 3.2, delta=1e-6)
        hole = self.scene.objects["отверстие_ушка"].manifold.bounding_box()
        np.testing.assert_allclose([hole[3] - hole[0], hole[4] - hole[1]], [5, 5], atol=1e-6)
        self.assertAlmostEqual(lid.bounding_box()[2] - b[2], 0.1, delta=1e-6)
        self.assertAlmostEqual(lid.bounding_box()[5] - lid.bounding_box()[2], 1.5, delta=1e-6)
        seat = self.scene.objects["гнездо_крышки"].manifold.slice(-12)
        blank = self.scene.objects["крышка_верх"].manifold.slice(-12)
        for gap, expected in ((0.295, True), (0.305, False)):
            expanded = blank.offset(gap, mf.JoinType.Round, 2, 64)
            with self.subTest(lid_gap=gap):
                self.assertEqual(abs((expanded - seat).area()) < 1e-5, expected)
        self.assertAlmostEqual(lid.min_gap(self.s["макет_крышечки"], 1), 0.1, delta=1e-6)
        self.assertAlmostEqual(lid.min_gap(self.s["макет_отсека"], 1), 0.25, delta=1e-6)
        self.assertGreater(overlap(lid.translate([0, 0, 0.02]), body), 0.1)
        self.assertLess(overlap(lid, body), 1e-6)
        np.testing.assert_allclose(overall_size(self.s, ["корпус_клевера", "крышка_клевера"]),
                                   [45, 52.5, 16.3], atol=1e-5)
        np.testing.assert_allclose(overall_size(self.s, ["корпус_клевера", "крышка_клевера", "ползунок"]),
                                   [45, 52.5, 17.8], atol=1e-5)
        # A 0.1 mm CAD gap is not clamping or an actual battery-holder fit.

    def test_four_separate_caps_springs_and_heart_cut_clearance(self):
        cap = self.s["лист_верх"]
        spring = self.s["пружина_верх"]
        self.assertAlmostEqual(cap.bounding_box()[5] - self.s["корпус_клевера"].bounding_box()[5], 1.15)
        for d, (_param, angle) in DIRECTIONS.items():
            with self.subTest(button=d):
                self.assertLess(difference(self.s[f"лист_{d}"], cap.rotate([0, 0, angle])), 1e-6)
                self.assertLess(difference(self.s[f"пружина_{d}"], spring.rotate([0, 0, angle])), 1e-6)
                self.assertLess(overlap(self.s[f"лист_{d}"], self.s[f"пружина_{d}"]), 1e-6)
        pocket = self.scene.objects["карман_сердца_мест"].manifold.slice(4.15)
        heart = self.scene.objects["сердце_оболочка"].manifold.slice(4.15)
        self.assertLess(abs((heart.offset(0.295, mf.JoinType.Round, 2, 64) - pocket).area()), 1e-5)
        self.assertGreater(abs((heart.offset(0.305, mf.JoinType.Round, 2, 64) - pocket).area()), 0.01)
        self.assertAlmostEqual(spring.bounding_box()[5] - spring.bounding_box()[2], 1.4, delta=1e-5)
        # Check separation from selected other cavities; these are not global wall minima.
        for d in DIRECTIONS:
            cut = self.scene.objects[f"рез_кнопка_{d}"].manifold
            for name in ("лицевой_канал", "камера", "D_вырез", "LED_сквозное",
                         "резьба_корпус_лев", "резьба_корпус_прав"):
                with self.subTest(button=d, cavity=name):
                    other = self.scene.objects[name].manifold
                    self.assertLess(overlap(cut, other), 1e-6)
                    self.assertGreater(cut.min_gap(other, 3), 0.89)

    def test_rest_has_only_tiny_intended_mock_electrical_contacts(self):
        known_contacts = {
            frozenset(("макет_LED", "катод_LED")),
            frozenset(("плюс_отсека", "макет_резистора")),
            frozenset(("минус_отсека", "катод_LED")),
        }
        for (na, a), (nb, b) in combinations(self.s.items(), 2):
            with self.subTest(a=na, b=nb):
                limit = 0.001 if frozenset((na, nb)) in known_contacts else 1e-6
                self.assertLess(overlap(a, b), limit)

    def test_illustrative_press_parameters_move_only_their_own_caps(self):
        all_pressed = solids(built(self.script, **{f"press_{p}": 1 for _, p, _, _ in KEYS}))
        top_pressed = solids(built(self.script, press_top=1))
        for d, (_param, _angle) in DIRECTIONS.items():
            with self.subTest(button=d):
                self.assertLess(difference(all_pressed[f"лист_{d}"],
                                           self.s[f"лист_{d}"].translate([0, 0, -1])), 1e-6)
                self.assertEqual(len(all_pressed[f"пружина_{d}"].decompose()), 1)
                self.assertLess(overlap(all_pressed[f"пружина_{d}"], self.s["корпус_клевера"]), 1e-6)
                self.assertLess(overlap(all_pressed[f"пружина_{d}"], all_pressed[f"лист_{d}"]), 1e-6)
                if d != "верх":
                    self.assertLess(difference(top_pressed[f"лист_{d}"], self.s[f"лист_{d}"]), 1e-6)
                    self.assertLess(difference(top_pressed[f"пружина_{d}"], self.s[f"пружина_{d}"]), 1e-6)
        for name in CAPS | SPRINGS:
            for other in VISIBLE - {name}:
                with self.subTest(all_pressed=name, obstacle=other):
                    self.assertLess(overlap(all_pressed[name], all_pressed[other]), 1e-6)
        # The illustrated spring curve is not an elastic simulation.

    def test_discrete_button_travel_has_only_intended_detent_interference(self):
        body = self.s["корпус_клевера"]
        for d in DIRECTIONS:
            cap = self.s[f"лист_{d}"]
            ridge = self.scene.objects[f"гребень_{d}"].manifold
            peak = 0
            for press in np.linspace(0, 1, 21):
                collision = cap.translate([0, 0, -float(press)]) ^ body
                peak = max(peak, abs(collision.volume()))
                with self.subTest(button=d, press=press):
                    self.assertLess(abs((collision - ridge).volume()), 1e-6)
            self.assertGreater(peak, 0.001)  # Intentional rigid contact: it must flex.
            self.assertLess(peak, 0.02)
            self.assertGreater(overlap(cap.translate([0, 0, -1.01]), body), 0.002)
            self.assertGreater(overlap(cap.translate([0, 0, 0.3]), body), 0.04)
        # Discrete contact volumes do not determine force, click or return.

    def test_selected_illustrative_clip_deformations(self):
        body, cap, spring = self.s["корпус_клевера"], self.s["лист_верх"], self.s["пружина_верх"]
        def bent_barbs(points):
            p = points.copy()
            x, y, z = p[:, 0], p[:, 1], p[:, 2]
            mask = (np.abs(x) > 6.0) & (y > 16.79) & (y < 17.81) & (z < 3.25)
            t = np.clip((3.25-z)/4.81, 0, 1)
            delta = 0.31*t*t*(3-t)/2
            p[mask, 0] -= np.sign(x[mask])*delta[mask]
            return p

        flex = cap.refine(3).warp_batch(bent_barbs)
        self.assertEqual(flex.status(), mf.Error.NoError)
        self.assertEqual(len(flex.decompose()), 1)
        for z in np.linspace(0, 6, 25):
            with self.subTest(stage="barbs", z=z):
                q = flex.translate([0, 0, float(z)])
                self.assertLess(overlap(q, body), 1e-6)
                self.assertLess(overlap(q, spring), 1e-6)

        def bent_detent(points):
            p = points.copy()
            x, y, z = p[:, 0], p[:, 1], p[:, 2]
            mask = (x > 3.6) & (x < 4.8) & (y > 17.94) & (y < 18.96) & (z < 3.25)
            t = np.clip((3.25-z)/4.81, 0, 1)
            delta = 0.25*t*t*(3-t)/2
            p[mask, 0] += delta[mask]
            return p

        flex = cap.refine(3).warp_batch(bent_detent)
        self.assertEqual(flex.status(), mf.Error.NoError)
        self.assertEqual(len(flex.decompose()), 1)
        for press in np.linspace(0, 1, 21):
            with self.subTest(stage="detent", press=press):
                self.assertLess(overlap(flex.translate([0, 0, -float(press)]), body), 1e-6)
        # Artificial constant deformations only: no material behaviour or assembly force model.

    def test_spring_insertion_and_restraints_in_nominal_cad(self):
        spring, cap, body = self.s["пружина_верх"], self.s["лист_верх"], self.s["корпус_клевера"]
        # Before installing the cap, lower the root 2.3 mm to the right,
        # then slide it into its T-slot. Rotate this local path for the others.
        for d, (_param, angle) in DIRECTIONS.items():
            for z in np.linspace(0, 5, 11):
                q = spring.translate([2.3, 0, float(z)]).rotate([0, 0, angle])
                with self.subTest(button=d, stage="lower", z=z):
                    self.assertLess(overlap(q, body), 1e-6)
            for x in np.linspace(0, 2.3, 24):
                q = spring.translate([float(x), 0, 0]).rotate([0, 0, angle])
                with self.subTest(button=d, stage="slide", x=x):
                    self.assertLess(overlap(q, body), 1e-6)
        self.assertLess(overlap(spring.translate([0, 0, 0.1]), body), 1e-6)
        self.assertGreater(overlap(spring.translate([0, 0, 0.14]), body), 0.1)
        self.assertGreater(overlap(spring.translate([0.2, 0, 0]), cap), 0.03)

    def test_lid_removal_screws_and_slider_motion(self):
        body, lid, slider = self.s["корпус_клевера"], self.s["крышка_клевера"], self.s["ползунок"]
        tab = self.s["макет_штатного_рычага"]
        for dz in np.linspace(0, -10, 21):
            for part in (lid, slider):
                for obstacle in (body, self.s["макет_отсека"]):
                    self.assertLess(overlap(part.translate([0, 0, float(dz)]), obstacle), 1e-6)
        for side, x in (("левый", -16), ("правый", 16)):
            screw = self.s[f"винт_{side}"]
            self.assertAlmostEqual(screw.bounding_box()[5] - screw.bounding_box()[2], 6)
            for dz in np.linspace(-2, 0, 21):
                turned = screw.translate([-x, 0, 0]).rotate([0, 0, 900*float(dz)]).translate([x, 0, float(dz)])
                with self.subTest(screw=side, dz=dz):
                    self.assertLess(overlap(turned, body), 1e-6)
                    self.assertLess(overlap(turned, lid), 1e-6)
        for dz in np.linspace(-10, 0, 41):
            self.assertLess(overlap(turn_slider(slider, 90).translate([0, 0, float(dz)]), lid), 1e-6)
        for angle in np.linspace(0, 90, 37):
            self.assertLess(overlap(turn_slider(slider, float(angle)), lid), 1e-6)
        for direction in (-1, 1):
            for x in np.linspace(-0.6, 0.6, 61):
                q = max(-0.5, x-0.1) if direction == 1 else min(0.5, x+0.1)
                moving = slider.translate([float(x), 0, 0])
                with self.subTest(direction=direction, slider=x):
                    self.assertLess(overlap(moving, tab.translate([float(q), 0, 0])), 1e-6)
                    for name in VISIBLE - {"ползунок", "макет_штатного_рычага"}:
                        self.assertLess(overlap(moving, self.s[name]), 1e-6, name)
        self.assertGreater(overlap(slider.translate([0.8, 0, 0]), lid), 0.01)
        self.assertGreater(overlap(slider.translate([-0.8, 0, 0]), lid), 0.01)
        # The real tab geometry, durability and material stiffness are unknown.

    def test_layouts_are_separate_on_bed_and_coupon_matches_orientation(self):
        self.assertEqual(set(self.layout), set(PRINT_NAMES))
        self.assertEqual(set(self.coupon), set(COUPON_NAMES))
        for layout in (self.layout, self.coupon):
            for name, part in layout.items():
                with self.subTest(part=name):
                    self.assertEqual(part.status(), mf.Error.NoError)
                    self.assertEqual(len(part.decompose()), 1)
                    self.assertAlmostEqual(part.bounding_box()[2], 0, delta=1e-6)
            for (na, a), (nb, b) in combinations(layout.items(), 2):
                with self.subTest(part_a=na, part_b=nb):
                    self.assertLess(overlap(a, b), 1e-6)
        body_on_bed = self.s["корпус_клевера"].rotate([180, 0, 0]).translate([27, 33, 3.4])
        self.assertLess(difference(self.layout["на_столе_корпус"], body_on_bed), 1e-6)
        mask = mf.Manifold.cube([23.6, 19.2, 6.7], True).translate([0, 13.5, 0.05])
        crop = (self.s["корпус_клевера"] ^ mask).rotate([180, 0, 0]).translate([14, 27, 3.4])
        self.assertLess(difference(self.coupon["на_столе_фрагмент"], crop), 1e-5)
        # Both body and coupon are face-down: identical layer direction at the snap.

    def test_3mf_items_are_individual_watertight_meshes(self):
        specs = (
            (RECOMMENDED, {name: label for name, label in PRINT_NAMES.items() if "ЭКСПЕРИМЕНТ_винт" not in name}, self.layout),
            (ALL, PRINT_NAMES, self.layout),
            (ONE_BUTTON, COUPON_NAMES, self.coupon),
        )
        for path, names, source in specs:
            with self.subTest(file=path.name):
                with zipfile.ZipFile(path) as archive:
                    self.assertIsNone(archive.testzip())
                    model = ET.fromstring(archive.read("3D/3dmodel.model"))
                self.assertEqual(model.get("unit"), "millimeter")
                resources = model.find(f"{{{CORE}}}resources")
                meshes = {n.get("name"): n for n in resources.findall(f"{{{CORE}}}object")
                          if n.find(f"{{{CORE}}}mesh") is not None}
                self.assertEqual(set(meshes), set(names.values()))
                self.assertEqual(len(model.find(f"{{{CORE}}}build")), len(names))
                self.assertTrue(all(item.get("transform") is None for item in model.find(f"{{{CORE}}}build")))
                for original, label in names.items():
                    mesh = meshes[label].find(f"{{{CORE}}}mesh")
                    vertices = [[float(v.get(c)) for c in "xyz"] for v in mesh.find(f"{{{CORE}}}vertices")]
                    faces = [[int(t.get(f"v{i}")) for i in (1, 2, 3)] for t in mesh.find(f"{{{CORE}}}triangles")]
                    obj = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
                    self.assertTrue(obj.is_watertight, label)
                    self.assertTrue(obj.is_winding_consistent, label)
                    self.assertEqual(len(obj.split()), 1, label)
                    self.assertAlmostEqual(abs(obj.volume), source[original].volume(), delta=0.01)
                    np.testing.assert_allclose(obj.bounds.flatten(), source[original].bounding_box(), atol=1e-5)
        # A closed oriented mesh does not rule out the Cura overlapping-faces warning.

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF readback")
    def test_lib3mf_readback(self):
        for path, mesh_count, build_count in ((RECOMMENDED, 11, 11), (ALL, 13, 13),
                                               (ONE_BUTTON, 3, 3), (PREVIEW, 23, 1)):
            with self.subTest(file=path.name):
                model = lib3mf.get_wrapper().CreateModel()
                reader = model.QueryReader("3mf")
                reader.ReadFromFile(str(path))
                self.assertEqual(reader.GetWarningCount(), 0)
                iterator, count = model.GetMeshObjects(), 0
                while iterator.MoveNext():
                    obj = iterator.GetCurrentMeshObject()
                    self.assertTrue(obj.IsManifoldAndOriented(), obj.GetName())
                    count += 1
                self.assertEqual(count, mesh_count)
                iterator, count = model.GetBuildItems(), 0
                while iterator.MoveNext():
                    count += 1
                self.assertEqual(count, build_count)

    def test_slice_report_has_current_geometry_and_visible_failures(self):
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        for key, path in (("assembly_source_sha256", ASSEMBLY), ("plate_source_sha256", PLATE),
                          ("coupon_source_sha256", COUPON)):
            self.assertEqual(report[key], sha(path.read_bytes()))
        layout = {o.name: o for o in self.layout_objects}
        coupon = {o.name: o for o in self.coupon_objects}
        screw_pair = [o for o in self.layout_objects if "ЭКСПЕРИМЕНТ_винт" in o.name]
        mapping = {
            "body_04": [layout["на_столе_корпус"]], "lid_04": [layout["на_столе_крышка"]],
            "slider_04": [layout["на_столе_ползунок"]], "heart_04": [layout["на_столе_сердце_верх"]],
            "spring_04": [layout["на_столе_пружина_верх"]], "coupon_body_04": [coupon["на_столе_фрагмент"]],
            "heart_02_no_support": [layout["на_столе_сердце_верх"]], "two_screws_02_no_support": screw_pair,
        }
        for name, objects in mapping.items():
            p = report["probes"][name]
            self.assertEqual(p["canonical_geometry_sha256_0_0001mm"], canonical_stl_sha(export_stl(objects)), name)
            self.assertEqual(p["warnings"], [])
            raw = (ROOT / "docs" / "clover_45_v2_cura_logs" / p["raw_log_file"]).read_bytes()
            self.assertEqual(sha(raw), p["raw_log_sha256"])
            text = raw.decode("utf-8")
            check_log_input(text, p["source_mesh_sha256"], p["profile"])
            self.assertEqual(log_issues(text), p["warnings"])
            self.assertGreater(p["print_time_from_engine_log_seconds"], 0)
            self.assertAlmostEqual(p["material_estimate_mm3"], p["xy_extrusion_estimate_mm3"], delta=0.1)
        self.assertTrue(report["probes"]["body_04"]["support_layers"])
        self.assertTrue(report["probes"]["coupon_body_04"]["support_layers"])
        # No warning in this run is not proof of safe topology after a slicer
        # welds close vertices: an independent approximation finds shared edges
        # near the small body threads, but not on this heart's probe mesh.
        for name in ("body_04", "heart_04"):
            weld = report["probes"][name]["approximate_weld_sensitivity"]
            self.assertEqual(weld["source_mesh_sha256"], report["probes"][name]["source_mesh_sha256"])
            self.assertAlmostEqual(weld["weld_distance_mm"], 0.03)
        self.assertGreater(report["probes"]["body_04"]["approximate_weld_sensitivity"]["edges_with_more_than_two_faces"], 0)
        self.assertEqual(report["probes"]["heart_04"]["approximate_weld_sensitivity"]["edges_with_more_than_two_faces"], 0)
        failure = report["failed_probe"]
        self.assertEqual(failure["status"], "aborted")
        self.assertFalse(failure["estimates_available"])
        self.assertIn("RuntimeError: Aborted", failure["failure"])
        self.assertEqual(failure["warnings_before_abort"], [])
        raw = (ROOT / "docs" / "clover_45_v2_cura_logs" / failure["raw_log_file"]).read_bytes()
        self.assertEqual(sha(raw), failure["raw_log_sha256"])
        check_log_input(raw.decode("utf-8"), failure["source_mesh_sha256"], "fine")
        self.assertEqual(log_issues(raw.decode("utf-8")), failure["warnings_before_abort"])
        self.assertEqual(failure["canonical_geometry_sha256_0_0001mm"],
                         report["probes"]["heart_04"]["canonical_geometry_sha256_0_0001mm"])

    def test_raw_log_checks_reject_mismatched_input(self):
        raw = ("Diagnostic input SHA-256: abc; profile: standard\n"
               "[2026-01-01 00:00:00.000] [warning] A warning!\n"
               "[2026-01-01 00:00:01.000] [error] An error!\n")
        self.assertEqual(log_issues(raw), ["[warning] A warning!", "[error] An error!"])
        check_log_input(raw, "abc", "standard")
        with self.assertRaises(ValueError):
            check_log_input(raw, "wrong", "standard")
        with self.assertRaises(ValueError):
            check_log_input(raw, "abc", "fine")


if __name__ == "__main__":
    unittest.main()
