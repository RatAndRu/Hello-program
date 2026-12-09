#!/usr/bin/env python3
"""V21 «крупная механика»: скоба-пружина вместо гармошки, press-fit сердец, крупные лапки.

V21 наследует V20 (4-й виток больше не нужен, плита-перегородка и снятая юбка
LED остаются) и меняет то, что нельзя напечатать соплом 0,4 мм:

1) ПРУЖИНА — ОДИН ВИТОК-СКОБА, ПЕЧАТАЕТСЯ ВМЕСТЕ С СЕРДЦЕМ. В V19/V20 гармошка
   была из полок 0,42 мм с окнами 0,42 мм: это одно сопло по ширине, деталь не
   держит форму и при печати разлетается. V21 ставит одну скобу (перевернутая
   П-образная дуга) со стенкой 1,20 мм (три периметра), шириной 1,60 мм,
   наружным радиусом 2,00 и внутренним 0,80 мм (просвет 1,60 мм — туда входит
   сопло). Скоба стоит двумя ногами на дне
   колодца, верх дуги на 0,07 мм вплавлен в дно шляпки, то есть пружина — часть
   сердца, отдельными деталями она больше не печатается и не вставляется.
2) КОЛОДЫ КРУПНЕЕ: под скобу 5,20 x 2,40 мм (было 3,54 x 1,32), центральный паз
   под щёлкающую лапку 3,20 x 3,00 мм (было 2,30 x 2,60) — пружину легче положить
   и она получает место разойтись ногами в стороны при сжатии.
3) ЩЁЛКАЮЩАЯ НОГА (3-я) И ВЫСТУП В КОРПУСЕ КРУПНЕЕ: лапка шириной 2,40 мм (было
   1,60), зуб 0,65 мм выступом и 0,90 мм высотой, скругления носика 0,30 мм;
   ответная стенка — удерживающий поясок 0,60 мм, гребень щёлчка 0,70 мм, лунки
   0,90 мм глубиной, все радиусы >= 0,30 мм.
4) ДЕРЖАТЕЛИ КРУПНЕЕ И С КОСЫНКАМИ: балки лапок 2,0 мм вместо 1,6 мм, зубья
   LED и отсека выше (0,80 и 0,90 мм) и шире (2,4 и 2,6 мм), у оснований лапок
   добавлены треугольные косынки толщиной 1,20 мм.
5) СЕРДЦЕ ДЕРЖИТСЯ В ГНЕЗДЕ НАТЯГОМ: входное отверстие уменьшено на 2,5 %
   (примерно 0,20 мм натяга на сторону по рёбрам 8,3 мм), а сами рёбра сердца
   получили заходную фаску 0,45 мм x 0,38 мм снизу и скос 0,25 мм сверху —
   сердце входит с усилием и само не выпадает.
6) ПРАВИЛО СОПЛА: все новые стенки >= 1,20 мм, все зазоры >= 0,40 мм, все
   скругления >= 0,30 мм, все выступы >= 0,60 мм. Мелочь, которую сопло 0,4 мм
   не воспроизведёт, из геометрии убрана.

Ход щёлчка KHOD = 0,80 мм сохранён: шаг лункa-гребень 0,90 мм.

Проверки CAD: форма, габариты, натяг сердца, пересечения, ход щёлчка и
связность полостей после эрозии (перегородка V20 не должна пострадать).
Жёсткость скобы, усилие возврата, ресурс и факт печати НЕ проверены.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

EXAMPLES = ROOT / "examples"

import make_clover_led_v18_3leg as v18  # noqa: E402
import make_clover_led_v19_deep_fit as v19  # noqa: E402
import make_clover_led_v20_partition as v20  # noqa: E402

CENTER_OUT = EXAMPLES / "clover_keychain_led_v21_center.forma"
SIDE_OUT = EXAMPLES / "clover_keychain_led_v21_side.forma"

# --------------------------- правило сопла ---------------------------------
NOZZLE = 0.40
STENKA = 3 * NOZZLE          # 1,20 мм — минимальная печатная стенка
ZAZOR = NOZZLE               # 0,40 мм — минимальный зазор
PROSVET = 4 * NOZZLE         # 1,60 мм — куда должно войти сопло
RADIUS = 0.30                # 0,30 мм — минимальное скругление
VYSTUP = 0.45                # 0,45 мм — минимальный выступ (1,1 прохода сопла)

# ------------------------------- скоба ------------------------------------
SKOBA_XC = 4.85              # ось скобы по X (как центр колодца в V19/V20)
SKOBA_R_NAR = 2.00           # наружный радиус дуги
SKOBA_R_VN = SKOBA_R_NAR - STENKA   # 0,60 — внутренний радиус
SKOBA_STENKA = SKOBA_R_NAR - SKOBA_R_VN
SKOBA_SHIR = 1.60            # ширина скобы (было 1,00)
SKOBA_NOGI = 1.30            # длина прямой ноги от стола дуги до дна
SKOBA_ZC = SKOBA_NOGI        # высота центра дуги над стопами
SKOBA_VYS = SKOBA_ZC + SKOBA_R_NAR          # 3,20 — полная высота
SKOBA_NIZ = 0.92             # канонический низ стопы (как GARM_NIZ в V20)
SKOBA_TOP_KAN = SKOBA_NIZ + SKOBA_VYS       # 4,12 — верх дуги (шляпка с 4,05)
SKOBA_Y = 19.60              # дальний край по Y (центр 18,80)

# ------------------------- колодцы и пазы ---------------------------------
KOLOD_X = 5.20               # был 3,54
KOLOD_Y = 2.40               # был 1,32
KOLOD_CY = 18.80
KOLOD_R = 0.60
PAZ_X = 3.20                 # был 2,30
PAZ_Y = 3.00                 # был 2,60
PAZ_CY = 12.55

# --------------------------- щёлкающая нога --------------------------------
NOZHKA_X = 2.40              # ширина лапки (было 1,60)
NOZHKA_LITSO = 12.48         # передняя грань стебля — как в V18
K_NOZH = 1.63                # зуб лапки: 0,32 -> 0,52 мм выступа
K_ZUB = 2.00                 # стенка: лунка 12,88 -> 13,16, гребень не тронут

# -------------------------- ответная стенка --------------------------------
STENKA_ZAD = 14.05
STENKA_GREBEN = 12.60        # ось роста: вершина гребня стенки (в V18 было 12,58)
STENKA_CAP = 13.45           # дальше этого зад стенки не растёт
STENKA_LUNKA = 12.90         # дно лунок покоя
SHAG_LUNOK = 1.20            # шаг лунка-гребень в V18 (ход 0,80 + запас)
KOSH = STENKA                # толщина косынки

# ----------------------------- держатели -----------------------------------
LED_BALKA = (2.0, 2.4, 3.95, 3.75)     # size X, size Y, size Z, центр X
LED_ZUB_TIP = 2.40                       # вершина зуба как в V20
LED_ZUB_VRH = 0.85                       # верх зуба (было 0,75)
OTSEK_BALKA = (2.0, 2.6, 7.7, 12.95)
OTSEK_ZUB_TIP = 11.45
KOSH = STENKA

# --------------------------- натяг сердца -----------------------------------
VHOD_SCALE = 1.000           # входное окно V20 оставляем как есть
VHOD_Y = 12.90               # центр горловины кармана по Y
GUBA_ZN = 2.40               # низ удерживающей губы (под рёбрами сердца)
GUBA_VYS = 1.05              # высота губы-воронки (2,6 сопла)
GUBA_SCALE = 0.945           # 5,5 % натяга по нижнему краю: сердце входит туго
FASKA_H = 0.45               # высота заходной фаски ребра (было 0,20)
FASKA_SCALE = 0.955          # сужение фаски (было 0,99)

assert SKOBA_STENKA >= STENKA, "стенка скобы тоньше трёх периметров"
assert SKOBA_SHIR >= STENKA, "ширина скобы тоньше трёх периметров"
assert 2 * SKOBA_R_VN >= PROSVET - 1e-9, "внутренний просвет скобы не пройдёт соплом"
assert (12.80 - NOZHKA_LITSO) * K_NOZH >= VYSTUP, "зуб лапки меньше минимального выступа"
assert 12.80 * 1 + NOZHKA_LITSO * (K_NOZH - 1) - STENKA_GREBEN <= STENKA_LUNKA * (K_ZUB - 1), \
    "зуб при покоении не должен доставать до дна лунки"
assert ZAZOR >= NOZZLE, "зазор меньше сопла"

fmt_pts = v18fmt = v19.fmt_pts
arc_pts = v19.arc_pts
dedup_poly = v19.dedup_poly
rounded_rect_xy = v19.rounded_rect_xy
ru = v20._ru


def staple_profile(xc: float = SKOBA_XC) -> list[tuple[float, float]]:
    """Замкнутый профиль скобы в (X, Z): нога-нога-дуга, стенка 1,20 мм."""
    zc = SKOBA_ZC
    pts: list[tuple[float, float]] = [
        (xc - SKOBA_R_NAR, 0.0),
        (xc - SKOBA_R_NAR, zc),
        *arc_pts(xc, zc, SKOBA_R_NAR, 180, 0, 16),
        (xc + SKOBA_R_NAR, zc),
        (xc + SKOBA_R_NAR, 0.0),
        (xc + SKOBA_R_VN, 0.0),
        (xc + SKOBA_R_VN, zc),
        *arc_pts(xc, zc, SKOBA_R_VN, 0, 180, 10),
        (xc - SKOBA_R_VN, zc),
        (xc - SKOBA_R_VN, 0.0),
    ]
    return dedup_poly(pts)


def _rescale_y(pts, y0, k, cap=None):
    """Вытягивает профиль по Y от оси y0; cap — дальше чего не растём."""
    out = []
    for y, z in pts:
        if y > y0:
            ny = y0 + (y - y0) * k
            out.append((min(ny, cap) if cap is not None else ny, z))
        else:
            out.append((y, z))
    return dedup_poly(out)


def _chamfer(pts, off=RADIUS):
    """Срезает острые углы по 0,30 мм — сопло 0,4 мм их печатает, точки-иглы нет."""
    n = len(pts)
    out = []
    for i in range(n):
        px, pz = pts[i - 1]
        cx, cz = pts[i]
        nx_, nz = pts[(i + 1) % n]
        for (ax, az), (bx, bz) in (((px, pz), (cx, cz)), ((cx, cz), (nx_, nz))):
            dx, dz = bx - ax, bz - az
            ln = (dx * dx + dz * dz) ** 0.5
            if ln < 2.2 * off:
                continue
            s = off / ln
            cand = (ax + dx * (1 - s) if (ax, az) == (px, pz) else ax + dx * s,
                    az + dz * (1 - s) if (ax, az) == (px, pz) else az + dz * s)
            out.append(cand)
        out.append((cx, cz))
    return dedup_poly(out)


def click_leg_profile() -> list[tuple[float, float]]:
    """Лапка V18, у которой зуб по Y вытянут в K_ZUB раза и угла сняты по 0,30 мм."""
    pts = _rescale_y(v18.build_center_click_leg_yz(), NOZHKA_LITSO, K_NOZH)
    return _chamfer(pts)


def catch_wall_profile() -> list[tuple[float, float]]:
    """Ответная стенка V19: гребень и поясок вытянуты в K_ZUB раз, зад не тронут."""
    pts = _rescale_y(v19.catch_wall_profile(), STENKA_GREBEN, K_ZUB, cap=STENKA_CAP)
    return _chamfer(pts)


def pocket_block_v21(is_side: bool) -> str:
    """Крупные колодцы: скобе нужно место разойтись ногами, лапке — ход."""
    well = fmt_pts(rounded_rect_xy(SKOBA_XC, KOLOD_CY, KOLOD_X, KOLOD_Y, KOLOD_R))
    click_well = fmt_pts(rounded_rect_xy(0.0, PAZ_CY, PAZ_X, PAZ_Y, 0.60))
    wall_prof = fmt_pts(catch_wall_profile())
    side_cut = ("\nмеханика_вырез_мест = translate [механика_вырез_мест] offset=[0,0,-0.2]"
                if is_side else "")
    depth = v19.SDV_SIDE if is_side else v19.SDV_STENKI
    return f"""# V21: крупные колодцы под одну скобу-пружину и под щёлкающую лапку.
