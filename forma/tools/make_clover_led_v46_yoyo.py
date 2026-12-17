#!/usr/bin/env python3
"""V46: one-piece externally inserted slider with small cambered snap flange.
Geometric nominal interference is intentional; PETG insertion force is not certified.
"""
from pathlib import Path
import sys,json,re
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v45_free_hearts as v45
import manifold3d as m
EX=v45.EX

def fmt(x):return json.dumps(x,separators=(',',':'))

def oval(width,depth,cx,cy,n=64):
    # Rounded capsule with fixed vertex correspondence throughout the loft.
    r=depth/2;h=max(0,(width-depth)/2)
    return [[round(cx+(h if np.cos(a)>=0 else -h)+r*np.cos(a),6),round(cy+r*np.sin(a),6)] for a in np.linspace(0,2*np.pi,n,endpoint=False)]

def loft(name,levels,cx,cy):
    sections=[oval(w,d,cx,cy) for z,w,d in levels]
    return f'{name} = loft sections={fmt(sections)} positions={fmt([z for z,w,d in levels])} axis=z\n'

def prepare(tag):
    t=(EX/f'clover_keychain_led_v45_{tag}.forma').read_text()
    # New main neck fits the existing closed slot at all standard slider positions.
    # Thin radial overlap only along Y: no large hanging platform.
    a=t.index('юбка_основная =');b=t.index('ползунок_мест =',a)
    levels=[(-6.35,6.30,2.90),(-6.30,6.30,2.94),(-6.22,6.30,3.12),
            (-6.12,6.30,3.48),(-6.02,6.30,3.80),(-5.94,6.30,3.80),
            (-5.84,6.30,3.62),(-5.72,6.30,3.22),(-5.62,6.30,2.96),(-5.58,6.30,2.90)]
    shapes=loft('юбка_внутренняя',levels,0,15.4)
    # Main waist is rounded in plan; fork root remains broad and monolithic.
    shapes+=loft('перемычка_главная',[(-8.20,6.30,2.90),(-6.28,6.30,2.90)],0,15.4)
    # Blend the outside oval handle up to the waist while remaining below the lid.
    shapes+=loft('переход_наружный',[(-8.35,11.9,4.8),(-8.22,11.2,4.5),
        (-8.08,9.0,3.8),(-7.94,6.8,3.06),(-7.86,6.30,2.90)],0,15.4)
    shapes+='юбка_ползунка = union [юбка_внутренняя,перемычка_главная,переход_наружный]\n'
    t=t[:a]+shapes+t[b:]
    at=t.index('вилка_монолит =')
    t=t[:at]+'срез_старой_полки = box size=[30,20,2] at=[0,15.4,-8.34]\nручка_очищ = difference [ручка_очищ,срез_старой_полки]\n'+t[at:]
    # Support fork root flare under the closed secondary aperture, no detached shelf.
    marker='вилка_монолит = box size=[fork_span,1.6,2.93] at=[switch_x,14.5,-8.03]'
    assert marker in t
    # Keep this parameterized part and the exact fork fit inherited from V45.
    # SIDE gets a decorative annular recess, not a central through bore.
    if tag=='side':
        t=t.replace('4.8,1.10] at=[0,15.4,-6.45]', '4.8,1.20] at=[0,15.4,-6.55]')
        ring=m.CrossSection.circle(3.85,128)-m.CrossSection.circle(3.05,128)
        block=f'центральная_канавка_проф = extrude {v45.geom.profile_args(ring)} height=0.50\n'
        block+='центральная_канавка = translate [центральная_канавка_проф] offset=[0,0,3.60]\n'
        block+='корпус_клевера = difference [корпус_клевера,центральная_канавка]\n'
        index=t.index('крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]')
        t=t[:index]+block+t[index:]
    t='\n'.join(l for l in t.splitlines() if not l.startswith('#'))+'\n'
    return '''# V46: цельный слайдер для установки СНАРУЖИ, замкнутый проём крышки сохранён.
# Малая внутренняя юбка: плавные скаты, номинальный упругий натяг по Y 0.15 мм/сторону.
# Наружная ручка больше внутренней юбки. Усилие защёлкивания PETG не проверено.
# Толщина корпуса, сердца, ушко, электроника и вилка — как V45.
# SIDE: в центре добавлена глухая кольцевая канавка 0.80 мм, глубина 0.40 мм.
'''+t

def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    for tag in ['center','side']:
        text=prepare(tag);p=EX/f'clover_keychain_led_v46_{tag}.forma';p.write_text(text)
        old=(EX/f'clover_keychain_led_v45_{tag}_parts.forma').read_text()
        plate=text+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v46_{tag}_parts.forma';p.write_text(plate)
        r=v45.v33.load(plate);parts=r.visible_solids()
        p.with_suffix('.3mf').write_bytes(v45.v33.exp.v20.make_3mf(parts,{x.name:f'V46_{tag}_{x.name}' for x in parts},
            f'V46 {tag} yoyo slider with small cambered inner flange',
            'One piece; external insertion through unchanged closed lid aperture. Nominal snap interference '
            '0.15 mm per side along Y; elastic insertion and PETG strength not validated. '
            'Large outer handle is opposite stop. SIDE has blind central decorative ring. '
            'No printer profile, supports, G-code or strength certification.'))
        print(tag,'exported',len(parts),'parts',flush=True)

if __name__=='__main__':main()
