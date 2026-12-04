"""Make the separate experimental V13 edge-LED clover from the pinned V12.

The supplied STL is assumed to be in millimetres. Its switch is a *travel
region*, not a measured lever. The depicted wiring and bent LED leads are
geometric mock-ups, not a circuit, electrical safety assessment or verified
assembly. The spring stops, flexing, printability and snap fit need physical
coupons. Earlier versions are not modified.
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
import make_clover_led_v12_centered as v12  # noqa: E402
from make_clover_led_open_chamber_v7_restored import rounded_rect  # noqa: E402
from make_clover_led_threaded_prototype import fmt, replace_block, replace_once  # noqa: E402

EXAMPLES = ROOT / "examples"
SOURCE = v12.ASSEMBLY
SOURCE_SHA256 = "a6016834484bc2d85650ec7b06f8d97cd00d80b8c674df23e2a88a5046583fa1"
ELECTRONICS = v12.ELECTRONICS
ELECTRONICS_SHA256 = v12.ELECTRONICS_SHA256
REFERENCE = EXAMPLES / "clover_v13_reference_electronics.stl"
ASSEMBLY = EXAMPLES / "clover_keychain_led_v13_edge.forma"
PLATE = EXAMPLES / "clover_keychain_led_v13_edge_print_plate.forma"
BUTTON = EXAMPLES / "clover_keychain_led_v13_edge_button_test.forma"
LED = EXAMPLES / "clover_keychain_led_v13_edge_led_test.forma"
HOLDER = EXAMPLES / "clover_keychain_led_v13_edge_holder_test.forma"
SLIDER = EXAMPLES / "clover_keychain_led_v13_edge_slider_test.forma"
THREAD = EXAMPLES / "clover_keychain_led_v13_edge_thread_test.forma"
RESISTOR = EXAMPLES / "clover_keychain_led_v13_edge_resistor_test.forma"

INTRO = '''# КЛЕВЕР V13 EDGE — ОТДЕЛЬНЫЙ ОПЫТНЫЙ ВАРИАНТ; V12 НЕ ИЗМЕНЕНА.
# Сборка с электроникой и макетами проводов НЕ является печатной раскладкой.
# Корпус печатать лицом вверх, как в отдельной раскладке; места поддержек
# и их извлечение проверить на пробнике и в собственном слайсере.
# На противоположном краю — ушко, по центру Z основного корпуса; углубление 0,4 мм.
# LED Ø5 на прежней стороне ушка, вдоль Z; его отдельная защёлка — прототип.
# STL принят в мм. STL-выключатель — ЗОНА ХОДА, а не размер рычага.
# Рычаг, маршрут проводов и их диаметр условны. В макете ножки LED виртуально
# согнуты; скрыта точная исходная сетка с прямыми ножками. Не обрезать и не
# сгибать реальные выводы по макету без проверки компонента и сборки.
# Не подключать батарею до проверки схемы, полярности, номинала резистора,
# пайки и изоляции. Все посадки, изгибы, поддержки и ресурс не проверены печатью.
# Пружины V13 изменены у корня; не смешивать их с держателями V12.
# Основание вилки ползунка выпрямлено; щель и рычаг проверить на пробнике.
# Резьба собственная P3×0,8, НЕ ISO M3. Инструкция: docs/clover_v13_edge.md.
# Для CLI STL рядом со сценой; для локального GUI — в imports каталога данных.

'''

# Positive, unrotated path: the first four points are a schematic bent lead;
# the insulated wire then reaches the resistor's right-hand lead. The other
# wire ends near the switch-side bay because the actual contacts are unknown.
ROUTE = (
    (1.9, 22.3, -6.0), (1.9, 22.3, -6.5), (1.9, 20.9, -6.5),
    (3.0, 20.9, -6.5), (4.6, 20.0, -5.55), (4.6, 16.2, -5.2),
)
EXTRA_POS = ((6.6, 16.2, -5.2), (8.3, 16.2, -4.7), (8.3, 16.2, 1.4),
             (8.3, 12.5, 1.4), (8.3, 3.5, 1.2))
EXTRA_NEG = ((-8.0, 16.2, -5.2), (-8.0, 13.5, -3.0))


def round_path(prefix: str, radius: float, points: list[tuple[float, float, float]]) -> str:
    """Overlapping hulls make a rounded, reproducible centerline volume."""
    out = [f"{prefix}_точка{i} = sphere radius={radius:g} at={fmt(list(p))}"
           for i, p in enumerate(points)]
    out += [f"{prefix}_звено{i} = hull objects=[{prefix}_точка{i},{prefix}_точка{i+1}]"
            for i in range(len(points) - 1)]
    out.append(f"{prefix} = union [{','.join(f'{prefix}_звено{i}' for i in range(len(points)-1))}]")
    return "\n".join(out)


def path_blocks() -> tuple[str, str]:
    cuts, mockups = [], []
    for side, sign in (("п", 1), ("л", -1)):
        pts = [(sign*x, y, z) for x, y, z in ROUTE]
        pts.extend(EXTRA_POS if side == "п" else EXTRA_NEG)
        cuts.append(round_path(f"канал_провод_{side}", .80, pts))
        mockups.append(round_path(f"макет_ножка_{side}", .10, pts[:4]))
        mockups.append(round_path(f"макет_провод_{side}", .42, pts[3:]))
    cuts.append("каналы_проводов = union [канал_провод_п,канал_провод_л]")
    return "\n".join(cuts), "\n".join(mockups)


# Local coordinates are the unshifted V12 top heart; all four copies are
# rotated around Z and translated down by 1 mm later in assembly_content.
SPRING_STOPS = '''# V13: скосы с двух сторон корня вместо тонких нависающих полок V12.
# Они рассчитаны на печать корпуса КРЫШКОЙ К СТОЛУ, лицом с сердцами вверх.
# Ответный корень пружины обрезан на 0,2 мм дальше каждого скоса; не смешивать
# пружины V12/V13. Это геометрический опыт, усилие и печать не проверены.
нижний_клин_проф = extrude profile=[[13.2,2.0],[13.8,2.0],[14.9,3.1],[13.2,3.1]] height=2.0
нижний_клин_п1 = rotate [нижний_клин_проф] angle=90 axis=x
нижний_клин_п2 = rotate [нижний_клин_п1] angle=90 axis=z
нижний_клин = translate [нижний_клин_п2] offset=[-6.4,0,0]
верхний_клин_проф = extrude profile=[[17.7,2.0],[17.4,2.0],[16.3,3.1],[17.7,3.1]] height=2.0
верхний_клин_п1 = rotate [верхний_клин_проф] angle=90 axis=x
верхний_клин_п2 = rotate [верхний_клин_п1] angle=90 axis=z
верхний_клин = translate [верхний_клин_п2] offset=[-6.4,0,0]
нижний_нос = box size=[2.0,2.1,0.45] at=[-5.4,14.25,3.1]
верхний_нос = box size=[2.0,1.8,0.45] at=[-5.4,16.8,3.1]
полки_мест = union [нижний_клин,верхний_клин,нижний_нос,верхний_нос]
# Увеличенный ответный контур корня — не модель деформации или ресурса.
нижний_люфт_проф = extrude profile=[[13.0,1.8],[13.8,1.8],[15.2,3.2],[13.0,3.2]] height=2.4
нижний_люфт_п1 = rotate [нижний_люфт_проф] angle=90 axis=x
нижний_люфт_п2 = rotate [нижний_люфт_п1] angle=90 axis=z
нижний_люфт = translate [нижний_люфт_п2] offset=[-6.6,0,0]
верхний_люфт_проф = extrude profile=[[18.2,1.8],[17.4,1.8],[16.0,3.2],[18.2,3.2]] height=2.4
верхний_люфт_п1 = rotate [верхний_люфт_проф] angle=90 axis=x
верхний_люфт_п2 = rotate [верхний_люфт_п1] angle=90 axis=z
верхний_люфт = translate [верхний_люфт_п2] offset=[-6.6,0,0]
люфт_для_клинов = union [нижний_люфт,верхний_люфт]
'''

SOCKET = '''# LED на прежнем конце ушка. Линза смотрит в ту же сторону, что в V12.
# Отсек и выключатель не развёрнуты. Размеры посадки условные, испытать.
LED_крепление_заг = cylinder radius=4 height=11 at=[0,22.3,-7.8]
LED_крепление = difference [LED_крепление_заг,D_вырез,камера,рез_кнопка_верх,гнездо_крышки,раструб_гнезда]
precision tolerance=0.006
# LED вводится С ЛИЦА выводами вперёд. Под его буртиком — опорная ступень;
# внизу капсульный проход для двух выводов. Скос задуман самонесущим при
# печати задней стороной на столе. Действительный диаметр выводов проверить.
LED_вход_сверху = cylinder radius=2.9 height=8.32 at=[0,22.3,-5.10]
LED_низ_вход = cylinder radius=2.85 height=0.02 at=[0,22.3,-7.92]
LED_верх_вход_л = cylinder radius=1.5 height=0.02 at=[-1.15,22.3,-5.11]
LED_верх_вход_п = cylinder radius=1.5 height=0.02 at=[1.15,22.3,-5.11]
LED_скос_для_выводов = hull objects=[LED_низ_вход,LED_верх_вход_л,LED_верх_вход_п]
LED_канал = union [LED_вход_сверху,LED_скос_для_выводов]
# После установки LED съёмная скоба ограничивает его движение к лицевой стороне;
# ступень — к задней. Две лапки и зацепы требуют упругого изгиба при монтаже.
# Жёсткие модели пересекаются при защёлкивании; деформацию надо проверить.
зажим_LED_овал_сырец = cylinder radius=1 height=0.8 at=[0,0,4.15]
зажим_LED_овал = scale [зажим_LED_овал_сырец] factor=[5.1,3.2,1]
зажим_LED_овал = translate [зажим_LED_овал] offset=[0,22.3,0]
зажим_LED_маска = box size=[12,5.5,1.0] at=[0,23.65,4.10]
зажим_LED_овал = intersect [зажим_LED_овал,зажим_LED_маска]
зажим_LED_окно = cylinder radius=1.55 height=0.82 at=[0,22.3,4.14]
зажим_LED_венец = difference [зажим_LED_овал,зажим_LED_окно]
зажим_LED_плечо_п = box size=[0.85,1.4,12.6] at=[4.625,23.3,-7.95]
зажим_LED_крюк_проф = extrude profile=[[4.2,-7.88],[3.5,-8.12],[3.5,-8.35],[4.2,-8.60],[5.05,-8.60],[5.05,-7.88]] height=1.3
зажим_LED_крюк_пов = rotate [зажим_LED_крюк_проф] angle=90 axis=x
зажим_LED_крюк_п = translate [зажим_LED_крюк_пов] offset=[0,23.95,0]
зажим_LED_п = union [зажим_LED_плечо_п,зажим_LED_крюк_п]
зажим_LED_л = mirror [зажим_LED_п] plane=x keep=false
зажим_LED = union [зажим_LED_венец,зажим_LED_п,зажим_LED_л]
color зажим_LED #4e9671 rough=0.55
precision mode=legacy tolerance=0.06
'''


def assembly_content(source: str) -> str:
    text = INTRO + source[source.index("param slider_pos="):]
    def rep(old: str, new: str) -> None:
        nonlocal text
        text = replace_once(text, old, new)
    def edit_line(prefix: str, transform) -> None:
        nonlocal text
        old = v11.line(text, prefix)
        text = replace_once(text, old, transform(old))

    # Shorten the upper face, not the measured 6.5 mm holder or the lid.
    rep("корпус_середина = extrude profile=контур height=11.42",
        "корпус_середина = extrude profile=контур height=10.42")
    rep("корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,3.9]",
        "корпус_лицо_клин = translate [корпус_лицо_клин] offset=[0,0,2.9]")
    text = replace_block(text, "# Две закреплённые полки над Т-корнем",
                         "# Малая намеренная интерференция зубца", SPRING_STOPS)
    for d in ("верх", "право", "низ", "лево"):
        for prefix in (f"рез_кнопка_{d} = rotate ", f"гребень_{d} = rotate ", f"полки_{d} = rotate "):
            edit_line(prefix, lambda old: old + "\n" + old.split(" = ")[0] +
                      " = translate [" + old.split(" = ")[0] + "] offset=[0,0,-1]")
        rep(f"пружина_{d}_мест = difference [пружина_{d}_мест,прорезь_{d}]",
            f"пружина_{d}_мест = difference [пружина_{d}_мест,прорезь_{d},люфт_для_клинов]\n"
            f"пружина_{d}_мест = translate [пружина_{d}_мест] offset=[0,0,-1]")
    rep("сердце_мест = simplify [сердце_мест] tolerance=0.00001",
        "сердце_мест = simplify [сердце_мест] tolerance=0.00001\n"
        "сердце_мест = translate [сердце_мест] offset=[0,0,-1]")
    slot = fmt(rounded_rect(2.4, 19.05, 2.6, 2.05, .1, 4))
    edit_line("ход_щелчка_проф = extrude ", lambda _: f"ход_щелчка_проф = extrude profile={slot} height=6.3")

    # No hole or snap left at the old central LED position; keep its solid
    # protection mask as structural material around the resistor pocket.
    rep("LED_сквозное = cylinder radius=2.85 height=1.50 at=[0,0,2.75]\n"
        "LED_буртик_вырез = cylinder radius=2.85 height=2.61 at=[0,0,0.24]", "")
    text = replace_block(text, "паз_LED_п = box size=[2.5,2.8,3.6]",
                         "паз_отсека_1_п = box size=[2.7,2.6,6.9]", "")
    edit_line("корпус_пазы = difference ", lambda old: old.replace(",LED_сквозное,LED_буртик_вырез", "").replace(",пазы_LED", ""))
    # Avoid coincident triangulation at the two conical thread entrances after
    # Cura's 0.03-mm vertex melding; the P3×0.8 thread itself is unchanged.
    for side in ("лев", "прав"):
        edit_line(f"вход_резьбы_{side} = cylinder ",
                  lambda old: replace_once(old, "r2=1.7 height=1.61", "r2=1.72 height=1.61"))
    # Keep the exterior grip, switch prongs and snap arms in place. Move only
    # the stem closer to the offset switch and replace the sloping hull with
    # a straight horizontal rectangular bridge; verify the slot and travel.
    rep("# Центральная стойка проходит в щель; смещённый мост/вилка остаются внутри.",
        "# Стойка смещена к выключателю на 2 мм; мост вилки с прямым основанием.\n"
        "# Ручка остаётся снаружи по центру; проверять ход и ввод в щель на пробнике.")
    for name, z in (("основание", "-8.03"), ("шея", "-6.35")):
        rep(f"вилка_{name} = box size=[2.0,1.0,0.30] at=[0,14.7,{z}]",
            f"вилка_{name} = box size=[2.0,1.0,0.30] at=[2.0,14.7,{z}]")
    rep("вилка_связь = hull objects=[вилка_шея,вилка_мост]",
        "вилка_связь_длина = derive switch_x + fork_span / 2 - 1\n"
        "вилка_связь_центр = derive switch_x / 2 + fork_span / 4 + 0.5\n"
        "вилка_связь = box size=[вилка_связь_длина,1.0,1.0] at=[вилка_связь_центр,14.7,-6.10]")
    rep("корпус_черновик = union [корпус_пазы,лапка_LED_п,лапка_LED_л,лапка_отсека_п,лапка_отсека_л,лапка_отсека_п2,лапка_отсека_л2]",
        "корпус_черновик = union [корпус_пазы,лапка_отсека_п,лапка_отсека_л,лапка_отсека_п2,лапка_отсека_л2]")
    rep("# V8: кольцо LED увеличено с R5,4 до R6,1 мм. Два крыла с округлыми\n"
        "# торцами заменяют острые остатки; щели самих защёлок не перекрываются.",
        "# Сохранён прежний защитный контур в центре; это не посадка LED V13.")
    rep("# Более гладкое ушко: фактически 80 сегментов окружности при локальном\n"
        "# допуске 0,004 мм, а не лишь запись segments=96, ограниченная движком.\n"
        "# Четыре радиусные кромки R0,4 заданы явными шестисегментными дугами.\n"
        "# Вершинный радиус отверстия 2,53 мм; проход и прочность проверить печатью.",
        "# Ушко на противоположном краю, уменьшено в XY до 90% исходного;\n"
        "# номинальный минимальный радиус отверстия около 2,277 мм. Его центр\n"
        "# Z=-2,30 совпадает с серединой основного корпуса (-7,8...+3,2).")
    rep("кольцо_ушка = translate [кольцо_ушка_мест] offset=[0,25,0]",
        "кольцо_ушка_масштаб = scale [кольцо_ушка_мест] factor=[0.90,0.90,1]\n"
        "кольцо_ушка = translate [кольцо_ушка_масштаб] offset=[0,-23.5,2.05]")
    rep("мостик_ушка = box size=[5.4,4.8,3.2] at=[0,19.9,-5.95] round=0.35 detail=3",
        "мостик_ушка = box size=[4.5,3.1,3.2] at=[0,-19.55,-3.9] round=0.35 detail=3")
    rep("ушко = union [кольцо_ушка,мостик_ушка]",
        "ушко_сырец = union [кольцо_ушка,мостик_ушка]\n"
        "ушко = difference [ушко_сырец,D_вырез,рез_кнопка_низ]")
    cuts, mockups = path_blocks()
    rep("корпус_клевера = union [корпус_черновик,ушко,гребень_верх,гребень_право,гребень_низ,гребень_лево,полки_верх,полки_право,полки_низ,полки_лево]",
        SOCKET + "\n# Два условных канала R0,8 под изолированные провода R0,42.\n"
        "# Правый канал местами сообщается с полостью сердца: исключить перетирание\n"
        "# и проверить изоляцию реального провода и его ход при нажатии.\n" + cuts +
        "\nкорпус_клевера = union [корпус_черновик,ушко,LED_крепление,гребень_верх,гребень_право,гребень_низ,гребень_лево,полки_верх,полки_право,полки_низ,полки_лево]")
    rep("корпус_клевера = difference [корпус_клевера,D_вырез,камера,карман_резистора]",
        "корпус_клевера = difference [корпус_клевера,D_вырез,камера,карман_резистора,LED_канал,каналы_проводов]\n"
        "# Небольшой ромб на плоской верхней грани перемычки ушка: глубина 0,4 мм.\n"
        "ромб_ушка = extrude profile=[[0,-21.10],[0.4,-20.70],[0,-20.30],[-0.4,-20.70]] height=0.41\n"
        "ромб_ушка = translate [ромб_ушка] offset=[0,0,-1.10]\n"
        "корпус_клевера = difference [корпус_клевера,ромб_ушка]")
    rep("крышка_клевера = translate [крышка_пластина] offset=[0,0,0]",
        "# Каналы местами дают мелкую внутреннюю выемку в крышке; целостность проверить.\n"
        "крышка_клевера = difference [крышка_пластина,каналы_проводов]")
    rep("import file=clover_v12_reference_electronics.stl", "import file=clover_v13_reference_electronics.stl")
    old = '''# LED поднят на 1,6 мм относительно V11; реальные ножки потребуется решить
# отдельно. Полный вариант сохранён скрытым, в сборке нижние концы срезаны.
граница_LED_STL = box size=[8,8,15] at=[0,16.109,-5.5]
LED_STL = intersect [электроника_STL,граница_LED_STL]
макет_LED_целый = translate [LED_STL] offset=[0,-16.109,3.4]
область_LED = box size=[8,8,15] at=[0,0,0.1]
макет_LED = intersect [макет_LED_целый,область_LED]
hide макет_LED_целый
color макет_LED #69d77b material=plastic rough=0.28'''
    new = '''# Точный исходный LED скрыт с прямыми выводами; видимая геометрия ниже —
# условно согнутые ножки. Реальные радиусы изгиба и изоляция не проверены.
граница_LED_STL = box size=[8,8,15] at=[0,16.109,-5.5]
LED_STL = intersect [электроника_STL,граница_LED_STL]
макет_LED_целый = translate [LED_STL] offset=[0,6.191,-4]
область_LED = box size=[10,10,15] at=[0,22.3,-6.0]
макет_LED_линза = intersect [макет_LED_целый,область_LED]
''' + mockups + '''
макет_LED = union [макет_LED_линза,макет_ножка_п,макет_ножка_л]
hide макет_LED_целый
color макет_LED #69d77b material=plastic rough=0.28
color макет_провод_п #cf4d43
color макет_провод_л #32343b'''
    rep(old, new)
    rep("# Точная сетка резистора с прямыми выводами повёрнута в карман поперёк.",
        "# Точная сетка резистора повёрнута поперёк; номинал и схема неизвестны.")
    return text


def start(assembly: str, title: str) -> list[str]:
    lines = v11.start(assembly, title)
    lines.append("hide зажим_LED")
    return lines


def plate_content(assembly: str) -> str:
    lines = start(assembly, "# V13: 14 отдельных деталей; корпус печатается лицом вверх.\n")
    lines.extend(("на_столе_корпус = translate [корпус_клевера] offset=[27,30,7.8]",
                  "на_столе_крышка = translate [крышка_клевера] offset=[78,32,7.7]",
                  "на_столе_ползунок = translate [ползунок] offset=[75,44.2,9.25]",
                  "на_столе_винт1 = translate [винт_левый] offset=[105.6,58,7.7]",
                  "на_столе_винт2 = translate [винт_правый] offset=[79.4,58,7.7]"))
    for (direction, _, _, color), (x, y) in zip(v11.KEYS, ((110,14),(130,14),(110,35),(130,35))):
        lines.extend((f"печать_сердце_{direction}_низ = rotate [сердце_мест] angle=180 axis=x",
                      f"на_столе_сердце_{direction} = translate [печать_сердце_{direction}_низ] offset=[{x},{y+v11.HEART_Y},4.65]",
                      f"color на_столе_сердце_{direction} {color} rough=0.58"))
    for (direction, _, _, _), (x, y) in zip(v11.KEYS, ((110,55),(130,55),(110,63),(130,63))):
        lines.extend((f"печать_пружина_{direction}_низ = rotate [пружина_{direction}_мест] angle=180 axis=x",
                      f"на_столе_пружина_{direction} = translate [печать_пружина_{direction}_низ] offset=[{x+.33},{y+15.6},2.0]",
                      f"color на_столе_пружина_{direction} #a9c6b0 rough=0.65"))
    lines.extend(("печать_зажим_LED = rotate [зажим_LED] angle=180 axis=x",
                  "на_столе_зажим_LED = translate [печать_зажим_LED] offset=[155,53.4,4.95]"))
    return "\n".join(lines) + "\n"


def button_content(assembly: str) -> str:
    lines = start(assembly, "# V13: фрагмент корпуса, сердце и пружина с ответным скошенным корнем.\n")
    lines.extend(("граница_пробника = box size=[23.6,19.2,7.5] at=[0,13.5,-4.3]",
                  "фрагмент_пробника = intersect [корпус_клевера,граница_пробника]",
                  "на_столе_фрагмент = translate [фрагмент_пробника] offset=[14,-2.5,4.3]",
                  "сердце_пробник_низ = rotate [лист_верх] angle=180 axis=x",
                  f"на_столе_сердце = translate [сердце_пробник_низ] offset=[44,{11+v11.HEART_Y},4.65]",
                  "пружина_пробник_низ = rotate [пружина_верх] angle=180 axis=x",
                  "на_столе_пружина = translate [пружина_пробник_низ] offset=[44.33,41,2.0]"))
    return "\n".join(lines) + "\n"


def led_content(assembly: str) -> str:
    lines = start(assembly, "# V13: посадка LED, отдельная защёлка и условный печатный калибр.\n")
    lines.extend(("граница_LED_теста = box size=[18,15,11] at=[0,20.5,-7.8]",
                  "фрагмент_LED_теста = intersect [корпус_клевера,граница_LED_теста]",
                  "на_столе_LED_фрагмент = translate [фрагмент_LED_теста] offset=[10.5,-12,7.8]",
                  "# Калибр — приблизительный наружный профиль, не реальный компонент.",
                  "precision tolerance=0.006",
                  "калибр_LED = lathe points=[[0,0],[2.6,0],[2.6,2],[2.5,2],[2.47,2.5],[2.4,4],[2.3,6],[2.1,8],[1.5,9],[0.65,9.4],[0,9.5]]",
                  "precision mode=legacy tolerance=0.06",
                  "на_столе_LED_калибр = translate [калибр_LED] offset=[27,8,0]",
                  "тест_зажим_низ = rotate [зажим_LED] angle=180 axis=x",
                  "на_столе_LED_зажим = translate [тест_зажим_низ] offset=[46,30,4.95]"))
    return "\n".join(lines) + "\n"


def slider_content(assembly: str) -> str:
    text = v12.slider_content(assembly).replace("# V12:", "# V13:", 1)
    return replace_once(text, "hide ползунок\n", "hide ползунок\nhide зажим_LED\n")


def holder_content(assembly: str) -> str:
    text = v11.holder_content(assembly).replace("# V11:", "# V13:", 1)
    text = replace_once(text, "hide ползунок\n", "hide ползунок\nhide зажим_LED\n")
    text = replace_once(text, "фрагмент_отсека_низ = rotate [фрагмент_отсека] angle=180 axis=x",
                        "фрагмент_отсека_низ = translate [фрагмент_отсека] offset=[0,0,0]")
    text = replace_once(text, "на_столе_фрагмент_отсека = translate [фрагмент_отсека_низ] offset=[22,20,4.2]",
                        "на_столе_фрагмент_отсека = translate [фрагмент_отсека_низ] offset=[22,20,7.8]")
    return replace_once(text, "на_столе_имитация = translate [имитация_отсека] offset=[22,34,0]",
                        "на_столе_имитация = translate [имитация_отсека] offset=[22,45,0]")


def resistor_content(assembly: str) -> str:
    lines = start(assembly, "# V13: фрагмент вокруг кармана резистора и условного канала.\n")
    lines.extend(("граница_пробы_резистора = box size=[23,17,5] at=[0,3,-1.8]",
                  "фрагмент_пробы_резистора = intersect [корпус_клевера,граница_пробы_резистора]",
                  "на_столе_проба_резистора = translate [фрагмент_пробы_резистора] offset=[13,9,-0.25]"))
    return "\n".join(lines) + "\n"


def outputs() -> dict[Path, str]:
    source = v12.checked_text(SOURCE, SOURCE_SHA256)
    assembly = assembly_content(source)
    thread = v11.thread_content().replace("# V11 ОПЫТНАЯ:", "# V13 ОПЫТНАЯ:", 1)
    return {ASSEMBLY: assembly, PLATE: plate_content(assembly), BUTTON: button_content(assembly),
            LED: led_content(assembly), HOLDER: holder_content(assembly), SLIDER: slider_content(assembly),
            THREAD: thread, RESISTOR: resistor_content(assembly)}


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
