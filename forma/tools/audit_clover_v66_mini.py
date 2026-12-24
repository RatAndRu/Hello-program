#!/usr/bin/env python3
"""Actual 3MF validation and honest nominal-vs-material size comparison."""
from pathlib import Path
import sys,json,zipfile
from xml.etree import ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v66_mini as v
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
def main():
    text=(v.EX/'clover_keychain_v66_mini.forma').read_text();o=v.load(text).scene.objects
    old=v.load((v.EX/'clover_keychain_led_v63_side.forma').read_text()).scene.objects
    p=v.EX/'clover_keychain_v66_mini_parts.3mf'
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
    oldmini=v.load((v.EX/'clover_keychain_v65_mini.forma').read_text()).scene.objects
    bh=oldmini['корпус_мини'].manifold;hh=oldmini['сердце_верх'].manifold
    lo,hi=0.,1.
    for _ in range(30):
        mid=(lo+hi)/2
        if (hh.translate([0,0,-mid])^bh).volume()>1e-8:hi=mid
        else:lo=mid
    report={'v65_first_stop_downward_travel_mm':lo,'v65_protrusion_at_first_stop_mm':hh.bounding_box()[5]-lo-4.95,
       'reference':'V63 SIDE. Main clover footprint, excluding the custom ear. Nominal geometric envelope is NOT polymer volume.',
       'xy_scale':v.SCALE,'clover_width_mm':clover.bounding_box()[3]-clover.bounding_box()[0],
       'footprint_area_ratio':clover.project().area()/before.slice(0).area(),
       'body_height_mm':4.95,'old_body_height_mm':11.8,'body_height_ratio':4.95/11.8,
       'nominal_area_times_body_height_ratio':.5*4.95/11.8,
       'assembled_nominal_height_mm':6.95,'old_body_and_hearts_nominal_height_mm':13.05,
       'body_bounds_mm':list(body.bounding_box()),'body_volume_mm3':body.volume(),
       'assembly_polymer_geometry_volume_mm3':newtotal,'old_body_plus_hearts_volume_mm3':oldtotal,
       'polymer_geometry_ratio_to_old_body_plus_hearts':newtotal/oldtotal,
       'ear_hole_diameter_mm':3.15,'ear_outer_diameter_mm':4.8,'ear_radial_wall_mm':.825,
       'original_foot_length_mm':2.62,'foot_XY_scale':v.SCALE,'seated_protrusion_mm':2.0,'seated_foot_floor_Z_mm':v.STOP_FLOOR,'nominal_press_travel_mm':.6,
       'stem_length_mm':2.62,'logo_rotation_degrees_from_v64':180,'central_groove_outer_diameter_mm':4.7,'face_divider_count':4,'side_divider_count':4,
       'ear_center_Y_mm':-22.7*v.SCALE,'ear_distal_midplane_Z_mm':4.95/2,
       'ear_tip_thickness_mm':1.4,'ear_Z_symmetry_error_mm3':(o['ушко_симметричное'].manifold-o['ушко_симметричное'].manifold.mirror([0,0,1]).translate([0,0,v.HEIGHT])).volume(),
       'printing_note':'Original skirt undercuts restored; symmetric thin ear has lower overhangs. No support-free certification or slicer run.',
       'actual_3mf':{'mesh_count':5,'all_connected_and_valid':True,'all_on_bed':True,'pairwise_volume_overlap_mm3':0,
                     'part_bounds_mm':{n:list(s.bounding_box()) for n,s in parts.items()}},
       'limitations':['No slicer run or physical PETG print.','Original insertion design retained at user request. No new assembly method, no physical assembly/force/fatigue certification.','Solid case requested: material usage is not one quarter of the old hollow version.']}
    out=ROOT/'docs/clover_v66_mini_audit.json';out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
