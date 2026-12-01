"""Geometric checks for a fit-test-only 45 mm clover prototype.

These static and sampled virtual tests do not prove a real switch fits, that
fine M2 threads can be printed, or that an assembled battery device is safe.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import io
import json
import math
import re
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
from export_clover_led_threaded_prototype import (  # noqa: E402
    ALL, RECOMMENDED, PREVIEW, FACE, FACE_NAMES, PARTS, monochrome_probe_meshes,
)
from make_clover_led_threaded_prototype import (  # noqa: E402
    ASSEMBLY, PLATE, SOURCE, assembly_content, plate_content,
)
from collect_clover_led_threaded_diagnostics import canonical_stl_sha  # noqa: E402

REPORT = ROOT / "docs" / "clover_45_cura_diagnostics.json"
LEAVES = {f"лист_{d}" for d in ("верх", "право", "низ", "лево")}
MOCK = {"макет_LED", "макет_отсека", "макет_батареи", "макет_крышечки",
        "макет_штатного_рычага", "плюс_отсека", "минус_отсека", "анод_LED",
        "катод_LED", "макет_резистора"}
VISIBLE = LEAVES | MOCK | {"корпус_клевера", "крышка_клевера", "ползунок", "винт_левый", "винт_правый"}
CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
MAT = "http://schemas.microsoft.com/3dmanufacturing/material/2015/02"


def built(script, **overrides):
    result = build(script, overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def volume(a, b):
    return abs((a ^ b).volume())


def difference_volume(a, b):
    return abs((a - b).volume()) + abs((b - a).volume())


def rotate_slider(part, angle):
    return part.translate([0, -13.8, 0]).rotate([0, 0, angle]).translate([0, 13.8, 0])


def area(p):
    return float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1)) / 2)


def largest(section):
    p = max(section.to_polygons(), key=lambda item: abs(area(item)))
    return mf.CrossSection([p if area(p) > 0 else p[::-1].copy()])


def section_difference(a, b):
    return abs((a - b).area()) + abs((b - a).area())


def expanded_outside(inner, outer, distance):
    return abs((inner.offset(distance, mf.JoinType.Round, 2, 96) - outer).area())


def path_points(script, name):
    match = re.search(rf"^{name}_мест = sweep path=(\[.*?\]) radius=([0-9.]+)", script, re.M)
    if match is None:
        raise AssertionError(f"Missing path {name}")
    return np.asarray(json.loads(match.group(1)), dtype=float), float(match.group(2))


def minimum_radius(points):
    a, b = points[1:-1] - points[:-2], points[2:] - points[1:-1]
    c = points[2:] - points[:-2]
    denominator = np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) * np.linalg.norm(c, axis=1)
    valid = denominator > 1e-10
    curvature = 2 * np.linalg.norm(np.cross(a[valid], b[valid]), axis=1) / denominator[valid]
    return 1 / curvature.max()


def overall_size(solids, names):
    boxes = [solids[name].bounding_box() for name in names]
    return [max(b[i+3] for b in boxes) - min(b[i] for b in boxes) for i in range(3)]


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ThreadedCloverPrototypeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = ASSEMBLY.read_text(encoding="utf-8")
        cls.plate_text = PLATE.read_text(encoding="utf-8")
        cls.builds = {p: built(cls.script, slider_pos=p, explode=0) for p in (-0.6, 0, 0.6)}
        cls.solids = {p: {o.name: o.manifold for o in b.visible_solids()} for p, b in cls.builds.items()}
        cls.exploded = built(cls.script, slider_pos=-0.6, explode=14)
        cls.layouts = [built(cls.plate_text, slider_pos=p, explode=e)
                       for p, e in ((-0.6, 0), (0.6, 0), (-0.6, 14))]
        cls.layout_objects = cls.layouts[0].visible_solids()
        cls.layout = {o.name: o.manifold for o in cls.layout_objects}
        cls.old = built(SOURCE.read_text(encoding="utf-8"))
        cls.outline = largest(cls.solids[0]["крышка_клевера"].slice(-12))

    def test_generated_sources_and_presets(self):
        self.assertEqual(self.script, assembly_content(SOURCE.read_text(encoding="utf-8")))
        self.assertEqual(self.plate_text, plate_content(self.script))
        self.assertEqual(self.builds[0].scene.presets, {
            "left": {"slider_pos": -0.6, "explode": 0},
            "right": {"slider_pos": 0.6, "explode": 0},
            "exploded": {"slider_pos": -0.6, "explode": 14},
        })
        self.assertIn("extrude profile=", self.script)
        self.assertNotIn("втулка_", self.script)
        self.assertNotIn("винт_ручки", self.script)

    def test_connected_assemblies_and_single_piece_slider(self):
        self.assertEqual(len(VISIBLE), 19)
        for p, solids in self.solids.items():
            self.assertEqual(set(solids), VISIBLE)
            for name, part in solids.items():
                with self.subTest(position=p, name=name):
                    self.assertEqual(part.status(), mf.Error.NoError)
                    self.assertEqual(len(part.decompose()), 1)
                    self.assertGreater(part.volume(), 0)
        scene = self.builds[0].scene
        slider = self.solids[0]["ползунок"]
        # Named subfeatures must belong to the same monolithic printed object.
        for name in ("ручка_болванка", "шток", "раструб", "буртик", "вилка"):
            part = scene.objects[name].manifold.translate([0, 2.15, 0])
            self.assertGreater(volume(part, slider), part.volume() * 0.8, name)
        self.assertGreater(slider.volume(), 100)
        for p in (-0.6, 0, 0.6):
            bounds = self.solids[p]["ползунок"].bounding_box()
            self.assertAlmostEqual((bounds[0] + bounds[3]) / 2, -p, delta=1e-6)

    def test_smaller_fourfold_outline_and_centered_lug(self):
        np.testing.assert_allclose(self.outline.bounds(), [-22.5, -22.5, 22.5, 22.5], atol=1e-5)
        self.assertAlmostEqual(self.outline.area(), 1549.842, delta=0.04)
        for angle in (90, 180, 270):
            self.assertLess(section_difference(self.outline, self.outline.rotate(angle)), 1e-5)
        body = self.solids[0]["корпус_клевера"]
        mirror = body.mirror([1, 0, 0])
        # Mirroring a right-handed thread makes it left-handed. The only
        # differences from body symmetry are inside the two thread envelopes.
        diff = (body - mirror) + (mirror - body)
        envelope = (mf.Manifold.cylinder(6, 1.4, 1.4, 96).translate([-17.25, 0, -11.61]) +
                    mf.Manifold.cylinder(6, 1.4, 1.4, 96).translate([17.25, 0, -11.61]))
        self.assertGreater(diff.volume(), 6)
        self.assertLess(abs((diff - envelope).volume()), 1e-5)
        hole = self.builds[0].scene.objects["отверстие_ушка"].manifold.bounding_box()
        np.testing.assert_allclose(hole, [-2.5, 22.5, -1.1, 2.5, 27.5, 2.3], atol=1e-5)
        self.assertAlmostEqual(self.outline.area() / 1913.339, 0.81, delta=0.001)
        for names, expected in ((["корпус_клевера", "крышка_клевера"], [45, 52.5, 15.1]),
                                (["корпус_клевера", "крышка_клевера", "ползунок"], [45, 52.5, 16.6]),
                                (list(VISIBLE), [45, 52.5, 23.9])):
            np.testing.assert_allclose(overall_size(self.solids[0], names), expected, atol=0.01)

    def test_selected_wall_chamber_and_front_web(self):
        scene = self.builds[0].scene
        new = scene.objects["камера_местная"].manifold
        old = self.old.scene.objects["камера_местная"].manifold
        self.assertAlmostEqual(new.bounding_box()[3] - new.bounding_box()[0], 11)
        self.assertAlmostEqual(new.volume(), 714.48, delta=0.1)
        self.assertLess(new.volume(), old.volume() * 0.64)
        void = largest(self.outline - self.solids[0]["корпус_клевера"].slice(-8))
        self.assertLess(expanded_outside(void, self.outline, 1.27), 1e-6)
        self.assertGreater(expanded_outside(void, self.outline, 1.29), 1e-5)
        # These are selected sections, NOT the global minimum or a strength test.
        recess_bottom = scene.objects["рез_лист_верх"].manifold.bounding_box()[2]
        front_channel_top = scene.objects["лицевой_канал"].manifold.bounding_box()[5]
        self.assertAlmostEqual(recess_bottom - front_channel_top, 0.9, delta=1e-5)
        self.assertAlmostEqual(scene.objects["крышка_заг"].manifold.bounding_box()[5] -
                               scene.objects["крышка_заг"].manifold.bounding_box()[2], 1.6)

    def test_wire_paths_are_tight_but_do_not_collide_in_ideal_cad(self):
        for name, expected_length in (("плюс_отсека", 26.69), ("минус_отсека", 30.47)):
            p, radius = path_points(self.script, name)
            self.assertAlmostEqual(radius, 0.35)
            self.assertGreater(minimum_radius(p), 1.35)
            self.assertAlmostEqual(np.linalg.norm(np.diff(p, axis=0), axis=1).sum(), expected_length, delta=0.05)
        s = self.solids[0]
        self.assertLess(volume(s["плюс_отсека"], s["минус_отсека"]), 1e-7)
        # The true wire gauge, insulation, minimum bend and solder joints are unknown.

    def test_only_intended_tiny_mock_connection_overlaps(self):
        expected = {
            frozenset(("макет_LED", "катод_LED")): 0.001,
            frozenset(("плюс_отсека", "макет_резистора")): 0.001,
            frozenset(("минус_отсека", "катод_LED")): 0.001,
        }
        for p, solids in self.solids.items():
            for (na, a), (nb, b) in combinations(solids.items(), 2):
                overlap = volume(a, b)
                with self.subTest(position=p, a=na, b=nb):
                    key = frozenset((na, nb))
                    if key in expected:
                        self.assertLess(overlap, expected[key])
                    else:
                        self.assertLess(overlap, 1e-6)

    def test_thread_is_helical_right_handed_and_matching_pitch(self):
        scene = self.builds[0].scene
        for name in ("резьба_наруж_заг", "резьба_внутр_резец"):
            solid = scene.objects[name].manifold
            start = solid.slice(1.6)
            third_turn = solid.slice(1.6 + 0.4 / 3)
            self.assertGreater(section_difference(start, third_turn), 0.7)
            self.assertLess(section_difference(start.rotate(120), third_turn), 1e-6)
        male = scene.objects["резьба_наруж_заг"].manifold
        female = scene.objects["резьба_внутр_резец"].manifold
        self.assertAlmostEqual(male.bounding_box()[3], 1.0, delta=1e-6)
        self.assertAlmostEqual(female.bounding_box()[3], 1.10, delta=1e-6)
        self.assertAlmostEqual(male.bounding_box()[5], 4.8)
        self.assertAlmostEqual(female.bounding_box()[5], 5.6)
        male_core = scene.objects["резьба_наруж_серд"].manifold.slice(1).simplify(1e-7)
        female_core = scene.objects["резьба_внутр_серд"].manifold.slice(1).simplify(1e-7)
        # Forma caps the requested segment counts; detail=5 improves the bore.
        self.assertEqual(male_core.num_vert(), 12)
        self.assertEqual(female_core.num_vert(), 24)
        # Sample planar sections as the ideal screw rotates through a pitch.
        # The 0.10 mm radial increase is not a constant 0.10 mm normal gap.
        for z in (0.6, 1.5, 2.5, 3.5, 4.4):
            hole = female.slice(z)
            for dz in np.linspace(-0.4, 0.4, 25):
                bolt = male.slice(z-dz).rotate(900*dz)
                clearance = bolt.offset(0.08, mf.JoinType.Round, 2, 64) - hole
                with self.subTest(z=z, dz=dz):
                    self.assertLess(abs(clearance.area()), 1e-6)
        # This is a discretized 60-degree nominal approximation, NOT ISO fit verification.

    def test_screws_seat_and_turn_along_helix_without_body_intersection(self):
        s, scene = self.solids[0], self.builds[0].scene
        for side, x in (("левый", -17.25), ("правый", 17.25)):
            screw = s[f"винт_{side}"]
            np.testing.assert_allclose(screw.bounding_box(), [x-1.9, -1.9, -12.8,
                                                              x+1.9, 1.9, -6.8], atol=1e-5)
            self.assertAlmostEqual(screw.bounding_box()[5] - screw.bounding_box()[2], 6)
            hole_name = "резьба_корпус_лев" if x < 0 else "резьба_корпус_прав"
            self.assertAlmostEqual(scene.objects[hole_name].manifold.bounding_box()[5] - screw.bounding_box()[5], 0.8)
            self.assertLess(volume(screw, s["корпус_клевера"]), 1e-6)
            self.assertLess(volume(screw, s["крышка_клевера"]), 1e-6)
            self.assertGreater(volume(screw.translate([0, 0, 0.01]), s["крышка_клевера"]), 0.05)
            self.assertGreater(volume(screw.translate([0, 0, -0.2]), s["корпус_клевера"]), 0.5)
            for dz in np.linspace(-2, 0, 41):
                turned = (screw.translate([-x, 0, 0]).rotate([0, 0, 900 * dz])
                          .translate([x, 0, dz]))
                with self.subTest(side=side, dz=dz):
                    self.assertLess(volume(turned, s["корпус_клевера"]), 1e-6)
                    self.assertLess(volume(turned, s["крышка_клевера"]), 1e-6)

    def test_exploded_positions_do_not_change_body_or_switch(self):
        exploded = {o.name: o.manifold for o in self.exploded.visible_solids()}
        base = self.solids[-0.6]
        self.assertEqual(exploded.keys(), base.keys())
        for n in ("крышка_клевера", "ползунок"):
            self.assertLess(difference_volume(exploded[n], base[n].translate([0, 0, -14])), 1e-6)
        for n in ("винт_левый", "винт_правый"):
            self.assertLess(difference_volume(exploded[n], base[n].translate([0, 0, -23.8])), 1e-6)
        for n in ("корпус_клевера", "макет_отсека", "макет_штатного_рычага"):
            self.assertLess(difference_volume(exploded[n], base[n]), 1e-6)

    def test_one_piece_slider_insertion_and_quarter_turn_in_lid(self):
        s = self.solids[0]
        slider, lid = s["ползунок"], s["крышка_клевера"]
        opening = self.builds[0].scene.objects["щель"].manifold.bounding_box()
        np.testing.assert_allclose([opening[3]-opening[0], opening[4]-opening[1]], [5, 3.6], atol=1e-6)
        # With the lid detached, rotate 90°, push through the hole, then turn.
        turned = rotate_slider(slider, 90)
        for dz in np.linspace(-10, 0, 81):
            with self.subTest(stage="insert", dz=dz):
                self.assertLess(volume(turned.translate([0, 0, dz]), lid), 1e-6)
        for angle in np.linspace(90, 0, 91):
            with self.subTest(stage="turn", angle=angle):
                self.assertLess(volume(rotate_slider(slider, angle), lid), 1e-6)
        # A working-position flange cannot simply be withdrawn; it has some play.
        for x in (-0.6, 0, 0.6):
            self.assertLess(volume(slider.translate([x, 0, -0.2]), lid), 1e-6)
            self.assertGreater(volume(slider.translate([x, 0, -0.4]), lid), 0.01)
        self.assertLess(volume(turned.translate([0, 0, -1]), lid), 1e-6)

    def test_lid_stops_and_mock_tab_resist_rotation_at_sampled_poses(self):
        s = self.solids[0]
        slider, lid, tab = s["ползунок"], s["крышка_клевера"], s["макет_штатного_рычага"]
        for x in (-0.7, 0.7):
            self.assertLess(volume(slider.translate([x, 0, 0]), lid), 1e-6)
        for x in (-0.76, 0.76):
            self.assertGreater(volume(slider.translate([x, 0, 0]), lid), 0.002)
        for p, q in ((-0.6, -0.5), (0, 0), (0.6, 0.5)):
            for angle in (-10, 10, -90, 90):
                moved = rotate_slider(slider, angle).translate([p, 0, 0])
                with self.subTest(p=p, angle=angle):
                    self.assertGreater(volume(moved, tab.translate([q, 0, 0])), 0.01)
        # This relies on a hypothetical tab. Retention with the actual switch is untested.

    def test_slider_movement_with_backlash_and_cover_withdrawal(self):
        s = self.solids[0]
        slider, tab, lid = s["ползунок"], s["макет_штатного_рычага"], s["крышка_клевера"]
        fixed = VISIBLE - {"ползунок", "макет_штатного_рычага"}
        for direction in (1, -1):
            for p in np.linspace(-0.6, 0.6, 61)[::direction]:
                q = max(-0.5, p-0.1) if direction == 1 else min(0.5, p+0.1)
                moving = slider.translate([p, 0, 0])
                self.assertLess(volume(moving, tab.translate([q, 0, 0])), 1e-6)
                for name in fixed:
                    with self.subTest(direction=direction, p=p, fixed=name):
                        self.assertLess(volume(moving, s[name]), 1e-6)
        obstacles = {"корпус_клевера", "макет_отсека", "макет_батареи", "макет_крышечки",
                     "макет_штатного_рычага", "плюс_отсека", "минус_отсека"}
        for dz in np.linspace(0, -14, 29):
            for part in (slider, lid):
                for name in obstacles:
                    with self.subTest(withdraw=dz, obstacle=name):
                        self.assertLess(volume(part.translate([0, 0, dz]), s[name]), 1e-6)

    def test_print_layout_is_on_bed_separate_and_preset_invariant(self):
        expected = set(FACE) | set(PARTS)
        self.assertEqual(set(self.layout), expected)
        for layout in self.layouts:
            solids = {o.name: o.manifold for o in layout.visible_solids()}
            self.assertEqual(set(solids), expected)
            for name, part in solids.items():
                with self.subTest(name=name):
                    self.assertEqual(len(part.decompose()), 1)
                    self.assertEqual(part.status(), mf.Error.NoError)
                    self.assertAlmostEqual(part.bounding_box()[2], 0, delta=1e-6)
                    self.assertLess(difference_volume(part, self.layout[name]), 1e-6)
        for (na, a), (nb, b) in combinations(self.layout.items(), 2):
            self.assertLess(volume(a, b), 1e-6, f"{na} vs {nb}")
        mins = [min(m.bounding_box()[i] for m in self.layout.values()) for i in range(3)]
        maxs = [max(m.bounding_box()[i+3] for m in self.layout.values()) for i in range(3)]
        np.testing.assert_allclose(np.subtract(maxs, mins), [99, 65.6, 13.5], atol=1e-5)
        # Face components meet the body with shared faces, no positive overlap.
        fused = monochrome_probe_meshes(self.layout_objects)["body"].manifold
        self.assertEqual(len(fused.decompose()), 1)
        # Each of the first six 0.2 mm layers can contain all five face colors.
        # Actual color changes and purge depend on the slicer and printer.
        for z in np.arange(0.1, 1.2, 0.2):
            for name in FACE:
                with self.subTest(z=z, color_component=name):
                    self.assertGreater(self.layout[name].slice(float(z)).area(), 100)
        for name in FACE[1:]:
            self.assertEqual(self.layout[name].slice(1.3).area(), 0)

    def test_3mf_meshes_match_source_and_build_items_are_separated(self):
        for path, screw_count in ((ALL, 2), (RECOMMENDED, 0)):
            with self.subTest(path=path.name):
                with zipfile.ZipFile(path) as archive:
                    self.assertIsNone(archive.testzip())
                    model = ET.fromstring(archive.read("3D/3dmodel.model"))
                self.assertEqual(model.get("unit"), "millimeter")
                resources = model.find(f"{{{CORE}}}resources")
                nodes = resources.findall(f"{{{CORE}}}object")
                meshes = {n.get("name"): n for n in nodes if n.find(f"{{{CORE}}}mesh") is not None}
                source = {FACE_NAMES[k]: self.layout[k] for k in FACE}
                source.update({label: self.layout[name] for name, label in PARTS.items()
                               if screw_count or "ЭКСПЕРИМЕНТ_винт" not in name})
                self.assertEqual(meshes.keys(), source.keys())
                self.assertEqual(len(meshes), 7 + screw_count)
                for name, node in meshes.items():
                    mesh = node.find(f"{{{CORE}}}mesh")
                    verts = [[float(v.get(c)) for c in "xyz"]
                             for v in mesh.find(f"{{{CORE}}}vertices")]
                    faces = [[int(t.get(f"v{i}")) for i in (1, 2, 3)]
                             for t in mesh.find(f"{{{CORE}}}triangles")]
                    actual = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
                    self.assertTrue(actual.is_watertight, name)
                    self.assertTrue(actual.is_winding_consistent, name)
                    self.assertAlmostEqual(abs(actual.volume), source[name].volume(), delta=0.01)
                    np.testing.assert_allclose(actual.bounds.flatten(), source[name].bounding_box(), atol=1e-5)
                group = next(n for n in nodes if n.get("name") == "01_BODY_AND_4_INLAYS_KEEP_TOGETHER")
                components = group.find(f"{{{CORE}}}components")
                self.assertEqual([n.get("objectid") for n in components],
                                 [meshes[FACE_NAMES[name]].get("id") for name in FACE])
                self.assertTrue(all(n.get("transform") is None for n in components))
                build_items = model.find(f"{{{CORE}}}build")
                self.assertEqual(len(build_items), 3 + screw_count)
                self.assertEqual(build_items[0].get("objectid"), group.get("id"))
                self.assertTrue(all(n.get("transform") is None for n in build_items))
                # Keep all five face colors associated with their registered meshes.
                color_group = resources.find(f"{{{MAT}}}colorgroup")
                palette = [n.get("color").upper() for n in color_group]
                face_colors = ("#185B3AFF", "#66D976FF", "#F5C84CFF", "#EB6B83FF", "#41BFD0FF")
                for name, color in zip(FACE, face_colors):
                    node = meshes[FACE_NAMES[name]]
                    self.assertEqual(node.get("pid"), color_group.get("id"))
                    self.assertEqual(palette[int(node.get("pindex"))], color)
                    triangles = node.find(f"{{{CORE}}}mesh/{{{CORE}}}triangles")
                    self.assertEqual({t.get("p1") for t in triangles}, {node.get("pindex")})

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF readback")
    def test_3mf_independent_readback_without_warnings(self):
        for path, mesh_count, build_count in ((ALL, 9, 5), (RECOMMENDED, 7, 3), (PREVIEW, 19, 1)):
            with self.subTest(path=path.name):
                model = lib3mf.get_wrapper().CreateModel()
                reader = model.QueryReader("3mf")
                reader.ReadFromFile(str(path))
                self.assertEqual(reader.GetWarningCount(), 0)
                objects, count = model.GetMeshObjects(), 0
                while objects.MoveNext():
                    obj = objects.GetCurrentMeshObject()
                    self.assertTrue(obj.IsManifoldAndOriented(), obj.GetName())
                    count += 1
                self.assertEqual(count, mesh_count)
                items, count = model.GetBuildItems(), 0
                while items.MoveNext():
                    count += 1
                self.assertEqual(count, build_count)
        # This is a format/mesh test, not an actual Bambu Studio or physical print test.

    def test_canonical_mesh_hash_ignores_order_but_detects_geometry_changes(self):
        mesh = monochrome_probe_meshes(self.layout_objects)["slider"]
        data = export_stl([mesh])
        dtype = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        records = np.frombuffer(data, offset=84, dtype=dtype).copy()[::-1].copy()
        records["v"] = records["v"][:, [2, 0, 1], :]
        reordered = data[:84] + records.tobytes()
        self.assertEqual(canonical_stl_sha(data), canonical_stl_sha(reordered))
        records["v"][0, 0, 0] += 0.01
        self.assertNotEqual(canonical_stl_sha(data), canonical_stl_sha(data[:84] + records.tobytes()))
        with self.assertRaises(ValueError):
            canonical_stl_sha(data[:-1])

    def test_diagnostic_hashes_match_current_meshes(self):
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        self.assertEqual(report["assembly_source_sha256"], sha(ASSEMBLY.read_bytes()))
        self.assertEqual(report["plate_source_sha256"], sha(PLATE.read_bytes()))
        probes = monochrome_probe_meshes(self.layout_objects)
        screw_pair = [o for o in self.layout_objects if "ЭКСПЕРИМЕНТ_винт" in o.name]
        meshes = {
            "body_04": export_stl([probes["body"]]),
            "lid_04": export_stl([probes["lid"]]),
            "slider_04": export_stl([probes["slider"]]),
            "single_screw_04": export_stl([probes["experimental_screw"]]),
            "two_screws_02_support": export_stl(screw_pair),
            "two_screws_02_no_support": export_stl(screw_pair),
        }
        for name, data in meshes.items():
            probe = report["probes"][name]
            self.assertEqual(probe["canonical_geometry_sha256_0_0001mm"], canonical_stl_sha(data), name)
            self.assertEqual(len(probe["source_mesh_sha256"]), 64)
            # Cura WASM can write diagnostic issues on stdout, not just stderr.
            # The body logs a mesh warning and fine-support screws log an error
            # even though both produced aggregate estimates; do not hide either.
            expected_issues = {
                "body_04": ["[warning] Mesh has overlapping faces!"],
                "two_screws_02_support": ["[error] transition on segment lies outside of segment!"],
            }
            self.assertEqual(probe["warnings"], expected_issues.get(name, []))
            self.assertGreater(probe["print_time_from_engine_log_seconds"], 0)
            self.assertAlmostEqual(probe["material_estimate_mm3"], probe["xy_extrusion_estimate_mm3"], delta=0.1)
        for name in ("body_04", "lid_04", "slider_04"):
            self.assertEqual(report["probes"][name]["support_layers"], [])
        self.assertTrue(report["probes"]["two_screws_02_support"]["support_layers"])
        self.assertEqual(report["probes"]["two_screws_02_no_support"]["support_layers"], [])


if __name__ == "__main__":
    unittest.main()
