"""Export separate V11 experimental parts and fit coupons, never the assembly.

The supplied STL has not been physically verified. At this thickness its
straight LED leads intersect the holder; wiring and electrical isolation have
NOT been solved. These are unsliced prototypes, not a safe product. There is
no electronics, G-code, support plan, material or printer profile in a 3MF.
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
from export_clover_led_inset_clicker_prototype import make_3mf  # noqa: E402
from export_clover_led_v9_cleaned import same_3mf  # noqa: E402
import make_clover_led_v11_slim as maker  # noqa: E402

EXAMPLES = ROOT / "examples"
PRINT_3MF = EXAMPLES / "clover_45_V11_SLIM_SEPARATE_PARTS.3mf"
BUTTON_3MF = EXAMPLES / "clover_45_V11_SLIM_BUTTON_COMPARE.3mf"
SLIDER_3MF = EXAMPLES / "clover_45_V11_SLIM_SLIDER_SWITCH_TEST.3mf"
LED_3MF = EXAMPLES / "clover_45_V11_SLIM_LED_CLIP_TEST.3mf"
HOLDER_3MF = EXAMPLES / "clover_45_V11_SLIM_HOLDER_LID_TEST.3mf"
THREAD_3MF = EXAMPLES / "clover_45_V11_SLIM_THREE_THREAD_TESTS.3mf"

PRINT_NAMES = {
    "на_столе_корпус": "01_BODY_12MM_INTEGRATED_CLIPS",
    "на_столе_крышка": "02_LID_1_2MM_ENGRAVING_ON_BED",
    "на_столе_ползунок": "03_SLIDER_FOR_3MM_SWITCH_EXPERIMENTAL",
    "на_столе_винт1": "04_CUSTOM_P3_08_CROSS_1",
    "на_столе_винт2": "05_CUSTOM_P3_08_CROSS_2",
}
for direction, english, _angle, _color in maker.KEYS:
    PRINT_NAMES[f"на_столе_сердце_{direction}"] = f"HEART_{english.upper()}_1_6MM_SEPARATE"
    PRINT_NAMES[f"на_столе_пружина_{direction}"] = f"SPRING_{english.upper()}_V8_SLOTTED_EXPERIMENTAL"
BUTTON_NAMES = {
    "на_столе_фрагмент": "01_BODY_ONE_BUTTON_COUPON",
    "на_столе_сердце": "02_HEART_1_6MM_COUPON",
    "на_столе_пружина": "03_V8_0_8MM_SLOTTED_SPRING",
    "на_столе_пружина_контроль": "04_V7_1_0MM_SLOTTED_CONTROL_CHOOSE_ONE",
}
SLIDER_NAMES = {
    "на_столе_фрагмент_щели": "01_LID_SLOT_COUPON",
    "на_столе_пробный_ползунок": "02_SLIDER_COUPON",
    "на_столе_калибр_рычага": "03_3X2X2MM_GAUGE_NOT_SWITCH",
}
LED_NAMES = {
    "на_столе_LED_фрагмент": "01_LED_CLIPS_BODY_COUPON",
    "на_столе_LED_калибр": "02_NOMINAL_LED_GAUGE_NOT_ELECTRONIC",
}
HOLDER_NAMES = {
    "на_столе_фрагмент_отсека": "01_BODY_FOUR_HOLDER_CLIPS_COUPON",
    "на_столе_фрагмент_крышки": "02_LID_WITH_CLIP_POCKETS_COUPON",
    "на_столе_имитация": "03_24MM_GAUGE_NOT_BATTERY_HOLDER",
}
THREAD_NAMES = {
    **{f"на_столе_блок_{i}": f"BLOCK_{i}_RADIAL_CLEARANCE_{gap}_MM" for i, gap in
       ((1, "0_15"), (2, "0_20"), (3, "0_25"))},
    **{f"на_столе_винт_{i}": f"SCREW_{i}_CUSTOM_P3_08_NOT_ISO_M3" for i in (1, 2, 3)},
}
DESCRIPTION = (
    "Unprinted V11 fit-test concept from V10 and the supplied STL, assumed mm. "
    "Straight LED leads conflict with the battery holder; wiring and insulation are unresolved. "
    "Hook total width 2.0 mm, radial overhang 0.4 mm. "
    "Mechanical function, tolerances, supports, strength and electrical safety are unverified. "
    "Print coupons before the whole prototype. Custom P3 x 0.8, NOT ISO M3. "
    "Separate parts only; no electronics, G-code, printer profile or settings."
)
LAYOUTS = (
    (maker.PLATE, PRINT_3MF, PRINT_NAMES, "V11 SLIM - 13 SEPARATE PROTOTYPE PARTS"),
    (maker.BUTTON, BUTTON_3MF, BUTTON_NAMES, "V11 BUTTON AND TWO ALTERNATIVE SPRINGS"),
    (maker.SLIDER, SLIDER_3MF, SLIDER_NAMES, "V11 SLIDER AND 3MM SWITCH GAUGE"),
    (maker.LED, LED_3MF, LED_NAMES, "V11 LED CLIP AND NOMINAL GAUGE"),
    (maker.HOLDER, HOLDER_3MF, HOLDER_NAMES, "V11 HOLDER CLIPS AND LID COUPON"),
    (maker.THREAD, THREAD_3MF, THREAD_NAMES, "V11 THREE CUSTOM THREADS"),
)
PROBE_OBJECTS = {
    "body": (maker.PLATE, "на_столе_корпус"),
    "lid": (maker.PLATE, "на_столе_крышка"),
    "slider": (maker.PLATE, "на_столе_ползунок"),
    "heart": (maker.PLATE, "на_столе_сердце_верх"),
    "spring_v8": (maker.BUTTON, "на_столе_пружина"),
    "spring_v7": (maker.BUTTON, "на_столе_пружина_контроль"),
    "button_body": (maker.BUTTON, "на_столе_фрагмент"),
    "slider_lid": (maker.SLIDER, "на_столе_фрагмент_щели"),
    "led_body": (maker.LED, "на_столе_LED_фрагмент"),
    "led_gauge": (maker.LED, "на_столе_LED_калибр"),
    "holder_body": (maker.HOLDER, "на_столе_фрагмент_отсека"),
    "holder_lid": (maker.HOLDER, "на_столе_фрагмент_крышки"),
    "holder_gauge": (maker.HOLDER, "на_столе_имитация"),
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
    parser.add_argument("--check", action="store_true", help="compare output 3MF geometry and metadata, ignoring mesh order")
    parser.add_argument("--probe", type=Path, help="write temporary diagnostic-only STLs")
    parser.add_argument("--variant-gap", type=float, choices=(.15, .20, .25), help="radial thread clearance")
    parser.add_argument("--variant-dir", type=Path, help="separate directory for the configured main plate")
    args = parser.parse_args()
    if (args.variant_gap is None) != (args.variant_dir is None):
        parser.error("--variant-gap and --variant-dir must be used together")
    if args.variant_dir and (args.check or args.probe):
        parser.error("a variant cannot be combined with --check or --probe")
    verify_sources()
    if args.variant_dir:
        args.variant_dir.mkdir(parents=True, exist_ok=True)
        objects = build_objects(maker.PLATE, thread_gap=args.variant_gap)
        label = f"{args.variant_gap:.2f}"
        dest = args.variant_dir / f"clover_45_V11_SLIM_GAP_{round(args.variant_gap*100):03d}.3mf"
        dest.write_bytes(make_3mf(objects, PRINT_NAMES, "V11 SLIM - RADIAL GAP " + label,
                                  DESCRIPTION + f" Selected radial thread clearance {label} mm."))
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
            "Temporary CAD diagnostic meshes, not print plates. V11 has unresolved electronics.\n", encoding="utf-8")
        for label, (scene, name) in PROBE_OBJECTS.items():
            path = args.probe / f"clover45_v11_{label}_probe.stl"
            path.write_bytes(export_stl([scenes[scene][name]]))
            print(f"Wrote diagnostic mesh {path}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
