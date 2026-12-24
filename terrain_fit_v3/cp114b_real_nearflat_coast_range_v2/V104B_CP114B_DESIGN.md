# CP114 / ATT-114-B Preregistration & Readiness Design (`PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V2`)

**Mandatory Epistemic & Separate-Protocol Banner (`F4`):**
`SEPARATE PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V2 (TARGET-INDEPENDENT NEAR-FLAT IC, ZERO B0 LEAKAGE) — ELDER CREEK ROI DEV_ONLY (M_BASIN EXPOSED + UNSIMULATED ADJACENT EC_SW_BASIN_A/B METRIC-INSPECTED IN DESIGN, NOT ZERO-PEEK BLIND) — STATIC_BEDROCK_HETEROGENEITY_PROXY (joint_amp=0.22, NOT DYNAMIC FRACTURES OR MAPPED YAGER STRUCTURE) + MANDATORY J=0 ABLATION — ALL 46 CP113-B GATES UNCHANGED — CP113-C/CP112/CP111/CP108 LEDGERS UNTOUCHED`

## 1. Executive Summary, Scope Isolation & Challenge Fixes (`1b183678...` + `7d0ffa74...`)

- **Checkpoint / Preregistration / Execution Labels:** `CP114` / `ATT-114-B` / `ATT-114-C`
- **Protocol / Regime:** `PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V2` / `COAST_RANGE_NEARFLAT_2D_COUPLED_V2_RMID` — calibrated `240x240` (`6.0 x 6.0 km`) Coast Range V2 physics pivot (`9` offline calls, `0` retries, estimated `~48–58 min` wall time, hard `5,400 s` cap). Zero threshold relaxation: canonical JSON of all **`46/46` `CP113-B` `G1..G6` thresholds** (`04804677...`) and the **`128`-state 4-outcome MECE router** remain `100%` unchanged!
- **Engine Lock (`100%` Unmodified):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib` (`120,872 B`, SHA-256 `8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`), `inverse-pilot/terrain-fit-overnight/phase3_local_detail/release_src/engine/space_lem.cpp` (`101,718 B`, SHA-256 `1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), `90`-field `SimConfig` (`728 B` LP64), `14`-field `SimDiagnostics` (`104 B` LP64), `58` C++17 source checks (adding `joint_mult` `L553–605`, `pow(Qc, m_exp)` `L1486`, `f_trap` `L1487`, and Roering `q_out` `L1718`).
- **Non-Retroactive Governance & Upstream Pinning:** Pins **`388` unique immutable upstream files across `28` groups (`315,125,746 B`, `28` predecessor directory checks)** — keeping `CP113-B/C` (`66d7a769...` & `61548326...`), approved `CP113-D` video/chart, `CP112` `5/6` (`0d740ac4...` & `3e5e9ca9...`), `CP111` `12/13` (`882951a2...`), `CP108-109` 41-trial Elder Creek (`c8d3ae58...`), and all `4` `CP114-A` files (`b2112a19...`, `1b183678...`, `7d0ffa74...`, `fe37020d...`) `100%` untouched. Writes strictly to separate `9`-row ledger `results/cp114_real_nearflat_coast_range_v2_ledger.csv` (`66` columns, adding `joint_amp`; schema strictly bans `rmse_*`, `f1_*`, `rmF1_*`, `channel_f1_*`).

### All 4 Challenge Blockers (`B1–B4`) & 5 Notes (`N1–N5`) Locked Verbatim

