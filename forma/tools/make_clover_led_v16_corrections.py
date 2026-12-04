"""Generate two editable, *unprinted* corrections without changing V12/V15.

SIDE starts from the published V15 side scene. CENTER starts from the published
V12 center scene, not V15 center; only the lug and its body engraving change.
The LED/solder/insulation/snap and support-removal checks remain physical work.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import make_clover_led_v11_slim as v11
import make_clover_led_v12_centered as v12
import make_clover_led_v14_side as v14
import make_clover_led_v15_dual as v15
from clover_v15_profiles import BODY_INSET
from make_clover_led_threaded_prototype import fmt, replace_block, replace_once

EXAMPLES = ROOT / 'examples'
SIDE_SOURCE = EXAMPLES / 'clover_keychain_led_v15_side.forma'
CENTER_SOURCE = EXAMPLES / 'clover_keychain_led_v12_centered.forma'
SIDE_SOURCE_SHA256 = '9ffea3788600e1aceafc8318ed3fc0a9df326f3b1559e5d60fcfe54cea942cf1'
CENTER_SOURCE_SHA256 = 'a6016834484bc2d85650ec7b06f8d97cd00d80b8c674df23e2a88a5046583fa1'
ASSEMBLIES = {kind: EXAMPLES / f'clover_keychain_led_v16_{kind}.forma'
              for kind in ('side', 'center')}

SIDE_INTRO = '''# КЛЕВЕР V16 SIDE — НЕПЕЧАТАННАЯ КОРРЕКЦИЯ V15 SIDE.
# LED ставится из открытого отсека до монтажа верхнего сердца и отсека.
# Проход LED СООБЩАЕТСЯ с карманом верхнего сердца: он НЕ является
# электрической изоляцией. Резистор показан целым, соединения не спроектированы.
# Застёжки и их упругий изгиб, монтаж, пайка и поддержка НЕ испытаны.
# Сначала пробники без батарейки. Отсек, выключатель и LED требуют реальных замеров.
# Сборочную сцену целиком НЕ печатать. CLI: STL рядом; GUI: STL в imports.
# Печатная резьба P3×0,8 — не ISO M3. См. docs/clover_v16_corrections.md.

'''

CENTER_INTRO = '''# КЛЕВЕР V16 CENTER: ОСНОВА — ИМЕННО V12 CENTERED, НЕ V15 CENTER.
# Изменены только положение и локальная подрезка ушка и ромб на его основании.
# По X кольцо V12 уже было по центру; теперь оно также по середине толщины.
# Все остальные геометрические объекты и электронная компоновка — V12.
# Детали не напечатаны; соединения, защёлки и электрика не испытаны.
# См. docs/clover_v16_corrections.md и исходные предупреждения V12 ниже.

'''

SIDE_SOCKET = '''# Горизонтальный LED +Y, ось Z=-1,9 по середине 11,8-мм тела.
# Разъём доступен из открытого отсека, до установки отсека и верхнего сердца.
# Цилиндрический вход Ø5,6 мм начинается ВНУТРИ отсека (Y=6) и
# доходит до упора фланца на Y=22,8. Проход совмещается с карманом сердца:
# сам по себе он не отделяет и не изолирует проводку от подвижных деталей.
precision tolerance=0.006
LED_буртик_заг = cylinder radius=5.1 height=5.5 at=[0,0,0]
LED_буртик_поворот = rotate [LED_буртик_заг] angle=-90 axis=x
LED_буртик = translate [LED_буртик_поворот] offset=[0,19.15,-1.9]
LED_крепление = difference [LED_буртик,D_вырез,камера,рез_кнопка_верх,гнездо_крышки,раструб_гнезда]
LED_камера_цил = cylinder radius=2.8 height=16.85 at=[0,0,0]
LED_камера_пов = rotate [LED_камера_цил] angle=-90 axis=x
LED_камера = translate [LED_камера_пов] offset=[0,6,-1.9]
# Выход Ø5,1 мм для условной линзы Ø5,0; фланец Ø5,2 упирается в уступ.
# Зазор очень мал для FDM, примерка реальной детали обязательна.
LED_выход_цил = cylinder radius=2.55 height=1.9 at=[0,0,0]
LED_выход_пов = rotate [LED_выход_цил] angle=-90 axis=x
LED_выход = translate [LED_выход_пов] offset=[0,22.8,-1.9]
LED_труба_проф = cylinder radius=2.85 height=14.8 at=[0,0,0]
LED_труба_пов = rotate [LED_труба_проф] angle=-90 axis=x
LED_труба_сырец = translate [LED_труба_пов] offset=[0,6.0,-1.9]
LED_оболочки = difference [LED_труба_сырец,рез_кнопка_верх]
LED_канал = union [LED_камера,LED_выход]
# Пара внутренних гибких лапок развёрнута по толщине корпуса. Зуб имеет
# наклон со стороны внутреннего ввода; после посадки он позади фланца.
# Проверка жёстких тел показывает необходимость изгиба, но не доказывает его.
LED_паз_бок_п = box size=[0.55,2.4,2.0] at=[3.65,20.0,-2.9]
LED_паз_верх_п = box size=[1.25,2.4,0.35] at=[3.05,20.0,-1.3]
LED_паз_низ_п = box size=[1.25,2.4,0.35] at=[3.05,20.0,-2.85]
LED_паз_п = union [LED_паз_бок_п,LED_паз_верх_п,LED_паз_низ_п]
LED_паз_л = mirror [LED_паз_п] plane=x keep=false
LED_пазы = union [LED_паз_п,LED_паз_л]
LED_плечо_п = box size=[0.7,2.6,1.2] at=[3.05,20.2,-2.5]
LED_зуб_проф = extrude profile=[[2.90,18.8],[2.4,19.45],[2.4,19.70],[2.90,19.75],[3.25,19.75],[3.25,18.8]] height=1.2
LED_зуб_п = translate [LED_зуб_проф] offset=[0,0,-2.5]
LED_лапка_п = union [LED_плечо_п,LED_зуб_п]
LED_лапка_л = mirror [LED_лапка_п] plane=x keep=false
LED_защёлки = union [LED_лапка_п,LED_лапка_л]
LED_пазы_0 = translate [LED_пазы] offset=[0,0,1.9]
LED_пазы_1 = rotate [LED_пазы_0] angle=90 axis=y
LED_пазы = translate [LED_пазы_1] offset=[0,0,-1.9]
LED_защёлки_0 = translate [LED_защёлки] offset=[0,0,1.9]
LED_защёлки_1 = rotate [LED_защёлки_0] angle=90 axis=y
LED_защёлки = translate [LED_защёлки_1] offset=[0,0,-1.9]
precision mode=legacy tolerance=0.06
'''

CENTER_DIAMOND = '''# Ромб 17,0×10,8 мм на торце КОРПУСА вокруг основания ушка.
# По контуру корпуса задан отступ внутрь на 0,4 мм. Само ушко не режется.
контур_внутрь_04_проф = extrude profile={inside} height=11.42
контур_внутрь_04 = translate [контур_внутрь_04_проф] offset=[0,0,-7.51]
торец_граница = box size=[60,60,11.42] at=[0,0,-7.51]
торец_полоса_04 = difference [торец_граница,контур_внутрь_04]
ромб_ушка_проф = extrude profile=[[-8.5,0],[0,-5.4],[8.5,0],[0,5.4]] holes=[[[-7.8,0],[0,-4.8],[7.8,0],[0,4.8]]] height=15
ромб_ушка_пов = rotate [ромб_ушка_проф] angle=-90 axis=x
ромб_ушка_маска = translate [ромб_ушка_пов] offset=[0,15,-1.8]
ромб_ушка = intersect [торец_полоса_04,ромб_ушка_маска]
корпус_клевера = difference [корпус_клевера,ромб_ушка]
'''


def checked_text(path: Path, digest: str) -> str:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'Pinned source changed: {path}')
    return data.decode('utf-8')


def side_content(source: str) -> str:
    text = SIDE_INTRO + source[source.index('param slider_pos='):]
    text = replace_block(text, '# Горизонтальный LED +Y;',
                         'корпус_клевера = union [корпус_черновик,ушко,LED_крепление',
                         SIDE_SOCKET + '\n')
    changes = (
        ('# Электронный карман и питание как в V14. В месте соседства с верхним\n'
         '# сердцем восстановлена ограждающая стенка, не скрытая щель.\n'
         'карман_резистора_у_LED = box size=[7.6,2.2,2.6] at=[5.5,16.6,-5.1]',
         '# Удлинённый карман резистора 18,4×2,4×3,0 мм и узкий вход дальнего\n'
         '# вывода из отсека. Места для пайки и изоляции нужно проверять отдельно.\n'
         'карман_резистора_у_LED = box size=[18.4,2.4,3.0] at=[2.9,16.5,-5.2]\n'
         'ввод_резистора = box size=[1.4,5.5,1.4] at=[11.0,14.1,-4.5]'),
        ('ограда_резистора_заг = box size=[8.8,3.4,3.8] at=[5.5,16.6,-5.7]',
         'ограда_резистора_заг = box size=[19.6,3.25,4.2] at=[2.9,16.5,-5.8]'),
        ('карман_резистора_у_LED,канал_питания,LED_канал,LED_пазы]',
         'карман_резистора_у_LED,ввод_резистора,канал_питания,LED_канал,LED_пазы]'),
        ('корпус_клевера = union [корпус_клевера,LED_защёлки]',
         'корпус_клевера = union [корпус_клевера,LED_защёлки]\n'
         '# Локальная очистка микрокромки на стыке кармана верхнего сердца\n'
         '# и буртика: не отменяет проверки печати или хода сердца.\n'
         'LED_очистка_перехода = box size=[0.4,1.0,1.4] at=[1.05,19.5,2.7]\n'
         'корпус_клевера = difference [корпус_клевера,LED_очистка_перехода]'),
        ('клеймо = translate [клеймо_профиль] offset=[0,0,-7.71]',
         '# Поворот клейма на 180° В ПЛОСКОСТИ крышки, глубина не меняется.\n'
         'клеймо_поворот = rotate [клеймо_профиль] angle=180 axis=z\n'
         'клеймо = translate [клеймо_поворот] offset=[0,0,-7.71]'),
        ('# Сохраняем исходную сетку резистора; показаны укороченные выводы для примера.',
         '# Исходная сетка резистора показана целиком с прямыми выводами;\n'
         '# электросхема, места пайки и изоляция НЕ определены.'),
        ('макет_резистора_целый = translate [резистор_пов] offset=[5.5,16.6,-3.8]',
         'макет_резистора_целый = translate [резистор_пов] offset=[3.3,16.5,-3.8]'),
        ('граница_выводов_резистора = box size=[7.9,4,4] at=[5.85,16.6,-5.8]\n'
         'макет_резистора = intersect [макет_резистора_целый,граница_выводов_резистора]',
         'макет_резистора = translate [макет_резистора_целый] offset=[0,0,0]'),
        ('# Две короткие прямые условные жилы ВНУТРИ отсека.',
         '# Старые условные жилы V15 сохранены СКРЫТЫМИ и не являются схемой.\n'
         '# Две короткие прямые условные жилы ВНУТРИ отсека.'),
    )
    for a, b in changes:
        text = replace_once(text, a, b)
    return text


def center_content(source: str) -> str:
    # Keep the entire V12 source, including its original limitations and STL.
    text = CENTER_INTRO + source
    for a, b in (
        ('кольцо_ушка = translate [кольцо_ушка_мест] offset=[0,25,0]',
         'кольцо_ушка = translate [кольцо_ушка_мест] offset=[0,25,2.55]'),
        ('мостик_ушка = box size=[5.4,4.8,3.2] at=[0,19.9,-5.95] round=0.35 detail=3',
         'мостик_ушка = box size=[5.4,4.8,3.2] at=[0,19.9,-3.4] round=0.35 detail=3'),
        ('ушко = union [кольцо_ушка,мостик_ушка]',
         '# Подрезается только ушко: не перекрывать старый канал и ход сердца.\n'
         'ушко_сырец = union [кольцо_ушка,мостик_ушка]\n'
         'ушко = difference [ушко_сырец,рез_кнопка_верх,лицевой_канал]'),
        ('color корпус_клевера #185b3a rough=0.58',
         CENTER_DIAMOND.format(inside=fmt(BODY_INSET)) + 'color корпус_клевера #185b3a rough=0.58'),
    ):
        text = replace_once(text, a, b)
    return text


def side_led_resistor_coupon(assembly: str) -> str:
    lines = v11.start(assembly, '# V16 SIDE: доступный изнутри LED и карман резистора; калибры не электроника.\n')
    lines.extend((
        'граница_LED_теста = box size=[32,15.5,11.8] at=[0,19,-7.8]',
        'фрагмент_LED_теста = intersect [корпус_клевера,граница_LED_теста]',
        'на_столе_LED_фрагмент = translate [фрагмент_LED_теста] offset=[16,-11.25,7.8]',
        '# Условный печатный калибр: линза Ø5, фланец Ø5,2×2 мм; ножек нет.',
        'precision tolerance=0.006',
        'калибр_LED = lathe points=[[0,0],[2.6,0],[2.6,2],[2.5,2],[2.47,2.5],[2.4,4],[2.3,6],[2.1,8],[1.5,9],[0.65,9.4],[0,9.5]]',
        'precision mode=legacy tolerance=0.06',
        'на_столе_LED_калибр = translate [калибр_LED] offset=[38,8,0]',
        '# Грубый печатный калибр резистора с прямыми концами: не компонент.',
        'калибр_резистор_тело = box size=[6,2,2] at=[0,0,0]',
        'калибр_резистор_выводы = box size=[16,0.7,0.7] at=[0,0,0.65]',
        'калибр_резистора = union [калибр_резистор_тело,калибр_резистор_выводы]',
        'на_столе_резистор_калибр = translate [калибр_резистора] offset=[45,20,0]',
    ))
    return '\n'.join(lines) + '\n'


def center_ear_coupon(assembly: str) -> str:
    lines = v11.start(assembly, '# V16 CENTER: фрагмент точно центрированного ушка и ромба на V12.\n')
    lines.extend((
        'граница_ушка_теста = box size=[20,14,12] at=[0,23,-7.8]',
        'фрагмент_ушка = intersect [корпус_клевера,граница_ушка_теста]',
        'на_столе_ушко = translate [фрагмент_ушка] offset=[10,-16,7.8]',
    ))
    return '\n'.join(lines) + '\n'


def outputs() -> dict[Path, str]:
    side = side_content(checked_text(SIDE_SOURCE, SIDE_SOURCE_SHA256))
    center = center_content(checked_text(CENTER_SOURCE, CENTER_SOURCE_SHA256))
    side_plate = v15.plate_content(side).replace('# V15:', '# V16 SIDE:', 1)
    center_plate = v11.plate_content(center).replace('# V11:', '# V16 CENTER:', 1)
    center_plate = replace_once(center_plate, 'offset=[75,44.2,9.12]', 'offset=[75,44.2,9.25]')
    def path(kind: str, suffix: str) -> Path:
        return EXAMPLES / f'clover_keychain_led_v16_{kind}_{suffix}.forma'
    return {
        ASSEMBLIES['side']: side,
        path('side', 'print_plate'): side_plate,
        path('side', 'button_test'): v15.button_content(side).replace('# V15:', '# V16 SIDE:', 1),
        path('side', 'wall_test'): v15.wall_content(side).replace('# V15:', '# V16 SIDE:', 1),
        path('side', 'led_resistor_test'): side_led_resistor_coupon(side),
        path('side', 'slider_test'): v14.slider_content(side).replace('# V14:', '# V16 SIDE:', 1),
        path('side', 'holder_test'): v14.holder_content(side).replace('# V14:', '# V16 SIDE:', 1),
        ASSEMBLIES['center']: center,
        path('center', 'print_plate'): center_plate,
        path('center', 'ear_test'): center_ear_coupon(center),
        path('center', 'button_test'): v11.button_content(center).replace('# V11:', '# V16 CENTER:', 1),
        path('center', 'led_test'): v11.led_content(center).replace('# V11:', '# V16 CENTER:', 1),
        path('center', 'slider_test'): v12.slider_content(center).replace('# V12:', '# V16 CENTER:', 1),
        path('center', 'holder_test'): v11.holder_content(center).replace('# V11:', '# V16 CENTER:', 1),
        path('center', 'resistor_test'): v12.resistor_content(center).replace('# V12:', '# V16 CENTER:', 1),
        EXAMPLES / 'clover_keychain_led_v16_thread_test.forma':
            v11.thread_content().replace('# V11 ОПЫТНАЯ:', '# V16 ОПЫТНАЯ:', 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='check rather than rewrite generated scenes')
    args = ap.parse_args()
    good = True
    for path, text in outputs().items():
        if args.check:
            same = path.is_file() and path.read_text(encoding='utf-8') == text
            good &= same
            print(('Up to date: ' if same else 'Out of date: ') + str(path), flush=True)
        else:
            path.write_text(text, encoding='utf-8')
            print('Wrote', path, flush=True)
    return 0 if good else 1


if __name__ == '__main__':
    raise SystemExit(main())
