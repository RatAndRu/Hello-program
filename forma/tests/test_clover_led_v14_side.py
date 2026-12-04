"""Digital regressions for the separate unprinted V14 side-LED prototype.

Geometric booleans and generic slices do not prove actual clearances, latch
flex/strength, support removal, circuit design or electrical safety.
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
sys.path[:0] = [str(ROOT), str(ROOT/'tools')]
from forma.run import build
from forma.geometry import export_stl
from export_clover_led_threaded_prototype import CORE
from collect_clover_led_v9_cleaned_diagnostics import oriented_facet_sha256
import make_clover_led_v13_edge as v13
import make_clover_led_v14_side as maker
import export_clover_led_v14_side as exp


def built(path, **overrides):
    result=build(path.read_text(encoding='utf-8'),base_dir=path.parent,
                 overrides=overrides,analyze_model=False)
    if not result.ok: raise AssertionError(result.error)
    return result

def overlap(a,b): return abs((a ^ b).volume())
def difference(a,b): return abs((a-b).volume()) + abs((b-a).volume())
def bounds(a): return np.asarray(a.bounding_box()).reshape(2,3)
def extents(a): return np.diff(bounds(a),axis=0)[0]


class SideV14Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assembly=built(maker.ASSEMBLY)
        cls.previous=built(v13.ASSEMBLY)
        cls.scenes={scene:built(scene) for scene,*_ in exp.LAYOUTS}

    def obj(self,name): return self.assembly.scene.objects[name].manifold

    def test_01_sources_are_pinned_previous_untouched_and_no_external_clip(self):
        sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(sha(maker.SOURCE),maker.SOURCE_SHA256)
        self.assertEqual(sha(maker.ELECTRONICS),maker.ELECTRONICS_SHA256)
        self.assertEqual(maker.REFERENCE.read_bytes(),maker.ELECTRONICS.read_bytes())
        self.assertEqual(len(maker.outputs()),7)
        for path,text in maker.outputs().items(): self.assertEqual(path.read_text(encoding='utf-8'),text,path.name)
        script=maker.ASSEMBLY.read_text(encoding='utf-8')
        self.assertNotIn('зажим_LED',script)
        self.assertIn('import file=clover_v14_reference_electronics.stl',script)
        self.assertIn('hide макет_провод_черный',script)
        self.assertIn('hide макет_провод_красный',script)
        self.assertIn('ЗОНА ХОДА',script)
        for path,*_ in exp.LAYOUTS:
            self.assertNotIn('import file=',path.read_text(encoding='utf-8'),path.name)
        visible={x.name for x in self.assembly.visible_solids()}
        self.assertEqual(len(visible),17)
        self.assertFalse(any('провод' in n or 'зажим' in n for n in visible))

    def test_02_reference_location_for_cli_and_local_gui(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);cli=root/'scenes';gui=root/'gui_data';cli.mkdir();(gui/'imports').mkdir(parents=True)
            for dest in (cli,gui/'imports'):
                shutil.copyfile(maker.REFERENCE,dest/maker.REFERENCE.name)
            script=maker.ASSEMBLY.read_text(encoding='utf-8')
            a=build(script,base_dir=cli,analyze_model=False);b=build(script,base_dir=gui,analyze_model=False)
            self.assertTrue(a.ok,a.error);self.assertTrue(b.ok,b.error)
            for name in ('макет_отсека','макет_LED','макет_резистора'):
                self.assertLess(difference(a.scene.objects[name].manifold,b.scene.objects[name].manifold),1e-6)

    def test_03_dimensions_and_straight_slider_preserved(self):
        body=self.obj('корпус_клевера')
        np.testing.assert_allclose(extents(body),[44.775,50.3875,13.6],atol=.002)
        # The former protruding V13 clamp is gone; the lug is still at -Y.
        self.assertEqual(len(body.decompose()),1)
        for name in ('макет_отсека','ползунок','вилка_связь','ручка_очищ'):
            self.assertLess(difference(self.obj(name),self.previous.scene.objects[name].manifold),1e-6,name)
        # V13's arbitrary wire-path nicks were intentionally filled in the lid.
        lid=self.obj('крышка_клевера');old_lid=self.previous.scene.objects['крышка_клевера'].manifold
        self.assertGreater((lid-old_lid).volume(),.3)
        self.assertLess(abs((old_lid-lid).volume()),1e-6)
        self.assertLess(difference(lid,self.obj('крышка_пластина')),1e-6)
        self.assertAlmostEqual(np.mean(bounds(self.obj('вилка_шея'))[:,0]),2.0,delta=1e-6)
        bridge=self.obj('вилка_связь')
        self.assertAlmostEqual(bridge.volume(),np.prod(extents(bridge)),delta=1e-6)
        lug=self.obj('ушко_сырец')
        self.assertAlmostEqual(np.mean(bounds(lug)[:,2]),-1.0,delta=1e-6)
        self.assertLess(bounds(lug)[1,1],-17.9)
        self.assertGreater(bounds(self.obj('LED_крепление'))[0,1],18)
        bore=mf.Manifold.cylinder(3.4,2.15,2.15,128).translate([0,-23.5,-2.7])
        self.assertLess(overlap(bore,body),1e-6)
        removed=lug^self.obj('ромб_ушка')
        self.assertAlmostEqual(extents(removed)[2],.4,delta=1e-5)
        mechanical=[o.manifold for o in self.assembly.visible_solids() if not o.name.startswith('макет_')]
        total=max(bounds(o)[1,2] for o in mechanical)-min(bounds(o)[0,2] for o in mechanical)
        self.assertAlmostEqual(total,16.5,delta=.002)
        # The inward click foot is narrower to provide space to the new roof.
        old=self.previous.scene.objects['сердце_мест'].manifold.translate([0,0,2.6])
        new=self.obj('сердце_мест')
        self.assertGreater((old-new).volume(),.5)
        self.assertLess((new-old).volume(),1e-5)

    def test_04_entire_bay_roof_is_a_flat_closed_surface(self):
        body,roof=self.obj('корпус_клевера'),self.obj('потолок_сплошной')
        footprint=mf.CrossSection.batch_boolean([self.obj('D_вырез').project(),
                                                  self.obj('рычаг_камера').project()],mf.OpType.Add)
        self.assertAlmostEqual(bounds(roof)[0,2],.25,delta=1e-6)
        self.assertAlmostEqual(bounds(roof)[1,2],1.05,delta=1e-6)
        self.assertAlmostEqual(roof.volume(),footprint.area()*.8,delta=1e-4)
        self.assertLess((footprint-roof.project()).area(),1e-6)
        self.assertLess(abs((roof-body).volume()),1e-6)
        self.assertLess(overlap(self.obj('D_вырез'),body),1e-6)
        self.assertLess(overlap(self.obj('рычаг_камера'),body),1e-6)
        # No inaccessible sealed void after replacing the old lightening cut.
        self.assertEqual(len(body.decompose()),1)
        self.assertLess(overlap(body,self.obj('макет_отсека')),1e-6)
        self.assertLess(overlap(body,self.obj('макет_условного_рычага')),1e-6)

    def test_05_horizontal_LED_latches_and_axial_stops(self):
        body,led,claws=(self.obj(n) for n in ('корпус_клевера','макет_LED','LED_защёлки'))
        expected=self.obj('LED_STL').translate([0,-16.109,0]).rotate([-90,0,0]).translate([0,20.8,-3.8])
        self.assertLess(difference(led,expected),1e-6)
        self.assertAlmostEqual(bounds(led)[1,1],29.3,delta=.001)
        self.assertGreater(bounds(led)[1,1]-bounds(body)[1,1],6.8)
        self.assertLess(overlap(led,body),1e-6)
        self.assertGreater(led.min_gap(body,1),.04)
        self.assertLess(abs((claws-body).volume()),1e-6)
        gross=self.obj('заготовка_корпуса')+self.obj('LED_буртик')
        self.assertLess(abs((claws-gross).volume()),1e-6) # latch geometry is internal
        gauge=self.scenes[maker.LED].scene.objects['калибр_LED'].manifold.rotate([-90,0,0]).translate([0,19.8,-3.8])
        for item in (led,gauge):
            self.assertLess(overlap(item,body),1e-6)
            self.assertGreater(overlap(item.translate([0,-.2,0]),claws),.01)
            self.assertGreater(overlap(item.translate([0,.2,0]),body-claws),.01)
        # Sampled rigid path with BOTH claws removed and the other components
        # absent: it is NOT a simulation of the required elastic snap.
        fixed=body-claws
        # Enter the empty bay from the lid side, then slide lens-first outward.
        for dz in np.linspace(-10,0,21):
            self.assertLess(overlap(led.translate([0,-14,float(dz)]),fixed),1e-6,dz)
        for dy in np.linspace(-14,0,29):
            self.assertLess(overlap(led.translate([0,float(dy),0]),fixed),1e-6,dy)
        self.assertGreater(overlap(led.translate([0,-.5,0]),claws),.05)

    def test_06_resistor_is_adjacent_and_no_arbitrary_wires_visible(self):
        led,res=self.obj('макет_LED'),self.obj('макет_резистора')
        self.assertAlmostEqual(np.mean(bounds(res)[:,1]),16.6,delta=.001)
        self.assertGreater(bounds(res)[1,0],9)
        self.assertLess(overlap(res,self.obj('корпус_клевера')),1e-6)
        self.assertLess(overlap(res,self.obj('крышка_клевера')),1e-6)
        self.assertGreater(res.min_gap(self.obj('ползунок'),1),.29)
        # A tiny modeled wire/wire overlap is a drawing only, not soldering,
        # conductivity, isolation or a known circuit.
        self.assertGreater(overlap(res,led),.002)
        self.assertLess(overlap(res,led),.003)
        visible={o.name for o in self.assembly.visible_solids()}
        self.assertFalse(any('провод' in n for n in visible))

    def test_07_default_assembly_no_unexpected_intersections(self):
        intentional={frozenset(('макет_LED','макет_резистора'))}
        seen=set()
        for a,b in combinations(self.assembly.visible_solids(),2):
            pair=frozenset((a.name,b.name));hit=overlap(a.manifold,b.manifold)
            if pair in intentional:
                self.assertGreater(hit,.002);seen.add(pair)
            else:self.assertLess(hit,1e-6,pair)
        self.assertEqual(seen,intentional)

    def test_08_sampled_heart_motion_and_roof_clearance(self):
        for press in (0,.2,.4,.6,.8,1):
            r=built(maker.ASSEMBLY,**{f'press_{d}':press for d in ('top','right','bottom','left')})
            obj=lambda n:r.scene.objects[n].manifold
            for d in ('верх','право','низ','лево'):
                heart,spring,body=(obj(n) for n in ('лист_'+d,'пружина_'+d,'корпус_клевера'))
                self.assertLess(overlap(spring,body),1e-6,(press,d))
                self.assertLess(overlap(spring,heart),1e-6,(press,d))
                self.assertGreater(heart.min_gap(obj('потолок_сплошной'),1),.29,(press,d))
                self.assertGreater(spring.min_gap(obj('потолок_сплошной'),1),.29,(press,d))
                hit=heart^body
                if press==.4:
                    self.assertGreater(hit.volume(),.006,(press,d))
                    self.assertLess(abs((hit-obj('гребень_'+d)).volume()),1e-6)
                else:self.assertLess(abs(hit.volume()),1e-6,(press,d))
            self.assertGreater(obj('лист_верх').min_gap(obj('макет_LED'),1),.4)

    def test_09_spring_placement_and_unverified_heart_snap(self):
        body=self.obj('корпус_клевера')
        for d,shift in (('верх',(1.9,0)),('право',(0,-1.9)),('низ',(-1.9,0)),('лево',(0,1.9))):
            spring,heart=self.obj('пружина_'+d),self.obj('лист_'+d)
            for dz in np.linspace(0,5,11):
                self.assertLess(overlap(spring.translate([shift[0],shift[1],float(dz)]),body),1e-6,(d,dz))
            for f in np.linspace(0,1,11):
                self.assertLess(overlap(spring.translate([shift[0]*f,shift[1]*f,0]),body),1e-6,(d,f))
            self.assertGreater(overlap(spring.translate([0,0,.15]),body),.01)
            self.assertGreater(overlap(spring.translate([shift[0]*.5,shift[1]*.5,0]),heart),.01)
        # Positive intersection on rigid insertion is evidence flex is needed,
        # not evidence that it will safely flex or click.
        self.assertGreater(overlap(self.obj('сердце_мест').translate([0,0,1]),body),.01)

    def test_10_slider_fork_and_sampled_assumed_switch(self):
        fork,slider=self.obj('вилка'),self.obj('ползунок')
        lid,body,battery=(self.obj(n) for n in ('крышка_клевера','корпус_клевера','макет_отсека'))
        for dz in np.linspace(-10,0,21):
            for obstacle in (lid,body,battery):
                self.assertLess(overlap(fork.translate([-1.3,0,float(dz)]),obstacle),1e-6,dz)
        self.assertGreater(overlap(slider.translate([-1.3,0,-1.5]),lid),.01) # needs flex
        for width,x,stroke in ((1,3.5,2),(.6,3.3,2),(1.8,3.7,.8)):
            for pos in (-1,0,1):
                r=built(maker.ASSEMBLY,switch_width=width,switch_x=x,switch_stroke=stroke,slider_pos=pos)
                obj=lambda n:r.scene.objects[n].manifold
                sl,lever=obj('ползунок'),obj('макет_условного_рычага')
                for n in ('корпус_клевера','крышка_клевера','макет_отсека','макет_LED','макет_резистора','макет_условного_рычага'):
                    self.assertLess(overlap(sl,obj(n)),1e-6,(width,x,pos,n))
                self.assertLess(abs((lever-obj('зона_хода_STL')).volume()),1e-6)
                self.assertAlmostEqual(sl.min_gap(lever,1),.2*(1-abs(pos)),delta=1e-4)

    def test_11_print_scenes_are_separate_connected_and_on_bed(self):
        expected={maker.PLATE:13,maker.BUTTON:3,maker.SLIDER:3,maker.LED:2,maker.HOLDER:3,maker.THREAD:6}
        for path,count in expected.items():
            solids=self.scenes[path].visible_solids();self.assertEqual(len(solids),count,path.name)
            for o in solids:
                m=o.manifold;self.assertEqual(m.status(),mf.Error.NoError,o.name)
                self.assertEqual(len(m.decompose()),1,(path.name,o.name))
                self.assertGreater(m.volume(),0)
                self.assertAlmostEqual(bounds(m)[0,2],0,delta=1e-5,msg=o.name)
            for a,b in combinations(solids,2): self.assertLess(overlap(a.manifold,b.manifold),1e-6,(path.name,a.name,b.name))
        printed=self.scenes[maker.PLATE].scene.objects['на_столе_корпус'].manifold
        self.assertLess(difference(printed,self.obj('корпус_клевера').translate([27,30,7.8])),1e-6)

    def test_12_exported_3mf_match_scenes_and_have_no_gcode(self):
        ns='{'+CORE+'}'
        for scene,path,names,title in exp.LAYOUTS:
            data=path.read_bytes();objects=self.scenes[scene].visible_solids()
            self.assertTrue(exp.same_3mf(data,exp.make_3mf(objects,names,title,exp.DESCRIPTION)),path.name)
            with zipfile.ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                self.assertFalse(any(n.lower().endswith(('.gcode','.gco')) for n in archive.namelist()))
                model=ET.fromstring(archive.read('3D/3dmodel.model'))
            self.assertEqual(model.get('unit'),'millimeter')
            meshes={n.get('name') for n in model.find(ns+'resources').findall(ns+'object') if n.find(ns+'mesh') is not None}
            self.assertEqual(meshes,set(names.values()))
            self.assertEqual(len(model.find(ns+'build')),len(names))

    @unittest.skipIf(lib3mf is None,'install lib3mf for independent 3MF readback')
    def test_13_independent_lib3mf_readback(self):
        total=0
        for _scene,path,names,_title in exp.LAYOUTS:
            model=lib3mf.get_wrapper().CreateModel();reader=model.QueryReader('3mf');reader.ReadFromFile(str(path))
            self.assertEqual(reader.GetWarningCount(),0,path.name)
            meshes=model.GetMeshObjects();count=0
            while meshes.MoveNext():
                mesh=meshes.GetCurrentMeshObject();self.assertTrue(mesh.IsManifoldAndOriented(),mesh.GetName());count+=1
            self.assertEqual(count,len(names));total+=count
        self.assertEqual(total,30)

    @unittest.skipIf(cgal is None,'install libigl for self-intersection detection')
    def test_14_no_detected_mesh_self_intersections(self):
        ns='{'+CORE+'}';total=0
        for _scene,path,_names,_title in exp.LAYOUTS:
            with zipfile.ZipFile(path) as archive:model=ET.fromstring(archive.read('3D/3dmodel.model'))
            for obj in model.find(ns+'resources').findall(ns+'object'):
                mesh=obj.find(ns+'mesh')
                if mesh is None:continue
                v=np.asarray([[float(n.attrib[d]) for d in ('x','y','z')] for n in mesh.find(ns+'vertices')],dtype=np.float64)
                f=np.asarray([[int(n.attrib[d]) for d in ('v1','v2','v3')] for n in mesh.find(ns+'triangles')],dtype=np.int64)
                _,_,pairs,_,_=cgal.remesh_self_intersections(v,f,detect_only=True,first_only=False)
                self.assertEqual(len(pairs),0,(path.name,obj.get('name')));total+=1
        self.assertEqual(total,30)

    def test_15_diagnostics_match_parts_and_preserve_warnings(self):
        report=json.loads((ROOT/'docs'/'clover_v14_side_diagnostics.json').read_text(encoding='utf-8'))
        sha=lambda data:hashlib.sha256(data).hexdigest()
        self.assertEqual(report['v13_source_sha256'],maker.SOURCE_SHA256)
        self.assertEqual(report['provided_stl_sha256'],maker.ELECTRONICS_SHA256)
        self.assertEqual(report['assembly_sha256'],sha(maker.ASSEMBLY.read_bytes()))
        for _scene,path,_names,_title in exp.LAYOUTS:self.assertEqual(report['plates_sha256'][path.name],sha(path.read_bytes()))
        self.assertEqual(set(report['buildplate_probes']),set(exp.PROBE_OBJECTS))
        for label,(scene,name) in exp.PROBE_OBJECTS.items():
            item=report['buildplate_probes'][label]
            mesh=export_stl([self.scenes[scene].scene.objects[name]])
            self.assertEqual(item['oriented_facet_sha256'],oriented_facet_sha256(mesh),label)
            self.assertEqual(item['process_exit_code'],0,label)
            if item['warnings']:self.assertNotEqual(item['status'],'completed_without_reported_warning',label)
        for item in report['comparison_probes'].values():
            if any('[error]' in w for w in item['warnings']):
                self.assertEqual(item['status'],'engine_reported_error_not_a_clean_slice')
        # A region segment count proves neither removability nor connectivity.
        roof={r['name']:r for r in report['buildplate_probes']['body']['regions']}['battery_roof_center']
        self.assertGreater(sum(roof['support_segments_by_layer'].values()),0)

    def test_16_parameterized_export_rejects_incompatible_switch(self):
        script=ROOT/'tools'/'export_clover_led_v14_side.py'
        env=dict(os.environ,PYTHONPATH=f'{ROOT}:{ROOT/"tools"}',OMP_NUM_THREADS='1')
        with tempfile.TemporaryDirectory() as folder:
            common=[sys.executable,str(script),'--variant-dir',folder]
            good=subprocess.run(common+['--switch-width','1.2','--switch-x','3.5','--switch-stroke','1.6','--thread-gap','0.25'],env=env,capture_output=True,text=True,timeout=120)
            self.assertEqual(good.returncode,0,good.stderr)
            for suffix in ('PARTS','SLIDER_TEST'):
                path=Path(folder)/f'clover_V14_SIDE_VARIANT_{suffix}.3mf';self.assertTrue(path.is_file(),path)
                with zipfile.ZipFile(path) as archive:self.assertIsNone(archive.testzip())
            bad=subprocess.run(common+['--switch-width','1.8','--switch-x','3.7','--switch-stroke','2.4'],env=env,capture_output=True,text=True,timeout=30)
            self.assertNotEqual(bad.returncode,0);self.assertIn('do not fit',bad.stderr)

    def test_17_complete_archive_matches_workspace(self):
        import package_clover_led_v14_side as package
        data=package.ARCHIVE.read_bytes()
        package.verify(data,package.content())
        self.assertEqual(data,package.package(package.content()))

if __name__=='__main__':unittest.main()
