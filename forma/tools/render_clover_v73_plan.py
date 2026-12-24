"""Actual merged-body plan comparison and original-width groove measurements."""
from pathlib import Path
import sys,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v73_mini as v

def main():
    o=v.load((v.EX/'clover_keychain_v73_mini.forma').read_text()).scene.objects
    old=v.load((v.EX/'clover_keychain_v72_mini.forma').read_text()).scene.objects
    im=Image.new('RGB',(1450,1000),(22,30,36));d=ImageDraw.Draw(im)
    f=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    text=lambda xy,t,n=23:d.text(xy,t,font=f(n),fill=(225,235,237))
    text((28,20),'V73: сужение всего наплыва, не отдельная увеличенная вершина',29)
    text((28,80),'Настоящий вид в плане: зелёный — V73, золотой контур — V72.',24)
    window=v.m.CrossSection.square([24,11]).translate([-12,-20])
    now=o['корпус_мини'].manifold.project()^window
    before=old['корпус_мини'].manifold.project()^window
    xy=lambda ps:[(725+float(x)*49,195+(-float(y)-9)*49) for x,y in ps]
    for ps in now.to_polygons():
        area=np.sum(ps[:,0]*np.roll(ps[:,1],-1)-ps[:,1]*np.roll(ps[:,0],-1))
        d.polygon(xy(ps),fill=(74,164,128) if area>0 else (22,30,36))
    for ps in before.to_polygons():d.line(xy(np.vstack([ps,ps[0]])),fill=(242,190,86),width=3)
    text((28,790),'Основание: X ×0,70. К кончику плавный переход до X ×0,90.',25)
    text((28,840),'Линия ромба: исходная V63 — около 0,38–0,50 мм; глубина 0,20 мм.',24)
    text((28,890),'Отверстие Ø3,15 мм. Толщина корпуса 4 мм. Масштаб Z ушка не менялся.',24)
    im.save(ROOT/'docs/images/clover_v73_plan.png')
if __name__=='__main__':main()
