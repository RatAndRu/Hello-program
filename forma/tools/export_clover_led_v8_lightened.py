"""Export V8 print plates and coupons; nothing here is physically validated.

The editable assembly contains illustrative electronics and must NOT be printed
as one object. V8 starts from the saved V7 *slotted reconstruction*, not the
lost original. The V8 spring is experimentally thin; compare the separate V7
slotted control. The printed P3 x 0.8 thread is non-standard, not ISO M3.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.geometry import export_stl  # noqa: E402
from export_clover_led_threaded_prototype import build_objects  # noqa: E402
from export_clover_led_inset_clicker_prototype import make_3mf  # noqa: E402
from export_clover_led_integrated_clips_v5 import (  # noqa: E402
    PRINT_NAMES as V5_PRINT_NAMES, BUTTON_NAMES as V5_BUTTON_NAMES,
    SLIDER_NAMES, LED_NAMES, HOLDER_NAMES, THREAD_NAMES,
)
import make_clover_led_v8_lightened as maker  # noqa: E402

EXAMPLES = ROOT / "examples"
PRINT_3MF = EXAMPLES / "clover_45_V8_LIGHTENED_SEPARATE_PARTS.3mf"
BUTTON_3MF = EXAMPLES / "clover_45_V8_LIGHTENED_BUTTON_SPRING_COMPARE.3mf"
SLIDER_3MF = EXAMPLES / "clover_45_V8_LIGHTENED_SLIDER_TEST.3mf"
LED_3MF = EXAMPLES / "clover_45_V8_LIGHTENED_LED_TEST.3mf"
HOLDER_3MF = EXAMPLES / "clover_45_V8_LIGHTENED_FOUR_CLIP_TEST.3mf"
THREAD_3MF = EXAMPLES / "clover_45_V8_LIGHTENED_THREE_THREAD_TESTS.3mf"

PRINT_NAMES = {name: label.replace("SEPARATE_FLEXURE", "V8_THIN_SLOTTED_EXPERIMENTAL")
               if "пружина_" in name else label for name, label in V5_PRINT_NAMES.items()}
BUTTON_NAMES = {**V5_BUTTON_NAMES,
                "на_столе_пружина_контроль": "04_V7_SLOTTED_CONTROL_SPRING_SEPARATE"}
BUTTON_NAMES["на_столе_пружина"] = "03_V8_THIN_SLOTTED_SPRING_SEPARATE"

DESCRIPTION = ("Experimental V8 based on the saved V7 slotted reconstruction; not the lost original. "
               "Unprinted, unassembled, unmeasured components. No electronics, G-code or printer profile. "
               "Fit, spring return, snap, fatigue and electrical safety are unverified. "
               "P3 x 0.8 is a matched non-ISO printed thread. Print fit coupons first.")
LAYOUTS = (
    (maker.PLATE, PRINT_3MF, PRINT_NAMES, "V8 LIGHTENED - 13 SEPARATE PARTS"),
    (maker.BUTTON_TEST, BUTTON_3MF, BUTTON_NAMES, "V8 BUTTON COUPON - V8 AND V7 SPRINGS"),
    (maker.SLIDER_TEST, SLIDER_3MF, SLIDER_NAMES, "V8 TROUGH SLIDER FIT TEST"),
    (maker.LED_TEST, LED_3MF, LED_NAMES, "V8 LED CLIPS AND NOMINAL GAUGE"),
    (maker.HOLDER_TEST, HOLDER_3MF, HOLDER_NAMES, "V8 FOUR HOLDER CLIPS TEST"),
    (maker.THREAD_TEST, THREAD_3MF, THREAD_NAMES, "V8 THREE NON-ISO THREAD FIT TESTS"),
)
PROBE_OBJECTS = {
    "body": (maker.PLATE, "на_столе_корпус"),
    "lid": (maker.PLATE, "на_столе_крышка"),
    "slider": (maker.PLATE, "на_столе_ползунок"),
    "heart": (maker.PLATE, "на_столе_сердце_верх"),
    "spring_v8": (maker.BUTTON_TEST, "на_столе_пружина"),
    "spring_v7_control": (maker.BUTTON_TEST, "на_столе_пружина_контроль"),
    "button_body": (maker.BUTTON_TEST, "на_столе_фрагмент"),
    "slider_body": (maker.SLIDER_TEST, "на_столе_фрагмент_щели"),
    "led_body": (maker.LED_TEST, "на_столе_LED_фрагмент"),
    "holder_body": (maker.HOLDER_TEST, "на_столе_фрагмент_отсека"),
    "holder_dummy": (maker.HOLDER_TEST, "на_столе_имитация"),
    "screw": (maker.THREAD_TEST, "на_столе_винт_1"),
}


def verify_sources() -> None:
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            raise ValueError(f"Generated scene missing or stale: {path}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="compare 3MF bytes, do not rewrite")
    ap.add_argument("--probe", type=Path, help="write temporary diagnostic STL meshes, not print plates")
    ap.add_argument("--variant-dir", type=Path, help="separate output directory for a configured plate and slider coupon")
    ap.add_argument("--switch-x", type=float, help="mock switch X offset, between -2 and 2 mm")
    ap.add_argument("--thread-gap", type=float, choices=(.15, .20, .25), help="radial clearance chosen by physical coupon")
    args = ap.parse_args()
    if args.switch_x is not None and not -2 <= args.switch_x <= 2:
        ap.error("--switch-x must be between -2 and 2")
    variant = args.variant_dir is not None
    if not variant and (args.switch_x is not None or args.thread_gap is not None):
        ap.error("parameter overrides require --variant-dir")
    if variant and (args.check or args.probe):
        ap.error("a variant cannot be combined with --check or --probe")
    verify_sources()
    if variant:
        args.variant_dir.mkdir(parents=True, exist_ok=True)
        sx = -1.5 if args.switch_x is None else args.switch_x
        gap = .20 if args.thread_gap is None else args.thread_gap
        label = f"X_{sx:+.2f}_GAP_{gap:.2f}"
        for source, dest, names in (
            (maker.PLATE, args.variant_dir / f"clover_V8_LIGHTENED_{label}.3mf", PRINT_NAMES),
            (maker.SLIDER_TEST, args.variant_dir / f"clover_V8_LIGHTENED_SLIDER_{label}.3mf", SLIDER_NAMES),
        ):
            objects = build_objects(source.read_text(encoding="utf-8"), switch_x=sx, thread_gap=gap)
            dest.write_bytes(make_3mf(objects, names, "V8 CONFIGURED " + label, DESCRIPTION))
            print(f"Wrote {dest}")
        return 0

    ok = True
    scenes = {}
    for source, dest, names, title in LAYOUTS:
        objects = build_objects(source.read_text(encoding="utf-8"))
        scenes[source] = {o.name: o for o in objects}
        data = make_3mf(objects, names, title, DESCRIPTION)
        if args.check:
            same = dest.is_file() and dest.read_bytes() == data
            ok &= same
            print(f"{'Up to date' if same else 'Out of date'}: {dest}")
        else:
            dest.write_bytes(data)
            print(f"Wrote {dest} ({len(data)} bytes)")
    if args.probe:
        args.probe.mkdir(parents=True, exist_ok=True)
        (args.probe / "NOT_FOR_PRINTING.txt").write_text(
            "Temporary diagnostic STLs, not print plates. V8 is an unvalidated prototype.\n", encoding="utf-8")
        for label, (scene, name) in PROBE_OBJECTS.items():
            dest = args.probe / f"clover45_v8_{label}_probe.stl"
            dest.write_bytes(export_stl([scenes[scene][name]]))
            print(f"Diagnostic mesh (not a print plate): {dest}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
