# Surface-Process Module Method (`landscape.cjs`)

## Scope & Honest Framing
- **Model class**: Deterministic 2D kinematic surface-process forward module (native Node v22 CommonJS, zero dependencies, localhost-only).
- **Not claimed**: This is a simplified stream-power incision and solid-settling transport law, **not** Landlab SPACE equivalence, not a shallow-water hydrodynamic solver, not a geomechanical/stress solver, and not field-calibrated.
- **Units & Axes**: SI meters (`m`) for length, square meters (`m^2`) for drainage area, cubic meters (`m^3`) for solid volume, years (`yr`) for time, `z` **positive upwards**.
- **Coupling to 3D Structure (`structure.cjs`)**: Only the 2D topographic surfaces (`bedrock` elevation and `sediment` thickness) are evolved; underlying 3D stratigraphic voxel IDs (`1..layers.length`, `BASEMENT_ID = 65534`) are never mutated by `landscape.cjs`. The downstream 3D integrator applies the evolved `bedrock` heightfield to carve air (`AIR_ID = 0`) and writes positive `sediment` thickness as `SEDIMENT_ID = 65535`.

## Public Interface
```js
const { evolve, computeFlow, validateParams, DEFAULT_PARAMS } = require('./landscape.cjs');
const result = evolve({ nx, ny, dx, dy, bedrock, active, sediment, params });
```
- Flat row-major indexing: `i = x + nx * y` (`0 <= x < nx`, `0 <= y < ny`).
- `bedrock`: length `nx * ny`, finite elevations (`m`). Input is never mutated.
- `active`: optional length `nx * ny` mask (`0` = inactive column, non-zero = active surface column; defaults to all active).
- `sediment`: optional initial non-negative solid sediment thickness (`m`, defaults to `0`).
- `params`: obeys the `structure.cjs` v1 `project.landscape` schema (`enabled`, `years`, `steps`, `K`, `m`, `n`, `settle`) with optional `boundary: 'open' | 'closed'` (default `'open'`).
- Returns `{ bedrock, sediment, budget, flow }` using `Float64Array` / `Int32Array` / `Uint8Array`, with all outputs verified finite.

## Flow Routing & Boundary Policy
- **D8 steepest descent with exact metric distances**: For each active cell `i`, evaluate active 8-neighbors using actual metric distances `dx` (east/west), `dy` (north/south), and `Math.hypot(dx, dy)` (diagonals). Only strictly downslope neighbors (`eta[i] > eta[j]`, where `eta = bedrock + sediment`) are eligible, guaranteeing a strictly downslope **directed acyclic graph (DAG)**.
- **Drainage area (`m^2`)**: Active cells are sorted in strictly descending `eta` order with deterministic index tie-breaking. Each active cell starts with `cellArea = dx * dy` and accumulates downstream in topological order.
- **Closed basins & open boundaries (no Priority-Flood)**:
  - In `boundary = 'open'` mode, perimeter sinks (active cells on `x in {0, nx-1}` or `y in {0, ny-1}` with no strictly lower active neighbor) are **open outlets** (`outletMask[i] = 1`) that do not incise and export 100% of incoming sediment flux out of the domain. Interior sinks retain 100% of incoming sediment locally, gradually filling depressions.
  - In `boundary = 'closed'` mode, **all** sinks (interior and perimeter) retain 100% of incoming sediment locally (`boundaryExportM3 === 0`).

## Incision, Transport, & Mass Accounting
- **Stream-power erosion**:
  $$E = K \cdot A^m \cdot S^n \quad [\mathrm{m \cdot yr^{-1}}]$$
  where $A$ is drainage area ($\mathrm{m^2}$), $S = (\eta_i - \eta_r)/L_{ir}$ is dimensionless slope, and the erodibility coefficient has dimensions $[K] = \mathrm{m^{1 - 2m} \cdot yr^{-1}}$ (for default $m = 0.5$, $[K] = \mathrm{yr^{-1}}$).
- **Solid-volume accounting (porosity $\phi = 0$)**:
  - Incision lowers `sediment[i]` first before incising `bedrock[i]`, so `bedrock[i]` is monotonically non-increasing and `sediment[i] >= 0` always.
  - Incoming solid sediment flux `Q_in[i]` (`m^3`) on a transporting reach (`receiver[i] >= 0`) deposits a non-negative fraction:
    $$f_{\text{dep}}(i) = 1 - \exp\!\left(-\frac{\text{settle} \cdot L_{ir}}{\max(S_i, 10^{-6}) \cdot L_0}\right), \quad L_0 = 1000\text{ m}$$
    Scaling by metric step length $L_{ir}$ preserves mesh convergence under grid refinement, while `settle = 0` recovers pure detachment-limited erosion ($f_{\text{dep}} = 0$).
- **Stability**: Each outer step `dt = years / steps` uses adaptive substepping targeting at most `25%` of the local positive elevation drop (`MAX_DROP_FRACTION = 0.25`, up to `64` substeps/step) combined with a hard cap of `50%` of the positive drop (`MAX_DROP_CAP = 0.5`), preventing slope inversion and negative deposits.
- **Independent budget audit**: `budget.perStep` records per-step `incisedM3`, `storedDeltaM3`, `boundaryExportM3`, and `residualM3`. `budget.total` independently recomputes `finalIncisedM3` and `finalStoredSedimentM3` directly from `(bedrock0 - bedrock) * dx * dy` and `(sediment - sediment0) * dx * dy` over active cells, reporting `residualM3 = finalIncisedM3 - (finalStoredSedimentM3 + boundaryExportM3)`.

## Verification Suite
Tests are provided in `landscape.test.cjs` covering:
1. Flat-surface no-force invariance.
2. Exact metric D8 distances on non-square (`dx !== dy`) grids.
3. Analytic single-step uniformly sloping plane (exact drainage area, per-cell incision, total volume, export, and zero residual).
4. Open vs. closed boundary and interior-bowl independent mass-balance audits.
5. Large-`dt` adaptive substepping and drop-cap stability.
6. Monotonic `dt`-refinement and `dx`-refinement convergence.
7. Active mask isolation, input non-mutation, determinism, and `structure.cjs` v1 parameter compatibility.
8. Strict rejection of invalid or non-finite inputs.

Test execution requires the external supervisor (e.g. `node --test landscape.test.cjs`); no tests were executed during generation of these files.
