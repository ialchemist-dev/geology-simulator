# V100B CP110 / ATT-110-B: Target-Independent Synthetic Flat-Strata Formation Protocol (`PROTOCOL_FLAT_STRATA_V1`, `FIX-B`) — Frozen Preregistration and Readiness

**Status:** FROZEN PREREGISTRATION AND READINESS PACKAGE. **Zero real solver trials have been executed, and `libspace_lem_1239dfd52731.dylib` has never been loaded by this package.** Execution is labelled **`ATT-110-C`** (trials `1–8` of `PROTOCOL_FLAT_STRATA_V1`: `FS-P1`, `FS-P2`, `FS-P3`, `NC-1`, `NC-2`, `NC-3`, `NC-4`, `FS-DT`). The coordinator executes `run_v100b_cp110b_flat_strata.py execute` ONLY after an independent non-author readiness review (`V100B_CP110B_INDEPENDENT_READINESS_REVIEW.md`) issues `VERDICT: CLEAR_V100B_CP110B_READY_FOR_LIMITED_RUN`.

**Mandatory Banner on Every Output & PNG:**
`TARGET-INDEPENDENT SYNTHETIC FORWARD RUN FROM NEAR-FLAT LAYERED STRATA (PROTOCOL_FLAT_STRATA_V1) — NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION`

