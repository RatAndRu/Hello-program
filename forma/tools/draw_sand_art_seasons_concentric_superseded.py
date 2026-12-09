#!/usr/bin/env python3
"""Draw the two-sided 'Cycle of seasons' sand-art composition as SVG.

This is an artistic composition sketch, not a CAD model or a verified
slot layout. Both faces are drawn upright; the second face is what the
viewer sees after turning the object over.
"""
from pathlib import Path
import math
import random

OUT = Path(__file__).resolve().parents[1] / "examples" / "sand_art_turner" / "concepts"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1800, 1240
CY = 590
LEFT_X, RIGHT_X = 480, 1320
R, CORE = 365, 158
INK = "#382d29"
BROWN = "#4b352b"
GOLD = "#d9a62e"
PINK = "#d9829d"

rng = random.Random(24051987)
parts = []


def add(s=""):
    parts.append(s)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, value, size=20, fill=INK, anchor="middle", weight="400", family="DejaVu Sans", spacing=None):
    extra = f' letter-spacing="{spacing}"' if spacing is not None else ""
    add(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{extra}>{esc(value)}</text>')


def path(d, fill="none", stroke=INK, sw=1, opacity=1, extra=""):
    add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
        f'opacity="{opacity}" {extra}/>')


def use(href, x=0, y=0, scale=1, rotate=0, opacity=1):
    add(f'<use href="#{href}" transform="translate({x:.2f} {y:.2f}) '
        f'rotate({rotate:.2f}) scale({scale:.3f})" opacity="{opacity}"/>')


