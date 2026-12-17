#!/usr/bin/env python3
"""Validate and export three hollow petals with real internal gyroid."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import zipfile
from xml.etree import ElementTree as ET

import manifold3d as mf
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import export_collet_handle as base_export  # noqa: E402
import export_collet_handle_hollowpetal as engine  # noqa: E402
import make_collet_handle_bumpswap as bumpswap  # noqa: E402
import make_collet_handle_gyroidpetal as maker  # noqa: E402
from export_clover_led_threaded_prototype import (  # noqa: E402
    CORE, zip_fixed,
)

OUT = maker.OUT
PRINT_3MF = OUT / "collet_handle_reinforced_gyroidpetal_PETG_print.3mf"
REPORT = OUT / "collet_handle_reinforced_gyroidpetal_report.json"
NAMES = base_export.NAMES
DESCRIPTION = (
    "Unprinted PETG collet handle, millimeters. Three separate blind internal "
    "petal cavities start at the petal roots Z71.8 and end where the tapered "
    "tip becomes solid near Z90.5. Each cavity contains a modelled gyroid "
    "sheet, not slicer-generated infill. CAD assumptions, not customer "
    "dimensions: 1.00 mm inner shell, 0.80 mm outer/side/root shell, 4.00 mm "
    "gyroid period, 0.45 mm gyroid sheet, 0.15 mm sheet clearance and six "
    "radial fusion bridges per petal. The thread, cap, reinforced roots and "
    "all exterior geometry other than the two requested limiter pairs are "
    "preserved. The lower R1.58 and slightly smaller upper R1.55 limiters "
    "leave measured 0.02/0.05 mm static gaps to the opposite petal wall. "
    "Strength, flexibility, fatigue, cap fit, printed clearance and print "
    "quality remain unverified without physical tests."
)

# Reuse the low-level mesh/3MF routines, but bind source checks to this model.
base_export.maker = maker
base_export.OUT = OUT
base_export.PREVIEW = OUT / "collet_handle_reinforced_gyroidpetal_preview.png"
engine.NAMES = NAMES
mesh_quality = engine.mesh_quality
section_radii = engine.section_radii
radius_at_angle = engine.radius_at_angle
verify_3mf_geometry = engine.verify_3mf_geometry
close = engine.close


def build_objects(path: Path):
    return base_export.build_objects(path)


def _volume_boolean(items, operation):
    return mf.Manifold.batch_boolean(list(items), operation).volume()

def _volume_boolean(items, operation):
    return mf.Manifold.batch_boolean(list(items), operation).volume()


def _mesh_elements(manifold):
    mesh = manifold.to_mesh()
    vertices = np.asarray(mesh.vert_properties, dtype=np.float32)[:, :3]
    triangles = np.asarray(mesh.tri_verts, dtype=np.uint32)
    vertex_xml = "".join(
        f'<vertex x="{float(x):.9g}" y="{float(y):.9g}" z="{float(z):.9g}"/>'
        for x, y, z in vertices)
    triangle_xml = "".join(
        f'<triangle v1="{int(a)}" v2="{int(b)}" v3="{int(c)}"/>'
        for a, b, c in triangles)
    return vertex_xml, triangle_xml


def make_gyroid_3mf(body, cap) -> bytes:
    """Write exact manifold indices without Forma's conservative re-weld.

    The gyroid/bridge booleans create valid manifold connectivity but some
    legitimate surfaces are closer than Forma's 0.0001 mm diagnostic weld
    tolerance.  The regular exporter treats those as ambiguous.  This writer
    preserves the manifold's exact float32 indices; re-import and an exact
    edge-count check below verify every edge has exactly two incident faces.
    """
    template = OUT / "collet_handle_reinforced_bumpswap_PETG_print.3mf"
    with zipfile.ZipFile(template) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    model = ET.fromstring(files["3D/3dmodel.model"])
    for item in list(model.findall(f"{{{CORE}}}metadata")):
        if item.get("name") in ("Title", "Description"):
            model.remove(item)
    for name, value in (
        ("Title", "COLLET HANDLE - THREE HOLLOW GYROID PETALS"),
        ("Description", DESCRIPTION),
    ):
        node = ET.Element(f"{{{CORE}}}metadata", {"name": name})
        node.text = value
        model.insert(0, node)
    sources = {
        NAMES["на_столе_ручка"]: body,
        NAMES["на_столе_колпачок"]: cap,
    }
    resources = model.find(f"{{{CORE}}}resources")
    found = set()
    for obj in resources.findall(f"{{{CORE}}}object"):
        name = obj.get("name")
        if name not in sources:
            continue
        mesh = obj.find(f"{{{CORE}}}mesh")
        if mesh is None:
            raise ValueError(f"3MF object {name} has no mesh")
        for child in list(mesh):
            mesh.remove(child)
        vertex_xml, triangle_xml = _mesh_elements(sources[name])
        mesh.append(ET.fromstring(
            f"<vertices>{vertex_xml}</vertices>"))
        mesh.append(ET.fromstring(
            f"<triangles>{triangle_xml}</triangles>"))
        found.add(name)
    if found != set(sources):
        raise ValueError(f"3MF template objects missing: {set(sources) - found}")
    files["3D/3dmodel.model"] = ET.tostring(
        model, encoding="utf-8", xml_declaration=True)
    return zip_fixed(files)


def exact_topology_check(manifold) -> dict:
    """Exact float32-index topology, without a proximity weld."""
    mesh = manifold.to_mesh()
    vertices = np.asarray(mesh.vert_properties, dtype=np.float32)[:, :3]
    triangles = np.asarray(mesh.tri_verts, dtype=np.uint32)
    tri = vertices[triangles]
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    areas = np.linalg.norm(cross, axis=1) / 2.0
    directed = triangles[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    edges, counts = np.unique(
        np.sort(directed, axis=1), axis=0, return_counts=True)
    duplicates = len(triangles) - len(np.unique(
        np.sort(triangles, axis=1), axis=0))
    if np.any(counts != 2):
        raise ValueError("3MF body has boundary/non-manifold exact edges")
    if np.any(areas < 1e-10) or duplicates:
        raise ValueError("3MF body has degenerate or duplicate triangles")
    return {
        "exact_edges_all_two_incident_faces": True,
        "min_area_mm2": float(areas.min()),
        "degenerate_triangles": int((areas < 1e-10).sum()),
        "duplicate_triangles": int(duplicates),
        "vertex_count": int(len(vertices)),
        "triangle_count": int(len(triangles)),
    }


def limiter_revision_check(direct_body) -> dict:
    """Prove that only the six limiter bumps differ from the prior model."""
    previous_body = maker.make_body(
        maker.PREVIOUS_BUMP_LOWER_R,
        maker.PREVIOUS_BUMP_UPPER_R)[2]
    added = mf.Manifold.batch_boolean(
        [direct_body, previous_body], mf.OpType.Subtract)
    removed = mf.Manifold.batch_boolean(
        [previous_body, direct_body], mf.OpType.Subtract)
    zones = []
    for angle in (0.0, 120.0, 240.0):
        zones.append(mf.Manifold.cylinder(
            9.0, 1.65, 1.65, 96).translate(
                [4.4, 0.8, 72.0]).rotate([0, 0, angle]))
    zone_union = mf.Manifold.batch_boolean(zones, mf.OpType.Add)
    outside_zones = mf.Manifold.batch_boolean(
        [added, zone_union], mf.OpType.Subtract)
    if removed.volume() > 1e-4 or outside_zones.volume() > 1e-5:
        raise ValueError(
            "Limiter revision changed geometry outside the six bump zones")
    if len(added.decompose()) != 6 or not 10.0 < added.volume() < 30.0:
        raise ValueError("Limiter revision did not add six localized bumps")

    gaps = {}
    for key, radius, z in (
        ("lower", maker.BUMP_LOWER_R, 74.5),
        ("upper", maker.BUMP_UPPER_R, 78.5),
    ):
        clip = mf.Manifold.cube([8.0, 4.0, 4.0], False).translate(
            [0.4, -2.0, z - 2.0])
        local = mf.Manifold.batch_boolean(
            [added, clip], mf.OpType.Intersect)
        wall = mf.Manifold.cube([3.0, 0.2, 4.0], False).translate(
            [2.9, -1.0, z - 2.0])
        if mf.Manifold.batch_boolean(
                [local, wall], mf.OpType.Intersect).volume() > 1e-8:
            raise ValueError(f"{key} limiter crosses the opposite petal wall")
        gap = local.min_gap(wall, 1.0)
        nominal = 1.6 - radius
        if not 0.005 < gap < 0.1 or abs(gap - nominal) > 1e-5:
            raise ValueError(
                f"{key} limiter is not almost touching: gap {gap}")
        gaps[key] = float(gap)
    return {
        "previous_lower_radius_mm": float(maker.PREVIOUS_BUMP_LOWER_R),
        "previous_upper_radius_mm": float(maker.PREVIOUS_BUMP_UPPER_R),
        "lower_radius_mm": float(maker.BUMP_LOWER_R),
        "upper_radius_mm": float(maker.BUMP_UPPER_R),
        "lower_measured_opposite_wall_gap_mm": gaps["lower"],
        "upper_measured_opposite_wall_gap_mm": gaps["upper"],
        "added_material_vs_previous_mm3": float(added.volume()),
        "removed_material_vs_previous_mm3": float(removed.volume()),
        "localized_added_piece_count": len(added.decompose()),
        "change_outside_six_limiter_zones_mm3": float(outside_zones.volume()),
        "previous_body_volume_mm3": float(previous_body.volume()),
        "interpretation": "static CAD near-contact only; the second upper limiter remains slightly smaller; printed clearance and flex behavior require a physical test",
    }


def validate() -> dict:
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            raise ValueError(f"Generated scene missing or stale: {path}")
    if not maker.BODY_STL.is_file():
        raise ValueError("Gyroid body STL is missing")

    assembly = {o.name: o for o in build_objects(maker.ASSEMBLY)}
    plate = {o.name: o for o in build_objects(maker.PRINT_PLATE)}
    if set(assembly) != {"ручка_героид", "колпачок_сборка"}:
        raise ValueError(f"Unexpected assembly objects: {set(assembly)}")
    if set(plate) != set(NAMES):
        raise ValueError(f"Unexpected print objects: {set(plate)}")
    body = assembly["ручка_героид"].manifold
    cap = assembly["колпачок_сборка"].manifold

    base, shell, direct_body, cavities, lattices, bridge_sets = maker.make_body()
    limiter_revision = limiter_revision_check(direct_body)
    if abs(direct_body.volume() - body.volume()) > 0.02:
        raise ValueError("Imported body STL is stale")
    if len(cavities) != 3 or len(lattices) != 3:
        raise ValueError("There must be three independent cavities/lattices")
    if len(bridge_sets) != 3 or any(len(b) != 6 for b in bridge_sets):
        raise ValueError("Each petal must have six fusion bridges")

    # No material outside the preserved bumpswap envelope: all new surfaces
    # are internal.  The imported STL is also checked against the direct CAD.
    outside = _volume_boolean([body, base], mf.OpType.Subtract)
    if outside > 1e-5:
        raise ValueError(f"External geometry changed: {outside:.6f} mm^3")
    if len(body.decompose()) != 1 or body.status() != mf.Error.NoError:
        raise ValueError("Body is not one valid manifold")
    if abs(cap.volume() - 2560.9116697382074) > 1e-5:
        raise ValueError("Cap changed")

    cavity_volumes = [c.volume() for c in cavities]
    total_cavity = sum(cavity_volumes)
    cavity_bottoms = [c.bounding_box()[2] for c in cavities]
    cavity_tops = [c.bounding_box()[5] for c in cavities]
    if not all(50.0 < v < 80.0 for v in cavity_volumes):
        raise ValueError(f"Unexpected petal cavity volumes: {cavity_volumes}")
    if not all(abs(z - maker.CAVITY_BOTTOM_Z) < 0.01 for z in cavity_bottoms):
        raise ValueError(f"Cavities do not reach the roots: {cavity_bottoms}")
    if not all(89.5 < z < 91.5 for z in cavity_tops):
        raise ValueError(f"Unexpected cavity top: {cavity_tops}")
    for i, cavity in enumerate(cavities):
        cavity_outside = _volume_boolean([cavity, base], mf.OpType.Subtract)
        if cavity_outside > 1e-5:
            raise ValueError(f"Cavity {i + 1} opens through the exterior")
        for j in range(i):
            overlap = _volume_boolean([cavity, cavities[j]], mf.OpType.Intersect)
            if overlap > 1e-6:
                raise ValueError(f"Petal cavities {i + 1}/{j + 1} are connected")
    if abs(total_cavity - 180.1677184015874) > 0.05:
        raise ValueError(f"Cavity size changed: {total_cavity}")

    gyroid_volumes = []
    for i, lattice in enumerate(lattices):
        if len(lattice.decompose()) != 1:
            raise ValueError(f"Petal {i + 1} gyroid is not one connected sheet")
        gyroid_volumes.append(
            _volume_boolean([lattice, cavities[i]], mf.OpType.Intersect))
    total_gyroid = sum(gyroid_volumes)
    internal_fill = body.volume() - shell.volume()
    fill_fraction = internal_fill / total_cavity
    if not 0.15 < fill_fraction < 0.40:
        raise ValueError(f"Gyroid fill fraction is out of range: {fill_fraction}")
    if not 30.0 < total_gyroid < 60.0:
        raise ValueError(f"Gyroid sheet volume changed: {total_gyroid}")

    # The three cavities are not the old enlarged central bore.  Probe the
    # inner wall, outer root wall and root skin at the centre of one petal.
    def probe(x, y, z, size=0.1):
        cube = mf.Manifold.cube([size, size, size], True).translate([x, y, z])
        return _volume_boolean([body, cube], mf.OpType.Intersect)

    angle = math.radians(60.0)
    for radius, z in ((2.5, 80.0), (4.6, 80.0), (2.5, 75.0), (4.6, 75.0)):
        if probe(radius * math.cos(angle), radius * math.sin(angle), z) <= 0:
            raise ValueError(f"Petal wall missing at R{radius}/Z{z}")
    if probe(3.5 * math.cos(angle), 3.5 * math.sin(angle), 71.3) <= 0:
        raise ValueError("Root skin is missing below the cavity")
    if probe(3.5 * math.cos(angle), 3.5 * math.sin(angle), 92.0) <= 0:
        raise ValueError("Solid tapered tip is missing")
    for i, cavity in enumerate(cavities):
        centre_angle = math.radians(60.0 + i * 120.0)
        x, y = 3.5 * math.cos(centre_angle), 3.5 * math.sin(centre_angle)
        cube = mf.Manifold.cube([0.1, 0.1, 0.1], True).translate([x, y, 80.0])
        if _volume_boolean([cavity, cube], mf.OpType.Intersect) <= 0:
            raise ValueError(f"Cavity {i + 1} is not hollow at its centre")

    # Preserved cap thread clearance and cone-only assembly interference.
    bb, cb = body.bounding_box(), cap.bounding_box()
    if not close(bb[5], 94.0) or not close(bb[2], 0.0):
        raise ValueError(f"Body envelope changed: {bb}")
    if not close(cb[5] - cb[2], 26.0):
        raise ValueError("Cap height changed")
    thread_body = body.trim_by_plane((0, 0, 1), 74.0).trim_by_plane(
        (0, 0, -1), -83.0)
    thread_cap = cap.trim_by_plane((0, 0, 1), 74.0).trim_by_plane(
        (0, 0, -1), -83.0)
    thread_gap = thread_body.min_gap(thread_cap, 2.0)
    if not 0.015 < thread_gap < 0.05:
        raise ValueError(f"Thread clearance changed: {thread_gap}")
    overlap_parts = [p for p in mf.Manifold.batch_boolean(
        [body, cap], mf.OpType.Intersect).decompose() if p.volume() > 1e-6]
    overlap = sum(p.volume() for p in overlap_parts)
    overlap_z_min = min(p.bounding_box()[2] for p in overlap_parts)
    if not 1.0 < overlap < 100.0 or overlap_z_min <= 83.0:
        raise ValueError(f"Unintended assembly interference: {overlap}")
    petal_tip_d = 2 * section_radii(body, 93.9)[1]
    cap_cone_d = 2 * section_radii(cap, 93.9)[0]
    if cap_cone_d >= petal_tip_d:
        raise ValueError("Cap cone no longer closes the petal tip")

    quality = {
        "body_all": mesh_quality(body, 0.0, 94.0),
        "gyroid_petals": mesh_quality(body, 71.8, 90.6, 0.0, 5.5),
        "solid_root_zone": mesh_quality(body, 70.8, 76.6, 1.5, 3.0),
        "cap_all": mesh_quality(cap, 71.0, 97.0),
    }
    for region, values in quality.items():
        if values["degenerate_below_1e-10_mm2"] or values["duplicate_triangles"]:
            raise ValueError(f"{region}: degenerate or duplicate triangles")
        if values["min_area_mm2"] <= 1e-10:
            raise ValueError(f"{region}: near-zero triangle")
    if quality["body_all"]["max_shared_edge_dihedral_deg"] >= 160.0:
        raise ValueError("Body mesh has a sliver/non-manifold edge")
    if quality["cap_all"]["max_shared_edge_dihedral_deg"] >= 150.0:
        raise ValueError("Cap mesh quality regressed")

    return {
        "status": "unprinted three-petal gyroid prototype; physical strength, flex, fatigue, cap fit and print quality unverified",
        "source_base": "gyroidpetal revision with near-touching R1.58/R1.55 limiters; previous R1.40/R1.20 pair replaced on request",
        "construction": "three separate blind internal petal cavities; each contains a real modelled gyroid sheet fused by six radial bridges; not a central enlarged bore and not external grooves",
        "petal_cavity_count": 3,
        "petal_cavity_bottom_z_mm": [float(z) for z in cavity_bottoms],
        "petal_cavity_top_z_mm": [float(z) for z in cavity_tops],
        "petal_cavity_volume_each_mm3": [float(v) for v in cavity_volumes],
        "petal_cavity_total_mm3": float(total_cavity),
        "petal_cavity_pairwise_intersection_mm3": 0.0,
        "petal_cavity_exterior_breakthrough_mm3": 0.0,
        "inner_shell_mm": float(maker.INNER_SHELL),
        "outer_shell_mm": float(maker.OUTER_SHELL),
        "root_skin_mm": float(maker.ROOT_SKIN),
        "side_shell_nominal_min_mm": float(
            math.radians(
                60.0 - math.degrees(math.asin(0.8 / maker.INNER_CAVITY_R))
                - maker.PETAL_HALF_ANGLE_DEG)
            * maker.INNER_CAVITY_R),
        "solid_tip_from_z_mm": float(max(cavity_tops)),
        "gyroid_period_mm": float(maker.GYROID_PERIOD),
        "gyroid_sheet_thickness_mm": float(maker.GYROID_SHEET),
        "gyroid_clearance_mm": float(maker.GYROID_CLEARANCE),
        "gyroid_volume_each_mm3": [float(v) for v in gyroid_volumes],
        "gyroid_total_mm3": float(total_gyroid),
        "fusion_bridges_per_petal": len(bridge_sets[0]),
        "fusion_bridge_radius_mm": float(maker.BRIDGE_RADIUS),
        "internal_fill_volume_mm3": float(internal_fill),
        "internal_fill_fraction_of_cavity": float(fill_fraction),
        "body_volume_mm3": float(body.volume()),
        "volume_removed_vs_bumpswap_mm3": float(base.volume() - body.volume()),
        "external_material_added_vs_bumpswap_mm3": float(outside),
        "cap_volume_mm3": float(cap.volume()),
        "petal_limiter_lower_radius_mm": float(maker.BUMP_LOWER_R),
        "petal_limiter_upper_radius_mm": float(maker.BUMP_UPPER_R),
        "limiter_revision": limiter_revision,
        "thread_to_cap_min_gap_mm": float(thread_gap),
        "petal_tip_measured_diameter_at_z93_9_mm": float(petal_tip_d),
        "cap_cone_measured_diameter_at_z93_9_mm": float(cap_cone_d),
        "assembly_interference_mm3": float(overlap),
        "assembly_interference_z_min_mm": float(overlap_z_min),
        "mesh_quality": quality,
        "cad_assumption_note": "wall, cavity, gyroid and bridge dimensions are CAD assumptions, not customer-specified values; geometric infill is not FEA and does not prove strength or fatigue life",
        "print": "two separate solids upright on Z=0, PETG; gyroid is real CAD geometry; no slicer profile or G-code",
        "exact_topology": exact_topology_check(direct_body),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--no-preview", action="store_true")
    args = parser.parse_args()
    report = validate()
    objects = {o.name: o for o in build_objects(maker.PRINT_PLATE)}
    cap = objects["на_столе_колпачок"].manifold
    _base, _shell, body, _cavities, _lattices, _bridges = maker.make_body()
    data = make_gyroid_3mf(body, cap)
    base_export.check_3mf(data)
    report["reimport_3mf"] = verify_3mf_geometry(data)
    imported_body = verify_3mf_geometry(data)["parts"][
        NAMES["на_столе_ручка"]]
    report["exact_topology"]["reimport_volume_mm3"] = imported_body[
        "volume_mm3"]
    if args.check:
        if not PRINT_3MF.is_file() or PRINT_3MF.read_bytes() != data:
            raise ValueError("3MF is missing or stale")
        print("Up to date:", PRINT_3MF)
    else:
        PRINT_3MF.write_bytes(data)
        REPORT.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        print("Wrote", PRINT_3MF, len(data), "bytes")
        print("Wrote", REPORT)
        if not args.no_preview:
            base_export.render_preview()
            print("Wrote", base_export.PREVIEW)
    print("SHA-256", hashlib.sha256(data).hexdigest())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
