#!/usr/bin/env python3
"""Audit literal V63 affine copy, integrated MINI and actual exported 3MF meshes."""
from pathlib import Path
import sys,json,zipfile
from xml.etree import ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v74_mini as v
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
def difference(a,b):return (a-b).volume()+(b-a).volume()
def main():
    r=v.load((v.EX/'clover_keychain_v74_mini.forma').read_text());o=r.scene.objects
    p=v.load((v.EX/'clover_keychain_v73_mini.forma').read_text()).scene.objects
    ear=o['ушко_симметричное'].manifold;groove=o['ромб_канавка'].manifold;body=o['корпус_мини'].manifold
    exterior=ear-o['контур_мини'].manifold
    sym=difference(exterior,exterior.mirror([0,0,1]).translate([0,0,4]))
    assert sym<1e-5
    assert (groove-o['заготовка_мини'].manifold).volume()<1e-5
    assert (groove^body).volume()<1e-6
    assert (o['ушко_отверстие'].manifold^body).volume()<1e-6
    bounds=o['ромб_маска'].manifold.bounding_box()
    assert abs(bounds[2]-.25)<1e-6 and abs(bounds[5]-3.75)<1e-6
    def dims(mask,cz):
        ps=mask.rotate([90,0,0]).slice(-20).to_polygons()
        d=sorted([(max(abs(float(x)) for x,z in q),max(abs(float(z)+cz) for x,z in q)) for q in ps],reverse=True)
        return d[0]+d[1]
    def width(d,t):
        a,b,i,j=d;c=(a+i)/2;h=(b+j)/2;x=c*(1-t);z=h*t;n=(h/(c*c+h*h)**.5,c/(c*c+h*h)**.5)
        return (1-x/a-z/b)/(n[0]/a+n[1]/b)-(1-x/i-z/j)/(n[0]/i+n[1]/j)
    current=dims(o['ромб_маска'].manifold,2)
    strokes=[{'side_fraction':t,'V63_original_mm':width((8.5,5.4,7.8,4.8),t),'V74_mm':width(current,t)} for t in [.1,.25,.5,.75,.9]]
    assert all(abs(a['V63_original_mm']-a['V74_mm'])<.0001 for a in strokes)
    projection=groove.rotate([90,0,0]).project();intended=o['ромб_маска'].manifold.rotate([90,0,0]).project()
    assert (intended-projection).area()<1e-5
    assert len(groove.decompose())==1 and len(projection.to_polygons())==2
    assert (groove-o['корпус_до_ромба'].manifold).volume()<1e-6
    gaps={n:groove.min_gap(o['карман_'+n].manifold,2) for n in ['верх','право','низ','лево']}
    assert min(gaps.values())>.8
    bore_gap=groove.min_gap(o['ушко_отверстие'].manifold,2)
    assert bore_gap>.5
    ox,oh,ix,ih=current
    outer=[(-ox,2),(0,2-oh),(ox,2),(0,2+oh)];inner=[(-ix,2),(0,2-ih),(ix,2),(0,2+ih)]
    errors=[];depths=[]
    pre=o['корпус_до_ромба'].manifold
    for i in range(4):
        j=(i+1)%4
        for t in np.linspace(0,1,65):
            a=np.array(outer[i])*(1-t)+np.array(outer[j])*t
            b=np.array(inner[i])*(1-t)+np.array(inner[j])*t
            for across in [.1,.5,.9]:
                x,z=a*(1-across)+b*across
                def front(s):
                    hits=s.ray_cast([float(x),-30,float(z)],[float(x),0,float(z)])
                    assert hits
                    return min(float(q.position[1]) for q in hits)
                depth=front(body)-front(pre);errors.append(abs(depth-.2));depths.append(depth)
    assert max(errors)<.001
    oldheart=p['сердце_мест'].manifold;heart=o['сердце_мест'].manifold
    anchor=oldheart.bounding_box()[1];shift=(1-v.HEART_XY)*anchor
    for name in ['сердце_мест','ножка_мини','кайма_мини','карман_верх']:
        target=p[name].manifold.scale([v.HEART_XY,v.HEART_XY,1]).translate([0,shift,0])
        assert difference(o[name].manifold,target)<2e-5
    assert abs(heart.bounding_box()[1]-anchor)<1e-6
    inward=((oldheart.bounding_box()[1]+oldheart.bounding_box()[4])-(heart.bounding_box()[1]+heart.bounding_box()[4]))/2
    parts={}
    path=v.EX/'clover_keychain_v74_mini_parts.3mf'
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
    assert difference(parts['V74_mini_на_столе_body'] if 'V74_mini_на_столе_body' in parts else next(s for n,s in parts.items() if 'body' in n),body)<.001
    report={
        'source':'Compact V63-surface ear; reduced V73 hearts/pockets with anchored inner tips; full closed exterior engraving.',
        'heart_XY_scale':v.HEART_XY,'heart_XY_area_ratio':v.HEART_XY**2,'heart_inner_tip_Y_before_mm':anchor,'heart_inner_tip_Y_after_mm':heart.bounding_box()[1],
        'heart_radial_bbox_center_inward_mm':inward,'heart_post_scale_translation_Y_mm':shift,
        'ear_shape':{'X_root_from_V72':v.ROOT_X,'X_tip_from_V72':v.TIP_X,'Y_scale':v.EAR_Y,'Z_scale_from_V73':v.EAR_Z,'bore_outward_translation_mm':v.BORE_OUT},
        'groove_to_cavity_min_gaps_mm':gaps,'groove_to_ear_bore_min_gap_mm':bore_gap,
        'closed_groove_component_count':len(groove.decompose()),'closed_groove_XZ_contours':len(projection.to_polygons()),
        'actual_V63_vs_V74_groove_stroke_samples':strokes,
        'actual_full_band_visible_depth':{'sample_count':len(errors),'rails_across_band':[.1,.5,.9],'points_per_side_per_rail':65,'all_four_sides_checked':True,'minimum_mm':min(depths),'maximum_mm':max(depths),'maximum_error_from_0_20_mm':max(errors)},
        'diamond_width_mm':bounds[3]-bounds[0],'diamond_height_mm':bounds[5]-bounds[2],'diamond_bounds_mm':list(bounds),
        'diamond_projected_missing_area_mm2':(intended-projection).area(),
        'diamond_depth_along_Y_mm':.20,'diamond_groove_volume_mm3':groove.volume(),
        'ear_root_width_before_mm':p['ушко_симметричное'].manifold.bounding_box()[3]-p['ушко_симметричное'].manifold.bounding_box()[0],
        'ear_root_width_after_mm':ear.bounding_box()[3]-ear.bounding_box()[0],
        'ear_front_Y_before_mm':p['ушко_симметричное'].manifold.bounding_box()[1],
        'ear_root_bounds_mm':list(ear.bounding_box()),'ear_root_volume_mm3':ear.volume(),
        'ear_exterior_Z_symmetry_error_mm3':sym,'ear_added_outside_plain_mini_body_mm3':exterior.volume(),
        'ear_hole_diameter_mm':3.15,'ear_center_Y_mm':-22.7*v.SCALE-v.BORE_OUT,
        'body_height_mm':4.,'body_bounds_mm':list(body.bounding_box()),'body_volume_mm3':body.volume(),
        'seated_heart_protrusion_mm':2.,'nominal_travel_mm':.6,'stem_length_mm':2.62,
        'actual_3mf':{'mesh_count':5,'all_connected_and_valid':True,'all_on_bed':True,'pairwise_volume_overlap_mm3':0,'part_bounds_mm':{n:list(s.bounding_box()) for n,s in parts.items()}},
        'compatibility':'The standalone .forma files require the taper extension from V73. 3MF is independent of the DSL.',
        'limitations':['No PETG print, slicer, insertion force, fatigue or strength validation.','Compact front contour is an approximation of the sketch, not a calibrated trace.','Bore moved 0.7mm outward to leave a solid web behind the complete diamond.','Ear flattened to make room for the complete engraving. Lower overhangs remain.']}
    out=ROOT/'docs/clover_v74_mini_audit.json';out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
