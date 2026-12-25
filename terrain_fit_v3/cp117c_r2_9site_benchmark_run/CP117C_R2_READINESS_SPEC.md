# `CP117-C R2` (`BENCH-9SITE-V1`) — 9-Site Real-Terrain Benchmark Readiness Specification

> **STAGE & IMMUTABILITY BANNER (`READINESS_VERIFIED_ONLY`):**
> `CP117-C R2 / BENCH-9SITE-V1 9-SITE REAL-TERRAIN BENCHMARK RUNNER, EVALUATOR & MEDIA ENGINE — READINESS-VERIFIED ONLY: 0 FULL TRACK 1 OR TRACK 2 BENCHMARK SWEEPS EXECUTED YET, 0 C++ SOURCE EDITS, 0 NEW SOLVER PERMISSIONS (NO PERM_4A-2, NO PERM_4B), 0 NETWORK IMPORTS OR CALLS, 0 MODIFICATIONS TO R1 SIBLING PACKAGE (v10_7_cp117c_9site_benchmark_run/ + CP117C_INDEPENDENT_READINESS_REVIEW.md 09bd3d6a...) OR ANY UPSTREAM FILE (E0_LOCKED 8196430a..., space_lem.cpp 1239dfd5..., space_lem_v2.cpp 518cc8f7..., space_lem_v2_fv.cpp 0d27d92c..., CP108–CP116, CP117-A, CP117-B R1–R12) — REQUIRES FRESH INDEPENDENT NON-AUTHOR READINESS SIGNOFF BEFORE EXECUTING WAVE 1, WAVE 2, OR WAVE 3.`

- **R2 Package Directory (Repo-Relative):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117c_r2_9site_benchmark_run/`
- **Immutable R1 Sibling (Untouched, `6/6` Verified):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117c_9site_benchmark_run/`
- **Execution Discipline:** Always invoke Python with `PYTHONDONTWRITEBYTECODE=1 python3 -B` (`0` `__pycache__`/`.pyc`, `0` `/tmp` leftovers).

---

## 1. Closure Matrix for R1 Independent Review (`09bd3d6a…`)

Every hard blocker (`HB-1`–`HB-3`) and non-blocking note (`NB-1`–`NB-5`) from `CP117C_INDEPENDENT_READINESS_REVIEW.md` (`27,994 B`, SHA-256 `09bd3d6a4816c98def8866e33f5322cd7e55b794814070198ac41ca9f59d9ab0`) is closed and verified offline in R2:

