# CP113 / ATT-113-B Preregistration & Readiness Design (`PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V1`)

**Mandatory Epistemic & Separate-Protocol Banner (`F4`):**
`SEPARATE PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V1 (TARGET-INDEPENDENT NEAR-FLAT IC, ZERO B0 LEAKAGE) — ELDER CREEK ROI DEV_ONLY (M_BASIN EXPOSED + UNSIMULATED ADJACENT EC_SW_BASIN_A/B METRIC-INSPECTED IN DESIGN, NOT ZERO-PEEK BLIND) — NO POINTWISE RMSE/F1 — CP112 5/6 & CP111 12/13 & CP108-109 41-TRIAL LEDGERS UNTOUCHED`

## 1. Executive Summary, Scope Isolation & Challenge Fixes (`d2716a76...`)

- **Checkpoint / Preregistration / Execution Labels:** `CP113` / `ATT-113-B` / `ATT-113-C`
- **Protocol / Regime:** `PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V1` / `COAST_RANGE_NEARFLAT_2D_COUPLED_V1` — **Revised Track 1 ONLY** (`8` offline calls, `0` retries, estimated `~34–38 min` wall time). Track 2 (`CASE_D` / Hurricane Cliffs) is **100% dropped and NOT reopened**.
- **Engine Lock (`100%` Unmodified):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib` (`120,872 B`, SHA-256 `8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`), `inverse-pilot/terrain-fit-overnight/phase3_local_detail/release_src/engine/space_lem.cpp` (`101,718 B`, SHA-256 `1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), `90`-field `SimConfig` (`728 B` LP64), `14`-field `SimDiagnostics` (`104 B` LP64), `50` C++17 source checks.
- **Non-Retroactive Governance & Upstream Pinning:** Pins **`343` unique immutable upstream files across `25` groups (`140,563,279 B`, `23` predecessor directory checks)** — keeping `CP112` `5/6` (`0d740ac4...` & `3e5e9ca9...`), `CP111` `12/13` (`882951a2...`), `CP108-109` 41-trial Elder Creek (`c8d3ae58...`), and `CP113-A` (`01`/`02`/`03`/challenge `d2716a76...`) `100%` untouched. Writes strictly to separate `8`-row ledger `results/cp113_real_nearflat_coast_range_v1_ledger.csv` (`65` columns; schema bans `rmse_*`, `f1_*`, `rmF1_*`, `channel_f1_*`).

### All 6 Mandatory Fixes from `CP113A_INDEPENDENT_SCIENTIFIC_CHALLENGE.md` (`d2716a76...`)

| Fix | Defect Closed | Exact `ATT-113-B` Implementation |
|---|---|---|
| **Fix 1** | Track 2 scope mixing & geometry bugs | Dropped Track 2 completely; `CP113-B` runs Revised Track 1 ONLY (`8` calls, `0` retries, isolated ledger). |
| **Fix 2** | `2.36x` 2D colluvial shielding & `runoff_r` omission | Explicit `90`-field `SimConfig`: `runoff_r=1.0`, `m_exp=0.5`, `K_r=9.5e-6`, `K_s=2.85e-5` (`k_2D,eq ~ 130 m`), `U=5.0e-4`, `T=2.5 Myr` (`n=10000`, `dt=250 yr`), bracket `[KLO=6.5e-6, KHI=1.35e-5]`, all inactive fields zero-locked. |
| **Fix 3** | Trivial full-box `G5` & boundary distortion | Primary `G5` scored strictly on emergent closed catchments `M_EMERGENT_GE2` (`A >= 2.0 km^2`) with area-matched Relief gate `R_sub1 in [500, 920] m`, tightened `W_1`, and identical frozen operators on real DEM & simulation. |
| **Fix 4** | Metric-inspected neighbors mislabeled blind | `M_BASIN`/`M_HOLD` labeled `EXPOSED_DEV_ONLY_BENCHMARK`; `EC_SW_BASIN_A`/`EC_W_BASIN_B`/`EC_NEIGHBORS_AB` labeled `UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY`; mandatory banner stamped everywhere. |
| **Fix 5** | Zero-extra-call `CP113-D` video readiness | `T1-P1` captures `record_stride=25` -> `401` exact `float64` snapshots (`6.25 kyr` cadence) saved atomically from child to `results/cp113b_arm01_T1-P1_401snaps.npz` with `0.0 m` step-0 and terminal bit-identity verified in `G1`. |
| **Fix 6** | Complete MECE decision router | Exhaustive `2^7 = 128`-state 4-outcome MECE router (`ABORT_NUMERICAL_OR_SNAPSHOT_INVALIDITY`, `V1_COAST_RANGE_NEARFLAT_PASS`, `V2_BRACKET_OFFSET_ONLY`, `V3_FALSIFIED_OR_NUMERIC_FAIL`). |

