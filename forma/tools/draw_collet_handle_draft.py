#!/usr/bin/env python3
"""Draw the user's quick, explicitly provisional collet-handle sketch.

This is a dimension-annotated 2-D sketch, NOT a CAD model or a print file.
It deliberately records unconfirmed measurements rather than solving them.
Requires matplotlib; run from the repository root.
"""
from pathlib import Path
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path as MPath

OUT = Path(__file__).resolve().parents[1] / "examples" / "collet_handle_draft"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none", "pdf.fonttype": 42})
fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4), facecolor="white")
ax = fig.add_axes([0, 0, 1, 1])
ax.set(xlim=(0, 420), ylim=(0, 297), aspect="equal")
ax.axis("off")
INK = "#172635"
BLUE = "#236082"
FAINT = "#a7bac5"
GOLD = "#fff1b7"
PANEL = "#f5f8fa"
ORANGE = "#a95615"


def text(x, y, value, size=8, color=INK, weight="normal", **kw):
    return ax.text(x, y, value, fontsize=size, color=color, weight=weight,
                   va="center", family="DejaVu Sans", **kw)


def line(x, y, color=INK, width=.75, ls="-"):
    return ax.plot(x, y, color=color, linewidth=width, linestyle=ls,
                   solid_capstyle="round")[0]


def panel(x, y, width, height):
    ax.add_patch(Rectangle((x, y), width, height, fill=False, edgecolor=FAINT, lw=.55))


def heading(x, y, number, caption):
    text(x, y, f"{number}  {caption}", 8, weight="bold")


def hdim(x1, x2, y, ay1, ay2, label, fontsize=7.5, offset=1.7):
    line([x1, x1], [ay1, y + 1], BLUE, .45)
    line([x2, x2], [ay2, y + 1], BLUE, .45)
    ax.annotate("", (x2, y), (x1, y), arrowprops={"arrowstyle": "<|-|>",
                  "lw": .55, "color": BLUE, "mutation_scale": 7, "shrinkA": 0, "shrinkB": 0})
    text((x1 + x2) / 2, y + offset, label, fontsize, BLUE, ha="center",
         bbox={"fc": "white", "ec": "none", "pad": .3})


def leader(x1, y1, x2, y2, label, ha="left", fontsize=7.3):
    ax.annotate("", (x1, y1), (x2, y2), arrowprops={"arrowstyle": "->", "lw": .7,
                  "color": BLUE, "mutation_scale": 7, "shrinkA": 0, "shrinkB": 0})
    text(x2, y2 + 2, label, fontsize, BLUE, ha=ha,
         bbox={"fc": "white", "ec": "none", "pad": .25})


def polygon(points, fill=GOLD, edge=INK, lw=1):
    codes = [MPath.MOVETO] + [MPath.LINETO] * (len(points) - 1) + [MPath.CLOSEPOLY]
    return ax.add_patch(PathPatch(MPath(points + [points[0]], codes), facecolor=fill,
                                  edgecolor=edge, linewidth=lw, joinstyle="round"))


# Header and borders.
ax.add_patch(Rectangle((5, 5), 410, 287, fill=False, edgecolor=INK, lw=1.0))
text(12, 283.2, "ЦАНГОВАЯ РУКОЯТКА ДЛЯ НАДФИЛЕЙ И БИТ", 14.5, weight="bold")
text(12, 276.5, "Быстрый чертёж по фотографиям и размерам заказчика · размеры в миллиметрах", 8.4, "#506574")
text(405, 283.0, "ПРЕДВАРИТЕЛЬНО", 9, ORANGE, "bold", ha="right")
text(405, 276.5, "Масштаб условный · не файл для печати", 8, ORANGE, ha="right")
line([10, 410], [271, 271], FAINT, .6)

# 1. Overall handle. The single-piece silhouette is intentionally approximate.
panel(10, 169, 244, 100)
heading(14, 263.5, "01", "РУКОЯТКА БЕЗ КОЛПАЧКА")
s = 2.3
x0, cy = 19.0, 216.0
p = lambda t: x0 + t * s
x59, x65, x76, x90 = map(p, (59, 65, 76, 90))
# Outline: rounded tail, widened ergonomic grip, flared guard and collet.
verts = [(x0 - s, cy),
         (x0 - s, cy + 5*s), (x0, cy + 6*s), (x0 + 2*s, cy + 6*s),
         (p(12), cy + 8.2*s), (p(25), cy + 9*s), (p(32), cy + 8.8*s),
         (p(45), cy + 8.9*s), (p(54), cy + 7.4*s), (x59, cy + 7*s),
         (p(60), cy + 7.3*s), (p(60.1), cy + 11*s), (p(61.2), cy + 11*s),
         (p(62.5), cy + 11*s), (p(64), cy + 5.2*s), (x65, cy + 5*s)]
