"""Render actual V8/V9 CAD for review, not photographs of printed parts.

Comparison viewpoints approximately follow the seven annotated screenshots;
the viewer's exact lens, clipping, lighting and object visibility are unknown.
Requires Pillow, trimesh, embreex, NumPy, Manifold3D, and DejaVu Sans. No image
from the user or network is needed. The output is not proof of a physical fit.
"""
from __future__ import annotations

import argparse
from copy import copy
import math
from pathlib import Path
import sys
import tempfile

import manifold3d as mf
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.geometry import crease_normals, manifold_mesh  # noqa: E402
from forma.render import VIEWS, render_single  # noqa: E402
from forma.run import build  # noqa: E402
import make_clover_led_v9_cleaned as maker  # noqa: E402


# Number and pose correspond to the seven user views, not to measured features.
CASES = (
    ("1", "ПЕРЕХОД ДНА У ПРУЖИНЫ", (16.8, 2.4, 9), -28.2, 78.9, 845, 762,
     ("корпус_клевера", "пружина_право")),
    ("2", "ПОЛКА И ПРИМЫКАНИЕ", (19.3, .9, 5.2), 14.1, 21.8, 834, 742,
     ("корпус_клевера", "пружина_право")),
    ("3", "КРАЙ ПОСАДКИ СЕРДЦА", (19.8, -2.7, 7.5), 14.1, 21.8, 864, 757,
     ("корпус_клевера", "пружина_право")),
    ("4", "ОКНО ФИКСАТОРА", (14.2, -1, 3.4), 3.5, 2.9, 860, 769,
     ("корпус_клевера", "пружина_право")),
    ("5", "УГЛЫ ВНУТРЕННЕГО КАНАЛА", (20.1, -8.4, 6.2), 21.9, 40.7, 833, 757,
     ("корпус_клевера", "пружина_право")),
    ("6", "КОРЕНЬ ЛАПКИ ОТСЕКА", (-7.3, -.3, -9.3), 32.6, -31.6, 858, 733,
     ("корпус_клевера",)),
    ("7", "КАМЕРА У УШКА", (-2.5, -3.1, -29.3), -2.3, -51.8, 882, 765,
     ("корпус_клевера", "плюс_отсека", "минус_отсека")),
)


def font(size, bold=False):
    return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", size)


def normalized(a):
    length = np.linalg.norm(a, axis=-1, keepdims=True)
    return a / np.maximum(length, 1e-15)


def ray_view(eye, azimuth, elevation, w, h, objects):
    """Simple perspective rendering of the real meshes, with crease normals."""
    az, el = map(math.radians, (azimuth, elevation))
    direction = np.array([math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el)])
    forward = -direction
    right = normalized(np.cross(forward, [0, 0, 1]))
    up = normalized(np.cross(right, forward))
    tangent = math.tan(math.radians(34/2))  # approximate, not the viewer's measured lens
    x, y = np.meshgrid(np.arange(w)+.5, np.arange(h)+.5)
    x = (x-w/2)/(h/2)*tangent
    y = -(y-h/2)/(h/2)*tangent
    rays = normalized(forward[None, :] + x.reshape(-1, 1)*right + y.reshape(-1, 1)*up)
    origins = np.broadcast_to(np.asarray(eye, dtype=float), (len(rays), 3)).copy()
    vertices, faces, normals, colors = [], [], [], []
    count = 0
    for obj in objects:
        v, f = manifold_mesh(obj.manifold)
        v, n, f = crease_normals(v, f, 38)
        vertices.append(v)
        normals.append(n)
        faces.append(f + count)
        count += len(v)
        if obj.name.startswith("пружина"):
            color = [190, 194, 191]
        elif "плюс" in obj.name:
            color = [200, 100, 90]
        elif "минус" in obj.name:
            color = [40, 52, 65]
        else:
            color = [77, 155, 117]
        colors.extend([color]*len(f))
    mesh = trimesh.Trimesh(vertices=np.vstack(vertices), faces=np.vstack(faces), process=False)
    n = np.vstack(normals)
    colors = np.asarray(colors)
    face_normals = mesh.face_normals
    intersector = RayMeshIntersector(mesh)
    output = np.zeros((len(rays), 3), dtype=np.uint8)
    output[:] = [11, 14, 19]
    for start in range(0, len(rays), 50000):
        end = min(start+50000, len(rays))
        tri, ray, loc = intersector.intersects_id(origins[start:end], rays[start:end],
                                                  multiple_hits=True, return_locations=True)
        d = rays[start:end][ray]
        dist = np.einsum("ij,ij->i", loc-origins[start:end][ray], d)
        valid = (np.einsum("ij,ij->i", face_normals[tri], d) < -1e-7) & (dist > .003)
        tri, ray, loc, dist = tri[valid], ray[valid], loc[valid], dist[valid]
        order = np.lexsort((dist, ray))
        tri, ray, loc = tri[order], ray[order], loc[order]
        _, unique = np.unique(ray, return_index=True)
        tri, ray, loc = tri[unique], ray[unique], loc[unique]
        bary = trimesh.triangles.points_to_barycentric(mesh.triangles[tri], loc)
        nn = normalized(np.sum(n[mesh.faces[tri]]*bary[:, :, None], axis=1))
        light = normalized(-.4*right + .5*up + .8*direction)
        fill = normalized(.5*right + .25*up + .6*direction)
        lit = .49 + .35*np.maximum(0, nn@light) + .13*np.maximum(0, nn@fill)
        output[start+ray] = (colors[tri]*lit[:, None] + 15).clip(0, 255).astype("uint8")
    return Image.fromarray(output.reshape(h, w, 3))


