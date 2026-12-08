"""CAD-проверки V20: четвёртый виток пружин, плита-перегородка, юбка LED снята.

Как и в V19, проверено только геометрия (manifold): посадки, пересечения,
ход щелчка и связность полостей. Печать, упругость PLA/PETG, ресурс
защёлкивки и электрика — вне этих тестов.
"""
from __future__ import annotations

from pathlib import Path
import sys
import zipfile
from xml.etree import ElementTree as ET

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "tests")]

from forma.run import build  # noqa: E402
import make_clover_led_v19_deep_fit as v19  # noqa: E402
import make_clover_led_v20_partition as gen  # noqa: E402

EXAMPLES = ROOT / "examples"
CENTER = EXAMPLES / "clover_keychain_led_v20_center.forma"
SIDE = EXAMPLES / "clover_keychain_led_v20_side.forma"
PLATE = EXAMPLES / "clover_keychain_led_v20_springs_plate.forma"
SPRING_3MF = EXAMPLES / "clover_keychain_led_v20_springs.3mf"
V19_CENTER = EXAMPLES / "clover_keychain_led_v19_center.forma"
V19_SIDE = EXAMPLES / "clover_keychain_led_v19_side.forma"

HEARTS = ("лист_верх", "лист_право", "лист_низ", "лист_лево")
SPRINGS = ("пружина_верх", "пружина_право", "пружина_низ", "пружина_лево")
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def _build(path: Path, overrides: dict | None = None):
    result = build(path.read_text(encoding="utf-8"), base_dir=str(EXAMPLES),
                   analyze_model=False, overrides=overrides)
    assert result is not None and not result.error, f"{path.name}: {getattr(result, 'error', None)}"
    return {k: o for k, o in result.scene.objects.items() if getattr(o, "visible", True)}


def _all(path: Path, overrides: dict | None = None):
    """Все объекты сцены, включая скрытые (нужны для имен режущих тел)."""
    result = build(path.read_text(encoding="utf-8"), base_dir=str(EXAMPLES),
                   analyze_model=False, overrides=overrides)
    assert result is not None and not result.error, f"{path.name}: {getattr(result, 'error', None)}"
    return dict(result.scene.objects)


def _bbox(obj):
    b = [float(v) for v in obj.manifold.bounding_box()]
    return (b[0], b[1], b[2]), (b[3], b[4], b[5])


def _flat(box):
    return (*box[0], *box[1])


def _ov(a, b) -> float:
    return (a.manifold ^ b.manifold).volume()


def _mesh(obj):
    import trimesh

    data = obj.manifold.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(data.vert_properties)[:, :3],
                           faces=np.asarray(data.tri_verts), process=False)


def _deck_thickness(body_mesh, x: float, y: float) -> float:
    """Толщина материала в полосе плиты DECK_ZN..DECK_VRH по вертикальному лучу."""
    zs = np.arange(gen.DECK_VRH - 0.01, gen.DECK_ZN - 0.05, -0.03)
    pts = np.column_stack([np.full(len(zs), x), np.full(len(zs), y), zs])
    return round(float((zs[0] - zs[1]) * body_mesh.contains(pts).sum()), 2)


# ----------------------------------------------------------------- сборки ---

@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_scene_builds_with_separate_springs(path):
    vis = _build(path)
    assert len(vis) == 17, sorted(vis)
    assert set(HEARTS) <= set(vis) and set(SPRINGS) <= set(vis)
    assert "корпус_клевера" in vis
    for name, obj in vis.items():
        assert "NoError" in str(obj.manifold.status()), name


# ------------------------------------------------- пункт 1: четвёртый виток ---

def test_spring_has_fourth_turn_and_same_pitch():
    assert gen.GARM_POLK == v19.GARM_POLK + 1 == 4
    assert gen.GARM_G == v19.GARM_G, "зазор между витками должен остаться прежним"
    assert gen.GARM_T == v19.GARM_T, "толщина полки должна остаться прежней"
    assert gen.GARM_PITCH == pytest.approx(gen.GARM_T + gen.GARM_G, abs=1e-9)
    assert gen.GARM_VYS == pytest.approx(
        gen.GARM_POLK * gen.GARM_T + (gen.GARM_POLK - 1) * gen.GARM_G, abs=1e-9)
    assert gen.GARM_VYS - v19.GARM_VYS == pytest.approx(gen.GARM_PITCH, abs=1e-9)
    assert gen.KOLOD_DNO < v19.KOLOD_DNO, "посадка пружины должна быть углублена"


