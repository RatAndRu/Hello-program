#!/usr/bin/env python3
"""V32 PETG breakaway trial: connected discrete tips, NOT an air-gap support."""
from pathlib import Path
import math,sys
import numpy as np
import manifold3d as m
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v31_ear_support as v31
from forma.run import build
EX=ROOT/'examples'
BODY=v31.BODY
SUPPORT='жертвенная_опора_пунктир'
FUSED='корпус_с_отрывной_опорой'
NECK=.48
PENETRATION=.02


def load(text):return v31.load(text)


def layout(objects,side):
    _,foot,_,ear,old=v31.support_geometry(objects,side)
    cx,cy=old['center'];underside=old['underside']
    neck_base=math.floor((underside-.2+1e-7)/.2)*.2
    taper_base=neck_base-.4
    radius=3.75*(.9 if side else 1)
    sites=[]
    for angle in range(0,360,45):
        a=math.radians(angle)
        x,y=cx+radius*math.cos(a),cy+radius*math.sin(a)
        base=m.CrossSection.square([.8,1.2],center=True).rotate(angle).translate([x,y])
        # Every post has its entire lower face on the foot, with no protrusion into case.
        if (base-foot).area()>1e-7:continue
        neck=m.CrossSection.square([NECK,NECK],center=True).rotate(angle).translate([x,y])
        # The exact ear has a planar underside at this radius; do not add dummy noncontact tips.
        hit=neck.extrude(.02).translate([0,0,underside])^ear
        if hit.volume()<NECK*NECK*.019:continue
        sites.append({'angle':angle,'x':x,'y':y,'base':base,'neck':neck})
    if len(sites)<3:raise ValueError('Insufficient supported contact points')
    return foot,ear,sites,{'underside':underside,'neck_base':neck_base,'taper_base':taper_base,'count':len(sites)}


def support_block(foot,sites,report):
    lines=['\n# V32: физически соединённые контактные зубцы, воздушного зазора НЕТ.',
           '# Ослабление геометрическое; лёгкий отрыв PETG не испытан.',
           f'опора_подошва = extrude {v31.geom.profile_args(foot)} height=0.4']
    names=['опора_подошва']
    for i,site in enumerate(sites):
        x,y,a=site['x'],site['y'],site['angle']
        # All tips are one-extrusion-width square necks; .02 mm overlap gives a robust CAD union.
        h=report['taper_base']-.4
        lines.extend([
            f'столб_{i}_сыр = box size=[0.8,1.2,{h:.6f}] at=[0,0,0.4]',
            f'столб_{i}_сыр = rotate [столб_{i}_сыр] angle={a} axis=z',
            f'столб_{i} = translate [столб_{i}_сыр] offset=[{x:.8f},{y:.8f},0]',
            f'скос_{i}_сыр = extrude profile=[[-0.4,-0.6],[0.4,-0.6],[0.4,0.6],[-0.4,0.6]] height=0.4 scale_top=[0.6,0.4]',
            f'скос_{i}_сыр = rotate [скос_{i}_сыр] angle={a} axis=z',
            f'скос_{i} = translate [скос_{i}_сыр] offset=[{x:.8f},{y:.8f},{report["taper_base"]:.6f}]',
            f'шейка_{i}_сыр = box size=[{NECK},{NECK},{report["underside"]+PENETRATION-report["neck_base"]:.6f}] at=[0,0,0]',
            f'шейка_{i}_сыр = rotate [шейка_{i}_сыр] angle={a} axis=z',
            f'шейка_{i} = translate [шейка_{i}_сыр] offset=[{x:.8f},{y:.8f},{report["neck_base"]:.6f}]'])
        names.extend([f'столб_{i}',f'скос_{i}',f'шейка_{i}'])
    lines.extend([f'{SUPPORT} = union ['+','.join(names)+']',
                  f'hide {BODY}',f'{FUSED} = union [{BODY},{SUPPORT}]',
                  f'color {FUSED} #66ad92 rough=0.6'])
    return '\n'.join(lines)+'\n'


def write_3mf(path,objects,title):
    path.write_bytes(v31.exporter.make_3mf(objects,{o.name:o.name for o in objects},title,
        'PETG BREAKAWAY TRIAL, nozzle 0.4, layer 0.20. No vertical contact gap. '
        'Body is boolean fused to sacrificial support at discrete 0.48x0.48 mm necks. '
        'No guaranteed release plane, force or surface quality. Print coupon first. '
        'No printer profile, G-code or complete overhang analysis.'))


def main():
    for tag in ['center','side']:
        src=(EX/f'clover_keychain_led_v30_{tag}_parts.forma').read_text()
        old=load(src).scene.objects
        foot,ear,sites,report=layout(old,tag=='side')
        header=f'''# V32 {tag.upper()}: PETG / сопло0.4 / слой0.20, пробная опора с отрывными зубцами.
# Воздушного зазора нет. {len(sites)} контактов 0.48 x 0.48 мм, ослабленный шов у ушка.
# Само изделие V30 без изменений; опора физически объединена с корпусом для печати.
'''
        text=header+src+support_block(foot,sites,report)
        path=EX/f'clover_keychain_led_v32_{tag}_parts.forma';path.write_text(text)
        r=load(text)
        write_3mf(path.with_suffix('.3mf'),r.visible_solids(),f'V32 {tag} CONNECTED BREAKAWAY EAR TRIAL')
        bb=np.asarray(ear.bounding_box()).reshape(2,3)
        lo,hi=bb[0,:2].copy()-[2,1],bb[1,:2].copy()+[2,1]
        if tag=='center':hi[1]+=5
        else:lo[1]-=5
        dims=hi-lo;mid=(hi+lo)/2;delta=[4-lo[0],4-lo[1]]
        coupon=text+'\n# Проба физического отрыва, точный фрагмент корпуса и тот же шов.\n'
        for obj in r.visible_solids():coupon+=f'hide {obj.name}\n'
        coupon+=f'проба_окно = box size=[{dims[0]:.6f},{dims[1]:.6f},13] at=[{mid[0]:.6f},{mid[1]:.6f},0]\n'
        coupon+=f'проба_со_швом = intersect [{FUSED},проба_окно]\n'
        coupon+=f'проба_со_швом = translate [проба_со_швом] offset=[{delta[0]:.6f},{delta[1]:.6f},0]\n'
        cp=EX/f'clover_keychain_led_v32_{tag}_ear_test.forma';cp.write_text(coupon)
        c=load(coupon)
        write_3mf(cp.with_suffix('.3mf'),c.visible_solids(),f'V32 {tag} PETG CONNECTED NECK COUPON')
        support=r.scene.objects[SUPPORT].manifold
        print(tag,report,'support mm3',support.volume(),'contact mm3',(support^old[BODY].manifold).volume(),
              'full components',len(r.scene.objects[FUSED].manifold.decompose()),
              'coupon components',len(c.visible_solids()[0].manifold.decompose()),flush=True)

if __name__=='__main__':main()
