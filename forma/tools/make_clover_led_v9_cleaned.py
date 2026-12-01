"""Make V9 from the exact published V8, without modifying earlier revisions.

This is still an unprinted, unmeasured prototype. V8 itself was based on the
saved V7 *reconstruction*, not the missing original. The extensive end cut
opens the upper button recess into the wiring/lever chamber; it removes a
portion of the lug bridge and makes isolation and physical fit important.
The interpreted cut volumes are removed *after* the structural unions; their
exact match to the user's screenshot is not established.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys

import manifold3d as mf
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.geometry import fillet_polyline, polygon_area  # noqa: E402
from make_clover_led_threaded_prototype import fmt, replace_once  # noqa: E402
import make_clover_led_integrated_clips_v5 as v5  # noqa: E402
import make_clover_led_open_chamber_v7_restored as v7  # noqa: E402
import make_clover_led_v8_lightened as v8  # noqa: E402

EXAMPLES = ROOT / "examples"
SOURCE = v8.ASSEMBLY
SOURCE_SHA256 = "039d5f5df58ef3f055128d61b287ca7c4c42a35826a981f9a2616798261e99c0"
ASSEMBLY = EXAMPLES / "clover_keychain_led_v9_cleaned.forma"
PLATE = EXAMPLES / "clover_keychain_led_v9_cleaned_print_plate.forma"
BUTTON_TEST = EXAMPLES / "clover_keychain_led_v9_cleaned_button_test.forma"
SLIDER_TEST = EXAMPLES / "clover_keychain_led_v9_cleaned_slider_test.forma"
LED_TEST = EXAMPLES / "clover_keychain_led_v9_cleaned_led_test.forma"
HOLDER_TEST = EXAMPLES / "clover_keychain_led_v9_cleaned_holder_test.forma"
THREAD_TEST = EXAMPLES / "clover_keychain_led_v9_cleaned_thread_test.forma"

INTRO = '''# КЛЕВЕР V9: ОЧИСТКА ГЕОМЕТРИИ ПО СНИМКАМ, НА ОСНОВЕ ОПУБЛИКОВАННОЙ V8.
# V8 построена из сохранённой реконструкции V7; потерянный оригинал V7 не найден.
# V8 и более ранние файлы не перезаписываются. Это НЕПРОВЕРЕННЫЙ ПРОТОТИП.
# Сборочная сцена содержит условные LED, провода, батарейку и отсек:
# НЕ ПЕЧАТАТЬ её целиком. Использовать раздельные раскладки и сначала пробники.
# Вырез у ушка сделан по приблизительной интерпретации последнего снимка;
# точное совпадение границ не подтверждено. Остался контур посадки сердечка.
# Камера соединена с полостью верхней кнопки; изоляция проводов от подвижных
# деталей не обеспечена! Часть мостика ушка срезана: прочность не проверена.
# Геометрия реальных деталей, посадка, возврат, ресурс и безопасность неизвестны.
# Анимация рычага принудительная, электрическая схема не проверена.
# Печатная резьба P3×0,8 нестандартная, не ISO M3. Все размеры — миллиметры.

'''


def _line(text: str, prefix: str) -> str:
    found = [line for line in text.splitlines() if line.startswith(prefix)]
    if len(found) != 1:
        raise ValueError(f"Expected exactly one {prefix!r}, got {len(found)}")
    return found[0]


def _round_cut(text: str, name: str, x: float, y: float, width: float,
               depth: float, z: float, height: float, radius: float) -> str:
    """Replace a rectangular negative with an explicit rounded XY profile."""
    old = _line(text, name + " = box ")
    profile = v7.rounded_rect(x, y, width, depth, radius, 6)
    new = (f"{name}_проф = extrude profile={fmt(profile)} height={height}\n"
           f"{name} = translate [{name}_проф] offset=[0,0,{z}]")
    return replace_once(text, old, new)


def _anchor_sections(radius: float = .08, bevel: float = .06) -> list:
    """Corresponding rounded XZ sections with a flat bevel on both ends.

    Building the bevel explicitly avoids 3D chamfer's tiny sliver triangles
    on this small anchor. Keep all corners rounded and all end edges beveled.
    """
    outer = np.asarray([[-6.90, 2.70], [-6.08, 2.70], [-6.08, 3.35],
                        [-6.42, 3.35], [-6.64, 3.00], [-6.90, 3.00]], dtype=float)
    contours = mf.CrossSection([outer]).offset(-bevel, mf.JoinType.Miter).to_polygons()
    if len(contours) != 1 or len(contours[0]) != len(outer):
        raise ValueError("Unexpected inset anchor topology")
    inner = np.asarray(contours[0])
    if polygon_area(inner) * polygon_area(outer) < 0:
        inner = inner[::-1]
    inner = np.roll(inner, -np.argmin(np.linalg.norm(inner - outer[0], axis=1)), axis=0)
    inner = fillet_polyline(inner, radius, closed=True, arc_steps=2, min_turn=0)
    outer = fillet_polyline(outer, radius, closed=True, arc_steps=2, min_turn=0)
    if len(inner) != len(outer):
        raise ValueError("Anchor section vertices do not correspond")
    return [inner.tolist(), outer.tolist(), outer.tolist(), inner.tolist()]


def heart_and_ribs(text: str) -> str:
    # Most rounded voids enclose their V8 rectangles, so rounding never makes
    # the working free space smaller. The two guide slots are an exception:
    # their X wall remains at +/-6.2 mm to retain the rounded heart hooks.
    specs = (
        ("ход_пружины_мест", 1.25, 15.55, 12.8, 2.7, .5, 2.65, .25),
        ("гнездо_корня_мест", -4.45, 15.6, 4.1, 3.8, 1.45, 1.65, .25),
        ("ход_фиксатора_мест", -3.9, 17.0, 1.2, 1.1, .5, 4.0, .25),
        ("направляющая_л", -5.2, 18.7, 2.0, 2.2, -1.45, 5.05, .20),
        ("направляющая_п", 5.2, 18.7, 2.0, 2.2, -1.45, 5.05, .20),
        ("зацеп_гнездо_л", -5.2, 18.7, 2.8, 2.0, -3.05, 1.75, .25),
        ("зацеп_гнездо_п", 5.2, 18.7, 2.8, 2.0, -3.05, 1.75, .25),
        ("ход_щелчка", 3.1, 19.05, 1.6, 1.4, -2.7, 6.3, .25),
    )
    for spec in specs:
        text = _round_cut(text, *spec)

    old = _line(text, "вход_ножки_проф = extrude ")
    profile = v7.rounded_rect(0, 0, 2.35, 2.35, .25, 6)
    text = replace_once(text, old,
        f"вход_ножки_проф = extrude profile={fmt(profile)} height=0.38 scale_top=1.10")
    old = _line(text, "вход_сердца_мест = extrude ")
    text = replace_once(text, old, old.replace("scale_top=1.02", "scale_top=1.05"))
    text = replace_once(text,
        "# Плавный вход посадки: прибавка от нуля до примерно 0,16 мм на лице.\n"
        "# Основной зазор сердца 0,30 мм на рабочей глубине не уменьшается.",
        "# Более крутая фаска входа: прибавка около 0,35–0,4 мм на уровне лица.\n"
        "# Основной зазор сердца на рабочей глубине не уменьшается.")
    text = replace_once(text,
        "# Рабочие зубцы не скруглены: их размеры и посадку проверить пробником.",
        "# Ножки и зубцы ниже дополнительно скруглены; посадку проверить пробником.")

    # Two ruled chamfers join the former steps between spring and root floors.
    # They remove material only; the spring path's lower level remains 0.5 mm.
    old = _line(text, "механика_вырез_мест = union ")
    ramps = '''# Скошенные переходы между разными уровнями дна пружины и корня.
стык_дна_низ_проф = extrude profile=[[14.2,0.50],[14.2,1.45],[13.70,1.45]] height=2.80
стык_дна_низ_пов1 = rotate [стык_дна_низ_проф] angle=90 axis=x
стык_дна_низ_пов2 = rotate [стык_дна_низ_пов1] angle=90 axis=z
стык_дна_низ = translate [стык_дна_низ_пов2] offset=[-5.15,0,0]
стык_дна_верх_проф = extrude profile=[[16.9,0.50],[17.50,1.45],[16.9,1.45]] height=2.80
стык_дна_верх_пов1 = rotate [стык_дна_верх_проф] angle=90 axis=x
стык_дна_верх_пов2 = rotate [стык_дна_верх_пов1] angle=90 axis=z
стык_дна_верх = translate [стык_дна_верх_пов2] offset=[-5.15,0,0]
'''
    text = replace_once(text, old, ramps + old.replace(
        "[карман_сердца_мест,", "[стык_дна_низ,стык_дна_верх,карман_сердца_мест,"))

    # Explicit lofts give every small block an R0.10 XY outline and 0.08-mm
    # top/bottom chamfers. Unlike chamfering a complex boolean mesh, the
    # sections limit sliver triangles while retaining both requested features.
    shelves = {
        "полка_нижняя": (-5.4, 13.9, 2, 1.2, 3.1, .45),
        "полка_верхняя": (-5.4, 17.3, 2, 1.2, 3.1, .45),
        "опора_нижняя": (-5.4, 13.575, 2, .55, 2.9, .65),
        "опора_верхняя": (-5.4, 17.625, 2, .55, 2.9, .65),
    }
    bevel = .08
    for name, (x, y, width, depth, z, height) in shelves.items():
        inner = v7.rounded_rect(x, y, width - 2*bevel, depth - 2*bevel, .10, 2)
        outer = v7.rounded_rect(x, y, width, depth, .10, 2)
        sections = fmt([inner, outer, outer, inner])
        positions = fmt([z, z + bevel, z + height - bevel, z + height])
        text = replace_once(text, _line(text, name + " = box "),
                            f"{name} = loft sections={sections} positions={positions} axis=z")
    old = "полки_мест = union [полка_нижняя,полка_верхняя,опора_нижняя,опора_верхняя]"
    new = f'''# Оба анкера заходят в основную стенку и в опору, а не касаются её точкой.
# Закруглённый профиль и фаски торцов заданы непосредственно сечениями лофта.
# Верхний анкер сдвинут на 0,15 мм; пружина свободна в выбранных положениях.
анкер_полки_проф = loft sections={fmt(_anchor_sections())} positions={fmt([0,.06,.55-.06,.55])} axis=z
анкер_полки_пов = rotate [анкер_полки_проф] angle=90 axis=x
анкер_нижний = translate [анкер_полки_пов] offset=[0,13.85,0]
анкер_верхний = translate [анкер_полки_пов] offset=[0,18.05,0]
полки_мест = union [полка_нижняя,полка_верхняя,опора_нижняя,опора_верхняя,анкер_нижний,анкер_верхний]'''
    text = replace_once(text, old, new)

    # The enlarged detent channel no longer reaches the old narrow base of the
    # ridge. Its new rounded/chamfered base overlaps the host; the rounded tip
    # is moved to preserve a small intentional click interference in CAD.
    text = replace_once(text,
        "гребень_вершина = box size=[0.08,1.1,0.02] at=[2.84,19.05,-1.10]",
        "гребень_вершина = box size=[0.08,1.1,0.02] at=[3.04,19.05,-1.10]")
    old = "гребень_мест = hull objects=[гребень_низ,гребень_вершина,гребень_верх]"
    text = replace_once(text, old, old + '''
гребень_мест = fillet [гребень_мест] radius=0.05 edges=convex segments=12
гребень_мест = chamfer [гребень_мест] width=0.05 edges=convex
гребень_основание = box size=[0.3,1.1,0.4] at=[2.30,19.05,-1.4] round=0.05 detail=3
гребень_основание = chamfer [гребень_основание] width=0.05 edges=convex
гребень_мест = union [гребень_мест,гребень_основание]''')

    for name, radius in (("пята", .08), ("фиксатор_сердца", .06)):
        old = _line(text, name + " = box ")
        text = replace_once(text, old, old + f" round={radius} detail=3")
    # Compensate the convex rounding at the hooks so that the two X retention
    # walls are still engaged when an assembled heart is lifted in the CAD.
    text = replace_once(text, "[-6.3,-1.5]", "[-6.4,-1.5]")
    text = replace_once(text, "[6.3,-1.5]", "[6.4,-1.5]")
    for name, radius in (("ножка_л", .10), ("ножка_п", .10), ("ножка_щелчка", .08)):
        old = _line(text, name + " = translate ")
        text = replace_once(text, old, old +
                            f"\n{name} = fillet [{name}] radius={radius} edges=convex segments=12")

    # V8's root triangles met the legs on coincident planes only. These
    # rounded/chamfered triangles overlap both the leg and the cap by volume.
    old = _line(text, "переход_ножки_внеш_проф = extrude ")
    text = replace_once(text, old,
        "переход_ножки_внеш_проф = extrude profile=[[-5.80,4.18],[-5.42,3.80],[-5.42,4.22],[-5.80,4.22]] height=1.0 fillet=0.06 fillet_angle=0")
    old = _line(text, "переход_ножки_внутр_проф = extrude ")
    text = replace_once(text, old,
        "переход_ножки_внутр_проф = extrude profile=[[-4.98,3.80],[-4.60,4.18],[-4.60,4.22],[-4.98,4.22]] height=1.0 fillet=0.06 fillet_angle=0")
    old = "переход_ножки_л = translate [переход_ножки_пов] offset=[0,19.2,0]"
    text = replace_once(text, old, old +
                        "\nпереход_ножки_л = chamfer [переход_ножки_л] width=0.05 edges=convex")
    text = replace_once(text,
        "# Небольшие переходы у корней направляющих ножек с внутренней стороны.",
        "# Скруглённые и скошенные переходы перекрывают и ножки, и оболочку.")
    return text


def holder_and_slider(text: str) -> str:
    # Smooth the marked root intersection: overlap the beam by 0.30 mm
    # instead of 0.12 mm, with the rib top nearly flush to the beam root.
    # Then round the profiles and bevel the ends. The 0.8-mm free beams and
    # sloping holder hooks are unchanged. These changes can alter stiffness.
    old_profile = "[[12.48,-6.85],[13.28,-5.40],[13.28,-4.55],[12.48,-4.55]]"
    new_profile = "[[12.30,-6.75],[13.28,-5.40],[13.28,-4.75],[12.30,-4.75]]"
    if text.count(old_profile) != 2:
        raise ValueError("Expected two V8 holder-rib profiles")
    text = text.replace(old_profile, new_profile)
    for name in ("ребро_отсека_п", "ребро_отсека_п2"):
        old = _line(text, name + "_проф = extrude ")
        text = replace_once(text, old, old + " fillet=0.08 fillet_angle=0")
        old = _line(text, name + " = translate ")
        text = replace_once(text, old, old + f"\n{name} = chamfer [{name}] width=0.05 edges=convex")
    text = replace_once(text,
        "# рёбра упрощены до одной наклонной формы на всю ширину балки.",
        "# рёбра имеют округлённый профиль и фаски торцов на всех четырёх лапках.")
    for name in ("лапка_л", "лапка_п"):
        old = _line(text, name + " = translate ")
        text = replace_once(text, old, old + f"\n{name} = fillet [{name}] radius=0.10 edges=convex segments=12")
    for name in ("косынка_л", "косынка_п"):
        old = _line(text, name + "_проф = extrude ")
        text = replace_once(text, old, old + " fillet=0.08 fillet_angle=0")
        old = _line(text, name + " = translate ")
        text = replace_once(text, old, old + f"\n{name} = chamfer [{name}] width=0.05 edges=convex")
    text = replace_once(text,
        "# Реальную работоспособность пружин и совместимость с выключателем проверять.",
        "# Лапки скруглены; косынки имеют округления и фаски. Реальную работу,\n"
        "# удержание и совместимость с выключателем необходимо проверить печатью.")
    return text


def remove_marked_end(text: str) -> str:
    # Rounded profiles enclose the entire explicitly specified rectangular
    # volumes; the larger cutters avoid a new zero-thickness corner. Applying
    # the cut AFTER the final union is essential: the old V8 order re-added
    # part of the lug bridge and left the long wall and upper overhang intact.
    wall = v7.rounded_rect(0, 17.25, 21.82, 2.32, .25, 6)
    roof = v7.rounded_rect(0, 15.125, 10.22, 6.57, .25, 6)
    old = _line(text, "корпус_клевера = union ")
    extra = f'''{old}
# V9: после ВСЕХ объединений удалить часть длинной стенки и нависающего
# перекрытия по приблизительной интерпретации снимка. Вырезы охватывают
# прямоугольные зоны x=±10,8 y=16,2..18,3 z=-11,5..-2,5 и
# x=±5 y=11,95..18,3 z=-2,51..3,15 мм. Часть мостика ушка срезана.
# Камера теперь открыта к полости кнопки: требуется реальная изоляция проводов.
стенка_открыть_проф = extrude profile={fmt(wall)} height=9.0
стенка_открыть = translate [стенка_открыть_проф] offset=[0,0,-11.5]
навес_открыть_проф = extrude profile={fmt(roof)} height=5.66
навес_открыть = translate [навес_открыть_проф] offset=[0,0,-2.51]
перекрытие_удалить = union [стенка_открыть,навес_открыть]
корпус_клевера = difference [корпус_клевера,перекрытие_удалить]'''
    return replace_once(text, old, extra)


def assembly_content(source: str) -> str:
    if hashlib.sha256(source.encode("utf-8")).hexdigest() != SOURCE_SHA256:
        raise ValueError("V9 requires the exact published V8 source")
    text = INTRO + source[source.index("param slider_pos="):]
    return remove_marked_end(holder_and_slider(heart_and_ribs(text)))


def _heading(text: str) -> str:
    return text.replace("# V5:", "# V9 ОПЫТНАЯ:", 1)


def outputs() -> dict[Path, str]:
    assembly = assembly_content(SOURCE.read_text(encoding="utf-8"))
    control_source = v8.SOURCE.read_text(encoding="utf-8")
    if hashlib.sha256(control_source.encode("utf-8")).hexdigest() != v8.SOURCE_SHA256:
        raise ValueError("V7 control requires the exact saved slotted reconstruction")
    button = v8.button_content(assembly, control_source).replace("# V8 ОПЫТНАЯ:", "# V9 ОПЫТНАЯ:", 1)
    holder = v7.holder_content(assembly).replace("# V7 ВОССТАНОВЛЕННАЯ:", "# V9 ОПЫТНАЯ:", 1)
    thread = v7.thread_content().replace("# V7 ВОССТАНОВЛЕННАЯ:", "# V9 ОПЫТНАЯ: РЕЗЬБА БЕЗ ИЗМЕНЕНИЙ;", 1)
    return {ASSEMBLY: assembly, PLATE: _heading(v5.plate_content(assembly)),
            BUTTON_TEST: button, SLIDER_TEST: _heading(v5.slider_content(assembly)),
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
