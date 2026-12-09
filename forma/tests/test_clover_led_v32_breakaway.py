"""Geometry of an intentionally bonded sacrificial seam; NOT a release-force test."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v32_breakaway as v32
from forma.run import build
EX=ROOT/'examples'


def load(text,base):
    r=build(text,base_dir=str(base),analyze_model=False)
    assert r.ok,r.error
    return r


@pytest.fixture(scope='module',params=['center','side'])
def data(request,tmp_path_factory):
    tag=request.param;base=tmp_path_factory.mktemp(tag)
    r=load((EX/f'clover_keychain_led_v32_{tag}_parts.forma').read_text(),base)
    old=load((EX/f'clover_keychain_led_v30_{tag}_parts.forma').read_text(),base)
    return tag,base,r,old


def test_unchanged_product_and_fused_support(data):
    _,_,r,old=data;o=r.scene.objects
    assert len(r.visible_solids())==9
    body=o[v32.BODY].manifold;support=o[v32.SUPPORT].manifold;fused=o[v32.FUSED].manifold
    for part in old.visible_solids():
        a,b=part.manifold,o[part.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-6,part.name
        if part.name!=v32.BODY:assert (support^b).volume()<1e-6
    assert ((body+support)-fused).volume()+(fused-(body+support)).volume()<1e-6
    assert len(fused.decompose())==1
    assert len(support.decompose())==1
    assert len(r.glb())>1000


def test_five_discrete_contact_necks_no_air_gap(data):
    tag,_,r,_=data;o=r.scene.objects
    _,ear,sites,report=v32.layout(o,tag=='side')
    assert report['count']==len(sites)==5
    s=o[v32.SUPPORT].manifold
    contact=s^o[v32.BODY].manifold
    assert len(contact.decompose())==5
    assert contact.volume()==pytest.approx(5*.48*.48*.02,abs=1e-6)
    assert (contact-ear).volume()<1e-6
    assert len(s.slice(1).decompose())==5 # sparse posts, not a cylindrical wall
    assert len(s.slice(report['underside']-.01).decompose())==5
    assert s.slice(report['underside']-.01).area()==pytest.approx(5*.48*.48,abs=1e-6)
    bb=np.asarray(s.bounding_box()).reshape(2,3)
    assert bb[0,2]==pytest.approx(0)
    assert bb[1,2]==pytest.approx(report['underside']+.02)
    assert 20<s.volume()<50
    assert s.slice(.2).area()>s.slice(1).area()*2
    for i in range(5):
        tip=o[f'шейка_{i}'].manifold
        assert (tip^ear).volume()>0
        assert len((o[f'столб_{i}'].manifold+o[f'скос_{i}'].manifold+tip).decompose())==1
        assert o[f'скос_{i}'].manifold.slice(report['neck_base']-.001).area()<.24


def test_coupon_one_connected_object_same_contact_geometry(data):
    tag,base,r,_=data
    c=load((EX/f'clover_keychain_led_v32_{tag}_ear_test.forma').read_text(),base)
    parts=c.visible_solids();assert len(parts)==1
    s=parts[0].manifold
    assert len(s.decompose())==1
    assert np.asarray(s.bounding_box())[2]==pytest.approx(0,abs=1e-6)
    assert len(c.glb())>1000
    # The coupon crops the fused original, so all five exact contacts remain in the crop.
    _,_,_,report=v32.layout(r.scene.objects,tag=='side')
    before=s.slice(report['underside']-.01)
    assert before.area()>5*.48*.48


@pytest.mark.parametrize('suffix,count',[('parts',9),('ear_test',1)])
def test_3mf_true_fused_mesh_not_floating_group(data,suffix,count):
    tag,_,_,_=data
    with zipfile.ZipFile(EX/f'clover_keychain_led_v32_{tag}_{suffix}.3mf') as z:
        root=ET.fromstring(z.read('3D/3dmodel.model'))
    ns={'m':v32.v31.CORE}
    assert root.get('unit')=='millimeter'
    nodes=root.findall('m:resources/m:object',ns)
    assert len(nodes)==count
    assert all(n.find('m:mesh',ns) is not None for n in nodes)
    assert len(root.findall('m:build/m:item',ns))==count
