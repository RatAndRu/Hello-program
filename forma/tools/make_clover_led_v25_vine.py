#!/usr/bin/env python3
"""V25: supported full LED ring, grapevine recesses and a clean lid oval.

Retains approved V23 spring geometry. Uses published V24 reference scenarios.
"""
import math
from pathlib import Path
import sys

import manifold3d as m

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from make_clover_led_v22_standalone import standalone

EX = ROOT / 'examples'
LED_INNER, LED_OUTER = 3.15, 3.95
COLLAR_OUTER = 4.45
OVAL_RX, OVAL_RY, OVAL_Y = 7.7, 3.1, 15.2
DEPTH, VINE_WIDTH, VINE_FLOOR = .4, .8, 1.0


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected one anchor: {old[:130]}')
    return text.replace(old, new, 1)


def points(poly):
    return '[' + ','.join(f'[{x:.6f},{y:.6f}]' for x,y in poly) + ']'


def ellipse(rx, ry, x=0, y=0):
    return [(x+rx*math.cos(i*2*math.pi/128),y+ry*math.sin(i*2*math.pi/128)) for i in range(128)]


def cubic(a,b,c,d,n=40):
    return [tuple((1-t)**3*a[j]+3*(1-t)**2*t*b[j]+3*(1-t)*t*t*c[j]+t**3*d[j] for j in range(2))
            for t in [i/n for i in range(n+1)]]


def stroke(path, width=VINE_WIDTH):
    r=width/2
    shapes=[m.CrossSection.circle(r,quality=20).translate(p) for p in path]
    for (x,y),(xx,yy) in zip(path,path[1:]):
        dx,dy=xx-x,yy-y
        length=math.hypot(dx,dy)
        if length < 1e-8:
            continue
        nx,ny=-dy*r/length,dx*r/length
        shapes.append(m.CrossSection([[(x+nx,y+ny),(x-nx,y-ny),(xx-nx,yy-ny),(xx+nx,yy+ny)]]))
    return m.CrossSection.batch_boolean(shapes,m.OpType.Add)


def vine_section():
    stem=cubic((7.0,0),(9.5,.7),(13.5,-.8),(15.2,.4),60)
    # Open tendril, not a tiny closed spiral that a .4 nozzle would fill in.
    tendril=[]
    for i in range(36):
        t=i/35
        angle=math.radians(180-255*t)
        r=1.0-.25*t
        tendril.append((16.2+r*math.cos(angle),.4+r*math.sin(angle)))
    shapes=[stroke(stem+tendril[1:])]
    for u,sign in [(9.0,1),(11.4,-1),(13.5,1)]:
        base=min(stem,key=lambda p:abs(p[0]-u))
        x,y=base
        tip=(x+1.65,y+sign*1.9)
        a=cubic(base,(x-.1,y+sign*1.3),(x+1.0,y+sign*2.1),tip,24)
        b=cubic(tip,(x+1.55,y+sign*.5),(x+.7,y+sign*.15),base,24)
        leaf=m.CrossSection([a+b[1:]])
        # Round the ornamental tip, rather than emitting needle-like slivers.
        shapes.append(leaf.offset(-.10,quality=20).offset(.10,quality=20))
    return m.CrossSection.batch_boolean(shapes,m.OpType.Add).simplify(.015)


def profile_args(section):
    polys=section.to_polygons()
    def area(p):
        return sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))/2
    outer=max(polys,key=lambda p:abs(area(p)))
    holes=[p for p in polys if p is not outer]
    if any(area(p)*area(outer)>=0 for p in holes):
        raise ValueError('Vine must be a single connected ornament')
    return 'profile='+points(outer)+' holes=['+','.join(points(p) for p in holes)+']'


