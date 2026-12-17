"""Ear-root regression, diamond backing and moving-heart clearance; no strength claim."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v51_ear_floor as v
from forma.geometry import export_3mf

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param;t=(v.EX/f'clover_keychain_led_v51_{tag}.forma').read_text()
    r=v.load(t);old=v.load((v.EX/f'clover_keychain_led_v50_{tag}.forma').read_text())
    return tag,t,r,old

def test_diamond_floor_continuous_and_symmetric(data):
    tag,_,r,_=data;o=r.scene.objects;b=o['корпус_клевера'].manifold
    if tag=='side':b=b.rotate([0,0,180])
    mid=-1.8 if tag=='center' else -1.9
    outer=np.array([[-8.5,0],[0,-5.4],[8.5,0],[0,5.4]])
    inner=np.array([[-7.8,0],[0,-4.8],[7.8,0],[0,4.8]])
    # Not just the centerline: probe five tracks across the whole groove width.
    for f in [.05,.25,.5,.75,.95]:
        p=inner*(1-f)+outer*f
        for k in range(4):
            for t in np.linspace(0,1,81):
                x,z=p[k]*(1-t)+p[(k+1)%4]*t;z+=mid
                hits=b.ray_cast([float(x),30,float(z)],[float(x),15,float(z)])
                assert hits,(x,z)
                floor=hits[0].position[1]-(hits[1].position[1] if len(hits)>1 else 15)
                assert floor>.80,(x,z,f,floor)
    window=v.m.Manifold.cube([19,10,13]).translate([-9.5,19,-8])
    part=b^window;ref=part.mirror([1,0,0])
    assert (part-ref).volume()+(ref-part).volume()<1e-5
    assert (o['ромб_канавка_v51'].manifold^o['корпус_клевера'].manifold).volume()<1e-5

def test_motion_and_other_parts_unchanged(data):
    _,_,r,old=data;o=r.scene.objects;body=o['корпус_клевера'].manifold
    for n in ['крышка_клевера','ползунок','винт_левый','винт_правый']+v.v50.v49.v45.HEARTS:
        a=o[n].manifold;b=old.scene.objects[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5,n
    for n in v.v50.v49.v45.HEARTS:
        for d in np.linspace(0,.85,18):
            assert (o[n].manifold.translate([0,0,-float(d)])^body).volume()<1e-5,(n,d)
    for d in np.linspace(-1.2,1.2,25):
        assert (o['ползунок'].manifold.translate([float(d),0,0])^body).volume()<1e-5
    # Preserve the accepted bore and taper, not a new ring or pedestal.
    assert (o['отверстие_сегмента'].manifold^body).volume()<1e-5
    for n in ['огибающая_сужения','отверстие_сегмента','ромб_ушка_маска']:
        a=o[n].manifold;b=old.scene.objects[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5

def test_export_and_localized_change(data):
    tag,text,r,old=data;parts=r.visible_solids()
    assert 'зазор_каймы_у_ушка' not in r.scene.objects
    assert 'import file=' not in text
    assert len(parts)==9
    for p in parts:assert len(p.manifold.decompose())==1,p.name
    assert len(export_3mf(parts))>1000
    sign=-1 if tag=='side' else 1
    zone=v.m.Manifold.cube([20,15,14]).translate([-10,15 if sign>0 else -30,-8])
    a=r.scene.objects['корпус_клевера'].manifold;b=old.scene.objects['корпус_клевера'].manifold
    assert ((a-b)-zone).volume()+((b-a)-zone).volume()<1e-4

def test_plate(data):
    tag,_,_,_=data;p=v.EX/f'clover_keychain_led_v51_{tag}_parts.forma'
    parts=v.load(p.read_text()).visible_solids();assert len(parts)==9
    for i,a in enumerate(parts):
        assert abs(a.manifold.bounding_box()[2])<1e-4,a.name
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:
        root=ET.fromstring(z.read('3D/3dmodel.model'));ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
        assert len(root.findall('.//m:build/m:item',ns))==9
