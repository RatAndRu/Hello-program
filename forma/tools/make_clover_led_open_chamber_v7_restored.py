"""Reconstruct the lost clover V7 as new, explicitly labelled Forma scenes.

The only saved ancestor is V5. These scenes are a fresh reconstruction from the
available design requirements, NOT the original lost V6/V7 files or an exact
copy of them. V5 is an immutable input. None of the mock electronics, clips,
springs, printed threads or mechanisms is physically validated.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import sys

import manifold3d as mf
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from make_clover_led_threaded_prototype import bezier, fmt, point, replace_block, replace_once  # noqa: E402
from make_clover_led_hidden_clicker_prototype import (  # noqa: E402
    HEART_Y, ellipse_profile, heart_profiles, thread_content as old_thread_content,
)
from make_clover_led_retained_holder_v4 import snap_profile  # noqa: E402
import make_clover_led_integrated_clips_v5 as v5  # noqa: E402

EXAMPLES = ROOT / "examples"
ASSEMBLY = EXAMPLES / "clover_keychain_led_open_chamber_v7_restored.forma"
ASSEMBLY_SLOTTED = EXAMPLES / "clover_keychain_led_open_chamber_v7_restored_slotted.forma"
SOLID_PLATE = EXAMPLES / "clover_keychain_led_open_chamber_v7_restored_solid_plate.forma"
SLOTTED_PLATE = EXAMPLES / "clover_keychain_led_open_chamber_v7_restored_slotted_plate.forma"
BUTTON_TEST = EXAMPLES / "clover_keychain_led_open_chamber_v7_restored_button_test.forma"
SLIDER_TEST = EXAMPLES / "clover_keychain_led_open_chamber_v7_restored_slider_test.forma"
LED_TEST = EXAMPLES / "clover_keychain_led_open_chamber_v7_restored_led_test.forma"
HOLDER_TEST = EXAMPLES / "clover_keychain_led_open_chamber_v7_restored_holder_test.forma"
THREAD_TEST = EXAMPLES / "clover_keychain_led_open_chamber_v7_restored_thread_test.forma"

INTRO = '''# КЛЕВЕР V7: ВОССТАНОВЛЕННЫЙ СЦЕНАРИЙ ПО СОХРАНЁННОЙ V5 И ОПИСАНИЮ.
# Исходные несохранённые V6 и V7 недоступны: это НОВАЯ РЕКОНСТРУКЦИЯ,
# а не побайтовая копия потерянной модели. Старую V5 она не заменяет.
# ОПЫТНЫЙ НЕПРОВЕРЕННЫЙ ПРОТОТИП, НЕ ГОТОВОЕ ИЗДЕЛИЕ И НЕ ЭЛЕКТРОСХЕМА.
# Сцену с условными LED, отсеком, батарейкой и проводами НЕ ПЕЧАТАТЬ целиком.
# Печатные детали и пробники — отдельные раскладки восстановленной V7.
# Реальные размеры отсека, крышки, проводов, выключателя и LED НЕ ИЗМЕРЕНЫ.
# Посадка, защёлки, ресурс, изоляция и электробезопасность НЕ подтверждены.
# Печатные винты Р3×0,8 нестандартные и НЕ совместимы с ISO M3 по умолчанию.

param slider_pos=0 min=-0.6 max=0.6 step=0.6 label="Ползунок: положение (макет)" unit="мм"
param switch_x=-1.5 min=-2 max=2 step=0.1 label="Смещение штатного выключателя (не измерено)" unit="мм"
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
lever_x = derive switch_x + switch_pos
lamp_level = derive (slider_pos + 0.6) * 0.65 / 1.2
screw_explode = derive explode * 1.7
'''


def rounded_rect(cx: float, cy: float, width: float, depth: float,
                 radius: float, steps: int = 7) -> list[list[float]]:
    out = []
    for ox, oy, start in ((width/2-radius, depth/2-radius, 0),
                           (-width/2+radius, depth/2-radius, 90),
                           (-width/2+radius, -depth/2+radius, 180),
                           (width/2-radius, -depth/2+radius, 270)):
        for k in range(steps + 1):
            a = math.radians(start + 90*k/steps)
            out.append([round(cx + ox + radius*math.cos(a), 6),
                        round(cy + oy + radius*math.sin(a), 6)])
    return out


def chamber_block() -> str:
    profile = rounded_rect(0, 13.75, 21.6, 5.3, .6)
    return f'''# Общая открытая камера без разделительных стенок и направляющих проводов.
# Округлённая зона 21,6×5,3×9 мм; отдельный неглубокий карман защёлок
# с ней объединён. Реальный ход и положение выключателя неизвестны.
камера_профиль = extrude profile={fmt(profile)} height=9.0
рычаг_камера = translate [камера_профиль] offset=[0,0,-11.5]
защёлки_камера = box size=[6.7,4.6,1.4] at=[0,15.4,-11.5]
камера = union [рычаг_камера,защёлки_камера]'''


def holder_clips_block() -> str:
    # Local XZ profile, extruded along Y. The hook's lower lip is approached
    # by a slope as the face-down body is printed; inspect the actual layers.
    profile = [[11.8, -9.85], [11.3, -10.45], [11.3, -11.1],
               [12.6, -11.1], [12.6, -9.85]]
    rib = [[12.48, -7.25], [13.35, -5.35], [13.35, -4.65], [12.48, -4.65]]
    lines = ['''# Четыре встроенные консоли условного отсека, без отдельной планки.
# Балки 0,8×2,0×6,3 мм, две пары; наклонные зубцы и корневые рёбра.
# Смоделированная крышечка и геометрия отсека условны: силу, ресурс,
# сборку и удержание необходимо проверить на пробнике без электроники.
паз_отсека_1_п = box size=[2.57,3.1,6] at=[12.365,8.15,-11.4]
паз_отсека_2_п = box size=[2.57,3.1,6] at=[12.365,11.1,-11.4]
паз_отсека_п = union [паз_отсека_1_п,паз_отсека_2_п]
пазы_отсека = mirror [паз_отсека_п] plane=x''']
    for tag, y in (("", 8.15), ("2", 11.1)):
        lines.extend((
            f"балка_отсека_п{tag} = box size=[0.8,2.0,6.3] at=[12.2,{y},-11.1]",
            f"зуб_отсека_п{tag}_проф = extrude profile={fmt(profile)} height=2.0",
            f"зуб_отсека_п{tag}_пов = rotate [зуб_отсека_п{tag}_проф] angle=90 axis=x",
            f"зуб_отсека_п{tag} = translate [зуб_отсека_п{tag}_пов] offset=[0,{y+1},0]",
            f"ребро_отсека_п{tag}_проф = extrude profile={fmt(rib)} height=1.0",
            f"ребро_отсека_п{tag}_пов = rotate [ребро_отсека_п{tag}_проф] angle=90 axis=x",
            f"ребро_отсека_п{tag} = translate [ребро_отсека_п{tag}_пов] offset=[0,{y+.5},0]",
            f"лапка_отсека_п{tag} = union [балка_отсека_п{tag},зуб_отсека_п{tag},ребро_отсека_п{tag}]",
            f"лапка_отсека_л{tag} = mirror [лапка_отсека_п{tag}] plane=x keep=false",
        ))
    return "\n".join(lines)


def slider_block() -> str:
    # A small root wedge at each latch does not join its free end to the fork.
    wedge_l = [[13.70, 14.30], [13.70, 14.98], [13.05, 14.98], [13.42, 14.38]]
    wedge_r = [[z, round(30.8-y, 6)] for z, y in wedge_l][::-1]
    oval = fmt(ellipse_profile(5.4, 2.6, 0))
    return f'''# ---------------- ПОЛЗУНОК: ДВЕ СВОБОДНЫЕ УПРУГИЕ ЛАПКИ -----------------
# Фаска наружной кромки, две неглубокие тыльные выемки, косынки корней.
# Наклонная вилка вынесена между лапками, её X следует параметру switch_x.
# Реальную работоспособность пружин и совместимость с выключателем проверять.
ручка_овал = extrude profile={oval} height=1.21
ручка_верх = translate [ручка_овал] offset=[0,15.4,-13.91]
ручка_низ_проф = extrude profile={oval} height=0.21 scale_top=1.01010101
ручка_низ_проф = scale [ручка_низ_проф] factor=[0.99,0.99,1]
ручка_низ = translate [ручка_низ_проф] offset=[0,15.4,-14.1]
ручка_болванка = union [ручка_верх,ручка_низ]
рельеф_лапки_л = box size=[1.4,1.75,1.0] at=[-2.05,13.975,-13.6]
рельеф_лапки_п = box size=[1.4,1.75,1.0] at=[2.05,16.825,-13.6]
насечка1 = box size=[0.42,2.1,0.22] at=[-4.4,15.4,-14.11]
насечка2 = box size=[0.42,2.1,0.22] at=[-3.6,15.4,-14.11]
насечка3 = box size=[0.42,2.1,0.22] at=[-2.8,15.4,-14.11]
насечка4 = box size=[0.42,2.1,0.22] at=[2.8,15.4,-14.11]
насечка5 = box size=[0.42,2.1,0.22] at=[3.6,15.4,-14.11]
насечка6 = box size=[0.42,2.1,0.22] at=[4.4,15.4,-14.11]
полость_ручки_л = box size=[1.1,1.0,0.4] at=[-3.55,15.4,-13.05]
полость_ручки_п = box size=[1.1,1.0,0.4] at=[3.55,15.4,-13.05]
ручка_очищ = difference [ручка_болванка,рельеф_лапки_л,рельеф_лапки_п,насечка1,насечка2,насечка3,насечка4,насечка5,насечка6,полость_ручки_л,полость_ручки_п]
# Узкая шея проходит через щель крышки; только верхняя вилка наклонно
# смещается к штатному рычагу. Поэтому крайние значения switch_x не упирают
# плечо вилки в крышку и не соединяют его со свободными концами защёлок.
вилка_низ = box size=[1.4,0.8,0.12] at=[0,15.2,-12.8]
вилка_шея = box size=[1.4,0.8,0.12] at=[0,15.05,-11.2]
вилка_голова_низ_мест = box size=[3.6,0.8,0.12] at=[0,14.95,-8.34]
вилка_голова_верх_мест = box size=[3.6,0.8,0.12] at=[0,14.95,-6.27]
вилка_голова_низ = translate [вилка_голова_низ_мест] offset=[switch_x,0,0]
вилка_голова_верх = translate [вилка_голова_верх_мест] offset=[switch_x,0,0]
вилка_опора = hull objects=[вилка_низ,вилка_шея]
вилка_скос = hull objects=[вилка_шея,вилка_голова_низ]
вилка_голова = hull objects=[вилка_голова_низ,вилка_голова_верх]
вилка_заг = union [вилка_опора,вилка_скос,вилка_голова]
вилка_проём_мест = box size=[2.0,2.0,2.3] at=[0,15.05,-8.3]
вилка_проём = translate [вилка_проём_мест] offset=[switch_x,0,0]
вилка = difference [вилка_заг,вилка_проём]
лапка_л_проф = extrude profile={fmt(snap_profile(-1))} height=0.85
лапка_л_поворот = rotate [лапка_л_проф] angle=90 axis=y
лапка_л = translate [лапка_л_поворот] offset=[-2.475,15.4,0]
лапка_п_проф = extrude profile={fmt(snap_profile(1))} height=0.85
лапка_п_поворот = rotate [лапка_п_проф] angle=90 axis=y
лапка_п = translate [лапка_п_поворот] offset=[1.625,15.4,0]
косынка_л_проф = extrude profile={fmt(wedge_l)} height=0.85
косынка_л_поворот = rotate [косынка_л_проф] angle=90 axis=y
косынка_л = translate [косынка_л_поворот] offset=[-2.475,0,0]
косынка_п_проф = extrude profile={fmt(wedge_r)} height=0.85
косынка_п_поворот = rotate [косынка_п_проф] angle=90 axis=y
косынка_п = translate [косынка_п_поворот] offset=[1.625,0,0]
ползунок_мест = union [ручка_очищ,вилка,лапка_л,лапка_п,косынка_л,косынка_п]
ползунок_сдвиг = translate [ползунок_мест] offset=[drive_pos,0,0]
ползунок = translate [ползунок_сдвиг] offset=[0,0,0]
color ползунок #8fd6a3 rough=0.5'''


def wire_paths() -> dict[str, list[list[float]]]:
    # Schematic insulated axes: both emerge on the same short end; bends are
    # only visually illustrative and are not an assembly/electrical plan.
    out = {}
    for name, x in (("плюс", 8.7), ("минус", 9.8)):
        pts = [[x, 12.85, -7.0], [x, 13.15, -7.0]]
        for a in np.linspace(0, math.pi, 41)[1:]:
            pts.append(point([x, 13.15 + 2*math.sin(a), -5.0 - 2*math.cos(a)]))
        if name == "плюс":
            a = [4.2, 12.3, -3.0]
            pts += bezier(pts[-1], [7.5, 13.15, -3.0], [5.3, 12.8, -3.0], a, 36)[1:]
            pts += bezier(a, [2.2, 11.9, -3.0], [-2.0, 9.3, -2.7], [-2.0, 7.04, -2.7], 48)[1:]
        else:
            # First turn at constant X: do not cut across the other wire's
            # up-bend. The return then rises into the common front opening.
            a = [9.8, 15.6, -3.0]
            pts += bezier(pts[-1], [9.8, 13.9, -3.0], [9.8, 15.2, -3.0], a, 24)[1:]
            b = [4.2, 15.6, -2.95]
            pts += bezier(a, [8.5, 15.6, -3.0], [6.0, 15.6, -2.95], b, 36)[1:]
            c = [4.0, 13.0, -1.5]
            pts += bezier(b, [4.1, 15.0, -2.95], [4.0, 14.2, -1.5], c, 24)[1:]
            pts += bezier(c, [3.9, 10.0, -1.4], [1.8, 6.0, -1.2], [1.8, 3.2, -1.2], 48)[1:]
        out[name] = pts
    return out


def _heart_bevel(text: str) -> str:
    _, local = heart_profiles()
    prof = fmt(local)
    old_lines = [ln for ln in text.splitlines() if ln.startswith("сердце_низ =")]
    if len(old_lines) != 2:
        raise ValueError("Unexpected V5 heart block")
    new = f'''# Небольшая нижняя фаска на некритичной наружной кромке сердечка.
сердце_низ_тело = extrude profile={prof} height=0.86
сердце_низ_тело = translate [сердце_низ_тело] offset=[0,{HEART_Y},4.24]
сердце_низ_фаска = extrude profile={prof} height=0.20 scale_top=1.01010101
сердце_низ_фаска = scale [сердце_низ_фаска] factor=[0.99,0.99,1]
сердце_низ_фаска = translate [сердце_низ_фаска] offset=[0,{HEART_Y},4.05]
сердце_низ = union [сердце_низ_тело,сердце_низ_фаска]'''
    text = replace_once(text, "\n".join(old_lines), new)
    changes = {
        '[[-5.5,4.75],[-5.5,-0.7],[-6.3,-1.5],[-5.5,-1.7],[-4.9,-1.7],[-4.9,4.75]]':
        '[[-5.5,4.75],[-5.5,-0.7],[-6.3,-1.5],[-5.5,-1.7],[-5.0,-1.7],[-4.9,-1.6],[-4.9,4.75]]',
        '[[4.9,4.75],[4.9,-1.7],[5.5,-1.7],[6.3,-1.5],[5.5,-0.7],[5.5,4.75]]':
        '[[4.9,4.75],[4.9,-1.6],[5.0,-1.7],[5.5,-1.7],[6.3,-1.5],[5.5,-0.7],[5.5,4.75]]',
    }
    for old, new in changes.items():
        text = replace_once(text, old, new)
    return text


def _spring_changes(text: str, slotted: bool) -> str:
    for direction, _param, _angle, _color in v5.KEYS:
        old = f"корень_{direction} = box size=[1.6,3.2,1.4] at=[-5.4,15.6,1.6]"
        text = replace_once(text, old, old + " round=0.08 detail=2")
        if slotted:
            marker = f"пружина_{direction} = rotate [пружина_{direction}_мест]"
            cut = (f"прорезь_{direction} = box size=[7.9,0.6,4.0] at=[0,15.6,0.2]\n"
                   f"пружина_{direction}_мест = difference [пружина_{direction}_мест,прорезь_{direction}]\n")
            text = replace_once(text, marker, cut + marker)
    return text


def assembly_content(source: str, slotted: bool = False) -> str:
    text = INTRO + source[source.index("# ----------------- КОНТУР"):]
    text = _heart_bevel(text)
    text = _spring_changes(text, slotted)
    text = replace_block(text, "# Камера уменьшена", "# Перемычка под лицевыми", chamber_block())

    # Local precision increases the circular D-seat tessellation without
    # modifying the holder radius, printed thread profile or fit clearances.
    old = "D_круг = cylinder radius=11.8 height=7.35 segments=96 at=[0,-9.6,-11.4]"
    # Explicit segments are capped by Forma's legacy tolerance, so omit them
    # here: the local 0.006-mm tolerance then actually produces a smoother arc.
    text = replace_once(text, old, "precision tolerance=0.006\n" + old.replace(" segments=96", "") +
                        "\nprecision mode=legacy tolerance=0.06")
    # The adjacent interior relief had also been based on a 32-sided circle.
    # Recompute only its rounded outlines; retain all V5 mechanism keep-outs.
    straight = mf.CrossSection.square([23.6, 19.8], center=True).translate([0, 3.25])
    circle = mf.CrossSection.circle(11.8, 100).translate([0, -6.65])
    inner = (straight + circle).offset(-1.2, mf.JoinType.Round, 2, 100).simplify(.004)
    top = inner.offset(-1.8, mf.JoinType.Round, 2, 100).simplify(.004)
    for name, section, height in (("облегчение_прямое", inner, 4.4),
                                  ("фаска_низ", inner, .02), ("фаска_верх", top, .02)):
        old_line = next(ln for ln in text.splitlines() if ln.startswith(name + " = extrude profile="))
        text = replace_once(text, old_line, f"{name} = extrude profile={fmt(v5.polygon(section))} height={height}")
    text = replace_once(text, "балка_LED_п = box size=[0.8,1.6,4.45] at=[3.65,0,-1.05]",
                        "балка_LED_п = box size=[0.9,1.8,4.45] at=[3.65,0,-1.05]")
    text = replace_once(text,
        "зуб_LED_п_проф = extrude profile=[[2.84,-0.25],[2.84,-0.45],[3.25,-1.05],[4.05,-1.05],[4.05,-0.25]] height=1.2",
        "зуб_LED_п_проф = extrude profile=[[2.84,-0.25],[2.84,-0.45],[3.2,-1.05],[4.1,-1.05],[4.1,-0.25]] height=1.4")
    text = replace_once(text, "зуб_LED_п = translate [зуб_LED_п_поворот] offset=[0,0.6,0]",
                        "зуб_LED_п = translate [зуб_LED_п_поворот] offset=[0,0.7,0]")

    old_body = next(ln for ln in text.splitlines() if ln.startswith("корпус_пазы = difference "))
    old_union = next(ln for ln in text.splitlines() if ln.startswith("корпус_черновик = union "))
    replacement = holder_clips_block() + "\n" + old_body + "\n" + (
        "корпус_черновик = union [корпус_пазы,лапка_LED_п,лапка_LED_л,"
        "лапка_отсека_п,лапка_отсека_л,лапка_отсека_п2,лапка_отсека_л2]")
    text = replace_block(text, "# Встроенные консоли держат", "# Более гладкое ушко", replacement)
    # The old union is part of the replaced region; this check catches drift.
    if old_union in text:
        raise ValueError("Old two-clip body union still present")

    text = replace_block(text, "# ---------------- ПОЛЗУНОК:",
                         "# Собственный печатный винт", slider_block())
    # The shifted fork must pass through the lid during direct insertion for
    # the entire switch_x range, not merely clear it in the assembled pose.
    # Its snap shoulders still engage the slot's Y edges. Travel is not based
    # on extra modelled stops around the unknown real switch.
    text = replace_once(text, "щель = box size=[6.15,3.5,1.8] at=[0,15.4,-13]",
                        "щель = box size=[9.2,3.5,1.8] at=[0,15.4,-13]")
    text = replace_once(text, "# Торцы ограничивают расчетный ход около ±0,6 мм. Запас в Y около 0,15 мм.",
                        "# Щель расширена по X для ввода смещённой вилки; стороны Y держат лапки.\n"
                        "# Реальные границы хода задают штатный переключатель и полость крышки.")
    # The entry bevels, guards and counterbores get finer circular tessellation.
    # Omit explicit segments so Forma honors the scoped tolerance. The actual
    # printed male/female thread profiles and nominal radii remain unchanged.
    smooth = ("вход_резьбы_лев", "вход_резьбы_прав", "защита_винта_лев", "защита_винта_прав",
              "отв_крышки_лев", "зенк_лев_обод", "зенк_лев_конус", "отв_крышки_прав",
              "зенк_прав_обод", "зенк_прав_конус", "головка_обод", "головка_конус")
    for name in smooth:
        old_line = next(ln for ln in text.splitlines() if ln.startswith(name + " = cylinder"))
        new_line = re.sub(r" segments=\d+", "", old_line, count=1)
        if new_line == old_line:
            raise ValueError(f"Expected an explicit segment count on {name}")
        text = replace_once(text, old_line, new_line)
    text = replace_once(text, "вход_резьбы_лев = cylinder", "precision tolerance=0.01\nвход_резьбы_лев = cylinder")
    entry = next(ln for ln in text.splitlines() if ln.startswith("вход_резьбы_прав = cylinder"))
    text = replace_once(text, entry, entry + "\nprecision tolerance=0.005")
    guard = next(ln for ln in text.splitlines() if ln.startswith("защита_винта_прав = cylinder"))
    text = replace_once(text, guard, guard + "\nprecision mode=legacy tolerance=0.06")
    text = replace_once(text, "отв_крышки_лев = cylinder", "precision tolerance=0.01\nотв_крышки_лев = cylinder")
    line = next(ln for ln in text.splitlines() if ln.startswith("зенк_прав_конус = cylinder"))
    text = replace_once(text, line, line + "\nprecision mode=legacy tolerance=0.06")
    text = replace_once(text, "головка_обод = cylinder", "precision tolerance=0.01\nголовка_обод = cylinder")
    line = next(ln for ln in text.splitlines() if ln.startswith("головка_конус = cylinder"))
    text = replace_once(text, line, line + "\nprecision mode=legacy tolerance=0.06")

    # The illustrative holder, cover and battery curves are smoothed too.
    # They remain mock-ups, never calibrated models of the real components.
    for name in ("отсек_круг", "полость_батареи", "батарея_мест", "крышечка_круг"):
        old_line = next(ln for ln in text.splitlines() if ln.startswith(name + " = cylinder"))
        text = replace_once(text, old_line, old_line.replace(" segments=96", ""))
    text = replace_once(text, "отсек_круг = cylinder", "precision tolerance=0.006\nотсек_круг = cylinder")
    line = next(ln for ln in text.splitlines() if ln.startswith("полость_батареи = cylinder"))
    text = replace_once(text, line, line + "\nprecision mode=legacy tolerance=0.06")
    text = replace_once(text, "батарея_мест = cylinder", "precision tolerance=0.006\nбатарея_мест = cylinder")
    line = next(ln for ln in text.splitlines() if ln.startswith("крышечка_круг = cylinder"))
    text = replace_once(text, line, line + "\nprecision mode=legacy tolerance=0.06")

    # The switch position is a user-adjustable mock offset, not a measurement.
    slot = "слот_держателя = box size=[2.5,1.2,1.7] at=[0,9.7,-7.95]"
    text = replace_once(text, slot,
        "слот_держателя_мест = box size=[2.5,1.2,1.7] at=[0,9.7,-7.95]\n"
        "слот_держателя = translate [слот_держателя_мест] offset=[switch_x,0,0]")
    text = replace_once(text, "offset=[switch_pos,0,0]", "offset=[lever_x,0,0]")
    for name, pts in wire_paths().items():
        prefix = f"{name}_отсека_мест = sweep path="
        old = next(ln for ln in text.splitlines() if ln.startswith(prefix))
        text = replace_once(text, old, f"{prefix}{fmt(pts)} radius=0.35 sides=16")
    return text


def _header(text: str) -> str:
    return text.replace("# V5:", "# V7 ВОССТАНОВЛЕННАЯ:", 1)


def plate_content(assembly: str) -> str:
    return _header(v5.plate_content(assembly))


def button_content(assembly: str) -> str:
    text = _header(v5.button_content(assembly))
    # Two versions on the same coupon: full spring and experimental split one.
    return text + '''\n# Вторая пружина с прорезью 7,9×0,6 мм — отдельная экспериментальная деталь.
прорезь_сравнения = box size=[7.9,0.6,4.0] at=[0,15.6,0.2]
пружина_сравнения = difference [пружина_верх_мест,прорезь_сравнения]
пружина_сравнения_низ = rotate [пружина_сравнения] angle=180 axis=x
на_столе_пружина_прорезь = translate [пружина_сравнения_низ] offset=[42.33,54.6,3.0]
'''


def slider_content(assembly: str) -> str:
    return _header(v5.slider_content(assembly))


def led_content(assembly: str) -> str:
    return _header(v5.led_content(assembly))


def holder_content(assembly: str) -> str:
    text = _header(v5.holder_content(assembly))
    return replace_once(text, "имитация_отсека = box size=[23,2.6,6] at=[0,8.2,-10.15]",
                        "имитация_отсека = box size=[23,6.0,6] at=[0,9.65,-10.15]")


def thread_content() -> str:
    text = old_thread_content().replace("# V3:", "# V7 ВОССТАНОВЛЕННАЯ:", 1)
    # Match the finer cosmetic entry cones and heads, but preserve the thread.
    for name in ("головка_обод", "головка_конус"):
        line = next(ln for ln in text.splitlines() if ln.startswith(name + " = cylinder"))
        text = replace_once(text, line, re.sub(r" segments=\d+", "", line, count=1))
    text = replace_once(text, "головка_обод = cylinder", "precision tolerance=0.01\nголовка_обод = cylinder")
    head = next(ln for ln in text.splitlines() if ln.startswith("головка_конус = cylinder"))
    text = replace_once(text, head, head + "\nprecision mode=legacy tolerance=0.06")
    for n in (1, 2, 3):
        line = next(ln for ln in text.splitlines() if ln.startswith(f"проба_вход_{n} = cylinder"))
        finer = re.sub(r" segments=\d+", "", line, count=1)
        text = replace_once(text, line, "precision tolerance=0.01\n" + finer + "\nprecision mode=legacy tolerance=0.06")
    return text


def outputs() -> dict[Path, str]:
    source = v5.ASSEMBLY.read_text(encoding="utf-8")
    solid = assembly_content(source)
    slotted = assembly_content(source, slotted=True)
    return {ASSEMBLY: solid, ASSEMBLY_SLOTTED: slotted,
            SOLID_PLATE: plate_content(solid), SLOTTED_PLATE: plate_content(slotted),
            BUTTON_TEST: button_content(solid), SLIDER_TEST: slider_content(solid),
            LED_TEST: led_content(solid), HOLDER_TEST: holder_content(solid),
            THREAD_TEST: thread_content()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare, do not rewrite generated scenes")
    args = parser.parse_args()
    ok = True
    for path, data in outputs().items():
        if args.check:
            same = path.exists() and path.read_text(encoding="utf-8") == data
            ok &= same
            print(f"{'Up to date' if same else 'Out of date'}: {path}")
        else:
            path.write_text(data, encoding="utf-8")
            print(f"Wrote {path}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
