"""Package and verify the V8 deliverables without changing V5 or V7.

This is an archive of deliverables, not a standalone Forma installation.
Run it in the full repository; the V8 generators depend on earlier tools and
on the pinned V7 slotted source. `--check` verifies content without rewriting.
"""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
ARCHIVE = EXAMPLES / "clover_V8_LIGHTENED_complete.zip"


def source_files() -> dict[str, Path]:
    scenarios = [EXAMPLES / f"clover_keychain_led_v8_lightened{suffix}.forma" for suffix in
                 ("", "_print_plate", "_button_test", "_slider_test", "_led_test", "_holder_test", "_thread_test")]
    plates = [EXAMPLES / f"clover_45_V8_LIGHTENED_{suffix}.3mf" for suffix in
              ("SEPARATE_PARTS", "BUTTON_SPRING_COMPARE", "SLIDER_TEST", "LED_TEST", "FOUR_CLIP_TEST", "THREE_THREAD_TESTS")]
    tools = [ROOT / "tools" / name for name in ("make_clover_led_v8_lightened.py",
             "export_clover_led_v8_lightened.py", "render_clover_led_v8_lightened.py", Path(__file__).name)]
    return {
        **{f"scenarios/{path.name}": path for path in scenarios},
        **{f"3mf/{path.name}": path for path in plates},
        "README.md": ROOT / "docs" / "clover_v8_lightened.md",
        "docs/clover_v8_lightened_diagnostics.json": ROOT / "docs" / "clover_v8_lightened_diagnostics.json",
        "preview/clover_V8_LIGHTENED_visual_review.png": EXAMPLES / "clover_V8_LIGHTENED_visual_review.png",
        **{f"tools/{path.name}": path for path in tools},
        "tests/test_clover_led_v8_lightened.py": ROOT / "tests" / "test_clover_led_v8_lightened.py",
    }


def content() -> dict[str, bytes]:
    files = {name: path.read_bytes() for name, path in source_files().items()}
    manifest = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items()))
    return {**files, "SHA256SUMS": manifest.encode("utf-8")}


def verify(data: bytes, expected: dict[str, bytes]) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise ValueError("Archive file list differs from the V8 deliverables")
        if (bad := archive.testzip()) is not None:
            raise ValueError(f"Bad archive member: {bad}")
        for name, data in expected.items():
            if archive.read(name) != data:
                raise ValueError(f"Archive member differs from workspace: {name}")
            if name.endswith(".3mf"):
                with zipfile.ZipFile(io.BytesIO(data)) as plate:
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
    result = buffer.getvalue()
    verify(result, files)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify existing archive without writing")
    args = parser.parse_args()
    files = content()
    if args.check:
        data = ARCHIVE.read_bytes()
        verify(data, files)
        print(f"Verified {ARCHIVE}: {len(files) - 1} matching files and SHA256SUMS")
    else:
        data = package(files)
        ARCHIVE.write_bytes(data)
        print(f"Wrote and verified {ARCHIVE}: {len(files) - 1} files and SHA256SUMS")
    print("Archive SHA-256:", hashlib.sha256(data).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
