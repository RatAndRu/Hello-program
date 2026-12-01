"""Collect V9 virtual Cura probes, binding their results to the exported meshes.

Run the exporter with --probe, then the generic WASM slicer on each temporary
STL using the standard profile. This report is NOT a physical print, a printer
profile, a structural analysis, or electrical validation. Raw STL byte order
may vary, so a winding-preserving facet hash binds each probe to its source.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.geometry import export_stl  # noqa: E402
from export_clover_led_threaded_prototype import build_objects  # noqa: E402
import make_clover_led_v9_cleaned as maker  # noqa: E402
import export_clover_led_v9_cleaned as exp  # noqa: E402

LABELS = ("body", "button_body", "heart", "spring_v8", "spring_v7_control", "slider", "led_body", "holder_body")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def oriented_facet_sha256(stl: bytes) -> str:
    """Hash float32 triangles preserving winding, but not order or normals."""
    if len(stl) < 84:
        raise ValueError("Short binary STL")
    count = struct.unpack_from("<I", stl, 80)[0]
    dtype = [("normal", "<f4", (3,)), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")]
    if len(stl) != 84 + 50 * count:
        raise ValueError("Bad binary STL triangle count")
    vertices = np.frombuffer(stl, offset=84, dtype=dtype)["vertices"].copy()
    if not np.isfinite(vertices).all():
        raise ValueError("Non-finite STL vertices")
    vertices[vertices == 0] = 0  # unify negative and positive zero
    first = np.lexsort((vertices[:, :, 2], vertices[:, :, 1], vertices[:, :, 0]), axis=1)[:, 0]
    cyclic = (first[:, None] + np.array([0, 1, 2])) % 3
    vertices = np.take_along_axis(vertices, cyclic[:, :, None], axis=1).reshape(-1, 9)
    order = np.lexsort(tuple(vertices[:, i] for i in range(8, -1, -1)))
    return sha(np.ascontiguousarray(vertices[order], dtype="<f4").tobytes())


def collect(probe_dir: Path, slice_dir: Path) -> dict:
    exp.verify_sources()
    scenes = {}
    for label in LABELS:
        path, _ = exp.PROBE_OBJECTS[label]
        if path not in scenes:
            scenes[path] = {obj.name: obj for obj in build_objects(path.read_text(encoding="utf-8"))}
    report = {
        "diagnostic_only": "Generic Cura WASM virtual slices; no G-code retained. Not a physical print, "
                           "printer profile, force/fatigue test, wiring plan or proof of safety.",
        "notes": "Counts in ROI windows are segment intersections only, not deposited width or connectivity. "
                 "The winding-preserving float32 triangle hash ignores facet order; raw STL hashes are for "
                 "the specific slice inputs and can vary with ordering. Estimates include generic supports.",
        "source_v8_sha256": maker.SOURCE_SHA256,
        "assembly_sha256": sha(maker.ASSEMBLY.read_bytes()),
        "plates_sha256": {path.name: sha(path.read_bytes()) for _, path, _, _ in exp.LAYOUTS},
        "probes": {},
    }
    common = None
    for label in LABELS:
        mesh_path = probe_dir / f"clover45_v9_{label}_probe.stl"
        result_path = slice_dir / f"{label}.json"
        data = json.loads(result_path.read_text(encoding="utf-8"))
        mesh = mesh_path.read_bytes()
        if data["source_mesh_sha256"] != sha(mesh):
            raise ValueError(f"{label}: diagnostic JSON does not match the actual sliced STL")
        if data["profile"] != "standard":
            raise ValueError(f"{label}: expected standard profile")
        scene_path, name = exp.PROBE_OBJECTS[label]
        current = oriented_facet_sha256(export_stl([scenes[scene_path][name]]))
        diagnostic = oriented_facet_sha256(mesh)
        if diagnostic != current:
            raise ValueError(f"{label}: sliced mesh differs from the current Forma source")
        settings = {key: data[key] for key in ("engine", "definitions", "profile", "settings")}
        if common is None:
            common = settings
        elif common != settings:
            raise ValueError(f"{label}: incompatible engine or slicer settings")
        for key in settings:
            data.pop(key)
        data["oriented_facet_sha256"] = diagnostic
        data["source_scene"] = scene_path.name
        data["source_object"] = name
        report["probes"][label] = data
    report.update(common or {})
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--probes", type=Path, required=True, help="diagnostic STL directory")
    ap.add_argument("--slices", type=Path, required=True, help="diagnostic Cura JSON directory")
    ap.add_argument("--output", type=Path, required=True, help="output report JSON")
    args = ap.parse_args()
    report = collect(args.probes, args.slices)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}: {len(report['probes'])} verified virtual slices")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
