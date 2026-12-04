"""Export separate V13 parts and test coupons; never export the assembly.

All fits, supports, flexure and wiring are unverified. The STL switch is a
travel envelope; the lever, bent leads and wiring shown in CAD are assumptions.
The 3MF files contain geometry, not G-code or printer settings.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.geometry import export_stl  # noqa: E402
from forma.run import build  # noqa: E402
from export_clover_led_v11_slim import make_3mf, same_3mf  # noqa: E402
import export_clover_led_v12_centered as v12  # noqa: E402
import make_clover_led_v11_slim as v11  # noqa: E402
import make_clover_led_v13_edge as maker  # noqa: E402

EXAMPLES = ROOT / "examples"
PRINT_3MF = EXAMPLES / "clover_45_V13_EDGE_SEPARATE_PARTS.3mf"
BUTTON_3MF = EXAMPLES / "clover_45_V13_EDGE_BUTTON_SPRING_TEST.3mf"
SLIDER_3MF = EXAMPLES / "clover_45_V13_EDGE_SLIDER_SWITCH_TEST.3mf"
LED_3MF = EXAMPLES / "clover_45_V13_EDGE_LED_SNAP_TEST.3mf"
HOLDER_3MF = EXAMPLES / "clover_45_V13_EDGE_HOLDER_LID_TEST.3mf"
THREAD_3MF = EXAMPLES / "clover_45_V13_EDGE_THREE_THREAD_TESTS.3mf"
RESISTOR_3MF = EXAMPLES / "clover_45_V13_EDGE_RESISTOR_CHANNEL_TEST.3mf"

PRINT_NAMES = dict(v12.PRINT_NAMES)
PRINT_NAMES["на_столе_корпус"] = "01_BODY_BACK_ON_BED_V13"
PRINT_NAMES["на_столе_зажим_LED"] = "14_REMOVABLE_LED_SNAP_V13"
for direction, english, _angle, _color in v11.KEYS:
    PRINT_NAMES[f"на_столе_пружина_{direction}"] = f"SPRING_{english.upper()}_V13_BEVELED_ROOT"
BUTTON_NAMES = {"на_столе_фрагмент": "01_BODY_BUTTON_WEDGE_COUPON",
                "на_столе_сердце": "02_HEART_COUPON",
                "на_столе_пружина": "03_V13_SPRING_BEVELED_ROOT"}
LED_NAMES = {"на_столе_LED_фрагмент": "01_EDGE_LED_SOCKET_BODY_COUPON",
             "на_столе_LED_калибр": "02_APPROXIMATE_LED_GAUGE_NOT_ELECTRONIC",
             "на_столе_LED_зажим": "03_REMOVABLE_SNAP_ARCH"}
SLIDER_NAMES = dict(v12.SLIDER_NAMES)
HOLDER_NAMES = dict(v12.HOLDER_NAMES)
THREAD_NAMES = dict(v12.THREAD_NAMES)
RESISTOR_NAMES = {"на_столе_проба_резистора": "01_BODY_RESISTOR_AND_CHANNEL_COUPON"}
DESCRIPTION = (
    "V13 is an UNPRINTED experimental prototype. Print the body BACK ON BED. "
    "Supports remain in some cavities; their accessibility and removal are untested. "
    "V13 springs have a beveled root and must not be mixed with V12 stops. "
    "The slider has a straightened fork base; its snap flex and support removal are untested. "
    "The switch STL represents a travel envelope, not actual lever dimensions. "
    "The modeled bent LED leads and wire routes are illustrative, not a tested "
    "electrical circuit or insulation. Use fit coupons without power first. "
    "Snap insertion needs elastic flex; strength, fit and return are unverified. "
    "Custom P3 x 0.8, NOT ISO M3. No electronics, G-code or printer settings."
)
LAYOUTS = (
    (maker.PLATE, PRINT_3MF, PRINT_NAMES, "V13 EDGE - 14 SEPARATE EXPERIMENTAL PARTS"),
    (maker.BUTTON, BUTTON_3MF, BUTTON_NAMES, "V13 BUTTON AND BEVELED ROOT SPRING"),
    (maker.SLIDER, SLIDER_3MF, SLIDER_NAMES, "V13 CENTERED SLIDER - ASSUMED LEVER"),
    (maker.LED, LED_3MF, LED_NAMES, "V13 EDGE LED SOCKET AND REMOVABLE SNAP"),
    (maker.HOLDER, HOLDER_3MF, HOLDER_NAMES, "V13 HOLDER CLIPS AND LID COUPON"),
    (maker.THREAD, THREAD_3MF, THREAD_NAMES, "V13 THREE CUSTOM THREADS"),
    (maker.RESISTOR, RESISTOR_3MF, RESISTOR_NAMES, "V13 RESISTOR POCKET AND CHANNEL"),
)
PROBE_OBJECTS = {
    "body": (maker.PLATE, "на_столе_корпус"),
    "lid": (maker.PLATE, "на_столе_крышка"),
    "slider": (maker.PLATE, "на_столе_ползунок"),
    "heart": (maker.PLATE, "на_столе_сердце_верх"),
    "spring": (maker.BUTTON, "на_столе_пружина"),
    "button_body": (maker.BUTTON, "на_столе_фрагмент"),
    "slider_lid": (maker.SLIDER, "на_столе_фрагмент_щели"),
    "slider_gauge": (maker.SLIDER, "на_столе_калибр_рычага"),
    "led_body": (maker.LED, "на_столе_LED_фрагмент"),
    "led_gauge": (maker.LED, "на_столе_LED_калибр"),
    "led_clip": (maker.LED, "на_столе_LED_зажим"),
    "holder_body": (maker.HOLDER, "на_столе_фрагмент_отсека"),
    "holder_lid": (maker.HOLDER, "на_столе_фрагмент_крышки"),
    "holder_gauge": (maker.HOLDER, "на_столе_имитация"),
    "resistor_body": (maker.RESISTOR, "на_столе_проба_резистора"),
    "screw": (maker.THREAD, "на_столе_винт_1"),
    **{f"thread_{i}": (maker.THREAD, f"на_столе_блок_{i}") for i in (1, 2, 3)},
}


def verify_sources() -> None:
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            raise ValueError(f"Scene missing or stale: {path}")
    if maker.REFERENCE.read_bytes() != maker.ELECTRONICS.read_bytes():
        raise ValueError("Assembly reference STL differs from the supplied source")


def build_objects(path: Path, **overrides):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent,
                   overrides=overrides, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    return result.visible_solids()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare 3MF geometry and metadata")
    parser.add_argument("--probe", type=Path, help="write temporary individual diagnostic STL meshes")
    parser.add_argument("--switch-width", type=float, help="measured lever width in mm (0.6–1.8)")
    parser.add_argument("--switch-x", type=float, help="measured midpoint of travel in scene X (3.3–3.7 mm)")
    parser.add_argument("--switch-stroke", type=float, help="measured total lever travel in mm (0.2–2.4)")
    parser.add_argument("--thread-gap", type=float, choices=(.15, .20, .25), help="radial thread clearance")
    parser.add_argument("--variant-dir", type=Path, help="separate output directory for parameterized variants")
    args = parser.parse_args()
    options = {"switch_width": args.switch_width, "switch_x": args.switch_x,
               "switch_stroke": args.switch_stroke, "thread_gap": args.thread_gap}
    overrides = {key: value for key, value in options.items() if value is not None}
    if bool(overrides) != bool(args.variant_dir):
        parser.error("use --variant-dir together with at least one parameter override")
    if args.variant_dir and (args.check or args.probe):
        parser.error("variant export cannot be combined with --check or --probe")
    if args.switch_width is not None and not .6 <= args.switch_width <= 1.8:
        parser.error("--switch-width must be 0.6–1.8 mm; otherwise redesign the fork")
    if args.switch_x is not None and not 3.3 <= args.switch_x <= 3.7:
        parser.error("--switch-x must be 3.3–3.7 mm; otherwise redesign the fork")
    if args.switch_stroke is not None and not .2 <= args.switch_stroke <= 2.4:
        parser.error("--switch-stroke must be 0.2–2.4 mm; otherwise redesign the stops")
    width = args.switch_width if args.switch_width is not None else 1.0
    x = args.switch_x if args.switch_x is not None else 3.5
    stroke = args.switch_stroke if args.switch_stroke is not None else 2.0
    if args.variant_dir and stroke > 3 - width - 2 * abs(x - 3.5) + 1e-9:
        parser.error("chosen stroke/width/X do not fit the assumed 3-mm envelope; measure and redesign")
    verify_sources()
    if args.variant_dir:
        args.variant_dir.mkdir(parents=True, exist_ok=True)
        plate_names, slider_names = dict(PRINT_NAMES), dict(SLIDER_NAMES)
        plate_names["на_столе_ползунок"] = "03_CENTERED_SLIDER_PARAMETERIZED_SWITCH"
        slider_names["на_столе_калибр_рычага"] = "03_PARAMETERIZED_PIN_GAUGE_NOT_SWITCH"
        gap = args.thread_gap if args.thread_gap is not None else .20
        description = DESCRIPTION + (f" Variant: lever width {width:g} mm, midpoint X {x:g} mm, "
                                     f"total stroke {stroke:g} mm, radial thread gap {gap:g} mm.")
        for scene, names, suffix in ((maker.PLATE, plate_names, "PARTS"),
                                     (maker.SLIDER, slider_names, "SLIDER_TEST")):
            dest = args.variant_dir / f"clover_V13_EDGE_VARIANT_{suffix}.3mf"
            dest.write_bytes(make_3mf(build_objects(scene, **overrides), names,
                                      "V13 EDGE PARAMETER VARIANT", description))
            print(f"Wrote {dest}")
        return 0
    ok, scenes = True, {}
    for source, dest, names, title in LAYOUTS:
        objects = build_objects(source)
        scenes[source] = {o.name: o for o in objects}
        data = make_3mf(objects, names, title, DESCRIPTION)
        if args.check:
            same = dest.is_file() and same_3mf(dest.read_bytes(), data)
            ok &= same
            print(f"{'Up to date' if same else 'Out of date'}: {dest}")
        else:
            dest.write_bytes(data)
            print(f"Wrote {dest} ({len(data)} bytes)")
    if args.probe:
        args.probe.mkdir(parents=True, exist_ok=True)
        (args.probe / "NOT_FOR_PRINTING.txt").write_text(
            "Individual CAD diagnostics, not print plates or electrically safe parts.\n", encoding="utf-8")
        for label, (scene, name) in PROBE_OBJECTS.items():
            path = args.probe / f"clover45_v13_{label}_probe.stl"
            path.write_bytes(export_stl([scenes[scene][name]]))
            print(f"Wrote diagnostic mesh {path}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
