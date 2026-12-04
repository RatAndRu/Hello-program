"""Derive the flat V19 CENTER prototype from the published V18 scene.

The original reference STL contains a holder, LED and resistor, but no wires or
identified contacts. The bent leads, wire diameters, contact positions, bend
radii and resistor connections below are illustrative assumptions, not a safe
or verified electrical design. The straight reference LED pins hit the holder.
The CAD checks are not a physical print, assembly, insulation or retention test.
"""
from __future__ import annotations

import argparse
import hashlib
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from make_clover_led_threaded_prototype import fmt, replace_once
from make_clover_led_inset_clicker_prototype import fixed_plate_prefix
from make_clover_led_v11_slim import without_electronics

EXAMPLES = ROOT / 'examples'
SOURCE = EXAMPLES / 'clover_keychain_led_v18_center.forma'
SOURCE_SHA256 = '4bf26c1e6b4f4bd287750f281301e4edf880bc4054c6f41137af71ac01a95282'
REFERENCE = EXAMPLES / 'clover_v12_reference_electronics.stl'
REFERENCE_SHA256 = '4f13408c547eeb931c031c9931d57d42815f3a3ba937a4ee0acbc2c999ae1824'
ASSEMBLY = EXAMPLES / 'clover_keychain_led_v19_center_flat.forma'
PLATE = EXAMPLES / 'clover_keychain_led_v19_center_flat_print_plate.forma'
COUPON = EXAMPLES / 'clover_keychain_led_v19_center_flat_route_test.forma'

INTRO = '''# КЛЕВЕР V19 CENTER: ПЛОСКОЕ ЛИЦО И УСЛОВНЫЙ ПРОХОД ОТ ТОРЦА ВЫКЛЮЧАТЕЛЯ.
# На лицевой плоскости Z=4,2 только выход LED Ø5,10; наружного обода нет.
# Сердец, их проёмов и пружин нет. Ушко и крышка расположены отдельно от лица.
# По STL: верх отсека Z=0; нижний наружный край LED Z=2,0: зазор 2,0 мм.
# Каналы открываются со стороны гнезда отсека; торцевой вход у +Y.
# Резистор перенесён вдоль одного из путей; проводка и выводы — СХЕМА.
# В исходном STL нет проводов или идентифицированных контактов! Концы показаны
# условно у торца отсека; реальные места выхода, полярность и соединения неизвестны.
# ПРЯМЫЕ НОЖКИ исходного LED пересекают отсек. Условный изгиб — не инструкция
# резать/сгибать деталь. Раскомментируйте hide прямые_ножки_STL для диагностики.
# Захват номинального буртика Ø5,2 выходом Ø5,1 всего 0,05 мм на сторону.
# Печать, удержание, изгиб лапок, пайка и изоляция НЕ проверены. Без питания!
# Сборку с электроникой НЕ ПЕЧАТАТЬ; используйте отдельные раскладку и пробник.
# Подробности: docs/clover_v19_center_flat.md. Предыдущие версии не изменены.

'''


def checked_text(path: Path, digest: str) -> str:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'Pinned input changed: {path}')
    return data.decode('utf-8')


