# CP112 / ATT-112-B-R2 Preregistration & Readiness Design (`PROTOCOL_NC1_CLOSURE_V1`)

**Mandatory Non-Retroactive Separate-Protocol Banner (`F4`):**
`SEPARATE FOLLOW-UP PROTOCOL_NC1_CLOSURE_V1 (UNIFORM-ROCK NULL CLOSURE, w_virt=0) — CP111 ATT-111-C 12/13 NEGATIVE RESULT RETAINED UNCHANGED — NOT A REAL-SITE FIT OR RMSE BENCHMARK`

## 1. Executive Summary, R1 HOLD Remediation & Immutable Audit Trail

- **Checkpoint / Preregistration / Execution Labels:** `CP112` / `ATT-112-B-R2` / `ATT-112-C`
- **Protocol / Regime:** `PROTOCOL_NC1_CLOSURE_V1` / `FIX_D_A3_NC1_CLOSURE_V1` (`100%` identical physics, 4 arms, frozen anchors, unweakened `C1..C6` gates, `64`-state MECE, and 61-column separate ledger as R1)
- **R1 Immutability:** Sibling R1 directory `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_nc1_closure_followup` (`6` files, including independent HOLD review `V102B_CP112B_INDEPENDENT_READINESS_REVIEW.md`, SHA-256 `14e48c24ce2385620cf39d5fa64d3070543c11ba480f15fab471c05b158fdbe4`) is preserved `100%` untouched and pinned as group `23` (`319` unique upstream files across `23` groups, `131,935,350 B`, `21` predecessor directory checks).
- **Engine Lock (`100%` Unmodified):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib` (`120,872 B`, SHA-256 `8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`), `inverse-pilot/terrain-fit-overnight/phase3_local_detail/release_src/engine/space_lem.cpp` (`101,718 B`, SHA-256 `1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), `90`-field `SimConfig` (`728 B` LP64), `14`-field `SimDiagnostics` (`104 B` LP64), `60` C++17 source checks.
- **Non-Retroactive Governance:** `CP111 / ATT-111-C` (`12/13`, `FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION`) remains permanently untouched in `cp110_flat_strata_benchmark_trend.csv` (`882951a29172f667...`). Writes strictly to separate 4-row ledger `results/cp112_nc1_closure_ledger.csv` (`61` columns, `0` `rmse_*`/`f1_*`/`rmF1_*` columns); never opens or modifies the 41-trial Elder Creek CSV (`c8d3ae5879ec4c09...`).

### Remediation Register vs R1 HOLD (`14e48c24...`)

| ID | Severity | Exact R2 Fix Verified Offline |
|---|---|---|
| **`BLK-01`** | CRITICAL BLOCKER | Normalized msg['ok'] in run_solver_in_child AND added explicit multi-layer validation (timeout/error/rc/diag.ok/ok/array presence/shape/finiteness) in _unpack_solver_arrays_2d + execute_arms. |
| **`BLK-02`** | CRITICAL BLOCKER | Explicit 1D (40000,) -> 2D (200, 200) contiguous float64 reshape in _unpack_solver_arrays_2d; verified end-to-end via spawned-child 1D mock-target regression tests (positive & negative). |
| `NOTE-01` | Polish / Hygiene | Added import getpass so privacy_tokens() genuinely scans active username. |
| `NOTE-02` | Polish / Hygiene | Removed duplicate shadowed definitions of PF_EPS, D8_DIRS, SQRT2, _UUID_RE, _EMAIL_RE and updated stale comments to exact 61 cols / 319 pins / 23 groups. |
| `NOTE-03` | Polish / Hygiene | Replaced float('nan') with None on non-finite ring_err/eta_rh_err paths and removed duplicate trailing newline after dumps_strict(). |
| `NOTE-04` | Polish / Hygiene | Rendered Panel 4 bottom-right metric badge on ax2 (zorder=10, alpha=0.95) above red k_sn(s). |
| `NOTE-05` | Polish / Hygiene | Added dynamic y-headroom on Panel 3/5 of simple chart and Panel 5 of summary chart, and moved Panel 1 NC-1 pill to centered (0.50, 0.425) away from x=3. |

## 2. Exact 4-Arm Bounded Offline Matrix (`ATT-112-C`, Locked `FIX-D / A3` `NC-1` Physics)

All `90` `SimConfig` fields on `NC-1_s1..s3` match `ATT-111-B` `NC-1` verbatim (`lith_mode = 0`, `lith_K_ratio = 1.0`, `K_r = 1.2e-5`, `K_s = 3.6e-5`, `V_settle = 0.5`, `D_hill = 0.040`, `lith_trans_w = 25.0`, `W_tot = 400.0`, `mech_id = 6`, `range_asym = 0.60`, `S_crit = 1.25`, `S_cliff = 1.55`, `cliff_diff_enable = 1`, `cliff_D_gamma = 0.25`, `routing_mode = 2`, `mfd_p = 2.0`, `omega_crit = 0.0`, `A_crit = 0.0`, `200x200`, `dx = 25 m`, `duration_yr = 1,000,000.0`); `NC-1_DT` changes solely `n_steps: 4000 -> 8000` (`dt = 125.0 yr`).

