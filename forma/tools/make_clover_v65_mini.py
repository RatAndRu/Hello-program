#!/usr/bin/env python3
"""Miniature solid clover: integrated back, four front-inserted snap hearts."""
from pathlib import Path
import sys,json,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v63_short_tail as previous
m=previous.m;EX=previous.EX;load=previous.load;geom=previous.geom
SCALE=math.sqrt(.5);HEIGHT=4.95;CAP_BOTTOM=4.525;TRAVEL=.6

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
    lines=['# V65 MINI: XY=sqrt(.5), body H=4.95 mm. Solid integrated back. No electronics.',
           '# Four separately printed, front-inserted split snap stems. Fit/strength require a PETG test.',
           'precision mode=legacy tolerance=0.02',
           'param press_top=0 min=0 max=1 step=0.1', 'param press_right=0 min=0 max=1 step=0.1',
           'param press_bottom=0 min=0 max=1 step=0.1','param press_left=0 min=0 max=1 step=0.1',
           f'контур_мини = extrude {profile(outline)} height={HEIGHT}',
           f'ушко_наруж = extrude {profile(m.CrossSection.circle(2.4,128))} height=3.675',
           f'ушко_наруж = translate [ушко_наруж] offset=[0,{-22.7*SCALE:.8f},0]',
           f'ушко_отверстие = extrude {profile(m.CrossSection.circle(1.575,128))} height=7',
           f'ушко_отверстие = translate [ушко_отверстие] offset=[0,{-22.7*SCALE:.8f},-.1]' ]
    # Root is broad at the bed and slopes back into the solid case above the ear.
    low=m.CrossSection([[-2.5,-22.7*SCALE],[2.5,-22.7*SCALE],[3,-13.5],[-3,-13.5]])
    high=m.CrossSection([[-1.0,-14.4],[1.0,-14.4],[2,-13.5],[-2,-13.5]])
    # Distal ring is raised to the middle of the case. A 45-degree underside
    # keeps the permanent proximal gusset on the bed, without a floating ring.
    toe=-22.7*SCALE-2.4
    cut_start=toe+1.275
    wedge=m.CrossSection([[-22,-.1],[cut_start+.1,-.1],[-22,22+cut_start]])
    lines += [f'скос_ушка_проф = extrude {profile(wedge)} height=12',
              'скос_ушка_пов1 = rotate [скос_ушка_проф] angle=90 axis=x',
              'скос_ушка_пов2 = rotate [скос_ушка_пов1] angle=90 axis=z',
              'скос_ушка = translate [скос_ушка_пов2] offset=[-6,0,0]',
              'ушко_наруж = difference [ушко_наруж,скос_ушка]',
              loft('наплыв_ушка',[low,low,high],[0,2.4,4.95]),
              'заготовка_мини = union [контур_мини,ушко_наруж,наплыв_ушка]',
              'заготовка_мини = difference [заготовка_мини,ушко_отверстие]']
    # Open cap wells and blind snap pockets. 0.45mm/0.45mm roof taper.
    well=cap_local.offset(.22,quality=128).translate([0,center])
    lines += [f'карман_шляпки = extrude {profile(well)} height=1.25',
              'карман_шляпки = translate [карман_шляпки] offset=[0,0,3.90]']
    sections=[rect(3.7,2.4).translate([0,center]),rect(3.7,2.4).translate([0,center]),rect(2.8,2.4).translate([0,center]),rect(2.8,2.4).translate([0,center])]
    lines += [loft('карман_ножки',sections,[1.0,2.755,3.205,4.05]),
              'карман_сердца = union [карман_шляпки,карман_ножки]']
    # Original cap outline scaled in XY; cap and stem thicknesses chosen for 0.4mm nozzle.
    lines += [f'шляпка_тело = extrude {profile(cap)} height=1.05',
              f'шляпка_тело = translate [шляпка_тело] offset=[0,0,{CAP_BOTTOM}]']
    lines += ['шляпка = translate [шляпка_тело] offset=[0,0,0]']
    # Two 0.80mm fingers, 0.60mm slot. Diamond barbs grow at <=45deg when printed cap-down.
    for side,sign in [('л',-1),('п',1)]:
        def finger(outer):
            a,b=sorted([sign*.30,sign*outer]);return m.CrossSection([[a,-.9],[b,-.9],[b,.9],[a,.9]]).translate([0,center])
        lines += [loft('ножка_'+side,[finger(x) for x in [1.10,1.65,1.65,1.10,1.10]],[1.955,2.505,2.705,3.255,4.575])]
    lines += ['сердце_мест = union [шляпка,ножка_л,ножка_п]']
    names=[];cuts=[]
    for label,angle,param,color in [('верх',0,'top','#66d976'),('право',-90,'right','#f5c84c'),('низ',180,'bottom','#eb6b83'),('лево',90,'left','#9ecbff')]:
        lines += [f'карман_{label} = rotate [карман_сердца] angle={angle} axis=z',
                  f'сердце_{label}_ход = translate [сердце_мест] offset=[0,0,-press_{param}*.6]',
                  f'сердце_{label} = rotate [сердце_{label}_ход] angle={angle} axis=z',f'color сердце_{label} {color} rough=.6']
        names.append('сердце_'+label);cuts.append('карман_'+label)
    # Decorative blind central groove, not an LED hole.
    ring=m.CrossSection.circle(2.35,128)-m.CrossSection.circle(1.85,128)
    lines += [f'канавка_центр = extrude {profile(ring)} height=.45','канавка_центр = translate [канавка_центр] offset=[0,0,4.60]']
    # Reinstate the four original single dividers on face and side, not the back.
    dividers=[]
    shell=outline-outline.offset(-.40,quality=128)
    for i in range(1,5):
        face=old[f'межлист_лицо_{i}'].manifold.project().scale([SCALE,SCALE])
        # Trim the radial inner end to leave 0.30mm before the smaller ring.
        face=face-m.CrossSection.circle(2.65,128)
        side=face ^ shell
        lines += [f'разделитель_лицо_{i} = extrude {profile(face)} height=.40',
                  f'разделитель_лицо_{i} = translate [разделитель_лицо_{i}] offset=[0,0,4.60]',
                  f'разделитель_бок_{i} = extrude {profile(side)} height=4.65',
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
    text='\n'.join(lines)+'\n'
    result=load(text)
    text+=''.join('hide '+n+'\n' for n in result.scene.objects if n not in ['корпус_мини']+names)
    return text

def main():
    text=prepare();p=EX/'clover_keychain_v65_mini.forma';p.write_text(text)
    # Body is printed logo down; hearts cap down, with the split fingers pointing up.
    plate=text+'\n# V65 PRINT PLATE: no built-in support objects.\n'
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
    out=EX/'clover_keychain_v65_mini_parts.forma';out.write_text(plate)
    parts=load(plate).visible_solids();assert len(parts)==5,len(parts)
    for obj in parts:assert len(obj.manifold.decompose())==1,obj.name
    out.with_suffix('.3mf').write_bytes(previous.v52.v49.v45.v33.exp.v20.make_3mf(parts,{o.name:'V65_mini_'+o.name for o in parts},'V65 mini: solid body and four snap hearts','No electronics, no separate lid, no slider or built-in supports. Body logo down, hearts cap down. PETG snap fit and slicing untested.'))
    print('V65 exported',len(parts),'parts',flush=True)
if __name__=='__main__':main()
