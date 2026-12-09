"""Geometric checks only: PETG release and surface quality require printing."""
from pathlib import Path
import sys, zipfile
from xml.etree import ElementTree as ET
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from forma.run import build
import make_clover_led_v31_ear_support as v31
EX=ROOT/'examples'


def load(text,base):
    r=build(text,base_dir=str(base),analyze_model=False)
    assert r.ok,r.error
    return r


@pytest.fixture(scope='module',params=['center','side'])
def data(request,tmp_path_factory):
    tag=request.param
    base=tmp_path_factory.mktemp(tag)
    text=(EX/f'clover_keychain_led_v31_{tag}_parts.forma').read_text()
    r=load(text,base) # no dependencies beside the scenario
    old=load((EX/f'clover_keychain_led_v30_{tag}_parts.forma').read_text(),base)
    return tag,base,r,old


def test_all_product_geometry_unchanged_and_support_separate(data):
    _,_,r,old=data
    o=r.scene.objects
    original=old.visible_solids()
    assert len(r.visible_solids())==10
    for part in original:
        a,b=part.manifold,o[part.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-6,part.name
        assert (o[v31.SUPPORT].manifold^b).volume()<1e-6,part.name
    assert len(r.glb())>1000


def test_support_gap_contact_stability_and_budget(data):
    tag,_,r,_=data
    o=r.scene.objects
    calculated,foot,walls,ear,meta=v31.support_geometry(o,tag=='side')
    s=o[v31.SUPPORT].manifold
    assert len(s.decompose())==1
    assert (s-calculated).volume()+(calculated-s).volume()<1e-4
    bb=np.asarray(s.bounding_box()).reshape(2,3)
    assert bb[0,2]==pytest.approx(0)
    assert bb[1,2]==pytest.approx(meta['top'])
    assert meta['top']/.2==pytest.approx(round(meta['top']/.2))
    expected=.5 if tag=='side' else .4
    assert meta['gap']==pytest.approx(expected)
    assert (s.translate([0,0,expected-.01])^o[v31.BODY].manifold).volume()<1e-6
    # A slightly taller probe actually meets the ear: not a misplaced dummy support.
    assert (s.translate([0,0,expected+.03])^ear).volume()>.05
    assert foot.area()>10
    assert 30<s.volume()<110
    assert s.slice(.2).area()>s.slice(meta['top']-.05).area()


def test_coupon_portable_connected_and_same_relative_geometry(data):
    tag,base,r,_=data
    coupon=load((EX/f'clover_keychain_led_v31_{tag}_ear_test.forma').read_text(),base)
    assert {o.name for o in coupon.visible_solids()}=={'проба_корпус','проба_опора'}
    o=coupon.scene.objects
    for name in ['проба_корпус','проба_опора']:
        s=o[name].manifold
        assert len(s.decompose())==1
        bb=np.asarray(s.bounding_box()).reshape(2,3)
        assert bb[0,2]==pytest.approx(0,abs=1e-6)
        assert np.all(bb[0,:2]>=-1e-5)
    body,support=o['проба_корпус'].manifold,o['проба_опора'].manifold
    assert (body^support).volume()<1e-6
    assert support.volume()==pytest.approx(r.scene.objects[v31.SUPPORT].manifold.volume(),abs=1e-4)
    gap=.5 if tag=='side' else .4
    assert (body^support.translate([0,0,gap-.01])).volume()<1e-6
    assert (body^support.translate([0,0,gap+.03])).volume()>.05
    assert len(coupon.glb())>1000


@pytest.mark.parametrize('suffix,meshes,builds',[('parts',10,9),('ear_test',2,1)])
def test_3mf_group_preserves_support_location(data,suffix,meshes,builds):
    tag,_,_,_=data
    with zipfile.ZipFile(EX/f'clover_keychain_led_v31_{tag}_{suffix}.3mf') as z:
        root=ET.fromstring(z.read('3D/3dmodel.model'))
    q=lambda n:f'{{{v31.CORE}}}{n}'
    assert root.get('unit')=='millimeter'
    resources=root.find(q('resources'))
    objects=resources.findall(q('object'))
    assert len([o for o in objects if o.find(q('mesh')) is not None])==meshes
    groups=[o for o in objects if o.find(q('components')) is not None]
    assert len(groups)==1
    group=groups[0]
    components=group.find(q('components')).findall(q('component'))
    assert len(components)==2
    nodes={o.get('id'):o for o in objects}
    for component in components:
        assert component.get('objectid') in nodes
        assert component.get('transform') is None # world coordinates retained verbatim
    items=root.find(q('build')).findall(q('item'))
    assert len(items)==builds
    assert sum(i.get('objectid')==group.get('id') for i in items)==1
    group_ids={c.get('objectid') for c in components}
    assert not any(i.get('objectid') in group_ids for i in items)