def build_reference(side):
    tag='side' if side else 'center'
    text=(EX/f'clover_keychain_led_v24_{tag}_reference.forma').read_text(encoding='utf-8')
    # Remove the heart-top outline completely, including its hidden test master.
    start=text.index('канавка_сердца_проф =')
    end=text.index('hide дно_канавки',start)+len('hide дно_канавки')
    text=text[:start]+text[end:]
    # Enlarge the shallow track, not the functional through-slot or latch clearances.
    start=text.index('дорожка_проф = extrude ')
    end=text.index('\n',start)
    text=text[:start]+'дорожка_проф = extrude profile='+points(ellipse(OVAL_RX,OVAL_RY,y=OVAL_Y))+' height=0.42'+text[end:]
    for name,dx in [('лев',-.8),('прав',.8)]:
        anchor=f'стрелка_{name} = translate [стрелка_{name}_заг] offset=[0,0,-7.72]'
        text=once(text,anchor,anchor+f'\nстрелка_{name} = translate [стрелка_{name}] offset=[{dx},0,0]')
    text=once(text,'канавка_LED_наруж = cylinder radius=4.55',f'канавка_LED_наруж = cylinder radius={LED_OUTER:.2f}')
    text=once(text,'канавка_LED_внутр = cylinder radius=3.75',f'канавка_LED_внутр = cylinder radius={LED_INNER:.2f}')
    if side:
        # Flush side face: restore a complete floor behind the whole circle.
        collar='''LED_пояс_наруж = cylinder radius=4.45 height=1.30 segments=128
LED_пояс_внутр = cylinder radius=2.55 height=1.30 segments=128
LED_пояс_кольцо = difference [LED_пояс_наруж,LED_пояс_внутр]
LED_пояс_пов = rotate [LED_пояс_кольцо] angle=-90 axis=x
LED_пояс = translate [LED_пояс_пов] offset=[0,23.35,-1.90]
'''
    else:
        # Raised .8 mm above the front. Recess floor no longer meets pocket roofs.
        collar='''LED_пояс_наруж = cylinder radius=4.45 height=1.20 segments=128
LED_пояс_внутр = cylinder radius=led_exit_r height=1.20 segments=128
LED_пояс_кольцо = difference [LED_пояс_наруж,LED_пояс_внутр]
LED_пояс = translate [LED_пояс_кольцо] offset=[0,0,7.80]
'''
        text=once(text,'канавка_LED = translate [канавка_LED_кольцо] offset=[0,0,7.80]',
                  'канавка_LED = translate [канавка_LED_кольцо] offset=[0,0,8.60]')
    anchor='канавка_LED_наруж ='
    text=once(text,anchor,collar+'корпус_клевера = union [корпус_клевера,LED_пояс]\n'
              'корпус_перед_LED_канавкой = translate [корпус_клевера] offset=[0,0,0]\nhide корпус_перед_LED_канавкой\n'+anchor)
    # Polygonal circles explicitly keep 128 segments; cylinder may cap tessellation.
    for name,radius,height in [('канавка_LED_наруж',LED_OUTER,.5),
                               ('канавка_LED_внутр',LED_INNER,.5),
                               ('LED_пояс_наруж',COLLAR_OUTER,1.3 if side else 1.2)]:
        import re
        match=re.search(r'^'+name+r' = cylinder .+$',text,flags=re.MULTILINE)
        if not match:
            raise ValueError(name)
        text=once(text,match.group(0),f'{name} = extrude profile={points(ellipse(radius,radius))} height={height:.2f}')
    support=f'LED_дно_проф = extrude profile={points(ellipse(LED_OUTER,LED_OUTER))} holes=[{points(ellipse(LED_INNER,LED_INNER))}] height=0.80\n'
    if side:
        support+='LED_дно_пов = rotate [LED_дно_проф] angle=-90 axis=x\nLED_дно = translate [LED_дно_пов] offset=[0,23.45,-1.90]\n'
    else:
        support+='LED_дно = translate [LED_дно_проф] offset=[0,0,7.80]\n'
    support+='hide LED_дно\n'
    anchor='корпус_клевера = difference [корпус_клевера,канавка_LED]'
    text=once(text,anchor,anchor+'\n'+support)
    # Add organic recesses in the diagonal spaces, not at the moving heart edges.
    z=7.6 if side else 7.8
    args=profile_args(vine_section())
    block=f'''лоза_проф = extrude {args} height=0.50
лоза_мест = translate [лоза_проф] offset=[0,0,{z:.2f}]
лоза_дно_проф = extrude {args} height={VINE_FLOOR:.2f}
лоза_дно_мест = translate [лоза_дно_проф] offset=[0,0,{z-VINE_FLOOR:.2f}]
корпус_перед_лозой = translate [корпус_клевера] offset=[0,0,0]
hide корпус_перед_лозой
'''
    cuts=[]
    for i,angle in enumerate([45,135,225,315],1):
        block+=f'лоза_{i} = rotate [лоза_мест] angle={angle} axis=z\n'
        block+=f'лоза_дно_{i} = rotate [лоза_дно_мест] angle={angle} axis=z\nhide лоза_дно_{i}\n'
        cuts.append(f'лоза_{i}')
    block+='корпус_клевера = difference [корпус_клевера,'+','.join(cuts)+']\n'
    anchor='корпус_клевера = difference [корпус_клевера,канавка_LED]'
    text=once(text,anchor,anchor+'\n'+block)
    text='\n'.join(line for line in text.splitlines() if not line.startswith('#'))
    return '''# КЛЕВЕР V25 — ЦЕЛЬНОЕ КОЛЬЦО LED, ЛОЗА МЕЖДУ СЕРДЦАМИ, ОВАЛ КРЫШКИ.
# Спирали и ход сердец сохранены. Обводки на сердцах удалены.
# Канавки: 0.40 мм глубиной. Лоза на неподвижных диагональных перемычках.
# CENTER: цельный поясок LED выступает над корпусом на 0.80 мм; канавка сверху.
# SIDE: кольцо LED на прежней боковой поверхности, сплошное дно восстановлено.
# Овал крышки увеличен, стрелки разнесены; функциональная щель и слайдер не менялись.
# Самостоятельный сценарий без STL публикуется без суффикса reference.
# CAD-прототип, не подтверждает упругость, усилие вставки или ресурс печатного пластика.
''' + text+'\n'


def main():
    for tag in ('center','side'):
        text=build_reference(tag=='side')
        (EX/f'clover_keychain_led_v25_{tag}_reference.forma').write_text(text,encoding='utf-8')
        out=EX/f'clover_keychain_led_v25_{tag}.forma'
        out.write_text(standalone(text).replace('# АВТОНОМНАЯ V22:', '# АВТОНОМНАЯ V25:'),encoding='utf-8')
        print(out)


if __name__=='__main__':
    main()
