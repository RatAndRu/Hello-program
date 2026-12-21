#!/usr/bin/env python3
"""Render clay previews for DRAKON K-30."""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from matplotlib.collections import PolyCollection
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image, ImageDraw, ImageFont


def render_view(mesh, path, elev, azim, title, size=(1100, 1000)):
    triangles = mesh.vertices[mesh.faces]
    normals = mesh.face_normals
    centers = triangles.mean(axis=1)
    light = np.array([0.35, -0.55, 0.76])
    light /= np.linalg.norm(light)
    diffuse = np.clip(normals @ light, 0, 1)
    intensity = 0.48 + 0.52 * diffuse

    base = np.array([0.86, 0.39, 0.24])  # warm clay
    rock = np.array([0.28, 0.43, 0.47])
    wing = np.array([0.91, 0.64, 0.25])
    colors = np.tile(base, (len(triangles), 1))
    rock_mask = centers[:, 2] < 4.5
    colors[rock_mask] = rock
    wing_mask = (np.abs(centers[:, 0]) > 5.3) & (centers[:, 1] > 1.0) & (centers[:, 2] > 14.0)
    colors[wing_mask] = wing
    colors = np.clip(colors * intensity[:, None], 0, 1)

    fig = plt.figure(figsize=(size[0] / 150, size[1] / 150), dpi=150, facecolor="#edf1ef")
    ax = fig.add_axes([0, 0, 1, 1], projection="3d", facecolor="#edf1ef")
    collection = Poly3DCollection(triangles, facecolors=colors, edgecolors="none", linewidths=0)
    ax.add_collection3d(collection)

    # Soft schematic ground shadow; this is not part of the STL.
    ground = np.array([[-19, -16, -0.08], [20, -16, -0.08], [20, 16, -0.08], [-19, 16, -0.08]])
    ax.add_collection3d(
        Poly3DCollection([ground], facecolors=[(0.70, 0.76, 0.73, 0.45)], edgecolors="none")
    )
    ax.set_xlim(-19, 20)
    ax.set_ylim(-17, 16)
    ax.set_zlim(-0.1, 35)
    ax.set_box_aspect((39, 33, 35.1))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title, color="#233238", fontsize=17, pad=8, fontfamily="DejaVu Sans")
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor(), transparent=False)
    plt.close(fig)


def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def compose(paths, output):
    hero = Image.open(paths[0]).convert("RGB")
    rear = Image.open(paths[1]).convert("RGB")
    top = Image.open(paths[2]).convert("RGB")
    canvas = Image.new("RGB", (1800, 1250), "#edf1ef")
    hero.thumbnail((1180, 1160), Image.Resampling.LANCZOS)
    rear.thumbnail((590, 590), Image.Resampling.LANCZOS)
    top.thumbnail((590, 590), Image.Resampling.LANCZOS)
    canvas.paste(hero, (10, 55))
    canvas.paste(rear, (1195, 55))
    canvas.paste(top, (1195, 650))
    draw = ImageDraw.Draw(canvas)
    draw.text((42, 12), "DRAKON K-30", fill="#18333a", font=font(38, True))
    draw.text((310, 23), "дракончик-калибровка · 32 × 24,6 × 32 мм", fill="#426068", font=font(23))
    draw.text((1210, 25), "задняя сторона: стенки и конусы", fill="#426068", font=font(20))
    draw.text((1210, 620), "вид сверху: крылья 60° / 45° / 30°", fill="#426068", font=font(20))
    canvas.save(output, quality=94)


