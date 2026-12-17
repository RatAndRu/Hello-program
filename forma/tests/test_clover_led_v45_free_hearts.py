"""Boolean fit checks only; not a simulation of PETG, insertion forces or friction."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v45_free_hearts as v
from forma.geometry import export_3mf

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param
    text=(v.EX/f'clover_keychain_led_v45_{tag}.forma').read_text()
    o=v.v33.load(text).scene.objects
    ref=v.v33.load((v.EX/f'clover_keychain_led_v27_{tag}_reference.forma').read_text()).scene.objects
    return tag,text,o,ref

def test_standalone_and_removed_geometry(data):
    tag,text,o,_=data
    assert text==v.prepare(tag)
    assert 'import file=' not in text
    for prefix in ['виток_','пружины_','колодец_гармошки_','глубокие_колодцы_','стенка_щелчка_','усиление_зацепа_']:
        assert not any(n.startswith(prefix) for n in o),prefix
    for n in ['лапка_л','лапка_п','вилка_шея','вилка_основание']:
        assert n not in o
    assert 'ножка_щелчка' in o and 'выемка_ножки' in o
    assert 'factor=[1.12,1.12,1]' in text

def test_connected_and_exportable(data):
    _,text,o,_=data
    parts=v.v33.load(text).visible_solids()
    assert len(parts)==9
    for p in parts:
        assert len(p.manifold.decompose())==1,p.name
    assert len(export_3mf(parts))>1000

def test_free_travel_and_stops(data):
    _,_,o,ref=data;b=o['корпус_клевера'].manifold
    for t in np.linspace(0,.85,18):
        hearts=[o[n].manifold.translate([0,0,-float(t)]) for n in v.HEARTS]
        for i,h in enumerate(hearts):
            assert (h^b).volume()<1e-5,(t,v.HEARTS[i])
            for n in ['макет_отсека','макет_LED','макет_резистора']:
                assert (h^ref[n].manifold).volume()<1e-5
            for other in hearts[i+1:]:assert (h^other).volume()<1e-5
    for n in v.HEARTS:
        assert (o[n].manifold.translate([0,0,-.9])^b).volume()>.1
        assert (o[n].manifold.translate([0,0,1.2])^b).volume()>.1

def test_slider_sweep_and_retention(data):
    _,_,o,ref=data;b=o['корпус_клевера'].manifold;lid=o['крышка_клевера'].manifold
    assert len(o['ползунок'].manifold.decompose())==1
    for dx in np.linspace(-1,1,21):
        a=o['ползунок'].manifold.translate([float(dx),0,0])
        assert (a^b).volume()<1e-5
        assert (a^lid).volume()<1e-5
        assert (a.translate([0,0,-.4])^lid).volume()>.1
        for n in ['макет_отсека','макет_LED','макет_резистора']:
            assert (a^ref[n].manifold).volume()<1e-5

def test_electronics_and_side_LED_stops(data):
    tag,_,o,ref=data;b=o['корпус_клевера'].manifold
    for n in ['макет_отсека','макет_LED','макет_резистора']:
        assert (ref[n].manifold^b).volume()<1e-5,n
    if tag=='side':
        led=ref['макет_LED'].manifold
        assert (led.translate([0,-.3,0])^b).volume()>.03
        assert (led.translate([0,.3,0])^b).volume()>.02
        # Contact on the LED flange, not its leads: collisions are near the two axial stops.
        for dy in [-.3,.3]:
            c=led.translate([0,dy,0])^b
            assert c.bounding_box()[1]>20

def test_stamp_ear_and_ring(data):
    tag,_,o,_=data
    old=v.v33.load((v.EX/f'clover_keychain_led_v44_{tag}.forma').read_text()).scene.objects
    for name in ['наплыв_плавный','отверстие_сегмента','ромб_ушка']:
        a=o[name].manifold;b=old[name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5
    assert (o['рамка_клейма'].manifold^o['крышка_клевера'].manifold).volume()<1e-5
    assert o['рамка_клейма'].manifold.volume()>0
    if tag=='center':
        # Four mid-edge sample points remain backed below the widened ring.
        import manifold3d as m
        for x,y in [(3.8,0),(-3.8,0),(0,3.8),(0,-3.8)]:
            probe=m.Manifold.cube([.02,.02,.4]).translate([x-.01,y-.01,3.2])
            assert (probe-o['корпус_клевера'].manifold).volume()<1e-7

def test_plate_and_3mf(data):
    tag,_,_,_=data
    text=(v.EX/f'clover_keychain_led_v45_{tag}_parts.forma').read_text()
    parts=v.v33.load(text).visible_solids()
    assert len(parts)==9
    for i,p in enumerate(parts):
        assert abs(p.manifold.bounding_box()[2])<1e-4,p.name
        for q in parts[i+1:]:assert (p.manifold^q.manifold).volume()<1e-5
    with zipfile.ZipFile(v.EX/f'clover_keychain_led_v45_{tag}_parts.3mf') as z:
        model=ET.fromstring(z.read('3D/3dmodel.model'))
        ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
        assert len(model.findall('.//m:build/m:item',ns))==9
