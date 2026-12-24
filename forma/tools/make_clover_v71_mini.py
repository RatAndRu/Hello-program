#!/usr/bin/env python3
"""V71: full elliptical ear crown on the V69 plan, original miniature mechanism."""
from pathlib import Path
import sys,json,math,re
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v63_short_tail as previous
m=previous.m;EX=previous.EX;load=previous.load;geom=previous.geom
SCALE=math.sqrt(.5);HEIGHT=4.0;CAP_BOTTOM=4.525;TRAVEL=.6
HEART_SHIFT=-.25;STOP_FLOOR=1.58;CAP_EXTRA=1.0

def profile(cs):return geom.profile_args(cs)
def loft(name,sections,zs):
    ps=[[[round(float(x),8),round(float(y),8)] for x,y in cs.to_polygons()[0]] for cs in sections]
    assert len({len(p) for p in ps})==1
    return f'{name} = loft sections={json.dumps(ps,separators=(",",":"))} positions={json.dumps(zs)} axis=z'
def rect(w,d):
    r=.15;x=w/2;y=d/2
    return m.CrossSection([[-x+r,-y],[x-r,-y],[x,-y+r],[x,y-r],[x-r,y],[-x+r,y],[-x,y-r],[-x,-y+r]])
def prepare():
    old=load((EX/'clover_keychain_led_v63_side.forma').read_text()).scene.objects
    outline=old['заготовка_корпуса'].manifold.slice(0).scale([SCALE,SCALE])
    cap=old['сердце_низ_тело'].manifold.slice(4.5).translate([0,-.5]).scale([SCALE,SCALE])
    center=12.4*SCALE
    cap_local=cap.translate([0,-center])
    # Solid base: no old battery chamber, lid recess, screws or switch aperture.
    lines=['# V71 MINI: XY=sqrt(.5), body H=4.00 mm. Solid integrated back. No electronics.',
           '# Original V63 foot/skirt/cavity profiles. XY mini scale; cap height increased for 2mm seated protrusion.',
           '# Fully crowned ear: distal maximum thickness 1mm, tapered rounded outer edge.',
           'precision mode=legacy tolerance=0.02',
           'param press_top=1 min=0 max=1 step=0.1', 'param press_right=1 min=0 max=1 step=0.1',
           'param press_bottom=1 min=0 max=1 step=0.1','param press_left=1 min=0 max=1 step=0.1',
           f'контур_мини = extrude {profile(outline)} height={HEIGHT}',
           ]
    # A genuinely symmetric Y/Z profile, not a raised ring with a one-sided foot.
    cy=-22.7*SCALE
    radius=2.25
    def bezier(points):
        return [tuple(sum(math.comb(3,k)*(1-u)**(3-k)*u**k*points[k][j] for k in range(4)) for j in range(2)) for u in [i/24 for i in range(25)]]
    # Join the lower circular arc tangentially; broaden the shoulders past the
    # clover's exterior rather than adding material only buried inside the case.
    join_x=radius*math.sqrt(3)/2
    join_y=cy-radius/2
    left=bezier([(-5,-13.5),(-4.8,-15.9),(-join_x-.6,join_y+.6*math.sqrt(3)),(-join_x,join_y)])
    arc=[(radius*math.cos(7*math.pi/6+i*(2*math.pi/3)/64),cy+radius*math.sin(7*math.pi/6+i*(2*math.pi/3)/64)) for i in range(1,65)]
    right=bezier([(join_x,join_y),(join_x+.6,join_y+.6*math.sqrt(3)),(4.8,-15.9),(5,-13.5)])
    ear_plan=m.CrossSection(left+arc+right[1:])
    # Rebuild the complete volume as convex elliptical X/Z sections. No
    # preserved flat tip, hard diamond clipping or separate fillet seam.
    sections=[]
    # Cosine sampling resolves the smoothly closing nose without a flat end.
    nose=cy-radius
    positions=nose+(-13.5-nose)*(1-np.cos(np.linspace(.0005,math.pi,193)))/2
    for y in positions:
        strip=m.CrossSection.square([30,.000002]).translate([-15,float(y)-.000001])
        width=(ear_plan^strip).bounds()[2]
        t=min(1.,max(0.,(float(y)-(cy-1.6))/2.2));u=t*t*(3-2*t)
        h=.5*(1-u)+math.sqrt(1.5**2-(1.6/7*width)**2)*u
        # Round the last .25mm longitudinally, maintaining a 1mm maximum
        # in the free distal section. The outermost silhouette has no flat wall.
        if y<nose+.25:
            h*=math.sqrt(max(0.,1-((float(y)-(nose+.25))/.25)**2))
        assert math.hypot(h,1.6/7*width)<1.6
        sections.append([[round(width*math.cos(theta),9),round(2+h*math.sin(theta),9)] for theta in np.linspace(0,2*math.pi,128,endpoint=False)])
    lines += ['ушко_симметричное = loft sections='+json.dumps(sections[::-1],separators=(',',':'))+' positions='+json.dumps((-positions[::-1]).tolist())+' axis=z',
              'ушко_симметричное = rotate [ушко_симметричное] angle=90 axis=x',
              'ушко_симметричное = mirror [ушко_симметричное] plane=z at=2 keep=true',
              'ушко_симметричное = mirror [ушко_симметричное] plane=x keep=true',
              f'ушко_отверстие = extrude {profile(m.CrossSection.circle(1.575,128))} height=7',
              f'ушко_отверстие = translate [ушко_отверстие] offset=[0,{cy},-.1]',
              'ушко_симметричное = difference [ушко_симметричное,ушко_отверстие]',
              'заготовка_мини = union [контур_мини,ушко_симметричное]',
              'заготовка_мини = difference [заготовка_мини,ушко_отверстие]']
    # Restore the actual V63 one-piece foot, wide skirt and cap definitions.
    source=(EX/'clover_keychain_led_v63_side.forma').read_text()
    heart_block=source[source.index('сердце_низ_тело = extrude '):source.index('сердце_верх_узел = translate ')]
    heart_block,n=re.subn(r'^(сердце_низ_тело = extrude .*?) height=1.46$',r'\1 height=2.46',heart_block,flags=re.M)
    assert n==1
    heart_block=heart_block.replace('offset=[0,12.9,5.70]','offset=[0,12.9,6.70]')
    lines += [heart_block,
              'сердце_уменьшенное = translate [сердце_узла_без_скоб] offset=[0,-.5,-.7]',
              f'сердце_уменьшенное = scale [сердце_уменьшенное] factor=[{SCALE},{SCALE},1]',
              f'сердце_мест = translate [сердце_уменьшенное] offset=[0,0,{HEART_SHIFT}]',
              'ножка_мини = translate [ножка_щелчка] offset=[0,-.5,-.7]',
              f'ножка_мини = scale [ножка_мини] factor=[{SCALE},{SCALE},1]',
              f'ножка_мини = translate [ножка_мини] offset=[0,0,{HEART_SHIFT}]',
              'кайма_мини = translate [кайма] offset=[0,-.5,-.7]',
              f'кайма_мини = scale [кайма_мини] factor=[{SCALE},{SCALE},1]',
              f'кайма_мини = translate [кайма_мини] offset=[0,0,{HEART_SHIFT}]']
    # Exact prismatic layers of the OLD cuts, same XY scale and Z registration.
    # Only the common blind floor is raised so the original foot bottoms out.
    cut_names=[]
    for name in ['рез_кнопка_верх','камера_каймы_верх']:
        solid=old[name].manifold
        levels=sorted(set(round(float(z),6) for z in solid.to_mesh().vert_properties[:,2]))
        for j,(z0,z1) in enumerate(zip(levels,levels[1:])):
            bottom=max(STOP_FLOOR,z0+HEART_SHIFT);top=z1+HEART_SHIFT
            if name=='камера_каймы_верх':top+=.4 # clearance for the same skirt over .60mm travel
            if top<=bottom+1e-7:continue
            cs=solid.slice((z0+z1)/2).scale([SCALE,SCALE])
            for k,part in enumerate(cs.decompose()):
                n=f'старый_карман_{name}_{j}_{k}';cut_names.append(n)
                lines += [f'{n} = extrude {profile(part)} height={top-bottom:.8f}',
                          f'{n} = translate [{n}] offset=[0,0,{bottom:.8f}]']
    lines += ['карман_сердца = union ['+','.join(cut_names)+']']
    names=[];cuts=[]
    for label,angle,param,color in [('верх',0,'top','#66d976'),('право',-90,'right','#f5c84c'),('низ',180,'bottom','#eb6b83'),('лево',90,'left','#9ecbff')]:
        lines += [f'карман_{label} = rotate [карман_сердца] angle={angle} axis=z',
                  f'сердце_{label}_ход = translate [сердце_мест] offset=[0,0,(1-press_{param})*.6]',
                  f'сердце_{label} = rotate [сердце_{label}_ход] angle={angle} axis=z',f'color сердце_{label} {color} rough=.6']
        names.append('сердце_'+label);cuts.append('карман_'+label)
    # Decorative blind central groove, not an LED hole.
    ring=m.CrossSection.circle(2.35,128)-m.CrossSection.circle(1.85,128)
    lines += [f'канавка_центр = extrude {profile(ring)} height=.45','канавка_центр = translate [канавка_центр] offset=[0,0,3.65]']
    # Reinstate the four original single dividers on face and side, not the back.
    dividers=[]
    shell=outline-outline.offset(-.40,quality=128)
    for i in range(1,5):
        face=old[f'межлист_лицо_{i}'].manifold.project().scale([SCALE,SCALE])
        # Trim the radial inner end to leave 0.30mm before the smaller ring.
        face=face-m.CrossSection.circle(2.65,128)
        side=face ^ shell
        lines += [f'разделитель_лицо_{i} = extrude {profile(face)} height=.40',
                  f'разделитель_лицо_{i} = translate [разделитель_лицо_{i}] offset=[0,0,3.65]',
                  f'разделитель_бок_{i} = extrude {profile(side)} height=3.70',
                  f'разделитель_бок_{i} = translate [разделитель_бок_{i}] offset=[0,0,.35]']
        dividers += [f'разделитель_лицо_{i}',f'разделитель_бок_{i}']
    # Only the old logo stamp on the integrated back, recessed .24mm into the bed face.
    logo=old['клеймо'].manifold.project().scale([SCALE,SCALE]).rotate(180)
    # Trace broad filled stamp regions as 0.40mm engraving so the bed-side
    # recess needs only short bridges rather than a wide unsupported ceiling.
    logo=logo-logo.offset(-.40,quality=128)
    logo_names=[]
    for i,component in enumerate(logo.decompose()):
        name=f'логотип_элемент_{i}';logo_names.append(name)
        lines += [f'{name} = extrude {profile(component)} height=.25',f'{name} = translate [{name}] offset=[0,0,-.01]']
    lines += ['логотип_вырез = union ['+','.join(logo_names)+']',
              'корпус_мини = difference [заготовка_мини,'+','.join(cuts+dividers+['канавка_центр','логотип_вырез'])+']',
              'color корпус_мини #20805b rough=.62',
              'show корпус_мини\n'+ '\n'.join('show '+n for n in names)]
    # Original recessed diamond proportions, adapted to miniature width/thickness.
    # Restrict to the exterior skin of the clover, not the thin ear wall or pockets.
    zx=HEIGHT/11.8
    diamond_outer=m.CrossSection([[-7.6,2],[0,.10],[7.6,2],[0,3.90]])
    diamond_inner=m.CrossSection([[-7.1,2],[0,.35],[7.1,2],[0,3.65]])
    diamond=diamond_outer-diamond_inner
    lines += [f'ромб_профиль = extrude {profile(diamond)} height=20',
              'ромб_маска = rotate [ромб_профиль] angle=90 axis=x',
              'ромб_внутренний_контур = translate [контур_мини] offset=[0,.18,0]',
              'ромб_кожа = difference [контур_мини,ромб_внутренний_контур]',
              'ромб_канавка = intersect [ромб_маска,ромб_кожа]',
              'ромб_канавка = difference [ромб_канавка,ушко_симметричное]',
              'корпус_мини = difference [корпус_мини,ромб_канавка]']
    text='\n'.join(lines)+'\n'
    result=load(text)
    text+=''.join('hide '+n+'\n' for n in result.scene.objects if n not in ['корпус_мини']+names)
    return text

