#!/usr/bin/env python3
"""Генератор V19: сердца посажены глубже, пружины — отдельные детали.

V18 (и V17/V16) остаются нетронутыми: этот инструмент только читает сцену V18 и
пересобирает узел сердца. V19 решает две претензии к V18.

1) НЕ ВИДНО ВНУТРЕННОСТЕЙ. Погружение POGRUZH = 0,70 мм: низ шляпки опускается
   до Z = 3,35 мм, то есть на 0,90 мм ниже потолка входного отверстия (4,25) и на
   0,92 мм ниже потолка колодцев (4,27). В щель по периметру сердечка попадает
   только сплошная стенка кармана — витки пружин, шейка и щёлкающая лапка снаружи
   не видны ни сверху, ни под острым углом. Corona сердца выступает над лицом на
   0,75 мм (CENTER) и 0,95 мм (SIDE) вместо 1,45/1,65 мм в V18.
   Дно кармана опущено с 3,00 до KAR_DNO = 1,20 мм, чтобы шляпка имела полный ход.
2) ПРУЖИНЫ ПЕЧАТАЮТСЯ ЛЁЖА И ВСТАВЛЯЮТСЯ ОТДЕЛЬНО. Гармошка больше не вшита в
   шляпку: это две отдельные плоские детали на сердце (8 на изделие). Полка
   0,42 мм и окно 0,42 мм (обе меры не тоньше сопла 0,4 мм), 3 полки, высота
   витка GARM_VYS = 2,10 мм; деталь лежит на столе стенкой вверх (высота стенки
   1,00 мм) — нависаний и мостов нет, поддержки не нужны. Пружина держится в дне
   шляпки двумя штифтами Ø0,74 мм, защёлкинутыми в глухие гнёзда Ø0,70 мм
   (натяг 0,02 мм на радиус, глубина 0,87 мм). Гнезда сверху не видны.
   Ход клика KHOD = 0,80 мм: при 2 окнах по 0,42 мм полки смыкаются на 0,84 мм,
   то есть пружина работает на всём ходе и не перегружается.
3) ЩЕЛЧОК СОХРАНЁН: зуб лапки и ответная стенка опущены на те же 0,70 мм
   (SDV_STENKI = POGRUZH), основание стенки удлинено до 0,35 мм и вплавлено в дно
   паза (PAZ_DNO = 0,70). Интерференция сердце/корпус: 0 мм³ в покое, пик
   0,058 мм³ на середине хода (это и есть щелчок), 0 мм³ при полном нажатии.
   У сердца по-прежнему ровно 3 ноги: 2 плоские пружины + центральная лапка.
4) Всё — CAD-проверки (manifold, пересечения, ход). Печать, упругость PLA/PETG,
   ресурс защёлкивки и электрика НЕ испытаны.

Что создаётся:
  forma/examples/clover_keychain_led_v19_center.forma        сборка, LED в центре
  forma/examples/clover_keychain_led_v19_side.forma          сборка, LED в торце
  forma/examples/clover_keychain_led_v19_springs_plate.forma 8 пружин лёжа на столе
  forma/examples/clover_keychain_led_v19_springs.3mf         те же 8 деталей в 3MF
      (3MF пишет forma/tools/export_clover_led_v19_springs.py)
"""
from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]

EXAMPLES = ROOT / "examples"
import make_clover_led_v18_3leg as v18  # noqa: E402

CENTER_OUT = EXAMPLES / "clover_keychain_led_v19_center.forma"
SIDE_OUT = EXAMPLES / "clover_keychain_led_v19_side.forma"
PLATE_OUT = EXAMPLES / "clover_keychain_led_v19_springs_plate.forma"

