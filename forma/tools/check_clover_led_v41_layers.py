"""Audit actual CAD slices; not a slicer or printability certification."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v41_ear_45 as g
import manifold3d as m
import numpy as np
from PIL import Image,ImageDraw
results={}
for tag in ['center','side']:
 r=g.v33.load((g.EX/f'clover_keychain_led_v41_{tag}.forma').read_text());o=r.scene.objects
 body=o['корпус_клевера'].manifold
 sign=-1 if tag=='side' else 1
 window=m.CrossSection.square([18,8]).translate([-9,19 if sign==1 else -27])
 worst=(0,0);total=0
 for z in np.arange((4.2 if tag=='center' else 4.)-.3,-7.61,-.2):
  cur=body.slice(float(z));prev=body.slice(float(z+.2))
  a=((cur-prev.offset(.2,quality=64))^window).area()
  if a>worst[1]:worst=(float(z),float(a))
  total+=a
 results[tag]={'layer_mm':.2,'xy_expansion_mm':.2,'window_y':[19,27] if sign==1 else [-27,-19], 'max_area_outside_previous_layer_expanded_0_2_mm2':worst[1], 'assembly_z_at_max':worst[0], 'note':'Geometry section diagnostic, not slicer G-code; includes all material inside window.'}
 if tag=='center':
  b=body ^ m.Manifold.cube([23,15,16]).translate([-11.5,15,-8])
  mesh=b.to_mesh();v=np.array(mesh.vert_properties)[:,:3];f=np.array(mesh.tri_verts)
  n=np.array([.85,1.6,-1.05]);n/=np.linalg.norm(n);u=np.cross([0,0,1],n);u/=np.linalg.norm(u);w=np.cross(n,u)
  p=np.column_stack([v@u,v@w]);lo=p.min(0);hi=p.max(0);scale=min(1060/(hi-lo)[0],760/(hi-lo)[1]);p=(p-(lo+hi)/2)*scale+[600,460];p[:,1]=920-p[:,1]
  im=Image.new('RGB',(1200,920),(22,29,34));d=ImageDraw.Draw(im)
  for face in sorted(f,key=lambda face:float((v[face]@n).mean())):
   a=v[face];normal=np.cross(a[1]-a[0],a[2]-a[0]);normal/=max(np.linalg.norm(normal),1e-12);light=.35+.65*abs(normal@np.array([.2,.4,-.894]));c=tuple(int(x*light) for x in [126,207,168]);d.polygon([tuple(x) for x in p[face]],fill=c)
  d.text((30,25),'V41 CENTER - actual CAD / terminal taper 45 deg / not print validated',fill=(230,240,245));im.save(str(ROOT/'docs/images/clover_led_v41_center_flow.png'))
open(ROOT/'docs/clover_led_v41_layer_check.json','w').write(json.dumps(results,indent=2)+'\n')
print(results)
