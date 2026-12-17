"""Exact geometric sections, not a print photo."""
from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v53_hearts_led as v

def main():
    aa=2;im=Image.new('RGB',(1600*aa,1050*aa),(20,29,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n*aa)
    def text(x,y,s,n=22,c=(218,231,234)):d.text((x*aa,y*aa),s,font=font(n),fill=c)
    def draw(section,point,color):
        for p in section.to_polygons():
            area=sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))
            d.polygon([point(x,y) for x,y in p],fill=color if area>0 else (20,29,35))
    text(25,18,'V53 / Сердца и усиленная центральная канавка',30)
    text(25,65,'Точные сечения CENTER: зелёный — корпус, жёлтый — сердца. Не фотография печати.',21)
    for col,version in enumerate([51,53]):
        o=v.load((v.EX/f'clover_keychain_led_v{version}_center.forma').read_text()).scene.objects
        b=o['корпус_клевера'].manifold
        x=35+col*800
        text(x,110,f'V{version} / '+('до' if version==51 else 'после'),27)
        scale=30*aa;cx=(x+360)*aa;cy=400*aa
        point=lambda a,b:(cx+a*scale,cy-b*scale)
        window=v.m.CrossSection.square([20,16],center=True)
        draw(b.slice(3.9)^window,point,(68,147,119))
        for n in ['лист_верх','лист_право','лист_низ','лист_лево']:
            draw(o[n].manifold.slice(4.4)^window,point,(233,193,97))
        text(x,665,'Канавка 0,80 мм' if version==51 else 'Канавка 1,00 мм / внешний пояс R4,50',22)
        # Section through center X=0, displayed Y horizontal and Z vertical.
        scale=43*aa;cx=(x+360)*aa;cy=920*aa
        point=lambda z,y:(cx+y*scale,cy-(z-2.3)*scale)
        window=v.m.CrossSection.square([4.2,15]).translate([1.5,-7.5])
        draw(b.rotate([0,90,0]).slice(0)^window,point,(68,147,119))
        for n in ['лист_верх','лист_низ']:
            draw(o[n].manifold.rotate([0,90,0]).slice(0)^window,point,(233,193,97))
        text(x,955,'Сечение X=0' if version==51 else 'Шляпки +0,30 мм; подрезка юбок у центра',21)
    text(25,1000,'Посадка LED сохранена. Усилие удержания, отрыв опор и качество PETG требуют пробной печати.',20)
    p=ROOT/'docs/images/clover_led_v53_comparison.png';p.parent.mkdir(exist_ok=True)
    im.resize((1600,1050),Image.Resampling.LANCZOS).save(p)
    print(p)
if __name__=='__main__':main()
