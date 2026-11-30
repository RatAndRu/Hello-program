"""Generate a viewing-only orientation study for the vertical-slider clover.

NOT a validated print file. Electronics and all mock fasteners are hidden.
The body and its four inlays remain registered as one multicolour object.
The experimental layout is independent of both slider and explosion settings.
"""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "examples" / "clover_keychain_led_vertical_slider_concept.forma"
LAYOUT = ROOT / "examples" / "clover_keychain_led_vertical_slider_layout.forma"
MARKER = "# ---------------------------- Виды"

INTRO = """# ЭКСПЕРИМЕНТАЛЬНАЯ ОРИЕНТАЦИЯ — НЕ ГОТОВЫЙ ФАЙЛ ДЛЯ ПЕЧАТИ.
# 8 тел: корпус и четыре совмещённых листа — ОДНО многоцветное изделие;
# отдельно крышка, вилка и ручка. Электроника и весь крепёж скрыты.
# Реальные посадки, сборка, прочность, защита батарейки и печать не проверены.
# Параметры рычажка и разнесения не влияют на положение деталей на столе.
# Создано tools/make_clover_led_vertical_slider_layout.py

"""
HIDDEN = (
    "макет_LED", "макет_отсека", "макет_батареи", "макет_крышечки",
    "макет_штатного_рычага", "макет_винта_ручки", "винт_левый", "винт_правый",
    "втулка_левый", "втулка_правый", "плюс_отсека", "минус_отсека",
    "анод_LED", "катод_LED", "макет_резистора",
)
FACE_PARTS = ("корпус_клевера", "лист_верх", "лист_право", "лист_низ", "лист_лево")


def layout_content(scene: str) -> str:
    if scene.count(MARKER) != 1:
        raise ValueError("Assembly visibility marker is missing or duplicated")
    body = scene.split(MARKER, 1)[0]
    lines = [INTRO + body, "# --------- Ориентация деталей на Z=0, без электроники ---------"]
    lines.extend(f"hide {name}" for name in HIDDEN)
    # Flip about X, so face Z=3 is on the bed. Keep all four inserts registered.
    for name in FACE_PARTS:
        target = f"на_столе_{name}"
        lines.extend((f"{target} = rotate [{name}] angle=180 axis=x",
                      f"{target} = translate [{target}] offset=[-32,0,3]"))
    # The covers and slider were translated by -explode in the assembly.
    # Undo it here, and remove slider_pos, so every preset has the same layout.
    lines.extend((
        "на_столе_крышка = translate [крышка_клевера] offset=[33,0,13.3 + explode]",
        "на_столе_вилка = translate [вилка_рычажка] offset=[24 - drive_pos,-52.45,13.75 + explode]",
        "на_столе_ручка = translate [наружный_рычажок] offset=[43 - drive_pos,-52.45,14.9 + explode]",
    ))
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if layout is out of date")
    parser.add_argument("--output", type=Path, default=LAYOUT)
    args = parser.parse_args()
    expected = layout_content(SCENE.read_text(encoding="utf-8"))
    if args.check:
        if not args.output.exists() or args.output.read_text(encoding="utf-8") != expected:
            print(f"Out of date: {args.output}")
            return 1
        print(f"Up to date: {args.output}")
        return 0
    args.output.write_text(expected, encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
