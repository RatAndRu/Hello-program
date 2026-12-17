"""V54 geometry regression: marked skirt slopes and four independent foot locations."""
from pathlib import Path
import sys,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v54_four_supports as v
import test_clover_led_v53_hearts_led as previous

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param;text=(v.EX/f'clover_keychain_led_v54_{tag}.forma').read_text()
    return tag,text,v.load(text),v.load((v.EX/f'clover_keychain_led_v53_{tag}.forma').read_text())

test_heart_travel=previous.test_heart_travel
test_groove_backing=previous.test_groove_backing
test_slider_and_unchanged_features=previous.test_slider_and_unchanged_features


def test_skirt_slopes_only(data):
    _,_,r,old=data;o=r.scene.objects;p=old.scene.objects
    a=o['кайма'].manifold;b=p['кайма'].manifold
    assert (b-a).volume()<1e-6
    assert (a-b).volume()>.05
    assert a.bounding_box()[2]==b.bounding_box()[2]
    assert a.bounding_box()[5]==b.bounding_box()[5]
    # Same radial relief at the very tip next to the LED ring.
    circle=v.m.CrossSection.circle(4.599,128).extrude(1.3).translate([0,.5,3.0])
    assert (a^circle).volume()<1e-5
    unmarked=v.m.Manifold.cube([50,20,5]).translate([-25,16.72,2])
    # Six-decimal source contours and chamfer scale cause micrometric differences.
    assert ((a-b)^unmarked).volume()<1e-5
    for n in ['сердце_заг','ползунок','крышка_клевера','корпус_клевера']:
        x=o[n].manifold;y=p[n].manifold
        assert (x-y).volume()+(y-x).volume()<1e-5,n


def test_plate_four_columns(data):
    tag,_,r,_=data
    p=v.EX/f'clover_keychain_led_v54_{tag}_parts.forma'
    plate=v.load(p.read_text());o=plate.scene.objects;parts=plate.visible_solids()
    assert len(parts)==9
    body=r.scene.objects['корпус_клевера'].manifold.rotate([180,0,0])
    shift=np.array(o['на_столе_body_face_on_bed'].manifold.bounding_box())[:3]-np.array(body.bounding_box())[:3]
    body=body.translate(shift)
    for i,a in enumerate(parts):
        assert abs(a.manifold.bounding_box()[2])<1e-4,a.name
        assert len(a.manifold.decompose())==1,a.name
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
    for i in range(4):
        s=o[f'отрывная_опора_сердца_{i}'].manifold
        assert len(s.decompose())==1
        assert 0<(s^body).volume()<.1
        for j in range(4):
            a=o[f'опора_{i}_колонна_{j}'].manifold
            assert len(a.decompose())==1
            assert abs(a.bounding_box()[2])<1e-5
            assert a.slice(.1).area()>7
            assert (a^body).volume()<1e-6
        for n in ['крыша_0','крыша_1']:
            assert (o[f'опора_{i}_{n}'].manifold^body).volume()<1e-6
    # Explicit replacement, not an extra fifth column over the old central foot.
    assert 'опора_0_колонна_4' not in o
    assert v.SITES[:2]==[(-4.3,15.2),(4.3,15.2)]
    assert v.SITES[2][0]==-v.SITES[3][0]
    assert v.SITES[2][1]==v.SITES[3][1]<v.SITES[0][1]
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000
