"""Export separate printable V9 parts and fit coupons, not the assembly scene.

V9 opens the upper button pocket to the wiring chamber and trims the lug
bridge. It is unprinted, unassembled and not an electrical design. The thin
V8 slotted spring is still experimental; the V7 spring is a separate control.
P3 x 0.8 is a matched non-ISO printed thread. Test on the actual printer.
"""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from forma.geometry import export_stl  # noqa: E402
from export_clover_led_threaded_prototype import CORE, build_objects  # noqa: E402
from export_clover_led_inset_clicker_prototype import make_3mf  # noqa: E402
from export_clover_led_integrated_clips_v5 import (  # noqa: E402
    PRINT_NAMES as V5_PRINT_NAMES, BUTTON_NAMES as V5_BUTTON_NAMES,
    SLIDER_NAMES, LED_NAMES, HOLDER_NAMES, THREAD_NAMES,
)
import make_clover_led_v9_cleaned as maker  # noqa: E402

EXAMPLES = ROOT / "examples"
PRINT_3MF = EXAMPLES / "clover_45_V9_CLEANED_SEPARATE_PARTS.3mf"
BUTTON_3MF = EXAMPLES / "clover_45_V9_CLEANED_BUTTON_SPRING_COMPARE.3mf"
SLIDER_3MF = EXAMPLES / "clover_45_V9_CLEANED_SLIDER_TEST.3mf"
LED_3MF = EXAMPLES / "clover_45_V9_CLEANED_LED_TEST.3mf"
HOLDER_3MF = EXAMPLES / "clover_45_V9_CLEANED_FOUR_CLIP_TEST.3mf"
THREAD_3MF = EXAMPLES / "clover_45_V9_CLEANED_THREE_THREAD_TESTS.3mf"

PRINT_NAMES = {name: label.replace("SEPARATE_FLEXURE", "V8_THIN_SLOTTED_EXPERIMENTAL")
               if "пружина_" in name else label for name, label in V5_PRINT_NAMES.items()}
BUTTON_NAMES = {**V5_BUTTON_NAMES,
                "на_столе_пружина_контроль": "04_V7_SLOTTED_CONTROL_SPRING_SEPARATE"}
BUTTON_NAMES["на_столе_пружина"] = "03_V8_THIN_SLOTTED_SPRING_SEPARATE"
DESCRIPTION = ("Experimental V9 based on the published V8 and reconstructed V7. "
               "The upper button pocket is open to the wiring chamber and the lug bridge was trimmed. "
               "Unprinted, unassembled and unmeasured; no electronics, G-code or printer profile. "
               "Fit, isolation, spring return, snap, fatigue and electrical safety are unverified. "
               "P3 x 0.8 is a matched non-ISO printed thread. Print fit coupons first.")
LAYOUTS = (
    (maker.PLATE, PRINT_3MF, PRINT_NAMES, "V9 CLEANED - 13 SEPARATE PARTS"),
    (maker.BUTTON_TEST, BUTTON_3MF, BUTTON_NAMES, "V9 BUTTON COUPON - V8 AND V7 SPRINGS"),
    (maker.SLIDER_TEST, SLIDER_3MF, SLIDER_NAMES, "V9 ROUNDED SLIDER FIT TEST"),
    (maker.LED_TEST, LED_3MF, LED_NAMES, "V9 LED CLIPS AND NOMINAL GAUGE"),
    (maker.HOLDER_TEST, HOLDER_3MF, HOLDER_NAMES, "V9 FOUR HOLDER CLIPS TEST"),
    (maker.THREAD_TEST, THREAD_3MF, THREAD_NAMES, "V9 THREE NON-ISO THREAD FIT TESTS"),
)
PROBE_OBJECTS = {
    "body": (maker.PLATE, "на_столе_корпус"),
    "lid": (maker.PLATE, "на_столе_крышка"),
    "slider": (maker.PLATE, "на_столе_ползунок"),
    "heart": (maker.PLATE, "на_столе_сердце_верх"),
    "spring_v8": (maker.BUTTON_TEST, "на_столе_пружина"),
    "spring_v7_control": (maker.BUTTON_TEST, "на_столе_пружина_контроль"),
    "button_body": (maker.BUTTON_TEST, "на_столе_фрагмент"),
    "slider_body": (maker.SLIDER_TEST, "на_столе_фрагмент_щели"),
    "led_body": (maker.LED_TEST, "на_столе_LED_фрагмент"),
    "holder_body": (maker.HOLDER_TEST, "на_столе_фрагмент_отсека"),
    "holder_dummy": (maker.HOLDER_TEST, "на_столе_имитация"),
    "screw": (maker.THREAD_TEST, "на_столе_винт_1"),
}