| Review ID | Severity | Closure Implemented in `CP117-C R2` | Offline Verification Proof (`T1–T5`) |
|---|---|---|---|
| **`HB-1`** | Hard Blocker | Track 1 `.npz` stores **`float64(eta)` ONLY** (`max_H_final_m` & `mean_H_final_m` preserved in `track1_meta/*.json` + CSV; matches `CP109D` & `N6` baseline, saving `~56 MiB`). Track 2 `.npz` remains `float64(eta, H)` compressed (`~41 MiB`). PNG DPI cleanly tuned: `115 DPI` for `3 x 3` grids, `120 DPI` for per-site 3-panel plates, `135 DPI` for trend plates. | `T4` empirically measures all `9/9` real frozen DEMs + live `S1` `5`-step `PERM_4A-1` output (`7.452 B/cell` across `8,107,244` Track 1 run-cells = `57.61 MiB`): worst-case full `110`-run + `46`-PNG + CSV/JSON total = **`149.09 MiB <= 180.0 MiB`** (**`30.91 MiB` verified headroom**, asserting `<= 165.0 MiB`). |
| **`HB-2`** | Hard Blocker | Both `render_track2_3x3_grid` and `render_track2_site_3panel` set **`vmax_shared = max(float(np.max(obs_rel[m_b])), float(r_sim_max), 50.0)`**, keeping identical shared `[0, vmax_shared]` elevation colorbars across Ground Truth (left) and Emergent Simulation (right) with **`0.0%` clipped pixels** inside `M_BASIN` and `M_SUB_MATCH`. | `T4` renders real `S8` (`1,444 m`) & `S2` (`835 m`) Track 2 plates and full `9/9` real-DEM Track 2 `3 x 3` grid against lower-relief `R_sim = 450 m` and asserts `clipped_frac_M_BASIN == 0.0` & `clipped_frac_M_SUB_MATCH == 0.0` across all `9/9` sites. |
| **`HB-3`** | Hard Blocker | Parameterized `solver_label` cleanly in BOTH `render_track1_site_3panel` and `render_track2_site_3panel` (zero hardcoded `"PERM_4A-1 Voronoi FV"` in Panel 2 titles). Generates the exact `CP117A_R2` §5.4 `36` zoomable per-site 3-panel plates in `results/media/{track1_regime_p_e0, track1_regime_p_perm4a1, track2_regime_p_e0, track2_regime_p_perm4a1}/`, plus all `8` `3 x 3` paired grids (`REGIME-G/P` x `{E0, PERM_4A1}`) and both separate Track 1 & Track 2 trend plates (`46` PNGs total). | `T4` AST-verifies zero hardcoded solver titles in both renderers and renders real `S8`/`S2` plates across BOTH `E0_LOCKED` and `PERM_4A1`; `run_finalize()` enforces exact `46/46` PNG paths. |
| **`NB-1`** | Non-Blocking | Symmetric `M_BASIN`-masked channel masks (`sim_m = sim_ch & m`, `obs_m = obs_ch & m`) before Euclidean distance transform in `_channel_f1_and_chamfer`. | `T3` asserts exterior channel pixels outside `M_BASIN` produce bit-identical `F1_50m`, `P50`, `R50`, and `Chamfer_m`. |
| **`NB-2`** | Non-Blocking | Explicitly documents pooled `M_SUB_MATCH` `W1` primary metric and reports companion equal-weight sub-catchment mean metrics `W1_slope_sub_eqmean` & `W1_z_norm_sub_eqmean` in Track 2 outputs. | Verified in Track 2 evaluator & summary schema. |
| **`NB-3`** | Non-Blocking | `run_finalize()` re-verifies all `21` pinned anchors, `60` Track 1 unique runs, `T-RATE-INV` invariance (`<= 1e-10`), and exact `46/46` PNGs; `_synthesize_track2_outputs()` verifies `.npz` SHA-256 against saved metadata before loading. | Code-wired in `run_cp117c_9site_benchmark.py`. |
| **`NB-4`** | Non-Blocking | Generous y-margins on Track 1 & Track 2 error trends (no worst-site label clipping), `e0_seed_slopes` included in `s_max` on Track 2 CDF panel, generous `wspace=0.34` separating Panel 2 colorbar from Panel 3 y-label, and `k_sn_050_m` added to Track 2 site summary CSV. | Visually inspected & verified in `T4`. |
| **`NB-5`** | Non-Blocking | Reusable `matplotlib_media_batch()` context manager creates one temporary `MPLCONFIGDIR` per wave rendering batch (eliminating repeated per-PNG font-cache rebuilds) with guaranteed cleanup. | Exercised in `T4` (`0` `/tmp` leftovers verified by `T5`). |

---

## 2. Cryptographically Pinned Immutable Inputs (`21 / 21` + `6 / 6` R1 Sibling Verified)

All `12` upstream design/audit/review/solver anchors (relative to `inverse-pilot/terrain-fit-overnight/phase3_local_detail/`), all `9/9` certified frozen `25 m` UTM DEM `.npz` archives, and all `6/6` untouched R1 sibling files are verified automatically by `verify_all_pinned_anchors()` and `verify_r1_sibling_untouched()`:

### 2.1 Upstream Design, Archive Audit, R1 Review & Frozen Solver Anchors (`12 / 12`)

