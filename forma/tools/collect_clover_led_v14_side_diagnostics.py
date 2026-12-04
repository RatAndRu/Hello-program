"""Tie V14 generic Cura diagnostic slices to the exact current geometry.

This is not a print profile, circuit, stress analysis or proof of support
removal. Warnings and non-zero statuses are preserved; G-code is discarded.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from forma.geometry import export_stl
from collect_clover_led_v9_cleaned_diagnostics import oriented_facet_sha256
from collect_clover_led_v13_edge_diagnostics import collect_one
import make_clover_led_v14_side as maker
import export_clover_led_v14_side as exp

OUTPUT=ROOT/'docs'/'clover_v14_side_diagnostics.json'

def sha(data): return hashlib.sha256(data).hexdigest()

def collect(probe_dir: Path, slice_dir: Path) -> dict:
    exp.verify_sources()
    scenes={}
    for scene,_ in exp.PROBE_OBJECTS.values():
        if scene not in scenes:
            scenes[scene]={o.name:o for o in exp.build_objects(scene)}
    report={
        'diagnostic_only': 'Cura WASM virtual single-mesh slices: NOT an actual print, G-code, printer profile, mechanical or electrical validation.',
        'interpretation': 'ROI windows count central toolpath segments intersecting XY boxes/layers; not line widths, continuity, accessible support or support removal. Inspect every warning and exit status.',
        'v13_source_sha256': maker.SOURCE_SHA256,
        'provided_stl_sha256': maker.ELECTRONICS_SHA256,
        'assembly_sha256': sha(maker.ASSEMBLY.read_bytes()),
        'plates_sha256': {path.name:sha(path.read_bytes()) for _,path,_,_ in exp.LAYOUTS},
        'buildplate_probes': {}, 'comparison_probes': {},
    }
    meshes={}
    for label,(scene,name) in exp.PROBE_OBJECTS.items():
        mesh=(probe_dir/f'clover45_v14_{label}_probe.stl').read_bytes()
        actual=oriented_facet_sha256(mesh)
        expected=oriented_facet_sha256(export_stl([scenes[scene][name]]))
        if actual != expected: raise ValueError(f'{label}: slice input differs from current Forma')
        meshes[label]=(mesh,actual)
        report['buildplate_probes'][label]=collect_one(slice_dir,label+'_buildplate','buildplate',mesh,actual,scene.name,name)
    for label,profile in (('body','standard'),('body','no_support'),
                          ('button_body','standard'),('button_body','no_support'),
                          ('led_body','standard'),('led_body','no_support'),
                          ('screw','fine_no_support')):
        scene,name=exp.PROBE_OBJECTS[label];mesh,actual=meshes[label]
        key=f'{label}_{profile}'
        report['comparison_probes'][key]=collect_one(slice_dir,key,profile,mesh,actual,scene.name,name)
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--probes',type=Path,required=True);ap.add_argument('--slices',type=Path,required=True)
    ap.add_argument('--output',type=Path,default=OUTPUT);args=ap.parse_args()
    report=collect(args.probes,args.slices)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for group in ('buildplate_probes','comparison_probes'):
        counts={}
        for item in report[group].values():counts[item['status']]=counts.get(item['status'],0)+1
        print(group,counts)
    print('Wrote',args.output,'; inspect warnings and ROI data')
    return 0
if __name__=='__main__':raise SystemExit(main())
