# `CP118-A R2` (`DEV3-DIAGNOSTICS-V1`) — Preregistered `DEV-3`-Only Diagnostic Benchmark Design & Readiness Specification

> **PREREGISTRATION, R2 CLOSURE & ANTI-LEAKAGE LOCK BANNER:**
> `CP118-A R2 / DEV3-DIAGNOSTICS-V1 — CLEAN IMMUTABLE SIBLING PACKAGE CLOSING BOTH HARD BLOCKERS (HB-1, HB-2) AND ALL 6 NON-BLOCKING NOTES (NB-1..NB-6) FROM INDEPENDENT READINESS REVIEW CP118A_INDEPENDENT_READINESS_REVIEW.md (3ef5fd86...) WHILE PRESERVING ALL 5/5 R1 FILES AND ALL 21/21 UPSTREAM & DEV-3 ANCHORS 100% UNTOUCHED (26/26 SHA-256 PINS VERIFIED) — STRICTLY DEV-3-ONLY (S1, S4, S8) ON LOCKED PERM_4A-1 VORONOI FV ENGINE (space_lem_v2_fv.cpp 0d27d92c..., VERIFIED PRE-BUILT BINARY c869a223...) — HARD LeakageGuardError FIREWALL BLOCKS ALL 6 EVAL_RETEST_EXPOSED_6 SITES (S2, S3, S5, S6, S7, S9) — ZERO C++ EDITS, ZERO NETWORK ACCESS, 46 PREREGISTERED BOUNDED ARMS (28 TRACK 1 + 18 TRACK 2), EXACT 0.000e+00 CP117-C R2 PARITY, LOCAL PER-CELL face_Sc GUARD, FAILURE-ISOLATED WAVE/FINALIZE PIPELINE, THREE 2^3=8 MECE CLASSIFIERS, HARD BUDGET CAPS (<= 90 MIN WALL AT P=4, <= 160.0 MiB DISK, 0o444 FREEZE ON FINALIZE).`

- **Checkpoint ID:** `CP118-A-R2` (Preregistered Design & Offline Readiness) -> `CP118-B` (Execution & Analysis)
- **Scope ID:** `DEV3-DIAGNOSTICS-V1`
- **Package Path (Repo-Relative):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_8_cp118_r2_dev3_diagnostics/`
- **Immutable R1 Sibling (100% Untouched, Pinned):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_8_cp118_dev3_diagnostics/` (`5/5` files pinned incl. review `3ef5fd86…`)
- **Permitted Diagnostic Sites (`FROZEN_DEV3_SITES`):** Strictly `("S1", "S4", "S8")`
- **Locked-Out Remaining Sites (`EVAL_RETEST_EXPOSED_6`):** `("S2", "S3", "S5", "S6", "S7", "S9")` — strictly blocked by `LeakageGuardError`.

---

## 0. Summary of `R2` Closures Over `CP118-A` R1 Review (`3ef5fd86…`)

| Review Item | Severity | Exact `R2` Closure Implemented |
|---|---|---|
| **`HB-1`** | Hard Blocker | Structured atomic failure receipts (`ok=False`, rich `error`, `rc`, `exitcode`, `diag`, `fv_diag`, `wall_s`, `status_badge="GUARD_FAIL"`) written in `_worker_run_arm()`; `_execute_wave_arms()` isolates per-future exceptions and continues all remaining arms; `run_finalize()`, MECE evaluators, best-arm selectors, and ALL media renderers handle `ok=False` / `None` metrics gracefully via `finite_or_none()`, reaching `CP118_*_ABORT_GUARD_FAIL` deterministically and flagging aborted arms cleanly on both trend plots and placeholder plates. |
| **`HB-2`** | Hard Blocker | Replaced global scalar `n_4nb_eff == 0` Track 2 guard with exact spatially local per-cell `cell_Sc` / face-average `face_Sc = 0.5 * (cell_Sc[u] + cell_Sc[v])` computed directly from saved `(eta, H)` matching `space_lem_v2_fv.cpp` `L2178–2219`, `L2714`, `L2768–2801`; enforces `frac_4nb_gt_Sc_local_pct <= 0.10%` AND `max_s4_over_Sc_local <= 1.35` (catching soft-shale slopes `> 0.78` on `T2-S4-NC-ERODED` while eliminating false aborts on cliff faces); un-stacked `cliff_D_gamma` on `T2-S4-LITH1-TIGHT` (`0.40`, `D_cliff = 5.00e-4`, `q(S_cliff)/U = 294.0 m > 255 m`) and `T2-S4-LITH2-CYCLIC` (`0.35`, `D_cliff = 5.25e-4`, `q(S_cliff)/U = 295.9 m > 255 m`). |
| **`NB-1`** | Non-Blocking | `ensure_perm4a1_dylib(allow_build=False)` checks BOTH verified pre-built `CP117C_R2_PERM4A1_DYLIB` AND existing out-of-tree `BUILD_DIR` binary before raising. |
| **`NB-2`** | Non-Blocking | `_save_png_within_cap()` writes to a `.tmp_*.png` sibling and atomically commits via `os.replace()`, preventing partial PNGs or `0o444` overwrite errors. |
| **`NB-3`** | Non-Blocking | Aligned `H1-A` spec & code explicitly: `median(P50_sim - P50_CP117) >= +0.03` (median of paired per-site `P50` precision gains across `S1, S4, S8`). |
| **`NB-4`** | Non-Blocking | Closed `rconn` in `finally:` inside `run_perm4a1_fv()`; added C++ overhead weights (`routing_mode=3`, `cliff_diff_enable=1`, `lith_mode>=1`, `V_settle>=2.0`) to LPT wall estimator; prepended `best_t2_by_site` into Track 2 plate showcase so any winning arm (`e.g. T2_REGD_HYBRID_S1`) always receives a 3-panel plate. |
| **`NB-5`** | Non-Blocking | `render_track2_dev3_error_trend()` reads observed `M_SUB_MATCH` `slope_IQR` reference lines dynamically from `t2_rows_ordered` instead of hardcoded floats. |
| **`NB-6`** | Non-Blocking | Explicitly documented in Section 4.1 that on `T1-S4-LITH1-CLIFF`, `S_cliff = 1.25` equals Track 1 base `S_crit = 1.25`, so `cliff_diff_enable = 1` acts purely through `cliff_D_gamma = 0.25` (`cell_D0` 4x suppression on exposed sandstone caprock). |

