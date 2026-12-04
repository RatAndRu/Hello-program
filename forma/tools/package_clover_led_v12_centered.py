"""Package/check V12 deliverables without changing prior versions.

The .forma assembly needs the reference STL; scripts need the complete repo
and dependencies. 3MFs contain only unsliced experimental print geometry.
"""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
ARCHIVE = EXAMPLES / "clover_V12_CENTERED_complete.zip"


def source_files() -> dict[str, Path]:
    scenes = [EXAMPLES / f"clover_keychain_led_v12_centered{suffix}.forma" for suffix in
              ("", "_print_plate", "_button_test", "_slider_test", "_led_test",
               "_holder_test", "_thread_test", "_resistor_test")]
    plates = [EXAMPLES / f"clover_45_V12_CENTERED_{suffix}.3mf" for suffix in
              ("SEPARATE_PARTS", "BUTTON_COMPARE", "SLIDER_SWITCH_TEST", "LED_CLIP_TEST",
               "HOLDER_LID_TEST", "THREE_THREAD_TESTS", "RESISTOR_POCKET_TEST")]
    tools = [ROOT / "tools" / name for name in (
        "make_clover_led_v12_centered.py", "export_clover_led_v12_centered.py",
        "collect_clover_led_v12_centered_diagnostics.py", "diagnose_clover_led_v12_centered.sh",
        "render_clover_led_v12_centered.py", "slice_clover_led_threaded_probe.mjs", Path(__file__).name)]
    reference = EXAMPLES / "clover_v12_reference_electronics.stl"
    return {
        **{f"scenarios/{path.name}": path for path in scenes},
        f"scenarios/{reference.name}": reference,
        **{f"3mf/{path.name}": path for path in plates},
        "README.md": ROOT / "docs" / "clover_v12_centered.md",
        "docs/clover_v12_centered_diagnostics.json": ROOT / "docs" / "clover_v12_centered_diagnostics.json",
        "preview/clover_V12_CENTERED_visual_review.png": EXAMPLES / "clover_V12_CENTERED_visual_review.png",
        **{f"tools/{path.name}": path for path in tools},
        "tests/test_clover_led_v12_centered.py": ROOT / "tests" / "test_clover_led_v12_centered.py",
    }


def content() -> dict[str, bytes]:
    files = {name: path.read_bytes() for name, path in source_files().items()}
    manifest = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items()))
    return {**files, "SHA256SUMS": manifest.encode("utf-8")}


def verify(data: bytes, expected: dict[str, bytes]) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise ValueError("Archive members differ from V12 deliverables")
        if (bad := archive.testzip()) is not None:
            raise ValueError(f"Bad archive member: {bad}")
        for name, source in expected.items():
            if archive.read(name) != source:
                raise ValueError(f"Archive member differs from workspace: {name}")
            if name.endswith(".3mf"):
                with zipfile.ZipFile(io.BytesIO(source)) as plate:
                    if (bad := plate.testzip()) is not None:
                        raise ValueError(f"Bad nested 3MF member {name}: {bad}")


def package(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=9)
    data = buffer.getvalue()
    verify(data, files)
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="compare the existing archive against workspace files")
    args = ap.parse_args()
    files = content()
    if args.check:
        data = ARCHIVE.read_bytes()
        verify(data, files)
        print(f"Verified {ARCHIVE}: {len(files)-1} files and SHA256SUMS")
    else:
        data = package(files)
        ARCHIVE.write_bytes(data)
        print(f"Wrote and verified {ARCHIVE}: {len(files)-1} files and SHA256SUMS")
    print("Archive SHA-256:", hashlib.sha256(data).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