| Anchor ID | Relative Path (under `phase3_local_detail/`) | Bytes | Verified SHA-256 |
|---|---|---:|---|
| `CP117A_R2_DESIGN` | `v10_7_cp117a_9site_benchmark_design/CP117A_R2_9SITE_BENCHMARK_PREREGISTRATION_DESIGN.md` | `72,961` | `3cd9a46308667fcd944682b077a66ca7e152c2182079a453d068f1dd519df5ba` |
| `CP117A_R2_REVIEW` | `v10_7_cp117a_9site_benchmark_design/CP117A_R2_INDEPENDENT_9SITE_DESIGN_REVIEW.md` | `27,947` | `73eda9941730584c97245ab9dbedaa4cc2811be33894857d820fe9e8cd0027a0` |
| `MANIFEST_9SITE_FROZEN` | `v10_7_cp117b_r12_9site_dem_intake/results_t1/manifest_9site_frozen.json` | `72,730` | `f84bcc9c52660268718e4a4b7f4188e4a9fdaeac9ef431b21ab832482795abfc` |
| `CP117B_R12_AUDIT` | `v10_7_cp117b_r12_9site_dem_intake/CP117B_R12_9SITE_ARCHIVE_INDEPENDENT_AUDIT.md` | `22,136` | `67cb8d032bc6950206139c70c069f6770a6147d4208c3238fc009ef51cf5a548` |
| `CP117B_GIS_CORE` | `v10_7_cp117b_r12_9site_dem_intake/cp117b_gis_core.py` | `124,901` | `b57ace142527d7122b5d1165ec3b40503f8d531e6d463f603de18f7a988038f7` |
| `CP117C_R1_REVIEW` | `v10_7_cp117c_9site_benchmark_run/CP117C_INDEPENDENT_READINESS_REVIEW.md` | `27,994` | `09bd3d6a4816c98def8866e33f5322cd7e55b794814070198ac41ca9f59d9ab0` |
| `E0_SOURCE_CPP` | `release_src/engine/space_lem.cpp` | `101,718` | `1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01` |
| `E0_LOCKED_DYLIB` | `preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib` *(read-only)* | `120,872` | `8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9` |
| `PERM4A0_SOURCE_CPP` | `v10_5_cp115b_r2_perm4a0_strang_omp/space_lem_v2.cpp` | `129,715` | `518cc8f7d537fe394bfb4fcd25ad117fd634cb7c29084bebe5459f281eb8410b` |
| `PERM4A0_BUILDER_PY` | `v10_5_cp115b_r2_perm4a0_strang_omp/build_space_lem_v2.py` | `5,371` | `adf3490f64f4a44a81e0ad4ba1c8ecfa246d2a3cd62ddcd7f8842daee7b75833` |
| `PERM4A1_SOURCE_CPP` | `v10_6_cp116b_perm4a1_voronoi_fv/space_lem_v2_fv.cpp` | `148,743` | `0d27d92cb0e7a503641f8093626ffc08a8be083df4883c0b5f64d24ae0dfe9b7` |
| `PERM4A1_BUILDER_PY` | `v10_6_cp116b_perm4a1_voronoi_fv/build_space_lem_v2_fv.py` | `5,482` | `7cfb8729e0d281cd38b5fb3384f031f20f9086296604d9fb0214745707731d7a` |

### 2.2 Frozen `9/9` Real-Terrain DEM Archive (`results_t1/frozen_dems/`)