---

## 1. Anti-Leakage Contract & Future 9-Site Retest Governance

1. **Hard `DEV-3`-Only Firewall (`LeakageGuardError`):** Every site-loading, DEM-reading, configuration-building, solver-dispatching, metric-scoring, and media-rendering entry point calls `enforce_dev3_only(site_id)`. Any reference to `S2`, `S3`, `S5`, `S6`, `S7`, or `S9` immediately raises `LeakageGuardError`.
2. **Honest Designation of Remaining 6 Sites (`EVAL_RETEST_EXPOSED_6`):** Because `S2, S3, S5, S6, S7, S9` were previously evaluated in `CP117-C R2`, they are strictly labeled **`EVAL_RETEST_EXPOSED_6`** throughout all documentation, code, and future checkpoints. Any future 9-site evaluation MUST be preregistered as a separate checkpoint with all parameters 100% locked prior to touching `EVAL_RETEST_EXPOSED_6`, evaluated once with zero post-hoc retuning, and keeping uniform-rock (`lith_mode = 0`) and stratified (`lith_mode >= 1`) scoreboards strictly separated.
3. **Track 1 vs Track 2 Metric Firewall (`FORBIDDEN_KEY_RE`):** Track 2 (`B9-NEARFLAT`, `0% B0`) permits scale-free metrics only; any georegistered key matching `FORBIDDEN_KEY_RE` raises `MetricFirewallError`.
4. **Absolute Immutability & Public-Export Hygiene:** Zero edits outside `v10_8_cp118_r2_dev3_diagnostics/`, zero C++ edits, zero network imports, zero raw `.tif` files, zero videos, zero `__pycache__`/`.pyc`, and strictly repo-relative POSIX paths in all saved JSON summaries (`H-1` closure).

---

## 2. Exact Immutable Upstream & R1 Anchors (`26` SHA-256 Pinned Files) & Locked Physics

### 2.1 `26`-Pin Cryptographic Registry (Relative to `phase3_local_detail/`)