add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
add('<defs>')
add('''
  <radialGradient id="paperGlow" cx="50%" cy="38%" r="75%">
    <stop offset="0" stop-color="#fffdf8"/>
    <stop offset="1" stop-color="#eee5d6"/>
  </radialGradient>
  <radialGradient id="goldZone" cx="42%" cy="30%" r="80%">
    <stop offset="0" stop-color="#f7dda0"/>
    <stop offset="0.65" stop-color="#efc45e"/>
    <stop offset="1" stop-color="#d9a33b"/>
  </radialGradient>
  <radialGradient id="pinkZone" cx="38%" cy="28%" r="82%">
    <stop offset="0" stop-color="#f7d6df"/>
    <stop offset="0.65" stop-color="#eeafc1"/>
    <stop offset="1" stop-color="#d8849f"/>
  </radialGradient>
  <linearGradient id="goldDune" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#f6d776"/>
    <stop offset="1" stop-color="#cb8c28"/>
  </linearGradient>
  <linearGradient id="pinkDune" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#f0b4c5"/>
    <stop offset="1" stop-color="#bd6382"/>
  </linearGradient>
  <filter id="softShadow" x="-30%" y="-30%" width="160%" height="170%">
    <feGaussianBlur stdDeviation="14"/>
  </filter>
  <pattern id="goldGrain" width="17" height="13" patternUnits="userSpaceOnUse">
    <circle cx="3" cy="4" r="1.2" fill="#9d6a20" opacity="0.35"/>
    <circle cx="12" cy="9" r="0.9" fill="#fff0b0" opacity="0.65"/>
  </pattern>
  <pattern id="pinkGrain" width="15" height="14" patternUnits="userSpaceOnUse">
    <circle cx="4" cy="3" r="1.1" fill="#8f415b" opacity="0.28"/>
    <circle cx="11" cy="10" r="0.9" fill="#ffe5eb" opacity="0.65"/>
  </pattern>
  <path id="ringClipPath" clip-rule="evenodd" d="
    M -365 0 A 365 365 0 1 0 365 0 A 365 365 0 1 0 -365 0 Z
    M -158 0 A 158 158 0 1 1 158 0 A 158 158 0 1 1 -158 0 Z"/>
  <clipPath id="ringClip"><use href="#ringClipPath"/></clipPath>
  <clipPath id="coreClip"><circle r="158"/></clipPath>
  <clipPath id="allClip"><circle r="365"/></clipPath>

  <g id="leaf">
    <path d="M 0 -13 C 10 -9 12 1 0 14 C -12 1 -10 -9 0 -13 Z"/>
    <path d="M 0 -8 L 0 11 M 0 -2 L 5 2 M 0 3 L -5 6" fill="none" stroke-width="0.8" opacity="0.65"/>
  </g>
  <g id="petal">
    <path d="M 0 -4 C -7 -7 -8 -16 0 -20 C 8 -16 7 -7 0 -4 Z"/>
    <path d="M 0 -7 L 0 -16" fill="none" stroke-width="0.6" opacity="0.45"/>
  </g>
  <g id="blossom">
    <use href="#petal" transform="rotate(0)"/>
    <use href="#petal" transform="rotate(72)"/>
    <use href="#petal" transform="rotate(144)"/>
    <use href="#petal" transform="rotate(216)"/>
    <use href="#petal" transform="rotate(288)"/>
    <circle r="4.3" fill="#f3cf68" stroke="#a86b43" stroke-width="0.8"/>
    <circle cx="-1.3" cy="-1.2" r="1.2" fill="#fff2b0" stroke="none"/>
  </g>
  <g id="amber">
    <path d="M 0 -12 C 8 -3 12 2 10 8 C 7 15 -7 15 -10 8 C -12 2 -8 -3 0 -12 Z"
          fill="#e0a02d" stroke="#8d5d1d" stroke-width="1.1"/>
    <path d="M -3 -5 C -7 0 -6 5 -3 7" fill="none" stroke="#ffe7a0" stroke-width="1.6" stroke-linecap="round"/>
  </g>
  <g id="pinkCrystal">
    <path d="M 0 -13 L 8 -3 L 5 11 L -6 10 L -9 -3 Z" fill="#c76386" stroke="#843852" stroke-width="1"/>
    <path d="M 0 -13 L 1 8 M -9 -3 L 8 -3 M 8 -3 L 1 8 L 5 11" fill="none" stroke="#f5bfd0" stroke-width="0.9"/>
  </g>

  <g id="treeSkeleton" stroke-linecap="round" stroke-linejoin="round">
    <!-- Roots, identical on both faces. -->
    <g fill="none" stroke="#54392c">
      <path d="M -2 279 C -31 233 -78 219 -119 184 C -158 151 -190 143 -232 105" stroke-width="13"/>
      <path d="M 5 279 C 36 229 81 223 123 187 C 165 151 197 146 236 113" stroke-width="13"/>
      <path d="M -8 282 C -53 267 -86 292 -133 320" stroke-width="10"/>
      <path d="M 12 282 C 57 269 94 296 143 323" stroke-width="10"/>
      <path d="M -18 268 C -63 238 -96 241 -138 215" stroke-width="7"/>
      <path d="M 22 266 C 66 235 100 238 143 207" stroke-width="7"/>
      <path d="M -75 211 C -101 175 -104 149 -96 117" stroke-width="5"/>
      <path d="M 84 211 C 109 174 111 148 103 116" stroke-width="5"/>
      <path d="M -150 167 C -170 193 -194 203 -220 203" stroke-width="4"/>
      <path d="M 156 165 C 178 192 199 200 224 197" stroke-width="4"/>
      <path d="M -119 184 C -133 217 -158 239 -190 250" stroke-width="4"/>
      <path d="M 123 187 C 138 219 161 240 193 249" stroke-width="4"/>
    </g>
    <!-- S-shaped trunk. -->
    <path d="M -25 291
             C -43 240 -8 193 -11 140
             C -15 82 -43 44 -28 -9
             C -13 -61 22 -97 18 -151
             C 14 -201 2 -239 12 -282
             L 29 -278
             C 20 -224 35 -185 31 -137
             C 26 -80 1 -40 -2 -4
             C -17 50 14 91 20 143
             C 27 203 8 251 25 291 Z" fill="#493229" stroke="#34251f" stroke-width="2"/>
    <path d="M -1 278 C -11 224 15 186 10 135 C 5 83 -17 43 -7 -6
             C 3 -54 24 -96 19 -143 C 15 -186 11 -224 19 -262"
          fill="none" stroke="#826049" stroke-width="3" opacity="0.7"/>
    <path d="M -14 231 C 4 219 14 205 12 188 M -15 113 C 0 104 8 89 4 73
             M 6 -27 C 17 -40 21 -57 18 -73 M 15 -159 C 8 -177 10 -193 15 -209"
          fill="none" stroke="#2e211c" stroke-width="2" opacity="0.7"/>
    <!-- Main boughs. -->
    <g fill="none" stroke="#493229">
      <path d="M 0 106 C -47 66 -92 23 -130 -39 C -163 -91 -198 -125 -237 -148" stroke-width="14"/>
      <path d="M 4 70 C 52 36 89 -9 118 -59 C 144 -103 178 -136 222 -162" stroke-width="13"/>
      <path d="M 8 -30 C -32 -74 -48 -117 -43 -166 C -39 -203 -25 -232 -8 -263" stroke-width="10"/>
      <path d="M 12 -103 C 45 -135 58 -173 51 -214 C 47 -244 36 -268 25 -292" stroke-width="8"/>
      <path d="M -78 26 C -107 4 -125 -23 -142 -55" stroke-width="7"/>
      <path d="M -132 -42 C -118 -84 -123 -119 -146 -151" stroke-width="7"/>
      <path d="M -185 -109 C -214 -92 -243 -91 -272 -108" stroke-width="6"/>
      <path d="M 68 1 C 93 -19 115 -26 143 -22" stroke-width="7"/>
      <path d="M 119 -61 C 104 -103 110 -137 131 -169" stroke-width="7"/>
      <path d="M 174 -131 C 203 -117 229 -117 258 -132" stroke-width="6"/>
      <path d="M -29 -130 C -63 -138 -83 -161 -96 -192" stroke-width="6"/>
      <path d="M 36 -178 C 70 -181 89 -199 103 -229" stroke-width="5"/>
    </g>
    <g fill="none" stroke="#6f4d39" stroke-width="2.2" opacity="0.85">
      <path d="M -237 -148 L -259 -182 M -218 -131 L -203 -172 M -190 -114 L -176 -154"/>
      <path d="M 222 -162 L 243 -196 M 202 -148 L 214 -185 M 165 -120 L 173 -162"/>
      <path d="M -8 -263 L -28 -290 M -5 -237 L 14 -275 M -37 -181 L -67 -202"/>
      <path d="M 25 -292 L 44 -312 M 44 -247 L 70 -267 M 92 -218 L 119 -231"/>
    </g>
  </g>
''')
add('</defs>')

