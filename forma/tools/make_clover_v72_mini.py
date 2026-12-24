#!/usr/bin/env python3
"""V72: literal V63 ear/root and diamond copy; Z-only compression and translation."""
from pathlib import Path
import sys,json,math,re
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v63_short_tail as previous
m=previous.m;EX=previous.EX;load=previous.load;geom=previous.geom
SCALE=math.sqrt(.5);HEIGHT=4.0;CAP_BOTTOM=4.525;TRAVEL=.6
HEART_SHIFT=-.25;STOP_FLOOR=1.58;CAP_EXTRA=1.0
Z_SCALE=HEIGHT/11.8
EAR_DY=-22.7*SCALE+22.7
EAR_DZ=2+1.9*Z_SCALE

def original_prefix(source):
    """Keep original construction verbs and coordinates; namespace source objects."""
    source=source[:source.index("# V53 central ring")]
    variables=set(re.findall(r"^([\w]+)\s*=",source,re.M))|set(re.findall(r"^param\s+(\w+)=",source,re.M))
    source=re.sub(r"^param\s+(\w+)=([^\s]+).*$",r"\1 = derive \2",source,flags=re.M)
    return re.sub(r"\b\w+\b",lambda match: "v63_"+match[0] if match[0] in variables else match[0],source)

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
    lines=['# V72 MINI body: XY=sqrt(.5), H=4.00 mm. V63 ear/diamond: XY unchanged, Z only compressed.',
           '# Original V63 foot/skirt/cavity profiles. XY mini scale; cap height increased for 2mm seated protrusion.',
           '# V63 original ear/root/diamond; scale [1,1,4/11.8], then centre at Z=2.',
           original_prefix((EX/'clover_keychain_led_v63_side.forma').read_text()),
           'precision mode=legacy tolerance=0.02',
           'param press_top=1 min=0 max=1 step=0.1', 'param press_right=1 min=0 max=1 step=0.1',
           'param press_bottom=1 min=0 max=1 step=0.1','param press_left=1 min=0 max=1 step=0.1',
           f'контур_мини = extrude {profile(outline)} height={HEIGHT}',
           ]
    # Include the original skin beneath the diamond so its edge is not a
    # floating frame on the narrower miniature body. This is a selection of
    # the original body, not a new loft, hull of the ear, or a redrawn profile.
    # Copy the original completed root, not an early raw torus. The same
    # original trimming, X correction and surface-following diamond are kept.
    lines += ['v63_поле_ромба = hull [v63_ромб_ушка_маска]',
              'v63_поверхность_под_ромбом = intersect [v63_корпус_до_ромба_v51,v63_поле_ромба]',
              'v63_выбор_корня = union [v63_ушко,v63_наплыв_плавный,v63_ромб_опора,v63_поверхность_под_ромбом]',
              'v63_готовый_корень = intersect [v63_выбор_корня,v63_корпус_до_ромба_v51]',
              'ушко_симметричное = scale [v63_готовый_корень] factor=[1,1,'+str(Z_SCALE)+']',
              f'ушко_симметричное = translate [ушко_симметричное] offset=[0,{EAR_DY},{EAR_DZ}]',
              'ушко_отверстие = scale [v63_отверстие_сегмента] factor=[1,1,'+str(Z_SCALE)+']',
              f'ушко_отверстие = translate [ушко_отверстие] offset=[0,{EAR_DY},{EAR_DZ}]',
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
    # Copy both the original diamond tool and its actual groove, with exactly
    # the same affine transform as the ear. No redrawn polygon or XY scaling.
    lines += ['ромб_маска = scale [v63_ромб_ушка_маска] factor=[1,1,'+str(Z_SCALE)+']',
              f'ромб_маска = translate [ромб_маска] offset=[0,{EAR_DY},{EAR_DZ}]',
              'ромб_канавка = scale [v63_ромб_канавка_v51] factor=[1,1,'+str(Z_SCALE)+']',
              f'ромб_канавка = translate [ромб_канавка] offset=[0,{EAR_DY},{EAR_DZ}]',
              'корпус_мини = difference [корпус_мини,ромб_канавка]']
    text='\n'.join(lines)+'\n'
    result=load(text)
    text+=''.join('hide '+n+'\n' for n in result.scene.objects if n not in ['корпус_мини']+names)
    return text

def main():
    text=prepare();p=EX/'clover_keychain_v72_mini.forma';p.write_text(text)
    # Body is printed logo down; hearts cap down, with the original feet pointing up.
    plate=text+'\n# V72 PRINT PLATE: no built-in support objects.\n'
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
    out=EX/'clover_keychain_v72_mini_parts.forma';out.write_text(plate)
    parts=load(plate).visible_solids();assert len(parts)==5,len(parts)
    for obj in parts:assert len(obj.manifold.decompose())==1,obj.name
    out.with_suffix('.3mf').write_bytes(previous.v52.v49.v45.v33.exp.v20.make_3mf(parts,{o.name:'V72_mini_'+o.name for o in parts},'V72 mini: solid body and four original-foot hearts','No electronics, no separate lid, no slider or built-in supports. Body logo down, hearts cap down. PETG assembly/retention and slicing untested.'))
    print('V72 exported',len(parts),'parts',flush=True)
if __name__=='__main__':main()