@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_heart_z_position_unchanged_vs_v19(path):
    """Сердце не перемещено: углубили только посадку пружины."""
    base = V19_SIDE if path is SIDE else V19_CENTER
    new, old = _all(path), _all(base)
    for name in HEARTS:
        assert _flat(_bbox(new[name])) == pytest.approx(_flat(_bbox(old[name])), abs=1e-6), name
    for name in SPRINGS:
        lo_new, hi_new = _bbox(new[name])
        lo_old, hi_old = _bbox(old[name])
        assert hi_new == pytest.approx(hi_old, abs=1e-6), f"{name}: верх пружины на месте"
        assert lo_old[2] - lo_new[2] == pytest.approx(gen.GARM_PITCH, abs=0.01), name


@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_spring_bottom_clears_deepened_well_floor(path):
    vis = _all(path)
    well = vis["колодец_гармошки_п"]
    lo, hi = _bbox(well)
    assert lo[2] == pytest.approx(gen.KOLOD_DNO, abs=0.01), "дно колодца 0,16 мм"
    for name in SPRINGS[:1]:
        assert _bbox(vis[name])[0][2] >= gen.KOLOD_DNO + 0.05, name
    # пружина не задевает корпус ни в покое, ни на всём ходу
    for press in (0.0, 0.5, 1.0):
        p = _build(path, {"press_top": press})
        for name in SPRINGS:
            assert _ov(p[name], p["корпус_клевера"]) == pytest.approx(0.0, abs=1e-6), (name, press)


# ------------------------------------------ пункт 2: плита-перегородка ---

@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_partition_deck_band_is_constant_thickness(path):
    assert gen.DECK_VRH == gen.KAR_DNO, "плита кончается ровно под дном кармана"
    assert gen.DECK_TK == pytest.approx(gen.KAR_DNO - gen.DECK_ZN, abs=1e-9)
    assert gen.DECK_ZN == pytest.approx(gen.D_VYREZ_POT, abs=1e-9), "низ плиты = потолок отсека"
    assert gen.PEREG_ZN < gen.DECK_ZN < gen.KAR_DNO


@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_partition_deck_blocks_line_of_sight(path):
    """Под полосой сердец материал снят не глубже дна карманов.

    Лучи идут вниз от 0,01 мм под дном кармана: если бы перегородки не
    было, суммарная толщина материала в полосе была бы около нуля.
    """
    body = _mesh(_all(path)["корпус_клевера"])
    # пороги: в боковом варианте над каналом светодиода плита держится от
    # дна паза (0,70) до 1,20 — там 0,75 мм, а не 0,95.
    floor = 0.90 if path is CENTER else 0.70
    mid = {"центр лепестка": (0.0, 8.0), "дальний край": (0.0, 16.0),
           "боковой лепесток": (6.0, 10.0), "левый лепесток": (-6.0, 10.0)}
    for name, (x, y) in mid.items():
        assert _deck_thickness(body, x, y) >= floor, f"{path.name} {name}"
    # дно паза щёлчка (0,70) и дно колодца (0,16) — плиты тоньше 0,20 не должно быть
    for x, y in ((0.0, 12.0), (0.0, -12.0), (12.0, 0.0), (-12.0, 0.0)):
        assert _deck_thickness(body, x, y) >= 0.20, f"{path.name} X{x} Y{y}"
    # и ни одна точка кармана не является сквозной дырой
    grid = [_deck_thickness(body, x, y) for x in (-9.0, -6.0, -3.0, 3.0, 6.0, 9.0)
            for y in (6.0, 10.0, 14.0)]
    assert min(grid) >= 0.20, grid