| Item | Defect Closed | Exact `ATT-114-B` Implementation |
|---|---|---|
| **`B1`** | `240x240` `R_MID` parameter lock & unverified `m_exp != 0.5` | Exact calibrated `R_MID` on `240x240`: `m_exp=0.43`, `K_r=4.5e-5`, `K_s=8.10e-5` (`1.80x`), `V_settle=0.85`, `D_hill=0.026`, `S_crit=0.89`, `U=6.0e-4`, `runoff_r=1.0`; C++ `L1486` `pow(Qc, m_exp)` verified; all `90/90` fields frozen. |
| **`B2`** | Unablated `joint_amp=0.35` anisotropy & fracture mislabeling | Capped `joint_amp=0.22` (`angle=27 deg`, `lambda=260 m`, `seed=101`) labeled strictly `STATIC_BEDROCK_HETEROGENEITY_PROXY` (NOT dynamic fractures or mapped Yager structure), precomputed `joint_mult` stats frozen in `SPEC.json`, PLUS mandatory Arm 9 `T2-ABL-J0` (`joint_amp=0.0`, `s_1`) with paired deltas in `protocol_evaluation["ablation_J0_detail"]`. |
| **`B3`** | `T=1.5 Myr` transient under-convergence & asymmetric bracket | Extended `T=2.0 Myr` (`n_steps=8000`, `dt=250 yr`, `U*T=1,200 m`; `T2-P1-DT`: `n=16000`, `dt=125 yr`), `T2-P1` `record_stride=20` (`401` exact `float64` snaps at `5.0 kyr` cadence -> `cp114b_arm01_T2-P1_401snaps.npz`), and symmetric `[0.65x, 1.35x]` `K_r` bracket (`T2-KLO`/`T2-KHI`). |
| **`B4`** | `S_crit=0.84` tight `G1` margin on `T2-KLO` & C++ audit gaps | Raised `S_crit=0.89` (`S_c_eff=0.8188`, `99.9%+` clean `G1` margin across all `8` non-DLOW arms incl. `T2-KLO` & `T2-ABL-J0`) + exact `58`-line C++ verification & `compute_joint_mult_exact` mirror. |
| **`N1–N5`** | `D_hill` NC trigger, `450 MiB` cap, `5,400 s` wall, `1,748` IC modes, `None->NaN` bar fix | `T2-NC-DLOW` lowered to `D_hill=0.0010` (`N1`); `results_storage_bytes=471,859,200 B` (`450 MiB`, `N2`); realistic `48–58 min` estimate & `5,400 s` cap (`N3`); `240x240` `PINK_IC_EXPECTED_MODES=1,748` (`N4`); `CP113-B` review `N1` `_safe_float` (`None->np.nan`) bar fix + `46/46` unchanged thresholds (`N5`). |

## 2. Exact 9-Arm Controlled Offline Matrix (`ATT-114-C`, All `90` `SimConfig` Fields Frozen)

**Locked Shared Baseline Parameters (`BASE_V2_RMID_SIM_CONFIG`, `90` fields):**
- **Grid & Time:** `nx=240, ny=240, dx=25.0, dy=25.0` (`6.0 x 6.0 km`, `56,644` interior cells = `35.4025 km^2`), `duration_yr=2.0e6`, `n_steps=8000` (`dt=250.0 yr`; `T2-P1-DT`: `16000`, `dt=125.0 yr`), `outlet_mask=15`, `bc_mode=0`, `routing_mode=2`, `mfd_p=2.0`, `space_gs_iters=6`.
- **Target-Independent Near-Flat IC (ZERO `B0` / DEM Leakage):** Deterministic SHA-256 `PCG64` `240x240` pink-noise ICs `s_1` (`2d334e030bb4`), `s_2` (`51a1ff333015`), `s_3` (`acf0a9c1d787`) (`std=0.75 m`, `0.0 m` perimeter ring, `1,748` FFT modes, `iso_band in [0.85, 1.15]`), `init_H_override=None`, `z0=0.0, sx=0.0, sy=0.0, H0=0.0, noise_rms=0.0`.
- **Fluvial SPACE 1.0 (`R_MID`):** `runoff_r=1.0`, `m_exp=0.43`, `K_r=4.5e-5`, `K_s=8.10e-5` (`1.80x K_r`), `V_settle=0.85, H_star=0.50, phi=0.30, F_f=0.20, A_crit=0.0, omega_crit=0.0`.
- **Hillslope Roering (1999):** `D_hill=0.026` (`T2-NC-DLOW`: `0.0010`), `S_crit=0.89, alpha_crit=0.92, diff_2d_iso=1, cliff_diff_enable=0, S_cliff=1.55, cliff_D_gamma=0.25`.
- **Tectonic, Static Proxy & Inactive Zero-Locks:** `mech_id=5`, `uniform_U=6.0e-4` (`T2-NC-U0`: `0.0`), `lith_mode=0, lith_K_ratio=1.0, n_inflows=0, joint_amp=0.22` (`T2-ABL-J0`: `0.0`), `joint_angle_deg=27.0, joint_lambda_m=260.0, joint_seed=101, micro_rough_m=0.0, inflow_L_inf_m=0.0, sy_hw=0.0`, all remaining inactive fields explicitly `0`/`0.0`.

