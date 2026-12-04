"""Package the unprinted V17 CENTER edit, separate print parts and fit coupon.

The assembly needs its reference STL; all scripts also depend on the full
repository. Nothing here is a physical, retention or electrical-safety test.
"""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import export_clover_led_v17_center as exporter
import make_clover_led_v17_center as maker

ARCHIVE = maker.EXAMPLES / 'clover_V17_CENTER_LED_FIT_complete.zip'


def source_files() -> dict[str, Path]:
    scenes = tuple(maker.outputs())
    if len(scenes) != 3 or len(exporter.LAYOUTS) != 2:
        raise ValueError('Unexpected scene/3MF count')
    stls = {}
    for _, _, names, _, directory in exporter.LAYOUTS:
        expected = {name + '.stl' for name in names.values()}
        actual = {p.name for p in directory.glob('*.stl')}
        if expected != actual:
            raise ValueError(f'Individual STL directory differs: {directory}')
        prefix = 'stl/LED_RESISTOR_TEST' if directory == exporter.TEST_STLS else 'stl'
        stls.update({f'{prefix}/{name}': directory/name for name in sorted(expected)})
    if len(stls) != 16:
        raise ValueError('Expected 13 print parts and three coupon STLs')
    tools = tuple(ROOT / 'tools' / name for name in (
        'make_clover_led_v17_center.py', 'export_clover_led_v17_center.py',
        'render_clover_led_v17_center.py', 'collect_clover_led_v17_center_diagnostics.py',
        'diagnose_clover_led_v17_center.sh', 'slice_clover_led_v14_side_probe.mjs',
        'slice_clover_led_v13_edge_probe.mjs', Path(__file__).name,
    ))
    return {
        'README.md': ROOT / 'docs' / 'clover_v17_center.md',
        'docs/clover_v17_center_diagnostics.json': ROOT / 'docs' / 'clover_v17_center_diagnostics.json',
        **{f'scenarios/{p.name}': p for p in (*scenes, maker.REFERENCE)},
        **{f'3mf/{p.name}': p for _, p, _, _, _ in exporter.LAYOUTS},
        **stls,
        'preview/clover_V17_CENTER_visual_review.png': maker.EXAMPLES / 'clover_V17_CENTER_visual_review.png',
        **{f'tools/{p.name}': p for p in tools},
        'tests/test_clover_led_v17_center.py': ROOT / 'tests' / 'test_clover_led_v17_center.py',
    }


def content() -> dict[str, bytes]:
    files = {name: path.read_bytes() for name, path in source_files().items()}
    manifest = ''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n'
                       for name, data in sorted(files.items()))
    return {**files, 'SHA256SUMS': manifest.encode('utf-8')}


def verify(data: bytes, expected: dict[str, bytes]) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise ValueError('Archive members differ from the V17 deliverables')
        if (bad := archive.testzip()) is not None:
            raise ValueError(f'Bad archive member: {bad}')
        for name, source in expected.items():
            if archive.read(name) != source:
                raise ValueError(f'Archive differs from workspace: {name}')
            if name.endswith('.3mf'):
                with zipfile.ZipFile(io.BytesIO(source)) as plate:
                    if (bad := plate.testzip()) is not None:
                        raise ValueError(f'Bad nested 3MF {name}: {bad}')
                    if any(n.lower().endswith(('.gcode', '.gco')) for n in plate.namelist()):
                        raise ValueError(f'Unexpected G-code in {name}')


def package(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (0o100755 if name.endswith('.sh') else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=9)
    data = buf.getvalue()
    verify(data, files)
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='compare archive with current deliverables')
    args = ap.parse_args()
    files = content()
    if args.check:
        data = ARCHIVE.read_bytes()
        verify(data, files)
        print(f'Verified {ARCHIVE}: {len(files)-1} files and SHA256SUMS')
    else:
        data = package(files)
        ARCHIVE.write_bytes(data)
        print(f'Wrote and verified {ARCHIVE}: {len(files)-1} files and SHA256SUMS')
    print('Archive SHA-256:', hashlib.sha256(data).hexdigest())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
