#!/usr/bin/env python3
"""Shaded orthographic views of actual miniature CAD triangles."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_v76_mini as v

def main():
    o=v.load((v.EX/'clover_keychain_v76_mini.forma').read_text()).scene.objects
    im=Image.new('RGB',(1600,1120),(22,30,36));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    def text(x,y,s,n=22):d.text((x,y),s,font=font(n),fill=(225,235,237))
    text(28,20,'V76 MINI / Кольцо шире по радиусу, линия тоньше',32)
    text(28,70,'Площадь основной формы ×0,5. Корпус 4,00 мм. На упоре с сердечками 6,00 мм.',24)
    def view(items,box,cam):
        cam=np.array(cam,dtype=float);cam/=np.linalg.norm(cam)
        right=np.cross([0,0,1],cam);right/=np.linalg.norm(right);up=np.cross(cam,right)
        light=np.array([.4,-.6,1.6]);light/=np.linalg.norm(light)
        triangles=[];bounds=[]
        for solid,color in items:
            mesh=solid.to_mesh();p=np.asarray(mesh.vert_properties)[:,:3].astype(float);f=np.asarray(mesh.tri_verts)
            uv=np.column_stack([p@right,p@up]);bounds.append(uv)
            tri=p[f];norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);norm/=np.maximum(np.linalg.norm(norm,axis=1)[:,None],1e-12)
            for i in range(len(f)):
                if norm[i]@cam<=1e-7:continue
                brightness=.30+.70*max(0,float(norm[i]@light))
                triangles.append((float(tri[i].mean(axis=0)@cam),uv[f[i]],tuple(np.clip(np.array(color)*brightness,0,255).astype(int))))
        allp=np.vstack(bounds);center=(allp.min(axis=0)+allp.max(axis=0))/2
        x,y,w,h=box;scale=min(w/np.ptp(allp[:,0]),h/np.ptp(allp[:,1]))
        for depth,uv,color in sorted(triangles,key=lambda x:x[0]):
            d.polygon([(x+w/2+(px-center[0])*scale,y+h/2-(py-center[1])*scale) for px,py in uv],fill=color)
    colors=[(106,211,134),(242,195,83),(235,112,142),(157,202,247)]
    items=[(o['корпус_мини'].manifold,(49,153,117))]+[(o['сердце_'+n].manifold,c) for n,c in zip(['верх','право','низ','лево'],colors)]
    text(30,133,'Лицевая сторона: четыре подвижных сердца',24)
    view(items,(35,200,760,650),[.3,-.7,1.8])
    text(850,133,'Задняя сторона — логотип повёрнут на 180°',22)
    view([(o['корпус_мини'].manifold.rotate([180,0,0]),(120,167,166))],(875,185,650,400),[.2,-.6,2.5])
    text(850,640,'Цельная ножка и юбка: XY ×0,92',23)
    view([(o['сердце_верх'].manifold.rotate([180,0,0]),colors[0])],(900,700,580,245),[1.8,-1.3,1.1])
    text(30,940,'Ø отверстия ушка 3,15 мм сохранён. Свободный ход 0,60 мм, без возвратных пружин.',23)
    text(30,984,'Печать: корпус логотипом вниз; сердечки шляпками вниз. Встроенных опор нет.',23)
    text(30,1035,'Настоящая геометрия модели. Сборка PETG и нависания симметричного ушка требуют пробы.',21)
    out=ROOT/'docs/images/clover_v76_mini.png';im.save(out);print(out)
    im=Image.new('RGB',(1600,850),(22,30,36));d=ImageDraw.Draw(im)
    text(28,20,'V76: растянутый переход основания и чуть толще ушко',30)
    previous=v.load((v.EX/'clover_keychain_v75_mini.forma').read_text()).scene.objects
    mask=v.m.Manifold.cube([20,12,6],center=True).translate([0,-17,2])
    text(40,90,'V75 — предыдущий вариант',26);text(835,90,'V76 — пологий переход, чуть толще',26)
    view([(previous['корпус_мини'].manifold^mask,(74,174,143))],(35,170,720,570),[.8,-1.9,1.0])
    view([(o['корпус_мини'].manifold^mask,(74,174,143))],(835,170,720,570),[.8,-1.9,1.0])
    text(30,785,'Увеличенный CAD-фрагмент; границы отсечения корпуса — только для этого сравнения.',22)
    im.save(ROOT/'docs/images/clover_v76_root_comparison.png')
if __name__=='__main__':main()
