"""Digital regressions for the two *unprinted* V15 clover prototypes.

CAD/mesh/slicer checks do not validate real snap flexibility, fatigue, support
removal, switch dimensions, wiring, insulation, seam placement or safety.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import hashlib
import json
import os
import shutil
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
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.geometry import export_stl
from forma.run import build
from collect_clover_led_v9_cleaned_diagnostics import oriented_facet_sha256
from export_clover_led_threaded_prototype import CORE
import collect_clover_led_v15_dual_diagnostics as diagnostics
import export_clover_led_v15_dual as exp
import make_clover_led_v15_dual as maker


def built(path: Path, **overrides):
    result = build(path.read_text(encoding='utf-8'), base_dir=path.parent,
                   overrides=overrides, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def from_text(text: str, base_dir: Path):
    result = build(text, base_dir=base_dir, analyze_model=False)
    if not result.ok:
        raise AssertionError(result.error)
    return result


def volume(solid):
    return abs(solid.volume())


def overlap(a, b):
    return volume(a ^ b)


def difference(a, b):
    return volume(a - b) + volume(b - a)


def bounds(solid):
    return np.asarray(solid.bounding_box()).reshape(2, 3)


def extents(solid):
    return np.diff(bounds(solid), axis=0)[0]


def section_intersections_y(solid, z: float, x: float):
    """Y crossings of a vertical line in a manifold's XY section at Z.

    These are point samples only, not a guarantee of continuous surface,
    uniform normal depth, print paths or the slicer's seam selection.
    """
    ys = []
    for polygon in solid.slice(float(z)).to_polygons():
        for a, b in zip(polygon, np.roll(polygon, -1, axis=0)):
            if (a[0] <= x < b[0]) or (b[0] <= x < a[0]):
                ys.append(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))
    return sorted(ys)


def no_grooves(path: Path):
    text = path.read_text(encoding='utf-8')
    for cut in ('ромб_ушка', 'ромб_LED'):
        old = f'корпус_клевера = difference [корпус_клевера,{cut}]'
        assert text.count(old) == 1
        text = text.replace(old, 'корпус_клевера = translate [корпус_клевера] offset=[0,0,0]')
    return from_text(text, path.parent).scene.objects['корпус_клевера'].manifold


class DualV15Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assemblies = {kind: built(path) for kind, path in maker.ASSEMBLIES.items()}
        cls.scenes = {scene: built(scene) for _, scene, _, _, _ in exp.LAYOUTS}

    def obj(self, kind, name):
        return self.assemblies[kind].scene.objects[name].manifold

    def test_01_pinned_sources_and_editable_separate_scenes(self):
        self.assertEqual(hashlib.sha256(maker.SOURCE.read_bytes()).hexdigest(), maker.SOURCE_SHA256)
        self.assertEqual(hashlib.sha256(maker.v14.ELECTRONICS.read_bytes()).hexdigest(),
                         maker.v14.ELECTRONICS_SHA256)
        self.assertEqual(maker.REFERENCE.read_bytes(), maker.v14.ELECTRONICS.read_bytes())
        self.assertEqual(len(maker.outputs()), 15)
        for path, text in maker.outputs().items():
            self.assertEqual(path.read_text(encoding='utf-8'), text, path.name)
        for kind, path in maker.ASSEMBLIES.items():
            text = path.read_text(encoding='utf-8')
            self.assertIn('import file=clover_v15_reference_electronics.stl', text)
            self.assertIn('hide макет_провод_черный', text)
            self.assertIn('hide макет_провод_красный', text)
            self.assertNotIn('зажим_LED', text)
            self.assertIn('ЗОНА ХОДА', text)
            visible = self.assemblies[kind].visible_solids()
            self.assertEqual(len(visible), 17)
            self.assertFalse(any('провод' in o.name or 'зажим' in o.name for o in visible))
        for _, scene, _, _, _ in exp.LAYOUTS:
            self.assertNotIn('import file=', scene.read_text(encoding='utf-8'), scene.name)

    def test_02_cli_and_local_gui_reference_location(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); cli = root / 'scenes'; gui = root / 'gui_data'
            cli.mkdir(); (gui / 'imports').mkdir(parents=True)
            for dest in (cli, gui / 'imports'):
                shutil.copyfile(maker.REFERENCE, dest / maker.REFERENCE.name)
            for kind, path in maker.ASSEMBLIES.items():
                script = path.read_text(encoding='utf-8')
                a, b = from_text(script, cli), from_text(script, gui)
                for name in ('макет_отсека', 'макет_LED', 'макет_резистора'):
                    self.assertLess(difference(a.scene.objects[name].manifold,
                                               b.scene.objects[name].manifold), 1e-6, (kind, name))

    def test_03_thickness_centered_edge_socket_and_lug(self):
        for kind in ('side', 'center'):
            g = lambda n: self.obj(kind, n)
            body = g('корпус_клевера')
            expected = ([44.775, 52.65, 11.8] if kind == 'side'
                        else [44.775, 50.3875, 12.8])
            np.testing.assert_allclose(extents(body), expected, atol=.002)
            self.assertEqual(len(body.decompose()), 1)
            self.assertAlmostEqual(extents(g('заготовка_корпуса'))[2], 11.8, delta=1e-6)
            self.assertAlmostEqual(bounds(g('заготовка_корпуса'))[0, 2], -7.8, delta=1e-6)
            self.assertAlmostEqual(np.mean(bounds(g('ушко_сырец'))[:, 2]), -1.9, delta=1e-6)
            self.assertLess(bounds(g('ушко_сырец'))[1, 1], -17.9)
            bore = mf.Manifold.cylinder(3.4, 2.15, 2.15, 128).translate([0, -23.5, -3.6])
            self.assertLess(overlap(bore, body), 1e-6)
        socket = self.obj('side', 'LED_камера')
        self.assertAlmostEqual(np.mean(bounds(socket)[:, 2]), -1.9, delta=1e-6)
        led = self.obj('side', 'макет_LED')
        expected = (self.obj('side', 'LED_STL').translate([0, -16.109, 0])
                    .rotate([-90, 0, 0]).rotate([0, 90, 0]).translate([0, 21.8, -1.9]))
        self.assertLess(difference(led, expected), 1e-6)
        self.assertGreater(bounds(led)[1, 1], bounds(self.obj('side', 'корпус_клевера'))[1, 1] + 5)
        self.assertLess(bounds(self.obj('center', 'макет_LED_целый'))[0, 2], 0)
        self.assertAlmostEqual(bounds(self.obj('center', 'макет_LED'))[0, 2], .1, delta=1e-6)
        self.assertAlmostEqual(bounds(self.obj('center', 'корпус_клевера'))[1, 2], 5, delta=1e-6)

    def test_04_grooves_have_sampled_depth_and_do_not_cut_the_lug_or_snap_slots(self):
        for kind, path in maker.ASSEMBLIES.items():
            g = lambda n: self.obj(kind, n)
            body, before = g('корпус_клевера'), no_grooves(path)
            self.assertLess(volume(body - before), 1e-6)
            self.assertGreater(volume(before - body), 9)
            self.assertLess(overlap(g('ушко_сырец'), g('ромб_ушка')), 1e-6)
            self.assertGreater(overlap(g('заготовка_корпуса'), g('ромб_ушка')), 5)
            self.assertLess(overlap(g('ромб_LED'), g('LED_пазы')), 1e-6)
            # Along a middle line of the ear diamond, compare Y displacement;
            # the curved body makes this larger than the 0.4 mm XY offset.
            for x in np.linspace(.01, 7, 29):
                for sx in (-1, 1):
                    for sz in (-1, 1):
                        z = -1.9 + sz * 5 * (1 - x / 7.35)
                        a = section_intersections_y(before, z, sx*x)
                        b = section_intersections_y(body, z, sx*x)
                        self.assertTrue(a and b, (kind, x, sx, sz))
                        self.assertGreater(b[0] - a[0], .395)
                        self.assertLess(b[0] - a[0], .49)
            # The LED ring's midpoint is sampled on all four sides, including
            # above the relief slots. Side uses Y; center uses Z after rotation.
            first, last = (before, body) if kind == 'side' else (before.rotate([90, 0, 0]),
                                                                 body.rotate([90, 0, 0]))
            for x in np.linspace(.025, 4.45, 32):
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        h = sy * (4.475-x) + (-1.9 if kind == 'side' else 0)
                        a = section_intersections_y(first, h, sx*x)
                        b = section_intersections_y(last, h, sx*x)
                        self.assertTrue(a and b, (kind, x, sx, sy))
                        depth = (a[-1]-b[-1]) if kind == 'side' else (b[0]-a[0])
                        self.assertAlmostEqual(depth, .4, delta=1e-4, msg=(kind, x, sx, sy))

    def test_05_flat_roof_except_explicit_LED_passages(self):
        for kind in ('side', 'center'):
            g = lambda n: self.obj(kind, n)
            roof, body = g('потолок_сплошной'), g('корпус_клевера')
            self.assertAlmostEqual(bounds(roof)[0, 2], .25, delta=1e-6)
            self.assertAlmostEqual(bounds(roof)[1, 2], .85, delta=1e-6)
            projection = mf.CrossSection.batch_boolean([g('D_вырез').project(),
                                                         g('рычаг_камера').project()], mf.OpType.Add)
            self.assertAlmostEqual(roof.volume(), projection.area() * .6, delta=1e-4)
            self.assertLess((projection-roof.project()).area(), 1e-6)
            # The only missing roof material is the intentional LED channel.
            self.assertLess(difference(roof-body, roof ^ g('LED_канал')), 1e-5)
            self.assertLess(overlap(g('D_вырез'), body), 1e-6)
            self.assertLess(overlap(g('рычаг_камера'), body), 1e-6)

    def test_06_actual_heart_pockets_separated_from_electronics(self):
        channels = ('D_вырез', 'камера', 'карман_резистора_у_LED',
                    'канал_питания', 'LED_канал', 'LED_пазы')
        for kind in ('side', 'center'):
            g = lambda n: self.obj(kind, n)
            body = g('корпус_клевера')
            electronics = g(channels[0])
            for name in (*channels[1:], 'гнездо_крышки', 'раструб_гнезда', 'пазы_отсека'):
                electronics += g(name)
            expected_wall = (g('ограда_отсека') ^ g('карманы_сердец')) - electronics
            self.assertGreater(expected_wall.volume(), 50)
            self.assertLess(volume(expected_wall - body), 1e-6)
            expected_res_wall = g('ограда_резистора') - electronics
            self.assertGreater(expected_res_wall.volume(), 3)
            self.assertLess(volume(expected_res_wall - body), 1e-6)
            for direction in ('верх', 'право', 'низ', 'лево'):
                # Ignore tiny isolated intersections belonging to electronic
                # passages; select the large actual free heart-pocket component.
                parts = (g('рез_кнопка_'+direction) - body).decompose()
                free = max(parts, key=lambda x: volume(x))
                self.assertGreater(free.volume(), 400, (kind, direction))
                for name in channels:
                    self.assertLess(overlap(free, g(name)), 1e-6, (kind, direction, name))
                    self.assertGreater(free.min_gap(g(name), 1), .27, (kind, direction, name))
            if kind == 'side':
                sleeve = (g('LED_оболочки') ^ g('карманы_сердец')) - electronics
                self.assertGreater(sleeve.volume(), 1)
                self.assertLess(volume(sleeve-body), 1e-6)

    def test_07_default_visible_objects_do_not_intersect(self):
        for kind, assembly in self.assemblies.items():
            for a, b in combinations(assembly.visible_solids(), 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (kind, a.name, b.name))
            self.assertGreater(self.obj(kind, 'макет_резистора').min_gap(self.obj(kind, 'ползунок'), 1), .29)

    def test_08_sampled_LED_paths_require_snap_flex(self):
        for kind in ('side', 'center'):
            g = lambda n: self.obj(kind, n)
            body, led, claws = (g(n) for n in ('корпус_клевера', 'макет_LED', 'LED_защёлки'))
            fixed = body - claws
            self.assertLess(volume(claws-body), 1e-6)
            self.assertLess(overlap(led, body), 1e-6)
            self.assertGreater(led.min_gap(body, 1), .045)
            coupon = self.scenes[maker.EXAMPLES/f'clover_keychain_led_v15_{kind}_led_test.forma']
            gauge = coupon.scene.objects['калибр_LED'].manifold
            gauge = (gauge.rotate([-90, 0, 0]).translate([0, 20.8, -1.9]) if kind == 'side'
                     else gauge.translate([0, 0, 1.5]))
            self.assertLess(overlap(gauge, body), 1e-6)
            axis = 1 if kind == 'side' else 2
            for part in (led, gauge):
                for shift in np.linspace(0, 10, 21):
                    vector = [0., 0., 0.]; vector[axis] = float(shift)
                    self.assertLess(overlap(part.translate(vector), fixed), 1e-6, (kind, shift))
                inward = [0., 0., 0.]; inward[axis] = -.2
                self.assertGreater(overlap(part.translate(inward), fixed), .1)
                snap = [0., 0., 0.]; snap[axis] = .5
                self.assertGreater(overlap(part.translate(snap), claws), .001, kind)
            # Rigid interference with a latch is NOT a successful flex test.

    def test_09_discrete_heart_and_spring_motion(self):
        params = ('top', 'right', 'bottom', 'left')
        for kind, path in maker.ASSEMBLIES.items():
            for step in range(11):
                press = step / 10
                r = built(path, **{f'press_{d}': press for d in params})
                g = lambda n: r.scene.objects[n].manifold
                for d in ('верх', 'право', 'низ', 'лево'):
                    heart, spring, body = (g(n) for n in ('лист_'+d, 'пружина_'+d, 'корпус_клевера'))
                    hit = heart ^ body
                    self.assertLess(volume(hit-g('гребень_'+d)), 1e-6, (kind, press, d))
                    self.assertLess(volume(hit), .004, (kind, press, d))
                    if step == 4:
                        self.assertGreater(volume(hit), .003, (kind, press, d))
                    self.assertLess(overlap(spring, body), 1e-6, (kind, press, d))
                    self.assertLess(overlap(spring, heart), 1e-6, (kind, press, d))
                    self.assertLess(overlap(heart, g('потолок_сплошной')), 1e-6, (kind, press, d))
            # Sampled rigid intersections at the crest imply flex is needed;
            # they do not predict force, return, sound or fatigue.

    def test_10_sampled_slider_and_assumed_lever(self):
        choices = ((1, 3.5, 2), (.6, 3.3, 2), (1.8, 3.7, .8))
        for kind, path in maker.ASSEMBLIES.items():
            for width, x, stroke in choices:
                for pos in (-1, 0, 1):
                    r = built(path, switch_width=width, switch_x=x, switch_stroke=stroke, slider_pos=pos)
                    g = lambda n: r.scene.objects[n].manifold
                    slider, lever = g('ползунок'), g('макет_условного_рычага')
                    for name in ('корпус_клевера', 'крышка_клевера', 'макет_отсека',
                                 'макет_LED', 'макет_резистора', 'макет_условного_рычага'):
                        self.assertLess(overlap(slider, g(name)), 1e-6, (kind, width, x, stroke, pos, name))
                    self.assertLess(volume(lever-g('зона_хода_STL')), 1e-6)
                    self.assertAlmostEqual(slider.min_gap(lever, 1), .2*(1-abs(pos)), delta=1e-4)
            g = lambda n: self.obj(kind, n)
            for dz in np.linspace(-10, 0, 11):
                fork = g('вилка').translate([-1.3, 0, float(dz)])
                for name in ('крышка_клевера', 'корпус_клевера', 'макет_отсека'):
                    self.assertLess(overlap(fork, g(name)), 1e-6, (kind, dz, name))
            self.assertGreater(overlap(g('ползунок').translate([-1.3, 0, -1.5]), g('крышка_клевера')), .01)

    def test_11_sampled_spring_placement(self):
        for kind in ('side', 'center'):
            body = self.obj(kind, 'корпус_клевера')
            for d, shift in (('верх', (1.9, 0)), ('право', (0, -1.9)),
                             ('низ', (-1.9, 0)), ('лево', (0, 1.9))):
                spring, heart = self.obj(kind, 'пружина_'+d), self.obj(kind, 'лист_'+d)
                for dz in np.linspace(0, 5, 11):
                    self.assertLess(overlap(spring.translate([shift[0], shift[1], float(dz)]), body), 1e-6)
                for f in np.linspace(0, 1, 11):
                    self.assertLess(overlap(spring.translate([shift[0]*f, shift[1]*f, 0]), body), 1e-6)
                self.assertGreater(overlap(spring.translate([shift[0]*.5, shift[1]*.5, 0]), heart),
                                   .001, (kind, d))

    def test_12_all_print_layouts_are_on_bed_separate_and_connected(self):
        total = 0
        for kind, scene, _, names, _ in exp.LAYOUTS:
            solids = self.scenes[scene].visible_solids()
            self.assertEqual(len(solids), len(names), scene.name)
            total += len(solids)
            for obj in solids:
                m = obj.manifold
                self.assertEqual(m.status(), mf.Error.NoError, (scene.name, obj.name))
                self.assertEqual(len(m.decompose()), 1, (scene.name, obj.name))
                self.assertGreater(m.volume(), 0)
                self.assertAlmostEqual(bounds(m)[0, 2], 0, delta=1e-5, msg=(scene.name, obj.name))
            for a, b in combinations(solids, 2):
                self.assertLess(overlap(a.manifold, b.manifold), 1e-6, (scene.name, a.name, b.name))
            if kind != 'common':
                # Every coupon embeds the identical untransformed body; a
                # layout-coordinate edit must never silently alter its cuts.
                embedded = self.scenes[scene].scene.objects['корпус_клевера'].manifold
                self.assertLess(difference(embedded, self.obj(kind, 'корпус_клевера')), 1e-6, scene.name)
            if scene.stem.endswith('_print_plate'):
                body = self.scenes[scene].scene.objects['на_столе_корпус'].manifold
                self.assertLess(difference(body, self.obj(kind, 'корпус_клевера').translate([27, 30, 7.8])),
                                1e-6, scene.name)
        self.assertEqual(total, 60)

    def test_13_exported_3mf_match_scenes_and_contain_no_gcode(self):
        ns = '{'+CORE+'}'
        for _, scene, path, names, title in exp.LAYOUTS:
            data = path.read_bytes()
            self.assertTrue(exp.same_3mf(data, exp.make_3mf(self.scenes[scene].visible_solids(),
                                                            names, title, exp.DESCRIPTION)), path.name)
            with zipfile.ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                self.assertFalse(any(n.lower().endswith(('.gcode', '.gco')) for n in archive.namelist()))
                model = ET.fromstring(archive.read('3D/3dmodel.model'))
            self.assertEqual(model.get('unit'), 'millimeter')
            meshes = {o.get('name') for o in model.find(ns+'resources').findall(ns+'object')
                      if o.find(ns+'mesh') is not None}
            self.assertEqual(meshes, set(names.values()))
            self.assertEqual(len(model.find(ns+'build')), len(names))

    @unittest.skipIf(lib3mf is None, 'install lib3mf for independent 3MF readback')
    def test_14_independent_lib3mf_readback(self):
        total = 0
        for _, _, path, names, _ in exp.LAYOUTS:
            model = lib3mf.get_wrapper().CreateModel(); reader = model.QueryReader('3mf')
            reader.ReadFromFile(str(path)); self.assertEqual(reader.GetWarningCount(), 0, path.name)
            meshes = model.GetMeshObjects(); count = 0
            while meshes.MoveNext():
                mesh = meshes.GetCurrentMeshObject()
                self.assertTrue(mesh.IsManifoldAndOriented(), (path.name, mesh.GetName())); count += 1
            self.assertEqual(count, len(names), path.name); total += count
        self.assertEqual(total, 60)

    @unittest.skipIf(cgal is None, 'install libigl for independent self-intersection checks')
    def test_15_no_detected_mesh_self_intersections_or_degenerate_faces(self):
        ns = '{'+CORE+'}'; total = 0
        for _, _, path, _, _ in exp.LAYOUTS:
            with zipfile.ZipFile(path) as archive:
                model = ET.fromstring(archive.read('3D/3dmodel.model'))
            for obj in model.find(ns+'resources').findall(ns+'object'):
                mesh = obj.find(ns+'mesh')
                if mesh is None:
                    continue
                v = np.asarray([[float(a.attrib[d]) for d in ('x', 'y', 'z')]
                                for a in mesh.find(ns+'vertices')], dtype=np.float64)
                f = np.asarray([[int(a.attrib[d]) for d in ('v1', 'v2', 'v3')]
                                for a in mesh.find(ns+'triangles')], dtype=np.int64)
                areas = np.linalg.norm(np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]]), axis=1)
                self.assertFalse(np.any(areas < 1e-12), (path.name, obj.get('name')))
                _, _, pairs, _, _ = cgal.remesh_self_intersections(v, f, detect_only=True, first_only=False)
                self.assertEqual(len(pairs), 0, (path.name, obj.get('name'))); total += 1
        self.assertEqual(total, 60)

    def test_16_virtual_slices_bound_to_current_parts_and_warnings(self):
        report = json.loads((ROOT/'docs'/'clover_v15_dual_diagnostics.json').read_text(encoding='utf-8'))
        sha = lambda data: hashlib.sha256(data).hexdigest()
        self.assertEqual(report['source_v14_sha256'], maker.SOURCE_SHA256)
        self.assertEqual(report['reference_stl_sha256'], sha(maker.REFERENCE.read_bytes()))
        for kind, path in maker.ASSEMBLIES.items():
            self.assertEqual(report['assembly_sha256'][kind], sha(path.read_bytes()))
        for _, _, path, _, _ in exp.LAYOUTS:
            self.assertEqual(report['plates_sha256'][path.name], sha(path.read_bytes()))
        self.assertEqual(set(report['probes']), set(diagnostics.PROBES))
        for label, (scene, name) in diagnostics.PROBES.items():
            item = report['probes'][label]
            source = export_stl([self.scenes[scene].scene.objects[name]])
            self.assertEqual(item['oriented_facet_sha256'], oriented_facet_sha256(source), label)
            self.assertEqual(item['process_exit_code'], 0, label)
            self.assertEqual(item['status'], 'completed_without_reported_warning', label)
            self.assertEqual(item['warnings'], [], label)
        for kind in ('side', 'center'):
            regions = {r['name']: r for r in report['probes'][kind+'_print_plate']['regions']}
            self.assertGreater(sum(regions['heart_cavity']['support_segments_by_layer'].values()), 0)
            self.assertGreater(sum(regions['battery_roof_center']['support_segments_by_layer'].values()), 0)

    def test_17_cad_review_images_exist(self):
        from PIL import Image
        for kind in ('SIDE', 'CENTER'):
            path = maker.EXAMPLES/f'clover_V15_{kind}_visual_review.png'
            with Image.open(path) as image:
                self.assertEqual(image.size, (1570, 1670))
                image.verify()

    def test_18_bundle_matches_workspace(self):
        import package_clover_led_v15_dual as package
        data = package.ARCHIVE.read_bytes(); expected = package.content()
        package.verify(data, expected)
        self.assertEqual(data, package.package(expected))


if __name__ == '__main__':
    unittest.main()