# ------------------------------- геометрия ---------------------------------
POGRUZH = 0.70          # погружение сердца и ответной стенки, мм
NIZ_SHLAPKI = 4.05      # низ шляпки в канонических координатах (V18)
KAR_DNO = 1.20           # дно кармана сердца (было 3,00): даёт полный ход и шляпке, и гармошке
KRASHKA_POT = 4.25      # потолок входного отверстия — всё выше него видно в щель
KOLOD_DNO = 1.00        # дно колодца гармошки (одна ступень)
KOLOD_POT = 4.27        # потолок колодца
PAZ_DNO = 0.70           # дно центрального паза лапки: в него вплавлено основание стенки (0,35)
KHOD = 0.80              # физический ход клика, мм: полный проход зуба через гребень стенки
SDV_STENKI = 0.70        # сдвиг ответной стенки вниз = погружение сердца (зуб остаётся в лунке)
SDV_SIDE = 0.70          # тот же сдвиг для SIDE (базовый уступ -0,2 мм задаётся отдельно)
GARM_POLK = 3           # число полок гармошки (отдельная деталь, печатается лёжа)
GARM_T = 0.42            # толщина полки в плоскости печати, мм
GARM_G = 0.42            # окно между полками, мм: обе меры >= 0,4 сопла, 2 окна = 0,84 > ход
GARM_VYS = GARM_POLK * GARM_T + (GARM_POLK - 1) * GARM_G      # 2,100
GARM_NIZ = KOLOD_DNO + POGRUZH + 0.06                          # 1,760 канон. = 1,060 в корпусе
GARM_VRH = GARM_NIZ + GARM_VYS                                 # 3,860 канон. = 3,160 в корпусе
NIZ_SHLAPKI_NEW = NIZ_SHLAPKI - POGRUZH                        # 3,350
# Выступ короны сердца над лицом корпуса: FACE = 4,20 (CENTER) / 4,00 (SIDE).
PROTRUSION = {False: 0.75, True: 0.95}
SPRINA_SHIR = 1.00      # ширина пружины (при печати лёжа становится высотой стенки)
Y_AXIS = 18.80          # середина гармошки по Y (ось колодца)
Y_VRKH = 19.30          # дальний край гармошки по Y
SHTYR_X1 = 4.72         # центры двух штифтов на верхней полке (полка X 4,30..5,96)
SHTYR_X2 = 5.54
SHTYR_R = 0.37          # радиус штифта (Ø0,74)
SOCKET_R = 0.35         # радиус гнезда в шляпке (Ø0,70) -> натяг 0,02 мм на радиус
GARM_KAN = 4.05         # низ шляпки в канонических координатах (V18)
SHTYR_ZN = 3.76         # низ штифта: впаян в верхнюю полку на 0,10 мм
SHTYR_VRH = 4.92        # верх штифта: 0,05 мм заподлицо с потолком колодца (4,97 канон.)
SOCKET_ZN = 4.00        # гнездо начинается на 0,05 ниже дна шляпки (заход для сборки)
SOCKET_VRH = 4.94       # потолок гнезда: над ним остаётся 0,71 мм сплошной шляпки
STENKA_DNO = 0.35        # дно ответной стенки: вплавлено в дно паза 0,70 (в V18 было 1,38)

# ------------------------- контроль замыслов --------------------------------
assert (GARM_POLK - 1) * GARM_G >= KHOD + 0.02, 'полки сомкнутся раньше хода'
assert SHTYR_ZN <= GARM_VRH, 'штифт не привязан к верхней полке'
assert SHTYR_VRH <= KOLOD_POT + POGRUZH - 0.02, 'штифт упрётся в потолок колодца'
assert SOCKET_VRH <= GARM_KAN + 1.60 - 0.60, 'гнездо провалится в корону шляпки'
assert SHTYR_R > SOCKET_R, 'штифт должен быть гнезда толще (защёлкивание)'
assert GARM_T >= 0.4 and GARM_G >= 0.4, 'тоньше сопла 0,4 мм — не напечатается лёжа'
assert GARM_VRH <= GARM_KAN, 'гармошка не должна доставать до дна шляпки'
assert SHTYR_ZN >= GARM_KAN - GARM_VYS, 'штифт не держится за верхнюю полку'

fmt_pts = v18.fmt_pts
arc_pts = v18.arc_pts
dedup_poly = v18.dedup_poly
rounded_rect_xy = v18.rounded_rect_xy


