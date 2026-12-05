"""Automated verification for V18 3-leg clover LED assemblies (center & side LED)."""
from __future__ import annotations

from pathlib import Path
import sys

import manifold3d as mf
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from forma.run import build  # noqa: E402

EXAMPLES = ROOT / "examples"
V18_CENTER = EXAMPLES / "clover_keychain_led_v18_center.forma"
V18_SIDE = EXAMPLES / "clover_keychain_led_v18_side.forma"
V17_CENTER = EXAMPLES / "clover_keychain_led_v17_center.forma"
V16_SIDE = EXAMPLES / "clover_keychain_led_v16_side.forma"

VISIBLE_SOLIDS = (
    "лист_верх",
    "лист_право",
    "лист_низ",
    "лист_лево",
    "корпус_клевера",
    "макет_отсека",
    "макет_условного_рычага",
    "макет_LED",
    "макет_резистора",
    "крышка_клевера",
    "ползунок",
    "винт_левый",
    "винт_правый",
)


def _build(path: Path, overrides: dict | None = None):
    res = build(
        path.read_text(encoding="utf-8"),
        analyze_model=False,
        overrides=overrides,
        base_dir=EXAMPLES,
    )
    assert res.ok, f"{path.name} failed: {res.error}"
    return res.scene


def _component_count(manifold: mf.Manifold) -> int:
    mesh = manifold.to_mesh()
    tm = trimesh.Trimesh(
        vertices=mesh.vert_properties[:, :3],
        faces=mesh.tri_verts,
        process=False,
    )
    return len(tm.split(only_watertight=False))


def test_v18_files_exist_and_are_simpler():
    assert V18_CENTER.exists()
    assert V18_SIDE.exists()
    assert len(V18_CENTER.read_text(encoding="utf-8").splitlines()) < len(
        V17_CENTER.read_text(encoding="utf-8").splitlines()
    )
    assert len(V18_SIDE.read_text(encoding="utf-8").splitlines()) < len(
        V16_SIDE.read_text(encoding="utf-8").splitlines()
    )


def test_v18_manifold_single_component_and_zero_rest_overlap():
    for path in (V18_CENTER, V18_SIDE):
        scene = _build(path)
        vis = [k for k, o in scene.objects.items() if o.visible]
        assert set(vis) == set(VISIBLE_SOLIDS), f"{path.name}: {vis}"
        for name in VISIBLE_SOLIDS:
            m = scene.objects[name].manifold
            assert m.status() == mf.Error.NoError, f"{path.name}:{name} status={m.status()}"
            assert m.volume() > 1.0, f"{path.name}:{name} empty"
            assert _component_count(m) == 1, f"{path.name}:{name} disconnected components"

        for i, a in enumerate(VISIBLE_SOLIDS):
            for b in VISIBLE_SOLIDS[i + 1 :]:
                ov = (scene.objects[a].manifold ^ scene.objects[b].manifold).volume()
                assert ov < 1e-6, f"{path.name} rest overlap {a}<->{b}: {ov}"


def test_v18_click_stroke_all_four_petals():
    for path in (V18_CENTER, V18_SIDE):
        # Free in rest pocket (press=0) and clicked pocket (press=1), elastic click interference at mid-stroke (press=0.5)
        s_mid = _build(
            path,
            {"press_top": 0.5, "press_right": 0.5, "press_bottom": 0.5, "press_left": 0.5},
        )
        body_mid = s_mid.objects["корпус_клевера"].manifold
        for h in ("лист_верх", "лист_право", "лист_низ", "лист_лево"):
            hm = s_mid.objects[h].manifold
            assert _component_count(hm) == 1
            ov = (hm ^ body_mid).volume()
            assert 0.04 < ov < 0.08, f"{path.name}:{h} mid-stroke click overlap={ov}"

        s_end = _build(
            path,
            {"press_top": 1.0, "press_right": 1.0, "press_bottom": 1.0, "press_left": 1.0},
        )
        body_end = s_end.objects["корпус_клевера"].manifold
        for h in ("лист_верх", "лист_право", "лист_низ", "лист_лево"):
            hm = s_end.objects[h].manifold
            assert _component_count(hm) == 1
            ov = (hm ^ body_end).volume()
            assert ov < 1e-6, f"{path.name}:{h} end-of-stroke overlap={ov}"


def test_v18_exterior_preserved():
    for v18_path, base_path, crown_z in (
        (V18_CENTER, V17_CENTER, 4.92),
        (V18_SIDE, V16_SIDE, 4.72),
    ):
        s_new = _build(v18_path)
        s_old = _build(base_path)

        # Identical top crowns of all 4 hearts
        crown_clip = mf.Manifold.cube([60, 60, 10]).translate([-30, -30, crown_z])
        for h in ("лист_верх", "лист_право", "лист_низ", "лист_лево"):
            a = s_new.objects[h].manifold ^ crown_clip
            b = s_old.objects[h].manifold ^ crown_clip
            symdiff = (a - b).volume() + (b - a).volume()
            assert symdiff < 1e-5, f"{v18_path.name}:{h} crown changed: {symdiff}"

        # Identical lid, slider, screws, and electronics mockups
        for part in (
            "крышка_клевера",
            "ползунок",
            "винт_левый",
            "винт_правый",
            "макет_отсека",
            "макет_условного_рычага",
            "макет_LED",
            "макет_резистора",
        ):
            a = s_new.objects[part].manifold
            b = s_old.objects[part].manifold
            symdiff = (a - b).volume() + (b - a).volume()
            assert symdiff < 1e-4, f"{v18_path.name}:{part} changed: {symdiff}"
