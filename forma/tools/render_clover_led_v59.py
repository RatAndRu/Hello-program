"""Fork silhouettes and free tooth height; no physical strength simulation."""
from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v59_ramped_fork as v

def main():
    im=Image.new('RGB',(1500,1100),(20,29,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    def text(x,y,s,n=22):d.text((x,y),s,font=font(n),fill=(225,235,237))
    def draw(section,point,color):
        mask=Image.new('L',im.size,0);md=ImageDraw.Draw(mask)
        for p in section.to_polygons():
            area=sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))
            md.polygon([point(x,y) for x,y in p],fill=255 if area>0 else 0)
        im.paste(color,(0,0),mask)
    text(25,20,'V59 / Короткая вилка с широкими скатами вместо столбиков',29)
    text(25,68,'Свободная высота зубцов над перемычкой уменьшена вдвое. Зазор между рабочими гранями сохранён.',20)
    for col,version in enumerate([58,59]):
        o=v.load((v.EX/f'clover_keychain_led_v{version}_center.forma').read_text()).scene.objects
        fork=o['вилка'].manifold
        left=30+col*750;text(left,125,f'V{version}: '+('4,30 мм' if version==58 else '2,15 мм'),28)
        point=lambda x,minusZ:(left+325+(x-3.5)*68,740-(8.03-minusZ)*68)
        draw(fork.rotate([90,0,0]).project(),point,(116,145,162) if version==58 else (235,183,89))
        y=point(0,5.1)[1]
        for x in range(left+80,left+620,20):d.line((x,y,x+10,y),fill=(188,207,212),width=2)
        text(left,765,'Пунктир — верх общей перемычки Z=−5,10',19)
        # Side silhouette shows the root buttress spreading along Y as well.
        side=fork.rotate([0,90,0]).project()
        point=lambda z,y:(left+325+(y-14.5)*70,1000-(z+8.03)*24)
        draw(side,point,(116,145,162) if version==58 else (235,183,89))
        text(left,1015,'Вид сбоку: '+('прямые зубцы' if version==58 else 'наклонные плечи и сужение кверху'),19)
    text(25,1065,'Геометрия, не расчёт прочности. Реальный рычажок нужно примерить; высота вилки регулируется.',20)
    p=ROOT/'docs/images/clover_led_v59_fork.png';im.save(p);print(p)
if __name__=='__main__':main()
