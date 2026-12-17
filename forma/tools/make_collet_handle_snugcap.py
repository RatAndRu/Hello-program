#!/usr/bin/env python3
"""Snug-cap variant of the root-reinforced flexible-petal collet handle.

Customer feedback reports that the unchanged cap seats too easily and feels
loose.  This revision keeps the root reinforcement and changes only the cap
fit:

* the internal thread base diameter is reduced from 15.40 to 15.30 mm, a
  0.10 mm diametral reduction that removes excess radial/thread play while
  retaining positive geometric clearance;
* the clamping-cone radial pinch grows from 0.50 to 0.55 mm, so the nominal
  cone-tip diameter is 5.90 mm against the petals' actual 7.00 mm tip
  diameter, forcing them slightly further closed;
* the cap's external Ø19/Ø17 mm body, ribs, nose and overall height remain
  unchanged; only the internal seating surfaces are made smaller.

These are CAD assumptions for a tighter prototype, not measured print
compensation.  Positive thread clearance and the cone overlap are checked
on the re-imported 3MF, but physical fit and the extra root stress caused
by tighter clamping remain unverified until printed.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import make_collet_handle_rootflex as rootflex  # noqa: E402

nut = rootflex.nut
OUT = rootflex.OUT
ASSEMBLY = OUT / "collet_handle_reinforced_snugcap.forma"
PRINT_PLATE = OUT / "collet_handle_reinforced_snugcap_print_plate.forma"

CAP_THREAD_BASE_D = 15.30   # was 15.40; 0.10 mm less diameter
CAP_CONE_PINCH = 0.55       # was 0.50; 0.05 mm more radial pinch
CAP_CONE_TIP_D = 2.0 * (3.5 - CAP_CONE_PINCH)
PETAL_TIP_D = 7.0

# Inherited root-reinforced geometry constants used by the validator/tests.
ROOT_FILLET = rootflex.ROOT_FILLET
SKIRT_HEIGHT = rootflex.SKIRT_HEIGHT
GUSSET_REACH = rootflex.GUSSET_REACH
GUSSET_HEIGHT = rootflex.GUSSET_HEIGHT
GUSSET_WIDTH = rootflex.GUSSET_WIDTH
SLOT_GUARD_GAP = rootflex.SLOT_GUARD_GAP
BUMP_LOWER_R = rootflex.BUMP_LOWER_R
BUMP_UPPER_R = rootflex.BUMP_UPPER_R
FLEX_THREAD_START_Z = rootflex.FLEX_THREAD_START_Z
_surface_x = rootflex._surface_x
f = rootflex.f


def common_geometry() -> str:
    text = rootflex.common_geometry()
    text = rootflex._parameter(
        text, "cap_thread_d", CAP_THREAD_BASE_D, 14.0, 16.0, 0.05,
        "База внутренней резьбы колпачка, более плотная посадка")
    text = rootflex._parameter(
        text, "cap_cone_pinch", CAP_CONE_PINCH, 0.2, 0.8, 0.05,
        "Насколько радиус обжимного конуса меньше у кончика ручки")
    if "param cap_thread_d=15.3 " not in text:
        raise ValueError("Snug cap thread parameter was not applied")
    if "param cap_cone_pinch=0.55 " not in text:
        raise ValueError("Snug cap cone parameter was not applied")
    return text + (
        "\n# Колпачок уменьшен только по внутренним посадочным поверхностям:\n"
        "# база резьбы Ø15,3 вместо Ø15,4, обжимной конус Ø5,9 против Ø7,0\n"
        "# лепестков. Наружный диаметр и высота колпачка не изменялись.\n")


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка: резьба сохраняет положительный геометрический зазор, а обжимной
# конус у вершины принудительно смыкает лепестки.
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