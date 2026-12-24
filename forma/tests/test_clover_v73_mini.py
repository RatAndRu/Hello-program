"""Restored full-size mechanism profiles and measured 2mm protrusion on FOOT stop."""
from pathlib import Path
import sys,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v73_mini as v
@pytest.fixture(scope='module')
def data():
    text=(v.EX/'clover_keychain_v73_mini.forma').read_text()
    return text,v.load(text),v.load((v.EX/'clover_keychain_led_v63_side.forma').read_text())

def difference(a,b):return (a-b).volume()+(b-a).volume()

def test_original_foot_and_skirt(data):
    _,r,old=data;o=r.scene.objects;p=old.scene.objects
    for name,source in [('ножка_мини','ножка_щелчка'),('кайма_мини','кайма')]:
        expected=p[source].manifold.translate([0,-.5,-.7]).scale([v.SCALE,v.SCALE,1]).translate([0,0,v.HEART_SHIFT])
        assert difference(o[name].manifold,expected)<1e-5
    assert not any(n in o for n in ['ножка_л','ножка_п'])
    foot=o['ножка_мини'].manifold
    assert foot.bounding_box()[5]-foot.bounding_box()[2]==pytest.approx(2.62)
    assert (foot-o['сердце_мест'].manifold).volume()<1e-5
    assert (o['кайма_мини'].manifold-o['сердце_мест'].manifold).volume()<1e-5

def test_foot_contact_and_two_mm_protrusion(data):
    _,r,_=data;o=r.scene.objects;body=o['корпус_мини'].manifold
    for label,angle in [('верх',0),('право',-90),('низ',180),('лево',90)]:
        heart=o['сердце_'+label].manifold
        foot=o['ножка_мини'].manifold.rotate([0,0,angle])
        assert heart.bounding_box()[5]-v.HEIGHT==pytest.approx(2.0,abs=1e-5)
        assert foot.bounding_box()[2]==pytest.approx(v.STOP_FLOOR)
        assert (heart^body).volume()<1e-6
        assert (foot.translate([0,0,-.001])^body).volume()>1e-5
        assert (o['кайма_мини'].manifold.rotate([0,0,angle]).translate([0,0,-.001])^body).volume()<1e-6

def test_travel_retention_and_parameter_poses(data):
    text,r,_=data;o=r.scene.objects;body=o['корпус_мини'].manifold
    hearts=[o['сердце_'+n].manifold for n in ['верх','право','низ','лево']]
    for h in hearts:
        for dz in np.linspace(0,.6,13):assert (h.translate([0,0,float(dz)])^body).volume()<1e-6
        assert (h.translate([0,0,.8])^body).volume()>.01
    for i,h in enumerate(hearts):
        for k in hearts[i+1:]:
            for dz in [0,.6]:assert (h.translate([0,0,dz])^k).volume()<1e-6
    raised=v.load(text.replace('=1 min=0 max=1','=0 min=0 max=1')).scene.objects
    for name in ['сердце_верх','сердце_право','сердце_низ','сердце_лево']:
        assert raised[name].manifold.bounding_box()[5]==pytest.approx(6.60,abs=1e-5)
        assert (raised[name].manifold^raised['корпус_мини'].manifold).volume()<1e-6

def test_original_cavity_profiles_and_solid_floor(data):
    _,r,old=data;o=r.scene.objects
    for name in ['рез_кнопка_верх','камера_каймы_верх']:
        source=old.scene.objects[name].manifold.scale([v.SCALE,v.SCALE,1]).translate([0,0,v.HEART_SHIFT])
        for z in [2.05,2.55,3.05,3.25]:
            a=source.slice(z)
            assert (a-o['карман_верх'].manifold.slice(z)).area()<1e-5
    floor=o['контур_мини'].manifold.slice(.9)
    for i in range(1,5):floor-=o[f'разделитель_бок_{i}'].manifold.slice(.9)
    floor-=o['ромб_канавка'].manifold.slice(.9)
    assert (floor-o['корпус_мини'].manifold.slice(.9)).area()<1e-5
    expected=o['заготовка_мини'].manifold
    cuts=['ромб_канавка']+['карман_'+n for n in ['верх','право','низ','лево']]+['канавка_центр','логотип_вырез']+[f'разделитель_{p}_{i}' for p in ['лицо','бок'] for i in range(1,5)]
    for n in cuts:expected-=o[n].manifold
    assert difference(expected,o['корпус_мини'].manifold)<1e-6

