#!/usr/bin/env python3
"""Генератор двух сценариев клевера V18 с упрощёнными 3-ногими сердцами:
1) forma/examples/clover_keychain_led_v18_center.forma — с центральным LED (на базе V17 CENTER)
2) forma/examples/clover_keychain_led_v18_side.forma   — с торцевым LED (на базе V16 SIDE)

Внешний облик корпуса, крышки, ползунка, винтов, ушка, электроники и самих шляпок
сердец полностью сохранён. Отдельные пластинчатые пружины, полки, анкеры и сложные
многоуровневые пазы удалены: каждое сердце стало единой деталью с 3 ножками:
  - 2 боковые ножки — плоские S-образные пружины-гармошки для возврата в исходное положение;
  - 1 центральная ножка — упругая лапка с выступом, щёлкающая о ответный выступ в корпусе.
"""

from __future__ import annotations

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"

CENTER_SRC = EXAMPLES / "clover_keychain_led_v17_center.forma"
SIDE_SRC = EXAMPLES / "clover_keychain_led_v16_side.forma"

CENTER_OUT = EXAMPLES / "clover_keychain_led_v18_center.forma"
SIDE_OUT = EXAMPLES / "clover_keychain_led_v18_side.forma"


def fmt_pts(pts: list[tuple[float, float]]) -> str:
    return "[" + ",".join(f"[{x:.5f},{y:.5f}]" for x, y in pts) + "]"


def arc_pts(cx: float, cy: float, r: float, a0_deg: float, a1_deg: float, n: int) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for i in range(n + 1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * i / n)
        out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def dedup_poly(pts: list[tuple[float, float]], eps: float = 1e-6) -> list[tuple[float, float]]:
    cleaned: list[tuple[float, float]] = []
    for p in pts:
        if not cleaned or math.hypot(p[0] - cleaned[-1][0], p[1] - cleaned[-1][1]) > eps:
            cleaned.append(p)
    if len(cleaned) > 1 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) <= eps:
        cleaned.pop()
    return cleaned


