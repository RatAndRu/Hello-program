#!/usr/bin/env python3
"""Nut-shaped guard variant of the reinforced collet handle.

Based on the preserved skirt/lead-in design.  Four customer-directed changes:
a six-sided nut-like guard, two shallow longitudinal side grooves on the
grip, small hemispherical petal-flex limiters in the three petal slots,
and a square waffle mesh on the upper guard face.  All dimensions not given
by the customer are explicit CAD assumptions recorded here and in the
export report; the model remains an unprinted PETG prototype.
"""
from __future__ import annotations

import math
from pathlib import Path

import make_collet_handle as base
import make_collet_handle_reinforced as reinforced

OUT = reinforced.OUT
ASSEMBLY = OUT / "collet_handle_reinforced_nutguard.forma"
PRINT_PLATE = OUT / "collet_handle_reinforced_nutguard_print_plate.forma"

# CAD assumptions for the new features (millimetres).
GUARD_CORNER_R = 0.60       # vertical nut-corner rounding
SIDE_GROOVE_R = 1.10        # cutter radius -> about 2 mm wide groove
SIDE_GROOVE_DEPTH = 0.55    # shallow; 3 mm grip wall remains
SIDE_GROOVE_Z0 = 20.0
SIDE_GROOVE_Z1 = 44.0
BUMP_LOWER_R = 1.00         # lowest limiter, slightly larger
BUMP_UPPER_R = 0.70         # upper limiter, smaller
BUMP_LOWER_Z = 74.5
BUMP_UPPER_Z = 78.5
BUMP_X = 4.4                # inside the Ø6 thread-root wall
WAFFLE_PITCH = 1.0
WAFFLE_POCKET = 0.50        # square recess, 0.50 mm ridges between
WAFFLE_DEPTH = 0.25


