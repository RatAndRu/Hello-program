"""Create V10 from the published V9 without overwriting prior revisions.

V10 retracts V9's excessive cuts, repairs a thin web by the spring guide and
adds a captive, but deliberately loose, spring-root stop. It also refines both
members of the printed thread. The model remains an unprinted prototype, not a
validated mechanism or electrical design. Geometry checks do not model forces.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from make_clover_led_threaded_prototype import fmt, replace_once  # noqa: E402
import make_clover_led_integrated_clips_v5 as v5  # noqa: E402
import make_clover_led_open_chamber_v7_restored as v7  # noqa: E402
import make_clover_led_v8_lightened as v8  # noqa: E402
import make_clover_led_v9_cleaned as v9  # noqa: E402

EXAMPLES = ROOT / "examples"
SOURCE = v9.ASSEMBLY
SOURCE_SHA256 = "162beb03ecc0c294b887c6faba352563b6bd10b483c99a6964c1f55a8579ea9f"
ASSEMBLY = EXAMPLES / "clover_keychain_led_v10_repaired.forma"
PLATE = EXAMPLES / "clover_keychain_led_v10_repaired_print_plate.forma"
BUTTON_TEST = EXAMPLES / "clover_keychain_led_v10_repaired_button_test.forma"
SLIDER_TEST = EXAMPLES / "clover_keychain_led_v10_repaired_slider_test.forma"
LED_TEST = EXAMPLES / "clover_keychain_led_v10_repaired_led_test.forma"
HOLDER_TEST = EXAMPLES / "clover_keychain_led_v10_repaired_holder_test.forma"
THREAD_TEST = EXAMPLES / "clover_keychain_led_v10_repaired_thread_test.forma"

INTRO = '''# КЛЕВЕР V10: ВОССТАНОВЛЕННАЯ ПЕРЕГОРОДКА И УПОР ПРУЖИНЫ, ОСНОВА V9.
# V9 и прежние версии не перезаписываются; V7 была восстановленной реконструкцией.
# ЭТО НЕПРОВЕРЕННЫЙ ПРОТОТИП, НЕ ГОТОВОЕ ИЗДЕЛИЕ И НЕ ЭЛЕКТРОСХЕМА.
# Сборочная сцена содержит условные LED, провода, батарейку и отсек:
# НЕ ПЕЧАТАТЬ её целиком. Использовать раздельные раскладки и сначала пробники.
# Изоляция проводов, реальные габариты, возврат, посадка и прочность неизвестны.
# Анимация пружины и рычага задана искусственно, не является расчётом сил.
# Винт P3×0,8 — собственная печатная резьба, НЕ стандартный ISO M3.
# Сначала проверить сборку и пробники без батарейки и проводов. Размеры в мм.

'''


def _line(text: str, prefix: str) -> str:
    matches = [line for line in text.splitlines() if line.startswith(prefix)]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {prefix!r}, got {len(matches)}")
    return matches[0]


def _replace_count(text: str, old: str, new: str, count: int) -> str:
    if text.count(old) != count:
        raise ValueError(f"Expected {count} occurrences of {old!r}, got {text.count(old)}")
    return text.replace(old, new)


def restore_partition(text: str) -> str:
    # Do not reuse either of V9's large cutters. V8 already had a smaller
    # slot, so merely removing the V9 cutters would NOT restore the wall.
    start = text.index("# V9: после ВСЕХ объединений удалить")
    end = text.index("color корпус_клевера", start)
    wall = '''# V10: вместо двух чрезмерных вырезов — прямая перегородка толщиной
# 1,2 мм. Она возвращает материал и в старой V8-выемке. Выход защёлок
# ползунка снизу остаётся открытым. Перегородка занимает часть конца тела
# «лицевой_канал»; проводка на этом участке и её изоляция не проверены.
перегородка_заг = box size=[20.4,1.2,8.6] at=[0,17.0,-11.15]
перегородка = difference [перегородка_заг,защёлки_камера]
корпус_клевера = union [корпус_клевера,перегородка]
'''
    text = text[:start] + wall + text[end:]
    text = replace_once(text,
        "# Общая открытая камера без разделительных стенок и направляющих проводов.",
        "# Внутренняя камера без направляющих проводов; перегородка добавлена ниже.")
    return replace_once(text,
        "# Выбрана отмеченная перемычка с неглубокой нишей у ушка: вырез\n"
        "# объединён с камерой и открыт к тылу. Ушко, лапки и кнопка не вырезаются.",
        "# Заготовочная V8-выемка; после всех объединений V10 возвращает\n"
        "# прямую полосу перегородки, не заполняя ход защёлок ползунка.")


def _shelf_line(name: str, x: float, y: float, width: float, depth: float,
                z: float, height: float) -> str:
    bevel = .08
    inner = v7.rounded_rect(x, y, width - 2*bevel, depth - 2*bevel, .10, 2)
    outer = v7.rounded_rect(x, y, width, depth, .10, 2)
    return (f"{name} = loft sections={fmt([inner, outer, outer, inner])} "
            f"positions={fmt([z, z+bevel, z+height-bevel, z+height])} axis=z")


def spring_stop_and_web(text: str) -> str:
    # Nominal root -6.2..-4.6: the new left wall is at -6.35 and the
    # assembled cap stop begins at -4.45. Each end therefore has ~0.15 mm
    # longitudinal clearance. +1.9 mm insertion still clears the shelves.
    root = v7.rounded_rect(-4.375, 15.6, 3.95, 3.6, .25, 6)
    text = replace_once(text, _line(text, "гнездо_корня_мест_проф = "),
                        f"гнездо_корня_мест_проф = extrude profile={fmt(root)} height=1.65")
    channel = v7.rounded_rect(-4.0, 17.15, 1.9, 1.6, .25, 6)
    text = replace_once(text, _line(text, "ход_фиксатора_мест_проф = "),
                        f"ход_фиксатора_мест_проф = extrude profile={fmt(channel)} height=4.0")
    # In V9 the root and the leg guide left a long ~0.1-mm material web.
    # Join the voids locally, not by opening the wiring chamber. This cut is
    # applied before the separately-added shelf anchors, whose connection to
    # the host is verified after construction.
    bridge = v7.rounded_rect(-5.575, 17.625, 1.75, .65, .10, 6)
    old = _line(text, "механика_вырез_мест = union ")
    extra = f'''# Соединение полостей убирает тонкую V9-перемычку у направляющей.
стык_корня_проф = extrude profile={fmt(bridge)} height=1.70
стык_корня = translate [стык_корня_проф] offset=[0,0,1.45]
'''
    text = replace_once(text, old, extra + old.replace("[стык_дна_низ,", "[стык_корня,стык_дна_низ,"))
    # The cap's larger stop needs an unobstructed channel. Shorten the upper
    # shelf/support by 0.2 mm at the free end; the anchor end is unchanged.
    for args in (("полка_верхняя", -5.5, 17.3, 1.8, 1.2, 3.1, .45),
                 ("опора_верхняя", -5.5, 17.625, 1.8, .55, 2.9, .65)):
        text = replace_once(text, _line(text, args[0] + " = loft "), _shelf_line(*args))
    old = _line(text, "фиксатор_сердца = box ")
    new = ("# Стопор 0,8×0,8 мм входит в тело колпачка, а его нижняя часть\n"
           "# стоит перед Т-корнем с зазором ~0,15 мм. До монтажа сердца\n"
           "# пружину придерживать: в одном направлении она ещё не заперта.\n"
           "фиксатор_сердца = box size=[0.8,0.8,3.0] at=[-4.05,17.2,1.75] round=0.08 detail=3")
    text = replace_once(text, old, new)
    return replace_once(text,
        "# Пружина вставляется со сдвигом +1,9 мм, затем сдвигается влево под полки.",
        "# Пружина вставляется со сдвигом +1,9 мм, затем сдвигается под полки.\n"
        "# Её корень нужно удерживать до установки сердца со стопором.")


def clean_holder_ribs(text: str) -> str:
    old = "[[12.30,-6.75],[13.28,-5.40],[13.28,-4.75],[12.30,-4.75]]"
    new = "[[12.30,-6.55],[13.28,-5.40],[13.28,-4.80],[12.30,-4.80]]"
    text = _replace_count(text, old, new, 2)
    # The former end bevel met the square beam in a step/notch. Keep the
    # rounded XZ profile, but make this flush face continuous with the beam.
    for name in ("ребро_отсека_п", "ребро_отсека_п2"):
        text = replace_once(text, f"{name} = chamfer [{name}] width=0.05 edges=convex\n", "")
    return replace_once(text,
        "# рёбра имеют округлённый профиль и фаски торцов на всех четырёх лапках.",
        "# рёбра имеют округлённый профиль и ровный стык с четырьмя лапками.")


def refine_threads(text: str, *, coupon: bool = False) -> str:
    # Keep P3 x .8, phase and root dimensions: double angular resolution for
    # BOTH male and female. The tip cone remains; head cone gains 0.02 mm
    # axial overlap, avoiding near-zero triangles at its join to the shank.
    text = _replace_count(text, "height=4.8 twist=2160 divisions=96",
                          "height=4.8 twist=2160 divisions=192", 1)
    text = _replace_count(text, "height=5.6 twist=2520 divisions=112",
                          "height=5.6 twist=2520 divisions=224", 3 if coupon else 1)
    text = replace_once(text,
        "головка_конус = cylinder radius=2.25 r2=1.5 height=0.9 detail=5 at=[0,0,-12.5]",
        "# Перекрытие 0,02 мм устраняет вырожденный стык головки и резьбы.\n"
        "головка_конус = cylinder radius=2.25 r2=1.5 height=0.92 detail=5 at=[0,0,-12.5]")
    if coupon:
        for index, gap in enumerate((.15, .20, .25), 1):
            old = f"проба_вход_{index} = cylinder radius={1.12+gap:.3f} r2=1.9 height=0.45"
            new = f"проба_вход_{index} = cylinder radius={1.07+gap:.3f} r2=1.9 height=0.45"
            text = replace_once(text, old, new)
    else:
        text = _replace_count(text, "r2=1.12+thread_gap height=0.45 at=",
                              "r2=1.07+thread_gap height=0.45 at=", 2)
        text = replace_once(text,
            "# thread_gap добавляется к радиусу каждого профиля; по умолчанию 0,20 мм.",
            "# 32 сечения на оборот у обоих профилей; заход конуса входит в сердцевину.\n"
            "# thread_gap добавляется к радиусу каждого профиля; по умолчанию 0,20 мм.")
    return text


def assembly_content(source: str) -> str:
    if hashlib.sha256(source.encode("utf-8")).hexdigest() != SOURCE_SHA256:
        raise ValueError("V10 requires the exact published V9 source")
    text = INTRO + source[source.index("param slider_pos="):]
    return refine_threads(clean_holder_ribs(spring_stop_and_web(restore_partition(text))))


def _heading(text: str) -> str:
    return text.replace("# V5:", "# V10 ОПЫТНАЯ:", 1)


def outputs() -> dict[Path, str]:
    assembly = assembly_content(SOURCE.read_text(encoding="utf-8"))
    control = v8.SOURCE.read_text(encoding="utf-8")
    if hashlib.sha256(control.encode("utf-8")).hexdigest() != v8.SOURCE_SHA256:
        raise ValueError("V7 control requires the exact saved slotted reconstruction")
    button = v8.button_content(assembly, control).replace("# V8 ОПЫТНАЯ:", "# V10 ОПЫТНАЯ:", 1)
    holder = v7.holder_content(assembly).replace("# V7 ВОССТАНОВЛЕННАЯ:", "# V10 ОПЫТНАЯ:", 1)
    thread = refine_threads(v7.thread_content(), coupon=True).replace(
        "# V7 ВОССТАНОВЛЕННАЯ:", "# V10 ОПЫТНАЯ: СОГЛАСОВАННАЯ РЕЗЬБА;", 1)
    return {ASSEMBLY: assembly, PLATE: _heading(v5.plate_content(assembly)),
            BUTTON_TEST: button, SLIDER_TEST: _heading(v5.slider_content(assembly)),
            LED_TEST: _heading(v5.led_content(assembly)), HOLDER_TEST: holder,
            THREAD_TEST: thread}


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
