"""Generate a smaller, direct-slider clover prototype and its bed layout.

The .forma assembly is self-contained and uses operations present in Forma
0.76.6. Its holder, switch, wire exits, electrical design and printed fits are
unmeasured. The plate is for *fit-test prototypes*, not a safe product.

The ISO-like M2x0.4 profile is an approximated, truncated 60-degree profile,
not a standards-certified M2/6H thread. A twisted annular-sector extrusion
makes real, right-handed helices; the female cutter is radially enlarged by
0.10 mm. At 18 axial mesh steps per turn the meshes are faceted, not exact
screw-standard solids. This file is the reproducible generator; the generated
assembly and plate do not require this Python script to open in Forma.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples" / "clover_keychain_led_vertical_slider_concept.forma"
ASSEMBLY = ROOT / "examples" / "clover_keychain_led_threaded_prototype.forma"
PLATE = ROOT / "examples" / "clover_keychain_led_threaded_print_plate.forma"
MARKER = "# ---------------------------- Виды"


def fmt(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"Expected exactly one occurrence of {old[:80]!r}, got {text.count(old)}")
    return text.replace(old, new, 1)


def replace_block(text: str, start: str, end: str, new: str) -> str:
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError(f"Missing or repeated block marker: {start!r} / {end!r}")
    i, j = text.index(start), text.index(end, text.index(start))
    return text[:i] + new.rstrip() + "\n\n" + text[j:]


def thread_profile(radial_clearance: float) -> list[list[float]]:
    """Cross-section of the cutter/ridge at z=0; twisted in Forma about Z.

    On the outside arc r=1-sqrt(3)*(abs(z_phase)-pitch/16), capped at the
    major diameter. The inside arc lies just within the cylindrical core.
    Both arcs are discretized; the positive and negative cutters have the
    same phase and flanks. These are not exact ISO tolerances or root radii.
    """
    pitch, major = 0.4, 1.0
    root = 1.0 - 0.61343 * pitch
    inner, outer_end = root - 0.05, root - 0.025
    angle_end = (pitch / 16 + (major - outer_end) / math.sqrt(3)) * 2 * math.pi / pitch
    angles = set(np.linspace(-angle_end, angle_end, 51).tolist())
    angles.update((-math.pi / 8, 0.0, math.pi / 8))  # crest transitions
    angles = sorted(angles)

    def coord(r: float, angle: float) -> list[float]:
        return [round(r * math.cos(angle), 7), round(r * math.sin(angle), 7)]

    outer = [coord(major + radial_clearance - math.sqrt(3) *
                   max(0.0, abs(a) * pitch / (2 * math.pi) - pitch / 16), a)
             for a in angles]
    return outer + [coord(inner + radial_clearance, a) for a in reversed(angles)]


def point(values) -> list[float]:
    return [round(float(v), 4) for v in values]


def bezier(a, b, c, d, samples=64) -> list[list[float]]:
    a, b, c, d = (np.asarray(v, dtype=float) for v in (a, b, c, d))
    return [point((1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t*t*c + t**3*d)
            for t in np.linspace(0, 1, samples + 1)]


def wire(radius: float, target: float, end_y: float, plane: float) -> list[list[float]]:
    """Hypothetical insulated centerline, never a cutting or wiring plan."""
    out = [[radius, y, -7.3] for y in (12.05, 12.5, 13.0, 13.5, 14.05)]
    for i in range(1, 65):
        a = math.pi * i / 64
        out.append(point([radius * math.cos(a), 14.05 + radius * math.sin(a), -7.3]))
    # Tangent, radius-1.5 quarter bends lift the returns outside the fork.
    # The two front-channel paths run at different heights to avoid crossing.
    bend = 1.5
    for a in np.linspace(0, math.pi / 2, 33)[1:]:
        out.append(point([-radius, 14.05 - bend * math.sin(a),
                          -7.3 + bend * (1 - math.cos(a))]))
    z0 = plane - bend
    out.extend(point([-radius, 12.55, z]) for z in np.linspace(-5.8, z0, 17)[1:])
    for a in np.linspace(0, math.pi / 2, 33)[1:]:
        out.append(point([-radius, 12.55 - bend * (1 - math.cos(a)),
                          z0 + bend * math.sin(a)]))
    # Two tangent circular arcs form an S: their minimum radius is larger
    # than a quick cubic bend for the same endpoint offset.
    dx, dy = target + radius, 11.05 - end_y
    angle = 2 * math.atan(dx / dy)
    turn_radius = (dx * dx + dy * dy) / (4 * dx)
    for a in np.linspace(0, angle, 33)[1:]:
        out.append(point([-radius + turn_radius * (1 - math.cos(a)),
                          11.05 - turn_radius * math.sin(a), plane]))
    mx, my = -radius + dx / 2, 11.05 - dy / 2
    for a in np.linspace(0, angle, 33)[1:]:
        out.append(point([mx + turn_radius * (math.cos(angle - a) - math.cos(angle)),
                          my - turn_radius * (math.sin(angle) - math.sin(angle - a)), plane]))
    return out


def cathode_lead() -> list[list[float]]:
    # Tangential lead from the upper wire plane to the mock LED terminal.
    out = bezier([1.8, 3.2, -1.2], [1.8, 2.4, -1.2],
                 [1.27, 1.8, -1.2], [1.27, 1.0, -1.2], samples=32)
    for a in np.linspace(0, math.pi / 2, 25)[1:]:
        out.append(point([1.27, 1 - math.sin(a), -1.2 + (1 - math.cos(a))]))
    return out


INTRO = """# КЛЕВЕР 45: ВЕРТИКАЛЬНЫЙ ОТСЕК, ЦЕЛЬНЫЙ ПОЛЗУНОК, РЕЗЬБА M2×0,4.
# ЭТО ПРОТОТИП ДЛЯ ПРОВЕРКИ ПОСАДКИ, НЕ ИЗДЕЛИЕ И НЕ ЭЛЕКТРОИНСТРУКЦИЯ.
# Настоящие держатель, выключатель, провода и их выходы не обмерены.
# Сборка содержит батарейку, LED, условные провода и металлические винты:
# сборочную сцену целиком НЕ ПЕЧАТАТЬ. Для стола есть отдельный файл .forma
# и два варианта 3MF; маленькие пластиковые винты — только эксперимент.
# Ползунок — одно тело: вставить его повёрнутым на 90°, затем развернуть.
# Два винта крышки M2×6, без гаек/вставок. Резьба правая винтовая с
# приближённым 60° профилем, шагом 0,4 и номинальным радиальным зазором
# 0,10 мм; допуски ISO и посадка после печати НЕ гарантируются.
# Лево/право — вид на крышку, ушко сверху. Движение и подсветка условны.
# Набор exploded только разносит тела: вращение и сборка не симулируются.
# Подробнее: forma/docs/clover_led_threaded_prototype.md

