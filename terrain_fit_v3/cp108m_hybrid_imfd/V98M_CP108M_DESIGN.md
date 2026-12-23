# V98M CP108 / ATT-108-M: Elder Creek Area-Thresholded Hybrid IMFD routing (`routing_mode = 3`) — frozen preregistration and readiness

**Status:** FROZEN PREREGISTRATION AND READINESS PACKAGE. **No real trials have been run, and the dylib has never been loaded by this package.** The execution of this preregistration is labelled **ATT-108-N**. The coordinator runs `execute` only after an independent readiness review.

**Banner for every output:** SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL AND HYBRID IMFD ROUTING — NOT A HISTORICAL RECONSTRUCTION

Package: `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/`. Source of truth: `FROZEN_V98M_CP108M_SPEC.json` (`frozen_design` must equal the runner's `FROZEN`; `execute` refuses otherwise).

## 1. Scientific problem, fair alternative comparison & exact Hybrid IMFD mechanism

The certified **ATT-108-L** outcome audit (`V98K_CP108L_OUTCOME_INDEPENDENT_AUDIT.md`, sha256 `c0768595…`) closed the 3-point single-factor hillslope diffusivity bracket (`D_hill = 0.005 / 0.0125 / 0.025 m²/yr` across `ATT-108-F/L/J`) and confirmed that **`E3_MFD_Kr_1e-05` (`ATT-108-F`)** remains the best balanced overall Elder Creek morphology fit across all 25 trials (`M_CAL RMSE 46.61 m`, `E_grid_iso 1.147`, `0/0` steep slopes `> S_crit = 1.25`). However, comparing pure D8 (`ATT-108-D`, `routing_mode = 0`) against uniform Holmgren IMFD (`ATT-108-F`, `routing_mode = 2`, `mfd_p = 2.0`) leaves a clean pure-routing trade-off unresolved:

1. **Uniform IMFD (`routing_mode = 2`, `E3`/`E4`) eliminated D8 grid-axis striping** (`E_grid_iso`: `3.139 → 1.147` at `1e-5`, `3.617 → 1.460` at `3e-5`) and improved calibration channel alignment (`M_CAL rmF1_50`: `0.295 → 0.352` at `1e-5`, `0.291 → 0.338` at `3e-5`) and `M_CAL` RMSE (`48.74 → 46.61 m`), **at the cost of valley-floor multi-thread fanning** (`Dd_ratio_basin`: `1.104` at `E3`, `1.449` at `E4`) and persistent `+67.4 m` main-channel / `+65.6 m` outlet under-incision at `1e-5`.
2. **Pure D8 (`routing_mode = 0`, `D3`/`D4`) kept single-thread valley concentration** (`Dd_ratio_basin = 1.000` at `D3`, outlet residual `+54.2 m` vs `+65.6 m` in `E3`), **but suffered severe axial grid striping** (`E_grid_iso = 3.139 / 3.617`) and worse `M_CAL` RMSE (`48.74 m`) and `M_CAL rmF1_50` (`0.295`).
3. **Pure routing test with zero parameter tuning:** Switching **only `routing_mode: 2 → 3`** (Area-Thresholded Hybrid Hillslope-to-Channel IMFD, pre-existing in unmodified `E0_LOCKED` `space_lem.cpp` `L366–L368`, `L1373–L1480`, `L2234–L2235`) while keeping the **exact pre-existing canonical C++ and `default_cfg_values` defaults `mfd_p_chan = 12.0` and `A_trans = 50,000.0 m²` (`0.05 km² = 80` cells)** untouched tests whether valley-floor focusing above `0.05 km²` reduces valley-floor fanning (`Dd` overshoot) and sharpens calibration main-channel alignment (`M_CAL rank_matched_f1_50m`, main-channel/outlet incision) **without relapsing into D8 axial striping** or touching hillslope `p = 2.0`, `D_hill = 0.005`, or `A_crit = 0.0`.

### Fair comparison of four routing / physics alternatives following certified `ATT-108-L`

| Option | Base & parameter / mode change | Mechanism, pros & cons | Decision for ATT-108-M/N |
|---|---|---|---|
| **Option A (SELECTED)** | **Single-switch `routing_mode: 2 → 3` (Hybrid IMFD)** on certified best balanced base **`ATT-108-F`** (`mfd_p = 2.0`, `A_crit = 0.0`, `D_hill = 0.005`, `IC_BC`), retaining canonical defaults **`mfd_p_chan = 12.0`, `A_trans = 50,000 m²`** with **ZERO tuning** | **Completes a clean 3-way single-switch routing triad (`D8 [0]` vs `IMFD p=2 [2]` vs `Hybrid IMFD p=2→12 [3]`)** across identical `IC_BC` and physics (`engine_differing_keys_vs_att108e == ["routing_mode"]` AND `vs_att108c == ["routing_mode"]` across all 90 fields). Keeps isotropic `p ≈ 2` on `94.2%` of `M_BASIN` (`A < 0.05 km²`) while focusing valleys (`p → 12`). Risk: strong channel focusing could still raise `E_grid_iso` or sharpen steep canyon walls at `3e-5` (monitored explicitly). | **SELECTED single-switch change** |
| **Option B (Baseline)** | **Keep uniform IMFD (`routing_mode = 2`, `E1..E4`)** | Certified best balanced morphology fit across 25 trials (`E3 M_CAL RMSE 46.61 m`, `E_grid_iso 1.147`, `0/0` steep slopes), but retains valley-floor fanning (`Dd_basin 1.104 / 1.449`) and `+67.4 m` main-channel under-incision. | **Retained as primary paired reference (`E_k`)** |
| **Option C (Contrast)** | **Pure D8 (`routing_mode = 0`, `D1..D4`)** | Single-thread channel focusing (`Dd_basin = 1.000` at `1e-5`, deeper outlet incision `+54.2 m`), but produces severe axial grid striping (`E_grid_iso = 3.139 / 3.617`) and worse `M_CAL` RMSE (`48.74 m`) and `M_CAL rmF1_50` (`0.295`). | **Retained as 3-way routing contrast (`D_k`)** |
| **Option D (Deferred)** | **Two-factor `(A_crit, D_hill)` factorial** (e.g., `A_crit = 5e4 m²` + `D_hill = 0.0125–0.025 m²/yr`) | Directly tests `F4` ridge protection + `H4`/`G4` steep-wall elimination complementarity, but introduces 2-factor interaction confounding and breaks strict single-factor isolation. | **DEFERRED to separate factorial preregistration** |

### Exact C++ Hybrid IMFD mechanism (`space_lem.cpp` `L366–L368`, `L1373–L1480`, `L2234–L2235`; verified directly from source)

Inside `step_fluvial_imfd_space` (`L1328`, dispatched for `cfg.routing_mode == 2 || cfg.routing_mode == 3` at `L2234–L2235`), `is_hybrid = (cfg.routing_mode == 3)` (`L1373`) runs a deterministic two-pass weighting on the cycle-free Barnes priority-flood DAG using canonical defaults `p_chan = 12.0` (`L1374`) and `A_trans = 50,000.0 m²` (`L1375`):

1. **Pass 1 (`build_mfd_weights(false)` + `accumulate_Q(false)`, `L1475–L1477`):** Uniform Holmgren MFD with `p_hill = mfd_p = 2.0` (`ratio * ratio` fast path, `L1435`) accumulates pre-focusing drainage area $A_{\text{pre}} = Q / \max(10^{-12}, r_{\text{runoff}})$ (`L1426`).
2. **Pass 2 (`build_mfd_weights(true)` + `accumulate_Q(has_infil)`, `L1478–L1480`):** Recomputes MFD weights with the smooth rational area-dependent exponent (`L1424–L1429`):
   $$p_{\text{local}}(A_{\text{pre}}) = p_{\text{hill}} + \frac{p_{\text{chan}} - p_{\text{hill}}}{1 + (A_{\text{trans}} / \max(A_{\text{pre}}, 10^{-6}))^2} = 2.0 + \frac{10.0}{1 + (5.0\times 10^4 / A_{\text{pre}})^2}$$
   Because `ratio = s_rt[d] / s_max <= 1.0` attains `1.0` on the steepest downhill neighbor, `w_sum = sym_sum8(w_raw) >= 1.0` strictly (`L1439–L1440`), guaranteeing zero overflow, zero division-by-zero, and exact solid+pore volume budget conservation (`space_lem.cpp` `L2178–L2184`, `L2276–L2282`, `< 1e-13` relative closure error).

| Drainage scale `A_pre` (cells at `25 m`) | Morphological regime in `M_BASIN` (`27,033` cells) | `p_local(A_pre)` | Focusing progress `(p - 2) / 10` |
|---|---|---:|---:|
| `1` cell (`625 m²`) | Ridge / divide cell | `2.002` | `0.02%` |
| `10` cells (`6,250 m²`) | Unchannelized hillslope (`25,471 / 27,033 = 94.22%` of `M_BASIN` has `A_obs < 0.05 km²`) | `2.154` | `1.54%` |
| `40` cells (`25,000 m²`) | Upper convergent hollow | `4.000` | `20.00%` |
| **`80` cells (`50,000 m² = A_trans`)** | **Canonical hillslope-to-channel transition midpoint** | **`7.000`** | **`50.00%`** |
| `160` cells (`0.10 km²`) | `Dd` drainage-network threshold | `10.000` | `80.00%` |
| `400` cells (`0.25 km²`) | Main-channel F1 threshold | `11.615` | `96.15%` |
| `≥ 1,600` cells (`≥ 1.00 km²`) | Trunk channel (outlet `~16.9 km²` → `12.000`) | `≥ 11.975` | `≥ 99.75%` |

### Strict single-switch identity vs `ATT-108-E/F` (and `ATT-108-C/D`)

| Item | Status vs `ATT-108-E/F` (base) & `ATT-108-C/D` (D8) | How it is enforced |
|---|---|---|
| `obs`, `IC`, `M_BASIN` (`27,033`), `M_CAL` (`18,081`), `M_HOLD` (`8,952 = 3,199` W `+ 5,753` E), `OBS_MAIN_CH`, `OBS_DD_CH`, `IC_BC`, `M_BAND_CHANGED` | byte-identical; read by hash from `att108a_npz` (`43ac56e9…`) & `att108c_npz` (`21c5d62d…`), **zero local `.npz`** | fresh recomputation from pinned `obsH` (`955ff7d6…`): `array_equal`, `IC` diff `0.0 m`; `IC_BC == IC` on `M_BASIN` bbox |
| D8 metric extractor, striping, `4–8`-cell fluting, `CP103` steep-slope, channel-density diagnostics, diffusion audit, solid+pore closure, review guard, comparison block, selection rule | textually identical | **61 AST-verified definitions**: `39` A–K + `7` C–K + `5` E–K + `3` G–K + `5` I–K + `2` K (`compute_solid_pore_closure`, `diffusion_substeps_audit`) |
| All 90 `SimConfig` fields (`mfd_p = 2.0`, `mfd_p_chan = 12.0`, `A_trans = 50,000.0`, `A_crit = 0.0`, `D_hill = 0.005`, `space_gs_iters = 6`, `S_crit = 1.25`, `alpha_crit = 0.92`, `diff_2d_iso = 1`, `K_r ∈ {1e-6..3e-5}`, `K_s = K_r`, `uniform_U = 1.5e-4`, `150 kyr`, `300` steps, `outlet_mask = 15`, `bc_mode = 0`) | identical except **`routing_mode = 3`** (`2` in E/F, `0` in C/D) | `spec_parity_with_predecessors` enforces `engine_differing_keys_vs_att108e == ["routing_mode"]` AND `vs_att108c == ["routing_mode"]` across all 90 fields |
| `E0_LOCKED` dylib (`8196430a…`) & source (`1239dfd5…`) | identical, unmodified | sha256 pinned; loaded only inside spawned child during `execute`; `verify_cpp_hybrid_imfd_equations` checks exact C++ lines |
| Baseline `B0` & all 24 prior candidates (`C1..C4`, `D1..D4`, `E1..E4`, `F1..F4`, `G1..G4`, `H1..H4`) | identical; **not re-run** | all **25** prior rows reproduced bit-exact from pinned `eta` archives before `results/` may exist |

## 2. Frozen diagnostics, 25-trial `rank_matched` bounds & complete 25-trial historical reference table

All `ATT-108-E` striping, `ATT-108-G` `4–8`-cell fluting (tight-bbox + strictly-masked `M_BASIN`), `M_HOLD_WEST` / `M_HOLD_EAST` sub-basins, `CP103` steep-slope / ridge-bias, `ATT-108-I` density-inflation channel diagnostics (`f1_25m`, `buf_cov_50m`, `lift_50m`, `rank_matched_f1_50m/25m`, `rank_matched_exact_n_f1_50m/25m`), and `ATT-108-K` numerical hygiene audits (`diffusion_substeps_audit` vs the `288,000` PCG cap and `solid_pore_closure` matching `space_lem.cpp` `L2178–L2184`, `L2276–L2282` with `phi = 0.3`) are carried forward AST-identically (never used for selection; 25-column benchmark CSV schema unchanged).

**Exact 25-trial `rank_matched_f1_50m` vs `rank_matched_exact_n_f1_50m` bounds:** Primary `rank_matched_f1_50m` evaluates `sim_ch_rm = (A_sim >= A_thr)` over the full ROI (matching `ATT-108-H` audit §4.4 verbatim and tie-order invariant), whereas companion `rank_matched_exact_n_f1_50m` restricts `sim_ch_ex` strictly inside `mask` to the exact top `N_obs` cells ordered by `(A_sim, -row, -col)` descending. Across all **25** historical trials (`1–25`), `|rank_matched_f1_50m − rank_matched_exact_n_f1_50m|` remains **`<= 0.0051` on `M_HOLD`** (max `0.005022` on `F1`: `0.3451` vs `0.3401`) and **`<= 0.0090` across all 5 masks** (max `0.008944` on `G2 M_HOLD_WEST`: `0.4900` vs `0.4989`), driven by both discrete `625 m²` area ties at `A_thr` and outside-mask border-EDT cells within `50 m` (`2` cells) of the mask perimeter that can contribute recall in full-ROI `sim_ch_rm` but not in mask-only `sim_ch_ex`.

| # | Trial | `M_HOLD` `n_sim/228` | `M_HOLD` `F50` (`P50` / `R50`) | `M_HOLD` `F25` | `bufCov` (`lift`) | `M_HOLD` `rmF1_50` (`W` / `E`) | `M_CAL` `P50` (`lift` / `rmF1_50`) | `flute_4_8` (`masked`) | `E_grid_iso` | `Dd_basin` | `4nb>1.25` |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| — | `obs` | `228/228` | `1.000 (1.000/1.000)` | `1.000` | `12.4% (8.04×)` | `1.000 (1.000 / 1.000)` | `1.000 (6.94× / 1.000)` | `1.000 (1.000)` | `0.917` | `1.000` | `0` |
| 1 | `B0` | `143/228` | `0.248 (0.322/0.202)` | `0.168` | `8.0% (2.52×)` | `0.2623 (0.3003 / 0.2333)` | `0.349 (2.28× / 0.317)` | `0.000 (0.000)` | `n/a` | `0.698` | `0` |
| 2 | `C1` | `147/228` | `0.245 (0.313/0.202)` | `0.166` | `8.2% (2.46×)` | `0.2902 (0.3825 / 0.2476)` | `0.314 (2.25× / 0.327)` | `0.018 (0.013)` | `1.663` | `0.690` | `0` |
| 3 | `C2` | `154/228` | `0.241 (0.299/0.202)` | `0.163` | `8.6% (2.35×)` | `0.2853 (0.3500 / 0.2417)` | `0.329 (2.35× / 0.317)` | `0.127 (0.087)` | `2.050` | `0.695` | `0` |
| 4 | `C3` (sel B) | `154/228` | `0.257 (0.318/0.215)` | `0.174` | `8.6% (2.50×)` | `0.3464 (0.5140 / 0.2386)` | `0.315 (2.31× / 0.295)` | `0.769 (0.532)` | `3.144` | `1.002` | `0` |
| 5 | `C4` | `165/228` | `0.249 (0.297/0.215)` | `0.169` | `9.3% (2.32×)` | `0.3136 (0.3940 / 0.2566)` | `0.319 (2.28× / 0.294)` | `2.029 (1.430)` | `3.698` | `1.261` | `4` |
| 6 | `D1` | `147/228` | `0.245 (0.313/0.202)` | `0.166` | `8.2% (2.46×)` | `0.2902 (0.3825 / 0.2476)` | `0.310 (2.23× / 0.325)` | `0.018 (0.013)` | `1.663` | `0.693` | `0` |
| 7 | `D2` | `154/228` | `0.241 (0.299/0.202)` | `0.163` | `8.6% (2.35×)` | `0.2853 (0.3500 / 0.2417)` | `0.329 (2.34× / 0.318)` | `0.127 (0.087)` | `2.050` | `0.693` | `0` |
| 8 | **`D3` (sel D)** | `154/228` | `0.257 (0.318/0.215)` | `0.174` | `8.6% (2.50×)` | `0.3464 (0.5140 / 0.2386)` | `0.318 (2.32× / 0.295)` | `0.775 (0.537)` | **`3.139`** | `1.000` | `0` |
| 9 | **`D4`** | `165/228` | `0.249 (0.297/0.215)` | `0.169` | `9.3% (2.32×)` | `0.3004 (0.3771 / 0.2566)` | `0.318 (2.26× / 0.291)` | `2.253 (1.615)` | **`3.617`** | `1.254` | `4` |
| 10 | `E1` | `144/228` | `0.233 (0.285/0.197)` | `0.178` | `8.0% (2.47×)` | `0.2883 (0.3717 / 0.2001)` | `0.421 (2.92× / 0.351)` | `0.026 (0.018)` | `0.132` | `0.453` | `0` |
| 11 | `E2` | `148/228` | `0.257 (0.311/0.219)` | `0.214` | `7.9% (2.77×)` | `0.2889 (0.5052 / 0.1701)` | `0.348 (2.55× / 0.368)` | `0.206 (0.142)` | `0.519` | `0.547` | `0` |
| 12 | **`E3` (sel F)** | `181/228` | `0.382 (0.420/0.351)` | `0.279` | `10.0% (3.52×)` | `0.3859 (0.6449 / 0.2254)` | `0.395 (2.90× /` **`0.352`**`)` | `1.590 (1.100)` | `1.147` | **`1.104`** | `0` |
| 13 | **`E4`** | `222/228` | `0.376 (0.378/0.373)` | `0.260` | `12.2% (3.05×)` | `0.3698 (0.5233 / 0.2500)` | `0.383 (2.78× /` **`0.338`**`)` | `6.301 (4.339)` | `1.460` | **`1.449`** | `57` |
| 14 | `F1` | `160/228` | `0.349 (0.463/0.281)` | `0.273` | `8.2% (3.41×)` | `0.3451 (0.5567 / 0.2183)` | `0.419 (2.86× / 0.359)` | `0.032 (0.022)` | `0.151` | `0.460` | `0` |
| 15 | `F2` | `189/228` | `0.375 (0.402/0.351)` | `0.267` | `10.1% (3.47×)` | `0.3682 (0.4825 / 0.2674)` | `0.321 (2.36× / 0.400)` | `0.245 (0.168)` | `0.518` | `0.611` | `0` |
| 16 | `F3` | `263/228` | `0.389 (0.365/0.417)` | `0.295` | `13.9% (3.00×)` | `0.3536 (0.4756 / 0.2832)` | `0.339 (2.50× / 0.393)` | `1.484 (1.011)` | `0.915` | `1.048` | `0` |
| 17 | `F4` (sel H) | `288/228` | `0.444 (0.403/0.496)` | `0.342` | `15.4% (3.22×)` | `0.4039 (0.4302 / 0.3906)` | `0.382 (2.69× / 0.369)` | `4.501 (3.073)` | `1.217` | `1.490` | `82` |
| 18 | `G1` | `141/228` | `0.227 (0.284/0.189)` | `0.153` | `7.8% (2.42×)` | `0.2540 (0.2791 / 0.2361)` | `0.378 (2.75× / 0.327)` | `0.002 (0.002)` | `0.072` | `0.474` | `0` |
| 19 | `G2` | `124/228` | `0.260 (0.339/0.211)` | `0.191` | `6.8% (3.08×)` | `0.2956 (0.4900 / 0.0910)` | `0.367 (2.76× / 0.293)` | `0.024 (0.017)` | `0.159` | `0.400` | `0` |
| 20 | `G3` (sel J) | `147/228` | `0.384 (0.463/0.329)` | `0.271` | `8.0% (4.13×)` | `0.3638 (0.5812 / 0.2234)` | `0.429 (3.13× / 0.366)` | `0.172 (0.131)` | `0.771` | `0.603` | `0` |
| 21 | `G4` | `221/228` | `0.350 (0.348/0.351)` | `0.252` | `12.2% (2.89×)` | `0.3615 (0.5751 / 0.2463)` | `0.384 (2.63× / 0.346)` | `1.785 (1.353)` | `1.051` | `1.397` | `0` |
| 22 | `H1` | `142/228` | `0.229 (0.282/0.193)` | `0.182` | `7.9% (2.46×)` | `0.2604 (0.2488 / 0.2557)` | `0.410 (2.88× / 0.316)` | `0.009 (0.006)` | `0.070` | `0.478` | `0` |
| 23 | `H2` | `135/228` | `0.267 (0.341/0.219)` | `0.197` | `7.2% (3.04×)` | `0.2845 (0.5041 / 0.0982)` | `0.366 (2.63× / 0.341)` | `0.068 (0.047)` | `0.320` | `0.436` | `0` |
| 24 | `H3` (sel L) | `197/228` | `0.356 (0.360/0.351)` | `0.266` | `10.6% (3.32×)` | `0.3504 (0.5572 / 0.2251)` | `0.426 (3.03× / 0.377)` | `0.608 (0.431)` | `0.830` | `0.867` | `0` |
| 25 | `H4` | `223/228` | `0.379 (0.386/0.373)` | `0.270` | `12.2% (3.05×)` | `0.3742 (0.6100 / 0.1918)` | `0.386 (2.74× / 0.330)` | `3.541 (2.508)` | `1.253` | `1.461` | `0` |

## 3. Candidates (trials 26–29; `≤ 4` solver calls)

| Index | ID | `K_r` | Primary `ATT-108-F` (IMFD `2`) | 3-way `ATT-108-D` (D8 `0`) | `ATT-108-L` / `J` (`D_hill`) | `ATT-108-H` (`A_crit`) / `B` |
|---|---|---|---|---|---|---|
| 26 | `I1_HYBRID_Kr_1e-06` | `1e-6` | 10 (`E1_MFD_Kr_1e-06`) | 6 (`D1_BC_Kr_1e-06`) | 22 (`H1`) / 18 (`G1`) | 14 (`F1`) / 2 (`C1`) |
| 27 | `I2_HYBRID_Kr_3e-06` | `3e-6` | 11 (`E2_MFD_Kr_3e-06`) | 7 (`D2_BC_Kr_3e-06`) | 23 (`H2`) / 19 (`G2`) | 15 (`F2`) / 3 (`C2`) |
| 28 | `I3_HYBRID_Kr_1e-05` | `1e-5` | 12 (`E3_MFD_Kr_1e-05`) | 8 (`D3_BC_Kr_1e-05`) | 24 (`H3`) / 20 (`G3`) | 16 (`F3`) / 4 (`C3`) |
| 29 | `I4_HYBRID_Kr_3e-05` | `3e-5` | 13 (`E4_MFD_Kr_3e-05`) | 9 (`D4_BC_Kr_3e-05`) | 25 (`H4`) / 21 (`G4`) | 17 (`F4`) / 5 (`C4`) |

## 4. Preregistered primary hypothesis `H_HYBRID` (strictly non-holdout-leaking) & selection rule

**`H_HYBRID` (ZERO threshold loosening, ZERO `M_HOLD` leakage):** Tested on $K_r \in \{10^{-5}, 3\times 10^{-5}\}$ (`I3` vs `E3`/`D3` and `I4` vs `E4`/`D4`). Requires **ALL THREE clauses at BOTH $K_r$ values**:

1. **Clause 1 (Anti-striping preservation — unchanged gate from `ATT-108-E/G/I/K`):** $E_{\text{grid,iso}}(I_k) \le 0.75 \cdot E_{\text{grid,iso}}(D_k)$
   - Locked limits: `<= 2.354178` at `1e-5` (`0.75 × 3.138904`) and `<= 2.712959` at `3e-5` (`0.75 × 3.617279`).
2. **Clause 2 (Valley-fanning / tributary-density reduction without channel collapse — unchanged gate from `ATT-108-I/K`):** $0.75 \le \text{Dd\_ratio}_{\text{basin}}(I_k) < \text{Dd\_ratio}_{\text{basin}}(E_k)$
   - Locked bounds: `0.75 <= Dd_ratio_basin(I3) < 1.103831` at `1e-5` and `0.75 <= Dd_ratio_basin(I4) < 1.448556` at `3e-5`.
3. **Clause 3 (Density-matched calibration channel alignment without calibration RMSE regression — strictly `M_CAL`, ZERO holdout leakage):**
   - `rank_matched_f1_50m(M_CAL, I_k) > rank_matched_f1_50m(M_CAL, E_k)` at **BOTH** `1e-5` (`> 0.352426`) and `3e-5` (`> 0.337697`), **AND**
   - `RMSE(M_CAL, I3) <= RMSE(M_CAL, E3)` (`<= 46.607488 m`) at the `M_CAL`-selected reference `K_r = 1e-5`.

- **Strict 3-way verdict:** `SUPPORTED` (both `I3`, `I4` comparable and all 3 clauses pass at both `K_r`); `FALSIFIED` (any comparable trial in `{I3, I4}` fails any clause); `NOT_TESTABLE` (otherwise, including any undefined required metric).
- **Secondary diagnostics reported side-by-side (never hidden, never replacing primary gates):** `4–8`-cell fluting `P_off_4_8` / `flute_ratio_4_8` (tight-bbox + masked-`M_BASIN`, explicitly compared vs `<= 0.70× E_k` benchmark), full `M_HOLD` / `M_HOLD_WEST` / `M_HOLD_EAST` RMSE, bias, `F1_50m`, `P50`, `R50`, `F25`, `buf_cov_50m`, `lift_50m`, `rank_matched_f1_50m`, `rank_matched_exact_n_f1_50m`, `Dd`, `|ln Dd|`, `CP103` steep slopes (`4nb`/`cgrad > 1.25`), `max_H_final`, `mc_resid`, `outlet_resid`, `ridge_top20_bias_m`, `diffusion_substeps_audit` (`total_diff_substeps` vs `288,000` cap), and `solid_pore_closure` (`phi = 0.3`, `space_lem.cpp` `L2178–L2184`, `L2276–L2282`).
- **Explicit claim boundary:** `H_HYBRID = SUPPORTED` measures **ONLY** anti-striping preservation (`<= 0.75× D8`), `M_BASIN` `Dd`-overshoot reduction without channel collapse (`>= 0.75`), and `M_CAL` density-matched channel alignment without `M_CAL` RMSE regression at `K_r = 1e-5` — **NOT** holdout improvement, hillslope fluting suppression, steep-slope elimination, geological/historical reconstruction, or field validation.
- **Selection:** Minimize `M_CAL` RMSE (tie-break higher `M_CAL` F1) strictly among comparable `I1..I4` trials (AST-identical `select_candidate`). Prior selections (`4 C3`, `8 D3`, `12 E3`, `17 F4`, `20 G3`, `24 H3`) stand untouched.

## 5. Outputs (written by `execute` under `results/`; nothing exists yet)

- **Per comparable trial (`I1..I4`, `attempt = ATT-108-N`):**
  - `cp108m_trialNN_<id>_terminal_eta.npz` (float64).
  - `cp108m_trialNN_<id>_terminal.png` (`≤ 3.5 MiB`): measured vs simulated maps with identical extent & `obs`-basin-range colour scale, hillshade, overlays, dedicated 4-column horizontal legend below both maps, full banner, and 8-line monospace footer (CAL/HOLD/BASIN metrics, West/East holdout, CAL + HOLD density audit, `max_S`/`4nb>Scrit`, `flute_4_8`, `E_grid_iso`, striping geometry, and paired `ATT-108-N − ATT-108-F` deltas).
- **Cumulative 29-trial benchmark trend (`trials 1–29`):** `cp108_elder_creek_benchmark_trend.csv` and **4-panel** `.png` (`≤ 3.5 MiB`).
  - CSV carries forward the exact 25-column schema unchanged, copying header + rows `1–25` verbatim byte-for-byte from frozen `ATT-108-L` CSV (`5886e0de…`) and appending comparable `ATT-108-N` trials `26–29` (`attempt = ATT-108-N`, `boundary = MEASURED_EDGE_BAND`, `routing = HYBRID_IMFD_P12`, `A_crit_m2 = 0.0`, `D_hill_m2_yr = 0.005`).
  - **4-panel PNG** renders 7 cleanly shaded attempt bands (`ATT-108-B/D/F/H/J/L/N`), `B0 ref (dotted)` covering all 4 panels, hollow black rings at all 6 prior selections (`4 C3`, `8 D3`, `12 E3`, `17 F4`, `20 G3`, `24 H3`), gold stars at `ATT-108-N` selection, and legible rotated x-axis labels across trials `1–29`.
- **`cp108m_failures.csv`:** always created (header-only when 0 failures); any non-comparable trial logged cleanly.
- **`cp108m_run_summary.json`:** full metrics, sub-basins, `channel_density` (all 5 masks), striping, `fluting_4_8`, `steep_relief`, solver `diag`, `diffusion_substeps_audit`, `solid_pore_closure`, paired deltas vs `ATT-108-F` (primary), `ATT-108-D` (pure D8), `ATT-108-L`, `ATT-108-J`, `ATT-108-H`, `ATT-108-B`, and `B0`, `H_HYBRID` verdict, and claim limits.

## 6. Guards, caps, 124 upstream pins, untouched-catchment reserve & honest disclosures

- **Caps:** `≤ 4` solver calls (`SolverBudget`), `0` retries, `3600 s` per-call and total wall cap (enforced via spawned child kill; sole process that ever loads dylib; expected total wall time `~95–130 s` vs certified `ATT-108-F: 92.05 s`, `ATT-108-J: 84.20 s`, `ATT-108-L: 89.83 s`), `50 MiB` storage cap, `3.5 MiB` per-PNG cap.
- **`execute` refuses unless:** `results/` is absent; `--require-review-sha256` matches `V98M_CP108M_INDEPENDENT_READINESS_REVIEW.md` with **exactly one** standalone line `VERDICT: CLEAR_V98M_CP108M_READY_FOR_LIMITED_RUN` and no other `VERDICT:` line (rejecting `VERDICT: HOLD_V98M_CP108M_READINESS` and all 6 predecessor tokens `V98`, `V98C`, `V98E`, `V98G`, `V98I`, `V98K`); `--require-manifest-sha256` matches `cp108m_readiness_manifest.json` and all 4 package files; all **124** pinned upstream files (`7` base + `21` A/B + `20` C/D + `19` E/F + `19` G/H + `19` I/J + `19` K/L, incl. `c0768595…`, `5886e0de…`, `e27d4447…`) are unchanged; SPEC/config/code/ABI/C++ Hybrid-IMFD parity and bit-exact reproduction of all `25` historical trials pass before `results/` is created.
- **Untouched-catchment generalization reserve:** Elder Creek now spans 7 sequential `CP108` attempts (`29` cumulative trials: `B/D/F/H/J/L/N`). Even though `M_HOLD` is strictly reporting-only and never used in design, parameter choice, hypothesis thresholds, or trial selection, repeated inspection of Elder Creek holdout summaries across sequential attempts creates indirect adaptive exposure. Any true out-of-sample or field-generalization claim **MUST be reserved for a completely untouched complete watershed** never previously inspected or run.
- **Honest disclosures:** (1) `IC_BC` blends measured `obs` inside the 200 m perimeter collar (`≥ 500 m` outside `M_BASIN`, `0` scoring cells); (2) `IC` carries `400 m` low-pass relief over `M_HOLD`, so all holdout results are stated solely relative to `B0` and same-`K` predecessors; (3) `CP78` `step_fluvial_imfd_space` dynamic-DAG `dt`-sensitivity caveat applies equally to `routing_mode = 3` (fixed `dt = 500 yr`, `300` steps, zero timestep-convergence claim); (4) `CP103` steep-slope, `288,000`-iteration PCG cap, and solid+pore mass-closure (`L2178–L2184`, `L2276–L2282`) monitoring apply explicitly; (5) `CP107` ALT-2 freeze (`80153de3…`) preserved with zero mechanisms added; present-day morphology consistency only — **zero geological-history, formation-age, uplift-history, causal, historical-reconstruction, or field-validation claims**.

## 7. Author readiness verdict

All 14 readiness gates (G1–G14) pass offline with zero dylib loads, zero `__pycache__`, and `results/` absent. The final run is recorded in `cp108m_readiness_manifest.json`. The author verdict is **READY FOR INDEPENDENT REVIEW**; this verdict does not authorize execution.

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/run_v98m_cp108m_hybrid_imfd.py execute --require-review-sha256 <SHA256_OF_V98M_CP108M_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp108m_readiness_manifest.json>
```
