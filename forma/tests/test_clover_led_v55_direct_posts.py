"""V55 independent direct supports; no physical print certification."""
from pathlib import Path
import sys,zipfile,json
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v55_direct_posts as v
import test_clover_led_v53_hearts_led as previous

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param;text=(v.EX/f'clover_keychain_led_v55_{tag}.forma').read_text()
    return tag,text,v.load(text),v.load((v.EX/f'clover_keychain_led_v54_{tag}.forma').read_text())

test_heart_travel=previous.test_heart_travel
test_groove_backing=previous.test_groove_backing
test_slider_and_unchanged_features=previous.test_slider_and_unchanged_features


def test_assembly_unchanged(data):
    _,_,r,old=data
    assert len(r.visible_solids())==9
    for obj in r.visible_solids():
        a=obj.manifold;b=old.scene.objects[obj.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-6,obj.name


def test_independent_posts_and_export(data):
    tag,_,r,_=data;p=v.EX/f'clover_keychain_led_v55_{tag}_parts.forma'
    text=p.read_text();plate=v.load(text);o=plate.scene.objects
    assert 'крыша_0' not in text and 'крыша_1' not in text
    allposts=o['отрывные_столбики_v55'].manifold
    assert len(allposts.decompose())==16
    body=r.scene.objects['корпус_клевера'].manifold.rotate([180,0,0])
    shift=np.array(o['на_столе_body_face_on_bed'].manifold.bounding_box())[:3]-np.array(body.bounding_box())[:3]
    body=body.translate(shift)
    records=json.loads((ROOT/f'docs/clover_led_v55_{tag}_posts.json').read_text())
    assert len(records)==16
    for record in records:
        n=f"отрывной_столбик_{record['heart']}_{record['post']}";a=o[n].manifold
        assert len(a.decompose())==1
        assert abs(a.bounding_box()[2])<1e-5
        assert a.slice(.1).area()>13
        contact=(a^body).volume()
        assert .0015<contact<.004,(n,contact)
        assert (a-o[n+'_шейка'].manifold ^ body).volume()<1e-6,n
        assert a.slice(record['contact_z']-.10).area()==pytest.approx(.16,abs=1e-6)
    parts=plate.visible_solids();assert len(parts)==9
    for i,a in enumerate(parts):
        assert abs(a.manifold.bounding_box()[2])<1e-5
        assert len(a.manifold.decompose())==1
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000
