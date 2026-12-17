"""Geometry checks, not a physical PETG print/force certification."""
from pathlib import Path
import sys,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v53_hearts_led as v

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param
    text=(v.EX/f'clover_keychain_led_v53_{tag}.forma').read_text()
    return tag,text,v.load(text),v.load((v.EX/f'clover_keychain_led_v51_{tag}.forma').read_text())


def test_caps_and_flange(data):
    tag,_,r,old=data;o=r.scene.objects;p=old.scene.objects
    assert o['сердце_заг'].manifold.bounding_box()[5]-p['сердце_заг'].manifold.bounding_box()[5]==pytest.approx(.3)
    assert o['сердце_заг'].manifold.bounding_box()[3]-p['сердце_заг'].manifold.bounding_box()[3]==pytest.approx(.2,abs=.001)
    a=o['кайма'].manifold;b=p['кайма'].manifold
    assert (a-b).volume()<1e-6
    removed=b-a
    assert removed.volume()>.01
    mask=v.m.Manifold.cylinder(1.2,4.601,4.601,128).translate([0,.5,3.1])
    assert (removed-mask).volume()<1e-5
    assert a.bounding_box()[3]==pytest.approx(b.bounding_box()[3],abs=1e-5)


def test_heart_travel(data):
    _,_,r,_=data;o=r.scene.objects;b=o['корпус_клевера'].manifold
    for name in ['лист_верх','лист_право','лист_низ','лист_лево']:
        a=o[name].manifold
        assert len(a.decompose())==1
        for z in np.linspace(0,-.80,9):
            assert (a.translate([0,0,float(z)])^b).volume()<1e-5,(name,z)
        assert (a.translate([0,0,1.0])^b).volume()>.1,'retaining flange must still stop outward motion'


def test_groove_backing(data):
    tag,_,r,_=data;b=r.scene.objects['корпус_клевера'].manifold
    circle=lambda radius:v.m.CrossSection.circle(radius,128)
    groove=circle(4.05)-circle(3.05)
    z=3.8 if tag=='center' else 3.6
    assert (groove-b.slice(z-.01)).area()<1e-5
    assert (groove^b.slice(z+.1)).area()<1e-5
    wall=circle(4.49)-circle(4.06)
    assert (wall-b.slice(z+.1)).area()<1e-5
    for h in np.linspace(z-.70,z-.01,8):
        assert (groove-b.slice(float(h))).area()<1e-5,h


def test_slider_and_unchanged_features(data):
    _,_,r,old=data;o=r.scene.objects
    a=o['ползунок'].manifold;b=o['корпус_клевера'].manifold;l=o['крышка_клевера'].manifold
    assert len(a.decompose())==1
    for dx in np.linspace(-1.2,1.2,25):
        at=a.translate([float(dx),0,0])
        assert (at^l).volume()<1e-5,dx
        assert (at^b).volume()<1e-5,dx
        assert (at.translate([0,0,-.8])^l).volume()>.01
        assert (at.translate([0,0,.9])^l).volume()>.01
    for n in ['стрелка_лев','стрелка_прав','ушко','ромб_канавка_v51']:
        x=o[n].manifold;y=old.scene.objects[n].manifold
        assert (x-y).volume()+(y-x).volume()<1e-5,n


def test_plate_and_export(data):
    tag,_,_,_=data
    p=v.EX/f'clover_keychain_led_v53_{tag}_parts.forma'
    r=v.load(p.read_text());parts=r.visible_solids()
    assert len(parts)==9
    for i,a in enumerate(parts):
        assert abs(a.manifold.bounding_box()[2])<1e-4,a.name
        assert len(a.manifold.decompose())==1,(a.name,len(a.manifold.decompose()))
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
    body=r.scene.objects['на_столе_body_face_on_bed'].manifold
    for index in range(4):
        s=r.scene.objects[f'отрывная_опора_сердца_{index}'].manifold
        assert len(s.decompose())==1
        assert abs(s.bounding_box()[2])<1e-5
        for j in range(3):
            foot=r.scene.objects[f'опора_{index}_колонна_{j}_сырой_пятка'].manifold
            assert foot.slice(.1).area()>7
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000
