"""Run downloaded V22 scenarios with no companion files and compare print solids."""
from pathlib import Path
import shutil
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
from forma.run import build
from make_clover_led_v22_standalone import standalone

EX = ROOT / 'examples'
PRINTED = ['корпус_клевера', 'крышка_клевера', 'лист_верх', 'лист_право',
           'лист_низ', 'лист_лево', 'ползунок', 'винт_левый', 'винт_правый']


@pytest.mark.parametrize('tag', ['center', 'side'])
@pytest.mark.parametrize('suffix', ['', '_parts'])
def test_standalone_in_empty_directory_preserves_print_geometry(tmp_path, monkeypatch, tag, suffix):
    filename = f'clover_keychain_led_v22_{tag}{suffix}.forma'
    original = (EX / filename).read_text(encoding='utf-8')
    source = EX / filename.replace('.forma', '_standalone.forma')
    target = tmp_path / source.name
    shutil.copy2(source, target)
    assert list(tmp_path.iterdir()) == [target]
    monkeypatch.chdir(tmp_path)
    text = target.read_text(encoding='utf-8')
    assert text == standalone(original)
    result = build(text, base_dir=str(tmp_path), analyze_model=False)
    assert result.ok, result.error
    # Also exercise UI preview export, not only the parser.
    assert len(result.glb()) > 100
    baseline = build(original, base_dir=str(EX), analyze_model=False)
    assert baseline.ok, baseline.error
    a, b = result.scene.objects, baseline.scene.objects
    names = PRINTED + [name for name in b if name.startswith('на_столе_')]
    for name in names:
        x, y = a[name].manifold, b[name].manifold
        assert x.volume() > 0, name
        assert np.allclose(x.bounding_box(), y.bounding_box(), atol=1e-7), name
        assert abs(x.volume() - y.volume()) < 1e-6, name
        # Symmetric difference proves shape preservation, not merely equal volume.
        assert (x - y).volume() + (y - x).volume() < 1e-5, name
    assert 'макет_LED' not in a
    if suffix:
        assert len([name for name in a if name.startswith('на_столе_')]) == 9