def build_serpentine_bellows_xz(xc: float = 4.85) -> list[tuple[float, float]]:
    """Строит замкнутый 2D-профиль плоской S-гармошки в плоскости (X, Z).

    Координаты Z сдвинуты относительно нижней точки гармошки z_base = 0.49,
    чтобы при нажатии (press_*) гармошка легко сжималась по Z через scale вокруг z=0,
    оставаясь скреплённой снизу с опорной ножкой и сверху — с шейкой шляпки.
    Диапазон гармошки в канонических координатах (face_z = 4.20):
      X in [xc - 1.60, xc + 1.60] = [3.25, 6.45] (ширина 3.20 мм),
      Z in [0.49, 3.95] (высота 3.46 мм: 6 полок по 0.36 мм + 5 зазоров по 0.26 мм).
    """
    z_base = 0.49
    a = 0.18          # полутолщина ленты (полная толщина витка t = 0.36 мм)
    r_mid = 0.31      # средний радиус разворота (шаг между полками p = 0.62 мм, зазор g = 0.26 мм)
    r_out = r_mid + a # 0.49 мм
    r_in = r_mid - a  # 0.13 мм
    u_turn = 1.11     # координата центров дуг: габарит u_turn + r_out = 1.60 мм

    # 6 горизонтальных уровней средней линии (от верхнего к нижнему), относительно z_base:
    # z_abs = [3.77, 3.15, 2.53, 1.91, 1.29, 0.67]
    z = [3.77 - z_base - k * (2 * r_mid) for k in range(6)]

    # Обход контура ленты: сначала по «верхней/правой» стороне от начала (u=-0.55, z0) до конца (u=-0.55, z5),
    # затем торец и обратно по противоположной стороне ленты.
    u_start = -0.55  # заходит под верхнюю шейку ([-0.55, +0.55])
    u_end = -0.55    # заходит над нижней опорной ножкой ([-0.55, +0.55])

    fwd: list[tuple[float, float]] = []
    # Верхняя полка z[0]: слева направо до правого разворота #1 (наружная дуга)
    fwd.append((u_start, z[0] + a))
    fwd.extend(arc_pts(+u_turn, (z[0] + z[1]) / 2, r_out, 90, -90, 12))
    # Полка z[1]: справа налево до левого разворота #2 (внутренняя дуга)
    fwd.extend(arc_pts(-u_turn, (z[1] + z[2]) / 2, r_in, 90, 270, 10))
    # Полка z[2]: слева направо до правого разворота #3 (наружная дуга)
    fwd.extend(arc_pts(+u_turn, (z[2] + z[3]) / 2, r_out, 90, -90, 12))
    # Полка z[3]: справа налево до левого разворота #4 (внутренняя дуга)
    fwd.extend(arc_pts(-u_turn, (z[3] + z[4]) / 2, r_in, 90, 270, 10))
    # Полка z[4]: слева направо до правого разворота #5 (наружная дуга)
    fwd.extend(arc_pts(+u_turn, (z[4] + z[5]) / 2, r_out, 90, -90, 12))
    # Нижняя полка z[5]: справа до центра (нижняя грань z[5] - a = 0.0)
    fwd.append((u_end, z[5] - a))

    bwd: list[tuple[float, float]] = []
    # Обратный ход от низа к верху по другой стороне ленты:
    bwd.append((u_end, z[5] + a))
    # Внутренняя дуга правого разворота #5
    bwd.extend(arc_pts(+u_turn, (z[4] + z[5]) / 2, r_in, -90, 90, 10))
    # Наружная дуга левого разворота #4
    bwd.extend(arc_pts(-u_turn, (z[3] + z[4]) / 2, r_out, 270, 90, 12))
    # Внутренняя дуга правого разворота #3
    bwd.extend(arc_pts(+u_turn, (z[2] + z[3]) / 2, r_in, -90, 90, 10))
    # Наружная дуга левого разворота #2
    bwd.extend(arc_pts(-u_turn, (z[1] + z[2]) / 2, r_out, 270, 90, 12))
    # Внутренняя дуга правого разворота #1
    bwd.extend(arc_pts(+u_turn, (z[0] + z[1]) / 2, r_in, -90, 90, 10))
    bwd.append((u_start, z[0] - a))

    # При rotate angle=90 axis=x локальные (x2d, y2d, z_extrude) переходят в (X=x2d, Y=-z_extrude, Z=y2d)
    pts = [(xc + u, zz) for u, zz in (fwd + bwd)]
    return dedup_poly(pts)


def build_center_click_leg_yz() -> list[tuple[float, float]]:
    """Строит 2D-профиль центральной щёлкающей ножки (по образцу image-1.png).

    В локальных координатах экструзии до поворота (u, v) -> после rotate angle=90 axis=y
    и последующего сдвига: мы используем rotate angle=90 axis=x + rotate angle=90 axis=z,
    где (x2d, y2d) переходит напрямую в мировые (Y = x2d, Z = y2d), а экструзия идёт по X!
    Проверим:
      extrude в XY с height=1.60 (z in [0, 1.60])
      rotate angle=90 axis=x -> (x, -z, y)
      rotate angle=90 axis=z -> (z, x, y) -> X in [0, 1.60], Y = x2d, Z = y2d!
      translate offset=[-0.80, 0, 0] -> X in [-0.80, +0.80], Y = x2d, Z = y2d!
    """
    pts: list[tuple[float, float]] = [
        # Корень внутри шляпки (выше потолка внутренней выборки Z=4.90)
        (11.78, 5.15),
        (12.62, 5.15),
        # Плавная галтель у основания передней грани ножки (как на схеме image-1)
        *arc_pts(12.60, 4.78, 0.12, 90, 180, 5),
        # Прямая вертикальная передняя грань ножки Y=12.48 до начала выступа
        (12.48, 3.16),
        # Верхний скос щёлкающего выступа и скруглённый носик (Y_max = 12.80, Z_центр = 2.89)
        *arc_pts(12.71, 2.89, 0.09, 50, -50, 7),
        # Нижний заходный скос выступа к подошве ножки
        (12.46, 2.58),
        *arc_pts(12.38, 2.61, 0.08, -35, -90, 4),
        # Плоская со скруглением подошва ножки (Z_min = 2.53; при press=1.0 -> Z=1.53 > дна 1.45)
        *arc_pts(12.12, 2.61, 0.08, -90, -175, 4),
        # Плавно сужающаяся задняя грань упругой ножки (как на схеме image-1)
        (11.92, 4.78),
        *arc_pts(11.80, 4.78, 0.12, 0, 90, 5),
    ]
    return dedup_poly(pts)


