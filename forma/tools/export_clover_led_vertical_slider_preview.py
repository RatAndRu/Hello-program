"""Export two coloured 3MF VISUALIZATION files from the concept scene.

They contain mock batteries, electronics and metallic hardware, and intentional
interferences. They are NOT printable layouts, printer projects or G-code.
The parametric .forma scene remains the source of truth.
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forma.geometry import export_3mf  # noqa: E402
from forma.run import build  # noqa: E402

SCENE = ROOT / "examples" / "clover_keychain_led_vertical_slider_concept.forma"
PREVIEWS = {
    "clover_vertical_ASSEMBLED_PREVIEW_NOT_FOR_PRINT.3mf": (0, "assembled"),
    "clover_vertical_EXPLODED_PREVIEW_NOT_FOR_PRINT.3mf": (14, "exploded"),
}


def preview_data(script: str, explode: float, label: str) -> bytes:
    result = build(script, overrides={"slider_pos": -0.6, "explode": explode}, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    source = io.BytesIO(export_3mf(result.visible_solids()))
    output = io.BytesIO()
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(output, "w") as new:
        for name in original.namelist():
            data = original.read(name)
            if name == "3D/3dmodel.model":
                title = (
                    f'<metadata name="Title">CONCEPT {label.upper()} - DO NOT PRINT</metadata>\n'
                    '<metadata name="Description">Visual mockup contains electronics, battery, '
                    'metal fasteners and deliberate overlaps. Not for print or use.</metadata>'
                ).encode("utf-8")
                data, count = re.subn(rb'<metadata name="Title">.*?</metadata>', title, data, count=1)
                if count != 1:
                    raise ValueError("3MF title metadata not found")
            # Fixed ZIP timestamps make a rerun reproducible for the same geometry
            # libraries; versions of those libraries can still alter mesh bytes.
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            new.writestr(info, data)
    return output.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "examples",
                        help="directory for the two visualization-only files")
    parser.add_argument("--check", action="store_true",
                        help="compare contents with files generated in the current geometry environment")
    args = parser.parse_args()
    script = SCENE.read_text(encoding="utf-8")
    if not args.check:
        args.output.mkdir(parents=True, exist_ok=True)
    ok = True
    for filename, (explode, label) in PREVIEWS.items():
        data = preview_data(script, explode, label)
        path = args.output / filename
        if args.check:
            matches = path.exists() and path.read_bytes() == data
            print(f"{'Up to date' if matches else 'Out of date'}: {path}")
            ok &= matches
        else:
            path.write_bytes(data)
            print(f"Wrote visualization only: {path} ({len(data)} bytes)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
