# TPU nose pads for glasses

Ready-to-import 3MF: **[nose_pads_tpu.3mf](nose_pads_tpu.3mf)**.
It contains two separate printable objects, already placed side by side:

| Object | Mounting stem | Pocket in the pad | Pocket depth |
|---|---:|---:|---:|
| Nose pad 1 | 2.0 × 3.0 mm | 2.2 × 3.2 mm | 1.1 mm |
| Nose pad 2 | 2.0 × 4.0 mm | 2.2 × 4.2 mm | 1.1 mm |

## Shape

- Approximate outline: **13 × 19 mm** per pad.
- Maximum thickness: **2.0 mm**.
- Thin rounded perimeter: approximately **0.85 mm**.
- Flat nose-contact side, gently domed mounting side.
- Blind pockets leave about **0.9 mm** of TPU between the pocket bottom and the nose-contact side.
- The pocket dimensions include **0.20 mm total clearance** (0.10 mm per side).

These dimensions are a practical first version based on the dimensions supplied in chat.
The exact overall pad size was not specified, so the outline is a generic rounded
oval rather than a scan of the original pads. The 3MF is a model, not a sliced
G-code file.

## Print settings

- Printer path: **X2D main/left hotend only**, external spool.
- Material: **TPU 85A** for a softer pad or **TPU 90A** for a slightly firmer one.
- Nozzle: **Standard 0.4 mm**; 0.6 mm is also possible.
- Layer height: **0.12–0.16 mm**.
- Orientation: **pocket side up**, flat nose-contact side on the build plate.
- Supports: **not required**.
- The small solid parts can be printed with 100% infill and 3–4 walls.
- Dry the TPU before printing and use the temperature/flow recommendations for
  the exact spool. Do not feed ordinary 85A/90A through the AMS or the auxiliary
  hotend.

## Fit adjustment

If the pockets are too tight or loose, edit `POCKET_CLEARANCE` in
`forma/tools/make_nose_pads.py` and regenerate. Increasing it by 0.10 mm adds
0.05 mm clearance per side. `POCKET_DEPTH`, `PAD_WIDTH`, `PAD_LENGTH`, and
`CENTER_THICKNESS` are also editable at the top of the generator.

STL copies of the two objects and a preview image are included for convenience.
