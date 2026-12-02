"""Render V9/V10 geometry for review, not photographs of printed parts.

The camera poses approximately follow the user's annotated screenshots; the
original viewer's exact field of view, clipping and object visibility are
unknown. The detail images are also schematic views of the real CAD solids,
not proof of physical function. Requires Pillow, trimesh, embreex, NumPy,
Manifold3D, and DejaVu Sans.
"""
from __future__ import annotations

import argparse
from copy import copy
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.render import VIEWS, render_single  # noqa: E402
from forma.run import build  # noqa: E402
from render_clover_led_v9_cleaned import clipped, font, ray_view  # noqa: E402
import make_clover_led_v10_repaired as maker  # noqa: E402

SPRINGS = tuple("пружина_" + d for d in ("верх", "право", "низ", "лево"))
WIRES = ("плюс_отсека", "минус_отсека")
CASES = (
    ("1", "КАМЕРА У УШКА", (2.2, -5.1, -39.9), 6.6, -57.6, ("корпус_клевера", *SPRINGS, *WIRES)),
    ("2", "СТЫК НАПРАВЛЯЮЩЕЙ", (11.2, 12.5, -6.8), -71.1, 61.1, ("корпус_клевера", *WIRES)),
    ("3", "РЕБРО ОТСЕКА", (15.0, 1.7, -3.2), 13.6, 22.5, ("корпус_клевера", *WIRES)),
    ("4", "ПРУЖИНА ДО УСТАНОВКИ СЕРДЦА", (-30.9, 11.0, 24.2), -125.9, 49.1, ("корпус_клевера", *SPRINGS)),
    ("5", "ПЕРЕМЫЧКА У КОРНЯ", (-17.0, -.8, 3.4), 172.1, 10.9, ("корпус_клевера", "пружина_лево")),
    ("6", "ОПОРА И ПРУЖИНА", (-20.4, -1.5, 2.9), -154.2, 3.9, ("корпус_клевера", "пружина_лево")),
)


