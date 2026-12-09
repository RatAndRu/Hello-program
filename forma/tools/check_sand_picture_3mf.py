#!/usr/bin/env python3
"""Re-import the two exported sand-picture 3MF files with trimesh.

Requires trimesh plus its 3MF dependencies (networkx and lxml).  This is an
interchange check, not a slicer or printability certification.
"""
from __future__ import annotations

import hashlib
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "examples" / "sand_art_turner"
EXPECTED = {
    "sand_picture_print_plate.3mf": 53,
    "sand_picture_assembly.3mf": 51,
}


def main() -> int:
    try:
        import trimesh
    except ImportError as exc:
        raise SystemExit("Install trimesh, networkx and lxml to run this check") from exc

    files = {}
    for name, expected_count in EXPECTED.items():
        path = OUT / name
        data = path.read_bytes()
        with zipfile.ZipFile(path) as archive:
            crc_ok = archive.testzip() is None
            models = [n for n in archive.namelist() if n.endswith(".model")]
            root = ET.fromstring(archive.read(models[0]))
            unit = root.attrib.get("unit")
        scene = trimesh.load(path, force="scene")
        geometries = scene.geometry
        bad = [n for n, mesh in geometries.items()
               if not mesh.is_watertight or not mesh.is_volume]
        files[name] = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "zip_crc_ok": crc_ok,
            "unit": unit,
            "expected_mesh_count": expected_count,
            "mesh_count": len(geometries),
            "watertight_mesh_count": sum(m.is_watertight
                                          for m in geometries.values()),
            "non_watertight_or_non_volume": bad,
            "bounds_mm": [[round(float(v), 5) for v in row]
                          for row in scene.bounds],
        }
        files[name]["pass"] = (
            crc_ok and unit == "millimeter"
            and len(geometries) == expected_count and not bad
        )
    report = {
        "ok": all(item["pass"] for item in files.values()),
        "scope": "3MF archive, units and independent mesh re-import",
        "files": files,
    }
    target = OUT / "sand_picture_3mf_checks.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