| # | Pin Key | Repo-Relative Path (under `phase3_local_detail/`) | Exact Bytes | Exact SHA-256 |
|---:|---|---|---:|---|
| 1 | `CP117A_R2_DESIGN` | `v10_7_cp117a_9site_benchmark_design/CP117A_R2_9SITE_BENCHMARK_PREREGISTRATION_DESIGN.md` | `72,961` | `3cd9a46308667fcd944682b077a66ca7e152c2182079a453d068f1dd519df5ba` |
| 2 | `CP117A_R2_REVIEW` | `v10_7_cp117a_9site_benchmark_design/CP117A_R2_INDEPENDENT_9SITE_DESIGN_REVIEW.md` | `27,947` | `73eda9941730584c97245ab9dbedaa4cc2811be33894857d820fe9e8cd0027a0` |
| 3 | `MANIFEST_9SITE_FROZEN` | `v10_7_cp117b_r12_9site_dem_intake/results_t1/manifest_9site_frozen.json` | `72,730` | `f84bcc9c52660268718e4a4b7f4188e4a9fdaeac9ef431b21ab832482795abfc` |
| 4 | `CP117B_R12_AUDIT` | `v10_7_cp117b_r12_9site_dem_intake/CP117B_R12_9SITE_ARCHIVE_INDEPENDENT_AUDIT.md` | `22,136` | `67cb8d032bc6950206139c70c069f6770a6147d4208c3238fc009ef51cf5a548` |
| 5 | `PERM4A1_SOURCE_CPP` | `v10_6_cp116b_perm4a1_voronoi_fv/space_lem_v2_fv.cpp` | `148,743` | `0d27d92cb0e7a503641f8093626ffc08a8be083df4883c0b5f64d24ae0dfe9b7` |
| 6 | `PERM4A1_BUILDER_PY` | `v10_6_cp116b_perm4a1_voronoi_fv/build_space_lem_v2_fv.py` | `5,482` | `7cfb8729e0d281cd38b5fb3384f031f20f9086296604d9fb0214745707731d7a` |
| 7 | `CP117C_R2_PERM4A1_DYLIB` | `v10_7_cp117c_r2_9site_benchmark_run/build/libspace_lem_v2_fv_0d27d92cb0e7.dylib` | `163,200` | `c869a223e932704f723557b4817153ff8c3176f1fbc52eece314427b3a16410c` |
| 8 | `CP117C_R2_TRACK1_CSV` | `v10_7_cp117c_r2_9site_benchmark_run/results/cp117c_track1_metrics.csv` | `51,366` | `da0d52ff2f5bc85761aa0d26abc81f1a159d44a0941e560956b4036d0c9ff249` |
| 9 | `CP117C_R2_TRACK2_SITE_CSV` | `v10_7_cp117c_r2_9site_benchmark_run/results/cp117c_track2_site_summary.csv` | `30,622` | `acccf476493e4dc2cd4fb918f83883a69cb55f80b3b8d9021a50f0d067fc07aa` |
| 10 | `CP117C_R2_TRACK2_SEED_CSV` | `v10_7_cp117c_r2_9site_benchmark_run/results/cp117c_track2_per_seed_metrics.csv` | `99,860` | `86f95692e018e477ec225f04bb2fc52e04cf5e60405485c0092c92519914fc78` |
| 11 | `CP117C_R2_MASTER_JSON` | `v10_7_cp117c_r2_9site_benchmark_run/results/cp117c_master_summary.json` | `55,113` | `365010f14f7b44922f70abd3025c8c3d19d9b266b29aff22101e190595ba87e7` |
| 12 | `CP117C_R2_OUTCOME_AUDIT` | `v10_7_cp117c_r2_9site_benchmark_run/CP117C_R2_OUTCOME_AND_MEDIA_INDEPENDENT_AUDIT.md` | `33,968` | `26f10249f54d9ec09974c5771c31193f2a4cc97aeb61ad0dcabab008532bef5e` |
| 13 | `DEM_DEV3_S1` | `v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S1_elder_creek_ca_25m_frozen.npz` | `1,240,101` | `f5feaa7740b007f48a028df4da7d8b1c0af05a926b09a8482ef7d623a1d6414f` |
| 14 | `DEM_DEV3_S4` | `v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S4_upper_twin_creek_oh_25m_frozen.npz` | `2,181,139` | `67c21d5fa326f6b01017febcc807dadf8a40cffee913a76341d6bf1a9fdd8765` |
| 15 | `DEM_DEV3_S8` | `v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S8_arroyo_seco_ca_25m_frozen.npz` | `2,401,026` | `8f146b51d954698d399c89e149657227d83c630401810a49e86113f15e42a10f` |
| 16 | `CP117_T1_BASE_S1` | `v10_7_cp117c_r2_9site_benchmark_run/results/track1_npz/t1_REGIME_P_S1_PERM_4A1_m1001.npz` | `655,213` | `8883c173d65ab8d0eceff2d0261f9a39269b9184fa2fbe368ff459e70314f7d1` |
| 17 | `CP117_T1_BASE_S4` | `v10_7_cp117c_r2_9site_benchmark_run/results/track1_npz/t1_REGIME_P_S4_PERM_4A1_m1001.npz` | `1,273,260` | `1e41a1d7c15773a3b4c5a8b5daf31ea31af6727f14e76297eb1dc315820a6298` |
| 18 | `CP117_T1_BASE_S8` | `v10_7_cp117c_r2_9site_benchmark_run/results/track1_npz/t1_REGIME_P_S8_PERM_4A1_m1001.npz` | `1,375,046` | `6b54dea7fbf428d5ec284b9c4caf5c4357ddcf7a5e8f067d074b3ddf75639ed4` |
| 19 | `CP117_T2_BASE_S1` | `v10_7_cp117c_r2_9site_benchmark_run/results/track2_npz/t2_REGIME_G_SHARED_PERM_4A1_s_1.npz` | `812,638` | `ca88dc0d2c5cd125fc954acadfe634a9f5bb0c8eab7466848f973740816ec0ba` |
| 20 | `CP117_T2_BASE_S4` | `v10_7_cp117c_r2_9site_benchmark_run/results/track2_npz/t2_REGIME_P_S4_PERM_4A1_s_1.npz` | `829,831` | `0d502f3aa5d6e179bf5c23f0f38d9a378e25e0fc9cef6bc549144cd81966277d` |
| 21 | `CP117_T2_BASE_S8` | `v10_7_cp117c_r2_9site_benchmark_run/results/track2_npz/t2_REGIME_P_S8_PERM_4A1_s_1.npz` | `815,398` | `5617524475fcd33678c13392c46ad832b5f986804ffc73a1fd110ee28cc0e946` |
| 22 | `R1_SPEC` | `v10_8_cp118_dev3_diagnostics/CP118A_DEV3_DIAGNOSTICS_PREREGISTRATION_AND_SPEC.md` | `33,755` | `d7c0bc2a538cdcaa381ae6bfa3c1b5a84b61657b71e0e1b4e24cd142eb67eec2` |
| 23 | `R1_RUNNER` | `v10_8_cp118_dev3_diagnostics/cp118_config_and_runner.py` | `149,405` | `14f69c2017d99349a32fd9225d0f800e6caedaf3b743cf4c8d9b15d643362e6e` |
| 24 | `R1_MEDIA` | `v10_8_cp118_dev3_diagnostics/cp118_media_and_reporting.py` | `64,237` | `59f5418e27aa2ca01f49e13f77b4c9ddb1b9b25b17b60fb632d5167b3676c7b9` |
| 25 | `R1_TESTS` | `v10_8_cp118_dev3_diagnostics/test_cp118_offline_readiness.py` | `37,682` | `5847badc89d014c3199ff6484731bfcb14028e5ebe278945739dc69a116fc38a` |
| 26 | `R1_REVIEW` | `v10_8_cp118_dev3_diagnostics/CP118A_INDEPENDENT_READINESS_REVIEW.md` | `25,735` | `3ef5fd863094a9de91ce825cdc854f21fa76deb0096ab67f1233f84894ef0335` |

