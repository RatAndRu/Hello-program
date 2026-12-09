#!/usr/bin/env python3
"""PETG ear-support trial for the unchanged V30 geometry, 0.4 nozzle / 0.2 layer."""
from pathlib import Path
import io, math, sys, zipfile
from xml.etree import ElementTree as ET
import numpy as np
import manifold3d as m
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from forma.run import build
import make_clover_led_v25_vine as geom
import export_clover_led_v20_parts as exporter
EX=ROOT/'examples'
LAYER,GAP,XY_GAP=.2,.4,.4
BODY='на_столе_body_face_on_bed'
SUPPORT='опора_ушка_PETG'
CORE='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'


def load(text):
    r=build(text,base_dir=str(EX),analyze_model=False)
    if not r.ok:raise RuntimeError(r.error)
    return r


def grouped_3mf(objects, pair, title):
    """Keep body and sacrificial support as two meshes in ONE positioned build item."""
    labels={o.name:o.name for o in objects}
    raw=exporter.make_3mf(objects,labels,title,
        'PETG TRIAL, 0.4 nozzle / 0.20 layer. Geometric sacrificial ear support included. '
        'Body and support grouped to preserve relative position; do not split to objects, '
        'auto-place or generate duplicate ear support. Not a slicer profile or G-code. '
        'Adhesion, removal force and surface quality untested.')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files={n:z.read(n) for n in z.namelist()}
    model=ET.fromstring(files['3D/3dmodel.model'])
    q=lambda n:f'{{{CORE}}}{n}'
    res=model.find(q('resources'));out=model.find(q('build'))
    nodes={n.get('name'):n for n in res.findall(q('object'))}
    ids=[nodes[n].get('id') for n in pair]
    new_id=str(max(int(n.get('id')) for n in res if n.get('id'))+1)
    group=ET.SubElement(res,q('object'),{'id':new_id,'type':'model','name':'BODY_WITH_BREAKAWAY_EAR_SUPPORT_KEEP_TOGETHER'})
    comp=ET.SubElement(group,q('components'))
    for oid in ids:ET.SubElement(comp,q('component'),{'objectid':oid})
    for n in list(out):
        if n.get('objectid') in ids:out.remove(n)
    ET.SubElement(out,q('item'),{'objectid':new_id})
    files['3D/3dmodel.model']=ET.tostring(model,encoding='utf-8',xml_declaration=True)
    target=io.BytesIO()
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in files.items():
            info=zipfile.ZipInfo(name,(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data)
    return target.getvalue()


def support_geometry(objects,side):
    body=objects[BODY].manifold
    original=objects['корпус_клевера'].manifold.rotate([180,0,0])
    shift=np.asarray(body.bounding_box())[:3]-np.asarray(original.bounding_box())[:3]
    ear=objects['кольцо_ушка'].manifold.rotate([180,0,0]).translate(shift)
    bb=np.asarray(ear.bounding_box()).reshape(2,3)
    cx,cy=bb[:,:2].mean(axis=0)
    underside=float(bb[0,2])
    height=math.floor((underside-GAP+1e-7)/LAYER)*LAYER
    # Protect all sampled body contours below support height; final 3D intersection is tested.
    sections=[body.slice(float(z)) for z in np.arange(.01,height+.011,.1)]
    forbidden=m.CrossSection.batch_boolean(sections,m.OpType.Add).offset(XY_GAP,quality=64)
    scale=.9 if side else 1.
    circle=lambda r:m.CrossSection.circle(r*scale,quality=96).translate([cx,cy])
    foot=(circle(5.6)-circle(2.65))-forbidden
    rail=(circle(4.05)-circle(3.4))-forbidden
    ribs=[]
    for angle in range(0,360,45):
        rib=m.CrossSection.square([1.65*scale,.48],center=True).translate([3.725*scale,0]).rotate(angle).translate([cx,cy])
        ribs.append(rib)
    ribs=m.CrossSection.batch_boolean(ribs,m.OpType.Add)-forbidden
    walls=(rail+ribs)^foot
    # Low wide ring foot, open center, narrow continuous ring/web contact above it.
    support=foot.extrude(.4)+walls.extrude(height-.4).translate([0,0,.4])
    return support,foot,walls,ear,{'center':[float(cx),float(cy)],'top':height,'underside':underside,'gap':underside-height,'volume':support.volume()}


def support_block(foot,walls,height):
    lines=['\n# PETG: жертвенная опора ушка, слой 0.20 мм, сопло 0.4 мм.',
           '# Не объединять с ушком булевым union и не опускать ушко отдельно на стол.']
    names=[]
    for kind,section,z,h in [('основание',foot,0,.4),('стенки',walls,.4,height-.4)]:
        for i,component in enumerate(section.decompose()):
            name=f'опора_{kind}_{i}'
            lines.append(f'{name} = extrude {geom.profile_args(component)} height={h:.6f}')
            lines.append(f'{name} = translate [{name}] offset=[0,0,{z:.6f}]')
            names.append(name)
    lines.append(f'{SUPPORT} = union ['+','.join(names)+']')
    lines.append(f'color {SUPPORT} #dc9340 rough=0.7')
    return '\n'.join(lines)+'\n'


def main():
    for tag in ['center','side']:
        source=(EX/f'clover_keychain_led_v30_{tag}_parts.forma').read_text()
        old=load(source).scene.objects
        support,foot,walls,ear,report=support_geometry(old,tag=='side')
        top=report['top']
        header=f'''# V31 {tag.upper()}: неизменная раскладка V30 + пробная опора ушка PETG.
# Сопло 0.4, слой 0.20, верх опоры Z={top:.2f}, геометрический зазор {report['gap']:.2f} мм.
# 9 деталей изделия + 1 жертвенная опора. Поддержки остальных зон не рассчитаны.
'''
        text=header+source+support_block(foot,walls,top)
        path=EX/f'clover_keychain_led_v31_{tag}_parts.forma'
        path.write_text(text)
        r=load(text);visible=r.visible_solids()
        (EX/f'clover_keychain_led_v31_{tag}_parts.3mf').write_bytes(grouped_3mf(visible,[BODY,SUPPORT],f'V31 {tag} PETG ear support trial'))
        # Crop the exact body and support in the SAME orientation and height above bed.
        bb=np.asarray(ear.bounding_box()).reshape(2,3)
        lo,hi=bb[0,:2].copy()-[2,1],bb[1,:2].copy()+[2,1]
        if tag=='center':hi[1]+=5
        else:lo[1]-=5
        dims=hi-lo;mid=(hi+lo)/2
        coupon=text+'\n# Проба: настоящий фрагмент V30, не упрощённое ушко.\n'
        for obj in visible:coupon+=f'hide {obj.name}\n'
        coupon+=f'проба_окно = box size=[{dims[0]:.6f},{dims[1]:.6f},13] at=[{mid[0]:.6f},{mid[1]:.6f},0]\n'
        coupon+=f'проба_корпус = intersect [{BODY},проба_окно]\n'
        delta=[4-lo[0],4-lo[1]]
        coupon+=f'проба_корпус = translate [проба_корпус] offset=[{delta[0]:.6f},{delta[1]:.6f},0]\n'
        coupon+=f'проба_опора = translate [{SUPPORT}] offset=[{delta[0]:.6f},{delta[1]:.6f},0]\n'
        coupon_path=EX/f'clover_keychain_led_v31_{tag}_ear_test.forma'
        coupon_path.write_text(coupon)
        c=load(coupon)
        (EX/f'clover_keychain_led_v31_{tag}_ear_test.3mf').write_bytes(grouped_3mf(c.visible_solids(),['проба_корпус','проба_опора'],f'V31 {tag} ear coupon PETG 0.20'))
        print(tag,report,'support components',len(support.decompose()),'body/support intersection',(support^old[BODY].manifold).volume(),'coupon',[(o.name,len(o.manifold.decompose())) for o in c.visible_solids()],flush=True)

if __name__=='__main__':main()