| Site | Cand. | Split | Grid (`ny x nx`) | `z_outlet_m` | `.npz` Bytes | Verified SHA-256 | Track 2 `REGIME-P` Realization |
|---|---|---|---|---:|---:|---|---|
| `S1` | `S1` | `DEV_3_EXPOSED` | `273 x 322` | `425.4189` | `1,240,101` | `f5feaa7740b007f48a028df4da7d8b1c0af05a926b09a8482ef7d623a1d6414f` | `REGIME_G_SHARED` *(exact identity)* |
| `S2` | `S2-B` | `HOLDOUT_6_BLIND` | `234 x 342` | `452.4590` | `1,036,807` | `7070659b1139542e1469bdca55e3cb8632f1619a657adf3655db0f903fb06c03` | `REGIME_P_S2` |
| `S3` | `S3` | `HOLDOUT_6_BLIND` | `507 x 319` | `693.0703` | `2,048,467` | `26f014bf27b2e1e1dd1acb3ed8d1dec267b0961c12ba58866dbbd2570fe5d4a5` | `REGIME_P_S3` |
| `S4` | `S4` | `DEV_3_NEW` | `425 x 410` | `166.4524` | `2,181,139` | `67c21d5fa326f6b01017febcc807dadf8a40cffee913a76341d6bf1a9fdd8765` | `REGIME_P_S4` |
| `S5` | `S5-B` | `HOLDOUT_6_BLIND` | `266 x 325` | `427.4352` | `1,114,708` | `3cc217b2228340a2f10fb16047499b63a24618578840745f3224b9a05d989921` | `REGIME_P_S5_S6_SHARED` *(exact identity)* |
| `S6` | `S6` | `HOLDOUT_6_BLIND` | `243 x 292` | `313.5190` | `893,382` | `456aecac9c9816dc72399c0975b51160b3d0e40527c13496d0a9150ad4919c6a` | `REGIME_P_S5_S6_SHARED` *(exact identity)* |
| `S7` | `S7` | `HOLDOUT_6_BLIND` | `414 x 567` | `2039.3229` | `2,870,363` | `12d3bb9041d00ee71a75362f44eb758f59435cf72f521240cc25ba7a0b6dc509` | `REGIME_P_S7` |
| `S8` | `S8-B` | `DEV_3_NEW` | `389 x 477` | `429.1850` | `2,401,026` | `8f146b51d954698d399c89e149657227d83c630401810a49e86113f15e42a10f` | `REGIME_P_S8` |
| `S9` | `S9` | `HOLDOUT_6_BLIND` | `311 x 387` | `145.7132` | `1,519,668` | `8df47e0cef1c8be608c214591185f89b3ce2e0ea80b62e7183290a0b6e100aaf` | `REGIME_P_S9` |

### 2.3 Out-of-Tree Compiled R2 Solver Binaries (`build/`)

Compiled cleanly with `-O3 -std=c++17 -Wall -Wextra -Werror -fno-math-errno -fno-fast-math -shared -fPIC` + OpenMP (`0` compiler warnings/errors; runtime `OMP_NUM_THREADS=1` per worker under `P = 4` process pool):

| Solver | Binary Location | Bytes | Verified SHA-256 | ABI Sizes (`SimConfig` / `FVConfig` / `SimDiagnostics` / `FVDiagnostics`) |
|---|---|---:|---|---|
| `E0_LOCKED` | `preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib` *(read-only)* | `120,872` | `8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9` | `728 B` / — / `104 B` / — |
| `PERM_4A0` | `build/libspace_lem_v2_518cc8f7d537.dylib` | `138,768` | `635874a6a5dbcecb29a748bcfc17d7cd6047447205fc85f72b730b97c763db68` | `736 B` / — / `128 B` / — |
| `PERM_4A1` | `build/libspace_lem_v2_fv_0d27d92cb0e7.dylib` | `163,200` | `c869a223e932704f723557b4817153ff8c3176f1fbc52eece314427b3a16410c` | `736 B` / `40 B` / `128 B` / `96 B` |

---

## 3. Live `A1` Rectangular `273 x 322` `z0 > 0` Smoke Parity Gate (`PASS`)

Executed live via `run_cp117c_9site_benchmark.py --mode smoke-a1` on real frozen `S1` (`ny = 273, nx = 322`, `cfg.z0 = 425.4188928222656 m`, `IC_BC`, `omega_crit = 0.0`, `lith_mode = 0`) across `E0_LOCKED`, `PERM_4A0`, and `PERM_4A1` (`0`-step & `5`-step, total wall time **`4.007 s < 15.0 s`**; receipt saved at `build/cp117c_smoke_a1_receipt.json`):