add(f'<rect width="{W}" height="{H}" fill="url(#paperGlow)"/>')
# Quiet paper texture.
for _ in range(450):
    x, y = rng.uniform(0, W), rng.uniform(0, H)
    rr = rng.uniform(0.3, 1.1)
    add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rr:.2f}" fill="#7d674e" opacity="{rng.uniform(0.025, 0.07):.3f}"/>')

text(900, 75, "КРУГОВОРОТ СЕЗОНОВ", 42, weight="700", family="DejaVu Serif", spacing=3)
text(900, 116, "Двусторонний объёмный песочный арт · два изолированных контура · пески не смешиваются", 21, fill="#6b5a4d")
text(LEFT_X, 181, "СТОРОНА A · ОСЕНЬ", 25, weight="700", spacing=2)
text(RIGHT_X, 181, "СТОРОНА B · САКУРА", 25, weight="700", spacing=2)
text(LEFT_X, 210, "вид спереди, в своём верхнем положении", 16, fill="#776558")
text(RIGHT_X, 210, "после переворота — тоже в своём верхнем положении", 16, fill="#776558")

# Leaf and blossom placement is fixed before drawing either face.
leaf_sites = [
    (-267,-169),(-237,-148),(-259,-182),(-203,-172),(-176,-154),(-146,-151),
    (-142,-55),(-107,-4),(-78,26),(-43,-166),(-67,-202),(-28,-290),(-8,-263),
    (14,-275),(25,-292),(44,-312),(51,-214),(70,-267),(103,-229),(119,-231),
    (118,-59),(143,-22),(173,-162),(214,-185),(243,-196),(258,-132),(222,-162),
    (131,-169),(93,-19),(68,1),(8,-282)
]
leaves = []
for x, y in leaf_sites:
    for _ in range(4):
        a = rng.uniform(0, math.tau)
        rad = rng.uniform(4, 34)
        lx = x + math.cos(a) * rad
        ly = y + math.sin(a) * rad * 0.72
        if lx*lx + ly*ly < (R-12)**2 and lx*lx + ly*ly > (CORE+12)**2:
            leaves.append((lx, ly, rng.uniform(-165, 165), rng.uniform(0.72, 1.28), rng.choice(["#d89525", "#e5ad32", "#f0c34c", "#c98425", "#edba42"])))

