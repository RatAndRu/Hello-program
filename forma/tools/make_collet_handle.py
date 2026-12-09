#!/usr/bin/env python3
"""Generate the measured collet handle as an editable Forma model.

The latest customer dimensions take priority: closed 3 mm base, hollow grip
with 3 mm walls, slots through the threaded stem and guard, cap Ø17/Ø19 and an
Ø8 nose.  Those cap diameters cannot contain a Ø14 mm internal thread with a
3 mm wall: locally the wall is only 1.3 mm above thread grooves.  This conflict
is documented, not hidden by enlarging the cap.  The model is an unprinted PETG
prototype, not a verified fit or a promise of standards compliance.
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
    return f'''# ЦАНГОВАЯ РУКОЯТКА · ПАРАМЕТРИЧЕСКИЙ ПРОТОТИП ДЛЯ PETG
# Единицы: миллиметры. Ось Z — направление печати.
# Основные размеры подтверждены заказчиком; спорные места перечислены ниже.
# Это не проверенная посадка, не стандартный инструмент и не G-code.

param grip_l=65 min=60 max=70 step=0.5 label="Длина рукоятки" unit="мм"
param guard_h=6 min=5 max=8 step=0.5 label="Высота гарды" unit="мм"
param thread_l=10 min=8 max=12 step=0.5 label="Длина наружной резьбы" unit="мм"
param tip_l=13 min=12 max=15 step=0.5 label="Кончик после резьбы (суммарно 94)" unit="мм"
param guard_d=22 min=20 max=24 step=0.5 label="Диаметр гарды" unit="мм"
param thread_d=14 min=12 max=16 step=0.5 label="Наружный диаметр резьбы" unit="мм"
param thread_pitch=2 min=1.5 max=2.5 step=0.1 label="Шаг резьбы (5 витков на 10 мм)" unit="мм"
param thread_gap=0.20 min=0.15 max=0.35 step=0.05 label="Радиальный зазор пары — примерить" unit="мм"
param cap_smooth_d=17 min=16 max=18 step=0.5 label="Диаметр колпачка без рифления" unit="мм"
param cap_rib_d=19 min=18 max=20 step=0.5 label="Диаметр колпачка по рифлению" unit="мм"
param cap_nose_d=8 min=7 max=9 step=0.5 label="Наружный диаметр кончика колпачка" unit="мм"
param cap_nose_hole_d=3.5 min=3 max=6 step=0.5 label="Отверстие кончика колпачка" unit="мм"

z_guard = derive grip_l
z_stem = derive grip_l + guard_h
z_thread_end = derive z_stem + thread_l
z_tip = derive z_thread_end + tip_l
guard_r = derive guard_d / 2
thread_r = derive thread_d / 2
cap_major_r = derive thread_r + thread_gap
cap_minor_r = derive thread_r - 1 + thread_gap
cap_smooth_r = derive cap_smooth_d / 2
cap_rib_r = derive cap_rib_d / 2
cap_nose_r = derive cap_nose_d / 2
cap_nose_hole_r = derive cap_nose_hole_d / 2
cap_thread_depth = derive 1.0

# 1. Рукоятка: круглый задний торец Ø12, затем плавный переход к овалу
# 18×15 с двумя слегка уплощёнными боковыми гранями. Сечения 18×15 —
# рабочая интерпретация, что 18 и 15 измерены в одном месте.
рукоятка_заготовка = loft sections=[{sections}] positions=[{positions}] axis=z smooth=2

# 2. Гарда-чаша: плоская верхняя опорная плоскость, округлый наружный край.
гарда_заготовка = lathe points=[[0,z_guard-0.7],[4.8,z_guard-0.7],[5.8,z_guard+0.2],[8.4,z_guard+1.5],[10.4,z_guard+3.2],[guard_r,z_guard+4.4],[guard_r,z_guard+5.0],[guard_r-0.5,z_guard+5.7],[guard_r-1.0,z_guard+guard_h],[5.0,z_guard+guard_h],[0,z_guard+guard_h]] segments=96 fillet=0.55 fillet_steps=6

# 3. Ствол: основание Ø10, резьбовой корень Ø12, конец Ø7.
ствол_заготовка = lathe points=[[0,z_guard+4.5],[4.8,z_guard+4.5],[5,z_stem],[5,z_thread_end-0.5],[thread_r-1,z_thread_end],[3.5,z_tip],[0,z_tip]] segments=96

# Правая трапецеидальная по характеру канавка: 5 витков при шаге 2 на 10 мм.
# Заданная ширина канавки не принималась за шаг. Глубина 1 мм, корень Ø12.
резьба_ствол_местная = thread diameter=thread_d length=thread_l pitch=thread_pitch depth=1.0 right=true
резьба_ствол = translate [резьба_ствол_местная] offset=[0,0,z_stem]

# 4. Три прорези шириной 2 мм, 120°. Они начинаются точно на верхней
# плоскости гарды Z=z_stem и проходят весь резьбовой ствол до кончика.
# Так лепестки доходят до гарды, но сама гарда остаётся цельной чашей.
прорезь_прототип = box size=[16,2,z_tip+0.5-z_stem] at=[8,0,z_stem]
прорези = array [прорезь_прототип] count=3 mode=radial around=z center=[0,0,0]

# 5. Закрытое основание 3 мм. Внутренняя полость повторяет внешний профиль
# рукоятки: наружные 18×15 → внутренние 12×9, то есть стенка 3 мм на сторону.
# В стволе канал Ø4, на конце Ø3: стенки 3 / 2 мм соответственно.
# Нижний срез НЕ проваливается наружу: в заднем торце отверстия нет.
полость_рукоятки = loft sections=[{inner_sections}] positions=[{inner_zs}] axis=z smooth=2
канал_ствола = lathe points=[[0,grip_l*0.97],[2,grip_l*0.97],[2,z_thread_end+3],[1.5,z_tip],[0,z_tip+0.3]] segments=96
полость_резец = union [полость_рукоятки,канал_ствола]

ручка_сырец = union [рукоятка_заготовка,гарда_заготовка,ствол_заготовка,резьба_ствол]
ручка = difference [ручка_сырец,полость_резец,прорези]

# 6. Колпачок: явно заданные наружные размеры важнее прежней стенки 3 мм.
# Ø17 без рифления, Ø19 по рифлению, кончик Ø8, длина 26 = 16 + 10.
# При резьбе Ø14,4 стенка у впадин остаётся 1,3 мм — это компромисс,
# а не сохранённая 3-мм стенка; она отмечена в отчёте.
колпачок_заготовка = lathe points=[[0,0],[cap_smooth_r-0.5,0],[cap_smooth_r,0.5],[cap_smooth_r,16],[cap_nose_r,26],[0,26]] segments=96

# Внутренний обжимной конус. В собранном положении он касается лепестков
# у самого кончика; радиальное обжатие около 0,1 мм — упругий расчёт не выполнен.
# Конус до Z=24 оставлен прежним: меняется только отверстие на самом кончике.
колпачок_канал = lathe points=[[0,-0.3],[cap_minor_r,-0.3],[cap_minor_r,thread_l],[cap_major_r+0.1,thread_l],[3.1,24],[cap_nose_hole_r,26],[0,26.3]] segments=96
колпачок_с_каналом = difference [колпачок_заготовка,колпачок_канал]

# Внутренняя резьба: Ø14,4 по вершинам при зазоре 0,2; Ø12,4 по впадинам.
# Малая фаска входа не добавлена: это оставляет все 5 витков без подрезки.
колпачок_резьба = thread [колпачок_с_каналом] diameter=thread_d+2*thread_gap length=thread_l pitch=thread_pitch depth=cap_thread_depth internal=true right=true

# 16 продольных рёбер шириной 2 мм. Наружные Ø17/Ø19 однозначно задают
# радиальную высоту 1 мм = 2 мм по диаметру. Высота 2 мм радиально дала бы
# Ø21 и противоречила бы указанным Ø17/Ø19.
ребро_прототип = box size=[cap_rib_r-cap_smooth_r+0.2,2,16] at=[(cap_rib_r+cap_smooth_r)/2-0.1,0,0]
рёбра = array [ребро_прототип] count=16 mode=radial around=z center=[0,0,0]
колпачок = union [колпачок_резьба,рёбра]

color ручка #c8a86a material=plastic rough=0.48
color колпачок #5c7889 material=plastic rough=0.42
'''


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка в рабочем положении: торец колпачка упирается в плоскость гарды.
# Небольшое внедрение обжимного конуса обозначает требуемый упругий натяг.
# Для печати используйте отдельную раскладку, а не этот сборочный вид.
колпачок_сборка = translate [колпачок] offset=[0,0,z_stem]
# Исходное имя после преобразования заменено, дубликата на сцене нет.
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