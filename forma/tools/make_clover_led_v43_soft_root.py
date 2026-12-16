#!/usr/bin/env python3
"""V43: smaller rounded drop-shaped ear and a curved diamond-to-tip transition."""
from pathlib import Path
import sys,math,re
import numpy as np
import manifold3d as m
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v33_no_support as v33
import make_clover_led_v25_vine as geom
import make_clover_led_v27_thin as v27
EX=ROOT/'examples'
HEARTS=['лист_'+n for n in ['верх','право','низ','лево']]


def fmt(v):
    if isinstance(v,(list,tuple,np.ndarray)):return '['+','.join(fmt(x) for x in v)+']'
    return f'{float(v):.8f}'


def ear_outline():
    paths=[geom.cubic((0,-5),(2.5,-5),(4.45,-2.5),(4.45,.3),64),
           geom.cubic((4.45,.3),(4.45,2.9),(2.3,4.6),(0,4.6),64),
           geom.cubic((0,4.6),(-2.3,4.6),(-4.45,2.9),(-4.45,.3),64),
           geom.cubic((-4.45,.3),(-4.45,-2.5),(-2.5,-5),(0,-5),64)]
    pts=paths[0]
    for p in paths[1:]:pts+=p[1:]
    return m.CrossSection([pts[:-1]]).scale([3.85/4.45,.84])


def resample(section,n=128):
    p=np.asarray(section.to_polygons()[0]);p=np.roll(p,-int(np.argmin(p[:,1])),axis=0)
    closed=np.vstack([p,p[0]]);d=np.linalg.norm(np.diff(closed,axis=0),axis=1)
    length=np.concatenate([[0],np.cumsum(d)]);t=np.linspace(0,length[-1],n,endpoint=False)
    return np.column_stack([np.interp(t,length,closed[:,0]),np.interp(t,length,closed[:,1])]).tolist()


def ring_definition():
    outer=ear_outline();rounding=.32
    slices=[]
    for theta in np.linspace(0,math.pi/2,7):
        height=rounding*(1-math.cos(theta));inset=rounding*(1-math.sin(theta))
        slices.append((height,inset))
    slices+= [(3.2-z,d) for z,d in reversed(slices)]
    slices.sort()
    positions=[-5.95+z for z,_ in slices]
    outer_sections=[resample(outer.offset(-d,quality=96)) for _,d in slices]
    inner_sections=[geom.ellipse(1.75+d,1.75+d) for _,d in slices]
    return '\n'.join([
        f'кольцо_наруж_плав = loft sections={fmt(outer_sections)} positions={fmt(positions)} axis=z',
        f'кольцо_проход_плав = loft sections={fmt(inner_sections)} positions={fmt(positions)} axis=z',
        'кольцо_ушка_мест = difference [кольцо_наруж_плав,кольцо_проход_плав]'])


def taper_definition(side):
    mid=-1.9 if side else -1.8;scale=.9 if side else 1.;cy=22.7
    tip=cy+3.864*scale
    positions=np.unique(np.concatenate([np.linspace(15,tip+.02,101),[20.2,tip]]))
    sections=[]
    for y in positions:
        t=max(0,min(1,(y-20.2)/(tip-20.2)))
        # One continuously narrowing silhouette, also used to trim original bore lips.
        h=.40+4.40*(max(0,1-t))**1.15
        sections.append([[-30,-h],[30,-h],[30,h],[-30,h]])
    out=f'огибающая_сужения = loft sections={fmt(sections)} positions={fmt(positions)} axis=z'
    out+='\nогибающая_сужения = rotate [огибающая_сужения] angle=-90 axis=x'
    out+=f'\nогибающая_сужения = translate [огибающая_сужения] offset=[0,0,{mid}]'
    if side:out+='\nогибающая_сужения = rotate [огибающая_сужения] angle=180 axis=z'
    return out


