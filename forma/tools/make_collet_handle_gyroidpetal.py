#!/usr/bin/env python3
"""Three separate hollow petals with internal gyroid filling.

This is intentionally different from the previous central-cavity variant.
The exterior is preserved except for the requested limiter revision: the
lower R1.58 and slightly smaller upper R1.55 hemispheres almost touch the
opposite slot wall (0.02/0.05 mm static gaps).  Each of the three petals
receives its own enclosed cavity.  Each cavity starts close to the petal
root and continues through most of the petal length.  A real gyroid sheet
is modelled inside each cavity and fused to the surrounding shell; it is
not merely a slicer preview or an instruction to enable sparse infill.

The customer did not specify wall or infill dimensions.  The explicit CAD
assumptions are a 1.00 mm inner shell and 0.80 mm outer/side/root shell, a
4.00 mm gyroid period and 0.45 mm gyroid sheet.  Short radial bridges fuse
the gyroid to both walls.  The tapered tip stays solid where the two shells
meet near Z90.5.  These values are not customer dimensions.  The model is
unprinted; strength, flexibility, fatigue, cap fit and print quality are
unverified.
"""
from __future__ import annotations

import math
from pathlib import Path
import sys

import manifold3d as mf
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from forma.mesher import mesh_field  # noqa: E402
from forma.run import build  # noqa: E402
import make_collet_handle_bumpswap as bumpswap  # noqa: E402

OUT = bumpswap.OUT
ASSEMBLY = OUT / "collet_handle_reinforced_gyroidpetal.forma"
PRINT_PLATE = OUT / "collet_handle_reinforced_gyroidpetal_print_plate.forma"
BODY_STL = OUT / "collet_handle_reinforced_gyroidpetal_body.stl"

# Explicit CAD assumptions, not customer dimensions.
INNER_SHELL = 1.00
OUTER_SHELL = 0.80
ROOT_SKIN = 0.80
GYROID_PERIOD = 4.00
GYROID_SHEET = 0.45
GRID_STEP = 0.10
CAVITY_BOTTOM_Z = 71.0 + ROOT_SKIN
CAVITY_TOP_Z = 92.0
PETAL_HALF_ANGLE_DEG = 27.0
BORE_RADIUS = 2.0
INNER_CAVITY_R = BORE_RADIUS + INNER_SHELL
CAVITY_BLEND = 0.35
GYROID_CLEARANCE = 0.15
BRIDGE_RADIUS = 0.35
BRIDGE_Z = (72.5, 76.0, 80.0, 84.0, 87.5, 90.0)
PETAL_COUNT = 3

# Revised petal limiters: both are enlarged until they almost touch the
# opposite slot wall.  The upper limiter remains slightly smaller.
# Centres stay on the +Y wall (Y=0.8); the opposite wall is at Y=-0.8,
# hence nominal static gaps are 1.6-R = 0.02 and 0.05 mm respectively.
BUMP_LOWER_R = 1.58
BUMP_UPPER_R = 1.55
PREVIOUS_BUMP_LOWER_R = 1.40
PREVIOUS_BUMP_UPPER_R = 1.20
CAP_THREAD_BASE_D = bumpswap.CAP_THREAD_BASE_D
CAP_CONE_PINCH = bumpswap.CAP_CONE_PINCH
CAP_CONE_TIP_D = bumpswap.CAP_CONE_TIP_D
PETAL_TIP_D = bumpswap.PETAL_TIP_D
ROOT_FILLET = bumpswap.ROOT_FILLET
SKIRT_HEIGHT = bumpswap.SKIRT_HEIGHT
GUSSET_REACH = bumpswap.GUSSET_REACH
GUSSET_HEIGHT = bumpswap.GUSSET_HEIGHT
GUSSET_WIDTH = bumpswap.GUSSET_WIDTH
SLOT_GUARD_GAP = bumpswap.SLOT_GUARD_GAP
FLEX_THREAD_START_Z = bumpswap.FLEX_THREAD_START_Z
_surface_x = bumpswap._surface_x
f = bumpswap.f


