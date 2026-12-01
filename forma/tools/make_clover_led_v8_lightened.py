"""Create an experimental V8 *from the saved slotted reconstruction of V7*.

The input V7 was itself reconstructed from V5; it is not the lost original.
Its exact SHA-256 is pinned so a different version cannot silently become the
basis. Older files are never rewritten. The Forma outputs remain editable.
No component has been physically measured, assembled or printed. The slimmer
spring, clips and printed non-ISO P3 x 0.8 thread require physical fit tests.
"""
from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path
import sys

import manifold3d as mf
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.run import build  # noqa: E402
from make_clover_led_threaded_prototype import fmt, replace_once  # noqa: E402
from make_clover_led_hidden_clicker_prototype import (  # noqa: E402
    HEART_Y, ellipse_profile, heart_profiles,
)
from make_clover_led_inset_clicker_prototype import polygon  # noqa: E402
import make_clover_led_integrated_clips_v5 as v5  # noqa: E402
import make_clover_led_open_chamber_v7_restored as v7  # noqa: E402

EXAMPLES = ROOT / "examples"
SOURCE = v7.ASSEMBLY_SLOTTED
SOURCE_SHA256 = "930f9231b6b8f237701bc12e44810f9e1ae299c9076e75545408c4eaf2274f2d"
ASSEMBLY = EXAMPLES / "clover_keychain_led_v8_lightened.forma"
PLATE = EXAMPLES / "clover_keychain_led_v8_lightened_print_plate.forma"
BUTTON_TEST = EXAMPLES / "clover_keychain_led_v8_lightened_button_test.forma"
SLIDER_TEST = EXAMPLES / "clover_keychain_led_v8_lightened_slider_test.forma"
LED_TEST = EXAMPLES / "clover_keychain_led_v8_lightened_led_test.forma"
HOLDER_TEST = EXAMPLES / "clover_keychain_led_v8_lightened_holder_test.forma"
THREAD_TEST = EXAMPLES / "clover_keychain_led_v8_lightened_thread_test.forma"

INTRO = '''# КЛЕВЕР V8: ОБЛЕГЧЁННАЯ ОПЫТНАЯ РЕВИЗИЯ ИЗ V7 RESTORED SLOTTED.
# Основа: clover_keychain_led_open_chamber_v7_restored_slotted.forma.
# Восстановленная V7 — новая реконструкция по V5, не потерянный оригинал V7.
# V5 и восстановленная V7 не перезаписываются. Исходная V6 не найдена.
# ЭТО НЕПРОВЕРЕННЫЙ ПРОТОТИП, НЕ ГОТОВОЕ ИЗДЕЛИЕ И НЕ ЭЛЕКТРОСХЕМА.
# Сцену с условной электроникой, батарейкой и проводами НЕ ПЕЧАТАТЬ целиком.
# Печатные детали и пробники — отдельные раскладки; сначала печатайте пробники.
# Размеры реального отсека, крышки, проводов, выключателя и LED не измерены.
# Усилие/возврат тонкой пружины, защёлки, ресурс, изоляция и безопасность
# не подтверждены. Р3×0,8 — собственная печатная резьба, не стандартный M3.
# Ориентир сопло 0,4 мм; в своём слайсере обязательно проверить каждый слой.

'''