| `A1` Gate Metric | `E0_LOCKED` (`0` / `5` step) | `PERM_4A0` (`0` / `5` step) | `PERM_4A1` Voronoi FV (`0` / `5` step) | Threshold & Result |
|---|---|---|---|---|
| `euler_chi` / `n_nodes` / `n_tris` | — | — | `1` / `86,298` / `171,408` | `euler_chi == 1` — **PASS** |
| `n_neg_L_edges` / `n_obtuse_outside` / `n_missed_pixels` | — | — | `0` / `0` / `0` | All `== 0` — **PASS** |
| `area_rel_err` / `min_d_ij / h` | — | — | `5.325e-15` / `0.7245` | `<= 1e-12` & `>= 0.50` — **PASS** |
| Outer-ring pinning (`ring_err_m` / `fv_ring_err_m`) | `0.000e+00` / `0.000e+00` | `0.000e+00` / `0.000e+00` | **`0.000e+00`** / **`0.000e+00`** | `<= 1e-12 m` — **PASS** |
| `fv_init_proj_rms_basin_m` (`M_BASIN` / full ROI) | `0.0` (0-step) | `0.0` (0-step) | **`0.03605 m`** (`0.30325 m` ROI collar) | `<= 0.10 m` basin (`<= 0.50 m` ROI) — **PASS** |
| `cum_rel_mass_residual` | `0.0` / `3.299e-12` | `0.0` / `1.064e-12` | `0.0` / `1.133e-12` | `<= 1e-11` — **PASS** |
| `max_step_rel_mass_residual` | `0.0` / `1.615e-11` | `0.0` / `3.170e-11` | `0.0` / `1.618e-11` | `<= 1e-10` — **PASS** |
| `eta_RH_err_m` | `0.0` / `0.0` | `0.0` / `0.0` | `0.0` / `4.547e-13` | `<= 1e-10 m` — **PASS** |
| `5`-step `M_BASIN` RMS vs `E0_LOCKED` | `0.0` | `0.00334 m` | `0.16031 m` | Cross-solver parity — **PASS** |

---

## 4. Empirical Real-DEM Disk Budget (`HB-1`), Zero-Washout Proof (`HB-2`) & Media Contract (`HB-3`)

### 4.1 Empirically Measured Real-DEM Disk Projection (`T4`, `149.09 MiB <= 180.0 MiB`)

Measured directly in `T4` from live `S1` `5`-step `PERM_4A-1` `float64(eta)` output, high-entropy `240 x 240` `(eta, H)` `float64` output, and real-DEM PNGs rendered across ALL `9/9` frozen 3DEP basins (using highest-entropy largest site `S8` as worst-case per-site multiplier):

| Results Category | Schema / DPI Specification | Empirical Measurement (`T4`) | Count | Worst-Case Projected Size |
|---|---|---|---:|---:|
| Track 1 `.npz` archives | `float64(eta)` only (`max/mean H` in JSON) | `7.452 B/cell` x `8,107,244` run-cells | `60` | **`57.61 MiB`** |
| Track 2 `.npz` archives | `float64(eta, H)` compressed (`N6`) | `max(measured, 0.775 MiB)` per run | `50` | **`41.02 MiB`** |
| `3 x 3` Paired-Card Grids | `115 DPI`, `2127 x 1552 px`, cap `<= 4.0 MiB` | `T1: 2.30 MiB`, `T2: 2.97 MiB` | `8` (`4` T1 + `4` T2) | **`21.10 MiB`** |
| Zoomable 3-Panel Site Plates | `120 DPI`, `1860-1896 x 672-696 px`, cap `<= 1.2 MiB` | `T1 S8: 0.69 MiB`, `T2 S8: 0.79 MiB` | `36` (`18` T1 + `18` T2) | **`26.69 MiB`** |
| Error Trend Plates | `135 DPI`, cap `<= 2.5 MiB` | `T1: 0.086 MiB`, `T2: 0.084 MiB` | `2` (`1` T1 + `1` T2) | **`0.17 MiB`** |
| CSVs, Meta JSONs & Summaries | UTF-8 CSV + JSON (`0` forbidden Track 2 keys) | Conservative envelope | — | **`2.50 MiB`** |
| **WORST-CASE GRAND TOTAL** | **`finalize()` enforces `<= 180.0 MiB` (`188,743,680 B`)** | **Real `9/9` DEM empirical proof** | **`110` runs + `46` PNGs** | **`149.09 MiB` (`30.91 MiB` headroom)** |

### 4.2 Exact `46`-PNG Media Contract (`HB-3`, `CP117A_R2` §5.4)

