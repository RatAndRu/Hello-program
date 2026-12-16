#!/usr/bin/env python3
"""V35 filled diamond-root gusset. Starts from V33, NOT the rejected V34 collar."""
from pathlib import Path
import sys
import numpy as np
import manifold3d as m
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v33_no_support as v33
import make_clover_led_v25_vine as geom
import make_clover_led_v27_thin as v27
EX=ROOT/'examples'
HEARTS=['лист_'+n for n in ['верх','право','низ','лево']]


def load(text):return v33.load(text)


def gusset_block(side,objects):
    mid=-1.9 if side else -1.8
    ear_y=23.5 if side else 25.
    inner=m.CrossSection([[(-7.8,0),(0,-4.8),(7.8,0),(0,4.8)]]).offset(-.2)
    # Conformal root: each transverse triangle begins at the actual curved case skin.
    # Its width/height follow the INNER diamond, so the surrounding groove is untouched.
    poly=np.asarray(inner.to_polygons()[0]);a=float(np.max(np.abs(poly[:,0])));b=float(np.max(np.abs(poly[:,1])))
    outline=np.asarray(v27.outline().to_polygons()[0])
    def surface_y(x):
        hits=[]
        for p,q in zip(outline,np.roll(outline,-1,axis=0)):
            if abs(q[0]-p[0])<1e-10:continue
            t=(x-p[0])/(q[0]-p[0])
            if 0<=t<=1:hits.append(float(p[1]+t*(q[1]-p[1])))
        return max(hits)
    positions=np.linspace(-a+.01,a-.01,81)
    sections=[]
    for x in positions:
        w=1-abs(x)/a
        skin=surface_y(float(x))
        sections.append([[skin-.2,mid-b*w],[skin+8.2*w,mid+1.2*w],[skin-.2,mid+b*w]])
    def fmt(v):
        if isinstance(v,(list,np.ndarray)):return '['+','.join(fmt(x) for x in v)+']'
        return f'{float(v):.8f}'
    protected=m.CrossSection.batch_boolean([objects[n].manifold.project() for n in HEARTS],m.OpType.Add).offset(.15,quality=48)
    lines=['\n# V35: заполненный ромбовидный наплыв, а не цилиндр и не рамка.',
           f'наплыв_ромб_сыр = loft sections={fmt(sections)} positions={fmt(positions)} axis=x']
    if side:lines.append('наплыв_ромб_сыр = rotate [наплыв_ромб_сыр] angle=180 axis=z')
    lines.extend([f'внутренняя_защита_наплыва = extrude {geom.profile_args(v27.outline().offset(-.2))} height=14',
                  'внутренняя_защита_наплыва = translate [внутренняя_защита_наплыва] offset=[0,0,-8]'])
    cuts=['внутренняя_защита_наплыва']
    for i,sec in enumerate(protected.decompose()):
        name=f'защита_сердец_ромб_{i}';cuts.append(name)
        lines.extend([f'{name} = extrude {geom.profile_args(sec)} height=14',f'{name} = translate [{name}] offset=[0,0,-8]'])
    # Clearance includes the entire original through-opening's widest rounded mouth.
    # This does not change the original hole; it prevents any new material inside it.
    scale=.9 if side else 1.
    lines.append(f'проход_наплыва = cylinder radius={2.94*scale:.6f} height=14 at=[0,{(-ear_y if side else ear_y)},-8] segments=128')
    cuts.append('проход_наплыва')
    lines.append('наплыв_ромб = difference [наплыв_ромб_сыр,'+','.join(cuts)+']')
    lines.extend(['корпус_до_ромб_наплыва = translate [корпус_клевера] offset=[0,0,0]',
                  'hide корпус_до_ромб_наплыва',
                  'корпус_клевера = union [корпус_клевера,наплыв_ромб]'])
    return '\n'.join(lines)+'\n'


