"""Generate the *experimental*, inset-lid clover and a one-button fit coupon.

The v1 threaded prototype remains unchanged.  Four printed cantilever pieces
are installed into side-entry root slots, followed by four separately printed
captured heart caps. A small interference in a clip/ridge is INTENTIONAL: it
is a candidate tactile detent, not a simulated or physically verified click.
The moving flexures in the assembly are a simple drawn cantilever curve, not
finite-element analysis. The screws are the v1 ISO-like faceted M2 x 0.4
models, with the axes moved inboard. Nothing here establishes a safe product.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

import manifold3d as mf
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forma.run import build  # noqa: E402
from make_clover_led_threaded_prototype import (  # noqa: E402
    ASSEMBLY as V1, HIDDEN, fmt, replace_block, replace_once, wire,
)

ASSEMBLY = ROOT / "examples" / "clover_keychain_led_inset_clicker_prototype.forma"
PLATE = ROOT / "examples" / "clover_keychain_led_inset_clicker_print_plate.forma"
COUPON = ROOT / "examples" / "clover_keychain_led_one_clicker_test.forma"
MARKER = "# ---------------------------- Виды"
CENTER_Y = 11.052632
KEYS = (
    ("верх", "top", 0, "#66d976"),
    ("право", "right", -90, "#f5c84c"),
    ("низ", "bottom", 180, "#eb6b83"),
    ("лево", "left", 90, "#41bfd0"),
)


def polygon(section: mf.CrossSection) -> list[list[float]]:
    contours = section.to_polygons()
    if len(contours) != 1:
        raise ValueError(f"Expected one solid contour, got {len(contours)}")
    p = np.asarray(contours[0], dtype=float)
    signed = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1))
    if signed < 0:
        p = p[::-1]
    return [[round(float(x), 6), round(float(y), 6)] for x, y in p]


def geometry_profiles(old: str):
    result = build(old, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    pts = result.scene.contours["контур"].sample()
    outline = mf.CrossSection([pts[::-1].copy()])
    if outline.is_empty():
        raise ValueError("Empty clover contour")
    # Make the inset and the fit gap with geometric 2D offsets, not a uniform
    # scale, to keep a nearly uniform reveal around the curved clover.
    def inset(amount):
        return polygon(outline.offset(-amount, mf.JoinType.Round, 2.0, 32))
    heart_script = f'''h = heart width=17.4 depth=1.3 plane=flat at=[0,{CENTER_Y},0]
w = heart width=15.789474 depth=1.3 plane=flat at=[0,{CENTER_Y},0]
p = cylinder radius=4.85 height=2 segments=96 detail=3 at=[0,0,0]
'''
    hearts = build(heart_script, analyze_model=False)
    if not hearts.ok:
        raise ValueError(hearts.error)
    # Simplify the 2D heart outlines *before* extrusion/booleans. The built-in
    # curves contain very closely spaced vertices; some Cura versions weld
    # vertices within 0.03 mm and reported coplanar overlapping faces. This
    # changes the outline by a few microns, not the fit of the moving clips.
    full = hearts.scene.objects["h"].manifold.slice(0.7).simplify(0.01)
    weight = hearts.scene.objects["w"].manifold.slice(0.7).simplify(0.005)
    clipped = full - hearts.scene.objects["p"].manifold.slice(0.7)
    # Offset the *same* simplified heart used for the cap to maintain the
    # nominal 0.30 mm gap. Clean microsegments left by the round offset.
    opening = clipped.offset(0.30, mf.JoinType.Round, 2.0, 32).simplify(0.001)
    local = lambda section: [[x, round(y - CENTER_Y, 6)] for x, y in polygon(section)]
    return inset(1.20), inset(1.50), inset(1.00), polygon(opening), local(full), local(weight)


INTRO = '''# КЛЕВЕР 45 V2: УТОПЛЕННАЯ КРЫШКА, ЦЕЛЬНЫЙ ПОЛЗУНОК, 4 ОПЫТНЫЕ КНОПКИ.
# ПРОТОТИП ДЛЯ ПРОБНОЙ ПЕЧАТИ, НЕ БЕЗОПАСНОЕ ИЗДЕЛИЕ И НЕ ЭЛЕКТРОСХЕМА.
# Держатель/выключатель/провода не обмерены. Сцену с макетами НЕ ПЕЧАТАТЬ.
# Форма щелчка — намеренное малое пересечение лапки и гребня: нужны упругая
# деформация и реальная проверка. Автовозврат, звук, ресурс НЕ подтверждены.
# Изгиб пружины на виде — приблизительная нарисованная геометрия, не FEM.
# Для сборки, ограничений, печати и пробника: docs/clover_led_inset_clicker_prototype.md
# Раскладка и испытательный фрагмент — отдельные файлы; без гаек/вставок.

param slider_pos=0 min=-0.6 max=0.6 step=0.6 label="Ползунок: положение (макет)" unit="мм"
param explode=0 min=0 max=14 step=14 label="Разнести крышку и винты" unit="мм"
param press_top=0 min=0 max=1 step=0.1 label="Нажать верхнее сердце (схема)" unit="мм"
param press_right=0 min=0 max=1 step=0.1 label="Нажать правое сердце (схема)" unit="мм"
param press_bottom=0 min=0 max=1 step=0.1 label="Нажать нижнее сердце (схема)" unit="мм"
param press_left=0 min=0 max=1 step=0.1 label="Нажать левое сердце (схема)" unit="мм"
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
    # This cubic line is a visualization of a tip-loaded cantilever. It does
    # not solve elasticity, the clip's bending, the snap, forces or fatigue.
    out = [f"прогиб_{name} = derive max(0, press_{param} - 0.05)",
           f"корень_{name} = box size=[1.7,4.2,1.4] at=[-9.2,14.4,1.6]"]
    # The flat pad contacts the last ~1 mm of the beam.  Clip the illustrated
    # displacement at that contact, rather than letting an undeformed pad
    # penetrate the idealized curved beam. This remains only a kinematic sketch.
    xs = [*np.linspace(-8.55, 4.8, 12), 5.75]
    for i, x in enumerate(xs):
        t = min(1.0, (x + 8.55) / 13.35)
        factor = t*t*(3-t)/2
        out.append(f"узел_{name}_{i} = box size=[0.08,3,1.4] at=[{x:.5f},14.4,1.6 - прогиб_{name} * {factor:.7f}]")
    segments = []
    for i in range(len(xs)-1):
        key = f"сег_{name}_{i}"
        out.append(f"{key} = hull objects=[узел_{name}_{i},узел_{name}_{i+1}]")
        segments.append(key)
    out.extend((f"пружина_{name}_мест = union [корень_{name},{','.join(segments)}]",
                f"пружина_{name} = rotate [пружина_{name}_мест] angle={angle} axis=z",
                f"color пружина_{name} #a9c6b0 rough=0.65"))
    return "\n".join(out)


def face_block(contour: str, opening, heart_local, rear_opening, mouth) -> str:
    lines = [f'''# ----------------- КОНТУР, МЯГКИЕ ФАСКИ И ПОСАДКИ -----------------------
{contour}
# Наружные фаски только на торцевых кромках; резьбовые зоны не обрабатываются.
корпус_середина = extrude profile=контур height=15.72
корпус_середина = translate [корпус_середина] offset=[0,0,-12.61]
корпус_низ_клин = extrude profile=контур height=0.3 scale_top=1.01010101
корпус_низ_клин = scale [корпус_низ_клин] factor=[0.99,0.99,1]
корпус_низ_клин = translate [корпус_низ_клин] offset=[0,0,-12.9]
корпус_лицо_клин = extrude profile=контур height=0.3 scale_top=0.99
корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,3.1]
заготовка_корпуса = union [корпус_середина,корпус_низ_клин,корпус_лицо_клин]
# Внутреннее гнездо крышки: отступ 1,20 от контура; зев шире ещё на ~0,2.
контур_гнезда_крышки = extrude profile={fmt(rear_opening)} height=1.62
гнездо_крышки = translate [контур_гнезда_крышки] offset=[0,0,-12.91]
раструб_гнезда_заг = extrude profile={fmt(mouth)} height=0.31 scale_top=0.99
раструб_гнезда = translate [раструб_гнезда_заг] offset=[0,0,-12.91]

# ----------------- 4 ОТДЕЛЬНЫЕ КНОПКИ, 4 ПЛАСТИКОВЫЕ ПРУЖИНЫ -------------
# Отверстие — точный 2D offset +0,30 мм от контура неподвижного колпачка.
карман_сердца_мест = extrude profile={fmt(opening)} height=2.7
карман_сердца_мест = translate [карман_сердца_мест] offset=[0,0,1.6]
# Карман под упругую балку; 0,90 мм от его дна до верха канала проводов.
ход_пружины_мест = box size=[15.2,3.4,3.05] at=[-1.5,14.4,0.50]
# Широкая часть Т-образного корня вставляется сбоку под две полки.
гнездо_корня_мест = box size=[2.4,4.6,1.65] at=[-9.15,14.4,1.45]
ход_фиксатора_мест = box size=[1.05,1.1,2.9] at=[-7.95,16.4,0.75]
# Два направляющих кармана. Внизу они расширены под удерживающие зацепы.
''']
    for side, x in (("л", -6.8), ("п", 6.8)):
        lines.append(f"направляющая_{side} = box size=[2.2,2,5.05] at=[{x},17.3,-1.45]")
        lines.append(f"зацеп_гнездо_{side} = box size=[3.4,2.4,1.61] at=[{x},17.3,-3.05]")
    lines.append('''# Отдельная тонкая лапка щелчка, не совмещённая с двумя монтажными зацепами.
ход_щелчка = box size=[1.8,1.2,6.3] at=[4.3,18.45,-2.7]
механика_вырез_мест = union [карман_сердца_мест,ход_пружины_мест,гнездо_корня_мест,ход_фиксатора_мест,направляющая_л,направляющая_п,зацеп_гнездо_л,зацеп_гнездо_п,ход_щелчка]
# Пологий обратный склон гребня уменьшает сопротивление возврату.
гребень_низ = box size=[0.08,1.1,0.02] at=[3.39,18.45,-1.40]
гребень_верх = box size=[0.08,1.1,0.02] at=[3.39,18.45,-1.02]
гребень_вершина = box size=[0.08,1.1,0.02] at=[3.84,18.45,-1.10]
гребень_мест = hull objects=[гребень_низ,гребень_вершина,гребень_верх]
''')
    for direction, _param, angle, _color in KEYS:
        lines.extend((f"рез_кнопка_{direction} = rotate [механика_вырез_мест] angle={angle} axis=z",
                      f"гребень_{direction} = rotate [гребень_мест] angle={angle} axis=z"))
    lines.append(f'''
# Верх колпачка на 1,15 мм выше лица. Верхняя фаска ~0,25 мм.
# Контур упрощён до 0,01 мм до выдавливания; паз построен из того же контура.
сердце_низ = extrude profile={fmt(heart_local)} height=1.05
сердце_низ = translate [сердце_низ] offset=[0,{CENTER_Y},3.25]
сердце_скос_заг = extrude profile={fmt(heart_local)} height=0.25 scale_top=0.97
сердце_скос = translate [сердце_скос_заг] offset=[0,{CENTER_Y},4.30]
сердце_заг = union [сердце_низ,сердце_скос]
защита_LED = cylinder radius=4.85 height=4 segments=96 detail=3 at=[0,0,1.5]
# Полость снизу позволяет балке изгибаться; над ней остаётся ~0,45 мм кожи.
сердце_канал = box size=[13.6,3.5,0.90] at=[-2.2,14.4,3.20]
сердце_корень_люфт = box size=[3.1,4.8,0.90] at=[-9,14.4,3.20]
сердце_оболочка = difference [сердце_заг,защита_LED,сердце_канал,сердце_корень_люфт]
# Снизу одна опора нажимает свободный конец печатной пружины.
пята = box size=[0.8,2.4,0.25] at=[5.35,14.4,3.05]
# Выступ не даёт корню пружины выйти из паза и ограничивает ход в 1 мм.
фиксатор_сердца = box size=[0.55,0.6,2.45] at=[-7.95,16.4,1.75]
''')
    # Build each complete clip as ONE x/z polygon extruded along y.  Besides
    # being editable, this avoids coincident box/hull faces and microscopic
    # collapsed triangles at the tooth roots in STL/3MF export.
    # The tooth and barb grow no faster than 45 degrees when the cap is
    # printed face-down. A separate detent leg lets the two barb legs flex
    # inward during installation without also having to pass the click ridge.
    left_clip = [[-7.1, 3.3], [-7.1, -0.70], [-8.1, -1.70],
                 [-7.1, -1.90], [-6.5, -1.90], [-6.5, 3.3]]
    right_clip = [[6.5, 3.3], [6.5, -1.90], [7.1, -1.90],
                  [8.1, -1.70], [7.1, -0.70], [7.1, 3.3]]
    detent_clip = [[4.0, 3.3], [4.0, -0.55], [3.75, -0.80],
                   [4.0, -0.85], [4.0, -1.45], [4.6, -1.45], [4.6, 3.3]]
    for side, profile, center_y in (("л", left_clip, 17.3), ("п", right_clip, 17.3),
                                    ("щелчка", detent_clip, 18.45)):
        lines.extend((f"ножка_{side}_проф = extrude profile={fmt(profile)} height=1",
                      f"ножка_{side}_пов = rotate [ножка_{side}_проф] angle=90 axis=x",
                      f"ножка_{side} = translate [ножка_{side}_пов] offset=[0,{center_y + 0.5},0]"))
    lines.append('''сердце_мест = union [сердце_оболочка,пята,фиксатор_сердца,ножка_л,ножка_п,ножка_щелчка]
# Убрать численные микрорёбра (точность 0,00001 мм), а не изменять посадку.
сердце_мест = simplify [сердце_мест] tolerance=0.00001
''')
    for direction, param, angle, color in KEYS:
        lines.extend((f"лист_{direction}_смещ = translate [сердце_мест] offset=[0,0,-press_{param}]",
                      f"лист_{direction} = rotate [лист_{direction}_смещ] angle={angle} axis=z",
                      f"color лист_{direction} {color} rough=0.58",
                      spring_lines(direction, param, angle)))
    return "\n".join(lines)


def assembly_content(old: str) -> str:
    (rear_opening, lid_profile, mouth, opening, heart_local, weight_local) = geometry_profiles(old)
    contour = next(line for line in old.splitlines() if line.startswith("контур = contour2d "))
    text = INTRO + old[old.index("# ---------------- Симметричный"):]
    text = replace_block(text, "# ---------------- Симметричный", "# Вертикальный макет",
                         face_block(contour, opening, heart_local, rear_opening, mouth))
    # Use the simplified 2D heart for the four internal lightening cavities as
    # well; this avoids dense cusp vertices at their horizontal CSG surfaces.
    for direction, _, _, _ in KEYS:
        original = (f"вес_{direction}_мест = heart width=15.789474 depth=6.8 "
                    f"plane=flat at=[0,{CENTER_Y},-11.4]")
        replacement = (f"вес_{direction}_мест = extrude profile={fmt(weight_local)} height=6.8\n"
                       f"вес_{direction}_мест = translate [вес_{direction}_мест] offset=[0,{CENTER_Y},-11.4]")
        text = replace_once(text, original, replacement)
    # Move only exact 3D screw-axis coordinates, not numbers such as 17.2512
    # inside the original sampled wire paths. Fail if the source layout changes.
    text, moved = re.subn(r"(?<=\[)(-?)17\.25(?=,0,)", r"\g<1>16.0", text)
    if moved != 14:
        raise ValueError(f"Expected 14 screw-axis coordinates, found {moved}")
    text = replace_once(text, "D_прямой = box size=[23.6,19.8,7.4] at=[0,0.3,-11.4]",
                        "D_прямой = box size=[23.6,19.8,6.35] at=[0,0.3,-11.4]")
    text = replace_once(text, "D_круг = cylinder radius=11.8 height=7.4 segments=96 at=[0,-9.6,-11.4]",
                        "D_круг = cylinder radius=11.8 height=6.35 segments=96 at=[0,-9.6,-11.4]")
    # Lower only the FRONT channel ceiling; wire mockups still have clearance.
    for part in ("лицевой_канал_прямой = box size=[10,14,4.2]",
                 "лицевой_канал_начало = cylinder radius=5 height=4.2",
                 "лицевой_канал_конец = cylinder radius=5 height=4.2"):
        text = replace_once(text, part, part.replace("4.2", "3.7"))
    text = replace_once(text, "LED_сквозное = cylinder radius=2.65 height=7.3",
                        "LED_сквозное = cylinder radius=2.65 height=8.0")
    body_line = next(line for line in text.splitlines() if line.startswith("корпус_черновик = difference "))
    body_line_new = body_line.replace("рез_лист_верх,рез_лист_право,рез_лист_низ,рез_лист_лево,", "")
    body_line_new = body_line_new[:-1] + ",гнездо_крышки,раструб_гнезда," + ",".join(
        f"рез_кнопка_{d}" for d, _, _, _ in KEYS) + "]"
    text = replace_once(text, body_line, body_line_new)
    lug = '''# Ушко по X=0 И по середине толщины новой оболочки: (-12,9+3,4)/2=-4,75.
мостик_ушка = box size=[5.4,7.8,3.2] at=[0,21.4,-6.35]
край_ушка = cylinder radius=5 height=3.2 segments=96 at=[0,25,-6.35]
ушко_заг = union [мостик_ушка,край_ушка]
отверстие_ушка = cylinder radius=2.5 height=3.4 segments=96 at=[0,25,-6.45]
ушко = difference [ушко_заг,отверстие_ушка]
корпус_клевера = union [корпус_черновик,ушко,гребень_верх,гребень_право,гребень_низ,гребень_лево]
color корпус_клевера #185b3a rough=0.58'''
    text = replace_block(text, "# Ушко и отверстие", "# ---------------- КРЫШКА", lug)
    lid = f'''# Вставная крышка отстоит от внешнего контура на 1,50 мм.
# С каждой стороны внутри гнезда номинально 0,30 мм; лицевая выемка 0,10 мм.
крышка_верх = extrude profile={fmt(lid_profile)} height=1.2
крышка_верх = translate [крышка_верх] offset=[0,0,-12.5]
крышка_скос_заг = extrude profile={fmt(lid_profile)} height=0.3 scale_top=1.01010101
крышка_скос_заг = scale [крышка_скос_заг] factor=[0.99,0.99,1]
крышка_скос = translate [крышка_скос_заг] offset=[0,0,-12.8]
крышка_заг = union [крышка_верх,крышка_скос]'''
    old_lid = '''# Пластина 1,6 мм; два потая под M2×6 DIN 965H / ISO 7046-2.
крышка_заг = extrude profile=контур height=1.6
крышка_заг = translate [крышка_заг] offset=[0,0,-12.9]'''
    text = replace_once(text, old_lid, lid)
    # Remove the four old holder posts AND the two prominent travel stops.
    # The flange/slot pair is resized below so the slot itself limits travel.
    start = "# Четыре условных упора"
    end = "color крышка_клевера #206640 rough=0.62"
    text = replace_block(text, start, end,
                         "# Плоская поверхность ограничивает условную крышечку держателя: зазор 0,10 мм, прижима нет.\nкрышка_клевера = translate [крышка_пластина] offset=[0,0,0]")
    text = replace_once(text, "щель_серед = box size=[4.4,3.6,1.8]", "щель_серед = box size=[3.4,3.0,1.8]")
    text = replace_once(text, "щель_бок = box size=[5,3,1.8]", "щель_бок = box size=[3.8,2.6,1.8]")
    for n, x, y in ((1, -1.7, 10.35), (2, 1.7, 10.35), (3, -1.7, 12.95), (4, 1.7, 12.95)):
        old_line = next(line for line in text.splitlines() if line.startswith(f"щель_угол{n} ="))
        text = replace_once(text, old_line,
                            f"щель_угол{n} = cylinder radius=0.2 height=1.8 segments=32 at=[{x},{y},-13]")
    text = text.replace("# Сквозная щель 5×3,6: через неё буртик 3×4,4 проходит на 90°,",
                        "# Щель 3,8×3,0: уменьшенный буртик 2,6×3,4 проходит на 90°,")
    text = replace_once(text, "вилка_заг = box size=[3,1.3,4.15] at=[0,10.9,-10.45]",
                        "вилка_заг = box size=[2.6,1.3,3.10] at=[0,10.9,-10.45]")
    text = replace_once(text, "вилка_проём = box size=[1.2,1.5,1.8] at=[0,10.9,-7.95]",
                        "вилка_проём = box size=[1.2,1.5,1.8] at=[0,10.9,-9.0]")
    text = replace_once(text, "буртик_низ = cylinder radius=1.6", "буртик_низ = cylinder radius=1.2")
    text = replace_once(text, "буртик_верх = box size=[3,4.4,0.2]", "буртик_верх = box size=[2.6,3.4,0.2]")
    for name in ("макет_отсека", "макет_батареи", "макет_крышечки", "макет_штатного_рычага"):
        line = next(line for line in text.splitlines() if line.startswith(f"{name} = translate "))
        text = replace_once(text, line, line.replace("offset=[0,2.15,0]", "offset=[0,2.15,-1.05]"))
    # The return portions remain at the previous LED planes, while the initial
    # 1.5 mm bends and the holder ends are 1.05 mm lower with the mock holder.
    for name, radius, target, end_y, plane in (("плюс_отсека", 4.3, -2.0, 7.0, -2.7),
                                                ("минус_отсека", 3.4, 1.8, 3.2, -1.2)):
        points = wire(radius, target, end_y, plane)
        # Hold the first 69 samples and first quarter turn together. Stretch
        # the following vertical segment without moving the top bend.
        for i in range(1 + 4 + 64 + 32):
            points[i][2] = round(points[i][2] - 1.05, 4)
        ztop = plane - 1.5
        first_vertical = 1 + 4 + 64 + 32
        for j in range(16):
            idx = first_vertical + j
            t = (j + 1) / 16
            points[idx][2] = round((-6.85)*(1-t) + ztop*t, 4)
        line = next(line for line in text.splitlines() if line.startswith(f"{name}_мест = sweep path="))
        text = replace_once(text, line, f"{name}_мест = sweep path={fmt(points)} radius=0.35 sides=16")
    text = text.replace("# Четыре условных упора на неподвижной части держателя, без гарантии прижима.", "")
    # Display the capped model at rest. Press presets are static diagrams;
    # clipping and detent deformation are deliberately NOT simulated.
    return text


def fixed_plate_prefix(assembly: str) -> str:
    body = assembly.split(MARKER, 1)[0]
    body = re.sub(r"^param (slider_pos|explode|press_top|press_right|press_bottom|press_left)=.*$",
                  lambda m: f"{m.group(1)} = derive 0", body, flags=re.M)
    body = re.sub(r"^preset .*\n", "", body, flags=re.M)
    return body


def plate_content(assembly: str) -> str:
    lines = ["""# V2: ВСЕ ДЕТАЛИ ОТДЕЛЬНЫЕ, ВКЛЮЧАЯ 4 ПРУЖИНЫ И 4 СЕРДЦА.
