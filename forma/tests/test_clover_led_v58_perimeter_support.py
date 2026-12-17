"""Perimeter supports must be hollow and under the wall, not under pocket floor."""
from pathlib import Path
import sys,json,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v58_perimeter_support as v
import test_clover_led_v53_hearts_led as previous
import test_clover_led_v56_pocket_ramp as poses
from audit_clover_led_v51_ear import mesh_arrays

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param;text=(v.EX/f'clover_keychain_led_v58_{tag}.forma').read_text()
    return tag,text,v.load(text),v.load((v.EX/f'clover_keychain_led_v57_{tag}.forma').read_text())

test_heart_travel=previous.test_heart_travel
test_slider_and_unchanged_features=previous.test_slider_and_unchanged_features
test_slider_parameter_poses=poses.test_slider_parameter_poses


def test_assembly_unchanged(data):
    _,_,r,old=data
    assert len(r.visible_solids())==9
    for obj in r.visible_solids():
        a=obj.manifold;b=old.scene.objects[obj.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-6,obj.name


def test_hollow_perimeter_supports(data):
    tag,_,r,_=data;p=v.EX/f'clover_keychain_led_v58_{tag}_parts.forma'
    text=p.read_text();plate=v.load(text);o=plate.scene.objects
    assert 'фигурный_столбик' not in text
    body=r.scene.objects['корпус_клевера'].manifold.rotate([180,0,0])
    shift=np.array(o['на_столе_body_face_on_bed'].manifold.bounding_box())[:3]-np.array(body.bounding_box())[:3]
    body=body.translate(shift)
    all_supports=o['отрывные_столбики_v55'].manifold+o['контурные_опоры_v58'].manifold
    assert len(all_supports.decompose())==20
    reports=json.loads((ROOT/f'docs/clover_led_v58_{tag}_supports.json').read_text())['perimeter_supports']
    pocket=r.scene.objects['выемка_ножки'].manifold.translate([0,-.5,0])
    for i,angle in enumerate([0,-90,180,90]):
        shape=pocket.rotate([0,0,angle]).rotate([180,0,0]).translate(shift).project()
        n=f'контурная_опора_{i}';s=o[n].manifold
        assert len(s.decompose())==1
        assert (s.project()^shape).area()<1e-6
        assert abs(s.bounding_box()[2])<1e-5
        record=reports[i]
        assert record['contact_height']==pytest.approx(3.0,abs=1e-6)
        assert len(record['contacts'])==8
        for suffix in ['_основание','_стенка']:
            assert (o[n+suffix].manifold^body).volume()<1e-6
        for j in range(8):
            neck=o[f'{n}_шейка_{j}'].manifold
            assert (neck.project()^shape).area()<1e-6
            assert .0029<(neck^body).volume()<.0035
        assert .024<(s^body).volume()<.027
        # The old support touched the pocket floor at 3.50, not the perimeter at3.00.
        assert s.bounding_box()[5]==pytest.approx(3.02,abs=1e-6)
    parts=plate.visible_solids();assert len(parts)==9
    for i,a in enumerate(parts):
        assert len(a.manifold.decompose())==1 and abs(a.manifold.bounding_box()[2])<1e-5
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5


def test_actual_export_holes(data):
    tag,_,r,_=data
    vs,fs=mesh_arrays(58,tag);b=v.m.Manifold(v.m.Mesh(vs,fs))
    assert b.status()==v.m.Error.NoError and len(b.decompose())==1
    shift=[26.39,34 if tag=='center' else 28.65,4.2 if tag=='center' else 4.0]
    pocket=r.scene.objects['выемка_ножки'].manifold.translate([0,-.5,0])
    for angle in [0,-90,180,90]:
        hole=pocket.rotate([0,0,angle]).rotate([180,0,0]).translate(shift).project().offset(-.01)
        for z in [.1,.5,1.5,2.75,2.90]:assert (b.slice(z)^hole).area()<1e-4,(tag,angle,z)