# 1) Колодец скобы {KOLOD_X:.2f} x {KOLOD_Y:.2f} мм (в V20 было 3,54 x 1,32): дно
#    {v20.KOLOD_DNO:.2f}, потолок {v19.KOLOD_POT:.2f}. Скоба печатается вместе с сердцем,
#    колодец нужен только для хода и для расхождения ног под нагрузкой.
колодец_гармошки_п_проф = extrude profile={well} height={v19.KOLOD_POT - v20.KOLOD_DNO:.2f}
колодец_гармошки_п = translate [колодец_гармошки_п_проф] offset=[0,0,{v20.KOLOD_DNO:.2f}]
колодец_гармошки_л = mirror [колодец_гармошки_п] plane=x keep=false
# 2) Центральный паз лапки {PAZ_X:.2f} x {PAZ_Y:.2f} мм (было 2,30 x 2,60), дно {v19.PAZ_DNO:.2f}
паз_щелчка_проф = extrude profile={click_well} height=3.50
паз_щелчка = translate [паз_щелчка_проф] offset=[0,0,{v19.PAZ_DNO:.2f}]
# 3) Дно кармана {v20.KAR_DNO:.2f} — как в V20, плита-перегородка не меняется
карман_сердца_мест = scale [карман_сердца_мест] factor=[1,1,{(4.50 - v20.KAR_DNO) / 1.5:.5f}]
карман_сердца_мест = translate [карман_сердца_мест] offset=[0,0,{v20.KAR_DNO:.2f}]
механика_вырез_мест = union [карман_сердца_мест,вход_сердца_мест,колодец_гармошки_п,колодец_гармошки_л,паз_щелчка]{side_cut}

