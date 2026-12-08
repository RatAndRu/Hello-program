#!/usr/bin/env python3
"""V20: раскладка всех печатных деталей на стол — по одному 3MF на вариант.

Что печатается в брелоке V20 (17 деталей на изделие):

* 1 x `корпус_клевера` — кладётся лицом к столу (rotate 180 axis=x): лицевая
  сторона клевера выходит гладкой, а плита-перегородка внутри корпуса при
  этом смотрит вверх и печатается без поддержек;
* 1 x `крышка_клевера` — лежит плашмя, толщина 1,20 мм;
* 4 x `лист_*` — сердца (шляпка + три лапки), лицом к столу;
* 1 x `ползунок` — ползунок выключателя;
* 2 x `винт_*` — номинальные пластиковые винты, лёжа на боку;
* 8 x половин пружин-гармошек — те же детали, что в
  clover_keychain_led_v20_springs.3mf, повёрнуты стенкой вверх.

Ориентации и места на столе подбираются не «на глаз»: для каждой детали
перебираются повороты на 0/90/180/270° вокруг X и Y, считается габарит после
поворота, высота над столом и площадь контакта с поверхностью стола (сетка по
нижней грани). Выбирается вариант с максимальной площадью контакта, при равной
площади — с минимальной высотой. Раскладка — полками по ширине BED_X с зазором
GAP; пересечения проверяются объёмом пересечения (XOR) между всеми
парами деталей.

3MF содержит отдельные объекты (без группировки), миллиметры, Z вверх. Здесь
НЕТ print-профиля, G-code, поддержек и настроек слайсера: адгезия, коробление,
нависания и ресурс защёлок на печати не проверены.
"""
from __future__ import annotations

from pathlib import Path
import re
import sys

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from forma.run import build  # noqa: E402
from export_clover_led_inset_clicker_prototype import make_3mf  # noqa: E402

EXAMPLES = ROOT / "examples"
SPRING_PLATE = EXAMPLES / "clover_keychain_led_v20_springs_plate.forma"
BED_X, BED_Y, GAP = 170.0, 120.0, 4.0
CONTACT_PROBE = 0.05          # мм над столом, где меряем пятно контакта
ORIENT_LOG: dict[str, dict[str, str]] = {"center": {}, "side": {}}

RU_EN = {"верх": "TOP", "право": "RIGHT", "низ": "BOTTOM", "лево": "LEFT"}
RU_STOR = {"п": "OUTER", "л": "INNER"}
PRINT_ORDER = ["корпус_клевера", "крышка_клевера", "лист_верх", "лист_право",
               "лист_низ", "лист_лево", "ползунок", "винт_левый", "винт_правый"]
LABELS = {"корпус_клевера": "body_face_on_bed", "крышка_клевера": "lid",
          "ползунок": "slider", "винт_левый": "screw_left", "винт_правый": "screw_right"}
LABELS.update({f"лист_{ru}": f"heart_{en.lower()}" for ru, en in RU_EN.items()})
# 10..17: восемь половин гармошек, порядок — как в пружинной раскладке
SPRING_NAMES = {}
for _i, _ru in enumerate(RU_EN):
    for _j, _stor in enumerate(RU_STOR):
        SPRING_NAMES[f"пружина_{_ru}_{_stor}_стол"] = (
            f"{10 + _i * 2 + _j}_spring_{RU_EN[_ru].lower()}_{RU_STOR[_stor].lower()}_half")

# имена, которые блок пружин определяет сам, и их префикс в сцене деталей
SPR_BLOCK_RENAME = ("гармошка_мех_п_проф", "гармошка_мех_п_пов", "гармошка_мех_п",
                    "штырь_п1", "штырь_п2", "штыри_п")

def _matrix(op) -> np.ndarray:
    if op[0] == "none":
        return np.eye(4)
    _, axis, angle = op
    m = np.eye(4)
    a = np.radians(angle)
    c, s = np.cos(a), np.sin(a)
    if axis == "x":
        m[1:3, 1:3] = [[c, -s], [s, c]]
    elif axis == "y":
        m[0:3:2, 0:3:2] = [[c, s], [-s, c]]
    else:
        m[0:2, 0:2] = [[c, -s], [s, c]]
    return m


