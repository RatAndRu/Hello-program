#!/usr/bin/env python3
"""Validate and export the hollow-upper-petal variant."""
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
import make_collet_handle_hollowpetal as maker  # noqa: E402
import make_collet_handle_bumpswap as bumpswap_maker  # noqa: E402
from export_clover_led_inset_clicker_prototype import make_3mf  # noqa: E402

# Reuse the original presentation and archive checker with the new variant.
base_export.maker = maker
base_export.OUT = maker.OUT
base_export.PREVIEW = maker.OUT / "collet_handle_reinforced_hollowpetal_preview.png"
base_export.NAMES = base_export.NAMES

OUT = maker.OUT
PRINT_3MF = OUT / "collet_handle_reinforced_hollowpetal_PETG_print.3mf"
REPORT = OUT / "collet_handle_reinforced_hollowpetal_report.json"
NAMES = base_export.NAMES
DESCRIPTION = (
    "Unprinted PETG collet-handle prototype, millimeters; hollow-upper-petal "
    "revision of the swapped-limiter snug-cap model. The cavity is a CAD "
    "assumption of 1.20 mm wall thickness, placed above the functional "
    "thread from Z83.2 through the open petal tips at Z94. A smooth "
    "83.2–84.2 mm lead-in leaves the roots and working thread turns solid. "
    "At each upper-cone station the cavity radius is the local root radius "
    "minus 1.20 mm; the cavity opens into the existing central channel and "
    "has no sealed ceiling. The tighter 15.30 mm cap thread base, 0.55 mm "
    "cone pinch, nominal Ø5.90 mm cone against Ø7.00 mm petals, swapped "
    "R1.4/R1.2 limiters, reinforced roots, upper internal flex groove and "
    "clean styling are preserved. Positive thread clearance and cone-only "
    "assembly interference are checked after 3MF re-import. Wall thickness, "
    "stiffness, fatigue life, printability and physical fit are unverified."
)


def build_objects(path: Path):
    objects = base_export.build_objects(path)
    # Булевы операции на сходящем на нет витке могут оставить численно
    # нулевые компоненты; в печатный 3MF они не попадают.
    for obj in objects:
        parts = [p for p in obj.manifold.decompose() if p.volume() > 1e-6]
        if len(parts) == 1:
            obj.manifold = parts[0]
    return objects


def close(actual: float, expected: float, tolerance: float = 0.02) -> bool:
    return abs(actual - expected) <= tolerance


def section_radii(manifold, z: float) -> tuple[float, float]:
    return base_export.section_radii(manifold, z)


def radius_at_angle(manifold, z: float, angle_deg: float) -> float:
    """Наружный радиус сечения в заданном направлении, без гусеток."""
    direction = (math.cos(math.radians(angle_deg)),
                 math.sin(math.radians(angle_deg)))
    best = 0.0
    for polygon in manifold.slice(z).to_polygons():
        points = list(polygon)
        for index, a in enumerate(points):
            b = points[(index + 1) % len(points)]
            edge = (b[0] - a[0], b[1] - a[1])
            denominator = direction[0] * edge[1] - direction[1] * edge[0]
            if abs(denominator) < 1e-12:
                continue
            along = (a[0] * edge[1] - a[1] * edge[0]) / denominator
            segment = (a[0] * direction[1] - a[1] * direction[0]) / denominator
            if along >= -1e-8 and -1e-8 <= segment <= 1.0 + 1e-8:
                best = max(best, along)
    if best <= 0.0:
        raise ValueError(f"No section radius at Z={z}, angle={angle_deg}")
    return best


def mesh_quality(manifold, z_min: float, z_max: float,
                 r_min: float = 0.0, r_max: float = 99.0,
                 clear_of_slot_mouths: bool = False) -> dict:
    """Triangle areas and shared-edge dihedral angles in a region of interest.

    ``clear_of_slot_mouths`` keeps the 30°/90° sectors away from the three
    slot walls and gussets, so the smooth lathe/thread transition itself is
    measured rather than the intentional sharp rim of a cut slot.
    """
    mesh = manifold.to_mesh()
    vertices = mesh.vert_properties[:, :3]
    faces = mesh.tri_verts
    centers = vertices[faces].mean(axis=1)
    radii = np.hypot(centers[:, 0], centers[:, 1])
    mask = ((centers[:, 2] >= z_min) & (centers[:, 2] <= z_max)
            & (radii >= r_min) & (radii <= r_max))
    if clear_of_slot_mouths:
        angle_mod_120 = np.degrees(np.arctan2(centers[:, 1], centers[:, 0])) % 120.0
        mask &= (((angle_mod_120 >= 20.0) & (angle_mod_120 <= 50.0))
                 | ((angle_mod_120 >= 70.0) & (angle_mod_120 <= 110.0)))
    selected = faces[mask]
    triangles = vertices[selected]
    cross = np.cross(triangles[:, 1] - triangles[:, 0],
                     triangles[:, 2] - triangles[:, 0])
    lengths = np.linalg.norm(cross, axis=1)
    areas = lengths / 2.0
    normals = cross / np.maximum(lengths[:, None], 1e-30)
    edges = {}
    for index, triangle in enumerate(selected):
        for a, b in ((triangle[0], triangle[1]),
                     (triangle[1], triangle[2]),
                     (triangle[2], triangle[0])):
            key = tuple(sorted((int(a), int(b))))
            edges.setdefault(key, []).append(index)
    max_dihedral = 0.0
    for adjacent in edges.values():
        if len(adjacent) != 2:
            continue
        dot = float(np.clip(np.dot(normals[adjacent[0]],
                                   normals[adjacent[1]]), -1.0, 1.0))
        max_dihedral = max(max_dihedral, math.degrees(math.acos(dot)))
    unique = np.unique(np.sort(selected, axis=1), axis=0)
    return {
        "triangles": int(len(selected)),
        "min_area_mm2": float(areas.min()) if len(areas) else 0.0,
        "degenerate_below_1e-10_mm2": int((areas < 1e-10).sum()),
        "duplicate_triangles": int(len(selected) - len(unique)),
        "max_shared_edge_dihedral_deg": float(max_dihedral),
        "min_normal_z": float(normals[:, 2].min()) if len(normals) else 0.0,
        "downward_area_mm2": float(areas[normals[:, 2] < 0].sum()),
        "near_horizontal_down_area_mm2": float(
            areas[normals[:, 2] < -0.95].sum()),
    }