def build_body_catch_wall_yz() -> list[tuple[float, float]]:
    """Строит 2D-профиль ответной стенки с гнездом покоя и выступом щелчка в корпусе.

    Координаты (Y = x2d, Z = y2d), ширина по X = 2.40 мм (X in [-1.20, +1.20], вплавлена
    в боковые стенки центрального паза X = ±1.15, заднюю стенку Y = 13.85 и дно Z = 1.45).
    Геометрия рабочей левой грани (-Y):
      - Z = 3.72..3.36: скруглённая вершина (как на image-1) и заходная фаска для сборки;
        при press=1.0 потолок выборки шляпки опускается до Z=3.90, оставляя 0.18 мм зазора.
      - Z = 3.36..3.28 (Y = 12.62): верхний удерживающий буртик (зазор 0.14 мм до стебля Y=12.48,
        перекрытие 0.18 мм с зубом Y=12.80 — сердце не выпадает вверх).
      - Z = 3.28..2.74 (Y = 12.88): верхняя лунка покоя #1 (как на image-1); при press=0
        зуб (Y_max=12.80, Z=2.89) свободно лежит в лунке без пересечения (overlap = 0).
      - Z = 2.74..2.06 (вершина Y = 12.58 на Z = 2.42): гребень щелчка; при press ≈ 0.45..0.55
        зуб упруго отгибает центральную ножку на ~0.22 мм и перещёлкивает через гребень.
      - Z = 2.06..1.40 (Y = 12.90): нижняя лунка #2 после щелчка; при press = 1.0 (heart_demo)
        зуб (Z=1.89) свободно располагается ниже гребня без пересечения (overlap = 0).
    """
    pts: list[tuple[float, float]] = [
        # Основание в теле корпуса ниже дна кармана сердца (Z <= 2.98, вплавлено в заднюю стенку 13.85 и дно 1.45)
        (12.90, 1.38),
        (14.05, 1.38),
        (14.05, 2.96),
        # Плавное плечо сзади сверху (точно по силуэту серой детали на image-1, полностью внутри выборки шляпки)
        *arc_pts(13.56, 3.20, 0.24, -90, -180, 5),
        # Скруглённая макушка стенки на Z = 3.70
        *arc_pts(13.18, 3.58, 0.12, 0, 90, 4),
        *arc_pts(12.74, 3.58, 0.12, 90, 150, 4),
        # Верхний удерживающий поясок Y = 12.62 (запирает сердце в корпусе)
        (12.62, 3.36),
        (12.62, 3.28),
        # Лунка покоя #1 (при press=0 зуб свободно сидит здесь)
        (12.88, 3.08),
        (12.88, 2.68),
        # Выступ (гребень) щелчка с плавно скруглённой вершиной Y=12.58, Z=2.40
        *arc_pts(12.66, 2.40, 0.08, 135, 225, 7),
        # Выход в нижнюю лунку #2 после щелчка (при press=0.85..1.0 зуб полностью свободен)
        (12.90, 2.08),
    ]
    return dedup_poly(pts)


def rounded_rect_xy(cx: float, cy: float, sx: float, sy: float, r: float, n_corner: int = 4) -> list[tuple[float, float]]:
    hx, hy = sx / 2 - r, sy / 2 - r
    pts: list[tuple[float, float]] = []
    for ox, oy, a0, a1 in [
        (+hx, +hy, 0, 90),
        (-hx, +hy, 90, 180),
        (-hx, -hy, 180, 270),
        (+hx, -hy, 270, 360),
    ]:
        pts.extend(arc_pts(cx + ox, cy + oy, r, a0, a1, n_corner))
    return dedup_poly(pts)


