#!/usr/bin/env python3
"""Long fork gussets rooted directly in the wide external handle platform."""
from pathlib import Path
import sys,re,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v59_ramped_fork as v59
m=v59.m;EX=v59.EX;load=v59.load;geom=v59.v58.geom;v52=v59.v52


def ramp(name,left,clearance=0.):
    sections=[];positions=[]
    # Fix the middle station below the case's rear wall. Raising the optional
    # tooth height must not push the gusset backwards into that wall.
    levels=[(2.2,13.5,17.3,'-8.20'),(1.84,13.62,16.20,'-5.05'),
            (1.6,13.7,15.3,'-5.1+fork_free_height')]
    for width,front,back,z in levels:
        r=.10
        x0,x1=(-width-clearance,clearance) if left else (-clearance,width+clearance)
        y0,y1=front-clearance,back+clearance
        points=[(x0+r,y0),(x1-r,y0),(x1,y0+r),(x1,y1-r),(x1-r,y1),(x0+r,y1),(x0,y1-r),(x0,y0+r)]
        inner='fork_left+0.8' if left else 'fork_right-0.8'
        sections.append('['+','.join(f'[{inner}{x:+.9f},{y:.9f}]' for x,y in points)+']')
        positions.append(z)
    return f'{name} = loft sections=['+','.join(sections)+'] positions=['+','.join(positions)+'] axis=z'


def prepare(tag):
    text=(EX/f'clover_keychain_led_v59_{tag}.forma').read_text()
    for name,left in [('вилка_ствол_л',True),('вилка_ствол_п',False)]:
        text,n=re.subn(r'^'+name+r' = loft .*$',lambda _:ramp(name,left),text,flags=re.M)
        assert n==1,(name,n)
    # Keep V56's handle trimming, but do NOT let its old waist mask notch the
    # new structural gussets. The matching lid relief below clears them instead.
    trim='ползунок = intersect [ползунок,подточка_маска_v56]'
    assert trim in text
    text=text.replace(trim,trim+'\nусиление_вилки_ход_v60 = translate [вилка] offset=[drive_pos,0,0]\nползунок = union [ползунок,усиление_вилки_ход_v60]')
    # Matching lid relief for the long ramps, swept over the existing full stroke.
    objects=load(text).scene.objects
    outline=objects['дорожка'].manifold.project()
    block=ramp('проход_скат_л_v60',True,.15)+'\n'+ramp('проход_скат_п_v60',False,.15)+'\n'
    block+='проход_скаты_v60 = union [проход_скат_л_v60,проход_скат_п_v60]\n'
    block+='проход_скаты_лев_v60 = translate [проход_скаты_v60] offset=[-half_ход_ползунка-.15,0,0]\n'
    block+='проход_скаты_прав_v60 = translate [проход_скаты_v60] offset=[half_ход_ползунка+.15,0,0]\n'
    block+='проход_скаты_ход_v60 = hull objects=[проход_скаты_лев_v60,проход_скаты_прав_v60]\n'
    block+=f'граница_прохода_v60 = extrude {geom.profile_args(outline)} height=2.0\n'
    block+='граница_прохода_v60 = translate [граница_прохода_v60] offset=[0,0,-7.9]\n'
    block+='проход_скатов_v60 = intersect [проход_скаты_ход_v60,граница_прохода_v60]\n'
    block+='крышка_клевера = difference [крышка_клевера,проход_скатов_v60]\n'
    marker='крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]'
    assert marker in text;text=text.replace(marker,block+marker)
    return '# V60: long fork ramps from tips to external handle at Z-8.20, with matching swept lid relief.\n'+text


def main():
    Path('.arena').mkdir(exist_ok=True)
    marker=v59.v58.v55.MARKER
    for tag in ['center','side']:
        text=prepare(tag);(EX/f'clover_keychain_led_v60_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v59_{tag}_parts.forma').read_text()
        plate=text+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v60_{tag}_parts.forma';p.write_text(plate)
        r=load(plate);parts=r.visible_solids();assert len(parts)==9
        for obj in parts:assert len(obj.manifold.decompose())==1,(tag,obj.name)
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V60_{tag}_{x.name}' for x in parts},f'V60 {tag}: full-length fork ramps anchored in handle',
            'Long solid ramps rooted in external handle atZ-8.20, not on a narrow stalk. Free tooth height2.15mm retained. '
            'Lid opening locally relieved over full travel, within old recess footprint. 20 body supports unchanged;REMOVE before assembly. '
            'Actual lever engagement, PETG strength and snap fit untested.'))
        print(tag,'exported',len(parts),'parts',flush=True)
if __name__=='__main__':main()
