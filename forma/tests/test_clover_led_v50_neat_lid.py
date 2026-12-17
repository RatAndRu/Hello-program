"""V50 lid spacing, round slot, full slider motion; not physical print validation."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v50_neat_lid as v
from forma.geometry import export_3mf

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param;text=(v.EX/f'clover_keychain_led_v50_{tag}.forma').read_text()
    r=v.load(text);old=v.load((v.EX/f'clover_keychain_led_v49_{tag}.forma').read_text())
    return tag,text,r,old

def test_arrows_unmoved_and_separated(data):
    _,_,r,old=data;o=r.scene.objects
    road=o['дорожка'].manifold.project();slot=o['щель'].manifold.project()
    assert road.bounds()[2]-road.bounds()[0]==pytest.approx(15.2,abs=1e-5)
    assert (slot.offset(.19,quality=128)-road).area()<1e-6
    for n in ['стрелка_лев','стрелка_прав']:
        a=o[n].manifold;b=old.scene.objects[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-7
        shape=a.project()
        assert (road.offset(1.19,quality=128)^shape).area()<1e-7
        assert (road.offset(1.21,quality=128)^shape).area()>1e-6
        assert (slot.offset(1.50,quality=128)^shape).area()<1e-7

def test_rounded_slot_and_ring(data):
    _,_,r,old=data;o=r.scene.objects
    a=o['щель_защёлок'].manifold.project();b=old.scene.objects['щель_защёлок'].manifold.project()
    assert (a-b).area()<1e-7
    assert (b-a).area()>.03
    emblem=o['клеймо_профиль'].manifold.project();ring=o['рамка_клейма_проф'].manifold.project()
    assert (emblem.offset(.71,quality=128)^ring).area()<1e-7
    assert ring.bounds()[2]-ring.bounds()[0]==pytest.approx(18.20,abs=1e-5)
    expected=v.m.CrossSection.circle(9.1,256)-v.m.CrossSection.circle(8.9,256)
    # Stored .forma contours are rounded to six decimals; area error scales
    # with both circumferences. This tolerance is far below a 0.001-mm width change.
    assert (ring-expected).area()+(expected-ring).area()<1e-4

def test_full_motion_and_stops(data):
    _,_,r,_=data;o=r.scene.objects
    lid=o['крышка_клевера'].manifold;body=o['корпус_клевера'].manifold
    for dx in np.linspace(-1.2,1.2,25):
        a=o['ползунок'].manifold.translate([float(dx),0,0])
        assert (a^lid).volume()<1e-5,dx
        assert (a^body).volume()<1e-5,dx
        assert (a.translate([0,0,-.8])^lid).volume()>.01
        assert (a.translate([0,0,.9])^lid).volume()>.01

def test_only_lid_changes_and_exports(data):
    tag,text,r,old=data
    assert text==v.prepare(tag)
    assert 'import file=' not in text
    parts=r.visible_solids();assert len(parts)==9
    for obj in parts:
        assert len(obj.manifold.decompose())==1,obj.name
        if obj.name=='крышка_клевера':continue
        a=obj.manifold;b=old.scene.objects[obj.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5,obj.name
    assert len(export_3mf(parts))>1000

def test_plate(data):
    tag,_,_,_=data;p=v.EX/f'clover_keychain_led_v50_{tag}_parts.forma'
    parts=v.load(p.read_text()).visible_solids();assert len(parts)==9
    for i,a in enumerate(parts):
        assert abs(a.manifold.bounding_box()[2])<1e-4,a.name
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:
        root=ET.fromstring(z.read('3D/3dmodel.model'))
        ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
        assert len(root.findall('.//m:build/m:item',ns))==9