def make_pocket_and_catch_block(is_side: bool) -> str:
    """Генерирует блок вырезов в корпусе под 3-ногие сердца и ответные стенки щелчка."""
    bellows_well_r = fmt_pts(rounded_rect_xy(4.85, 18.80, 3.54, 1.32, 0.25))
    stem_well_r = fmt_pts(rounded_rect_xy(4.85, 18.80, 1.50, 1.32, 0.22))
    click_well = fmt_pts(rounded_rect_xy(0.0, 12.55, 2.30, 2.60, 0.25))
    catch_prof = fmt_pts(build_body_catch_wall_yz())

    side_shift_cut = "\nмеханика_вырез_мест = translate [механика_вырез_мест] offset=[0,0,-0.2]" if is_side else ""
    side_shift_catch = "\nстенка_щелчка_мест = translate [стенка_щелчка_мест] offset=[0,0,-0.2]" if is_side else ""

    return f"""# Упрощённые вырезы под 3 ножки каждого сердца (без полок, анкеров и отдельных пружин):
# 1) Два боковых колодца под плоские пружины-гармошки (широкая верхняя часть + направляющее гнездо ножки)
колодец_гармошки_верх_п_проф = extrude profile={bellows_well_r} height=3.85
колодец_гармошки_верх_п = translate [колодец_гармошки_верх_п_проф] offset=[0,0,0.42]
колодец_гармошки_низ_п_проф = extrude profile={stem_well_r} height=1.35
колодец_гармошки_низ_п = translate [колодец_гармошки_низ_п_проф] offset=[0,0,-0.80]
колодец_гармошки_п = union [колодец_гармошки_верх_п,колодец_гармошки_низ_п]
колодец_гармошки_л = mirror [колодец_гармошки_п] plane=x keep=false
# 2) Центральный глухой паз под щёлкающую ножку (изолирован сплошным дном от отсека и канала LED)
паз_щелчка_проф = extrude profile={click_well} height=2.85
паз_щелчка = translate [паз_щелчка_проф] offset=[0,0,1.45]
механика_вырез_мест = union [карман_сердца_мест,вход_сердца_мест,колодец_гармошки_п,колодец_гармошки_л,паз_щелчка]{side_shift_cut}

# Ответная стенка с лункой покоя и выступом щелчка внутри центрального паза (по схеме image-1)
стенка_щелчка_проф = extrude profile={catch_prof} height=2.00
стенка_щелчка_пов1 = rotate [стенка_щелчка_проф] angle=90 axis=x
стенка_щелчка_пов2 = rotate [стенка_щелчка_пов1] angle=90 axis=z
стенка_щелчка_мест = translate [стенка_щелчка_пов2] offset=[-1.00,0,0]{side_shift_catch}

рез_кнопка_верх = rotate [механика_вырез_мест] angle=0 axis=z
зацеп_корпус_верх = rotate [стенка_щелчка_мест] angle=0 axis=z
рез_кнопка_право = rotate [механика_вырез_мест] angle=-90 axis=z
зацеп_корпус_право = rotate [стенка_щелчка_мест] angle=-90 axis=z
рез_кнопка_низ = rotate [механика_вырез_мест] angle=180 axis=z
зацеп_корпус_низ = rotate [стенка_щелчка_мест] angle=180 axis=z
рез_кнопка_лево = rotate [механика_вырез_мест] angle=90 axis=z
зацеп_корпус_лево = rotate [стенка_щелчка_мест] angle=90 axis=z"""


