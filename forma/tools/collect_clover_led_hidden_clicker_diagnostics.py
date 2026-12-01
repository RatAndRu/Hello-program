"""Collect V3 diagnostic slices, raw warnings, failures and geometry provenance.

These generic Cura WASM runs and an approximate weld check are NOT print
profiles, repairs or physical tests. Input has probes/ and slices/ subdirs;
use the V3 guide for reproduction. Failure logs are preserved as failures.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from collect_clover_led_threaded_diagnostics import canonical_stl_sha, sha
from collect_clover_led_inset_clicker_diagnostics import log_issues, check_log_input
from cura_weld_sensitivity import diagnose as weld_diagnostic
from export_clover_led_threaded_prototype import build_objects
from forma.geometry import export_stl
from make_clover_led_hidden_clicker_prototype import (
    ASSEMBLY, V2, PLATE, BUTTON, THREAD, assembly_content, plate_content, button_content, thread_content,
)

# key => probe label, profile; JSON and raw log use the key as their stem.
PROBES = {
    "body_04": ("body", "standard"),
    "button_body_04": ("button_body", "standard"),
    "heart_standard": ("heart", "standard"),
    "heart_fine_no_support": ("heart", "fine_no_support"),
    "lid_04": ("lid", "standard"),
    "slider_04": ("slider", "standard"),
    "spring_04": ("spring", "standard"),
    "screw_standard": ("screw", "standard"),
    "screw_fine_no_support": ("screw", "fine_no_support"),
    "thread_015_04": ("thread_015", "standard"),
    "thread_020_04": ("thread_020", "standard"),
    "thread_025_04": ("thread_025", "standard"),
}
FAILURES = {"heart_fine": ("heart", "fine"), "screw_fine": ("screw", "fine")}
OBJECTS = {
    "body": "на_столе_корпус", "button_body": "на_столе_фрагмент",
    "heart": "на_столе_сердце_верх", "lid": "на_столе_крышка",
    "slider": "на_столе_ползунок", "spring": "на_столе_пружина_верх",
    "screw": "на_столе_винт_1", "thread_015": "на_столе_блок_1",
    "thread_020": "на_столе_блок_2", "thread_025": "на_столе_блок_3",
}


def collect(directory: Path, logs_out: Path | None = None) -> dict:
    source = ASSEMBLY.read_text(encoding="utf-8")
    if source != assembly_content(V2.read_text(encoding="utf-8")):
        raise ValueError("Assembly source is stale")
    if PLATE.read_text(encoding="utf-8") != plate_content(source):
        raise ValueError("Plate source is stale")
    if BUTTON.read_text(encoding="utf-8") != button_content(source):
        raise ValueError("Button test source is stale")
    if THREAD.read_text(encoding="utf-8") != thread_content():
        raise ValueError("Thread test source is stale")
    parts = [*build_objects(PLATE.read_text(encoding="utf-8")),
             *build_objects(BUTTON.read_text(encoding="utf-8")),
             *build_objects(THREAD.read_text(encoding="utf-8"))]
    by = {o.name: o for o in parts}
    expected = {label: canonical_stl_sha(export_stl([by[name]])) for label, name in OBJECTS.items()}
    report = {
        "diagnostic_only": "Generic, unvalidated Cura 5.11 WASM slices; no G-code or physical test. "
                           "The fine/support heart and screw runs failed after support began. "
                           "Warnings are not suppressed. Approximate 0.03 mm vertex-weld checks "
                           "are order-dependent and do not predict printed layers.",
        "notes": "Source and mesh hashes authenticate this run. The canonical triangle hash is "
                 "rounded to 0.0001 mm and ignores ordering and winding. Segment counts are not "
                 "a mechanical or material test; support removal is not assessed.",
        "assembly_source_sha256": sha(ASSEMBLY.read_bytes()),
        "plate_source_sha256": sha(PLATE.read_bytes()),
        "button_source_sha256": sha(BUTTON.read_bytes()),
        "thread_source_sha256": sha(THREAD.read_bytes()),
        "probes": {},
        "failed_probes": {},
    }
    if logs_out:
        logs_out.mkdir(parents=True, exist_ok=True)
    for key, (label, profile) in {**PROBES, **FAILURES}.items():
        mesh = (directory / "probes" / f"clover45_v3_{label}_probe.stl").read_bytes()
        log_bytes = (directory / "slices" / f"{key}.log").read_bytes()
        log = log_bytes.decode("utf-8", errors="replace")
        check_log_input(log, sha(mesh), profile)
        canonical = canonical_stl_sha(mesh)
        if canonical != expected[label]:
            raise ValueError(f"{key}: STL does not match current source geometry")
        if logs_out:
            (logs_out / f"{key}.log.txt").write_bytes(log_bytes)
        common = {"source_mesh_sha256": sha(mesh), "profile": profile,
                  "canonical_geometry_sha256_0_0001mm": canonical,
                  "raw_log_file": f"{key}.log.txt", "raw_log_sha256": sha(log_bytes)}
        if key in FAILURES:
            failure = next((line.strip() for line in log.splitlines() if line.startswith("RuntimeError:")), None)
            if not failure or "Starting support..." not in log or "Saved diagnostic:" in log:
                raise ValueError(f"{key}: expected a failure after support generation started")
            if (directory / "slices" / f"{key}.json").exists():
                raise ValueError(f"{key}: unexpected success JSON next to failure")
            report["failed_probes"][key] = {**common, "status": "failed", "failure": failure,
                                            "warnings_before_failure": log_issues(log),
                                            "estimates_available": False}
            continue
        data = json.loads((directory / "slices" / f"{key}.json").read_text(encoding="utf-8"))
        if data.get("source_mesh_sha256") != sha(mesh) or data.get("profile") != profile:
            raise ValueError(f"{key}: diagnostic JSON input mismatch")
        if "Saved diagnostic:" not in log or data.get("warnings") != log_issues(log):
            raise ValueError(f"{key}: raw log and JSON warning list differ")
        data.update(common)
        if key in {"body_04", "heart_standard", "screw_standard", "thread_020_04"}:
            data["approximate_weld_sensitivity"] = weld_diagnostic(mesh)
        report["probes"][key] = data
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True, help="directory containing probes/ and slices/")
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--logs", type=Path, help="directory in which to preserve raw logs")
    args = ap.parse_args()
    result = collect(args.input, args.logs)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
