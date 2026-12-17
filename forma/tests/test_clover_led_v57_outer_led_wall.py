"""V57 outer groove wall, local heart trim, mechanism/support regression."""
from pathlib import Path
import sys,zipfile
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v57_outer_led_wall as v
import test_clover_led_v53_hearts_led as previous
import test_clover_led_v56_pocket_ramp as prior

@pytest.fixture(scope='module',params=['center','side'])
def data(request):
    tag=request.param;text=(v.EX/f'clover_keychain_led_v57_{tag}.forma').read_text()
    return tag,text,v.load(text),v.load((v.EX/f'clover_keychain_led_v56_{tag}.forma').read_text())

test_heart_travel=previous.test_heart_travel
test_slider_and_unchanged_features=previous.test_slider_and_unchanged_features
test_slider_parameter_poses=prior.test_slider_parameter_poses


def test_continuous_outer_wall_and_groove(data):
    tag,_,r,old=data;o=r.scene.objects;b=o['корпус_клевера'].manifold
    c=lambda x:v.m.CrossSection.circle(x,128)
    wall=c(4.84)-c(3.91);groove=c(3.89)-c(3.16)
    floor=3.8 if tag=='center' else 3.6;top=4.2 if tag=='center' else 4.0
    for z in np.linspace(floor+.01,top-.01,9):
        assert (wall-b.slice(float(z))).area()<1e-5,(tag,z)
        assert (groove^b.slice(float(z))).area()<1e-5
    for z in np.linspace(floor-.7,floor-.01,8):assert (groove-b.slice(float(z))).area()<1e-5
    assert (old.scene.objects['корпус_клевера'].manifold-b).volume()<1e-5
    for n in ['LED_сквозное','LED_буртик_вырез','ползунок','крышка_клевера','дорожка_v56','камера_каймы_мест']:
        if n not in o:continue
        a=o[n].manifold;p=old.scene.objects[n].manifold
        assert (a-p).volume()+(p-a).volume()<1e-6,n


def test_only_central_heart_tips_trimmed(data):
    _,_,r,old=data
    circle=v.m.CrossSection.circle(4.951,128).extrude(10).translate([0,0,-1])
    for n in ['лист_верх','лист_право','лист_низ','лист_лево']:
        a=r.scene.objects[n].manifold;b=old.scene.objects[n].manifold
        assert (a-b).volume()<1e-6
        removed=b-a
        assert removed.volume()>.001
        assert (removed-circle).volume()<1e-5
        assert a.bounding_box()[5]==pytest.approx(b.bounding_box()[5])


def test_plate_and_all_supports(data):
    tag,_,r,_=data;p=v.EX/f'clover_keychain_led_v57_{tag}_parts.forma'
    plate=v.load(p.read_text());o=plate.scene.objects;parts=plate.visible_solids()
    assert len(parts)==9
    body=r.scene.objects['корпус_клевера'].manifold.rotate([180,0,0])
    shift=np.array(o['на_столе_body_face_on_bed'].manifold.bounding_box())[:3]-np.array(body.bounding_box())[:3]
    body=body.translate(shift)
    supports=o['отрывные_столбики_v55'].manifold+o['фигурные_столбики_v56'].manifold
    assert len(supports.decompose())==20
    oldplate=v.load((v.EX/f'clover_keychain_led_v56_{tag}_parts.forma').read_text()).scene.objects
    for n in ['отрывные_столбики_v55','фигурные_столбики_v56']:
        a=o[n].manifold;b=oldplate[n].manifold
        assert (a-b).volume()+(b-a).volume()<1e-6
    for i,a in enumerate(parts):
        assert len(a.manifold.decompose())==1 and abs(a.manifold.bounding_box()[2])<1e-4,a.name
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-5
    with zipfile.ZipFile(p.with_suffix('.3mf')) as z:assert len(z.read('3D/3dmodel.model'))>1000
