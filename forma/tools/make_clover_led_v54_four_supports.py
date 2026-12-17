#!/usr/bin/env python3
"""Four columns per heart pocket; restore skirt margin along the two sloping sides."""
from pathlib import Path
import sys,json,re,math
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v53_hearts_led as v53
v52=v53.v52;m=v53.m;EX=v53.EX;load=v53.load
SITES=[(-4.3,15.2),(4.3,15.2),(-2.6,10.8),(2.6,10.8)]

@lru_cache(maxsize=2)
def prepare(tag):
    text=(EX/f'clover_keychain_led_v53_{tag}.forma').read_text()
    # Add at most .20 mm to each marked slope, smoothly returning to the
    # old profile at the tip and before the round lobes. Keep all Z levels.
    for name in ['кайма_заг','кайма_фаска']:
        def change(match):
            points=json.loads(match[2])
            for p in points:
                x,y=p
                w=max(0.,min(1.,(y+6.0)/1.5,(3.4-y)/1.4))
                w=w*w*(3-2*w)
                p[0]+=math.copysign(.20/1.12*w,x) if x else 0.
            return match[1]+'profile='+json.dumps(points,separators=(',',':'))+' height='+match[3]
        text,n=re.subn(r'^('+name+r' = extrude )profile=(.*?) height=(.*)$',change,text,flags=re.M)
        assert n==1,(name,n)
    return '# V54: four flared-foot columns per pocket; two central columns replace one.\n# Skirt slopes +0.20 mm maximum, smooth taper; R4.60 central relief unchanged.\n'+text


def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    Path('.arena').mkdir(exist_ok=True)
    for tag in ['center','side']:
        text=prepare(tag);(EX/f'clover_keychain_led_v54_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v53_{tag}_parts.forma').read_text()
        layout=old.split(marker,1)[1].split('# V52 PRINT ONLY:',1)[0]
        plate=text+'\n'+marker+layout
        initial=load(plate)
        block,report=v52.supports(initial.scene.objects,tag,SITES)
        plate+='\n'+block
        p=EX/f'clover_keychain_led_v54_{tag}_parts.forma';p.write_text(plate)
        r=load(plate);parts=r.visible_solids()
        assert len(parts)==9
        for x in parts:assert len(x.manifold.decompose())==1,(tag,x.name,len(x.manifold.decompose()))
        for i in range(4):assert len(r.scene.objects[f'отрывная_опора_сердца_{i}'].manifold.decompose())==1,(tag,i)
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V54_{tag}_{x.name}' for x in parts},f'V54 {tag}: four support columns and wider skirt slopes',
            'Four sacrificial supports, FOUR flared-foot columns EACH. Central single column replaced by two. '
            'Heart skirt slopes widened up to .20 mm, tip relief R4.60 retained. V53 caps, LED groove and slider unchanged. '
            'REMOVE supports before assembly. PETG force/removal/printing unvalidated. Other overhangs may need slicer supports.'))
        Path(f'.arena/v54_{tag}_supports.json').write_text(json.dumps(report,indent=2))
        print(tag,'exported',len(parts),'parts',report,flush=True)

if __name__=='__main__':main()
