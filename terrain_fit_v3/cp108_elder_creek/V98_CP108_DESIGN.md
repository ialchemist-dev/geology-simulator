# V98 CP108 / ATT-108-A: Elder Creek real-terrain forward test (frozen design and readiness)

**Status:** FROZEN DESIGN AND READINESS PACKAGE. **No real trials have been run.** The author ran exactly one tiny synthetic ABI smoke call (16×16 grid, 4 steps). The coordinator runs `execute` only after an independent review.

**Banner for every result:** SYNTHETIC FORWARD RUN FROM LOW-PASS IC ON MEASURED ELDER CREEK — NOT A HISTORICAL RECONSTRUCTION

Package directory: `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/`
Machine-readable source of truth: `FROZEN_V98_CP108_SPEC.json` (`frozen_design` must equal the runner's `FROZEN` dict, and `execute` refuses if it does not).

## 1. Question and scope

CP108 asks one question. Starting from a heavily smoothed (σ = 400 m) version of measured Elder Creek topography, does the frozen, unmodified E0 engine move the surface toward the measured present-day morphology? Morphology here means elevation, main-channel position and drainage density, and the test is scored on a frozen independent spatial holdout. The comparison is against a neutral baseline that does nothing.

- This is an owner-directed forward test. CP108 adds **no new mechanism** and does **not** rerun CP107. The CP107 ALT-2 freeze stays in force. The CP107 review is pinned read-only at sha256 `80153de3…a9a3`.
- The CP103/CP106 limitation was caprock scarp over-steepening on synthetic Utah-style domains. Elder Creek is a soil-mantled Coast Range basin, so CP108 neither tests that limitation nor reverses the freeze.

## 2. Site alternatives

| Alt | Site | Status | Reason |
|---|---|---|---|
| **A** | Elder Creek, CA (USGS 11475560), archived USGS 3DEP 1 m → 25 m | **SELECTED** | Official data is already on disk with pinned ETags and sha256. The basin is complete (C1 closure PASS, zero edge inflow, 675 m collar). Needs no network. |
| B | Dry Creek, ID | not available here | No DEM on disk. Needs live network, which this sandbox does not have. |
| C | Hurricane Cliffs | ineligible | Clipped watershed, so not a complete basin. |
| D | Federal-only USGS HBN fallback | not available here | Needs a network intake. |

**Fallback order if A fails a gate:** D, then B. Each would need its own separately reviewed network intake. C is never eligible.

## 3. Frozen inputs (sha256 verified, fail closed)

| Input | Repo-relative path | sha256 |
|---|---|---|
| Observed 25 m grid | `…/v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_obsH_25m_frozen.npz` | `955ff7d6…697f` |
| Intake receipt | `…/v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_post_intake_receipt.json` | `97b1fbca…f601` |
| NLDI basin (USGS-11475560) | `…/v9_5_att105c_official_metadata_verification/raw_metadata/c1_04_nldi_usgs_11475560_basin.json` | `c2b7c369…8e28` |
| E0_LOCKED dylib | `…/preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib` | `8196430a…79a9` |
| E0 source | `…/release_src/engine/space_lem.cpp` | `1239dfd5…be01` |
| CP107 freeze review | `…/v9_7_cp107_alt1_mass_wasting_vs_alt2_freeze_design/V97_CP107_ALT1_VS_ALT2_DESIGN_INDEPENDENT_REVIEW.md` | `80153de3…a9a3` |

`…` = `inverse-pilot/terrain-fit-overnight/phase3_local_detail`. The full hashes are in the spec and the manifest.

About the grid: 273 × 322 cells, dx 25 m, EPSG:26910, origin "lower" (row 0 = south). The data are official USGS 3DEP tiles from CA_NoCAL_Wildfires_B3_2018 with pinned ETags, zero NoData and seam RMSE 5.6e-5 m. The outlet median elevation is 432.76 m, versus a gage datum of 430.268 m. M_BASIN covers 27,033 cells (16.896 km²).

## 4. Independent coverage check (NLDI)

The NLDI lon/lat polygon (35 vertices, treated as GRS80) is projected with a Transverse Mercator implementation written for CP108 (Krüger n-series, UTM 10N; no pyproj). It is rasterized onto the 25 m grid by testing each cell center (even-odd rule). The projected polygon reproduces the ATT-105C independent review: area 16.773771 km², with the bbox matching to < 1 cm.

| Quantity | Value | Preregistered gate |
|---|---|---|
| NLDI polygon area (UTM plane) | 16.773771 km² | — |
| NLDI raster area | 16.770000 km² | — |
| M_BASIN area | 16.895625 km² | — |
| Area relative difference (M_BASIN vs NLDI) | **+0.726 %** | \|·\| ≤ 2 % → **PASS** |
| IoU (raster vs M_BASIN) | **0.9614** | ≥ 0.80 → **PASS** |

## 5. Flow routing (the same function everywhere)

- **Depression handling:** Barnes (2014) priority-flood, seeded with every ROI perimeter cell. The heap key is (z, row, col). Neighbors are visited in the order E, SE, S, SW, W, NW, N, NE, where row − 1 is south. A filled cell is raised to at least parent + ε·d, with ε = 1e-5 m per cardinal step (×√2 on diagonals).
- **D8:** Interior cells drain to the neighbor with the steepest strictly positive drop. Ties go to the first maximum in E…NE order. Perimeter cells are sinks.
- **Accumulation:** Cell areas are summed in descending order of filled elevation.
- **Reproduction of the archived extractor:** The D8 area grid matches the archived `A_d8_km2` exactly (max abs diff 0.0 km²). The archived basin-restricted `chan_d8_0p10` mask is reproduced exactly. The D8 upstream area of outlet (220, 45) is exactly M_BASIN. There are 0 interior pits and every link runs strictly downhill.

## 6. Frozen spatial holdout

M_HOLD is the union of the two complete D8 tributary sub-basins rooted at rc (168, 183) and (176, 154), intersected with M_BASIN. These roots come from `gateC2SplitDetails.splitDiagnostics.nearestRejectedCandidates[0]` in the D2 intake receipt, which was written on 2026-12-18, before CP108 existed. M_CAL = M_BASIN ∖ M_HOLD.

| Check | Result | Requirement |
|---|---|---|
| Hold area fraction | **0.331150815669737** (8,952 / 27,033 cells) | within 0.002 of 0.331151 → exact |
| Sub-basin cells | 5,753 + 3,199, no overlap | — |
| M_CAL ∩ M_HOLD | 0 cells; M_CAL ∪ M_HOLD = M_BASIN | 0 |
| Hold cells that fail to reach their own root without touching M_CAL | 0 | 0 |
| Root receivers lie in M_CAL (on the main stem) | yes | yes |
| Observed channel length, A ≥ 0.10 km² (D8) | hold **10,664.4 m**, cal **23,237.2 m** | each ≥ 5 km |
| 4-connected components | hold 2, cal 1 | hold = 2 complete sub-basins, cal = 1 |

**Transparency note:** The v9.5 contiguity rule required one component, so it rejected this holdout and the v9.5 P4 verdict **stays unchanged**. CP108 adopts a new, non-retroactive rule that allows exactly 2 complete sub-basins.

## 7. Initial condition (IC) and neutral baseline

- **IC:** `scipy.ndimage.gaussian_filter(obsH, sigma=16 cells = 400 m, mode="reflect", truncate=4.0)` over the full ROI. The same frozen array (npz key `IC`) is used for every trial. IC range is 464.2–1173.7 m, versus 395.3–1289.6 m for obs. Basin relief is 703.9 m for the IC and 864.2 m for obs. The basin mean |obs − IC| is 44.97 m.
- **Disclosure:** The IC keeps relief at scales above ~1 km, including over the holdout. Baseline and candidates share it identically. The holdout protects **parameter selection**, not the IC.
- **B0 (trial 1):** The IC itself, scored as a terminal surface with zero solver calls. B0 involves no fitting, so it was computed during readiness:

| B0 metric | M_CAL | M_HOLD | M_BASIN |
|---|---|---|---|
| Elevation RMSE (m) | **54.642** | **53.961** | **54.418** |
| Bias (m, diagnostic) | −0.386 | −4.614 | −1.786 |
| Main-channel F1 (P / R) | **0.2431** (0.349 / 0.186) | **0.2480** (0.322 / 0.202) | **0.2449** (0.341 / 0.191) |
| Dd ratio sim/obs (\|ln\|) | **0.8053** (0.216) | **0.4649** (0.766) | **0.6983** (0.359) |

## 8. Candidates (trials 2–5; ≤ 4 solver calls)

Each candidate is an unmodified E0 forward run from the IC, with `init_R_override = IC` and `init_H_override = zeros`. Only K_r varies (with K_s = K_r): **{1e-6, 3e-6, 1e-5, 3e-5}** for C1…C4. All other values are fixed:

- **Forcing:** `mech_id = 5`, uniform uplift `uniform_U = 1.5e-4 m/yr`. This is a nominal prior. The 0.12–0.18 mm/yr ¹⁰Be range appears only in project-local design text and has not been verified against a primary source, so it serves as forcing, not as a validation target.
- **Time and boundaries:** duration 150,000 yr, n_steps 300 (dt = 500 yr), routing_mode 0 (D8 + implicit SPACE), bc_mode 0, outlet_mask 15. With these settings all four ROI edges are Dirichlet, held at IC values, and receive no uplift.
- **Fluvial:** m_exp 0.5, runoff_r 1.0, V_settle 1.0, H_star 0.5, phi 0.3, F_f 0.2, A_crit 0, space_gs_iters 6 (the default in the wrapper's `make_default_config`).
- **Hillslope:** D_hill 0.005 m²/yr, S_crit 1.25, alpha_crit 0.92, diff_2d_iso 1.
- **Features off:** lith_mode 0, no joints, cliff, fan, inflow or micro-roughness, noise_rms 0, record_stride 0. Unused fields take the wrapper defaults, with provenance noted in the runner.

**Checks against the C++ source (`space_lem.cpp`):**
- mech 5 sets the tectonic increment to `frac·U·T` on non-outlet cells. `init_R_override` and `init_H_override` are copied directly with memcpy, and micro-relief is skipped when R is overridden.
- alpha_crit falls inside its clamp of [0.5, 0.995]. S_crit is in the nonlinear range [1e-3, 1e4). phi and F_f are inside their documented ranges. `has_fluvial` requires outlet_mask ≠ 0, which holds.
- **No values needed changing.**

**Base-level caveat:** The simulation's base level is the ROI boundary held at IC values, not the gage outlet. Elder Creek drains through interior cell (220, 45) toward the west edge.

**Selection rule (calibration only):** Among comparable candidates, pick the lowest M_CAL RMSE, breaking ties by higher M_CAL F1. Holdout metrics are reported for every trial and never used to select.

## 9. Metrics (identical code for obs and every surface)

Topology is computed on the full-ROI surface and then restricted to M_CAL, M_HOLD and M_BASIN.

1. **Elevation RMSE:** `sqrt(mean((z − obs)²))` over the mask, with no vertical shift or registration. Bias is reported as a diagnostic.
2. **Main-channel F1:** Channels are cells with D8 area ≥ 0.25 km² (400 cells) after the priority-flood fill in §5. The tolerance is 2 cells (50 m), measured with a Euclidean distance transform.
   - P = the fraction of in-mask simulated channel cells within tolerance of observed channels.
   - R = the fraction of in-mask observed channel cells within tolerance of simulated channels.
   - F1 = 2PR/(P+R), defined as 0 when either set is empty.
3. **Drainage density:** Dd = the D8 flow-step length (25 m cardinal, 25√2 m diagonal) of cells with A ≥ 0.10 km² inside the mask, divided by the mask area (km/km²). The report gives Dd_sim/Dd_obs and |ln ratio|.

**Observed Dd:** M_CAL 2.0563, M_HOLD 1.9061, **M_BASIN 2.0065 km/km²**. This matches the archived DdD8 of 2.0065329791 exactly (same D8 conventions, so there is no method difference to disclose).
**Sanity check:** obs scored against obs gives RMSE 0, F1 1 and ratio 1 on all three masks. A constant +3 m shift gives RMSE = bias = 3, F1 = 1 and ratio = 1.

## 10. Outputs per comparable trial (written by `execute` under `results/`)

- **Terminal image:** measured and simulated surfaces side by side (hillshade plus elevation, color scale fixed to the obs basin range), with basin (black) and holdout (magenta) outlines, observed main channels (cyan) drawn over the simulated surface, the metrics text, and the banner. If the image exceeds 3.5 MiB it is re-rendered at lower dpi; if it is still too large, no image is written.
- **Trend files:** a row appended to `cp108_elder_creek_trend.csv`, and `cp108_elder_creek_trend.png` regenerated. The plot puts trial index on x and has three panels: RMSE, F1 and Dd ratio, each for cal and hold. B0 appears as dashed reference lines and the selected candidate as a star.
- **Data:** `cp108_trialNN_<id>_terminal_eta.npz` (float64), plus `cp108_run_summary.json` with per-trial metrics, diag, timings, rc and the selection.
- **Failures:** Trials with nonzero rc, diag.ok ≠ 1, non-finite eta, a child error or a cap abort go to `cp108_elder_creek_failures.csv` and **never** into the trend.

## 11. Caps and execution guards

- **Caps:** ≤ 4 real solver calls (a `SolverBudget` hard counter), 0 retries. Per-call wall cap 3600 s and total cap 3600 s, enforced by killing the spawned child process that alone loads the dylib. Results storage ≤ 50 MiB; each PNG ≤ 3.5 MiB.
- **`execute` refuses unless all of these hold:**
  - `results/` is absent.
  - `--require-review-sha256` matches `V98_CP108_INDEPENDENT_READINESS_REVIEW.md`.
  - The review contains the standalone line `VERDICT: CLEAR_V98_CP108_READY_FOR_LIMITED_RUN` and no other `VERDICT:` line (so any HOLD verdict refuses).
  - `--require-manifest-sha256` matches the manifest, and every package file and pinned input still matches its hash.
  - SPEC `frozen_design` equals the runner constants.
  - The frozen npz equals a fresh recomputation.
  - No input path matches the denylist (sealed, Notch, CASE_F, round5, 40m).
- **Readiness-check** never loads a dylib. The tests hard-block `ctypes.CDLL` and `LoadLibrary`.

## 12. ABI and smoke evidence

- **Struct layout:** `space_lem.cpp` has no `static_assert`. The runner therefore parses `struct SimConfig` and `struct SimDiagnostics` from the pinned C++ source and compares each field's name, type and order with the ctypes lists (copied from `space_wrapper.py`, sha256 `b3e08234…91af`, not imported). It also computes an independent LP64 layout.
  - SimConfig: **90 fields, 728 B**; offsets match.
  - SimDiagnostics: **14 fields, 104 B**.
  - The `run_space_lem` 13-argument signature matches.
- **smoke-abi (run once by the author, in a spawned child):** synthetic 16×16 grid, 4 steps, dt 500 yr, K_r 1e-5, all other values frozen.
  - rc **0**, diag.ok **1**.
  - Call time **0.28 ms**; dylib load 9.9 ms; child wall time 0.082 s.
  - Cumulative mass residual 2.4e-13. Tectonic volume 36,750 m³, exactly 14²·625·0.3. Dirichlet edges unchanged. Interior Δz 0.17–0.30 m against 0.30 m of uplift.
- **Runtime estimate:** Naive N×steps scaling (×25,754) gives **≈ 7 s per real call**. Real terrain adds N log N routing, Newton/CG diffusion and Gauss-Seidel passes, so plan for roughly 1–12 min per call. The 3600 s total cap bounds the run.

## 13. Leakage controls

- The holdout roots predate CP108, and the hold fraction is reproduced exactly.
- Selection uses only M_CAL.
- Obs, baseline and candidates all use the same IC, the same metric code and the same routing.
- All values were frozen before any candidate metric existed. B0 is the only surface scored before the review.
- The IC's large-scale relief over the holdout is disclosed (§7).

## 14. Claim limits

- The results support claims about present-day morphology consistency only: elevation RMSE, main-channel F1 and Dd ratio against the measured 3DEP-derived 25 m surface.
- **No claims** about formation age, uplift history or causal history. No field-validation claim beyond the stated holdout metrics.
- uniform_U is nominal forcing.
- The CP107 ALT-2 freeze is preserved, and the v9.5 P4 verdict is unchanged.

## 15. Readiness verdict (author)

Every author-side gate passes: pins, NLDI coverage, D8 reproduction, holdout, metric sanity, IC and npz parity, ABI, config validity, spec parity, manifest, guards, results absent, and privacy. The final run is recorded in the manifest and the readiness output. The author verdict is **READY FOR INDEPENDENT REVIEW**, which does not authorize execution. The guarded command template is:

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/run_v98_cp108_elder_creek.py execute --require-review-sha256 <SHA256_OF_V98_CP108_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp108_readiness_manifest.json>
```
