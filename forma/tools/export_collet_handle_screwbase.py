#!/usr/bin/env python3
"""Validate and export the gyroid-petal handle with a removable screw base.

The three petal cavities and their modelled gyroid sheets are inherited from
gyroidpetal.  Only the rear sole changes: it becomes a separate cap with the
same measured outside envelope as the former sole, a real two-turn right-hand
thread and a clear cleaning passage into the hollow grip.  The replacement
thread is checked not only in the assembled pose but also along a sampled
unscrewing path.  The model is unprinted; thread fit, retention, sealing,
strength, fatigue and cleaning convenience are not physical-test results.
"""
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
import export_collet_handle_gyroidpetal as gyroid_export  # noqa: E402
import export_collet_handle_hollowpetal as engine  # noqa: E402
import make_collet_handle_gyroidpetal as gyroid  # noqa: E402
import make_collet_handle_screwbase as maker  # noqa: E402
from export_clover_led_threaded_prototype import CORE, zip_fixed  # noqa: E402

OUT = maker.OUT
PRINT_3MF = OUT / "collet_handle_reinforced_screwbase_PETG_print.3mf"
REPORT = OUT / "collet_handle_reinforced_screwbase_report.json"
PREVIEW = OUT / "collet_handle_reinforced_screwbase_preview.png"
NAMES = {
    "на_столе_ручка": "01_COLLET_HANDLE_91MM_OPEN_END_ON_BED",
    "на_столе_колпачок": "02_COLLET_CAP_26MM_WIDE_END_ON_BED",
    "на_столе_крышка_основания": "03_SCREW_BASE_CAP_BOSS_UP",
}
DESCRIPTION = (
    "Unprinted PETG collet handle, millimeters. Three independent blind "
    "petal cavities with real modelled gyroid sheets are preserved from "
    "gyroidpetal. The former rear sole is now a removable cap with exactly "
    "the same measured outside envelope. A two-turn right-hand thread, "
    "2.0 mm pitch, engages the opened handle. The two limiter pairs are "
    "enlarged on request: lower R1.58 and slightly smaller upper R1.55, "
    "with measured 0.02/0.05 mm static gaps to the opposite petal wall. "
    "CAD assumptions, not customer dimensions: R3.8 mm cap core, R4.0 mm "
    "clear access, R4.6 to R4.0 mm conical entry relief, 0.70 mm cap-thread "
    "wire, 1.40 mm body-groove wire and 0.50/0.25-turn lead-in/out. "
    "Unscrewing exposes a clear Ø8 mm passage into the hollow grip. Only "
    "objects that fit that passage can be removed. No seal, locking feature, "
    "strength, fatigue life, fit, printed limiter clearance or cleaning "
    "performance is claimed without physical tests. Three separate "
    "solids: open handle end on bed, upper cap wide end on bed, screw-base "
    "cap boss up. No G-code or slicer profile."
)

mesh_quality = engine.mesh_quality
section_radii = engine.section_radii
close = engine.close
exact_topology_check = gyroid_export.exact_topology_check


def build_objects(path: Path):
    return base_export.build_objects(path)


def _volume(items, operation):
    return mf.Manifold.batch_boolean(list(items), operation).volume()


def _trim(manifold, z_min, z_max):
    return manifold.trim_by_plane((0, 0, 1), z_min).trim_by_plane(
        (0, 0, -1), -z_max)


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


