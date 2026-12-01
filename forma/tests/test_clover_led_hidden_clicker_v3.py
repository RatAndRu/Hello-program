"""Virtual V3 CAD, assembly-path, packaging and diagnostic provenance checks.

These do NOT demonstrate printing, elastic forces, click/return, service life,
actual component fit, wire safety, screw strength or battery safety.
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
from make_clover_led_hidden_clicker_prototype import (  # noqa: E402
    ASSEMBLY, V2, PLATE, BUTTON, THREAD, KEYS, HEART_Y,
    assembly_content, plate_content, button_content, thread_content,
)
from export_clover_led_hidden_clicker_v3 import (  # noqa: E402
    PRINT, BUTTON_3MF, THREAD_3MF, PRINT_NAMES, BUTTON_NAMES, THREAD_NAMES,
)
from export_clover_led_threaded_prototype import CORE  # noqa: E402
from collect_clover_led_threaded_diagnostics import canonical_stl_sha  # noqa: E402
from collect_clover_led_inset_clicker_diagnostics import log_issues, check_log_input  # noqa: E402
from collect_clover_led_hidden_clicker_diagnostics import OBJECTS, PROBES, FAILURES  # noqa: E402

REPORT = ROOT / "docs" / "clover_45_v3_cura_diagnostics.json"
LOGS = ROOT / "docs" / "clover_45_v3_cura_logs"
DIRECTIONS = {d: (p, angle) for d, p, angle, _ in KEYS}
CAPS = {f"лист_{d}" for d in DIRECTIONS}
SPRINGS = {f"пружина_{d}" for d in DIRECTIONS}
MOCK = {"макет_LED", "макет_отсека", "макет_батареи", "макет_крышечки",
        "макет_штатного_рычага", "плюс_отсека", "минус_отсека", "анод_LED",
        "катод_LED", "макет_резистора"}
VISIBLE = CAPS | SPRINGS | MOCK | {"корпус_клевера", "крышка_клевера", "ползунок",
                                   "винт_левый", "винт_правый"}


def built(text, **overrides):
    result = build(text, overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def solids(result):
    return {o.name: o.manifold for o in result.visible_solids()}


def overlap(a, b):
    return abs((a ^ b).volume())


def symmetric_difference(a, b):
    return abs((a-b).volume()) + abs((b-a).volume())


def cs_difference(a, b):
    return abs((a-b).area()) + abs((b-a).area())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def face_components(mesh):
    """Count edge-connected face components without optional graph engines."""
    parents = list(range(len(mesh.faces)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for a, b in mesh.face_adjacency:
        a, b = root(int(a)), root(int(b))
        if a != b:
            parents[a] = b
    return len({root(i) for i in range(len(parents))})


def turn_slider(slider, angle):
    return slider.translate([0, -13.8, 0]).rotate([0, 0, float(angle)]).translate([0, 13.8, 0])


class HiddenClickerV3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = ASSEMBLY.read_text(encoding="utf-8")
        cls.plate_text = PLATE.read_text(encoding="utf-8")
        cls.button_text = BUTTON.read_text(encoding="utf-8")
        cls.thread_text = THREAD.read_text(encoding="utf-8")
        cls.assembly = built(cls.text)
        cls.scene = cls.assembly.scene
        cls.s = solids(cls.assembly)
        cls.plate_result = built(cls.plate_text)
        cls.plate = solids(cls.plate_result)
        cls.button_result = built(cls.button_text)
        cls.button = solids(cls.button_result)
        cls.thread_result = built(cls.thread_text)
        cls.thread = solids(cls.thread_result)
        cls.old = built(V2.read_text(encoding="utf-8"))

    def obj(self, name):
        return self.scene.objects[name].manifold

    def test_sources_23_individual_solids_and_outer_dimensions(self):
        self.assertEqual(self.text, assembly_content(V2.read_text(encoding="utf-8")))
        self.assertEqual(self.plate_text, plate_content(self.text))
        self.assertEqual(self.button_text, button_content(self.text))
        self.assertEqual(self.thread_text, thread_content())
        self.assertEqual(set(self.s), VISIBLE)
        self.assertEqual(len(self.s), 23)
        for name, part in self.s.items():
            with self.subTest(name=name):
                self.assertEqual(part.status(), mf.Error.NoError)
                self.assertEqual(len(part.decompose()), 1)
                self.assertGreater(part.volume(), 0)
        body = self.s["корпус_клевера"]
        np.testing.assert_allclose(body.bounding_box(), [-22.5, -22.5, -12.9, 22.5, 30, 4.2], atol=1e-6)
        lug = self.obj("ушко").bounding_box()
        self.assertAlmostEqual((lug[2] + lug[5]) / 2, (-12.9 + 4.2) / 2, delta=1e-6)
        self.assertAlmostEqual(lug[5] - lug[2], 3.2, delta=1e-6)
        hole = self.obj("отверстие_ушка").bounding_box()
        self.assertAlmostEqual(hole[3] - hole[0], 5, delta=1e-6)
        self.assertAlmostEqual(self.s["крышка_клевера"].bounding_box()[2] - body.bounding_box()[2], 0.1)
        self.assertAlmostEqual(self.s["крышка_клевера"].min_gap(self.s["макет_крышечки"], 1), .1, delta=1e-6)
        self.assertAlmostEqual(self.s["крышка_клевера"].min_gap(self.s["макет_отсека"], 1), .25, delta=1e-6)
        # Those clearances are not retention of any real holder.

    def test_symmetric_unclipped_hearts_and_all_mechanisms_concealed(self):
        heart = self.obj("сердце_низ").slice(4.1)
        opening = self.obj("карман_сердца_мест").slice(4.1)
        np.testing.assert_allclose(heart.bounds(), [-8.3, 5.398, 8.3, 20.402], atol=.01)
        self.assertLess(cs_difference(heart, heart.mirror([1, 0])), 1e-6)
        self.assertLess(cs_difference(opening, opening.mirror([1, 0])), 1e-6)
        self.assertLess((heart.offset(.295, mf.JoinType.Round, 2, 64) - opening).area(), 1e-6)
        self.assertGreater((heart.offset(.305, mf.JoinType.Round, 2, 64) - opening).area(), .01)
        self.assertGreater(self.s["лист_верх"].min_gap(self.s["макет_LED"], 10), 2.8)
        # The entire assembled cap (including clips) and spring are hidden in
        # plan by the uninterrupted heart silhouette. The shifted spring used
        # during installation is also inside that silhouette.
        self.assertLess((self.s["лист_верх"].project() - heart).area(), 1e-6)
        for x in np.linspace(0, 1.9, 20):
            self.assertLess((self.s["пружина_верх"].translate([float(x), 0, 0]).project() - heart).area(), 1e-6)
        for name in ("ход_пружины_мест", "гнездо_корня_мест", "ход_фиксатора_мест", "полки_мест",
                     "направляющая_л", "зацеп_гнездо_л", "направляющая_п", "зацеп_гнездо_п", "ход_щелчка"):
            with self.subTest(part=name):
                self.assertLess((self.obj(name).project() - heart).area(), 1e-6)
        # At the actual face, all removed material is exactly the four offset
        # openings and the round LED opening: no side notches peek out.
        blank = self.obj("заготовка_корпуса").slice(4.15)
        removed = blank - self.s["корпус_клевера"].slice(4.15)
        expected = self.obj("LED_сквозное").slice(4.15)
        for d in DIRECTIONS:
            expected += self.obj(f"рез_кнопка_{d}").slice(4.15)
        self.assertLess(cs_difference(removed, expected), 1e-5)
        cap, spring = self.s["лист_верх"], self.s["пружина_верх"]
        for d, (_, angle) in DIRECTIONS.items():
            self.assertLess(symmetric_difference(self.s[f"лист_{d}"], cap.rotate([0, 0, angle])), 1e-6)
            self.assertLess(symmetric_difference(self.s[f"пружина_{d}"], spring.rotate([0, 0, angle])), 1e-6)
            self.assertLess(overlap(self.s[f"лист_{d}"], self.s[f"пружина_{d}"]), 1e-6)

    def test_rest_has_only_tiny_mock_electrical_contacts(self):
        known = {frozenset(("макет_LED", "катод_LED")), frozenset(("плюс_отсека", "макет_резистора")),
                 frozenset(("минус_отсека", "катод_LED"))}
        for (na, a), (nb, b) in combinations(self.s.items(), 2):
            with self.subTest(a=na, b=nb):
                self.assertLess(overlap(a, b), .001 if frozenset((na, nb)) in known else 1e-6)

    def test_independent_press_samples_detent_and_positive_stops(self):
        body = self.s["корпус_клевера"]
        for d in DIRECTIONS:
            cap = self.s[f"лист_{d}"]
            ridge = self.obj(f"гребень_{d}")
            peak = 0
            for press in np.linspace(0, 1, 21):
                coll = cap.translate([0, 0, -float(press)]) ^ body
                peak = max(peak, abs(coll.volume()))
                with self.subTest(button=d, press=press):
                    self.assertLess(abs((coll - ridge).volume()), 1e-6)
            self.assertGreater(peak, .001)
            self.assertLess(peak, .02)
            self.assertGreater(overlap(cap.translate([0, 0, -1.06]), body), .5)
            self.assertGreater(overlap(cap.translate([0, 0, .3]), body), .01)
        # These intentional rigid interferences imply a flex, not a real click.
        for value in (0, .25, .5, .75, 1):
            motion = solids(built(self.text, press_top=value))
            self.assertLess(overlap(motion["пружина_верх"], body), 1e-6)
            self.assertLess(overlap(motion["пружина_верх"], motion["лист_верх"]), 1e-6)
            for d in ("право", "низ", "лево"):
                self.assertLess(symmetric_difference(motion[f"лист_{d}"], self.s[f"лист_{d}"]), 1e-6)
        pressed = solids(built(self.text, **{f"press_{p}": 1 for _, p, _, _ in KEYS}))
        for name in CAPS | SPRINGS:
            self.assertLess(overlap(pressed[name], body), 1e-6)
        for a, b in combinations(CAPS | SPRINGS, 2):
            self.assertLess(overlap(pressed[a], pressed[b]), 1e-6)

    def test_spring_insertion_captured_root_and_selected_clip_deformations(self):
        spring, cap, body = self.s["пружина_верх"], self.s["лист_верх"], self.s["корпус_клевера"]
        for d, (_, angle) in DIRECTIONS.items():
            for z in np.linspace(0, 5, 11):
                q = spring.translate([1.9, 0, float(z)]).rotate([0, 0, angle])
                self.assertLess(overlap(q, body), 1e-6, (d, "lower", z))
            for x in np.linspace(0, 1.9, 20):
                q = spring.translate([float(x), 0, 0]).rotate([0, 0, angle])
                self.assertLess(overlap(q, body), 1e-6, (d, "slide", x))
        self.assertGreater(overlap(spring.translate([0, 0, .2]), body), .1)
        self.assertGreater(overlap(spring.translate([.55, 0, 0]), cap), .03)
        # Artificial 0.18-mm end deflections solely probe selected paths. They
        # do not establish material strain, force, assembly or durability.
        def deform(points):
            p = points.copy()
            x, y, z = (p[:, i].copy() for i in range(3))
            t = np.clip((4.05-z)/5.75, 0, 1)
            delta = .18*t*t*(3-t)/2
            side = (np.abs(x)>4.5) & (np.abs(x)<6.6) & (y>18.199) & (y<19.201) & (z<4.05)
            p[side, 0] -= np.sign(x[side])*delta[side]
            detent = (x>2.6) & (x<3.8) & (y>18.549) & (y<19.551) & (z<4.05)
            p[detent, 0] += delta[detent]
            return p
        flex = cap.refine(3).warp_batch(deform)
        self.assertEqual(flex.status(), mf.Error.NoError)
        self.assertEqual(len(flex.decompose()), 1)
        for z in np.linspace(0, 6, 31):
            q = flex.translate([0, 0, float(z)])
            self.assertLess(overlap(q, body), 1e-6, z)
            self.assertLess(overlap(q, spring), 1e-6, z)
        for press in np.linspace(0, 1, 21):
            self.assertLess(overlap(flex.translate([0, 0, -float(press)]), body), 1e-6, press)

    def test_wire_chamber_reduction_unchanged_mock_paths_and_selected_clearances(self):
        camera, old_camera = self.obj("камера"), self.old.scene.objects["камера"].manifold
        self.assertLess(abs((camera-old_camera).volume()), 1e-6)
        reduction = 1 - camera.volume() / old_camera.volume()
        self.assertAlmostEqual(reduction, .05454545, delta=1e-6)
        body = self.s["корпус_клевера"]
        for name in ("плюс_отсека", "минус_отсека"):
            old_wire = self.old.scene.objects[name].manifold
            self.assertLess(symmetric_difference(self.s[name], old_wire), 1e-6)
            self.assertLess(overlap(body, self.s[name]), 1e-6)
            self.assertGreater(body.min_gap(self.s[name], 1), .20)
        self.assertLess(overlap(body, self.s["макет_штатного_рычага"]), 1e-6)
        for d in DIRECTIONS:
            cut = self.obj(f"рез_кнопка_{d}")
            for name in ("лицевой_канал", "камера", "D_вырез", "LED_сквозное", "резьба_корпус_лев"):
                other = self.obj(name)
                self.assertLess(overlap(cut, other), 1e-6, (d, name))
                self.assertGreater(cut.min_gap(other, 3), .89, (d, name))
        # These are selected CAD gaps, not a global minimum or actual wire fit.

    def test_oval_handle_track_slot_and_sampled_assembly(self):
        lid, slider, tab = self.s["крышка_клевера"], self.s["ползунок"], self.s["макет_штатного_рычага"]
        hand = self.obj("ручка_болванка").slice(-13)
        track = self.obj("дорожка_мест").slice(-12.7)
        bounds = hand.bounds()
        self.assertAlmostEqual(bounds[2]-bounds[0], 10.8, delta=1e-5)
        self.assertAlmostEqual(bounds[3]-bounds[1], 5.2, delta=1e-5)
        for x in np.linspace(-.6, .6, 31):
            expanded = hand.translate([float(x), 0]).offset(.245, mf.JoinType.Round, 2, 64)
            self.assertLess((expanded-track).area(), 1e-5, x)
        hole = self.obj("щель_мест").slice(-12.5)
        bb = hole.bounds()
        self.assertAlmostEqual(bb[2]-bb[0], 3.8, delta=.001)
        self.assertAlmostEqual(bb[3]-bb[1], 3.0, delta=.001)
        self.assertAlmostEqual(hole.area(), np.pi*1.9*1.5, delta=.05)
        # Rotate before the handle is fully seated in its oval recess.
        self.assertGreater(overlap(turn_slider(slider, 90), lid), 1)
        for z in np.linspace(-10, -.2, 50):
            self.assertLess(overlap(turn_slider(slider, 90).translate([0, 0, float(z)]), lid), 1e-6)
        for angle in np.linspace(0, 90, 37):
            self.assertLess(overlap(turn_slider(slider, angle).translate([0, 0, -.2]), lid), 1e-6)
        for z in np.linspace(-.2, 0, 11):
            self.assertLess(overlap(slider.translate([0, 0, float(z)]), lid), 1e-6)
        for direction in (-1, 1):
            for x in np.linspace(-.6, .6, 25):
                tab_x = max(-.5, x-.1) if direction == 1 else min(.5, x+.1)
                moving = slider.translate([float(x), 0, 0])
                self.assertLess(overlap(moving, tab.translate([float(tab_x), 0, 0])), 1e-6)
                for name in VISIBLE - {"ползунок", "макет_штатного_рычага"}:
                    self.assertLess(overlap(moving, self.s[name]), 1e-6, (direction, x, name))
        self.assertGreater(overlap(slider.translate([.8, 0, 0]), lid), .01)
        self.assertGreater(overlap(slider.translate([-.8, 0, 0]), lid), .01)
        # Real switch geometry and physical assembly/retention are unknown.

    def test_three_thread_clearances_match_the_body_and_sampled_screw_helix(self):
        for idx, gap in enumerate((.15, .20, .25), 1):
            result = built(self.text, thread_gap=gap)
            parts = solids(result)
            female = result.scene.objects["резьба_внутр_резец"].manifold
            sample = self.thread_result.scene.objects[f"проба_резец_{idx}"].manifold
            self.assertLess(symmetric_difference(female, sample), 1e-5)
            body, lid = parts["корпус_клевера"], parts["крышка_клевера"]
            for side, x in (("левый", -15.6), ("правый", 15.6)):
                screw = parts[f"винт_{side}"]
                self.assertAlmostEqual(screw.bounding_box()[5]-screw.bounding_box()[2], 6, delta=1e-6)
                self.assertGreater(screw.min_gap(lid, 1), .12)
                for dz in np.linspace(-2.4, 0, 13):
                    turned = screw.translate([-x, 0, 0]).rotate([0, 0, 450*float(dz)]).translate([x, 0, float(dz)])
                    self.assertLess(overlap(turned, body), 1e-6, (gap, side, dz))
                    self.assertLess(overlap(turned, lid), 1e-6, (gap, side, dz))
        # In this selected countersink section the enlarged head opening has
        # at least ~0.85 mm of lid to the outer contour. Not a global wall test.
        blank = self.obj("крышка_заг").slice(-12.55)
        for side in ("лев", "прав"):
            seat = self.obj(f"зенк_{side}_конус").slice(-12.55)
            self.assertLess((seat.offset(.85, mf.JoinType.Round, 2, 64)-blank).area(), 1e-6)
        # Equal CAD geometry and discrete samples do not prove a printed fit.

    def test_lid_can_be_removed_in_sampled_rigid_positions(self):
        lid, slider, body = self.s["крышка_клевера"], self.s["ползунок"], self.s["корпус_клевера"]
        for dz in np.linspace(0, -10, 21):
            for part in (lid, slider):
                for obstacle in (body, self.s["макет_отсека"]):
                    self.assertLess(overlap(part.translate([0, 0, float(dz)]), obstacle), 1e-6)

    def test_all_print_layouts_are_separate_parts_on_the_bed(self):
        self.assertEqual(set(self.plate), set(PRINT_NAMES))
        self.assertEqual(set(self.button), set(BUTTON_NAMES))
        self.assertEqual(set(self.thread), set(THREAD_NAMES))
        for layout in (self.plate, self.button, self.thread):
            for name, part in layout.items():
                with self.subTest(part=name):
                    self.assertEqual(part.status(), mf.Error.NoError)
                    self.assertEqual(len(part.decompose()), 1)
                    self.assertAlmostEqual(part.bounding_box()[2], 0, delta=1e-6)
            for (na, a), (nb, b) in combinations(layout.items(), 2):
                self.assertLess(overlap(a, b), 1e-6, (na, nb))
        mask = mf.Manifold.cube([23.6, 19.2, 7.5], True).translate([0, 13.5, .45])
        coupon = (self.s["корпус_клевера"] ^ mask).rotate([180, 0, 0]).translate([14, 27, 4.2])
        self.assertLess(symmetric_difference(self.button["на_столе_фрагмент"], coupon), 1e-5)
        body = self.s["корпус_клевера"].rotate([180, 0, 0]).translate([27, 33, 4.2])
        self.assertLess(symmetric_difference(self.plate["на_столе_корпус"], body), 1e-6)

    def test_3mf_build_items_are_individual_oriented_closed_meshes(self):
        specs = ((PRINT, PRINT_NAMES, self.plate), (BUTTON_3MF, BUTTON_NAMES, self.button),
                 (THREAD_3MF, THREAD_NAMES, self.thread))
        for path, names, source in specs:
            with self.subTest(file=path.name):
                with zipfile.ZipFile(path) as archive:
                    self.assertIsNone(archive.testzip())
                    model = ET.fromstring(archive.read("3D/3dmodel.model"))
                self.assertEqual(model.get("unit"), "millimeter")
                res, build_items = model.find(f"{{{CORE}}}resources"), model.find(f"{{{CORE}}}build")
                meshes = {n.get("name"): n for n in res.findall(f"{{{CORE}}}object")
                          if n.find(f"{{{CORE}}}mesh") is not None}
                self.assertEqual(set(meshes), set(names.values()))
                self.assertEqual(len(build_items), len(names))
                self.assertTrue(all(item.get("transform") is None for item in build_items))
                for original, label in names.items():
                    mesh = meshes[label].find(f"{{{CORE}}}mesh")
                    vertices = [[float(v.get(c)) for c in "xyz"] for v in mesh.find(f"{{{CORE}}}vertices")]
                    faces = [[int(t.get(f"v{i}")) for i in (1, 2, 3)] for t in mesh.find(f"{{{CORE}}}triangles")]
                    obj = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
                    self.assertTrue(obj.is_watertight, label)
                    self.assertTrue(obj.is_winding_consistent, label)
                    self.assertEqual(face_components(obj), 1, label)
                    self.assertAlmostEqual(abs(obj.volume), source[original].volume(), delta=.01)
                    np.testing.assert_allclose(obj.bounds.flatten(), source[original].bounding_box(), atol=1e-5)

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF readback")
    def test_independent_lib3mf_readback(self):
        for path, count in ((PRINT, 13), (BUTTON_3MF, 3), (THREAD_3MF, 6)):
            with self.subTest(file=path.name):
                model = lib3mf.get_wrapper().CreateModel()
                reader = model.QueryReader("3mf")
                reader.ReadFromFile(str(path))
                self.assertEqual(reader.GetWarningCount(), 0)
                it, n = model.GetMeshObjects(), 0
                while it.MoveNext():
                    obj = it.GetCurrentMeshObject()
                    self.assertTrue(obj.IsManifoldAndOriented(), obj.GetName())
                    n += 1
                self.assertEqual(n, count)
                it, n = model.GetBuildItems(), 0
                while it.MoveNext():
                    n += 1
                self.assertEqual(n, count)

    def test_diagnostic_report_records_current_geometry_warnings_and_failures(self):
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        for key, path in (("assembly_source_sha256", ASSEMBLY), ("plate_source_sha256", PLATE),
                          ("button_source_sha256", BUTTON), ("thread_source_sha256", THREAD)):
            self.assertEqual(report[key], digest(path.read_bytes()))
        objects = {o.name: o for o in (self.plate_result.visible_solids() + self.button_result.visible_solids()
                                       + self.thread_result.visible_solids())}
        expected = {label: canonical_stl_sha(export_stl([objects[name]])) for label, name in OBJECTS.items()}
        for key, (label, profile) in {**PROBES, **FAILURES}.items():
            p = report["probes" if key in PROBES else "failed_probes"][key]
            self.assertEqual(p["canonical_geometry_sha256_0_0001mm"], expected[label])
            self.assertEqual(p["profile"], profile)
            raw = (LOGS / p["raw_log_file"]).read_bytes()
            self.assertEqual(p["raw_log_sha256"], digest(raw))
            text = raw.decode("utf-8")
            check_log_input(text, p["source_mesh_sha256"], profile)
            if key in PROBES:
                self.assertEqual(p["warnings"], log_issues(text))
                self.assertGreater(p["print_time_from_engine_log_seconds"], 0)
            else:
                self.assertEqual(p["status"], "failed")
                self.assertFalse(p["estimates_available"])
                self.assertIn("RuntimeError:", p["failure"])
                self.assertEqual(p["warnings_before_failure"], log_issues(text))
        self.assertTrue(report["probes"]["body_04"]["warnings"])
        self.assertTrue(report["probes"]["button_body_04"]["warnings"])
        self.assertEqual(report["probes"]["screw_standard"]["warnings"], [])
        self.assertGreater(report["probes"]["body_04"]["approximate_weld_sensitivity"]["edges_with_more_than_two_faces"], 0)
        self.assertEqual(report["probes"]["heart_standard"]["approximate_weld_sensitivity"]["edges_with_more_than_two_faces"], 0)
        # Diagnostic slices, warnings and failures cannot certify real printing.


if __name__ == "__main__":
    unittest.main()