### 2.2 Verified `PERM_4A-1` Physics & Exact Local `face_Sc` Guard (`space_lem_v2_fv.cpp`, `0d27d92c…`)

- **LP64 ABI:** `SimConfigV2 = 736 B`, `FVConfig = 40 B`, `SimDiagnosticsV2 = 128 B`, `FVDiagnostics = 96 B`.
- **Tectonics & Lagrangian Stratigraphy (`L1919–1925`, `L2022–2030`, `L2178–2219`):** On interior nodes at `t = T`, `w_prev = U * T` (`0` on Dirichlet boundary outlets). For horizontal strata (`lith_dip_deg = 0`, `lith_plunge_y = 0`), `zeta = (eta - H) - w_prev`, so `lith_z_mid = z_elev_at_T - U * T` positions Bed 1 centered at `z0 + z_elev_at_T` at `t = T`.
- **Exact Spatially Local `cell_Sc` & `face_Sc` Evaluation (`L2714`, `L2768–2801`, `HB-2` Closure):**
  - Directly from saved Track 2 `float64(eta, H)`:
    1. `R = eta - H`, `w_prev = U * T` on interior (`0.0` on outer 1-pixel ring), `zeta = R - w_prev`.
    2. Compute `m1`, `m2`, and `hard_frac = clip(m1 + m2, 0.0, 1.0)` identically to `update_lithology_erodibility_fv()`.
    3. Compute `chi_cliff = clip(hard_frac * where(H > 1e-15, exp(-H / H_star), 1.0), 0.0, 1.0)` when `cliff_diff_enable = 1`, else `0.0`.
    4. Compute per-cell `cell_Sc = Sc_base + chi_cliff * (max(Sc_base, S_cliff) - Sc_base)`.
    5. Evaluate every interior cardinal face `(u, v)` against `face_Sc = 0.5 * (cell_Sc[u] + cell_Sc[v])` (matching `eval_diffusion_fv_omp` `L2714`), computing `s4_over_Sc_local = max_{4-nb} (|eta_u - eta_v| / (dx * face_Sc))`.
  - This guarantees soft-shale valley floors and `100%` of `T2-S4-NC-ERODED` (`hard_frac < 1e-8`) are strictly checked against `S_crit = 0.78`, while exposed sandstone caprock faces are checked against exact local `S_cliff`.

---

## 3. Read-Only `CP117-C R2` `DEV-3` `REGIME-P` `PERM_4A-1` Reference Baselines

### 3.1 Track 1 (`B9-DEM-RECON`, `m1001`, `300` Steps) — `cp117c_track1_metrics.csv` (`da0d52ff…`)

| Site | `RMSE_B0` (m) | `RMSE` (m) | `ΔRMSE_vs_B0` (m / %) | `bias` (m) | `F1_50m` (`B0` -> `Sim`) | `P50` / `R50` | `Chamfer` (m) | `Dd_ratio` | `W1_slope` | `E_iso` | `CP117` Badge |
|---|---:|---:|---:|---:|---|---|---|---|---:|---:|---|
| `S1` | `54.418` | `51.121` | `-3.296` (`-6.06%`) | `+17.21` | `0.287` -> `0.413` | `0.352` / `0.500` | `94.96` | `1.487` | `0.256` | `0.891` | `PASS` |
| `S4` | `26.525` | `28.894` | `+2.369` (`+8.93%`) | `+15.21` | `0.356` -> `0.427` | `0.403` / `0.454` | `96.49` | `1.164` | `0.274` | `0.994` | `FAIL` |
| `S8` | `68.891` | `64.054` | `-4.836` (`-7.02%`) | `+17.16` | `0.312` -> `0.399` | `0.329` / `0.508` | `90.85` | `1.560` | `0.327` | `0.889` | `PASS` |

### 3.2 Track 2 (`B9-NEARFLAT`, `240 × 240`, `8,000` Steps, Seed `s_1`) — `cp117c_track2_per_seed_metrics.csv` (`86f95692…`)

