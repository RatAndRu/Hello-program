"""Solid miniature, blind snap pockets, assembly path and support-aware orientation."""
from pathlib import Path
import sys,re,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v65_mini as v

@pytest.fixture(scope='module')
def data():
    text=(v.EX/'clover_keychain_v65_mini.forma').read_text()
    return text,v.load(text),v.load((v.EX/'clover_keychain_led_v63_side.forma').read_text())

def test_area_and_height(data):
    _,r,old=data;o=r.scene.objects
    before=old.scene.objects['заготовка_корпуса'].manifold
    outline=o['контур_мини'].manifold
    assert outline.project().area()/before.slice(0).area()==pytest.approx(.5,abs=1e-6)
    assert outline.bounding_box()[5]==pytest.approx(4.95)
    assert 4.95/(before.bounding_box()[5]-before.bounding_box()[2])==pytest.approx(4.95/11.8)
    assert max(a.manifold.bounding_box()[5] for a in r.visible_solids())==pytest.approx(5.575)
    assert len(r.visible_solids())==5

def test_only_intended_voids_and_solid_back(data):
    _,r,_=data;o=r.scene.objects
    expected=o['заготовка_мини'].manifold
    for n in ['карман_верх','карман_право','карман_низ','карман_лево','канавка_центр','логотип_вырез']+[f'разделитель_{part}_{i}' for part in ['лицо','бок'] for i in range(1,5)]:
        expected-=o[n].manifold
    actual=o['корпус_мини'].manifold
    assert (expected-actual).volume()+(actual-expected).volume()<1e-6
    # No battery/electronics chamber; a solid slice across the clover below the pockets.
    assert (o['контур_мини'].manifold.slice(.30)-actual.slice(.30)).area()<1e-5
    for a in r.visible_solids():assert len(a.manifold.decompose())==1
    assert not any(n in o for n in ['ползунок','крышка_клевера','LED_сквозное','камера','винт_левый'])

def test_travel_and_stops(data):
    _,r,_=data;o=r.scene.objects;b=o['корпус_мини'].manifold
    hearts=[o['сердце_'+n].manifold for n in ['верх','право','низ','лево']]
    for h in hearts:
        for d in np.linspace(0,.6,13):assert (h.translate([0,0,-float(d)])^b).volume()<1e-6
        assert (h.translate([0,0,.4])^b).volume()>.02 # outward retention
        assert (h.translate([0,0,-.7])^b).volume()>.01 # cap floor stop
    for i,h in enumerate(hearts):
        for k in hearts[i+1:]:
            for d in [0,-.6]:assert (h.translate([0,0,d])^k).volume()<1e-6

def test_parameter_poses(data):
    text,_,_=data
    for suffix in ['top','right','bottom','left']:
        o=v.load(text.replace(f'param press_{suffix}=0 ',f'param press_{suffix}=1 ')).scene.objects
        for label in ['верх','право','низ','лево']:
            assert (o['сердце_'+label].manifold^o['корпус_мини'].manifold).volume()<1e-6

def test_front_insertion_ideal_compression(data):
    _,r,_=data;o=r.scene.objects;body=o['корпус_мини'].manifold
    # Idealised inward deflection, not an elasticity/force prediction.
    def bent(solid,sign):
        mesh=solid.to_mesh();points=np.array(mesh.vert_properties,copy=True)
        points[:,0]+=sign*.27*np.clip((4.575-points[:,2])/(4.575-2.705),0,1)
        result=v.m.Manifold(v.m.Mesh(points,np.array(mesh.tri_verts)))
        assert result.status()==v.m.Error.NoError
        return result
    left=bent(o['ножка_л'].manifold,1);right=bent(o['ножка_п'].manifold,-1)
    a=left+right+o['шляпка'].manifold
    assert len(a.decompose())==1
    for dz in np.linspace(0,4.1,42):assert (a.translate([0,0,float(dz)])^body).volume()<1e-6
    assert o['ножка_л'].manifold.slice(4).bounds()[2]-o['ножка_л'].manifold.slice(4).bounds()[0]==pytest.approx(.8)
    # The open gap remains positive even at this idealised maximum compression.
    assert (left^right).volume()<1e-6

