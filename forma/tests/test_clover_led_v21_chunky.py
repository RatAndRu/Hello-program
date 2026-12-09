"""Проверки V21 (крупная одновитковая скоба, print-in-place) для сопла 0,4 мм.

Запуск:  HOME=<repo> timeout 1500 .venv/bin/pytest -q forma/tests/test_clover_led_v21_chunky.py
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import make_clover_led_v21_chunky as v21  # noqa: E402
from forma.run import build  # noqa: E402

EXAMPLES = ROOT / "examples"
BED = (170.0, 120.0)
NOZZLE = 0.40
_CACHE: dict[str, dict] = {}


def scene(tag: str) -> dict:
    if tag not in _CACHE:
        txt = (EXAMPLES / f"clover_keychain_led_v21_{tag}.forma").read_text(encoding="utf-8")
        _CACHE[tag] = dict(build(txt, base_dir=str(EXAMPLES), analyze_model=False).scene.objects)
    return _CACHE[tag]


def shifted(tag: str, press: float) -> dict:
    txt = (EXAMPLES / f"clover_keychain_led_v21_{tag}.forma").read_text(encoding="utf-8")
    txt = txt.replace("param press_top=0 ", f"param press_top={press} ")
    return dict(build(txt, base_dir=str(EXAMPLES), analyze_model=False).scene.objects)


def bbox(obj):
    import numpy as np
    return np.array(obj.manifold.bounding_box()).reshape(2, 3)


# ------------------------------------------------------------------ геометрия

def test_bracket_wire_is_printable():
    assert v21.SKOBA_SHIR >= 2 * NOZZLE          # 1,60 мм
    assert v21.SKOBA_STENKA >= 2 * NOZZLE        # 1,20 мм
    assert 2 * v21.SKOBA_R_VN >= 4 * NOZZLE - 1e-9   # сопло входит в просвет скобы


def test_bracket_is_integral_no_separate_parts():
    for tag in ("center", "side"):
        names = set(scene(tag))
        assert {"скоба_мех_п", "скоба_мех_л"} <= names
        assert not [n for n in names if n.startswith(("гармошка_", "пружина_", "штырь_"))], \
            f"{tag}: V21 не должен печатать отдельные пружины"


def test_bracket_fits_its_well_and_below_the_cap():
    for tag in ("center", "side"):
        o = scene(tag)
        br = bbox(o["сердце_верх_узел"])
        well = bbox(o["колодец_гармошки_п"])
        assert br[1][2] < bbox(o["корпус_клевера"])[1][2] + 2.0   # не торчит над корпусом
        assert well[1][0] - well[0][0] >= v21.KOLOD_X - 1e-6
        assert well[1][1] - well[0][1] >= v21.KOLOD_Y - 1e-6


def test_wells_are_enlarged_over_v20():
    for tag in ("center", "side"):
        o = scene(tag)
        well = bbox(o["колодец_гармошки_п"])
        paz = bbox(o["паз_щелчка"])
        assert well[1][0] - well[0][0] == pytest.approx(v21.KOLOD_X, abs=0.01)
        assert well[1][1] - well[0][1] == pytest.approx(v21.KOLOD_Y, abs=0.01)
        assert paz[1][0] - paz[0][0] == pytest.approx(v21.PAZ_X, abs=0.01)
        assert paz[1][1] - paz[0][1] == pytest.approx(v21.PAZ_Y, abs=0.01)
        # V20: колодец 3,54 x 1,32, паз 2,30 x 2,60 — V21 заметно крупнее
        assert v21.KOLOD_X > 3.54 and v21.KOLOD_Y > 1.32
        assert v21.PAZ_X > 2.30 and v21.PAZ_Y >= 2.60


def test_holders_and_gussets_respect_nozzle():
    assert v21.LED_BALKA[0] >= 2 * NOZZLE and v21.OTSEK_BALKA[0] >= 2 * NOZZLE
    assert v21.LED_BALKA[0] > 1.60 and v21.OTSEK_BALKA[0] > 1.60   # толще, чем в V20
    assert v21.KOSH >= 3 * NOZZLE
    assert v21.NOZHKA_X >= 6 * NOZZLE - 1e-9
    assert (12.80 - v21.NOZHKA_LITSO) * v21.K_NOZH >= v21.VYSTUP


def test_heart_ribs_have_lead_chamfer():
    assert v21.FASKA_H >= NOZZLE
    assert v21.FASKA_SCALE < 0.99            # сильнее, чем было в V20
    assert v21.GUBA_SCALE < 1.0              # горловина уже контура сердца


# ---------------------------------------------------------------------- сборка

def test_no_interference_with_hardware():
    for tag in ("center", "side"):
        o = scene(tag)
        body = o["корпус_клевера"].manifold
        for mock in ("макет_LED", "макет_отсека", "макет_резистора"):
            vol = (o[mock].manifold ^ body).volume()
            assert vol < 1e-3, f"{tag}: {mock} пересекается с корпусом на {vol:.4f} мм³"


def test_heart_rests_loose_and_clicks_mid_travel():
    for tag in ("center", "side"):
        rest = (scene(tag)["лист_верх"].manifold
                ^ scene(tag)["корпус_клевера"].manifold).volume()
        assert rest < 0.20, f"{tag}: сердце не входит в карман (натяг {rest:.3f} мм³)"
        mid = (shifted(tag, 0.6)["лист_верх"].manifold
               ^ shifted(tag, 0.6)["корпус_клевера"].manifold).volume()
        end = (shifted(tag, 1.0)["лист_верх"].manifold
               ^ shifted(tag, 1.0)["корпус_клевера"].manifold).volume()
        assert mid > rest, "ход щелчка не создаёт контакта зуб-стенка"
        assert end < mid, "на конце хода заедает сильнее, чем в середине"


def test_assembly_bbox_same_as_v20():
    for tag in ("center", "side"):
        txt = (EXAMPLES / f"clover_keychain_led_v20_{tag}.forma").read_text(encoding="utf-8")
        v20 = dict(build(txt, base_dir=str(EXAMPLES), analyze_model=False).scene.objects)
        import numpy as np
        assert np.allclose(bbox(scene(tag)["корпус_клевера"]),
                           bbox(v20["корпус_клевера"]), atol=1e-6), \
            f"{tag}: изменился габарит корпуса"


# ----------------------------------------------------------------------- плиты

def test_plate_has_nine_parts_and_fits_bed():
    for tag in ("center", "side"):
        path = EXAMPLES / f"clover_keychain_led_v21_{tag}_parts.forma"
        if not path.exists():
            pytest.skip("нет файла плиты — сначала запустить export_clover_led_v21_parts.py")
        o = dict(build(path.read_text(encoding="utf-8"), base_dir=str(EXAMPLES),
                       analyze_model=False).scene.objects)
        placed = {n: s for n, s in o.items() if n.startswith("на_столе_")}
        assert len(placed) == 9, sorted(placed)
        assert not [n for n in placed if "spring" in n], "V21: пружин-вставок больше нет"
        pts = [bbox(s) for s in placed.values()]
        for n, b in zip(placed, pts):
            assert b[0][2] == pytest.approx(0.0, abs=1e-6), f"{n}: не на столе"
            assert b[1][0] <= BED[0] + 1e-6 and b[1][1] <= BED[1] + 1e-6, f"{n}: за пределами стола"
            assert b[0][0] >= -1e-6 and b[0][1] >= -1e-6, f"{n}: за пределами стола"
        keys = list(placed)
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                vol = (placed[a].manifold ^ placed[b].manifold).volume()
                assert vol < 1e-6, f"{a} x {b}: пересечение {vol:.4f} мм³"


def test_3mf_lists_nine_objects():
    for tag in ("center", "side"):
        path = EXAMPLES / f"clover_keychain_led_v21_{tag}_parts.3mf"
        if not path.exists():
            pytest.skip("нет файла 3MF — сначала запустить export_clover_led_v21_parts.py")
        with zipfile.ZipFile(path) as z:
            model = ElementTree.fromstring(z.read("3D/3dmodel.model"))
        ns = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
        objs = [n for n in model.iter(f"{ns}object") if n.find(f"{ns}mesh") is not None]
        assert len(objs) == 9
        assert {n.get("name").split("_")[1] for n in objs} == {"V21"}
        assert not [n.get("name") for n in objs if "SPRING" in n.get("name")]
