#!/usr/bin/env python3
"""DRAKON K-31: cleaned dragon with relief scales and hollow crystal lattice.

Run with the same Python environment as make_calibration_dragon.py:
    .venv-nozzle/bin/python forma/tools/make_calibration_dragon_v2.py

K-31 supersedes K-30. It keeps the compact calibration plinth, but rebuilds the
organic body, joins the wing membranes, adds geometric scales and replaces the
solid rear cones with thin-walled hollow crystals containing a connected
internal crystalline lattice.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import trimesh
from trimesh import smoothing

from make_calibration_dragon import (
    capsule,
    cone,
    crystal_blade,
    cylinder_between,
    ellipsoid,
    export_3mf,
    frustum,
    raised_label,
    rock_base,
    sloped_panel,
)


def membrane_triangle(a, b, c, thickness=0.55):
    a, b, c = np.asarray(a, float), np.asarray(b, float), np.asarray(c, float)
    normal = np.cross(b - a, c - a)
    normal /= np.linalg.norm(normal)
    offset = normal * (thickness / 2)
    vertices = np.array([a + offset, b + offset, c + offset, a - offset, b - offset, c - offset])
    faces = np.array(
        [
            (0, 2, 1), (3, 4, 5),
            (0, 1, 4), (0, 4, 3),
            (1, 2, 5), (1, 5, 4),
            (2, 0, 3), (2, 3, 5),
        ]
    )
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    mesh.fix_normals()
    return mesh


def surface_scales(center, radii, phi_values, theta_start, theta_end, theta_count,
                   scale_radii, stagger=True):
    """Low-profile overlapping ellipsoid scales on a parametric ellipsoid."""
    center = np.asarray(center, float)
    radii = np.asarray(radii, float)
    scales = []
    for row, phi_deg in enumerate(phi_values):
        phi = math.radians(phi_deg)
        count = theta_count + (1 if stagger and row % 2 else 0)
        for col in range(count):
            theta_deg = theta_start + (theta_end - theta_start) * col / max(1, count - 1)
            if stagger and row % 2:
                theta_deg += (theta_end - theta_start) / max(1, count - 1) * 0.35
            theta = math.radians(theta_deg)
            pos = center + np.array(
                [
                    radii[0] * math.sin(phi) * math.cos(theta),
                    radii[1] * math.sin(phi) * math.sin(theta),
                    radii[2] * math.cos(phi),
                ]
            )
            normal = np.array(
                [
                    math.sin(phi) * math.cos(theta) / radii[0],
                    math.sin(phi) * math.sin(theta) / radii[1],
                    math.cos(phi) / radii[2],
                ]
            )
            normal /= np.linalg.norm(normal)
            tangent_theta = np.array([-radii[0] * math.sin(phi) * math.sin(theta),
                                      radii[1] * math.sin(phi) * math.cos(theta), 0.0])
            if np.linalg.norm(tangent_theta) < 1e-6:
                tangent_theta = np.array([1.0, 0.0, 0.0])
            tangent_theta /= np.linalg.norm(tangent_theta)
            tangent_phi = np.cross(normal, tangent_theta)
            tangent_phi /= np.linalg.norm(tangent_phi)
            rotation = np.column_stack((tangent_theta, tangent_phi, normal))
            if np.linalg.det(rotation) < 0:
                tangent_phi *= -1
                rotation = np.column_stack((tangent_theta, tangent_phi, normal))
            scale = ellipsoid((0, 0, 0), scale_radii, subdivisions=2)
            scale.vertices = scale.vertices @ rotation.T + pos - normal * 0.10
            scales.append(scale)
    return scales


def crystalline_lattice(boundary, spacing=2.2, radius=0.30):
    """Connected body-centred-cubic star lattice clipped to a crystal cavity."""
    bounds = boundary.bounds
    xs = np.arange(bounds[0, 0] - spacing, bounds[1, 0] + spacing, spacing)
    ys = np.arange(bounds[0, 1] - spacing, bounds[1, 1] + spacing, spacing)
    zs = np.arange(bounds[0, 2] - spacing, bounds[1, 2] + spacing, spacing)
    rods = []
    corners = np.array(
        [[dx, dy, dz] for dx in (-0.5, 0.5) for dy in (-0.5, 0.5) for dz in (-0.5, 0.5)]
    ) * spacing
    for x in xs[:-1]:
        for y in ys[:-1]:
            for z in zs[:-1]:
                center = np.array([x + spacing / 2, y + spacing / 2, z + spacing / 2])
                for offset in corners:
                    rods.append(cylinder_between(center, center + offset, radius, sections=10))
                rods.append(ellipsoid(center, (radius * 1.25,) * 3, 1))
    if not rods:
        return []
    lattice = trimesh.boolean.union(rods, engine="manifold", check_volume=False)
    lattice = trimesh.boolean.intersection([lattice, boundary], engine="manifold", check_volume=False)
    return [lattice]


def hollow_crystal(x, y, base_z, height, half_angle, wall, spacing, rod_radius):
    """Faceted six-sided hollow crystal with a non-floating internal lattice."""
    alpha = math.radians(half_angle)
    radius = height * math.tan(alpha)
    apex = np.array([x, y, base_z + height])
    outer = cone((x, y, base_z), apex, radius, sections=6)

    # The cavity is a PARALLEL cone, not a cone scaled about the same apex.
    # Scaling about the apex would reproduce the upper part of the outer cone
    # and leave only its bottom cap (a subtle but important geometry bug).
    bottom = 0.60
    inner_base_z = base_z + bottom
    inner_apex_z = base_z + height - wall / math.sin(alpha)
    inner_radius = (inner_apex_z - inner_base_z) * math.tan(alpha)
    if inner_radius <= 0.25:
        raise ValueError("Crystal cavity is too small for the requested wall")
    inner = cone((x, y, inner_base_z), (x, y, inner_apex_z), inner_radius, sections=6)
    shell = trimesh.boolean.difference([outer, inner], engine="manifold", check_volume=True)

    # Slightly enlarge the clipping boundary so lattice rods bite into the
    # shell instead of merely touching it at a zero-volume surface.
    boundary_base = inner_base_z - 0.10
    boundary_apex = inner_apex_z + 0.10
    boundary_radius = (boundary_apex - boundary_base) * math.tan(alpha) + 0.05
    boundary = cone((x, y, boundary_base), (x, y, boundary_apex), boundary_radius, sections=6)
    lattice_parts = crystalline_lattice(boundary, spacing=spacing, radius=rod_radius)
    combined = trimesh.boolean.union([shell] + lattice_parts, engine="manifold", check_volume=False)

    # A hollow solid can legitimately have several surface shells: the outer
    # boundary plus inward-oriented cavity boundaries. Positive-volume shells
    # are the meaningful count for separate floating solids.
    bodies = combined.split(only_watertight=False)
    positive_shells = [body for body in bodies if body.volume > 1e-6]
    if len(positive_shells) != 1:
        raise RuntimeError(f"Crystal has {len(positive_shells)} positive solid shells")
    info = {
        "center_xy": [x, y],
        "height": height,
        "half_angle_deg": half_angle,
        "wall_mm": wall,
        "lattice_spacing_mm": spacing,
        "lattice_rod_diameter_mm": round(2 * rod_radius, 3),
        "watertight": bool(combined.is_watertight),
        "surface_shells": int(len(bodies)),
        "positive_solid_shells": int(len(positive_shells)),
        "solid_volume_mm3": round(float(combined.volume), 3),
        "outer_envelope_mm3": round(float(outer.volume), 3),
        "preserved_void_mm3": round(float(outer.volume - combined.volume), 3),
        "cavity_and_lattice_preserved": bool(combined.volume < outer.volume),
    }
    return combined, info


def build_model():
    base = rock_base()
    organic_parts = [
        ellipsoid((0, 0, 14.0), (4.9, 4.1, 7.2)),
        ellipsoid((0, -3.35, 13.1), (3.5, 1.55, 4.9)),
        ellipsoid((0, 0.0, 20.0), (3.55, 3.25, 4.8)),
        ellipsoid((0, -1.7, 25.0), (4.5, 3.9, 4.0)),
        ellipsoid((0, -5.0, 23.3), (3.15, 2.75, 1.75)),
        ellipsoid((0, -4.9, 22.25), (2.75, 2.10, 0.75)),
        ellipsoid((-3.8, -1.0, 8.8), (2.5, 2.8, 3.1)),
        ellipsoid((3.8, -1.0, 8.8), (2.5, 2.8, 3.1)),
    ]
    # Legs and feet are part of the smoothed organic core.
    for side in (-1, 1):
        organic_parts.append(ellipsoid((side * 3.65, -4.15, 5.1), (2.25, 2.9, 1.45)))
        organic_parts += capsule((side * 3.55, -1.75, 16.5), (side * 4.7, -4.2, 13.5), 1.15)
        organic_parts += capsule((side * 4.7, -4.2, 13.5), (side * 3.1, -5.0, 11.4), 0.88)
        organic_parts.append(ellipsoid((side * 3.1, -5.0, 11.4), (1.15, 0.95, 1.05)))
    organic_parts.append(ellipsoid((0, -5.15, 11.5), (2.35, 1.70, 2.8)))

    # Tapered tail, merged into the body before smoothing.
    tail = [
        ((0, 3.4, 11.0), 2.05),
        ((5.4, 6.1, 8.5), 1.72),
        ((9.3, 4.0, 6.4), 1.32),
        ((9.8, -0.4, 5.35), 1.02),
        ((7.4, -4.9, 5.15), 0.72),
        ((3.0, -6.5, 5.25), 0.36),
        ((1.4, -6.2, 5.45), 0.06),
    ]
    for (p0, r0), (p1, r1) in zip(tail[:-1], tail[1:]):
        organic_parts.append(frustum(p0, p1, r0, r1, 28))
        organic_parts.append(ellipsoid(p0, (r0 * 0.98,) * 3, 2))

    organic = trimesh.boolean.union(organic_parts, engine="manifold", check_volume=True)
    organic = smoothing.filter_humphrey(organic, alpha=0.16, beta=0.55, iterations=6)
    organic.fix_normals()

    parts = [base, organic]

    # Crisp facial and silhouette details are added after smoothing.
    for side in (-1, 1):
        parts.append(cone((side * 4.0, 0.0, 26.2), (side * 6.2, 1.8, 27.8), 1.18, 28))
        parts += [
            frustum((side * 2.65, -0.4, 28.0), (side * 3.35, 1.0, 30.6), 1.15, 0.68, 32),
            frustum((side * 3.35, 1.0, 30.6), (side * 3.8, 2.8, 33.2), 0.68, 0.05, 32),
            ellipsoid((side * 2.35, -4.95, 25.45), (1.02, 0.82, 1.02), 3),
            ellipsoid((side * 2.48, -5.66, 25.45), (0.40, 0.28, 0.45), 2),
        ]
        parts += capsule((side * 1.2, -5.0, 26.25), (side * 3.65, -3.95, 26.55), 0.38, 20)
        parts.append(ellipsoid((side * 3.4, -6.35, 4.65), (0.70, 1.12, 0.60), 2))
        for toe in (-1, 0, 1):
            x = side * 3.65 + toe * 0.82
            parts.append(ellipsoid((x, -6.35, 4.55), (0.61, 1.08, 0.56), 2))
            parts.append(cone((x, -7.05, 4.52), (x, -7.82, 4.40), 0.31, 20))
        for finger in (-0.42, 0.42):
            parts.append(cone((side * 3.1 + finger, -5.65, 11.3),
                              (side * 3.1 + finger, -6.65, 11.0), 0.24, 16))

    # Small nose horn and dorsal spines.
    parts.append(frustum((0, -6.8, 24.4), (0, -7.45, 25.5), 0.62, 0.05, 28))
    for base_y, tip_y, z, radius, length in (
        (2.6, 5.3, 15.0, 0.85, 2.0),
        (2.6, 5.4, 18.0, 0.80, 2.1),
        (2.2, 5.0, 21.0, 0.72, 2.0),
        (1.7, 4.4, 24.0, 0.62, 1.7),
    ):
        parts.append(cone((0, base_y, z), (0, tip_y, z + length * 0.65), radius, 24))

    # Geometric overlapping scales on the back/sides; the belly stays smooth.
    parts += surface_scales(
        center=(0, 0, 14.0),
        radii=(4.9, 4.1, 7.2),
        phi_values=np.linspace(48, 119, 7),
        theta_start=-18,
        theta_end=198,
        theta_count=10,
        scale_radii=(0.88, 0.72, 0.25),
    )
    parts += surface_scales(
        center=(0, -1.7, 25.0),
        radii=(4.5, 3.9, 4.0),
        phi_values=np.linspace(42, 82, 3),
        theta_start=5,
        theta_end=175,
        theta_count=7,
        scale_radii=(0.58, 0.48, 0.18),
    )

    # Continuous folded wings: three measurable 60/45/30 degree panels joined
    # by thin membranes. No intentional slits between the fingers.
    wing_specs = ((60.0, 1.4, 1.7), (45.0, 3.1, 1.9), (30.0, 4.8, 2.1))
    root_z, rise = 19.5, 7.0
    for side in (-1, 1):
        roots, tips = [], []
        for angle, y, width in wing_specs:
            run = rise / math.tan(math.radians(angle))
            root = np.array([side * 2.2, y, root_z])
            tip = np.array([side * (2.2 + run), y, root_z + rise])
            roots.append(root)
            tips.append(tip)
            parts.append(sloped_panel(root, tip, width, 0.70))
            parts += capsule(root, tip, 0.40, 20)
            parts.append(ellipsoid(tip, (0.43, width * 0.47, 0.48), 2))
        parts += capsule(roots[0], roots[-1], 0.58, 20)
        for index in range(len(wing_specs) - 1):
            parts.append(membrane_triangle(roots[index], tips[index], tips[index + 1], 0.55))
            parts.append(membrane_triangle(roots[index], tips[index + 1], roots[index + 1], 0.55))
            parts += capsule(roots[index], roots[index + 1], 0.36, 16)

    # Thin wall gauges remain simple and measurable.
    wall_specs = (
        (-12.5, 0.4, 3.4, 1.5),
        (-9.5, 0.6, 4.2, 1.7),
        (-6.5, 0.8, 3.7, 1.6),
        (-3.5, 1.0, 4.5, 1.8),
    )
    for x, thickness, lower_h, tip_h in wall_specs:
        parts += crystal_blade(x, 8.0, thickness, 2.6, lower_h, tip_h, base_z=3.4)

    # Hollow translucent crystals replace the old solid cone tests.
    crystals = []
    crystal_specs = (
        (3.8, 10.0, 10.0, 0.45, 1.85, 0.26),
        (8.4, 8.0, 20.0, 0.50, 2.10, 0.31),
        (12.8, 6.0, 30.0, 0.60, 2.35, 0.36),
    )
    for x, height, angle, wall, spacing, rod_radius in crystal_specs:
        crystal, info = hollow_crystal(x, 8.4, 4.0, height, angle, wall, spacing, rod_radius)
        parts.append(crystal)
        crystals.append(info)

    hole_diameters = (0.6, 0.8, 1.0, 1.5, 2.0, 3.0)
    hole_x = (-12.0, -7.2, -2.4, 2.4, 7.2, 12.0)
    solid = trimesh.boolean.union(parts, engine="manifold", check_volume=True)

    cutters = []
    for diameter, x in zip(hole_diameters, hole_x):
        label = f"{round(diameter * 10):02d}"
        cutters += raised_label(label, x, -8.7, 4.00, size=1.45, height=1.50)
        cutters.append(cylinder_between((x, -15.0, 2.2), (x, -7.0, 2.2), diameter / 2, 40))
    cutters.append(cylinder_between((-1.75, -7.48, 22.35), (1.75, -7.48, 22.35), 0.15, 16))
    for side in (-1, 1):
        cutters.append(ellipsoid((side * 1.0, -7.48, 23.55), (0.29, 0.20, 0.28), 2))
        cutters.append(cylinder_between((side * 1.7, -7.35, 22.4),
                                        (side * 2.1, -7.15, 22.65), 0.12, 12))
    solid = trimesh.boolean.difference([solid] + cutters, engine="manifold", check_volume=True)
    solid.remove_unreferenced_vertices()
    # Do not call fix_normals() here: inward-oriented cavity shells are
    # intentional and flipping every shell independently would fill them.
    return solid, {"crystals": crystals}


def validate(mesh):
    bodies = mesh.split(only_watertight=False)
    positive_shells = [body for body in bodies if body.volume > 1e-6]
    report = {
        "name": "DRAKON K-31",
        "units": "mm",
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "positive_volume": bool(mesh.is_volume),
        "surface_shells": int(len(bodies)),
        "positive_solid_shells": int(len(positive_shells)),
        "vertices": int(len(mesh.vertices)),
        "triangles": int(len(mesh.faces)),
        "bounds_mm": np.round(mesh.bounds, 4).tolist(),
        "extents_mm": np.round(mesh.extents, 4).tolist(),
        "volume_mm3": round(float(mesh.volume), 3),
        "surface_area_mm2": round(float(mesh.area), 3),
        "degenerate_faces": int(np.sum(mesh.area_faces < 1e-8)),
    }
    return report


def main():
    output = Path(__file__).resolve().parents[1] / "examples" / "calibration_dragon"
    output.mkdir(parents=True, exist_ok=True)
    mesh, extra = build_model()
    report = validate(mesh)
    report.update(extra)
    report["features"] = {
        "horizontal_holes_mm": [0.6, 0.8, 1.0, 1.5, 2.0, 3.0],
        "wall_gauges_mm": [0.4, 0.6, 0.8, 1.0],
        "wing_lower_face_angles_from_horizontal_deg": [60, 45, 30],
        "scales": "raised overlapping geometric relief; no texture image",
        "wings": "three panels per wing joined by continuous membranes",
        "supports": "No supports intended; outer 30 degree wing remains a stress test.",
    }
    checks = (
        report["watertight"],
        report["winding_consistent"],
        report["positive_volume"],
        report["positive_solid_shells"] == 1,
        report["degenerate_faces"] == 0,
    )
    if not all(checks):
        raise RuntimeError(json.dumps(report, indent=2, ensure_ascii=False))
    mesh.export(output / "drakon_k31.stl", file_type="stl")
    export_3mf(output / "drakon_k31.3mf", mesh, "DRAKON K-31")
    (output / "drakon_k31.report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()