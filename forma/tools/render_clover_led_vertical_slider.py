"""Render the vertical-slider concept and its experimental orientation.

Sections are clipped from the actual static scene; the exploded picture is a
translation, not a mechanical simulation. Nothing here proves fit or safety.
"""
from __future__ import annotations

import argparse
from copy import copy
from pathlib import Path
import sys
import tempfile

import manifold3d as mf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forma.render import VIEWS, render_single  # noqa: E402
from forma.run import build  # noqa: E402

SCENE = ROOT / "examples" / "clover_keychain_led_vertical_slider_concept.forma"
LAYOUT = ROOT / "examples" / "clover_keychain_led_vertical_slider_layout.forma"
COVER = {"крышка_клевера", "вилка_рычажка", "наружный_рычажок",
         "макет_винта_ручки", "винт_левый", "винт_правый"}
SECTION = {"крышка_клевера", "вилка_рычажка", "наружный_рычажок",
           "макет_винта_ручки", "макет_штатного_рычага"}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else
             "/System/Library/Fonts/Supplemental/Arial.ttf"),
    )
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    raise RuntimeError("Install a Cyrillic font such as DejaVu Sans or Arial")


def scene(text: str, position: float, explode: float = 0):
    result = build(text, overrides={"slider_pos": position, "explode": explode}, analyze_model=False)
    if not result.ok:
        raise RuntimeError(result.error)
    return result.visible_solids()


def without_glow(objects):
    result = []
    for obj in objects:
        item = copy(obj)
        if item.name == "макет_LED":
            item.emissive = ""
            item.emissive_strength = 0
        result.append(item)
    return result


def section(objects):
    # Plane intersects both prongs, the mock tab and the off-centre handle
    # screw. These are actual clipped solids, including the untapped pilot.
    clip = mf.Manifold.cube([12, 0.5, 10], True).translate([0, 11.7, -10.3])
    result = []
    for obj in objects:
        if obj.name in SECTION:
            item = copy(obj)
            item.manifold = item.manifold ^ clip
            if item.manifold.volume() > 1e-8:
                result.append(item)
    return result


