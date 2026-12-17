#!/usr/bin/env python3
"""Replace solid pocket plugs by hollow supports UNDER pocket perimeters."""
from pathlib import Path
import sys,json
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v57_outer_led_wall as v57
v56=v57.v56;v55=v57.v55;v52=v57.v52;m=v57.m;EX=v57.EX;geom=v57.geom;load=v57.load
SITES=[(-5.0,17.5),(5.0,17.5),(-4.8,13.0),(4.8,13.0)]


def resample_perimeter(points,count=8):
    p=np.asarray(points);edge=np.roll(p,-1,axis=0)-p;length=np.linalg.norm(edge,axis=1)
    distances=np.r_[0.,np.cumsum(length)];result=[]
    for t in np.arange(count)*distances[-1]/count:
        i=min(np.searchsorted(distances,t,side='right')-1,len(p)-1)
        result.append(p[i]+edge[i]*(t-distances[i])/length[i])
    return result


def perimeter_supports(objects,tag):
    body=objects['на_столе_body_face_on_bed'].manifold
    native=objects['корпус_клевера'].manifold.rotate([180,0,0])
    shift=np.array(body.bounding_box())[:3]-np.array(native.bounding_box())[:3]
    pocket=objects['выемка_ножки'].manifold.translate([0,-.5,0])
    lines=['# V58 PRINT ONLY: hollow contour supports below the OUTSIDE perimeter, not pocket floor.']
    names=[];reports=[]
    for i,angle in enumerate([0,-90,180,90]):
        shape=pocket.rotate([0,0,angle]).rotate([180,0,0]).translate(shift).project()
        inner=shape.offset(.05,quality=48)
        foot=shape.offset(.65,quality=48)-inner
        wall=shape.offset(.55,quality=48)-inner
        sites=resample_perimeter(shape.offset(.30,quality=48).to_polygons()[0],8)
        heights=[]
        for x,y in sites:
            hits=body.ray_cast([float(x),float(y),.401],[float(x),float(y),11.9])
            assert hits,(tag,i,'missing perimeter underside')
            heights.append(float(hits[0].position[2]))
        assert max(heights)-min(heights)<1e-6,(tag,i,heights)
        z=min(heights)
        base=foot.extrude(.40)
        stem=wall.extrude(z-.20-.35).translate([0,0,.35])
        structural=base+stem
        assert (structural^body).volume()<1e-6,(tag,i,'ring collides with body')
        assert (structural.project()^shape).area()<1e-6
        n=f'контурная_опора_{i}';names.append(n)
        lines.extend([f'{n}_основание = extrude {geom.profile_args(foot)} height=.40',
                      f'{n}_стенка = extrude {geom.profile_args(wall)} height={z-.20-.35:.9f}',
                      f'{n}_стенка = translate [{n}_стенка] offset=[0,0,.35]'])
        partnames=[n+'_основание',n+'_стенка'];pieces=[base,stem];contacts=[]
        for j,(x,y) in enumerate(sites):
            neck=m.Manifold.cube([.4,.4,.22]).translate([x-.2,y-.2,z-.20])
            assert (neck.project()^shape).area()<1e-6,(tag,i,j,'contact inside pocket')
            volume=(neck^body).volume()
            assert .0029<volume<.0035,(tag,i,j,volume)
            assert (neck^stem).volume()<1e-6 # surfaces join at the intended Z plane
            partnames.append(f'{n}_шейка_{j}');pieces.append(neck)
            lines.append(f'{n}_шейка_{j} = box size=[.40,.40,.22] at=[{x:.9f},{y:.9f},{z-.20:.9f}]')
            contacts.append({'xy':[float(x),float(y)],'contact_mm3':volume})
        solid=m.Manifold.batch_boolean(pieces,m.OpType.Add)
        assert len(solid.decompose())==1,(tag,i,'disconnected contact')
        lines.append(f'{n} = union ['+','.join(partnames)+']')
        reports.append({'heart':i,'contact_height':z,'contacts':contacts,'perimeter_inside_pocket_area_mm2':(solid.project()^shape).area(),'volume_mm3':solid.volume()})
    lines.append('контурные_опоры_v58 = union ['+','.join(names)+']')
    lines.append('на_столе_body_face_on_bed = union [на_столе_body_face_on_bed,контурные_опоры_v58]')
    return '\n'.join(lines)+'\n',reports


def main():
    Path('.arena').mkdir(exist_ok=True)
    for tag in ['center','side']:
        text='# V58: assembly unchanged; hollow print supports under small-pocket perimeters.\n'+(EX/f'clover_keychain_led_v57_{tag}.forma').read_text()
        (EX/f'clover_keychain_led_v58_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v57_{tag}_parts.forma').read_text()
        layout=old.split(v55.MARKER,1)[1].split('# V55 PRINT ONLY:',1)[0]
        plate=text+'\n'+v55.MARKER+layout
        initial=load(plate)
        block,posts=v55.supports(initial.scene.objects,tag,SITES)
        rings,report=perimeter_supports(initial.scene.objects,tag)
        plate+='\n'+block+rings
        p=EX/f'clover_keychain_led_v58_{tag}_parts.forma';p.write_text(plate)
        r=load(plate);parts=r.visible_solids();assert len(parts)==9
        for obj in parts:assert len(obj.manifold.decompose())==1,(tag,obj.name)
        supports=r.scene.objects['контурные_опоры_v58'].manifold+r.scene.objects['отрывные_столбики_v55'].manifold
        assert len(supports.decompose())==20,(tag,'supports joined')
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V58_{tag}_{x.name}' for x in parts},f'V58 {tag}: hollow pocket perimeter supports',
            'Assembly unchanged fromV57. Four HOLLOW supports OUTSIDE small-pocket contours, eight breakaway necks each. '
            'Contact at actual perimeter underside, NOT internal pocket floor. 16 ordinary posts retained and repositioned to clear the hollow perimeter supports. '
            'REMOVE all20 supports before assembly. PETG breakaway force, bridging and print quality untested.'))
        (ROOT/f'docs/clover_led_v58_{tag}_supports.json').write_text(json.dumps({'posts':posts,'perimeter_supports':report},indent=2)+'\n')
        print(tag,'exported',len(parts),'parts',flush=True)
if __name__=='__main__':main()
