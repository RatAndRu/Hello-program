"""Orthographic CAD overview of the actual V45 meshes, not generated imagery."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v45_free_hearts as g

def main():
    objects={tag:g.v33.load((g.EX/f'clover_keychain_led_v45_{tag}.forma').read_text()).scene.objects for tag in ['center','side']}
    green=(85,170,134);cyan=(88,192,211);gray=(168,188,191)
    panels=[('CENTER / лицо; сердца без пружин','center',[('корпус_клевера',green)]+[(n,cyan) for n in g.HEARTS],[.2,-.45,1]),
            ('SIDE / корпус изнутри, без крышки','side',[('корпус_клевера',green)],[.3,.4,-1]),
            ('Слайдер / сплошная юбка и широкая вилка','center',[('ползунок',cyan)],[.5,-1,.7]),
            ('Крышка SIDE / рамка и ориентация к слайдеру','side',[('крышка_клевера',gray)],[0,0,-1])]
    im=Image.new('RGB',(1500,1530),(20,29,34));d=ImageDraw.Draw(im)
    font=lambda size:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',size)
    d.text((25,15),'V45 — CAD-обзор изменений',font=font(30),fill='white')
    for k,(title,tag,items,normal) in enumerate(panels):
        x0=20+(k%2)*750;y0=80+(k//2)*720
        d.rounded_rectangle((x0,y0,x0+710,y0+695),radius=12,fill=(30,42,47))
        d.text((x0+15,y0+12),title,font=font(19),fill='white')
        n=np.array(normal,dtype=float);n/=np.linalg.norm(n)
        u=np.cross([0,1,0],n);u/=np.linalg.norm(u);w=np.cross(n,u)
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
                triangles.append((float((v[face]@n).mean()),[tuple(x) for x in p[face]],tuple(int(c*light) for c in col)))
        for _,pts,col in sorted(triangles,key=lambda t:t[0]):d.polygon(pts,fill=col)
    path=ROOT/'docs/images/clover_led_v45_overview.png';im.save(path);print(path)
if __name__=='__main__':main()
