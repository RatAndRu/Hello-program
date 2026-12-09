#!/usr/bin/env python3
"""V23 coil candidate. Standalone print scenes plus reference-only electronics scenes.

Source geometry is the published V22 scene. All modifications fail on missing
anchors. No spring-strength or printability certification is implied.
"""
from pathlib import Path
import ast
import re
import sys

import manifold3d as m

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from make_clover_led_v22_standalone import standalone

EX = ROOT / 'examples'
WIRE, DIAMETER, TURNS, PITCH = 1.6, 4.0, 2, 2.2
GAP = PITCH - WIRE
INWARD = .5
LIFT = 4.0
XC, YC, ZC = 4.85, 19.0, -2.1  # unshifted canonical heart coordinates
FLOOR = -2.8  # assembled floor, before radial shift
STROKE, STOP = .8, .85
GROOVE_DEPTH, GROOVE_WIDTH = .4, .8
PETALS = [('верх','top',0),('право','right',-90),('низ','bottom',180),('лево','left',90)]


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected exactly one anchor: {old[:120]}')
    return text.replace(old, new, 1)


def fmt(points):
    return '[' + ','.join(f'[{x:.6f},{y:.6f}]' for x,y in points) + ']'


def springs(name, travel='0', zshift=0):
    # Real helical path; preview changes pitch, never wire thickness.
    xend = XC - DIAMETER / 2
    return f'''шаг_{name} = derive {PITCH} - ({travel}) / {TURNS}
виток_{name}_сыр = spring diameter={DIAMETER} wire={WIRE} turns={TURNS} pitch=шаг_{name}
виток_{name}_пов = rotate [виток_{name}_сыр] angle=180 axis=z
виток_{name}_п = translate [виток_{name}_пов] offset=[{XC},{YC},{ZC+zshift}]
пята_{name}_п = cylinder radius=0.95 height=0.85 at=[{xend},{YC},{ZC+zshift}] segments=32
нога_{name}_п = union [виток_{name}_п,пята_{name}_п]
нога_{name}_л = mirror [нога_{name}_п] plane=x keep=false
пружины_{name} = union [нога_{name}_п,нога_{name}_л]
'''


