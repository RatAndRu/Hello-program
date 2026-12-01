"""Export the V5 experimental parts and five fit coupons as separate 3MFs.

There is no electronics, battery, printer profile or G-code in these files.
The two printed fit gauges are only simplified nominal blocks, NOT electronic
components. No fit, removable supports, flex, retention or safety is proven.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forma.geometry import export_stl  # noqa: E402
from export_clover_led_threaded_prototype import build_objects  # noqa: E402
from export_clover_led_inset_clicker_prototype import make_3mf  # noqa: E402
from export_clover_led_hidden_clicker_v3 import THREAD_NAMES  # noqa: E402
from make_clover_led_integrated_clips_v5 import (  # noqa: E402
    ASSEMBLY, V4, PLATE, BUTTON, SLIDER_TEST, LED_TEST, HOLDER_TEST, THREAD, KEYS,
    assembly_content, plate_content, button_content, slider_content, led_content,
    holder_content, thread_content,
)

EXAMPLES = ROOT / "examples"
PRINT = EXAMPLES / "clover_45_V5_SEPARATE_PARTS_PRINT.3mf"
BUTTON_3MF = EXAMPLES / "clover_45_V5_ONE_BUTTON_FIT_TEST.3mf"
SLIDER_3MF = EXAMPLES / "clover_45_V5_SNAP_SLIDER_FIT_TEST.3mf"
LED_3MF = EXAMPLES / "clover_45_V5_LED_CLIP_FIT_TEST.3mf"
HOLDER_3MF = EXAMPLES / "clover_45_V5_HOLDER_CLIP_FIT_TEST.3mf"
THREAD_3MF = EXAMPLES / "clover_45_V5_THREE_THREAD_FIT_TESTS.3mf"

PRINT_NAMES = {
    "на_столе_корпус": "01_BODY_INTEGRATED_LED_AND_HOLDER_CLIPS_EXPERIMENTAL",
    "на_столе_крышка": "02_LID_RECESSED_PHOTO_INSPIRED_CLOVER",
    "на_столе_ползунок": "03_SNAP_SLIDER_EXPERIMENTAL",
    "на_столе_винт1": "04_LID_CUSTOM_P3_08_SCREW_1",
    "на_столе_винт2": "05_LID_CUSTOM_P3_08_SCREW_2",
}
for direction, en, _angle, _color in KEYS:
    PRINT_NAMES[f"на_столе_сердце_{direction}"] = f"HEART_{en.upper()}_SEPARATE_CAP"
    PRINT_NAMES[f"на_столе_пружина_{direction}"] = f"SPRING_{en.upper()}_SEPARATE_FLEXURE"
BUTTON_NAMES = {
    "на_столе_фрагмент": "01_BODY_ONE_BUTTON_COUPON",
    "на_столе_сердце": "02_ONE_BUTTON_CAP",
    "на_столе_пружина": "03_ONE_BUTTON_SPRING",
}
SLIDER_NAMES = {
    "на_столе_фрагмент_щели": "01_LID_SLOT_SNAP_COUPON",
    "на_столе_пробный_ползунок": "02_SNAP_SLIDER_SEPARATE",
}
LED_NAMES = {
    "на_столе_LED_фрагмент": "01_EXACT_BODY_LED_CLIP_COUPON",
    "на_столе_LED_калибр": "02_NOMINAL_5MM_LED_FLANGE_GAUGE_NOT_LED",
}
HOLDER_NAMES = {
    "на_столе_фрагмент_отсека": "01_BODY_SECTION_INTEGRATED_HOLDER_CLIPS",
    "на_столе_имитация": "02_NOMINAL_23MM_HOLDER_BLOCK_NOT_HOLDER",
}

LAYOUTS = (
    (PLATE, PRINT, plate_content, PRINT_NAMES, "CLOVER V5 - 13 SEPARATE EXPERIMENTAL PARTS",
     "Body with integral clips, lid, snap slider, four hearts, four springs and two custom printed screws. "
     "No electronics. Print and inspect fit coupons first; clips and retention are unverified."),
    (BUTTON, BUTTON_3MF, button_content, BUTTON_NAMES, "CLOVER V5 - ONE BUTTON FIT COUPON",
     "Three separate parts: body section, heart and spring. Clicking and return unverified."),
    (SLIDER_TEST, SLIDER_3MF, slider_content, SLIDER_NAMES, "CLOVER V5 - SNAP SLIDER FIT COUPON",
     "Two separate parts: exact lid section and slider. Elasticity and durability unverified."),
    (LED_TEST, LED_3MF, led_content, LED_NAMES, "CLOVER V5 - LED CLIP FIT COUPON",
     "Exact body section and a printed nominal 5/6 mm gauge, NOT an LED. Real LED measurements unknown."),
    (HOLDER_TEST, HOLDER_3MF, holder_content, HOLDER_NAMES, "CLOVER V5 - HOLDER CLIP FIT COUPON",
     "Exact body section and a nominal 23 mm mock block, NOT a battery holder. "
     "No separate retaining bar or glue in the intended assembly; real fit is unverified."),
    (THREAD, THREAD_3MF, lambda _: thread_content(), THREAD_NAMES, "CLOVER V5 - THREE P3 X 0.8 THREAD FIT COUPONS",
     "Three blocks marked I, II, III and three identical screws. Radial clearances 0.15, 0.20 and 0.25 mm. Not ISO M3."),
)

PROBE_OBJECTS = {
    "body": "на_столе_корпус", "lid": "на_столе_крышка", "slider": "на_столе_ползунок",
    "heart": "на_столе_сердце_верх", "spring": "на_столе_пружина_верх",
    "button_body": "на_столе_фрагмент", "slider_body": "на_столе_фрагмент_щели",
    "led_body": "на_столе_LED_фрагмент", "led_gauge": "на_столе_LED_калибр",
    "holder_body": "на_столе_фрагмент_отсека", "holder_dummy": "на_столе_имитация",
    "screw": "на_столе_винт_1", "thread_015": "на_столе_блок_1",
    "thread_020": "на_столе_блок_2", "thread_025": "на_столе_блок_3",
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="compare generated 3MFs without writing")
    ap.add_argument("--probe", type=Path, help="write temporary diagnostic STL meshes (not print plates)")
    ap.add_argument("--variant-gap", type=float, choices=(.15, .20, .25),
                    help="fit-tested radial thread gap for an alternate full print plate")
    ap.add_argument("--variant-dir", type=Path,
                    help="directory for the alternate 3MF; standard files are not overwritten")
    args = ap.parse_args()
    if (args.variant_gap is None) != (args.variant_dir is None):
        ap.error("--variant-gap and --variant-dir must be supplied together")
    variant = args.variant_gap is not None
    if variant and (args.check or args.probe):
        ap.error("a variant cannot be combined with --check or --probe")
    if variant:
        args.variant_dir.mkdir(parents=True, exist_ok=True)
    source = ASSEMBLY.read_text(encoding="utf-8")
    if source != assembly_content(V4.read_text(encoding="utf-8")):
        raise ValueError("Assembly is stale")
    ok, by_name = True, {}
    for forma, dest, generator, labels, title, description in LAYOUTS:
        if variant and forma != PLATE:
            continue
        script = forma.read_text(encoding="utf-8")
        if script != generator(source):
            raise ValueError(f"Layout source is stale: {forma}")
        if variant:
            gap = args.variant_gap
            dest = args.variant_dir / f"{dest.stem}_GAP_{round(gap * 100):03d}{dest.suffix}"
            objects = build_objects(script, thread_gap=gap)
            title += f" - RADIAL THREAD GAP {gap:.2f} MM"
            description += f" Selected radial thread clearance {gap:.2f} mm; choose only after a physical fit test."
        else:
            objects = build_objects(script)
        by_name.update({obj.name: obj for obj in objects})
        data = make_3mf(objects, labels, title, description)
        if args.check:
            same = dest.exists() and dest.read_bytes() == data
            print(f"{'Up to date' if same else 'Out of date'}: {dest}")
            ok &= same
        else:
            dest.write_bytes(data)
            print(f"Wrote {dest} ({len(data)} bytes)")
    if args.probe:
        args.probe.mkdir(parents=True, exist_ok=True)
        (args.probe / "NOT_FOR_PRINTING.txt").write_text(
            "TEMPORARY DIAGNOSTIC STLs; not print plates. V5 mechanical and electrical safety unverified.\n",
            encoding="utf-8")
        for label, name in PROBE_OBJECTS.items():
            obj = by_name[name]
            dest = args.probe / f"clover45_v5_{label}_probe.stl"
            dest.write_bytes(export_stl([obj]))
            print(f"Diagnostic {dest}: {obj.manifold.volume():.3f} mm³")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