## 2. Exact 8-Arm Controlled Offline Matrix (`ATT-113-C`, All `90` `SimConfig` Fields Frozen)

**Locked Shared Baseline Parameters (`BASE_TRACK1_SIM_CONFIG`, `90` fields):**
- **Grid & Time:** `nx=200, ny=200, dx=25.0, dy=25.0` (`5x5 km`), `duration_yr=2.5e6`, `n_steps=10000` (`dt=250.0 yr`; `T1-P1-DT`: `20000`, `dt=125.0 yr`), `outlet_mask=15`, `bc_mode=0`, `routing_mode=2`, `mfd_p=2.0`, `space_gs_iters=6`.
- **Target-Independent Near-Flat IC (ZERO `B0` / DEM Leakage):** Deterministic SHA-256 `PCG64` pink-noise ICs `s_1` (`099d2f5c6e43`), `s_2` (`b88d989c68f0`), `s_3` (`413eca076b90`) (`std=0.75 m`, `0.0 m` perimeter ring, `1,220` FFT modes, bit-identical to `CP110-112`), `init_H_override=None`, `z0=0.0, sx=0.0, sy=0.0, H0=0.0, noise_rms=0.0`.
- **Fluvial SPACE 1.0:** `runoff_r=1.0`, `m_exp=0.5`, `V_settle=0.5, H_star=0.5, phi=0.30, F_f=0.20, A_crit=0.0, omega_crit=0.0`.
- **Hillslope Roering (1999):** `D_hill=0.025` (`T1-NC-DLOW`: `0.002`), `S_crit=1.25, alpha_crit=0.92, diff_2d_iso=1, cliff_diff_enable=0, S_cliff=1.55, cliff_D_gamma=0.25`.
- **Tectonic & Inactive Zero-Locks:** `mech_id=5`, `uniform_U=5.0e-4` (`T1-NC-U0`: `0.0`), `lith_mode=0, lith_K_ratio=1.0, n_inflows=0, joint_amp=0.0, micro_rough_m=0.0, inflow_L_inf_m=0.0, sy_hw=0.0`, all remaining inactive fields explicitly `0`/`0.0`.

