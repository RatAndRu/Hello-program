#!/usr/bin/env python3
"""V27 thin packaging candidate; all dimensions mm, not a strength simulation."""
from pathlib import Path
import sys,re
import manifold3d as m
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v25_vine as geom
from make_clover_led_v26_flat_y import line
from make_clover_led_v22_standalone import standalone
EX=ROOT/'examples'
WIRE,DIAMETER,TURNS,PITCH=1.2,3.6,2,1.8
XC,YC,ZC=5.4,20.0,-1.0

def build_reference(side):
    tag='side' if side else 'center'
    t=(EX/f'clover_keychain_led_v26_{tag}_reference.forma').read_text()
    t='\n'.join(l for l in t.splitlines() if not l.startswith('#'))+'\n'
    # Undo only the four mm front lift; electronics and rear interfaces stay put.
    t=t.replace('height=15.22','height=11.22').replace('height=15.42','height=11.42')
    t=t.replace('[корпус_лицо_клин] offset=[0,0,7.7]','[корпус_лицо_клин] offset=[0,0,3.7]').replace('[корпус_лицо_клин] offset=[0,0,7.9]','[корпус_лицо_клин] offset=[0,0,3.9]')
    for name in ['механика_вырез_мест','стенка_щелчка_мест']:
        t=t.replace(f'{name} = translate [{name}] offset=[0,-0.5,4.0]',f'{name} = translate [{name}] offset=[0,-0.5,0]')
    t=t.replace('heart_lift + 3.30','heart_lift - 0.70').replace('offset=[0,0,5.75]','offset=[0,0,1.75]')
    if not side:
        for name in ['LED_сквозное','LED_буртик_вырез','паз_LED_п','лапка_LED_п','макет_LED_целый','область_LED']:
            t=t.replace(f'{name} = translate [{name}] offset=[0,0,4.0]',f'{name} = translate [{name}] offset=[0,0,0]')
        t=t.replace('[LED_пояс_кольцо] offset=[0,0,7.00]','[LED_пояс_кольцо] offset=[0,0,3.00]').replace('[канавка_LED_кольцо] offset=[0,0,7.80]','[канавка_LED_кольцо] offset=[0,0,3.80]').replace('[LED_дно_проф] offset=[0,0,7.00]','[LED_дно_проф] offset=[0,0,3.00]')
        t=line(t,'LED_подвод','LED_подвод = cylinder radius=2.85 height=0.05 at=[0,0,0.24] segments=64')
    if not side:
        # Nominal resistor stays inside its unchanged pocket; clear the moving tip.
        t=t.replace('[резистор_пов] offset=[0,3.75,1.2]', '[резистор_пов] offset=[0,3.65,1.1]')
    # Recenter eyelet on new case midplane, ring AND bridge.
    t=t.replace('offset=[0,0,2.00]','offset=[0,0,0.00]')
    # No decorative vines remain in this revision.
    a=t.index('лоза_проф =');b=t.index('LED_дно_проф =',a)
    t=t[:a]+t[b:]
    zs=-.2 if side else 0
    for ru in ['покой','верх','право','низ','лево']:
        travel='0' if ru=='покой' else f'ход_{ru}'
        a=t.index(f'шаг_{ru} =');b=t.index(f'пружины_{ru} =',a);b=t.index('\n',b)
        t=t[:a]+f'''шаг_{ru} = derive {PITCH} - ({travel}) / {TURNS}
виток_{ru}_сыр = spring diameter={DIAMETER} wire={WIRE} turns={TURNS} pitch=шаг_{ru}
виток_{ru}_пов = rotate [виток_{ru}_сыр] angle=180 axis=z
виток_{ru}_п = translate [виток_{ru}_пов] offset=[{XC},{YC},{ZC+zs}]
нога_{ru}_п = translate [виток_{ru}_п] offset=[0,0,0]
нога_{ru}_л = mirror [нога_{ru}_п] plane=x keep=false
пружины_{ru} = union [нога_{ru}_п,нога_{ru}_л]'''+t[b:]
    a=t.index('шейка_пружины_п =');b=t.index('\n',t.index('сердце_оболочка = union [сердце_оболочка,шейка_',a))
    t=t[:a]+t[b:]
    t=line(t,'колодец_винта_п',f'колодец_винта_п = cylinder radius=2.70 height=5.10 at=[{XC},{YC-.5},{ZC+zs-.7}] segments=64')
    # Clear inherited lid contact with the battery-holder teeth; leave .40 mm floor.
    for k,y in [(1,7.85),(2,10.8)]:
        t=line(t,f'карман_зубца{k}_п',f'карман_зубца{k}_п = box size=[2.8,3.0,0.9] at=[12.65,{y},-7.3]')
    # Larger actual moving oval, not merely a larger lid engraving.
    for n in ['ручка_овал','ручка_низ_проф']:
        old=re.search('^'+n+r' = extrude .+$',t,re.M).group()
        height=old.split(' height=')[1]
        t=geom.once(t,old,f'{n} = extrude profile={geom.points(geom.ellipse(6.2,2.65))} height={height}')
    # Wider lid recess and shifted arrows keep the oval's entire swept envelope clear.
    t=line(t,'дорожка_проф',f'дорожка_проф = extrude profile={geom.points(geom.ellipse(8.4,3.25,y=15.2))} height=0.42')
    # Existing recess is already centered Y=15.2.
    # Decorative cuts are late, so no subsequent union can refill them.
    block='\n# V27: разделение лепестков спереди и на боках, несквозной ромб.\n'
    block+='корпус_до_декора = translate [корпус_клевера] offset=[0,0,0]\nhide корпус_до_декора\n'
    block+='крышка_до_декора = translate [крышка_клевера] offset=[0,0,0]\nhide крышка_до_декора\n'
    top=4 if side else 4.2
    # Native contour offset is derived from the actual front blank, not an approximation.
    block+='внешний_контур_v27 = extrude profile=контур height=12.2\nвнешний_контур_v27 = translate [внешний_контур_v27] offset=[0,0,-7.9]\n'
    block+='hide внешний_контур_v27\n'
    # Filled outer outline is obtained offline from the DSL contour when main() runs.
    section=outline()
    inner=section.offset(-.45,quality=48)
    shell=section-inner
    block+=f'боковая_маска_v27 = extrude {geom.profile_args(shell)} height=12.2\nбоковая_маска_v27 = translate [боковая_маска_v27] offset=[0,0,-7.9]\n'
    cuts=[]
    for i,ang in enumerate([45,135,225,315],1):
        block+=f'''межлист_лицо_{i}_сыр = box size=[26,0.8,0.5] at=[17,0,{top-.4}]
межлист_лицо_{i} = rotate [межлист_лицо_{i}_сыр] angle={ang} axis=z
межлист_бок_{i}_сыр = box size=[26,0.8,12.2] at=[17,0,-7.9]
межлист_бок_{i}_пов = rotate [межлист_бок_{i}_сыр] angle={ang} axis=z
межлист_бок_{i} = intersect [межлист_бок_{i}_пов,боковая_маска_v27]
'''
        cuts.extend([f'межлист_лицо_{i}',f'межлист_бок_{i}'])
    block+='корпус_клевера = difference [корпус_клевера,'+','.join(cuts)+']\n'
    # Matching shallow edge notches on removable lid, also only .45 mm deep radially.
    lid=lid_outline(t)
    block+=f'кромка_крышки_v27 = extrude {geom.profile_args(lid-lid.offset(-.45,quality=48))} height=2\nкромка_крышки_v27 = translate [кромка_крышки_v27] offset=[0,0,-7.8]\n'
    for i in range(1,5):
        block+=f'межлист_крышка_{i} = intersect [межлист_бок_{i}_пов,кромка_крышки_v27]\n'
    block+='крышка_клевера = difference [крышка_клевера,'+','.join(f'межлист_крышка_{i}' for i in range(1,5))+']\n'
    mid=-4.5
    block+=f'''ромб_ушка_проф = extrude profile=[[-8.5,0],[0,-2.0],[8.5,0],[0,2.0]] holes=[[[-7.5,0],[0,-1.45],[7.5,0],[0,1.45]]] height=15
ромб_ушка_пов = rotate [ромб_ушка_проф] angle=-90 axis=x
ромб_ушка_маска = translate [ромб_ушка_пов] offset=[0,15,{mid}]
ромб_ушка = intersect [ромб_ушка_маска,боковая_маска_v27]
корпус_клевера = difference [корпус_клевера,ромб_ушка]
'''
    if side:
        block=block.replace('ромб_ушка = intersect', 'ромб_ушка_маска = rotate [ромб_ушка_маска] angle=180 axis=z\nромб_ушка = intersect')
    # Before explode transformations; hidden cutters consumed automatically.
    pos=t.index('электроника_STL = import ')
    t=t[:pos]+block+t[pos:]
    return '''# V27: корпус CENTER 12.0 / SIDE 11.8 мм; выступающие органы не включены.
# Пружины: проволока 1.2, средний диаметр 3.6, два витка, шаг 1.8 мм.
# Ход 0.8 / упор 0.85; отдельные цилиндрические пяты и шейки удалены.
# Лицевая канавка между лепестками 0.8 x 0.4; боковая глубина 0.45 мм.
# На кромке крышки четыре ответных неглубоких выемки.
# Ромб у ушка возвращён в нижней части боковины, с сохранённым дном.
# Ручка слайдера увеличена до 12.4 x 5.3 мм; овал крышки 16.8 x 6.5 мм.
# CAD-прототип: материал, усилие, возврат, вставка и печать не испытаны.
'''+t.rstrip()+'\n'

def outline():
    from forma.run import build
    src=(EX/'clover_keychain_led_v26_center_reference.forma').read_text()
    head=src[:src.index('корпус_середина =')]
    o=build(head+'\nпрофиль = extrude profile=контур height=1\n',analyze_model=False).scene.objects
    return o['профиль'].manifold.slice(.5)

def lid_outline(t):
    import ast
    pts=ast.literal_eval(t.split('крышка_верх = extrude profile=',1)[1].split(' height=',1)[0])
    return m.CrossSection([pts]).scale([.995,.995])

def main():
    for tag in ['center','side']:
        text=build_reference(tag=='side')
        (EX/f'clover_keychain_led_v27_{tag}_reference.forma').write_text(text)
        (EX/f'clover_keychain_led_v27_{tag}.forma').write_text(standalone(text).replace('АВТОНОМНАЯ V22','АВТОНОМНАЯ V27'))
if __name__=='__main__':main()
