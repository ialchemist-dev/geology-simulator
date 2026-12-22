# V98G CP108 / ATT-108-G: Elder Creek smooth critical-drainage-area channel initiation (`A_crit = 5.0e4 m²`) — frozen preregistration and readiness

**Status:** FROZEN PREREGISTRATION AND READINESS PACKAGE. **No real trials have been run, and the dylib has never been loaded by this package.** The execution of this preregistration is labelled **ATT-108-H**. The coordinator runs `execute` only after an independent readiness review.

**Banner for every output:** SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL, IMFD ROUTING AND SMOOTH A_CRIT — NOT A HISTORICAL RECONSTRUCTION

Package: `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/`. Source of truth: `FROZEN_V98G_CP108G_SPEC.json` (`frozen_design` must equal the runner's `FROZEN`; `execute` refuses otherwise).

## 1. Scientific problem, comparison of 3 alternatives, and the single change (vs ATT-108-E/F)

The certified **ATT-108-F** outcome audit (§3–§4, sha256 `cb66e94f…`) confirmed that switching to uniform Holmgren IMFD (`routing_mode = 2`, `mfd_p = 2.0`) decisively suppressed `2–4`-cell D8 lattice striping (`H_MFD = SUPPORTED`: `E_grid_iso` fell `3.139 → 1.147` in `E3` and `3.617 → 1.460` in `E4`) and improved `K_r = 1e-5` benchmark RMSE (`48.74 → 46.61 m` `M_CAL`, `49.03 → 47.26 m` `M_HOLD`) and West-holdout F1 (`0.273 → 0.667`). However, the certified audit documented four persistent physical limitations:

1. **Excessive tributary density (`Dd_ratio` overshoot):** `1.090 / 1.133 / 1.104` (`M_CAL / M_HOLD / M_BASIN`) in `E3` (`1,221` channel cells vs `1,156` `obs`) and severe overshoot `1.428 / 1.494 / 1.449` in `E4` (`1,599` cells).
2. **`4–8`-cell slope-normal periodic fluting (`100–200 m` wavelength):** With `A_crit = 0.0` and `D_hill = 0.005 m²/yr`, Perron's diffusive-to-fluvial Péclet length $L_D = \sqrt{D_{\text{hill}} / (K_r \sqrt{r})}$ drops below the `25 m` grid spacing (`L_D = 22.4 m < dx` at `1e-5` and `12.9 m < dx` at `3e-5`), triggering short-wavelength stream-power branching instability on steep hillslopes. Disjoint `4–8`-cell off-grid spectral power (`P_off_4_8`) surged to **`1.59× obs`** in `E3` (`1.360 × 10¹⁰`, `2.05× D3`) and **`6.30× obs`** in `E4` (`5.389 × 10¹⁰`, `2.80× D4`).
3. **Asymmetric holdout F1 (`East` decline):** While West holdout F1 surged `0.2726 → 0.6668`, East holdout F1 declined `0.2461 → 0.1885` (`D3 → E3`, `119/142` obs main-channel cells unmatched).
4. **Severe `3e-5` ridge stripping:** In `E4`, unchannelized hillslopes (`A_obs < 0.05 km²`) and upper-20% ridges experience `−74.3 m` and `−70.9 m` mean bias (`M_BASIN` bias `−71.8 m`) because full fluvial stream power acts on every `25 m` ridge cell.

### Comparison of three physically distinct single-factor responses

| Option | Single parameter / mode change | Mechanism & expected effect | Decision for ATT-108-G/H |
|---|---|---|---|
| **Option A** | **Hybrid IMFD** (`routing_mode = 3`, `mfd_p = 2.0`, `mfd_p_chan = 12.0`, `A_trans = 5.0e4 m²`) | Sharpens flow concentration above `0.05 km²` while leaving `A_crit = 0.0` everywhere. Full fluvial stream power still acts on every `25 m` hillslope cell where $L_D < \Delta x$, leaving hillslope fluting and `3e-5` ridge stripping unaddressed; tightening $p \to 12$ below the `0.10 km²` `Dd` threshold risks re-introducing grid-axis locking and higher `Dd`. | **REJECTED for this step** (retained as a separate future test) |
| **Option B** | **Raise hillslope diffusivity** (`D_hill`: `0.005 → 0.05 m²/yr`, `10×`) | Raises $L_D$ by $\sqrt{10}\times$, but smears both valleys and ridges indiscriminately on an already `400 m` low-pass `IC`, increases nonlinear Newton/PCG diffusion stiffness ~`10×` near `max_cg = 80` (`space_lem.cpp` L1999), and cannot separate unchannelized hillslopes from trunk valleys. | **REJECTED for this step** (retained as a separate future test) |
| **Option C (SELECTED)** | **Smooth critical drainage area `A_crit: 0.0 → 50000.0 m²`** (`0.05 km² = 80` cells) under unchanged `routing_mode = 2`, `mfd_p = 2.0` | Smoothly suppresses unchannelized hillslope fluvial incision ($w_c \le 0.015$ for $\le 10$ cells) while preserving `80–100%` of stream power in channels ($A \ge 0.10\text{–}0.25$ km²). Directly targets the root cause of hillslope fluting, `Dd` overshoot, and `3e-5` ridge stripping with zero routing-exponent distortion and zero stiffness increase. | **SELECTED single-factor change** |

### Exact C++ implementation & zero-leakage parameter basis (`space_lem.cpp` `1239dfd5…`)

ATT-108-G changes **exactly one `SimConfig` field** relative to ATT-108-E/F inside unmodified `E0_LOCKED` (`libspace_lem_1239dfd52731.dylib`, sha256 `8196430a…`):

- **`A_crit: 0.0 → 50000.0`** (`SimConfig::A_crit`, `space_lem.cpp` **L291**).
- Inside `step_fluvial_imfd_space` (**L1328**, dispatched at **L2234–L2235**; `is_hybrid = (cfg.routing_mode == 3)` is `false` at **L1373**; `mfd_p = 2.0` hits the exact `ratio * ratio` fast path at **L1435**):
  - **L1346:** `const double Qc_sq = (cfg.A_crit > 0.0) ? (r_runoff * cfg.A_crit) * (r_runoff * cfg.A_crit) : 0.0;`
  - **L1485:** `const double wc = (Qc_sq > 0.0) ? ((Qc * Qc) / (Qc * Qc + Qc_sq)) : 1.0;`
  - **L1486:** `ws.Qm[idx] = (m_is_half ? std::sqrt(Qc) : std::pow(Qc, m_exp)) * wc;`
  - With frozen `runoff_r = 1.0` and `m_exp = 0.5`, this is exact smooth channel-head weighting:
    $$w_c(A) = \frac{A^2}{A^2 + A_{\text{crit}}^2}, \qquad Q_m(A) = \sqrt{r A}\,w_c(A),$$
    which enters bedrock erosion, alluvium entrainment, and implicit fluvial coupling (`Er`, `Es`, `A_imp`) at **L1525–L1528**, **L1554–L1578**, and **L1605–L1614**.
- **A priori, zero-leakage value (`50,000.0 m²`):** Taken directly *a priori* from `space_lem.cpp`'s own pre-existing canonical hillslope-to-channel transition scale (`A_trans = 5.0e4 m²`, **L368 & L1375**), physically grounded in Montgomery & Dietrich (1988, 1992) smooth channel-head initiation, with **zero peeking** at `M_HOLD` or `M_CAL`.

| Drainage area $A$ (cells at `25 m`) | Role on Elder Creek | $w_c(A)$ at $A_{\text{crit}} = 5.0\times 10^4$ m² | Fluvial stream power retained |
|---|---|---:|---:|
| `625 m²` (`1` cell) | Ridge / upper hillslope | `0.000156` (`1/6401`) | `0.02%` |
| `6,250 m²` (`10` cells) | Mid-hillslope unchannelized hollow | `0.015385` (`1/65`) | `1.54%` |
| `50,000 m²` (`80` cells, `0.05 km²`) | Channel-head transition ($A = A_{\text{crit}}$) | `0.500000` (`1/2`) | `50.0%` |
| `100,000 m²` (`160` cells, `0.10 km²`) | `Dd` scoring threshold | `0.800000` (`4/5`) | `80.0%` |
| `250,000 m²` (`400` cells, `0.25 km²`) | Main-channel F1 threshold | `0.961538` (`25/26`) | `96.2%` |
| `16.90 km²` (`27,033` cells) | Elder Creek main trunk | `0.999991` | `> 99.99%` |

- **Explicit `CP103` safeguard:** Prior `CP103` experiments showed that `A_crit > 0` steepened synthetic straight fault scarps by suppressing upper-slope fluvial beveling. ATT-108-G/H therefore explicitly monitors `max_slope_final` (from solver `diag` and matching grid face-difference check), the fraction of `M_BASIN` cells exceeding `S_crit = 1.25` (both per-cell max 4-neighbor face slope and central-difference magnitude), and ridge-vs-channel bias as diagnostic outputs.

### Strict single-factor identity vs ATT-108-E/F (and ATT-108-A/B, ATT-108-C/D)

| Item | Status vs ATT-108-E/F | How it is enforced |
|---|---|---|
| `obs`, `IC`, `M_BASIN` (27,033), `M_CAL` (18,081), `M_HOLD` (8,952), `OBS_MAIN_CH`, `OBS_DD_CH` | byte-identical; read by hash from `att108a_npz` (`43ac56e9…`), **never copied** | recomputed from pinned `obsH` (`955ff7d6…`): `array_equal`, `IC` diff `0.0 m` |
| `IC_BC` (`MEASURED_EDGE_BAND`) & `M_BAND_CHANGED` | byte-identical; read by hash from `att108c_npz` (`21c5d62d…`), **no local `.npz`** | recomputed from `make_ic_bc(obs, IC)`: exact `array_equal`; `IC_BC == IC` on `M_BASIN` bbox |
| D8 post-run metric extractor (RMSE, bias, F1, Dd), striping metrics (`E_grid_iso`, `dir_entropy_bits`, `straight_run_frac`, `parallel_lane_frac`), selection rule | textually identical | **51 AST-verified definitions**: 39 identical to A/C/E, 7 C-extra identical to C/E, 5 E-striping identical to E |
| `K_r` grid `{1e-6, 3e-6, 1e-5, 3e-5}`, `K_s = K_r`, `routing_mode = 2`, `mfd_p = 2.0`, `space_gs_iters = 6`, `uniform_U = 1.5e-4`, `150 kyr`, `300` steps (`dt = 500 yr`), `D_hill = 0.005`, `S_crit = 1.25`, `alpha_crit = 0.92`, `diff_2d_iso = 1`, `outlet_mask = 15`, `bc_mode = 0`, `init_H_override = zeros` | identical except **`A_crit: 0.0 → 50000.0`** | `spec_parity_with_predecessors` enforces `engine_differing_keys_vs_att108e == ["A_crit"]` across all 90 `SimConfig` fields |
| `E0_LOCKED` dylib (`8196430a…`) & source (`1239dfd5…`) | identical, unmodified | sha256 pinned; loaded only inside spawned child during `execute` |
| Baseline `B0` & predecessors `C1..C4`, `D1..D4`, `E1..E4` | identical; **not re-run** | all 13 prior rows reproduced bit-exact from pinned `eta` archives before `results/` may exist |

## 2. Frozen `4–8`-cell fluting metric, unchanged striping metrics & diagnostics (NEVER used for selection)

1. **Unchanged `2–4`-cell striping metrics (AST-identical to ATT-108-E):** `E_grid_iso` (`0.25 <= fr <= 0.50`, `±5.0°` around `{0°, 45°, 90°, 135°}` on tight `M_BASIN` bbox `[27..241, 44..292]`), `dir_entropy_bits`, `straight_run_frac`, `parallel_lane_frac`.
2. **New frozen `4–8`-cell fluting metric (`fluting_4_8`):**
   - Exact same tight `M_BASIN` bbox `[27..241, 44..292]` (`215 × 249` cells; `IC_BC == IC` identically on the entire box), mean-subtracted `diff = z − IC`, separable 2D Hann window `outer(hanning(h), hanning(w))`, power spectrum $P = |\text{fft2}(\text{win\_diff})|^2$.
   - **Disjoint `4–8`-cell band:** `0.125 <= fr < 0.25` cycles/cell (`7,892` FFT bins; `0` bins shared with the `2–4`-cell band `0.25 <= fr <= 0.50`).
   - **Off-grid bins:** Exact complement of the `±5.0°` grid-aligned mask: `d45 = |((ang + 22.5) % 45.0) − 22.5| > 5.0°` (`6,144` off-grid bins, `1,748` grid-aligned bins; `off_bin_frac = 6144 / 7892 = 0.778510`).
   - **Primary quantities:** `P_off_4_8 = sum(P[off_grid_4_8])` and `flute_ratio_4_8 = P_off_4_8(z − IC) / P_off_4_8(obs − IC)` (reproducing ATT-108-F audit §4.2 verbatim: `E3 = 1.5903× obs`, `E4 = 6.3005× obs`).
   - **Descriptive strictly-masked `M_BASIN` sensitivity cross-check:** `P_off_4_8_masked_basin` and `flute_ratio_4_8_masked_basin` zeroing all non-`M_BASIN` cells inside the bbox after `M_BASIN`-mean subtraction before the same 2D Hann FFT (`E3 = 1.0999× obs` = `2.05× D3`, `E4 = 4.3388× obs` = `2.69× D4`).
   - **Synthetic controls (gate G5):** A 6-cell `22.5°` wave gives `off_energy_frac_4_8 = 0.9999999` and exact `4.000×` power scaling at `2×` amplitude; a 6-cell `0°` wave gives `2.43 × 10⁻⁷`; a 3-cell `22.5°` wave leaks only `1.85 × 10⁻⁹` into the `4–8` band.
3. **Holdout sub-basin breakdown (`M_HOLD_WEST` / `M_HOLD_EAST`):** Partition `M_HOLD` into its two disjoint D8 tributary sub-basins — `M_HOLD_WEST` (`root (176, 154)`, `3,199` cells, `86` obs main-ch cells) and `M_HOLD_EAST` (`root (168, 183)`, `5,753` cells, `142` obs main-ch cells) — scored with identical `compute_metrics` (`RMSE`, `bias`, `F1`, `Dd_ratio`), reproducing ATT-108-F audit §4.1 verbatim (`D3 → E3`: West F1 `0.2726 → 0.6668`, East F1 `0.2461 → 0.1885`).
4. **Steep-slope & ridge-vs-channel diagnostics (`CP103` safeguard):**
   - `max_slope_final_grid`: max of `|z[j,i+1] − z[j,i]| / dx` and `|z[j+1,i] − z[j,i]| / dy` across the full grid (reproducing `space_lem.cpp` L2286–L2303 `diag.max_slope_final` to `< 1e-12` on `E1..E4`).
   - `S_max4` (`basin_frac_slope_4nb_gt_Scrit`): per-cell max cardinal face slope over in-bounds 4-neighbors; count & fraction of `M_BASIN` cells exceeding `S_crit = 1.25`.
   - `S_cgrad` (`basin_frac_slope_cgrad_gt_Scrit`): per-cell central-difference gradient magnitude `hypot(dz/dx, dz/dy)` via `np.gradient(z, 25.0)`; count & fraction of `M_BASIN` cells exceeding `1.25`.
   - Ridge vs channel bias in `M_BASIN`: mean `(z − obs)` on `A_obs < 5.0e4 m²` (`25,471` cells), upper-20% observed elevation ridges (`5,407` cells), and `OBS_MAIN_CH` (`759` cells).

### Frozen offline reference values (recomputed from pinned archives)

| Surface | `P_off_4_8` | `flute_ratio_4_8` (`masked`) | `E_grid_iso` | `Dd_ratio` basin | `max_S` | `M_BASIN > 1.25` (`4nb` / `cgrad`) | Ridge top-20% / Main-ch bias (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `obs` | `8.553e+09` | `1.000` (`1.000`) | `0.917` | `1.000` | `1.552` | `0.000%` / `0.000%` | `+0.00 / +0.00` |
| `B0` | `0.000e+00` | `0.000` (`0.000`) | n/a | `0.698` | `0.284` | `0.000%` / `0.000%` | `−44.50 / +86.79` |
| `C3` (`1e-5`, sel B) | `6.573e+09` | `0.769` (`0.532`) | `3.144` | `1.002` | `1.146` | `0.000%` / `0.000%` | `−34.47 / +75.16` |
| `C4` (`3e-5`) | `1.736e+10` | `2.029` (`1.430`) | `3.698` | `1.261` | `1.691` | `0.015%` / `0.222%` | `−76.05 / −5.96` |
| `D1` (`1e-6`, D8/BC) | `1.578e+08` | `0.018` (`0.013`) | `1.663` | `0.693` | `1.113` | `0.000%` / `0.000%` | `−23.37 / +106.91` |
| `D2` (`3e-6`, D8/BC) | `1.086e+09` | `0.127` (`0.087`) | `2.050` | `0.693` | `1.021` | `0.000%` / `0.000%` | `−25.64 / +101.03` |
| `D3` (`1e-5`, sel D) | `6.632e+09` | `0.775` (`0.537`) | **`3.139`** | `1.000` | `1.128` | `0.000%` / `0.000%` | `−34.47 / +73.76` |
| `D4` (`3e-5`, D8/BC) | `1.927e+10` | `2.253` (`1.615`) | **`3.617`** | `1.254` | `1.510` | `0.015%` / `0.296%` | `−76.28 / −21.22` |
| `E1` (`1e-6`, IMFD) | `2.189e+08` | `0.026` (`0.018`) | `0.132` | `0.453` | `1.093` | `0.000%` / `0.000%` | `−23.27 / +106.52` |
| `E2` (`3e-6`, IMFD) | `1.765e+09` | `0.206` (`0.143`) | `0.519` | `0.547` | `0.980` | `0.000%` / `0.000%` | `−25.34 / +99.23` |
| **`E3` (`1e-5`, sel F)** | **`1.360e+10`** | **`1.590`** (`1.100`) | `1.147` | **`1.104`** | `1.195` | `0.000%` / `0.000%` | `−33.07 / +67.38` |
| **`E4` (`3e-5`, IMFD)** | **`5.389e+10`** | **`6.301`** (`4.339`) | `1.460` | **`1.449`** | `1.516` | `0.211%` / `0.344%` | `−70.94 / −27.35` |

| Holdout sub-basin ref | `B0` | `D3` (`1e-5`) | `E3` (`1e-5`) | `D4` (`3e-5`) | `E4` (`3e-5`) |
|---|---:|---:|---:|---:|---:|
| **`M_HOLD_WEST` (`3,199` cells):** RMSE (m) / F1 / Dd | `49.93 / 0.2372 / 0.464` | `44.18 / 0.2726 / 1.037` | `39.39 / 0.6668 / 1.122` | `81.89 / 0.2726 / 1.003` | `72.26 / 0.5739 / 1.383` |
| **`M_HOLD_EAST` (`5,753` cells):** RMSE (m) / F1 / Dd | `56.08 / 0.2539 / 0.466` | `51.53 / 0.2461 / 0.830` | `51.11 / 0.1885 / 1.140` | `100.23 / 0.2348 / 1.066` | `94.02 / 0.2074 / 1.557` |

## 3. Candidates (trials 14–17; `≤ 4` solver calls)

| Index | ID | `K_r` | Paired ATT-108-F (primary single-factor) | Paired ATT-108-D | Paired ATT-108-B |
|---|---|---|---|---|---|
| 14 | `F1_ACRIT_Kr_1e-06` | `1e-6` | 10 (`E1_MFD_Kr_1e-06`) | 6 (`D1_BC_Kr_1e-06`) | 2 (`C1_Kr_1e-06`) |
| 15 | `F2_ACRIT_Kr_3e-06` | `3e-6` | 11 (`E2_MFD_Kr_3e-06`) | 7 (`D2_BC_Kr_3e-06`) | 3 (`C2_Kr_3e-06`) |
| 16 | `F3_ACRIT_Kr_1e-05` | `1e-5` | 12 (`E3_MFD_Kr_1e-05`) | 8 (`D3_BC_Kr_1e-05`) | 4 (`C3_Kr_1e-05`) |
| 17 | `F4_ACRIT_Kr_3e-05` | `3e-5` | 13 (`E4_MFD_Kr_3e-05`) | 9 (`D4_BC_Kr_3e-05`) | 5 (`C4_Kr_3e-05`) |

## 4. Preregistered primary falsifiable hypothesis `H_ACRIT` and selection rule

**`H_ACRIT` (fixed before any run):** Tested on $K_r \in \{10^{-5}, 3\times 10^{-5}\}$ (`F3` vs `E3` and `F4` vs `E4`). Requires **ALL THREE clauses at BOTH $K_r$ values**:

1. **Clause 1 (`≥ 30%` `4–8`-cell fluting reduction vs ATT-108-F):** $P_{\text{off,4–8}}(F_k) \le 0.70 \cdot P_{\text{off,4–8}}(E_k)$
   - Locked limits: `P_off_4_8(F3) <= 9.520860e+09` (`flute_ratio_4_8 <= 1.1132× obs`) and `P_off_4_8(F4) <= 3.772107e+10` (`flute_ratio_4_8 <= 4.4104× obs`).
2. **Clause 2 (strict `M_BASIN` `Dd_ratio` overshoot reduction vs ATT-108-F):** $\text{Dd\_ratio}_{\text{basin}}(F_k) < \text{Dd\_ratio}_{\text{basin}}(E_k)$
   - Locked limits: `< 1.103831` at `1e-5` and `< 1.448556` at `3e-5`.
3. **Clause 3 (no relapse into D8 grid-axis striping vs ATT-108-D):** $E_{\text{grid,iso}}(F_k) \le 0.75 \cdot E_{\text{grid,iso}}(D_k)$
   - Locked limits: `<= 2.354178` at `1e-5` and `<= 2.712959` at `3e-5`.

- **Strict 3-way verdict:** `SUPPORTED` (both `F3`, `F4` comparable and all 3 clauses pass at both `K_r`); `FALSIFIED` (any comparable trial in `{F3, F4}` fails any clause); `NOT_TESTABLE` (otherwise, including any undefined metric such as `E_grid_iso = None`).
- **Explicit claim boundary:** `H_ACRIT = SUPPORTED` measures **ONLY** `4–8`-cell fluting reduction and `M_BASIN` `Dd`-overshoot reduction without D8 striping relapse — **NOT** improved elevation RMSE, East-holdout F1, or field validation.
- **Selection:** Minimize `M_CAL` RMSE (tie-break higher `M_CAL` F1) strictly among comparable `F1..F4` trials. `M_HOLD`, sub-basins, fluting, striping, and steep-slope diagnostics never enter selection. Prior selections (trial `4` `C3`, trial `8` `D3`, trial `12` `E3`) stand untouched.

## 5. Outputs (written by `execute` under `results/`; nothing exists yet)

- **Per comparable trial (`F1..F4`, `attempt = ATT-108-H`):**
  - `cp108g_trialNN_<id>_terminal_eta.npz` (float64).
  - `cp108g_trialNN_<id>_terminal.png` (`≤ 3.5 MiB`): measured vs simulated panels with identical extent and colour scale (`obs` basin range), hillshade, basin/holdout outlines, band inner edge, outlet marker, main-channel overlays, dedicated horizontal legend strip below both maps (zero map overlap), full banner, `ATT-108-H` title, and 7-line footer with CAL/HOLD/BASIN metrics, West/East holdout F1 & RMSE, steep-slope `max_S` & `> S_crit` %, `flute_ratio_4_8`, `E_grid_iso`, D8 striping geometry, and paired deltas vs same-`K` ATT-108-F.
- **Cumulative benchmark trend (`trials 1–17`):** `cp108_elder_creek_benchmark_trend.csv` and `.png` (`≤ 3.5 MiB`).
  - CSV seeded verbatim from frozen ATT-108-F CSV (`f520b34c…`, rows `1–13`), inserting `A_crit_m2` immediately after `routing` (`""` for row 1 `B0`, `"0.0"` for rows `2–13`, `"50000.0"` for appended rows `14–17` with `attempt = ATT-108-H`, `boundary = MEASURED_EDGE_BAND`, `routing = IMFD_P2`).
  - PNG separates all 4 attempts (`ATT-108-B` 1–5, `ATT-108-D` 6–9, `ATT-108-F` 10–13, `ATT-108-H` 14–17) by color, marker, line style, and shading; shared legend cleanly above Panel 1; hollow black rings at prior recorded selections (`4`, `8`, `12`); gold stars at `ATT-108-H` selection.
- **`cp108g_failures.csv`:** always created (header-only when 0 failures).
- **`cp108g_run_summary.json`:** full metrics, sub-basins, striping, `fluting_4_8`, `steep_relief`, timings, paired deltas vs ATT-108-F (primary), ATT-108-D, ATT-108-B, and `B0`, `H_ACRIT` verdict, and claim limits.

## 6. Guards, caps, 67 upstream pins & honest disclosures

- **Caps:** `≤ 4` solver calls (`SolverBudget`), `0` retries, `3600 s` per-call and total wall cap (enforced by killing spawned child, the sole process that ever loads the dylib), `50 MiB` storage cap, `3.5 MiB` per-PNG cap.
- **`execute` refuses unless:** `results/` is absent; `--require-review-sha256` matches `V98G_CP108G_INDEPENDENT_READINESS_REVIEW.md` with **exactly one** standalone line `VERDICT: CLEAR_V98G_CP108G_READY_FOR_LIMITED_RUN` and no other `VERDICT:` line; `--require-manifest-sha256` matches `cp108g_readiness_manifest.json` and all 4 package files; all **67** pinned files (`7` base + `21` ATT-108-A/B + `20` ATT-108-C/D + `19` ATT-108-E/F, incl. `V98E_CP108E_INDEPENDENT_READINESS_REVIEW.md` `b3c3c607…` & `V98E_CP108F_OUTCOME_INDEPENDENT_AUDIT.md` `cb66e94f…`) are unchanged; SPEC/config/code/ABI/C++ `A_crit` parity and exact `B0`/`C1..C4`/`D1..D4`/`E1..E4` reproduction all pass before `results/` is created.
- **Honest disclosures:**
  1. **`IC_BC` perimeter `obs` band:** `IC_BC` blends measured `obs` inside the 8-cell (`200 m`) perimeter collar (`≥ 500 m` outside `M_BASIN`, `0` cells in any scoring mask; inherited unchanged from ATT-108-C/D/E/F).
  2. **`IC` low-pass relief over `M_HOLD`:** `IC` (Gaussian $\sigma = 400$ m of `obs`) carries large-scale measured relief over `M_HOLD`; all `M_HOLD`, `M_HOLD_WEST`, and `M_HOLD_EAST` results are stated solely relative to `B0`, ATT-108-F, ATT-108-D, and ATT-108-B.
  3. **`CP78` fixed-`dt = 500 yr` caveat:** Per `CP78 / ATT-078-A` (`990887bb…`), `E0_LOCKED` `routing_mode = 2` has dynamic-DAG and operator-splitting `dt`-sensitivity. ATT-108-H results hold strictly at fixed `dt = 500 yr` (`300` steps over `150 kyr`), with no timestep-convergence claim.
  4. **`CP103` steep-slope safeguard:** Because `A_crit > 0` steepened synthetic straight fault scarps in `CP103`, `max_slope_final`, `M_BASIN` exceedance of `S_crit = 1.25`, and ridge-vs-channel bias are monitored explicitly.
  5. **Claim limits:** Present-day morphology consistency only; `H_ACRIT` tests fluting and `Dd`-overshoot reduction without D8 striping relapse ONLY; `uniform_U = 1.5e-4 m/yr` is nominal forcing; `CP107` ALT-2 freeze (`80153de3…`) preserved with zero mechanisms added; zero formation-age, uplift-history, causal, or field-validation claims.

## 7. Author readiness verdict

All 14 readiness gates (G1–G14) pass offline with zero dylib loads, zero `__pycache__`, and `results/` absent. The final run is recorded in `cp108g_readiness_manifest.json`. The author verdict is **READY FOR INDEPENDENT REVIEW**; this verdict does not authorize execution.

```
cd <repo-root> && PYTHONDONTWRITEBYTECODE=1 python3 -B inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/run_v98g_cp108g_acrit_channel_init.py execute --require-review-sha256 <SHA256_OF_V98G_CP108G_INDEPENDENT_READINESS_REVIEW.md> --require-manifest-sha256 <SHA256_OF_cp108g_readiness_manifest.json>
```
