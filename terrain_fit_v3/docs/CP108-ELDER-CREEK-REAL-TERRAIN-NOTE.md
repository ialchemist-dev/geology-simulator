# CP108 — Elder Creek, CA: first complete-watershed real-terrain test of the frozen engine

Status: readiness independently cleared; one limited run executed; outcome independently certified as measurements. The scientific result is weak and is reported as such.

## Question
Starting from a valley-free, low-pass version of a real measured watershed, does the frozen SPACE + hillslope-diffusion engine (E0, unchanged since the v3.2 lock) regenerate the observed elevations, main-channel positions and drainage density better than doing nothing?

## Site and data
- Elder Creek near Branscomb, California (USGS gage 11475560), a soil-mantled Coast Range basin.
- Elevation: official USGS 3DEP 1 m lidar DEM tiles (project CA_NoCAL_Wildfires_B3_2018), aggregated to a 25 m grid in UTM zone 10N / NAVD88. No NoData cells; tile seam RMSE 5.6e-5 m; DEM elevation near the gage within 2.5 m of the published gage datum.
- Complete watershed: the D8 basin above the gage is 16.896 km² with zero inflow from the grid edges. Against the official USGS NLDI basin polygon (16.774 km²) the area differs by +0.73% and the raster IoU is 0.961.
- Spatial holdout (frozen before any model run): two complete tributary sub-basins draining to the main stem, 33.1% of the basin (8,952 of 27,033 cells), with 10.7 km of observed channels (A ≥ 0.10 km²). The rest of the basin is the calibration area.

## Design
- Neutral baseline (B0): Gaussian low-pass (σ = 400 m) of the measured DEM, scored as the terminal surface with no simulation.
- Candidates (C1–C4): the unmodified engine run for 150 kyr from B0, uniform uplift 0.15 mm/yr (a nominal prior, not verified against a primary source), D8 routing, grid edges held at B0 values, bedrock erodibility K_r ∈ {1e-6, 3e-6, 1e-5, 3e-5}. All other parameters fixed in advance.
- Selection: lowest calibration-area elevation RMSE. The holdout is never used to choose.
- Metrics, identical for observed and simulated surfaces: elevation RMSE in metres with no vertical shift or registration; main-channel F1 (D8 area ≥ 0.25 km², 50 m tolerance); drainage density ratio (simulated / observed, A ≥ 0.10 km²).

## Results (every comparable trial, including those worse than the baseline)

| Trial | Surface | RMSE cal / hold (m) | F1 cal / hold | Dd ratio cal / hold |
|---|---|---|---|---|
| 1 | B0 baseline | 54.64 / 53.96 | 0.243 / 0.248 | 0.805 / 0.465 |
| 2 | C1, K_r 1e-6 | 57.95 / 55.60 | 0.229 / 0.245 | 0.776 / 0.501 |
| 3 | C2, K_r 3e-6 | 55.52 / 53.36 | 0.262 / 0.241 | 0.779 / 0.510 |
| 4 | C3, K_r 1e-5 (selected) | 49.07 / 49.03 | 0.280 / 0.257 | 1.046 / 0.906 |
| 5 | C4, K_r 3e-5 | 82.98 / 92.10 | 0.287 / 0.249 | 1.361 / 1.043 |

No trial failed. An independent auditor recomputed every metric from the saved terminal surfaces with separate code (maximum difference 0.0).

## What this does and does not show
- The engine does **not** reproduce Elder Creek's main-channel positions. Holdout F1 rises from 0.248 to 0.257, a gain of three channel cells (49 vs 46 of 228) that is at the scale of D8 path jitter and was not tested against a null distribution; about 75% of observed main-channel cells have no simulated channel within 50 m.
- The drainage density ratio near 1 for C3 comes from the erodibility grid crossing the right magnitude, not from matching network geometry. The simulated surfaces show grid-aligned D8 striping on hillslopes: for the selected C3 run, short-wavelength (2–4 cell) change from the baseline carries about 3.1× the isotropic share of energy on grid orientations, versus 0.92 for the measured surface minus the baseline.
- The RMSE improvement reflects roughly 11–14 m of real incision, but the base level is held about 70 m too high at the gage because the grid edges keep low-pass elevations.
- Uniform uplift adds 22.5 m to the interior over 150 kyr, so the low-erodibility runs gain elevation faster than they erode: C1 and C2 sit on average +20.1 m and +15.8 m above the measured calibration surface and score worse than the baseline on calibration RMSE. RMSE therefore mixes this uplift–erosion balance with shape. Mean bias (cal / hold) for every trial is in `cp108_elder_creek_trend.csv`: B0 −0.39 / −4.61 m, C3 −1.63 / −4.77 m, C4 −62.7 / −72.9 m.
- Holdout numbers are changes relative to the baseline, not independent reconstruction skill: the low-pass starting surface covers the holdout too, shared by all trials.
- No formation-age, uplift-history or causal claims are made. Earlier synthetic findings and the decision to freeze further cliff-preservation changes stand; no new mechanism was added.

## Next step (to be separately preregistered and reviewed)
Rerun with only the grid-edge elevations taken from the measured surface (at minimum the Elder Creek exit reach), keeping everything else fixed, and disclose that small use of observed perimeter values. Then test multiple-flow-direction routing to remove the D8 striping.

## Files
`terrain_fit_v3/cp108_elder_creek/` holds the frozen specification, design, runner, readiness tests and the fixed-site trend table. The runner's paths refer to the private research workspace layout, where the archived elevation grid and frozen inputs live; elevation arrays and images are not included in this repository.
