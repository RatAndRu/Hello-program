#!/usr/bin/env python3
"""V26: flush central LED groove and four long Y-shaped engraved shoots.

Does NOT claim to solve the separate 12 mm packaging requirement. Springs,
battery placement and lid geometry remain unchanged from V25.
"""
from pathlib import Path
import re
import sys

import manifold3d as m

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import make_clover_led_v25_vine as v25
from make_clover_led_v22_standalone import standalone

EX=ROOT/'examples'
OVAL_RX,OVAL_RY,OVAL_Y=v25.OVAL_RX,v25.OVAL_RY,v25.OVAL_Y
ellipse=v25.ellipse
LED_INNER,LED_OUTER=3.05,3.75
COLLAR_OUTER=3.85
DEPTH,VINE_WIDTH,VINE_FLOOR=.4,.8,1.0


def y_paths():
    joint=(14.2,.2)
    stem=v25.cubic((5.8,0),(8.8,.35),(11.5,-.25),joint,60)
    branch_a=v25.cubic(joint,(15.5,.2),(16.2,2.5),(18.0,3.0),36)
    branch_b=v25.cubic(joint,(15.5,.2),(16.2,-2.4),(18.0,-3.0),36)
    return stem,branch_a,branch_b


def vine_section():
    return m.CrossSection.batch_boolean([v25.stroke(p) for p in y_paths()],m.OpType.Add).simplify(.015)


def line(text,name,new):
    match=re.search(r'^'+re.escape(name)+r' = .+$',text,flags=re.MULTILINE)
    if match is None:
        raise ValueError(name)
    return v25.once(text,match.group(0),new)


def build_reference(side):
    tag='side' if side else 'center'
    text=(EX/f'clover_keychain_led_v25_{tag}_reference.forma').read_text(encoding='utf-8')
    args=v25.profile_args(vine_section())
    text=line(text,'лоза_проф',f'лоза_проф = extrude {args} height=0.50')
    text=line(text,'лоза_дно_проф',f'лоза_дно_проф = extrude {args} height=1.00')
    if not side:
        # No added external height: internal backing ends at existing face Z=8.2.
        text=line(text,'LED_пояс_наруж',
                  f'LED_пояс_наруж = extrude profile={v25.points(ellipse(COLLAR_OUTER,COLLAR_OUTER))} height=1.20')
        text=v25.once(text,'LED_пояс = translate [LED_пояс_кольцо] offset=[0,0,7.80]',
                      'LED_пояс = translate [LED_пояс_кольцо] offset=[0,0,7.00]')
        text=line(text,'канавка_LED_наруж',
                  f'канавка_LED_наруж = extrude profile={v25.points(ellipse(LED_OUTER,LED_OUTER))} height=0.50')
        text=line(text,'канавка_LED_внутр',
                  f'канавка_LED_внутр = extrude profile={v25.points(ellipse(LED_INNER,LED_INNER))} height=0.50')
        text=v25.once(text,'канавка_LED = translate [канавка_LED_кольцо] offset=[0,0,8.60]',
                      'канавка_LED = translate [канавка_LED_кольцо] offset=[0,0,7.80]')
        args_ring=f'profile={v25.points(ellipse(LED_OUTER,LED_OUTER))} holes=[{v25.points(ellipse(LED_INNER,LED_INNER))}]'
        text=line(text,'LED_дно_проф',f'LED_дно_проф = extrude {args_ring} height=0.80')
        text=v25.once(text,'LED_дно = translate [LED_дно_проф] offset=[0,0,7.80]',
                      'LED_дно = translate [LED_дно_проф] offset=[0,0,7.00]')
    # Also address the previously noted eyelet offset for the current case thickness.
    top=8.0 if side else 8.2
    old_mid=-1.9 if side else -1.8
    shift=(top-7.8)/2-old_mid
    for name in ['кольцо_ушка','мостик_ушка']:
        match=re.search(r'^'+name+r' = .+$',text,flags=re.MULTILINE)
        if match is None:
            raise ValueError(name)
        text=v25.once(text,match.group(0),match.group(0)+f'\n{name} = translate [{name}] offset=[0,0,{shift:.2f}]')
    text='\n'.join(row for row in text.splitlines() if not row.startswith('#'))
    return '''# V26: ПЛОСКАЯ ЛИЦЕВАЯ ПОВЕРХНОСТЬ И ЧЕТЫРЕ ДЛИННЫХ Y-ПОБЕГА.
# У CENTER нет выступа вокруг LED: верх корпуса и опоры кольца Z=8.20.
# Под кольцом восстановлена внутренняя опора; отверстие и ось LED сохранены.
# Узор повторяет схему пользователя: длинный стебель от центра и две ветви у края.
# Глубина канавок 0.40 мм, под лозой проверяется сплошное дно 1.00 мм.
# Пружины, их ход, батарея, крышка и слайдер не менялись.
# Ушко отцентрировано по текущей толщине корпуса вместе с основанием.
# Корпус CENTER 16.00 мм, SIDE 15.80 мм. Цель 12 мм пока НЕ достигнута.
# CAD-прототип: усилие вставки LED, упругость лапок и печать не испытаны.
''' +text+'\n'


def main():
    for tag in ('center','side'):
        text=build_reference(tag=='side')
        (EX/f'clover_keychain_led_v26_{tag}_reference.forma').write_text(text,encoding='utf-8')
        out=EX/f'clover_keychain_led_v26_{tag}.forma'
        out.write_text(standalone(text).replace('# АВТОНОМНАЯ V22:','# АВТОНОМНАЯ V26:'),encoding='utf-8')
        print(out)


if __name__=='__main__':
    main()