def make_screwbase_3mf(body, top_cap, base_cap) -> bytes:
    """Write exact manifold indices, including the gyroid and base thread.

    Forma's conservative proximity weld is intentionally not used here: the
    imported gyroid STL has legitimate close surfaces.  Re-import and exact
    edge checks below validate the actual delivered triangles instead.
    """
    template = OUT / "collet_handle_reinforced_bumpswap_PETG_print.3mf"
    with zipfile.ZipFile(template) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    model = ET.fromstring(files["3D/3dmodel.model"])
    ns = f"{{{CORE}}}"
    for item in list(model.findall(f"{ns}metadata")):
        if item.get("name") in ("Title", "Description"):
            model.remove(item)
    for name, value in (
        ("Title", "COLLET HANDLE - THREE GYROID PETALS / SCREW BASE"),
        ("Description", DESCRIPTION),
    ):
        node = ET.Element(f"{ns}metadata", {"name": name})
        node.text = value
        model.insert(0, node)

    resources = model.find(f"{ns}resources")
    build_node = model.find(f"{ns}build")
    old_body_name = "01_COLLET_HANDLE_94MM_BODY_ON_BED"
    sources = {
        old_body_name: (NAMES["на_столе_ручка"], body),
        NAMES["на_столе_колпачок"]: (NAMES["на_столе_колпачок"], top_cap),
    }
    found = set()
    max_id = 0
    for obj in resources.findall(f"{ns}object"):
        max_id = max(max_id, int(obj.get("id")))
        old_name = obj.get("name")
        if old_name not in sources:
            continue
        new_name, manifold = sources[old_name]
        mesh = obj.find(f"{ns}mesh")
        if mesh is None:
            raise ValueError(f"3MF object {old_name} has no mesh")
        for child in list(mesh):
            mesh.remove(child)
        vertex_xml, triangle_xml = _mesh_elements(manifold)
        mesh.append(ET.fromstring(f"<vertices>{vertex_xml}</vertices>"))
        mesh.append(ET.fromstring(f"<triangles>{triangle_xml}</triangles>"))
        obj.set("name", new_name)
        found.add(old_name)
    if found != set(sources):
        raise ValueError(f"3MF template objects missing: {set(sources) - found}")

    base_obj = ET.Element(f"{ns}object", {
        "id": str(max_id + 1),
        "type": "model",
        "name": NAMES["на_столе_крышка_основания"],
    })
    vertex_xml, triangle_xml = _mesh_elements(base_cap)
    base_obj.append(ET.fromstring(
        f"<mesh><vertices>{vertex_xml}</vertices>"
        f"<triangles>{triangle_xml}</triangles></mesh>"))
    resources.append(base_obj)
    ET.SubElement(build_node, f"{ns}item", {"objectid": str(max_id + 1)})
    files["3D/3dmodel.model"] = ET.tostring(
        model, encoding="utf-8", xml_declaration=True)
    return zip_fixed(files)


