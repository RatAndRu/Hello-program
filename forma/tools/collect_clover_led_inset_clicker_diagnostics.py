"""Collect V2 virtual slice diagnostics, including failures and stdout issues.

Not a printer profile or proof of physical button performance. See the V2
prototype guide for reproduction. All temporary probe STLs and logs stay out
of the repository; the report authenticates both the input mesh and source.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from collect_clover_led_threaded_diagnostics import canonical_stl_sha, sha
from cura_weld_sensitivity import diagnose as weld_diagnostic
from export_clover_led_inset_clicker_prototype import build_objects
from forma.geometry import export_stl
from make_clover_led_inset_clicker_prototype import (
    ASSEMBLY, PLATE, COUPON, V1, assembly_content, plate_content, coupon_content,
)

PROBES = {
    "body_04": ("body.json", "clover45_v2_body_probe.stl", "standard"),
    "lid_04": ("lid.json", "clover45_v2_lid_probe.stl", "standard"),
    "slider_04": ("slider.json", "clover45_v2_slider_probe.stl", "standard"),
    "heart_04": ("heart_04.json", "clover45_v2_heart_probe.stl", "standard"),
    "spring_04": ("spring.json", "clover45_v2_spring_probe.stl", "standard"),
    "coupon_body_04": ("coupon_body.json", "clover45_v2_coupon_body_probe.stl", "standard"),
    "heart_02_no_support": ("heart_02_no_support.json", "clover45_v2_heart_probe.stl", "fine_no_support"),
    "two_screws_02_no_support": ("screws_02_no_support.json", "clover45_v2_screws_probe.stl", "fine_no_support"),
}


def log_issues(log: str) -> list[str]:
    return [f"[{m.group(1).lower()}] {m.group(2).strip()}"
            for line in log.splitlines()
            if (m := re.search(r"^\[[^]]+\]\s+\[(warning|error)\]\s*(.*)", line, re.I))]


def check_log_input(log: str, mesh_sha: str, profile: str) -> None:
    if f"Diagnostic input SHA-256: {mesh_sha}; profile: {profile}" not in log:
        raise ValueError(f"Log does not authenticate {mesh_sha} / {profile}")


def collect(directory: Path) -> dict:
    source = ASSEMBLY.read_text(encoding="utf-8")
    if source != assembly_content(V1.read_text(encoding="utf-8")):
        raise ValueError("Assembly source is out of date")
    if PLATE.read_text(encoding="utf-8") != plate_content(source):
        raise ValueError("Layout source is out of date")
    if COUPON.read_text(encoding="utf-8") != coupon_content(source):
        raise ValueError("Coupon source is out of date")
    layout = build_objects(PLATE.read_text(encoding="utf-8"))
    coupon = build_objects(COUPON.read_text(encoding="utf-8"))
    by = {o.name: o for o in [*layout, *coupon]}
    names = {
        "body": "на_столе_корпус", "lid": "на_столе_крышка", "slider": "на_столе_ползунок",
        "heart": "на_столе_сердце_верх", "spring": "на_столе_пружина_верх",
        "coupon_body": "на_столе_фрагмент",
    }
    expected = {f"clover45_v2_{label}_probe.stl": canonical_stl_sha(export_stl([by[name]]))
                for label, name in names.items()}
    pair = [o for o in layout if "ЭКСПЕРИМЕНТ_винт" in o.name]
    if len(pair) != 2:
        raise ValueError("Expected two experimental screws")
    expected["clover45_v2_screws_probe.stl"] = canonical_stl_sha(export_stl(pair))
    report = {
        "diagnostic_only": "Unvalidated generic Cura WASM probes, not printer settings or G-code. "
                           "The fine-support heart run aborted. A separate approximate weld check "
                           "found over-shared edges near the body threads. No physical test.",
        "notes": "Warnings/errors from both stdout and stderr are recorded without timestamps. "
                 "Engine log time includes minimum-layer-time dwell. The canonical triangle hash "
                 "rounds to 0.0001 mm and ignores ordering/winding; not a manifoldness test. "
                 "The approximate Cura-style vertex weld is order-dependent, not a slicer or repair.",
        "assembly_source_sha256": sha(ASSEMBLY.read_bytes()),
        "plate_source_sha256": sha(PLATE.read_bytes()),
        "coupon_source_sha256": sha(COUPON.read_bytes()),
        "probes": {},
    }
    for key, (json_name, stl_name, profile) in PROBES.items():
        probe = json.loads((directory / json_name).read_text(encoding="utf-8"))
        mesh = (directory / stl_name).read_bytes()
        if probe.get("source_mesh_sha256") != sha(mesh) or probe.get("profile") != profile:
            raise ValueError(f"{json_name}: mesh hash or profile mismatch")
        log_name = json_name.replace(".json", ".log")
        raw_log_data = (directory / log_name).read_bytes()
        raw_log = raw_log_data.decode("utf-8", errors="replace")
        check_log_input(raw_log, sha(mesh), profile)
        if "Saved diagnostic:" not in raw_log or probe.get("warnings") != log_issues(raw_log):
            raise ValueError(f"{json_name}: incomplete log or JSON issues differ from stdout/stderr")
        # The repository ignores *.log; the preserved raw bytes use .log.txt.
        probe["raw_log_file"] = log_name + ".txt"
        probe["raw_log_sha256"] = sha(raw_log_data)
        if key in {"body_04", "heart_04"}:
            probe["approximate_weld_sensitivity"] = weld_diagnostic(mesh)
        geometry_hash = canonical_stl_sha(mesh)
        if geometry_hash != expected[stl_name]:
            raise ValueError(f"{stl_name}: probe geometry does not match the current source")
        probe["canonical_geometry_sha256_0_0001mm"] = geometry_hash
        report["probes"][key] = probe
    failed_log_data = (directory / "heart_02.log").read_bytes()
    log = failed_log_data.decode("utf-8", errors="replace")
    failure = next((line.strip() for line in log.splitlines() if line.startswith("RuntimeError:")), None)
    if (not failure or "Starting support..." not in log or "Saved diagnostic:" in log
            or (directory / "heart_02.json").exists()):
        raise ValueError("Expected failed fine-support heart probe log and no result JSON")
    issues = log_issues(log)
    mesh = (directory / "clover45_v2_heart_probe.stl").read_bytes()
    check_log_input(log, sha(mesh), "fine")
    report["failed_probe"] = {
        "name": "heart_02_with_support", "profile": "fine", "status": "aborted",
        "failure": failure + " (after support generation started)",
        "warnings_before_abort": issues, "source_mesh_sha256": sha(mesh),
        "raw_log_file": "heart_02.log.txt", "raw_log_sha256": sha(failed_log_data),
        "canonical_geometry_sha256_0_0001mm": canonical_stl_sha(mesh),
        "estimates_available": False,
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = collect(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote diagnostic report {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
