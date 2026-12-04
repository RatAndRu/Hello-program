"""Derive an experimental slim V11 from the immutable V10 and supplied STL.

Millimetres are assumed for the STL. No print, motion, spring strength or
wiring safety is implied. The original straight LED leads conflict with the
holder at this thickness: the assembly shows them and they must be resolved
before an electrical build. Print layouts contain no electronics.
"""
from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from make_clover_led_threaded_prototype import fmt, replace_once, replace_block  # noqa: E402
from make_clover_led_inset_clicker_prototype import fixed_plate_prefix, KEYS  # noqa: E402
from make_clover_led_hidden_clicker_prototype import HEART_Y  # noqa: E402
from make_clover_led_open_chamber_v7_restored import rounded_rect  # noqa: E402
import make_clover_led_v10_repaired as v10  # noqa: E402
import make_clover_led_v8_lightened as v8  # noqa: E402

EXAMPLES = ROOT / "examples"
SOURCE = v10.ASSEMBLY
SOURCE_SHA256 = "f4e7b251a82219d2ffef15a0e0b9c27d4502b40765e6a066d16e1b39b7e23458"
ELECTRONICS = REPO / "elektronnye_komponenty.stl"
ELECTRONICS_SHA256 = "4f13408c547eeb931c031c9931d57d42815f3a3ba937a4ee0acbc2c999ae1824"
REFERENCE = EXAMPLES / "clover_v11_reference_electronics.stl"
ASSEMBLY = EXAMPLES / "clover_keychain_led_v11_slim.forma"
PLATE = EXAMPLES / "clover_keychain_led_v11_slim_print_plate.forma"
BUTTON = EXAMPLES / "clover_keychain_led_v11_slim_button_test.forma"
SLIDER = EXAMPLES / "clover_keychain_led_v11_slim_slider_test.forma"
LED = EXAMPLES / "clover_keychain_led_v11_slim_led_test.forma"
HOLDER = EXAMPLES / "clover_keychain_led_v11_slim_holder_test.forma"
THREAD = EXAMPLES / "clover_keychain_led_v11_slim_thread_test.forma"

INTRO = '''# КЛЕВЕР V11 SLIM: ОПЫТНЫЙ ВАРИАНТ НА ОСНОВЕ СОХРАНЁННОЙ V10.
# STL электроники прочитан как миллиметры; физический замер не проводился.
# ВАЖНО: ПРЯМЫЕ ВЫВОДЫ LED ИЗ STL ПЕРЕСЕКАЮТ ОТСЕК. Маршрут и изоляция
# не спроектированы. Не устанавливать батарейку и не считать это электросхемой.
# Сборочную сцену с электроникой НЕ ПЕЧАТАТЬ: использовать отдельные раскладки.
# Защёлки, перемещения, возврат, резьба и прочность физически не проверены.
# P3×0,8 — собственная печатная резьба, НЕ стандартная ISO M3. Единицы мм.
# STL: рядом со сценой для CLI, в папке imports для GUI (см. README).

'''


def line(text: str, prefix: str) -> str:
    found = [x for x in text.splitlines() if x.startswith(prefix)]
    if len(found) != 1:
        raise ValueError(f"Expected one line {prefix!r}, got {len(found)}")
    return found[0]


def set_line(text: str, prefix: str, new: str) -> str:
    return replace_once(text, line(text, prefix), new)


def replace_n(text: str, old: str, new: str, count: int) -> str:
    actual = text.count(old)
    if actual != count:
        raise ValueError(f"Expected {count} copies of {old!r}, found {actual}")
    return text.replace(old, new)


def size_suffix(text: str, name: str, old: str, new: str) -> str:
    value = line(text, name + " = extrude ")
    if not value.endswith(old):
        raise ValueError(f"Unexpected extrusion of {name}: {value[-100:]}")
    return replace_once(text, value, value[:-len(old)] + new)


