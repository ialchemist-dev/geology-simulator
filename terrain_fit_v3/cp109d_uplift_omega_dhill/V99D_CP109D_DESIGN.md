# V99D CP109 / ATT-109-D: Elder Creek Coast Range Uplift (`uniform_U = 0.30 mm/yr`) + Bedrock Threshold (`omega_crit = 30.0`) + Hillslope Diffusivity (`D_hill = 0.025`) — Frozen Preregistration and Readiness

**Status:** FROZEN PREREGISTRATION AND READINESS PACKAGE. **No real trials have been run, and the `.dylib` has never been loaded by this package.** Execution is labelled **ATT-109-E** (trials `34–37`: `K1_U30_OMEGA30_DHILL025_Kr_1e-06` .. `K4_U30_OMEGA30_DHILL025_Kr_3e-05`). The coordinator runs `execute` only after an independent readiness review (`V99D_CP109D_INDEPENDENT_READINESS_REVIEW.md`).

**Banner for every output:** SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL, COAST RANGE UPLIFT U=0.30 MM/YR, OMEGA_CRIT=30 AND D_HILL=0.025 — NOT A HISTORICAL RECONSTRUCTION

Package: `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/`. Source of truth: `FROZEN_V99D_CP109D_SPEC.json` (`frozen_design` must equal the runner's `FROZEN`; `execute` refuses otherwise).

## 1. Scientific rationale from certified `ATT-109-C` (`e490bfe9…`) & exact single-factor uplift mechanism

In certified **CP109 / ATT-109-C** (`V99B_CP109C_OUTCOME_INDEPENDENT_AUDIT.md`, sha256 `e490bfe9…`, `VERDICT: CERTIFIED_V99B_CP109C_OUTCOME`), **`J4_OMEGA30_DHILL025_Kr_3e-05`** (`omega_crit = 30.0`, `D_hill = 0.025`, `uniform_U = 1.5e-4 m/yr`) delivered a clean near-miss across all 33 historical trials:
- Passed **`4/4` hard numerical validity** (`max rel_closure_err = 4.84e-13`, `max diff_substeps = 17,786 = 6.18%` of `288,000`) and **`6/7` preregistered `H_OMEGA_DHILL` sub-clauses** (`1b`, `2a`, `2b`, `2c`, `3a`, `3b` PASS).
- Set **`#1/33` records** on unbiased `M_CAL RMSE = 43.583 m` (`-2.934 m` better than `E3 46.517 m`; Pearson `r = 0.9787`; `std(z)/std(obs) = 1.0040`), `M_HOLD rmF1_50 = 0.4444`, `M_HOLD_WEST rmF1_50 = 0.7263`, and `M_HOLD_WEST RMSE = 34.621 m`, with **`0/0` steep slopes** (`4nb` and `cgrad > 1.25`), clean fluting (`1.857`), anti-striping (`1.085`), `Dd_basin = 1.116`, and `max_H_final = 8.56 m` (`-66.9%` vs `F4 25.87 m`).
- Missed **ONLY Clause `1a`** (`48.473 m` vs `E3 46.607 m`, `+1.866 m` miss) **solely due to a `-21.218 m` uniform vertical bias** (`bias² = 450.2 m² = 19.16%` of total `M_CAL` MSE).

**Certified `.npz` forensics proof (uplift budget vs `n = 1` relief compression):**
1. The `sigma = 400 m` low-pass `IC` starts with upper-20% ridges smoothed `-44.50 m` below `obs` inside `M_BASIN` (`-40.04 m` in `M_CAL`). Nominal `U = 0.15 mm/yr` over `150 kyr` supplies only `U * T = +22.50 m`, imposing a mathematically insurmountable **`-22.00 m` ridge ceiling even at zero ridge erosion** (`J4` eroded only `6.07 m` of ridges vs `44.38 m` in `G4`, ending at `-28.08 m`).
2. Direct channel stratification proved **zero global linear-`n = 1` relief compression**: `J4` matches observed `M_CAL` variance (`std ratio = 1.0040`, `p95 - p05 = 100.1%` of `obs`), and exact-overlap `obs_MC` cells (`-29.76 m`) match ridges (`-28.08 m`, `-1.68 m` differential).
3. **Literature-anchored single-factor pivot (`0` holdout tuning):** Setting **`uniform_U = 0.00030 m/yr` (`0.30 mm/yr`, exact `2×`)** — the exact midpoint of published Elder Creek / Northern California Coast Range rock uplift & Late Pleistocene bedrock incision rates (**`0.20–0.40 mm/yr`**, Fuller et al. 2009 *Geology* `10.1130/G25487A.1`; Rempe & Dietrich 2014 *PNAS* `10.1073/pnas.1314787111`, pinned in `CP109-A` `02_literature_and_opensource_lem_survey.md`) — supplies **`U * T = 45.00 m`** (`2,439,000,000 m³` total tectonic solid volume across `86,720` interior cells; `0.0 m` on the `1,186` fixed Dirichlet perimeter ring cells), directly matching the `44.50 m` `IC` ridge deficit and adding `+22.50 m` uplift against `J4`'s `-21.22 m` `M_CAL` bias with **zero holdout input**.

### Exact C++ `uniform_U`, `omega_crit` & `D_hill` equations verified on unmodified `space_lem.cpp` (`1239dfd5…`)

Verified byte-exact (`0` C++ edits, `0` rebuilds) by `verify_cpp_uplift_equations`, `verify_cpp_omega_crit_equations`, and `verify_cpp_dhill_equations`:
- **`L302–L303`, `L409`, `L417–L421`, `L2173` (`precompute_tectonics`, `mech_id == 5`):** `const double val = cfg.uniform_U * cfg.duration_yr;` (`45.0 m`); `ws.tect_lin_rate[idx] = (cfg.bc_mode == 0 && ws.is_outlet[idx]) ? 0.0 : val;`.
- **`L741`, `L747–L751`, `L2208–L2221` (incremental uplift step):** `frac = step / n_steps`, `w_curr[idx] = frac * tect_lin_rate[idx]`, `dw = w_curr - w_prev` (`+0.15 m/step` interior, `0.0` perimeter), `ws.R[idx] += dw`, `ws.eta[idx] = ws.R[idx] + ws.H[idx]`, `step_tect_m3 += dw * dA`.
- **`L23–L30`, `L369`, `L1379–L1381`, `L1557–L1563`, `L1610–L1614`, `L1640`, `L1651`:** Overflow-free $C^1$ `softplus(sp - 30.0, 3.0)` throttles bedrock detachment `Er` ONLY while keeping alluvium entrainment `Es_cap = K_s * sp_c` `100%` unthrottled; min-2-pass GS (`space_gs_iters = 6`) + Step 7 `< 1e-13` solid+pore closure.
- **`L1704–L1890`, `L1999`, `L2056–L2074`, `L2077`, `L2165`, `L2177–L2183`, `L2234–L2235`, `L2276–L2282`:** Conservative Roering nonlinear hillslope diffusion (`D_hill = 0.025`, `S_crit = 1.25`, `alpha_crit = 0.92`, `diff_2d_iso = 1`, `max_newton = 12`, `max_cg = 80`) and exact solid+pore conservation (`phi = 0.3`).

### Steady-state equilibrium steepness `k_sn_eq_SPACE` at `U = 0.30` vs `0.15 mm/yr`

| `K_r = K_s` | `U` (`mm/yr`) | No-threshold `k_sn_eq` | Sharp `(X - 30)(1 - b/X) = a` | Exact smooth `softplus(X - 30, 3)` | Smooth vs no-thr | Smooth vs `ATT-109-C` |
|---:|---:|---:|---:|---:|---:|---:|
| `1e-5` | `0.15` (`109-C`) | `27.000 m` | `49.766170 m` | `49.762504 m` | `1.843×` | `1.000×` |
| `1e-5` | **`0.30` (`109-E`)** | **`54.000 m`** | **`74.310989 m`** | **`74.310988 m`** | **`1.376×`** | **`+49.33%`** |
| `3e-5` | `0.15` (`109-C`) | `9.000 m` | `35.632266 m` | `35.145814 m` | `3.905×` | `1.000×` |
| `3e-5` | **`0.30` (`109-E`)** | **`18.000 m`** | **`42.330303 m`** | **`42.283884 m`** | **`2.349×`** | **`+20.31%`** |

### Strict single-factor isolation vs certified `ATT-109-C`, `ATT-108-I/J` & `ATT-108-E/F`

| Item | Status vs `ATT-109-C` (`J1..J4`) & `ATT-108-E/F/I/J` | How enforced |
|---|---|---|
| `obs`, `IC`, `M_BASIN` (`27,033`), `M_CAL` (`18,081`), `M_HOLD` (`8,952 = 3,199` W `+ 5,753` E), `OBS_MAIN_CH`, `OBS_DD_CH`, `IC_BC`, `M_BAND_CHANGED` | byte-identical; read by hash from `att108a_npz` (`43ac56e9…`) & `att108c_npz` (`21c5d62d…`), **zero local `.npz`** | fresh recomputation from pinned `obsH` (`955ff7d6…`): `array_equal`, `IC` diff `0.0 m`; `IC_BC == IC` on `M_BASIN` bbox |
| D8 metrics, striping, `4–8`-cell fluting, `CP103` steep slopes, channel-density diagnostics, diffusion audit, solid+pore closure, review guard, comparison block, `select_candidate` | textually identical | **61 AST-verified definitions** verified identical across `ATT-108-A, C, E, G, I, K, M` & `ATT-109-B` (`0` predecessor imports) |
| All 90 `SimConfig` fields (`routing_mode = 2`, `mfd_p = 2.0`, `A_crit = 0.0`, `D_hill = 0.025`, `omega_crit = 30.0`, `S_crit = 1.25`, `alpha_crit = 0.92`, `diff_2d_iso = 1`, `space_gs_iters = 6`, `K_r ∈ {1e-6..3e-5}`, `K_s = K_r`, `150 kyr`, `300` steps, `dt = 500 yr`, `outlet_mask = 15`, `bc_mode = 0`) | **`vs_att109b == ["uniform_U"]`** (`1.5e-4 → 3.0e-4`); **`vs_att108i == ["omega_crit", "uniform_U"]`**; **`vs_att108e == ["D_hill", "omega_crit", "uniform_U"]`** | `spec_parity_with_predecessors` + `validate_cfg_against_cpp` across all 90 fields for every `K_r` |
| `E0_LOCKED` dylib (`8196430a…`) & source (`1239dfd5…`) | unmodified, `0` C++ build | sha256 pinned; loaded only inside spawned child during `execute`; `verify_cpp_uplift/omega_crit/dhill_equations` |
| Baseline `B0` & all 32 prior candidates (`C1..C4` .. `J1..J4`) | identical; **not re-run** | all **33** historical rows reproduced bit-exact (`0.0` diff) from pinned `eta` archives before `results/` may exist |

## 2. Frozen diagnostics, 33-trial `rank_matched` bounds & complete 33-trial historical reference table

All `CP108`/`CP109` diagnostics are carried forward AST-identically (plus companion `unbiased_rmse` and `spectrum_2_8c` logged side-by-side). Across all **33** historical trials (`1–33`), `|rank_matched_f1_50m − rank_matched_exact_n_f1_50m|` remains **`<= 0.0051` on `M_HOLD`** (max `0.005022` on `F1`) and **`<= 0.0090` across all 5 masks** (max `0.008944` on `G2 M_HOLD_WEST`). All **34 table rows** (`obs` + trials `1–33`, `340` cells) below are generated 100% programmatically from `att109c_trend_csv` (`b1106d16…`), `FROZEN_V99D_CP109D_SPEC.json`, and all 8 certified run summaries (`att108b..n` + `att109c`), and verified cell-by-cell by `test_design_md_section2_table_parity`.

| # | Trial | `M_CAL` `RMSE` (`rmF1`) | `M_HOLD` `F50` (`P50`/`R50`) | `M_HOLD` `rmF1_50` (`W`/`E`) | `flute_4_8` (`masked`) | `E_grid_iso` | `Dd_basin` | `4nb>1.25` | `max_H` |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| — | `obs` | `0.00 (1.000)` | `1.000 (1.000/1.000)` | `1.0000 (1.0000/1.0000)` | `1.000 (1.000)` | `0.917` | `1.000` | `0` | `—` |
| 1 | `B0` | `54.64 (0.317)` | `0.248 (0.322/0.202)` | `0.2623 (0.3003/0.2333)` | `0.000 (0.000)` | `n/a` | `0.698` | `0` | `—` |
| 2 | `C1` | `57.95 (0.327)` | `0.245 (0.313/0.202)` | `0.2902 (0.3825/0.2476)` | `0.018 (0.013)` | `1.663` | `0.690` | `0` | `2.56` |
| 3 | `C2` | `55.52 (0.317)` | `0.241 (0.299/0.202)` | `0.2853 (0.3500/0.2417)` | `0.127 (0.087)` | `2.050` | `0.695` | `0` | `6.01` |
| 4 | `C3` (sel B) | `49.07 (0.295)` | `0.257 (0.318/0.215)` | `0.3464 (0.5140/0.2386)` | `0.769 (0.532)` | `3.144` | `1.002` | `0` | `6.55` |
| 5 | `C4` | `82.98 (0.294)` | `0.249 (0.297/0.215)` | `0.3136 (0.3940/0.2566)` | `2.029 (1.430)` | `3.698` | `1.261` | `4` | `25.58` |
| 6 | `D1` | `57.95 (0.325)` | `0.245 (0.313/0.202)` | `0.2902 (0.3825/0.2476)` | `0.018 (0.013)` | **`1.663`** | `0.693` | `0` | `11.67` |
| 7 | `D2` | `55.52 (0.318)` | `0.241 (0.299/0.202)` | `0.2853 (0.3500/0.2417)` | `0.127 (0.087)` | **`2.050`** | `0.693` | `0` | `10.06` |
| 8 | `D3` (sel D) | `48.74 (0.295)` | `0.257 (0.318/0.215)` | `0.3464 (0.5140/0.2386)` | `0.775 (0.537)` | **`3.139`** | `1.000` | `0` | `12.46` |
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
| 21 | **`G4`** | **`78.37`** `(0.346)` | `0.350 (0.348/0.351)` | `0.3615 (0.5751/0.2463)` | `1.785 (1.353)` | `1.051` | `1.397` | `0` | `11.16` |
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
| 33 | **`J4` (sel 109C)** | **`48.47`** `(0.370)` | `0.405 (0.438/0.377)` | **`0.4444 (0.7263/0.2711)`** | `1.857 (1.295)` | `1.085` | `1.116` | `0` | **`8.56`** |

## 3. Candidates (trials 34–37; `<= 4` solver calls; `K3` vs `K4` physical expectation)

| Index | ID | `K_r` | Primary `ATT-109-C` (`J_k`, `U=0.15`) | Best Balanced `ATT-108-F` (`E_k`) | `ATT-108-J` / `N` / `L` / `H` / `D` / `B` |
|---:|---|---:|---|---|---|
| 34 | `K1_U30_OMEGA30_DHILL025_Kr_1e-06` | `1e-6` | 30 (`J1`) | 10 (`E1`) | 18 (`G1`) / 26 (`I1`) / 22 (`H1`) / 14 (`F1`) / 6 (`D1`) / 2 (`C1`) |
| 35 | `K2_U30_OMEGA30_DHILL025_Kr_3e-06` | `3e-6` | 31 (`J2`) | 11 (`E2`) | 19 (`G2`) / 27 (`I2`) / 23 (`H2`) / 15 (`F2`) / 7 (`D2`) / 3 (`C2`) |
| 36 | `K3_U30_OMEGA30_DHILL025_Kr_1e-05` | `1e-5` | 32 (`J3`) | 12 (`E3`) | 20 (`G3`) / 28 (`I3`) / 24 (`H3`) / 16 (`F3`) / 8 (`D3`) / 4 (`C3`) |
| 37 | `K4_U30_OMEGA30_DHILL025_Kr_3e-05` | `3e-5` | 33 (`J4`) | 13 (`E4`) | 21 (`G4`) / 29 (`I4`) / 25 (`H4`) / 17 (`F4`) / 9 (`D4`) / 5 (`C4`) |

Because `J3` (`K_r = 1e-5`) already had positive `M_CAL` bias (`+14.57 m`) and low `Dd_basin` (`0.506`), doubling `U` to `0.30 mm/yr` will push `K3` higher, making **`K4` (`K_r = 3e-5`)** the decisive trial where `+22.50 m` extra uplift directly offsets `J4`'s `-21.22 m` bias while testing whether `J4`'s `#1/33` unbiased shape (`43.583 m`), `0/0` steep slopes, and low `max_H` (`8.56 m`) are preserved.

## 4. Preregistered hypothesis `H_UPLIFT_OMEGA_DHILL`, selection rule & 100% MECE fallback tree

**Selection (`select_candidate`, AST-identical):** Strictly minimize `M_CAL` RMSE (tie-break higher `M_CAL` F1, then lower index) among **numerically valid comparable `K1..K4` trials ONLY**. `M_HOLD`, `M_HOLD_WEST`, and `M_HOLD_EAST` are strictly reporting-only.

**Hard Numerical Validity (ALL 4 trials `K1..K4`):** `diag.ok == 1` (plus `rc == 0`, finite `eta`, no timeout/child error); `solid_pore_closure.rel_closure_err <= 1e-11`; **strict `total_diff_substeps < 288,000`** (warning logged at `>= 144,000`); and `edge_ring_equals_init == True`.

**7 Strictly Non-Holdout-Leaking Falsification Sub-Clauses (ZERO loosening; ALL 7 must pass on `K*` and `K4`):**

| Clause | Metric & Trial Scope | Operator | Exact Frozen Threshold | Reference Anchor |
|---|---|---|---|---|
| **1a** | `M_CAL rmse_m(K*)` | `<` | `46.60748803779774 m` | Certified `E3` exact (unchanged) |
| **1b** | `|M_CAL bias_m(K*)|` **AND** `M_CAL rmse_m(K4)` | `<` and `<=` | **`< 10.0 m`** (bias elimination vs `J4 -21.22 m`) **AND** `<= 54.858027115054114 m` (`0.70 × G4`) | Proves bias-removal mechanism + ridge-rescue gate |
| **2a** | `flute_ratio_4_8(K*)` (tight-bbox primary; masked & `2–8c` companion) | `<=` | `2.000000` | `E4 = 6.301`, `J4 = 1.857` |
| **2b** | `E_grid_iso(K*)` | `<=` | `0.75 × E_grid_iso(D_matched)` (`1.247127` / `1.537301` / `2.354178` / `2.712959`) | Unchanged anti-striping gate vs `D1..D4` |
| **2c** | `M_BASIN 4nb > 1.25` on **`K*` AND `K4`** **AND** `diag.max_H_final(K*)` (`cgrad > 1.25` companion) | `<=` and `<` | `<= 13` cells (`<= 0.05%` of `27,033`) on BOTH `K*` & `K4`; `max_H_final(K*) < 25.873394024683904 m` | `F4` `4nb = 82`, `max_H = 25.873 m`; `J4` `4nb = 0`, `max_H = 8.563 m` |
| **3a** | `Dd_ratio_basin(K*)` | `[min, max]` | `[0.75, 1.25]` | `J4 = 1.116`, `E3 = 1.104` |
| **3b** | `rank_matched_f1_50m(M_CAL, K*)` | `>` | `0.3524263522759741` | Certified `E3` exact (`J4 = 0.3700`) |

**Strict 3-Way Verdict (`evaluate_h_uplift_omega_dhill`):** `SUPPORTED` iff ALL 4 trials `K1..K4` pass hard numerical validity AND ALL 7 sub-clauses pass; `FALSIFIED` if any completed trial fails hard validity, any non-required trial crashes/fails all-4 validity, or any required trial (`K*` or `K4`) fails any sub-clause; `NOT_TESTABLE` only if required `K*` or `K4` is missing/crashed with undefined metrics.

**100% MECE Partition-Exhaustive 7-Branch Fallback Decision Tree (`classify_fallback_branch`):**

| Disjoint Branch | Exact Condition | Preregistered Next Action |
|---|---|---|
| **`SUPPORTED`** | Verdict == `SUPPORTED` | Cryptographically lock winner `theta_CP109 = (K_r(K*), U=3e-4, D_hill=0.025, omega_crit=30.0)` + `E0_LOCKED` SHA-256 and advance to Untouched Complete-Watershed Blind Transfer (`Gate-T0 → T1 → T2`, `#1 U3b` Noland Creek, NC; requires Owner `PERM_1..3`). |
| **`NOT_TESTABLE`** | Verdict == `NOT_TESTABLE` | Offline crash/timeout/undefined-metric post-mortem before any new preregistration (`0` retries inside `ATT-109-E`). |
| **`FALSIFIED_F_NUM`** | `FALSIFIED` & `not all_4_hard_valid` | Halt `U = 0.30 mm/yr` at `dt = 500 yr`, diagnose PCG/GS stiffness offline, route to `Fallback F2` (`A_crit = 50,000, D_hill = 0.025`) or `dt`-diagnostic preregistration. |
| **`FALSIFIED_F_POS_BIAS`** | `FALSIFIED`, all 4 valid, `M_CAL bias(K*) >= +10.0 m` | Over-uplifted at `150 kyr`; bracket `U = 0.225 mm/yr` OR test `T = 300 kyr` (`n_steps = 600` at fixed `dt = 500 yr`) / lower `omega_crit = 15.0`. |
| **`FALSIFIED_F_NEG_BIAS`** | `FALSIFIED`, all 4 valid, `M_CAL bias(K*) <= -10.0 m` | Negative vertical bias persisted; test upper published Coast Range rate `U = 0.40 mm/yr` OR `Fallback F1b` (`T = 300 kyr, n_steps = 600` at fixed `dt = 500 yr`). |
| **`FALSIFIED_F_MORPH`** | `FALSIFIED`, all 4 valid, `|bias(K*)| < 10.0 m`, and any morph/fluting/striping/steep/max_H/Dd/alignment gate (`2a–3b`) failed (or `1a` passed while non-selected `K4` failed `1b`) | Bias fixed yet morphological/steep/fluting/alignment gate failed; route to `Fallback F2` (`A_crit = 50,000 + D_hill = 0.025`) or higher `D_hill` / refined `omega_crit`. |
| **`FALSIFIED_F_UNBIASED_FLOOR`** | `FALSIFIED`, all 4 valid, `|bias(K*)| < 10.0 m`, all `2a–3b` pass, yet `M_CAL rmse_m(K*) >= 46.607488 m` (`1a` failed) | Uniform bias eliminated while unbiased error floor remains `>= E3` under linear `n = 1` → escalate to **Tier-2 isolated C++ nonlinear `n = 1.5` implicit Newton-Raphson extension (`PERM_4`)**. |

## 5. Outputs (written by `execute` under `results/`; strictly absent during readiness)

- **Per comparable trial (`K1..K4`, `attempt = ATT-109-E`):**
  - `cp109d_trialNN_<id>_terminal_eta.npz` (float64).
  - `cp109d_trialNN_<id>_terminal.png` (`<= 3.5 MiB` per PNG): measured vs simulated with identical extent & `obs`-basin colour scale, hillshade, dedicated 4-column legend below maps, full banner, and 9-line monospace footer displaying `M_CAL` RMSE + **`unbRMSE` (`bias²%`, `r`)**, `M_HOLD/M_BASIN`, West/East holdout, `max_S`/`4nb>1.25`/`cgrad>1.25`/`max_H`, `channel_density`, `flute_4_8` (tight-bbox + masked), `E_grid_iso`, AND paired deltas vs **`ATT-109-C` (`J_k`, single-factor `uniform_U` baseline)** AND vs **`ATT-108-F` (`E_k`, certified best balanced base)**.
- **Cumulative 37-trial benchmark trend (`trials 1–37`):** `cp108_elder_creek_benchmark_trend.csv` (exact 25-column schema unchanged; header + rows `1–33` copied verbatim byte-for-byte from frozen `ATT-109-C` CSV `b1106d16…`; numerically valid comparable trials `34–37` appended with `attempt = ATT-109-E`, `boundary = MEASURED_EDGE_BAND`, `routing = IMFD_P2`, `A_crit_m2 = 0.0`, `D_hill_m2_yr = 0.025`) and 4-panel **9-band** trend PNG (`<= 3.5 MiB`, 8 hollow black rings at prior selections `4, 8, 12, 17, 20, 24, 28, 33`, gold stars at `ATT-109-E` selection).
- **`cp109d_failures.csv`:** always created (header-only when 0 failures).
- **`cp109d_run_summary.json`:** complete metrics, `unbiased_rmse`, sub-basins, `channel_density`, striping, `fluting_4_8`, `spectrum_2_8c`, `steep_relief`, solver `diag`, `diffusion_substeps_audit`, `solid_pore_closure`, `hard_numerical_validity`, all 9 paired delta blocks (`ATT-109-C` primary + `ATT-108-F/J/N/L/H/D/B` + `B0`), `hypothesis_H_UPLIFT_OMEGA_DHILL` (incl. 7-branch `fallback_decision`), and claim limits.

## 6. Guards, caps, 174 upstream pins, offline mirror & honest disclosures

- **Caps:** `<= 4` solver calls (`SolverBudget`), `0` retries, `3600 s` per-call and total wall cap (expected total wall `~95–140 s` vs certified `ATT-109-C: 110.20 s`), **`50 MiB` (`52,428,800 B`) total results cap**, and **`3.5 MiB` (`3,670,016 B`) PER-PNG cap**.
- **`execute` refuses unless:** `results/` is absent; `--require-review-sha256` matches `V99D_CP109D_INDEPENDENT_READINESS_REVIEW.md` containing **exactly one** standalone `VERDICT: CLEAR_V99D_CP109D_READY_FOR_LIMITED_RUN` and zero other `VERDICT:` lines (rejecting `VERDICT: HOLD_V99D_CP109D_READINESS` and all **9** prior verdict tokens `V98`, `V98C`, `V98E`, `V98G`, `V98I`, `V98K`, `V98M`, `V99A`, `V99B`); `--require-manifest-sha256` matches `cp109d_readiness_manifest.json` and all 4 package files; all **174** unique upstream pinned files (`7` base + `21` A/B + `20` C/D + `19` E/F + `19` G/H + `19` I/J + `19` K/L + `19` M/N + `6` CP109-A + `6` immutable R1 + `19` certified R2/C) are byte-identical; SPEC/config/61-name AST code/ABI/C++ source parity and bit-exact reproduction of all `33` historical trials pass before `results/` is created.
- **Offline physics mirror (`0` dylibs):** With `ctypes` hard-blocked, `test_v99d_cp109d_readiness.py` mirrors `mech_id == 5` uplift (`U = 3.0e-4 m/yr` interior, `0` Dirichlet outlet) + `softplus` + lagged-`S_old` GS convergence + bedrock/alluvium decoupling + `< 1e-13` solid+pore mass closure.
- **Honest disclosures & epistemic scope:** (1) `IC_BC` uses measured `obs` only inside the 200 m perimeter collar (`>= 500 m` outside `M_BASIN`); (2) `IC` retains 400 m low-pass relief over `M_HOLD`, so all holdout numbers are strictly reporting-only relative changes; (3) **Untouched-catchment generalization reserve:** Elder Creek now spans **9 sequential attempts (`37` cumulative trials)** creating indirect adaptive exposure — true out-of-sample generalization claims are strictly reserved for an untouched complete watershed (`Gate-T0 → T1 → T2`, `#1 U3b` Noland Creek, NC); (4) `CP78` `step_fluvial_imfd_space` `dt`-sensitivity applies (`dt = 500 yr`, `300` steps fixed, zero timestep-convergence claim); (5) `CP107` ALT-2 freeze preserved (`0` C++ changes); present-day morphology consistency only — **zero geological-history, formation-age, uplift-history, causal-history, historical-reconstruction, or field-validation claims**.

## 7. Author readiness verdict

All 14 offline readiness gates (`G1–G14`) and all offline unit tests (with `ctypes` hard-blocked, `0` `.dylib` loads, `0` `__pycache__`, `results/` absent) pass cleanly. The final state is recorded in `cp109d_readiness_manifest.json`. Author verdict: **READY FOR INDEPENDENT REVIEW** (does not authorize execution).

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/run_v99d_cp109d_uplift_omega_dhill.py execute --require-review-sha256 <SHA256_OF_V99D_CP109D_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp109d_readiness_manifest.json>
```
