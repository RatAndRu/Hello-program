#!/usr/bin/env python3
"""Build the printable single-body 3MF for plate PL-226-106-01.

Dimensions are millimetres.  The model follows the drawing assumptions:
outer vertical corners R6, top outer chamfer 1 x 45 degrees, 4 mm rim,
10/6 mm recess offsets, 3 mm recess floor, and a centred 207 x 82 mm boss
whose top is 8 mm above the bottom datum.  No slicer-specific settings are
stored in the 3MF.
"""
from __future__ import annotations

import json
import math
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import manifold3d as mf

HERE = Path(__file__).resolve().parent
FORMA_ROOT = HERE.parents[1]
if str(FORMA_ROOT) not in sys.path:
    sys.path.insert(0, str(FORMA_ROOT))

from forma.geometry import export_3mf, loft_solid, manifold_mesh  # noqa: E402

OUT = HERE / "plate_226x106.3mf"
REPORT = HERE / "plate_226x106_3mf_checks.json"

LENGTH = 226.0
WIDTH = 106.0
BASE_Z = 3.0
RIM_Z = 5.0
BOSS_Z = 8.0
OUTER_R = 6.0
CHAMFER = 1.0
RIM = 4.0
BOSS_LENGTH = 207.0
BOSS_WIDTH = 82.0
ARC_STEPS = 48


def rounded_rect(length: float, width: float, radius: float,
                 steps: int = ARC_STEPS) -> np.ndarray:
    """CCW rounded rectangle centred at the origin, with matching vertices."""
    hx, hy = length / 2.0, width / 2.0
    r = radius
    corners = (
        (hx - r, hy - r, 0.0),
        (-hx + r, hy - r, 90.0),
        (-hx + r, -hy + r, 180.0),
        (hx - r, -hy + r, 270.0),
    )
    points: list[tuple[float, float]] = []
    for cx, cy, start in corners:
        for i in range(steps + 1):
            angle = math.radians(start + 90.0 * i / steps)
            points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return np.asarray(points, dtype=np.float64)


def prism(points: np.ndarray, z0: float, z1: float) -> mf.Manifold:
    return mf.Manifold.extrude(mf.CrossSection(points), z1 - z0).translate((0, 0, z0))


def build() -> mf.Manifold:
    outer = rounded_rect(LENGTH, WIDTH, OUTER_R)
    # A true 1 mm inward offset at the top: R6 -> R5 and 226 x 106 -> 224 x 104.
    chamfer_top = rounded_rect(LENGTH - 2 * CHAMFER, WIDTH - 2 * CHAMFER,
                               OUTER_R - CHAMFER)
    # The inner vertical rim wall is 4 mm from the nominal outside contour.
    inner = rounded_rect(LENGTH - 2 * RIM, WIDTH - 2 * RIM, OUTER_R - RIM)
    boss_profile = np.asarray([
        (-BOSS_LENGTH / 2, -BOSS_WIDTH / 2),
        (BOSS_LENGTH / 2, -BOSS_WIDTH / 2),
        (BOSS_LENGTH / 2, BOSS_WIDTH / 2),
        (-BOSS_LENGTH / 2, BOSS_WIDTH / 2),
    ], dtype=np.float64)

    body = prism(outer, 0.0, RIM_Z - CHAMFER)
    body = body + loft_solid([outer, chamfer_top], [RIM_Z - CHAMFER, RIM_Z],
                             what="наружная фаска")
    # Pocket bottom is exactly Z=3; its Boolean cutter extends above the rim.
    body = body - prism(inner, BASE_Z, BOSS_Z + 1.0)
    # A 0.01 mm overlap makes the union unambiguous without changing the exterior.
    body = body + prism(boss_profile, BASE_Z - 0.01, BOSS_Z)
    body = body.simplify()
    status = body.status()
    if status != mf.Error.NoError:
        raise RuntimeError(f"Manifold build failed: {status.name}")
    if body.is_empty() or body.volume() <= 0:
        raise RuntimeError("Manifold build produced an empty solid")
    return body


def mesh_checks(path: Path) -> dict:
    import networkx  # noqa: F401  (required by trimesh scene graph)
    import trimesh

    with zipfile.ZipFile(path) as archive:
        crc_ok = archive.testzip() is None
        models = [name for name in archive.namelist() if name.endswith(".model")]
        if len(models) != 1:
            raise RuntimeError(f"Expected one .model part, found {models}")
        model_text = archive.read(models[0]).decode("utf-8")

    scene = trimesh.load(path, force="scene")
    meshes = list(scene.geometry.values())
    if len(meshes) != 1:
        raise RuntimeError(f"Expected one mesh, re-import found {len(meshes)}")
    mesh = meshes[0]
    bounds = np.asarray(scene.bounds, dtype=float)
    size = bounds[1] - bounds[0]
    expected = np.asarray([LENGTH, WIDTH, BOSS_Z])
    z_values = sorted(round(float(z), 5) for z in np.unique(np.round(mesh.vertices[:, 2], 5)))
    checks = {
        "zip_crc_ok": crc_ok,
        "unit_millimeter": 'unit="millimeter"' in model_text,
        "mesh_count": len(meshes),
        "watertight": bool(mesh.is_watertight),
        "is_volume": bool(mesh.is_volume),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "bounds_mm": bounds.tolist(),
        "size_mm": size.tolist(),
        "size_matches_226_106_8": bool(np.allclose(size, expected, atol=1e-5)),
        "volume_mm3": float(mesh.volume),
        "surface_area_mm2": float(mesh.area),
        "triangles": int(len(mesh.faces)),
        "vertices": int(len(mesh.vertices)),
        "connected_components": int(mesh.body_count),
        "z_levels_mm": z_values,
        "file_bytes": path.stat().st_size,
    }
    checks["pass"] = bool(
        crc_ok and checks["unit_millimeter"] and len(meshes) == 1
        and mesh.is_watertight and mesh.is_volume and mesh.is_winding_consistent
        and mesh.body_count == 1 and np.allclose(size, expected, atol=1e-5)
    )
    return checks


def main() -> int:
    solid = build()
    verts, faces = manifold_mesh(solid)
    print(f"Built solid: {len(verts)} vertices, {len(faces)} triangles, "
          f"volume {solid.volume():.3f} mm^3")
    obj = SimpleNamespace(
        manifold=solid,
        name="Пластина 226x106x8 мм — PL-226-106-01",
        color="#C7D6E0",
        paint=None,
        brush=None,
    )
    OUT.write_bytes(export_3mf([obj]))
    checks = mesh_checks(OUT)
    REPORT.write_text(json.dumps(checks, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    print(f"Wrote {OUT}")
    return 0 if checks["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
