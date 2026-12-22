# V98K CP108 / ATT-108-K: Elder Creek midpoint hillslope diffusivity (`D_hill = 0.0125 m²/yr`) — frozen preregistration and readiness

**Status:** FROZEN PREREGISTRATION AND READINESS PACKAGE. **No real trials have been run, and the dylib has never been loaded by this package.** The execution of this preregistration is labelled **ATT-108-L**. The coordinator runs `execute` only after an independent readiness review.

**Banner for every output:** SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL, IMFD ROUTING AND D_HILL=0.0125 — NOT A HISTORICAL RECONSTRUCTION

Package: `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/`. Source of truth: `FROZEN_V98K_CP108K_SPEC.json` (`frozen_design` must equal the runner's `FROZEN`; `execute` refuses otherwise).

## 1. Scientific problem, comparison of 3 alternatives & strictly mechanistic/calibration-only selection

The certified **ATT-108-J** outcome audit (`V98I_CP108J_OUTCOME_INDEPENDENT_AUDIT.md`, sha256 `30fe6e57…`) proved the Perron Péclet fluting mechanism while cleanly falsifying `5×` diffusivity (`D_hill = 0.025 m²/yr`, `H_DHILL = FALSIFIED`, `5/6` clauses passed):

1. **Confirmed canyon-wall fluting & steep-slope elimination at `3e-5` (`G4` passed `3/3`):** Unlike smooth `A_crit = 5e4 m²` (`F4`, which worsened own-canyon ribbing `13.00 → 13.81 m` and spiked `82 / 110` cells `> S_crit = 1.25`), `D_hill = 0.025` cut `G4` `4–8`-cell fluting by `−71.7%` (`6.301× → 1.785× obs`), lowered `M_BASIN` `Dd_ratio` (`1.449 → 1.397`), kept `E_grid_iso = 1.051` (`0.29× D4`), and eliminated every `> S_crit` slope (`0 / 0` across all 4 trials), though `G4` remained heavily over-eroded (`bias = −64.1 m`).
2. **Oversmoothed `K_r = 1e-5` (`G3` failed Clause 2 anti-collapse floor):** Raising `D_hill` to `0.025` (`L_D = 50.00 m = 2.000 dx`) crushed `G3` fluting far below natural Elder Creek (`1.590× → 0.172× obs`, `−89.2%`) and collapsed `M_BASIN` drainage density from `1.104` (`E3`) to **`0.603 < 0.75`** (`M_CAL Dd 1.090 → 0.577`), slightly worsening `M_CAL` RMSE (`46.61 → 47.66 m`).
3. **Bracket established strictly by calibration & spectral physics:** `ATT-108-F` (`D_hill = 0.005`, `E3`) remains the certified best balanced Elder Creek base across all 21 trials, with `ATT-108-F` (`0.005`) and `ATT-108-J` (`0.025`) bracketing the diffusivity optimum cleanly from below and above.

### Fair comparison of three design alternatives following certified `ATT-108-J`

| Option | Base & parameter / mode change | Mechanism, pros & cons | Decision for ATT-108-K/L |
|---|---|---|---|
| **Option A (SELECTED)** | **Single-factor `D_hill: 0.005 → 0.0125 m²/yr` (`2.5×` baseline, `0.5×` `ATT-108-J`)** on certified best balanced base **`ATT-108-F`** (`A_crit = 0.0`, `routing_mode = 2`, `mfd_p = 2.0`, `IC_BC`) | **Closes the single-factor `D_hill` bracket (`0.005 → 0.0125 → 0.025`)** with zero factor confounding, yielding exact single-factor deltas vs `ATT-108-F` (`H_k − E_k`) and `ATT-108-J` (`H_k − G_k`). Grounded analytically in the 2D diagonal grid Nyquist cutoff ($L_D = \sqrt{2}\,\Delta x$) at `M_CAL`-selected `K_r = 1e-5`, directly targeting `4–8`-cell diagonal fluting without collapsing `Dd_basin < 0.75`. | **SELECTED single-factor change** |
| **Option B** | **Hybrid IMFD** (`routing_mode = 3`, 2-parameter change `mfd_p_chan = 12.0`, `A_trans = 5.0e4 m²` in `space_lem.cpp` L1374–L1431; `D_hill = 0.005`) | Keeps `p_local ≈ 2.0` and `D_hill = 0.005` (`L_D = 22.4 / 12.9 m < dx`) on unchannelized hillslopes (`A < 5e4 m²`), so it does not target hillslope fluting, while concentrating flow (`p_local → 12`) inside valleys where it risks D8 grid-axis striping relapse; better tested as an independent follow-up after closing the single-factor `D_hill` bracket. | **REJECTED for this step** |
| **Option C** | **Two-factor `(A_crit, D_hill)` factorial** (e.g., `A_crit = 5.0e4 m²` + `D_hill = 0.0125–0.025 m²/yr`) | Breaks single-factor attribution (cannot separate ridge protection from canyon-wall smoothing cleanly until the pure `D_hill` curve is closed); best reserved as a dedicated factorial follow-up after closing the single-factor `D_hill` bracket. | **REJECTED for this step** |

### Strictly mechanistic & calibration-only derivation of `D_hill = 0.0125 m²/yr` (ZERO `M_HOLD` tuning)

1. **Analytic 2D diagonal grid Nyquist cutoff:** At the `M_CAL`-selected reference erodibility `K_r = 1e-5` (selected strictly by `M_CAL` RMSE across `ATT-108-B`, `D`, `F`, and `J`) with `r = 1.0`, `m = 0.5`, setting the Perron Péclet length equal to the 2D square-lattice diagonal spacing
   $$L_D = \sqrt{\frac{D_{\text{hill}}}{K_r \sqrt{r}}} = \sqrt{2}\,\Delta x = 35.3553\text{ m} \implies D_{\text{hill}} = 2\,\Delta x^2 K_r \sqrt{r} = 2 \times 625 \times 10^{-5} = \mathbf{0.0125\text{ m}^2/\text{yr}}$$
   (`2.5×` baseline), directly targeting diagonal off-grid `4–8`-cell (`100–200 m`) fluting on the `25 m` lattice without peeking at `M_HOLD`.
2. **Calibration & spectral bracketing:** `ATT-108-F` (`0.005`, `L_D = 22.36 m = 0.894 dx`) gave `M_CAL` RMSE `46.61 m`, `M_CAL` `Dd = 1.090` (`M_BASIN 1.104`), `flute_4_8 = 1.590× obs`; `ATT-108-J` (`0.025`, `L_D = 50.00 m = 2.000 dx`) oversmoothed `1e-5` (`M_CAL` RMSE `47.66 m`, `M_CAL` `Dd = 0.577`, `M_BASIN 0.603 < 0.75`, `flute_4_8 = 0.172× obs`) while passing `3/3` clauses at `3e-5`. `0.0125 m²/yr` bisects the bracket in `L_D` (`35.36 m` vs linear midpoint `36.18 m`, geometric midpoint `33.44 m`) and factor space (`1× → 2.5× → 5×`), sits squarely inside published Coast Range soil diffusivity (`0.005–0.05 m²/yr`; Roering et al. 1999; Perron et al. 2008, 2009), and preserves macro-scale `400 m` IC valleys ($\sqrt{2 D_{\text{hill}} T} = 61.24\text{ m} \ll 400\text{ m}$).
3. **Nonlinear Roering test at `K_r = 3e-5`:** Across all four `K_r` values, `L_D` is `111.80 m (4.47 dx)` at `1e-6`, `64.55 m (2.58 dx)` at `3e-6`, **`35.36 m (1.414 dx)` at `1e-5`**, and **`20.41 m (0.8165 dx)` at `3e-5`**. At `3e-5`, `H4` cleanly tests whether nonlinear Roering slope amplification (`q = D_hill s_par / (1 - (|grad eta|/S_crit)^2)`, parallel Jacobian denominator `(1 - (S/S_crit)^2)^2`, regularized tangent cap `(1 + alpha^2)/(1 - alpha^2)^2 = 78.2606×` at `alpha_crit = 0.92`, `space_lem.cpp` L1704–L1728; `c_lin = 0.010`, `c_max = 0.783` bedrock, `c_lin_sed = 0.0143`, `c_max_sed = 1.118` on sediment cover) still delivers `≥ 30%` canyon-wall fluting suppression and `Dd` reduction without full `5×` linear diffusivity.

### Strict single-factor identity vs `ATT-108-E/F` and `ATT-108-I/J`

| Item | Status vs `ATT-108-E/F` (base) & `ATT-108-I/J` | How it is enforced |
|---|---|---|
| `obs`, `IC`, `M_BASIN` (`27,033`), `M_CAL` (`18,081`), `M_HOLD` (`8,952 = 3,199` W `+ 5,753` E), `OBS_MAIN_CH`, `OBS_DD_CH`, `IC_BC`, `M_BAND_CHANGED` | byte-identical; read by hash from `att108a_npz` (`43ac56e9…`) & `att108c_npz` (`21c5d62d…`), **zero local `.npz`** | fresh recomputation from pinned `obsH` (`955ff7d6…`): `array_equal`, `IC` diff `0.0 m`; `IC_BC == IC` on `M_BASIN` bbox |
| D8 metric extractor, striping, `4–8`-cell fluting, `CP103` steep-slope, density-inflation channel diagnostics, C++ check, review guard, comparison block, selection rule | textually identical | **59 AST-verified definitions**: `39` A/C/E/G/I + `7` C/E/G/I + `5` E/G/I + `3` G/I + `5` I (`compute_channel_density_diag`, `channel_density_sanity_controls`, `verify_cpp_dhill_equations`, `check_review`, `compare_block`) |
| All 90 `SimConfig` fields (`routing_mode = 2`, `mfd_p = 2.0`, `A_crit = 0.0`, `space_gs_iters = 6`, `S_crit = 1.25`, `alpha_crit = 0.92`, `diff_2d_iso = 1`, `K_r ∈ {1e-6..3e-5}`, `K_s = K_r`, `uniform_U = 1.5e-4`, `150 kyr`, `300` steps, `outlet_mask = 15`, `bc_mode = 0`) | identical except **`D_hill = 0.0125`** (`0.005` in E/F, `0.025` in I/J) | `spec_parity_with_predecessors` enforces `engine_differing_keys_vs_att108e == ["D_hill"]`, `vs_att108i == ["D_hill"]`, `vs_att108g == ["A_crit", "D_hill"]` across all 90 fields |
| `E0_LOCKED` dylib (`8196430a…`) & source (`1239dfd5…`) | identical, unmodified | sha256 pinned; loaded only inside spawned child during `execute` |
| Baseline `B0` & all 20 prior candidates (`C1..C4`, `D1..D4`, `E1..E4`, `F1..F4`, `G1..G4`) | identical; **not re-run** | all **21** prior rows reproduced bit-exact from pinned `eta` archives before `results/` may exist |

## 2. Frozen diagnostics, Note `N1` exact bounds & complete 21-trial historical reference table

All `ATT-108-E` striping, `ATT-108-G` `4–8`-cell fluting (tight-bbox + strictly-masked `M_BASIN`), `M_HOLD_WEST` / `M_HOLD_EAST` sub-basins, `CP103` steep-slope / ridge-bias, and `ATT-108-I` density-inflation channel diagnostics (`f1_25m`, `buf_cov_50m`, `lift_50m`, `rank_matched_f1_50m/25m`, `rank_matched_exact_n_f1_50m/25m`) are carried forward AST-identically (never used for selection; 25-column benchmark CSV unchanged). **New per-trial numerical hygiene audits** (`diffusion_substeps_audit` vs the `300 × 12 × 80 = 288,000` PCG cap and `solid_pore_closure` matching `space_lem.cpp` L2274–L2283) are logged directly into `cp108k_run_summary.json`.

**Exact `rank_matched_f1_50m` vs `rank_matched_exact_n_f1_50m` bounds (addressing `ATT-108-I` readiness note `N1`):** Primary `rank_matched_f1_50m` evaluates `sim_ch_rm = (A_sim >= A_thr)` over the full ROI (matching `ATT-108-H` audit §4.4 verbatim and tie-order invariant), whereas companion `rank_matched_exact_n_f1_50m` restricts `sim_ch_ex` strictly inside `mask` to the exact top `N_obs` cells ordered by `(A_sim, -row, -col)` descending. Across all **21** historical trials (`1–21`), `|rank_matched_f1_50m − rank_matched_exact_n_f1_50m|` is **`<= 0.0051` on `M_HOLD`** (max `0.005022` on `F1`: `0.3451` vs `0.3401`) and **`<= 0.0090` across all 5 masks** (max `0.008944` on `G2 M_HOLD_WEST`: `0.4900` vs `0.4989`), driven by both discrete `625 m²` area ties at `A_thr` and outside-mask border-EDT cells within `50 m` (`2` cells) of the mask perimeter that can grant recall credit in full-ROI `sim_ch_rm` but not in mask-only `sim_ch_ex`.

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
| 8 | `D3` (sel D) | `154/228` | `0.257 (0.318/0.215)` | `0.174` | `8.6% (2.50×)` | `0.3464 (0.5140 / 0.2386)` | `0.318 (2.32× / 0.295)` | `0.775 (0.537)` | **`3.139`** | `1.000` | `0` |
| 9 | `D4` | `165/228` | `0.249 (0.297/0.215)` | `0.169` | `9.3% (2.32×)` | `0.3004 (0.3771 / 0.2566)` | `0.318 (2.26× / 0.291)` | `2.253 (1.615)` | **`3.617`** | `1.254` | `4` |
| 10 | `E1` | `144/228` | `0.233 (0.285/0.197)` | `0.178` | `8.0% (2.47×)` | `0.2883 (0.3717 / 0.2001)` | `0.421 (2.92× / 0.351)` | `0.026 (0.018)` | `0.132` | `0.453` | `0` |
| 11 | `E2` | `148/228` | `0.257 (0.311/0.219)` | `0.214` | `7.9% (2.77×)` | `0.2889 (0.5052 / 0.1701)` | `0.348 (2.55× / 0.368)` | `0.206 (0.142)` | `0.519` | `0.547` | `0` |
| 12 | **`E3` (sel F)** | `181/228` | `0.382 (0.420/0.351)` | `0.279` | `10.0% (3.52×)` | **`0.3859`** (`0.6449` / `0.2254`) | `0.395 (2.90× / 0.352)` | **`1.590`** (`1.100`) | `1.147` | **`1.104`** | `0` |
| 13 | **`E4`** | `222/228` | `0.376 (0.378/0.373)` | `0.260` | `12.2% (3.05×)` | `0.3698 (0.5233 / 0.2500)` | `0.383 (2.78× / 0.338)` | **`6.301`** (`4.339`) | `1.460` | **`1.449`** | `57` |
| 14 | `F1` | `160/228` | `0.349 (0.463/0.281)` | `0.273` | `8.2% (3.41×)` | `0.3451 (0.5567 / 0.2183)` | `0.419 (2.86× / 0.359)` | `0.032 (0.022)` | `0.151` | `0.460` | `0` |
| 15 | `F2` | `189/228` | `0.375 (0.402/0.351)` | `0.267` | `10.1% (3.47×)` | `0.3682 (0.4825 / 0.2674)` | `0.321 (2.36× / 0.400)` | `0.245 (0.168)` | `0.518` | `0.611` | `0` |
| 16 | `F3` | `263/228` | `0.389 (0.365/0.417)` | `0.295` | `13.9% (3.00×)` | `0.3536 (0.4756 / 0.2832)` | `0.339 (2.50× / 0.393)` | `1.484 (1.011)` | `0.915` | `1.048` | `0` |
| 17 | `F4` (sel H) | `288/228` | `0.444 (0.403/0.496)` | `0.342` | `15.4% (3.22×)` | **`0.4039`** (`0.4302` / `0.3906`) | `0.382 (2.69× / 0.369)` | `4.501 (3.073)` | `1.217` | `1.490` | `82` |
| 18 | `G1` | `141/228` | `0.227 (0.284/0.189)` | `0.153` | `7.8% (2.42×)` | `0.2540 (0.2791 / 0.2361)` | `0.378 (2.75× / 0.327)` | `0.002 (0.002)` | `0.072` | `0.474` | `0` |
| 19 | `G2` | `124/228` | `0.260 (0.339/0.211)` | `0.191` | `6.8% (3.08×)` | `0.2956 (0.4900 / 0.0910)` | `0.367 (2.76× / 0.293)` | `0.024 (0.017)` | `0.159` | `0.400` | `0` |
| 20 | `G3` (sel J) | `147/228` | `0.384 (0.463/0.329)` | `0.271` | `8.0% (4.13×)` | `0.3638 (0.5812 / 0.2234)` | `0.429 (3.13× / 0.366)` | `0.172 (0.131)` | `0.771` | `0.603` | `0` |
| 21 | `G4` | `221/228` | `0.350 (0.348/0.351)` | `0.252` | `12.2% (2.89×)` | `0.3615 (0.5751 / 0.2463)` | `0.384 (2.63× / 0.346)` | `1.785 (1.353)` | `1.051` | `1.397` | `0` |

## 3. Candidates (trials 22–25; `≤ 4` solver calls)

| Index | ID | `K_r` | Primary `ATT-108-F` (`0.005`) | Upper bracket `ATT-108-J` (`0.025`) | Contrast `ATT-108-H` (`A_crit`) | Paired `ATT-108-D` / `B` |
|---|---|---|---|---|---|---|
| 22 | `H1_DHILL_MID_Kr_1e-06` | `1e-6` | 10 (`E1_MFD_Kr_1e-06`) | 18 (`G1_DHILL_Kr_1e-06`) | 14 (`F1_ACRIT_Kr_1e-06`) | 6 (`D1`) / 2 (`C1`) |
| 23 | `H2_DHILL_MID_Kr_3e-06` | `3e-6` | 11 (`E2_MFD_Kr_3e-06`) | 19 (`G2_DHILL_Kr_3e-06`) | 15 (`F2_ACRIT_Kr_3e-06`) | 7 (`D2`) / 3 (`C2`) |
| 24 | `H3_DHILL_MID_Kr_1e-05` | `1e-5` | 12 (`E3_MFD_Kr_1e-05`) | 20 (`G3_DHILL_Kr_1e-05`) | 16 (`F3_ACRIT_Kr_1e-05`) | 8 (`D3`) / 4 (`C3`) |
| 25 | `H4_DHILL_MID_Kr_3e-05` | `3e-5` | 13 (`E4_MFD_Kr_3e-05`) | 21 (`G4_DHILL_Kr_3e-05`) | 17 (`F4_ACRIT_Kr_3e-05`) | 9 (`D4`) / 5 (`C4`) |

## 4. Preregistered primary hypothesis `H_DHILL_MID` (unchanged 3-clause gates) & selection rule

**`H_DHILL_MID` (identical unchanged gates to `ATT-108-I`, ZERO threshold weakening):** Tested on $K_r \in \{10^{-5}, 3\times 10^{-5}\}$ (`H3` vs `E3`/`D3` and `H4` vs `E4`/`D4`). Requires **ALL THREE clauses at BOTH $K_r$ values**:

1. **Clause 1 (`≥ 30%` `4–8`-cell fluting suppression vs `ATT-108-F`):** $P_{\text{off,4–8}}(H_k) \le 0.70 \cdot P_{\text{off,4–8}}(E_k)$
   - Locked limits: `P_off_4_8(H3) <= 9.520860e+09` (`flute_ratio_4_8 <= 1.1132× obs`) and `P_off_4_8(H4) <= 3.772107e+10` (`flute_ratio_4_8 <= 4.4104× obs`), with companion masked-`M_BASIN` fluting reported side-by-side.
2. **Clause 2 (tributary-density overshoot reduction without channel collapse):** $0.75 \le \text{Dd\_ratio}_{\text{basin}}(H_k) < \text{Dd\_ratio}_{\text{basin}}(E_k)$
   - Locked bounds: `0.75 <= Dd_ratio_basin(H3) < 1.103831` at `1e-5` and `0.75 <= Dd_ratio_basin(H4) < 1.448556` at `3e-5`.
3. **Clause 3 (no relapse into D8 grid-axis striping vs `ATT-108-D`):** $E_{\text{grid,iso}}(H_k) \le 0.75 \cdot E_{\text{grid,iso}}(D_k)$
   - Locked limits: `<= 2.354178` at `1e-5` and `<= 2.712959` at `3e-5`.

- **Strict 3-way verdict:** `SUPPORTED` (both `H3`, `H4` comparable and all 3 clauses pass at both `K_r`); `FALSIFIED` (any comparable trial in `{H3, H4}` fails any clause); `NOT_TESTABLE` (otherwise, including any undefined required metric).
- **Explicit claim boundary:** `H_DHILL_MID = SUPPORTED` measures **ONLY** `4–8`-cell fluting suppression and `M_BASIN` `Dd`-overshoot reduction without channel collapse (`>= 0.75`) or D8 striping relapse — **NOT** improved elevation RMSE, precision, rank-matched F1, East-holdout F1, or field validation.
- **Selection:** Minimize `M_CAL` RMSE (tie-break higher `M_CAL` F1) strictly among comparable `H1..H4` trials (AST-identical `select_candidate`). Prior selections (`4 C3`, `8 D3`, `12 E3`, `17 F4`, `20 G3`) stand untouched.

## 5. Outputs (written by `execute` under `results/`; nothing exists yet)

- **Per comparable trial (`H1..H4`, `attempt = ATT-108-L`):**
  - `cp108k_trialNN_<id>_terminal_eta.npz` (float64).
  - `cp108k_trialNN_<id>_terminal.png` (`≤ 3.5 MiB`): measured vs simulated maps with identical extent & `obs`-basin-range colour scale, hillshade, overlays, dedicated 4-column horizontal legend below both maps, full banner, and 8-line monospace footer (CAL/HOLD/BASIN metrics, West/East holdout, holdout density audit, `max_S`/`4nb>Scrit`, `flute_4_8`, `E_grid_iso`, striping geometry, and paired `ATT-108-L − ATT-108-F` deltas).
- **Cumulative 25-trial benchmark trend (`trials 1–25`):** `cp108_elder_creek_benchmark_trend.csv` and **4-panel** `.png` (`≤ 3.5 MiB`).
  - CSV carries forward the exact 25-column schema unchanged, copying rows `1–21` verbatim from frozen `ATT-108-J` CSV (`fb3c920b…`) and appending comparable `ATT-108-L` trials `22–25` (`attempt = ATT-108-L`, `boundary = MEASURED_EDGE_BAND`, `routing = IMFD_P2`, `A_crit_m2 = 0.0`, `D_hill_m2_yr = 0.0125`).
  - **4-panel PNG** cleanly separates all 6 attempts (`ATT-108-B/D/F/H/J/L`), updates the `B0` reference legend wording cleanly to **`B0 ref (dotted)`** covering all 4 panels (addressing `ATT-108-I` note `N5`), marks prior selections (`4 C3`, `8 D3`, `12 E3`, `17 F4`, `20 G3`) with hollow black rings, and marks `ATT-108-L` selection with gold stars.
- **`cp108k_failures.csv`:** always created (header-only when 0 failures).
- **`cp108k_run_summary.json`:** full metrics, sub-basins, `channel_density` (all 5 masks), striping, `fluting_4_8`, `steep_relief`, solver `diag`, `diffusion_substeps_audit` (`total_diff_substeps` vs `288,000` cap), `solid_pore_closure`, paired deltas vs `ATT-108-F` (primary), `ATT-108-J` (upper bracket), `ATT-108-H`, `ATT-108-D`, `ATT-108-B`, and `B0`, `H_DHILL_MID` verdict, and claim limits.

## 6. Guards, caps, 105 upstream pins & honest disclosures

- **Caps:** `≤ 4` solver calls (`SolverBudget`), `0` retries, `3600 s` per-call and total wall cap (enforced via spawned child kill; sole process that ever loads dylib), `50 MiB` storage cap, `3.5 MiB` per-PNG cap.
- **`execute` refuses unless:** `results/` is absent; `--require-review-sha256` matches `V98K_CP108K_INDEPENDENT_READINESS_REVIEW.md` with **exactly one** standalone line `VERDICT: CLEAR_V98K_CP108K_READY_FOR_LIMITED_RUN` and no other `VERDICT:` line (rejecting `VERDICT: HOLD_V98K_CP108K_READINESS` and all predecessor tokens); `--require-manifest-sha256` matches `cp108k_readiness_manifest.json` and all 4 package files; all **105** pinned upstream files (`7` base + `21` ATT-108-A/B + `20` ATT-108-C/D + `19` ATT-108-E/F + `19` ATT-108-G/H + `19` ATT-108-I/J, incl. `30fe6e57…`, `fb3c920b…`, `296ce3a1…`) are unchanged; SPEC/config/code/ABI/C++ parity and bit-exact reproduction of all `21` historical trials pass before `results/` is created.
- **Honest disclosures:** (1) `IC_BC` blends measured `obs` inside the 200 m perimeter collar (`≥ 500 m` outside `M_BASIN`, `0` scoring cells); (2) `IC` carries `400 m` low-pass relief over `M_HOLD`, so all holdout results are stated solely relative to `B0` and same-`K` predecessors; (3) `CP78` `routing_mode = 2` fixed-`dt = 500 yr` (`300` steps) caveat applies with no timestep-convergence claim; (4) `CP103` steep-slope, `288,000`-iteration PCG cap, and solid+pore mass-closure monitoring apply explicitly; (5) `CP107` ALT-2 freeze (`80153de3…`) preserved with zero mechanisms added; present-day morphology consistency only, zero formation-age, uplift-history, causal, or field-validation claims.

## 7. Author readiness verdict

All 14 readiness gates (G1–G14) pass offline with zero dylib loads, zero `__pycache__`, and `results/` absent. The final run is recorded in `cp108k_readiness_manifest.json`. The author verdict is **READY FOR INDEPENDENT REVIEW**; this verdict does not authorize execution.

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/run_v98k_cp108k_dhill_mid.py execute --require-review-sha256 <SHA256_OF_V98K_CP108K_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp108k_readiness_manifest.json>
```