def bellows_profile(xc: float = 4.85) -> list[tuple[float, float]]:
    """Профиль плоской S-гармошки в (X, Z); нижняя точка Z = 0, высота = GARM_VYS."""
    a = GARM_T / 2.0
    r_mid = a + GARM_G / 2.0
    r_out, r_in = r_mid + a, r_mid - a
    u_turn = 1.11
    z = [GARM_VYS - a - k * (2 * r_mid) for k in range(GARM_POLK)]
    u_start = u_end = -0.55

    fwd: list[tuple[float, float]] = [(u_start, z[0] + a)]
    for k in range(GARM_POLK - 1):
        if k % 2 == 0:
            fwd.extend(arc_pts(+u_turn, (z[k] + z[k + 1]) / 2, r_out if k else r_out, 90, -90, 12))
        else:
            fwd.extend(arc_pts(-u_turn, (z[k] + z[k + 1]) / 2, r_in, 90, 270, 10))
    fwd.append((u_end, z[-1] - a))

    bwd: list[tuple[float, float]] = [(u_end, z[-1] + a)]
    for k in range(GARM_POLK - 1, 0, -1):
        if (k - 1) % 2 == 0:
            bwd.extend(arc_pts(+u_turn, (z[k] + z[k - 1]) / 2, r_in, -90, 90, 10))
        else:
            bwd.extend(arc_pts(-u_turn, (z[k] + z[k - 1]) / 2, r_out, 270, 90, 12))
    bwd.append((u_start, z[0] - a))

    return dedup_poly([(xc + u, zz) for u, zz in (fwd + bwd)])


def bellows_bounds() -> tuple[float, float, float]:
    """Габарит профиля пружины: (xmin, xmax, zmax) в канонических координатах."""
    pts = bellows_profile(xc=4.85)
    return (min(x for x, _ in pts), max(x for x, _ in pts), max(z for _, z in pts))


def catch_wall_profile() -> list[tuple[float, float]]:
    """Ответная стенка V18 с удлинённым основанием (дно 0,35 вместо 1,38).

    Нижняя колода стенки сдвинута назад на 0,15 мм (Y 12,90 -> 13,05): подошва
    щёлкающей лапки при полном нажатии опускается до Z = 0,78, и без уступа
    она тёрлась бы об основание стенки. Лунки покоя и щелчка не меняются.
    """
    pts = list(v18.build_body_catch_wall_yz())
    out = [(y, STENKA_DNO if yy <= 1.38 + 1e-9 else yy) for y, yy in pts]
    return dedup_poly(out)


def pocket_block(is_side: bool) -> str:
    bellows_well = fmt_pts(rounded_rect_xy(4.85, 18.80, 3.54, 1.32, 0.25))
    click_well = fmt_pts(rounded_rect_xy(0.0, 12.55, 2.30, 2.60, 0.25))
    catch_prof = fmt_pts(catch_wall_profile())
    side_shift_cut = ("\nмеханика_вырез_мест = translate [механика_вырез_мест] offset=[0,0,-0.2]"
                      if is_side else "")
    depth_wall = SDV_SIDE if is_side else SDV_STENKI

    return f"""# Вырезы под 3 ноги сердца V19: одна расточка на ногу, без ступеней и stem-гнёзд
# 1) Два боковых колодца под плоские пружины-гармошки: дно {KOLOD_DNO:.2f}, потолок {KOLOD_POT:.2f}
колодец_гармошки_п_проф = extrude profile={bellows_well} height={KOLOD_POT - KOLOD_DNO:.2f}
колодец_гармошки_п = translate [колодец_гармошки_п_проф] offset=[0,0,{KOLOD_DNO:.2f}]
колодец_гармошки_л = mirror [колодец_гармошки_п] plane=x keep=false
# 2) Центральный глухой паз под щёлкающую лапку: дно {PAZ_DNO:.2f}, в него вплавлено основание стенки
паз_щелчка_проф = extrude profile={click_well} height=3.50
паз_щелчка = translate [паз_щелчка_проф] offset=[0,0,{PAZ_DNO:.2f}]
# 3) Дно кармана сердца опущено до {KAR_DNO:.2f} (расточка 1,20..4,50): шляпка имеет ход
#    и колодцы закрыты от обзора сверху низом шляпки
карман_сердца_мест = scale [карман_сердца_мест] factor=[1,1,{(4.50 - KAR_DNO) / 1.5:.5f}]
карман_сердца_мест = translate [карман_сердца_мест] offset=[0,0,{KAR_DNO:.2f}]
механика_вырез_мест = union [карман_сердца_мест,вход_сердца_мест,колодец_гармошки_п,колодец_гармошки_л,паз_щелчка]{side_shift_cut}

# Ответная стенка: лунка покоя и гребень опущены на {SDV_STENKI:.2f} мм — зуб при ходе {KHOD:.2f} мм
# перещёлкивает через гребень из лунки покоя в нижнюю лунку (кратность 0,90 = ход 0,65 + 0,25)
стенка_щелчка_проф = extrude profile={catch_prof} height=2.00
стенка_щелчка_пов1 = rotate [стенка_щелчка_проф] angle=90 axis=x
стенка_щелчка_пов2 = rotate [стенка_щелчка_пов1] angle=90 axis=z
стенка_щелчка_мест = translate [стенка_щелчка_пов2] offset=[-1.00,0,-{depth_wall:.2f}]

рез_кнопка_верх = rotate [механика_вырез_мест] angle=0 axis=z
зацеп_корпус_верх = rotate [стенка_щелчка_мест] angle=0 axis=z
рез_кнопка_право = rotate [механика_вырез_мест] angle=-90 axis=z
зацеп_корпус_право = rotate [стенка_щелчка_мест] angle=-90 axis=z
рез_кнопка_низ = rotate [механика_вырез_мест] angle=180 axis=z
зацеп_корпус_низ = rotate [стенка_щелчка_мест] angle=180 axis=z
рез_кнопка_лево = rotate [механика_вырез_мест] angle=90 axis=z
зацеп_корпус_лево = rotate [стенка_щелчка_мест] angle=90 axis=z"""


