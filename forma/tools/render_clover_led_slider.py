"""Render the direct-slider Forma scene and its experimental orientation.

The section views are clipped from the actual scene, not a mechanism simulator.
The renders do not establish fit, mechanical strength or printing readiness.
"""
from __future__ import annotations

import argparse
from copy import copy
from math import sqrt
from pathlib import Path
import sys

import manifold3d as mf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forma.render import VIEWS, render_single  # noqa: E402
from forma.run import build  # noqa: E402

SCENE = ROOT / "examples" / "clover_keychain_led_slider_concept.forma"
LAYOUT = ROOT / "examples" / "clover_keychain_led_slider_print_layout.forma"
COVER_PARTS = {"крышка_клевера", "вилка_рычажка", "наружный_рычажок",
               "макет_винта_ручки", *(f"шляпка{i}" for i in range(1, 5))}
SECTION_PARTS = {"крышка_клевера", "вилка_рычажка", "наружный_рычажок",
                 "макет_винта_ручки", "макет_штатного_рычага"}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    paths = (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else
             "/System/Library/Fonts/Supplemental/Arial.ttf"),
    )
    for path in paths:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    raise RuntimeError("Install a Cyrillic font such as DejaVu Sans or Arial")


def build_ok(text: str, pos: float):
    result = build(text, overrides={"slider_pos": pos}, analyze_model=False)
    if not result.ok:
        raise RuntimeError(result.error)
    return result


def no_bloom(objects):
    """Disable LED glow on rear-only renders so it doesn't obscure details."""
    result = []
    for obj in objects:
        item = copy(obj)
        if item.name == "макет_LED":
            item.emissive = ""
            item.emissive_strength = 0
        result.append(item)
    return result


def local_section(objects):
    """Section at the mock tab, with lid cropped to an 11 × 10 mm window.

    Local Y points from the holder toward its wire end. Looking from +Y makes
    left/right correspond to the back view with the wires at the top. The
    holder body ends before this section and is deliberately not shown.
    """
    clip = mf.Manifold.cube([11, 0.5, 10], True).translate([0, 11.25, -10.3])
    result = []
    for obj in objects:
        if obj.name not in SECTION_PARTS:
            continue
        item = copy(obj)
        item.manifold = item.manifold.rotate([0, 0, -45]) ^ clip
        if item.manifold.volume() > 1e-8:
            result.append(item)
    return result


def local_slot(objects):
    """Crop just the actual lid near the slot, with the handle removed."""
    clip = mf.Manifold.cube([11, 8, 3], True).translate([0, 11.25, -12.3])
    lid = copy(next(obj for obj in objects if obj.name == "крышка_клевера"))
    lid.manifold = lid.manifold.rotate([0, 0, -45]) ^ clip
    return [lid]


