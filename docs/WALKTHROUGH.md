# Real simulator walkthrough

Release operator sheet • synthetic geology • desktop

**Main take:** Record actual work in the official app, in a dedicated simulator tab. Start with **Blank Project** and create the model using the controls below. Do not load the checked-in fixture during this take. Do not capture the rest of the desktop or use vendor assets. Record the app commit and viewport size separately.

**Reproduction pass:** After the main take, **Open JSON** → `examples/walkthrough.json` → **Solve 3D Model** to reproduce the final settings. This file is deliberately synthetic and is not a replacement for showing actual authoring. `Blank Project` creates two undeformed starter units, not an empty data structure.

## 1. Author a model from Blank

1. In **Domain & Base**, name the model **Synthetic fold and normal fault**. Keep the starter domain: width 2,000 m, depth 1,200 m, elevation 0–1,000 m, grid 48×32×28. Sketch the hump by clicking the canvas (or click **+ Point**), then use the table for exact `(x,z)` values: `(0,180)`, `(850,265)`, `(2000,185)` m. Set the base strike slope to 0.02.
2. In **Layers**, rename the starter layers **Lower Sandstone** and **Middle Shale**; leave thicknesses 180 m and 160 m and the default colors. Click **+ Layer** and set **Upper Siltstone**, 120 m, color **#c87968** (use the native color picker in hex mode).
3. In **Events**, click **+ Fold**. Name it **Prescribed Fold**. Enter axis x0 650 m, amplitude 110 m, wavelength 1,450 m, phase 0 rad, envelope width 900 m, strike slope 0.12, yCenter 600 m, strike length 1,500 m. Solve and show the curved beds in the XZ section.
4. Click **+ Planar** and leave it *after* the fold. Name it **Normal Fault**. Set pivot x0 1,140 m, z0 500 m, dip 55°, direction +X, initial throw **−60 m**, drag width 0 m, strike slope 0, yCenter 600 m, strike length 0 (untapered). Solve once, edit the existing throw to **−120 m**, show the stale indicator, then solve again. Keep −120 m for the rest of the walkthrough. Keep **Y Cut** around `iy=17` (y ≈ 656.3 m) so the XZ section cuts across the fault. Optionally turn **Fault Blocks** shading on, then off so the stratigraphic colors carry the story.

This is prescribed kinematics, not a stress solution. A forward-kernel check at the fold axis moves a marker up by 110 m. For the isolated planar event, the hanging-wall test marker at (1700, 600, 600) m moves to approximately (1784.025, 600, 480) m; the footwall marker at (800, 600, 600) m stays fixed. These are kernel checks, not a claim that clicking a voxel can measure precisely that displacement.

## 2. Replay, inspect, and exchange

5. In **Surface**, turn on **Enable Landscape Evolution** and set 25,000 yr, 25 steps, K = 0.00005, m = 0.5, n = 1, settling = 0.10, **open** boundary. Solve. Move the **Model stage** slider through **initial layers → folded only → folded and faulted → after erosion and deposition**. Pause after each solve at the same camera and Y cut; partial-stage export is intentionally disabled. Return via **Back to Full Model**.
6. With **Sediment** visible, orbit the volume, then inspect each cut. Useful indices are `ix=35` (x ≈ 1,479.2 m), `iy=17` (y ≈ 656.3 m), `iz=15` (z ≈ 553.6 m). Start from full extents (`47,31,27`); show one control at a time so the audience can see which plane moves. In the final XY plane, sediment has material ID 65535. Click a colored 2D section with the readout visible; only state the material actually picked.
7. Show the budget, **Save JSON**, click **Blank Project**, and **Open JSON** with the file the app just downloaded (not the checked-in fixture). Re-solve, confirm that the model name, three layers, two events and landscape values survived, and compare the budget/section again. From the solved full stage, **Export VTK** and **Export Budget**.
8. Independently read the exported VTK (below) and show its dimensions, spacing, cell-center origin and both scalar names. Never put a file picker with unrelated files or user information in the recorded frame. If needed, use an empty receipt folder prepared for this capture and a separate narrow verification shot.

## 3. Reproducibility and limits

Run `node --test` and this fixture check from the repo root. The pinned baseline is `4daf0d0`; for the actual recording include the **tested official commit** in the shot sheet. On that baseline the full test suite passed (34 tests), and running this fixture through the app's serializer in Node, then reading the VTK with the independent parser, verified the receipt below and a byte-identical JSON re-solve/VTK re-export. This does not verify browser downloads, reopen behavior, or capture; confirm those in the actual take.

```sh
node -e 'const m=require("./model.cjs"); const s=m.solve(require("./examples/walkthrough.json")); console.log(s.extents, s.metadata.clipping, s.budget.landscape.total, s.budget.voxelized)'
```

At the stated resolution, the solver returns 43,008 voxels, with 814 eroded and 397 sediment voxels; no clipping or footprint holes. The final topography spans about 522–808 m. The modeled solid-volume budget is approximately 46,193,727.794 m³ incised, 22,296,950.654 m³ stored, and 23,896,777.140 m³ exported. The computed residual is about −7.45×10⁻⁸ m³. These are **heightfield** amounts; the discrete voxel volumes need not match them exactly. Report CPU/render timings only as observed, if at all.

### External VTK reader

On a machine with the Python `vtk` package in its selected environment, pass the browser export as `VTK_FILE`:

```sh
VTK_FILE=/path/to/synthetic-fold-and-normal-fault.volume.vtk python3 - <<'PY'
import os, math, vtk
r = vtk.vtkStructuredPointsReader()
r.SetFileName(os.environ["VTK_FILE"])
r.ReadAllScalarsOn()
r.Update()
g = r.GetOutput()
a = g.GetPointData()
assert g.GetDimensions() == (48, 32, 28)
assert g.GetNumberOfPoints() == 43008
pairs = zip(g.GetSpacing(), (2000 / 48, 1200 / 32, 1000 / 28))
assert all(math.isclose(a, b, abs_tol=1e-8) for a, b in pairs)
pairs = zip(g.GetOrigin(), (1000 / 48, 600 / 32, 500 / 28))
assert all(math.isclose(a, b, abs_tol=1e-8) for a, b in pairs)
material = a.GetArray("material_id")
block = a.GetArray("fault_block")
assert material and block and material.GetNumberOfTuples() == block.GetNumberOfTuples() == 43008
assert sum(material.GetValue(i) == 65535 for i in range(43008)) == 397
assert {block.GetValue(i) for i in range(43008)} == {0, 2}
print(g.GetDimensions(), g.GetOrigin(), g.GetSpacing(), material.GetName(), block.GetName())
PY
```

If the external toolkit is not installed, the repository's [independent ASCII reader](../benchmarks/verify-vtk.cjs) validates the header and both scalar arrays without importing the app or solver. It checks the file, not independent graphical display:

```sh
node benchmarks/verify-vtk.cjs /path/to/synthetic-fold-and-normal-fault.volume.vtk 35 17 15
```

The receipt should show dimensions `[48, 32, 28]`, spacing ≈ `[41.667, 37.5, 35.714]` m, center origin ≈ `[20.833, 18.75, 17.857]` m, 43,008 samples and 397 with material ID 65535. At the probe, expect material ID 65535 and block 0. Fault blocks are bitmasks; the normal fault is event two, so its set bit is 2, not 1.

This run is a synthetic verification case. It is not field-calibrated, a geomechanical stress solution, a Landlab SPACE implementation, or a reconstruction of the reference product's solver. Keep the real MP4 private for acceptance.
