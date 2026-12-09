"""Collet handle prototype: dimensions, upright print layout and export gate."""
from __future__ import annotations

import io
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


class ColletHandleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly = build_objects(maker.ASSEMBLY)
        cls.plate = build_objects(maker.PRINT_PLATE)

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

    def test_body_and_guard_dimensions(self):
        body = self.assembly["ручка"].manifold
        box = body.bounding_box()
        self.assertAlmostEqual(box[2], 0.0, delta=1e-6)
        self.assertAlmostEqual(box[5], 94.0, delta=1e-6)
        self.assertAlmostEqual(box[3] - box[0], 22.0, delta=1e-6)
        self.assertEqual(body.status(), mf.Error.NoError)
        self.assertEqual(len(body.decompose()), 1)
        outer = self.section_dims(body, 30.0)[0]
        self.assertAlmostEqual(outer[0], 18.0, delta=0.1)
        self.assertAlmostEqual(outer[1], 15.0, delta=0.1)

    def test_closed_base_and_three_millimeter_hollow_grip(self):
        body = self.assembly["ручка"].manifold
        self.assertEqual(body.slice(1.0).num_contour(), 1)
        self.assertEqual(body.slice(2.9).num_contour(), 1)
        self.assertEqual(body.slice(3.1).num_contour(), 2)
        outer, inner = self.section_dims(body, 30.0)
        self.assertAlmostEqual(outer[0] - inner[0], 6.0, delta=0.1)
        self.assertAlmostEqual(outer[1] - inner[1], 6.0, delta=0.1)
        self.assertAlmostEqual(inner[0], 12.0, delta=0.1)
        self.assertAlmostEqual(inner[1], 9.0, delta=0.1)

    def test_slots_reach_guard_without_cutting_it(self):
        body = self.assembly["ручка"].manifold
        self.assertEqual(body.slice(70.0).num_contour(), 2)
        self.assertEqual(body.slice(75.0).num_contour(), 3)
        self.assertEqual(body.slice(85.0).num_contour(), 3)

    def test_cap_external_dimensions_and_nose(self):
        cap = self.assembly["колпачок_сборка"].manifold
        box = cap.bounding_box()
        self.assertAlmostEqual(box[5] - box[2], 26.0, delta=1e-6)
        self.assertAlmostEqual(box[3] - box[0], 19.0, delta=0.01)
        self.assertAlmostEqual(box[2], 71.0, delta=1e-6)
        self.assertEqual(len(cap.decompose()), 1)
        outer, inner = self.section_dims(
            self.plate["на_столе_колпачок"].manifold, 25.9)
        self.assertAlmostEqual(outer[0], 8.0, delta=0.15)
        self.assertAlmostEqual(inner[0], 3.5, delta=0.15)

    def test_print_plate_is_upright_and_separate(self):
        self.assertEqual(set(self.plate), {"на_столе_ручка", "на_столе_колпачок"})
        for obj in self.plate.values():
            self.assertAlmostEqual(obj.manifold.bounding_box()[2], 0.0, delta=1e-6)
            self.assertEqual(len(obj.manifold.decompose()), 1)
        self.assertGreater(self.plate["на_столе_колпачок"].manifold.bounding_box()[0], 30)

    def test_only_small_elastic_cone_interference(self):
        overlap = mf.Manifold.batch_boolean(
            [self.assembly["ручка"].manifold,
             self.assembly["колпачок_сборка"].manifold],
            mf.OpType.Intersect).volume()
        self.assertGreater(overlap, 0.0)
        self.assertLess(overlap, 2.0)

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