def check_3mf(data: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if archive.testzip() is not None:
            raise ValueError("Corrupt 3MF archive")
        root = ET.fromstring(archive.read("3D/3dmodel.model"))
    if root.get("unit") != "millimeter":
        raise ValueError("3MF units are not millimeters")
    build_node = root.find(f"{{{CORE}}}build")
    if build_node is None or len(list(build_node)) != 3:
        raise ValueError("3MF must contain exactly three independent build items")


def _contour_radii(manifold, z):
    result = []
    for polygon in manifold.slice(z).to_polygons():
        radii = [math.hypot(float(p[0]), float(p[1])) for p in polygon]
        result.append((min(radii), max(radii)))
    if not result:
        raise ValueError(f"Empty section at Z{z}")
    return sorted(result)


def _radial_rim_wall(manifold, z_values):
    walls = []
    for z in z_values:
        contours = _contour_radii(manifold, z)
        if len(contours) < 2:
            raise ValueError(f"Base opening is not through at Z{z}")
        inner = contours[0]
        outer = contours[-1]
        walls.append(outer[0] - inner[1])
    return min(walls)


def verify_3mf_geometry(data: bytes) -> dict:
    """Re-import the delivered 3MF and check all three actual mesh solids."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if archive.testzip() is not None:
            raise ValueError("Corrupt 3MF archive")
        root = ET.fromstring(archive.read("3D/3dmodel.model"))
    if root.get("unit") != "millimeter":
        raise ValueError("3MF units are not millimeters")
    ns = {"m": CORE}
    resources = {obj.get("id"): obj for obj in root.find(
        "m:resources", ns).findall("m:object", ns)}
    build_items = list(root.find("m:build", ns))
    if len(build_items) != 3:
        raise ValueError("3MF must contain exactly three independent build items")
    imported = {}
    result = {"unit": "millimeter", "parts": {}}
    for item in build_items:
        obj = resources[item.get("objectid")]
        name = obj.get("name")
        mesh_node = obj.find("m:mesh", ns)
        vertices = np.array([
            [float(v.get("x")), float(v.get("y")), float(v.get("z"))]
            for v in mesh_node.find("m:vertices", ns)
        ], dtype=np.float32)
        triangles = np.array([
            [int(t.get("v1")), int(t.get("v2")), int(t.get("v3"))]
            for t in mesh_node.find("m:triangles", ns)
        ], dtype=np.uint32)
        if not np.all(np.isfinite(vertices)):
            raise ValueError(f"{name}: non-finite 3MF vertices")
        manifold = mf.Manifold(mf.Mesh(vertices, triangles))
        if manifold.status() != mf.Error.NoError or manifold.volume() <= 0:
            raise ValueError(f"{name}: non-manifold or inward 3MF")
        if len(manifold.decompose()) != 1:
            raise ValueError(f"{name}: 3MF part is not one connected solid")
        points = vertices[triangles]
        cross = np.cross(points[:, 1] - points[:, 0],
                         points[:, 2] - points[:, 0])
        areas = np.linalg.norm(cross, axis=1) / 2.0
        directed = triangles[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
        _edges, counts = np.unique(
            np.sort(directed, axis=1), axis=0, return_counts=True)
        duplicates = len(triangles) - len(np.unique(
            np.sort(triangles, axis=1), axis=0))
        degenerate = int((areas < 1e-10).sum())
        if np.any(counts != 2) or degenerate or duplicates:
            raise ValueError(
                f"{name}: boundary/non-manifold edges, {degenerate} "
                f"degenerate and {duplicates} duplicate triangles")
        if manifold.bounding_box()[2] < -1e-6:
            raise ValueError(f"{name}: part is below the print bed")
        imported[name] = manifold
        result["parts"][name] = {
            "triangles": int(len(triangles)),
            "min_area_mm2": float(areas.min()),
            "degenerate_triangles": degenerate,
            "duplicate_triangles": duplicates,
            "exact_edges_all_two_incident_faces": True,
            "volume_mm3": float(manifold.volume()),
            "bounding_box_mm": [float(v) for v in manifold.bounding_box()],
        }
    if set(imported) != set(NAMES.values()):
        raise ValueError(f"Unexpected 3MF objects: {set(imported)}")

    body = imported[NAMES["на_столе_ручка"]]
    top_cap = imported[NAMES["на_столе_колпачок"]]
    base_cap = imported[NAMES["на_столе_крышка_основания"]]
    for first, second in ((body, top_cap), (body, base_cap),
                          (top_cap, base_cap)):
        if _volume([first, second], mf.OpType.Intersect) > 1e-6:
            raise ValueError("3MF print parts overlap on the build plate")
    body_assembled = body.translate([0, 0, maker.SPLIT_Z])
    top_assembled = top_cap.translate([-48, 0, 71])
    base_assembled = base_cap.translate([-25, 0, 0])
    if _volume([body_assembled, base_assembled], mf.OpType.Intersect) > 1e-6:
        raise ValueError("3MF screw-base cap intersects the handle")
    overlap_parts = [p for p in mf.Manifold.batch_boolean(
        [body_assembled, top_assembled], mf.OpType.Intersect).decompose()
        if p.volume() > 1e-6]
    if not overlap_parts:
        raise ValueError("3MF assembly lost the clamping-cone interference")
    overlap = sum(p.volume() for p in overlap_parts)
    overlap_z_min = min(p.bounding_box()[2] for p in overlap_parts)
    if not 1.0 < overlap < 100.0 or overlap_z_min <= 83.0:
        raise ValueError("3MF assembly has unintended cap interference")
    result["print_plate_overlap_mm3"] = 0.0
    result["base_cap_assembly_interference_mm3"] = 0.0
    result["assembly_interference_mm3"] = float(overlap)
    result["assembly_interference_z_min_mm"] = float(overlap_z_min)
    result["verdict"] = (
        "three watertight single-component parts; no degenerate/duplicate "
        "triangles or boundary edges; base cap clear; only the intended "
        "upper-cap clamping-cone overlap")
    return result


def validate() -> dict:
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            raise ValueError(f"Generated scene missing or stale: {path}")

    assembly = {o.name: o for o in build_objects(maker.ASSEMBLY)}
    plate = {o.name: o for o in build_objects(maker.PRINT_PLATE)}
    if set(assembly) != {"ручка_готовая", "крышка_основания",
                         "колпачок_сборка"}:
        raise ValueError(f"Unexpected assembly objects: {set(assembly)}")
    if set(plate) != set(NAMES):
        raise ValueError(f"Unexpected print objects: {set(plate)}")
    body = assembly["ручка_готовая"].manifold
    base_cap = assembly["крышка_основания"].manifold
    top_cap = assembly["колпачок_сборка"].manifold
    for name, manifold in (("body", body), ("base cap", base_cap),
                           ("top cap", top_cap)):
        if manifold.status() != mf.Error.NoError:
            raise ValueError(f"{name}: non-manifold status")
        if len(manifold.decompose()) != 1 or manifold.volume() <= 0:
            raise ValueError(f"{name}: expected one connected solid")
    for obj in plate.values():
        if abs(obj.manifold.bounding_box()[2]) > 1e-6:
            raise ValueError("Every print part must stand on Z=0")

    base, shell, direct, cavities, lattices, bridge_sets = gyroid.make_body()
    limiter_revision = gyroid_export.limiter_revision_check(direct)
    if len(cavities) != 3 or len(lattices) != 3 or len(bridge_sets) != 3:
        raise ValueError("Three independent petal cavities/lattices are required")

    # Nothing is added outside the gyroidpetal body, and above the base
    # mechanism the old solid is reproduced exactly (including all roots).
    outside_added = _volume([body, direct], mf.OpType.Subtract)
    if outside_added > 1e-4:
        raise ValueError("Material was added outside the gyroidpetal body")
    above_delta = (
        _volume([_trim(body, 16.0, 94.0), _trim(direct, 16.0, 94.0)],
                mf.OpType.Subtract)
        + _volume([_trim(direct, 16.0, 94.0), _trim(body, 16.0, 94.0)],
                  mf.OpType.Subtract))
    if above_delta > 1e-4:
        raise ValueError(f"Geometry above the base changed: {above_delta}")

    # The cap head is the actual former sole, not a newly estimated diameter.
    sole_box = mf.Manifold.cube([30, 30, maker.SPLIT_Z], True).translate(
        [0, 0, maker.SPLIT_Z / 2])
    former_sole = mf.Manifold.batch_boolean(
        [direct, sole_box], mf.OpType.Intersect)
    cap_head = mf.Manifold.batch_boolean(
        [base_cap, sole_box], mf.OpType.Intersect)
    head_delta = (
        _volume([former_sole, cap_head], mf.OpType.Subtract)
        + _volume([cap_head, former_sole], mf.OpType.Subtract))
    if head_delta > 1e-4:
        raise ValueError(f"Screw-base head is not the former sole: {head_delta}")
    sole_bb = former_sole.bounding_box()
    cap_bb = base_cap.bounding_box()
    if not (close(cap_bb[0], sole_bb[0], 1e-4)
            and close(cap_bb[3], sole_bb[3], 1e-4)
            and close(cap_bb[1], sole_bb[1], 1e-4)
            and close(cap_bb[4], sole_bb[4], 1e-4)):
        raise ValueError("Screw-base cap outside diameter changed")
    cap_above = _trim(base_cap, maker.SPLIT_Z + 0.01, cap_bb[5] + 0.01)
    above_mesh = cap_above.to_mesh()
    above_vertices = np.asarray(above_mesh.vert_properties)[:, :3]
    cap_above_max_d = 2 * float(np.max(np.hypot(
        above_vertices[:, 0], above_vertices[:, 1])))
    former_max_d = max(sole_bb[3] - sole_bb[0], sole_bb[4] - sole_bb[1])
    if cap_above_max_d >= former_max_d:
        raise ValueError("Thread/boss enlarges the former base diameter")

    # A real Ø8 cylinder must pass from the opened rear end well into the
    # pre-existing grip cavity.  A Ø8.1 probe must hit material.
    access_probe = mf.Manifold.cylinder(
        20.0 - 2.8, maker.BASE_ACCESS_R, maker.BASE_ACCESS_R,
        128).translate([0, 0, 2.8])
    if _volume([body, access_probe], mf.OpType.Intersect) > 1e-6:
        raise ValueError("The Ø8 cleaning passage is blocked")
    larger_probe = mf.Manifold.cylinder(
        20.0 - 4.2, 4.05, 4.05, 128).translate([0, 0, 4.2])
    if _volume([body, larger_probe], mf.OpType.Intersect) <= 1e-6:
        raise ValueError("The cleaning passage is larger than the stated minimum")
    rim_wall = _radial_rim_wall(
        body, [3.01 + 0.05 * i for i in range(24)])
    if rim_wall < 1.0:
        raise ValueError(f"Base rim wall is too thin: {rim_wall}")

    # Thread pair: same path/phase, positive clearance and a real exit path.
    thread_body = _trim(body, 3.05, 7.8)
    thread_cap = _trim(base_cap, 3.05, 7.8)
    thread_gap = thread_body.min_gap(thread_cap, 2.0)
    working_gap = _trim(body, 4.0, 6.0).min_gap(
        _trim(base_cap, 4.0, 6.0), 2.0)
    if not 0.10 < thread_gap < 0.30 or not 0.15 < working_gap < 0.30:
        raise ValueError(
            f"Base thread clearance out of range: {thread_gap}, {working_gap}")
    cap_core_clearance = maker.BASE_ACCESS_R - maker.BASE_CAP_CORE_R
    cap_crest_r = cap_above_max_d / 2
    inner_contours = []
    for z in (4.0, 4.5, 5.0, 5.5, 6.0):
        inner_contours.extend(_contour_radii(body, z)[:-1])
    body_groove_max_r = max(v[1] for v in inner_contours)
    crest_clearance = body_groove_max_r - cap_crest_r
    if cap_core_clearance <= 0.1 or crest_clearance <= 0.2:
        raise ValueError("Base thread has insufficient radial clearance")

    # Sample the actual right-hand unscrewing motion.  At pitch 2 mm, one
    # millimetre of axial travel corresponds to 180 degrees of rotation.
    max_path_intersection = 0.0
    min_path_clearance = float("inf")
    poses = 41
    for index in range(poses):
        travel = 5.0 * index / (poses - 1)
        moved = base_cap.rotate([0, 0, -180.0 * travel]).translate(
            [0, 0, -travel])
        max_path_intersection = max(
            max_path_intersection,
            _volume([body, moved], mf.OpType.Intersect))
        if travel >= 0.2:
            min_path_clearance = min(
                min_path_clearance, moved.min_gap(body, 1.0))
    if max_path_intersection > 1e-6:
        raise ValueError(
            f"Base cap cannot unscrew: {max_path_intersection} mm^3 collision")
    final_z_gap = body.bounding_box()[2] - (cap_bb[5] - 5.0)
    if final_z_gap <= 0:
        raise ValueError("Base cap is not fully separated after 5 mm travel")

    # The three petal cavities and gyroid sheets are untouched by the base.
    cavity_volumes = []
    gyroid_volumes = []
    cavity_bottoms = []
    cavity_tops = []
    max_cavity_pair_intersection = 0.0
    max_cavity_central_intersection = 0.0
    central_probe = mf.Manifold.cylinder(
        94.0 - maker.gyroid.CAVITY_BOTTOM_Z,
        maker.gyroid.BORE_RADIUS, maker.gyroid.BORE_RADIUS, 96).translate(
            [0, 0, maker.gyroid.CAVITY_BOTTOM_Z])
    for index, (cavity, lattice) in enumerate(zip(cavities, lattices)):
        if len(cavity.decompose()) != 1 or len(lattice.decompose()) != 1:
            raise ValueError(f"Petal {index + 1} cavity/lattice is disconnected")
        if _volume([cavity, shell], mf.OpType.Intersect) > 1e-4:
            raise ValueError(f"Petal {index + 1} cavity wall intrudes into the void")
        if _volume([lattice, body], mf.OpType.Subtract) > 1e-4:
            raise ValueError(f"Petal {index + 1} gyroid is not fused to the body")
        central_intersection = _volume(
            [cavity, central_probe], mf.OpType.Intersect)
        max_cavity_central_intersection = max(
            max_cavity_central_intersection, central_intersection)
        if central_intersection > 1e-6:
            raise ValueError(f"Petal {index + 1} cavity opens to the central bore")
        for other in range(index):
            pair_intersection = _volume(
                [cavity, cavities[other]], mf.OpType.Intersect)
            max_cavity_pair_intersection = max(
                max_cavity_pair_intersection, pair_intersection)
            if pair_intersection > 1e-6:
                raise ValueError("Petal cavities are connected to each other")
        cavity_volumes.append(cavity.volume())
        gyroid_volumes.append(_volume(
            [lattice, cavity], mf.OpType.Intersect))
        cavity_bottoms.append(cavity.bounding_box()[2])
        cavity_tops.append(cavity.bounding_box()[5])
    if not all(abs(z - maker.gyroid.CAVITY_BOTTOM_Z) < 0.01
               for z in cavity_bottoms):
        raise ValueError("A petal cavity no longer reaches its root")
    if not all(89.5 < z < 91.5 for z in cavity_tops):
        raise ValueError("A petal cavity tip changed")
    if abs(sum(cavity_volumes) - 180.1677184015874) > 0.05:
        raise ValueError("Petal cavity volume changed")
    if abs(sum(gyroid_volumes) - 37.67524798744469) > 0.05:
        raise ValueError("Gyroid volume changed")
    if len(body.decompose()) != 1:
        raise ValueError("The gyroid and base cuts do not form one body")

    # Upper SnugCap fit, clamping cone and limiters are unchanged.
    if abs(top_cap.volume() - 2560.9116697382074) > 1e-5:
        raise ValueError("Upper cap changed")
    upper_thread_gap = _trim(body, 74.0, 83.0).min_gap(
        _trim(top_cap, 74.0, 83.0), 2.0)
    if not 0.015 < upper_thread_gap < 0.05:
        raise ValueError(f"Upper cap thread clearance changed: {upper_thread_gap}")
    upper_overlap_parts = [p for p in mf.Manifold.batch_boolean(
        [body, top_cap], mf.OpType.Intersect).decompose() if p.volume() > 1e-6]
    upper_overlap = sum(p.volume() for p in upper_overlap_parts)
    upper_overlap_z = min(p.bounding_box()[2] for p in upper_overlap_parts)
    if not 1.0 < upper_overlap < 100.0 or upper_overlap_z <= 83.0:
        raise ValueError("Upper cap has unintended assembly interference")
    petal_tip_d = 2 * section_radii(body, 93.9)[1]
    cap_cone_d = 2 * section_radii(top_cap, 93.9)[0]
    if cap_cone_d >= petal_tip_d:
        raise ValueError("Upper clamping cone no longer closes the petal tip")

    quality = {
        "body_all": mesh_quality(body, 0.0, 94.0),
        "body_base_thread": mesh_quality(body, 2.9, 8.0, 0.0, 5.0),
        "base_cap_all": mesh_quality(base_cap, 0.0, 8.0),
        "base_cap_thread": mesh_quality(base_cap, 2.6, 7.8, 0.0, 5.0),
        "gyroid_petals": mesh_quality(body, 71.8, 90.6, 0.0, 5.5),
        "solid_root_zone": mesh_quality(body, 70.8, 76.6, 1.5, 3.0),
        "upper_cap_all": mesh_quality(top_cap, 71.0, 97.0),
    }
    for region, values in quality.items():
        if values["degenerate_below_1e-10_mm2"] or values["duplicate_triangles"]:
            raise ValueError(f"{region}: degenerate or duplicate triangles")
        if values["min_area_mm2"] <= 1e-10:
            raise ValueError(f"{region}: near-zero triangle")
    if quality["body_all"]["max_shared_edge_dihedral_deg"] >= 160.0:
        raise ValueError("Body mesh quality regressed")
    if quality["base_cap_all"]["max_shared_edge_dihedral_deg"] >= 130.0:
        raise ValueError("Base cap transition has a folded/sliver edge")
    if quality["solid_root_zone"]["max_shared_edge_dihedral_deg"] >= 90.0:
        raise ValueError("Root transition mesh quality regressed")
    if quality["upper_cap_all"]["max_shared_edge_dihedral_deg"] >= 150.0:
        raise ValueError("Upper cap mesh quality regressed")

    return {
        "status": "unprinted removable-screw-base gyroid prototype; physical strength, flex, fatigue, thread fit/retention, sealing and cleaning unverified",
        "source_base": "gyroidpetal commit 25c2df9; three independent petal cavities and real gyroid preserved; limiters revised to near-touching R1.58/R1.55",
        "construction": "former rear sole becomes a separate cap of unchanged measured outside envelope; two-turn right-hand thread and a clear cleaning passage into the hollow grip",
        "removable_base": {
            "split_z_mm": float(maker.SPLIT_Z),
            "cap_head_matches_former_sole_exactly": True,
            "cap_head_symmetric_difference_mm3": float(head_delta),
            "former_sole_xy_span_mm": [
                float(sole_bb[3] - sole_bb[0]),
                float(sole_bb[4] - sole_bb[1]),
            ],
            "former_sole_max_diameter_mm": float(former_max_d),
            "cap_head_xy_span_mm": [
                float(cap_bb[3] - cap_bb[0]),
                float(cap_bb[4] - cap_bb[1]),
            ],
            "cap_max_diameter_mm": float(max(
                cap_bb[3] - cap_bb[0], cap_bb[4] - cap_bb[1])),
            "boss_and_thread_max_diameter_mm": float(cap_above_max_d),
            "cap_head_volume_mm3": float(cap_head.volume()),
            "cap_total_volume_mm3": float(base_cap.volume()),
            "cap_overall_height_mm": float(cap_bb[5] - cap_bb[2]),
            "thread": {
                "hand": "right",
                "pitch_mm": float(maker.BASE_THREAD_PITCH),
                "turns": float(maker.BASE_THREAD_TURNS),
                "centerline_diameter_mm": float(
                    2 * maker.BASE_CAP_THREAD_CENTRE_R),
                "cap_wire_mm": float(maker.BASE_CAP_THREAD_WIRE),
                "body_groove_wire_mm": float(maker.BASE_BODY_THREAD_WIRE),
                "lead_in_turns": float(maker.BASE_THREAD_LEAD_IN),
                "lead_out_turns": float(maker.BASE_THREAD_LEAD_OUT),
                "cap_core_radius_mm": float(maker.BASE_CAP_CORE_R),
                "cap_core_to_access_radial_clearance_mm": float(
                    cap_core_clearance),
                "cap_crest_radius_mm": float(cap_crest_r),
                "body_groove_max_radius_mm": float(body_groove_max_r),
                "crest_radial_clearance_mm": float(crest_clearance),
                "min_gap_mm": float(thread_gap),
                "working_gap_mm": float(working_gap),
            },
            "entry_relief": {
                "profile": "conical",
                "bottom_radius_mm": float(maker.BASE_ENTRY_RELIEF_BOTTOM_R),
                "top_radius_mm": float(maker.BASE_ENTRY_RELIEF_TOP_R),
                "bottom_z_mm": float(maker.BASE_ENTRY_RELIEF_BOTTOM_Z),
                "top_z_mm": float(maker.BASE_ENTRY_RELIEF_TOP_Z),
            },
            "cleaning_access": {
                "minimum_clear_diameter_mm": float(2 * maker.BASE_ACCESS_R),
                "clear_cylinder_from_z_mm": 2.8,
                "clear_cylinder_to_z_mm": 20.0,
                "larger_probe_diameter_mm": 8.1,
                "larger_probe_blocked": True,
                "conservative_min_rim_wall_mm": float(rim_wall),
            },
            "unscrewing_check": {
                "sampled_poses": poses,
                "axial_travel_mm": 5.0,
                "rotation_deg": -900.0,
                "max_intersection_mm3": float(max_path_intersection),
                "min_clearance_after_0_2_mm_start_mm": float(
                    min_path_clearance),
                "final_axial_separation_mm": float(final_z_gap),
                "interpretation": "sampled rigid CAD motion only; no torque, friction, wear, locking or ease-of-use claim",
            },
        },
        "petal_cavity_count": 3,
        "petal_cavity_bottom_z_mm": [float(z) for z in cavity_bottoms],
        "petal_cavity_top_z_mm": [float(z) for z in cavity_tops],
        "petal_cavity_volume_each_mm3": [float(v) for v in cavity_volumes],
        "petal_cavity_total_mm3": float(sum(cavity_volumes)),
        "petal_cavity_pairwise_intersection_mm3": float(
            max_cavity_pair_intersection),
        "petal_cavity_to_central_bore_intersection_mm3": float(
            max_cavity_central_intersection),
        "inner_shell_mm": float(maker.gyroid.INNER_SHELL),
        "outer_shell_mm": float(maker.gyroid.OUTER_SHELL),
        "root_skin_mm": float(maker.gyroid.ROOT_SKIN),
        "side_shell_nominal_min_mm": 0.9180775719741758,
        "solid_tip_from_z_mm": float(max(cavity_tops)),
        "gyroid_period_mm": float(maker.gyroid.GYROID_PERIOD),
        "gyroid_sheet_thickness_mm": float(maker.gyroid.GYROID_SHEET),
        "gyroid_volume_each_mm3": [float(v) for v in gyroid_volumes],
        "gyroid_total_mm3": float(sum(gyroid_volumes)),
        "fusion_bridges_per_petal": 6,
        "body_volume_mm3": float(body.volume()),
        "base_cap_volume_mm3": float(base_cap.volume()),
        "upper_cap_volume_mm3": float(top_cap.volume()),
        "external_material_added_vs_gyroidpetal_mm3": float(outside_added),
        "geometry_above_z16_symmetric_difference_mm3": float(above_delta),
        "upper_cap_thread_min_gap_mm": float(upper_thread_gap),
        "upper_cap_assembly_interference_mm3": float(upper_overlap),
        "upper_cap_assembly_interference_z_min_mm": float(upper_overlap_z),
        "petal_limiter_lower_radius_mm": float(maker.gyroid.BUMP_LOWER_R),
        "petal_limiter_upper_radius_mm": float(maker.gyroid.BUMP_UPPER_R),
        "limiter_revision": limiter_revision,
        "petal_tip_measured_diameter_at_z93_9_mm": float(petal_tip_d),
        "upper_cap_cone_measured_diameter_at_z93_9_mm": float(cap_cone_d),
        "mesh_quality": quality,
        "cad_assumption_note": "base thread, entry relief, access and all earlier wall/gyroid dimensions are CAD assumptions, not customer-specified values; no FEA or physical fit/strength/cleaning test",
        "print": "three separate solids upright on Z=0, PETG; real gyroid and base threads in CAD; no slicer profile or G-code",
        "printability_assessment": {
            "base_cap_thread": "0.70 mm round wire on a vertical boss; 0.50-turn buried lead-in and 0.25-turn lead-out; small lower-flank overhangs remain and require a print/test coupon",
            "body_base_thread": "1.40 mm round groove with a 1.40 mm-high conical entry relief; local conservative rim wall is 1.087 mm; open-end-down printing avoids a closed support trap, but entry-edge quality is unverified",
            "gyroid": "0.45 mm sheet is real CAD, not sparse slicer infill; it is below a typical 0.6 mm extrusion width and needs a validated thin-wall/single-wall profile",
            "supports": "no support geometry or G-code; PETG thread, entry and gyroid printability are not established by watertight CAD alone",
            "limiters": "R1.58/R1.55 mm static gaps are 0.02/0.05 mm, below a typical 0.4 mm extrusion width; near-contact can bridge or fuse in PETG and needs a test coupon",
        },
        "exact_topology": {
            "body": exact_topology_check(body),
            "base_cap": exact_topology_check(base_cap),
            "upper_cap": exact_topology_check(top_cap),
        },
    }


def render_preview() -> None:
    """Automated presentation render; no visual inspection is claimed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    assembly = {o.name: o for o in build_objects(maker.ASSEMBLY)}
    plate = {o.name: o for o in build_objects(maker.PRINT_PLATE)}
    fig = plt.figure(figsize=(14, 8), facecolor="white")
    views = [
        (121, "Сборка с откручивающимся основанием",
         ["ручка_готовая", "крышка_основания", "колпачок_сборка"]),
        (122, "Три детали на печатном столе", list(NAMES)),
    ]
    objects = dict(assembly)
    objects.update(plate)
    for subplot, title, names in views:
        ax = fig.add_subplot(subplot, projection="3d")
        for name in names:
            mesh = objects[name].manifold.to_mesh()
            vertices = np.asarray(mesh.vert_properties)[:, :3]
            faces = np.asarray(mesh.tri_verts)
            stride = max(1, len(faces) // 30000)
            triangles = vertices[faces[::stride]]
            color = ("#c8a86a" if "ручка" in name
                     else "#668597" if "колпачок" in name else "#8b6f8b")
            ax.add_collection3d(Poly3DCollection(
                triangles, facecolor=color, edgecolor="none", alpha=1.0))
        points = np.vstack([
            np.asarray(objects[n].manifold.to_mesh().vert_properties)[:, :3]
            for n in names])
        lo, hi = points.min(axis=0), points.max(axis=0)
        center = (lo + hi) / 2
        radius = max(hi - lo) * 0.56
        ax.set_xlim(center[0] - radius, center[0] + radius)
        ax.set_ylim(center[1] - radius, center[1] + radius)
        ax.set_zlim(center[2] - radius, center[2] + radius)
        ax.set_box_aspect((1, 1, 1.25))
        ax.view_init(elev=20, azim=-58)
        ax.set_axis_off()
        ax.set_title(title, fontsize=12)
    fig.suptitle(
        "Цанговая рукоятка · 94 мм в сборке · PETG · откручивающееся основание",
        fontsize=15)
    fig.tight_layout()
    fig.savefig(PREVIEW, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--no-preview", action="store_true")
    args = parser.parse_args()
    report = validate()
    objects = {o.name: o for o in build_objects(maker.PRINT_PLATE)}
    data = make_screwbase_3mf(
        objects["на_столе_ручка"].manifold,
        objects["на_столе_колпачок"].manifold,
        objects["на_столе_крышка_основания"].manifold,
    )
    check_3mf(data)
    reimport = verify_3mf_geometry(data)
    report["reimport_3mf"] = reimport
    for key, object_name in (
        ("body", NAMES["на_столе_ручка"]),
        ("base_cap", NAMES["на_столе_крышка_основания"]),
        ("upper_cap", NAMES["на_столе_колпачок"]),
    ):
        report["exact_topology"][key]["reimport_volume_mm3"] = reimport[
            "parts"][object_name]["volume_mm3"]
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
            try:
                render_preview()
            except ImportError:
                print("Skipped preview: matplotlib is not installed")
            else:
                print("Wrote", PREVIEW)
    print("SHA-256", hashlib.sha256(data).hexdigest())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())