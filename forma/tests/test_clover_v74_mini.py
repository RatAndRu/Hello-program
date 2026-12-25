"""Compact perimeter; a full visible closed groove and real solid cavity web."""
from pathlib import Path
import sys,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v74_mini as v

@pytest.fixture(scope='module')
def data():
    text=(v.EX/'clover_keychain_v74_mini.forma').read_text()
    return text,v.load(text),v.load((v.EX/'clover_keychain_v73_mini.forma').read_text())

def difference(a,b):return (a-b).volume()+(b-a).volume()

def transform(a,anchor):
    return a.scale([v.HEART_XY,v.HEART_XY,1]).translate([0,(1-v.HEART_XY)*anchor,0])

def diamond_polygons(o):
    ps=o['ромб_маска'].manifold.rotate([90,0,0]).slice(-20).to_polygons()
    dims=sorted([(max(abs(float(x)) for x,z in p),max(abs(float(z)+2) for x,z in p)) for p in ps],reverse=True)
    return dims[0]+dims[1]

def test_matched_heart_foot_skirt_and_pocket_scaling(data):
    _,r,old=data;o=r.scene.objects;p=old.scene.objects
    anchor=p['сердце_мест'].manifold.bounding_box()[1]
    for name in ['сердце_мест','ножка_мини','кайма_мини','карман_верх']:
        assert difference(o[name].manifold,transform(p[name].manifold,anchor))<2e-5
    heart=o['сердце_мест'].manifold
    assert heart.bounding_box()[1]==pytest.approx(anchor,abs=1e-6)
    assert heart.volume()/p['сердце_мест'].manifold.volume()==pytest.approx(.92**2,abs=1e-6)
    assert heart.bounding_box()[4]<p['сердце_мест'].manifold.bounding_box()[4]-.8
    assert o['ножка_мини'].manifold.bounding_box()[5]-o['ножка_мини'].manifold.bounding_box()[2]==pytest.approx(2.62)
    for name in ['ножка_мини','кайма_мини']:
        assert (o[name].manifold-heart).volume()<1e-5
    assert not any(n in o for n in ['ножка_л','ножка_п'])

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

def test_compact_ear_hole_and_flattening(data):
    _,r,old=data;o=r.scene.objects;p=old.scene.objects
    a=o['ушко_симметричное'].manifold;b=p['ушко_симметричное'].manifold
    assert a.bounding_box()[3]-a.bounding_box()[0]<8
    assert a.bounding_box()[1]>b.bounding_box()[1]+.45
    assert (a.bounding_box()[2]+a.bounding_box()[5])/2==pytest.approx(2)
    assert a.bounding_box()[5]-a.bounding_box()[2]<.61*(b.bounding_box()[5]-b.bounding_box()[2])
    outside=a-o['контур_мини'].manifold
    assert difference(outside,outside.mirror([0,0,1]).translate([0,0,4]))<1e-6
    assert difference(a,a.mirror([1,0,0]))<1e-6
    hole=o['ушко_отверстие'].manifold
    assert hole.bounding_box()[3]-hole.bounding_box()[0]==pytest.approx(3.15)
    assert (hole.bounding_box()[1]+hole.bounding_box()[4])/2==pytest.approx(-22.7*v.SCALE-.7)
    assert (hole^o['корпус_мини'].manifold).volume()<1e-6
    ring=hole.slice(2).offset(.45)-hole.slice(2)
    assert (ring-o['корпус_мини'].manifold.slice(2)).area()<1e-5

def test_full_closed_groove_on_actual_solid(data):
    _,r,_=data;o=r.scene.objects;g=o['ромб_канавка'].manifold
    assert len(g.decompose())==1
    assert (g-o['корпус_до_ромба'].manifold).volume()<1e-6
    assert (g^o['корпус_мини'].manifold).volume()<1e-6
    expected=o['ромб_маска'].manifold.rotate([90,0,0]).project()
    actual=g.rotate([90,0,0]).project()
    assert len(actual.to_polygons())==2
    assert (expected-actual).area()<1e-5
    assert (actual-expected).area()<1e-5
    assert g.bounding_box()[2]>.24 and g.bounding_box()[5]<3.76
    ox,oh,ix,ih=diamond_polygons(o)
    inner=v.m.CrossSection([[-ix,-2],[0,-2-ih],[ix,-2],[0,-2+ih]])
    assert (o['ушко_симметричное'].manifold.rotate([90,0,0]).project()-inner).area()<1e-5

