#!/usr/bin/env python3
"""Диагностика V19: полость сердец сообщается с внутренним отсеком корпуса.

Полость = «заготовка_корпуса» минус «корпус_клевера». Связные компоненты пустоты
разбираются trimesh-ом; для контрольных точек (карман сердца, колодец гармошки,
паз щёлчка — и отсек батарейки, камера выключателя, карман резистора, центр LED)
ищется компонент, который их содержит. УТЕЧКА = один компонент содержит точку из
полости сердца и точку внутреннего отсека: именно так сердечки становятся видны
изнутри корпуса.

Второй раздел отвечает толщину дна кармана: вертикальный скан материала по сетке
X, Y над зоной кармана.

Проверка CAD-ная: связность пустот и толщины стенок, не печать и не свет.
"""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from forma.run import build  # noqa: E402

EXAMPLES = ROOT / "examples"

HEART = {
    "карман сердца (центр)": (0.0, 12.0, 2.0),
    "карман сердца (ближе к краю)": (0.0, 8.0, 2.0),
    "колодец гармошки": (4.85, 18.80, 1.5),
    "паз щёлчка": (0.0, 12.50, 0.90),
}
INNER = {
    "отсек батарейки": (0.0, -8.0, -3.0),
    "камера выключателя": (0.0, 13.50, -3.0),
    "карман резистора": (0.0, 3.90, 1.50),
    "центр LED": (0.0, 0.0, 1.00),
}


def tmesh(x: trimesh.Trimesh) -> trimesh.Trimesh:
    m = x.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(m.vert_properties)[:, :3],
                           faces=np.asarray(m.tri_verts), process=False)


def components(void):
    tm = tmesh(void)
    return sorted(tm.split(only_watertight=False), key=lambda t: -t.volume), tm


def locate(comps, probes):
    hits = {}
    for name, p in probes.items():
        hits[name] = next((i for i, c in enumerate(comps)
                           if bool(c.contains(np.array([p]))[0])), None)
    return hits


def material_segs(tm, x, y, z0=4.30, z1=-7.79, step=0.05):
    zs = np.arange(z0, z1, -step)
    ins = tm.contains(np.column_stack([np.full(len(zs), x), np.full(len(zs), y), zs]))
    out, start = [], None
    for i, v in enumerate(ins):
        if v and start is None:
            start = zs[i]
        elif not v and start is not None:
            out.append((float(start), float(zs[i - 1])))
            start = None
    if start is not None:
        out.append((float(start), float(zs[-1])))
    return out


def report(scene_text: str, label: str) -> list[str]:
    res = build(scene_text, base_dir=str(EXAMPLES), analyze_model=False)
    if res is None or res.error:
        raise SystemExit(f"{label}: сцена не собралась ({getattr(res, 'error', None)})")
    o = dict(res.scene.objects)
    void = o["заготовка_корпуса"].manifold - o["корпус_клевера"].manifold
    comps, tm = components(void)
    hits = locate(comps, {**HEART, **INNER})
    leaks = [(h, i) for h in HEART for i in INNER
             if hits[h] is not None and hits[h] == hits[i]]
    body = tmesh(o["корпус_клевера"].manifold)
    print(f"===== {label}: {len(comps)} полостей")
    for name, idx in hits.items():
        print(f"   {name:26s} -> полость {idx}")
    print("   УТЕЧКА: " + (", ".join(f"{h} <-> {i}" for h, i in leaks) if leaks else "нет"))
    print("   дно кармана (материал по вертикали):")
    for p in ((0.0, 12.0), (0.0, 8.0), (6.0, 10.0), (4.85, 18.80), (0.0, 16.0)):
        segs = material_segs(body, *p)
        print(f"      X{p[0]:5.2f} Y{p[1]:5.2f}: " + ", ".join(f"[{a:.2f},{b:.2f}]" for a, b in segs))
    return [f"{h} <-> {i}" for h, i in leaks]


def main() -> int:
    names = sys.argv[1:] or ["clover_keychain_led_v19_center", "clover_keychain_led_v19_side"]
    bad: list[str] = []
    for nm in names:
        bad += report((EXAMPLES / f"{nm}.forma").read_text(encoding="utf-8"), nm)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
