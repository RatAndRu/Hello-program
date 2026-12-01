"""Export print layouts and fit coupons from the reconstructed V7 scenes.

These are newly reconstructed geometry, not the missing original V7 files.
Nothing here proves printability, flex, assembly, battery safety, electrical
safety or compatibility with the user's unmeasured components. The printed
P3 x 0.8 threads are not ISO M3. The model-only scene must never be printed.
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
    PRINT_NAMES as OLD_PRINT_NAMES, BUTTON_NAMES as OLD_BUTTON_NAMES,
    SLIDER_NAMES, LED_NAMES, HOLDER_NAMES, THREAD_NAMES,
)
import make_clover_led_open_chamber_v7_restored as maker  # noqa: E402

EXAMPLES = ROOT / "examples"
SOLID_3MF = EXAMPLES / "clover_45_V7_RESTORED_SOLID_SPRINGS.3mf"
SLOTTED_3MF = EXAMPLES / "clover_45_V7_RESTORED_SLOTTED_SPRINGS.3mf"
BUTTON_3MF = EXAMPLES / "clover_45_V7_RESTORED_BUTTON_COMPARE.3mf"
SLIDER_3MF = EXAMPLES / "clover_45_V7_RESTORED_SLIDER_TEST.3mf"
LED_3MF = EXAMPLES / "clover_45_V7_RESTORED_LED_TEST.3mf"
HOLDER_3MF = EXAMPLES / "clover_45_V7_RESTORED_FOUR_CLIP_TEST.3mf"
THREAD_3MF = EXAMPLES / "clover_45_V7_RESTORED_THREE_THREAD_TESTS.3mf"


def spring_names(slotted: bool) -> dict[str, str]:
    suffix = "SLOTTED_EXPERIMENTAL" if slotted else "SOLID_CONTROL"
    return {name: label.replace("SEPARATE_FLEXURE", suffix) if "пружина_" in name else label
            for name, label in OLD_PRINT_NAMES.items()}


BUTTON_NAMES = {**OLD_BUTTON_NAMES,
                "на_столе_пружина_прорезь": "04_EXPERIMENTAL_SLOTTED_SPRING_SEPARATE"}
BUTTON_NAMES["на_столе_пружина"] = "03_SOLID_CONTROL_SPRING_SEPARATE"

DESCRIPTION = ("New reconstruction, not the missing original V7. Experimental, unprinted. "
               "No electronics, G-code or printer profile. Battery holder, switch and wires "
               "are unmeasured; fit, snap, flex, durability and safety not validated. "
               "Matched printed P3 x 0.8 thread is not ISO M3.")
LAYOUTS = (
    (maker.SOLID_PLATE, SOLID_3MF, spring_names(False), "V7 RECONSTRUCTED - SOLID SPRINGS"),
    (maker.SLOTTED_PLATE, SLOTTED_3MF, spring_names(True), "V7 RECONSTRUCTED - SLOTTED SPRINGS"),
    (maker.BUTTON_TEST, BUTTON_3MF, BUTTON_NAMES, "V7 RECONSTRUCTED - BUTTON AND TWO SPRINGS"),
    (maker.SLIDER_TEST, SLIDER_3MF, SLIDER_NAMES, "V7 RECONSTRUCTED - SLIDER TEST"),
    (maker.LED_TEST, LED_3MF, LED_NAMES, "V7 RECONSTRUCTED - LED CLIPS TEST"),
    (maker.HOLDER_TEST, HOLDER_3MF, HOLDER_NAMES, "V7 RECONSTRUCTED - FOUR HOLDER CLIPS TEST"),
    (maker.THREAD_TEST, THREAD_3MF, THREAD_NAMES, "V7 RECONSTRUCTED - THREE THREAD GAPS"),
)
PROBE_OBJECTS = {
    "body": (maker.SOLID_PLATE, "на_столе_корпус"),
    "lid": (maker.SOLID_PLATE, "на_столе_крышка"),
    "slider": (maker.SOLID_PLATE, "на_столе_ползунок"),
    "heart": (maker.SOLID_PLATE, "на_столе_сердце_верх"),
    "spring_solid": (maker.BUTTON_TEST, "на_столе_пружина"),
    "spring_slotted": (maker.BUTTON_TEST, "на_столе_пружина_прорезь"),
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
            raise ValueError(f"Generated scene is missing or stale: {path}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="check bytes without replacing files")
    ap.add_argument("--probe", type=Path, help="write temporary diagnostic STL meshes")
    ap.add_argument("--variant-dir", type=Path, help="output directory for a separately configured plate and slider coupon")
    ap.add_argument("--switch-x", type=float, help="mock switch X offset, between -2 and 2 mm")
    ap.add_argument("--thread-gap", type=float, choices=(.15, .20, .25), help="radial gap chosen using the physical test")
    ap.add_argument("--spring", choices=("solid", "slotted"), default="solid")
    args = ap.parse_args()
    if args.switch_x is not None and not -2 <= args.switch_x <= 2:
        ap.error("--switch-x must be between -2 and 2")
    variant = args.variant_dir is not None
    if not variant and (args.switch_x is not None or args.thread_gap is not None or args.spring != "solid"):
        ap.error("parameter overrides require --variant-dir")
    if variant and (args.check or args.probe):
        ap.error("a variant cannot be combined with --check or --probe")
    verify_sources()
    if variant:
        outdir = args.variant_dir
        outdir.mkdir(parents=True, exist_ok=True)
        sx = -1.5 if args.switch_x is None else args.switch_x
        gap = .20 if args.thread_gap is None else args.thread_gap
        source = maker.SLOTTED_PLATE if args.spring == "slotted" else maker.SOLID_PLATE
        label = f"X_{sx:+.2f}_GAP_{gap:.2f}_{args.spring.upper()}"
        overrides = {"switch_x": sx, "thread_gap": gap}
        for src, dst, names, title in (
            (source, outdir / f"clover_V7_RESTORED_{label}.3mf", spring_names(args.spring == "slotted"), "CONFIGURED PRINT PLATE"),
            (maker.SLIDER_TEST, outdir / f"clover_V7_RESTORED_SLIDER_{label}.3mf", SLIDER_NAMES, "CONFIGURED SLIDER TEST"),
        ):
            objects = build_objects(src.read_text(encoding="utf-8"), **overrides)
            dst.write_bytes(make_3mf(objects, names, title + " " + label, DESCRIPTION))
            print(f"Wrote {dst}")
        return 0

    ok = True
    by_scene = {}
    for scene, dest, names, title in LAYOUTS:
        objects = build_objects(scene.read_text(encoding="utf-8"))
        by_scene[scene] = {o.name: o for o in objects}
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
        for label, (scene, name) in PROBE_OBJECTS.items():
            dest = args.probe / f"clover45_v7_restored_{label}_probe.stl"
            dest.write_bytes(export_stl([by_scene[scene][name]]))
            print(f"Diagnostic mesh (not a print plate): {dest}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
