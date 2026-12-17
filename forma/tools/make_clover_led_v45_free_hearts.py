#!/usr/bin/env python3
"""V45: captive free-travel hearts, no coils/fixed detents; skirt slider and framed stamp.
Thickness is deliberately unchanged unless an independently checked electronics layout permits reduction.
"""
from pathlib import Path
import sys,re,json
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v33_no_support as v33
import make_clover_led_v25_vine as geom
import manifold3d as m
EX=ROOT/'examples'
HEARTS=['лист_'+n for n in ['верх','право','низ','лево']]


def replace_profile(text,name,transform):
    pattern=r'^('+re.escape(name)+r' = extrude )profile=(\[.*?\])( height=.*)$'
    match=re.search(pattern,text,re.M)
    assert match,name
    pts=transform(json.loads(match[2]))
    return text[:match.start()]+match[1]+'profile='+json.dumps(pts,separators=(',',':'))+match[3]+text[match.end():]


def remove_objects(text,names):
    """Drop definitions and every membership reference, not tiny hidden substitute solids."""
    result=[]
    for line in text.splitlines():
        name=line.split(' = ',1)[0]
        if name in names or line.startswith('hide ') and line[5:] in names:continue
        # Only the first [..] of an operation is an object list. Never rewrite coordinates/profiles.
        if re.match(r'\S+ = (union|difference|intersect|hull|translate|rotate|scale|simplify) ',line):
            hit=re.search(r'\[([^\[\]]*)\]',line)
            if hit:
                members=[x.strip() for x in hit[1].split(',')]
                if any(x in names for x in members):
                    members=[x for x in members if x not in names]
                    if not members:continue
                    line=line[:hit.start()]+'['+','.join(members)+']'+line[hit.end():]
                    if len(members)==1 and (' = union ' in line or ' = difference ' in line):
                        line=line.replace(' = union ',' = translate ').replace(' = difference ',' = translate ')+' offset=[0,0,0]'
        result.append(line)
    return '\n'.join(result)+'\n'


