#!/usr/bin/env python3
"""Dimensioned 2D drawing for the 226 x 106 mm recessed plate.

Only an SVG/PDF/PNG drawing is produced; no 3D model is built.  Dimensions are
millimetres.  Assumptions are explicitly marked on the sheet.
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent
SVG = OUT / "plate_226x106_drawing.svg"
W, H = 1680, 1188
INK = "#17212b"
THIN = "#53616e"
DIM = "#175d8c"
ACCENT = "#9c5b16"
RECESS = "#dceef5"
BOSS = "#f6dfbd"
RIM = "#eee7dc"


def attrs(**kw):
    return " ".join(f'{k.replace("_", "-")}="{escape(str(v))}"' for k, v in kw.items())


def line(x1, y1, x2, y2, stroke=INK, width=2, dash=None, extra=""):
    a = dict(x1=x1, y1=y1, x2=x2, y2=y2, stroke=stroke, stroke_width=width)
    if dash:
        a["stroke_dasharray"] = dash
    return f"<line {attrs(**a)} {extra}/>"


def rect(x, y, w, h, fill="none", stroke=INK, width=2, rx=0, dash=None, extra=""):
    a = dict(x=x, y=y, width=w, height=h, fill=fill, stroke=stroke, stroke_width=width)
    if rx:
        a["rx"] = rx
    if dash:
        a["stroke_dasharray"] = dash
    return f"<rect {attrs(**a)} {extra}/>"


def path(d, fill="none", stroke=INK, width=2, dash=None, extra=""):
    a = dict(d=d, fill=fill, stroke=stroke, stroke_width=width)
    if dash:
        a["stroke_dasharray"] = dash
    return f"<path {attrs(**a)} {extra}/>"


def text(x, y, value, size=22, fill=INK, anchor="start", weight="400", rotate=None, extra=""):
    a = dict(x=x, y=y, fill=fill, font_size=size, text_anchor=anchor,
             font_family="DejaVu Sans, Arial, sans-serif", font_weight=weight)
    if rotate is not None:
        a["transform"] = f"rotate({rotate} {x} {y})"
    return (f"<text {attrs(**a)} {extra} style=\"paint-order:stroke;stroke:#fff;"
            f"stroke-width:3px;stroke-linejoin:round\">{escape(value)}</text>")


def rounded_rect_path(x, y, w, h, r):
    return (f"M {x+r},{y} H {x+w-r} A {r},{r} 0 0 1 {x+w},{y+r} "
            f"V {y+h-r} A {r},{r} 0 0 1 {x+w-r},{y+h} H {x+r} "
            f"A {r},{r} 0 0 1 {x},{y+h-r} V {y+r} A {r},{r} 0 0 1 {x+r},{y} Z")


def dim_h(x1, x2, y, label, y_feature=None, color=DIM, size=21):
    out = []
    if y_feature is not None:
        out.append(line(x1, y_feature, x1, y + (7 if y > y_feature else -7), THIN, 1.2))
        out.append(line(x2, y_feature, x2, y + (7 if y > y_feature else -7), THIN, 1.2))
    out.append(line(x1, y, x2, y, color, 1.5,
                    extra='marker-start="url(#arrow)" marker-end="url(#arrow)"'))
    out.append(text((x1+x2)/2, y-8, label, size, color, "middle", "600"))
    return out


def dim_v(x, y1, y2, label, x_feature=None, color=DIM, size=21):
    out = []
    if x_feature is not None:
        out.append(line(x_feature, y1, x + (7 if x > x_feature else -7), y1, THIN, 1.2))
        out.append(line(x_feature, y2, x + (7 if x > x_feature else -7), y2, THIN, 1.2))
    out.append(line(x, y1, x, y2, color, 1.5,
                    extra='marker-start="url(#arrow)" marker-end="url(#arrow)"'))
    out.append(text(x-9, (y1+y2)/2, label, size, color, "middle", "600", rotate=-90))
    return out


def leader(x1, y1, x2, y2, label, tx, ty, color=DIM, size=20, anchor="start"):
    return [
        line(x1, y1, x2, y2, color, 1.5, extra='marker-start="url(#arrow)"'),
        line(x2, y2, tx + (-8 if anchor == "start" else 8), ty-6, color, 1.5),
        text(tx, ty, label, size, color, anchor, "500"),
    ]


def section_polygon(points, scale_x, scale_y, ox, base_y):
    return "M " + " L ".join(
        f"{ox + x*scale_x:.2f},{base_y-y*scale_y:.2f}" for x, y in points) + " Z"


def main():
    a = []
    add = a.append
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}">')
    add('<defs>')
    add('<marker id="arrow" viewBox="0 0 10 10" refX="5" refY="5" '
        'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        '<path d="M 0 0 L 10 5 L 0 10 z" fill="#175d8c"/></marker>')
    add('<pattern id="hatch" width="10" height="10" patternUnits="userSpaceOnUse" '
        'patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="10" '
        'stroke="#53616e" stroke-width="1.1"/></pattern>')
    add('</defs>')
    add(rect(0, 0, W, H, fill="#ffffff", stroke="none", width=0))
    add(rect(28, 28, W-56, H-56, stroke=INK, width=3))
    add(rect(38, 38, W-76, H-76, stroke=THIN, width=1))

    add(text(62, 78, "ПЛАСТИНА С БОРТИКОМ И ЦЕНТРАЛЬНЫМ ВЫСТУПОМ", 30, INK, weight="700"))
    add(text(62, 108, "Чертёж · размеры в миллиметрах · без 3D-модели", 20, THIN))
    add(text(W-62, 78, "PL-226-106-01", 24, INK, "end", "700"))
    add(text(W-62, 108, "Лист A3 · масштаб 1:1", 20, THIN, "end"))

    # ------------------------- TOP VIEW -------------------------
    s = 4.0
    ox, oy = 150.0, 154.0
    outer = (226.0, 106.0)
    rim = 4.0
    rec_long, rec_short = 10.0, 6.0
    boss = (207.0, 82.0)
    x_out, y_out = ox, oy
    x_rim = ox + rim*s
    y_rim = oy + rim*s
    w_rim, h_rim = outer[0]-2*rim, outer[1]-2*rim
    x_land = ox + (rim+rec_short)*s
    y_land = oy + (rim+rec_long)*s
    w_land = outer[0]-2*(rim+rec_short)
    h_land = outer[1]-2*(rim+rec_long)
    x_boss = ox + (outer[0]-boss[0])/2*s
    y_boss = oy + (outer[1]-boss[1])/2*s
    w_boss, h_boss = boss[0]*s, boss[1]*s

    add(text(ox+outer[0]*s, 600, "ВИД СВЕРХУ · СТОРОНА УГЛУБЛЕНИЯ", 18, INK, "end", "700"))
    # Base, rim and recessed frame.
    add(path(rounded_rect_path(x_out, y_out, outer[0]*s, outer[1]*s, 24), fill="#faf9f6"))
    add(path(rounded_rect_path(x_out, y_out, outer[0]*s, outer[1]*s, 24)
             + " " + rounded_rect_path(x_rim, y_rim, w_rim*s, h_rim*s, 8),
             fill=RIM, stroke="none", width=0, extra='fill-rule="evenodd"'))
    add(path(rounded_rect_path(x_rim, y_rim, w_rim*s, h_rim*s, 8)
             + " " + rounded_rect_path(x_land, y_land, w_land*s, h_land*s, 3),
             fill=RECESS, stroke="none", width=0, extra='fill-rule="evenodd"'))
    # The 1 mm chamfer is shown by a thin inset line on the top perimeter.
    add(path(rounded_rect_path(x_out+4, y_out+4, outer[0]*s-8, outer[1]*s-8, 20),
             stroke=THIN, width=1.2))
    add(path(rounded_rect_path(x_rim, y_rim, w_rim*s, h_rim*s, 8), stroke=INK, width=2))
    add(path(rounded_rect_path(x_land, y_land, w_land*s, h_land*s, 3),
             stroke=THIN, width=1.4, dash="9 6"))
    add(rect(x_boss, y_boss, w_boss, h_boss, fill=BOSS, stroke=ACCENT, width=3))
    # Center marks.
    cx, cy = ox+outer[0]*s/2, oy+outer[1]*s/2
    add(line(cx, oy-24, cx, oy+outer[1]*s+24, THIN, 1.2, dash="18 7 4 7"))
    add(line(ox-24, cy, ox+outer[0]*s+24, cy, THIN, 1.2, dash="18 7 4 7"))
    add(text(cx+12, cy-12, "ЦЕНТР", 16, THIN))

    # Overall and boss dimensions.
    a.extend(dim_h(ox, ox+outer[0]*s, 642, "226", oy+outer[1]*s))
    a.extend(dim_v(92, oy, oy+outer[1]*s, "106", ox))
    a.extend(dim_h(x_boss, x_boss+w_boss, 132, "207 · ВЫСТУП", y_boss))
    a.extend(dim_v(1102, y_boss, y_boss+h_boss, "82 · ВЫСТУП", x_boss+w_boss))
    # Local rim/recess dimensions on the left and top.
    a.extend(dim_h(ox, x_rim, 608, "4 · БОРТИК", oy+outer[1]*s))
    a.extend(dim_h(x_rim, x_land, 688, "6 · УГЛУБЛЕНИЕ", oy+outer[1]*s))
    a.extend(dim_v(62, oy, y_rim, "4", ox))
    a.extend(dim_v(1140, y_rim, y_land, "10 · УГЛУБЛЕНИЕ", ox+outer[0]*s))
    a.extend(leader(1033, 166, 1007, 178, "R6 · ФАССКА 1×45°", 1000, 198, ACCENT, 17, "end"))

    # ------------------------- SECTION A-A -------------------------
    add(text(150, 714, "РАЗРЕЗ A–A · ПО ДЛИНЕ · ТОЛЩИНЫ В ТОМ ЖЕ МАСШТАБЕ", 22, INK, weight="700"))
    base_y = 830.0
    # bottom at 0; top profile follows the recess and the centred boss.
    sec_a = [(-113,0),(-113,4),(-112,5),(-109,5),(-109,3),(-103.5,3),
             (-103.5,8),(103.5,8),(103.5,3),(109,3),(109,5),(112,5),
             (113,4),(113,0)]
    acx = ox + 113*s
    d = section_polygon(sec_a, s, s, acx, base_y)
    add(path(d, fill="url(#hatch)", stroke=INK, width=2.4))
    add(line(ox-20, base_y, ox+226*s+20, base_y, INK, 2))
    # A-A thickness dimensions, stacked to the left of the section.
    a.extend(dim_v(92, base_y-5*s, base_y, "5", ox))
    a.extend(dim_v(58, base_y-3*s, base_y, "3", acx-109*s))
    a.extend(dim_v(1090, base_y-8*s, base_y, "8 · ВЫСТУП", acx+103.5*s))
    add(text(acx+113*s, base_y+34, "226 · ГАБАРИТ", 18, THIN, "end"))
    add(text(acx-109*s+8, base_y-3*s-9, "ДНО УГЛУБЛЕНИЯ", 16, THIN))
    add(text(acx+103.5*s, base_y-8*s-10, "ВЕРХ ВЫСТУПА", 16, ACCENT, "end"))
    add(text(acx-113*s+6, base_y-5*s-30, "БОРТИК ШИРИНОЙ 4", 16, THIN))

    # ------------------------- SECTION B-B -------------------------
    bx = 1190.0
    add(text(bx, 714, "РАЗРЕЗ B–B · ПО ШИРИНЕ", 22, INK, weight="700"))
    sec_b = [(-53,0),(-53,4),(-52,5),(-39,5),(-39,3),(-41,3),
             (-41,8),(41,8),(41,3),(39,3),(39,5),(52,5),
             (53,4),(53,0)]
    db = section_polygon(sec_b, s, s, bx+53*s, base_y)
    add(path(db, fill="url(#hatch)", stroke=INK, width=2.4))
    add(line(bx-15, base_y, bx+106*s+15, base_y, INK, 2))
    a.extend(dim_h(bx, bx+106*s, 870, "106", base_y))
    a.extend(dim_v(bx-42, base_y-8*s, base_y, "8", bx))
    add(text(bx+53*s, base_y-8*s-10, "ВЫСТУП 82", 17, ACCENT, "middle"))
    add(text(bx+53*s, base_y+58, "УГЛУБЛЕНИЕ 10 ОТ БОРТИКА С КАЖДОЙ СТОРОНЫ", 16, THIN, "middle"))

    # ------------------------- NOTES / TITLE BLOCK -------------------------
    add(line(55, 920, 1070, 920, THIN, 1.2))
    add(text(62, 952, "ПРИМЕЧАНИЯ", 21, INK, weight="700"))
    notes = [
        "1. Габарит пластины: 226 × 106 мм. Все размеры — в миллиметрах.",
        "2. Допущение: наружные углы R6; фаска 1×45° по верхней наружной кромке.",
        "3. Допущение: выступ 207 × 82 мм — со стороны углубления, по центру.",
        "4. Допущение: 8 мм — общая толщина выступа от нижней базы, то есть на 5 мм выше дна углубления.",
        "5. Выступ заходит на дно углубления: 0,5 мм на сторону по длине и 2 мм на сторону по ширине.",
        "6. Неуказанные допуски и материал — по согласованию.",
    ]
    for i, note in enumerate(notes):
        add(text(66, 978+i*28, note, 17, ACCENT if i in (1, 2, 3, 4) else INK))

    tx, ty, tw, th = 1100, 920, 540, 228
    add(rect(tx, ty, tw, th, stroke=INK, width=2))
    add(line(tx, ty+64, tx+tw, ty+64, INK, 1.5))
    add(line(tx, ty+128, tx+tw, ty+128, INK, 1.5))
    add(line(tx+330, ty+128, tx+330, ty+th, INK, 1.5))
    add(text(tx+18, ty+39, "ПЛАСТИНА 226 × 106", 24, INK, weight="700"))
    add(text(tx+18, ty+93, "Материал: не задан", 20, THIN))
    add(text(tx+18, ty+118, "Масса: не рассчитывалась", 18, THIN))
    add(text(tx+18, ty+159, "Разработал", 17, THIN))
    add(text(tx+18, ty+194, "Arena · Agent Mode", 20, INK))
    add(text(tx+348, ty+159, "Лист", 17, THIN))
    add(text(tx+348, ty+197, "1 / 1", 24, INK, weight="700"))
    add(text(tx+18, ty+220, "Формат A3 · 420 × 297 мм", 16, THIN))

    add('</svg>')
    SVG.write_text("\n".join(a), encoding="utf-8")
    print(SVG)


if __name__ == "__main__":
    main()
