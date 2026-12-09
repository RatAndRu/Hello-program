"""V33 print orientation regressions; no physical print guarantees."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from forma.run import build
EX=ROOT/'examples'


def load(text,base):
    r=build(text,base_dir=str(base),analyze_model=False)
    assert r.ok,r.error
    return r


@pytest.fixture(scope='module',params=['center','side'])
def data(request,tmp_path_factory):
    tag=request.param;base=tmp_path_factory.mktemp(tag)
    r=load((EX/f'clover_keychain_led_v33_{tag}_parts.forma').read_text(),base)
    old=load((EX/f'clover_keychain_led_v30_{tag}_parts.forma').read_text(),base)
    return tag,base,r,old


def test_no_support_and_other_parts_unchanged(data):
    _,_,r,old=data
    assert len(r.visible_solids())==9
    assert {o.name for o in r.visible_solids()}=={o.name for o in old.visible_solids()}
    assert not any(n.startswith(('опора_','жертвенная_','столб_','шейка_0','корпус_с_отрывной')) for n in r.scene.objects)
    for obj in old.visible_solids():
        if obj.name=='на_столе_lid':continue
        a,b=obj.manifold,r.scene.objects[obj.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-6
    assert len(r.glb())>1000


def test_lid_stamp_exterior_is_bottom_and_pocket_side_is_top(data):
    _,_,r,_=data;o=r.scene.objects
    lid=o['на_столе_lid'].manifold
    exact=o['крышка_клевера'].manifold.translate([73.67,24.89,7.7])
    assert (lid-exact).volume()+(exact-lid).volume()<1e-6
    stamp=o['клеймо'].manifold.slice(-7.5)
    assert stamp.area()>10
    placed=stamp.translate([73.67,24.89])
    assert (placed^lid.slice(.05)).area()<1e-6 # engraving opens against bed
    floor=placed.extrude(.1).translate([0,0,.5])
    assert (floor-lid).volume()<1e-6
    bb=np.asarray(lid.bounding_box()).reshape(2,3)
    assert bb[0,2]==pytest.approx(0)
    assert bb[1,2]==pytest.approx(1.2)


def test_plate_connected_on_bed_and_disjoint(data):
    _,_,r,_=data
    parts=r.visible_solids()
    for i,obj in enumerate(parts):
        s=obj.manifold
        assert len(s.decompose())==1,obj.name
        bb=np.asarray(s.bounding_box()).reshape(2,3)
        assert bb[0,2]==pytest.approx(0,abs=1e-6)
        assert np.all(bb[0,:2]>=0)
        assert bb[1,0]<=170 and bb[1,1]<=120
        for other in parts[i+1:]:assert (s^other.manifold).volume()<1e-6


def test_assembly_autonomous_and_3mf_no_support_meshes(data):
    tag,base,r,_=data
    assembly=load((EX/f'clover_keychain_led_v33_{tag}.forma').read_text(),base)
    assert len(assembly.visible_solids())==9
    for obj in assembly.visible_solids():
        a,b=obj.manifold,r.scene.objects[obj.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-6
    with zipfile.ZipFile(EX/f'clover_keychain_led_v33_{tag}_parts.3mf') as z:
        model=ET.fromstring(z.read('3D/3dmodel.model'))
    ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
    assert model.get('unit')=='millimeter'
    assert len(model.findall('m:build/m:item',ns))==9
    assert len(model.findall('m:resources/m:object',ns))==9