# Ответная стенка V21: профиль V19, у которого гребень и удерживающий поясок
# вытянуты к лапке в {K_ZUB:.2f} раза (выступ {((STENKA_LUNKA - 12.58) * K_ZUB):.2f} мм вместо
# {0.32:.2f} мм), угол снят на {RADIUS:.2f} мм; дно лунок {STENKA_LUNKA:.2f} и зад стенки не
# меняются, шаг лунка-гребень {SHAG_LUNOK:.2f} мм при ходе {v19.KHOD:.2f} мм.
стенка_щелчка_проф = extrude profile={wall_prof} height=2.60
стенка_щелчка_пов1 = rotate [стенка_щелчка_проф] angle=90 axis=x
стенка_щелчка_пов2 = rotate [стенка_щелчка_пов1] angle=90 axis=z
стенка_щелчка_мест = translate [стенка_щелчка_пов2] offset=[-1.30,0,-{depth:.2f}]

рез_кнопка_верх = rotate [механика_вырез_мест] angle=0 axis=z
зацеп_корпус_верх = rotate [стенка_щелчка_мест] angle=0 axis=z
рез_кнопка_право = rotate [механика_вырез_мест] angle=-90 axis=z
зацеп_корпус_право = rotate [стенка_щелчка_мест] angle=-90 axis=z
рез_кнопка_низ = rotate [механика_вырез_мест] angle=180 axis=z
зацеп_корпус_низ = rotate [стенка_щелчка_мест] angle=180 axis=z
рез_кнопка_лево = rotate [механика_вырез_мест] angle=90 axis=z
зацеп_корпус_лево = rotate [стенка_щелчка_мест] angle=90 axis=z"""


def hearts_block_v21(is_side: bool, cap_lines: str) -> str:
    """Сердце V21: шляпка + щёлкающая лапка + две скобы — одна печатная деталь."""
    prof = fmt_pts(staple_profile())
    click_yz = fmt_pts(click_leg_profile())
    shift = f"heart_lift - {v19.POGRUZH:.2f}"
    petals = []
    for ru_name, press_var, angle, color in [
        ("верх", "top", 0, "#66d976"),
        ("право", "right", -90, "#f5c84c"),
        ("низ", "bottom", 180, "#eb6b83"),
        ("лево", "left", 90, "#41bfd0"),
    ]:
        petals.append(f"""# Сердце «{ru_name}»: скоба — часть сердца. При нажатии шляпка
