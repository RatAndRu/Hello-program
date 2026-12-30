"""Compact perimeter; a full visible closed groove and real solid cavity web."""
from pathlib import Path
import sys,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v75_mini as v

@pytest.fixture(scope='module')
def data():
    text=(v.EX/'clover_keychain_v75_mini.forma').read_text()
    return text,v.load(text),v.load((v.EX/'clover_keychain_v74_mini.forma').read_text())

def difference(a,b):return (a-b).volume()+(b-a).volume()

def transform(a,anchor):
    return a.scale([v.HEART_XY,v.HEART_XY,1]).translate([0,(1-v.HEART_XY)*anchor,0])

def diamond_polygons(o):
    ps=o['ромб_маска'].manifold.rotate([90,0,0]).slice(-20).to_polygons()
    dims=sorted([(max(abs(float(x)) for x,z in p),max(abs(float(z)+2) for x,z in p)) for p in ps],reverse=True)
    return dims[0]+dims[1]

def test_foot_stop_protrusion_and_retention(data):
    _,r,_=data;o=r.scene.objects;body=o['корпус_мини'].manifold
    for label,angle in [('верх',0),('право',-90),('низ',180),('лево',90)]:
        h=o['сердце_'+label].manifold;foot=o['ножка_мини'].manifold.rotate([0,0,angle])
        assert h.bounding_box()[5]==pytest.approx(6)
        assert foot.bounding_box()[2]==pytest.approx(1.58)
        assert (h^body).volume()<1e-6
        assert (foot.translate([0,0,-.001])^body).volume()>1e-5
        assert (o['кайма_мини'].manifold.rotate([0,0,angle]).translate([0,0,-.001])^body).volume()<1e-6
        for dz in np.linspace(0,.6,13):assert (h.translate([0,0,float(dz)])^body).volume()<1e-6
        assert (h.translate([0,0,.8])^body).volume()>.01

def test_all_heart_poses_and_other_hearts_clear(data):
    text,r,_=data;o=r.scene.objects
    hs=[o['сердце_'+n].manifold for n in ['верх','право','низ','лево']]
    for i,h in enumerate(hs):
        for k in hs[i+1:]:
            for dz in [0,.6]:assert (h.translate([0,0,dz])^k).volume()<1e-6
    raised=v.load(text.replace('=1 min=0 max=1','=0 min=0 max=1')).scene.objects
    for label in ['верх','право','низ','лево']:
        h=raised['сердце_'+label].manifold
        assert h.bounding_box()[5]==pytest.approx(6.6)
        assert (h^raised['корпус_мини'].manifold).volume()<1e-6

def test_plate_connected_bed_level_nonoverlapping(data):
    _,r,_=data
    assert len(r.visible_solids())==5
    for obj in r.visible_solids():assert len(obj.manifold.decompose())==1
    path=v.EX/'clover_keychain_v75_mini_parts.forma'
    parts=v.load(path.read_text()).visible_solids()
    assert len(parts)==5
    for i,a in enumerate(parts):
        assert len(a.manifold.decompose())==1
        assert a.manifold.bounding_box()[2]==pytest.approx(0,abs=1e-5)
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-6
    with zipfile.ZipFile(path.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000


def test_wider_thicker_ear_and_no_diamond(data):
    _,r,old=data;o=r.scene.objects;p=old.scene.objects
    ear=o['ушко_симметричное'].manifold;before=p['ушко_симметричное'].manifold
    assert ear.bounding_box()[3]-ear.bounding_box()[0]>1.2*(before.bounding_box()[3]-before.bounding_box()[0])
    assert ear.bounding_box()[5]-ear.bounding_box()[2]>1.5*(before.bounding_box()[5]-before.bounding_box()[2])
    assert not any(n in o for n in ['ромб_маска','ромб_канавка','ромб_кожа'])
    hole=o['ушко_отверстие'].manifold
    assert difference(hole,p['ушко_отверстие'].manifold)<1e-6
    assert (hole^o['корпус_мини'].manifold).volume()<1e-6
    for label in ['верх','право','низ','лево']:
        assert (o['сердце_'+label].manifold^o['корпус_мини'].manifold).volume()<1e-6
    outside=ear-o['контур_мини'].manifold
    assert difference(outside,outside.mirror([0,0,1]).translate([0,0,4]))<1e-6
    assert difference(ear,ear.mirror([1,0,0]))<1e-6


def test_filled_logo_enlarged_deeper_and_separate_ring(data):
    _,r,old=data;o=r.scene.objects
    logo=o['логотип_вырез'].manifold
    assert len(logo.decompose())==2
    ps=logo.slice(.1).decompose()
    assert sorted(len(c.to_polygons()) for c in ps)==[1,2]
    source=v.load((v.EX/'clover_keychain_led_v63_side.forma').read_text()).scene.objects
    expected=source['клеймо'].manifold.project().scale([v.SCALE*v.LOGO_SCALE]*2).rotate(180).offset(v.LOGO_EXPAND,quality=128)
    actual=logo.slice(.1)
    assert (expected-actual).area()+(actual-expected).area()<5e-5
    assert actual.area()>old.scene.objects['логотип_вырез'].manifold.slice(.1).area()*1.5
    assert logo.bounding_box()[5]==pytest.approx(.36)
    assert (logo^o['корпус_мини'].manifold).volume()<1e-6
    assert (actual-o['контур_мини'].manifold.slice(.5)).area()<1e-6
    for p in ps:
        assert (p-o['корпус_мини'].manifold.slice(.37)).area()<1e-5
    assert v.STOP_FLOOR-v.LOGO_DEPTH==pytest.approx(1.22)


def test_unchanged_mechanism_and_exact_solid(data):
    _,r,old=data;o=r.scene.objects;p=old.scene.objects
    for name in ['сердце_мест','ножка_мини','кайма_мини','карман_верх','контур_мини','канавка_центр']:
        assert difference(o[name].manifold,p[name].manifold)<1e-5
    expected=o['заготовка_мини'].manifold
    names=['канавка_центр','логотип_вырез']+['карман_'+s for s in ['верх','право','низ','лево']]+[f'разделитель_{s}_{i}' for s in ['лицо','бок'] for i in range(1,5)]
    for name in names:expected-=o[name].manifold
    assert difference(expected,o['корпус_мини'].manifold)<1e-6
    assert o['корпус_мини'].manifold.bounding_box()[2]==pytest.approx(0)
    assert o['корпус_мини'].manifold.bounding_box()[5]==pytest.approx(4)