param slider_pos=-0.6 min=-0.6 max=0.6 step=1.2 label="Ползунок: влево / вправо (макет)" unit="мм"
param explode=0 min=0 max=14 step=14 label="Разнести крышку и винты" unit="мм"
preset left slider_pos=-0.6 explode=0
preset right slider_pos=0.6 explode=0
preset exploded slider_pos=-0.6 explode=14
# В заднем виде ось X зеркальна. Люфт в промежуточных положениях условен.
drive_pos = derive -slider_pos
switch_pos = derive -slider_pos * 5 / 6
lamp_level = derive (slider_pos + 0.6) * 0.65 / 1.2
screw_explode = derive explode * 1.7

"""


def assembly_content(original: str) -> str:
    text = INTRO + original[original.index("# ---------------- Симметричный"):]
    contour = next(line for line in text.splitlines() if line.startswith("контур = contour2d "))
    match = re.fullmatch(r"контур = contour2d start=(\[.*?\]) segments=(\[.*\]) closed=да tolerance=0.025", contour)
    if not match:
        raise ValueError("Unexpected source contour")
    start, segments = json.loads(match.group(1)), json.loads(match.group(2))
    scale = lambda p: [round(v * 0.9, 6) for v in p]
    start = scale(start)
    for seg in segments:
        if seg[0] != "bezier":
            raise ValueError("Unexpected contour segment")
        seg[1] = [scale(p) for p in seg[1]]
    text = replace_once(text, contour,
                        f"контур = contour2d start={fmt(start)} segments={fmt(segments)} closed=да tolerance=0.025")
    text = replace_once(text, "заготовка_корпуса = extrude profile=контур height=14.3",
                        "заготовка_корпуса = extrude profile=контур height=13.5")
    text = replace_once(text, "защита_цвета = cylinder radius=4.6 height=1.8 segments=96 at=[0,0,1.6]",
                        "защита_цвета = cylinder radius=4.6 height=1.8 segments=96 at=[0,0,0.8]")
    text = text.replace("width=22.807018 depth=1.4 plane=flat at=[0,12.280702,1.8]",
                        "width=20.526316 depth=1.4 plane=flat at=[0,11.052632,1.0]")
    text = text.replace("width=22.807018 depth=1.2 plane=flat at=[0,12.280702,1.8]",
                        "width=20.526316 depth=1.2 plane=flat at=[0,11.052632,1.0]")

    female = fmt(thread_profile(0.10))
    rear = f'''# Вертикальный макет 31×23×6; весь отсек смещён к ушку на 1,35 мм
# относительно 50-мм версии. Лишь номинальный зазор, не реальная посадка.
D_прямой = box size=[23.6,19.8,7.4] at=[0,0.3,-11.4]
D_круг = cylinder radius=11.8 height=7.4 segments=96 at=[0,-9.6,-11.4]
D_местный = union [D_прямой,D_круг]
D_вырез = translate [D_местный] offset=[0,2.15,0]
# Камера шириной 11 вместо 13,6 мм; выход вверх от держателя условный.
камера_блок = box size=[11,4,7.4] at=[0,10,-11.4]
камера_круг = cylinder radius=5.5 height=7.4 segments=96 at=[0,11.3,-11.4]
камера_местная = union [камера_блок,камера_круг]
камера = translate [камера_местная] offset=[0,2.15,0]
# Перемычка под лицевыми листочками и канал к LED. Изоляцию и изгибы
# реальных проводов не сжимать и не нарушать; физической проверки не было.
лицевой_канал_прямой = box size=[10,14,4.2] at=[0,6,-4.1]
лицевой_канал_начало = cylinder radius=5 height=4.2 segments=64 at=[0,-1,-4.1]
лицевой_канал_конец = cylinder radius=5 height=4.2 segments=64 at=[0,13,-4.1]
лицевой_канал = union [лицевой_канал_прямой,лицевой_канал_начало,лицевой_канал_конец]
LED_сквозное = cylinder radius=2.65 height=7.3 segments=96 at=[0,0,-4.1]
LED_буртик_вырез = cylinder radius=3.25 height=4.9 segments=96 at=[0,0,-4.1]

# ПРАВАЯ резьба M2×0,4: 14 оборотов; 18 отсечек на оборот.
# Это сектор с 60° боковыми гранями, повёрнутый по высоте, а не кольца.
# Гнездо образовано цилиндрической сердцевиной и увеличенным на 0,10 мм
# по радиусу профилем ответного винта. Это не аттестованная резьба 6H/6g.
# detail=5 делает стенку отверстия более гладкой: Forma ограничивает число
# сегментов по допуску и не использует все 96 на таком малом радиусе.
резьба_внутр_гребень = extrude profile={female} height=5.6 twist=5040 divisions=251
резьба_внутр_серд = cylinder radius=0.854628 height=5.6 segments=96 detail=5
резьба_внутр_резец = union [резьба_внутр_гребень,резьба_внутр_серд]
резьба_корпус_лев = translate [резьба_внутр_резец] offset=[-17.25,0,-11.6]
резьба_корпус_прав = translate [резьба_внутр_резец] offset=[17.25,0,-11.6]
вход_резьбы_лев = cylinder radius=1.15 r2=0.85 height=0.35 segments=64 at=[-17.25,0,-11.31]
вход_резьбы_прав = cylinder radius=1.15 r2=0.85 height=0.35 segments=64 at=[17.25,0,-11.31]
защита_винта_лев = cylinder radius=2.8 height=7.3 segments=96 at=[-17.25,0,-11.4]
защита_винта_прав = cylinder radius=2.8 height=7.3 segments=96 at=[17.25,0,-11.4]
# Облегчения вокруг стоек остаются внутри симметричного внешнего контура.
вес_верх_мест = heart width=15.789474 depth=6.8 plane=flat at=[0,11.052632,-11.4]
вес_верх_заг = rotate [вес_верх_мест] angle=0 axis=z
вес_верх = difference [вес_верх_заг,защита_винта_лев,защита_винта_прав]
вес_право_мест = heart width=15.789474 depth=6.8 plane=flat at=[0,11.052632,-11.4]
вес_право_заг = rotate [вес_право_мест] angle=-90 axis=z
вес_право = difference [вес_право_заг,защита_винта_лев,защита_винта_прав]
вес_низ_мест = heart width=15.789474 depth=6.8 plane=flat at=[0,11.052632,-11.4]
вес_низ_заг = rotate [вес_низ_мест] angle=180 axis=z
вес_низ = difference [вес_низ_заг,защита_винта_лев,защита_винта_прав]
вес_лево_мест = heart width=15.789474 depth=6.8 plane=flat at=[0,11.052632,-11.4]
вес_лево_заг = rotate [вес_лево_мест] angle=90 axis=z
вес_лево = difference [вес_лево_заг,защита_винта_лев,защита_винта_прав]
корпус_черновик = difference [заготовка_корпуса,рез_лист_верх,рез_лист_право,рез_лист_низ,рез_лист_лево,D_вырез,камера,лицевой_канал,LED_сквозное,LED_буртик_вырез,вес_верх,вес_право,вес_низ,вес_лево,резьба_корпус_лев,резьба_корпус_прав,вход_резьбы_лев,вход_резьбы_прав]'''
    text = replace_block(text, "# Отсек 31×23×6", "# Ушко начинается", rear)
    text = replace_once(text, "мостик_ушка = box size=[5.4,8,3.8] at=[0,25.5,-0.8]",
                        "мостик_ушка = box size=[5.4,7.8,3.2] at=[0,21.4,-1]")
    text = replace_once(text, "край_ушка = cylinder radius=5 height=3.8 segments=96 at=[0,28,-0.8]",
                        "край_ушка = cylinder radius=5 height=3.2 segments=96 at=[0,25,-1]")
    text = replace_once(text, "отверстие_ушка = cylinder radius=2.5 height=4.2 segments=96 at=[0,28,-1]",
                        "отверстие_ушка = cylinder radius=2.5 height=3.4 segments=96 at=[0,25,-1.1]")
    text = text.replace("# Ушко начинается прямо на лицевой плоскости Z=3 и может лечь на стол.",
                        "# Ушко и отверстие на оси X=0; лицевой плоскостью Z=2,2 на стол.")

    male = fmt(thread_profile(0.0))
    lid_slider = f'''# ---------------- КРЫШКА С ДВУМЯ БОКОВЫМИ ВИНТАМИ -----------------------
# Пластина 1,6 мм; два потая под M2×6 DIN 965H / ISO 7046-2.
крышка_заг = extrude profile=контур height=1.6
крышка_заг = translate [крышка_заг] offset=[0,0,-12.9]
отв_крышки_лев = cylinder radius=1.2 height=1.8 segments=64 at=[-17.25,0,-13]
зенк_лев_обод = cylinder radius=2 height=0.4 segments=64 at=[-17.25,0,-13]
зенк_лев_конус = cylinder radius=2 r2=1.1 height=0.9 segments=64 at=[-17.25,0,-12.6]
отв_крышки_прав = cylinder radius=1.2 height=1.8 segments=64 at=[17.25,0,-13]
зенк_прав_обод = cylinder radius=2 height=0.4 segments=64 at=[17.25,0,-13]
зенк_прав_конус = cylinder radius=2 r2=1.1 height=0.9 segments=64 at=[17.25,0,-12.6]
# Сквозная щель 5×3,6: через неё буртик 3×4,4 проходит на 90°,
# но удерживается развёрнутым в рабочее положение. Щель не герметична.
щель_серед = box size=[4.4,3.6,1.8] at=[0,11.65,-13]
щель_бок = box size=[5,3,1.8] at=[0,11.65,-13]
щель_угол1 = cylinder radius=0.3 height=1.8 segments=32 at=[-2.2,10.15,-13]
щель_угол2 = cylinder radius=0.3 height=1.8 segments=32 at=[2.2,10.15,-13]
щель_угол3 = cylinder radius=0.3 height=1.8 segments=32 at=[-2.2,13.15,-13]
щель_угол4 = cylinder radius=0.3 height=1.8 segments=32 at=[2.2,13.15,-13]
щель_мест = union [щель_серед,щель_бок,щель_угол1,щель_угол2,щель_угол3,щель_угол4]
щель = translate [щель_мест] offset=[0,2.15,0]
дорожка_центр = box size=[10,6,0.31] at=[0,11.65,-12.92]
дорожка_полоса = box size=[15,1,0.31] at=[0,11.65,-12.92]
дорожка_1 = cylinder radius=2.5 height=0.31 segments=48 at=[-5,11.15,-12.92]
дорожка_2 = cylinder radius=2.5 height=0.31 segments=48 at=[5,11.15,-12.92]
дорожка_3 = cylinder radius=2.5 height=0.31 segments=48 at=[-5,12.15,-12.92]
дорожка_4 = cylinder radius=2.5 height=0.31 segments=48 at=[5,12.15,-12.92]
дорожка_мест = union [дорожка_центр,дорожка_полоса,дорожка_1,дорожка_2,дорожка_3,дорожка_4]
дорожка = translate [дорожка_мест] offset=[0,2.15,0]
стрелка_лев_контур = contour2d start=[-9.7,11.65] segments=[["line",[-8.0,10.65]],["line",[-8.0,12.65]],["line",[-9.7,11.65]]] closed=да
стрелка_прав_контур = contour2d start=[9.7,11.65] segments=[["line",[8.0,12.65]],["line",[8.0,10.65]],["line",[9.7,11.65]]] closed=да
стрелка_лев_заг = extrude profile=стрелка_лев_контур height=0.31
стрелка_прав_заг = extrude profile=стрелка_прав_контур height=0.31
стрелка_лев = translate [стрелка_лев_заг] offset=[0,2.15,-12.92]
стрелка_прав = translate [стрелка_прав_заг] offset=[0,2.15,-12.92]
крышка_пластина = difference [крышка_заг,отв_крышки_лев,зенк_лев_обод,зенк_лев_конус,отв_крышки_прав,зенк_прав_обод,зенк_прав_конус,щель,дорожка,стрелка_лев,стрелка_прав]
# Четыре условных упора на неподвижной части держателя, без гарантии прижима.
упор_л1_мест = cylinder radius=0.8 height=1.25 segments=40 at=[-10.65,7.2,-11.3]
упор_л2_мест = cylinder radius=0.8 height=1.25 segments=40 at=[-10.65,9,-11.3]
упор_п1_мест = cylinder radius=0.8 height=1.25 segments=40 at=[10.65,7.2,-11.3]
упор_п2_мест = cylinder radius=0.8 height=1.25 segments=40 at=[10.65,9,-11.3]
упор_л1 = translate [упор_л1_мест] offset=[0,2.15,0]
упор_л2 = translate [упор_л2_мест] offset=[0,2.15,0]
упор_п1 = translate [упор_п1_мест] offset=[0,2.15,0]
упор_п2 = translate [упор_п2_мест] offset=[0,2.15,0]
# Упоры с внутренней стороны ограничивают ход буртика; их расположение
# вне окружности поворота допускает монтаж и демонтаж монолитного ползунка.
рельс_лев = box size=[1,0.8,1.30] at=[-2.75,15.95,-11.31]
рельс_прав = box size=[1,0.8,1.30] at=[2.75,15.95,-11.31]
крышка_клевера = union [крышка_пластина,упор_л1,упор_л2,упор_п1,упор_п2,рельс_лев,рельс_прав]
color крышка_клевера #206640 rough=0.62

# -------------------- ЦЕЛЬНЫЙ ПРЯМОЙ ПОЛЗУНОК -----------------------------
# Один материал, одна связная деталь: ручка+круглый шток+буртик+вилка.
# Держатель не измерен; условная вилка 1,2 мм вокруг выступа 1,0 мм.
вилка_заг = box size=[3,1.3,4.15] at=[0,10.9,-10.45]
вилка_проём = box size=[1.2,1.5,1.8] at=[0,10.9,-7.95]
вилка = difference [вилка_заг,вилка_проём]
шток = cylinder radius=1.1 height=2.75 segments=64 at=[0,11.65,-13.05]
раструб_низ = cylinder radius=1.1 height=0.02 segments=64 at=[0,11.65,-12.35]
буртик_низ = cylinder radius=1.6 height=0.02 segments=64 at=[0,11.65,-11.35]
раструб = hull objects=[раструб_низ,буртик_низ]
буртик_верх = box size=[3,4.4,0.2] at=[0,11.65,-10.35]
буртик = hull objects=[буртик_низ,буртик_верх]
ручка_болванка = box size=[10.8,5.2,1.4] round=0.45 at=[0,11.65,-14.4]
насечка1 = box size=[0.42,2.8,0.28] at=[-4.1,11.65,-14.41]
насечка2 = box size=[0.42,2.8,0.28] at=[-3.3,11.65,-14.41]
насечка3 = box size=[0.42,2.8,0.28] at=[-2.5,11.65,-14.41]
насечка4 = box size=[0.42,2.8,0.28] at=[2.5,11.65,-14.41]
насечка5 = box size=[0.42,2.8,0.28] at=[3.3,11.65,-14.41]
насечка6 = box size=[0.42,2.8,0.28] at=[4.1,11.65,-14.41]
ползунок_заг = union [ручка_болванка,шток,раструб,буртик,вилка]
ползунок_мест = difference [ползунок_заг,насечка1,насечка2,насечка3,насечка4,насечка5,насечка6]
ползунок_сдвиг = translate [ползунок_мест] offset=[drive_pos,0,0]
ползунок = translate [ползунок_сдвиг] offset=[0,2.15,0]
color ползунок #8fd6a3 rough=0.5

# 12 оборотов, шаг 0,4 мм, приближённый 60° профиль с плоским гребнем.
# Полная длина с головкой 6 мм; крест — упрощённая модель, не точный PH0.
резьба_наруж_гребень = extrude profile={male} height=4.8 twist=4320 divisions=215
резьба_наруж_серд = cylinder radius=0.754628 height=4.8 segments=96
резьба_наруж_заг = union [резьба_наруж_гребень,резьба_наруж_серд]
резьба_наруж = translate [резьба_наруж_заг] offset=[0,0,-11.6]
головка_обод = cylinder radius=1.9 height=0.3 segments=64 at=[0,0,-12.8]
головка_конус = cylinder radius=1.9 r2=1 height=0.9 segments=64 at=[0,0,-12.5]
винт_заг = union [головка_обод,головка_конус,резьба_наруж]
шлиц1 = box size=[1.8,0.35,0.51] at=[0,0,-12.81]
шлиц2 = box size=[0.35,1.8,0.51] at=[0,0,-12.81]
винт_M2_мест = difference [винт_заг,шлиц1,шлиц2]
винт_левый = translate [винт_M2_мест] offset=[-17.25,0,0]
винт_правый = translate [винт_M2_мест] offset=[17.25,0,0]
color винт_левый #c2cfca material=steel rough=0.3
color винт_правый #c2cfca material=steel rough=0.3'''
    text = replace_block(text, "# -------------------- Крышка", "# ----------------------- Условная электроника", lid_slider)
    # The battery holder mock and its switch are translated together by +1.35 mm
    # relative to the old nominal assembly; the LED remains at the origin.
    for name, base in (("макет_отсека", "отсек_мест"), ("макет_батареи", "батарея_мест"),
                       ("макет_крышечки", "крышечка_мест"), ("макет_штатного_рычага", "штатный_рычаг_сдвиг")):
        text = replace_once(text, f"{name} = translate [{base}] offset=[0,0.8,0]",
                            f"{name} = translate [{base}] offset=[0,2.15,0]")
    wires = """# Проводка — исключительно условные оси Ø0,7 мм, не инструкция по укладке.
