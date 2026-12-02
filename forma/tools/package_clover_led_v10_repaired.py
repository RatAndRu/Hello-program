"""Package and verify V10 deliverables, without modifying older versions.

The ZIP is not a standalone Forma installation; source scripts and tests
need the full repository, pinned V9/V7 scenes, and Python dependencies.
The 3MF files contain unsliced parts, not printer profiles or G-code.
"""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
ARCHIVE = EXAMPLES / "clover_V10_REPAIRED_complete.zip"


def source_files() -> dict[str, Path]:
    scenes = [EXAMPLES / f"clover_keychain_led_v10_repaired{suffix}.forma" for suffix in
              ("", "_print_plate", "_button_test", "_slider_test", "_led_test", "_holder_test", "_thread_test")]
    plates = [EXAMPLES / f"clover_45_V10_REPAIRED_{suffix}.3mf" for suffix in
              ("SEPARATE_PARTS", "BUTTON_SPRING_COMPARE", "SLIDER_TEST", "LED_TEST", "FOUR_CLIP_TEST", "THREE_THREAD_TESTS")]
    tools = [ROOT / "tools" / name for name in (
        "make_clover_led_v10_repaired.py", "export_clover_led_v10_repaired.py",
        "collect_clover_led_v10_repaired_diagnostics.py", "render_clover_led_v10_repaired.py",
        "slice_clover_led_threaded_probe.mjs", Path(__file__).name)]
    previews = [EXAMPLES / f"clover_V10_REPAIRED_{name}.png" for name in ("marked_views", "visual_review")]
    return {
        **{f"scenarios/{path.name}": path for path in scenes},
        **{f"3mf/{path.name}": path for path in plates},
        "README.md": ROOT / "docs" / "clover_v10_repaired.md",
        "docs/clover_v10_repaired_diagnostics.json": ROOT / "docs" / "clover_v10_repaired_diagnostics.json",
        **{f"preview/{path.name}": path for path in previews},
        **{f"tools/{path.name}": path for path in tools},
        "tests/test_clover_led_v10_repaired.py": ROOT / "tests" / "test_clover_led_v10_repaired.py",
    }


def content() -> dict[str, bytes]:
    files = {name: path.read_bytes() for name, path in source_files().items()}
    manifest = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items()))
    return {**files, "SHA256SUMS": manifest.encode("utf-8")}


def verify(data: bytes, expected: dict[str, bytes]) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise ValueError("Archive members differ from V10 deliverables")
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
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=9)
    data = buffer.getvalue()
    verify(data, files)
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify existing archive against workspace, without writing")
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
