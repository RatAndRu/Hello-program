"""Restored full-size mechanism profiles and measured 2mm protrusion on FOOT stop."""
from pathlib import Path
import sys,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v71_mini as v
@pytest.fixture(scope='module')
def data():
    text=(v.EX/'clover_keychain_v71_mini.forma').read_text()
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

def test_symmetric_thin_ear_and_unchanged_hole(data):
    _,r,_=data;o=r.scene.objects;a=o['ушко_симметричное'].manifold
    assert difference(a,a.mirror([0,0,1]).translate([0,0,v.HEIGHT]))<1e-6
    assert difference(a,a.mirror([1,0,0]))<1e-6
    hole=o['ушко_отверстие'].manifold
    assert hole.bounding_box()[3]-hole.bounding_box()[0]==pytest.approx(3.15)
    assert (hole^o['корпус_мини'].manifold).volume()<1e-6
    cy=-22.7*v.SCALE
    hits=a.ray_cast([0,cy-1.95,-.1],[0,cy-1.95,5.1])
    zs=sorted(float(h.position[2]) for h in hits)
    assert len(zs)==2
    assert sum(zs)/2==pytest.approx(v.HEIGHT/2,abs=1e-5)
    assert zs[1]-zs[0]==pytest.approx(1.0,abs=.002)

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
    p=v.EX/'clover_keychain_v71_mini_parts.forma';parts=v.load(p.read_text()).visible_solids()
    assert len(parts)==5
    for i,a in enumerate(parts):
        assert len(a.manifold.decompose())==1
        assert a.manifold.bounding_box()[2]==pytest.approx(0,abs=1e-5)
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-6
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000


def test_thinner_ear_and_recessed_diamond(data):
    _,r,_=data;o=r.scene.objects
    old=v.load((v.EX/'clover_keychain_v68_mini.forma').read_text()).scene.objects
    assert difference(o['сердце_мест'].manifold,old['сердце_мест'].manifold)<1e-5
    cy=-22.7*v.SCALE
    assert o['ушко_симметричное'].manifold.bounding_box()[1]==pytest.approx(cy-2.25,abs=1e-5)
    # Enlarged roots still retained vs V68; volume is not a strength metric.
    assert o['ушко_симметричное'].manifold.volume()>old['ушко_симметричное'].manifold.volume()
    diamond=o['ромб_канавка'].manifold
    assert diamond.volume()>.05
    assert len(diamond.decompose())>=1
    assert (diamond-o['контур_мини'].manifold).volume()<1e-6
    assert (diamond^o['ушко_симметричное'].manifold).volume()<1e-6
    assert (diamond^o['корпус_мини'].manifold).volume()<1e-6
    assert diamond.bounding_box()[2]>0 and diamond.bounding_box()[5]<4


def test_broad_root_and_diamond_enclosure(data):
    _,r,_=data;o=r.scene.objects
    old=v.load((v.EX/'clover_keychain_v68_mini.forma').read_text()).scene.objects
    ear=o['ушко_симметричное'].manifold;before=old['ушко_симметричное'].manifold
    cy=-22.7*v.SCALE
    # Positive additions in side roots and in the lower/upper tapered web.
    assert (ear-before).volume()>.5
    assert ear.project().area()>before.project().area()
    assert (ear.project()-before.project()-o['контур_мини'].manifold.project()).area()>.1
    assert (o['корпус_мини'].manifold-old['корпус_мини'].manifold).volume()>.5
    # The new crown is not the former flat-sided diamond intersection.
    assert ear.slice(1.1).area()>0
    xz=ear.rotate([90,0,0]).project() # x, -z
    inner=v.m.CrossSection([[-7.1,-2],[0,-3.65],[7.1,-2],[0,-.35]])
    assert (xz-inner).area()<1e-5
    mask=o['ромб_маска'].manifold
    assert mask.bounding_box()[2]==pytest.approx(.1)
    assert mask.bounding_box()[5]==pytest.approx(3.9)
    for z in [1.7,2.,2.3]:
        assert (ear.slice(z)^o['ушко_отверстие'].manifold.slice(z)).area()<1e-6


def test_convex_sections_and_no_flat_tip(data):
    _,r,_=data;ear=r.scene.objects['ушко_симметричное'].manifold
    cy=-22.7*v.SCALE
    def thickness(x,y):
        zs=sorted(float(h.position[2]) for h in ear.ray_cast([x,y,-.1],[x,y,4.1]))
        assert len(zs)==2
        assert sum(zs)/2==pytest.approx(2.,abs=1e-6)
        return zs[1]-zs[0]
    # Crown across the entire free tip, not a planar cap plus a narrow fillet.
    assert thickness(0,cy-1.95)==pytest.approx(1.,abs=.002)
    assert thickness(.45,cy-1.95)<.94*thickness(0,cy-1.95)
    assert thickness(.8,cy-1.95)<.72*thickness(0,cy-1.95)
    # Nose rounds longitudinally rather than terminating in a 1mm flat wall.
    assert thickness(0,cy-2.24)<.35
    # Broad shoulders have genuinely curved elliptical sections too.
    assert thickness(2.1,cy+.6)>thickness(2.8,cy+.6)+.25
    # Check the actual ellipse law, including the curved middle, not just edges.
    y=cy-1.95
    # The V69 circular distal outline has radius 2.25 here.
    width=(2.25**2-1.95**2)**.5
    for x in [.2,.4,.6,.8]:
        assert thickness(x,y)==pytest.approx((1-(x/width)**2)**.5,abs=.004)


def test_v69_outline_and_other_parts_preserved(data):
    _,r,_=data;o=r.scene.objects
    old=v.load((v.EX/'clover_keychain_v69_mini.forma').read_text()).scene.objects
    ear=o['ушко_симметричное'].manifold;before=old['ушко_симметричное'].manifold
    assert (ear.project()-before.project()).area()+(before.project()-ear.project()).area()<.01
    for name in ['сердце_мест','ушко_отверстие','ромб_маска','контур_мини']:
        assert difference(o[name].manifold,old[name].manifold)<1e-5
    # Actual merged body changes materially, not just the hidden ear construction.
    assert (old['корпус_мини'].manifold-o['корпус_мини'].manifold).volume()>.5