codes = [MPath.MOVETO] + [MPath.CURVE4]*15
# Four illustrative crests: not a specified pitch.
for i in range(4):
    z = 65 + 2.75*i
    for dz, r in ((.35, 5), (.85, 7), (1.35, 7), (1.9, 5), (2.75, 5)):
        verts.append((p(z+dz), cy+r*s)); codes.append(MPath.LINETO)
verts.extend([(x90, cy+3.5*s), (x90, cy-3.5*s), (x76, cy-5*s)])
codes.extend([MPath.LINETO]*3)
for i in reversed(range(4)):
    z = 65 + 2.75*i
    for dz, r in ((1.9, 5), (1.35, 7), (.85, 7), (.35, 5), (0, 5)):
        verts.append((p(z+dz), cy-r*s)); codes.append(MPath.LINETO)
verts += [(p(64),cy-5.2*s), (p(62.5),cy-11*s), (p(61.2),cy-11*s),
          (p(60.1),cy-11*s), (p(60),cy-7.3*s), (x59,cy-7*s),
          (p(54),cy-7.4*s), (p(45),cy-8.9*s), (p(32),cy-8.8*s),
          (p(25),cy-9*s), (p(12),cy-8.2*s), (x0+2*s,cy-6*s),
          (x0,cy-6*s), (x0-s,cy-5*s), (x0-s,cy)]
codes += [MPath.CURVE4]*15
verts.append((0,0)); codes.append(MPath.CLOSEPOLY)
ax.add_patch(PathPatch(MPath(verts, codes), facecolor=GOLD, edgecolor=INK, lw=1.05))
# A slot to the collet end is illustrated. Its exact start still needs confirmation.
ax.add_patch(Rectangle((x65+1.2*s, cy-.9*s), x90-x65, 1.8*s,
                       facecolor="white", edgecolor="none", zorder=3))
line([x65+1.2*s, x90], [cy+.9*s, cy+.9*s], INK, .65)
line([x65+1.2*s, x90], [cy-.9*s, cy-.9*s], INK, .65)
line([x0-3, x90+7], [cy, cy], FAINT, .45, "--")
# Mark the plane used for the separate ergonomic-section sketch.
xa = p(30)
line([xa, xa], [cy-10*s, cy+10*s], BLUE, .55, "--")
text(xa, cy+11.8*s, "A", 7.5, BLUE, "bold", ha="center")
text(xa, cy-11.8*s, "A", 7.5, BLUE, "bold", ha="center")
hdim(x0, x90, 254.5, 240, 226, "90* общая длина")
hdim(x0, x65, 246.5, 239, 233, "65* включая гарду")
hdim(x65, x90, 246.5, 233, 226, "25 от гарды")
hdim(x59, x65, 184.5, 194, 203, "6", 7)
hdim(x65, x76, 184.5, 202, 202, "11", 7)
leader(x0+2, cy-6*s, 22, 175.7, "торец Ø12")
leader(p(61.2), cy-11*s, 128, 175.7, "гарда Ø22")
text(201, 175.7, "Резьба схематична", 7, "#536777", ha="center")

# 2. Opposite slightly flattened faces of the handle, not an exact ellipse.
panel(257, 169, 74, 100)
heading(261, 263.5, "02", "СЕЧЕНИЕ A–A")
cx, yy = 294, 218
v = [(cx-9, yy+12), (cx-3, yy+12.4), (cx+3, yy+12.4), (cx+9, yy+12),
     (cx+17, yy+10), (cx+17, yy-10), (cx+9, yy-12),
     (cx+3, yy-12.4), (cx-3, yy-12.4), (cx-9, yy-12),
     (cx-17, yy-10), (cx-17, yy+10), (cx-9, yy+12), (0,0)]
