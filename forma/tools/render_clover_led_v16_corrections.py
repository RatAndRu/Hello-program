"""Render explanatory CAD views, not photos or proof of a physical assembly."""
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
import make_clover_led_v16_corrections as maker

VIEWS.update({
    'v16_side_iso': ((.8, 1.2, 1.0), (0, 0, 1)),
    'v16_center_iso': ((.8, 1.2, 1.0), (0, 0, 1)),
    'v16_minus_y': ((0, -1, 0), (0, 0, 1)),
    'v16_plus_y': ((0, 1, 0), (0, 0, 1)),
    'v16_section': ((1, -.55, .5), (0, 0, 1)),
})


def font(size: int, bold: bool = False):
    return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf', size)


def clipped(obj, low, high):
    out = copy(obj)
    out.manifold ^= mf.Manifold.cube([high[i]-low[i] for i in range(3)]).translate(low)
    return out


def render(kind: str, output: Path):
    path = maker.ASSEMBLIES[kind]
    result = build(path.read_text(encoding='utf-8'), base_dir=path.parent, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    o = result.scene.objects
    hearts = [o['лист_'+d] for d in ('верх', 'право', 'низ', 'лево')]
    assembly = [o['корпус_клевера'], *hearts, o['макет_LED']]
    if kind == 'side':
        ear = [clipped(o['корпус_клевера'], [-9,-29,-7.81], [9,-16,4.01])]
        end = [clipped(o['корпус_клевера'], [-7,17,-7.81], [7,24.8,4.01]), o['макет_LED']]
        section = [clipped(o['корпус_клевера'], [-25,-30,-10], [0,31,13]),
                   o['макет_LED'], o['макет_резистора']]
        title = 'КЛЕВЕР V16 SIDE  /  LED НА ТОРЦЕ'
        specs = [
            ('01', 'ОБЩИЙ ВИД', 'База: V15 SIDE, корпус 11,8 мм.', assembly, 'v16_side_iso', False),
            ('02', 'КРЫШКА СНИЗУ', 'Клеймо повёрнуто на 180°.', [o['крышка_клевера']], 'bottom', True),
            ('03', 'ПРОХОД ИЗНУТРИ', 'Разрез; до установки сердца и отсека.', section, 'v16_section', False),
            ('04', 'ТОРЕЦ LED', 'Защёлки и их изгиб не испытаны.', end, 'v16_plus_y', True),
        ]
        footer = 'Проход сообщается с карманом сердца: изоляция не проверена.'
    else:
        ear = [clipped(o['корпус_клевера'], [-9,16,-7.81], [9,30.01,4.21])]
        led = [clipped(o['корпус_клевера'], [-7,-7,0], [7,7,4.21]), o['макет_LED']]
        section = [clipped(o['корпус_клевера'], [-25,-30,-10], [0,31,13]),
                   o['макет_отсека'], o['макет_LED'], o['макет_резистора']]
        title = 'КЛЕВЕР V16 CENTER  /  ОСНОВА V12'
        specs = [
            ('01', 'ОБЩИЙ ВИД', 'Прежняя центральная версия V12.', assembly, 'v16_center_iso', False),
            ('02', 'УШКО И РОМБ', 'Ушко по центру толщины; ромб на корпусе.', ear, 'v16_plus_y', True),
            ('03', 'ЦЕНТРАЛЬНЫЙ LED', 'Посадка и LED оставлены как в V12.', led, 'top', True),
            ('04', 'УСЛОВНЫЙ РАЗРЕЗ', 'Электроника V12, не проверенная схема.', section, 'v16_section', False),
        ]
        footer = 'Изменены только ушко и локальный ромб. Физических испытаний нет.'
    canvas = Image.new('RGB', (1500, 1600), (10,18,19)); draw = ImageDraw.Draw(canvas)
    draw.text((35, 20), title, font=font(29, True), fill=(233,245,238))
    draw.text((37, 62), 'Цифровой CAD-обзор, не фотография и не проверенная печать',
              font=font(18), fill=(170,197,183))
    with tempfile.TemporaryDirectory() as temp:
        for i, (number, heading, note, solids, view, outlines) in enumerate(specs):
            style = {'mode':'аниме', 'line':1.2, 'depth':0.03, 'crease':45} if outlines else None
            f = render_single(solids, temp, f'{number}.png', size=640, ss=1, view=view, style=style)
            x = 35+(i%2)*720; y = 105+(i//2)*720
            draw.rounded_rectangle((x,y,x+690,y+700), radius=14,
                                   fill=(18,29,29), outline=(55,83,70), width=2)
            draw.text((x+15,y+11), number, font=font(18,True), fill=(111,228,157))
            draw.text((x+55,y+9), heading, font=font(20,True), fill=(235,245,239))
            image = Image.open(f).convert('RGB'); image.thumbnail((640,620), Image.Resampling.LANCZOS)
            canvas.paste(image, (x+(690-image.width)//2,y+50+(620-image.height)//2))
            draw.rectangle((x+2,y+650,x+688,y+695), fill=(18,29,29))
            draw.text((x+15,y+662), note, font=font(16,True), fill=(185,206,194))
            print(kind, heading, flush=True)
    draw.text((35,1553), footer, font=font(17,True), fill=(241,171,139))
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, optimize=True)
    print('Wrote', output, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--directory', type=Path, default=maker.EXAMPLES)
    args = ap.parse_args()
    for kind in ('side', 'center'):
        render(kind, args.directory/f'clover_V16_{kind.upper()}_visual_review.png')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