def heart_changes(text: str) -> str:
    text = text.replace("# Толщина колпачка 1,30 мм; видимый верх на 1,15 мм выше лица корпуса.",
                        "# Толщина колпачка 1,60 мм; верх на 1,45 мм выше лица корпуса.")
    text = size_suffix(text, "сердце_низ_тело", "height=0.86", "height=1.16")
    text = replace_once(text, "сердце_скос = translate [сердце_скос_заг] offset=[0,12.9,5.10]",
                        "сердце_скос = translate [сердце_скос_заг] offset=[0,12.9,5.40]")
    text = replace_once(text, "# Снизу выемка под полки: в этом месте остаётся около 0,69 мм кожи.",
                        "# Снизу сохранена выемка под полки; локальная кожа тоньше 1,60 мм.")
    for side, x in (("л", -5.2), ("п", 5.2)):
        profile = rounded_rect(x, 18.7, 2.1, 2.1, .10, 4)
        text = set_line(text, f"направляющая_{side}_проф = extrude ",
                        f"направляющая_{side}_проф = extrude profile={fmt(profile)} height=5.05")
        catch = rounded_rect(x, 18.7, 3.0, 2.2, .10, 4)
        text = set_line(text, f"зацеп_гнездо_{side}_проф = extrude ",
                        f"зацеп_гнездо_{side}_проф = extrude profile={fmt(catch)} height=1.95")
    click_slot = rounded_rect(2.4, 19.05, 2.05, 2.05, .10, 4)
    text = set_line(text, "ход_щелчка_проф = extrude ",
                    f"ход_щелчка_проф = extrude profile={fmt(click_slot)} height=6.3")
    stop_slot = rounded_rect(-3.55, 17.6, 2.05, 2.05, .10, 4)
    text = set_line(text, "ход_фиксатора_мест_проф = extrude ",
                    f"ход_фиксатора_мест_проф = extrude profile={fmt(stop_slot)} height=4.0")
    text = replace_once(text, "пята = box size=[0.6,1.8,1.05] at=[5.2,15.6,3.05] round=0.08 detail=3",
                        "пята = box size=[1.6,1.8,1.60] at=[5.7,15.6,3.05] round=0.08 detail=3")
    text = replace_once(text, "фиксатор_сердца = box size=[0.8,0.8,3.0] at=[-4.05,17.2,1.75] round=0.08 detail=3",
                        "фиксатор_сердца = box size=[1.6,1.6,3.0] at=[-3.55,17.6,1.75] round=0.08 detail=3")
    text = text.replace("# Стопор 0,8×0,8 мм входит в тело колпачка, а его нижняя часть",
                        "# Стопор 1,6×1,6 мм входит в тело колпачка, а его нижняя часть")
    profiles = {
        "л": [[-6.0,4.75],[-6.0,-0.70],[-6.4,-1.50],[-6.0,-1.70],[-4.4,-1.70],[-4.4,4.75]],
        "п": [[4.4,4.75],[4.4,-1.70],[6.0,-1.70],[6.4,-1.50],[6.0,-0.70],[6.0,4.75]],
        "щелчка": [[1.6,4.75],[1.6,-.55],[1.3,-.8],[1.6,-.85],[1.6,-1.45],[3.2,-1.45],[3.2,4.75]],
    }
    for side in ("л", "п", "щелчка"):
        text = set_line(text, f"ножка_{side}_проф = extrude ",
                        f"ножка_{side}_проф = extrude profile={fmt(profiles[side])} height=1.6")
        old = line(text, f"ножка_{side} = translate ")
        y = 19.85 if side == "щелчка" else 19.5
        text = replace_once(text, old, f"ножка_{side} = translate [ножка_{side}_пов] offset=[0,{y},0]")
    for old, new in (("at=[2.39,19.05,-1.40]", "at=[0.99,19.05,-1.40]"),
                     ("at=[2.39,19.05,-1.02]", "at=[0.99,19.05,-1.02]"),
                     ("at=[3.04,19.05,-1.10]", "at=[1.64,19.05,-1.10]"),
                     ("at=[2.30,19.05,-1.4]", "at=[0.90,19.05,-1.4]")):
        text = replace_once(text, old, new)
    start = "# Скруглённые и скошенные переходы перекрывают и ножки, и оболочку."
    end = "сердце_мест = simplify [сердце_мест] tolerance=0.00001"
    text = replace_block(text, start, end,
        "# Лапки 1,6×1,6 мм; их входы и гребень перестроены локально.\n"
        "сердце_мест = union [сердце_оболочка,пята,фиксатор_сердца,ножка_л,ножка_п,ножка_щелчка]")
    return text


