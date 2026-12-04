"""Bind six Cura virtual slices to the exact V15 probe geometry.

The report is diagnostic only. It is not a printer profile, an actual print,
physical support-removal test, electrical design, or mechanical simulation.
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
import make_clover_led_v15_dual as maker
import export_clover_led_v15_dual as exporter

OUTPUT=ROOT/'docs'/'clover_v15_dual_diagnostics.json'
PROBES={f'{kind}_{suffix}':(maker.EXAMPLES/f'clover_keychain_led_v15_{kind}_{suffix}.forma',obj)
        for kind in ('side','center') for suffix,obj in
        (('print_plate','на_столе_корпус'),('led_test','на_столе_LED_фрагмент'),
         ('wall_test','на_столе_фрагмент'))}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect(probes: Path, slices: Path) -> dict:
    exporter.verify_sources()
    report={
        'diagnostic_only':'Six generic Cura WASM virtual single-mesh slices. No G-code retained. '
                          'NOT an actual print, validated profile, mechanism, support-removal test or circuit.',
        'interpretation':'ROI counts are centerline segment intersections with XY windows and layer ranges, '
                         'not deposited widths, continuity or accessible supports. All severity messages '
                         'and non-zero process statuses are preserved. Oriented facet hashes ignore ordering.',
        'source_v14_sha256':maker.SOURCE_SHA256,
        'reference_stl_sha256':sha(maker.REFERENCE.read_bytes()),
        'assembly_sha256':{kind:sha(path.read_bytes()) for kind,path in maker.ASSEMBLIES.items()},
        'plates_sha256':{path.name:sha(path.read_bytes()) for _,_,path,_,_ in exporter.LAYOUTS},
        'probes':{},
    }
    for label,(scene,name) in PROBES.items():
        objects={o.name:o for o in exporter.build_objects(scene)}
        mesh=(probes/f'v15_{label}.stl').read_bytes()
        actual=oriented_facet_sha256(mesh)
        expected=oriented_facet_sha256(export_stl([objects[name]]))
        if actual != expected: raise ValueError(f'{label}: sliced STL differs from current source')
        report['probes'][label]=collect_one(slices,label,'buildplate',mesh,actual,scene.name,name)
    return report


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--probes',type=Path,required=True)
    ap.add_argument('--slices',type=Path,required=True)
    ap.add_argument('--output',type=Path,default=OUTPUT)
    args=ap.parse_args();report=collect(args.probes,args.slices)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Wrote',args.output,'statuses:',{k:v['status'] for k,v in report['probes'].items()})
    return 0
if __name__=='__main__':raise SystemExit(main())
