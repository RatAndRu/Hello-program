"""Soft-edge variant: narrow full-length side lines, worms, waffle preserved."""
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
import export_collet_handle_softedge as exporter  # noqa: E402
import make_collet_handle_softedge as maker  # noqa: E402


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


class SoftEdgeColletHandleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly = build_objects(maker.ASSEMBLY)
        cls.plate = build_objects(maker.PRINT_PLATE)
        cls.body = cls.assembly["ручка"].manifold
        cls.cap = cls.assembly["колпачок_сборка"].manifold
        cls.report = exporter.validate()
        cls.reimport = exporter.verify_3mf_geometry(
            exporter.PRINT_3MF.read_bytes())

    def test_sources_and_3mf_are_current(self):
        for path, expected in maker.outputs().items():
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_text(encoding="utf-8"), expected)
        self.assertTrue(exporter.PRINT_3MF.is_file())
        saved = json.loads(exporter.REPORT.read_text(encoding="utf-8"))
        self.assertEqual(saved["guard_waffle_recesses"], 44)
        self.assertEqual(saved["handle_volume_mm3"],
                         self.report["handle_volume_mm3"])
        self.assertEqual(saved["cap_volume_mm3"],
                         self.report["cap_volume_mm3"])

    def test_nut_guard_and_accepted_features_are_preserved(self):
        box = self.body.bounding_box()
        self.assertAlmostEqual(box[5], 94.0, delta=1e-6)
        self.assertAlmostEqual(box[3] - box[0], 21.0, delta=1e-6)
        self.assertGreater(box[4] - box[1], 18.3)
        self.assertLess(box[4] - box[1], 19.0)
        self.assertAlmostEqual(self.report["base_skirt_radial_reach_mm"], 0.55)
        self.assertAlmostEqual(self.report["base_skirt_height_mm"], 1.0)
        self.assertIn("1.4 mm thick", self.report["gussets"])
        self.assertGreater(self.report["thread_measured_max_diameter_mm"],
                           13.9)
        self.assertLessEqual(self.report["thread_measured_max_diameter_mm"],
                             14.0001)
        # Nut-like section remains non-circular at the old round-guard Z.
        radii = [math.hypot(p[0], p[1])
                 for polygon in self.body.slice(69.4).to_polygons()
                 for p in polygon if math.hypot(p[0], p[1]) > 5.0]
        self.assertGreater(max(radii) - min(radii), 1.0)
        self.assertLess(max(radii) - min(radii), 2.0)

    def test_side_lines_are_narrower_and_run_to_guard(self):
        self.assertLess(self.report["side_groove_nominal_width_mm"], 1.8)
        self.assertGreater(self.report["side_groove_nominal_width_mm"], 1.4)
        self.assertAlmostEqual(self.report["side_groove_depth_mm"], 0.55,
                               delta=0.01)
        self.assertGreaterEqual(
            self.report["side_groove_remaining_wall_mm"], 2.2)
        self.assertEqual(self.report["side_groove_z_start_mm"], 1.1)
        self.assertEqual(self.report["side_groove_z_end_mm"], 64.0)
        # The rejected R1.1 cutter would cut at |Y|=0.9 and X8.95.  The new
        # R0.85 line is narrower and leaves material there.
        self.assertEqual(probe(self.body, 8.95, 0.0, 30.0), 0.0)
        self.assertGreater(probe(self.body, 8.95, 0.9, 30.0), 0.0)
        self.assertGreater(probe(self.body, -8.95, -0.9, 30.0), 0.0)
        for z in (2.0, 10.0, 30.0, 55.0, 63.0):
            self.assertLess(exporter.radius_at_angle(self.body, z, 0.0),
                            maker._surface_x(z) - 0.4)
        # The groove does not open the 3 mm hollow grip wall.
        self.assertEqual(self.body.slice(30.0).num_contour(), 2)
        self.assertGreater(exporter.radius_at_angle(self.body, 30.0, 90.0),
                           7.4)

    def test_guard_waffle_and_grip_waffle_are_preserved(self):
        text = maker.common_geometry()
        self.assertEqual(
            sum(" = box size=[0.5,0.5,0.45] at=" in line
                for line in text.splitlines()),
            44)
        self.assertIn("гарда_вафля_резец = union", text)
        self.assertIn("гарда_с_вафлей = difference", text)
        self.assertEqual(
            sum(" = box size=[2,1.6,2] at=" in line
                for line in text.splitlines()),
            170)
        # A guard pocket remains 0.25 mm deep; its floor is solid.
        self.assertGreater(probe(self.body, 8.0, 1.0, 70.7), 0.0)
        self.assertEqual(probe(self.body, 8.0, 1.0, 71.05), 0.0)

    def test_petal_limiters_are_preserved(self):
        self.assertGreater(probe(self.body, 4.4, 0.0, 74.5), 0.0)
        self.assertGreater(probe(self.body, 4.4, 0.3, 78.5), 0.0)
        self.assertEqual(probe(self.body, 4.4, -0.3, 74.5), 0.0)
        self.assertEqual(probe(self.body, 4.4, 0.0, 78.5), 0.0)
        self.assertEqual(probe(self.body, 4.0, -0.4, 75.0), 0.0)
        self.assertEqual(probe(self.body, 4.0, 0.0, 72.1), 0.0)
        self.assertGreater(probe(self.body, 4.0, 0.0, 71.9), 0.0)

    def test_worms_are_additive_on_guard_gussets_grooves_and_thread(self):
        text = maker.common_geometry()
        for fragment in (
                "червяки_гарды_верх = difference",
                "червяк_гарды_низ_1 = sweep",
                "червяк_гусетки_1_1 = sweep",
                "червяк_гусетки_3_3 = sweep",
                "червяк_резьбы_1 = sweep",
                "червяк_резьбы_2 = sweep",
                "червяк_прорези_1 = sweep",
                "червяк_прорези_2 = sweep"):
            self.assertIn(fragment, text)
        # Remove only the final worm union.  The worms must add real material,
        # not merely exist as detached or fully buried source objects.
        no_worms = build_objects(
            maker.ASSEMBLY,
            maker.assembly_content().replace(
                "ручка = union [ручка_черновая,червяки]",
                "ручка = union [ручка_после_прорезей,блямбы]"))
        added = self.body.volume() - no_worms["ручка"].manifold.volume()
        self.assertGreater(added, 10.0)
        self.assertLess(added, 30.0)
        # The cap is not part of this correction and stays bit-for-bit in
        # volume/triangle count with the accepted nut-guard cap.
        self.assertAlmostEqual(self.cap.volume(), 2539.0101483496255,
                               delta=1e-6)
        self.assertEqual(len(self.cap.to_mesh().tri_verts), 9668)

    def test_threads_and_only_clamping_cone_intersect(self):
        self.assertGreater(self.report["thread_to_cap_min_gap_mm"], 0.04)
        self.assertGreater(self.report["cap_entry_clearance_mm"], 0.19)
        self.assertGreater(self.report["assembly_interference_mm3"], 1.0)
        self.assertLess(self.report["assembly_interference_mm3"], 100.0)
        self.assertGreater(self.report["assembly_interference_z_min_mm"],
                           83.0)
        self.assertAlmostEqual(
            self.report["cap_cone_radial_interference_mm"], 0.5, delta=0.05)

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
        self.assertLess(
            quality["body_skirt_clear_of_slots"][
                "max_shared_edge_dihedral_deg"], 90.0)
        self.assertLess(
            quality["body_thread_transition_clear_of_slots"][
                "max_shared_edge_dihedral_deg"], 150.0)
        self.assertLess(
            quality["body_thread_start"]["near_horizontal_down_area_mm2"],
            1.5)
        self.assertEqual(quality["cap_thread_start"][
            "near_horizontal_down_area_mm2"], 0.0)
        self.assertEqual(quality["cap_thread_runout"][
            "near_horizontal_down_area_mm2"], 0.0)


if __name__ == "__main__":
    unittest.main()