def test_centered_copy_symmetric_exterior_and_unchanged_hole(data):
    _,r,_=data;o=r.scene.objects;a=o['ушко_симметричное'].manifold
    # Source body has asymmetric internal cavities. They are buried in the
    # filled MINI body, not subtracted from it. Test the exposed material.
    exterior=a-o['контур_мини'].manifold
    assert difference(exterior,exterior.mirror([0,0,1]).translate([0,0,v.HEIGHT]))<1e-6
    bounds=a.bounding_box()
    assert (bounds[2]+bounds[5])/2==pytest.approx(2.,abs=1e-6)
    assert difference(a,a.mirror([1,0,0]))<1e-6
    hole=o['ушко_отверстие'].manifold
    assert hole.bounding_box()[3]-hole.bounding_box()[0]==pytest.approx(3.15)
    assert (hole^o['корпус_мини'].manifold).volume()<1e-6
    # V72 uses the V63 thickness scaled by 4/11.8, not a rebuilt 1mm tip.
    assert v.Z_SCALE==pytest.approx(4/11.8)

def test_logo_dividers_and_body_preserved(data):
    _,r,_=data;o=r.scene.objects
    old=v.load((v.EX/'clover_keychain_v66_mini.forma').read_text()).scene.objects
    assert difference(o['логотип_вырез'].manifold,old['логотип_вырез'].manifold)<1e-6
    assert (o['контур_мини'].manifold.project()-old['контур_мини'].manifold.project()).area()<1e-6
    for n in ['канавка_центр']+[f'разделитель_лицо_{i}' for i in range(1,5)]:
        assert difference(o[n].manifold,old[n].manifold.translate([0,0,-.95]))<1e-6
    assert o['корпус_мини'].manifold.bounding_box()[5]==pytest.approx(4.0)
    assert o['ножка_мини'].manifold.bounding_box()[2]==pytest.approx(1.58)
    assert difference(o['сердце_мест'].manifold,old['сердце_мест'].manifold.translate([0,0,-.95]))<1e-5
    assert o['сердце_верх'].manifold.bounding_box()[5]==pytest.approx(6.0)
    # At the worst overlap with the .24mm back engraving there is still >=1.34mm floor.
    assert v.STOP_FLOOR-.24==pytest.approx(1.34)


def test_plate_and_export(data):
    _,r,_=data
    for obj in r.visible_solids():assert len(obj.manifold.decompose())==1
    p=v.EX/'clover_keychain_v73_mini_parts.forma';parts=v.load(p.read_text()).visible_solids()
    assert len(parts)==5
    for i,a in enumerate(parts):
        assert len(a.manifold.decompose())==1
        assert a.manifold.bounding_box()[2]==pytest.approx(0,abs=1e-5)
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-6
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000



def test_other_mini_parts_unchanged(data):
    _,r,_=data;o=r.scene.objects
    before=v.load((v.EX/'clover_keychain_v72_mini.forma').read_text()).scene.objects
    for name in ['сердце_мест','контур_мини','логотип_вырез','канавка_центр']+[f'разделитель_{side}_{i}' for side in ['лицо','бок'] for i in range(1,5)]:
        assert difference(o[name].manifold,before[name].manifold)<1e-5


def mask_dimensions(mask,center_z=2.):
    polygons=mask.rotate([90,0,0]).slice(-20).to_polygons()
    dims=sorted([(max(abs(float(x)) for x,z in ps),max(abs(float(z)+center_z) for x,z in ps)) for ps in polygons],reverse=True)
    assert len(dims)==2
    return dims[0]+dims[1]