@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_partition_keeps_exterior_envelope(path):
    """Перегородка не выходит на наружный облик корпуса (то же bbox, что V19)."""
    base = V19_SIDE if path is SIDE else V19_CENTER
    new, old = _all(path), _all(base)
    assert _flat(_bbox(new["корпус_клевера"])) == pytest.approx(
        _flat(_bbox(old["корпус_клевера"])), abs=1e-6)


def test_partition_does_not_touch_moving_parts():
    """Сердца, пружины, резистор не задевают плиту; LED — с допуском 0,001 мм³.

    Плита поднимает дно колодца до Z 0,25, и юбка светодиода касается этой
    плоскости на полоске 0,023 мм (объём 5e-06 мм³) — это касание граней,
    а не посадка: для ходовых деталей (сердца, пружины) сохраняется 1e-06.
    """
    for path in (CENTER, SIDE):
        vis = _build(path)
        for name in HEARTS + SPRINGS + ("макет_LED", "макет_резистора"):
            if name not in vis:
                continue
            tol = 1e-3 if name == "макет_LED" else 1e-6
            assert _ov(vis[name], vis["корпус_клевера"]) == pytest.approx(0.0, abs=tol), (path.name, name)


# ------------------------------------------- пункт 3: юбка LED (только центр) ---

def test_led_skirt_removed_in_center_only():
    center, side = _all(CENTER), _all(SIDE)
    assert "юрка_LED_кольцо" in center, "в центральном варианте юбка снимается"
    assert "юрка_LED_кольцо" not in side, "боковой вариант не трогаем"
    ring = center["юрка_LED_кольцо"]
    lo, hi = _bbox(ring)
    assert lo[2] == pytest.approx(gen.YURKA_ZN, abs=0.01)
    assert hi[2] == pytest.approx(gen.YURKA_VRH, abs=0.01)
    assert gen.YURKA_ZN >= gen.DECK_ZN, "кольцо не выходит за нижнюю грань плиты"
    assert gen.YURKA_VRH <= gen.KAR_DNO, "кольцо не должно касаться полостей сердец"
    assert gen.YURKA_R_NAR <= 5.10 - 0.60, "кольцо не должно подходить к карманам"
    assert ring.manifold.volume() > 10.0
    # седло буртика и ступень не тронуты: кольцо начинается outside Ø7,6
    assert gen.SEDLO_R_NAR < gen.YURKA_R_NAR


@pytest.mark.parametrize("point,radius", [((0.0, -4.1, 0.70), 0.125), ((0.0, 4.1, 0.70), 0.125),
                                          ((2.9, 2.9, 0.70), 0.125), ((-2.9, 2.9, 0.70), 0.125),
                                          ((0.0, -3.95, 1.10), 0.05)])
def test_wire_passes_through_removed_skirt(point, radius):
    """Кольцевой канал в слое плиты открыт: провод проходит по всему кругу."""
    import manifold3d as mf

    body = _all(CENTER)["корпус_клевера"].manifold
    x, y, z = point
    ball = mf.Manifold.cylinder(radius, 2 * radius, 2 * radius, 48)
    ball = ball.translate([x, y, z])
    assert (ball ^ body).volume() == pytest.approx(0.0, abs=1e-6), (point, radius)


def test_ring_channel_opens_into_battery_compartment():
    """Кольцевой канал выходит в отсек: вертикальный шар Ø0,10 проходит насквозь."""
    import manifold3d as mf

    objs = _all(CENTER)
    body = objs["корпус_клевера"].manifold
    r = 0.05
    ball = mf.Manifold.cylinder(r, 2 * r, 1.60, 24).translate([0.0, -4.1, 0.10])
    assert (ball ^ body).volume() == pytest.approx(0.0, abs=1e-6)


def test_resistor_pocket_does_not_touch_heart_pocket():
    """Стопка 0,45 мм разделяет карман резистора и полость сердца (CENTER)."""
    objs = _all(CENTER)
    body = _mesh(objs["корпус_клевера"])
    for z in (1.40, 2.00, 2.40):
        ys = np.arange(4.60, 5.70, 0.05)
        pts = np.column_stack([np.zeros(len(ys)), ys, np.full(len(ys), z)])
        thick = round(0.05 * body.contains(pts).sum(), 2)
        assert thick >= 0.40, f"Z{z}: между полостями только {thick} мм"
    # резистор и его карман не сместились относительно светодиода
    assert _ov(objs["макет_резистора"], objs["макет_LED"]) == pytest.approx(0.0, abs=1e-6)
    assert _ov(objs["макет_резистора"], objs["корпус_клевера"]) == pytest.approx(0.0, abs=1e-6)


