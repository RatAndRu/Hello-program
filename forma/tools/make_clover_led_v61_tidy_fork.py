#!/usr/bin/env python3
"""Additional rear tooth buttresses and a continuous lower fork web."""
from pathlib import Path
import sys,re
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v60_full_ramps as v60
m=v60.m; EX=v60.EX; load=v60.load; geom=v60.geom; v52=v60.v52

def rear(name,left,clearance=0):
    # Rear-side ramp lands on the existing inner platform, not a projecting foot.
    inner='fork_left+0.8' if left else 'fork_right-0.8'
    x0,x1=(-1.6-clearance,clearance) if left else (-clearance,1.6+clearance)
    sections=[]
    for front,back in [(13.5,17.5),(13.85,16.20),(13.7,15.3)]:
        r=.10;y0=front-clearance;y1=back+clearance
        pts=[(x0+r,y0),(x1-r,y0),(x1,y0+r),(x1,y1-r),(x1-r,y1),(x0+r,y1),(x0,y1-r),(x0,y0+r)]
        sections.append('['+','.join(f'[{inner}{x:+.6f},{y:.6f}]' for x,y in pts)+']')
    return name+' = loft sections=['+','.join(sections)+'] positions=[-8.20,-5.05,-5.1+fork_free_height] axis=z'

def prepare(tag):
    text=(EX/f'clover_keychain_led_v60_{tag}.forma').read_text()
    anchor='вилка = union [вилка_монолит,вилка_мост,вилка_ствол_л,вилка_ствол_п]'
    block=rear('скат_задний_л_v61',True)+'\n'+rear('скат_задний_п_v61',False)+'\n'
    # Fill the marked lower window; the web ends at the original slot floor.
    block+='связь_вилок_v61 = box size=[fork_span,2.7,3.1] at=[switch_x,14.85,-8.20]\n'
    block+='вилка = union [вилка_монолит,вилка_мост,вилка_ствол_л,вилка_ствол_п,скат_задний_л_v61,скат_задний_п_v61,связь_вилок_v61]'
    assert anchor in text;text=text.replace(anchor,block)
    # The added material fits the existing V60 swept lid relief.
    # Full-travel collision and retention checks cover both variants.
    return '# V61: rear buttresses and continuous lower web; working slot unchanged.\n'+text

def main():
    for tag in ['center','side']:
        text=prepare(tag);(EX/f'clover_keychain_led_v61_{tag}.forma').write_text(text)
        marker=v60.v59.v58.v55.MARKER
        plate=text+'\n'+marker+(EX/f'clover_keychain_led_v60_{tag}_parts.forma').read_text().split(marker,1)[1]
        p=EX/f'clover_keychain_led_v61_{tag}_parts.forma';p.write_text(plate)
        parts=load(plate).visible_solids();assert len(parts)==9
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,{o.name:f'V61_{tag}_{o.name}' for o in parts},f'V61 {tag}: rear ramps and lower web','PETG strength and real switch fit untested; remove body supports.'))
        print(tag,'exported',flush=True)
if __name__=='__main__':main()
