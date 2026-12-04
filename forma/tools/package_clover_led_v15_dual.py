"""Package both unprinted V15 designs, separate print layouts and fit coupons.

The assembly scenes need the included STL in Forma's imports. The source and
build tools still need the full repository and its dependencies. This archive
is not a printer profile, G-code, circuit or proof of a physical test.
"""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / 'examples'
ARCHIVE = EXAMPLES / 'clover_V15_DUAL_complete.zip'


def source_files() -> dict[str, Path]:
    scenes = [EXAMPLES/f'clover_keychain_led_v15_{kind}{suffix}.forma'
              for kind in ('side', 'center') for suffix in
              ('', '_print_plate', '_button_test', '_wall_test', '_led_test', '_slider_test', '_holder_test')]
    scenes.append(EXAMPLES/'clover_keychain_led_v15_thread_test.forma')
    plates = [EXAMPLES/f'clover_V15_{kind}_{suffix}.3mf'
              for kind in ('SIDE', 'CENTER') for suffix in
              ('SEPARATE_PARTS', 'BUTTON_TEST', 'HEART_BAY_WALL_TEST', 'LED_TEST', 'SLIDER_TEST', 'HOLDER_LID_TEST')]
    plates.append(EXAMPLES/'clover_V15_COMMON_THREAD_TEST.3mf')
    tools = [ROOT/'tools'/name for name in (
        'clover_v15_profiles.py', 'make_clover_led_v15_dual.py', 'export_clover_led_v15_dual.py',
        'render_clover_led_v15_dual.py', 'collect_clover_led_v15_dual_diagnostics.py',
        'diagnose_clover_led_v15_dual.sh', 'slice_clover_led_v14_side_probe.mjs',
        'slice_clover_led_v13_edge_probe.mjs', Path(__file__).name)]
    reference = EXAMPLES/'clover_v15_reference_electronics.stl'
    return {
        **{f'scenarios/{p.name}': p for p in scenes},
        f'scenarios/{reference.name}': reference,
        **{f'3mf/{p.name}': p for p in plates},
        'README.md': ROOT/'docs'/'clover_v15_dual.md',
        'docs/clover_v15_dual_diagnostics.json': ROOT/'docs'/'clover_v15_dual_diagnostics.json',
        **{f'preview/clover_V15_{kind}_visual_review.png':
           EXAMPLES/f'clover_V15_{kind}_visual_review.png' for kind in ('SIDE', 'CENTER')},
        **{f'tools/{p.name}': p for p in tools},
        'tests/test_clover_led_v15_dual.py': ROOT/'tests'/'test_clover_led_v15_dual.py',
    }


def content() -> dict[str, bytes]:
    files = {name: path.read_bytes() for name, path in source_files().items()}
    manifest = ''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n' for name, data in sorted(files.items()))
    return {**files, 'SHA256SUMS': manifest.encode('utf-8')}


def verify(data: bytes, expected: dict[str, bytes]) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise ValueError('Archive members differ from V15 deliverables')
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
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)); info.create_system = 3
            info.external_attr = (0o100755 if name.endswith('.sh') else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=9)
    data = buf.getvalue(); verify(data, files)
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='compare existing archive with workspace')
    args = ap.parse_args(); files = content()
    if args.check:
        data = ARCHIVE.read_bytes(); verify(data, files)
        print(f'Verified {ARCHIVE}: {len(files)-1} files and SHA256SUMS')
    else:
        data = package(files); ARCHIVE.write_bytes(data)
        print(f'Wrote and verified {ARCHIVE}: {len(files)-1} files and SHA256SUMS')
    print('Archive SHA-256:', hashlib.sha256(data).hexdigest())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