def root_radius(z):
    """Unthreaded petal root radius: 5 mm, then the Ø10 -> Ø7 cone."""
    z = np.asarray(z, dtype=np.float64)
    return np.where(z <= 83.0, 5.0, 5.0 - (z - 83.0) * (1.5 / 11.0))


def outer_cavity_radius(z):
    return root_radius(z) - OUTER_SHELL


def _smooth_min(a, b, radius):
    h = np.maximum(radius - np.abs(a - b), 0.0) / radius
    return np.minimum(a, b) - h * h * radius * 0.25


def cavity_field(u, v, z):
    """Approximate signed distance, positive inside one petal cavity."""
    r = np.hypot(u, v)
    angle = np.abs(np.arctan2(v, u))
    half_angle = math.radians(PETAL_HALF_ANGLE_DEG)
    radial_inner = r - INNER_CAVITY_R
    radial_outer = outer_cavity_radius(z) - r
    angular = (half_angle - angle) * r
    bottom = z - CAVITY_BOTTOM_Z
    top = CAVITY_TOP_Z - z
    value = _smooth_min(radial_inner, radial_outer, CAVITY_BLEND)
    value = _smooth_min(value, angular, CAVITY_BLEND)
    value = _smooth_min(value, bottom, CAVITY_BLEND)
    value = _smooth_min(value, top, CAVITY_BLEND)
    return value


def _grid():
    # Local radial/tangential/z box, shared by the cavity and gyroid fields.
    u = np.arange(2.20, 4.60 + GRID_STEP * 0.5, GRID_STEP)
    v = np.arange(-2.30, 2.30 + GRID_STEP * 0.5, GRID_STEP)
    z = np.arange(CAVITY_BOTTOM_Z - 0.50,
                  CAVITY_TOP_Z + 0.50 + GRID_STEP * 0.5, GRID_STEP)
    return np.meshgrid(u, v, z, indexing="ij")


def _to_manifold(vertices, faces):
    if len(vertices) == 0 or len(faces) == 0:
        raise ValueError("Empty gyroid-petal field mesh")
    mesh = mf.Mesh(
        vert_properties=np.asarray(vertices, dtype=np.float32),
        tri_verts=np.asarray(faces, dtype=np.uint32),
    )
    result = mf.Manifold(mesh)
    if result.status() != mf.Error.NoError:
        raise ValueError(f"Invalid petal mesh: {result.status()}")
    if result.volume() < 0:
        raise ValueError("Inward-facing petal mesh")
    return result


def _field_mesh(values, origin):
    vertices, faces = mesh_field(
        -np.asarray(values, dtype=np.float32),
        origin=origin,
        spacing=GRID_STEP,
        level=0.0,
    )
    return _to_manifold(vertices, faces)


def _gyroid_sheet_field(u, v, z):
    k = 2.0 * math.pi / GYROID_PERIOD
    x, y, zz = k * u, k * v, k * z
    sx, cx = np.sin(x), np.cos(x)
    sy, cy = np.sin(y), np.cos(y)
    sz, cz = np.sin(zz), np.cos(zz)
    g = sx * cy + sy * cz + sz * cx
    gx = k * (cx * cy - sz * sx)
    gy = k * (-sx * sy + cy * cz)
    gz = k * (-sy * sz + cz * cx)
    gradient = np.sqrt(gx * gx + gy * gy + gz * gz)
    gradient = np.maximum(gradient, 0.30 * k)
    distance_to_sheet = np.abs(g) / gradient
    return GYROID_SHEET * 0.5 - distance_to_sheet


