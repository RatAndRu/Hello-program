"""Create a centered-slider V12 without modifying V10 or V11.

The switch in the supplied STL is a travel envelope, not a measured lever.
The provisional lever in this CAD is an adjustable *assumption*. The STL is
interpreted in millimeters. The LEDs shown have their tips virtually clipped;
no wiring, insulation, real fit, strength, assembly or print is certified.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import make_clover_led_v11_slim as v11  # noqa: E402
from make_clover_led_threaded_prototype import replace_once, replace_block  # noqa: E402

EXAMPLES = ROOT / "examples"
SOURCE = v11.ASSEMBLY
SOURCE_SHA256 = "ee1725ae6c3158099e427be3af06f30f5f704a221c5d7f89e2fec29e36764956"
V10 = v11.SOURCE
V10_SHA256 = v11.SOURCE_SHA256
ELECTRONICS = v11.ELECTRONICS
ELECTRONICS_SHA256 = v11.ELECTRONICS_SHA256
REFERENCE = EXAMPLES / "clover_v12_reference_electronics.stl"
ASSEMBLY = EXAMPLES / "clover_keychain_led_v12_centered.forma"
PLATE = EXAMPLES / "clover_keychain_led_v12_centered_print_plate.forma"
BUTTON = EXAMPLES / "clover_keychain_led_v12_centered_button_test.forma"
SLIDER = EXAMPLES / "clover_keychain_led_v12_centered_slider_test.forma"
LED = EXAMPLES / "clover_keychain_led_v12_centered_led_test.forma"
HOLDER = EXAMPLES / "clover_keychain_led_v12_centered_holder_test.forma"
THREAD = EXAMPLES / "clover_keychain_led_v12_centered_thread_test.forma"
RESISTOR = EXAMPLES / "clover_keychain_led_v12_centered_resistor_test.forma"
KEYS = v11.KEYS

INTRO = '''# КЛЕВЕР V12: ЦЕНТРАЛЬНЫЙ ПОЛЗУНОК И МЕСТО ДЛЯ РЕЗИСТОРА.
# Сборочную сцену с электроникой НЕ печатать целиком: используйте раскладки.
# STL принят в мм без физического обмера. Отсек и резистор взяты из STL;
# показанный в STL габарит выключателя — ЗОНА ХОДА, а не размер рычажка.
# Рычажок здесь УСЛОВНЫЙ; его ширину, положение, остальные размеры и ход
# необходимо измерить. Начальные параметры — предположения, не замеры.
# В сборочном макете прямые концы ножек LED виртуально укорочены. Проводка, пайка,
# допуски изгиба и электрическая изоляция не спроектированы и не проверены.
# Не ставить батарейку до отдельной проверки реальных деталей и электросхемы.
# Все подвижные и упругие детали — прототип, сборка/печать не проверены.
# Резьба печатная P3×0,8, НЕ ISO M3. Инструкция: docs/clover_v12_centered.md.
# Для сборки: STL рядом со сценой для CLI; для GUI положить его в imports.

'''


def checked_text(path: Path, digest: str) -> str:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Pinned source has changed: {path}")
    return data.decode("utf-8")


def assembly_content(source: str, v10: str) -> str:
    text = INTRO + source[source.index("param slider_pos="):]
    text = replace_once(
        text,
        'param slider_pos=0 min=-0.6 max=0.6 step=0.6 label="Ползунок: положение (макет)" unit="мм"',
        'param slider_pos=0 min=-1 max=1 step=0.1 label="Ползунок: доля условного хода"',
    )
    text = replace_once(text, "switch_x = derive 3.5", '''# Это параметры УСЛОВНОГО рычага, не измерения; X — середина его хода.
param switch_x=3.5 min=3.3 max=3.7 step=0.1 label="X середины хода рычага (измерить)" unit="мм"
param switch_width=1.0 min=0.6 max=1.8 step=0.1 label="Ширина рычажка (измерить)" unit="мм"
param switch_stroke=2.0 min=0.2 max=2.4 step=0.1 label="Полный ход рычажка (измерить)" unit="мм"
fork_slot = derive switch_width + 0.4
fork_span = derive fork_slot + 3.2
fork_left = derive switch_x - fork_slot / 2 - 0.8
fork_right = derive switch_x + fork_slot / 2 + 0.8''')
    text = replace_once(text, "preset left slider_pos=-0.6", "preset left slider_pos=-1")
    text = replace_once(text, "preset right slider_pos=0.6", "preset right slider_pos=1")
    text = replace_once(text, "drive_pos = derive -slider_pos\nswitch_pos = derive -slider_pos * 5 / 6", '''# Условный симметричный ход ограничен 3-мм STL-зоной и switch_stroke:
# при несоответствии измерений геометрию надо пересмотреть, а не доверять
# автоматическому ограничению. Это не физическая контактная симуляция.
switch_offset = derive abs(switch_x - 3.5)
switch_stroke_cap = derive 3 - switch_width - 2 * switch_offset
half_ход_рычага = derive min(switch_stroke, switch_stroke_cap) / 2
half_ход_ползунка = derive half_ход_рычага + 0.2
# По 0,1 мм до локальных торцов прохода в крайних условных положениях.
stop_width = derive 1.8 + 2 * half_ход_ползунка
drive_pos = derive -slider_pos * half_ход_ползунка
switch_pos = derive -slider_pos * half_ход_рычага''')
    text = replace_once(text, "lamp_level = derive (slider_pos + 0.6) * 0.65 / 1.2",
                        "lamp_level = derive (slider_pos + 1) * 0.65 / 2")

    # The resistor sits above the flat STL holder and next to the LED. Raising
    # the LED by 1.6 mm creates a 2.4-mm-high crosswise pocket without making
    # the main body thicker. The upper opening is now constant radius 2.85.
    text = replace_once(text, "LED_сквозное = cylinder radius=2.62 r2=2.56 height=1.50 at=[0,0,2.75]",
                        "LED_сквозное = cylinder radius=2.85 height=1.50 at=[0,0,2.75]")
    text = replace_once(text, "LED_буртик_вырез = cylinder radius=2.85 height=2.61 at=[0,0,0.24]", '''LED_буртик_вырез = cylinder radius=2.85 height=2.61 at=[0,0,0.24]
# Над отсеком и рядом с LED — карман для исходного резистора с выводами.
# Размеры бокса 16,6×2,4×2,4 мм, не проект проводки и не изоляция.
карман_резистора = box size=[16.6,2.4,2.4] at=[0,3.5,0.0]''')
    text = replace_once(text, "балка_LED_п = box size=[1.6,1.8,3.95] at=[3.6,0,0.25]",
                        "балка_LED_п = box size=[1.6,1.8,2.35] at=[3.6,0,1.85]")
    text = replace_once(text, "зуб_LED_п_проф = extrude profile=[[2.8,0.25],[2.4,0.5],[2.4,0.75],[4.4,0.75],[4.4,0.25]] height=1.8",
                        "зуб_LED_п_проф = extrude profile=[[2.8,1.85],[2.4,2.1],[2.4,2.35],[4.4,2.35],[4.4,1.85]] height=1.8")
    text = replace_once(text, "корпус_клевера = difference [корпус_клевера,D_вырез,камера]",
                        "корпус_клевера = difference [корпус_клевера,D_вырез,камера,карман_резистора]")
    # Two local cutouts in the original partition, not V9's removed regions.
    # The snap-foot passage varies with the provisional/observed stroke. Its
    # ends are tentative stops, with 0.1 mm to each nominal animated extreme.
    text = replace_once(text, "проход_лапки_ползунка = box size=[3.8,2.6,1.7] at=[7.7,17.45,-6.6]",
                        "# Ограничители хода условные, их прочность и совместимость не проверены.\n"
                        "проход_лапки_ползунка = box size=[stop_width,2.2,1.7] at=[0.8,17.0,-6.6]")
    text = replace_once(text, "проход_шеи_ползунка = box size=[6.4,0.9,1.3] at=[3.5,16.5,-6.6]",
                        "проход_шеи_ползунка = box size=[3.6,0.9,1.3] at=[0,16.5,-6.6]")
    # V10's slot, handle outline, engraved track and two arrows are centered.
    text = replace_once(text, "щель = box size=[12.2,4.6,1.8] at=[3.5,16.0,-7.9]",
                        "щель = box size=[9.2,3.5,1.8] at=[0,15.4,-7.9]")
    text = replace_once(text, "# Щель расширена по X для ввода смещённой вилки; стороны Y держат лапки.",
                        "# Щель V10 по центру; стороны Y удерживают лапки. Порядок сборки — в инструкции.")
    text = replace_once(text, "# Увеличенное овальное поле вокруг расширенной щели и рукоятки.\n"
                              "дорожка_раст = scale [дорожка_проф] factor=[1.25,1.15,1]\n"
                              "дорожка = translate [дорожка_раст] offset=[3.5,-1.71,-7.72]",
                        "# Исходное центрированное овальное поле V10.\n"
                        "дорожка = translate [дорожка_проф] offset=[0,0,-7.72]")
    for side, old_x in (("лев", "6.35"), ("прав", "0.65")):
        text = replace_once(text, f"стрелка_{side} = translate [стрелка_{side}_заг] offset=[{old_x},-3.2,-7.72]",
                            f"стрелка_{side} = translate [стрелка_{side}_заг] offset=[0,0,-7.72]")

    body = ['# ---------------- ПОЛЗУНОК: СНАРУЖИ В ЦЕНТРЕ, ВИЛКА СМЕЩЕНА ВНУТРИ.']
    for prefix in ("ручка_овал = extrude ", "ручка_низ_проф = extrude "):
        body.append(v11.line(v10, prefix))
    body.extend((
        "ручка_верх = translate [ручка_овал] offset=[0,15.4,-9.06]",
        "ручка_низ_проф = scale [ручка_низ_проф] factor=[0.99,0.99,1]",
        "ручка_низ = translate [ручка_низ_проф] offset=[0,15.4,-9.25]",
        "ручка_болванка = union [ручка_верх,ручка_низ]",
    ))
    for i, x in enumerate((-4.4, -3.6, -2.8, 2.8, 3.6, 4.4), 1):
        body.append(f"насечка{i} = box size=[0.42,2.1,0.22] at=[{x},15.4,-9.26]")
    body.append('''ручка_очищ = difference [ручка_болванка,насечка1,насечка2,насечка3,насечка4,насечка5,насечка6]
# Ручка над поверхностью поднята на 0,13 мм относительно V11 для зазора.
# Вилка имеет проём ширина условного рычага + 0,4 мм. Стойки 1,6×1,6 мм.
# Центральная стойка проходит в щель; смещённый мост/вилка остаются внутри.
вилка_основание = box size=[2.0,1.0,0.30] at=[0,14.7,-8.03]
вилка_шея = box size=[2.0,1.0,0.30] at=[0,14.7,-6.35]
вилка_мост = box size=[fork_span,1.6,0.8] at=[switch_x,14.5,-5.9]
вилка_ствол_л = box size=[1.6,1.6,5.1] at=[fork_left,14.5,-5.9]
вилка_ствол_п = box size=[1.6,1.6,5.1] at=[fork_right,14.5,-5.9]
вилка_стойка = hull objects=[вилка_основание,вилка_шея]
вилка_связь = hull objects=[вилка_шея,вилка_мост]
вилка = union [вилка_основание,вилка_стойка,вилка_шея,вилка_связь,вилка_мост,вилка_ствол_л,вилка_ствол_п]
лапка_л_проф = extrude profile=[[8.6,-0.05],[8.6,-1.65],[6.4,-1.65],[6.4,-2.05],[5.8,-2.05],[5.3,-1.65],[5.2,-1.65],[5.2,-0.05]] height=1.6
лапка_л_поворот = rotate [лапка_л_проф] angle=90 axis=y
лапка_л = translate [лапка_л_поворот] offset=[-3.0,15.4,0]
лапка_п_проф = extrude profile=[[5.2,0.05],[5.2,1.65],[5.3,1.65],[5.8,2.05],[6.4,2.05],[6.4,1.65],[8.6,1.65],[8.6,0.05]] height=1.6
лапка_п_поворот = rotate [лапка_п_проф] angle=90 axis=y
лапка_п = translate [лапка_п_поворот] offset=[0,15.4,0]
ползунок_мест = union [ручка_очищ,вилка,лапка_л,лапка_п]
ползунок_сдвиг = translate [ползунок_мест] offset=[drive_pos,0,0]
ползунок = translate [ползунок_сдвиг] offset=[0,0,0]
color ползунок #8fd6a3 rough=0.5''')
    text = replace_block(text, "# Ползунок: центр сдвинут к рычагу STL", "# Собственный печатный винт", "\n".join(body))

    reference = '''# ----------------------- Электроника STL (НЕ ПЕЧАТАТЬ) --------------------
# Сетки отсека, LED и резистора извлечены геометрическими границами без масштаба.
электроника_STL = import file=clover_v12_reference_electronics.stl unit=mm
граница_отсека_STL = box size=[30,35,8] at=[-12,-14.5,-0.5]
отсек_STL = intersect [электроника_STL,граница_отсека_STL]
граница_отделения_STL = box size=[4,2.2,3] at=[-8.5,1.1,3.0]
граница_рычага_STL = box size=[4,2,3] at=[-8.5,1.001,3.0]
рычаг_STL = intersect [отсек_STL,граница_рычага_STL]
отсек_без_рычага = difference [отсек_STL,граница_отделения_STL]
макет_отсека = translate [отсек_без_рычага] offset=[12,12.85,-6.5]
# Скрытая ЗОНА перемещения по STL, не сам рычажок. Можно включить для обзора.
зона_хода_STL = translate [рычаг_STL] offset=[12,12.85,-6.5]
hide зона_хода_STL
# Условный прямоугольный рычаг: ширина, X, Y, Z и ход требуют реальных замеров.
рычаг_условный = box size=[switch_width,1.8,1.8] at=[switch_x,13.85,-2.9]
макет_условного_рычага = translate [рычаг_условный] offset=[switch_pos,0,0]
color макет_отсека #3e4643 rough=0.55
color макет_условного_рычага #b9c5bc rough=0.48
# LED поднят на 1,6 мм относительно V11; реальные ножки потребуется решить
# отдельно. Полный вариант сохранён скрытым, в сборке нижние концы срезаны.
граница_LED_STL = box size=[8,8,15] at=[0,16.109,-5.5]
LED_STL = intersect [электроника_STL,граница_LED_STL]
макет_LED_целый = translate [LED_STL] offset=[0,-16.109,3.4]
область_LED = box size=[8,8,15] at=[0,0,0.1]
макет_LED = intersect [макет_LED_целый,область_LED]
hide макет_LED_целый
color макет_LED #69d77b material=plastic rough=0.28
# Точная сетка резистора с прямыми выводами повёрнута в карман поперёк.
граница_резистора_STL = box size=[2.4,2.4,16.2] at=[14.51017,0,-5.1]
резистор_STL = intersect [электроника_STL,граница_резистора_STL]
резистор_центр = translate [резистор_STL] offset=[-14.51017,0,-3]
резистор_пов = rotate [резистор_центр] angle=90 axis=y
макет_резистора = translate [резистор_пов] offset=[0,3.5,1.2]
color макет_резистора #e5b990 rough=0.55
'''
    text = replace_block(text, "# ----------------------- Электроника STL", "# ----------------------- СБОРКА / РАЗНЕСЕНИЕ", reference)
    text = replace_once(text, "# Для просмотра батарейки дополнительно убрать #:\n# hide макет_крышечки",
                        "# Для просмотра кармана можно дополнительно скрыть отсек:\n# hide макет_отсека")
    return text


def slider_content(assembly: str) -> str:
    lines = v11.start(assembly, "# V12: центрированная щель, ползунок и УСЛОВНЫЙ калибр рычага.\n")
    lines.extend((
        "граница_щели = box size=[22,9,1.4] at=[0,15.4,-7.8]",
        "фрагмент_щели = intersect [крышка_клевера,граница_щели]",
        "на_столе_фрагмент_щели = translate [фрагмент_щели] offset=[12,0,7.7]",
        "на_столе_пробный_ползунок = translate [ползунок] offset=[34,0,9.25]",
        "# Основание и условный штифт: НЕ штатный выключатель и не его обмер.",
        "калибр_основание = box size=[6,5,1.6] at=[0,0,0]",
        "калибр_штифт = box size=[switch_width,1.8,1.8] at=[0,0,1.59]",
        "калибр_рычага = union [калибр_основание,калибр_штифт]",
        "на_столе_калибр_рычага = translate [калибр_рычага] offset=[48,15,0]",
    ))
    return "\n".join(lines) + "\n"


def resistor_content(assembly: str) -> str:
    lines = v11.start(assembly, "# V12: точный фрагмент корпуса вокруг кармана резистора; электроника не печатается.\n")
    lines.extend((
        "граница_пробы_резистора = box size=[22,16,4.3] at=[0,2,-0.1]",
        "фрагмент_пробы_резистора = intersect [корпус_клевера,граница_пробы_резистора]",
        "фрагмент_пробы_резистора_низ = rotate [фрагмент_пробы_резистора] angle=180 axis=x",
        "на_столе_проба_резистора = translate [фрагмент_пробы_резистора_низ] offset=[13,12,4.2]",
    ))
    return "\n".join(lines) + "\n"


def outputs() -> dict[Path, str]:
    source = checked_text(SOURCE, SOURCE_SHA256)
    v10 = checked_text(V10, V10_SHA256)
    assembly = assembly_content(source, v10)
    plate = v11.plate_content(assembly)
    plate = replace_once(plate, "# V11:", "# V12:")
    plate = replace_once(plate, "offset=[75,44.2,9.12]", "offset=[75,44.2,9.25]")
    button = replace_once(v11.button_content(assembly), "# V11:", "# V12:")
    led = replace_once(v11.led_content(assembly), "# V11:", "# V12:")
    holder = replace_once(v11.holder_content(assembly), "# V11:", "# V12:")
    thread = replace_once(v11.thread_content(), "# V11 ОПЫТНАЯ:", "# V12 ОПЫТНАЯ:")
    return {ASSEMBLY: assembly, PLATE: plate, BUTTON: button, SLIDER: slider_content(assembly),
            LED: led, HOLDER: holder, THREAD: thread, RESISTOR: resistor_content(assembly)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare generated files without rewriting")
    args = parser.parse_args()
    stl = ELECTRONICS.read_bytes()
    if hashlib.sha256(stl).hexdigest() != ELECTRONICS_SHA256:
        raise ValueError("The supplied electronics STL differs from the pinned source")
    ok = True
    for path, data in {**outputs(), REFERENCE: stl}.items():
        expected = data if isinstance(data, bytes) else data.encode("utf-8")
        if args.check:
            same = path.is_file() and path.read_bytes() == expected
            print(f"{'Up to date' if same else 'Out of date'}: {path}")
            ok &= same
        else:
            path.write_bytes(expected)
            print(f"Wrote {path}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
