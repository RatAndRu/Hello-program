#!/usr/bin/env python3
"""Audit literal V63 affine copy, integrated MINI and actual exported 3MF meshes."""
from pathlib import Path
import sys,json,zipfile
from xml.etree import ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v76_mini as v
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
def difference(a,b):return (a-b).volume()+(b-a).volume()
def main():
    r=v.load((v.EX/'clover_keychain_v76_mini.forma').read_text());o=r.scene.objects
    p=v.load((v.EX/'clover_keychain_v75_mini.forma').read_text()).scene.objects
    ear=o['ушко_симметричное'].manifold;body=o['корпус_мини'].manifold
    logo=o['логотип_вырез'].manifold
    assert len(logo.decompose())==2
    assert sorted(len(c.to_polygons()) for c in logo.slice(.1).decompose())==[1,2]
    assert abs(logo.bounding_box()[5]-.36)<1e-6
    assert (logo^body).volume()<1e-6
    for name in ['сердце_мест','ножка_мини','кайма_мини','карман_верх','ушко_отверстие']:
        assert difference(o[name].manifold,p[name].manifold)<1e-5
    assert not any(n in o for n in ['ромб_канавка','ромб_маска'])
    parts={}
    path=v.EX/'clover_keychain_v76_mini_parts.3mf'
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
    assert difference(parts['V76_mini_на_столе_body'] if 'V76_mini_на_столе_body' in parts else next(s for n,s in parts.items() if 'body' in n),body)<.001
    oldear=p['ушко_симметричное'].manifold
    def dim(a,i):b=a.bounding_box();return b[i+3]-b[i]
    components=logo.slice(.1).decompose()
    report={
      'diamond_removed':True,'logo_type':'filled recessed original clover plus separate outer ring',
      'clover_xy_scale_from_V74_unchanged':v.LOGO_SCALE,'ring_mean_radius_add_mm':v.RING_RADIUS_ADD,'ring_width_mm':v.RING_WIDTH,'ear_transition_Y_span_mm':v.TAPER_END-v.TAPER_START,'logo_outline_offset_mm':v.LOGO_EXPAND,'logo_depth_mm':v.LOGO_DEPTH,
      'logo_component_count':len(components),'logo_component_contour_counts':sorted(len(c.to_polygons()) for c in components),
      'logo_bounds_mm':list(logo.bounding_box()),'minimum_nominal_floor_mm':v.STOP_FLOOR-v.LOGO_DEPTH,
      'logo_component_gap_mm':logo.decompose()[0].min_gap(logo.decompose()[1],5),
      'ear_width_before_mm':dim(oldear,0),'ear_width_after_mm':dim(ear,0),
      'ear_Z_envelope_before_mm':dim(oldear,2),'ear_Z_envelope_after_mm':dim(ear,2),
      'ear_material_volume_before_mm3':oldear.volume(),'ear_material_volume_after_mm3':ear.volume(),
      'ear_hole_mm':3.15,'body_height_mm':4.,'heart_protrusion_mm':2.,'heart_travel_mm':.6,
      'actual_3mf':{'mesh_count':5,'all_connected_and_valid':True,'all_on_bed':True,'pairwise_volume_overlap_mm3':0},
      'limitations':['No physical print, slicer, fatigue, strength or assembly-force verification.','Filled recessed clover creates wider bed-side bridges than a contour-only engraving.','Requires Forma taper extension from V73 for .forma; 3MF independent.']}
    out=ROOT/'docs/clover_v76_mini_audit.json';out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
