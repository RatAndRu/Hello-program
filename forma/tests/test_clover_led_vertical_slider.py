"""Nominal geometry checks for the vertical-slider *concept*.

The holder, switch, wiring and hardware have not been physically measured.
Passing these tests does not establish real fit, safe battery containment,
strength, switching force, water resistance, printability or compliance.
"""
from itertools import combinations, product
from pathlib import Path
import hashlib
import json
import re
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
from forma.geometry import _glb_read, export_3mf  # noqa: E402
from forma.run import build  # noqa: E402
from make_clover_led_vertical_slider_layout import layout_content  # noqa: E402

SCENE = ROOT / "examples" / "clover_keychain_led_vertical_slider_concept.forma"
OLD_SCENE = ROOT / "examples" / "clover_keychain_led_slider_concept.forma"
LAYOUT = ROOT / "examples" / "clover_keychain_led_vertical_slider_layout.forma"
PROBE = ROOT / "docs" / "clover_vertical_slider_cura_probe.json"
PREVIEWS = {
    "assembled": ROOT / "examples" / "clover_vertical_ASSEMBLED_PREVIEW_NOT_FOR_PRINT.3mf",
    "exploded": ROOT / "examples" / "clover_vertical_EXPLODED_PREVIEW_NOT_FOR_PRINT.3mf",
}
CORE = {"c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
LEAVES = {f"лист_{d}" for d in ("верх", "право", "низ", "лево")}
FASTENERS = {"винт_левый", "винт_правый", "макет_винта_ручки"}
INSERTS = {"втулка_левый", "втулка_правый"}
COVER = {"крышка_клевера", "вилка_рычажка", "наружный_рычажок", *FASTENERS}
HOLDER = {"макет_отсека", "макет_батареи", "макет_крышечки", "макет_штатного_рычага"}
WIRES = {"плюс_отсека", "минус_отсека", "анод_LED", "катод_LED"}
ASSEMBLY = LEAVES | COVER | INSERTS | HOLDER | WIRES | {"корпус_клевера", "макет_LED", "макет_резистора"}


def built(script, **overrides):
    result = build(script, overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def volume(a, b):
    return abs((a ^ b).volume())


def difference_volume(a, b):
    return abs((a - b).volume()) + abs((b - a).volume())


def signed_area(p):
    return float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1)) / 2)


def largest_polygon(section):
    points = max(section.to_polygons(), key=lambda p: abs(signed_area(p)))
    if signed_area(points) < 0:
        points = points[::-1].copy()
    return mf.CrossSection([points])


def section_difference(a, b):
    return abs((a - b).area()) + abs((b - a).area())


def expanded_outside(inner, outer, distance):
    return abs((inner.offset(distance, mf.JoinType.Round, 2, 96) - outer).area())


def sweep_points(script, name):
    match = re.search(rf"^{name} = sweep path=(\[.*?\]) radius=([0-9.]+)", script, re.M)
    if match is None:
        raise AssertionError(f"Missing wire: {name}")
    return np.asarray(json.loads(match.group(1)), dtype=float), float(match.group(2))


def minimum_radius(points):
    a, b = points[1:-1] - points[:-2], points[2:] - points[1:-1]
    c = points[2:] - points[:-2]
    denominator = np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) * np.linalg.norm(c, axis=1)
    valid = denominator > 1e-10
    curvature = 2 * np.linalg.norm(np.cross(a[valid], b[valid]), axis=1) / denominator[valid]
    return 1 / curvature.max()


class VerticalSliderCloverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCENE.read_text(encoding="utf-8")
        cls.builds = {p: built(cls.script, slider_pos=p, explode=0) for p in (-0.6, 0.0, 0.6)}
        cls.objects = {p: {o.name: o for o in b.visible_solids()} for p, b in cls.builds.items()}
        cls.solids = {p: {name: obj.manifold for name, obj in objs.items()}
                      for p, objs in cls.objects.items()}
        cls.exploded = built(cls.script, slider_pos=-0.6, explode=14)
        cls.old = built(OLD_SCENE.read_text(encoding="utf-8"))
        cls.layout_script = LAYOUT.read_text(encoding="utf-8")
        cls.layouts = [built(cls.layout_script, slider_pos=p, explode=e)
                       for p, e in ((-0.6, 0), (0.6, 0), (-0.6, 14))]
        cls.layout = {o.name: o.manifold for o in cls.layouts[0].visible_solids()}
        cls.outline = largest_polygon(cls.solids[0.0]["крышка_клевера"].slice(-12.3))

    def test_every_pose_is_a_connected_visual_assembly(self):
        self.assertEqual(len(ASSEMBLY), 23)
        for p, solids in self.solids.items():
            self.assertEqual(solids.keys(), ASSEMBLY)
            for name, part in solids.items():
                with self.subTest(position=p, solid=name):
                    self.assertEqual(part.status(), mf.Error.NoError)
                    self.assertEqual(len(part.decompose()), 1)
                    self.assertGreater(part.volume(), 0)
        self.assertNotIn("макет_платы", ASSEMBLY)
        self.assertNotIn("кнопка", ASSEMBLY)

    def test_symmetric_smaller_flower_and_centered_lug(self):
        np.testing.assert_allclose(self.outline.bounds(), [-25, -25, 25, 25], atol=1e-5)
        self.assertAlmostEqual(self.outline.area(), 1913.339, delta=0.04)
        for angle in (90, 180, 270):
            self.assertLess(section_difference(self.outline, self.outline.rotate(angle)), 1e-5)
        top = self.solids[0.0]["лист_верх"].slice(2.5)
        for i, direction in enumerate(("верх", "лево", "низ", "право")):
            leaf = self.solids[0.0][f"лист_{direction}"].slice(2.5)
            self.assertLess(section_difference(top.rotate(90 * i), leaf), 1e-4)
        body = self.solids[0.0]["корпус_клевера"]
        self.assertLess(difference_volume(body, body.mirror([1, 0, 0])), 1e-5)
        hole = self.builds[0.0].scene.objects["отверстие_ушка"].manifold.bounding_box()
        np.testing.assert_allclose(hole, [-2.5, 25.5, -1, 2.5, 30.5, 3.2], atol=1e-5)
        for names, expected in ((["корпус_клевера", "крышка_клевера"], [50, 58, 16.3]),
                                (["корпус_клевера", "крышка_клевера", "наружный_рычажок"], [50, 58, 17.9]),
                                (list(self.solids[0.0]), [50, 58, 24.4])):
            boxes = [self.solids[0.0][n].bounding_box() for n in names]
            size = [max(b[i + 3] for b in boxes) - min(b[i] for b in boxes) for i in range(3)]
            np.testing.assert_allclose(size, expected, atol=0.01)
        old_lid = next(o.manifold for o in self.old.visible_solids() if o.name == "крышка_клевера")
        old_outline = largest_polygon(old_lid.slice(-12.3))
        self.assertAlmostEqual(old_outline.area(), 2486.642, delta=0.04)
        self.assertAlmostEqual((1 - self.outline.area() / old_outline.area()) * 100, 23.05, delta=0.1)
        center_strip = self.outline ^ mf.CrossSection.square([0.0001, 100], True)
        upper = center_strip.bounds()[3] - self.solids[0.0]["плюс_отсека"].bounding_box()[4]
        lower = self.solids[0.0]["макет_отсека"].bounding_box()[1] - center_strip.bounds()[1]
        self.assertAlmostEqual(upper, 2.46, delta=0.02)
        self.assertAlmostEqual(lower, 2.51, delta=0.02)
        # These projected margins are not a 3D wall-thickness calculation.

    def test_measured_cross_sections_are_not_a_global_wall_guarantee(self):
        # At Z=-8, compare actual *body* cavity contours with the outer outline;
        # offset tests bracket the selected planar nearest distances. This is not
        # the minimum wall of the complete three-dimensional printed assembly.
        old = {o.name: o.manifold for o in self.old.visible_solids()}
        outer_old = largest_polygon(old["крышка_клевера"].slice(-12.3))
        old_void = largest_polygon(outer_old - old["корпус_клевера"].slice(-8))
        new_void = largest_polygon(self.outline - self.solids[0.0]["корпус_клевера"].slice(-8))
        for inner, outer, below, above in ((old_void, outer_old, 3.34, 3.36),
                                          (new_void, self.outline, 2.20, 2.22)):
            self.assertLess(expanded_outside(inner, outer, below), 1e-6)
            self.assertGreater(expanded_outside(inner, outer, above), 0.0005)
        # Installed insert's Ø3.6 outer envelope, compared with the exterior.
        insert_disc = largest_polygon(self.solids[0.0]["втулка_левый"].slice(-10))
        self.assertLess(expanded_outside(insert_disc, self.outline, 1.70), 1e-6)
        self.assertGreater(expanded_outside(insert_disc, self.outline, 1.72), 0.0005)
        old_chamber = self.old.scene.objects["камера_местная"].manifold
        new_chamber = self.builds[0.0].scene.objects["камера_местная"].manifold
        self.assertAlmostEqual(old_chamber.bounding_box()[3] - old_chamber.bounding_box()[0], 16)
        self.assertAlmostEqual(new_chamber.bounding_box()[3] - new_chamber.bounding_box()[0], 13.6)
        self.assertLess(new_chamber.volume(), old_chamber.volume() * 0.75)

    def test_only_two_lid_screws_full_length_and_insert_sizes(self):
        s = self.solids[0.0]
        scene = self.builds[0.0].scene
        for side, x in (("левый", -19.3), ("правый", 19.3)):
            screw, insert = s[f"винт_{side}"], s[f"втулка_{side}"]
            np.testing.assert_allclose(screw.bounding_box(), [x-1.9, -1.9, -13.2, x+1.9, 1.9, -7.2], atol=1e-5)
            np.testing.assert_allclose(insert.bounding_box(), [x-1.8, -1.8, -11.3, x+1.8, 1.8, -8.3], atol=1e-5)
            self.assertAlmostEqual(screw.bounding_box()[5] - screw.bounding_box()[2], 6)
            # The pre-insertion hole is Ø3.2, 5 mm deep into the body. The
            # smooth major-diameter screw and the insert are not helical CAD.
            name = "гнездо_втулки_лев" if x < 0 else "гнездо_втулки_прав"
            bore = scene.objects[name].manifold.bounding_box()
            np.testing.assert_allclose(bore, [x-1.6, -1.6, -11.4, x+1.6, 1.6, -6.3], atol=1e-5)
            self.assertAlmostEqual(bore[5] - (-11.3), 5.0)
            self.assertAlmostEqual(bore[5] - screw.bounding_box()[5], 0.9)
            self.assertLess(volume(screw, s["корпус_клевера"]), 1e-6)
            self.assertLess(volume(screw, insert), 1e-6)
            for dz in (-6, -3, -1, -0.2, 0):
                withdrawn = screw.translate([0, 0, dz])
                for obstacle in (s["крышка_клевера"], s["корпус_клевера"], insert):
                    self.assertLess(volume(withdrawn, obstacle), 1e-6)
            self.assertGreater(volume(screw.translate([0, 0, 0.01]), s["крышка_клевера"]), 0.05)
            # Ø3.6 insert is shown in the Ø3.2 *pre-heat* hole; the resulting
            # overlap represents displaced material, not a clearance claim.
            self.assertAlmostEqual(volume(insert, s["корпус_клевера"]), 6.717, delta=0.01)
        self.assertFalse({"шляпка1", "шляпка2", "шляпка3", "шляпка4"} & s.keys())
        for name in ("отв_крышки_лев", "отв_крышки_прав"):
            box = scene.objects[name].manifold.bounding_box()
            self.assertAlmostEqual(box[3] - box[0], 2.4)

    def test_handle_fastener_and_untapped_pilot_are_explicit(self):
        s = self.solids[0.0]
        screw, fork, handle = (s[n] for n in ("макет_винта_ручки", "вилка_рычажка", "наружный_рычажок"))
        np.testing.assert_allclose(screw.bounding_box(), [-1.3, 11.15, -14.8, 1.3, 13.75, -11.8], atol=1e-5)
        self.assertAlmostEqual(screw.bounding_box()[5] - screw.bounding_box()[2], 3.0)
        pilot = self.builds[0.0].scene.objects["пилот_ручки"].manifold.bounding_box()
        self.assertAlmostEqual(pilot[3] - pilot[0], 1.1)
        self.assertAlmostEqual(pilot[5], -10.75)
        self.assertAlmostEqual(pilot[5] - screw.bounding_box()[5], 1.05)
        self.assertAlmostEqual(volume(fork, screw), 1.097, delta=0.01)
        self.assertLess(volume(handle, screw), 1e-6)
        self.assertGreater(volume(handle, screw.translate([0, 0, 0.01])), 0.02)
        np.testing.assert_allclose(handle.bounding_box()[3] - handle.bounding_box()[0], 10.8, atol=1e-5)
        np.testing.assert_allclose(handle.bounding_box()[4] - handle.bounding_box()[1], 5.2, atol=1e-5)
        # The smooth M1.4 major diameter intersects the Ø1.1 pre-tap pilot:
        # a real thread must be cut and its strength tested in the real print.

    def test_expected_interference_only_in_ideal_static_geometry(self):
        expected = {
            frozenset(("корпус_клевера", "втулка_левый")): (6.7, 6.8),
            frozenset(("корпус_клевера", "втулка_правый")): (6.7, 6.8),
            frozenset(("вилка_рычажка", "макет_винта_ручки")): (1.08, 1.12),
            frozenset(("плюс_отсека", "макет_резистора")): (0.0001, 0.001),
        }
        for p, solids in self.solids.items():
            for (na, a), (nb, b) in combinations(solids.items(), 2):
                with self.subTest(position=p, a=na, b=nb):
                    v = volume(a, b)
                    key = frozenset((na, nb))
                    if key in expected:
                        self.assertGreater(v, expected[key][0])
                        self.assertLess(v, expected[key][1])
                    else:
                        self.assertLess(v, 1e-6)

    def test_presets_and_exploded_screws(self):
        scene = self.builds[-0.6].scene
        self.assertEqual(scene.presets, {"left": {"slider_pos": -0.6, "explode": 0},
                                         "right": {"slider_pos": 0.6, "explode": 0},
                                         "exploded": {"slider_pos": -0.6, "explode": 14}})
        for p in (-0.6, 0.0, 0.6):
            for name, x in (("вилка_рычажка", -p), ("наружный_рычажок", -p),
                            ("макет_штатного_рычага", -p * 5 / 6)):
                box = self.solids[p][name].bounding_box()
                self.assertAlmostEqual((box[0] + box[3]) / 2, x, delta=1e-5)
        for p, expected in ((-0.6, 0), (0.6, 0.65)):
            self.assertAlmostEqual(self.objects[p]["макет_LED"].emissive_strength, expected)
            gltf, _ = _glb_read(self.builds[p].glb())
            mat = {m["name"]: m for m in gltf["materials"]}["mat_макет_LED"]
            self.assertEqual(mat["extensions"]["KHR_materials_emissive_strength"]["emissiveStrength"], expected)
        exploded = {o.name: o.manifold for o in self.exploded.visible_solids()}
        baseline = self.solids[-0.6]
        for name in ("крышка_клевера", "вилка_рычажка", "наружный_рычажок"):
            self.assertLess(difference_volume(exploded[name], baseline[name].translate([0, 0, -14])), 1e-6)
        for name in FASTENERS:
            self.assertLess(difference_volume(exploded[name], baseline[name].translate([0, 0, -23.8])), 1e-6)
        for name in INSERTS | HOLDER | {"корпус_клевера"}:
            self.assertLess(difference_volume(exploded[name], baseline[name]), 1e-6)
        # This translates meshes for inspection, not an unscrewing simulation.

    def test_slot_stops_and_two_sided_fork(self):
        s = self.solids[0.0]
        lid, fork = s["крышка_клевера"], s["вилка_рычажка"]
        region = mf.CrossSection.square([6, 5], True).translate([0, 12.45])
        hole = region - lid.slice(-12.3)
        np.testing.assert_allclose(hole.bounds(), [-2.4, 10.75, 2.4, 14.15], atol=1e-5)
        self.assertAlmostEqual(hole.area(), 16.24, delta=0.02)
        for dx in (-0.69, 0.69):
            self.assertLess(volume(fork.translate([dx, 0, 0]), lid), 1e-6)
        for dx in (-0.71, 0.71):
            self.assertGreater(volume(fork.translate([dx, 0, 0]), lid), 0.04)
        for p, dx in ((-0.6, -0.01), (0.6, 0.01)):
            fork, tab = self.solids[p]["вилка_рычажка"], self.solids[p]["макет_штатного_рычага"]
            self.assertLess(volume(fork, tab), 1e-6)
            self.assertGreater(volume(fork, tab.translate([dx, 0, 0])), 0.01)
            self.assertLess(volume(fork, tab.translate([-dx, 0, 0])), 1e-6)
        for dx in (-0.09, 0.09):
            self.assertLess(volume(s["вилка_рычажка"], s["макет_штатного_рычага"].translate([dx, 0, 0])), 1e-6)
        for dx in (-0.11, 0.11):
            self.assertGreater(volume(s["вилка_рычажка"], s["макет_штатного_рычага"].translate([dx, 0, 0])), 0.01)

    def test_sampled_forward_and_reverse_motion_with_backlash(self):
        s = self.solids[0.0]
        moving = ("вилка_рычажка", "наружный_рычажок", "макет_винта_ручки")
        fixed = ASSEMBLY - set(moving) - {"макет_штатного_рычага"}
        for direction in ("forward", "reverse"):
            positions = np.linspace(-0.6, 0.6, 61) if direction == "forward" else np.linspace(0.6, -0.6, 61)
            for p in positions:
                q = max(-0.5, p - 0.1) if direction == "forward" else min(0.5, p + 0.1)
                tab = s["макет_штатного_рычага"].translate([-q, 0, 0])
                for name in moving:
                    part = s[name].translate([-p, 0, 0])
                    with self.subTest(direction=direction, p=p, moving=name):
                        self.assertLess(volume(part, tab), 1e-6)
                        for other in fixed:
                            self.assertLess(volume(part, s[other]), 1e-6, (p, name, other))
                for other in fixed:
                    self.assertLess(volume(tab, s[other]), 1e-6, (p, other))
        # The scene interpolates static poses; contact history is an independent
        # idealization, not a simulation of actual force or detents.

    def test_retention_and_sampled_removal_paths(self):
        moving = ("крышка_клевера", "вилка_рычажка", "наружный_рычажок", "макет_винта_ручки")
        # The lid screws are removed before translating the lid assembly.
        fixed = tuple(ASSEMBLY - set(moving) - {"винт_левый", "винт_правый"})
        for p in (-0.6, 0, 0.6):
            s = self.solids[p]
            fork, handle, lid = (s[n] for n in ("вилка_рычажка", "наружный_рычажок", "крышка_клевера"))
            self.assertLess(volume(fork.translate([0, 0, -0.08]), lid), 1e-6)
            self.assertGreater(volume(fork.translate([0, 0, -0.5]), lid), 0.1)
            self.assertLess(volume(handle.translate([0, 0, 0.39]), lid), 1e-6)
            self.assertGreater(volume(handle.translate([0, 0, 0.4]), lid), 0.1)
            self.assertGreater(volume(handle.translate([0, 0, 0.01]), fork), 0.05)
            for dz in (0, 0.1, 0.5, 1, 2, 4):
                self.assertLess(volume(fork.translate([0, 0, dz]), lid), 1e-6)
            for dz in (-3, -1, -0.2, -0.05, 0):
                self.assertLess(volume(handle.translate([0, 0, dz]), lid), 1e-6)
                self.assertLess(volume(handle.translate([0, 0, dz]), fork), 1e-6)
            for dz in (0, -0.1, -0.2, -0.5, -1, -2, -5, -10, -15):
                for a, b in product(moving, fixed):
                    with self.subTest(p=p, dz=dz, moving=a, fixed=b):
                        self.assertLess(volume(s[a].translate([0, 0, dz]), s[b]), 1e-6)
        # Lid screws are removed first; these rigid translations don't model
        # threads, deformation, tightening, clips, adhesion or tolerances.

    def test_holder_and_wiring_are_nominal_and_tight(self):
        s = self.solids[0.0]
        holder, body, lid, cap = (s[n] for n in ("макет_отсека", "корпус_клевера", "крышка_клевера", "макет_крышечки"))
        np.testing.assert_allclose(holder.bounding_box(), [-11.5, -20.3, -10, 11.5, 10.7, -4], atol=1e-5)
        self.assertGreater(volume(holder.translate([0, 0, 0.01]), body) / 0.01, 490)
        self.assertAlmostEqual(lid.min_gap(holder, 1), 0.05, delta=1e-5)
        pads = lid.translate([0, 0, 0.06]) ^ holder
        for x, y in product((-10.65, 10.65), (8, 9.8)):
            region = mf.Manifold.cube([1.7, 1.7, 1], True).translate([x, y, -10])
            self.assertGreater(volume(pads, region) / 0.01, 1.5)
        self.assertLess(volume(lid.translate([0, 0, 0.06]), cap), 1e-6)
        for dx, dy in ((-0.25, 0), (0.25, 0), (0, -0.25), (0, 0.25)):
            self.assertLess(volume(body, holder.translate([dx, dy, 0])), 1e-6)
        for dz in (-0.1, -1, -4):
            self.assertLess(volume(cap.translate([0, 0, dz]), body), 1e-6)
            self.assertLess(volume(cap.translate([0, 0, dz]), holder), 1e-6)
        paths = {}
        for name, radius, lower in (("плюс_отсека_мест", 0.35, 1.6), ("минус_отсека_мест", 0.35, 1.5),
                                    ("анод_LED_мест", 0.22, 0.9), ("катод_LED_мест", 0.22, 0.9)):
            points, actual = sweep_points(self.script, name)
            self.assertAlmostEqual(actual, radius)
            self.assertGreater(minimum_radius(points), lower)
            paths[name] = points
        np.testing.assert_allclose(paths["плюс_отсека_мест"][0], [5, 10.7, -7.3])
        np.testing.assert_allclose(paths["минус_отсека_мест"][0], [4.1, 10.7, -7.3])
        np.testing.assert_allclose(paths["минус_отсека_мест"][-1], paths["катод_LED_мест"][0])
        self.assertAlmostEqual(s["плюс_отсека"].min_gap(s["минус_отсека"], 1), 0.2, delta=0.01)
        self.assertLess(self.solids[0.6]["вилка_рычажка"].min_gap(s["минус_отсека"], 1), 0.31)
        # Very small clearances and bends are not validation of real insulation.

    def test_visibility_layout_and_pose_independence(self):
        opened = self.script
        for name in COVER:
            directive = f"# hide {name}\n"
            self.assertEqual(opened.count(directive), 1)
            opened = opened.replace(directive, f"hide {name}\n")
        self.assertEqual({o.name for o in built(opened).visible_solids()}, ASSEMBLY - COVER)
        self.assertEqual(self.layout_script, layout_content(self.script))
        expected = {"на_столе_корпус_клевера", "на_столе_крышка", "на_столе_вилка", "на_столе_ручка",
                    *(f"на_столе_лист_{d}" for d in ("верх", "право", "низ", "лево"))}
        self.assertEqual(self.layout.keys(), expected)
        for name, part in self.layout.items():
            with self.subTest(part=name):
                self.assertAlmostEqual(part.bounding_box()[2], 0, delta=1e-5)
                self.assertEqual(part.status(), mf.Error.NoError)
                self.assertEqual(len(part.decompose()), 1)
        for (na, a), (nb, b) in combinations(self.layout.items(), 2):
            self.assertLess(volume(a, b), 1e-6, (na, nb))
        for source in ("корпус_клевера", *sorted(LEAVES)):
            expected_part = self.solids[-0.6][source].rotate([180, 0, 0]).translate([-32, 0, 3])
            self.assertLess(difference_volume(self.layout[f"на_столе_{source}"], expected_part), 1e-6)
        for variant in self.layouts[1:]:
            other = {o.name: o.manifold for o in variant.visible_solids()}
            for name, part in self.layout.items():
                self.assertLess(difference_volume(part, other[name]), 1e-6, name)
        boxes = [part.bounding_box() for part in self.layout.values()]
        size = [max(b[i + 3] for b in boxes) - min(b[i] for b in boxes) for i in range(3)]
        np.testing.assert_allclose(size, [115, 67.6, 14.3], atol=0.01)

    def test_recorded_generic_slices_are_diagnostic_only(self):
        data = json.loads(PROBE.read_text(encoding="utf-8"))
        self.assertTrue(data["diagnostic_only"].startswith("NOT FOR PRINTING"))
        self.assertEqual(data["assembly_script_sha256"], hashlib.sha256(SCENE.read_bytes()).hexdigest())
        self.assertEqual(data["layout_script_sha256"], hashlib.sha256(LAYOUT.read_bytes()).hexdigest())
        self.assertEqual(data["settings"]["layer_height"], 0.2)
        self.assertEqual(data["settings"]["machine_nozzle_size"], 0.4)
        self.assertEqual(data["settings"]["support_type"], "everywhere")
        for name, layers in (("body", 71), ("lid", 16), ("fork", 37), ("handle", 7)):
            case = data["cases"][name]
            self.assertRegex(case["source_mesh_sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(case["layer_count"], layers)
            self.assertEqual(case["warnings"], [])
            self.assertEqual(case["support_layers"], [])
            self.assertEqual(case["segment_counts"].get("SUPPORT", 0), 0)
            self.assertGreater(case["segment_counts"]["WALL-OUTER"], 0)

    def test_published_3mf_previews_match_the_visual_scene(self):
        for pose, source in (("assembled", self.builds[-0.6]), ("exploded", self.exploded)):
            solids = {o.name: o.manifold for o in source.visible_solids()}
            with self.subTest(pose=pose), zipfile.ZipFile(PREVIEWS[pose]) as archive:
                self.assertIsNone(archive.testzip())
                root = ET.fromstring(archive.read("3D/3dmodel.model"))
                self.assertEqual(root.get("unit"), "millimeter")
                metadata = {m.get("name"): m.text for m in root.findall("c:metadata", CORE)}
                self.assertIn("DO NOT PRINT", metadata["Title"])
                self.assertIn(pose.upper(), metadata["Title"])
                self.assertIn("Not for print", metadata["Description"])
                meshes = [o for o in root.findall("./c:resources/c:object", CORE)
                          if o.find("c:mesh", CORE) is not None]
                self.assertEqual({o.get("name") for o in meshes}, ASSEMBLY)
                self.assertEqual(len(meshes), 23)
                assemblies = [o for o in root.findall("./c:resources/c:object", CORE)
                              if o.find("c:components", CORE) is not None]
                self.assertEqual(len(assemblies), 1)
                self.assertEqual(len(assemblies[0].findall("./c:components/c:component", CORE)), 23)
                self.assertEqual(len(root.findall("./c:build/c:item", CORE)), 1)
                for obj in meshes:
                    name = obj.get("name")
                    verts = np.array([[float(v.get(a)) for a in "xyz"]
                                      for v in obj.findall("./c:mesh/c:vertices/c:vertex", CORE)],
                                     dtype=np.float32)
                    faces = np.array([[int(t.get(a)) for a in ("v1", "v2", "v3")]
                                      for t in obj.findall("./c:mesh/c:triangles/c:triangle", CORE)],
                                     dtype=np.uint32)
                    mesh = mf.Manifold(mf.Mesh(verts, faces))
                    self.assertEqual(mesh.status(), mf.Error.NoError, name)
                    np.testing.assert_allclose(mesh.bounding_box(), solids[name].bounding_box(), atol=1e-4)
                    self.assertAlmostEqual(mesh.volume(), solids[name].volume(), delta=0.002, msg=name)
        # These visual exports deliberately include mock, overlapping materials;
        # comparing meshes does not make them printable or physically correct.

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF readback")
    def test_independent_3mf_readback_of_previews(self):
        for pose, path in PREVIEWS.items():
            with self.subTest(pose=pose):
                model = lib3mf.get_wrapper().CreateModel()
                reader = model.QueryReader("3mf")
                reader.SetStrictModeActive(True)
                reader.ReadFromFile(str(path))
                self.assertEqual(reader.GetWarningCount(), 0)
                meshes, names = model.GetMeshObjects(), []
                while meshes.MoveNext():
                    obj = meshes.GetCurrentMeshObject()
                    names.append(obj.GetName())
                    self.assertTrue(obj.IsManifoldAndOriented(), obj.GetName())
                self.assertEqual(set(names), ASSEMBLY)
                self.assertEqual(len(names), 23)
                items = model.GetBuildItems()
                self.assertTrue(items.MoveNext())
                assembly = items.GetCurrent().GetObjectResource()
                self.assertTrue(assembly.IsComponentsObject())
                self.assertEqual(assembly.GetComponentCount(), 23)
                self.assertFalse(items.MoveNext())

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF readback")
    def test_independent_3mf_readback_of_layout(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "layout-not-for-printing.3mf"
            path.write_bytes(export_3mf(self.layouts[0].visible_solids()))
            model = lib3mf.get_wrapper().CreateModel()
            reader = model.QueryReader("3mf")
            reader.SetStrictModeActive(True)
            reader.ReadFromFile(str(path))
            self.assertEqual(reader.GetWarningCount(), 0)
            meshes, names = model.GetMeshObjects(), []
            while meshes.MoveNext():
                obj = meshes.GetCurrentMeshObject()
                names.append(obj.GetName())
                self.assertTrue(obj.IsManifoldAndOriented(), obj.GetName())
            self.assertEqual(set(names), set(self.layout))
            items = model.GetBuildItems()
            self.assertTrue(items.MoveNext())
            assembly = items.GetCurrent().GetObjectResource()
            self.assertTrue(assembly.IsComponentsObject())
            self.assertEqual(assembly.GetComponentCount(), 8)
            self.assertFalse(items.MoveNext())
        # lib3mf is not a Bambu Studio slice or a physical print.


if __name__ == "__main__":
    unittest.main()