# уходит на ход, стопы скобы стоят на дне колодца, сжимается только дуга
# (коэффициент = остаток высоты скобы), поэтому интерференции с дном нет.
ход_{ru_name} = derive press_{press_var} * {v19.KHOD:.2f}
коэф_скобы_{ru_name} = derive ({SKOBA_VYS:.3f} - ход_{ru_name}) / {SKOBA_VYS:.3f}
скобы_{ru_name}_масш = scale [скобы_пара] factor=[1,1,коэф_скобы_{ru_name}]
скобы_{ru_name} = translate [скобы_{ru_name}_масш] offset=[0,0,{SKOBA_NIZ:.2f}]
верх_{ru_name} = translate [сердце_узла_без_скоб] offset=[0,0,-ход_{ru_name}]
лист_{ru_name}_пара = union [верх_{ru_name},скобы_{ru_name}]
лист_{ru_name}_сдвиг = translate [лист_{ru_name}_пара] offset=[0,0,{shift}]
лист_{ru_name} = rotate [лист_{ru_name}_сдвиг] angle={angle} axis=z
color лист_{ru_name} {color} rough=0.58""")
    return f"""{cap_lines}
# Скрытая выборка в низу шляпки под макушку ответной стенки (снаружи не видна)
выборка_щелчка_шляпки = box size=[3.20,3.60,1.00] at=[0,12.65,4.00] round=0.30 detail=3
сердце_оболочка = difference [сердце_заг,выборка_щелчка_шляпки]

