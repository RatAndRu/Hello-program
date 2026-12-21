#!/usr/bin/env python3
"""NF-30 mini: one support-free model for 0.2/0.4/0.6 mm nozzle tests.

Dimensions are millimetres.  The model combines a 30 x 30 mm base,
an 11 x 12 mm gauge block with 3 mm and 2 mm holes, four pins,
four holes, three thin ribs and an 8 mm bridge.

Dependencies for rebuilding only: numpy, trimesh, manifold3d.
    pip install numpy trimesh manifold3d
    python3 nozzle_test_mini.py
"""
from pathlib import Path
import numpy as np
import trimesh
from manifold3d import Manifold

OUT = Path(__file__).resolve().parent


def box(x0, y0, z0, x1, y1, z1):
    return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cyl(x, y, z0, height, diameter, quality=64):
    return Manifold.cylinder(height, diameter / 2, quality=quality).translate([x, y, z0])


def build():
    # Rounded-rectangle base, 1 mm thick.
    base = box(-13, -15, 0, 13, 15, 1)
    base += box(-15, -13, 0, 15, 13, 1)
    for x in (-13, 13):
        for y in (-13, 13):
            base += cyl(x, y, 0, 1, 4, 32)

    # Dimensional block: 11 x 12 x 5.5 mm, with vertical and horizontal holes.
    gauge = box(-11, -1, 1, 0, 11, 6.5)
    gauge -= cyl(-5.5, 5, 1, 5.5, 3.0)
    cross_hole = Manifold.cylinder(14, 1.0, quality=64).rotate([90, 0, 0])
    gauge -= cross_hole.translate([-5.5, 12, 4])

    # Four resolution pins, diameters 0.8/1.0/1.3/1.6 mm.
    pins = []
    for x, y, diameter in ((5, 7, 0.8), (10, 7, 1.0),
                           (5, 1, 1.3), (10, 1, 1.6)):
        pins.append(cyl(x, y, 1, 4, diameter, 48))

    # Thin-wall ladder: 0.24/0.42/0.60 mm, 8 x 2.5 mm each.
    ribs = []
    for y, thickness in ((-9, 0.24), (-6, 0.42), (-3, 0.60)):
        ribs.append(box(-11, y - thickness / 2, 1, -3, y + thickness / 2, 3.5))

    # Hole plate, 2 mm thick: diameters 0.5/0.8/1.2/1.8 mm.
    plate = box(3, -10, 1, 13, -2.5, 3)
    for x, y, diameter in ((5, -7.5, 0.5), (8, -7.5, 0.8),
                           (11, -7.5, 1.2), (8, -4, 1.8)):
        plate -= cyl(x, y, 1, 2, diameter, 48)

    # 8 mm unsupported bridge between two 2 x 2 mm pillars.
    bridge = box(2, 9, 1, 4, 11, 5)
    bridge += box(12, 9, 1, 14, 11, 5)
    bridge += box(2, 9, 5, 14, 11, 6)

    model = base + gauge
    for part in (*pins, *ribs, plate, bridge):
        model += part
    return model


def main():
    model = build()
    if model.status().name != "NoError":
        raise RuntimeError(model.status())
    mesh_data = model.to_mesh()
    vertices = np.asarray(mesh_data.vert_properties)[:, :3]
    faces = np.asarray(mesh_data.tri_verts)
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    if not mesh.is_watertight:
        raise RuntimeError("result is not watertight")
    mesh.export(OUT / "nozzle_test_mini.stl")
    try:
        mesh.export(OUT / "nozzle_test_mini.3mf")
    except Exception as exc:
        print(f"3MF export skipped: {exc}")
    bb = model.bounding_box()
    lo, hi = bb[:3], bb[3:]
    print(f"size: {hi[0]-lo[0]:.2f} x {hi[1]-lo[1]:.2f} x {hi[2]-lo[2]:.2f} mm")
    print(f"volume: {model.volume():.1f} mm^3")
    print(f"triangles: {len(mesh.faces)}")
    print(f"watertight: {mesh.is_watertight}")


if __name__ == "__main__":
    main()
