# V98C CP108 / ATT-108-C: Elder Creek outlet (base-level) boundary correction — frozen preregistration and readiness

**Status:** FROZEN PREREGISTRATION AND READINESS PACKAGE. **No real trials have been run, and the dylib has never been loaded by this package.** The execution of this preregistration is labelled **ATT-108-D**. The coordinator runs `execute` only after an independent readiness review.

**Banner for every output:** SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL — NOT A HISTORICAL RECONSTRUCTION

Package: `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/`. Source of truth: `FROZEN_V98C_CP108C_SPEC.json` (`frozen_design` must equal the runner's `FROZEN`; `execute` refuses otherwise).

## 1. The single change

ATT-108-A (preregistration) and ATT-108-B (certified execution) ran four E0 candidates from a σ = 400 m low-pass IC. The ROI edges were Dirichlet at IC values, which held base level far too high:

- Gage outlet cell (220, 45): IC 474.91 m against measured 425.42 m (+49.5 m).
- Elder Creek ROI exit cell (272, 79): IC 471.87 m against measured 395.35 m (+76.5 m).
- Perimeter obs − IC: −146.48 … +102.77 m, mean −27.51 m. Lowest measured perimeter cell is 395.35 m, but the lowest perimeter IC is 464.16 m.

The ATT-108-B outcome audit (§7, sha256 `e47d725e…`) recommended correcting the base level first. ATT-108-C changes **only the initial surface handed to E0**: `init_R_override = IC_BC` instead of `IC`. IC_BC differs from IC only in an outer edge band. Every other item is identical to ATT-108-A and is checked by code:

| Item | Status vs ATT-108-A | How it is enforced |
|---|---|---|
| obs, IC, M_BASIN, M_CAL, M_HOLD, OBS_MAIN_CH, OBS_DD_CH | byte-identical; read from the pinned ATT-108-A npz (`43ac56e9…`), not copied | arrays also recomputed from pinned obsH: all `array_equal`, IC max diff 0.0 m |
| RMSE / F1 / Dd definitions, 0.25 / 0.10 km² thresholds, 50 m tolerance | identical | SPEC `metrics` equals ATT-108-A SPEC; `compute_metrics`, `_f1`, `_dd`, `d8_topology`, `priority_flood_eps` are textually identical (AST check, 40 shared names) |
| Selection rule (min M_CAL RMSE, tie-break M_CAL F1) | identical, applied to D1..D4 only | `select_candidate` textually identical |
| K_r grid {1e-6, 3e-6, 1e-5, 3e-5}, K_s = K_r | identical | cfg dicts built from ATT-108-A SPEC `engine_fixed` equal ours for every K |
| Engine config (U 1.5e-4 m/yr, 150 kyr, 300 steps, routing_mode 0 = D8, bc_mode 0, outlet_mask 15, …) | identical except the `init_R_override` text | only differing `engine_fixed` key is `init_R_override` |
| E0 dylib `libspace_lem_1239dfd52731.dylib` (`8196430a…`) | identical, unmodified | sha256 checked; loaded only inside a spawned child |
| Baseline B0 | identical; **not re-run** | recomputed B0 must equal ATT-108-B trial 1 exactly |

**Routing stays D8.** MFD routing is a separate future test. It is not part of this attempt.

## 2. Boundary correction (MEASURED_EDGE_BAND)

- **Distance:** `d = min(row, ny−1−row, col, nx−1−col)`, the Chebyshev cell distance to the nearest grid edge. The band is d = 0…7, i.e. width W = 8 cells (200 m).
- **Weight:** `w = 1 − d/8`. So w = 1 on the edge ring and w = 0.125 at d = 7.
- **Formula:** `IC_BC = w·obs + (1−w)·IC` on band cells, evaluated in float64 exactly as written. Every other cell is an exact copy of IC.
- **Boundary condition:** the edge ring (d = 0) equals obs exactly. It stays Dirichlet (bc_mode 0, outlet_mask 15: all four edges are held at their initial value and receive no uplift). The band interior (d = 1…7) is ordinary interior: it is uplifted and evolves.
- **Frozen npz:** `cp108c_frozen_inputs.npz` holds only `IC_BC` (float64, 273×322) and `M_BAND_CHANGED` (bool, `IC_BC != IC`). Everything else is referenced by hash.

**Verified invariants** (readiness gate G3):

| Check | Value |
|---|---|
| Band cells / changed cells / edge-ring cells | 9,264 / 9,264 / 1,186 |
| Band cells in M_BASIN, M_CAL, M_HOLD | 0, 0, 0 |
| Minimum centre distance, band cell to M_BASIN cell | **500 m** (required ≥ 475 m); basin starts at d = 27 |
| IC_BC == IC on every M_BASIN cell, and on every non-band cell | exact |
| IC_BC == obs on the edge ring | exact |
| IC_BC − IC in band | −146.48 … +102.77 m, mean −13.35 m |
| Basin cells with obs below the lowest perimeter initial value | IC 1.31 % → IC_BC 0 % |

> **Disclosure (observed-data use).** IC_BC uses measured elevations inside the 200 m perimeter collar band. The band lies outside every scoring mask and ≥ 500 m from M_BASIN. This is a small, explicit use of observed data for the boundary only.

**Static diagnostic, not a trial:** scoring IC_BC itself, with no solver call, gives metrics identical to B0 on all three masks. The band alone changes no score.

## 3. Independent outlet verification (diagnostic; nothing is fitted)

Source: NWIS expanded site file `c1_01_nwis_11475560_expanded.rdb` (sha256 `878ffda2…0e97`), verified field by field:

- dec_lat 39.72956555, dec_long −123.643883 (NAD83)
- coord_acy_cd F (±5″), coord_meth_cd M
- alt_va 1411.64 ft NAVD88, alt_acy_va 0.33 ft
- drain_area 6.50 mi² (16.835 km², against M_BASIN 16.896 km²)

| Quantity | Result |
|---|---|
| UTM 10N (own Krüger TM, GRS80) | E 444821.922, N 4397940.515 |
| Independent Snyder (PP 1395) series | agrees to 0.14 mm |
| **Grid cell containing the gage point** | **(219, 45)**, 9.89 m from its centre |
| Frozen outlet (220, 45) | 23.92 m from the gage point (dE +9.42, dN −21.99 m). This equals the intake's recorded snap distance of 23.919 m |
| NWIS horizontal accuracy (±5″) | ±119 m E, ±154 m N, so the offset is inside it |
| Cell (219, 45) | hillslope cell with A = 0.00125 km², not in M_BASIN. The frozen (220, 45) is the channel cell with A = 16.896 km² = M_BASIN |
| Gage datum 1411.64 ft | 430.268 m (international ft) or 430.269 m (US survey ft); ±0.10 m |
| DEM at (219, 45) | 431.38 m (+1.11 m vs gage). This is also the median of the 3 cell centres within 25 m |
| DEM at frozen outlet (220, 45) | 425.42 m (−4.85 m vs gage) |
| Intake 1 m median within 25 m (receipt) | 432.76 m (+2.50 m) |
| D8 path, outlet → ROI edge (obs topology) | exits at **(272, 79)** (north edge); 3,933.5 m long; 131 cells; exit A = 22.78 km² |
| Exit cell: obs / IC / IC_BC | 395.35 / 471.87 / 395.35 m |
| Outlet → exit drop: obs / IC / IC_BC | 30.07 / 3.04 / 79.57 m |
| Path cells inside the band / outside it | 8 / 123. Maximum IC on the path outside the band is **498.68 m**, which is 23.8 m above the outlet IC |

**Reading.** The gage coordinate falls one cell south of the frozen outlet, on the valley side slope. This is within the published coordinate accuracy and matches the intake's snap. The outlet stays at (220, 45), and this attempt changes nothing about it.

**Caveat.** The band lowers only the last 200 m of the exit path. The 123 collar cells between the gage and the band keep their IC values, including a 498.7 m smoothed "dam" across the valley. In this attempt, base-level lowering must propagate through about 3.7 km of collar by fluvial incision before it reaches the gage. That is part of what H_BC tests.

## 4. Baseline B0 (not re-run)

B0 is the same low-pass IC scored as is. Before `results/` may exist, the runner recomputes B0 with the shared metric code and requires bit-for-bit equality with:

- the ATT-108-B trend CSV row 1: 13 metric columns
- the ATT-108-B summary trial 1: 33 fields

Both match exactly.

| B0 | M_CAL | M_HOLD | M_BASIN |
|---|---|---|---|
| RMSE (m) | 54.642 | 53.961 | 54.418 |
| F1 | 0.2431 | 0.2480 | 0.2449 |
| Dd ratio | 0.8053 | 0.4649 | 0.6983 |
| Main-channel mean residual (m) | +85.02 | +90.92 | +86.79 |
| Outlet-cell residual (m) | +49.49 | | |

All four ATT-108-B candidates are also reproduced exactly from their pinned terminal eta files. These are the same-K paired references:

| ATT-108-B trial | Main-channel residual CAL / HOLD / BASIN (m) | Outlet residual (m) |
|---|---|---|
| C1 (K 1e-6) | +105.34 / +110.57 / +106.91 | +72.08 |
| C2 (K 3e-6) | +99.69 / +104.18 / +101.03 | +71.42 |
| C3 (K 1e-5) | +74.40 / +76.91 / +75.16 | +69.94 |
| C4 (K 3e-5) | +0.67 / −21.40 / −5.96 | +67.03 |

## 5. Candidates (trials 6–9; ≤ 4 solver calls)

| Index | ID | K_r | Paired ATT-108-B trial |
|---|---|---|---|
| 6 | D1_BC_Kr_1e-06 | 1e-6 | 2 (C1) |
| 7 | D2_BC_Kr_3e-06 | 3e-6 | 3 (C2) |
| 8 | D3_BC_Kr_1e-05 | 1e-5 | 4 (C3) |
| 9 | D4_BC_Kr_3e-05 | 3e-5 | 5 (C4) |

Each run is an unmodified E0 forward run with `init_R_override = IC_BC` and `init_H_override = 0`. All other config values are those of ATT-108-A. The comparable-trial rule is unchanged. ATT-108-B call times were 9–24 s per call, 66 s in total.

## 6. Preregistered hypothesis and reporting

**H_BC (primary, falsifiable):** For K_r ≥ 1e-5, the boundary-corrected run lowers the mean residual (sim − obs) on observed main-channel cells in M_BASIN (759 cells) relative to the same-K ATT-108-B run.

- **Test:** δ_K = resid(D, K) − resid(B, K) for K = 1e-5 (D3 − C3) and K = 3e-5 (D4 − C4).
- **SUPPORTED:** both D trials are comparable and both δ_K < 0.
- **FALSIFIED:** any comparable δ_K ≥ 0.
- **NOT_TESTABLE:** otherwise.
- **Sign convention:** the test uses the signed residual. At K = 3e-5, ATT-108-B is already at −5.96 m, so a further decrease there means deeper over-incision. |resid| changes are reported descriptively but do not decide H_BC.

**Also reported, with no thresholds and no retuning:**

- Per-K paired deltas (ATT-108-D − ATT-108-B) for RMSE, bias, F1 and Dd ratio on M_CAL, M_HOLD and M_BASIN.
- The outlet-cell residual z[220,45] − obs[220,45].
- The main-channel mean residual on M_CAL, M_HOLD and M_BASIN.
- Each candidate against B0, for the same quantities.
- Whether the edge ring stayed equal to its initial value.

**Selection:** the ATT-108-D selection uses M_CAL only. ATT-108-B's selection (trial 4) stands as recorded.

## 7. Outputs (written by `execute` under `results/`; nothing exists yet)

- **Per comparable trial:**
  - `cp108c_trialNN_<id>_terminal_eta.npz` (float64).
  - `cp108c_trialNN_<id>_terminal.png`: measured and simulated panels with identical extent and identical colour scale (obs basin range), hillshade, basin and holdout outlines, the band's inner edge and the outlet marker. The simulated panel shows observed-only (cyan), simulated-only (red) and both (yellow) main channels, with a legend. Each image carries the banner, the attempt label `ATT-108-D`, the metrics and the deltas against the same-K ATT-108-B run.
- **Fixed-site benchmark trend:** `cp108_elder_creek_benchmark_trend.csv` and `.png`.
  - The CSV is seeded from the frozen ATT-108-B trend CSV, after its sha256 `77fe6e51…` is verified. Rows 1–5 are copied verbatim, with `attempt = ATT-108-B` and `boundary = IC_EDGES`.
  - Comparable ATT-108-D trials are appended as indices 6–9, with `attempt = ATT-108-D` and `boundary = MEASURED_EDGE_BAND`.
  - The PNG separates the two attempts by colour, marker, line style and a shaded region. It keeps the B0 reference lines, the Dd = 1 line, the ATT-108-D selection (gold star) and the recorded ATT-108-B selection (hollow star).
- **`cp108c_failures.csv`:** always created, header only if there are no failures. Failed or non-comparable trials go only here.
- **`cp108c_run_summary.json`:** metrics, diagnostics, timings, paired deltas, deltas against B0, the H_BC verdict and the claim limits.

## 8. Guards and caps

- **Caps:**
  - ≤ 4 solver calls (`SolverBudget`), 0 retries.
  - Per-call and total wall time ≤ 3600 s each, enforced by killing the spawned child, which is the only process that loads the dylib.
  - Storage ≤ 50 MiB; each PNG ≤ 3.5 MiB.
- **Modes:** `readiness-check` (never loads the dylib) and `execute`. There is no smoke-abi mode. The ABI was validated in ATT-108-A with the same dylib and structs. Here the struct lists are textually identical to ATT-108-A's and are re-parsed from the pinned C++ source: SimConfig has 90 fields, 728 B; SimDiagnostics has 14 fields, 104 B; offsets match; the 13-argument signature matches.
- **`execute` refuses unless all of these hold:**
  - `results/` is absent.
  - `--require-review-sha256` matches `V98C_CP108C_INDEPENDENT_READINESS_REVIEW.md`, which contains **exactly one** standalone line `VERDICT: CLEAR_V98C_CP108C_READY_FOR_LIMITED_RUN` and no other `VERDICT:` line.
  - `--require-manifest-sha256` matches, and every package file matches its manifest sha and byte count.
  - Every upstream pin and all 21 ATT-108-A/B files are unchanged, and ATT-108-B `results/` still holds exactly 13 files.
  - SPEC equals the runner constants, SPEC/config parity and code parity with ATT-108-A hold, and the ABI parse passes.
  - Target identity, npz parity, B0 parity and ATT-108-B reproduction all hold. These run before `results/` is created.
- **Robustness:** rendering errors after `results/` exists are caught and recorded, so they cannot abort the run (cf. ATT-108-A note N6).

## 9. Leakage controls and claim limits

- Observed data enter the solver input only through the 200 m perimeter band (disclosed in §2), and through the low-pass IC that was already shared in ATT-108-A.
- Selection uses M_CAL only. No mask, metric, threshold or engine value changes. All values are frozen before any ATT-108-D metric exists.
- Claims are limited to present-day morphology consistency.
- M_HOLD results are stated only as change relative to B0 and relative to the same-K ATT-108-B run.
- No formation-age, uplift-history, causal or field-validation claims.
- uniform_U is nominal forcing.
- The CP107 ALT-2 freeze is preserved and no mechanism is added. All ATT-108-A/B archives are read-only and pinned.

## 10. Author readiness verdict

All readiness gates pass:

- G1 pins, plus ATT-108-A/B files unchanged
- G2 target identity
- G3 IC_BC invariants and G3b npz parity
- G4 outlet verification
- G5 B0 parity and G5b ATT-108-B reproduction
- G6 metric sanity
- G7 ABI source parse
- G8 config parity and G8b code parity
- G9 spec parity
- G10 manifest
- G11 guards
- G12 results absent
- G13 privacy
- G14 trend seed

The final run is recorded in the manifest. The author verdict is **READY FOR INDEPENDENT REVIEW**; that verdict does not authorize execution.

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/run_v98c_cp108c_outlet_boundary.py execute --require-review-sha256 <SHA256_OF_V98C_CP108C_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp108c_readiness_manifest.json>
```
