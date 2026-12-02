"""Export V10's separate print parts and fit coupons, not its assembly.

This is an unprinted prototype. Test the button and thread coupons first.
The four T-root springs remain separate parts; the printed P3 x 0.8 thread
is matched and non-ISO. These 3MFs contain neither electronics nor G-code.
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
from export_clover_led_v9_cleaned import (  # noqa: E402
    same_3mf, PRINT_NAMES, BUTTON_NAMES, SLIDER_NAMES, LED_NAMES,
    HOLDER_NAMES, THREAD_NAMES,
)
import make_clover_led_v10_repaired as maker  # noqa: E402

EXAMPLES = ROOT / "examples"
PRINT_3MF = EXAMPLES / "clover_45_V10_REPAIRED_SEPARATE_PARTS.3mf"
BUTTON_3MF = EXAMPLES / "clover_45_V10_REPAIRED_BUTTON_SPRING_COMPARE.3mf"
SLIDER_3MF = EXAMPLES / "clover_45_V10_REPAIRED_SLIDER_TEST.3mf"
LED_3MF = EXAMPLES / "clover_45_V10_REPAIRED_LED_TEST.3mf"
HOLDER_3MF = EXAMPLES / "clover_45_V10_REPAIRED_FOUR_CLIP_TEST.3mf"
THREAD_3MF = EXAMPLES / "clover_45_V10_REPAIRED_THREE_THREAD_TESTS.3mf"
DESCRIPTION = ("Experimental V10 based on the published V9 and reconstructed V7. "
               "The wall is restored and partly overlaps the wire-channel tip; actual routing is unverified. "
               "The spring root is captured by the installed cap, not permanently fixed before assembly. "
               "Matched non-ISO P3 x 0.8 thread. "
               "Unprinted and unmeasured; spring return, snap, assembly, isolation, "
               "strength and electrical safety are unverified. Fit coupons first. "
               "No electronics, G-code or printer profile included.")
LAYOUTS = (
    (maker.PLATE, PRINT_3MF, PRINT_NAMES, "V10 REPAIRED - 13 SEPARATE PARTS"),
    (maker.BUTTON_TEST, BUTTON_3MF, BUTTON_NAMES, "V10 BUTTON COUPON - V8 AND V7 SPRINGS"),
    (maker.SLIDER_TEST, SLIDER_3MF, SLIDER_NAMES, "V10 SLIDER FIT TEST"),
    (maker.LED_TEST, LED_3MF, LED_NAMES, "V10 LED CLIPS AND NOMINAL GAUGE"),
    (maker.HOLDER_TEST, HOLDER_3MF, HOLDER_NAMES, "V10 FOUR HOLDER CLIPS TEST"),
    (maker.THREAD_TEST, THREAD_3MF, THREAD_NAMES, "V10 THREE NON-ISO THREAD FIT TESTS"),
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
    **{f"thread_block_{i}": (maker.THREAD_TEST, f"на_столе_блок_{i}") for i in (1, 2, 3)},
}


def verify_sources() -> None:
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            raise ValueError(f"Generated scene missing or stale: {path}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="compare 3MF geometry and metadata, ignoring mesh order")
    ap.add_argument("--probe", type=Path, help="write temporary diagnostic STLs, not print plates")
    ap.add_argument("--variant-dir", type=Path, help="separate directory for a configured plate and slider coupon")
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
            (maker.PLATE, args.variant_dir / f"clover_V10_REPAIRED_{label}.3mf", PRINT_NAMES),
            (maker.SLIDER_TEST, args.variant_dir / f"clover_V10_REPAIRED_SLIDER_{label}.3mf", SLIDER_NAMES),
        ):
            objects = build_objects(source.read_text(encoding="utf-8"), switch_x=sx, thread_gap=gap)
            dest.write_bytes(make_3mf(objects, names, "V10 CONFIGURED " + label, DESCRIPTION))
            print(f"Wrote {dest}")
        return 0

    ok = True
    scenes = {}
    for source, dest, names, title in LAYOUTS:
        objects = build_objects(source.read_text(encoding="utf-8"))
        scenes[source] = {obj.name: obj for obj in objects}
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
            "Temporary diagnostic STLs, not print plates. V10 is an unvalidated prototype.\n", encoding="utf-8")
        for label, (scene, name) in PROBE_OBJECTS.items():
            dest = args.probe / f"clover45_v10_{label}_probe.stl"
            dest.write_bytes(export_stl([scenes[scene][name]]))
            print(f"Diagnostic mesh (not a print plate): {dest}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
