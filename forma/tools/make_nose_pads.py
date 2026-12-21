#!/usr/bin/env python3
"""Generate soft TPU glasses nose pads as a ready-to-import 3MF.

Default fit (all dimensions in millimetres):
  * two compact smooth convex pads, approximately 8.5 x 12 mm, with a fully
    rounded oval outline and no flat bottom or sharp side edges;
  * 2.0 mm maximum thickness at the centre;
  * deep blind mounting pockets for rectangular stems 2.0 x 3.0 and
    2.0 x 4.0 mm, with a small insertion clearance;
  * a flexible retaining skirt inside each pocket opening.

The script is intentionally parametric: change PAD_LENGTH, PAD_WIDTH,
POCKET_CLEARANCE, or POCKET_DEPTH below and rerun.  It writes only new files in
forma/examples/nose_pads and never overwrites the source drawing.

Dependencies for regeneration:
    python -m pip install numpy trimesh manifold3d pillow
Run:
    python forma/tools/make_nose_pads.py
"""
from __future__ import annotations

import math
import struct
import zipfile
from pathlib import Path

import manifold3d
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "examples" / "nose_pads"
OUT.mkdir(parents=True, exist_ok=True)

# ---- user-editable dimensions (mm) -----------------------------------------
PAD_WIDTH = 8.5
PAD_LENGTH = 12.0
PAD_THICKNESS = 2.00             # smooth convex body, 1.00 mm per side at centre
POCKET_CLEARANCE = 0.10         # small insertion clearance; the lip provides grip
POCKET_DEPTH = 1.00             # blind rectangular mounting pocket
POCKET_Y = 0.0                  # pocket centred in the pad
LIP_HEIGHT = 0.40               # retaining skirt inside the top of the pocket
LIP_TOP_BELOW_APEX = 0.18       # keeps the rectangular skirt below the dome
LIP_INSET = 0.12                # opening is smaller than the stem
STEMS = ((2.0, 3.0), (2.0, 4.0))
GRID_EDGE = 0.30                # smaller = finer mesh
OBJECT_GAP = 9.0


def rounded_box_inside(x: float, y: float, hx: float, hy: float, r: float) -> float:
    """Positive inside a rounded rectangle, negative outside."""
    qx = abs(x) - (hx - r)
    qy = abs(y) - (hy - r)
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    inside = min(max(qx, qy), 0.0)
    return -(outside + inside - r)


def make_pad(stem_w: float, stem_l: float) -> manifold3d.Manifold:
    pocket_w = stem_w + POCKET_CLEARANCE
    pocket_l = stem_l + POCKET_CLEARANCE
    lip_opening_w = pocket_w - 2.0 * LIP_INSET
    lip_opening_l = pocket_l - 2.0 * LIP_INSET
    lip_outer_w = pocket_w + 0.12       # slight overlap into the body wall
    lip_outer_l = pocket_l + 0.12
    pocket_bottom = PAD_THICKNESS - POCKET_DEPTH
    lip_top = PAD_THICKNESS - LIP_TOP_BELOW_APEX
    lip_bottom = lip_top - LIP_HEIGHT

    def sdf(x: float, y: float, z: float) -> float:
        # A fully smooth, convex oval pebble/dome.  Both the outside and the
        # underside curve; the outline has no straight segments or sharp rim.
        a = PAD_WIDTH * 0.5
        b = PAD_LENGTH * 0.5
        c = PAD_THICKNESS * 0.5
        q = math.sqrt((x / a) ** 2 + (y / b) ** 2 + ((z - c) / c) ** 2)
        body = (1.0 - q) * min(a, b, c)

        # The only rectangular feature: a deep blind mounting pocket.
        pd = rounded_box_inside(x, y - POCKET_Y, pocket_w / 2, pocket_l / 2, 0.20)
        pocket = min(pd, z - pocket_bottom, PAD_THICKNESS + 0.20 - z)
        drilled = min(body, -pocket)

        # Retaining skirt *inside* the pocket opening.  Its free opening is
        # smaller than the stem, so the thin TPU lip compresses and holds it.
        outer = rounded_box_inside(
            x, y - POCKET_Y, lip_outer_w / 2, lip_outer_l / 2, 0.24
        )
        inner = rounded_box_inside(
            x, y - POCKET_Y, lip_opening_w / 2, lip_opening_l / 2, 0.16
        )
        lip_ring = min(outer, -inner)
        lip = min(lip_ring, z - lip_bottom, lip_top - z)
        return max(drilled, lip)

    bounds = [
        -PAD_WIDTH / 2 - 0.5, -PAD_LENGTH / 2 - 0.5, -0.3,
        PAD_WIDTH / 2 + 0.5, PAD_LENGTH / 2 + 0.5, PAD_THICKNESS + 0.3,
    ]
    pad = manifold3d.Manifold.level_set(sdf, bounds, GRID_EDGE, 0.0, 0.003)
    return pad


