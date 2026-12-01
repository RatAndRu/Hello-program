"""Generate a separate V3 clover, its button coupon and thread-fit coupon.

The source is an experimental CAD concept, NOT a tested product. Four caps
and four flexures are separate printed parts. The flexing and clicking shown
in the editable assembly are illustrative only. The battery holder, switch,
wire exits and electrical design are unmeasured. The new 3 x 0.8 mm thread
is a matched, non-standard pair, not ISO M3. Use the physical fit coupons.

V2 and all of its artifacts are deliberately left untouched.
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
from make_clover_led_inset_clicker_prototype import (  # noqa: E402
    ASSEMBLY as V2, KEYS, MARKER, fixed_plate_prefix, polygon,
)
from make_clover_led_threaded_prototype import (  # noqa: E402
    HIDDEN, fmt, replace_block, replace_once,
)

EXAMPLES = ROOT / "examples"
ASSEMBLY = EXAMPLES / "clover_keychain_led_hidden_clicker_v3.forma"
PLATE = EXAMPLES / "clover_keychain_led_hidden_clicker_v3_print_plate.forma"
BUTTON = EXAMPLES / "clover_keychain_led_hidden_clicker_v3_button_test.forma"
THREAD = EXAMPLES / "clover_keychain_led_hidden_clicker_v3_thread_test.forma"

HEART_WIDTH = 16.6
HEART_Y = 12.9
THREAD_MAJOR = 1.5
THREAD_ROOT = 1.12
THREAD_PITCH = 0.8


def _rdp(points: np.ndarray, tolerance: float) -> np.ndarray:
    """Simplify ONE half of the symmetric heart; mirror it afterwards."""
    if len(points) <= 2:
        return points
    a, b = points[0], points[-1]
    v = b - a
    t = np.clip(((points - a) @ v) / float(v @ v), 0, 1)
    distances = np.linalg.norm(points - (a + t[:, None] * v), axis=1)
    i = int(np.argmax(distances))
    if distances[i] <= tolerance:
        return points[[0, -1]]
    return np.vstack((_rdp(points[:i + 1], tolerance)[:-1], _rdp(points[i:], tolerance)))


def heart_profiles():
    # Same classic heart curve as Forma's heart primitive, not the old
    # LED-clipped outline. Round and mirror one half for exact symmetry.
    t = np.linspace(0, math.pi, 111)
    k = HEART_WIDTH / 32
    x = 16 * np.sin(t) ** 3 * k
    y = (13 * np.cos(t) - 5 * np.cos(2*t) - 2 * np.cos(3*t) - np.cos(4*t)) * k
    y += HEART_Y - (float(y.min()) + float(y.max())) / 2
    right = _rdp(np.column_stack((x, y)), 0.008)
    right[0, 0] = right[-1, 0] = 0
    right = np.round(right, 6)
    ring = np.vstack((right, np.column_stack((-right[-2:0:-1, 0], right[-2:0:-1, 1]))))
    signed = np.sum(ring[:, 0] * np.roll(ring[:, 1], -1) - ring[:, 1] * np.roll(ring[:, 0], -1))
    if signed < 0:
        ring = ring[::-1].copy()
    heart = mf.CrossSection([ring])
    if heart.is_empty() or heart.num_contour() != 1:
        raise ValueError("Invalid full heart")
    # Compute a rounded geometric offset, simplify only its right half, then
    # mirror. This prevents asymmetric simplification around the cusps.
    offset = heart.offset(0.30, mf.JoinType.Round, 2, 32)
    right_half = offset ^ mf.CrossSection.square([50, 100]).translate([0, -30])
    right_half = right_half.simplify(0.001)
    opening = right_half + right_half.mirror([1, 0])
    local = [[x, round(y - HEART_Y, 6)] for x, y in polygon(heart)]
    return polygon(opening), local


def ellipse_profile(rx: float, ry: float, cy: float = 0, samples: int = 64):
    # An explicitly sampled ellipse, rather than a tiny cylinder subsequently
    # stretched by 5x: Forma caps segments based on the original radius.
    return [[round(rx * math.cos(2*math.pi*i/samples), 6),
             round(cy + ry * math.sin(2*math.pi*i/samples), 6)] for i in range(samples)]


def slider_track_profile():
    # Exact 2D sweep: the oval handle, expanded by 0.25 mm in the plane,
    # translated +/- 0.6 mm. The envelope has smooth, elliptical ends.
    oval = mf.CrossSection([ellipse_profile(5.4, 2.6)])
    oval = oval.offset(0.25, mf.JoinType.Round, 2, 32).simplify(0.004)
    track = mf.CrossSection.batch_hull([oval.translate([-0.6, 11.65]), oval.translate([0.6, 11.65])])
    return polygon(track)


def _thread_points():
    # Faceted right-hand profile: 0.20 mm axial crest, 60-degree flank and a
    # rounded-off/root-flat region. There are no ISO tolerances here.
    half_flat = 0.1
    end_radius = THREAD_ROOT - 0.025
    end_angle = (half_flat + (THREAD_MAJOR - end_radius) / math.sqrt(3)) * 2 * math.pi / THREAD_PITCH
    angles = sorted(set(np.linspace(-end_angle, end_angle, 33).tolist() +
                        [-math.pi / 4, 0., math.pi / 4]))
    # Each vertex is (base x, base y, radial direction x, direction y).
    def row(radius, angle):
        c, s = math.cos(angle), math.sin(angle)
        return tuple(round(v, 7) for v in (radius*c, radius*s, c, s))
    outer = [row(THREAD_MAJOR - math.sqrt(3) * max(0., abs(a)*THREAD_PITCH/(2*math.pi) - half_flat), a)
             for a in angles]
    inner = [row(THREAD_ROOT - 0.05, a) for a in reversed(angles)]
    return outer + inner


def thread_profile(gap: float | str):
    rows = _thread_points()
    if isinstance(gap, str):
        # Expressions in Forma's numeric profile are evaluated against the
        # adjustable parameter; radial clearance is exact at all radii.
        points = []
        for x, y, cx, cy in rows:
            points.append(f"[{x:.7f}{cx:+.7f}*{gap},{y:.7f}{cy:+.7f}*{gap}]")
        return "[" + ",".join(points) + "]"
    return fmt([[round(x + cx*gap, 7), round(y + cy*gap, 7)] for x, y, cx, cy in rows])


INTRO = '''# КЛЕВЕР 45 / V3: ЦЕЛЫЕ СИММЕТРИЧНЫЕ СЕРДЦА, СКРЫТЫЕ КНОПКИ, ОВАЛ.
# ПРОТОТИП ДЛЯ ПРОБНОЙ ПЕЧАТИ, НЕ БЕЗОПАСНОЕ ИЗДЕЛИЕ И НЕ ЭЛЕКТРОСХЕМА.
# Держатель, рычаг и провода не обмерены; сцену с макетами НЕ ПЕЧАТАТЬ.
# Сердца, пружины, корпус, крышка, ползунок и винты печатаются раздельно.
# Щелчок, возврат, прочность, сборка и удержание не подтверждены печатью.
# Прогиб пружины ниже — условная картинка, не расчёт упругости или трения.
# Новая Р3×0,8 — СОБСТВЕННАЯ парная резьба, НЕ стандартный M3.
# До полной печати используйте пробник кнопки и три пробника резьбы.
# Документация: docs/clover_led_hidden_clicker_v3.md

param slider_pos=0 min=-0.6 max=0.6 step=0.6 label="Ползунок: положение (макет)" unit="мм"
param explode=0 min=0 max=14 step=14 label="Разнести крышку и винты" unit="мм"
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


def spring_lines(name: str, param: str, angle: int) -> str:
    # This is a drawn, tip-loaded cantilever. No elastic solution is implied.
    out = [f"прогиб_{name} = derive max(0, press_{param} - 0.05)",
           f"корень_{name} = box size=[1.6,3.2,1.4] at=[-5.4,15.6,1.6]"]
    xs = [*np.linspace(-4.8, 4.8, 11), 5.5]
    for i, x in enumerate(xs):
        t = min(1., (x + 4.8) / 9.6)
        factor = t*t*(3-t)/2
        out.append(f"узел_{name}_{i} = box size=[0.08,2.2,1] at=[{x:.5f},15.6,2.0 - прогиб_{name} * {factor:.7f}]")
    segments = []
    for i in range(len(xs) - 1):
        s = f"сег_{name}_{i}"
        out.append(f"{s} = hull objects=[узел_{name}_{i},узел_{name}_{i+1}]")
        segments.append(s)
    out.extend((f"пружина_{name}_мест = union [корень_{name},{','.join(segments)}]",
                f"пружина_{name} = rotate [пружина_{name}_мест] angle={angle} axis=z",
                f"color пружина_{name} #a9c6b0 rough=0.65"))
    return "\n".join(out)


def button_block(opening, heart_local):
    out = [f'''# ----------------- ЧЕТЫРЕ ОТДЕЛЬНЫЕ СКРЫТЫЕ КНОПКИ ------------------------
# Каждое отверстие — offset +0,30 мм от ЦЕЛОГО симметричного сердца.
# Плоская пружина и её путь установки находятся под силуэтом сердца.
карман_сердца_мест = extrude profile={fmt(opening)} height=1.5
карман_сердца_мест = translate [карман_сердца_мест] offset=[0,0,3.0]
# Пружина вставляется со сдвигом +1,9 мм, затем сдвигается влево под полки.
ход_пружины_мест = box size=[12.6,2.5,2.65] at=[1.25,15.55,0.5]
гнездо_корня_мест = box size=[3.9,3.6,1.65] at=[-4.45,15.6,1.45]
ход_фиксатора_мест = box size=[1.0,0.9,4.0] at=[-3.9,17.0,0.5]
направляющая_л = box size=[2,2,5.05] at=[-5.2,18.7,-1.45]
зацеп_гнездо_л = box size=[2.6,1.8,1.75] at=[-5.2,18.7,-3.05]
направляющая_п = box size=[2,2,5.05] at=[5.2,18.7,-1.45]
зацеп_гнездо_п = box size=[2.6,1.8,1.75] at=[5.2,18.7,-3.05]
ход_щелчка = box size=[1.4,1.2,6.3] at=[3.1,19.05,-2.7]
механика_вырез_мест = union [карман_сердца_мест,ход_пружины_мест,гнездо_корня_мест,ход_фиксатора_мест,направляющая_л,направляющая_п,зацеп_гнездо_л,зацеп_гнездо_п,ход_щелчка]
# Две закреплённые полки над Т-корнем, под колпачком; печать и опоры проверить.
полка_нижняя = box size=[2,1.2,0.45] at=[-5.4,13.9,3.10]
полка_верхняя = box size=[2,1.2,0.45] at=[-5.4,17.3,3.10]
опора_нижняя = box size=[2,0.55,0.65] at=[-5.4,13.575,2.90]
опора_верхняя = box size=[2,0.55,0.65] at=[-5.4,17.625,2.90]
полки_мест = union [полка_нижняя,полка_верхняя,опора_нижняя,опора_верхняя]
# Малая намеренная интерференция зубца и гребня требует упругого изгиба.
гребень_низ = box size=[0.08,1.1,0.02] at=[2.39,19.05,-1.40]
гребень_верх = box size=[0.08,1.1,0.02] at=[2.39,19.05,-1.02]
гребень_вершина = box size=[0.08,1.1,0.02] at=[2.84,19.05,-1.10]
гребень_мест = hull objects=[гребень_низ,гребень_вершина,гребень_верх]
''']
    for d, _, angle, _ in KEYS:
        out.extend((f"рез_кнопка_{d} = rotate [механика_вырез_мест] angle={angle} axis=z",
                    f"гребень_{d} = rotate [гребень_мест] angle={angle} axis=z",
                    f"полки_{d} = rotate [полки_мест] angle={angle} axis=z"))
    out.append(f'''
# Толщина колпачка 1,30 мм; видимый верх на 1,15 мм выше лица корпуса.
сердце_низ = extrude profile={fmt(heart_local)} height=1.05
сердце_низ = translate [сердце_низ] offset=[0,{HEART_Y},4.05]
сердце_скос_заг = extrude profile={fmt(heart_local)} height=0.25 scale_top=0.97
сердце_скос = translate [сердце_скос_заг] offset=[0,{HEART_Y},5.10]
сердце_заг = union [сердце_низ,сердце_скос]
# Снизу выемка под полки: в этом месте остаётся около 0,69 мм кожи.
сердце_корень_люфт = box size=[2.4,5.0,1.66] at=[-5.4,15.6,3.0]
сердце_оболочка = difference [сердце_заг,сердце_корень_люфт]
пята = box size=[0.6,1.8,1.05] at=[5.2,15.6,3.05]
фиксатор_сердца = box size=[0.45,0.5,2.35] at=[-3.9,17.0,1.75]
''')
    clips = (
        ("л", [[-5.5,4.75],[-5.5,-0.7],[-6.3,-1.5],[-5.5,-1.7],[-4.9,-1.7],[-4.9,4.75]], 18.7),
        ("п", [[4.9,4.75],[4.9,-1.7],[5.5,-1.7],[6.3,-1.5],[5.5,-0.7],[5.5,4.75]], 18.7),
        ("щелчка", [[3.0,4.75],[3.0,-0.55],[2.75,-0.8],[3.0,-0.85],[3.0,-1.45],[3.6,-1.45],[3.6,4.75]], 19.05),
    )
    for side, profile, cy in clips:
        out.extend((f"ножка_{side}_проф = extrude profile={fmt(profile)} height=1",
                    f"ножка_{side}_пов = rotate [ножка_{side}_проф] angle=90 axis=x",
                    f"ножка_{side} = translate [ножка_{side}_пов] offset=[0,{cy+0.5},0]"))
    out.append('''сердце_мест = union [сердце_оболочка,пята,фиксатор_сердца,ножка_л,ножка_п,ножка_щелчка]
сердце_мест = simplify [сердце_мест] tolerance=0.00001
''')
    for d, param, angle, color in KEYS:
        out.extend((f"лист_{d}_смещ = translate [сердце_мест] offset=[0,0,-press_{param}]",
                    f"лист_{d} = rotate [лист_{d}_смещ] angle={angle} axis=z",
                    f"color лист_{d} {color} rough=0.58", spring_lines(d, param, angle)))
    return "\n".join(out)


def female_block():
    return f'''# ПАРНАЯ НЕСТАНДАРТНАЯ Р3×0,8: диаметр винта 3 мм, шаг 0,8 мм.
# thread_gap добавляется к радиусу каждого профиля; по умолчанию 0,20 мм.
# Изменяйте его после печати трёх пробников; экспортированный 3MF статичен.
резьба_внутр_гребень = extrude profile={thread_profile('thread_gap')} height=5.6 twist=2520 divisions=112
резьба_внутр_серд = cylinder radius=1.12+thread_gap height=5.6 segments=96 detail=5
резьба_внутр_резец = union [резьба_внутр_гребень,резьба_внутр_серд]
резьба_корпус_лев = translate [резьба_внутр_резец] offset=[-15.6,0,-11.6]
резьба_корпус_прав = translate [резьба_внутр_резец] offset=[15.6,0,-11.6]
вход_резьбы_лев = cylinder radius=1.9 r2=1.12+thread_gap height=0.45 segments=64 at=[-15.6,0,-11.31]
вход_резьбы_прав = cylinder radius=1.9 r2=1.12+thread_gap height=0.45 segments=64 at=[15.6,0,-11.31]
защита_винта_лев = cylinder radius=2.8 height=7.3 segments=96 at=[-15.6,0,-11.4]
защита_винта_прав = cylinder radius=2.8 height=7.3 segments=96 at=[15.6,0,-11.4]'''


def slider_slot_block():
    return f'''# Овальное отверстие; монтажный буртик тоже овальный и вводится с поворотом.
щель_овал = extrude profile={fmt(ellipse_profile(1.9, 1.5, 11.65))} height=1.8
щель_мест = translate [щель_овал] offset=[0,0,-13]
щель = translate [щель_мест] offset=[0,2.15,0]
# Контур дорожки — огибающая овальной ручки при ходе ±0,6 с зазором 0,25 мм.
дорожка_проф = extrude profile={fmt(slider_track_profile())} height=0.31
дорожка_мест = translate [дорожка_проф] offset=[0,0,-12.92]
дорожка = translate [дорожка_мест] offset=[0,2.15,0]'''


SLIDER = f'''# -------------------- ЦЕЛЬНЫЙ ОВАЛЬНЫЙ ПОЛЗУНОК ----------------------------
# Ручка 10,8×5,2 мм, гладкий овал; буртик и сквозная щель согласованы.
# Одна деталь; реальный рычажок держателя НЕ измерен.
вилка_заг = box size=[2.3,1.1,3.10] at=[0,11.2,-10.45]
вилка_проём = box size=[1.2,1.3,1.8] at=[0,11.2,-9.0]
вилка = difference [вилка_заг,вилка_проём]
шток = cylinder radius=1.1 height=2.75 segments=64 at=[0,11.65,-13.05]
раструб_низ = cylinder radius=1.1 height=0.02 segments=64 at=[0,11.65,-12.35]
буртик_низ = cylinder radius=1.2 height=0.02 segments=64 at=[0,11.65,-11.35]
раструб = hull objects=[раструб_низ,буртик_низ]
буртик_овал = extrude profile={fmt(ellipse_profile(1.3, 1.7, 11.65))} height=0.2
буртик_верх = translate [буртик_овал] offset=[0,0,-10.35]
буртик = hull objects=[буртик_низ,буртик_верх]
ручка_овал = extrude profile={fmt(ellipse_profile(5.4, 2.6, 11.65))} height=1.4
ручка_болванка = translate [ручка_овал] offset=[0,0,-14.1]
насечка1 = box size=[0.42,2.8,0.28] at=[-4.1,11.65,-14.11]
насечка2 = box size=[0.42,2.8,0.28] at=[-3.3,11.65,-14.11]
насечка3 = box size=[0.42,2.8,0.28] at=[-2.5,11.65,-14.11]
насечка4 = box size=[0.42,2.8,0.28] at=[2.5,11.65,-14.11]
насечка5 = box size=[0.42,2.8,0.28] at=[3.3,11.65,-14.11]
насечка6 = box size=[0.42,2.8,0.28] at=[4.1,11.65,-14.11]
ползунок_заг = union [ручка_болванка,шток,раструб,буртик,вилка]
ползунок_мест = difference [ползунок_заг,насечка1,насечка2,насечка3,насечка4,насечка5,насечка6]
ползунок_сдвиг = translate [ползунок_мест] offset=[drive_pos,0,0]
ползунок = translate [ползунок_сдвиг] offset=[0,2.15,0]
color ползунок #8fd6a3 rough=0.5'''


def screw_block():
    return f'''# Собственный печатный винт Р3×0,8; 6 мм с головкой, 6 витков.
# Не подходит к стандартной M3. Шлиц и прочность проверить реальной печатью.
резьба_наруж_гребень = extrude profile={thread_profile(0.0)} height=4.8 twist=2160 divisions=96
резьба_наруж_серд = cylinder radius=1.12 height=4.8 segments=96 detail=5
резьба_наруж_заг = union [резьба_наруж_гребень,резьба_наруж_серд]
# Плавный заход на кончике длиной 0,4 мм; ничего не добавляется к резьбе.
ограничение_основа = cylinder radius=1.55 height=4.4 segments=96 detail=5
ограничение_конец = cylinder radius=1.55 r2=1.0 height=0.4 segments=96 detail=5 at=[0,0,4.4]
ограничение_всего = union [ограничение_основа,ограничение_конец]
резьба_скошена = intersect [резьба_наруж_заг,ограничение_всего]
резьба_наруж = translate [резьба_скошена] offset=[0,0,-11.6]
головка_обод = cylinder radius=2.25 height=0.3 segments=64 detail=5 at=[0,0,-12.8]
головка_конус = cylinder radius=2.25 r2=1.5 height=0.9 segments=64 detail=5 at=[0,0,-12.5]
винт_заг = union [головка_обод,головка_конус,резьба_наруж]
шлиц1 = box size=[2.7,0.7,0.71] at=[0,0,-12.81]
шлиц2 = box size=[0.7,2.7,0.71] at=[0,0,-12.81]
винт_Р3_мест = difference [винт_заг,шлиц1,шлиц2]
винт_левый = translate [винт_Р3_мест] offset=[-15.6,0,0]
винт_правый = translate [винт_Р3_мест] offset=[15.6,0,0]
color винт_левый #c2cfca material=plastic rough=0.4
color винт_правый #c2cfca material=plastic rough=0.4'''


def assembly_content(old: str):
    opening, heart = heart_profiles()
    text = INTRO + old[old.index("# ----------------- КОНТУР"):]
    text = replace_once(text, "корпус_середина = extrude profile=контур height=15.72",
                        "корпус_середина = extrude profile=контур height=16.52")
    text = replace_once(text, "корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,3.1]",
                        "корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,3.9]")
    text = replace_block(text, "# ----------------- 4 ОТДЕЛЬНЫЕ", "# Вертикальный макет",
                         button_block(opening, heart))
    # Narrow the wire chamber in X only. Its depth and Y envelope (including
    # the conditional wire loops) stay unchanged. Real components are unknown.
    text = replace_once(text, "камера_блок = box size=[11,4,7.4]", "камера_блок = box size=[10.4,4,7.4]")
    text = replace_once(text, "камера_круг = cylinder radius=5.5 height=7.4 segments=96 at=[0,11.3,-11.4]",
                        "камера_круг_заг = cylinder radius=5.5 height=7.4 segments=96 at=[0,11.3,-11.4]\n"
                        "камера_круг = scale [камера_круг_заг] factor=[0.945454545,1,1]")
    text = replace_once(text, "LED_сквозное = cylinder radius=2.65 height=8.0",
                        "LED_сквозное = cylinder radius=2.65 height=8.4")
    text = replace_block(text, "# ПРАВАЯ резьба M2×0,4", "# Облегчения", female_block())
    # Increase front skin by 0.8 mm for concealed spring-root retainers.
    text = text.replace("at=[0,21.4,-6.35]", "at=[0,21.4,-5.95]")
    text = text.replace("at=[0,25,-6.35]", "at=[0,25,-5.95]")
    text = text.replace("at=[0,25,-6.45]", "at=[0,25,-6.05]")
    text = text.replace("# Ушко по X=0 И по середине толщины новой оболочки: (-12,9+3,4)/2=-4,75.",
                        "# Ушко по оси и по середине толщины: (-12,9+4,2)/2=-4,35.")
    line = next(line for line in text.splitlines() if line.startswith("корпус_клевера = union "))
    text = replace_once(text, line, line[:-1] + "," + ",".join(f"полки_{d}" for d, _, _, _ in KEYS) + "]")
    for side, x in (("лев", -15.6), ("прав", 15.6)):
        for name, replacement in (
            (f"отв_крышки_{side}", f"cylinder radius=1.8 height=1.8 segments=64 at=[{x},0,-13]"),
            (f"зенк_{side}_обод", f"cylinder radius=2.55 height=0.4 segments=64 at=[{x},0,-13]"),
            (f"зенк_{side}_конус", f"cylinder radius=2.55 r2=1.8 height=0.9 segments=64 at=[{x},0,-12.6]"),
        ):
            old_line = next(line for line in text.splitlines() if line.startswith(f"{name} = "))
            text = replace_once(text, old_line, f"{name} = {replacement}")
    text = replace_block(text, "# Щель 3,8×3,0", "стрелка_лев_контур = contour2d", slider_slot_block())
    text = replace_block(text, "# -------------------- ЦЕЛЬНЫЙ ПРЯМОЙ ПОЛЗУНОК", "# 12 оборотов,", SLIDER)
    text = replace_block(text, "# 12 оборотов,", "# ----------------------- Условная электроника", screw_block())
    return text


def plate_content(assembly: str):
    lines = ['''# V3: ВСЕ ДЕТАЛИ ОТДЕЛЬНО, ВКЛЮЧАЯ ПРУЖИНЫ И ОПЫТНЫЕ ВИНТЫ.
# Нет электроники; сначала печатать пробники. Резьба по умолчанию 0,20 мм.
# Корпус и сердечки лицом вниз; под ушком и в механизмах могут понадобиться опоры.
''' + fixed_plate_prefix(assembly), "# ---------------- ДЕТАЛИ НА СТОЛЕ -----------------------"]
    lines.extend(f"hide {name}" for name in HIDDEN)
    for d, _, _, _ in KEYS:
        lines.extend((f"hide лист_{d}", f"hide пружина_{d}"))
    lines.extend(("на_столе_корпус = rotate [корпус_клевера] angle=180 axis=x",
                  "на_столе_корпус = translate [на_столе_корпус] offset=[27,33,4.2]",
                  "на_столе_крышка = translate [крышка_клевера] offset=[78,32,12.8]",
                  "на_столе_ползунок = translate [ползунок] offset=[75,44.2,14.1]",
                  "на_столе_винт1 = translate [винт_левый] offset=[105.6,58,12.8]",
                  "на_столе_винт2 = translate [винт_правый] offset=[79.4,58,12.8]"))
    for (d, _, _, color), (x, y) in zip(KEYS, ((110, 14), (130, 14), (110, 35), (130, 35))):
        lines.extend((f"печать_сердце_{d}_низ = rotate [сердце_мест] angle=180 axis=x",
                      f"на_столе_сердце_{d} = translate [печать_сердце_{d}_низ] offset=[{x},{y+HEART_Y},5.35]",
                      f"color на_столе_сердце_{d} {color} rough=0.58"))
    for (d, _, _, _), (x, y) in zip(KEYS, ((110, 55), (130, 55), (110, 63), (130, 63))):
        lines.extend((f"печать_пружина_{d}_низ = rotate [пружина_{d}_мест] angle=180 axis=x",
                      f"на_столе_пружина_{d} = translate [печать_пружина_{d}_низ] offset=[{x+0.33},{y+15.6},3.0]",
                      f"color на_столе_пружина_{d} #a9c6b0 rough=0.65"))
    return "\n".join(lines) + "\n"


def button_content(assembly: str):
    lines = ['''# V3: ПРОБНИК ОДНОЙ КНОПКИ, ВЫРЕЗАН ИЗ НАСТОЯЩЕГО КОРПУСА.
# Отдельные фрагмент, сердечко и пружина. Только проверка формы/посадки.
# Ориентация фрагмента и колпачка как у полного набора; опоры проверить.
''' + fixed_plate_prefix(assembly), "# ---------------- ПРОБНИК КНОПКИ -----------------------"]
    lines.extend(f"hide {name}" for name in (*HIDDEN, "крышка_клевера", "ползунок", "винт_левый", "винт_правый"))
    for d, _, _, _ in KEYS:
        if d != "верх":
            lines.extend((f"hide лист_{d}", f"hide пружина_{d}"))
    lines.extend(("граница_пробника = box size=[23.6,19.2,7.5] at=[0,13.5,-3.3]",
                  "фрагмент_пробника = intersect [корпус_клевера,граница_пробника]",
                  "фрагмент_пробника_низ = rotate [фрагмент_пробника] angle=180 axis=x",
                  "на_столе_фрагмент = translate [фрагмент_пробника_низ] offset=[14,27,4.2]",
                  "сердце_пробник_низ = rotate [лист_верх] angle=180 axis=x",
                  f"на_столе_сердце = translate [сердце_пробник_низ] offset=[42,{14+HEART_Y},5.35]",
                  "пружина_пробник_низ = rotate [пружина_верх] angle=180 axis=x",
                  "на_столе_пружина = translate [пружина_пробник_низ] offset=[42.33,45.6,3.0]"))
    return "\n".join(lines) + "\n"


def thread_content():
    lines = ['''# V3: ТРИ ПРОБНИКА ПАРНОЙ НЕСТАНДАРТНОЙ РЕЗЬБЫ Р3×0,8.
# Каждый блок и каждый винт — отдельная деталь; НЕ печатать собранными.
# На блоках 1/2/3 черты: радиальные зазоры 0,15 / 0,20 / 0,25 мм.
# У полного корпуса по умолчанию 0,20 мм; настройте thread_gap по пробнику.
# Отверстия блоков ориентированы как в корпусе на столе (открыты вверх).
# Физическая работоспособность, прочность и безопасность не подтверждены.
''', screw_block(), "hide винт_левый", "hide винт_правый"]
    for idx, (x, gap) in enumerate(((5, .15), (15, .20), (25, .25)), start=1):
        tag = f"{idx}"
        lines.extend((f"проба_гребень_{tag} = extrude profile={thread_profile(gap)} height=5.6 twist=2520 divisions=112",
                      f"проба_серд_{tag} = cylinder radius={THREAD_ROOT+gap:.3f} height=5.6 segments=96 detail=5",
                      f"проба_резец_{tag} = union [проба_гребень_{tag},проба_серд_{tag}]",
                      f"проба_резец_перев_{tag} = rotate [проба_резец_{tag}] angle=180 axis=x",
                      f"проба_резец_мест_{tag} = translate [проба_резец_перев_{tag}] offset=[{x},5,6.81]",
                      f"проба_вход_{tag} = cylinder radius={THREAD_ROOT+gap:.3f} r2=1.9 height=0.45 segments=64 at=[{x},5,6.07]",
                      f"проба_куб_{tag} = box size=[6.5,6.5,6.5] at=[{x},5,0]"))
        marks = []
        for j in range(idx):
            name = f"метка_{tag}_{j}"
            mx = x + (j - (idx - 1)/2) * 0.65
            lines.append(f"{name} = box size=[0.4,0.65,0.41] at=[{mx:.3f},2.45,6.1]")
            marks.append(name)
        lines.extend((f"на_столе_блок_{tag} = difference [проба_куб_{tag},проба_резец_мест_{tag},проба_вход_{tag},{','.join(marks)}]",
                      f"на_столе_винт_{tag} = translate [винт_Р3_мест] offset=[{x},16,12.8]"))
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    assembly = assembly_content(V2.read_text(encoding="utf-8"))
    outputs = {ASSEMBLY: assembly, PLATE: plate_content(assembly),
               BUTTON: button_content(assembly), THREAD: thread_content()}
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
