"""Gyroid-petal handle with a real removable threaded cleaning base."""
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
import export_collet_handle_screwbase as exporter  # noqa: E402
import make_collet_handle_gyroidpetal as gyroid  # noqa: E402
import make_collet_handle_screwbase as maker  # noqa: E402


def build_objects(path: Path):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent,
                   analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return {obj.name: obj for obj in result.visible_solids()}


def boolean_volume(items, operation):
    return mf.Manifold.batch_boolean(list(items), operation).volume()


def trim(manifold, z_min, z_max):
    return manifold.trim_by_plane((0, 0, 1), z_min).trim_by_plane(
        (0, 0, -1), -z_max)


class ScrewBaseColletHandleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly = build_objects(maker.ASSEMBLY)
        cls.plate = build_objects(maker.PRINT_PLATE)
        cls.body = cls.assembly["ручка_готовая"].manifold
        cls.base_cap = cls.assembly["крышка_основания"].manifold
        cls.top_cap = cls.assembly["колпачок_сборка"].manifold
        cls.base, cls.shell, cls.direct, cls.cavities, cls.lattices, \
            cls.bridge_sets = gyroid.make_body()
        cls.report = exporter.validate()
        cls.reimport = exporter.verify_3mf_geometry(
            exporter.PRINT_3MF.read_bytes())

    def test_sources_3mf_and_report_are_current(self):
        for path, expected in maker.outputs().items():
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_text(encoding="utf-8"), expected)
        objects = {
            name: obj.manifold for name, obj in self.plate.items()
        }
        data = exporter.make_screwbase_3mf(
            objects["на_столе_ручка"],
            objects["на_столе_колпачок"],
            objects["на_столе_крышка_основания"],
        )
        self.assertEqual(exporter.PRINT_3MF.read_bytes(), data)
        saved = json.loads(exporter.REPORT.read_text(encoding="utf-8"))
        self.assertEqual(saved["removable_base"],
                         self.report["removable_base"])
        self.assertEqual(saved["body_volume_mm3"],
                         self.report["body_volume_mm3"])
        self.assertEqual(saved["base_cap_volume_mm3"],
                         self.report["base_cap_volume_mm3"])
        self.assertEqual(saved["reimport_3mf"], self.reimport)

    def test_cap_is_the_same_actual_diameter_as_former_sole(self):
        values = self.report["removable_base"]
        self.assertTrue(values["cap_head_matches_former_sole_exactly"])
        self.assertAlmostEqual(
            values["cap_max_diameter_mm"],
            values["former_sole_max_diameter_mm"], delta=1e-4)
        self.assertAlmostEqual(
            values["former_sole_max_diameter_mm"], 12.30000019, delta=1e-5)
        self.assertAlmostEqual(
            values["cap_head_xy_span_mm"][0],
            values["former_sole_xy_span_mm"][0], delta=1e-4)
        self.assertAlmostEqual(
            values["cap_head_xy_span_mm"][1],
            values["former_sole_xy_span_mm"][1], delta=1e-4)
        self.assertLess(values["boss_and_thread_max_diameter_mm"],
                        values["cap_max_diameter_mm"])
        self.assertAlmostEqual(values["cap_overall_height_mm"], 7.8)
        self.assertAlmostEqual(
            values["cap_head_volume_mm3"], 340.748068, delta=0.01)

    def test_real_cleaning_passage_is_open_and_has_wall(self):
        access = self.report["removable_base"]["cleaning_access"]
        self.assertAlmostEqual(access["minimum_clear_diameter_mm"], 8.0)
        self.assertTrue(access["larger_probe_blocked"])
        self.assertGreater(access["conservative_min_rim_wall_mm"], 1.0)
        probe = mf.Manifold.cylinder(
            20.0 - 2.8, maker.BASE_ACCESS_R, maker.BASE_ACCESS_R,
            128).translate([0, 0, 2.8])
        self.assertLess(
            boolean_volume([self.body, probe], mf.OpType.Intersect), 1e-6)
        larger = mf.Manifold.cylinder(15.8, 4.05, 4.05, 128).translate(
            [0, 0, 4.2])
        self.assertGreater(
            boolean_volume([self.body, larger], mf.OpType.Intersect), 1e-6)
        self.assertEqual(self.body.slice(3.01).num_contour(), 2)

    def test_thread_pair_is_clear_and_not_a_decorative_ring(self):
        values = self.report["removable_base"]
        thread = values["thread"]
        self.assertEqual(thread["hand"], "right")
        self.assertAlmostEqual(thread["pitch_mm"], 2.0)
        self.assertAlmostEqual(thread["turns"], 2.0)
        self.assertAlmostEqual(thread["cap_wire_mm"], 0.70)
        self.assertAlmostEqual(thread["body_groove_wire_mm"], 1.40)
        self.assertAlmostEqual(
            thread["cap_core_to_access_radial_clearance_mm"], 0.20)
        self.assertGreater(thread["crest_radial_clearance_mm"], 0.30)
        self.assertGreater(thread["min_gap_mm"], 0.10)
        self.assertGreater(thread["working_gap_mm"], 0.15)
        self.assertLess(
            boolean_volume([self.body, self.base_cap],
                           mf.OpType.Intersect), 1e-6)
        self.assertAlmostEqual(
            values["entry_relief"]["bottom_radius_mm"], 4.60)
        self.assertAlmostEqual(
            values["entry_relief"]["top_radius_mm"], 4.00)
        self.assertAlmostEqual(
            values["entry_relief"]["top_z_mm"], 4.20)

    def test_cap_unscrews_along_real_path_without_collision(self):
        check = self.report["removable_base"]["unscrewing_check"]
        self.assertEqual(check["sampled_poses"], 41)
        self.assertAlmostEqual(check["max_intersection_mm3"], 0.0)
        self.assertGreater(
            check["min_clearance_after_0_2_mm_start_mm"], 0.10)
        self.assertAlmostEqual(check["axial_travel_mm"], 5.0)
        self.assertAlmostEqual(check["final_axial_separation_mm"], 0.2)
        for index in range(21):
            travel = 5.0 * index / 20.0
            moved = self.base_cap.rotate(
                [0, 0, -180.0 * travel]).translate([0, 0, -travel])
            self.assertLess(
                boolean_volume([self.body, moved], mf.OpType.Intersect),
                1e-6)
        self.assertLess(
            self.base_cap.bounding_box()[5] - 5.0,
            self.body.bounding_box()[2])

    def test_three_independent_cavities_still_reach_the_roots(self):
        self.assertEqual(len(self.cavities), 3)
        self.assertEqual(self.report["petal_cavity_count"], 3)
        self.assertAlmostEqual(
            self.report["petal_cavity_total_mm3"],
            180.167718, delta=0.01)
        central = mf.Manifold.cylinder(
            94.0 - gyroid.CAVITY_BOTTOM_Z,
            gyroid.BORE_RADIUS, gyroid.BORE_RADIUS, 96).translate(
                [0, 0, gyroid.CAVITY_BOTTOM_Z])
        for index, cavity in enumerate(self.cavities):
            self.assertEqual(len(cavity.decompose()), 1)
            self.assertAlmostEqual(
                cavity.bounding_box()[2],
                gyroid.CAVITY_BOTTOM_Z, delta=0.01)
            self.assertGreater(cavity.bounding_box()[5], 89.5)
            self.assertLess(cavity.bounding_box()[5], 91.5)
            self.assertLess(
                boolean_volume([cavity, self.shell],
                               mf.OpType.Intersect), 1e-4)
            self.assertLess(
                boolean_volume([cavity, central],
                               mf.OpType.Intersect), 1e-6)
            for other in range(index):
                self.assertLess(
                    boolean_volume([cavity, self.cavities[other]],
                                   mf.OpType.Intersect), 1e-6)

    def test_real_gyroid_is_connected_and_fused_in_each_petal(self):
        self.assertEqual(len(self.lattices), 3)
        self.assertAlmostEqual(
            self.report["gyroid_total_mm3"],
            37.675248, delta=0.01)
        for index, lattice in enumerate(self.lattices):
            self.assertEqual(len(lattice.decompose()), 1)
            self.assertGreater(lattice.volume(), 10.0)
            self.assertLess(lattice.volume(), 16.0)
            self.assertLess(
                boolean_volume([lattice, self.body],
                               mf.OpType.Subtract), 1e-4)
            self.assertEqual(len(self.bridge_sets[index]), 6)
        self.assertEqual(len(self.body.decompose()), 1)
        self.assertEqual(self.report["fusion_bridges_per_petal"], 6)
        self.assertAlmostEqual(
            self.report["gyroid_sheet_thickness_mm"], 0.45)

    def test_above_base_geometry_and_roots_are_preserved_limiters_enlarged(self):
        self.assertLess(
            self.report[
                "geometry_above_z16_symmetric_difference_mm3"], 1e-4)
        self.assertLess(
            boolean_volume([self.body, self.direct],
                           mf.OpType.Subtract), 1e-4)
        for low, high in ((16.0, 94.0), (70.8, 90.6)):
            delta = (
                boolean_volume([trim(self.body, low, high),
                                trim(self.direct, low, high)],
                               mf.OpType.Subtract)
                + boolean_volume([trim(self.direct, low, high),
                                  trim(self.body, low, high)],
                                 mf.OpType.Subtract))
            self.assertLess(delta, 1e-4)
        self.assertAlmostEqual(
            self.report["petal_limiter_lower_radius_mm"], 1.58)
        self.assertAlmostEqual(
            self.report["petal_limiter_upper_radius_mm"], 1.55)
        revision = self.report["limiter_revision"]
        self.assertAlmostEqual(
            revision["lower_measured_opposite_wall_gap_mm"],
            0.02, delta=1e-6)
        self.assertAlmostEqual(
            revision["upper_measured_opposite_wall_gap_mm"],
            0.05, delta=1e-6)
        self.assertAlmostEqual(
            revision["added_material_vs_previous_mm3"],
            17.151299, delta=1e-5)
        self.assertAlmostEqual(
            revision["removed_material_vs_previous_mm3"], 0.0)
        self.assertAlmostEqual(
            revision["change_outside_six_limiter_zones_mm3"], 0.0)
        self.assertEqual(revision["localized_added_piece_count"], 6)
        self.assertAlmostEqual(
            self.report["root_skin_mm"], 0.8)
        self.assertAlmostEqual(
            self.report["inner_shell_mm"], 1.0)
        self.assertAlmostEqual(
            self.report["outer_shell_mm"], 0.8)

    def test_upper_snugcap_clamping_and_tip_are_preserved(self):
        self.assertAlmostEqual(
            self.report["upper_cap_thread_min_gap_mm"],
            0.02075362, delta=1e-6)
        self.assertGreater(
            self.report["upper_cap_assembly_interference_mm3"], 1.0)
        self.assertLess(
            self.report["upper_cap_assembly_interference_mm3"], 100.0)
        self.assertGreater(
            self.report["upper_cap_assembly_interference_z_min_mm"], 83.0)
        self.assertAlmostEqual(
            self.report["petal_tip_measured_diameter_at_z93_9_mm"],
            7.0454605779, delta=1e-6)
        self.assertLess(
            self.report["upper_cap_cone_measured_diameter_at_z93_9_mm"],
            self.report["petal_tip_measured_diameter_at_z93_9_mm"])
        self.assertAlmostEqual(
            self.top_cap.volume(), 2560.9116697382074, delta=1e-5)

    def test_print_plate_has_three_separate_clean_solids(self):
        self.assertEqual(set(self.plate), set(exporter.NAMES))
        self.assertEqual(len(self.plate), 3)
        for obj in self.plate.values():
            self.assertAlmostEqual(
                obj.manifold.bounding_box()[2], 0.0, delta=1e-6)
            self.assertEqual(len(obj.manifold.decompose()), 1)
            self.assertGreater(obj.manifold.volume(), 0.0)
        self.assertAlmostEqual(
            self.plate["на_столе_ручка"].manifold.bounding_box()[5],
            91.0)
        self.assertAlmostEqual(
            self.plate["на_столе_колпачок"].manifold.bounding_box()[5],
            26.0)
        self.assertAlmostEqual(
            self.plate["на_столе_крышка_основания"].manifold.bounding_box()[5],
            7.8)
        self.assertEqual(self.reimport["print_plate_overlap_mm3"], 0.0)
        self.assertEqual(
            self.reimport["base_cap_assembly_interference_mm3"], 0.0)

    def test_reimported_3mf_has_three_watertight_parts(self):
        self.assertEqual(len(self.reimport["parts"]), 3)
        self.assertIn("base cap clear",
                      self.reimport["verdict"])
        for values in self.reimport["parts"].values():
            self.assertTrue(values["exact_edges_all_two_incident_faces"])
            self.assertGreater(values["min_area_mm2"], 1e-10)
            self.assertEqual(values["degenerate_triangles"], 0)
            self.assertEqual(values["duplicate_triangles"], 0)
            self.assertGreater(values["volume_mm3"], 0.0)
        body_values = self.reimport["parts"][
            exporter.NAMES["на_столе_ручка"]]
        base_values = self.reimport["parts"][
            exporter.NAMES["на_столе_крышка_основания"]]
        self.assertAlmostEqual(
            body_values["volume_mm3"],
            self.report["body_volume_mm3"], delta=0.02)
        self.assertAlmostEqual(
            base_values["volume_mm3"],
            self.report["base_cap_volume_mm3"], delta=0.02)
        self.assertEqual(body_values["triangles"],
                         len(self.body.to_mesh().tri_verts))
        self.assertEqual(base_values["triangles"],
                         len(self.base_cap.to_mesh().tri_verts))

    def test_exact_topology_and_transition_mesh_quality(self):
        for values in self.report["exact_topology"].values():
            self.assertTrue(values["exact_edges_all_two_incident_faces"])
            self.assertEqual(values["degenerate_triangles"], 0)
            self.assertEqual(values["duplicate_triangles"], 0)
            self.assertGreater(values["min_area_mm2"], 1e-10)
        quality = self.report["mesh_quality"]
        for values in quality.values():
            self.assertGreater(values["min_area_mm2"], 1e-10)
            self.assertEqual(values["degenerate_below_1e-10_mm2"], 0)
            self.assertEqual(values["duplicate_triangles"], 0)
        self.assertLess(
            quality["body_all"]["max_shared_edge_dihedral_deg"], 160.0)
        self.assertLess(
            quality["base_cap_all"]["max_shared_edge_dihedral_deg"], 130.0)
        self.assertLess(
            quality["body_base_thread"]["max_shared_edge_dihedral_deg"],
            110.0)
        self.assertLess(
            quality["solid_root_zone"]["max_shared_edge_dihedral_deg"],
            90.0)
        self.assertLess(
            quality["upper_cap_all"]["max_shared_edge_dihedral_deg"],
            150.0)

    def test_printability_limits_are_explicit_not_promises(self):
        assessment = self.report["printability_assessment"]
        self.assertIn("0.45 mm", assessment["gyroid"])
        self.assertIn("not established", assessment["supports"])
        self.assertIn("0.70 mm", assessment["base_cap_thread"])
        self.assertIn("no support", assessment["supports"])
        self.assertIn("unprinted", self.report["status"])
        self.assertIn("not customer-specified",
                      self.report["cad_assumption_note"])


if __name__ == "__main__":
    unittest.main()