def to_trimesh(obj: manifold3d.Manifold) -> trimesh.Trimesh:
    mesh = obj.to_mesh()
    vertices = np.asarray(mesh.vert_properties)[:, :3]
    faces = np.asarray(mesh.tri_verts)
    result = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    result.remove_unreferenced_vertices()
    return result


def write_3mf(path: Path, meshes: list[trimesh.Trimesh], names: list[str]) -> None:
    object_xml = []
    for idx, (mesh, name) in enumerate(zip(meshes, names), 1):
        verts = "\n".join(
            f'          <vertex x="{v[0]:.5f}" y="{v[1]:.5f}" z="{v[2]:.5f}"/>'
            for v in mesh.vertices
        )
        tris = "\n".join(
            f'          <triangle v1="{int(f[0])}" v2="{int(f[1])}" v3="{int(f[2])}"/>'
            for f in mesh.faces
        )
        object_xml.append(
            f'''    <object id="{idx}" name="{name}" type="model">
      <mesh>
        <vertices>
{verts}
        </vertices>
        <triangles>
{tris}
        </triangles>
      </mesh>
    </object>'''
        )
    items = "\n".join(f'    <item objectid="{i}"/>' for i in range(1, len(meshes) + 1))
    model = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US"
       xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
  <metadata name="Title">Soft TPU glasses nose pads</metadata>
  <metadata name="Designer">Parametric generator for RatAndRu/Hello-program</metadata>
  <metadata name="Description">Two rounded TPU nose pads with 2x3 mm and 2x4 mm blind mounting pockets.</metadata>
  <resources>
{chr(10).join(object_xml)}
  </resources>
  <build>
{items}
  </build>
</model>
'''
    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
'''
    rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0"
    Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