def prepare_source(tag):
    src=(EX/f'clover_keychain_led_v33_{tag}.forma').read_text()
    old=re.search(r'^кольцо_ушка_мест = lathe .+$',src,re.M)
    if old is None:raise ValueError('Missing segment ear definition')
    src=src.replace(old.group(),ring_definition(),1)
    if tag=='side':
        anchor='кольцо_ушка_масштаб = scale [кольцо_ушка_мест] factor=[0.90,0.90,1]'
        src=src.replace(anchor,anchor+'\nкольцо_ушка_масштаб = rotate [кольцо_ушка_масштаб] angle=180 axis=z',1)
    src=src.replace('offset=[0,25,2.55]','offset=[0,22.7,2.55]').replace('offset=[0,-23.5,2.45]','offset=[0,-22.7,2.45]')
    anchor=re.search(r'^мостик_ушка = box .+$',src,re.M)
    clip=(f'сегмент_внутри_корпуса = extrude {geom.profile_args(v27.outline())} height=14\n'
          'сегмент_внутри_корпуса = translate [сегмент_внутри_корпуса] offset=[0,0,-8]\n'
          'кольцо_ушка = difference [кольцо_ушка,сегмент_внутри_корпуса]\n'
          'мостик_ушка = translate [кольцо_ушка] offset=[0,0,0]')
    src=src.replace(anchor.group(),clip,1)
    anchor='мостик_ушка = translate [кольцо_ушка] offset=[0,0,0]'
    envelope=taper_definition(tag=='side')
    src=src.replace(anchor,envelope+'\nкольцо_ушка = intersect [кольцо_ушка,огибающая_сужения]\n'+anchor,1)
    return src


def vertical_extent(polygon,x):
    hits=[]
    for p,q in zip(polygon,np.roll(polygon,-1,axis=0)):
        if abs(q[0]-p[0])<1e-12:continue
        t=(x-p[0])/(q[0]-p[0])
        if 0<=t<=1:hits.append(float(p[1]+t*(q[1]-p[1])))
    return min(hits),max(hits)


