"""Measured back engraving footprint: solid clover and separate ring."""
from pathlib import Path
import sys,numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v76_mini as v
o=v.load((v.EX/'clover_keychain_v76_mini.forma').read_text()).scene.objects
im=Image.new('RGB',(1000,1050),(22,30,36));d=ImageDraw.Draw(im)
f=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
d.text((25,20),'V76 / Клевер прежний, радиус кольца +0,4 мм',font=f(30),fill='white')
d.ellipse((110,110,890,890),fill=(92,158,145))
for p in o['логотип_вырез'].manifold.slice(.1).to_polygons():
 area=np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1))
 d.polygon([(500+float(x)*48,500-float(y)*48) for x,y in p],fill=(16,49,48) if area>0 else (92,158,145))
d.text((25,925),'Тёмное — канавка: линия кольца 0,24 мм, глубина 0,36 мм.',font=f(25),fill='white')
d.text((25,975),'Из реального сечения выреза; схема, не фоторендер.',font=f(24),fill='white')
im.save(ROOT/'docs/images/clover_v76_logo.png')
