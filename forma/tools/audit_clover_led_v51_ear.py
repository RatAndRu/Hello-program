#!/usr/bin/env python3
"""Audit the exact checked-in 3MF body meshes and optionally export temporary slice STLs."""
from pathlib import Path
from xml.etree import ElementTree as ET
import argparse,zipfile,struct,json,hashlib
import numpy as np
import manifold3d as m
EX=Path(__file__).resolve().parents[1]/'examples'
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}

def mesh_arrays(version,tag):
    with zipfile.ZipFile(EX/f'clover_keychain_led_v{version}_{tag}_parts.3mf') as z:r=ET.fromstring(z.read('3D/3dmodel.model'))
    o=next(o for o in r.findall('.//m:object',NS) if o.get('name','').endswith('body_face_on_bed'))
    vs=np.array([[float(t.get(a)) for a in ['x','y','z']] for t in o.findall('.//m:vertex',NS)],np.float32)
    fs=np.array([[int(t.get(a)) for a in ['v1','v2','v3']] for t in o.findall('.//m:triangle',NS)],np.uint32)
    return vs,fs

def native_body(version,tag):
    vs,fs=mesh_arrays(version,tag);b=m.Manifold(m.Mesh(vs,fs))
    assert b.status()==m.Error.NoError
    shift=[26.39,34 if tag=='center' else 28.65,4.2 if tag=='center' else 4]
    b=b.translate([-x for x in shift]).rotate([180,0,0])
    return b if tag=='center' else b.rotate([0,0,180])

def audit(version,tag):
    b=native_body(version,tag);mid=-1.8 if tag=='center' else -1.9
    inner=np.array([[-7.8,0],[0,-4.8],[7.8,0],[0,4.8]])
    outer=np.array([[-8.5,0],[0,-5.4],[8.5,0],[0,5.4]])
    rows=[]
    for f in [.05,.25,.5,.75,.95]:
        p=inner*(1-f)+outer*f
        for k in range(4):
            for t in np.linspace(0,1,81):
                x,z=p[k]*(1-t)+p[(k+1)%4]*t;z+=mid
                hits=b.ray_cast([float(x),30,float(z)],[float(x),15,float(z)])
                floor=hits[0].position[1]-(hits[1].position[1] if len(hits)>1 else 15) if hits else 0
                rows.append((floor,float(x),float(z)))
    window=m.Manifold.cube([19,10,13]).translate([-9.5,19,-8]);part=b^window;ref=part.mirror([1,0,0])
    return {'version':version,'tag':tag,'probe_count':len(rows),'min_first_wall_Y_mm':min(r[0] for r in rows),
            'probes_below_0_8_mm':sum(r[0]<.8 for r in rows),'weakest_probe':min(rows),
            'ear_root_X_asymmetry_mm3':(part-ref).volume()+(ref-part).volume()}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--stl-dir',type=Path);parser.add_argument('--exact-floor',action='store_true');args=parser.parse_args()
    report={'note':'3MF mesh geometry audit, not physical strength or support-free certification. Y-wall measures are ray segments, not global minimum wall distances.','results':[]}
    for version in [50,51]:
        for tag in ['center','side']:
            result=audit(version,tag)
            if args.exact_floor and version==51:
                import make_clover_led_v51_ear_floor as generator
                objects=generator.load((EX/f'clover_keychain_led_v51_{tag}.forma').read_text()).scene.objects
                cutter=objects['ромб_канавка_v51'].manifold;body=objects['корпус_клевера'].manifold
                sign=-1 if tag=='side' else 1
                result['backing_strip_missing_mm3']={str(t):(cutter.translate([0,-sign*t,0])-body).volume() for t in [.2,.4,.6,.8]}

            if args.stl_dir:
                vs,fs=mesh_arrays(version,tag);out=bytearray(b'V51 ear comparison diagnostic'.ljust(80,b' ')+struct.pack('<I',len(fs)))
                for f in fs:out.extend(struct.pack('<12fH',0,0,0,*vs[f].ravel(),0))
                args.stl_dir.mkdir(parents=True,exist_ok=True)
                name=f'v{version}_{tag}.stl';(args.stl_dir/name).write_bytes(out)
                result['diagnostic_stl']=name;result['stl_sha256']=hashlib.sha256(out).hexdigest()
            report['results'].append(result);print(result,flush=True)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
