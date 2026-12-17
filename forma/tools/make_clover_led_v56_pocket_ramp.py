#!/usr/bin/env python3
"""Small-pocket shaped posts, thicker retaining lips/LED wall, tapered slider seat."""
from pathlib import Path
from functools import lru_cache
import sys,re,json
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v55_direct_posts as v55
v52=v55.v52;m=v55.m;geom=v55.geom;load=v55.load;EX=v55.EX
SITES=[(-4.8,16.2),(4.8,16.2),(-4.0,11.8),(4.0,11.8)]
fmt=lambda x:json.dumps(x,separators=(',',':'))


def loft(name,profiles,z):
    # Common polar samples keep correspondence despite offset adding/removing vertices.
    sections=[]
    for profile in profiles:
        p=np.array(profile.to_polygons()[0]);center=(p.min(axis=0)+p.max(axis=0))/2
        a=p-center;e=np.roll(p,-1,axis=0)-p;points=[]
        cross=lambda u,v:u[...,0]*v[...,1]-u[...,1]*v[...,0]
        for angle in np.linspace(0,2*np.pi,256,endpoint=False):
            d=np.array([np.cos(angle),np.sin(angle)]);den=cross(d,e)
            good=abs(den)>1e-12
            distance=np.divide(cross(a,e),den,out=np.full(len(a),np.inf),where=good)
            t=np.divide(cross(a,d),den,out=np.full(len(a),np.inf),where=good)
            hits=distance[(distance>=0)&(t>=-1e-9)&(t<=1+1e-9)]
            points.append((center+d*hits.min()).tolist())
        sections.append(points)
    return f'{name} = loft sections={fmt(sections)} positions={fmt(z)} axis=z\n'


@lru_cache(maxsize=2)
def prepare(tag):
    text=(EX/f'clover_keychain_led_v55_{tag}.forma').read_text()
    text,n=re.subn(r'^(камера_каймы_мест = extrude .*?) height=2.05$',r'\1 height=1.90',text,flags=re.M);assert n==1
    if tag=='center':
        text=text.replace('param led_exit_d=5.10 min=5.05 max=5.15','param led_exit_d=5.00 min=4.95 max=5.15')
        # Explicit 128-sided bore avoids legacy cylinder quality reducing the
        # inscribed diameter by another unintended fraction of a millimetre.
        unit=m.CrossSection.circle(1.,128).to_polygons()[0]
        symbolic='['+','.join(f'[{x:.10f}*led_exit_r,{y:.10f}*led_exit_r]' for x,y in unit)+']'
        text,n=re.subn(r'^LED_сквозное = cylinder .*$',lambda _:'LED_сквозное = extrude profile='+symbolic+' height=1.50\nLED_сквозное = translate [LED_сквозное] offset=[0,0,2.75]',text,flags=re.M)
        assert n==1
    # The final V53 reinforcement refills the old groove, so this really narrows it.
    def inner(match):return 'LED_канавка_v53_внутр = extrude '+geom.profile_args(m.CrossSection.circle(3.15,128))+' height=0.50'
    text,n=re.subn(r'^LED_канавка_v53_внутр = extrude .*$',inner,text,flags=re.M);assert n==1
    o=load(text).scene.objects
    road=o['дорожка'].manifold.project()
    local=o['дорожка_проф'].manifold.project().offset(-.20,quality=96).translate([0,15.4])
    block=('корпус_клевера = difference [корпус_клевера,LED_сквозное]\n' if tag=='center' else '')
    block+=loft('дорожка_v56',[road,road.offset(-.62,quality=96)],[-7.72,-7.10])
    block+='крышка_возврат_дорожки_v56 = intersect [крышка_заг,дорожка]\n'
    block+='крышка_клевера = union [крышка_клевера,крышка_возврат_дорожки_v56]\n'
    block+='крышка_клевера = difference [крышка_клевера,щель,дорожка_v56]\n'
    block+=loft('подточка_скат_v56',[local,local.offset(-.62,quality=96)],[-7.72,-7.10])
    block+='подточка_низ_v56 = box size=[60,60,5] at=[0,0,-12.72]\n'
    block+='подточка_верх_v56 = box size=[60,60,20] at=[0,0,-7.10]\n'
    block+='подточка_маска_v56 = union [подточка_низ_v56,подточка_скат_v56,подточка_верх_v56]\n'
    block+='подточка_маска_v56 = translate [подточка_маска_v56] offset=[drive_pos,0,0]\n'
    block+='ползунок = intersect [ползунок,подточка_маска_v56]\n'
    marker='крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]'
    text=text.replace(marker,block+marker)
    return '# V56: lip +.15, central LED bore5.00/groove3.15..4.05, 45deg slider recess and matched handle.\n'+text


