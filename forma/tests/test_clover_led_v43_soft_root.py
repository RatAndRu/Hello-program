"""V43 diamond-root geometry, not a certification of strength or support-free printing."""
from pathlib import Path
import sys,zipfile
from xml.etree import ElementTree as ET
import numpy as np
import manifold3d as m
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from forma.run import build
EX=ROOT/'examples'
HEARTS=['лист_'+n for n in ['верх','право','низ','лево']]


def load(text,base):
    r=build(text,base_dir=str(base),analyze_model=False)
    assert r.ok,r.error
    return r


@pytest.fixture(scope='module',params=['center','side'])
def data(request,tmp_path_factory):
    tag=request.param;base=tmp_path_factory.mktemp(tag)
    text=(EX/f'clover_keychain_led_v43_{tag}_parts.forma').read_text()
    r=load(text,base)
    old=load((EX/f'clover_keychain_led_v33_{tag}_parts.forma').read_text(),base)
    return tag,base,text,r,old


def test_smaller_ear_and_other_parts_unchanged(data):
    _,_,_,r,old=data;o=r.scene.objects
    assert len(r.visible_solids())==9
    a=o['кольцо_ушка'].manifold;b=old.scene.objects['кольцо_ушка'].manifold
    ab=np.array(a.bounding_box()).reshape(2,3);bb=np.array(b.bounding_box()).reshape(2,3)
    assert .76 < (ab[1,0]-ab[0,0])/(bb[1,0]-bb[0,0]) < .78
    assert abs((ab[1,2]-ab[0,2])-3.2)<1e-6
    assert a.volume()<b.volume()
    tag=data[0];scale=.9 if tag=='side' else 1.;cy=-22.7 if tag=='side' else 22.7
    z=-1.9 if tag=='side' else -1.8
    body=o['корпус_клевера'].manifold
    rim=m.CrossSection.circle(2.10*scale,128)-m.CrossSection.circle(2.09*scale,128)
    assert (rim.translate([0,cy])-body.slice(z)).area()<1e-5 # closed by case, not an open hook
    # No standalone full ring: its inward sector is absent.
    assert (o['кольцо_ушка'].manifold ^ o['сегмент_внутри_корпуса'].manifold).volume()<1e-6
    tip=cy+(-1 if tag=='side' else 1)*3.5*scale
    assert o['наплыв_плавный'].manifold.rotate([90,0,0]).slice(tip).area()>.01

    for obj in old.visible_solids():
        if obj.name=='на_столе_body_face_on_bed':continue
        a,b=obj.manifold,o[obj.name].manifold
        assert (a-b).volume()+(b-a).volume()<1e-6
    assert len(o['корпус_клевера'].manifold.decompose())==1
    assert len(r.glb())>1000


def test_filled_diamond_root_and_exact_groove_protection(data):
    tag,_,_,r,_=data;o=r.scene.objects
    g=o['наплыв_плавный'].manifold
    assert (g^o['ромб_ушка_маска'].manifold).volume()<1e-7 # whole engraving projection, not just old cutter
    assert (o['отверстие_сегмента'].manifold^o['ромб_ушка'].manifold).volume()<1e-7
    assert (g^o['ромб_ушка'].manifold).volume()<1e-7
    mid=-1.9 if tag=='side' else -1.8
    projection=g.translate([0,0,-mid]).rotate([90,0,0]).project()
    inner=m.CrossSection([[(-7.8,0),(0,-4.8),(7.8,0),(0,4.8)]]).offset(-.19)
    assert (projection-inner).area()<1e-5
    # Raw transverse section is a filled triangle, NOT a hollow cylindrical collar or rhombic frame.
    sec=o['наплыв_плавный_сыр'].manifold.rotate([0,90,0]).slice(0)
    assert len(sec.to_polygons())==1
    assert sec.area()>10
    assert not any(n in o for n in ['наплыв_наруж_сыр','наплыв_проход_сыр','опора_подошва'])
    assert (g^o['кольцо_ушка'].manifold).volume()>1 # real joint into unchanged ear


def test_unchanged_through_hole_and_clearance_during_motion(data):
    tag,base,text,r,_=data
    side=tag=='side';cy=-22.7 if side else 22.7
    gauge=m.Manifold.cylinder(15,1.55 if side else 1.73,1.55 if side else 1.73,96).translate([0,cy,-8])
    assert (gauge^r.scene.objects['корпус_клевера'].manifold).volume()<1e-6
    for p in [0,.5,1]:
        t=text
        for d in ['top','right','bottom','left']:t=t.replace(f'param press_{d}=0 ',f'param press_{d}={p} ')
        o=load(t,base).scene.objects;g=o['наплыв_плавный'].manifold
        for name in HEARTS+['крышка_клевера','ползунок']:
            assert (g^o[name].manifold).volume()<1e-6,(p,name)


def test_print_plate_and_stamp_orientation(data):
    _,_,_,r,_=data;o=r.scene.objects;parts=r.visible_solids()
    for i,a in enumerate(parts):
        bb=np.asarray(a.manifold.bounding_box()).reshape(2,3)
        assert abs(bb[0,2])<1e-6
        assert np.all(bb[0,:2]>=0) and bb[1,0]<=170 and bb[1,1]<=120
        assert len(a.manifold.decompose())==1
        for b in parts[i+1:]:assert (a.manifold^b.manifold).volume()<1e-6
    stamp=o['клеймо'].manifold.slice(-7.5).translate([73.67,24.89])
    assert (stamp^o['на_столе_lid'].manifold.slice(.05)).area()<1e-6