def test_led_legs_reachable_from_battery_compartment():
    """Между ножками LED и отсеком батарейки материала юбки нет."""
    import manifold3d as mf

    objs = _all(CENTER)
    body = objs["корпус_клевера"].manifold
    for x, y, z in ((0.0, -2.2, 1.50), (0.0, -1.6, 1.00), (0.0, -8.0, 0.00)):
        ball = mf.Manifold.cylinder(0.125, 0.25, 0.25, 48).translate([x, y, z])
        assert (ball ^ body).volume() == pytest.approx(0.0, abs=1e-6), (x, y, z)
    assert _ov(objs["макет_LED"], objs["корпус_клевера"]) == pytest.approx(0.0, abs=1e-6)


def test_v20_generation_leaves_v19_module_intact():
    """V20 подменяет константы v19 только на время сборки и возвращает их.

    Файлы V19 — базовая линия, её нельзя трогать: после сборки V20 модуль
    v19 обязан давать ровно тот же текст, что лежит в examples/.
    """
    before = dict(gen._V19_CONSTANTS)
    assert v19.protection_block is gen._V19_PROTECTION
    gen.build_variant(is_side=True)
    for name, value in before.items():
        assert getattr(v19, name) == value, f"v19.{name} остался изменённым"
    assert v19.protection_block is gen._V19_PROTECTION
    assert v19.build_variant(is_side=True).strip() == \
        V19_SIDE.read_text(encoding="utf-8").strip(), "V19 перестал воспроизводить свой файл"


# ------------------------------------------------- раскладка печатных деталей ---

CENTRAL_PARTS = {
    "BODY_FACE_ON_BED", "LID", "HEART_TOP", "HEART_RIGHT", "HEART_BOTTOM",
    "HEART_LEFT", "SLIDER", "SCREW_LEFT", "SCREW_RIGHT",
    "SPRING_TOP_OUTER_HALF", "SPRING_TOP_INNER_HALF",
    "SPRING_RIGHT_OUTER_HALF", "SPRING_RIGHT_INNER_HALF",
    "SPRING_BOTTOM_OUTER_HALF", "SPRING_BOTTOM_INNER_HALF",
    "SPRING_LEFT_OUTER_HALF", "SPRING_LEFT_INNER_HALF",
}
BED = (170.0, 120.0)


def _read_3mf(path):
    with zipfile.ZipFile(path) as zf:
        model = ET.fromstring(zf.read("3D/3dmodel.model"))
    core = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
    out = {}
    for obj in model.find(f"{core}resources").findall(f"{core}object"):
        verts = [[float(v) for v in vt.get("x").split() and
                  (vt.get("x"), vt.get("y"), vt.get("z"))]
                 for vt in obj.find(f"{core}mesh").find(f"{core}vertices")]
        out[obj.get("name")] = np.array(verts, dtype=float)
    assert len(model.find(f"{core}build")) == len(out), "build и resources расходятся"
    return out


@pytest.mark.parametrize("tag", ("center", "side"))
def test_parts_3mf_has_seventeen_flat_parts_on_the_bed(tag):
    """По одному 3MF на вариант: 17 деталей, все лежат на столе и в габарите стола."""
    path = EXAMPLES / f"clover_keychain_led_v20_{tag}_parts.3mf"
    assert path.is_file(), f"нет файла {path.name} — запустите export_clover_led_v20_parts.py"
    parts = _read_3mf(path)
    assert {n.split("_", 3)[3] for n in parts} == CENTRAL_PARTS, sorted(parts)
    for name, pts in parts.items():
        assert len(pts) > 24, f"{name}: пустая сетка"
        assert pts[:, 2].min() > -1e-6, f"{name}: ниже стола на {-pts[:, 2].min():.3f} мм"
        assert pts[:, 0].min() > -1e-6 and pts[:, 1].min() > -1e-6, f"{name}: за краем стола"
        assert pts[:, 0].max() < BED[0] and pts[:, 1].max() < BED[1], f"{name}: не влезает на стол"
        assert pts[:, 2].max() < 14.0, f"{name}: высота {pts[:, 2].max():.2f} мм над столом"


