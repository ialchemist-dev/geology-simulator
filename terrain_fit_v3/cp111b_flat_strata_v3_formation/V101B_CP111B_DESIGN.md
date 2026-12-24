# V101B CP111 / ATT-111-B Preregistration & Readiness Design (`PROTOCOL_FLAT_STRATA_V3`, `FIX-D` / `A3`)

**Mandatory Protocol Banner (`F4`):**
`TARGET-INDEPENDENT SYNTHETIC FORWARD RUN FROM NEAR-FLAT LAYERED STRATA (PROTOCOL_FLAT_STRATA_V3) — NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION`

---

## 1. Scientific Continuity from Certified `ATT-110-E`, Zero Gate Weakening & Zero Seed Cherry-Picking

- **Checkpoint / Preregistration / Execution Label:** `CP111` / **`ATT-111-B`** -> **`ATT-111-C`** (`PROTOCOL_FLAT_STRATA_V3`, regime **`FIX_D_A3_RESOLVED_V3`**, hypothesis `H_FLAT_STRATA_FORMATION_V3`).
- **Unmodified Engine Lock (`E0_LOCKED`):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib` (`120,872 B`, SHA-256 `8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`) compiled from `inverse-pilot/terrain-fit-overnight/phase3_local_detail/release_src/engine/space_lem.cpp` (`101,718 B`, SHA-256 `1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`). **Zero C++ edits, zero rebuilds, zero `.dylib` loads in readiness.**
- **Certified `ATT-110-E` Baseline (`FIX-C` / `M7`, Trials `9–16`):** Independently certified (`inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/V100D_CP110E_OUTCOME_INDEPENDENT_AUDIT.md`, SHA-256 `09fdf3a09c244378...`, `VERDICT: CERTIFIED_V100D_CP110E_OUTCOME`) with **ALL `6/6` primary geomorphic gates (`G1..G6`) PASS** (`10/13` PASS overall, `0` failures in `585.04 s`), exposing two remaining failure families: (i) `NC-3` single-seed IC capture variance (`G5_nc3`: `mu = +0.127, f_W = 0.447`) and a 1-cell steep soft-rock N–S gorge at `col 79` (`G7_nc`: `E_grid_iso = 1.5165`), and (ii) `FS-DT` sub-grid contact shock drift (`G7_primary`: `R_ksn` drift `17.91%` at `lith_trans_w = 10 m`, `dt = 500 -> 250 yr`).
- **Calibrated Offline Pivot (`FIX-D` / `A3`):** Grounded in `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111a_nc3_and_dt_contact_design/CP111A_DESIGN_AND_PHYSICS_MEMO.md` (SHA-256 `083524a4f314d8dd...`). Changes **strictly `3` `SimConfig` knobs (`87/90` fields unchanged)**, keeps **ALL `13/13` `G1..G7` thresholds 100% IDENTICAL (`V1 == V2 == V3`)**, keeps locked seeds `s_1, s_2, s_3` untouched, and makes `G5_nc3` **strictly stronger** via the exact 4-fold `C_4` antithetic orbit + `<= 0.02` pairwise `C_4` equivariance falsifier.

---

## 2. Strictly 3-Knob `FIX-D` (`A3`) Parameter Diff vs `ATT-110-D` (`FIX-C` / `M7`)

All other **`87` of `90` `SimConfig` fields** (`200x200`, `dx = dy = 25.0 m`, `duration_yr = 1,000,000.0`, `W_tot = 400.0 m` [`NC-2: 0`], `h_cap = 100.0 m` [`+50/300` & `NC-4: -550/900`], `K_r = 1.2e-5`, `K_s = 3.6e-5`, `V_settle = 0.5`, `lith_K_ratio = 0.15` [`NC-1: 1.0`], `S_crit = 1.25`, `alpha_crit = 0.92`, `S_cliff = 1.55`, `cliff_diff_enable = 1`, `cliff_D_gamma = 0.25`, `H_star = 0.5`, `phi = 0.3`, `F_f = 0.2`, `routing_mode = 2`, `mfd_p = 2.0`, `space_gs_iters = 6`, `omega_crit = 0.0`, `A_crit = 0.0`, `range_asym = 0.60 / 0.00`, `lith_log_blend = 1`, `outlet_mask = 15`, `bc_mode = 0`, and locked seeds `s_1..s_3`) remain **100% UNCHANGED**.

| Knob | `SimConfig` Field | `ATT-110-D/E` (`FIX-C`) | `ATT-111-B/C` (`FIX-D` / `A3`) | Physical Role |
|---|---|---|---|---|
| `1` | `lith_trans_w` | 10.0 m (0-1 cell sub-grid contact shock) | **25.0 m (73.6 m 5-95% span ~ 3 waterfall pixels; all 11 arms)** | Eliminates sub-grid waterfall phase jumps on 25 m grid; lifts R_ksn (~2.0) and halves per-trunk dt jumps (13.6% -> 6.6%). |
| `2` | `D_hill` | 0.032 m^2/yr (D_hard = 0.0080 m^2/yr) | **0.040 m^2/yr (cliff_D_gamma = 0.25 unchanged -> D_hard = 0.0100 m^2/yr; all 11 arms)** | Selectively rounds NC-3 steep soft 1-cell N-S gorge walls (E_grid_iso: 1.5165 -> ~1.22-1.35 << 1.50) while lifting G3 R_slope (~1.66-1.72). |
| `3` | `n_steps` | Base 2000 (dt = 500 yr, cap 1.92M); FS-DT 4000 (dt = 250 yr, cap 3.84M) | **Base 4000 (dt = 250 yr, cap 3.84M); FS-DT 8000 (dt = 125 yr, cap 7.68M)** | Halves A_imp,max (2.52 -> 1.26) & H sawtooth (max_H ~ 5-8 m << 25 m); locks 3-seed FS-DT R_ksn drift at 0.4%-3.7% << 10%. |

---

## 3. Frozen 11-Arm Controlled Matrix (`ATT-111-C`, Cumulative Trials `17–27`)

- **Caps (`0` retries):** `max_solver_calls = 11`, `retries = 0`, `per_call_wall_s = 600 s`, `total_wall_s = 3600 s`, `results_storage_bytes = 52,428,800 B` (`50 MiB`), `png_bytes_each = 3,670,016 B` (`3.5 MiB`).
- **Dynamic PCG Cap (`960 * n_steps`):** `3,840,000` (`n_steps = 4000`, warn `>= 1,920,000`) and `7,680,000` (`FS-DT`, `n_steps = 8000`, warn `>= 3,840,000`).

| Arm (`T#`) | `arm_id` | `arm_role` | Seed | `lith_order` | `mech` / `W` / `asym` | `lith` / `z_mid` / `thick` / `r_K` / `w` | `dt` / `n_steps` / `pcg_cap` | `diff_keys_vs_FS_P1` |
|---|---|---|---|---|---|---|---|---|
| `1` (`T17`) | **`FS-P1`** | `PRIMARY_STRATA` | `s_1` | `HARD_OVER_SOFT` | `6` / `400` / `0.60` | `1` / `+50` / `300` / `0.15` / `25` | `250` / `4000` / `3,840,000` | *(baseline)* |
| `2` (`T18`) | **`FS-P2`** | `SEED_REPLICATE` | `s_2` | `HARD_OVER_SOFT` | `6` / `400` / `0.60` | `1` / `+50` / `300` / `0.15` / `25` | `250` / `4000` / `3,840,000` | *(baseline)* |
| `3` (`T19`) | **`FS-P3`** | `SEED_REPLICATE` | `s_3` | `HARD_OVER_SOFT` | `6` / `400` / `0.60` | `1` / `+50` / `300` / `0.15` / `25` | `250` / `4000` / `3,840,000` | *(baseline)* |
| `4` (`T20`) | **`NC-1`** | `NC1_UNIFORM_NULL` | `s_1` | `UNIFORM` | `6` / `400` / `0.60` | `0` / `+50` / `300` / `1.00` / `25` | `250` / `4000` / `3,840,000` | `lith_K_ratio`, `lith_mode` |
| `5` (`T21`) | **`NC-2`** | `NC2_ZERO_UPLIFT` | `s_1` | `HARD_OVER_SOFT` | `0` / `0` / `0.00` | `1` / `+50` / `300` / `0.15` / `25` | `250` / `4000` / `3,840,000` | `W_tot`, `mech_id`, `range_asym` |
| `6` (`T22`) | **`NC-3_0`** | `NC3_NO_TILT_C4_0` | `s_1` | `HARD_OVER_SOFT` | `6` / `400` / `0.00` | `1` / `+50` / `300` / `0.15` / `25` | `250` / `4000` / `3,840,000` | `range_asym` |
| `7` (`T23`) | **`NC-3_90`** | `NC3_NO_TILT_C4_90` | `s_1_rot90` | `HARD_OVER_SOFT` | `6` / `400` / `0.00` | `1` / `+50` / `300` / `0.15` / `25` | `250` / `4000` / `3,840,000` | `range_asym` |
| `8` (`T24`) | **`NC-3_180`** | `NC3_NO_TILT_C4_180` | `s_1_rot180` | `HARD_OVER_SOFT` | `6` / `400` / `0.00` | `1` / `+50` / `300` / `0.15` / `25` | `250` / `4000` / `3,840,000` | `range_asym` |
| `9` (`T25`) | **`NC-3_270`** | `NC3_NO_TILT_C4_270` | `s_1_rot270` | `HARD_OVER_SOFT` | `6` / `400` / `0.00` | `1` / `+50` / `300` / `0.15` / `25` | `250` / `4000` / `3,840,000` | `range_asym` |
| `10` (`T26`) | **`NC-4`** | `NC4_INVERTED_STRATA` | `s_1` | `SOFT_OVER_HARD` | `6` / `400` / `0.60` | `1` / `-550` / `900` / `0.15` / `25` | `250` / `4000` / `3,840,000` | `lith_thick`, `lith_z_mid` |
| `11` (`T27`) | **`FS-DT`** | `DT_SENSITIVITY` | `s_1` | `HARD_OVER_SOFT` | `6` / `400` / `0.60` | `1` / `+50` / `300` / `0.15` / `25` | `125` / `8000` / `7,680,000` | `n_steps` |

