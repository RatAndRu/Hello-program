"""Orthographic CAD overview of the actual V46 meshes, not generated imagery."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v46_yoyo as g

def main():
    objects={tag:g.v45.v33.load((g.EX/f'clover_keychain_led_v46_{tag}.forma').read_text()).scene.objects for tag in ['center','side']}
    green=(85,170,134);cyan=(88,192,211);gray=(168,188,191)
    panels=[('CENTER / лицо; сердца без пружин','center',[('корпус_клевера',green)]+[(n,cyan) for n in g.v45.HEARTS],[.2,-.45,1]),
            ('SIDE / новая глухая канавка по центру','side',[('корпус_клевера',green)]+[(n,cyan) for n in g.v45.HEARTS],[.2,-.45,1]),
            ('Слайдер / малая юбка и плавная перемычка','center',[('ползунок',cyan)],[.15,-1,.15]),
            ('Крышка SIDE / рамка и ориентация к слайдеру','side',[('крышка_клевера',gray)],[0,0,-1])]
    im=Image.new('RGB',(1500,1530),(20,29,34));d=ImageDraw.Draw(im)
    font=lambda size:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',size)
    d.text((25,15),'V46 — CAD-обзор изменений',font=font(30),fill='white')
    for k,(title,tag,items,normal) in enumerate(panels):
        x0=20+(k%2)*750;y0=80+(k//2)*720
        d.rounded_rectangle((x0,y0,x0+710,y0+695),radius=12,fill=(30,42,47))
        d.text((x0+15,y0+12),title,font=font(19),fill='white')
        n=np.array(normal,dtype=float);n/=np.linalg.norm(n)
        u=np.cross([0,0,1] if k==2 else [0,1,0],n);u/=np.linalg.norm(u);w=np.cross(n,u)
        arrays=[]
        for name,col in items:
            mesh=objects[tag][name].manifold.to_mesh();v=np.asarray(mesh.vert_properties)[:,:3];f=np.asarray(mesh.tri_verts)
            p=np.column_stack([v@u,v@w]);arrays.append((v,f,p,col))
        points=np.concatenate([a[2] for a in arrays]);lo=points.min(0);hi=points.max(0);mid=(lo+hi)/2
        scale=min(655/(hi-lo)[0],600/(hi-lo)[1]);triangles=[]
        for v,f,p,col in arrays:
            p=(p-mid)*scale;p[:,0]+=x0+355;p[:,1]=y0+365-p[:,1]
            for face in f:
                a=v[face];nr=np.cross(a[1]-a[0],a[2]-a[0]);nr/=max(np.linalg.norm(nr),1e-12)
                light=.40+.60*abs(nr@np.array([.2,-.4,.894]))
                triangles.append((v[face]@n,p[face].copy(),tuple(int(c*light) for c in col)))
        # Z-buffer avoids painter-sort artifacts where large case facets overlap hearts.
        pixels=np.asarray(im).copy();depth=np.full((im.height,im.width),-np.inf)
        for z,pts,col in triangles:
            xa=max(x0+5,int(np.floor(pts[:,0].min())));xb=min(x0+705,int(np.ceil(pts[:,0].max())))
            ya=max(y0+45,int(np.floor(pts[:,1].min())));yb=min(y0+690,int(np.ceil(pts[:,1].max())))
            if xa>xb or ya>yb:continue
            x,y=np.meshgrid(np.arange(xa,xb+1)+.5,np.arange(ya,yb+1)+.5)
            a,b,c=pts
            den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
            if abs(den)<1e-10:continue
            u1=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/den
            u2=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/den
            u3=1-u1-u2;zz=u1*z[0]+u2*z[1]+u3*z[2]
            current=depth[ya:yb+1,xa:xb+1]
            mask=(u1>=-1e-8)&(u2>=-1e-8)&(u3>=-1e-8)&(zz>current)
            current[mask]=zz[mask];pixels[ya:yb+1,xa:xb+1][mask]=col
        im=Image.fromarray(pixels);d=ImageDraw.Draw(im)
    path=ROOT/'docs/images/clover_led_v46_overview.png';im.save(path);print(path)
if __name__=='__main__':main()
