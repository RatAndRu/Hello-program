"""V28 thin cases, petal separation, diamond and redesigned coils, not a certification of plastic springs."""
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
import make_clover_led_v28_contours as v28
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
    text = (EX/f'clover_keychain_led_v28_{tag}.forma').read_text(encoding='utf-8')
    # This directory intentionally has no reference electronics files.
    result = load(text, base)
    assert len(result.glb()) > 100
    assert {s.name for s in result.visible_solids()} == set(PARTS)
    ref = load(v28.build_reference(tag == 'side'), EX)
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
    reference = v28.build_reference(tag == 'side')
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

def test_full_ring_has_complete_floor_no_missing_sectors(data):
    tag, _, _, o, _ = data
    assert 'канавка_сердца' not in o
    assert 'дно_канавки' not in o
    cutter=o['канавка_LED'].manifold
    actual=cutter ^ o['корпус_перед_LED_канавкой'].manifold
    # The cutter overtravels the surface by .1; all .4 mm of actual depth must exist.
    assert actual.volume() == pytest.approx(cutter.volume()*.8,abs=1e-5)
    assert (o['LED_дно'].manifold-o['корпус_клевера'].manifold).volume() < 1e-5
    bb=np.asarray(actual.bounding_box()).reshape(2,3)
    axis=1 if tag=='side' else 2
    assert bb[1,axis]-bb[0,axis] == pytest.approx(.4)
    assert len(o['корпус_клевера'].manifold.decompose())==1
    if tag=='center':
        assert bounds(o['LED_пояс'])[1,2]==pytest.approx(4.2)
        assert bounds(o['LED_дно'])[1,2]-bounds(o['LED_дно'])[0,2]==pytest.approx(.8)

def test_reference_led_and_retaining_teeth(data):
    tag, _, _, _, ref = data
    body=ref['корпус_клевера'].manifold
    led=ref['макет_LED_целый' if tag=='center' else 'макет_LED'].manifold
    assert (led^body).volume()<1e-4
    if tag=='center':
        left,right=ref['лапка_LED_л'].manifold,ref['лапка_LED_п'].manifold
        assert (left-right.mirror([1,0,0])).volume()<1e-5
        clips=left+right
        # Nominal wire ends remain clear and seated LED does not interpenetrate.
        assert (led^clips).volume()<1e-5
        for dz in [-4,-3,-2,-1,-.5,-.2]:
            moved=led.translate([0,0,dz])
            # Along this sampled insertion path ONLY the snap teeth obstruct it.
            assert (moved^(body-clips)).volume()<1e-5
        assert (led.translate([0,0,-.2])^clips).volume()>.02
        assert (led.translate([0,0,.2])^body).volume()>.005
        for dz in [0,.1,.2,.5]:
            # This does not claim feasible tooth deflection, only proper stop placement.
            assert (led.translate([0,0,dz])^clips).volume()<1e-5

def test_slider_at_both_endpoints(data):
    _, base, text, _, _ = data
    for p in [-1,1]:
        o = load(text.replace('param slider_pos=0 ',f'param slider_pos={p} '),base).scene.objects
        slider = o['ползунок'].manifold
        for name in ['корпус_клевера','крышка_клевера'] + HEARTS:
            assert (slider ^ o[name].manifold).volume() < 1e-5, (p,name)

def test_plate_portable_and_3mf(data):
    tag, base, _, _, _ = data
    text = (EX/f'clover_keychain_led_v28_{tag}_parts.forma').read_text()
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
    with zipfile.ZipFile(EX/f'clover_keychain_led_v28_{tag}_parts.3mf') as z:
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


def test_thickness_and_spring_redesign(data):
    tag, _, text, o, ref = data
    assert text == standalone(v28.build_reference(tag=='side')).replace('АВТОНОМНАЯ V22','АВТОНОМНАЯ V28')
    bb=bounds(o['корпус_клевера'])
    assert bb[1,2]-bb[0,2] == pytest.approx(11.8 if tag=='side' else 12)
    assert v28.WIRE==1.2 and v28.TURNS==2
    assert v28.PITCH-v28.WIRE==pytest.approx(.6)
    assert v28.PITCH-.85/v28.TURNS-v28.WIRE==pytest.approx(.175)
    assert not any(n.startswith(('пята_','шейка_пружины_','лоза_')) for n in o)
    for name in PARTS:
        assert np.allclose(bounds(o[name]),bounds(ref[name]),atol=1e-6)
        assert abs(o[name].manifold.volume()-ref[name].manifold.volume())<1e-5
    # Bare coil terminates in the cap, no oversized exposed attachment cylinders.
    assert len(o['нога_покой_п'].manifold.decompose())==1
    assert len(o['пружины_покой'].manifold.decompose())==2
    assert bounds(o['колодец_винта_п'])[0,2] == pytest.approx(-1.9 if tag=='side' else -1.7)
    assert bounds(o['колодец_винта_п'])[1,2] < bb[1,2]-.7