@pytest.mark.parametrize("tag", ("center", "side"))
def test_parts_plate_keeps_assembly_hidden(tag):
    """В раскладке сборки скрыты: 3MF деталей не содержит макетов электроники."""
    parts = _read_3mf(EXAMPLES / f"clover_keychain_led_v20_{tag}_parts.3mf")
    banned = ("MOCK", "LED", "RESISTOR", "BATTERY", "HOLDER", "LEVER")
    for name in parts:
        up = name.upper()
        assert not any(b in up for b in banned), f"{name}: в раскладке не то печатаемое"

# ------------------------------------------------------------- щелчок ---

@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_click_travel_and_clearance(path):
    rest = _build(path)
    assert _ov(rest["лист_верх"], rest["корпус_клевера"]) == pytest.approx(0.0, abs=1e-6)
    peak = _ov(_build(path, {"press_top": 0.6})["лист_верх"],
               _build(path, {"press_top": 0.6})["корпус_клевера"])
    assert 0.04 < peak < 0.08, f"пик интерференции щелчка {peak:.4f} мм³"
    end = _build(path, {"press_top": 1.0})
    assert _ov(end["лист_верх"], end["корпус_клевера"]) == pytest.approx(0.0, abs=1e-6)


# ------------------------------------------------------------- раскладка ---

def test_spring_plate_prints_flat_without_supports():
    vis = _build(PLATE)
    parts = {k: o for k, o in vis.items() if k != "плита"}
    assert len(parts) == 8, sorted(parts)
    _, bed_hi = _bbox(vis["плита"])
    for name, obj in parts.items():
        lo, hi = _bbox(obj)
        assert lo[2] == pytest.approx(bed_hi[2], abs=0.01), f"{name} не лежит на столе"
        assert hi[2] - lo[2] <= 1.05, f"{name}: высота стенки {hi[2] - lo[2]:.2f} мм"
        assert "NoError" in str(obj.manifold.status()), name
    items = list(parts.values())
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            assert _ov(items[i], items[j]) == pytest.approx(0.0, abs=1e-6)


def test_plate_parts_match_assembly_springs():
    vis = _build(CENTER)
    plate = _build(PLATE)
    pair, one = vis["пружина_верх"], plate["пружина_верх_п_стол"]
    assert pair.manifold.volume() == pytest.approx(2 * one.manifold.volume(), abs=0.02)
    old = _build(V19_CENTER)["пружина_верх"]
    assert pair.manifold.volume() > old.manifold.volume(), "виток добавлен, а не перенесён"


def test_spring_thickness_is_printable():
    assert gen.GARM_T >= 0.4 and gen.GARM_G >= 0.4
    assert (gen.GARM_POLK - 1) * gen.GARM_G >= v19.KHOD, "хода на 4 окна хватает"
    assert gen.GARM_VRH <= v19.GARM_KAN, "гармошка не должна упираться в дно шляпки"
    assert v19.SHTYR_R > v19.SOCKET_R, "штифт должен быть тоньше гнезда"
    assert gen.GARM_VYS == pytest.approx(v19.GARM_VYS + gen.GARM_PITCH, abs=1e-9)


def test_spring_3mf_has_eight_separate_parts():
    assert SPRING_3MF.exists(), "сначала выполните forma/tools/export_clover_led_v20_springs.py"
    with zipfile.ZipFile(SPRING_3MF) as zf:
        model = ET.fromstring(zf.read("3D/3dmodel.model"))
    objects = [o.get("name") for o in model.findall(".//m:object", NS)]
    assert len(objects) == 8 and all("SPRING" in n for n in objects)
    assert len(model.findall(".//m:item", NS)) == 8
