#!/usr/bin/env python3
"""DRAKON K-30: a small dragon figurine with built-in calibration features.

Reproduce with Python 3.11+:
    python -m venv .venv-nozzle
    .venv-nozzle/bin/pip install numpy trimesh manifold3d shapely \
        matplotlib mapbox_earcut pillow
    .venv-nozzle/bin/python forma/tools/make_calibration_dragon.py

All dimensions are millimetres. The model is intentionally one connected,
watertight solid with no support-dependent assembly.
"""
from __future__ import annotations

import argparse
import json
import math
import zipfile
from pathlib import Path

import numpy as np
import trimesh
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union

TAU = math.tau


def ellipsoid(center, radii, subdivisions=3):
    mesh = trimesh.creation.icosphere(subdivisions=subdivisions, radius=1.0)
    mesh.vertices *= np.asarray(radii, dtype=float)
    mesh.apply_translation(np.asarray(center, dtype=float))
    return mesh


def transform_z(p0, p1):
    p0 = np.asarray(p0, dtype=float)
    p1 = np.asarray(p1, dtype=float)
    direction = p1 - p0
    length = float(np.linalg.norm(direction))
    if length <= 0:
        raise ValueError("p0 and p1 must differ")
    mat = trimesh.geometry.align_vectors([0.0, 0.0, 1.0], direction / length)
    mat[:3, 3] = p0
    return mat, length


def cylinder_between(p0, p1, radius, sections=24):
    p0 = np.asarray(p0, dtype=float)
    p1 = np.asarray(p1, dtype=float)
    mat, length = transform_z(p0, p1)
    mesh = trimesh.creation.cylinder(radius=radius, height=length, sections=sections)
    # trimesh cylinders are centred on their local origin, so place the
    # transform at the segment midpoint rather than at its first endpoint.
    mat[:3, 3] = (p0 + p1) / 2
    mesh.apply_transform(mat)
    return mesh


def capsule(p0, p1, radius, sections=24):
    p0 = np.asarray(p0, dtype=float)
    p1 = np.asarray(p1, dtype=float)
    return [
        cylinder_between(p0, p1, radius, sections),
        ellipsoid(p0, (radius,) * 3, 2),
        ellipsoid(p1, (radius,) * 3, 2),
    ]


def frustum(p0, p1, r0, r1, sections=32):
    """Capped conical frustum; both radii may be non-zero."""
    p0 = np.asarray(p0, dtype=float)
    p1 = np.asarray(p1, dtype=float)
    mat, length = transform_z(p0, p1)
    angles = np.arange(sections) * TAU / sections
    ring0 = np.column_stack((r0 * np.cos(angles), r0 * np.sin(angles), np.zeros(sections)))
    ring1 = np.column_stack((r1 * np.cos(angles), r1 * np.sin(angles), np.full(sections, length)))
    vertices = np.vstack((ring0, ring1, [[0, 0, 0], [0, 0, length]]))
    bottom_center, top_center = 2 * sections, 2 * sections + 1
    faces = []
    for i in range(sections):
        j = (i + 1) % sections
        faces.append((bottom_center, j, i))
        faces.append((top_center, sections + i, sections + j))
        faces.append((i, j, sections + j))
        faces.append((i, sections + j, sections + i))
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    mesh.apply_transform(mat)
    return mesh


def cone(p0, p1, radius, sections=32):
    mat, length = transform_z(p0, p1)
    mesh = trimesh.creation.cone(radius=radius, height=length, sections=sections)
    mesh.apply_transform(mat)
    return mesh


def rock_base():
    """Faceted oval plinth, flat on the build plate."""
    n = 14
    angles = np.arange(n) * TAU / n
    wobble = 1.0 + 0.035 * np.sin(3 * angles + 0.4) + 0.02 * np.cos(5 * angles)
    rings = []
    for z, rx, ry, scale in (
        (0.00, 15.3, 11.8, 1.00),
        (0.65, 16.0, 12.5, 1.00),
        (4.35, 15.3, 11.6, 0.97),
    ):
        ring = np.column_stack(
            (rx * scale * wobble * np.cos(angles), ry * scale * wobble * np.sin(angles), np.full(n, z))
        )
        rings.append(ring)
    vertices = np.vstack((*rings, [[0, 0, 0], [0, 0, 5.0]]))
    bottom_center = 3 * n
    top_center = 3 * n + 1
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((bottom_center, i, j))
        faces.append((i, j, n + j))
        faces.append((i, n + j, n + i))
        faces.append((n + i, n + j, 2 * n + j))
        faces.append((n + i, 2 * n + j, 2 * n + i))
        faces.append((top_center, 2 * n + j, 2 * n + i))
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    mesh.fix_normals()
    return mesh


