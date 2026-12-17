#!/usr/bin/env python3
"""V44: fixed click walls and flared clip roots; V43 ear is frozen.
CAD geometry only; no strength, fatigue or support-free-print certification.
"""
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v33_no_support as v33
EX=ROOT/'examples'
HEARTS=['лист_'+n for n in ['верх','право','низ','лево']]


def root_block(tag):
    lines=['\n# V44: стационарный зацеп опирается на широкую стенку и основание, не свободную лапку.',
           'стенка_опоры_щелчка = box size=[5.6,1.0,1.45] at=[0,13.35,0.15] round=0.18 detail=4',
           'основание_опоры_щелчка = box size=[6.6,2.2,0.70] at=[0,13.5,0.15] round=0.22 detail=4',
           'опора_щелчка_мест = union [стенка_опоры_щелчка,основание_опоры_щелчка]']
    groups=[]
    for d,angle in [('верх',0),('право',-90),('низ',180),('лево',90)]:
        name='усиление_зацепа_'+d;groups.append(name)
        lines.append(f'{name} = rotate [опора_щелчка_мест] angle={angle} axis=z')
    lines.append('усиление_щелчков = union ['+','.join(groups)+']')
    # XZ wedges: leave free tips and latching teeth unchanged; blend only the anchored end.
    lines.extend([
        'корень_отсека_проф = extrude profile=[[13.45,-1.45],[13.80,-1.45],[15.70,0.65],[15.70,1.35],[12.85,1.35],[12.85,0.55]] height=3.20',
        'корень_отсека_пов = rotate [корень_отсека_проф] angle=90 axis=x',
        'корень_отсека_п = translate [корень_отсека_пов] offset=[0,9.75,0]',
        'корень_отсека_п2 = translate [корень_отсека_п] offset=[0,2.95,0]',
        'корень_отсека_л = mirror [корень_отсека_п] plane=x keep=false',
        'корень_отсека_л2 = mirror [корень_отсека_п2] plane=x keep=false',
        'усиление_креплений_корпуса = union [корень_отсека_п,корень_отсека_п2,корень_отсека_л,корень_отсека_л2]'])
    if tag=='center':
        lines.extend([
            'корень_LED_проф = extrude profile=[[4.35,2.70],[4.70,2.70],[5.95,4.15],[3.05,4.15],[3.05,3.90],[4.35,3.00]] height=3.10',
            'корень_LED_пов = rotate [корень_LED_проф] angle=90 axis=x',
            'корень_LED_п = translate [корень_LED_пов] offset=[0,1.55,0]',
            'корень_LED_л = mirror [корень_LED_п] plane=x keep=false',
            'усиление_LED_сыр = union [корень_LED_п,корень_LED_л]',
            'зазор_мысика_сердца_п = box size=[5,1.3,7] at=[6,0,-0.5]',
            'зазор_мысика_сердца_л = mirror [зазор_мысика_сердца_п] plane=x keep=false',
            'усиление_LED = difference [усиление_LED_сыр,LED_буртик_вырез,LED_сквозное,зазор_мысика_сердца_п,зазор_мысика_сердца_л]'])
    else:
        lines.extend([
            'корень_LED_проф = extrude profile=[[3.10,20.70],[3.40,20.70],[4.00,21.70],[3.05,22.00],[2.70,21.50]] height=1.60',
            'корень_LED_п = translate [корень_LED_проф] offset=[0,0,-2.70]',
            'корень_LED_л = mirror [корень_LED_п] plane=x keep=false',
            'корни_LED_мест = union [корень_LED_п,корень_LED_л]',
            'корни_LED_0 = translate [корни_LED_мест] offset=[0,0,1.9]',
            'корни_LED_1 = rotate [корни_LED_0] angle=90 axis=y',
            'усиление_LED_сыр = translate [корни_LED_1] offset=[0,0,-1.9]',
            'усиление_LED = difference [усиление_LED_сыр,LED_канал]'])
    lines.extend([
        'усиление_всех_корней_сыр = union [усиление_щелчков,усиление_креплений_корпуса,усиление_LED]',
        f'усиление_всех_корней = difference [усиление_всех_корней_сыр,D_вырез,камера,{"карман_резистора,LED_буртик_вырез,LED_сквозное" if tag=="center" else "карман_резистора_у_LED,ввод_резистора,канал_питания,LED_канал"}]',
        'корпус_до_усиления_v44 = translate [корпус_клевера] offset=[0,0,0]',
        'hide корпус_до_усиления_v44',
        'корпус_клевера = union [корпус_клевера,усиление_всех_корней]'])
    return '\n'.join(lines)+'\n'