def assembly_text(tag):
    src=(EX/f'clover_keychain_led_v33_{tag}.forma').read_text()
    o=load(src).scene.objects
    pos=src.index('крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]')
    return '''# V35: ромбовидный заполненный наплыв внутри канавки, кольцо ушка без переноса.
# Цилиндрическое основание V34 отсутствует. Канавка ромба не залита.
# Крышка клеймом вниз в _parts. Печать без поддержек и прочность НЕ гарантированы.
'''+src[:pos]+gusset_block(tag=='side',o)+src[pos:]


def main():
    for tag in ['center','side']:
        assembly=assembly_text(tag)
        (EX/f'clover_keychain_led_v35_{tag}.forma').write_text(assembly)
        old=(EX/f'clover_keychain_led_v33_{tag}_parts.forma').read_text()
        marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
        text=assembly+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v35_{tag}_parts.forma';p.write_text(text)
        r=load(text);parts=r.visible_solids()
        p.with_suffix('.3mf').write_bytes(v33.exp.v20.make_3mf(parts,{o.name:f'V35_{tag}_{o.name}' for o in parts},
            f'V35 {tag} filled diamond-root ear gusset',
            'Filled diamond-root tapered gusset, original ear location/size and diamond engraving preserved. '
            'No cylindrical collar, no sacrificial support. Lid stamp down. '
            'Far ear overhang still needs slicer/print validation. No strength guarantee or G-code.'))
        o=r.scene.objects
        # Exact small trial of the root and original ring, in the actual bed orientation.
        placed=o['на_столе_body_face_on_bed'].manifold
        raw=o['корпус_клевера'].manifold.rotate([180,0,0])
        shift=np.asarray(placed.bounding_box())[:3]-np.asarray(raw.bounding_box())[:3]
        ear=o['кольцо_ушка'].manifold.rotate([180,0,0]).translate(shift)
        bb=np.asarray(ear.bounding_box()).reshape(2,3)
        lo,hi=bb[0,:2].copy()-[5,1],bb[1,:2].copy()+[5,1]
        if tag=='center':hi[1]+=6
        else:lo[1]-=6
        dims=hi-lo;mid=(hi+lo)/2;delta=[4-lo[0],4-lo[1]]
        coupon=text+'\n# Проба ромбовидного основания, НЕ отрывной поддержки.\n'
        for obj in parts:coupon+=f'hide {obj.name}\n'
        coupon+=f'окно_пробы = box size=[{dims[0]:.6f},{dims[1]:.6f},13] at=[{mid[0]:.6f},{mid[1]:.6f},0]\n'
        coupon+='проба_ромб_наплыва = intersect [на_столе_body_face_on_bed,окно_пробы]\n'
        coupon+=f'проба_ромб_наплыва = translate [проба_ромб_наплыва] offset=[{delta[0]:.6f},{delta[1]:.6f},0]\n'
        cp=EX/f'clover_keychain_led_v35_{tag}_ear_test.forma';cp.write_text(coupon)
        c=load(coupon)
        cp.with_suffix('.3mf').write_bytes(v33.exp.v20.make_3mf(c.visible_solids(),
            {obj.name:f'V35_{tag}_DIAMOND_GUSSET_TRIAL' for obj in c.visible_solids()},
            f'V35 {tag} diamond-root gusset trial',
            'Exact cropped body with original ear and filled diamond-root gusset. '
            'Nothing is torn away. Unsupported-print quality and strength untested.'))
        print(tag,'added', (o['корпус_клевера'].manifold-o['корпус_до_ромб_наплыва'].manifold).volume(),
              'body components',len(o['корпус_клевера'].manifold.decompose()),
              'groove clash',(o['наплыв_ромб'].manifold^o['ромб_ушка_маска'].manifold).volume(),flush=True)
        for n in HEARTS+['крышка_клевера']:
            print(n,(o['наплыв_ромб'].manifold^o[n].manifold).volume(),flush=True)

if __name__=='__main__':main()