def _fusion_bridge(z, center_deg):
    """Short radial bridge fusing the gyroid to both petal walls."""
    u0 = INNER_CAVITY_R - 0.25
    u1 = float(outer_cavity_radius(z)) + 0.25
    length = u1 - u0
    if length <= 0.2:
        raise ValueError(f"No room for gyroid fusion bridge at Z{z}")
    bridge = mf.Manifold.cylinder(
        length, BRIDGE_RADIUS, BRIDGE_RADIUS, 32)
    local = np.array([[0.0, 0.0, 1.0, u0],
                      [0.0, 1.0, 0.0, 0.0],
                      [-1.0, 0.0, 0.0, z]], dtype=np.float64)
    return _rotate_local(bridge.transform(local), center_deg)


def _rotate_local(manifold, center_deg):
    angle = math.radians(center_deg)
    c, s = math.cos(angle), math.sin(angle)
    matrix = np.array([[c, -s, 0.0, 0.0],
                       [s, c, 0.0, 0.0],
                       [0.0, 0.0, 1.0, 0.0]], dtype=np.float64)
    return manifold.transform(matrix)


def _component_filter(manifold, minimum=0.01):
    return [p for p in manifold.decompose() if p.volume() > minimum]


def _with_limiter_radii(text, lower, upper):
    """Apply this revision's two near-touching limiter radii to a scene."""
    text = bumpswap._parameter(
        text, "bump_lower_r", lower, 0.7, 1.60, 0.01,
        "Нижняя полусфера-ограничитель, почти касается соседнего лепестка")
    text = bumpswap._parameter(
        text, "bump_upper_r", upper, 0.4, 1.80, 0.01,
        "Верхняя полусфера-ограничитель, чуть меньше")
    old_comment = (
        "# В каждой из трёх щелей: нижняя R1,4 на Z74,5 и верхняя R1,2 на Z78,5.\n"
        "# Полусферы переставлены по запросу: большая снизу, меньшая сверху.\n"
        "# Центры на стенке Y=0,8; статические зазоры до противоположной стенки\n"
        "# 0,2 и 0,4 мм. Это геометрические упоры, а не подтверждение ресурса.")
    new_comment = (
        f"# В каждой из трёх щелей: нижняя R{lower:.2f} на Z74,5 и верхняя "
        f"R{upper:.2f} на Z78,5.\n"
        "# По запросу обе почти касаются соседнего лепестка; вторая остаётся\n"
        "# чуть меньше. Центры на стенке Y=0,8; статические зазоры до\n"
        f"# противоположной стенки {1.6-lower:.2f} и {1.6-upper:.2f} мм.\n"
        "# Это геометрические упоры, а не подтверждение ресурса.")
    if old_comment in text:
        text = text.replace(old_comment, new_comment)
    if f"param bump_lower_r={lower:g} " not in text:
        raise ValueError("Revised lower limiter was not applied")
    if f"param bump_upper_r={upper:g} " not in text:
        raise ValueError("Revised upper limiter was not applied")
    return text


def make_petals():
    """Return one cavity, one gyroid lattice and fusion bridges per petal."""
    cavities = []
    lattices = []
    bridge_sets = []
    origin = (2.20, -2.30, CAVITY_BOTTOM_Z - 0.50)
    for index in range(PETAL_COUNT):
        center = 60.0 + index * 120.0
        u, v, z = _grid()
        cavity_phi = cavity_field(u, v, z)
        cavity = _field_mesh(cavity_phi, origin)
        cavity = _rotate_local(cavity, center)

        sheet_phi = _gyroid_sheet_field(u, v, z)
        # Keep the sheet 0.15 mm clear of the cavity walls.  Explicit radial
        # bridges, rather than a tangent sheet/wall intersection, fuse it to
        # the shell and avoid fragile feather-edge triangles.
        lattice_phi = np.minimum(cavity_phi - GYROID_CLEARANCE, sheet_phi)
        lattice = _field_mesh(lattice_phi, origin)
        lattice = _rotate_local(lattice, center)
        pieces = _component_filter(lattice)
        if not pieces:
            raise ValueError(f"Petal {index + 1} has no gyroid lattice")
        lattice = mf.Manifold.batch_boolean(pieces, mf.OpType.Add)
        bridges = [_fusion_bridge(zz, center) for zz in BRIDGE_Z]
        cavities.append(cavity)
        lattices.append(lattice)
        bridge_sets.append(bridges)
    return cavities, lattices, bridge_sets


