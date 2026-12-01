"""Approximate a Cura 5.11-style 0.03 mm vertex-weld sensitivity check.

This is a diagnostic of the untransformed binary STL triangle order, NOT the
Cura slicer or a repair. It approximates integer-micron rounding, hashing and
first-match welding from CuraEngine's Mesh::findIndexOfVertex. Engine builds,
transformations, rounding and triangle ordering may produce different results.
Incidence above two after welding means extra faces share an edge; it does not
by itself say what layers will be printed or whether the source is invalid.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np


RECORD = np.dtype([("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")])
MELD_MICRONS = 30


def trunc_div(value: int, divisor: int) -> int:
    """C++ integer division rounds towards zero, unlike Python's // for negatives."""
    return value // divisor if value >= 0 else -((-value) // divisor)


def diagnose(data: bytes) -> dict:
    if len(data) < 84:
        raise ValueError("Binary STL is too short")
    count = int.from_bytes(data[80:84], "little")
    if len(data) != 84 + count * RECORD.itemsize:
        raise ValueError("Binary STL triangle count does not match size")
    triangles = np.frombuffer(data, dtype=RECORD, offset=84)["vertices"]
    if not np.isfinite(triangles).all():
        raise ValueError("Non-finite STL vertex")
    # Approximate float-to-integer micron conversion. First-match selection is
    # intentionally order-dependent, just as in the studied Cura mesh code.
    grid = np.rint(triangles.astype(np.float64) * 1000).astype(np.int64)
    buckets: dict[int, list[int]] = defaultdict(list)
    vertices: list[tuple[int, int, int]] = []
    faces: list[tuple[int, int, int]] = []
    dropped = 0
    for tri in grid:
        ids = []
        for point in tri:
            x, y, z = (int(i) for i in point)
            hx, hy, hz = (trunc_div(v + MELD_MICRONS // 2, MELD_MICRONS) for v in (x, y, z))
            key = (hx ^ (hy << 10) ^ (hz << 20)) & 0xFFFFFFFF
            match = None
            for i in buckets[key]:
                a, b, c = vertices[i]
                if (x-a)**2 + (y-b)**2 + (z-c)**2 <= MELD_MICRONS**2:
                    match = i
                    break
            if match is None:
                match = len(vertices)
                vertices.append((x, y, z))
                buckets[key].append(match)
            ids.append(match)
        if len(set(ids)) != 3:
            dropped += 1
        else:
            faces.append((ids[0], ids[1], ids[2]))
    edges: Counter[tuple[int, int]] = Counter()
    for a, b, c in faces:
        for i, j in ((a, b), (b, c), (c, a)):
            edges[min(i, j), max(i, j)] += 1
    histogram = Counter(edges.values())
    multi = [(a, b) for (a, b), incidence in edges.items() if incidence > 2]
    bounds = None
    if multi:
        points = np.asarray([vertices[i] for edge in multi for i in edge], dtype=np.float64) / 1000
        bounds = [round(float(v), 3) for v in (*points.min(axis=0), *points.max(axis=0))]
    return {
        "diagnostic_only": "Approximate order-dependent Cura-style 0.03 mm weld; not slicing or repair.",
        "source_mesh_sha256": hashlib.sha256(data).hexdigest(),
        "weld_distance_mm": MELD_MICRONS / 1000,
        "triangles_before_weld": count,
        "triangles_dropped_after_weld": dropped,
        "edges_by_face_incidence": {str(k): v for k, v in sorted(histogram.items())},
        "edges_with_more_than_two_faces": len(multi),
        "over_shared_edge_bounds_mm": bounds,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stl", type=Path, help="untransformed binary diagnostic STL")
    args = parser.parse_args()
    print(json.dumps(diagnose(args.stl.read_bytes()), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