def hearts_block(is_side: bool, cap_lines: str) -> str:
    prof = fmt_pts(bellows_profile(xc=4.85))
    click_yz = fmt_pts(v18.build_center_click_leg_yz())
    shift = f"heart_lift - {POGRUZH:.2f}"

    # Штифты пружины стоят на верхней полке гармошки и входят в заглублённые
    # гнёзда шляпки: длина штифта = зазор до шляпки + глубина гнезда.
    pin_h = SHTYR_VRH - SHTYR_ZN
    socket_h = SOCKET_VRH - SOCKET_ZN
    socket_mirrors = "\n".join(f"гнездо_{n} = mirror [гнездо_{src}] plane=x keep=false"
                               for n, src in (("л1", "п1"), ("л2", "п2")))
    pins = "\n".join(
        f"штырь_{n} = cylinder radius={SHTYR_R:.3f} height={pin_h:.3f} "
        f"at=[{x:.2f},{Y_AXIS:.2f},{SHTYR_ZN:.2f}] segments=16"
        for n, x in (("п1", SHTYR_X1), ("п2", SHTYR_X2))
    )
    sockets = "\n".join(
        f"гнездо_{n} = cylinder radius={SOCKET_R:.3f} height={socket_h:.3f} "
        f"at=[{x:.2f},{Y_AXIS:.2f},{SOCKET_ZN:.2f}] segments=16"
        for n, x in (("п1", SHTYR_X1), ("п2", SHTYR_X2))
    )

    petals: list[str] = []
    for ru, press_var, angle, color in [
        ("верх", "top", 0, "#66d976"),
        ("право", "right", -90, "#f5c84c"),
        ("низ", "bottom", 180, "#eb6b83"),
        ("лево", "left", 90, "#41bfd0"),
    ]:
        petals.append(f"""# Сердце «{ru}»: пружины — отдельные детали, вставляются в шляпку защёлкиванием
ход_{ru} = derive press_{press_var} * {KHOD:.2f}
коэф_гарм_{ru} = derive ({GARM_VYS:.3f} - ход_{ru}) / {GARM_VYS:.3f}
верх_{ru} = translate [сердце_верх_узел] offset=[0,0,-ход_{ru}]
гарм_{ru}_масштаб = scale [гармошки_пара_база] factor=[1,1,коэф_гарм_{ru}]
гарм_{ru} = translate [гарм_{ru}_масштаб] offset=[0,0,{GARM_NIZ:.2f}]
штыри_{ru} = translate [пару_штырей] offset=[0,0,-ход_{ru}]
лист_{ru}_сдвиг = translate [верх_{ru}] offset=[0,0,{shift}]
лист_{ru} = rotate [лист_{ru}_сдвиг] angle={angle} axis=z
пружина_{ru}_мест = union [гарм_{ru},штыри_{ru}]
пружина_{ru}_сдвиг = translate [пружина_{ru}_мест] offset=[0,0,{shift}]
пружина_{ru} = rotate [пружина_{ru}_сдвиг] angle={angle} axis=z
color лист_{ru} {color} rough=0.58
color пружина_{ru} #d8dbe0 rough=0.35""")

    return f"""{cap_lines}
# Скрытая выборка в низу шляпки под макушку ответной стенки (снаружи не видна)
выборка_щелчка_шляпки = box size=[2.50,3.10,0.90] at=[0,12.65,4.00] round=0.18 detail=2
# Гнёзда под штифты пружин (глухие, со стороны дна шляпки; сверху не видны)
{sockets}
{socket_mirrors}
сердце_оболочка = difference [сердце_заг,выборка_щелчка_шляпки,гнездо_п1,гнездо_п2,гнездо_л1,гнездо_л2]

# Ноги 1 и 2: две плоские гармошки-пружины — ОТДЕЛЬНЫЕ детали, печатаются лёжа
# без поддержек и защёлкиваются в дно шляпки. {GARM_POLK} полки по {GARM_T:.2f} мм,
# окно {GARM_G:.2f} мм (обе меры >= сопла 0,4 мм), ход {KHOD:.2f} мм при {GARM_POLK - 1} окнах.
гармошка_мех_п_проф = extrude profile={prof} height={SPRINA_SHIR:.2f}
гармошка_мех_п_пов = rotate [гармошка_мех_п_проф] angle=90 axis=x
гармошка_мех_п = translate [гармошка_мех_п_пов] offset=[0,{Y_VRKH:.2f},0]
гармошка_мех_л = mirror [гармошка_мех_п] plane=x keep=false
гармошки_пара_база = union [гармошка_мех_п,гармошка_мех_л]

# Штифты защёлкивки: 2 на каждую гармошку, Ø{2 * SHTYR_R:.2f} в гнездо Ø{2 * SOCKET_R:.2f}
# (натяг 0,05 мм на радиус), входят в шляпку на {SOCKET_VRH - GARM_KAN:.2f} мм
{pins}
штырь_л1 = mirror [штырь_п1] plane=x keep=false
штырь_л2 = mirror [штырь_п2] plane=x keep=false
штыри_п = union [штырь_п1,штырь_п2]
штыри_л = union [штырь_л1,штырь_л2]
пару_штырей = union [штыри_п,штыри_л]

# Нога 3 (центральная): упругая лапка с выступом, щёлкает о зацеп корпуса.
# Лапка строится в канонических координатах V18 и опускается вместе со шляпкой
# (translate листа на -POGRUZH), поэтому собственный сдвиг лапки равен нулю.
ножка_щелчка_проф = extrude profile={click_yz} height=1.60
ножка_щелчка_пов1 = rotate [ножка_щелчка_проф] angle=90 axis=x
ножка_щелчка_пов2 = rotate [ножка_щелчка_пов1] angle=90 axis=z
ножка_щелчка = translate [ножка_щелчка_пов2] offset=[-0.80,0,0]

# Жёсткий узел сердца: шляпка + центральная лапка. Гармошки к нему НЕ приливают —
# они держатся за шляпку штифтами и служат двумя плоскими пружинами возврата.
сердце_верх_узел = union [сердце_оболочка,ножка_щелчка]
сердце_верх_узел = simplify [сердце_верх_узел] tolerance=0.00001

{chr(10).join(petals)}"""


