"""Export the unprinted V3 clover and two fit coupons as separate 3MF parts.

The default body thread clearance is 0.20 mm radially; changing thread_gap in
Forma requires a new export. None of these files contains real electronics,
G-code or printer settings. Printability, click, retention and safety are not
validated. Diagnostic STL output is temporary and is not a print plate.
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
from make_clover_led_hidden_clicker_prototype import (  # noqa: E402
    ASSEMBLY, PLATE, BUTTON, THREAD, KEYS, plate_content, button_content, thread_content,
)

EXAMPLES = ROOT / "examples"
PRINT = EXAMPLES / "clover_45_V3_SEPARATE_PARTS_PRINT.3mf"
BUTTON_3MF = EXAMPLES / "clover_45_V3_ONE_BUTTON_FIT_TEST.3mf"
THREAD_3MF = EXAMPLES / "clover_45_V3_THREE_THREAD_FIT_TESTS.3mf"

PRINT_NAMES = {
    "на_столе_корпус": "01_BODY_FACE_DOWN_INSPECT_SUPPORTS",
    "на_столе_крышка": "02_INSET_LID",
    "на_столе_ползунок": "03_OVAL_SLIDER_ONE_PIECE",
    "на_столе_винт1": "04_CUSTOM_P3_08_SCREW_1_EXPERIMENTAL",
    "на_столе_винт2": "05_CUSTOM_P3_08_SCREW_2_EXPERIMENTAL",
}
for direction, en, _angle, _color in KEYS:
    PRINT_NAMES[f"на_столе_сердце_{direction}"] = f"HEART_{en.upper()}_SEPARATE_CAP"
    PRINT_NAMES[f"на_столе_пружина_{direction}"] = f"SPRING_{en.upper()}_SEPARATE_FLEXURE"
BUTTON_NAMES = {
    "на_столе_фрагмент": "01_ONE_BUTTON_BODY_COUPON_FACE_DOWN",
    "на_столе_сердце": "02_ONE_BUTTON_CAP_SEPARATE",
    "на_столе_пружина": "03_ONE_BUTTON_SPRING_SEPARATE",
}
THREAD_NAMES = {}
for i, clearance in enumerate(("015", "020", "025"), 1):
    THREAD_NAMES[f"на_столе_блок_{i}"] = f"BLOCK_{i}_RADIAL_CLEARANCE_0_{clearance[-2:]}_MM"
    THREAD_NAMES[f"на_столе_винт_{i}"] = f"SCREW_{i}_CUSTOM_P3_08_IDENTICAL"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="compare the generated files without writing")
    ap.add_argument("--probe", type=Path, help="write temporary diagnostic STL meshes")
    args = ap.parse_args()
    source = ASSEMBLY.read_text(encoding="utf-8")
    if PLATE.read_text(encoding="utf-8") != plate_content(source):
        raise ValueError("Print plate source is stale")
    if BUTTON.read_text(encoding="utf-8") != button_content(source):
        raise ValueError("Button test source is stale")
    if THREAD.read_text(encoding="utf-8") != thread_content():
        raise ValueError("Thread test source is stale")
    plate = build_objects(PLATE.read_text(encoding="utf-8"))
    button = build_objects(BUTTON.read_text(encoding="utf-8"))
    thread = build_objects(THREAD.read_text(encoding="utf-8"))
    items = {
        PRINT: make_3mf(plate, PRINT_NAMES, "CLOVER 45 V3 - ALL SEPARATE EXPERIMENTAL PARTS",
                        "Body, lid, oval slider, 4 separate caps, 4 separate flexures and 2 "
                        "custom printed screws. Thread clearance 0.20 mm radial. Print the "
                        "button and thread test coupons first. No measured electronics or G-code."),
        BUTTON_3MF: make_3mf(button, BUTTON_NAMES, "CLOVER 45 V3 - ONE BUTTON FIT COUPON",
                             "Three separate items cut from exact geometry; investigate support removal, "
                             "assembly, click and return. Not a validated mechanism."),
        THREAD_3MF: make_3mf(thread, THREAD_NAMES, "CLOVER 45 V3 - THREE P3 X 0.8 THREAD FIT COUPONS",
                             "Three separate blocks marked I, II, III and three identical separate screws. "
                             "Nominal radial clearances 0.15, 0.20, 0.25 mm. Not ISO M3."),
    }
    ok = True
    for path, data in items.items():
        if args.check:
            same = path.exists() and path.read_bytes() == data
            print(f"{'Up to date' if same else 'Out of date'}: {path}")
            ok &= same
        else:
            path.write_bytes(data)
            print(f"Wrote {path} ({len(data)} bytes)")
    if args.probe:
        args.probe.mkdir(parents=True, exist_ok=True)
        (args.probe / "NOT_FOR_PRINTING.txt").write_text(
            "TEMPORARY DIAGNOSTIC STLs; not print plates. V3 fit/click/safety unverified.\n", encoding="utf-8")
        index = {o.name: o for o in plate + button + thread}
        for label, name in {
            "body": "на_столе_корпус", "lid": "на_столе_крышка", "slider": "на_столе_ползунок",
            "heart": "на_столе_сердце_верх", "spring": "на_столе_пружина_верх",
            "button_body": "на_столе_фрагмент", "screw": "на_столе_винт_1",
            "thread_015": "на_столе_блок_1", "thread_020": "на_столе_блок_2",
            "thread_025": "на_столе_блок_3",
        }.items():
            path = args.probe / f"clover45_v3_{label}_probe.stl"
            path.write_bytes(export_stl([index[name]]))
            print(f"Diagnostic {path}: {index[name].manifold.volume():.3f} mm³")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
