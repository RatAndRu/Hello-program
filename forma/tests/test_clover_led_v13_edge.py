"""CAD regression checks for the separate, UNPRINTED V13 edge-LED prototype.

Rigid sampled booleans and generic slices do not prove flexure, printability,
accessible supports, actual lever dimensions, electrical function or safety.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import json
import os
import shutil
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
import make_clover_led_v12_centered as v12  # noqa: E402
import make_clover_led_v13_edge as maker  # noqa: E402
import export_clover_led_v13_edge as exp  # noqa: E402


def built(path, **overrides):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent,
                   overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def overlap(a, b):
    return abs((a ^ b).volume())


def difference(a, b):
    return abs((a - b).volume()) + abs((b - a).volume())


def bounds(a):
    return np.asarray(a.bounding_box()).reshape(2, 3)


def extents(a):
    return np.diff(bounds(a), axis=0)[0]


def filled_outer_projection(solids):
    """Outer XY contours with holes filled, not net material or adhesion area.

    These assemblies have no positive islands nested inside negative holes.
    """
    projected = mf.CrossSection.batch_boolean([s.project() for s in solids], mf.OpType.Add)
    result = 0.0
    for polygon in projected.to_polygons():
        points = np.asarray(polygon)
        signed_area = (np.dot(points[:, 0], np.roll(points[:, 1], -1)) -
                       np.dot(points[:, 1], np.roll(points[:, 0], -1))) / 2
        result += max(0, signed_area)
    return result


class EdgeV13Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly = built(maker.ASSEMBLY)
        cls.scenes = {scene: built(scene) for scene, *_ in exp.LAYOUTS}
        cls.previous = built(v12.ASSEMBLY)

    def obj(self, name):
        return self.assembly.scene.objects[name].manifold

    def test_sources_are_pinned_and_earlier_version_unchanged(self):
        sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(sha(maker.SOURCE), maker.SOURCE_SHA256)
        self.assertEqual(sha(maker.ELECTRONICS), maker.ELECTRONICS_SHA256)
        self.assertEqual(maker.REFERENCE.read_bytes(), maker.ELECTRONICS.read_bytes())
        self.assertEqual(len(maker.outputs()), 8)
        for path, data in maker.outputs().items():
            self.assertEqual(path.read_text(encoding="utf-8"), data, path.name)
        script = maker.ASSEMBLY.read_text(encoding="utf-8")
        self.assertIn("ЗОНА ХОДА, а не размер рычага", script)
        self.assertIn("import file=clover_v13_reference_electronics.stl", script)
        self.assertIn("условно согнутые ножки", script)
        for path, *_ in exp.LAYOUTS:
            self.assertNotIn("import file=clover_v13_reference_electronics.stl", path.read_text(encoding="utf-8"))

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

    def test_dimensions_and_preserved_internal_orientation(self):
        body = self.obj("корпус_клевера")
        np.testing.assert_allclose(extents(body), [44.775, 54.3, 11], atol=.002)
        old_body = self.previous.scene.objects["корпус_клевера"].manifold
        np.testing.assert_allclose(extents(old_body), [44.775, 52.3875, 12], atol=.002)
        self.assertAlmostEqual(extents(self.obj("крышка_клевера"))[2], 1.2, delta=1e-5)
        for name in ("макет_отсека", "макет_резистора", "ручка_очищ", "лапка_л", "лапка_п",
                     "вилка_мост", "вилка_ствол_л", "вилка_ствол_п"):
            self.assertLess(difference(self.obj(name), self.previous.scene.objects[name].manifold), 1e-6, name)
        # The exterior and switch prongs stay put, while the fork's stem and
        # horizontal bridge are purposefully changed to straighten the base.
        self.assertGreater(difference(self.obj("ползунок"), self.previous.scene.objects["ползунок"].manifold), 1)
        self.assertAlmostEqual(np.mean(bounds(self.obj("вилка_шея"))[:, 0]), 2.0, delta=1e-6)
        np.testing.assert_allclose(bounds(self.obj("вилка_связь"))[:, 2], [-6.1, -5.1], atol=1e-6)
        self.assertAlmostEqual(self.obj("вилка_связь").volume(), np.prod(extents(self.obj("вилка_связь"))), delta=1e-6)
        old_heart = self.previous.scene.objects["сердце_мест"].manifold.translate([0, 0, -1])
        self.assertLess(difference(self.obj("сердце_мест"), old_heart), 1e-5)
        self.assertEqual(len(body.decompose()), 1)
        mechanical = [o.manifold for o in self.assembly.visible_solids() if not o.name.startswith("макет_")]
        total = max(bounds(o)[1, 2] for o in mechanical) - min(bounds(o)[0, 2] for o in mechanical)
        self.assertAlmostEqual(total, 14.2, delta=.002)
        # Filled outer silhouette is about 1% larger; the bounding rectangle is
        # 3.6% larger. Net material projection would exclude through-cavities.
        old_mechanical = [o.manifold for o in self.previous.visible_solids() if not o.name.startswith("макет_")]
        self.assertAlmostEqual(filled_outer_projection(old_mechanical), 1607.46, delta=.1)
        self.assertAlmostEqual(filled_outer_projection(mechanical), 1622.76, delta=.1)
        all_solids = [o.manifold for o in self.assembly.visible_solids()]
        all_height = max(bounds(o)[1, 2] for o in all_solids) - min(bounds(o)[0, 2] for o in all_solids)
        self.assertAlmostEqual(all_height, 14.2, delta=.002)

    def test_centered_lug_bore_and_surface_diamond(self):
        lug, body = self.obj("ушко_сырец"), self.obj("корпус_клевера")
        self.assertAlmostEqual(np.mean(bounds(lug)[:, 2]), -2.3, delta=1e-6)
        self.assertAlmostEqual(np.mean(bounds(body)[:, 2]), -2.3, delta=1e-6)
        self.assertLess(bounds(lug)[1, 1], -17.9)
        self.assertGreater(bounds(self.obj("LED_крепление"))[0, 1], 18)
        bore = mf.Manifold.cylinder(3.4, 2.15, 2.15, 128).translate([0, -23.5, -4.0])
        self.assertLess(overlap(bore, body), 1e-6)
        removed = lug ^ self.obj("ромб_ушка")
        self.assertGreater(removed.volume(), .12)
        self.assertAlmostEqual(extents(removed)[2], .4, delta=1e-5)
        self.assertLess(overlap(removed, body), 1e-6)
        # Direct ray verifies a visible depression, rather than a hidden void.
        center = body.ray_cast([0, -20.7, 5], [0, -20.7, -5])[0].position[2]
        outside = body.ray_cast([.5, -20.7, 5], [.5, -20.7, -5])[0].position[2]
        self.assertAlmostEqual(outside - center, .4, delta=1e-5)
        self.assertGreater(self.obj("ушко").min_gap(self.obj("лист_низ"), 1), .22)
        self.assertGreater(self.obj("ушко").min_gap(self.obj("макет_отсека"), 1), .24)

    def test_led_entry_shoulder_and_removable_snap(self):
        body, led, clip = (self.obj(n) for n in ("корпус_клевера", "макет_LED_целый", "зажим_LED"))
        self.assertEqual(len(clip.decompose()), 1)
        self.assertLess(overlap(led, body), 1e-6)
        self.assertLess(overlap(led, clip), 1e-6)
        self.assertLess(overlap(body, clip), 1e-6)
        self.assertAlmostEqual(led.min_gap(body, 1), .1, delta=.001)
        self.assertGreater(led.min_gap(clip, 1), .14)
        self.assertGreater(clip.min_gap(body, 1), .15)
        # Model insertion from the FACE, before the separate clip. The exact
        # STL legs are short and straight; the real ones may not follow this path.
        for dz in np.linspace(0, 10, 21):
            self.assertLess(overlap(led.translate([0, 0, float(dz)]), body), 1e-6, dz)
        # The seat blocks retreat to the back; the crown blocks travel forwards.
        # The real latch flex, holding force and durability are NOT simulated.
        self.assertGreater(overlap(led.translate([0, 0, -.2]), body), .05)
        self.assertGreater(overlap(led.translate([0, 0, .5]), clip), .1)
        self.assertGreater(overlap(clip.translate([0, 0, .5]), body), .1)
        gauge = self.scenes[maker.LED].scene.objects["калибр_LED"].manifold.translate([0, 22.3, -5])
        self.assertLess(overlap(gauge, body), 1e-6)
        self.assertLess(overlap(gauge, clip), 1e-6)
        self.assertGreater(overlap(gauge.translate([0, 0, -.2]), body), .1)
        self.assertGreater(overlap(gauge.translate([0, 0, .5]), clip), .1)

    def test_mock_wire_paths_are_contiguous_but_not_a_circuit(self):
        wleft, wright = (self.obj("макет_провод_" + s) for s in ("л", "п"))
        self.assertGreater(wleft.min_gap(wright, 10), 5)
        obstacles = ["корпус_клевера", "крышка_клевера", "макет_отсека", "ползунок",
                     "макет_условного_рычага", "зажим_LED"]
        obstacles += [prefix + direction for prefix in ("лист_", "пружина_")
                      for direction in ("верх", "право", "низ", "лево")]
        for side, wire in (("л", wleft), ("п", wright)):
            channel = self.obj("канал_провод_" + side)
            self.assertEqual(len(channel.decompose()), 1)
            self.assertEqual(len(wire.decompose()), 1)
            self.assertLess(abs((wire - channel).volume()), 1e-7)
            self.assertGreater(overlap(channel, self.obj("LED_канал")), 1)
            self.assertGreater(overlap(channel, self.obj("камера")), 1)
            self.assertGreater(overlap(wire, self.obj("макет_ножка_" + side)), .01)
            for name in obstacles:
                self.assertLess(overlap(wire, self.obj(name)), 1e-6, (side, name))
        self.assertGreater(overlap(wright, self.obj("макет_резистора")), .001)
        self.assertLess(overlap(wleft, self.obj("макет_резистора")), 1e-6)
        self.assertGreater(overlap(self.obj("канал_провод_п"), self.obj("карман_резистора")), 1)
        self.assertGreater(overlap(self.obj("канал_провод_л"), self.obj("D_вырез")), .1)
        # The right-hand channel slightly joins the heart cavity: the wire is
        # only a proxy. Clearances, isolation and connection to unknown contacts
        # cannot be inferred from this CAD overlap.
        self.assertGreater(overlap(self.obj("канал_провод_п"), self.obj("рез_кнопка_верх")), .1)
        cut = self.obj("крышка_пластина") - self.obj("крышка_клевера")
        self.assertGreater(cut.volume(), .3)
        self.assertGreater(bounds(cut)[0, 2] - bounds(self.obj("крышка_клевера"))[0, 2], .68)

    def test_default_assembly_all_other_pairs_do_not_overlap(self):
        intentional = {frozenset(("макет_провод_п", "макет_LED")),
                       frozenset(("макет_провод_л", "макет_LED")),
                       frozenset(("макет_провод_п", "макет_резистора"))}
        found = set()
        for a, b in combinations(self.assembly.visible_solids(), 2):
            pair = frozenset((a.name, b.name))
            volume = overlap(a.manifold, b.manifold)
            if pair in intentional:
                self.assertGreater(volume, .001, pair)
                found.add(pair)
            else:
                self.assertLess(volume, 1e-6, pair)
        self.assertEqual(found, intentional)

    def test_spring_rigid_placement_and_stops_at_default(self):
        body = self.obj("корпус_клевера")
        for direction, shift in (("верх", (1.9, 0)), ("право", (0, -1.9)),
                                 ("низ", (-1.9, 0)), ("лево", (0, 1.9))):
            spring, heart = self.obj("пружина_" + direction), self.obj("лист_" + direction)
            self.assertLess(overlap(spring, body), 1e-6)
            self.assertLess(overlap(spring, heart), 1e-6)
            for dz in np.linspace(0, 5, 11):
                inserted = spring.translate([shift[0], shift[1], float(dz)])
                self.assertLess(overlap(inserted, body), 1e-6, (direction, dz))
            for f in np.linspace(0, 1, 11):
                inserted = spring.translate([shift[0] * f, shift[1] * f, 0])
                self.assertLess(overlap(inserted, body), 1e-6, (direction, f))
            self.assertGreater(overlap(spring.translate([0, 0, .15]), body), .01)
            self.assertGreater(overlap(spring.translate([shift[0] * .5, shift[1] * .5, 0]), heart), .01)

    def test_sampled_heart_motion_and_intentional_click_interference(self):
        for press in (0, .2, .4, .6, .8, 1):
            r = built(maker.ASSEMBLY, **{f"press_{d}": press for d in ("top", "right", "bottom", "left")})
            obj = lambda n: r.scene.objects[n].manifold
            for direction in ("верх", "право", "низ", "лево"):
                heart, spring, body = (obj(n) for n in ("лист_" + direction, "пружина_" + direction, "корпус_клевера"))
                self.assertLess(overlap(spring, body), 1e-6, (press, direction))
                self.assertLess(overlap(spring, heart), 1e-6, (press, direction))
                hit = heart ^ body
                if press == .4:
                    self.assertGreater(hit.volume(), .006)
                    # Intended click ridge, not the newly beveled spring stops.
                    self.assertLess(abs((hit - obj("гребень_" + direction)).volume()), 1e-6)
                else:
                    self.assertLess(abs(hit.volume()), 1e-6, (press, direction))
            self.assertLess(overlap(obj("лист_верх"), obj("макет_LED")), 1e-6)
            self.assertGreater(obj("лист_верх").min_gap(obj("макет_LED"), 1), .42)
            self.assertLess(overlap(obj("лист_верх"), obj("макет_провод_п")), 1e-6)
            self.assertGreater(obj("лист_верх").min_gap(obj("макет_провод_п"), 1), .24)

    def test_slider_fork_sampled_insertion_and_stops(self):
        fork, slider = self.obj("вилка"), self.obj("ползунок")
        lid, body, battery = (self.obj(n) for n in ("крышка_клевера", "корпус_клевера", "макет_отсека"))
        for dz in np.linspace(-10, 0, 21):
            inserted = fork.translate([-1.3, 0, float(dz)])
            for obstacle in (lid, body, battery):
                self.assertLess(overlap(inserted, obstacle), 1e-6, dz)
        # This is NOT a rigid assembly path for the full slider: the snap arms
        # must flex, and neither deformation nor successful mounting is proven.
        self.assertGreater(overlap(fork.translate([0, 0, -6.5]), lid), .01)
        self.assertGreater(overlap(slider.translate([-1.3, 0, -1.5]), lid), .01)
        for dx in (-1.2, 1.2):
            self.assertLess(overlap(slider.translate([dx, 0, 0]), body), 1e-6)
        for dx in (-1.4, 1.4):
            self.assertGreater(overlap(slider.translate([dx, 0, 0]), body), .01)

    def test_assumed_switch_and_sampled_motion(self):
        states = ((1., 3.5, 2.), (.6, 3.3, 2.), (.6, 3.5, 2.4), (1.8, 3.7, .8))
        for width, x, stroke in states:
            for position in (-1, 0, 1):
                r = built(maker.ASSEMBLY, switch_width=width, switch_x=x,
                          switch_stroke=stroke, slider_pos=position)
                obj = lambda n: r.scene.objects[n].manifold
                slider, lever = obj("ползунок"), obj("макет_условного_рычага")
                for obstacle in ("корпус_клевера", "крышка_клевера", "макет_отсека",
                                 "макет_условного_рычага", "макет_провод_п", "макет_провод_л"):
                    self.assertLess(overlap(slider, obj(obstacle)), 1e-6, (width, x, position, obstacle))
                self.assertLess(abs((lever - obj("зона_хода_STL")).volume()), 1e-6)
                self.assertAlmostEqual(slider.min_gap(lever, 1), .2 * (1 - abs(position)), delta=1e-4)
        np.testing.assert_allclose(extents(self.obj("зона_хода_STL")), [3, 1.999, 2], atol=1e-5)

    def test_separate_print_scenes_on_bed_and_no_collisions(self):
        expected = {maker.PLATE: 14, maker.BUTTON: 3, maker.SLIDER: 3, maker.LED: 3,
                    maker.HOLDER: 3, maker.THREAD: 6, maker.RESISTOR: 1}
        for path, count in expected.items():
            solids = self.scenes[path].visible_solids()
            self.assertEqual(len(solids), count, path.name)
            for obj in solids:
                mesh = obj.manifold
                self.assertEqual(mesh.status(), mf.Error.NoError, obj.name)
                self.assertEqual(len(mesh.decompose()), 1, (path.name, obj.name))
                self.assertGreater(mesh.volume(), 0)
                self.assertAlmostEqual(bounds(mesh)[0, 2], 0, delta=1e-5, msg=obj.name)
            for a, b in combinations(solids, 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (path.name, a.name, b.name))
        printed_body = self.scenes[maker.PLATE].scene.objects["на_столе_корпус"].manifold
        self.assertLess(difference(printed_body, self.obj("корпус_клевера").translate([27, 30, 7.8])), 1e-6)

    def test_exported_3mf_matches_sources(self):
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

    def test_diagnostics_match_current_parts_and_report_warnings(self):
        report = json.loads((ROOT / "docs" / "clover_v13_edge_diagnostics.json").read_text(encoding="utf-8"))
        sha = lambda data: hashlib.sha256(data).hexdigest()
        self.assertEqual(report["v12_source_sha256"], maker.SOURCE_SHA256)
        self.assertEqual(report["provided_stl_sha256"], maker.ELECTRONICS_SHA256)
        self.assertEqual(report["assembly_sha256"], sha(maker.ASSEMBLY.read_bytes()))
        for _scene, plate, _names, _title in exp.LAYOUTS:
            self.assertEqual(report["plates_sha256"][plate.name], sha(plate.read_bytes()), plate.name)
        self.assertEqual(set(report["buildplate_probes"]), set(exp.PROBE_OBJECTS))
        self.assertIn("Failing to discretize parabola", "\n".join(report["buildplate_probes"]["body"]["warnings"]))
        self.assertIn("transition on segment lies outside of segment", "\n".join(
            report["comparison_probes"]["screw_fine_no_support"]["warnings"]))
        for label, (scene, name) in exp.PROBE_OBJECTS.items():
            item = report["buildplate_probes"][label]
            mesh = export_stl([self.scenes[scene].scene.objects[name]])
            self.assertEqual(item["oriented_facet_sha256"], oriented_facet_sha256(mesh), label)
            self.assertEqual(item["process_exit_code"], 0, label)
            if item["warnings"]:
                self.assertNotEqual(item["status"], "completed_without_reported_warning", label)
        for label in ("body", "button_body"):
            regions = {r["name"]: r for r in report["buildplate_probes"][label]["regions"]}
            for name in ("lower_wedge_window", "upper_wedge_window"):
                self.assertEqual(regions[name]["support_segments_by_layer"], {}, (label, name))
                self.assertGreater(sum(regions[name]["model_segments_by_layer"].values()), 0)
            self.assertGreater(sum(regions["heart_cavity"]["support_segments_by_layer"].values()), 0)
        for item in report["comparison_probes"].values():
            if any("[error]" in w for w in item["warnings"]):
                self.assertEqual(item["status"], "engine_reported_error_not_a_clean_slice")

    @unittest.skipIf(lib3mf is None, "install lib3mf for independent 3MF readback")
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

    @unittest.skipIf(cgal is None, "install libigl for self-intersection detection")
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
        self.assertEqual(total, 33)

    def test_parameterized_export_and_invalid_lever(self):
        script = ROOT / "tools" / "export_clover_led_v13_edge.py"
        env = dict(os.environ, PYTHONPATH=f"{ROOT}:{ROOT / 'tools'}", OMP_NUM_THREADS="1")
        with tempfile.TemporaryDirectory() as folder:
            common = [sys.executable, str(script), "--variant-dir", folder]
            good = subprocess.run(common + ["--switch-width", "1.2", "--switch-x", "3.5",
                                           "--switch-stroke", "1.6", "--thread-gap", "0.25"],
                                  env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(good.returncode, 0, good.stderr)
            for suffix in ("PARTS", "SLIDER_TEST"):
                path = Path(folder) / f"clover_V13_EDGE_VARIANT_{suffix}.3mf"
                self.assertTrue(path.is_file(), path)
                with zipfile.ZipFile(path) as archive:
                    self.assertIsNone(archive.testzip())
                    self.assertFalse(any(n.lower().endswith(".gcode") for n in archive.namelist()))
            bad = subprocess.run(common + ["--switch-width", "1.8", "--switch-x", "3.7",
                                          "--switch-stroke", "2.4"],
                                 env=env, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("do not fit", bad.stderr)


if __name__ == "__main__":
    unittest.main()