def make_hearts_3leg_block(is_side: bool, cap_lines: str) -> str:
    """Генерирует блок сердец: сохранённая внешняя шляпка + 3 ножки (2 гармошки + 1 щёлкающая)."""
    bellows_xz = fmt_pts(build_serpentine_bellows_xz(xc=4.85))
    click_yz = fmt_pts(build_center_click_leg_yz())

    z_off = "-0.2" if is_side else "0.0"

    petals_code: list[str] = []
    for ru_name, press_var, angle, color in [
        ("верх", "press_top", 0, "#66d976"),
        ("право", "press_right", -90, "#f5c84c"),
        ("низ", "press_bottom", 180, "#eb6b83"),
        ("лево", "press_left", 90, "#41bfd0"),
    ]:
        petals_code.append(f"""# Сердце «{ru_name}»: сжатие гармошек при нажатии {press_var} и подъём heart_lift для обзора
коэф_гарм_{ru_name} = derive (3.46 - {press_var}) / 3.46
верх_{ru_name} = translate [сердце_верх_узел] offset=[0,0,-{press_var}]
гарм_{ru_name}_масштаб = scale [гармошки_пара_база] factor=[1,1,коэф_гарм_{ru_name}]
гарм_{ru_name} = translate [гарм_{ru_name}_масштаб] offset=[0,0,0.49]
лист_{ru_name}_мест = union [верх_{ru_name},гарм_{ru_name},опоры_гармошек_пара]
лист_{ru_name}_сдвиг = translate [лист_{ru_name}_мест] offset=[0,0,{z_off} + heart_lift]
лист_{ru_name} = rotate [лист_{ru_name}_сдвиг] angle={angle} axis=z
color лист_{ru_name} {color} rough=0.58""")

    petals_joined = "\n".join(petals_code)

    return f"""{cap_lines}
# Скрытая внутренняя поднутренняя выборка по центру снизу шляпки (снаружи не видна, свод 0,75 мм)
выборка_щелчка_шляпки = box size=[2.50,3.10,0.90] at=[0,12.65,4.00] round=0.18 detail=2
сердце_оболочка = difference [сердце_заг,выборка_щелчка_шляпки]

# Ножки 1 и 2: две симметричные плоские S-образные пружины-гармошки возврата (по образцу image-2/image-3)
шейка_гарм_п = box size=[1.10,1.00,0.58] at=[4.85,18.80,3.77] round=0.08 detail=2
шейка_гарм_л = mirror [шейка_гарм_п] plane=x keep=false
гармошка_мех_п_проф = extrude profile={bellows_xz} height=1.00
гармошка_мех_п_пов = rotate [гармошка_мех_п_проф] angle=90 axis=x
гармошка_мех_п = translate [гармошка_мех_п_пов] offset=[0,19.30,0]
гармошка_мех_л = mirror [гармошка_мех_п] plane=x keep=false
гармошки_пара_база = union [гармошка_мех_п,гармошка_мех_л]
опора_гарм_п = box size=[1.10,1.00,1.42] at=[4.85,18.80,-0.75] round=0.08 detail=2
опора_гарм_л = mirror [опора_гарм_п] plane=x keep=false
опоры_гармошек_пара = union [опора_гарм_п,опора_гарм_л]

# Ножка 3 (центральная): упругая ножка с выступом, издающая щелчок о зацеп корпуса (по образцу image-1)
ножка_щелчка_проф = extrude profile={click_yz} height=1.60
ножка_щелчка_пов1 = rotate [ножка_щелчка_проф] angle=90 axis=x
ножка_щелчка_пов2 = rotate [ножка_щелчка_пов1] angle=90 axis=z
ножка_щелчка = translate [ножка_щелчка_пов2] offset=[-0.80,0,0]

# Верхний жёсткий узел сердца (шляпка + центральная ножка + верхние шейки гармошек)
сердце_верх_узел = union [сердце_оболочка,шейка_гарм_п,шейка_гарм_л,ножка_щелчка]
сердце_верх_узел = simplify [сердце_верх_узел] tolerance=0.00001

{petals_joined}"""


def make_protection_block() -> str:
    return """# Защита стенок вокруг центрального паза щелчка и двух боковых колодцев гармошек от внутренней выборки
защита_щелчка_мест = box size=[4.4,5.4,8.0] at=[0,12.55,-4.2]
защита_гарм_п_мест = box size=[5.4,3.2,8.0] at=[4.85,18.80,-4.2]
защита_гарм_л_мест = mirror [защита_гарм_п_мест] plane=x keep=false
защита_кнопки_мест = union [защита_щелчка_мест,защита_гарм_п_мест,защита_гарм_л_мест]
защита_кнопки_верх = rotate [защита_кнопки_мест] angle=0 axis=z
защита_кнопки_право = rotate [защита_кнопки_мест] angle=-90 axis=z
защита_кнопки_низ = rotate [защита_кнопки_мест] angle=180 axis=z
защита_кнопки_лево = rotate [защита_кнопки_мест] angle=90 axis=z"""


def extract_between(text: str, start_marker: str, end_marker: str) -> str:
    i = text.index(start_marker)
    j = text.index(end_marker, i)
    return text[i:j]


