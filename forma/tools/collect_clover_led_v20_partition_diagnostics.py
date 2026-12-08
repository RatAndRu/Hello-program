#!/usr/bin/env python3
"""Диагностика V20: перегородка под сердцами и доступ проводов к LED.

Три проверки, каждая печатается отдельным блоком:

1) ПЕРЕГОРОДКА (требование «в корпусе не должно быть видно сердечек»).
   Пустоты изделия = заготовка корпуса минус готовый корпус. Полость
   эродируется шаром 0,30 мм (minkowski_difference) и разрезается на
   связные компоненты; зонды внутри четырёх карманов сердец и зонды
   внутренней полости должны попасть в РАЗНЫЕ компоненты. Эрозия нужна,
   чтобы тонкая щель (меньше диаметра шара) не считалась проходом.

2) ПЛИТА. Вдоль вертикальных лучей в полосе Z DECK_ZN..DECK_VRH
   измеряется сплошность материала под каждым из четырёх карманов:
   минимум по сетке и толщина под днищем паза щёлчка.

3) ПРОВОДА К LED (только центральный вариант). Шаром Ø0,25 / Ø0,60
   проверяется, что материал юбки снят: проход есть и к кольцевой щели
   вокруг седла, и к ножкам светодиода, и из отсека батарейки.

Запуск:  .venv/bin/python forma/tools/collect_clover_led_v20_partition_diagnostics.py [радиус эрозии, мм]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from forma.run import build  # noqa: E402

import make_clover_led_v20_partition as v20  # noqa: E402

EXAMPLES = ROOT / "examples"
ERODE = float(sys.argv[1]) if len(sys.argv) > 1 else 0.30
VARIANTS = ("center", "side")
# зонды полостей сердец (X, Y, Z) — внутри кармана, над дном 1,20 мм
POCKET_PROBES = {
    "карман верх": (0.0, 12.0, 2.00),
    "карман низ": (0.0, -12.0, 2.00),
    "карман право": (12.0, 0.0, 2.00),
    "карман лево": (-12.0, 0.0, 2.00),
}
# зонды внутренней пустоты корпуса
INNER_PROBES = {
    "отсек батарейки": (0.0, -8.0, -3.00),
    "облегчение центр": (0.0, 0.0, -3.00),
    "камера выключателя": (0.0, 13.5, -3.00),
}
# сетка измерения плиты (шаг 1,0 мм) и опорные точки
DECK_GRID = [(x, y) for x in np.arange(-10.0, 10.01, 1.0)
             for y in np.arange(4.5, 22.01, 1.0)]
DECK_SPOTS = {"середина лепестка": (0.0, 8.0), "у колодца": (0.0, 18.0),
              "дно паза": (0.0, 12.0), "правый лепесток": (6.0, 10.0),
              "нижний лепесток": (0.0, -12.0)}
# Кольцевой канал 3,80..4,45 мм в слое плиты 0,25..1,20 мм: провод идёт по
# всему кругу вокруг седла. Углы 0 и 180 заняты лапками-зажимами LED (это
# материал корпуса, так и задумано), поэтому пробы — на шести свободных углах.
RING_R = 4.125
RING_ANGLES = (30, 90, 150, 210, 270, 330)


def mesh_of(manifold) -> trimesh.Trimesh:
    """Manifold -> trimesh без авто-обработки (сохраняет компоненты)."""
    data = manifold.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(data.vert_properties)[:, :3],
                           faces=np.asarray(data.tri_verts), process=False)


def deck_thickness(mesh: trimesh.Trimesh, x: float, y: float) -> float:
    """Суммарная толщина материала в полосе плиты по вертикальному лучу."""
    zs = np.arange(v20.DECK_VRH - 0.01, v20.DECK_ZN - 0.05, -0.03)
    pts = np.column_stack([np.full(len(zs), x), np.full(len(zs), y), zs])
    step = zs[0] - zs[1]
    return round(float(step * mesh.contains(pts).sum()), 2)


def eroded_components(void_manifold):
    """Связные компоненты пустоты после эрозии шаром ERODE мм."""
    import manifold3d as mf

    eroded = void_manifold.minkowski_difference(mf.Manifold.sphere(ERODE, 12))
    comps = mesh_of(eroded).split(only_watertight=False)
    return sorted((c for c in comps if abs(c.volume) > 3.0),
                  key=lambda c: -abs(c.volume))


def probe_partition(tag: str) -> bool:
    """Требование (b): полости сердец изолированы от внутренней пустоты."""
    result = build((EXAMPLES / f"clover_keychain_led_v20_{tag}.forma").read_text(
        encoding="utf-8"), base_dir=str(EXAMPLES), analyze_model=False)
    assert result.scene is not None, f"{tag}: сцена не собралась"
    objs = dict(result.scene.objects)
    void = objs["заготовка_корпуса"].manifold - objs["корпус_клевера"].manifold
    comps = eroded_components(void)
    labels = {}
    for name, point in {**POCKET_PROBES, **INNER_PROBES}.items():
        hit = [i for i, c in enumerate(comps)
               if c.contains(np.array([list(point)]))[0]]
        labels[name] = hit[0] if hit else None
    pockets = {v for k, v in labels.items() if k.startswith("карман") and v is not None}
    inner = {v for k, v in labels.items() if not k.startswith("карман") and v is not None}
    leak = sorted(pockets & inner)
    print(f"[перегородка {tag}] компонентов пустоты после эрозии {ERODE} мм: {len(comps)}")
    print("   объёмы, мм³:", [round(abs(c.volume), 1) for c in comps[:8]])
    for name, value in labels.items():
        print(f"   {name:20s} -> компонента {value}")
    print("   УТЕЧКА КАРМАН->ВНУТРЕННЯЯ ПОЛОСТЬ:", "ДА" if leak else "НЕТ",
          f"(общие компоненты {leak})" if leak else "")
    body = mesh_of(objs["корпус_клевера"].manifold)
    grid = [deck_thickness(body, x, y) for x, y in DECK_GRID]
    print(f"   плита по сетке {len(DECK_GRID)} точек: min {min(grid):.2f} мм, "
          f"медиана {float(np.median(grid)):.2f} мм, "
          f"точек тоньше 0,40 мм: {sum(1 for v in grid if v < 0.40)}")
    for name, (x, y) in DECK_SPOTS.items():
        print(f"      {name:18s} X{x:5.1f} Y{y:5.1f}: {deck_thickness(body, x, y):.2f} мм")
    return not leak


def probe_wires() -> bool:
    """Требование (c): провода из отсека доходят до ножек LED."""
    import manifold3d as mf

    txt = (EXAMPLES / "clover_keychain_led_v20_center.forma").read_text(encoding="utf-8")
    objs = dict(build(txt, base_dir=str(EXAMPLES), analyze_model=False).scene.objects)
    body = objs["корпус_клевера"].manifold
    ring = objs["юрка_LED_кольцо"].manifold
    rb = np.array(ring.bounding_box()).reshape(2, 3)
    print("[проверка проводов: Ø0,50 — обязательный минимум, Ø0,64 — справочно]")
    print(f"[провода к LED] снято кольцо {ring.volume():.2f} мм³, "
          f"X ±{rb[1][0]:.2f}, Z {rb[0][2]:.2f}..{rb[1][2]:.2f}")

    def probe(x, y, z, radius, height=0.20, label=""):
        """Стоит ли цилиндр Ø(2r) x h в пустоте корпуса."""
        # Manifold.cylinder центрирован по XY в нуле, поэтому сдвиг = центр
        rod = mf.Manifold.cylinder(height, radius, radius, 48)
        rod = rod.translate([x, y, z - height / 2])
        free = (rod ^ body).volume() < 1e-6
        return free, label

    ok = True
    for radius, required in ((0.25, True), (0.32, False)):
        free, blocked = [], []
        for ang in RING_ANGLES:
            x = RING_R * np.cos(np.radians(ang))
            y = RING_R * np.sin(np.radians(ang))
            good, _ = probe(x, y, 0.70, radius, 0.20)
            (free if good else blocked).append(f"угол {ang}")
        print(f"   канал Ø{2 * radius:.2f}: свободно {len(free)}/6, "
              f"закрыто: {blocked or 'нет'}")
        if required:
            ok = ok and not blocked
    # вертикальный провод Ø0,5 от потолка отсека вверх через весь слой плиты
    good, _ = probe(0.0, -RING_R, 0.72, 0.25, 0.94)
    print("   вертикальный проход Ø0,50 через слой плиты (отсек -> канал):",
          "ЕСТЬ" if good else "НЕТ")
    ok = ok and good
    for label, x, y, z in (("ножки LED r2,2", 0.0, -2.20, 1.50),
                           ("ножки LED r1,6", 0.0, -1.60, 1.00),
                           ("отсек батарейки", 0.0, -8.00, 0.00)):
        good, _ = probe(x, y, z, 0.25, 0.20)
        print(f"   {label}: {'свободно' if good else 'закрыто'}")
        ok = ok and good
    touch = (objs["макет_LED"].manifold ^ body).volume()
    print(f"   светодиод ∩ корпус = {touch:.4f} мм³")
    return ok and touch < 1e-6


def main() -> int:
    if len(sys.argv) > 2 and sys.argv[2] == "wires":
        wires = probe_wires()
        print("ИТОГ: провода к LED —", "OK" if wires else "ЗАКРЫТО")
        return 0 if wires else 1
    sealed = all([probe_partition(tag) for tag in VARIANTS])
    wires = probe_wires()
    print("ИТОГ: перегородка —", "OK" if sealed else "УТЕЧКА",
          "| провода к LED —", "OK" if wires else "ЗАКРЫТО")
    return 0 if (sealed and wires) else 1


if __name__ == "__main__":
    raise SystemExit(main())
