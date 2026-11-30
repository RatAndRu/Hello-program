"""Generate an experimental orientation study for the direct-slider clover.

NOT a ready-to-print model: hardware, fits, strength and safety are unverified.
The body and four inlays remain aligned as ONE multi-material print. Electronics
and mock fasteners are explicitly hidden. Use --check to verify synchronization.
"""
from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "examples" / "clover_keychain_led_slider_concept.forma"
LAYOUT = ROOT / "examples" / "clover_keychain_led_slider_print_layout.forma"
MARKER = "# ---------------------------- Виды"

INTRO = """# СХЕМА ОРИЕНТАЦИИ ПОЛЗУНКА — ТОЛЬКО МАКЕТ, НЕ ГОТОВАЯ ПЕЧАТЬ.
# Видно 8 тел: корпус с четырьмя листочками, крышка, вилка и внешняя ручка.
# Первые пять составляют ОДНО многоцветное изделие, а не пять отдельных деталей.
# Вилка и ручка очень малы; поддержка, посадки, сборка и прочность не проверены.
# Батарейка, держатель, провода, LED и весь макет крепежа СКРЫТЫ.
# Воспроизведение: tools/make_clover_led_slider_print_layout.py

"""
HIDDEN = (
    "макет_LED", "макет_отсека", "макет_батареи", "макет_крышечки",
    "макет_штатного_рычага", "макет_винта_ручки", "шляпка1", "шляпка2",
    "шляпка3", "шляпка4", "плюс_отсека", "минус_отсека", "анод_LED",
    "катод_LED", "макет_резистора",
)
FACE_PARTS = ("корпус_клевера", "лист_верх", "лист_право", "лист_низ", "лист_лево")


def layout_content(scene: str) -> str:
    if scene.count(MARKER) != 1:
        raise ValueError("Assembly visibility marker is missing or duplicated")
    body = scene.split(MARKER, 1)[0]
    old = "# В сборку входят детали электроники и условные головки крепежа: НЕ печатать целиком."
    if body.count(old) != 1:
        raise ValueError("Assembly export warning changed; review the layout")
    body = body.replace(old, "# В этой раскладке электроника и макеты крепежа скрыты.")
    lines = [INTRO + body, "# --------- Схематическая раскладка деталей на Z=0 ---------"]
    lines.extend(f"hide {name}" for name in HIDDEN)
    # Face Z=3 becomes the bed plane; body and inlays must keep registration.
    for name in FACE_PARTS:
        target = f"на_столе_{name}"
        lines.extend((f"{target} = rotate [{name}] angle=180 axis=x",
                      f"{target} = translate [{target}] offset=[-36,0,3]"))
    # Cover is outside-face down, pads up. Fork is upright, shaft on the bed;
    # its tapered shoulder and tiny footprint require slicing/adhesion checks.
    # The handle is outside-face down. Slider position is removed from the
    # layout transform, so left/right poses never change the layout geometry.
    lines.extend((
        "на_столе_крышка = translate [крышка_клевера] offset=[38,0,13.3]",
        "на_столе_вилка = rotate [вилка_рычажка] angle=-45 axis=z",
        "на_столе_вилка = translate [на_столе_вилка] offset=[30 - drive_pos,-48.25,13.75]",
        "на_столе_ручка = rotate [наружный_рычажок] angle=-45 axis=z",
        "на_столе_ручка = translate [на_столе_ручка] offset=[45 - drive_pos,-48.25,14.4]",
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
