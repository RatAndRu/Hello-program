#!/usr/bin/env python3
"""V74: compact ear; complete visible diamond; measured cavity and bore web."""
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
ROOT_X=.44;TIP_X=.58
EAR_Y=.65;EAR_Z=.60;BORE_OUT=.70
DIAMOND_ROOT_X=.60;DIAMOND_HALF_H=1.75
HEART_XY=.92
TAPER_START=-22.7*SCALE-1.5
TAPER_END=-22.7*SCALE+1.5

def x_factor(y):
    t=min(1.,max(0.,(y-TAPER_START)/(TAPER_END-TAPER_START)))
    return TIP_X+(ROOT_X-TIP_X)*t*t*(3-2*t)

def diamond_dimensions():
    # User explicitly selected ORIGINAL V63 physical stroke, before the Z
    # compression (not the thin V72 stroke). Preserve signed normal offsets.
    c=8.15;native_h=5.1
    n_old=(native_h/math.hypot(c,native_h),c/math.hypot(c,native_h))
    cnew=c*DIAMOND_ROOT_X
    # Fit the whole diamond into Z=.25..3.75 with a solid rim to both faces.
    lo,hi=0.,DIAMOND_HALF_H
    for _ in range(60):
        h=(lo+hi)/2
        nz=cnew/math.hypot(cnew,h)
        if h+.3*n_old[1]/nz>DIAMOND_HALF_H:hi=h
        else:lo=h
    h=(lo+hi)/2
    n_new=(h/math.hypot(cnew,h),cnew/math.hypot(cnew,h))
    dx=.35*n_old[0]/n_new[0]
    dz=.3*n_old[1]/n_new[1]
    # Match the real ray-measured stroke at two points, not just nominal
    # normal offsets; diamond side widths are linear between these points.
    def width(d,t):
        a,b,i,j=d;cx=(a+i)/2;cz=(b+j)/2
        x=cx*(1-t);z=cz*t;n=(cz/math.hypot(cx,cz),cx/math.hypot(cx,cz))
        return (1-x/a-z/b)/(n[0]/a+n[1]/b)-(1-x/i-z/j)/(n[0]/i+n[1]/j)
    target=[width((8.5,5.4,7.8,4.8),t) for t in [.25,.75]]
    def errors(x,z):
        dims=(cnew+x,DIAMOND_HALF_H,cnew-x,DIAMOND_HALF_H-2*z)
        return [width(dims,t)-w for t,w in zip([.25,.75],target)]
    for _ in range(8):
        f,g=errors(dx,dz);eps=1e-6
        fx,gx=errors(dx+eps,dz);fz,gz=errors(dx,dz+eps)
        a=(fx-f)/eps;b=(fz-f)/eps;c=(gx-g)/eps;d=(gz-g)/eps
        det=a*d-b*c
        dx-=(d*f-b*g)/det;dz-=(a*g-c*f)/det
    return cnew+dx,DIAMOND_HALF_H,cnew-dx,DIAMOND_HALF_H-2*dz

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
    lines=['# V74 MINI: compact ear; visible closed diamond; hearts/pockets XY*.92, inner tips anchored.',
           '# Original V63 foot/skirt/cavity profiles. XY mini scale; cap height increased for 2mm seated protrusion.',
           '# V63 original surfaces retained, then smoothly narrowed in X; bore recut at 3.15mm.',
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
              f'ушко_отверстие = translate [ушко_отверстие] offset=[0,{-BORE_OUT},0]',
              'ушко_копия_v72 = translate [ушко_симметричное] offset=[0,0,0]',
              f'ушко_равномерное_сужение = scale [ушко_симметричное] factor=[{ROOT_X},1,1]',
              f'ушко_симметричное = taper [ушко_симметричное] axis=y components=x start_factor={TIP_X} factor={ROOT_X} range=[{TAPER_START},{TAPER_END}] smooth=true max_edge=.20',
              f'ушко_симметричное = translate [ушко_симметричное] offset=[0,{-(-22.7*SCALE)},-2]',
              f'ушко_симметричное = scale [ушко_симметричное] factor=[1,{EAR_Y},{EAR_Z}]',
              f'ушко_симметричное = translate [ушко_симметричное] offset=[0,{-22.7*SCALE-BORE_OUT},2]',
              'ушко_симметричное = mirror [ушко_симметричное] plane=z at=2 keep=true',
              'ушко_симметричное = mirror [ушко_симметричное] plane=x keep=true',
              'ушко_до_прохода = translate [ушко_симметричное] offset=[0,0,0]',
              'ушко_симметричное = difference [ушко_симметричное,ушко_отверстие]',
              'заготовка_мини = union [контур_мини,ушко_симметричное]',
              'заготовка_мини = difference [заготовка_мини,ушко_отверстие]']
    # Restore the actual V63 one-piece foot, wide skirt and cap definitions.
    source=(EX/'clover_keychain_led_v63_side.forma').read_text()
    heart_block=source[source.index('сердце_низ_тело = extrude '):source.index('сердце_верх_узел = translate ')]
    heart_block,n=re.subn(r'^(сердце_низ_тело = extrude .*?) height=1.46$',r'\1 height=2.46',heart_block,flags=re.M)
    assert n==1
    heart_block=heart_block.replace('offset=[0,12.9,5.70]','offset=[0,12.9,6.70]')
    # The taller MINI cap changes which part of the original tip relief is
    # present; anchor the actual modified heart, not the shorter V63 cap.
    heart_anchor=load(heart_block).scene.objects['сердце_узла_без_скоб'].manifold.translate([0,-.5,-.7]).scale([SCALE,SCALE,1]).bounding_box()[1]
    heart_shift=(1-HEART_XY)*heart_anchor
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
    # Scale all matching mechanical profiles together. Fix the inner cap tip
    # distance from the centre, bringing each heart's centre inward naturally.
    for name in ['сердце_мест','ножка_мини','кайма_мини']:
        lines += [f'{name} = scale [{name}] factor=[{HEART_XY},{HEART_XY},1]',
                  f'{name} = translate [{name}] offset=[0,{heart_shift},0]']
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
    lines += [f'карман_сердца = scale [карман_сердца] factor=[{HEART_XY},{HEART_XY},1]',
              f'карман_сердца = translate [карман_сердца] offset=[0,{heart_shift},0]']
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
    lines += ['корпус_до_ромба = translate [корпус_мини] offset=[0,0,0]']
    # Re-engrave on the narrowed outer skin, with the uncompressed V63 normal stroke
    # widths and .20mm Y-depth, rather than shrinking the V72 groove tool.
    ox,oh,ix,ih=diamond_dimensions()
    outer=m.CrossSection([[-ox,2],[0,2-oh],[ox,2],[0,2+oh]])
    inner=m.CrossSection([[-ix,2],[0,2-ih],[ix,2],[0,2+ih]])
    lines += [f'ромб_профиль = extrude {profile(outer-inner)} height=15',
              'ромб_маска = rotate [ромб_профиль] angle=90 axis=x',
              f'ромб_маска = translate [ромб_маска] offset=[0,{-15+EAR_DY},0]',
              'ромб_заполненная_заготовка = union [заготовка_мини,ушко_отверстие]',
              'ромб_внутренняя_копия = translate [ромб_заполненная_заготовка] offset=[0,.20,0]',
              'ромб_кожа = difference [ромб_заполненная_заготовка,ромб_внутренняя_копия]',
              'ромб_кожа = intersect [ромб_кожа,заготовка_мини]',
              'ромб_канавка = intersect [ромб_маска,ромб_кожа]',
              'корпус_мини = difference [корпус_мини,ромб_канавка]']
    text='\n'.join(lines)+'\n'
    result=load(text)
    text+=''.join('hide '+n+'\n' for n in result.scene.objects if n not in ['корпус_мини']+names)
    return text

def main():
    text=prepare();p=EX/'clover_keychain_v74_mini.forma';p.write_text(text)
    # Body is printed logo down; hearts cap down, with the original feet pointing up.
    plate=text+'\n# V74 PRINT PLATE: no built-in support objects.\n'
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
    out=EX/'clover_keychain_v74_mini_parts.forma';out.write_text(plate)
    parts=load(plate).visible_solids();assert len(parts)==5,len(parts)
    for obj in parts:assert len(obj.manifold.decompose())==1,obj.name
    out.with_suffix('.3mf').write_bytes(previous.v52.v49.v45.v33.exp.v20.make_3mf(parts,{o.name:'V74_mini_'+o.name for o in parts},'V74 mini: solid body and four original-foot hearts','No electronics, no separate lid, no slider or built-in supports. Body logo down, hearts cap down. PETG assembly/retention and slicing untested.'))
    print('V74 exported',len(parts),'parts',flush=True)
if __name__=='__main__':main()
