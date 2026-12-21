#!/usr/bin/env python3
"""Upper buttress along the platform, following image-34."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v61_tidy_fork as v61
m=v61.m;EX=v61.EX;load=v61.load;geom=v61.geom;v52=v61.v52

def prepare(tag):
    text=(EX/f'clover_keychain_led_v61_{tag}.forma').read_text()
    sections=[]
    # The indicated tooth is the one facing the long free end of the platform.
    # Extend OUTWARD along X, never into the working gap on its positive side.
    for start,y0,y1 in [(-5.0,14.05,15.35),(-3.3,13.95,15.28),(-1.6,13.8,15.2)]:
        pts=[(start+.1,y0),(-.1,y0),(0,y0+.1),(0,y1-.1),(-.1,y1),(start+.1,y1),(start,y1-.1),(start,y0+.1)]
        sections.append('['+','.join(f'[fork_left+0.8{x:+.6f},{y:.6f}]' for x,y in pts)+']')
    block='скат_верхний_v62 = loft sections=['+','.join(sections)+'] positions=[-5.55,-4.45,-5.1+fork_free_height] axis=z\n'
    anchor='вилка = intersect [вилка,огибающая_вилки]'
    assert anchor in text
    text=text.replace(anchor,block+'вилка = union [вилка,скат_верхний_v62]\n'+anchor)
    return '# V62: upper ramp from tooth outward along the top platform.\n'+text

def main():
    for tag in ['center','side']:
        text=prepare(tag);(EX/f'clover_keychain_led_v62_{tag}.forma').write_text(text)
        marker=v61.v60.v59.v58.v55.MARKER
        plate=text+'\n'+marker+(EX/f'clover_keychain_led_v61_{tag}_parts.forma').read_text().split(marker,1)[1]
        p=EX/f'clover_keychain_led_v62_{tag}_parts.forma';p.write_text(plate)
        parts=load(plate).visible_solids();assert len(parts)==9
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,{o.name:f'V62_{tag}_{o.name}' for o in parts},f'V62 {tag}: upper platform ramp','Use matching V60+ lid. PETG strength and real switch fit untested; remove body supports.'))
        print(tag,'exported',flush=True)
if __name__=='__main__':main()
