"""V24 decoration and V23 mechanical regression checks, not a certification of plastic springs."""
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
import make_clover_led_v24_decoration as v24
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
    text = (EX/f'clover_keychain_led_v24_{tag}.forma').read_text(encoding='utf-8')
    # This directory intentionally has no reference electronics files.
    result = load(text, base)
    assert len(result.glb()) > 100
    assert {s.name for s in result.visible_solids()} == set(PARTS)
    ref = load(v24.build_reference(tag == 'side'), EX)
    return tag, base, text, result.scene.objects, ref.scene.objects


def bounds(obj):
    return np.asarray(obj.manifold.bounding_box()).reshape(2,3)


def test_coil_dimensions_and_standalone_source(data):
    tag, _, text, o, ref = data
    assert text == standalone(v24.build_reference(tag == 'side')).replace('# АВТОНОМНАЯ V22:', '# АВТОНОМНАЯ V24:')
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
    reference = v24.build_reference(tag == 'side')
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


def test_inset_groove_has_a_continuous_solid_floor(data):
    _, _, _, o, _ = data
    groove = o['канавка_сердца'].manifold
    cut = groove ^ o['сердце_до_канавки'].manifold
    assert cut.volume() > 1
    bb = np.asarray(cut.bounding_box()).reshape(2,3)
    assert bb[1,2] - bb[0,2] == pytest.approx(.4)
    support = o['дно_канавки'].manifold
    assert support.volume() > 1
    assert bounds(o['дно_канавки'])[1,2] - bounds(o['дно_канавки'])[0,2] == pytest.approx(.8)
    assert (support-o['сердце_оболочка'].manifold).volume() < 1e-5
    # Only the ring recess was removed from each heart. No changes to the flange or leg.
    delta = o['сердце_до_канавки'].manifold-o['сердце_оболочка'].manifold
    assert (delta-groove).volume() < 1e-5
    assert len(o['сердце_оболочка'].manifold.decompose()) == 1


def test_led_ring_is_separate_and_case_heart_cuts_removed(data):
    tag, _, _, o, _ = data
    for ru,_,_ in v23.PETALS:
        assert 'канавка_сердца_'+ru not in o
    cut = o['канавка_LED'].manifold ^ o['корпус_до_канавок'].manifold
    assert cut.volume() > 1
    bb = np.asarray(cut.bounding_box()).reshape(2,3)
    axis = 1 if tag == 'side' else 2
    assert bb[1,axis]-bb[0,axis] == pytest.approx(.4,abs=1e-5)
    # Ring land outside the 5.10 mm LED opening, independent of the heart contours.
    assert v24.LED_INNER - 2.55 == pytest.approx(1.2)
    assert v24.LED_OUTER - v24.LED_INNER == pytest.approx(.8)
    near_heart_y = bounds(o['канавка_сердца'])[0,1] - .5
    assert near_heart_y-v24.LED_OUTER > 2.0
    assert 'ромб_LED' not in o


def test_v23_springs_and_mechanical_interfaces_unchanged(data):
    tag, base, _, o, _ = data
    src = (EX/f'clover_keychain_led_v23_{tag}.forma').read_text()
    old = load(src,base).scene.objects
    names = ['пружины_покой','ножка_щелчка','кайма','стенка_щелчка_мест',
             'колодец_винта_п','колодец_винта_л','камера_каймы_мест',
             'ползунок','крышка_клевера','винт_левый','винт_правый',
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
    text = (EX/f'clover_keychain_led_v24_{tag}_parts.forma').read_text()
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
    with zipfile.ZipFile(EX/f'clover_keychain_led_v24_{tag}_parts.3mf') as z:
        model = ET.fromstring(z.read('3D/3dmodel.model'))
    assert model.attrib['unit'] == 'millimeter'
    ns = {'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
    assert len(model.findall('m:build/m:item',ns)) == 9
