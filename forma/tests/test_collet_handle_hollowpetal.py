"""Hollow-petal collet handle checks; 1.20 mm wall is a CAD assumption."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import unittest

import manifold3d as mf

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from forma.run import build  # noqa: E402
import export_collet_handle_hollowpetal as exporter  # noqa: E402
import make_collet_handle_hollowpetal as maker  # noqa: E402
import make_collet_handle_bumpswap as bumpswap  # noqa: E402


def build_objects(path: Path, text: str | None = None):
    result = build(text if text is not None else path.read_text(encoding="utf-8"),
                   base_dir=path.parent, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return {obj.name: obj for obj in result.visible_solids()}


def probe(manifold, x: float, y: float, z: float, size: float = 0.1) -> float:
    cube = mf.Manifold.cube([size, size, size], True).translate([x, y, z])
    return mf.Manifold.batch_boolean(
        [manifold, cube], mf.OpType.Intersect).volume()


class HollowPetalColletHandleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly = build_objects(maker.ASSEMBLY)
        cls.plate = build_objects(maker.PRINT_PLATE)
        cls.body = cls.assembly["ручка"].manifold
        cls.cap = cls.assembly["колпачок_сборка"].manifold
        cls.bumpswap = build_objects(bumpswap.ASSEMBLY)["ручка"].manifold
        cls.report = exporter.validate()
        cls.reimport = exporter.verify_3mf_geometry(
            exporter.PRINT_3MF.read_bytes())

    def test_sources_and_3mf_are_current(self):
        for path, expected in maker.outputs().items():
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_text(encoding="utf-8"), expected)
        self.assertTrue(exporter.PRINT_3MF.is_file())
        saved = json.loads(exporter.REPORT.read_text(encoding="utf-8"))
        self.assertEqual(saved["guard_waffle_recesses"], 0)
        self.assertEqual(saved["decorative_worm_solids"], 0)
        self.assertEqual(saved["handle_volume_mm3"],
                         self.report["handle_volume_mm3"])
        self.assertEqual(saved["cap_volume_mm3"],
                         self.report["cap_volume_mm3"])

    def test_nut_guard_and_cap_are_preserved(self):
        box = self.body.bounding_box()
        self.assertAlmostEqual(box[5], 94.0, delta=1e-6)
        self.assertAlmostEqual(box[3] - box[0], 21.0, delta=1e-6)
        self.assertGreater(box[4] - box[1], 18.3)
        self.assertLess(box[4] - box[1], 19.0)
        self.assertGreater(self.report["thread_measured_max_diameter_mm"],
                           13.9)
        self.assertLessEqual(self.report["thread_measured_max_diameter_mm"],
                             14.0001)
        self.assertAlmostEqual(self.cap.volume(), 2560.9116697382074,
                               delta=1e-6)
        self.assertEqual(len(self.cap.to_mesh().tri_verts), 9652)
        cap_box = self.cap.bounding_box()
        self.assertAlmostEqual(cap_box[3] - cap_box[0], 19.0, delta=0.03)
        self.assertAlmostEqual(cap_box[5] - cap_box[2], 26.0, delta=1e-6)

    def test_hollow_petal_wall_and_open_cavity(self):
        self.assertIn("полость_лепестков = lathe", maker.common_geometry())
        self.assertIn("полость_лепестков", maker.common_geometry())
        self.assertAlmostEqual(maker.PETAL_WALL, 1.20)
        self.assertEqual(self.report["petal_wall_thickness_mm"], 1.20)
        self.assertAlmostEqual(
            self.report["petal_cavity_start_z_mm"], 83.20)
        self.assertAlmostEqual(
            self.report["petal_cavity_full_wall_from_z_mm"], 84.20)
        self.assertAlmostEqual(
            self.report["petal_cavity_removed_mm3"],
            200.515682, delta=0.01)
        self.assertAlmostEqual(self.report["handle_volume_mm3"],
                               10095.280921, delta=1e-5)
        # The central bore stays unchanged below the cavity, grows smoothly
        # through the lead-in and reaches the open tip above Z84.2.
        self.assertAlmostEqual(
            2 * exporter.section_radii(self.body, 80.0)[0],
            3.9231566667549354, delta=1e-5)
        self.assertLess(exporter.section_radii(self.body, 83.5)[0],
                        exporter.section_radii(self.body, 84.2)[0])
        self.assertGreater(exporter.section_radii(self.body, 93.9)[0],
                           2.2)
        self.assertLess(exporter.section_radii(self.body, 93.9)[0],
                        exporter.section_radii(self.body, 93.9)[1])
        for z in (84.2, 85.0, 86.0, 88.0, 90.0, 92.0, 93.0, 93.9):
            inner, outer = exporter.section_radii(self.body, z)
            self.assertAlmostEqual(outer - inner, maker.PETAL_WALL,
                                   delta=0.02)
        # The thread roots below Z83.2 stay solid.  Nothing is cut into the
        # exterior: the outer cone radius is unchanged by the cavity.
        self.assertLess(exporter.section_radii(self.body, 82.0)[0],
                        2.01)
        self.assertAlmostEqual(
            exporter.section_radii(self.body, 93.9)[1],
            3.52273028895745, delta=1e-5)
        # External surface is identical to bumpswap; only inner material
        # was removed.  Compare at the cavity start, lead-in, cone and tip.
        for z in (80.0, 83.2, 84.2, 86.0, 88.0, 90.0, 92.0, 93.9):
            self.assertAlmostEqual(
                exporter.section_radii(self.body, z)[1],
                exporter.section_radii(self.bumpswap, z)[1], delta=1e-6)
        self.assertIn("open", self.report["petal_cavity"])
        self.assertIn("no sealed voids", self.report["petal_cavity"])

    def test_cavity_does_not_open_slotted_side_or_root(self):
        text = maker.common_geometry()
        self.assertLess(text.index("полость_лепестков = lathe"),
                        text.index("ручка_после_прорезей = difference"))
        # Probe inside the nominal wall: material must remain there.  Probe
        # inside the cavity: it must be empty.  The probes lie clear of the
        # narrow side slots and the upper flex groove.
        z = 88.0
        inner, outer = exporter.section_radii(self.body, z)
        angle = math.radians(30.0)  # between the 0/120/240-degree slots
        wall_x = (inner + 0.55) * math.cos(angle)
        wall_y = (inner + 0.55) * math.sin(angle)
        cavity_x = (inner - 0.35) * math.cos(angle)
        cavity_y = (inner - 0.35) * math.sin(angle)
        self.assertGreater(probe(self.body, wall_x, wall_y, z), 0.0009)
        self.assertEqual(probe(self.body, cavity_x, cavity_y, z), 0.0)
        # No through-hole at the cavity root; just below Z83.2 is solid at
        # the cavity radius.  The only designed opening is the existing
        # central bore.
        root_x = 2.3 * math.cos(angle)
        root_y = 2.3 * math.sin(angle)
        self.assertGreater(probe(self.body, root_x, root_y, 83.1), 0.0)
        self.assertIn("roots and thread stay solid",
                      self.report["petal_cavity"])

    def test_no_decorative_worms_remain(self):
        text = maker.common_geometry()
        self.assertNotIn("червяк", text.lower())
        self.assertEqual(self.report["decorative_worm_solids"], 0)
        self.assertFalse(any("worm" in key
                             for key in self.report["mesh_quality"]))

    def test_side_lines_and_grip_waffle_are_preserved(self):
        self.assertLess(self.report["side_groove_nominal_width_mm"], 1.8)
        self.assertGreater(self.report["side_groove_nominal_width_mm"], 1.4)
        self.assertAlmostEqual(self.report["side_groove_depth_mm"], 0.55,
                               delta=0.01)
        self.assertGreaterEqual(
            self.report["side_groove_remaining_wall_mm"], 2.2)
        for z in (2.0, 10.0, 30.0, 55.0, 63.0):
            self.assertLess(exporter.radius_at_angle(self.body, z, 0.0),
                            maker._surface_x(z) - 0.4)
        text = maker.common_geometry()
        self.assertEqual(
            sum(" = box size=[2,1.6,2] at=" in line
                for line in text.splitlines()), 170)
        self.assertEqual(
            sum(" = box size=[0.5,0.5,0.45] at=" in line
                for line in text.splitlines()), 0)
        self.assertNotIn("гарда_с_вафлей = difference", text)

    def test_limiter_spheres_are_swapped_and_lower_is_larger(self):
        self.assertAlmostEqual(self.report["petal_limiter_lower_radius_mm"],
                               1.4)
        self.assertAlmostEqual(self.report["petal_limiter_upper_radius_mm"],
                               1.2)
        self.assertGreater(self.report["petal_limiter_lower_radius_mm"],
                           self.report["petal_limiter_upper_radius_mm"])
        self.assertGreater(self.report["petal_limiter_upper_radius_mm"], 0.7)
        # Lower R1.4 tip is Y=-0.6 and upper R1.2 tip is Y=-0.4.  The
        # opposite wall remains at Y=-0.8, leaving 0.2/0.4 mm nominal gaps.
        self.assertGreater(probe(self.body, 4.4, -0.55, 74.5), 0.0)
        self.assertEqual(probe(self.body, 4.4, -0.65, 74.5), 0.0)
        self.assertGreater(probe(self.body, 4.4, -0.3, 78.5), 0.0)
        self.assertEqual(probe(self.body, 4.4, -0.45, 78.5), 0.0)
        self.assertAlmostEqual(self.report["petal_limiter_lower_gap_mm"],
                               0.2)
        self.assertAlmostEqual(self.report["petal_limiter_upper_gap_mm"],
                               0.4)

    def test_root_groove_is_removed_and_root_is_solid(self):
        text = maker.common_geometry()
        self.assertNotIn("канавка_корня_лепестков = lathe", text)
        self.assertEqual(self.report["flex_root_groove_removed_mm3"], 0.0)
        # The former cutter location at R2.2/Z71.45 is now solid material.
        self.assertGreater(probe(self.body, 2.2, 0.0, 71.45), 0.0)
        self.assertGreater(
            probe(self.body, 2.2 * math.cos(math.pi / 3),
                  2.2 * math.sin(math.pi / 3), 72.4), 0.0)

    def test_flex_groove_starts_above_first_two_thread_turns(self):
        text = maker.common_geometry()
        self.assertIn("канавка_резьбы_лепестков = spring", text)
        self.assertIn("at=[0,0,z_thread_start+3.6]", text)
        self.assertEqual(self.report["flex_thread_groove_start_z_mm"], 76.6)
        self.assertEqual(self.report["flex_thread_solid_turns_at_root"], 2.0)
        self.assertAlmostEqual(
            self.report["flex_thread_groove_removed_mm3"],
            6.122191, delta=1e-5)
        # Same thread phase two turns later: lower groove is absent while
        # material between upper grooves remains.
        g60x = 2.05 * math.cos(math.pi / 3)
        g60y = 2.05 * math.sin(math.pi / 3)
        a60x = 2.2 * math.cos(math.pi / 3)
        a60y = 2.2 * math.sin(math.pi / 3)
        self.assertGreater(probe(self.body, g60x, g60y, 75.333333, 0.02), 0.0)
        self.assertEqual(probe(self.body, g60x, g60y, 79.333333, 0.02), 0.0)
        self.assertGreater(probe(self.body, a60x, a60y, 80.333333, 0.02), 0.0)

    def test_skirt_gussets_and_slot_bottoms_are_reinforced(self):
        self.assertAlmostEqual(self.report["base_skirt_radial_reach_mm"], 0.60)
        self.assertAlmostEqual(self.report["base_skirt_height_mm"], 1.2)
        self.assertIn("0.62 mm external radial reach", self.report["gussets"])
        self.assertIn("1.8 mm leg height", self.report["gussets"])
        self.assertIn("1.8 mm thick", self.report["gussets"])
        self.assertAlmostEqual(self.report["slot_bottom_z_mm"], 71.8)
        self.assertAlmostEqual(
            self.report["base_fillet_section_radius_at_z71_25_mm"],
            7.233707, delta=1e-5)
        self.assertGreater(self.report["gusset_section_max_radius_mm"], 7.35)
        self.assertLess(self.report["gusset_section_max_radius_mm"], 7.50)
        # Rounded slot bottom is present at its new lower level.
        self.assertGreater(probe(self.body, 4.0, 0.0, 71.7), 0.0)
        self.assertEqual(probe(self.body, 4.0, 0.0, 71.9), 0.0)
        self.assertGreater(probe(self.body, 4.0, 0.7, 72.1), 0.0)
        # Cap remains clear of the larger root, with no unintended overlap.
        self.assertGreaterEqual(self.report["cap_entry_clearance_mm"], 0.14)
        self.assertGreaterEqual(
            self.report["gusset_entry_clearance_mm"], 0.10)
        self.assertAlmostEqual(
            self.report["volume_change_vs_clean_mm3"],
            -175.98682103828833, delta=1e-5)
        self.assertAlmostEqual(
            self.report["volume_change_vs_bumpswap_mm3"],
            -200.51568226556083, delta=1e-5)

    def test_cap_thread_is_smaller_and_remains_clear(self):
        self.assertAlmostEqual(
            self.report["cap_thread_base_diameter_mm"], 15.30)
        self.assertAlmostEqual(
            self.report["cap_thread_diameter_reduction_mm"], 0.10)
        self.assertAlmostEqual(self.report["cap_channel_radius_mm"], 6.95)
        # Tighter than the former 0.05484 mm gap, but still strictly positive.
        self.assertAlmostEqual(
            self.report["thread_to_cap_min_gap_mm"],
            0.020753, delta=1e-5)
        self.assertGreater(self.report["thread_to_cap_min_gap_mm"], 0.015)
        self.assertLess(self.report["thread_to_cap_min_gap_mm"], 0.05)

    def test_cap_cone_is_smaller_than_petal_tip_and_closes_petals(self):
        self.assertAlmostEqual(self.report["cap_cone_pinch_mm"], 0.55)
        self.assertAlmostEqual(
            self.report["cap_cone_tip_nominal_diameter_mm"], 5.90)
        self.assertAlmostEqual(
            self.report["petal_tip_nominal_diameter_mm"], 7.00)
        self.assertAlmostEqual(
            self.report["cap_cone_nominal_diametral_interference_mm"],
            1.10)
        self.assertLess(
            self.report["cap_cone_measured_diameter_at_z93_9_mm"],
            self.report["petal_tip_measured_diameter_at_z93_9_mm"])
        self.assertAlmostEqual(
            self.report["cap_cone_measured_diameter_at_z93_9_mm"],
            5.956877, delta=1e-5)
        self.assertAlmostEqual(
            self.report["petal_tip_measured_diameter_at_z93_9_mm"],
            7.045461, delta=1e-5)
        self.assertAlmostEqual(
            self.report["cap_cone_measured_diametral_interference_mm"],
            1.088584, delta=1e-5)
        self.assertAlmostEqual(
            self.report["cap_cone_radial_interference_mm"],
            0.544292, delta=1e-5)

    def test_threads_and_only_clamping_cone_intersect(self):
        self.assertGreater(self.report["thread_to_cap_min_gap_mm"], 0.015)
        self.assertGreater(self.report["assembly_interference_mm3"], 1.0)
        self.assertLess(self.report["assembly_interference_mm3"], 100.0)
        self.assertGreater(self.report["assembly_interference_z_min_mm"],
                           83.0)
        self.assertAlmostEqual(
            self.report["cap_cone_radial_interference_mm"], 0.55, delta=0.02)

    def test_reimported_3mf_meshes_are_watertight_and_clean(self):
        self.assertEqual(self.reimport["print_plate_overlap_mm3"], 0.0)
        self.assertGreater(self.reimport["assembly_interference_mm3"], 1.0)
        self.assertLess(self.reimport["assembly_interference_mm3"], 100.0)
        self.assertGreater(self.reimport["assembly_interference_z_min_mm"],
                           83.0)
        self.assertEqual(len(self.reimport["parts"]), 2)
        for values in self.reimport["parts"].values():
            self.assertGreater(values["triangles"], 1000)
            self.assertGreater(values["min_area_mm2"], 1e-10)
            self.assertEqual(values["degenerate_triangles"], 0)
            self.assertEqual(values["duplicate_triangles"], 0)
            self.assertGreater(values["volume_mm3"], 0.0)
        body_values = self.reimport["parts"][
            exporter.NAMES["на_столе_ручка"]]
        cap_values = self.reimport["parts"][
            exporter.NAMES["на_столе_колпачок"]]
        self.assertAlmostEqual(body_values["volume_mm3"],
                               self.report["handle_volume_mm3"], delta=0.02)
        self.assertAlmostEqual(cap_values["volume_mm3"],
                               self.report["cap_volume_mm3"], delta=0.02)

    def test_print_plate_and_mesh_quality(self):
        self.assertEqual(set(self.plate), set(exporter.NAMES))
        for obj in self.plate.values():
            self.assertAlmostEqual(obj.manifold.bounding_box()[2], 0.0,
                                   delta=1e-6)
            self.assertEqual(len(obj.manifold.decompose()), 1)
        self.assertGreater(
            self.plate["на_столе_колпачок"].manifold.bounding_box()[0],
            30.0)
        quality = self.report["mesh_quality"]
        for values in quality.values():
            self.assertEqual(values["degenerate_below_1e-10_mm2"], 0)
            self.assertEqual(values["duplicate_triangles"], 0)
        self.assertLess(quality["body_all"]["max_shared_edge_dihedral_deg"],
                        150.0)
        self.assertLess(quality["cap_all"]["max_shared_edge_dihedral_deg"],
                        150.0)
        self.assertLess(quality["solid_root_zone"][
            "max_shared_edge_dihedral_deg"], 90.0)
        self.assertLess(quality["upper_flex_thread_groove"][
            "max_shared_edge_dihedral_deg"], 110.0)
        self.assertLess(quality["body_skirt_clear_of_slots"][
            "max_shared_edge_dihedral_deg"], 90.0)


if __name__ == "__main__":
    unittest.main()