- **Package Directory:** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/`
- **Single Source of Truth:** `FROZEN_V100B_CP110B_SPEC.json` (`frozen_design` and `upstream_pin_groups` must equal `run_v100b_cp110b_flat_strata.py` `FROZEN` and `UPSTREAM_PIN_GROUPS` verbatim; `execute` refuses otherwise).
- **Approved Upstream Design Anchor (`ATT-110-A-R2`):**
  - `V100A_R2_CP110A_DESIGN_PROPOSAL.md` (`48,094 B`, SHA-256 `ffcb6f96b62bc6c9e80c911ea077c5c06bd03111c2e2feac0fcf66ababc774be`)
  - `FROZEN_V100A_R2_CP110A_DESIGN_SPEC.json` (`141,196 B`, SHA-256 `ed86fa53af8bc848b64fe65a43e4dfae9d0c633ad50e298da759e3cb0ffa316f`)
  - `V100A_R2_CP110A_INDEPENDENT_FEASIBILITY_REVIEW.md` (`26,678 B`, SHA-256 `d26ad68315fc4dc6c1ed403d73c7276af6e8a532ef9d9716b8ddcc301e4c687f`, `VERDICT: APPROVE_V100A_R2_CP110A_DESIGN_PROPOSAL`)
  - Immutable R1 HOLD archive preserved untouched (`V100A_CP110A_INDEPENDENT_FEASIBILITY_REVIEW.md`, SHA-256 `ab767657b895db67424cc06961b62b29b2eaed5e76565b86fa171c7f1c4d7de3`).

---

## 1. Scientific Rationale, Anti-Mixing Firewall (`F1..F5`) & `R2-ADV-01..04` Closure

`PROTOCOL_FLAT_STRATA_V1` tests whether unmodified `E0_LOCKED` (`libspace_lem_1239dfd52731.dylib`, SHA-256 `8196430a…`, built from `release_src/engine/space_lem.cpp`, SHA-256 `1239dfd5…`, `0` C++ edits) spontaneously forms physically falsifiable layered-sedimentary plateau / cuesta-bench / contact-knickzone landscapes from near-flat microrelief (`z0 = 0.0 m`) while passing four isolated negative controls (`NC-1..NC-4`), 3-seed ensemble invariance (`CV < 10%`), and paired `2×` timestep refinement invariance (`FS-DT`, `< 10%` macroscopic drift).

### Ironclad Anti-Mixing Firewall (`PROTOCOL_FLAT_STRATA_V1` vs `PROTOCOL_IC400_ELDER_CREEK`)

Elder Creek (`USGS 11475560`) is carved into steeply deformed Franciscan Complex Yager Terrane marine turbidites (`~150°` strike), **NOT** flat sedimentary strata. Five non-negotiable firewall clauses prevent cross-protocol contamination:

| Clause | Hard Structural Enforcement |
|---|---|
| **`F1` — Zero-DEM IC** | `init_R_override` must match the deterministic SHA-256-seeded `PCG64` pink-noise generator bit-for-bit (`assert_firewall_zero_dem_ic`) and `init_H_override == 0.0` everywhere. Loading `obsH_25m` into any solver call or scoring routine is forbidden (AST-verified `0` `np.load` calls in runner). |
| **`F2` — Zero Pointwise RMSE / F1** | Pointwise elevation RMSE and pixel-matched channel F1 against Elder Creek are physically meaningless on stochastic flat ICs and structurally forbidden (`0` `rmse_*`, `f1_*`, or `rmF1_*` columns/keys). |
| **`F3` — Separate Immutable Ledgers** | Writes exclusively to the dedicated **70-column `cp110_flat_strata_benchmark_trend.csv`** inside `results/`. NEVER loads, compares, or appends to `cp108_elder_creek_benchmark_trend.csv` (all `41` Elder Creek trials untouched, SHA-256 `c8d3ae58…`). |
| **`F4` — Mandatory Protocol Banner** | The exact protocol banner above is stamped on every JSON summary, Markdown document, and PNG figure header. |
| **`F5` — One-Way Real-Terrain Context** | Elder Creek's `M_BASIN` hypsometric curve (`HI = 0.493`) may appear ONLY as a faint labeled one-way context overlay on Panel 6a and **NEVER** enters any `G1..G7` threshold, denominator, or decision rule. |

### Exact Closure of All Four Non-Blocking R2 Advisories (`R2-ADV-01..R2-ADV-04`)

| Advisory ID | Implementation in `ATT-110-B` |
|---|---|
| **`R2-ADV-01`** | `compute_flute_4_8_excess` strictly aggregates each of the `12` equal log-`k` bins over off-axis `lambda in [200, 1000] m` using **`bx = mean(ln k)` and `by = ln(mean(P_2D))`** (NOT `mean(ln P_2D)`, avoiding `~1.78×` Euler-gamma Jensen inflation). Unit-tested against synthetic `k^-4` (`1.0443`), synthetic `2.5×` fluted (`5.8709 > 5.0`), and an adversarial `75 m`-cliff mesa (`0.423 << 2.00`). |
| **`R2-ADV-02`** | `extract_trunks_and_contact_ksn` aggregates medians across up to `K = 5` qualifying trunks (`A >= 0.25 km²`) and logs BOTH primary `G4` caprock-lip `[0..+150 m] ∩ M_HARD` vs off-apron soft `[-450..-150 m] ∩ M_SOFT` AND companion pure-unit off-lip **`[+100..+350 m] ∩ M_HARD`** `R_ksn_offlip_companion` in `cp110b_run_summary.json` and suite summary PNG. |
| **`R2-ADV-03`** | Logs BOTH primary `G3_nc1` 6-strip E–W `x`-band slope null AND companion **ridge-trimmed `NC-1` slope (`slope_xband_NC1_ridge_trimmed_companion`)** + **`NC-3` uniform-`U` slope ratio (`R_slope_xband_NC3_uniform_U_companion_R2_ADV_03`)**, plus canyon-wall (`A >= 0.01 km²`), `4nb`, and `p90` companions; explicitly distinguishes geometric exposure polarity (`Delta_hf_rc`) from dynamic differential-erosion polarity (`HI(FS-P1) - HI(NC-1) >= +0.05` and `NC-4` trunk `k_sn` clauses) in `G6`. |
| **`R2-ADV-04`** | Zero stale typos or mismatches between `V100B_CP110B_DESIGN.md` and `FROZEN_V100B_CP110B_SPEC.json`, verified by automated parity test `test_design_md_parity_with_frozen_spec` in `test_v100b_cp110b_readiness.py`. |

---

## 2. Unmodified `E0_LOCKED` C++ Equations, Exact `FIX-B` Regime & Pink-Noise IC

### 2.1 Direct C++17 Verification (`space_lem.cpp` `1239dfd5…`, `53/53` Line Checks) & ABI Parity

- **ABI Parity (`abi_check`):** `SimConfig` (`90` fields, LP64 `728 B`), `SimDiagnostics` (`14` fields, LP64 `104 B`), and 13-parameter `run_space_lem` C signature match `space_lem.cpp` identically.
- **Coordinate Convention (`ADV-01`):** `idx = j * nx + i` (`L453`), `x = (i + 0.5) * dx` along columns `i` (`L460`, West `0` -> East `199`), `y = (j + 0.5) * dy` along rows `j` (`L444`, South `0` -> North `199`). In NumPy `(ny, nx) = (200, 200)`, Cartesian down-tilt West `(-1, 0)` maps identically to NumPy `(drow = 0, dcol = -1)`.
- **`mech_id = 6` Bit-Exact Mean-Preserving Linear Tilt (`L444–L520, L747–L749`):** With `range_convex_shoulder = 0`, `x0_m = -2500.0`, `range_width_m = 10000.0`, `dip_deg = 80.0`, `range_east_w = 80.0`, `W_tot = 350.0 m`, `duration_yr = 750000.0 yr`, `bc_mode = 0`, `outlet_mask = 15`:
  - `range_asym = 0.60` (`FS-P1..P3, NC-1, NC-4, FS-DT`): interior `mean(w_cum) = 350.000000000000 m`, `w_min(W) = 246.575000 m` (`U_W = 0.328767 mm/yr`), `w_max(E) = 453.425000 m` (`U_E = 0.604567 mm/yr`), `U_mean = 0.466667 mm/yr`, gradient `42.0 m/km` (`5.6e-5 m/yr/km`), terminal bedding tilt `2.40500926 deg`, constant `dw/cell = 1.05 m` (`max_dev < 1e-13 m`), perimeter ring `max|w_ring| = 0.0 m`.
  - `range_asym = 0.00` (`NC-3`): exact uniform interior `mean(w_cum) = 350.000000000000 m`, **`|mean_tilted - mean_uniform| = 0.000e+00 m <= 1e-12 m`**.
- **`lith_mode = 1` Lagrangian Advection & `cliff_diff_enable = 1` (`L665–L737, L1788–L1886, L2211–L2228`):**
  - `zeta = R - w_prev` (`L718`, with `z0 = 0.0 m`, `lith_trans_w = 10.0 m`, `lith_log_blend = 1`, `K_r = K_s = 1.2e-5`, `lith_K_ratio = 0.20` -> `K_hard = 2.4e-6`).
  - `HARD_OVER_SOFT` (`+30.0, 340.0`, span `[-140, +200] m`): `m1(0) = 0.9999999999993`, `m1(-140) = 0.500000000000`, `m1(-350) = 0.0`.
  - `SOFT_OVER_HARD` (`-570.0, 860.0`, span `[-1000, -140] m`): exact mirror at `-140.0 m` (`m1(0) = 6.91e-13`, `m1(-140) = 0.500000000000`, `m1(-500) = 1.0`).
  - `cliff_diff_enable = 1` (`S_cliff = 1.55, cliff_D_gamma = 0.25, S_crit = 1.25 < 1e4`): `chi_cliff = clamp(hard_frac * exp(-H/H_star), 0, 1)`, `cell_Sc = 1.25 + 0.30 * chi_cliff`, `cell_D0 = 0.020 * (1 - 0.75 * chi_cliff)`, face averages `D_ab, Sc_ab` (`L1788–1789, L1818–1819`). On `NC-1` (`lith_mode = 0`), `L665` and `L696` fill `ws.hard_frac = 0.0`, guaranteeing `chi_cliff == 0.0`, `cell_Sc == 1.25`, and `cell_D0 == 0.020` identically everywhere!
  - Perron spacing `2*pi*sqrt(D/K)`: `256.51 m` (`10.26 cells`) in soft rock and `286.79 m` (`11.47 cells`) on bare hard caprock — both strictly `> 8 cells`. Contact-crossing step: `dEr_step <= 2.10 m = 0.21 * lith_trans_w` (`omega = 350, dt = 500 yr`).
- **Dynamic PCG Cap, Conservation & Output Export (`L1890, L1999, L2177–L2311`):** `max_newton = 12`, `max_cg = 80` -> exact dynamic PCG cap `960 * n_steps` (`1,440,000` for `n_steps = 1500` [warn `720,000`]; `2,880,000` for `n_steps = 3000` [warn `1,440,000`]); exact solid+pore closure (`phi = 0.3`); direct export of `(out_eta, out_R, out_H)` (`L2305–L2307`).

### 2.2 Frozen Deterministic 2D Pink-Noise Microrelief ICs (`init_R_override`, Zero DEM Input)

Generated on the fly (`0` local `.npz`) using `PCG64` seeded with `uint32(SHA256(tag)[:8])`, `1,220` isotropic 2D FFT modes over `lambda in [250, 1500] m` (`amplitude ~ 1/k`), smooth `100 m` (`4`-cell) cosine taper into exact `R_ring = 0.0 m, H_ring = 0.0 m`, taper-weighted interior zero-mean (`|mean| < 1e-14 m`), and exact interior `std = 0.750000000000 m`:

| Seed ID | Cryptographic Tag | `uint32` Hex (`Dec`) | Modes | `min / max` (`m`) | Initial Relief (`m`) | Median Grad | `iso_band` (`[0.85, 1.15]`) |
|---|---|---|---:|---:|---:|---:|---:|
| `s_1` | `PROTOCOL_FLAT_STRATA_V1\|SEED_1` | `0x2243e60b` (`574875147`) | `1220` | `-2.8197 / 2.7515` | `5.5712` | `0.00797` | `1.0503` |
| `s_2` | `PROTOCOL_FLAT_STRATA_V1\|SEED_2` | `0x3fa1c6b1` (`1067566769`) | `1220` | `-2.8384 / 2.7138` | `5.5522` | `0.00846` | `0.9764` |
| `s_3` | `PROTOCOL_FLAT_STRATA_V1\|SEED_3` | `0x3d32cbe3` (`1026739171`) | `1220` | `-2.7526 / 2.5010` | `5.2536` | `0.00797` | `0.9659` |

---

## 3. Exact 8-Arm Controlled Matrix (`ATT-110-C`, Trials `1–8`; `<= 8` Calls, `0` Retries)

Shared `FIX-B` baseline (`200 × 200`, `dx = dy = 25.0 m`, `T = 750,000 yr`, `z0 = 0.0 m`, `outlet_mask = 15`, `bc_mode = 0`, `routing_mode = 2`, `mfd_p = 2.0`, `K_r = K_s = 1.2e-5`, `m_exp = 0.5`, `V_settle = 1.0`, `H_star = 0.5`, `phi = 0.3`, `F_f = 0.2`, `A_crit = 0.0`, `omega_crit = 0.0`, `space_gs_iters = 6`, `D_hill = 0.02`, `S_crit = 1.25`, `alpha_crit = 0.92`, `diff_2d_iso = 1`, `lith_trans_w = 10.0`, `lith_log_blend = 1`, `cliff_diff_enable = 1`, `S_cliff = 1.55`, `cliff_D_gamma = 0.25`, `x0_m = -2500.0`, `range_width_m = 10000.0`, `dip_deg = 80.0`, `range_east_w = 80.0`, `range_convex_shoulder = 0`). All `8 × 90 = 720` fields match `FROZEN_V100A_R2_CP110A_DESIGN_SPEC.json` verbatim:

| # | Arm ID | `arm_role` | Seed | `n_steps` (`dt`) | `mech_id`, `W_tot`, `range_asym` | `lith_mode`, `lith_order`, `K_ratio`, `(z_mid, thick)` | Exact `diff_keys_vs_FS_P1` | Dynamic PCG Cap |
|---:|---|---|---|---:|---|---|---|---|
| **1** | `FS-P1` | `PRIMARY_STRATA` | `s_1` | `1500` (`500 yr`) | `6`, `350.0`, `0.60` | `1`, `HARD_OVER_SOFT`, `0.20`, `(+30.0, 340.0)` | `[]` | `1,440,000` |
| **2** | `FS-P2` | `SEED_REPLICATE` | `s_2` | `1500` (`500 yr`) | `6`, `350.0`, `0.60` | `1`, `HARD_OVER_SOFT`, `0.20`, `(+30.0, 340.0)` | `[]` | `1,440,000` |
| **3** | `FS-P3` | `SEED_REPLICATE` | `s_3` | `1500` (`500 yr`) | `6`, `350.0`, `0.60` | `1`, `HARD_OVER_SOFT`, `0.20`, `(+30.0, 340.0)` | `[]` | `1,440,000` |
| **4** | `NC-1` | `NC1_UNIFORM_NULL` | `s_1` | `1500` (`500 yr`) | `6`, `350.0`, `0.60` | `0`, `UNIFORM`, `1.00`, `(+30.0, 340.0)` *(hard_frac=0 -> cliff_diff inactive)* | `["lith_K_ratio", "lith_mode"]` | `1,440,000` |
| **5** | `NC-2` | `NC2_ZERO_UPLIFT` | `s_1` | `1500` (`500 yr`) | `0`, `0.0`, `0.00` | `1`, `HARD_OVER_SOFT`, `0.20`, `(+30.0, 340.0)` | `["W_tot", "mech_id", "range_asym"]` | `1,440,000` |
| **6** | `NC-3` | `NC3_NO_TILT` | `s_1` | `1500` (`500 yr`) | `6`, `350.0`, `0.00` | `1`, `HARD_OVER_SOFT`, `0.20`, `(+30.0, 340.0)` | `["range_asym"]` | `1,440,000` |
| **7** | `NC-4` | `NC4_INVERTED_STRATA` | `s_1` | `1500` (`500 yr`) | `6`, `350.0`, `0.60` | `1`, `SOFT_OVER_HARD`, `0.20`, `(-570.0, 860.0)` | `["lith_thick", "lith_z_mid"]` | `1,440,000` |
| **8** | `FS-DT` | `DT_SENSITIVITY` | `s_1` | `3000` (`250 yr`) | `6`, `350.0`, `0.60` | `1`, `HARD_OVER_SOFT`, `0.20`, `(+30.0, 340.0)` | `["n_steps"]` | `2,880,000` |

---

## 4. Preregistered Gates `G1..G7` (`13` Subgates) & 100% MECE 5-Branch Decision Tree

All masks operate on the `198 × 198` interior (`39,204` cells, `24.5025 km²`). On stratified arms, `M_HARD := (hard_frac >= 0.70)`, `M_SOFT := (hard_frac <= 0.30)`, `M_HARD_INC := M_HARD & (zeta <= -20.0)`, `M_SOFT_ADJ := M_SOFT & (zeta >= -280.0)`. On uniform `NC-1`, `eta_c_virt_NC1 = quantile(eta_NC1[int], 1 - hard_exposed_frac(FS-P1))` with `m_virt = 0.5*(1 + tanh((eta - eta_c_virt_NC1)/10.0))` defines strictly monotonic `M_UPPER_VIRT` / `M_LOWER_VIRT`. The 6-strip E–W `x`-band partition divides `198` interior columns into `6 × 33` cols (`825 m`/strip, `< ±7%` within-strip `U` spread).

| Gate | Primary Pass Criterion | Negative-Control Falsification Criterion |
|---|---|---|
| **`G1`** *(HARD, all `8/8`)* | `rc == 0`, `diag.ok == 1`, `100%` finite, `max\|eta - (R+H)\| <= 1e-10`, `max\|eta_ring - 0\| == 0.0 m`, `rel_closure_err <= 1e-11`, `pcg_substeps < 960 * n_steps` (`50%` warn), `4nb > S_c_face <= 39` cells (`<= 0.10%`), `max_H_final < 25.0 m`. | Identical hard numerical validity on all `NC-1..NC-4` and `FS-DT`. |
| **`G2`** | **`G2_primary` (`FS-P1..P3`):** `relief_max_min >= 200.0 m`, `hard_exposed_frac in [0.15, 0.85]`, `soft_exposed_frac in [0.15, 0.85]`. | **`G2_nc2` (`NC-2`):** `relief_max_min(T) < relief_max_min(0)` AND `relief_max_min(T) <= 5.0 m` AND `mean_rock_eroded_m <= 1.0 m`. |
| **`G3`** | **`G3_primary` (`FS-P1..P3`):** `R_slope_xband >= 1.25`. | **`G3_nc1` (`NC-1`):** `R_slope_xband_NC1 <= 1.10` AND `R_slope_xband(FS-P1) - R_slope_xband(NC-1) >= +0.20` *(ridge-trimmed `NC-1` & uniform-`U` `NC-3` logged as `R2-ADV-03` companions)*. |
| **`G4`** | **`G4_primary` (`FS-P1..P3`):** `>= 1` qualifying trunk (`A >= 0.25 km²`, top `K = 5`), off-apron **`R_ksn_contact >= 1.50`** (`[0..+150 m] ∩ M_HARD` vs `[-450..-150 m] ∩ M_SOFT`), AND median **`\|Delta x_knick\| <= 150.0 m`** *(off-lip `[+100..+350 m]` logged per `R2-ADV-02`)*. | **`G4_nc1` (`NC-1`, monotonic `eta_c_virt_NC1`):** `>= 1` crossing AND **`R_ksn_contact_NC1 in [0.85, 1.15]`**. |
| **`G5`** | **`G5_primary` (`FS-P1..P3`):** `mu_tilt >= +0.20` AND `f_exit_W >= 0.35`. | **`G5_nc3` (`NC-3`):** `\|mu_tilt_NC3\| <= 0.10` AND `f_exit_W_NC3 in [0.18, 0.32]`. |
| **`G6`** | **`G6_primary` (`FS-P1`):** geometric `Delta_hf_rc(FS-P1) >= +0.25` AND dynamic `HI(FS-P1) - HI(NC-1) >= +0.05` *(`HI(NC-4)` logged descriptively)*. | **`G6_nc4` (`NC-4`, zero dead zone):** `Delta_hf_rc(NC-4) <= -0.25` AND (if `n_crossings >= 1`: `R_ksn_up_dn <= 0.80`; else (`== 0`): `hard_frac_ch(NC-4) - hard_frac_ch(FS-P1) >= +0.30` AND `ksn_lower(NC-4)/ksn_soft(FS-P1) >= 1.50`). |
| **`G7`** | **`G7_primary` (`FS-P1..P3` & `FS-DT`):** `E_grid_iso <= 1.50`, `flute_4_8_excess <= 2.00`, `Dd in [0.8, 3.5] km/km²`, `hack_h in [0.45, 0.65]`; 3-seed sample `CV < 0.10` on `{relief_max_min_m, Dd_km_per_km2, hypsometric_integral, hard_soft_slope_ratio_xband, ksn_contact_step_ratio}`; `FS-DT` rel drift `< 0.10` on all `5` + `trunk_flow_cos_downtilt`. | **`G7_nc` (`NC-1, NC-3, NC-4`):** `E_grid_iso <= 1.50` AND `flute_4_8_excess <= 2.00` *(`NC-2` hygiene is `null`/N/A)*. |

### Exhaustive 100% MECE 5-Branch Verdict Router (`2^13 = 8,192` States -> `{4096, 4032, 62, 1, 1}`, `0` Gaps, `0` Overlaps)

Let `A = G1`, `B = (G2_nc2 & G3_nc1 & G4_nc1 & G5_nc3 & G6_nc4 & G7_nc)`, `C = (G2_primary & G3_primary & G4_primary & G5_primary & G6_primary)`, `D = G7_primary`:

| Exact MECE Branch ID (`FROZEN_V100A_R2` Verbatim) | Condition | Scientific Verdict | Bounded Next Action |
|---|---|---|---|
| **`ABORT_NUMERICAL_INVALIDITY`** | `not A` | `ABORTED_INVALID` | Hard-abort scientific claims; audit stiffness/BC/mass or `S_c_face` exceedance offline. |
| **`FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION`** | `A and (not B)` | `FALSIFIED` | Reject primary claims; isolate leaking artifact in `NC-1..NC-4` or NC hygiene. |
| **`FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL`** | `A and B and (not C)` | `FALSIFIED` | Bounded single-axis offline pivot on unmodified `E0_LOCKED` (or conditional `PERM_4` only if `n=1` ceiling blocks `G3/G4`). |
| **`FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY`** | `A and B and C and (not D)` | `FALSIFIED` | Targeted single-axis offline fix (`D_hill=0.030`, 5-seed/`250×250`, or `dt=250/125 yr` / conditional `PERM_4`). |
| **`SUPPORTED_FLAT_STRATA_V1`** | `A and B and C and D` | `SUPPORTED` | Certify `PROTOCOL_FLAT_STRATA_V1` on unmodified `E0_LOCKED`; optionally run Phase-2 offline ablations or request Owner `PERM_1..3` for `#2 U3a` Upper Twin Creek OH (`USGS 03237280`). |

