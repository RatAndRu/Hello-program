"""Fork geometry checks; real switch lever engagement and PETG strength untested."""
from pathlib import Path
import sys,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v59_ramped_fork as v
import test_clover_led_v53_hearts_led as previous
import test_clover_led_v56_pocket_ramp as poses

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param;text=(v.EX/f'clover_keychain_led_v59_{tag}.forma').read_text()
    return tag,text,v.load(text),v.load((v.EX/f'clover_keychain_led_v58_{tag}.forma').read_text())

test_heart_travel=previous.test_heart_travel
test_slider_and_unchanged_features=previous.test_slider_and_unchanged_features
test_slider_parameter_poses=poses.test_slider_parameter_poses


def test_short_ramps_and_slot(data):
    _,_,r,old=data;o=r.scene.objects
    a=o['вилка'].manifold;b=old.scene.objects['вилка'].manifold
    assert a.bounding_box()[5]==pytest.approx(-2.95)
    assert b.bounding_box()[5]==pytest.approx(-.80)
    assert (a.bounding_box()[5]+5.1)*2==pytest.approx(b.bounding_box()[5]+5.1)
    assert len(a.decompose())==1
    assert (a.project()-o['огибающая_вилки'].manifold.project()).area()<1e-6
    assert a.slice(-5.0).area()>b.slice(-5.0).area()*1.15
    assert a.slice(-4.2).area()>a.slice(-2.96).area()
    assert len(a.slice(-4.0).to_polygons())==2
    for name in ['вилка_ствол_л','вилка_ствол_п']:
        root=o[name].manifold
        oldroot=old.scene.objects[name].manifold
        # The widened root grows off the old base on a slope, not a floating shelf.
        assert (root.slice(-5.89)-oldroot.slice(-5.89).offset(.02)).area()<1e-6
        assert (root.slice(-5.11)-root.slice(-5.89).offset(.79)).area()<1e-6
    slot=v.m.Manifold.cube([1.399,1.2,2.13]).translate([2.8005,13.9,-5.09])
    assert (a^slot).volume()<1e-6
    for n in ['вилка_мост','вилка_монолит','юбка_внутренняя','перемычка_главная','переход_наружный']:
        x=o[n].manifold;y=old.scene.objects[n].manifold
        assert (x-y).volume()+(y-x).volume()<1e-6,n


def test_only_slider_and_plate(data):
    tag,_,r,old=data
    for obj in r.visible_solids():
        if obj.name=='ползунок':continue
        a=obj.manifold;b=old.scene.objects[obj.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-6,obj.name
    p=v.EX/f'clover_keychain_led_v59_{tag}_parts.forma';plate=v.load(p.read_text())
    prior=v.load((v.EX/f'clover_keychain_led_v58_{tag}_parts.forma').read_text())
    parts=plate.visible_solids();assert len(parts)==9
    for i,a in enumerate(parts):
        assert len(a.manifold.decompose())==1 and abs(a.manifold.bounding_box()[2])<1e-5
        if a.name!='на_столе_slider':
            b=prior.scene.objects[a.name].manifold
            assert (a.manifold-b).volume()+(b-a.manifold).volume()<1e-6,a.name
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000


def test_adjustable_height(data):
    _,text,_,_=data
    changed=v.load(text.replace('param fork_free_height=2.15 ','param fork_free_height=4.30 ')).scene.objects
    assert changed['вилка'].manifold.bounding_box()[5]==pytest.approx(-.80)
    for dx in [-1.2,0,1.2]:
        a=changed['ползунок'].manifold.translate([dx,0,0])
        assert (a^changed['корпус_клевера'].manifold).volume()<1e-5
        assert (a^changed['крышка_клевера'].manifold).volume()<1e-5
