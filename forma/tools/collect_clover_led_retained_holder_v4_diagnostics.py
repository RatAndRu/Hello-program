"""Collect V4 diagnostic slices, failures, warnings and geometry provenance.

The generic Cura WASM profiles and approximate vertex-weld sensitivity are
not printer profiles, repairs, engineering analysis or physical tests. Failed
fine/support slices are preserved as failures, not turned into successes.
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
from make_clover_led_retained_holder_v4 import (
    ASSEMBLY, V3, PLATE, BUTTON, SLIDER_TEST, HOLDER_TEST, THREAD,
    assembly_content, plate_content, button_content, slider_content, holder_content, thread_content,
)
from export_clover_led_retained_holder_v4 import PROBE_OBJECTS

PROBES = {f"{label}_04": (label, "standard") for label in PROBE_OBJECTS}
PROBES.update({f"{label}_fine_no_support": (label, "fine_no_support")
               for label in ("slider", "heart", "screw")})
FAILURES = {f"{label}_fine": (label, "fine") for label in ("slider", "heart", "screw")}
SOURCES = {
    "assembly_source_sha256": ASSEMBLY, "plate_source_sha256": PLATE,
    "button_source_sha256": BUTTON, "slider_source_sha256": SLIDER_TEST,
    "holder_source_sha256": HOLDER_TEST, "thread_source_sha256": THREAD,
}


def collect(directory: Path, logs_out: Path | None = None) -> dict:
    source = ASSEMBLY.read_text(encoding="utf-8")
    if source != assembly_content(V3.read_text(encoding="utf-8")):
        raise ValueError("Assembly source is stale")
    for path, generator in ((PLATE, plate_content), (BUTTON, button_content),
                            (SLIDER_TEST, slider_content), (HOLDER_TEST, holder_content),
                            (THREAD, lambda _: thread_content())):
        if path.read_text(encoding="utf-8") != generator(source):
            raise ValueError(f"Layout source is stale: {path.name}")
    parts = [obj for path in (PLATE, BUTTON, SLIDER_TEST, HOLDER_TEST, THREAD)
             for obj in build_objects(path.read_text(encoding="utf-8"))]
    by = {obj.name: obj for obj in parts}
    expected = {label: canonical_stl_sha(export_stl([by[name]])) for label, name in PROBE_OBJECTS.items()}
    report = {
        "diagnostic_only": "Generic Cura 5.11 WASM slices; not G-code, mechanical analysis or a physical test. "
                           "The fine/support slider, heart and screw runs failed after support began. "
                           "Warnings are not suppressed. Approximate vertex-weld checks are order-dependent.",
        "notes": "Source and STL hashes authenticate this run. The canonical triangle hash is rounded to "
                 "0.0001 mm and ignores ordering and winding. Segment counts do not prove a printable layer "
                 "or removable support. Fine/no-support is a comparison, not permission to omit supports.",
        **{key: sha(path.read_bytes()) for key, path in SOURCES.items()},
        "probes": {}, "failed_probes": {},
    }
    if logs_out:
        logs_out.mkdir(parents=True, exist_ok=True)
    for key, (label, profile) in {**PROBES, **FAILURES}.items():
        mesh = (directory / "probes" / f"clover45_v4_{label}_probe.stl").read_bytes()
        log_bytes = (directory / "slices" / f"{key}.log").read_bytes()
        log = log_bytes.decode("utf-8", errors="replace")
        check_log_input(log, sha(mesh), profile)
        canonical = canonical_stl_sha(mesh)
        if canonical != expected[label]:
            raise ValueError(f"{key}: STL does not match current layout geometry")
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
                raise ValueError(f"{key}: stale success JSON alongside failure")
            report["failed_probes"][key] = {**common, "status": "failed", "failure": failure,
                                            "warnings_before_failure": log_issues(log),
                                            "estimates_available": False}
            continue
        data = json.loads((directory / "slices" / f"{key}.json").read_text(encoding="utf-8"))
        if data.get("source_mesh_sha256") != sha(mesh) or data.get("profile") != profile:
            raise ValueError(f"{key}: JSON input mismatch")
        if "Saved diagnostic:" not in log or data.get("warnings") != log_issues(log):
            raise ValueError(f"{key}: raw log and JSON warnings differ")
        data.update(common)
        if key in {"body_04", "holder_body_04", "slider_04", "heart_04", "screw_04", "thread_020_04"}:
            data["approximate_weld_sensitivity"] = weld_diagnostic(mesh)
        report["probes"][key] = data
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True, help="directory containing probes/ and slices/")
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--logs", type=Path, help="where to copy raw logs")
    args = ap.parse_args()
    result = collect(args.input, args.logs)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