| Arm | `arm_id` | `arm_role` | Seed (`sha256[:12]`) | `K_r` / `K_s` (`yr^-1`) | `uniform_U` | `D_hill` | `n_steps` (`dt`) | `record_stride` (`snaps`) | `pcg_iter_cap` |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | `T1-P1` | `PRIMARY_BASELINE_S1_VIDEO` | `s_1` (`099d2f5c6e43`) | `9.50e-6 / 2.85e-5` | `5.0e-4` | `0.025` | `10000` (`250`) | `25` (`401`) | `9,600,000` |
| 2 | `T1-P2` | `PRIMARY_SEED_REPLICATE_S2` | `s_2` (`b88d989c68f0`) | `9.50e-6 / 2.85e-5` | `5.0e-4` | `0.025` | `10000` (`250`) | `0` (`0`) | `9,600,000` |
| 3 | `T1-P3` | `PRIMARY_SEED_REPLICATE_S3` | `s_3` (`413eca076b90`) | `9.50e-6 / 2.85e-5` | `5.0e-4` | `0.025` | `10000` (`250`) | `0` (`0`) | `9,600,000` |
| 4 | `T1-P1-DT` | `DT_HALF_CONVERGENCE_S1` | `s_1` (`099d2f5c6e43`) | `9.50e-6 / 2.85e-5` | `5.0e-4` | `0.025` | `20000` (`125`) | `0` (`0`) | `19,200,000` |
| 5 | `T1-KLO` | `PRIOR_BRACKET_STIFF_KLO` | `s_1` (`099d2f5c6e43`) | `6.50e-6 / 1.95e-5` | `5.0e-4` | `0.025` | `10000` (`250`) | `0` (`0`) | `9,600,000` |
| 6 | `T1-KHI` | `PRIOR_BRACKET_SOFT_KHI` | `s_1` (`099d2f5c6e43`) | `1.35e-5 / 4.05e-5` | `5.0e-4` | `0.025` | `10000` (`250`) | `0` (`0`) | `9,600,000` |
| 7 | `T1-NC-U0` | `NEGATIVE_CONTROL_ZERO_UPLIFT` | `s_1` (`099d2f5c6e43`) | `9.50e-6 / 2.85e-5` | `0.0` | `0.025` | `10000` (`250`) | `0` (`0`) | `9,600,000` |
| 8 | `T1-NC-DLOW` | `NEGATIVE_CONTROL_LOW_DIFFUSION` | `s_1` (`099d2f5c6e43`) | `9.50e-6 / 2.85e-5` | `5.0e-4` | `0.002` | `10000` (`250`) | `0` (`0`) | `9,600,000` |

### Execution Caps & Resource Budgets (`0` Retries)

| Cap | Locked Value |
|---|---:|
| `max_solver_calls` | `8` |
| `retries` | `0` |
| `per_call_wall_s` | `1200.0 s` |
| `total_wall_s` | `5400.0 s` |
| `results_storage_bytes` | `367,001,600 B` (`350 MiB`) |
| `png_bytes_each` | `3,670,016 B` (`3.5 MiB`) |

## 3. Frozen Real Coast Range Target Anchors (`att105d2_elder_creek_obsH_25m_frozen.npz`, `955ff7d6...`)

Precomputed using the **EXACT SAME frozen Python operators** scored on simulated emergent closed catchments (per-catchment `z_norm`, interior central-difference `|grad z|`, along-D8-receiver `S_d8 > 1e-4` for `k_sn(0.50)` on `A >= 0.10 km^2` and `theta` on `A >= 0.25 km^2`, in-mask `2*median(EDT)`). Loaded **strictly post-hoc AFTER all 8 solver child processes exit**!

| Target Mask | Pour `(r, c)` | Area (`km^2`) | `R` (`m`) | `p95-p05` (`m`) | `HI` | `s50` | `s90` | `Dd` | `2*EDT` (`m`) | `k_sn(0.50)` (`m`) | `theta` | Epistemic Label |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `M_BASIN` | `(220,45)` | `16.8956` | `864.16` | `642.89` | `0.4930` | `0.5007` | `0.7017` | `2.0065` | `291.5` | `123.19` | `0.4564` | `EXPOSED_DEV_ONLY_BENCHMARK` |
| `M_HOLD` | `(168,183),(176,154)` | `5.5950` | `724.66` | `507.34` | `0.5237` | `0.4912` | `0.7006` | `1.9061` | `300.0` | `125.17` | `0.2764` | `EXPOSED_DEV_ONLY_BENCHMARK` |
| `EC_SW_BASIN_A` | `(11,14)` | `7.5719` | `681.80` | `473.95` | `0.3976` | `0.4101` | `0.6138` | `1.9559` | `300.0` | `103.69` | `0.6613` | `UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY` |
| `EC_W_BASIN_B` | `(126,17)` | `3.2044` | `502.36` | `374.31` | `0.4273` | `0.3859` | `0.5647` | `1.9228` | `316.2` | `90.26` | `0.6739` | `UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY` |
| `EC_NEIGHBORS_AB` | `(11,14),(126,17)` | `10.7763` | `697.98` | `461.27` | `0.4064` | `0.4016` | `0.6019` | `1.9461` | `300.0` | `98.70` | `0.6403` | `UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY` |

