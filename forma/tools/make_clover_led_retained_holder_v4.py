"""Generate the separate V4 clover, print plate and assembly fit coupons.

V3 is an immutable input. This is an unprinted experimental mechanism, not a
finished product. The battery holder and its switch/wires remain unmeasured
mock-ups. A screwed crossbar retains the MOCK holder without relying on the
lid. Snap deflection is only a geometric illustration, not an elastic or
fatigue calculation. The matched P3 x 0.8 screws are not ISO M3.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys

import manifold3d as mf
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from make_clover_led_inset_clicker_prototype import (  # noqa: E402
    KEYS, MARKER, fixed_plate_prefix, polygon,
)
from make_clover_led_threaded_prototype import (  # noqa: E402
    HIDDEN, bezier, fmt, point, replace_block, replace_once,
)
from make_clover_led_hidden_clicker_prototype import (  # noqa: E402
    ASSEMBLY as V3, HEART_Y, ellipse_profile, heart_profiles, thread_profile,
    thread_content as v3_thread_content,
)

EXAMPLES = ROOT / "examples"
ASSEMBLY = EXAMPLES / "clover_keychain_led_retained_holder_v4.forma"
PLATE = EXAMPLES / "clover_keychain_led_retained_holder_v4_print_plate.forma"
BUTTON = EXAMPLES / "clover_keychain_led_retained_holder_v4_button_test.forma"
SLIDER_TEST = EXAMPLES / "clover_keychain_led_retained_holder_v4_slider_test.forma"
HOLDER_TEST = EXAMPLES / "clover_keychain_led_retained_holder_v4_holder_test.forma"
THREAD = EXAMPLES / "clover_keychain_led_retained_holder_v4_thread_test.forma"

OUTLINE_SCALE = .995
HOLDER_SHIFT_Y = 2.95
HOLDER_LIFT = 0.90
SLIDER_Y = 15.4
BAR_Y = 9.0
BAR_X = 14.9
BAR_BOTTOM = -11.4
BAR_TOP = -10.2
BAR_SCREW_SHIFT = 1.4

INTRO = '''# КЛЕВЕР V4: МАЛАЯ КАМЕРА, ЗАЩЁЛКИ В КРЫШКЕ И ПЛАНКА ОТСЕКА.
# НЕПРОВЕРЕННЫЙ ПРОТОТИП, НЕ ГОТОВОЕ ИЗДЕЛИЕ И НЕ ЭЛЕКТРОСХЕМА.
# Сборочная сцена содержит УСЛОВНЫЙ держатель и проводку — НЕ ПЕЧАТАТЬ.
# Отдельные детали: раскладка V4; сначала испытать кнопку, ползунок, планку и резьбу.
# Настоящие размеры отсека, рычага, проводов и выходов неизвестны: подогнать заново.
# Реальный щелчок, прочность, безопасность батарейки и печать не подтверждены.
# Винты — собственная пара Р3×0,8, не стандартный M3.
# Инструкция: docs/clover_led_retained_holder_v4.md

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


def scaled_contour(line: str) -> str:
    match = re.fullmatch(r"контур = contour2d start=(\[.*?\]) segments=(\[.*\]) closed=да tolerance=0.025", line)
    if not match:
        raise ValueError("Unexpected V3 contour")
    start, segments = json.loads(match.group(1)), json.loads(match.group(2))
    def scale(p):
        return [round(float(v) * OUTLINE_SCALE, 6) for v in p]
    for segment in segments:
        if segment[0] != "bezier":
            raise ValueError("Unexpected contour segment")
        segment[1] = [scale(p) for p in segment[1]]
    return f"контур = contour2d start={fmt(scale(start))} segments={fmt(segments)} closed=да tolerance=0.025"


def logo_profile() -> list[list[float]]:
    # Three heart-shaped leaves with a small stalk, matching the reference's
    # trefoil rather than silently substituting a four-leaf logo. The tip of
    # each heart points toward the centre. It is a single recessed silhouette.
    _, local = heart_profiles()
    leaf = mf.CrossSection([local]).scale([.46, .46]).translate([0, 2.5])
    mark = leaf + leaf.rotate(120) + leaf.rotate(240)
    # Overlap the three hearts and the stalk broadly at the centre, like the
    # reference; almost touching tips leave hairline slits on a real print.
    # Positive fill requires a counter-clockwise stem; a clockwise contour
    # silently vanishes under Manifold's fill rule.
    stem = mf.CrossSection([[[-1., -1.], [-1.2, -4.5], [-1.8, -7.],
                             [-1.2, -7.6], [.9, -6.6], [.8, -4.5], [.6, -1.]]])
    if stem.area() < 8:
        raise ValueError("Trefoil stalk unexpectedly empty")
    mark = (mark + stem).translate([0, -2.0]).simplify(.003)
    if mark.num_contour() != 1 or mark.area() < 80:
        raise ValueError("Trefoil must be one connected silhouette")
    return polygon(mark)


def track_profile() -> list[list[float]]:
    oval = mf.CrossSection([ellipse_profile(5.4, 2.6, SLIDER_Y)])
    oval = oval.offset(.25, mf.JoinType.Round, 2, 32).simplify(.004)
    swept = mf.CrossSection.batch_hull([oval.translate([-.6, 0]), oval.translate([.6, 0])])
    return polygon(swept)


def wire_paths():
    """Illustrative 0.7 mm wire axes, not a claim about a real wire bend.

    Each turns in the Y/Z plane at an illustrative radius of 2 mm; after
    rising above the mock holder, it follows the already-open front channel.
    The two narrow rear-open grooves are illustrative, not a wire specification.
    """
    result = {}
    for name, x, end, c1, c2 in (
        ("плюс", -4.2, [-2., 7., -2.7], [-4.2, 11.1, -3.], [-2., 9.1, -2.7]),
        ("минус", 4.2, [1.8, 3.2, -1.2], [4.2, 9.5, -3.], [1.8, 6.7, -1.2]),
    ):
        bend = [[x, 12.85, -7.0], [x, 13.15, -7.0]]
        for angle in np.linspace(0, math.pi, 41)[1:]:
            bend.append(point([x, 13.15 + 2 * math.sin(angle), -5.0 - 2 * math.cos(angle)]))
        end_curve = bezier(bend[-1], c1, c2, end, samples=48)
        result[name] = (bend, bend + end_curve[1:])
    return result


def chamber_block() -> str:
    return f'''# Камера уменьшена до хода условного рычага и двух узких жёлобов.
# Жёлоба открыты назад, чтобы провода можно было уложить до установки отсека,
# а не проталкивать через закрытые изогнутые тоннели. Реальные размеры неизвестны.
рычаг_камера = box size=[4.6,3.5,5.6] at=[0,14.0,-11.4]
защёлки_камера = box size=[6.7,4.6,1.4] at=[0,{SLIDER_Y},-11.4]
провод_канал_плюс = box size=[1.8,3.2,8.6] at=[-4.2,14.25,-11.4]
провод_канал_минус = box size=[1.8,3.2,8.6] at=[4.2,14.25,-11.4]
камера = union [рычаг_камера,защёлки_камера,провод_канал_плюс,провод_канал_минус]'''


def retention_block() -> str:
    return f'''# ОТСЕК НЕ ПРИКЛЕЕН: отдельная планка с двумя СВОИМИ винтами.
# Гнездо под планкой сделано с боковым запасом; стойки примыкают к корпусу.
планка_карман_серед = box size=[29.8,3.2,1.2] at=[0,{BAR_Y},{BAR_BOTTOM}]
планка_карман_л = cylinder radius=3.55 height=1.2 segments=64 at=[-{BAR_X},{BAR_Y},{BAR_BOTTOM}]
планка_карман_п = cylinder radius=3.55 height=1.2 segments=64 at=[{BAR_X},{BAR_Y},{BAR_BOTTOM}]
планка_карман = union [планка_карман_серед,планка_карман_л,планка_карман_п]
стойка_отсека_л = cylinder radius=2.8 height=5.8 segments=64 at=[-{BAR_X},{BAR_Y},{BAR_TOP}]
стойка_отсека_п = cylinder radius=2.8 height=5.8 segments=64 at=[{BAR_X},{BAR_Y},{BAR_TOP}]
# Глубина семь полных витков; первые 0,5 мм — цилиндрический вход Ø3,7.
# Виртуальная нарезка показала меньше сваренных граней, чем конический вход.
резьба_креп_гребень = extrude profile={thread_profile('thread_gap')} height=5.6 twist=2520 divisions=112
резьба_креп_серд = cylinder radius=1.12+thread_gap height=5.6 segments=96 detail=5
резьба_креп_резец = union [резьба_креп_гребень,резьба_креп_серд]
резьба_креп_л = translate [резьба_креп_резец] offset=[-{BAR_X},{BAR_Y},{BAR_TOP}]
резьба_креп_п = translate [резьба_креп_резец] offset=[{BAR_X},{BAR_Y},{BAR_TOP}]
вход_креп_л = cylinder radius=1.85 height=0.51 segments=64 at=[-{BAR_X},{BAR_Y},-10.21]
вход_креп_п = cylinder radius=1.85 height=0.51 segments=64 at=[{BAR_X},{BAR_Y},-10.21]'''


ROUND_LUG = '''# Ушко: кольцо с радиусным скруглением наружных и внутренних кромок 0,4 мм.
# Радиус по вершинам 2,53 мм компенсирует грани: в модель проходит круг Ø5 мм.
# Мостик также скруглён. Физическую прочность и печатный размер проверить.
кольцо_ушка_мест = lathe points=[[2.53,-5.95],[5,-5.95],[5,-2.75],[2.53,-2.75]] segments=96 fillet=0.4 fillet_steps=4
кольцо_ушка = translate [кольцо_ушка_мест] offset=[0,25,0]
мостик_ушка = box size=[5.4,4.8,3.2] at=[0,19.9,-5.95] round=0.35 detail=3
ушко = union [кольцо_ушка,мостик_ушка]'''


def slot_block() -> str:
    return f'''# Прямоугольная сквозная щель для двух защёлок. Ввод без поворота.
# Торцы ограничивают расчетный ход около ±0,6 мм. Запас в Y около 0,15 мм.
щель = box size=[6.15,3.5,1.8] at=[0,{SLIDER_Y},-13]
дорожка_проф = extrude profile={fmt(track_profile())} height=0.31
дорожка = translate [дорожка_проф] offset=[0,0,-12.92]'''


def logo_and_arrows() -> str:
    return f'''# Изнутри крышки неглубокая выборка над независимой планкой и её винтами.
# На собранном макете она не прижимает планку и оставляет примерно 0,15 мм.
углуб_планки_серед = box size=[29.8,3.2,0.31] at=[0,{BAR_Y},-11.56]
углуб_планки_л = cylinder radius=3.55 height=0.31 segments=64 at=[-{BAR_X},{BAR_Y},-11.56]
углуб_планки_п = cylinder radius=3.55 height=0.31 segments=64 at=[{BAR_X},{BAR_Y},-11.56]
углуб_планки = union [углуб_планки_серед,углуб_планки_л,углуб_планки_п]
# На наружной стороне крышки утоплено трёхлистное клеймо со стеблем.
# Глубина 0,45 мм; не сквозное. Ориентация: верх к ушку.
клеймо_профиль = extrude profile={fmt(logo_profile())} height=0.46
клеймо = translate [клеймо_профиль] offset=[0,0,-12.81]
стрелка_лев_контур = contour2d start=[-9.7,15.4] segments=[["line",[-8.0,14.4]],["line",[-8.0,16.4]],["line",[-9.7,15.4]]] closed=да
стрелка_прав_контур = contour2d start=[9.7,15.4] segments=[["line",[8.0,16.4]],["line",[8.0,14.4]],["line",[9.7,15.4]]] closed=да
стрелка_лев_заг = extrude profile=стрелка_лев_контур height=0.31
стрелка_прав_заг = extrude profile=стрелка_прав_контур height=0.31
стрелка_лев = translate [стрелка_лев_заг] offset=[0,0,-12.92]
стрелка_прав = translate [стрелка_прав_заг] offset=[0,0,-12.92]'''


def snap_profile(sign: int) -> list[list[float]]:
    # Extruded in the y/z plane. The shoulder starts just beyond the inner
    # lid face; its sloped tip deflects inward when pressed through the slot.
    # The root is lower than the handle's back face, inside a relief pocket.
    yz = [[13.7, -1.0], [13.7, -1.6], [11.1, -1.6],
          [11.1, -2.05], [10.5, -1.6], [10.42, -1.6], [10.42, -1.0]]
    if sign > 0:
        yz = [[z, -y] for z, y in yz][::-1]
    return yz


def slider_block() -> str:
    lower, upper = snap_profile(-1), snap_profile(1)
    return f'''# ---------------- ПОЛЗУНОК: ДВЕ УПРУГИЕ ЗАЩЁЛКИ -------------------------
# Ввод с внешней стороны снятой крышки прямым нажатием, без разворота.
# Прорези вокруг лапок продолжаются в ручку, удлиняя свободную часть лапок.
# Работоспособность печатного материала и потребное усилие НЕ проверены.
ручка_овал = extrude profile={fmt(ellipse_profile(5.4, 2.6, SLIDER_Y))} height=1.4
ручка_болванка = translate [ручка_овал] offset=[0,0,-14.1]
рельеф_лапки_л = box size=[1.4,1.75,1.0] at=[-2.05,{SLIDER_Y-1.425},-13.6]
рельеф_лапки_п = box size=[1.4,1.75,1.0] at=[2.05,{SLIDER_Y+1.425},-13.6]
насечка1 = box size=[0.42,2.1,0.22] at=[-4.4,{SLIDER_Y},-14.11]
насечка2 = box size=[0.42,2.1,0.22] at=[-3.6,{SLIDER_Y},-14.11]
насечка3 = box size=[0.42,2.1,0.22] at=[-2.8,{SLIDER_Y},-14.11]
насечка4 = box size=[0.42,2.1,0.22] at=[2.8,{SLIDER_Y},-14.11]
насечка5 = box size=[0.42,2.1,0.22] at=[3.6,{SLIDER_Y},-14.11]
насечка6 = box size=[0.42,2.1,0.22] at=[4.4,{SLIDER_Y},-14.11]
ручка_очищ = difference [ручка_болванка,рельеф_лапки_л,рельеф_лапки_п,насечка1,насечка2,насечка3,насечка4,насечка5,насечка6]
# Вилка захватывает только условный рычаг; к держателю при касании не прижимается.
вилка_заг = box size=[2.8,0.8,6.58] at=[0,14.35,-12.73]
вилка_проём = box size=[1.2,1.0,2.15] at=[0,14.35,-8.2]
вилка = difference [вилка_заг,вилка_проём]
лапка_л_проф = extrude profile={fmt(lower)} height=0.85
лапка_л_поворот = rotate [лапка_л_проф] angle=90 axis=y
лапка_л = translate [лапка_л_поворот] offset=[-2.475,{SLIDER_Y},0]
лапка_п_проф = extrude profile={fmt(upper)} height=0.85
лапка_п_поворот = rotate [лапка_п_проф] angle=90 axis=y
лапка_п = translate [лапка_п_поворот] offset=[1.625,{SLIDER_Y},0]
ползунок_мест = union [ручка_очищ,вилка,лапка_л,лапка_п]
ползунок_сдвиг = translate [ползунок_мест] offset=[drive_pos,0,0]
ползунок = translate [ползунок_сдвиг] offset=[0,0,0]
color ползунок #8fd6a3 rough=0.5'''


def retainer_parts_block() -> str:
    return f'''# --------- СЪЁМНАЯ ПЛАНКА НЕЗАВИСИМО ОТ КРЫШКИ ----------------------------
# Два собственных винта: при снятии крышки планка и отсек остаются на месте.
# Подгонка именно к условному макету: реальные размеры и допуски не измерены.
полоса_серед = box size=[29.8,2.6,1.2] at=[0,{BAR_Y},{BAR_BOTTOM}]
полоса_л = cylinder radius=3.25 height=1.2 segments=64 at=[-{BAR_X},{BAR_Y},{BAR_BOTTOM}]
полоса_п = cylinder radius=3.25 height=1.2 segments=64 at=[{BAR_X},{BAR_Y},{BAR_BOTTOM}]
полоса_заг = union [полоса_серед,полоса_л,полоса_п]
полоса_отв_л = cylinder radius=1.8 height=1.4 segments=64 at=[-{BAR_X},{BAR_Y},-11.5]
полоса_отв_п = cylinder radius=1.8 height=1.4 segments=64 at=[{BAR_X},{BAR_Y},-11.5]
полоса_зенк_л = cylinder radius=2.55 r2=1.8 height=0.9 segments=64 at=[-{BAR_X},{BAR_Y},-11.2]
полоса_зенк_п = cylinder radius=2.55 r2=1.8 height=0.9 segments=64 at=[{BAR_X},{BAR_Y},-11.2]
полоса_обод_л = cylinder radius=2.55 height=0.4 segments=64 at=[-{BAR_X},{BAR_Y},-11.6]
полоса_обод_п = cylinder radius=2.55 height=0.4 segments=64 at=[{BAR_X},{BAR_Y},-11.6]
планка_держателя = difference [полоса_заг,полоса_отв_л,полоса_отв_п,полоса_зенк_л,полоса_зенк_п,полоса_обод_л,полоса_обод_п]
винт_креп_левый = translate [винт_Р3_мест] offset=[-{BAR_X},{BAR_Y},{BAR_SCREW_SHIFT}]
винт_креп_правый = translate [винт_Р3_мест] offset=[{BAR_X},{BAR_Y},{BAR_SCREW_SHIFT}]
color планка_держателя #9bc5a5 rough=0.62
color винт_креп_левый #c2cfca material=plastic rough=0.4
color винт_креп_правый #c2cfca material=plastic rough=0.4'''


def assembly_content(old: str) -> str:
    text = INTRO + old[old.index("# ----------------- КОНТУР"):]
    contour = next(line for line in text.splitlines() if line.startswith("контур = contour2d "))
    text = replace_once(text, contour, scaled_contour(contour))
    for obj, marker in (("контур_гнезда_крышки", "гнездо_крышки = translate"),
                        ("раструб_гнезда_заг", "раструб_гнезда = translate"),
                        ("крышка_верх", "крышка_верх = translate"),
                        ("крышка_скос_заг", "крышка_скос_заг = scale")):
        line = next(line for line in text.splitlines() if line.startswith(marker))
        text = replace_once(text, line, f"{obj} = scale [{obj}] factor=[{OUTLINE_SCALE},{OUTLINE_SCALE},1]\n" + line)
    text = replace_once(text, "D_прямой = box size=[23.6,19.8,6.35]", "D_прямой = box size=[23.6,19.8,7.5]")
    text = replace_once(text, "D_круг = cylinder radius=11.8 height=6.35", "D_круг = cylinder radius=11.8 height=7.5")
    text = replace_once(text, "D_вырез = translate [D_местный] offset=[0,2.15,0]",
                        f"D_вырез = translate [D_местный] offset=[0,{HOLDER_SHIFT_Y},0]")
    text = replace_block(text, "# Камера шириной", "# Перемычка под лицевыми", chamber_block())
    # V3's top lightening cavity overlaps most of the old wire chamber. Merely
    # shrinking the named 'камера' leaves that large void in place. Preserve
    # material around the new lever pocket and grooves BEFORE subtracting the
    # lightening cavity, so the actual assembled void is reduced too.
    text = replace_once(text, "# Облегчения вокруг стоек",
                        "# Оставляем материал вокруг новой камеры и жёлобов.\n"
                        "защита_камеры = box size=[13,12,7.0] at=[0,14,-11.4]\n"
                        "# Облегчения вокруг стоек")
    text = replace_once(text,
                        "вес_верх = difference [вес_верх_заг,защита_винта_лев,защита_винта_прав]",
                        "вес_верх = difference [вес_верх_заг,защита_винта_лев,защита_винта_прав,защита_камеры]")
    old_draft = next(line for line in text.splitlines() if line.startswith("корпус_черновик = difference "))
    draft = old_draft.replace("корпус_черновик", "корпус_без_стоек", 1)[:-1] + ",планка_карман]"
    additions = '''корпус_со_стойками = union [корпус_без_стоек,стойка_отсека_л,стойка_отсека_п]
корпус_черновик = difference [корпус_со_стойками,D_вырез,камера,лицевой_канал,LED_сквозное,LED_буртик_вырез,рез_кнопка_верх,рез_кнопка_право,рез_кнопка_низ,рез_кнопка_лево,резьба_креп_л,резьба_креп_п,вход_креп_л,вход_креп_п]'''
    text = replace_once(text, old_draft, retention_block() + "\n" + draft + "\n" + additions)
    text = replace_block(text, "# Ушко по оси", "корпус_клевера = union", ROUND_LUG)
    text = replace_block(text, "# Овальное отверстие", "стрелка_лев_контур = contour2d", slot_block())
    text = replace_block(text, "стрелка_лев_контур = contour2d", "крышка_пластина = difference", logo_and_arrows())
    old_lid = next(line for line in text.splitlines() if line.startswith("крышка_пластина = difference "))
    text = replace_once(text, old_lid, old_lid[:-1] + ",клеймо,углуб_планки]")
    text = replace_block(text, "# -------------------- ЦЕЛЬНЫЙ ОВАЛЬНЫЙ ПОЛЗУНОК", "# Собственный печатный винт", slider_block())
    text = replace_once(text, "# ----------------------- Условная электроника", retainer_parts_block() + "\n\n# ----------------------- Условная электроника")
    for name in ("макет_отсека", "макет_батареи", "макет_крышечки", "макет_штатного_рычага"):
        line = next(line for line in text.splitlines() if line.startswith(f"{name} = translate "))
        text = replace_once(text, line, line.replace("offset=[0,2.15,-1.05]", f"offset=[0,{HOLDER_SHIFT_Y},{HOLDER_LIFT-1.05:.2f}]"))
    paths = wire_paths()
    for name in ("плюс", "минус"):
        line = next(line for line in text.splitlines() if line.startswith(f"{name}_отсека_мест = sweep "))
        text = replace_once(text, line, f"{name}_отсека_мест = sweep path={fmt(paths[name][1])} radius=0.35 sides=16")
    text = text.replace("# Вертикальный макет 31×23×6; весь отсек смещён к ушку на 1,35 мм\n# относительно 50-мм версии. Лишь номинальный зазор, не реальная посадка.",
                        "# Макет 31×23×6: смещён к ушку и углублён для независимой планки.\n# Только номинальная геометрия; настоящий держатель не измерен.")
    text = text.replace("# Плоская поверхность ограничивает условную крышечку держателя: зазор 0,10 мм, прижима нет.",
                        "# Крышка НЕ удерживает отсек: удержание задумано отдельной планкой и двумя винтами.")
    return text


EXTRA_PARTS = ("планка_держателя", "винт_креп_левый", "винт_креп_правый")


def hidden_originals() -> list[str]:
    out = [f"hide {name}" for name in (*HIDDEN, "корпус_клевера", "крышка_клевера", "ползунок",
                                      "винт_левый", "винт_правый", *EXTRA_PARTS)]
    for d, _, _, _ in KEYS:
        out.extend((f"hide лист_{d}", f"hide пружина_{d}"))
    return out


def plate_content(assembly: str) -> str:
    lines = ['''# V4: 16 РАЗДЕЛЬНЫХ ДЕТАЛЕЙ, БЕЗ ЭЛЕКТРОНИКИ.
# Сначала пробники. Корпус и сердца лицом вниз, крышка клеймом вверх.
# Просмотреть все слои, доступность и удаление поддержек вручную.
''' + fixed_plate_prefix(assembly), "# ---------------- РАЗДЕЛЬНЫЕ ДЕТАЛИ -----------------------", *hidden_originals()]
    lines.extend(("на_столе_корпус = rotate [корпус_клевера] angle=180 axis=x",
                  "на_столе_корпус = translate [на_столе_корпус] offset=[27,33,4.2]",
                  "крышка_печать_поворот = rotate [крышка_клевера] angle=180 axis=x",
                  "на_столе_крышка = translate [крышка_печать_поворот] offset=[78,32,-11.3]",
                  "на_столе_ползунок = translate [ползунок] offset=[75,44.2,14.1]",
                  "на_столе_винт1 = translate [винт_левый] offset=[105.6,58,12.8]",
                  "на_столе_винт2 = translate [винт_правый] offset=[79.4,58,12.8]",
                  "на_столе_планка = translate [планка_держателя] offset=[75,61,11.4]",
                  "на_столе_винт_планки1 = translate [винт_креп_левый] offset=[84.9,73,11.4]",
                  "на_столе_винт_планки2 = translate [винт_креп_правый] offset=[65.1,73,11.4]"))
    for (d, _, _, color), (x, y) in zip(KEYS, ((110, 14), (130, 14), (110, 35), (130, 35))):
        lines.extend((f"печать_сердце_{d}_низ = rotate [сердце_мест] angle=180 axis=x",
                      f"на_столе_сердце_{d} = translate [печать_сердце_{d}_низ] offset=[{x},{y+HEART_Y},5.35]",
                      f"color на_столе_сердце_{d} {color} rough=0.58"))
    for (d, _, _, _), (x, y) in zip(KEYS, ((110, 55), (130, 55), (110, 63), (130, 63))):
        lines.extend((f"печать_пружина_{d}_низ = rotate [пружина_{d}_мест] angle=180 axis=x",
                      f"на_столе_пружина_{d} = translate [печать_пружина_{d}_низ] offset=[{x+0.33},{y+15.6},3.0]",
                      f"color на_столе_пружина_{d} #a9c6b0 rough=0.65"))
    return "\n".join(lines) + "\n"


def button_content(assembly: str) -> str:
    lines = ['''# V4: ОДНА КНОПКА — ФРАГМЕНТ КОРПУСА, СЕРДЦЕ И ПРУЖИНА.
# Проверить печать, удаление опор, установку и возврат. Не готовое изделие.
''' + fixed_plate_prefix(assembly), "# ---------------- ПРОБНИК КНОПКИ -----------------------", *hidden_originals()]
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
    lines = ['''# V4: ПРОБНИК ЗАЩЁЛКИ ПОЛЗУНКА — ТОЧНЫЙ ФРАГМЕНТ КРЫШКИ + ПОЛЗУНОК.
# Вдавливать с внешней стороны; проверить упругость, посадку и ход.
''' + fixed_plate_prefix(assembly), "# ---------------- ПРОБНИК ПОЛЗУНКА -----------------------", *hidden_originals()]
    lines.extend((f"граница_щели = box size=[20,8,2.4] at=[0,{SLIDER_Y},-13]",
                  "фрагмент_щели = intersect [крышка_клевера,граница_щели]",
                  "фрагмент_щели_перев = rotate [фрагмент_щели] angle=180 axis=x",
                  "на_столе_фрагмент_щели = translate [фрагмент_щели_перев] offset=[12,21.4,-11.3]",
                  "на_столе_пробный_ползунок = translate [ползунок] offset=[34,-9.4,14.1]"))
    return "\n".join(lines) + "\n"


def holder_content(assembly: str) -> str:
    lines = ['''# V4: ПРОБНИК ПЛАНКИ НА ФРАГМЕНТЕ КОРПУСА, С ДВУМЯ ВИНТАМИ И МАКЕТОМ.
# Макет имитирует только участок неподвижной части 23-мм условного отсека.
# Не проверяет посадку и удержание реального батарейного держателя.
''' + fixed_plate_prefix(assembly), "# ---------------- ПРОБНИК КРЕПЛЕНИЯ -----------------------", *hidden_originals()]
    lines.extend(("граница_отсека = box size=[39,14.5,17.1] at=[0,9.25,-12.9]",
                  "фрагмент_отсека = intersect [корпус_клевера,граница_отсека]",
                  "фрагмент_отсека_низ = rotate [фрагмент_отсека] angle=180 axis=x",
                  "на_столе_фрагмент_отсека = translate [фрагмент_отсека_низ] offset=[22,18,4.2]",
                  "на_столе_пробная_планка = translate [планка_держателя] offset=[22,28,11.4]",
                  "на_столе_пробный_винт1 = translate [винт_креп_левый] offset=[24.9,38,11.4]",
                  "на_столе_пробный_винт2 = translate [винт_креп_правый] offset=[19.1,38,11.4]",
                  # 23 x 2.6 x 6 section at y=9, from the actual nominal mock.
                  "имитация_отсека = box size=[23,2.6,6] at=[0,9,-10.15]",
                  "на_столе_имитация = translate [имитация_отсека] offset=[22,48,10.15]"))
    return "\n".join(lines) + "\n"


def thread_content() -> str:
    return v3_thread_content().replace("# V3:", "# V4:", 1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    assembly = assembly_content(V3.read_text(encoding="utf-8"))
    outputs = {ASSEMBLY: assembly, PLATE: plate_content(assembly), BUTTON: button_content(assembly),
               SLIDER_TEST: slider_content(assembly), HOLDER_TEST: holder_content(assembly),
               THREAD: thread_content()}
    ok = True
    for path, data in outputs.items():
        if args.check:
            same = path.exists() and path.read_text(encoding="utf-8") == data
            print(f"{'Up to date' if same else 'Out of date'}: {path}")
            ok &= same
        else:
            path.write_text(data, encoding="utf-8")
            print(f"Wrote {path}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