c = [MPath.MOVETO]+[MPath.CURVE4]*12+[MPath.CLOSEPOLY]
ax.add_patch(PathPatch(MPath(v,c), facecolor=GOLD, edgecolor=INK, lw=1.05))
line([cx-25, cx+25], [yy, yy], FAINT, .45, "--")
line([cx, cx], [yy-18, yy+18], FAINT, .45, "--")
leader(cx+1, yy+11.8, 292, 242, "2 слегка плоские грани", ha="center", fontsize=7.0)
text(294, 195.2, "Остальные стороны округлые", 7, ha="center")
text(294, 187.6, "15 плоское / 18 овальное", 7.1, BLUE, ha="center")
text(294, 180.5, "25 — максимум*", 7.6, ORANGE, "bold", ha="center")
text(294, 173.5, "места и направления замеров — ?", 6.7, "#536777", ha="center")

# 3. Three-jaw end view inferred from the image. Slots are drawn radially.
panel(334, 169, 76, 100)
heading(338, 263.5, "03", "ВИД С ТОРЦА")
cx, yy = 372, 220
R, r, w = 20, 20 * 3 / 7, 20 * 2 / 7  # radius and half-slot in this diagram
outer_angle = math.degrees(math.asin(w/R))
inner_angle = math.degrees(math.asin(w/r))
for start in (30, 150, 270):
    end = start + 120
    angles_o = [start+outer_angle + (end-start-2*outer_angle)*i/40 for i in range(41)]
    angles_i = [end-inner_angle - (end-start-2*inner_angle)*i/25 for i in range(26)]
    pts = [(cx+R*math.cos(math.radians(a)), yy+R*math.sin(math.radians(a))) for a in angles_o]
    pts += [(cx+r*math.cos(math.radians(a)), yy+r*math.sin(math.radians(a))) for a in angles_i]
    polygon(pts, lw=.85)
line([cx-24, cx+24], [yy, yy], FAINT, .45, "--")
line([cx, cx], [yy-24, yy+24], FAINT, .45, "--")
text(372, 194.1, "3 лепестка? — по фото", 7.2, ORANGE, "bold", ha="center")
text(372, 186.6, "Осевая полость Ø3", 7.5, ha="center")
text(372, 179.0, "Щель между лепестками 2", 7.5, ha="center")
text(372, 173.4, "глубина щелей и отверстия — ?", 6.8, "#536777", ha="center")

# 4. Enlarged side view, with all given jaw and thread sizes collected nearby.
panel(10, 55, 193, 110)
heading(14, 159.7, "04", "ЛЕПЕСТКИ И НАРУЖНАЯ РЕЗЬБА")
ss, sx, sy = 3.9, 22, 114
sx76, sx90 = sx+11*ss, sx+25*ss
outline_top = [(sx,sy+5*ss)]
for i in range(4):
    t=sx+(11/4)*ss*i
    for d, r0 in ((.2,5),(.7,7),(1.2,7),(1.8,5),(2.75,5)):
        outline_top.append((t+d*ss, sy+r0*ss))
outline_top += [(sx90, sy+3.5*ss)]
outline = outline_top + [(x, 2*sy-y) for x,y in reversed(outline_top)]
polygon(outline, lw=1.0)
# Axial slot and hidden bore; their ending is illustrative only.
ax.add_patch(Rectangle((sx+2.5,sy-ss),sx90-sx-2.5,2*ss,facecolor="white",edgecolor="none",zorder=3))
line([sx+2.5,sx90],[sy+ss,sy+ss],INK,.7)
line([sx+2.5,sx90],[sy-ss,sy-ss],INK,.7)
line([sx-4,sx90+5],[sy,sy],FAINT,.45,"--")
line([sx+2,sx90],[sy+1.5*ss,sy+1.5*ss],BLUE,.45,"--")
line([sx+2,sx90],[sy-1.5*ss,sy-1.5*ss],BLUE,.45,"--")
hdim(sx, sx90, 150.0, 142, 130, "25")
hdim(sx, sx76, 141.8, 136, 136, "11", 7)
text(23, 79.5, "Прорезь и скрытый канал показаны условно", 6.8, "#536777")
text(23, 71.7, "Витки условные: промежуток 2 ≠ известный шаг", 6.8, ORANGE)
text(23, 63.5, "Осевое отверстие Ø3; глубина — ?", 6.8, "#536777")
for y, label in [(138,"Ø14 по гребню резьбы"),
                 (130,"Ø10 ствол у основания"),
                 (122,"Ø7 у кончика"),
                 (114,"Щель 2"),
                 (106,"Стенка на кончике 2"),
                 (98,"Без резьбы 3*"),
                 (90,"По гребню 5*")]:
    text(130, y, label, 7.0, BLUE)

