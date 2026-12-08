#!/usr/bin/env python3
"""Экспорт V20: восемь пружин-гармошек отдельными деталями в 3MF (печать лёжа).

Пружина V20 — единственная деталь, которую печатают отдельно от сердца: она
защёлкивается двумя штифтами в глухие гнёзда дна шляпки. Раскладка берётся из
`clover_keychain_led_v20_springs_plate.forma`, где каждая гармошка повёрнута на
-90° вокруг X, то есть лежит на столе стенкой вверх: высота стенки 1,00 мм,
толщина полки и окно по 0,42 мм, но полок четыре (шаг витка 0,84 мм, высота
гармошки 2,94 мм) — на 0,84 мм длиннее V19, потому что посадку углубили. В таком виде у детали нет ни нависаний, ни
мостов — поддержки не нужны.

3MF содержит только geometric-часть (миллиметры, Z вверх, 8 отдельных объектов
в build, цвет сохранён). Принт-профиля, G-code и настрое слайсера здесь нет:
факт печати, упругость материала и ресурс защёлки НЕ проверены.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from forma.run import build  # noqa: E402
from export_clover_led_inset_clicker_prototype import make_3mf  # noqa: E402

EXAMPLES = ROOT / "examples"
PLATE = EXAMPLES / "clover_keychain_led_v20_springs_plate.forma"
OUT = EXAMPLES / "clover_keychain_led_v20_springs.3mf"

RU_EN = {"верх": "TOP", "право": "RIGHT", "низ": "BOTTOM", "лево": "LEFT"}
RU_STOR = {"п": "OUTER", "л": "INNER"}

NAMES: dict[str, str] = {}
for _i, (_ru, _en) in enumerate(RU_EN.items(), start=1):
    for _stor, _side in RU_STOR.items():
        NAMES[f"пружина_{_ru}_{_stor}_стол"] = f"{_i:02d}_SPRING_{_en}_{_side}_LEG"

MAX_WALL_HEIGHT = 1.05   # стенка пружины лёжа = ширина витка
MIN_SPRING_VOLUME = 4.00   # мм³ на одну половину: 4 полки вместо 3


def plate_objects():
    result = build(PLATE.read_text(encoding="utf-8"), base_dir=str(EXAMPLES), analyze_model=False)
    if result is None:
        raise SystemExit(f"Сцена {PLATE.name} не собралась")
    solids = {}
    for name in NAMES:
        obj = result.scene.objects.get(name)
        if obj is None or obj.manifold is None:
            raise SystemExit(f"В раскладке нет детали «{name}»")
        solids[name] = obj
    return solids


def check(solids) -> list[str]:
    """Отчёт по раскладке: высота стенки, замкнутость, пересечения между деталями."""
    notes: list[str] = []
    for name, obj in solids.items():
        mesh = obj.manifold.to_mesh()
        z = mesh.vert_properties[:, 2]
        height = z.max() - z.min()
        if obj.manifold.volume() < MIN_SPRING_VOLUME:
            notes.append(f"{name}: объём {obj.manifold.volume():.2f} мм³ < {MIN_SPRING_VOLUME:.2f}")
        if height > MAX_WALL_HEIGHT:
            notes.append(f"{name}: высота {height:.2f} мм > {MAX_WALL_HEIGHT:.2f} — деталь не лежит")
        if 'NoError' not in str(obj.manifold.status()):
            notes.append(f"{name}: статус геометрии {obj.manifold.status()}")
    items = list(solids.items())
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            inter = (items[i][1].manifold ^ items[j][1].manifold).volume()
            if inter > 1e-6:
                notes.append(f"{items[i][0]} ∩ {items[j][0]} = {inter:.3f} мм³ — детали слиплись")
    return notes


def main() -> int:
    solids = plate_objects()
    notes = check(solids)
    data = make_3mf(
        solids.values(),
        NAMES,
        "CLOVER KEYCHAIN V20 - FOUR TURN ACCORDION SPRINGS PRINT FLAT NO SUPPORT",
        "Separate return springs for the V20 clover keychain (center and side LED "
        "share them). Compared with V19 every flexure gained one turn: four "
        "shelves of 0.42 mm at a 0.84 mm pitch, total height 2.94 mm, so the "
        "printed part is 0.84 mm longer and sits in a deeper pocket. Each "
        "flexure lies on its side: wall height 1.0 mm, shelf thickness and "
        "window 0.42 mm, so there is no overhang and no support is needed. Two Ø0.74 pins per spring snap into blind Ø0.70 sockets in the "
        "underside of the heart cap. Geometry only: printing, spring rate, material "
        "fatigue and assembly force are NOT tested.",
    )
    OUT.write_bytes(data)
    print(f"Wrote {OUT} ({len(data)} bytes, {len(NAMES)} parts)")
    if notes:
        print("ЗАМЕЧАНИЯ РАСКЛАДКИ:")
        for n in notes:
            print("  -", n)
        return 1
    print("Раскладка проверена: 8 деталей лёжа, высота стенки <= 1,05 мм, пересечений нет.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
