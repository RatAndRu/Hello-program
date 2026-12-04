"""Derive the unprinted V18 CENTER 2-mm-gap prototype from published V17.

Only the central LED area is changed. The bent leads and short wires are
schematic, not the original straight STL leads or a complete electrical design.
The original straight leads still hit the holder. No physical fit, soldering,
wire route, snap strength, printability, or insulation is established.
"""
from __future__ import annotations

import argparse
import hashlib
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import make_clover_led_v11_slim as v11
from make_clover_led_threaded_prototype import fmt, replace_once

EXAMPLES = ROOT / 'examples'
SOURCE = EXAMPLES / 'clover_keychain_led_v17_center.forma'
SOURCE_SHA256 = '318acad6ce4366694562b24431e5261ad6abde22aecca00b8b368e2cc50956ba'
REFERENCE = EXAMPLES / 'clover_v12_reference_electronics.stl'
REFERENCE_SHA256 = '4f13408c547eeb931c031c9931d57d42815f3a3ba937a4ee0acbc2c999ae1824'
ASSEMBLY = EXAMPLES / 'clover_keychain_led_v18_center.forma'
PLATE = EXAMPLES / 'clover_keychain_led_v18_center_print_plate.forma'
LED_TEST = EXAMPLES / 'clover_keychain_led_v18_center_led_resistor_test.forma'

INTRO = '''# КЛЕВЕР V18 CENTER: 2 ММ ОТ ВЕРХА ОТСЕКА ДО ПОДОШВЫ ЦЕНТРАЛЬНОГО LED.
# Исходный отсек Zmax=0, подошва исходной головки LED Z=2,0 мм.
# Относительно V17 LED поднят на 1,2 мм: над обычной плоскостью он выступает
# на 7,3 мм, над новым ободом на 6,1 мм. Выход Ø5,1 мм сохранён.
# Видимые гнутые выводы и короткие провода — УСЛОВНЫЕ, не реальная проводка.
# Они лишь иллюстрируют место соединения и заканчиваются внутри карманов.
# ПОЛНЫЕ ПРЯМЫЕ НОЖКИ исходного STL всё ещё пересекают отсек; для их обзора
# закомментируйте hide прямые_ножки_STL. Это НЕ инструкция их резать или гнуть.
# Реальные размеры LED, пайка, изоляция и путь к контактам НЕ проверены.
# Упор буртика условного LED всего 0,05 мм на сторону; фиксация не доказана.
# Без батарейки и питания: сначала реальный обмер и механический пробник.
# Сборка с электроникой не для печати; используйте отдельную раскладку.
# Инструкция: docs/clover_v18_center.md. Торцевой вариант SIDE не изменён.

'''


def checked_text(path: Path, digest: str) -> str:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'Pinned V18 source changed: {path}')
    return data.decode('utf-8')


def lead_path(sign: int) -> list[list[float]]:
    """Illustrative 4.05-mm centerline, including 0.05 mm embedded in the head.

    The fine radius and shape approximate nothing about a real part's bend limit.
    The centerline moves around the block-shaped reference holder for visualization.
    """
    y0 = -0.00019186401367364
    points = [(sign * 1.9, y0, 2.05), (sign * 1.9, y0, 1.4)]
    for k in range(1, 17):
        a = -math.pi * k / 32
        points.append((sign * 1.9, y0 - .4 + .4 * math.cos(a), 1.4 + .4 * math.sin(a)))
    for k in range(1, 17):
        u = k / 16
        x = 1.9 - .6 * (3 * u * u - 2 * u * u * u)
        points.append((sign * x, y0 - .4 - 1.6 * u, 1.0))
    remaining = 4.05 - sum(math.dist(a, b) for a, b in zip(points, points[1:]))
    if remaining <= 0:
        raise ValueError('Conditional lead path exceeds its nominal length')
    points.append((sign * 1.3, y0 - 2.0 - remaining, 1.0))
    return [[round(value, 6) for value in point] for point in points]


