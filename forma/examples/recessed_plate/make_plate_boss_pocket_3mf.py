#!/usr/bin/env python3
"""Add a 3 mm deep pocket inside the 207 x 82 mm raised boss.

Starting from the no-recess variant, the flat base remains 5 mm thick and
the boss top remains at Z=8.  An 8 mm wide inner rim is left around the
boss perimeter, so the pocket is 191 x 66 mm and its floor is exactly at
Z=5 (3 mm below the boss top).  All outer dimensions are unchanged.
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
from make_plate_3mf import BOSS_Z, RIM_Z, mesh_checks, prism  # noqa: E402
from make_plate_no_recess_3mf import build_no_recess  # noqa: E402

OUT = HERE / "plate_226x106_boss_pocket.3mf"
REPORT = HERE / "plate_226x106_boss_pocket_3mf_checks.json"
BOSS_LENGTH = 207.0
BOSS_WIDTH = 82.0
INNER_RIM = 8.0
POCKET_DEPTH = 3.0
POCKET_LENGTH = BOSS_LENGTH - 2 * INNER_RIM
POCKET_WIDTH = BOSS_WIDTH - 2 * INNER_RIM
POCKET_FLOOR_Z = BOSS_Z - POCKET_DEPTH


def build_boss_pocket() -> mf.Manifold:
    body = build_no_recess()
    pocket_profile = [
        (-POCKET_LENGTH / 2, -POCKET_WIDTH / 2),
        (POCKET_LENGTH / 2, -POCKET_WIDTH / 2),
        (POCKET_LENGTH / 2, POCKET_WIDTH / 2),
        (-POCKET_LENGTH / 2, POCKET_WIDTH / 2),
    ]
    # Open the pocket from above; its floor is exactly at Z=5.
    body = body - prism(pocket_profile, POCKET_FLOOR_Z, BOSS_Z + 1.0)
    body = body.simplify()
    status = body.status()
    if status != mf.Error.NoError:
        raise RuntimeError(f"Manifold build failed: {status.name}")
    if body.is_empty() or body.volume() <= 0:
        raise RuntimeError("Manifold build produced an empty solid")
    return body


def main() -> int:
    solid = build_boss_pocket()
    verts, faces = manifold_mesh(solid)
    print(f"Built boss-pocket solid: {len(verts)} vertices, {len(faces)} triangles, "
          f"volume {solid.volume():.3f} mm^3")
    obj = SimpleNamespace(
        manifold=solid,
        name="Пластина с углублением 191x66 в выступе — PL-226-106-01",
        color="#C7D6E0",
        paint=None,
        brush=None,
    )
    OUT.write_bytes(export_3mf([obj]))
    checks = mesh_checks(OUT)
    checks.update({
        "variant": "no_recess_with_boss_pocket",
        "flat_base_thickness_mm": RIM_Z,
        "boss_size_mm": [BOSS_LENGTH, BOSS_WIDTH],
        "inner_rim_width_mm": INNER_RIM,
        "pocket_size_mm": [POCKET_LENGTH, POCKET_WIDTH],
        "pocket_depth_mm": POCKET_DEPTH,
        "pocket_floor_above_bottom_mm": POCKET_FLOOR_Z,
        "boss_top_above_bottom_mm": BOSS_Z,
        "expected_removed_volume_mm3": POCKET_LENGTH * POCKET_WIDTH * POCKET_DEPTH,
    })
    REPORT.write_text(json.dumps(checks, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    print(f"Wrote {OUT}")
    return 0 if checks["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