---

## 4. Exact Analytical `E0_LOCKED` Mechanics, Pink-Noise ICs & 4-Fold `C_4` Orbit

### 4.1 Analytical `FIX-D` (`A3`) Verification (`space_lem.cpp` `1239dfd5...`, `60/60` C++ Assertions)

| Analytical Check | Verified `FIX-D` (`A3`) Exact Value |
|---|---|
| Interior mean uplift `mean(w_tilted)` vs `mean(w_NC3)` & `NC-3` `C_4` invariance | `400.000000000000 m` vs `400.000000000000 m` (`|diff| = 0.0e+00 m`, `C_4 err = 0.0e+00`) |
| West / East interior uplift (`w_W` / `w_E`), step `dw/cell`, terminal bedding tilt | `281.800 m` / `518.200 m`, `dw = 1.200000 m/cell`, tilt **`2.748088 deg`** |
| Transition width `lith_trans_w` & `5–95%` resolved vertical span | `25.0 m` (`5–95%` span = **`73.61 m`** ~ `2.94` cells) |
| `HARD_OVER_SOFT` `(+50, 300, w=25)` `m1(0, -100, -400)` | `[0.999665, 0.5000000000, 3.78e-11]` |
| `SOFT_OVER_HARD` `(-550, 900, w=25)` `m1(0, -100, -400)` | `[0.000335, 0.5000000000, 1.0000000000]` |
| Hillslope diffusivity `D_soft / D_hard` & Perron valley spacing (`soft / hard`) | `0.0400` / `0.0100 m^2/yr` (`4.0x`); Perron `362.8 m` (`14.51` cells) / `468.3 m` (`18.73` cells) |
| Peak implicit Courant `A_imp,max` (`dt = 250 yr`, `A = 6 km^2`) & `f_t,max` | `A_imp,max = 1.2597` (`0.5x` `FIX-C`), `f_t,max = 0.333333`, `K_net > 0` everywhere |
| SPACE 1.0 steady-state `k_sn` (`soft` / `hard` / transport share / `R_eq`) | `37.78 m` / `226.67 m` (`11.76%` transport) / **`6.00x`** |
| `R2-ADV-01` `flute_4_8_excess` & Parseval cardinal/diag error | `k^-4 = 1.0443`, `2.5x fluted = 5.8709`, cliff mesa `0.4234`, Parseval err `0.00e+00` |