def body_changes(text: str) -> str:
    for old, new in (("корпус_середина = extrude profile=контур height=16.52", "корпус_середина = extrude profile=контур height=11.42"),
                     ("корпус_середина = translate [корпус_середина] offset=[0,0,-12.61]", "корпус_середина = translate [корпус_середина] offset=[0,0,-7.51]"),
                     ("корпус_низ_клин = translate [корпус_низ_клин] offset=[0,0,-12.9]", "корпус_низ_клин = translate [корпус_низ_клин] offset=[0,0,-7.8]"),
                     ("гнездо_крышки = translate [контур_гнезда_крышки] offset=[0,0,-12.91]", "гнездо_крышки = translate [контур_гнезда_крышки] offset=[0,0,-7.81]"),
                     ("раструб_гнезда = translate [раструб_гнезда_заг] offset=[0,0,-12.91]", "раструб_гнезда = translate [раструб_гнезда_заг] offset=[0,0,-7.81]")):
        text = replace_once(text, old, new)
    text = size_suffix(text, "контур_гнезда_крышки", "height=1.62", "height=1.32")
    new_d = '''# STL: корпус отсека 24×31×6,5 мм, торец с рычагом у +Y.
# Посадка 24,5 мм (+0,25 на сторону), дно -6,50, потолок +0,25.
# Упрощённая круглая форма немного больше низкополигонального STL.
D_прямой = box size=[24.5,19.5,6.76] at=[0,3.35,-6.51]
precision tolerance=0.006
D_круг = cylinder radius=12.25 height=6.76 at=[0,-6.15,-6.51]
precision mode=legacy tolerance=0.06
D_вырез = union [D_прямой,D_круг]
'''
    text = replace_block(text, "# Макет 31×23×6:", "# Внутренняя камера", new_d)
    text = replace_once(text, "# Округлённая зона 21,6×5,3×9 мм; отдельный неглубокий карман защёлок\n"
                              "# с ней объединён. Реальный ход и положение выключателя неизвестны.",
                        "# Округлённая зона 21,6×5,3×6 мм; два локальных прохода защёлок\n"
                        "# с ней объединены. Реальный ход выключателя неизвестен.")
    text = replace_once(text, "# Перемычка под лицевыми листочками и канал к LED. Изоляцию и изгибы\n"
                              "# реальных проводов не сжимать и не нарушать; физической проверки не было.",
                        "# Заготовка канала под листочками не доказывает проход проводов.\n"
                        "# Изоляция и изгибы реальных проводов не спроектированы и не проверены.")
    text = size_suffix(text, "камера_профиль", "height=9.0", "height=6.0")
    text = replace_once(text, "рычаг_камера = translate [камера_профиль] offset=[0,0,-11.5]",
                        "рычаг_камера = translate [камера_профиль] offset=[0,0,-6.6]")
    text = replace_once(text, "защёлки_камера = box size=[6.7,4.6,1.4] at=[0,15.4,-11.5]",
                        "# Два локальных прохода, а не большой вырез V9 в перегородке.\n"
                        "проход_лапки_ползунка = box size=[3.8,2.6,1.7] at=[7.7,17.45,-6.6]\n"
                        "проход_шеи_ползунка = box size=[6.4,0.9,1.3] at=[3.5,16.5,-6.6]\n"
                        "защёлки_камера = union [проход_лапки_ползунка,проход_шеи_ползунка]")
    text = replace_once(text, "LED_сквозное = cylinder radius=2.65 height=8.4 at=[0,0,-4.1]",
                        "LED_сквозное = cylinder radius=2.62 r2=2.56 height=1.50 at=[0,0,2.75]")
    text = replace_once(text, "LED_буртик_вырез = cylinder radius=3.25 height=4.9 at=[0,0,-4.1]",
                        "LED_буртик_вырез = cylinder radius=2.85 height=2.61 at=[0,0,0.24]")
    for side, x in (("лев", -15.6), ("прав", 15.6)):
        text = set_line(text, f"резьба_корпус_{side} = translate ",
                        f"резьба_корпус_{side} = translate [резьба_внутр_резец] offset=[{x},0,-6.8]")
        text = set_line(text, f"вход_резьбы_{side} = cylinder ",
                        f"вход_резьбы_{side} = cylinder radius=2.55 r2=1.7 height=1.61 at=[{x},0,-7.71]")
    # Clip beams are 1.6 mm radially and 2.0 mm wide; tooth *total*
    # radial span is 2.0 mm, not a 2-mm inward projection.
    clips = '''# Опытные лапки: балки 1,6×1,8/2,0 мм. Общая ширина зуба — 2,0 мм;
# реальный внутренний вылет зуба 0,4 мм, а НЕ 2,0 мм. Проверить печатью.
паз_LED_п = box size=[2.5,2.8,3.6] at=[3.7,0,0.25]
пазы_LED = mirror [паз_LED_п] plane=x
балка_LED_п = box size=[1.6,1.8,3.95] at=[3.6,0,0.25]
зуб_LED_п_проф = extrude profile=[[2.8,0.25],[2.4,0.5],[2.4,0.75],[4.4,0.75],[4.4,0.25]] height=1.8
зуб_LED_п_пов = rotate [зуб_LED_п_проф] angle=90 axis=x
зуб_LED_п = translate [зуб_LED_п_пов] offset=[0,0.9,0]
лапка_LED_п = union [балка_LED_п,зуб_LED_п]
лапка_LED_л = mirror [лапка_LED_п] plane=x keep=false
паз_отсека_1_п = box size=[2.7,2.6,6.9] at=[13.35,8.15,-6.8]
паз_отсека_2_п = box size=[2.7,2.6,6.9] at=[13.35,11.1,-6.8]
паз_отсека_п = union [паз_отсека_1_п,паз_отсека_2_п]
пазы_отсека = mirror [паз_отсека_п] plane=x
балка_отсека_п = box size=[1.6,2.0,7.7] at=[13.05,8.15,-7.0]
зуб_отсека_п_проф = extrude profile=[[12.25,-7.1],[11.85,-6.85],[11.85,-6.5],[13.85,-6.5],[13.85,-7.1]] height=2.0
зуб_отсека_п_пов = rotate [зуб_отсека_п_проф] angle=90 axis=x
зуб_отсека_п = translate [зуб_отсека_п_пов] offset=[0,9.15,0]
ребро_отсека_п = box size=[2.0,2.0,0.80] at=[13.85,8.15,0.40]
лапка_отсека_п = union [балка_отсека_п,зуб_отсека_п,ребро_отсека_п]
лапка_отсека_л = mirror [лапка_отсека_п] plane=x keep=false
балка_отсека_п2 = box size=[1.6,2.0,7.7] at=[13.05,11.1,-7.0]
зуб_отсека_п2 = translate [зуб_отсека_п] offset=[0,2.95,0]
ребро_отсека_п2 = box size=[2.0,2.0,0.80] at=[13.85,11.1,0.40]
лапка_отсека_п2 = union [балка_отсека_п2,зуб_отсека_п2,ребро_отсека_п2]
лапка_отсека_л2 = mirror [лапка_отсека_п2] plane=x keep=false
'''
    text = replace_block(text, "# Две встроенные консольные лапки LED.", "# Заготовочная V8-выемка;", clips)
    # Keep the V10 lug and its bridge intact, rather than moving them into
    # the widened button-leg cavity; the lug is off-centre in the slim body.
    text = replace_once(text, "перегородка_заг = box size=[20.4,1.2,8.6] at=[0,17.0,-11.15]",
                        "перегородка_заг = box size=[20.4,1.2,3.75] at=[0,17.0,-6.30]")
    # Recuts are the exact new holder and switch openings after all V10 unions;
    # no V9 lug cut is restored. Teeth end below the holder plane.
    text = replace_once(text, "корпус_клевера = union [корпус_клевера,перегородка]\n",
                        "корпус_клевера = union [корпус_клевера,перегородка]\n"
                        "корпус_клевера = difference [корпус_клевера,D_вырез,камера]\n")
    return text


