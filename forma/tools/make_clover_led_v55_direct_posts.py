#!/usr/bin/env python3
"""Independent breakaway posts, no shared support roofs or platforms."""
from pathlib import Path
import sys,json
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v54_four_supports as v54
v52=v54.v52;m=v54.m;EX=v54.EX;load=v54.load;geom=v52.geom
MARKER='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'


def supports(objects,tag,sites=None):
    if sites is None:sites=v54.SITES
    body=objects['на_столе_body_face_on_bed'].manifold
    native=objects['корпус_клевера'].manifold.rotate([180,0,0])
    shift=np.array(body.bounding_box())[:3]-np.array(native.bounding_box())[:3]
    lines=['# V55 PRINT ONLY: independent posts, no roofs. Remove before assembly.']
    names=[];report=[]
    for i,angle in enumerate([0,-90,180,90]):
        def world(x,y):
            p=m.Manifold.cube([.02,.02,.02]).translate([x-.01,y-.01,0]).rotate([0,0,angle]).rotate([180,0,0]).translate(shift)
            return np.array(p.bounding_box()).reshape(2,3).mean(axis=0)[:2]
        for j,(x,y) in enumerate(sites):
            selected=None
            offsets=sorted([(float(a),float(b)) for a in np.arange(-.6,.61,.2) for b in np.arange(-.6,.61,.2)],key=lambda p:p[0]*p[0]+p[1]*p[1])
            for dx,dy in offsets:
                pos=world(x+dx,y+dy)
                hits=body.ray_cast([*pos,.401],[*pos,11.9])
                if not hits:continue
                z=float(hits[0].position[2])
                if z<1.25:continue
                foot=m.CrossSection.circle(2.1,48).translate(pos).extrude(.40)
                shaft=m.CrossSection.circle(1.,48).translate(pos).extrude(z-.80-.35).translate([0,0,.35])
                cone=m.Manifold.cylinder(.60,1.,.30,48).translate([*pos,z-.80])
                structural=foot+shaft+cone
                if (structural^body).volume()>1e-7:continue
                tip=m.Manifold.cube([.4,.4,.22]).translate([pos[0]-.2,pos[1]-.2,z-.20])
                contact=(tip^body).volume()
                if not .0015<contact<.004:continue
                post=structural+tip
                if len(post.decompose())!=1:continue
                selected=(pos,z,post,contact,dx,dy);break
            if selected is None:raise ValueError((tag,i,j,'no collision-free direct contact'))
            pos,z,post,contact,dx,dy=selected
            n=f'отрывной_столбик_{i}_{j}';names.append(n)
            circle=lambda r:geom.profile_args(m.CrossSection.circle(r,48).translate(pos))
            low=m.CrossSection.circle(1.,48).translate(pos).to_polygons()[0].tolist()
            high=m.CrossSection.circle(.30,48).translate(pos).to_polygons()[0].tolist()
            fmt=lambda v:json.dumps(v,separators=(',',':'))
            lines.extend([f'{n}_основание = extrude {circle(2.1)} height=0.40',
                          f'{n}_ствол = extrude {circle(1.)} height={z-.80-.35:.9f}',
                          f'{n}_ствол = translate [{n}_ствол] offset=[0,0,0.35]',
                          f'{n}_конус = loft sections={fmt([low,high])} positions={fmt([z-.80,z-.20])} axis=z',
                          f'{n}_шейка = box size=[0.40,0.40,0.22] at=[{pos[0]:.9f},{pos[1]:.9f},{z-.20:.9f}]',
                          f'{n} = union [{n}_основание,{n}_ствол,{n}_конус,{n}_шейка]'])
            report.append({'heart':i,'post':j,'bed_xy':pos.tolist(),'local_xy':[x+dx,y+dy],'contact_z':z,'contact_mm3':contact,'volume_mm3':post.volume()})
    lines.append('отрывные_столбики_v55 = union ['+','.join(names)+']')
    lines.append('на_столе_body_face_on_bed = union [на_столе_body_face_on_bed,отрывные_столбики_v55]')
    return '\n'.join(lines)+'\n',report


def main():
    Path('.arena').mkdir(exist_ok=True)
    for tag in ['center','side']:
        text=(EX/f'clover_keychain_led_v54_{tag}.forma').read_text()
        text='# V55: assembly unchanged from V54; print layout has direct breakaway posts only.\n'+text
        (EX/f'clover_keychain_led_v55_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v54_{tag}_parts.forma').read_text()
        layout=old.split(MARKER,1)[1].split('# V52 PRINT ONLY:',1)[0]
        plate=text+'\n'+MARKER+layout
        block,report=supports(load(plate).scene.objects,tag)
        plate+='\n'+block
        p=EX/f'clover_keychain_led_v55_{tag}_parts.forma';p.write_text(plate)
        r=load(plate);parts=r.visible_solids();assert len(parts)==9
        for obj in parts:assert len(obj.manifold.decompose())==1,(tag,obj.name)
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V55_{tag}_{x.name}' for x in parts},f'V55 {tag}: independent direct breakaway posts',
            'NO SUPPORT ROOFS. Four independent posts per heart pocket,16 total. Flared foot diameter4.20,shaft diameter2.00, '
            'tapered nose,neck0.40x0.40x0.22 with nominal0.20-mm exposed height and0.02-mm Boolean overlap. '
            'REMOVE all posts before assembly. Physical PETG removal/strength and bridging untested. '
            'Automatic slicer supports may still be needed. Assembly geometry unchanged from V54.'))
        (ROOT/f'docs/clover_led_v55_{tag}_posts.json').write_text(json.dumps(report,indent=2)+'\n')
        print(tag,'exported',len(parts),'parts',report,flush=True)

if __name__=='__main__':main()
