from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v71_mini as v
from PIL import Image,ImageDraw,ImageFont
import numpy as np
obj=v.load((v.EX/'clover_keychain_v71_mini.forma').read_text()).scene.objects['ушко_симметричное'].manifold
section=obj.rotate([0,90,0]).project()
im=Image.new('RGB',(1100,600),(22,30,36));d=ImageDraw.Draw(im)
f=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
d.text((28,20),'V71 / Настоящий боковой профиль ушка',font=f(29),fill=(225,235,237))
d.text((28,65),'Симметрия относительно Z = 2,00 мм; максимальная толщина дуги 1,00 мм.',font=f(22),fill=(225,235,237))
scale=73
for p in section.to_polygons():
 d.polygon([(85+(-y-13.5)*scale,490-z*scale) for z,y in p],fill=(73,166,133))
yline=490-2.0*scale
for x in range(50,560,22):d.line((x,yline,x+11,yline),fill=(245,190,90),width=2)
d.text((590,205),'Корпус 4,00 мм',font=f(25),fill=(225,235,237))
d.text((590,255),'Отверстие Ø3,15 мм сохранено',font=f(22),fill=(225,235,237))
d.text((28,540),'Нижние нависания требуют проверки в слайсере: печать без поддержек не подтверждена.',font=f(20),fill=(225,235,237))
im.save(ROOT/'docs/images/clover_v71_ear_profile.png')