# Экспериментальные винты при необходимости удалить. Электроника скрыта.
# Корпус лицом вниз: центрированное ушко над столом, нужны поддержки.
# Сначала печатать отдельный пробник кнопки; реальный щелчок не подтверждён.
""" + fixed_plate_prefix(assembly), "# ---------------- ДЕТАЛИ НА СТОЛЕ -----------------------"]
    lines.extend(f"hide {name}" for name in HIDDEN)
    for direction, _, _, _ in KEYS:
        lines.extend((f"hide лист_{direction}", f"hide пружина_{direction}"))
    lines.extend(("на_столе_корпус = rotate [корпус_клевера] angle=180 axis=x",
                  "на_столе_корпус = translate [на_столе_корпус] offset=[27,33,3.4]",
                  "на_столе_крышка = translate [крышка_клевера] offset=[78,32,12.8]",
                  "на_столе_ползунок = translate [ползунок] offset=[75,44.2,14.4]",
                  "на_столе_ЭКСПЕРИМЕНТ_винт1 = translate [винт_левый] offset=[106,58,12.8]",
                  "на_столе_ЭКСПЕРИМЕНТ_винт2 = translate [винт_правый] offset=[79,58,12.8]"))
    # Reuse the local geometry directly; a needless 90/-90 degree round-trip
    # can generate sub-micron duplicate vertices when exported far from origin.
    for (direction, _, _angle, color), (x, y) in zip(KEYS, ((110, 14), (130, 14), (110, 35), (130, 35))):
        lines.extend((f"печать_сердце_{direction}_низ = rotate [сердце_мест] angle=180 axis=x",
                      f"на_столе_сердце_{direction} = translate [печать_сердце_{direction}_низ] offset=[{x},{y + CENTER_Y},4.55]",
                      f"color на_столе_сердце_{direction} {color} rough=0.58"))
    for (direction, _, _angle, _), (x, y) in zip(KEYS, ((110, 55), (130, 55), (110, 63), (130, 63))):
        lines.extend((f"печать_пружина_{direction}_низ = rotate [пружина_{direction}_мест] angle=180 axis=x",
                      f"на_столе_пружина_{direction} = translate [печать_пружина_{direction}_низ] offset=[{x + 2.15},{y + 14.4},3.0]",
                      f"color на_столе_пружина_{direction} #a9c6b0 rough=0.65"))
    return "\n".join(lines) + "\n"


def coupon_content(assembly: str) -> str:
    lines = ["""# ОДИН ПРОБНИК: вырезан из точной геометрии ВЕРХНЕЙ кнопки V2.