# 5. Cap external view and approximate longitudinal section.
panel(206, 55, 204, 110)
heading(210, 159.7, "05", "КОЛПАЧОК · НАРУЖНЫЙ ВИД И УСЛОВНЫЙ РАЗРЕЗ")
text(247, 149.0, "снаружи", 7.3, "#536777", ha="center")
text(355, 149.0, "вдоль оси", 7.3, "#536777", ha="center")
cy = 121
# Ribbed cylindrical section and conical nose; axial size not yet known.
polygon([(220,cy+21),(260,cy+21),(283,cy+10),(283,cy-10),
         (260,cy-21),(220,cy-21)], lw=1.0)
for dy in (-15,-10,-5,0,5,10,15):
    line([220.7,259.5],[cy+dy,cy+dy],"#a58d31",.65)
line([216,286],[cy,cy],FAINT,.45,"--")
leader(232,cy+21,220,146.5,"Ø19 с рифл.",fontsize=7.0)
leader(255,cy-19,270,94.8,"Ø17 без рифл.",ha="center",fontsize=7.0)
text(248, 88.2, "Полоса 2 / канавка 2", 7.1, BLUE, ha="center")
# Cutaway of cap: the engagement surfaces, length and thread details are schematic.
capverts=[(311,cy+21),(353,cy+21),(386,cy+10),(386,cy-10),(353,cy-21),(311,cy-21)]
cap=polygon(capverts,fill="#ffedac",lw=1.0)
cap.set_hatch("///")
# Thread root / crest line, not intended as manufacturable thread geometry.
upper=[(310,cy+17.3)]
for i in range(4):
    t=311+i*6.0
    upper += [(t+1,cy+17.3),(t+2,cy+13.0),(t+4,cy+13.0),(t+5,cy+17.3)]
upper += [(350,cy+17.3),(386,cy+5.5)]
cavity=upper+[(386,cy-5.5)]+[(x,2*cy-y) for x,y in reversed(upper)]
polygon(cavity,fill="white",lw=.8)
line([307,391],[cy,cy],FAINT,.45,"--")
leader(385,cy+5.5,401,135.5,"Ø5",ha="right",fontsize=7.3)
text(353, 94.8, "резьба и обжимной конус", 6.9, "#536777", ha="center")
text(353, 88.2, "показаны условно", 6.9, "#536777", ha="center")
text(211, 77.5, "Длина колпачка / конуса / внутренней резьбы — ?", 7.2, ORANGE)
text(211, 69.7, "R9* конуса: не указано, где измерен. Стенка 3 / 5*.", 7.2, ORANGE)
text(211, 62.2, "Шаг, профиль резьбы и зазор деталей уточнить до моделирования.", 7.0, "#536777")

# Important contradictions are deliberately stated rather than silently resolved.
panel(10, 10, 400, 41)
text(14, 45.8, "ОГОВОРКИ К ЧЕРТЕЖУ", 8.2, weight="bold")
text(14, 38.8, "1  Принято для эскиза: 65 включает гарду 6; 65 + 25 = 90 без колпачка.", 7.1)
text(14, 32.3, "2  Если 65 — без гарды, сумма составляет 96 мм; уточнить общий размер.", 7.1)
text(14, 25.8, "3  Форма сечения и 3 лепестка изображены по фото, без точной привязки.", 7.1)
text(14, 19.3, "4  Ø17 корпуса и Ø14 резьбы: у впадины стенка ≤1,5 мм без зазора.", 7.1)
text(14, 12.8, "5  Ø19 / Ø17 дают высоту рифления 1 мм на сторону. * — уточнить.", 7.1)
text(405, 17.4, "ЭСКИЗ · НЕ ДЛЯ ИЗГОТОВЛЕНИЯ", 7.5, ORANGE, "bold", ha="right")

for ext, kwargs in (("pdf", {}), ("svg", {}), ("png", {"dpi": 180})):
    target = OUT / f"collet_handle_preliminary.{ext}"
    fig.savefig(target, facecolor="white", **kwargs)
    if ext == "svg":
        # Matplotlib emits harmless trailing spaces in multiline path data.
        # Removing them keeps the generated vector clean in git diffs.
        svg = target.read_text(encoding="utf-8")
        target.write_text("\n".join(row.rstrip() for row in svg.splitlines()) + "\n", encoding="utf-8")
    print(target)
plt.close(fig)
