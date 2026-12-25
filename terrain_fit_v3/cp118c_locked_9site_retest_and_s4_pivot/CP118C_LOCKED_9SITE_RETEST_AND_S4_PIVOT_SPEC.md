# `CP118-C` (`LOCKED-9SITE-RETEST-AND-S4-PIVOT-V1`) — Preregistered Locked 9-Site Retest & Strictly Separated `DEV-3` `S4` Mild-Stratigraphy Pivot Specification

> **PREREGISTRATION, EPISTEMIC DISCLOSURE & FIREWALL LOCK BANNER:**
> `CP118-C / LOCKED_DEV3_TO_9SITE_RETEST (EVAL_RETEST_EXPOSED_6 — NOT INDEPENDENT UNSEEN VALIDATION) — ALL 9-SITE PARAMETERS (CP118C-T1-ULOW AND CP118C-T2-KFV072) WERE STRICTLY SELECTED FROM GUARD-CLEAN DEV-3 (S1, S4, S8) WINNERS CERTIFIED IN CP118-B R2 (68d52ea8...) WITH ZERO TUNING ON EVAL_RETEST_EXPOSED_6 (S2, S3, S5, S6, S7, S9) AND ARE CRYPTOGRAPHICALLY LOCKED BEFORE EXECUTION ON THE FROZEN PERM_4A-1 VORONOI FV ENGINE (space_lem_v2_fv.cpp 0d27d92c..., PRE-BUILT BINARY c869a223...) — STRICT THREE-WAY FIREWALL: (1) TRACK 1 (B9-DEM-RECON) VS TRACK 2 (B9-NEARFLAT, 0% B0, SCALE-FREE ONLY, ZERO PIXEL RESIDUALS/RMSE/F1/CHAMFER), (2) UNIFORM-ROCK 9-SITE TRACK 2 SCOREBOARD VS STRICTLY SEPARATED DEV-3 S4 MILD-STRATIGRAPHY PIVOT (Block S4-STRAT-R2, S4 ONLY, HARD-BANNED FROM 9-SITE SCOREBOARD & MECE VERDICT), AND (3) EXPLICIT EVAL_RETEST_EXPOSED_6 DISCLOSURE ON EVERY SUMMARY JSON, 3x3 GRID, PER-SITE PLATE, AND PROGRESSION TREND — ZERO C++ EDITS, ZERO NETWORK ACCESS, ZERO UPSTREAM MUTATIONS (33/33 SHA-256 PINS VERIFIED), 37 BOUNDED OFFLINE RUNS (9 T1 + 24 T2 + 4 S4 PIVOT), 24 MANDATORY PNGs, HARD DISK CAP <= 140.0 MiB, 0o444 FREEZE ON FINALIZE.`

