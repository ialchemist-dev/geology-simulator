# Landscape resolution diagnostic

**Scope:** independent research diagnostic for the synthetic landscape solver, baseline `c2f5878`. No solver, rendering, calibration, acceptance tolerance, or production defaults changed.

## Reproduce

```sh
node benchmarks/landscape-resolution.cjs > /tmp/geology-surface-resolution.json
node --test
```

Run on Node v22.22.0 on Apple silicon. The benchmark emits per-case volumes, closure residual, summed substeps, count of outer steps reaching 64 substeps, and initial/final drainage summaries. It asserts independently computed planar incision/export and mass closure, but does **not** assert convergence. Measured volumes are raw solid volumes, not voxelized volume estimates. Temperature, subsurface stress and fluid flow are outside the model.

## Fixed-domain experiment

The default event stack and physical domain (2,000 × 1,200 m, unchanged z bounds, 40 vertical cells) are fixed; x and y spacing change together. Each starting surface is extracted using the production integrated solver with landscape disabled, then passed unchanged to the landscape solver for all options at that resolution. Default is 50,000 years, 50 outer steps, open boundary, `m=0.5`, `n=1`, `settle=0.05`. Half-dt doubles outer steps to 100. The no-settling run changes only `settle` to zero. The one-year no-settling run isolates startup before terrain/delivery feedback, and took one substep.

| dx = dy (m) | nx × ny | Default incision (Mm³) | Default export (Mm³) | No-settling incision/export (Mm³) | One-year incision (m³) | Final area draining to open outlets, default |
|---:|---:|---:|---:|---:|---:|---:|
| 50 | 40 × 24 | 53.816 | 39.908 | 71.497 | 1,518.682 | 100.0% |
| 25 | 80 × 48 | 39.002 | 22.913 | 51.474 | 1,067.259 | 99.79% |
| 16.667 | 120 × 72 | 31.904 | 15.208 | 41.781 | 868.416 | 74.86% |
| 12.5 | 160 × 96 | 27.296 | 11.174 | 36.042 | 751.507 | 54.70% |

Mm³ here denotes one million m³. The 25→16.667 m change is **−18.20% incision and −33.63% export**, relative to 25 m; the one-year incision change is **−18.63%**, and long no-settling incision/export change is **−18.83%**. For those two grids the half-dt control changes default incision by **+0.02% / +0.53%**, and export by **+0.40% / +3.83%**. None of the cases hit the 64-substep count. This does not measure hard-cap frequency or prove time convergence, and the half-dt final open drainage fractions change to **93.46% / 78.08%**, respectively. All default structural inputs had zero flagged holes or roof clipping, two initial outlets, and 100% of active area draining to initial open outlets. Across the 24 benchmark runs, the largest absolute residual was below **1.5×10⁻⁷ m³**.

Final open-area fractions are instantaneous routing diagnostics (sum of contributing area at final open outlets divided by active area); they are not integrated export fractions and do not prove causal attribution. Without settling, these examples finish with all active area draining to open outlets. This is evidence that storage/rerouting can compound the export sensitivity, not proof that settling alone explains it.

## What is mathematically correct, and what is grid-dependent?

An independent cell-centred plane with x-slope 0.08, no y gradient, no settling and one short substep keeps each row independent. The east-most cell exports without incising. At x index `j` (zero-based), a routed cell's contributing area is `(j+1) dx dy`. Summing `K A^m S^n dt dx dy` across non-outlet cells independently matches computed incision and export. The `m=0` control uses a different exponent and therefore a dimensionally different coefficient; only **within-exponent** resolution changes are interpreted.

| Cell size (m) | Plane m = 0 (m³) | Plane m = 0.5 (m³) | m = 0.5 normalized to 25 m row width (m³) |
|---:|---:|---:|---:|
| 50 | 37.44 | 7,933.979 | 5,610.170 |
| 25 | 37.92 | 5,668.230 | 5,668.230 |
| 16.667 | 38.08 | 4,643.599 | 5,687.224 |
| 12.5 | 38.16 | 4,028.128 | 5,696.633 |

At fixed physical x, `A ≈ x dy` on the perfectly planar D8 fixture. Per-row contributing width narrows under y refinement, so integrated incision scales approximately as `dy^m` in this diffuse regime. For 25→16.667 m, `sqrt(2/3)` predicts approximately −18.35%; the plane measures −18.08% (residual difference reflects discrete x sampling/outlet strip). Normalization multiplies the **reported plane diagnostic** by `(25 m / dy)^m`; it is not a recommended solver correction. A channel receiving tributaries does not follow this same width relation. The existing x-only test holds dy fixed, so it does not probe this effect. Similar effects on the default terrain are plausible, but its topology is not the independent-row plane and matching percentages do not uniquely identify mechanism.

## Recommended next decision

1. Keep the default grid fixed for quantitative example comparisons and report grid spacing alongside exported/stored/incised volumes. Treat a small conservation residual as accounting verification, not a physical accuracy or resolution guarantee.
2. Before adjusting K or settling, decide where incision is intended to be diffuse versus channelized. Compare an explicit width/specific-catchment-area convention on hillslopes with an independently defined channel width or area convention in channels; do not globally divide D8 area by cell width without testing the channelized case and K's units. Freeze an unchannelized plane, convergent channel, and default event stack with fixed footprint/outlet conventions; refine x and y together and test timestep independence separately.
3. Instrument basin-area distributions, outlet topology, and where/when substep or incision caps activate, then compare sediment/export against a prespecified error tolerance or reference before changing production. This task does not establish a continuum or field calibration target.