def lid_changes(text: str) -> str:
    text = replace_once(text, "# С каждой стороны внутри гнезда номинально 0,30 мм; лицевая выемка 0,10 мм.",
                        "# По контуру номинально 0,30 мм; общий минимальный зазор CAD около 0,01 мм.")
    text = replace_once(text, "# Прямоугольная сквозная щель для двух защёлок. Ввод без поворота.",
                        "# Прямоугольная сквозная щель для двух защёлок; ввод и упругость не проверены.")
    text = replace_once(text, "# Реальные границы хода задают штатный переключатель и полость крышки.",
                        "# Реальный ход штатного переключателя неизвестен: измерить его на детали.")
    text = size_suffix(text, "крышка_верх", "height=1.2", "height=0.9")
    for old, new in (("крышка_верх = translate [крышка_верх] offset=[0,0,-12.5]", "крышка_верх = translate [крышка_верх] offset=[0,0,-7.4]"),
                     ("крышка_скос = translate [крышка_скос_заг] offset=[0,0,-12.8]", "крышка_скос = translate [крышка_скос_заг] offset=[0,0,-7.7]"),
                     ("щель = box size=[9.2,3.5,1.8] at=[0,15.4,-13]", "щель = box size=[12.2,4.6,1.8] at=[3.5,16.0,-7.9]")):
        text = replace_once(text, old, new)
    for side, x in (("лев", -15.6), ("прав", 15.6)):
        text = set_line(text, f"отв_крышки_{side} = cylinder ",
                        f"отв_крышки_{side} = cylinder radius=1.8 height=1.8 at=[{x},0,-7.9]")
        text = set_line(text, f"зенк_{side}_обод = cylinder ",
                        f"зенк_{side}_обод = cylinder radius=2.55 height=0.20 at=[{x},0,-7.9]")
        text = set_line(text, f"зенк_{side}_конус = cylinder ",
                        f"зенк_{side}_конус = cylinder radius=2.55 r2=1.7 height=1.61 at=[{x},0,-7.71]")
    text = size_suffix(text, "клеймо_профиль", "height=0.61", "height=0.41")
    text = replace_once(text, "клеймо = translate [клеймо_профиль] offset=[0,0,-12.81]",
                        "клеймо = translate [клеймо_профиль] offset=[0,0,-7.71]")
    text = text.replace("# Углубление 0,60 мм: единый", "# Углубление 0,40 мм: единый")
    text = size_suffix(text, "дорожка_проф", "height=0.31", "height=0.42")
    text = replace_once(text, "дорожка = translate [дорожка_проф] offset=[0,0,-12.92]",
                        "# Увеличенное овальное поле вокруг расширенной щели и рукоятки.\n"
                        "дорожка_раст = scale [дорожка_проф] factor=[1.25,1.15,1]\n"
                        "дорожка = translate [дорожка_раст] offset=[3.5,-1.71,-7.72]")
    # The enlarged, offset slider leaves no room at the right edge. Move both
    # triangles below the oval, preserving their direction and their full area.
    for side, dx in (("лев", 6.35), ("прав", 0.65)):
        text = replace_once(text, f"стрелка_{side}_заг = extrude profile=стрелка_{side}_контур height=0.31",
                            f"стрелка_{side}_заг = extrude profile=стрелка_{side}_контур height=0.42")
        text = replace_once(text, f"стрелка_{side} = translate [стрелка_{side}_заг] offset=[0,0,-12.92]",
                            f"стрелка_{side} = translate [стрелка_{side}_заг] offset=[{dx},-3.2,-7.72]")
    # The clip teeth are below the bottom plane of the holder and get shallow
    # pockets in the lid. The large remaining area contacts the holder at z=-6.5.
    lid = line(text, "крышка_пластина = difference ")
    pockets = '''# Четыре локальные выемки под зубцы; на остальной площади крышка
# касается плоской нижней стороны номинального STL отсека при Z=-6,50.
карман_зубца1_п = box size=[2.5,2.3,0.66] at=[12.85,8.15,-7.15]
карман_зубца2_п = box size=[2.5,2.3,0.66] at=[12.85,11.1,-7.15]
карман_зубца1 = mirror [карман_зубца1_п] plane=x
карман_зубца2 = mirror [карман_зубца2_п] plane=x
'''
    text = replace_once(text, lid, pockets + lid[:-1] + ",карман_зубца1,карман_зубца2]")
    text = text.replace("# Крышка НЕ удерживает отсек: в макете он удерживается встроенными лапками корпуса.",
                        "# Номинальный контакт без зазора; величина реального прижима не проверена.")
    return text


