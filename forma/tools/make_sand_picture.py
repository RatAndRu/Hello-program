#!/usr/bin/env python3
"""Generate the two-sided, fully printed sand-picture prototype.

Primitive convention: Forma ``at=[x,y,z]`` centres X/Y but starts the
solid at Z; box/cylinder heights grow toward +Z.  Lathe points are [radius,Z].

Engineering intent (millimetres, local model axes):
* X — horizontal flipping axis, Y — sand fall direction, Z — picture stack;
* two independent sealed cassettes, pink sakura at the rear and yellow autumn
  in front, each with two reservoirs and ONE removable slotted partition;
* each cassette is closed by its own relief/window/L-ring before the outer
  housing is opened;
* a two-piece screwed housing with tongue-and-groove registration and integral
  half-axles rotates in a separate cradle;
* every manufactured item is plastic.  Sand is the only non-printed material.

This is an editable, unprinted prototype.  Slot dimensions, fill mass, PETG
transparency, seals and the 1/5-minute targets all require physical calibration.
"""
from __future__ import annotations

import math
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "examples" / "sand_art_turner"
ASSEMBLY = OUT / "sand_picture.forma"
PRINT_PLATE = OUT / "sand_picture_print_plate.forma"
EXPLODED = OUT / "sand_picture_exploded.forma"
CASSETTE_EXPLODED = OUT / "sand_picture_cassette_exploded.forma"

# Common mechanical dimensions.
OUTER_R = 68.0
VESSEL_R = 58.0
CAVITY_R = 53.5
GLOW_R = 53.45
WINDOW_R = 54.5
BASE_T = 1.2
GLOW_T = 0.6
CAVITY_Z = BASE_T + GLOW_T                 # 1.8
CAVITY_DEPTH = 7.2
CAVITY_TOP = CAVITY_Z + CAVITY_DEPTH        # 9.0
RELIEF_GASKET_T = 0.2
RELIEF_Z = CAVITY_TOP + RELIEF_GASKET_T     # 9.2
RELIEF_T = 3.6
WINDOW_GASKET_T = 0.2
WINDOW_Z = RELIEF_Z + RELIEF_T + WINDOW_GASKET_T  # 13.0
WINDOW_T = 1.2
RING_TOP = 16.2
SHELL_DEPTH = 19.0
PIVOT_Z = 100.0                             # after turning local Y into global Z
SLOT_X = (-36.0, -18.0, 0.0, 18.0, 36.0)

HEADER = f"""# ДВУСТОРОННЯЯ ПЕСОЧНАЯ КАРТИНА · САКУРА / ОСЕНЬ
# Локальные оси: X — ось переворота, Y — падение песка, Z — стопка слоёв.
# В собранном виде модель поворачивается на +90° вокруг X и поднимается на
# {PIVOT_Z:g} мм: локальная вертикаль Y становится мировой Z.
# Все детали — пластик; песок в сборке условен и в печатную раскладку не входит.
# Это НЕ откалиброванный таймер, не G-code и не подтверждение герметичности.

# Габариты задаются константами tools/make_sand_picture.py; щели ниже —
# живые параметры Forma: меняйте их и перестраивайте модель перед экспортом.
param partition_t=2 min=1.8 max=2.2 step=0.1 label="Толщина сменной перегородки" unit="мм"
param slot_w=0.55 min=0.35 max=1.2 step=0.05 label="Ширина щели · вариант 5 мин" unit="мм"
param slot_l=8 min=4 max=12 step=0.5 label="Длина одной щели · вариант 5 мин" unit="мм"
param slot_w_1min=1 min=0.5 max=1.8 step=0.05 label="Ширина щели · вариант 1 мин" unit="мм"
param slot_l_1min=8 min=4 max=12 step=0.5 label="Длина одной щели · вариант 1 мин" unit="мм"
"""


def f(value: float) -> str:
    return f"{value:.5f}".rstrip("0").rstrip(".")


def expr(value: float | str) -> str:
    """Literal number or a live Forma expression."""
    return value if isinstance(value, str) else f(value)


def profile(points: list[tuple[float, float]]) -> str:
    return "[" + ",".join(f"[{f(x)},{f(y)}]" for x, y in points) + "]"