def perimeter_pockets(source: str) -> str:
    """Shallow pockets guarded by actual V7 voids, D seat, screws and clips.

    The old cavities and D seat get 1.25 mm XY keepouts at the cut's level;
    2.5 mm is kept from the outer contour, larger guards cover the clips and
    the end chamber. An opening removes sub-0.86-mm pockets and rounds ends.
    These are geometric constraints, not a structural-strength certification.
    """
    result = build(source, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    obj = lambda name: result.scene.objects[name].manifold
    round_join = mf.JoinType.Round
    outer = obj("заготовка_корпуса").slice(-11.0).offset(-2.5, round_join, 2, 64).simplify(.005)
    d_seat = obj("D_вырез").slice(-10.0).offset(1.25, round_join, 2, 64).simplify(.005)
    previous = mf.CrossSection()
    for name in ("вес_верх", "вес_право", "вес_низ", "вес_лево"):
        previous += obj(name).slice(-10.0)
    previous = previous.offset(1.25, round_join, 2, 32).simplify(.005)
    bolts = (mf.CrossSection.circle(3.9, 64).translate([15.6, 0]) +
             mf.CrossSection.circle(3.9, 64).translate([-15.6, 0]))
    clips = (mf.CrossSection.square([4.6, 7.8], True).translate([12.3, 9.625]) +
             mf.CrossSection.square([4.6, 7.8], True).translate([-12.3, 9.625]))
    chamber = mf.CrossSection.square([20.6, 7.7], True).translate([0, 14.95])
    pockets = (outer - (d_seat + previous + bolts + clips + chamber))
    pockets = pockets.offset(-.43, round_join, 2, 32).offset(.43, round_join, 2, 32).simplify(.01)
    profiles = []
    for raw in pockets.to_polygons():
        pts = np.asarray(raw, dtype=float)
        signed = float(np.sum(pts[:, 0]*np.roll(pts[:, 1], -1) - pts[:, 1]*np.roll(pts[:, 0], -1))/2)
        if signed <= 0:
            raise ValueError("Unexpected hole in a perimeter pocket")
        profiles.append((round(float(np.mean(pts[:, 0])), 5), round(float(np.mean(pts[:, 1])), 5), pts))
    profiles.sort(key=lambda row: (row[1], row[0]))
    if len(profiles) != 8:
        raise ValueError(f"Expected eight guarded perimeter pockets, got {len(profiles)}")
    lines = ['''# V8: 8 раздельных углублений сзади глубиной около 1,50 мм. Маски при построении:
# от края корпуса 2,5 мм, от D-посадки и старых карманов 1,25 мм;
# стойки винтов, четыре корня лапок и камера защищены отдельно.
# Радиус сглаживания контура 0,43 мм; прочность без печати не гарантируется.''']
    for i, (_, _, pts) in enumerate(profiles, 1):
        line = [[round(float(x), 6), round(float(y), 6)] for x, y in pts]
        lines.extend((f"карман_облегчения_{i}_проф = extrude profile={fmt(line)} height=1.62",
                      f"карман_облегчения_{i} = translate [карман_облегчения_{i}_проф] offset=[0,0,-11.41]"))
    lines.append("карманы_облегчения = union [" + ",".join(f"карман_облегчения_{i}" for i in range(1, 9)) + "]")
    return "\n".join(lines)


def heart_changes(text: str) -> str:
    opening, _ = heart_profiles()
    local = [[x, round(y-HEART_Y, 6)] for x, y in opening]
    old = "карман_сердца_мест = translate [карман_сердца_мест] offset=[0,0,3.0]"
    extra = f'''{old}
# Плавный вход посадки: прибавка от нуля до примерно 0,16 мм на лице.
# Основной зазор сердца 0,30 мм на рабочей глубине не уменьшается.
вход_сердца_мест = extrude profile={fmt(local)} height=0.36 scale_top=1.02
вход_сердца_мест = translate [вход_сердца_мест] offset=[0,{HEART_Y},3.89]'''
    text = replace_once(text, old, extra)
    guide = v7.rounded_rect(0, 0, 2.05, 2.05, .12, 5)
    guide_extra = f'''# Скруглённые раструбы на входе двух направляющих ножек сердца.
вход_ножки_проф = extrude profile={fmt(guide)} height=0.40 scale_top=1.15
вход_ножки_л = translate [вход_ножки_проф] offset=[-5.2,18.7,2.68]
вход_ножки_п = mirror [вход_ножки_л] plane=x keep=false
'''
    old = next(line for line in text.splitlines() if line.startswith("механика_вырез_мест = union "))
    new = old.replace("[карман_сердца_мест,", "[карман_сердца_мест,вход_сердца_мест,вход_ножки_л,вход_ножки_п,")
    text = replace_once(text, old, guide_extra + new)
    # Flare and round the underside of the cap's spring-root recess. It only
    # enlarges the old recess, and never reaches the outer face/working teeth.
    prof = v7.rounded_rect(0, 0, 2.72, 5.32, .16, 5)
    old = "сердце_оболочка = difference [сердце_заг,сердце_корень_люфт]"
    extra = f'''# Закруглённый, сужающийся к верху вход выемки под корень пружины.
# Рабочие зубцы не скруглены: их размеры и посадку проверить пробником.
сердце_корень_вход_проф = extrude profile={fmt(prof)} height=0.30 scale_top=0.94
сердце_корень_вход = translate [сердце_корень_вход_проф] offset=[-5.4,15.6,4.03]
сердце_оболочка = difference [сердце_заг,сердце_корень_люфт,сердце_корень_вход]'''
    text = replace_once(text, old, extra)
    # Small concave, 45-degree root transitions in the underside of the two
    # long guide legs; the detent and the tips keep their V7 working profile.
    anchor = "сердце_мест = union [сердце_оболочка,пята,фиксатор_сердца,ножка_л,ножка_п,ножка_щелчка]"
    chamfer = '''# Небольшие переходы у корней направляющих ножек с внутренней стороны.
переход_ножки_внеш_проф = extrude profile=[[-5.67,4.05],[-5.5,3.88],[-5.5,4.08],[-5.67,4.08]] height=1.0
переход_ножки_внутр_проф = extrude profile=[[-4.9,3.88],[-4.73,4.05],[-4.73,4.08],[-4.9,4.08]] height=1.0
переход_ножки_проф = union [переход_ножки_внеш_проф,переход_ножки_внутр_проф]
переход_ножки_пов = rotate [переход_ножки_проф] angle=90 axis=x
переход_ножки_л = translate [переход_ножки_пов] offset=[0,19.2,0]
переход_ножки_п = mirror [переход_ножки_л] plane=x keep=false
сердце_мест = union [сердце_оболочка,пята,фиксатор_сердца,ножка_л,ножка_п,ножка_щелчка,переход_ножки_л,переход_ножки_п]'''
    return replace_once(text, anchor, chamfer)


def spring_changes(text: str) -> str:
    # A 0.08 mm 45-degree chamfer at all four long outside edges. The section
    # is swept by the original V7 node-hulls, so the illustrated press pose is
    # still parameterised. Thickness becomes 0.8 instead of 1.0 mm.
    profile = [[-1.10, .08], [-1.02, 0], [1.02, 0], [1.10, .08],
               [1.10, .72], [1.02, .80], [-1.02, .80], [-1.10, .72]]
    anchor = "сердце_мест = simplify [сердце_мест] tolerance=0.00001"
    section = f'''{anchor}

# V8: пружина 0,8 мм толщиной; наружные длинные рёбра с фаской 0,08 мм.
# Сквозная прорезь 9,0×0,6 мм со скруглёнными концами R0,3; две ветви
# по 0,8 мм в плане. Это может СИЛЬНО изменить возврат и ресурс: сравнить
# с контрольной V7 на отдельном пробнике, а не считать прочность доказанной.
сечение_пружины_проф = extrude profile={fmt(profile)} height=0.08
сечение_пружины_пов = rotate [сечение_пружины_проф] angle=90 axis=x
сечение_пружины = rotate [сечение_пружины_пов] angle=90 axis=z'''
    text = replace_once(text, anchor, section)
    slot = fmt(v7.rounded_rect(0, 15.6, 9.0, .6, .3, 8))
    for direction, _param, _angle, _color in v5.KEYS:
        pattern = re.compile(
            rf"^узел_{direction}_(\d+) = box size=\[0\.08,2\.2,1\] at=\[([-\d.]+),15\.6,2\.0 - прогиб_{direction} \* ([\d.]+)\]$", re.M)
        matches = pattern.findall(text)
        if len(matches) != 12:
            raise ValueError(f"Expected 12 V7 spring nodes for {direction}, got {len(matches)}")
        def substitute(match):
            idx, x, factor = match.groups()
            return (f"узел_{direction}_{idx} = translate [сечение_пружины] "
                    f"offset=[{float(x)-.04:.5f},15.6,2.2 - прогиб_{direction} * {factor}]")
        text = pattern.sub(substitute, text)
        old = f"прорезь_{direction} = box size=[7.9,0.6,4.0] at=[0,15.6,0.2]"
        new = (f"прорезь_{direction}_проф = extrude profile={slot} height=4.0\n"
               f"прорезь_{direction} = translate [прорезь_{direction}_проф] offset=[0,0,0.2]")
        text = replace_once(text, old, new)
    return text


def body_changes(text: str, source: str) -> str:
    # Increase the relief keepout around the LED: material is added OUTSIDE
    # its existing slots, not to the LED hole or the free ends of the clips.
    circle = mf.CrossSection.circle(6.10, 96)
    old = next(line for line in text.splitlines() if line.startswith("защита_LED_заг = extrude profile="))
    wing = v7.rounded_rect(5.4, 0, 1.4, 7.6, .30, 6)
    extra = f'''# V8: кольцо LED увеличено с R5,4 до R6,1 мм. Два крыла с округлыми
# торцами заменяют острые остатки; щели самих защёлок не перекрываются.
защита_LED_круг = extrude profile={fmt(polygon(circle))} height=8
защита_LED_крыло_п = extrude profile={fmt(wing)} height=8
защита_LED_крыло_л = mirror [защита_LED_крыло_п] plane=x keep=false
защита_LED_заг = union [защита_LED_круг,защита_LED_крыло_п,защита_LED_крыло_л]'''
    text = replace_once(text, old, extra)
    # Make the inclined clip-root gusset full width and regular; the 0.8 x
    # 2.0-mm free beams and the sloped hooks themselves are unchanged.
    old_profile = "[[12.48,-7.25],[13.35,-5.35],[13.35,-4.65],[12.48,-4.65]] height=1.0"
    new_profile = "[[12.48,-6.85],[13.28,-5.40],[13.28,-4.55],[12.48,-4.55]] height=2.0"
    if text.count(old_profile) != 2:
        raise ValueError("Unexpected V7 clip root profiles")
    text = text.replace(old_profile, new_profile)
    text = replace_once(text, "offset=[0,8.65,0]", "offset=[0,9.15,0]")
    text = replace_once(text, "offset=[0,11.6,0]", "offset=[0,12.1,0]")
    text = replace_once(text,
        "# Балки 0,8×2,0×6,3 мм, две пары; наклонные зубцы и корневые рёбра.",
        "# Балки 0,8×2,0×6,3 мм и наклонные зубцы сохранены; корневые\n"
        "# рёбра упрощены до одной наклонной формы на всю ширину балки.")
    old = next(line for line in text.splitlines() if line.startswith("корпус_пазы = difference "))
    before = '''# Выбрана отмеченная перемычка с неглубокой нишей у ушка: вырез
# объединён с камерой и открыт к тылу. Ушко, лапки и кнопка не вырезаются.
перемычка_удалить = box size=[17.6,2.1,5.45] at=[0,17.25,-11.45]
''' + perimeter_pockets(source)
    new = old[:-1] + ",перемычка_удалить,карманы_облегчения]"
    return replace_once(text, old, before + "\n" + new)


def slider_changes(text: str) -> str:
    # Exact original oval is preserved. Subtract a single inset ellipse from
    # its inward face; retain local pads at both snap roots and the fork neck.
    outer = mf.CrossSection([ellipse_profile(5.4, 2.6)])
    inner = outer.offset(-.85, mf.JoinType.Round, 2, 48).simplify(.002)
    profile = polygon(inner)
    old = next(line for line in text.splitlines() if line.startswith("ручка_очищ = difference "))
    extra = f'''# Настоящее корыто: внутренняя кромка отступает от прежнего овала на 0,85 мм,
# глубина 0,55 мм; дно около 0,85 мм, кроме прежних насечек на наружной стороне.
# Под шеей и корнями двух лапок материал сохранён; внешний овал не меняется.
корыто_проф = extrude profile={fmt(profile)} height=0.65
корыто_сырец = translate [корыто_проф] offset=[0,15.4,-13.25]
защита_шеи = box size=[1.8,1.2,1.0] at=[0,15.2,-13.3]
защита_корня_л = box size=[1.2,1.7,1.0] at=[-2.05,14.25,-13.3]
защита_корня_п = box size=[1.2,1.7,1.0] at=[2.05,16.55,-13.3]
корыто_выборка = difference [корыто_сырец,защита_шеи,защита_корня_л,защита_корня_п]
{old[:-1]},корыто_выборка]'''
    text = replace_once(text, old, extra)
    return replace_once(text,
        "# Фаска наружной кромки, две неглубокие тыльные выемки, косынки корней.",
        "# Тот же наружный овал, корыто внутри, защищённые корни и наружная фаска.")


def assembly_content(source: str) -> str:
    if hashlib.sha256(source.encode("utf-8")).hexdigest() != SOURCE_SHA256:
        raise ValueError("V8 requires the exact saved V7 RESTORED SLOTTED source")
    text = INTRO + source[source.index("param slider_pos="):]
    text = heart_changes(text)
    text = spring_changes(text)
    text = body_changes(text, source)
    return slider_changes(text)


def _heading(text: str) -> str:
    return text.replace("# V5:", "# V8 ОПЫТНАЯ:", 1)


def button_content(assembly: str, source: str) -> str:
    # Copy the actual V7 spring operations, not an approximation made from
    # the thinner V8. Only identifiers change. Fixed plate has press_top=0.
    text = _heading(v5.button_content(assembly))
    block = source[source.index("прогиб_верх = derive"):source.index("пружина_верх = rotate")]
    for old, new in (("прогиб_верх", "прогиб_V7"), ("корень_верх", "корень_V7"),
                     ("узел_верх_", "узел_V7_"), ("сег_верх_", "сег_V7_"),
                     ("пружина_верх_мест", "контроль_V7_прорезной"), ("прорезь_верх", "прорезь_V7")):
        block = block.replace(old, new)
    return (text + "\n# Точная контрольная прорезная пружина из V7 при press_top=0.\n" + block +
            "контроль_V7_низ = rotate [контроль_V7_прорезной] angle=180 axis=x\n"
            "на_столе_пружина_контроль = translate [контроль_V7_низ] offset=[42.33,54.6,3.0]\n")


def outputs() -> dict[Path, str]:
    source = SOURCE.read_text(encoding="utf-8")
    assembly = assembly_content(source)
    holder = v7.holder_content(assembly).replace("# V7 ВОССТАНОВЛЕННАЯ:", "# V8 ОПЫТНАЯ:", 1)
    thread = v7.thread_content().replace("# V7 ВОССТАНОВЛЕННАЯ:", "# V8 ОПЫТНАЯ: РЕЗЬБА БЕЗ ИЗМЕНЕНИЙ;", 1)
    return {ASSEMBLY: assembly, PLATE: _heading(v5.plate_content(assembly)),
            BUTTON_TEST: button_content(assembly, source), SLIDER_TEST: _heading(v5.slider_content(assembly)),
            LED_TEST: _heading(v5.led_content(assembly)), HOLDER_TEST: holder, THREAD_TEST: thread}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare generated scenes without writing")
    args = parser.parse_args()
    ok = True
    for path, data in outputs().items():
        if args.check:
            same = path.is_file() and path.read_text(encoding="utf-8") == data
            ok &= same
            print(f"{'Up to date' if same else 'Out of date'}: {path}")
        else:
            path.write_text(data, encoding="utf-8")
            print(f"Wrote {path}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
