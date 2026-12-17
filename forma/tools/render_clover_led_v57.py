"""Highlight the actual OUTER wall in before/after source sections."""
from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v57_outer_led_wall as v

def main():
    im=Image.new('RGB',(1500,1000),(20,29,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    def text(x,y,s,n=22):d.text((x,y),s,font=font(n),fill=(225,235,237))
    def draw(section,point,color):
        mask=Image.new('L',im.size,0);md=ImageDraw.Draw(mask)
        for p in section.to_polygons():
            area=sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))
            md.polygon([point(x,y) for x,y in p],fill=255 if area>0 else 0)
        im.paste(color,(0,0),mask)
    text(25,20,'V57 / Утолщена именно НАРУЖНАЯ стенка канавки LED',30)
    text(25,70,'Оранжевый — наружная стенка, зелёный — корпус, жёлтый — кончики сердец.',21)
    for col,version in enumerate([56,57]):
        o=v.load((v.EX/f'clover_keychain_led_v{version}_center.forma').read_text()).scene.objects
        b=o['корпус_клевера'].manifold;section=b.slice(3.90)
        x=30+col*750;text(x,115,f'V{version}: '+('0,45 мм' if version==56 else '0,95 мм'),27)
        point=lambda a,b:(x+340+a*48,475-b*48)
        window=v.m.CrossSection.square([13.5,12.8],center=True)
        draw(section^window,point,(69,143,112))
        outer=4.5 if version==56 else 4.85;inner=4.05 if version==56 else 3.90
        annulus=v.m.CrossSection.circle(outer,128)-v.m.CrossSection.circle(inner,128)
        draw(annulus^section,point,(234,153,72))
        for n in ['лист_верх','лист_право','лист_низ','лист_лево']:
            draw(o[n].manifold.slice(4.4)^window,point,(231,198,102))
        text(x,825,'Пояс R4,50 / канавка 0,90 мм' if version==56 else 'Пояс R4,85 / канавка 0,75 мм',21)
    text(25,890,'Посадка LED сохранена Ø5,00 мм. Кончики сердец и юбок локально подрезаны под пояс R4,85.',22)
    text(25,940,'Геометрическое сравнение, не нарезка. Два прохода нитью зависят от ширины линии и настроек слайсера.',20)
    p=ROOT/'docs/images/clover_led_v57_outer_wall.png';im.save(p);print(p)
if __name__=='__main__':main()