---

## 5. Outputs (Written Under `results/` by `execute`; Strictly Absent During Readiness)

- **Per comparable arm (`1..8`):**
  - `cp110b_arm0N_<id>_terminal_eta_H.npz` (`float64` arrays: `eta`, `R`, `H`, `zeta`, `w_cum`).
  - `cp110b_arm0N_<id>_plate.png` (`<= 3.5 MiB`): dedicated **6-panel stratigraphic diagnostic plate** ((1) Shaded relief `eta` + channels `A >= 0.25 km²` + `A–A'`; (2) Lagrangian outcrop map `M_HARD`/`M_SOFT`/transition + alluvium `H >= 1.5 m`; (3) E–W cross-section `A–A'` with tilted contact `z_c = -140 + w_cum`, `R`, `H`; (4) Trunk longitudinal profiles + contact markers & `k_sn` step; (5) Lithology-stratified slope–area; (6a/6b) Hypsometric curve with one-way Elder Creek context + `x`-band hard-vs-soft slope PDF) + banner + 3-line monospace `G1..G7` footer.
- **Dedicated 70-column CSV ledger (`cp110_flat_strata_benchmark_trend.csv`, `0` `rmse_*`/`f1_*` cols):**
  `trial_index, attempt, protocol_id, arm_id, arm_role, seed_id, grid_nx, grid_ny, dx_m, duration_yr, dt_yr, n_steps, routing_mode, mfd_p, lith_mode, lith_order, K_base, lith_K_ratio, lith_thick_m, lith_z_mid_m, lith_dip_deg, lith_log_blend, cliff_diff_enable, D_hill_m2_yr, S_crit, omega_crit, A_crit_m2, mech_id, U_mean_m_yr, U_tilt_grad_m_yr_per_km, micro_rms_m, rc, diag_ok, finite_ok, rel_closure_err, pcg_substeps, pcg_cap, pcg_frac, max_H_final_m, n_4nb_gt_Sc_eff, n_4nb_gt_1p25, call_wall_s, relief_max_min_m, relief_p95_p05_m, hypsometric_integral, hard_exposed_frac, soft_exposed_frac, contact_breached_flag, slope_med_hard_xband, slope_med_soft_xband, hard_soft_slope_ratio_xband, slope_p90_all, slope_p99_all, ksn_hard_lip_med, ksn_soft_bg_med, ksn_contact_step_ratio, knickzone_contact_offset_m, Dd_km_per_km2, valley_spacing_2edt_m, hack_h, hack_r2, theta_all, trunk_flow_cos_downtilt, trunk_flow_resultant_R, E_grid_iso, flute_4_8_excess, psd_beta_2d_200_1000, hard_valid_pass, protocol_gates_pass, gate_verdict`.
