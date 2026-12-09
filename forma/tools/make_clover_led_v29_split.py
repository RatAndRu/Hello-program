#!/usr/bin/env python3
"""V29 paired petal contours and flush diamond; CAD prototype."""
from pathlib import Path
import sys
import manifold3d as m
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v27_thin as base
from make_clover_led_v26_flat_y import line
from make_clover_led_v22_standalone import standalone
geom=base.geom
EX=ROOT/'examples'
WIRE,DIAMETER,TURNS,PITCH=base.WIRE,base.DIAMETER,base.TURNS,base.PITCH
XC,YC=6.6,19.4
outline=base.outline


def seam_paths():
    stem=geom.cubic((3.45,0),(4.5,0),(5.5,0),(6.3,0),32)
    paths=[stem]
    for sign in [-1,1]:
        branch=geom.cubic((6.3,0),(8.3,0),(9.4,sign*1.1),(12,sign*1.4),48)
        branch+=geom.cubic((12,sign*1.4),(15,sign*1.8),(17,sign*2.6),(19,sign*2.8),48)[1:]
        branch+=geom.cubic((19,sign*2.8),(23,sign*3.2),(27,sign*4),(30,sign*4.2),32)[1:]
        paths.append(branch)
    return paths


def seam_section():
    return m.CrossSection.batch_boolean([geom.stroke(p,.8) for p in seam_paths()],m.OpType.Add).simplify(.015)


def build_reference(side):
    t=base.build_reference(side)
    t='\n'.join(l for l in t.splitlines() if not l.startswith('#'))+'\n'
    top=4 if side else 4.2
    args=geom.profile_args(seam_section())
    for i in range(1,5):
        t=line(t,f'межлист_лицо_{i}_сыр',f'межлист_лицо_{i}_проф = extrude {args} height=0.50\nмежлист_лицо_{i}_сыр = translate [межлист_лицо_{i}_проф] offset=[0,0,{top-.4:.2f}]')
        t=line(t,f'межлист_бок_{i}_сыр',f'межлист_бок_{i}_проф = extrude {args} height=12.20\nмежлист_бок_{i}_сыр = translate [межлист_бок_{i}_проф] offset=[0,0,-7.90]')
    # Relocate unchanged coils to clear an INTERNAL diamond floor, never an external pad.
    zs=-.2 if side else 0
    for ru in ['покой','верх','право','низ','лево']:
        t=line(t,f'виток_{ru}_п',f'виток_{ru}_п = translate [виток_{ru}_пов] offset=[{XC},{YC},{base.ZC+zs}]')
    t=line(t,'колодец_винта_п',f'колодец_винта_п = cylinder radius=2.70 height=5.10 at=[{XC},{YC-.5},{base.ZC+zs-.7}] segments=64')
    t=line(t,'ромб_ушка_проф','ромб_ушка_проф = extrude profile=[[-8.5,0],[0,-5.4],[8.5,0],[0,5.4]] holes=[[[-7.8,0],[0,-4.8],[7.8,0],[0,4.8]]] height=15')
    t=t.replace('offset=[0,15,-4.5]',f'offset=[0,15,{-1.9 if side else -1.8}]')
    sec=outline()
    # Overtravel the exterior by .10 mm: avoid coincident boolean edges at the bevel.
    old=next(l for l in t.splitlines() if l.startswith('боковая_маска_v27 = extrude '))
    t=t.replace(old,f'боковая_маска_v27 = extrude {geom.profile_args(sec.offset(.1,quality=48)-sec.offset(-.45,quality=48))} height=12.2',1)
    lid=base.lid_outline(t)
    old=next(l for l in t.splitlines() if l.startswith('кромка_крышки_v27 = extrude '))
    t=t.replace(old,f'кромка_крышки_v27 = extrude {geom.profile_args(lid.offset(.1,quality=48)-lid.offset(-.45,quality=48))} height=2',1)
    backing=sec-sec.offset(-1.05,quality=48)
    block=f'ромб_опора_проф = extrude {geom.profile_args(backing)} height=12.0\nромб_опора_проф = translate [ромб_опора_проф] offset=[0,0,-7.8]\nромб_опора = intersect [ромб_опора_проф,ромб_ушка_маска]\nкорпус_клевера = union [корпус_клевера,ромб_опора]\n'
    pos=t.index('ромб_ушка = intersect')
    t=t[:pos]+block+t[pos:]
    return '''# V29: парные плавные ветви от общего стебля, утопленный ромб без выступа.
# CENTER: стебли соединены с LED-кольцом; SIDE: LED на торце, соединения нет.
# Ромб прежних пропорций, дно внутри исходного контура; внешних подложек нет.
# Пружины 1.2 / D3.6 / 2 витка / шаг1.8 сохранены, центры X+-6.6 Y19.4.
# Толщина корпуса по Z 12 / 11.8 мм. Печать и механическая работа не испытаны.
'''+t.rstrip()+'\n'


def main():
    for tag in ['center','side']:
        text=build_reference(tag=='side')
        (EX/f'clover_keychain_led_v29_{tag}_reference.forma').write_text(text)
        (EX/f'clover_keychain_led_v29_{tag}.forma').write_text(standalone(text).replace('АВТОНОМНАЯ V22','АВТОНОМНАЯ V29'))
if __name__=='__main__':main()
