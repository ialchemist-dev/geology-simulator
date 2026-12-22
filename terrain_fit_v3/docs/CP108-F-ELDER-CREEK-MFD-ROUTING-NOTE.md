# CP108-F — Elder Creek, CA: multi-pass implicit Holmgren MFD routing (preregistered, run once)

Status: preregistration (`ATT-108-E`) independently cleared; one limited run (`ATT-108-F`) executed; outcome independently certified as measurements (`0` max recompute diff). Result: grid-striping suppression hypothesis `H_MFD` is **SUPPORTED**, with genuine holdout RMSE and main-channel F1 gains at `K_r = 1e-5` paired with clear, quantified limitations. Not a field-validation claim.

## Why
Certified D8 runs on Elder Creek (`CP108` / `ATT-108-B`, `CP108-D` / `ATT-108-D`) showed pervasive 0°/45°/90°/135° grid-aligned hillslope striping (`E_grid_iso = 3.14` at `K_r = 1e-5` and `3.62–3.70` at `3e-5`, against `0.92` on measured `obs − IC`) and weak main-channel placement (holdout F1 `0.257` vs `0.248` for the smoothed initial condition). This attempt isolates a single routing change while holding everything else identical to `CP108-D`.

## The single change
- `routing_mode` changes from `0` (D8 + implicit SPACE) to `2` (Multi-Pass Implicit Coupled Holmgren MFD SPACE 1.0, unmodified `E0_LOCKED` engine) using the already-frozen `mfd_p = 2.0` (exact `ratio * ratio` fast path; zero extra hyperparameters introduced). Area-thresholded Hybrid IMFD (`routing_mode = 3`) is kept separate for potential future preregistration.
- Same Elder Creek target (`obs`), same two-sub-basin spatial holdout (`33.1%`), same neutral baseline `B0` (not re-run; scores bit-identical to `ATT-108-B` trial 1), same `IC_BC` measured-edge perimeter band (`200 m` outer collar, `>= 500 m` from the basin, `0` scored cells touched), same four `K_r` values (`1e-6`, `3e-6`, `1e-5`, `3e-5`), same nominal uniform uplift (`1.5e-4 m/yr`), same duration and timestep (`150 kyr`, `300` steps, `dt = 500 yr`), same selection rule (min calibration RMSE among `ATT-108-F` candidates only), and the exact same D8 post-run metric extractor for apples-to-apples comparability across all 13 benchmark trials.
- Disclosures: observed elevations enter the solver input only through the `200 m` perimeter band (inherited from `CP108-D`) and the `sigma = 400 m` low-pass `IC` (inherited from `CP108`). Because `E0_LOCKED` `routing_mode = 2` has documented dynamic-DAG timestep sensitivity (`CP78`), all results apply strictly at fixed `dt = 500 yr` with no timestep-convergence claim.

## Preregistered hypothesis (`H_MFD`)
For `K_r >= 1e-5` (`E3` vs `D3` at `1e-5`, `E4` vs `D4` at `3e-5`), switching from D8 to Holmgren IMFD (`p = 2.0`) reduces the 2–4-cell windowed-FFT grid-orientation spectral energy ratio `E_grid_iso` of `(z − IC)` over the tight `M_BASIN` bounding box by at least `25%` relative to the paired same-`K_r` `ATT-108-D` run (`<= 2.354` at `1e-5`, `<= 2.713` at `3e-5`). `H_MFD = SUPPORTED` measures grid-striping suppression only; it is not a claim of improved terrain fit.

## Results (trials 10–13 on the fixed-site trend; trials 1–5 are `ATT-108-B`, trials 6–9 are `ATT-108-D`)

| Trial | Surface | RMSE cal / hold (m) | F1 cal / hold | Dd ratio cal / hold | `E_grid_iso` |
|---|---|---|---|---|---|
| 1 | Baseline `B0` (low-pass, no simulation) | 54.64 / 53.96 | 0.243 / 0.248 | 0.805 / 0.465 | — |
| 4 | `ATT-108-B`, D8 / IC edges, `K_r 1e-5` (sel B) | 49.07 / 49.03 | 0.280 / 0.257 | 1.046 / 0.906 | 3.144 |
| 8 | `ATT-108-D`, D8 / BC band, `K_r 1e-5` (sel D) | 48.74 / 49.03 | 0.281 / 0.257 | 1.043 / 0.906 | 3.139 |
| 10 | `E1`, IMFD `p=2`, `K_r 1e-6` | 57.81 / 55.48 | 0.267 / 0.233 | 0.437 / 0.489 | 0.132 |
| 11 | `E2`, IMFD `p=2`, `K_r 3e-6` | 54.90 / 53.03 | 0.235 / 0.257 | 0.511 / 0.625 | 0.519 |
| 12 | `E3`, IMFD `p=2`, `K_r 1e-5` (selected) | 46.61 / 47.26 | 0.304 / 0.382 | 1.090 / 1.133 | 1.147 |
| 13 | `E4`, IMFD `p=2`, `K_r 3e-5` | 87.09 / 86.87 | 0.338 / 0.376 | 1.428 / 1.494 | 1.460 |

