"""CAD regressions for the unprinted centered V12.

The switch dimensions and motion are assumptions, not measurements. Sampled
rigid booleans cannot prove installation, elastic performance, print quality,
actual clearances, soldered wiring or electrical isolation.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

import manifold3d as mf
import numpy as np
import trimesh
try:
    import lib3mf
except ImportError:
    lib3mf = None
try:
    import igl.copyleft.cgal as cgal
except ImportError:
    cgal = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.run import build  # noqa: E402
from forma.geometry import export_stl  # noqa: E402
from export_clover_led_threaded_prototype import CORE  # noqa: E402
from collect_clover_led_v9_cleaned_diagnostics import oriented_facet_sha256  # noqa: E402
import make_clover_led_v12_centered as maker  # noqa: E402
import export_clover_led_v12_centered as exp  # noqa: E402


def built(path, **overrides):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent,
                   overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def overlap(a, b):
    return abs((a ^ b).volume())


def difference(a, b):
    return abs((a-b).volume()) + abs((b-a).volume())


def bounds(m):
    return np.asarray(m.bounding_box()).reshape(2, 3)


def extents(m):
    return np.diff(bounds(m), axis=0)[0]


class CenteredV12Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly = built(maker.ASSEMBLY)
        cls.scenes = {scene: built(scene) for scene, *_ in exp.LAYOUTS}

    def obj(self, name):
        return self.assembly.scene.objects[name].manifold

    def test_pinned_input_and_generated_files(self):
        sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(sha(maker.V10), maker.V10_SHA256)
        self.assertEqual(sha(maker.SOURCE), maker.SOURCE_SHA256)
        self.assertEqual(sha(maker.ELECTRONICS), maker.ELECTRONICS_SHA256)
        self.assertEqual(maker.REFERENCE.read_bytes(), maker.ELECTRONICS.read_bytes())
        self.assertEqual(len(maker.outputs()), 8)
        for path, data in maker.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), data, path.name)
        script = maker.ASSEMBLY.read_text(encoding="utf-8")
        self.assertIn("ЗОНА ХОДА, а не размер рычажка", script)
        self.assertIn("УКОР", script.upper())
        self.assertIn("import file=clover_v12_reference_electronics.stl", script)
        for path, *_ in exp.LAYOUTS:
            self.assertNotIn("import file=clover_v12_reference_electronics.stl", path.read_text(encoding="utf-8"))

    def test_reference_location_for_cli_and_local_gui(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cli_dir, gui_dir = root / "scenarios", root / "gui_data"
            cli_dir.mkdir()
            (gui_dir / "imports").mkdir(parents=True)
            for directory in (cli_dir, gui_dir / "imports"):
                shutil.copyfile(maker.REFERENCE, directory / maker.REFERENCE.name)
            script = maker.ASSEMBLY.read_text(encoding="utf-8")
            cli = build(script, base_dir=cli_dir, analyze_model=False)
            gui = build(script, base_dir=gui_dir, analyze_model=False)
            self.assertTrue(cli.ok, cli.error)
            self.assertTrue(gui.ok, gui.error)
            for name in ("макет_отсека", "макет_LED", "макет_резистора"):
                self.assertLess(difference(cli.scene.objects[name].manifold, gui.scene.objects[name].manifold), 1e-6)

    def test_centered_as_v10_with_correct_engraving(self):
        old = built(maker.V10).scene.objects
        for name, size in (("щель", [9.2, 3.5]), ("ручка_очищ", [10.8, 5.2])):
            new, before = bounds(self.obj(name)), bounds(old[name].manifold)
            np.testing.assert_allclose(new[:, :2], before[:, :2], atol=1e-5, err_msg=name)
            np.testing.assert_allclose(new[1, :2] - new[0, :2], size, atol=1e-5)
            self.assertAlmostEqual((new[0, 0] + new[1, 0]) / 2, 0, delta=1e-6)
            self.assertAlmostEqual((new[0, 1] + new[1, 1]) / 2, 15.4, delta=1e-6)
        for name in ("стрелка_лев", "стрелка_прав", "дорожка", "клеймо"):
            cut = self.obj(name) ^ self.obj("крышка_заг")
            self.assertGreater(cut.volume(), 0)
            self.assertLess(overlap(cut, self.obj("крышка_клевера")), 1e-6)
            self.assertAlmostEqual(extents(cut)[2], .4, delta=1e-5)
        left, right = bounds(self.obj("стрелка_лев")), bounds(self.obj("стрелка_прав"))
        np.testing.assert_allclose(left[:, 0], -right[::-1, 0], atol=1e-6)
        self.assertLess(overlap(self.obj("стрелка_лев"), self.obj("дорожка")), 1e-6)
        self.assertLess(overlap(self.obj("стрелка_прав"), self.obj("дорожка")), 1e-6)

    def test_resistor_is_stl_mesh_inside_actual_cutout(self):
        parts = trimesh.load_mesh(maker.ELECTRONICS).split()
        resistor = next(p for p in parts if len(p.faces) == 92)
        np.testing.assert_allclose(resistor.extents, [2, 2, 16], atol=1e-4)
        self.assertAlmostEqual(resistor.volume, self.obj("резистор_STL").volume(), delta=1e-6)
        self.assertAlmostEqual(resistor.volume, self.obj("макет_резистора").volume(), delta=1e-6)
        np.testing.assert_allclose(extents(self.obj("макет_резистора")), [16, 2, 2], atol=1e-4)
        pocket = self.obj("карман_резистора")
        np.testing.assert_allclose(extents(pocket), [16.6, 2.4, 2.4], atol=1e-6)
        self.assertLess(abs((self.obj("макет_резистора") - pocket).volume()), 1e-7)
        self.assertLess(overlap(pocket, self.obj("корпус_клевера")), 1e-7)
        for name, expected in (("корпус_клевера", .2), ("макет_отсека", .2), ("макет_LED", .5293)):
            self.assertLess(overlap(self.obj("макет_резистора"), self.obj(name)), 1e-7)
            self.assertAlmostEqual(self.obj("макет_резистора").min_gap(self.obj(name), 2), expected, delta=.002)
        # The pocket opens into the absent holder's cavity from below; this
        # does NOT imply a routed, insulated circuit or safe assembly.
        mouth = pocket.slice(.1) ^ self.obj("D_вырез").slice(.1)
        self.assertGreater(mouth.area(), 16.6 * 2.4 - 1e-4)

    def test_slim_body_trimmed_led_and_holder_contact(self):
        body, lid, holder, led, full_led = (self.obj(n) for n in
            ("корпус_клевера", "крышка_клевера", "макет_отсека", "макет_LED", "макет_LED_целый"))
        self.assertAlmostEqual(extents(body)[2], 12, delta=1e-5)
        self.assertAlmostEqual(extents(lid)[2], 1.2, delta=1e-5)
        np.testing.assert_allclose(extents(holder), [24, 31, 6.5], atol=1e-4)
        self.assertAlmostEqual(bounds(full_led)[0, 2], -1.6, delta=1e-5)
        self.assertAlmostEqual(bounds(led)[0, 2], .1, delta=1e-5)
        self.assertGreater(abs((full_led - led).volume()), .09)
        self.assertGreater(overlap(full_led, holder), .09)
        self.assertLess(overlap(led, holder), 1e-7)
        self.assertAlmostEqual(led.min_gap(holder, 1), .1, delta=1e-5)
        self.assertAlmostEqual(led.min_gap(body, 1), .05, delta=1e-5)
        self.assertAlmostEqual(holder.min_gap(body, 1), .01, delta=1e-5)
        self.assertAlmostEqual(lid.min_gap(body, 1), .01, delta=1e-5)
        self.assertLess(overlap(holder, lid), 1e-7)
        self.assertGreater((holder.slice(-6.4999) ^ lid.slice(-6.5001)).area(), 650)
        for side in ("л", "п"):
            clip = self.obj("лапка_LED_" + side)
            self.assertLess(abs((clip - body).volume()), 1e-6)
            self.assertLess(overlap(clip, led), 1e-6)
        self.assertEqual(len(body.decompose()), 1)
        mechanical = [o.manifold for o in self.assembly.visible_solids() if not o.name.startswith("макет_")]
        self.assertAlmostEqual(max(bounds(o)[1, 2] for o in mechanical) - min(bounds(o)[0, 2] for o in mechanical),
                               14.9, delta=1e-4)
        self.assertAlmostEqual(bounds(led)[1, 2] - min(bounds(o)[0, 2] for o in mechanical), 21.15, delta=1e-4)

    def test_default_visible_parts_do_not_volumetrically_intersect(self):
        for a, b in combinations(self.assembly.visible_solids(), 2):
            self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (a.name, b.name))

    def test_switch_envelope_and_sampled_slider_motion(self):
        # Inputs are guesses and sampled rigid states, not a physical switch test.
        states = ((1., 3.5, 2.), (.6, 3.3, 2.), (.6, 3.5, 2.4), (.6, 3.7, 2.),
                  (1.8, 3.3, .8), (1.8, 3.5, 1.2), (1.8, 3.7, .8), (1., 3.5, .4))
        for width, x, stroke in states:
            positions = (-1, -.5, 0, .5, 1) if (width, x, stroke) == (1., 3.5, 2.) else (-1, 0, 1)
            for position in positions:
                r = built(maker.ASSEMBLY, switch_width=width, switch_x=x,
                          switch_stroke=stroke, slider_pos=position)
                obj = lambda n: r.scene.objects[n].manifold
                slider, lever = obj("ползунок"), obj("макет_условного_рычага")
                for obstacle in ("корпус_клевера", "крышка_клевера", "макет_отсека", "макет_условного_рычага"):
                    self.assertLess(overlap(slider, obj(obstacle)), 1e-6, (width, x, position, obstacle))
                self.assertLess(abs((lever - obj("зона_хода_STL")).volume()), 1e-6, (width, x, position))
                self.assertAlmostEqual(slider.min_gap(obj("крышка_клевера"), 1), .1, delta=.002)
                expected_gap = .2 * (1 - abs(position))
                self.assertAlmostEqual(slider.min_gap(lever, 1), expected_gap, delta=1e-4)
                self.assertEqual(len(slider.decompose()), 1)
                if abs(position) == 1:
                    # CAD stop is 0.1 mm beyond the illustrative endpoint.
                    self.assertAlmostEqual(slider.min_gap(obj("корпус_клевера"), 1), .1, delta=.002)
                    moved = slider.translate([-.15 * position, 0, 0])
                    self.assertGreater(overlap(moved, obj("корпус_клевера")), .01)
        capped = built(maker.ASSEMBLY, switch_width=1.8, switch_x=3.7, switch_stroke=2.)
        self.assertAlmostEqual(capped.scene.params["half_ход_рычага"], .4, delta=1e-6)
        # The STL rectangle is a swept envelope. The default proxy is narrower,
        # but 1.0 mm is not claimed to be a measurement.
        np.testing.assert_allclose(extents(self.obj("зона_хода_STL")), [3, 1.999, 2], atol=1e-5)
        np.testing.assert_allclose(extents(self.obj("макет_условного_рычага")), [1, 1.8, 1.8], atol=1e-5)
        self.assertAlmostEqual(extents(self.obj("вилка_ствол_л"))[0], 1.6, delta=1e-6)
        self.assertAlmostEqual(extents(self.obj("вилка_ствол_п"))[0], 1.6, delta=1e-6)
        for name in ("лапка_л", "лапка_п"):
            self.assertLess(overlap(self.obj(name), self.obj("вилка")), 1e-6)
            self.assertGreater(self.obj(name).min_gap(self.obj("вилка"), 1), .1)

    def test_fork_insertion_is_offset_and_tabs_require_flex(self):
        fork, slider, lid = (self.obj(n) for n in ("вилка", "ползунок", "крышка_клевера"))
        self.assertGreater(overlap(fork.translate([0, 0, -4]), lid), 1)
        # A sampled passage for the fork *alone* at default lever dimensions.
        for dz in np.linspace(-8, 0, 33):
            self.assertLess(overlap(fork.translate([-1.3, 0, float(dz)]), lid), 1e-6)
        # The complete slider is NOT a rigid interference-free insertion:
        # the snaps have to deform; no stress or force model was solved.
        self.assertGreater(overlap(slider.translate([-1.3, 0, -1]), lid), .5)
        self.assertLess(overlap(slider.translate([-1.3, 0, 0]), lid), 1e-6)
        self.assertGreater(overlap(slider.translate([0, 0, -.2]), lid), .05)

    def test_approach_of_lid_and_slider_in_neutral_pose(self):
        # Sampled rigid descent of the already-assembled lid/slider: no claim
        # about snapping in the slider, tightening, deformation or contacts.
        for dz in np.linspace(-14, 0, 29):
            for name in ("крышка_клевера", "ползунок"):
                moved = self.obj(name).translate([0, 0, float(dz)])
                for obstacle in ("корпус_клевера", "макет_отсека", "макет_условного_рычага"):
                    self.assertLess(overlap(moved, self.obj(obstacle)), 1e-6, (dz, name, obstacle))

    def test_hearts_and_custom_thread_remain_experimental(self):
        for press in (0, .4, 1):
            r = built(maker.ASSEMBLY, **{f"press_{n}": press for n in ("top", "right", "bottom", "left")})
            obj = lambda n: r.scene.objects[n].manifold
            for direction in ("верх", "право", "низ", "лево"):
                spring, heart, body = (obj(n) for n in ("пружина_" + direction, "лист_" + direction, "корпус_клевера"))
                self.assertLess(overlap(spring, body), 1e-6)
                self.assertLess(overlap(spring, heart), 1e-6)
                if press == .4:
                    self.assertGreater(overlap(heart, body), .006)  # rigid click-ridge interference
        coupon = self.scenes[maker.THREAD].scene.objects
        for index, gap in enumerate((.15, .20, .25), 1):
            r = built(maker.ASSEMBLY, thread_gap=gap)
            obj = lambda n: r.scene.objects[n].manifold
            for side, x in (("левый", -15.6), ("правый", 15.6)):
                for dz in np.linspace(-3.2, 0, 17):
                    screw = obj("винт_" + side).translate([-x, 0, 0]).rotate([0, 0, 450 * float(dz)]).translate([x, 0, float(dz)])
                    self.assertLess(overlap(screw, obj("корпус_клевера")), 1e-6)
                    self.assertLess(overlap(screw, obj("крышка_клевера")), 1e-6)
            x = (5, 15, 25)[index - 1]
            block = coupon[f"на_столе_блок_{index}"].manifold
            screw = coupon["винт_Р3_мест"].manifold.rotate([180, 0, 0]).translate([x, 5, .01])
            for dz in np.linspace(0, 4, 21):
                moved = screw.translate([-x, -5, 0]).rotate([0, 0, 450 * float(dz)]).translate([x, 5, float(dz)])
                self.assertLess(overlap(moved, block), 1e-6)

    def test_print_plates_contain_separate_connected_solids(self):
        expected = {maker.PLATE: 13, maker.BUTTON: 4, maker.SLIDER: 3, maker.LED: 2,
                    maker.HOLDER: 3, maker.THREAD: 6, maker.RESISTOR: 1}
        for path, count in expected.items():
            solids = self.scenes[path].visible_solids()
            self.assertEqual(len(solids), count, path.name)
            for obj in solids:
                mesh = obj.manifold
                self.assertEqual(mesh.status(), mf.Error.NoError, obj.name)
                self.assertEqual(len(mesh.decompose()), 1, obj.name)
                self.assertGreater(mesh.volume(), 0)
                self.assertAlmostEqual(bounds(mesh)[0, 2], 0, delta=1e-5, msg=obj.name)
            for a, b in combinations(solids, 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (path.name, a.name, b.name))
        new = self.scenes[maker.PLATE].scene.objects["на_столе_ползунок"].manifold
        self.assertLess(difference(new, self.obj("ползунок").translate([75, 44.2, 9.25])), 1e-6)
        resistor_coupon = self.scenes[maker.RESISTOR].scene.objects
        crop = resistor_coupon["фрагмент_пробы_резистора"].manifold
        self.assertLess(difference(crop, self.obj("корпус_клевера") ^ resistor_coupon["граница_пробы_резистора"].manifold), 1e-6)

    def test_exported_3mf_matches_scenes(self):
        for scene, path, names, title in exp.LAYOUTS:
            objects = self.scenes[scene].visible_solids()
            data = path.read_bytes()
            self.assertTrue(exp.same_3mf(data, exp.make_3mf(objects, names, title, exp.DESCRIPTION)), path.name)
            with zipfile.ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                self.assertFalse(any(n.lower().endswith((".gcode", ".gco")) for n in archive.namelist()))
                model = ET.fromstring(archive.read("3D/3dmodel.model"))
            self.assertEqual(model.get("unit"), "millimeter")
            ns = "{" + CORE + "}"
            meshes = {n.get("name") for n in model.find(ns + "resources").findall(ns + "object") if n.find(ns + "mesh") is not None}
            self.assertEqual(meshes, set(names.values()))
            self.assertEqual(len(model.find(ns + "build")), len(names))

    def test_diagnostics_match_current_parts_and_do_not_hide_errors(self):
        report = json.loads((ROOT / "docs" / "clover_v12_centered_diagnostics.json").read_text(encoding="utf-8"))
        sha = lambda data: hashlib.sha256(data).hexdigest()
        self.assertEqual(report["v10_source_sha256"], maker.V10_SHA256)
        self.assertEqual(report["v11_source_sha256"], maker.SOURCE_SHA256)
        self.assertEqual(report["provided_stl_sha256"], maker.ELECTRONICS_SHA256)
        self.assertEqual(report["assembly_sha256"], sha(maker.ASSEMBLY.read_bytes()))
        for _scene, plate, _names, _title in exp.LAYOUTS:
            self.assertEqual(report["plates_sha256"][plate.name], sha(plate.read_bytes()), plate.name)
        self.assertEqual(set(report["standard_probes"]), set(exp.PROBE_OBJECTS))
        for label, (scene, name) in exp.PROBE_OBJECTS.items():
            item = report["standard_probes"][label]
            mesh = export_stl([self.scenes[scene].scene.objects[name]])
            self.assertEqual(item["oriented_facet_sha256"], oriented_facet_sha256(mesh), label)
            self.assertEqual(item["process_exit_code"], 0, label)
            if item["warnings"]:
                self.assertNotEqual(item["status"], "completed_without_reported_warning", label)
        self.assertEqual(report["standard_probes"]["body"]["status"], "completed_with_engine_warning")
        self.assertEqual(report["fine_screw_attempt"]["status"], "engine_reported_error_not_a_clean_slice")
        self.assertTrue(any(w.startswith("[error]") for w in report["fine_screw_attempt"]["warnings"]))

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent readback")
    def test_independent_3mf_readback(self):
        for _scene, path, names, _title in exp.LAYOUTS:
            model = lib3mf.get_wrapper().CreateModel()
            reader = model.QueryReader("3mf")
            reader.ReadFromFile(str(path))
            self.assertEqual(reader.GetWarningCount(), 0, path.name)
            meshes, count = model.GetMeshObjects(), 0
            while meshes.MoveNext():
                mesh = meshes.GetCurrentMeshObject()
                self.assertTrue(mesh.IsManifoldAndOriented(), mesh.GetName())
                count += 1
            self.assertEqual(count, len(names))
            items, count = model.GetBuildItems(), 0
            while items.MoveNext():
                count += 1
            self.assertEqual(count, len(names))

    @unittest.skipIf(cgal is None, "install libigl for independent self-intersection detection")
    def test_exported_meshes_have_no_detected_self_intersections(self):
        ns = "{" + CORE + "}"
        total = 0
        for _scene, path, _names, _title in exp.LAYOUTS:
            with zipfile.ZipFile(path) as archive:
                model = ET.fromstring(archive.read("3D/3dmodel.model"))
            for obj in model.find(ns + "resources").findall(ns + "object"):
                mesh = obj.find(ns + "mesh")
                if mesh is None:
                    continue
                vertices = np.asarray([[float(n.attrib[d]) for d in ("x", "y", "z")]
                                       for n in mesh.find(ns + "vertices")], dtype=np.float64)
                faces = np.asarray([[int(n.attrib[d]) for d in ("v1", "v2", "v3")]
                                    for n in mesh.find(ns + "triangles")], dtype=np.int64)
                _, _, pairs, _, _ = cgal.remesh_self_intersections(vertices, faces, detect_only=True, first_only=False)
                self.assertEqual(len(pairs), 0, (path.name, obj.get("name")))
                total += 1
        self.assertEqual(total, 32)


if __name__ == "__main__":
    unittest.main()