def sloped_panel(root, tip, width, top_offset=0.75):
    """Parallelogram slab; bottom face has the requested slope."""
    root = np.asarray(root, dtype=float)
    tip = np.asarray(tip, dtype=float)
    y0, y1 = -width / 2, width / 2
    vertices = []
    for y in (y0, y1):
        for p, dz in ((root, 0), (tip, 0), (tip, top_offset), (root, top_offset)):
            vertices.append((p[0], p[1] + y, p[2] + dz))
    vertices = np.asarray(vertices)
    faces = np.array(
        [
            (0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6),
            (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2),
            (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0),
        ]
    )
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    mesh.fix_normals()
    return mesh


def crystal_blade(x, y, thickness, depth, lower_h, tip_h, base_z=4.0):
    """Thin, measurable wall with a pointed crystal tip."""
    z1 = base_z + lower_h
    z2 = z1 + tip_h
    box = trimesh.creation.box(extents=(thickness, depth, lower_h + 0.4))
    box.apply_translation((x, y, base_z + lower_h / 2))
    x0, x1 = x - thickness / 2, x + thickness / 2
    y0, y1 = y - depth / 2, y + depth / 2
    vertices = np.array(
        [
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
            (x, y0, z2), (x, y1, z2),
        ]
    )
    faces = np.array(
        [
            (0, 2, 1), (0, 3, 2),
            (0, 1, 4), (2, 3, 5),
            (0, 4, 5), (0, 5, 3),
            (1, 2, 5), (1, 5, 4),
        ]
    )
    tip = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    tip.fix_normals()
    return [box, tip]


def text_polygons(text, size):
    """Even-odd filled font contours, including real holes in 0/6/8."""
    path = TextPath((0, 0), text, size=size, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    contours = []
    for points in path.to_polygons(closed_only=True):
        poly = Polygon(points)
        if poly.is_valid and poly.area > 1e-5:
            contours.append(poly)
        elif poly.area > 1e-5:
            contours.append(poly.buffer(0))
    lines = unary_union([LineString(p.exterior.coords) for p in contours])
    selected = []
    for face in polygonize(lines):
        point = face.representative_point()
        depth = sum(p.contains(point) for p in contours)
        if depth % 2 == 1:
            selected.append(face)
    return selected


def raised_label(text, x, y, z, size=1.55, height=0.30):
    meshes = []
    for poly in text_polygons(text, size):
        mesh = trimesh.creation.extrude_polygon(poly, height=height, engine="earcut")
        meshes.append(mesh)
    if not meshes:
        return []
    combined = trimesh.boolean.union(meshes, engine="manifold")
    bounds = combined.bounds
    combined.apply_translation((x - (bounds[0][0] + bounds[1][0]) / 2, y - (bounds[0][1] + bounds[1][1]) / 2, z))
    return [combined]


def export_3mf(path, mesh, title):
    """Minimal standards-compliant 3MF with millimetre units."""
    vertices = np.asarray(mesh.vertices)
    faces = np.asarray(mesh.faces)
    xml = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        "<metadata name=" + '"Title"' + ">" + title + "</metadata>",
        '<metadata name="Application">DRAKON K-30 generator</metadata>',
        "<resources><object id=\"1\" type=\"model\" name=\"" + title + "\"><mesh><vertices>",
    ]
    xml.extend(
        f'<vertex x="{v[0]:.5f}" y="{v[1]:.5f}" z="{v[2]:.5f}"/>' for v in vertices
    )
    xml.append("</vertices><triangles>")
    xml.extend(f'<triangle v1="{f[0]}" v2="{f[1]}" v3="{f[2]}"/>' for f in faces)
    xml.append("</triangles></mesh></object></resources><build><item objectid=\"1\"/></build></model>")
    model_xml = "".join(xml).encode("utf-8")
    content_types = b'''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>'''
    rels = b'''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>'''
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("3D/3dmodel.model", model_xml)