def slider_changes(text: str) -> str:
    grip = fmt(rounded_rect(0, 0, 14.0, 5.8, 2.4, 10))
    slider = f'''# Ползунок: центр сдвинут к рычагу STL (+3,5 по X, +0,6 по Y).
# Балки обеих защёлок 1,6×1,6 мм; зуб общим размером 2,0 мм
# даёт вылет 0,4 мм. Трение, упругость и ход не проверены.
ручка_проф = extrude profile={grip} height=1.4
ручка = translate [ручка_проф] offset=[3.5,16.0,-9.12]
насечка1 = box size=[0.42,2.1,0.22] at=[-0.9,16.0,-9.13]
насечка2 = box size=[0.42,2.1,0.22] at=[-0.1,16.0,-9.13]
насечка3 = box size=[0.42,2.1,0.22] at=[0.7,16.0,-9.13]
насечка4 = box size=[0.42,2.1,0.22] at=[6.3,16.0,-9.13]
насечка5 = box size=[0.42,2.1,0.22] at=[7.1,16.0,-9.13]
насечка6 = box size=[0.42,2.1,0.22] at=[7.9,16.0,-9.13]
ручка_очищ = difference [ручка,насечка1,насечка2,насечка3,насечка4,насечка5,насечка6]
# Нижняя планка, шея и вилка сходятся в единую деталь. Проём 3,4 мм
# под STL-рычаг 3,0 мм с номинальным зазором 0,2 мм на каждую сторону.
вилка_основание = box size=[4.0,1.6,2.35] at=[3.5,15.9,-7.9]
вилка_мост = box size=[6.6,1.6,0.8] at=[3.5,14.7,-5.9]
вилка_ствол_л = box size=[1.6,1.6,5.1] at=[1.0,14.7,-5.9]
вилка_ствол_п = box size=[1.6,1.6,5.1] at=[6.0,14.7,-5.9]
вилка_связь = hull objects=[вилка_основание,вилка_мост]
вилка = union [вилка_основание,вилка_связь,вилка_мост,вилка_ствол_л,вилка_ствол_п]
лапка_л_проф = extrude profile=[[8.6,-0.5],[8.6,-2.1],[6.4,-2.1],[6.4,-2.5],[5.8,-2.5],[5.3,-2.1],[5.2,-2.1],[5.2,-0.5]] height=1.6
лапка_л_поворот = rotate [лапка_л_проф] angle=90 axis=y
лапка_л = translate [лапка_л_поворот] offset=[-1.5,16,0]
лапка_п_проф = extrude profile=[[5.2,0.5],[5.2,2.1],[5.3,2.1],[5.8,2.5],[6.4,2.5],[6.4,2.1],[8.6,2.1],[8.6,0.5]] height=1.6
лапка_п_поворот = rotate [лапка_п_проф] angle=90 axis=y
лапка_п = translate [лапка_п_поворот] offset=[6.9,16,0]
ползунок_мест = union [ручка_очищ,вилка,лапка_л,лапка_п]
ползунок_сдвиг = translate [ползунок_мест] offset=[drive_pos,0,0]
ползунок = translate [ползунок_сдвиг] offset=[0,0,0]
color ползунок #8fd6a3 rough=0.5
'''
    return replace_block(text, "# ---------------- ПОЛЗУНОК:", "# Собственный печатный винт", slider)


