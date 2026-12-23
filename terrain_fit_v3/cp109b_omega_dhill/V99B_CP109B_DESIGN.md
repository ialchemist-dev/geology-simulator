# V99B CP109 / ATT-109-B: Elder Creek Coupled Bedrock Incision Threshold (`omega_crit = 30.0`) + Hillslope Diffusivity (`D_hill = 0.025`) — Frozen Preregistration and Readiness

**Status:** FROZEN PREREGISTRATION AND READINESS PACKAGE (**Revision `ATT-109-B-R2`**, remediating R1 `HOLD` `V99B_CP109B_INDEPENDENT_READINESS_REVIEW.md` sha256 `05afec2c…` blocker `B1`; R1 directory `v9_9_cp109b_elder_creek_omega_dhill/` preserved 100% immutable). **No real trials have been run, and the `.dylib` has never been loaded by this package.** Execution is labelled **ATT-109-C** (trials `30–33`: `J1_OMEGA30_DHILL025_Kr_1e-06` .. `J4_OMEGA30_DHILL025_Kr_3e-05`). The coordinator runs `execute` only after an independent readiness review (`V99B_CP109B_INDEPENDENT_READINESS_REVIEW.md`).

**Banner for every output:** SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL, COUPLED BEDROCK THRESHOLD OMEGA_CRIT=30 AND HILLSLOPE DIFFUSIVITY D_HILL=0.025 — NOT A HISTORICAL RECONSTRUCTION