def validate() -> dict:
    assembly = {o.name: o for o in build_objects(maker.ASSEMBLY)}
    plate = {o.name: o for o in build_objects(maker.PRINT_PLATE)}
    if set(assembly) != {"ручка", "колпачок_сборка"}:
        raise ValueError(f"Unexpected assembly objects: {set(assembly)}")
    if set(plate) != set(NAMES):
        raise ValueError(f"Unexpected print objects: {set(plate)}")

    body, cap = assembly["ручка"], assembly["колпачок_сборка"]
    bumpswap_objects = build_objects(bumpswap_maker.ASSEMBLY)
    bumpswap_body = next(
        o for o in bumpswap_objects if o.name == "ручка")
    bb, cb = body.manifold.bounding_box(), cap.manifold.bounding_box()
    if not close(bb[5], 94.0) or not close(bb[2], 0.0):
        raise ValueError(f"Body height/base is wrong: {bb}")
    guard_hex_r = 10.5 + 0.6 * 0.154700538
    expected_across_flats = 2.0 * guard_hex_r * math.cos(math.pi / 6.0)
    if not close(bb[3] - bb[0], 21.0) or not 18.30 <= bb[4] - bb[1] <= 19.0:
        raise ValueError(f"Nut-shaped guard envelope changed: {bb}")
    if not close(cb[5] - cb[2], 26.0) or not close(cb[3] - cb[0], 19.0, 0.03):
        raise ValueError(f"Cap dimensions are wrong: {cb}")
    if not close(cb[2], 71.0):
        raise ValueError(f"Cap is not seated at guard top: {cb}")

    for name, obj in {**assembly, **plate}.items():
        manifold = obj.manifold
        if manifold.status() != mf.Error.NoError:
            raise ValueError(f"{name}: non-manifold status {manifold.status()}")
        if len(manifold.decompose()) != 1:
            raise ValueError(f"{name}: expected one connected printed part")
        if manifold.volume() <= 0:
            raise ValueError(f"{name}: empty part")
    for name, obj in plate.items():
        if not close(obj.manifold.bounding_box()[2], 0.0):
            raise ValueError(f"{name}: print part is not on Z=0")
    if plate["на_столе_колпачок"].manifold.bounding_box()[0] <= 30:
        raise ValueError("Print parts are too close")

    overlap_shape = mf.Manifold.batch_boolean(
        [body.manifold, cap.manifold], mf.OpType.Intersect)
    overlap_parts = [p for p in overlap_shape.decompose() if p.volume() > 1e-6]
    overlap = sum(p.volume() for p in overlap_parts)
    overlap_z_min = min(p.bounding_box()[2] for p in overlap_parts)
    if not 1.0 < overlap < 100.0 or overlap_z_min <= 83.0:
        raise ValueError(
            f"Entry/root fillet collision or wrong cone interference: "
            f"{overlap:.6f} mm^3, Z={overlap_z_min:.3f}")

    # Closed base, hollow grip and original slot/thread dimensions.
    if body.manifold.slice(1.0).num_contour() != 1:
        raise ValueError("Rear base is not closed")
    grip_polygons = []
    for polygon in body.manifold.slice(30.0).to_polygons():
        points = list(polygon)
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        grip_polygons.append((max(xs) - min(xs), max(ys) - min(ys)))
    grip_polygons.sort(reverse=True)
    outer_grip, inner_grip = grip_polygons
    if not close(outer_grip[0], 18.0, 0.1) or not close(outer_grip[1], 15.0, 0.1):
        raise ValueError(f"Grip oval changed: {outer_grip}")
    if not close(inner_grip[0], 12.0, 0.1) or not close(inner_grip[1], 9.0, 0.1):
        raise ValueError(f"Grip cavity changed: {inner_grip}")
    if body.manifold.slice(70.0).num_contour() != 2:
        raise ValueError("Slots cut through the guard")

    def slot_probe(x: float, y: float, z: float) -> float:
        probe = mf.Manifold.cube([0.1, 0.1, 0.1], True).translate([x, y, z])
        return mf.Manifold.batch_boolean(
            [body.manifold, probe], mf.OpType.Intersect).volume()

    # The semicircular R0.8 slot bottom now ends at Z71.8, down inside the
    # thicker root collar, instead of at the thread base Z72.0.
    if slot_probe(4.0, 0.0, 71.7) <= 1e-9:
        raise ValueError("The slot bottom cuts too far into the guard")
    if slot_probe(4.0, 0.0, 71.9) > 1e-9:
        raise ValueError("The semicircular slot bottom is blocked")
    if slot_probe(4.0, 0.7, 72.1) <= 1e-9:
        raise ValueError("The slot bottom is rectangular")
    # At Z75 the enlarged lower limiter bulges into the slot, but the
    # opposite wall side must remain open.
    if slot_probe(4.0, -0.7, 75.0) > 1e-9:
        raise ValueError("The limiter blocks the slot at the opposite wall")
    # Swapped limiters: lower R1.4 reaches Y=-0.6, upper R1.2 reaches
    # Y=-0.4; the opposite slot wall remains at Y=-0.8.
    if slot_probe(4.4, -0.55, 74.5) <= 1e-9:
        raise ValueError("Lower petal limiter is missing or too small")
    if slot_probe(4.4, -0.3, 78.5) <= 1e-9:
        raise ValueError("Upper petal limiter is missing or too small")
    if slot_probe(4.4, -0.65, 74.5) > 1e-9:
        raise ValueError("Lower limiter protrudes too far into the slot")
    if slot_probe(4.4, -0.45, 78.5) > 1e-9:
        raise ValueError("Upper limiter protrudes too far into the slot")

    # Root reinforcement checks on the actual solid.  At angle 0° there are
    # no gussets, so the elliptical skirt itself is measured.
    base_fillet_r = radius_at_angle(body.manifold, 71.25, 0.0)
    z_ratio = (71.25 - 71.0) / maker.SKIRT_HEIGHT
    sin_angle = z_ratio - 1.0
    cos_angle = -math.sqrt(max(0.0, 1.0 - sin_angle ** 2))
    expected_base_r = 7.0 + maker.ROOT_FILLET * (1.0 + cos_angle)
    gusset_r = section_radii(body.manifold, 71.5)[1]
    collar_r = section_radii(body.manifold, 72.4)[1]
    if not close(base_fillet_r, expected_base_r, 0.01):
        raise ValueError(f"Reinforced elliptical skirt is missing: R{base_fillet_r:.4f}")
    if not 7.35 <= gusset_r <= 7.50:
        raise ValueError(f"Reinforced root gussets changed: R{gusset_r:.4f}")
    if not close(collar_r, 7.0, 0.03):
        raise ValueError(f"Root collar changed: R{collar_r:.4f}")

    measured_thread_max_r = 0.0
    # Сечения с шагом 0,1 мм могут промахнуться мимо узкой вершины
    # трапециевидного гребня. Поэтому максимум берём по вершинам сетки
    # именно рабочего участка, а не по ободку/переходу у Z=73.
    body_mesh = body.manifold.to_mesh()
    body_vertices = body_mesh.vert_properties[:, :3]
    for x, y, z in body_vertices:
        if 74.5 <= z <= 83.0:
            measured_thread_max_r = max(
                measured_thread_max_r, math.hypot(float(x), float(y)))
    measured_thread_d = 2 * measured_thread_max_r
    if not 13.9 <= measured_thread_d <= 14.0001:
        raise ValueError(f"Male thread exceeds/changes Ø14: Ø{measured_thread_d:.4f}")
    thread_body = body.manifold.trim_by_plane((0, 0, 1), 74.0).trim_by_plane(
        (0, 0, -1), -83.0)
    thread_cap = cap.manifold.trim_by_plane((0, 0, 1), 74.0).trim_by_plane(
        (0, 0, -1), -83.0)
    thread_gap = thread_body.min_gap(thread_cap, 2.0)
    if not 0.015 < thread_gap < 0.05:
        raise ValueError(
            f"Snug thread clearance is outside the 0.015–0.05 mm target: "
            f"{thread_gap:.4f} mm")
    quality = {
        "body_skirt": mesh_quality(body.manifold, 70.5, 73.2, 5.5, 11.0),
        "guard": mesh_quality(body.manifold, 64.0, 71.2, 7.5, 11.0),
        "groove": mesh_quality(body.manifold, 0.5, 65.0, 0.0, 11.0),
        "side_groove_edges": mesh_quality(body.manifold, 0.5, 65.0, 4.0, 10.0),
        "thread_roots": mesh_quality(body.manifold, 72.0, 83.0, 5.5, 7.3),
        "hollow_cavity": mesh_quality(body.manifold, 83.2, 94.0, 1.5, 7.0),
        "solid_root_zone": mesh_quality(body.manifold, 70.8, 76.6, 1.5, 3.0),
        "upper_flex_thread_groove": mesh_quality(body.manifold, 76.6, 83.0, 1.5, 3.0),
        "bumps": mesh_quality(body.manifold, 73.5, 79.5, 0.0, 7.0),
        "body_thread_start": mesh_quality(body.manifold, 72.5, 75.0, 1.5, 8.0),
        "body_skirt_clear_of_slots": mesh_quality(
            body.manifold, 70.9, 72.6, 5.5, 7.7, True),
        "body_thread_transition_clear_of_slots": mesh_quality(
            body.manifold, 72.4, 74.5, 5.5, 7.7, True),
        "cap_thread_start": mesh_quality(cap.manifold, 74.0, 80.0, 5.5, 8.0),
        "cap_thread_runout": mesh_quality(cap.manifold, 80.0, 83.5, 5.5, 8.0),
        "body_all": mesh_quality(body.manifold, 0.0, 94.0),
        "cap_all": mesh_quality(cap.manifold, 71.0, 97.0),
    }
    for region, values in quality.items():
        if values["degenerate_below_1e-10_mm2"] or values["duplicate_triangles"]:
            raise ValueError(f"{region}: degenerate or duplicate triangles")
        if values["max_shared_edge_dihedral_deg"] >= 150.0:
            raise ValueError(
                f"{region}: sharp mesh edge "
                f"{values['max_shared_edge_dihedral_deg']:.2f} deg")
    for region in ("cap_thread_start", "cap_thread_runout"):
        if quality[region]["near_horizontal_down_area_mm2"] > 1e-6:
            raise ValueError(f"{region}: near-horizontal downward-facing ledge")
        if quality[region]["min_normal_z"] <= -0.95:
            raise ValueError(
                f"{region}: excessive overhang "
                f"(normal Z {quality[region]['min_normal_z']:.3f})")
    # The thread-start region must not acquire a flat downward-facing ledge.
    if quality["body_thread_start"]["near_horizontal_down_area_mm2"] > 1.5:
        raise ValueError("body_thread_start: excessive downward-facing area")
    if quality["body_skirt_clear_of_slots"][
            "max_shared_edge_dihedral_deg"] >= 90.0:
        raise ValueError("body_skirt_clear_of_slots: non-smooth transition")
    if quality["body_thread_transition_clear_of_slots"][
            "max_shared_edge_dihedral_deg"] >= 150.0:
        raise ValueError("body_thread_transition_clear_of_slots: sharp edge")
    # The higher skirt ends at Z72.2; at Z72 its last arc point is R7.0084,
    # then the profile runs vertically at R7 into the smooth S transition.
    for join_z in (72.0, 72.5):
        join_r = radius_at_angle(body.manifold, join_z, 30.0)
        cz = (join_z - 71.0) / maker.SKIRT_HEIGHT
        if cz >= 1.0:
            expected_join_r = 7.0
        else:
            sin_angle = cz - 1.0
            cos_angle = -math.sqrt(max(0.0, 1.0 - sin_angle ** 2))
            expected_join_r = 7.0 + maker.ROOT_FILLET * (1.0 + cos_angle)
        if not close(join_r, expected_join_r, 0.005):
            raise ValueError(f"Non-smooth collar join at Z={join_z}: R{join_r}")
    cap_exit_axial = 0.3 + 0.5  # cap_cone_start_z - (rim_h+thread_l-0.5)
    cap_exit_angle = math.degrees(math.atan2(1.0, cap_exit_axial))
    if not 45.0 < cap_exit_angle < 60.0:
        raise ValueError(f"Cap exit overhang angle changed: {cap_exit_angle:.2f}")
    tip_min_r, _ = section_radii(body.manifold, 80.0)
    tip_top_max_r = section_radii(body.manifold, 93.9)[1]
    if not close(2 * tip_min_r, 4.0, 0.15):
        raise ValueError("Central petal bore below the cavity changed")
    if not close(2 * tip_top_max_r, 7.0, 0.15):
        raise ValueError("Stem tip outer diameter changed")
    # Hollow upper petals: 1.20 mm wall from the full-cavity station onward;
    # the threaded root below Z83.2 remains solid.
    for cavity_z in (84.2, 85.0, 86.0, 88.0, 90.0, 92.0, 93.0, 93.9):
        cavity_inner_r, cavity_outer_r = section_radii(body.manifold, cavity_z)
        wall = cavity_outer_r - cavity_inner_r
        if not close(wall, maker.PETAL_WALL, 0.02):
            raise ValueError(
                f"Hollow petal wall at Z{cavity_z} is {wall:.4f} mm")
    if section_radii(body.manifold, 93.9)[0] <= 2.2:
        raise ValueError("Upper petal cavity is not open at the tip")
    if section_radii(body.manifold, 82.0)[0] > 2.1:
        raise ValueError("Hollow cavity cut into the solid thread roots")

    cap_tip_inner_r = section_radii(cap.manifold, 93.9)[0]
    measured_tip_interference = tip_top_max_r - cap_tip_inner_r
    measured_petal_tip_d = 2.0 * tip_top_max_r
    measured_cap_cone_tip_d = 2.0 * cap_tip_inner_r
    cap_cone_at_94 = section_radii(cap.manifold, 94.0)[0]
    if measured_cap_cone_tip_d >= measured_petal_tip_d:
        raise ValueError("Cap cone does not force the petals closed")
    if not close(cap_cone_at_94, maker.CAP_CONE_TIP_D / 2.0, 0.005):
        raise ValueError("Cap cone tip diameter is wrong")
    if not close(measured_tip_interference, 0.55, 0.02):
        raise ValueError(
            f"Cap cone/preload changed: {measured_tip_interference:.4f}")
    cap_inner_radii = []
    for polygon in cap.manifold.slice(78.0).to_polygons():
        points = list(polygon)
        radii = [math.hypot(p[0], p[1]) for p in points]
        cap_inner_radii.append((min(radii), max(radii)))
    cap_inner_radii.sort()
    if cap_inner_radii[0][0] < 6.70 or cap_inner_radii[0][1] < 7.70:
        raise ValueError(f"Cap thread was reduced: {cap_inner_radii}")
    if cap.manifold.slice(78.0).num_contour() != 2:
        raise ValueError("Cap internal thread is not one clean wall")

    # Entry clearance over the enlarged skirt and gussets.  The cap itself
    # is unchanged; only the handle root grows into part of the old margin.
    cap_entry_r = section_radii(cap.manifold, 71.0)[0]
    entry_clearance = cap_entry_r - (7.0 + maker.ROOT_FILLET)
    gusset_entry_clearance = cap_entry_r - (7.0 + maker.GUSSET_REACH)
    if entry_clearance < 0.14:
        raise ValueError(f"Cap does not clear the root fillet: {entry_clearance:.4f}")
    if gusset_entry_clearance < 0.10:
        raise ValueError(f"Cap does not clear the root gussets: {gusset_entry_clearance:.4f}")

    # Nut guard: six planar sides, rounded vertical corners, and the
    # preserved rounded top/bottom lathe profile.
    guard_section = body.manifold.slice(69.4)
    guard_radii = [math.hypot(p[0], p[1])
                   for polygon in guard_section.to_polygons() for p in polygon]
    if max(guard_radii) - min(guard_radii) < 0.5:
        raise ValueError("Guard is still circular, not nut-shaped")
    # Side grooves are 0.55 mm deep at Z30 and leave at least 2.2 mm wall.
    side_r = radius_at_angle(body.manifold, 30.0, 0.0)
    side_depth = 9.0 - side_r
    if not 0.45 <= side_depth <= 0.70:
        raise ValueError(f"Side groove depth is wrong: {side_depth:.4f}")
    groove_wall = side_r - 6.0
    if groove_wall < 2.2:
        raise ValueError(f"Side groove leaves too little wall: {groove_wall:.4f}")
    if radius_at_angle(body.manifold, 30.0, 90.0) < 7.4:
        raise ValueError("Side groove disturbed the waffle face")
    # Guard texture: exactly 44 square recesses, all within the flat face.
    guard_waffle_count = sum(
        1 for line in maker.common_geometry().splitlines()
        if " = box size=[0.5,0.5,0.45] at=" in line
    )
    if guard_waffle_count != 0:
        raise ValueError(
            f"Guard waffle was not removed: {guard_waffle_count} recesses")

    # New side-line correction: narrower than the rejected ~2 mm groove
    # and present along nearly the whole grip, not only Z20-44.
    if slot_probe(8.95, 0.0, 30.0) > 1e-9:
        raise ValueError("Narrow side groove centre is not open")
    if slot_probe(8.95, 0.9, 30.0) <= 1e-9:
        raise ValueError("Side groove is not narrower than the old one")
    if slot_probe(8.95, -0.9, 30.0) <= 1e-9:
        raise ValueError("Negative side groove is not narrower")
    for z in (2.0, 10.0, 30.0, 55.0, 63.0):
        if radius_at_angle(body.manifold, z, 0.0) >= maker._surface_x(z) - 0.4:
            raise ValueError(f"Side groove is missing at Z={z}")
    # Customer-directed cleanup: no decorative spherical worms may remain
    # anywhere in the model.  The functional thread ridges and petal
    # limiters are separate features and stay.
    geometry = maker.common_geometry()
    if "червяк" in geometry.lower():
        raise ValueError("Decorative worm geometry is still present")
    if "гарда_с_вафлей = difference" in geometry:
        raise ValueError("The guard waffle union is still present")
    if "канавка_корня_лепестков = lathe" in geometry:
        raise ValueError("The root flex groove must be removed")
    if "канавка_резьбы_лепестков = spring" not in geometry:
        raise ValueError("Internal upper helical flex groove is missing")
    if "at=[0,0,z_thread_start+3.6]" not in geometry:
        raise ValueError("Helical flex groove does not start two turns higher")
    if "lead_out=0.75 lead_out_offset=-0.8" not in geometry:
        raise ValueError("Helical flex groove does not follow the thread runout")
    # Root and first two thread turns must stay solid.  At exactly two
    # turns higher the phase repeats, so the upper groove still follows
    # the thread ridge while lower probes remain in material.
    if slot_probe(2.2, 0.0, 71.45) <= 1e-9:
        raise ValueError("Root flex groove was not removed")
    a60x, a60y = 2.2 * math.cos(math.pi / 3), 2.2 * math.sin(math.pi / 3)
    if slot_probe(a60x, a60y, 72.4) <= 1e-9:
        raise ValueError("Solid root wall is missing")

    def fine_probe(x: float, y: float, z: float) -> float:
        cube = mf.Manifold.cube([0.02, 0.02, 0.02], True).translate([x, y, z])
        return mf.Manifold.batch_boolean(
            [body.manifold, cube], mf.OpType.Intersect).volume()

    g60x, g60y = 2.05 * math.cos(math.pi / 3), 2.05 * math.sin(math.pi / 3)
    if fine_probe(g60x, g60y, 75.333333) <= 1e-9:
        raise ValueError("The first two thread turns are not solid")
    if fine_probe(g60x, g60y, 79.333333) > 1e-9:
        raise ValueError("Upper internal helical flex groove is missing")
    if fine_probe(a60x, a60y, 80.333333) <= 1e-9:
        raise ValueError("Helical flex groove pitch/ridge is wrong")

    # Measure the material removed by the remaining upper groove and by
    # the new open hollow-petal cavity.  There is no root flex groove.
    def volume_without(fragment: str) -> float:
        variant = maker.assembly_content().replace(fragment, "")
        result = base_export.build(variant, base_dir=maker.OUT,
                                   analyze_model=False)
        if not result.ok:
            raise ValueError(f"Geometry variant failed: {result.error}")
        return {o.name: o for o in result.visible_solids()}[
            "ручка"].manifold.volume()

    no_thread_volume = volume_without(",канавка_резьбы_лепестков")
    flex_root_removed = 0.0
    flex_thread_removed = no_thread_volume - body.manifold.volume()
    flex_total_removed = flex_thread_removed
    if not 2.0 < flex_thread_removed < 12.0:
        raise ValueError(f"Upper flex groove removal is wrong: {flex_thread_removed}")
    no_cavity_volume = volume_without(",полость_лепестков")
    petal_cavity_removed = no_cavity_volume - body.manifold.volume()
    if not 150.0 < petal_cavity_removed < 250.0:
        raise ValueError(
            f"Hollow petal cavity removal is wrong: {petal_cavity_removed}")
    if abs((bumpswap_body.manifold.volume() - body.manifold.volume())
           - petal_cavity_removed) > 1e-6:
        raise ValueError("Hollow volume delta differs from cavity volume")
    # Radial wall samples and ideal annular section ratios are geometric
    # indicators only, not FEA or a physical fatigue/stiffness claim.
    wall_samples = {}
    section_area_ratio = {}
    section_inertia_ratio = {}
    min_radial_wall = float("inf")
    min_wall_z = None
    for sample_z in (84.2, 85.0, 86.0, 88.0, 90.0, 92.0, 93.0, 93.9):
        cavity_r, outer_r = section_radii(body.manifold, sample_z)
        old_r, old_outer_r = section_radii(bumpswap_body.manifold, sample_z)
        if not close(outer_r, old_outer_r, 1e-6):
            raise ValueError(f"External radius changed at Z{sample_z}")
        sample_wall = outer_r - cavity_r
        if sample_wall < min_radial_wall:
            min_radial_wall = sample_wall
            min_wall_z = sample_z
        wall_samples[f"z{sample_z:g}"] = float(sample_wall)
        section_area_ratio[f"z{sample_z:g}"] = float(
            (outer_r ** 2 - cavity_r ** 2)
            / (old_outer_r ** 2 - old_r ** 2))
        section_inertia_ratio[f"z{sample_z:g}"] = float(
            (outer_r ** 4 - cavity_r ** 4)
            / (old_outer_r ** 4 - old_r ** 4))
    if not 1.18 < min_radial_wall < 1.22:
        raise ValueError(f"Radial wall out of range: {min_radial_wall}")

    waffle_count = sum(
        1 for line in maker.common_geometry().splitlines()
        if " = box size=[2,1.6,2] at=" in line
    )
    if waffle_count != 170:
        raise ValueError(f"Expected 170 waffle recesses, got {waffle_count}")

    nose = plate["на_столе_колпачок"].manifold.slice(25.9)
    if nose.num_contour() != 2:
        raise ValueError("Cap nose must have a wall and an opening")
    nose_dims = []
    for polygon in nose.to_polygons():
        points = list(polygon)
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        nose_dims.append((max(xs) - min(xs), max(ys) - min(ys)))
    nose_dims.sort(reverse=True)
    if not close(nose_dims[0][0], 8.0, 0.15) or not close(nose_dims[1][0], 4.5, 0.15):
        raise ValueError(f"Cap nose changed: {nose_dims}")

    text = maker.ASSEMBLY.read_text(encoding="utf-8")
    required = [
        "param root_fillet=0.6 ", "param skirt_height=1.2 ",
        "param thread_root_fillet=1.0 ", "param thread_top_fillet=1.0 ",
        "param gusset_reach=0.62 ", "param gusset_h=1.8 ", "param gusset_w=1.8 ",
        "param slot_guard_gap=0.8 ",
        "param thread_lead_in=0.75 ", "param cap_thread_lead_in=0.5 ",
        "param cap_thread_runout=1.5 ", "param cap_exit_advance=0.5 ",
        "param guard_d=21 ", "cap_channel_r = derive cap_minor_r + 0.2",
        "param cap_thread_d=15.3 ", "param cap_cone_pinch=0.55 ",
        "param bump_lower_r=1.4 ", "param bump_upper_r=1.2 ",
        "полость_лепестков = lathe",
        "profile=trapezoid profile_root=0.60", "lead_out=cap_thread_runout ",
        "turns=(cap_cone_start_z-rim_h-1.5)/thread_pitch",
        "ствол_заготовка = lathe", "уголок_прототип = rotate",
        "колпачок_канал = lathe",
    ]
    for fragment in required:
        if fragment not in text:
            raise ValueError(f"Missing reinforced feature: {fragment}")

    return {
        "units": "mm",
        "status": "unprinted hollow-petal prototype; 1.20 mm wall is geometrically checked, physical fit, flex, fatigue and printability unverified",
        "overall_handle_length": float(bb[5] - bb[2]),
        "guard_diameter": float(bb[3] - bb[0]),
        "guard_radius": float((bb[3] - bb[0]) / 2),
        "guard_shape": "six-sided nut: 21 mm across rounded corners, 18.347 mm across flats, R0.6 vertical corner rounding; original rounded lathe profile; no decorative rim worms",
        "guard_across_flats_mm": float(bb[4] - bb[1]),
        "side_grooves": "two narrower swept longitudinal grooves on +/-X grip sides, Z1.1-64 at the guard root, 0.55 mm deep, about 1.59 mm wide, rounded ends; decorative rim worms removed",
        "side_groove_z_start_mm": 1.1,
        "side_groove_z_end_mm": 64.0,
        "side_groove_nominal_width_mm": 2.0 * math.sqrt(0.85 ** 2 - (0.85 - 0.55) ** 2),
        "side_groove_depth_mm": float(side_depth),
        "side_groove_remaining_wall_mm": float(groove_wall),
        "decorative_worms": "all removed as requested: guard upper/lower rim joins, both side-groove rims, 3 gusset seams and two male-thread root helices",
        "decorative_worm_solids": 0,
        "volume_change_vs_softflex_mm3": float(body.manifold.volume() - 10283.592064095901),
        "petal_limiters": "three slots: swapped enlarged hemispheres, larger lower R1.4 at Z74.5 and smaller upper R1.2 at Z78.5, centered on the +Y slot wall; nominal static gaps 0.2/0.4 mm",
        "petal_limiter_lower_radius_mm": float(maker.BUMP_LOWER_R),
        "petal_limiter_upper_radius_mm": float(maker.BUMP_UPPER_R),
        "petal_limiter_lower_gap_mm": float(1.6 - maker.BUMP_LOWER_R),
        "petal_limiter_upper_gap_mm": float(1.6 - maker.BUMP_UPPER_R),
        "guard_waffle": "removed as requested; the upper guard face is smooth",
        "guard_waffle_recesses": int(guard_waffle_count),
        "petal_flex_grooves": "root groove removed; remaining groove is internal only: 0.45 mm deep round-wire helix from Z76.6 through the upper thread turns, same pitch/hand/phase; first two turns and root are solid; no external cut",
        "flex_root_groove_removed_mm3": 0.0,
        "flex_thread_groove_removed_mm3": float(flex_thread_removed),
        "flex_total_removed_mm3": float(flex_total_removed),
        "flex_thread_groove_start_z_mm": float(maker.FLEX_THREAD_START_Z),
        "flex_thread_solid_turns_at_root": 2.0,
        "root_reinforcement": "solid root and first two turns; enlarged skirt/gussets; slot bottoms moved into the thicker collar; upper flex groove retained",
        "petal_cavity": "open upper cavity Z83.2–94.5 with smooth 1.0 mm lead-in; roots and thread stay solid; 1.20 mm outer wall; no sealed voids",
        "petal_wall_thickness_mm": float(maker.PETAL_WALL),
        "petal_cavity_start_z_mm": float(maker.CAVITY_START_Z),
        "petal_cavity_full_wall_from_z_mm": float(maker.CAVITY_FULL_Z),
        "petal_cavity_removed_mm3": float(petal_cavity_removed),
        "petal_cavity_definition": "upper-only open cavity Z83.2–94.5, full 1.20 mm radial wall from Z84.2; no cutter below Z83.2; starts above thread end Z83.0; root and first two turns solid",
        "petal_min_full_region_radial_wall_mm": float(min_radial_wall),
        "petal_min_full_region_wall_z_mm": float(min_wall_z),
        "petal_wall_samples_mm": wall_samples,
        "hollow_to_bumpswap_annular_area_ratio_by_z": section_area_ratio,
        "hollow_to_bumpswap_annular_inertia_ratio_by_z": section_inertia_ratio,
        "hollow_section_note": "ideal annular geometric ratios from measured radii; slots/grooves excluded; not FEA or a strength, stiffness, flexibility or fatigue verification",
        "volume_change_vs_bumpswap_mm3": float(
            body.manifold.volume() - bumpswap_body.manifold.volume()),
        "new_dimensions_cad_assumptions": "R1.4 lower/R1.2 upper swapped limiters, 0.60 x 1.20 mm skirt, 0.62 x 1.8 x 1.8 mm gussets, slot bottoms at Z71.8 and upper groove start Z76.6 are CAD assumptions, not customer dimensions or a validated fatigue design; the customer requested hollow petals; 1.20 mm wall and upper-only cavity placement are CAD assumptions, not customer dimensions; roots, cap fit, flex and fatigue are unverified",
        "base_skirt_radial_reach_mm": float(maker.ROOT_FILLET),
        "base_skirt_height_mm": float(maker.SKIRT_HEIGHT),
        "slot_bottom_z_mm": float(71.0 + maker.SLOT_GUARD_GAP),
        "slot_bottom_radius_mm": 0.8,
        "thread_root_transition": "smooth S-curve, radial 1.0 mm x height 1.0 mm, Z72.5-73.5; vertical end tangents and no 90-degree ledge",
        "thread_top_fillet_mm": 1.0,
        "gussets": "3 flat-sided triangular root gussets without chamfers, 0.62 mm external radial reach, 1.8 mm leg height, 1.8 mm thick",
        "thread_profile": "low-overhang asymmetric trapezoid, steep flanks and rounded crest; no profile seam at the start",
        "thread_profile_cad_assumption": "the low-overhang section continues through the working turns; only pitch, handedness and Ø14 envelope are customer-specified",
        "transition_mesh": "128 angular segments, 0.001 mm chord tolerance on transition lathes",
        "cap_thread_turns_after_relieved_entry": 4.4,
        "cap_thread_runout": "1.5 turns radial runout, 2.0 mm inward; clipped end stays inside the channel",
        "cap_exit_transition": "0.8 mm axial / 1.0 mm radial straight relief to the clamping cone; no near-horizontal ledge",
        "cap_exit_angle_from_vertical_deg": float(cap_exit_angle),
        "thread_start_lead_in": "handle 0.75 turn from 1.0 mm buried; cap 0.5 turn from 0.8 mm inward; full low-overhang section, no flat start caps",
        "transition_construction": "single lathe profile for stem, collar, skirt and S-curve thread-root transition; tangent thread-to-cone arc; smooth cap entry and direct relieved cap exit",
        "base_fillet_section_radius_at_z71_25_mm": float(base_fillet_r),
        "gusset_section_max_radius_mm": float(gusset_r),
        "cap_entry_clearance_mm": float(entry_clearance),
        "gusset_entry_clearance_mm": float(gusset_entry_clearance),
        "volume_change_vs_clean_mm3": float(body.manifold.volume() - 10271.267742531238),
        "cap_entry_blend_length_mm": 5.0,
        "thread_to_cap_min_gap_mm": float(thread_gap),
        "mesh_quality": quality,
        "handle_volume_mm3": float(body.manifold.volume()),
        "cap_volume_mm3": float(cap.manifold.volume()),
        "thread": "male: low-overhang section, right hand, Ø14 max, pitch 2 mm; cap: matching section/pitch/handedness and 1.5-turn radial runout",
        "thread_measured_max_diameter_mm": float(measured_thread_d),
        "cap_fit": "snug internal seating: thread base Ø15.30 (was Ø15.40), 6.95 mm channel base radius; 5 mm relieved entry and matched radial lead-in retained",
        "cap_thread_base_diameter_mm": float(maker.CAP_THREAD_BASE_D),
        "cap_thread_diameter_reduction_mm": float(15.40 - maker.CAP_THREAD_BASE_D),
        "cap_channel_radius_mm": 6.95,
        "cap_cone_pinch_mm": float(maker.CAP_CONE_PINCH),
        "cap_cone_tip_nominal_diameter_mm": float(maker.CAP_CONE_TIP_D),
        "petal_tip_nominal_diameter_mm": float(maker.PETAL_TIP_D),
        "cap_cone_nominal_diametral_interference_mm": float(
            maker.PETAL_TIP_D - maker.CAP_CONE_TIP_D),
        "petal_tip_measured_diameter_at_z93_9_mm": float(measured_petal_tip_d),
        "cap_cone_measured_diameter_at_z93_9_mm": float(measured_cap_cone_tip_d),
        "cap_cone_measured_diametral_interference_mm": float(
            measured_petal_tip_d - measured_cap_cone_tip_d),
        "assembly_interference_mm3": float(overlap),
        "assembly_interference_z_min_mm": float(overlap_z_min),
        "cap_cone_radial_interference_mm": float(measured_tip_interference),
        "print": "two separate solids, upright on Z=0, PETG; no slicer profile",
    }



