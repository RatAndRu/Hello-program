#!/usr/bin/env python3
"""Verify real exports and support/body contacts; not a slicing or physical test."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v54_four_supports as v
from audit_clover_led_v51_ear import mesh_arrays

def main():
    result={'note':'Geometric validation only. No physical PETG or slicer certification.','variants':{}}
    for tag in ['center','side']:
        src=v.load((v.EX/f'clover_keychain_led_v54_{tag}.forma').read_text()).scene.objects
        p=v.EX/f'clover_keychain_led_v54_{tag}_parts.forma'
        o=v.load(p.read_text()).scene.objects
        body=src['корпус_клевера'].manifold.rotate([180,0,0])
        shift=np.array(o['на_столе_body_face_on_bed'].manifold.bounding_box())[:3]-np.array(body.bounding_box())[:3]
        body=body.translate(shift)
        contacts=[]
        for i in range(4):
            s=o[f'отрывная_опора_сердца_{i}'].manifold
            unexpected=sum(max(0.,(o[f'опора_{i}_{n}'].manifold^body).volume()) for n in ['колонна_0','колонна_1','колонна_2','колонна_3','крыша_0','крыша_1'])
            assert unexpected<1e-6,(tag,i,unexpected)
            assert 0<(s^body).volume()<.1
            assert len(s.decompose())==1
            contacts.append({'heart_index':i,'components':len(s.decompose()),'body_contact_mm3':(s^body).volume(),'non_tooth_contact_mm3':unexpected})
        vertices,faces=mesh_arrays(54,tag);exported=v.m.Manifold(v.m.Mesh(vertices,faces))
        assert exported.status()==v.m.Error.NoError
        exported=exported.translate(-shift).rotate([180,0,0])
        z=3.8 if tag=='center' else 3.6
        region=v.m.CrossSection.circle(4.04,128)-v.m.CrossSection.circle(3.06,128)
        floor={str(round(float(h),3)):(region-exported.slice(float(h))).area() for h in np.linspace(z-.7,z-.01,8)}
        void=(region^exported.slice(z+.1)).area()
        assert max(floor.values())<1e-4
        assert void<1e-4
        result['variants'][tag]={'support_contacts':contacts,'export_body_components':len(exported.decompose()),'groove_floor_missing_area_mm2':floor,'groove_obstruction_area_mm2':void,'3mf_sha256':hashlib.sha256(p.with_suffix('.3mf').read_bytes()).hexdigest()}
    (ROOT/'docs/clover_led_v54_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
