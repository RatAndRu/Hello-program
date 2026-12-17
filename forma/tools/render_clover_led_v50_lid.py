"""Planar CAD projections of the actual lid cutters, not a slicer screenshot."""
from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v50_neat_lid as g

def main():
    objects={v:g.load((g.EX/f'clover_keychain_led_v{v}_center.forma').read_text()).scene.objects for v in [49,50]}
    aa=2;im=Image.new('RGB',(1600*aa,1180*aa),(21,30,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n*aa)
    d.text((25*aa,15*aa),'V50 / аккуратное отверстие, стрелки на прежнем месте',font=font(29),fill='white')
    d.text((25*aa,58*aa),'Проекции реальных CAD-вырезов. Масштаб одинаков в каждой строке.',font=font(20),fill=(176,196,203))
    for col,version in enumerate([49,50]):
        o=objects[version];cx=(400+800*col)*aa
        d.text(((30+800*col)*aa,110*aa),'V49 / до' if version==49 else 'V50 / после',font=font(26),fill='white')
        def paint(shape,cy,scale,y0,color):
            polys=shape.to_polygons()
            for poly in polys:
                signed=sum(poly[i-1][0]*poly[i][1]-poly[i][0]*poly[i-1][1] for i in range(len(poly)))
                fill=color if signed>0 else (43,65,60)
                d.polygon([(cx+x*scale*aa,cy*aa-(y-y0)*scale*aa) for x,y in poly],fill=fill)
        # Cutter projections make the recess boundary explicit instead of hiding it
        # behind uniformly shaded planar faces in a normal 3D view.
        d.rounded_rectangle(((20+800*col)*aa,160*aa,(780+800*col)*aa,520*aa),radius=12*aa,fill=(43,65,60))
        paint(o['дорожка'].manifold.project(),335,34,15.4,(75,126,112))
        paint(o['щель'].manifold.project(),335,34,15.4,(12,20,25))
        for n in ['стрелка_лев','стрелка_прав']:paint(o[n].manifold.project(),335,34,15.4,(239,184,105))
        text='Выемка — стрелки: 0.40 мм' if version==49 else 'Выемка — стрелки: 1.20 мм'
        d.text(((35+800*col)*aa,550*aa),text,font=font(24),fill='white')
        d.rounded_rectangle(((20+800*col)*aa,620*aa,(780+800*col)*aa,1100*aa),radius=12*aa,fill=(43,65,60))
        paint(o['клеймо'].manifold.project(),860,21,0,(90,193,205))
        text='Рамка: 0.30 мм' if version==49 else 'Рамка: 0.20 мм / Ø18.20 мм'
        d.text(((35+800*col)*aa,1120*aa),text,font=font(23),fill='white')
    path=ROOT/'docs/images/clover_led_v50_lid.png';im.resize((1600,1180),Image.Resampling.LANCZOS).save(path);print(path)
if __name__=='__main__':main()
