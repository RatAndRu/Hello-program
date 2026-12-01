"""Regression checks for the *reconstructed*, unprinted clover V7.

Sampled motion and prescribed warps only establish selected CAD clearances.
They are NOT a material, fatigue, electronics, printer or safety test.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

import manifold3d as mf
import numpy as np
try:
    import lib3mf
except ImportError:
    lib3mf = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.run import build  # noqa: E402
from export_clover_led_threaded_prototype import CORE  # noqa: E402
import make_clover_led_integrated_clips_v5 as v5  # noqa: E402
import make_clover_led_open_chamber_v7_restored as maker  # noqa: E402
import export_clover_led_open_chamber_v7_restored as exp  # noqa: E402


def built(text: str, **overrides):
    result = build(text, overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def overlap(a, b):
    return abs((a ^ b).volume())


def difference(a, b):
    return abs((a-b).volume()) + abs((b-a).volume())


def bend_holder(clip, sign, amount):
    def warp(points):
        p = points.copy()
        t = np.clip((-5.4-p[:, 2])/4.8, 0, 1)
        p[:, 0] += sign*amount*t*t*(3-2*t)
        return p
    return clip.refine(3).warp_batch(warp)


def bend_slider(clip, sign, amount):
    def warp(points):
        p = points.copy()
        t = np.clip((p[:, 2]+13.6)/2.5, 0, 1)
        p[:, 1] += sign*amount*t*t*(3-t)/2
        return p
    return clip.refine(2).warp_batch(warp)


class RestoredV7Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = maker.ASSEMBLY.read_text(encoding="utf-8")
        cls.assembly = built(cls.text)
        cls.scenes = {path: built(path.read_text(encoding="utf-8"))
                      for path, *_ in exp.LAYOUTS}
        cls.scenes[maker.ASSEMBLY_SLOTTED] = built(maker.ASSEMBLY_SLOTTED.read_text(encoding="utf-8"))

    def obj(self, name):
        return self.assembly.scene.objects[name].manifold

    def test_reproducible_sources_and_preserved_v5(self):
        for path, text in maker.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), text, path.name)
        self.assertEqual(v5.ASSEMBLY.read_text(encoding="utf-8"),
                         v5.assembly_content(v5.V4.read_text(encoding="utf-8")))
        self.assertIn("НОВАЯ РЕКОНСТРУКЦИЯ", self.text)
        self.assertIn("НЕ ПЕЧАТАТЬ целиком", self.text)

    def test_all_scenes_are_nonempty_separate_solids_on_bed(self):
        expected = {maker.SOLID_PLATE: 13, maker.SLOTTED_PLATE: 13,
                    maker.BUTTON_TEST: 4, maker.SLIDER_TEST: 2, maker.LED_TEST: 2,
                    maker.HOLDER_TEST: 2, maker.THREAD_TEST: 6, maker.ASSEMBLY_SLOTTED: 23}
        self.assertEqual(len(self.assembly.visible_solids()), 23)
        for path, count in expected.items():
            parts = self.scenes[path].visible_solids()
            self.assertEqual(len(parts), count, path.name)
            for part in parts:
                with self.subTest(scene=path.name, part=part.name):
                    m = part.manifold
                    self.assertEqual(m.status(), mf.Error.NoError)
                    self.assertEqual(len(m.decompose()), 1)
                    self.assertGreater(m.volume(), 0)
                    if path != maker.ASSEMBLY_SLOTTED:
                        self.assertAlmostEqual(m.bounding_box()[2], 0, delta=1e-5)
            if path != maker.ASSEMBLY_SLOTTED:
                for a, b in combinations(parts, 2):
                    self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (path.name, a.name, b.name))

    def test_open_chamber_and_button_keepouts(self):
        np.testing.assert_allclose(self.obj("рычаг_камера").bounding_box(),
            [-10.8, 11.1, -11.5, 10.8, 16.4, -2.5], atol=1e-5)
        for d in ("верх", "право", "низ", "лево"):
            self.assertLess(overlap(self.obj("камера"), self.obj(f"рез_кнопка_{d}")), 1e-6)
        self.assertGreater(self.obj("камера").min_gap(self.obj("рез_кнопка_верх"), 3), 1.39)
        self.assertNotIn("провод_канал_плюс", self.assembly.scene.objects)
        self.assertNotIn("провод_канал_минус", self.assembly.scene.objects)
        self.assertLess(self.obj("корпус_клевера").volume(), 13406.71056)
        # Verify effective tessellation, not merely a segments= attribute that
        # Forma's legacy cap could silently reduce back to the V5 32-gon.
        self.assertGreater(self.obj("D_круг").num_tri(), 350)
        self.assertGreater(self.obj("вход_резьбы_лев").num_tri(), 100)
        cutters = self.obj("облегчение_без_защиты") + self.obj("пазы_LED") + self.obj("пазы_отсека")
        for name in ("ход_пружины_мест", "гнездо_корня_мест", "ход_фиксатора_мест", "направляющая_л",
                     "зацеп_гнездо_л", "направляющая_п", "зацеп_гнездо_п", "ход_щелчка",
                     "полки_мест", "гребень_мест", "карман_сердца_мест"):
            for angle in (0, 90, 180, 270):
                self.assertLess(overlap(cutters, self.obj(name).rotate([0, 0, angle])), 1e-6, (name, angle))

    def test_four_holder_clips_and_previous_led_reinforcement(self):
        holder, cover, root = self.obj("макет_отсека"), self.obj("макет_крышечки"), self.obj("корпус_пазы")
        for suffix, y in (("", 8.15), ("2", 11.1)):
            beam = self.obj("балка_отсека_п"+suffix)
            b = beam.bounding_box()
            np.testing.assert_allclose([b[3]-b[0], b[4]-b[1], b[5]-b[2]], [.8, 2, 6.3], atol=1e-6)
            self.assertAlmostEqual((b[1]+b[4])/2, y, delta=1e-6)
            for side in ("л", "п"):
                clip = self.obj("лапка_отсека_"+side+suffix)
                self.assertGreater(overlap(clip, root), .2)
                self.assertLess(overlap(clip, holder), 1e-6)
                self.assertLess(overlap(clip, cover), 1e-6)
        b = self.obj("балка_LED_п").bounding_box()
        np.testing.assert_allclose([b[3]-b[0], b[4]-b[1]], [.9, 1.8], atol=1e-6)
        self.assertLess(overlap(self.obj("корпус_клевера"), self.obj("макет_LED")), 1e-6)

    def test_nominal_wires_share_an_end_and_do_not_overlap(self):
        paths = maker.wire_paths()
        self.assertAlmostEqual(paths["плюс"][0][1], paths["минус"][0][1])
        self.assertLess(abs(paths["плюс"][0][0]-paths["минус"][0][0]), 1.2)
        plus, minus, body = (self.obj(n) for n in ("плюс_отсека", "минус_отсека", "корпус_клевера"))
        self.assertLess(overlap(plus, minus), 1e-6)
        self.assertLess(overlap(plus, body), 1e-6)
        self.assertLess(overlap(minus, body), 1e-6)
        self.assertGreater(plus.min_gap(minus, 1), .3)
        # These paths do not establish bend radius, insulation or a circuit.

    def test_springs_are_separate_and_slotted_is_smaller(self):
        slotted = self.scenes[maker.ASSEMBLY_SLOTTED].scene.objects
        for d in ("верх", "право", "низ", "лево"):
            full = self.obj("пружина_"+d)
            hole = slotted["пружина_"+d].manifold
            self.assertEqual(len(full.decompose()), 1)
            self.assertEqual(len(hole.decompose()), 1)
            self.assertGreater(full.volume()-hole.volume(), 4)
            self.assertLess(overlap(hole, self.obj("корпус_клевера")), 1e-6)
        for d in ("верх", "право", "низ", "лево"):
            leaf, ridge, body = self.obj("лист_"+d), self.obj("гребень_"+d), self.obj("корпус_клевера")
            for press in np.linspace(0, 1, 11):
                collision = leaf.translate([0, 0, -float(press)]) ^ body
                self.assertLess(abs((collision-ridge).volume()), 1e-6, (d, press))

    def test_slider_all_five_offsets_and_three_actual_position_overrides(self):
        for switch in (-2, -1.5, 0, 1.5, 2):
            for position in (-.6, 0, .6):
                with self.subTest(switch=switch, position=position):
                    r = built(self.text, switch_x=switch, slider_pos=position)
                    obj = lambda n: r.scene.objects[n].manifold
                    slider = obj("ползунок")
                    self.assertEqual(len(slider.decompose()), 1)
                    for obstacle in ("корпус_клевера", "крышка_клевера", "макет_отсека", "макет_штатного_рычага"):
                        self.assertLess(overlap(slider, obj(obstacle)), 1e-6, obstacle)
                    self.assertGreater(slider.min_gap(obj("макет_штатного_рычага"), 2), .3)
                    for side in ("л", "п"):
                        self.assertLess(overlap(obj("вилка"), obj("лапка_"+side)), 1e-6)

    def test_direct_slider_insertion_with_prescribed_latch_deflection(self):
        for switch in (-2, -1.5, 0, 1.5, 2):
            r = built(self.text, switch_x=switch)
            obj = lambda n: r.scene.objects[n].manifold
            base = obj("ручка_очищ") + obj("вилка") + obj("косынка_л") + obj("косынка_п")
            left, right, lid = obj("лапка_л"), obj("лапка_п"), obj("крышка_клевера")
            self.assertGreater(overlap((base+left+right).translate([0, 0, -1]), lid), .09)
            bent = base + bend_slider(left, 1, .30) + bend_slider(right, -1, .30)
            self.assertEqual(len(bent.decompose()), 1)
            for x in (-.6, 0, .6):
                for z in np.linspace(-5, 0, 51):
                    self.assertLess(overlap(bent.translate([x, 0, float(z)]), lid), 1e-6, (switch, x, z))
        # The .30-mm deflection is prescribed; real installation is not proven.

    def test_holder_insertion_with_prescribed_clip_deflection(self):
        fixed_names = ["корпус_пазы", "ушко", "гребень_верх", "гребень_право", "гребень_низ", "гребень_лево",
                       "полки_верх", "полки_право", "полки_низ", "полки_лево", "лапка_LED_п", "лапка_LED_л"]
        fixed = mf.Manifold()
        for name in fixed_names:
            fixed += self.obj(name)
        clips = [self.obj("лапка_отсека_"+side+suffix) for suffix in ("", "2") for side in ("л", "п")]
        original = fixed
        for clip in clips:
            original += clip
        self.assertLess(difference(original, self.obj("корпус_клевера")), 1e-6)
        target = self.obj("макет_отсека") + self.obj("макет_крышечки")
        for amount in (.25, .40):
            flex = fixed
            for clip, side in zip(clips, (-1, 1, -1, 1)):
                deformed = bend_holder(clip, side, amount)
                self.assertEqual(deformed.status(), mf.Error.NoError)
                self.assertGreater(overlap(deformed, fixed), .2)
                flex += deformed
            self.assertEqual(len(flex.decompose()), 1)
            for z in np.linspace(-15, 0, 61):
                self.assertLess(overlap(target.translate([0, 0, float(z)]), flex), 1e-6, (amount, z))

    def test_custom_thread_rotations_do_not_touch_nominal_mate(self):
        old = built(v5.ASSEMBLY.read_text(encoding="utf-8"))
        for name in ("резьба_внутр_гребень", "резьба_наруж_гребень"):
            self.assertLess(difference(self.obj(name), old.scene.objects[name].manifold), 1e-6)
        for gap in (.15, .20, .25):
            r = built(self.text, thread_gap=gap)
            obj = lambda n: r.scene.objects[n].manifold
            for side, x in (("левый", -15.6), ("правый", 15.6)):
                screw = obj("винт_"+side)
                for dz in np.linspace(-3.2, 0, 9):
                    moved = screw.translate([-x, 0, 0]).rotate([0, 0, 450*float(dz)]).translate([x, 0, float(dz)])
                    self.assertLess(overlap(moved, obj("корпус_клевера")), 1e-6, (gap, side, dz))
                    self.assertLess(overlap(moved, obj("крышка_клевера")), 1e-6, (gap, side, dz))

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF validation")
    def test_independent_3mf_readback(self):
        for _scene, path, names, _title in exp.LAYOUTS:
            with self.subTest(path=path.name):
                with zipfile.ZipFile(path) as zf:
                    self.assertIsNone(zf.testzip())
                model = lib3mf.get_wrapper().CreateModel()
                reader = model.QueryReader("3mf")
                reader.ReadFromFile(str(path))
                self.assertEqual(reader.GetWarningCount(), 0)
                meshes = model.GetMeshObjects()
                n = 0
                while meshes.MoveNext():
                    mesh = meshes.GetCurrentMeshObject()
                    self.assertTrue(mesh.IsManifoldAndOriented(), mesh.GetName())
                    n += 1
                self.assertEqual(n, len(names))
                items, n = model.GetBuildItems(), 0
                while items.MoveNext():
                    n += 1
                self.assertEqual(n, len(names))

    def test_custom_3mf_offset_and_gap_does_not_overwrite_defaults(self):
        before = hashlib.sha256(exp.SOLID_3MF.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable, str(ROOT / "tools" / "export_clover_led_open_chamber_v7_restored.py"),
                            "--variant-dir", temp, "--switch-x", "0.8", "--thread-gap", "0.15"],
                           cwd=ROOT.parent, check=True, capture_output=True, text=True)
            paths = list(Path(temp).glob("*.3mf"))
            self.assertEqual(len(paths), 2)
            slider = next(p for p in paths if "SLIDER" in p.name)
            with zipfile.ZipFile(slider) as zf:
                model = ET.fromstring(zf.read("3D/3dmodel.model"))
            resources = model.find(f"{{{CORE}}}resources")
            meshes = {n.get("name"): n for n in resources.findall(f"{{{CORE}}}object")}
            node = meshes[exp.SLIDER_NAMES["на_столе_пробный_ползунок"]]
            verts = node.find(f"{{{CORE}}}mesh/{{{CORE}}}vertices")
            xs = [float(v.get("x")) for v in verts if float(v.get("z")) > 6.0]
            self.assertTrue(xs)
            self.assertAlmostEqual(min(xs), 34+.8-1.8, delta=.005)
            self.assertAlmostEqual(max(xs), 34+.8+1.8, delta=.005)
        self.assertEqual(before, hashlib.sha256(exp.SOLID_3MF.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
