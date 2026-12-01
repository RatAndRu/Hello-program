"""Export separate V2 prototype parts and a one-clicker fit-test coupon.

Everything is an unprinted, unvalidated mechanical concept. The model-only
assembly contains mock electronics and is never a print plate. Two modeled M2
screws are optional: the preferred plate omits them. No 3MF has G-code or
printer settings, and the button springs are separate parts, not multicolor
components fused to the shell.
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forma.geometry import export_3mf, export_stl  # noqa: E402
from export_clover_led_threaded_prototype import (  # noqa: E402
    CORE, build_objects, replace_metadata, zip_fixed,
)
from make_clover_led_inset_clicker_prototype import (  # noqa: E402
    ASSEMBLY, PLATE, COUPON, KEYS, plate_content, coupon_content,
)

EXAMPLES = ROOT / "examples"
RECOMMENDED = EXAMPLES / "clover_45_V2_INSET_CLICKER_PRINT_NO_SCREWS.3mf"
ALL = EXAMPLES / "clover_45_V2_INSET_CLICKER_PRINT_WITH_TEST_SCREWS.3mf"
PREVIEW = EXAMPLES / "clover_45_V2_ASSEMBLY_REVIEW_NOT_FOR_PRINT.3mf"
ONE_BUTTON = EXAMPLES / "clover_45_V2_ONE_BUTTON_FIT_TEST.3mf"

PRINT_NAMES = {
    "на_столе_корпус": "01_BODY_INSET_POCKET_NEEDS_SUPPORT",
    "на_столе_крышка": "02_INSET_LID_TWO_M2_HOLES",
    "на_столе_ползунок": "03_ONE_PIECE_SLIDER",
    "на_столе_ЭКСПЕРИМЕНТ_винт1": "04_OPTIONAL_PRINTED_M2_SCREW_1",
    "на_столе_ЭКСПЕРИМЕНТ_винт2": "05_OPTIONAL_PRINTED_M2_SCREW_2",
}
for direction, en, _angle, _color in KEYS:
    PRINT_NAMES[f"на_столе_сердце_{direction}"] = f"HEART_{en.upper()}_SEPARATE_CAP"
    PRINT_NAMES[f"на_столе_пружина_{direction}"] = f"SPRING_{en.upper()}_SEPARATE_FLEXURE"
COUPON_NAMES = {
    "на_столе_фрагмент": "01_ONE_BUTTON_BODY_FIT_COUPON",
    "на_столе_сердце": "02_ONE_BUTTON_CAP",
    "на_столе_пружина": "03_ONE_BUTTON_SPRING",
}


def make_3mf(objects, names, title, description) -> bytes:
    objects = list(objects)
    if {o.name for o in objects} != set(names):
        raise ValueError(f"Unexpected objects: {[o.name for o in objects]} vs {list(names)}")
    with zipfile.ZipFile(io.BytesIO(export_3mf(objects))) as original:
        files = {name: original.read(name) for name in original.namelist()}
    model = ET.fromstring(files["3D/3dmodel.model"])
    res = model.find(f"{{{CORE}}}resources")
    build = model.find(f"{{{CORE}}}build")
    if res is None or build is None:
        raise ValueError("Missing 3MF resources/build")
    meshes = {n.get("name"): n for n in res.findall(f"{{{CORE}}}object")
              if n.find(f"{{{CORE}}}mesh") is not None}
    if set(meshes) != set(names):
        raise ValueError("3MF object names do not match source")
    # No grouped/fused bodies: every colored cap and its printed spring must
    # remain a separate physical part and print at its own position.
    for node in list(res.findall(f"{{{CORE}}}object")):
        if node.find(f"{{{CORE}}}components") is not None:
            res.remove(node)
    for item in list(build):
        build.remove(item)
    for source, label in names.items():
        node = meshes[source]
        node.set("name", label)
        ET.SubElement(build, f"{{{CORE}}}item", {"objectid": node.get("id")})
    replace_metadata(model, title, description)
    files["3D/3dmodel.model"] = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    return zip_fixed(files)


def preview_3mf(objects) -> bytes:
    with zipfile.ZipFile(io.BytesIO(export_3mf(objects))) as original:
        files = {name: original.read(name) for name in original.namelist()}
    model = ET.fromstring(files["3D/3dmodel.model"])
    replace_metadata(model, "CLOVER 45 V2 EXPERIMENTAL ASSEMBLY - DO NOT PRINT",
                     "Review only: includes unmeasured mock electronics and nominal screws. "
                     "Four springs and four heart caps are separate unproven mechanisms.")
    files["3D/3dmodel.model"] = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    return zip_fixed(files)


def plate_data(objects, screws):
    keep = {name: label for name, label in PRINT_NAMES.items()
            if screws or "ЭКСПЕРИМЕНТ_винт" not in name}
    selected = [o for o in objects if o.name in keep]
    return make_3mf(selected, keep,
                    "CLOVER 45 V2 - EXPERIMENTAL FIT TEST - " +
                    ("WITH OPTIONAL PLASTIC M2" if screws else "NO SCREWS"),
                    "All items are separate. Four heart caps and four plastic springs are "
                    "not proven to click or return. Body may need support under its centered lug. "
                    "No electronics, G-code or printer settings.")


def coupon_data(objects):
    return make_3mf(objects, COUPON_NAMES, "CLOVER 45 V2 - ONE BUTTON TEST COUPON",
                    "Exact cropped upper-leaf region, one separate cap and one separate spring. "
                    "Test fit, retention, travel and return; this is not a finished device.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare output bytes")
    parser.add_argument("--probe", type=Path, help="write diagnostic-only STLs")
    args = parser.parse_args()
    assembly = ASSEMBLY.read_text(encoding="utf-8")
    if PLATE.read_text(encoding="utf-8") != plate_content(assembly):
        raise ValueError("Print-layout source is out of date")
    if COUPON.read_text(encoding="utf-8") != coupon_content(assembly):
        raise ValueError("Coupon source is out of date")
    layout = build_objects(PLATE.read_text(encoding="utf-8"))
    sample = build_objects(COUPON.read_text(encoding="utf-8"))
    results = {
        RECOMMENDED: plate_data(layout, False),
        ALL: plate_data(layout, True),
        PREVIEW: preview_3mf(build_objects(assembly)),
        ONE_BUTTON: coupon_data(sample),
    }
    ok = True
    for path, data in results.items():
        if args.check:
            same = path.exists() and path.read_bytes() == data
            print(f"{'Up to date' if same else 'Out of date'}: {path}")
            ok &= same
        else:
            path.write_bytes(data)
            print(f"Wrote {path} ({len(data)} bytes)")
    if args.probe:
        args.probe.mkdir(parents=True, exist_ok=True)
        (args.probe / "NOT_FOR_PRINTING.txt").write_text(
            "TEMPORARY DIAGNOSTIC STLs; not print plates. V2 fit/click/safety unverified.\n",
            encoding="utf-8")
        index = {o.name: o for o in layout + sample}
        for label, name in {
            "body": "на_столе_корпус", "lid": "на_столе_крышка",
            "slider": "на_столе_ползунок", "heart": "на_столе_сердце_верх",
            "spring": "на_столе_пружина_верх", "coupon_body": "на_столе_фрагмент",
        }.items():
            path = args.probe / f"clover45_v2_{label}_probe.stl"
            path.write_bytes(export_stl([index[name]]))
            print(f"Diagnostic {path}: {index[name].manifold.volume():.3f} mm³")
        pair = [o for o in layout if "ЭКСПЕРИМЕНТ_винт" in o.name]
        (args.probe / "clover45_v2_screws_probe.stl").write_bytes(export_stl(pair))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