blossoms = []
anchors = [(-108,-91),(-78,-133),(-26,-139),(28,-142),(79,-119),(117,-75),(-134,-36),(133,-19),(-91,-40),(-45,-75),(14,-73),(67,-45),(105,-28),(0,-16),(-59,-11)]
for x,y in anchors:
    for _ in range(3):
        a = rng.uniform(0, math.tau)
        rr = rng.uniform(4, 26)
        bx, by = x + math.cos(a)*rr, y + math.sin(a)*rr
        if bx*bx + by*by < 145**2:
            blossoms.append((bx, by, rng.uniform(-28,28), rng.uniform(0.62,1.02), rng.uniform(0.82,1)))


def slot(x, y, angle=0, scale=1):
    add(f'<g transform="translate({x} {y}) rotate({angle}) scale({scale})">'
        f'<rect x="-16" y="-5" width="32" height="10" rx="5" fill="#3d3129" stroke="#f6df9c" stroke-width="1.2"/>'
        f'<path d="M -10 0 H 10" stroke="#17130f" stroke-width="3" stroke-linecap="round"/>'
        f'</g>')


def stream(d, color, width=4, dash="2 15", opacity=0.75):
    path(d, stroke=color, sw=width, opacity=opacity, extra=f'stroke-linecap="round" stroke-dasharray="{dash}"')


