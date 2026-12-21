#!/usr/bin/env python3
"""Clay, test-map and crystal-section renders for DRAKON K-31."""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from matplotlib.collections import PolyCollection
from shapely.geometry import Polygon
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image, ImageDraw

from render_calibration_dragon import font


def render_view(mesh, path, elev, azim, title, size=(1100, 1000), crystal_alpha=False):
    triangles = mesh.vertices[mesh.faces]
    normals = mesh.face_normals
    centers = triangles.mean(axis=1)
    light = np.array([0.35, -0.55, 0.76])
    light /= np.linalg.norm(light)
    intensity = 0.47 + 0.53 * np.clip(normals @ light, 0, 1)

    body = np.array([0.86, 0.39, 0.24])
    rock = np.array([0.28, 0.43, 0.47])
    wing = np.array([0.91, 0.64, 0.25])
    crystal = np.array([0.35, 0.82, 0.86])
    colors = np.tile(body, (len(triangles), 1))
    rock_mask = centers[:, 2] < 4.5
    colors[rock_mask] = rock
    wing_mask = (np.abs(centers[:, 0]) > 2.4) & (centers[:, 1] > 0.8) & (centers[:, 2] > 18.0)
    colors[wing_mask] = wing
    crystal_mask = (centers[:, 0] > 1.8) & (centers[:, 1] > 5.0) & (centers[:, 2] > 4.0)
    colors[crystal_mask] = crystal
    colors = np.clip(colors * intensity[:, None], 0, 1)
    rgba = np.column_stack((colors, np.ones(len(colors))))
    if crystal_alpha:
        rgba[crystal_mask, 3] = 0.55

    fig = plt.figure(figsize=(size[0] / 150, size[1] / 150), dpi=150, facecolor="#edf1ef")
    ax = fig.add_axes([0, 0, 1, 1], projection="3d", facecolor="#edf1ef")
    collection = Poly3DCollection(triangles, facecolors=rgba, edgecolors="none", linewidths=0)
    ax.add_collection3d(collection)
    ground = np.array([[-19, -16, -0.08], [20, -16, -0.08], [20, 16, -0.08], [-19, 16, -0.08]])
    ax.add_collection3d(Poly3DCollection([ground], facecolors=[(0.70, 0.76, 0.73, 0.42)], edgecolors="none"))
    ax.set_xlim(-19, 20)
    ax.set_ylim(-17, 16)
    ax.set_zlim(-0.1, 35)
    ax.set_box_aspect((39, 33, 35.1))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title, color="#233238", fontsize=17, pad=8, fontfamily="DejaVu Sans")
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


def compose_k31(paths, output):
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
    draw.text((42, 12), "DRAKON K-31", fill="#18333a", font=font(38, True))
    draw.text((330, 23), "чешуя · цельные крылья · полые кристаллы · 32 × 24,6 × 33,2 мм", fill="#426068", font=font(22))
    draw.text((1210, 25), "задняя сторона: кристаллы и стенки", fill="#426068", font=font(20))
    draw.text((1210, 620), "вид сверху: крылья без щелей", fill="#426068", font=font(20))
    canvas.save(output, quality=94)


def crystal_section(mesh, path):
    section = mesh.section(plane_origin=(0, 8.4, 0), plane_normal=(0, 1, 0))
    if section is None:
        raise RuntimeError("Crystal section is empty")
    # Path2D.to_2D() returns a transform back to world coordinates. Applying
    # it keeps the drawing on familiar world X/Z axes while polygons_full
    # correctly preserves the hollow cavities and lattice islands.
    planar, to_3d = section.to_2D()

    def world_ring(ring):
        uv = np.column_stack((np.asarray(ring.xy).T, np.zeros(len(ring.xy[0])), np.ones(len(ring.xy[0]))))
        world = (to_3d @ uv.T).T
        return np.column_stack((world[:, 0], world[:, 2]))

    polygons = []
    for poly in planar.polygons_full:
        shell = world_ring(poly.exterior)
        holes = [world_ring(interior) for interior in poly.interiors]
        polygons.append(Polygon(shell, holes))
    fig, ax = plt.subplots(figsize=(12, 6.5), dpi=160, facecolor="#f4f7f5")
    for polygon in polygons:
        if polygon.is_empty:
            continue
        geoms = [polygon] if polygon.geom_type == "Polygon" else list(getattr(polygon, "geoms", []))
        for geom in geoms:
            if geom.geom_type != "Polygon":
                continue
            x, z = geom.exterior.xy
            collection = PolyCollection([np.column_stack((x, z))], facecolors="#69bdc4", edgecolors="#225b64", linewidths=1.0)
            ax.add_collection(collection)
            for interior in geom.interiors:
                ix, iz = interior.xy
                ax.fill(ix, iz, color="#f4f7f5")
    ax.autoscale()
    ax.set_aspect("equal")
    ax.set_xlim(0.5, 17.2)
    ax.set_ylim(2.8, 15.0)
    ax.set_xlabel("X, мм")
    ax.set_ylabel("Z, мм")
    ax.set_title("DRAKON K-31 · сечение через кристаллы: тонкая оболочка и внутренний каркас", fontsize=14)
    ax.grid(True, alpha=0.18)
    fig.tight_layout()
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


