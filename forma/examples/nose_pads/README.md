# TPU nose pads for glasses

Ready-to-import 3MF: **[nose_pads_tpu.3mf](nose_pads_tpu.3mf)**.
It contains two separate printable objects, already placed side by side.

## Current version

- Compact rounded outline: approximately **8.5 × 12 mm** per pad.
- Maximum thickness: **2.0 mm**.
- **Concave nose-contact surface** with a 0.55 mm deep dish and a flat outer
  contact rim. The dish follows the nose instead of pressing with one point.
- A thin **fixing skirt** runs around the mounting-side perimeter. It is fused
  into the body, is 0.45 mm thick, rises about 0.65 mm above the local edge,
  and flares outward by 0.20 mm so it can flex and grip.
- Blind pockets have **zero nominal clearance**; the flexible TPU itself creates
  the tight fit:

| Object | Mounting stem | Pocket in the pad | Pocket depth |
|---|---:|---:|---:|
| Nose pad 1 | 2.0 × 3.0 mm | 2.0 × 3.0 mm | 0.8 mm |
| Nose pad 2 | 2.0 × 4.0 mm | 2.0 × 4.0 mm | 0.8 mm |

The pockets leave roughly **0.65–0.70 mm** of TPU above the concave surface.
The outline is a compact generic shape because the overall pad size was not
specified. The 3MF is a model, not a sliced G-code file.

## Print settings

- Printer path: **X2D main/left hotend only**, external spool.
- Material: **TPU 85A** for a softer pad or **TPU 90A** for a slightly firmer one.
- Nozzle: **Standard 0.4 mm**; 0.6 mm is also possible.
- Layer height: **0.12–0.16 mm**.
- Orientation: **pocket/skirt side up**, concave nose-contact side down.
- Supports: use a small support/raft under the concave side if the slicer does
  not bridge the shallow dish cleanly. The mounting pockets themselves need no
  supports.
- The small solid parts can be printed with 100% infill and 3–4 walls.
- Dry the TPU before printing and use the temperature/flow recommendations for
  the exact spool. Do not feed ordinary 85A/90A through the AMS or the auxiliary
  hotend.

## Fit adjustment

`POCKET_CLEARANCE` is **0.0**. If the fit needs to be even tighter, set it to
-0.05 or -0.10 mm: this reduces each pocket dimension by that total amount, so
-0.10 mm means 0.05 mm interference per side. If the fit is too tight, use a
small positive value instead.

Edit `POCKET_CLEARANCE`, `POCKET_DEPTH`, `DISH_DEPTH`, `PAD_WIDTH`,
`PAD_LENGTH`, `CENTER_THICKNESS`, or the skirt parameters at the top of
`forma/tools/make_nose_pads.py` and regenerate:

```bash
python -m pip install numpy trimesh manifold3d pillow
python forma/tools/make_nose_pads.py
```

STL copies of the two objects and preview images are included for convenience.
