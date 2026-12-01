"""Generate an experimental V5 clover with integral LED and holder clips.

V4 is an immutable input. All dimensions for the LED, holder, lid, leads and
wiring are unmeasured nominal illustrations; a physical fit, strength,
electrical safety, repeatable flex or print has NOT been established. No glue
or separate holder crossbar is required by the intended *mock* assembly.

The generated Forma files are self-contained; the Python generator records
how they are derived. The visible photo-traced mark is an approximation, not a
calibrated reconstruction. The paired printed P3 x 0.8 thread is NOT ISO M3.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys

import manifold3d as mf
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from make_clover_led_threaded_prototype import HIDDEN, bezier, fmt, replace_block, replace_once  # noqa: E402
from make_clover_led_inset_clicker_prototype import KEYS, fixed_plate_prefix, polygon  # noqa: E402
from make_clover_led_hidden_clicker_prototype import HEART_Y, thread_content as v3_thread_content  # noqa: E402
from make_clover_led_retained_holder_v4 import ASSEMBLY as V4  # noqa: E402

EXAMPLES = ROOT / "examples"
ASSEMBLY = EXAMPLES / "clover_keychain_led_integrated_clips_v5.forma"
PLATE = EXAMPLES / "clover_keychain_led_integrated_clips_v5_print_plate.forma"
BUTTON = EXAMPLES / "clover_keychain_led_integrated_clips_v5_button_test.forma"
SLIDER_TEST = EXAMPLES / "clover_keychain_led_integrated_clips_v5_slider_test.forma"
LED_TEST = EXAMPLES / "clover_keychain_led_integrated_clips_v5_led_test.forma"
HOLDER_TEST = EXAMPLES / "clover_keychain_led_integrated_clips_v5_holder_test.forma"
THREAD = EXAMPLES / "clover_keychain_led_integrated_clips_v5_thread_test.forma"

INTRO = '''# КЛЕВЕР V5: ВСТРОЕННЫЕ ЛАПКИ LED И ОТСЕКА, СКОШЕННЫЕ ВНУТРЕННИЕ СТЕНКИ.
# НЕПРОВЕРЕННЫЙ ПРОТОТИП, НЕ ГОТОВОЕ ИЗДЕЛИЕ И НЕ ЭЛЕКТРОСХЕМА.
# Сборочная сцена содержит УСЛОВНЫЕ LED, отсек и проводку — НЕ ПЕЧАТАТЬ.
# Отдельные печатные детали и пробники: см. раскладки V5 и инструкцию.
# Настоящие габариты LED, его буртика/выводов, отсека, крышки и проводов неизвестны.
# Посадка, щелчок, усилие, прочность, ресурс и безопасность не подтверждены.
# Крышку держат два собственных печатных винта Р3×0,8, не стандартный M3.
# Инструкция: docs/clover_led_integrated_clips_v5.md

param slider_pos=0 min=-0.6 max=0.6 step=0.6 label="Ползунок: положение (макет)" unit="мм"
param explode=0 min=0 max=14 step=14 label="Разнести крышку и её винты" unit="мм"
param press_top=0 min=0 max=1 step=0.1 label="Нажать верхнее сердце (схема)" unit="мм"
param press_right=0 min=0 max=1 step=0.1 label="Нажать правое сердце (схема)" unit="мм"
param press_bottom=0 min=0 max=1 step=0.1 label="Нажать нижнее сердце (схема)" unit="мм"
param press_left=0 min=0 max=1 step=0.1 label="Нажать левое сердце (схема)" unit="мм"
param thread_gap=0.20 min=0.15 max=0.25 step=0.05 label="Зазор резьбы по радиусу — по пробнику" unit="мм"
preset left slider_pos=-0.6 explode=0 press_top=0 press_right=0 press_bottom=0 press_left=0
preset right slider_pos=0.6 explode=0 press_top=0 press_right=0 press_bottom=0 press_left=0
preset exploded slider_pos=0 explode=14 press_top=0 press_right=0 press_bottom=0 press_left=0
preset heart_demo slider_pos=0 explode=0 press_top=1 press_right=0 press_bottom=0 press_left=0
drive_pos = derive -slider_pos
switch_pos = derive -slider_pos * 5 / 6
lamp_level = derive (slider_pos + 0.6) * 0.65 / 1.2
screw_explode = derive explode * 1.7
'''

# Approximate manually traced features in the user-supplied photograph, in its
# pixel coordinates. A photograph is not a dimensional drawing. The trace is
# deliberately exposed here so it can be revised without an image dependency.
PHOTO_START = [537, 300]
PHOTO_SEGMENTS = [
    ([515, 269], [485, 259], [463, 268]),
    ([423, 272], [398, 293], [402, 330]),
    ([403, 360], [420, 391], [430, 410]),
    ([401, 397], [373, 390], [350, 401]),
    ([303, 412], [296, 446], [306, 478]),
    ([310, 500], [323, 522], [335, 542]),
    ([310, 566], [302, 598], [312, 625]),
    ([322, 665], [348, 686], [378, 685]),
    ([429, 689], [475, 636], [515, 590]),
    ([512, 628], [507, 691], [505, 718]),
    ([504, 724], [509, 727], [516, 723]),
    ([531, 717], [553, 706], [568, 698]),
    ([572, 695], [573, 691], [572, 686]),
    ([571, 650], [569, 612], [565, 590]),
    ([605, 632], [646, 685], [692, 687]),
    ([731, 690], [755, 676], [766, 641]),
    ([779, 610], [765, 568], [737, 540]),
    ([764, 520], [779, 496], [776, 465]),
    ([774, 424], [742, 401], [709, 401]),
    ([683, 399], [658, 408], [636, 418]),
    ([663, 384], [673, 359], [673, 328]),
    ([670, 286], [643, 266], [609, 268]),
    ([578, 263], [556, 274], [537, 300]),
]
PHOTO_SCALE = .03  # an arbitrary display scale, not millimetres measured from the photo


def logo_profile() -> list[list[float]]:
    pts, last = [], PHOTO_START
    for b, c, end in PHOTO_SEGMENTS:
        pts.extend(bezier(last, b, c, end, samples=12)[:-1])
        last = end
    # The lid is viewed from -Z; mirror X in model space so the photographed
    # stalk's handedness is correct when looking at the outside of the lid.
    profile = np.asarray([[(PHOTO_START[0] - x) * PHOTO_SCALE,
                           (500 - y) * PHOTO_SCALE] for x, y in pts])
    signed = np.sum(profile[:, 0] * np.roll(profile[:, 1], -1) -
                    profile[:, 1] * np.roll(profile[:, 0], -1))
    if signed < 0:
        profile = profile[::-1].copy()
    section = mf.CrossSection([profile]).simplify(.008)
    if section.num_contour() != 1 or section.area() < 120:
        raise ValueError("The photo-inspired mark must be one connected silhouette")
    return polygon(section)


def lug_profile() -> list[list[float]]:
    """Six segments per 0.4-mm quadrant; do not rely on adaptive fillet caps."""
    pts = []
    for r, z, start in ((4.6, -5.55, -90), (4.6, -3.15, 0),
                        (2.93, -3.15, 90), (2.93, -5.55, 180)):
        for k in range(7):
            a = math.radians(start + 15 * k)
            pts.append([round(r + .4 * math.cos(a), 6), round(z + .4 * math.sin(a), 6)])
    return pts


def relief_profiles() -> tuple[list, list, list, list]:
    """D-shaped hollow with a 1.2-mm seating ledge and preserved mechanisms.

    Its 32-gon is the actual V4 D cutter's cylinder resolution. 1-mm rounded
    keepouts are conservative XY projections of the four V4 button mechanisms.
    Tests compare the resulting relief against the actual original cutters,
    shelves, ridge and cap pockets, so an unnoticed geometry change fails.
    """
    straight = mf.CrossSection.square([23.6, 19.8], center=True).translate([0, 3.25])
    rounded = mf.CrossSection.circle(11.8, 32).translate([0, -6.65])
    inner = (straight + rounded).offset(-1.2, mf.JoinType.Round, 2, 48).simplify(.004)
    top = inner.offset(-1.8, mf.JoinType.Round, 2, 48).simplify(.004)
    # x/y size and centre of projected actual button cavities, ledges and ridge.
    spec = [
        (12.6, 2.5, 1.25, 15.55), (3.9, 3.6, -4.45, 15.6),
        (1.0, .9, -3.9, 17.0), (2, 2, -5.2, 18.7),
        (2.6, 1.8, -5.2, 18.7), (2, 2, 5.2, 18.7),
        (2.6, 1.8, 5.2, 18.7), (1.4, 1.2, 3.1, 19.05),
        (2, 1.2, -5.4, 13.9), (2, 1.2, -5.4, 17.3),
        (2, .55, -5.4, 13.575), (2, .55, -5.4, 17.625),
        (.53, 1.1, 2.615, 19.05),
    ]
    mask = mf.CrossSection()
    for w, h, x, y in spec:
        mask += mf.CrossSection.square([w, h], center=True).translate([x, y]).offset(
            1.05, mf.JoinType.Round, 2, 24)
    led_mask = mf.CrossSection.circle(5.4, 64)
    return polygon(inner), polygon(top), polygon(mask.simplify(.003)), polygon(led_mask)


def body_block(old_difference: str) -> str:
    inner, top, keepout, led_mask = relief_profiles()
    draft = old_difference.replace("корпус_без_стоек", "корпус_пазы", 1)
    draft = replace_once(draft, ",планка_карман]",
                         ",облегчение_без_защиты,пазы_LED,пазы_отсека]")
    return f'''# V5: снимаем большую внутреннюю массу, но оставляем посадочный бортик 1,2 мм,
# центральное кольцо и запас вокруг механик кнопок. Скос выборки ~1,8×1,8 мм.
# Это не гарантия минимальной стенки, прочности или достаточности поддержек.
облегчение_прямое = extrude profile={fmt(inner)} height=4.4
облегчение_прямое = translate [облегчение_прямое] offset=[0,0,-4.1]
фаска_низ = extrude profile={fmt(inner)} height=0.02
фаска_низ = translate [фаска_низ] offset=[0,0,0.28]
фаска_верх = extrude profile={fmt(top)} height=0.02
фаска_верх = translate [фаска_верх] offset=[0,0,2.1]
облегчение_скос = hull objects=[фаска_низ,фаска_верх]
облегчение_сырец = union [облегчение_прямое,облегчение_скос]
защита_кнопки_мест = extrude profile={fmt(keepout)} height=8
защита_кнопки_мест = translate [защита_кнопки_мест] offset=[0,0,-4.2]
защита_кнопки_верх = rotate [защита_кнопки_мест] angle=0 axis=z
защита_кнопки_право = rotate [защита_кнопки_мест] angle=-90 axis=z
защита_кнопки_низ = rotate [защита_кнопки_мест] angle=180 axis=z
защита_кнопки_лево = rotate [защита_кнопки_мест] angle=90 axis=z
защита_LED_заг = extrude profile={fmt(led_mask)} height=8
защита_LED = translate [защита_LED_заг] offset=[0,0,-4.2]
защита_узлов = union [защита_кнопки_верх,защита_кнопки_право,защита_кнопки_низ,защита_кнопки_лево,защита_LED]
облегчение_без_защиты = difference [облегчение_сырец,защита_узлов]

# Две встроенные консольные лапки LED. Ввод линзой вперёд с открытого тыла,
# буртик захватывается за скосами. Прорези открыты; не клеить. Упругость,
# печать и безопасное извлечение не проверены. Реальный буртик нужно измерить.
# При штатной ориентации печати консоль растёт от переднего кольца к тылу;
# свободные стороны отделены открытым пазом, а не тонкой горизонтальной щелью.
# Это по-прежнему экспериментальная пружина, а не гарантия печати или ресурса.
паз_LED_п = box size=[2.35,3.2,6.8] at=[3.675,0,-4.2]
пазы_LED = mirror [паз_LED_п] plane=x
балка_LED_п = box size=[0.8,1.6,4.45] at=[3.65,0,-1.05]
зуб_LED_п_проф = extrude profile=[[2.84,-0.25],[2.84,-0.45],[3.25,-1.05],[4.05,-1.05],[4.05,-0.25]] height=1.2
зуб_LED_п_поворот = rotate [зуб_LED_п_проф] angle=90 axis=x
зуб_LED_п = translate [зуб_LED_п_поворот] offset=[0,0.6,0]
лапка_LED_п = union [балка_LED_п,зуб_LED_п]
лапка_LED_л = mirror [лапка_LED_п] plane=x keep=false

# Встроенные консоли держат условный отсек без планки и без двух её винтов.
# Боковые опоры задают в CAD зазор 0,05 мм с каждой стороны к макету шириной
# 23 мм; это не доказанный прижим или совместимость реального держателя.
# Эти консоли также растут вдоль Z в ориентации корпуса на столе.
паз_отсека_п = box size=[2.57,3.1,6] at=[12.365,8.15,-11.4]
пазы_отсека = mirror [паз_отсека_п] plane=x
балка_отсека_п = box size=[0.9,1.5,6.3] at=[12.2,8.15,-11.1]
зуб_отсека_п_проф = extrude profile=[[11.65,-11.1],[12.65,-11.1],[12.65,-10.2],[11.28,-10.2],[11.28,-10.55]] height=1.5
зуб_отсека_п_поворот = rotate [зуб_отсека_п_проф] angle=90 axis=x
зуб_отсека_п = translate [зуб_отсека_п_поворот] offset=[0,8.9,0]
лапка_отсека_п = union [балка_отсека_п,зуб_отсека_п]
лапка_отсека_л = mirror [лапка_отсека_п] plane=x keep=false
боковая_опора_п = box size=[0.95,2,5.1] at=[12.025,11,-9.45]
боковая_опора_л = mirror [боковая_опора_п] plane=x keep=false
{draft}
корпус_черновик = union [корпус_пазы,лапка_LED_п,лапка_LED_л,лапка_отсека_п,лапка_отсека_л,боковая_опора_п,боковая_опора_л]'''


def lug_block() -> str:
    return f'''# Более гладкое ушко: фактически 80 сегментов окружности при локальном
# допуске 0,004 мм, а не лишь запись segments=96, ограниченная движком.
# Четыре радиусные кромки R0,4 заданы явными шестисегментными дугами.
# Вершинный радиус отверстия 2,53 мм; проход и прочность проверить печатью.
precision tolerance=0.004
кольцо_ушка_мест = lathe points={fmt(lug_profile())}
precision mode=legacy tolerance=0.06
кольцо_ушка = translate [кольцо_ушка_мест] offset=[0,25,0]
мостик_ушка = box size=[5.4,4.8,3.2] at=[0,19.9,-5.95] round=0.35 detail=3
ушко = union [кольцо_ушка,мостик_ушка]'''


def logo_block() -> str:
    return f'''# Углубление 0,60 мм: единый трёхлистный силуэт со стеблем, вручную
# приближённый по фото пользователя. Перспектива и реальный размер неизвестны.
# На фото верхний лист, две боковые выемки и отдельный длинный стебель.
клеймо_профиль = extrude profile={fmt(logo_profile())} height=0.61
клеймо = translate [клеймо_профиль] offset=[0,0,-12.81]'''


def assembly_content(old: str) -> str:
    text = INTRO + old[old.index("# ----------------- КОНТУР"):]
    text = replace_once(text, "D_прямой = box size=[23.6,19.8,7.5]",
                        "D_прямой = box size=[23.6,19.8,7.35]")
    text = replace_once(text, "D_круг = cylinder radius=11.8 height=7.5",
                        "D_круг = cylinder radius=11.8 height=7.35")
    text = replace_once(text,
        "LED_сквозное = cylinder radius=2.65 height=8.4 segments=96 at=[0,0,-4.1]\n"
        "LED_буртик_вырез = cylinder radius=3.25 height=4.9 segments=96 at=[0,0,-4.1]",
        "# Локальная точность отверстия, затем возврат общего допуска.\n"
        "precision tolerance=0.006\n"
        "LED_сквозное = cylinder radius=2.65 height=8.4 at=[0,0,-4.1]\n"
        "LED_буртик_вырез = cylinder radius=3.25 height=4.9 at=[0,0,-4.1]\n"
        "precision mode=legacy tolerance=0.06")
    old_difference = next(line for line in text.splitlines() if line.startswith("корпус_без_стоек = difference "))
    text = replace_block(text, "# ОТСЕК НЕ ПРИКЛЕЕН", "# Ушко:", body_block(old_difference))
    text = replace_block(text, "# Ушко:", "корпус_клевера = union", lug_block())
    text = replace_block(text, "# Изнутри крышки неглубокая", "стрелка_лев_контур = contour2d", logo_block())
    old_lid = next(line for line in text.splitlines() if line.startswith("крышка_пластина = difference "))
    text = replace_once(text, old_lid, old_lid.replace(",углуб_планки]", "]"))
    text = replace_block(text, "# --------- СЪЁМНАЯ ПЛАНКА", "# ----------------------- Условная электроника", "")
    text = replace_once(text,
        "# Макет 31×23×6: смещён к ушку и углублён для независимой планки.\n"
        "# Только номинальная геометрия; настоящий держатель не измерен.",
        "# Макет 31×23×6: смещён к ушку и удерживается встроенными лапками.\n"
        "# Только номинальная геометрия; настоящий держатель не измерен.")
    text = replace_once(text,
        "# Крышка НЕ удерживает отсек: удержание задумано отдельной планкой и двумя винтами.",
        "# Крышка НЕ удерживает отсек: в макете он удерживается встроенными лапками корпуса.")
    # More realistic round nominal LED for the insertion geometry and preview.
    text = replace_once(text,
        "LED_стержень = cylinder radius=2.5 height=6.3 segments=64 at=[0,0,0.75]",
        "precision tolerance=0.006\nLED_стержень = cylinder radius=2.5 height=6.3 at=[0,0,0.75]")
    text = replace_once(text, "LED_шар = sphere radius=2.5 segments=64 at=[0,0,7]",
                        "LED_шар = sphere radius=2.5 at=[0,0,7]")
    text = replace_once(text,
        "LED_фланец = cylinder radius=3 height=1 segments=64 at=[0,0,-0.2]",
        "LED_фланец = cylinder radius=3 height=1 at=[0,0,-0.2]")
    line = "color макет_LED #58e968 material=plastic rough=0.18 emissive=#39d950 emissive_strength=lamp_level"
    text = replace_once(text, line, line + "\nprecision mode=legacy tolerance=0.06")
    return text


def hidden_originals() -> list[str]:
    out = [f"hide {name}" for name in (*HIDDEN, "корпус_клевера", "крышка_клевера", "ползунок",
                                      "винт_левый", "винт_правый")]
    for direction, _, _, _ in KEYS:
        out.extend((f"hide лист_{direction}", f"hide пружина_{direction}"))
    return out


def _start(assembly: str, header: str) -> list[str]:
    return [header + fixed_plate_prefix(assembly), "# ---------------- РАЗДЕЛЬНЫЕ ДЕТАЛИ -----------------------",
            *hidden_originals()]


def plate_content(assembly: str) -> str:
    lines = _start(assembly, '''# V5: 13 РАЗДЕЛЬНЫХ ДЕТАЛЕЙ, БЕЗ ЭЛЕКТРОНИКИ И БЕЗ ПЛАНКИ.
# Сначала пробники; корпус и сердца лицом вниз, крышка клеймом вверх.
# Просмотрите каждый слой, а также доступность и удаление поддержек.
''')
    lines.extend(("на_столе_корпус = rotate [корпус_клевера] angle=180 axis=x",
                  "на_столе_корпус = translate [на_столе_корпус] offset=[27,33,4.2]",
                  "крышка_печать_поворот = rotate [крышка_клевера] angle=180 axis=x",
                  "на_столе_крышка = translate [крышка_печать_поворот] offset=[78,32,-11.3]",
                  "на_столе_ползунок = translate [ползунок] offset=[75,44.2,14.1]",
                  "на_столе_винт1 = translate [винт_левый] offset=[105.6,58,12.8]",
                  "на_столе_винт2 = translate [винт_правый] offset=[79.4,58,12.8]"))
    for (direction, _, _, color), (x, y) in zip(KEYS, ((110, 14), (130, 14), (110, 35), (130, 35))):
        lines.extend((f"печать_сердце_{direction}_низ = rotate [сердце_мест] angle=180 axis=x",
                      f"на_столе_сердце_{direction} = translate [печать_сердце_{direction}_низ] offset=[{x},{y+HEART_Y},5.35]",
                      f"color на_столе_сердце_{direction} {color} rough=0.58"))
    for (direction, _, _, _), (x, y) in zip(KEYS, ((110, 55), (130, 55), (110, 63), (130, 63))):
        lines.extend((f"печать_пружина_{direction}_низ = rotate [пружина_{direction}_мест] angle=180 axis=x",
                      f"на_столе_пружина_{direction} = translate [печать_пружина_{direction}_низ] offset=[{x+0.33},{y+15.6},3.0]",
                      f"color на_столе_пружина_{direction} #a9c6b0 rough=0.65"))
    return "\n".join(lines) + "\n"


def button_content(assembly: str) -> str:
    lines = _start(assembly, '''# V5: ОДНА КНОПКА — ТОЧНЫЙ ФРАГМЕНТ КОРПУСА, СЕРДЦЕ И ПРУЖИНА.
# Проверить печать, удаление опор, установку и возврат. Не готовое изделие.
''')
    lines.extend(("граница_пробника = box size=[23.6,19.2,7.5] at=[0,13.5,-3.3]",
                  "фрагмент_пробника = intersect [корпус_клевера,граница_пробника]",
                  "фрагмент_пробника_низ = rotate [фрагмент_пробника] angle=180 axis=x",
                  "на_столе_фрагмент = translate [фрагмент_пробника_низ] offset=[14,27,4.2]",
                  "сердце_пробник_низ = rotate [лист_верх] angle=180 axis=x",
                  f"на_столе_сердце = translate [сердце_пробник_низ] offset=[42,{14+HEART_Y},5.35]",
                  "пружина_пробник_низ = rotate [пружина_верх] angle=180 axis=x",
                  "на_столе_пружина = translate [пружина_пробник_низ] offset=[42.33,45.6,3.0]"))
    return "\n".join(lines) + "\n"


def slider_content(assembly: str) -> str:
    lines = _start(assembly, '''# V5: ПРОБНИК ПОЛЗУНКА — ФРАГМЕНТ КРЫШКИ И ОТДЕЛЬНЫЙ ПОЛЗУНОК.
# Ввод со стороны дорожки; упругость, посадка и ресурс не подтверждены.
''')
    lines.extend(("граница_щели = box size=[20,8,2.4] at=[0,15.4,-13]",
                  "фрагмент_щели = intersect [крышка_клевера,граница_щели]",
                  "фрагмент_щели_перев = rotate [фрагмент_щели] angle=180 axis=x",
                  "на_столе_фрагмент_щели = translate [фрагмент_щели_перев] offset=[12,21.4,-11.3]",
                  "на_столе_пробный_ползунок = translate [ползунок] offset=[34,-9.4,14.1]"))
    return "\n".join(lines) + "\n"


def led_content(assembly: str) -> str:
    lines = _start(assembly, '''# V5: ТОЧНЫЙ ФРАГМЕНТ КОРПУСА LED И ПЕЧАТНЫЙ УСЛОВНЫЙ КАЛИБР.
# Калибр Ø5 / буртик Ø6 × 1 мм НЕ ЯВЛЯЕТСЯ LED; реальные размеры неизвестны.
# Проверять защёлки только на обесточенных деталях; настоящая посадка не доказана.
''')
    lines.extend(("граница_LED_теста = box size=[14,14,8.3] at=[0,0,-4.1]",
                  "фрагмент_LED_теста = intersect [корпус_клевера,граница_LED_теста]",
                  "фрагмент_LED_низ = rotate [фрагмент_LED_теста] angle=180 axis=x",
                  "на_столе_LED_фрагмент = translate [фрагмент_LED_низ] offset=[9,9,4.2]",
                  "precision tolerance=0.006",
                  "калибр_LED_фланец = cylinder radius=3 height=1 at=[0,0,0]",
                  "калибр_LED_линза = cylinder radius=2.5 height=6.3 at=[0,0,0.95]",
                  "precision mode=legacy tolerance=0.06",
                  "калибр_LED = union [калибр_LED_фланец,калибр_LED_линза]",
                  "на_столе_LED_калибр = translate [калибр_LED] offset=[24,9,0]"))
    return "\n".join(lines) + "\n"


def holder_content(assembly: str) -> str:
    lines = _start(assembly, '''# V5: ФРАГМЕНТ КОРПУСА СО ВСТРОЕННЫМИ ЛАПКАМИ И УСЛОВНЫЙ БРУСОК.
# Брусок имитирует только участок отсека шириной 23 мм, НЕ батарейный держатель.
# Сначала проверить печать, ввод и снятие без крышки, батарейки и электроники.
''')
    lines.extend(("граница_отсека = box size=[39,14.5,17.1] at=[0,9.25,-12.9]",
                  "фрагмент_отсека = intersect [корпус_клевера,граница_отсека]",
                  "фрагмент_отсека_низ = rotate [фрагмент_отсека] angle=180 axis=x",
                  "на_столе_фрагмент_отсека = translate [фрагмент_отсека_низ] offset=[22,20,4.2]",
                  "имитация_отсека = box size=[23,2.6,6] at=[0,8.2,-10.15]",
                  "на_столе_имитация = translate [имитация_отсека] offset=[22,37,10.15]"))
    return "\n".join(lines) + "\n"


def thread_content() -> str:
    return v3_thread_content().replace("# V3:", "# V5:", 1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="compare, do not rewrite generated V5 files")
    args = ap.parse_args()
    assembly = assembly_content(V4.read_text(encoding="utf-8"))
    outputs = {ASSEMBLY: assembly, PLATE: plate_content(assembly), BUTTON: button_content(assembly),
               SLIDER_TEST: slider_content(assembly), LED_TEST: led_content(assembly),
               HOLDER_TEST: holder_content(assembly), THREAD: thread_content()}
    ok = True
    for path, content in outputs.items():
        if args.check:
            same = path.exists() and path.read_text(encoding="utf-8") == content
            print(f"{'Up to date' if same else 'Out of date'}: {path}")
            ok &= same
        else:
            path.write_text(content, encoding="utf-8")
            print(f"Wrote {path}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