def canonical_3mf_signature(data: bytes) -> tuple:
    """Compare our 3MFs without depending on kernel vertex/triangle ordering.

    Preserve triangle winding, every triangle's palette assignments, all other
    model XML (including names, materials, metadata, and build transforms),
    vertex/triangle counts, and all other ZIP members. Coordinates stay at
    full exported float64 precision. This is not a geometric tolerance or a
    mesh-repair routine: even a small coordinate or color change is detected.
    Only the subset actually produced by our exporter is accepted.
    """
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError("Duplicate or corrupt 3MF ZIP member")
        members = {name: archive.read(name) for name in names}
    model = ET.fromstring(members.pop("3D/3dmodel.model"))
    ns = "{" + CORE + "}"
    resources = model.find(ns + "resources")
    if resources is None:
        raise ValueError("3MF has no resources")
    signatures = []
    for obj in resources.findall(ns + "object"):
        mesh = obj.find(ns + "mesh")
        if mesh is None:
            raise ValueError("3MF contains a non-mesh object")
        vertex_node, triangle_node = mesh.find(ns + "vertices"), mesh.find(ns + "triangles")
        if vertex_node is None or triangle_node is None:
            raise ValueError("3MF mesh is missing vertices or triangles")
        vertices = []
        for node in vertex_node:
            if node.tag != ns + "vertex" or set(node.attrib) != {"x", "y", "z"} or len(node):
                raise ValueError("Unsupported 3MF vertex")
            vertices.append([float(node.attrib[k]) for k in ("x", "y", "z")])
        vertices = np.asarray(vertices, dtype="<f8").reshape(-1, 3)
        if not np.isfinite(vertices).all():
            raise ValueError("Non-finite 3MF vertex")
        triangles, palette = [], []
        for node in triangle_node:
            if (node.tag != ns + "triangle" or set(node.attrib) != {"v1", "v2", "v3", "pid", "p1"}
                    or len(node)):
                raise ValueError("Unsupported 3MF triangle properties")
            triangles.append([int(node.attrib[k]) for k in ("v1", "v2", "v3")])
            palette.append([int(node.attrib[k]) for k in ("pid", "p1")])
        triangles = np.asarray(triangles, dtype=np.int64).reshape(-1, 3)
        palette = np.asarray(palette, dtype=np.int64).reshape(-1, 2)
        if not len(triangles) or triangles.min() < 0 or triangles.max() >= len(vertices):
            raise ValueError("Invalid 3MF triangle indices")
        if np.any(palette < 0) or np.any(palette > 0xFFFFFFFF):
            raise ValueError("Invalid 3MF palette index")
        facets = vertices[triangles].copy()
        facets[facets == 0] = 0  # negative zero is geometrically identical
        # Cyclic rotations preserve winding; reversing any two vertices does not.
        first = np.lexsort((facets[:, :, 2], facets[:, :, 1], facets[:, :, 0]), axis=1)[:, 0]
        indices = (first[:, None] + np.array([0, 1, 2])) % 3
        facets = np.take_along_axis(facets, indices[:, :, None], axis=1).reshape(-1, 9)
        records = np.column_stack((facets, palette)).astype("<f8", copy=False)
        order = np.lexsort(tuple(records[:, i] for i in range(10, -1, -1)))
        digest = hashlib.sha256(np.ascontiguousarray(records[order]).tobytes()).hexdigest()
        signatures.append((obj.get("id"), len(vertices), len(triangles), digest))
        vertex_node[:] = []
        triangle_node[:] = []
    return (tuple(sorted(members.items())), ET.tostring(model, encoding="utf-8"), tuple(signatures))


