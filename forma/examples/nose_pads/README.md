# TPU nose pads for glasses

Ready-to-import 3MF: **[nose_pads_tpu.3mf](nose_pads_tpu.3mf)**.
It contains two separate printable objects, already placed side by side.

## Biconcave version

- Compact outline: approximately **8.5 × 12 mm** per pad.
- **Red-blood-cell / biconcave shape**: both the nose-contact side and the back
  dip toward a thinner centre. The rounded outer rim is thicker than the centre.
- There is **no flat bottom and no vertical side wall**.
- Centre material thickness: approximately **1.5 mm**; rim: approximately
  **2.3 mm**.
- Deep blind mounting pockets with **0.10 mm total insertion clearance**.
- A flexible **retaining skirt is inside the top of each pocket**. Its opening
  is 0.14 mm smaller than the nominal stem in each dimension, so the TPU lip
  compresses around the stem and holds it:

| Object | Stem | Main pocket | Pocket depth | Retaining-skirt opening |
|---|---:|---:|---:|---:|
| Nose pad 1 | 2.0 × 3.0 mm | 2.1 × 3.1 mm | 1.0 mm | 1.86 × 2.86 mm |
| Nose pad 2 | 2.0 × 4.0 mm | 2.1 × 4.1 mm | 1.0 mm | 1.86 × 3.86 mm |

The retaining skirt is 0.40 mm high and sits inside the pocket, not around the
outside of the pad. The pocket bottoms leave roughly **0.5 mm** of TPU above
the concave nose surface near the pad centre.

The outline is a compact generic shape because the overall pad size was not
specified. The 3MF is a model, not a sliced G-code file.

## Print settings

- Printer path: **X2D main/left hotend only**, external spool.
- Material: **TPU 85A** for a softer pad or **TPU 90A** for a slightly firmer one.
- Nozzle: **Standard 0.4 mm**; 0.6 mm is also possible.
- Layer height: **0.12–0.16 mm**.
- Orientation: **pocket/retaining-skirt side up**.
- The biconcave shape has no broad flat base. Use supports or a small raft
  under the curved side; the internal retaining skirts themselves need no
  supports.
- Dry the TPU before printing and use the temperature/flow recommendations for
  the exact spool. Do not feed ordinary 85A/90A through the AMS or the auxiliary
  hotend.

## Fit adjustment

The main pocket has 0.10 mm insertion clearance, while the retaining lip has
0.14 mm total interference relative to the stem. To change the grip, edit
`LIP_INSET`: a larger value makes the opening smaller and the grip tighter.
`POCKET_CLEARANCE` changes only the deep part of the pocket. `POCKET_DEPTH`,
`LIP_HEIGHT`, `RIM_HALF_THICKNESS`, `CENTER_HALF_THICKNESS`, `PAD_WIDTH`, and
`PAD_LENGTH` are also editable at the top of
`forma/tools/make_nose_pads.py`.

```bash
python -m pip install numpy trimesh manifold3d pillow
python forma/tools/make_nose_pads.py
```

STL copies, mounting-side and contact-side previews, and a cross-section drawing
are included for convenience.