'''
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model)


def render_preview(path: Path, meshes: list[trimesh.Trimesh], contact_side: bool = False) -> None:
    W, H, S = 1200, 820, 2
    img = Image.new("RGB", (W * S, H * S), (246, 248, 251))
    draw = ImageDraw.Draw(img)
    view = np.array([1.0, -1.35, -1.05 if contact_side else 1.05])
    view /= np.linalg.norm(view)
    right = np.cross([0.0, 0.0, 1.0], view)
    right /= np.linalg.norm(right)
    up = np.cross(view, right)
    light = np.array([0.25, -0.35, 1.0])
    light /= np.linalg.norm(light)
    colors = [(69, 158, 181), (224, 139, 77)]

    projected = []
    all_xy = []
    for mi, mesh in enumerate(meshes):
        p = mesh.vertices
        xy = np.column_stack((p @ right, p @ up))
        depth = p @ view
        all_xy.append(xy)
        normals = mesh.face_normals
        faces = mesh.faces
        face_depth = depth[faces].mean(axis=1)
        order = np.argsort(face_depth)
        projected.append((mi, xy, faces, normals, order))
    all_xy = np.vstack(all_xy)
    lo = all_xy.min(axis=0)
    hi = all_xy.max(axis=0)
    scale = min((W - 160) / (hi[0] - lo[0]), (H - 210) / (hi[1] - lo[1]))
    center = (lo + hi) / 2

    def screen(pt):
        q = (pt - center) * scale
        return ((W / 2 + q[0]) * S, (H / 2 - 20 - q[1]) * S)

    for mi, xy, faces, normals, order in projected:
        base = np.array(colors[mi])
        for fi in order:
            n = normals[fi]
            shade = 0.48 + 0.52 * max(0.0, float(n @ light))
            col = tuple(np.clip(base * shade, 0, 255).astype(int))
            poly = [screen(xy[v]) for v in faces[fi]]
            draw.polygon(poly, fill=col)

    title = "TPU nose pads — smooth convex dome" if contact_side else "TPU nose pads — rectangular pockets with retaining skirts"
    draw.text((36 * S, 24 * S), title, fill=(27, 39, 51))
    draw.text((36 * S, 52 * S), "2 x 3 mm pocket  |  2 x 4 mm pocket", fill=(76, 89, 104))
    note = "Fully rounded convex outside; no flat bottom." if contact_side else "Pocket/skirt side up. Dimensions in millimetres."
    draw.text((36 * S, H * S - 42 * S), note, fill=(76, 89, 104))
    img = img.resize((W, H), Image.Resampling.LANCZOS)
    img.save(path)


def render_section(path: Path) -> None:
    """Cross-section of the fully rounded convex pad."""
    W, H, S = 1000, 520, 2
    img = Image.new("RGB", (W * S, H * S), (246, 248, 251))
    draw = ImageDraw.Draw(img)
    a = PAD_WIDTH * 0.5
    c = PAD_THICKNESS * 0.5
    xs = np.linspace(-a, a, 300)
    top_pts, bottom_pts = [], []
    for x in xs:
        h = c * math.sqrt(max(0.0, 1.0 - (float(x) / a) ** 2))
        top_pts.append((float(x), c + h))
        bottom_pts.append((float(x), c - h))
    scale = 62 * S
    cx, cy = W * S / 2, H * S * 0.64

    def screen(p):
        return (cx + p[0] * scale, cy - p[1] * scale)

    polygon = [screen(p) for p in top_pts] + [screen(p) for p in reversed(bottom_pts)]
    draw.polygon(polygon, fill=(100, 178, 196))
    draw.line([screen(p) for p in top_pts], fill=(32, 91, 110), width=3 * S)
    draw.line([screen(p) for p in bottom_pts], fill=(32, 91, 110), width=3 * S)
    draw.text((30 * S, 24 * S), "Smooth convex cross-section — no flat bottom", fill=(27, 39, 51))
    draw.text((30 * S, H * S - 42 * S), "Rounded oval outline, convex outside, no sharp side edges.", fill=(76, 89, 104))
    img = img.resize((W, H), Image.Resampling.LANCZOS)
    img.save(path)


def main() -> None:
    raw = []
    for stem in STEMS:
        mesh = to_trimesh(make_pad(*stem))
        # Put the lowest point exactly on Z=0.
        mesh.apply_translation([0, 0, -float(mesh.bounds[0][2])])
        raw.append(mesh)

    spacing = PAD_WIDTH + OBJECT_GAP
    placed = []
    for i, mesh in enumerate(raw):
        m = mesh.copy()
        m.apply_translation([(i - 0.5) * spacing, 0, 0])
        placed.append(m)

    names = [f"Nose pad — stem {w:g}x{l:g} mm" for w, l in STEMS]
    out_3mf = OUT / "nose_pads_tpu.3mf"
    write_3mf(out_3mf, placed, names)

    for i, (mesh, (w, l)) in enumerate(zip(placed, STEMS), 1):
        mesh.export(OUT / f"nose_pad_{w:g}x{l:g}mm.stl")
        print(
            f"{names[i-1]}: {len(mesh.faces)} triangles, "
            f"watertight={mesh.is_watertight}, volume={mesh.volume:.2f} mm^3, "
            f"bounds={np.round(mesh.extents, 3).tolist()}"
        )
    render_preview(OUT / "nose_pads_preview.png", placed, contact_side=True)
    render_preview(OUT / "nose_pads_mounting_side.png", placed, contact_side=False)
    render_section(OUT / "nose_pads_cross_section.png")
    print(f"Wrote {out_3mf}")


if __name__ == "__main__":
    main()
