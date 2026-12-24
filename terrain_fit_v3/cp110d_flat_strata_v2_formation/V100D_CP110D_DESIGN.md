# V100D CP110 / ATT-110-D Preregistration & Readiness Design (`PROTOCOL_FLAT_STRATA_V2`, `FIX-C` / `M7`)

**Mandatory Protocol Banner (`F4`):**
`TARGET-INDEPENDENT SYNTHETIC FORWARD RUN FROM NEAR-FLAT LAYERED STRATA (PROTOCOL_FLAT_STRATA_V2) — NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION`

---

## 1. Scientific Scope, Continuity from Certified `ATT-110-C` & Zero Moving Goalposts

- **Checkpoint / Preregistration / Execution Label:** `CP110` / **`ATT-110-D`** -> **`ATT-110-E`** (`PROTOCOL_FLAT_STRATA_V2`, regime **`FIX_C_M7_UNSHIELDED_V2`**, hypothesis `H_FLAT_STRATA_FORMATION_V2`).
- **Unmodified Engine Lock (`E0_LOCKED`):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib` (`120,872 B`, SHA-256 `8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`) compiled from `inverse-pilot/terrain-fit-overnight/phase3_local_detail/release_src/engine/space_lem.cpp` (`101,718 B`, SHA-256 `1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`). **Zero C++ edits, zero rebuilds, zero `.dylib` loads in readiness.**
- **Certified `ATT-110-C` Baseline (`FIX-B`, Trials `1–8`):** Independently certified (`inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/V100B_CP110C_OUTCOME_INDEPENDENT_AUDIT.md`, SHA-256 `a178ef619f59e13e...`, `VERDICT: CERTIFIED_V100B_CP110C_OUTCOME`) as an honest, numerically valid (`8/8` `G1`, `0.633 m` `FS-DT` RMS, `0` bugs) **`FALSIFIED` (`FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION`, `9/13` PASS, `4/13` FAIL)** outcome that pinpointed 3 physical bottlenecks: (i) late West emergence (`t_emerge/T = 56.8%`, `0.00%` `[1,4]^2 km` core breach -> `G3_primary` `1.208–1.228`, `G6_primary` `Delta_hf_rc = +0.168`), (ii) soft-gorge colluvial alluvial choking (`med_H = 2.0–3.2 m`, `98–99.8%` shielding -> `G4_primary` `R_ksn = 0.90–1.08`), and (iii) `NC-3` lone 1-cell `45 deg` diagonal corner canyon on an unbreached `HI = 0.831` mesa (`E_grid_iso = 1.50178 > 1.50`).
- **Calibrated Offline Physics Pivot (`FIX-C` / `M7`):** Derived via clean-room quasi-2D exact `space_lem.cpp` mirror (`inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_design/CP110D_FIXC_PHYSICS_MEMO.md`, SHA-256 `b4aad0510d8c0515...`). Changes **exactly 7 physical `SimConfig` knobs** while preserving `81–82` of `90` `SimConfig` fields, all `3` cryptographic pink-noise ICs, and **ALL `13/13` `G1..G7` preregistered subgate thresholds (`V1` == `V2` byte-for-byte — ZERO moving goalposts!)**.

---

## 2. Exact 7-Knob `FIX-C` (`M7`) Parameter Diff vs `ATT-110-B` (`FIX-B`)

All other `81–82` `SimConfig` fields (`200×200`, `dx = dy = 25.0 m`, `dt = 500.0 yr` [`FS-DT: 250.0 yr`], `K_r = 1.2e-5`, `S_crit = 1.25`, `alpha_crit = 0.92`, `S_cliff = 1.55`, `cliff_diff_enable = 1`, `cliff_D_gamma = 0.25`, `H_star = 0.5`, `phi = 0.3`, `F_f = 0.2`, `routing_mode = 2`, `mfd_p = 2.0`, `space_gs_iters = 6`, `omega_crit = 0.0`, `A_crit = 0.0`, `range_asym = 0.60` [tilted] / `0.00` [`NC-3`], `lith_trans_w = 10.0`, `lith_log_blend = 1`, `outlet_mask = 15`, `bc_mode = 0`, and all 3 `PCG64` pink-noise ICs) are **100% UNCHANGED**.

| Knob | `SimConfig` Field(s) | `ATT-110-B` (`FIX-B`) | `ATT-110-D/E` (`FIX-C` / `M7`) | Physical Role |
|---|---|---|---|---|
| `1` | `duration_yr`, `n_steps` | 750,000.0 yr / 1500 (FS-DT: 3000) | **1,000,000.0 yr / 2000 (FS-DT: 4000; pcg_cap=1,920,000/3,840,000)** | +33% run time drives canyons deep into [1,4]^2 km interior core at exact dt=500/250 yr. |
| `2` | `W_tot` | 350.0 m (NC-2: 0.0) | **400.0 m (NC-2: 0.0; w_W=281.8 m, w_E=518.2 m, tilt=2.748 deg)** | Deeper relief (~500 m) with exact mean_tilted == mean_NC3 == 400.000000000000 m. |
| `3` | `lith_z_mid`, `lith_thick` | +30.0 / 340.0 (NC-4: -570.0 / 860.0; h_cap=140 m) | **+50.0 / 300.0 (NC-4: -550.0 / 900.0; h_cap=100 m, zeta_c=-100 m)** | Cuts West emergence t_emerge/T from 56.8% to 35.5% and NC-3 from 40.0% to 25.0%. |
| `4` | `K_s` | 1.2e-5 (1.0 x K_base) | **3.6e-5 (3.0 x K_base, all 8 arms)** | Clears soft-gorge alluvial choking (H_post_fluv ~ 0.04-0.06 m, 88-93% unshielded). |
| `5` | `V_settle` | 1.0 m/yr | **0.5 m/yr (all 8 arms)** | Halves fluvial trapping (f_t<=0.333, K_net>0 everywhere), cuts transport share to 11.8% and FS-DT/CV noise. |
| `6` | `lith_K_ratio` | 0.20 (K_hard=2.4e-6; NC-1: 1.0) | **0.15 (K_hard=1.8e-6, K_s/K_hard=20.0; NC-1: 1.0)** | Lifts G4 R_ksn to 1.65-1.78 and NC-4 zR to 1.62 while preserving ~50% caprock mesas. |
| `7` | `D_hill` | 0.020 m^2/yr (D_hard=0.0050) | **0.032 m^2/yr (cliff_D_gamma=0.25 unchanged -> D_hard=0.0080, all 8 arms)** | 1.60x higher D_hard broadens NC-3 45-deg V-notch while keeping 4.0x D_soft/D_hard -> G3 R_slope ~ 1.36. |

---

## 3. Frozen 8-Arm Controlled Matrix (`ATT-110-E`, Cumulative Trials `9–16`)

- **Caps (`0` retries):** `max_solver_calls = 8`, `retries = 0`, `per_call_wall_s = 3600 s`, `total_wall_s = 3600 s`, `results_storage_bytes = 52,428,800 B` (`50 MiB`), `png_bytes_each = 3,670,016 B` (`3.5 MiB`).
- **Dynamic PCG Cap (`960 * n_steps`):** `1,920,000` (`n_steps = 2000`, warn `>= 960,000`) and `3,840,000` (`FS-DT`, `n_steps = 4000`, warn `>= 1,920,000`).

| Arm (`T#`) | `arm_id` | `arm_role` | Seed | `lith_order` | `mech` / `W_tot` / `asym` | `lith` / `z_mid` / `thick` / `r_K` | `dt` / `n_steps` / `pcg_cap` | `diff_keys_vs_FS_P1` |
|---|---|---|---|---|---|---|---|---|
| `1` (`T09`) | **`FS-P1`** | `PRIMARY_STRATA` | `s_1` | `HARD_OVER_SOFT` | `6` / `400` / `0.60` | `1` / `+50` / `300` / `0.15` | `500` / `2000` / `1,920,000` | *(baseline)* |
| `2` (`T10`) | **`FS-P2`** | `SEED_REPLICATE` | `s_2` | `HARD_OVER_SOFT` | `6` / `400` / `0.60` | `1` / `+50` / `300` / `0.15` | `500` / `2000` / `1,920,000` | *(baseline)* |
| `3` (`T11`) | **`FS-P3`** | `SEED_REPLICATE` | `s_3` | `HARD_OVER_SOFT` | `6` / `400` / `0.60` | `1` / `+50` / `300` / `0.15` | `500` / `2000` / `1,920,000` | *(baseline)* |
| `4` (`T12`) | **`NC-1`** | `NC1_UNIFORM_NULL` | `s_1` | `UNIFORM` | `6` / `400` / `0.60` | `0` / `+50` / `300` / `1.00` | `500` / `2000` / `1,920,000` | `lith_K_ratio`, `lith_mode` |
| `5` (`T13`) | **`NC-2`** | `NC2_ZERO_UPLIFT` | `s_1` | `HARD_OVER_SOFT` | `0` / `0` / `0.00` | `1` / `+50` / `300` / `0.15` | `500` / `2000` / `1,920,000` | `W_tot`, `mech_id`, `range_asym` |
| `6` (`T14`) | **`NC-3`** | `NC3_NO_TILT` | `s_1` | `HARD_OVER_SOFT` | `6` / `400` / `0.00` | `1` / `+50` / `300` / `0.15` | `500` / `2000` / `1,920,000` | `range_asym` |
| `7` (`T15`) | **`NC-4`** | `NC4_INVERTED_STRATA` | `s_1` | `SOFT_OVER_HARD` | `6` / `400` / `0.60` | `1` / `-550` / `900` / `0.15` | `500` / `2000` / `1,920,000` | `lith_thick`, `lith_z_mid` |
| `8` (`T16`) | **`FS-DT`** | `DT_SENSITIVITY` | `s_1` | `HARD_OVER_SOFT` | `6` / `400` / `0.60` | `1` / `+50` / `300` / `0.15` | `250` / `4000` / `3,840,000` | `n_steps` |

