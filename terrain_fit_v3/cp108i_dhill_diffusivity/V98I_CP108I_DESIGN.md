# V98I CP108 / ATT-108-I: Elder Creek hillslope diffusivity scaling (`D_hill = 0.025 m²/yr`) — frozen preregistration and readiness

**Status:** FROZEN PREREGISTRATION AND READINESS PACKAGE. **No real trials have been run, and the dylib has never been loaded by this package.** The execution of this preregistration is labelled **ATT-108-J**. The coordinator runs `execute` only after an independent readiness review.

**Banner for every output:** SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL, IMFD ROUTING AND D_HILL=0.025 — NOT A HISTORICAL RECONSTRUCTION

Package: `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/`. Source of truth: `FROZEN_V98I_CP108I_SPEC.json` (`frozen_design` must equal the runner's `FROZEN`; `execute` refuses otherwise).

## 1. Scientific problem, comparison of 3 alternatives, base-configuration choice & single change (vs ATT-108-E/F)

The certified **ATT-108-H** outcome audit (`V98G_CP108H_OUTCOME_INDEPENDENT_AUDIT.md`, sha256 `e1fe77ca…`) decisively falsified smooth critical drainage area `A_crit = 5.0e4 m²` (`H_ACRIT = FALSIFIED`):

1. **Failed `4–8`-cell fluting suppression (`Clause 1` failed at both `K_r`):** `P_off_4_8` fell only `−6.7%` at `1e-5` (`F3`: `1.484× obs`) and `−28.6%` at `3e-5` (`F4`: `4.501× obs`, narrowly missing `<= 0.70×` while intensifying `<= 100 m` canyon-flank ribbing from `13.00 → 13.81 m` RMS).
2. **Failed `Dd_ratio` reduction at `3e-5` (`Clause 2` failed):** `F4` *increased* `M_BASIN` `Dd_ratio` (`1.449 → 1.490`, `1,599 → 1,687` cells) because the sharp fluvial turn-on across `A_crit` carved dense parallel valley-flank gullies where Perron's Péclet length remained sub-grid (`L_D = 12.9 m < dx = 25 m` under `D_hill = 0.005 m²/yr`).
3. **Overall trade-off regression of selected `F4` vs prior best `E3`:** Although `F4` won `M_CAL` RMSE (`45.72 vs 46.61 m`) and showed genuine `M_HOLD_EAST` relocation (rank-matched `0.3906 vs 0.2254`), it regressed on `M_HOLD` RMSE (`+2.98 m`: `50.24 vs 47.26 m`), `M_HOLD_WEST` F1 (`0.531 vs 0.667`; rank-matched `0.4302 vs 0.6449`), `M_HOLD` precision (`0.4028 vs 0.4199`) and enrichment lift (`3.22× vs 3.52×`), `Dd_ratio` (`1.490 vs 1.104`), `4–8`-cell fluting (`4.501× vs 1.590× obs`), and renewed `CP103` steep canyon walls (`82 / 110` `M_BASIN` cells `> S_crit = 1.25`, `max_H_final = 25.87 m` vs `0 / 0`, `9.92 m` in `E3`).

### Explicit comparison of three design alternatives following certified `ATT-108-H` (`H_ACRIT = FALSIFIED`)

| Option | Base & parameter / mode change | Mechanism, pros & cons | Decision for ATT-108-I/J |
|---|---|---|---|
| **Option A (SELECTED)** | **Revert `A_crit` to `0.0` (certified best base `ATT-108-F`) and scale `D_hill: 0.005 → 0.025 m²/yr` (`5×`)** under unchanged `routing_mode = 2`, `mfd_p = 2.0`, `IC_BC` | **Clean unconfounded single-factor test (`G_k − E_k`) AND direct head-to-head mechanism contrast vs `A_crit = 5e4` (`G_k − F_k`).** Directly resolves the root physical cause of sub-grid Perron instability by raising $L_D > \Delta x$ across ridges, mid-slopes, AND canyon walls simultaneously, without creating a sharp `A_crit` topographic step or over-steepening `1`-cell canyon walls. | **SELECTED single-factor change** |
| **Option B** | **Stack `D_hill = 0.025` atop falsified `ATT-108-H` (`A_crit = 5.0e4 m²`)** | Confounds two simultaneous parameter changes and builds atop a falsified base (`H_ACRIT = FALSIFIED`, `F4` regressed vs `E3` on `M_HOLD` RMSE, `Dd`, fluting, West F1, and steep canyon walls). Retained only as a possible later factorial follow-up if pure `D_hill` suppresses fluting/`Dd` while `3e-5` still needs upper-ridge protection. | **REJECTED for this step** |
| **Option C** | **Hybrid IMFD** (`routing_mode = 3`, `mfd_p = 2.0`, `mfd_p_chan = 12.0`, `A_trans = 5.0e4 m²`, `D_hill = 0.005`) | Leaves `D_hill = 0.005` (`L_D = 22.4 / 12.9 m < dx`) untouched, cannot resolve the sub-grid Perron fluting instability, and risks re-introducing D8 grid locking above `0.05 km²`. | **REJECTED for this step** (separate future test) |

### Physical & numerical justification of `D_hill = 0.025 m²/yr` (`5×`, zero hand-matching)

1. **Published Coast Range midpoint (zero peeking at `M_CAL`/`M_HOLD`):** `0.025 m²/yr` sits dead-center in the published Northern California / Oregon Coast Range soil-mantled hillslope diffusivity range (`0.005–0.05 m²/yr`; Roering et al. 1999, Perron et al. 2008/2009).
2. **Raises Perron Péclet length $L_D = \sqrt{D_{\text{hill}} / (K_r \sqrt{r})}$ cleanly above $\Delta x = 25\text{ m}$ at BOTH higher erodibilities:**
   - `K_r = 1e-6`: `L_D` `70.71 m (2.83 dx) → 158.11 m (6.32 dx)`.
   - `K_r = 3e-6`: `L_D` `40.82 m (1.63 dx) → 91.29 m (3.65 dx)`.
   - **`K_r = 1e-5`:** `L_D` `22.36 m (0.89 dx`, unstable in `E3`) → **`50.00 m` (`2.00 dx`)**, shifting Perron valley spacing $\lambda_c \sim 4\text{–}6 L_D \approx 200\text{–}300\text{ m}$ (`8–12` cells) cleanly **above** the `4–8`-cell (`100–200 m`) fluting band.
   - **`K_r = 3e-5`:** `L_D` `12.91 m (0.52 dx`, severely unstable in `E4`) → **`28.87 m` (`1.15 dx > dx`)**.