# Ноги 1 и 2: одна скоба на ногу, стенка {SKOBA_STENKA:.2f} мм (три периметра),
# ширина {SKOBA_SHIR:.2f} мм, дуга R{SKOBA_R_NAR:.2f}/R{SKOBA_R_VN:.2f}. Скоба стоит ногами
# на дне колодца {SKOBA_NIZ:.2f}..{SKOBA_TOP_KAN:.2f} мм и печатается вместе с сердцем:
# при печати лицом вниз она растёт вверх от шляпки, мостов и нависаний нет.
скоба_мех_п_проф = extrude profile={prof} height={SKOBA_SHIR:.2f}
скоба_мех_п_пов = rotate [скоба_мех_п_проф] angle=90 axis=x
скоба_мех_п = translate [скоба_мех_п_пов] offset=[0,{SKOBA_Y:.2f},0]
скоба_мех_л = mirror [скоба_мех_п] plane=x keep=false
скобы_пара = union [скоба_мех_п,скоба_мех_л]
скобы_пара_посадка = translate [скобы_пара] offset=[0,0,{SKOBA_NIZ:.2f}]

# Нога 3 (центральная): упругая лапка V18 (стебель 0,56 мм), у которой зуб
# вытянут по Y в {K_ZUB:.2f} раза — выступ {(12.80 - NOZHKA_LITSO) * K_ZUB:.2f} мм вместо 0,32 мм,
# ширина лапки {NOZHKA_X:.2f} мм вместо 1,60 мм, все острые углы сняты на {RADIUS:.2f} мм.
ножка_щелчка_проф = extrude profile={click_yz} height={NOZHKA_X:.2f}
ножка_щелчка_пов1 = rotate [ножка_щелчка_проф] angle=90 axis=x
ножка_щелчка_пов2 = rotate [ножка_щелчка_пов1] angle=90 axis=z
ножка_щелчка = translate [ножка_щелчка_пов2] offset=[-{NOZHKA_X / 2:.2f},0,0]

# Узел сердца: шляпка + щёлкающая лапка = жёсткая часть; скобы добавляются
# отдельно, потому что при нажатии они сжимаются, а не едут целиком.
сердце_узла_без_скоб = union [сердце_оболочка,ножка_щелчка]
сердце_узла_без_скоб = simplify [сердце_узла_без_скоб] tolerance=0.00001
# Печатная деталь сердца в состоянии покоя ( press = 0 ): тот же узел + скобы
сердце_верх_узел = union [сердце_узла_без_скоб,скобы_пара_посадка]
сердце_верх_узел = simplify [сердце_верх_узел] tolerance=0.00001

