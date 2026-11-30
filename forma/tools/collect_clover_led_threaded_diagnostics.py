"""Collect the six temporary Cura probes into a reproducible diagnostic report.

The input directory must contain the probe STLs produced by
export_clover_led_threaded_prototype.py --probe and the JSONs produced by
slice_clover_led_threaded_probe.mjs (see the accompanying guide for filenames).
The report is a virtual slicing diagnostic, not printer settings or G-code.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from make_clover_led_threaded_prototype import (ASSEMBLY, PLATE, SOURCE, assembly_content, plate_content)
from export_clover_led_threaded_prototype import build_objects, monochrome_probe_meshes
from forma.geometry import export_stl

# report key -> (per-probe JSON, input STL, required profile)
PROBES = {
    "body_04": ("body.json", "clover45_body_probe.stl", "standard"),
    "lid_04": ("lid.json", "clover45_lid_probe.stl", "standard"),
    "slider_04": ("slider.json", "clover45_slider_probe.stl", "standard"),
    "single_screw_04": ("screw_single.json", "clover45_experimental_screw_probe.stl", "standard"),
    "two_screws_02_support": ("screws_support.json", "clover45_experimental_screw_pair_probe.stl", "fine"),
    "two_screws_02_no_support": ("screws_no_support.json", "clover45_experimental_screw_pair_probe.stl", "fine_no_support"),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_stl_sha(data: bytes) -> str:
    """Triangle soup, rounded to 0.0001 mm and independent of ordering.

    Ignores per-triangle normals and corner winding. It identifies geometry
    for diagnostic comparison only, not manifoldness or mesh orientation.
    """
    dtype = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    if len(data) < 84:
        raise ValueError("Expected binary STL header")
    triangle_count = int.from_bytes(data[80:84], byteorder="little")
    if len(data) != 84 + triangle_count * dtype.itemsize:
        raise ValueError("Binary STL triangle count does not match payload")
    triangles = np.frombuffer(data, offset=84, dtype=dtype)["v"]
    if not np.isfinite(triangles).all():
        raise ValueError("STL contains non-finite coordinates")
    vertices = np.rint(triangles.astype("float64") * 10000).astype("<i8")
    order = np.lexsort((vertices[:, :, 2], vertices[:, :, 1], vertices[:, :, 0]), axis=1)
    vertices = vertices[np.arange(len(vertices))[:, None], order, :]
    flat = vertices.reshape(-1, 9)
    order = np.lexsort(tuple(flat[:, i] for i in reversed(range(9))))
    return sha(flat[order].tobytes())


def collect(directory: Path) -> dict:
    source = ASSEMBLY.read_text(encoding="utf-8")
    plate = PLATE.read_text(encoding="utf-8")
    if source != assembly_content(SOURCE.read_text(encoding="utf-8")) or plate != plate_content(source):
        raise ValueError("Generated Forma sources are out of date")
    layout = build_objects(plate, slider_pos=-0.6, explode=0)
    solids = monochrome_probe_meshes(layout)
    screws = [obj for obj in layout if "ЭКСПЕРИМЕНТ_винт" in obj.name]
    if len(screws) != 2:
        raise ValueError("Expected two experimental screws")
    expected = {f"clover45_{name}_probe.stl": canonical_stl_sha(export_stl([obj]))
                for name, obj in solids.items()}
    expected["clover45_experimental_screw_pair_probe.stl"] = canonical_stl_sha(export_stl(screws))
    report = {
        "diagnostic_only": "Generic independent Cura WASM slices, not a printer profile or G-code. "
                           "Single-colour body is fused for the probe; no multicolour purge. "
                           "Plastic threads and parts are not physically verified.",
        "notes": "Engine log time includes minimum-layer-time dwell. Categories can sum to less. "
                 "Counts/estimates may vary between identical Cura runs. Canonical triangle hashes "
                 "ignore triangle and vertex order after rounding to 0.0001 mm; raw STL byte order "
                 "can change across build sequences.",
        "assembly_source_sha256": sha(ASSEMBLY.read_bytes()),
        "plate_source_sha256": sha(PLATE.read_bytes()),
        "probes": {},
    }
    for key, (json_name, stl_name, profile) in PROBES.items():
        probe = json.loads((directory / json_name).read_text(encoding="utf-8"))
        mesh = (directory / stl_name).read_bytes()
        if probe.get("source_mesh_sha256") != sha(mesh):
            raise ValueError(f"{json_name}: the STL no longer matches the slice")
        if probe.get("profile") != profile:
            raise ValueError(f"{json_name}: expected {profile!r} profile")
        geometry_hash = canonical_stl_sha(mesh)
        if geometry_hash != expected[stl_name]:
            raise ValueError(f"{stl_name}: geometry no longer matches the current layout")
        probe["canonical_geometry_sha256_0_0001mm"] = geometry_hash
        report["probes"][key] = probe
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="directory with six probe JSONs and STLs")
    parser.add_argument("--output", type=Path, required=True, help="output report JSON")
    args = parser.parse_args()
    report = collect(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote diagnostic report {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
