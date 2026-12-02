"""Bind V10 virtual Cura slices to the actual printable meshes.

Run the exporter with --probe and slice with slice_clover_led_threaded_probe.
This does not demonstrate a successful print, structural strength or safety.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.geometry import export_stl  # noqa: E402
from export_clover_led_threaded_prototype import build_objects  # noqa: E402
from collect_clover_led_v9_cleaned_diagnostics import oriented_facet_sha256  # noqa: E402
import make_clover_led_v10_repaired as maker  # noqa: E402
import export_clover_led_v10_repaired as exp  # noqa: E402

LABELS = ("body", "button_body", "heart", "spring_v8", "spring_v7_control", "slider",
          "led_body", "holder_body", "screw", "thread_block_1", "thread_block_2", "thread_block_3")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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
        "notes": "ROI counts are segment intersections, not deposited width or connectivity. "
                 "Winding-preserving float32 triangle hashes ignore facet order; raw STL hashes bind "
                 "the exact inputs sliced here and can vary with ordering. Estimates include generic supports.",
        "source_v9_sha256": maker.SOURCE_SHA256,
        "assembly_sha256": sha(maker.ASSEMBLY.read_bytes()),
        "plates_sha256": {path.name: sha(path.read_bytes()) for _, path, _, _ in exp.LAYOUTS},
        "probes": {},
    }
    common = None
    for label in LABELS:
        mesh = (probe_dir / f"clover45_v10_{label}_probe.stl").read_bytes()
        data = json.loads((slice_dir / f"{label}.json").read_text(encoding="utf-8"))
        if data["source_mesh_sha256"] != sha(mesh) or data["profile"] != "standard":
            raise ValueError(f"{label}: slice is not the expected STL and standard profile")
        scene_path, name = exp.PROBE_OBJECTS[label]
        expected = oriented_facet_sha256(export_stl([scenes[scene_path][name]]))
        actual = oriented_facet_sha256(mesh)
        if expected != actual:
            raise ValueError(f"{label}: sliced mesh differs from current Forma geometry")
        settings = {key: data.pop(key) for key in ("engine", "definitions", "profile", "settings")}
        if common is None:
            common = settings
        elif common != settings:
            raise ValueError(f"{label}: incompatible engine or slicer settings")
        data.update(oriented_facet_sha256=actual, source_scene=scene_path.name, source_object=name)
        report["probes"][label] = data
    report.update(common or {})
    # A second, fine profile for the SAME screw is explicitly separate.
    fine = json.loads((slice_dir / "screw_fine_no_support.json").read_text(encoding="utf-8"))
    screw = (probe_dir / "clover45_v10_screw_probe.stl").read_bytes()
    if fine["source_mesh_sha256"] != sha(screw) or fine["profile"] != "fine_no_support":
        raise ValueError("Fine screw slice does not match the same STL and fine-no-support profile")
    if fine["engine"] != report["engine"] or fine["definitions"] != report["definitions"]:
        raise ValueError("Fine screw slice used a different engine or definitions")
    fine["oriented_facet_sha256"] = oriented_facet_sha256(screw)
    report["fine_screw"] = fine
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
    print(f"Wrote {args.output}: {len(report['probes'])} standard and one fine verified virtual slices")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
