"""Render V11 CAD views for review, not a photograph or validation.

The cutaway deliberately shows the unresolved straight LED pins in red. It
is a geometrical illustration of the provided STL, not a wiring instruction.
"""
from __future__ import annotations

import argparse
from copy import copy
from pathlib import Path
import sys
import tempfile

import manifold3d as mf
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.render import VIEWS, render_single  # noqa: E402
from forma.run import build  # noqa: E402
from render_clover_led_v9_cleaned import font  # noqa: E402
import make_clover_led_v11_slim as maker  # noqa: E402

OUTPUT = ROOT / "examples" / "clover_V11_SLIM_visual_review.png"


def load(path):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    return result.scene.objects


def clip(obj, lo, hi, color=None):
    out = copy(obj)
    out.manifold ^= mf.Manifold.cube([hi[i]-lo[i] for i in range(3)]).translate(lo)
    if color:
        out.color = color
    return out


def create(output: Path):
    objects = load(maker.ASSEMBLY)
    plate = load(maker.PLATE)
    VIEWS.update({
        "v11_face": ((0, 0, 1), (0, 1, 0)),
        "v11_back": ((0, 0, -1), (0, -1, 0)),
        "v11_open": ((.4, -.7, -1.8), (0, -1, 0)),
        "v11_detail": ((.4, -.6, -1.3), (0, -1, 0)),
        "v11_side": ((0, -1, 0), (0, 0, 1)),
    })
    face = [objects["корпус_клевера"], *(objects["лист_"+d] for d in ("верх", "право", "низ", "лево")), objects["макет_LED"]]
    back = [objects[n] for n in ("корпус_клевера", "крышка_клевера", "ползунок", "винт_левый", "винт_правый")]
    interior = [objects[n] for n in ("корпус_клевера", "макет_отсека", "макет_штатного_рычага", "макет_LED")]
    heart = copy(objects["сердце_мест"])
    heart.color = "#66d976"
    spring = copy(objects["пружина_верх_мест"])
    spring.color = "#b9cfc1"
    lo, hi = [-7, -.22, -7.71], [7, .22, 10.31]
    shell = copy(objects["макет_LED"])
    led_body_clip = mf.Manifold.cube([14, 1, 15]).translate([-7, -.5, .8])
    legs = copy(shell)
    legs.manifold -= led_body_clip
    legs.color = "#ef5d50"
    shell.manifold ^= led_body_clip
    cutaway = [clip(objects["корпус_клевера"], lo, hi), clip(objects["крышка_клевера"], lo, hi),
               clip(objects["макет_отсека"], lo, hi, "#a9a9a4"), clip(shell, lo, hi), clip(legs, lo, hi)]
    view_specs = [
        ("01", "ЛИЦЕВАЯ СТОРОНА", "Сердца 1,6 мм; LED из STL.", face, "v11_face"),
        ("02", "КРЫШКА И ПОЛЗУНОК", "Стрелки перенесены под овал.", back, "v11_back"),
        ("03", "ОТСЕК И ВЫКЛЮЧАТЕЛЬ", "Посадка по STL, не физический замер.", interior, "v11_open"),
        ("04", "СЕРДЦЕ И ПРУЖИНА", "Сердце и пружина — отдельные детали.", [heart, spring], "v11_detail"),
        ("05", "СЕЧЕНИЕ: КОНФЛИКТ LED", "Красные прямые ножки входят в отсек!", cutaway, "v11_side"),
        ("06", "ОРИЕНТАЦИЯ ПЕЧАТИ", "Крышка клеймом к столу; нужны пробники.",
         [plate["на_столе_корпус"], plate["на_столе_крышка"]], "v11_face"),
    ]
    canvas = Image.new("RGB", (1920, 1800), (10, 18, 19))
    draw = ImageDraw.Draw(canvas)
    draw.text((40, 20), "КЛЕВЕР V11 SLIM  /  ОБЗОР ГЕОМЕТРИИ", font=font(32, True), fill=(233, 245, 238))
    draw.text((42, 65), "Виртуальная CAD-модель, не фотография и не проверка печатью", font=font(19), fill=(169, 196, 181))
    with tempfile.TemporaryDirectory() as temp:
        for index, (number, title, note, solids, view) in enumerate(view_specs):
            target = render_single(solids, temp, f"{number}.png", size=600, ss=1, view=view)
            x, y = 40 + (index % 3)*625, 110 + (index // 3)*800
            draw.rounded_rectangle((x, y, x+600, y+770), radius=14, fill=(18, 29, 29), outline=(55, 83, 70), width=2)
            draw.text((x+15, y+12), number, font=font(19, True), fill=(111, 228, 157))
            draw.text((x+52, y+9), title, font=font(19, True), fill=(235, 245, 239))
            image = Image.open(target).convert("RGB")
            image.thumbnail((580, 660), Image.Resampling.LANCZOS)
            canvas.paste(image, (x+(600-image.width)//2, y+66+(660-image.height)//2))
            draw.text((x+16, y+735), note, font=font(15, True), fill=(242, 179, 146) if number == "05" else (175, 197, 187))
            print(f"Rendered {number}: {title}", flush=True)
    draw.text((42, 1752), "Не собирать с батарейкой до решения проблемы выводов, проводки и изоляции.",
              font=font(19, True), fill=(241, 171, 139))
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, optimize=True)
    print(f"Wrote {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    create(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
