"""V47 ring gap checks and strict regression checks of the unmodified mechanism."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v47_thin_stamp_ring as v
from forma.geometry import export_3mf

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param
    text=(v.EX/f'clover_keychain_led_v47_{tag}.forma').read_text()
    result=v.v46.v45.v33.load(text)
    old=v.v46.v45.v33.load((v.EX/f'clover_keychain_led_v46_{tag}.forma').read_text())
    return tag,text,result,old

def test_planar_ring_clearance(data):
    _,_,r,old=data;o=r.scene.objects
    emblem=o['клеймо_профиль'].manifold.project()
    ring=o['рамка_клейма_проф'].manifold.project()
    assert (emblem^ring).area()<1e-7
    assert (emblem.offset(.61,quality=128)^ring).area()<1e-7
    assert (old.scene.objects['рамка_клейма_проф'].manifold.project()^emblem).area()>.001
    bounds=o['рамка_клейма'].manifold.bounding_box()
    assert bounds[3]-bounds[0]==pytest.approx(18.2,abs=1e-5)
    assert v.OUTER_R-v.INNER_R==pytest.approx(.30)
    assert (o['рамка_клейма'].manifold^o['крышка_клевера'].manifold).volume()<1e-6

def test_only_ring_and_lid_changed(data):
    _,text,r,old=data
    assert 'import file=' not in text
    assert len(r.visible_solids())==9
    for p in r.visible_solids():
        assert len(p.manifold.decompose())==1,p.name
        if p.name=='крышка_клевера':continue
        a=p.manifold;b=old.scene.objects[p.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5,p.name
    assert len(export_3mf(r.visible_solids()))>1000
    # Compare the lid difference to the union of exactly the two stamp-ring cutters.
    a=r.scene.objects['крышка_клевера'].manifold
    b=old.scene.objects['крышка_клевера'].manifold
    cutters=r.scene.objects['рамка_клейма'].manifold+old.scene.objects['рамка_клейма'].manifold
    assert ((a-b)-cutters).volume()+((b-a)-cutters).volume()<1e-5

def test_slider_is_not_silently_strengthened(data):
    _,_,r,old=data
    for n in ['ползунок','щель','юбка_внутренняя','перемычка_главная']:
        a=r.scene.objects[n].manifold;b=old.scene.objects[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5
    bounds=r.scene.objects['юбка_внутренняя'].manifold.bounding_box()
    assert bounds[4]-bounds[1]==pytest.approx(3.80)
    assert (3.80-3.50)/2==pytest.approx(.15)

def test_files_and_plate(data):
    tag,text,_,_=data
    assert text==v.prepare(tag)
    plate=(v.EX/f'clover_keychain_led_v47_{tag}_parts.forma').read_text()
    parts=v.v46.v45.v33.load(plate).visible_solids()
    assert len(parts)==9
    for i,p in enumerate(parts):
        assert abs(p.manifold.bounding_box()[2])<1e-4
        for q in parts[i+1:]:assert (p.manifold^q.manifold).volume()<1e-5
    with zipfile.ZipFile(v.EX/f'clover_keychain_led_v47_{tag}_parts.3mf') as z:
        model=ET.fromstring(z.read('3D/3dmodel.model'))
        ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
        assert len(model.findall('.//m:build/m:item',ns))==9
