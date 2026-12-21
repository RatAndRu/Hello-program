"""Read actual 3MF meshes; check short fork tip height and working gap."""
from pathlib import Path
from xml.etree import ElementTree as ET
import sys,zipfile,json,re,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v59_ramped_fork as v
NS={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}

def main():
    report={'note':'Geometry only: no real switch lever height or physical PETG strength/engagement certification.','variants':{}}
    for tag in ['center','side']:
        p=v.EX/f'clover_keychain_led_v59_{tag}_parts.3mf'
        with zipfile.ZipFile(p) as z:root=ET.fromstring(z.read('3D/3dmodel.model'))
        meshes={}
        for o in root.findall('.//m:object',NS):
            if o.find('m:mesh',NS) is None:continue
            vs=np.array([[float(x.get(a)) for a in ['x','y','z']] for x in o.findall('.//m:vertex',NS)],np.float32)
            fs=np.array([[int(x.get(a)) for a in ['v1','v2','v3']] for x in o.findall('.//m:triangle',NS)],np.uint32)
            solid=v.m.Manifold(v.m.Mesh(vs,fs));assert solid.status()==v.m.Error.NoError
            assert len(solid.decompose())==1
            assert abs(solid.bounding_box()[2])<1e-4
            meshes[o.get('name')]=solid
        assert len(meshes)==9
        slider=next(a for n,a in meshes.items() if n.endswith('_slider'))
        plate=p.with_suffix('.forma').read_text()
        shift=json.loads(re.search(r'^на_столе_slider = translate .* offset=(\[.*\])$',plate,re.M)[1])
        native=slider.translate([-x for x in shift])
        assert abs(native.bounding_box()[5]+2.95)<1e-4
        assert len(native.slice(-4.0).to_polygons())==2
        slot=v.m.Manifold.cube([1.398,1.2,2.12]).translate([2.801,13.9,-5.08])
        overlap=(slot^native).volume();assert overlap<1e-5
        report['variants'][tag]={'mesh_count':len(meshes),'all_meshes_connected':True,'printed_slider_height_mm':slider.bounding_box()[5]-slider.bounding_box()[2],'native_tip_Z_mm':native.bounding_box()[5],'free_tooth_height_mm':native.bounding_box()[5]+5.10,'working_slot_obstruction_mm3':overlap,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    (ROOT/'docs/clover_led_v59_audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
