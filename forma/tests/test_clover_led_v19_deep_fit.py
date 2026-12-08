"""CAD-проверки V19: сердца посажены глубже, пружины — отдельные детали лёжа.

Ничего из этого не испытано в печати: здесь только геометрия (manifold),
пересечения посадок и ход сердца. Испытания PLA/PETG, упругость, ресурс
защёлкивки и электрика — вне этих тестов.
"""
from __future__ import annotations

from pathlib import Path
import sys
import zipfile
from xml.etree import ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "tests")]

from forma.run import build  # noqa: E402
import make_clover_led_v19_deep_fit as gen  # noqa: E402

EXAMPLES = ROOT / "examples"
CENTER = EXAMPLES / "clover_keychain_led_v19_center.forma"
SIDE = EXAMPLES / "clover_keychain_led_v19_side.forma"
PLATE = EXAMPLES / "clover_keychain_led_v19_springs_plate.forma"
SPRING_3MF = EXAMPLES / "clover_keychain_led_v19_springs.3mf"

HEARTS = ("лист_верх", "лист_право", "лист_низ", "лист_лево")
SPRINGS = ("пружина_верх", "пружина_право", "пружина_низ", "пружина_лево")
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def _build(path: Path, overrides: dict | None = None):
    result = build(path.read_text(encoding="utf-8"), base_dir=str(EXAMPLES),
                   analyze_model=False, overrides=overrides)
    assert result is not None and not result.error, f"{path.name}: {getattr(result, 'error', None)}"
    return {k: o for k, o in result.scene.objects.items() if getattr(o, "visible", True)}


def _bbox(obj):
    """Форма bbox: [xmin, ymin, zmin, xmax, ymax, zmax] -> ((lo3), (hi3))."""
    b = [float(v) for v in obj.manifold.bounding_box()]
    return (b[0], b[1], b[2]), (b[3], b[4], b[5])


def _ov(a, b) -> float:
    return (a.manifold ^ b.manifold).volume()


# ----------------------------------------------------------------- сборки ---

@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_scene_builds_with_separate_springs(path):
    vis = _build(path)
    assert len(vis) == 17, sorted(vis)
    assert set(HEARTS) <= set(vis) and set(SPRINGS) <= set(vis)
    for name, obj in vis.items():
        assert "NoError" in str(obj.manifold.status()), name


@pytest.mark.parametrize("path,face", [(CENTER, 4.20), (SIDE, 4.00)])
def test_hearts_sunk_below_entry_ceiling(path, face):
    vis = _build(path)
    # пояс шляпки (низ шляпки) опускается на 0,90 мм ниже потолка входного
    # отверстия — только поэтому в щель по периметру не видно пружины
    assert gen.NIZ_SHLAPKI - gen.POGRUZH <= gen.KRASHKA_POT - 0.85
    for name in HEARTS:
        zlo, zhi = _bbox(vis[name])[0][2], _bbox(vis[name])[1][2]
        # вершина сердца выступает на 0,75 (центр) / 0,95 (торец) мм над лицом
        assert zhi == pytest.approx(face + gen.PROTRUSION[path is SIDE], abs=0.02), name
        # ножек спрятан в кармане: ниже дна кармана его нет, выше потолка паза — тоже
        assert gen.KAR_DNO < zlo < gen.KRASHKA_POT, name


@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_exterior_envelope_unchanged(path):
    vis = _build(path)
    (x0, y0, z0), (x1, y1, z1) = _bbox(vis["корпус_клевера"])
    assert (x0, x1, z0, z1) == pytest.approx(
        (-22.39, 22.39, -7.80, 4.20 if path is CENTER else 4.00), abs=0.01)
    assert (y0, y1) == pytest.approx((-22.39, 30.00) if path is CENTER else (-28.00, 24.65), abs=0.01)


