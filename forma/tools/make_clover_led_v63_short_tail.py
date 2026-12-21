#!/usr/bin/env python3
"""Small rounded upper-platform extension, with a printable tapered underside."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v62_top_ramp as v62
m=v62.m;EX=v62.EX;load=v62.load;geom=v62.geom;v52=v62.v52

def prepare(tag):
    text=(EX/f'clover_keychain_led_v62_{tag}.forma').read_text()
    # Sample the unchanged upper capsule, not the wider middle retention lip.
    o=load(text).scene.objects
    section=o['юбка_внутренняя'].manifold.slice(-5.3001)
    points=section.to_polygons()[0]
    sections=[]
    for dx in [0,-1.0]:
        sections.append('['+','.join(f'[{float(x)+dx:.8f},{float(y):.8f}]' for x,y in points)+']')
    block='хвост_наплыв_v63 = loft sections=['+','.join(sections)+'] positions=[-6.35,-5.30] axis=z\n'
    block+='хвост_ход_v63 = translate [хвост_наплыв_v63] offset=[drive_pos,0,0]\n'
    block+='ползунок = union [ползунок,хвост_ход_v63]\n'
    anchor='ползунок = translate [ползунок] offset=[0,0,-explode]'
    assert anchor in text
    return '# V63: 1mm left extension, 1.05mm rise, rounded underside ramp; partial closure only.\n'+text.replace(anchor,block+anchor)

def main():
    for tag in ['center','side']:
        text=prepare(tag);(EX/f'clover_keychain_led_v63_{tag}.forma').write_text(text)
        marker=v62.v61.v60.v59.v58.v55.MARKER
        plate=text+'\n'+marker+(EX/f'clover_keychain_led_v62_{tag}_parts.forma').read_text().split(marker,1)[1]
        p=EX/f'clover_keychain_led_v63_{tag}_parts.forma';p.write_text(plate)
        parts=load(plate).visible_solids();assert len(parts)==9
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,{o.name:f'V63_{tag}_{o.name}' for o in parts},f'V63 {tag}: short tapered platform tail','1mm left extension with 1.05mm rise. Partial closure only. Body/lid unchanged. PETG strength and real switch fit untested; remove body supports.'))
        print(tag,'exported',flush=True)
if __name__=='__main__':main()
