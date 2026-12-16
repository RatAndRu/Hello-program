"""Render actual V41/V42 CAD silhouettes and a V42 detail; no printability claim."""
from pathlib import Path
import os,sys
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT.parent)
sys.path[:0]=['forma','forma/tools']
import make_clover_led_v42_full_ear_trim as g
import numpy as np
from PIL import Image,ImageDraw,ImageChops
im=Image.new('RGB',(1200,650),(22,29,34));d=ImageDraw.Draw(im)
for version,color in [(41,(105,115,123)),(42,(121,224,167))]:
 o=g.v33.load((g.EX/f'clover_keychain_led_v{version}_center.forma').read_text()).scene.objects
 # Side silhouette projection after clipping out main case. This includes the bore lips.
 import manifold3d as m
 solid=o['корпус_клевера'].manifold ^ m.Manifold.cube([18,8,14]).translate([-9,20,-8])
 section=solid.rotate([0,90,0]).project()
 mask=Image.new('1',im.size,0)
 for poly in section.to_polygons():
  pts=[(60+(float(p[1])-20)*135,580-(float(p[0])+5)*62) for p in poly]
  layer=Image.new('1',im.size,0);ImageDraw.Draw(layer).polygon(pts,fill=1);mask=ImageChops.logical_xor(mask,layer)
 if version==41:im.paste(color,(0,0),mask)
 else:im.paste(color,(0,0),mask)
d=ImageDraw.Draw(im);d.rectangle((0,0,1200,72),fill=(22,29,34));d.text((25,20),'CENTER side silhouette / actual CAD projection, not print',fill='white');d.text((25,42),'Gray: V41   Green: V42   Case at left, ear tip at right',fill='white');im.save('forma/docs/images/clover_led_v42_profile_comparison.png')

body=g.v33.load((g.EX/"clover_keychain_led_v42_center.forma").read_text()).scene.objects["корпус_клевера"].manifold
b=body ^ m.Manifold.cube([23,15,16]).translate([-11.5,15,-8])
mesh=b.to_mesh();v=np.array(mesh.vert_properties)[:,:3];f=np.array(mesh.tri_verts)
n=np.array([.85,1.6,-1.05]);n/=np.linalg.norm(n);u=np.cross([0,0,1],n);u/=np.linalg.norm(u);w=np.cross(n,u)
p=np.column_stack([v@u,v@w]);lo=p.min(0);hi=p.max(0);scale=min(1060/(hi-lo)[0],760/(hi-lo)[1]);p=(p-(lo+hi)/2)*scale+[600,460];p[:,1]=920-p[:,1]
im=Image.new('RGB',(1200,920),(22,29,34));d=ImageDraw.Draw(im)
for face in sorted(f,key=lambda face:float((v[face]@n).mean())):
 a=v[face];normal=np.cross(a[1]-a[0],a[2]-a[0]);normal/=max(np.linalg.norm(normal),1e-12);light=.35+.65*abs(normal@np.array([.2,.4,-.894]));c=tuple(int(x*light) for x in [126,207,168]);d.polygon([tuple(x) for x in p[face]],fill=c)
d.text((30,25),'V42 CENTER - actual CAD / full ear and bore-lip trim / not print validated',fill=(230,240,245));im.save(str(ROOT/'docs/images/clover_led_v42_center_flow.png'))