def build_model():
    parts = [rock_base()]

    # Body, belly and seated haunches.
    parts += [
        ellipsoid((0, 0, 13.5), (5.3, 4.4, 7.0)),
        ellipsoid((0, -3.45, 12.6), (3.8, 1.8, 5.0)),
        ellipsoid((0, 0.2, 19.0), (3.8, 3.5, 4.5)),
        ellipsoid((-4.0, -1.0, 8.5), (2.6, 2.9, 3.1)),
        ellipsoid((4.0, -1.0, 8.5), (2.6, 2.9, 3.1)),
    ]

    # Feet, three toes per foot, and small claws.
    for side in (-1, 1):
        parts.append(ellipsoid((side * 3.8, -4.2, 5.0), (2.3, 3.0, 1.5)))
        for toe in (-1, 0, 1):
            x = side * 3.8 + toe * 0.9
            parts.append(ellipsoid((x, -6.35, 4.55), (0.65, 1.15, 0.60), 2))
            parts.append(cone((x, -7.1, 4.55), (x, -7.9, 4.45), 0.34, 20))

    # Head, muzzle, ears and swept horns.
    parts += [
        ellipsoid((0, -1.3, 23.2), (4.8, 4.2, 4.4)),
        ellipsoid((0, -4.8, 21.6), (3.2, 2.6, 1.9)),
        ellipsoid((0, -4.9, 20.75), (2.7, 2.0, 0.85)),
    ]
    for side in (-1, 1):
        parts.append(cone((side * 4.0, 0.1, 25.3), (side * 6.1, 1.6, 27.0), 1.25, 28))
        parts += [
            frustum((side * 2.7, -0.2, 26.7), (side * 3.35, 1.0, 29.4), 1.20, 0.72, 32),
            frustum((side * 3.35, 1.0, 29.4), (side * 3.8, 2.8, 32.0), 0.72, 0.05, 32),
        ]
        # Eyes and raised pupils read as relief even in one colour.
        parts.append(ellipsoid((side * 2.4, -4.85, 23.9), (1.05, 0.85, 1.05), 3))
        parts.append(ellipsoid((side * 2.55, -5.60, 23.9), (0.43, 0.30, 0.48), 2))
        parts += capsule((side * 1.2, -4.85, 24.95), (side * 3.8, -3.25, 25.15), 0.40, 20)

    # Arms hugging a small egg.
    for side in (-1, 1):
        parts += capsule((side * 4.2, -2.3, 16.0), (side * 4.8, -4.3, 12.8), 1.20)
        parts += capsule((side * 4.8, -4.3, 12.8), (side * 3.2, -5.0, 10.8), 0.92)
        parts.append(ellipsoid((side * 3.2, -5.0, 10.8), (1.25, 1.0, 1.15)))
        for offset in (-0.45, 0.45):
            parts.append(cone((side * 3.2 + offset, -5.7, 10.7), (side * 3.2 + offset, -6.8, 10.4), 0.27, 16))
    parts.append(ellipsoid((0, -5.1, 11.0), (2.5, 1.8, 3.0)))

    # Tail: a tapered, curled chain lying on the plinth.
    tail = [
        ((0, 3.5, 10.0), 2.00),
        ((5.5, 6.3, 8.0), 1.72),
        ((9.5, 4.0, 6.2), 1.35),
        ((10.0, -0.5, 5.3), 1.05),
        ((7.5, -5.0, 5.2), 0.75),
        ((3.0, -6.7, 5.3), 0.38),
        ((1.4, -6.4, 5.5), 0.06),
    ]
    for (p0, r0), (p1, r1) in zip(tail[:-1], tail[1:]):
        parts.append(frustum(p0, p1, r0, r1, 28))
        parts.append(ellipsoid(p0, (r0 * 0.98,) * 3, 2))

    # Wings as three feathered, testable overhangs per side.
    # The lower face angles are 60, 45 and 30 degrees above horizontal.
    wing_specs = ((60.0, 2.4, 15.5, 1.8), (45.0, 4.0, 18.0, 2.0), (30.0, 5.6, 20.5, 2.2))
    rise = 6.5
    for side in (-1, 1):
        parts += capsule((side * 3.5, 2.4, 16.0), (side * 3.5, 5.6, 21.0), 0.60)
        for angle, y, root_z, width in wing_specs:
            run = rise / math.tan(math.radians(angle))
            root = (side * 3.6, y, root_z)
            tip = (side * (3.6 + run), y, root_z + rise)
            parts.append(sloped_panel(root, tip, width, 0.75))
            parts += capsule(root, tip, 0.43, 20)
            parts.append(ellipsoid(tip, (0.48, width * 0.48, 0.55), 2))

    # Rear wall-thickness gauges: .4/.6/.8/1.0 mm straight lower sections.
    wall_specs = (
        (-12.0, 0.4, 3.4, 1.5),
        (-8.7, 0.6, 4.2, 1.7),
        (-5.4, 0.8, 3.7, 1.6),
        (-2.1, 1.0, 4.5, 1.8),
    )
    for x, thickness, lower_h, tip_h in wall_specs:
        parts += crystal_blade(x, 8.0, thickness, 2.6, lower_h, tip_h)

    # Three external cone tests: 10/20/30 degree half-angles.
    cone_specs = ((3.8, 6.0, 10.0), (8.3, 5.0, 20.0), (12.2, 4.0, 30.0))
    for x, height, half_angle in cone_specs:
        radius = height * math.tan(math.radians(half_angle))
        parts.append(cone((x, 8.2, 4.0), (x, 8.2, 4.0 + height), radius, 48))

    hole_diameters = (0.6, 0.8, 1.0, 1.5, 2.0, 3.0)
    hole_x = (-12.0, -7.2, -2.4, 2.4, 7.2, 12.0)

    solid = trimesh.boolean.union(parts, engine="manifold", check_volume=True)

    # Front horizontal gauging holes, engraved diameter callouts and facial details.
    cutters = []
    for diameter, x in zip(hole_diameters, hole_x):
        label = f"{round(diameter * 10):02d}"  # 06 means 0.6 mm, etc.
        cutters += raised_label(label, x, -8.7, 4.00, size=1.45, height=1.50)
    for diameter, x in zip(hole_diameters, hole_x):
        cutters.append(cylinder_between((x, -15.0, 2.2), (x, -7.0, 2.2), diameter / 2, 40))
    cutters.append(cylinder_between((-1.8, -7.28, 20.7), (1.8, -7.28, 20.7), 0.16, 16))
    for side in (-1, 1):
        cutters.append(ellipsoid((side * 1.0, -7.15, 22.0), (0.31, 0.22, 0.30), 2))
        cutters.append(cylinder_between((side * 1.75, -7.20, 20.75), (side * 2.15, -7.05, 21.0), 0.13, 12))
    solid = trimesh.boolean.difference([solid] + cutters, engine="manifold", check_volume=True)
    solid.remove_unreferenced_vertices()
    solid.fix_normals()
    return solid


