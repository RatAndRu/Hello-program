#!/usr/bin/env python3
"""Audit literal V63 affine copy, integrated MINI and actual exported 3MF meshes."""
from pathlib import Path
import sys,json,zipfile
from xml.etree import ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v72_mini as v
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
def difference(a,b):return (a-b).volume()+(b-a).volume()
def main():
    r=v.load((v.EX/'clover_keychain_v72_mini.forma').read_text());o=r.scene.objects
    p=v.load((v.EX/'clover_keychain_led_v63_side.forma').read_text()).scene.objects
    def transform(a):return a.scale([1,1,v.Z_SCALE]).translate([0,v.EAR_DY,v.EAR_DZ])
    pre=p['корпус_до_ромба_v51'].manifold
    field=p['ромб_ушка_маска'].manifold.hull()
    native=(p['ушко'].manifold+p['наплыв_плавный'].manifold+p['ромб_опора'].manifold+(pre^field))^pre
    ear=o['ушко_симметричное'].manifold;groove=o['ромб_канавка'].manifold;body=o['корпус_мини'].manifold
    errors={'ear_root':difference(ear,transform(native))}
    for target,source in [('ромб_маска','ромб_ушка_маска'),('ромб_канавка','ромб_канавка_v51'),('ушко_отверстие','отверстие_сегмента')]:
        errors[target]=difference(o[target].manifold,transform(p[source].manifold))
    assert all(e<2e-5 for e in errors.values()),errors
    exterior=ear-o['контур_мини'].manifold
    sym=difference(exterior,exterior.mirror([0,0,1]).translate([0,0,4]))
    assert sym<1e-5
    assert (groove-o['заготовка_мини'].manifold).volume()<1e-5
    assert (groove^body).volume()<1e-6
    assert (o['ушко_отверстие'].manifold^body).volume()<1e-6
    bounds=o['ромб_маска'].manifold.bounding_box()
    assert bounds[2]>0 and bounds[5]<4 and abs(bounds[3]-bounds[0]-17)<1e-6
    parts={}
    path=v.EX/'clover_keychain_v72_mini_parts.3mf'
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
    assert difference(parts['V72_mini_на_столе_body'] if 'V72_mini_на_столе_body' in parts else next(s for n,s in parts.items() if 'body' in n),body)<.001
    report={
        'source':'clover_keychain_led_v63_side.forma, completed root and V51 surface engraving',
        'transform':{'scale_xyz':[1,1,v.Z_SCALE],'translation_xyz_mm':[0,v.EAR_DY,v.EAR_DZ],'source_center_Z_mm':-1.9,'target_center_Z_mm':2.0},
        'affine_copy_symmetric_difference_mm3':errors,
        'ear_exterior_Z_symmetry_error_mm3':sym,
        'source_internal_cavities_note':'The selected original skin has old internal cavities. It is unioned into the solid MINI, not used as a cutter; MINI pockets are cut afterwards.',
        'diamond_width_mm':17.,'diamond_height_mm':10.8*v.Z_SCALE,'diamond_bounds_mm':list(bounds),'diamond_depth_along_Y_mm':.20,
        'copied_diamond_groove_volume_mm3':groove.volume(),
        'copied_ear_root_bounds_mm':list(ear.bounding_box()),'copied_ear_root_volume_mm3':ear.volume(),
        'ear_added_outside_plain_mini_body_mm3':exterior.volume(),
        'original_ring_3_2mm_scaled_thickness_mm':3.2*v.Z_SCALE,
        'ear_hole_diameter_mm':3.15,'ear_center_Y_mm':-22.7*v.SCALE,
        'body_height_mm':4.,'body_bounds_mm':list(body.bounding_box()),'body_volume_mm3':body.volume(),
        'seated_heart_protrusion_mm':2.,'nominal_travel_mm':.6,'stem_length_mm':2.62,
        'actual_3mf':{'mesh_count':5,'all_connected_and_valid':True,'all_on_bed':True,'pairwise_volume_overlap_mm3':0,'part_bounds_mm':{n:list(s.bounding_box()) for n,s in parts.items()}},
        'limitations':['Original XY dimensions intentionally retained: ear and 17mm diamond are larger in plan than V71.','No PETG print, slicer, strength, insertion force or fatigue verification.','Underside overhangs remain; support-free printing is not certified.','The V63 local skin below the engraving is included so the copied diamond is not a floating frame.']}
    out=ROOT/'docs/clover_v72_mini_audit.json';out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