def test_map(path):
    canvas = Image.new("RGB", (1600, 1050), "#f4f6f4")
    draw = ImageDraw.Draw(canvas)
    ink, muted, teal, coral, gold = "#18333a", "#52696f", "#327780", "#d66a45", "#b88025"
    draw.text((48, 28), "DRAKON K-31 · что изменилось", fill=ink, font=font(38, True))
    draw.text((50, 83), "Исправлены стыки, крылья собраны мембранами, добавлены чешуя и полые кристаллы", fill=muted, font=font(22))
    cards = (
        (50, 150, 760, 455, "1 · Полые кристаллы",
         ["Тонкая шестигранная оболочка: 0,45 / 0,50 / 0,60 мм",
          "Внутри — связный кристаллический каркас, не сплошная заливка",
          "Каркас соединён со стенками: отдельных плавающих деталей нет",
          "Углы граней наконечников: 10° / 20° / 30°"]),
        (840, 150, 1550, 455, "2 · Геометрическая чешуя",
         ["Нахлёстывающиеся объёмные чешуйки на спине, боках и голове",
          "Живот остаётся гладким, чтобы не портить силуэт",
          "Рельеф около 0,15–0,25 мм, это не картинка-текстура",
          "Для 0.2 сопла чешуя читается лучше; для 0.6 — мягче"]),
        (50, 495, 760, 805, "3 · Крылья без щелей",
         ["Три силовых ребра и панели 60° / 45° / 30°",
          "Панели соединены тонкими мембранами",
          "Корни глубоко заведены в тело",
          "Внешнее перо 30° остаётся стресс-тестом нависания"]),
        (840, 495, 1550, 805, "4 · Чистка посадки",
         ["Тело, голова, лапы и хвост сглажены как единый объём",
          "Лапы, рога и спинные шипы заглублены в тело",
          "Все элементы соединены с моделью или постаментом",
          "Итог: одна замкнутая компонента, без вырожденных граней"]),
    )
    for x0, y0, x1, y1, title, lines in cards:
        draw.rounded_rectangle((x0, y0, x1, y1), radius=22, fill="white", outline="#d5dfdc", width=2)
        draw.text((x0 + 28, y0 + 24), title, fill=ink, font=font(28, True))
        yy = y0 + 82
        for line in lines:
            draw.ellipse((x0 + 31, yy + 8, x0 + 41, yy + 18), fill=teal)
            draw.text((x0 + 56, yy), line, fill=muted, font=font(20))
            yy += 51
    draw.rounded_rectangle((50, 845, 1550, 1005), radius=22, fill="#e4f1f1", outline="#b8d5d7", width=2)
    draw.text((80, 870), "Как получить полупрозрачный эффект", fill=ink, font=font(28, True))
    draw.text((80, 922), "Лучше всего: натуральный/прозрачный PLA или PETG, 0.4 HF или 0.2, слой 0.10–0.16 мм.", fill=ink, font=font(21))
    draw.text((80, 958), "Кристаллы уже имеют внутренний каркас: дополнительное заполнение в слайсере не нужно. 0.6 даст более грубый эффект.", fill=muted, font=font(20))
    canvas.save(path, quality=94)


def main():
    model_dir = Path(__file__).resolve().parents[1] / "examples" / "calibration_dragon"
    mesh = trimesh.load_mesh(model_dir / "drakon_k31.stl")
    temporary = []
    for elev, azim, title, filename in (
        (20, -55, "Общий вид", "_k31_hero.png"),
        (18, 125, "Кристаллы и задняя сторона", "_k31_rear.png"),
        (62, -65, "Вид сверху", "_k31_top.png"),
    ):
        path = model_dir / filename
        render_view(mesh, path, elev, azim, title)
        temporary.append(path)
    compose_k31(temporary, model_dir / "drakon_k31_preview.png")
    for path in temporary:
        path.unlink()
    crystal_section(mesh, model_dir / "drakon_k31_crystal_section.png")
    test_map(model_dir / "drakon_k31_test_map.png")
    print(f"Wrote {model_dir / 'drakon_k31_preview.png'}")
    print(f"Wrote {model_dir / 'drakon_k31_crystal_section.png'}")
    print(f"Wrote {model_dir / 'drakon_k31_test_map.png'}")


if __name__ == "__main__":
    main()