def gusset_block(side,objects):
    mid=-1.9 if side else -1.8;cy=22.7 if side else 22.7;scale=.9 if side else 1.
    inner=m.CrossSection([[(-7.8,0),(0,-4.8),(7.8,0),(0,4.8)]]).offset(-.23)
    # Round the corners INSIDE the accepted diamond, never over its engraving.
    inner=inner.offset(-.45,quality=48).offset(.45,quality=48)
    poly=np.asarray(inner.to_polygons()[0]);a=np.max(np.abs(poly[:,0]))
    outline=np.asarray(v27.outline().to_polygons()[0])
    positions=np.linspace(-a+.008,a-.008,97)
    sections=[]
    for x in positions:
        low,high=vertical_extent(poly,float(x));span=high-low
        _,skin=vertical_extent(outline,float(x))
        w=max(0,1-(x/a)**2)
        height=(cy+3.864*scale-skin)*w**.72
        peak=.5
        section=[[skin-.20,mid+low]]
        for t in np.linspace(0,1,49):
            if t<=peak:u=.5*t/peak
            else:u=.5+.5*(t-peak)/(1-peak)
            bump=1-(1-math.sin(math.pi*u)**2)**3
            section.append([skin-.2+(height+.2)*bump,mid+low+span*t])
        section.append([skin-.2,mid+high])
        # Remove repeated endpoint vertices to avoid degenerate cap triangles.
        section=section[1:-1]
        sections.append(section)
    protected=m.CrossSection.batch_boolean([objects[n].manifold.project() for n in HEARTS],m.OpType.Add).offset(.15,quality=48)
    lines=['\n# V43: криволинейный переход от внутреннего ромба до дальнего края каплевидного ушка.',
           f'наплыв_плавный_сыр = loft sections={fmt(sections)} positions={fmt(positions)} axis=x']
    if side:lines.append('наплыв_плавный_сыр = rotate [наплыв_плавный_сыр] angle=180 axis=z')
    lines.extend([f'защита_внутренностей_плав = extrude {geom.profile_args(v27.outline().offset(-.2))} height=14',
                  'защита_внутренностей_плав = translate [защита_внутренностей_плав] offset=[0,0,-8]'])
    cuts=['защита_внутренностей_плав']
    for i,section in enumerate(protected.decompose()):
        name=f'защита_сердец_плав_{i}';cuts.append(name)
        lines.extend([f'{name} = extrude {geom.profile_args(section)} height=14',f'{name} = translate [{name}] offset=[0,0,-8]'])
    lines.extend([f'проход_плавного_наплыва = extrude {geom.profile_args(m.CrossSection.circle(1.75*scale,128))} height=14',
                  f'проход_плавного_наплыва = translate [проход_плавного_наплыва] offset=[0,{(-cy if side else cy)},-8]'])
    cuts.append('проход_плавного_наплыва')
    # Beyond the bore center, match the NEW drop outline all the way to its rounded end.
    outer=ear_outline().offset(-.03,quality=96).scale([scale,scale])
    if side:outer=outer.rotate(180)
    outer=outer.translate([0,-cy if side else cy])
    lines.extend([f'контур_хвоста_ушка = extrude {geom.profile_args(outer)} height=14',
                  'контур_хвоста_ушка = translate [контур_хвоста_ушка] offset=[0,0,-8]',
                  f'дальняя_полуплоскость = box size=[40,20,14] at=[0,{(-cy-10 if side else cy+10)},-8]',
                  'лишнее_за_краем_ушка = difference [дальняя_полуплоскость,контур_хвоста_ушка]'])
    lines.append('hide лишнее_за_краем_ушка')
    # V43: no inward clipping of the side transitions against the ring.
    lines.append('наплыв_плавный = difference [наплыв_плавный_сыр,'+','.join(cuts)+']')
    lines.append('наплыв_плавный = intersect [наплыв_плавный,огибающая_сужения]')
    lines.extend(['корпус_до_плавного_наплыва = translate [корпус_клевера] offset=[0,0,0]',
                  'hide корпус_до_плавного_наплыва',
                  'корпус_клевера = union [корпус_клевера,наплыв_плавный]'])
    z=-3.5 if side else -3.4
    lines.extend([f'отверстие_сегмента = extrude {geom.profile_args(m.CrossSection.circle(1.75*scale,128))} height=14',
                  f'отверстие_сегмента = translate [отверстие_сегмента] offset=[0,{(-cy if side else cy)},-8]',
                  'корпус_клевера = difference [корпус_клевера,отверстие_сегмента]'])
    lines.extend([
        f'зона_полной_подрезки = box size=[20,9,16] at=[0,{(-24 if side else 24)},-8]',
        'срез_по_общему_силуэту = difference [зона_полной_подрезки,огибающая_сужения]',
        f'защита_основного_корпуса = extrude {geom.profile_args(v27.outline().offset(1.95))} height=16',
        'защита_основного_корпуса = translate [защита_основного_корпуса] offset=[0,0,-8]',
        f'кромка_для_подрезки = extrude {geom.profile_args(m.CrossSection.circle(2.18*scale,128))} height=16',
        f'кромка_для_подрезки = translate [кромка_для_подрезки] offset=[0,{(-cy if side else cy)},-8]',
        f'область_мягкого_корня = extrude {geom.profile_args(inner)} height=15',
        'область_мягкого_корня = rotate [область_мягкого_корня] angle=90 axis=x',
        f'область_мягкого_корня = translate [область_мягкого_корня] offset=[0,30,{mid}]',
        *(['область_мягкого_корня = rotate [область_мягкого_корня] angle=180 axis=z'] if side else []),
        'защита_основного_корпуса = difference [защита_основного_корпуса,кромка_для_подрезки,область_мягкого_корня]',
        'срез_по_общему_силуэту = difference [срез_по_общему_силуэту,защита_основного_корпуса,защита_внутренностей_плав,ромб_ушка_маска]',
        'корпус_до_полной_подрезки = translate [корпус_клевера] offset=[0,0,0]',
        'hide корпус_до_полной_подрезки',
        'корпус_клевера = difference [корпус_клевера,срез_по_общему_силуэту]'])
    return '\n'.join(lines)+'\n'