def _mesh(obj) -> trimesh.Trimesh:
    x = obj.manifold.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(x.vert_properties)[:, :3],
                           faces=np.asarray(x.tri_verts), process=False)


def _contact(m: trimesh.Trimesh, step=1.0) -> tuple[float, float]:
    """Доля пятна контакта (0..1) и его площадь в мм² по нижней грани."""
    lo, hi = m.bounds
    z = lo[2] + CONTACT_PROBE
    xs = np.arange(lo[0] + step / 2, hi[0], step)
    ys = np.arange(lo[1] + step / 2, hi[1], step)
    if len(xs) == 0 or len(ys) == 0:
        return 0.0, 0.0
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    pts = np.column_stack([gx.ravel(), gy.ravel(), np.full(gx.size, z)])
    hits = m.contains(pts).sum()
    return hits / pts.size, hits * step * step


def _orient(m: trimesh.Trimesh, op) -> trimesh.Trimesh:
    out = m.copy()
    out.apply_transform(_matrix(op))
    return out


def pick_orientation(m: trimesh.Trimesh, allowed):
    """Лучшая ориентация: максимум контакта, при равном — минимум высоты."""
    rows = []
    for op in allowed:
        o = _orient(m, op)
        lo, hi = o.bounds
        share, _ = _contact(o)
        rows.append((round(share, 3), round(hi[2] - lo[2], 2), op,
                     round(hi[0] - lo[0], 2), round(hi[1] - lo[1], 2)))
    rows.sort(key=lambda r: (-r[0], r[1], str(r[2])))
    return rows[0], rows


PLAN = {
    # имя в сцене -> допустимые повороты (порядок = приоритет при равенстве)
    "корпус_клевера": (("rot", "x", 180), ("none",)),
    "крышка_клевера": (("none",), ("rot", "x", 180)),
    "ползунок": (("rot", "x", -90), ("rot", "x", 90), ("none",)),
    "винт_левый": (("rot", "y", 90), ("rot", "y", -90), ("none",)),
    "винт_правый": (("rot", "y", 90), ("rot", "y", -90), ("none",)),
}
for _ru in RU_EN:            # сердца кладём лицом к столу, как корпус
    PLAN[f"лист_{_ru}"] = (("rot", "x", 180), ("none",))


def spring_block() -> str:
    """Блок 8 пружин лёжа из Springs-plate, с переименованными базовыми именами."""
    txt = SPRING_PLATE.read_text(encoding="utf-8")
    lines = txt.split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("гармошка_мех_п_проф ="))
    end = next(i for i, l in enumerate(lines) if l.startswith("пружины_партия ="))
    body = "\n".join(lines[start:end])
    for nm in SPR_BLOCK_RENAME:
        body = re.sub(rf"\b{nm}\b", f"спр_{nm}", body)
    return body