def stroke_width(dims,t):
    ox,oh,ix,ih=dims;c=(ox+ix)/2;h=(oh+ih)/2
    x=c*(1-t);z=h*t;n=(h/(c*c+h*h)**.5,c/(c*c+h*h)**.5)
    outer=(1-x/ox-z/oh)/(n[0]/ox+n[1]/oh)
    inner=(1-x/ix-z/ih)/(n[0]/ix+n[1]/ih)
    return outer-inner


def test_smooth_entire_root_narrowing_with_fuller_tip(data):
    _,r,_=data;o=r.scene.objects
    source=o['ушко_копия_v72'].manifold
    warped=o['ушко_до_прохода'].manifold
    assert warped.bounding_box()[3]-warped.bounding_box()[0]<12.3
    assert source.bounding_box()[3]-source.bounding_box()[0]==pytest.approx(17)
    for y in [-18.8,-18.,-17.,-16.,-15.,-14.6,-14.]:
        old=source.rotate([90,0,0]).slice(y).bounds()
        now=warped.rotate([90,0,0]).slice(y).bounds()
        assert now[0]==pytest.approx(old[0]*v.x_factor(y),abs=.006)
        assert now[2]==pytest.approx(old[2]*v.x_factor(y),abs=.006)
        assert now[1]==pytest.approx(old[1],abs=3e-5)
        assert now[3]==pytest.approx(old[3],abs=3e-5)
    # The whole front is fuller than uniform .70 narrowing, not an added lump.
    for y in [-18.8,-18.,-17.]:
        old=source.rotate([90,0,0]).slice(y).bounds()
        now=warped.rotate([90,0,0]).slice(y).bounds()
        assert now[2]-now[0]>(old[2]-old[0])*.85
    assert v.x_factor(v.TAPER_START)==pytest.approx(.9)
    assert v.x_factor(v.TAPER_END)==pytest.approx(.7)
    eps=1e-5
    assert abs(v.x_factor(v.TAPER_START+eps)-v.x_factor(v.TAPER_START))<1e-9
    assert abs(v.x_factor(v.TAPER_END-eps)-v.x_factor(v.TAPER_END))<1e-9


def test_original_uncompressed_v63_groove_width_and_depth(data):
    _,r,old=data;o=r.scene.objects
    current=mask_dimensions(o['ромб_маска'].manifold)
    original=mask_dimensions(old.scene.objects['ромб_ушка_маска'].manifold,center_z=-1.9)
    for t in [.1,.25,.5,.75,.9]:
        assert stroke_width(current,t)==pytest.approx(stroke_width(original,t),abs=.0001)
    b=o['ромб_маска'].manifold.bounding_box()
    assert b[2]==pytest.approx(.1) and b[5]==pytest.approx(3.9)
    assert 12.5<b[3]-b[0]<13
    groove=o['ромб_канавка'].manifold
    assert (groove-o['заготовка_мини'].manifold).volume()<1e-6
    assert (groove^o['корпус_мини'].manifold).volume()<1e-6
    projected=groove.rotate([90,0,0]).project()
    intended=o['ромб_маска'].manifold.rotate([90,0,0]).project()
    assert (intended-projected).area()<1e-5
    # Measure actual recess depth on four mid-stroke points of the final body.
    ox,oh,ix,ih=current;c=(ox+ix)/2;h=(oh+ih)/2
    for sx in [-1,1]:
        for sz in [-1,1]:
            x=sx*c/2;z=2+sz*h/2
            def front(s):
                hits=s.ray_cast([x,-25,z],[x,0,z])
                return min(float(hit.position[1]) for hit in hits)
            assert front(o['корпус_мини'].manifold)-front(o['заготовка_мини'].manifold)==pytest.approx(.20,abs=3e-4)
