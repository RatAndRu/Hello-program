#!/usr/bin/env python3
"""SIDE LED redesign for face-down printing: integrated hood, side clips, 45-degree roof.
Round external exit is preserved and still needs a short bridge; no physical certification.
"""
from pathlib import Path
import sys,re,json,math
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v48_tidy_fork as v48
EX=v48.EX
load=v48.load
v45=v48.v47.v46.v45
m=v48.v47.v46.m

def fmt(x):return json.dumps(x,separators=(',',':'))

def prepare(tag):
    t=(EX/f'clover_keychain_led_v48_{tag}.forma').read_text()
    if tag=='side':
        # The 0.05-mm annular tube is not printable with the requested 0.4-mm nozzle.
        t=v45.remove_objects(t,{'LED_труба_проф','LED_труба_пов','LED_труба_сырец','LED_оболочки'})
        a=t.index('LED_пазы_0 =');b=t.index('\n',t.index('LED_защёлки = translate [LED_защёлки] offset=[0,1.0,0]',a))
        t=t[:a]+'''LED_пазы = translate [LED_пазы] offset=[0,1.0,0]
LED_защёлки = translate [LED_защёлки] offset=[0,1.0,0]'''+t[b:]
        a=t.index('корень_LED_проф =');b=t.index('\n',t.index('усиление_LED = difference',a))
        t=t[:a]+'''корень_LED_проф = extrude profile=[[19.75,-1.36],[22.6,1.49],[23.2,1.49],[23.2,-2.5],[21.2,-2.5],[21.2,-1.36]] height=0.70
корень_LED_пов1 = rotate [корень_LED_проф] angle=90 axis=x
корень_LED_пов2 = rotate [корень_LED_пов1] angle=90 axis=z
корень_LED_п = translate [корень_LED_пов2] offset=[2.70,0,0]
корень_LED_л = mirror [корень_LED_п] plane=x keep=false
усиление_LED_сыр = union [корень_LED_п,корень_LED_л]
усиление_LED = difference [усиление_LED_сыр,LED_канал]'''+t[b:]
        # Housing hood is flush with the existing face Z=4, not above it. The top
        # footprint is on the bed; width grows 1 mm/side per mm of printed height.
        positions=[.50,4.00];widths=[10.50,3.50]
        sections=[]
        for w in widths:
            section=m.CrossSection.square([w-.6,4.9],center=True).offset(.30,quality=32).translate([0,21.9])
            sections.append(section.to_polygons()[0].tolist())
        block=f'козырёк_LED_сыр = loft sections={fmt(sections)} positions={fmt(positions)} axis=z\n'
        block+='''козырёк_LED = difference [козырёк_LED_сыр,LED_канал,LED_пазы,рез_кнопка_верх,камера_каймы_верх,карман_резистора_у_LED,ввод_резистора,канал_питания]
корпус_клевера = union [корпус_клевера,козырёк_LED]
'''
        # Add void, never reduce nominal circular LED clearance. Triangular roof
        # is tangent to the existing R2.8 circle at 45 degrees in print orientation.
        r=2.8;d=r/math.sqrt(2)
        block+=f'крыша_LED_проф = extrude profile={fmt([[-d,-1.9-d],[0,-1.9-r*math.sqrt(2)],[d,-1.9-d]])} height=16.79\n'
        block+='крыша_LED_пов = rotate [крыша_LED_проф] angle=90 axis=x\n'
        block+='крыша_LED = translate [крыша_LED_пов] offset=[0,22.79,0]\n'
        block+='корпус_клевера = difference [корпус_клевера,крыша_LED]\n'
        idx=t.index('крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]')
        t=t[:idx]+block+t[idx:]
    t='\n'.join(l for l in t.splitlines() if not l.startswith('#'))+'\n'
    return '''# V49: SIDE — интегрированный козырёк в плоскости лица, боковые держатели с подкосами.
# Тонкая трубка 0.05 мм удалена; внутренняя крыша LED с уклонами 45 градусов.
# Наружный круглый выход сохранён: короткий мост требует настройки печати PETG.
# Винты SIDE и CENTER одинаковы. Без жертвенных поддержек. Печатных испытаний нет.
'''+t

def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    for tag in ['center','side']:
        t=prepare(tag);(EX/f'clover_keychain_led_v49_{tag}.forma').write_text(t)
        old=(EX/f'clover_keychain_led_v48_{tag}_parts.forma').read_text()
        plate=t+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v49_{tag}_parts.forma';p.write_text(plate)
        result=load(plate);parts=result.visible_solids()
        p.with_suffix('.3mf').write_bytes(v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V49_{tag}_{x.name}' for x in parts},f'V49 {tag} side LED print-oriented housing',
            'SIDE: side clips with integral ramps, flush integrated housing hood, 45-degree internal roof; '
            '0.05-mm tube removed. Round exit preserved, short bridge remains. Same screws as CENTER. '
            'No physical printability, retention or strength certification. No supports, printer profile or G-code.'))
        print(tag,'exported',len(parts),'parts',flush=True)

if __name__=='__main__':main()