| Arm | `arm_id` | `arm_role` | Seed (`sha256[:12]`) | `K_r` / `K_s` (`yr^-1`) | `uniform_U` | `D_hill` | `joint_amp` | `n_steps` (`dt`) | `stride` (`snaps`) | `pcg_iter_cap` |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `T2-P1` | `PRIMARY_RMID_S1_VIDEO` | `s_1` (`2d334e030bb4`) | `4.500e-5 / 8.100e-5` | `6.0e-4` | `0.0260` | `0.22` | `8000` (`250`) | `20` (`401`) | `7,680,000` |
| 2 | `T2-P2` | `PRIMARY_SEED_REPLICATE_S2` | `s_2` (`51a1ff333015`) | `4.500e-5 / 8.100e-5` | `6.0e-4` | `0.0260` | `0.22` | `8000` (`250`) | `0` (`0`) | `7,680,000` |
| 3 | `T2-P3` | `PRIMARY_SEED_REPLICATE_S3` | `s_3` (`acf0a9c1d787`) | `4.500e-5 / 8.100e-5` | `6.0e-4` | `0.0260` | `0.22` | `8000` (`250`) | `0` (`0`) | `7,680,000` |
| 4 | `T2-P1-DT` | `DT_HALF_CONVERGENCE_S1` | `s_1` (`2d334e030bb4`) | `4.500e-5 / 8.100e-5` | `6.0e-4` | `0.0260` | `0.22` | `16000` (`125`) | `0` (`0`) | `15,360,000` |
| 5 | `T2-KLO` | `PRIOR_BRACKET_STIFF_KLO` | `s_1` (`2d334e030bb4`) | `2.925e-5 / 5.265e-5` | `6.0e-4` | `0.0260` | `0.22` | `8000` (`250`) | `0` (`0`) | `7,680,000` |
| 6 | `T2-KHI` | `PRIOR_BRACKET_SOFT_KHI` | `s_1` (`2d334e030bb4`) | `6.075e-5 / 1.0935e-4` | `6.0e-4` | `0.0260` | `0.22` | `8000` (`250`) | `0` (`0`) | `7,680,000` |
| 7 | `T2-NC-U0` | `NEGATIVE_CONTROL_ZERO_UPLIFT` | `s_1` (`2d334e030bb4`) | `4.500e-5 / 8.100e-5` | `0.0` | `0.0260` | `0.22` | `8000` (`250`) | `0` (`0`) | `7,680,000` |
| 8 | `T2-NC-DLOW` | `NEGATIVE_CONTROL_LOW_DIFFUSION` | `s_1` (`2d334e030bb4`) | `4.500e-5 / 8.100e-5` | `6.0e-4` | `0.0010` | `0.22` | `8000` (`250`) | `0` (`0`) | `7,680,000` |
| 9 | `T2-ABL-J0` | `MANDATORY_J0_HETEROGENEITY_ABLATION` | `s_1` (`2d334e030bb4`) | `4.500e-5 / 8.100e-5` | `6.0e-4` | `0.0260` | `0.00` | `8000` (`250`) | `0` (`0`) | `7,680,000` |

### Precomputed Frozen `STATIC_BEDROCK_HETEROGENEITY_PROXY` Diagnostics (`space_lem.cpp L553–607`, `240x240`)

