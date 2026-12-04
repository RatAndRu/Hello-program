"""Render two CAD reviews. Images are not physical print or assembly tests."""
from __future__ import annotations
import argparse
from copy import copy
from pathlib import Path
import sys
import tempfile
import manifold3d as mf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'tools')]
from forma.render import VIEWS, render_single
from forma.run import build
import make_clover_led_v15_dual as maker


def font(size: int, bold: bool = False):
    return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf', size)

VIEWS.update({'v15_face': ((0,0,1),(0,1,0)),
              'v15_iso': ((.8,-1.2,1.0),(0,0,1)),
              'v15_ear': ((0,-1,0),(0,0,1)),
              'v15_end': ((0,1,0),(0,0,1)),
              'v15_section': ((1,-.55,.5),(0,0,1))})


def clipped(obj, low, high):
    out=copy(obj)
    out.manifold ^= mf.Manifold.cube([high[i]-low[i] for i in range(3)]).translate(low)
    return out


def create(kind: str, output: Path):
    path=maker.ASSEMBLIES[kind]
    r=build(path.read_text(encoding='utf-8'),base_dir=path.parent,analyze_model=False)
    if not r.ok: raise ValueError(r.error)
    o=r.scene.objects
    hearts=[o['лист_'+d] for d in ('верх','право','низ','лево')]
    assembly=[o['корпус_клевера'],*hearts,o['макет_LED']]
    ear=[clipped(o['корпус_клевера'],[-9,-29,-7.81],[9,-16,4.01])]
    if kind=='side':
        led=[clipped(o['корпус_клевера'],[-7,17,-7.81],[7,24.8,4.01]),o['макет_LED']]
        led_view='v15_end'; led_title='ТОРЦЕВОЙ LED И РОМБ'
        led_note='Ось гнезда по середине толщины.'
        title='КЛЕВЕР V15 SIDE  /  LED НА ТОРЦЕ'
    else:
        led=[clipped(o['корпус_клевера'],[-7,-7,0],[7,7,5.01]),o['макет_LED']]
        led_view='v15_face'; led_title='ЦЕНТРАЛЬНЫЙ LED И РОМБ'
        led_note='Выступает над лицом клевера.'
        title='КЛЕВЕР V15 CENTER  /  LED В ЦЕНТРЕ'
    half=[clipped(o[name],[-25,-30,-10],[0,31,13])
          for name in ('корпус_клевера','макет_отсека','макет_LED')]
    thickness_note=('Корпус 11,8 мм, детали без питания.' if kind=='side'
                    else 'Тело 11,8 мм; буртик до 12,8 мм.')
    specs=[('01','ОБЩИЙ ВИД',thickness_note,assembly,'v15_iso'),
           ('02','УШКО И РОМБ НА КОРПУСЕ','Глубина 0,4 мм; ушко не гравируется.',ear,'v15_ear'),
           ('03',led_title,led_note,led,led_view),
           ('04','УСЛОВНЫЙ РАЗРЕЗ','Монтаж и доступ к проводам не доказаны.',half,'v15_section')]
    canvas=Image.new('RGB',(1570,1670),(10,18,19));draw=ImageDraw.Draw(canvas)
    draw.text((38,20),title,font=font(30,True),fill=(233,245,238))
    draw.text((40,65),'Цифровой CAD-обзор, не фотография и не проверенная печать',font=font(19),fill=(170,197,183))
    with tempfile.TemporaryDirectory() as temp:
        for i,(number,heading,note,solids,view) in enumerate(specs):
            # Contour-enhanced CAD view makes the 0.4 mm grooves legible;
            # outlines are rendering aids, not extra geometry.
            style={'mode':'аниме','line':1.2,'depth':0.03,'crease':45} if number in ('02','03') else None
            file=render_single(solids,temp,f'{number}.png',size=680,ss=1,view=view,style=style)
            x=40+(i%2)*755;y=110+(i//2)*755
            draw.rounded_rectangle((x,y,x+725,y+730),radius=14,fill=(18,29,29),outline=(55,83,70),width=2)
            draw.text((x+16,y+12),number,font=font(19,True),fill=(111,228,157))
            draw.text((x+55,y+10),heading,font=font(20,True),fill=(235,245,239))
            image=Image.open(file).convert('RGB');image.thumbnail((680,650),Image.Resampling.LANCZOS)
            canvas.paste(image,(x+(725-image.width)//2,y+52+(650-image.height)//2))
            draw.rectangle((x+2,y+680,x+723,y+725),fill=(18,29,29))
            draw.text((x+15,y+690),note,font=font(17,True),fill=(185,206,194))
            print(kind,heading,flush=True)
    draw.text((40,1630),'Сначала пробники без питания. Шов выбирают в слайсере.',font=font(18,True),fill=(241,171,139))
    output.parent.mkdir(parents=True,exist_ok=True);canvas.save(output,optimize=True)
    print('Wrote',output)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--directory',type=Path,default=maker.EXAMPLES)
    args=ap.parse_args()
    for kind in ('side','center'):
        create(kind,args.directory/f'clover_V15_{kind.upper()}_visual_review.png')
    return 0
if __name__=='__main__':raise SystemExit(main())