# Минимальный допустимый изгиб, реальные точки вывода и изоляция неизвестны.
"""
    for name, color, radius, target, end_y, plane in (
        ("плюс_отсека", "#ed5148", 4.3, -2.0, 7.0, -2.7),
        ("минус_отсека", "#172a35", 3.4, 1.8, 3.2, -1.2),
    ):
        wires += f"{name}_мест = sweep path={fmt(wire(radius, target, end_y, plane))} radius=0.35 sides=16\n"
        wires += f"{name} = translate [{name}_мест] offset=[0,0,0]\ncolor {name} {color} rough=0.5\n"
    text = replace_block(text, "# Проводка показана схематично", "анод_LED_мест =", wires)
    old_lead = next(line for line in text.splitlines() if line.startswith("катод_LED_мест = sweep path="))
    text = replace_once(text, old_lead,
                        f"катод_LED_мест = sweep path={fmt(cathode_lead())} radius=0.22 sides=16")
    tail = '''# ----------------------- СБОРКА / РАЗНЕСЕНИЕ -------------------------------
крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]
ползунок = translate [ползунок] offset=[0,0,-explode]
винт_левый = translate [винт_левый] offset=[0,0,-screw_explode]
винт_правый = translate [винт_правый] offset=[0,0,-screw_explode]

# ---------------------------- Виды ----------------------------------------
# Для просмотра внутренностей уберите # у следующих четырёх строк и соберите:
# hide крышка_клевера
# hide ползунок
# hide винт_левый
# hide винт_правый
# Для просмотра батарейки дополнительно убрать #:
# hide макет_крышечки
# Это не готовое безопасное изделие.
'''
    text = text[:text.index("# ----------------------- СБОРКА / РАЗНЕСЕНИЕ")] + tail
    return text


HIDDEN = ("макет_LED", "макет_отсека", "макет_батареи", "макет_крышечки",
          "макет_штатного_рычага", "плюс_отсека", "минус_отсека", "анод_LED",
          "катод_LED", "макет_резистора")
FACE = ("корпус_клевера", "лист_верх", "лист_право", "лист_низ", "лист_лево")


def plate_content(assembly: str) -> str:
    if assembly.count(MARKER) != 1:
        raise ValueError("Assembly visibility marker missing or duplicated")
    body = assembly.split(MARKER, 1)[0]
    intro = '''# СТОЛ ДЛЯ ПРОТОТИПА: все 9 печатных тел, БЕЗ ЭЛЕКТРОНИКИ.
# Пять совпадающих тел лица = ОДИН многоцветный корпус; не раздвигать их.
# Рядом крышка, цельный ползунок и ДВА ЭКСПЕРИМЕНТАЛЬНЫХ ПЛАСТИКОВЫХ ВИНТА.
# Рекомендуется удалить экспериментальные винты и использовать купленные
# металлические M2×6; они не включены в рекомендованный вариант 3MF.
# Макеты и посадки не измерены: только пробная печать, не безопасный брелок.
# Положения не зависят от slider_pos / explode. Подробнее в руководстве.

'''
    lines = [intro + body, "# ----------------- ДЕТАЛИ НА СТОЛЕ Z=0 ------------------------------"]
    lines.extend(f"hide {name}" for name in HIDDEN)
    for name in FACE:
        target = f"на_столе_{name}"
        lines.extend((f"{target} = rotate [{name}] angle=180 axis=x",
                      f"{target} = translate [{target}] offset=[27,32,2.2]"))
    lines.extend((
        "на_столе_крышка = translate [крышка_клевера] offset=[81,29,12.9 + explode]",
        "на_столе_ползунок = translate [ползунок] offset=[75 - drive_pos,51.2,14.4 + explode]",
        "на_столе_ЭКСПЕРИМЕНТ_винт1 = translate [винт_левый] offset=[72.25,65,12.8 + screw_explode]",
        "на_столе_ЭКСПЕРИМЕНТ_винт2 = translate [винт_правый] offset=[77.75,65,12.8 + screw_explode]",
    ))
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check generated files without writing")
    args = parser.parse_args()
    assembly = assembly_content(SOURCE.read_text(encoding="utf-8"))
    files = {ASSEMBLY: assembly, PLATE: plate_content(assembly)}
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
