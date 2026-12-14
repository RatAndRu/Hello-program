#!/usr/bin/env python3
"""Validate and export the reinforced, rounded-root collet-handle variant."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import manifold3d as mf

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import export_collet_handle as base_export  # noqa: E402
import make_collet_handle_reinforced as maker  # noqa: E402
from export_clover_led_inset_clicker_prototype import make_3mf  # noqa: E402

# Reuse the original presentation and archive checker with the new variant.
base_export.maker = maker
base_export.OUT = maker.OUT
base_export.PREVIEW = maker.OUT / "collet_handle_reinforced_preview.png"
base_export.NAMES = base_export.NAMES

OUT = maker.OUT
PRINT_3MF = OUT / "collet_handle_reinforced_leadin_PETG_print.3mf"
REPORT = OUT / "collet_handle_reinforced_leadin_report.json"
NAMES = base_export.NAMES
DESCRIPTION = (
    "Reinforced unprinted PETG collet-handle prototype, millimeters. "
    "Original 94 mm body and 26 mm cap. Guard radius reduced from R11 to R10.5. "
    "Petal roots have R0.5 tangent base fillets, R1.0 thread-root fillets and "
    "R1.0 convex rounding at the thread-to-cone transition. Three flat-sided "
    "triangular gussets without chamfers reinforce the petal bases. The stem, "
    "collar and both root fillets are one continuous lathe profile, avoiding "
    "coplanar transition caps. Both thread starts use a radial lead-in of the "
    "full round profile, so no flat wire cap or pointed taper starts on a "
    "visible wall. The cap entry is one smooth profile and keeps the original "
    "round-flank thread pitch, handedness and nominal flank clearance. "
    "128 angular segments and a 0.001 mm chord tolerance are used on the "
    "transition surfaces. Two separate upright print solids. "
    "No G-code or printer profile; strength, fit and clamping are unverified."
)


def build_objects(path: Path):
    return base_export.build_objects(path)


def close(actual: float, expected: float, tolerance: float = 0.02) -> bool:
    return abs(actual - expected) <= tolerance


def section_radii(manifold, z: float) -> tuple[float, float]:
    return base_export.section_radii(manifold, z)


def radius_at_angle(manifold, z: float, angle_deg: float) -> float:
    """Наружный радиус сечения в заданном направлении, без гусеток."""
    direction = (math.cos(math.radians(angle_deg)),
                 math.sin(math.radians(angle_deg)))
    best = 0.0
    for polygon in manifold.slice(z).to_polygons():
        points = list(polygon)
        for index, a in enumerate(points):
            b = points[(index + 1) % len(points)]
            edge = (b[0] - a[0], b[1] - a[1])
            denominator = direction[0] * edge[1] - direction[1] * edge[0]
            if abs(denominator) < 1e-12:
                continue
            along = (a[0] * edge[1] - a[1] * edge[0]) / denominator
            segment = (a[0] * direction[1] - a[1] * direction[0]) / denominator
            if along >= -1e-8 and -1e-8 <= segment <= 1.0 + 1e-8:
                best = max(best, along)
    if best <= 0.0:
        raise ValueError(f"No section radius at Z={z}, angle={angle_deg}")
    return best


def validate() -> dict:
    assembly = {o.name: o for o in build_objects(maker.ASSEMBLY)}
    plate = {o.name: o for o in build_objects(maker.PRINT_PLATE)}
    if set(assembly) != {"ручка", "колпачок_сборка"}:
        raise ValueError(f"Unexpected assembly objects: {set(assembly)}")
    if set(plate) != set(NAMES):
        raise ValueError(f"Unexpected print objects: {set(plate)}")

    body, cap = assembly["ручка"], assembly["колпачок_сборка"]
    bb, cb = body.manifold.bounding_box(), cap.manifold.bounding_box()
    if not close(bb[5], 94.0) or not close(bb[2], 0.0):
        raise ValueError(f"Body height/base is wrong: {bb}")
    if not close(bb[3] - bb[0], 21.0) or not close(bb[4] - bb[1], 21.0):
        raise ValueError(f"Guard was not reduced to Ø21 (R10.5): {bb}")
    if not close(cb[5] - cb[2], 26.0) or not close(cb[3] - cb[0], 19.0, 0.03):
        raise ValueError(f"Cap dimensions are wrong: {cb}")
    if not close(cb[2], 71.0):
        raise ValueError(f"Cap is not seated at guard top: {cb}")

    for name, obj in {**assembly, **plate}.items():
        manifold = obj.manifold
        if manifold.status() != mf.Error.NoError:
            raise ValueError(f"{name}: non-manifold status {manifold.status()}")
        if len(manifold.decompose()) != 1:
            raise ValueError(f"{name}: expected one connected printed part")
        if manifold.volume() <= 0:
            raise ValueError(f"{name}: empty part")
    for name, obj in plate.items():
        if not close(obj.manifold.bounding_box()[2], 0.0):
            raise ValueError(f"{name}: print part is not on Z=0")
    if plate["на_столе_колпачок"].manifold.bounding_box()[0] <= 30:
        raise ValueError("Print parts are too close")

    overlap_shape = mf.Manifold.batch_boolean(
        [body.manifold, cap.manifold], mf.OpType.Intersect)
    overlap_parts = [p for p in overlap_shape.decompose() if p.volume() > 1e-6]
    overlap = sum(p.volume() for p in overlap_parts)
    overlap_z_min = min(p.bounding_box()[2] for p in overlap_parts)
    if not 1.0 < overlap < 100.0 or overlap_z_min <= 83.0:
        raise ValueError(
            f"Entry/root fillet collision or wrong cone interference: "
            f"{overlap:.6f} mm^3, Z={overlap_z_min:.3f}")

    # Closed base, hollow grip and original slot/thread dimensions.
    if body.manifold.slice(1.0).num_contour() != 1:
        raise ValueError("Rear base is not closed")
    grip_polygons = []
    for polygon in body.manifold.slice(30.0).to_polygons():
        points = list(polygon)
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        grip_polygons.append((max(xs) - min(xs), max(ys) - min(ys)))
    grip_polygons.sort(reverse=True)
    outer_grip, inner_grip = grip_polygons
    if not close(outer_grip[0], 18.0, 0.1) or not close(outer_grip[1], 15.0, 0.1):
        raise ValueError(f"Grip oval changed: {outer_grip}")
    if not close(inner_grip[0], 12.0, 0.1) or not close(inner_grip[1], 9.0, 0.1):
        raise ValueError(f"Grip cavity changed: {inner_grip}")
    if body.manifold.slice(70.0).num_contour() != 2:
        raise ValueError("Slots cut through the guard")

    def slot_probe(x: float, y: float, z: float) -> float:
        probe = mf.Manifold.cube([0.1, 0.1, 0.1], True).translate([x, y, z])
        return mf.Manifold.batch_boolean(
            [body.manifold, probe], mf.OpType.Intersect).volume()

    if slot_probe(4.0, 0.0, 71.9) <= 1e-9:
        raise ValueError("The slot bottom reaches the guard")
    if slot_probe(4.0, 0.0, 72.1) > 1e-9:
        raise ValueError("The semicircular slot bottom is blocked")
    if slot_probe(4.0, 0.4, 72.1) <= 1e-9:
        raise ValueError("The slot bottom is rectangular")
    if slot_probe(4.0, 0.0, 75.0) > 1e-9:
        raise ValueError("The slot is blocked at the threaded stem")

    # New reinforcement checks on the actual solid. Угол 0° свободен от
    # гусеток, поэтому там измеряется именно дуга R0,5, а не гарда/уголок.
    base_fillet_r = radius_at_angle(body.manifold, 71.25, 0.0)
    expected_base_r = 7.5 - math.sqrt(0.5 ** 2 - 0.25 ** 2)
    gusset_r = section_radii(body.manifold, 71.5)[1]
    collar_r = section_radii(body.manifold, 72.8)[1]
    if not close(base_fillet_r, expected_base_r, 0.01):
        raise ValueError(f"R0.5 base fillet is missing: R{base_fillet_r:.4f}")
    if gusset_r <= 7.10 or gusset_r >= 7.5:
        raise ValueError(f"Triangular root gussets are missing or too large: R{gusset_r:.4f}")
    if not close(collar_r, 7.0, 0.03):
        raise ValueError(f"Root collar changed: R{collar_r:.4f}")

    measured_thread_max_r = 0.0
    for index in range(101):
        z = 73.0 + 10.0 * index / 100.0
        measured_thread_max_r = max(
            measured_thread_max_r, section_radii(body.manifold, z)[1])
    measured_thread_d = 2 * measured_thread_max_r
    if not 13.9 <= measured_thread_d <= 14.0001:
        raise ValueError(f"Male thread exceeds/changes Ø14: Ø{measured_thread_d:.4f}")
    tip_min_r, _ = section_radii(body.manifold, 90.0)
    tip_top_max_r = section_radii(body.manifold, 93.9)[1]
    if not close(2 * tip_min_r, 4.0, 0.15):
        raise ValueError("Central petal bore changed")
    if not close(2 * tip_top_max_r, 7.0, 0.15):
        raise ValueError("Stem tip changed")

    cap_tip_inner_r = section_radii(cap.manifold, 93.9)[0]
    measured_tip_interference = tip_top_max_r - cap_tip_inner_r
    if not close(cap_tip_inner_r, 3.0, 0.05) or not close(
            measured_tip_interference, 0.5, 0.05):
        raise ValueError("Cap cone/preload changed")
    cap_inner_radii = []
    for polygon in cap.manifold.slice(78.0).to_polygons():
        points = list(polygon)
        radii = [math.hypot(p[0], p[1]) for p in points]
        cap_inner_radii.append((min(radii), max(radii)))
    cap_inner_radii.sort()
    if cap_inner_radii[0][0] < 6.70 or cap_inner_radii[0][1] < 7.70:
        raise ValueError(f"Cap thread was reduced: {cap_inner_radii}")
    if cap.manifold.slice(78.0).num_contour() != 2:
        raise ValueError("Cap internal thread is not one clean wall")

    # Entry clearance at the reinforced root is at least 0.19 mm radially.
    entry_clearance = section_radii(cap.manifold, 71.0)[0] - 7.5
    if entry_clearance < 0.19:
        raise ValueError(f"Cap does not clear the root fillet: {entry_clearance:.4f}")

    waffle_count = sum(
        1 for line in maker.common_geometry().splitlines()
        if " = box size=[2,1.6,2] at=" in line
    )
    if waffle_count != 170:
        raise ValueError(f"Expected 170 waffle recesses, got {waffle_count}")

    nose = plate["на_столе_колпачок"].manifold.slice(25.9)
    if nose.num_contour() != 2:
        raise ValueError("Cap nose must have a wall and an opening")
    nose_dims = []
    for polygon in nose.to_polygons():
        points = list(polygon)
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        nose_dims.append((max(xs) - min(xs), max(ys) - min(ys)))
    nose_dims.sort(reverse=True)
    if not close(nose_dims[0][0], 8.0, 0.15) or not close(nose_dims[1][0], 4.5, 0.15):
        raise ValueError(f"Cap nose changed: {nose_dims}")

    text = maker.ASSEMBLY.read_text(encoding="utf-8")
    required = [
        "param root_fillet=0.5 ", "param thread_root_fillet=1.0 ",
        "param thread_top_fillet=1.0 ",
        "param gusset_reach=0.45 ", "param gusset_h=1.3 ", "param gusset_w=1.2 ",
        "param thread_lead_in=0.75 ", "param cap_thread_lead_in=0.5 ",
        "param guard_d=21 ", "ствол_заготовка = lathe",
        "уголок_прототип = rotate", "колпачок_канал = lathe",
    ]
    for fragment in required:
        if fragment not in text:
            raise ValueError(f"Missing reinforced feature: {fragment}")

    return {
        "units": "mm",
        "status": "unprinted reinforced prototype; strength, fit and clamping unverified",
        "overall_handle_length": float(bb[5] - bb[2]),
        "guard_diameter": float(bb[3] - bb[0]),
        "guard_radius": float((bb[3] - bb[0]) / 2),
        "base_root_fillet_mm": 0.5,
        "thread_root_fillet_mm": 1.0,
        "thread_top_fillet_mm": 1.0,
        "gussets": "3 flat-sided triangular gussets without chamfers, 0.45 mm external radial reach, 1.3 mm leg height, 1.2 mm thick",
        "transition_mesh": "128 angular segments, 0.001 mm chord tolerance on the single transition lathe",
        "cap_thread_turns_after_relieved_entry": 4.25,
        "thread_start_lead_in": "full round profile enters radially; handle 0.75 turn from 0.8 mm buried, cap 0.5 turn from 0.5 mm inward; starts on the entry cylinder after the root-clearance zone; no flat start caps",
        "transition_construction": "single lathe profile for stem, collar, R0.5 base and R1.0 thread root; single smooth cap entry profile",
        "base_fillet_measured_radius_mm": 0.5,
        "base_fillet_section_radius_at_z71_25_mm": float(base_fillet_r),
        "gusset_section_max_radius_mm": float(gusset_r),
        "cap_entry_clearance_mm": float(entry_clearance),
        "handle_volume_mm3": float(body.manifold.volume()),
        "cap_volume_mm3": float(cap.manifold.volume()),
        "thread": "male: original round wire, right hand, Ø14 max, pitch 2 mm, 5 turns; cap: same profile/pitch/handedness, 4.25 turns after the relieved entry",
        "thread_measured_max_diameter_mm": float(measured_thread_d),
        "cap_fit": "smooth 4 mm entry blend and radial lead-in; original thread flanks retained",
        "assembly_interference_mm3": float(overlap),
        "assembly_interference_z_min_mm": float(overlap_z_min),
        "cap_cone_radial_interference_mm": float(measured_tip_interference),
        "print": "two separate solids, upright on Z=0, PETG; no slicer profile",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate without writing outputs")
    parser.add_argument("--no-preview", action="store_true", help="skip optional PNG render")
    args = parser.parse_args()
    base_export.verify_sources()
    report = validate()
    objects = build_objects(maker.PRINT_PLATE)
    data = make_3mf(objects, NAMES, "COLLET HANDLE - REINFORCED PETAL ROOTS", DESCRIPTION)
    base_export.check_3mf(data)
    if args.check:
        if not PRINT_3MF.is_file() or PRINT_3MF.read_bytes() != data:
            raise ValueError("3MF is missing or stale")
        print("Up to date:", PRINT_3MF)
    else:
        PRINT_3MF.write_bytes(data)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
        print("Wrote", PRINT_3MF, len(data), "bytes")
        print("Wrote", REPORT)
        if not args.no_preview:
            base_export.render_preview()
            print("Wrote", base_export.PREVIEW)
    print("SHA-256", hashlib.sha256(data).hexdigest())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
