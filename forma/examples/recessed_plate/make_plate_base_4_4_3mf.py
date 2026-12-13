#!/usr/bin/env python3
"""PL-226-106-01 variant with a 4.4 mm base instead of 5 mm.

All explicitly established elevations and features are preserved: the boss
top stays at Z=8, the 191 x 66 mm pocket stays 3 mm deep with its floor at
Z=5, the inner rim stays 8 mm wide, and the outer R6 / 1 x 45 degree chamfer
is unchanged.  The flat base outside the boss is now 4.4 mm thick.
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

from forma.geometry import export_3mf, loft_solid, manifold_mesh  # noqa: E402
from make_plate_3mf import (  # noqa: E402
    BOSS_Z, CHAMFER, LENGTH, OUTER_R, WIDTH, mesh_checks, prism, rounded_rect,
)

OUT = HERE / "plate_226x106_base_4_4_boss_pocket.3mf"
REPORT = HERE / "plate_226x106_base_4_4_boss_pocket_3mf_checks.json"
BASE_THICKNESS = 4.4
BOSS_LENGTH = 207.0
BOSS_WIDTH = 82.0
INNER_RIM = 8.0
POCKET_LENGTH = BOSS_LENGTH - 2 * INNER_RIM
POCKET_WIDTH = BOSS_WIDTH - 2 * INNER_RIM
POCKET_DEPTH = 3.0
POCKET_FLOOR_Z = BOSS_Z - POCKET_DEPTH


def build_base_4_4() -> mf.Manifold:
    outer = rounded_rect(LENGTH, WIDTH, OUTER_R)
    chamfer_top = rounded_rect(LENGTH - 2 * CHAMFER, WIDTH - 2 * CHAMFER,
                               OUTER_R - CHAMFER)
    boss_profile = [
        (-BOSS_LENGTH / 2, -BOSS_WIDTH / 2),
        (BOSS_LENGTH / 2, -BOSS_WIDTH / 2),
        (BOSS_LENGTH / 2, BOSS_WIDTH / 2),
        (-BOSS_LENGTH / 2, BOSS_WIDTH / 2),
    ]
    pocket_profile = [
        (-POCKET_LENGTH / 2, -POCKET_WIDTH / 2),
        (POCKET_LENGTH / 2, -POCKET_WIDTH / 2),
        (POCKET_LENGTH / 2, POCKET_WIDTH / 2),
        (-POCKET_LENGTH / 2, POCKET_WIDTH / 2),
    ]

    body = prism(outer, 0.0, BASE_THICKNESS - CHAMFER)
    body = body + loft_solid(
        [outer, chamfer_top],
        [BASE_THICKNESS - CHAMFER, BASE_THICKNESS],
        what="наружная фаска",
    )
    # Keep the established pocket floor and boss top at their original levels.
    body = body + prism(boss_profile, BASE_THICKNESS - 0.01, BOSS_Z)
    body = body - prism(pocket_profile, POCKET_FLOOR_Z, BOSS_Z + 1.0)
    body = body.simplify()
    status = body.status()
    if status != mf.Error.NoError:
        raise RuntimeError(f"Manifold build failed: {status.name}")
    if body.is_empty() or body.volume() <= 0:
        raise RuntimeError("Manifold build produced an empty solid")
    return body


def main() -> int:
    solid = build_base_4_4()
    verts, faces = manifold_mesh(solid)
    print(f"Built 4.4 mm-base solid: {len(verts)} vertices, {len(faces)} triangles, "
          f"volume {solid.volume():.3f} mm^3")
    obj = SimpleNamespace(
        manifold=solid,
        name="Пластина с основанием 4,4 мм и карманом 191x66 — PL-226-106-01",
        color="#C7D6E0",
        paint=None,
        brush=None,
    )
    OUT.write_bytes(export_3mf([obj]))
    checks = mesh_checks(OUT)
    checks.update({
        "variant": "base_4_4_with_boss_pocket",
        "base_thickness_mm": BASE_THICKNESS,
        "base_thickness_before_mm": 5.0,
        "boss_size_mm": [BOSS_LENGTH, BOSS_WIDTH],
        "inner_rim_width_mm": INNER_RIM,
        "pocket_size_mm": [POCKET_LENGTH, POCKET_WIDTH],
        "pocket_depth_mm": POCKET_DEPTH,
        "pocket_floor_above_bottom_mm": POCKET_FLOOR_Z,
        "pocket_floor_above_base_top_mm": POCKET_FLOOR_Z - BASE_THICKNESS,
        "boss_top_above_bottom_mm": BOSS_Z,
        "boss_height_above_base_mm": BOSS_Z - BASE_THICKNESS,
    })
    REPORT.write_text(json.dumps(checks, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    print(f"Wrote {OUT}")
    return 0 if checks["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
