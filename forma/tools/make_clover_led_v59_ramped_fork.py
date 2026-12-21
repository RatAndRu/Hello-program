#!/usr/bin/env python3
"""Shorten free fork teeth by half; replace posts with broad curved ramps."""
from pathlib import Path
import sys,re
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v58_perimeter_support as v58
m=v58.m;EX=v58.EX;load=v58.load;v52=v58.v52


def ramp(name,left):
    sections=[];positions=[]
    # Start on the EXISTING monolithic base, not on a wider floating shelf.
    # Lower shoulders expand diagonally into the broad root; upper ramps taper.
    levels=[(1.6,1.6,'-5.90'),(1.9,2.0,'-5.50')]
    for u in [0,.12,.28,.48,.70,.86,1.]:
        grow=(1-u)**2
        levels.append((1.6+.6*grow,1.6+.8*grow,f'-5.1+fork_free_height*{u:.9f}'))
    for width,depth,z in levels:
        r=.12
        x0,x1=(-width,0.) if left else (0.,width)
        y0,y1=14.5-depth/2,14.5+depth/2
        points=[(x0+r,y0),(x1-r,y0),(x1,y0+r),(x1,y1-r),(x1-r,y1),(x0+r,y1),(x0,y1-r),(x0,y0+r)]
        inner='fork_left+0.8' if left else 'fork_right-0.8'
        sections.append('['+','.join(f'[{inner}{x:+.9f},{y:.9f}]' for x,y in points)+']')
        positions.append(z)
    return f'{name} = loft sections=['+','.join(sections)+'] positions=['+','.join(positions)+'] axis=z'


def prepare(tag):
    text=(EX/f'clover_keychain_led_v58_{tag}.forma').read_text()
    anchor='fork_slot = derive switch_width + 0.4'
    text=text.replace(anchor,'param fork_free_height=2.15 min=1.0 max=4.30 step=0.05 label="Высота свободных зубцов вилки — примерить рычажок" unit="мм"\n'+anchor)
    for name,left in [('вилка_ствол_л',True),('вилка_ствол_п',False)]:
        text,n=re.subn(r'^'+name+r' = box .*$',lambda _:ramp(name,left),text,flags=re.M)
        assert n==1,(name,n)
    return '# V59: fork free height4.30->2.15mm; broad curved ramps instead of straight posts.\n# Working slot, Y center, base, skirts and all other parts unchanged. Actual lever height unknown.\n'+text


def main():
    Path('.arena').mkdir(exist_ok=True)
    for tag in ['center','side']:
        text=prepare(tag);(EX/f'clover_keychain_led_v59_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v58_{tag}_parts.forma').read_text()
        # No body/support changes: reuse the already standalone, verified layout.
        plate=text+'\n'+v58.v55.MARKER+old.split(v58.v55.MARKER,1)[1]
        p=EX/f'clover_keychain_led_v59_{tag}_parts.forma';p.write_text(plate)
        r=load(plate);parts=r.visible_solids();assert len(parts)==9
        for obj in parts:assert len(obj.manifold.decompose())==1,(tag,obj.name)
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V59_{tag}_{x.name}' for x in parts},f'V59 {tag}: short curved-ramp fork',
            'Only slider fork changed. Free tooth height4.30->2.15mm, topZ-2.95. Param fork_free_height adjustable1.0..4.30mm. '
            'Broad curved ramps outside working slot, clipped inside existing oval. All20 sacrificial supports retained;REMOVE before assembly. '
            'Real switch lever height is unknown: engagement requires physical measurement/fit. PETG strength not tested.'))
        print(tag,'exported',len(parts),'parts',flush=True)
if __name__=='__main__':main()