def make_test_map(path):
    """A readable schematic of the measurable features (not a print plate)."""
    canvas = Image.new("RGB", (1600, 1120), "#f4f6f4")
    draw = ImageDraw.Draw(canvas)
    ink = "#18333a"
    muted = "#52696f"
    teal = "#327780"
    coral = "#d66a45"
    gold = "#d59a32"
    draw.text((48, 28), "DRAKON K-30 · карта проверок", fill=ink, font=font(38, True))
    draw.text((50, 80), "Все размеры в миллиметрах. Схема не в масштабе для мелких подписей.", fill=muted, font=font(21))

    # Front: six horizontal gauging holes.
    draw.rounded_rectangle((45, 130, 1555, 435), radius=22, fill="white", outline="#d5dfdc", width=2)
    draw.text((75, 152), "1 · Передняя сторона: отверстия", fill=ink, font=font(27, True))
    cx, bottom, scale = 800, 350, 29
    draw.rounded_rectangle((cx - 16 * scale, bottom - 5 * scale, cx + 16 * scale, bottom), radius=14, fill="#e7edeb", outline=teal, width=3)
    xs = (-12.0, -7.2, -2.4, 2.4, 7.2, 12.0)
    diameters = (0.6, 0.8, 1.0, 1.5, 2.0, 3.0)
    for x, diameter in zip(xs, diameters):
        px = cx + x * scale
        py = bottom - 2.2 * scale
        radius = diameter * scale / 2
        draw.ellipse((px - radius, py - radius, px + radius, py + radius), fill=ink, outline=coral, width=3)
        label = f"Ø{diameter:g}"
        box = draw.textbbox((0, 0), label, font=font(20, True))
        draw.text((px - (box[2] - box[0]) / 2, 370), label, fill=ink, font=font(20, True))
        draw.line((px, py + radius + 4, px, 362), fill="#9aabb0", width=1)

    # Rear top: wall gauges and cone positions.
    draw.rounded_rectangle((45, 465, 790, 1070), radius=22, fill="white", outline="#d5dfdc", width=2)
    draw.text((75, 488), "2 · Задняя сторона: стенки и конусы", fill=ink, font=font(27, True))
    draw.ellipse((140, 575, 700, 965), fill="#e7edeb", outline=teal, width=3)
    draw.text((174, 990), "Вид сверху на постамент; дракон условно не показан", fill=muted, font=font(18))
    # x/y mapping: x -16..16, y -12.5..12.5, y up on page.
    map_cx, map_cy, map_scale = 420, 770, 15
    for x, thickness in zip((-12.0, -8.7, -5.4, -2.1), (0.4, 0.6, 0.8, 1.0)):
        px = map_cx + x * map_scale
        py = map_cy - 8.0 * map_scale
        w = max(3, thickness * map_scale)
        d = 2.6 * map_scale
        draw.rectangle((px - w / 2, py - d / 2, px + w / 2, py + d / 2), fill=coral)
        draw.text((px - 22, py + 30), f"{thickness:g}", fill=ink, font=font(19, True))
    for x, angle in zip((3.8, 8.3, 12.2), (10, 20, 30)):
        px = map_cx + x * map_scale
        py = map_cy - 8.2 * map_scale
        r = (2.0 + angle / 12) * map_scale / 2
        draw.ellipse((px - r, py - r, px + r, py + r), outline=gold, width=5)
        draw.text((px - 29, py - r - 34), f"{angle}°", fill="#946b1e", font=font(19, True))
    draw.text((165, 555), "Числа внизу: толщина 0,4 / 0,6 / 0,8 / 1,0", fill=muted, font=font(18))
    draw.text((165, 1020), "Круги справа: полуугол конуса 10° / 20° / 30°", fill=muted, font=font(18))

    # Wing angles.
    draw.rounded_rectangle((825, 465, 1555, 1070), radius=22, fill="white", outline="#d5dfdc", width=2)
    draw.text((855, 488), "3 · Крылья: угол нижней грани", fill=ink, font=font(27, True))
    origin = (965, 930)
    length = 520
    for angle, color in ((60, teal), (45, gold), (30, coral)):
        end = (origin[0] + length * math.cos(math.radians(angle)), origin[1] - length * math.sin(math.radians(angle)))
        draw.line((*origin, *end), fill=color, width=12)
        draw.ellipse((end[0] - 10, end[1] - 10, end[0] + 10, end[1] + 10), fill=color)
        draw.text((end[0] - 55, end[1] - 45), f"{angle}°", fill=color, font=font(27, True))
    draw.line((900, 930, 1490, 930), fill="#9aabb0", width=3)
    draw.text((970, 965), "горизонталь", fill=muted, font=font(19))
    draw.text((875, 1015), "30° — стресс-тест; поддержки для сравнения выключены", fill=muted, font=font(19))
    canvas.save(path, quality=94)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--model-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "examples" / "calibration_dragon",
    )
    args = parser.parse_args()
    mesh = trimesh.load_mesh(args.model_dir / "drakon_k30.stl")
    temp = []
    for index, (elev, azim, title, filename) in enumerate(
        (
            (20, -55, "Общий вид", "_view_hero.png"),
            (18, 125, "Задняя сторона", "_view_rear.png"),
            (62, -65, "Вид сверху", "_view_top.png"),
        )
    ):
        path = args.model_dir / filename
        render_view(mesh, path, elev, azim, title)
        temp.append(path)
    compose(temp, args.model_dir / "drakon_k30_preview.png")
    make_test_map(args.model_dir / "drakon_k30_test_map.png")
    for path in temp:
        path.unlink()
    print(f"Wrote {args.model_dir / 'drakon_k30_preview.png'}")
    print(f"Wrote {args.model_dir / 'drakon_k30_test_map.png'}")


if __name__ == "__main__":
    main()