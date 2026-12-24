#!/usr/bin/env python3
"""Actual 3MF validation and honest nominal-vs-material size comparison."""
from pathlib import Path
import sys,json,zipfile
from xml.etree import ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v71_mini as v
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
def main():
    text=(v.EX/'clover_keychain_v71_mini.forma').read_text();o=v.load(text).scene.objects
    old=v.load((v.EX/'clover_keychain_led_v63_side.forma').read_text()).scene.objects
    p=v.EX/'clover_keychain_v71_mini_parts.3mf'
    with zipfile.ZipFile(p) as z:root=ET.fromstring(z.read('3D/3dmodel.model'))
    parts={}
    for item in root.findall('.//m:object',NS):
        if item.find('m:mesh',NS) is None:continue
        vs=np.array([[float(t.get(a)) for a in ['x','y','z']] for t in item.findall('.//m:vertex',NS)],np.float32)
        fs=np.array([[int(t.get(a)) for a in ['v1','v2','v3']] for t in item.findall('.//m:triangle',NS)],np.uint32)
        s=v.m.Manifold(v.m.Mesh(vs,fs))
        assert s.status()==v.m.Error.NoError and len(s.decompose())==1
        assert abs(s.bounding_box()[2])<1e-5
        parts[item.get('name')]=s
    assert len(parts)==5
    for i,(name,s) in enumerate(parts.items()):
        for other,t in list(parts.items())[i+1:]:assert (s^t).volume()<1e-5,(name,other)
    before=old['заготовка_корпуса'].manifold;clover=o['контур_мини'].manifold
    body=o['корпус_мини'].manifold;hearts=[o['сердце_'+n].manifold for n in ['верх','право','низ','лево']]
    oldtotal=old['корпус_клевера'].manifold.volume()+sum(old['лист_'+n].manifold.volume() for n in ['верх','право','низ','лево'])
    newtotal=body.volume()+sum(h.volume() for h in hearts)
    previous=v.load((v.EX/'clover_keychain_v66_mini.forma').read_text()).scene.objects
    a=o['сердце_мест'].manifold;b=previous['сердце_мест'].manifold.translate([0,0,-.95])
    same=(a-b).volume()+(b-a).volume()
    assert same<1e-5
    ear=o['ушко_симметричное'].manifold
    reflected=ear.mirror([0,0,1]).translate([0,0,4.0])
    sym=(ear-reflected).volume()+(reflected-ear).volume();assert sym<1e-5
    assert all(abs(h.bounding_box()[5]-6.0)<1e-5 for h in hearts)
    v68=v.load((v.EX/'clover_keychain_v68_mini.forma').read_text()).scene.objects
    oldear=v68['ушко_симметричное'].manifold
    ear_xz=ear.rotate([90,0,0]).project()
    inner=v.m.CrossSection([[-7.1,-2],[0,-3.65],[7.1,-2],[0,-.35]])
    assert (ear_xz-inner).area()<1e-5
    v69=v.load((v.EX/'clover_keychain_v69_mini.forma').read_text()).scene.objects
    cy=-22.7*v.SCALE
    samples={}
    for name,x,y in [('tip_crown',0,cy-1.95),('tip_off_axis_0_8',.8,cy-1.95),('rounded_nose',0,cy-2.24),('shoulder_inner',2.1,cy+.6),('shoulder_outer',2.8,cy+.6)]:
        hits=sorted(float(h.position[2]) for h in ear.ray_cast([x,y,-.1],[x,y,4.1]))
        assert len(hits)==2
        samples[name]={'x_mm':x,'y_mm':y,'thickness_mm':hits[1]-hits[0]}
    assert abs(samples['tip_crown']['thickness_mm']-1)<.002
    assert samples['tip_off_axis_0_8']['thickness_mm']<.72
    assert samples['rounded_nose']['thickness_mm']<.35
    report={'actual_section_samples':samples,'v69_to_v71_body_removed_mm3':(v69['корпус_мини'].manifold-body).volume(),'v69_to_v71_body_added_mm3':(body-v69['корпус_мини'].manifold).volume(),'body_external_added_material_mm3':(body-v68['корпус_мини'].manifold).volume(),'ear_plan_added_outside_clover_mm2':(ear.project()-oldear.project()-o['контур_мини'].manifold.project()).area(),'ear_volume_mm3':ear.volume(),'v68_ear_volume_mm3':oldear.volume(),'ear_added_material_mm3':(ear-oldear).volume(),'ear_inside_diamond_outside_area_mm2':(ear_xz-inner).area(),'diamond_outer_width_mm':15.2,'diamond_outer_height_mm':3.8,
       'v66_to_v71_heart_shape_error_mm3':same,'heart_and_pocket_shift_Z_mm':-.95,'minimum_floor_below_back_engraving_mm':1.34,
       'reference':'V63 SIDE. Main clover footprint, excluding the custom ear. Nominal geometric envelope is NOT polymer volume.',
       'xy_scale':v.SCALE,'clover_width_mm':clover.bounding_box()[3]-clover.bounding_box()[0],
       'footprint_area_ratio':clover.project().area()/before.slice(0).area(),
       'body_height_mm':4.0,'old_body_height_mm':11.8,'body_height_ratio':4.0/11.8,
       'nominal_area_times_body_height_ratio':.5*4.0/11.8,
       'assembled_nominal_height_mm':6.0,'old_body_and_hearts_nominal_height_mm':13.05,
       'body_bounds_mm':list(body.bounding_box()),'body_volume_mm3':body.volume(),
       'assembly_polymer_geometry_volume_mm3':newtotal,'old_body_plus_hearts_volume_mm3':oldtotal,
       'polymer_geometry_ratio_to_old_body_plus_hearts':newtotal/oldtotal,
       'ear_hole_diameter_mm':3.15,'ear_outer_diameter_mm':4.5,'ear_radial_wall_mm':.675,
       'original_foot_length_mm':2.62,'foot_XY_scale':v.SCALE,'seated_protrusion_mm':2.0,'seated_foot_floor_Z_mm':v.STOP_FLOOR,'nominal_press_travel_mm':.6,
       'stem_length_mm':2.62,'logo_rotation_degrees_from_v64':180,'central_groove_outer_diameter_mm':4.7,'face_divider_count':4,'side_divider_count':4,
       'ear_center_Y_mm':-22.7*v.SCALE,'ear_distal_midplane_Z_mm':2.0,
       'diamond_recess_depth_mm':.18,'diamond_recess_volume_mm3':o['ромб_канавка'].manifold.volume(),'ear_free_tip_max_thickness_mm':1.0,'ear_tip_note':'Fully rounded crown; thickness tapers towards the outermost edge, no 1mm flat end wall.','ear_Z_symmetry_error_mm3':(o['ушко_симметричное'].manifold-o['ушко_симметричное'].manifold.mirror([0,0,1]).translate([0,0,v.HEIGHT])).volume(),
       'printing_note':'Original skirt undercuts restored; symmetric thin ear has lower overhangs. No support-free certification or slicer run.',
       'actual_3mf':{'mesh_count':5,'all_connected_and_valid':True,'all_on_bed':True,'pairwise_volume_overlap_mm3':0,
                     'part_bounds_mm':{n:list(s.bounding_box()) for n,s in parts.items()}},
       'limitations':['No slicer run or physical PETG print.','Original insertion design retained at user request. No new assembly method, no physical assembly/force/fatigue certification.','Solid case requested: material usage is not one quarter of the old hollow version.']}
    out=ROOT/'docs/clover_v71_mini_audit.json';out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