def test_coupon_and_3mf(data):
    tag,base,_,_,_=data
    c=load((EX/f'clover_keychain_led_v43_{tag}_ear_test.forma').read_text(),base)
    assert len(c.visible_solids())==1
    assert len(c.visible_solids()[0].manifold.decompose())==1
    assert abs(np.asarray(c.visible_solids()[0].manifold.bounding_box())[2])<1e-6
    assert len(c.glb())>1000
    for suffix,count in [('parts',9),('ear_test',1)]:
        with zipfile.ZipFile(EX/f'clover_keychain_led_v43_{tag}_{suffix}.3mf') as z:
            model=ET.fromstring(z.read('3D/3dmodel.model'))
        ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
        assert model.get('unit')=='millimeter'
        assert len(model.findall('m:build/m:item',ns))==count


def test_symmetric_flow_and_both_shoulders(data):
    tag,_,_,r,_=data;o=r.scene.objects
    g=o['наплыв_плавный'].manifold
    mid=-1.9 if tag=='side' else -1.8
    reflected=g.mirror([0,0,1]).translate([0,0,2*mid])
    assert (g-reflected).volume()+(reflected-g).volume()<.02
    reflected=g.mirror([1,0,0])
    assert (g-reflected).volume()+(reflected-g).volume()<.02
    side=tag=='side';cy=-22.7 if side else 22.7;scale=.9 if side else 1.
    for sign in [-1,1]:
        # A real filled transition beside either side of the bore, not just at its center.
        x=sign*2.8*scale
        window=m.Manifold.cube([.4,4,8]).translate([x-.2,cy-2,mid-4])
        assert (g^window).volume()>.3


def test_no_tip_spike_and_thickness_tapers(data):
    tag,_,_,r,_=data;o=r.scene.objects
    side=tag=='side';sign=-1 if side else 1;scale=.9 if side else 1.
    ring=o['кольцо_ушка'].manifold
    g=o['наплыв_плавный'].manifold
    tip=22.7+3.864*scale
    assert max(abs(g.bounding_box()[1]),abs(g.bounding_box()[4]))<=tip+1e-5
    widths=[]
    for y in [23.0,tip-1.2,tip-.15]:
        section=ring.rotate([90,0,0]).slice(sign*y)
        polygons=section.to_polygons()
        assert polygons
        points=np.concatenate(polygons)
        widths.append(points[:,1].max()-points[:,1].min())
    assert widths[0]>widths[1]>widths[2]
    assert .80<widths[-1]<.95
    # Same taper envelope limits the blend, so it cannot form a separate terminal peak.
    assert (g-o['огибающая_сужения'].manifold).volume()<1e-6
    # Unlike V39, the actual outer shoulders extend beyond the ring contour.
    assert (g^o['лишнее_за_краем_ушка'].manifold).volume()>5


def test_original_bore_lips_are_trimmed_not_only_new_gusset(data):
    tag,base,_,r,_=data;o=r.scene.objects
    before=load((EX/f'clover_keychain_led_v41_{tag}_parts.forma').read_text(),base).scene.objects['корпус_клевера'].manifold
    after=o['корпус_клевера'].manifold
    cutter=o['срез_по_общему_силуэту'].manifold
    assert (before-after).volume()>.1
    assert (after^cutter).volume()<1e-7
    assert (cutter^o['ромб_ушка_маска'].manifold).volume()<1e-7
    assert (cutter^o['защита_внутренностей_плав'].manifold).volume()<1e-7
    sign=-1 if tag=='side' else 1;scale=.9 if tag=='side' else 1.
    cy=sign*22.7
    # Inspect a cylindrical annulus right at the bore, not just a distant shoulder.
    annulus=(m.CrossSection.circle(2.05*scale,128)-m.CrossSection.circle(1.76*scale,128)).extrude(14).translate([0,cy,-8])
    assert ((before-after)^annulus).volume()>.02
    assert len(after.decompose())==1


def test_thinner_tip_and_continuous_bore_ramp(data):
    tag,base,_,r,_=data;o=r.scene.objects
    side=tag=='side';sign=-1 if side else 1;scale=.9 if side else 1.
    tip=22.7+3.864*scale
    e=o['огибающая_сужения'].manifold
    old=load((EX/f'clover_keychain_led_v42_{tag}_parts.forma').read_text(),base).scene.objects
    olde=old['огибающая_сужения'].manifold
    def width(s,y):
        p=np.concatenate(s.rotate([90,0,0]).slice(sign*y).to_polygons())
        return float(np.ptp(p[:,1]))
    assert width(e,tip-.02)<.82
    assert width(e,tip-.02)<width(olde,tip-.02)-.45
    # The wider-root/narrower-tip envelope changes continuously all the way through the bore.
    widths=[width(e,y) for y in np.linspace(20.3,tip-.02,31)]
    assert all(a>b for a,b in zip(widths,widths[1:]))
    # No separate annular guard that leaves the old raised lip untouched.
    cutter=o['проход_плавного_наплыва'].manifold
    bore=o['отверстие_сегмента'].manifold
    assert (cutter-bore).volume()+(bore-cutter).volume()<1e-6
