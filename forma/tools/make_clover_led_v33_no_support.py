#!/usr/bin/env python3
"""V33: remove sacrificial support; put the lid's exterior stamp side on the bed."""
from pathlib import Path
import re,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from forma.run import build
import export_clover_led_v30_parts as exp
EX=ROOT/'examples'


def load(text):
    r=build(text,base_dir=str(EX),analyze_model=False)
    if not r.ok:raise RuntimeError(r.error)
    return r


def plate_text(tag):
    # Start before all support experiments: no hidden sacrificial geometry survives.
    text=(EX/f'clover_keychain_led_v30_{tag}_parts.forma').read_text()
    text=text.replace('V30','V33').replace('v30','v33')
    text=text.replace('пов_крышка_клевера = rotate [крышка_клевера] angle=180 axis=x\n','')
    old=re.search(r'^на_столе_lid = translate \[пов_крышка_клевера\] offset=\[([^,]+),([^,]+),([^\]]+)\]$',text,re.M)
    if old is None:raise ValueError('Missing lid plate transform')
    x,y,_=old.groups()
    text=text.replace(old.group(),f'на_столе_lid = translate [крышка_клевера] offset=[{x},{y},7.70]')
    text=re.sub(r'^#  02 lid:.*$', '#  02 lid: без поворота, наружной стороной с клеймом вниз; Z=0.',text,flags=re.M)
    return '''# V33: без встроенных поддержек, исходное изделие V30.
# Крышка: наружная сторона с клеймом лежит на пластине, внутренние карманы сверху.
# Поддержки ушка V31/V32 отсутствуют. Прочие нависания проверять в слайсере.
'''+text


def main():
    for tag in ['center','side']:
        assembly=(EX/f'clover_keychain_led_v30_{tag}.forma').read_text()
        (EX/f'clover_keychain_led_v33_{tag}.forma').write_text('# V33: изделие V30 без жертвенных поддержек; ориентация крышки исправлена в _parts.\n'+assembly)
        text=plate_text(tag)
        p=EX/f'clover_keychain_led_v33_{tag}_parts.forma';p.write_text(text)
        r=load(text);objects=r.visible_solids()
        if len(objects)!=9:raise ValueError('Expected nine product objects only')
        for obj in objects:
            bb=np.asarray(obj.manifold.bounding_box()).reshape(2,3)
            if abs(bb[0,2])>1e-6:raise ValueError(f'{obj.name} not on bed')
        names={o.name:f'V33_{tag}_{o.name}' for o in objects}
        p.with_suffix('.3mf').write_bytes(exp.v20.make_3mf(objects,names,
            f'CLOVER V33 {tag} NO BUILT-IN SUPPORT; LID STAMP ON BED',
            'Nine original V30 product parts. No sacrificial support. Lid exterior stamp faces the bed. '
            'Check all overhangs in slicer; unsupported ear quality untested. No print profile or G-code.'))
        print(tag,'lid',r.scene.objects['на_столе_lid'].manifold.bounding_box(),flush=True)

if __name__=='__main__':main()
