#!/usr/bin/env python3
"""Клев V21: печатные плиты (9 деталей вместо 17) + 3MF на стол 170x120 мм.

V21 отказался от отдельных гармошек: упругий элемент — скоба (перевёрнутая
U), напечатанная ЗАЦЕЛО за одно целое с сердцем. Поэтому печатных деталей
девять: корпус, крышка, ползунок, два винта и четыре сердца со скобами.

За основу взята плита V20 (forma/tools/export_clover_led_v20_parts.py): те же
помощники выбора ориентации по площади контакта со столом и та же упаковка
полками. Отличия: нет блока пружин, другие подписи и другой текст заголовка.

Запуск:  timeout 900 .venv/bin/python -u forma/tools/export_clover_led_v21_parts.py
Результат: forma/examples/clover_keychain_led_v21_{center,side}_parts.{forma,3mf}
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import export_clover_led_v20_parts as v20  # noqa: E402
from forma.run import build  # noqa: E402

EXAMPLES = ROOT / "examples"
BED_X, BED_Y, GAP = v20.BED_X, v20.BED_Y, v20.GAP

PRINT_ORDER = ["корпус_клевера", "крышка_клевера", "лист_верх", "лист_право",
               "лист_низ", "лист_лево", "ползунок", "винт_левый", "винт_правый"]
LABELS = {n: v20.LABELS[n] for n in PRINT_ORDER}
PLAN = {n: v20.PLAN[n] for n in PRINT_ORDER}
HIDDEN = ["макет_отсека", "макет_условного_рычага", "макет_LED", "макет_резистора"]


def build_plate(tag: str) -> tuple[Path, Path, list[str]]:
    src = EXAMPLES / f"clover_keychain_led_v21_{tag}.forma"
    txt = src.read_text(encoding="utf-8")
    objs = dict(build(txt, base_dir=str(EXAMPLES), analyze_model=False).scene.objects)
    report: list[str] = []
    parts = []
    for name, allowed in PLAN.items():
        best, _rows = v20.pick_orientation(v20._mesh(objs[name]), allowed)
        share, height, op, fx, fy = best
        parts.append((name, op, fx, fy, height))
        turn = ("без поворота" if op[0] == "none"
                else f"поворот {op[2]}° вокруг {op[1].upper()}")
        report.append(f"  {name:16s} {turn:22s} пятно {share:5.3f} "
                      f"габарит {fx:6.2f}x{fy:6.2f} высота {height:5.2f}")

    place, x, y, row_h = {}, GAP, GAP, 0.0
    for name, op, fx, fy, h in sorted(parts, key=lambda p: -p[3]):
        if x + fx + GAP > BED_X:
            x, y, row_h = GAP, y + row_h + GAP, 0.0
        place[name] = (x, y)
        row_h = max(row_h, fy)
        x += fx + GAP
    used_y = y + row_h + GAP

    rows = [f"#  {i:02d} {LABELS[n]}: {report[i - 1].split('  ', 1)[1].strip()}"
            for i, n in enumerate(PRINT_ORDER, start=1)]
    head = "\n".join([
        f"# КЛЕВЕР V21 {tag.upper()}: РАСКЛАДКА 9 ПЕЧАТНЫХ ДЕТАЛЕЙ НА СТОЛ "
        f"{BED_X:.0f}x{BED_Y:.0f} ММ (занято {used_y:.1f} мм по глубине).",
        f"# Сцена = сборка V21 ({src.name}) плюс блок на_столе_*; сама сборка",
        "# скрыта (hide) — печатать её нельзя. Макеты электроники (отсек,",
        "# рычаг, LED, резистор) в раскладку не входят: их не печатают.",
        f"# Зазор между деталями {GAP:.0f} мм. Ориентации подобраны по площади",
        "# контакта с столом (сетка 1 мм, проба в 0,05 мм над столом):",
        *rows,
        "# скобы-пружины печатаются вместе с сердцем (отдельных деталей нет),",
        "# поэтому V21 даёт 9 деталей вместо 17 в V20 (восемь половин гармошек",
        "# исчезли). Печать, адгезия, нависания, поддержки и ресурс защёлок",
        "# НЕ проверены.",
        "", ""])

    block = ["# ------------------------- РАСКЛАДКА НА СТОЛ -------------------------"]
    for name in list(PLAN) + HIDDEN:
        if name in objs:
            block.append(f"hide {name}")
    block.append("")
    LAB = {f"на_столе_{LABELS[n]}": (f"{i:02d}", LABELS[n])
           for i, n in enumerate(PRINT_ORDER, start=1)}
    for name, op, fx, fy, h in sorted(parts, key=lambda p: -p[3]):
        px, py = place[name]
        base = name
        if op[0] != "none":
            block.append(f"пов_{name} = rotate [{name}] angle={op[2]} axis={op[1]}")
            base = f"пов_{name}"
        lo = np.array(objs[name].manifold.bounding_box()).reshape(2, 3)
        tlo = v20._matrix(op) @ np.append(lo[0], 1.0)
        when = v20._matrix(op) @ np.append(lo[1], 1.0)
        xlo, ylo = min(tlo[0], when[0]), min(tlo[1], when[1])
        zmin = min(tlo[2], when[2])
        block.append(f"на_столе_{LABELS[name]} = translate [{base}] "
                     f"offset=[{px - xlo:.2f},{py - ylo:.2f},{-zmin:.2f}]")

    out_forma = EXAMPLES / f"clover_keychain_led_v21_{tag}_parts.forma"
    out_forma.write_text(head + txt + "\n\n" + "\n".join(block) + "\n",
                          encoding="utf-8")

    pobjs = dict(build(out_forma.read_text(encoding="utf-8"),
                       base_dir=str(EXAMPLES), analyze_model=False).scene.objects)
    placed = {n: o for n, o in pobjs.items() if n.startswith("на_столе_")}
    names = {n: f"{num}_V21_{tag.upper()}_{lab.upper()}"
             for n, (num, lab) in LAB.items() if n in placed}
    problems = []
    if set(names) != set(placed):
        problems.append(f"подписано не всё: {sorted(set(placed) ^ set(names))}")
    for n, o in placed.items():
        bb = np.array(o.manifold.bounding_box()).reshape(2, 3)
        if bb[0][2] > 1e-6:
            problems.append(f"{n}: нижняя грань Z={bb[0][2]:.3f} не на столе")
        if bb[1][0] > BED_X - GAP / 2 or bb[1][1] > BED_Y - GAP / 2 \
                or bb[0][0] < -1e-6 or bb[0][1] < -1e-6:
            problems.append(f"{n}: выходит за стол {bb.tolist()}")
    keys = list(placed)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            v = (placed[a].manifold ^ placed[b].manifold).volume()
            if v > 1e-6:
                problems.append(f"пересечение {a} x {b} = {v:.4f} мм³")
    if len(placed) != 9:
        problems.append(f"на столе {len(placed)} деталей, ожидалось 9")

    out_3mf = EXAMPLES / f"clover_keychain_led_v21_{tag}_parts.3mf"
    data = v20.make_3mf(list(placed.values()), names,
                        f"CLOVER V21 {tag.upper()} - 9 PRINTABLE PARTS ON "
                        f"{BED_X:.0f}x{BED_Y:.0f}mm BED",
                        "Prototype only, millimeters assumed. Un sliced geometry: "
                        "no supports, no print profile, no G-code. Body and hearts "
                        "lie face down, lid flat, screws on their side. The "
                        "single-turn bracket springs are printed integral to the "
                        "hearts, so V21 has nine parts instead of seventeen. "
                        "Printing, adhesion, warping, snap fit and electrical "
                        "isolation are NOT validated.")
    out_3mf.write_bytes(data)
    return out_forma, out_3mf, report + (["КОНТРОЛЬ: замечаний нет"] if not problems
                                         else [f"КОНТРОЛЬ: {p}" for p in problems])


def main() -> int:
    for tag in ("center", "side"):
        forma_out, m3d, report = build_plate(tag)
        print(f"== {tag}: {forma_out.name} -> {m3d.name} ({m3d.stat().st_size} Б)")
        print("\n".join(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
