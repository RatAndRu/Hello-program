"""Package the two unprinted V16 corrections, separate parts and fit coupons.

Editable assemblies need their reference STL; the complete repository and its
Python dependencies are still needed for generator/export/diagnostic scripts.
Nothing here constitutes printer settings, a wiring plan or a physical test.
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
import export_clover_led_v16_corrections as exporter
import make_clover_led_v16_corrections as maker

ARCHIVE = maker.EXAMPLES / 'clover_V16_CORRECTED_complete.zip'


def source_files() -> dict[str, Path]:
    scenes = tuple(maker.outputs())
    plates = tuple(path for _, _, path, _, _ in exporter.LAYOUTS)
    if len(scenes) != 16 or len(plates) != 14:
        raise ValueError('Unexpected scene/3MF count')
    individuals = {}
    for kind, names in (('SIDE', exporter.SIDE_PRINT), ('CENTER', exporter.CENTER_PRINT)):
        directory = exporter.INDIVIDUALS / kind
        expected = {name + '.stl' for name in names.values()}
        if len(expected) != 13 or {p.name for p in directory.glob('*.stl')} != expected:
            raise ValueError(f'{kind} individual STL directory is missing files or has extras')
        individuals.update({f'stl/{kind}/{name}': directory / name for name in sorted(expected)})
    tools = tuple(ROOT / 'tools' / name for name in (
        'make_clover_led_v16_corrections.py', 'export_clover_led_v16_corrections.py',
        'render_clover_led_v16_corrections.py', 'collect_clover_led_v16_corrections_diagnostics.py',
        'diagnose_clover_led_v16_corrections.sh', 'slice_clover_led_v14_side_probe.mjs',
        'slice_clover_led_v13_edge_probe.mjs', Path(__file__).name,
    ))
    refs = (maker.EXAMPLES / 'clover_v12_reference_electronics.stl',
            maker.EXAMPLES / 'clover_v15_reference_electronics.stl')
    return {
        'README.md': ROOT / 'docs' / 'clover_v16_corrections.md',
        'docs/clover_v16_corrections_diagnostics.json': ROOT / 'docs' / 'clover_v16_corrections_diagnostics.json',
        **{f'scenarios/{p.name}': p for p in (*scenes, *refs)},
        **{f'3mf/{p.name}': p for p in plates},
        **individuals,
        **{f'preview/clover_V16_{kind}_visual_review.png':
           maker.EXAMPLES / f'clover_V16_{kind}_visual_review.png' for kind in ('SIDE', 'CENTER')},
        **{f'tools/{p.name}': p for p in tools},
        'tests/test_clover_led_v16_corrections.py': ROOT / 'tests' / 'test_clover_led_v16_corrections.py',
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
            raise ValueError('Archive members differ from the V16 deliverables')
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