| Field (`amp=0.22, angle=27 deg, lambda=260 m, seed=101`) | Exact Frozen Value | Disclosure |
|---|---:|---|
| `min` / `p05` / `p50` / `p95` / `max` | `0.3169 / 0.6813 / 0.9761 / 1.4030 / 2.7211` | `max/min = 8.5861x`, `p95/p05 = 2.0593x` |
| `mean(joint_mult)` / `E[1 / joint_mult]` | `1.000000 / 1.049616` | Exact unit mean; `+4.96%` Jensen rock-slope uplift |
| `E_grid_iso(joint_mult)` | `0.200449` | `27/117 deg` anti-grid harmonic alignment |
| `sha256` (`float64` `240x240` bytes) | `ddb32500cec1...` | Identically `1.0` on Arm 9 `T2-ABL-J0` (`joint_amp=0.0`) |

Paired ablation deltas (`T2-P1` minus `T2-ABL-J0`) recorded verbatim in `protocol_evaluation["ablation_J0_detail"]` and plotted on the summary & simple charts: `delta_R_sub1_m`, `delta_p95_minus_p05_m`, `delta_s50`, `delta_s90`, `delta_s90_s50`, `delta_W1_MB`, `delta_W1_AB`, `delta_k_sn`, `delta_theta`, `delta_E_grid_iso`, `delta_beta_2D`.

### Execution Caps & Resource Budgets (`0` Retries)

| Cap | Locked Value |
|---|---:|
| `max_solver_calls` | `9` |
| `retries` | `0` |
| `per_call_wall_s` | `1200.0 s` |
| `total_wall_s` | `5400.0 s` |
| `results_storage_bytes` | `471,859,200 B` (`450 MiB`) |
| `png_bytes_each` | `3,670,016 B` (`3.5 MiB`) |

## 3. Frozen Real Coast Range Target Anchors (`att105d2_elder_creek_obsH_25m_frozen.npz`, `955ff7d6...`)

Precomputed using the **EXACT SAME frozen Python operators** scored on simulated emergent closed catchments (`M_EMERGENT_GE2`, `A >= 2.0 km^2`). Loaded **strictly post-hoc in Phase 2 AFTER all `9` solver child processes exit**!

| Target Mask | Pour `(r, c)` | Area (`km^2`) | `R` (`m`) | `p95-p05` (`m`) | `HI` | `s50` | `s90` | `Dd` | `2*EDT` (`m`) | `k_sn(0.50)` (`m`) | `theta` | Epistemic Label |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `M_BASIN` | `(220,45)` | `16.8956` | `864.16` | `642.89` | `0.4930` | `0.5007` | `0.7017` | `2.0065` | `291.5` | `123.19` | `0.4564` | `EXPOSED_DEV_ONLY_BENCHMARK` |
| `M_HOLD` | `(168,183),(176,154)` | `5.5950` | `724.66` | `507.34` | `0.5237` | `0.4912` | `0.7006` | `1.9061` | `300.0` | `125.17` | `0.2764` | `EXPOSED_DEV_ONLY_BENCHMARK` |
| `EC_SW_BASIN_A` | `(11,14)` | `7.5719` | `681.80` | `473.95` | `0.3976` | `0.4101` | `0.6138` | `1.9559` | `300.0` | `103.69` | `0.6613` | `UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY` |
| `EC_W_BASIN_B` | `(126,17)` | `3.2044` | `502.36` | `374.31` | `0.4273` | `0.3859` | `0.5647` | `1.9228` | `316.2` | `90.26` | `0.6739` | `UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY` |
| `EC_NEIGHBORS_AB` | `(11,14),(126,17)` | `10.7763` | `697.98` | `461.27` | `0.4064` | `0.4016` | `0.6019` | `1.9461` | `300.0` | `98.70` | `0.6403` | `UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY` |

## 4. Exact Locked `G1..G6` Gates (All `46/46` `CP113-B` Thresholds `100%` Unchanged!)

