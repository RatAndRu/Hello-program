"""Render real clipped V43/V44 meshes, highlighting material actually added to the case."""
from pathlib import Path
import sys
import numpy as np
import manifold3d as m
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v44_root_reinforcement as g
OUT=ROOT/'docs/images/clover_led_v44_root_comparison.png'


def cube(size,center):
    return m.Manifold.cube(size).translate([center[0]-size[0]/2,center[1]-size[1]/2,center[2]])


def arrays(s):
    mesh=s.to_mesh()
    return np.asarray(mesh.vert_properties)[:,:3],np.asarray(mesh.tri_verts)


def font(size):
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',size)


def main():
    objects={}
    for tag in ['center','side']:
        for v in [43,44]:
            objects[tag,v]=g.v33.load((g.EX/f'clover_keychain_led_v{v}_{tag}.forma').read_text()).scene.objects
    rows=[
        ('CENTER — неподвижный зацеп на широкой стенке','center',[8.2,4.0,3.4],[0,13.3,.05],[.65,-1.5,1.2]),
        ('CENTER — срез корня защёлки корпуса/отсека','center',[5.6,4.0,1.7],[13.5,8.15,-1.5],[1.2,-1.0,1.0]),
        ('CENTER — корни держателя LED','center',[5.3,3.8,4.4],[4.4,0,.05],[1.,-1.,-.9]),
        ('SIDE — корни держателя LED','side',[2.5,4.6,8.0],[0,20.6,-6.0],[1.,-1.,.45]),
    ]
    im=Image.new('RGB',(1300,2000),(19,27,32));draw=ImageDraw.Draw(im)
    draw.text((28,18),'V44 / усиление зацепов и оснований креплений',font=font(28),fill=(235,242,245))
    draw.text((28,58),'Реальные CAD-срезы. Оранжевым — только добавленный материал. Не фотография печати.',font=font(18),fill=(174,194,200))
    for row,(title,tag,size,center,normal) in enumerate(rows):
        top=110+row*465
        draw.text((28,top),title,font=font(21),fill=(230,240,245))
        window=cube(size,center)
        old=objects[tag,43]['корпус_клевера'].manifold
        new=objects[tag,44]['корпус_клевера'].manifold
        solids=[(old^window,(130,152,166)),(old^window,(106,187,151)),((new-old)^window,(244,175,81))]
        n=np.array(normal);n/=np.linalg.norm(n)
        u=np.cross([0,0,1],n);u/=np.linalg.norm(u);w=np.cross(n,u)
        geometry=[arrays(s) for s,_ in solids]
        projections=[np.column_stack([v@u,v@w]) for v,_ in geometry]
        points=np.concatenate(projections);lo=points.min(0);hi=points.max(0)
        scale=min(565/(hi-lo)[0],340/(hi-lo)[1]);mid=(lo+hi)/2
        for col,indices in [(0,[0]),(1,[1,2])]:
            x0=28+col*640
            draw.rounded_rectangle((x0,top+34,x0+615,top+442),radius=10,fill=(28,38,43))
            draw.text((x0+15,top+43),'V43 / до' if col==0 else 'V44 / после',font=font(19),fill=(225,236,240))
            triangles=[]
            for index in indices:
                v,f=geometry[index];p=(projections[index]-mid)*scale
                p[:,0]+=x0+307;p[:,1]=top+251-p[:,1]
                for face in f:
                    a=v[face];nr=np.cross(a[1]-a[0],a[2]-a[0]);nr/=max(np.linalg.norm(nr),1e-12)
                    lighting=.35+.65*abs(nr@np.array([.2,-.4,.894]))
                    color=tuple(int(x*lighting) for x in solids[index][1])
                    triangles.append((float((v[face]@n).mean()),[tuple(x) for x in p[face]],color))
            for _,pts,color in sorted(triangles,key=lambda x:x[0]):draw.polygon(pts,fill=color)
    OUT.parent.mkdir(parents=True,exist_ok=True);im.save(OUT)
    print(OUT)

if __name__=='__main__':main()
