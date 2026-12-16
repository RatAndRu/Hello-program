#!/usr/bin/env python3
"""Soft-flex variant of the nut-guard collet handle.

Customer-directed refinement of the preserved soft-edge model:

* the square waffle is removed from the guard's upper face (the grip
  waffle stays);
* the petals receive two internal rounded flex grooves: a small
  circumferential groove in the bore at the strong guard/skirt root, and a
  round-section helical groove following the internal side of the thread
  ridges.  Both are inside the Ø4 bore, never on the outer surface.

The narrower full-length side lines, the spherical-worm beads, the
nut-shaped guard, the petal limiters, the skirt/gussets, the matched
thread pair and the clamping cone are preserved.  The cap is unchanged.
All sizes not specified by the customer are explicit CAD assumptions;
the model remains an unprinted PETG prototype.
"""
from __future__ import annotations

import math
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import make_collet_handle as base
import make_collet_handle_nutguard as nut

OUT = nut.OUT
ASSEMBLY = OUT / "collet_handle_reinforced_softflex.forma"
PRINT_PLATE = OUT / "collet_handle_reinforced_softflex_print_plate.forma"

# CAD assumptions for the refinement (millimetres).  None of these numbers
# was specified by the customer.
SIDE_GROOVE_R = 0.85        # bare groove about 1.59 mm wide, not about 2 mm
SIDE_GROOVE_DEPTH = 0.55    # same shallow depth as the rejected version
SIDE_GROOVE_Z0 = 1.1        # just above the closed 1 mm rear base
SIDE_GROOVE_Z1 = 64.0       # rounded end reaches the guard root at Z64.7-65
GROOVE_WORM_R = 0.12        # small rounded rim bead
GUARD_TOP_WORM_R = 0.18     # tuned: no grazing edge on the seating plane
GUARD_LOWER_WORM_R = 0.18
LOWER_WORM_EMBED = 0.12     # keeps the 21 mm across-corners envelope
GUSSET_WORM_R = 0.22
TOP_WORM_OUTSET = 0.05
TOP_WORM_DROP = 0.08        # clears the cap ribs at the seating plane
THREAD_ROOT_WORM_R = 0.14   # tuned: no sharp grazing edge on the flanks
FLEX_ROOT_GROOVE_R = 0.45   # semicircular internal groove, R2 -> R2.45
FLEX_THREAD_GROOVE_WIRE = 0.90  # circular internal groove, 0.45 mm deep
SHARP_EDGE_ANGLE_DEG = 25.0


