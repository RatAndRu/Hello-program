#!/usr/bin/env python3
"""Swapped-limiter variant of the snug-cap reinforced collet handle.

The customer requested that the two enlarged petal-limiter hemispheres be
swapped: the larger R1.4 sphere moves to the lower Z74.5 position and the
smaller R1.2 sphere moves to the upper Z78.5 position.  Thus the lower
limiter is again the larger one, while both remain larger than the original
R1.0/R0.7 pair.  Nominal gaps to the opposite slot wall become 0.2 mm at the
lower position and 0.4 mm at the upper position.

Everything else is inherited from the preserved snug-cap model: tighter
internal cap seating, the verified Ø5.90/Ø7.00 mm cone-to-petal closure,
reinforced solid roots, the upper internal flex groove, clean styling and
the unchanged cap exterior.  The swap is a customer-directed placement;
the radii remain CAD assumptions.  Physical flex behavior and fatigue life
are unverified.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import make_collet_handle_snugcap as snug  # noqa: E402

nut = snug.nut
OUT = snug.OUT
ASSEMBLY = OUT / "collet_handle_reinforced_bumpswap.forma"
PRINT_PLATE = OUT / "collet_handle_reinforced_bumpswap_print_plate.forma"

BUMP_LOWER_R = 1.40  # larger sphere at the lower Z74.5 position
BUMP_UPPER_R = 1.20  # smaller sphere at the upper Z78.5 position
BUMP_LOWER_Z = 74.5
BUMP_UPPER_Z = 78.5

# Inherited snug-cap and root-flex constants used by validation/tests.
CAP_THREAD_BASE_D = snug.CAP_THREAD_BASE_D
CAP_CONE_PINCH = snug.CAP_CONE_PINCH
CAP_CONE_TIP_D = snug.CAP_CONE_TIP_D
PETAL_TIP_D = snug.PETAL_TIP_D
ROOT_FILLET = snug.ROOT_FILLET
SKIRT_HEIGHT = snug.SKIRT_HEIGHT
GUSSET_REACH = snug.GUSSET_REACH
GUSSET_HEIGHT = snug.GUSSET_HEIGHT
GUSSET_WIDTH = snug.GUSSET_WIDTH
SLOT_GUARD_GAP = snug.SLOT_GUARD_GAP
FLEX_THREAD_START_Z = snug.FLEX_THREAD_START_Z
_surface_x = snug._surface_x
f = snug.f
_parameter = snug.rootflex._parameter


def common_geometry() -> str:
    text = snug.common_geometry()
    text = _parameter(
        text, "bump_lower_r", BUMP_LOWER_R, 0.7, 1.6, 0.05,
        "Нижняя полусфера-ограничитель, теперь большая")
    text = _parameter(
        text, "bump_upper_r", BUMP_UPPER_R, 0.4, 1.8, 0.05,
        "Верхняя полусфера-ограничитель, теперь меньшая")
    text = text.replace(
        "# В каждой из трёх щелей: нижняя R1,2 на Z74,5 и верхняя R1,4 на Z78,5.\n"
        "# Центры на стенке Y=0,8; статические зазоры до противоположной стенки\n"
        "# 0,4 и 0,2 мм. Верхний ограничитель теперь больше нижнего. Это\n"
        "# геометрические упоры, а не подтверждение ресурса гибкости PETG.",
        "# В каждой из трёх щелей: нижняя R1,4 на Z74,5 и верхняя R1,2 на Z78,5.\n"
        "# Полусферы переставлены по запросу: большая снизу, меньшая сверху.\n"
        "# Центры на стенке Y=0,8; статические зазоры до противоположной стенки\n"
        "# 0,2 и 0,4 мм. Это геометрические упоры, а не подтверждение ресурса.")
    if "param bump_lower_r=1.4 " not in text:
        raise ValueError("Lower limiter swap was not applied")
    if "param bump_upper_r=1.2 " not in text:
        raise ValueError("Upper limiter swap was not applied")
    return text


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка: плотная посадка и обжим конуса сохранены, переставлены только
# полусферы-ограничители лепестков.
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