Package: `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/`. Source of truth: `FROZEN_V99B_CP109B_SPEC.json` (`frozen_design` must equal the runner's `FROZEN`; `execute` refuses otherwise).

## 1. Scientific problem, CP109-A synthesis & exact `omega_crit + D_hill` mechanism

Across all **29** certified `CP108` Elder Creek trials (`ATT-108-B/D/F/H/J/L/N`, culminating in `V98M_CP108N_OUTCOME_INDEPENDENT_AUDIT.md`, sha256 `a43c169b…`), **`E3_MFD_Kr_1e-05` (`ATT-108-F`)** remained the best balanced morphology fit (`M_CAL RMSE 46.61 m`, `E_grid_iso 1.147`, `flute_ratio_4_8 1.590`, `Dd_basin 1.104`, `0/0` steep slopes `> S_crit = 1.25`). The independently approved **CP109 / ATT-109-A** forensic synthesis (`V99A_CP109A_PROPOSAL.md`, `FROZEN_V99A_CP109A_DESIGN_SPEC.json`, three research reports — including `02_literature_and_opensource_lem_survey.md` surveying **50 verified primary sources: 48 with publisher DOIs + 2 classic book/supplement chapters without publisher DOIs**, per `ADV-03` — and `V99A_CP109A_INDEPENDENT_SCIENTIFIC_REVIEW.md`, sha256 `2ed8e51e…`, `VERDICT: APPROVE_V99A_CP109A_DESIGN_PROPOSAL`) established three causal failure mechanisms blocking further single-factor gains:

1. **Perron (2008/2009) continuum advection-over-diffusion wall fluting (`Pe >> 1`):** At `D_hill = 0.005 m²/yr` (`E4`/`F4`), raising `K_r` to `3e-5` drove severe `4–8`-cell wall fluting (`flute_ratio_4_8 = 6.301` in `E4`, `4.501` in `F4`) and steep-slope spikes (`57` and `82` `M_BASIN` cells with `4nb > 1.25`). Raising `D_hill` to published Coast Range diffusivity `0.025 m²/yr` (`ATT-108-J`, `G4`) cut `4–8`-cell fluting by **`-71.7%`** (`6.301 → 1.785`) and eliminated **100%** of steep-slope spikes (`0/0` cells `> 1.25`), **but collapsed divides/ridges** (`G4 M_CAL RMSE = 78.37 m`, `M_CAL bias = -64.03 m`).
2. **Low linear-`n=1` equilibrium steepness (`k_sn_eq_SPACE`) & ridge over-erosion:** Without an incision threshold, `E4`/`G4` (`K_r = 3e-5`) has steady-state equilibrium steepness `k_sn_eq = U/K_r + (1 - F_f) U V / (K_s r) = 9.00 m` versus observed Elder Creek `k_sn = 140.9 m` (`A >= 0.25 km²`). Raising `K_r` enough to propagate knickpoints upstream simultaneously erased the ridges.
3. **Why `omega_crit = 30.0` strictly dominates `A_crit = 50,000 m²`:** In unmodified `E0_LOCKED` `space_lem.cpp` (`1239dfd5…`), `A_crit` (`L1486`) throttles `Qm`, shutting down **both** bedrock erosion `Er` and alluvium entrainment `Es_cap`, creating unphysical headwater sediment traps (`F4 max_H_final = 25.873 m`). By contrast, `omega_crit` (`L1610–L1614`, `L1640`) throttles **bedrock detachment `Er` ONLY**, leaving alluvium entrainment `Es_cap = K_s * Q^0.5 * S` (`L1613`) **100% unthrottled** — directly matching Montgomery–Dietrich slope-area threshold physics ($A S^2 > \omega_c^2 = 900\text{ m}^2$) while directly lifting steady-state channel steepness `k_sn_eq`.

### Exact C++ `omega_crit` & `D_hill` equations verified on unmodified `space_lem.cpp` (`1239dfd5…`, incl. `ADV-02`)

Every C++ line below is verified byte-exact on `space_lem.cpp` (`1239dfd5…`, `0` C++ edits, `0` rebuilds) by `verify_cpp_omega_crit_equations(cpp_path)`:

- **`L23–L30` (`softplus`):** Overflow-free $C^1$ `softplus(u, w)` returns `u` for `u/w > 35`, `0.0` for `u/w < -35`, `u + w*log1p(exp(-u/w))` for `u > 0`, and `w*log1p(exp(u/w))` for `u <= 0`.
- **`L369`, `L1379–L1381`:** `omega_c = max(0.0, cfg.omega_crit) = 30.0` ($\text{m}^{1.5}\,\text{yr}^{-0.5}$, numerically $\text{m}$ of $A^{0.5} S$ for $m = 0.5, r = 1.0$), `omega_w = 0.1 * omega_c = 3.0`, `has_omega = (omega_c > 1e-15)`. Dispatched inside `step_fluvial_imfd_space` (`L2234–L2235`, `routing_mode == 2`).
- **`L1557–L1563` (Implicit lagged-`S_old` linearization):** `sp = Qm * S_old`, `psi = softplus(sp - omega_c, omega_w)`, `Kr_eff = K_r * clamp(psi / sp, 0.0, 1.0)`.
- **`L1610–L1614`, `L1640` (Bedrock-only decoupling):** `sp_c = Qm * Sc`, `psi_r = softplus(sp_c - omega_c, omega_w)`, `Er_rate = K_r * psi_r * th`, `dEr = K_r * psi_r * th_next * dt`, while **`Es_cap = K_s * sp_c` (`L1613`) is 100% unthrottled**.
- **`L1651` (Gauss-Seidel convergence & seed overwrite):** `if (pass >= 1 && max_deta < 1e-4) break;` guarantees at least 2 full GS passes (`space_gs_iters = 6`), overwriting the `pass = 0` `Qs_in` seed (`L1527`) before Step 7 enforces `< 1e-13` solid+pore mass closure.
- **`L2056–L2074`, `L2077`, `L2165`, `L2177–L2183`, `L2276–L2282` (`ADV-02`):** Conservative Roering (1999) nonlinear hillslope diffusion (`D_hill = 0.025`, `S_crit = 1.25`, `alpha_crit = 0.92`, `diff_2d_iso = 1`) strips alluvium first and bedrock second (`V_bed = V_req - H_avail_solid; ws.R[idx] -= V_bed / dA`, `L2056–L2074`), inside `run_space_lem` (`L2077`) with `precompute_jointing_and_micro` (`L2165`), `compute_solid_mass` (`L2177–L2183`, `phi = 0.3`), and `cumulative_rel_mass_residual` (`L2276–L2282`).

### Calibration-only sizing (`0` holdout data used) & steady-state `k_sn_eq_SPACE` (`ADV-01`)

`omega_crit = 30.0` (`omega_w = 3.0`) was sized exclusively from **`M_CAL` `IC (t=0)`** IMFD `p = 2` stream-power quantiles (`18,081` calibration cells; **zero `M_HOLD` input**):
- Gentle ridges: median $\omega = 7.8$ (`0.024%` active, `99.976%` shielded), p90 $\omega = 15.1$ (`0.138%` active, `99.862%` shielded).
- Tributaries & main channels: tributary median $\omega = 38.9$, main-channel p10 $\omega = 38.2$ (`21.96%` active), main-channel median $\omega = 71.8$ (`58.22%` active).

| `K_r = K_s` | No-threshold `k_sn_eq` (`omega_c = 0`) | Sharp-threshold `k_sn_eq` `(X - 30)(1 - b/X) = a` | Exact smooth `softplus(X - 30, 3)` `k_sn_eq` (`ADV-01`) | Smooth vs no-threshold | Smooth vs sharp |
|---:|---:|---:|---:|---:|---:|
| `1e-5` | `27.000 m` | `49.766170 m` (`1.843×`) | **`49.762504 m`** | **`1.843×`** | `-0.007%` |
| `3e-5` | `9.000 m` | `35.632266 m` (`3.959×`) | **`35.145814 m`** | **`3.905×`** | `-1.365%` |

### Strict single-factor isolation vs `ATT-108-I/J` & two-factor diff vs `ATT-108-E/F`

| Item | Status vs `ATT-108-I/J` (`G1..G4`) & `ATT-108-E/F` (`E1..E4`) | How enforced |
|---|---|---|
| `obs`, `IC`, `M_BASIN` (`27,033`), `M_CAL` (`18,081`), `M_HOLD` (`8,952 = 3,199` W `+ 5,753` E), `OBS_MAIN_CH`, `OBS_DD_CH`, `IC_BC`, `M_BAND_CHANGED` | byte-identical; read by hash from `att108a_npz` (`43ac56e9…`) & `att108c_npz` (`21c5d62d…`), **zero local `.npz`** | fresh recomputation from pinned `obsH` (`955ff7d6…`): `array_equal`, `IC` diff `0.0 m`; `IC_BC == IC` on `M_BASIN` bbox |
| D8 metrics, striping, `4–8`-cell fluting, `CP103` steep slopes, channel-density diagnostics, diffusion audit, solid+pore closure, review guard, comparison block, `select_candidate` | textually identical | **61 AST-verified definitions** verified identical across `ATT-108-A, C, E, G, I, K, M` (`0` predecessor imports) |
| All 90 `SimConfig` fields (`routing_mode = 2`, `mfd_p = 2.0`, `A_crit = 0.0`, `S_crit = 1.25`, `alpha_crit = 0.92`, `diff_2d_iso = 1`, `space_gs_iters = 6`, `K_r ∈ {1e-6..3e-5}`, `K_s = K_r`, `uniform_U = 1.5e-4`, `150 kyr`, `300` steps, `dt = 500 yr`, `outlet_mask = 15`, `bc_mode = 0`) | **`engine_differing_keys_vs_att108i == ["omega_crit"]`** (`0.0 → 30.0`); **`vs_att108e == ["D_hill", "omega_crit"]`** (`D_hill: 0.005 → 0.025`, `omega_crit: 0.0 → 30.0`) | `spec_parity_with_predecessors` + `validate_cfg_against_cpp` across all 90 fields for every `K_r` |
| `E0_LOCKED` dylib (`8196430a…`) & source (`1239dfd5…`) | unmodified, `0` C++ build | sha256 pinned; loaded only inside spawned child during `execute`; `verify_cpp_omega_crit_equations` checks every exact C++ line |
| Baseline `B0` & all 28 prior candidates (`C1..C4` .. `I1..I4`) | identical; **not re-run** | all **29** historical rows reproduced bit-exact (`0.0` diff) from pinned `eta` archives before `results/` may exist |

## 2. Frozen diagnostics, 29-trial `rank_matched` bounds & complete 29-trial historical reference table

All `CP108` diagnostics are carried forward AST-identically (plus companion full `2–8`-cell spectrum `spectrum_2_8c` logged side-by-side alongside primary tight-bbox `flute_ratio_4_8` and masked-`M_BASIN`). Across all **29** historical trials (`1–29`), `|rank_matched_f1_50m − rank_matched_exact_n_f1_50m|` remains **`<= 0.0051` on `M_HOLD`** (max `0.005022` on `F1`) and **`<= 0.0090` across all 5 masks** (max `0.008944` on `G2 M_HOLD_WEST`; max among `I1..I4` is `0.006204` on `I2 M_HOLD_EAST`). All 30 table rows below (`obs` + trials `1–29`, including certified `diag.max_H_final` for every solver trial `C1..I4`) are generated programmatically from `att108n_trend_csv`, `FROZEN_V99B_CP109B_SPEC.json`, and `att108b/d/f/h/j/l/n_run_summary.json` and verified cell-by-cell by `test_design_md_section2_table_parity`.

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

## 3. Candidates (trials 30–33; `<= 4` solver calls; `ADV-06` right-edge expectation)

| Index | ID | `K_r` | Primary `ATT-108-J` (`G_k`, `omega=0`) | Best Balanced `ATT-108-F` (`E_k`) | `ATT-108-N` / `L` / `H` / `D` / `B` |
|---:|---|---:|---|---|---|
| 30 | `J1_OMEGA30_DHILL025_Kr_1e-06` | `1e-6` | 18 (`G1`) | 10 (`E1`) | 26 (`I1`) / 22 (`H1`) / 14 (`F1`) / 6 (`D1`) / 2 (`C1`) |
| 31 | `J2_OMEGA30_DHILL025_Kr_3e-06` | `3e-6` | 19 (`G2`) | 11 (`E2`) | 27 (`I2`) / 23 (`H2`) / 15 (`F2`) / 7 (`D2`) / 3 (`C2`) |
| 32 | `J3_OMEGA30_DHILL025_Kr_1e-05` | `1e-5` | 20 (`G3`) | 12 (`E3`) | 28 (`I3`) / 24 (`H3`) / 16 (`F3`) / 8 (`D3`) / 4 (`C3`) |
| 33 | `J4_OMEGA30_DHILL025_Kr_3e-05` | `3e-5` | 21 (`G4`) | 13 (`E4`) | 29 (`I4`) / 25 (`H4`) / 17 (`F4`) / 9 (`D4`) / 5 (`C4`) |

**`ADV-06` physical expectation on `J3` vs `J4`:** Certified `G3` (`D_hill = 0.025, omega_crit = 0, K_r = 1e-5`) already has `M_CAL RMSE = 47.665 m (> E3)` and `Dd_basin = 0.603 (< 0.75)`. Because `omega_crit = 30.0` strictly decreases bedrock detachment everywhere relative to `G3`, **`J3` (`K_r = 1e-5`) is physically expected to under-incise**, making **`J4` (`K_r = 3e-5`, right edge of the fixed CP108 grid)** the decisive test trial (`58.2%` `IC` main-channel activity, `3.905×` smooth `k_sn_eq` lift from `9.0 → 35.15 m` while arresting `G4`'s `-64.03 m` ridge collapse).

## 4. Preregistered hypothesis `H_OMEGA_DHILL`, selection rule & MECE fallback tree

**Selection (`select_candidate`, AST-identical):** Strictly minimize `M_CAL` RMSE (tie-break higher `M_CAL` F1, then lower index) among **numerically valid comparable `J1..J4` trials ONLY**. `M_HOLD`, `M_HOLD_WEST`, and `M_HOLD_EAST` are strictly reporting-only.

**Hard Numerical Validity (ALL 4 trials `J1..J4`):**
- `diag.ok == 1` (plus `rc == 0`, finite `eta`, no timeout/child error);
- `solid_pore_closure.rel_closure_err <= 1e-11` (complete solid+pore volume budget, `space_lem.cpp` `L2177–L2183`, `L2276–L2282`);
- **`total_diff_substeps < 288,000` (strict `<` per `ADV-04`, warning logged at `>= 144,000` [`50%` of cap])**, disallowing full PCG saturation;
- `edge_ring_equals_init == True`.

**7 Strictly Non-Holdout-Leaking Falsification Sub-Clauses (ALL 7 must pass on `J*` and `J4`):**

| Clause | Metric & Trial Scope | Operator | Exact Frozen Threshold | Reference Anchor |
|---|---|---|---|---|
| **1a** | `M_CAL rmse_m(J*)` | `<` | `46.60748803779774 m` | Certified `E3` exact |
| **1b** | `M_CAL rmse_m(J4)` | `<=` | `54.858027115054114 m` | `0.70 × G4` (`78.368610 m`) |
| **2a** | `flute_ratio_4_8(J*)` (tight-bbox primary; masked-`M_BASIN` & `2–8c` spectrum reported side-by-side) | `<=` | `2.000000` | `E4 = 6.301`, `F4 = 4.501` |
| **2b** | `E_grid_iso(J*)` | `<=` | `0.75 × E_grid_iso(D_matched)` (`1.247127` / `1.537301` / `2.354178` / `2.712959` at `1e-6..3e-5`) | Unchanged anti-striping gate vs `D1..D4` |
| **2c (`ADV-05`)** | `M_BASIN 4nb > 1.25` on **`J*` AND `J4`** **AND** `diag.max_H_final(J*)` (`cgrad > 1.25` logged as companion) | `<=` and `<` | `<= 13` cells (`<= 0.05%` of `27,033`) on BOTH `J*` & `J4`; `max_H_final(J*) < 25.873394024683904 m` | Prevents `1b` cliff-spike loophole; `F4` `4nb=82`, `max_H=25.873 m` |
| **3a** | `Dd_ratio_basin(J*)` | `[min, max]` | `[0.75, 1.25]` | `G3 = 0.603`, `F4 = 1.490` |
| **3b** | `rank_matched_f1_50m(M_CAL, J*)` | `>` | `0.3524263522759741` | Certified `E3` exact |

**Strict 3-Way Verdict (`evaluate_h_omega_dhill`):**
- **`SUPPORTED`:** ALL 4 trials `J1..J4` pass hard numerical validity AND ALL 7 sub-clauses (`1a, 1b, 2a, 2b, 2c, 3a, 3b`) pass.
- **`FALSIFIED`:** Any completed trial fails hard numerical validity, OR any non-required trial crashes/fails all-4 validity, OR any comparable required trial (`J*` or `J4`) fails any sub-clause.
- **`NOT_TESTABLE`:** Only if required `J*` or `J4` is missing/crashed with undefined metrics (or all 4 trials pass hard validity with no failing clause yet a required metric is undefined).

**100% MECE Partition-Exhaustive Fallback Decision Tree (`ADV-06`, implemented in `classify_fallback_branch`):**

| Disjoint Outcome Branch | Exact Condition | Preregistered Next Action |
|---|---|---|
| **`SUPPORTED`** | Verdict == `SUPPORTED` | Lock $\theta_{\text{CP109}} = (K_r(J^*), D_{\text{hill}}=0.025, \omega_{\text{crit}}=30.0)$ + `E0_LOCKED` SHA-256 and advance to Untouched Complete-Watershed Blind Transfer (`Gate-T0 → T1 → T2`, starting with `#1 U3b` Noland Creek, NC; requires Owner `PERM_1..3`). |
| **`NOT_TESTABLE`** | Verdict == `NOT_TESTABLE` | Offline crash/timeout/undefined-metric post-mortem before any new preregistration (`0` retries inside `ATT-109-C`). |
| **`FALSIFIED_F_NUM`** | `FALSIFIED` & `not all_4_hard_valid` | Halt `omega_crit = 30.0` at `dt = 500 yr`, diagnose PCG/GS behavior offline, route to `Fallback F2` (`A_crit = 50,000, D_hill = 0.025`) or `dt`-diagnostic preregistration. |
| **`FALSIFIED_F_OVER`** | `FALSIFIED`, all 4 valid, `M_CAL bias(J4) < -25.0 m` | Route to **Fallback F1** (Coast Range forcing `U = 0.30 mm/yr, T = 300 kyr, n_steps = 600` at fixed `dt = 500 yr` + `omega_crit = 30.0` + `D_hill = 0.025`, 4 calls, `~180 s`) OR **Fallback F2** (`A_crit = 50,000, D_hill = 0.025`, 4 calls, `~90 s`). |
| **`FALSIFIED_F_STALL`** | `FALSIFIED`, all 4 valid, `bias(J4) >= -25.0 m`, (`Dd(J*) < 0.75` OR `Dd(J4) < 0.75`) | Route to **Fallback F2** (`A_crit = 50,000, D_hill = 0.025`) or lower `omega_crit = 15.0` (`omega_w = 1.5`); if linear $n=1$ relief compression persists across Tier-1, escalate to Tier-2 isolated C++ nonlinear $n=1.5$ Newton-Raphson (`PERM_4`). |
| **`FALSIFIED_F_MID` (`ADV-06`)** | `FALSIFIED`, all 4 valid, `bias(J4) >= -25.0 m`, `Dd(J*), Dd(J4) >= 0.75`, `RMSE(J4) <= 54.858 m` (`1b` passed) YET `RMSE(J*) >= 46.607 m` (`1a` failed) | Middle-zone right-edge rescue: if `mc_resid_M_CAL(J*) > +40 m` (mild under-incision at fixed `K_r <= 3e-5` edge) → **Fallback F1** (`U=0.30, T=300 kyr`) or `omega_crit = 15.0` / `F2`; if `mc_resid_M_CAL(J*) <= +40 m` (linear $n=1$ relief compression) → escalate to **Tier-2** (`PERM_4`, $n=1.5$). |
| **`FALSIFIED_F_OTHER`** | `FALSIFIED`, all 4 valid, `bias(J4) >= -25.0 m`, `Dd(J*), Dd(J4) >= 0.75`, not `F_MID` (e.g., `1a` passed while `2a/2b/2c/3a-high/3b` failed, or `1b` failed with `bias >= -25 m`) | Inspect failing morphological/alignment trade-off; route to `F1`/`F2` if only `3b` failed, or escalate to Tier-2 (`PERM_4`) if `2a/2c/3a-high` failed despite `D_hill = 0.025`. |

## 5. Outputs (written by `execute` under `results/`; strictly absent during readiness)

- **Per comparable trial (`J1..J4`, `attempt = ATT-109-C`):**
  - `cp109b_trialNN_<id>_terminal_eta.npz` (float64).
  - `cp109b_trialNN_<id>_terminal.png` (**`<= 3.5 MiB` per PNG**, per `ADV-08`): measured vs simulated with identical extent & `obs`-basin-range colour scale, hillshade, dedicated 4-column legend strip below both maps, full banner, and 9-line monospace footer displaying `M_CAL/M_HOLD/M_BASIN` RMSE/bias/F1/Dd, West/East holdout, `max_S`/`4nb>1.25`/`cgrad>1.25`/`max_H`, `CAL P50/rmF1` & `HOLD P50/R50/F25/rmF1/bufCov/lift`, `flute_4_8` (tight-bbox + masked), `E_grid_iso`, AND paired deltas vs **`ATT-108-J` (`G_k`, single-factor baseline)** AND vs **`ATT-108-F` (`E_k`, certified best balanced base)**.
- **Cumulative 33-trial benchmark trend (`trials 1–33`):** `cp108_elder_creek_benchmark_trend.csv` (exact 25-column schema unchanged; header + rows `1–29` copied verbatim byte-for-byte from frozen `ATT-108-N` CSV `b1a142ea…`; numerically valid comparable trials `30–33` appended with `attempt = ATT-109-C`, `boundary = MEASURED_EDGE_BAND`, `routing = IMFD_P2`, `A_crit_m2 = 0.0`, `D_hill_m2_yr = 0.025`) and 4-panel **8-band** trend PNG (`<= 3.5 MiB` per PNG, 7 hollow black rings at prior selections `4, 8, 12, 17, 20, 24, 28`, gold stars at `ATT-109-C` selection).
- **`cp109b_failures.csv`:** always created (header-only when 0 failures); any crashed/non-comparable/hard-validity-failing trial logged here.
- **`cp109b_run_summary.json`:** complete metrics, sub-basins, `channel_density` (5 masks), striping, `fluting_4_8`, `spectrum_2_8c`, `steep_relief`, solver `diag`, `diffusion_substeps_audit`, `solid_pore_closure`, `hard_numerical_validity`, paired deltas vs `ATT-108-J` (primary), `ATT-108-F`, `ATT-108-N`, `ATT-108-L`, `ATT-108-H`, `ATT-108-D`, `ATT-108-B`, and `B0`, `hypothesis_H_OMEGA_DHILL` (incl. `fallback_decision`), and claim limits.

## 6. Guards, caps (`ADV-08`), 149 upstream pins, `ADV-07` mirror test & honest disclosures

- **Caps (`ADV-08` explicit scope):** `<= 4` solver calls (`SolverBudget`), `0` retries, `3600 s` per-call and total wall cap (spawned child kill; expected total wall `~80–115 s` vs certified `ATT-108-J: 84.20 s`, `ATT-108-F: 92.05 s`, `ATT-108-N: 106.87 s`), **`50 MiB` (`52,428,800 B`) total results cap**, and **`3.5 MiB` (`3,670,016 B`) PER-PNG cap** enforced individually on each terminal PNG and the benchmark trend PNG.
- **`execute` refuses unless:** `results/` is absent; `--require-review-sha256` matches `V99B_CP109B_INDEPENDENT_READINESS_REVIEW.md` containing **exactly one** standalone `VERDICT: CLEAR_V99B_CP109B_READY_FOR_LIMITED_RUN` and zero other `VERDICT:` lines (rejecting `VERDICT: HOLD_V99B_CP109B_READINESS` and all 8 prior verdict tokens `V98`, `V98C`, `V98E`, `V98G`, `V98I`, `V98K`, `V98M`, `V99A`); `--require-manifest-sha256` matches `cp109b_readiness_manifest.json` and all 4 package files; all **149** pinned upstream files (`7` base + `21` A/B + `20` C/D + `19` E/F + `19` G/H + `19` I/J + `19` K/L + `19` M/N + `6` CP109-A) are byte-identical; SPEC/config/61-name AST code/ABI/`verify_cpp_omega_crit_equations` parity and bit-exact reproduction of all `29` historical trials pass before `results/` is created.
- **Offline `ADV-07` physics mirror verification:** With `ctypes` hard-blocked (`0` `.dylib` loads), `test_v99b_cp109b_readiness.py` includes a dedicated pure-Python mirror of `space_lem.cpp` (`L23–30`, `L37–70`, `L1541–1700`) verifying overflow-free `softplus(u, w)`, lagged-`S_old` GS convergence within `space_gs_iters = 6` at `omega_crit = 30.0`, exact bedrock-`Er`-only throttling vs 100% unthrottled alluvium `Es_cap`, and `< 1e-13` solid+pore mass closure.
- **Honest disclosures & epistemic scope:** (1) `IC_BC` uses measured `obs` only inside the 200 m perimeter collar (`>= 500 m` outside `M_BASIN`); (2) `IC` retains 400 m low-pass relief over `M_HOLD`, so all holdout numbers are strictly reporting-only relative changes; (3) Elder Creek spans 8 sequential attempts (`33` trials) creating indirect adaptive exposure — true out-of-sample generalization claims are strictly reserved for an untouched complete watershed (`Gate-T0 → T1 → T2`, `#1 U3b` Noland Creek, NC); (4) `CP78` `step_fluvial_imfd_space` `dt`-sensitivity applies (`dt = 500 yr`, `300` steps fixed, zero timestep-convergence claim); (5) `CP107` ALT-2 freeze preserved (`0` C++ changes); present-day morphology consistency only — **zero geological-history, formation-age, uplift-history, causal-history, historical-reconstruction, or field-validation claims**.

## 7. Author readiness verdict

All 14 offline readiness gates (`G1–G14`) and all offline unit tests (with `ctypes` hard-blocked, `0` `.dylib` loads, `0` `__pycache__`, `results/` absent) pass cleanly. The final state is recorded in `cp109b_readiness_manifest.json`. Author verdict: **READY FOR INDEPENDENT REVIEW** (does not authorize execution).

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/run_v99b_cp109b_omega_dhill.py execute --require-review-sha256 <SHA256_OF_V99B_CP109B_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp109b_readiness_manifest.json>
```