## 4. Exact Locked `G1..G6` Gates (Emergent Closed Catchments `M_EMERGENT_GE2`, `A >= 2.0 km^2`)

| Gate | Scope | Exact Locked Criterion |
|---|---|---|
| **`G1`** | All `8/8` arms + `T1-P1` `401` snaps | All `8/8`: `rc=0`, `diag.ok=1`, finite, `ring_err==0.0`, `|eta-(R+H)|<=1e-10`, `rel_closure<=1e-11`, `pcg<cap`, `hard_frac==0.0`. `7` non-DLOW arms: `max_H<25.0 m`, `n_4nb_gt_Sc_eff<=39`. `T1-P1`: `snapshots_written==401`, atomic `cp113b_arm01_T1-P1_401snaps.npz` SHA verified, `0.0 m` step-0 & terminal parity vs `R0` & `out_eta`/`out_H`. Arms `2..8`: `snapshots_written==0`. |
| **`G2`** | `T1-P1..P3` & `T1-P1-DT` (`4/4`) | `E_grid_iso <= 1.45`, `flute_4_8_excess <= 2.00`, `beta_2D in [2.8, 4.6]`. |
| **`G3`** | `T1-P1-DT` vs `T1-P1` | Relative drift `<= 10.0%` across `6` emergent observables (`R_sub1_m`, `HI`, `s50`, `s90`, `Dd`, `k_sn_050`) AND self-distribution `W_1(z_norm) <= 0.03`, `W_1(slope) <= 0.03`. |
| **`G4`** | `T1-P1..P3` (`3/3`) | `n_emergent_ge2 >= 2` and `A_sub1 >= 3.0 km^2` on all `3/3` seeds, 3-seed sample `CV <= 10.0%` across `5` emergent observables (`R_sub1_m`, `HI`, `s50`, `Dd`, `k_sn_050`), AND all 3 pairwise interior `RMS(s_i, s_j) >= 30.0 m`. |
| **`G5`** | `T1-P1..P3` (`3/3` all pass) | On `M_EMERGENT_GE2`: `R_sub1 in [500, 920] m`, `p95-p05 in [380, 720] m`, `W_1(z_norm vs M_BASIN) <= 0.10`, `W_1(slope vs M_BASIN) <= 0.10`, `W_1(z_norm vs EC_NEIGHBORS_AB) <= 0.14`, `W_1(slope vs EC_NEIGHBORS_AB) <= 0.09`, `s50 in [0.36, 0.56]`, `s90 in [0.54, 0.82]`, `n_gt_1p25 == 0`, `Dd in [1.65, 2.35]`, `2*EDT in [230, 390] m`, `k_sn_050 in [85, 155] m`, `theta in [0.35, 0.65]`. |
| **`G6`** | `T1-NC-U0` & `T1-NC-DLOW` | `T1-NC-U0`: `relief_interior_m < 10.0 m` AND `W_1(slope_interior vs M_BASIN) > 0.35`. `T1-NC-DLOW`: violates AT LEAST ONE of `Dd > 2.60`, `s90 > 0.85`, `W_1(slope vs M_BASIN) > 0.14`, `E_grid_iso > 1.45`, or `n_4nb_gt_Sc_eff > 39`. |

## 5. Exact 4-Outcome `2^7 = 128`-State MECE Decision Table

`bracket_spans_G5` is `True` iff `[T1-KLO, T1-KHI]` spans (`min <= target <= max`) BOTH `M_BASIN` and `EC_SW_BASIN_A` on BOTH `R_sub1_m` and `k_sn_050_m`.