# Только посадка и примерный тактильный опыт, БЕЗ электроники и резьбы.
# Фрагмент лежит лицом вниз, как полный корпус: направление слоёв одинаковое.
# Печатать и настраивать прежде полного брелока. Нет подтверждённого ресурса.
""" + fixed_plate_prefix(assembly), "# ---------------- ПРОБНИК НА СТОЛЕ -----------------------"]
    lines.extend(f"hide {name}" for name in (*HIDDEN, "крышка_клевера", "ползунок", "винт_левый", "винт_правый"))
    for direction, _, _, _ in KEYS:
        if direction != "верх":
            lines.extend((f"hide лист_{direction}", f"hide пружина_{direction}"))
    lines.extend((
        "граница_пробника = box size=[23.6,19.2,6.7] at=[0,13.5,-3.3]",
        "фрагмент_пробника = intersect [корпус_клевера,граница_пробника]",
        "фрагмент_пробника_низ = rotate [фрагмент_пробника] angle=180 axis=x",
        "на_столе_фрагмент = translate [фрагмент_пробника_низ] offset=[14,27,3.4]",
        "сердце_пробник_низ = rotate [лист_верх] angle=180 axis=x",
        f"на_столе_сердце = translate [сердце_пробник_низ] offset=[42,{14 + CENTER_Y},4.55]",
        "пружина_пробник_низ = rotate [пружина_верх] angle=180 axis=x",
        "на_столе_пружина = translate [пружина_пробник_низ] offset=[44.15,42.4,3.0]",
    ))
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    assembly = assembly_content(V1.read_text(encoding="utf-8"))
    files = {ASSEMBLY: assembly, PLATE: plate_content(assembly), COUPON: coupon_content(assembly)}
    ok = True
    for path, content in files.items():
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