def same_3mf(actual: bytes, expected: bytes) -> bool:
    try:
        return canonical_3mf_signature(actual) == canonical_3mf_signature(expected)
    except (ValueError, KeyError, IndexError, ET.ParseError, zipfile.BadZipFile):
        return False


def verify_sources() -> None:
    for path, expected in maker.outputs().items():
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            raise ValueError(f"Generated scene missing or stale: {path}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="compare 3MF geometry and metadata, ignoring mesh order; do not rewrite")
    ap.add_argument("--probe", type=Path, help="write temporary diagnostic STL meshes, not print plates")
    ap.add_argument("--variant-dir", type=Path, help="separate output directory for a configured plate and slider coupon")
    ap.add_argument("--switch-x", type=float, help="mock switch X offset, between -2 and 2 mm")
    ap.add_argument("--thread-gap", type=float, choices=(.15, .20, .25), help="radial clearance chosen by physical coupon")
    args = ap.parse_args()
    if args.switch_x is not None and not -2 <= args.switch_x <= 2:
        ap.error("--switch-x must be between -2 and 2")
    variant = args.variant_dir is not None
    if not variant and (args.switch_x is not None or args.thread_gap is not None):
        ap.error("parameter overrides require --variant-dir")
    if variant and (args.check or args.probe):
        ap.error("a variant cannot be combined with --check or --probe")
    verify_sources()
    if variant:
        args.variant_dir.mkdir(parents=True, exist_ok=True)
        sx = -1.5 if args.switch_x is None else args.switch_x
        gap = .20 if args.thread_gap is None else args.thread_gap
        label = f"X_{sx:+.2f}_GAP_{gap:.2f}"
        for source, dest, names in (
            (maker.PLATE, args.variant_dir / f"clover_V9_CLEANED_{label}.3mf", PRINT_NAMES),
            (maker.SLIDER_TEST, args.variant_dir / f"clover_V9_CLEANED_SLIDER_{label}.3mf", SLIDER_NAMES),
        ):
            objects = build_objects(source.read_text(encoding="utf-8"), switch_x=sx, thread_gap=gap)
            dest.write_bytes(make_3mf(objects, names, "V9 CONFIGURED " + label, DESCRIPTION))
            print(f"Wrote {dest}")
        return 0

    ok = True
    scenes = {}
    for source, dest, names, title in LAYOUTS:
        objects = build_objects(source.read_text(encoding="utf-8"))
        scenes[source] = {obj.name: obj for obj in objects}
        data = make_3mf(objects, names, title, DESCRIPTION)
        if args.check:
            same = dest.is_file() and same_3mf(dest.read_bytes(), data)
            ok &= same
            print(f"{'Up to date' if same else 'Out of date'}: {dest}")
        else:
            dest.write_bytes(data)
            print(f"Wrote {dest} ({len(data)} bytes)")
    if args.probe:
        args.probe.mkdir(parents=True, exist_ok=True)
        (args.probe / "NOT_FOR_PRINTING.txt").write_text(
            "Temporary diagnostic STLs, not print plates. V9 is an unvalidated prototype.\n", encoding="utf-8")
        for label, (scene, name) in PROBE_OBJECTS.items():
            dest = args.probe / f"clover45_v9_{label}_probe.stl"
            dest.write_bytes(export_stl([scenes[scene][name]]))
            print(f"Diagnostic mesh (not a print plate): {dest}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