def screw_changes(text: str, *, coupon: bool = False) -> str:
    for old, new in (("резьба_наруж = translate [резьба_скошена] offset=[0,0,-11.6]", "резьба_наруж = translate [резьба_скошена] offset=[0,0,-6.8]"),
                     ("головка_обод = cylinder radius=2.25 height=0.3 detail=5 at=[0,0,-12.8]", "головка_обод = cylinder radius=2.25 height=0.3 detail=5 at=[0,0,-7.7]"),
                     ("головка_конус = cylinder radius=2.25 r2=1.5 height=0.92 detail=5 at=[0,0,-12.5]", "головка_конус = cylinder radius=2.25 r2=1.5 height=1.22 detail=5 at=[0,0,-7.4]"),
                     ("шлиц1 = box size=[2.7,0.7,0.71] at=[0,0,-12.81]", "шлиц1 = box size=[1.8,0.7,1.61] at=[0,0,-7.71]"),
                     ("шлиц2 = box size=[0.7,2.7,0.71] at=[0,0,-12.81]", "шлиц2 = box size=[0.7,1.8,1.61] at=[0,0,-7.71]")):
        text = replace_once(text, old, new)
    text = text.replace("# Собственный печатный винт Р3×0,8; 6 мм с головкой, 6 витков.",
                        "# Собственный печатный винт Р3×0,8; глубокий шлиц 1,6 мм, прочность не проверена.")
    if coupon:
        text = replace_n(text, ",16,12.8]", ",16,7.7]", 3)
        # On the flipped coupon, approximate the BODY portion of V11's deeper
        # countersink (not V10's shallower lead-in). Enlarge the entrance by
        # 0.002 mm radially: the previous coincident boolean edge collapsed on
        # Cura's integer mesh grid and caused an overlapping-faces warning.
        # This is a numerical allowance, not a guarantee of print tolerance.
        for i, x in ((1, 5), (2, 15), (3, 25)):
            text = set_line(text, f"проба_вход_{i} = cylinder ",
                            f"проба_вход_{i} = cylinder radius=1.702 r2=1.913 height=0.40 at=[{x},5,6.11]")
    return text


def reference_block() -> str:
    return '''# ----------------------- Электроника STL (НЕ ПЕЧАТАТЬ) --------------------
# Объекты извлечены из исходного STL геометрическими боксами без масштабирования.
# Источник — один STL с тремя сетками. Названия и единицы в STL не заданы.
электроника_STL = import file=clover_v11_reference_electronics.stl unit=mm
граница_отсека_STL = box size=[30,35,8] at=[-12,-14.5,-0.5]
отсек_STL = intersect [электроника_STL,граница_отсека_STL]
# Удаляем часть STL за торцом отсека. Срез рычага на 0,001 мм выше торца
# устраняет вырожденные треугольники на границе; геометрия остаётся STL.
граница_отделения_STL = box size=[4,2.2,3] at=[-8.5,1.1,3.0]
граница_рычага_STL = box size=[4,2,3] at=[-8.5,1.001,3.0]
рычаг_STL = intersect [отсек_STL,граница_рычага_STL]
отсек_без_рычага = difference [отсек_STL,граница_отделения_STL]
макет_отсека = translate [отсек_без_рычага] offset=[12,12.85,-6.5]
рычаг_место = translate [рычаг_STL] offset=[12,12.85,-6.5]
макет_штатного_рычага = translate [рычаг_место] offset=[switch_pos,0,0]
color макет_отсека #3e4643 rough=0.55
color макет_штатного_рычага #b9c5bc rough=0.48
граница_LED_STL = box size=[8,8,15] at=[0,16.109,-5.5]
LED_STL = intersect [электроника_STL,граница_LED_STL]
макет_LED = translate [LED_STL] offset=[0,-16.109,1.8]
color макет_LED #69d77b material=plastic rough=0.28
# Оригинальные прямые ножки включены и пересекают держатель. Не сгибать,
# обрезать или подключать их по этой демонстрационной модели без отдельной
# проверки фактической детали, минимального изгиба и электрической изоляции.
# Резистор из файла не позиционирован: место и проводка не спроектированы.
'''


def assembly_content(source: str) -> str:
    if hashlib.sha256(source.encode("utf-8")).hexdigest() != SOURCE_SHA256:
        raise ValueError("V11 requires the exact published V10 source")
    text = INTRO + source[source.index("param slider_pos="):]
    # The measured STL switch is at +3.5; do not advertise it as an editable
    # param because the imported holder's fixed geometry cannot follow it.
    text = replace_once(text, line(text, "param switch_x="), "switch_x = derive 3.5")
    text = heart_changes(text)
    text = body_changes(text)
    text = lid_changes(text)
    text = slider_changes(text)
    text = screw_changes(text)
    return replace_block(text, "# ----------------------- Условная электроника", "# ----------------------- СБОРКА / РАЗНЕСЕНИЕ", reference_block())


