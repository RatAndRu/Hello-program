"""V30 thin cases, petal separation, diamond and redesigned coils, not a certification of plastic springs."""
from pathlib import Path
import json
import sys
import zipfile
from xml.etree import ElementTree as ET

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.run import build
import make_clover_led_v23_coil as v23
import make_clover_led_v30_single as v30
from make_clover_led_v22_standalone import standalone

EX = ROOT / 'examples'
HEARTS = ['лист_'+ru for ru,_,_ in v23.PETALS]
PARTS = ['корпус_клевера','крышка_клевера','ползунок','винт_левый','винт_правый'] + HEARTS


def load(text, base):
    result = build(text, base_dir=str(base), analyze_model=False)
    assert result.ok, result.error
    return result


@pytest.fixture(scope='module', params=['center','side'])
def data(request, tmp_path_factory):
    tag = request.param
    base = tmp_path_factory.mktemp(tag)
    text = (EX/f'clover_keychain_led_v30_{tag}.forma').read_text(encoding='utf-8')
    # This directory intentionally has no reference electronics files.
    result = load(text, base)
    assert len(result.glb()) > 100
    assert {s.name for s in result.visible_solids()} == set(PARTS)
    ref = load(v30.build_reference(tag == 'side'), EX)
    return tag, base, text, result.scene.objects, ref.scene.objects


def bounds(obj):
    return np.asarray(obj.manifold.bounding_box()).reshape(2,3)


def test_connected_and_rest_clearances(data):
    _, _, _, o, ref = data
    for n in PARTS:
        assert o[n].manifold.volume() > 0
        assert len(o[n].manifold.decompose()) == 1, n
    for i,n in enumerate(HEARTS):
        h = o[n].manifold
        assert (h ^ o['корпус_клевера'].manifold).volume() < 1e-5
        for other in HEARTS[i+1:] + ['ползунок','крышка_клевера']:
            assert (h ^ o[other].manifold).volume() < 1e-5, (n,other)
        for other in ['макет_отсека','макет_LED','макет_резистора','макет_условного_рычага']:
            assert (h ^ ref[other].manifold).volume() < 1e-5, (n,other)

def test_click_travel_and_no_spring_hardware_collision(data):
    tag, base, _, _, _ = data
    reference = v30.build_reference(tag == 'side')
    curve = []
    for p in [0,.25,.5,.75,1]:
        o = load(reference.replace('param press_top=0 ',f'param press_top={p} '),EX).scene.objects
        heart, body = o['лист_верх'].manifold, o['корпус_клевера'].manifold
        assert len(heart.decompose()) == 1
        spring = o['пружины_верх'].manifold.translate([0,-.5,-.7])
        assert (spring ^ body).volume() < 1e-5
        for other in ['ползунок','макет_отсека','макет_LED','макет_условного_рычага'] + HEARTS[1:]:
            assert (heart ^ o[other].manifold).volume() < 1e-5, (p,other)
        curve.append((heart ^ body).volume())
    assert curve[0] < 1e-5
    assert curve[3] > curve[4] > curve[0]
    assert curve[3] > curve[2]
    # Diagnostic is a temporary test artifact, not a checked-in claim of real contact force.
    (base/'travel.json').write_text(json.dumps(curve))

def test_retaining_flange_and_stop(data):
    _, _, _, o, _ = data
    rim = o['кайма'].manifold.translate([0,-v23.INWARD,-.7])
    body = o['корпус_клевера'].manifold
    for travel in [0,.4,.8,.85]:
        assert (rim.translate([0,0,-travel]) ^ body).volume() < 1e-5
    assert (rim.translate([0,0,-.9]) ^ body).volume() > .15
    assert (rim.translate([0,0,.4]) ^ body).volume() < 1e-5
    assert (rim.translate([0,0,.5]) ^ body).volume() > .8

def test_slider_at_both_endpoints(data):
    _, base, text, _, _ = data
    for p in [-1,1]:
        o = load(text.replace('param slider_pos=0 ',f'param slider_pos={p} '),base).scene.objects
        slider = o['ползунок'].manifold
        for name in ['корпус_клевера','крышка_клевера'] + HEARTS:
            assert (slider ^ o[name].manifold).volume() < 1e-5, (p,name)

