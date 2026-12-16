"""Nut-guard variant: hex guard, side grooves, petal limiters, guard waffle."""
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
import export_collet_handle_nutguard as exporter  # noqa: E402
import make_collet_handle_nutguard as maker  # noqa: E402


def build_objects(path: Path):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent,
                   analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return {obj.name: obj for obj in result.visible_solids()}


def probe(manifold, x: float, y: float, z: float, size: float = 0.1) -> float:
    cube = mf.Manifold.cube([size, size, size], True).translate([x, y, z])
    return mf.Manifold.batch_boolean(
        [manifold, cube], mf.OpType.Intersect).volume()


class NutGuardColletHandleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly = build_objects(maker.ASSEMBLY)
        cls.plate = build_objects(maker.PRINT_PLATE)
        cls.body = cls.assembly["ручка"].manifold
        cls.cap = cls.assembly["колпачок_сборка"].manifold
        cls.report = exporter.validate()
        cls.reimport = exporter.verify_3mf_geometry(exporter.PRINT_3MF.read_bytes())

    def test_sources_and_3mf_are_current(self):
        for path, expected in maker.outputs().items():
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_text(encoding="utf-8"), expected)
        self.assertTrue(exporter.PRINT_3MF.is_file())
        saved = json.loads(exporter.REPORT.read_text(encoding="utf-8"))
        self.assertEqual(saved["guard_waffle_recesses"], 44)
        self.assertEqual(saved["handle_volume_mm3"],
                         self.report["handle_volume_mm3"])

    def test_nut_guard_replaces_round_guard_without_changing_length(self):
        box = self.body.bounding_box()
        self.assertAlmostEqual(box[5], 94.0, delta=1e-6)
        self.assertAlmostEqual(box[3] - box[0], 21.0, delta=1e-6)
        self.assertAlmostEqual(box[4] - box[1], 18.347303, delta=1e-4)
        self.assertAlmostEqual(self.report["guard_across_flats_mm"],
                               18.347303, delta=1e-4)
        # At Z69.4 the old guard was a Ø21 circle; the new section is a
        # hexagon, so radial distance varies by about 1.3 mm.
        radii = [math.hypot(p[0], p[1])
                 for polygon in self.body.slice(69.4).to_polygons()
                 for p in polygon if math.hypot(p[0], p[1]) > 5.0]
        self.assertGreater(max(radii) - min(radii), 1.0)
        self.assertLess(max(radii) - min(radii), 2.0)
        self.assertAlmostEqual(self.report["base_skirt_radial_reach_mm"],
                               0.55)
        self.assertIn("1.4 mm thick", self.report["gussets"])
        self.assertGreater(self.report["thread_measured_max_diameter_mm"],
                           13.9)
        self.assertLessEqual(self.report["thread_measured_max_diameter_mm"],
                             14.0001)

    def test_two_shallow_side_grooves_leave_wall(self):
        self.assertAlmostEqual(self.report["side_groove_depth_mm"], 0.55,
                               delta=0.01)
        self.assertGreaterEqual(
            self.report["side_groove_remaining_wall_mm"], 2.2)
        # The opposite flat faces are not grooved.
        self.assertGreater(exporter.radius_at_angle(self.body, 30.0, 90.0),
                           7.4)
        # Groove is shallow at both ends and does not open the cavity.
        for z in (20.0, 30.0, 44.0):
            self.assertLess(exporter.radius_at_angle(self.body, z, 0.0),
                            9.0)
        self.assertEqual(self.body.slice(30.0).num_contour(), 2)

    def test_petal_limiters_are_present_and_do_not_fill_slots(self):
        self.assertGreater(probe(self.body, 4.4, 0.0, 74.5), 0.0)
        self.assertGreater(probe(self.body, 4.4, 0.3, 78.5), 0.0)
        self.assertEqual(probe(self.body, 4.4, -0.3, 74.5), 0.0)
        self.assertEqual(probe(self.body, 4.4, 0.0, 78.5), 0.0)
        self.assertEqual(probe(self.body, 4.0, -0.4, 75.0), 0.0)
        # The semicircular slot bottom remains open above the guard.
        self.assertEqual(probe(self.body, 4.0, 0.0, 72.1), 0.0)
        self.assertGreater(probe(self.body, 4.0, 0.0, 71.9), 0.0)

    def test_guard_waffle_is_square_and_only_on_top_face(self):
        text = maker.common_geometry()
        self.assertEqual(
            sum(" = box size=[0.5,0.5,0.45] at=" in line
                for line in text.splitlines()),
            44)
        self.assertIn("гарда_вафля_резец = union", text)
        self.assertIn("гарда_с_вафлей = difference", text)
        # The pockets are 0.25 mm deep; material remains at Z70.7 and the
        # guard top outside a pocket remains at Z71.0.
        self.assertGreater(probe(self.body, 8.0, 1.0, 70.7), 0.0)
        self.assertEqual(probe(self.body, 8.0, 1.0, 71.05), 0.0)

    def test_threads_and_only_clamping_cone_intersect(self):
        self.assertGreater(self.report["thread_to_cap_min_gap_mm"], 0.04)
        self.assertGreater(self.report["cap_entry_clearance_mm"], 0.19)
        self.assertGreater(self.report["assembly_interference_mm3"], 1.0)
        self.assertLess(self.report["assembly_interference_mm3"], 100.0)
        self.assertGreater(self.report["assembly_interference_z_min_mm"],
                           83.0)
        self.assertAlmostEqual(
            self.report["cap_cone_radial_interference_mm"], 0.5,
            delta=0.05)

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
        self.assertAlmostEqual(body_values["volume_mm3"],
                               self.report["handle_volume_mm3"], delta=0.02)

    def test_print_plate_has_two_separate_upright_parts(self):
        self.assertEqual(set(self.plate), set(exporter.NAMES))
        for obj in self.plate.values():
            self.assertAlmostEqual(obj.manifold.bounding_box()[2], 0.0,
                                   delta=1e-6)
            self.assertEqual(len(obj.manifold.decompose()), 1)
        self.assertGreater(
            self.plate["на_столе_колпачок"].manifold.bounding_box()[0],
            30.0)
        quality = self.report["mesh_quality"]
        for name in ("body_skirt", "guard", "groove", "bumps"):
            self.assertEqual(quality[name]["degenerate_below_1e-10_mm2"], 0)
            self.assertEqual(quality[name]["duplicate_triangles"], 0)
        self.assertLess(quality["body_all"]["max_shared_edge_dihedral_deg"],
                        150.0)


if __name__ == "__main__":
    unittest.main()