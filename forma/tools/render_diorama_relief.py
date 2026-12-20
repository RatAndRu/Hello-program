#!/usr/bin/env python3
"""Render the sand diorama in a reference-matched frame.

The regular Forma renderer frames the complete 3D bounding box.  A relief is
better checked in the same 1376x768 frame as the approved drawing, so this
helper keeps the standard renderer but centres the camera on the panel and
crops exactly the 240 x 133.95 mm picture area.  No reference pixels are
composited into the output.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forma.run import build  # noqa: E402
from forma.render import _prepare, _render_view, _to_bytes  # noqa: E402
from forma.geometry import write_png  # noqa: E402

PANEL_W = 240.0
PANEL_H = PANEL_W * 768.0 / 1376.0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--size", type=int, default=1440)
    parser.add_argument("--ss", type=int, default=2)
    parser.add_argument("--view", default="top")
    parser.add_argument("--lift", type=float, default=0.5,
                        help="highlight recovery for the pale sand rendering")
    parser.add_argument("--zoom", type=float, default=1.0,
                        help="multiply the geometric framing zoom")
    args = parser.parse_args()

    result = build(args.script.read_text(encoding="utf-8"),
                   base_dir=args.script.parent, analyze_model=False)
    if not result.ok:
        raise SystemExit(result.error)
    solids = result.visible_solids()
    meshes = _prepare(solids)
    allv = np.concatenate([m["verts"] for m in meshes], axis=0)
    lo, hi = allv.min(axis=0), allv.max(axis=0)
    bbox = [float(lo[0]), float(lo[1]), float(lo[2]),
            float(hi[0]), float(hi[1]), float(hi[2])]
    center = np.array([0.0, 0.0, (lo[2] + hi[2]) / 2], dtype=np.float64)
    radius = PANEL_W / 2.0
    size = args.size
    img, _cam = _render_view(meshes, center, radius, args.view, size, args.ss,
                             bbox, grid=False, shadow=False)
    arr = _to_bytes(img)
    scale = size * 0.46 / radius * args.zoom
    panel_w = PANEL_W * scale
    panel_h = PANEL_H * scale
    cx = cy = size / 2
    x0 = max(0, int(round(cx - panel_w / 2)))
    x1 = min(size, int(round(cx + panel_w / 2)))
    y0 = max(0, int(round(cy - panel_h / 2)))
    y1 = min(size, int(round(cy + panel_h / 2)))
    crop = arr[y0:y1, x0:x1]
    # Reference-sized proof image.  The unscaled crop is also retained.
    write_png(str(args.out.with_name(args.out.stem + "_crop.png")), crop)
    try:
        import cv2
        rgb = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR)
        resized = cv2.resize(rgb, (1376, 768), interpolation=cv2.INTER_LANCZOS4)
        if args.lift:
            graded = resized.astype(np.float32) / 255.0
            over = np.maximum(graded - 0.45, 0.0)
            graded = np.clip(graded + args.lift * over * over, 0, 1)
            resized = np.round(graded * 255).astype(np.uint8)
        cv2.imwrite(str(args.out), resized)
    except Exception:
        write_png(str(args.out), crop)
    print(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())