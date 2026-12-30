"""Compact perimeter; a full visible closed groove and real solid cavity web."""
from pathlib import Path
import sys,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v76_mini as v

@pytest.fixture(scope='module')
def data():
    text=(v.EX/'clover_keychain_v76_mini.forma').read_text()
    return text,v.load(text),v.load((v.EX/'clover_keychain_v75_mini.forma').read_text())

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
    path=v.EX/'clover_keychain_v76_mini_parts.forma'
    parts=v.load(path.read_text()).visible_solids()
    assert len(parts)==5
    for i,a in enumerate(parts):
        assert len(a.manifold.decompose())==1
        assert a.manifold.bounding_box()[2]==pytest.approx(0,abs=1e-5)
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-6
    with zipfile.ZipFile(path.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000


def test_only_ring_changes_clover_identical(data):
    _,r,old=data;o=r.scene.objects;p=old.scene.objects
    def components(obj):
        cs=obj.slice(.1).decompose()
        return next(c for c in cs if len(c.to_polygons())==1),next(c for c in cs if len(c.to_polygons())==2)
    clover,ring=components(o['логотип_вырез'].manifold)
    oldclover,oldring=components(p['логотип_вырез'].manifold)
    assert (clover-oldclover).area()+(oldclover-clover).area()<1e-7
    import math
    def radii(cs):return sorted(max(math.hypot(float(x),float(y)) for x,y in ps) for ps in cs.to_polygons())
    ri,ro=radii(ring);oi,oo=radii(oldring)
    assert (ri+ro)/2-(oi+oo)/2==pytest.approx(.4,abs=3e-6)
    assert ro-ri==pytest.approx(.24,abs=3e-6)
    assert ro-ri<oo-oi
    assert o['логотип_вырез'].manifold.bounding_box()[5]==pytest.approx(.36)
    assert (o['логотип_вырез'].manifold^o['корпус_мини'].manifold).volume()<1e-6
    assert (ring-o['контур_мини'].manifold.slice(.5)).area()<1e-5
    assert len(o['логотип_вырез'].manifold.decompose())==2


def test_thicker_ear_and_longer_smooth_transition(data):
    _,r,old=data;o=r.scene.objects;p=old.scene.objects
    ear=o['ушко_симметричное'].manifold;before=p['ушко_симметричное'].manifold
    assert ear.bounding_box()[5]-ear.bounding_box()[2]>1.07*(before.bounding_box()[5]-before.bounding_box()[2])
    assert ear.bounding_box()[2]>0 and ear.bounding_box()[5]<4
    assert v.TAPER_END-v.TAPER_START==pytest.approx(4.5)
    assert v.ROOT_X==pytest.approx(.59)
    assert difference(o['ушко_отверстие'].manifold,p['ушко_отверстие'].manifold)<1e-6
    assert (o['ушко_отверстие'].manifold^o['корпус_мини'].manifold).volume()<1e-6
    exterior=ear-o['контур_мини'].manifold
    assert difference(exterior,exterior.mirror([0,0,1]).translate([0,0,4]))<1e-6
    assert not any(n in o for n in ['ромб_канавка','ромб_маска'])


def test_unchanged_mechanism_and_exact_solid(data):
    _,r,old=data;o=r.scene.objects;p=old.scene.objects
    for name in ['сердце_мест','ножка_мини','кайма_мини','карман_верх','контур_мини','канавка_центр']:
        assert difference(o[name].manifold,p[name].manifold)<1e-5
    expected=o['заготовка_мини'].manifold
    names=['канавка_центр','логотип_вырез']+['карман_'+s for s in ['верх','право','низ','лево']]+[f'разделитель_{s}_{i}' for s in ['лицо','бок'] for i in range(1,5)]
    for name in names:expected-=o[name].manifold
    assert difference(expected,o['корпус_мини'].manifold)<.002
    assert o['корпус_мини'].manifold.bounding_box()[2]==pytest.approx(0)
    assert o['корпус_мини'].manifold.bounding_box()[5]==pytest.approx(4)