3. **Preserves macro-scale valleys:** Linear diffusion length over `T = 150 kyr` is $\sqrt{2 D_{\text{hill}} T} = 86.60\text{ m} \ll 400\text{ m}$ (`IC` Gaussian smoothing scale), so trunk valleys are preserved rather than obliterated.
4. **Well-conditioned implicit Roering stiffness within `max_cg = 80` (`space_lem.cpp` L1999):** Linear Courant stiffness is $c_{\text{lin}} = D_{\text{hill}} \Delta t / \Delta x^2 = 0.025 \times 500 / 625 = 0.020 \ll 1$; maximum regularized nonlinear Jacobian factor at `alpha_crit = 0.92` is $(1 + \alpha^2)/(1 - \alpha^2)^2 = 78.2606\times$, giving $c_{\max} = 1.5652$ (half of `3.13` at `D_hill = 0.05`).
5. **Acts smoothly everywhere (unlike `A_crit`):** Inside `eval_diffusion_res_and_jac` (**L1744**) and `step_hillslope_diffusion` (**L1856**) with `cliff_diff_enable = 0`, `D_hill` operates uniformly across ridges, mid-slopes, AND steep canyon walls (`roering_flux_and_jac` at **L1704**, called on X/Y faces at **L1791 & L1821**, dispatched at **L2246–L2248**, `SimConfig::D_hill` at **L295**; `SimConfig::A_crit = 0.0` at **L291** disables `Qc_sq` at **L1346**).

### Strict single-factor identity vs ATT-108-E/F (and clean contrast vs ATT-108-G/H)