- **`cp110_flat_strata_suite_summary.png` (`<= 3.5 MiB`):** 8-arm suite comparison across relief, `hard/soft` fraction, `R_slope_xband`, `R_ksn_contact` + off-lip companion, `f_exit_W`/`mu_tilt`, `HI`/`Delta_hf_rc`, `flute_4_8_excess`, and `E_grid_iso` (NO Elder Creek RMSE axis!).
- **`cp110b_failures.csv`** (header-only when `0` failures) and **`cp110b_run_summary.json`** (complete audit telemetry including `R2-ADV-01..03` companions, 3-seed CV, `FS-DT` drift, Lie-Trotter/dEr diagnostics, and `G1..G7` + MECE evaluation).

---

## 6. Caps, `221` Upstream Pins, Fail-Closed Guards & Author Readiness Verdict

- **Hard Caps:** `<= 8` solver calls (`SolverBudget(8)`), `0` retries, `3600 s` per-call and total wall cap, **`50 MiB` (`52,428,800 B`)** total `results/` cap, and **`3.5 MiB` (`3,670,016 B`)** per-PNG cap.
- **`221` Unique Upstream Pinned Files (`16` Groups, `78,192,332 B`):** `218` files pinned in `FROZEN_V100A_R2_CP110A_DESIGN_SPEC.json` (`7` base + `186` `ATT-108-A..ATT-109-E` + `19` `ATT-109-F/G` + `3` `research/01..03` + `3` immutable R1) + `3` approved R2 files (`ffcb6f96…`, `ed86fa53…`, `d26ad683…`) = **`221` unique upstream files**, all verified byte-for-byte (`0` symlinks, `0` denylist hits, exact predecessor directory counts).
- **Fail-Closed `execute` Guards:** Refuses unless `results/` is absent; `--require-review-sha256` matches `V100B_CP110B_INDEPENDENT_READINESS_REVIEW.md` containing **exactly one** standalone `VERDICT: CLEAR_V100B_CP110B_READY_FOR_LIMITED_RUN` and zero other `VERDICT:` lines (rejecting `VERDICT: HOLD_V100B_CP110B_READINESS` and all `15` prior verdict tokens `V98..V100A_R2`); `--require-manifest-sha256` matches `cp110b_readiness_manifest.json` and all `4` package files; all `221/221` upstream pins, `R2` parity, ABI, `53/53` C++ equations, and Firewall `F1..F5` AST checks pass; `ctypes.CDLL` exists at a single call site strictly inside `_solver_child_main`.
- **Author Readiness Verdict:** All `12/12` offline readiness gates (`G1..G12`) and all offline unit tests (`ctypes` hard-blocked, `0` `.dylib` loads, `0` local `.npz`, `0` `__pycache__`, `results/` absent, `0` privacy hits) pass cleanly. Recorded in `cp110b_readiness_manifest.json`. Author verdict: **READY FOR INDEPENDENT REVIEW** (does not authorize execution).

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/run_v100b_cp110b_flat_strata.py execute --require-review-sha256 <SHA256_OF_V100B_CP110B_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp110b_readiness_manifest.json>
```
