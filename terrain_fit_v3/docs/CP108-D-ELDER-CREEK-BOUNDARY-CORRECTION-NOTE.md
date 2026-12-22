# CP108-D — Elder Creek, CA: boundary-only base-level correction (preregistered, run once)

Status: preregistration independently cleared; one run executed; outcome independently certified as measurements. Result: a scientific negative.

## Why
The first Elder Creek test (CP108, see `CP108-ELDER-CREEK-REAL-TERRAIN-NOTE.md`) held the grid edges at low-pass elevations, which kept the base level about 70 m too high at the gage. This attempt changes only that boundary and keeps everything else identical.

## The single change
- The outer 200 m of the initial surface blends linearly from the low-pass surface to the measured USGS 3DEP elevations, so the grid edge sits at measured elevations (still fixed during the run).
- The band stays at least 500 m from the basin and touches no calibration or holdout cell. Inside the basin the initial surface is unchanged.
- Same target, same two-sub-basin holdout (33.1%), same baseline (scores bit-identical to the first attempt), same metrics and thresholds, same four erodibility values, same D8 routing. Multiple-flow-direction routing is kept as a separate future test.
- Disclosure: the band uses measured elevations in the perimeter collar, outside every scored area.

## Outlet check (diagnostic)
The USGS gage coordinate (NAD83) projects to UTM 10N E 444,821.9 m, N 4,397,940.5 m, inside the neighbouring grid cell, 9.9 m from its centre. The basin outlet stays at the D8 channel cell that drains the whole basin, 23.9 m away, which is within the published coordinate accuracy. Gage elevation 430.27 m NAVD88 vs DEM 431.38 m at the gage cell; both are NAVD88.

## Preregistered hypothesis
For the two higher erodibilities, the corrected boundary lowers the mean elevation error on observed main-channel cells relative to the same-erodibility run of the first attempt.

## Results (trials 6–9 on the fixed-site trend; trials 1–5 are the first attempt)

| Trial | Surface | RMSE cal / hold (m) | F1 cal / hold | Dd ratio cal / hold |
|---|---|---|---|---|
| 1 | Baseline (low-pass, no simulation) | 54.64 / 53.96 | 0.243 / 0.248 | 0.805 / 0.465 |
| 4 | First attempt, K_r 1e-5 | 49.07 / 49.03 | 0.280 / 0.257 | 1.046 / 0.906 |
| 6 | Corrected boundary, K_r 1e-6 | 57.95 / 55.60 | 0.228 / 0.245 | 0.781 / 0.501 |
| 7 | Corrected boundary, K_r 3e-6 | 55.52 / 53.36 | 0.262 / 0.241 | 0.776 / 0.510 |
| 8 | Corrected boundary, K_r 1e-5 (selected) | 48.74 / 49.03 | 0.281 / 0.257 | 1.043 / 0.906 |
| 9 | Corrected boundary, K_r 3e-5 | 88.41 / 94.09 | 0.281 / 0.249 | 1.350 / 1.043 |

No trial failed. An independent auditor recomputed every metric with separate code (maximum difference 0).

## What this shows
- The hypothesis passes under its preregistered signed rule, but the effect is negligible or harmful. At K_r 1e-5 the main-channel error falls by 1.4 m, from +75.2 m to +73.8 m. At 3e-5 it falls by 15.3 m only because the channels cut further below the measured surface, and elevation RMSE gets worse.
- The holdout did not change: at the selected erodibility, holdout RMSE changed by −0.0025 m, F1 by 0 and drainage density ratio by 0 relative to the first attempt.
- Within 150 kyr the lowered base level reached only the lower ~4 km of the trunk (5.7% of basin cells and 0.16% of holdout cells changed by more than 0.5 m).
- The boundary base level is therefore not the limiting error; the misfit sits in the interior surface and the D8 routing, whose grid striping persists.
- Holdout statements are changes relative to the baseline and the first attempt. No formation-age, uplift-history or causal claims.

## Next (each separately preregistered)
A multiple-flow-direction routing test; alternatively a longer duration or a correction of the reach between the outlet and the grid edge.

## Files
`terrain_fit_v3/cp108c_outlet_boundary/` holds the frozen specification, design, runner, readiness tests and the cumulative trend table (trials 1–9). Paths in these files refer to the private research workspace layout; elevation arrays and images are not included in this repository.
