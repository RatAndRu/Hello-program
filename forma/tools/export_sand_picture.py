#!/usr/bin/env python3
"""Export the generated sand-picture assembly and printable layout as 3MF.

Run with the Forma environment after ``make_sand_picture.py``:
    /tmp/forma-venv/bin/python forma/tools/export_sand_picture.py

The assembly 3MF is a visual reference and contains conditional sand.  The
print-plate 3MF is the only printable export; it must be split into separate
printer beds in a slicer.  Neither file is G-code or a calibrated timer.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORMA = ROOT / "forma"
sys.path.insert(0, str(FORMA))

from forma.geometry import export_3mf  # noqa: E402
from forma.run import build  # noqa: E402

OUT = FORMA / "examples" / "sand_art_turner"
EXPORTS = {
    OUT / "sand_picture_assembly.3mf": (OUT / "sand_picture.forma", 51),
    OUT / "sand_picture_print_plate.3mf": (OUT / "sand_picture_print_plate.forma", 53),
}


def main() -> int:
    for destination, (source, expected_count) in EXPORTS.items():
        result = build(source.read_text(encoding="utf-8"), base_dir=source.parent,
                       analyze_model=False)
        if not result.ok:
            raise RuntimeError(f"{source.name}: {result.error}")
        solids = result.visible_solids()
        if len(solids) != expected_count:
            raise RuntimeError(
                f"{source.name}: expected {expected_count} solids, got {len(solids)}")
        destination.write_bytes(export_3mf(solids))
        print(f"Wrote {destination} ({destination.stat().st_size} bytes, "
              f"{len(solids)} solids)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