def comparison(old, new, output):
    width, row_height, pad, panel_w = 1720, 735, 40, 800
    height = 140 + len(CASES)*row_height + 66
    img = Image.new("RGB", (width, height), (10, 18, 19))
    d = ImageDraw.Draw(img)
    d.text((pad, 22), "КЛЕВЕР V9  /  СРАВНЕНИЕ ПО СЕМИ РАКУРСАМ", font=font(32, True), fill=(235, 245, 239))
    d.text((pad, 70), "CAD, НЕ ПЕЧАТЬ  •  ракурсы приблизительные; исходная видимость и камера могут отличаться", font=font(20), fill=(169, 196, 181))
    for i, (number, title, eye, az, el, iw, ih, names) in enumerate(CASES):
        y = 130 + i*row_height
        d.text((pad, y), f"{number}  {title}", font=font(24, True), fill=(229, 241, 234))
        for col, (tag, objs) in enumerate((("V8 / ДО", old), ("V9 / ПОСЛЕ", new))):
            x = pad + col*(panel_w+40)
            d.rounded_rectangle((x, y+35, x+panel_w, y+697), radius=12, fill=(19, 30, 29), outline=(55, 83, 70), width=2)
            d.text((x+15, y+42), tag, font=font(18, True), fill=(111, 228, 157))
            rh = int(round(panel_w*ih/iw))
            image = ray_view(eye, az, el, panel_w, rh, [objs[name] for name in names])
            image.thumbnail((panel_w-16, 625), Image.Resampling.LANCZOS)
            img.paste(image, (x+(panel_w-image.width)//2, y+70+(625-image.height)//2))
        print(f"Rendered screenshot viewpoint {number}", flush=True)
    d.text((pad, height-48), "В зоне 7 остаётся контур гнезда сердца; совпадение границ выреза с разметкой требует проверки.",
           font=font(18, True), fill=(241, 171, 139))
    output.parent.mkdir(parents=True, exist_ok=True)
    img.save(output, optimize=True)
    print(f"Wrote {output}", flush=True)


def clipped(objects, name, lo, hi):
    obj = copy(objects[name])
    obj.manifold ^= mf.Manifold.cube([hi[i]-lo[i] for i in range(3)]).translate(lo)
    return obj


def details(objects, output):
    VIEWS.update({
        "v9_face": ((0, 0, 1), (0, 1, 0)),
        "v9_open": ((.4, -.7, -1.8), (0, -1, 0)),
        "v9_detail": ((.4, -.5, -1), (0, -1, 0)),
        "v9_slider": ((.4, -.6, 1), (0, 1, 0)),
        "v9_spring": ((.2, -.3, 1.8), (0, 1, 0)),
    })
    led = copy(objects["макет_LED"])
    led.emissive, led.emissive_strength = "", 0
    face = [objects["корпус_клевера"], *(objects["лист_"+d] for d, _ in (("верх", 0), ("право", -90), ("низ", 180), ("лево", 90))), led]
    heart = copy(objects["сердце_мест"])
    heart.color = "#66d976"
    spring = copy(objects["пружина_верх_мест"])
    spring.color = "#a9c6b0"
    views = [
        ("01", "ЛИЦО", "Четыре раздельных сердца; LED условный.", face, "v9_face"),
        ("02", "ВНУТРЕННЯЯ СТОРОНА", "Часть стенки и мостика у ушка удалена.", [objects["корпус_клевера"]], "v9_open"),
        ("03", "ОБРЕЗ КАМЕРЫ", "Открыта полость кнопки; изоляция не доказана.", [clipped(objects, "корпус_клевера", [-15, 7, -13], [15, 22, 5])], "v9_detail"),
        ("04", "ИЗНАНКА СЕРДЦА", "Скруглённые лапки и переходы у их корней.", [heart], "v9_detail"),
        ("05", "РЕБРО ОТСЕКА", "Скошенный и округлённый корень лапки.", [clipped(objects, "корпус_клевера", [10, 6, -8.5], [15, 12.5, -3.5])], "v9_detail"),
        ("06", "ПОЛЗУНОК", "Округлённые ножки и переходы к ручке.", [objects["ползунок"]], "v9_slider"),
        ("07", "ПРОРЕЗНАЯ ПРУЖИНА", "0,8 мм; сравнить с V7 на пробнике.", [spring], "v9_spring"),
        ("08", "ПОСАДКА СЕРДЦА", "Четыре аналогичных гнезда и отдельные пружины.", [clipped(objects, "корпус_клевера", [-10, 10, -4], [10, 22, 4.21])], "v9_detail"),
    ]
    img = Image.new("RGB", (2200, 3500), (10, 18, 19))
    draw = ImageDraw.Draw(img)
    draw.text((55, 26), "КЛЕВЕР V9  /  ДЕТАЛИ МОДЕЛИ", font=font(41, True), fill=(235, 245, 239))
    draw.text((58, 86), "Редактируемая CAD-геометрия, построенная на основе V8", font=font(23), fill=(169, 196, 181))
    with tempfile.TemporaryDirectory() as temp:
        for index, (number, title, note, solids, view) in enumerate(views):
            target = render_single(solids, temp, number+".png", size=860, ss=2, view=view)
            x, y = 55 + (index % 2)*1065, 145 + (index // 2)*817
            draw.rounded_rectangle((x, y, x+1035, y+790), radius=20, fill=(18, 29, 29), outline=(55, 83, 70), width=2)
            draw.text((x+20, y+15), number, font=font(20, True), fill=(111, 228, 157))
            draw.text((x+67, y+11), title, font=font(26, True), fill=(235, 245, 239))
            picture = Image.open(target).convert("RGB").crop((45, 65, 815, 815))
            picture.thumbnail((990, 660), Image.Resampling.LANCZOS)
            img.paste(picture, (x+(1035-picture.width)//2, y+57+(660-picture.height)//2))
            draw.text((x+22, y+745), note, font=font(20), fill=(175, 197, 187))
            print(f"Rendered detail {number}", flush=True)
    draw.text((58, 3440), "НЕ ФИЗИЧЕСКАЯ ПЕЧАТЬ: посадка, возврат, прочность и безопасность не подтверждены.",
              font=font(22, True), fill=(241, 171, 139))
    output.parent.mkdir(parents=True, exist_ok=True)
    img.save(output, optimize=True)
    print(f"Wrote {output}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", choices=("comparison", "details", "both"), default="both")
    ap.add_argument("--comparison", type=Path, default=ROOT / "examples" / "clover_V9_CLEANED_marked_views.png")
    ap.add_argument("--details", type=Path, default=ROOT / "examples" / "clover_V9_CLEANED_visual_review.png")
    args = ap.parse_args()
    def load(path):
        result = build(path.read_text(encoding="utf-8"), analyze_model=False)
        if not result.ok:
            raise ValueError(result.error)
        return result.scene.objects
    new = load(maker.ASSEMBLY)
    if args.only in ("comparison", "both"):
        comparison(load(maker.SOURCE), new, args.comparison)
    if args.only in ("details", "both"):
        details(new, args.details)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