def make_body(bump_lower_r=BUMP_LOWER_R, bump_upper_r=BUMP_UPPER_R):
    text = _with_limiter_radii(
        bumpswap.assembly_content(), bump_lower_r, bump_upper_r)
    result = build(text, base_dir=bumpswap.OUT, analyze_model=False)
    if not result.ok:
        raise ValueError(f"Limiter base failed: {result.error}")
    base = next(o for o in result.visible_solids() if o.name == "ручка")
    cavities, lattices, bridge_sets = make_petals()
    cavity_union = mf.Manifold.batch_boolean(cavities, mf.OpType.Add)
    shell = mf.Manifold.batch_boolean(
        [base.manifold, cavity_union], mf.OpType.Subtract)
    bridges = [b for group in bridge_sets for b in group]
    body = mf.Manifold.batch_boolean(
        [shell] + lattices + bridges, mf.OpType.Add)

    # Discard only microscopic mesh islands.  A real disconnected lattice
    # island is not hidden by this filter: validation below requires one body.
    pieces = _component_filter(body, minimum=0.001)
    body = mf.Manifold.batch_boolean(pieces, mf.OpType.Add)
    body = body.remove_degenerates()
    if len(body.decompose()) != 1:
        raise ValueError("Gyroid petals are not fused into one body")
    return base.manifold, shell, body, cavities, lattices, bridge_sets


def export_body_stl(body):
    mesh = body.to_mesh()
    vertices = np.asarray(mesh.vert_properties, dtype=np.float64)[:, :3]
    faces = np.asarray(mesh.tri_verts, dtype=np.int64)
    OUT.mkdir(parents=True, exist_ok=True)
    trimesh.Trimesh(vertices=vertices, faces=faces, process=False).export(
        BODY_STL)
    return BODY_STL


def common_geometry() -> str:
    # The visible body comes from the exact generated gyroid mesh.  The
    # original body is still evaluated to construct the unchanged cap, then
    # hidden so it cannot overlap the imported petal body.
    return _with_limiter_radii(
        bumpswap.common_geometry(), BUMP_LOWER_R, BUMP_UPPER_R) + f'''
# Три отдельные внутренние полости лепестков с настоящим гироидом.
# Резьба, корни и остальные внешние элементы сохранены; увеличены только
# две полусферы-ограничителя в каждой щели.
hide ручка
ручка_героид = import file={BODY_STL.name} unit=mm
'''


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка: обжимной конус колпачка действует на тонкостенные лепестки.
колпачок_сборка = translate [колпачок] offset=[0,0,z_stem]
'''


def plate_content() -> str:
    return common_geometry() + '''
# Печатная раскладка: рукоятка на заднем торце, колпачок на открытом торце.
на_столе_колпачок = translate [колпачок] offset=[48,0,0]
на_столе_ручка = translate [ручка_героид] offset=[0,0,0]
'''


def outputs():
    return {ASSEMBLY: assembly_content(), PRINT_PLATE: plate_content()}


def main():
    base, shell, body, cavities, lattices, bridge_sets = make_body()
    export_body_stl(body)
    for path, text in outputs().items():
        path.write_text(text, encoding="utf-8")
        print("Wrote", path)
    print("Wrote", BODY_STL)
    print(f"Bumpswap volume: {base.volume():.6f} mm^3")
    print(f"Gyroid-petal volume: {body.volume():.6f} mm^3")
    print("Petal cavities:", [round(c.volume(), 6) for c in cavities])
    print("Gyroid sheets:", [round(g.volume(), 6) for g in lattices])
    print("Fusion bridges:", [[round(b.volume(), 6) for b in group]
                              for group in bridge_sets])
    print("Body triangles:", len(body.to_mesh().tri_verts))


if __name__ == "__main__":
    main()