def assembly_content(source: str) -> str:
    text = INTRO + source[source.index('# КЛЕВЕР V12:'):]
    text = replace_once(
        text,
        '# В сборочном макете прямые концы ножек LED виртуально укорочены. Проводка, пайка,\n'
        '# допуски изгиба и электрическая изоляция не спроектированы и не проверены.',
        '# Видимые выводы и короткие провода условны; прямые ножки STL конфликтуют с отсеком.\n'
        '# Маршрут к контактам, пайка, изгиб и электрическая изоляция не проверены.',
    )
    for old, new in (
        ('LED_сквозное = cylinder radius=led_exit_r height=1.50 at=[0,0,2.75]',
         'LED_сквозное = cylinder radius=led_exit_r height=1.50 at=[0,0,4.05]'),
        ('LED_буртик_вырез = cylinder radius=2.85 height=2.61 at=[0,0,0.24]',
         'LED_буртик_вырез = cylinder radius=2.85 height=3.82 at=[0,0,0.24]'),
        ('балка_LED_п = box size=[1.6,1.8,3.95] at=[3.6,0,0.25]',
         'балка_LED_п = box size=[1.6,1.8,2.75] at=[3.6,0,1.45]'),
        ('зуб_LED_п_проф = extrude profile=[[2.8,0.25],[2.4,0.5],[2.4,0.75],[4.4,0.75],[4.4,0.25]] height=1.8',
         'зуб_LED_п_проф = extrude profile=[[2.8,1.45],[2.4,1.70],[2.4,1.95],[4.4,1.95],[4.4,1.45]] height=1.8'),
        ('макет_LED_целый = translate [LED_STL] offset=[0,-16.109,1.8]',
         'макет_LED_целый = translate [LED_STL] offset=[0,-16.109,3.0]'),
    ):
        text = replace_once(text, old, new)
    text = replace_once(
        text,
        'корпус_клевера = difference [корпус_клевера,ромб_ушка]\n'
        'color корпус_клевера #185b3a rough=0.58',
        '''корпус_клевера = difference [корпус_клевера,ромб_ушка]
# Локальный обод поднимает выход до Z=5,40, сохраняя относительное заглубление.
precision tolerance=0.006
LED_обод_заг = cylinder radius=3.8 height=1.25 at=[0,0,4.15]
LED_обод = difference [LED_обод_заг,LED_сквозное]
корпус_клевера = union [корпус_клевера,LED_обод]
precision mode=legacy tolerance=0.06
# Два местных кармана под условные соединения. Они не ведут к контактам отсека.
LED_окно_соединения_п = box size=[1.5,4.0,1.8] at=[1.3,-3.3,0.1]
LED_окно_соединения_л = mirror [LED_окно_соединения_п] plane=x keep=false
корпус_клевера = difference [корпус_клевера,LED_окно_соединения_п,LED_окно_соединения_л]
color корпус_клевера #185b3a rough=0.58''',
    )
    text = replace_once(
        text,
        '# LED ниже V16 на 1,6 мм. Ножки полного макета пересекают отсек.\n'
        '# В сборке концы виртуально срезаны до Z=0,1 мм — не способ монтажа.\n'
        '# Закомментируйте hide скрытые_концы_LED, чтобы увидеть конфликт красным.',
        '# Исходная головка LED поднята на 1,2 мм относительно V17.\n'
        '# Видимые гнутые выводы и короткие провода — схема, не измеренные детали.\n'
        '# Оригинальные прямые ножки ниже сохранены отдельно для проверки конфликта.',
    )
    right, left = lead_path(1), lead_path(-1)
    right_wire = [right[-1], [1.3, -5.0, 1.0]]
    left_wire = [left[-1], [-1.3, -5.0, 1.0]]
    block = f'''# От исходной сетки оставлена только настоящая форма головки выше подошвы.
область_головки_LED = box size=[8,8,12] at=[0,0,2.0]
головка_LED = intersect [макет_LED_целый,область_головки_LED]
# Схематические ножки: радиус 0,1 мм, длина центра ~4,05 мм с заходом в головку.
условный_вывод_п = sweep path={fmt(right)} radius=0.1 sides=16
условный_вывод_л = sweep path={fmt(left)} radius=0.1 sides=16
макет_LED = union [головка_LED,условный_вывод_п,условный_вывод_л]
color макет_LED #69d77b material=plastic rough=0.28
# Отрезки Ø0,8 мм только касаются условных выводов и обрываются в карманах.
условный_провод_п = sweep path={fmt(right_wire)} radius=0.4 sides=16
условный_провод_л = sweep path={fmt(left_wire)} radius=0.4 sides=16
color условный_провод_п #cb4f41
color условный_провод_л #343c48
# Полные исходные прямые ножки, а не условно изогнутые: пересекают отсек.
прямые_ножки_STL = difference [макет_LED_целый,область_головки_LED]
color прямые_ножки_STL #ff463b rough=0.5
hide прямые_ножки_STL
hide макет_LED_целый'''
    text = replace_once(
        text,
        'область_LED = box size=[8,8,15] at=[0,0,0.1]\n'
        'макет_LED = intersect [макет_LED_целый,область_LED]\n'
        '# Скрыты только недостающие участки выводов; включить для диагностики.\n'
        'скрытые_концы_LED = difference [макет_LED_целый,область_LED]\n'
        'color скрытые_концы_LED #ff463b rough=0.5\n'
        'hide скрытые_концы_LED\n'
        'hide макет_LED_целый\n'
        'color макет_LED #69d77b material=plastic rough=0.28',
        block,
    )
    return text


