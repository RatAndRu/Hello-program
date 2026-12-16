"""Permanent hollow root geometry; physical print and strength are not certified."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import manifold3d as m
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from forma.run import build
EX=ROOT/'examples'
HEARTS=['лист_'+n for n in ['верх','право','низ','лево']]


def load(text,base):
    r=build(text,base_dir=str(base),analyze_model=False)
    assert r.ok,r.error
    return r


@pytest.fixture(scope='module',params=['center','side'])
def data(request,tmp_path_factory):
    tag=request.param;base=tmp_path_factory.mktemp(tag)
    text=(EX/f'clover_keychain_led_v34_{tag}_parts.forma').read_text()
    r=load(text,base)
    old=load((EX/f'clover_keychain_led_v33_{tag}_parts.forma').read_text(),base)
    return tag,base,text,r,old


def test_one_permanent_body_no_disposable_geometry_and_other_parts_unchanged(data):
    tag,_,_,r,old=data;o=r.scene.objects
    assert len(r.visible_solids())==9
    assert len(o['корпус_клевера'].manifold.decompose())==1
    for obj in old.visible_solids():
        a,b=obj.manifold,o[obj.name].manifold
        if obj.name=='на_столе_body_face_on_bed':
            assert (a-b).volume()<1e-6 # original material not removed
            assert (b-a).volume()>100
        else:assert (a-b).volume()+(b-a).volume()<1e-6
    assert not any(n.startswith(('опора_подошва','столб_','шейка_0','жертвенная_')) for n in o)
    assert len(r.glb())>1000


def test_open_bore_and_bed_root(data):
    tag,_,_,r,_=data;o=r.scene.objects
    side=tag=='side';cy=-23.5 if side else 25;front=4 if side else 4.2
    body=o['корпус_клевера'].manifold;gusset=o['наплыв_ушка'].manifold
    gauge=m.Manifold.cylinder(15,2.25 if side else 2.5,2.25 if side else 2.5,96).translate([0,cy,-8])
    assert (gauge^body).volume()<1e-6 # unobstructed through-hole, no sacrificial plug
    g=gusset.rotate([180,0,0]).translate([0,0,front])
    assert np.asarray(g.bounding_box())[2]==pytest.approx(0)
    assert g.slice(.1).area()>25
    assert np.asarray(o['на_столе_body_face_on_bed'].manifold.bounding_box())[2]==pytest.approx(0,abs=1e-6)
    assert (gusset^o['ромб_ушка'].manifold).volume()<1e-6


def test_gusset_layer_growth_outside_diamond_root(data):
    tag,_,_,r,_=data;o=r.scene.objects
    front=4 if tag=='side' else 4.2
    transform=lambda s:s.rotate([180,0,0]).translate([0,0,front])
    body=transform(o['корпус_клевера'].manifold)
    target=transform(o['наплыв_ушка'].manifold+o['кольцо_ушка'].manifold)
    mask=transform(o['ромб_корня_наплыва'].manifold)
    # No new free-start layers in the lug/ramp: 0.2 horizontal expansion per 0.2 layer.
    # The existing diamond needs small local bridges and is explicitly excluded, not claimed support-free.
    for z in np.arange(.21,7.81,.2):
        unsupported=target.slice(float(z))-body.slice(float(z-.2)).offset(.2,quality=48)
        local=mask.slice(float(z-.2)).offset(.6,quality=48)+mask.slice(float(z)).offset(.6,quality=48)
        assert (unsupported-local).area()<1e-5,float(z)


def test_moving_hearts_and_lid_clearance(data):
    _,base,text,_,_=data
    for p in [0,.5,1]:
        t=text
        for d in ['top','right','bottom','left']:t=t.replace(f'param press_{d}=0 ',f'param press_{d}={p} ')
        o=load(t,base).scene.objects;g=o['наплыв_ушка'].manifold
        for n in HEARTS+['крышка_клевера','ползунок']:
            assert (g^o[n].manifold).volume()<1e-6,(p,n)


def test_plate_and_coupon_print_geometry(data):
    tag,base,_,r,_=data
    parts=r.visible_solids()
    for i,a in enumerate(parts):
        bb=np.asarray(a.manifold.bounding_box()).reshape(2,3)
        assert abs(bb[0,2])<1e-6
        assert np.all(bb[0,:2]>=0) and bb[1,0]<=170 and bb[1,1]<=120
        assert len(a.manifold.decompose())==1
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-6
    c=load((EX/f'clover_keychain_led_v34_{tag}_ear_test.forma').read_text(),base)
    assert len(c.visible_solids())==1
    assert len(c.visible_solids()[0].manifold.decompose())==1
    assert np.asarray(c.visible_solids()[0].manifold.bounding_box())[2]==pytest.approx(0,abs=1e-6)
    assert len(c.glb())>1000
    for suffix,count in [('parts',9),('ear_test',1)]:
        with zipfile.ZipFile(EX/f'clover_keychain_led_v34_{tag}_{suffix}.3mf') as z:
            model=ET.fromstring(z.read('3D/3dmodel.model'))
        ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
        assert model.get('unit')=='millimeter'
        assert len(model.findall('m:build/m:item',ns))==count
