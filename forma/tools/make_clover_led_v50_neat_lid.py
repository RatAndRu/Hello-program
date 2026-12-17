#!/usr/bin/env python3
"""V50 lid-only cleanup: finer stamp frame, rounded slot and swept handle recess.
Arrow positions and the entire slider are deliberately unchanged.
"""
from pathlib import Path
import sys,re,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v49_side_printable as v49
EX=v49.EX;load=v49.load;m=v49.m
geom=v49.v45.geom
RADIUS=.22

def round_rect(w,d):
    return m.CrossSection.square([w-2*RADIUS,d-2*RADIUS],center=True).offset(RADIUS,quality=48)

def symbolic_slot_profile():
    pts=round_rect(7.5,1.8).to_polygons()[0]
    # Only straight length changes with the existing derived fork/slider parameters.
    return '['+','.join('['+f'{x:.7f}'+('+' if x>0 else '-')+'(ширина_прохода_Y-7.5)/2,'+f'{y:.7f}'+']' for x,y in pts)+']'

def prepare(tag):
    t=(EX/f'clover_keychain_led_v49_{tag}.forma').read_text()
    ring=m.CrossSection.circle(9.10,256)-m.CrossSection.circle(8.90,256)
    t,n=re.subn(r'^рамка_клейма_проф = .*$',lambda _:f'рамка_клейма_проф = extrude {geom.profile_args(ring)} height=0.36',t,flags=re.M)
    assert n==1
    primary='щель_защёлок = box size=[9.2,3.5,1.8] at=[0,15.4,-7.9]'
    assert primary in t
    t=t.replace(primary,f'щель_защёлок_скругл = extrude {geom.profile_args(round_rect(9.2,3.5))} height=1.8\nщель_защёлок = translate [щель_защёлок_скругл] offset=[0,15.4,-7.9]')
    secondary='щель_шеи_Y = box size=[ширина_прохода_Y,1.8,1.8] at=[switch_x,14.5,-7.9]'
    assert secondary in t
    t=t.replace(secondary,f'щель_шеи_скругл = extrude profile={symbolic_slot_profile()} height=1.8\nщель_шеи_Y = translate [щель_шеи_скругл] offset=[switch_x,14.5,-7.9]')
    # The major concave step gets an internal R0.22 blend without reducing passage.
    corner=m.CrossSection.square([RADIUS,RADIUS]).translate([4.6,15.4])-m.CrossSection.circle(RADIUS,48).translate([4.6+RADIUS,15.4+RADIUS])
    marker='щель = union [щель_защёлок,щель_шеи_Y]'
    t=t.replace(marker,f'щель_переход = extrude {geom.profile_args(corner)} height=1.8\nщель_переход = translate [щель_переход] offset=[0,0,-7.9]\nщель = union [щель_защёлок,щель_шеи_Y,щель_переход]')
    # Use the actual outer handle and its upper transition footprint, not an arbitrary
    # large ellipse. Two translated sections and a hull track any configured X travel.
    pts=json.loads(re.search(r'^ручка_овал = extrude profile=(\[.*?\]) height',t,re.M)[1])
    transition=v49.v48.v47.v46.oval(11.9,4.8,0,0)
    nominal=(m.CrossSection([pts])+m.CrossSection([transition])).hull()
    outline=nominal.offset(.20,quality=96)
    a=t.index('дорожка_проф =');b=t.index('\n',t.index('дорожка = translate',a))
    road=f'дорожка_проф = extrude {geom.profile_args(outline)} height=0.42\n'
    road+='дорожка_лев = translate [дорожка_проф] offset=[-half_ход_ползунка,15.4,-7.72]\n'
    road+='дорожка_прав = translate [дорожка_проф] offset=[half_ход_ползунка,15.4,-7.72]\n'
    road+='дорожка = hull objects=[дорожка_лев,дорожка_прав]\n'
    # Clip only the unused protruding lower-right slot corner to the same oval
    # envelope; the fork is already inset within this envelope in every X position.
    road+=f'огибающая_прохода_проф = extrude {geom.profile_args(nominal)} height=1.8\n'
    road+='огибающая_прохода_л = translate [огибающая_прохода_проф] offset=[-half_ход_ползунка,15.4,-7.9]\n'
    road+='огибающая_прохода_п = translate [огибающая_прохода_проф] offset=[half_ход_ползунка,15.4,-7.9]\n'
    road+='огибающая_прохода = hull objects=[огибающая_прохода_л,огибающая_прохода_п]\n'
    road+='щель = intersect [щель,огибающая_прохода]'
    t=t[:a]+road+t[b:]
    t='\n'.join(l for l in t.splitlines() if not l.startswith('#'))+'\n'
    return '''# V50: рамка клейма шириной 0.20 мм, R8.90..9.10.
# Проход слайдера скруглён R0.22, выемка построена по ходу ручки с зазором 0.20 мм.
# Стрелки не двигались; стандартный зазор выемка—стрелки не менее 1.20 мм.
# Слайдер и остальные детали V49 сохранены. SIDE без поддержек не сертифицирован.
'''+t

def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    for tag in ['center','side']:
        t=prepare(tag);(EX/f'clover_keychain_led_v50_{tag}.forma').write_text(t)
        old=(EX/f'clover_keychain_led_v49_{tag}_parts.forma').read_text()
        plate=t+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v50_{tag}_parts.forma';p.write_text(plate)
        parts=load(plate).visible_solids()
        p.with_suffix('.3mf').write_bytes(v49.v45.v33.exp.v20.make_3mf(parts,
            {x.name:f'V50_{tag}_{x.name}' for x in parts},f'V50 {tag} rounded slot and separated arrow engraving',
            'Lid only: 0.20-mm stamp ring, R0.22 slot corners, swept handle recess with 0.20-mm clearance. '
            'Arrows unmoved; standard recess-to-arrow gap at least 1.20 mm. Slider unchanged. '
            'SIDE support-free printing and PETG snap retention remain unvalidated. No printer profile or G-code.'))
        print(tag,'exported',len(parts),'parts',flush=True)

if __name__=='__main__':main()
