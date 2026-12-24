"""Overlay real X/Z silhouettes to show the shared Z-only affine compression."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v72_mini as v

def main():
    o=v.load((v.EX/'clover_keychain_v72_mini.forma').read_text()).scene.objects
    native=o['v63_готовый_корень'].manifold.rotate([90,0,0]).project().translate([0,-1.9])
    flat=o['ушко_симметричное'].manifold.rotate([90,0,0]).project().translate([0,2])
    im=Image.new('RGB',(1300,950),(22,30,36));d=ImageDraw.Draw(im)
    f=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    text=lambda xy,t,n=23:d.text(xy,t,font=f(n),fill=(225,235,237))
    text((28,20),'V72: исходная геометрия V63, сжатие только по Z',30)
    text((28,80),'Золотой — V63; зелёный — копия. Центры совмещены для сравнения.',23)
    scale=59;xy=lambda p:[(650+x*scale,480+y*scale) for x,y in p]
    for p in flat.to_polygons():d.polygon(xy(p),fill=(74,164,128))
    for p in native.to_polygons():d.line(xy(np.vstack([p,p[0]])),fill=(242,190,86),width=3)
    d.line((80,480,1220,480),fill=(130,145,151),width=1)
    text((28,825),'X и Y ×1,000; Z ×(4 / 11,8). Ширина ромба 17 мм сохранена.',24)
    text((28,875),'Проекция реальных тел. Середина в готовом корпусе — Z=2 мм.',23)
    im.save(ROOT/'docs/images/clover_v72_copy_check.png')
if __name__=='__main__':main()