| Item | Status vs ATT-108-E/F (base) & ATT-108-G/H | How it is enforced |
|---|---|---|
| `obs`, `IC`, `M_BASIN` (27,033), `M_CAL` (18,081), `M_HOLD` (8,952 = `3,199` West + `5,753` East), `OBS_MAIN_CH`, `OBS_DD_CH`, `IC_BC`, `M_BAND_CHANGED` | byte-identical; read by hash from `att108a_npz` (`43ac56e9…`) & `att108c_npz` (`21c5d62d…`), **zero local `.npz`** | recomputed from pinned `obsH` (`955ff7d6…`): `array_equal`, `IC` diff `0.0 m`; `IC_BC == IC` on `M_BASIN` bbox |
| D8 post-run metric extractor, striping metrics, `4–8`-cell fluting metrics, `CP103` steep-slope diagnostics, selection rule | textually identical | **54 AST-verified definitions**: `39` A/C/E/G + `7` C/E/G + `5` E/G + `3` G (`compute_fluting_4_8`, `fluting_sanity_controls`, `steep_slope_and_relief_diag`) |
| All 90 `SimConfig` fields (`routing_mode = 2`, `mfd_p = 2.0`, `A_crit = 0.0`, `space_gs_iters = 6`, `S_crit = 1.25`, `alpha_crit = 0.92`, `diff_2d_iso = 1`, `K_r ∈ {1e-6..3e-5}`, `K_s = K_r`, `uniform_U = 1.5e-4`, `150 kyr`, `300` steps, `outlet_mask = 15`, `bc_mode = 0`, `init_H_override = zeros`) | identical to ATT-108-E/F except **`D_hill: 0.005 → 0.025`** (`A_crit = 0.0` reverted from ATT-108-H) | `spec_parity_with_predecessors` enforces `engine_differing_keys_vs_att108e == ["D_hill"]` and `vs_att108g == ["A_crit", "D_hill"]` across all 90 fields |
| `E0_LOCKED` dylib (`8196430a…`) & source (`1239dfd5…`) | identical, unmodified | sha256 pinned; loaded only inside spawned child during `execute` |
| Baseline `B0` & predecessors `C1..C4`, `D1..D4`, `E1..E4`, `F1..F4` | identical; **not re-run** | all 17 prior rows reproduced bit-exact from pinned `eta` archives before `results/` may exist |

## 2. Frozen density-inflation channel diagnostics & carried-forward diagnostics (NEVER used for selection)

All `ATT-108-E` striping (`E_grid_iso`, `dir_entropy_bits`, `straight_run_frac`, `parallel_lane_frac`), `ATT-108-G` `4–8`-cell fluting (`P_off_4_8`, `flute_ratio_4_8`, tight-bbox & strictly-masked `M_BASIN`), `M_HOLD_WEST` / `M_HOLD_EAST` sub-basins, and `CP103` steep-slope / ridge-bias diagnostics are carried forward AST-identically.

**New frozen density-inflation-aware channel diagnostics (`compute_channel_density_diag`)** are added across all 5 masks (`M_CAL`, `M_HOLD`, `M_BASIN`, `M_HOLD_WEST`, `M_HOLD_EAST`) without altering the 13 frozen benchmark CSV metric columns or selection rule:

1. **`f1_25m` (`precision_25m`, `recall_25m`):** 1-cell (`25 m`) EDT tolerance F1 via unchanged `_f1(sim_main_ch, OBS_MAIN_CH, mask, tol_cells=1)`.
2. **`buf_cov_50m` & `lift_50m`:** `buf_cov_50m = mean((EDT(~sim_main_ch) <= 2.0)[mask])` (`0.0` if `sim_main_ch` is empty), and spatial enrichment lift `lift_50m = recall_50m / buf_cov_50m` (`null` if `buf_cov_50m == 0`).
3. **`rank_matched_f1_50m` (`rank_matched_f1_25m`):** Reproduces `ATT-108-H` outcome audit §4.4 verbatim and is coordinate/tie-order invariant: for `N_obs = |OBS_MAIN_CH & mask|`, let `A_thr = sorted(A_sim[mask])[-N_obs]`, define full-ROI equal-rank channel mask `sim_ch_rm = (A_sim >= A_thr)`, and score via unchanged `_f1(sim_ch_rm, OBS_MAIN_CH, mask, tol_cells)` at `2` cells (`50 m`) and `1` cell (`25 m`), also logging `rank_matched_thr_m2` and `rank_matched_n_sim`. A companion strict exact-`N_obs` cross-check (`rank_matched_exact_n_f1_50m` / `25m`) ranks strictly inside `mask` by `(A_sim, -row, -col)` descending (row-major tie-break `np.lexsort((col, row, -A_sim))[:N_obs]`); both agree identically when no boundary ties occur (e.g., `E3` `M_HOLD 0.3859`, East `0.2254`, West `0.6449`, `F4` West `0.4302`) and within `<= 0.0036` across all 17 historical trials (`F4` `M_HOLD`: `0.4039` audit-§4.4 tie-invariant [`n = 230` at `A_thr = 292,500 m²`] vs `0.4056` strict exact-`228`).
4. **Synthetic controls (gate G5):** `obs` vs `obs` gives `1.0` on all F1 / rank-matched F1 metrics; multiplying `A_sim` uniformly by `3×` inflates `n_sim` (`228 → 400` in `M_HOLD`) and `buf_cov_50m` (`12.4% → 21.5%`) and drops `precision_50m` (`1.00 → 0.635`) and `lift_50m` (`8.04× → 4.66×`) while keeping `rank_matched_f1_50m` and `rank_matched_f1_25m` strictly invariant (`1.000000`); empty `sim_main_ch` cleanly yields `buf_cov_50m = 0.0` and `lift_50m = null`.

### Complete 17-trial historical density-inflation & morphology reference table (recomputed offline from pinned archives)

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

## 3. Candidates (trials 18–21; `≤ 4` solver calls)

| Index | ID | `K_r` | Primary paired `ATT-108-F` (single-factor `D_hill`) | Contrast `ATT-108-H` (`D_hill` vs `A_crit`) | Paired `ATT-108-D` | Paired `ATT-108-B` |
|---|---|---|---|---|---|---|
| 18 | `G1_DHILL_Kr_1e-06` | `1e-6` | 10 (`E1_MFD_Kr_1e-06`) | 14 (`F1_ACRIT_Kr_1e-06`) | 6 (`D1_BC_Kr_1e-06`) | 2 (`C1_Kr_1e-06`) |
| 19 | `G2_DHILL_Kr_3e-06` | `3e-6` | 11 (`E2_MFD_Kr_3e-06`) | 15 (`F2_ACRIT_Kr_3e-06`) | 7 (`D2_BC_Kr_3e-06`) | 3 (`C2_Kr_3e-06`) |
| 20 | `G3_DHILL_Kr_1e-05` | `1e-5` | 12 (`E3_MFD_Kr_1e-05`) | 16 (`F3_ACRIT_Kr_1e-05`) | 8 (`D3_BC_Kr_1e-05`) | 4 (`C3_Kr_1e-05`) |
| 21 | `G4_DHILL_Kr_3e-05` | `3e-5` | 13 (`E4_MFD_Kr_3e-05`) | 17 (`F4_ACRIT_Kr_3e-05`) | 9 (`D4_BC_Kr_3e-05`) | 5 (`C4_Kr_3e-05`) |

## 4. Preregistered primary falsifiable hypothesis `H_DHILL` and selection rule

**`H_DHILL` (fixed before any run):** Tested on $K_r \in \{10^{-5}, 3\times 10^{-5}\}$ (`G3` vs `E3` and `G4` vs `E4`, with striping non-relapse vs `D3`, `D4`). Requires **ALL THREE clauses at BOTH $K_r$ values**:

1. **Clause 1 (`≥ 30%` `4–8`-cell fluting suppression vs `ATT-108-F`):** $P_{\text{off,4–8}}(G_k) \le 0.70 \cdot P_{\text{off,4–8}}(E_k)$
   - Locked limits: `P_off_4_8(G3) <= 9.520860e+09` (`flute_ratio_4_8 <= 1.1132× obs`) and `P_off_4_8(G4) <= 3.772107e+10` (`flute_ratio_4_8 <= 4.4104× obs`).
