#!/usr/bin/env python3
"""Root-reinforced, flexible-petal variant of the clean collet handle.

Customer feedback reports PETG petal breakage at the base of the thread.
The new separate revision keeps the requested clean styling and flexible
petals, but moves the flex zone away from the failure-prone root:

* the circumferential flex groove at Z71.45 is removed, restoring material
  in the root instead of cutting a notch there;
* the internal helical flex groove starts two turns higher (Z76.6), leaving
  the first two thread turns solid while retaining flex along upper turns;
* the lower slot ends move slightly down into the thicker root collar;
* the skirt and three triangular root gussets are enlarged within the cap
  entry envelope;
* the lower limiter grows from R1.0 to R1.2, and the formerly smaller upper
  limiter grows to R1.4, so the upper limiter is now the larger one.

All numerical changes are CAD assumptions, not customer dimensions or a
validated fatigue design.  The model remains an unprinted PETG prototype;
strength, service life, fit and flex behavior require physical testing.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import make_collet_handle_clean as clean  # noqa: E402

nut = clean.nut
OUT = clean.OUT
ASSEMBLY = OUT / "collet_handle_reinforced_rootflex.forma"
PRINT_PLATE = OUT / "collet_handle_reinforced_rootflex_print_plate.forma"

# CAD assumptions for root reinforcement (millimetres).  The customer asked
# for larger limiters and a stronger but still flexible petal root, without
# specifying dimensions.
ROOT_FILLET = 0.60           # was 0.55; outer root radius becomes R7.60
SKIRT_HEIGHT = 1.20          # was 1.00
GUSSET_REACH = 0.62          # was 0.55; R7.62 maximum at the guard
GUSSET_HEIGHT = 1.80         # was 1.50; top stays buried in the collar
GUSSET_WIDTH = 1.80          # was 1.40
SLOT_GUARD_GAP = 0.80        # was 1.00; slot bottom Z71.8 in the collar
BUMP_LOWER_R = 1.20          # was 1.00
BUMP_UPPER_R = 1.40          # was 0.70; now larger than the lower one
BUMP_LOWER_Z = 74.5
BUMP_UPPER_Z = 78.5
FLEX_THREAD_START_Z = 76.6   # two full 2 mm turns above the old Z72.6 start

_surface_x = clean._surface_x
f = clean.f
FLEX_THREAD_TURNS = 3.2      # remaining upper turns through Z83
FLEX_THREAD_GROOVE_WIRE = 0.90


def _parameter(text: str, name: str, value: float, minimum: float,
               maximum: float, step: float, label: str) -> str:
    lines = text.splitlines()
    prefix = f"param {name}="
    replacement = (f"param {name}={value:g} min={minimum:g} max={maximum:g} "
                   f"step={step:g} label=\"{label}\" unit=\"мм\"")
    found = False
    for index, line in enumerate(lines):
        if line.startswith(prefix):
            lines[index] = replacement
            found = True
            break
    if not found:
        raise ValueError(f"Parameter not found: {name}")
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def _flex_groove_cutters() -> str:
    """Only the upper internal helical groove remains.

    Its pitch, hand, phase and lead-in are the same as the functional male
    thread.  Starting exactly two turns later keeps the same phase while
    leaving Z72.6–76.6 uncut, so the petal roots and first two thread turns
    are solid.  The groove still thins the upper petal wall progressively
    for flexibility; it is not an external cut.
    """
    return f'''# Внутренняя сгибная канавка верхних витков. Первые два витка и
# корень лепестков оставлены сплошными: канавка начинается на Z76,6.
# Кольцевая канавка у корня удалена, чтобы не создавать надрез в месте
# разрушения. Шаг, рука, фаза, ввод и вывод повторяют рабочую резьбу.
канавка_резьбы_лепестков = spring diameter=4.0 wire={FLEX_THREAD_GROOVE_WIRE} turns=(thread_l-3.6)/thread_pitch pitch=thread_pitch right=true lead_in=thread_lead_in lead_in_offset=0-thread_lead_offset phase=0-(0.4/thread_pitch) lead_out=0.75 lead_out_offset=-0.8 at=[0,0,z_thread_start+3.6]'''


def common_geometry() -> str:
    text = clean.common_geometry()

    text = _parameter(
        text, "root_fillet", ROOT_FILLET, 0.3, 0.8, 0.05,
        "Радиальный вылет усиленной юбки у основания")
    text = _parameter(
        text, "skirt_height", SKIRT_HEIGHT, 0.5, 1.5, 0.1,
        "Высота усиленной закруглённой юбки")
    text = _parameter(
        text, "gusset_reach", GUSSET_REACH, 0.3, 0.7, 0.01,
        "Горизонтальный вылет усиленных треугольных уголков")
    text = _parameter(
        text, "gusset_h", GUSSET_HEIGHT, 0.8, 2.2, 0.1,
        "Высота усиленных треугольных уголков")
    text = _parameter(
        text, "gusset_w", GUSSET_WIDTH, 0.8, 2.0, 0.1,
        "Толщина усиленных треугольных уголков")
    text = _parameter(
        text, "slot_guard_gap", SLOT_GUARD_GAP, 0.5, 2.0, 0.1,
        "Недоход полукруглого дна щели до гарды")
    text = _parameter(
        text, "bump_lower_r", BUMP_LOWER_R, 0.7, 1.6, 0.05,
        "Нижняя полусфера-ограничитель лепестка")
    text = _parameter(
        text, "bump_upper_r", BUMP_UPPER_R, 0.4, 1.8, 0.05,
        "Верхняя полусфера-ограничитель лепестка (теперь большая)")

    start_marker = "# Внутренние сгибные канавки лепестков."
    end_marker = "ручка_сырец = union [рукоятка_заготовка"
    start = text.find(start_marker)
    end = text.find(end_marker, start)
    if start < 0 or end < 0:
        raise ValueError("Internal flex-groove block not found")
    text = text[:start] + _flex_groove_cutters() + "\n" + text[end:]

    old_difference = "прорези_боковые,канавка_корня_лепестков,канавка_резьбы_лепестков,вафля_1"
    if old_difference not in text:
        raise ValueError("Flex-groove difference anchor not found")
    text = text.replace(
        old_difference,
        "прорези_боковые,канавка_резьбы_лепестков,вафля_1",
        1)

    # Keep generated documentation consistent with the actual geometry.
    text = text.replace(
        "# В каждой из трёх щелей: нижняя R1,0 на Z74,5 и верхняя R0,7 на Z78,5.\n"
        "# Центры на стенке Y=0,8; статические зазоры до противоположной стенки\n"
        "# 0,6 и 0,9 мм. Это геометрические упоры, а не испытание гибкости PETG.",
        "# В каждой из трёх щелей: нижняя R1,2 на Z74,5 и верхняя R1,4 на Z78,5.\n"
        "# Центры на стенке Y=0,8; статические зазоры до противоположной стенки\n"
        "# 0,4 и 0,2 мм. Верхний ограничитель теперь больше нижнего. Это\n"
        "# геометрические упоры, а не подтверждение ресурса гибкости PETG.")
    text = text.replace(
        "# Эллиптическая юбка: радиальный вылет 0,55 мм и высота 1,0 мм.",
        "# Усиленная эллиптическая юбка: радиальный вылет 0,60 мм, высота 1,2 мм.")
    if "канавка_корня_лепестков = lathe" in text:
        raise ValueError("The root flex groove must be removed")
    return text


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка в рабочем положении. Усиленный корень лепестков остаётся внутри
# входа колпачка; резьбовая пара и обжимной конус не изменяются.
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