"""Audit OUTER groove wall in exported 3MF; independent of source solids."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v57_outer_led_wall as v
from audit_clover_led_v51_ear import mesh_arrays

def main():
    report={'note':'Geometry of real 3MF meshes, not a guarantee of two slicer perimeters or PETG strength. Radial rays measure the first material interval, not global normal wall thickness.','variants':{}}
    for tag in ['center','side']:
        vertices,faces=mesh_arrays(57,tag);b=v.m.Manifold(v.m.Mesh(vertices,faces))
        assert b.status()==v.m.Error.NoError and len(b.decompose())==1
        shift=[26.39,34 if tag=='center' else 28.65,4.2 if tag=='center' else 4.0]
        b=b.translate([-x for x in shift]).rotate([180,0,0])
        c=lambda r:v.m.CrossSection.circle(r,128)
        floor=3.8 if tag=='center' else 3.6;top=4.2 if tag=='center' else 4.0
        wall=c(4.84)-c(3.91);groove=c(3.89)-c(3.16)
        missing={str(round(float(z),4)):(wall-b.slice(float(z))).area() for z in np.linspace(floor+.01,top-.01,9)}
        assert max(missing.values())<1e-4
        void=(groove^b.slice(floor+.1)).area();assert void<1e-4
        bottom={str(round(float(z),4)):(groove-b.slice(float(z))).area() for z in np.linspace(floor-.7,floor-.01,8)}
        assert max(bottom.values())<1e-4
        thickness=[]
        for a in np.linspace(0,2*np.pi,720,endpoint=False):
            d=np.array([np.cos(a),np.sin(a)]);z=(floor+top)/2
            hits=b.ray_cast([*(d*3.85),z],[*(d*5.40),z])
            assert hits,(tag,a)
            entry=np.linalg.norm(hits[0].position[:2]);exit=np.linalg.norm(hits[1].position[:2]) if len(hits)>1 else 5.40
            thickness.append(float(exit-entry))
        assert min(thickness)>.945
        p=v.EX/f'clover_keychain_led_v57_{tag}_parts.3mf'
        report['variants'][tag]={'body_components':1,'missing_outer_wall_area_mm2':missing,'groove_obstruction_area_mm2':void,'missing_floor_area_mm2':bottom,'radial_probes':720,'minimum_first_radial_wall_mm':min(thickness),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    p=ROOT/'docs/clover_led_v57_audit.json';p.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
