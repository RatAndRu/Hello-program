"""Three independent hollow petals with real internal gyroid infill."""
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
import export_collet_handle_gyroidpetal as exporter  # noqa: E402
import make_collet_handle_bumpswap as bumpswap  # noqa: E402
import make_collet_handle_gyroidpetal as maker  # noqa: E402


def build_objects(path: Path):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent,
                   analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return {obj.name: obj for obj in result.visible_solids()}


def boolean_volume(items, operation):
    return mf.Manifold.batch_boolean(list(items), operation).volume()


def probe(manifold, x, y, z, size=0.1):
    cube = mf.Manifold.cube([size, size, size], True).translate([x, y, z])
    return boolean_volume([manifold, cube], mf.OpType.Intersect)


class GyroidPetalColletHandleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly = build_objects(maker.ASSEMBLY)
        cls.plate = build_objects(maker.PRINT_PLATE)
        cls.body = cls.assembly["ручка_героид"].manifold
        cls.cap = cls.assembly["колпачок_сборка"].manifold
        cls.base, cls.shell, cls.direct_body, cls.cavities, cls.lattices, \
            cls.bridge_sets = maker.make_body()
        cls.report = exporter.validate()
        cls.reimport = exporter.verify_3mf_geometry(
            exporter.PRINT_3MF.read_bytes())

    def test_sources_and_3mf_are_current(self):
        for path, expected in maker.outputs().items():
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_text(encoding="utf-8"), expected)
        self.assertTrue(maker.BODY_STL.is_file())
        self.assertTrue(exporter.PRINT_3MF.is_file())
        saved = json.loads(exporter.REPORT.read_text(encoding="utf-8"))
        self.assertEqual(saved["petal_cavity_count"], 3)
        self.assertEqual(saved["body_volume_mm3"],
                         self.report["body_volume_mm3"])
        self.assertEqual(saved["cap_volume_mm3"],
                         self.report["cap_volume_mm3"])
        self.assertEqual(
            saved["exact_topology"]["triangle_count"],
            len(self.direct_body.to_mesh().tri_verts))

    def test_three_cavities_are_inside_three_separate_petals(self):
        self.assertEqual(len(self.cavities), 3)
        for i, cavity in enumerate(self.cavities):
            self.assertGreater(cavity.volume(), 50.0)
            self.assertLess(cavity.volume(), 80.0)
            self.assertEqual(len(cavity.decompose()), 1)
            self.assertAlmostEqual(
                cavity.bounding_box()[2], maker.CAVITY_BOTTOM_Z, delta=0.01)
            self.assertGreater(cavity.bounding_box()[5], 89.5)
            self.assertLess(cavity.bounding_box()[5], 91.5)
            self.assertLess(
                boolean_volume([cavity, self.base], mf.OpType.Subtract),
                1e-5)
            for j in range(i):
                self.assertLess(
                    boolean_volume([cavity, self.cavities[j]],
                                   mf.OpType.Intersect), 1e-6)

    def test_cavities_are_not_the_old_central_bore(self):
        # The central Ø4 channel remains at Z88, unlike the previous
        # hollow-petal variant that enlarged it to Ø7.3 mm here.
        inner, outer = exporter.section_radii(self.body, 88.0)
        base_inner, base_outer = exporter.section_radii(self.base, 88.0)
        self.assertAlmostEqual(inner, base_inner, delta=1e-5)
        self.assertAlmostEqual(outer, base_outer, delta=1e-5)
        self.assertAlmostEqual(2 * inner, 3.9232443297, delta=1e-5)
        self.assertGreater(outer, 4.5)
        # Each cavity is outside the central bore and inside its own petal.
        for i, cavity in enumerate(self.cavities):
            angle = math.radians(60.0 + 120.0 * i)
            x, y = 3.5 * math.cos(angle), 3.5 * math.sin(angle)
            self.assertGreater(probe(cavity, x, y, 80.0), 0.0)
            self.assertLess(probe(cavity, 0.0, 0.0, 80.0), 1e-9)

    def test_exterior_preserves_all_but_requested_limiters(self):
        self.assertLess(
            boolean_volume([self.body, self.base], mf.OpType.Subtract),
            1e-5)
        self.assertAlmostEqual(
            self.report["external_material_added_vs_bumpswap_mm3"], 0.0)
        self.assertAlmostEqual(self.body.bounding_box()[5], 94.0)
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
        self.assertAlmostEqual(self.cap.volume(), 2560.9116697382074,
                               delta=1e-5)

    def test_inner_outer_root_and_tip_walls_exist(self):
        self.assertAlmostEqual(maker.INNER_SHELL, 1.0)
        self.assertAlmostEqual(maker.OUTER_SHELL, 0.8)
        self.assertAlmostEqual(maker.ROOT_SKIN, 0.8)
        self.assertGreater(self.report["side_shell_nominal_min_mm"], 0.9)
        angle = math.radians(60.0)
        for radius, z in ((2.5, 80.0), (4.6, 80.0),
                          (2.5, 75.0), (4.6, 75.0)):
            self.assertGreater(
                probe(self.body, radius * math.cos(angle),
                      radius * math.sin(angle), z), 0.0)
        self.assertGreater(
            probe(self.body, 3.5 * math.cos(angle),
                  3.5 * math.sin(angle), 71.3), 0.0)
        self.assertGreater(
            probe(self.body, 3.5 * math.cos(angle),
                  3.5 * math.sin(angle), 92.0), 0.0)
        self.assertGreater(self.report["solid_tip_from_z_mm"], 89.5)
        self.assertLess(self.report["solid_tip_from_z_mm"], 91.5)

    def test_real_gyroid_and_fusion_bridges_are_inside_each_cavity(self):
        self.assertEqual(len(self.lattices), 3)
        for i, lattice in enumerate(self.lattices):
            self.assertEqual(len(lattice.decompose()), 1)
            self.assertGreater(lattice.volume(), 10.0)
            self.assertLess(lattice.volume(), 16.0)
            self.assertLess(
                boolean_volume([lattice, self.cavities[i]],
                               mf.OpType.Subtract), 1e-4)
            self.assertEqual(len(self.bridge_sets[i]), 6)
        self.assertAlmostEqual(maker.GYROID_PERIOD, 4.0)
        self.assertAlmostEqual(maker.GYROID_SHEET, 0.45)
        self.assertAlmostEqual(maker.GYROID_CLEARANCE, 0.15)
        self.assertAlmostEqual(
            self.report["internal_fill_fraction_of_cavity"],
            0.2334256, delta=1e-5)
        self.assertGreater(
            self.report["internal_fill_fraction_of_cavity"], 0.20)
        self.assertLess(
            self.report["internal_fill_fraction_of_cavity"], 0.30)
        self.assertEqual(len(self.direct_body.decompose()), 1)
        self.assertEqual(len(self.body.decompose()), 1)

    def test_cavity_and_gyroid_volumes_are_explicit(self):
        self.assertAlmostEqual(
            self.report["petal_cavity_total_mm3"],
            180.167718, delta=0.01)
        self.assertAlmostEqual(
            self.report["gyroid_total_mm3"],
            37.675248, delta=0.01)
        self.assertAlmostEqual(
            self.report["volume_removed_vs_bumpswap_mm3"],
            138.111647, delta=0.01)
        self.assertAlmostEqual(
            self.report["body_volume_mm3"],
            10174.836255, delta=0.01)
        self.assertGreater(
            self.report["internal_fill_volume_mm3"],
            self.report["gyroid_total_mm3"])

    def test_snug_thread_and_clamping_cone_are_preserved(self):
        self.assertAlmostEqual(
            self.report["thread_to_cap_min_gap_mm"],
            0.02075362, delta=1e-5)
        self.assertGreater(self.report["thread_to_cap_min_gap_mm"], 0.015)
        self.assertLess(self.report["thread_to_cap_min_gap_mm"], 0.05)
        self.assertGreater(self.report["assembly_interference_mm3"], 1.0)
        self.assertLess(self.report["assembly_interference_mm3"], 100.0)
        self.assertGreater(
            self.report["assembly_interference_z_min_mm"], 83.0)
        self.assertAlmostEqual(
            self.report["petal_tip_measured_diameter_at_z93_9_mm"],
            7.0454605779, delta=1e-5)
        self.assertLess(
            self.report["cap_cone_measured_diameter_at_z93_9_mm"],
            self.report["petal_tip_measured_diameter_at_z93_9_mm"])

    def test_print_plate_and_reimported_3mf_are_clean(self):
        self.assertEqual(set(self.plate), set(exporter.NAMES))
        for obj in self.plate.values():
            self.assertAlmostEqual(obj.manifold.bounding_box()[2], 0.0,
                                   delta=1e-6)
            self.assertEqual(len(obj.manifold.decompose()), 1)
        self.assertEqual(self.reimport["print_plate_overlap_mm3"], 0.0)
        self.assertGreater(self.reimport["assembly_interference_mm3"], 1.0)
        self.assertLess(self.reimport["assembly_interference_mm3"], 100.0)
        self.assertGreater(
            self.reimport["assembly_interference_z_min_mm"], 83.0)
        self.assertEqual(len(self.reimport["parts"]), 2)
        for values in self.reimport["parts"].values():
            self.assertGreater(values["triangles"], 1000)
            self.assertGreater(values["min_area_mm2"], 1e-10)
            self.assertEqual(values["degenerate_triangles"], 0)
            self.assertEqual(values["duplicate_triangles"], 0)
            self.assertGreater(values["volume_mm3"], 0.0)
        body_values = self.reimport["parts"][
            exporter.NAMES["на_столе_ручка"]]
        self.assertAlmostEqual(body_values["volume_mm3"],
                               self.report["body_volume_mm3"], delta=0.02)
        self.assertEqual(body_values["triangles"],
                         len(self.direct_body.to_mesh().tri_verts))

    def test_exact_topology_and_mesh_quality(self):
        topology = self.report["exact_topology"]
        self.assertTrue(topology["exact_edges_all_two_incident_faces"])
        self.assertEqual(topology["degenerate_triangles"], 0)
        self.assertEqual(topology["duplicate_triangles"], 0)
        quality = self.report["mesh_quality"]
        for values in quality.values():
            self.assertGreater(values["min_area_mm2"], 1e-10)
            self.assertEqual(values["degenerate_below_1e-10_mm2"], 0)
            self.assertEqual(values["duplicate_triangles"], 0)
        self.assertLess(
            quality["body_all"]["max_shared_edge_dihedral_deg"], 160.0)
        self.assertLess(
            quality["gyroid_petals"]["max_shared_edge_dihedral_deg"], 160.0)
        self.assertLess(
            quality["solid_root_zone"]["max_shared_edge_dihedral_deg"], 90.0)
        self.assertLess(
            quality["cap_all"]["max_shared_edge_dihedral_deg"], 150.0)


if __name__ == "__main__":
    unittest.main()
