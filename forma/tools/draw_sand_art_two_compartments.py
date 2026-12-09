#!/usr/bin/env python3
"""Two different faces and two sealed sand compartments, drawn as SVG.

Top module: autumn scene and yellow sand.
Bottom module: sakura scene and pink sand.
Each module has its own perforated diaphragm. A solid wall between the
modules prevents any exchange of sand. This is a concept drawing, not CAD.
"""
from pathlib import Path
import math
import random

OUT = Path(__file__).resolve().parents[1] / "examples" / "sand_art_turner" / "concepts"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1900, 1460
INK = "#382d29"
BROWN = "#4c352b"
CX = 430
TOP_Y, BOTTOM_Y, FR = 440, 1055, 280
rng = random.Random(20261021)
parts = []


def add(s=""):
    parts.append(s)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, value, size=20, fill=INK, anchor="middle", weight="400", family="DejaVu Sans", spacing=None, transform=None):
    extra = f' letter-spacing="{spacing}"' if spacing is not None else ""
    tr = f' transform="{transform}"' if transform else ""
    add(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}"{extra}{tr}>{esc(value)}</text>')


def path(d, fill="none", stroke=INK, sw=1, opacity=1, extra=""):
    add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" opacity="{opacity}" {extra}/>')


def use(href, x, y, scale=1, rotate=0, opacity=1):
    add(f'<use href="#{href}" transform="translate({x:.2f} {y:.2f}) rotate({rotate:.2f}) scale({scale:.3f})" opacity="{opacity}"/>')


add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
add('''<defs>
  <radialGradient id="paper" cx="48%" cy="30%" r="80%">
    <stop offset="0" stop-color="#fffdf8"/><stop offset="1" stop-color="#ece3d4"/>
  </radialGradient>
  <radialGradient id="autumnSky" cx="43%" cy="30%" r="80%">
    <stop offset="0" stop-color="#fff4cf"/><stop offset="0.7" stop-color="#f1d793"/><stop offset="1" stop-color="#d9b362"/>
  </radialGradient>
  <radialGradient id="sakuraSky" cx="42%" cy="28%" r="82%">
    <stop offset="0" stop-color="#fff0f3"/><stop offset="0.7" stop-color="#f1c6d2"/><stop offset="1" stop-color="#d894aa"/>
  </radialGradient>
  <linearGradient id="yellowSand" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#f7db78"/><stop offset="1" stop-color="#c88927"/>
  </linearGradient>
  <linearGradient id="pinkSand" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#f2b7c9"/><stop offset="1" stop-color="#b85c7c"/>
  </linearGradient>
  <filter id="shadow" x="-30%" y="-30%" width="170%" height="180%">
    <feGaussianBlur stdDeviation="13"/>
  </filter>
  <clipPath id="faceClip"><circle r="280"/></clipPath>
  <g id="leaf">
    <path d="M 0 -13 C 10 -9 12 1 0 14 C -12 1 -10 -9 0 -13 Z"/>
    <path d="M 0 -8 L 0 11 M 0 -2 L 5 2 M 0 3 L -5 6" fill="none" stroke-width="0.8" opacity="0.6"/>
  </g>
  <g id="petalShape">
    <path d="M 0 -4 C -7 -7 -8 -16 0 -20 C 8 -16 7 -7 0 -4 Z"/>
    <path d="M 0 -7 L 0 -16" fill="none" stroke-width="0.6" opacity="0.45"/>
  </g>
  <g id="blossom">
    <use href="#petalShape"/><use href="#petalShape" transform="rotate(72)"/>
    <use href="#petalShape" transform="rotate(144)"/><use href="#petalShape" transform="rotate(216)"/>
    <use href="#petalShape" transform="rotate(288)"/>
    <circle r="4.2" fill="#f0c76d" stroke="#9c5e4d" stroke-width="0.8"/>
    <circle cx="-1.2" cy="-1.2" r="1.1" fill="#fff0b0" stroke="none"/>
  </g>
</defs>''')
add(f'<rect width="{W}" height="{H}" fill="url(#paper)"/>')
for _ in range(400):
    x,y=rng.uniform(0,W),rng.uniform(0,H)
    add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rng.uniform(.3,1):.2f}" fill="#745e49" opacity="{rng.uniform(.02,.055):.3f}"/>')

