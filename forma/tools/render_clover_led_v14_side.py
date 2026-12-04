"""Render a CAD review of V14; it is not a physical print or wiring test."""
from __future__ import annotations
import argparse
from copy import copy
from pathlib import Path
import sys
import tempfile
import manifold3d as mf
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.render import VIEWS, render_single
from forma.run import build
from render_clover_led_v9_cleaned import font
import make_clover_led_v14_side as maker

OUTPUT = ROOT / 'examples' / 'clover_V14_SIDE_visual_review.png'


def clip(obj, lo, hi):
    out = copy(obj)
    out.manifold ^= mf.Manifold.cube([hi[i] - lo[i] for i in range(3)]).translate(lo)
    return out


def create(output: Path):
    result = build(maker.ASSEMBLY.read_text(encoding='utf-8'), base_dir=maker.ASSEMBLY.parent,
                   analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    o = result.scene.objects
    VIEWS.update({'v14_face': ((0, 0, 1), (0, 1, 0)),
                  'v14_back': ((0, 0, -1), (0, -1, 0)),
                  'v14_iso': ((.7, -1, 1.2), (0, 0, 1)),
                  'v14_open': ((.4, -.6, -1.2), (0, -1, 0)),
                  'v14_side': ((1, 0, 0), (0, 0, 1)),
                  'v14_fork': ((0, -1, 0), (0, 0, 1))})
    hearts = [o['лист_' + d] for d in ('верх', 'право', 'низ', 'лево')]
    face = [o['корпус_клевера'], *hearts, o['макет_LED']]
    complete = [*face, *(o[n] for n in ('крышка_клевера', 'ползунок', 'винт_левый', 'винт_правый'))]
    interior = [o[n] for n in ('корпус_клевера', 'макет_LED', 'макет_резистора')]
    holder = [o[n] for n in ('корпус_клевера', 'макет_отсека', 'макет_LED', 'макет_резистора')]
    # Cut out a slice for a view into the horizontal socket; no arbitrary wires.
    led = [clip(o[n], [-5, 13.0, -7.8], [5, 23, .8]) for n in ('корпус_клевера', 'макет_LED')]
    specs = [
        ('01', 'ЛИЦЕВАЯ СТОРОНА', 'Сердца и ушко на прежних местах.', face, 'v14_face'),
        ('02', 'ОБЩИЙ ВИД', 'LED выходит горизонтально из торца.', complete, 'v14_iso'),
        ('03', 'ОТКРЫТЫЙ ОТСЕК', 'Потолок сплошной и плоский.', interior, 'v14_back'),
        ('04', 'РАЗМЕЩЕНИЕ ДЕТАЛЕЙ', 'Резистор у LED; проводка не показана.', holder, 'v14_open'),
        ('05', 'ПОСАДКА LED', 'Фиксация внутри; гибкость не проверена.', led, 'v14_open'),
        ('06', 'ВИЛКА ПОЛЗУНКА', 'Прямое основание и центральная ручка.', [o['ползунок']], 'v14_fork'),
    ]
    canvas = Image.new('RGB', (1910, 1650), (10, 18, 19))
    draw = ImageDraw.Draw(canvas)
    draw.text((40, 20), 'КЛЕВЕР V14  /  ГОРИЗОНТАЛЬНЫЙ LED', font=font(30, True), fill=(233,245,238))
    draw.text((42, 65), 'CAD-прототип: защёлки, монтаж, поддержка и электрика требуют проверки',
              font=font(18), fill=(169,196,181))
    with tempfile.TemporaryDirectory() as temp:
        for index, (number, title, note, solids, view) in enumerate(specs):
            target = render_single(solids, temp, f'{number}.png', size=600, ss=1, view=view)
            x, y = 40 + (index % 3) * 625, 110 + (index // 3) * 745
            draw.rounded_rectangle((x,y,x+600,y+720), radius=14, fill=(18,29,29), outline=(55,83,70), width=2)
            draw.text((x+15,y+12), number, font=font(19,True), fill=(111,228,157))
            draw.text((x+52,y+9), title, font=font(19,True), fill=(235,245,239))
            image=Image.open(target).convert('RGB'); image.thumbnail((580,620),Image.Resampling.LANCZOS)
            canvas.paste(image,(x+(600-image.width)//2,y+61+(620-image.height)//2))
            draw.text((x+16,y+684), note, font=font(16,True),
                      fill=(242,179,146) if number in ('04','05') else (175,197,187))
            print('Rendered', number, title, flush=True)
    draw.text((42,1605),'Сначала пробники без питания; реальные детали и изоляцию нужно проверить.',
              font=font(18,True), fill=(241,171,139))
    output.parent.mkdir(parents=True,exist_ok=True)
    canvas.save(output,optimize=True)
    print('Wrote',output)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,default=OUTPUT)
    create(ap.parse_args().output)
    return 0
if __name__=='__main__':raise SystemExit(main())
