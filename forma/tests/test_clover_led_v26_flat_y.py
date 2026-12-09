"""V26 flat face, long Y-shaped engraving and spring regression checks, not a certification of plastic springs."""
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
import make_clover_led_v26_flat_y as v26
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
    text = (EX/f'clover_keychain_led_v26_{tag}.forma').read_text(encoding='utf-8')
    # This directory intentionally has no reference electronics files.
    result = load(text, base)
    assert len(result.glb()) > 100
    assert {s.name for s in result.visible_solids()} == set(PARTS)
    ref = load(v26.build_reference(tag == 'side'), EX)
    return tag, base, text, result.scene.objects, ref.scene.objects


def bounds(obj):
    return np.asarray(obj.manifold.bounding_box()).reshape(2,3)


def test_coil_dimensions_and_standalone_source(data):
    tag, _, text, o, ref = data
    assert text == standalone(v26.build_reference(tag == 'side')).replace('# АВТОНОМНАЯ V22:', '# АВТОНОМНАЯ V26:')
    assert v23.WIRE == 1.6 and v23.TURNS == 2
    assert v23.PITCH - v23.WIRE == pytest.approx(.6)
    # Pitch still clears wire before the mechanical stop; no uniform wire scaling.
    assert v23.PITCH - v23.STOP/v23.TURNS - v23.WIRE > .17
    assert v23.DIAMETER - v23.WIRE == pytest.approx(2.4)
    for n in PARTS:
        assert np.allclose(bounds(o[n]), bounds(ref[n]), atol=1e-6)
        assert abs(o[n].manifold.volume()-ref[n].manifold.volume()) < 1e-5
    assert 'электроника_STL' not in o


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


def test_spring_floors_and_roof_clearance(data):
    tag, _, _, o, _ = data
    expected = (-3.0 if tag == 'side' else -2.8) + v23.LIFT
    springs = bounds(o['пружины_покой'])
    well = bounds(o['колодец_винта_п'])
    assert springs[0,2] - .7 + v23.LIFT == pytest.approx(expected)
    assert well[0,2] == pytest.approx(expected)
    assert well[1,2] - (springs[1,2]-.7+v23.LIFT) > .20
    groove_floor = (3.6 if tag == 'side' else 3.8) + v23.LIFT
    assert groove_floor - well[1,2] >= .4 - 1e-6


def test_click_travel_and_no_spring_hardware_collision(data):
    tag, base, _, _, _ = data
    reference = v26.build_reference(tag == 'side')
    curve = []
    for p in [0,.25,.5,.75,1]:
        o = load(reference.replace('param press_top=0 ',f'param press_top={p} '),EX).scene.objects
        heart, body = o['лист_верх'].manifold, o['корпус_клевера'].manifold
        assert len(heart.decompose()) == 1
        spring = o['пружины_верх'].manifold.translate([0,-.5,v23.LIFT-.7])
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
    rim = o['кайма'].manifold.translate([0,-v23.INWARD,v23.LIFT-.7])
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
        assert bounds(o['LED_пояс'])[1,2]==pytest.approx(8.2)
        assert bounds(o['LED_дно'])[1,2]-bounds(o['LED_дно'])[0,2]==pytest.approx(.8)


def test_vines_have_continuous_floor_and_stay_away_from_pockets(data):
    tag, _, _, o, _ = data
    z=7.7 if tag=='side' else 7.9
    for i in range(1,5):
        groove=o[f'лоза_{i}'].manifold
        actual=groove ^ o['корпус_перед_лозой'].manifold
        assert actual.volume() == pytest.approx(groove.volume()*.8,abs=1e-5)
        assert (o[f'лоза_дно_{i}'].manifold-o['корпус_клевера'].manifold).volume()<1e-5
        planar=groove.slice(z)
        assert (planar.offset(.8)^o['канавка_LED'].manifold.slice(z)).area()<1e-5
        for ru,_,_ in v23.PETALS:
            aperture=o[f'рез_кнопка_{ru}'].manifold.slice(z)
            assert (planar.offset(.8)^aperture).area()<1e-5


def test_lid_oval_contains_slot_and_arrows_have_clearance(data):
    _, _, _, o, _ = data
    oval=o['дорожка'].manifold.slice(-7.5)
    slot=o['щель'].manifold.slice(-7.5)
    lid=o['крышка_заг'].manifold.slice(-7.5)
    assert (slot-oval).area()<1e-5
    assert (oval.offset(.4)-lid).area()<1e-5
    for name in ['стрелка_лев','стрелка_прав']:
        arrow=o[name].manifold.slice(-7.5)
        assert (oval.offset(1.0)^arrow).area()<1e-5
        assert (arrow.offset(.6)-lid).area()<1e-5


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