text(950,68,"ДВЕ СТОРОНЫ · ДВА ЗАКРЫТЫХ ОТСЕКА",42,weight="700",family="DejaVu Serif",spacing=2)
text(950,108,"Сверху осень и жёлтый песок · снизу сакура и розовый песок · между отсеками глухая стенка",21,fill="#6a584b")
text(CX,139,"ВЕРХНЯЯ СТОРОНА · ОСЕНЬ",24,weight="700",spacing=1)
text(CX,760,"НИЖНЯЯ СТОРОНА · САКУРА",24,weight="700",spacing=1)
text(1300,139,"РАЗРЕЗ ПО ТОЛЩИНЕ · ПРИНЦИП, НЕ CAD",22,weight="700",spacing=1)


def rim(y, fill_id):
    add(f'<g transform="translate({CX} {y})">')
    add(f'<ellipse cx="7" cy="17" rx="290" ry="284" fill="#674b39" opacity="0.17" filter="url(#shadow)"/>')
    add(f'<circle r="{FR+10}" fill="#886947" stroke="#3d3128" stroke-width="3"/>')
    add(f'<circle r="{FR+5}" fill="none" stroke="#e0c694" stroke-width="2"/>')
    add(f'<circle r="{FR}" fill="url(#{fill_id})" stroke="{INK}" stroke-width="3"/>')


def hole_group(x,y,scale=1,dark="#30251f"):
    add(f'<g transform="translate({x} {y}) scale({scale})">')
    add('<rect x="-48" y="-19" width="96" height="38" rx="18" fill="#6a503c" stroke="#33261f" stroke-width="2" opacity="0.94"/>')
    for dx in (-29,-14,0,14,29):
        add(f'<ellipse cx="{dx}" cy="0" rx="4.2" ry="9" fill="{dark}" stroke="#ead3a4" stroke-width="1"/>')
    add('</g>')


def sand_stream(d, color, width=4.5, opacity=.75, dash="2 14"):
    path(d,stroke=color,sw=width,opacity=opacity,extra=f'stroke-linecap="round" stroke-dasharray="{dash}"')


def autumn_tree():
    # Roots and trunk.
    path("M 0 246 C -32 202 -80 194 -124 157 M 0 246 C 36 202 84 196 128 156 M -8 251 C -54 246 -90 270 -127 297 M 12 252 C 58 246 92 270 132 296 M -64 206 C -73 172 -65 144 -48 120 M 69 204 C 78 171 70 144 52 120",
         stroke="#60412e",sw=9,extra='stroke-linecap="round"')
    path("M -20 257 C -32 208 -5 171 -5 123 C -5 72 -29 31 -18 -20 C -8 -67 12 -104 7 -153 C 3 -197 12 -228 2 -260 L 22 -258 C 17 -207 31 -169 25 -121 C 19 -72 2 -37 3 -1 C -2 43 19 82 17 128 C 15 181 5 220 20 257 Z",
         fill="#513728",stroke="#38261e",sw=2)
    path("M -1 246 C -10 200 12 163 8 115 C 3 65 -14 26 -6 -19 C 2 -60 18 -101 15 -145 C 12 -186 15 -219 12 -245",
         stroke="#927052",sw=3,opacity=.7,extra='stroke-linecap="round"')
    # Wide autumn boughs.
    for d,sw in [
        ("M 1 111 C -46 68 -94 23 -139 -39 C -177 -91 -215 -116 -256 -132",15),
        ("M 5 70 C 56 31 99 -17 130 -70 C 161 -122 198 -146 238 -165",14),
        ("M 0 -17 C -38 -67 -52 -116 -42 -168 C -35 -208 -19 -235 -9 -262",10),
        ("M 13 -101 C 51 -135 62 -177 51 -220 C 44 -249 31 -271 23 -292",8),
        ("M -82 23 C -115 -1 -137 -29 -153 -66",7),
        ("M -140 -40 C -124 -83 -132 -119 -155 -151",7),
        ("M -207 -123 C -234 -103 -259 -109 -281 -130",6),
        ("M 74 -3 C 105 -23 132 -24 160 -12",7),
        ("M 131 -72 C 115 -113 125 -150 146 -178",7),
        ("M 193 -142 C 220 -122 246 -127 270 -148",6),
        ("M -29 -130 C -64 -141 -84 -166 -98 -198",6),
        ("M 38 -177 C 70 -183 89 -204 101 -234",5),
    ]:
        path(d,stroke="#513728",sw=sw,extra='stroke-linecap="round"')
    for d in ["M -256 -132 L -275 -169 M -234 -121 L -225 -162 M 238 -165 L 256 -202 M 215 -153 L 229 -188 M -9 -262 L -29 -288 M 23 -292 L 43 -313 M -98 -198 L -126 -215 M 101 -234 L 125 -245"]:
        path(d,stroke="#684733",sw=2.4,extra='stroke-linecap="round"')