def prepare(tag):
    text=(EX/f'clover_keychain_led_v44_{tag}.forma').read_text()
    # Remove the complete physical coil chain, both shallow and deep spring-pocket cuts,
    # the fixed click teeth, and their V44 backing walls. Keep the moving heart leg.
    names=set()
    for line in text.splitlines():
        name=line.split(' = ',1)[0]
        if name.startswith(('виток_','нога_','пружины_','колодец_гармошки_','колодец_винта_',
                            'колодцы_винтов','глубокие_колодцы_','стенка_щелчка_',
                            'зацеп_корпус_','стенка_опоры_щелчка','основание_опоры_щелчка',
                            'опора_щелчка_мест','усиление_зацепа_','усиление_щелчков')):
            names.add(name)
    names.update(['лапка_л','лапка_л_проф','лапка_л_поворот','лапка_п','лапка_п_проф','лапка_п_поворот',
                  'вилка_основание','вилка_шея','вилка_стойка','вилка_связь'])
    text=remove_objects(text,names)
    text=text.replace('паз_щелчка','выемка_ножки')
    text=text.replace('heart_lift=0 min=0 max=12 step=12 label="Поднять сердца для обзора 3 ножек"', 'heart_lift=0 min=0 max=12 step=12 label="Поднять сердца для обзора ножки"')
    text=text.replace('сердце_узла_без_скоб = union', 'разгрузка_мысика = box size=[0.50,1.0,0.32] at=[0,4.70,3.24]\nсердце_оболочка = difference [сердце_оболочка,разгрузка_мысика]\nсердце_узла_без_скоб = union')
    # Enlarge only the cap and captive flange; do not scale the leg or move its pocket.
    for name in ['сердце_низ_тело','сердце_низ_фаска','сердце_скос_заг']:
        text=replace_profile(text,name,lambda p:[[round(x*1.015,7),round(y*1.015,7)] for x,y in p])
    text=text.replace('кайма_заг = scale [кайма_заг] factor=[1.10,1.10,1]',
                      'кайма_заг = scale [кайма_заг] factor=[1.12,1.12,1]')
    text=text.replace('кайма_фаска = scale [кайма_фаска] factor=[1.05,1.05,1]',
                      'кайма_фаска = scale [кайма_фаска] factor=[1.07,1.07,1]')
    # The fork is broad all the way down to the handle, not sitting on a narrow stem.
    marker='вилка = union [вилка_мост,вилка_ствол_л,вилка_ствол_п]'
    assert marker in text
    text=text.replace(marker,'''вилка_монолит = box size=[fork_span,1.6,2.93] at=[switch_x,14.5,-8.03]
вилка = union [вилка_монолит,вилка_мост,вилка_ствол_л,вилка_ствол_п]
юбка_основная = box size=[9.2+2*half_ход_ползунка+0.9,4.4,0.8] at=[0,15.4,-6.35] round=0.20 detail=4
юбка_вилки = box size=[fork_span+4*half_ход_ползунка+1.4,2.7,0.8] at=[switch_x,14.5,-6.35] round=0.20 detail=4
юбка_ползунка = union [юбка_основная,юбка_вилки]''')
    text=text.replace('ползунок_мест = union [ручка_очищ,вилка]',
                      'ползунок_мест = union [ручка_очищ,вилка,юбка_ползунка]')
    text=text.replace('ширина_прохода_Y = derive 2.0 + 2 * half_ход_ползунка + 0.8',
                      'ширина_прохода_Y = derive fork_span + 2 * half_ход_ползунка + 0.5')
    # Both lid stamps have the same orientation relative to the slider opening.
    text=text.replace('клеймо_поворот = rotate [клеймо_профиль] angle=180 axis=z\n','')
    text=text.replace('клеймо = translate [клеймо_поворот]','клеймо = translate [клеймо_профиль]')
    stamp='клеймо = translate [клеймо_профиль] offset=[0,0,-7.71]'
    ring=m.CrossSection.circle(8.3,192)-m.CrossSection.circle(7.85,192)
    text=text.replace(stamp,stamp+f'\nрамка_клейма_проф = extrude {geom.profile_args(ring)} height=0.36\n'
                      'рамка_клейма = translate [рамка_клейма_проф] offset=[0,0,-7.71]\n'
                      'клеймо = union [клеймо,рамка_клейма]')
    if tag=='center':
        # 0.80 mm ring, matching the narrow end of the 0.80..1.15 mm separator grooves.
        text=replace_profile(text,'канавка_LED_наруж',lambda p:[[round(x*3.85/3.75,7),round(y*3.85/3.75,7)] for x,y in p])
        text=replace_profile(text,'LED_пояс_наруж',lambda p:[[round(x*3.95/3.85,7),round(y*3.95/3.85,7)] for x,y in p])
    else:
        # The reference STL flange begins at Y~21.0; place rear clip teeth just behind it.
        for marker in [
            'LED_пазы = translate [LED_пазы_1] offset=[0,0,-1.9]',
            'LED_защёлки = translate [LED_защёлки_1] offset=[0,0,-1.9]',
            'усиление_LED_сыр = translate [корни_LED_1] offset=[0,0,-1.9]']:
            assert marker in text,marker
            obj=marker.split(' = ')[0]
            text=text.replace(marker,marker+f'\n{obj} = translate [{obj}] offset=[0,1.0,0]',1)
    # Parametric sweep clearance for the continuous skirt and broad fork; cut at the end
    # so no older V44 root fill can close it again.
    end=text.index('крышка_клевера = translate [крышка_клевера] offset=[0,0,-explode]')
    block='''
# V45: юбка установлена изнутри до закрытия крышки; упругих удерживающих лапок нет.
направляющая_юбки_а = box size=[9.2+4*half_ход_ползунка+1.3,4.8,1.10] at=[0,15.4,-6.45] round=0.20 detail=4
направляющая_юбки_б = box size=[fork_span+6*half_ход_ползунка+1.8,3.1,1.10] at=[switch_x,14.5,-6.45] round=0.20 detail=4
направляющая_юбки = union [направляющая_юбки_а,направляющая_юбки_б]
проход_монолита = box size=[fork_span+2*half_ход_ползунка+0.5,2.0,2.5] at=[switch_x,14.5,-7.9]
корпус_клевера = difference [корпус_клевера,направляющая_юбки,проход_монолита ,зазор_каймы_у_ушка]
'''
    block='зазор_каймы_у_ушка = box size=[5.0,0.65,0.45] at=[0,'+('20.15' if tag=='center' else '-20.15')+',1.90]\n'+block
    text=text[:end]+block+text[end:]
    # Remove obsolete version-history comments rather than claiming springs are preserved.
    text='\n'.join(l for l in text.splitlines() if not l.startswith('#'))+'\n'
    return '''# V45: сердца без пружин и неподвижных зацепов; свободный ход без возврата.
# Видимый контур сердец +1.5%, кайма 1.12 вместо 1.10. Ножки и выемки сохранены.
# Слайдер: сплошная юбка и монолитный корень вилки, монтаж изнутри до крышки.
# Толщина 12/11.8 мм сохранена: электроника и минимальные стенки не сжимаются.
# CENTER кольцо LED 0.80 мм; логотип с круговой рамкой, ориентация одинакова.
# Ушко V43 не изменено. Печатные испытания и расчёт прочности не выполнены.
'''+text


def main():
    marker='# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------'
    for tag in ['center','side']:
        text=prepare(tag)
        (EX/f'clover_keychain_led_v45_{tag}.forma').write_text(text)
        old=(EX/f'clover_keychain_led_v44_{tag}_parts.forma').read_text()
        plate=text+'\n'+marker+old.split(marker,1)[1]
        p=EX/f'clover_keychain_led_v45_{tag}_parts.forma';p.write_text(plate)
        r=v33.load(plate);o=r.scene.objects;parts=r.visible_solids()
        p.with_suffix('.3mf').write_bytes(v33.exp.v20.make_3mf(parts,{x.name:f'V45_{tag}_{x.name}' for x in parts},
            f'V45 {tag} captive free-travel hearts and skirt slider',
            'No coils or fixed heart detents; no automatic return. Enlarged heart caps and rims. '
            'Slider installs from inside before lid; continuous retaining skirt, broad fork root. '
            'Framed stamp; matched orientation. V43 ear unchanged. Thickness deliberately retained. '
            'No strength, force, fatigue or support-free certification; no printer profile or G-code.'))
        print(tag,'solids',len(parts),'body components',len(o['корпус_клевера'].manifold.decompose()),flush=True)
        for n in HEARTS+['ползунок']:
            a=o[n].manifold
            print(n,'components',len(a.decompose()),'body clash',(a^o['корпус_клевера'].manifold).volume(),flush=True)
        print('slider lid clash',(o['ползунок'].manifold^o['крышка_клевера'].manifold).volume(),flush=True)

if __name__=='__main__':main()
