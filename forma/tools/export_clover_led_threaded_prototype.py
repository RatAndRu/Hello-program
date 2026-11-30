"""Export prototype-only print plates, a review-only assembly and probe STLs.

The recommended plate omits the two experimental plastic M2 screws; purchase
metal DIN 965H/ISO 7046-2 M2x6 instead. The all-parts plate includes them for
experimentation only. Neither file contains electronics, printer settings or
G-code. The separately exported assembly contains electronic mockups and must
never be printed. None proves fit, electrical safety, strength or compliance.
"""
from __future__ import annotations

import argparse
from copy import copy
import io
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forma.geometry import export_3mf, export_stl  # noqa: E402
from forma.run import build  # noqa: E402
from make_clover_led_threaded_prototype import ASSEMBLY, PLATE, plate_content  # noqa: E402

EXAMPLES = ROOT / "examples"
ALL = EXAMPLES / "clover_45_PROTOTYPE_PRINT_ALL_INCLUDING_TEST_SCREWS.3mf"
RECOMMENDED = EXAMPLES / "clover_45_PROTOTYPE_PRINT_RECOMMENDED_NO_SCREWS.3mf"
PREVIEW = EXAMPLES / "clover_45_ASSEMBLY_PREVIEW_NOT_FOR_PRINT.3mf"

FACE = (
    "на_столе_корпус_клевера", "на_столе_лист_верх", "на_столе_лист_право",
    "на_столе_лист_низ", "на_столе_лист_лево",
)
PARTS = {
    "на_столе_крышка": "02_LID_TWO_M2_HOLES",
    "на_столе_ползунок": "03_ONE_PIECE_SLIDER",
    "на_столе_ЭКСПЕРИМЕНТ_винт1": "04_OPTIONAL_TEST_PLASTIC_SCREW_1",
    "на_столе_ЭКСПЕРИМЕНТ_винт2": "05_OPTIONAL_TEST_PLASTIC_SCREW_2",
}
FACE_NAMES = {
    FACE[0]: "BODY_PART_KEEP_REGISTERED",
    FACE[1]: "INLAY_TOP_KEEP_REGISTERED",
    FACE[2]: "INLAY_RIGHT_KEEP_REGISTERED",
    FACE[3]: "INLAY_BOTTOM_KEEP_REGISTERED",
    FACE[4]: "INLAY_LEFT_KEEP_REGISTERED",
}
CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
MAT = "http://schemas.microsoft.com/3dmanufacturing/material/2015/02"
ET.register_namespace("", CORE)
ET.register_namespace("m", MAT)


def build_objects(script: str, **overrides):
    result = build(script, overrides=overrides, analyze_model=False)
    if not result.ok:
        raise ValueError(result.error)
    return result.visible_solids()