def test_no_breakthrough_and_real_solid_web(data):
    _,r,_=data;o=r.scene.objects;g=o['ромб_канавка'].manifold
    for label in ['верх','право','низ','лево']:
        cavity=o['карман_'+label].manifold
        assert (g^cavity).volume()<1e-7
        assert g.min_gap(cavity,2)>.8
    assert g.min_gap(o['ушко_отверстие'].manifold,2)>.5

def test_visible_depth_along_every_side_not_just_projection(data):
    _,r,_=data;o=r.scene.objects;ox,oh,ix,ih=diamond_polygons(o)
    outer=[(-ox,2),(0,2-oh),(ox,2),(0,2+oh)]
    inner=[(-ix,2),(0,2-ih),(ix,2),(0,2+ih)]
    pre=o['корпус_до_ромба'].manifold;post=o['корпус_мини'].manifold
    for i in range(4):
        j=(i+1)%4
        for t in np.linspace(0,1,65):
            a=np.array(outer[i])*(1-t)+np.array(outer[j])*t
            b=np.array(inner[i])*(1-t)+np.array(inner[j])*t
            for across in [.1,.5,.9]:
                x,z=a*(1-across)+b*across
                def first(s):
                    hits=s.ray_cast([float(x),-30,float(z)],[float(x),0,float(z)])
                    assert hits
                    return min(float(h.position[1]) for h in hits)
                assert first(post)-first(pre)==pytest.approx(.2,abs=.001)

def test_original_groove_physical_width_retained(data):
    _,r,old=data;o=r.scene.objects
    def width(d,t):
        a,b,i,j=d;c=(a+i)/2;h=(b+j)/2;x=c*(1-t);z=h*t;n=(h/(c*c+h*h)**.5,c/(c*c+h*h)**.5)
        return (1-x/a-z/b)/(n[0]/a+n[1]/b)-(1-x/i-z/j)/(n[0]/i+n[1]/j)
    dims=diamond_polygons(o)
    for t in [.1,.25,.5,.75,.9]:assert width(dims,t)==pytest.approx(width((8.5,5.4,7.8,4.8),t),abs=.0001)
    assert dims[1]<diamond_polygons(old.scene.objects)[1]

def test_body_floor_decoration_and_boolean_construction(data):
    _,r,old=data;o=r.scene.objects;p=old.scene.objects
    for name in ['контур_мини','логотип_вырез','канавка_центр']+[f'разделитель_{s}_{i}' for s in ['лицо','бок'] for i in range(1,5)]:
        assert difference(o[name].manifold,p[name].manifold)<1e-6
    expected=o['заготовка_мини'].manifold
    names=['ромб_канавка','канавка_центр','логотип_вырез']+['карман_'+s for s in ['верх','право','низ','лево']]+[f'разделитель_{s}_{i}' for s in ['лицо','бок'] for i in range(1,5)]
    for n in names:expected-=o[n].manifold
    assert difference(expected,o['корпус_мини'].manifold)<1e-6
    assert o['корпус_мини'].manifold.bounding_box()[5]==pytest.approx(4)
    floor=o['контур_мини'].manifold.slice(.9)-o['логотип_вырез'].manifold.slice(.9)-o['ромб_канавка'].manifold.slice(.9)
    for i in range(1,5):floor-=o[f'разделитель_бок_{i}'].manifold.slice(.9)
    assert (floor-o['корпус_мини'].manifold.slice(.9)).area()<1e-5
    assert v.STOP_FLOOR-.24==pytest.approx(1.34)

def test_plate_connected_bed_level_nonoverlapping(data):
    _,r,_=data
    assert len(r.visible_solids())==5
    for obj in r.visible_solids():assert len(obj.manifold.decompose())==1
    path=v.EX/'clover_keychain_v74_mini_parts.forma'
    parts=v.load(path.read_text()).visible_solids()
    assert len(parts)==5
    for i,a in enumerate(parts):
        assert len(a.manifold.decompose())==1
        assert a.manifold.bounding_box()[2]==pytest.approx(0,abs=1e-5)
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-6
    with zipfile.ZipFile(path.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000