def f(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _surface_x(z: float) -> float:
    return base.section_at(z)[0] / 2.0


def _side_groove_path(sign: int) -> str:
    points = []
    z = SIDE_GROOVE_Z0
    while z <= SIDE_GROOVE_Z1 + 1e-9:
        x = sign * (_surface_x(z) + SIDE_GROOVE_R - SIDE_GROOVE_DEPTH)
        points.append(f"[{f(x)},0,{f(z)}]")
        z += 1.0
    if not points or abs(float(points[-1].split(",")[2][:-1]) - SIDE_GROOVE_Z1) > 1e-6:
        points.append(
            f"[{f(sign * (_surface_x(SIDE_GROOVE_Z1) + SIDE_GROOVE_R - SIDE_GROOVE_DEPTH))},0,"
            f"{f(SIDE_GROOVE_Z1)}]")
    return "[" + ",".join(points) + "]"


def _groove_rim_path(sign: int) -> str:
    """Capsule-shaped rim of one narrow groove on the oval grip surface."""
    half = math.sqrt(SIDE_GROOVE_R ** 2
                     - (SIDE_GROOVE_R - SIDE_GROOVE_DEPTH) ** 2)
    points: list[tuple[float, float, float]] = []

    def add(z: float, y: float) -> None:
        # Put the small worm on the rim, slightly inside the groove so the
        # visible line stays narrower than the rejected nut-guard version.
        x = sign * (_surface_x(z) - 0.10)
        y = y + (-0.015 if y > 0 else 0.015)
        point = (x, y, z)
        if not points or math.dist(point, points[-1]) > 1e-5:
            points.append(point)

    z = SIDE_GROOVE_Z0
    while z <= SIDE_GROOVE_Z1 + 1e-9:
        add(z, -half)
        z += 1.0
    add(SIDE_GROOVE_Z1, -half)
    for i in range(1, 13):
        phi = math.radians(-90.0 + 180.0 * i / 12.0)
        add(SIDE_GROOVE_Z1 + half * math.cos(phi), half * math.sin(phi))
    z = SIDE_GROOVE_Z1
    while z >= SIDE_GROOVE_Z0 - 1e-9:
        add(z, half)
        z -= 1.0
    add(SIDE_GROOVE_Z0, half)
    for i in range(1, 12):
        phi = math.radians(90.0 + 180.0 * i / 12.0)
        add(SIDE_GROOVE_Z0 + half * math.cos(phi), half * math.sin(phi))
    return "[" + ",".join(
        f"[{f(x)},{f(y)},{f(z)}]" for x, y, z in points) + "]"


def _rdp(points, tolerance: float):
    """Small 3D Ramer-Douglas-Peucker simplifier for measured edge chains."""
    if len(points) < 3:
        return list(points)
    first, last = points[0], points[-1]
    direction = last - first
    length = float((direction ** 2).sum() ** 0.5)
    if length < 1e-9:
        return [first, last]
    unit = direction / length
    offsets = points[1:-1] - first
    distances = ((offsets - (offsets @ unit)[:, None] * unit) ** 2).sum(axis=1) ** 0.5
    index = int(distances.argmax())
    if float(distances[index]) <= tolerance:
        return [first, last]
    split = index + 1
    return _rdp(points[:split + 1], tolerance)[:-1] + _rdp(points[split:], tolerance)


def _chains(vertex_ids, edge_set, vertices):
    """Split a sharp-edge component into sweepable open chains and loops."""
    adjacency = {v: set() for v in vertex_ids}
    for a, b in edge_set:
        adjacency[a].add(b)
        adjacency[b].add(a)
    unused = set(edge_set)
    result = []

    def walk(start, nxt):
        path = [start, nxt]
        unused.remove(tuple(sorted((start, nxt))))
        prev, cur = start, nxt
        while True:
            candidates = [v for v in adjacency[cur]
                          if tuple(sorted((cur, v))) in unused]
            if not candidates:
                break
            if len(candidates) == 1:
                following = candidates[0]
            else:
                incoming = vertices[cur] - vertices[prev]
                norm = float((incoming ** 2).sum() ** 0.5) or 1.0
                incoming /= norm
                following = max(
                    candidates,
                    key=lambda v: float(
                        ((vertices[v] - vertices[cur]) /
                         ((float(((vertices[v] - vertices[cur]) ** 2).sum() ** 0.5)) or 1.0)
                         ) @ incoming),
                )
            unused.remove(tuple(sorted((cur, following))))
            path.append(following)
            prev, cur = cur, following
            if cur == start:
                break
        return path

    # Open chains attached to ends/branches first.
    for node in list(adjacency):
        while True:
            candidates = [v for v in adjacency[node]
                          if tuple(sorted((node, v))) in unused]
            if not candidates or (len(adjacency[node]) == 2 and result):
                break
            result.append(walk(node, candidates[0]))
    # Remaining pure loops.
    while unused:
        a, b = next(iter(unused))
        result.append(walk(a, b))
    return result


@lru_cache(maxsize=1)
def _measured_guard_chains():
    """Measure the obvious guard joins on the preserved nut-guard solid.

    The old model has six top flat/rim joins and six continuous lower joins
    (each lower chain covers a flat and the adjacent rounded corners).
    The 0.5 mm guard-waffle pockets also have short sharp loops in the top
    Z band; they are excluded by length, so the accepted waffle is kept and
    is not mistaken for a rim join.
    """
    import numpy as np
    from forma.run import build

    result = build(nut.assembly_content(), base_dir=nut.OUT,
                   analyze_model=False)
    if not result.ok:
        raise ValueError(f"Cannot measure nut-guard source: {result.error}")
    source = {o.name: o for o in result.visible_solids()}["ручка"].manifold
    mesh = source.to_mesh()
    vertices = mesh.vert_properties[:, :3].astype(float)
    faces = mesh.tri_verts
    triangles = vertices[faces]
    cross = np.cross(triangles[:, 1] - triangles[:, 0],
                     triangles[:, 2] - triangles[:, 0])
    lengths = np.linalg.norm(cross, axis=1)
    normals = cross / np.maximum(lengths[:, None], 1e-30)
    edge_faces = {}
    for index, triangle in enumerate(faces):
        for a, b in ((triangle[0], triangle[1]),
                     (triangle[1], triangle[2]),
                     (triangle[2], triangle[0])):
            edge_faces.setdefault(tuple(sorted((int(a), int(b)))), []).append(index)
    sharp = {}
    for (a, b), adjacent in edge_faces.items():
        if len(adjacent) != 2:
            continue
        dot = float(np.clip(np.dot(normals[adjacent[0]],
                                   normals[adjacent[1]]), -1.0, 1.0))
        angle = math.degrees(math.acos(dot))
        if angle >= SHARP_EDGE_ANGLE_DEG:
            sharp[(a, b)] = angle

    def components(predicate):
        selected = [(a, b) for (a, b) in sharp
                    if predicate((vertices[a] + vertices[b]) * 0.5)]
        adjacency = {}
        for a, b in selected:
            adjacency.setdefault(a, set()).add(b)
            adjacency.setdefault(b, set()).add(a)
        seen = set()
        groups = []
        for start in adjacency:
            if start in seen:
                continue
            stack = [start]
            seen.add(start)
            ids = []
            while stack:
                current = stack.pop()
                ids.append(current)
                for other in adjacency[current]:
                    if other not in seen:
                        seen.add(other)
                        stack.append(other)
            group = set(ids)
            edges = {tuple(sorted((a, b))) for a, b in selected
                     if a in group and b in group}
            length = sum(float(np.linalg.norm(vertices[a] - vertices[b]))
                         for a, b in edges)
            groups.append((length, ids, edges))
        return groups

    def top_predicate(mid):
        radius = float(np.hypot(mid[0], mid[1]))
        return 70.80 < mid[2] < 71.01 and radius > 8.5

    def lower_predicate(mid):
        radius = float(np.hypot(mid[0], mid[1]))
        return 66.0 < mid[2] < 69.0 and radius > 8.5

    top = [g for g in components(top_predicate) if g[0] > 6.0]
    lower = [g for g in components(lower_predicate) if g[0] > 5.0]
    if (len(top), len(lower)) != (6, 6):
        raise ValueError(
            "Unexpected sharp-edge map on nut-guard: "
            f"top={len(top)}, lower={len(lower)}")

    def paths(groups, extend=0.20):
        output = []
        for _length, ids, edges in groups:
            for chain in _chains(ids, edges, vertices):
                was_closed = len(chain) > 2 and chain[0] == chain[-1]
                points = vertices[chain]
                if was_closed:
                    points = list(points[:-1])
                else:
                    points = _rdp(points, 0.025)
                # Round caps plus a small overlap keep adjacent measured
                # segments from leaving an accidental notch.
                for at_start in (True, False):
                    if len(points) < 2:
                        break
                    direction = (points[1] - points[0] if at_start
                                 else points[-1] - points[-2])
                    norm = float((direction ** 2).sum() ** 0.5) or 1.0
                    direction = direction / norm * extend
                    if at_start:
                        points.insert(0, points[0] - direction)
                    else:
                        points.append(points[-1] + direction)
                output.append(points)
        return output

    return paths(top), paths(lower)


def _path_text(points) -> str:
    return "[" + ",".join(
        f"[{f(float(p[0]))},{f(float(p[1]))},{f(float(p[2]))}]" for p in points) + "]"


def _gusset_worm_definitions():
    """Three simple worm paths on each triangular root-gusset seam.

    A single U-shaped sweep covers both hypotenuses and the outer lower
    edge, avoiding intersecting capsules at the outer corners.  Two straight
    capsules cover the radial base seams on the guard top.
    """
    lines, names = [], []
    for index, angle_deg in enumerate((60.0, 180.0, 300.0), 1):
        angle = math.radians(angle_deg)
        ux, uy = math.cos(angle), math.sin(angle)
        vx, vy = -math.sin(angle), math.cos(angle)

        def point(radius, side, z):
            return (radius * ux + side * 0.65 * vx,
                    radius * uy + side * 0.65 * vy, z)

        paths = [(
            [point(6.60, -1.0, 72.5), point(7.50, -1.0, 70.97),
             point(7.50, 1.0, 70.97), point(6.60, 1.0, 72.5)], 2)]
        for side in (-1.0, 1.0):
            paths.append(([point(6.65, side, 70.97),
                           point(7.45, side, 70.97)], 0))
        for path_index, (points, smooth) in enumerate(paths, 1):
            name = f"червяк_гусетки_{index}_{path_index}"
            path = "[" + ",".join(
                f"[{f(x)},{f(y)},{f(z)}]" for x, y, z in points) + "]"
            names.append(name)
            lines.append(
                f"{name} = sweep path={path} radius={f(GUSSET_WORM_R)} "
                f"sides=24 smooth={smooth} round_caps=1")
    return "\n".join(lines), names


def _measured_worm_block():
    top, lower = _measured_guard_chains()
    lines = []
    body_names = []

    top_names = []
    for index, points in enumerate(top, 1):
        name = f"червяк_гарды_верх_{index}"
        top_names.append(name)
        rim = []
        for x, y, z in points:
            radius = math.hypot(x, y)
            factor = (radius + TOP_WORM_OUTSET) / max(radius, 1e-9)
            rim.append((x * factor, y * factor, z - TOP_WORM_DROP))
        lines.append(
            f"{name} = sweep path={_path_text(rim)} "
            f"radius={f(GUARD_TOP_WORM_R)} sides=28 smooth=2 round_caps=1")
    # The cap's sixteen ribs reach R9.5 at Z71.  Trim only the lower
    # envelope of those ribs from the upper rim worms; the rest of each
    # worm remains on the visible guard edge and the assembly stays clear.
    lines.append(
        "защита_червяков_гладкая = cylinder radius=8.55 height=0.6 "
        "at=[0,0,z_stem] segments=64\n"
        "защита_червяков_ребро = box size=[1.5,2.1,0.6] at=[8.9,0,z_stem]\n"
        "защита_червяков_рёбра = array [защита_червяков_ребро] count=16 "
        "mode=radial around=z center=[0,0,0]\n"
        "защита_червяков_верх = union [защита_червяков_гладкая,"
        "защита_червяков_рёбра]\n"
        "червяки_гарды_верх_сырец = union [" + ",".join(top_names) + "]\n"
        "червяки_гарды_верх = difference [червяки_гарды_верх_сырец,"
        "защита_червяков_верх]")
    body_names.append("червяки_гарды_верх")
    for index, points in enumerate(lower, 1):
        name = f"червяк_гарды_низ_{index}"
        body_names.append(name)
        embedded = []
        for x, y, z in points:
            radius = math.hypot(x, y)
            factor = max(0.0, radius - LOWER_WORM_EMBED) / max(radius, 1e-9)
            embedded.append((x * factor, y * factor, z))
        lines.append(
            f"{name} = sweep path={_path_text(embedded)} "
            f"radius={f(GUARD_LOWER_WORM_R)} sides=24 smooth=0 round_caps=1")

    gusset_lines, gusset_names = _gusset_worm_definitions()
    body_names.extend(gusset_names)
    lines.append(gusset_lines)
    return "\n".join(lines), body_names


def _thread_root_worm_definitions():
    """Two helical worms on the male thread/core root joins.

    They follow the same 5.2-turn path and lead-in as the male thread, but sit
    at the R6 core/root intersection.  Their maximum radius stays below the
    cap's 7 mm channel, so the working crest and the cap fit are untouched.
    """
    turns = 5.2
    pitch = 2.0
    phase = -0.2
    lead_in = 0.75
    lead_offset = -1.0
    centre_r = (14.0 - 1.3 - 0.05) / 2.0
    root_r = 0.65 * 0.60
    steps = int(turns * 32)
    lines, names = [], []
    for index, z_offset in enumerate((0.65, -0.715), 1):
        points = []
        for i in range(steps + 1):
            along = turns * i / steps
            theta = 2.0 * math.pi * (along + phase)
            u = min(1.0, max(0.0, along / lead_in))
            blend = u * u * (3.0 - 2.0 * u)
            path_r = centre_r + lead_offset * (1.0 - blend)
            radius = path_r - root_r + 0.095
            points.append((radius * math.cos(theta),
                           radius * math.sin(theta),
                           72.6 + along * pitch + z_offset))
        # The upper flank worm must stop before the cap's thread runout and
        # clamping cone.  Clip it conservatively at Z82.9; the lower flank
        # ends earlier naturally and keeps the complete working-thread root.
        clipped = [p for p in points if p[2] <= 82.9]
        if len(clipped) < len(points) and clipped:
            a, b = clipped[-1], points[len(clipped)]
            if abs(b[2] - a[2]) > 1e-9:
                t = (82.9 - a[2]) / (b[2] - a[2])
                clipped.append(tuple(a[k] + t * (b[k] - a[k]) for k in range(3)))
        points = clipped
        name = f"червяк_резьбы_{index}"
        names.append(name)
        lines.append(
            f"{name} = sweep path={_path_text(points)} "
            f"radius={f(THREAD_ROOT_WORM_R)} sides=20 smooth=0 round_caps=1")
    return "\n".join(lines), names


def _without_guard_waffle(text: str) -> str:
    """Remove only the upper guard waffle; keep the grip waffle."""
    start = text.index("# 2б. Квадратная вафельная сетка")
    end = text.index("# 6а. Две неглубокие", start)
    text = text[:start] + text[end:]
    old = "гарда_с_вафлей,ствол_заготовка"
    if old not in text:
        raise ValueError("Guard waffle union anchor not found")
    return text.replace(old, "гарда_заготовка,ствол_заготовка", 1)


def _flex_groove_cutters() -> str:
    """Two internal rounded grooves that define petal flex zones.

    The lower one is a circumferential torus-like groove in the Ø4 bore,
    immediately above the guard/skirt root.  The upper one is a round-wire
    helical groove following the male thread's pitch, hand, phase and lead-in,
    so the petal wall is thinned along the thread line rather than across it.
    Both cutters are wholly inside the bore and cannot mark the outside.
    """
    zc = 71.45
    r = FLEX_ROOT_GROOVE_R
    # The flat ends at Z=zc±r lie inside the existing Ø4 bore, so they
    # disappear in the union and leave only the tangent circular groove.
    profile = [[0.0, zc - r], [2.0, zc - r]]
    for i in range(1, 25):
        angle = math.radians(-90.0 + 180.0 * i / 24.0)
        profile.append((2.0 + r * math.cos(angle),
                        zc + r * math.sin(angle)))
    profile.append((0.0, zc + r))
    profile_text = "[" + ",".join(
        f"[{f(rr)},{f(zz)}]" for rr, zz in profile) + "]"
    return f'''# Внутренние сгибные канавки лепестков. Нижняя — кольцевая, в
# отверстии Ø4 у корня/гарды; наружная юбка и гарда не прорезаются.
канавка_корня_лепестков = lathe points={profile_text} segments=128 tolerance=0.001
# Верхняя — круглая винтовая канавка глубиной 0,45 мм в стенке отверстия.
# Шаг, рука, фаза и радиальный ввод повторяют наружную резьбу, поэтому
# канавка идёт вдоль линий резьбы, а не поперёк лепестков.
канавка_резьбы_лепестков = spring diameter=4.0 wire={f(FLEX_THREAD_GROOVE_WIRE)} turns=(thread_l+0.4)/thread_pitch pitch=thread_pitch right=true lead_in=thread_lead_in lead_in_offset=0-thread_lead_offset phase=0-(0.4/thread_pitch) lead_out=0.75 lead_out_offset=-0.8 at=[0,0,z_thread_start-0.4]'''


def common_geometry() -> str:
    # The customer asked to remove the upper guard waffle; the grip waffle,
    # limiters and cap are deliberately left untouched.
    text = _without_guard_waffle(nut.common_geometry())

    # Narrower, full-length side grooves replace the rejected Z20-44 guess.
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("боковая_прорезь_плюс = "):
            lines[index] = (
                f"боковая_прорезь_плюс = sweep path={_side_groove_path(1)} "
                f"radius={f(SIDE_GROOVE_R)} sides=32 smooth=4 round_caps=1")
        elif line.startswith("боковая_прорезь_минус = "):
            lines[index] = (
                f"боковая_прорезь_минус = sweep path={_side_groove_path(-1)} "
                f"radius={f(SIDE_GROOVE_R)} sides=32 smooth=4 round_caps=1")
    text = "\n".join(lines) + ("\n" if text.endswith("\n") else "")

    flex_grooves = _flex_groove_cutters()
    text = text.replace("ручка_сырец = union [рукоятка_заготовка",
                        flex_grooves + "\nручка_сырец = union [рукоятка_заготовка", 1)
    old_difference = "прорези_боковые,вафля_1"
    if old_difference not in text:
        raise ValueError("Flex groove difference anchor not found")
    text = text.replace(
        old_difference,
        "прорези_боковые,канавка_корня_лепестков,канавка_резьбы_лепестков,вафля_1",
        1)

    measured, body_names = _measured_worm_block()
    thread_worm_text, thread_worm_names = _thread_root_worm_definitions()
    measured += "\n" + thread_worm_text
    measured += (
        "\nчервяки_резьбы_сырец = union ["
        + ",".join(thread_worm_names)
        + "]\nчервяки_резьбы = difference [червяки_резьбы_сырец,прорези]")
    body_names.append("червяки_резьбы")
    for index, sign in enumerate((1, -1), 1):
        name = f"червяк_прорези_{index}"
        body_names.append(name)
        measured += (
            f"\n{name} = sweep path={_groove_rim_path(sign)} "
            f"radius={f(GROOVE_WORM_R)} sides=20 smooth=3 closed_path=true")

    block = f'''
# 8. Мягкие «сферические червячки» на измеренных острых стыках гарды,
# прорезей, гусеток и корней наружной резьбы. Червячки выращиваются после
# всех прорезей, поэтому не срезаются ими. Верхние червячки гарды лежат
# снаружи колпачка; посадочная плоскость, вафля и резьбовая пара не меняются.
ручка_черновая = union [ручка_после_прорезей,блямбы]
{measured}
червяки = union [{','.join(body_names)}]
ручка = union [ручка_черновая,червяки]
'''
    old = "ручка = union [ручка_после_прорезей,блямбы]"
    if old not in text:
        raise ValueError("Final nut-guard union not found")
    text = text.replace(old, block.strip("\n"), 1)
    return text


def assembly_content() -> str:
    return common_geometry() + '''
# Сборка в рабочем положении. Усиленные радиусные переходы лепестков
# остаются внутри входа колпачка; резьбовая пара имеет согласованный профиль.
колпачок_сборка = translate [колпачок] offset=[0,0,z_stem]
'''


def plate_content() -> str:
    return common_geometry() + '''
# Печатная раскладка: рукоятка на заднем торце, колпачок на открытом торце.
на_столе_колпачок = translate [колпачок] offset=[48,0,0]
на_столе_ручка = translate [ручка] offset=[0,0,0]
'''


def outputs() -> dict[Path, str]:
    return {ASSEMBLY: assembly_content(), PRINT_PLATE: plate_content()}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for path, text in outputs().items():
        path.write_text(text, encoding="utf-8")
        print("Wrote", path)


if __name__ == "__main__":
    main()