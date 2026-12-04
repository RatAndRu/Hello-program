"""Package the unprinted V19 flat-center prototype and route/fit coupon.

The assembly needs the adjacent reference STL. Reproduction scripts depend on
the full repository. Nothing in the archive proves real fit, safe wiring,
insulation, retention, clip flex or printability.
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
import export_clover_led_v19_center_flat as exporter
import make_clover_led_v19_center_flat as maker

ARCHIVE = maker.EXAMPLES/'clover_V19_CENTER_FLAT_complete.zip'


def source_files() -> dict[str, Path]:
    scenes = tuple(maker.outputs())
    if len(scenes) != 3 or len(exporter.LAYOUTS) != 2:
        raise ValueError('Unexpected scene/3MF count')
    stls = {}
    for _, _, names, _, directory in exporter.LAYOUTS:
        expected = {name+'.stl' for name in names.values()}
        actual = {p.name for p in directory.glob('*.stl')}
        if expected != actual:
            raise ValueError(f'Individual STL directory differs: {directory}')
        prefix = 'stl/ROUTE_FIT_TEST' if directory == exporter.TEST_STLS else 'stl'
        stls.update({f'{prefix}/{name}': directory/name for name in sorted(expected)})
    if len(stls) != 8:
        raise ValueError('Expected five print parts and three coupon STLs')
    tools = tuple(ROOT/'tools'/name for name in (
        'make_clover_led_v19_center_flat.py', 'export_clover_led_v19_center_flat.py',
        'render_clover_led_v19_center_flat.py', 'collect_clover_led_v19_center_flat_diagnostics.py',
        'diagnose_clover_led_v19_center_flat.sh', 'slice_clover_led_v14_side_probe.mjs',
        'slice_clover_led_v13_edge_probe.mjs', Path(__file__).name,
    ))
    return {
        'README.md': ROOT/'docs'/'clover_v19_center_flat.md',
        'docs/clover_v19_center_flat_diagnostics.json': ROOT/'docs'/'clover_v19_center_flat_diagnostics.json',
        **{f'scenarios/{p.name}': p for p in (*scenes, maker.REFERENCE)},
        **{f'3mf/{p.name}': p for _, p, _, _, _ in exporter.LAYOUTS},
        **stls,
        'preview/clover_V19_CENTER_FLAT_visual_review.png': maker.EXAMPLES/'clover_V19_CENTER_FLAT_visual_review.png',
        **{f'tools/{p.name}': p for p in tools},
        'tests/test_clover_led_v19_center_flat.py': ROOT/'tests'/'test_clover_led_v19_center_flat.py',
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
            raise ValueError('Archive members differ from V19 deliverables')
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='compare archive with current deliverables')
    args = parser.parse_args()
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
