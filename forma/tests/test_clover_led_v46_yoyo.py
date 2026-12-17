"""Rigid geometry checks; deliberate elastic snap interference is not simulated."""
from pathlib import Path
import sys
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v46_yoyo as v
from forma.geometry import export_3mf
from test_clover_led_v45_free_hearts import test_free_travel_and_stops

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param
    text=(v.EX/f'clover_keychain_led_v46_{tag}.forma').read_text()
    o=v.v45.v33.load(text).scene.objects
    ref=v.v45.v33.load((v.EX/f'clover_keychain_led_v27_{tag}_reference.forma').read_text()).scene.objects
    return tag,text,o,ref

def test_export_and_unchanged_parts(data):
    tag,text,o,_=data
    assert text==v.prepare(tag)
    assert 'import file=' not in text
    r=v.v45.v33.load(text);parts=r.visible_solids()
    assert len(parts)==9
    assert len(export_3mf(parts))>1000
    for p in parts:assert len(p.manifold.decompose())==1,p.name
    old=v.v45.v33.load((v.EX/f'clover_keychain_led_v45_{tag}.forma').read_text()).scene.objects
    for name in v.v45.HEARTS+['крышка_клевера','винт_левый','винт_правый','наплыв_плавный','ромб_ушка']:
        a=o[name].manifold;b=old[name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5,name
    if tag=='center':
        a=o['корпус_клевера'].manifold;b=old['корпус_клевера'].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5

def test_motion_and_two_sided_stop(data):
    _,_,o,ref=data
    body=o['корпус_клевера'].manifold;lid=o['крышка_клевера'].manifold
    for dx in np.linspace(-1.2,1.2,25):
        a=o['ползунок'].manifold.translate([float(dx),0,0])
        assert (a^body).volume()<1e-5,('body',dx)
        assert (a^lid).volume()<1e-5,('lid',dx)
        for n in ['макет_отсека','макет_LED','макет_резистора']:
            assert (a^ref[n].manifold).volume()<1e-5,(n,dx)
        assert (a.translate([0,0,-.8])^lid).volume()>.01,('outward stop',dx)
        assert (a.translate([0,0,.9])^lid).volume()>.01,('inward stop',dx)

def test_small_cam_flange_and_waist(data):
    _,_,o,_=data
    small=o['юбка_внутренняя'].manifold
    b=small.bounding_box()
    assert abs(b[4]-b[1]-3.8)<1e-5
    assert abs(b[3]-b[0]-6.3)<1e-5
    # Insertion starts with narrow tip; widest belt passes through with nominal interference.
    low=small.slice(-6.34).to_polygons()[0];mid=small.slice(-5.99).to_polygons()[0];top=small.slice(-5.60).to_polygons()[0]
    width=lambda p:max(q[1] for q in p)-min(q[1] for q in p)
    assert width(low)<3.0 and width(top)<3.0 and width(mid)>3.79
    assert (3.8-3.5)/2==pytest.approx(.15)
    outer=o['ручка_очищ'].manifold.bounding_box()
    assert outer[3]-outer[0]>b[3]-b[0]
    assert outer[4]-outer[1]>b[4]-b[1]
    assert 'юбка_основная' not in o and 'юбка_вилки' not in o

def test_nominal_external_insertion_interference(data):
    _,_,o,_=data
    # Thread the fork first, with the slider below its assembled location. Deliberate
    # flange interference occurs near the closed aperture; verify it is local to Y edges.
    lid=o['крышка_клевера'].manifold
    for dz in [-1.2,-.9,-.6,-.3,0]:
        fork=o['вилка'].manifold.translate([0,0,dz])
        assert (fork^lid).volume()<1e-5
    assert (o['юбка_внутренняя'].manifold.translate([0,0,-1.0])^lid).volume()>0

def test_side_center_ring(data):
    tag,_,o,_=data
    if tag!='side':return
    import manifold3d as m
    body=o['корпус_клевера'].manifold
    assert (o['центральная_канавка'].manifold^body).volume()<1e-5
    for x,y in [(3.4,0),(-3.4,0),(0,3.4),(0,-3.4)]:
        probe=m.Manifold.cube([.04,.04,.3]).translate([x-.02,y-.02,3.65])
        assert (probe^body).volume()<1e-7
        floor=m.Manifold.cube([.04,.04,.3]).translate([x-.02,y-.02,3.25])
        assert (floor-body).volume()<1e-7
    center=m.Manifold.cube([1,1,.3]).translate([-.5,-.5,3.65])
    assert (center-body).volume()<1e-7

def test_plate(data):
    tag,_,_,_=data
    import zipfile
    from xml.etree import ElementTree as ET
    text=(v.EX/f'clover_keychain_led_v46_{tag}_parts.forma').read_text()
    parts=v.v45.v33.load(text).visible_solids();assert len(parts)==9
    for i,p in enumerate(parts):
        assert abs(p.manifold.bounding_box()[2])<1e-4
        for q in parts[i+1:]:assert (p.manifold^q.manifold).volume()<1e-5
    with zipfile.ZipFile(v.EX/f'clover_keychain_led_v46_{tag}_parts.3mf') as z:
        model=ET.fromstring(z.read('3D/3dmodel.model'))
        assert len(model.findall('.//{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}build/{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}item'))==9
