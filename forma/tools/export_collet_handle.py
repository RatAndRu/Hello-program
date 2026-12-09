#!/usr/bin/env python3
"""Validate and export the two upright PETG collet-handle parts as one 3MF."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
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
    "94 mm body; 26 mm cap; three 2 mm slots; right-hand custom thread pitch 2 mm "
    "with 0.20 mm radial assembly clearance. Cap uses priority 3/5 mm walls, so "
    "its smooth/knurled diameters are 20.4/24.4 mm instead of measured 17/19 mm; "
    "measured external diameters cannot contain the required thread with those walls. "
    "Cone tip Ø11 outside and Ø5 inside, preserving 3 mm wall. "
    "Only an approximately 0.66 mm^3 modeled cone-tip interference is intentional; "
    "thread fit, elastic clamping, supports, strength and actual retention are unverified. "
    "1/4-inch 6.35 mm bits do not fit the Ø5 mm nose. No G-code or printer profile."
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
    if not close(cb[5] - cb[2], 26.0) or not close(cb[3] - cb[0], 24.4, 0.03):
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

    overlap = mf.Manifold.batch_boolean(
        [body.manifold, cap.manifold], mf.OpType.Intersect).volume()
    # Intended only at the final cone ring: this is not an interference-free fit.
    if not 0.0 < overlap < 2.0:
        raise ValueError(f"Unexpected assembly interference volume: {overlap:.3f} mm^3")

    # Independent section measurements of the actual built mesh.
    mesh = body.manifold.to_mesh()
    vertices = mesh.vert_properties[:, :3]
    grip = vertices[(vertices[:, 2] >= 23.9) & (vertices[:, 2] <= 32.1)]
    if not grip.size:
        raise ValueError("No grip vertices in central section")
    max_x = max(abs(grip[:, 0].min()), abs(grip[:, 0].max()))
    max_y = max(abs(grip[:, 1].min()), abs(grip[:, 1].max()))
    if not close(2 * max_x, 18.0, 0.1) or not close(2 * max_y, 15.0, 0.1):
        raise ValueError(f"Grip oval is not 18 x 15: {2*max_x} x {2*max_y}")

    report = {
        "units": "mm",
        "status": "unprinted prototype; fit/function unverified",
        "overall_handle_length": float(bb[5] - bb[2]),
        "handle_bbox": [float(v) for v in bb],
        "cap_bbox": [float(v) for v in cb],
        "grip_central_section": [float(2 * max_x), float(2 * max_y)],
        "handle_volume_mm3": float(body.manifold.volume()),
        "cap_volume_mm3": float(cap.manifold.volume()),
        "assembly_interference_mm3": float(overlap),
        "thread": "custom right hand, pitch 2 mm, 5 turns, radial gap 0.20 mm",
        "cap_priority": "3 mm smooth wall and 5 mm under ribs; OD 20.4/24.4 mm",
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