#!/usr/bin/env python3
"""V52: tighter retained slider and explicit breakaway heart-pocket supports.
Support columns/feet are real geometry, fused only at weakened contact tips.
"""
from pathlib import Path
import sys,re,json,math
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v51_ear_floor as v51
v50=v51.v50;v49=v50.v49;v46=v49.v48.v47.v46
EX=v51.EX;load=v51.load;m=v51.m;geom=v50.geom


def replace_line(t,name,value):
    t,n=re.subn('^'+re.escape(name)+r' = .*$',lambda _:value,t,flags=re.M)
    assert n==1,(name,n)
    return t


def prepare(tag):
    t=(EX/f'clover_keychain_led_v51_{tag}.forma').read_text()
    # Keep X length/stroke and arrow positions. Reduce transverse play only.
    t=replace_line(t,'щель_защёлок_скругл',f'щель_защёлок_скругл = extrude {geom.profile_args(v50.round_rect(9.2,3.3))} height=1.8')
    p=v50.round_rect(7.5,1.75).to_polygons()[0]
    symbolic='['+','.join('['+f'{x:.7f}'+('+' if x>0 else '-')+'(ширина_прохода_Y-7.5)/2,'+f'{y:.7f}'+']' for x,y in p)+']'
    t=replace_line(t,'щель_шеи_скругл',f'щель_шеи_скругл = extrude profile={symbolic} height=1.8')
    # Deeper oval recess, retaining at least 0.60 mm nominal lid thickness.
    t=re.sub(r'^(дорожка_проф = .*?) height=0.42$',r'\1 height=0.62',t,flags=re.M)
    # Move external gripping surface 0.40 inward, not the fork or switch engagement.
    t=t.replace('offset=[0,15.4,-9.06]','offset=[0,15.4,-8.66]')
    t=t.replace('offset=[0,15.4,-9.25]','offset=[0,15.4,-8.85]')
    t=t.replace('15.4,-9.26]','15.4,-8.86]')
    t=t.replace('at=[0,15.4,-8.34]','at=[0,15.4,-8.14]')
    levels=[(-6.38,6.30,2.90),(-6.34,6.30,2.96),(-6.28,6.30,3.26),
            (-6.20,6.30,3.86),(-6.15,6.30,4.10),(-5.95,6.30,4.10),
            (-5.82,6.30,3.92),(-5.62,6.30,3.48),(-5.42,6.30,3.04),(-5.30,6.30,2.90)]
    t=replace_line(t,'юбка_внутренняя',v46.loft('юбка_внутренняя',levels,0,15.4).strip())
    t=replace_line(t,'переход_наружный',v46.loft('переход_наружный',[
        (-8.15,11.9,4.8),(-8.02,11.2,4.5),(-7.88,9.0,3.8),(-7.70,6.8,3.06),(-7.55,6.3,2.9)],0,15.4).strip())
    t=t.replace('4.8,1.10] at=[0,15.4,-6.45]','4.8,1.40] at=[0,15.4,-6.45]')
    t=t.replace('4.8,1.20] at=[0,15.4,-6.55]','4.8,1.50] at=[0,15.4,-6.55]')
    t='\n'.join(l for l in t.splitlines() if not l.startswith('#'))+'\n'
    return '''# V52: юбка 4.10 мм / проход 3.30 мм, перекрытие 0.40 мм на сторону.
# Перемычка 2.90 мм; наружная ручка утоплена на 0.40 мм, выемка глубже на 0.20 мм.
# Вилка, X-ход, стрелки, сердца и ушко сохранены; усилие защёлкивания PETG не испытано.
# Сборка без поддержек. В _parts добавлены отламываемые опоры четырёх карманов сердец.
'''+t


def section_solid(section,height,z):return section.extrude(height).translate([0,0,z])


def choose_tips(area,count):
    safe=area
    if safe.area()<.1:raise ValueError('No printable contact area')
    x0,y0,x1,y1=safe.bounds();sites=[]
    for x in np.arange(x0+.05,x1,.20):
        for y in np.arange(y0+.05,y1,.20):
            neck=m.CrossSection.square([.40,.40],center=True).translate([float(x),float(y)])
            if (neck^safe).area()>.085:sites.append([float(x),float(y)])
    if not sites:raise ValueError('No contact sites')
    pts=np.array(sites);picked=[int(np.argmin(pts[:,0]))]
    while len(picked)<count:
        dist=np.min(np.linalg.norm(pts[:,None,:]-pts[picked][None,:,:],axis=2),axis=1)
        best=int(np.argmax(dist))
        if dist[best]<1.5:break
        picked.append(best)
    return [sites[i] for i in picked]


