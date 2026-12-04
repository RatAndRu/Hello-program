"""Render explanatory V12 CAD views; these are not photos or print validation."""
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
import make_clover_led_v12_centered as maker  # noqa: E402

OUTPUT = ROOT / "examples" / "clover_V12_CENTERED_visual_review.png"


def load(path: Path):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    return result.scene.objects


def clip(obj, lo, hi, color=None):
    out = copy(obj)
    out.manifold ^= mf.Manifold.cube([hi[i] - lo[i] for i in range(3)]).translate(lo)
    if color:
        out.color = color
    return out


def create(output: Path):
    objects, plate = load(maker.ASSEMBLY), load(maker.PLATE)
    VIEWS.update({
        "v12_face": ((0, 0, 1), (0, 1, 0)),
        "v12_back": ((0, 0, -1), (0, -1, 0)),
        "v12_open": ((.4, -.7, -1.8), (0, -1, 0)),
        "v12_detail": ((0, 0, 1), (0, 1, 0)),
        "v12_slice": ((1, 0, 0), (0, 0, 1)),
    })
    face = [objects["корпус_клевера"], *(objects["лист_" + d] for d in ("верх", "право", "низ", "лево")), objects["макет_LED"]]
    back = [objects[n] for n in ("корпус_клевера", "крышка_клевера", "ползунок", "винт_левый", "винт_правый")]
    interior = [objects[n] for n in ("корпус_клевера", "макет_отсека", "макет_условного_рычага", "макет_LED", "макет_резистора")]
    lo, hi = [-11, 10, -9.3], [11, 20.3, 0]
    mechanism = [clip(objects[n], lo, hi) for n in ("крышка_клевера", "ползунок")]
    # Section through one of the original LED pins. The LED in this assembly
    # is deliberately clipped at Z=0.1; the original remains hidden in Forma.
    lo, hi = [-2.05, -6, -7.71], [-1.75, 8, 12]
    led_shell = copy(objects["макет_LED"])
    upper = mf.Manifold.cube([20, 30, 15]).translate([-10, -15, 2.4])
    pins = copy(led_shell)
    pins.manifold -= upper
    pins.color = "#e65447"
    led_shell.manifold ^= upper
    section = [clip(objects["корпус_клевера"], lo, hi),
               clip(objects["крышка_клевера"], lo, hi),
               clip(objects["макет_отсека"], lo, hi, "#a9a9a4"),
               clip(led_shell, lo, hi), clip(pins, lo, hi),
               clip(objects["макет_резистора"], lo, hi, "#f2b86b")]
    print_plate = [plate[n] for n in ("на_столе_корпус", "на_столе_крышка", "на_столе_ползунок")]
    specs = [
        ("01", "ЛИЦЕВАЯ СТОРОНА", "Корпус 12 мм; LED поднят на 1,6 мм.", face, "v12_face"),
        ("02", "КРЫШКА: ПОЛЗУНОК В ЦЕНТРЕ", "Ручка и щель на X=0, как в V10.", back, "v12_back"),
        ("03", "ВНУТРИ КРЫШКИ", "Вилка смещена, рычаг условный.", mechanism, "v12_detail"),
        ("04", "ОТСЕК И РЫЧАГ", "Габарит STL — зона хода, не рычажок.", interior, "v12_open"),
        ("05", "СЕЧЕНИЕ: РЕЗИСТОР И LED", "Красная ножка укорочена в модели.", section, "v12_slice"),
        ("06", "РАЗДЕЛЬНАЯ ПЕЧАТЬ", "Это CAD: печать и монтаж не проверены.", print_plate, "v12_face"),
    ]
    canvas = Image.new("RGB", (1920, 1800), (10, 18, 19))
    draw = ImageDraw.Draw(canvas)
    draw.text((40, 20), "КЛЕВЕР V12  /  ЦЕНТРАЛЬНЫЙ ПОЛЗУНОК И РЕЗИСТОР", font=font(32, True), fill=(233, 245, 238))
    draw.text((42, 65), "Виртуальная CAD-модель; настоящие размеры рычажка и проводка не проверены", font=font(19), fill=(169, 196, 181))
    with tempfile.TemporaryDirectory() as temp:
        for index, (number, title, note, solids, view) in enumerate(specs):
            target = render_single(solids, temp, f"{number}.png", size=600, ss=1, view=view)
            x, y = 40 + (index % 3) * 625, 110 + (index // 3) * 800
            draw.rounded_rectangle((x, y, x + 600, y + 770), radius=14, fill=(18, 29, 29), outline=(55, 83, 70), width=2)
            draw.text((x + 15, y + 12), number, font=font(19, True), fill=(111, 228, 157))
            draw.text((x + 52, y + 9), title, font=font(19, True), fill=(235, 245, 239))
            image = Image.open(target).convert("RGB")
            image.thumbnail((580, 660), Image.Resampling.LANCZOS)
            canvas.paste(image, (x + (600 - image.width) // 2, y + 66 + (660 - image.height) // 2))
            draw.text((x + 16, y + 735), note, font=font(15, True), fill=(242, 179, 146) if number == "05" else (175, 197, 187))
            print(f"Rendered {number}: {title}", flush=True)
    draw.text((42, 1752), "Выберите размеры по реальной детали; сборка с батареей и изоляция не проверены.",
              font=font(19, True), fill=(241, 171, 139))
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, optimize=True)
    print(f"Wrote {output}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    create(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