@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_click_travel_and_clearance(path):
    """Покой и полное нажатие — без пересечений; середина хода — пик щелчка."""
    rest = _build(path)
    assert _ov(rest["лист_верх"], rest["корпус_клевера"]) == pytest.approx(0.0, abs=1e-6)
    mid = _build(path, {"press_top": 0.6})
    peak = _ov(mid["лист_верх"], mid["корпус_клевера"])
    assert 0.04 < peak < 0.08, f"пик интерференции щелчка {peak:.4f} мм³"
    end = _build(path, {"press_top": 1.0})
    assert _ov(end["лист_верх"], end["корпус_клевера"]) == pytest.approx(0.0, abs=1e-6)


@pytest.mark.parametrize("path", [CENTER, SIDE])
def test_springs_are_retained_but_clear_the_body(path):
    """Штифты держатся в шляпке (натяг), но пружина нигде не касается корпуса."""
    for press in (0.0, 0.5, 1.0):
        vis = _build(path, {"press_top": press})
        for heart, spring in zip(HEARTS, SPRINGS):
            assert _ov(vis[spring], vis["корпус_клевера"]) == pytest.approx(0.0, abs=1e-6)
            assert _ov(vis[spring], vis[heart]) == pytest.approx(0.150, abs=0.01), (spring, press)
        # соседние сердца и пружины не слиплись
        assert _ov(vis["пружина_верх"], vis["лист_право"]) == pytest.approx(0.0, abs=1e-6)
        assert _ov(vis["пружина_верх"], vis["пружина_право"]) == pytest.approx(0.0, abs=1e-6)
        # сердце не задевает электронику
        for other in ("макет_отсека", "макет_LED", "крышка_клевера", "ползунок"):
            assert _ov(vis["лист_верх"], vis[other]) == pytest.approx(0.0, abs=1e-6), other


# ------------------------------------------------------------- раскладка ---

def test_spring_plate_prints_flat_without_supports():
    vis = _build(PLATE)
    parts = {k: o for k, o in vis.items() if k != "плита"}
    assert len(parts) == 8, sorted(parts)
    _, bed_hi = _bbox(vis["плита"])
    for name, obj in parts.items():
        lo, hi = _bbox(obj)
        assert lo[2] == pytest.approx(bed_hi[2], abs=0.01), f"{name} не лежит на столе"
        assert hi[2] - lo[2] <= 1.05, f"{name}: высота стенки {hi[2] - lo[2]:.2f} мм — нужна поддержка"
        assert lo[0] >= -40 and hi[0] <= 40 and lo[1] >= -30 and hi[1] <= 30, name
        assert "NoError" in str(obj.manifold.status()), name
    items = list(parts.values())
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            assert _ov(items[i], items[j]) == pytest.approx(0.0, abs=1e-6)


def test_plate_parts_match_assembly_springs():
    """Раскладка — те же детали, что в сборке: объём пары = 2 объёма одной."""
    vis = _build(CENTER)
    plate = _build(PLATE)
    pair = vis["пружина_верх"]
    one = plate["пружина_верх_п_стол"]
    assert pair.manifold.volume() == pytest.approx(2 * one.manifold.volume(), abs=0.02)


def test_spring_thickness_is_printable():
    """Полка и окно гармошки не тоньше сопла 0,4 мм — иначе печать лёжа невозможна."""
    assert gen.GARM_T >= 0.4 and gen.GARM_G >= 0.4
    assert (gen.GARM_POLK - 1) * gen.GARM_G >= gen.KHOD
    assert gen.GARM_VRH <= gen.GARM_KAN, "гармошка не должна упираться в дно шляпки"
    assert gen.SHTYR_R > gen.SOCKET_R, "штифт должен быть тоньше гнезда — иначе не защёлкнется"


def test_spring_3mf_has_eight_separate_parts():
    assert SPRING_3MF.exists(), "сначала выполните forma/tools/export_clover_led_v19_springs.py"
    with zipfile.ZipFile(SPRING_3MF) as zf:
        model = ET.fromstring(zf.read("3D/3dmodel.model"))
    objects = [o.get("name") for o in model.findall(".//m:object", NS)]
    assert len(objects) == 8 and all("SPRING" in n for n in objects)
    assert len(model.findall(".//m:item", NS)) == 8
    assert not any(o.find("m:components", NS) is not None for o in model.findall(".//m:object", NS))