def test_v23_springs_and_mechanical_interfaces_unchanged(data):
    tag, base, _, o, _ = data
    src = (EX/f'clover_keychain_led_v23_{tag}.forma').read_text()
    old = load(src,base).scene.objects
    names = ['пружины_покой','ножка_щелчка','кайма','стенка_щелчка_мест',
             'колодец_винта_п','колодец_винта_л','камера_каймы_мест',
             'ползунок','винт_левый','винт_правый',
             'шейка_пружины_п','шейка_пружины_л']
    for name in names:
        a,b = o[name].manifold,old[name].manifold
        assert (a-b).volume()+(b-a).volume() < 1e-5,name


def test_ear_diamond_through_cut_removed(data):
    _, _, _, o, _ = data
    assert 'ромб_ушка' not in o
    assert 'ромб_ушка_маска' not in o
    # No leftover diamond cutter can intersect a moving heart.
    assert len(o['корпус_клевера'].manifold.decompose()) == 1


def test_slider_at_both_endpoints(data):
    _, base, text, _, _ = data
    for p in [-1,1]:
        o = load(text.replace('param slider_pos=0 ',f'param slider_pos={p} '),base).scene.objects
        slider = o['ползунок'].manifold
        for name in ['корпус_клевера','крышка_клевера'] + HEARTS:
            assert (slider ^ o[name].manifold).volume() < 1e-5, (p,name)


def test_plate_portable_and_3mf(data):
    tag, base, _, _, _ = data
    text = (EX/f'clover_keychain_led_v26_{tag}_parts.forma').read_text()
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
    with zipfile.ZipFile(EX/f'clover_keychain_led_v26_{tag}_parts.3mf') as z:
        model = ET.fromstring(z.read('3D/3dmodel.model'))
    assert model.attrib['unit'] == 'millimeter'
    ns = {'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
    assert len(model.findall('m:build/m:item',ns)) == 9


def test_oval_contains_neck_at_supported_parameter_extremes():
    import manifold3d as m
    oval=m.CrossSection([v26.ellipse(v26.OVAL_RX,v26.OVAL_RY,y=v26.OVAL_Y)])
    fixed=m.CrossSection.square([9.2,3.5],center=True).translate([0,15.4])
    for x in [3.3,3.5,3.7]:
        for width in [.6,1.0,1.8]:
            for stroke in [.2,2.0,2.4]:
                half=min(stroke,3-width-2*abs(x-3.5))/2+.2
                neck=m.CrossSection.square([2+2*half+.8,1.8],center=True).translate([x,14.5])
                assert ((fixed+neck)-oval).area()<1e-6


def test_flat_center_face_and_y_shape():
    import manifold3d as m
    text=v26.build_reference(False)
    o=load(text,EX).scene.objects
    bb=bounds(o['корпус_клевера'])
    assert bb[1,2]==pytest.approx(8.2)
    assert bb[1,2]-bb[0,2]==pytest.approx(16.0)
    assert bounds(o['LED_пояс'])[1,2]==pytest.approx(bb[1,2])
    section=v26.vine_section()
    polygons=section.to_polygons()
    assert len(polygons)==1  # no leaves or little closed curl islands
    stem,a,b=v26.y_paths()
    assert stem[-1]==a[0]==b[0]
    assert stem[0][0]<6
    assert a[-1][1]>2.9 and b[-1][1]<-2.9
    # Three separated tips connected to the same trunk, not four short leaf ornaments.
    for point in [stem[0],a[-1],b[-1]]:
        probe=m.CrossSection.circle(.15,quality=12).translate(point)
        assert (probe-section).area()<1e-5


def test_eyelet_centered_and_no_battery_collision(data):
    _, _, _, o, ref=data
    case_mid=bounds(o['корпус_клевера'])[:,2].mean()
    eye_mid=bounds(o['кольцо_ушка'])[:,2].mean()
    assert eye_mid==pytest.approx(case_mid,abs=1e-6)
    for name in ['макет_отсека','макет_резистора']:
        assert (o['корпус_клевера'].manifold^ref[name].manifold).volume()<1e-4
