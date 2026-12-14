"""Current reinforced collet handle: larger skirt, low-overhang thread starts."""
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
import export_collet_handle_reinforced as exporter  # noqa: E402
import make_collet_handle_reinforced as maker  # noqa: E402


def build_objects(path: Path):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent,
                   analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return {obj.name: obj for obj in result.visible_solids()}


def section_radii(manifold, z: float) -> tuple[float, float]:
    radii = [math.hypot(p[0], p[1])
             for polygon in manifold.slice(z).to_polygons() for p in polygon]
    return min(radii), max(radii)


class ReinforcedColletHandleTest(unittest.TestCase):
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
        self.assertEqual(saved["base_skirt_radial_reach_mm"], 0.55)
        self.assertEqual(saved["base_skirt_height_mm"], 1.0)
        self.assertEqual(saved["gussets"], self.report["gussets"])

    def test_guard_length_thread_envelope_and_print_bed_are_preserved(self):
        box = self.body.bounding_box()
        self.assertAlmostEqual(box[5], 94.0, delta=1e-6)
        self.assertAlmostEqual(box[3] - box[0], 21.0, delta=1e-6)
        self.assertAlmostEqual(self.cap.bounding_box()[5] - 71.0, 26.0, delta=1e-6)
        self.assertGreater(self.report["thread_measured_max_diameter_mm"], 13.9)
        self.assertLessEqual(self.report["thread_measured_max_diameter_mm"], 14.0001)
        self.assertAlmostEqual(self.report["cap_cone_radial_interference_mm"],
                               0.5, delta=0.05)
        self.assertEqual(set(self.plate), set(exporter.NAMES))
        for obj in self.plate.values():
            self.assertAlmostEqual(obj.manifold.bounding_box()[2], 0.0, delta=1e-6)
            self.assertEqual(len(obj.manifold.decompose()), 1)
        self.assertGreater(
            self.plate["на_столе_колпачок"].manifold.bounding_box()[0], 30.0)

    def test_fuller_skirt_and_slightly_larger_gussets(self):
        self.assertAlmostEqual(self.report["base_skirt_radial_reach_mm"], 0.55)
        self.assertAlmostEqual(self.report["base_skirt_height_mm"], 1.0)
        self.assertIn("0.55 mm external radial reach", self.report["gussets"])
        self.assertIn("1.5 mm leg height", self.report["gussets"])
        self.assertIn("1.4 mm thick", self.report["gussets"])
        # On the gusset-free 0° ray the quarter-ellipse must be fuller than
        # the former R0.5 section (old measured radius at this Z was 7.0671).
        self.assertGreater(self.report["base_fillet_section_radius_at_z71_25_mm"],
                           7.18)
        self.assertGreater(self.report["gusset_section_max_radius_mm"], 7.25)
        # R7 reference cylinder: the rounded material outside it is the
        # actual added skirt, not just the unchanged central collar.
        result = build(maker.ASSEMBLY.read_text(encoding="utf-8"),
                       base_dir=maker.ASSEMBLY.parent, analyze_model=False)
        stem = result.scene.objects["ствол_заготовка"].manifold
        gusset = result.scene.objects["уголок_прототип"].manifold
        reference = mf.Manifold.cylinder(2.0, 7.0, 7.0, 128).translate((0, 0, 71))

        def outside_r7(manifold):
            outside = mf.Manifold.batch_boolean(
                [manifold, reference], mf.OpType.Subtract)
            return outside.trim_by_plane((0, 0, 1), 71).trim_by_plane(
                (0, 0, -1), -73).volume()

        self.assertGreater(outside_r7(stem), 5.0)
        self.assertGreater(outside_r7(gusset), 0.30)
        self.assertAlmostEqual(gusset.volume(), 0.9975, delta=1e-6)

    def test_low_overhang_starts_and_smooth_transition_surfaces(self):
        quality = self.report["mesh_quality"]
        for name in ("body_thread_start", "cap_thread_start", "cap_thread_runout"):
            self.assertEqual(quality[name]["near_horizontal_down_area_mm2"], 0.0)
            self.assertGreater(quality[name]["min_normal_z"], -0.95)
            self.assertEqual(quality[name]["degenerate_below_1e-10_mm2"], 0)
            self.assertEqual(quality[name]["duplicate_triangles"], 0)
        for name in ("body_skirt_clear_of_slots",
                     "body_thread_transition_clear_of_slots"):
            self.assertLess(quality[name]["max_shared_edge_dihedral_deg"], 90.0)
            self.assertLess(quality[name]["min_area_mm2"], 1.0)
            self.assertGreater(quality[name]["min_area_mm2"], 1e-10)
        self.assertIn("S-curve", self.report["thread_root_transition"])
        self.assertIn("vertical end tangents", self.report["thread_root_transition"])
        self.assertIn("1.0 mm buried", self.report["thread_start_lead_in"])
        self.assertIn("0.8 mm inward", self.report["thread_start_lead_in"])

    def test_threads_are_matched_and_only_cone_intersects(self):
        text = maker.ASSEMBLY.read_text(encoding="utf-8")
        self.assertIn("param thread_pitch=2.0 ", text)
        self.assertIn("right=true", text)
        self.assertIn("profile=trapezoid profile_root=0.60", text)
        self.assertIn("profile=trapezoid profile_root=0.68", text)
        self.assertIn("lead_out=cap_thread_runout", text)
        self.assertIn("turns=(cap_cone_start_z-rim_h-1.5)/thread_pitch", text)
        self.assertGreater(self.report["thread_to_cap_min_gap_mm"], 0.04)
        self.assertGreater(self.report["cap_entry_clearance_mm"], 0.19)
        self.assertGreater(self.report["assembly_interference_mm3"], 1.0)
        self.assertLess(self.report["assembly_interference_mm3"], 100.0)
        self.assertGreater(self.report["assembly_interference_z_min_mm"], 83.0)
        self.assertEqual(self.cap.slice(78.0).num_contour(), 2)
        self.assertGreater(section_radii(self.cap, 78.0)[1], 7.7)

    def test_reimported_3mf_meshes_are_watertight_and_clean(self):
        self.assertEqual(self.reimport["print_plate_overlap_mm3"], 0.0)
        self.assertGreater(self.reimport["assembly_interference_mm3"], 1.0)
        self.assertLess(self.reimport["assembly_interference_mm3"], 100.0)
        self.assertGreater(self.reimport["assembly_interference_z_min_mm"], 83.0)
        self.assertEqual(len(self.reimport["parts"]), 2)
        for values in self.reimport["parts"].values():
            self.assertGreater(values["triangles"], 1000)
            self.assertGreater(values["min_area_mm2"], 1e-10)
            self.assertEqual(values["degenerate_triangles"], 0)
            self.assertEqual(values["duplicate_triangles"], 0)
            self.assertGreater(values["volume_mm3"], 0.0)
        self.assertAlmostEqual(
            self.reimport["parts"][exporter.NAMES["на_столе_ручка"]]["volume_mm3"],
            self.report["handle_volume_mm3"], delta=0.02)
        self.assertAlmostEqual(
            self.reimport["parts"][exporter.NAMES["на_столе_колпачок"]]["volume_mm3"],
            self.report["cap_volume_mm3"], delta=0.02)


if __name__ == "__main__":
    unittest.main()
