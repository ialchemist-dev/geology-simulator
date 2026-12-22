# V98E CP108 / ATT-108-E: Elder Creek MFD routing — frozen preregistration and readiness

**Status:** FROZEN PREREGISTRATION AND READINESS PACKAGE. **No real trials have been run, and the dylib has never been loaded by this package.** The execution of this preregistration is labelled **ATT-108-F**. The coordinator runs `execute` only after an independent readiness review.

**Banner for every output:** SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL AND IMFD ROUTING — NOT A HISTORICAL RECONSTRUCTION

Package: `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/`. Source of truth: `FROZEN_V98E_CP108E_SPEC.json` (`frozen_design` must equal the runner's `FROZEN`; `execute` refuses otherwise).

## 1. The single change (vs ATT-108-C/D)

The certified ATT-108-B outcome audit (§4–§5, sha256 `e47d725e…`) and ATT-108-D outcome audit (§5–§6, sha256 `a87ac6d5…`) documented pervasive grid-aligned D8 striping at 0°/45°/90°/135° in all high-$K_r$ runs: at $K_r = 10^{-5}$ and $3\times 10^{-5}$, the short-wavelength ($2$–$4$-cell) erosion field carries **3.14×** (D3) and **3.62×** (D4) the isotropic share of spectral energy on grid orientations, compared with **0.92×** for the measured terrain (`obs − IC`). Base-level boundary correction in ATT-108-D left that striping essentially unchanged (`3.144 → 3.139` at $10^{-5}$; `3.698 → 3.617` at $3\times 10^{-5}$).

ATT-108-E changes **exactly one engine field** relative to ATT-108-C/D:

- `routing_mode: 0` (D8 + implicit SPACE) $\to$ **`routing_mode: 2`** (Multi-Pass Implicit Coupled Holmgren MFD SPACE 1.0, `step_fluvial_imfd_space` at `space_lem.cpp` L1328, dispatched at L2234–L2235, in unmodified `E0_LOCKED` `libspace_lem_1239dfd52731.dylib` `8196430a…`) using the **already-frozen `mfd_p = 2.0`**, which executes the exact `ratio * ratio` fast path at `space_lem.cpp` L1435 without introducing any new parameter.

| Item | Status vs ATT-108-C/D (and ATT-108-A/B) | How it is enforced |
|---|---|---|
| `obs`, `IC`, `M_BASIN` (27,033 cells), `M_CAL`, `M_HOLD` (8,952 cells, 33.115%), `OBS_MAIN_CH`, `OBS_DD_CH` | byte-identical; read by hash from `v9_8_cp108_elder_creek_real_terrain/cp108_frozen_inputs.npz` (`43ac56e9…`), **never copied** | recomputed from pinned `obsH` (`955ff7d6…`): all `array_equal`, `IC` max diff 0.0 m |
| `IC_BC` (`MEASURED_EDGE_BAND`, 8-cell 200 m collar blend) & `M_BAND_CHANGED` | byte-identical; read by hash from `v9_8_cp108c_elder_creek_outlet_boundary/cp108c_frozen_inputs.npz` (`21c5d62d…`), **never copied** (no local `.npz`) | recomputed from `make_ic_bc(obs, IC)`: exact `array_equal`; `IC_BC == IC` on `M_BASIN` and on its entire bounding box |
| RMSE / F1 / Dd definitions, 0.25 / 0.10 km² thresholds, 50 m tolerance, D8 post-run extractor | identical | SPEC `metrics` equals ATT-108-A and ATT-108-C; 39 shared names AST-identical to both A and C, plus 7 C-extra names AST-identical to C |
| Selection rule (min `M_CAL` RMSE, tie-break higher `M_CAL` F1) | identical, applied strictly to comparable `E1..E4` only | `select_candidate` AST-identical; prior recorded selections (trial 4 `C3`, trial 8 `D3`) untouched |
| `K_r` grid `{1e-6, 3e-6, 1e-5, 3e-5}`, `K_s = K_r` | identical | `cfg` dicts built from ATT-108-C SPEC differ on **only** `routing_mode` (`2` vs `0`) across all 90 `SimConfig` fields |
| Engine config (`uniform_U = 1.5e-4`, `duration_yr = 150000`, `n_steps = 300`, `space_gs_iters = 6`, `D_hill = 0.005`, `S_crit = 1.25`, `alpha_crit = 0.92`, `diff_2d_iso = 1`, `outlet_mask = 15`, `bc_mode = 0`, `mfd_p = 2.0`, `init_H_override = zeros`) | identical except `routing_mode: 0 → 2` | `spec_parity_with_predecessors` enforces `engine_differing_keys_vs_att108c == ["routing_mode"]` |
| `E0_LOCKED` dylib (`8196430a…`) & source (`1239dfd5…`) | identical, unmodified | sha256 pinned; dylib loaded only inside spawned child during `execute` |
| Baseline `B0` | identical; **not re-run** | recomputed `B0` must equal ATT-108-B/D trial 1 bit-for-bit |

### Why `routing_mode = 2` (`mfd_p = 2.0`) is tested before `routing_mode = 3` (Hybrid IMFD)

1. **Pure single-field change, zero new parameters:** `mfd_p = 2.0` was already frozen in `ENGINE_FIXED` for both ATT-108-A and ATT-108-C and hits the exact `ratio * ratio` fast path (`space_lem.cpp` L1435). Under `routing_mode = 2`, `is_hybrid = (cfg.routing_mode == 3)` (L1373) is `false`, so `mfd_p_chan` and `A_trans` are completely inactive.
2. **Zero coupling to the scoring metric scales:** `routing_mode = 3` introduces an explicit transition area `A_trans = 5e4 m²` (0.05 km²) and channel exponent `mfd_p_chan = 12.0` — placing a routing-regime switch only a factor of 2 below the 0.10 km² Dd threshold and 5× below the 0.25 km² main-channel F1 threshold. Testing uniform Holmgren `p = 2.0` first avoids confounding the MFD striping test with area-threshold placement near the metric scales.
3. **Clean falsifiability and staged progression:** If uniform dispersive `p = 2.0` suppresses short-wavelength grid striping (`H_MFD = SUPPORTED`) yet over-diffuses trunk channels (broadening valleys or degrading F1/Dd), that empirical outcome cleanly motivates `routing_mode = 3` as a separate, independently preregistered follow-up.

### Why the post-run scoring extractor remains D8

All post-run metrics (RMSE, bias, main-channel F1, Dd ratio, and channel network-geometry diagnostics) keep the **exact same D8 extractor** (`priority_flood_eps`, `d8_topology`, `_f1`, `_dd`, `compute_metrics`, AST-verified identical to ATT-108-A and ATT-108-C):

- It guarantees strict apples-to-apples comparability across all 13 trials (`B0`, `C1..C4`, `D1..D4`, `E1..E4`) on the fixed Elder Creek benchmark trend, without moving the observed target masks (`OBS_MAIN_CH`, `OBS_DD_CH`) or `Dd_obs` (`2.006533 km/km²`).
- Scoring an MFD-evolved terminal surface with a fixed topographic D8 extractor tests directly whether MFD evolution carves genuine valley topography that steers channels rather than grid-aligned rills.

## 2. Preregistered striping and network-geometry metrics

All four diagnostics are deterministic, frozen before execution, and match the certified ATT-108-B outcome audit (§5) definitions verbatim (reproducing every published audit value on `obs`, `B0`, and `C1..C4` to every printed digit):

1. **`grid_orient_energy_ratio` (`E_grid_iso`):**
   - Domain: tight bounding box of `M_BASIN`, rows `[27..241]`, cols `[44..292]` (`215 × 249` cells). Because `M_BASIN` begins at Chebyshev edge distance `d = 27`, `IC_BC == IC` identically on the entire bounding box.
   - Signal: `diff = z[27:242, 44:293] − IC[27:242, 44:293]` (`null` if `diff == 0` identically, as for `B0`), mean-subtracted over the box and multiplied by the separable 2D Hann window `np.outer(np.hanning(h), np.hanning(w))`.
   - Spectrum: `P = |fft2(win_diff)|²`, normalized frequencies `fx = fftfreq(w)`, `fy = fftfreq(h)`, `fr = hypot(fx, fy)`, restricted to the 2–4-cell wavelength band `0.25 <= fr <= 0.50` (`31,540` FFT bins).
   - Grid-aligned subset: `ang = degrees(arctan2(fy, fx)) % 180.0`, `d45 = |((ang + 22.5) % 45.0) − 22.5| <= 5.0°` around `{0°, 45°, 90°, 135°}` (`7,024` FFT bins; isotropic bin fraction `7024 / 31540 = 0.222701`).
   - Ratio: `E_grid_iso = (sum(P[grid_band]) / sum(P[band])) / (count(grid_band) / count(band))`.
   - Synthetic controls (gate G5): a 3-cell wave at 0° or 45° gives `E_grid_iso = 4.490` (`1 / 0.2227`), whereas a 3-cell wave at 22.5° gives `1.03 × 10⁻⁸`, and `obs − IC` gives `0.917` (no grid bias).
2. **`dir_entropy_bits`:** Shannon entropy (base 2, max 3.0 bits) of the 8 D8 flow-direction codes on simulated channel cells (`A >= 0.10 km²` inside `M_BASIN`).
3. **`straight_run_frac`:** Share of channel cells (`A >= 0.10 km²` inside `M_BASIN`) whose D8 receiver is an interior cell (not a perimeter sink) with the exact same D8 direction code.
4. **`parallel_lane_frac`:** Share of channel cells `(r, c)` (`A >= 0.10 km²` inside `M_BASIN`) with D8 direction `k` having another channel cell `(nr, nc)` in the same channel set at perpendicular lattice offset `s · (pr, pc)` for `s ∈ {-2, -1, +1, +2}`, with the same D8 direction `k` and neither cell being the D8 receiver of the other. Exact perpendicular unit lattice steps `(pr, pc) = (−dc, dr)` for `D8_DIRS[k] = (dr, dc)`:

| `k` | Dir `(dr, dc)` | Perp step `(pr, pc)` | Checked offsets `s ∈ {-2,-1,+1,+2}` |
|---|---|---|---|
| 0 | E `(0, +1)` | `(-1, 0)` | `(r±1, c)`, `(r±2, c)` |
| 1 | SE `(-1, +1)` | `(-1, -1)` | `(r±1, c±1)`, `(r±2, c±2)` |
| 2 | S `(-1, 0)` | `(0, -1)` | `(r, c±1)`, `(r, c±2)` |
| 3 | SW `(-1, -1)` | `(+1, -1)` | `(r∓1, c±1)`, `(r∓2, c±2)` |
| 4 | W `(0, -1)` | `(+1, 0)` | `(r±1, c)`, `(r±2, c)` |
| 5 | NW `(+1, -1)` | `(+1, +1)` | `(r±1, c±1)`, `(r±2, c±2)` |
| 6 | N `(+1, 0)` | `(0, +1)` | `(r, c±1)`, `(r, c±2)` |
| 7 | NE `(+1, +1)` | `(-1, +1)` | `(r∓1, c±1)`, `(r∓2, c±2)` |

### Frozen reference values (recomputed offline from pinned archives)

| Surface | Ch cells (`A ≥ 0.10 km²`) | `dir_entropy_bits` | `straight_run_frac` | `parallel_lane_frac` | `E_grid_iso` | `M_CAL` / `M_HOLD` RMSE (m) |
|---|---|---|---|---|---|---|
| `obs` | 1156 | 2.6549 | 0.5087 | 0.0138 | **0.9174** | 0.000 / 0.000 |
| `B0` (`IC`) | 799 | 1.4751 | 0.7397 | 0.4293 | n/a (`diff = 0`) | 54.642 / 53.961 |
| `C1` ($10^{-6}$, D8/IC) | 760 | 1.5077 | 0.7184 | 0.3724 | 1.6628 | 57.951 / 55.599 |
| `C2` ($3\times 10^{-6}$, D8/IC) | 773 | 1.7961 | 0.6856 | 0.2768 | 2.0496 | 55.522 / 53.363 |
| `C3` ($10^{-5}$, D8/IC, sel B) | 1155 | 2.1747 | 0.7351 | 0.0545 | 3.1443 | 49.068 / 49.030 |
| `C4` ($3\times 10^{-5}$, D8/IC) | 1421 | 2.4221 | 0.7593 | 0.0584 | 3.6983 | 82.982 / 92.095 |
| `D1` ($10^{-6}$, D8/BC) | 764 | 1.5448 | 0.7134 | 0.3704 | 1.6628 | 57.950 / 55.599 |
| `D2` ($3\times 10^{-6}$, D8/BC) | 770 | 1.7831 | 0.6805 | 0.2727 | 2.0497 | 55.518 / 53.363 |
| `D3` ($10^{-5}$, D8/BC, sel D) | 1152 | 2.1698 | 0.7361 | 0.0547 | **3.1389** | 48.738 / 49.028 |
| `D4` ($3\times 10^{-5}$, D8/BC) | 1410 | 2.4108 | 0.7560 | 0.0574 | **3.6173** | 88.407 / 94.088 |

## 3. Candidates (trials 10–13; ≤ 4 solver calls)

| Index | ID | `K_r` | Paired ATT-108-D (single-factor) | Paired ATT-108-B |
|---|---|---|---|---|
| 10 | `E1_MFD_Kr_1e-06` | `1e-6` | 6 (`D1_BC_Kr_1e-06`) | 2 (`C1_Kr_1e-06`) |
| 11 | `E2_MFD_Kr_3e-06` | `3e-6` | 7 (`D2_BC_Kr_3e-06`) | 3 (`C2_Kr_3e-06`) |
| 12 | `E3_MFD_Kr_1e-05` | `1e-5` | 8 (`D3_BC_Kr_1e-05`) | 4 (`C3_Kr_1e-05`) |
| 13 | `E4_MFD_Kr_3e-05` | `3e-5` | 9 (`D4_BC_Kr_3e-05`) | 5 (`C4_Kr_3e-05`) |

Each candidate runs unmodified `E0_LOCKED` with `init_R_override = IC_BC`, `init_H_override = 0`, `routing_mode = 2`, `mfd_p = 2.0`, and every other field identical to ATT-108-C/D. `B0` is **not** re-run; it is recomputed and verified bit-for-bit against ATT-108-B/D trial 1 before `results/` may be created. All four ATT-108-B candidates (`C1..C4`) and all four ATT-108-D candidates (`D1..D4`) are likewise reproduced bit-exact from their pinned terminal `eta` files before `results/` may exist.

## 4. Preregistered primary hypothesis `H_MFD` and reporting

**`H_MFD` (primary, falsifiable, fixed before any run):** For $K_r \ge 10^{-5}$ (`E3` vs `D3` at $10^{-5}$ and `E4` vs `D4` at $3\times 10^{-5}$), switching from D8 (`routing_mode = 0`, ATT-108-D) to multi-pass implicit Holmgren MFD (`routing_mode = 2`, `mfd_p = 2.0`, ATT-108-F) reduces the 2–4-cell grid-orientation spectral energy ratio `E_grid_iso` of `(z − IC)` by at least **25%** relative to the paired same-$K_r$ ATT-108-D run:

$$E_{\text{grid,iso}}(E_k) \le 0.75 \cdot E_{\text{grid,iso}}(D_k) \quad \text{for both } K_r \in \{10^{-5}, 3\times 10^{-5}\}$$

- **Exact locked thresholds:** $E_{\text{grid,iso}}(E3) \le 2.354178$ (0.75 × `3.138904`) and $E_{\text{grid,iso}}(E4) \le 2.712959$ (0.75 × `3.617279`).
- **Verdict rules:**
  - `SUPPORTED`: both `E3` and `E4` are comparable AND $E_{\text{grid,iso}}(E_k) \le 0.75 \cdot E_{\text{grid,iso}}(D_k)$ for both $K_r \in \{10^{-5}, 3\times 10^{-5}\}$.
  - `FALSIFIED`: any comparable trial in `{E3, E4}` has $E_{\text{grid,iso}}(E_k) > 0.75 \cdot E_{\text{grid,iso}}(D_k)$.
  - `NOT_TESTABLE`: otherwise (no comparable failure, and at least one of `{E3, E4}` is non-comparable or has undefined `E_grid_iso`).
- **Explicit claim boundary:** `H_MFD = SUPPORTED` measures **only** short-wavelength grid-striping suppression — it is **NOT** a claim of improved terrain fit. Benchmark elevation RMSE, bias, main-channel F1, Dd ratio, main-channel residual, outlet residual, `dir_entropy_bits`, `straight_run_frac`, and `parallel_lane_frac` are reported honestly alongside `H_MFD` on `M_CAL`, `M_HOLD`, and `M_BASIN` (including whether MFD improves or degrades RMSE/F1/Dd).

**Selection:** ATT-108-F selection minimizes `M_CAL` RMSE (tie-break higher `M_CAL` F1) strictly among comparable `E1..E4` trials. `M_HOLD` is never used for selection. Prior recorded selections (trial 4 `C3` and trial 8 `D3`) stand untouched.

## 5. Outputs (written by `execute` under `results/`; nothing exists yet)

- **Per comparable trial (`E1..E4`, `attempt = ATT-108-F`):**
  - `cp108e_trialNN_<id>_terminal_eta.npz` (float64).
  - `cp108e_trialNN_<id>_terminal.png` (≤ 3.5 MiB): measured vs simulated panels with identical extent and colour scale (`obs` basin range), hillshade, basin/holdout outlines, band inner edge, outlet marker, and observed/simulated/overlap main channels. The legend is placed in a dedicated horizontal strip below both map panels so it never overlaps the SE basin outline. Footer reports `M_CAL`/`M_HOLD`/`M_BASIN` metrics, striping diagnostics (`E_grid_iso`, `dir_entropy_bits`, `straight_run_frac`, `parallel_lane_frac`), and same-$K_r$ paired deltas vs ATT-108-D.
- **Cumulative benchmark trend:** `cp108_elder_creek_benchmark_trend.csv` and `.png` (≤ 3.5 MiB).
  - CSV is seeded verbatim from frozen ATT-108-D CSV (`9615a2c5…`, rows 1–9), inserting the `routing` column right after `boundary` (`NONE` for trial 1 `B0`, `D8` for trials 2–9, `IMFD_P2` for appended trials 10–13 with `attempt = ATT-108-F` and `boundary = MEASURED_EDGE_BAND`).
  - PNG plots RMSE, F1, and Dd ratio across trials 1–13 with distinct color, marker, line style, and background shading for ATT-108-B (1–5), ATT-108-D (6–9), and ATT-108-F (10–13). Prior recorded selections (trials 4 and 8) are drawn as large open hollow rings (`ms=15, mfc="none", mew=1.8`) around the underlying points, and the shared legend sits cleanly above Panel 1 so it never overlaps `C1` CAL (`0.2295`) or any data point.
- **`cp108e_failures.csv`:** always created (header-only when 0 failures).
- **`cp108e_run_summary.json`:** metrics, diagnostics, striping metrics, timings, paired deltas vs ATT-108-D (primary single-factor), ATT-108-B, and `B0`, `H_MFD` verdict, and claim limits.

## 6. Guards, caps, and honest disclosures

- **Caps:** ≤ 4 solver calls (`SolverBudget`), 0 retries, 3600 s per-call and total wall cap (enforced by killing the spawned child, the sole process that ever loads the dylib), 50 MiB results storage cap, 3.5 MiB per-PNG cap.
- **Modes:** `readiness-check` (never loads any dylib, writes nothing) and `execute`. No `smoke-abi` mode (ABI re-parsed from `space_lem.cpp` `1239dfd5…`: `SimConfig` 90 fields / 728 B, `SimDiagnostics` 14 fields / 104 B, 13-arg `run_space_lem` signature verified).
- **`execute` refuses unless:** `results/` is absent; `--require-review-sha256` matches `V98E_CP108E_INDEPENDENT_READINESS_REVIEW.md` containing **exactly one** standalone line `VERDICT: CLEAR_V98E_CP108E_READY_FOR_LIMITED_RUN` and no other `VERDICT:` line; `--require-manifest-sha256` matches `cp108e_readiness_manifest.json` and all 4 package files; all 48 pinned files (7 base + 21 ATT-108-A/B with 13 `results/` files + 20 ATT-108-C/D with 12 `results/` files) are unchanged; SPEC/config/code/ABI parity and exact `B0`/`C1..C4`/`D1..D4` reproduction all pass before `results/` is created.
- **Honest disclosures:**
  1. **`IC_BC` perimeter `obs` band:** `IC_BC` blends measured `obs` elevations in the 8-cell (200 m) perimeter collar, ≥ 500 m outside `M_BASIN` (0 cells in any scoring mask; inherited unchanged from ATT-108-C/D).
  2. **`IC` low-pass relief over `M_HOLD`:** `IC` (Gaussian $\sigma = 400$ m of `obs`) carries large-scale measured relief over `M_HOLD` (inherited unchanged from ATT-108-A/B/C/D). Holdout metrics are stated only relative to `B0`, ATT-108-D, and ATT-108-B.
  3. **`CP78` `E0_LOCKED` `routing_mode = 2` `dt`-sensitivity caveat:** Prior `CP78 / ATT-078-A` verification (`990887bb…`) documented dynamic-DAG and operator-splitting `dt`-sensitivity in `E0_LOCKED` `routing_mode = 2`. ATT-108-F results hold strictly at fixed `dt = 500 yr` (`n_steps = 300`, `duration_yr = 150,000 yr`), matching ATT-108-B and ATT-108-D, with **no timestep-convergence claim**.
  4. **Claim limits:** Present-day morphology consistency only; `uniform_U = 1.5e-4 m/yr` is nominal forcing; zero formation-age, uplift-history, causal, or field-validation claims; CP107 ALT-2 freeze preserved (`80153de3…`); zero mechanisms added.

## 7. Author readiness verdict

All 14 readiness gates (G1–G14) pass offline with zero dylib loads, zero `__pycache__`, and `results/` absent. The final run is recorded in `cp108e_readiness_manifest.json`. The author verdict is **READY FOR INDEPENDENT REVIEW**; this verdict does not authorize execution.

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/run_v98e_cp108e_mfd_routing.py execute --require-review-sha256 <SHA256_OF_V98E_CP108E_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp108e_readiness_manifest.json>
```