def validate_and_report(mesh):
    bodies = mesh.split(only_watertight=False)
    report = {
        "name": "DRAKON K-30",
        "units": "mm",
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "positive_volume": bool(mesh.is_volume),
        "connected_components": int(len(bodies)),
        "vertices": int(len(mesh.vertices)),
        "triangles": int(len(mesh.faces)),
        "bounds_mm": np.round(mesh.bounds, 4).tolist(),
        "extents_mm": np.round(mesh.extents, 4).tolist(),
        "volume_mm3": round(float(mesh.volume), 3),
        "surface_area_mm2": round(float(mesh.area), 3),
        "degenerate_faces": int(np.sum(mesh.area_faces < 1e-8)),
        "features": {
            "horizontal_holes_mm": [0.6, 0.8, 1.0, 1.5, 2.0, 3.0],
            "wall_gauges_mm": [0.4, 0.6, 0.8, 1.0],
            "wing_lower_face_angles_from_horizontal_deg": [60, 45, 30],
            "cone_half_angles_deg": [10, 20, 30],
            "hole_axis": "Y, from the front face; blind depth about 6 mm",
            "supports": "No supports intended; the 30 degree wing is a deliberate stress test.",
        },
    }
    if not all(
        (
            report["watertight"],
            report["winding_consistent"],
            report["positive_volume"],
            report["connected_components"] == 1,
            report["degenerate_faces"] == 0,
        )
    ):
        raise RuntimeError(json.dumps(report, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "examples" / "calibration_dragon",
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    mesh = build_model()
    report = validate_and_report(mesh)

    stl_path = args.output / "drakon_k30.stl"
    threemf_path = args.output / "drakon_k30.3mf"
    report_path = args.output / "drakon_k30.report.json"
    mesh.export(stl_path, file_type="stl")
    export_3mf(threemf_path, mesh, "DRAKON K-30")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"Wrote {stl_path}")
    print(f"Wrote {threemf_path}")


if __name__ == "__main__":
    main()