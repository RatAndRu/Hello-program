#!/usr/bin/env python3
"""V24 changes decoration only. Published V23 springs and moving geometry retained.

Heart recesses are inset into the solid top of each heart instead of cutting
narrow, partly hollow case ledges. LED has an independent ring with a solid land.
"""
from pathlib import Path
import ast
import sys

import manifold3d as m

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from make_clover_led_v22_standalone import standalone

EX = ROOT / 'examples'
INSET, WIDTH, DEPTH = .8, .8, .4
LED_INNER, LED_OUTER = 3.75, 4.55
SUPPORT = .8


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected single anchor: {old[:120]}')
    return text.replace(old, new, 1)


def fmt(points):
    return '[' + ','.join(f'[{x:.6f},{y:.6f}]' for x,y in points) + ']'


def build_reference(side):
    tag = 'side' if side else 'center'
    text = (EX / f'clover_keychain_led_v23_{tag}_reference.forma').read_text(encoding='utf-8')
    # Never cut a decorative heart-shaped island out of the case ledge.
    start = text.index('канавка_сердца_проф =')
    end = text.index('канавка_LED_наруж =',start)
    text = text[:start] + text[end:]
    old = 'корпус_клевера = difference [корпус_клевера,канавка_сердца_верх,канавка_сердца_право,канавка_сердца_низ,канавка_сердца_лево,канавка_LED]'
    text = once(text, old, 'корпус_клевера = difference [корпус_клевера,канавка_LED]')
    text = once(text, 'канавка_LED_наруж = cylinder radius=4.10', f'канавка_LED_наруж = cylinder radius={LED_OUTER:.2f}')
    text = once(text, 'канавка_LED_внутр = cylinder radius=3.30', f'канавка_LED_внутр = cylinder radius={LED_INNER:.2f}')
    # Remove the pre-existing side-LED diamond so it cannot intersect the new ring.
    if side:
        start = text.index('ромб_LED_проф =')
        anchor = 'корпус_клевера = difference [корпус_клевера,ромб_LED]'
        end = text.index(anchor,start) + len(anchor)
        text = text[:start] + text[end:]
    prof = text.split('сердце_низ_тело = extrude profile=',1)[1].split(' height=',1)[0]
    section = m.CrossSection([ast.literal_eval(prof)])
    outer = section.offset(-INSET, quality=64).to_polygons()
    inner = section.offset(-(INSET+WIDTH), quality=64).to_polygons()
    if len(outer) != 1 or len(inner) != 1:
        raise ValueError('Inset must remain one closed heart contour')
    profile = f'profile={fmt(outer[0])} holes=[{fmt(inner[0])}]'
    block = f'''# V24: recess in solid heart top, never in case retention roof.
канавка_сердца_проф = extrude {profile} height=0.50
канавка_сердца = translate [канавка_сердца_проф] offset=[0,12.9,5.25]
сердце_до_канавки = translate [сердце_оболочка] offset=[0,0,0]
hide сердце_до_канавки
сердце_оболочка = difference [сердце_оболочка,канавка_сердца]
дно_канавки_проф = extrude {profile} height={SUPPORT:.2f}
дно_канавки = translate [дно_канавки_проф] offset=[0,12.9,{5.25-SUPPORT:.2f}]
hide дно_канавки
'''
    anchor = 'сердце_оболочка = union [сердце_оболочка,шейка_пружины_п,шейка_пружины_л]'
    text = once(text, anchor, anchor + '\n' + block)
    text = '\n'.join(line for line in text.splitlines() if not line.startswith('#'))
    return '''# КЛЕВЕР V24 — ИСПРАВЛЕНЫ ТОЛЬКО ДЕКОРАТИВНЫЕ КАНАВКИ.
# Спирали, пяты, шейки, ход, кайма и положение сердец — как V23.
# Обводка сердца перенесена НА САМО СЕРДЦЕ: отступ 0.80, ширина 0.80, глубина 0.40 мм.
# Под всей канавкой сердца проверяется сплошное дно толщиной 0.80 мм.
# На корпусе нет декоративных прорезей, окружающих карманы сердец.
# LED: отдельное кольцо R3.75..4.55, глубина 0.40 мм; боковой ромб LED удалён.
# CAD-прототип. Печать, возврат пружин и ресурс не испытаны.
''' + text + '\n'


def main():
    for tag in ('center','side'):
        text = build_reference(tag == 'side')
        (EX/f'clover_keychain_led_v24_{tag}_reference.forma').write_text(text, encoding='utf-8')
        out = EX/f'clover_keychain_led_v24_{tag}.forma'
        text = standalone(text).replace('# АВТОНОМНАЯ V22:', '# АВТОНОМНАЯ V24:')
        out.write_text(text, encoding='utf-8')
        print(out)


if __name__ == '__main__':
    main()