2. **Clause 2 (tributary-density overshoot reduction without channel collapse):** $0.75 \le \text{Dd\_ratio}_{\text{basin}}(G_k) < \text{Dd\_ratio}_{\text{basin}}(E_k)$
   - Locked bounds: `0.75 <= Dd_ratio_basin(G3) < 1.103831` at `1e-5` and `0.75 <= Dd_ratio_basin(G4) < 1.448556` at `3e-5` (guards explicitly against severe under-branching `< 0.75` per `ATT-108-G` readiness note `N1`).
3. **Clause 3 (no relapse into D8 grid-axis striping vs `ATT-108-D`):** $E_{\text{grid,iso}}(G_k) \le 0.75 \cdot E_{\text{grid,iso}}(D_k)$
   - Locked limits: `<= 2.354178` at `1e-5` and `<= 2.712959` at `3e-5`.

- **Strict 3-way verdict:** `SUPPORTED` (both `G3`, `G4` comparable and all 3 clauses pass at both `K_r`); `FALSIFIED` (any comparable trial in `{G3, G4}` fails any clause); `NOT_TESTABLE` (otherwise, including any undefined required metric such as `E_grid_iso = None`).
- **Explicit claim boundary:** `H_DHILL = SUPPORTED` measures **ONLY** `4–8`-cell fluting suppression and `M_BASIN` `Dd`-overshoot reduction without channel collapse (`>= 0.75`) or D8 striping relapse — **NOT** improved elevation RMSE, precision, rank-matched F1, or field validation.
- **Selection:** Minimize `M_CAL` RMSE (tie-break higher `M_CAL` F1) strictly among comparable `G1..G4` trials (AST-identical `select_candidate`). Prior selections (trial `4` `C3`, trial `8` `D3`, trial `12` `E3`, trial `17` `F4`) stand untouched.

## 5. Outputs (written by `execute` under `results/`; nothing exists yet)

- **Per comparable trial (`G1..G4`, `attempt = ATT-108-J`):**
  - `cp108i_trialNN_<id>_terminal_eta.npz` (float64).
  - `cp108i_trialNN_<id>_terminal.png` (`≤ 3.5 MiB`): measured vs simulated panels with identical extent & colour scale (`obs` basin range), hillshade, basin/holdout/band/outlet/channel overlays, dedicated 4-column horizontal legend strip below both maps (zero map overlap), full banner, `ATT-108-J` title, and 8-line monospace footer with CAL/HOLD/BASIN metrics, West/East holdout F1 & RMSE, **HOLD density audit (`P50`, `R50`, `F1_25m`, `rmF1_50m`, `bufCov`, `lift`)**, `max_S` & `4nb>Scrit %`, `flute_4_8`, `E_grid_iso`, striping geometry, and paired deltas vs same-`K` `ATT-108-F` (`G_k − E_k`).
- **Cumulative 21-trial benchmark trend (`trials 1–21`):** `cp108_elder_creek_benchmark_trend.csv` and **4-panel** `.png` (`≤ 3.5 MiB`).
  - CSV seeded verbatim from frozen `ATT-108-H` CSV (`f5ead2a5…`, rows `1–17`), inserting `D_hill_m2_yr` right after `A_crit_m2` (`""` for row 1 `B0`, `"0.005"` for rows `2–17`, `"0.025"` for appended rows `18–21` with `attempt = ATT-108-J`, `boundary = MEASURED_EDGE_BAND`, `routing = IMFD_P2`, `A_crit_m2 = 0.0`). All 13 frozen benchmark metric columns remain untouched.
  - **4-panel PNG** separating all 5 attempts (`ATT-108-B` 1–5, `ATT-108-D` 6–9, `ATT-108-F` 10–13, `ATT-108-H` 14–17, `ATT-108-J` 18–21): (1) Elevation RMSE, (2) Main-Channel F1 (`50 m`), (3) **Holdout Precision (`50 m`) & Equal-Count Rank-Matched F1 (`50 m`)** across all 21 trials (recomputed from pinned `_eta.npz` for trials `1–17` and from `ATT-108-J` for `18–21`), (4) Drainage Density Ratio `Dd_sim / Dd_obs`; shared legend cleanly above Panel 1, hollow black rings at prior selections (`4`, `8`, `12`, `17`), gold stars at `ATT-108-J` selection.
