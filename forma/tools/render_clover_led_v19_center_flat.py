"""Render the V19 flat front and actual CAD sections, not a wiring guarantee."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import tempfile

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.render import VIEWS, render_single
from forma.run import build
import make_clover_led_v19_center_flat as maker

VIEWS['v19_flat_iso'] = ((.85, 1.2, 1.05), (0, 0, 1))


def font(size: int, bold: bool = False):
    return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf', size)


def area(poly):
    return float(np.dot(poly[:, 0], np.roll(poly[:, 1], -1)) -
                 np.dot(poly[:, 1], np.roll(poly[:, 0], -1))) / 2


def section(image, manifold, plane, project, fill, clip, rotation=None):
    """Fill actual manifold slice contours, subtracting negative inner contours."""
    shape = manifold.rotate(rotation) if rotation else manifold
    polygons = shape.slice(plane).to_polygons()
    mask = Image.new('L', image.size)
    draw = ImageDraw.Draw(mask)
    for poly in sorted(polygons, key=lambda p: abs(area(p)), reverse=True):
        draw.polygon([project(float(x), float(y)) for x, y in poly],
                     fill=255 if area(poly) > 0 else 0)
    limit = Image.new('L', image.size)
    ImageDraw.Draw(limit).rectangle(clip, fill=255)
    mask = ImageChops.multiply(mask, limit)
    image.paste(fill, (0, 0, *image.size), mask)


def card(draw, rect, title, subtitle):
    x, y, _, _ = rect
    draw.rounded_rectangle(rect, radius=15, fill=(19, 31, 30), outline=(61, 88, 75), width=2)
    draw.text((x+22, y+14), title, font=font(23, True), fill=(235, 246, 237))
    draw.text((x+22, y+51), subtitle, font=font(16), fill=(171, 196, 182))


def arrow(draw, p, q, color, width=3):
    draw.line((p, q), fill=color, width=width)
    vec = np.asarray(q, dtype=float)-np.asarray(p, dtype=float)
    length = float(np.linalg.norm(vec))
    if length == 0:
        return
    unit = vec/length
    side = np.array([-unit[1], unit[0]])
    base = np.asarray(q) - unit*11
    draw.polygon([q, tuple(base + side*5), tuple(base - side*5)], fill=color)


def render(output: Path):
    result = build(maker.ASSEMBLY.read_text(encoding='utf-8'), base_dir=maker.EXAMPLES,
                   analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    obj = result.scene.objects
    canvas = Image.new('RGB', (1800, 1550), (10, 18, 19))
    draw = ImageDraw.Draw(canvas)
    draw.text((30, 19), 'КЛЕВЕР V19 CENTER  /  ПЛОСКАЯ ЛИЦЕВАЯ СТОРОНА',
              font=font(31, True), fill=(235, 247, 238))
    draw.text((32, 65), 'Цифровая модель и настоящие сечения CAD; размеры в мм. Не фотография и не электросхема.',
              font=font(17), fill=(174, 197, 182))
    card(draw, (30, 105, 885, 740), '01   ЛИЦЕВАЯ СТОРОНА',
         'Без сердечек и выступающего обода; отверстие только по центру')
    card(draw, (915, 105, 1770, 740), '02   СЕЧЕНИЕ Y = 0',
         'Обычная плоскость лица и зазор до внешнего края буртика LED')
    card(draw, (30, 760, 885, 1450), '03   ПЛАН КАНАЛОВ  /  Z = 1,0',
         'Показаны сечения корпуса и условной проводки; +Y направлен вверх')
    card(draw, (915, 760, 1770, 1450), '04   СЕЧЕНИЕ ПРОХОДА  /  X = 8,5',
         'Один из условных путей от LED к стороне выключателя')

    overview = [obj['корпус_клевера'], obj['макет_LED']]
    with tempfile.TemporaryDirectory() as tmp:
        path = render_single(overview, tmp, 'front.png', size=800, ss=1, view='v19_flat_iso')
        pic = Image.open(path).convert('RGB')
        pic.thumbnail((800, 530), Image.Resampling.LANCZOS)
        canvas.paste(pic, (58+(800-pic.width)//2, 195+(530-pic.height)//2))

    draw = ImageDraw.Draw(canvas)
    box = (935, 190, 1750, 720)
    draw.rounded_rectangle(box, radius=7, fill=(239, 243, 239))
    # XZ section at Y=0: rotate X by -90 degrees, then slice at Y=0.
    xmid, zzero, scale = 1324, 525, 24.0
    projection = lambda x, z: (round(xmid+x*scale), round(zzero-z*scale))
    for name, col in (
        ('корпус_клевера', (33, 109, 72)),
        ('макет_отсека', (94, 105, 103)),
        ('головка_LED', (129, 218, 148)),
        ('условный_вывод_п', (192, 119, 36)),
        ('условный_вывод_л', (192, 119, 36)),
    ):
        section(canvas, obj[name].manifold, 0, projection, col, box, [-90, 0, 0])
    draw = ImageDraw.Draw(canvas)
    # Holder Z=0 and actual outer shell bottom Z=2, not the hollow LED center.
    bottom, top = projection(5.5, 0), projection(5.5, 2)
    arrow(draw, bottom, top, (24, 40, 31), 3)
    arrow(draw, top, bottom, (24, 40, 31), 3)
    draw.line((projection(2.55, 0), projection(6.2, 0)), fill=(24, 40, 31), width=2)
    draw.line((projection(2.55, 2), projection(6.2, 2)), fill=(24, 40, 31), width=2)
    draw.rounded_rectangle((1488, 448, 1668, 490), radius=7, fill='white', outline=(40, 70, 53), width=2)
    draw.text((1512, 454), '2,00 мм', font=font(22, True), fill=(26, 66, 44))
    draw.line((1488, 470, top[0]+4, top[1]+4), fill=(40, 70, 53), width=2)
    draw.text((1538, 346), 'LED', font=font(19, True), fill=(37, 67, 47))
    draw.text((1000, 652), 'отсек', font=font(19, True), fill=(46, 54, 49))
    draw.text((956, 697), 'Лицо Z=4,2  •  выход Ø5,1  •  без наружного обода',
              font=font(16, True), fill=(38, 65, 47))

    draw = ImageDraw.Draw(canvas)
    box = (50, 845, 865, 1430)
    draw.rounded_rectangle(box, radius=7, fill=(239, 243, 239))
    cx, cy, scale = 452, 1295, 26.0
    plan = lambda x, y: (round(cx+x*scale), round(cy-y*scale))
    for name, col in (
        ('корпус_клевера', (33, 109, 72)),
        ('макет_резистора', (220, 163, 97)),
        ('условный_вывод_п', (193, 119, 36)),
        ('условный_вывод_л', (193, 119, 36)),
        ('условный_провод_п', (210, 75, 61)),
        ('условный_провод_л_LED', (51, 77, 109)),
        ('условный_провод_л_отсек', (51, 77, 109)),
    ):
        section(canvas, obj[name].manifold, 1.0, plan, col, box)
    draw = ImageDraw.Draw(canvas)
    # Dashed projection of the STL holder's switch-side face; the actual
    # contacts are not present in the reference and are NOT inferred here.
    yface = plan(0, 12.85)[1]
    for x in range(plan(-10.5, 0)[0], plan(10.5, 0)[0], 24):
        draw.line((x, yface, x+12, yface), fill=(32, 44, 38), width=2)
    draw.rounded_rectangle((96, 868, 785, 904), radius=5, fill=(255, 255, 255))
    draw.text((109, 875), 'Торец отсека / сторона выключателя (+Y)', font=font(17, True), fill=(36, 52, 42))
    draw.rounded_rectangle((102, 1337, 403, 1395), radius=6, fill=(255, 255, 255))
    draw.text((112, 1345), 'Резистор вдоль Y', font=font(15, True), fill=(80, 60, 33))
    draw.text((112, 1367), 'на одной ветви (условно)', font=font(14), fill=(80, 60, 33))
    draw.line((403, 1364, *plan(-6.5, 6.6)), fill=(117, 82, 38), width=2)
    draw.text((581, 1348), 'условные провода', font=font(15, True), fill=(32, 48, 43))
    draw.ellipse((559, 1348, 572, 1361), fill=(210, 75, 61))
    draw.ellipse((559, 1373, 572, 1386), fill=(51, 77, 109))
    draw.text((581, 1373), 'не реальные контакты', font=font(15), fill=(32, 48, 43))

    draw = ImageDraw.Draw(canvas)
    box = (935, 845, 1750, 1430)
    draw.rounded_rectangle(box, radius=7, fill=(239, 243, 239))
    # Rotation about Y maps original (x, y, z) to (z, y, -x).
    # Slice at -8.5, project Y horizontally and Z vertically.
    yorigin, zzero, scale = 996, 1224, 36.0
    yz = lambda z, y: (round(yorigin+y*scale), round(zzero-z*scale))
    for name, col in (
        ('корпус_клевера', (33, 109, 72)),
        ('макет_отсека', (94, 105, 103)),
        ('условный_провод_п', (210, 75, 61)),
    ):
        section(canvas, obj[name].manifold, -8.5, yz, col, box, [0, 90, 0])
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((972, 869, 1665, 909), radius=6, fill='white')
    draw.text((984, 878), 'Канал открыт со стороны гнезда; отсек здесь установлен',
              font=font(16, True), fill=(34, 55, 42))
    draw.rounded_rectangle((982, 1033, 1288, 1080), radius=6, fill='white')
    draw.text((996, 1046), 'Условный провод Ø0,8', font=font(16, True), fill=(132, 51, 42))
    arrow(draw, (1284, 1058), yz(.9, 10), (155, 61, 50), 2)
    draw.rounded_rectangle((1417, 1302, 1707, 1372), radius=6, fill='white')
    draw.text((1431, 1313), 'Конец у торца отсека', font=font(15, True), fill=(35, 49, 40))
    draw.text((1431, 1338), 'НЕ измеренный контакт', font=font(15), fill=(35, 49, 40))
    arrow(draw, (1450, 1302), yz(-2.2, 12.85), (49, 70, 57), 2)
    draw.text((964, 1389), 'Нужны реальные размеры проводов и мест их выхода.',
              font=font(16, True), fill=(38, 58, 45))

    draw.text((30, 1480), 'ПРОТОТИП: удержание, сгиб выводов, пайка и изоляция не проверены. Сначала примерка без питания.',
              font=font(19, True), fill=(243, 185, 162))
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, optimize=True)
    print('Wrote', output, flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=maker.EXAMPLES/'clover_V19_CENTER_FLAT_visual_review.png')
    args = parser.parse_args()
    render(args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