def verify_3mf_geometry(data: bytes) -> dict:
    """Re-import the actual 3MF triangles and check mesh/print/fit geometry.

    The CAD report alone is not enough: this catches stale archives, flipped
    or broken triangle winding, degenerates, duplicate faces and unintended
    assembly intersections in the file that will be delivered.
    """
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if archive.testzip() is not None:
            raise ValueError("Corrupt 3MF archive")
        root = ET.fromstring(archive.read("3D/3dmodel.model"))
    if root.get("unit") != "millimeter":
        raise ValueError("3MF units are not millimeters")
    ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
    resources = {obj.get("id"): obj for obj in root.find("m:resources", ns).findall(
        "m:object", ns)}
    build_items = list(root.find("m:build", ns))
    if len(build_items) != 2:
        raise ValueError("3MF must contain exactly two independent build items")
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
        if manifold.volume() < 0:
            triangles = triangles[:, ::-1].copy()
            manifold = mf.Manifold(mf.Mesh(vertices, triangles))
        if manifold.status() != mf.Error.NoError or manifold.volume() <= 0:
            raise ValueError(f"{name}: non-manifold 3MF ({manifold.status()})")
        if len(manifold.decompose()) != 1:
            raise ValueError(f"{name}: 3MF part is not one connected solid")
        points = vertices[triangles]
        cross = np.cross(points[:, 1] - points[:, 0],
                         points[:, 2] - points[:, 0])
        areas = np.linalg.norm(cross, axis=1) / 2.0
        unique = np.unique(np.sort(triangles, axis=1), axis=0)
        degenerate = int((areas < 1e-10).sum())
        duplicates = int(len(triangles) - len(unique))
        if degenerate or duplicates:
            raise ValueError(
                f"{name}: {degenerate} degenerate, {duplicates} duplicate triangles")
        if manifold.bounding_box()[2] < -1e-6:
            raise ValueError(f"{name}: part is below the print bed")
        imported[name] = manifold
        result["parts"][name] = {
            "triangles": int(len(triangles)),
            "min_area_mm2": float(areas.min()),
            "degenerate_triangles": degenerate,
            "duplicate_triangles": duplicates,
            "volume_mm3": float(manifold.volume()),
            "bounding_box_mm": [float(v) for v in manifold.bounding_box()],
        }
    if set(imported) != set(NAMES.values()):
        raise ValueError(f"Unexpected 3MF objects: {set(imported)}")
    body = imported[NAMES["на_столе_ручка"]]
    cap = imported[NAMES["на_столе_колпачок"]]
    bb, cb = body.bounding_box(), cap.bounding_box()
    if not close(bb[5], 94.0) or not close(bb[2], 0.0):
        raise ValueError(f"3MF handle height/bed is wrong: {bb}")
    guard_hex_r = 10.5 + 0.6 * 0.154700538
    expected_across_flats = 2.0 * guard_hex_r * math.cos(math.pi / 6.0)
    if not close(bb[3] - bb[0], 21.0) or not 18.30 <= bb[4] - bb[1] <= 19.0:
        raise ValueError(f"3MF nut-guard envelope changed: {bb}")
    if not close(cb[5], 26.0) or not close(cb[2], 0.0):
        raise ValueError(f"3MF cap height/bed is wrong: {cb}")
    if mf.Manifold.batch_boolean([body, cap], mf.OpType.Intersect).volume() > 1e-6:
        raise ValueError("3MF print parts overlap on the build plate")
    if cb[0] <= 30:
        raise ValueError("3MF print parts are too close")
    cap_assembled = cap.translate([-48.0, 0.0, 71.0])
    overlap_shape = mf.Manifold.batch_boolean(
        [body, cap_assembled], mf.OpType.Intersect)
    overlap_parts = [p for p in overlap_shape.decompose() if p.volume() > 1e-6]
    if not overlap_parts:
        raise ValueError("3MF assembly lost the clamping-cone interference")
    overlap = sum(p.volume() for p in overlap_parts)
    overlap_z_min = min(p.bounding_box()[2] for p in overlap_parts)
    if not 1.0 < overlap < 100.0 or overlap_z_min <= 83.0:
        raise ValueError(
            f"3MF assembly has unintended interference: {overlap:.6f} mm^3, "
            f"Z={overlap_z_min:.3f}")
    result["print_plate_overlap_mm3"] = 0.0
    result["assembly_interference_mm3"] = float(overlap)
    result["assembly_interference_z_min_mm"] = float(overlap_z_min)
    result["verdict"] = "two watertight single-component parts; no degenerates or duplicates; only clamping-cone overlap"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate without writing outputs")
    parser.add_argument("--no-preview", action="store_true", help="skip optional PNG render")
    args = parser.parse_args()
    base_export.verify_sources()
    report = validate()
    objects = build_objects(maker.PRINT_PLATE)
    data = make_3mf(objects, NAMES, "COLLET HANDLE - HOLLOW PETALS / 1.20 MM WALL", DESCRIPTION)
    base_export.check_3mf(data)
    report["reimport_3mf"] = verify_3mf_geometry(data)
    if args.check:
        if not PRINT_3MF.is_file() or PRINT_3MF.read_bytes() != data:
            raise ValueError("3MF is missing or stale")
        print("Up to date:", PRINT_3MF)
    else:
        PRINT_3MF.write_bytes(data)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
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