- **Checkpoint ID:** `CP118-C` (Preregistered Design & Offline Readiness -> Locked Execution & Finalization)
- **Scope ID:** `LOCKED-9SITE-RETEST-AND-S4-PIVOT-V1`
- **Epistemic Stamp (Mandatory Everywhere):** `LOCKED_DEV3_TO_9SITE_RETEST (EVAL_RETEST_EXPOSED_6 — NOT INDEPENDENT UNSEEN VALIDATION)`
- **Package Path (Repo-Relative):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_8_cp118c_locked_9site_retest_and_s4_pivot/`
- **Execution Discipline:** Always invoke Python with `PYTHONDONTWRITEBYTECODE=1 python3 -B` (`0` `__pycache__`/`.pyc`, `0` `/tmp/*cp118c*` leftovers, `OMP_NUM_THREADS=1` per worker at `P = 4`).

---

## 1. Epistemic Governance & Strict Three-Way Firewall

1. **Honest Exposure Labeling (`EVAL_RETEST_EXPOSED_6`):** Because `CP117-C R2` (`365010f1…`, audit `26f10249…`) previously evaluated `S2, S3, S5, S6, S7, S9`, those six sites are NEVER designated as an independent unseen validation split. Across every spec section, Python module, CSV column, JSON summary, `3 x 3` grid, per-site plate, and progression trend chart:
   - `S1, S4, S8` are labeled **`DEV-3`**.
   - `S2, S3, S5, S6, S7, S9` are labeled **`EVAL_RETEST_EXPOSED_6`**.
   - All 9 sites combined are labeled **`ALL-9`**.
   - Every 9-site summary JSON, `3 x 3` grid, per-site plate, and progression trend carries the verbatim stamp:
     **`LOCKED_DEV3_TO_9SITE_RETEST (EVAL_RETEST_EXPOSED_6 — NOT INDEPENDENT UNSEEN VALIDATION)`**.
2. **Zero Tuning on `EVAL_RETEST_EXPOSED_6`:** Both locked 9-site parameter rules (`CP118C-T1-ULOW` and `CP118C-T2-KFV072`) come verbatim from the guard-clean `DEV-3` winners certified in `CP118-B R2` (`CP118B_R2_OUTCOME_AND_MEDIA_INDEPENDENT_AUDIT.md`, SHA-256 `68d52ea8…`; `cp118_master_summary.json`, SHA-256 `4eb42db8…`) with zero per-site tuning and zero feedback from `S2, S3, S5, S6, S7, S9`.
3. **Track 1 vs Track 2 Metric Firewall (`FORBIDDEN_KEY_RE`):** Track 2 (`B9-NEARFLAT`, `0% B0`) permits scale-free metrics only; any georegistered key (`RMSE`, `Delta_RMSE`, `SS_B0`, `F1_50m`, `Chamfer`, `pixel_resid`) raises `MetricFirewallError`.
4. **Uniform-Rock 9-Site Scoreboard vs `DEV-3` `S4` Stratigraphy Pivot Firewall (`ScoreboardIsolationError`):** `Block S4-STRAT-R2` (`4` runs on `S4` only, `lith_mode >= 1`) is stored strictly in its own CSV (`cp118c_s4_strat_pivot_metrics.csv`), JSON (`cp118c_s4_strat_pivot_summary.json`), and 2 media plates, and is **HARD-BANNED** from the 9-site uniform-rock Track 2 scoreboard, aggregates, paired comparisons, `3 x 3` grid, progression trend, and MECE verdict. Passing any `S4-STRAT-R2` or `lith_mode >= 1` row into any 9-site Track 2 aggregator or verdict evaluator raises `ScoreboardIsolationError`.
5. **Absolute Upstream Immutability & Public-Export Hygiene:** `0` modifications to any existing directory (`CP108–CP117`, `v10_8_cp118_dev3_diagnostics/`, `v10_8_cp118_r2_dev3_diagnostics/`, `space_lem_v2_fv.cpp` `0d27d92c…`, `git_stage_cp88_official_32cf374a`). Strictly repo-relative POSIX paths in all saved JSON summaries (`H-1` closed), atomic PNG writes via `.tmp` + `os.replace()` (`NB-2`), `HB-1` atomic failure-receipt isolation across all waves and `finalize`, and `0` public-export hygiene hits.

---

## 2. Cryptographically Pinned Immutable Upstream Anchors (`33 / 33` SHA-256 Pins)

### 2.1 Upstream `CP117` & Frozen `PERM_4A-1` Solver Anchors (`12 / 12`)

| # | Pin Key | Repo-Relative Path (under `phase3_local_detail/`) | Bytes | Exact SHA-256 |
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

### 2.2 Frozen `9 / 9` `BENCH-9SITE-V1` 25 m UTM DEM Archive (`results_t1/frozen_dems/`)

| # | Site | Cand. | `CP118-C` Split Group | Grid (`ny x nx`) | `z_outlet_m` | Bytes | Exact SHA-256 |
|---:|---|---|---|---:|---:|---:|---|
| 13 | `S1` | `S1` | `DEV-3` | `273 x 322` | `425.4189` | `1,240,101` | `f5feaa7740b007f48a028df4da7d8b1c0af05a926b09a8482ef7d623a1d6414f` |
| 14 | `S2` | `S2-B` | `EVAL_RETEST_EXPOSED_6` | `234 x 342` | `452.4590` | `1,036,807` | `7070659b1139542e1469bdca55e3cb8632f1619a657adf3655db0f903fb06c03` |
| 15 | `S3` | `S3` | `EVAL_RETEST_EXPOSED_6` | `507 x 319` | `693.0703` | `2,048,467` | `26f014bf27b2e1e1dd1acb3ed8d1dec267b0961c12ba58866dbbd2570fe5d4a5` |
| 16 | `S4` | `S4` | `DEV-3` | `425 x 410` | `166.4524` | `2,181,139` | `67c21d5fa326f6b01017febcc807dadf8a40cffee913a76341d6bf1a9fdd8765` |
| 17 | `S5` | `S5-B` | `EVAL_RETEST_EXPOSED_6` | `266 x 325` | `427.4352` | `1,114,708` | `3cc217b2228340a2f10fb16047499b63a24618578840745f3224b9a05d989921` |
| 18 | `S6` | `S6` | `EVAL_RETEST_EXPOSED_6` | `243 x 292` | `313.5190` | `893,382` | `456aecac9c9816dc72399c0975b51160b3d0e40527c13496d0a9150ad4919c6a` |
| 19 | `S7` | `S7` | `EVAL_RETEST_EXPOSED_6` | `414 x 567` | `2039.3229` | `2,870,363` | `12d3bb9041d00ee71a75362f44eb758f59435cf72f521240cc25ba7a0b6dc509` |
| 20 | `S8` | `S8-B` | `DEV-3` | `389 x 477` | `429.1850` | `2,401,026` | `8f146b51d954698d399c89e149657227d83c630401810a49e86113f15e42a10f` |
| 21 | `S9` | `S9` | `EVAL_RETEST_EXPOSED_6` | `311 x 387` | `145.7132` | `1,519,668` | `8df47e0cef1c8be608c214591185f89b3ce2e0ea80b62e7183290a0b6e100aaf` |

### 2.3 Certified `CP118-B R2` Audit, Summaries & `5` Bit-Parity Reference `.npz` Anchors (`12 / 12`)

| # | Pin Key | Repo-Relative Path (under `v10_8_cp118_r2_dev3_diagnostics/`) | Bytes | Exact SHA-256 |
|---:|---|---|---:|---|
| 22 | `CP118B_R2_SPEC` | `CP118A_R2_DEV3_DIAGNOSTICS_PREREGISTRATION_AND_SPEC.md` | `27,255` | `8655e90915a2fbc0b7ae6b10d071fe426df28543225963a0f8563d3a8f2086f7` |
| 23 | `CP118B_R2_OUTCOME_AUDIT` | `CP118B_R2_OUTCOME_AND_MEDIA_INDEPENDENT_AUDIT.md` | `28,900` | `68d52ea8642120830c7c1c481ab2faa586519869fd92a01b3a1ea678ef8b7ae0` |
| 24 | `CP118B_R2_MASTER_JSON` | `results/cp118_master_summary.json` | `34,679` | `4eb42db8cf475a113f221c420487369bf3e7e9564716b6e29862beba71f40720` |
| 25 | `CP118B_R2_TRACK1_CSV` | `results/cp118_track1_metrics.csv` | `23,591` | `81dd2b5a6a46cf38e52dab7ba2d0e6508f87f73ccf0b1ce70ccfd07f7677085b` |
| 26 | `CP118B_R2_TRACK2_CSV` | `results/cp118_track2_metrics.csv` | `20,117` | `3b98f15022d6c762dea5ac88df903d91e8b3c15f758b42f82db7524b12ba22af` |
| 27 | `CP118B_R2_TRACK1_SUMMARY` | `results/cp118_track1_summary.json` | `14,842` | `0675a374f2bf1045bc722466a0ce2263dc48d50c57e0b513dca1bf1de2d3f7e1` |
| 28 | `CP118B_R2_TRACK2_SUMMARY` | `results/cp118_track2_summary.json` | `17,420` | `06313064ca8559feb381b887a867637b6626570cbfdb96281cb233a243d5be5e` |
| 29 | `CP118B_PARITY_T1_S1` | `results/track1_npz/T1_REGD_ULOW_S1.npz` | `655,788` | `aae836171da23357b5ab574f4523f54f3be0c408b8d87bddc97ee409dd56e3f0` |
| 30 | `CP118B_PARITY_T1_S4` | `results/track1_npz/T1_REGD_ULOW_S4.npz` | `1,276,436` | `40a804dfa1d898f591bd033682ae516fd53ac7ec0a4e27750e41131340388f0e` |
| 31 | `CP118B_PARITY_T1_S8` | `results/track1_npz/T1_REGD_ULOW_S8.npz` | `1,377,602` | `8aba48e6b376fdc5192510d1b7e44beb42afa193a58893f79840d1f30f04c81a` |
| 32 | `CP118B_PARITY_T2_S1` | `results/track2_npz/T2_REGD_KFV072_S1.npz` | `788,235` | `46952ab7913e91d83a9add5ffe4c9c364a90f4bd5241fc43aae72df62385bed1` |
| 33 | `CP118B_PARITY_T2_S8` | `results/track2_npz/T2_REGD_KFV072_S8.npz` | `789,136` | `5e0354dc427cdcf0f96a3a9ad302ef4dc7068287c1071b09cd9cd3d4017f4a83` |

---

## 3. Exact Preregistered `37`-Run Experimental Matrix (`PERM_4A-1`, `P = 4`, `OMP_NUM_THREADS = 1`)

### 3.1 Part 1 — Locked One-Shot 9-Site Track 1 Retest (`CP118C-T1-ULOW`, `9` Runs, `--mode wave1-t1`)

- **Locked Universal `DEV-3` Rule (`T1-REGD-ULOW` from `CP118-B` `68d52ea8…`, ZERO Per-Site Tuning):**
  - Base: exact `CP117` Track 1 `REGIME-P` `PERM_4A-1` (`cfg.z0 = float(z_outlet_m)`, `n_steps = 300`, `T_1k = 150 kyr / lambda_eff,k`, `dt_1k = 500 yr / lambda_eff,k`, `fv_mesh_seed = 1001`, `routing_mode = 2`, `mfd_p = 2.0`, `A_crit = 0.0`, `lith_mode = 0`, `S_crit = 1.25`).
  - Universal locked transform across all `9/9` sites (`S1..S9`):
    - `U_eff = 0.50 * U_lit,k`
    - `K_r_eff = K_s_eff = 1.25 * K_r1_prior,k`
    - `D_hill_eff = 0.40 * D_1_prior,k`
    - `omega_crit = 0.50 * (U_eff / K_r_eff)` *(exact dimensionless stream-power ratio)*

| Run ID | Site | Split Group | `U_eff` (`m/yr`) | `K_r = K_s` | `D_hill` (`m^2/yr`) | `omega_crit` | `T_1` (`kyr`) | `dt_1` (`yr`) | `cfg_hash` Parity |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `CP118C_T1_ULOW_S1` | `S1` | `DEV-3` | `1.500e-4` | `1.250000e-5` | `1.000000e-2` | `6.000000` | `150.000` | `500.00` | Matches `CP118-B` `f42a2ab6…` |
| `CP118C_T1_ULOW_S2` | `S2` | `EVAL_RETEST_EXPOSED_6` | `6.500e-5` | `3.750000e-6` | `3.076923e-3` | `8.666667` | `500.000` | `1666.67` | Locked zero-tune |
| `CP118C_T1_ULOW_S3` | `S3` | `EVAL_RETEST_EXPOSED_6` | `1.350e-5` | `9.000000e-7` | `8.846154e-4` | `7.500000` | `2083.333` | `6944.44` | Locked zero-tune |
| `CP118C_T1_ULOW_S4` | `S4` | `DEV-3` | `1.250e-5` | `2.222222e-6` | `1.923077e-3` | `2.812500` | `843.750` | `2812.50` | Matches `CP118-B` `8199b44f…` |
| `CP118C_T1_ULOW_S5` | `S5` | `EVAL_RETEST_EXPOSED_6` | `1.125e-5` | `2.222222e-6` | `1.923077e-3` | `2.531250` | `843.750` | `2812.50` | Locked zero-tune |
| `CP118C_T1_ULOW_S6` | `S6` | `EVAL_RETEST_EXPOSED_6` | `1.125e-5` | `2.222222e-6` | `1.923077e-3` | `2.531250` | `843.750` | `2812.50` | Locked zero-tune |
| `CP118C_T1_ULOW_S7` | `S7` | `EVAL_RETEST_EXPOSED_6` | `4.000e-5` | `3.750000e-6` | `2.538462e-3` | `5.333333` | `500.000` | `1666.67` | Locked zero-tune |
| `CP118C_T1_ULOW_S8` | `S8` | `DEV-3` | `5.000e-5` | `3.750000e-6` | `2.538462e-3` | `6.666667` | `500.000` | `1666.67` | Matches `CP118-B` `7f302670…` |
| `CP118C_T1_ULOW_S9` | `S9` | `EVAL_RETEST_EXPOSED_6` | `7.500e-6` | `2.500000e-6` | `2.692308e-3` | `1.500000` | `750.000` | `2500.00` | Locked zero-tune |

- **Self-Verification Parity Gate (`DEV-3`):** `CP118C_T1_ULOW_{S1,S4,S8}` `.npz` `eta` arrays MUST match pinned `CP118-B` `T1_REGD_ULOW_{S1,S4,S8}.npz` to **`0.000e+00 m`** (exact bit-for-bit determinism).
- **Explicit Trade-Off Pre-Disclosure:** On `DEV-3`, `T1-REGD-ULOW` flipped `S4` to `PASS` and improved median `Delta_RMSE_vs_B0_m` by `-3.82 m` vs `CP117`, while raising `Dd_ratio` (`1.41–1.79` vs `CP117` `1.16–1.56`) due to reduced hillslope diffusivity (`0.40x D_hill`). All `CP118-C` tables, paired comparisons, and progression trends report `Dd_ratio` explicitly alongside `RMSE_m`, `Delta_RMSE_vs_B0_m`, `F1_50m`, `Chamfer_m`, `W1_slope`, and `E_grid_iso_basin`.

### 3.2 Part 2 — Locked One-Shot 9-Site Track 2 Retest (`CP118C-T2-KFV072`, `24` Unique Runs = `8` Realizations × `3` Seeds)

- **Wave Split:**
  - `--mode wave2-t2a` (`12` runs): `S1, S2, S3, S4` × `[s_1, s_2, s_3]`
  - `--mode wave3-t2b` (`12` runs): `S5_S6_SHARED, S7, S8, S9` × `[s_1, s_2, s_3]`
- **Locked Universal `DEV-3` Rule (`T2-REGD-KFV072` from `CP118-B` `68d52ea8…`, ZERO Per-Site Tuning):**
  - Base: exact `CP117` Track 2 `REGIME-P` `PERM_4A-1` (`240 x 240`, `8,000` steps, `z0 = 0.0`, `m_exp = 0.43`, `V_settle = 0.85`, `H_star = 0.50`, `phi = 0.30`, `F_f = 0.20`, `A_crit = 0.0`, `omega_crit = 0.0`, `lith_mode = 0`, `joint_amp = 0.0`, pink-noise seeds `(s_1, s_2, s_3)` paired `1:1` with `fv_mesh_seed in {1001, 1002, 1003}`).
  - Universal locked Voronoi fluvial-efficiency recalibration across all `9/9` sites (`8` unique realizations):
    - **`K_r = 0.72 * K_r2_prior,k`**
    - **`K_s = 1.80 * K_r` (`== 0.72 * K_s2_prior,k`)**

| Realization ID | Scored Site(s) | Wave | `U` (`m/yr`) | `K_r` (`0.72x`) | `K_s` (`1.80*K_r`) | `D_hill` | `S_crit` | `T_2` (`Myr`) | `cfg_hash` Parity (`s_1`) |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `S1` | `S1` (`DEV-3`) | `wave2-t2a` | `3.000e-4` | `1.62000e-5` | `2.91600e-5` | `1.300e-2` | `0.89` | `4.000` | Matches `CP118-B` `1ad4fb85…` |
| `S2` | `S2` (`EXPOSED-6`) | `wave2-t2a` | `1.300e-4` | `4.86000e-6` | `8.74800e-6` | `4.000e-3` | `0.89` | `13.333` | Locked zero-tune |
| `S3` | `S3` (`EXPOSED-6`) | `wave2-t2a` | `2.700e-5` | `1.16640e-6` | `2.09952e-6` | `1.150e-3` | `0.89` | `55.556` | Locked zero-tune |
| `S4` | `S4` (`DEV-3`) | `wave2-t2a` | `2.500e-5` | `2.88000e-6` | `5.18400e-6` | `2.500e-3` | `0.78` | `22.500` | Locked zero-tune |
| `S5_S6_SHARED` | `S5`, `S6` (`EXPOSED-6`) | `wave3-t2b` | `2.250e-5` | `2.88000e-6` | `5.18400e-6` | `2.500e-3` | `0.78` | `22.500` | Exact `S5`/`S6` identity |
| `S7` | `S7` (`EXPOSED-6`) | `wave3-t2b` | `8.000e-5` | `4.86000e-6` | `8.74800e-6` | `3.300e-3` | `0.95` | `13.333` | Locked zero-tune |
| `S8` | `S8` (`DEV-3`) | `wave3-t2b` | `1.000e-4` | `4.86000e-6` | `8.74800e-6` | `3.300e-3` | `0.95` | `13.333` | Matches `CP118-B` `8dbc6990…` |
| `S9` | `S9` (`EXPOSED-6`) | `wave3-t2b` | `1.500e-5` | `3.24000e-6` | `5.83200e-6` | `3.500e-3` | `0.65` | `20.000` | Locked zero-tune |

- **Self-Verification Parity Gate (`DEV-3`):** `CP118C_T2_KFV072_S1_s_1` and `CP118C_T2_KFV072_S8_s_1` `.npz` `eta` AND `H` arrays MUST match pinned `CP118-B` `T2_REGD_KFV072_{S1,S8}.npz` to **`0.000e+00 m`**.
- **Pre-Disclosed Physical Trade-Off:** Lowering `K_r` universally by `0.72x` raises equilibrium emergent relief across all `9` sites; this is expected to improve steep under-relieved basins (`S1, S3, S5, S7, S8`) while potentially increasing relief overshoot on already-elevated or subdued-relief basins (`S2, S4, S6, S9`). All `9` sites are scored honestly under exact `CP117` Track 2 MECE rules with zero post-hoc adjustments.

### 3.3 Part 3 — Strictly Separated `DEV-3` `S4` Mild-Stratigraphy Pivot (`Block S4-STRAT-R2`, `4` Runs on `S4` ONLY, `--mode wave1b-s4-pivot`)

- **Physical Motivation (Directly Addressing Certified `CP118-B` Negative `H2-A` & Audit Note `NB-A3`):** Strong horizontal caprock (`K_ratio = 0.15–0.20`, `70 m` summit bed) fixed `S4` relief and `Dd` and widened `slope_IQR`, but left flat undissected central mesas (`HI = 0.631–0.694` vs obs `0.536`, depressing `slope_q50` to `0.080–0.175` vs obs `0.354`). `Block S4-STRAT-R2` tests milder two-bed contrast (`K_ratio = 0.40–0.55`) and a pre-breached mid-wall sandstone bench (`[82.5, 127.5] m` with top `[128, 165] m` in shale so no flat summit mesa forms), alongside a matched buried negative control (`lith_z_mid = -900.0 m`, `hard_frac < 1e-8`).
- **Common Fixed `S4` Track 2 Base (`S4` ONLY, `240 x 240`, `8,000` steps, `U = 0.025 mm/yr`, `T = 22.50 Myr`, `U*T = 562.5 m`, `S_crit = 0.78`, `seed_id = s_1`, `fv_mesh_seed = 1001`, `lith_dip_deg = 0.0`, `lith_plunge_y = 0.0`, `lith_trans_w = 12.0 m`, `lith_log_blend = 1`, `cliff_diff_enable = 1`, `S_cliff = 0.95`):**

| Arm ID | Role | `K_r,shale` (`m^0.14/yr`) | `K_s` (`1.80*K_r`) | `D_hill` (`m^2/yr`) | `lith_mode` | Bed 1 (`z_T` / `z_mid` / `thick` / `K_ratio`) | Bed 2 (`z_T` / `offset` / `thick` / `K_ratio`) | `cliff_D_gamma` | `q(S_cliff)/U` (`m`, vs `255 m`) |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| `S4_LITH2_MILD40` | `stratigraphy` | `5.40e-6` (`1.35x`) | `9.72e-6` | `1.500e-3` (`0.60x`) | `2` | `135 m` / `-427.5 m` / `40 m` / `0.40` | `55 m` / `-80.0 m` / `20 m` / `0.45` | `0.45` | **`314.22 m`** (`1.23x`) |
| `S4_LITH2_MILD50` | `stratigraphy` | `5.00e-6` (`1.25x`) | `9.00e-6` | `1.375e-3` (`0.55x`) | `2` | `135 m` / `-427.5 m` / `40 m` / `0.50` | `55 m` / `-80.0 m` / `20 m` / `0.55` | `0.50` | **`320.04 m`** (`1.26x`) |
| `S4_LITH1_MIDBENCH` | `stratigraphy` | `5.20e-6` (`1.30x`) | `9.36e-6` | `1.375e-3` (`0.55x`) | `1` | `105 m` / `-457.5 m` / `45 m` / `0.35` | — *(top `[128, 165] m` pre-breached shale)* | `0.45` | **`288.04 m`** (`1.13x`) |
| `S4_MILD_NC_BURIED` | `negative_control` | `5.40e-6` (`1.35x`) | `9.72e-6` | `1.500e-3` (`0.60x`) | `2` | `-337.5 m` / `-900.0 m` / `40 m` / `0.40` | `-417.5 m` / `-80.0 m` / `20 m` / `0.45` | `0.45` | **`314.22 m`** *(buried, `hf < 1e-8`)* |

---

## 4. Hard Numerical Guards, Falsifiable Gates & Three `2^3 = 8`-State MECE Classifiers

### 4.1 Hard Numerical Guards (`G_num`)
- **Track 1 (`9/9` runs):** `ok == True`, `rc == 0`, `diag.ok == 1`, `finite_ok == True`, `cum_rel_mass_residual <= 1e-11`, `ring_err_m <= 1e-12`, `frac_4nb_gt_Sc_pct <= 0.10%`, `max_H_final_m < 30.0 m`, `total_diff_substeps < 288,000`, Voronoi mesh `euler_chi == 1`, `n_neg_L_edges == 0`, `n_obtuse_outside == 0`, `n_missed_pixels == 0`, `area_rel_err <= 1e-12`.
- **Track 2 (`24/24` uniform-rock runs & `4/4` `S4-STRAT-R2` runs, `HB-2` local `face_Sc` guard):** `ok == True`, `rc == 0`, `diag.ok == 1`, `finite_ok == True`, `cum_rel_mass_residual <= 1e-12`, `ring_err_m <= 1e-12 m` (`0.0 m`), **`frac_4nb_gt_Sc_local_pct <= 0.10%` AND `max_s4_over_Sc_local <= 1.35`** (computed from exact per-cell `cell_Sc` & face average `face_Sc = 0.5*(cell_Sc[u] + cell_Sc[v])`, which equals scalar `S_crit,k` for uniform `lith_mode = 0`), and identical Voronoi mesh invariants.

### 4.2 Three Deterministic `2^3 = 8`-State MECE Classifiers
1. **Track 1 Locked 9-Site Retest (`CP118C-T1-ULOW`, Exact `CP117` §5.1A Rules on `EVAL_RETEST_EXPOSED_6`):**
   - `G_num`: all `9/9` sites `hard_guard_pass == True`.
   - `P_skill`: `EVAL_RETEST_EXPOSED_6` median `Delta_RMSE_vs_B0_m < 0.0` AND median `F1_50m > median F1_50m_B0`.
   - `P_rob`: `EVAL_RETEST_EXPOSED_6` `n_regress_gt_5pct <= 1` AND median `E_grid_iso_basin <= 1.25`.
   - Verdicts: `T1_ABORT_GUARD_FAIL` (`4` states) | `T1_PASS` (`1`) | `T1_MIXED` (`1`) | `T1_FAIL` (`2`).
2. **Track 2 Locked 9-Site Uniform-Rock Retest (`CP118C-T2-KFV072`, Exact `CP117` §5.1B Rules on `EVAL_RETEST_EXPOSED_6`):**
   - `G_num`: all `9/9` site 3-seed cohorts (`24/24` unique runs) `hard_guard_pass == True`.
   - `P_iso`: all `6/6` `EVAL_RETEST_EXPOSED_6` 3-seed cohorts satisfy `E_grid_iso_full <= 1.25` AND `E_grid_iso_crop160 <= 1.25`.
   - `P_morph`: `EVAL_RETEST_EXPOSED_6` median `W1_slope_sub <= 0.10` AND median `W1_z_norm_sub <= 0.10` AND worst-site `W1_slope_sub <= 0.18`.
   - Verdicts: `T2_ABORT_GUARD_FAIL` (`4` states) | `T2_ISOTROPY_AND_MORPH_PASS` (`1`) | `T2_ISOTROPY_PASS_MORPH_GAP` (`1`) | `T2_ISOTROPY_FAIL` (`2`).
   - *Strictly uniform-rock (`lith_mode = 0`) ONLY — `Block S4-STRAT-R2` is hard-banned.*
3. **Separated `DEV-3` `S4` Mild-Stratigraphy Pivot (`Block S4-STRAT-R2`, `S4` ONLY):**
   - `G_s4_num`: all `4/4` `Block S4-STRAT-R2` arms pass `HB-2` local `face_Sc` hard guards.
   - `P_s4_nc`: `S4_MILD_NC_BURIED` satisfies `max_hard_frac_final < 1e-8` (strictly buried host control).
   - `P_s4_mild` (**`H2_S4_MILD_PASS`**): at least one active arm (`S4_LITH2_MILD40`, `S4_LITH2_MILD50`, or `S4_LITH1_MIDBENCH`) beats BOTH `CP117` `S4` `PERM_4A-1` `s_1` (`W1_slope_sub = 0.126767`) AND matched `S4_MILD_NC_BURIED` on `W1_slope_sub`, achieves `W1_slope_sub <= 0.095`, keeps `hypsometric_integral in [0.45, 0.60]`, widens `slope_IQR >= 0.110`, keeps `abs_rel_R_err_sub <= 0.25`, maintains `E_grid_iso_full <= 1.25` & `E_grid_iso_crop160 <= 1.25`, and passes all local steepness guards (`<= 0.10%`, `<= 1.35x`).
   - Verdicts: `S4_STRAT_R2_ABORT_GUARD_FAIL` (`4` states) | `S4_STRAT_R2_CONTROL_FAIL` (`2`) | `S4_STRAT_R2_MILD_PASS` (`1`) | `S4_STRAT_R2_MILD_NULL` (`1`).

---

## 5. Mandatory `24`-PNG Media Contract & Execution Budgets

### 5.1 Exact `24`-PNG Media Deliverables (Under `results/media/`)
- **Track 1 9-Site Media (`11` PNGs):**
  - `bench9_cp118c_t1_3x3_PERM_4A1_T1_ULOW.png` (`3 x 3` paired cards, shared per-site elevation scale, red border on worst `EVAL_RETEST_EXPOSED_6` site, honest MECE banner, `EPISTEMIC_STAMP`).
  - `track1_ulow_sites/bench9_cp118c_t1_site_{S1..S9}_T1_ULOW.png` (`9` zoomable 3-panel plates: Ground Truth | Simulation | `0.0 m`-centered `Simulation - Ground Truth` residual + channels).
  - `cp118c_track1_9site_progression_trend.png` (multi-trial progression across `B0`, `CP117 E0_LOCKED (REGIME-P)`, `CP117 PERM_4A-1 (REGIME-P)`, `CP118C PERM_4A-1 (T1-ULOW)` covering `RMSE_m`, `Delta_RMSE_vs_B0_m`, `F1_50m`, `Dd_ratio`, `E_grid_iso_basin`; `V-1` figure-level top legend strip).
- **Track 2 9-Site Media (`11` PNGs, Strictly Scale-Free, `0` Pixel Residuals, `0.0%` White Washout):**
  - `bench9_cp118c_t2_3x3_PERM_4A1_T2_KFV072.png` (`3 x 3` paired cards, shared `vmax_shared_m` with `0.0%` clip, cyan `M_SUB_MATCH` contour, red border on worst `EVAL_RETEST_EXPOSED_6` site, honest MECE banner, `EPISTEMIC_STAMP`).
  - `track2_kfv072_sites/bench9_cp118c_t2_site_{S1..S9}_T2_KFV072.png` (`9` zoomable 3-panel plates: Ground Truth | Emergent Simulation | Scale-Free Slope CDF & relief diff with `V-2` adaptive non-overlapping callout box, ZERO pixel residuals).
  - `cp118c_track2_9site_progression_trend.png` (multi-trial progression across `CP117 E0_LOCKED (REGIME-P)`, `CP117 PERM_4A-1 (REGIME-P)`, `CP118C PERM_4A-1 (T2-KFV072)` covering `W1_slope_sub`, `E_grid_iso_full`, `abs_rel_R_err_sub`, `G5_n_passed_of_13_sub`; `V-1` top legend; ZERO RMSE/F1/Chamfer; ZERO `S4-STRAT-R2` data).
- **Separated `DEV-3` `S4` Mild-Stratigraphy Pivot Media (`2` PNGs, Strictly Separated From 9-Site Scoreboard):**
  - `cp118c_t2_s4_mild_strat_pivot_2x2.png` (`2 x 2` paired terrain + scale-free slope CDF showcase across all `4` `Block S4-STRAT-R2` arms vs frozen `S4` `obsH_25m`; `0.0%` clip, `V-2` non-overlapping callouts, ZERO pixel residuals).
  - `cp118c_t2_s4_strat_progression_trend.png` (chronological `S4` trial progression spanning `CP117 LITH0` -> `CP118-B LITH1/2` strong caprock -> `CP118-C MILD/MIDBENCH` + buried nulls across `W1_slope_sub`, `HI`, `slope_q50`, `slope_IQR`, `R_sub1_m`, `E_grid_iso_full`; `V-1` top legend).

### 5.2 Execution Waves & Hard Caps

| Wave | CLI Mode | Unique Runs | Est. Wall (`P = 4`) | Est. `.npz` Disk |
|---|---|---:|---:|---:|
| Dry-Run | `--mode dry-run --workers 4` | `0` | `< 2 s` | `0.00 MiB` |
| Wave 1 | `--mode wave1-t1 --workers 4` | `9` | `~5.3 min` | `~8.42 MiB` |
| Wave 1B | `--mode wave1b-s4-pivot --workers 4` | `4` | `~12.0 min` | `~3.20 MiB` |
| Wave 2 | `--mode wave2-t2a --workers 4` | `12` | `~39.0 min` | `~9.60 MiB` |
| Wave 3 | `--mode wave3-t2b --workers 4` | `12` | `~33.5 min` | `~9.60 MiB` |
| Finalize | `--mode finalize` | `0` | `< 45 s` | `~22.6 MiB` (`24` PNGs + CSV/JSON) |
| **Total** | **Hard caps: `<= 110.0 min` (`P = 4`), `<= 140.0 MiB`, `0o444` freeze** | **`37`** | **`~90.3 min`** | **`~53.4 MiB` (`~86.6 MiB` headroom)** |
