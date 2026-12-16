#!/usr/bin/env python3
"""V34 permanent hollow ear gusset, built from bed plane; no sacrificial support."""
from pathlib import Path
import sys
import numpy as np
import manifold3d as m
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from forma.run import build
import make_clover_led_v33_no_support as v33
import make_clover_led_v25_vine as geom
EX=ROOT/'examples'


def load(text):return v33.load(text)


def gusset_block(side):
    s=.9 if side else 1.;front=4. if side else 4.2
    height=4.7 if side else 4.8;cy=-23.5 if side else 25.
    # Print coordinates: outward cone expands gradually from Z=0 at the front plane.
    # A conical bore also avoids a sudden inward ledge under the old rounded hole.
    outer=geom.points(geom.ellipse(4.6*s,4.6*s))
    inner=geom.points(geom.ellipse(2.94*s,2.94*s))
    # Exclude the entire XY projection of moving hearts, not just the rest pose.
    src=(EX/f'clover_keychain_led_v33_{"side" if side else "center"}.forma').read_text()
    objects=load(src).scene.objects
    hearts=[objects['лист_'+n].manifold.project() for n in ['верх','право','низ','лево']]
    protected=m.CrossSection.batch_boolean(hearts,m.OpType.Add).offset(.15,quality=48)
    lines=['\n# V34: постоянный полый наплыв от плоскости печати, не отрывная опора.',
           f'наплыв_наруж_сыр = extrude profile={outer} height={height} scale_top={5/4.6:.10f}',
           f'наплыв_проход_сыр = extrude profile={inner} height={height} scale_top={2.53/2.94:.10f}',
           'наплыв_сыр = difference [наплыв_наруж_сыр,наплыв_проход_сыр]',
           f'наплыв_сыр = translate [наплыв_сыр] offset=[0,{-cy},0]',
           'наплыв_сыр = rotate [наплыв_сыр] angle=180 axis=x',
           f'наплыв_сыр = translate [наплыв_сыр] offset=[0,0,{front}]']
    cuts=[]
    for i,part in enumerate(protected.decompose()):
        name=f'защита_сердец_наплыв_{i}';cuts.append(name)
        lines.extend([f'{name} = extrude {geom.profile_args(part)} height=13',f'{name} = translate [{name}] offset=[0,0,-7.8]'])
    # Keep the accepted diamond visible by clearing ONLY added material in its projection near root.
    root_y=-19. if side else 19.5
    lines.extend([f'область_корня_наплыва = box size=[20,7,13] at=[0,{root_y},-7.8]',
                  'ромб_корня_наплыва = intersect [ромб_ушка_маска,область_корня_наплыва]'])
    lines.append('наплыв_ушка = difference [наплыв_сыр,'+','.join(cuts+['ромб_корня_наплыва'])+']')
    lines.extend(['корпус_без_наплыва = translate [корпус_клевера] offset=[0,0,0]',
                  'hide корпус_без_наплыва',
                  'корпус_клевера = union [корпус_клевера,наплыв_ушка]'])
    return '\n'.join(lines)+'\n'


def assembly_text(side):
    tag='side' if side else 'center'
    t=(EX/f'clover_keychain_led_v33_{tag}.forma').read_text()
    pos=t.index('крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]')
    return '# V34: постоянный наплыв ушка; крышка клеймом к столу в _parts; печать не испытана.\n'+t[:pos]+gusset_block(side)+t[pos:]


def main():
    for tag in ['center','side']:
        assembly=assembly_text(tag=='side')
        (EX/f'clover_keychain_led_v34_{tag}.forma').write_text(assembly)
        old=(EX/f'clover_keychain_led_v33_{tag}_parts.forma').read_text()
        split='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
        layout=old.split(split,1)[1]
        text='# V34: 9 деталей, ушко с постоянным наплывом, крышка клеймом вниз.\n'+assembly+'\n'+split+layout
        p=EX/f'clover_keychain_led_v34_{tag}_parts.forma';p.write_text(text)
        r=load(text);parts=r.visible_solids()
        p.with_suffix('.3mf').write_bytes(v33.exp.v20.make_3mf(parts,{o.name:f'V34_{tag}_{o.name}' for o in parts},
            f'V34 {tag} permanent hollow ear gusset',
            'Permanent gusset from build plate to lug. No sacrificial support. Lid stamp faces bed. '
            'Lug bore preserved. Geometry prototype: strength and actual support-free print not validated. '
            'Other overhangs still require slicer review. No profile or G-code.'))
        # Exact small print trial of the permanent root, not a detachable support.
        o=r.scene.objects
        placed=o['на_столе_body_face_on_bed'].manifold
        raw=o['корпус_клевера'].manifold.rotate([180,0,0])
        shift=np.asarray(placed.bounding_box())[:3]-np.asarray(raw.bounding_box())[:3]
        ear=o['кольцо_ушка'].manifold.rotate([180,0,0]).translate(shift)
        bb=np.asarray(ear.bounding_box()).reshape(2,3)
        lo,hi=bb[0,:2].copy()-[2,1],bb[1,:2].copy()+[2,1]
        if tag=='center':hi[1]+=5
        else:lo[1]-=5
        dims=hi-lo;mid=(hi+lo)/2;delta=[4-lo[0],4-lo[1]]
        coupon=text+'\n# V34: точная проба постоянного наплыва в ориентации печати.\n'
        for obj in parts:coupon+=f'hide {obj.name}\n'
        coupon+=f'окно_пробы = box size=[{dims[0]:.6f},{dims[1]:.6f},13] at=[{mid[0]:.6f},{mid[1]:.6f},0]\n'
        coupon+='проба_наплыва = intersect [на_столе_body_face_on_bed,окно_пробы]\n'
        coupon+=f'проба_наплыва = translate [проба_наплыва] offset=[{delta[0]:.6f},{delta[1]:.6f},0]\n'
        cp=EX/f'clover_keychain_led_v34_{tag}_ear_test.forma';cp.write_text(coupon)
        c=load(coupon)
        cp.with_suffix('.3mf').write_bytes(v33.exp.v20.make_3mf(c.visible_solids(),
            {obj.name:f'V34_{tag}_PERMANENT_GUSSET_COUPON' for obj in c.visible_solids()},
            f'V34 {tag} permanent ear gusset trial',
            'Exact body crop with permanent hollow ear gusset. Nothing is torn away. '
            'Prototype: support-free slicing, strength and actual printing not validated.'))
        print(tag,'gusset',o['наплыв_ушка'].manifold.volume(),'body components',len(o['корпус_клевера'].manifold.decompose()),flush=True)
        for n in ['лист_верх','лист_право','лист_низ','лист_лево','крышка_клевера']:
            print(n,(o['наплыв_ушка'].manifold^o[n].manifold).volume(),flush=True)

if __name__=='__main__':main()