| Gate | Scope | Exact Locked Criterion (Canonical JSON `==` `FROZEN_V103B_CP113B_SPEC.json` `04804677...`) |
|---|---|---|
| **`G1`** | All `9/9` arms + `T2-P1` `401` snaps | All `9/9`: `rc=0`, `diag.ok=1`, finite, `ring_err==0.0`, `|eta-(R+H)|<=1e-10`, `rel_closure<=1e-11`, `pcg<cap`, `hard_frac==0.0`. `8` non-DLOW arms (incl. `T2-ABL-J0`): `max_H<25.0 m`, `n_4nb_gt_Sc_eff<=39`. `T2-P1`: `snapshots_written==401`, atomic `cp114b_arm01_T2-P1_401snaps.npz` SHA verified, `0.0 m` step-0 & terminal parity vs `R0` & `out_eta`/`out_H`. Arms `2..9`: `snapshots_written==0`. |
| **`G2`** | `T2-P1..P3` & `T2-P1-DT` (`4/4`) | `E_grid_iso <= 1.45`, `flute_4_8_excess <= 2.00`, `beta_2D in [2.8, 4.6]`. |
| **`G3`** | `T2-P1-DT` vs `T2-P1` | Relative drift `<= 10.0%` across `6` emergent observables (`R_sub1_m`, `HI`, `s50`, `s90`, `Dd`, `k_sn_050`) AND self-distribution `W_1(z_norm) <= 0.03`, `W_1(slope) <= 0.03`. |
| **`G4`** | `T2-P1..P3` (`3/3`) | `n_emergent_ge2 >= 2` and `A_sub1 >= 3.0 km^2` on all `3/3` seeds, 3-seed sample `CV <= 10.0%` across `5` emergent observables (`R_sub1_m`, `HI`, `s50`, `Dd`, `k_sn_050`), AND all 3 pairwise interior `RMS(s_i, s_j) >= 30.0 m`. |
| **`G5`** | `T2-P1..P3` (`3/3` all pass) | On `M_EMERGENT_GE2`: `R_sub1 in [500, 920] m`, `p95-p05 in [380, 720] m`, `W_1(z_norm vs M_BASIN) <= 0.10`, `W_1(slope vs M_BASIN) <= 0.10`, `W_1(z_norm vs EC_NEIGHBORS_AB) <= 0.14`, `W_1(slope vs EC_NEIGHBORS_AB) <= 0.09`, `s50 in [0.36, 0.56]`, `s90 in [0.54, 0.82]`, `n_gt_1p25 == 0`, `Dd in [1.65, 2.35]`, `2*EDT in [230, 390] m`, `k_sn_050 in [85, 155] m`, `theta in [0.35, 0.65]`. |
| **`G6`** | `T2-NC-U0` & `T2-NC-DLOW` | `T2-NC-U0`: `relief_interior_m < 10.0 m` AND `W_1(slope_interior vs M_BASIN) > 0.35`. `T2-NC-DLOW`: violates AT LEAST ONE of `Dd > 2.60`, `s90 > 0.85`, `W_1(slope vs M_BASIN) > 0.14`, `E_grid_iso > 1.45`, or `n_4nb_gt_Sc_eff > 39`. |

## 5. Exact 4-Outcome `2^7 = 128`-State MECE Decision Table

`bracket_spans_G5` is `True` iff `[T2-KLO, T2-KHI]` spans (`min <= target <= max`) BOTH `M_BASIN` and `EC_SW_BASIN_A` on BOTH `R_sub1_m` and `k_sn_050_m`.

| MECE Branch | Verdict | Condition (`G1..G6, bracket_spans_G5`) | States (`128`) | Required Action |
|---|---|---|---:|---|
| `ABORT_NUMERICAL_OR_SNAPSHOT_INVALIDITY` | `ABORTED_INVALID` | `not G1` | `64` | Hard-abort; investigate numerical failure, mass closure, `S_crit=0.89` steep-cell breach, or `T2-P1` 401-snapshot parity defect. |
| `V1_COAST_RANGE_NEARFLAT_PASS` | `SUPPORTED` | `G1 and G2 and G3 and G4 and G5 and G6` | `2` | Certify V2 `R_MID` real Coast Range emergent-basin reproduction (DEV_ONLY, disclosing paired `T2-ABL-J0` proxy delta), render `CP114-D` 3D video from `401` snaps, and prepare `PERM_1` blind intake. |
| `V2_BRACKET_OFFSET_ONLY` | `BRACKET_OFFSET_ONLY` | `G1 and G2 and G3 and G4 and (not G5) and G6 and bracket_spans_G5` | `1` | Publish honest V2 2D-coupled erodibility offset diagnostic + paired `T2-ABL-J0` ablation without post-hoc refitting. |
| `V3_FALSIFIED_OR_NUMERIC_FAIL` | `FALSIFIED` | `G1 and not (V1 or V2)` | `61` | Hard stop; no reproduction claim; emit full physics, `T2-ABL-J0` ablation & hygiene autopsy. |

