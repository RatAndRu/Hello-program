"""Geometric checks of a direct-slider concept, NOT hardware qualification.

All dimensions of the holder, switch, LED, fasteners and wires are assumed.
These tests cannot prove printed fit, switching, detents, forces, wiring,
water resistance, battery security, durability or suitability for sale.
"""
from itertools import combinations
from pathlib import Path
import json
import re
import sys
import tempfile
import unittest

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
from make_clover_led_slider_print_layout import layout_content  # noqa: E402

SCENE = ROOT / "examples" / "clover_keychain_led_slider_concept.forma"
LAYOUT = ROOT / "examples" / "clover_keychain_led_slider_print_layout.forma"
PROBE = ROOT / "docs" / "clover_slider_cura_probe.json"
DIRECTIONS = ("верх", "право", "низ", "лево")
LEAVES = {f"лист_{d}" for d in DIRECTIONS}
HEADS = {f"шляпка{i}" for i in range(1, 5)}
COVER = {"крышка_клевера", "вилка_рычажка", "наружный_рычажок", "макет_винта_ручки", *HEADS}
HOLDER = {"макет_отсека", "макет_батареи", "макет_крышечки", "макет_штатного_рычага"}
WIRES = {"плюс_отсека", "минус_отсека", "анод_LED", "катод_LED"}
ASSEMBLY = LEAVES | COVER | HOLDER | WIRES | {"корпус_клевера", "макет_LED", "макет_резистора"}


def built(script, pos=None):
    result = build(script, overrides={} if pos is None else {"slider_pos": pos}, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def volume(a, b):
    return abs((a ^ b).volume())


def local_shift(part, dx=0.0, dy=0.0, dz=0.0):
    """Apply a shift in the holder's XY system; it is rotated +45° globally."""
    s = np.sqrt(0.5)
    return part.translate([(dx - dy) * s, (dx + dy) * s, dz])


def signed_area(points):
    return float(np.sum(points[:, 0] * np.roll(points[:, 1], -1) -
                        points[:, 1] * np.roll(points[:, 0], -1)) / 2)


def largest_polygon(section):
    points = max(section.to_polygons(), key=lambda p: abs(signed_area(p)))
    if signed_area(points) < 0:
        points = points[::-1].copy()
    return mf.CrossSection([points])


def difference_area(a, b):
    return abs((a - b).area()) + abs((b - a).area())


def sweep_points(script, name):
    match = re.search(rf"^{name} = sweep path=(\[.*?\]) radius=([0-9.]+)", script, re.M)
    if match is None:
        raise AssertionError(f"Missing mock wire: {name}")
    return np.asarray(json.loads(match.group(1)), dtype=float), float(match.group(2))


def sampled_minimum_radius(points):
    a, b = points[1:-1] - points[:-2], points[2:] - points[1:-1]
    c = points[2:] - points[:-2]
    denominator = np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) * np.linalg.norm(c, axis=1)
    valid = denominator > 1e-10
    curvature = 2 * np.linalg.norm(np.cross(a[valid], b[valid]), axis=1) / denominator[valid]
    return 1 / curvature.max()


class DirectSliderCloverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCENE.read_text(encoding="utf-8")
        cls.builds = {p: built(cls.script, p) for p in (-0.6, 0.0, 0.6)}
        cls.objects = {p: {o.name: o for o in b.visible_solids()} for p, b in cls.builds.items()}
        cls.solids = {p: {name: obj.manifold for name, obj in objs.items()}
                      for p, objs in cls.objects.items()}
        cls.layout_script = LAYOUT.read_text(encoding="utf-8")
        cls.layouts = {p: built(cls.layout_script, p) for p in (-0.6, 0.6)}
        cls.layout = {o.name: o.manifold for o in cls.layouts[-0.6].visible_solids()}
        cls.outline = largest_polygon(cls.solids[0.0]["крышка_клевера"].slice(-12.3))

    def test_scene_builds_as_expected_without_pcb_or_button_mechanism(self):
        self.assertEqual(len(ASSEMBLY), 23)
        for p, solids in self.solids.items():
            self.assertEqual(solids.keys(), ASSEMBLY)
            for name, part in solids.items():
                with self.subTest(p=p, solid=name):
                    self.assertEqual(part.status(), mf.Error.NoError)
                    self.assertEqual(len(part.decompose()), 1)
                    self.assertGreater(part.volume(), 0)
        self.assertNotIn("макет_платы", ASSEMBLY)
        self.assertNotIn("кнопка", ASSEMBLY)
        self.assertEqual(self.objects[0.0]["крышка_клевера"].color.lower(), "#206640")

    def test_presets_moves_and_assumed_led_indicator(self):
        b = self.builds[-0.6]
        self.assertEqual(b.scene.presets, {"left": {"slider_pos": -0.6}, "right": {"slider_pos": 0.6}})
        meta = b.scene.param_meta["slider_pos"]
        self.assertEqual((meta["min"], meta["max"], meta["step"]), (-0.6, 0.6, 1.2))
        for p in (-0.6, 0.0, 0.6):
            scene = self.builds[p].scene
            self.assertAlmostEqual(scene.params["drive_pos"], -p)
            self.assertAlmostEqual(scene.params["switch_pos"], -p * 5 / 6)
            for name, expected_x in (("вилка_рычажка", -p), ("наружный_рычажок", -p),
                                     ("макет_штатного_рычага", -p * 5 / 6)):
                box = self.solids[p][name].rotate([0, 0, -45]).bounding_box()
                with self.subTest(p=p, part=name):
                    self.assertAlmostEqual((box[0] + box[3]) / 2, expected_x, delta=1e-5)
        # The preview ON/OFF mapping is explicitly assumed, not measured.
        for p, expected in ((-0.6, 0.0), (0.6, 0.65)):
            self.assertAlmostEqual(self.objects[p]["макет_LED"].emissive_strength, expected)
            gltf, _ = _glb_read(self.builds[p].glb())
            mat = {m["name"]: m for m in gltf["materials"]}["mat_макет_LED"]
            self.assertEqual(mat["extensions"]["KHR_materials_emissive_strength"]["emissiveStrength"], expected)

    def test_symmetric_flower_and_model_dimensions(self):
        np.testing.assert_allclose(self.outline.bounds(), [-28.5, -28.5, 28.5, 28.5], atol=1e-5)
        self.assertAlmostEqual(self.outline.area(), 2486.642, delta=0.03)
        for angle in (90, 180, 270):
            self.assertLess(difference_area(self.outline, self.outline.rotate(angle)), 1e-5)
        solids = self.solids[0.0]
        top = solids["лист_верх"].slice(2.5)
        for i, direction in enumerate(("верх", "лево", "низ", "право")):
            leaf = solids[f"лист_{direction}"].slice(2.5)
            self.assertLess(difference_area(top.rotate(90 * i), leaf), 1e-5)
            self.assertLess(abs((leaf.offset(2.1, mf.JoinType.Round, 2, 96) - self.outline).area()), 1e-5)
        for names, expected in ((["корпус_клевера", "крышка_клевера"], [57, 65, 16.3]),
                                (["корпус_клевера", "крышка_клевера", "наружный_рычажок"], [57, 65, 17.4]),
                                (list(solids), [57, 65, 23.9])):
            boxes = [solids[n].bounding_box() for n in names]
            size = [max(b[i + 3] for b in boxes) - min(b[i] for b in boxes) for i in range(3)]
            np.testing.assert_allclose(size, expected, atol=0.01)
        # The centred ear is intentionally excluded from rotational symmetry.

    def test_marked_axial_margins_are_nearly_equal(self):
        solids = self.solids[0.0]
        outer = self.outline.rotate(-45)
        names = HOLDER | {"плюс_отсека", "минус_отсека"}
        projected = [solids[n].rotate([0, 0, -45]).project() for n in sorted(names)]
        parts = projected[0]
        for section in projected[1:]:
            parts += section
        axis = mf.CrossSection.square([0.0001, 70], True)
        a, b = (outer ^ axis).bounds(), (parts ^ axis).bounds()
        lower, upper = b[1] - a[1], a[3] - b[3]
        self.assertAlmostEqual(lower, 3.649, delta=0.01)
        self.assertAlmostEqual(upper, 3.699, delta=0.01)
        self.assertLess(abs(lower - upper), 0.06)
        # These are selected 2D axial margins, not wall-thickness guarantees.

    def test_nominal_pairwise_intersections(self):
        junction = frozenset(("плюс_отсека", "макет_резистора"))
        for p, solids in self.solids.items():
            for (na, a), (nb, b) in combinations(solids.items(), 2):
                with self.subTest(p=p, a=na, b=nb):
                    overlap = volume(a, b)
                    if frozenset((na, nb)) == junction:
                        self.assertGreater(overlap, 0)
                        self.assertLess(overlap, 0.001)  # tiny illustrative endpoint
                    else:
                        self.assertLess(overlap, 1e-6)

    def test_slot_is_through_lid_and_nominal_end_stop_exists(self):
        solids = self.solids[0.0]
        lid = solids["крышка_клевера"].rotate([0, 0, -45])
        stem = solids["вилка_рычажка"].rotate([0, 0, -45])
        region = mf.CrossSection.square([6, 4], True).translate([0, 11.25])
        for z in (-13.2, -12.3, -11.4):
            hole = region - lid.slice(z)
            np.testing.assert_allclose(hole.bounds(), [-2.2, 9.85, 2.2, 12.65], atol=1e-5)
            self.assertAlmostEqual(hole.area(), 12.23, delta=0.01)
        # Even with the shaft in place there is open area; it is not a seal.
        self.assertGreater((hole - stem.slice(-11.4)).area(), 6.0)
        for dx in (-0.69, 0.69):
            self.assertLess(volume(local_shift(solids["вилка_рычажка"], dx=dx), solids["крышка_клевера"]), 1e-6)
        for dx in (-0.71, 0.71):
            self.assertGreater(volume(local_shift(solids["вилка_рычажка"], dx=dx), solids["крышка_клевера"]), 0.04)
        # Mock endpoint is ±0.6; there is ~0.1 mm extra travel to the ideal
        # slot end. This does NOT guarantee protection of the real switch.

    def test_fork_contacts_both_sides_with_nominal_play(self):
        for p, pushed_local_dx in ((-0.6, -0.01), (0.6, 0.01)):
            fork = self.solids[p]["вилка_рычажка"]
            tab = self.solids[p]["макет_штатного_рычага"]
            self.assertLess(volume(fork, tab), 1e-6)
            self.assertGreater(volume(fork, local_shift(tab, dx=pushed_local_dx)), 0.03)
            self.assertLess(volume(fork, local_shift(tab, dx=-pushed_local_dx)), 1e-6)
        fork = self.solids[0.0]["вилка_рычажка"]
        tab = self.solids[0.0]["макет_штатного_рычага"]
        for dx in (-0.09, 0.09):
            self.assertLess(volume(fork, local_shift(tab, dx=dx)), 1e-6)
        for dx in (-0.11, 0.11):
            self.assertGreater(volume(fork, local_shift(tab, dx=dx)), 0.03)
        # Moving the fixed tab virtually into the fork reveals opposing faces;
        # this is not a force, friction or physical latch test.

    def test_forward_and_reverse_paths_with_ideal_backlash(self):
        center = self.solids[0.0]
        moving = ("вилка_рычажка", "наружный_рычажок", "макет_винта_ручки")
        fixed = ASSEMBLY - set(moving) - {"макет_штатного_рычага"}
        for travel in ("forward", "reverse"):
            positions = np.linspace(-0.6, 0.6, 61) if travel == "forward" else np.linspace(0.6, -0.6, 61)
            for p in positions:
                # Screen-positive is local-X negative in the rear holder view.
                # Each direction starts from the corresponding end and takes
                # up the 0.2 mm total play before pushing the mock tab.
                q = max(-0.5, p - 0.1) if travel == "forward" else min(0.5, p + 0.1)
                tab = local_shift(center["макет_штатного_рычага"], dx=-q)
                for name in moving:
                    part = local_shift(center[name], dx=-p)
                    with self.subTest(travel=travel, p=p, part=name, other="tab"):
                        self.assertLess(volume(part, tab), 1e-6)
                    for other in fixed:
                        with self.subTest(travel=travel, p=p, part=name, other=other):
                            self.assertLess(volume(part, center[other]), 1e-6)
                for other in fixed:
                    with self.subTest(travel=travel, p=p, part="tab", other=other):
                        self.assertLess(volume(tab, center[other]), 1e-6)
        # This is a sampled kinematic idealization. Forma's static intermediate
        # poses use interpolation, not this history-dependent contact model.

    def test_axial_retention_and_sampled_assembly_path(self):
        for p in (-0.6, 0.0, 0.6):
            s = self.solids[p]
            fork, handle, lid = s["вилка_рычажка"], s["наружный_рычажок"], s["крышка_клевера"]
            # Tapered shoulder resists complete withdrawal in the nominal mesh.
            self.assertLess(volume(fork.translate([0, 0, -0.2]), lid), 1e-6)
            self.assertGreater(volume(fork.translate([0, 0, -0.6]), lid), 0.04)
            self.assertLess(volume(handle.translate([0, 0, 0.09]), lid), 1e-6)
            self.assertGreater(volume(handle.translate([0, 0, 0.11]), lid), 0.08)
            # The socket floor seats against the stem before the handle can
            # reach the lid in this rigid, perfect-dimensions idealization.
            self.assertGreater(volume(handle.translate([0, 0, 0.01]), fork), 0.04)
            for dz in (0, 0.1, 0.5, 1, 2, 4):
                self.assertLess(volume(fork.translate([0, 0, dz]), lid), 1e-6)
            for dz in (-3, -1, -0.2, -0.05, 0):
                self.assertLess(volume(handle.translate([0, 0, dz]), lid), 1e-6)
                self.assertLess(volume(handle.translate([0, 0, dz]), fork), 1e-6)
                screw = s["макет_винта_ручки"].translate([0, 0, dz])
                self.assertLess(volume(screw, handle), 1e-6)
                self.assertLess(volume(screw, fork), 1e-6)
        # Remove the cover, fork, handle and screw together along -Z in the
        # ideal model. No hardware deformation or screw unthreading simulated.
        fixed = ("корпус_клевера", "макет_отсека", "макет_крышечки",
                 "макет_штатного_рычага", "плюс_отсека", "минус_отсека", "макет_резистора")
        for p in (-0.6, 0.6):
            s = self.solids[p]
            for dz in (0, -0.2, -0.5, -1, -2, -5, -10):
                for moving in COVER:
                    for other in fixed:
                        with self.subTest(p=p, dz=dz, moving=moving, other=other):
                            self.assertLess(volume(s[moving].translate([0, 0, dz]), s[other]), 1e-6)

    def test_holder_shelf_and_pads_are_only_nominal(self):
        s = self.solids[0.0]
        holder, body, lid, cap = (s[n] for n in ("макет_отсека", "корпус_клевера", "крышка_клевера", "макет_крышечки"))
        np.testing.assert_allclose(holder.rotate([0, 0, -45]).bounding_box(),
                                   [-11.5, -21.1, -10, 11.5, 9.9, -4], atol=1e-5)
        self.assertGreater(volume(holder.translate([0, 0, 0.01]), body) / 0.01, 500)
        pads = lid.translate([0, 0, 0.06]) ^ holder
        for x in (-10.65, 10.65):
            for y in (7.2, 9.0):
                region = mf.Manifold.cube([1.7, 1.7, 1], True).translate([x, y, -10]).rotate([0, 0, 45])
                self.assertGreater(volume(pads, region) / 0.01, 1.5)
        self.assertLess(volume(lid.translate([0, 0, 0.06]), cap), 1e-6)
        for dx, dy in ((-0.25, 0), (0.25, 0), (0, -0.25), (0, 0.25)):
            self.assertLess(volume(body, local_shift(holder, dx, dy)), 1e-6)
        # Mock cap can be removed downwards after the outer lid is gone; the
        # actual factory lid may have clips/hinges and a different opening path.
        for dz in (-0.1, -1, -4):
            self.assertLess(volume(cap.translate([0, 0, dz]), body), 1e-6)
            self.assertLess(volume(cap.translate([0, 0, dz]), holder), 1e-6)

    def test_direct_mock_wiring_graph_and_tight_bends(self):
        paths = {}
        for name, radius in (("плюс_отсека_мест", 0.35), ("минус_отсека_мест", 0.35),
                             ("анод_LED_мест", 0.22), ("катод_LED_мест", 0.22)):
            points, actual_radius = sweep_points(self.script, name)
            self.assertAlmostEqual(actual_radius, radius)
            bend = sampled_minimum_radius(points)
            self.assertGreater(bend, 0.9)
            self.assertLess(bend, 1.4)  # still tight, not a real-wire specification
            paths[name] = points
        np.testing.assert_allclose(paths["плюс_отсека_мест"][0], [5.9, 9.9, -7.3])
        np.testing.assert_allclose(paths["минус_отсека_мест"][0], [4.4, 9.9, -7.3])
        np.testing.assert_allclose(paths["плюс_отсека_мест"][-1], [-2, 7, -2.7])
        np.testing.assert_allclose(paths["анод_LED_мест"][0], [-2, 4, -2.7])
        np.testing.assert_allclose(paths["минус_отсека_мест"][-1], paths["катод_LED_мест"][0])
        self.assertIn('резистор_мест = sweep path=[[-2,4,-2.7],[-2,7,-2.7]]', self.script)
        s = self.solids[0.0]
        for name in ("плюс_отсека", "минус_отсека"):
            self.assertGreater(volume(local_shift(s[name], dy=-0.01), s["макет_отсека"]), 0.001)
        # Leads, joints, electrical polarity and insulation must be checked on
        # the real parts; a coincident endpoint is not a soldering procedure.

    def test_visibility_controls_and_layout_synchronization(self):
        opened = self.script
        for name in COVER:
            directive = f"# hide {name}\n"
            self.assertEqual(opened.count(directive), 1)
            opened = opened.replace(directive, f"hide {name}\n")
        self.assertEqual({o.name for o in built(opened).visible_solids()}, ASSEMBLY - COVER)
        self.assertEqual(self.layout_script, layout_content(self.script))
        expected = {"на_столе_корпус_клевера", "на_столе_крышка", "на_столе_вилка", "на_столе_ручка",
                    *(f"на_столе_лист_{d}" for d in DIRECTIONS)}
        self.assertEqual(self.layout.keys(), expected)
        for name, part in self.layout.items():
            with self.subTest(part=name):
                self.assertAlmostEqual(part.bounding_box()[2], 0, delta=1e-5)
                self.assertEqual(part.status(), mf.Error.NoError)
                self.assertEqual(len(part.decompose()), 1)
        for (na, a), (nb, b) in combinations(self.layout.items(), 2):
            with self.subTest(a=na, b=nb):
                self.assertLess(volume(a, b), 1e-6)
        for source in ("корпус_клевера", *sorted(LEAVES)):
            expected_part = self.solids[-0.6][source].rotate([180, 0, 0]).translate([-36, 0, 3])
            actual = self.layout[f"на_столе_{source}"]
            self.assertLess(abs((actual - expected_part).volume()) + abs((expected_part - actual).volume()), 1e-6)
        other = {o.name: o.manifold for o in self.layouts[0.6].visible_solids()}
        for name, part in self.layout.items():
            self.assertLess(abs((part - other[name]).volume()) + abs((other[name] - part).volume()), 1e-6)
        boxes = [part.bounding_box() for part in self.layout.values()]
        size = [max(b[i + 3] for b in boxes) - min(b[i] for b in boxes) for i in range(3)]
        np.testing.assert_allclose(size, [131, 67.7, 14.3], atol=0.01)

    def test_recorded_cura_probe_is_diagnostic_only(self):
        data = json.loads(PROBE.read_text(encoding="utf-8"))
        self.assertTrue(data["diagnostic_only"].startswith("NOT FOR PRINTING"))
        self.assertEqual(data["settings"]["layer_height"], 0.2)
        self.assertEqual(data["settings"]["machine_nozzle_size"], 0.4)
        self.assertEqual(data["settings"]["support_type"], "everywhere")
        self.assertEqual(data["settings"]["support_angle"], 50)
        for name, layers in (("body", 71), ("lid", 16), ("fork", 37), ("handle", 5)):
            with self.subTest(part=name):
                case = data["cases"][name]
                self.assertRegex(case["source_mesh_sha256"], r"^[0-9a-f]{64}$")
                self.assertEqual(case["layer_count"], layers)
                self.assertEqual(case["warnings"], [])
                self.assertEqual(case["support_layers"], [])
                self.assertEqual(case["segment_counts"].get("SUPPORT", 0), 0)
                self.assertGreater(case["segment_counts"]["WALL-OUTER"], 0)
        # A generic empty-support result does not prove actual printability.

    @unittest.skipIf(lib3mf is None, "install lib3mf for an independent 3MF check")
    def test_independent_3mf_readback_of_experimental_layout(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "layout-not-for-printing.3mf"
            path.write_bytes(export_3mf(self.layouts[-0.6].visible_solids()))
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
        # lib3mf is not Bambu Studio, a multicolour slice or a physical print.


if __name__ == "__main__":
    unittest.main()
