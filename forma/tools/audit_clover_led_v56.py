"""Round-trip 3MF check; no physical print certification."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v56_pocket_ramp as v
from audit_clover_led_v51_ear import mesh_arrays

def main():
    report={'note':'Actual 3MF body audit. Physical PETG fit, strength, breakaway forces and support-free printing untested.','variants':{}}
    for tag in ['center','side']:
        vertices,faces=mesh_arrays(56,tag);body=v.m.Manifold(v.m.Mesh(vertices,faces))
        assert body.status()==v.m.Error.NoError and len(body.decompose())==1
        shift=[26.39,34 if tag=='center' else 28.65,4.2 if tag=='center' else 4.0]
        body=body.translate([-x for x in shift]).rotate([180,0,0])
        c=lambda r:v.m.CrossSection.circle(r,128)
        region=c(4.04)-c(3.16);z=3.8 if tag=='center' else 3.6
        missing={str(round(float(h),4)):(region-body.slice(float(h))).area() for h in np.linspace(z-.7,z-.01,8)}
        obstruction=(region^body.slice(z+.1)).area()
        assert max(missing.values())<1e-4 and obstruction<1e-4
        path=v.EX/f'clover_keychain_led_v56_{tag}_parts.3mf'
        report['variants'][tag]={'body_components':1,'mesh_status':str(body.status()),'missing_floor_area_mm2':missing,'groove_obstruction_mm2':obstruction,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    (ROOT/'docs/clover_led_v56_audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