def test_ear_hole_and_central_groove(data):
    _,r,old=data;o=r.scene.objects
    hole=o['ушко_отверстие'].manifold
    assert hole.bounding_box()[3]-hole.bounding_box()[0]==pytest.approx(3.15)
    oldhole=old.scene.objects['отверстие_сегмента'].manifold
    assert hole.bounding_box()[3]-hole.bounding_box()[0]==pytest.approx(oldhole.bounding_box()[3]-oldhole.bounding_box()[0])
    assert (hole^o['корпус_мини'].manifold).volume()<1e-6
    assert 2.4-1.575>=.8
    center=v.m.Manifold.cylinder(4.2,2.0,2.0,128).translate([0,0,.3])
    assert (center-o['корпус_мини'].manifold).volume()<1e-5 # filled center, no LED bore
    assert o['канавка_центр'].manifold.bounding_box()[2]==pytest.approx(4.60)

def test_support_aware_layers_and_plate(data):
    text,r,_=data;o=r.scene.objects
    body=o['корпус_мини'].manifold
    # Logo closes in a short bridge of nominal .4mm; inspect separately below.
    for z in np.arange(.45,4.95,.10):
        extra=body.slice(float(z))-body.slice(float(z-.2)).offset(.2001)
        # A small closing arch under the raised circular ear is a short bridge,
        # not a 45-degree growth. Restrict this exception to its measured footprint.
        bridge=v.m.CrossSection.square([1.6,.5],center=True).translate([0,-22.7*v.SCALE-1.575])
        if extra.area()>.001:
            assert float(z)<.65 and extra.area()<.12
            assert (extra-bridge).area()<.001
    logo=o['логотип_вырез'].manifold.project()
    assert logo.offset(-.30).area()<.001
    heart=o['сердце_верх'].manifold.rotate([180,0,0]).translate([0,0,5.575])
    for z in np.arange(.21,3.62,.1):
        assert (heart.slice(float(z))-heart.slice(float(z-.2)).offset(.2001)).area()<.001,float(z)
    plate=v.load((v.EX/'clover_keychain_v65_mini_parts.forma').read_text())
    parts=plate.visible_solids();assert len(parts)==5
    for i,p in enumerate(parts):
        assert len(p.manifold.decompose())==1
        assert p.manifold.bounding_box()[2]==pytest.approx(0,abs=1e-5)
        assert 'опора' not in p.name
        for q in parts[i+1:]:assert (p.manifold^q.manifold).volume()<1e-6
    with zipfile.ZipFile(v.EX/'clover_keychain_v65_mini_parts.3mf') as z:assert len(z.read('3D/3dmodel.model'))>1000


def test_short_legs_dividers_and_ear_position(data):
    _,r,old=data;o=r.scene.objects
    stem=o['ножка_л'].manifold
    assert stem.bounding_box()[5]-stem.bounding_box()[2]==pytest.approx(2.62)
    assert o['ушко_отверстие'].manifold.bounding_box()[1]+1.575==pytest.approx(-22.7*v.SCALE)
    toe=-22.7*v.SCALE-2.4
    hits=o['ушко_наруж'].manifold.ray_cast([0,toe+.01,-.1],[0,toe+.01,4.95])
    zs=sorted(float(h.position[2]) for h in hits)
    assert len(zs)==2
    assert sum(zs)/2==pytest.approx(4.95/2,abs=.02)
    for i in range(1,5):
        face=o[f'разделитель_лицо_{i}'].manifold
        side=o[f'разделитель_бок_{i}'].manifold
        assert (face ^ o['заготовка_мини'].manifold).volume()>.01
        assert (side ^ o['заготовка_мини'].manifold).volume()>.001
        assert (face.project() ^ v.m.CrossSection.circle(2.65,128)).area()<1e-5
    assert o['канавка_центр'].manifold.bounding_box()[3]==pytest.approx(2.35)

def test_rotated_logo():
    old=v.load((v.EX/'clover_keychain_v64_mini.forma').read_text()).scene.objects['логотип_вырез'].manifold.rotate([0,0,180])
    new=v.load((v.EX/'clover_keychain_v65_mini.forma').read_text()).scene.objects['логотип_вырез'].manifold
    assert (old-new).volume()+(new-old).volume()<1e-5