- **`cp108i_failures.csv`:** always created (header-only when 0 failures).
- **`cp108i_run_summary.json`:** full metrics, sub-basins, `channel_density` (all 5 masks), striping, `fluting_4_8`, `steep_relief`, solver `diag` (`total_diff_substeps`, `max_H_final`, mass residuals), paired deltas vs `ATT-108-F` (primary), `ATT-108-H` (direct mechanism contrast), `ATT-108-D`, `ATT-108-B`, and `B0`, `H_DHILL` verdict, and claim limits.

## 6. Guards, caps, 86 upstream pins & honest disclosures

- **Caps:** `≤ 4` solver calls (`SolverBudget`), `0` retries, `3600 s` per-call and total wall cap (enforced by killing spawned child, the sole process that ever loads the dylib), `50 MiB` storage cap, `3.5 MiB` per-PNG cap.
- **`execute` refuses unless:** `results/` is absent; `--require-review-sha256` matches `V98I_CP108I_INDEPENDENT_READINESS_REVIEW.md` with **exactly one** standalone line `VERDICT: CLEAR_V98I_CP108I_READY_FOR_LIMITED_RUN` and no other `VERDICT:` line; `--require-manifest-sha256` matches `cp108i_readiness_manifest.json` and all 4 package files; all **86** pinned files (`7` base + `21` ATT-108-A/B + `20` ATT-108-C/D + `19` ATT-108-E/F + `19` ATT-108-G/H, incl. `bd2be86b…` & `e1fe77ca…`) are unchanged; SPEC/config/code/ABI/C++ `D_hill` parity and exact reproduction of all `17` historical trials pass before `results/` is created.
- **Honest disclosures:**
  1. **`IC_BC` perimeter `obs` band:** `IC_BC` blends measured `obs` inside the 8-cell (`200 m`) perimeter collar (`≥ 500 m` outside `M_BASIN`, `0` scoring cells; inherited unchanged from `ATT-108-C/D/E/F/G/H`).
  2. **`IC` low-pass relief over `M_HOLD`:** `IC` carries `400 m` low-pass measured relief over `M_HOLD`; all `M_HOLD`, `M_HOLD_WEST`, and `M_HOLD_EAST` results are stated solely relative to `B0`, `ATT-108-F`, `ATT-108-H`, `ATT-108-D`, and `ATT-108-B`.
  3. **`CP78` fixed-`dt = 500 yr` caveat:** Per `CP78 / ATT-078-A` (`990887bb…`), `E0_LOCKED` `routing_mode = 2` has documented dynamic-DAG and operator-splitting `dt`-sensitivity. `ATT-108-J` results hold strictly at fixed `dt = 500 yr` (`300` steps over `150 kyr`), with no timestep-convergence claim.
  4. **`CP103` steep-slope & `max_cg = 80` diffusion-stiffness monitoring:** `max_slope_final`, `M_BASIN` exceedance of `S_crit = 1.25`, ridge-vs-channel bias, `diag.total_diff_substeps`, `diag.max_H_final`, and step/cumulative mass residuals are monitored explicitly.
  5. **Claim limits:** Present-day morphology consistency only; `H_DHILL` tests fluting and `Dd`-overshoot suppression without channel collapse (`>= 0.75`) or D8 striping relapse ONLY; `uniform_U = 1.5e-4 m/yr` is nominal forcing; `CP107` ALT-2 freeze (`80153de3…`) preserved with zero mechanisms added; zero formation-age, uplift-history, causal, or field-validation claims.

## 7. Author readiness verdict

All 14 readiness gates (G1–G14) pass offline with zero dylib loads, zero `__pycache__`, and `results/` absent. The final run is recorded in `cp108i_readiness_manifest.json`. The author verdict is **READY FOR INDEPENDENT REVIEW**; this verdict does not authorize execution.

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/run_v98i_cp108i_dhill_diffusivity.py execute --require-review-sha256 <SHA256_OF_V98I_CP108I_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp108i_readiness_manifest.json>
```