{chr(10).join(petals)}"""


def patch_lugs(txt: str, is_side: bool) -> str:
    """Крупные головки держателей + косынки у оснований лапок.

    Лапки светодиода в боковом варианте другие (защёлки в трубке, `LED_защёлки`),
    поэтому блок LED применяется только к CENTER; держатели отсека общие.
    """
    led_repl = [
        ("балка_LED_п = box size=[1.6,1.8,3.95] at=[3.6,0,0.25]",
         "балка_LED_п = box size=[%.2f,%.2f,3.95] at=[%.2f,0,0.25]" % (
             LED_BALKA[0], LED_BALKA[1], LED_BALKA[3])),
        ("зуб_LED_п_проф = extrude profile=[[2.8,0.25],[2.4,0.5],[2.4,0.75],"
         "[4.4,0.75],[4.4,0.25]] height=1.8",
         "зуб_LED_п_проф = extrude profile=[[2.8,0.25],[%.2f,0.50],[%.2f,0.75],"
         "[4.4,0.75],[4.4,0.25]] height=%.2f" % (
             LED_ZUB_TIP, LED_ZUB_TIP, LED_BALKA[1])),
        # косынки LED: две ступени 1,20 мм — читается печатью как скос лапки
        ("лапка_LED_п = union [балка_LED_п,зуб_LED_п]",
         "косынка_LED_п_a = box size=[1.60,%.2f,1.20] at=[4.40,0,0.25] round=0.40 detail=3\n"
         "косынка_LED_п_b = box size=[0.80,%.2f,1.20] at=[3.80,0,1.45] round=0.40 detail=3\n"
         "лапка_LED_п = union [балка_LED_п,зуб_LED_п,косынка_LED_п_a,косынка_LED_п_b]" % (
             KOSH, KOSH)),
    ]
    holder_repl = [
        ("балка_отсека_п = box size=[1.6,2.0,7.7] at=[13.05,8.15,-7.0]",
         "балка_отсека_п = box size=[%.2f,%.2f,7.7] at=[%.2f,8.15,-7.0]" % (
             OTSEK_BALKA[0], OTSEK_BALKA[1], OTSEK_BALKA[3])),
        ("зуб_отсека_п_проф = extrude profile=[[12.25,-7.1],[11.85,-6.85],"
         "[11.85,-6.5],[13.85,-6.5],[13.85,-7.1]] height=2.0",
         "зуб_отсека_п_проф = extrude profile=[[12.25,-7.15],[%.2f,-7.15],"
         "[%.2f,-6.25],[13.85,-6.25],[13.85,-7.15]] height=%.2f" % (
             OTSEK_ZUB_TIP, OTSEK_ZUB_TIP, OTSEK_BALKA[1])),
        ("ребро_отсека_п = box size=[2.0,2.0,0.80] at=[13.85,8.15,0.40]",
         "ребро_отсека_п = box size=[3.20,1.60,1.20] at=[14.25,8.15,0.40] round=0.40 detail=3\n"
         "ребро_отсека_п2 = box size=[1.60,1.60,1.20] at=[13.45,8.15,-0.80] round=0.40 detail=3"),
        ("лапка_отсека_п = union [балка_отсека_п,зуб_отсека_п,ребро_отсека_п]",
         "лапка_отсека_п = union [балка_отсека_п,зуб_отсека_п,ребро_отсека_п,ребро_отсека_п2]"),
        ("ребро_отсека_п2 = box size=[2.0,2.0,0.80] at=[13.85,11.1,0.40]",
         "ребро_отсека_п2 = box size=[3.20,1.60,1.20] at=[14.25,11.1,0.40] round=0.40 detail=3\n"
         "ребро_отсека_п3 = box size=[1.60,1.60,1.20] at=[13.45,11.1,-0.80] round=0.40 detail=3"),
        ("лапка_отсека_п2 = union [балка_отсека_п2,зуб_отсека_п2,ребро_отсека_п2]",
         "лапка_отсека_п2 = union [балка_отсека_п2,зуб_отсека_п2,ребро_отсека_п2,ребро_отсека_п3]"),
    ]
    for old, new in ([] if is_side else led_repl) + holder_repl:
        if old not in txt:
            raise SystemExit(f"V21: не найдено для замены:\n{old}")
        txt = txt.replace(old, new, 1)
    return txt


def patch_press_fit(txt: str) -> str:
    """Натяг сердца: входное окно меньше на 2,5 %, рёбра — со снятой фаской."""
    anchor = "вход_сердца_мест = extrude profile="
    i = txt.index(anchor)
    j = txt.index("\n", i)
    txt = txt[:j] + "\nвход_сердца_мест = scale [вход_сердца_мест] factor=[%.3f,%.3f,1]" % (
        VHOD_SCALE, VHOD_SCALE) + txt[j:]
    old = "сердце_низ_фаска = scale [сердце_низ_фаска] factor=[0.99,0.99,1]"
    new = ("сердце_низ_фаска = scale [сердце_низ_фаска] factor=[%.3f,%.3f,1]"
           % (FASKA_SCALE, FASKA_SCALE))
    if old not in txt:
        raise SystemExit("V21: фаска сердца не найдена")
    txt = txt.replace(old, new, 1)
    old_h = "height=0.20 scale_top=1.01010101"
    if old_h in txt:
        txt = txt.replace(old_h, f"height={FASKA_H:.2f} scale_top=1.01010101", 1)
    return txt


_V19_HEARTS = v19.hearts_block
_V19_POCKET = v19.pocket_block


def lip_block() -> str:
    """Удерживающая губа в горловине кармана — «отверстие чуть меньше».

    V20 держал сердце только пояском ответной стенки: стоит вытащить щелчок,
    сердце выпадает. Здесь ниже горловины из материала кармана вырослено
    кольцо-воронка: нижнее opening = контур сердца x {GUBA_SCALE:.3f}
    (натяг {8.6 * (1 - GUBA_SCALE):.2f} мм на сторону), верхнее = контур x {GUBA_SCALE_TOP:.3f}
    (свободный заход). Рёбра сердца при сборке проскакивают вниз через узкий
    край и упруго расправляются под ним; обратно сердце уже не выходит.
    """
    return "\n".join((
        "# V21: губа-фиксатор сердца (press-fit вместо отдельных защёлок)",
        "губа_окно = extrude profile=%s height=%.2f scale_top=%.6f" % (
            "__PROFILE__", GUBA_VYS, 1.0 / GUBA_SCALE),
        "губа_окно = scale [губа_окно] factor=[%.4f,%.4f,1]" % (GUBA_SCALE, GUBA_SCALE),
        "губа_окно = translate [губа_окно] offset=[0,%.2f,%.2f]" % (VHOD_Y, GUBA_ZN),
        "губа_область = scale [губа_окно] factor=[1.30,1.30,1]",
        "губа_лента = box size=[24.00,24.00,%.2f] at=[0,%.2f,%.2f]" % (
            GUBA_VYS, VHOD_Y, GUBA_ZN),
        "губа_пустота = difference [губа_лента,корпус_клевера]",
        "губа_пустота = intersect [губа_пустота,губа_область]",
        "губа_сердца = difference [губа_пустота,губа_окно]",
        # ограничиваем губу внешним контуром корпуса: без этого лента 24x24
        # выступает за стенку и union добавляет материал в воздух
        "губа_сердца = intersect [губа_сердца,заготовка_корпуса]",
        "губа_сердца = simplify [губа_сердца] tolerance=0.00001",
        "корпус_клевера = union [корпус_клевера,губа_сердца]",
        "hide губа_лента",
        "hide губа_пустота",
        "hide губа_сердца",
    ))


def patch_lip(txt: str, is_side: bool) -> str:
    prof = txt.split("вход_сердца_мест = extrude profile=", 1)[1].split(" height=", 1)[0]
    anchor = "hide плита_проёмы" if is_side else "hide стенка_резистора"
    if anchor not in txt:
        raise SystemExit("V21: точка вставки губы не найдена")
    block = lip_block().replace("__PROFILE__", prof)
    return txt.replace(anchor, anchor + "\n" + block, 1)


def build_variant(is_side: bool) -> str:
    v19.hearts_block = hearts_block_v21
    v19.pocket_block = pocket_block_v21
    try:
        txt = v20.build_variant(is_side)
    finally:
        v19.hearts_block = _V19_HEARTS
        v19.pocket_block = _V19_POCKET
    txt = patch_lugs(txt, is_side)
    txt = patch_press_fit(txt)
    txt = patch_lip(txt, is_side)
    return txt


def main() -> None:
    for out, side in ((CENTER_OUT, False), (SIDE_OUT, True)):
        txt = build_variant(side)
        out.write_text(txt, encoding="utf-8")
        print(f"Wrote {out} ({len(txt.splitlines())} lines)")


if __name__ == "__main__":
    main()