def supports(objects,tag,column_sites=None):
    if column_sites is None:column_sites=[(-4.3,15.2),(4.3,15.2),(0,11.0)]
    body=objects['на_столе_body_face_on_bed'].manifold
    native=objects['корпус_клевера'].manifold.rotate([180,0,0])
    shift=np.array(body.bounding_box())[:3]-np.array(native.bounding_box())[:3]
    ceiling=[float(shift[2]-1.75),3.0]
    names=['верх','право','низ','лево'];angles=[0,-90,180,90]
    lines=['# V52 PRINT ONLY: breakaway heart-pocket supports; remove before assembly.']
    allnames=[];report=[]

    inner_native=objects['карман_сердца_мест'].manifold.translate([0,-.5,0])
    for index,(name,angle) in enumerate(zip(names,angles)):
        def world(s):return s.rotate([0,0,angle]).rotate([180,0,0]).translate(shift)
        inner=world(inner_native).project().offset(-.30,quality=64)
        outer=objects['камера_каймы_'+name].manifold.rotate([180,0,0]).translate(shift).project().offset(-.15,quality=64)
        inner=inner^outer
        roof_low=section_solid(outer,.40,ceiling[0]-.60)
        roof_high=section_solid(inner,.40,ceiling[1]-.60)
        parts=[];partnames=[];columns=[]
        def add(kind,solid,definition):
            if solid.is_empty():raise ValueError((name,kind,'empty support'))
            n=f'опора_{index}_{kind}'
            if not kind.startswith('зуб'):
                z0=solid.bounding_box()[2];z1=solid.bounding_box()[5]
                forbidden=m.CrossSection()
                for height in np.linspace(max(.001,z0),z1+.20,12):
                    forbidden+=body.slice(float(height))
                allowed=solid.project()-forbidden.offset(.03,quality=32)
                solid=solid ^ allowed.extrude(z1-z0+.02).translate([0,0,z0-.01])
                lines.extend(definition(n+'_сырой'))
                lines.extend([f'{n}_маска = extrude {geom.profile_args(allowed)} height={z1-z0+.02:.8f}',
                              f'{n}_маска = translate [{n}_маска] offset=[0,0,{z0-.01:.8f}]',
                              f'{n} = intersect [{n}_сырой,{n}_маска]'])
            else:lines.extend(definition(n))
            parts.append(solid);partnames.append(n)
        # All feet are integral to their columns; V54 supplies four sites.
        for j,(x,y) in enumerate(column_sites):
            pos=np.array(world(m.Manifold.cube([.02,.02,.02]).translate([x-.01,y-.01,0])).bounding_box()).reshape(2,3).mean(axis=0)[:2]
            base=m.CrossSection.circle(2.1,48).translate(pos)^inner
            if base.area()<7:raise ValueError((name,j,'foot too small',base.area()))
            shaft=m.Manifold.cylinder(ceiling[1]-.60-.35,1.00,1.00,48).translate([*pos,.35])
            foot=section_solid(base,.40,0)
            start=.65;end=ceiling[1]-.60+.02
            cone=m.Manifold.cylinder(end-start,1.0,2.4,48).translate([*pos,start])
            keep=section_solid(inner,ceiling[1]+.1,0)
            column=(foot+shaft+cone)^keep
            def column_dsl(n):
                return [f'{n}_пятка = extrude {geom.profile_args(base)} height=0.40',
                        f'{n}_ствол = cylinder radius=1.0 height={ceiling[1]-.60-.35:.8f} segments=48 at=[{pos[0]:.8f},{pos[1]:.8f},0.35]',
                        f'{n}_раскос = cylinder radius=1.0 r2=2.4 height={end-start:.8f} segments=48 at=[{pos[0]:.8f},{pos[1]:.8f},{start:.8f}]',
                        f'{n}_предел = extrude {geom.profile_args(inner)} height={ceiling[1]+.1:.8f}',
                        f'{n}_сыр = union [{n}_пятка,{n}_ствол,{n}_раскос]',
                        f'{n} = intersect [{n}_сыр,{n}_предел]']
            add(f'колонна_{j}',column,column_dsl);columns.append([float(pos[0]),float(pos[1])])
        # Scored roof skins break/fold into pieces that can pass through the front aperture.
        # Cut only half the 0.40-mm sheet, leaving an intentional 0.20-mm web.
        cx=(outer.bounds()[0]+outer.bounds()[2])/2;cy=(outer.bounds()[1]+outer.bounds()[3])/2
        for level,roof in enumerate([roof_low,roof_high]):
            z=ceiling[level]-.60
            score=m.Manifold.cube([.65,35,.20]).translate([cx-.325,cy-17.5,z])
            score+=m.Manifold.cube([35,.65,.20]).translate([cx-17.5,cy-.325,z])
            profile=outer if level==0 else inner
            def roof_dsl(n):
                return [f'{n}_лист = extrude {geom.profile_args(profile)} height=0.40',
                        f'{n}_лист = translate [{n}_лист] offset=[0,0,{z:.8f}]',
                        f'{n}_надрез1 = box size=[0.65,35,0.20] at=[{cx:.8f},{cy:.8f},{z:.8f}]',
                        f'{n}_надрез2 = box size=[35,0.65,0.20] at=[{cx:.8f},{cy:.8f},{z:.8f}]',
                        f'{n} = difference [{n}_лист,{n}_надрез1,{n}_надрез2]']
            add(f'крыша_{level}',roof-score,roof_dsl)
            # Contact teeth touch ONLY material that begins at this ceiling, not a void.
            added=body.slice(ceiling[level]+.015)-body.slice(ceiling[level]-.015)
            target=added^parts[-1].project()

            if target.area()<.1:continue
            try:tips=choose_tips(target,6 if level==0 else 4)
            except ValueError:
                if level==0:raise ValueError((tag,name,level,target.area(),target.bounds()))
                continue
            for k,(x,y) in enumerate(tips):
                tooth=m.Manifold.cube([.40,.40,.22]).translate([x-.20,y-.20,ceiling[level]-.20])
                if (tooth^body).volume()<.001:raise ValueError('Tip does not contact body')
                add(f'зуб_{level}_{k}',tooth,lambda n:[f'{n} = box size=[0.40,0.40,0.22] at=[{x:.8f},{y:.8f},{ceiling[level]-.20:.8f}]'])
        support=m.Manifold.batch_boolean(parts,m.OpType.Add)
        # Only the small contact teeth may enter the actual part.

        n=f'отрывная_опора_сердца_{index}'
        lines.append(f'{n} = union ['+','.join(partnames)+']');allnames.append(n)
        report.append({'heart':name,'columns':columns,'contact_heights':ceiling,'volume_mm3':support.volume(),
                       'contact_mm3':(support^body).volume(),'components':len(support.decompose())})
    lines.append('опоры_сердец_v52 = union ['+','.join(allnames)+']')
    lines.append('на_столе_body_face_on_bed = union [на_столе_body_face_on_bed,опоры_сердец_v52]')
    return '\n'.join(lines)+'\n',report


