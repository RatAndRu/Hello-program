#!/usr/bin/env python3
"""Validate and export the two upright PETG collet-handle parts as one 3MF."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import zipfile
from xml.etree import ElementTree as ET

import manifold3d as mf

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from forma.run import build  # noqa: E402
from export_clover_led_inset_clicker_prototype import make_3mf  # noqa: E402
import make_collet_handle as maker  # noqa: E402

OUT = maker.OUT
PRINT_3MF = OUT / "collet_handle_PETG_print.3mf"
PREVIEW = OUT / "collet_handle_preview.png"
REPORT = OUT / "collet_handle_report.json"
NAMES = {
    "на_столе_ручка": "01_COLLET_HANDLE_94MM_BODY_ON_BED",
    "на_столе_колпачок": "02_COLLET_CAP_26MM_WIDE_END_ON_BED",
}
DESCRIPTION = (
    "Unprinted PETG prototype from customer measurements, millimeters. "
    "Two separate upright parts: handle rear face on bed, cap wide open end on bed. "
    "Closed 3 mm rear base; hollow grip with 3 mm walls and 170 shallow waffle "
    "square recesses on the two flat faces; the base stays smooth. A 2 mm high "
    "by 2 mm radial collar reinforces the petal roots. Stem/thread are 1 mm "
    "smaller: stem Ø9, wide round-flank custom thread Ø13 max, tip Ø6, three "
    "1.6 mm slots with R0.8 semicircular blind bottoms stopping 1 mm above "
    "the guard, plus a Ø4 mm central bore through the petals. 94 mm body. 26 mm cap with "
    "Ø17 smooth body, Ø19 over ribs, Ø8 nose and Ø3.5 nose opening. "
    "Rounded threads are built from standard spring primitives (no custom "
    "thread parameters), pitch 2 mm, narrower 1.3 mm round hills, wide grooves "
    "and exactly 5 turns. The male thread has a 1 mm tapered runout into the "
    "stem, so its last turn is not cut off as a thin flat disk. "
    "The cap's previous internal thread envelope is not shrunk to the smaller "
    "stem: effective internal thread is about Ø14.6/Ø12.5 and radial clearance "
    "is about 0.82 mm. The entry is relieved to clear the collar. The inner "
    "cone now follows the handle cone shape but is slightly sharper: R5.5 at "
    "the thread exit to R2.5 at the handle tip, whose radius is R3.0. This is "
    "a deliberate 0.5 mm radial geometric interference for clamping. Cap wall "
    "is about 1.2 mm above thread grooves and 2.25 mm at the nose. "
    "Thread fit, clamping, strength, supports and retention are unverified. "
    "No G-code or printer profile."
)


def build_objects(path: Path):
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent, analyze_model=False)
    if not result.ok:
        raise ValueError(f"{path}: {result.error}")
    return result.visible_solids()


def verify_sources() -> None:
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            raise ValueError(f"Generated scene missing or stale: {path}")


def close(actual: float, expected: float, tolerance: float = 0.02) -> bool:
    return abs(actual - expected) <= tolerance


def section_radii(manifold, z: float) -> tuple[float, float]:
    """Min/max radial distance of a section's polygon vertices."""
    import math
    radii = []
    for polygon in manifold.slice(z).to_polygons():
        radii.extend(math.hypot(p[0], p[1]) for p in polygon)
    if not radii:
        raise ValueError(f"Empty section at Z={z}")
    return min(radii), max(radii)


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
    if not close(bb[3] - bb[0], 22.0) or not close(bb[4] - bb[1], 22.0):
        raise ValueError(f"Guard is not Ø22: {bb}")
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
    # Ignore zero-thickness boolean artefacts on the cap's open rim.
    overlap_parts = [p for p in overlap_shape.decompose() if p.volume() > 1e-6]
    overlap = sum(p.volume() for p in overlap_parts)
    # The thread pair stays clear.  Only the deliberately sharper cap cone
    # overlaps the handle cone, starting above the Z=83 thread end.
    overlap_z_min = min(p.bounding_box()[2] for p in overlap_parts)
    overlap_z_max = max(p.bounding_box()[5] for p in overlap_parts)
    if not 1.0 < overlap < 100.0 or overlap_z_min <= 83.0:
        raise ValueError(
            f"Unexpected thread/cone interference: {overlap:.6f} mm^3, "
            f"Z={overlap_z_min:.3f}..{overlap_z_max:.3f}")

    # Independent section measurements of the actual built mesh.
    base_section = body.manifold.slice(1.0)
    grip_section = body.manifold.slice(30.0)
    if base_section.num_contour() != 1:
        raise ValueError("Rear base is not closed: a hole reaches the end face")
    if grip_section.num_contour() != 2:
        raise ValueError("Grip does not have one closed hollow cavity")
    grip_polygons = []
    for polygon in grip_section.to_polygons():
        points = list(polygon)
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        grip_polygons.append((max(xs) - min(xs), max(ys) - min(ys)))
    grip_polygons.sort(reverse=True)
    outer_grip, inner_grip = grip_polygons
    if not close(outer_grip[0], 18.0, 0.1) or not close(outer_grip[1], 15.0, 0.1):
        raise ValueError(f"Grip oval is not 18 x 15: {outer_grip}")
    if not close(inner_grip[0], 12.0, 0.1) or not close(inner_grip[1], 9.0, 0.1):
        raise ValueError(f"Grip cavity is not 12 x 9 (3 mm wall): {inner_grip}")
    if body.manifold.slice(70.0).num_contour() != 2:
        raise ValueError("Slots cut through the guard instead of stopping above it")
    if body.manifold.slice(75.0).num_contour() not in (3, 4):
        raise ValueError("Three slots do not pass through the threaded stem")

    def slot_probe(x: float, y: float, z: float) -> float:
        probe = mf.Manifold.cube([0.1, 0.1, 0.1], True).translate([x, y, z])
        return mf.Manifold.batch_boolean(
            [body.manifold, probe], mf.OpType.Intersect).volume()

    if slot_probe(4.0, 0.0, 71.9) <= 1e-9:
        raise ValueError("The slot bottom reaches closer than 1 mm to the guard")
    if slot_probe(4.0, 0.0, 72.1) > 1e-9:
        raise ValueError("The semicircular slot bottom is blocked")
    if slot_probe(4.0, 0.4, 72.1) <= 1e-9:
        raise ValueError("The slot bottom is rectangular instead of semicircular")
    if slot_probe(4.0, 0.7, 72.2) <= 1e-9:
        raise ValueError("The semicircular slot bottom does not widen correctly")
    if slot_probe(4.0, 0.0, 75.0) > 1e-9:
        raise ValueError("The 1.6 mm slot is blocked at the threaded stem")

    rim_max_r = section_radii(body.manifold, 72.0)[1]
    tip_min_r, _tip_max_r = section_radii(body.manifold, 90.0)
    tip_top_max_r = section_radii(body.manifold, 93.9)[1]
    if not close(2 * rim_max_r, 13.0, 0.05):
        raise ValueError(f"Petal-root collar is not Ø13: {2 * rim_max_r}")
    measured_thread_max_r = 0.0
    for index in range(101):
        z = 73.0 + 10.0 * index / 100.0
        measured_thread_max_r = max(
            measured_thread_max_r, section_radii(body.manifold, z)[1])
    measured_thread_d = 2 * measured_thread_max_r
    if not 12.9 <= measured_thread_d <= 13.0:
        raise ValueError(
            f"Thread must approach but not exceed Ø13: measured Ø{measured_thread_d:.4f}")
    if not close(2 * tip_min_r, 4.0, 0.15):
        raise ValueError(f"Central petal bore is not Ø4: {2 * tip_min_r}")
    if not close(2 * tip_top_max_r, 6.0, 0.15):
        raise ValueError(f"Reduced stem tip is not Ø6: {2 * tip_top_max_r}")
    cap_tip_inner_r = section_radii(cap.manifold, 93.9)[0]
    measured_tip_interference = tip_top_max_r - cap_tip_inner_r
    if not close(cap_tip_inner_r, 2.5, 0.05) or not close(
            measured_tip_interference, 0.5, 0.05):
        raise ValueError(
            f"Cap cone tip is not R2.5 with 0.5 mm radial interference: "
            f"inner R{cap_tip_inner_r:.4f}, interference "
            f"{measured_tip_interference:.4f}")
    # The cap outer rim is Ø19; inspect the inner contour separately below.
    cap_inner_radii = []
    for polygon in cap.manifold.slice(78.0).to_polygons():
        points = list(polygon)
        radii = [math.hypot(p[0], p[1]) for p in points]
        cap_inner_radii.append((min(radii), max(radii)))
    cap_inner_radii.sort()
    if cap_inner_radii[0][0] < 6.20 or cap_inner_radii[0][1] < 7.20:
        raise ValueError(f"Cap internal thread was reduced below Ø14.4: {cap_inner_radii}")
    if cap.manifold.slice(78.0).num_contour() != 2:
        raise ValueError("Cap internal thread is not one clean threaded wall")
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
        xs = [p[0] for p in polygon]
        ys = [p[1] for p in polygon]
        nose_dims.append((max(xs) - min(xs), max(ys) - min(ys)))
    nose_dims.sort(reverse=True)
    if not close(nose_dims[0][0], 8.0, 0.15) or not close(nose_dims[1][0], 3.5, 0.15):
        raise ValueError(f"Cap nose is not Ø8 outside / Ø3.5 inside: {nose_dims}")

    report = {
        "units": "mm",
        "status": "unprinted prototype; thread clearance and cone preload unverified",
        "overall_handle_length": float(bb[5] - bb[2]),
        "handle_bbox": [float(v) for v in bb],
        "cap_bbox": [float(v) for v in cb],
        "grip_central_section": [outer_grip[0], outer_grip[1]],
        "grip_cavity_central_section": [inner_grip[0], inner_grip[1]],
        "rear_base": "closed, 3 mm; no through-hole",
        "grip": "hollow with 3 mm walls; 170 square waffle recesses on two flats, Z=9..53.8",
        "collar": "2 mm high x 2 mm radial, Ø13, directly on guard",
        "stem_and_tip": "stem Ø9, tip Ø6; central bore Ø4 through the petals",
        "slots": "three 1.6 mm slots; R0.8 semicircular blind bottoms stop 1 mm above guard",
        "handle_volume_mm3": float(body.manifold.volume()),
        "cap_volume_mm3": float(cap.manifold.volume()),
        "cap_diameters": {"smooth": 17.0, "over_ribs": 19.0, "nose": 8.0, "nose_hole": 3.5},
        "cap_wall_note": "about 1.2 mm above thread grooves; 2.2 mm under ribs; 2.25 mm nose",
        "assembly_interference_mm3": float(overlap),
        "thread": "round wire, right hand, Ø13 max, pitch 2 mm, 5 turns, hill 1.3 mm, groove about 0.85 mm",
        "thread_measured_max_diameter_mm": float(2 * measured_thread_max_r),
        "thread_top_runout": "1 mm tapered runout into the stem; no flat clipped end turn",
        "cap_fit": "internal thread not reduced; effective about Ø14.6/Ø12.5, 0.82 mm radial clearance",
        "cap_cone": "sharper than handle cone: R5.5 at thread exit to R2.5 at handle tip; handle tip R3.0",
        "cap_cone_tip_radius_mm": float(cap_tip_inner_r),
        "handle_cone_tip_radius_mm": float(tip_top_max_r),
        "cap_cone_radial_interference_mm": float(measured_tip_interference),
        "collar_entry_clearance_mm": 0.20,
        "print": "two separate solids, upright on Z=0, PETG; no slicer profile",
    }
    return report


