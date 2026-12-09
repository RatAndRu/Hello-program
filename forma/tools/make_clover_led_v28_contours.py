#!/usr/bin/env python3
"""V28 curved petal seams and original-proportion eyelet diamond; CAD only."""
from pathlib import Path
import sys
import manifold3d as m
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v27_thin as v27
from make_clover_led_v26_flat_y import line
from make_clover_led_v22_standalone import standalone
geom=v27.geom
EX=ROOT/'examples'
WIRE,DIAMETER,TURNS,PITCH=v27.WIRE,v27.DIAMETER,v27.TURNS,v27.PITCH
outline=v27.outline


def seam_section():
    # Local radial/tangential frame: gentle ogee, widening toward the petal valley.
    path=geom.cubic((3.45,0),(6.6,-.75),(8.8,-.8),(10.6,-.3),48)
    path+=geom.cubic((10.6,-.3),(13.1,.65),(15.4,.6),(18.8,0),48)[1:]
    path+=geom.cubic((18.8,0),(22,-.5),(26,-.5),(30,-.5),32)[1:]
    pieces=[]
    for i,(a,b) in enumerate(zip(path,path[1:])):
        radius=(a[0]+b[0])/2
        width=.8+.35*max(0,min(1,(radius-4)/15))
        pieces.append(geom.stroke([a,b],width))
    return m.CrossSection.batch_boolean(pieces,m.OpType.Add).simplify(.015)


def build_reference(side):
    t=v27.build_reference(side)
    t='\n'.join(l for l in t.splitlines() if not l.startswith('#'))+'\n'
    top=4.0 if side else 4.2
    args=geom.profile_args(seam_section())
    for i in range(1,5):
        t=line(t,f'межлист_лицо_{i}_сыр',f'межлист_лицо_{i}_проф = extrude {args} height=0.50\nмежлист_лицо_{i}_сыр = translate [межлист_лицо_{i}_проф] offset=[0,0,{top-.4:.2f}]')
        t=line(t,f'межлист_бок_{i}_сыр',f'межлист_бок_{i}_проф = extrude {args} height=12.20\nмежлист_бок_{i}_сыр = translate [межлист_бок_{i}_проф] offset=[0,0,-7.90]')
    # Restore original proportions and case-midplane alignment.
    t=line(t,'ромб_ушка_проф','ромб_ушка_проф = extrude profile=[[-8.5,0],[0,-5.4],[8.5,0],[0,5.4]] holes=[[[-7.8,0],[0,-4.8],[7.8,0],[0,4.8]]] height=15')
    t=line(t,'ромб_ушка_маска',f'ромб_ушка_маска = translate [ромб_ушка_пов] offset=[0,15,{-1.9 if side else -1.8}]') if not side else t.replace('offset=[0,15,-4.5]','offset=[0,15,-1.9]')
    # A local OUTWARD side backing preserves the original diamond without
    # filling the spring wells. No front collar or added Z thickness is introduced.
    sec=v27.outline()
    raised=sec.offset(.8,quality=48)-sec
    cutter=sec.offset(.81,quality=48)-sec.offset(.4,quality=48)
    diamond=m.CrossSection([[(-8.5,0),(0,-5.4),(8.5,0),(0,5.4)]])
    inner=m.CrossSection([[(-7.8,0),(0,-4.8),(7.8,0),(0,4.8)]])
    frame=diamond.offset(.3,quality=48)-inner.offset(-.3,quality=48)
    mid=-1.9 if side else -1.8
    block=f'ромб_опора_оболочка = extrude {geom.profile_args(raised)} height=12.0\nромб_опора_оболочка = translate [ромб_опора_оболочка] offset=[0,0,-7.8]\n'
    block+=f'ромб_опора_рамка = extrude {geom.profile_args(frame)} height=15\nромб_опора_рамка = rotate [ромб_опора_рамка] angle=-90 axis=x\nромб_опора_рамка = translate [ромб_опора_рамка] offset=[0,15,{mid}]\n'
    if side:
        block+='ромб_опора_рамка = rotate [ромб_опора_рамка] angle=180 axis=z\n'
    block+='ромб_опора = intersect [ромб_опора_оболочка,ромб_опора_рамка]\nкорпус_клевера = union [корпус_клевера,ромб_опора]\n'
    block+=f'ромб_рез_оболочка = extrude {geom.profile_args(cutter)} height=12.0\nромб_рез_оболочка = translate [ромб_рез_оболочка] offset=[0,0,-7.8]\n'
    pos=t.index('ромб_ушка = intersect')
    t=t[:pos]+block+t[pos:]
    t=t.replace('ромб_ушка = intersect [ромб_ушка_маска,боковая_маска_v27]', 'ромб_ушка = intersect [ромб_ушка_маска,ромб_рез_оболочка]')
    return '''# V28: плавные разделители и ромб прежних пропорций. CAD-прототип.
# CENTER: разделители напрямую соединены с кольцевой канавкой LED.
# SIDE: LED на торце, лицевые разделители с его кольцом не соединены.
# Ромб 17 x 10.8 мм центрирован по ушку, на локальной наружной подложке.
# Подложка выступает на боковине на 0.8 мм, глубина ромба 0.4 мм.
# Толщина корпуса по Z сохранена: 12 / 11.8 мм, механика V27 без изменений.
# Слайсинг, усилия, упругий возврат и прочность не испытаны.
'''+t.rstrip()+'\n'


def main():
    for tag in ['center','side']:
        text=build_reference(tag=='side')
        (EX/f'clover_keychain_led_v28_{tag}_reference.forma').write_text(text)
        (EX/f'clover_keychain_led_v28_{tag}.forma').write_text(standalone(text).replace('АВТОНОМНАЯ V22','АВТОНОМНАЯ V28'))

if __name__=='__main__':main()
