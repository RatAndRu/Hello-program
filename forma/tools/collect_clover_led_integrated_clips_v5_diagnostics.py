"""Collect V5 virtual slice results, failures, raw logs and geometry provenance.

These generic Cura WASM probes, small XY windows and approximate vertex welds
are NOT printer profiles, repair, a physical print, or mechanical validation.
The fine/support failures and fine/no-support engine errors remain explicit.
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
from make_clover_led_integrated_clips_v5 import (
    ASSEMBLY, V4, PLATE, BUTTON, SLIDER_TEST, LED_TEST, HOLDER_TEST, THREAD,
    assembly_content, plate_content, button_content, slider_content, led_content,
    holder_content, thread_content,
)
from export_clover_led_integrated_clips_v5 import PROBE_OBJECTS

PROBES = {f"{label}_04": (label, "standard") for label in PROBE_OBJECTS}
PROBES.update({f"{label}_fine_no_support": (label, "fine_no_support")
               for label in ("led_body", "holder_body")})
FAILURES = {f"{label}_fine": (label, "fine") for label in ("led_body", "holder_body")}
SOURCES = {
    "assembly_source_sha256": ASSEMBLY, "plate_source_sha256": PLATE,
    "button_source_sha256": BUTTON, "slider_source_sha256": SLIDER_TEST,
    "led_source_sha256": LED_TEST, "holder_source_sha256": HOLDER_TEST,
    "thread_source_sha256": THREAD,
}
# Windows use Cura's machine XY coordinates, with a +110 mm shift from the
# laid-out probe STL. Segment centreline intersections only: no deposition
# widths, continuity, support removability, strength, or printability implied.
REGIONS = {
    "lid_04": [
        {"name": "logo_centre", "bounds": [187.5, 141.5, 188.5, 142.5], "layers": [0, 6]},
        {"name": "unengraved_lid", "bounds": [196.5, 141.5, 197.5, 142.5], "layers": [0, 6]},
    ],
    "led_body_04": [
        {"name": "right_led_beam", "bounds": [122.4, 118.5, 122.9, 119.5], "layers": [10, 21]},
        {"name": "left_led_beam", "bounds": [115.1, 118.5, 115.6, 119.5], "layers": [10, 21]},
        {"name": "outer_gap_right", "bounds": [123.25, 118.5, 123.65, 119.5], "layers": [10, 21]},
        {"name": "outer_gap_left", "bounds": [114.35, 118.5, 114.75, 119.5], "layers": [10, 21]},
    ],
    "holder_body_04": [
        {"name": "right_holder_beam", "bounds": [143.9, 121.35, 144.5, 122.35], "layers": [50, 72]},
        {"name": "left_holder_beam", "bounds": [119.5, 121.35, 120.1, 122.35], "layers": [50, 72]},
        {"name": "outer_gap_right", "bounds": [144.8, 121.35, 145.3, 122.35], "layers": [50, 72]},
        {"name": "outer_gap_left", "bounds": [118.7, 121.35, 119.2, 122.35], "layers": [50, 72]},
    ],
}


def collect(directory: Path, logs_out: Path | None = None) -> dict:
    source = ASSEMBLY.read_text(encoding="utf-8")
    if source != assembly_content(V4.read_text(encoding="utf-8")):
        raise ValueError("Assembly source is stale")
    for path, generator in ((PLATE, plate_content), (BUTTON, button_content),
                            (SLIDER_TEST, slider_content), (LED_TEST, led_content),
                            (HOLDER_TEST, holder_content), (THREAD, lambda _: thread_content())):
        if path.read_text(encoding="utf-8") != generator(source):
            raise ValueError(f"Layout source is stale: {path.name}")
    parts = [obj for path in (PLATE, BUTTON, SLIDER_TEST, LED_TEST, HOLDER_TEST, THREAD)
             for obj in build_objects(path.read_text(encoding="utf-8"))]
    by = {obj.name: obj for obj in parts}
    expected = {label: canonical_stl_sha(export_stl([by[name]])) for label, name in PROBE_OBJECTS.items()}
    report = {
        "diagnostic_only": "Generic Cura 5.11 WASM probes: not printer G-code, mechanical analysis or a "
                           "physical test. Two fine/support runs failed; both fine/no-support runs "
                           "completed with engine errors. Warnings and errors are not suppressed.",
        "notes": "Source and STL hashes bind this run to the current geometry. The canonical triangle hash "
                 "is rounded to 0.0001 mm and ignores ordering and winding. The window counts are "
                 "centreline intersections only, not a topology, deposition-width or support-removal test. "
                 "Approximate 0.03 mm vertex-weld checks are order-dependent, not repairs or slicing. "
                 "Fine/no-support is a comparison, not permission to omit supports.",
        **{key: sha(path.read_bytes()) for key, path in SOURCES.items()},
        "probes": {}, "failed_probes": {},
    }
    if logs_out:
        logs_out.mkdir(parents=True, exist_ok=True)
    for key, (label, profile) in {**PROBES, **FAILURES}.items():
        mesh = (directory / "probes" / f"clover45_v5_{label}_probe.stl").read_bytes()
        log_bytes = (directory / "slices" / f"{key}.log").read_bytes()
        log = log_bytes.decode("utf-8", errors="replace")
        exit_code = int((directory / "slices" / f"{key}.exit").read_text().strip())
        check_log_input(log, sha(mesh), profile)
        canonical = canonical_stl_sha(mesh)
        if canonical != expected[label]:
            raise ValueError(f"{key}: STL does not match current layout geometry")
        if logs_out:
            (logs_out / f"{key}.log.txt").write_bytes(log_bytes)
        common = {"source_mesh_sha256": sha(mesh), "profile": profile, "exit_code": exit_code,
                  "canonical_geometry_sha256_0_0001mm": canonical,
                  "raw_log_file": f"{key}.log.txt", "raw_log_sha256": sha(log_bytes)}
        if key in FAILURES:
            failure = next((line.strip() for line in log.splitlines() if line.startswith("RuntimeError:")), None)
            if not failure or not exit_code or "Starting support..." not in log or "Saved diagnostic:" in log:
                raise ValueError(f"{key}: expected a nonzero failure after support generation started")
            if (directory / "slices" / f"{key}.json").exists():
                raise ValueError(f"{key}: stale success JSON alongside failure")
            report["failed_probes"][key] = {**common, "status": "failed", "failure": failure,
                                            "warnings_before_failure": log_issues(log),
                                            "estimates_available": False}
            continue
        data = json.loads((directory / "slices" / f"{key}.json").read_text(encoding="utf-8"))
        issues = log_issues(log)
        if exit_code != 0 or data.get("source_mesh_sha256") != sha(mesh) or data.get("profile") != profile:
            raise ValueError(f"{key}: JSON input, profile or exit mismatch")
        if "Saved diagnostic:" not in log or data.get("warnings") != issues:
            raise ValueError(f"{key}: raw log and JSON warnings/errors differ")
        if key in REGIONS:
            line = next((line for line in log.splitlines() if line.startswith("Diagnostic windows (machine XY): ")), "")
            logged = json.loads(line.split(": ", 1)[1]) if line else None
            windows = data.get("regions", [])
            specs = [{k: r[k] for k in ("name", "bounds", "layers")} for r in windows]
            if specs != REGIONS[key] or logged != specs:
                raise ValueError(f"{key}: selected windows not authenticated by log and JSON")
        data.update(common)
        data["status"] = ("completed_with_engine_error" if any(x.startswith("[error]") for x in issues)
                          else "completed_with_warning" if issues else "completed")
        if profile == "standard":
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