def overview(out: Path) -> None:
    w, h = 2200, 2620
    bg, card, edge = (10, 18, 19), (17, 29, 30), (49, 81, 69)
    white, muted, accent, warn = (232, 245, 237), (165, 190, 178), (113, 230, 164), (241, 169, 137)
    image = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(image)
    draw.text((60, 28), "КЛЕВЕР  /  ВЕРТИКАЛЬНЫЙ ПОЛЗУНОК", font=font(45, True), fill=white)
    draw.text((62, 97), "Меньше площадь · прямой ход влево/вправо · 2 винта крышки", font=font(24), fill=muted)
    draw.rounded_rectangle((1860, 35, 2135, 87), radius=24, outline=warn, width=2)
    draw.text((1882, 48), "КОНЦЕПТ", font=font(25, True), fill=warn)
    margin, gap, cw, ch = 60, 28, 1026, 720

    def card_base(col, row, number, title):
        x, y = margin + col * (cw + gap), 155 + row * (ch + gap)
        draw.rounded_rectangle((x, y, x + cw, y + ch), radius=24, fill=card, outline=edge, width=2)
        draw.text((x + 24, y + 20), number, font=font(22, True), fill=accent)
        draw.text((x + 70, y + 16), title, font=font(29, True), fill=white)
        return x, y

    def picture(name, x, y, width, height, crop=(0.08, 0.08, 0.92, 0.94)):
        pic = Image.open(out / f"clover_vertical_{name}.png").convert("RGB")
        rect = (int(crop[0] * pic.width), int(crop[1] * pic.height),
                int(crop[2] * pic.width), int(crop[3] * pic.height))
        pic = pic.crop(rect)
        pic.thumbnail((width, height), Image.Resampling.LANCZOS)
        image.paste(pic, (x + (width - pic.width) // 2, y + (height - pic.height) // 2))

    x, y = card_base(0, 0, "01", "ЛИЦО И УШКО")
    picture("front", x + 25, y + 67, cw - 50, 570)
    draw.text((x + 28, y + 663), "Ушко и отверстие на центральной оси X = 0", font=font(21), fill=muted)

    x, y = card_base(1, 0, "02", "ЗАДНЯЯ КРЫШКА")
    picture("back", x + 25, y + 67, cw - 50, 570)
    draw.text((x + 28, y + 663), "Два боковых винта; ручка движется по стрелкам", font=font(21), fill=muted)

    x, y = card_base(0, 1, "03", "КРЫШКА СНЯТА")
    picture("open", x + 25, y + 67, cw - 50, 570)
    draw.text((x + 28, y + 663), "Отсек вертикально; проводка — условный макет", font=font(21), fill=muted)

    x, y = card_base(1, 1, "04", "ВИНТЫ ЦЕЛИКОМ")
    picture("exploded", x + 25, y + 67, cw - 50, 570, (0.05, 0.05, 0.95, 0.95))
    draw.text((x + 28, y + 663), "Два M2×6 и один M1,4×3; резьба упрощена", font=font(21), fill=muted)

    x, y = card_base(0, 2, "05", "ВИЛКА В ДВУХ ПОЛОЖЕНИЯХ")
    draw.text((x + 45, y + 83), "ЛЕВО", font=font(24, True), fill=accent)
    draw.text((x + 550, y + 83), "ПРАВО", font=font(24, True), fill=accent)
    picture("section_left", x + 18, y + 115, 486, 465, (0.12, 0.14, 0.88, 0.84))
    picture("section_right", x + 522, y + 115, 486, 465, (0.12, 0.14, 0.88, 0.84))
    draw.text((x + 28, y + 595), "Вилка обхватывает макет штатного ползунка;", font=font(21), fill=white)
    draw.text((x + 28, y + 626), "чёрный зазор — условный люфт, не уплотнение.", font=font(21), fill=white)
    draw.text((x + 28, y + 663), "Ход и направление ON/OFF не обмерены.", font=font(21), fill=muted)

    x, y = card_base(1, 2, "06", "РАЗМЕРЫ И КРЕПЁЖ")
    for yy, title, body in (
        (105, "Контур цветка: 50 × 50 мм", "Было 57 × 57 мм; площадь уменьшена примерно на 23%."),
        (245, "Корпус с крышкой и ушком", "50 × 58 × 16,3 мм без LED и наружной ручки."),
        (385, "Два винта крышки", "M2×6 DIN 965H + латунные термовставки M2×3."),
        (525, "Перед изготовлением", "Обмерить держатель и испытать посадки и прочность."),
    ):
        draw.ellipse((x + 35, y + yy + 7, x + 49, y + yy + 21), fill=accent)
        draw.text((x + 70, y + yy), title, font=font(25, True), fill=white)
        draw.text((x + 70, y + yy + 45), body, font=font(21), fill=muted)

    draw.line((60, 2430, 2140, 2430), fill=edge, width=2)
    draw.text((60, 2460), "ПОСАДКА И БЕЗОПАСНОСТЬ БАТАРЕЙКИ НЕ ПРОВЕРЕНЫ", font=font(29, True), fill=warn)
    draw.text((60, 2510), "Сцену целиком не печатать. Резьба, проводка и реальные усилия показаны условно.",
              font=font(23), fill=white)
    image.save(out / "clover_vertical_views.png", optimize=True)


def hardware_guide(objects, out: Path) -> None:
    """Show actual simplified CAD solids, each enlarged independently."""
    by_name = {o.name: o for o in objects}
    image = Image.new("RGB", (2100, 1160), (10, 18, 19))
    draw = ImageDraw.Draw(image)
    white, muted, accent, warn = (232, 245, 237), (165, 190, 178), (113, 230, 164), (241, 169, 137)
    draw.text((55, 32), "КРЕПЁЖ  /  ПОЛНЫЕ МАКЕТЫ ДЕТАЛЕЙ", font=font(46, True), fill=white)
    draw.text((57, 100), "Стержни показаны целиком; для заказа нужны настоящие металлические детали.",
              font=font(25), fill=muted)
    rows = (
        ("01  КРЫШКА", "M2 × 6  ·  2 шт.", "винт_левый", (
            "Accu SIK-M2-6-A2", "DIN 965H, PH0, потай 90°",
            "Головка Ø3,5–3,8 мм", "6 мм — длина вместе с головкой")),
        ("02  КОРПУС", "M2 × 3  ·  2 шт.", "втулка_левый", (
            "CNC Kitchen TC-M2x3.0", "Термовставка, латунь",
            "Внешний Ø3,6 мм", "Гнездо до вплавления Ø3,2 мм")),
        ("03  РУЧКА", "M1,4 × 3  ·  1 шт.", "макет_винта_ручки", (
            "Accu SIK-M1.4-3-A2", "DIN 965H, PH0, потай 90°",
            "Головка Ø2,6 мм", "Пилот Ø1,1 мм под метчик M1,4")),
    )
    VIEWS["vertical_hardware"] = ((1, -1.5, -0.45), (0, 0, 1))
    with tempfile.TemporaryDirectory() as td:
        for i, (label, title, objname, lines) in enumerate(rows):
            x, y = 55 + i * 672, 165
            draw.rounded_rectangle((x, y, x + 646, 1035), radius=24,
                                   fill=(17, 29, 30), outline=(49, 81, 69), width=2)
            draw.text((x + 28, y + 21), label, font=font(22, True), fill=accent)
            draw.text((x + 28, y + 58), title, font=font(34, True), fill=white)
            render_single([by_name[objname]], td, f"{i}.png", size=600, ss=2,
                          view="vertical_hardware")
            part = Image.open(Path(td) / f"{i}.png").convert("RGB").crop((50, 32, 550, 560))
            part.thumbnail((530, 530), Image.Resampling.LANCZOS)
            image.paste(part, (x + (646 - part.width) // 2, y + 118))
            for j, line in enumerate(lines):
                draw.text((x + 28, y + 688 + 37 * j), line, font=font(22, j == 0),
                          fill=white if j == 0 else muted)
    draw.text((55, 1072), "МАСШТАБ У КАЖДОЙ ДЕТАЛИ СВОЙ · РЕЗЬБА И НАКАТКА НЕ НАРИСОВАНЫ",
              font=font(25, True), fill=warn)
    draw.text((55, 1114), "Посадки, сборку и прочность проверить с реальными деталями; наличие и доставку уточнить у продавца.",
              font=font(21), fill=white)
    image.save(out / "clover_vertical_hardware.png", optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    text = SCENE.read_text(encoding="utf-8")
    left = without_glow(scene(text, -0.6))
    right = scene(text, 0.6)
    exploded = without_glow(scene(text, -0.6, 14))
    layout = scene(LAYOUT.read_text(encoding="utf-8"), -0.6)
    VIEWS.update({
        "vertical_front": ((0, 0, 1), (0, 1, 0)),
        "vertical_back": ((0, 0, -1), (0, 1, 0)),
        "vertical_exploded": ((0.9, -1.15, -1.5), (0, 1, 0)),
        "vertical_section": ((0, 1, 0), (0, 0, 1)),
        "vertical_layout": ((0.35, -0.85, 2), (0, 1, 0)),
    })
    views = (
        ("front", right, "vertical_front", 1100),
        ("back", left, "vertical_back", 1100),
        ("open", [o for o in left if o.name not in COVER], "vertical_back", 1100),
        ("exploded", exploded, "vertical_exploded", 1300),
        ("section_left", section(left), "vertical_section", 1000),
        ("section_right", section(right), "vertical_section", 1000),
        ("layout", layout, "vertical_layout", 1300),
    )
    for name, objects, view, size in views:
        print(f"Rendering {name}: {len(objects)} solids", flush=True)
        render_single(objects, str(out), f"clover_vertical_{name}.png", size=size, ss=2, view=view)
    overview(out)
    hardware_guide(left, out)
    print(f"Saved {out / 'clover_vertical_views.png'} and {out / 'clover_vertical_hardware.png'}")


if __name__ == "__main__":
    main()
