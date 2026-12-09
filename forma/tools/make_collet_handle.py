#!/usr/bin/env python3
"""Generate the measured collet handle as an editable Forma model.

Current customer-directed design: closed 3 mm rear base, hollow grip with
3 mm walls and waffle recesses on the two flat faces (the base stays smooth),
2 x 2 mm petal-root collar, 1.6 mm slots, rounded thread flanks and a Ø4 mm
central bore through the petals. The protruding stem, Ø14 thread, cone and
cap internal diameters are 1 mm larger than the previous iteration. The cap
keeps its Ø17/Ø19 body and Ø8 nose; its nose opening is Ø4.5, leaving a
1.75 mm wall. The cap's inner cone follows the handle cone but is 0.5 mm
smaller in radius at the handle tip, giving deliberate geometric clamping.
The model is an unprinted PETG prototype.
"""
from __future__ import annotations

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "examples" / "collet_handle"
ASSEMBLY = OUT / "collet_handle.forma"
PRINT_PLATE = OUT / "collet_handle_print_plate.forma"

N = 64
POSITIONS = [
    # z, full width X, full thickness Y, superellipse exponent
    (0.0, 12.0, 12.0, 2.0),
    (0.8, 12.0, 12.0, 2.0),
    (2.0, 12.1, 12.1, 2.0),
    (3.0, 12.3, 12.3, 2.0),
    (5.0, 12.8, 12.6, 2.0),
    (10.0, 14.6, 13.2, 2.1),
    (16.0, 17.0, 14.6, 2.5),
    (24.0, 18.0, 15.0, 3.0),
    (32.0, 18.0, 15.0, 3.0),
    (40.0, 17.8, 14.8, 2.9),
    (47.0, 16.5, 14.0, 2.6),
    (54.0, 14.5, 13.0, 2.3),
    (59.0, 12.5, 12.0, 2.1),
    (62.0, 11.2, 11.0, 2.0),
    (64.0, 10.4, 10.4, 2.0),
    (65.0, 10.0, 10.0, 2.0),
]


