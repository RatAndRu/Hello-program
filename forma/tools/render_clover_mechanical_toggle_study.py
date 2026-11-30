"""Draw a conceptual, non-printable study of a mechanical clover switch.

The figure assumes an unspecified indexer turns an eccentric by 180 degrees
per complete press/release. It does NOT design that indexer, its return spring,
the fork, the stops, or an assembly that fits the actual battery holder.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "clover_mechanical_toggle_study.png"


def ideal_pin(angle: float, eccentricity: float) -> tuple[float, float]:
    """Pin in a hypothetical XY crank-and-slot linkage, not a mechanism model."""
    if not math.isfinite(angle) or not math.isfinite(eccentricity) or eccentricity <= 0:
        raise ValueError("angle must be finite and eccentricity positive and finite")
    return eccentricity * math.cos(angle), eccentricity * math.sin(angle)


def ideal_index_angle(complete_presses: int) -> float:
    """Assumed left-hand start and half-turn after each full input cycle."""
    if not isinstance(complete_presses, int) or isinstance(complete_presses, bool) or complete_presses < 0:
        raise ValueError("complete_presses must be a nonnegative integer")
    return math.pi * (1 + complete_presses)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else
             "/System/Library/Fonts/Supplemental/Arial.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    raise RuntimeError("Install a Cyrillic font such as DejaVu Sans or Arial")


def arrow(draw, start, end, color, width=5, head=17):
    x1, y1 = start
    x2, y2 = end
    angle = math.atan2(y2 - y1, x2 - x1)
    draw.line((x1, y1, x2, y2), fill=color, width=width)
    sides = [
        (x2 - head * math.cos(angle - 0.52), y2 - head * math.sin(angle - 0.52)),
        (x2 - head * math.cos(angle + 0.52), y2 - head * math.sin(angle + 0.52)),
    ]
    draw.polygon([(x2, y2), *sides], fill=color)


def dashed_box(draw, box, fill, outline, radius=22, width=3, dash=14):
    """Rounded card with a dashed top edge highlighting unspecified design."""
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)
    x0, y0, x1, _ = box
    # The short dashes explicitly mark the missing indexer, not a cut line.
    for x in range(x0 + 24, x1 - 24, dash * 2):
        draw.line((x, y0 + 9, min(x + dash, x1 - 24), y0 + 9), fill=outline, width=3)


def state_panel(draw, x: int, y: int, presses: int):
    width, height = 910, 650
    white = (235, 246, 240)
    muted = (169, 194, 180)
    accent = (118, 220, 160)
    gold = (250, 199, 95)
    bg = (18, 31, 31)
    edge = (48, 82, 69)
    green = (42, 134, 93)
    green_light = (99, 209, 147)
    dark = (13, 24, 24)

    draw.rounded_rectangle((x, y, x + width, y + height), radius=24, fill=bg, outline=edge, width=3)
    title = "A   ПЕРВОЕ ПОЛОЖЕНИЕ" if presses == 0 else "B   ВТОРОЕ ПОЛОЖЕНИЕ"
    label = "Условно: OFF" if presses == 0 else "Условно: ON"
    draw.text((x + 30, y + 22), title, font=font(31, True), fill=white)
    draw.text((x + 30, y + 68), label + " · вид в плане, не в масштабе", font=font(23), fill=muted)

    # The disk's axis is fixed; only the pin and the guided yoke move. All
    # lengths below are drawing pixels, not inferred hardware dimensions.
    cx, cy, e = x + 455, y + 255, 60.0
    dx, dy = ideal_pin(ideal_index_angle(presses), e)
    px, py = cx + dx, cy + dy
    rod_x = px  # a long slot parallel to Y permits the pin's Y component
    disk_r = 106
    draw.ellipse((cx - disk_r, cy - disk_r, cx + disk_r, cy + disk_r),
                 fill=(26, 49, 40), outline=(79, 145, 105), width=4)
    draw.ellipse((cx - e, cy - e, cx + e, cy + e), outline=(105, 148, 112), width=2)

    # Fixed end of the real holder; the internal switch is NOT modeled here.
    holder_y = y + 500
    draw.rounded_rectangle((x + 132, holder_y, x + width - 132, holder_y + 68),
                           radius=12, fill=(65, 76, 72), outline=(125, 145, 132), width=3)
    draw.rounded_rectangle((cx - 170, holder_y - 8, cx + 170, holder_y + 18),
                           radius=8, fill=(10, 16, 15), outline=(109, 124, 112), width=2)

    # Green guided fork: the upright slot lets the crank pin trace a circle
    # while its X coordinate translates the fork. The U-shaped end straddles
    # the switch tab in the travel direction; the clearance is schematic.
    draw.rounded_rectangle((rod_x - 40, cy - 90, rod_x + 40, holder_y - 69),
                           radius=16, fill=green, outline=green_light, width=3)
    draw.rounded_rectangle((rod_x - 15, cy - 76, rod_x + 15, cy + 76),
                           radius=13, fill=dark, outline=green_light, width=3)
    draw.rounded_rectangle((rod_x - 78, holder_y - 106, rod_x + 78, holder_y - 70),
                           radius=7, fill=green, outline=green_light, width=3)
    draw.rectangle((rod_x - 78, holder_y - 76, rod_x - 40, holder_y - 5),
                   fill=green, outline=green_light, width=3)
    draw.rectangle((rod_x + 40, holder_y - 76, rod_x + 78, holder_y - 5),
                   fill=green, outline=green_light, width=3)
    # A nominal lever in the open end of the U. It is not a measured shape.
    draw.rounded_rectangle((rod_x - 22, holder_y - 55, rod_x + 22, holder_y + 7),
                           radius=4, fill=(198, 207, 197), outline=(244, 246, 236), width=3)
    draw.ellipse((px - 13, py - 13, px + 13, py + 13), fill=gold, outline=(255, 224, 157), width=3)
    # Axis marker deliberately remains fixed between the two panels.
    draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=(226, 240, 230))
    draw.line((cx - 14, cy, cx + 14, cy), fill=(226, 240, 230), width=2)
    draw.line((cx, cy - 14, cx, cy + 14), fill=(226, 240, 230), width=2)

    draw.text((x + 40, y + 150), "ось", font=font(22), fill=white)
    arrow(draw, (x + 115, y + 170), (cx - 15, cy - 12), white, width=3, head=12)
    draw.text((x + width - 230, y + 150), "палец в пазу", font=font(22), fill=gold)
    arrow(draw, (x + width - 250, y + 177), (px + 18, py - 10), gold, width=3, head=12)
    draw.text((x + 35, holder_y - 110), "вилка", font=font(23, True), fill=green_light)
    arrow(draw, (x + 115, holder_y - 90), (rod_x - 84, holder_y - 57), green_light, width=3, head=12)
    draw.text((x + 166, holder_y + 23), "неподвижный торец держателя", font=font(21), fill=(220, 229, 221))
    arrow(draw, (x + 265, y + 602), (x + 645, y + 602), muted, width=3, head=12)
    arrow(draw, (x + 645, y + 602), (x + 265, y + 602), muted, width=3, head=12)
    draw.text((x + 226, y + 616), "перемещение штатного ползунка", font=font(20), fill=muted)


def draw_study(output: Path) -> None:
    image = Image.new("RGB", (1920, 1370), (10, 18, 19))
    draw = ImageDraw.Draw(image)
    white = (235, 246, 240)
    muted = (169, 194, 180)
    accent = (118, 220, 160)
    amber = (249, 196, 112)
    card = (18, 31, 31)
    edge = (48, 82, 69)

    draw.text((60, 28), "КЛЕВЕР  /  КНОПКА БЕЗ ПЛАТЫ", font=font(44, True), fill=white)
    draw.text((63, 88), "Идея с вилкой вокруг штатного ползунка · схематично, не в масштабе",
              font=font(25), fill=muted)
    draw.rounded_rectangle((1570, 34, 1860, 80), radius=20, outline=amber, width=2)
    draw.text((1591, 43), "НЕ ДЛЯ ПЕЧАТИ", font=font(20, True), fill=amber)

    # Functional blocks, not physical parts or an assembly drawing.
    boxes = [(55, 154, 515, 360), (585, 154, 1225, 360), (1295, 154, 1865, 360)]
    draw.rounded_rectangle(boxes[0], radius=22, fill=card, outline=edge, width=3)
    dashed_box(draw, boxes[1], fill=(39, 32, 25), outline=amber)
    draw.rounded_rectangle(boxes[2], radius=22, fill=card, outline=edge, width=3)
    draw.text((80, 178), "1   ОДНА КНОПКА", font=font(27, True), fill=white)
    draw.text((80, 228), "Нажали ↓   Отпустили ↑", font=font(24), fill=accent)
    draw.text((80, 277), "Пружина возвращает", font=font(21), fill=muted)
    draw.text((80, 311), "наружную кнопку.", font=font(21), fill=muted)
    draw.text((610, 178), "2   УЗЕЛ ИНДЕКСАЦИИ", font=font(27, True), fill=white)
    draw.text((610, 227), "Задуман: 180° за цикл нажатие–отпускание", font=font(23), fill=amber)
    draw.text((610, 275), "Механизм поворота, удержание и пружины", font=font(20), fill=muted)
    draw.text((610, 308), "ещё не спроектированы и не проверены.", font=font(20, True), fill=amber)
    draw.text((1320, 178), "3   ДИСК И ВИЛКА", font=font(27, True), fill=white)
    draw.text((1320, 227), "Двигают ползунок туда и обратно.", font=font(22), fill=accent)
    draw.text((1320, 275), "Сам выключатель находится", font=font(21), fill=muted)
    draw.text((1320, 309), "в батарейном держателе.", font=font(21), fill=muted)
    arrow(draw, (523, 257), (573, 257), accent, width=5, head=13)
    arrow(draw, (1233, 257), (1283, 257), accent, width=5, head=13)

    state_panel(draw, 35, 398, 0)
    state_panel(draw, 975, 398, 1)
    draw.rounded_rectangle((45, 1080, 1875, 1324), radius=24, fill=card, outline=edge, width=3)
    draw.text((78, 1100), "КАК ЭТО ДОЛЖНО РАБОТАТЬ", font=font(28, True), fill=white)
    draw.text((78, 1145), "Нажали → вилка сдвинула штатный ползунок. Отпустили → внешняя кнопка вернулась.",
              font=font(24), fill=muted)
    draw.text((78, 1185), "Нажали снова → вилка сдвинула ползунок обратно. Направления ON/OFF здесь условны.",
              font=font(24), fill=muted)
    draw.text((78, 1230), "Вилка охватывает выступ с двух сторон. Одной вилки недостаточно: нужен рабочий индексатор.",
              font=font(23, True), fill=accent)
    draw.text((78, 1272), "Размеры, реальные ходы, силы, защита от перегруза и размещение в корпусе неизвестны.",
              font=font(22), fill=amber)
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, optimize=True)
    print(f"Wrote {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    draw_study(args.output)


if __name__ == "__main__":
    main()