def pocket_supports(objects,tag):
    body=objects['на_столе_body_face_on_bed'].manifold
    native=objects['корпус_клевера'].manifold.rotate([180,0,0])
    shift=np.array(body.bounding_box())[:3]-np.array(native.bounding_box())[:3]
    pocket=objects['выемка_ножки'].manifold.translate([0,-.5,0])
    lines=['# V56 PRINT ONLY: four shaped tooth-pocket posts, independent of ordinary posts.'];names=[];report=[]
    for i,angle in enumerate([0,-90,180,90]):
        shape=pocket.rotate([0,0,angle]).rotate([180,0,0]).translate(shift).project()
        top=shape.offset(-.20,quality=48);stem=shape.offset(-.40,quality=48)
        # Original pocket ends at native Z=.70; this is its printed roof height.
        bounds=top.bounds();cx=(bounds[0]+bounds[2])/2;cy=(bounds[1]+bounds[3])/2
        hits=body.ray_cast([cx,cy,.401],[cx,cy,11.9])
        assert hits,(tag,i,'no small-pocket ceiling')
        z=float(hits[0].position[2])
        base=top.extrude(.40);shaft=stem.extrude(z-.80-.35).translate([0,0,.35])
        transition=loft(f'карман_опора_{i}_переход',[stem,top],[z-.80,z-.20])
        cone=load(transition+f'show карман_опора_{i}_переход\n').scene.objects[f'карман_опора_{i}_переход'].manifold
        structural=base+shaft+cone
        assert (structural^body).volume()<1e-6,(tag,i,'pocket post collision',(structural^body).volume())
        area=top^(body.slice(z+.01)-body.slice(z-.01))
        sites=v52.choose_tips(area,3)
        n=f'фигурный_столбик_{i}';names.append(n)
        lines.extend([f'{n}_основание = extrude {geom.profile_args(top)} height=0.40',
                      f'{n}_ствол = extrude {geom.profile_args(stem)} height={z-.80-.35:.8f}',
                      f'{n}_ствол = translate [{n}_ствол] offset=[0,0,.35]',transition.strip()])
        pieces=[base,shaft,cone];partnames=[n+'_основание',n+'_ствол',f'карман_опора_{i}_переход']
        for j,(x,y) in enumerate(sites):
            t=f'{n}_шейка_{j}';partnames.append(t)
            tip=m.Manifold.cube([.4,.4,.22]).translate([x-.2,y-.2,z-.20]);pieces.append(tip)
            assert .001<(tip^body).volume()<.0041
            lines.append(f'{t} = box size=[.40,.40,.22] at=[{x:.8f},{y:.8f},{z-.20:.8f}]')
        solid=m.Manifold.batch_boolean(pieces,m.OpType.Add)
        assert len(solid.decompose())==1
        lines.append(f'{n} = union ['+','.join(partnames)+']')
        report.append({'heart':i,'contact_height':z,'tips':sites,'contact_mm3':(solid^body).volume(),'volume_mm3':solid.volume()})
    lines.append('фигурные_столбики_v56 = union ['+','.join(names)+']')
    lines.append('на_столе_body_face_on_bed = union [на_столе_body_face_on_bed,фигурные_столбики_v56]')
    return '\n'.join(lines)+'\n',report


def main():
    Path('.arena').mkdir(exist_ok=True)
    for tag in ['center','side']:
        text=prepare(tag);(EX/f'clover_keychain_led_v56_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v55_{tag}_parts.forma').read_text()
        layout=old.split(v55.MARKER,1)[1].split('# V55 PRINT ONLY:',1)[0]
        plate=text+'\n'+v55.MARKER+layout
        initial=load(plate)
        block,posts=v55.supports(initial.scene.objects,tag,SITES)
        pocketblock,pockets=pocket_supports(initial.scene.objects,tag)
        plate+='\n'+block+pocketblock
        p=EX/f'clover_keychain_led_v56_{tag}_parts.forma';p.write_text(plate)
        r=load(plate);parts=r.visible_solids();assert len(parts)==9
        for obj in parts:assert len(obj.manifold.decompose())==1,(tag,obj.name)
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V56_{tag}_{x.name}' for x in parts},f'V56 {tag} shaped pocket posts, reinforced lips and ramped slider',
            '16 ordinary posts plus4 shaped small-tooth-pocket posts. REMOVE supports before assembly. '
            'Retaining lip thickened .15mm. Slider recess45deg/matched handle. Central bore5.00 CENTER, groove .90mm. '
            'PETG printing, forces, support removal and actual LED fit untested. Other supports may be required.'))
        (ROOT/f'docs/clover_led_v56_{tag}_supports.json').write_text(json.dumps({'posts':posts,'pocket_posts':pockets},indent=2)+'\n')
        print(tag,'exported',len(parts),'parts',flush=True)
if __name__=='__main__':main()
