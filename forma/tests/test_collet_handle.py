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

    def test_body_and_guard_dimensions(self):
        body = self.assembly["ручка"].manifold
        box = body.bounding_box()
        self.assertAlmostEqual(box[2], 0.0, delta=1e-6)
        self.assertAlmostEqual(box[5], 94.0, delta=1e-6)
        self.assertAlmostEqual(box[3] - box[0], 22.0, delta=1e-6)
        self.assertEqual(body.status(), mf.Error.NoError)
        self.assertEqual(len(body.decompose()), 1)
        vertices = body.to_mesh().vert_properties[:, :3]
        grip = vertices[(vertices[:, 2] >= 23.9) & (vertices[:, 2] <= 32.1)]
        self.assertAlmostEqual(2 * abs(grip[:, 0]).max(), 18.0, delta=0.1)
        self.assertAlmostEqual(2 * abs(grip[:, 1]).max(), 15.0, delta=0.1)

    def test_cap_wall_priority_and_one_solid(self):
        cap = self.assembly["колпачок_сборка"].manifold
        box = cap.bounding_box()
        self.assertAlmostEqual(box[5] - box[2], 26.0, delta=1e-6)
        self.assertAlmostEqual(box[3] - box[0], 24.4, delta=0.01)
        self.assertAlmostEqual(box[2], 71.0, delta=1e-6)
        self.assertEqual(len(cap.decompose()), 1)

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