"""Tie V13 virtual Cura slices to the exact current diagnostic geometry.

None of these files is printer G-code or evidence of physical printability,
strength, accessible supports, assembly, or electrical safety.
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
import make_clover_led_v13_edge as maker  # noqa: E402
import export_clover_led_v13_edge as exp  # noqa: E402

OUTPUT = ROOT / "docs" / "clover_v13_edge_diagnostics.json"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect_one(directory: Path, run: str, profile: str, mesh: bytes, facet_hash: str,
                scene: str, obj: str) -> dict:
    status_file = directory / f"{run}.status"
    code = int(status_file.read_text(encoding="utf-8").strip())
    result_path = directory / f"{run}.json"
    data = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}
    if data and (data.get("source_mesh_sha256") != sha(mesh) or data.get("profile") != profile):
        raise ValueError(f"{run}: stale input or mismatched profile")
    log = (directory / f"{run}.log").read_text(encoding="utf-8", errors="replace")
    warnings = data.get("warnings", [])
    if not data:
        warnings = [line.strip() for line in log.splitlines()
                    if "[warning]" in line.lower() or "[error]" in line.lower()]
    if code != 0 or not data:
        status = "process_failed_or_no_json"
    elif any("[error]" in line.lower() for line in warnings):
        status = "engine_reported_error_not_a_clean_slice"
    elif warnings:
        status = "completed_with_engine_warning"
    else:
        status = "completed_without_reported_warning"
    data.update(status=status, process_exit_code=code, warnings=warnings,
                source_scene=scene, source_object=obj, oriented_facet_sha256=facet_hash,
                source_mesh_sha256=sha(mesh), profile=profile)
    return data


def collect(probe_dir: Path, slice_dir: Path) -> dict:
    exp.verify_sources()
    scenes = {}
    for scene, _ in exp.PROBE_OBJECTS.values():
        if scene not in scenes:
            scenes[scene] = {o.name: o for o in exp.build_objects(scene)}
    report = {
        "diagnostic_only": "Cura WASM virtual single-mesh slices, not an actual print, G-code, "
                           "printer profile, physical mechanism, circuit or assembly validation.",
        "interpretation": "Region windows count centerline segments intersecting their XY boxes "
                          "at selected layers, not extruded widths, connectivity or removable support. "
                          "All warnings/errors and non-zero process statuses are preserved. Compare "
                          "only same mesh/orientation and settings. Oriented-facet hashes ignore order.",
        "v12_source_sha256": maker.SOURCE_SHA256,
        "provided_stl_sha256": maker.ELECTRONICS_SHA256,
        "assembly_sha256": sha(maker.ASSEMBLY.read_bytes()),
        "plates_sha256": {path.name: sha(path.read_bytes()) for _, path, _, _ in exp.LAYOUTS},
        "buildplate_probes": {},
        "comparison_probes": {},
    }
    meshes = {}
    for label, (scene, name) in exp.PROBE_OBJECTS.items():
        mesh = (probe_dir / f"clover45_v13_{label}_probe.stl").read_bytes()
        actual = oriented_facet_sha256(mesh)
        expected = oriented_facet_sha256(export_stl([scenes[scene][name]]))
        if actual != expected:
            raise ValueError(f"{label}: slice input differs from current Forma geometry")
        meshes[label] = (mesh, actual)
        report["buildplate_probes"][label] = collect_one(slice_dir, label + "_buildplate", "buildplate",
                                                          mesh, actual, scene.name, name)
    for label, profile in (("body", "standard"), ("body", "no_support"),
                           ("button_body", "standard"), ("button_body", "no_support"),
                           ("screw", "fine_no_support")):
        scene, name = exp.PROBE_OBJECTS[label]
        mesh, actual = meshes[label]
        key = f"{label}_{profile}"
        report["comparison_probes"][key] = collect_one(slice_dir, key, profile, mesh, actual,
                                                        scene.name, name)
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--probes", type=Path, required=True)
    ap.add_argument("--slices", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=OUTPUT)
    args = ap.parse_args()
    report = collect(args.probes, args.slices)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for group in ("buildplate_probes", "comparison_probes"):
        counts = {}
        for item in report[group].values():
            counts[item["status"]] = counts.get(item["status"], 0) + 1
        print(group, counts)
    print(f"Wrote {args.output}; no G-code retained; inspect every warning and window.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