def add_heart_lift_param(text: str) -> str:
    old = 'param explode=0 min=0 max=14 step=14 label="Разнести крышку и её винты" unit="мм"'
    new = (
        old
        + '\nparam heart_lift=0 min=0 max=12 step=12 label="Поднять сердца для обзора 3 ножек" unit="мм"'
    )
    assert old in text
    text = text.replace(old, new, 1)

    for p_name in ("left", "right", "exploded", "heart_demo"):
        target = f"preset {p_name} "
        assert target in text
        text = text.replace(target, f"preset {p_name} heart_lift=0 ", 1)

    anchor = "preset heart_demo heart_lift=0 slider_pos=0 explode=0 press_top=1 press_right=0 press_bottom=0 press_left=0"
    assert anchor in text
    text = text.replace(
        anchor,
        anchor
        + "\npreset hearts_up heart_lift=10 slider_pos=0 explode=0 press_top=0 press_right=0 press_bottom=0 press_left=0",
        1,
    )
    return text


def build_center_v18() -> str:
    src = CENTER_SRC.read_text(encoding="utf-8")

    # 1. Обновляем шапку комментариев
    header = """# КЛЕВЕР V18 CENTER — ВЕРСИЯ С ЦЕНТРАЛЬНЫМ LED И УПРОЩЁННЫМИ 3-НОГИМИ СЕРДЦАМИ.
# Полностью сохранён внешний облик корпуса, крышки, винтов, ползунка и сердечек V17 CENTER.
# У каждого сердца 3 интегрированные ножки (отдельные пластинчатые пружины и полки удалены):
#   - 2 боковые ножки — плоские пружины-гармошки возврата после клика;
#   - 1 центральная ножка — упругая лапка с выступом, издающая щелчок о зацеп в корпусе.
# Пресет hearts_up (или параметр heart_lift=10) поднимает сердца над корпусом для обзора ножек и пазов.
"""
    body_start = src.index("param slider_pos=0")
    txt = header + "\n" + src[body_start:]
    txt = add_heart_lift_param(txt)

    # 2. Сохраняем только наружные карман_сердца_мест и вход_сердца_мест, заменяя старую механику пазов и сердец
    cap_lines = extract_between(
        txt,
        "# Толщина колпачка 1,60 мм;",
        "# Снизу сохранена выемка под полки;",
    ).rstrip()

    old_mech_start = txt.index("# Пружина вставляется со сдвигом +1,9 мм")
    old_mech_end = txt.index("# STL: корпус отсека 24×31×6,5 мм")
    new_mech_and_hearts = (
        make_pocket_and_catch_block(is_side=False)
        + "\n\n"
        + make_hearts_3leg_block(is_side=False, cap_lines=cap_lines)
        + "\n\n"
    )
    txt = txt[:old_mech_start] + new_mech_and_hearts + txt[old_mech_end:]

    # 3. Обновляем защиту кнопок от внутренней выборки облегчения
    prot_start = txt.index("защита_кнопки_мест = extrude")
    prot_end = txt.index("# V8: кольцо LED увеличено")
    txt = txt[:prot_start] + make_protection_block() + "\n" + txt[prot_end:]

    # 4. Заменяем старые гребни/полки в сборке корпуса на зацеп_корпус_*
    old_union = "корпус_клевера = union [корпус_черновик,ушко,гребень_верх,гребень_право,гребень_низ,гребень_лево,полки_верх,полки_право,полки_низ,полки_лево]"
    new_union = "корпус_клевера = union [корпус_черновик,ушко,зацеп_корпус_верх,зацеп_корпус_право,зацеп_корпус_низ,зацеп_корпус_лево]"
    assert old_union in txt
    txt = txt.replace(old_union, new_union, 1)
    return txt


