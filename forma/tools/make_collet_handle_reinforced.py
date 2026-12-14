#!/usr/bin/env python3
"""Reinforced collet-handle variant with rounded petal roots.

The original 94 mm handle is preserved, with four customer-directed changes:
R0.5 base transitions, R1.0 thread-root transitions, three flat-sided
triangular root gussets without chamfers, and a guard radius reduced from
R11 to R10.5.  The stem, collar and root fillets are one continuous lathe
profile.  Both thread starts use a radial lead-in of the full round section
instead of a flat spring cap; the cap has a smooth relieved entry.  The
original round-flank thread pitch/profile and nominal flank clearance remain.
"""
from __future__ import annotations

import math
from pathlib import Path

import make_collet_handle as base

OUT = base.OUT.parent / "collet_handle_reinforced"
ASSEMBLY = OUT / "collet_handle_reinforced.forma"
PRINT_PLATE = OUT / "collet_handle_reinforced_print_plate.forma"


def f(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def arc_expr(radius_expr: str, z_expr: str, radius: float,
             start_deg: float, end_deg: float, steps: int = 8) -> list[str]:
    """Circular arc in the r/z profile, expressed in Forma parameters."""
    points = []
    for i in range(steps + 1):
        angle = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        cr = 1.0 + math.cos(angle)
        cz = 1.0 + math.sin(angle)
        points.append(f"[{radius_expr}*{cr:.9f},{z_expr}*{cz:.9f}]")
    # radius_expr/z_expr already contain the fillet radius factor.
    return points


def common_geometry() -> str:
    text = base.common_geometry()

    def replace(old: str, new: str) -> None:
        nonlocal text
        if old not in text:
            raise ValueError(f"Expected source fragment not found: {old[:100]}")
        text = text.replace(old, new, 1)

    replace(
        'param guard_d=22 min=20 max=24 step=0.5 label="Диаметр гарды" unit="мм"',
        'param guard_d=21 min=20 max=24 step=0.5 label="Диаметр гарды (радиус −0,5 мм)" unit="мм"',
    )
    replace(
        'param thread_runout=1.0 min=0.5 max=2.0 step=0.1 label="Длина плавного схода последнего витка" unit="мм"',
        'param thread_runout=1.0 min=0.5 max=2.0 step=0.1 label="Длина плавного схода последнего витка" unit="мм"\n'
        'param root_fillet=0.5 min=0.3 max=0.8 step=0.1 label="Радиус перехода у основания лепестков" unit="мм"\n'
        'param thread_root_fillet=1.0 min=0.6 max=1.4 step=0.1 label="Радиус перехода у резьбы" unit="мм"\n'
        'param thread_top_fillet=1.0 min=0.4 max=1.4 step=0.1 label="Радиус верхнего перехода резьбы" unit="мм"\n'
        'param gusset_reach=0.45 min=0.3 max=0.7 step=0.05 label="Горизонтальный вылет треугольных уголков" unit="мм"\n'
        'param gusset_h=1.3 min=0.8 max=1.8 step=0.1 label="Высота треугольных уголков" unit="мм"\n'
        'param gusset_w=1.2 min=0.8 max=1.8 step=0.1 label="Толщина треугольных уголков" unit="мм"\n'
        'param thread_lead_in=0.75 min=0.25 max=1.25 step=0.05 label="Плавный радиальный ввод первого витка" unit="витка"\n'
        'param thread_lead_offset=0.8 min=0.4 max=1.2 step=0.05 label="Утапливание начала наружной резьбы" unit="мм"\n'
        'param cap_thread_lead_in=0.5 min=0.35 max=1.5 step=0.05 label="Радиальный ввод внутренней резьбы" unit="витка"\n'
        'param cap_thread_lead_offset=0.5 min=0.2 max=1.0 step=0.05 label="Отвод начала внутренней резьбы к оси" unit="мм"',
    )
    # Полный круглый профиль первого витка вводится радиально: плоский
    # торец пружины остаётся внутри тела/в пустоте, а не на видимой стенке.
    text = text.replace(
        "turns=thread_l/thread_pitch pitch=thread_pitch right=true at=[0,0,z_thread_start]",
        "turns=(thread_l+0.4)/thread_pitch pitch=thread_pitch right=true "
        "lead_in=thread_lead_in lead_in_offset=0-thread_lead_offset "
        "phase=0-(0.4/thread_pitch) at=[0,0,z_thread_start-0.4]",
    )
    text = text.replace(
        "turns=thread_l/thread_pitch pitch=thread_pitch right=true at=[0,0,rim_h]",
        "turns=(thread_l-1.5)/thread_pitch pitch=thread_pitch right=true "
        "lead_in=cap_thread_lead_in lead_in_offset=0-cap_thread_lead_offset "
        "phase=0.75 at=[0,0,rim_h+1.5]",
    )
    # Ограничитель тоже начинается ниже: скрытый торец витка не должен
    # обрезаться на плоскости Z=73.
    text = text.replace(
        "резьба_ствол_ограничитель = lathe points=[[0,z_thread_start],"
        "[thread_r+0.2,z_thread_start],[thread_r+0.2,z_thread_end-thread_runout],",
        "резьба_ствол_ограничитель = lathe points=[[0,z_thread_start-0.4],"
        "[thread_r+0.2,z_thread_start-0.4],[thread_r+0.2,z_thread_end-thread_runout],",
    )
    # More entry clearance for the new root radii.  The old 0.20 mm remains
    # the base running clearance; 0.5 mm is added only at the entry.
    replace(
        'cap_entry_r = derive rim_r + thread_gap',
        'cap_entry_r = derive rim_r + thread_gap + 0.5',
    )

    # R0.5 tangent arc from the guard plane (Z=71) to the R7 collar.
    base_arc = ["[rim_r+root_fillet*1.000000000,z_stem]"]
    # Start at the bottom of the arc, then follow it to the vertical collar.
    for i in range(1, 33):
        angle = math.radians(-90.0 - 90.0 * i / 32)
        cr = 1.0 + math.cos(angle)
        cz = 1.0 + math.sin(angle)
        base_arc.append(f"[rim_r+root_fillet*{cr:.9f},z_stem+root_fillet*{cz:.9f}]")
    base_arc_text = ",".join(base_arc)

    # R1.0 tangent arc from the collar top to the R6 thread root.
    thread_arc = ["[thread_root_r+thread_root_fillet*1.000000000,z_thread_start]"]
    for i in range(1, 33):
        angle = math.radians(-90.0 - 90.0 * i / 32)
        cr = 1.0 + math.cos(angle)
        cz = 1.0 + math.sin(angle)
        thread_arc.append(
            f"[thread_root_r+thread_root_fillet*{cr:.9f},"
            f"z_thread_start+thread_root_fillet*{cz:.9f}]")
    thread_arc_text = ",".join(thread_arc)

    # Convex R1.0 rounding where the thread root becomes the clamping cone.
    # The arc is tangent to both the R6 cylinder and the original cone line.
    cone_angle = math.atan2(2.5, 11.0)
    top_arc = []
    for i in range(1, 17):
        angle = cone_angle * i / 16
        cr = 1.0 - math.cos(angle)
        cz = math.sin(angle) - math.sin(cone_angle) / 2.0
        top_arc.append(
            f"[thread_root_r-thread_top_fillet*{cr:.9f},"
            f"z_thread_end+thread_top_fillet*{cz:.9f}]")
    top_arc_text = ",".join(top_arc)

    needle = "резьба_ствол = intersect [резьба_ствол_виток_сырец,резьба_ствол_ограничитель]\n"
    additions = f'''
# Три треугольных уголка жёсткости без фасок и скруглений.
# В радиальном сечении это прямоугольный треугольник: вертикальная сторона
# утоплена в ободке, горизонтальная лежит на гарде, гипотенуза прямая.
# Призма имеет плоские боковые грани, поэтому на поверхности нет
# фасеточных «шариковых» артефактов прежнего варианта.
уголок_профиль = extrude profile=[[rim_r-0.4,z_stem],[rim_r+gusset_reach,z_stem],[rim_r-0.4,z_stem+gusset_h]] height=gusset_w
уголок_поворот = rotate [уголок_профиль] angle=90 axis=x
уголок_центр = translate [уголок_поворот] offset=[0,gusset_w/2,0]
уголок_прототип = rotate [уголок_центр] angle=60 axis=z
уголок_2 = rotate [уголок_прототип] angle=120 axis=z
уголок_3 = rotate [уголок_прототип] angle=240 axis=z
'''
    replace(needle, needle + additions)
    # Переходы, ободок и ствол строим ОДНИМ профилем вращения. Отдельные
    # латы с торцевыми дисками на Z=71/73 давали совпадающие грани и
    # вырожденные складки у начала первого витка.
    old_stem = (
        "ствол_заготовка = lathe points=[[0,z_guard+4.5],[4.3,z_guard+4.5],"
        "[stem_r,z_stem],[stem_r,z_thread_start],[thread_root_r,z_thread_start],"
        "[thread_root_r,z_thread_end],[tip_r,z_tip],[0,z_tip]] segments=96"
    )
    new_stem = (
        "ствол_заготовка = lathe points=[[0,z_guard+4.5],[4.3,z_guard+4.5],"
        "[stem_r,z_stem],"
        + base_arc_text
        + ",[rim_r,z_thread_start],"
        + thread_arc_text
        + ",[thread_root_r,z_thread_end],"
        + top_arc_text
        + ",[tip_r,z_tip],[0,z_tip]] segments=128"
    )
    replace(old_stem, new_stem)
    replace(
        "ручка_сырец = union [рукоятка_заготовка,гарда_заготовка,ствол_заготовка,ободок,резьба_ствол]",
        "ручка_сырец = union [рукоятка_заготовка,гарда_заготовка,ствол_заготовка,"
        "уголок_прототип,уголок_2,уголок_3,резьба_ствол]",
    )

    # Вход колпачка: единый профиль без объединения двух режущих тел.
    # На участке 4 мм радиус плавно (smoothstep, нулевой наклон на концах)
    # переходит от входа R7,7 к резьбовому каналу R6,8. Прежняя сборка
    # канала из цилиндра и конусного резца оставляла острую кольцевую
    # кромку и вырожденные треугольники на Z=3,5 — как раз у первого витка.
    entry_blend = []
    for i in range(1, 17):
        t = i / 16.0
        smooth = t * t * (3.0 - 2.0 * t)
        entry_blend.append(
            f"[cap_entry_r+(cap_minor_r-cap_entry_r)*{smooth:.9f},"
            f"rim_h+1.5+4.0*{t:.9f}]"
        )
    entry_blend_text = ",".join(entry_blend)
    old_channel = (
        "колпачок_канал = lathe points=[[0,-0.3],[cap_entry_r,-0.3],[cap_entry_r,rim_h],"
        "[cap_minor_r,rim_h],[cap_minor_r,rim_h+thread_l-0.2],"
        "[cap_major_r+0.1,cap_cone_start_z-0.3],[cap_cone_start_r,cap_cone_start_z],"
        "[cap_cone_tip_r,cap_cone_tip_z],[cap_nose_hole_r,26],[0,26.3]] segments=96"
    )
    new_channel = (
        "колпачок_канал = lathe points=[[0,-0.3],[cap_entry_r,-0.3],"
        "[cap_entry_r,rim_h+1.5],"
        + entry_blend_text
        + ",[cap_minor_r,rim_h+thread_l-0.2],"
        "[cap_major_r+0.1,cap_cone_start_z-0.3],[cap_cone_start_r,cap_cone_start_z],"
        "[cap_cone_tip_r,cap_cone_tip_z],[cap_nose_hole_r,26],[0,26.3]] segments=128"
    )
    replace(old_channel, new_channel)

    # Верх гарды доводим до R8,2: за внешней точкой R7,5 основания
    # остаётся горизонтальная площадка, а не скруглённый обрыв гарды.
    text = text.replace(
        "[guard_r-1.0,z_guard+guard_h],[5.0,z_guard+guard_h],[0,z_guard+guard_h]",
        "[guard_r-1.0,z_guard+guard_h],[8.2,z_guard+guard_h],[0,z_guard+guard_h]",
    )
    text = text.replace(
        "ободок = cylinder radius=rim_r height=rim_h at=[0,0,z_stem] round=0.3 segments=96",
        "# Ободок R7 теперь является частью единого профиля ствола.",
    )

    # Гладкие переходы: штатный допуск 0,06 мм даёт заметную огранку
    # (около 28 граней на R7). Для новой рукоятки задаём локально 0,001 мм;
    # исторические сцены этот генератор не изменяет.
    fine = {
        "гарда_заготовка", "ствол_заготовка",
        "резьба_ствол_ограничитель", "колпачок_заготовка",
        "колпачок_канал",
    }
    lines = []
    for line in text.splitlines():
        stripped = line.lstrip()
        if any(stripped.startswith(name + " = ") for name in fine):
            line = line.replace("segments=96", "segments=128")
            if "tolerance=" not in line:
                line += " tolerance=0.001"
        lines.append(line)
    text = "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    return text


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка в рабочем положении. Усиленные радиусные переходы лепестков
# остаются внутри входа колпачка; резьбовая пара сохраняет прежний профиль.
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