| Trial | `arm_id` | `arm_role` | Seed (`sha256[:12]`) | `dt` (`yr`) | `n_steps` | `pcg_iter_cap` | Paired `ATT-111-C` Anchor | `hf_ref` | `FS R_slope` (`orig / sym`) | `FS HI` | Parity / Unseen |
|---:|---|---|---|---:|---:|---:|---|---:|---|---:|---|
| 1 | `NC-1_s1` | `NC1_PARITY_ANCHOR_S1` | `s_1` (`099d2f5c6e43`) | `250.0` | `4000` | `3,840,000` | `FS-P1` | `0.470921` | `1.5427 / 1.5183` | `0.5390` | 0.0 m bit-parity vs `5a1d7e9c` |
| 2 | `NC-1_s2` | `NC1_SEED_REPLICATE_S2` | `s_2` (`b88d989c68f0`) | `250.0` | `4000` | `3,840,000` | `FS-P2` | `0.459698` | `1.5827 / 1.5661` | `0.5353` | Unseen solver run |
| 3 | `NC-1_s3` | `NC1_SEED_REPLICATE_S3` | `s_3` (`413eca076b90`) | `250.0` | `4000` | `3,840,000` | `FS-P3` | `0.464621` | `1.6209 / 1.5952` | `0.5362` | Unseen solver run |
| 4 | `NC-1_DT` | `NC1_DT_SENSITIVITY_S1` | `s_1` (`099d2f5c6e43`) | `125.0` | `8000` | `7,680,000` | `FS-DT` | `0.474696` | `1.5255 / 1.5105` | `0.5404` | Unseen solver run |

### Execution Caps & Resource Budgets (`0` Retries)

| Cap | Locked Value |
|---|---:|
| `max_solver_calls` | `4` |
| `retries` | `0` |
| `per_call_wall_s` | `600.0 s` |
| `total_wall_s` | `1800.0 s` |
| `results_storage_bytes` | `20,971,520 B` (`20 MiB`) |
| `png_bytes_each` | `3,670,016 B` (`3.5 MiB`) |

## 3. Exact `w_virt = 0` Physics, Continuous-`eta` Interpolation & Frozen `ATT-111-C` Anchors

| Frozen `ATT-111-C` Anchor | `hf` | `Relief (m)` | `HI` | `R_slope (orig)` | `R_slope (sym m>=0.5)` | `R_ksn (orig)` | `R_ksn (sym m>=0.5)` | `eta(chi) R^2 (med / max)` | `E_grid_iso` |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| `FS-P1` | `0.470921` | `484.98` | `0.5390` | `1.5427` | `1.5183` | `1.6801` | `1.6801` | `0.9252 / 0.9468` | `1.0925` |
| `FS-P2` | `0.459698` | `484.55` | `0.5353` | `1.5827` | `1.5661` | `1.8514` | `1.8514` | `0.9387 / 0.9482` | `1.1252` |
| `FS-P3` | `0.464621` | `485.37` | `0.5362` | `1.6209` | `1.5952` | `1.5681` | `1.8311` | `0.9330 / 0.9664` | `1.1208` |
| `FS-DT` | `0.474696` | `485.15` | `0.5404` | `1.5255` | `1.5105` | `1.7518` | `1.7518` | `0.9245 / 0.9473` | `1.0685` |

## 4. Exact Unweakened `C1..C6` Gate Table (Zero Threshold Weakening vs `V1-V3`)

| Gate | Scope | Exact Locked Criterion |
|---|---|---|
| **`C1`** | All `4/4` arms + `NC-1_s1` parity | `rc=0`, `diag.ok=1`, finite, `ring_err == 0.0`, `max|eta-(R+H)| <= 1e-10`, `rel_closure <= 1e-11`, `pcg < cap`, `n_4nb_gt_Sc_eff <= 39`, `max_H < 25.0 m`, `hard_frac == 0.0`, AND `NC-1_s1` bit-parity `max_abs == 0.0 m` vs frozen `5a1d7e9c...` |
| **`C2`** | Paired `s_1, s_2, s_3` (`3/3`) | `R_slope_xband_w0(NC-1_sk) <= 1.10` AND `R_slope(FS-Pk) - R_slope(NC-1_sk) >= +0.20` on all 3 seeds |
| **`C3`** | Pooled `s_1..s_3` + All `4/4` arms | **`C3a`:** `n_tr >= 1`/seed, `N_pooled >= 5`, 3-seed pooled median `R_ksn in [0.85, 1.15]`. **`C3b`:** All `4/4` arms `R_ksn_3band in [0.85, 1.15]`, `R_ksn_offlip in [0.85, 1.15]`, single-arm `R_ksn < 1.35`. **`C3c`:** Every crossing trunk on all `4/4` arms `eta(chi) R^2 >= 0.990` |
| **`C4`** | Paired `s_1, s_2, s_3` (`3/3`) | `HI(FS-Pk) - HI(NC-1_sk) >= +0.05` on all 3 seeds |
| **`C5`** | All `4/4` arms | `E_grid_iso <= 1.50` AND `flute_4_8_excess <= 2.00` on all 4 arms |
| **`C6`** | `NC-1_s1` vs `NC-1_DT` | Relative drift `< 10%` on all 6 observables (`relief`, `Dd`, `HI`, `R_slope_xband_w0`, `R_ksn_contact_w0`, `mu_tilt`) |