def ellipse(cx: float, cy: float, rx: float, ry: float, n: int = 48) -> list[tuple[float, float]]:
    return [(cx + rx * math.cos(2 * math.pi * i / n),
             cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def capsule(x1: float, y1: float, x2: float, y2: float, r: float,
            n: int = 12) -> list[tuple[float, float]]:
    """2D capsule, counter-clockwise, used for plastic branches and figure."""
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return ellipse(x1, y1, r, r, 4 * n)
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    pts = []
    # Right side around the second endpoint, then back around the first.
    for i in range(n + 1):
        ang = -math.pi / 2 + math.pi * i / n
        c, s = math.cos(ang), math.sin(ang)
        pts.append((x2 + r * (ux * c + nx * s), y2 + r * (uy * c + ny * s)))
    for i in range(n + 1):
        ang = math.pi / 2 + math.pi * i / n
        c, s = math.cos(ang), math.sin(ang)
        pts.append((x1 + r * (ux * c + nx * s), y1 + r * (uy * c + ny * s)))
    return pts


def ribbon(points: list[tuple[float, float]], half_width: float) -> list[tuple[float, float]]:
    """A smooth-looking constant-width river ribbon around a polyline."""
    left, right = [], []
    for i, (x, y) in enumerate(points):
        if i == 0:
            dx, dy = points[1][0] - x, points[1][1] - y
        elif i == len(points) - 1:
            dx, dy = x - points[i - 1][0], y - points[i - 1][1]
        else:
            dx, dy = points[i + 1][0] - points[i - 1][0], points[i + 1][1] - points[i - 1][1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length, dx / length
        left.append((x + half_width * nx, y + half_width * ny))
        right.append((x - half_width * nx, y - half_width * ny))
    return left + right[::-1]


def relief_holes(prefix: str, season: str) -> list[str]:
    """Sand-visible openings.  Every opening is mirrored about the X axis."""
    a = []
    add = a.append
    crown = []
    if season == "sakura":
        crown_spec = ((-33, 28, 6.5), (-26, 33, 8.0), (-17, 35, 8.5),
                      (-8, 32, 7.5), (-2, 27, 6.0), (-23, 26, 7.0),
                      (-12, 25, 7.0))
    else:
        crown_spec = ((-34, 27, 5.5), (-27, 32, 6.5), (-18, 34, 7.0),
                      (-9, 31, 6.0), (-3, 26, 5.0), (-23, 25, 6.0),
                      (-12, 24, 6.0))
    for i, (x, y, r) in enumerate(crown_spec, 1):
        name = f"{prefix}_crown_{i}"
        add(f"{name} = cylinder radius={f(r)} height=4.4 at=[{f(x)},{f(y)},{f(RELIEF_Z-0.2)}] segments=48")
        crown.append(name)
    add(f"{prefix}_crown_top = union [{','.join(crown)}]")

    river = ribbon([(-47, 18), (-34, 15), (-20, 17), (-5, 20), (10, 20),
                    (24, 17), (36, 15), (47, 18)], 3.1)
    add(f"{prefix}_river_top = extrude profile={profile(river)} height=4.4")
    add(f"{prefix}_river_top = translate [{prefix}_river_top] offset=[0,0,{f(RELIEF_Z-0.2)}]")

    add(f"{prefix}_kimono_top = extrude profile={profile(ellipse(26, 11.5, 5.4, 8.7))} height=4.4")
    add(f"{prefix}_kimono_top = translate [{prefix}_kimono_top] offset=[0,0,{f(RELIEF_Z-0.2)}]")

    leaves = []
    leaf_positions = ((-43, 15, 2.4, 1.5), (41, 26, 2.6, 1.6),
                      (36, 40, 2.2, 1.4), (-39, 42, 2.1, 1.4),
                      (4, 43, 1.9, 1.3), (-47, 35, 1.8, 1.2))
    for i, (x, y, rx, ry) in enumerate(leaf_positions, 1):
        name = f"{prefix}_leaf_{i}"
        if season == "autumn":
            shape = [(x - rx, y), (x, y - ry * 1.5), (x + rx, y), (x, y + ry * 1.5)]
        else:
            shape = ellipse(x, y, rx, ry * 0.78, 28)
        add(f"{name} = extrude profile={profile(shape)} height=4.4")
        add(f"{name} = translate [{name}] offset=[0,0,{f(RELIEF_Z-0.2)}]")
        leaves.append(name)
    add(f"{prefix}_leaves_top = union [{','.join(leaves)}]")
    add(f"{prefix}_sand_top = union [{prefix}_crown_top,{prefix}_river_top,"
        f"{prefix}_kimono_top,{prefix}_leaves_top]")
    add(f"{prefix}_sand_holes = mirror [{prefix}_sand_top] plane=y keep=true")
    return a


def relief(prefix: str, season: str) -> list[str]:
    a = [f"# --- {prefix}: deep relief, sand openings and plastic foreground ---"]
    add = a.append
    add(f"{prefix}_blank = cylinder radius={f(VESSEL_R)} height={f(RELIEF_T)} "
        f"at=[0,0,{f(RELIEF_Z)}] segments=128")
    a.extend(relief_holes(prefix, season))

    # Two recessed background fields leave a continuous central plastic land
    # over the partition.  Thus the thin display volume cannot bypass the slot
    # partition from one reservoir into the other.
    add(f"{prefix}_pocket_cyl_top = cylinder radius=50.5 height=1 at=[0,0,{f(RELIEF_Z+2.6)}] segments=128")
    add(f"{prefix}_pocket_cyl_bottom = cylinder radius=50.5 height=1 at=[0,0,{f(RELIEF_Z+2.6)}] segments=128")
    add(f"{prefix}_pocket_top_clip = box size=[108,50,2] at=[0,27,{f(RELIEF_Z+2.3)}]")
    add(f"{prefix}_pocket_bottom_clip = box size=[108,50,2] at=[0,-27,{f(RELIEF_Z+2.3)}]")
    add(f"{prefix}_pocket_top = intersect [{prefix}_pocket_cyl_top,{prefix}_pocket_top_clip]")
    add(f"{prefix}_pocket_bottom = intersect [{prefix}_pocket_cyl_bottom,{prefix}_pocket_bottom_clip]")
    add(f"{prefix}_cut = difference [{prefix}_blank,{prefix}_sand_holes,"
        f"{prefix}_pocket_top,{prefix}_pocket_bottom]")

    # Permanent plastic only: trunk, branches, girl and banks.  No foliage is
    # modelled in the crown windows: leaves/blossoms exist only as sand.
    features = []
    trunk = capsule(-18, -38, -18, 38, 2.2, 16)
    add(f"{prefix}_trunk = extrude profile={profile(trunk)} height={f(RELIEF_T)}")
    add(f"{prefix}_trunk = translate [{prefix}_trunk] offset=[0,0,{f(RELIEF_Z)}]")
    features.append(f"{prefix}_trunk")
    branches = [
        (-18, 6, -35, 27, 1.25), (-18, 8, -6, 30, 1.15),
        (-27, 18, -31, 31, 0.85), (-11, 20, -5, 28, 0.8),
        (-18, -6, -35, -27, 1.25), (-18, -8, -6, -30, 1.15),
        (-27, -18, -31, -31, 0.85), (-11, -20, -5, -28, 0.8),
        (-18, 31, -27, 39, 0.75), (-18, -31, -27, -39, 0.75),
    ]
    for i, (x1, y1, x2, y2, r) in enumerate(branches, 1):
        name = f"{prefix}_branch_{i}"
        add(f"{name} = extrude profile={profile(capsule(x1, y1, x2, y2, r))} height={f(RELIEF_T)}")
        add(f"{name} = translate [{name}] offset=[0,0,{f(RELIEF_Z)}]")
        features.append(name)
    add(f"{prefix}_girl_body = extrude profile={profile(capsule(26, -7, 26, 7, 3.0))} height={f(RELIEF_T)}")
    add(f"{prefix}_girl_body = translate [{prefix}_girl_body] offset=[0,0,{f(RELIEF_Z)}]")
    add(f"{prefix}_girl_head = cylinder radius=4.1 height={f(RELIEF_T)} at=[26,0,{f(RELIEF_Z)}] segments=56")
    add(f"{prefix}_girl_arm_l = extrude profile={profile(capsule(26, 0, 17, 0, 1.15))} height={f(RELIEF_T)}")
    add(f"{prefix}_girl_arm_l = translate [{prefix}_girl_arm_l] offset=[0,0,{f(RELIEF_Z)}]")
    add(f"{prefix}_girl_arm_r = extrude profile={profile(capsule(26, 0, 35, 0, 1.15))} height={f(RELIEF_T)}")
    add(f"{prefix}_girl_arm_r = translate [{prefix}_girl_arm_r] offset=[0,0,{f(RELIEF_Z)}]")
    features += [f"{prefix}_girl_body", f"{prefix}_girl_head",
                 f"{prefix}_girl_arm_l", f"{prefix}_girl_arm_r"]

    # Low banks and stones remain plastic around the river window.
    banks = [
        (-46, 22, -34, 19, 0.9), (-20, 21, -6, 24, 0.8),
        (10, 24, 24, 21, 0.8), (36, 19, 46, 22, 0.9),
        (-46, -22, -34, -19, 0.9), (-20, -21, -6, -24, 0.8),
        (10, -24, 24, -21, 0.8), (36, -19, 46, -22, 0.9),
    ]
    for i, (x1, y1, x2, y2, r) in enumerate(banks, 1):
        name = f"{prefix}_bank_{i}"
        add(f"{name} = extrude profile={profile(capsule(x1, y1, x2, y2, r))} height={f(RELIEF_T)}")
        add(f"{name} = translate [{name}] offset=[0,0,{f(RELIEF_Z)}]")
        features.append(name)
    add(f"{prefix}_features = union [{','.join(features)}]")
    add(f"{prefix}_relief_raw = union [{prefix}_cut,{prefix}_features]")

    # Six clearance holes in the outer clamping land; they are outside the
    # optical window and outside every sand opening.
    holes = []
    for i in range(6):
        ang = math.radians(60 * i)
        x, y = 56 * math.cos(ang), 56 * math.sin(ang)
        name = f"{prefix}_screw_hole_{i+1}"
        add(f"{name} = cylinder radius=1.5 height=5 at=[{f(x)},{f(y)},{f(RELIEF_Z-0.2)}] segments=32")
        holes.append(name)
    add(f"{prefix}_relief = difference [{prefix}_relief_raw,{','.join(holes)}]")
    return a


def partition(prefix: str, slot_w: float | str, slot_l: float | str,
              installed: bool) -> list[str]:
    a = [f"# {prefix}: replaceable partition; one plate, five straight slots."]
    add = a.append
    partition_h = RELIEF_Z - CAVITY_Z
    add(f"{prefix}_clip = cylinder radius=52.75 height={f(partition_h)} "
        f"at=[0,0,{f(CAVITY_Z)}] segments=128")
    add(f"{prefix}_block = box size=[108,partition_t,{f(partition_h)}] at=[0,0,{f(CAVITY_Z)}]")
    add(f"{prefix}_raw = intersect [{prefix}_clip,{prefix}_block]")
    cutters = []
    for i, x in enumerate(SLOT_X, 1):
        name = f"{prefix}_slot_{i}"
        add(f"{name} = box size=[{expr(slot_l)},6,{expr(slot_w)}] at=[{f(x)},0,5.4]")
        cutters.append(name)
    add(f"{prefix} = difference [{prefix}_raw,{','.join(cutters)}]")

    # A perimeter TPU gasket occupies the designed radial/axial gaps.  It
    # touches, but does not boolean-overlap, the partition and cassette walls.
    add(f"{prefix}_seal_ring = lathe points=[[52.75,{f(CAVITY_Z)}],"
        f"[53.45,{f(CAVITY_Z)}],[53.45,{f(RELIEF_Z)}],[52.75,{f(RELIEF_Z)}]] segments=128")
    seal_parts = [f"{prefix}_seal_ring"]
    for side in (-1, 1):
        for level, z in (("bottom", CAVITY_Z), ("top", RELIEF_Z - 0.6)):
            name = f"{prefix}_seal_{level}_{side+1}"
            add(f"{name} = box size=[105.5,1.4-partition_t/2,0.6] "
                f"at=[0,{side}*(partition_t/2+1.4)/2,{f(z)}]")
            seal_parts.append(name)
    add(f"{prefix}_seal_raw = union [{','.join(seal_parts)}]")
    base = prefix.split("_partition")[0]
    add(f"{prefix}_seal = difference [{prefix}_seal_raw,{base}_rail_1,{base}_rail_2]")
    return a



def printed_screw(name: str, d: float, length: float, head_d: float,
                  x: float = 0.0, y: float = 0.0, z: float = 0.0) -> list[str]:
    """Clean, exportable FDM screw: helical round rib + pan head.

    The stock ``screw`` primitive has collapsed seam triangles in this version
    of Forma and is rejected by the 3MF gate.  This equivalent plastic fastener
    uses a spring rib fused to a core and a revolved head; its measured topology
    is closed and exportable.  It forms a thread in the matching plastic pilot.
    """
    if d <= 2.6:
        core_r, spring_d, wire, pitch = 0.85, 1.8, 0.6, 0.8
        head_h, shoulder = 1.92, 1.2
    else:
        core_r = 1.05
        head_h, shoulder = 2.22, 1.4
        if length > 20:
            spring_d, wire, pitch = 2.2, 0.7, 0.8
        else:
            spring_d, wire, pitch = 2.4, 0.5, 0.8
    # A 0.4 mm FDM nozzle cannot resolve the stock spring primitive's 32
    # segments per turn by 16 sides.  Twelve path steps per turn and a
    # hexagonal wire section keep the thread printable while cutting the
    # complete print scene from roughly 489k to about 150k triangles.
    turns = length / pitch
    steps = max(12, int(math.ceil(turns * 12)))
    radius = spring_d / 2.0
    path = []
    for i in range(steps + 1):
        t = i / steps
        angle = 2.0 * math.pi * turns * t
        path.append((x + radius * math.cos(angle),
                     y + radius * math.sin(angle), z + length * t))
    path_text = "[" + ",".join(
        f"[{f(px)},{f(py)},{f(pz)}]" for px, py, pz in path) + "]"
    top = z + length
    return [
        f"{name}_core = cylinder radius={f(core_r)} height={f(length)} at=[{f(x)},{f(y)},{f(z)}] segments=32",
        f"{name}_rib = sweep path={path_text} radius={f(wire/2.0)} sides=6 round_caps=0",
        f"{name}_head = lathe points=[[0,{f(top)}],[{f(head_d/2)},{f(top)}],"
        f"[{f(head_d/2)},{f(top+shoulder)}],[{f(head_d*0.4)},{f(top+head_h)}],[0,{f(top+head_h)}]] segments=40",
        f"{name}_head_placed = translate [{name}_head] offset=[{f(x)},{f(y)},0]",
        f"{name} = union [{name}_core,{name}_rib,{name}_head_placed]",
    ]


def display_screw(name: str, d: float, length: float, head_d: float,
                  x: float = 0.0, y: float = 0.0, z: float = 0.0) -> list[str]:
    """Lightweight assembly-view fastener.

    The complete helical thread is generated only in the printable layout.
    Keeping a smooth, dimensionally equivalent shaft in assembled views avoids
    spending most of the viewer's memory and GPU budget on hidden thread faces.
    """
    shaft_r = 1.15 if d <= 2.6 else 1.35
    if d <= 2.6:
        head_h, shoulder = 1.92, 1.2
    else:
        head_h, shoulder = 2.22, 1.4
    top = z + length
    return [
        f"{name}_core = cylinder radius={f(shaft_r)} height={f(length)} "
        f"at=[{f(x)},{f(y)},{f(z)}] segments=20",
        f"{name}_head = lathe points=[[0,{f(top)}],[{f(head_d/2)},{f(top)}],"
        f"[{f(head_d/2)},{f(top+shoulder)}],[{f(head_d*0.4)},{f(top+head_h)}],[0,{f(top+head_h)}]] segments=32",
        f"{name}_head_placed = translate [{name}_head] offset=[{f(x)},{f(y)},0]",
        f"{name} = union [{name}_core,{name}_head_placed]",
    ]


def tray(prefix: str) -> list[str]:
    a = [f"# --- {prefix}: closed cassette tray and glowing back ---"]
    add = a.append
    add(f"{prefix}_back = cylinder radius={f(VESSEL_R)} height={f(BASE_T)} at=[0,0,0] segments=128")
    add(f"{prefix}_rim = lathe points=[[{f(CAVITY_R)},{f(BASE_T)}],[{f(VESSEL_R)},{f(BASE_T)}],"
        f"[{f(VESSEL_R)},{f(CAVITY_TOP)}],[{f(CAVITY_R)},{f(CAVITY_TOP)}]] segments=128")
    add(f"{prefix}_glow = cylinder radius={f(GLOW_R)} height={f(GLOW_T)} "
        f"at=[0,0,{f(BASE_T)}] segments=128")
    # Two low guide rails, not flow dividers: the removable partition slides
    # between them along Z.  Their ends grow into the rim.
    add(f"{prefix}_rail_1 = box size=[108,0.5,0.9] at=[0,1.65,1.8]")
    add(f"{prefix}_rail_2 = box size=[108,0.5,0.9] at=[0,-1.65,1.8]")
    add(f"{prefix}_tray_raw = union [{prefix}_back,{prefix}_rim,{prefix}_rail_1,{prefix}_rail_2]")
    pilots = []
    for i in range(6):
        ang = math.radians(60 * i)
        x, y = 56 * math.cos(ang), 56 * math.sin(ang)
        name = f"{prefix}_pilot_{i+1}"
        add(f"{name} = cylinder radius=1.05 height=8.6 at=[{f(x)},{f(y)},0.8] segments=32")
        pilots.append(name)
    add(f"{prefix}_tray = difference [{prefix}_tray_raw,{','.join(pilots)}]")
    add(f"{prefix}_window = cylinder radius={f(WINDOW_R)} height={f(WINDOW_T)} "
        f"at=[0,0,{f(WINDOW_Z)}] segments=128")
    # L-shaped clamping ring: the lower step supports the window edge, while
    # the outer shoulder clamps the relief to the tray rim.
    add(f"{prefix}_ring = lathe points=[[53.5,{f(WINDOW_Z+WINDOW_T)}],[54.65,{f(WINDOW_Z+WINDOW_T)}],"
        f"[54.65,{f(RELIEF_Z+RELIEF_T)}],[58.5,{f(RELIEF_Z+RELIEF_T)}],"
        f"[58.5,{f(RING_TOP)}],[53.5,{f(RING_TOP)}]] segments=128")
    ring_holes = []
    for i in range(6):
        ang = math.radians(60 * i)
        x, y = 56 * math.cos(ang), 56 * math.sin(ang)
        name = f"{prefix}_ring_hole_{i+1}"
        add(f"{name} = cylinder radius=1.4 height=4.2 at=[{f(x)},{f(y)},{f(RELIEF_Z+RELIEF_T-0.1)}] segments=32")
        ring_holes.append(name)
    add(f"{prefix}_ring_final = difference [{prefix}_ring,{','.join(ring_holes)}]")
    # Two replaceable TPU face gaskets.  The relief gasket closes the tray rim;
    # the window gasket closes the optical stack.  Both are 0.2 mm net-fit
    # models and must be fitted/compressed in a physical prototype.
    add(f"{prefix}_relief_gasket = lathe points=[[53.45,{f(CAVITY_TOP)}],"
        f"[54.6,{f(CAVITY_TOP)}],[54.6,{f(RELIEF_Z)}],[53.45,{f(RELIEF_Z)}]] segments=128")
    add(f"{prefix}_window_gasket = lathe points=[[53.55,{f(RELIEF_Z+RELIEF_T)}],"
        f"[54.45,{f(RELIEF_Z+RELIEF_T)}],[54.45,{f(WINDOW_Z)}],[53.55,{f(WINDOW_Z)}]] segments=128")
    for i in range(6):
        ang = math.radians(60 * i)
        x, y = 56 * math.cos(ang), 56 * math.sin(ang)
        a.extend(display_screw(f"{prefix}_cover_screw_{i+1}", 2.5, 12.4, 4.5, x, y, 3.8))
    return a


def housing() -> list[str]:
    a = ["# --- Two-piece screwed housing, tongue/groove and half-axles ---"]
    add = a.append
    add(f"front_blank = cylinder radius={f(OUTER_R)} height={f(SHELL_DEPTH)} at=[0,0,0] segments=160")
    add(f"front_cavity = cylinder radius=59 height=16.6 at=[0,0,-0.1] segments=160")
    add(f"front_window = cylinder radius=53 height=4 at=[0,0,16] segments=160")
    add("front_core = difference [front_blank,front_cavity,front_window]")
    add("front_tongue = lathe points=[[63.5,-2],[65.5,-2],[65.5,0.2],[63.5,0.2]] segments=160")
    add("front_bezel = lathe points=[[53,19],[60,19],[60,20],[53,20]] segments=160")
    # Integral half-axles: each shell carries one half, so opening the housing
    # never requires a separate loose axle.  The right axle is X=60..88.
    add("axle_rod_z = cylinder radius=8 height=28 at=[0,0,0] segments=72")
    add("axle_rod_x = rotate [axle_rod_z] angle=90 axis=y")
    add("axle_rod = translate [axle_rod_x] offset=[60,0,0]")
    add("axle_half_clip = box size=[32,20,10] at=[73,0,0]")
    add("front_axle_half = intersect [axle_rod,axle_half_clip]")
    add("axle_flange_z = cylinder radius=11 height=2 at=[0,0,0] segments=72")
    add("axle_flange_x = rotate [axle_flange_z] angle=90 axis=y")
    add("axle_flange = translate [axle_flange_x] offset=[70,0,0]")
    add("front_flange_half = intersect [axle_flange,axle_half_clip]")
    # Left-hand axle and flange (X=-88..-60), built independently.
    add("left_axle_z = cylinder radius=8 height=28 at=[0,0,0] segments=72")
    add("left_axle_x = rotate [left_axle_z] angle=90 axis=y")
    add("left_axle = translate [left_axle_x] offset=[-88,0,0]")
    add("left_axle_clip = box size=[32,20,10] at=[-73,0,0]")
    add("front_left_axle_half = intersect [left_axle,left_axle_clip]")
    add("left_flange_z = cylinder radius=11 height=2 at=[0,0,0] segments=72")
    add("left_flange_x = rotate [left_flange_z] angle=90 axis=y")
    add("left_flange = translate [left_flange_x] offset=[-72,0,0]")
    add("front_left_flange_half = intersect [left_flange,left_axle_clip]")
    # Build the rear half-axles independently: a transformation consumes its
    # source in Forma, so do not mirror a part that is still needed in front.
    add("rear_axle_rod_z = cylinder radius=8 height=28 at=[0,0,0] segments=72")
    add("rear_axle_rod_x = rotate [rear_axle_rod_z] angle=90 axis=y")
    add("rear_axle_rod = translate [rear_axle_rod_x] offset=[60,0,0]")
    add("rear_axle_half_clip = box size=[32,20,10] at=[73,0,-10]")
    add("rear_axle_half = intersect [rear_axle_rod,rear_axle_half_clip]")
    add("rear_flange_z = cylinder radius=11 height=2 at=[0,0,0] segments=72")
    add("rear_flange_x = rotate [rear_flange_z] angle=90 axis=y")
    add("rear_flange = translate [rear_flange_x] offset=[70,0,0]")
    add("rear_flange_half = intersect [rear_flange,rear_axle_half_clip]")
    add("rear_left_axle_z = cylinder radius=8 height=28 at=[0,0,0] segments=72")
    add("rear_left_axle_x = rotate [rear_left_axle_z] angle=90 axis=y")
    add("rear_left_axle = translate [rear_left_axle_x] offset=[-88,0,0]")
    add("rear_left_axle_clip = box size=[32,20,10] at=[-73,0,-10]")
    add("rear_left_axle_half = intersect [rear_left_axle,rear_left_axle_clip]")
    add("rear_left_flange_z = cylinder radius=11 height=2 at=[0,0,0] segments=72")
    add("rear_left_flange_x = rotate [rear_left_flange_z] angle=90 axis=y")
    add("rear_left_flange = translate [rear_left_flange_x] offset=[-72,0,0]")
    add("rear_left_flange_half = intersect [rear_left_flange,rear_left_axle_clip]")
    add("rear_core = mirror [front_core] plane=z keep=false")
    add("show front_core")
    add("rear_bezel = mirror [front_bezel] plane=z keep=false")
    add("show front_bezel")
    add("front_raw = union [front_core,front_tongue,front_bezel,front_axle_half,front_flange_half,front_left_axle_half,front_left_flange_half]")
    add("rear_groove_outer = cylinder radius=65.7 height=2.4 at=[0,0,-2.2] segments=160")
    add("rear_groove_inner = cylinder radius=63.3 height=3 at=[0,0,-2.3] segments=160")
    add("rear_groove = difference [rear_groove_outer,rear_groove_inner]")
    add("rear_raw = union [rear_core,rear_bezel,rear_axle_half,rear_flange_half,rear_left_axle_half,rear_left_flange_half]")

    holes = []
    pilots = []
    pockets = []
    head_pockets = []
    for i in range(6):
        ang = math.radians(60 * i + 30)
        x, y = 62.5 * math.cos(ang), 62.5 * math.sin(ang)
        h = f"front_housing_hole_{i+1}"
        p = f"rear_housing_pilot_{i+1}"
        hp = f"front_housing_head_pocket_{i+1}"
        add(f"{h} = cylinder radius=1.8 height=23 at=[{f(x)},{f(y)},-2.5] segments=40")
        add(f"{p} = cylinder radius=1.25 height=11 at=[{f(x)},{f(y)},-11] segments=40")
        add(f"{hp} = cylinder radius=3.2 height=6 at=[{f(x)},{f(y)},15] segments=40")
        holes.append(h)
        pilots.append(p)
        head_pockets.append(hp)
    for i in range(6):
        ang = math.radians(60 * i)
        x, y = 56 * math.cos(ang), 56 * math.sin(ang)
        name = f"front_cover_head_pocket_{i+1}"
        add(f"{name} = cylinder radius=2.8 height=5.5 at=[{f(x)},{f(y)},15.3] segments=40")
        pockets.append(name)
    # Axle end-screw pilots, one in each assembled half-axle.
    add("front_axle_pilot_z = cylinder radius=1.25 height=10.2 at=[0,0,0] segments=32")
    add("front_axle_pilot_x = rotate [front_axle_pilot_z] angle=90 axis=y")
    add("front_axle_pilot = translate [front_axle_pilot_x] offset=[78,0,0]")
    add("rear_axle_pilot_z = cylinder radius=1.25 height=10.2 at=[0,0,0] segments=32")
    add("rear_axle_pilot_x = rotate [rear_axle_pilot_z] angle=90 axis=y")
    add("rear_axle_pilot = translate [rear_axle_pilot_x] offset=[78,0,0]")
    add("front_left_axle_pilot_z = cylinder radius=1.25 height=10.2 at=[0,0,0] segments=32")
    add("front_left_axle_pilot_x = rotate [front_left_axle_pilot_z] angle=90 axis=y")
    add("front_left_axle_pilot = translate [front_left_axle_pilot_x] offset=[-88,0,0]")
    add("rear_left_axle_pilot_z = cylinder radius=1.25 height=10.2 at=[0,0,0] segments=32")
    add("rear_left_axle_pilot_x = rotate [rear_left_axle_pilot_z] angle=90 axis=y")
    add("rear_left_axle_pilot = translate [rear_left_axle_pilot_x] offset=[-88,0,0]")
    rear_cover_pockets = []
    for i in range(6):
        ang = math.radians(60 * i)
        x, y = 56 * math.cos(ang), 56 * math.sin(ang)
        name = f"rear_cover_head_pocket_{i+1}"
        add(f"{name} = cylinder radius=2.8 height=5.5 at=[{f(x)},{f(y)},-20.8] segments=40")
        rear_cover_pockets.append(name)
    add(f"front_shell = difference [front_raw,{','.join(holes+pockets+head_pockets)},front_axle_pilot,front_left_axle_pilot]")
    add(f"rear_shell = difference [rear_raw,rear_groove,{','.join(pilots+rear_cover_pockets)},rear_axle_pilot,rear_left_axle_pilot]")
    add("show front_shell")
    add("show rear_shell")
    for i in range(6):
        ang = math.radians(60 * i + 30)
        x, y = 62.5 * math.cos(ang), 62.5 * math.sin(ang)
        a.extend(display_screw(f"housing_screw_{i+1}", 3, 25, 6, x, y, -7))
    return a


def stand() -> list[str]:
    a = ["# --- Cradle: open U-saddles, two screwed retainers, two axle caps ---"]
    add = a.append
    add("stand_base = box size=[180,8,56] at=[0,-96,-28]")
    add("stand_post_r = box size=[12,92,28] at=[78,-46,-14]")
    add("stand_post_l = box size=[12,92,28] at=[-78,-46,-14]")
    add("stand_raw = union [stand_base,stand_post_r,stand_post_l]")
    add("saddle_cyl_z_r = cylinder radius=8.5 height=18 at=[0,0,0] segments=72")
    add("saddle_cyl_x_r = rotate [saddle_cyl_z_r] angle=90 axis=y")
    add("saddle_r = translate [saddle_cyl_x_r] offset=[70,0,0]")
    add("saddle_cyl_z_l = cylinder radius=8.5 height=18 at=[0,0,0] segments=72")
    add("saddle_cyl_x_l = rotate [saddle_cyl_z_l] angle=90 axis=y")
    add("saddle_l = translate [saddle_cyl_x_l] offset=[-88,0,0]")
    add("saddle_open_r = box size=[18,14,18] at=[78,7,-9]")
    add("saddle_open_l = box size=[18,14,18] at=[-78,7,-9]")
    # Blind pilot holes for the retainer screws.
    for side, label in ((1, "r"), (-1, "l")):
        x = side * 78
        for i, z in enumerate((14, -14), 1):
            add(f"post_pilot_{label}_{i}_z = cylinder radius=1.05 height=9 at=[0,0,0] segments=32")
            add(f"post_pilot_{label}_{i}_y = rotate [post_pilot_{label}_{i}_z] angle=-90 axis=x")
            add(f"post_pilot_{label}_{i} = translate [post_pilot_{label}_{i}_y] offset=[{f(x)},-9,{f(z)}]")
    add("stand = difference [stand_raw,saddle_r,saddle_l,saddle_open_r,saddle_open_l,"
        "post_pilot_r_1,post_pilot_r_2,post_pilot_l_1,post_pilot_l_2]")
    # Retainer bridges keep the axle in its U-saddle during a 180° flip.
    for side, label in ((1, "r"), (-1, "l")):
        x = side * 78
        add(f"clip_{label}_bridge = box size=[12,4,32] at=[{f(x)},11,-16]")
        add(f"clip_{label}_leg_1 = box size=[12,10,4] at=[{f(x)},5,12]")
        add(f"clip_{label}_leg_2 = box size=[12,10,4] at=[{f(x)},5,-16]")
        add(f"clip_{label}_raw = union [clip_{label}_bridge,clip_{label}_leg_1,clip_{label}_leg_2]")
        for i, z in enumerate((14, -14), 1):
            add(f"clip_{label}_hole_{i}_z = cylinder radius=1.5 height=17 at=[0,0,0] segments=32")
            add(f"clip_{label}_hole_{i}_y = rotate [clip_{label}_hole_{i}_z] angle=-90 axis=x")
            add(f"clip_{label}_hole_{i} = translate [clip_{label}_hole_{i}_y] offset=[{f(x)},-2,{f(z)}]")
        add(f"clip_{label} = difference [clip_{label}_raw,clip_{label}_hole_1,clip_{label}_hole_2]")
    # Axle caps: hollow tubes with a closed outer end and axial retaining screw.
    add("cap_blank_z = cylinder radius=10 height=8 at=[0,0,0] segments=72")
    add("cap_blank_x = rotate [cap_blank_z] angle=90 axis=y")
    add("cap_blank = translate [cap_blank_x] offset=[84,0,0]")
    add("cap_bore_z = cylinder radius=8.35 height=6.1 at=[0,0,0] segments=72")
    add("cap_bore_x = rotate [cap_bore_z] angle=90 axis=y")
    add("cap_bore = translate [cap_bore_x] offset=[83.9,0,0]")
    add("cap_screw_clear_z = cylinder radius=1.7 height=2.4 at=[0,0,0] segments=32")
    add("cap_screw_clear_x = rotate [cap_screw_clear_z] angle=90 axis=y")
    add("cap_screw_clear = translate [cap_screw_clear_x] offset=[89.9,0,0]")
    add("axle_cap_r = difference [cap_blank,cap_bore,cap_screw_clear]")
    add("axle_cap_l = mirror [axle_cap_r] plane=x keep=false")
    add("show axle_cap_r")
    for line in display_screw("cap_screw_blank", 3, 12, 6, 0, 0, 0):
        add(line)
    add("cap_screw_x = rotate [cap_screw_blank] angle=90 axis=y")
    add("cap_screw_r = translate [cap_screw_x] offset=[80,0,0]")
    add("cap_screw_l = mirror [cap_screw_r] plane=x keep=false")
    add("show cap_screw_r")
    return a


def common() -> str:
    lines = [HEADER]
    a = lines.append
    # Yellow/autumn cassette is built at +Z, pink/sakura is its exact mechanical
    # Z-mirror.  The two relief plates are generated separately for the two
    # seasons while sharing the same mirror-symmetric composition.
    a("\n".join(tray("yellow")))
    a("\n".join(partition("yellow_partition_5min", "slot_w", "slot_l", True)))
    a("\n".join(partition("yellow_partition_1min", "slot_w_1min", "slot_l_1min", False)))
    a("\n".join(relief("yellow", "autumn")))
    for src, dst in (("yellow_tray", "pink_tray"),
                     ("yellow_glow", "pink_glow"),
                     ("yellow_window", "pink_window"),
                     ("yellow_ring_final", "pink_ring_final"),
                     ("yellow_relief_gasket", "pink_relief_gasket"),
                     ("yellow_window_gasket", "pink_window_gasket"),
                     ("yellow_partition_5min", "pink_partition_5min"),
                     ("yellow_partition_5min_seal", "pink_partition_5min_seal"),
                     ("yellow_partition_1min", "pink_partition_1min"),
                     ("yellow_partition_1min_seal", "pink_partition_1min_seal")):
        a(f"{dst} = mirror [{src}] plane=z keep=false")
    for i in range(1, 7):
        a(f"pink_cover_screw_{i} = mirror [yellow_cover_screw_{i}] plane=z keep=false")
    for src in ("yellow_tray", "yellow_glow", "yellow_window", "yellow_ring_final",
                "yellow_relief_gasket", "yellow_window_gasket",
                "yellow_partition_5min", "yellow_partition_5min_seal",
                "yellow_partition_1min", "yellow_partition_1min_seal"):
        a(f"show {src}")
    for i in range(1, 7):
        a(f"show yellow_cover_screw_{i}")
    a("\n".join(relief("pink_local", "sakura")))
    a("pink_relief = mirror [pink_local_relief] plane=z keep=false")
    a("\n".join(housing()))
    a("\n".join(stand()))
    # Conditional top-reservoir sand, shown only in the assembly.
    a("sand_cavity = cylinder radius=53.3 height=7.05 at=[0,0,1.85] segments=128")
    a("sand_clip = box size=[108,52,7.05] at=[0,27.5,1.85]")
    a("yellow_sand_raw = intersect [sand_cavity,sand_clip]")
    a("yellow_sand = difference [yellow_sand_raw,yellow_tray,yellow_partition_5min,yellow_partition_5min_seal,yellow_relief]")
    a("pink_sand = mirror [yellow_sand] plane=z keep=false")
    a("show yellow_sand")
    # Sources are consumed by the assembly/exploded/print views below.  Hide
    # them now so spares and construction helpers cannot leak into a view.
    for name in source_names():
        if not name.startswith("clip_screw_"):
            a(f"hide {name}")
    a("hide pink_local_relief")
    return "\n".join(lines) + "\n"


def source_names() -> list[str]:
    names = []
    for p in ("yellow", "pink"):
        names += [f"{p}_tray", f"{p}_glow", f"{p}_relief", f"{p}_window",
                  f"{p}_ring_final", f"{p}_relief_gasket", f"{p}_window_gasket",
                  f"{p}_partition_5min", f"{p}_partition_5min_seal",
                  f"{p}_partition_1min", f"{p}_partition_1min_seal", f"{p}_sand"]
        names += [f"{p}_cover_screw_{i}" for i in range(1, 7)]
    names += ["front_shell", "rear_shell", "stand", "clip_r", "clip_l",
              "axle_cap_r", "axle_cap_l", "cap_screw_r", "cap_screw_l"]
    names += [f"housing_screw_{i}" for i in range(1, 7)]
    names += [f"clip_screw_{side}_{i}" for side in ("r", "l") for i in (1, 2)]
    return names


def assembly_names() -> list[str]:
    """Only installed parts; the 1-minute partitions are printed spares."""
    return [n for n in source_names() if "_1min" not in n]


def emit_turn(a, source: str, target: str, local_dz: float = 0.0,
              pre_rotate: tuple[float, str] | None = None) -> None:
    """Turn local +Y into global +Z, then lift the stand base to global Z=0."""
    current = source
    if pre_rotate:
        angle, axis = pre_rotate
        a(f"{target}_oriented = rotate [{current}] angle={f(angle)} axis={axis}")
        current = f"{target}_oriented"
    if local_dz:
        a(f"{target}_shifted = translate [{current}] offset=[0,0,{f(local_dz)}]")
        current = f"{target}_shifted"
    a(f"{target}_turned = rotate [{current}] angle=90 axis=x")
    a(f"{target} = translate [{target}_turned] offset=[0,0,{f(PIVOT_Z)}]")
    a(f"show {target}")


def final_colors(prefix: str = "") -> str:
    p = prefix
    sand_colors = "" if p == "plate_" else f"""
color {p}yellow_sand #e9b94f material=plastic rough=0.94
color {p}pink_sand #e787aa material=plastic rough=0.94
"""
    return f"""
color {p}yellow_tray #9b6a3c material=plastic rough=0.5
color {p}yellow_glow #ffd66b material=plastic rough=0.36 emissive=#ffd66b emissive_strength=0.42
color {p}yellow_relief #70452d material=plastic rough=0.58
color {p}yellow_window #f7dda0 material=plastic transmission=0.62 rough=0.14
color {p}yellow_ring_final #a16f3d material=plastic rough=0.46
color {p}yellow_relief_gasket #d6b46a material=plastic rough=0.72
color {p}yellow_window_gasket #d6b46a material=plastic rough=0.72
color {p}pink_tray #93546e material=plastic rough=0.5
color {p}pink_glow #ff9fbd material=plastic rough=0.36 emissive=#ff9fbd emissive_strength=0.42
color {p}pink_relief #64364f material=plastic rough=0.58
color {p}pink_window #f4bfd0 material=plastic transmission=0.62 rough=0.14
color {p}pink_ring_final #a85e7e material=plastic rough=0.46
color {p}pink_relief_gasket #b9879c material=plastic rough=0.72
color {p}pink_window_gasket #b9879c material=plastic rough=0.72
color {p}yellow_partition_5min #c69a52 material=plastic rough=0.48
color {p}pink_partition_5min #bd7e96 material=plastic rough=0.48
color {p}yellow_partition_1min #d5b474 material=plastic rough=0.48
color {p}pink_partition_1min #d39bb1 material=plastic rough=0.48
color {p}yellow_partition_5min_seal #6b5540 material=plastic rough=0.72
color {p}pink_partition_5min_seal #6b4655 material=plastic rough=0.72
color {p}yellow_partition_1min_seal #6b5540 material=plastic rough=0.72
color {p}pink_partition_1min_seal #6b4655 material=plastic rough=0.72
color {p}front_shell #76543e material=plastic rough=0.48
color {p}rear_shell #5e3d50 material=plastic rough=0.48
color {p}stand #34434a material=plastic rough=0.56
color {p}clip_r #52636a material=plastic rough=0.5
color {p}clip_l #52636a material=plastic rough=0.5
color {p}axle_cap_r #8a7356 material=plastic rough=0.46
color {p}axle_cap_l #8a7356 material=plastic rough=0.46
{sand_colors}"""


def assembly_content() -> str:
    lines = [common(), "# ===== ASSEMBLED UPRIGHT VIEW ====="]
    a = lines.append
    for name in assembly_names():
        if name.startswith("clip_screw_"):
            continue
        emit_turn(a, name, name)
    # Four clip screws: local +Z is converted to local +Y (down into the post)
    # before the whole assembly is turned upright.
    for side in ("r", "l"):
        x = 78 if side == "r" else -78
        for i, z in enumerate((14, -14), 1):
            name = f"clip_screw_{side}_{i}"
            for line in display_screw(f"{name}_blank", 2.5, 20, 4.5, 0, 0, 0):
                a(line)
            a(f"{name}_y = rotate [{name}_blank] angle=-90 axis=x")
            a(f"{name}_placed = translate [{name}_y] offset=[{f(x)},-7,{f(z)}]")
            emit_turn(a, f"{name}_placed", name)
    a(final_colors())
    a("""# Geometric acceptance checks; physical timing/sealing remain unverified.
check yellow_tray watertight
check pink_tray watertight
check yellow_relief watertight
check pink_relief watertight
check yellow_window watertight
check pink_window watertight
check yellow_ring_final watertight
check pink_ring_final watertight
check yellow_partition_5min watertight
check pink_partition_5min watertight
# Symmetry is checked in the local cassette frame by the export validator.
""")
    return "\n".join(lines) + "\n"


def _emit_service_clip_screws(a, dz: float) -> None:
    for side in ("r", "l"):
        x = 78 if side == "r" else -78
        for i, z in enumerate((14, -14), 1):
            name = f"clip_screw_{side}_{i}"
            for line in display_screw(f"{name}_blank", 2.5, 20, 4.5, 0, 0, 0):
                a(line)
            a(f"{name}_y = rotate [{name}_blank] angle=-90 axis=x")
            a(f"{name}_placed = translate [{name}_y] offset=[{f(x)},-7,{f(z)}]")
            emit_turn(a, f"{name}_placed", name, local_dz=dz)


def exploded_content() -> str:
    """Housing service state: both sand cassettes remain closed and intact."""
    lines = [common(), "# ===== HOUSING SERVICE: BOTH CASSETTES STAY CLOSED ====="]
    a = lines.append
    fixed_dz = {
        "front_shell": 42, "rear_shell": -42,
        "stand": 0, "clip_r": 18, "clip_l": 18,
        "axle_cap_r": 26, "axle_cap_l": 26,
        "cap_screw_r": 34, "cap_screw_l": 34,
    }
    for name in assembly_names():
        if name.startswith("clip_screw_"):
            continue
        if name.startswith("yellow_"):
            dz = 70
        elif name.startswith("pink_"):
            dz = -70
        elif name.startswith("housing_screw_"):
            dz = 95
        else:
            dz = fixed_dz.get(name, 0)
        emit_turn(a, name, name, local_dz=dz)
    _emit_service_clip_screws(a, 30)
    a(final_colors())
    return "\n".join(lines) + "\n"


def cassette_exploded_content() -> str:
    """One yellow cassette opened for filling and partition replacement."""
    lines = [common(), "# ===== ONE CASSETTE OPEN FOR SERVICE ====="]
    a = lines.append
    dz = {
        "yellow_tray": 0,
        "yellow_glow": 15,
        "yellow_sand": 15,
        "yellow_partition_5min_seal": 30,
        "yellow_partition_5min": 45,
        "yellow_relief_gasket": 55,
        "yellow_relief": 65,
        "yellow_window_gasket": 80,
        "yellow_window": 95,
        "yellow_ring_final": 110,
    }
    for i in range(1, 7):
        dz[f"yellow_cover_screw_{i}"] = 130
    for name, offset in dz.items():
        emit_turn(a, name, name, local_dz=offset)
    a(final_colors())
    return "\n".join(lines) + "\n"


def plate_content() -> str:
    """Virtual multi-bed layout.  Every emitted object is a separate solid on Z=0."""
    lines = [common(), "# ===== PRINTABLE PARTS · SPLIT THIS VIRTUAL SHEET IN THE SLICER ====="]
    a = lines.append
    # name, grid X, grid Y, local pre-rotation, local Z translation.
    placements: list[tuple[str, float, float, tuple[float, str] | None, float | str]] = [
        ("front_shell", 0, 0, (180, "x"), 20),
        ("rear_shell", 190, 0, None, 20),
        ("yellow_tray", 390, 0, None, 0),
        ("pink_tray", 580, 0, None, 9),
        ("yellow_glow", 0, 180, None, -BASE_T),
        ("pink_glow", 140, 180, None, BASE_T + GLOW_T),
        ("yellow_relief", 280, 180, None, -RELIEF_Z),
        ("pink_relief", 450, 180, None, RELIEF_Z + RELIEF_T),
        ("yellow_window", 0, 350, None, -WINDOW_Z),
        ("pink_window", 140, 350, None, WINDOW_Z + WINDOW_T),
        ("yellow_ring_final", 280, 350, None, -(RELIEF_Z + RELIEF_T)),
        ("pink_ring_final", 450, 350, None, RING_TOP),
        ("yellow_relief_gasket", 0, 1100, None, -(CAVITY_TOP)),
        ("pink_relief_gasket", 140, 1100, None, RELIEF_Z),
        ("yellow_window_gasket", 280, 1100, None, -(RELIEF_Z + RELIEF_T)),
        ("pink_window_gasket", 450, 1100, None, WINDOW_Z),
        ("stand", 0, 540, (90, "x"), 100),
        ("clip_r", 260, 540, (-90, "x"), 13),
        ("clip_l", 330, 540, (-90, "x"), 13),
        ("axle_cap_r", 430, 540, (-90, "y"), -84),
        ("axle_cap_l", 490, 540, (-90, "y"), 92),
        ("yellow_partition_5min", 820, 0, (90, "x"), "partition_t/2"),
        ("pink_partition_5min", 820, 130, (90, "x"), "partition_t/2"),
        ("yellow_partition_1min", 820, 260, (90, "x"), "partition_t/2"),
        ("pink_partition_1min", 820, 390, (90, "x"), "partition_t/2"),
        ("yellow_partition_5min_seal", 820, 520, None, -CAVITY_Z),
        ("pink_partition_5min_seal", 820, 650, None, RELIEF_Z),
        ("yellow_partition_1min_seal", 820, 780, None, -CAVITY_Z),
        ("pink_partition_1min_seal", 820, 910, None, RELIEF_Z),
    ]
    for name, x, y, pre, zshift in placements:
        a(f"# PRINT {name}")
        current = name
        if pre:
            angle, axis = pre
            a(f"plate_{name}_oriented = rotate [{current}] angle={f(angle)} axis={axis}")
            current = f"plate_{name}_oriented"
        a(f"plate_{name}_z = translate [{current}] offset=[0,0,{expr(zshift)}]")
        current = f"plate_{name}_z"
        # The plate layout itself stays Z-up: no global assembly rotation.
        a(f"plate_{name} = translate [{current}] offset=[{f(x)},{f(y)},0]")
        a(f"show plate_{name}")
    # Fresh print-only screws are generated at the origin, then placed tip-down.
    # Re-using transformed assembly screws made the kernel weld tiny helical
    # vertices differently in the crowded virtual plate.
    screw_specs = []
    for i in range(1, 7):
        screw_specs.append((f"housing_screw_{i}", 3.0, 25.0, 6.0))
    for i in range(1, 7):
        screw_specs.append((f"yellow_cover_screw_{i}", 2.5, 12.4, 4.5))
    for i in range(1, 7):
        screw_specs.append((f"pink_cover_screw_{i}", 2.5, 12.4, 4.5))
    screw_specs += [("cap_screw_r", 3.0, 12.0, 6.0),
                    ("cap_screw_l", 3.0, 12.0, 6.0)]
    for i in range(1, 3):
        screw_specs.append((f"clip_screw_r_{i}", 2.5, 20.0, 4.5))
        screw_specs.append((f"clip_screw_l_{i}", 2.5, 20.0, 4.5))
    for idx, (name, d, length, head_d) in enumerate(screw_specs):
        x = 220 + (idx % 8) * 16
        y = 620 + (idx // 8) * 18
        blank = f"print_{name}"
        for line in printed_screw(blank, d, length, head_d, 0, 0, 0):
            a(line)
        head_h = 2.22 if d > 2.6 else 1.92
        a(f"{blank}_flip = rotate [{blank}] angle=180 axis=x")
        a(f"plate_{name}_z = translate [{blank}_flip] offset=[0,0,{f(length+head_h)}]")
        a(f"plate_{name} = translate [plate_{name}_z] offset=[{f(x)},{f(y)},0]")
        a(f"show plate_{name}")
    a(final_colors("plate_"))
    return "\n".join(lines) + "\n"


def outputs() -> dict[Path, str]:
    return {
        ASSEMBLY: assembly_content(),
        PRINT_PLATE: plate_content(),
        EXPLODED: exploded_content(),
        CASSETTE_EXPLODED: cassette_exploded_content(),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for path, text in outputs().items():
        path.write_text(text, encoding="utf-8")
        print("Wrote", path)


if __name__ == "__main__":
    main()
