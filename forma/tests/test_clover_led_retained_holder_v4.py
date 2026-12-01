"""Virtual V4 geometry, assembly-path, print-plate and diagnostic checks.

These checks do not establish real part dimensions, snap forces or strain,
wire/battery safety, printability, click, retention, fatigue or compliance.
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
from forma.geometry import export_stl  # noqa: E402
from forma.run import build  # noqa: E402
from make_clover_led_retained_holder_v4 import (  # noqa: E402
    ASSEMBLY, V3, PLATE, BUTTON, SLIDER_TEST, HOLDER_TEST, THREAD, KEYS,
    OUTLINE_SCALE, SLIDER_Y, assembly_content, plate_content, button_content,
    slider_content, holder_content, thread_content,
)
from export_clover_led_retained_holder_v4 import (  # noqa: E402
    LAYOUTS, PROBE_OBJECTS, PRINT, BUTTON_3MF, SLIDER_3MF, HOLDER_3MF, THREAD_3MF,
    PRINT_NAMES, BUTTON_NAMES, SLIDER_NAMES, HOLDER_NAMES, THREAD_NAMES,
)
from export_clover_led_threaded_prototype import CORE  # noqa: E402
from collect_clover_led_threaded_diagnostics import canonical_stl_sha  # noqa: E402
from collect_clover_led_inset_clicker_diagnostics import log_issues, check_log_input  # noqa: E402
from collect_clover_led_retained_holder_v4_diagnostics import PROBES, FAILURES, SOURCES  # noqa: E402

REPORT = ROOT / "docs" / "clover_45_v4_cura_diagnostics.json"
LOGS = ROOT / "docs" / "clover_45_v4_cura_logs"
DIRECTIONS = {d: (p, angle) for d, p, angle, _ in KEYS}
CAPS = {f"лист_{d}" for d in DIRECTIONS}
SPRINGS = {f"пружина_{d}" for d in DIRECTIONS}
MOCK = {"макет_LED", "макет_отсека", "макет_батареи", "макет_крышечки",
        "макет_штатного_рычага", "плюс_отсека", "минус_отсека", "анод_LED",
        "катод_LED", "макет_резистора"}
EXTRA = {"планка_держателя", "винт_креп_левый", "винт_креп_правый"}
VISIBLE = CAPS | SPRINGS | MOCK | EXTRA | {"корпус_клевера", "крышка_клевера", "ползунок",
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
    """Edge-connected face components without optional graph engines."""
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


def bend_latch(m, sign, amount):
    """Artificial shape for collision sampling; NOT an elastic solution."""
    def warp(points):
        p = points.copy()
        t = np.clip((p[:, 2] + 13.6) / 2.5, 0, 1)
        p[:, 1] += sign * amount * t*t*(3-t)/2
        return p
    return m.refine(2).warp_batch(warp)


class RetainedHolderV4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = ASSEMBLY.read_text(encoding="utf-8")
        cls.result = built(cls.text)
        cls.scene, cls.s = cls.result.scene, solids(cls.result)
        cls.old = built(V3.read_text(encoding="utf-8"))
        cls.layout_results = {path: built(path.read_text(encoding="utf-8"))
                              for path in (PLATE, BUTTON, SLIDER_TEST, HOLDER_TEST, THREAD)}
        cls.layouts = {path: solids(r) for path, r in cls.layout_results.items()}

    def obj(self, name):
        return self.scene.objects[name].manifold

    def oldobj(self, name):
        return self.old.scene.objects[name].manifold

    def test_reproducible_sources_separate_solids_and_small_footprint_reduction(self):
        self.assertEqual(self.text, assembly_content(V3.read_text(encoding="utf-8")))
        self.assertEqual(PLATE.read_text(encoding="utf-8"), plate_content(self.text))
        self.assertEqual(BUTTON.read_text(encoding="utf-8"), button_content(self.text))
        self.assertEqual(SLIDER_TEST.read_text(encoding="utf-8"), slider_content(self.text))
        self.assertEqual(HOLDER_TEST.read_text(encoding="utf-8"), holder_content(self.text))
        self.assertEqual(THREAD.read_text(encoding="utf-8"), thread_content())
        self.assertEqual(set(self.s), VISIBLE)
        self.assertEqual(len(self.s), 26)
        for name, part in self.s.items():
            with self.subTest(name=name):
                self.assertEqual(part.status(), mf.Error.NoError)
                self.assertEqual(len(part.decompose()), 1)
                self.assertGreater(part.volume(), 0)
        np.testing.assert_allclose(self.s["корпус_клевера"].bounding_box(),
                                   [-22.3875, -22.3875, -12.9, 22.3875, 30, 4.2], atol=1e-5)
        new_area = self.obj("заготовка_корпуса").slice(3.5).area()
        old_area = self.oldobj("заготовка_корпуса").slice(3.5).area()
        self.assertAlmostEqual(new_area / old_area, OUTLINE_SCALE**2, delta=1e-5)
        # Selected front section only: not a global minimum wall or strength.
        opening = self.obj("карман_сердца_мест").slice(4.19)
        face = self.obj("заготовка_корпуса").slice(4.19)
        self.assertLess((opening.offset(.73, mf.JoinType.Round, 2, 64)-face).area(), 1e-5)
        self.assertGreater((opening.offset(.76, mf.JoinType.Round, 2, 64)-face).area(), .001)

    def test_hearts_still_unclipped_symmetric_and_mechanics_concealed(self):
        heart = self.obj("сердце_низ").slice(4.1)
        opening = self.obj("карман_сердца_мест").slice(4.1)
        self.assertLess(cs_difference(heart, heart.mirror([1, 0])), 1e-6)
        self.assertLess((heart.offset(.295, mf.JoinType.Round, 2, 64)-opening).area(), 1e-6)
        for name in ("ход_пружины_мест", "гнездо_корня_мест", "ход_фиксатора_мест", "полки_мест",
                     "направляющая_л", "зацеп_гнездо_л", "направляющая_п", "зацеп_гнездо_п", "ход_щелчка"):
            self.assertLess((self.obj(name).project()-heart).area(), 1e-6, name)
        self.assertLess((self.s["лист_верх"].project()-heart).area(), 1e-6)
        for x in np.linspace(0, 1.9, 20):
            self.assertLess((self.s["пружина_верх"].translate([float(x), 0, 0]).project()-heart).area(), 1e-6)
        face = self.obj("заготовка_корпуса").slice(4.15)
        removed = face-self.s["корпус_клевера"].slice(4.15)
        expected = self.obj("LED_сквозное").slice(4.15)
        for d, (_, angle) in DIRECTIONS.items():
            expected += self.obj(f"рез_кнопка_{d}").slice(4.15)
            self.assertLess(symmetric_difference(self.s[f"лист_{d}"], self.oldobj(f"лист_{d}")), 1e-6)
            self.assertLess(symmetric_difference(self.s[f"пружина_{d}"], self.oldobj(f"пружина_{d}")), 1e-6)
        self.assertLess(cs_difference(removed, expected), 1e-5)

    def test_button_sampled_motion_and_spring_installation(self):
        body = self.s["корпус_клевера"]
        cap, spring = self.s["лист_верх"], self.s["пружина_верх"]
        for d, (_, angle) in DIRECTIONS.items():
            ridge, leaf = self.obj(f"гребень_{d}"), self.s[f"лист_{d}"]
            for press in np.linspace(0, 1, 21):
                collision = leaf.translate([0, 0, -float(press)]) ^ body
                self.assertLess(abs((collision-ridge).volume()), 1e-6, (d, press))
            self.assertGreater(overlap(leaf.translate([0, 0, -1.06]), body), .5)
            for z in np.linspace(0, 5, 11):
                inserted = spring.translate([1.9, 0, float(z)]).rotate([0, 0, angle])
                self.assertLess(overlap(inserted, body), 1e-6, (d, z))
            for x in np.linspace(0, 1.9, 20):
                shifted = spring.translate([float(x), 0, 0]).rotate([0, 0, angle])
                self.assertLess(overlap(shifted, body), 1e-6, (d, x))
        self.assertGreater(overlap(spring.translate([0, 0, .2]), body), .1)
        self.assertGreater(overlap(spring.translate([.55, 0, 0]), cap), .03)
        for value in (.25, .5, .75, 1):
            moved = solids(built(self.text, press_top=value))
            self.assertLess(overlap(moved["пружина_верх"], body), 1e-6)
            self.assertLess(overlap(moved["пружина_верх"], moved["лист_верх"]), 1e-6)
            for d in ("право", "низ", "лево"):
                self.assertLess(symmetric_difference(moved[f"лист_{d}"], self.s[f"лист_{d}"]), 1e-6)
        # Illustrate a 0.18-mm end deflection of the three cap legs while
        # inserting. This is only a selected clearance path, not a stress or
        # fatigue calculation, nor a physical assembly result.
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
            self.assertLess(overlap(flex.translate([0, 0, float(z)]), body), 1e-6, z)
            self.assertLess(overlap(flex.translate([0, 0, float(z)]), spring), 1e-6, z)
        # Numerical poses do not model real clip flex, actual click or return.

    def test_only_tiny_nominal_wire_terminal_contacts_at_rest(self):
        intended = {frozenset(("макет_LED", "катод_LED")), frozenset(("плюс_отсека", "макет_резистора")),
                    frozenset(("минус_отсека", "катод_LED"))}
        for (na, a), (nb, b) in combinations(self.s.items(), 2):
            with self.subTest(a=na, b=nb):
                self.assertLess(overlap(a, b), .001 if frozenset((na, nb)) in intended else 1e-6)

    def test_true_void_reduction_wire_grooves_and_mock_clearance(self):
        chamber, old_chamber = self.obj("камера"), self.oldobj("камера")
        self.assertAlmostEqual(chamber.volume() / old_chamber.volume(), .318173878, delta=1e-6)
        # V3's overlapping lightening cut used to preserve the big void even
        # if the named chamber alone was shrunk. Check actual material, not
        # merely the size of the new cutter. Exclude holder, front channel and
        # lid seat, whose placement is different in the two versions.
        common = old_chamber-self.obj("D_вырез")-self.obj("лицевой_канал")-self.obj("гнездо_крышки")
        old_air = (common-self.oldobj("корпус_клевера")).volume()
        new_air = (common-self.s["корпус_клевера"]).volume()
        self.assertGreater(old_air, 300)
        self.assertLess(new_air/old_air, .48)
        self.assertGreater(new_air/old_air, .45)
        for side, x in (("плюс", -4.2), ("минус", 4.2)):
            wire, channel = self.s[f"{side}_отсека"], self.obj(f"провод_канал_{side}")
            body = self.s["корпус_клевера"]
            np.testing.assert_allclose(np.subtract(channel.bounding_box()[3:], channel.bounding_box()[:3]),
                                       [1.8, 3.2, 8.6], atol=1e-5)
            self.assertLess(overlap(wire, body), 1e-6)
            self.assertGreater(wire.min_gap(body, 1), .34)
            self.assertLess(overlap(channel, body), 1e-6)
            # A nominal 0.7-mm cylinder can enter the centre of the groove
            # straight from the back; this is not a real wiring instruction.
            rear_path = mf.Manifold.cylinder(10.2, .35, circular_segments=32).translate([x, 14, -13])
            self.assertLess(overlap(rear_path, body), 1e-6)
            self.assertGreater(rear_path.min_gap(body, 1), .30)
            for z in np.linspace(-12, 0, 25):
                self.assertLess(overlap(wire.translate([0, 0, float(z)]), body), 1e-6, (side, z))
        self.assertGreater(self.obj("рез_кнопка_низ").min_gap(self.obj("D_вырез"), 3), .85)
        self.assertGreater(self.obj("рез_кнопка_верх").min_gap(chamber, 3), 1.9)
        # These are ideal CAD wires and selected distances, not real bend radii.

    def test_slider_entire_translation_hull_clear_of_mock_holder_and_stops(self):
        slider, lid = self.s["ползунок"], self.s["крышка_клевера"]
        handle, hole = self.obj("ручка_болванка").slice(-13), self.obj("щель").slice(-12.5)
        track = self.obj("дорожка").slice(-12.7)
        np.testing.assert_allclose(np.subtract(hole.bounds()[2:], hole.bounds()[:2]), [6.15, 3.5], atol=1e-5)
        # Convex hull of the two endpoints contains every intermediate
        # translation of every slider point: conservative continuous-path proof
        # against the NOMINAL holder, not a proof of real switch geometry.
        swept_bound = mf.Manifold.batch_hull([slider.translate([-.6, 0, 0]), slider.translate([.6, 0, 0])])
        self.assertLess(overlap(swept_bound, self.s["макет_отсека"]), 1e-6)
        self.assertGreater(swept_bound.min_gap(self.s["макет_отсека"], 2), .39)
        lever = self.s["макет_штатного_рычага"]
        for x in np.linspace(-.6, .6, 31):
            moving = slider.translate([float(x), 0, 0])
            self.assertGreater(moving.min_gap(self.s["макет_отсека"], 2), .96)
            self.assertLess(overlap(moving, lid), 1e-6, x)
            self.assertLess(overlap(moving, self.s["корпус_клевера"]), 1e-6, x)
            self.assertLess(overlap(moving, lever.translate([float(x)*5/6, 0, 0])), 1e-6, x)
            expanded = handle.translate([float(x), 0]).offset(.245, mf.JoinType.Round, 2, 64)
            self.assertLess((expanded-track).area(), 1e-5, x)
            self.assertLess((hole-handle.translate([float(x), 0])).area(), 1e-5, x)
        for x in (-.7, .7):
            self.assertGreater(overlap(slider.translate([x, 0, 0]), lid), .05)

    def test_direct_snap_insertion_and_retention_geometric_samples_only(self):
        lid, slider = self.s["крышка_клевера"], self.s["ползунок"]
        left, right = self.obj("лапка_л"), self.obj("лапка_п")
        base = self.obj("ручка_очищ") + self.obj("вилка")
        # Rigid insertion/pull-out collides at the shoulders. This is a snap,
        # not a hidden clearance path: at least the barbs must deform.
        self.assertGreater(overlap(slider.translate([0, 0, -1]), lid), .09)
        self.assertGreater(overlap(slider.translate([0, 0, -.3]), lid), .04)
        bent_l, bent_r = bend_latch(left, 1, .3), bend_latch(right, -1, .3)
        for leaf in (bent_l, bent_r):
            self.assertEqual(leaf.status(), mf.Error.NoError)
            # Contact with the handle is permitted ONLY at the anchored root.
            anchor = mf.Manifold.cube([20, 20, .12]).translate([-10, SLIDER_Y-10, -13.71])
            self.assertLess(abs(((leaf ^ base)-anchor).volume()), 1e-6)
        bent = base + bent_l + bent_r
        self.assertEqual(len(bent.decompose()), 1)
        for z in np.linspace(-5, 0, 51):
            self.assertLess(overlap(bent.translate([0, 0, float(z)]), lid), 1e-6, z)
        for amount in np.linspace(0, .3, 7):
            released = base + bend_latch(left, 1, float(amount)) + bend_latch(right, -1, float(amount))
            self.assertLess(overlap(released, lid), 1e-6, amount)
        # Artificial bending is NOT FEA; force, fracture and retention untested.

    def test_holder_inserts_and_bar_retains_without_lid_in_rigid_model(self):
        body, holder = self.s["корпус_клевера"], self.s["макет_отсека"]
        bar, cover = self.s["планка_держателя"], self.s["макет_крышечки"]
        self.assertLess((holder-self.obj("D_вырез")).volume(), 1e-6)
        self.assertGreater(body.min_gap(holder, 1), .249)
        self.assertAlmostEqual(bar.min_gap(holder, 1), .05, delta=1e-5)
        self.assertGreater(bar.min_gap(cover, 2), .79)
        self.assertGreater(bar.min_gap(self.s["крышка_клевера"], 2), .15)
        for dz in np.linspace(-12, 0, 25):
            self.assertLess(overlap(holder.translate([0, 0, float(dz)]), body), 1e-6)
        self.assertGreater(overlap(holder.translate([0, 0, -.06]), bar), .5)
        self.assertLess(overlap(holder.translate([0, 0, -.04]), bar), 1e-6)
        # Lid and slider can be removed without moving bar, its screws, or the
        # holder. Retainer screws are separate from the two lid screws.
        obstacles = (body, bar, self.s["винт_креп_левый"], self.s["винт_креп_правый"],
                     holder, self.s["макет_штатного_рычага"])
        for dz in np.linspace(0, -10, 21):
            for part in (self.s["крышка_клевера"], self.s["ползунок"]):
                for obstacle in obstacles:
                    self.assertLess(overlap(part.translate([0, 0, float(dz)]), obstacle), 1e-6, dz)
        # The illustrative holder's own cover is not trapped by the bar.
        for dz in np.linspace(0, -8, 17):
            for obstacle in (body, bar, self.s["винт_креп_левый"], self.s["винт_креп_правый"], holder):
                self.assertLess(overlap(cover.translate([0, 0, float(dz)]), obstacle), 1e-6, dz)
        exploded = solids(built(self.text, explode=14))
        for name in ("планка_держателя", "винт_креп_левый", "винт_креп_правый", "макет_отсека"):
            self.assertLess(symmetric_difference(exploded[name], self.s[name]), 1e-6, name)
        for name in ("крышка_клевера", "ползунок"):
            self.assertLess(symmetric_difference(exploded[name], self.s[name].translate([0, 0, -14])), 1e-6, name)
        # The test block is an exact rectangular slice of the nominal housing,
        # not a complete or safe battery holder.
        dummy = self.layout_results[HOLDER_TEST].scene.objects["имитация_отсека"].manifold
        self.assertLess((dummy-holder).volume(), 1e-6)

    def test_all_four_screws_have_matched_thread_and_sampled_paths(self):
        for gap in (.15, .20, .25):
            result = built(self.text, thread_gap=gap)
            obj = lambda n: result.scene.objects[n].manifold
            self.assertLess(symmetric_difference(obj("резьба_креп_резец"), obj("резьба_внутр_резец")), 1e-6)
            for side, x, y, kind, plate in (("левый", -15.6, 0, "", "крышка_клевера"),
                                          ("правый", 15.6, 0, "", "крышка_клевера"),
                                          ("левый", -14.9, 9, "креп_", "планка_держателя"),
                                          ("правый", 14.9, 9, "креп_", "планка_держателя")):
                screw = obj(f"винт_{kind}{side}")
                self.assertGreater(screw.min_gap(obj(plate), 1), .13)
                for dz in np.linspace(-3.2, 0, 9):
                    q = screw.translate([-x, -y, 0]).rotate([0, 0, 450*float(dz)]).translate([x, y, float(dz)])
                    self.assertLess(overlap(q, obj("корпус_клевера")), 1e-6, (gap, side, kind, dz))
                    self.assertLess(overlap(q, obj(plate)), 1e-6, (gap, side, kind, dz))
        # These are nominal custom P3 x 0.8, not certified M3 or physical tests.

    def test_lug_rounding_and_recessed_trefoil_with_stalk(self):
        ring, body = self.obj("кольцо_ушка"), self.s["корпус_клевера"]
        np.testing.assert_allclose(ring.bounding_box(), [-5, 20, -5.95, 5, 30, -2.75], atol=1e-5)
        self.assertGreater(ring.slice(-4.35).area(), ring.slice(-5.94).area()+3)
        # The lathe is faceted, so vertex radius alone is not the usable hole.
        # A 5-mm diameter, 192-sided gauge must pass across the full thickness.
        hole = mf.Manifold.cylinder(4, 2.5, circular_segments=192).translate([0, 25, -6.3])
        self.assertLess(overlap(hole, body), 1e-6)
        self.assertGreater(hole.min_gap(body, .1), .005)
        mark = self.obj("клеймо")
        b = mark.bounding_box()
        self.assertLess(b[1], -9.5)  # a visible stalk, not just three disconnected hearts
        self.assertGreater(b[4], 3.9)
        self.assertAlmostEqual(b[5], -12.35, delta=1e-6)
        self.assertEqual(mark.slice(-12.6).num_contour(), 1)
        # Leaves must form a broad continuous centre, not hairline tip joins.
        center = mf.CrossSection.square([1.5, 1.5]).translate([-.75, -2.75])
        self.assertLess((center-mark.slice(-12.6)).area(), 1e-6)
        blank = self.obj("крышка_заг").slice(-12.6)
        lid = self.s["крышка_клевера"].slice(-12.6)
        mark_section = mark.slice(-12.6)
        self.assertLess((mark_section-(blank-lid)).area(), 1e-5)
        # Immediately behind the engraving there is a continuous 0.7-mm
        # selected core, and the engraving is not a through-hole.
        interior = mark.slice(-12.6).extrude(.7).translate([0, 0, -12.3])
        self.assertLess((interior-self.s["крышка_клевера"]).volume(), 1e-5)
        self.assertGreater(mark.min_gap(self.obj("щель"), 20), 8)

    def test_separate_layouts_on_bed_and_exact_coupons(self):
        for path, names in ((PLATE, PRINT_NAMES), (BUTTON, BUTTON_NAMES), (SLIDER_TEST, SLIDER_NAMES),
                            (HOLDER_TEST, HOLDER_NAMES), (THREAD, THREAD_NAMES)):
            parts = self.layouts[path]
            self.assertEqual(set(parts), set(names))
            for name, part in parts.items():
                with self.subTest(layout=path.name, part=name):
                    self.assertEqual(part.status(), mf.Error.NoError)
                    self.assertEqual(len(part.decompose()), 1)
                    self.assertAlmostEqual(part.bounding_box()[2], 0, delta=1e-6)
            for (na, a), (nb, b) in combinations(parts.items(), 2):
                self.assertLess(overlap(a, b), 1e-6, (path.name, na, nb))
        mask = mf.Manifold.cube([20, 8, 2.4], True).translate([0, SLIDER_Y, -11.8])
        expected = (self.s["крышка_клевера"] ^ mask).rotate([180, 0, 0]).translate([12, 21.4, -11.3])
        self.assertLess(symmetric_difference(self.layouts[SLIDER_TEST]["на_столе_фрагмент_щели"], expected), 1e-5)
        self.assertLess(symmetric_difference(self.layouts[PLATE]["на_столе_крышка"],
                                              self.s["крышка_клевера"].rotate([180, 0, 0]).translate([78, 32, -11.3])), 1e-5)
        self.assertLess(symmetric_difference(self.layouts[SLIDER_TEST]["на_столе_пробный_ползунок"],
                                              self.s["ползунок"].translate([34, -9.4, 14.1])), 1e-6)

    def test_3mf_files_are_separate_closed_oriented_parts(self):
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
                    self.assertAlmostEqual(abs(obj.volume), source[original].volume(), delta=.01)
                    np.testing.assert_allclose(obj.bounds.flatten(), source[original].bounding_box(), atol=1e-5)

    def test_fit_selected_gap_exports_separate_variant_without_overwriting_default(self):
        before = {p: digest(p.read_bytes()) for p in (PRINT, HOLDER_3MF)}
        with tempfile.TemporaryDirectory() as folder:
            cmd = [sys.executable, str(ROOT / "tools" / "export_clover_led_retained_holder_v4.py"),
                   "--variant-gap", "0.15", "--variant-dir", folder]
            subprocess.run(cmd, cwd=ROOT.parent, check=True, capture_output=True, text=True)
            for original, source, names, body_name in (
                (PRINT, PLATE, PRINT_NAMES, "на_столе_корпус"),
                (HOLDER_3MF, HOLDER_TEST, HOLDER_NAMES, "на_столе_фрагмент_отсека"),
            ):
                variant = Path(folder) / f"{original.stem}_GAP_015.3mf"
                self.assertTrue(variant.exists())
                expected = solids(built(source.read_text(encoding="utf-8"), thread_gap=.15))[body_name]
                self.assertGreater(abs(expected.volume()-self.layouts[source][body_name].volume()), .01)
                with zipfile.ZipFile(variant) as archive:
                    model = ET.fromstring(archive.read("3D/3dmodel.model"))
                    self.assertIn("0.15 MM", " ".join(node.text or "" for node in model.findall(f"{{{CORE}}}metadata")))
                    resources = model.find(f"{{{CORE}}}resources")
                    meshes = {n.get("name"): n for n in resources.findall(f"{{{CORE}}}object")
                              if n.find(f"{{{CORE}}}mesh") is not None}
                    self.assertEqual(set(meshes), set(names.values()))
                    mesh = meshes[names[body_name]].find(f"{{{CORE}}}mesh")
                    verts = [[float(v.get(c)) for c in "xyz"] for v in mesh.find(f"{{{CORE}}}vertices")]
                    faces = [[int(t.get(f"v{i}")) for i in (1, 2, 3)] for t in mesh.find(f"{{{CORE}}}triangles")]
                    result = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
                    self.assertTrue(result.is_watertight)
                    self.assertAlmostEqual(abs(result.volume), expected.volume(), delta=.01)
        self.assertEqual(before, {p: digest(p.read_bytes()) for p in before})
        # A non-standard gap without an explicit variant destination is an error.
        invalid = subprocess.run(cmd[:4], cwd=ROOT.parent, capture_output=True, text=True)
        self.assertNotEqual(invalid.returncode, 0)

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF readback")
    def test_independent_lib3mf_readback(self):
        for path, count in ((PRINT, 16), (BUTTON_3MF, 3), (SLIDER_3MF, 2), (HOLDER_3MF, 5), (THREAD_3MF, 6)):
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

    def test_diagnostic_report_tied_to_current_geometry_including_failures(self):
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
                self.assertEqual(item["warnings"], log_issues(text))
                self.assertGreater(item["print_time_from_engine_log_seconds"], 0)
            else:
                self.assertEqual(item["status"], "failed")
                self.assertFalse(item["estimates_available"])
                self.assertIn("RuntimeError:", item["failure"])
                self.assertEqual(item["warnings_before_failure"], log_issues(text))
        self.assertTrue(report["probes"]["body_04"]["warnings"])
        self.assertTrue(report["probes"]["button_body_04"]["warnings"])
        self.assertEqual(report["probes"]["slider_04"]["warnings"], [])
        self.assertEqual(report["probes"]["slider_04"]["approximate_weld_sensitivity"]["edges_with_more_than_two_faces"], 0)
        # Warnings, failures and support counts do not certify a print.


if __name__ == "__main__":
    unittest.main()
