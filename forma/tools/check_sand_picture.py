#!/usr/bin/env python3
"""Geometric gate for the two-sided sand picture.

Run from the repository root with the Forma environment, for example:
    /tmp/forma-venv/bin/python forma/tools/check_sand_picture.py

The report is a CAD check only.  It does not certify sand flow, timekeeping,
sealing, optical clarity, layer adhesion or FDM print success.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import manifold3d as mf

ROOT = Path(__file__).resolve().parents[2]
FORMA = ROOT / "forma"
sys.path.insert(0, str(FORMA))

from forma.run import build  # noqa: E402
from forma.topology import analyze_topology, STRUCTURAL_KEYS  # noqa: E402

OUT = FORMA / "examples" / "sand_art_turner"
REPORT = OUT / "sand_picture_checks.json"
FILES = {
    "assembly": OUT / "sand_picture.forma",
    "exploded": OUT / "sand_picture_exploded.forma",
    "print": OUT / "sand_picture_print_plate.forma",
    "cassette_exploded": OUT / "sand_picture_cassette_exploded.forma",
}

checks: list[dict] = []


def record(name: str, passed: bool, detail: str, **data) -> None:
    checks.append({"check": name, "pass": bool(passed), "detail": detail, **data})


def boolean_volume(a, b, op=mf.OpType.Intersect) -> float:
    result = mf.Manifold.batch_boolean([a, b], op)
    return sum(piece.volume() for piece in result.decompose())


def overlap_volume(a, b) -> float:
    return boolean_volume(a, b, mf.OpType.Intersect)


def mirror_at(solid, normal: tuple[float, float, float], point=(0.0, 0.0, 0.0)):
    return (solid.translate([-point[0], -point[1], -point[2]])
            .mirror(normal)
            .translate(list(point)))


def symmetric_difference(a, b) -> float:
    return (boolean_volume(a, b, mf.OpType.Subtract)
            + boolean_volume(b, a, mf.OpType.Subtract))


def load(name: str, overrides: dict | None = None):
    path = FILES[name]
    result = build(path.read_text(encoding="utf-8"), base_dir=path.parent,
                   analyze_model=False, overrides=overrides)
    if not result.ok:
        raise RuntimeError(f"{path.name}: {result.error}")
    return result


def topology_report(solids) -> list[dict]:
    failures = []
    for solid in solids:
        mesh = solid.manifold.to_mesh()
        report = analyze_topology(mesh.vert_properties, mesh.tri_verts)
        if not report["ok"]:
            failures.append({
                "name": solid.name,
                **{key: report[key] for key in STRUCTURAL_KEYS if report[key]},
            })
    return failures


def part_records(solids) -> list[dict]:
    return [{
        "name": solid.name,
        "volume_mm3": round(solid.manifold.volume(), 3),
        "bbox_mm": [round(v, 4) for v in solid.manifold.bounding_box()],
        "triangles": solid.manifold.num_tri(),
    } for solid in solids]


def main() -> int:
    built = {name: load(name) for name in FILES}
    solids = {name: result.visible_solids() for name, result in built.items()}
    by_name = {name: {s.name: s.manifold for s in items}
               for name, items in solids.items()}

    expected_counts = {"assembly": 51, "exploded": 51, "print": 53,
                       "cassette_exploded": 16}
    for name, items in solids.items():
        record(f"{name}_part_count", len(items) == expected_counts[name],
               f"{len(items)} visible solids", count=len(items))
        failures = topology_report(items)
        record(f"{name}_watertight_topology", not failures,
               "all visible solids are closed and non-degenerate"
               if not failures else str(failures))

    assembly = by_name["assembly"]
    required = {
        "front_shell", "rear_shell", "stand", "clip_r", "clip_l",
        "axle_cap_r", "axle_cap_l", "yellow_tray", "pink_tray",
        "yellow_relief", "pink_relief", "yellow_window", "pink_window",
        "yellow_partition_5min", "pink_partition_5min",
        "yellow_partition_5min_seal", "pink_partition_5min_seal",
        "yellow_relief_gasket", "pink_relief_gasket",
        "yellow_window_gasket", "pink_window_gasket",
        "yellow_sand", "pink_sand",
    }
    missing = sorted(required - assembly.keys())
    record("required_assembly_parts", not missing, "all required parts present"
           if not missing else f"missing {missing}")

    # Independent cassettes remain closed when the outer housing is opened.
    spares_visible = [n for n in assembly if "_1min" in n]
    record("installed_5min_only", not spares_visible,
           "1-minute partitions are spares, not installed parts",
           spares_visible=spares_visible)

    shell_overlap = overlap_volume(assembly["front_shell"], assembly["rear_shell"])
    record("housing_halves_do_not_intersect", shell_overlap < 0.01,
           f"front/rear shell intersection {shell_overlap:.6f} mm^3",
           volume_mm3=shell_overlap)

    for shell in ("front_shell", "rear_shell"):
        value = overlap_volume(assembly[shell], assembly["stand"])
        record(f"{shell}_clears_stand", value < 0.01,
               f"intersection {value:.6f} mm^3", volume_mm3=value)

    for side in ("yellow", "pink"):
        tray_seal = overlap_volume(assembly[f"{side}_tray"],
                                   assembly[f"{side}_partition_5min_seal"])
        partition_seal = overlap_volume(assembly[f"{side}_partition_5min"],
                                        assembly[f"{side}_partition_5min_seal"])
        record(f"{side}_gasket_has_no_boolean_overlap",
               tray_seal < 0.01 and partition_seal < 0.01,
               f"tray/gasket {tray_seal:.6f}; partition/gasket {partition_seal:.6f} mm^3")

    # Closed-cassette face gaskets must touch both mating surfaces without
    # interpenetration.  These contact pairs are the external sand barrier.
    for side in ("yellow", "pink"):
        contact_pairs = [
            ("partition_5min", "partition_5min_seal"),
            ("partition_5min", "relief"),
            ("partition_5min_seal", "tray"),
            ("partition_5min_seal", "relief"),
            ("partition_5min_seal", "relief_gasket"),
            ("relief_gasket", "tray"),
            ("relief_gasket", "relief"),
            ("window_gasket", "relief"),
            ("window_gasket", "window"),
            ("window", "ring_final"),
        ]
        for left, right in contact_pairs:
            a_name, b_name = f"{side}_{left}", f"{side}_{right}"
            a, b = assembly[a_name], assembly[b_name]
            overlap = overlap_volume(a, b)
            gap = a.min_gap(b, 1.0)
            record(f"{a_name}_contacts_{b_name}",
                   overlap < 0.01 and gap < 0.001,
                   f"overlap {overlap:.6f} mm^3; minimum gap {gap:.6f} mm")
        for gasket in ("relief_gasket", "window_gasket"):
            for rigid in ("tray", "relief", "window", "ring_final",
                          "partition_5min", "partition_5min_seal"):
                value = overlap_volume(assembly[f"{side}_{gasket}"],
                                       assembly[f"{side}_{rigid}"])
                record(f"{side}_{gasket}_clears_{rigid}", value < 0.01,
                       f"intersection {value:.6f} mm^3", volume_mm3=value)

    # Exact mechanical Z-mirror between the two independent cassettes.
    mirror_pairs = [
        "tray", "glow", "window", "ring_final", "partition_5min",
        "partition_5min_seal", "relief_gasket", "window_gasket", "sand",
    ]
    for suffix in mirror_pairs:
        a, b = assembly[f"yellow_{suffix}"], assembly[f"pink_{suffix}"]
        delta = symmetric_difference(mirror_at(a, (0, 1, 0)), b)
        record(f"cassette_mirror_{suffix}", delta < 0.05,
               f"yellow/pink mirror symmetric difference {delta:.6f} mm^3",
               volume_mm3=delta)

    # Both visible art fields are exactly symmetric about the horizontal X axis
    # (world Z=100 after the model is turned upright).
    for side in ("yellow", "pink"):
        relief = assembly[f"{side}_relief"]
        mirrored = mirror_at(relief, (0, 0, 1), (0, 0, 100))
        delta = symmetric_difference(relief, mirrored)
        record(f"{side}_top_bottom_symmetry", delta < 0.05,
               f"top/bottom symmetric difference {delta:.6f} mm^3",
               volume_mm3=delta)

    sand_volume = assembly["yellow_sand"].volume() / 1000.0
    record("conditional_sand_volume_matches",
           abs(sand_volume - assembly["pink_sand"].volume() / 1000.0) < 1e-5,
           f"{sand_volume:.3f} cm^3 per cassette; 42 g implies "
           f"{42.0/sand_volume:.3f} g/cm^3 bulk density", volume_cm3=sand_volume)

    # Print layout: 25 manufactured parts plus 24 plastic screws.  Sand and the
    # installed-only assembly transforms never leak into this file.
    printable = by_name["print"]
    sand_in_print = [name for name in printable if "sand" in name]
    record("print_has_no_sand", not sand_in_print,
           "sand is not a printed part", names=sand_in_print)

    off_bed = {name: round(m.bounding_box()[2], 6) for name, m in printable.items()
               if abs(m.bounding_box()[2]) > 0.001}
    record("print_parts_on_z0", not off_bed,
           "every print-layout solid starts at Z=0" if not off_bed else str(off_bed))

    print_names = list(printable)
    collisions = []
    for a_name, b_name in itertools.combinations(print_names, 2):
        a, b = printable[a_name], printable[b_name]
        ba, bb = a.bounding_box(), b.bounding_box()
        if not all(ba[i] < bb[i + 3] - 1e-6 and bb[i] < ba[i + 3] - 1e-6
                   for i in range(3)):
            continue
        value = overlap_volume(a, b)
        if value > 0.01:
            collisions.append({"a": a_name, "b": b_name,
                               "volume_mm3": round(value, 4)})
    record("print_layout_has_no_part_collisions", not collisions,
           "no pair of print-layout solids intersects" if not collisions
           else f"{len(collisions)} intersections", collisions=collisions)

    for suffix in ("5min", "1min"):
        for side in ("yellow", "pink"):
            name = f"plate_{side}_partition_{suffix}"
            record(f"print_contains_{name}", name in printable,
                   f"{name} present" if name in printable else "missing")

    # Live Forma parameters must rebuild both the slot geometry and the print
    # placement.  This catches decorative sliders that do not drive CAD.
    changed_print = load("print", overrides={
        "partition_t": 2.2, "slot_w": 0.8, "slot_l": 10.0,
        "slot_w_1min": 1.4, "slot_l_1min": 6.0,
    })
    changed = {s.name: s.manifold for s in changed_print.visible_solids()}
    changed_off_bed = {n: round(m.bounding_box()[2], 5)
                       for n, m in changed.items()
                       if abs(m.bounding_box()[2]) > 0.001}
    record("live_parameters_keep_print_on_z0", not changed_off_bed,
           "parameter override keeps all print parts on Z=0"
           if not changed_off_bed else str(changed_off_bed))
    for suffix in ("5min", "1min"):
        name = f"plate_yellow_partition_{suffix}"
        before = printable[name].volume()
        after = changed[name].volume()
        record(f"live_slot_parameters_{suffix}", abs(after - before) > 1.0,
               f"partition volume {before:.3f} -> {after:.3f} mm^3",
               before_mm3=before, after_mm3=after)

    # Major assembly intersections are expected only at thread-forming fits and
    # screw engagements.  Any new pair is reported for review.
    allowed_prefixes = (
        ("front_shell", "cap_screw_"), ("rear_shell", "cap_screw_"),
        ("rear_shell", "housing_screw_"), ("stand", "clip_screw_"),
        ("yellow_tray", "yellow_cover_screw_"),
        ("pink_tray", "pink_cover_screw_"),
    )
    unexpected = []
    assembly_names = list(assembly)
    for a_name, b_name in itertools.combinations(assembly_names, 2):
        a, b = assembly[a_name], assembly[b_name]
        ba, bb = a.bounding_box(), b.bounding_box()
        if not all(ba[i] < bb[i + 3] - 1e-6 and bb[i] < ba[i + 3] - 1e-6
                   for i in range(3)):
            continue
        value = overlap_volume(a, b)
        if value <= 0.01:
            continue
        pair = (a_name, b_name)
        allowed = any(
            (a_name == p or a_name.startswith(p)) and
            (b_name == q or b_name.startswith(q)) or
            (b_name == p or b_name.startswith(p)) and
            (a_name == q or a_name.startswith(q))
            for p, q in allowed_prefixes
        )
        if not allowed:
            unexpected.append({"a": a_name, "b": b_name,
                               "volume_mm3": round(value, 4)})
    record("no_unexpected_assembly_intersections", not unexpected,
           "only documented thread-fit engagements intersect"
           if not unexpected else f"{len(unexpected)} unexpected pairs",
           intersections=unexpected)

    overall = [0.0] * 6
    for index in range(3):
        overall[index] = min(m.bounding_box()[index] for m in assembly.values())
        overall[index + 3] = max(m.bounding_box()[index + 3]
                                 for m in assembly.values())
    plastic_volume = sum(m.volume() for n, m in assembly.items()
                         if "sand" not in n) / 1000.0

    report = {
        "ok": all(item["pass"] for item in checks),
        "scope": "CAD geometry only; unprinted and uncalibrated",
        "files": {name: str(path.relative_to(ROOT)) for name, path in FILES.items()},
        "checks": checks,
        "assembly": {
            "overall_bbox_mm": [round(v, 4) for v in overall],
            "overall_size_mm": [round(overall[i + 3] - overall[i], 4)
                                for i in range(3)],
            "sum_of_printed_part_volumes_cm3": round(plastic_volume, 3),
            "conditional_sand_volume_per_cassette_cm3": round(sand_volume, 3),
            "starting_fill_g_per_cassette": 42,
            "implied_bulk_density_g_cm3": round(42.0 / sand_volume, 3),
            "parts": part_records(solids["assembly"]),
        },
        "not_verified": [
            "1-minute and 5-minute flow targets",
            "sand leakage and long-term seal durability",
            "clear PETG optical quality",
            "printed thread strength and flip-cycle fatigue",
            "slicer-specific supports, warping and dimensional fit",
        ],
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    for item in checks:
        print(("PASS" if item["pass"] else "FAIL"), item["check"],
              "—", item["detail"])
    print(f"Report: {REPORT.relative_to(ROOT)}")
    print(f"{sum(item['pass'] for item in checks)}/{len(checks)} checks passed")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
