"""Separate V14: horizontal edge LED, internal snap, flat battery-bay roof.

All dimensions assume millimetres. This remains an unprinted mechanical
prototype; component contacts, resistor value, wire insulation, snap flex and
support removal need real-world testing. Earlier versions are not rewritten.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import make_clover_led_v11_slim as v11
import make_clover_led_v13_edge as v13
from make_clover_led_threaded_prototype import fmt, replace_block, replace_once

EXAMPLES = ROOT / 'examples'
SOURCE = v13.ASSEMBLY
SOURCE_SHA256 = '93e9402d88d95e53d4f24906ed224d63cccacb8eeb5faa7cad323538db148f49'
ELECTRONICS = v13.ELECTRONICS
ELECTRONICS_SHA256 = v13.ELECTRONICS_SHA256
ASSEMBLY = EXAMPLES / 'clover_keychain_led_v14_side.forma'
PLATE = EXAMPLES / 'clover_keychain_led_v14_side_print_plate.forma'
BUTTON = EXAMPLES / 'clover_keychain_led_v14_side_button_test.forma'
LED = EXAMPLES / 'clover_keychain_led_v14_side_led_test.forma'
SLIDER = EXAMPLES / 'clover_keychain_led_v14_side_slider_test.forma'
HOLDER = EXAMPLES / 'clover_keychain_led_v14_side_holder_test.forma'
THREAD = EXAMPLES / 'clover_keychain_led_v14_side_thread_test.forma'
REFERENCE = EXAMPLES / 'clover_v14_reference_electronics.stl'

INTRO = '''# КЛЕВЕР V14 SIDE — ОТДЕЛЬНЫЙ НЕПЕЧАТАННЫЙ ПРОТОТИП.
# LED направлен горизонтально наружу из края; защёлки — внутри корпуса.
# Потолок над отсеком и камерой сделан сплошным и плоским. Сердца подняты,
# поэтому корпус толще V13; их направление и внешний рисунок сохранены.
# Вилка ползунка с прямым основанием, ушко напротив LED, ромб глубиной 0,4 мм.
# STL выключателя — ЗОНА ХОДА, не измеренные габариты рычага!
# Резистор рядом с LED; в макете его выводы укорочены. Схема, контакты,
# номинал, пайка, изоляция и настоящая сборка не проверены. Не подключать
# батарею до проверки; сначала печатать пробники без питания.
# Гибкость внутренних защёлок, прочность, допуски и удаление поддержек не
# подтверждены печатью. Сборочную сцену с электроникой целиком НЕ печатать.
# CLI: STL рядом со сценой. GUI: STL в imports каталога данных Forma.
# Резьба собственная P3×0,8, НЕ ISO M3. Инструкция: docs/clover_v14_side.md.

'''

# Offset of the supplied low-poly holder's XY projection by 0.20 mm. Explicit
# polygon avoids enlarging the circular approximation into the heart latch.
BAY = [[3.131934,-17.939399],[3.182365,-17.925886],[6.076537,-16.727081],
 [6.121752,-16.700976],[8.607034,-14.793952],[8.643952,-14.757033],
 [10.550976,-12.271752],[10.577081,-12.226537],[11.775886,-9.332366],
 [11.789399,-9.281934],[12.198289,-6.176105],[12.2,-6.15],[12.2,12.85],
 [12.0,13.05],[-12.0,13.05],[-12.2,12.85],[-12.2,-6.15],
 [-12.198289,-6.176105],[-11.789399,-9.281934],[-11.775886,-9.332366],
 [-10.577081,-12.226537],[-10.550976,-12.271752],[-8.643952,-14.757033],
 [-8.607033,-14.793952],[-6.121752,-16.700976],[-6.076537,-16.727081],
 [-3.182365,-17.925886],[-3.131934,-17.939399],[-0.026105,-18.348289],
 [0.026105,-18.348289]]

SOCKET = '''# Небольшой гладкий литой буртик у края, без наружной скобы.
# Ось LED направлена +Y, параллельно плоскости клевера.
precision tolerance=0.006
LED_буртик_заг = cylinder radius=4.2 height=3.2 at=[0,0,0]
LED_буртик_поворот = rotate [LED_буртик_заг] angle=-90 axis=x
LED_буртик_сырой = translate [LED_буртик_поворот] offset=[0,19.15,-3.8]
# Буртик не опускается ниже плоского основания: корпус лежит на столе.
LED_граница_дна = box size=[20,20,15] at=[0,20,-7.8]
LED_буртик = intersect [LED_буртик_сырой,LED_граница_дна]
LED_крепление = difference [LED_буртик,D_вырез,камера,рез_кнопка_верх,гнездо_крышки,раструб_гнезда]
# Посадка буртика LED изнутри; выход меньше буртика, но больше линзы.
LED_камера_цил = cylinder radius=2.7 height=5.55 at=[0,0,0]
LED_камера_пов = rotate [LED_камера_цил] angle=-90 axis=x
LED_камера = translate [LED_камера_пов] offset=[0,16.3,-3.8]
LED_выход_цил = cylinder radius=2.55 height=1.0 at=[0,0,0]
LED_выход_пов = rotate [LED_выход_цил] angle=-90 axis=x
LED_выход = translate [LED_выход_пов] offset=[0,21.8,-3.8]
LED_канал = union [LED_камера,LED_выход]
# Внутренние упругие лапки с зубами за буртиком LED. Пазы отделяют их
# от окружающей стенки; упругость и монтаж необходимо испытать печатью.
LED_паз_бок_п = box size=[0.55,2.4,2.0] at=[3.65,20.0,-4.8]
LED_паз_верх_п = box size=[1.25,2.4,0.35] at=[3.05,20.0,-3.2]
LED_паз_низ_п = box size=[1.25,2.4,0.35] at=[3.05,20.0,-4.75]
LED_паз_п = union [LED_паз_бок_п,LED_паз_верх_п,LED_паз_низ_п]
LED_паз_л = mirror [LED_паз_п] plane=x keep=false
LED_пазы = union [LED_паз_п,LED_паз_л]
LED_плечо_п = box size=[0.7,2.6,1.2] at=[3.05,20.2,-4.4]
LED_зуб_п = box size=[0.5,0.6,1.2] at=[2.48,19.4,-4.4]
LED_лапка_п = union [LED_плечо_п,LED_зуб_п]
LED_лапка_л = mirror [LED_лапка_п] plane=x keep=false
LED_защёлки = union [LED_лапка_п,LED_лапка_л]
# Локальный карман для тела резистора у LED и краткий канал второго провода.
карман_резистора_у_LED = box size=[7.6,2.6,2.6] at=[5.5,16.6,-5.1]
канал_питания = box size=[1.2,1.6,1.2] at=[9.8,16.55,-4.4]
precision mode=legacy tolerance=0.06
'''

ELECTRONIC = '''# Исходный LED без подрезки выводов повернут наружу по +Y.
граница_LED_STL = box size=[8,8,15] at=[0,16.109,-5.5]
LED_STL = intersect [электроника_STL,граница_LED_STL]
LED_центр = translate [LED_STL] offset=[0,-16.109,0]
LED_поворот = rotate [LED_центр] angle=-90 axis=x
макет_LED = translate [LED_поворот] offset=[0,20.8,-3.8]
color макет_LED #82dc87 material=plastic rough=0.28
# Сохраняем исходную сетку резистора; показаны укороченные выводы для примера.
граница_резистора_STL = box size=[2.4,2.4,16.2] at=[14.51017,0,-5.1]
резистор_STL = intersect [электроника_STL,граница_резистора_STL]
резистор_центр = translate [резистор_STL] offset=[-14.51017,0,-3]
резистор_пов = rotate [резистор_центр] angle=90 axis=y
макет_резистора_целый = translate [резистор_пов] offset=[5.5,16.6,-3.8]
граница_выводов_резистора = box size=[7.9,4,4] at=[5.85,16.6,-5.8]
макет_резистора = intersect [макет_резистора_целый,граница_выводов_резистора]
hide макет_резистора_целый
color макет_резистора #e5b990 rough=0.55
# Две короткие прямые условные жилы ВНУТРИ отсека. Концы у батарейного
# отсека оставлены неподключёнными: реальные контакты и полярность неизвестны.
провод_черный_цил = cylinder radius=0.3 height=2.7 at=[0,0,0]
провод_черный_пов = rotate [провод_черный_цил] angle=-90 axis=x
макет_провод_черный = translate [провод_черный_пов] offset=[-1.9,13.2,-3.8]
провод_красный_цил = cylinder radius=0.3 height=3.4 at=[0,0,0]
провод_красный_пов = rotate [провод_красный_цил] angle=-90 axis=x
макет_провод_красный = translate [провод_красный_пов] offset=[9.8,13.2,-3.8]
color макет_провод_черный #32343b
color макет_провод_красный #cf4d43
# Не показывать свободные концы как готовую электросхему.
hide макет_провод_черный
hide макет_провод_красный
'''


def assembly_content(source: str) -> str:
    text = INTRO + source[source.index('param slider_pos='):]
    def rep(a: str, b: str):
        nonlocal text
        text = replace_once(text, a, b)
    rep('корпус_середина = extrude profile=контур height=10.42', 'корпус_середина = extrude profile=контур height=13.02')
    rep('корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,2.9]', 'корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,5.5]')
    for d in ('верх','право','низ','лево'):
        for stem in ('рез_кнопка_','гребень_','полки_'):
            name=stem+d
            rep(f'{name} = translate [{name}] offset=[0,0,-1]', f'{name} = translate [{name}] offset=[0,0,1.6]')
        name='пружина_'+d+'_мест'
        rep(f'{name} = translate [{name}] offset=[0,0,-1]', f'{name} = translate [{name}] offset=[0,0,1.6]')
    rep('сердце_мест = translate [сердце_мест] offset=[0,0,-1]', 'сердце_мест = translate [сердце_мест] offset=[0,0,1.6]')
    # The lower heart's inner clicker foot is closest to the new battery roof.
    # Shorten only its Y depth by 0.2 mm for a real CAD margin, retaining the
    # same ridge engagement. Flex, fatigue and FDM tolerance remain untested.
    old=v11.line(text,'ножка_щелчка_проф = extrude ')
    rep(old,old.replace('height=1.6','height=1.4')+'\n# V14: глубина внутренней ножки 1,4 мм для зазора до потолка отсека.')
    text=replace_once(text, '# Посадка 24,5 мм (+0,25 на сторону), дно -6,50, потолок +0,25.\n# Упрощённая круглая форма немного больше низкополигонального STL.',
                      '# Контур STL отсека с отступом 0,20 мм, дно −6,51, ровный потолок +0,25.')
    i=text.index('D_прямой = box ');j=text.index('\n\n# Внутренняя камера',i)
    text=text[:i] + f'профиль_отсека = extrude profile={fmt(BAY)} height=6.76\nD_вырез = translate [профиль_отсека] offset=[0,0,-6.51]' + text[j:]
    rep('# Округлённая зона 21,6×5,3×6 мм; два локальных прохода защёлок',
        '# Округлённая зона 21,6×5,3×6,85 мм; два локальных прохода защёлок')
    old=v11.line(text,'камера_профиль = extrude ')
    rep(old,replace_once(old,'height=6.0','height=6.85'))
    # Delete obsolete V13 cut-tools rather than leave visible floating solids.
    text=replace_block(text,'# Заготовка канала под листочками', '# ПАРНАЯ НЕСТАНДАРТНАЯ', '')
    old=v11.line(text,'корпус_пазы = difference ')
    # Old lightening formed a large sealed void immediately above the new roof.
    # Filling it makes the roof solid and avoids an inaccessible internal bridge.
    rep(old,old.replace(',лицевой_канал','').replace(',облегчение_без_защиты','')+'\nhide облегчение_без_защиты')
    rep('кольцо_ушка = translate [кольцо_ушка_масштаб] offset=[0,-23.5,2.05]', 'кольцо_ушка = translate [кольцо_ушка_масштаб] offset=[0,-23.5,3.35]')
    rep('мостик_ушка = box size=[4.5,3.1,3.2] at=[0,-19.55,-3.9] round=0.35 detail=3', 'мостик_ушка = box size=[4.5,3.1,3.2] at=[0,-19.55,-2.6] round=0.35 detail=3')
    rep('# Z=-2,30 совпадает с серединой основного корпуса (-7,8...+3,2).', '# Z=-1,00 совпадает с серединой основного корпуса (-7,8...+5,8).')
    text=replace_block(text,'# LED на прежнем конце ушка.', 'корпус_клевера = union [корпус_черновик,ушко,LED_крепление', SOCKET)
    rep('# «лицевой_канал»; проводка на этом участке и её изоляция не проверены.',
        '# переключателя; проводка и её изоляция требуют отдельной проверки.')
    rep('корпус_клевера = difference [корпус_клевера,D_вырез,камера,карман_резистора,LED_канал,каналы_проводов]',
        '''# Локальное гнездо LED и резистора не пересекают потолок отсека.
корпус_клевера = difference [корпус_клевера,D_вырез,камера,LED_канал,карман_резистора_у_LED,канал_питания,LED_пазы]
корпус_клевера = union [корпус_клевера,LED_защёлки]
# Сплошной плоский потолок 0,8 мм над ВСЕЙ проекцией отсека и камеры.
потолок_отсек_проф = extrude profile=''' + fmt(BAY) + ''' height=0.8
потолок_отсек = translate [потолок_отсек_проф] offset=[0,0,0.25]
потолок_камера_черн = translate [рычаг_камера] offset=[0,0,6.85]
потолок_граница = box size=[50,50,0.8] at=[0,0,0.25]
потолок_камера = intersect [потолок_камера_черн,потолок_граница]
потолок_сплошной = union [потолок_отсек,потолок_камера]
корпус_клевера = union [корпус_клевера,потолок_сплошной]''')
    rep('ромб_ушка = translate [ромб_ушка] offset=[0,0,-1.10]', 'ромб_ушка = translate [ромб_ушка] offset=[0,0,0.20]')
    rep('# Каналы местами дают мелкую внутреннюю выемку в крышке; целостность проверить.\nкрышка_клевера = difference [крышка_пластина,каналы_проводов]', 'крышка_клевера = translate [крышка_пластина] offset=[0,0,0]')
    rep('import file=clover_v13_reference_electronics.stl', 'import file=clover_v14_reference_electronics.stl')
    text=replace_block(text,'# Точный исходный LED скрыт с прямыми выводами;', '# ----------------------- СБОРКА / РАЗНЕСЕНИЕ', ELECTRONIC)
    return text


def start(assembly: str, title: str) -> list[str]:
    return v11.start(assembly, title)


def plate_content(assembly: str) -> str:
    lines = start(assembly, '# V14: 13 отдельных печатных деталей; электроника не экспортируется.\n')
    lines.extend(('на_столе_корпус = translate [корпус_клевера] offset=[27,30,7.8]',
                  'на_столе_крышка = translate [крышка_клевера] offset=[78,32,7.7]',
                  'на_столе_ползунок = translate [ползунок] offset=[75,44.2,9.25]',
                  'на_столе_винт1 = translate [винт_левый] offset=[105.6,58,7.7]',
                  'на_столе_винт2 = translate [винт_правый] offset=[79.4,58,7.7]'))
    for (direction, _, _, color), (x, y) in zip(v11.KEYS, ((110,14),(130,14),(110,35),(130,35))):
        lines.extend((f'печать_сердце_{direction}_низ = rotate [сердце_мест] angle=180 axis=x',
                      f'на_столе_сердце_{direction} = translate [печать_сердце_{direction}_низ] offset=[{x},{y+v11.HEART_Y},7.25]',
                      f'color на_столе_сердце_{direction} {color} rough=0.58'))
    for (direction, _, _, _), (x, y) in zip(v11.KEYS, ((110,55),(130,55),(110,63),(130,63))):
        lines.extend((f'печать_пружина_{direction}_низ = rotate [пружина_{direction}_мест] angle=180 axis=x',
                      f'на_столе_пружина_{direction} = translate [печать_пружина_{direction}_низ] offset=[{x+.33},{y+15.6},4.6]',
                      f'color на_столе_пружина_{direction} #a9c6b0 rough=0.65'))
    return '\n'.join(lines) + '\n'


def button_content(assembly: str) -> str:
    lines = start(assembly, '# V14: часть корпуса, сердце и пружина с ответным скосом.\n')
    lines.extend(('граница_пробника = box size=[23.6,19.2,7.5] at=[0,13.5,-1.7]',
                  'фрагмент_пробника = intersect [корпус_клевера,граница_пробника]',
                  'на_столе_фрагмент = translate [фрагмент_пробника] offset=[14,-2.5,1.7]',
                  'сердце_пробник_низ = rotate [лист_верх] angle=180 axis=x',
                  f'на_столе_сердце = translate [сердце_пробник_низ] offset=[44,{11+v11.HEART_Y},7.25]',
                  'пружина_пробник_низ = rotate [пружина_верх] angle=180 axis=x',
                  'на_столе_пружина = translate [пружина_пробник_низ] offset=[44.33,41,4.6]'))
    return '\n'.join(lines) + '\n'


def led_content(assembly: str) -> str:
    lines = start(assembly, '# V14: фрагмент с внутренним гнездом и условный калибр LED.\n')
    lines.extend(('граница_LED_теста = box size=[32,11,13.6] at=[0,19.5,-7.8]',
                  'фрагмент_LED_теста = intersect [корпус_клевера,граница_LED_теста]',
                  'на_столе_LED_фрагмент = translate [фрагмент_LED_теста] offset=[16,-13,7.8]',
                  '# Калибр: упрощённый LED Ø5 мм, буртик Ø5,2×2 мм; НЕ настоящий компонент.',
                  'precision tolerance=0.006',
                  'калибр_LED = lathe points=[[0,0],[2.6,0],[2.6,2],[2.5,2],[2.47,2.5],[2.4,4],[2.3,6],[2.1,8],[1.5,9],[0.65,9.4],[0,9.5]]',
                  'precision mode=legacy tolerance=0.06',
                  'на_столе_LED_калибр = translate [калибр_LED] offset=[34,9,0]'))
    return '\n'.join(lines) + '\n'


def slider_content(assembly: str) -> str:
    import make_clover_led_v12_centered as v12
    return v12.slider_content(assembly).replace('# V12:', '# V14:', 1)


def holder_content(assembly: str) -> str:
    text = v13.holder_content(assembly).replace('# V13:', '# V14:', 1)
    return replace_once(text, 'hide зажим_LED\n', '')


def outputs() -> dict[Path, str]:
    source = SOURCE.read_bytes()
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError('Pinned V13 assembly changed')
    assembly = assembly_content(source.decode('utf-8'))
    thread = v11.thread_content().replace('# V11 ОПЫТНАЯ:', '# V14 ОПЫТНАЯ:', 1)
    return {ASSEMBLY: assembly, PLATE: plate_content(assembly), BUTTON: button_content(assembly),
            LED: led_content(assembly), SLIDER: slider_content(assembly), HOLDER: holder_content(assembly),
            THREAD: thread}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='compare generated files without rewriting')
    args = parser.parse_args()
    stl = ELECTRONICS.read_bytes()
    if hashlib.sha256(stl).hexdigest() != ELECTRONICS_SHA256:
        raise ValueError('Supplied electronics changed')
    ok = True
    for path, content in {**outputs(), REFERENCE: stl}.items():
        expected = content if isinstance(content, bytes) else content.encode('utf-8')
        if args.check:
            good = path.is_file() and path.read_bytes() == expected
            ok &= good
            print(('Up to date: ' if good else 'Out of date: ') + str(path))
        else:
            path.write_bytes(expected)
            print('Wrote', path)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