def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    for tag in ['center','side']:
        text=prepare(tag);(EX/f'clover_keychain_led_v52_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v51_{tag}_parts.forma').read_text()
        plate=text+'\n'+marker+old.split(marker,1)[1]
        plate=plate.replace('offset=[32.46,47.64,9.25]','offset=[32.46,47.64,8.85]')
        initial=load(plate)
        block,report=supports(initial.scene.objects,tag)
        plate+='\n'+block
        p=EX/f'clover_keychain_led_v52_{tag}_parts.forma';p.write_text(plate)
        r=load(plate);parts=r.visible_solids()
        p.with_suffix('.3mf').write_bytes(v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V52_{tag}_{x.name}' for x in parts},f'V52 {tag} retained slider and breakaway heart supports',
            'Slider flange 4.10 / slot 3.30, nominal overlap 0.40 per side, handle inset 0.40. '
            'Body includes FOUR SACRIFICIAL HEART SUPPORTS, 3 columns with flared feet each. '
            'Scored roofs and 0.40-mm tips; remove all supports before assembly. PETG removal/retention forces unvalidated. '
            'Other overhangs including SIDE LED may still need slicer supports. No printer profile or G-code.'))
        Path(f'.arena/v52_{tag}_supports.json').write_text(json.dumps(report,indent=2))
        print(tag,'exported',len(parts),'parts',report,flush=True)

if __name__=='__main__':main()