def draw_autumn():
    rim(TOP_Y,"autumnSky")
    add('<g clip-path="url(#faceClip)">')
    # Soft leaf-cloud masses; there are no colour zones on this face.
    for x,y,rx,ry,op in [(-190,-142,118,91,.2),(-67,-221,112,83,.23),(93,-226,123,88,.2),(218,-135,94,91,.18),(0,-123,151,96,.13)]:
        add(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="#b87923" opacity="{op}"/>')
    # Moon.
    add('<path d="M 190 -211 A 37 37 0 1 0 219 -157 A 31 31 0 1 1 190 -211 Z" fill="#fff4cf" stroke="#9d7c45" stroke-width="1.5" opacity="0.92"/>')
    autumn_tree()
    sites=[(-256,-132),(-275,-169),(-225,-162),(-181,-125),(-153,-66),(-124,-83),(-82,23),(-42,-168),(-73,-199),(-9,-262),(-29,-288),(14,-274),(23,-292),(43,-313),(51,-220),(78,-264),(101,-234),(130,-70),(160,-12),(193,-142),(229,-188),(256,-202),(146,-178),(115,-113),(74,-3),(-29,-130),(-67,-149),(38,-177),(91,-220)]
    colors=["#d89224","#e7ac31","#f2c64e","#c87d21","#eab43b"]
    for x,y in sites:
        for _ in range(4):
            a=rng.uniform(0,math.tau); rr=rng.uniform(3,33)
            lx=x+math.cos(a)*rr; ly=y+math.sin(a)*rr*.72
            if lx*lx+ly*ly < 265**2:
                add(f'<g transform="translate({lx:.1f} {ly:.1f}) rotate({rng.uniform(-180,180):.1f}) scale({rng.uniform(.68,1.2):.2f})" fill="{rng.choice(colors)}" stroke="#82531c" stroke-width="0.8"><use href="#leaf"/></g>')
    # Yellow sand passes through the central holes only.
    hole_group(0,-88,.9)
    sand_stream("M -23 -108 C -44 -57 -14 -4 -36 51 C -51 88 -35 122 -25 163", "#a76c17",5)
    sand_stream("M 23 -108 C 43 -60 15 -7 36 48 C 52 87 34 121 25 163", "#a76c17",5)
    sand_stream("M 0 -107 C -10 -59 10 -16 0 35 C -7 75 5 116 0 161", "#bd7e1b",3.5,dash="2 12")
    for x,y,rot,sc in [(-45,-38,25,.75),(-25,24,-38,.65),(-39,83,56,.7),(39,-32,-28,.7),(28,34,42,.62),(37,94,-48,.7),(-14,127,70,.56),(17,137,-63,.58)]:
        add(f'<g transform="translate({x} {y}) rotate({rot}) scale({sc})" fill="#dda02c" stroke="#82531c" stroke-width="1"><use href="#leaf"/></g>')
    # Yellow dune at the root line, still inside the same sealed yellow module.
    add('<path d="M -280 219 C -231 187 -184 202 -139 226 C -86 254 -43 237 0 253 C 47 232 91 253 142 225 C 190 200 235 186 280 218 L 280 280 L -280 280 Z" fill="url(#yellowSand)" opacity="0.96"/>')
    add('<path d="M -240 229 C -170 238 -114 270 0 266 C 112 270 176 235 242 226" fill="none" stroke="#ffe8a0" stroke-width="2.2" opacity="0.65"/>')
    # Sleeping fox, a quiet autumn detail.
    add('<g transform="translate(-152 194) rotate(-8)"><path d="M -44 5 C -37 -25 12 -37 42 -12 C 60 -1 50 19 23 24 C -2 31 -33 23 -44 5 Z" fill="#a85f2d" stroke="#5c3824" stroke-width="2"/><path d="M 29 -13 L 40 -37 L 51 -16 M 4 -29 L 12 -48 L 23 -32" fill="#a85f2d" stroke="#5c3824" stroke-width="2"/><path d="M -37 4 C -70 -9 -78 19 -46 28 C -65 42 -30 48 -8 31" fill="#d3934b" stroke="#5c3824" stroke-width="2"/><path d="M 31 -5 Q 39 0 47 -5 M 15 7 Q 20 12 25 8" fill="none" stroke="#382820" stroke-width="2" stroke-linecap="round"/></g>')
    add('</g>')
    add(f'<circle r="{FR}" fill="none" stroke="#fff3cf" stroke-width="4" opacity="0.45"/>')
    add('</g>')


def sakura_tree():
    path("M -2 246 C -40 206 -83 195 -126 161 M 4 246 C 42 205 84 196 130 161 M -8 251 C -56 248 -95 272 -133 299 M 12 251 C 60 246 96 272 136 298 M -68 207 C -79 175 -69 148 -51 121 M 72 205 C 82 172 72 146 55 120",
         stroke="#5d4137",sw=9,extra='stroke-linecap="round"')
    path("M -21 257 C -23 211 -4 176 -1 129 C 3 78 -17 45 -8 -4 C 1 -54 20 -89 15 -138 C 10 -188 15 -225 7 -264 L 25 -263 C 23 -216 33 -177 27 -133 C 20 -83 4 -46 9 0 C 14 45 28 82 24 128 C 20 178 8 220 21 257 Z",
         fill="#50362f",stroke="#35251f",sw=2)
    path("M 0 244 C -7 197 13 162 11 116 C 8 71 -7 32 2 -12 C 10 -51 23 -90 19 -133 C 15 -180 20 -219 16 -249",
         stroke="#8c6858",sw=3,opacity=.7,extra='stroke-linecap="round"')
    for d,sw in [
        ("M 2 113 C -48 73 -93 33 -137 -28 C -176 -82 -211 -119 -254 -144",14),
        ("M 7 75 C 54 39 94 -4 126 -57 C 158 -110 193 -142 234 -168",13),
        ("M 1 -13 C -34 -66 -47 -115 -37 -166 C -30 -207 -16 -235 -8 -264",10),
        ("M 15 -98 C 49 -132 61 -171 53 -213 C 48 -244 36 -270 28 -294",8),
        ("M -76 32 C -109 7 -132 -20 -150 -59",7),
        ("M -136 -29 C -120 -75 -128 -114 -151 -148",7),
        ("M -207 -116 C -233 -99 -259 -107 -280 -130",6),
        ("M 69 5 C 101 -16 128 -22 157 -13",7),
        ("M 126 -58 C 111 -102 121 -139 142 -173",7),
        ("M 189 -138 C 216 -119 244 -125 267 -146",6),
        ("M -26 -127 C -61 -139 -82 -163 -96 -195",6),
        ("M 39 -174 C 70 -181 90 -202 103 -232",5),
    ]:
        path(d,stroke="#50362f",sw=sw,extra='stroke-linecap="round"')
    for d in ["M -254 -144 L -273 -181 M -231 -132 L -224 -171 M 234 -168 L 254 -204 M 210 -155 L 225 -192 M -8 -264 L -28 -291 M 28 -294 L 47 -315 M -96 -195 L -125 -213 M 103 -232 L 128 -244"]:
        path(d,stroke="#715047",sw=2.4,extra='stroke-linecap="round"')


def draw_sakura():
    rim(BOTTOM_Y,"sakuraSky")
    add('<g clip-path="url(#faceClip)">')
    for x,y,rx,ry,op in [(-190,-142,118,91,.12),(-67,-221,112,83,.15),(93,-226,123,88,.13),(218,-135,94,91,.12),(0,-123,151,96,.1)]:
        add(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="#b85f7f" opacity="{op}"/>')
    # Pale sun, deliberately not yellow: pink is the only sand colour here.
    add('<circle cx="207" cy="-185" r="38" fill="#fff4f4" stroke="#b88796" stroke-width="1.5" opacity="0.9"/>')
    add('<circle cx="207" cy="-185" r="29" fill="none" stroke="#d6a7b5" stroke-width="1" stroke-dasharray="2 7"/>')
    sakura_tree()
    sites=[(-254,-144),(-273,-181),(-224,-171),(-179,-132),(-150,-59),(-120,-75),(-76,32),(-37,-166),(-69,-197),(-8,-264),(-28,-291),(15,-275),(28,-294),(47,-315),(53,-213),(79,-264),(103,-232),(126,-57),(157,-13),(189,-138),(225,-192),(254,-204),(142,-173),(111,-102),(69,5),(-26,-127),(-64,-151),(39,-174),(93,-217)]
    for x,y in sites:
        for _ in range(3):
            a=rng.uniform(0,math.tau); rr=rng.uniform(4,31)
            bx=x+math.cos(a)*rr; by=y+math.sin(a)*rr*.72
            if bx*bx+by*by < 266**2:
                add(f'<use href="#blossom" transform="translate({bx:.1f} {by:.1f}) rotate({rng.uniform(-35,35):.1f}) scale({rng.uniform(.64,1.04):.2f})" fill="#e891ac" stroke="#9b4c65" stroke-width="1" opacity="{rng.uniform(.84,1):.2f}"/>')
    hole_group(0,-88,.9,dark="#351f29")
    sand_stream("M -23 -108 C -44 -57 -14 -4 -36 51 C -51 88 -35 122 -25 163", "#9b4161",5)
    sand_stream("M 23 -108 C 43 -60 15 -7 36 48 C 52 87 34 121 25 163", "#9b4161",5)
    sand_stream("M 0 -107 C -10 -59 10 -16 0 35 C -7 75 5 116 0 161", "#ad4c6c",3.5,dash="2 12")
    for x,y,rot,sc in [(-47,-40,25,.68),(-26,21,-38,.6),(-39,82,56,.64),(40,-34,-28,.65),(28,32,42,.58),(37,92,-48,.62),(-14,127,70,.52),(17,137,-63,.53)]:
        add(f'<g transform="translate({x} {y}) rotate({rot}) scale({sc})" fill="#df87a5" stroke="#99455f" stroke-width="1"><use href="#petalShape" opacity="0.92"/></g>')
    add('<path d="M -280 219 C -231 187 -184 202 -139 226 C -86 254 -43 237 0 253 C 47 232 91 253 142 225 C 190 200 235 186 280 218 L 280 280 L -280 280 Z" fill="url(#pinkSand)" opacity="0.96"/>')
    add('<path d="M -240 229 C -170 238 -114 270 0 266 C 112 270 176 235 242 226" fill="none" stroke="#ffd4df" stroke-width="2.2" opacity="0.65"/>')
    # A few grounded petals.
    for x,y,rot in [(-170,215,25),(-105,239,-35),(104,236,40),(173,211,-20),(44,251,70)]:
        add(f'<g transform="translate({x} {y}) rotate({rot}) scale(.55)" fill="#e6a0b7" stroke="#9c526b" stroke-width="1"><use href="#petalShape"/></g>')
    add('</g>')
    add(f'<circle r="{FR}" fill="none" stroke="#fff0f4" stroke-width="4" opacity="0.5"/>')
    add('</g>')


draw_autumn()
draw_sakura()
text(CX,1397,"Жёлтый песок и опавшие листья — только в верхнем отсеке",18,fill="#6a503c")
text(CX,1425,"Розовый песок и лепестки — только в нижнем отсеке",18,fill="#6a503c")

# Vertical section: two independently sealed hourglass-like modules.
add('<g id="section">')
add('<rect x="1044" y="191" width="512" height="1104" rx="58" fill="#6d513c" opacity="0.16" filter="url(#shadow)"/>')
add('<rect x="1050" y="185" width="500" height="1100" rx="55" fill="#f7e6b3" stroke="#3b3028" stroke-width="4"/>')
add('<path d="M 1052 735 H 1548 L 1548 1230 Q 1548 1283 1495 1283 H 1105 Q 1052 1283 1052 1230 Z" fill="#f0c5d2"/>')
add('<path d="M 1052 735 H 1548 V 1230 Q 1548 1283 1495 1283 H 1105 Q 1052 1283 1052 1230 Z" fill="none" stroke="#3b3028" stroke-width="3"/>')
# Outer transparent windows.
add('<rect x="1070" y="205" width="460" height="16" rx="8" fill="#dff2f1" stroke="#6c8585" stroke-width="2"/>')
add('<rect x="1070" y="1259" width="460" height="16" rx="8" fill="#dff2f1" stroke="#6c8585" stroke-width="2"/>')
add('<path d="M 1085 211 H 1515 M 1085 1265 H 1515" stroke="#ffffff" stroke-width="3" opacity="0.8"/>')
# Autumn relief near the top window.
add('<g transform="translate(1300 270)"><path d="M -78 45 L -38 -18 L -12 16 L 20 -48 L 49 7 L 83 -23 L 112 45 Z" fill="#8b6839" stroke="#493726" stroke-width="2"/><path d="M 0 48 V -54 M 0 -16 L -25 -37 M 0 -26 L 28 -48" stroke="#513728" stroke-width="9" stroke-linecap="round"/><circle cx="-32" cy="-39" r="24" fill="#d6a137"/><circle cx="26" cy="-52" r="27" fill="#e1b447"/><circle cx="0" cy="-73" r="26" fill="#c98b2b"/></g>')
# Sakura relief near the bottom window.
add('<g transform="translate(1300 1205) scale(1 -1)"><path d="M -78 45 L -38 -18 L -12 16 L 20 -48 L 49 7 L 83 -23 L 112 45 Z" fill="#98707a" stroke="#4b3437" stroke-width="2"/><path d="M 0 48 V -54 M 0 -16 L -25 -37 M 0 -26 L 28 -48" stroke="#553933" stroke-width="9" stroke-linecap="round"/><circle cx="-32" cy="-39" r="24" fill="#d78ca7"/><circle cx="26" cy="-52" r="27" fill="#e39ab4"/><circle cx="0" cy="-73" r="26" fill="#cb7796"/></g>')
# Yellow module sand, upper and lower bulbs.
add('<path d="M 1100 451 C 1160 432 1215 438 1256 457 C 1300 435 1354 433 1400 451 C 1445 432 1483 438 1500 451 L 1500 481 H 1100 Z" fill="url(#yellowSand)" opacity="0.78"/>')
add('<path d="M 1100 663 C 1162 626 1216 638 1261 661 C 1306 631 1355 635 1400 661 C 1447 635 1483 639 1500 658 L 1500 714 H 1100 Z" fill="url(#yellowSand)"/>')
# Pink module sand, upper and lower bulbs.
add('<path d="M 1100 944 C 1160 925 1215 932 1256 951 C 1300 928 1354 927 1400 944 C 1445 925 1483 932 1500 944 L 1500 975 H 1100 Z" fill="url(#pinkSand)" opacity="0.75"/>')
add('<path d="M 1100 1163 C 1162 1126 1216 1138 1261 1161 C 1306 1131 1355 1135 1400 1161 C 1447 1135 1483 1139 1500 1158 L 1500 1214 H 1100 Z" fill="url(#pinkSand)"/>')
# Perforated diaphragms, each central hole group belongs to its own colour.
for y,label in [(510,"yellow"),(1000,"pink")]:
    add(f'<path d="M 1070 {y} H 1218 M 1382 {y} H 1530" stroke="#4b3a2e" stroke-width="14" stroke-linecap="round"/>')
    add(f'<path d="M 1070 {y-4} H 1218 M 1382 {y-4} H 1530" stroke="#d2b48a" stroke-width="2" opacity="0.75"/>')
    add(f'<rect x="1218" y="{y-12}" width="164" height="24" rx="12" fill="#5e4637" stroke="#33271f" stroke-width="2"/>')
    for x in (1240,1264,1288,1312,1336,1360):
        add(f'<ellipse cx="{x}" cy="{y}" rx="6" ry="11" fill="#211914" stroke="#ead3a4" stroke-width="1.3"/>')
# Streams through the holes, visibly stopping before the opposite module.
for y0,y1,y2,color in [(446,524,650,"#b1781d"),(936,1014,1150,"#a84969")]:
    for dx in (-48,-24,0,24,48):
        path(f"M {1300+dx} {y0} C {1300+dx-10} {y0+28} {1300+dx+8} {y1-18} {1300+dx} {y1}",
             stroke=color,sw=4,opacity=.78,extra='stroke-linecap="round" stroke-dasharray="3 10"')
        path(f"M {1300+dx} {y1+15} C {1300+dx+15} {y1+52} {1300+dx-12} {y2-30} {1300+dx} {y2}",
             stroke=color,sw=4.5,opacity=.82,extra='stroke-linecap="round" stroke-dasharray="3 11"')
    add(f'<path d="M 1290 {y2-18} L 1300 {y2-4} L 1310 {y2-18}" fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round"/>')
# Solid shared wall: the important no-mixing barrier.
add('<rect x="1060" y="724" width="480" height="32" fill="#5b463a" stroke="#30251f" stroke-width="2"/>')
add('<path d="M 1070 728 L 1540 752 M 1070 752 L 1540 728" stroke="#c39b72" stroke-width="1.2" opacity="0.38"/>')
for x in range(1075,1540,24):
    add(f'<path d="M {x} 727 L {x+18} 753" stroke="#c39b72" stroke-width="1" opacity="0.35"/>')
# Labels and leaders.
text(1300,348,"ЖЁЛТЫЙ ОТСЕК",20,fill="#7c561c",weight="700",spacing=1)
text(1300,1140,"РОЗОВЫЙ ОТСЕК",20,fill="#8b3d5a",weight="700",spacing=1)
add('<path d="M 1570 510 H 1615 V 430 H 1630" fill="none" stroke="#6a5140" stroke-width="2"/>')
text(1640,416,"Перегородка жёлтого",17,fill="#5c493b",anchor="start",weight="600")
text(1640,442,"отсека · центральные",16,fill="#756154",anchor="start")
text(1640,466,"отверстия",16,fill="#756154",anchor="start")
add('<path d="M 1570 1000 H 1615 V 1080 H 1630" fill="none" stroke="#6a5140" stroke-width="2"/>')
text(1640,1059,"Перегородка розового",17,fill="#5c493b",anchor="start",weight="600")
text(1640,1085,"отсека · тоже свои",16,fill="#756154",anchor="start")
text(1640,1109,"центральные отверстия",16,fill="#756154",anchor="start")
add('<path d="M 1048 740 H 970 V 665 H 900" fill="none" stroke="#8a3e3e" stroke-width="2.5"/>')
text(885,657,"ГЛУХАЯ СТЕНКА",20,fill="#843b3b",anchor="end",weight="700")
text(885,686,"жёлтый и розовый песок",17,fill="#755353",anchor="end")
text(885,711,"никогда не соприкасаются",17,fill="#755353",anchor="end")
# Module brackets.
add('<path d="M 1008 224 V 704 M 1008 224 H 1022 M 1008 704 H 1022" fill="none" stroke="#a27624" stroke-width="3"/>')
text(987,464,"ВЕРХНИЙ ОТСЕК",17,fill="#8a641f",weight="700",spacing=1,transform="rotate(-90 987 464)")
add('<path d="M 1008 776 V 1256 M 1008 776 H 1022 M 1008 1256 H 1022" fill="none" stroke="#a85470" stroke-width="3"/>')
text(987,1015,"НИЖНИЙ ОТСЕК",17,fill="#923f5b",weight="700",spacing=1,transform="rotate(-90 987 1015)")
# Turnover arrow and note.
add('<path d="M 1610 185 C 1675 135 1785 164 1806 232" fill="none" stroke="#6f5b4c" stroke-width="3" stroke-linecap="round"/>')
add('<path d="M 1806 232 L 1784 218 M 1806 232 L 1812 207" fill="none" stroke="#6f5b4c" stroke-width="3" stroke-linecap="round"/>')
text(1710,153,"ПРИ ПЕРЕВОРОТЕ",16,fill="#6f5b4c",weight="700",spacing=1)
text(1660,260,"отсеки меняются местами,",16,fill="#6c594c")
text(1660,286,"песок остаётся в своём отсеке",16,fill="#6c594c")
add('</g>')

add('<line x1="150" y1="1338" x2="730" y2="1338" stroke="#b8a58e" stroke-width="1"/>')
text(440,1370,"На обеих сторонах отверстия расположены в центре; потоки показаны условно.",15,fill="#806d5f")
text(440,1447,"Композиционный эскиз · размеры, герметичность, сечение отверстий и расход песка требуют CAD и печатной пробы",14,fill="#857264")
add('</svg>')

svg="\n".join(parts)
out=OUT/"season_two_sealed_compartments.svg"
out.write_text(svg,encoding="utf-8")
print(out)
print("bytes",len(svg.encode()))