def render_preview() -> None:
    """Small isometric presentation; matplotlib is an optional build dependency."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    assembly = {o.name: o for o in build_objects(maker.ASSEMBLY)}
    fig = plt.figure(figsize=(13, 8), facecolor="white")
    views = [
        (121, "Собранный вид", ["ручка", "колпачок_сборка"]),
        (122, "Раскладка: рукоятка и колпачок на столе", list(NAMES)),
    ]
    objects = dict(assembly)
    objects.update({o.name: o for o in build_objects(maker.PRINT_PLATE)})
    for subplot, title, names in views:
        ax = fig.add_subplot(subplot, projection="3d")
        for name in names:
            mesh = objects[name].manifold.to_mesh()
            vertices = mesh.vert_properties[:, :3]
            faces = mesh.tri_verts
            # Decimation only affects this preview, never exported geometry.
            stride = max(1, len(faces) // 30000)
            triangles = vertices[faces[::stride]]
            color = "#c8a86a" if "ручка" in name else "#668597"
            collection = Poly3DCollection(triangles, facecolor=color,
                                          edgecolor="none", alpha=1.0)
            ax.add_collection3d(collection)
        all_vertices = [objects[n].manifold.to_mesh().vert_properties[:, :3] for n in names]
        import numpy as np
        points = np.vstack(all_vertices)
        lo, hi = points.min(axis=0), points.max(axis=0)
        center = (lo + hi) / 2
        radius = max(hi - lo) * 0.56
        ax.set_xlim(center[0] - radius, center[0] + radius)
        ax.set_ylim(center[1] - radius, center[1] + radius)
        ax.set_zlim(center[2] - radius, center[2] + radius)
        ax.set_box_aspect((1, 1, 1.25))
        ax.view_init(elev=20, azim=-58)
        ax.set_axis_off()
        ax.set_title(title, fontsize=12)
    fig.suptitle("Цанговая рукоятка · 94 мм · PETG · предварительная посадка", fontsize=15)
    fig.tight_layout()
    fig.savefig(PREVIEW, dpi=150, bbox_inches="tight")
    plt.close(fig)


def check_3mf(data: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if archive.testzip() is not None:
            raise ValueError("Corrupt 3MF archive")
        model = ET.fromstring(archive.read("3D/3dmodel.model"))
    if model.get("unit") != "millimeter":
        raise ValueError("3MF units are not millimeters")
    ns = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
    build = model.find(f"{ns}build")
    if build is None or len(list(build)) != 2:
        raise ValueError("3MF must contain exactly two independent build items")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate without writing outputs")
    parser.add_argument("--no-preview", action="store_true", help="skip optional PNG render")
    args = parser.parse_args()
    verify_sources()
    report = validate()
    objects = build_objects(maker.PRINT_PLATE)
    data = make_3mf(objects, NAMES, "COLLET HANDLE - PETG PROTOTYPE", DESCRIPTION)
    check_3mf(data)
    if args.check:
        if not PRINT_3MF.is_file() or PRINT_3MF.read_bytes() != data:
            raise ValueError("3MF is missing or stale")
        print("Up to date:", PRINT_3MF)
    else:
        PRINT_3MF.write_bytes(data)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Wrote", PRINT_3MF, len(data), "bytes")
        print("Wrote", REPORT)
        if not args.no_preview:
            render_preview()
            print("Wrote", PREVIEW)
    print("SHA-256", hashlib.sha256(data).hexdigest())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())