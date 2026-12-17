"""V56 geometry, not physical force/print validation."""
from pathlib import Path
import sys,json,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v56_pocket_ramp as v
import test_clover_led_v53_hearts_led as previous

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param;text=(v.EX/f'clover_keychain_led_v56_{tag}.forma').read_text()
    return tag,text,v.load(text),v.load((v.EX/f'clover_keychain_led_v55_{tag}.forma').read_text())

test_heart_travel=previous.test_heart_travel
test_slider_and_unchanged_features=previous.test_slider_and_unchanged_features


def test_led_and_lips(data):
    tag,_,r,old=data;o=r.scene.objects;b=o['корпус_клевера'].manifold;before=old.scene.objects['корпус_клевера'].manifold
    circle=lambda x:v.m.CrossSection.circle(x,128)
    groove=circle(4.04)-circle(3.16);z=3.8 if tag=='center' else 3.6
    for h in np.linspace(z-.7,z-.01,8):assert (groove-b.slice(float(h))).area()<1e-5
    assert (groove^b.slice(z+.1)).area()<1e-5
    assert o['камера_каймы_мест'].manifold.bounding_box()[5]==pytest.approx(3.65)
    assert old.scene.objects['камера_каймы_мест'].manifold.bounding_box()[5]==pytest.approx(3.8)
    added=b-before
    central=v.m.Manifold.cylinder(15,4.7,4.7,128).translate([0,0,-8])
    lip=added-central
    assert lip.volume()>.1
    assert lip.bounding_box()[2]>=3.65-1e-5
    assert lip.bounding_box()[5]<=3.8+1e-5
    assert (before-b).volume()<1e-5
    if tag=='center':assert o['LED_сквозное'].manifold.bounding_box()[3]==pytest.approx(2.5)
    for n in ['лист_верх','лист_право','лист_низ','лист_лево']:
        a=o[n].manifold;c=old.scene.objects[n].manifold
        assert (a-c).volume()+(c-a).volume()<1e-6


def test_ramp_and_handle(data):
    _,_,r,old=data;o=r.scene.objects
    ramp=o['дорожка_v56'].manifold
    low=ramp.slice(-7.70);high=ramp.slice(-7.12)
    assert low.area()>high.area()
    # Approximate 45-degree inward ramp: at least .57-mm inset per .58-mm rise.
    assert (high-low.offset(-.57,quality=96)).area()<1e-4
    a=o['ползунок'].manifold;b=old.scene.objects['ползунок'].manifold
    assert (a-b).volume()<1e-6
    assert (b-a).volume()>.1
    assert (o['крышка_клевера'].manifold-old.scene.objects['крышка_клевера'].manifold).volume()>.1


def test_supports_and_export(data):
    tag,_,r,_=data;p=v.EX/f'clover_keychain_led_v56_{tag}_parts.forma'
    plate=v.load(p.read_text());o=plate.scene.objects
    body=r.scene.objects['корпус_клевера'].manifold.rotate([180,0,0])
    shift=np.array(o['на_столе_body_face_on_bed'].manifold.bounding_box())[:3]-np.array(body.bounding_box())[:3]
    body=body.translate(shift)
    ordinary=o['отрывные_столбики_v55'].manifold
    shaped=o['фигурные_столбики_v56'].manifold
    assert len(ordinary.decompose())==16
    assert len(shaped.decompose())==4
    assert len((ordinary+shaped).decompose())==20
    assert (ordinary^shaped).volume()<1e-7
    for i in range(4):
        n=f'фигурный_столбик_{i}';s=o[n].manifold
        assert len(s.decompose())==1 and abs(s.bounding_box()[2])<1e-5
        assert .001<(s^body).volume()<.015
        for suffix in ['_основание','_ствол']:
            assert (o[n+suffix].manifold^body).volume()<1e-6
        assert (o[f'карман_опора_{i}_переход'].manifold^body).volume()<1e-6
    parts=plate.visible_solids();assert len(parts)==9
    for i,a in enumerate(parts):
        assert len(a.manifold.decompose())==1 and abs(a.manifold.bounding_box()[2])<1e-4,a.name
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000


def test_slider_parameter_poses(data):
    _,text,r,_=data
    for pos in [-1,1]:
        moved=v.load(text.replace('param slider_pos=0 ',f'param slider_pos={pos} ')).scene.objects
        expected=r.scene.objects['ползунок'].manifold.translate([-pos*1.2,0,0])
        actual=moved['ползунок'].manifold
        assert (actual-expected).volume()+(expected-actual).volume()<1e-5
        assert (actual^moved['крышка_клевера'].manifold).volume()<1e-5
