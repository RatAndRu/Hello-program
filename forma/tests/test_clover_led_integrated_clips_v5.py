"""V5 geometry, separation, synthetic clearances and diagnostic provenance.

All movements and flexures are idealized samples, not FEA or physical tests.
They do not prove real fit, force, fatigue, retention, printability or safety.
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
import trimesh

try:
    import lib3mf
except ImportError:
    lib3mf = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.geometry import export_stl, manifold_mesh  # noqa: E402
from forma.run import build  # noqa: E402
from make_clover_led_integrated_clips_v5 import (  # noqa: E402
    ASSEMBLY, V4, PLATE, BUTTON, SLIDER_TEST, LED_TEST, HOLDER_TEST, THREAD, KEYS,
    assembly_content, plate_content, button_content, slider_content, led_content,
    holder_content, thread_content,
)
from export_clover_led_integrated_clips_v5 import (  # noqa: E402
    LAYOUTS, PROBE_OBJECTS, PRINT, BUTTON_3MF, SLIDER_3MF, LED_3MF, HOLDER_3MF,
    THREAD_3MF, PRINT_NAMES, BUTTON_NAMES, SLIDER_NAMES, LED_NAMES, HOLDER_NAMES, THREAD_NAMES,
)
from export_clover_led_threaded_prototype import CORE  # noqa: E402
from collect_clover_led_threaded_diagnostics import canonical_stl_sha  # noqa: E402
from collect_clover_led_inset_clicker_diagnostics import log_issues, check_log_input  # noqa: E402
from collect_clover_led_integrated_clips_v5_diagnostics import PROBES, FAILURES, SOURCES, REGIONS  # noqa: E402

REPORT = ROOT / "docs" / "clover_45_v5_cura_diagnostics.json"
LOGS = ROOT / "docs" / "clover_45_v5_cura_logs"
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


def digest(data):
    return hashlib.sha256(data).hexdigest()


def face_components(mesh):
    """Count edge-connected face groups without optional graph dependencies."""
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


def bent_clip(m, kind, sign, fraction=1.0):
    """A synthetic free-end offset; NOT an elastic deformation calculation."""
    def warp(points):
        p = points.copy()
        if kind == "LED":
            t, amount = np.clip((2.6-p[:, 2])/3.2, 0, 1), .35
        else:
            t, amount = np.clip((-5.4-p[:, 2])/4.8, 0, 1), .4
        p[:, 0] += sign * fraction * amount * t*t*(3-2*t)
        return p
    return m.refine(3).warp_batch(warp)


class IntegratedClipsV5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = ASSEMBLY.read_text(encoding="utf-8")
        cls.result = built(cls.text)
        cls.scene, cls.s = cls.result.scene, solids(cls.result)
        cls.old = built(V4.read_text(encoding="utf-8"))
        cls.layout_results = {path: built(path.read_text(encoding="utf-8"))
                              for path in (PLATE, BUTTON, SLIDER_TEST, LED_TEST, HOLDER_TEST, THREAD)}
        cls.layouts = {path: solids(r) for path, r in cls.layout_results.items()}

    def obj(self, name):
        return self.scene.objects[name].manifold

    def fixed_without(self, omitted):
        # Exactly the final body's union, except the two fingers being warped.
        names = ["корпус_пазы", "ушко", "гребень_верх", "гребень_право", "гребень_низ", "гребень_лево",
                 "полки_верх", "полки_право", "полки_низ", "полки_лево", "боковая_опора_п", "боковая_опора_л",
                 "лапка_LED_п", "лапка_LED_л", "лапка_отсека_п", "лапка_отсека_л"]
        out = mf.Manifold()
        for name in names:
            if name not in omitted:
                out += self.obj(name)
        return out

    def test_sources_visible_solids_and_volume_reduction(self):
        self.assertEqual(self.text, assembly_content(V4.read_text(encoding="utf-8")))
        for path, generator in ((PLATE, plate_content), (BUTTON, button_content),
                                (SLIDER_TEST, slider_content), (LED_TEST, led_content),
                                (HOLDER_TEST, holder_content), (THREAD, lambda _: thread_content())):
            self.assertEqual(path.read_text(encoding="utf-8"), generator(self.text), path.name)
        self.assertEqual(set(self.s), VISIBLE)
        self.assertEqual(len(self.s), 23)
        for name, part in self.s.items():
            with self.subTest(name=name):
                self.assertEqual(part.status(), mf.Error.NoError)
                self.assertEqual(len(part.decompose()), 1)
                self.assertGreater(part.volume(), 0)
        body = self.s["корпус_клевера"]
        np.testing.assert_allclose(body.bounding_box(), [-22.3875, -22.3875, -12.9, 22.3875, 30, 4.2], atol=1e-5)
        self.assertAlmostEqual(body.volume(), 13406.71056, delta=.05)
        old_body = self.old.scene.objects["корпус_клевера"].manifold
        self.assertAlmostEqual((old_body.volume()-body.volume())/old_body.volume(), .136787, delta=.0001)
        self.assertNotIn("планка_держателя", self.s)
        self.assertNotIn("винт_креп_левый", self.s)
        self.assertNotIn("винт_креп_правый", self.s)
        # CAD material volume is not printed weight, strength or minimum wall.

    def test_relief_and_both_clip_slots_preserve_all_four_button_mechanisms(self):
        cutters = self.obj("облегчение_без_защиты") + self.obj("пазы_LED") + self.obj("пазы_отсека")
        names = ("ход_пружины_мест", "гнездо_корня_мест", "ход_фиксатора_мест", "направляющая_л",
                 "зацеп_гнездо_л", "направляющая_п", "зацеп_гнездо_п", "ход_щелчка", "полки_мест",
                 "гребень_мест", "карман_сердца_мест")
        for name in names:
            for angle in (0, 90, 180, 270):
                with self.subTest(name=name, angle=angle):
                    self.assertLess(overlap(cutters, self.obj(name).rotate([0, 0, angle])), 1e-6)
        for d in DIRECTIONS:
            for part in ("лист", "пружина"):
                name = f"{part}_{d}"
                self.assertLess(symmetric_difference(self.s[name], self.old.scene.objects[name].manifold), 1e-6)
        self.assertGreater(self.obj("облегчение_без_защиты").min_gap(self.obj("карман_сердца_мест"), 2), .87)

    def test_nominal_assembly_intersections_are_only_small_mock_wire_contacts(self):
        intended = {frozenset(("макет_LED", "катод_LED")), frozenset(("плюс_отсека", "макет_резистора")),
                    frozenset(("минус_отсека", "катод_LED"))}
        for (na, a), (nb, b) in combinations(self.s.items(), 2):
            with self.subTest(a=na, b=nb):
                self.assertLess(overlap(a, b), .001 if frozenset((na, nb)) in intended else 1e-6)
        # Contacts/wire paths are schematic, not a verified circuit.

    def test_nominal_led_and_holder_stops_and_cover_access(self):
        body, led = self.s["корпус_клевера"], self.s["макет_LED"]
        holder, cover = self.s["макет_отсека"], self.s["макет_крышечки"]
        self.assertLess(overlap(body, led), 1e-6)
        self.assertLess(overlap(body, holder), 1e-6)
        self.assertAlmostEqual(body.min_gap(holder, 1), .05, delta=1e-5)
        for x in (-.049, .049):
            self.assertLess(overlap(body, holder.translate([x, 0, 0])), 1e-6)
        for x in (-.051, .051):
            self.assertGreater(overlap(body, holder.translate([x, 0, 0])), .005)
        self.assertLess(overlap(body, holder.translate([0, 0, -.05])), 1e-6)
        self.assertGreater(overlap(body, holder.translate([0, 0, -.10])), .01)
        self.assertLess(overlap(body, holder.translate([0, 0, .10])), 1e-6)
        self.assertGreater(overlap(body, holder.translate([0, 0, .12])), 1)
        self.assertLess(overlap(body, led.translate([0, 0, -.05])), 1e-6)
        self.assertGreater(overlap(body, led.translate([0, 0, -.2])), .01)
        self.assertAlmostEqual(self.obj("лапка_отсека_п").min_gap(self.s["крышка_клевера"], 1), .2, delta=1e-5)
        for dz in np.linspace(0, -10, 41):
            self.assertLess(overlap(cover.translate([0, 0, float(dz)]), body+holder), 1e-6, dz)
        # With the outer lid absent, this particular pivot permits sampled
        # rocking: retaining one end is not a guarantee of a tight fit.
        for angle in np.linspace(0, 1, 11):
            rocking = (holder+cover).translate([0, -8.15, 10.15]).rotate([float(angle), 0, 0]).translate([0, 8.15, -10.15])
            self.assertLess(overlap(rocking, body), 1e-6, angle)
        self.assertAlmostEqual((8.15+18.15)*np.sin(np.radians(1)), .459, delta=.002)
        # Values apply only to an unmeasured nominal 23-mm holder and mock LED.

    def test_synthetic_clip_flex_insertion_and_slender_tool_access(self):
        body, lid = self.s["корпус_клевера"], self.s["крышка_клевера"]
        straight_pins = (mf.Manifold.cylinder(20, .3, circular_segments=32).translate([-1.27, 0, -20.2]) +
                         mf.Manifold.cylinder(20, .3, circular_segments=32).translate([1.27, 0, -20.2]))
        for kind, target in (("LED", self.s["макет_LED"]+straight_pins),
                             ("отсека", self.s["макет_отсека"]+self.s["макет_крышечки"])):
            names = [f"лапка_{kind}_п", f"лапка_{kind}_л"]
            fixed = self.fixed_without(names)
            self.assertLess(symmetric_difference(fixed+self.obj(names[0])+self.obj(names[1]), body), 1e-6)
            if kind == "LED":
                anchor_r = mf.Manifold.cube([3, 4, 1.1]).translate([2.3, -2, 2.59])
                right_tip = mf.Manifold.cube([.35, .7, 18.7]).translate([2.48, -.35, -19])
                amount = .35
            else:
                anchor_r = mf.Manifold.cube([4, 4, 1.1]).translate([10.5, 6.5, -5.41])
                right_tip = mf.Manifold.cube([.4, .7, 8.75]).translate([10.86, 7.8, -19])
                amount = .4
            anchor_l, left_tip = anchor_r.mirror([1, 0, 0]), right_tip.mirror([1, 0, 0])
            # Swept idealized, long, rectangular blade tips: lid removed; LED
            # check also assumes holder removed and straight mock LED pins.
            # The tiny clearance is not a practical tool or safety guarantee.
            for dz in np.linspace(-15, 0, 61):
                for blade in (right_tip, left_tip):
                    self.assertLess(overlap(blade.translate([0, 0, float(dz)]), body+target), 1e-6)
            for frac in np.linspace(0, 1, 9):
                right, left = bent_clip(self.obj(names[0]), kind, 1, float(frac)), bent_clip(self.obj(names[1]), kind, -1, float(frac))
                for finger, anchor in ((right, anchor_r), (left, anchor_l)):
                    self.assertEqual(finger.status(), mf.Error.NoError)
                    self.assertEqual(len(finger.decompose()), 1)
                    self.assertGreater(overlap(finger, fixed), .05)
                    self.assertLess(abs(((finger ^ fixed)-anchor).volume()), 1e-6)
                    self.assertLess(overlap(finger, lid), 1e-6)
                self.assertLess(overlap(right, left), 1e-6)
                flex = fixed+right+left
                self.assertEqual(len(flex.decompose()), 1)
                for sign, blade in ((1, right_tip), (-1, left_tip)):
                    moved = blade.translate([float(sign*frac*amount), 0, 0])
                    self.assertLess(overlap(moved, flex+target), 1e-6, (kind, frac, sign))
            for dz in np.linspace(-15, 0, 61):
                self.assertLess(overlap(target.translate([0, 0, float(dz)]), flex), 1e-6, (kind, dz))
        # The warp is prescribed, not simulated. No force, stresses, durability,
        # simultaneous actual manipulation or real release are established.

    def test_button_selected_motion_and_spring_path(self):
        body = self.s["корпус_клевера"]
        spring = self.s["пружина_верх"]
        for d, (_, angle) in DIRECTIONS.items():
            ridge, leaf = self.obj(f"гребень_{d}"), self.s[f"лист_{d}"]
            for press in np.linspace(0, 1, 11):
                collision = leaf.translate([0, 0, -float(press)]) ^ body
                self.assertLess(abs((collision-ridge).volume()), 1e-6, (d, press))
            self.assertGreater(overlap(leaf.translate([0, 0, -1.06]), body), .5)
            for z in np.linspace(0, 5, 11):
                inserted = spring.translate([1.9, 0, float(z)]).rotate([0, 0, angle])
                self.assertLess(overlap(inserted, body), 1e-6, (d, z))
            for x in np.linspace(0, 1.9, 20):
                shifted = spring.translate([float(x), 0, 0]).rotate([0, 0, angle])
                self.assertLess(overlap(shifted, body), 1e-6, (d, x))
        # Click, feel, force and return have not been measured.

    def test_slider_and_lid_translation_clear_nominal_holder(self):
        slider, lid, body = self.s["ползунок"], self.s["крышка_клевера"], self.s["корпус_клевера"]
        old_slider = self.old.scene.objects["ползунок"].manifold
        self.assertLess(symmetric_difference(slider, old_slider), 1e-6)
        holder, lever = self.s["макет_отсека"], self.s["макет_штатного_рычага"]
        swept = mf.Manifold.batch_hull([slider.translate([-.6, 0, 0]), slider.translate([.6, 0, 0])])
        self.assertLess(overlap(swept, holder), 1e-6)
        for x in np.linspace(-.6, .6, 31):
            moved = slider.translate([float(x), 0, 0])
            for obstacle in (body, lid, holder, lever.translate([float(x)*5/6, 0, 0])):
                self.assertLess(overlap(moved, obstacle), 1e-6, x)
        for x in (-.7, .7):
            self.assertGreater(overlap(slider.translate([x, 0, 0]), lid), .05)
        for dz in np.linspace(0, -10, 21):
            for part in (lid, slider):
                for obstacle in (body, holder, lever):
                    self.assertLess(overlap(part.translate([0, 0, float(dz)]), obstacle), 1e-6, dz)
        exploded = solids(built(self.text, explode=14))
        for name in ("макет_отсека", "корпус_клевера"):
            self.assertLess(symmetric_difference(exploded[name], self.s[name]), 1e-6)
        for name in ("крышка_клевера", "ползунок"):
            self.assertLess(symmetric_difference(exploded[name], self.s[name].translate([0, 0, -14])), 1e-6)

    def test_two_lid_screws_three_sampled_thread_gaps(self):
        for gap in (.15, .20, .25):
            result = built(self.text, thread_gap=gap)
            obj = lambda n: result.scene.objects[n].manifold
            for side, x in (("левый", -15.6), ("правый", 15.6)):
                screw = obj(f"винт_{side}")
                self.assertGreater(screw.min_gap(obj("крышка_клевера"), 1), .13)
                for dz in np.linspace(-3.2, 0, 9):
                    moved = screw.translate([-x, 0, 0]).rotate([0, 0, 450*float(dz)]).translate([x, 0, float(dz)])
                    self.assertLess(overlap(moved, obj("корпус_клевера")), 1e-6, (gap, side, dz))
                    self.assertLess(overlap(moved, obj("крышка_клевера")), 1e-6, (gap, side, dz))
        # This is a custom P3 x 0.8 pair, NOT an ISO M3 fit test.

    def test_rounded_lug_5mm_gauge_and_photo_guided_engraving(self):
        body, ring = self.s["корпус_клевера"], self.obj("кольцо_ушка")
        np.testing.assert_allclose(ring.bounding_box(), [-5, 20, -5.95, 5, 30, -2.75], atol=1e-5)
        self.assertGreater(self.obj("кольцо_ушка_мест").num_tri(), 4400)
        gauge = mf.Manifold.cylinder(4, 2.5, circular_segments=192).translate([0, 25, -6.3])
        self.assertLess(overlap(gauge, body), 1e-6)
        self.assertGreater(gauge.min_gap(body, .1), .027)
        mark = self.obj("клеймо")
        b = mark.bounding_box()
        self.assertAlmostEqual(b[5], -12.2, delta=1e-6)
        self.assertAlmostEqual(b[3]-b[0], 14.23, delta=.03)
        self.assertAlmostEqual(b[4]-b[1], 13.80, delta=.03)
        section = mark.slice(-12.5)
        self.assertEqual(section.num_contour(), 1)
        self.assertAlmostEqual(section.area(), 136.75, delta=.2)
        blank = self.obj("крышка_заг").slice(-12.5)
        lid = self.s["крышка_клевера"].slice(-12.5)
        self.assertLess((section-(blank-lid)).area(), 1e-5)
        # A selected 0.8-mm central core behind the engraving, not a global
        # minimum-thickness or a strength assessment for the lid.
        core = section.extrude(.8).translate([0, 0, -12.18])
        self.assertLess(abs((core-self.s["крышка_клевера"]).volume()), 1e-5)
        self.assertGreater(mark.min_gap(self.obj("щель"), 20), 5)

    def test_separate_layouts_on_bed_and_exact_clip_coupons(self):
        for path, names in ((PLATE, PRINT_NAMES), (BUTTON, BUTTON_NAMES), (SLIDER_TEST, SLIDER_NAMES),
                            (LED_TEST, LED_NAMES), (HOLDER_TEST, HOLDER_NAMES), (THREAD, THREAD_NAMES)):
            parts = self.layouts[path]
            self.assertEqual(set(parts), set(names))
            for name, part in parts.items():
                with self.subTest(layout=path.name, part=name):
                    self.assertEqual(part.status(), mf.Error.NoError)
                    self.assertEqual(len(part.decompose()), 1)
                    self.assertAlmostEqual(part.bounding_box()[2], 0, delta=1e-6)
            for (na, a), (nb, b) in combinations(parts.items(), 2):
                self.assertLess(overlap(a, b), 1e-6, (path.name, na, nb))
        for path, mask, label, offset in (
            (LED_TEST, "граница_LED_теста", "на_столе_LED_фрагмент", [9, 9, 4.2]),
            (HOLDER_TEST, "граница_отсека", "на_столе_фрагмент_отсека", [22, 20, 4.2]),
        ):
            boundary = self.layout_results[path].scene.objects[mask].manifold
            expected = (self.s["корпус_клевера"] ^ boundary).rotate([180, 0, 0]).translate(offset)
            self.assertLess(symmetric_difference(self.layouts[path][label], expected), 1e-5)
        dummy = self.layout_results[HOLDER_TEST].scene.objects["имитация_отсека"].manifold
        self.assertLess(abs((dummy-self.s["макет_отсека"]).volume()), 1e-6)
        self.assertLess(symmetric_difference(self.layouts[PLATE]["на_столе_крышка"],
                        self.s["крышка_клевера"].rotate([180, 0, 0]).translate([78, 32, -11.3])), 1e-5)

    def test_3mf_files_have_separate_closed_oriented_meshes(self):
        for forma, path, _generator, names, _title, _description in LAYOUTS:
            source = self.layouts[forma]
            with self.subTest(file=path.name), zipfile.ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                model = ET.fromstring(archive.read("3D/3dmodel.model"))
                self.assertEqual(model.get("unit"), "millimeter")
                res, items = model.find(f"{{{CORE}}}resources"), model.find(f"{{{CORE}}}build")
                meshes = {n.get("name"): n for n in res.findall(f"{{{CORE}}}object")
                          if n.find(f"{{{CORE}}}mesh") is not None}
                self.assertEqual(set(meshes), set(names.values()))
                self.assertEqual(len(items), len(names))
                self.assertTrue(all(item.get("transform") is None for item in items))
                for original, label in names.items():
                    mesh = meshes[label].find(f"{{{CORE}}}mesh")
                    vertices = [[float(v.get(c)) for c in "xyz"] for v in mesh.find(f"{{{CORE}}}vertices")]
                    faces = [[int(t.get(f"v{i}")) for i in (1, 2, 3)] for t in mesh.find(f"{{{CORE}}}triangles")]
                    obj = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
                    self.assertTrue(obj.is_watertight, label)
                    self.assertTrue(obj.is_winding_consistent, label)
                    self.assertEqual(face_components(obj), 1, label)
                    # Forma's guarded export cleanup may snap micro-edges to
                    # a 0.001-mm grid. Bound volume changes proportionally and
                    # inspect the one coupon known to take that cleanup path.
                    volume = source[original].volume()
                    self.assertAlmostEqual(abs(obj.volume), volume, delta=max(.01, volume*2e-5))
                    np.testing.assert_allclose(obj.bounds.flatten(), source[original].bounding_box(), atol=1e-5)
                    if label == "01_BODY_ONE_BUTTON_COUPON":
                        source_vertices, _ = manifold_mesh(source[original])
                        for chunk in np.array_split(np.asarray(vertices), 30):
                            nearest = np.sqrt(((chunk[:, None, :]-source_vertices[None, :, :])**2).sum(axis=2).min(axis=1))
                            self.assertLess(float(nearest.max()), .001)

    def test_gap_variant_exports_separately_and_never_overwrites_default(self):
        before = digest(PRINT.read_bytes())
        with tempfile.TemporaryDirectory() as folder:
            cmd = [sys.executable, str(ROOT / "tools" / "export_clover_led_integrated_clips_v5.py"),
                   "--variant-gap", "0.15", "--variant-dir", folder]
            subprocess.run(cmd, cwd=ROOT.parent, check=True, capture_output=True, text=True)
            variant = Path(folder) / f"{PRINT.stem}_GAP_015.3mf"
            self.assertTrue(variant.exists())
            expected = solids(built(PLATE.read_text(encoding="utf-8"), thread_gap=.15))["на_столе_корпус"]
            self.assertGreater(abs(expected.volume()-self.layouts[PLATE]["на_столе_корпус"].volume()), .01)
            with zipfile.ZipFile(variant) as archive:
                model = ET.fromstring(archive.read("3D/3dmodel.model"))
                self.assertIn("0.15 MM", " ".join(node.text or "" for node in model.findall(f"{{{CORE}}}metadata")))
                resources = model.find(f"{{{CORE}}}resources")
                meshes = {n.get("name"): n for n in resources.findall(f"{{{CORE}}}object")
                          if n.find(f"{{{CORE}}}mesh") is not None}
                self.assertEqual(set(meshes), set(PRINT_NAMES.values()))
                mesh = meshes[PRINT_NAMES["на_столе_корпус"]].find(f"{{{CORE}}}mesh")
                verts = [[float(v.get(c)) for c in "xyz"] for v in mesh.find(f"{{{CORE}}}vertices")]
                faces = [[int(t.get(f"v{i}")) for i in (1, 2, 3)] for t in mesh.find(f"{{{CORE}}}triangles")]
                result = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
                self.assertTrue(result.is_watertight)
                self.assertAlmostEqual(abs(result.volume), expected.volume(), delta=max(.01, expected.volume()*2e-5))
            self.assertEqual(len(list(Path(folder).glob("*.3mf"))), 1)
            if lib3mf is not None:
                independent = lib3mf.get_wrapper().CreateModel()
                reader = independent.QueryReader("3mf")
                reader.ReadFromFile(str(variant))
                self.assertEqual(reader.GetWarningCount(), 0)
                meshes, count = independent.GetMeshObjects(), 0
                while meshes.MoveNext():
                    self.assertTrue(meshes.GetCurrentMeshObject().IsManifoldAndOriented())
                    count += 1
                self.assertEqual(count, 13)
            invalid = subprocess.run(cmd[:4], cwd=ROOT.parent, capture_output=True, text=True)
            self.assertNotEqual(invalid.returncode, 0)
        self.assertEqual(before, digest(PRINT.read_bytes()))

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF readback")
    def test_independent_lib3mf_readback(self):
        for path, count in ((PRINT, 13), (BUTTON_3MF, 3), (SLIDER_3MF, 2),
                            (LED_3MF, 2), (HOLDER_3MF, 2), (THREAD_3MF, 6)):
            with self.subTest(file=path.name):
                model = lib3mf.get_wrapper().CreateModel()
                reader = model.QueryReader("3mf")
                reader.ReadFromFile(str(path))
                self.assertEqual(reader.GetWarningCount(), 0)
                it, n = model.GetMeshObjects(), 0
                while it.MoveNext():
                    mesh = it.GetCurrentMeshObject()
                    self.assertTrue(mesh.IsManifoldAndOriented(), mesh.GetName())
                    n += 1
                self.assertEqual(n, count)
                it, n = model.GetBuildItems(), 0
                while it.MoveNext():
                    n += 1
                self.assertEqual(n, count)

    def test_diagnostic_report_authenticates_geometry_including_errors_and_failures(self):
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        for key, path in SOURCES.items():
            self.assertEqual(report[key], digest(path.read_bytes()))
        objects = {obj.name: obj for result in self.layout_results.values() for obj in result.visible_solids()}
        expected = {label: canonical_stl_sha(export_stl([objects[name]])) for label, name in PROBE_OBJECTS.items()}
        for key, (label, profile) in {**PROBES, **FAILURES}.items():
            item = report["probes" if key in PROBES else "failed_probes"][key]
            self.assertEqual(item["canonical_geometry_sha256_0_0001mm"], expected[label])
            self.assertEqual(item["profile"], profile)
            raw = (LOGS / item["raw_log_file"]).read_bytes()
            self.assertEqual(item["raw_log_sha256"], digest(raw))
            text = raw.decode("utf-8")
            check_log_input(text, item["source_mesh_sha256"], profile)
            if key in PROBES:
                self.assertEqual(item["exit_code"], 0)
                self.assertEqual(item["warnings"], log_issues(text))
                self.assertGreater(item["print_time_from_engine_log_seconds"], 0)
                if profile == "standard":
                    self.assertIn("approximate_weld_sensitivity", item)
            else:
                self.assertNotEqual(item["exit_code"], 0)
                self.assertEqual(item["status"], "failed")
                self.assertFalse(item["estimates_available"])
                self.assertIn("RuntimeError:", item["failure"])
                self.assertEqual(item["warnings_before_failure"], log_issues(text))
        for label in ("led_body", "holder_body"):
            item = report["probes"][f"{label}_fine_no_support"]
            self.assertEqual(item["status"], "completed_with_engine_error")
            self.assertTrue(any(line.startswith("[error]") for line in item["warnings"]))
            item = report["probes"][f"{label}_04"]
            regions = item["regions"]
            self.assertEqual([{k: r[k] for k in ("name", "bounds", "layers")} for r in regions], REGIONS[f"{label}_04"])
            for region in regions[:2]:
                first, last = region["layers"]
                self.assertEqual(set(map(int, region["model_segments_by_layer"])), set(range(first, last+1)))
            for region in regions[2:]:
                self.assertEqual(region["model_segments_by_layer"], {})
        lid_regions = report["probes"]["lid_04"]["regions"]
        self.assertEqual([{k: r[k] for k in ("name", "bounds", "layers")} for r in lid_regions], REGIONS["lid_04"])
        self.assertEqual(set(lid_regions[0]["model_segments_by_layer"]), set(map(str, range(4))))
        self.assertEqual(set(lid_regions[1]["model_segments_by_layer"]), set(map(str, range(7))))
        for key in ("body_04", "button_body_04", "holder_body_04"):
            self.assertEqual(report["probes"][key]["status"], "completed_with_warning")
        # Segment/window hits do not establish continuous deposited clips or
        # that a complete, legible engraving is actually printed.


if __name__ == "__main__":
    unittest.main()