- **`8` `3 x 3` Paired-Card Grids** (`results/media/`):
  - Track 1 (`4`): `cp117c_t1_regime_g_e0_3x3.png`, `cp117c_t1_regime_g_perm4a1_3x3.png`, `cp117c_t1_regime_p_e0_3x3.png`, `cp117c_t1_regime_p_perm4a1_3x3.png`
  - Track 2 (`4`): `cp117c_t2_regime_g_e0_3x3.png`, `cp117c_t2_regime_g_perm4a1_3x3.png`, `cp117c_t2_regime_p_e0_3x3.png`, `cp117c_t2_regime_p_perm4a1_3x3.png`
- **`36` Zoomable High-Res Per-Site 3-Panel Plates** (`results/media/`):
  - `track1_regime_p_e0/` (`9` sites, `E0_LOCKED (Cartesian)` — Ground Truth, Simulation, `0.0 m`-centered `RdBu_r` Spatial Residual)
  - `track1_regime_p_perm4a1/` (`9` sites, `PERM_4A-1 (Voronoi FV)` — Ground Truth, Simulation, `0.0 m`-centered `RdBu_r` Spatial Residual)
  - `track2_regime_p_e0/` (`9` sites, `E0_LOCKED (Cartesian)` — Ground Truth `[0, vmax_shared]` `0.0%` clipped, Emergent Simulation, Paired Slope CDF & Relief Diff — ZERO pixel residuals)
  - `track2_regime_p_perm4a1/` (`9` sites, `PERM_4A-1 (Voronoi FV)` — Ground Truth `[0, vmax_shared]` `0.0%` clipped, Emergent Simulation, Paired Slope CDF & Relief Diff — ZERO pixel residuals)
- **`2` Strictly Separate Error Trend Plates** (`results/media/`):
  - `cp117c_track1_9site_error_trend.png` (Track 1 `RMSE_m` + `F1_50m` & `E_grid_iso`)
  - `cp117c_track2_9site_error_trend.png` (Track 2 scale-matched `W1(slope)` + `E_grid_iso_full`)

---

## 5. Wave Execution Plan (`110` Unique Runs; `12` Exact-Identity Reuse Savings)

| Wave | CLI Mode | Unique Runs | Est. Wall (`P = 4`) | Completeness Stamp |
|---|---|---:|---:|---|
| **Wave 1** | `--mode wave1-track1 --workers 4` | `60` | `10–14 min` | `COMPLETE (9/9)` Track 1 |
| **Wave 2** | `--mode wave2-track2-dev3 --workers 4` | `20` | `40–46 min` | `INCOMPLETE (3/9 REGIME-P)` |
| **Wave 3A** | `--mode wave3-track2-holdout --subwave 3a --workers 4` | `18` | `33–38 min` | `INCOMPLETE (7/9 REGIME-P)` |
| **Wave 3B** | `--mode wave3-track2-holdout --subwave 3b --workers 4` | `12` | `22–26 min` | `COMPLETE (9/9)` Track 2 |
| **Finalize** | `--mode finalize` | `0` | `< 5 s` | `FINALIZED_0O444` (`<= 180.0 MiB`) |

```bash
# Readiness verification (already passed offline; 0 full sweeps):
PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117c_r2_9site_benchmark_run/test_cp117c_readiness.py
PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117c_r2_9site_benchmark_run/run_cp117c_9site_benchmark.py --mode dry-run
PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117c_r2_9site_benchmark_run/run_cp117c_9site_benchmark.py --mode smoke-a1

# Production waves (DO NOT RUN UNTIL INDEPENDENT READINESS APPROVAL):
PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117c_r2_9site_benchmark_run/run_cp117c_9site_benchmark.py --mode wave1-track1 --workers 4
PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117c_r2_9site_benchmark_run/run_cp117c_9site_benchmark.py --mode wave2-track2-dev3 --workers 4
PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117c_r2_9site_benchmark_run/run_cp117c_9site_benchmark.py --mode wave3-track2-holdout --subwave 3a --workers 4
PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117c_r2_9site_benchmark_run/run_cp117c_9site_benchmark.py --mode wave3-track2-holdout --subwave 3b --workers 4
PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117c_r2_9site_benchmark_run/run_cp117c_9site_benchmark.py --mode finalize
```