def assembly_text(tag):
    text=(EX/f'clover_keychain_led_v43_{tag}.forma').read_text()
    pos=text.index('крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]')
    return ('# V44: зацепы на широких опорах, усиленные корни креплений корпуса и LED.\n'
            '# Ушко V43 не изменено. Сердца и их рабочие ножки сохранены от V43.\n'
            '# Прочность, усилие щелчка, усталость и печать физически не испытаны.\n'+
            text[:pos]+root_block(tag)+text[pos:])


def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    for tag in ['center','side']:
        text=assembly_text(tag)
        (EX/f'clover_keychain_led_v44_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v43_{tag}_parts.forma').read_text()
        plate=text+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v44_{tag}_parts.forma';p.write_text(plate)
        r=v33.load(plate);parts=r.visible_solids();o=r.scene.objects
        p.with_suffix('.3mf').write_bytes(v33.exp.v20.make_3mf(parts,
            {x.name:f'V44_{tag}_{x.name}' for x in parts},f'V44 {tag} reinforced anchored click walls and clip roots',
            'V43 ear and hearts unchanged. Fixed backed click walls with broad floor anchors; '
            'reinforced retention and LED clip roots. Geometry only, no strength, fatigue, snap-force or support-free guarantee.'))
        # Exact cropped stationary click wall/floor, flipped floor-down for a root-strength trial.
        placed=o['на_столе_body_face_on_bed'].manifold
        raw=o['корпус_клевера'].manifold.rotate([180,0,0])
        shift=np.array(placed.bounding_box())[:3]-np.array(raw.bounding_box())[:3]
        center=np.array([0,-13.35,0])+shift
        coupon=plate+'\n# V44: проба неподвижной стенки; сердце взять из основной раскладки V44.\n'
        for x in parts:coupon+=f'hide {x.name}\n'
        coupon+=f'окно_пробы_зацепа = box size=[9,6.5,4.0] at=[{center[0]:.8f},{center[1]:.8f},{max(0,shift[2]-3.2):.8f}]\n'
        coupon+='проба_зацепа = intersect [на_столе_body_face_on_bed,окно_пробы_зацепа]\n'
        coupon+='проба_зацепа = rotate [проба_зацепа] angle=180 axis=x\n'
        coupon+=f'проба_зацепа = translate [проба_зацепа] offset=[{8.5-center[0]:.8f},{7.25+center[1]:.8f},0]\n'
        cp=EX/f'clover_keychain_led_v44_{tag}_click_test.forma';cp.write_text(coupon)
        c=v33.load(coupon)
        bottom=c.visible_solids()[0].manifold.bounding_box()[2]
        coupon+=f'проба_зацепа = translate [проба_зацепа] offset=[0,0,{-bottom:.8f}]\n'
        cp.write_text(coupon);c=v33.load(coupon)
        cp.with_suffix('.3mf').write_bytes(v33.exp.v20.make_3mf(c.visible_solids(),
            {x.name:f'V44_{tag}_CLICK_WALL_TRIAL' for x in c.visible_solids()},f'V44 {tag} fixed click wall trial',
            'Cropped wall and local floor, flipped floor-down and seated independently; not full-case print orientation. Use a matching V44 heart from the full plate; '
            'cropped trial is not a full retention/force/fatigue test. No G-code or printer profile.'))
        print(tag,'body components',len(o['корпус_клевера'].manifold.decompose()),
              'added volume',o['усиление_всех_корней'].manifold.volume(),flush=True)
        for n in HEARTS+['ползунок','крышка_клевера']:
            print(n,(o['усиление_всех_корней'].manifold^o[n].manifold).volume(),flush=True)

if __name__=='__main__':main()