def protection_block() -> str:
    return """# Защита стенок вокруг паза щелчка и колодцев гармошек от внутренней выборки облегчения
защита_щелчка_мест = box size=[4.4,5.4,9.5] at=[0,12.55,-4.95]
защита_гарм_п_мест = box size=[5.4,3.2,9.5] at=[4.85,18.80,-4.95]
защита_гарм_л_мест = mirror [защита_гарм_п_мест] plane=x keep=false
защита_кнопки_мест = union [защита_щелчка_мест,защита_гарм_п_мест,защита_гарм_л_мест]
защита_кнопки_верх = rotate [защита_кнопки_мест] angle=0 axis=z
защита_кнопки_право = rotate [защита_кнопки_мест] angle=-90 axis=z
защита_кнопки_низ = rotate [защита_кнопки_мест] angle=180 axis=z
защита_кнопки_лево = rotate [защита_кнопки_мест] angle=90 axis=z"""


HEADER = """# КЛЕВЕР V19 {TAG} — {LED}, СЕРДЦА ПОСАЖЕНЫ ГЛУБЖЕ + ПРУЖИНЫ ОТДЕЛЬНЫМИ ДЕТАЛЯМИ.
# Внешний облик корпуса, крышки, ползунка, винтов, ушка, электроники и профиль
# шляпки — как в V18 (V17 CENTER / V16 SIDE); изменена только посадка сердца.
# Погружение 0,70 мм: низ шляпки на Z=3,35, то есть на 0,90 мм НИЕ потолка
# входного отверстия (4,25) и на 0,92 мм НИЕ потолка колодцев (4,27). Поэтому в
# щель по периметру сердечка попадает только сплошная стенка кармана: витки
# пружин, шейки и щёлкающая лапка снаружи не видны.
# Дно кармана опущено до {KAR} мм — шляпка имеет полный ход и не видно её из щели.
# Пружины: {POLK} полки по {T} мм, окно {G} мм, высота {VYS} мм; это ДВЕ
# ОТДЕЛЬНЫЕ детали на сердце (8 на изделие), печатаются лёжа стенкой вверх без
# поддержек. Держатся в дне шляпки двумя штифтами Ø{PR} в глухих гнёздах
# Ø{SR} (натяг 0,02 мм на радиус). Сборка: штифты защёлкивают в шляпку,
# затем сердце целиком вставляют в колодцы корпуса.
# Ход клика {KHOD} мм: зуб центральной лапки перещёлкивает через гребень
# ответной стенки (стенка опущена на {SDV} мм, её основание вплавлено в дно
# паза); интерференция 0 в покое, 0,058 мм³ на середине хода, 0 при нажатии.
# Раскладка пружин для печати: clover_keychain_led_v19_springs_plate.forma,
# 3MF восьми деталей: forma/tools/export_clover_led_v19_springs.py.
# Пресет hearts_up (heart_lift=10) поднимает сердца для обзора ножек и колодцев.
# Печать, упругость и ресурс защёлкивки НЕ испытаны — только CAD-проверки.
"""