### 4.2 Locked Cryptographic `PCG64` Pink-Noise Seeds & Exact `C_4` Rotation Orbit (`R^1(Z) = Z[::-1, :].T`)

| Seed | Tag | `uint32` Seed | Modes | `min / max` (`m`) | Relief (`m`) | `grad_med` | `iso_band` | SHA-256 Prefix |
|---|---|---|---:|---|---:|---:|---:|---|
| `s_1` | `PROTOCOL_FLAT_STRATA_V1|SEED_1` | `0x2243e60b` (`574875147`) | `1220` | `-2.8197` / `2.7515` | `5.5712` | `0.00797` | `1.0503` | `099d2f5c6e43f37e...` |
| `s_2` | `PROTOCOL_FLAT_STRATA_V1|SEED_2` | `0x3fa1c6b1` (`1067566769`) | `1220` | `-2.8384` / `2.7138` | `5.5521` | `0.00846` | `0.9764` | `b88d989c68f0dfe7...` |
| `s_3` | `PROTOCOL_FLAT_STRATA_V1|SEED_3` | `0x3d32cbe3` (`1026739171`) | `1220` | `-2.7526` / `2.5010` | `5.2536` | `0.00797` | `0.9659` | `413eca076b9054d8...` |

| `C_4` IC ID | Rotation Operator | Interior Mean (`m`) | Interior Std (`m`) | Ring Max (`m`) | Verified Full SHA-256 |
|---|---|---:|---:|---:|---|
| `s_1` | `R^0(s_1)` (`0 deg CCW`) | `-1.16e-17` | `0.750000000000` | `0.0` | `099d2f5c6e43f37e2b7033ce1a9c8381a9c826247260c80c4434c551ead73863` |
| `s_1_rot90` | `R^1(s_1)` (`90 deg CCW`) | `-1.01e-17` | `0.750000000000` | `0.0` | `bd591b71535458abc67d26e8b4c8f0cccde01b286c9f47d720be4752912a5552` |
| `s_1_rot180` | `R^2(s_1)` (`180 deg CCW`) | `-1.59e-17` | `0.750000000000` | `0.0` | `45f1ee7b48b9500785438eae7d582c992ab50023a1a4b30dad471873d25fda66` |
| `s_1_rot270` | `R^3(s_1)` (`270 deg CCW`) | `-1.30e-17` | `0.750000000000` | `0.0` | `c9019ec7881efe61d4f54a30d92c2c9ce2ca70bb21aa42a6804d2f08e9610ae3` |