def compare(old, new, output):
    width, row_height, pad, panel_w = 1720, 735, 40, 800
    height = 140 + len(CASES)*row_height + 70
    img = Image.new("RGB", (width, height), (10, 18, 19))
    draw = ImageDraw.Draw(img)
    draw.text((pad, 22), "КЛЕВЕР V10  /  СРАВНЕНИЕ С V9", font=font(32, True), fill=(235, 245, 239))
    draw.text((pad, 70), "CAD, НЕ ПЕЧАТЬ  •  камера и видимость лишь приблизительно соответствуют снимкам", font=font(20), fill=(169, 196, 181))
    for i, (number, title, eye, az, el, names) in enumerate(CASES):
        y = 130 + i*row_height
        draw.text((pad, y), f"{number}  {title}", font=font(24, True), fill=(229, 241, 234))
        for col, (tag, objects) in enumerate((("V9 / ДО", old), ("V10 / ПОСЛЕ", new))):
            x = pad + col*(panel_w+40)
            draw.rounded_rectangle((x, y+35, x+panel_w, y+697), radius=12, fill=(19, 30, 29), outline=(55, 83, 70), width=2)
            draw.text((x+15, y+42), tag, font=font(18, True), fill=(111, 228, 157))
            picture = ray_view(eye, az, el, 800, 696, [objects[name] for name in names])
            picture.thumbnail((panel_w-16, 625), Image.Resampling.LANCZOS)
            img.paste(picture, (x+(panel_w-picture.width)//2, y+70+(625-picture.height)//2))
        print(f"Rendered comparison {number}", flush=True)
    draw.text((pad, height-48), "Провода условные; перегородка пересекает конец тела канала. Реальная проводка не проверена.",
              font=font(18, True), fill=(241, 171, 139))
    output.parent.mkdir(parents=True, exist_ok=True)
    img.save(output, optimize=True)
    print(f"Wrote {output}", flush=True)


def details(objects, output):
    VIEWS.update({
        "v10_face": ((0, 0, 1), (0, 1, 0)),
        "v10_open": ((.4, -.7, -1.8), (0, -1, 0)),
        "v10_detail": ((.4, -.5, -1), (0, -1, 0)),
        "v10_spring": ((.2, -.3, 1.8), (0, 1, 0)),
        "v10_stop": ((-.3, 1, 1.7), (0, 0, 1)),
        "v10_screw": ((.8, -1.8, .6), (0, 0, 1)),
    })
    led = copy(objects["макет_LED"])
    led.emissive, led.emissive_strength = "", 0
    face = [objects["корпус_клевера"], *(objects["лист_"+d] for d in ("верх", "право", "низ", "лево")), led]
    heart = copy(objects["сердце_мест"])
    heart.color = "#66d976"
    spring = copy(objects["пружина_верх_мест"])
    spring.color = "#d5e4dc"
    stop = copy(objects["фиксатор_сердца"])
    stop.color = "#f5a064"
    screw = copy(objects["винт_Р3_мест"])
    screw.color = "#c8dae1"
    views = [
        ("01", "ЛИЦО", "Четыре сердца; LED условный.", face, "v10_face"),
        ("02", "ВНУТРЕННЯЯ СТОРОНА", "Перегородка у ушка восстановлена.", [objects["корпус_клевера"]], "v10_open"),
        ("03", "КАМЕРА У УШКА", "Конец тела канала частично занят стенкой.", [clipped(objects, "корпус_клевера", [-15, 7, -13], [15, 22, 5])], "v10_detail"),
        ("04", "УПОР КОРНЯ ПРУЖИНЫ", "Упор — часть сердца, оно скрыто для обзора.", [clipped(objects, "корпус_клевера", [-8, 12, 1], [7, 19, 4.5]), spring, stop], "v10_stop"),
        ("05", "ИЗНАНКА СЕРДЦА", "Стопор входит в тело колпачка.", [heart], "v10_detail"),
        ("06", "РЕБРО ОТСЕКА", "Торец ребра теперь на уровне балки.", [clipped(objects, "корпус_клевера", [10, 6, -8.5], [15, 12.5, -3.5])], "v10_detail"),
        ("07", "ОПЫТНЫЙ ВИНТ", "Парная P3×0,8; не стандартная ISO M3.", [screw], "v10_screw"),
        ("08", "ПРОРЕЗНАЯ ПРУЖИНА", "0,8 мм; до установки сердца удерживать.", [spring], "v10_spring"),
    ]
    img = Image.new("RGB", (2200, 3500), (10, 18, 19))
    draw = ImageDraw.Draw(img)
    draw.text((55, 26), "КЛЕВЕР V10  /  ДЕТАЛИ МОДЕЛИ", font=font(41, True), fill=(235, 245, 239))
    draw.text((58, 86), "Визуализация редактируемой CAD-геометрии, а не фотография печати", font=font(23), fill=(169, 196, 181))
    with tempfile.TemporaryDirectory() as temp:
        for index, (number, title, note, solids, view) in enumerate(views):
            target = render_single(solids, temp, number+".png", size=860, ss=2, view=view)
            x, y = 55 + (index % 2)*1065, 145 + (index // 2)*817
            draw.rounded_rectangle((x, y, x+1035, y+790), radius=20, fill=(18, 29, 29), outline=(55, 83, 70), width=2)
            draw.text((x+20, y+15), number, font=font(20, True), fill=(111, 228, 157))
            draw.text((x+67, y+11), title, font=font(26, True), fill=(235, 245, 239))
            picture = Image.open(target).convert("RGB").crop((45, 65, 815, 815))
            picture.thumbnail((990, 660), Image.Resampling.LANCZOS)
            img.paste(picture, (x+(1035-picture.width)//2, y+57+(660-picture.height)//2))
            draw.text((x+22, y+745), note, font=font(20), fill=(175, 197, 187))
            print(f"Rendered detail {number}", flush=True)
    draw.text((58, 3440), "НЕ ФИЗИЧЕСКАЯ ПЕЧАТЬ: посадка, возврат, прочность и безопасность не подтверждены.",
              font=font(22, True), fill=(241, 171, 139))
    output.parent.mkdir(parents=True, exist_ok=True)
    img.save(output, optimize=True)
    print(f"Wrote {output}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", choices=("comparison", "details", "both"), default="both")
    ap.add_argument("--comparison", type=Path, default=ROOT / "examples" / "clover_V10_REPAIRED_marked_views.png")
    ap.add_argument("--details", type=Path, default=ROOT / "examples" / "clover_V10_REPAIRED_visual_review.png")
    args = ap.parse_args()

    def load(path):
        result = build(path.read_text(encoding="utf-8"), analyze_model=False)
        if not result.ok:
            raise ValueError(result.error)
        return result.scene.objects
    new = load(maker.ASSEMBLY)
    if args.only in ("comparison", "both"):
        compare(load(maker.SOURCE), new, args.comparison)
    if args.only in ("details", "both"):
        details(new, args.details)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
