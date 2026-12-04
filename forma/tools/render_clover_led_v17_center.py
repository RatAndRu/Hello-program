"""Render comparative CAD views; not a photograph or proof of physical fit."""
from __future__ import annotations

import argparse
from copy import copy
from pathlib import Path
import sys
import tempfile

import manifold3d as mf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.render import VIEWS, render_single
from forma.run import build
import make_clover_led_v17_center as maker

VIEWS.update({
    'v17_iso': ((.85, 1.2, 1.05), (0, 0, 1)),
    'v17_section': ((1, -.32, .22), (0, 0, 1)),
})


def font(size: int, bold: bool = False):
    return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf', size)


def build_scene(path: Path):
    result = build(path.read_text(encoding='utf-8'), base_dir=path.parent, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    return result.scene.objects


def clipped(obj, low, high, color=None):
    out = copy(obj)
    out.manifold = obj.manifold ^ mf.Manifold.cube([high[i]-low[i] for i in range(3)]).translate(low)
    if color:
        out.color = color
    return out


def render(output: Path):
    old = build_scene(maker.SOURCE)
    new = build_scene(maker.ASSEMBLY)
    # The top comparisons use the same XY crop and thin slice at the face,
    # so the two crops are rendered at the same physical scale.
    top_crop = ([-7, -7, 4.15], [7, 7, 4.2])
    old_top = [clipped(old[n], *top_crop) for n in ('корпус_клевера', 'макет_LED')]
    new_top = [clipped(new[n], *top_crop) for n in ('корпус_клевера', 'макет_LED')]
    overview = [new['корпус_клевера'], *(new['лист_' + d] for d in ('верх', 'право', 'низ', 'лево')),
                new['макет_LED']]
    section_crop = ([-8, -8, -.05], [0, 8, 8])
    section = [clipped(new[n], *section_crop) for n in ('корпус_клевера', 'макет_LED', 'макет_резистора')]
    panels = (
        ('01', 'БЫЛО V16: ВИД СВЕРХУ', 'Выход Ø5,7 мм.', old_top, 'top', False),
        ('02', 'СТАЛО V17: ВИД СВЕРХУ', 'Выход Ø5,1 мм; видна новая посадка.', new_top, 'top', False),
        ('03', 'V17: ОБЩИЙ ВИД', 'Макет LED опущен на 1,6 мм.', overview, 'v17_iso', False),
        ('04', 'V17: УСЛОВНЫЙ РАЗРЕЗ', 'Лапки и сдвинутый карман резистора.', section, 'v17_section', True),
    )
    canvas = Image.new('RGB', (1500, 1600), (10, 18, 19)); draw = ImageDraw.Draw(canvas)
    draw.text((35, 20), 'КЛЕВЕР V17 CENTER  /  ГЛУБЖЕ И УЖЕ', font=font(29, True), fill=(233,245,238))
    draw.text((37, 62), 'Сравнение CAD-сцен V16 и V17; это не фотография и не измерения печати',
              font=font(18), fill=(170,197,183))
    with tempfile.TemporaryDirectory() as temp:
        for i, (number, title, note, solids, view, outlines) in enumerate(panels):
            style = {'mode':'аниме', 'line':1.2, 'depth':0.03, 'crease':45} if outlines else None
            f = render_single(solids, temp, number + '.png', size=640, ss=1, view=view, style=style)
            x = 35 + (i % 2) * 720; y = 105 + (i // 2) * 720
            draw.rounded_rectangle((x, y, x + 690, y + 700), radius=14,
                                   fill=(18,29,29), outline=(55,83,70), width=2)
            draw.text((x+15,y+11), number, font=font(18, True), fill=(111,228,157))
            draw.text((x+55,y+9), title, font=font(20, True), fill=(235,245,239))
            image = Image.open(f).convert('RGB'); image.thumbnail((640,620), Image.Resampling.LANCZOS)
            canvas.paste(image, (x + (690-image.width)//2, y+50+(620-image.height)//2))
            draw.rectangle((x+2,y+650,x+688,y+695), fill=(18,29,29))
            draw.text((x+15,y+662), note, font=font(16, True), fill=(185,206,194))
            print(title, flush=True)
    draw.text((35,1547), 'Удержание не испытано; полные ножки пересекают отсек. Пробник без питания.',
              font=font(17, True), fill=(241,171,139))
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, optimize=True)
    print('Wrote', output, flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', type=Path, default=maker.EXAMPLES/'clover_V17_CENTER_visual_review.png')
    args = ap.parse_args()
    render(args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
