#!/usr/bin/env python3
"""Clean variant of the reinforced collet handle without decorative worms.

The latest customer-directed refinement is applied to the preserved
soft-flex model: all decorative spherical «worms» are removed.  This includes
the beads on the guard rims, both longitudinal side-groove rims, the three
root-gusset seams and the two root joins of the male thread.  They are not
functional thread ridges or petal limiters.

The six-sided nut guard, narrower full-length side lines, grip waffle,
petal limiters, skirt/gussets, the two internal petal flex grooves, matched
thread pair and clamping cone are preserved.  The upper guard waffle stays
removed and the cap is unchanged.  The result is a new separate model; all
sizes not specified by the customer remain explicit CAD assumptions.  It is
still an unprinted PETG prototype.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import make_collet_handle_softflex as softflex  # noqa: E402

nut = softflex.nut
OUT = softflex.OUT
ASSEMBLY = OUT / "collet_handle_reinforced_clean.forma"
PRINT_PLATE = OUT / "collet_handle_reinforced_clean_print_plate.forma"

# Geometry assumptions inherited unchanged from the preserved soft-flex
# release.  In particular, there are deliberately no worm radii here.
SIDE_GROOVE_R = softflex.SIDE_GROOVE_R
SIDE_GROOVE_DEPTH = softflex.SIDE_GROOVE_DEPTH
SIDE_GROOVE_Z0 = softflex.SIDE_GROOVE_Z0
SIDE_GROOVE_Z1 = softflex.SIDE_GROOVE_Z1
FLEX_ROOT_GROOVE_R = softflex.FLEX_ROOT_GROOVE_R
FLEX_THREAD_GROOVE_WIRE = softflex.FLEX_THREAD_GROOVE_WIRE

f = softflex.f
_surface_x = softflex._surface_x
_side_groove_path = softflex._side_groove_path
_without_guard_waffle = softflex._without_guard_waffle
_flex_groove_cutters = softflex._flex_groove_cutters


def common_geometry() -> str:
    # Start from exactly the preserved soft-flex functional geometry, but do
    # not create or union any decorative worm solids.
    text = _without_guard_waffle(nut.common_geometry())

    # Keep the accepted narrow side lines running from the rear base to the
    # guard root.  They are swept grooves, not decorative beads.
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("боковая_прорезь_плюс = "):
            lines[index] = (
                f"боковая_прорезь_плюс = sweep path={_side_groove_path(1)} "
                f"radius={f(SIDE_GROOVE_R)} sides=32 smooth=4 round_caps=1")
        elif line.startswith("боковая_прорезь_минус = "):
            lines[index] = (
                f"боковая_прорезь_минус = sweep path={_side_groove_path(-1)} "
                f"radius={f(SIDE_GROOVE_R)} sides=32 smooth=4 round_caps=1")
    text = "\n".join(lines) + ("\n" if text.endswith("\n") else "")

    # Keep both internal flex grooves inside the Ø4 petal bore.  No cutter is
    # placed on the external guard, skirt, gussets or thread surface.
    flex_grooves = _flex_groove_cutters()
    text = text.replace("ручка_сырец = union [рукоятка_заготовка",
                        flex_grooves + "\nручка_сырец = union [рукоятка_заготовка", 1)
    old_difference = "прорези_боковые,вафля_1"
    if old_difference not in text:
        raise ValueError("Flex groove difference anchor not found")
    text = text.replace(
        old_difference,
        "прорези_боковые,канавка_корня_лепестков,канавка_резьбы_лепестков,вафля_1",
        1)

    if "червяк" in text.lower():
        raise ValueError("Decorative worm geometry must not be generated")
    return text + (
        "\n# По запросу удалены все декоративные сферические «червячки»:\n"
        "# с гарды, боковых линий, гусеток и корней резьбы. Остальная\n"
        "# функциональная геометрия soft-flex сохранена.\n")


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