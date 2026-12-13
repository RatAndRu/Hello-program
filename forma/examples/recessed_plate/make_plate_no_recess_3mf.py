#!/usr/bin/env python3
"""3MF variant of PL-226-106-01 with the recess removed completely.

The former 3 mm recess floor is raised to the 5 mm top level of the rim.
Thus the base is flat and 5 mm thick; the outside contour, R6 corners,
1 x 45 degree top chamfer and the centred 207 x 82 mm boss are unchanged.
The boss top remains 8 mm above the bottom datum.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import manifold3d as mf

HERE = Path(__file__).resolve().parent
FORMA_ROOT = HERE.parents[1]
for path in (str(HERE), str(FORMA_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from forma.geometry import export_3mf, manifold_mesh  # noqa: E402
from make_plate_3mf import (  # noqa: E402
    BOSS_LENGTH, BOSS_WIDTH, BOSS_Z, CHAMFER, LENGTH, OUTER_R, RIM_Z, WIDTH,
    loft_solid, mesh_checks, prism, rounded_rect,
)

OUT = HERE / "plate_226x106_no_recess.3mf"
REPORT = HERE / "plate_226x106_no_recess_3mf_checks.json"


def build_no_recess() -> mf.Manifold:
    outer = rounded_rect(LENGTH, WIDTH, OUTER_R)
    chamfer_top = rounded_rect(LENGTH - 2 * CHAMFER, WIDTH - 2 * CHAMFER,
                               OUTER_R - CHAMFER)
    boss_profile = [
        (-BOSS_LENGTH / 2, -BOSS_WIDTH / 2),
        (BOSS_LENGTH / 2, -BOSS_WIDTH / 2),
        (BOSS_LENGTH / 2, BOSS_WIDTH / 2),
        (-BOSS_LENGTH / 2, BOSS_WIDTH / 2),
    ]

    # Solid flat base: bottom Z=0, top Z=5, with the original outer chamfer.
    body = prism(outer, 0.0, RIM_Z - CHAMFER)
    body = body + loft_solid([outer, chamfer_top], [RIM_Z - CHAMFER, RIM_Z],
                             what="наружная фаска")
    # The boss starts at the new flat top; 0.01 mm is internal union overlap.
    body = body + prism(boss_profile, RIM_Z - 0.01, BOSS_Z)
    body = body.simplify()
    status = body.status()
    if status != mf.Error.NoError:
        raise RuntimeError(f"Manifold build failed: {status.name}")
    if body.is_empty() or body.volume() <= 0:
        raise RuntimeError("Manifold build produced an empty solid")
    return body


def main() -> int:
    solid = build_no_recess()
    verts, faces = manifold_mesh(solid)
    print(f"Built no-recess solid: {len(verts)} vertices, {len(faces)} triangles, "
          f"volume {solid.volume():.3f} mm^3")
    obj = SimpleNamespace(
        manifold=solid,
        name="Пластина 226x106x8 мм без углубления — PL-226-106-01",
        color="#C7D6E0",
        paint=None,
        brush=None,
    )
    OUT.write_bytes(export_3mf([obj]))
    checks = mesh_checks(OUT)
    checks.update({
        "variant": "without_recess",
        "recess_removed": True,
        "flat_base_thickness_mm": RIM_Z,
        "boss_size_mm": [BOSS_LENGTH, BOSS_WIDTH],
        "boss_top_above_bottom_mm": BOSS_Z,
        "boss_height_above_flat_base_mm": BOSS_Z - RIM_Z,
    })
    REPORT.write_text(json.dumps(checks, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    print(f"Wrote {OUT}")
    return 0 if checks["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
