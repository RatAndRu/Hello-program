"""Export temporary, monochrome diagnostic meshes for the slider layout.

NOT print-ready: real parts and fit are unknown. Body and four colour inserts
are fused only to check occupancy in a generic single-extruder slicer. The
export directory is required explicitly; this tool never creates printer code.
"""
from __future__ import annotations

import argparse
from copy import copy
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forma.geometry import export_stl  # noqa: E402
from forma.run import build  # noqa: E402
from make_clover_led_slider_print_layout import LAYOUT, SCENE, layout_content  # noqa: E402

PARTS = {
    "body": "на_столе_корпус_клевера",
    "lid": "на_столе_крышка",
    "fork": "на_столе_вилка",
    "handle": "на_столе_ручка",
}
LEAVES = tuple(f"на_столе_лист_{d}" for d in ("верх", "право", "низ", "лево"))


def probe_meshes():
    layout = layout_content(SCENE.read_text(encoding="utf-8"))
    if LAYOUT.read_text(encoding="utf-8") != layout:
        raise ValueError("Orientation layout is out of date; regenerate it first")
    result = build(layout, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    objects = {item.name: item for item in result.visible_solids()}
    expected = set(PARTS.values()) | set(LEAVES)
    if objects.keys() != expected:
        raise ValueError(f"Unexpected visible objects: {objects.keys() ^ expected}")
    body = copy(objects[PARTS["body"]])
    for name in LEAVES:
        body.manifold += objects[name].manifold
    # Exact shared boundaries can leave zero-volume shells after union. Never
    # discard positive-volume components when making the occupancy-only mesh.
    components = body.manifold.decompose()
    main = max(components, key=lambda part: part.volume())
    discarded = sum(abs(part.volume()) for part in components if part is not main)
    if discarded > 1e-6:
        raise ValueError(f"Unexpected disconnected material: {discarded} mm³")
    body.manifold = main
    return {"body": body, **{key: objects[name] for key, name in PARTS.items() if key != "body"}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="directory for temporary diagnostic meshes")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "NOT_FOR_PRINTING.txt").write_text(
        "DIAGNOSTIC GEOMETRY ONLY. NOT FOR PRINTING OR USE.\n"
        "Body and face inserts are fused into one monochrome mesh.\n"
        "Hardware, dimensions, assembly, fit and safety remain unverified.\n", encoding="utf-8")
    for name, obj in probe_meshes().items():
        path = args.output / f"slider_{name}_probe.stl"
        path.write_bytes(export_stl([obj]))
        print(f"Wrote {path}: {obj.manifold.volume():.3f} mm³")


if __name__ == "__main__":
    main()
