"""Collect V11 virtual Cura probes and bind their results to the CAD meshes.

The JSON records warnings and errors; an emitted JSON file is NOT evidence
that Cura had a clean run. No G-code is retained. This does not establish real
printability, fit, support removal, strength, wiring or electrical safety.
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
from collect_clover_led_v9_cleaned_diagnostics import oriented_facet_sha256  # noqa: E402
import make_clover_led_v11_slim as maker  # noqa: E402
import export_clover_led_v11_slim as exp  # noqa: E402

# Names of additional region runs and the actual mesh each used.
REGIONS = {
    "holder_body_regions": "holder_body",
    "holder_teeth_regions": "holder_body",
    "led_body_regions": "led_body",
    "led_teeth_regions": "led_body",
    "spring_regions": "spring_v8",
}
OUTPUT = ROOT / "docs" / "clover_v11_slim_diagnostics.json"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_status(data: dict) -> str:
    warnings = data.get("warnings", [])
    if any(w.startswith("[error]") for w in warnings):
        return "engine_reported_error_not_a_clean_slice"
    if warnings:
        return "completed_with_engine_warning"
    return "completed_without_reported_warning"


def verify_input(label: str, data: dict, mesh: bytes, profile: str) -> None:
    if data["source_mesh_sha256"] != sha(mesh) or data["profile"] != profile:
        raise ValueError(f"{label}: result does not match the actual sliced STL/profile")


def collect(probe_dir: Path, slice_dir: Path) -> dict:
    exp.verify_sources()
    scenes = {}
    for scene, _ in exp.PROBE_OBJECTS.values():
        if scene not in scenes:
            scenes[scene] = {o.name: o for o in exp.build_objects(scene)}
    report = {
        "diagnostic_only": "Generic Cura WASM diagnostics; no G-code retained. Not a real print, printer "
                           "profile, contact/strength test, electrical design or proof of safety.",
        "interpretation": "A completed run is not proof of printability. Errors and warnings are preserved. "
                          "ROI counts are segment-window intersections, not deposited width, shape or connectivity. "
                          "Float32 oriented-facet hashes preserve winding and ignore facet order; the raw STL "
                          "hash identifies the exact slice input. Probes are separate meshes, not whole plates.",
        "v10_source_sha256": maker.SOURCE_SHA256,
        "provided_stl_sha256": maker.ELECTRONICS_SHA256,
        "assembly_sha256": sha(maker.ASSEMBLY.read_bytes()),
        "plates_sha256": {path.name: sha(path.read_bytes()) for _, path, _, _ in exp.LAYOUTS},
        "standard_probes": {},
    }
    meshes = {}
    common = None
    for label, (scene, name) in exp.PROBE_OBJECTS.items():
        mesh = (probe_dir / f"clover45_v11_{label}_probe.stl").read_bytes()
        data = json.loads((slice_dir / f"{label}_standard.json").read_text(encoding="utf-8"))
        verify_input(label, data, mesh, "standard")
        actual_hash = oriented_facet_sha256(mesh)
        expected_hash = oriented_facet_sha256(export_stl([scenes[scene][name]]))
        if actual_hash != expected_hash:
            raise ValueError(f"{label}: sliced mesh differs from the current Forma source")
        settings = {key: data.pop(key) for key in ("engine", "definitions", "profile", "settings")}
        if common is None:
            common = settings
        elif common != settings:
            raise ValueError(f"{label}: incompatible slicer/settings")
        data.update(status=run_status(data), oriented_facet_sha256=actual_hash,
                    source_scene=scene.name, source_object=name)
        report["standard_probes"][label] = data
        meshes[label] = mesh
    report.update(common or {})
    report["region_probes"] = {}
    for run_name, mesh_name in REGIONS.items():
        data = json.loads((slice_dir / f"{run_name}.json").read_text(encoding="utf-8"))
        verify_input(run_name, data, meshes[mesh_name], "standard")
        settings = {key: data.pop(key) for key in ("engine", "definitions", "profile", "settings")}
        if settings != common:
            raise ValueError(f"{run_name}: incompatible region slicer/settings")
        data.update(status=run_status(data), source_probe=mesh_name,
                    oriented_facet_sha256=oriented_facet_sha256(meshes[mesh_name]))
        report["region_probes"][run_name] = data
    fine = json.loads((slice_dir / "screw_fine_no_support.json").read_text(encoding="utf-8"))
    verify_input("fine_screw", fine, meshes["screw"], "fine_no_support")
    if fine["engine"] != report["engine"] or fine["definitions"] != report["definitions"]:
        raise ValueError("fine screw: incompatible engine or definitions")
    fine.update(status=run_status(fine), source_probe="screw",
                oriented_facet_sha256=oriented_facet_sha256(meshes["screw"]))
    report["fine_screw_attempt"] = fine
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--probes", type=Path, required=True, help="temporary V11 diagnostic STL directory")
    ap.add_argument("--slices", type=Path, required=True, help="individual Cura diagnostic JSON directory")
    ap.add_argument("--output", type=Path, default=OUTPUT)
    args = ap.parse_args()
    report = collect(args.probes, args.slices)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    counts = {}
    for item in report["standard_probes"].values():
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    print(f"Wrote {args.output}: standard runs {counts}; fine screw: {report['fine_screw_attempt']['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
