"""Render actual geometry of the unverified 45 mm clover prototype.

The installation views are static, sampled CAD poses rather than a physical
assembly test. The 3MF print plate, not these pictures, is the print layout.
"""
from __future__ import annotations

from copy import copy
from pathlib import Path
import argparse
import sys
import tempfile

import manifold3d as mf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forma.render import VIEWS, render_single  # noqa: E402
from forma.run import build  # noqa: E402
from make_clover_led_threaded_prototype import ASSEMBLY, PLATE  # noqa: E402

COVER = {"крышка_клевера", "ползунок", "винт_левый", "винт_правый"}


def font(size, bold=False):
    for path in (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
    ):
        if path.exists():
            return ImageFont.truetype(str(path), size)
    raise RuntimeError("A Cyrillic font such as DejaVu Sans is required")


def objects(script, **kwargs):
    built = build(script, overrides=kwargs, analyze_model=False)
    if not built.ok:
        raise ValueError(built.error)
    return built.visible_solids()


def no_glow(items):
    result = []
    for obj in items:
        obj = copy(obj)
        if obj.name == "макет_LED":
            obj.emissive = ""
            obj.emissive_strength = 0
        result.append(obj)
    return result


def install_pose(items, angle, dz):
    """Actual lid clipped around the slot and actual slider, not a drawing."""
    by = {o.name: o for o in items}
    lid = copy(by["крышка_клевера"])
    lid.manifold ^= mf.Manifold.cube([18, 15, 6], True).translate([0, 13.8, -11.8])
    slider = copy(by["ползунок"])
    slider.manifold = (slider.manifold.translate([0, -13.8, 0]).rotate([0, 0, angle])
                       .translate([0, 13.8, dz]))
    return [lid, slider]


def thread_pose(items):
    by = {o.name: o for o in items}
    body, screw = copy(by["корпус_клевера"]), copy(by["винт_правый"])
    # Half of the body near the axis exposes the helical female cutter; the
    # screw stays whole. The cut wall itself is not a separate printed part.
    clip = mf.Manifold.cube([6.2, 3.1, 7.0], True).translate([17.25, 1.55, -8.65])
    body.manifold ^= clip
    return [body, screw]


