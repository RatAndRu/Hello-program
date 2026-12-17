#!/usr/bin/env python3
"""Hollow-upper-petal variant of the swapped-limiter snug-cap handle.

The customer asked for petals with an internal cavity and a defined wall
thickness.  The requested thickness was not specified, so this revision
uses an explicit 1.20 mm CAD assumption.  The cavity is placed above the
thread at Z83.2–94 mm, leaving the failure-prone roots and all functional
thread turns solid.  A short smooth lead-in avoids a sharp internal step.
The cavity opens into the existing central channel and through the petal
tips, so there are no sealed voids or unsupported internal ceilings.

At each upper-cone station the cavity radius is the local root radius minus
1.20 mm.  The resulting outer petal wall is therefore 1.20 mm, while the
slotted sides remain open as before.  The tighter cap, swapped R1.4/R1.2
limiters, solid first two thread turns and upper internal flex groove are
preserved.  Hollowing intentionally changes stiffness and strength; the
actual flexibility and service life remain unverified.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import make_collet_handle_bumpswap as bumpswap  # noqa: E402

nut = bumpswap.nut
OUT = bumpswap.OUT
ASSEMBLY = OUT / "collet_handle_reinforced_hollowpetal.forma"
PRINT_PLATE = OUT / "collet_handle_reinforced_hollowpetal_print_plate.forma"

PETAL_WALL = 1.20
CAVITY_START_Z = 83.20
CAVITY_FULL_Z = 84.20
CAVITY_TIP_Z = 94.00
CAVITY_END_Z = 94.50
THREAD_END_Z = 83.00
TIP_ROOT_R = 3.50
CONE_SLOPE = 2.5 / 11.0

# Inherited constants used by validation/tests.
BUMP_LOWER_R = bumpswap.BUMP_LOWER_R
BUMP_UPPER_R = bumpswap.BUMP_UPPER_R
CAP_THREAD_BASE_D = bumpswap.CAP_THREAD_BASE_D
CAP_CONE_PINCH = bumpswap.CAP_CONE_PINCH
CAP_CONE_TIP_D = bumpswap.CAP_CONE_TIP_D
PETAL_TIP_D = bumpswap.PETAL_TIP_D
ROOT_FILLET = bumpswap.ROOT_FILLET
SKIRT_HEIGHT = bumpswap.SKIRT_HEIGHT
GUSSET_REACH = bumpswap.GUSSET_REACH
GUSSET_HEIGHT = bumpswap.GUSSET_HEIGHT
GUSSET_WIDTH = bumpswap.GUSSET_WIDTH
SLOT_GUARD_GAP = bumpswap.SLOT_GUARD_GAP
FLEX_THREAD_START_Z = bumpswap.FLEX_THREAD_START_Z
_surface_x = bumpswap._surface_x
f = bumpswap.f


def _outer_root_radius(z: float) -> float:
    """Nominal unthreaded cone/root radius at the upper petal station."""
    if z <= THREAD_END_Z:
        return 6.0
    return max(TIP_ROOT_R, 6.0 - (z - THREAD_END_Z) * CONE_SLOPE)


def _cavity_profile() -> str:
    """Closed r/z profile for the open upper-petal cavity.

    The 83.2–84.2 mm smoothstep lead-in grows from the existing Ø4 bore to
    the full 1.20 mm wall offset.  Above that the cavity follows the cone.
    It ends above the body at Z94.5, so the tip is open rather than sealed.
    """
    points: list[tuple[float, float]] = [(0.0, CAVITY_START_Z),
                                         (2.0, CAVITY_START_Z)]
    # Smooth radial lead-in, avoiding a sharp internal shoulder.
    for i in range(1, 17):
        t = i / 16.0
        smooth = t * t * (3.0 - 2.0 * t)
        z = CAVITY_START_Z + (CAVITY_FULL_Z - CAVITY_START_Z) * t
        full_r = _outer_root_radius(z) - PETAL_WALL
        r = 2.0 + (full_r - 2.0) * smooth
        points.append((r, z))
    # Follow the 1.20 mm offset cone through the tip and beyond the body.
    for z in (85.0, 86.0, 87.0, 88.0, 89.0, 90.0, 91.0, 92.0, 93.0,
              CAVITY_TIP_Z, CAVITY_END_Z):
        points.append((_outer_root_radius(z) - PETAL_WALL, z))
    points.append((0.0, CAVITY_END_Z))
    return "[" + ",".join(f"[{f(r)},{f(z)}]" for r, z in points) + "]"


def common_geometry() -> str:
    text = bumpswap.common_geometry()
    cutter = (
        "\n# Открытая верхняя полость лепестков со стенкой 1,20 мм.\n"
        "# Корни и рабочие витки ниже Z83,2 остаются сплошными.\n"
        f"полость_лепестков = lathe points={_cavity_profile()} "
        "segments=128 tolerance=0.001\n")
    anchor = "ручка_после_прорезей = difference ["
    if anchor not in text:
        raise ValueError("Body difference anchor not found")
    text = text.replace(anchor, cutter + anchor, 1)
    old = "прорези_боковые,канавка_резьбы_лепестков,вафля_1"
    if old not in text:
        raise ValueError("Cavity difference anchor not found")
    text = text.replace(
        old,
        "прорези_боковые,канавка_резьбы_лепестков,полость_лепестков,вафля_1",
        1)
    if text.count("полость_лепестков") != 2:
        raise ValueError("Unexpected hollow-petal cavity references")
    return text


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка: обжимной конус колпачка обжимает тонкостенные верхние лепестки.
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