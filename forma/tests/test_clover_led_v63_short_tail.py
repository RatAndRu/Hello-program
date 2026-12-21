"""Full-length gussets anchored to handle, matching lid and preserved mechanism."""
from pathlib import Path
import sys,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v63_short_tail as v
import test_clover_led_v53_hearts_led as previous
import test_clover_led_v56_pocket_ramp as poses

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param;text=(v.EX/f'clover_keychain_led_v63_{tag}.forma').read_text()
    return tag,text,v.load(text),v.load((v.EX/f'clover_keychain_led_v62_{tag}.forma').read_text())

test_heart_travel=previous.test_heart_travel
test_slider_and_unchanged_features=previous.test_slider_and_unchanged_features
test_slider_parameter_poses=poses.test_slider_parameter_poses


def test_long_ramps_anchored_to_grip(data):
    _,_,r,old=data;o=r.scene.objects
    fork=o['вилка'].manifold
    assert fork.bounding_box()[5]==pytest.approx(-2.95)
    assert len(fork.decompose())==1
    assert (fork-o['ползунок'].manifold).volume()<1e-6 # no old waist-mask notch through the ramps
    for name in ['вилка_ствол_л','вилка_ствол_п']:
        ramp=o[name].manifold
        assert ramp.bounding_box()[2]==pytest.approx(-8.20)
        assert (ramp^o['ручка_очищ'].manifold).volume()>.01
        assert ramp.slice(-6.5).area()>ramp.slice(-3.0).area()
    assert (fork.project()-o['огибающая_вилки'].manifold.project()).area()<1e-6
    added=o['ползунок'].manifold-old.scene.objects['ползунок'].manifold
    for z in [-6.1,-5.8,-5.4]:assert added.slice(z).area()>.001,z
    web=o['связь_вилок_v61'].manifold ^ o['огибающая_вилки'].manifold
    assert (web-o['ползунок'].manifold).volume()<1e-6
    for n in ['скат_задний_л_v61','скат_задний_п_v61']:
        assert (o[n].manifold ^ o['вилка'].manifold).volume()>.1
    slot=v.m.Manifold.cube([1.399,1.2,2.13]).translate([2.8005,13.9,-5.09])
    assert (o['ползунок'].manifold^slot).volume()<1e-6


def test_matching_lid_and_unchanged_rest(data):
    tag,_,r,old=data;o=r.scene.objects
    for obj in r.visible_solids():
        if obj.name in ['ползунок','крышка_клевера']:continue
        a=obj.manifold;b=old.scene.objects[obj.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-6,obj.name
    lid=o['крышка_клевера'].manifold;before=old.scene.objects['крышка_клевера'].manifold
    assert (lid-before).volume()<1e-6
    removed=before-lid;assert removed.volume()<1e-6
    assert (removed.project()-o['дорожка'].manifold.project()).area()<1e-5
    p=v.EX/f'clover_keychain_led_v63_{tag}_parts.forma';plate=v.load(p.read_text())
    prior=v.load((v.EX/f'clover_keychain_led_v62_{tag}_parts.forma').read_text())
    parts=plate.visible_solids();assert len(parts)==9
    for i,a in enumerate(parts):
        assert len(a.manifold.decompose())==1 and abs(a.manifold.bounding_box()[2])<1e-5
        if a.name not in ['на_столе_slider','на_столе_lid']:
            b=prior.scene.objects[a.name].manifold
            assert (a.manifold-b).volume()+(b-a.manifold).volume()<1e-6
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000


def test_taller_fork_optional(data):
    _,text,_,_=data
    o=v.load(text.replace('param fork_free_height=2.15 ','param fork_free_height=4.30 ')).scene.objects
    assert o['вилка'].manifold.bounding_box()[5]==pytest.approx(-.80)
    for dx in [-1.2,0,1.2]:
        a=o['ползунок'].manifold.translate([dx,0,0])
        assert (a^o['корпус_клевера'].manifold).volume()<1e-5
        assert (a^o['крышка_клевера'].manifold).volume()<1e-5


def test_top_ramp_is_on_platform_and_outside_slot(data):
    _,_,r,old=data;o=r.scene.objects
    ramp=o['скат_верхний_v62'].manifold
    assert (ramp ^ old.scene.objects['ползунок'].manifold).volume()>.1
    assert (ramp-o['ползунок'].manifold).volume()<1e-6
    assert ramp.bounding_box()[0]==pytest.approx(-2.2)
    assert ramp.bounding_box()[3]==pytest.approx(2.8)
    assert ramp.slice(-5.4).area()>ramp.slice(-3.0).area()


def test_short_tail_and_printable_growth(data):
    _,_,r,old=data;o=r.scene.objects
    tail=o['хвост_наплыв_v63'].manifold
    assert tail.bounding_box()[0]==pytest.approx(-4.15,abs=.001)
    assert tail.bounding_box()[5]==pytest.approx(-5.30)
    assert (tail-o['ползунок'].manifold).volume()<1e-6
    assert (tail ^ old.scene.objects['ползунок'].manifold).volume()>1
    # Entire fork and all earlier buttresses are exactly retained.
    a=o['вилка'].manifold;b=old.scene.objects['вилка'].manifold
    assert (a-b).volume()+(b-a).volume()<1e-6
    # First section is supported by the old capsule, not a floating shelf.
    assert (tail.slice(-6.349999)-old.scene.objects['ползунок'].manifold.slice(-6.35)).area()<1e-5
    for z in np.arange(-6.149,-5.30,.20):
        prior=tail.slice(float(z-.2)) + old.scene.objects['ползунок'].manifold.slice(float(z-.2))
        assert (tail.slice(float(z))-prior.offset(.2001)).area()<1e-5
    # Measure the left-hand aperture at maximum rightward travel. Partial closure.
    region=v.m.CrossSection.square([20,20]).translate([-20,5])
    aperture=o['щель'].manifold.slice(-7.0) ^ region
    before=old.scene.objects['ползунок'].manifold.slice(-5.31).translate([1.2,0])
    after=o['ползунок'].manifold.slice(-5.31).translate([1.2,0])
    assert (aperture-after).area() < (aperture-before).area()-.5
    assert (aperture-after).area()>.1 # no claim of full closure
