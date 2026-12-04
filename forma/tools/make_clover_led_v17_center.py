"""Generate V17 CENTER from the published V16 CENTER without changing V16/SIDE.

This is an unprinted mechanical prototype, not a wiring design or a proven
retainer. The full reference LED still intersects the battery holder with its
straight pins. The visible cropped pins are an illustration, not instructions.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import make_clover_led_v11_slim as v11
from make_clover_led_threaded_prototype import replace_once

EXAMPLES = ROOT / 'examples'
SOURCE = EXAMPLES / 'clover_keychain_led_v16_center.forma'
SOURCE_SHA256 = 'ae70ece9002c834505e0305fbb18b7eda59a7bd8bf07be95adca8bcc4e08a9b4'
REFERENCE = EXAMPLES / 'clover_v12_reference_electronics.stl'
REFERENCE_SHA256 = '4f13408c547eeb931c031c9931d57d42815f3a3ba937a4ee0acbc2c999ae1824'
ASSEMBLY = EXAMPLES / 'clover_keychain_led_v17_center.forma'
PLATE = EXAMPLES / 'clover_keychain_led_v17_center_print_plate.forma'
LED_TEST = EXAMPLES / 'clover_keychain_led_v17_center_led_resistor_test.forma'

INTRO = '''# КЛЕВЕР V17 CENTER: ЛОКАЛЬНОЕ ИЗМЕНЕНИЕ ЦЕНТРАЛЬНОГО LED ИЗ V16 CENTER.
# Внутренний карман Ø5,7 мм сохраняется; выход по умолчанию Ø5,1 мм.
# Макет LED посажен на 1,6 мм глубже. Две лапки опущены под его буртик.
# Карман и макет резистора сдвинуты по Y на 0,4 мм, иначе есть пересечение.
# ВНИМАНИЕ: уступ под буртик Ø5,2 мм всего около 0,05 мм по радиусу.
# Это очень мало для FDM; удержание, изгиб лапок и реальные допуски НЕ испытаны.
# Монтаж — из открытого отсека до отсека/резистора; лапкам нужен изгиб.
# Полные прямые ножки STL ПЕРЕСЕКАЮТ отсек. Показанное укорочение виртуально:
# это не инструкция резать ножки, проводка и изоляция не спроектированы.
# Без батарейки: сначала пробник и реальные размеры, см. docs/clover_v17_center.md.
# Сборку с электроникой не печатать: используйте отдельную раскладку.

'''


def checked_text(path: Path, digest: str) -> str:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'Pinned V17 source changed: {path}')
    return data.decode('utf-8')


def assembly_content(source: str) -> str:
    # Drop the V16 intro, which says the V12 LED is unchanged; retain the
    # original V12 warnings and every other V16 CENTER construction feature.
    text = INTRO + source[source.index('# КЛЕВЕР V12:'):]
    text = replace_once(
        text,
        'param thread_gap=0.20 min=0.15 max=0.25 step=0.05 label="Зазор резьбы по радиусу — по пробнику" unit="мм"',
        'param thread_gap=0.20 min=0.15 max=0.25 step=0.05 label="Зазор резьбы по радиусу — по пробнику" unit="мм"\n'
        '# Только после примерки: увеличение может убрать упор буртика.\n'
        'param led_exit_d=5.10 min=5.05 max=5.15 step=0.05 label="Диаметр выхода LED — примерить" unit="мм"\n'
        'led_exit_r = derive led_exit_d / 2',
    )
    text = replace_once(
        text,
        'LED_сквозное = cylinder radius=2.85 height=1.50 at=[0,0,2.75]',
        '# Ступень: карман буртика Ø5,7; наружное отверстие по умолчанию Ø5,1.\n'
        '# Светодиод условно Ø5,0/5,2 мм, реальные размеры и печать проверить.\n'
        'LED_сквозное = cylinder radius=led_exit_r height=1.50 at=[0,0,2.75]',
    )
    text = replace_once(
        text,
        '# Размеры бокса 16,6×2,4×2,4 мм, не проект проводки и не изоляция.\n'
        'карман_резистора = box size=[16.6,2.4,2.4] at=[0,3.5,0.0]',
        '# Размеры бокса 16,6×2,4×2,4 мм; локальный сдвиг +0,4 мм по Y.\n'
        '# Карман сообщается с камерой LED; он не является изоляцией.\n'
        'карман_резистора = box size=[16.6,2.4,2.4] at=[0,3.9,0.0]',
    )
    text = replace_once(
        text,
        'балка_LED_п = box size=[1.6,1.8,2.35] at=[3.6,0,1.85]\n'
        'зуб_LED_п_проф = extrude profile=[[2.8,1.85],[2.4,2.1],[2.4,2.35],[4.4,2.35],[4.4,1.85]] height=1.8',
        '# Нижние зубья переставлены под условный буртик нового положения.\n'
        '# При вводе они пересекают жёсткий калибр и должны изгибаться.\n'
        'балка_LED_п = box size=[1.6,1.8,3.95] at=[3.6,0,0.25]\n'
        'зуб_LED_п_проф = extrude profile=[[2.8,0.25],[2.4,0.5],[2.4,0.75],[4.4,0.75],[4.4,0.25]] height=1.8',
    )
    text = replace_once(
        text,
        '# LED поднят на 1,6 мм относительно V11; реальные ножки потребуется решить\n'
        '# отдельно. Полный вариант сохранён скрытым, в сборке нижние концы срезаны.',
        '# LED ниже V16 на 1,6 мм. Ножки полного макета пересекают отсек.\n'
        '# В сборке концы виртуально срезаны до Z=0,1 мм — не способ монтажа.\n'
        '# Закомментируйте hide скрытые_концы_LED, чтобы увидеть конфликт красным.',
    )
    text = replace_once(
        text,
        'макет_LED_целый = translate [LED_STL] offset=[0,-16.109,3.4]',
        'макет_LED_целый = translate [LED_STL] offset=[0,-16.109,1.8]',
    )
    text = replace_once(
        text,
        'макет_LED = intersect [макет_LED_целый,область_LED]\n'
        'hide макет_LED_целый\n'
        'color макет_LED #69d77b material=plastic rough=0.28',
        'макет_LED = intersect [макет_LED_целый,область_LED]\n'
        '# Скрыты только недостающие участки выводов; включить для диагностики.\n'
        'скрытые_концы_LED = difference [макет_LED_целый,область_LED]\n'
        'color скрытые_концы_LED #ff463b rough=0.5\n'
        'hide скрытые_концы_LED\n'
        'hide макет_LED_целый\n'
        'color макет_LED #69d77b material=plastic rough=0.28',
    )
    text = replace_once(
        text,
        'макет_резистора = translate [резистор_пов] offset=[0,3.5,1.2]',
        'макет_резистора = translate [резистор_пов] offset=[0,3.9,1.2]',
    )
    return text


def led_resistor_coupon(assembly: str) -> str:
    lines = v11.start(
        assembly,
        '# V17 CENTER: точный фрагмент LED + смещённого кармана резистора.\n'
        '# Два печатных условных калибра — НЕ электронные компоненты.\n'
        '# Как корпус: лицом к столу; пробуйте настоящий LED без питания.\n',
    )
    lines.extend((
        '# Тот же корпус и ориентация, что в основной раскладке.',
        'граница_LED_теста = box size=[22,16,4.3] at=[0,2,-0.1]',
        'фрагмент_LED_теста = intersect [корпус_клевера,граница_LED_теста]',
        'фрагмент_LED_низ = rotate [фрагмент_LED_теста] angle=180 axis=x',
        'на_столе_LED_фрагмент = translate [фрагмент_LED_низ] offset=[13,12,4.2]',
        '# Условный калибр: Ø5,0 линза, Ø5,2×2 буртик; ножек и электроники нет.',
        '# У настоящего LED размер, форма и плоская сторона могут отличаться.',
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
    plate = v11.plate_content(assembly).replace('# V11:', '# V17 CENTER:', 1)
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