def assembly_text(tag):
    src=prepare_source(tag);objects=v33.load(src).scene.objects
    marker='крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]'
    pos=src.index(marker)
    return '''# V43: общая подрезка ушка, наплыва и исходных кромок отверстия по единому силуэту.
# Толщина сужается от основания к кончику; 45 градусов на всём переходе не заявляются.
# Канавка и внутренности защищены. Крышка клеймом к столу. PETG физически не испытан.
'''+src[:pos]+gusset_block(tag=='side',objects)+src[pos:]


def main():
    for tag in ['center','side']:
        assembly=assembly_text(tag)
        (EX/f'clover_keychain_led_v43_{tag}.forma').write_text(assembly)
        old=(EX/f'clover_keychain_led_v33_{tag}_parts.forma').read_text()
        marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
        text=assembly+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v43_{tag}_parts.forma';p.write_text(text)
        r=v33.load(text);parts=r.visible_solids()
        p.with_suffix('.3mf').write_bytes(v33.exp.v20.make_3mf(parts,{o.name:f'V43_{tag}_{o.name}' for o in parts},
            f'V43 {tag} rounded flow ear',
            'Smaller rounded drop-shaped ear, curved diamond-to-tip permanent gusset. '
            'Smaller bore and outer size, shifted toward case, closed hole completed by case, no sacrificial support. Lid stamp down. '
            'Full original ear and bore lips trimmed to shared narrowing envelope; no 45-degree or support-free certification. No strength or surface-quality certification. No print profile or G-code.'))
        o=r.scene.objects
        # Exact small trial of the root and original ring, in the actual bed orientation.
        placed=o['на_столе_body_face_on_bed'].manifold
        raw=o['корпус_клевера'].manifold.rotate([180,0,0])
        shift=np.asarray(placed.bounding_box())[:3]-np.asarray(raw.bounding_box())[:3]
        ear=o['кольцо_ушка'].manifold.rotate([180,0,0]).translate(shift)
        bb=np.asarray(ear.bounding_box()).reshape(2,3)
        margin=5 if tag=='center' else 8
        lo,hi=bb[0,:2].copy()-[margin,1],bb[1,:2].copy()+[margin,1]
        if tag=='center':hi[1]+=6
        else:lo[1]-=10
        dims=hi-lo;mid=(hi+lo)/2;delta=[4-lo[0],4-lo[1]]
        coupon=text+'\n# Проба ромбовидного основания, НЕ отрывной поддержки.\n'
        for obj in parts:coupon+=f'hide {obj.name}\n'
        coupon+=f'окно_пробы = box size=[{dims[0]:.6f},{dims[1]:.6f},13] at=[{mid[0]:.6f},{mid[1]:.6f},0]\n'
        coupon+='проба_ромб_наплыва = intersect [на_столе_body_face_on_bed,окно_пробы]\n'
        coupon+=f'проба_ромб_наплыва = translate [проба_ромб_наплыва] offset=[{delta[0]:.6f},{delta[1]:.6f},0]\n'
        cp=EX/f'clover_keychain_led_v43_{tag}_ear_test.forma';cp.write_text(coupon)
        c=v33.load(coupon)
        cp.with_suffix('.3mf').write_bytes(v33.exp.v20.make_3mf(c.visible_solids(),
            {obj.name:f'V43_{tag}_DIAMOND_GUSSET_TRIAL' for obj in c.visible_solids()},
            f'V43 {tag} diamond-root gusset trial',
            'Exact cropped body with segment ear and filled diamond-root gusset. '
            'Nothing is torn away. Unsupported-print quality and strength untested.'))
        print(tag,'body components',len(o['корпус_клевера'].manifold.decompose()),
              'ring bbox',o['кольцо_ушка'].manifold.bounding_box(),
              'groove overlap',(o['наплыв_плавный'].manifold^o['ромб_ушка_маска'].manifold).volume(),flush=True)
        print('glb',len(r.glb()),flush=True)
        for n in HEARTS+['крышка_клевера']:
            print(n,(o['наплыв_плавный'].manifold^o[n].manifold).volume(),flush=True)

if __name__=='__main__':main()