def draw_face(cx, season):
    add(f'<g transform="translate({cx} {CY})">')
    # Ground shadow and machined-looking rim.
    add(f'<ellipse cx="8" cy="18" rx="374" ry="370" fill="#6c5137" opacity="0.18" filter="url(#softShadow)"/>')
    add(f'<circle r="{R+10}" fill="#8a6a43" stroke="#3d3128" stroke-width="3"/>')
    add(f'<circle r="{R+5}" fill="none" stroke="#d9bd7d" stroke-width="2"/>')
    add(f'<circle r="{R}" fill="url(#goldZone)" stroke="{INK}" stroke-width="3"/>')
    add(f'<path d="M {-R*0.79} {-R*0.61} A {R} {R} 0 0 1 {R*0.66} {-R*0.75}" fill="none" stroke="#fff2c8" stroke-width="5" opacity="0.55" stroke-linecap="round"/>')

    # Outer yellow chamber: falling leaves on autumn, golden root resin on sakura.
    add('<g clip-path="url(#ringClip)">')
    add(f'<circle r="{R}" fill="none" stroke="#a46f22" stroke-width="18" stroke-dasharray="1 17" opacity="0.18"/>')
    if season == "autumn":
        # Broad transparent masses of foliage behind individually drawn leaves.
        for x,y,rx,ry,op in [(-188,-157,115,84,.22),(-44,-243,107,79,.24),(130,-215,125,88,.2),(230,-111,80,97,.18)]:
            add(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="#b97820" opacity="{op}"/>')
        for x,y,rot,sc,col in leaves:
            add(f'<g transform="translate({x:.2f} {y:.2f}) rotate({rot:.2f}) scale({sc:.3f})" fill="{col}" stroke="#82531c" stroke-width="0.85"><use href="#leaf"/></g>')
        # Two visible curtains of yellow sand around the isolated centre.
        stream("M -281 -127 C -330 -27 -258 48 -292 143 C -316 213 -250 273 -181 313", "#a9711d", 5)
        stream("M 272 -145 C 323 -42 261 42 294 134 C 318 207 251 273 183 313", "#a9711d", 5)
        for x,y,rot,sc in [(-290,-42,28,.9),(-275,43,-36,.8),(-299,123,55,.85),(283,-48,-30,.85),(270,48,42,.75),(295,133,-48,.9),(-214,246,70,.75),(217,244,-63,.8)]:
            add(f'<g transform="translate({x} {y}) rotate({rot}) scale({sc})" fill="#dda12e" stroke="#82531c" stroke-width="0.9"><use href="#leaf"/></g>')
    else:
        # Amber veins and drops follow the outer root chamber.
        for d in [
            "M -313 98 C -253 102 -222 127 -181 163 C -140 200 -125 241 -91 276",
            "M 315 88 C 257 99 225 128 184 166 C 143 204 126 239 93 278",
            "M -230 236 C -184 206 -149 209 -108 234 C -83 249 -62 266 -48 291",
            "M 232 232 C 187 204 151 209 111 236 C 84 253 66 269 51 292",
        ]:
            path(d, stroke="#f5ce66", sw=10, opacity=.25, extra='stroke-linecap="round"')
            path(d, stroke="#a76b1c", sw=2.2, opacity=.65, extra='stroke-linecap="round" stroke-dasharray="5 9"')
        for x,y,sc,rot in [(-285,137,1.05,12),(-211,167,.85,-20),(-155,223,1.1,22),(-99,277,.78,-8),(287,132,.95,-14),(214,166,.8,18),(156,223,1.08,-20),(101,276,.75,10),(-245,263,.7,28),(246,259,.72,-25)]:
            use("amber",x,y,sc,rot)
        stream("M -279 -143 C -323 -39 -265 46 -294 142 C -315 213 -250 271 -181 313", "#a9711d", 4, "2 17", .55)
        stream("M 272 -145 C 323 -42 261 42 294 134 C 318 207 251 273 183 313", "#a9711d", 4, "2 17", .55)
    # Golden lower dune, common to both faces.
    add('<path d="M -365 286 C -317 244 -272 251 -221 279 C -167 309 -127 285 -79 306 L -68 365 L -365 365 Z" fill="url(#goldDune)"/>')
    add('<path d="M 79 306 C 132 278 167 307 221 279 C 274 251 318 246 365 286 L 365 365 L 68 365 Z" fill="url(#goldDune)"/>')
    add('<path d="M -365 286 C -317 244 -272 251 -221 279 C -167 309 -127 285 -79 306 C -30 330 30 330 79 306 C 132 278 167 307 221 279 C 274 251 318 246 365 286 L 365 365 L -365 365 Z" fill="url(#goldGrain)" opacity="0.65"/>')
    add('</g>')

    # Physical boundary between the two independent sand chambers.
    add(f'<circle r="{CORE+5}" fill="#6e4b3d" stroke="#332720" stroke-width="2"/>')
    add(f'<circle r="{CORE+2}" fill="none" stroke="#f4d7ac" stroke-width="1.5" opacity="0.8"/>')
    add(f'<circle r="{CORE}" fill="url(#pinkZone)" stroke="{INK}" stroke-width="2.5"/>')

    # Central pink chamber: memory-of-spring roots or sakura blossoms.
    add('<g clip-path="url(#coreClip)">')
    add('<circle r="158" fill="none" stroke="#a85470" stroke-width="10" stroke-dasharray="1 13" opacity="0.16"/>')
    if season == "autumn":
        add('<ellipse cx="0" cy="-45" rx="125" ry="105" fill="#b9577b" opacity="0.09"/>')
        for d in [
            "M -3 -7 C -26 22 -60 31 -78 62 C -95 91 -87 113 -66 137",
            "M 2 -5 C 30 24 62 30 79 60 C 95 88 88 111 69 136",
            "M -28 31 C -61 47 -94 43 -124 28",
            "M 31 35 C 64 47 95 42 126 25",
            "M -60 68 C -45 91 -49 113 -35 139",
            "M 62 69 C 47 93 52 114 38 141",
        ]:
            path(d, stroke="#a84368", sw=8, opacity=.25, extra='stroke-linecap="round"')
            path(d, stroke="#f8d4de", sw=2.1, opacity=.8, extra='stroke-linecap="round"')
        for x,y,sc,rot in [(-108,62,.85,-17),(-77,108,1.0,10),(-38,127,.72,-8),(99,66,.88,16),(73,111,1.02,-12),(37,132,.7,9),(-123,31,.62,-25),(124,28,.62,24)]:
            use("pinkCrystal",x,y,sc,rot)
        # Pink sand moving only inside the central chamber.
        stream("M -61 -119 C -81 -56 -38 -12 -60 49 C -76 91 -54 114 -42 140", "#9d3f60", 4.5, "2 14", .72)
        stream("M 62 -117 C 39 -65 78 -19 55 39 C 39 78 55 108 43 139", "#9d3f60", 4.5, "2 14", .72)
        for x,y,sc in [(-68,-64,.5),(-50,-15,.42),(-64,48,.45),(64,-67,.46),(69,-4,.42),(49,53,.5),(-24,88,.36),(26,93,.36)]:
            add(f'<g transform="translate({x} {y}) rotate({rng.uniform(-100,100):.2f}) scale({sc})" fill="#d986a5" stroke="#9c4967" stroke-width="1"><use href="#petal" opacity="0.75"/></g>')
    else:
        add('<ellipse cx="0" cy="-58" rx="137" ry="116" fill="#f9e3ea" opacity="0.25"/>')
        add('<path d="M -143 -72 C -92 -145 -17 -162 45 -137 C 107 -112 140 -64 145 -8" fill="none" stroke="#c66c89" stroke-width="18" opacity="0.09" stroke-linecap="round"/>')
        for x,y,rot,sc,op in blossoms:
            add(f'<use href="#blossom" transform="translate({x:.2f} {y:.2f}) rotate({rot:.2f}) scale({sc:.3f})" fill="#e893ac" stroke="#9f4e68" stroke-width="1.05" opacity="{op:.3f}"/>')
        # A second, lighter curtain of petals: the pink sand is visible as blossom fall.
        stream("M -64 -122 C -82 -62 -38 -19 -59 42 C -75 84 -52 111 -42 140", "#9d3f60", 4.5, "2 14", .65)
        stream("M 63 -120 C 41 -66 77 -20 56 39 C 39 78 54 107 43 139", "#9d3f60", 4.5, "2 14", .65)
        for x,y,sc,rot in [(-88,-92,.62,-20),(-40,-118,.55,44),(23,-127,.6,-50),(87,-82,.58,18),(-105,-35,.48,75),(107,-27,.5,-62),(-68,13,.48,24),(70,18,.44,-25),(-43,61,.42,70),(37,71,.4,-58)]:
            add(f'<g transform="translate({x} {y}) rotate({rot}) scale({sc})" fill="#e39ab1" stroke="#9c4967" stroke-width="1"><use href="#petal" opacity="0.9"/></g>')
    add('<path d="M -158 103 C -117 77 -76 93 -35 113 C 0 135 44 124 80 105 C 114 87 139 92 158 108 L 158 158 L -158 158 Z" fill="url(#pinkDune)"/>')
    add('<path d="M -158 103 C -117 77 -76 93 -35 113 C 0 135 44 124 80 105 C 114 87 139 92 158 108 L 158 158 L -158 158 Z" fill="url(#pinkGrain)" opacity="0.7"/>')
    add('<path d="M -122 117 C -72 127 -40 143 0 142 C 44 141 80 122 124 113" fill="none" stroke="#f7ccd8" stroke-width="2" opacity="0.55"/>')
    add('</g>')

    # Common silhouette makes the transformation legible.
    add('<use href="#treeSkeleton"/>')

    # Slots are intentionally schematic: two groups per isolated chamber.
    slot(-260,-186,-30,1.0)
    slot(260,-186,30,1.0)
    slot(0,-329,0,.9)
    slot(-58,-126,-23,.82)
    slot(59,-126,23,.82)

    # Small rim markers make the medallion read as an object, not a flat icon.
    for a in range(0, 360, 30):
        rad = math.radians(a)
        x,y = math.cos(rad)*(R+5), math.sin(rad)*(R+5)
        add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.7" fill="#382d27" opacity="0.68"/>')
    add('</g>')


draw_face(LEFT_X, "autumn")
draw_face(RIGHT_X, "sakura")

# Flip symbol between the two faces.
add('<g transform="translate(900 562)">')
add('<path d="M -35 -26 C -12 -63 42 -55 54 -15 C 64 17 45 50 16 61" fill="none" stroke="#6f5b4c" stroke-width="3" stroke-linecap="round"/>')
add('<path d="M 16 61 L 16 40 M 16 61 L 36 54" fill="none" stroke="#6f5b4c" stroke-width="3" stroke-linecap="round"/>')
text(0, 98, "ПЕРЕВОРОТ", 14, fill="#6f5b4c", weight="700", spacing=1)
add('</g>')

text(LEFT_X, 1012, "Жёлтая крона · розовые корни — «память весны»", 21, fill="#5f4333", weight="600")
text(RIGHT_X, 1012, "Розовая крона · золотые корни — запас света", 21, fill="#5f4333", weight="600")
text(LEFT_X, 1044, "Жёлтый песок падает с листьями; розовый остаётся в своём центральном контуре.", 17, fill="#756256")
text(RIGHT_X, 1044, "Розовый песок опадает лепестками; жёлтый остаётся в своём внешнем контуре.", 17, fill="#756256")

# Legend and explicit status note.
add('<line x1="170" y1="1100" x2="1630" y2="1100" stroke="#b8a58e" stroke-width="1"/>')
add('<g transform="translate(255 1144)"><circle r="11" fill="url(#goldZone)" stroke="#8b6426"/><text x="24" y="6" font-family="DejaVu Sans" font-size="17" fill="#5e4d40">жёлтый контур: листья / янтарь</text></g>')
add('<g transform="translate(786 1144)"><circle r="11" fill="url(#pinkZone)" stroke="#93465f"/><text x="24" y="6" font-family="DejaVu Sans" font-size="17" fill="#5e4d40">розовый контур: память весны / лепестки</text></g>')
add('<g transform="translate(1330 1144)"><path d="M -17 0 H 17" stroke="#806451" stroke-width="4" stroke-linecap="round" stroke-dasharray="2 10"/><text x="29" y="6" font-family="DejaVu Sans" font-size="17" fill="#5e4d40">поток песка</text></g>')
text(900, 1194, "Чёрные прорези на эскизе — условные пазы · Точный контур, размеры камер и расход песка требуют CAD и печатной пробы", 15, fill="#827063")
add('</svg>')

svg = "\n".join(parts)
out = OUT / "season_cycle_two_chambers.svg"
out.write_text(svg, encoding="utf-8")
print(out)
print(f"leaves={len(leaves)}, blossoms={len(blossoms)}, bytes={len(svg.encode())}")