def test_plate_portable_and_3mf(data):
    tag, base, _, _, _ = data
    text = (EX/f'clover_keychain_led_v30_{tag}_parts.forma').read_text()
    r = load(text,base)
    assert len(r.glb()) > 100
    assert {s.name for s in r.visible_solids()} == {n for n in r.scene.objects if n.startswith('на_столе_')}
    parts = {n:o for n,o in r.scene.objects.items() if n.startswith('на_столе_')}
    assert len(parts) == 9
    for n,o in parts.items():
        bb = bounds(o)
        assert np.all(bb[0] >= -1e-5), n
        assert abs(bb[0,2]) < 1e-5, n
        assert bb[1,0] <= 170 and bb[1,1] <= 120, n
        assert len(o.manifold.decompose()) == 1, n
    vals = list(parts.values())
    for i,a in enumerate(vals):
        for b in vals[i+1:]:
            assert (a.manifold ^ b.manifold).volume() < 1e-6
    with zipfile.ZipFile(EX/f'clover_keychain_led_v30_{tag}_parts.3mf') as z:
        model = ET.fromstring(z.read('3D/3dmodel.model'))
    assert model.attrib['unit'] == 'millimeter'
    ns = {'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
    assert len(model.findall('m:build/m:item',ns)) == 9

def test_eyelet_centered_and_no_battery_collision(data):
    _, _, _, o, ref=data
    case_mid=bounds(o['корпус_клевера'])[:,2].mean()
    eye_mid=bounds(o['кольцо_ушка'])[:,2].mean()
    assert eye_mid==pytest.approx(case_mid,abs=1e-6)
    for name in ['макет_отсека','макет_резистора']:
        assert (o['корпус_клевера'].manifold^ref[name].manifold).volume()<1e-4


def test_enlarged_slider_oval_swept_envelope_and_lid_pockets(data):
    import manifold3d as m
    _, _, _, o, _=data
    oval=o['дорожка'].manifold.slice(-7.5)
    lid=o['крышка_заг'].manifold.slice(-7.5)
    assert (o['щель'].manifold.slice(-7.5)-oval).area()<1e-5
    assert (oval.offset(.4)-lid).area()<1e-5
    for x in [-1.2,0,1.2]:
        handle=m.CrossSection([v30.v29.geom.ellipse(6.2,2.65,x=x,y=15.4)])
        assert (handle.offset(.15)-oval).area()<1e-5
    for n in ['стрелка_лев','стрелка_прав']:
        assert (o[n].manifold.slice(-7.5)^oval.offset(.4)).area()<1e-5
    # The inherited ~3.93 mm³ holder/lid collision is now removed.
    assert (o['крышка_клевера'].manifold^o['корпус_клевера'].manifold).volume()<1e-5
    assert bounds(o['ручка_овал'])[1,0]-bounds(o['ручка_овал'])[0,0]==pytest.approx(12.4)
    assert bounds(o['ручка_овал'])[1,1]-bounds(o['ручка_овал'])[0,1]==pytest.approx(5.3)


def test_all_hearts_pressed_clear_electronics_and_each_other(data):
    tag, _, text, _, _=data
    for p in [.5,1]:
        source=v30.build_reference(tag=='side')
        for n in ['top','right','bottom','left']:
            source=source.replace(f'param press_{n}=0 ',f'param press_{n}={p} ')
        o=load(source,EX).scene.objects
        for i,n in enumerate(HEARTS):
            h=o[n].manifold
            assert len(h.decompose())==1
            for other in HEARTS[i+1:]+['макет_отсека','макет_LED','макет_резистора','макет_условного_рычага','ползунок']:
                assert (h^o[other].manifold).volume()<1e-5,(p,n,other)



def test_flush_diamond_and_branch_floors(data):
    tag, _, _, o, _=data
    sec=v30.outline()
    body=o['корпус_клевера'].manifold
    witness=(sec.offset(-.47)-sec.offset(-1.02)).extrude(12).translate([0,0,-7.8])^o['ромб_ушка_маска'].manifold
    assert witness.volume()>5
    assert (witness-body).volume()<1e-5
    assert (o['ромб_опора'].manifold-o['внешний_контур_v27'].manifold).volume()<1e-5
    assert bounds(o['ромб_ушка_проф'])[1,1]-bounds(o['ромб_ушка_проф'])[0,1]==pytest.approx(10.8)
    assert bounds(o['ромб_ушка_маска'])[:,2].mean()==pytest.approx(bounds(o['кольцо_ушка'])[:,2].mean())
    # Nothing added outside the original exterior, unlike the rejected V28 pad.
    added=body-o['корпус_до_декора'].manifold
    assert (added-o['внешний_контур_v27'].manifold).volume()<1e-5
    assert bounds(o['корпус_клевера'])[1,2]-bounds(o['корпус_клевера'])[0,2]==pytest.approx(11.8 if tag=='side' else 12)
    inner=sec.offset(-.47).extrude(12).translate([0,0,-7.8])
    for i in range(1,5):
        face=o[f'межлист_лицо_{i}'].manifold
        floor=face.translate([0,0,-.5])^inner
        assert (floor-body).volume()<1e-5
        if tag=='center':
            assert (face^o['канавка_LED'].manifold).volume()>.2
        assert (o[f'межлист_крышка_{i}'].manifold^o['крышка_до_декора'].manifold).volume()>.35
    # Exact old single-line profile, rather than another new ornament.
    import make_clover_led_v28_contours as v28
    a,b=v30.seam_section(),v28.seam_section()
    assert (a-b).area()+(b-a).area()<1e-8


def test_v29_mechanics_and_diamond_unchanged(data):
    tag, base, _, o, _=data
    old=load((EX/f'clover_keychain_led_v29_{tag}.forma').read_text(),base).scene.objects
    for name in HEARTS+['ползунок','винт_левый','винт_правый','ромб_опора','ромб_ушка','колодец_винта_п','пружины_покой']:
        a,b=o[name].manifold,old[name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5,name