def without_electronics(assembly: str) -> str:
    return replace_block(assembly, "# ----------------------- Электроника STL", "# ----------------------- СБОРКА / РАЗНЕСЕНИЕ",
                         "# Электроника полностью исключена из печатной сцены.")


def start(assembly: str, title: str) -> list[str]:
    lines = [title + fixed_plate_prefix(without_electronics(assembly)),
             "# ---------------- РАЗДЕЛЬНЫЕ ДЕТАЛИ БЕЗ ЭЛЕКТРОНИКИ -----------------------"]
    lines.extend("hide " + n for n in ("корпус_клевера", "крышка_клевера", "ползунок", "винт_левый", "винт_правый"))
    for direction, *_ in KEYS:
        lines.extend((f"hide лист_{direction}", f"hide пружина_{direction}"))
    return lines


def plate_content(assembly: str) -> str:
    lines = start(assembly, "# V11: 13 отдельных деталей; крышка перевёрнута относительно V10, клеймо к столу.\n")
    lines.extend(("на_столе_корпус = rotate [корпус_клевера] angle=180 axis=x",
                  "на_столе_корпус = translate [на_столе_корпус] offset=[27,33,4.2]",
                  "на_столе_крышка = translate [крышка_клевера] offset=[78,32,7.7]",
                  "на_столе_ползунок = translate [ползунок] offset=[75,44.2,9.12]",
                  "на_столе_винт1 = translate [винт_левый] offset=[105.6,58,7.7]",
                  "на_столе_винт2 = translate [винт_правый] offset=[79.4,58,7.7]"))
    for (direction, _, _, color), (x, y) in zip(KEYS, ((110,14),(130,14),(110,35),(130,35))):
        lines.extend((f"печать_сердце_{direction}_низ = rotate [сердце_мест] angle=180 axis=x",
                      f"на_столе_сердце_{direction} = translate [печать_сердце_{direction}_низ] offset=[{x},{y+HEART_Y},5.65]",
                      f"color на_столе_сердце_{direction} {color} rough=0.58"))
    for (direction, _, _, _), (x, y) in zip(KEYS, ((110,55),(130,55),(110,63),(130,63))):
        lines.extend((f"печать_пружина_{direction}_низ = rotate [пружина_{direction}_мест] angle=180 axis=x",
                      f"на_столе_пружина_{direction} = translate [печать_пружина_{direction}_низ] offset=[{x+.33},{y+15.6},3.0]",
                      f"color на_столе_пружина_{direction} #a9c6b0 rough=0.65"))
    return "\n".join(lines) + "\n"


def button_content(assembly: str) -> str:
    lines = start(assembly, "# V11: фрагмент, сердце и две альтернативные пружины; использовать по одной.\n")
    lines.extend(("граница_пробника = box size=[23.6,19.2,7.5] at=[0,13.5,-3.3]",
                  "фрагмент_пробника = intersect [корпус_клевера,граница_пробника]",
                  "фрагмент_пробника_низ = rotate [фрагмент_пробника] angle=180 axis=x",
                  "на_столе_фрагмент = translate [фрагмент_пробника_низ] offset=[14,27,4.2]",
                  "сердце_пробник_низ = rotate [лист_верх] angle=180 axis=x",
                  f"на_столе_сердце = translate [сердце_пробник_низ] offset=[42,{14+HEART_Y},5.65]",
                  "пружина_пробник_низ = rotate [пружина_верх] angle=180 axis=x",
                  "на_столе_пружина = translate [пружина_пробник_низ] offset=[42.33,45.6,3.0]"))
    control = v8.SOURCE.read_text(encoding="utf-8")
    if hashlib.sha256(control.encode("utf-8")).hexdigest() != v8.SOURCE_SHA256:
        raise ValueError("V7 control spring input differs from the pinned source")
    block = control[control.index("прогиб_верх = derive"):control.index("пружина_верх = rotate")]
    for old, new in (("прогиб_верх", "прогиб_V7"), ("корень_верх", "корень_V7"),
                     ("узел_верх_", "узел_V7_"), ("сег_верх_", "сег_V7_"),
                     ("пружина_верх_мест", "контроль_V7_прорезной"), ("прорезь_верх", "прорезь_V7")):
        block = block.replace(old, new)
    lines.extend(("# Точная контрольная прорезная пружина реконструированной V7, не ставить одновременно с V8.",
                  block.rstrip(),
                  "контроль_V7_низ = rotate [контроль_V7_прорезной] angle=180 axis=x",
                  "на_столе_пружина_контроль = translate [контроль_V7_низ] offset=[42.33,54.6,3.0]"))
    return "\n".join(lines) + "\n"


