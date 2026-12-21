"""Orthographic shaded render of actual slider triangles, no image generation."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v60_full_ramps as v

def main():
    im=Image.new('RGB',(1500,950),(22,30,36));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    def text(x,y,s,n=22):d.text((x,y),s,font=font(n),fill=(225,235,237))
    text(25,20,'V60 / Длинные цельные скаты от зубцов до площадки слайдера',28)
    text(25,70,'Настоящие треугольники модели. Высота зубцов и рабочий зазор сохранены.',22)
    cam=np.array([1.,1.5,.90]);cam/=np.linalg.norm(cam)
    right=np.cross([0,0,1],cam);right/=np.linalg.norm(right)
    up=np.cross(cam,right)
    light=np.array([1.,.8,1.6]);light/=np.linalg.norm(light)
    allmeshes=[]
    for version in [59,60]:
        o=v.load((v.EX/f'clover_keychain_led_v{version}_center.forma').read_text()).scene.objects
        mesh=o['ползунок'].manifold.to_mesh()
        points=np.asarray(mesh.vert_properties)[:,:3].astype(float)
        faces=np.asarray(mesh.tri_verts)
        uv=np.column_stack([points@right,points@up]);allmeshes.append((points,faces,uv))
    bounds=np.vstack([a[2] for a in allmeshes]);center=(bounds.min(axis=0)+bounds.max(axis=0))/2
    scale=min(630/np.ptp(bounds[:,0]),560/np.ptp(bounds[:,1]))
    for col,(points,faces,uv) in enumerate(allmeshes):
        base=np.array([151,174,188]) if col==0 else np.array([237,185,96])
        tri=points[faces];normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);norm=np.linalg.norm(normal,axis=1)
        normal/=np.maximum(norm[:,None],1e-12)
        depth=tri.mean(axis=1)@cam
        visible=normal@cam>1e-7
        for idx in np.argsort(depth):
            if not visible[idx]:continue
            a=uv[faces[idx]]-center
            polygon=[(375+750*col+x*scale,455-y*scale) for x,y in a]
            brightness=.32+.68*max(0.,float(normal[idx]@light))
            d.polygon(polygon,fill=tuple(np.clip(base*brightness,0,255).astype(int)))
        text(30+col*750,135,'V59: утолщения на узком основании' if col==0 else 'V60: горки опираются прямо на ручку',23)
    text(25,790,'V60: нижняя часть скатов начинается на Z=−8,20 мм и входит в широкую площадку.',22)
    text(25,835,'Проход в крышке локально подогнан под полный ход новых скатов; удерживающие упоры проверены.',20)
    text(25,900,'Геометрический рендер, не испытание прочности. PETG и зацепление реального рычажка требуют примерки.',19)
    p=ROOT/'docs/images/clover_led_v60_full_ramps.png';im.save(p);print(p)
if __name__=='__main__':main()
