"""Inspect actual 3MF pocket openings below the perimeter contacts."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v58_perimeter_support as v
from audit_clover_led_v51_ear import mesh_arrays

def main():
    report={'note':'Actual mesh audit, not a physical PETG/slicer certification. Hollow supports are OUTSIDE the pocket; middle remains empty.','variants':{}}
    for tag in ['center','side']:
        vs,fs=mesh_arrays(58,tag);b=v.m.Manifold(v.m.Mesh(vs,fs))
        assert b.status()==v.m.Error.NoError and len(b.decompose())==1
        o=v.load((v.EX/f'clover_keychain_led_v58_{tag}.forma').read_text()).scene.objects
        shift=[26.39,34 if tag=='center' else 28.65,4.2 if tag=='center' else 4.0]
        pocket=o['выемка_ножки'].manifold.translate([0,-.5,0]);holes=[]
        for angle in [0,-90,180,90]:
            shape=pocket.rotate([0,0,angle]).rotate([180,0,0]).translate(shift).project()
            interior=shape.offset(-.01)
            obstruction={str(z):(b.slice(z)^interior).area() for z in [.1,.5,1.5,2.75,2.90,3.10,3.40]}
            assert max(obstruction.values())<1e-4
            bounds=shape.bounds();x=(bounds[0]+bounds[2])/2;y=(bounds[1]+bounds[3])/2
            hits=b.ray_cast([x,y,.401],[x,y,8.0]);assert hits
            first=float(hits[0].position[2]);assert abs(first-3.50)<1e-4
            holes.append({'angle':angle,'interior_obstruction_mm2':obstruction,'first_material_at_pocket_center_Z':first})
        p=v.EX/f'clover_keychain_led_v58_{tag}_parts.3mf'
        report['variants'][tag]={'body_components':1,'mesh_status':str(b.status()),'pockets':holes,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    (ROOT/'docs/clover_led_v58_audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