## 5. Exact 5-Branch `2^6 = 64`-State MECE Decision Table

| MECE Branch | Verdict | Condition (`C1..C6`) | States (`64`) | Required Action |
|---|---|---|---:|---|
| `ABORT_NC1_NUMERICAL_OR_PARITY_INVALIDITY` | `ABORTED_INVALID` | `not C1` | `32` | Hard-abort; investigate numerical failure or non-zero bit drift vs frozen ATT-111-C 5a1d7e9c... |
| `FALSIFIED_NC1_GEOMORPHIC_NULL_CONTAMINATION` | `FALSIFIED` | `C1 and not (C2 and C3 and C4)` | `28` | Reject uniform-rock null closure; diagnose slope, k_sn step, eta(chi) nonlinearity, or hypsometry artifact on unmodified E0_LOCKED. |
| `FALSIFIED_NC1_SPECTRAL_HYGIENE_ONLY` | `FALSIFIED` | `C1 and C2 and C3 and C4 and (not C5)` | `2` | Certify geomorphic null closure while reporting that D_hill=0.040 exceeds E_grid_iso<=1.50 on tilted uniform soft rock without weakening thresholds. |
| `FALSIFIED_NC1_DT_INVARIANCE_ONLY` | `FALSIFIED` | `C1 and C2 and C3 and C4 and C5 and (not C6)` | `1` | Diagnose unexpected dt=250->125 yr uniform-rock drift before certifying closure. |
| `SUPPORTED_NC1_CLOSURE_V1` | `SUPPORTED` | `C1 and C2 and C3 and C4 and C5 and C6` | `1` | Certify separate follow-up PROTOCOL_NC1_CLOSURE_V1 (4/4 arms, 6/6 unweakened gates) alongside preserved CP111 (12/13) and submit dossier for PERM_1..PERM_3. |

## 6. Outputs, Fail-Closed R2 Guards & Anti-Mixing Firewall (`F1..F5`)

- **Expected PNGs (`6` files, each `<= 3.5 MiB`, `0o644`):** `cp112b_r2_arm01_NC-1_s1_plate.png`, `cp112b_r2_arm02_NC-1_s2_plate.png`, `cp112b_r2_arm03_NC-1_s3_plate.png`, `cp112b_r2_arm04_NC-1_DT_plate.png`, `cp112b_r2_nc1_closure_summary.png`, `cp112_nc1_closure_simple_chart.png`.
- **Separate Ledger & Telemetry:** `results/cp112_nc1_closure_ledger.csv` (`4` rows x `61` cols), `results/cp112b_r2_failures.csv`, `results/cp112b_r2_run_summary.json`, and 4 compressed float64 `.npz` files (`cp112b_r2_arm01_NC-1_s1_terminal_eta_H.npz` .. `cp112b_r2_arm04_NC-1_DT_terminal_eta_H.npz`).
- **Fail-Closed R2 Review Guard:** `execute` refuses unless `results/` is absent, `--require-manifest-sha256` matches `cp112b_r2_readiness_manifest.json` + all 4 package files + all `319` upstream pins (including all 6 immutable R1 files), and `--require-review-sha256` matches `V102B_R2_CP112B_INDEPENDENT_READINESS_REVIEW.md` containing strictly one standalone `VERDICT: CLEAR_V102B_R2_CP112B_READY_FOR_LIMITED_RUN` (rejecting `VERDICT: HOLD_V102B_R2_CP112B_READINESS` and all `26` prior verdict tokens `V98..V102B_R1`).
- **AST Isolation:** Single `ctypes.CDLL` strictly inside `_solver_child_main`; single allowlisted `np.load` strictly inside `_load_frozen_att111c_nc1_parity_npz` (execute-only, SHA-256 verified against `5a1d7e9c...`, never called in `readiness-check`); `0` predecessor imports; `0` Elder Creek DEM/CSV I/O.

### Claim Limits

- SEPARATE FOLLOW-UP PROTOCOL_NC1_CLOSURE_V1 (UNIFORM-ROCK NULL CLOSURE, w_virt=0) — CP111 ATT-111-C 12/13 NEGATIVE RESULT RETAINED UNCHANGED — NOT A REAL-SITE FIT OR RMSE BENCHMARK
- Target-independent synthetic uniform-rock negative-control closure only; zero Elder Creek DEM input, zero pointwise RMSE/F1 scoring, and zero mutations to `cp110_flat_strata_benchmark_trend.csv`, `cp108_elder_creek_benchmark_trend.csv`, or immutable R1 (`v10_2_cp112b_nc1_closure_followup/`).
- Real-world flat-strata watershed validation remains strictly gated behind Owner `PERM_1..PERM_3`.