def test_enlarged_slider_oval_swept_envelope_and_lid_pockets(data):
    import manifold3d as m
    _, _, _, o, _=data
    oval=o['дорожка'].manifold.slice(-7.5)
    lid=o['крышка_заг'].manifold.slice(-7.5)
    assert (o['щель'].manifold.slice(-7.5)-oval).area()<1e-5
    assert (oval.offset(.4)-lid).area()<1e-5
    for x in [-1.2,0,1.2]:
        handle=m.CrossSection([v28.geom.ellipse(6.2,2.65,x=x,y=15.4)])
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
        source=v28.build_reference(tag=='side')
        for n in ['top','right','bottom','left']:
            source=source.replace(f'param press_{n}=0 ',f'param press_{n}={p} ')
        o=load(source,EX).scene.objects
        for i,n in enumerate(HEARTS):
            h=o[n].manifold
            assert len(h.decompose())==1
            for other in HEARTS[i+1:]+['макет_отсека','макет_LED','макет_резистора','макет_условного_рычага','ползунок']:
                assert (h^o[other].manifold).volume()<1e-5,(p,n,other)


def test_oval_contains_neck_at_supported_parameter_extremes():
    import manifold3d as m
    oval=m.CrossSection([v28.geom.ellipse(8.4,3.25,y=15.2)])
    fixed=m.CrossSection.square([9.2,3.5],center=True).translate([0,15.4])
    for x in [3.3,3.5,3.7]:
        for width in [.6,1,1.8]:
            for stroke in [.2,2,2.4]:
                half=min(stroke,3-width-2*abs(x-3.5))/2+.2
                neck=m.CrossSection.square([2+2*half+.8,1.8],center=True).translate([x,14.5])
                assert ((fixed+neck)-oval).area()<1e-6


def test_curved_dividers_have_continuous_backing_and_lid_notches(data):
    tag, _, _, o, _=data
    outline=v28.outline()
    body=o['корпус_клевера'].manifold
    inner=outline.offset(-.47).extrude(12).translate([0,0,-7.8])
    backing=(outline.offset(-.47)-outline.offset(-1.05)).extrude(9.6 if tag=='side' else 9.8).translate([0,0,-6])
    for i in range(1,5):
        face=o[f'межлист_лицо_{i}'].manifold
        assert (face^o['корпус_до_декора'].manifold).volume()>4
        floor=face.translate([0,0,-.5])^inner
        assert (floor-body).volume()<1e-5
        wall=backing^o[f'межлист_бок_{i}_пов'].manifold
        assert wall.volume()>1
        assert (wall-body).volume()<1e-5
        assert (o[f'межлист_крышка_{i}'].manifold^o['крышка_до_декора'].manifold).volume()>.35
        if tag=='center':
            # Positive volumetric overlap, not a point/edge touch: no bridge to ring.
            assert (face^o['канавка_LED'].manifold).volume()>.2
            joint=(face+o['канавка_LED'].manifold).slice(4.0)
            assert len(joint.decompose())==1
    path=v28.seam_section()
    assert len(path.decompose())==1
    # Ogee crosses both sides of the old straight centerline, rather than a renamed line.
    import manifold3d as m
    below=m.CrossSection.square([6,.12],center=True).translate([7.5,-.55])
    above=m.CrossSection.square([2,.1],center=True).translate([14,.35])
    assert (path^below).area()>.1
    assert (path^above).area()>.05


def test_original_diamond_proportions_and_external_backing(data):
    tag, _, _, o, ref=data
    # Profile is the original diamond in the XZ plane, not the flattened V27 version.
    bb=bounds(o['ромб_ушка_проф'])
    assert bb[1,0]-bb[0,0]==pytest.approx(17)
    assert bb[1,1]-bb[0,1]==pytest.approx(10.8)
    placed=bounds(o['ромб_ушка_маска'])
    assert placed[:,2].mean()==pytest.approx(bounds(o['кольцо_ушка'])[:,2].mean())
    assert placed[:,1].mean()*bounds(o['кольцо_ушка'])[:,1].mean()>0
    sec=v28.outline()
    # .36 mm of guaranteed backing beneath the .40 mm-deep diamond,
    # 0.02 mm inset from each polygon boundary for rounding tolerance.
    witness=(sec.offset(.38)-sec.offset(.02)).extrude(12).translate([0,0,-7.8])^o['ромб_ушка_маска'].manifold
    assert witness.volume()>5
    assert (witness-o['корпус_клевера'].manifold).volume()<1e-5
    actual=o['ромб_опора'].manifold^o['ромб_ушка'].manifold
    assert actual.volume()>7
    assert len(actual.decompose())==1
    assert (actual^o['корпус_клевера'].manifold).volume()<1e-5
    for n in HEARTS+['макет_отсека','макет_LED','макет_резистора']:
        assert (o['ромб_опора'].manifold^ref[n].manifold).volume()<1e-5


def test_mechanism_unchanged_from_v27(data):
    tag, base, _, o, _=data
    old=load((EX/f'clover_keychain_led_v27_{tag}.forma').read_text(),base).scene.objects
    for n in HEARTS+['ползунок','винт_левый','винт_правый','пружины_покой','колодец_винта_п','ножка_щелчка','кайма']:
        a,b=o[n].manifold,old[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-5,n