def f(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _hex_profile() -> str:
    # The small radius compensation keeps the rounded nut's extreme
    # across-corners size at guard_d = 21 mm.  Vertices point along the
    # three petal slots; the six flats are the nut faces.
    return (
        "[[guard_hex_r,0],[guard_hex_r*0.5,guard_hex_r*0.866025404],"
        "[-guard_hex_r*0.5,guard_hex_r*0.866025404],[-guard_hex_r,0],"
        "[-guard_hex_r*0.5,-guard_hex_r*0.866025404],"
        "[guard_hex_r*0.5,-guard_hex_r*0.866025404]]"
    )


def _side_groove_path(sign: int) -> str:
    points = []
    z = SIDE_GROOVE_Z0
    while z <= SIDE_GROOVE_Z1 + 1e-9:
        width = base.section_at(z)[0]
        x = sign * (width / 2.0 + SIDE_GROOVE_R - SIDE_GROOVE_DEPTH)
        points.append(f"[{f(x)},0,{f(z)}]")
        z += 2.0
    return "[" + ",".join(points) + "]"


def _waffle_cutters() -> tuple[str, list[str]]:
    lines: list[str] = []
    names: list[str] = []
    # Square recesses on a 1 mm Cartesian grid, like the grip's waffle
    # fields.  Only pockets that fit completely on the flat upper guard
    # face are emitted; the hex rim and the R7.55 skirt are not touched.
    half_diagonal = WAFFLE_POCKET * math.sqrt(2.0) / 2.0
    for ix in range(-9, 10):
        for iy in range(-9, 10):
            x, y = ix * WAFFLE_PITCH, iy * WAFFLE_PITCH
            radius = math.hypot(x, y)
            if radius - half_diagonal < 7.65:
                continue
            if radius + half_diagonal > 9.00:
                continue
            name = f"гарда_вафля_{len(names) + 1}"
            names.append(name)
            lines.append(
                f"{name} = box size=[{f(WAFFLE_POCKET)},{f(WAFFLE_POCKET)},0.45] "
                f"at=[{f(x)},{f(y)},z_guard+guard_h-0.025]"
            )
    if not names:
        raise ValueError("No guard waffle pockets fit")
    return "\n".join(lines), names


def common_geometry() -> str:
    text = reinforced.common_geometry()

    # New feature parameters.  The original parameter set is untouched.
    anchor = 'param cap_nose_hole_d=4.5 min=3 max=6 step=0.5 label="Отверстие кончика колпачка (+1 мм)" unit="мм"'
    if anchor not in text:
        raise ValueError("Parameter anchor not found")
    text = text.replace(
        anchor,
        anchor
        + '\nparam guard_corner_r=0.6 min=0.3 max=1.0 step=0.05 '
          'label="Скругление вертикальных рёбер шестигранной гарды" unit="мм"'
        + '\nparam bump_lower_r=1.0 min=0.7 max=1.3 step=0.05 '
          'label="Нижняя полусфера-ограничитель лепестка" unit="мм"'
        + '\nparam bump_upper_r=0.7 min=0.4 max=1.0 step=0.05 '
          'label="Верхняя полусфера-ограничитель лепестка" unit="мм"',
        1,
    )
    guard_r_anchor = "guard_r = derive guard_d / 2"
    text = text.replace(
        guard_r_anchor,
        guard_r_anchor
        + "\nguard_hex_r = derive guard_r + guard_corner_r*0.154700538",
        1,
    )

    # Replace the round guard of revolution with the intersection of the
    # same rounded lathe profile and a rounded regular hexagonal prism.
    lines = text.splitlines()
    guard_index = next(
        i for i, line in enumerate(lines)
        if line.startswith("гарда_заготовка = lathe ")
    )
    guard_profile = lines[guard_index].replace(
        "гарда_заготовка = ", "гарда_профиль = ", 1)
    hex_guard = f'''# 2а. Гарда «как гайка»: прежний радиусный профиль пересечён с
# шестигранной призмой. Вертикальные рёбра скруглены R0,6; верхняя и
# нижняя кромки сохраняют радиусный профиль исходной гарды.
{guard_profile}
гарда_шестигранник = extrude profile={_hex_profile()} height=guard_h+1 fillet=guard_corner_r fillet_steps=8
гарда_шестигранник_позиция = translate [гарда_шестигранник] offset=[0,0,z_guard-0.8]
гарда_заготовка = intersect [гарда_профиль,гарда_шестигранник_позиция]'''
    lines[guard_index] = hex_guard
    text = "\n".join(lines) + ("\n" if text.endswith("\n") else "")

    waffle, waffle_names = _waffle_cutters()
    waffle_block = f'''
# 2б. Квадратная вафельная сетка на верхней плоскости гарды.
# Лунки 0,5 × 0,5 мм с шагом 1,0 мм, глубина 0,25 мм. Каждая лунка
# целиком лежит на плоской грани; ребро шестигранника и юбка не задеты.
# Текстура только снимает материал, поэтому посадка колпачка не меняется.
{waffle}
гарда_вафля_резец = union [{','.join(waffle_names)}]
гарда_с_вафлей = difference [гарда_заготовка,гарда_вафля_резец]
'''
    text = text.replace(
        "гарда_заготовка,ствол_заготовка",
        "гарда_с_вафлей,ствол_заготовка",
        1,
    )
    needle = "ручка_сырец = union [рукоятка_заготовка"
    if needle not in text:
        raise ValueError("Body union anchor not found")
    text = text.replace(needle, waffle_block + "\n" + needle, 1)

    # Two shallow grooves on the free ±X sides of the grip, outside the
    # existing waffle fields.  The swept cutter follows the local oval and
    # has hemispherical ends, so there are no sharp 90-degree groove ends.
    groove_block = f'''
# 6а. Две неглубокие боковые прорези рукояти, по одной на стороне ±X.
# Глубина 0,55 мм при стенке 3 мм, ширина около 2 мм; концы скруглённые.
боковая_прорезь_плюс = sweep path={_side_groove_path(1)} radius={f(SIDE_GROOVE_R)} sides=32 smooth=4 round_caps=1
боковая_прорезь_минус = sweep path={_side_groove_path(-1)} radius={f(SIDE_GROOVE_R)} sides=32 smooth=4 round_caps=1
прорези_боковые = union [боковая_прорезь_плюс,боковая_прорезь_минус]
'''
    text = text.replace(
        "ручка_сырец = union [рукоятка_заготовка",
        groove_block + "\nручка_сырец = union [рукоятка_заготовка",
        1,
    )

    old_final = (
        "ручка = difference [ручка_сырец,полость_резец,прорези,"
    )
    if old_final not in text:
        raise ValueError("Final difference anchor not found")
    text = text.replace(
        old_final,
        "ручка_после_прорезей = difference [ручка_сырец,полость_резец,прорези,"
        "прорези_боковые,",
        1,
    )

    # Hemispherical limiters are unioned after the slot cut, so the slot
    # cannot shave them off.  They are centred on one slot wall: half of
    # each sphere is embedded in the petal, half faces the slot.  The lower
    # limiter protrudes more and therefore contacts first when the slot
    # closes; the upper one is smaller.
    bumps = f'''
# 6б. Полусферические ограничители изгиба лепестков.
# В каждой из трёх щелей: нижняя R1,0 на Z74,5 и верхняя R0,7 на Z78,5.
# Центры на стенке Y=0,8; статические зазоры до противоположной стенки
# 0,6 и 0,9 мм. Это геометрические упоры, а не испытание гибкости PETG.
блямба_нижняя_прототип = sphere radius=bump_lower_r at=[{f(BUMP_X)},slot_w/2,{f(BUMP_LOWER_Z)}] segments=48
блямба_верхняя_прототип = sphere radius=bump_upper_r at=[{f(BUMP_X)},slot_w/2,{f(BUMP_UPPER_Z)}] segments=40
блямбы_прототип = union [блямба_нижняя_прототип,блямба_верхняя_прототип]
блямбы = array [блямбы_прототип] count=3 mode=radial around=z center=[0,0,0]
ручка = union [ручка_после_прорезей,блямбы]
'''
    color_anchor = "color ручка #c8a86a material=plastic rough=0.48"
    if color_anchor not in text:
        raise ValueError("Colour anchor not found")
    text = text.replace(color_anchor, bumps.strip("\n") + "\n\n" + color_anchor, 1)
    return text


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка в рабочем положении. Усиленные радиусные переходы лепестков
# остаются внутри входа колпачка; резьбовая пара имеет согласованный профиль.
колпачок_сборка = translate [колпачок] offset=[0,0,z_stem]
'''


def plate_content() -> str:
    return common_geometry() + '''
# Печатная раскладка: рукоятка на заднем торце, колпачок на открытом торце.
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