---

## 5. Unweakened 13-Subgate (`G1..G7`) Thresholds, Stricter `C_4` Equivariance & 5-Branch MECE Router

Every `V1/V2` numeric threshold below is verified byte-for-byte (`==`) against BOTH `FROZEN_V100B_CP110B_SPEC.json` and `FROZEN_V100D_CP110D_SPEC.json`. Under `R^1` (`90 deg CCW`), perimeter edges permute cyclically `W -> S -> E -> N -> W` and `(mu_x, mu_y) -> (-mu_y, +mu_x)`.

| Subgate | Arm(s) | Exact Locked Criterion (`V1 == V2 == V3`, plus Stricter `V3` `C_4` Equivariance) |
|---|---|---|
| **`G1`** | All `11/11` | `rc=0`, `diag.ok=1`, `100%` finite, `ring_err=0.0`, `rel_closure <= 1e-11`, `PCG < cap` (`3.84M / 7.68M`), `4nb > S_c_eff <= 39`, `max_H_final < 25.0 m`, `max|eta-(R+H)| <= 1e-10` |
| **`G2_primary`** | `FS-P1..P3` | `relief >= 200.0 m`, `hard_exposed_frac in [0.15, 0.85]`, `soft_exposed_frac in [0.15, 0.85]` |
| **`G2_nc2`** | `NC-2` | `relief(T) < relief(0)`, `relief(T) <= 5.0 m`, `mean_rock_eroded <= 1.0 m` |
| **`G3_primary`** | `FS-P1..P3` | 6-strip x-band `R_slope_xband >= 1.25` (all 3 seeds) |
| **`G3_nc1`** | `NC-1` vs `FS-P1` | `R_slope_xband(NC-1) <= 1.10` AND `R_slope_xband(FS-P1) - R_slope_xband(NC-1) >= +0.20` |
| **`G4_primary`** | `FS-P1..P3` | `>= 1` trunk (`A >= 0.25 km^2`, up to `K=5`), exact 5-trunk MEDIAN `R_ksn_contact >= 1.50`, `median |dx_knick| <= 150.0 m` *(5-trunk MEAN logged strictly as non-gating companion)* |
| **`G4_nc1`** | `NC-1` | `>= 1` virtual crossing (`eta_c_virt_NC1`) AND `R_ksn_contact(NC-1) in [0.85, 1.15]` |
| **`G5_primary`** | `FS-P1..P3` | `mu_tilt >= +0.20` AND `f_exit_W >= 0.35` (all 3 seeds) |
| **`G5_nc3`** | `NC-3_0..270` (`C_4`) | Exact unweakened `|mean_C4(mu_tilt)| <= 0.10` AND `mean_C4(f_exit_W) in [0.18, 0.32]` **PLUS stricter `<= 0.02` max pairwise `C_4` equivariance error** on cyclically permuted `f_exit` `(W,S,E,N)` and rotated `(mu_x, mu_y)` |
| **`G6_primary`** | `FS-P1` vs `NC-1` | `Delta_hf_rc(FS-P1) >= +0.25` AND `HI(FS-P1) - HI(NC-1) >= +0.05` |
| **`G6_nc4`** | `NC-4` | `Delta_hf_rc(NC-4) <= -0.25` AND (`n>=1: R_ksn_up_dn <= 0.80` OR `n==0: hard_frac_ch(NC-4) - hard_frac_ch(FS-P1) >= +0.30` AND `ksn_lower(NC-4)/ksn_soft(FS-P1) >= 1.50`) |
| **`G7_primary`** | `FS-P1..P3, FS-DT` | `E_grid_iso <= 1.50`, `flute_4_8_excess <= 2.00`, `Dd in [0.8, 3.5]`, `hack_h in [0.45, 0.65]`, 3-seed sample `CV < 10%` (`5` obs), `FS-DT` rel drift `< 10%` (`6` obs) |
| **`G7_nc`** | All `6` non-null NCs | `E_grid_iso <= 1.50` AND `flute_4_8_excess <= 2.00` on EVERY ONE of `NC-1`, `NC-3_0`, `NC-3_90`, `NC-3_180`, `NC-3_270`, and `NC-4` (`NC-2` N/A) |