| Site | Obs `M_SUB_MATCH` (`R`, `s50`, `IQR`, `Dd`) | `R_sub1` (m) | `rel_R_err` | `s50` | `slope_IQR` | `Dd` | `W1_slope_sub` | `W1_z_norm_sub` | `G5` (/13) | `E_iso` (`full`/`c160`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `S1` | `685.6 m`, `0.526`, `0.246`, `1.91` | `467.0` | `-31.9%` | `0.454` | `0.128` | `2.04` | `0.0819` | `0.0721` | `10` | `1.104` / `1.189` |
| `S4` | `160.8 m`, `0.354`, `0.166`, `2.16` | `226.5` | `+40.9%` | `0.220` | `0.069` | `2.07` | `0.1268` | `0.0591` | `6` | `1.091` / `1.164` |
| `S8` | `795.3 m`, `0.620`, `0.277`, `2.02` | `536.5` | `-32.5%` | `0.518` | `0.149` | `2.16` | `0.1101` | `0.0199` | `9` | `0.938` / `0.920` |

---

## 4. Complete Preregistered `46`-Arm Experimental Matrix (`DEV-3` Only, Locked `PERM_4A-1`)

### 4.1 Track 1 (`B9-DEM-RECON`, `28` Arms — `IC_BC`, `300` Steps [except `DT2 = 600`], `fv_mesh_seed = 1001`)

| Block | Arm Family | Sites (`N`) | Exact Parameter Modifications vs `CP117` Track 1 `REGIME-P` | Role |
|---|---|---:|---|---|
| **T1-A** (`9`) | `T1-ACRIT-25K` | `S1, S4, S8` (`3`) | `A_crit = 2.5e4 m^2` (`0.025 km^2`) | Primary (`H1-A`) |
| **T1-A** | `T1-OMEGA-SCALED` | `S1, S4, S8` (`3`) | `omega_crit,k = 0.65 * (U_k / K_r1,k)` (`S1: 19.50`, `S4: 9.140625`, `S8: 21.666667`) | Primary (`H1-A`) |
| **T1-A** | `T1-HYBRID-R3` | `S1, S4, S8` (`3`) | `routing_mode = 3`, `mfd_p = 2.0`, `mfd_p_chan = 8.0`, `A_trans = 5.0e4 m^2`, `A_crit = 2.5e4 m^2` | Primary (`H1-A`) |
| **T1-B** (`9`) | `T1-REGD-KUP` | `S1, S4, S8` (`3`) | `K_r = K_s = 1.50x` prior, `D_hill = 0.40x` prior, `A_crit = 2.5e4 m^2` | Primary (`H1-B`) |
| **T1-B** | `T1-REGD-ULOW` | `S1, S4, S8` (`3`) | `U = 0.50x` prior, `K_r = K_s = 1.25x` prior, `D_hill = 0.40x` prior, `omega_crit = 0.50 * (U_eff / K_r_eff)` (`S1: 6.00`, `S4: 2.8125`, `S8: 6.666667`) | Primary (`H1-B`) |
| **T1-B** | `T1-REGD-COMBO` | `S1, S4, S8` (`3`) | `U = 0.60x` prior, `K_r = K_s = 1.40x` prior, `D_hill = 0.30x` prior, `A_crit = 2.5e4 m^2`, `routing_mode = 3` (`mfd_p_chan = 8.0`, `A_trans = 5.0e4 m^2`) | Primary (`H1-B`) |
| **T1-C** (`4`) | `T1-S4-LITH1` | `S4` (`1`) | `lith_mode = 1`, `lith_dip_deg = 0.0`, `lith_K_ratio = 0.25`, `lith_thick = 110.0 m`, `lith_trans_w = 15.0 m`, `lith_log_blend = 1`, `lith_z_mid = 118.90625 m` (`[85, 195] m` at `t = T_1`) | Stratigraphy (`H1-C`) |
| **T1-C** | `T1-S4-LITH1-CLIFF` | `S4` (`1`) | `U = 0.50x`, `K_r = K_s = 1.50x`, `D_hill = 0.50x`, `A_crit = 2.5e4 m^2`, `lith_mode = 1`, `lith_K_ratio = 0.20`, `lith_thick = 110.0 m`, `lith_trans_w = 15.0 m`, `lith_log_blend = 1`, `lith_z_mid = 129.453125 m`, `cliff_diff_enable = 1`, `S_cliff = 1.25`, `cliff_D_gamma = 0.25` *(NB-6 note: since `S_cliff = S_crit = 1.25` on Track 1, `cliff_diff_enable = 1` acts solely via `cliff_D_gamma = 0.25` 4x `cell_D0` suppression on exposed caprock)* | Stratigraphy (`H1-C`) |
| **T1-C** | `T1-S4-NC-BURIED` | `S4` (`1`) | `S4` `REGIME-P` + `lith_mode = 1`, `lith_K_ratio = 0.25`, `lith_thick = 110.0 m`, `lith_trans_w = 15.0 m`, `lith_log_blend = 1`, `lith_z_mid = -300.0 m` | Negative Control 1 |
| **T1-C** | `T1-S4-NC-INV` | `S4` (`1`) | `S4` `REGIME-P` + `lith_mode = 1`, `lith_K_ratio = 0.25`, `lith_thick = 60.0 m`, `lith_trans_w = 15.0 m`, `lith_log_blend = 1`, `lith_z_mid = 8.90625 m` (valley floor `[0, 60] m`) | Negative Control 2 |
| **T1-D** (`6`) | `T1-NC-U0` | `S1, S4, S8` (`3`) | `uniform_U = 0.0` (zero-uplift incision-only control) | Negative Control 3 |
| **T1-D** | `T1-NC-OMEGA-KILL` | `S1, S4` (`2`) | `omega_crit,k = 3.0 * (U_k / K_r1,k)` (`S1: 90.0`, `S4: 42.1875`) | Negative Control 4 |
| **T1-D** | `T1-S4-LITH1-DT2` | `S4` (`1`) | Exact `T1-S4-LITH1` at `dt / 2` (`n_steps = 600`, `dt = 1,406.25 yr`) | Timestep Convergence |

### 4.2 Track 2 (`B9-NEARFLAT`, `18` Arms — `0% B0`, `240 × 240`, `8,000` Steps [except `DT2 = 16,000`], Seed `s_1`)

| Block | Arm Family | Sites (`N`) | Exact Parameter Modifications vs `CP117` Track 2 `REGIME-P` | Role |
|---|---|---:|---|---|
| **T2-A** (`7`) | `T2-S4-LITH1-BASE` | `S4` (`1`) | `K_r = 6.00e-6` (`1.50x`), `K_s = 1.08e-5`, `D_hill = 2.50e-3`, `S_crit = 0.78`, `lith_mode = 1`, `lith_K_ratio = 0.20`, `lith_thick = 70.0 m`, `lith_trans_w = 15.0 m`, `lith_log_blend = 1`, `lith_z_mid = -442.5 m` (`z_T in [85, 155] m`), `cliff_diff_enable = 0` | Stratigraphy (`H2-A`) |
| **T2-A** | `T2-S4-LITH1-CLIFF` | `S4` (`1`) | Exact `T2-S4-LITH1-BASE` + `cliff_diff_enable = 1`, `S_cliff = 1.15`, `cliff_D_gamma = 0.20` (`D_cliff = 5.00e-4`, `q(S_cliff)/U = 281.8 m > 255 m`) | Stratigraphy (`H2-A`) |
| **T2-A** | `T2-S4-LITH1-TIGHT` | `S4` (`1`) | `K_r = 7.20e-6` (`1.80x`), `K_s = 1.296e-5`, `D_hill = 1.25e-3` (`0.50x`), `S_crit = 0.78`, `lith_mode = 1`, `lith_K_ratio = 0.15`, `lith_thick = 65.0 m`, `lith_trans_w = 15.0 m`, `lith_log_blend = 1`, `lith_z_mid = -447.5 m`, `cliff_diff_enable = 1`, `S_cliff = 1.20`, **`cliff_D_gamma = 0.40`** *(HB-2 un-stacked: `D_cliff = 5.00e-4`, `q(S_cliff)/U = 294.0 m > 255 m`)* | Stratigraphy (`H2-A`) |
| **T2-A** | `T2-S4-LITH2-CYCLIC` | `S4` (`1`) | `K_r = 6.60e-6` (`1.65x`), `K_s = 1.188e-5`, `D_hill = 1.50e-3` (`0.60x`), `S_crit = 0.78`, `lith_mode = 2`, Bed 1: `lith_z_mid = -432.5 m`, `lith_thick = 55.0 m`, `lith_K_ratio = 0.18`; Bed 2: `lith2_z_offset = -85.0 m` (`z_T = 45.0 m`), `lith2_thick = 20.0 m`, `lith2_K_ratio = 0.25`, `lith_trans_w = 12.0 m`, `lith_log_blend = 1`, `cliff_diff_enable = 1`, `S_cliff = 1.15`, **`cliff_D_gamma = 0.35`** *(HB-2 un-stacked: `D_cliff = 5.25e-4`, `q(S_cliff)/U = 295.9 m > 255 m`)* | Stratigraphy (`H2-A`) |
| **T2-A** | `T2-S4-NC-BURIED` | `S4` (`1`) | Exact `S4` `CP117` `REGIME-P` + `lith_mode = 1`, `lith_K_ratio = 0.20`, `lith_thick = 70.0 m`, `lith_trans_w = 15.0 m`, `lith_log_blend = 1`, `lith_z_mid = -900.0 m` (`z_T = -337.5 m`, buried) | Negative Control 5 |
| **T2-A** | `T2-S4-NC-ERODED` | `S4` (`1`) | Exact `T2-S4-LITH1-CLIFF` EXCEPT `lith_z_mid = -150.0 m` (`z_T = +412.5 m`, eroded away before `t = T`; local `face_Sc = 0.78` everywhere) | Negative Control 6 |
| **T2-A** | `T2-S4-LITH1-DT2` | `S4` (`1`) | Exact `T2-S4-LITH1-CLIFF` at `dt / 2` (`n_steps = 16,000`, `dt = 1,406.25 yr`) | Timestep Convergence |
| **T2-B** (`9`) | `T2-REGD-KFV072` | `S1, S8` (`2`) | Universal Voronoi factor `c_K_fv = 0.72x` on `K_r` and `K_s` | Primary (`H2-B`) |
| **T2-B** | `T2-REGD-DLOW` | `S1, S4, S8` (`3`) | `c_K_fv = 0.72x` (`S1, S8`) / `1.35x` (`S4`) on `K_r, K_s` + `D_hill = 0.50x` prior | Primary (`H2-C`) |
| **T2-B** | `T2-REGD-ALLUV` | `S1, S8` (`2`) | `c_K_fv = 0.72x` on `K_r, K_s` + `V_settle = 2.50`, `F_f = 0.05`, `A_crit = 1.5e4 m^2` | Primary (`H2-C`) |
| **T2-B** | `T2-REGD-HYBRID` | `S1, S4` (`2`) | `c_K_fv = 0.72x` (`S1`) / `1.30x` (`S4`) on `K_r, K_s` + `routing_mode = 3` (`mfd_p_chan = 8.0`, `A_trans = 5.0e4 m^2`) | Primary (`H2-C`) |
| **T2-C** (`2`) | `T2-NC-U0-S1` | `S1` (`1`) | `uniform_U = 0.0` (zero-uplift null) | Negative Control 7 |
| **T2-C** | `T2-NC-DHIGH-S1` | `S1` (`1`) | `D_hill = 4.0x` prior (`0.052`, over-diffusive null) | Negative Control 8 |

---

## 5. Falsifiable Hypotheses, Quantitative Pass/Fail Gates & Negative Controls

### 5.1 Hard Numerical Guards (`G_num`)
- **Track 1 (`28/28` runs):** `ok == True`, `rc == 0`, `diag.ok == 1`, `finite_ok == True`, `cum_rel_mass_residual <= 1e-11`, `ring_err_m <= 1e-12`, `frac_4nb_gt_Sc_pct <= 0.10%`, `max_H_final_m < 30.0 m`, `total_diff_substeps < 288,000`, Voronoi mesh `euler_chi == 1`, `n_neg_L_edges == 0`, `n_obtuse_outside == 0`, `n_missed_pixels == 0`, `area_rel_err <= 1e-12`.
- **Track 2 (`18/18` runs, `HB-2` Closure):** `ok == True`, `rc == 0`, `diag.ok == 1`, `finite_ok == True`, `cum_rel_mass_residual <= 1e-12`, `ring_err_m == 0.0`, **`frac_4nb_gt_Sc_local_pct <= 0.10%`** (using exact per-cell local `face_Sc = 0.5*(cell_Sc[u]+cell_Sc[v])` from `(eta, H)`), **`max_s4_over_Sc_local <= 1.35`**, and identical Voronoi mesh topology guards.

### 5.2 Preregistered Falsifiable Hypotheses (`H1-A/B/C`, `H2-A/B/C`)

| Hypothesis | Scope / Block | Exact Preregistered Binary PASS Gate |
|---|---|---|
| **`H1-A`** | Track 1 Block `T1-A` (`S1, S4, S8`) | At least one universal pruning family (`T1-ACRIT-25K`, `T1-OMEGA-SCALED`, or `T1-HYBRID-R3`) achieves `Dd_ratio in [0.85, 1.25]` on `3/3` `DEV-3` sites (or trims `|Dd_ratio - 1.0|` by `>= 0.15` on both `S1` and `S8`), achieves paired per-site precision gain **`median(P50_sim - P50_CP117) >= +0.03`** *(NB-3 aligned)*, keeps `F1_50m >= CP117 - 0.01` on `3/3`, and holds `E_grid_iso_basin <= 1.25` on `3/3`. |
| **`H1-B`** | Track 1 Block `T1-B` (`S1, S4, S8`) | At least one bounded `REGIME-D` family (`T1-REGD-KUP`, `T1-REGD-ULOW`, or `T1-REGD-COMBO`) achieves `Delta_RMSE_vs_B0_m < 0.0` on **`3/3` `DEV-3` sites**, improves `DEV-3` median `Delta_RMSE_vs_B0_m` by `>= 1.5 m` vs `CP117`, keeps `F1_50m > F1_50m_B0` on `3/3`, and holds `E_grid_iso_basin <= 1.25` on `3/3`. |
| **`H1-C`** | Track 1 Block `T1-C` (`S4`) | `T1-S4-LITH1` or `T1-S4-LITH1-CLIFF` reduces `S4` `RMSE_m` by `>= 1.5 m` vs `CP117` (`28.894 m -> <= 27.394 m`) AND outperforms inverted control `T1-S4-NC-INV` on `RMSE_m` or `W1_slope`, while preserving `E_grid_iso_basin <= 1.25`. |
| **`H2-A`** | Track 2 Block `T2-A` (`S4`) | At least one active stratigraphy arm (`T2-S4-LITH1-BASE`, `CLIFF`, `TIGHT`, or `LITH2-CYCLIC`) achieves `W1_slope_sub <= 0.085`, `slope_IQR >= 0.115`, `|rel_R_err_sub| <= 0.25`, `G5 >= 9/13`, `E_grid_iso_full <= 1.25`, `E_grid_iso_crop160 <= 1.25`, AND beats `T2-S4-NC-ERODED` by `>= +0.015` on `slope_IQR` or `>= -0.015` on `W1_slope_sub`. |
| **`H2-B`** | Track 2 Block `T2-B` (`T2-REGD-KFV072`, `S1, S8`) | Universal `c_K_fv = 0.72x` reduces `W1_slope_sub` on BOTH `S1` (`<= 0.065`) and `S8` (`<= 0.085`), reduces `|rel_R_err_sub|` by `>= 0.10` on both, and maintains `E_grid_iso_full <= 1.25` and `E_grid_iso_crop160 <= 1.25` on both. |
| **`H2-C`** | Track 2 Block `T2-B` (`DLOW`, `ALLUV`, `HYBRID`) | At least one uniform-rock widening arm raises `slope_IQR` by `>= +0.025` over `CP117` `s_1` on `S1` (`>= 0.153`) or `S8` (`>= 0.174`) while maintaining `W1_slope_sub <= CP117 + 0.01` and `E_grid_iso_full/crop160 <= 1.25`. |

### 5.3 Negative Control & Timestep Convergence Gates

- `NC-T1-1` (`T1-S4-NC-BURIED`): `|RMSE_m - 28.893849| <= 0.01 m`.
- `NC-T1-2` (`T1-S4-NC-INV`): logged falsifier against `H1-C`.
- `NC-T1-3` (`T1-NC-U0`, `S1/S4/S8`): `bias_m < CP117_bias_m - 10.0 m` on all `3/3`.
- `NC-T1-4` (`T1-NC-OMEGA-KILL`, `S1/S4`): `total_rock_eroded_m3 < 0.35 * CP117_rock_eroded_m3` AND (`F1_50m < CP117_F1 - 0.03` OR `Dd_sim < 0.85 * CP117_Dd`) on both.
- `DT2-T1` (`T1-S4-LITH1-DT2` vs `T1-S4-LITH1`): `|ΔRMSE_m| <= 0.25 m`, `|ΔF1_50m| <= 0.02`, `|ΔE_grid_iso_basin| <= 0.05`.
- `NC-T2-1` (`T2-S4-NC-BURIED`): `|R_sub1_m - 226.4961| <= 0.50 m` AND `|W1_slope_sub - 0.126767| <= 0.002`.
- `NC-T2-2` (`T2-S4-NC-ERODED`): logged mechanism isolate for `H2-A`.
- `NC-T2-3` (`T2-NC-U0-S1`): `R_sub1_m < 5.0 m`.
- `NC-T2-4` (`T2-NC-DHIGH-S1`): `Dd_km_per_km2 < 1.50` AND `W1_slope_sub > 0.081872 + 0.03`.
- `DT2-T2` (`T2-S4-LITH1-DT2` vs `T2-S4-LITH1-CLIFF`): `|ΔR_sub1_m|/max(R_sub1_m, 1.0) <= 0.08`, `|Δslope_q50| <= 0.02`, `|ΔW1_slope_sub| <= 0.02`, `|ΔE_grid_iso_full| <= 0.08`.

---

## 6. Three Boolean-Complete `2^3 = 8`-State Deterministic `MECE` Routing Classifiers

1. **Track 1 `DEV-3` Diagnostics (`G_t1_num`, `P_t1_skill`, `P_t1_nc_dt`):** `CP118_T1_ABORT_GUARD_FAIL` (`4` states) | `CP118_T1_CONTROL_OR_DT_FAIL` (`2` states) | `CP118_T1_CANDIDATE_READY_FOR_LOCKED_9SITE` (`1` state) | `CP118_T1_DIAGNOSTIC_NEGATIVE_HOLD` (`1` state).
2. **Track 2 `S4` Stratigraphy (`G_t2s4_num`, `P_t2s4_strat`, `P_t2s4_nc_dt`):** `CP118_T2_S4_ABORT_GUARD_FAIL` (`4` states) | `CP118_T2_S4_CONTROL_OR_DT_FAIL` (`2` states) | `CP118_T2_S4_STRAT_MECHANISM_CONFIRMED` (`1` state) | `CP118_T2_S4_STRAT_NULL_OR_INSUFFICIENT` (`1` state).
3. **Track 2 `DEV-3` Uniform-Rock `REGIME-D` (`G_t2regd_num`, `P_t2regd_gain`, `P_t2regd_nc`):** `CP118_T2_REGD_ABORT_GUARD_FAIL` (`4` states) | `CP118_T2_REGD_CONTROL_FAIL` (`2` states) | `CP118_T2_REGD_VORONOI_CAL_CONFIRMED` (`1` state) | `CP118_T2_REGD_DIAGNOSTIC_NEGATIVE_HOLD` (`1` state).

---

## 7. Execution Waves, Failure-Isolated Pipeline, Budgets & Mandatory Visual QA

- **CLI Modes:** `--mode dry-run|track1|track2-s4|track2-regd|finalize --workers 4` (`OMP_NUM_THREADS = 1`, LPT-ordered, resumable skip-completed on `ok=True` + exact SHA-256 + `cfg_hash`, atomic failure receipts on any abort).
- **Hard Caps:** `<= 90.0 min` wall at `P = 4` (`~73–76 min` realistic/conservative projection with `NB-4` overhead weights), `<= 160.0 MiB` disk (`~72.5 MiB` projected, `<= 95 MiB` conservative bound), `0o444` freeze on `--mode finalize`, `0` raw `.tif`, `0` videos.
- **Mandatory Visual QA (`29` PNGs rendered even on negative/abort outcomes):** `2` error trends (`V-1` shared figure-level legend strip + explicit `ABORT`/failed markers), `12` Track 1 3-panel plates (`>= 9`), `12` Track 2 3-panel plates (`>= 9`, `V-2` zero-collision adaptive CDF layout, `0.0%` white-washout clipping, scale-free only), `1` `S4` `2 × 3` stratigraphy comparison contact sheet, and `2` `3 × 2` `DEV-3` paired best-vs-baseline summary contact sheets — all written atomically (`NB-2`) and recorded with repo-relative paths (`H-1`).
