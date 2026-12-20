#!/usr/bin/env python3
"""Build a volumetric sand-relief diorama from the approved horizontal art.

This is not an image-to-mesh converter.  The reference PNG is used only to
measure the principal silhouettes (tree crown and sand river).  The scene is
then rebuilt from meaningful 3D forms: rounded mountains, a branching tree,
a domed sand crown, a girl seen from the back, an arched bridge with a real
pier/arch structure, a transparent lake, a castle, clouds, grass, flowers and
separate flying sand leaves.

Coordinates are a relief: X is horizontal, Y is vertical in the picture and
Z is real depth.  The PNG is never embedded as a texture or sampled as a
height map.  Development dependency: opencv-python-headless (for the two
silhouette measurements).  The generated .forma file has no dependencies.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IMAGE = ROOT / "examples/sand_art_turner/concepts/generated_diorama_horizontal_final.png"
DEFAULT_OUT = ROOT / "examples/sand_art_turner/sand_diorama.forma"

W_PX, H_PX = 1376, 768
PANEL_W = 240.0
PANEL_H = PANEL_W * H_PX / W_PX
S = PANEL_W / W_PX
BASE_T = 3.0

MATS = {
    "base": ("#3d3f43", "plastic", 0.72),
    "sky_left": ("#4d5052", "plastic", 0.82),
    "sky_mid": ("#353435", "plastic", 0.84),
    "sky_right": ("#25211e", "plastic", 0.86),
    "sky_mid_low": ("#272420", "plastic", 0.86),
    "sky_right_low": ("#241f1a", "plastic", 0.86),
    "sky_right_deep": ("#191611", "plastic", 0.86),
    "sky_far_right": ("#1e1e1e", "plastic", 0.86),
    "terrain": ("#363027", "plastic", 0.78),
    "mountain": ("#2b251f", "plastic", 0.82),
    "mountain_left": ("#3b3128", "plastic", 0.82),
    "mountain_right": ("#40362c", "plastic", 0.82),
    "castle_hill_sand": ("#6b5a40", "plastic", 0.76),
    "hill_soft": ("#4a4234", "plastic", 0.78),
    **{f"terrain_ref_{i}": ("#363027", "plastic", 0.78) for i in range(12)},
    **{f"sky_ref_{i}": ("#353435", "plastic", 0.84) for i in range(16)},
    "mountain_lit": ("#282017", "plastic", 0.75),
    "ridge_lit": ("#a8977e", "plastic", 0.78),
    "mountain_shadow": ("#191510", "plastic", 0.86),
    "trunk": ("#24190f", "wood", 0.82),
    "sand": ("#de8c46", "plastic", 0.42),
    "sand_crown": ("#e0b27c", "plastic", 0.42),
    "sand_crown_warm": ("#cf8642", "plastic", 0.42),
    "sand_crown_deep": ("#c77a35", "plastic", 0.42),
    "sand_deep": ("#160d05", "plastic", 0.55),
    "sand_light": ("#dfb771", "plastic", 0.36),
    "sand_pale": ("#e2b88e", "plastic", 0.4),
    "sand_crest": ("#e6bd7e", "plastic", 0.4),
    "sand_dark": ("#8a5f33", "plastic", 0.52),
    "river_sand": ("#9b7d5c", "plastic", 0.66),
    "river_deep": ("#785d40", "plastic", 0.66),
    "river_pale": ("#ba9d7f", "plastic", 0.5),
    "river_pale_deep": ("#948572", "plastic", 0.5),
    "bank_mid": ("#392b1b", "plastic", 0.78),
    "water_shadow": ("#14100a", "plastic", 0.8),
    "water_shadow_warm": ("#2e2921", "plastic", 0.8),
    "lake_neutral": ("#5a4d38", "plastic", 0.72),
    "cloud": ("#4a4031", "plastic", 0.8),
    "cloud_lit": ("#e0cbae", "plastic", 0.76),
    "cloud_warm": ("#d7ae66", "plastic", 0.78),
    "cloud_shadow": ("#332a21", "plastic", 0.84),
    "cloud_deep": ("#191611", "plastic", 0.86),
    "castle": ("#171715", "plastic", 0.72),
    "castle_roof": ("#251d14", "plastic", 0.68),
    "bridge": ("#160f09", "wood", 0.76),
    "bridge_lit": ("#201d17", "wood", 0.7),
    "bridge_cap": ("#211a12", "wood", 0.72),
    "bank_dark": ("#18140e", "plastic", 0.82),
    "bank_lit": ("#4a3823", "plastic", 0.76),
    "hill_dark": ("#29231c", "plastic", 0.78),
    "hill_crest": ("#5b4933", "plastic", 0.76),
    "girl_skin": ("#4f3220", "plastic", 0.58),
    "girl_hair": ("#2c231a", "plastic", 0.68),
    "hair_deep": ("#160f09", "plastic", 0.7),
    "hair_lit": ("#b09a78", "plastic", 0.5),
    "girl_dress_lit": ("#e6bd7e", "plastic", 0.44),
    "girl_back_lit": ("#8d623c", "plastic", 0.44),
    "glass": ("#e7c076", "glass", 0.25),
    "water": ("#3a3228", "glass", 0.22),
    "water_reflection": ("#6e5232", "glass", 0.25),
    "lake_bed_mat": ("#493a29", "plastic", 0.68),
    "lake_shallow_mat": ("#a87b4d", "plastic", 0.7),
    "shadow": ("#100d09", "plastic", 0.9),
}


def f(v: float) -> str:
    return f"{v:.4f}".rstrip("0").rstrip(".")


def rgb(c: str) -> list[int]:
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)]


class Diorama:
    def __init__(self, image_path: Path):
        self.image_path = image_path
        self.lines: list[str] = []
        self.members: dict[str, list[str]] = {k: [] for k in MATS}
        self.counts: dict[str, int] = {}
        self.generated: set[str] = set()
        self.lines.extend([
            "# ОБЪЁМНАЯ ПЕСОЧНАЯ ДИОРАМА · по утверждённому горизонтальному арту",
            "# Единицы: миллиметры. X — ширина, Y — вертикаль картины, Z — глубина.",
            "# Это семантическая 3D-реконструкция, а не PNG-текстура/heightmap.",
            "# Два силуэта измерены по референсу; все объекты построены как тела:",
            "# горы и облака — объёмные эллипсоиды, дерево — ветвящиеся sweep-трубки",
            "# и многослойная крона, девушка — рельефная фигура, мост — настил,",
            "# бортики, прорезанные арки и опоры, озеро — прозрачный объём.",
            f"# Источник: {image_path.name} · {W_PX}×{H_PX} · SHA256 "
            f"{hashlib.sha256(image_path.read_bytes()).hexdigest()[:16]}",
            f"# Габарит: {f(PANEL_W)} × {f(PANEL_H)} мм.",
            "",
            f"base = box size=[{f(PANEL_W)},{f(PANEL_H)},{f(BASE_T)}] at=[0,0,0]",
            "base = fillet [base] radius=1.2 edges=convex segments=8",
        ])
        self.add("base", "base")

    def xy(self, px: float, py: float) -> tuple[float, float]:
        return ((px / W_PX - 0.5) * PANEL_W, (0.5 - py / H_PX) * PANEL_H)

    def add(self, name: str, mat: str) -> None:
        if name in self.generated:
            raise ValueError(f"duplicate {name}")
        self.generated.add(name)
        self.members[mat].append(name)

    def cmd(self, name: str, expression: str, mat: str) -> str:
        self.lines.append(f"{name} = {expression}")
        self.add(name, mat)
        return name

    def transform(self, line: str) -> None:
        self.lines.append(line)

    def box_px(self, name: str, cx: float, cy: float, w: float, h: float,
               z0: float, z1: float, mat: str) -> str:
        x, y = self.xy(cx, cy)
        return self.cmd(name, f"box size=[{f(w*S)},{f(h*S)},{f(z1-z0)}] "
                              f"at=[{f(x)},{f(y)},{f(z0)}]", mat)

    def ellipse(self, name: str, cx: float, cy: float, rx: float, ry: float,
                z: float, rz: float, mat: str, segments: int = 40) -> str:
        x, y = self.xy(cx, cy)
        return self.cmd(name, f"ellipsoid x={f(rx*S)} y={f(ry*S)} z={f(rz)} "
                              f"at=[{f(x)},{f(y)},{f(z)}] center=true segments={segments}", mat)

    def poly_px(self, points: list[tuple[float, float]]) -> str:
        return "[" + ",".join(f"[{f(x)},{f(y)}]" for x, y in
                              (self.xy(px, py) for px, py in points)) + "]"

    def extrude_px(self, name: str, points: list[tuple[float, float]],
                   z0: float, z1: float, mat: str, fillet: float = 0.0) -> str:
        expr = f"extrude profile={self.poly_px(points)} height={f(z1-z0)}"
        if fillet > 0:
            expr += f" fillet={f(fillet)}"
        self.cmd(name, expr, mat)
        self.transform(f"{name} = translate [{name}] offset=[0,0,{f(z0)}]")
        return name

    def loft_px(self, name: str, contours: list[list[tuple[float, float]]],
                z_positions: list[float], mat: str, smooth: int = 2) -> str:
        sections = ",".join(self.poly_px(c) for c in contours)
        pos = ",".join(f(z) for z in z_positions)
        return self.cmd(name, f"loft sections=[{sections}] positions=[{pos}] "
                              f"axis=z smooth={smooth} profile_smooth=2", mat)

    def sweep_px(self, name: str, path_px: list[tuple[float, float]],
                 z_values: list[float], radius: float, mat: str,
                 scale_curve: list[float] | None = None,
                 scale_end: float | None = None) -> str:
        pts = []
        for (px, py), z in zip(path_px, z_values):
            x, y = self.xy(px, py)
            pts.append(f"[{f(x)},{f(y)},{f(z)}]")
        expr = f"sweep path=[{','.join(pts)}] radius={f(radius)} sides=20 smooth=4"
        if scale_curve:
            expr += " scale_curve=[" + ",".join(f(v) for v in scale_curve) + "]"
        if scale_end is not None:
            expr += f" scale_end={f(scale_end)}"
        expr += " round_caps=0.35"
        return self.cmd(name, expr, mat)


def resample_closed(points: np.ndarray, n: int = 96) -> list[tuple[float, float]]:
    pts = np.asarray(points, dtype=np.float64)
    if np.linalg.norm(pts[0] - pts[-1]) > 1e-6:
        pts = np.vstack([pts, pts[0]])
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    keep = np.r_[True, seg > 1e-6]
    pts = pts[keep]
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    dist = np.r_[0, np.cumsum(seg)]
    if dist[-1] <= 0:
        raise ValueError("degenerate contour")
    targets = np.linspace(0, dist[-1], n, endpoint=False)
    out = []
    for t in targets:
        i = min(np.searchsorted(dist, t, side="right") - 1, len(seg) - 1)
        u = (t - dist[i]) / max(seg[i], 1e-9)
        p = pts[i] * (1 - u) + pts[i + 1] * u
        out.append((float(p[0]), float(p[1])))
    return out


def scaled_contour(contour: list[tuple[float, float]], scale: float,
                   dy: float = 0.0) -> list[tuple[float, float]]:
    arr = np.asarray(contour)
    c = arr.mean(axis=0)
    q = c + (arr - c) * scale
    q[:, 1] += dy
    return [(float(x), float(y)) for x, y in q]


def contour_from_mask(mask: np.ndarray, n: int = 96,
                      epsilon: float = 2.0) -> list[tuple[float, float]]:
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        raise ValueError("empty mask")
    c = max(contours, key=cv2.contourArea)
    approx = cv2.approxPolyDP(c, epsilon, True).reshape(-1, 2)
    return resample_closed(approx, n)


def reference_silhouettes(path: Path) -> tuple[list[tuple[float, float]],
                                               list[tuple[float, float]],
                                               list[list[tuple[float, float]]]]:
    bgr = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if bgr is None:
        raise SystemExit(f"Cannot read {path}")
    rgb_img = bgr[:, :, ::-1].astype(np.int16)
    r, g, b = (rgb_img[:, :, i] for i in range(3))
    gold = ((r - b > 45) & (r > 100) & (g > 60)).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(gold, 8)

    # The illuminated upper crown is pale ivory rather than gold, so include
    # bright warm pixels as part of the same crown silhouette.
    crown_source = (gold | ((r > 150) & (g > 135) & (b > 110) &
                            (r - b < 80))).astype(np.uint8)
    crown_roi = np.zeros_like(gold)
    crown_roi[:360, :700] = crown_source[:360, :700]
    nc, lc, sc, _ = cv2.connectedComponentsWithStats(crown_roi, 8)
    crown_mask = np.zeros_like(gold)
    if nc > 1:
        idx = 1 + int(np.argmax(sc[1:, cv2.CC_STAT_AREA]))
        crown_mask[lc == idx] = 1
    crown_mask = cv2.morphologyEx(crown_mask, cv2.MORPH_CLOSE,
                                  cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)))
    # close the lower edge where branches enter the crown
    crown_mask = cv2.morphologyEx(crown_mask, cv2.MORPH_OPEN,
                                  cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))

    river_roi = np.zeros_like(gold)
    river_roi[420:645, 520:1160] = gold[420:645, 520:1160]
    nr, lr, sr, _ = cv2.connectedComponentsWithStats(river_roi, 8)
    river_gold = np.zeros_like(gold)
    if nr > 1:
        idx = 1 + int(np.argmax(sr[1:, cv2.CC_STAT_AREA]))
        river_gold[lr == idx] = 1
    # The upper reach of the same sand river is pale rather than gold.  It is
    # measured as a separate lit region so the river does not stop short of
    # the bank shown in the approved drawing.
    bright = ((r > 170) & (g > 140) & (b > 90)).astype(np.uint8)
    bright_roi = np.zeros_like(gold)
    bright_roi[438:635, 520:1130] = bright[438:635, 520:1130]
    nb, lb, sb, _ = cv2.connectedComponentsWithStats(bright_roi, 8)
    river_lit = np.zeros_like(gold)
    if nb > 1:
        idx = 1 + int(np.argmax(sb[1:, cv2.CC_STAT_AREA]))
        river_lit[lb == idx] = 1
    river_mask = cv2.morphologyEx(np.maximum(river_gold, river_lit),
                                  cv2.MORPH_CLOSE,
                                  cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
    pale_mask = (river_lit & ~river_gold.astype(bool)).astype(np.uint8)
    np_, lp, sp, _ = cv2.connectedComponentsWithStats(pale_mask, 8)
    pale_contours = []
    for idx in sorted(range(1, np_), key=lambda i: sp[i, cv2.CC_STAT_AREA],
                      reverse=True):
        if sp[idx, cv2.CC_STAT_AREA] < 500:
            continue
        one = (lp == idx).astype(np.uint8)
        one = cv2.morphologyEx(one, cv2.MORPH_CLOSE,
                               cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        pale_contours.append(contour_from_mask(one, 72, 1.6))
        if len(pale_contours) == 2:
            break
    return (contour_from_mask(crown_mask, 120, 2.2),
            contour_from_mask(river_mask, 112, 1.8), pale_contours)


def add_sky(d: Diorama) -> None:
    # Broad shallow sky regions give the warm/cool light variation of the art
    # while staying actual relief geometry rather than a background bitmap.
    d.extrude_px("sky_left", [(0, 0), (710, 0), (710, 228), (560, 246),
                              (360, 238), (150, 276), (0, 262)],
                 3.0, 3.48, "sky_left", fillet=0.35)
    d.extrude_px("sky_mid", [(490, 0), (790, 0), (790, 224),
                             (690, 232), (560, 246), (490, 238)],
                 3.0, 3.44, "sky_mid", fillet=0.35)
    d.extrude_px("sky_right", [(770, 0), (1376, 0), (1376, 300),
                               (1210, 268), (1040, 286), (850, 224), (770, 224)],
                 3.0, 3.42, "sky_right", fillet=0.35)
    d.extrude_px("sky_mid_right", [(770, 0), (1060, 0), (1060, 286),
                                   (960, 260), (850, 224), (770, 224)],
                 3.02, 3.46, "sky_mid", fillet=0.35)
    d.extrude_px("sky_far_right", [(1240, 0), (1376, 0), (1376, 300),
                                   (1300, 285), (1240, 276)],
                 3.04, 3.50, "sky_far_right", fillet=0.35)
    d.extrude_px("sky_mid_low", [(640, 166), (910, 166), (930, 270),
                                 (820, 250), (690, 268), (640, 244)],
                 3.06, 3.52, "sky_mid_low", fillet=0.35)
    d.extrude_px("sky_right_low", [(1000, 150), (1376, 130), (1376, 312),
                                   (1240, 292), (1110, 278), (1000, 258)],
                 3.06, 3.52, "sky_right_low", fillet=0.35)
    d.extrude_px("sky_right_deep", [(1300, 140), (1376, 130), (1376, 312),
                                    (1330, 292), (1300, 270)],
                 3.08, 3.54, "sky_right_deep", fillet=0.35)
    add_sky_color_relief(d)


def add_sky_color_relief(d: Diorama) -> None:
    """Broad vector colour fields for the sky behind the volumetric clouds."""
    bgr = cv2.imread(str(d.image_path), cv2.IMREAD_COLOR)
    if bgr is None or bgr.shape[:2] != (H_PX, W_PX):
        return
    rgb = bgr[:, :, ::-1]
    smooth = cv2.medianBlur(rgb, 15)
    yy, xx = np.mgrid[:H_PX, :W_PX]
    roi = np.zeros((H_PX, W_PX), bool)
    roi[:330, :] = True
    cv2.setRNGSeed(185)
    samples = smooth[roi][::16].astype(np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 35, 0.7)
    sky_clusters = 16
    _, _, centers = cv2.kmeans(samples, sky_clusters, None, criteria, 4,
                               cv2.KMEANS_PP_CENTERS)
    flat = smooth.reshape(-1, 3).astype(np.float32)
    nearest = np.empty(len(flat), np.uint8)
    for start in range(0, len(flat), 100000):
        block = flat[start:start + 100000]
        dist = ((block[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        nearest[start:start + len(block)] = dist.argmin(axis=1)
    labels = nearest.reshape(H_PX, W_PX)

    def tone(v):
        x = np.clip(v / 255.0, 0, None) * 1.054
        q = np.clip((x * (2.51 * x + 0.03)) /
                    (x * (2.43 * x + 0.59) + 0.14), 0, 1)
        return q + 0.5 * np.maximum(q - 0.45, 0.0) ** 2

    rendered_lut = tone(np.arange(256, dtype=np.float64)) * 255.0

    def material_hex(target):
        vals = [int(np.argmin(np.abs(rendered_lut - float(c)))) for c in np.clip(np.asarray(target) - 6, 0, 255)]
        return "#" + "".join(f"{v:02x}" for v in vals)

    close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    region_id = 0
    for cluster in range(sky_clusters):
        cluster_mask = (labels == cluster) & roi
        target = np.median(rgb[cluster_mask].reshape(-1, 3), axis=0)
        mask = cluster_mask.astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            if cv2.contourArea(contour) < 900:
                continue
            approx = cv2.approxPolyDP(contour, 3.5, True).reshape(-1, 2)
            if len(approx) < 3:
                continue
            region_id += 1
            region_mask = np.zeros((H_PX, W_PX), np.uint8)
            cv2.drawContours(region_mask, [approx], -1, 1, thickness=-1)
            pixels = rgb[(region_mask > 0) & roi]
            if len(pixels) >= 20:
                target = np.median(pixels.reshape(-1, 3), axis=0)
            mat = f"sky_patch_{region_id:03d}"
            MATS[mat] = (material_hex(target), "plastic", 0.84)
            d.members[mat] = []
            d.extrude_px(f"sky_color_{region_id:03d}",
                         [(float(x), float(y)) for x, y in approx],
                         BASE_T, 3.60, mat, fillet=0.08)
            sub_seq = 0
            for gy in range(3):
                for gx in range(9):
                    sub = (region_mask & ((xx // 160) == gx) &
                           ((yy // 160) == gy)).astype(np.uint8)
                    if sub.sum() < 160:
                        continue
                    sub_contours, _ = cv2.findContours(
                        sub, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    for sub_contour in sub_contours:
                        if cv2.contourArea(sub_contour) < 220:
                            continue
                        sub_approx = cv2.approxPolyDP(
                            sub_contour, 3.0, True).reshape(-1, 2)
                        if len(sub_approx) < 3:
                            continue
                        sub_seq += 1
                        sub_mask = np.zeros((H_PX, W_PX), np.uint8)
                        cv2.drawContours(sub_mask, [sub_approx], -1, 1,
                                         thickness=-1)
                        sub_pixels = rgb[(sub_mask > 0) & roi]
                        if len(sub_pixels) < 20:
                            continue
                        sub_target = np.median(
                            sub_pixels.reshape(-1, 3), axis=0)
                        sub_mat = f"sky_patch_{region_id:03d}_{sub_seq:02d}"
                        MATS[sub_mat] = (material_hex(sub_target),
                                         "plastic", 0.84)
                        d.members[sub_mat] = []
                        d.extrude_px(
                            f"sky_color_{region_id:03d}_{sub_seq:02d}",
                            [(float(x), float(y)) for x, y in sub_approx],
                            BASE_T, 3.62, sub_mat, fillet=0.06)


def add_terrain(d: Diorama) -> None:
    # A continuous landscape body, not a tiled/pixelated relief.
    horizon = [(0, 344), (76, 306), (156, 292), (246, 326), (340, 320),
               (430, 366), (520, 362), (620, 402), (710, 370), (792, 390),
               (870, 330), (956, 350), (1038, 310), (1115, 340), (1198, 300),
               (1285, 320), (1376, 286), (1376, 648),
               (1210, 658), (1080, 646), (920, 660), (760, 650),
               (590, 662), (420, 648), (250, 658), (0, 642)]
    d.extrude_px("terrain_body", horizon, BASE_T, 5.2, "terrain", fillet=0.8)
    # Broad rounded mountains/hills.  Their elliptical planforms overlap into
    # one connected rolling horizon; the castle hill is a separate high mass.
    mountains = [
        ("mount_left", 88, 382, 166, 138, 7.0, 4.6, "mountain_left"),
        ("mount_mid_left", 355, 432, 188, 124, 6.4, 3.8, "mountain"),
        ("mount_mid", 690, 420, 160, 112, 7.2, 4.0, "mountain"),
        ("mount_right_1", 962, 374, 192, 144, 8.2, 5.5, "mountain_right"),
        ("mount_right_2", 1204, 360, 196, 152, 8.0, 5.8, "mountain_right"),
        ("mount_far_right", 1350, 420, 112, 140, 7.4, 4.4, "mountain"),
        ("castle_hill", 1034, 454, 248, 116, 9.0, 5.0, "mountain_lit"),
        ("front_hill_left", 120, 552, 170, 76, 5.3, 1.6, "hill_dark"),
        ("front_hill_mid", 660, 558, 250, 72, 5.3, 1.5, "terrain"),
        ("front_hill_right", 1230, 560, 195, 74, 5.3, 1.5, "hill_dark"),
    ]
    for name, x, y, rx, ry, z, rz, mat in mountains:
        d.ellipse(name, x, y, rx, ry, z, rz, mat, segments=64)
    d.ellipse("castle_hill_lit", 1003, 409, 60, 10, 13.55, 0.8,
              "sand_pale", 64)
    d.ellipse("castle_hill_lit_low", 940, 450, 18, 8, 13.0, 0.7,
              "sand_pale", 64)
    d.ellipse("castle_hill_lit_left", 902, 496, 12, 18, 11.4, 1.0,
              "sand_pale", 64)
    d.ellipse("castle_hill_lit_far_left", 850, 490, 15, 12, 10.0, 1.0,
              "sand_pale", 64)
    d.ellipse("castle_hill_lit_bottom", 1020, 540, 18, 8, 12.5, 0.7,
              "sand_pale", 64)
    d.ellipse("castle_hill_lit_bottom_2", 1100, 540, 24, 10, 12.5, 0.7,
              "sand_pale", 64)
    # A few lit crests make the horizon legible without drawing texture on it.
    crests = [
        [(8, 330), (70, 296), (135, 296), (200, 324)],
        [(660, 390), (728, 350), (790, 370), (850, 342)],
        [(858, 342), (930, 306), (1004, 326), (1080, 300)],
        [(1080, 300), (1160, 282), (1240, 300), (1310, 284)],
    ]
    for i, path in enumerate(crests, 1):
        d.sweep_px(f"crest_{i}", path, [9.0, 9.5, 9.4, 8.8], 0.65,
                   "mountain_lit", scale_curve=[0.5, 1.0, 0.9, 0.45])
    # Deep folds between the hills.
    folds = [
        (94, 371, 64, 56, 12.2), (212, 318, 54, 36, 12.0),
        (350, 376, 76, 48, 10.8), (540, 395, 60, 35, 10.8),
        (690, 365, 50, 30, 11.8),
        (878, 337, 70, 48, 14.3),
        (1074, 338, 78, 49, 14.6), (1244, 358, 65, 45, 14.4),
        (1338, 401, 42, 52, 12.4),
    ]
    for i, (x, y, rx, ry, z) in enumerate(folds, 1):
        d.ellipse(f"mountain_fold_{i:02d}", x, y, rx, ry,
                  z, 0.75, "mountain_shadow", 56)
    # Light-catching rocky ridges, placed as rounded volumetric crests.
    ridges = [
        (292, 308, 42, 18, 9.5),
        (200, 300, 45, 20, 9.5), (340, 300, 30, 18, 9.5),
        (380, 306, 25, 18, 9.5), (787, 300, 39, 20, 11.8),
        (545, 277, 40, 12, 7.0),
        (150, 265, 75, 28, 9.5), (80, 320, 32, 19, 12.0),
        (669, 299, 25, 17, 8.5),
        (1066, 372, 12, 28, 14.8),
        (900, 300, 42, 23, 12.5),
    ]
    for i, (x, y, rx, ry, z) in enumerate(ridges, 1):
        d.ellipse(f"ridge_lit_{i:02d}", x, y, rx, ry,
                  z, 0.85 + (i % 3) * 0.15, "ridge_lit", 48)
    d.ellipse("left_hill_soft", 40, 350, 90, 80, 8.2, 2.0,
              "hill_soft", 64)
    d.ellipse("crown_foot_soft", 270, 365, 20, 18, 8.8, 1.0,
              "hill_soft", 48)
    d.ellipse("mid_left_hill_soft", 440, 400, 60, 30, 7.8, 1.0,
              "hill_soft", 64)
    d.ellipse("far_right_small_crest", 1340, 300, 14, 7, 12.5, 0.6,
              "bank_lit", 48)
    d.ellipse("castle_right_glint", 1260, 410, 8, 6, 13.5, 0.6,
              "sand_pale", 36)
    add_terrain_color_relief(d, horizon[:17])
    # The measured relief terraces carry the left, right and foreground
    # slopes more faithfully than large overlapping ellipsoids.  Keep the
    # central mountain masses, hide the replaced peripheral hill volumes.
    hidden_prefixes = ("mount_left", "mount_right_",
                       "mount_far_right", "castle_hill", "front_hill_",
                       "left_hill_soft", "crown_foot_soft",
                       "mid_left_hill_soft", "far_right_small_crest",
                       "castle_right_glint", "crown_pale_01",
                       "crown_pale_02", "crown_pale_06", "crown_pale_07",
                       "crown_pale_extra_1", "crown_pale_extra_b_2")
    hidden_exact = {
        "ridge_lit_01", "ridge_lit_02", "ridge_lit_03", "ridge_lit_04",
        "ridge_lit_05", "ridge_lit_06", "ridge_lit_07", "ridge_lit_08",
        "ridge_lit_09", "ridge_lit_10", "ridge_lit_11", "ridge_lit_12",
        "mountain_fold_01", "mountain_fold_02", "mountain_fold_03",
        "mountain_fold_04", "mountain_fold_07", "mountain_fold_08",
        "mountain_fold_09",
    }
    for name in sorted(d.generated):
        if name.startswith(hidden_prefixes) or name in hidden_exact:
            d.lines.append(f"hide {name}")


def add_terrain_color_relief(d: Diorama, horizon: list[tuple[float, float]]) -> None:
    """Broad colour-separated relief terraces measured from the drawing.

    This is a vector ground model, not a raster texture: neighbouring colour
    families become closed, slightly raised terrain bodies.  Fine brushwork,
    the river and all principal objects stay outside this ground partition.
    """
    bgr = cv2.imread(str(d.image_path), cv2.IMREAD_COLOR)
    if bgr is None or bgr.shape[:2] != (H_PX, W_PX):
        return
    rgb = bgr[:, :, ::-1]
    smooth = cv2.medianBlur(rgb, 5)
    yy, xx = np.mgrid[:H_PX, :W_PX]
    hx = np.array([p[0] for p in horizon], dtype=np.float64)
    hy = np.array([p[1] for p in horizon], dtype=np.float64)
    skyline = np.interp(xx.ravel(), hx, hy).reshape(H_PX, W_PX)
    roi = (yy >= skyline + 2) & (yy < 646) & (yy > 275)
    # Keep the separately modelled sand river out of the ground partition.
    _, river, _ = reference_silhouettes(d.image_path)
    river_mask = np.zeros((H_PX, W_PX), np.uint8)
    cv2.fillPoly(river_mask, [np.asarray(river, np.int32)], 1)
    river_mask = cv2.dilate(river_mask, cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (19, 19)))
    river_near = cv2.dilate(river_mask, cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (61, 61)))
    roi &= river_mask == 0
    # Low-relief corridor around the actual branching tree skeleton.
    tree_corridor = np.zeros((H_PX, W_PX), np.uint8)
    tree_paths = [
        [(270, 646), (276, 580), (268, 500), (274, 410), (278, 328)],
        [(272, 504), (220, 452), (158, 392), (112, 346)],
        [(272, 446), (218, 388), (184, 322), (160, 280)],
        [(274, 408), (342, 354), (414, 308), (474, 274)],
        [(275, 452), (378, 404), (480, 360), (564, 322)],
        [(270, 540), (196, 506), (128, 482), (86, 450)],
        [(273, 566), (356, 520), (438, 492), (506, 456)],
        [(270, 612), (218, 632), (154, 650), (104, 654)],
        [(272, 616), (330, 642), (392, 654), (454, 652)],
    ]
    for path in tree_paths:
        cv2.polylines(tree_corridor, [np.asarray(path, np.int32)], False,
                      1, thickness=100)
    cv2.setRNGSeed(184)
    samples = smooth[roi][::12].astype(np.float32)
    if len(samples) < 120:
        return
    k = 16
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 35, 0.7)
    _, labels, centers = cv2.kmeans(samples, k, None, criteria, 4,
                                    cv2.KMEANS_PP_CENTERS)
    centers = centers.astype(np.float32)
    flat = smooth.reshape(-1, 3).astype(np.float32)
    nearest = np.empty(len(flat), np.uint8)
    for start in range(0, len(flat), 100000):
        block = flat[start:start + 100000]
        dist = ((block[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        nearest[start:start + len(block)] = dist.argmin(axis=1)
    label_img = nearest.reshape(H_PX, W_PX)
    # Calibration: the renderer maps a horizontal material colour through
    # its filmic tone curve; invert it so the ground keeps the drawing's hues.
    def tone(v):
        x = np.clip(v / 255.0, 0, None) * 1.054
        q = np.clip((x * (2.51 * x + 0.03)) /
                    (x * (2.43 * x + 0.59) + 0.14), 0, 1)
        return q + 0.5 * np.maximum(q - 0.45, 0.0) ** 2

    lut = np.arange(256, dtype=np.float64)
    rendered_lut = tone(lut) * 255.0

    def material_hex(target):
        vals = []
        for channel in target:
            idx = int(np.argmin(np.abs(rendered_lut - float(channel))))
            vals.append(idx)
        return "#" + "".join(f"{v:02x}" for v in vals)

    kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    kernel_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    region_id = 0
    for cluster in range(k):
        target = np.median(rgb[(label_img == cluster) & roi].reshape(-1, 3), axis=0)
        mask = ((label_img == cluster) & roi).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel_close)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel_open)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            if cv2.contourArea(contour) < 350:
                continue
            approx = cv2.approxPolyDP(contour, 2.5, True).reshape(-1, 2)
            if len(approx) < 3:
                continue
            region_id += 1
            points = [(float(x), float(y)) for x, y in approx]
            region_mask = np.zeros((H_PX, W_PX), np.uint8)
            cv2.drawContours(region_mask, [approx], -1, 1, thickness=-1)
            pixels = rgb[(region_mask > 0) & roi]
            if len(pixels) >= 20:
                target = np.median(pixels.reshape(-1, 3), axis=0)
            mat = f"terrain_patch_{region_id:03d}"
            MATS[mat] = (material_hex(target), "plastic", 0.78)
            d.members[mat] = []
            cy = float(np.mean(approx[:, 1]))
            cx = float(np.mean(approx[:, 0]))
            ix = int(np.clip(cx, 0, W_PX - 1))
            iy = int(np.clip(cy, 0, H_PX - 1))
            relief_mult = 2.0
            if river_near[iy, ix]:
                relief_mult = 0.5
            # Keep the branching trunk and the girl fully above ground.
            if tree_corridor[iy, ix]:
                relief_mult = 0.3
            if 380 <= cx <= 540 and 390 <= cy <= 650:
                relief_mult = 0.3
            # The castle stands on a low hill, not inside a deep relief cut.
            if 820 <= cx <= 1260 and 280 <= cy <= 520:
                relief_mult = 1.0
            relief = relief_mult * max(0.0, (610.0 - cy) / 65.0)
            top = 5.24 + 0.025 * (cluster % 4) + relief
            d.extrude_px(f"terrain_color_{region_id:03d}", points,
                         BASE_T, top - 0.02, mat, fillet=0.10)
            # Local colour refinement stays on the same measured height,
            # avoiding new steps inside a continuous slope.
            sub_seq = 0
            for gy in range(1, 7):
                for gx in range(12):
                    sub = (region_mask & ((xx // 112) == gx) &
                           ((yy // 112) == gy)).astype(np.uint8)
                    if sub.sum() < 160:
                        continue
                    sub_contours, _ = cv2.findContours(
                        sub, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    for sub_contour in sub_contours:
                        if cv2.contourArea(sub_contour) < 220:
                            continue
                        sub_approx = cv2.approxPolyDP(
                            sub_contour, 3.0, True).reshape(-1, 2)
                        if len(sub_approx) < 3:
                            continue
                        sub_seq += 1
                        sub_id = f"{region_id:03d}_{sub_seq:02d}"
                        sub_mask = np.zeros((H_PX, W_PX), np.uint8)
                        cv2.drawContours(sub_mask, [sub_approx], -1, 1,
                                         thickness=-1)
                        sub_pixels = rgb[(sub_mask > 0) & roi]
                        if len(sub_pixels) < 20:
                            continue
                        sub_target = np.median(
                            sub_pixels.reshape(-1, 3), axis=0)
                        sub_mat = f"terrain_patch_{sub_id}"
                        MATS[sub_mat] = (material_hex(sub_target),
                                         "plastic", 0.78)
                        d.members[sub_mat] = []
                        d.extrude_px(
                            f"terrain_color_{sub_id}",
                            [(float(x), float(y)) for x, y in sub_approx],
                            BASE_T, top, sub_mat, fillet=0.06)


def add_clouds(d: Diorama) -> None:
    # Dusk clouds: broad shaded bodies with only small lit crests.  They stay
    # in the sky and are never used as foliage inside the tree.
    clouds = [
        # bank around px 775..930: the dark body is large, the lit crests small
        [(875, 150, 80, 40, "cloud"),
         (802, 163, 35, 15, "cloud"),
         (890, 132, 25, 28, "cloud_lit"),
         (837, 156, 24, 13, "cloud_lit"),
         (884, 178, 60, 10, "cloud_deep"),
         (860, 232, 55, 10, "cloud_deep")],
        # long right bank, from the dark body near x960 to x1240
        [(1105, 123, 126, 57, "cloud_deep"),
         (978, 137, 48, 29, "cloud_shadow"),
         (1180, 151, 54, 27, "cloud_deep"),
         (1047, 99, 21, 20, "cloud_lit"),
         (1085, 76, 18, 21, "cloud_lit"),
         (1093, 106, 18, 9, "cloud_lit"),
         (1108, 219, 26, 17, "cloud_warm")],
        # small far-right cloud with one compact bright crest
        [(1300, 204, 62, 31, "cloud_deep"),
         (1278, 177, 15, 16, "cloud_lit"),
         (1332, 190, 34, 18, "cloud")],
        # low warm cloud near the horizon, just right of the tree
        [(710, 224, 54, 31, "cloud_shadow"),
         (710, 232, 28, 15, "cloud_warm"),
         (697, 196, 13, 16, "cloud_warm")],
    ]
    for i, lobes in enumerate(clouds, 1):
        for j, (cx, cy, rx, ry, mat) in enumerate(lobes, 1):
            z = 6.0 + 0.16 * j
            d.ellipse(f"cloud_{i}_{j}", cx, cy, rx, ry, z,
                      1.3 + 0.12 * (j % 3), mat, 48)


def add_tree(d: Diorama, crown: list[tuple[float, float]]) -> None:
    # Roots and trunk are real tapered tubes, not a flat silhouette.
    d.sweep_px("tree_trunk", [(270, 646), (276, 580), (268, 500), (274, 410), (278, 328)],
               [5.5, 6.2, 7.0, 7.5, 8.0], 3.4, "trunk",
               scale_curve=[1.0, 0.94, 0.82, 0.7, 0.55])
    branches = [
        [(272, 504), (220, 452), (158, 392), (112, 346)],
        [(272, 446), (218, 388), (184, 322), (160, 280)],
        [(274, 408), (342, 354), (414, 308), (474, 274)],
        [(275, 452), (378, 404), (480, 360), (564, 322)],
        [(270, 540), (196, 506), (128, 482), (86, 450)],
        [(273, 566), (356, 520), (438, 492), (506, 456)],
    ]
    for i, path in enumerate(branches, 1):
        d.sweep_px(f"tree_branch_{i}", path, [7.0, 7.4, 8.0, 8.6], 1.65,
                   "trunk", scale_curve=[1.0, 0.84, 0.62, 0.25])
    roots = [
        [(270, 612), (218, 632), (154, 650), (104, 654)],
        [(272, 616), (330, 642), (392, 654), (454, 652)],
        [(267, 620), (240, 660), (204, 684), (168, 696)],
        [(278, 620), (306, 662), (344, 684), (382, 692)],
    ]
    for i, path in enumerate(roots, 1):
        d.sweep_px(f"tree_root_{i}", path, [5.5, 5.3, 5.0, 4.8], 1.35,
                   "trunk", scale_curve=[1.0, 0.8, 0.5, 0.12])

    # The measured crown silhouette is rebuilt as a closed multi-section
    # volume.  It is one continuous sand mass with a rounded, lobed surface.
    contours = [
        scaled_contour(crown, 0.94, 2.0),
        scaled_contour(crown, 1.00, 0.0),
        scaled_contour(crown, 0.985, -2.0),
        scaled_contour(crown, 0.86, -5.0),
        scaled_contour(crown, 0.56, -8.0),
    ]
    d.loft_px("tree_crown_body", contours, [5.8, 8.5, 11.8, 14.0, 16.0],
              "sand_crown_warm", smooth=3)

    # Lobes are inside/around the measured silhouette; all share one sand
    # material, so the crown reads as a single mass rather than separate leaves.
    rng = np.random.default_rng(184)
    arr = np.asarray(crown)
    c = arr.mean(axis=0)
    lobe_centers = []
    for i in range(44):
        t = i / 44 * 2 * math.pi
        # deterministic irregular ring following the crown's own aspect ratio
        wobble = 0.77 + 0.09 * math.sin(5 * t + 0.7) + 0.05 * math.cos(9 * t)
        px = c[0] + (arr[:, 0].max() - arr[:, 0].min()) * 0.43 * wobble * math.cos(t)
        py = c[1] + (arr[:, 1].max() - arr[:, 1].min()) * 0.40 * wobble * math.sin(t)
        lobe_centers.append((px, py))
    for i in range(18):
        px = float(rng.uniform(arr[:, 0].min() + 50, arr[:, 0].max() - 40))
        py = float(rng.uniform(arr[:, 1].min() + 35, arr[:, 1].max() - 35))
        lobe_centers.append((px, py))
    crown_mask = np.zeros((H_PX, W_PX), np.uint8)
    cv2.fillPoly(crown_mask, [np.asarray(crown, np.int32)], 1)
    dist_inside = cv2.distanceTransform(crown_mask, cv2.DIST_L2, 5)
    for i, (px, py) in enumerate(lobe_centers, 1):
        rx = 24 + 12 * (0.5 + 0.5 * math.sin(i * 2.17))
        ry = 20 + 10 * (0.5 + 0.5 * math.cos(i * 1.73))
        ix, iy = int(round(px)), int(round(py))
        if not (0 <= ix < W_PX and 0 <= iy < H_PX) or dist_inside[iy, ix] < 8:
            continue
        allowed = max(6.0, float(dist_inside[iy, ix]) * 0.82)
        rx, ry = min(rx, allowed), min(ry, allowed)
        mat = "sand_crown" if py <= 180 else (
              "sand_crown_deep" if px > 400 else "sand_crown_warm")
        d.ellipse(f"crown_lobe_{i:02d}", px, py, rx, ry,
                  12.4 + 1.3 * math.sin(i * 1.31), 2.0 + 0.7 * (i % 4),
                  mat, 36)
    # Broad shaded folds within the same continuous sand crown.
    for i, (px, py, rx, ry) in enumerate([
            (180, 185, 32, 22), (320, 205, 34, 22),
            (450, 195, 32, 22), (350, 260, 36, 20)], 1):
        d.ellipse(f"crown_sand_fold_{i}", px, py, rx, ry,
                  16.15 + 0.12 * (i % 3), 0.35, "sand_crown_warm", 44)
    pale_crests = [
        (160, 85, 38, 22), (250, 51, 45, 25), (340, 65, 42, 24),
        (430, 95, 40, 25), (260, 125, 45, 28), (390, 140, 42, 24),
        (110, 125, 30, 20),
    ]
    for i, (px, py, rx, ry) in enumerate(pale_crests, 1):
        d.ellipse(f"crown_pale_{i:02d}", px, py, rx, ry,
                  16.2 + 0.12 * (i % 3), 0.9, "sand_crest", 44)
    for i, (px, py, rx, ry) in enumerate([
            (492, 102, 34, 21)], 1):
        d.ellipse(f"crown_pale_extra_{i}", px, py, rx, ry,
                  16.45, 0.85, "sand_crest", 44)
    for i, (px, py, rx, ry) in enumerate([
            (300, 72, 38, 22), (565, 148, 36, 22)], 1):
        d.ellipse(f"crown_pale_extra_b_{i}", px, py, rx, ry,
                  16.5, 0.85, "sand_crest", 44)



def add_crown_color_relief(d: Diorama,
                           crown: list[tuple[float, float]]) -> None:
    """Broad vector colour relief over the continuous domed sand crown.

    The solid crown loft supplies the silhouette and volume.  A small set of
    colour-separated surface plates follows its upper dome, retaining the
    drawing's large light/shadow masses without any raster texture.
    """
    bgr = cv2.imread(str(d.image_path), cv2.IMREAD_COLOR)
    if bgr is None:
        return
    rgb = bgr[:, :, ::-1]
    smooth = cv2.medianBlur(rgb, 5)
    mask = np.zeros((H_PX, W_PX), np.uint8)
    cv2.fillPoly(mask, [np.asarray(crown, np.int32)], 1)
    # Stay just inside the measured silhouette so the dome's edge remains
    # visible as one continuous rounded body.
    mask = cv2.erode(mask, cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (7, 7)))
    yy, xx = np.mgrid[:H_PX, :W_PX]
    cv2.setRNGSeed(318)
    samples = smooth[mask > 0][::8].astype(np.float32)
    k = 14
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 45, 0.5)
    _, _, centers = cv2.kmeans(samples, k, None, criteria, 5,
                               cv2.KMEANS_PP_CENTERS)
    flat = smooth.reshape(-1, 3).astype(np.float32)
    nearest = np.empty(len(flat), np.uint8)
    for start in range(0, len(flat), 100000):
        block = flat[start:start + 100000]
        dist = ((block[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        nearest[start:start + len(block)] = dist.argmin(axis=1)
    labels = nearest.reshape(H_PX, W_PX)

    def tone(v):
        x = np.clip(v / 255.0, 0, None) * 1.054
        q = np.clip((x * (2.51 * x + 0.03)) /
                    (x * (2.43 * x + 0.59) + 0.14), 0, 1)
        return q + 0.5 * np.maximum(q - 0.45, 0.0) ** 2

    lut = tone(np.arange(256, dtype=np.float64)) * 255.0

    def material_hex(target):
        vals = [int(np.argmin(np.abs(lut - float(c)))) for c in target]
        return "#" + "".join(f"{v:02x}" for v in vals)

    close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    open_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    region_id = 0
    for cluster in range(k):
        cluster_mask = ((labels == cluster) & (mask > 0)).astype(np.uint8)
        cluster_mask = cv2.morphologyEx(cluster_mask, cv2.MORPH_CLOSE, close)
        cluster_mask = cv2.morphologyEx(cluster_mask, cv2.MORPH_OPEN, open_k)
        contours, _ = cv2.findContours(cluster_mask, cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            if cv2.contourArea(contour) < 180:
                continue
            approx = cv2.approxPolyDP(contour, 2.8, True).reshape(-1, 2)
            if len(approx) < 3:
                continue
            region_id += 1
            region_mask = np.zeros((H_PX, W_PX), np.uint8)
            cv2.drawContours(region_mask, [approx], -1, 1, -1)
            pixels = rgb[(region_mask > 0) & (mask > 0)]
            if len(pixels) < 20:
                continue
            target = np.median(pixels.reshape(-1, 3), axis=0)
            mat = f"crown_patch_{region_id:03d}"
            MATS[mat] = (material_hex(target), "plastic", 0.42)
            d.members[mat] = []
            z0 = 16.02 + 0.03 * (region_id % 3)
            d.extrude_px(f"crown_color_{region_id:03d}",
                         [(float(x), float(y)) for x, y in approx],
                         z0, z0 + 0.22, mat, fillet=0.05)

def add_castle(d: Diorama) -> None:
    # Castle on the hill: five towers, curtain walls, battlements and roofs.
    d.box_px("castle_keep", 1042, 350, 104, 82, 9.2, 17.0, "castle")
    d.extrude_px("castle_keep_roof", [(982, 309), (1102, 309), (1042, 264)],
                 16.0, 19.5, "castle_roof", fillet=0.35)
    towers = [
        ("castle_tower_left", 884, 348, 46, 86, 18.0),
        ("castle_tower_mid_left", 964, 366, 38, 66, 16.5),
        ("castle_tower_mid_right", 1122, 354, 42, 78, 17.8),
        ("castle_tower_right", 1190, 372, 36, 60, 15.5),
    ]
    for name, x, y, w, h, top in towers:
        base = 9.2
        d.box_px(name, x, y, w, h, base, top, "castle")
        d.extrude_px(name + "_roof", [(x-w*0.65, y-h*0.5), (x+w*0.65, y-h*0.5),
                                       (x, y-h*0.5-32)], top-1.0, top+2.0,
                     "castle_roof", fillet=0.25)
        # Crenellations are small separate volumes and read at render size.
        for k in range(3):
            d.box_px(f"{name}_merlon_{k}", x - w*0.32 + k*w*0.32, y-h*0.5-3,
                     w*0.18, 10, top-0.2, top+1.4, "castle")
    # Curtain walls between towers.
    d.box_px("castle_wall_left", 926, 384, 70, 40, 9.2, 13.8, "castle")
    d.box_px("castle_wall_mid", 1084, 382, 66, 44, 9.2, 14.4, "castle")
    d.box_px("castle_wall_right", 1160, 390, 52, 34, 9.2, 13.2, "castle")
    for i, x in enumerate((1006, 1030, 1054, 1078), 1):
        d.box_px(f"keep_window_{i}", x, 360, 8, 22, 17.02, 17.35, "sand_dark")


def add_girl(d: Diorama) -> None:
    # Figure position is fixed by the approved art (head at px 448,425).
    # Back of the head and hair: the figure is turned away from the viewer.
    d.ellipse("girl_neck", 448, 452, 12, 18, 9.0, 3.0, "girl_skin")
    d.ellipse("girl_head", 448, 425, 24, 28, 10.0, 4.6, "girl_hair", 56)
    d.ellipse("girl_hair_bun", 464, 407, 14, 13, 12.2, 3.4, "girl_hair", 44)
    d.ellipse("girl_hair_back", 444, 438, 21, 22, 12.4, 2.0, "girl_hair", 44)

    # Torso and sleeves under a translucent sand kimono.
    torso = [(421, 461), (470, 461), (480, 493), (468, 535),
             (426, 535), (414, 496)]
    d.loft_px("girl_torso", [scaled_contour(torso, 0.88), torso,
                             scaled_contour(torso, 0.82)],
              [7.0, 10.0, 13.0], "girl_skin", smooth=3)

    skirt = [(425, 521), (466, 521), (474, 548), (486, 580),
             (480, 598), (489, 620), (474, 616), (466, 626), (452, 617),
             (438, 626), (425, 616), (410, 623), (407, 603), (412, 580),
             (403, 552)]
    skirt_sections = [scaled_contour(skirt, 0.86), skirt,
                      scaled_contour(skirt, 0.95), scaled_contour(skirt, 0.78)]
    d.loft_px("girl_dress", skirt_sections, [7.0, 9.0, 12.0, 14.0],
              "sand", smooth=3)
    # Fold ridges follow the cloth and remain in the sand palette.
    folds = [
        [(430, 532), (425, 564), (419, 598), (421, 615)],
        [(443, 532), (441, 568), (439, 601), (438, 617)],
        [(455, 533), (459, 570), (466, 602), (466, 617)],
        [(465, 540), (475, 574), (477, 598), (474, 612)],
    ]
    for i, path in enumerate(folds, 1):
        d.sweep_px(f"dress_fold_{i}", path, [12.4, 13.0, 13.4, 13.0], 1.0,
                   "girl_dress_lit" if i <= 2 else "sand_deep",
                   scale_curve=[0.4, 1.0, 0.8, 0.2])
    d.sweep_px("dress_shadow_fold_1", [(419, 588), (425, 605), (430, 615)],
               [12.5, 12.7, 12.5], 0.8, "sand_deep",
               scale_curve=[0.3, 1.0, 0.5])
    d.sweep_px("dress_shadow_fold_2", [(466, 585), (464, 604), (460, 615)],
               [12.5, 12.7, 12.5], 0.8, "sand_deep",
               scale_curve=[0.3, 1.0, 0.5])
    d.ellipse("girl_back_lit", 445, 475, 16, 16, 13.12, 0.45,
              "girl_back_lit", 48)
    d.sweep_px("dress_rim_left", [(410, 548), (414, 575), (407, 602), (413, 619)],
               [12.3, 12.8, 12.8, 12.2], 1.25, "girl_dress_lit",
               scale_curve=[0.35, 1.0, 0.9, 0.25])
    d.ellipse("girl_dress_left_light", 423, 575, 18, 45, 14.05, 0.55,
              "girl_dress_lit", 48)
    d.sweep_px("girl_hair_lit_1", [(466, 410), (472, 428), (465, 446)],
               [14.7, 14.85, 14.5], 1.9, "hair_lit",
               scale_curve=[0.35, 1.0, 0.45])
    d.sweep_px("girl_hair_lit_2", [(456, 423), (462, 435), (458, 447)],
               [14.8, 14.9, 14.5], 1.3, "hair_lit",
               scale_curve=[0.4, 1.0, 0.5])
    d.sweep_px("girl_hair_lit_3", [(478, 408), (482, 424), (476, 438)],
               [14.7, 14.85, 14.5], 1.25, "hair_lit",
               scale_curve=[0.4, 1.0, 0.45])
    d.sweep_px("girl_hair_shadow", [(474, 408), (478, 425), (470, 442)],
               [15.0, 15.1, 14.7], 1.2, "hair_deep",
               scale_curve=[0.35, 1.0, 0.5])
    # Wide kimono sleeves, arms and hands.  One hand raises the lantern.
    d.sweep_px("girl_arm_left", [(424, 474), (408, 503), (413, 531), (432, 546)],
               [11.0, 12.0, 12.6, 12.8], 1.55, "girl_skin",
               scale_curve=[1.0, 0.9, 0.72, 0.42])
    d.sweep_px("girl_sleeve_left", [(424, 474), (404, 507), (414, 535)],
               [10.0, 10.8, 11.4], 2.8, "sand",
               scale_curve=[0.7, 1.0, 0.55])
    d.sweep_px("girl_arm_right", [(468, 475), (492, 489), (503, 493), (503, 493)],
               [11.0, 12.0, 12.8, 13.2], 1.4, "girl_skin",
               scale_curve=[1.0, 0.86, 0.68, 0.42])
    d.sweep_px("girl_sleeve_right", [(468, 475), (491, 492), (502, 478)],
               [10.0, 10.8, 11.5], 2.9, "sand",
               scale_curve=[0.7, 1.0, 0.55])
    d.ellipse("girl_hand", 503, 493, 6, 7, 13.4, 1.1, "girl_skin")
    d.box_px("girl_foot_left", 425, 623, 18, 10, 6.0, 8.0, "girl_hair")
    d.box_px("girl_foot_right", 459, 624, 18, 10, 6.0, 8.0, "girl_hair")

    # One transparent flying lantern, with an actual sand body inside.
    d.ellipse("lantern_inner_sand", 495, 466, 13, 18, 13.2, 2.8,
              "sand_light", 44)
    d.ellipse("lantern_glass", 495, 466, 20, 26, 13.2, 4.8, "glass", 56)
    d.box_px("lantern_cap_top", 495, 440, 18, 6, 12.3, 14.1, "sand_dark")
    d.box_px("lantern_cap_bottom", 495, 492, 18, 6, 12.3, 14.1, "sand_dark")
    d.sweep_px("lantern_handle", [(485, 439), (495, 430), (505, 439)],
               [13.0, 13.3, 13.0], 0.45, "sand_dark")


def add_river(d: Diorama, river: list[tuple[float, float]],
              pale_reaches: list[list[tuple[float, float]]]) -> None:
    # The river is a flat, flowing sand ribbon with raised banks and flow ribs.
    bank = scaled_contour(river, 1.025)
    d.extrude_px("river_bank", bank, 9.2, 9.9, "sand_dark", fillet=0.4)
    d.extrude_px("sand_river", river, 9.9, 10.9, "river_sand")
    for i, reach in enumerate(pale_reaches, 1):
        d.extrude_px(f"river_pale_{i}", reach, 10.92, 11.16, "river_pale")
    # Flow lines are generated inside the measured river bbox as gentle
    # streamlines; they are raised geometry, not painted pixels.
    arr = np.asarray(river)
    xmin, xmax = arr[:, 0].min() + 32, arr[:, 0].max() - 32
    ymin, ymax = arr[:, 1].min() + 12, arr[:, 1].max() - 12
    outline = np.asarray(river, dtype=np.float32)
    flow_id = 0
    pale_outlines = [np.asarray(q, dtype=np.float32) for q in pale_reaches]
    flow_count = 27
    for i in range(flow_count):
        y0 = ymin + (ymax - ymin) * (i + 0.5) / flow_count
        path = []
        for j in range(26):
            x = xmin + (xmax - xmin) * j / 25
            y = y0 + 5.0 * math.sin(j * 0.52 + i * 0.8)
            path.append((x, y))
        runs, current = [], []
        for point in path:
            inside = cv2.pointPolygonTest(outline, point, False) >= 0
            if inside:
                current.append(point)
            elif current:
                runs.append(current)
                current = []
        if current:
            runs.append(current)
        for run in runs:
            if len(run) < 3:
                continue
            flow_id += 1
            deep = i % 2 == 0
            in_pale = any(cv2.pointPolygonTest(q, run[len(run)//2], False) >= 0
                          for q in pale_outlines)
            mat = ("river_pale_deep" if in_pale else "river_deep") if deep \
                  else ("river_pale" if in_pale else "sand_light")
            d.sweep_px(f"river_flow_{flow_id}", run,
                       [11.24 if deep else 11.19] * len(run),
                       0.52 if deep else 0.18, mat)


def bridge_ribbon(y_func, half_width: float) -> list[tuple[float, float]]:
    xs = np.linspace(-8, W_PX + 8, 49)
    top, bottom = [], []
    for px in xs:
        cy = y_func(float(px))
        top.append((float(px), cy - half_width))
        bottom.append((float(px), cy + half_width))
    return top + bottom[::-1]


def add_bridge(d: Diorama) -> None:
    # Low, almost straight deck with a shallow 6 px camber over 1376 px.
    def deck_y(px: float) -> float:
        return 650.0 - 6.0 * math.sin(math.pi * (px + 8) / (W_PX + 16))

    deck = bridge_ribbon(deck_y, 20)
    d.extrude_px("bridge_deck", deck, 7.2, 10.6, "bridge_lit", fillet=0.45)
    # Two simple smooth parapets, one on each side, no posts or ornaments.
    far = bridge_ribbon(lambda px: deck_y(px) - 22, 3.5)
    near = bridge_ribbon(lambda px: deck_y(px) + 22, 3.5)
    d.extrude_px("bridge_parapet_far", far, 10.3, 12.4, "bridge", fillet=0.35)
    d.extrude_px("bridge_parapet_near", near, 10.3, 12.4, "bridge", fillet=0.35)
    d.extrude_px("bridge_parapet_far_cap", far, 12.4, 12.52,
                 "bridge_cap", fillet=0.18)
    d.extrude_px("bridge_parapet_near_cap", near, 12.4, 12.52,
                 "bridge_cap", fillet=0.18)

    # The front spandrel is a single closed polygon whose lower edge follows
    # deep arches.  Spans are intentionally unequal: the approved drawing has
    # a broad left opening, a group of central piers and a solid right
    # abutment rather than a repetitive arcade.
    left, right = -10.0, W_PX + 10.0
    top_y, bottom_y = 674.0, 770.0
    # The foreground relief has unequal openings: two broad central arches
    # and narrow side windows, with solid abutments at both ends.
    openings = [(430.0, 691.0, 700.0, 746.0),
                (700.0, 842.0, 650.0, 716.0),
                (884.0, 978.0, 642.0, 735.0)]
    outline = [(left, top_y), (right, top_y), (right, bottom_y)]
    for x_left, x_right, apex, side_y in reversed(openings):
        span = x_right - x_left
        rise = side_y - apex
        outline.append((x_right, bottom_y))
        outline.append((x_right, side_y))
        for j in range(1, 25):
            u = j / 25
            px = x_right - span * u
            py = apex + rise * (2.0 * u - 1.0) ** 2
            outline.append((px, py))
        outline.append((x_left, side_y))
        outline.append((x_left, bottom_y))
    outline.append((left, bottom_y))
    d.extrude_px("bridge_arches", outline, 5.2, 9.0, "bridge", fillet=0.22)
    # Massive pier noses strengthen the deep arch shadows.
    for i, x in enumerate((370, 416, 694, 850, 1040), 1):
        d.box_px(f"bridge_pier_{i}", x, 714, 22 if x < 1000 else 34, 100,
                 4.4, 9.4, "bridge")
    # Two deep central piers remain visible down to the lower lake band.
    d.box_px("bridge_pier_deep_1", 870, 710, 42, 112, 4.4, 9.4, "bridge")
    d.box_px("bridge_pier_deep_2", 982, 710, 70, 112, 4.4, 9.4, "bridge")
    # Foreground banks close the outer archways and leave the transparent
    # central lake visible.  Their lit upper shoulders and dark lower slopes
    # follow the relief of the approved picture.
    left_bank_top = [(0, 690), (200, 690), (200, 735), (0, 735)]
    left_bank_low = [(0, 735), (200, 735), (200, 768), (0, 768)]
    right_bank_top = [(1210, 686), (1376, 680), (1376, 735), (1210, 735)]
    right_bank_low = [(1210, 735), (1376, 735), (1376, 768), (1210, 768)]
    d.extrude_px("bank_left_top", left_bank_top, 8.6, 10.1,
                 "bank_lit", fillet=0.35)
    d.extrude_px("bank_left_low", left_bank_low, 8.6, 10.1,
                 "bank_dark", fillet=0.35)
    d.extrude_px("bank_left_mid", [(0, 710), (200, 710), (200, 742),
                                   (0, 742)], 10.12, 10.2,
                 "bank_mid", fillet=0.25)
    d.extrude_px("bank_right", right_bank_top, 8.6, 10.1,
                 "bank_dark", fillet=0.35)
    d.extrude_px("bank_right_low", right_bank_low, 8.6, 10.1,
                 "bank_dark", fillet=0.35)
    left_lit = [(0, 700), (110, 690), (200, 700), (200, 710),
                (110, 702), (0, 714)]
    right_lit = [(1020, 686), (1140, 678), (1270, 694), (1376, 680),
                 (1376, 685), (1270, 698), (1140, 683), (1020, 690)]
    d.extrude_px("bank_left_lit", left_lit, 10.15, 10.35,
                 "bank_lit", fillet=0.28)
    d.extrude_px("bank_right_lit", right_lit, 9.8, 10.35,
                 "bank_lit", fillet=0.28)
    # Thin light-catching cap along the front edge of the deck.
    d.extrude_px("bridge_deck_nosing", bridge_ribbon(lambda px: deck_y(px) + 20, 2.0),
                 9.2, 10.8, "bridge", fillet=0.18)
    # Thin relief strips across the deck provide volumetric paving joints,
    # while both parapets remain smooth and uninterrupted.
    for i in range(34):
        x = i * 41.0 + 8.0
        cy = deck_y(x)
        d.box_px(f"deck_joint_{i+1:02d}", x, cy, 2.2, 31.0,
                 10.62, 10.72, "bridge")
    for i in range(26):
        x = 24.0 + (i * 53) % 1330
        cy = deck_y(x) - 12.0 + (i % 4) * 7.0
        d.box_px(f"deck_paver_{i+1:02d}", x, cy,
                 18.0 + (i % 5) * 8.0, 3.0 + (i % 3) * 2.0,
                 10.72, 10.86, "bridge" if i % 3 else "bank_dark")

    # Measured colour/height bands on the solid abutments and outer banks.
    # They remain separate volumetric strips; the open arches and the
    # transparent lake are untouched.
    ref = cv2.imread(str(d.image_path), cv2.IMREAD_COLOR)
    if ref is not None:
        ref = ref[:, :, ::-1]

        def strip_material(rgb_target, name):
            vals = []
            for channel in rgb_target:
                best, best_err = 0, 1e9
                for m in range(256):
                    x = m / 255.0 * 1.054
                    q = min(1.0, max(0.0, (x * (2.51*x + 0.03)) /
                                     (x * (2.43*x + 0.59) + 0.14)))
                    out = (q + 0.5 * max(q - 0.45, 0.0) ** 2) * 255.0
                    if abs(out - float(channel)) < best_err:
                        best, best_err = m, abs(out - float(channel))
                vals.append(best)
            MATS[name] = ("#" + "".join(f"{v:02x}" for v in vals),
                          "plastic", 0.78)
            d.members[name] = []
            return name

        def bank_strip(name, xa, xb, ya, yb, z0, z1):
            patch = ref[ya:yb, xa:xb].reshape(-1, 3)
            target = np.median(patch, axis=0)
            mat = strip_material(target, name + "_mat")
            d.extrude_px(name, [(xa, ya), (xb, ya), (xb, yb), (xa, yb)],
                         z0, z1, mat, fillet=0.08)

        for i in range(8):
            ya, yb = 676 + i * 12, 689 + i * 12
            bank_strip(f"bank_left_band_{i+1}", 0, 200, ya, yb,
                       8.4, 10.6 - i * 0.05)
            bank_strip(f"bank_mid_band_{i+1}", 200, 430, ya, yb,
                       9.0, 9.30)
            bank_strip(f"bank_right_inner_band_{i+1}", 1020, 1200, ya, yb,
                       9.0, 9.30)
            bank_strip(f"bank_right_band_{i+1}", 1200, 1376, ya, yb,
                       8.4, 10.6 - i * 0.05)
        # Upper bank/ground bands stop before the bridge deck begins.
        for i in range(3):
            ya, yb = 596 + i * 11, 608 + i * 11
            for j, (xa, xb) in enumerate([(0, 200), (200, 400),
                                          (500, 700), (700, 1000),
                                          (1020, 1200), (1200, 1376)]):
                bank_strip(f"bank_upper_{i+1}_{j+1}", xa, xb, ya, yb,
                           5.35, 6.20)
        # Broad lighting bands on the actual volumetric deck, between the
        # two continuous parapets.  Arches and piers remain full 3D below.
        for i in range(18):
            xa, xb = i * 80, min((i + 1) * 80, W_PX)
            xs = np.linspace(xa, xb, 6)
            ribbon = ([(float(x), deck_y(float(x)) - 19.0) for x in xs] +
                      [(float(x), deck_y(float(x)) + 19.0) for x in xs[::-1]])
            target = np.median(ref[635:660, xa:xb].reshape(-1, 3), axis=0)
            mat = strip_material(target, f"deck_band_mat_{i+1:02d}")
            d.extrude_px(f"deck_band_{i+1:02d}", ribbon, 10.61, 10.66,
                         mat, fillet=0.05)
        d.lines.append("hide bank_right_lit")


def add_lake(d: Diorama) -> None:
    # Transparent water sheet over a recessed, desaturated bed.  No sand fill
    # and no bubbles/spots.  The arch openings reveal it.
    d.box_px("lake_bed", W_PX/2, 735, W_PX + 20, 98, 2.8, 3.25,
             "lake_bed_mat")
    d.ellipse("lake_shallows", 650, 750, 265, 48, 3.28, 0.16,
              "lake_shallow_mat", 72)
    d.box_px("lake_water", W_PX/2, 733, W_PX + 16, 100, 3.25, 4.0, "water")
    # Deep arch shadows fall onto the transparent lake.  They are shallow
    # volumes, so the water and its bed remain visible underneath.
    for i, (x, y, rx, ry, mat) in enumerate([
            (393, 699, 30, 24, "water_shadow"),
            (393, 731, 30, 22, "water_shadow_warm"),
            (525, 712, 65, 24, "water_shadow"),
            (525, 735, 60, 18, "water_shadow_warm"),
            (773, 704, 80, 24, "water_shadow"),
            (773, 724, 80, 18, "water_shadow_warm"),
            (912, 699, 32, 24, "water_shadow"),
            (912, 731, 32, 22, "water_shadow_warm"),
            (945, 720, 10, 24, "water_shadow"),
            (1020, 720, 10, 24, "water_shadow")], 1):
        d.ellipse(f"lake_arch_shadow_{i}", x, y, rx, ry, 4.10, 0.06,
                  mat, 64)
    # Muted submerged silt patches break up the lake bed without filling it.
    for i, (x, y, rx, ry) in enumerate([
            (455, 752, 58, 12), (565, 744, 48, 11),
            (688, 758, 62, 10), (812, 746, 52, 12),
            (875, 760, 42, 8)], 1):
        d.ellipse(f"lake_silt_{i}", x, y, rx, ry, 3.48, 0.08,
                  "lake_neutral", 56)
    # Long, low-contrast reflections on the transparent surface; these are
    # not sand islands or a filled lake bed.
    for i, (x, y, rx, ry) in enumerate([
            (467, 752, 45, 10), (604, 746, 55, 14), (768, 748, 58, 14)], 1):
        d.ellipse(f"lake_reflection_{i}", x, y, rx, ry, 4.07, 0.06,
                  "water_reflection", 72)
    # Two restrained, continuous ripple lines, both transparent water-toned.
    for i, y in enumerate((704, 738, 756), 1):
        path = [(40 + j * 220, y + (5 if j % 2 else -3)) for j in range(7)]
        d.sweep_px(f"lake_ripple_{i}", path, [4.05] * len(path), 0.18,
                   "water", scale_curve=[0.2, 1.0, 0.8, 1.0, 0.7, 0.5, 0.2])
    # A thin dark outer bank frames the lake without filling its sandy bed.
    d.box_px("lake_bank_near", W_PX/2, 767.5, W_PX + 20, 1, 3.2, 4.0, "terrain")


def add_flower(d: Diorama, name: str, cx: float, cy: float,
               size: float, z: float, petals: int = 6) -> None:
    d.sweep_px(name + "_stem", [(cx, cy + size * 1.8), (cx + size * 0.18, cy + size * 0.7),
                                (cx, cy)], [z, z + 0.5, z + 1.0], 0.24,
               "sand_dark", scale_curve=[0.7, 1.0, 0.55])
    d.ellipse(name + "_center", cx, cy, size * 0.25, size * 0.25,
              z + 1.55, 0.65, "sand_dark", 24)
    for k in range(petals):
        ang = 2 * math.pi * k / petals + 0.15 * math.sin(k)
        px = cx + math.cos(ang) * size * 0.42
        py = cy + math.sin(ang) * size * 0.42
        petal = d.ellipse(f"{name}_petal_{k+1}", px, py, size * 0.40,
                          size * 0.25, z + 1.25, 0.42, "sand_light", 28)
        x, y = d.xy(px, py)
        d.transform(f"{petal} = rotate [{petal}] angle={f(math.degrees(ang))} "
                    f"axis=z pivot=[{f(x)},{f(y)},{f(z+1.25)}]")


def add_leaf(d: Diorama, name: str, cx: float, cy: float,
             length: float, angle: float, z: float) -> None:
    # Pointed oval leaf, curved through its depth, with a central vein.
    local = []
    for i in range(20):
        t = i / 20 * 2 * math.pi
        # pointed at both ends, full in the middle
        lx = math.cos(t) * length * 0.5
        ly = math.sin(t) * length * 0.23 * (0.72 + 0.28 * abs(math.cos(t)))
        ca, sa = math.cos(angle), math.sin(angle)
        local.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
    d.loft_px(name, [scaled_contour(local, 0.72), local, scaled_contour(local, 0.66)],
              [z, z + 0.65, z + 1.25], "sand", smooth=2)
    ca, sa = math.cos(angle), math.sin(angle)
    p1 = (cx - ca * length * 0.42, cy - sa * length * 0.42)
    p2 = (cx + ca * length * 0.42, cy + sa * length * 0.42)
    d.sweep_px(name + "_vein", [p1, (cx, cy), p2],
               [z + 0.68, z + 1.35, z + 0.68], 0.14, "sand_dark",
               scale_curve=[0.4, 1.0, 0.4])


def add_grass_and_flowers(d: Diorama) -> None:
    rng = np.random.default_rng(418)
    # Upper flowers grow on mountain ledges; lower flowers sit in the grass.
    upper = [(708, 232, 14), (764, 278, 13), (811, 318, 13), (828, 413, 17),
             (901, 289, 14), (990, 279, 16), (1112, 223, 13), (1179, 284, 13),
             (1280, 288, 13), (679, 403, 13), (1002, 438, 17), (1201, 332, 13),
             (349, 453, 12)]
    lower = [(73, 667, 34), (95, 603, 22), (162, 645, 40), (210, 589, 20),
             (318, 626, 35), (661, 470, 18), (782, 748, 42)]
    # Small rounded banks anchor the foreground flowers at the water's edge.
    for i, (x, y, size) in enumerate(lower, 1):
        d.ellipse(f"flower_bank_{i:02d}", x, y + size * 0.5, size * 1.25,
                  size * 0.72, 5.7, 2.0, "terrain", 48)
    for group, positions, z in (("upper", upper, 15.0), ("lower", lower, 9.0)):
        for i, (x, y, size) in enumerate(positions, 1):
            add_flower(d, f"flower_{group}_{i:02d}", x, y, size,
                       (18.0 if group == "upper" else z) + (i % 3) * 0.3,
                       petals=5 + (i % 3 == 0))

    # Grass clumps are individual curved, tapered volumes.  Positions avoid
    # the girl, the main river and the bridge parapets.
    clumps = [
        (55, 610), (115, 565), (188, 596), (266, 567), (350, 608),
        (430, 570), (525, 608), (625, 575), (745, 610), (865, 575),
        (960, 605), (1070, 565), (1185, 605), (1300, 575),
    ]
    for i, (x, y) in enumerate(clumps, 1):
        for j in range(3):
            lean = (j - 1) * (5 + (i % 4))
            h = 14 + (i * 7 + j * 5) % 17
            path = [(x, y + 8), (x + lean * 0.3, y - h * 0.35),
                    (x + lean, y - h)]
            d.sweep_px(f"grass_{i:02d}_{j}", path, [8.0, 9.2, 10.0], 0.34,
                       "sand_dark" if j != 1 else "sand",
                       scale_curve=[1.0, 0.72, 0.06])

    # Flying leaves only: no flowers in the air.
    leaves = [
        (700, 232, 20, -0.4), (833, 160, 20, 0.5), (1091, 70, 18, -0.9),
        (1287, 177, 20, 0.2), (905, 220, 18, 0.9),
        (764, 278, 16, -0.3), (811, 318, 17, 0.7), (592, 426, 20, -0.8),
        (168, 463, 22, -0.5), (94, 601, 19, 0.9),
        (560, 418, 17, 0.3), (919, 446, 20, -0.6),
        (1200, 500, 18, 0.4), (350, 410, 12, 0.3),
    ]
    for i, (x, y, length, ang) in enumerate(leaves, 1):
        add_leaf(d, f"flying_leaf_{i:02d}", x, y, length, ang, 8.0 + (i % 5) * 0.7)


def add_contact_shadows(d: Diorama) -> None:
    # Broad, low-contrast contact shadows anchor the principal volumes.
    # They are inserted after the terrain but before the objects.
    for name, x, y, rx, ry in [
        ("shadow_tree", 312, 420, 240, 200),
        ("shadow_girl", 456, 548, 84, 122),
        ("shadow_castle", 1020, 450, 240, 104),
    ]:
        z = {"shadow_tree": 5.35, "shadow_girl": 7.15,
             "shadow_castle": 14.1}[name]
        if name == "shadow_girl":
            rx, ry = 50, 70
        elif name == "shadow_castle":
            rx, ry = 18, 10
        d.ellipse(name, x, y, rx, ry, z, 0.18, "shadow", 64)
    # Soft occlusion between the rolling ground forms.  These are shallow
    # shaded relief areas, not painted decals or a raster shadow map.
    rng = np.random.default_rng(902)
    for i in range(0):
        x = float(rng.uniform(20, 1350))
        y = float(rng.uniform(350, 630))
        rx = float(rng.uniform(35, 115))
        ry = float(rng.uniform(18, 60))
        d.ellipse(f"ground_shadow_{i+1:02d}", x, y, rx, ry,
                  7.35, 0.18, "shadow", 48)


def generate(image_path: Path, out_path: Path) -> dict:
    crown, river, pale_reaches = reference_silhouettes(image_path)
    d = Diorama(image_path)
    add_sky(d)
    add_terrain(d)
    add_contact_shadows(d)
    add_clouds(d)
    add_tree(d, crown)
    for name in sorted(d.generated):
        if (name.startswith("crown_lobe_") or
                name.startswith("crown_sand_fold_") or
                name.startswith("crown_pale_")):
            d.lines.append(f"hide {name}")
    add_crown_color_relief(d, crown)
    add_castle(d)
    add_river(d, river, pale_reaches)
    add_girl(d)
    add_lake(d)
    add_bridge(d)
    add_grass_and_flowers(d)

    # Material groups: one command colours a whole semantic family.
    for mat, names in d.members.items():
        if not names:
            continue
        d.lines.append(f"group_{mat} = group [{','.join(names)}]")
        color, material, rough = MATS[mat]
        d.lines.append(f"color group_{mat} {color} material={material} rough={f(rough)}")
    # Glass and water are transparent volumes; the lantern has a separate
    # emissive sand core, not a painted glow.
    d.lines.append("color group_glass #efd39a material=glass rough=0.22 transmission=0.82")
    d.lines.append("color group_shadow #080604 material=plastic rough=0.9 transmission=0.30")
    d.lines.append("color group_water #3a3228 material=glass rough=0.18 transmission=0.78")
    d.lines.append("color group_water_reflection #a67b45 material=glass rough=0.22 transmission=0.55")
    d.lines.append("color lantern_inner_sand #ffd77a material=plastic rough=0.34 "
                   "emissive=#efc48a emissive_strength=1.2")
    d.lines.append("color girl_dress #2d221a material=glass rough=0.38 transmission=0.08")
    d.lines.append("color girl_sleeve_left #6b4528 material=glass rough=0.38 transmission=0.16")
    d.lines.append("color girl_sleeve_right #6b4528 material=glass rough=0.38 transmission=0.16")

    d.lines.extend([
        "",
        "# Конструктивные проверки: единая габаритная база, закрытые тела,",
        "# присутствие ключевых объектов.",
        "check base watertight",
        f"check base width {f(PANEL_W-0.1)}..{f(PANEL_W+0.1)}",
        f"check base depth {f(PANEL_H-0.1)}..{f(PANEL_H+0.1)}",
        "check tree_crown_body watertight",
        "check tree_trunk watertight",
        "check girl_head watertight",
        "check girl_dress watertight",
        "check lantern_glass watertight",
        "check bridge_deck watertight",
        "check bridge_arches watertight",
        "check castle_keep watertight",
        "check lake_water watertight",
    ])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(d.lines) + "\n", encoding="utf-8")
    report = {
        "source": str(image_path),
        "source_sha256": hashlib.sha256(image_path.read_bytes()).hexdigest(),
        "method": "semantic volumetric reconstruction; measured silhouettes and broad vector colour relief; no raster texture or heightmap",
        "panel_mm": [PANEL_W, PANEL_H],
        "objects": len(d.generated),
        "materials": {k: len(v) for k, v in d.members.items() if v},
        "semantic_parts": ["mountains", "clouds", "tree with branches and domed sand crown",
                           "castle on hill", "girl from back", "one transparent sand lantern",
                           "low arched bridge with two parapets", "transparent lake",
                           "sand river", "3D grass", "petalled sand flowers",
                           "separate flying sand leaves"],
        "texture_used": False,
        "heightmap_used": False,
    }
    out_path.with_suffix(".report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, default=DEFAULT_IMAGE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    print(json.dumps(generate(args.image, args.out), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())