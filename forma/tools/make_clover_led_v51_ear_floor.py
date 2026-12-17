#!/usr/bin/env python3
"""V51: replace oversized ear-root relief and engrave diamond from actual exterior skin.
Retain accepted ear envelope and bore; no sacrificial supports or external frame.
"""
from pathlib import Path
from functools import lru_cache
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v50_neat_lid as v50
EX=v50.EX;load=v50.load;m=v50.m
DEPTH=.20

@lru_cache(maxsize=2)
def prepare(tag):
    t=(EX/f'clover_keychain_led_v50_{tag}.forma').read_text()
    # V45's rectangular cut was much broader than the real moving flange.
    t=v50.v49.v45.remove_objects(t,{'зазор_каймы_у_ушка'})
    old='корпус_клевера = difference [корпус_клевера,ромб_ушка]'
    assert old in t;t=t.replace(old,'hide ромб_ушка')
    objects=load(t).scene.objects
    rim=objects['кайма'].manifold
    low,high=rim.bounding_box()[2],rim.bounding_box()[5]
    pocket=rim.project().translate([0,-.5]).offset(.08,quality=64)
    z=low-.70-.85-.08;height=high-.70+.08-z
    sign=-1 if tag=='side' else 1
    block=f'карман_каймы_у_ушка_проф = extrude {v50.geom.profile_args(pocket)} height={height:.8f}\n'
    block+=f'карман_каймы_у_ушка = translate [карман_каймы_у_ушка_проф] offset=[0,0,{z:.8f}]\n'
    if tag=='side':block+='карман_каймы_у_ушка = rotate [карман_каймы_у_ушка] angle=180 axis=z\n'
    block+=f'окно_кармана_каймы_у_ушка = box size=[5.0,0.65,0.45] at=[0,{sign*20.15},1.90]\n'
    block+='карман_каймы_у_ушка = intersect [карман_каймы_у_ушка,окно_кармана_каймы_у_ушка]\n'
    block+='корпус_клевера = difference [корпус_клевера,карман_каймы_у_ушка]\n'
    # Resolve tiny left/right tessellation differences only in the ear/root zone.
    block+=f'окно_ровности_ушка = box size=[19,10,13] at=[0,{sign*24},-8]\n'
    block+='зеркало_корня = mirror [корпус_клевера] plane=x keep=false\n'
    block+='добавка_ровности_корня = intersect [зеркало_корня,окно_ровности_ушка]\n'
    block+='корпус_клевера = union [корпус_клевера,добавка_ровности_корня]\n'
    # Skin measured from the ACTUAL exterior, not from an old constant-depth XY mask.
    block+='корпус_до_ромба_v51 = translate [корпус_клевера] offset=[0,0,0]\nhide корпус_до_ромба_v51\n'
    block+=f'внутренняя_копия_ромба = translate [корпус_клевера] offset=[0,{-sign*DEPTH},0]\n'
    block+='кожа_ромба = difference [корпус_клевера,внутренняя_копия_ромба]\n'
    block+='ромб_канавка_v51 = intersect [кожа_ромба,ромб_ушка_маска]\n'
    block+='корпус_клевера = difference [корпус_клевера,ромб_канавка_v51]\n'
    idx=t.index('крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]')
    t=t[:idx]+block+t[idx:]
    t='\n'.join(l for l in t.splitlines() if not l.startswith('#'))+'\n'
    return '''# V51: точный карман каймы вместо прямоугольной прорези у ушка.
# Ромб 17x10.8 мм сохранён, глубина 0.20 мм от фактической наружной поверхности.
# Левый/правый край корня согласованы. Ушко и отверстие не увеличены.
# SIDE LED и удержание юбки не сертифицированы; физической печати не было.
'''+t

def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    for tag in ['center','side']:
        t=prepare(tag);(EX/f'clover_keychain_led_v51_{tag}.forma').write_text(t)
        old=(EX/f'clover_keychain_led_v50_{tag}_parts.forma').read_text()
        plate=t+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v51_{tag}_parts.forma';p.write_text(plate)
        result=load(plate);parts=result.visible_solids()
        p.with_suffix('.3mf').write_bytes(v50.v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V51_{tag}_{x.name}' for x in parts},f'V51 {tag} closed ear root and surface-following diamond',
            'Oversized rectangular ear-root relief replaced by real heart flange swept pocket with 0.08-mm clearance. '
            'Diamond 17x10.8, depth 0.20 mm measured along Y from exterior; local X symmetry enforced. '
            'No sacrificial supports, external frame or enlarged ear. Physical print/strength unvalidated. '
            'SIDE LED support-free printing and slider retention remain unvalidated. No profile or G-code.'))
        print(tag,'exported',len(parts),'parts',flush=True)

if __name__=='__main__':main()
