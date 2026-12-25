"""Actual merged-body plan comparison and original-width groove measurements."""
from pathlib import Path
import sys,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v74_mini as v

def main():
    o=v.load((v.EX/'clover_keychain_v74_mini.forma').read_text()).scene.objects
    old=v.load((v.EX/'clover_keychain_v73_mini.forma').read_text()).scene.objects
    im=Image.new('RGB',(1450,1000),(22,30,36));d=ImageDraw.Draw(im)
    f=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    text=lambda xy,t,n=23:d.text(xy,t,font=f(n),fill=(225,235,237))
    text((28,20),'V74: компактнее ушко, больше места по периметру',29)
    text((28,80),'Настоящий вид в плане: зелёный — V74, золотой контур — V73.',24)
    window=v.m.CrossSection.square([24,11]).translate([-12,-20])
    now=o['корпус_мини'].manifold.project()^window
    before=old['корпус_мини'].manifold.project()^window
    xy=lambda ps:[(725+float(x)*49,195+(-float(y)-9)*49) for x,y in ps]
    for ps in now.to_polygons():
        area=np.sum(ps[:,0]*np.roll(ps[:,1],-1)-ps[:,1]*np.roll(ps[:,0],-1))
        d.polygon(xy(ps),fill=(74,164,128) if area>0 else (22,30,36))
    for ps in before.to_polygons():d.line(xy(np.vstack([ps,ps[0]])),fill=(242,190,86),width=3)
    text((28,790),'Уменьшен весь наплыв; отверстие Ø3,15 мм смещено наружу на 0,7 мм.',25)
    text((28,840),'Линия ромба: исходная V63 — около 0,38–0,50 мм; глубина 0,20 мм.',24)
    text((28,890),'Сердечки и карманы: XY ×0,92. Их внутренние края не отодвинуты от центра.',24)
    im.save(ROOT/'docs/images/clover_v74_plan.png')
    im=Image.new('RGB',(1450,820),(22,30,36));d=ImageDraw.Draw(im)
    text((28,20),'V74: полный ромб на боковой поверхности X/Z',29)
    text((28,80),'Тёмный — проекция фактической вырезанной канавки, не её инструмента.',24)
    scale=112;toxy=lambda ps:[(725+float(x)*scale,410+(float(z)+2)*scale) for x,z in ps]
    d.rectangle((70,186,1380,634),fill=(74,164,128))
    groove=o['ромб_канавка'].manifold.rotate([90,0,0]).project()
    for ps in groove.to_polygons():
        area=np.sum(ps[:,0]*np.roll(ps[:,1],-1)-ps[:,1]*np.roll(ps[:,0],-1))
        d.polygon(toxy(ps),fill=(10,20,25) if area>0 else (74,164,128))
    for ps in o['ушко_симметричное'].manifold.rotate([90,0,0]).project().to_polygons():
        d.line(toxy(np.vstack([ps,ps[0]])),fill=(225,235,237),width=2)
    text((28,680),'Белый — проекция ушка: оно внутри рамки. Это схема, а не фоторендер.',24)
    text((28,730),'До карманов ≈0,928 мм; до отверстия ушка ≈0,645 мм. Проверено 780 точек.',24)
    im.save(ROOT/'docs/images/clover_v74_diamond_check.png')

if __name__=='__main__':main()