def build_side_v18() -> str:
    src = SIDE_SRC.read_text(encoding="utf-8")

    header = """# КЛЕВЕР V18 SIDE — ВЕРСИЯ С ТОРЦЕВЫМ LED И УПРОЩЁННЫМИ 3-НОГИМИ СЕРДЦАМИ.
# Полностью сохранён внешний облик корпуса, крышки, винтов, ползунка, торцевого LED и сердечек V16 SIDE.
# У каждого сердца 3 интегрированные ножки (отдельные пластинчатые пружины и полки удалены):
#   - 2 боковые ножки — плоские пружины-гармошки возврата после клика;
#   - 1 центральная ножка — упругая лапка с выступом, издающая щелчок о зацеп в корпусе.
# Пазы сердец глухие и изолированы сплошной стенкой от канала торцевого LED и батарейного отсека.
# Пресет hearts_up (или параметр heart_lift=10) поднимает сердца над корпусом для обзора ножек и пазов.
"""
    body_start = src.index("param slider_pos=0")
    txt = header + "\n" + src[body_start:]
    txt = add_heart_lift_param(txt)

    cap_lines = extract_between(
        txt,
        "# Толщина колпачка 1,60 мм;",
        "сердце_корень_люфт = box",
    ).rstrip()

    old_mech_start = txt.index("# Пружина вставляется со сдвигом +1,9 мм")
    old_mech_end = txt.index("# STL: корпус отсека 24×31×6,5 мм")
    new_mech_and_hearts = (
        make_pocket_and_catch_block(is_side=True)
        + "\n\n"
        + make_hearts_3leg_block(is_side=True, cap_lines=cap_lines)
        + "\n\n"
    )
    txt = txt[:old_mech_start] + new_mech_and_hearts + txt[old_mech_end:]

    prot_start = txt.index("защита_кнопки_мест = extrude")
    prot_end = txt.index("# Сохранён прежний защитный контур в центре;")
    txt = txt[:prot_start] + make_protection_block() + "\n" + txt[prot_end:]

    old_union = "корпус_клевера = union [корпус_черновик,ушко,LED_крепление,LED_оболочки,гребень_верх,гребень_право,гребень_низ,гребень_лево,полки_верх,полки_право,полки_низ,полки_лево]"
    new_union = "корпус_клевера = union [корпус_черновик,ушко,LED_крепление,LED_оболочки,зацеп_корпус_верх,зацеп_корпус_право,зацеп_корпус_низ,зацеп_корпус_лево]"
    assert old_union in txt
    txt = txt.replace(old_union, new_union, 1)

    # Упрощённые пазы сердец больше не доходят до зоны резистора (Z <= -2.2), поэтому старая заплатка ограда_резистора не нужна:
    old_res_guard = """ограда_сердец_вставка = translate [ограда_отсека] offset=[0,0,0]
# По бокам резистора — отдельная обтекающая локальная перегородка.
ограда_резистора_заг = box size=[19.6,3.25,4.2] at=[2.9,16.5,-5.8]
ограда_резистора = intersect [ограда_резистора_заг,карманы_сердец]"""
    new_res_guard = "ограда_сердец_вставка = difference [ограда_отсека,карманы_сердец]"
    assert old_res_guard in txt
    txt = txt.replace(old_res_guard, new_res_guard, 1)
    txt = txt.replace(
        "корпус_клевера = union [корпус_клевера,ограда_сердец_вставка,ограда_резистора,потолок_сплошной]",
        "корпус_клевера = union [корпус_клевера,ограда_сердец_вставка,потолок_сплошной]",
        1,
    )

    # Удаляем старую микроподрезку под удалённый боковой ход_щелчка
    old_clean = """# Локальная очистка микрокромки на стыке кармана верхнего сердца
# и буртика: не отменяет проверки печати или хода сердца.
LED_очистка_перехода = box size=[0.4,1.0,1.4] at=[1.05,19.5,2.7]
корпус_клевера = difference [корпус_клевера,LED_очистка_перехода]
"""
    assert old_clean in txt
    txt = txt.replace(old_clean, "", 1)

    return txt


def main() -> None:
    center_code = build_center_v18()
    side_code = build_side_v18()
    CENTER_OUT.write_text(center_code, encoding="utf-8")
    SIDE_OUT.write_text(side_code, encoding="utf-8")
    print(f"Wrote {CENTER_OUT} ({len(center_code.splitlines())} lines)")
    print(f"Wrote {SIDE_OUT} ({len(side_code.splitlines())} lines)")


if __name__ == "__main__":
    main()