def zip_fixed(items: dict[str, bytes]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for filename, data in items.items():
            info = zipfile.ZipInfo(filename, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
    return output.getvalue()


def replace_metadata(model: ET.Element, title: str, description: str) -> None:
    for item in list(model.findall(f"{{{CORE}}}metadata")):
        if item.get("name") in ("Title", "Description"):
            model.remove(item)
    for name, value in reversed((("Title", title), ("Description", description))):
        node = ET.Element(f"{{{CORE}}}metadata", {"name": name})
        node.text = value
        model.insert(0, node)


def plate_data(objects, include_test_screws: bool) -> bytes:
    objects = list(objects)
    expected = set(FACE) | set(PARTS)
    if {obj.name for obj in objects} != expected:
        raise ValueError(f"Unexpected plate objects: {[o.name for o in objects]}")
    if not include_test_screws:
        objects = [o for o in objects if "ЭКСПЕРИМЕНТ_винт" not in o.name]
    with zipfile.ZipFile(io.BytesIO(export_3mf(objects))) as original:
        files = {name: original.read(name) for name in original.namelist()}
    model = ET.fromstring(files["3D/3dmodel.model"])
    res = model.find(f"{{{CORE}}}resources")
    build = model.find(f"{{{CORE}}}build")
    if res is None or build is None:
        raise ValueError("3MF has no resources/build")
    meshes = {node.get("name"): node for node in res.findall(f"{{{CORE}}}object")
              if node.find(f"{{{CORE}}}mesh") is not None}
    if set(meshes) != {o.name for o in objects}:
        raise ValueError("3MF mesh names differ from layout")
    # Forma's default export groups every visible object together. For a real
    # layout use a *single* registered five-component body, but give lid,
    # slider, and each optional screw separate build items and clear names.
    for node in list(res.findall(f"{{{CORE}}}object")):
        if node.find(f"{{{CORE}}}components") is not None:
            res.remove(node)
    new_id = max(int(node.get("id")) for node in res if node.get("id")) + 1
    body_group = ET.SubElement(res, f"{{{CORE}}}object", {
        "id": str(new_id), "type": "model", "name": "01_BODY_AND_4_INLAYS_KEEP_TOGETHER"
    })
    components = ET.SubElement(body_group, f"{{{CORE}}}components")
    for name in FACE:
        node = meshes[name]
        ET.SubElement(components, f"{{{CORE}}}component", {"objectid": node.get("id")})
        node.set("name", FACE_NAMES[name])
    for name, label in PARTS.items():
        if name in meshes:
            meshes[name].set("name", label)
    for item in list(build):
        build.remove(item)
    for id_ in [str(new_id)] + [meshes[name].get("id") for name in PARTS if name in meshes]:
        ET.SubElement(build, f"{{{CORE}}}item", {"objectid": id_})
    suffix = "WITH OPTIONAL TEST SCREWS" if include_test_screws else "BUY METAL SCREWS"
    replace_metadata(model, f"CLOVER 45 FIT-TEST PRINT PLATE - {suffix}",
                     "Print prototype only. Body and four inlays are registered components. "
                     "No electronics. M2 plastic threads and slider are untested. "
                     "This file contains no printer settings or G-code.")
    files["3D/3dmodel.model"] = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    return zip_fixed(files)


def preview_data(objects) -> bytes:
    with zipfile.ZipFile(io.BytesIO(export_3mf(objects))) as original:
        files = {name: original.read(name) for name in original.namelist()}
    model = ET.fromstring(files["3D/3dmodel.model"])
    replace_metadata(model, "CLOVER 45 ASSEMBLY - REVIEW ONLY - DO NOT PRINT",
                     "Contains mock battery, LED, wires, holder and metal screw models. "
                     "It is not a print layout or safe assembly.")
    files["3D/3dmodel.model"] = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    return zip_fixed(files)


def monochrome_probe_meshes(objects):
    by_name = {o.name: o for o in objects}
    if set(by_name) != set(FACE) | set(PARTS):
        raise ValueError("Unexpected print-layout objects")
    body = copy(by_name[FACE[0]])
    for name in FACE[1:]:
        body.manifold += by_name[name].manifold
    components = body.manifold.decompose()
    main = max(components, key=lambda m: m.volume())
    discarded = sum(abs(m.volume()) for m in components if m is not main)
    if discarded > 1e-6:
        raise ValueError(f"Disconnected material in monochrome body: {discarded} mm³")
    body.manifold = main
    return {
        "body": body,
        "lid": by_name["на_столе_крышка"],
        "slider": by_name["на_столе_ползунок"],
        "experimental_screw": by_name["на_столе_ЭКСПЕРИМЕНТ_винт1"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare generated output bytes")
    parser.add_argument("--probe", type=Path, help="also write diagnostic-only STLs to this directory")
    args = parser.parse_args()
    source, plate = ASSEMBLY.read_text(encoding="utf-8"), PLATE.read_text(encoding="utf-8")
    if plate != plate_content(source):
        raise ValueError("Generated .forma layout is out of date")
    layout = build_objects(plate, slider_pos=-0.6, explode=0)
    results = {
        ALL: plate_data(layout, True),
        RECOMMENDED: plate_data(layout, False),
        PREVIEW: preview_data(build_objects(source, slider_pos=-0.6, explode=0)),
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
            "TEMPORARY DIAGNOSTIC STLs. The body inlays are fused monochrome.\n"
            "The prototype has unmeasured electronics, switch and plastic fits.\n", encoding="utf-8")
        for name, obj in monochrome_probe_meshes(layout).items():
            path = args.probe / f"clover45_{name}_probe.stl"
            path.write_bytes(export_stl([obj]))
            print(f"Diagnostic {path}: {obj.manifold.volume():.3f} mm³")
        screws = [o for o in layout if "ЭКСПЕРИМЕНТ_винт" in o.name]
        if len(screws) != 2:
            raise ValueError("Expected two experimental screws")
        path = args.probe / "clover45_experimental_screw_pair_probe.stl"
        path.write_bytes(export_stl(screws))
        print(f"Diagnostic {path}: two separate screws")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