| MECE Branch | Verdict | Condition (`G1..G6, bracket_spans_G5`) | States (`128`) | Required Action |
|---|---|---|---:|---|
| `ABORT_NUMERICAL_OR_SNAPSHOT_INVALIDITY` | `ABORTED_INVALID` | `not G1` | `64` | Hard-abort; investigate numerical failure, mass closure, or T1-P1 401-snapshot parity defect. |
| `V1_COAST_RANGE_NEARFLAT_PASS` | `SUPPORTED` | `G1 and G2 and G3 and G4 and G5 and G6` | `2` | Certify Track 1 real Coast Range emergent-basin match (DEV_ONLY), proceed to CP113-D staged 3D video from 401 snaps, and prepare PERM_1 for blind flat-strata watershed. |
| `V2_BRACKET_OFFSET_ONLY` | `BRACKET_OFFSET_ONLY` | `G1 and G2 and G3 and G4 and (not G5) and G6 and bracket_spans_G5` | `1` | Publish honest 2D-coupled erodibility offset diagnostic without post-hoc refitting; render epistemically labeled Track 1 video showing exact residual mismatch. |
| `V3_FALSIFIED_OR_NUMERIC_FAIL` | `FALSIFIED` | `G1 and not (V1 or V2)` | `61` | Hard stop; no reproduction claim; emit full physics & hygiene autopsy. |

## 6. Outputs, Causal Isolation & Fail-Closed Review Guard

- **Expected PNGs (`10` files, each `<= 3.5 MiB`, `0o644`):** `cp113b_arm01_T1-P1_plate.png`, `cp113b_arm02_T1-P2_plate.png`, `cp113b_arm03_T1-P3_plate.png`, `cp113b_arm04_T1-P1-DT_plate.png`, `cp113b_arm05_T1-KLO_plate.png`, `cp113b_arm06_T1-KHI_plate.png`, `cp113b_arm07_T1-NC-U0_plate.png`, `cp113b_arm08_T1-NC-DLOW_plate.png`, `cp113b_coast_range_nearflat_summary.png`, `cp113_real_nearflat_simple_chart.png`.
- **Separate Ledger & Archives:** `results/cp113_real_nearflat_coast_range_v1_ledger.csv` (`8` rows x `65` cols), `results/cp113b_failures.csv`, `results/cp113b_run_summary.json`, `8` terminal compressed float64 `.npz` files, and `results/cp113b_arm01_T1-P1_401snaps.npz` (`401` exact `float64` snapshots).
- **Fail-Closed Review Guard:** `execute` refuses unless `results/` is absent, `--require-manifest-sha256` matches `cp113b_readiness_manifest.json` + all `4` package files + all `343` upstream pins, and `--require-review-sha256` matches `V103B_CP113B_INDEPENDENT_READINESS_REVIEW.md` containing strictly one standalone `VERDICT: CLEAR_V103B_CP113B_READY_FOR_LIMITED_RUN` (rejecting `VERDICT: HOLD_V103B_CP113B_READINESS` and all `30` prior verdict tokens including all `28` `V98..V102B-R2` tokens + `CERTIFIED_V102B_R2_CP112C_OUTCOME` + `REVISE_CP113A_BEFORE_PREREGISTRATION`).
- **Causal & AST Firewall:** Single `ctypes.CDLL` strictly inside `_solver_child_main`; single `np.load` strictly inside `_load_frozen_real_targets_readonly` (called strictly in Phase 2 AFTER all `8` solver child processes have exited); `0` solver-side references to `att105d2`/`obsH_25m`; `0` predecessor imports; `0` forbidden RMSE/F1 CSV columns.

### Claim Limits

- `SEPARATE PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V1 (TARGET-INDEPENDENT NEAR-FLAT IC, ZERO B0 LEAKAGE) — ELDER CREEK ROI DEV_ONLY (M_BASIN EXPOSED + UNSIMULATED ADJACENT EC_SW_BASIN_A/B METRIC-INSPECTED IN DESIGN, NOT ZERO-PEEK BLIND) — NO POINTWISE RMSE/F1 — CP112 5/6 & CP111 12/13 & CP108-109 41-TRIAL LEDGERS UNTOUCHED`
- True untouched blind cross-regime validation and real flat-lying sedimentary layered-strata watershed validation remain strictly reserved for future authorized `PERM_1..PERM_3` intake.
