"""Collect V12 Cura diagnostics and bind them to the current Forma meshes.

These are generic virtual slices, not printer-ready output or proof of fit.
The exit status and all engine warnings/errors are preserved; G-code is not.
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
import make_clover_led_v12_centered as maker  # noqa: E402
import export_clover_led_v12_centered as exp  # noqa: E402

OUTPUT = ROOT / "docs" / "clover_v12_centered_diagnostics.json"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect(probe_dir: Path, slice_dir: Path) -> dict:
    exp.verify_sources()
    scenes = {}
    for scene, _ in exp.PROBE_OBJECTS.values():
        if scene not in scenes:
            scenes[scene] = {o.name: o for o in exp.build_objects(scene)}
    report = {
        "diagnostic_only": "Generic Cura WASM slices; no G-code retained. Not an actual print, printer "
                           "profile, mechanical simulation, electrical design or proof of safety.",
        "interpretation": "Meshes are separate, not complete plates. A completed run does not prove "
                          "printability or support removal. Engine errors/warnings and process status are "
                          "preserved, even when Cura emitted JSON. Oriented-facet hashes ignore facet order.",
        "v10_source_sha256": maker.V10_SHA256,
        "v11_source_sha256": maker.SOURCE_SHA256,
        "provided_stl_sha256": maker.ELECTRONICS_SHA256,
        "assembly_sha256": sha(maker.ASSEMBLY.read_bytes()),
        "plates_sha256": {path.name: sha(path.read_bytes()) for _, path, _, _ in exp.LAYOUTS},
        "standard_probes": {},
    }
    meshes = {}
    for label, (scene, name) in exp.PROBE_OBJECTS.items():
        mesh = (probe_dir / f"clover45_v12_{label}_probe.stl").read_bytes()
        actual_hash = oriented_facet_sha256(mesh)
        expected_hash = oriented_facet_sha256(export_stl([scenes[scene][name]]))
        if actual_hash != expected_hash:
            raise ValueError(f"{label}: slice input differs from current Forma geometry")
        meshes[label] = (mesh, actual_hash)
        report["standard_probes"][label] = collect_one(slice_dir, label + "_standard", "standard",
                                                        mesh, actual_hash, scene.name, name)
    scene, name = exp.PROBE_OBJECTS["screw"]
    mesh, facet_hash = meshes["screw"]
    report["fine_screw_attempt"] = collect_one(slice_dir, "screw_fine_no_support", "fine_no_support",
                                                mesh, facet_hash, scene.name, name)
    return report


def collect_one(directory: Path, run: str, profile: str, mesh: bytes, facet_hash: str,
                scene: str, obj: str) -> dict:
    code = int((directory / f"{run}.status").read_text(encoding="utf-8").strip())
    result_path = directory / f"{run}.json"
    data = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}
    if data and (data.get("source_mesh_sha256") != sha(mesh) or data.get("profile") != profile):
        raise ValueError(f"{run}: slice JSON does not match its STL/profile")
    log = (directory / f"{run}.log").read_text(encoding="utf-8", errors="replace")
    # JSON captures both stdout/stderr messages on a completed engine call.
    # If the process failed before JSON was emitted, retain relevant log lines.
    warnings = data.get("warnings", [])
    if not data:
        warnings = [line.strip() for line in log.splitlines()
                    if "[warning]" in line.lower() or "[error]" in line.lower()]
    if code != 0 or not data:
        status = "process_failed_or_no_json"
    elif any("[error]" in w.lower() for w in warnings):
        status = "engine_reported_error_not_a_clean_slice"
    elif warnings:
        status = "completed_with_engine_warning"
    else:
        status = "completed_without_reported_warning"
    data.update(status=status, process_exit_code=code, warnings=warnings,
                source_scene=scene, source_object=obj,
                oriented_facet_sha256=facet_hash, source_mesh_sha256=sha(mesh), profile=profile)
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--probes", type=Path, required=True)
    ap.add_argument("--slices", type=Path, required=True)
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
