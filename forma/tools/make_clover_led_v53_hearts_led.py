#!/usr/bin/env python3
"""V53: larger caps, unchanged outer flanges, local central trim and backed LED groove."""
from pathlib import Path
from functools import lru_cache
import sys,json,re
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v52_retained_slider as v52
m=v52.m;geom=v52.geom;EX=v52.EX;load=v52.load


def grow_profile(text,name):
    pattern=r'^('+re.escape(name)+r' = extrude )profile=(.*?) height=(.*)$'
    def change(match):
        p=m.CrossSection(json.loads(match[2]));lo=p.bounds()[1]
        p=p.offset(.20,quality=128)^m.CrossSection.square([60,60]).translate([-30,lo])
        return match[1]+geom.profile_args(p)+' height='+match[3]
    text,n=re.subn(pattern,change,text,flags=re.M);assert n==1,(name,n)
    return text


@lru_cache(maxsize=2)
def prepare(tag):
    text=v52.prepare(tag)
    for name in ['сердце_низ_тело','сердце_низ_фаска','сердце_скос_заг','вход_сердца_мест','карман_сердца_мест']:
        text=grow_profile(text,name)
    text=re.sub(r'^(сердце_низ_тело = extrude .*?) height=1.16$',r'\1 height=1.46',text,flags=re.M)
    text=text.replace('offset=[0,12.9,5.40]','offset=[0,12.9,5.70]')
    # Trim only the central tip, not the outer retaining envelope or flange thickness.
    marker='сердце_оболочка = union [сердце_оболочка,кайма]'
    text=text.replace(marker,'''срез_каймы_v53 = cylinder radius=4.60 height=1.20 at=[0,0.5,3.10] segments=128
кайма = difference [кайма,срез_каймы_v53]
'''+marker)
    # Restore solid material released by this cut; groove itself becomes 1.00 mm wide.
    top=4.2 if tag=='center' else 4.0
    block=f'''# V53 central ring: 1.00-mm groove, 0.45-mm outer wall, 0.10-mm flange clearance.
LED_усиление_v53_сыр = cylinder radius=4.50 height={top-2.80:.8f} at=[0,0,2.80] segments=128
'''
    if tag=='center':
        block+='LED_усиление_v53 = difference [LED_усиление_v53_сыр,LED_сквозное,LED_буртик_вырез]\n'
        z=3.8
    else:
        block+='LED_усиление_v53 = translate [LED_усиление_v53_сыр] offset=[0,0,0]\n'
        z=3.6
    block+='корпус_клевера = union [корпус_клевера,LED_усиление_v53]\n'
    block+=f'''LED_канавка_v53_наруж = cylinder radius=4.05 height=0.50 at=[0,0,{z}] segments=128
LED_канавка_v53_внутр = cylinder radius=3.05 height=0.50 at=[0,0,{z}] segments=128
LED_канавка_v53 = difference [LED_канавка_v53_наруж,LED_канавка_v53_внутр]
корпус_клевера = difference [корпус_клевера,LED_канавка_v53]
'''
    block+='корпус_клевера = difference [корпус_клевера,рез_кнопка_верх,рез_кнопка_право,рез_кнопка_низ,рез_кнопка_лево]\n'
    # Explicit polygon circles avoid global legacy precision reducing cylinder segments.
    def exact_circle(match):
        name,radius,height,x,y,z=match.groups()
        return f'{name} = extrude {geom.profile_args(m.CrossSection.circle(float(radius),128))} height={height}\n{name} = translate [{name}] offset=[{x},{y},{z}]'
    text=re.sub(r'^(срез_каймы_v53) = cylinder radius=([\d.]+) height=([\d.]+) at=\[([^,]+),([^,]+),([^\]]+)\] segments=128$',exact_circle,text,flags=re.M)
    block=re.sub(r'^(LED_(?:усиление_v53_сыр|канавка_v53_наруж|канавка_v53_внутр)) = cylinder radius=([\d.]+) height=([\d.]+) at=\[([^,]+),([^,]+),([^\]]+)\] segments=128$',exact_circle,block,flags=re.M)
    marker='крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]'
    assert marker in text;text=text.replace(marker,block+marker)
    return '# V53: caps +0.20 mm contour / +0.30 mm height; central flange tips trimmed at R4.60.\n'+text


def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    Path('.arena').mkdir(exist_ok=True)
    for tag in ['center','side']:
        text=prepare(tag);(EX/f'clover_keychain_led_v53_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v51_{tag}_parts.forma').read_text()
        plate=text+'\n'+marker+old.split(marker,1)[1]
        plate=re.sub(r'offset=\[32.46,([\d.]+),9.25\]',r'offset=[32.46,\1,8.85]',plate)
        plate=re.sub(r'^(на_столе_heart_.*? offset=\[[^\]]*),4.95\]$',r'\1,5.25]',plate,flags=re.M)
        initial=load(plate)
        block,report=v52.supports(initial.scene.objects,tag)
        plate+='\n'+block
        p=EX/f'clover_keychain_led_v53_{tag}_parts.forma';p.write_text(plate)
        r=load(plate);parts=r.visible_solids()
        p.with_suffix('.3mf').write_bytes(v52.v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V53_{tag}_{x.name}' for x in parts},f'V53 {tag} larger hearts, stronger central groove and retained slider',
            'Caps +0.20 contour/+0.30 height, flange outer envelope unchanged, central trim R4.60. '
            'Central groove radii3.05..4.05, surrounding material R4.50. V52 retained slider. '
            'Four sacrificial heart supports: three flared-foot columns per heart. REMOVE before assembly. '
            'PETG insertion, strength and support removal untested. Other overhangs may need slicer supports.'))
        Path(f'.arena/v53_{tag}_supports.json').write_text(json.dumps(report,indent=2))
        print(tag,'exported',len(parts),'parts',report,flush=True)

if __name__=='__main__':main()
