#!/usr/bin/env python3
"""Audit literal V63 affine copy, integrated MINI and actual exported 3MF meshes."""
from pathlib import Path
import sys,json,zipfile
from xml.etree import ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v73_mini as v
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
def difference(a,b):return (a-b).volume()+(b-a).volume()
def main():
    r=v.load((v.EX/'clover_keychain_v73_mini.forma').read_text());o=r.scene.objects
    p=v.load((v.EX/'clover_keychain_led_v63_side.forma').read_text()).scene.objects
    ear=o['ушко_симметричное'].manifold;groove=o['ромб_канавка'].manifold;body=o['корпус_мини'].manifold
    exterior=ear-o['контур_мини'].manifold
    sym=difference(exterior,exterior.mirror([0,0,1]).translate([0,0,4]))
    assert sym<1e-5
    assert (groove-o['заготовка_мини'].manifold).volume()<1e-5
    assert (groove^body).volume()<1e-6
    assert (o['ушко_отверстие'].manifold^body).volume()<1e-6
    bounds=o['ромб_маска'].manifold.bounding_box()
    assert abs(bounds[2]-.1)<1e-6 and abs(bounds[5]-3.9)<1e-6
    def dims(mask,cz):
        ps=mask.rotate([90,0,0]).slice(-20).to_polygons()
        d=sorted([(max(abs(float(x)) for x,z in q),max(abs(float(z)+cz) for x,z in q)) for q in ps],reverse=True)
        return d[0]+d[1]
    def width(d,t):
        a,b,i,j=d;c=(a+i)/2;h=(b+j)/2;x=c*(1-t);z=h*t;n=(h/(c*c+h*h)**.5,c/(c*c+h*h)**.5)
        return (1-x/a-z/b)/(n[0]/a+n[1]/b)-(1-x/i-z/j)/(n[0]/i+n[1]/j)
    current=dims(o['ромб_маска'].manifold,2)
    original=dims(p['ромб_ушка_маска'].manifold,-1.9)
    strokes=[{'side_fraction':t,'V63_original_mm':width(original,t),'V73_mm':width(current,t)} for t in [.1,.25,.5,.75,.9]]
    assert all(abs(a['V63_original_mm']-a['V73_mm'])<.0001 for a in strokes)
    projection=groove.rotate([90,0,0]).project();intended=o['ромб_маска'].manifold.rotate([90,0,0]).project()
    assert (intended-projection).area()<1e-5
    c=(current[0]+current[2])/2;h=(current[1]+current[3])/2
    depths=[]
    for sx in [-1,1]:
        for sz in [-1,1]:
            x=sx*c/2;z=2+sz*h/2
            def front(s):return min(float(t.position[1]) for t in s.ray_cast([x,-25,z],[x,0,z]))
            depth=front(body)-front(o['заготовка_мини'].manifold)
            assert abs(depth-.2)<.0003
            depths.append({'x_mm':x,'z_mm':z,'actual_depth_Y_mm':depth})
    source=o['ушко_копия_v72'].manifold;warped=o['ушко_до_прохода'].manifold
    widths=[]
    for y in [-18.8,-18.,-17.,-16.,-15.,-14.6,-14.]:
        a=source.rotate([90,0,0]).slice(y).bounds();b=warped.rotate([90,0,0]).slice(y).bounds()
        assert abs(b[2]-a[2]*v.x_factor(y))<.006
        widths.append({'Y_mm':y,'V72_width_mm':a[2]-a[0],'V73_width_mm':b[2]-b[0],'profile_X_factor':v.x_factor(y)})
    parts={}
    path=v.EX/'clover_keychain_v73_mini_parts.3mf'
    with zipfile.ZipFile(path) as z:root=ET.fromstring(z.read('3D/3dmodel.model'))
    for item in root.findall('.//m:object',NS):
        if item.find('m:mesh',NS) is None:continue
        vs=np.array([[float(t.get(a)) for a in ['x','y','z']] for t in item.findall('.//m:vertex',NS)],np.float32)
        fs=np.array([[int(t.get(a)) for a in ['v1','v2','v3']] for t in item.findall('.//m:triangle',NS)],np.uint32)
        solid=v.m.Manifold(v.m.Mesh(vs,fs))
        assert solid.status()==v.m.Error.NoError and len(solid.decompose())==1
        assert abs(solid.bounding_box()[2])<1e-5
        parts[item.get('name')]=solid
    assert len(parts)==5
    for i,(name,a) in enumerate(parts.items()):
        for other,b in list(parts.items())[i+1:]:assert (a^b).volume()<1e-5,(name,other)
    # The actual exported body, not just the intermediate construction.
    assert difference(parts['V73_mini_на_столе_body'] if 'V73_mini_на_столе_body' in parts else next(s for n,s in parts.items() if 'body' in n),body)<.001
    report={
        'source':'V72 copy of V63, smoothly narrowed in X only. V63 uncompressed engraving stroke restored.',
        'X_profile':{'root_factor':v.ROOT_X,'tip_factor':v.TIP_X,'range_Y_mm':[v.TAPER_START,v.TAPER_END],'interpolation':'clamped smoothstep; zero slope at ends','prewarp_max_edge_mm':.20},
        'actual_root_width_samples':widths,
        'actual_V63_vs_V73_groove_stroke_samples':strokes,
        'actual_groove_depth_samples':depths,
        'diamond_width_mm':bounds[3]-bounds[0],'diamond_height_mm':bounds[5]-bounds[2],'diamond_bounds_mm':list(bounds),
        'diamond_projected_missing_area_mm2':(intended-projection).area(),
        'diamond_depth_along_Y_mm':.20,'diamond_groove_volume_mm3':groove.volume(),
        'ear_root_width_before_mm':source.bounding_box()[3]-source.bounding_box()[0],
        'ear_root_width_after_mm':ear.bounding_box()[3]-ear.bounding_box()[0],
        'ear_root_bounds_mm':list(ear.bounding_box()),'ear_root_volume_mm3':ear.volume(),
        'ear_exterior_Z_symmetry_error_mm3':sym,'ear_added_outside_plain_mini_body_mm3':exterior.volume(),
        'ear_hole_diameter_mm':3.15,'ear_center_Y_mm':-22.7*v.SCALE,
        'body_height_mm':4.,'body_bounds_mm':list(body.bounding_box()),'body_volume_mm3':body.volume(),
        'seated_heart_protrusion_mm':2.,'nominal_travel_mm':.6,'stem_length_mm':2.62,
        'actual_3mf':{'mesh_count':5,'all_connected_and_valid':True,'all_on_bed':True,'pairwise_volume_overlap_mm3':0,'part_bounds_mm':{n:list(s.bounding_box()) for n,s in parts.items()}},
        'compatibility':'The standalone .forma files require the updated taper operation (components, range, smooth, start_factor, max_edge). 3MF is independent of the DSL.',
        'limitations':['No PETG print, slicer, strength, insertion force or fatigue verification.','Lower overhangs remain; support-free printing is not certified.','Discrete triangle warp is not an analytic surface-continuity certificate.']}
    out=ROOT/'docs/clover_v73_mini_audit.json';out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