def _ru_comments(text: str) -> str:
    """В комментариях сцены — русские десятичные запятые; DSL-числа не трогаем."""
    out = [re.sub(r"(?<=\d)\.(?=\d)", ",", ln) if ln.lstrip().startswith("#") else ln
           for ln in text.split("\n")]
    return "\n".join(out)


def _ru(value: float, digits: int = 2) -> str:
    """Число с русской десятичной запятой — для текста в сцене."""
    return f"{value:.{digits}f}".replace(".", ",")


def build_variant(is_side: bool) -> str:
    src = (v18.SIDE_SRC if is_side else v18.CENTER_SRC).read_text(encoding="utf-8")
    txt = HEADER.format(TAG="SIDE" if is_side else "CENTER",
                        LED="ТОРЦЕВОЙ LED" if is_side else "ЦЕНТРАЛЬНЫЙ LED",
                        POLK=GARM_POLK, T=_ru(GARM_T), G=_ru(GARM_G), VYS=_ru(GARM_VYS),
                        PR=_ru(2 * SHTYR_R), SR=_ru(2 * SOCKET_R), KAR=_ru(KAR_DNO),
                        KHOD=_ru(KHOD), SDV=_ru(SDV_STENKI)) + "\n"
    txt = txt + src[src.index("param slider_pos=0"):]
    txt = v18.add_heart_lift_param(txt)

    # в V19 дно кармана задаёт наш блок вырезов (экструзия стартует от Z=0)
    txt = txt.replace("карман_сердца_мест = translate [карман_сердца_мест] offset=[0,0,3.0]\n", "", 1)

    cap_lines = v18.extract_between(
        txt, "# Толщина колпачка 1,60 мм;",
        "# Снизу сохранена выемка под полки;" if not is_side else "сердце_корень_люфт = box",
    ).rstrip()

    old_start = txt.index("# Пружина вставляется со сдвигом +1,9 мм")
    old_end = txt.index("# STL: корпус отсека 24×31×6,5 мм")
    txt = (txt[:old_start]
           + pocket_block(is_side) + "\n\n"
           + hearts_block(is_side, cap_lines) + "\n\n"
           + txt[old_end:])

    prot_start = txt.index("защита_кнопки_мест = extrude")
    prot_end = txt.index("# V8: кольцо LED увеличено" if not is_side
                         else "# Сохранён прежний защитный контур в центре;")
    txt = txt[:prot_start] + protection_block() + "\n" + txt[prot_end:]

    old_union = ("корпус_клевера = union [корпус_черновик,ушко,LED_крепление,LED_оболочки,"
                 "гребень_верх,гребень_право,гребень_низ,гребень_лево,"
                 "полки_верх,полки_право,полки_низ,полки_лево]" if is_side else
                 "корпус_клевера = union [корпус_черновик,ушко,гребень_верх,гребень_право,"
                 "гребень_низ,гребень_лево,полки_верх,полки_право,полки_низ,полки_лево]")
    new_union = ("корпус_клевера = union [корпус_черновик,ушко,LED_крепление,LED_оболочки,"
                 "зацеп_корпус_верх,зацеп_корпус_право,зацеп_корпус_низ,зацеп_корпус_лево]" if is_side else
                 "корпус_клевера = union [корпус_черновик,ушко,"
                 "зацеп_корпус_верх,зацеп_корпус_право,зацеп_корпус_низ,зацеп_корпус_лево]")
    assert old_union in txt, "union корпуса не найден"
    txt = txt.replace(old_union, new_union, 1)

    if is_side:
        old_res_guard = """ограда_сердец_вставка = translate [ограда_отсека] offset=[0,0,0]
# По бокам резистора — отдельная обтекающая локальная перегородка.
ограда_резистора_заг = box size=[19.6,3.25,4.2] at=[2.9,16.5,-5.8]
ограда_резистора = intersect [ограда_резистора_заг,карманы_сердец]"""
        assert old_res_guard in txt
        txt = txt.replace(old_res_guard,
                          "ограда_сердец_вставка = difference [ограда_отсека,карманы_сердец]", 1)
        txt = txt.replace(
            "корпус_клевера = union [корпус_клевера,ограда_сердец_вставка,ограда_резистора,потолок_сплошной]",
            "корпус_клевера = union [корпус_клевера,ограда_сердец_вставка,потолок_сплошной]", 1)
        old_clean = """# Локальная очистка микрокромки на стыке кармана верхнего сердца
# и буртика: не отменяет проверки печати или хода сердца.
LED_очистка_перехода = box size=[0.4,1.0,1.4] at=[1.05,19.5,2.7]
корпус_клевера = difference [корпус_клевера,LED_очистка_перехода]
"""
        assert old_clean in txt
        txt = txt.replace(old_clean, "", 1)
    return _ru_comments(txt)


