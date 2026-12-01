"""Render a compact review of the actual, unprinted V8 CAD geometry.

The cropped detail views use the same solids as the editable Forma scene. They
are illustrations of a prototype, not real components or assembly evidence.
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
from forma.run import build  # noqa: E402
from forma.render import VIEWS, render_single  # noqa: E402
import make_clover_led_v8_lightened as maker  # noqa: E402


def font(size: int, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(name, size)


def crop(objects, name, lo, hi):
    obj = copy(objects[name])
    obj.manifold ^= mf.Manifold.cube([hi[i]-lo[i] for i in range(3)]).translate(lo)
    return obj


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=ROOT / "examples" / "clover_V8_LIGHTENED_visual_review.png")
    args = ap.parse_args()
    result = build(maker.ASSEMBLY.read_text(encoding="utf-8"), analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    objects = result.scene.objects
    VIEWS.update({
        "v8_face": ((0, 0, 1), (0, 1, 0)),
        "v8_open": ((.40, -.70, -1.8), (0, -1, 0)),
        "v8_detail": ((.4, -.5, -1), (0, -1, 0)),
        "v8_slider": ((.4, -.6, 1), (0, 1, 0)),
        "v8_spring": ((.2, -.3, 1.8), (0, 1, 0)),
    })
    led = copy(objects["макет_LED"])
    led.emissive = ""
    led.emissive_strength = 0
    face = [objects["корпус_клевера"], *(objects["лист_"+d] for d in ("верх", "право", "низ", "лево")), led]
    lever = copy(objects["макет_штатного_рычага"])
    chamber = crop(objects, "корпус_клевера", [-15, 7, -13], [15, 22, 5])
    led_detail = crop(objects, "корпус_клевера", [-7, -6, -5], [7, 6, 4.21])
    roots = crop(objects, "корпус_клевера", [10, 6, -8.5], [15, 12.5, -3.5])
    heart = copy(objects["сердце_мест"])
    heart.color = "#66d976"
    spring = copy(objects["пружина_верх_мест"])
    spring.color = "#a9c6b0"
    views = [
        ("01", "ЛИЦЕВАЯ СТОРОНА", "Четыре отдельные кнопки и условный LED.", face, "v8_face"),
        ("02", "ВНУТРЕННИЙ КОНТУР", "Неглубокие карманы; бортики и стойки сохранены.", [objects["корпус_клевера"]], "v8_open"),
        ("03", "КАМЕРА У УШКА", "Перемычка удалена; светлая деталь — макет рычага.", [chamber, lever], "v8_detail"),
        ("04", "ОПОРА LED", "Утолщённые стенки; рабочие пазы сохранены.", [led_detail], "v8_detail"),
        ("05", "КОРНИ ЛАПОК", "Упрощённые наклонные переходы к корпусу.", [roots], "v8_detail"),
        ("06", "ПОЛЗУНОК-КОРЫТО", "Прежний овал; углубление и опоры корней.", [objects["ползунок"]], "v8_slider"),
        ("07", "ПРОРЕЗНАЯ ПРУЖИНА V8", "Толщина 0,8 мм; сравнение с V7 — в пробнике.", [spring], "v8_spring"),
        ("08", "ИЗНАНКА СЕРДЦА", "Местные фаски и скругления у корней и выемки.", [heart], "v8_detail"),
    ]
    width, height = 2200, 3500
    img = Image.new("RGB", (width, height), (10, 18, 19))
    draw = ImageDraw.Draw(img)
    draw.text((55, 26), "КЛЕВЕР V8  /  ВИЗУАЛЬНАЯ ПРОВЕРКА", font=font(41, True), fill=(235, 245, 239))
    draw.text((58, 86), "CAD-прототип на основе восстановленной V7 с прорезной пружиной", font=font(23), fill=(169, 196, 181))
    with tempfile.TemporaryDirectory() as temp:
        for index, (number, title, note, solids, view) in enumerate(views):
            target = render_single(solids, temp, number+".png", size=860, ss=2, view=view)
            x = 55 + (index % 2)*1065
            y = 145 + (index // 2)*817
            draw.rounded_rectangle((x, y, x+1035, y+790), radius=20, fill=(18, 29, 29), outline=(55, 83, 70), width=2)
            draw.text((x+20, y+15), number, font=font(20, True), fill=(111, 228, 157))
            draw.text((x+67, y+11), title, font=font(26, True), fill=(235, 245, 239))
            picture = Image.open(target).convert("RGB")
            picture = picture.crop((45, 65, 815, 815))
            picture.thumbnail((990, 660), Image.Resampling.LANCZOS)
            img.paste(picture, (x+(1035-picture.width)//2, y+57+(660-picture.height)//2))
            draw.text((x+22, y+745), note, font=font(20), fill=(175, 197, 187))
    draw.text((58, 3440), "НЕ ФИЗИЧЕСКАЯ ПЕЧАТЬ: посадка, возврат, прочность и электробезопасность не подтверждены.",
              font=font(22, True), fill=(241, 171, 139))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    img.save(args.output, optimize=True)
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