def build_reference(side):
    tag = 'side' if side else 'center'
    zshift = -.2 if side else 0
    groove_z = 3.6 if side else 3.8
    text = (EX / f'clover_keychain_led_v22_{tag}.forma').read_text(encoding='utf-8')
    # Replace the entire obsolete meander definition.
    i = text.index('скоба_мех_п_проф =')
    j = text.index('ножка_щелчка_проф =', i)
    anchors = f'''шейка_пружины_п = cylinder radius=0.80 height={1.2-zshift:.2f} at=[{XC-DIAMETER/2},{YC},{3.0+zshift:.2f}] segments=32
шейка_пружины_л = mirror [шейка_пружины_п] plane=x keep=false
сердце_оболочка = union [сердце_оболочка,шейка_пружины_п,шейка_пружины_л]
'''
    text = text[:i] + springs('покой', zshift=zshift) + anchors + text[j:]
    text = once(text, 'скобы_пара_посадка]', 'пружины_покой]')
    for ru, en, angle in PETALS:
        start = text.index(f'коэф_скобы_{ru} =')
        end = text.index(f'верх_{ru} =', start)
        text = text[:start] + springs(ru, f'ход_{ru}', zshift=zshift) + text[end:]
        text = once(text, f'лист_{ru}_пара = union [верх_{ru},скобы_{ru}]',
                    f'лист_{ru}_пара = union [верх_{ru},пружины_{ru}]')
        text = once(text, f'лист_{ru}_сдвиг = translate [лист_{ru}_пара] offset=[0,0,heart_lift - 0.70]',
                    f'лист_{ru}_сдвиг = translate [лист_{ru}_пара] offset=[0,-{INWARD},heart_lift + {LIFT-.7:.2f}]')
    text = once(text, 'сердце_верх_узел = simplify [сердце_верх_узел] tolerance=0.00001',
                'сердце_верх_узел = simplify [сердце_верх_узел] tolerance=0.00001\nhide сердце_верх_узел')
    # Move the matching pocket and click wall with the heart, never just the cap.
    anchor = 'рез_кнопка_верх = rotate'
    before = f'''механика_вырез_мест = translate [механика_вырез_мест] offset=[0,-{INWARD},{LIFT}]
стенка_щелчка_мест = translate [стенка_щелчка_мест] offset=[0,-{INWARD},{LIFT}]
'''
    text = once(text, anchor, before + anchor)
    text = once(text, 'камера_каймы_мест = translate [камера_каймы_мест] offset=[0,0,1.75]',
                f'камера_каймы_мест = translate [камера_каймы_мест] offset=[0,0,{1.75+LIFT:.2f}]')
    text = once(text, 'камера_каймы_верх = rotate',
                f'камера_каймы_мест = translate [камера_каймы_мест] offset=[0,-{INWARD},0]\nкамера_каймы_верх = rotate')
    # Drop the ineffective legacy V21 throat addition, which was not radial.
    start = text.index('губа_окно = extrude')
    end = text.index('hide губа_сердца', start) + len('hide губа_сердца')
    text = text[:start] + text[end:]
    # Remove the old through-cut diamond; do not merely move it onto an empty surface.
    start = text.index('ромб_ушка_проф =')
    end_anchor = 'корпус_клевера = difference [корпус_клевера,ромб_ушка]'
    end = text.index(end_anchor,start)+len(end_anchor)
    text = text[:start] + 'hide торец_полоса_04\n' + text[end:]
    # Increase only the front thickness; battery, lid and slider remain unchanged.
    h = 11.22 if side else 11.42
    z = 3.7 if side else 3.9
    text = once(text, f'корпус_середина = extrude profile=контур height={h:.2f}',
                f'корпус_середина = extrude profile=контур height={h+LIFT:.2f}')
    text = once(text, f'корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,{z}]',
                f'корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,{z+LIFT:.1f}]')
    # Carry center LED seat and its supports to the raised front. Extend the wire bore.
    if not side:
        for name in ['LED_сквозное','LED_буртик_вырез','паз_LED_п','лапка_LED_п','макет_LED_целый','область_LED']:
            match = re.search(r'^'+re.escape(name)+r' = .+$',text,flags=re.MULTILINE)
            if not match:
                raise ValueError(name)
            line = match.group(0)
            text = once(text,line,line+f'\n{name} = translate [{name}] offset=[0,0,{LIFT}]')
    # New deep spring wells must be cut AFTER partition/holder unions.
    block = f'''колодец_винта_п = cylinder radius=3.20 height=6.20 at=[{XC},{YC-INWARD},{FLOOR+zshift+LIFT:.2f}] segments=64
колодец_винта_л = mirror [колодец_винта_п] plane=x keep=false
колодцы_винтов = union [колодец_винта_п,колодец_винта_л]
'''
    cuts = []
    for ru, _, angle in PETALS:
        name = f'глубокие_колодцы_{ru}'
        block += f'{name} = rotate [колодцы_винтов] angle={angle} axis=z\n'
        cuts.append(name)
    block += 'корпус_клевера = difference [корпус_клевера,' + ','.join(cuts) + ']\n'
    block += 'корпус_до_канавок = translate [корпус_клевера] offset=[0,0,0]\nhide корпус_до_канавок\n'
    # Exact polygon offsets, not scale factors: width .80 mm on straight sections.
    prof = text.split('сердце_низ_тело = extrude profile=',1)[1].split(' height=',1)[0]
    section = m.CrossSection([ast.literal_eval(prof)])
    outer = section.offset(1.7, quality=48).to_polygons()
    inner = section.offset(.9, quality=48).to_polygons()
    assert len(outer) == len(inner) == 1
    block += f'''канавка_сердца_проф = extrude profile={fmt(outer[0])} holes=[{fmt(inner[0])}] height=0.50
канавка_сердца_мест = translate [канавка_сердца_проф] offset=[0,{12.9-INWARD},{groove_z+LIFT:.2f}]
'''
    cuts = []
    for ru, _, angle in PETALS:
        name = f'канавка_сердца_{ru}'
        block += f'{name} = rotate [канавка_сердца_мест] angle={angle} axis=z\n'
        cuts.append(name)
    # LED contour on the appropriate external face for each variant.
    block += '''канавка_LED_наруж = cylinder radius=4.10 height=0.50 segments=96
канавка_LED_внутр = cylinder radius=3.30 height=0.50 segments=96
канавка_LED_кольцо = difference [канавка_LED_наруж,канавка_LED_внутр]
'''
    if side:
        block += '''канавка_LED_пов = rotate [канавка_LED_кольцо] angle=-90 axis=x
канавка_LED = translate [канавка_LED_пов] offset=[0,24.25,-1.90]
'''
    else:
        block += f'канавка_LED = translate [канавка_LED_кольцо] offset=[0,0,{3.8+LIFT:.2f}]\n'
    block += 'корпус_клевера = difference [корпус_клевера,' + ','.join(cuts + ['канавка_LED']) + ']\n'
    if not side:
        block += f'LED_подвод = cylinder radius=2.85 height={LIFT+.05:.2f} at=[0,0,0.24] segments=64\n'
        block += 'корпус_клевера = difference [корпус_клевера,LED_подвод]\n'
    # Latest body definition is the flange chamber subtraction.
    anchor = 'корпус_клевера = difference [корпус_клевера,камера_каймы_верх,камера_каймы_право,камера_каймы_низ,камера_каймы_лево]'
    text = once(text, anchor, anchor + '\n' + block)
    text = '\n'.join(line for line in text.splitlines() if not line.startswith('#'))
    return '''# КЛЕВЕР V23 — ВИНТОВЫЕ ПРУЖИНЫ. CAD-прототип, не испытан печатью.
# Проволока 1.60 мм, средний диаметр 4.00 мм, два полных оборота, шаг 2.20 мм.
# Номинальный просвет 0.60 мм; при ходе 0.80 мм осевой просвет 0.20 мм.
# Сердца и ответная механика сдвинуты к центру на 0.50 мм.
# Лицевая часть поднята на 4.00 мм, чтобы пружины не задевали батарейный отсек.
# Старый сквозной ромб у ушка удалён.
# Канавки: глубина 0.40 мм, номинальная ширина 0.80 мм, на корпусе.
# Жёсткость и ресурс зависят от материала, слоёв и условий печати; не подтверждены.
# Состояния нажатия меняют шаг спирали, но не являются контактным/прочностным расчётом.
''' + text + '\n'


def main():
    for tag in ('center', 'side'):
        text = build_reference(tag == 'side')
        (EX/f'clover_keychain_led_v23_{tag}_reference.forma').write_text(text, encoding='utf-8')
        path = EX/f'clover_keychain_led_v23_{tag}.forma'
        path.write_text(standalone(text).replace('# АВТОНОМНАЯ V22:', '# АВТОНОМНАЯ V23:'), encoding='utf-8')
        print(path)


if __name__ == '__main__':
    main()