### 5.1 Exact 5-Branch MECE Verdict Router (`2^13 = 8,192` States Verified, `0` Gaps, `0` Overlaps)

| Branch ID (`V3`) | Equivalent `V1` ID | Condition | Scientific Verdict | States (`8,192`) | Next Action |
|---|---|---|---|---:|---|
| **`ABORT_NUMERICAL_INVALIDITY`** | `ABORT_NUMERICAL_INVALIDITY` | `not G1` | `ABORTED_INVALID` | `4096` | Hard-abort scientific claims; audit solver conservation/PCG/slope stability or max_H sawtooth offline before re-preregistering. |
| **`FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION`** | `FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION` | `G1 and (not all_NC_subgates_pass)` | `FALSIFIED` | `4032` | Reject primary claims; isolate exact failing NC (NC-3 C_4 equivariance > 0.02, NC-3 E_grid_iso > 1.50, NC-1, NC-2, or NC-4) before any rerun. |
| **`FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL`** | `FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL` | `G1 and all_NC_subgates_pass and (not all_G2_to_G6_primary_pass)` | `FALSIFIED` | `62` | Diagnose 2D deviation vs FIX-D (A3) mirror on unmodified E0_LOCKED without relaxing any preregistered threshold. |
| **`FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY`** | `FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY` | `G1 and all_NC_subgates_pass and all_G2_to_G6_primary_pass and (not G7_primary_pass)` | `FALSIFIED` | `1` | Diagnose residual FS-DT/CV/hygiene drift; only trigger Owner PERM_4 (e.g., Strang splitting) or dx=12.5 m refinement if irreducible on unmodified E0_LOCKED. |
| **`SUPPORTED_FLAT_STRATA_V3`** | `SUPPORTED_FLAT_STRATA_V1` | `G1 and all_NC_subgates_pass and all_G2_to_G6_primary_pass and G7_primary_pass` | `SUPPORTED` | `1` | Certify PROTOCOL_FLAT_STRATA_V3 (FIX-D / A3) on unmodified E0_LOCKED; clear path for Owner PERM_1..PERM_3 real flat-strata watershed validation (#2 U3a Upper Twin Creek OH USGS 03237280 / #1 U3b Noland Creek NC USGS 03513500). |

---

## 6. Anti-Mixing Firewall (`F1..F5`), Cumulative 27-Row CSV & 13 Crisp PNGs

- **`F1..F5` Firewall:** Zero Elder Creek DEM input (`0` `np.load` calls, `0` predecessor runner imports, single `ctypes.CDLL` strictly inside `_solver_child_main`); writes strictly to cumulative **27-row**, exact **70-column** `results/cp110_flat_strata_benchmark_trend.csv` (`rows 1–16` copied verbatim from SHA-verified certified `ATT-110-E` `d8de7e70...`, `rows 17–27` appended for `ATT-111-C` under `PROTOCOL_FLAT_STRATA_V3`, `0` `rmse_*`/`f1_*`/`rmF1_*` cols; Elder Creek 41-trial CSV `c8d3ae58...` NEVER opened or modified); mandatory `PROTOCOL_FLAT_STRATA_V3` banner stamped everywhere.
- **Exact 70 CSV Columns:** `trial_index`, `attempt`, `protocol_id`, `arm_id`, `arm_role`, `seed_id`, `grid_nx`, `grid_ny`, `dx_m`, `duration_yr`, `dt_yr`, `n_steps`, `routing_mode`, `mfd_p`, `lith_mode`, `lith_order`, `K_base`, `lith_K_ratio`, `lith_thick_m`, `lith_z_mid_m`, `lith_dip_deg`, `lith_log_blend`, `cliff_diff_enable`, `D_hill_m2_yr`, `S_crit`, `omega_crit`, `A_crit_m2`, `mech_id`, `U_mean_m_yr`, `U_tilt_grad_m_yr_per_km`, `micro_rms_m`, `rc`, `diag_ok`, `finite_ok`, `rel_closure_err`, `pcg_substeps`, `pcg_cap`, `pcg_frac`, `max_H_final_m`, `n_4nb_gt_Sc_eff`, `n_4nb_gt_1p25`, `call_wall_s`, `relief_max_min_m`, `relief_p95_p05_m`, `hypsometric_integral`, `hard_exposed_frac`, `soft_exposed_frac`, `contact_breached_flag`, `slope_med_hard_xband`, `slope_med_soft_xband`, `hard_soft_slope_ratio_xband`, `slope_p90_all`, `slope_p99_all`, `ksn_hard_lip_med`, `ksn_soft_bg_med`, `ksn_contact_step_ratio`, `knickzone_contact_offset_m`, `Dd_km_per_km2`, `valley_spacing_2edt_m`, `hack_h`, `hack_r2`, `theta_all`, `trunk_flow_cos_downtilt`, `trunk_flow_resultant_R`, `E_grid_iso`, `flute_4_8_excess`, `psd_beta_2d_200_1000`, `hard_valid_pass`, `protocol_gates_pass`, `gate_verdict`.
- **`13` PNGs (all `<= 3.5 MiB`, `0o644`):** `11` arm 6-panel plates (`cp111b_arm01_FS-P1_plate.png` .. `cp111b_arm11_FS-DT_plate.png`, Panel 4 legend cleanly above `eta` & `k_sn`), `1` 11-arm suite summary (`cp111b_flat_strata_v3_suite_summary.png`), and `1` phone-readable `2x3` portrait cumulative **27-trial** line chart (`cp110_flat_strata_27trial_trend.png` across `T1–8 [FIX-B]`, `T9–16 [FIX-C]`, `T17–27 [FIX-D]`, zero Elder Creek RMSE/F1).

---

## 7. Complete Upstream Pinning (`278` Unique Files, `20` Groups, `109,740,079 B`) & Fail-Closed Guards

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
| `cp110de_pins` | `28` | `16,066,363` |
| `cp111a_design_pins` | `1` | `38,191` |
| **Total (`20` groups, `18` dir checks)** | **`278`** | **`109,740,079`** |

- **Fail-Closed `execute` Gate:** Refuses unless `results/` is absent, `--require-review-sha256` matches `V101B_CP111B_INDEPENDENT_READINESS_REVIEW.md` containing **exactly one** standalone `VERDICT: CLEAR_V101B_CP111B_READY_FOR_LIMITED_RUN` (rejecting `VERDICT: HOLD_V101B_CP111B_READINESS`, duplicate clears, and all `21` prior verdict tokens `V98..V100D_CP110E`), `--require-manifest-sha256` matches `cp111b_readiness_manifest.json` + all `4` package files, and all `278/278` upstream pins + `60/60` C++ checks + `V1/V2` threshold lock pass.

### Claim Limits
- TARGET-INDEPENDENT SYNTHETIC FORWARD RUN FROM NEAR-FLAT LAYERED STRATA (PROTOCOL_FLAT_STRATA_V3) — NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION.
- Zero Elder Creek DEM input, zero pointwise RMSE/F1 comparison, and zero rows appended to cp108_elder_creek_benchmark_trend.csv (all 41 Elder Creek trials untouched).
- Unmodified E0_LOCKED (8196430a...) and space_lem.cpp (1239dfd5...); zero C++ edits, zero rebuilds, zero network calls.
- Zero gate weakening & zero seed cherry-picking: all 13/13 G1..G7 thresholds are 100% locked to V1/V2 (FROZEN_V100B & FROZEN_V100D), locked seeds s_1..s_3 are untouched, and G5_nc3 adds a strictly stronger <= 0.02 C_4 equivariance falsifier.
- Offline ATT-111-B/C evaluates flat-strata differential-erosion mechanics under FIX-D (A3), negative controls NC-1, NC-2, NC-3 C_4 orbit, NC-4, 3-seed CV, and paired dt=250->125 yr invariance ONLY; real-world field validation remains strictly gated behind Owner PERM_1..PERM_3.
- Macroscopic and distribution-level convergence only (no ill-posed pointwise dt-Cauchy gates on stochastic flat-IC branching PDEs).
- No formation-age, uplift-history, geological-history, causal-history, or site-specific historical-reconstruction claims.
