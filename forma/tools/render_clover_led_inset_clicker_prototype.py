"""Render actual V2 prototype geometry; detail and exploded views are static.

The section, separated parts, and visually deflected spring do not simulate
contact forces, material fatigue, printability, electrical fit or safety.
"""
from __future__ import annotations

import argparse
from copy import copy
from pathlib import Path
import sys

import manifold3d as mf
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forma.render import VIEWS, render_single  # noqa: E402
from export_clover_led_threaded_prototype import build_objects  # noqa: E402
from make_clover_led_inset_clicker_prototype import ASSEMBLY, PLATE, COUPON  # noqa: E402
from render_clover_led_threaded_prototype import font  # noqa: E402


def copy_item(obj, manifold=None, offset=None):
    result = copy(obj)
    result.manifold = obj.manifold if manifold is None else manifold
    if offset:
        result.manifold = result.manifold.translate(offset)
    if result.name == "макет_LED":
        result.emissive = ""
        result.emissive_strength = 0
    return result


def button_cutaway(items):
    by = {o.name: o for o in items}
    mask = mf.Manifold.cube([23.6, 19.2, 6.7], True).translate([0, 13.5, 0.05])
    # Real body fragment and actual individual spring/cap, separated above it.
    return [copy_item(by["корпус_клевера"], by["корпус_клевера"].manifold ^ mask),
            copy_item(by["пружина_верх"], offset=[0, 0, 2.7]),
            copy_item(by["лист_верх"], offset=[0, 0, 6.5])]


def thread_cutaway(items):
    by = {o.name: o for o in items}
    mask = mf.Manifold.cube([6.8, 3.4, 8.0], True).translate([16, 1.7, -8.5])
    return [copy_item(by["корпус_клевера"], by["корпус_клевера"].manifold ^ mask),
            copy_item(by["крышка_клевера"], by["крышка_клевера"].manifold ^ mask),
            copy_item(by["винт_правый"])]


def make_overview(out):
    W, H = 2200, 2860
    bg, card, edge = (10, 18, 19), (17, 29, 30), (49, 81, 69)
    white, muted, green, amber = (234, 245, 237), (164, 190, 178), (113, 230, 164), (241, 169, 137)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    d.text((60, 30), "КЛЕВЕР 45 / V2", font=font(47, True), fill=white)
    d.text((62, 97), "Утопленная крышка · ушко по Z · четыре опытные кнопки", font=font(25), fill=muted)
    d.rounded_rectangle((1790, 34, 2140, 90), radius=22, outline=amber, width=2)
    d.text((1810, 49), "НЕ ИСПЫТАНО", font=font(23, True), fill=amber)
    margin, gap, cw, ch = 60, 28, 1026, 630
    cards = [
        ("01", "СЕРДЕЧКИ НА ЛИЦЕ", "front", "Отдельные колпачки выступают примерно на 1,15 мм."),
        ("02", "ВСТАВНАЯ КРЫШКА", "back", "Вокруг крышки — рамка, зазор и мягкая фаска."),
        ("03", "УШКО ПО ТОЛЩИНЕ", "side", "Центры корпуса и ушка совпадают по оси Z."),
        ("04", "КРЫШКА СНЯТА", "exploded", "Без прежних столбиков; держатель здесь только макет."),
        ("05", "ОДИН МЕХАНИЗМ", "button", "Печатная пружина + лапка с выступом; щелчок не испытан."),
        ("06", "РЕЗЬБА В СЕЧЕНИИ", "thread", "Два M2×6, шаг 0,4 мм; мелкая резьба приблизительная."),
        ("07", "ПЕЧАТНЫЕ ДЕТАЛИ", "plate", "11 отдельных деталей; под ушком нужны поддержки."),
        ("08", "ПРОБНИК ПЕРЕД СБОРКОЙ", "coupon", "Одна кнопка, одна пружина и фрагмент настоящего корпуса."),
    ]
    for idx, (num, title, pic, caption) in enumerate(cards):
        col, row = idx % 2, idx // 2
        x, y = margin + col * (cw + gap), 160 + row * (ch + gap)
        d.rounded_rectangle((x, y, x+cw, y+ch), radius=24, fill=card, outline=edge, width=2)
        d.text((x+24, y+18), num, font=font(21, True), fill=green)
        d.text((x+70, y+14), title, font=font(28, True), fill=white)
        p = Image.open(out / f"clover_45_v2_{pic}.png").convert("RGB")
        p = p.crop((int(p.width*.035), int(p.height*.035), int(p.width*.965), int(p.height*.965)))
        p.thumbnail((cw-48, 493), Image.Resampling.LANCZOS)
        img.paste(p, (x+(cw-p.width)//2, y+60+(493-p.height)//2))
        d.text((x+26, y+584), caption, font=font(20), fill=muted)
    d.line((60, 2780, 2140, 2780), fill=edge, width=2)
    d.text((60, 2798), "ПОСАДКА, ЩЕЛЧОК, ВОЗВРАТ И БЕЗОПАСНОСТЬ НЕ ПРОВЕРЕНЫ", font=font(24, True), fill=amber)
    img.save(out / "clover_45_v2_overview.png", optimize=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=ROOT / "docs")
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    source = ASSEMBLY.read_text(encoding="utf-8")
    rest = [copy_item(o) for o in build_objects(source)]
    exploded = [copy_item(o) for o in build_objects(source, explode=14)]
    plate = [o for o in build_objects(PLATE.read_text(encoding="utf-8"))
             if "ЭКСПЕРИМЕНТ_винт" not in o.name]
    coupon = build_objects(COUPON.read_text(encoding="utf-8"))
    front_names = {"корпус_клевера", "макет_LED", "лист_верх", "лист_право", "лист_низ", "лист_лево"}
    back_names = {"корпус_клевера", "крышка_клевера", "ползунок", "винт_левый", "винт_правый"}
    VIEWS.update({
        "c45v2_front": ((0.35, -0.55, 2.8), (0, 1, 0)),
        "c45v2_back": ((0.3, -0.55, -2.8), (0, 1, 0)),
        "c45v2_side": ((1, 0, 0), (0, 0, 1)),
        "c45v2_exploded": ((0.85, -1.15, -1.4), (0, 1, 0)),
        "c45v2_detail": ((1.0, -1.4, 1.3), (0, 0, 1)),
        "c45v2_plate": ((0.3, -0.9, 2.4), (0, 1, 0)),
        "c45v2_thread": ((1.0, -1.7, -0.7), (0, 0, 1)),
    })
    views = (
        ("front", [o for o in rest if o.name in front_names], "c45v2_front", 1100),
        ("back", [o for o in rest if o.name in back_names], "c45v2_back", 1100),
        ("side", [o for o in rest if o.name == "корпус_клевера"], "c45v2_side", 1100),
        ("exploded", exploded, "c45v2_exploded", 1200),
        ("button", button_cutaway(rest), "c45v2_detail", 1100),
        ("thread", thread_cutaway(rest), "c45v2_thread", 1000),
        ("plate", plate, "c45v2_plate", 1200),
        ("coupon", coupon, "c45v2_plate", 1100),
    )
    for name, scene, view, size in views:
        print(f"Render {name}", flush=True)
        render_single(scene, str(args.output), f"clover_45_v2_{name}.png", size=size, ss=2, view=view)
    make_overview(args.output)
    print("Saved", args.output / "clover_45_v2_overview.png")


if __name__ == "__main__":
    main()
