"""Measured orthographic projections of the actual ear and diamond mask."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v69_mini as v

def main():
    o=v.load((v.EX/'clover_keychain_v69_mini.forma').read_text()).scene.objects
    ear=o['ушко_симметричное'].manifold
    before=v.load((v.EX/'clover_keychain_v68_mini.forma').read_text()).scene.objects['ушко_симметричное'].manifold
    im=Image.new('RGB',(1600,1000),(22,30,36));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    def text(x,y,s,n=22):d.text((x,y),s,font=font(n),fill=(225,235,237))
    def panel(cs,box,overlays=[]):
        x,y,w,h=box;points=np.vstack(cs.to_polygons()+[p for a in overlays for p in a.to_polygons()])
        lo=points.min(axis=0);hi=points.max(axis=0);center=(lo+hi)/2;scale=min(w/(hi[0]-lo[0]),h/(hi[1]-lo[1]))
        xy=lambda p:[(x+w/2+(a-center[0])*scale,y+h/2-(b-center[1])*scale) for a,b in p]
        polygons=cs.to_polygons()
        for p in sorted(polygons,key=lambda a:-abs(np.sum(a[:,0]*np.roll(a[:,1],-1)-a[:,1]*np.roll(a[:,0],-1)))):
            area=np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1))
            d.polygon(xy(p),fill=(74,164,128) if area>0 else (22,30,36))
        for a in overlays:
            for p in a.to_polygons():d.line(xy(np.vstack([p,p[0]])),fill=(242,190,86),width=2)
    text(25,20,'V69 / Наплывы больше, вершина ушка и отверстие прежние',30)
    text(25,85,'В плане: зелёное V69, жёлтый контур V68',23)
    panel(ear.project(),(40,165,650,510),[before.project()])
    text(800,85,'Проекция на боковую поверхность корпуса X/Z',22)
    xz=ear.rotate([90,0,0]).project()
    outer=v.m.CrossSection([[-7.6,-2],[0,-3.9],[7.6,-2],[0,-.1]])
    panel(xz,(800,170,740,260),[outer])
    text(800,470,'Ушко внутри ромба; ромб в пределах Z=0,1…3,9 мм',21)
    text(800,550,'Профиль вдоль вылета Y/Z',22)
    yz=ear.rotate([0,90,0]).project().rotate(90)
    prev=before.rotate([0,90,0]).project().rotate(90)
    panel(yz,(850,620,650,215),[prev])
    text(25,855,'Толщина вершины 1,00 мм. Отверстие Ø3,15 мм. Корпус 4,00 мм.',24)
    text(25,910,'Настоящие проекции CAD. Прочность и печать без поддержек не подтверждены.',22)
    im.save(ROOT/'docs/images/clover_v69_ear_views.png')
if __name__=='__main__':main()
