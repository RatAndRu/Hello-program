"""Render explanatory V13 CAD views; not a photograph or print validation."""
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
import make_clover_led_v13_edge as maker  # noqa: E402

OUTPUT = ROOT / "examples" / "clover_V13_EDGE_visual_review.png"


def load(path: Path):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    return result.scene.objects


def clip(obj, lo, hi):
    out = copy(obj)
    out.manifold ^= mf.Manifold.cube([hi[i] - lo[i] for i in range(3)]).translate(lo)
    return out


def create(output: Path):
    objects = load(maker.ASSEMBLY)
    VIEWS.update({
        "v13_face": ((0, 0, 1), (0, 1, 0)),
        "v13_back": ((0, 0, -1), (0, -1, 0)),
        "v13_iso": ((.7, -1, 1.2), (0, 0, 1)),
        "v13_open": ((.5, -.7, -1.4), (0, -1, 0)),
        "v13_fork": ((0, -1, 0), (0, 0, 1)),
    })
    hearts = [objects["лист_" + direction] for direction in ("верх", "право", "низ", "лево")]
    face = [objects["корпус_клевера"], *hearts, objects["макет_LED"], objects["зажим_LED"]]
    back = [objects[n] for n in ("корпус_клевера", "крышка_клевера", "ползунок", "винт_левый", "винт_правый", "зажим_LED")]
    complete = [*face, *(objects[n] for n in ("крышка_клевера", "ползунок", "винт_левый", "винт_правый"))]
    interior = [objects[n] for n in ("корпус_клевера", "макет_отсека", "макет_условного_рычага",
                "макет_LED", "макет_резистора", "макет_провод_л", "макет_провод_п", "зажим_LED")]
    lo, hi = [-9, 11, -3], [0, 19.2, 4]
    spring = [clip(objects[n], lo, hi) for n in ("корпус_клевера", "пружина_верх")]
    lo, hi = [-6, 18, -9.25], [6, 27, 5.1]
    led = [clip(objects[n], lo, hi) for n in ("корпус_клевера", "макет_LED", "зажим_LED", "макет_провод_л", "макет_провод_п")]
    lug = [clip(objects["корпус_клевера"], [-5.2, -28.5, -5], [5.2, -17.5, 3.3])]
    specs = [
        ("01", "ЛИЦЕВАЯ СТОРОНА", "LED и ушко теперь на разных краях.", face, "v13_face"),
        ("02", "ОБОРОТНАЯ СТОРОНА", "Ползунок и отсек не развёрнуты.", back, "v13_back"),
        ("03", "ОБЩИЙ ВИД", "Корпус 11 мм; это цифровая сборка.", complete, "v13_iso"),
        ("04", "ОТСЕК И ПРОВОДА", "Трассы и соединения условные.", interior, "v13_open"),
        ("05", "КОРЕНЬ ПРУЖИНЫ", "Скосы вместо нависающих полок.", spring, "v13_iso"),
        ("06", "ПОСАДКА LED", "Съёмная скоба: изгиб не проверен.", led, "v13_iso"),
        ("07", "ВИЛКА ПОЛЗУНКА", "Прямое основание, ручка по центру.", [objects["ползунок"]], "v13_fork"),
        ("08", "УШКО: ДЕТАЛЬ", "Ромбовидное углубление 0,4 мм.", lug, "v13_face"),
    ]
    canvas = Image.new("RGB", (2545, 1660), (10, 18, 19))
    draw = ImageDraw.Draw(canvas)
    draw.text((40, 20), "КЛЕВЕР V13  /  LED НА КРАЮ", font=font(32, True), fill=(233, 245, 238))
    draw.text((42, 65), "Опытная CAD-модель: качество печати, защёлки и электромонтаж не подтверждены", font=font(19), fill=(169, 196, 181))
    with tempfile.TemporaryDirectory() as temp:
        for index, (number, title, note, solids, view) in enumerate(specs):
            target = render_single(solids, temp, f"{number}.png", size=600, ss=1, view=view)
            x, y = 40 + (index % 4) * 625, 110 + (index // 4) * 745
            draw.rounded_rectangle((x, y, x + 600, y + 720), radius=14,
                                   fill=(18, 29, 29), outline=(55, 83, 70), width=2)
            draw.text((x + 15, y + 12), number, font=font(19, True), fill=(111, 228, 157))
            draw.text((x + 52, y + 9), title, font=font(19, True), fill=(235, 245, 239))
            image = Image.open(target).convert("RGB")
            image.thumbnail((580, 620), Image.Resampling.LANCZOS)
            canvas.paste(image, (x + (600 - image.width) // 2, y + 61 + (620 - image.height) // 2))
            draw.text((x + 16, y + 684), note, font=font(16, True),
                      fill=(242, 179, 146) if number in ("04", "06") else (175, 197, 187))
            print(f"Rendered {number}: {title}", flush=True)
    draw.text((42, 1605), "Сначала пробники без батареи; поддержки в полостях требуют проверки удаления.",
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
