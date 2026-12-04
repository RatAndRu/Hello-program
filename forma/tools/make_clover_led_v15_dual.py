"""Create two separately editable V15 clover prototypes from pinned V14.

One has a horizontal edge LED; the other a central, vertical LED. Both are
unprinted prototypes. Their moving parts, small clearances, supports, electrical
connections and insulation need physical tests. Older versions are not modified.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from make_clover_led_threaded_prototype import fmt, replace_block, replace_once
import make_clover_led_v11_slim as v11
import make_clover_led_v14_side as v14
from clover_v15_profiles import BAY_GUARD, BODY_INSET

EXAMPLES = ROOT / 'examples'
SOURCE = v14.ASSEMBLY
SOURCE_SHA256 = 'ace79e8a41bc1a88e6bad0d2f4e21d852e7e9fa475a1509a6d5aabec195492ee'
REFERENCE = EXAMPLES / 'clover_v15_reference_electronics.stl'
ASSEMBLIES = {kind: EXAMPLES / f'clover_keychain_led_v15_{kind}.forma' for kind in ('side', 'center')}

INTRO = '''# КЛЕВЕР V15 {title} — ОТДЕЛЬНЫЙ НЕПЕЧАТАННЫЙ ОПЫТНЫЙ ПРОТОТИП.
# {led_note}
# Основное тело 11,8 мм вместо 13,6 мм; у CENTER локальный буртик LED
# повышает толщину до 12,8 мм. Крыша и перегородки отделяют отсек от
# карманов сердец. Сохранён небольшой расчётный зазор и ход.
# Ромб глубиной 0,4 мм — НА КОРПУСЕ, вокруг основания ушка. Второй ромб
# вокруг круглого гнезда LED. Шов FDM задаётся в слайсере, а не в этой модели.
# Узкие ножки сердечек, защёлки, опоры, монтаж и удаляемость поддержек НЕ
# подтверждены печатью. Сначала испытать пробники без батарейки и питания.
# STL выключателя — ЗОНА ХОДА, не измеренные габариты рычага! Электросхема,
# номинал резистора, контакты, изоляция и прокладка проводов НЕ проверены.
# Сборочную сцену целиком НЕ печатать. CLI: STL рядом; GUI: STL в imports.
# Печатная резьба P3×0,8 — не ISO M3. См. docs/clover_v15_dual.md.

'''

SIDE_SOCKET = '''# Горизонтальный LED +Y; ось Z=-1,9 совпадает с серединой корпуса.
# Поворот исходного LED вокруг его оси ставит выводы друг над другом и
# оставляет место для стенок кармана сердца. Наружной скобы нет.
precision tolerance=0.006
LED_буртик_заг = cylinder radius=5.15 height=5.5 at=[0,0,0]
LED_буртик_поворот = rotate [LED_буртик_заг] angle=-90 axis=x
LED_буртик = translate [LED_буртик_поворот] offset=[0,19.15,-1.9]
LED_крепление = difference [LED_буртик,D_вырез,камера,рез_кнопка_верх,гнездо_крышки,раструб_гнезда]
# Широкая часть только под фланцем; тонкие индивидуальные проходы под
# выводы ограждены стенкой. Фланец начинается у Y=20,8 и заканчивается Y=22,8.
LED_камера_цил = cylinder radius=2.7 height=2.1 at=[0,0,0]
LED_камера_пов = rotate [LED_камера_цил] angle=-90 axis=x
LED_камера = translate [LED_камера_пов] offset=[0,20.75,-1.9]
# Вход с торца достаточно широк для фланца: узкие каналы позади НЕ
# позволяют протолкнуть LED со стороны отсека.
LED_выход_цил = cylinder radius=2.7 height=1.9 at=[0,0,0]
LED_выход_пов = rotate [LED_выход_цил] angle=-90 axis=x
LED_выход = translate [LED_выход_пов] offset=[0,22.8,-1.9]
LED_оболочка_проф = cylinder radius=0.98 height=5.6 at=[0,0,0]
LED_оболочка_поворот = rotate [LED_оболочка_проф] angle=-90 axis=x
LED_оболочка_верх = translate [LED_оболочка_поворот] offset=[0,15.3,0]
LED_оболочка_низ = translate [LED_оболочка_поворот] offset=[0,15.3,-3.8]
LED_оболочки = union [LED_оболочка_верх,LED_оболочка_низ]
LED_вывод_проф = cylinder radius=0.38 height=5.7 at=[0,0,0]
LED_вывод_поворот = rotate [LED_вывод_проф] angle=-90 axis=x
LED_вывод_верх = translate [LED_вывод_поворот] offset=[0,15.25,0]
LED_вывод_низ = translate [LED_вывод_поворот] offset=[0,15.25,-3.8]
LED_канал = union [LED_камера,LED_выход,LED_вывод_верх,LED_вывод_низ]
# Удлинённый торец оставляет материал под канавкой, не вскрывая пазы.
# Внутренние упругие лапки: при вводе с торца фланец проходит зубцы,
# затем зубцы расположены перед ним. Их изгиб и удержание не испытаны.
LED_паз_бок_п = box size=[0.55,3.3,2.0] at=[3.65,22.0,-2.9]
LED_паз_верх_п = box size=[1.25,3.3,0.35] at=[3.05,22.0,-1.3]
LED_паз_низ_п = box size=[1.25,3.3,0.35] at=[3.05,22.0,-2.85]
LED_паз_п = union [LED_паз_бок_п,LED_паз_верх_п,LED_паз_низ_п]
LED_паз_л = mirror [LED_паз_п] plane=x keep=false
LED_пазы = union [LED_паз_п,LED_паз_л]
LED_плечо_п = box size=[0.7,3.45,1.2] at=[3.05,21.775,-2.5]
LED_зуб_п = box size=[0.4,0.4,1.2] at=[2.77,23.1,-2.5]
LED_лапка_п = union [LED_плечо_п,LED_зуб_п]
LED_лапка_л = mirror [LED_лапка_п] plane=x keep=false
LED_защёлки = union [LED_лапка_п,LED_лапка_л]
precision mode=legacy tolerance=0.06
'''

CENTER_SOCKET = '''# Центральный LED вдоль Z, линзой наружу. Фланец опирается на внутреннюю
# полку, два индивидуальных прохода ведут в отсек. Встроенные зубцы поверх
# фланца задуманы для ввода с лица, их изгиб и удержание не испытаны.
# Закрытые буртиком пазы требуют проверки доступности поддержек.
precision tolerance=0.006
LED_камера = cylinder radius=2.70 height=3.55 at=[0,0,1.50]
LED_вывод_п = cylinder radius=0.38 height=1.51 at=[1.9,0,0.0]
LED_вывод_л = cylinder radius=0.38 height=1.51 at=[-1.9,0,0.0]
LED_канал = union [LED_камера,LED_вывод_п,LED_вывод_л]
LED_паз_бок_п = box size=[0.55,2.5,2.35] at=[3.65,0,1.8]
LED_паз_перед_п = box size=[1.25,0.35,2.35] at=[3.05,0.65,1.8]
LED_паз_зад_п = box size=[1.25,0.35,2.35] at=[3.05,-0.65,1.8]
LED_паз_п = union [LED_паз_бок_п,LED_паз_перед_п,LED_паз_зад_п]
LED_паз_л = mirror [LED_паз_п] plane=x keep=false
LED_пазы = union [LED_паз_п,LED_паз_л]
LED_плечо_п = box size=[0.7,1.0,2.5] at=[3.05,0,1.5]
LED_зуб_п = box size=[0.3,1.0,0.35] at=[2.70,0,3.65]
LED_лапка_п = union [LED_плечо_п,LED_зуб_п]
LED_лапка_л = mirror [LED_лапка_п] plane=x keep=false
LED_защёлки = union [LED_лапка_п,LED_лапка_л]
precision mode=legacy tolerance=0.06
'''

COMMON_BODY = '''# Электронный карман и питание как в V14. В месте соседства с верхним
# сердцем восстановлена ограждающая стенка, не скрытая щель.
карман_резистора_у_LED = box size=[7.6,2.2,2.6] at=[5.5,16.6,-5.1]
канал_питания = box size=[1.2,1.6,1.2] at=[9.8,16.55,-4.4]
# Оболочка на 0,65 мм шире отсека и основной камеры, с повторным
# вычитанием электронного отсека и исходных проходов после объединения.
ограда_отсека_проф = extrude profile={guard} height=7.33
ограда_отсека_сырец = translate [ограда_отсека_проф] offset=[0,0,-6.48]
# Граница выше посадки крышки; пазы гибких лапок сохраняются.
ограда_отсека = difference [ограда_отсека_сырец,пазы_отсека]
карманы_сердец = union [рез_кнопка_верх,рез_кнопка_право,рез_кнопка_низ,рез_кнопка_лево]
ограда_сердец_вставка = translate [ограда_отсека] offset=[0,0,0]
# По бокам резистора — отдельная обтекающая локальная перегородка.
ограда_резистора_заг = box size=[8.8,3.4,3.8] at=[5.5,16.6,-5.7]
ограда_резистора = intersect [ограда_резистора_заг,карманы_сердец]
# Плоская крышка отсека 0,6 мм по полной проекции отсека и основной камеры.
потолок_отсек_проф = extrude profile={bay} height=0.6
потолок_отсек = translate [потолок_отсек_проф] offset=[0,0,0.25]
потолок_камера_черн = translate [рычаг_камера] offset=[0,0,6.85]
потолок_граница = box size=[50,50,0.6] at=[0,0,0.25]
потолок_камера = intersect [потолок_камера_черн,потолок_граница]
потолок_сплошной = union [потолок_отсек,потолок_камера]
'''

EAR_DIAMOND = '''# Ромб 15,4×10,6 мм описывает основание ушка на торце КОРПУСА,
# не затрагивая ни кольцо, ни перемычку ушка.
# Внутренний контур корпуса отстоит на 0,4 мм по нормали от внешнего XY;
# пересечение с ромбовидной рамкой даёт гравировку по кривому торцу.
контур_внутрь_04_проф = extrude profile={inside} height=11.22
контур_внутрь_04 = translate [контур_внутрь_04_проф] offset=[0,0,-7.51]
# Резец доходит за внешнюю поверхность, без совпадающих граней корпуса.
торец_граница = box size=[60,60,11.22] at=[0,0,-7.51]
торец_полоса_04 = difference [торец_граница,контур_внутрь_04]
ромб_ушка_проф = extrude profile=[[-7.7,0],[0,-5.3],[7.7,0],[0,5.3]] holes=[[[-7.0,0],[0,-4.7],[7.0,0],[0,4.7]]] height=15
ромб_ушка_пов = rotate [ромб_ушка_проф] angle=90 axis=x
ромб_ушка_маска = translate [ромб_ушка_пов] offset=[0,-15,-1.9]
ромб_ушка = intersect [торец_полоса_04,ромб_ушка_маска]
корпус_клевера = difference [корпус_клевера,ромб_ушка]
'''

SIDE_DIAMOND = '''# Ромб на плоском торце буртика охватывает круглое выходное отверстие;
# вершины и гнездо центрированы по Z=-1,9; выемка 0,4 мм внутрь торца.
ромб_LED_проф = extrude profile=[[-4.8,0],[0,-4.8],[4.8,0],[0,4.8]] holes=[[[-4.15,0],[0,-4.15],[4.15,0],[0,4.15]]] height=0.41
ромб_LED_пов = rotate [ромб_LED_проф] angle=90 axis=x
ромб_LED = translate [ромб_LED_пов] offset=[0,24.66,-1.9]
корпус_клевера = difference [корпус_клевера,ромб_LED]
'''

CENTER_DIAMOND = '''# У центральной версии ромб на лицевом буртике вокруг круглого LED.
# Это декоративная гравировка; она не задаёт расположение шва слайсеру.
ромб_LED_проф = extrude profile=[[-4.8,0],[0,-4.8],[4.8,0],[0,4.8]] holes=[[[-4.15,0],[0,-4.15],[4.15,0],[0,4.15]]] height=0.41
ромб_LED = translate [ромб_LED_проф] offset=[0,0,4.6]
корпус_клевера = difference [корпус_клевера,ромб_LED]
'''

SIDE_LED_REF = '''# LED из исходного STL повернут горизонтально и затем на 90° вокруг оси.
граница_LED_STL = box size=[8,8,15] at=[0,16.109,-5.5]
LED_STL = intersect [электроника_STL,граница_LED_STL]
LED_центр = translate [LED_STL] offset=[0,-16.109,0]
LED_поворот = rotate [LED_центр] angle=-90 axis=x
LED_вдоль_оси = rotate [LED_поворот] angle=90 axis=y
макет_LED = translate [LED_вдоль_оси] offset=[0,21.8,-1.9]
color макет_LED #82dc87 material=plastic rough=0.28
'''

CENTER_LED_REF = '''# Центральный LED как в V12; концы выводов виртуально обрезаны на 2,5 мм,
# иначе они входят в отсек. Реальное подсоединение и изоляция не проверены.
граница_LED_STL = box size=[8,8,15] at=[0,16.109,-5.5]
LED_STL = intersect [электроника_STL,граница_LED_STL]
макет_LED_целый = translate [LED_STL] offset=[0,-16.109,2.6]
область_LED = box size=[8,8,15] at=[0,0,0.1]
макет_LED = intersect [макет_LED_целый,область_LED]
hide макет_LED_целый
color макет_LED #82dc87 material=plastic rough=0.28
'''


def assembly_content(source: str, kind: str) -> str:
    if kind not in ASSEMBLIES:
        raise ValueError(kind)
    intro = INTRO.format(title=kind.upper(), led_note=(
        'LED горизонтален на торце, ушко напротив него.' if kind == 'side'
        else 'LED в центре клевера вдоль Z, как в центральной компоновке V12.'))
    text = intro + source[source.index('param slider_pos='):]
    def rep(a: str, b: str):
        nonlocal text
        text = replace_once(text, a, b)
    rep('корпус_середина = extrude profile=контур height=13.02',
        'корпус_середина = extrude profile=контур height=11.22')
    rep('корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,5.5]',
        'корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,3.7]')
    for d in ('верх', 'право', 'низ', 'лево'):
        for name in ('рез_кнопка_'+d, 'гребень_'+d, 'полки_'+d, 'пружина_'+d+'_мест'):
            rep(f'{name} = translate [{name}] offset=[0,0,1.6]',
                f'{name} = translate [{name}] offset=[0,0,-0.2]')
    rep('сердце_мест = translate [сердце_мест] offset=[0,0,1.6]',
        'сердце_мест = translate [сердце_мест] offset=[0,0,-0.2]')
    rep('фиксатор_сердца = box size=[1.6,1.6,3.0] at=[-3.55,17.6,1.75] round=0.08 detail=3',
        'фиксатор_сердца = box size=[1.6,1.6,2.50] at=[-3.55,17.6,2.25] round=0.08 detail=3')
    for stem, old, new in (('л', 'height=1.6', 'height=1.1'), ('п', 'height=1.6', 'height=1.1'),
                           ('щелчка', 'height=1.4', 'height=0.75')):
        old_line = v11.line(text, f'ножка_{stem}_проф = extrude ')
        rep(old_line, old_line.replace(old, new))
    rep('# V14: глубина внутренней ножки 1,4 мм для зазора до потолка отсека.',
        '# V15: ножки локально уже, чтобы между ними и отсеком поместилась стенка; прочность не проверена.')
    rep('кольцо_ушка = translate [кольцо_ушка_масштаб] offset=[0,-23.5,3.35]',
        'кольцо_ушка = translate [кольцо_ушка_масштаб] offset=[0,-23.5,2.45]')
    rep('мостик_ушка = box size=[4.5,3.1,3.2] at=[0,-19.55,-2.6] round=0.35 detail=3',
        'мостик_ушка = box size=[4.5,3.1,3.2] at=[0,-19.55,-3.5] round=0.35 detail=3')
    rep('# Z=-1,00 совпадает с серединой основного корпуса (-7,8...+5,8).',
        '# Z=-1,90 совпадает с серединой основного корпуса (-7,8...+4,0).')
    text = replace_block(text, '# Небольшой гладкий литой буртик у края',
                         'корпус_клевера = union [корпус_черновик,ушко,LED_крепление',
                         SIDE_SOCKET if kind == 'side' else CENTER_SOCKET)
    if kind == 'side':
        rep('корпус_клевера = union [корпус_черновик,ушко,LED_крепление,гребень_верх,гребень_право,гребень_низ,гребень_лево,полки_верх,полки_право,полки_низ,полки_лево]',
            'корпус_клевера = union [корпус_черновик,ушко,LED_крепление,LED_оболочки,гребень_верх,гребень_право,гребень_низ,гребень_лево,полки_верх,полки_право,полки_низ,полки_лево]')
    else:
        rep('корпус_клевера = union [корпус_черновик,ушко,LED_крепление,гребень_верх,гребень_право,гребень_низ,гребень_лево,полки_верх,полки_право,полки_низ,полки_лево]',
            'корпус_клевера = union [корпус_черновик,ушко,гребень_верх,гребень_право,гребень_низ,гребень_лево,полки_верх,полки_право,полки_низ,полки_лево]')
    # Keep the partition and its switch passages from V14. Recreate the flat
    # roof and add curved/local separating walls before re-cutting electronics.
    common = COMMON_BODY.format(guard=fmt(BAY_GUARD), bay=fmt(v14.BAY))
    # An integral center collar leaves 0.45 mm of material between the
    # engraving and the end of the snap-relief slots. Without it the diamond
    # breaks into those slots. It increases only the local maximum thickness.
    if kind == 'center':
        common += ('\n# Литой буртик: канавка не вскрывает пазы защёлок.\n'
                   'LED_ворот = cylinder radius=5.05 height=1.05 at=[0,0,3.95]\n')
    collar = ',LED_ворот' if kind == 'center' else ''
    body = common + (f'\nкорпус_клевера = union [корпус_клевера,ограда_сердец_вставка,ограда_резистора,потолок_сплошной{collar}]\n'
                     'корпус_клевера = difference [корпус_клевера,D_вырез,камера,карман_резистора_у_LED,канал_питания,LED_канал,LED_пазы]\n'
                     'корпус_клевера = union [корпус_клевера,LED_защёлки]\n')
    body += EAR_DIAMOND.format(inside=fmt(BODY_INSET))
    body += SIDE_DIAMOND if kind == 'side' else CENTER_DIAMOND
    text = replace_block(text, '# Локальное гнездо LED и резистора', 'color корпус_клевера', body)
    rep('import file=clover_v14_reference_electronics.stl', 'import file=clover_v15_reference_electronics.stl')
    led_marker = '# Сохраняем исходную сетку резистора;'
    text = replace_block(text, '# Исходный LED без подрезки выводов', led_marker,
                         SIDE_LED_REF if kind == 'side' else CENTER_LED_REF)
    return text


def replace_in_line(text: str, prefix: str, old: str, new: str) -> str:
    """Change exactly one named layout line, never unrelated body geometry."""
    original = v11.line(text, prefix)
    if original.count(old) != 1:
        raise ValueError(f'Unexpected layout line for {prefix!r}: {original}')
    return replace_once(text, original, original.replace(old, new))


def plate_content(assembly: str) -> str:
    text = v14.plate_content(assembly).replace('# V14:', '# V15:', 1)
    # Move just the eight bed-layout translations, not unrelated values in
    # the embedded assembly (e.g. the center LED groove's Z=4.6).
    for direction, _, _, _ in v11.KEYS:
        text = replace_in_line(text, f'на_столе_сердце_{direction} = translate ', ',7.25]', ',5.45]')
        text = replace_in_line(text, f'на_столе_пружина_{direction} = translate ', ',4.6]', ',2.8]')
    return text


def button_content(assembly: str) -> str:
    text = v14.button_content(assembly).replace('# V14:', '# V15:', 1)
    for prefix, old, new in (
        ('граница_пробника = box ', 'at=[0,13.5,-1.7]', 'at=[0,13.5,-3.5]'),
        ('на_столе_фрагмент = translate ', 'offset=[14,-2.5,1.7]', 'offset=[14,-2.5,3.5]'),
        ('на_столе_сердце = translate ', ',7.25]', ',5.45]'),
        ('на_столе_пружина = translate ', ',4.6]', ',2.8]'),
    ):
        text = replace_in_line(text, prefix, old, new)
    return text


def wall_content(assembly: str) -> str:
    lines = v11.start(assembly, '# V15: пробник дуговой перегородки у нижнего сердца.\n')
    lines.extend(('граница_стенки = box size=[23.6,19.2,7.5] at=[0,-13.5,-3.5]',
                  'фрагмент_стенки = intersect [корпус_клевера,граница_стенки]',
                  'на_столе_фрагмент = translate [фрагмент_стенки] offset=[14,27,3.5]',
                  'нижнее_сердце_вверх = rotate [лист_низ] angle=180 axis=z',
                  'нижнее_сердце_печать = rotate [нижнее_сердце_вверх] angle=180 axis=x',
                  f'на_столе_сердце = translate [нижнее_сердце_печать] offset=[44,{11+v11.HEART_Y},5.45]',
                  'нижняя_пружина_вверх = rotate [пружина_низ] angle=180 axis=z',
                  'нижняя_пружина_печать = rotate [нижняя_пружина_вверх] angle=180 axis=x',
                  'на_столе_пружина = translate [нижняя_пружина_печать] offset=[44.33,41,2.8]'))
    return '\n'.join(lines) + '\n'


def led_content(assembly: str, kind: str) -> str:
    lines = v11.start(assembly, '# V15: фрагмент гнезда и условный калибр, без электроники.\n')
    if kind == 'side':
        lines.extend(('граница_LED_теста = box size=[32,13,11.8] at=[0,20,-7.8]',
                      'фрагмент_LED_теста = intersect [корпус_клевера,граница_LED_теста]',
                      'на_столе_LED_фрагмент = translate [фрагмент_LED_теста] offset=[16,-12.5,7.8]'))
    else:
        lines.extend(('граница_LED_теста = box size=[18,18,8.4] at=[0,0,-3.4]',
                      'фрагмент_LED_теста = intersect [корпус_клевера,граница_LED_теста]',
                      'на_столе_LED_фрагмент = translate [фрагмент_LED_теста] offset=[10,10,-0.25]'))
    lines.extend(('# Упрощённый калибр LED Ø5, фланец Ø5,2×2 мм; это не компонент.',
                  'precision tolerance=0.006',
                  'калибр_LED = lathe points=[[0,0],[2.6,0],[2.6,2],[2.5,2],[2.47,2.5],[2.4,4],[2.3,6],[2.1,8],[1.5,9],[0.65,9.4],[0,9.5]]',
                  'precision mode=legacy tolerance=0.06',
                  'на_столе_LED_калибр = translate [калибр_LED] offset=[38,9,0]'))
    return '\n'.join(lines) + '\n'


def outputs() -> dict[Path, str]:
    source = SOURCE.read_bytes()
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError('Pinned V14 assembly changed')
    out = {}
    for kind in ASSEMBLIES:
        assembly = assembly_content(source.decode('utf-8'), kind)
        stem = f'clover_keychain_led_v15_{kind}'
        out[ASSEMBLIES[kind]] = assembly
        out[EXAMPLES/f'{stem}_print_plate.forma'] = plate_content(assembly)
        out[EXAMPLES/f'{stem}_button_test.forma'] = button_content(assembly)
        out[EXAMPLES/f'{stem}_wall_test.forma'] = wall_content(assembly)
        out[EXAMPLES/f'{stem}_led_test.forma'] = led_content(assembly, kind)
        out[EXAMPLES/f'{stem}_slider_test.forma'] = v14.slider_content(assembly).replace('# V14:', '# V15:', 1)
        out[EXAMPLES/f'{stem}_holder_test.forma'] = v14.holder_content(assembly).replace('# V14:', '# V15:', 1)
    out[EXAMPLES/'clover_keychain_led_v15_thread_test.forma'] = v11.thread_content().replace('# V11 ОПЫТНАЯ:', '# V15 ОПЫТНАЯ:', 1)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    source = v14.ELECTRONICS.read_bytes()
    if hashlib.sha256(source).hexdigest() != v14.ELECTRONICS_SHA256:
        raise ValueError('Source electronics STL changed')
    ok = True
    for path, content in {**outputs(), REFERENCE: source}.items():
        expected = content if isinstance(content, bytes) else content.encode('utf-8')
        if args.check:
            good = path.is_file() and path.read_bytes() == expected
            ok &= good
            print(('Up to date: ' if good else 'Out of date: ') + str(path))
        else:
            path.write_bytes(expected)
            print('Wrote', path)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