def f(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def section(width: float, thickness: float, exponent: float) -> str:
    """Closed superellipse: rounded at top/bottom, two gently flattened sides."""
    a, b = width / 2.0, thickness / 2.0
    power = 2.0 / exponent
    points = []
    for i in range(N):
        angle = 2.0 * math.pi * i / N
        c, s = math.cos(angle), math.sin(angle)
        x = a * math.copysign(abs(c) ** power, c)
        y = b * math.copysign(abs(s) ** power, s)
        points.append(f"[{f(x)},{f(y)}]")
    return "[" + ",".join(points) + "]"


def section_at(z: float) -> tuple[float, float, float]:
    """Approximate the loft's local section for placing waffle pockets."""
    if z <= POSITIONS[0][0]:
        return POSITIONS[0][1:]
    for lower, upper in zip(POSITIONS, POSITIONS[1:]):
        if z <= upper[0]:
            u = (z - lower[0]) / (upper[0] - lower[0])
            return tuple(lower[i] + (upper[i] - lower[i]) * u for i in (1, 2, 3))
    return POSITIONS[-1][1:]


def outer_y(z: float, x: float) -> float:
    width, thickness, exponent = section_at(z)
    a, b = width / 2.0, thickness / 2.0
    ratio = min(1.0, abs(x) / a)
    return b * max(0.0, 1.0 - ratio ** exponent) ** (1.0 / exponent)


def waffle_geometry() -> tuple[str, list[str]]:
    """Two flat faces: a 5 x 17 grid of square recessed waffle cells.

    Each pocket is a real 2 x 2 mm rectangular recess, not a circular dimple.
    Neighbouring pockets leave 0.8 mm raised ridges, making an actual square
    waffle lattice. Z starts at 9 mm so the circular base stays smooth. Each
    box follows the local outer surface and cuts about 0.8 mm into it; the
    3 mm grip wall remains intact.
    """
    lines: list[str] = []
    names: list[str] = []
    index = 0
    z = 9.0
    while z <= 56.0001:
        for x in (-4.8, -2.4, 0.0, 2.4, 4.8):
            surface = outer_y(z, x)
            for sign in (-1, 1):
                index += 1
                name = f"вафля_{index}"
                names.append(name)
                y = sign * surface
                lines.append(
                    f"{name} = box size=[2,1.6,2] "
                    f"at=[{f(x)},{f(y)},{f(z - 1.0)}]"
                )
        z += 2.8
    return "\n".join(lines), names


def common_geometry() -> str:
    sections = ",".join(section(w, t, n) for _z, w, t, n in POSITIONS)
    positions = ",".join(
        "0" if z == 0 else f"grip_l*{z / 65.0:.9f}"
        for z, _w, _t, _n in POSITIONS
    )
    # Hollow grip: subtract 3 mm from each side. A separate closed cavity
    # starts at Z=3, leaving a 3 mm bottom and no hole in the rear face.
    inner_positions = [(z, w - 6.0, t - 6.0, n)
                       for z, w, t, n in POSITIONS if z >= 3.0]
    inner_sections = ",".join(section(w, t, n)
                              for _z, w, t, n in inner_positions)
    inner_zs = ",".join(
        f"grip_l*{z / 65.0:.9f}" for z, _w, _t, _n in inner_positions
    )
    waffle, waffle_names = waffle_geometry()
    waffle_list = ",".join(waffle_names)
    return f'''# ЦАНГОВАЯ РУКОЯТКА · ПАРАМЕТРИЧЕСКИЙ ПРОТОТИП ДЛЯ PETG
# Единицы: миллиметры. Ось Z — направление печати.
# Это не проверенная посадка, не стандартный инструмент и не G-code.

param grip_l=65 min=60 max=70 step=0.5 label="Длина рукоятки" unit="мм"
param guard_h=6 min=5 max=8 step=0.5 label="Высота гарды" unit="мм"
param rim_h=2 min=1 max=3 step=0.5 label="Высота усиления у гарды" unit="мм"
param rim_w=2 min=1 max=3 step=0.5 label="Радиальная ширина усиления" unit="мм"
param thread_l=10 min=8 max=12 step=0.5 label="Длина наружной резьбы" unit="мм"
param tip_l=11 min=9 max=13 step=0.5 label="Кончик после резьбы (суммарно 94)" unit="мм"
param guard_d=22 min=20 max=24 step=0.5 label="Диаметр гарды" unit="мм"
param stem_d=10 min=8 max=11 step=0.5 label="Диаметр ствола после гарды (+1 мм)" unit="мм"
param tip_d=7 min=5 max=8 step=0.5 label="Диаметр кончика ствола (+1 мм)" unit="мм"
param thread_d=14 min=12 max=15 step=0.5 label="Наружный диаметр резьбы (+1 мм)" unit="мм"
param thread_pitch=2.0 min=2.0 max=4 step=0.1 label="Шаг округлой резьбы (5 витков)" unit="мм"
param thread_wire=1.3 min=1.0 max=1.3 step=0.05 label="Толщина округлой горки витка" unit="мм"
param thread_gap=0.20 min=0.15 max=0.35 step=0.05 label="Радиальный зазор над ободком" unit="мм"
param thread_runout=1.0 min=0.5 max=2.0 step=0.1 label="Длина плавного схода последнего витка" unit="мм"
param cap_thread_d=15.4 min=14 max=16 step=0.1 label="База внутренней резьбы колпачка (+1 мм)" unit="мм"
param cap_cone_pinch=0.5 min=0.2 max=0.8 step=0.1 label="Насколько радиус внутреннего конуса меньше у кончика ручки" unit="мм"
param slot_w=1.6 min=1.2 max=2 step=0.1 label="Ширина прорезей лепестков" unit="мм"
param slot_guard_gap=1.0 min=0.5 max=2 step=0.1 label="Недоход полукруглого дна щели до гарды" unit="мм"
param cap_smooth_d=17 min=16 max=18 step=0.5 label="Диаметр колпачка без рифления" unit="мм"
param cap_rib_d=19 min=18 max=20 step=0.5 label="Диаметр колпачка по рифлению" unit="мм"
param cap_nose_d=8 min=7 max=9 step=0.5 label="Наружный диаметр кончика колпачка" unit="мм"
param cap_nose_hole_d=4.5 min=3 max=6 step=0.5 label="Отверстие кончика колпачка (+1 мм)" unit="мм"

z_guard = derive grip_l
z_stem = derive grip_l + guard_h
z_thread_start = derive z_stem + rim_h
z_thread_end = derive z_thread_start + thread_l
z_tip = derive z_thread_end + tip_l
guard_r = derive guard_d / 2
stem_r = derive stem_d / 2
rim_r = derive stem_r + rim_w
thread_r = derive thread_d / 2
thread_root_r = derive thread_r - 1
tip_r = derive tip_d / 2
cap_major_r = derive cap_thread_d / 2 + 0.10
cap_minor_r = derive cap_thread_d / 2 - 1 + 0.1
cap_spring_d = derive 2 * (cap_major_r - thread_wire / 2)
cap_entry_r = derive rim_r + thread_gap
cap_smooth_r = derive cap_smooth_d / 2
cap_rib_r = derive cap_rib_d / 2
cap_nose_r = derive cap_nose_d / 2
cap_nose_hole_r = derive cap_nose_hole_d / 2
cap_cone_start_r = derive thread_r - 1
cap_cone_tip_r = derive tip_r - cap_cone_pinch
cap_cone_start_z = derive rim_h + thread_l + 0.3
cap_cone_tip_z = derive rim_h + thread_l + tip_l
slot_round_r = derive slot_w / 2
slot_bottom_z = derive z_stem + slot_guard_gap
slot_round_center_z = derive slot_bottom_z + slot_round_r
# 1. Рукоятка: круглый задний торец Ø12, затем плавный переход к овалу
# 18×15 с двумя слегка уплощёнными боковыми гранями.
рукоятка_заготовка = loft sections=[{sections}] positions=[{positions}] axis=z smooth=2

# 2. Гарда-чаша: плоская верхняя опорная плоскость, округлый наружный край.
гарда_заготовка = lathe points=[[0,z_guard-0.7],[4.8,z_guard-0.7],[5.8,z_guard+0.2],[8.4,z_guard+1.5],[10.4,z_guard+3.2],[guard_r,z_guard+4.4],[guard_r,z_guard+5.0],[guard_r-0.5,z_guard+5.7],[guard_r-1.0,z_guard+guard_h],[5.0,z_guard+guard_h],[0,z_guard+guard_h]] segments=96 fillet=0.55 fillet_steps=6

# 3. Ствол после гарды: Ø10, кончик Ø7. Усиление у гарды 2 мм высотой
# и 2 мм радиально; резьба начинается только после него.
ствол_заготовка = lathe points=[[0,z_guard+4.5],[4.3,z_guard+4.5],[stem_r,z_stem],[stem_r,z_thread_start],[thread_root_r,z_thread_start],[thread_root_r,z_thread_end],[tip_r,z_tip],[0,z_tip]] segments=96
ободок = cylinder radius=rim_r height=rim_h at=[0,0,z_stem] round=0.3 segments=96

# Закруглённая винтовая канавка: стандартная пружина с круглой проволокой
# Ø1,3 на среднем диаметре Ø11,65 даёт наружный Ø12,95. Запас 0,05 мм
# на фасетки винтовой трубы гарантирует, что фактический максимум не выйдет
# за Ø14. Узкий виток оставляет широкую канавку — меньше похоже на «колбасу».
# Верхний виток не обрезается плоским торцом: на последнем 1 мм его высота
# плавно сходит к сердечнику Ø11. Так исчезает тонкий плоский срез на конце.
# Нижний торец остаётся на широком ободке и полностью закрыт им.
# Пять витков, шаг 2 мм и новый наружный предел Ø14 сохраняются.
резьба_ствол_виток_сырец = spring diameter=thread_d-thread_wire-0.05 wire=thread_wire turns=thread_l/thread_pitch pitch=thread_pitch right=true at=[0,0,z_thread_start]
резьба_ствол_ограничитель = lathe points=[[0,z_thread_start],[thread_r+0.2,z_thread_start],[thread_r+0.2,z_thread_end-thread_runout],[thread_root_r-0.2,z_thread_end],[0,z_thread_end]] segments=96
резьба_ствол = intersect [резьба_ствол_виток_сырец,резьба_ствол_ограничитель]

# 4. Три прорези шириной 1,6 мм, 120°. Их нижний конец не доходит 1 мм
# до гарды и имеет полукруглое дно R0,8, а не плоский прямоугольный торец.
# Центр полукруга находится на 0,8 мм выше нижней точки Z=72.
прорезь_верх = box size=[16,slot_w,z_tip+0.5-slot_round_center_z] at=[8,0,slot_round_center_z]
прорезь_полукруг_сырец = cylinder radius=slot_round_r height=16 at=[0,0,0] segments=48
прорезь_полукруг_горизонт = rotate [прорезь_полукруг_сырец] angle=90 axis=y
прорезь_полукруг = translate [прорезь_полукруг_горизонт] offset=[0,0,slot_round_center_z]
прорезь_прототип = union [прорезь_верх,прорезь_полукруг]
прорези = array [прорезь_прототип] count=3 mode=radial around=z center=[0,0,0]

# 5. Закрытое основание 3 мм и полая рукоятка со стенкой 3 мм.
# В стволе центральный канал Ø4, включая кончик между лепестками.
полость_рукоятки = loft sections=[{inner_sections}] positions=[{inner_zs}] axis=z smooth=2
канал_ствола = lathe points=[[0,grip_l*0.97],[2,grip_l*0.97],[2,z_tip],[0,z_tip+0.3]] segments=96
полость_резец = union [полость_рукоятки,канал_ствола]

# 6. Квадратная вафельная решётка только на двух плоских гранях;
# основание гладкое. Это прямоугольные лунки, а не круглые сферические.
{waffle}

ручка_сырец = union [рукоятка_заготовка,гарда_заготовка,ствол_заготовка,ободок,резьба_ствол]
ручка = difference [ручка_сырец,полость_резец,прорези,{waffle_list}]

# 7. Колпачок: наружные Ø17/Ø19, кончик Ø8, отверстие Ø4,5.
# Внутренняя резьба увеличена на 1 мм: около Ø15,6/Ø13,5.
# Внутренний конус повторяет форму конуса ручки, но его радиус у кончика
# на cap_cone_pinch = 0,5 мм меньше: R3,0 против R3,5 у ручки.
колпачок_заготовка = lathe points=[[0,0],[cap_smooth_r-0.5,0],[cap_smooth_r,0.5],[cap_smooth_r,16],[cap_nose_r,26],[0,26]] segments=96

# Первые 2 мм — местная расточка под ободок Ø14 (зазор 0,2 мм радиально),
# она не уменьшает внутренний радиус. Далее с Z=2 до Z=12 сохранена
# увеличенная внутренняя резьба около Ø15,6/Ø13,5.
# После резьбы начинается внутренний конус с R6,0, как основание конуса
# ручки. Он чуть круче: к уровню кончика ручки Z=94 (локально Z=23)
# радиус колпачка становится R3,0 вместо R3,5 у ручки. Это расчётный
# радиальный преднатяг 0,5 мм, а не проверенное усилие обжатия PETG.
колпачок_канал = lathe points=[[0,-0.3],[cap_entry_r,-0.3],[cap_entry_r,rim_h],[cap_minor_r,rim_h],[cap_minor_r,rim_h+thread_l-0.2],[cap_major_r+0.1,cap_cone_start_z-0.3],[cap_cone_start_r,cap_cone_start_z],[cap_cone_tip_r,cap_cone_tip_z],[cap_nose_hole_r,26],[0,26.3]] segments=96
колпачок_с_каналом = difference [колпачок_заготовка,колпачок_канал]

# Внутренняя резьба со скруглёнными переходами, с Z=2 до Z=12.
# Пружина-резец шириной Ø1,3 вырезает узкую канавку около Ø15,6; полость
# Ø12,6 и небольшой припуск на фасетки гарантируют, что старый внутренний
# внутренний диаметр увеличен на 1 мм. Это стандартные операции Forma.
колпачок_резьба_виток_сырец = spring diameter=cap_spring_d wire=thread_wire turns=thread_l/thread_pitch pitch=thread_pitch right=true at=[0,0,rim_h]
колпачок_резьба_зона = box size=[20,20,thread_l] at=[0,0,rim_h]
колпачок_резьба_резец = intersect [колпачок_резьба_виток_сырец,колпачок_резьба_зона]
колпачок_резьба = difference [колпачок_с_каналом,колпачок_резьба_резец]

# 16 продольных рёбер шириной 2 мм. Наружные Ø17/Ø19 задают выступ
# 1 мм радиально = 2 мм по диаметру.
ребро_прототип = box size=[cap_rib_r-cap_smooth_r+0.2,2,16] at=[(cap_rib_r+cap_smooth_r)/2-0.1,0,0]
рёбра = array [ребро_прототип] count=16 mode=radial around=z center=[0,0,0]
колпачок = union [колпачок_резьба,рёбра]

color ручка #c8a86a material=plastic rough=0.48
color колпачок #5c7889 material=plastic rough=0.42
'''


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка в рабочем положении: торец колпачка упирается в плоскость гарды.
# Внутренняя резьба остаётся свободной; более крутой конус колпачка даёт
# расчётный радиальный преднатяг 0,5 мм у кончика Ø7.
# Для печати используйте отдельную раскладку, а не этот сборочный вид.
колпачок_сборка = translate [колпачок] offset=[0,0,z_stem]
'''


def plate_content() -> str:
    return common_geometry() + '''
# РАСКЛАДКА ДЛЯ ПЕЧАТИ PETG: обе детали стоят вертикально на Z=0.
# Рукоятка — на заднем торце; колпачок — на широком открытом торце.
# Детали разнесены по X, не пересекаются и не объединены в одно тело.
на_столе_колпачок = translate [колпачок] offset=[48,0,0]
на_столе_ручка = translate [ручка] offset=[0,0,0]
'''


def outputs() -> dict[Path, str]:
    return {ASSEMBLY: assembly_content(), PRINT_PLATE: plate_content()}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for path, text in outputs().items():
        path.write_text(text, encoding="utf-8")
        print("Wrote", path)


if __name__ == "__main__":
    main()