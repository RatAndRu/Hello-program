#!/usr/bin/env python3
"""V47: thinner, larger stamp ring, with verified planar separation from the emblem.
The V46 slider is deliberately unchanged: retention force remains unvalidated.
"""
from pathlib import Path
import sys,re
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v46_yoyo as v46
EX=v46.EX
INNER_R=8.80
OUTER_R=9.10

def prepare(tag):
    text=(EX/f'clover_keychain_led_v46_{tag}.forma').read_text()
    ring=v46.m.CrossSection.circle(OUTER_R,256)-v46.m.CrossSection.circle(INNER_R,256)
    definition=f'рамка_клейма_проф = extrude {v46.v45.geom.profile_args(ring)} height=0.36'
    text,n=re.subn(r'^рамка_клейма_проф = .*$',lambda _:definition,text,flags=re.M)
    assert n==1
    text='\n'.join(l for l in text.splitlines() if not l.startswith('#'))+'\n'
    return '''# V47: рамка клейма R8.80..9.10, ширина 0.30 мм вместо 0.45; наружный диаметр 18.20 мм.
# Отступ рамки от всего клевера проверяется отдельно в плоскости гравировки.
# Слайдер V46 НЕ изменён: перекрытие 0.15 мм/сторону, усилие удержания не подтверждено.
# Остальные детали, LED-канавки, сердца, ушко и толщина корпуса — как V46.
'''+text

def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    for tag in ['center','side']:
        text=prepare(tag)
        (EX/f'clover_keychain_led_v47_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v46_{tag}_parts.forma').read_text()
        plate=text+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v47_{tag}_parts.forma';p.write_text(plate)
        parts=v46.v45.v33.load(plate).visible_solids()
        p.with_suffix('.3mf').write_bytes(v46.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V47_{tag}_{x.name}' for x in parts},f'V47 {tag} thinner separated stamp ring',
            'Stamp ring width 0.30 mm, radii 8.80 to 9.10 mm, depth about 0.35 mm. '
            'Emblem clearance above 0.61 mm in CAD. Slider identical to V46; nominal snap interference '
            '0.15 mm per side, real insertion/retention force and PETG strength unvalidated. '
            'No printer profile, supports or G-code.'))
        print(tag,'exported',len(parts),'parts',flush=True)

if __name__=='__main__':main()