def make_overview(out):
    width, height = 2200, 2480
    bg, card, edge = (10, 18, 19), (17, 29, 30), (49, 81, 69)
    white, muted, green, orange = (234, 245, 237), (164, 190, 178), (113, 230, 164), (241, 169, 137)
    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)
    draw.text((60, 30), "КЛЕВЕР 45  /  ПРОТОТИП", font=font(46, True), fill=white)
    draw.text((62, 96), "Цельный ползунок · два M2 · симметричный корпус", font=font(25), fill=muted)
    draw.rounded_rectangle((1855, 35, 2140, 88), radius=22, outline=orange, width=2)
    draw.text((1880, 48), "НЕ ПРОДУКТ", font=font(23, True), fill=orange)
    margin, gap, cw, ch = 60, 28, 1026, 710

    def cardbase(col, row, number, title):
        x, y = margin + col * (cw + gap), 155 + row * (ch + gap)
        draw.rounded_rectangle((x, y, x + cw, y + ch), radius=24, fill=card, outline=edge, width=2)
        draw.text((x + 24, y + 18), number, font=font(21, True), fill=green)
        draw.text((x + 70, y + 14), title, font=font(28, True), fill=white)
        return x, y

    def picture(name, x, y, w, h, crop=(.06, .07, .94, .94)):
        part = Image.open(out / f"clover_45_{name}.png").convert("RGB")
        part = part.crop((int(part.width * crop[0]), int(part.height * crop[1]),
                          int(part.width * crop[2]), int(part.height * crop[3])))
        part.thumbnail((w, h), Image.Resampling.LANCZOS)
        img.paste(part, (x + (w-part.width)//2, y + (h-part.height)//2))

    x, y = cardbase(0, 0, "01", "ЛИЦО И УШКО")
    picture("front", x+25, y+66, cw-50, 560)
    draw.text((x+28, y+654), "Симметричный цветок 45×45 мм; ушко по центру", font=font(21), fill=muted)
    x, y = cardbase(1, 0, "02", "ЗАДНЯЯ КРЫШКА")
    picture("back", x+25, y+66, cw-50, 560)
    draw.text((x+28, y+654), "Два винта; цельная ручка движется влево/вправо", font=font(21), fill=muted)
    x, y = cardbase(0, 1, "03", "КРЫШКА СНЯТА")
    picture("open", x+25, y+66, cw-50, 560)
    draw.text((x+28, y+654), "Держатель вертикальный; провода — только макет", font=font(21), fill=muted)
    x, y = cardbase(1, 1, "04", "РАЗНЕСЁННЫЙ ВИД")
    picture("exploded", x+25, y+66, cw-50, 560, (.04, .04, .96, .96))
    draw.text((x+28, y+654), "Резьбовые гнёзда в корпусе; гаек и вставок нет", font=font(21), fill=muted)
    x, y = cardbase(0, 2, "05", "УСТАНОВКА ПОЛЗУНКА")
    draw.text((x+95, y+75), "1 / 90°", font=font(23, True), fill=green)
    draw.text((x+610, y+75), "2 / РАБОТА", font=font(23, True), fill=green)
    picture("install", x+10, y+118, 490, 450, (.08, .08, .92, .92))
    picture("installed", x+526, y+118, 490, 450, (.08, .08, .92, .92))
    draw.text((x+28, y+592), "Вставить через щель с поворотом, затем развернуть.", font=font(21), fill=white)
    draw.text((x+28, y+628), "Вилка заходит на штатный выступ при установке крышки.", font=font(21), fill=muted)
    x, y = cardbase(1, 2, "06", "СТОЛ ДЛЯ ПЕЧАТИ")
    picture("plate", x+25, y+66, cw-50, 520, (.03, .03, .97, .97))
    draw.text((x+28, y+592), "Корпус + 4 цвета, крышка, цельный ползунок.", font=font(21), fill=white)
    draw.text((x+28, y+628), "Два пластиковых винта на общем столе — эксперимент.", font=font(21), fill=orange)
    draw.line((60, 2392, 2140, 2392), fill=edge, width=2)
    draw.text((60, 2412), "ПОСАДКА, ПРОЧНОСТЬ И БЕЗОПАСНОСТЬ НЕ ПРОВЕРЕНЫ", font=font(27, True), fill=orange)
    img.save(out / "clover_45_prototype_views.png", optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    assembly = ASSEMBLY.read_text(encoding="utf-8")
    middle = no_glow(objects(assembly, slider_pos=0, explode=0))
    left = no_glow(objects(assembly, slider_pos=-0.6, explode=0))
    exploded = no_glow(objects(assembly, slider_pos=-0.6, explode=14))
    plate = objects(PLATE.read_text(encoding="utf-8"), slider_pos=0, explode=0)
    VIEWS.update({
        "c45_front": ((0, 0, 1), (0, 1, 0)),
        "c45_back": ((0, 0, -1), (0, 1, 0)),
        "c45_exploded": ((.9, -1.15, -1.5), (0, 1, 0)),
        "c45_plate": ((.30, -.85, 2), (0, 1, 0)),
        "c45_detail": ((1, -1.7, -1.1), (0, 0, 1)),
        "c45_thread": ((1, -1.8, -.6), (0, 0, 1)),
    })
    views = (
        ("front", middle, "c45_front", 1000),
        ("back", left, "c45_back", 1000),
        ("open", [o for o in middle if o.name not in COVER], "c45_back", 1000),
        ("exploded", exploded, "c45_exploded", 1200),
        ("install", install_pose(middle, 90, -2), "c45_detail", 900),
        ("installed", install_pose(middle, 0, 0), "c45_detail", 900),
        ("plate", plate, "c45_plate", 1200),
        ("threads", thread_pose(middle), "c45_thread", 1000),
    )
    for name, scene, view, size in views:
        print(f"Render {name}", flush=True)
        render_single(scene, str(args.output), f"clover_45_{name}.png", size=size, ss=2, view=view)
    make_overview(args.output)
    print(f"Saved {args.output / 'clover_45_prototype_views.png'}")


if __name__ == "__main__":
    main()
