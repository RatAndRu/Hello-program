#!/usr/bin/env python3
"""Trim only the slider fork to an inset of the actual oval handle footprint."""
from pathlib import Path
import sys,re,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v47_thin_stamp_ring as v47
EX=v47.EX
load=v47.v46.v45.v33.load
INSET=.12

def prepare(tag):
    t=(EX/f'clover_keychain_led_v47_{tag}.forma').read_text()
    points=json.loads(re.search(r'^ручка_овал = extrude profile=(\[.*?\]) height',t,re.M)[1])
    limit=v47.v46.m.CrossSection([points]).offset(-INSET,quality=64)
    marker='вилка = union [вилка_монолит,вилка_мост,вилка_ствол_л,вилка_ствол_п]'
    assert marker in t
    block=f'\nогибающая_вилки_проф = extrude {v47.v46.v45.geom.profile_args(limit)} height=10\n'
    block+='огибающая_вилки = translate [огибающая_вилки_проф] offset=[0,15.4,-8.25]\n'
    block+='вилка_до_подрезки = translate [вилка] offset=[0,0,0]\nhide вилка_до_подрезки\n'
    block+='вилка = intersect [вилка,огибающая_вилки]\n'
    t=t.replace(marker,marker+block)
    t='\n'.join(l for l in t.splitlines() if not l.startswith('#'))+'\n'
    return '''# V48: наружные углы вилки подрезаны по овальному контуру ручки с отступом 0.12 мм.
# Вилка не смещена: зазор под рычажок, высота и внутренние рабочие поверхности сохранены.
# Юбки, крышка и остальные детали — как V47. Удержание PETG по-прежнему требует пробы.
'''+t

def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    for tag in ['center','side']:
        t=prepare(tag);(EX/f'clover_keychain_led_v48_{tag}.forma').write_text(t)
        old=(EX/f'clover_keychain_led_v47_{tag}_parts.forma').read_text()
        plate=t+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v48_{tag}_parts.forma';p.write_text(plate)
        parts=load(plate).visible_solids()
        p.with_suffix('.3mf').write_bytes(v47.v46.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V48_{tag}_{x.name}' for x in parts},f'V48 {tag} fork inside oval footprint',
            'Fork outside corners trimmed to actual handle oval inset 0.12 mm. No fork relocation. '
            'Inner grip faces retained; slider skirts unchanged from V46/V47. '
            'PETG snap retention and mechanical strength unvalidated. No printer profile or G-code.'))
        print(tag,'exported',len(parts),'parts',flush=True)

if __name__=='__main__':main()
