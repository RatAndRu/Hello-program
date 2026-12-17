"""Fork footprint/working-face regression; not a strength certification."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v48_tidy_fork as v
from forma.geometry import export_3mf

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param;t=(v.EX/f'clover_keychain_led_v48_{tag}.forma').read_text()
    r=v.load(t);old=v.load((v.EX/f'clover_keychain_led_v47_{tag}.forma').read_text())
    return tag,t,r,old

def test_fork_inside_oval_and_grip_retained(data):
    _,_,r,old=data;o=r.scene.objects
    limit=o['огибающая_вилки'].manifold.project()
    a=o['вилка'].manifold;b=old.scene.objects['вилка'].manifold
    assert (a.project()-limit).area()<1e-6
    assert (a-b).volume()<1e-6
    assert (b-a).volume()>.1
    # Inner working faces and broad strips beside them remain at their exact V47 location.
    m=v.v47.v46.m
    for x in [2.55,4.20]:
        strip=m.Manifold.cube([.25,1.5,5.05]).translate([x,13.75,-5.88])
        assert (strip-a).volume()<1e-6
    right=a.slice(-3).to_polygons()
    areas=[]
    for poly in right:
        area=abs(sum(poly[i-1][0]*poly[i][1]-poly[i][0]*poly[i-1][1] for i in range(len(poly)))/2)
        areas.append(area)
    assert len(areas)==2
    assert min(areas)>1.6,areas
    assert o['вилка'].manifold.bounding_box()[5]==pytest.approx(-.8)

def test_only_slider_changed(data):
    tag,t,r,old=data
    assert t==v.prepare(tag)
    parts=r.visible_solids();assert len(parts)==9
    for p in parts:
        assert len(p.manifold.decompose())==1,p.name
        a=p.manifold;b=old.scene.objects[p.name].manifold
        if p.name!='ползунок':assert (a-b).volume()+(b-a).volume()<1e-5,p.name
        else:
            assert (a-b).volume()<1e-5
            assert (b-a).volume()>.1
    for n in ['юбка_внутренняя','перемычка_главная','переход_наружный','щель']:
        a=r.scene.objects[n].manifold;b=old.scene.objects[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5
    assert len(export_3mf(parts))>1000

def test_full_slider_travel(data):
    _,_,r,_=data;o=r.scene.objects
    for dx in np.linspace(-1.2,1.2,25):
        a=o['ползунок'].manifold.translate([float(dx),0,0])
        assert (a^o['корпус_клевера'].manifold).volume()<1e-5
        assert (a^o['крышка_клевера'].manifold).volume()<1e-5
        assert (a.translate([0,0,-.8])^o['крышка_клевера'].manifold).volume()>.01
        assert (a.translate([0,0,.9])^o['крышка_клевера'].manifold).volume()>.01

def test_plate(data):
    tag,_,_,_=data
    p=v.EX/f'clover_keychain_led_v48_{tag}_parts.forma'
    parts=v.load(p.read_text()).visible_solids();assert len(parts)==9
    for i,a in enumerate(parts):
        assert abs(a.manifold.bounding_box()[2])<1e-4
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:
        root=ET.fromstring(z.read('3D/3dmodel.model'))
        ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
        assert len(root.findall('.//m:build/m:item',ns))==9