def main():
    text=prepare();p=EX/'clover_keychain_v71_mini.forma';p.write_text(text)
    # Body is printed logo down; hearts cap down, with the original feet pointing up.
    plate=text+'\n# V71 PRINT PLATE: no built-in support objects.\n'
    plate+='на_столе_body = translate [корпус_мини] offset=[0,0,0]\n'
    objects=load(text).scene.objects
    for i,label in enumerate(['верх','право','низ','лево']):
        plate+=f'на_столе_heart_{i}_r = rotate [сердце_{label}] angle=180 axis=x\n'
        # Place each part using actual bounds after rotation.
        heart=objects['сердце_'+label].manifold.rotate([180,0,0])
        b=heart.bounding_box();offset=[28+(i%2)*16-b[0],-15+(i//2)*20-b[1],-b[2]]
        plate+=f'на_столе_heart_{i} = translate [на_столе_heart_{i}_r] offset={json.dumps(offset)}\n'
    desired=['на_столе_body']+[f'на_столе_heart_{i}' for i in range(4)]
    plate+=''.join('hide '+n+'\n' for n in load(plate).scene.objects if n not in desired)
    plate+=''.join('show '+n+'\n' for n in desired)
    out=EX/'clover_keychain_v71_mini_parts.forma';out.write_text(plate)
    parts=load(plate).visible_solids();assert len(parts)==5,len(parts)
    for obj in parts:assert len(obj.manifold.decompose())==1,obj.name
    out.with_suffix('.3mf').write_bytes(previous.v52.v49.v45.v33.exp.v20.make_3mf(parts,{o.name:'V71_mini_'+o.name for o in parts},'V71 mini: solid body and four original-foot hearts','No electronics, no separate lid, no slider or built-in supports. Body logo down, hearts cap down. PETG assembly/retention and slicing untested.'))
    print('V71 exported',len(parts),'parts',flush=True)
if __name__=='__main__':main()
