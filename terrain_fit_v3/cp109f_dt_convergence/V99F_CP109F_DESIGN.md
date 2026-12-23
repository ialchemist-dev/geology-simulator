# V99F CP109 / ATT-109-F: Elder Creek Pure Numerical Timestep-Convergence Verification (`dt = 500 -> 250 -> 100 yr` on Locked `K4` & `E3`) — Frozen Preregistration and Readiness

**Status:** FROZEN PREREGISTRATION AND READINESS PACKAGE. **No real trials have been run, and the `.dylib` has never been loaded by this package.** Execution is labelled **ATT-109-G** (trials `38–41`: `L1_K4_DT250_N600`, `L2_K4_DT100_N1500`, `L3_E3_DT250_N600`, `L4_E3_DT100_N1500`). The coordinator runs `execute` only after an independent readiness review (`V99F_CP109F_INDEPENDENT_READINESS_REVIEW.md`).

**Banner for every output:** SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL — PURE TIMESTEP-CONVERGENCE AUDIT (DT=250/100 YR ON LOCKED K4 AND E3) — NOT A HISTORICAL RECONSTRUCTION

Package: `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/`. Source of truth: `FROZEN_V99F_CP109F_SPEC.json` (`frozen_design` must equal the runner's `FROZEN`; `execute` refuses otherwise).

## 1. Scientific rationale (zero parameter tuning, zero Elder Creek overfitting) & exact C++ timestepping equations

Across all **37** prior certified Elder Creek trials (`ATT-108-B..N`, `ATT-109-C/E`), every independent outcome audit — including certified **ATT-109-E** (`V99D_CP109E_OUTCOME_INDEPENDENT_AUDIT.md`, sha256 `ec4503d0…`, `VERDICT: CERTIFIED_V99D_CP109E_OUTCOME`, `H_UPLIFT_OMEGA_DHILL = SUPPORTED`, `7/7` sub-clauses & `4/4` hard validity PASS) — explicitly carried the **`CP78` dynamic-DAG and operator-splitting `dt`-sensitivity caveat** (`dt = 500 yr`, `n_steps = 300`, zero timestep-convergence claim).

Before cryptographically locking **`theta_CP109` (`K4`)** for future owner-gated untouched complete-watershed blind transfer (`Gate-T0 → Gate-T1 → Gate-T2`, starting with `#1 U3b` Noland Creek, NC; requires Owner `PERM_1..3`), **ATT-109-F/G** performs a **pure numerical timestep-convergence audit (`H_DT_CONVERGENCE`)** with **ZERO parameter tuning or retuning**:
- **Locked Champion `K4` (`trial 37`, `ATT-109-E`):** `K_r = K_s = 3e-5`, `uniform_U = 3.0e-4 m/yr`, `omega_crit = 30.0`, `D_hill = 0.025`, `routing_mode = 2`, `mfd_p = 2.0`, `A_crit = 0.0`, `IC_BC` — refined `2×` (`L1`, `dt = 250 yr`, `n_steps = 600`) and `5×` (`L2`, `dt = 100 yr`, `n_steps = 1500`) over the **exact same `T = 150,000 yr` duration**.
- **Locked Baseline `E3` (`trial 12`, `ATT-108-F`):** `K_r = K_s = 1e-5`, `uniform_U = 1.5e-4 m/yr`, `omega_crit = 0.0`, `D_hill = 0.005`, `routing_mode = 2`, `mfd_p = 2.0`, `A_crit = 0.0`, `IC_BC` — refined `2×` (`L3`, `dt = 250 yr`, `n_steps = 600`) and `5×` (`L4`, `dt = 100 yr`, `n_steps = 1500`) over the **exact same `T = 150,000 yr` duration**.
- **Core scientific questions answered cleanly:** (1) Does `K4`'s terminal terrain surface contract monotonically in Cauchy RMS as `dt: 500 -> 250 -> 100 yr` (`<= 5.0 m` fine step, with exact 3-level empirical order `p_eff`)? (2) Do ALL `7` `H_UPLIFT_OMEGA_DHILL` criteria survive `5×` finer `dt = 100 yr` (`L2`)? (3) Does `K4` retain at least `1.50 m` of its `2.868 m` `dt = 500 yr` `M_CAL` RMSE advantage over paired `E3` at `dt = 100 yr` (`L4 - L2 >= 1.50 m`), proving the gain is not a `dt = 500 yr` discretization artifact?

### Exact C++ timestepping, dynamic PCG cap & conservation equations verified on unmodified `space_lem.cpp` (`1239dfd5…`)

Verified byte-exact (`0` C++ edits, `0` rebuilds) by `verify_cpp_dt_stepping_equations`, `verify_cpp_uplift_equations`, `verify_cpp_omega_crit_equations`, and `verify_cpp_dhill_equations`:
- **`L268–L269`, `L2094`, `L2206`, `L2208–L2209`:** `dt = cfg.duration_yr / static_cast<double>(cfg.n_steps);` (`500.0`, `250.0`, `100.0 yr`), `for (int step = 1; step <= cfg.n_steps; ++step)`, `frac = step / n_steps`.
- **`L417–L421`, `L747–L751`, `L2211–L2221` (uplift `n_steps`-invariance):** `val = cfg.uniform_U * cfg.duration_yr` (`45.0 m` on `K4` -> exact `2,439,000,000 m³`; `22.5 m` on `E3` -> exact `1,219,500,000 m³` across all `86,720` interior cells; `0.0 m` on `1,186` fixed Dirichlet perimeter ring cells), mathematically invariant to `n_steps`.
- **`L1890` (`max_newton = 12`), `L1999` (`max_cg = 80`), `L2247–L2248` (`diag.total_diff_substeps += diff_iters`):** Exact dynamic PCG cap scales linearly with `n_steps` as `12 × 80 × n_steps` (**`576,000`** for `n_steps = 600` [warning `>= 288,000`]; **`1,440,000`** for `n_steps = 1500` [warning `>= 720,000`]). AST-shared `diffusion_substeps_audit` (`288,000` for `300` steps) is preserved verbatim for `61/61` AST parity alongside companion `diffusion_substeps_audit_for_steps(diag, n_steps)`.
- **`L23–L30`, `L1379–L1651`, `L1704–L1856`, `L2056–L2074`, `L2177–L2183`, `L2234–L2235`, `L2276–L2282`:** Unmodified `softplus` `omega_crit` throttling, Roering nonlinear `D_hill` diffusion, IMFD dispatch, and exact solid+pore conservation (`phi = 0.3`).

### Exact 3-level Richardson convergence order & strict 1-key `["n_steps"]` isolation

Under asymptotic truncation error `eta(dt) = eta* + C · dt^p` on `{500, 250, 100 yr}`, the Cauchy ratio `R = RMS(eta_100 - eta_250) / RMS(eta_250 - eta_500)` satisfies exact non-uniform Richardson equation **`(1 - 0.4^p_eff) / (2^p_eff - 1) = R`** (`p_eff = 1.0 <=> R = 0.6000`; `p_eff = 2.0 <=> R = 0.2800`; `p_eff = 0.0 <=> R = ln(2.5)/ln(2) = 1.3219`).

| Item | Isolation / Parity Status | How Enforced |
|---|---|---|
| `obs`, `IC`, `M_BASIN` (`27,033`), `M_CAL` (`18,081`), `M_HOLD` (`8,952 = 3,199` W `+ 5,753` E), `OBS_MAIN_CH`, `OBS_DD_CH`, `IC_BC`, `M_BAND_CHANGED` | byte-identical; read by hash from `att108a_npz` (`43ac56e9…`) & `att108c_npz` (`21c5d62d…`), **zero local `.npz`** | fresh recomputation from pinned `obsH` (`955ff7d6…`): `array_equal`, `IC` diff `0.0 m`; `IC_BC == IC` on `M_BASIN` bbox |
| D8 metrics, striping, `4–8`-cell fluting, `CP103` steep slopes, channel-density diagnostics, `diffusion_substeps_audit`, solid+pore closure, `check_review`, `compare_block`, `select_candidate` | textually identical | **61 AST-verified definitions** identical across all **9** predecessors (`ATT-108-A..M`, `ATT-109-B`, `ATT-109-D`; `0` predecessor imports) |
| All 90 `SimConfig` fields for `L1..L4` | **`L1, L2` vs `K4 == ["n_steps"]`** (`300 → 600 / 1500`); **`L3, L4` vs `E3 == ["n_steps"]`** (`300 → 600 / 1500`); `duration_yr == 150,000.0` identical | `spec_parity_with_predecessors` + `validate_cfg_against_cpp` across all 90 fields for all 4 trials |
| `E0_LOCKED` dylib (`8196430a…`) & source (`1239dfd5…`) | unmodified, `0` C++ build | sha256 pinned; loaded only in spawned child during `execute`; 4 C++ source verifiers |
| Baseline `B0` & all 36 prior candidates (`C1..K4`) | identical; **not re-run** | all **37** historical rows reproduced bit-exact (`0.0` diff) from pinned `eta` archives before `results/` may exist |

## 2. Frozen diagnostics, 37-trial `rank_matched` bounds & complete 37-trial historical reference table

All `CP108`/`CP109` diagnostics are carried forward AST-identically alongside new surface Cauchy difference (`compute_surface_cauchy_diff`) and 3-level Richardson order (`estimate_effective_convergence_order`) diagnostics. Across all **37** historical trials (`1–37`), `|rank_matched_f1_50m − rank_matched_exact_n_f1_50m|` remains **`<= 0.0051` on `M_HOLD`** (max `0.005022` on `F1`) and **`<= 0.0090` across all 5 masks** (max `0.008944` on `G2 M_HOLD_WEST`). All **38 table rows** (`obs` + trials `1–37`, `380` cells) below are generated 100% programmatically from `att109e_trend_csv` (`267eded7…`), `FROZEN_V99F_CP109F_SPEC.json`, and all 9 certified run summaries (`att108b..n` + `att109c` + `att109e`), and verified cell-by-cell by `test_design_md_section2_table_parity`.

| # | Trial | `M_CAL` `RMSE` (`rmF1`) | `M_HOLD` `F50` (`P50`/`R50`) | `M_HOLD` `rmF1_50` (`W`/`E`) | `flute_4_8` (`masked`) | `E_grid_iso` | `Dd_basin` | `4nb>1.25` | `max_H` |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| — | `obs` | `0.00 (1.000)` | `1.000 (1.000/1.000)` | `1.0000 (1.0000/1.0000)` | `1.000 (1.000)` | `0.917` | `1.000` | `0` | `—` |
| 1 | `B0` | `54.64 (0.317)` | `0.248 (0.322/0.202)` | `0.2623 (0.3003/0.2333)` | `0.000 (0.000)` | `n/a` | `0.698` | `0` | `—` |
| 2 | `C1` | `57.95 (0.327)` | `0.245 (0.313/0.202)` | `0.2902 (0.3825/0.2476)` | `0.018 (0.013)` | `1.663` | `0.690` | `0` | `2.56` |
| 3 | `C2` | `55.52 (0.317)` | `0.241 (0.299/0.202)` | `0.2853 (0.3500/0.2417)` | `0.127 (0.087)` | `2.050` | `0.695` | `0` | `6.01` |
| 4 | `C3` (sel B) | `49.07 (0.295)` | `0.257 (0.318/0.215)` | `0.3464 (0.5140/0.2386)` | `0.769 (0.532)` | `3.144` | `1.002` | `0` | `6.55` |
| 5 | `C4` | `82.98 (0.294)` | `0.249 (0.297/0.215)` | `0.3136 (0.3940/0.2566)` | `2.029 (1.430)` | `3.698` | `1.261` | `4` | `25.58` |
| 6 | `D1` | `57.95 (0.325)` | `0.245 (0.313/0.202)` | `0.2902 (0.3825/0.2476)` | `0.018 (0.013)` | `1.663` | `0.693` | `0` | `11.67` |
| 7 | `D2` | `55.52 (0.318)` | `0.241 (0.299/0.202)` | `0.2853 (0.3500/0.2417)` | `0.127 (0.087)` | `2.050` | `0.693` | `0` | `10.06` |
| 8 | `D3` (sel D) | `48.74 (0.295)` | `0.257 (0.318/0.215)` | `0.3464 (0.5140/0.2386)` | `0.775 (0.537)` | `3.139` | `1.000` | `0` | `12.46` |
| 9 | `D4` | `88.41 (0.291)` | `0.249 (0.297/0.215)` | `0.3004 (0.3771/0.2566)` | `2.253 (1.615)` | **`3.617`** | `1.254` | `4` | `18.52` |
| 10 | `E1` | `57.81 (0.351)` | `0.233 (0.285/0.197)` | `0.2883 (0.3717/0.2001)` | `0.026 (0.018)` | `0.132` | `0.453` | `0` | `11.79` |
| 11 | `E2` | `54.90 (0.368)` | `0.257 (0.311/0.219)` | `0.2889 (0.5052/0.1701)` | `0.206 (0.142)` | `0.519` | `0.547` | `0` | `10.39` |
| 12 | **`E3` (sel F)** | **`46.61 (0.352)`** | `0.382 (0.420/0.351)` | `0.3859 (0.6449/0.2254)` | `1.590 (1.100)` | `1.147` | `1.104` | `0` | `9.92` |
| 13 | `E4` | `87.09 (0.338)` | `0.376 (0.378/0.373)` | `0.3698 (0.5233/0.2500)` | `6.301 (4.339)` | `1.460` | `1.449` | `57` | `14.97` |
| 14 | `F1` | `58.18 (0.359)` | `0.349 (0.463/0.281)` | `0.3451 (0.5567/0.2183)` | `0.032 (0.022)` | `0.151` | `0.460` | `0` | `13.04` |
| 15 | `F2` | `56.58 (0.400)` | `0.375 (0.402/0.351)` | `0.3682 (0.4825/0.2674)` | `0.245 (0.168)` | `0.518` | `0.611` | `0` | `12.94` |
| 16 | `F3` | `50.27 (0.393)` | `0.389 (0.365/0.417)` | `0.3536 (0.4756/0.2832)` | `1.484 (1.011)` | `0.915` | `1.048` | `0` | `18.91` |
| 17 | `F4` (sel H) | `45.72 (0.369)` | `0.444 (0.403/0.496)` | `0.4039 (0.4302/0.3906)` | `4.501 (3.073)` | `1.217` | `1.490` | `82` | **`25.87`** |
| 18 | `G1` | `58.54 (0.327)` | `0.227 (0.284/0.189)` | `0.2540 (0.2791/0.2361)` | `0.002 (0.002)` | `0.072` | `0.474` | `0` | `24.38` |
| 19 | `G2` | `56.13 (0.293)` | `0.260 (0.339/0.211)` | `0.2956 (0.4900/0.0910)` | `0.024 (0.017)` | `0.159` | `0.400` | `0` | `20.52` |
| 20 | `G3` (sel J) | `47.66 (0.366)` | `0.384 (0.463/0.329)` | `0.3638 (0.5812/0.2234)` | `0.172 (0.131)` | `0.771` | `0.603` | `0` | `17.35` |
| 21 | `G4` | `78.37 (0.346)` | `0.350 (0.348/0.351)` | `0.3615 (0.5751/0.2463)` | `1.785 (1.353)` | `1.051` | `1.397` | `0` | `11.16` |
| 22 | `H1` | `58.09 (0.316)` | `0.229 (0.282/0.193)` | `0.2604 (0.2488/0.2557)` | `0.009 (0.006)` | `0.070` | `0.478` | `0` | `17.50` |
| 23 | `H2` | `55.49 (0.341)` | `0.267 (0.341/0.219)` | `0.2845 (0.5041/0.0982)` | `0.068 (0.047)` | `0.320` | `0.436` | `0` | `16.34` |
| 24 | `H3` (sel L) | `46.82 (0.377)` | `0.356 (0.360/0.351)` | `0.3504 (0.5572/0.2251)` | `0.608 (0.431)` | `0.830` | `0.867` | `0` | `12.50` |
| 25 | `H4` | `82.73 (0.330)` | `0.379 (0.386/0.373)` | `0.3742 (0.6100/0.1918)` | `3.541 (2.508)` | `1.253` | `1.461` | `0` | `14.47` |
| 26 | `I1` | `57.88 (0.364)` | `0.253 (0.317/0.211)` | `0.2873 (0.4183/0.2001)` | `0.017 (0.012)` | `0.941` | `0.521` | `0` | `11.79` |
| 27 | `I2` | `55.27 (0.416)` | `0.270 (0.331/0.228)` | `0.3794 (0.5579/0.2350)` | `0.145 (0.100)` | `1.841` | `0.773` | `0` | `10.39` |
| 28 | `I3` (sel N) | `47.71 (0.336)` | `0.319 (0.321/0.316)` | `0.3129 (0.4825/0.2110)` | `0.968 (0.672)` | `2.238` | `1.428` | `0` | `12.00` |
| 29 | `I4` | `84.38 (0.376)` | `0.403 (0.432/0.377)` | `0.4033 (0.6412/0.2570)` | `3.919 (2.728)` | `1.992` | `1.605` | `32` | `24.48` |
| 30 | `J1` | `58.95 (0.335)` | `0.224 (0.285/0.184)` | `0.2437 (0.2935/0.2040)` | `0.003 (0.002)` | `0.066` | `0.541` | `0` | `24.47` |
| 31 | `J2` | `57.88 (0.319)` | `0.244 (0.344/0.189)` | `0.2891 (0.5140/0.1372)` | `0.029 (0.020)` | `0.175` | `0.445` | `0` | `20.44` |
| 32 | `J3` | `51.61 (0.389)` | `0.306 (0.406/0.246)` | `0.3632 (0.5812/0.2174)` | `0.177 (0.122)` | `0.757` | `0.506` | `0` | `17.41` |
| 33 | `J4` (sel 109C) | `48.47 (0.370)` | `0.405 (0.438/0.377)` | `0.4444 (0.7263/0.2711)` | `1.857 (1.295)` | `1.085` | `1.116` | `0` | `8.56` |
| 34 | `K1` | `70.30 (0.335)` | `0.224 (0.285/0.184)` | `0.2437 (0.2935/0.2040)` | `0.003 (0.002)` | `0.066` | `0.541` | `0` | `23.82` |
| 35 | `K2` | `69.09 (0.319)` | `0.244 (0.344/0.189)` | `0.2891 (0.5140/0.1372)` | `0.029 (0.020)` | `0.175` | `0.446` | `0` | `19.43` |
| 36 | `K3` | `61.84 (0.389)` | `0.306 (0.406/0.246)` | `0.3632 (0.5812/0.2174)` | `0.177 (0.122)` | `0.757` | `0.506` | `0` | `14.66` |
| 37 | **`K4` (sel 109E)** | **`43.74 (0.369)`** | `0.405 (0.438/0.377)` | **`0.4454 (0.7263/0.2711)`** | `1.869 (1.305)` | `1.085` | `1.115` | `0` | **`9.11`** |

## 3. Exact 4 comparable trials (`ATT-109-G`, trials `38–41`; `<= 4` solver calls, `0` retries)

| # | Trial ID | Locked Parent (`dt = 500 yr`) | `n_steps` (`dt`) | Refinement | `K_r = K_s` | `U` (`mm/yr`) | `omega_crit` | `D_hill` | Dynamic PCG Cap (`50%` warn) |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| **38** | `L1_K4_DT250_N600` | `K4` (trial `37`, `109-E`) | `600` (`250 yr`) | `2×` | `3e-5` | `0.30` | `30.0` | `0.025` | `< 576,000` (`288,000`) |
| **39** | `L2_K4_DT100_N1500` | `K4` (trial `37`, `109-E`) | `1500` (`100 yr`) | `5×` | `3e-5` | `0.30` | `30.0` | `0.025` | `< 1,440,000` (`720,000`) |
| **40** | `L3_E3_DT250_N600` | `E3` (trial `12`, `108-F`) | `600` (`250 yr`) | `2×` | `1e-5` | `0.15` | `0.0` | `0.005` | `< 576,000` (`288,000`) |
| **41** | `L4_E3_DT100_N1500` | `E3` (trial `12`, `108-F`) | `1500` (`100 yr`) | `5×` | `1e-5` | `0.15` | `0.0` | `0.005` | `< 1,440,000` (`720,000`) |

All 4 trials hold `T = 150,000.0 yr`, `routing_mode = 2`, `mfd_p = 2.0`, `A_crit = 0.0`, `IC_BC`, and unmodified `E0_LOCKED` (`8196430a…`) fixed. Expected total wall time: `~340–480 s` (`~6–8 min`, scaling from certified `dt = 500 yr` wall times `K4 = 34.18 s`, `E3 = 21.59 s`), well within the hard `3600 s` per-call and `3600 s` total caps.

## 4. Preregistered hypothesis `H_DT_CONVERGENCE`, selection rule & 100% MECE 6-branch decision router

**Selection (`select_candidate`, AST-identical):** Strictly minimize `M_CAL` RMSE (tie-break higher `M_CAL` F1, then lower index) among **numerically valid comparable `L1..L4` trials ONLY**. `M_HOLD`, `M_HOLD_WEST`, and `M_HOLD_EAST` are strictly reporting-only.

**Hard Numerical Validity (ALL 4 trials `L1..L4`):** `diag.ok == 1` (plus `rc == 0`, finite `eta`, no timeout/child error); `solid_pore_closure.rel_closure_err <= 1e-11`; **strict dynamic `total_diff_substeps < 12 * 80 * n_steps`** (`< 576,000` on `L1/L3` [warn `>= 288,000`]; `< 1,440,000` on `L2/L4` [warn `>= 720,000`]); and `edge_ring_equals_init == True`.

**All 3 Strictly Non-Holdout-Leaking Primary Clauses Required (`SUPPORTED` iff ALL 4 hard valid AND ALL 3 clauses pass):**

| Clause | Sub-Clause & Scope | Operator | Exact Frozen Threshold / Criterion | Reference Anchor |
|---|---|---|---|---|
| **Clause 1** | **1a:** `M_BASIN RMS(eta_L2 - eta_L1)` vs `RMS(eta_L1 - eta_K4)` | `<` | Strictly shrinking Cauchy step (`250→100` `<` `500→250`) | Monotonic terrain convergence |
| (`K4` Cauchy) | **1b:** `M_BASIN RMS(eta_L2 - eta_L1)` | `<=` | **`5.0 m`** | Bounded fine-timestep drift |
| **Clause 2** | **2a:** `M_CAL rmse_m(L2)` | `<` and `<` | `< 46.60748803779774 m` (`E3_dt500`) **AND** `< M_CAL rmse_m(L4)` | Beats `E3` at `dt = 500` & `100 yr` |
| (All 7 `K4` | **2b:** `|M_CAL bias_m(L2)|` | `<` | `< 10.0 m` | `K4_dt500 = +0.734 m` |
| criteria at | **2c:** `flute_ratio_4_8(L2)` (masked & `2–8c` companion) | `<=` | `<= 2.000000` | `K4_dt500 = 1.869` |
| `dt = 100 yr` | **2d:** `E_grid_iso(L2)` | `<=` | `<= 2.7129594861306696` (`0.75 × D4`) | `K4_dt500 = 1.085` |
| [`L2`]) | **2e:** `M_BASIN 4nb > 1.25` on **`L1` & `L2`**; `max_H_final(L2)` | `<=` and `<` | `<= 13` cells on BOTH `L1` & `L2`; `max_H(L2) < 25.873394024683904 m` | `F4` exact (`K4_dt500 = 0`, `9.11 m`; `cgrad` companion) |
| | **2f:** `Dd_ratio_basin(L2)` | `[min, max]` | `[0.75, 1.25]` | `K4_dt500 = 1.115` |
| | **2g:** `rank_matched_f1_50m(M_CAL, L2)` | `>` and `>` | `> 0.3524263522759741` (`E3_dt500`) **AND** `> rmF1(M_CAL, L4)` | `K4_dt500 = 0.3690` |
| **Clause 3** | `M_CAL rmse_m(L4) - M_CAL rmse_m(L2)` | `>=` | **`>= 1.50 m`** (retains `>= 1.50 m` of `K4`'s `2.868 m` `dt = 500 yr` advantage at `5×` finer `dt = 100 yr`) | Not a `dt = 500 yr` artifact |

**Strict 3-Way Verdict (`evaluate_h_dt_convergence`):** `SUPPORTED` iff ALL 4 trials `L1..L4` pass hard numerical validity AND ALL 3 clauses pass; `FALSIFIED` if any completed trial fails hard validity OR (all 4 valid and any clause fails); `NOT_TESTABLE` only if any required trial `L1..L4` is missing/crashed (with no completed hard failure) or a required metric is undefined with no failing clause.

**100% MECE Partition-Exhaustive 6-Branch Decision Router (`classify_fallback_branch`):**

| Disjoint Branch | Exact Condition | Preregistered Next Action |
|---|---|---|
| **`SUPPORTED`** | Verdict == `SUPPORTED` | `theta_CP109` (`K4`) numerically verified across `dt = 500/250/100 yr`; ready for owner-gated `PERM_1..3` untouched-catchment blind transfer (`Gate-T0 → T1 → T2`, `#1 U3b` Noland Creek, NC). |
| **`NOT_TESTABLE`** | Verdict == `NOT_TESTABLE` | Offline crash/timeout/undefined-metric post-mortem before any new preregistration (`0` retries inside `ATT-109-G`). |
| **`FALSIFIED_F_NUM`** | `FALSIFIED` & `not all_4_hard_valid` | Halt transfer lock; diagnose PCG/GS/conservation behavior under `dt` refinement offline. |
| **`FALSIFIED_F_CAUCHY_DIVERGE`** | `FALSIFIED`, all 4 valid, Clause 1 `False` | Dynamic-DAG/operator-splitting `dt`-sensitivity unresolved at `dt = 100 yr`; halt transfer lock & diagnose non-convergent cells/DAG switching offline (`dt = 50 yr` or `PERM_4` C++ remedy). |
| **`FALSIFIED_F_K4_CRITERIA_LOST`** | `FALSIFIED`, all 4 valid, Clause 1 `True`, Clause 2 `False` | `K4`'s `dt = 500 yr` `7/7` certification does not survive `5×` `dt` refinement; halt transfer lock & diagnose lost criterion (`2a..2g`) offline. |
| **`FALSIFIED_F_MARGIN_VANISHED`** | `FALSIFIED`, all 4 valid, Clauses 1 & 2 `True`, Clause 3 `False` | `K4` advantage over `E3` narrowed below `1.50 m` at `dt = 100 yr`; document paired `dt = 100 yr` comparison and re-evaluate `K4` vs `E3` transfer candidate under owner review. |

## 5. Outputs (written by `execute` under `results/`; strictly absent during readiness)

- **Per comparable trial (`L1..L4`, `attempt = ATT-109-G`):**
  - `cp109f_trialNN_<id>_terminal_eta.npz` (float64).
  - `cp109f_trialNN_<id>_terminal.png` (`<= 3.5 MiB` per PNG): measured vs simulated with identical extent & `obs`-basin colour scale, hillshade, 4-column legend below maps, full banner, and 9-line monospace footer displaying `dt`, `n_steps`, unbiased `M_CAL` RMSE (`bias²%`, `r`), Cauchy `M_BASIN/M_CAL` RMS vs parent `dt = 500 yr` (`K4`/`E3`) & prior step (`dt = 250 yr`) with ratio & `p_eff`, and paired deltas vs parent `dt = 500 yr`.
- **Cumulative 41-trial benchmark trend (`trials 1–41`):** `cp108_elder_creek_benchmark_trend.csv` (exact 25-column schema unchanged; header + rows `1–37` copied verbatim byte-for-byte from frozen `ATT-109-E` CSV `267eded7…`; valid trials `38–41` appended with `attempt = ATT-109-G`, `boundary = MEASURED_EDGE_BAND`, `routing = IMFD_P2`, `A_crit_m2 = 0.0`, `D_hill_m2_yr = 0.025` for `L1/L2` and `0.005` for `L3/L4`, `K_r = 3e-5` for `L1/L2` and `1e-5` for `L3/L4`) and 4-panel **10-band** trend PNG (`<= 3.5 MiB`, 9 hollow black rings at prior selections `4, 8, 12, 17, 20, 24, 28, 33, 37`, gold stars at `ATT-109-G` selection).
- **`cp109f_failures.csv`:** always created (header-only when 0 failures).
- **`cp109f_run_summary.json`:** complete per-trial metrics, `unbiased_rmse`, sub-basins, `channel_density`, striping, `fluting_4_8`, `spectrum_2_8c`, `steep_relief`, solver `diag`, dynamic `diffusion_substeps_audit`, `solid_pore_closure`, `hard_numerical_validity`, surface Cauchy diffs & deltas vs parent `dt = 500` / prior `dt = 250` / `B0`, family-level `dt_convergence_diagnostics` (both `K4` and `E3` 3-level Cauchy tables, `p_eff`, trajectories, and paired `K4 vs E3` advantage at `dt = 500 / 250 / 100 yr`), `hypothesis_H_DT_CONVERGENCE` (incl. 6-branch `fallback_decision`), and claim limits.

## 6. Guards, caps, 193 upstream pins, offline mirror & honest disclosures

- **Caps:** `<= 4` solver calls (`SolverBudget`), `0` retries, `3600 s` per-call and total wall cap, **`50 MiB` (`52,428,800 B`) total results cap**, and **`3.5 MiB` (`3,670,016 B`) PER-PNG cap**.
- **`execute` refuses unless:** `results/` is absent; `--require-review-sha256` matches `V99F_CP109F_INDEPENDENT_READINESS_REVIEW.md` containing **exactly one** standalone `VERDICT: CLEAR_V99F_CP109F_READY_FOR_LIMITED_RUN` and zero other `VERDICT:` lines (rejecting `VERDICT: HOLD_V99F_CP109F_READINESS` and all **10** prior verdict tokens `V98`, `V98C`, `V98E`, `V98G`, `V98I`, `V98K`, `V98M`, `V99A`, `V99B`, `V99D`); `--require-manifest-sha256` matches `cp109f_readiness_manifest.json` and all 4 package files; all **193** unique upstream pinned files (`174` `ATT-109-D` pins + `19` certified `ATT-109-D/E` files) are byte-identical; SPEC/config/61-name AST code/ABI/C++ source parity and bit-exact reproduction of all `37` historical trials pass before `results/` is created.
- **Offline 3-level `dt`-refinement physics mirror (`0` dylibs):** With `ctypes` hard-blocked, `test_v99f_cp109f_readiness.py` mirrors multi-step `dt = duration_yr / n_steps` (`n_steps = 300, 600, 1500`) + `mech_id == 5` uplift + `omega_crit` `softplus` + IMFD SPACE for both `K4`-like and `E3`-like cascades, verifying exact tectonic volume invariance, Dirichlet outlet invariance, `< 1e-13` solid+pore closure, and monotonic `~O(dt^1)` Cauchy convergence.
- **Honest disclosures & epistemic scope:** (1) Pure numerical timestep-convergence audit only (zero parameter tuning); (2) `IC_BC` uses measured `obs` only inside the 200 m perimeter collar (`>= 500 m` outside `M_BASIN`); (3) `M_HOLD`, `M_HOLD_WEST`, `M_HOLD_EAST` remain strictly reporting-only; (4) **Untouched-catchment generalization reserve:** Elder Creek spans **10 sequential attempts (`41` cumulative trials)** — true out-of-sample field generalization claims remain strictly reserved for an untouched complete watershed (`Gate-T0 → T1 → T2`, `#1 U3b` Noland Creek, NC; Owner `PERM_1..3` required); (5) `CP107` ALT-2 freeze preserved (`0` C++ edits); **zero geological-history, formation-age, uplift-history, causal-history, historical-reconstruction, or field-validation claims**.

## 7. Author readiness verdict

All 14 offline readiness gates (`G1–G14`) and all offline unit tests (with `ctypes` hard-blocked, `0` `.dylib` loads, `0` `__pycache__`, `results/` absent) pass cleanly. The final state is recorded in `cp109f_readiness_manifest.json`. Author verdict: **READY FOR INDEPENDENT REVIEW** (does not authorize execution).

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/run_v99f_cp109f_dt_convergence.py execute --require-review-sha256 <SHA256_OF_V99F_CP109F_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp109f_readiness_manifest.json>
```