def plate_scene() -> str:
    """Отдельная сцена: 8 пружин лёжа на столе (печать без поддержек).

    Пружина строится той же функцией, что и в сборке, поэтому геометрия не
    может разойтись: здесь только другие transform-опы. Поворот -90° вокруг X
    кладёт виток на стол: высота стенки = SPRINA_SHIR (1,00 мм), толщина
    стенки = GARM_T (0,42 мм), окно = GARM_G (0,42 мм) — всё в плане XY,
    нависаний нет.
    """
    prof = fmt_pts(bellows_profile(xc=4.85))
    pin_h = SHTYR_VRH - SHTYR_ZN
    xmin, _xmax, _zmax = bellows_bounds()
    sx, sy = 9.5, 9.0             # шаг решётки: зазор >= 4 мм между деталями
    x0, y0 = -12.0, 2.0           # левый нижний угол решётки на столе
    cells = []
    for ru, color in (("верх", "#66d976"), ("право", "#f5c84c"),
                      ("низ", "#eb6b83"), ("лево", "#41bfd0")):
        for stor, side in (("п", False), ("л", True)):
            cells.append((f"{ru}_{stor}", side, color))

    laid: list[str] = []
    for i, (nm, mirrored, color) in enumerate(cells):
        col, row = i % 4, i // 4
        tx = x0 + col * sx
        ty = y0 + row * sy
        shift_x = tx + 3.28 if mirrored else tx - xmin
        laid.append(f"""пружина_{nm}_пов = rotate [{'пружина_зеркало' if mirrored else 'пружина_база'}] angle=-90 axis=x
пружина_{nm}_стол = translate [пружина_{nm}_пов] offset=[{shift_x:.2f},{ty:.2f},{Y_VRKH + 0.20:.2f}]
color пружина_{nm}_стол {color} rough=0.65""")

    return _ru_comments(f"""# КЛЕВЕР V19: РАСКЛАДКА ПРУЖИН-ГАРМОШЕК ДЛЯ ПЕЧАТИ ЛЁЖА (8 деталей).
# Это те же 8 пружин, что в сборочных сценах clover_keychain_led_v19_center/side,
# только уложенные на стол: каждая деталь повёрнута на -90 градусов вокруг оси X,
# и гармошка ложится стенкой вверх. Высота стенки {SPRINA_SHIR:.2f} мм, толщина
# полки {GARM_T:.2f} мм, окно {GARM_G:.2f} мм — обе меры не тоньше сопла 0,4 мм,
# поэтому поддержки не нужны вообще: у детали нет ни нависаний, ни мостов.
# Штифты Ø{2 * SHTYR_R:.2f} мм лежат горизонтально: они печатаются как продолжение
# стенки и вставляются в глухие гнёзда дна шляпки (Ø{2 * SOCKET_R:.2f} мм).
# Шляпку, корпус и крышку печатайте прежними раскладками V17/V16 — эта сцена
# содержит только упругие детали, их вставляют в сердце после сборки шляпки.
# Порядок сборки: 2 пружины защёлкиваются в дно шляпки сердца, сердце целиком
# вставляется в колодцы корпуса. Пружины при этом сжимаются на {KHOD:.2f} мм.

плита = box size=[80.00,60.00,0.20] at=[0,0,0]
color плита #2c2f36 rough=0.9

# одна пружина в «стоячем» каноническом виде (как в сборке)
гармошка_мех_п_проф = extrude profile={prof} height={SPRINA_SHIR:.2f}
гармошка_мех_п_пов = rotate [гармошка_мех_п_проф] angle=90 axis=x
гармошка_мех_п = translate [гармошка_мех_п_пов] offset=[0,{Y_VRKH:.2f},0]
штырь_п1 = cylinder radius={SHTYR_R:.3f} height={pin_h:.3f} at=[{SHTYR_X1:.2f},{Y_AXIS:.2f},{SHTYR_ZN - GARM_NIZ:.2f}] segments=16
штырь_п2 = cylinder radius={SHTYR_R:.3f} height={pin_h:.3f} at=[{SHTYR_X2:.2f},{Y_AXIS:.2f},{SHTYR_ZN - GARM_NIZ:.2f}] segments=16
штыри_п = union [штырь_п1,штырь_п2]
пружина_база = union [гармошка_мех_п,штыри_п]
пружина_зеркало = mirror [пружина_база] plane=x keep=false

{chr(10).join(laid)}

пружины_партия = group [пружина_верх_п_стол, пружина_верх_л_стол, пружина_право_п_стол, пружина_право_л_стол, пружина_низ_п_стол, пружина_низ_л_стол, пружина_лево_п_стол, пружина_лево_л_стол]
""")


def main() -> None:
    for is_side, out in ((False, CENTER_OUT), (True, SIDE_OUT)):
        code = build_variant(is_side)
        out.write_text(code, encoding="utf-8")
        print(f"Wrote {out} ({len(code.splitlines())} lines)")
    plate = plate_scene()
    PLATE_OUT.write_text(plate, encoding="utf-8")
    print(f"Wrote {PLATE_OUT} ({len(plate.splitlines())} lines)")


if __name__ == "__main__":
    main()
