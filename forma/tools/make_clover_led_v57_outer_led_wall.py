#!/usr/bin/env python3
"""Thicken the OUTER central groove wall; preserve LED bore and mechanisms."""
from pathlib import Path
from functools import lru_cache
import sys,re,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v56_pocket_ramp as v56
v55=v56.v55;v52=v56.v52;m=v56.m;EX=v56.EX;geom=v56.geom;load=v56.load

@lru_cache(maxsize=2)
def prepare(tag):
    text=(EX/f'clover_keychain_led_v56_{tag}.forma').read_text()
    for name,radius in [('LED_усиление_v53_сыр',4.85),('LED_канавка_v53_наруж',3.90),('срез_каймы_v53',4.95)]:
        text,n=re.subn(r'^('+name+r' = extrude ).*?( height=.*)$',lambda a:a[1]+geom.profile_args(m.CrossSection.circle(radius,128))+a[2],text,flags=re.M)
        assert n==1,(name,n)
    marker='сердце_узла_без_скоб = union [сердце_оболочка,ножка_щелчка]'
    assert marker in text
    cap=f'срез_мысика_v57 = extrude {geom.profile_args(m.CrossSection.circle(4.95,128).translate([0,.5]))} height=5.50\n'
    cap+='срез_мысика_v57 = translate [срез_мысика_v57] offset=[0,0,1.0]\n'
    cap+='сердце_оболочка = difference [сердце_оболочка,срез_мысика_v57]\n'
    text=text.replace(marker,cap+marker)
    # Earlier heart-pocket cuts must NOT notch the new outer ring at four tips.
    block='корпус_клевера = union [корпус_клевера,LED_усиление_v53]\n'
    block+='корпус_клевера = difference [корпус_клевера,LED_канавка_v53]\n'
    if tag=='center':block+='корпус_клевера = difference [корпус_клевера,LED_сквозное]\n'
    marker='крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]'
    assert marker in text;text=text.replace(marker,block+marker)
    return '# V57: OUTER groove wall .95mm (R3.90..4.85), groove .75mm. Heart tip relief R4.95. LED bore unchanged.\n'+text


def main():
    Path('.arena').mkdir(exist_ok=True)
    for tag in ['center','side']:
        text=prepare(tag);(EX/f'clover_keychain_led_v57_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v56_{tag}_parts.forma').read_text()
        layout=old.split(v55.MARKER,1)[1].split('# V55 PRINT ONLY:',1)[0]
        plate=text+'\n'+v55.MARKER+layout
        initial=load(plate)
        block,posts=v55.supports(initial.scene.objects,tag,v56.SITES)
        pocketblock,pockets=v56.pocket_supports(initial.scene.objects,tag)
        plate+='\n'+block+pocketblock
        p=EX/f'clover_keychain_led_v57_{tag}_parts.forma';p.write_text(plate)
        r=load(plate);parts=r.visible_solids();assert len(parts)==9
        for obj in parts:assert len(obj.manifold.decompose())==1,(tag,obj.name)
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V57_{tag}_{x.name}' for x in parts},f'V57 {tag}: thicker outer central groove wall',
            'OUTER wall .95mm,R3.90..4.85. Groove .75mm,R3.15..3.90. Heart tips relieved at R4.95. '
            'LED bore unchanged fromV56. 20 sacrificial supports;REMOVE before assembly. '
            'Two printed perimeters depend on slicer settings. Physical PETG fit,forces and printing untested.'))
        (ROOT/f'docs/clover_led_v57_{tag}_supports.json').write_text(json.dumps({'posts':posts,'pocket_posts':pockets},indent=2)+'\n')
        print(tag,'exported',len(parts),'parts',flush=True)
if __name__=='__main__':main()
