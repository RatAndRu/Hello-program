"""Cross-section of the actual 3MF meshes through the problematic ear-root relief."""
from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from audit_clover_led_v51_ear import native_body
import manifold3d as m

def main():
    aa=2;im=Image.new('RGB',(1600*aa,900*aa),(21,30,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n*aa)
    d.text((25*aa,20*aa),'V51 / устранение прорези и тонкой кромки у ромба',font=font(29),fill='white')
    d.text((25*aa,65*aa),'Срез CENTER при X=1.63 мм. Зелёное — материал, тёмное — воздух.',font=font(21),fill=(177,198,202))
    for col,version in enumerate([50,51]):
        b=native_body(version,'center')
        section=b.rotate([0,90,0]).slice(-1.63)
        # Section coordinates are [native Z, native Y].
        window=m.CrossSection.square([1.5,2.8]).translate([1.4,19.0]);section=section^window
        left=(45+800*col)*aa;top=220*aa;scale=240*aa
        d.text(((35+800*col)*aa,135*aa),'V50 / до' if version==50 else 'V51 / после',font=font(27),fill='white')
        d.rectangle((left,top,left+2.8*scale,top+1.5*scale),fill=(13,22,29))
        def point(z,y):return (left+(y-19.0)*scale,top+(2.9-z)*scale)
        for poly in section.to_polygons():
            area=sum(poly[i-1][0]*poly[i][1]-poly[i][0]*poly[i-1][1] for i in range(len(poly)))
            d.polygon([point(z,y) for z,y in poly],fill=(86,168,129) if area>0 else (13,22,29))
        for y in [19,20,21]:
            d.text((left+(y-19)*scale,top+1.5*scale+12*aa),f'Y={y}',font=font(19),fill=(177,198,202))
        z=2.28;x1,y1=point(z,19);x2,y2=point(z,21.8)
        for x in range(int(x1),int(x2),18*aa):d.line((x,y1,x+8*aa,y1),fill=(241,192,105),width=aa)
        caption='Прямоугольная прорезь и наружная «губа».' if version==50 else 'Карман по кайме; канавка от поверхности.'
        d.text(((35+800*col)*aa,680*aa),caption,font=font(22),fill='white')
        caption='Локальная наружная кромка ≈0.005 мм.' if version==50 else 'Минимум по 1620 пробам дна: ≈0.903 мм.'
        d.text(((35+800*col)*aa,730*aa),caption,font=font(21),fill=(177,198,202))
    d.text((25*aa,825*aa),'Точный геометрический срез, не фотография печати. Ушко и диаметр отверстия сохранены.',font=font(21),fill=(177,198,202))
    path=ROOT/'docs/images/clover_led_v51_ear_section.png';im.resize((1600,900),Image.Resampling.LANCZOS).save(path);print(path)
if __name__=='__main__':main()
