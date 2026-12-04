"""Illustrate the unprinted V18 CENTER: CAD overview and actual slice contours.

The colored leads and short wire segments are schematic. The cross-sections
come from the modeled solids, not physical measurements or electrical tests.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.render import VIEWS, render_single
from forma.run import build
import make_clover_led_v18_center as maker

VIEWS['v18_iso'] = ((.85, 1.2, 1.05), (0, 0, 1))


def font(size: int, bold: bool = False):
    return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf', size)


def signed_area(poly):
    return float(np.dot(poly[:, 0], np.roll(poly[:, 1], -1)) -
                 np.dot(poly[:, 1], np.roll(poly[:, 0], -1))) / 2


def draw_section(image, manifold, height, transform, fill, clip, rotate=False):
    """Draw an actual planar section; positive and negative contours form holes."""
    shape = manifold.rotate([-90, 0, 0]) if rotate else manifold
    polygons = shape.slice(height).to_polygons()
    mask = Image.new('L', image.size)
    draw = ImageDraw.Draw(mask)
    for poly in sorted(polygons, key=lambda p: abs(signed_area(p)), reverse=True):
        points = [transform(float(p[0]), float(p[1])) for p in poly]
        draw.polygon(points, fill=255 if signed_area(poly) > 0 else 0)
    limit = Image.new('L', image.size)
    ImageDraw.Draw(limit).rectangle(clip, fill=255)
    from PIL import ImageChops
    mask = ImageChops.multiply(mask, limit)
    image.paste(fill, (0, 0, *image.size), mask)


def card(draw, rect, title, subtitle):
    x0, y0, x1, y1 = rect
    draw.rounded_rectangle(rect, radius=14, fill=(18, 30, 29), outline=(62, 91, 76), width=2)
    draw.text((x0+20, y0+13), title, font=font(22, True), fill=(232, 246, 236))
    draw.text((x0+20, y0+48), subtitle, font=font(16), fill=(172, 197, 182))


def render(output: Path):
    result = build(maker.ASSEMBLY.read_text(encoding='utf-8'), base_dir=maker.EXAMPLES,
                   analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    objects = result.scene.objects
    canvas = Image.new('RGB', (1600, 1380), (10, 18, 19))
    draw = ImageDraw.Draw(canvas)
    draw.text((30, 20), 'КЛЕВЕР V18 CENTER  /  ЗАЗОР ДЛЯ LED', font=font(30, True), fill=(235, 247, 238))
    draw.text((32, 62), 'Цифровая сборка и сечения модели; размеры в мм. Не фотография и не электросхема.',
              font=font(17), fill=(171, 196, 182))
    card(draw, (30, 100, 775, 805), '01   ОБЩИЙ ВИД', 'Узкий выход Ø5,1 мм и новый обод в центре')
    card(draw, (795, 100, 1570, 805), '02   СЕЧЕНИЕ Y = 0', 'Расстояние между подошвой головки и отсеком')
    card(draw, (30, 825, 690, 1290), '03   СЕЧЕНИЕ Z = 1,0', 'Условные выводы и отрезки в местных карманах')
    card(draw, (710, 825, 1570, 1290), 'ЧТО ПОКАЗАНО', 'Геометрическая проверка, а не подтверждение сборки')

    overview = [objects['корпус_клевера'], *(objects['лист_'+d] for d in ('верх', 'право', 'низ', 'лево')),
                objects['макет_LED']]
    with tempfile.TemporaryDirectory() as temp:
        path = render_single(overview, temp, 'overview.png', size=700, ss=1, view='v18_iso')
        image = Image.open(path).convert('RGB')
        image.thumbnail((695, 590), Image.Resampling.LANCZOS)
        canvas.paste(image, (55 + (695-image.width)//2, 188 + (590-image.height)//2))

    # Exact X-Z plane at Y=0. The holder top is Z=0, LED head base Z=2.
    draw = ImageDraw.Draw(canvas)
    sec = (815, 174, 1550, 782)
    draw.rounded_rectangle(sec, radius=5, fill=(240, 243, 240))
    xmid, yzero, scale = 1155, 680, 37.0
    section_map = lambda x, z: (round(xmid+x*scale), round(yzero-z*scale))
    for name, color in (
        ('корпус_клевера', (31, 107, 72)),
        ('макет_отсека', (89, 99, 97)),
        ('головка_LED', (122, 217, 143)),
        ('условный_вывод_п', (190, 119, 37)),
        ('условный_вывод_л', (190, 119, 37)),
    ):
        draw_section(canvas, objects[name].manifold, 0, section_map, color, sec, rotate=True)
    draw = ImageDraw.Draw(canvas)
    p0 = section_map(0, 0); p2 = section_map(0, 2)
    draw.line((p0, p2), fill=(27, 34, 33), width=3)
    draw.polygon([(p2[0], p2[1]), (p2[0]-6, p2[1]+10), (p2[0]+6, p2[1]+10)], fill=(27,34,33))
    draw.polygon([(p0[0], p0[1]), (p0[0]-6, p0[1]-10), (p0[0]+6, p0[1]-10)], fill=(27,34,33))
    # The reference LED's underside is hollow: its *outer rim* reaches Z=2,
    # while the center is at Z=3. Extend the dimension to the actual rim.
    draw.line((p2[0]-round(2.56*scale),p2[1],p2[0]+23,p2[1]), fill=(27,34,33), width=2)
    draw.line((p0[0]-round(2.56*scale),p0[1],p0[0]+23,p0[1]), fill=(27,34,33), width=2)
    draw.rounded_rectangle((1235, 582, 1436, 627), radius=7, fill=(255, 255, 255), outline=(60, 80, 71), width=2)
    draw.text((1251, 590), '2,00 мм', font=font(23, True), fill=(23, 59, 40))
    draw.line((1235,604,1174,643), fill=(36,70,50), width=2)
    draw.text((1325, 240), 'головка LED', font=font(17, True), fill=(37, 67, 47))
    draw.text((1312, 697), 'отсек', font=font(17, True), fill=(36, 43, 42))
    draw.text((827, 754), 'Изогнутые выводы условны', font=font(15), fill=(74,83,77))

    # XY slice through the two illustrative leads and short wire pieces.
    plan = (50, 900, 670, 1265)
    draw.rounded_rectangle(plan, radius=5, fill=(240, 243, 240))
    cx, cy, ps = 355, 1079, 25.0
    plan_map = lambda x, y: (round(cx+x*ps), round(cy-y*ps))
    for name, color in (
        ('корпус_клевера', (31, 107, 72)),
        ('условный_вывод_п', (190, 119, 37)),
        ('условный_вывод_л', (190, 119, 37)),
        ('условный_провод_п', (203, 79, 65)),
        ('условный_провод_л', (64, 90, 125)),
    ):
        draw_section(canvas, objects[name].manifold, 1.0, plan_map, color, plan)
    draw = ImageDraw.Draw(canvas)
    draw.text((66, 1228), 'Отрезки проводов не доходят до контактов', font=font(15, True), fill=(35, 48, 41))

    lines = (
        ('2,00 мм', 'от верха макета отсека до подошвы головки LED.'),
        ('Ø5,1 мм', 'выход; внутренний карман под буртик Ø5,7 мм.'),
        ('+1,2 мм', 'подъём LED относительно V17; обод поднят на 1,2 мм.'),
        ('ВАЖНО', 'Прямые ножки исходного STL пересекают отсек.'),
        ('УСЛОВНО', 'Показанные сгиб и короткие провода не являются пайкой.'),
        ('ПРОБНИК', 'Реальный LED, крепление и изоляция не проверены.'),
    )
    for i, (label, text) in enumerate(lines):
        y = 914 + i*54
        draw.text((735,y), label, font=font(19, True), fill=(121,222,155) if i < 3 else (239,172,142))
        draw.text((865,y), text, font=font(17), fill=(225,237,226))
    draw.text((30, 1320), 'Сначала механическая примерка без питания. Реальный изгиб, маршрут и пайка требуют отдельной проверки.',
              font=font(17, True), fill=(241,177,150))
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, optimize=True)
    print('Wrote', output, flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', type=Path, default=maker.EXAMPLES/'clover_V18_CENTER_visual_review.png')
    args = ap.parse_args()
    render(args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
