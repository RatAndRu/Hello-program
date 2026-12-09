"""Collet handle prototype: revised dimensions, upright layout and export gate."""
from __future__ import annotations

import io
import math
from pathlib import Path
import sys
import unittest
import zipfile
from xml.etree import ElementTree as ET

import manifold3d as mf

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from forma.run import build  # noqa: E402
import make_collet_handle as maker  # noqa: E402


def build_objects(path: Path):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent,
                   analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return {obj.name: obj for obj in result.visible_solids()}


def inside_polygons(polygons, x, y) -> bool:
    """Even-odd point test for the actual built section polygons."""
    inside = False
    for polygon in polygons:
        points = list(polygon)
        j = len(points) - 1
        for i, (xi, yi) in enumerate(points):
            xj, yj = points[j]
            if ((yi > y) != (yj > y)) and (
                    x < (xj - xi) * (y - yi) / (yj - yi) + xi):
                inside = not inside
            j = i
    return inside


class ColletHandleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly = build_objects(maker.ASSEMBLY)
        cls.plate = build_objects(maker.PRINT_PLATE)
        cls.body = cls.assembly["ручка"].manifold
        cls.cap = cls.assembly["колпачок_сборка"].manifold

    def test_sources_are_reproducible(self):
        for path, expected in maker.outputs().items():
            self.assertTrue(path.is_file())
            self.assertEqual(path.read_text(encoding="utf-8"), expected)

    @staticmethod
    def section_dims(manifold, z):
        dims = []
        for polygon in manifold.slice(z).to_polygons():
            xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
            dims.append((max(xs) - min(xs), max(ys) - min(ys)))
        return sorted(dims, reverse=True)

    @staticmethod
    def radii(manifold, z):
        result = []
        for polygon in manifold.slice(z).to_polygons():
            values = [math.hypot(p[0], p[1]) for p in polygon]
            result.append((min(values), max(values)))
        return sorted(result)

    def test_body_and_guard_dimensions(self):
        box = self.body.bounding_box()
        self.assertAlmostEqual(box[2], 0.0, delta=1e-6)
        self.assertAlmostEqual(box[5], 94.0, delta=1e-6)
        self.assertAlmostEqual(box[3] - box[0], 22.0, delta=1e-6)
        self.assertEqual(self.body.status(), mf.Error.NoError)
        self.assertEqual(len(self.body.decompose()), 1)
        outer = self.section_dims(self.body, 30.0)[0]
        self.assertAlmostEqual(outer[0], 18.0, delta=0.1)
        self.assertAlmostEqual(outer[1], 15.0, delta=0.1)

    def test_closed_base_and_three_millimeter_hollow_grip(self):
        self.assertEqual(self.body.slice(1.0).num_contour(), 1)
        self.assertEqual(self.body.slice(2.9).num_contour(), 1)
        self.assertEqual(self.body.slice(3.1).num_contour(), 2)
        outer, inner = self.section_dims(self.body, 30.0)
        self.assertAlmostEqual(outer[0] - inner[0], 6.0, delta=0.1)
        self.assertAlmostEqual(outer[1] - inner[1], 6.0, delta=0.1)
        self.assertAlmostEqual(inner[0], 12.0, delta=0.1)
        self.assertAlmostEqual(inner[1], 9.0, delta=0.1)

    def test_slots_have_semicircular_blind_ends_1mm_above_guard(self):
        self.assertEqual(self.body.slice(70.0).num_contour(), 2)
        # The lowest point of each R0.8 bottom is Z=72, one millimetre above
        # the guard top at Z=71.  Below it the collar remains uncut.
        self.assertTrue(inside_polygons(
            list(self.body.slice(71.9).to_polygons()), 4.0, 0.0))
        # At Z=72.1 only the narrow middle of the semicircle is open; by
        # Z=72.8 the slot reaches its full 1.6 mm width.
        lower = list(self.body.slice(72.1).to_polygons())
        self.assertFalse(inside_polygons(lower, 4.0, 0.0))
        self.assertTrue(inside_polygons(lower, 4.0, 0.4))
        widening = list(self.body.slice(72.2).to_polygons())
        self.assertFalse(inside_polygons(widening, 4.0, 0.4))
        self.assertTrue(inside_polygons(widening, 4.0, 0.7))
        full = list(self.body.slice(72.8).to_polygons())
        self.assertFalse(inside_polygons(full, 4.0, 0.79))
        self.assertTrue(inside_polygons(full, 4.0, 0.81))
        # A rounded ridge can add a separate contour in one horizontal slice;
        # the 3D body is still one solid and the slots are checked by probes.
        self.assertIn(self.body.slice(75.0).num_contour(), (3, 4))
        self.assertGreaterEqual(self.body.slice(85.0).num_contour(), 3)
        polygons = list(self.body.slice(78.0).to_polygons())
        self.assertFalse(inside_polygons(polygons, 4.0, 0.0))
        self.assertFalse(inside_polygons(polygons, 4.0, 0.79))
        self.assertTrue(inside_polygons(polygons, 4.0, 0.81))
        self.assertFalse(inside_polygons(polygons, 4.0, -0.79))
        self.assertTrue(inside_polygons(polygons, 4.0, -0.81))

    def test_root_collar_is_2_by_2_and_thread_is_above_it(self):
        self.assertAlmostEqual(max(r[1] for r in self.radii(self.body, 72.0)), 7.0, delta=0.02)
        text = maker.ASSEMBLY.read_text(encoding="utf-8")
        self.assertIn("param rim_h=2 ", text)
        self.assertIn("param rim_w=2 ", text)
        self.assertIn("z_thread_start = derive z_stem + rim_h", text)
        self.assertIn("at=[0,0,z_stem]", text)

    def test_enlarged_stem_thread_and_four_millimeter_petal_bore(self):
        self.assertAlmostEqual(max(r[1] for r in self.radii(self.body, 93.9)) * 2, 7.0, delta=0.05)
        measured = 0.0
        for index in range(101):
            z = 73.0 + 10.0 * index / 100.0
            measured = max(measured, max(r[1] for r in self.radii(self.body, z)))
        self.assertLessEqual(2 * measured, 14.0)
        self.assertGreater(2 * measured, 13.9)
        polygons = list(self.body.slice(78.0).to_polygons())
        for angle in (30, 60, 90):
            a = math.radians(angle)
            self.assertFalse(inside_polygons(
                polygons, 1.95 * math.cos(a), 1.95 * math.sin(a)))
            self.assertTrue(inside_polygons(
                polygons, 2.05 * math.cos(a), 2.05 * math.sin(a)))

    def test_waffle_recesses_are_on_flats_but_not_base(self):
        lines = maker.common_geometry().splitlines()
        self.assertEqual(sum(" = box size=[2,1.6,2] at=" in line for line in lines), 170)
        self.assertFalse(any(" = sphere radius=1.35 at=" in line for line in lines))
        for z in (28.6, 31.4):
            surface = maker.outer_y(z, 0.0)
            polygons = list(self.body.slice(z).to_polygons())
            self.assertTrue(inside_polygons(polygons, 0.0, surface - 1.0))
            self.assertFalse(inside_polygons(polygons, 0.0, surface - 0.7))
        base = list(self.body.slice(2.0).to_polygons())
        surface = maker.outer_y(2.0, 0.0)
        self.assertTrue(inside_polygons(base, 0.0, surface - 0.3))
        self.assertFalse(inside_polygons(base, 0.0, surface + 0.1))

        # A square corner and the straight 2 mm sides prove this is a waffle
        # lattice, not a field of circular dimples.
        z = 28.6
        for dx, dz, expected in (
                (0.9, 0.0, 0.0),
                (0.9, 0.9, 0.0),
                (0.95, 0.95, 0.0),
                (1.1, 0.0, 0.000512),
                (1.2, 0.0, 0.000512),
                (0.0, 1.2, 0.000512),
                (1.05, 1.05, 0.000512)):
            y = maker.outer_y(z + dz, dx) - 0.2
            probe = mf.Manifold.cube([0.08, 0.08, 0.08], True).translate(
                [dx, y, z + dz])
            volume = mf.Manifold.batch_boolean(
                [self.body, probe], mf.OpType.Intersect).volume()
            self.assertAlmostEqual(volume, expected, delta=1e-6)

    def test_cap_external_dimensions_and_nose(self):
        box = self.cap.bounding_box()
        self.assertAlmostEqual(box[5] - box[2], 26.0, delta=1e-6)
        self.assertAlmostEqual(box[3] - box[0], 19.0, delta=0.01)
        self.assertAlmostEqual(box[2], 71.0, delta=1e-6)
        self.assertEqual(len(self.cap.decompose()), 1)
        outer, inner = self.section_dims(
            self.plate["на_столе_колпачок"].manifold, 25.9)
        self.assertAlmostEqual(outer[0], 8.0, delta=0.15)
        self.assertAlmostEqual(inner[0], 4.5, delta=0.15)

    def test_thread_end_runs_out_without_flat_clipped_turn(self):
        mesh = self.body.to_mesh()
        vertices = mesh.vert_properties[:, :3]
        flat_end_area = 0.0
        for triangle in mesh.tri_verts:
            points = [vertices[i] for i in triangle]
            if not all(abs(point[2] - 83.0) < 1e-6 for point in points):
                continue
            if max(math.hypot(point[0], point[1]) for point in points) <= 6.5001:
                continue
            a, b, c = points
            ab = [b[i] - a[i] for i in range(3)]
            ac = [c[i] - a[i] for i in range(3)]
            cross = [
                ab[1] * ac[2] - ab[2] * ac[1],
                ab[2] * ac[0] - ab[0] * ac[2],
                ab[0] * ac[1] - ab[1] * ac[0],
            ]
            flat_end_area += math.sqrt(sum(value * value for value in cross)) / 2.0
        self.assertLess(flat_end_area, 1e-6)
        self.assertEqual(self.body.slice(82.99).num_contour(), 3)

    def test_cap_internal_radius_is_not_reduced(self):
        self.assertEqual(self.cap.slice(78.0).num_contour(), 2)
        inner = self.radii(self.cap, 78.0)[0]
        self.assertGreater(inner[0], 6.70)  # enlarged Ø13.5 root
        self.assertGreater(inner[1], 7.70)  # enlarged Ø15.6 crest
        text = maker.ASSEMBLY.read_text(encoding="utf-8")
        self.assertIn("param cap_thread_d=15.4 ", text)
        self.assertIn("колпачок_канал", text)
        self.assertIn("param cap_cone_pinch=0.5 ", text)
        self.assertIn("[cap_cone_tip_r,cap_cone_tip_z]", text)
        self.assertIn("[cap_nose_hole_r,26]", text)

    def test_both_threads_use_portable_rounded_spring_profiles(self):
        text = maker.ASSEMBLY.read_text(encoding="utf-8")
        # Do not require runtime extensions unavailable in older Forma builds.
        self.assertNotIn("= thread", text)
        self.assertNotIn("rounded=", text)
        self.assertNotIn("cutter=", text)
        male = next(line for line in text.splitlines()
                    if line.startswith("резьба_ствол_виток_сырец = spring"))
        female = next(line for line in text.splitlines()
                      if line.startswith("колпачок_резьба_виток_сырец = spring"))
        for line in (male, female):
            self.assertIn("wire=thread_wire", line)
            self.assertIn("turns=thread_l/thread_pitch", line)
            self.assertIn("pitch=thread_pitch", line)
            self.assertIn("right=true", line)
        self.assertIn("param thread_pitch=2.0 ", text)
        self.assertIn("param thread_wire=1.3 ", text)
        self.assertIn("param stem_d=10 ", text)
        self.assertIn("param tip_d=7 ", text)
        self.assertIn("param thread_d=14 ", text)
        self.assertIn("param cap_nose_hole_d=4.5 ", text)
        self.assertIn("param thread_runout=1.0 ", text)
        self.assertIn("резьба_ствол_ограничитель = lathe", text)
        self.assertIn("turns=thread_l/thread_pitch", text)
        self.assertIn("резьба_ствол = intersect", text)
        self.assertIn("колпачок_резьба = difference", text)

    def test_sharper_cap_cone_has_half_millimeter_tip_interference(self):
        body_tip_r = max(r[1] for r in self.radii(self.body, 93.9))
        cap_tip_r = min(r[0] for r in self.radii(self.cap, 93.9))
        self.assertAlmostEqual(body_tip_r, 3.5, delta=0.05)
        self.assertAlmostEqual(cap_tip_r, 3.0, delta=0.05)
        self.assertAlmostEqual(body_tip_r - cap_tip_r, 0.5, delta=0.05)

        overlap_shape = mf.Manifold.batch_boolean(
            [self.body, self.cap], mf.OpType.Intersect)
        overlap_parts = [p for p in overlap_shape.decompose()
                         if p.volume() > 1e-6]
        overlap = sum(p.volume() for p in overlap_parts)
        self.assertGreater(overlap, 1.0)
        self.assertLess(overlap, 100.0)
        # The overlap must be only the clamping cone, not the thread pair.
        self.assertGreater(min(p.bounding_box()[2] for p in overlap_parts), 83.0)
        self.assertLessEqual(max(p.bounding_box()[5] for p in overlap_parts), 94.001)

    def test_print_plate_is_upright_and_separate(self):
        self.assertEqual(set(self.plate), {"на_столе_ручка", "на_столе_колпачок"})
        for obj in self.plate.values():
            self.assertAlmostEqual(obj.manifold.bounding_box()[2], 0.0, delta=1e-6)
            self.assertEqual(len(obj.manifold.decompose()), 1)
        self.assertGreater(self.plate["на_столе_колпачок"].manifold.bounding_box()[0], 30)

    def test_3mf_has_two_independent_millimeter_parts(self):
        path = maker.OUT / "collet_handle_PETG_print.3mf"
        with zipfile.ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            model = ET.fromstring(archive.read("3D/3dmodel.model"))
        self.assertEqual(model.get("unit"), "millimeter")
        ns = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
        self.assertEqual(len(list(model.find(f"{ns}build"))), 2)


if __name__ == "__main__":
    unittest.main()