def lead_path(sign: int) -> list[list[float]]:
    """Hypothetical ~4.05 mm lead, reflected towards the +Y switch end.

    This is not a measurement of the real lead, an instruction to bend it, or
    evidence of a feasible solder joint. It includes .05 mm inside the head.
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
        raise ValueError('Conditional lead exceeds the nominal length')
    points.append((sign * 1.3, y0 - 2.0 - remaining, 1.0))
    return [[round(x, 6), round(-y, 6), round(z, 6)] for x, y, z in points]


def direct_path() -> list[list[float]]:
    """Illustrative LED-to-switch-end centerline, not a real wire measurement."""
    pts = [lead_path(1)[-1]]
    y0 = pts[0][1]
    for k in range(1, 33):
        u = k / 32
        smooth = 3*u*u - 2*u*u*u
        pts.append([1.3 + 7.2*smooth, y0 + (11.3-y0)*u, 1.0])
    pts.append([8.5, 12.6, 1.0])
    for k in range(1, 21):
        a = math.pi*k/40
        pts.append([8.5, 12.6 + 1.4*math.sin(a), 1.0 - 1.4*(1-math.cos(a))])
    pts.append([8.5, 14, -1.2])
    for k in range(1, 21):
        a = math.pi*k/40
        pts.append([8.5, 13 + math.cos(a), -1.2 - math.sin(a)])
    pts.append([8.5, 12.85, -2.2])
    return [[round(v, 6) for v in p] for p in pts]


def led_to_resistor_path() -> list[list[float]]:
    """Illustrative arc from the LED to the near side of a resistor lead."""
    x0, y0 = lead_path(-1)[-1][:2]
    pts = []
    for k in range(33):
        a = math.pi*k/32
        pts.append([x0 - 1.3 + 1.3*math.cos(a), y0 + 1.3*math.sin(a), 1])
    pts.append([-3.9, 2.9, 1])
    for k in range(1, 17):
        a = math.pi*k/32
        pts.append([-4.9 + math.cos(a), 2.9 - math.sin(a), 1])
    pts.append([-6.39, 1.9, 1])
    lengths = [0.0]
    for a, b in zip(pts, pts[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    for i, point in enumerate(pts):
        u = lengths[i] / lengths[-1]
        point[2] = 1 + .4*(3*u*u - 2*u*u*u)
    return [[round(v, 6) for v in p] for p in pts]


def resistor_to_switch_path() -> list[list[float]]:
    """Illustrative far resistor lead-to-holder-side centerline."""
    pts = []
    for k in range(21):
        a = math.pi*k/40
        pts.append([-6.61 - 2*math.sin(a), 14.05, 1.4 - 2*(1-math.cos(a))])
    pts.append([-8.61, 14.05, -1.2])
    for k in range(1, 21):
        a = math.pi*k/40
        pts.append([-8.61, 13.05 + math.cos(a), -1.2 - math.sin(a)])
    pts.append([-8.61, 12.85, -2.2])
    return [[round(v, 6) for v in p] for p in pts]


def paths() -> dict[str, list[list[float]]]:
    return {'п': direct_path(), 'л_LED': led_to_resistor_path(), 'л_отсек': resistor_to_switch_path()}


def assembly_content(source: str) -> str:
    text = INTRO + source[source.index('param slider_pos='):]
    text = '\n'.join(line for line in text.split('\n')
                     if not line.startswith('param press_') and not line.startswith('preset heart_demo'))
    for line in text.splitlines():
        if line.startswith('preset '):
            text = replace_once(text, line, ' '.join(token for token in line.split(' ')
                                                    if not token.startswith('press_')))
    # Entire button geometry, cuts, springs and all associated parameterization.
    text = (text[:text.index('# ----------------- ЧЕТЫРЕ ОТДЕЛЬНЫЕ СКРЫТЫЕ КНОПКИ')]
            + text[text.index('# STL: корпус отсека'):])
    # Do not preserve the old channels, mass-reduction cuts or old button pockets.
    text = (text[:text.index('# Заготовка канала под листочками')]
            + text[text.index('# Локальная точность отверстия'):])
    text = (text[:text.index('precision tolerance=0.005\nзащита_винта_лев')]
            + text[text.index('# Опытные лапки:'):])
    text = (text[:text.index('# Заготовочная V8-выемка;')]
            + text[text.index('корпус_пазы = difference'):])

    text = replace_once(text,
        'LED_сквозное = cylinder radius=led_exit_r height=1.50 at=[0,0,4.05]\n'
        'LED_буртик_вырез = cylinder radius=2.85 height=3.82 at=[0,0,0.24]',
        '''# Внутренний наклонный упор и выход одним вращением профиля: снаружи обода нет.
# Непрерывный профиль также исключает очень близкие совпадающие швы при срезе.
LED_буртик_вырез = lathe points=[[0,0.24],[2.85,0.24],[2.85,3.3],[2.64,4.0],[led_exit_r,4.15],[led_exit_r,4.7],[0,4.7]]
# Вспомогательный калибр выхода только для геометрической диагностики.
LED_сквозное = cylinder radius=led_exit_r height=0.5 at=[0,0,4.15]
hide LED_сквозное''')
    text = replace_once(text,
        '# Над отсеком и рядом с LED — карман для исходного резистора с выводами.\n'
        '# Размеры бокса 16,6×2,4×2,4 мм; локальный сдвиг +0,4 мм по Y.\n'
        '# Карман сообщается с камерой LED; он не является изоляцией.\n'
        'карман_резистора = box size=[16.6,2.4,2.4] at=[0,3.9,0.0]',
        '# Открытый внутрь продольный карман 3,6×16,6×3,6 мм, не изоляция.\n'
        'карман_резистора = box size=[3.6,16.6,3.6] at=[-6.5,6.6,-0.7]')
    old_line = next(line for line in text.splitlines() if line.startswith('корпус_пазы = '))
    text = replace_once(text, old_line,
        'корпус_пазы = difference [заготовка_корпуса,D_вырез,камера,'
        'LED_буртик_вырез,резьба_корпус_лев,резьба_корпус_прав,вход_резьбы_лев,'
        'вход_резьбы_прав,гнездо_крышки,раструб_гнезда,пазы_LED,пазы_отсека]')
    text = replace_once(text, 'ушко = difference [ушко_сырец,рез_кнопка_верх,лицевой_канал]',
                        'ушко = difference [ушко_сырец,D_вырез,камера]')
    text = replace_once(text,
        'корпус_клевера = union [корпус_черновик,ушко,гребень_верх,гребень_право,гребень_низ,гребень_лево,полки_верх,полки_право,полки_низ,полки_лево]',
        'корпус_клевера = union [корпус_черновик,ушко]')
    for old, new in (
        ('# Внутренняя камера без направляющих проводов; перегородка добавлена ниже.',
         '# Торцевая камера условного переключателя; каналы проводов добавлены ниже.'),
        ('# Подрезается только ушко: не перекрывать старый канал и ход сердца.',
         '# Ушко подрезано относительно гнезда отсека и торцевой камеры.'),
        ('# V10: вместо двух чрезмерных вырезов — прямая перегородка толщиной\n'
         '# 1,2 мм. Она возвращает материал и в старой V8-выемке. Выход защёлок\n'
         '# ползунка снизу остаётся открытым. Перегородка занимает часть конца тела\n'
         '# «лицевой_канал»; проводка на этом участке и её изоляция не проверены.',
         '# Перегородка толщиной 1,2 мм; проходы защёлок ползунка сохранены.'),
        ('# Видимые гнутые выводы и короткие провода — схема, не измеренные детали.',
         '# Выводы и проводка условны; реальные контакты и изоляция не измерены.'),
        ('# Точная сетка резистора с прямыми выводами повёрнута в карман поперёк.',
         '# Исходная сетка резистора условно расположена вдоль Y.'),
    ):
        text = replace_once(text, old, new)
    text = replace_once(text,
        'резистор_пов = rotate [резистор_центр] angle=90 axis=y\n'
        'макет_резистора = translate [резистор_пов] offset=[0,3.9,1.2]',
        'резистор_пов = rotate [резистор_центр] angle=90 axis=y\n'
        'резистор_продольно = rotate [резистор_пов] angle=90 axis=z\n'
        'макет_резистора = translate [резистор_продольно] offset=[-6.5,6.6,1.4]')

    # Replace the outside boss and short dead-end windows, not just hide them.
    # Open-bottom, generously overlapping cavities permit laying the modeled
    # conductors before inserting the holder. A single rotated-profile LED cut
    # and simple planar channel cuts avoid sub-0.03 mm coincident slicer seams.
    block = '''# Открытые снизу перекрывающиеся каналы: от LED к торцу +Y и к резистору.
precision tolerance=0.01
канал_п_начало = cylinder radius=2.2 height=2.1 at=[1.3,3.044736,-0.05]
канал_п_конец = cylinder radius=2.2 height=2.1 at=[8.5,12.6,-0.05]
канал_п = hull objects=[канал_п_начало,канал_п_конец]
precision mode=legacy tolerance=0.06
вход_п = box size=[3.6,3.8,3.2] at=[8.5,13.4,-0.7]
канал_л_LED = box size=[7.0,4.3,2.35] at=[-3.6,3.35,-0.05]
вход_л = box size=[4.0,3.0,3.2] at=[-7.8,13.7,-0.7]
камера_выводов = box size=[4.7,4.4,2.05] at=[0,2.75,-0.05]
корпус_клевера = difference [корпус_клевера,канал_п,вход_п,канал_л_LED,вход_л,камера_выводов,карман_резистора]
color корпус_клевера #185b3a rough=0.58

'''
    text = (text[:text.index('# Локальный обод поднимает')] + block
            + text[text.index('# ---------------- КРЫШКА С ДВУМЯ БОКОВЫМИ ВИНТАМИ'):])

    start = text.index('# Схематические ножки:')
    end = text.index('# Полные исходные прямые ножки', start)
    block = '# Схематические выводы и габариты, а не измеренные детали/соединения.\n'
    for sign, name in ((1, 'п'), (-1, 'л')):
        block += f'условный_вывод_{name} = sweep path={fmt(lead_path(sign))} radius=0.1 sides=16\n'
    block += 'макет_LED = union [головка_LED,условный_вывод_п,условный_вывод_л]\n'
    block += 'color макет_LED #69d77b material=plastic rough=0.28\n'
    for name, path in paths().items():
        block += f'условный_провод_{name} = sweep path={fmt(path)} radius=0.4 sides=16\n'
        block += f'проверка_прохода_{name} = sweep path={fmt(path)} radius=0.6 sides=24\n'
        block += f'hide проверка_прохода_{name}\n'
    block += ('color условный_провод_п #cb4f41\ncolor условный_провод_л_LED #343c48\n'
              'color условный_провод_л_отсек #343c48\n')
    text = text[:start] + block + text[end:]
    return text


def print_prefix(assembly: str, title: str) -> list[str]:
    prefix = fixed_plate_prefix(without_electronics(assembly))
    result = [title + prefix, '# ---------------- ПЕЧАТНЫЕ ДЕТАЛИ, БЕЗ ЭЛЕКТРОНИКИ ----------------']
    result.extend(f'hide {name}' for name in ('корпус_клевера', 'крышка_клевера', 'ползунок',
                                             'винт_левый', 'винт_правый'))
    return result


def plate_content(assembly: str) -> str:
    lines = print_prefix(assembly,
        '# V19 CENTER: пять отдельных деталей. Корпус лицом к столу, проверьте поддержки.\n')
    lines.extend((
        'на_столе_корпус = rotate [корпус_клевера] angle=180 axis=x',
        'на_столе_корпус = translate [на_столе_корпус] offset=[27,33,4.2]',
        'на_столе_крышка = translate [крышка_клевера] offset=[78,32,7.7]',
        'на_столе_ползунок = translate [ползунок] offset=[75,44.2,9.25]',
        'на_столе_винт1 = translate [винт_левый] offset=[105.6,58,7.7]',
        'на_столе_винт2 = translate [винт_правый] offset=[79.4,58,7.7]',
    ))
    return '\n'.join(lines) + '\n'


def coupon_content(assembly: str) -> str:
    lines = print_prefix(assembly,
        '# V19: точный вырез корпуса с LED, проводными каналами и карманом резистора.\n'
        '# Калибры — грубые печатные макеты, не электронные компоненты. Без питания!\n')
    lines.extend((
        '# Границы обрезают полный корпус; это не пробник защёлок отсека/крышки.',
        'граница_пробника = box size=[21,20,7.2] at=[0,6.5,-3]',
        'фрагмент_пробника = intersect [корпус_клевера,граница_пробника]',
        'фрагмент_пробника_низ = rotate [фрагмент_пробника] angle=180 axis=x',
        'на_столе_пробник = translate [фрагмент_пробника_низ] offset=[12,18,4.2]',
        '# Номинальный LED-калибр: Ø5,0 линза и Ø5,2×2 буртик; без ножек.',
        'precision tolerance=0.006',
        'калибр_LED = lathe points=[[0,0],[2.6,0],[2.6,2],[2.5,2],[2.5,7],[2.4,7.6],[2.0,8.3],[1.4,9.0],[0.7,9.4],[0,9.5]]',
        'precision mode=legacy tolerance=0.06',
        'на_столе_LED_калибр = translate [калибр_LED] offset=[32,7,0]',
        '# Грубый калибр 16×2×2 мм с толстыми условными выводами, без электроники.',
        'калибр_резистор_тело = box size=[6,2,2] at=[0,0,0]',
        'калибр_резистор_выводы = box size=[16,0.7,0.7] at=[0,0,0.65]',
        'калибр_резистора = union [калибр_резистор_тело,калибр_резистор_выводы]',
        'на_столе_резистор_калибр = translate [калибр_резистора] offset=[38,17,0]',
    ))
    return '\n'.join(lines) + '\n'


def outputs() -> dict[Path, str]:
    if hashlib.sha256(REFERENCE.read_bytes()).hexdigest() != REFERENCE_SHA256:
        raise ValueError(f'Pinned reference changed: {REFERENCE}')
    assembly = assembly_content(checked_text(SOURCE, SOURCE_SHA256))
    return {ASSEMBLY: assembly, PLATE: plate_content(assembly), COUPON: coupon_content(assembly)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='compare generated scenes without writing')
    args = parser.parse_args()
    ok = True
    for path, content in outputs().items():
        if args.check:
            same = path.is_file() and path.read_text(encoding='utf-8') == content
            ok &= same
            print(('Up to date: ' if same else 'Out of date: ') + str(path), flush=True)
        else:
            path.write_text(content, encoding='utf-8')
            print('Wrote', path, flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