## 6. Outputs, Causal Isolation & Fail-Closed Review Guard

- **Expected PNGs (`11` files, each `<= 3.5 MiB`, `0o644`):** `cp114b_arm01_T2-P1_plate.png`, `cp114b_arm02_T2-P2_plate.png`, `cp114b_arm03_T2-P3_plate.png`, `cp114b_arm04_T2-P1-DT_plate.png`, `cp114b_arm05_T2-KLO_plate.png`, `cp114b_arm06_T2-KHI_plate.png`, `cp114b_arm07_T2-NC-U0_plate.png`, `cp114b_arm08_T2-NC-DLOW_plate.png`, `cp114b_arm09_T2-ABL-J0_plate.png`, `cp114b_coast_range_v2_summary.png`, `cp114_real_nearflat_v2_simple_chart.png`.
- **Separate Ledger & Archives:** `results/cp114_real_nearflat_coast_range_v2_ledger.csv` (`9` rows x `66` cols), `results/cp114b_failures.csv`, `results/cp114b_run_summary.json`, `9` terminal compressed `float64` `.npz` files, and `results/cp114b_arm01_T2-P1_401snaps.npz` (`401` exact `float64` snapshots, `240x240`, `5.0 kyr` cadence).
- **Fail-Closed Review Guard:** `execute` refuses unless `results/` is absent, `--require-manifest-sha256` matches `cp114b_readiness_manifest.json` + all `4` package files + all `388` upstream pins, and `--require-review-sha256` matches `V104B_CP114B_INDEPENDENT_READINESS_REVIEW.md` containing strictly one standalone `VERDICT: CLEAR_V104B_CP114B_READY_FOR_LIMITED_RUN` (rejecting `VERDICT: HOLD_V104B_CP114B_READINESS` and all `36` prior verdict tokens including `CLEAR_V103B_CP113B_READY_FOR_LIMITED_RUN`, `HOLD_V103B_CP113B_READINESS`, `CERTIFIED_V103B_CP113C_OUTCOME`, `APPROVE_CP113D_T1P1_3D_FORMATION_MP4`, `APPROVE_CP113D_SIMPLE_W1_SLOPE_LINE_CHART_R2`, and `REVISE_CP114A_BEFORE_PREREGISTRATION`).
- **Causal & AST Firewall:** Single `ctypes.CDLL` strictly inside `_solver_child_main`; single `np.load` strictly inside `_load_frozen_real_targets_readonly` (called strictly in Phase 2 AFTER all `9` solver child processes have exited); `0` solver-side references to `att105d2`/`obsH_25m`; `0` predecessor imports; `0` forbidden RMSE/F1 CSV columns; `CP113-B` review `N1` `None->np.nan` bar coercion fixed.

### Claim Limits

- `SEPARATE PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V2 (TARGET-INDEPENDENT NEAR-FLAT IC, ZERO B0 LEAKAGE) — ELDER CREEK ROI DEV_ONLY (M_BASIN EXPOSED + UNSIMULATED ADJACENT EC_SW_BASIN_A/B METRIC-INSPECTED IN DESIGN, NOT ZERO-PEEK BLIND) — STATIC_BEDROCK_HETEROGENEITY_PROXY (joint_amp=0.22, NOT DYNAMIC FRACTURES OR MAPPED YAGER STRUCTURE) + MANDATORY J=0 ABLATION — ALL 46 CP113-B GATES UNCHANGED — CP113-C/CP112/CP111/CP108 LEDGERS UNTOUCHED`
- `joint_amp=0.22` is strictly a static Eulerian bedrock heterogeneity proxy (not dynamic fractures or mapped Elder Creek Yager Terrane structure); true zero-peek blind validation remains strictly reserved for future authorized `PERM_1..PERM_3` intake.