def overview(out: Path) -> None:
    w, h = 2200, 2620
    bg, card, edge = (10, 18, 19), (17, 29, 30), (49, 81, 69)
    white, muted = (232, 245, 237), (165, 190, 178)
    accent, warning = (113, 230, 164), (241, 169, 137)
    image = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(image)
    d.text((60, 28), "КЛЕВЕР  /  ПРЯМОЙ ПОЛЗУНОК", font=font(48, True), fill=white)
    d.text((62, 97), "Симметричный корпус · однотонная крышка · без платы Pololu", font=font(25), fill=muted)
    d.rounded_rectangle((1860, 35, 2135, 87), radius=24, outline=warning, width=2)
    d.text((1883, 48), "КОНЦЕПТ", font=font(25, True), fill=warning)
    margin, gap, cw, ch = 60, 28, 1026, 720

    def card_base(col, row, number, title):
        x, y = margin + col * (cw + gap), 155 + row * (ch + gap)
        d.rounded_rectangle((x, y, x + cw, y + ch), radius=24, fill=card, outline=edge, width=2)
        d.text((x + 24, y + 20), number, font=font(22, True), fill=accent)
        d.text((x + 70, y + 16), title, font=font(29, True), fill=white)
        return x, y

    def picture(path: str, x: int, y: int, width: int, height: int, crop=(0.08, 0.08, 0.92, 0.94)):
        pic = Image.open(out / path).convert("RGB")
        rect = (int(crop[0] * pic.width), int(crop[1] * pic.height),
                int(crop[2] * pic.width), int(crop[3] * pic.height))
        pic = pic.crop(rect)
        pic.thumbnail((width, height), Image.Resampling.LANCZOS)
        image.paste(pic, (x + (width - pic.width) // 2, y + (height - pic.height) // 2))

    x, y = card_base(0, 0, "01", "ЛИЦО")
    picture("clover_slider_front.png", x + 25, y + 67, cw - 50, 570)
    d.text((x + 28, y + 663), "LED включён только как условная визуализация", font=font(21), fill=muted)

    x, y = card_base(1, 0, "02", "ЗАДНЯЯ КРЫШКА")
    picture("clover_slider_back.png", x + 25, y + 67, cw - 50, 570)
    d.text((x + 28, y + 663), "Двигаем ручку вдоль прорези, не нажимаем", font=font(21), fill=muted)

    x, y = card_base(0, 1, "03", "КРЫШКА СНЯТА")
    picture("clover_slider_open.png", x + 25, y + 67, cw - 50, 570)
    d.text((x + 28, y + 663), "Держатель и проводка — необмеренные макеты", font=font(21), fill=muted)

    x, y = card_base(1, 1, "04", "ВИЛКА В ДВУХ ПОЛОЖЕНИЯХ")
    d.text((x + 45, y + 83), "ЛЕВО", font=font(24, True), fill=accent)
    d.text((x + 550, y + 83), "ПРАВО", font=font(24, True), fill=accent)
    picture("clover_slider_section_left.png", x + 18, y + 115, 486, 465, (0.12, 0.14, 0.88, 0.84))
    picture("clover_slider_section_right.png", x + 522, y + 115, 486, 465, (0.12, 0.14, 0.88, 0.84))
    d.text((x + 28, y + 595), "Сечение модели: зелёное — вилка и крышка,", font=font(21), fill=white)
    d.text((x + 28, y + 626), "светлое — ручка; серое — макет ползунка и винт.", font=font(21), fill=white)
    d.text((x + 28, y + 663), "Пружины и чередующего привода нет.", font=font(21), fill=muted)

    x, y = card_base(0, 2, "05", "ОРИЕНТАЦИЯ ДЕТАЛЕЙ")
    picture("clover_slider_layout.png", x + 20, y + 70, cw - 40, 570, (0.04, 0.18, 0.96, 0.82))
    d.text((x + 28, y + 663), "Корпус лицом вниз; вилка и ручка отдельно", font=font(21), fill=muted)

    x, y = card_base(1, 2, "06", "ЧТО ИМЕННО ПОКАЗАНО")
    for yy, title, body in (
        (105, "Прямое переключение", "Вилка охватывает штатный выступ с двух сторон."),
        (245, "Два положения в Forma", "Параметр slider_pos: −0,6 / +0,6 мм."),
        (385, "Размеры в сцене", "Корпус с крышкой: 57 × 65 × 16,3 мм."),
        (525, "До изготовления", "Нужны обмеры, крепёж и проверка прототипа."),
    ):
        d.ellipse((x + 35, y + yy + 7, x + 49, y + yy + 21), fill=accent)
        d.text((x + 70, y + yy), title, font=font(25, True), fill=white)
        d.text((x + 70, y + yy + 45), body, font=font(21), fill=muted)

    d.line((60, 2430, 2140, 2430), fill=edge, width=2)
    d.text((60, 2460), "ПОСАДКА И РЕАЛЬНОЕ ВКЛЮЧЕНИЕ НЕ ПРОВЕРЕНЫ", font=font(30, True), fill=warning)
    d.text((60, 2510), "Положение ON/OFF и ход на настоящем держателе неизвестны. Сцену целиком не печатать.",
           font=font(23), fill=white)
    image.save(out / "clover_slider_views.png", optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene_text = SCENE.read_text(encoding="utf-8")
    left = build_ok(scene_text, -0.6).visible_solids()
    right = build_ok(scene_text, 0.6).visible_solids()
    layout = build_ok(LAYOUT.read_text(encoding="utf-8"), -0.6).visible_solids()
    VIEWS.update({
        "slider_face": ((0, 0, 1), (0, 1, 0)),
        "slider_back": ((0, 0, -1), (0, 1, 0)),
        "slider_holder_back": ((0, 0, -1), (-1 / sqrt(2), 1 / sqrt(2), 0)),
        "slider_slot": ((0, 0, -1), (0, 1, 0)),
        "slider_section": ((0, 1, 0), (0, 0, 1)),
        "slider_layout": ((0.35, -0.85, 2), (0, 1, 0)),
    })
    views = (
        ("front", right, "slider_face", 1100),
        ("back", no_bloom(left), "slider_back", 1100),
        ("open", [o for o in no_bloom(left) if o.name not in COVER_PARTS], "slider_holder_back", 1100),
        ("slot", local_slot(left), "slider_slot", 900),
        ("section_left", local_section(left), "slider_section", 1100),
        ("section_right", local_section(right), "slider_section", 1100),
        ("layout", layout, "slider_layout", 1300),
    )
    for name, objects, view, size in views:
        print(f"Rendering {name}: {len(objects)} solids", flush=True)
        render_single(objects, str(out), f"clover_slider_{name}.png", size=size, ss=2, view=view)
    overview(out)
    print(f"Saved {out / 'clover_slider_views.png'}")


if __name__ == "__main__":
    main()