*(On `NC-1`, `lith_mode = 0` forces `ws.hard_frac = 0.0` at `space_lem.cpp` `L665`/`L696` -> `chi_cliff = 0.0`, `cell_Sc = 1.25`, `cell_D0 = 0.032` identically everywhere; virtual `eta_c_virt_NC1` is anchored to `FS-P1`'s terminal `hard_exposed_frac` quantile.)*

---

## 4. Exact Analytical `E0_LOCKED` Mechanics, Pink-Noise ICs & Offline Calibration

### 4.1 Analytical `mech_id = 6`, `lith_mode = 1`, `K_net > 0` & SPACE Steady-State Verification

| Analytical Check (`space_lem.cpp` `1239dfd5...`, `60/60` C++ assertions) | Verified `FIX-C` (`M7`) Exact Value |
|---|---|
| Interior mean uplift `mean(w_tilted)` vs `mean(w_NC3)` (`39,204` cells) | `400.000000000000 m` vs `400.000000000000 m` (`|diff| = 0.0e+00 m`) |
| West / East interior uplift (`w_W` / `w_E`), step `dw/cell`, terminal bedding tilt | `281.800 m` / `518.200 m`, `dw = 1.200000 m/cell` (`max_dev = 1.02e-13`), tilt **`2.748088 deg`** |
| Mean uplift rate `U_mean` / E–W tilt gradient `U_tilt_grad` | `4.000000e-04 m/yr` / `4.800000e-05 m/yr/km` (`48.0 m/km`) |
| `HARD_OVER_SOFT` `(+50, 300)` `m1(0, -100, -400)` | `[0.999999997939, 0.500000000000, 0.00e+00]` |
| `SOFT_OVER_HARD` `(-550, 900)` `m1(0, -100, -400)` | `[2.061e-09, 0.500000000000, 1.000000000000]` |
| West / `NC-3` soft-contact emergence `t_emerge / T` (`h_cap = 100 m`) | **`35.49%`** (West) / **`25.00%`** (`NC-3`) |
| `V_settle = 0.5` trapping bound `f_t,max` & strict `K_net > 0` factors | `f_t,max = 0.333333`, rock factor `0.619048 > 0`, sed factor `0.666667 > 0` |
| SPACE 1.0 steady-state `k_sn` (`soft` / `hard` / transport term / share / `R_eq`) | `37.78 m` / `226.67 m` / `4.44 m` (`11.76%`) / **`6.00x`** |
| Hillslope diffusivity `D_soft / D_hard` & Perron valley spacing (`soft / hard`) | `0.0320` / `0.0080 m^2/yr` (`4.0x`); Perron `324.5 m` (`12.98` cells) / `418.9 m` (`16.76` cells) |
| `R2-ADV-01` `flute_4_8_excess` (`ln(mean P_2D)`) & Parseval cardinal/diag error | `k^-4 = 1.0443`, `2.5x fluted = 5.8709`, cliff mesa `0.4234`, Parseval err `0.00e+00` |

### 4.2 Deterministic Cryptographic `PCG64` Pink-Noise ICs (Bit-Identical to `ATT-110-B/C`, Zero DEM)

Exact `1,220` FFT bandpass modes (`lambda in [250, 1500] m`), `100 m` cosine taper, exact perimeter `R_ring = H_ring = 0.0 m`, interior `|mean| < 1e-14 m`, exact `std = 0.750000000000 m`, `iso_band in [0.85, 1.15]`:

| Seed | Tag | `uint32` Seed | Modes | `min / max` (`m`) | Relief (`m`) | `grad_med` | `iso_band` | SHA-256 Prefix |
|---|---|---|---:|---|---:|---:|---:|---|
| `s_1` | `PROTOCOL_FLAT_STRATA_V1|SEED_1` | `0x2243e60b` (`574875147`) | `1220` | `-2.8197` / `2.7515` | `5.5712` | `0.00797` | `1.0503` | `099d2f5c6e43f37e...` |
| `s_2` | `PROTOCOL_FLAT_STRATA_V1|SEED_2` | `0x3fa1c6b1` (`1067566769`) | `1220` | `-2.8384` / `2.7138` | `5.5521` | `0.00846` | `0.9764` | `b88d989c68f0dfe7...` |
| `s_3` | `PROTOCOL_FLAT_STRATA_V1|SEED_3` | `0x3d32cbe3` (`1026739171`) | `1220` | `-2.7526` / `2.5010` | `5.2536` | `0.00797` | `0.9659` | `413eca076b9054d8...` |

---

## 5. Locked 13-Subgate (`G1..G7`) Thresholds & 5-Branch `8,192`-State MECE Router

Every numeric threshold below is verified programmatically (`==`) against `FROZEN_V100B_CP110B_SPEC.json` (`1a775e03...`). All interior masks operate on the `198×198` interior (`39,204` cells, `24.5025 km^2`) with `M_HARD := (hard_frac >= 0.70)`, `M_SOFT := (hard_frac <= 0.30)`, `M_HARD_INC := M_HARD & (zeta <= -20.0 m)`, and `M_SOFT_ADJ := M_SOFT & (zeta >= -280.0 m)`.

| Subgate | Arm(s) | Exact Locked Threshold (`V1` == `V2`, Zero Moving Goalposts) |
|---|---|---|
| **`G1`** | All `8/8` | `rc=0`, `diag.ok=1`, `100%` finite, `ring_err=0.0`, `rel_closure <= 1e-11`, `PCG < cap` (warn `>= 50%`), `4nb > S_c_eff <= 39` (`<= 0.1%`), `max_H_final < 25.0 m`, `max|eta-(R+H)| <= 1e-10` |
| **`G2_primary`** | `FS-P1..P3` | `relief >= 200.0 m`, `hard_exposed_frac in [0.15, 0.85]`, `soft_exposed_frac in [0.15, 0.85]` |
| **`G2_nc2`** | `NC-2` | `relief(T) < relief(0)`, `relief(T) <= 5.0 m`, `mean_rock_eroded <= 1.0 m` |
| **`G3_primary`** | `FS-P1..P3` | 6-strip x-band `R_slope_xband >= 1.25` (all 3 seeds) |
| **`G3_nc1`** | `NC-1` vs `FS-P1` | `R_slope_xband(NC-1) <= 1.10` AND `R_slope_xband(FS-P1) - R_slope_xband(NC-1) >= +0.20` *(plus `R2-ADV-03` trimmed `NC-1` & `NC-3` companions)* |
| **`G4_primary`** | `FS-P1..P3` | `>= 1` trunk (`A >= 0.25 km^2`, up to `K=5`), lip `[0, +150 m]` vs off-apron `[-450, -150 m]` `R_ksn_contact >= 1.50`, `median |dx_knick| <= 150.0 m` *(plus `R2-ADV-02` `[+100, +350 m]` off-lip companion)* |
| **`G4_nc1`** | `NC-1` | `>= 1` virtual crossing (`eta_c_virt_NC1`) AND `R_ksn_contact(NC-1) in [0.85, 1.15]` |
| **`G5_primary`** | `FS-P1..P3` | `mu_tilt >= +0.20` AND `f_exit_W >= 0.35` (all 3 seeds) |
| **`G5_nc3`** | `NC-3` | `|mu_tilt(NC-3)| <= 0.10` AND `f_exit_W(NC-3) in [0.18, 0.32]` |
| **`G6_primary`** | `FS-P1` vs `NC-1` | Geometric `Delta_hf_rc(FS-P1) >= +0.25` AND dynamic `HI(FS-P1) - HI(NC-1) >= +0.05` |
| **`G6_nc4`** | `NC-4` | `Delta_hf_rc(NC-4) <= -0.25` AND (`n>=1: R_ksn_up_dn <= 0.80` OR `n==0: hard_frac_ch(NC-4) - hard_frac_ch(FS-P1) >= +0.30` AND `ksn_lower(NC-4)/ksn_soft(FS-P1) >= 1.50`) |
| **`G7_primary`** | `FS-P1..P3, FS-DT` | `E_grid_iso <= 1.50`, `flute_4_8_excess <= 2.00`, `Dd in [0.8, 3.5]`, `hack_h in [0.45, 0.65]`, 3-seed sample `CV < 10%` (`5` obs), `FS-DT` rel drift `< 10%` (`6` obs) |
| **`G7_nc`** | `NC-1, NC-3, NC-4` | `E_grid_iso <= 1.50` AND `flute_4_8_excess <= 2.00` (`NC-2` N/A) |

### 5.1 Exact 5-Branch MECE Verdict Router (`2^13 = 8,192` States Verified, `0` Gaps, `0` Overlaps)

Define `A = G1`, `B = G2_nc2 & G3_nc1 & G4_nc1 & G5_nc3 & G6_nc4 & G7_nc`, `C = G2_primary & G3_primary & G4_primary & G5_primary & G6_primary`, `D = G7_primary`:

| Branch ID (`V2`) | Equivalent `V1` ID | Condition | Scientific Verdict | States (`8,192`) | Next Action |
|---|---|---|---|---:|---|
| **`ABORT_NUMERICAL_INVALIDITY`** | `ABORT_NUMERICAL_INVALIDITY` | `not G1` | `ABORTED_INVALID` | `4096` | Hard-abort scientific claims; audit solver stiffness/BC/conservation, max_H sawtooth, or S_c_face exceedance offline before re-preregistering. |
| **`FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION`** | `FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION` | `G1 and (not all_NC_subgates_pass)` | `FALSIFIED` | `4032` | Reject primary claims; isolate exact leaking artifact in NC-1 (eta_c_virt / x-band null), NC-2 (spurious relief), NC-3 (directional bias or diagonal 45-deg spectral power), NC-4 (polarity), or NC hygiene before any rerun. |
| **`FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL`** | `FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL` | `G1 and all_NC_subgates_pass and (not all_G2_to_G6_primary_pass)` | `FALSIFIED` | `62` | Diagnose 2D deviation vs quasi-2D FIX-C (M7) mirror on unmodified E0_LOCKED; trigger Owner PERM_4 (n=1.5 nonlinear slope exponent or engine change) ONLY if n=1 steepness/cliff mechanics cannot clear G3/G4 on E0_LOCKED. |
| **`FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY`** | `FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY` | `G1 and all_NC_subgates_pass and all_G2_to_G6_primary_pass and (not G7_primary_pass)` | `FALSIFIED` | `1` | Targeted single-axis offline fix (FS-DT >=10% drift -> dt=250/125 yr on E0_LOCKED; 3-seed CV -> 5-seed ensemble or 250x250 grid; fluting/Dd -> D_hill adjustment; conditional PERM_4 Strang+RK2-DAG only if irreducible splitting drift persists). |
| **`SUPPORTED_FLAT_STRATA_V2`** | `SUPPORTED_FLAT_STRATA_V1` | `G1 and all_NC_subgates_pass and all_G2_to_G6_primary_pass and G7_primary_pass` | `SUPPORTED` | `1` | Certify PROTOCOL_FLAT_STRATA_V2 (FIX-C / M7) on unmodified E0_LOCKED; optionally run Phase-2 offline ablations (FS-4L, NC-1b, FS-NOCLIFF) and request Owner PERM_1..PERM_3 for real flat-strata watershed #2 U3a Upper Twin Creek OH (USGS 03237280) / #1 U3b Noland Creek NC (USGS 03513500). |

---

## 6. Anti-Mixing Firewall (`F1..F5`), V2 Diagnostics, 10 PNGs & Cumulative 16-Row CSV

- **`F1` (Zero DEM Input):** Bit-exact pink-noise IC check (`assert_firewall_zero_dem_ic`) before every solver call; `0` `np.load` calls and `0` predecessor runner imports in `run_v100d_cp110d_flat_strata_v2.py` AST.
- **`F2` & `F3` (Cumulative 16-Row, 70-Column CSV Ledger):** Writes strictly to `results/cp110_flat_strata_benchmark_trend.csv` (`rows 1–8` copied verbatim from certified SHA-verified `ATT-110-C` CSV `e0ef3750...`; `rows 9–16` appended for `ATT-110-E` under `PROTOCOL_FLAT_STRATA_V2`), with **`0` `rmse_*`, `f1_*`, or `rmF1_*` columns**. Elder Creek's 41-trial CSV (`c8d3ae58...`) is NEVER opened or appended.
- **Exact 70 CSV Columns:** `trial_index`, `attempt`, `protocol_id`, `arm_id`, `arm_role`, `seed_id`, `grid_nx`, `grid_ny`, `dx_m`, `duration_yr`, `dt_yr`, `n_steps`, `routing_mode`, `mfd_p`, `lith_mode`, `lith_order`, `K_base`, `lith_K_ratio`, `lith_thick_m`, `lith_z_mid_m`, `lith_dip_deg`, `lith_log_blend`, `cliff_diff_enable`, `D_hill_m2_yr`, `S_crit`, `omega_crit`, `A_crit_m2`, `mech_id`, `U_mean_m_yr`, `U_tilt_grad_m_yr_per_km`, `micro_rms_m`, `rc`, `diag_ok`, `finite_ok`, `rel_closure_err`, `pcg_substeps`, `pcg_cap`, `pcg_frac`, `max_H_final_m`, `n_4nb_gt_Sc_eff`, `n_4nb_gt_1p25`, `call_wall_s`, `relief_max_min_m`, `relief_p95_p05_m`, `hypsometric_integral`, `hard_exposed_frac`, `soft_exposed_frac`, `contact_breached_flag`, `slope_med_hard_xband`, `slope_med_soft_xband`, `hard_soft_slope_ratio_xband`, `slope_p90_all`, `slope_p99_all`, `ksn_hard_lip_med`, `ksn_soft_bg_med`, `ksn_contact_step_ratio`, `knickzone_contact_offset_m`, `Dd_km_per_km2`, `valley_spacing_2edt_m`, `hack_h`, `hack_r2`, `theta_all`, `trunk_flow_cos_downtilt`, `trunk_flow_resultant_R`, `E_grid_iso`, `flute_4_8_excess`, `psd_beta_2d_200_1000`, `hard_valid_pass`, `protocol_gates_pass`, `gate_verdict`.
- **`F4` & `F5`:** Mandatory `PROTOCOL_FLAT_STRATA_V2` banner stamped on every JSON, Markdown, and PNG artifact; Elder Creek enters ONLY as a faint dotted one-way Panel 6a hypsometric curve (`0` gates/thresholds).
- **`V2-DIAG-01` (`gorge_alluvium_diagnostics` in `cp110d_run_summary.json`):** Logs per-arm `off_apron_med_H_exported_m`, `off_apron_med_exp_neg_H_over_Hstar`, `lip_med_H_exported_m`, `core_1to4km_soft_exposed_frac`, `perimeter_500m_soft_share`, `max_inward_soft_penetration_m`, and exact 2D Hann-windowed Parseval `spectral_cardinal_vs_diagonal` (`cardinal_0_90_ratio`, `diagonal_45_135_ratio`, `band_2_4_total_power`) for instant verification of all 3 `FIX-C` cures.
- **`V2-PLOT-01` (10 PNGs, all `<= 3.5 MiB`, `0o644`):** `8` arm 6-panel stratigraphic plates (`cp110d_arm01_FS-P1_plate.png` .. `cp110d_arm08_FS-DT_plate.png`) with Panel 4 legend seated cleanly in dedicated top headroom above both `eta` and `k_sn` (zero red-spike overlap on `NC-1`/`NC-4`), `1` V2 suite summary (`cp110d_flat_strata_v2_suite_summary.png`), and `1` cumulative 16-trial comparison PNG (`cp110_flat_strata_cumulative_trend.png`, `ATT-110-C FIX-B` vs `ATT-110-E FIX-C`, ZERO Elder Creek RMSE/F1 axis!).

---

## 7. Upstream Pinning (`249` Unique Files, `18` Groups, `93,635,525 B`) & Fail-Closed Execution Guards

| Pin Group | Files | Total Bytes |
|---|---:|---:|
| `pinned_inputs` | `7` | `1,481,665` |
| `att108ab_pins` | `21` | `8,351,077` |
| `att108cd_pins` | `20` | `6,712,238` |
| `att108ef_pins` | `19` | `6,495,057` |
| `att108gh_pins` | `19` | `6,668,613` |
| `att108ij_pins` | `19` | `7,126,383` |
| `att108kl_pins` | `19` | `7,370,712` |
| `att108mn_pins` | `19` | `7,651,348` |
| `cp109a_pins` | `6` | `287,908` |
| `cp109b_r1_pins` | `6` | `782,094` |
| `cp109bc_pins` | `19` | `7,951,908` |
| `cp109de_pins` | `19` | `8,316,737` |
| `cp109fg_pins` | `19` | `8,391,831` |
| `cp110a_research_pins` | `3` | `173,625` |
| `cp110a_r1_pins` | `3` | `215,168` |
| `cp110a_r2_pins` | `3` | `215,968` |
| `cp110bc_pins` | `27` | `15,410,871` |
| `cp110d_design_pins` | `1` | `32,322` |
| **Total (`18` groups, `16` dir checks)** | **`249`** | **`93,635,525`** |

- **Fail-Closed `execute` Gate:** Refuses unless `results/` is absent, `--require-review-sha256` matches `V100D_CP110D_INDEPENDENT_READINESS_REVIEW.md` containing **exactly one** standalone `VERDICT: CLEAR_V100D_CP110D_READY_FOR_LIMITED_RUN` (rejecting `VERDICT: HOLD_V100D_CP110D_READINESS`, duplicate clears, and all `18` prior verdict tokens `V98..V100B_CP110C`), `--require-manifest-sha256` matches `cp110d_readiness_manifest.json` + all `4` package files, and all `249/249` upstream pins + `60/60` C++ checks + `V1` threshold lock pass.
- **Execution Isolation:** Single `ctypes.CDLL` strictly inside `_solver_child_main` (spawned child process only, SHA-256 checked before load); `readiness-check` and all unit tests NEVER load any `.dylib`.

### Claim Limits
- TARGET-INDEPENDENT SYNTHETIC FORWARD RUN FROM NEAR-FLAT LAYERED STRATA (PROTOCOL_FLAT_STRATA_V2) — NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION.
- Zero Elder Creek DEM input, zero pointwise RMSE/F1 comparison, and zero rows appended to cp108_elder_creek_benchmark_trend.csv (all 41 Elder Creek trials untouched).
- Unmodified E0_LOCKED (8196430a...) and space_lem.cpp (1239dfd5...); zero C++ edits, zero rebuilds, zero network calls.
- Zero moving goalposts: all 13/13 G1..G7 thresholds and the 5-branch 8,192-state MECE decision table are 100% locked to ATT-110-B (FROZEN_V100B_CP110B_SPEC.json).
- Offline ATT-110-D/E evaluates flat-strata differential-erosion mechanics under FIX-C (M7), negative controls NC-1..NC-4, 3-seed CV, and paired dt/2 invariance ONLY; real-world flat-strata field validation (#2 U3a Upper Twin Creek OH USGS 03237280) remains strictly gated behind Owner PERM_1..PERM_3.
- Macroscopic and distribution-level convergence only (no ill-posed pointwise dt-Cauchy gates on stochastic flat-IC branching PDEs).
- No formation-age, uplift-history, geological-history, causal-history, or site-specific historical-reconstruction claims.