def led_resistor_coupon(assembly: str) -> str:
    lines = v11.start(
        assembly,
        '# V18 CENTER: точный фрагмент LED, обода, двух карманов и кармана резистора.\n'
        '# Два печатных условных калибра — НЕ электронные компоненты.\n'
        '# Как корпус: ободом к столу; пробуйте настоящий LED без питания.\n',
    )
    lines.extend((
        'граница_LED_теста = box size=[22,16,5.6] at=[0,2,-0.2]',
        'фрагмент_LED_теста = intersect [корпус_клевера,граница_LED_теста]',
        'фрагмент_LED_низ = rotate [фрагмент_LED_теста] angle=180 axis=x',
        'на_столе_LED_фрагмент = translate [фрагмент_LED_низ] offset=[13,12,5.4]',
        '# Условный калибр: Ø5,0 линза, Ø5,2×2 буртик; ножек и электроники нет.',
        'precision tolerance=0.006',
        'калибр_LED = lathe points=[[0,0],[2.6,0],[2.6,2],[2.5,2],[2.5,7],[2.4,7.6],[2.0,8.3],[1.4,9.0],[0.7,9.4],[0,9.5]]',
        'precision mode=legacy tolerance=0.06',
        'на_столе_LED_калибр = translate [калибр_LED] offset=[34,7,0]',
        '# Грубый калибр 16×2×2 мм с условными прямыми выводами — не резистор.',
        'калибр_резистор_тело = box size=[6,2,2] at=[0,0,0]',
        'калибр_резистор_выводы = box size=[16,0.7,0.7] at=[0,0,0.65]',
        'калибр_резистора = union [калибр_резистор_тело,калибр_резистор_выводы]',
        'на_столе_резистор_калибр = translate [калибр_резистора] offset=[36,16,0]',
    ))
    return '\n'.join(lines) + '\n'


def outputs() -> dict[Path, str]:
    if hashlib.sha256(REFERENCE.read_bytes()).hexdigest() != REFERENCE_SHA256:
        raise ValueError(f'Pinned reference STL changed: {REFERENCE}')
    assembly = assembly_content(checked_text(SOURCE, SOURCE_SHA256))
    plate = v11.plate_content(assembly).replace('# V11:', '# V18 CENTER:', 1)
    plate = replace_once(plate, 'offset=[27,33,4.2]', 'offset=[27,33,5.4]')
    plate = replace_once(plate, 'offset=[75,44.2,9.12]', 'offset=[75,44.2,9.25]')
    return {ASSEMBLY: assembly, PLATE: plate, LED_TEST: led_resistor_coupon(assembly)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='compare generated scenes without rewriting')
    args = ap.parse_args()
    ok = True
    for path, text in outputs().items():
        if args.check:
            same = path.is_file() and path.read_text(encoding='utf-8') == text
            ok &= same
            print(('Up to date: ' if same else 'Out of date: ') + str(path), flush=True)
        else:
            path.write_text(text, encoding='utf-8')
            print('Wrote', path, flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