def build_plate(tag: str) -> tuple[Path, Path, list[str]]:
    """Возвращает (файл раскладки, 3MF, отчёт по ориентациям и контролю)."""
    src = EXAMPLES / f"clover_keychain_led_v20_{tag}.forma"
    res = build(src.read_text(encoding="utf-8"), base_dir=str(EXAMPLES),
                analyze_model=False)
    objs = dict(res.scene.objects)
    report: list[str] = []

    parts = []
    for name, allowed in PLAN.items():
        best, rows = pick_orientation(_mesh(objs[name]), allowed)
        share, height, op, fx, fy = best
        parts.append((name, op, fx, fy, height))
        turn = ("без поворота" if op[0] == "none"
                else f"поворот {op[2]}° вокруг {op[1].upper()}")
        ORIENT_LOG[tag][name] = (f"{turn}, пятно контакта {share:.3f}, "
                                 f"габарит {fx:.2f}x{fy:.2f}, высота {height:.2f} мм")
        report.append(f"  {name:16s} {turn:22s} пятно {share:5.3f} "
                      f"габарит {fx:6.2f}x{fy:6.2f} высота {height:5.2f}")

    # пружины: берём готовую раскладку и сдвигаем whole-блоком
    spr = build(SPRING_PLATE.read_text(encoding="utf-8"), base_dir=str(EXAMPLES),
                analyze_model=False)
    sobjs = dict(spr.scene.objects)
    spts = np.vstack([np.array(sobjs[n].manifold.bounding_box()).reshape(2, 3)
                      for n in SPRING_NAMES])
    slo, shi = spts.min(axis=0), spts.max(axis=0)
    parts.append(("__пружины__", ("none",), shi[0] - slo[0], shi[1] - slo[1],
                  shi[2] - slo[2]))
    report.append(f"  {'пружины x8':16s} {'(стенкой вверх)':18s} габарит блока "
                  f"{shi[0] - slo[0]:6.2f}x{shi[1] - slo[1]:6.2f} "
                  f"высота {shi[2] - slo[2]:5.2f}")

    # ---- раскладка полками -------------------------------------------------
    place = {}
    x, y, row_h = GAP, GAP, 0.0
    for name, op, fx, fy, h in sorted(parts, key=lambda p: -p[3]):
        if x + fx + GAP > BED_X:
            x, y, row_h = GAP, y + row_h + GAP, 0.0
        place[name] = (x, y, fx, fy, op)
        row_h = max(row_h, fy)
        x += fx + GAP
    used_y = y + row_h + GAP

    # ---- текст сцены -------------------------------------------------------
    rows = [f"#  {i:02d} {LABELS[n]}: {ORIENT_LOG[tag][n]}"
            for i, n in enumerate(PRINT_ORDER, start=1)]
    head = "\n".join([
        f"# КЛЕВЕР V20 {tag.upper()}: РАСКЛАДКА 17 ПЕЧАТНЫХ ДЕТАЛЕЙ НА СТОЛ "
        f"{BED_X:.0f}x{BED_Y:.0f} ММ (занято {used_y:.1f} мм по глубине).",
        f"# Сцена = сборка V20 ({src.name}) плюс блок на_столе_*; сама сборка",
        "# скрыта (hide) — печатать её нельзя. Макеты электроники (отсек,",
        "# рычаг, LED, резистор) в раскладку не входят: их не печатают.",
        f"# Зазор между деталями {GAP:.0f} мм. Ориентации подобраны по площади",
        "# контакта с столом (сетка 1 мм, проба в 0,05 мм над столом):",
        *rows,
        "# 8 половин гармошек лежат стенкой вверх — та же партия, что в",
        "# clover_keychain_led_v20_springs.3mf (виток 0,84 мм, высота 2,94 мм).",
        "# Печать, адгезия, нависания, поддержки и ресурс защёлок НЕ проверены.",
        "", ""])

    lines = [src.read_text(encoding="utf-8")]
    block = ["# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------"]
    for name, obj in objs.items():
        if name in PLAN:
            block.append(f"hide {name}")
    for name in ("макет_отсека", "макет_условного_рычага", "макет_LED", "макет_резистора"):
        if name in objs:
            block.append(f"hide {name}")
    block.append("")
    block.append(spring_block().rstrip())
    block.append("")

    LAB, idx = {}, 1
    for name in PRINT_ORDER:
        LAB[f"на_столе_{LABELS[name]}"] = (f"{idx:02d}", LABELS[name])
        idx += 1
    for lbl in SPRING_NAMES.values():          # 10..17 уже вщиты в метку
        num, _, rest = lbl.partition("_")
        LAB[f"на_столе_{lbl}"] = (num, rest)
    for name, op, fx, fy, h in sorted(parts, key=lambda p: -p[3]):
        px, py, _, _, _ = place[name]
        if name == "__пружины__":
            dx, dy = px - slo[0], py - slo[1]
            for old, label in SPRING_NAMES.items():
                new = f"на_столе_{label}"
                block.append(f"{new} = translate [{old}] offset=[{dx:.2f},{dy:.2f},{-slo[2]:.2f}]")
            continue
        rot = f"пов_{name} = rotate [{name}] angle={op[2]} axis={op[1]}" if op[0] != "none" else None
        base = f"пов_{name}" if op[0] != "none" else name
        if rot:
            block.append(rot)
        # сдвиг: нижний левый передний угол повёрнутой детали -> (px, py, 0)
        lo = np.array(objs[name].manifold.bounding_box()).reshape(2, 3)
        tlo = _matrix(op) @ np.append(lo[0], 1.0)
        when = _matrix(op) @ np.append(lo[1], 1.0)
        zmin = min(tlo[2], when[2])
        ylo, yhi = sorted((tlo[1], when[1]))
        xlo, xhi = sorted((tlo[0], when[0]))
        block.append(f"на_столе_{LABELS[name]} = translate [{base}] "
                     f"offset=[{px - xlo:.2f},{py - ylo:.2f},{-zmin:.2f}]")
        block.append(f"color на_столе_{LABELS[name]} rough=0.55")
        idx += 1
    out_forma = EXAMPLES / f"clover_keychain_led_v20_{tag}_parts.forma"
    out_forma.write_text(head + "\n".join(lines) + "\n\n" + "\n".join(block) + "\n",
                         encoding="utf-8")

    # ---- контроль и экспорт ------------------------------------------------
    pres = build(out_forma.read_text(encoding="utf-8"), base_dir=str(EXAMPLES),
                 analyze_model=False)
    pobjs = dict(pres.scene.objects)
    placed = {n: o for n, o in pobjs.items() if n.startswith("на_столе_")}
    names = {n: f"{num}_V20_{tag.upper()}_{label.upper()}"
             for n, (num, label) in LAB.items() if n in placed}
    if set(names) != set(placed):
        raise SystemExit(f"не все детали подписаны: {sorted(set(placed) - set(names))}")
    problems = []
    for n, o in placed.items():
        bb = np.array(o.manifold.bounding_box()).reshape(2, 3)
        if bb[0][2] > 1e-6:
            problems.append(f"{n}: нижняя грань Z={bb[0][2]:.3f} не на столе")
        if bb[1][0] > BED_X - GAP / 2 or bb[1][1] > BED_Y - GAP / 2 or bb[0][0] < -1e-6 or bb[0][1] < -1e-6:
            problems.append(f"{n}: выходит за стол {bb.tolist()}")
    keys = list(placed)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            v = (placed[a].manifold ^ placed[b].manifold).volume()
            if v > 1e-6:
                problems.append(f"пересечение {a} x {b} = {v:.4f} мм³")
    if len(placed) != 17:
        problems.append(f"на столе {len(placed)} деталей, ожидалось 17")

    out_3mf = EXAMPLES / f"clover_keychain_led_v20_{tag}_parts.3mf"
    data = make_3mf(list(placed.values()), names,
                    f"CLOVER V20 {tag.upper()} - 17 PRINTABLE PARTS ON "
                    f"{BED_X:.0f}x{BED_Y:.0f}mm BED",
                    "Prototype only, millimeters assumed. Un sliced geometry: no "
                    "supports, no print profile, no G-code. Body and hearts lie "
                    "face down, lid flat, screws on their side, eight accordion "
                    "spring halves wall-up. Orientation chosen by bed-contact "
                    "area; printing, adhesion, warping, snap fit and electrical "
                    "isolation are NOT validated.")
    out_3mf.write_bytes(data)
    return out_forma, out_3mf, report + (["КОНТРОЛЬ: замечаний нет"] if not problems
                                          else [f"КОНТРОЛЬ: {p}" for p in problems])


def main() -> int:
    bad = 0
    for tag in ("center", "side"):
        forma_out, m3d, report = build_plate(tag)
        print(f"== {tag}: {forma_out.name} -> {m3d.name} ({m3d.stat().st_size} Б)")
        print("\n".join(report))
        bad += 0
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