def slider_content(assembly: str) -> str:
    lines = start(assembly, "# V11: точная часть крышки и ползунок; калибр рычага 3×2×2 — не выключатель.\n")
    lines.extend(("граница_щели = box size=[22,9,1.4] at=[3.5,16,-7.8]",
                  "фрагмент_щели = intersect [крышка_клевера,граница_щели]",
                  "на_столе_фрагмент_щели = translate [фрагмент_щели] offset=[12,0,7.7]",
                  "на_столе_пробный_ползунок = translate [ползунок] offset=[34,0,9.12]",
                  "калибр_рычага = box size=[3,2,2] at=[0,0,0]",
                  "на_столе_калибр_рычага = translate [калибр_рычага] offset=[45,12,0]"))
    return "\n".join(lines) + "\n"


def led_content(assembly: str) -> str:
    lines = start(assembly, "# V11: секция посадки и условный калибр LED Ø5/5,2×2, не настоящий LED.\n")
    lines.extend(("граница_LED_теста = box size=[14,14,4.3] at=[0,0,-0.1]",
                  "фрагмент_LED_теста = intersect [корпус_клевера,граница_LED_теста]",
                  "фрагмент_LED_низ = rotate [фрагмент_LED_теста] angle=180 axis=x",
                  "на_столе_LED_фрагмент = translate [фрагмент_LED_низ] offset=[9,9,4.2]",
                  "precision tolerance=0.006",
                  "калибр_LED_фланец = cylinder radius=2.6 height=2 at=[0,0,0]",
                  "калибр_LED_линза = cylinder radius=2.5 r2=2.25 height=5.5 at=[0,0,1.99]",
                  "precision mode=legacy tolerance=0.06",
                  "калибр_LED = union [калибр_LED_фланец,калибр_LED_линза]",
                  "на_столе_LED_калибр = translate [калибр_LED] offset=[24,9,0]"))
    return "\n".join(lines) + "\n"


def holder_content(assembly: str) -> str:
    lines = start(assembly, "# V11: фрагмент с 4 лапками, фрагмент крышки и брусок шириной 24 мм; это не отсек.\n")
    lines.extend(("граница_отсека = box size=[39,14.5,12.0] at=[0,9.25,-7.8]",
                  "фрагмент_отсека = intersect [корпус_клевера,граница_отсека]",
                  "фрагмент_отсека_низ = rotate [фрагмент_отсека] angle=180 axis=x",
                  "на_столе_фрагмент_отсека = translate [фрагмент_отсека_низ] offset=[22,20,4.2]",
                  "фрагмент_крышки_отсека = intersect [крышка_клевера,граница_отсека]",
                  "на_столе_фрагмент_крышки = translate [фрагмент_крышки_отсека] offset=[65,10,7.7]",
                  "имитация_отсека = box size=[24,6.0,6.5] at=[0,0,0]",
                  "на_столе_имитация = translate [имитация_отсека] offset=[22,34,0]"))
    return "\n".join(lines) + "\n"


def thread_content() -> str:
    text = v10.THREAD_TEST.read_text(encoding="utf-8")
    text = text.replace("# V10 ОПЫТНАЯ:", "# V11 ОПЫТНАЯ:", 1)
    text = text.replace("# Физическая работоспособность, прочность и безопасность не подтверждены.",
                        "# Физическая работоспособность, прочность и безопасность не подтверждены.\n"
                        "# Заход пробника аппроксимирует вход корпуса; радиус увеличен на 0,002 мм\n"
                        "# от прежней аппроксимации, чтобы устранить предупреждение слайсера.", 1)
    return screw_changes(text, coupon=True)


def outputs() -> dict[Path, str]:
    assembly = assembly_content(SOURCE.read_text(encoding="utf-8"))
    return {ASSEMBLY: assembly, PLATE: plate_content(assembly), BUTTON: button_content(assembly),
            SLIDER: slider_content(assembly), LED: led_content(assembly), HOLDER: holder_content(assembly),
            THREAD: thread_content()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare generated scenes without rewriting")
    args = parser.parse_args()
    stl = ELECTRONICS.read_bytes()
    if hashlib.sha256(stl).hexdigest() != ELECTRONICS_SHA256:
        raise ValueError("Source electronics STL differs from the pinned user file")
    ok = True
    for path, data in {**outputs(), REFERENCE: stl}.items():
        binary = isinstance(data, bytes)
        if args.check:
            same = path.exists() and (path.read_bytes() == data if binary else path.read_text(encoding="utf-8") == data)
            print(f"{'Up to date' if same else 'Out of date'}: {path}")
            ok &= same
        else:
            if binary:
                path.write_bytes(data)
            else:
                path.write_text(data, encoding="utf-8")
            print(f"Wrote {path}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
