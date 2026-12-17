#!/usr/bin/env python3
"""Gyroid-petal handle with a simple removable threaded cleaning base.

The former closed rear sole is split at Z3.0.  The replacement cap is the
actual former sole geometry (including its side grooves), so its measured
outside diameter is unchanged.  A right-hand thread on a central cap boss
engages an internal thread in the opened grip.  Unscrewing the cap exposes a
modelled Ø8 mm cleaning passage into the existing hollow grip.

All new dimensions are CAD assumptions, not customer dimensions: 2.0 mm
thread pitch, two turns, R4.0 mm cleaning opening, R3.8 mm cap-boss core and
common thread centre radius, 1.40 mm body-groove wire and 0.70 mm cap-thread
wire, with 0.50-turn lead-in and 0.25-turn lead-out.  The body cutter has a
conical R4.60 -> R4.00 entry relief from Z2.80 to Z4.20 so that the cap crest
can actually pass the rear rim during unscrewing; this is an entry relief,
not a second thread.
The thread is a clearance fit with positive CAD clearance and a sampled
unscrewing path.  It is unprinted; fit, sealing, wear, retention and ease of
cleaning are not verified.  Only objects that fit the actual passage can be
removed.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import make_collet_handle_gyroidpetal as gyroid  # noqa: E402

OUT = gyroid.OUT
ASSEMBLY = OUT / "collet_handle_reinforced_screwbase.forma"
PRINT_PLATE = OUT / "collet_handle_reinforced_screwbase_print_plate.forma"

SPLIT_Z = 3.0
BASE_ACCESS_R = 4.00
BASE_ACCESS_TOP_Z = 16.0
BASE_THREAD_PITCH = 2.0
BASE_THREAD_TURNS = 2.0
BASE_BODY_THREAD_CENTRE_R = 3.80
BASE_CAP_THREAD_CENTRE_R = 3.80
BASE_CAP_CORE_R = 3.80
BASE_CAP_THREAD_WIRE = 0.70
BASE_BODY_THREAD_WIRE = 1.40
BASE_THREAD_LEAD_IN = 0.50
BASE_THREAD_LEAD_OUT = 0.25
BASE_THREAD_LEAD_OFFSET = -0.30
BASE_CAP_BOSS_TOP_Z = 7.80
BASE_ENTRY_RELIEF_BOTTOM_R = 4.60
BASE_ENTRY_RELIEF_TOP_R = 4.00
BASE_ENTRY_RELIEF_BOTTOM_Z = 2.80
BASE_ENTRY_RELIEF_TOP_Z = 4.20

f = gyroid.f


def common_geometry() -> str:
    return gyroid.common_geometry() + f'''
# Откручивающееся основание для доступа внутрь рукоятки.
# Разъём на Z3,0. Крышка — точная прежняя подошва, включая боковые линии,
# поэтому фактический наружный диаметр не увеличен.
param base_access_r=4.00 min=3.5 max=4.2 step=0.05 label="Радиус прохода для чистки основания" unit="мм"
param base_thread_pitch=2.0 min=1.5 max=3.0 step=0.25 label="Шаг резьбы основания" unit="мм"
param base_thread_turns=2.0 min=1.5 max=2.5 step=0.25 label="Витков резьбы основания" unit="витка"
param base_cap_core_r=3.80 min=3.6 max=3.9 step=0.05 label="Радиус сердечника винта основания" unit="мм"
param base_cap_thread_wire=0.70 min=0.6 max=0.8 step=0.05 label="Проволока резьбы крышки основания" unit="мм"
param base_body_thread_wire=1.40 min=0.8 max=1.6 step=0.05 label="Проволока резьбы корпуса основания" unit="мм"
param base_entry_relief_r=4.60 min=4.4 max=4.7 step=0.05 label="Нижний радиус входной разгрузки основания" unit="мм"

нижний_срез = box size=[30,30,{f(SPLIT_Z)}] at=[0,0,0]
ручка_верх = difference [ручка_героид,нижний_срез]

# Реальный проход Ø8 мм в существующую полую рукоятку. Верх цилиндра
# находится внутри уже расширившейся полости, поэтому ступенчатого кармана
# и дополнительной наружной поверхности нет.
резьба_основания_канал = cylinder radius=base_access_r height={f(BASE_ACCESS_TOP_Z - 2.8)} at=[0,0,2.8] segments=128 tolerance=0.001
# center=true задаёт середину пути витка, а не низ габаритной коробки:
# обе пружины поэтому имеют одинаковую фазу и путь Z3..7.
резьба_основания_корпус_виток = spring diameter={f(2 * BASE_BODY_THREAD_CENTRE_R)} wire=base_body_thread_wire turns=base_thread_turns pitch=base_thread_pitch right=true lead_in={f(BASE_THREAD_LEAD_IN)} lead_in_offset={f(BASE_THREAD_LEAD_OFFSET)} lead_out={f(BASE_THREAD_LEAD_OUT)} lead_out_offset={f(BASE_THREAD_LEAD_OFFSET)} center=true at=[0,0,{f(SPLIT_Z + BASE_THREAD_TURNS * BASE_THREAD_PITCH / 2)}]
# Без входной разгрузки гребень крышки упирался бы в нижний торец
# корпуса при вывинчивании, несмотря на нулевое пересечение в сборке.
резьба_основания_вход = lathe points=[[0,{f(BASE_ENTRY_RELIEF_BOTTOM_Z)}],[base_entry_relief_r,{f(BASE_ENTRY_RELIEF_BOTTOM_Z)}],[{f(BASE_ENTRY_RELIEF_TOP_R)},{f(BASE_ENTRY_RELIEF_TOP_Z)}],[0,{f(BASE_ENTRY_RELIEF_TOP_Z)}]] segments=128 tolerance=0.001
резьба_основания_корпус_резец = union [резьба_основания_канал,резьба_основания_корпус_виток,резьба_основания_вход]
ручка_готовая = difference [ручка_верх,резьба_основания_корпус_резец]

# Крышка: прежняя подошва без изменения внешнего контура, центральный
# винт и два витка наружной правой резьбы. Сердечник перекрывает головку
# на 0,2 мм, поэтому крышка остаётся одним телом.
крышка_основания_голова = intersect [ручка_героид,нижний_срез]
крышка_основания_сердечник = cylinder radius=base_cap_core_r height=base_thread_turns*base_thread_pitch+1.0 at=[0,0,2.8] segments=128 tolerance=0.001
крышка_основания_виток = spring diameter={f(2 * BASE_CAP_THREAD_CENTRE_R)} wire=base_cap_thread_wire turns=base_thread_turns pitch=base_thread_pitch right=true lead_in={f(BASE_THREAD_LEAD_IN)} lead_in_offset={f(BASE_THREAD_LEAD_OFFSET)} lead_out={f(BASE_THREAD_LEAD_OUT)} lead_out_offset={f(BASE_THREAD_LEAD_OFFSET)} center=true at=[0,0,{f(SPLIT_Z + BASE_THREAD_TURNS * BASE_THREAD_PITCH / 2)}]
крышка_основания = union [крышка_основания_голова,крышка_основания_сердечник,крышка_основания_виток]

# Исходное цельное тело скрыто; видны только верхняя рукоятка и крышка.
hide ручка
hide ручка_героид
'''


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка: крышка основания завинчена, верхний колпачок на рабочем месте.
колпачок_сборка = translate [колпачок] offset=[0,0,z_stem]
'''


def plate_content() -> str:
    return common_geometry() + '''
# Печатная раскладка: открытый торец рукоятки на столе, две крышки отдельно.
на_столе_колпачок = translate [колпачок] offset=[48,0,0]
на_столе_крышка_основания = translate [крышка_основания] offset=[25,0,0]
на_столе_ручка = translate [ручка_готовая] offset=[0,0,-3]
'''


def outputs():
    return {ASSEMBLY: assembly_content(), PRINT_PLATE: plate_content()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for path, text in outputs().items():
        path.write_text(text, encoding="utf-8")
        print("Wrote", path)


if __name__ == "__main__":
    main()