Reference `obs − IC` has `E_grid_iso = 0.917` (`0.894` strictly masked to `M_BASIN`). All four `ATT-108-F` trials completed (`92.05 s`, `0` failures, `0` retries). An independent auditor recomputed every metric, delta, striping statistic and mass/pore-volume balance (`<= 6.5e-4 m^3` closure error) with separate code (`0` max abs diff) and visually inspected all five output figures.

## What this shows (gains and honest limitations)
- **Grid striping suppressed (`H_MFD` SUPPORTED):** `E_grid_iso` drops `−63.5%` on `E3` (`3.139 → 1.147`, `0.365× D3`) and `−59.6%` on `E4` (`3.617 → 1.460`, `0.404× D4`). Strictly masking `(z − IC)` to `M_BASIN` gives matching ratios (`0.368×` and `0.389–0.391×`), ruling out a collar artifact. At `1e-5`, straight-run fraction drops `0.736 → 0.554` (`obs 0.509`), parallel-lane fraction drops `0.055 → 0.021` (`obs 0.014`), and direction entropy rises `2.170 → 2.287 bits` (`obs 2.655`).
- **Genuine RMSE and F1 gains at `K_r = 1e-5` (`E3` vs `D3` / `B0`):** Calibration and holdout RMSE drop by `−2.13 m` and `−1.77 m` vs `D3` (with small bias shifts `−0.48 m` / `−0.15 m`, and `−8.03 m` / `−6.70 m` vs `B0`). Holdout main-channel F1 rises `+0.126` (`0.257 → 0.382`, net `+31` observed cells; persisting at `25 m` `0.174 → 0.279` and `0 m` `0.084 → 0.117`), and calibration F1 rises `+0.022` (`0.281 → 0.304`) by removing `101` false-positive D8 main-channel cells (`415 → 314`, precision `0.318 → 0.395`).
- **Sharp sub-basin asymmetry and large remaining misfit:** The holdout F1 gain is concentrated in the smaller West holdout sub-basin (`0.273 → 0.667`, net `+38` cells, RMSE `−4.79 m`), whereas the larger East holdout sub-basin declines (`0.246 → 0.189`, net `−7` cells, `83.8%` unmatched, RMSE `−0.41 m`). Overall, `64.9%` (`148/228`) of holdout and `75.3%` (`400/531`) of calibration observed main-channel cells remain unmatched at `50 m`, and the basin main-channel mean residual improves by `−6.38 m` (`+73.76 → +67.38 m`; holdout `+72.57 m`) but channels remain about `67 m` too high.
- **Gage-pixel lateral shift:** The single-cell residual at `(220, 45)` worsens from `+54.23 → +65.61 m` (`+11.38 m`) at `1e-5` and `−3.01 → +26.99 m` (`+30.00 m`) at `3e-5` because IMFD shifts local drainage laterally off `(220, 45)` into a 1-cell hillslope pixel, even though the nearby channel `127.5 m` north at `(225, 44)` (`459.4` vs `461.9 m`), the simulated trunk exit at `(225, 84)` (`429.5` vs `432.9 m`), and the `1–2 km` upstream trunk (`−38.3 m`) incised deeper.
- **Slope-normal periodic fluting and drainage-density trade-offs:** Removing grid-axis locking with `A_crit = 0` and `D_hill = 0.005` raises 4–8-cell (`100–200 m`) off-grid spectral power (`1.59× obs` in `E3`, `6.30× obs` in `E4`), producing curved slope-normal ribbing and `Dd` ratio overshoot (`E3`: `1.090 / 1.133`, `E4`: `1.428 / 1.494`). Conversely, low-`K_r` `E1`/`E2` remain worse than `B0` on calibration RMSE (`+3.17 / +0.26 m`, bias `+20.1 / +15.6 m`) with depleted `Dd` (`0.437 / 0.511` calibration), and `E4` remains heavily over-eroded (`87.09 / 86.87 m`, bias `−72.1 / −71.1 m`).
- **Scope limits:** Present-day morphology metrics only; holdout outcomes are stated relative to `B0`, `ATT-108-D` and `ATT-108-B` only; fixed `dt = 500 yr`; nominal uplift; CP107 ALT-2 freeze preserved; no formation-age, uplift-history, causal or field-validation claims.

## Next (each separately preregistered)
Testing `routing_mode = 3` (area-thresholded Hybrid IMFD) or hillslope/channel-initiation scaling (`A_crit` / `D_hill`) to address 4–8-cell slope-normal fluting and `Dd` overshoot; separately, longer duration or collar-reach correction for the remaining `+67 m` main-channel elevation residual.

## Files
`terrain_fit_v3/cp108e_mfd_routing/` holds the frozen specification, design, runner, readiness tests and the cumulative benchmark trend table (trials 1–13). Paths in these files refer to the private research workspace layout; elevation arrays and images are not included in this repository.
