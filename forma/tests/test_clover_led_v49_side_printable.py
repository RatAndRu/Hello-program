"""Geometry/layer diagnostics, not a PETG process or strength certification."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v49_side_printable as v
from forma.geometry import export_3mf

@pytest.fixture(scope='module')
def data():
    side=v.load((v.EX/'clover_keychain_led_v49_side.forma').read_text())
    center=v.load((v.EX/'clover_keychain_led_v49_center.forma').read_text())
    old=v.load((v.EX/'clover_keychain_led_v48_side.forma').read_text())
    return side,center,old

def test_identical_screws(data):
    side,center,_=data
    for n in ['винт_Р3_мест','винт_левый','винт_правый']:
        a=side.scene.objects[n].manifold;b=center.scene.objects[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-7
        assert a.bounding_box()==pytest.approx(b.bounding_box())

def test_no_thin_tube_and_connected_export(data):
    side,_,_=data
    assert 'LED_оболочки' not in side.scene.objects
    for obj in side.visible_solids():assert len(obj.manifold.decompose())==1,obj.name
    assert len(export_3mf(side.visible_solids()))>1000
    assert side.scene.objects['козырёк_LED_сыр'].manifold.bounding_box()[5]==pytest.approx(4.)

def layer_islands(body,step=.2):
    # Native Z decreases during face-down printing. First section rests on bed.
    region=v.m.CrossSection.square([12,8]).translate([-6,17.5])
    previous=None;found=[]
    for z in np.arange(4-step/2,-7.8,-step):
        section=body.slice(float(z));local=section^region
        if previous is not None:
            for component in local.decompose():
                if component.area()>1e-5 and (component^previous).area()<1e-7:
                    found.append((float(z),component.area()))
        previous=section
    return found

def test_no_new_printing_islands(data):
    side,_,old=data
    before=layer_islands(old.scene.objects['корпус_клевера'].manifold)
    assert any(area>.29 for z,area in before),before
    body=side.scene.objects['корпус_клевера'].manifold
    assert layer_islands(body,.2)==[]
    assert layer_islands(body,.1)==[]

def test_nominal_LED_electronics_and_stops(data):
    side,_,_=data;body=side.scene.objects['корпус_клевера'].manifold
    ref=v.load((v.EX/'clover_keychain_led_v27_side_reference.forma').read_text()).scene.objects
    for n in ['макет_LED','макет_отсека','макет_резистора']:
        assert (body^ref[n].manifold).volume()<1e-5,n
    led=ref['макет_LED'].manifold
    assert (led.translate([0,-.3,0])^body).volume()>.03
    assert (led.translate([0,.3,0])^body).volume()>.02

def test_hearts_and_slider_motion(data):
    side,_,_=data;o=side.scene.objects;body=o['корпус_клевера'].manifold
    for n in v.v45.HEARTS:
        for d in np.linspace(0,.85,18):assert (o[n].manifold.translate([0,0,-float(d)])^body).volume()<1e-5,(n,d)
    for d in np.linspace(-1.2,1.2,25):assert (o['ползунок'].manifold.translate([float(d),0,0])^body).volume()<1e-5

def test_roof_void_and_unchanged_other_parts(data):
    side,_,old=data;o=side.scene.objects;body=o['корпус_клевера'].manifold
    # The new 45-degree roof extends the bore, preserving the whole old circle.
    roof=o['крыша_LED'].manifold
    assert (roof^body).volume()<1e-5
    for n in ['крышка_клевера','ползунок','винт_левый','винт_правый']+v.v45.HEARTS:
        a=o[n].manifold;b=old.scene.objects[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5,n
    assert ((body-old.scene.objects['корпус_клевера'].manifold)^o['LED_выход'].manifold).volume()<1e-5

def test_standalone_plate_and_archives(data):
    for tag in ['center','side']:
        text=(v.EX/f'clover_keychain_led_v49_{tag}.forma').read_text()
        assert text==v.prepare(tag)
        assert 'import file=' not in text
        p=v.EX/f'clover_keychain_led_v49_{tag}_parts.forma'
        parts=v.load(p.read_text()).visible_solids();assert len(parts)==9
        for i,a in enumerate(parts):
            assert abs(a.manifold.bounding_box()[2])<1e-4,a.name
            for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
        with zipfile.ZipFile(p.with_suffix('.3mf')) as z:
            root=ET.fromstring(z.read('3D/3dmodel.model'))
            ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
            assert len(root.findall('.//m:build/m:item',ns))==9
