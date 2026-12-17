#!/usr/bin/env python3
"""Extract the printed SIDE body from the actual 3MF for a temporary Cura diagnostic.
No printer profile or G-code is produced. Does not repair or alter the mesh.
"""
from pathlib import Path
from xml.etree import ElementTree as ET
import argparse,zipfile,struct,hashlib
EX=Path(__file__).resolve().parents[1]/'examples'
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}

def extract():
    with zipfile.ZipFile(EX/'clover_keychain_led_v49_side_parts.3mf') as z:
        root=ET.fromstring(z.read('3D/3dmodel.model'))
    obj=next(o for o in root.findall('.//m:resources/m:object',NS) if o.get('name','').endswith('body_face_on_bed'))
    item=next(i for i in root.findall('.//m:build/m:item',NS) if i.get('objectid')==obj.get('id'))
    assert item.get('transform','1 0 0 0 1 0 0 0 1 0 0 0')=='1 0 0 0 1 0 0 0 1 0 0 0','Unexpected build transform'
    vertices=[[float(p.get(n)) for n in ['x','y','z']] for p in obj.findall('.//m:vertex',NS)]
    faces=[[int(p.get(n)) for n in ['v1','v2','v3']] for p in obj.findall('.//m:triangle',NS)]
    out=bytearray(b'V49 side diagnostic only'.ljust(80,b' ')+struct.pack('<I',len(faces)))
    for f in faces:
        coords=[v for i in f for v in vertices[i]]
        out.extend(struct.pack('<12fH',0,0,0,*coords,0))
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();assert args.output.suffix.lower()=='.stl'
    data=extract();args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_bytes(data)
    print('Diagnostic STL SHA-256:',hashlib.sha256(data).hexdigest())
if __name__=='__main__':main()
