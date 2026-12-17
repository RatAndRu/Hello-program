"""Geometric checks only: no fatigue, strength or snap-force certification."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import manifold3d as m
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from forma.run import build
EX=ROOT/'examples'
HEARTS=['лист_'+n for n in ['верх','право','низ','лево']]


def load(text,base):
    r=build(text,base_dir=str(base),analyze_model=False)
    assert r.ok,r.error
    return r


def box(size,at):
    return m.Manifold.cube(size).translate([at[0]-size[0]/2,at[1]-size[1]/2,at[2]])


@pytest.fixture(scope='module',params=['center','side'])
def data(request,tmp_path_factory):
    tag=request.param;base=tmp_path_factory.mktemp(tag)
    text=(EX/f'clover_keychain_led_v44_{tag}_parts.forma').read_text()
    r=load(text,base)
    old=load((EX/f'clover_keychain_led_v43_{tag}_parts.forma').read_text(),base)
    return tag,base,text,r,old


def test_ear_and_nonmechanical_parts_frozen(data):
    tag,_,_,r,old=data;o=r.scene.objects;p=old.scene.objects
    assert len(r.visible_solids())==9
    for n in ['кольцо_ушка','ушко','наплыв_плавный','отверстие_сегмента','ромб_ушка','крышка_клевера','ползунок']:
        a,b=o[n].manifold,p[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-7,n
    for obj in old.visible_solids():
        if obj.name=='на_столе_body_face_on_bed':continue
        a,b=obj.manifold,o[obj.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-7,obj.name
    before=p['корпус_клевера'].manifold;after=o['корпус_клевера'].manifold
    assert (before-after).volume()<1e-7
    assert 15<(after-before).volume()<80
    assert len(after.decompose())==1
    # Actual ear neighborhood in the final body is identical, not merely an unchanged helper.
    sign=-1 if tag=='side' else 1
    window=box([19,10,14],[0,sign*25,-8])
    assert ((after-before)^window).volume()<1e-7


def test_backed_fixed_click_wall_and_original_contact_faces(data):
    _,_,_,r,old=data;o=r.scene.objects;p=old.scene.objects
    body=o['корпус_клевера'].manifold;oldbody=p['корпус_клевера'].manifold
    add=body-oldbody
    # Support at both lateral ends is embedded into the old floor, not attached only to the old tooth.
    wall=o['опора_щелчка_мест'].manifold
    for x in [-2.2,2.2]:
        anchor=box([.5,.6,.35],[x,13.5,.25])
        assert (wall^oldbody^anchor).volume()>.02
    assert (o['усиление_щелчков'].manifold-oldbody).volume()>8
    guard=box([2.6,1.1,2.2],[0,12.2,1.1])
    for d,angle in [('верх',0),('право',-90),('низ',180),('лево',90)]:
        n='зацеп_корпус_'+d
        assert (o[n].manifold-p[n].manifold).volume()+(p[n].manifold-o[n].manifold).volume()<1e-7
        assert (add^guard.rotate([0,0,angle])).volume()<1e-7
    assert len((oldbody+o['усиление_щелчков'].manifold).decompose())==1


def test_hearts_and_working_moving_teeth_unchanged(data):
    _,_,_,r,old=data;o=r.scene.objects;p=old.scene.objects
    for n in HEARTS+['ножка_щелчка']:
        before=p[n].manifold;after=o[n].manifold
        assert (after-before).volume()+(before-after).volume()<1e-7
        assert len(after.decompose())==1
    # The support overlaps the surviving fixed tooth above its root, not just the floor.
    tooth=o['зацеп_корпус_верх'].manifold ^ p['корпус_клевера'].manifold
    slab=box([8,5,.4],[0,13,1.1])
    assert (tooth ^ o['стенка_опоры_щелчка'].manifold ^ slab).volume()>.05


def test_retention_clip_roots_not_free_tips(data):
    _,_,_,r,old=data;o=r.scene.objects;p=old.scene.objects;b=p['корпус_клевера'].manifold
    root=o['усиление_креплений_корпуса'].manifold
    assert len((root+b).decompose())==1
    assert (root-b).volume()>5
    for n in ['корень_отсека_п','корень_отсека_п2','корень_отсека_л','корень_отсека_л2']:
        a=o[n].manifold
        assert (a-b).volume()>1
        assert (a^b).volume()>5
    # Long lower beams and working retaining teeth are not thickened/bridged.
    assert (root^box([40,12,6],[0,9.5,-7.6])).volume()<1e-7
    for n in ['зуб_отсека_п','зуб_отсека_п2','балка_отсека_п','балка_отсека_п2']:
        a,b=o[n].manifold,p[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-7


def test_led_roots_keep_channel_and_free_beams(data):
    tag,_,_,r,old=data;o=r.scene.objects;p=old.scene.objects;b=p['корпус_клевера'].manifold
    root=o['усиление_LED'].manifold
    assert (root-b).volume()>.2
    assert (root^b).volume()>1
    assert len((root+b).decompose())==1
    if tag=='center':
        assert (root^box([14,8,3],[0,0,-.4])).volume()<1e-7
        names=['LED_буртик_вырез','LED_сквозное']
        a,b=o['зуб_LED_п'].manifold,p['зуб_LED_п'].manifold
    else:
        local=root.translate([0,0,1.9]).rotate([0,-90,0]).translate([0,0,-1.9])
        assert (local^box([12,2,8],[0,19.6,-5])).volume()<1e-7
        names=['LED_канал']
        a,b=o['LED_зуб_п'].manifold,p['LED_зуб_п'].manifold
    assert (a-b).volume()+(b-a).volume()<1e-7
    for n in names:assert (o['усиление_всех_корней'].manifold^o[n].manifold).volume()<1e-7
    for n in ['D_вырез','камера']:
        assert (o['усиление_всех_корней'].manifold^o[n].manifold).volume()<1e-7


def test_clearances_at_sampled_motion(data):
    _,base,text,_,_=data
    for press in [0,.25,.5,.75,1]:
        t=text
        for d in ['top','right','bottom','left']:t=t.replace(f'param press_{d}=0 ',f'param press_{d}={press} ')
        t=t.replace('param slider_pos=0 ',f'param slider_pos={2*press-1} ')
        o=load(t,base).scene.objects
        reinforcement=o['усиление_всех_корней'].manifold
        for n in HEARTS+['ползунок','крышка_клевера']:
            assert (reinforcement^o[n].manifold).volume()<1e-6,(press,n)


def test_print_plate_and_coupon(data):
    tag,base,_,r,_=data;o=r.scene.objects;parts=r.visible_solids()
    for i,a in enumerate(parts):
        bb=np.asarray(a.manifold.bounding_box()).reshape(2,3)
        assert abs(bb[0,2])<1e-6
        assert np.all(bb[0,:2]>=0) and bb[1,0]<=170 and bb[1,1]<=120
        assert len(a.manifold.decompose())==1
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-6
    stamp=o['клеймо'].manifold.slice(-7.5).translate([73.67,24.89])
    assert (stamp^o['на_столе_lid'].manifold.slice(.05)).area()<1e-6
    c=load((EX/f'clover_keychain_led_v44_{tag}_click_test.forma').read_text(),base)
    assert len(c.visible_solids())==1
    a=c.visible_solids()[0].manifold
    assert len(a.decompose())==1
    assert abs(a.bounding_box()[2])<1e-6
    assert len(c.glb())>1000
    for suffix,count in [('parts',9),('click_test',1)]:
        with zipfile.ZipFile(EX/f'clover_keychain_led_v44_{tag}_{suffix}.3mf') as z:
            model=ET.fromstring(z.read('3D/3dmodel.model'))
        ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
        assert model.get('unit')=='millimeter'
        assert len(model.findall('m:build/m:item',ns))==count
