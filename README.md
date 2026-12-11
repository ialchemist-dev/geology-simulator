# Geology Simulator

An interactive, quantitative, zero-dependency 3D geological model-generation simulator running on **native Node.js v22** (localhost only, no external services, no CDN).

## Honest Scope & Framing
- **Model class**: Synthetic benchmarked 3D kinematic forward geological model.
- **Units & coordinate frame**: SI meters (`m`) for length, `m^2` for area, `m^3` for volume, years (`yr`) for time, right-handed `(x, y, z)` with `z` **positive upwards**.
- **Not claimed**:
  - Not a geomechanical stress/strain solver or stress-balanced restoration engine.
  - Not field-calibrated; makes no production or subsurface engineering claims.
  - Landscape evolution (`landscape.cjs`) is a simplified D8 stream-power incision + metric-scaled solid-settling law (porosity `0`), **not** Landlab SPACE equivalence.

## Current `main` vs. In-Progress Development
- **Shipped on `main` today**: Interactive synthetic 3D kinematic forward workbench (`structure.cjs`, `landscape.cjs`, `model.cjs`, `server.cjs`, browser UI) with editable basal horizons, stratigraphic layers, ordered folds/faults (including prescribed along-strike vertical throw profiles), sequential stage preview, deterministic D8 stream-power erosion + solid-settling heightfield coupling, XYZ cuts and exploded-strata inspection, Project JSON v1 save/open, and Legacy VTK `STRUCTURED_POINTS` + budget export.
- **In progress (separate track, not yet shipped on `main`)**: Observation-conditioned workflow for **real-image / georeferenced terrain -> automated geological time simulation -> side-by-side replay**. Real-terrain ingestion, automated timeline/parameter optimization, and target-vs-simulation replay are **not** part of `main` today; benchmark evaluations and demo packages will be shared separately under review once independently verified.
- **Roadmap, scientific limits & reproducibility**: See [docs/ROADMAP.md](docs/ROADMAP.md) for the concise roadmap, model limitations (including grid sensitivity and inverse non-uniqueness), and reproducibility expectations covering public data, licensing/attribution, physics timelines, optimizers, held-out evidence, and video.

## Architecture (Multi-File Local App)
- `structure.cjs` — Analytic 3D kinematic structure kernel (`fold`, `planarFault`, `listricFault`, piecewise-linear basal horizon, exact forward/pullback maps, schema v1 validator). See `contract.md`.
- `landscape.cjs` — Deterministic 2D D8 surface-process module with adaptive substepping and independent solid-volume mass-balance accounting. See `landscape-method.md`.
- `model.cjs` — Integrated 3D volume solver combining `structure.cjs` and `landscape.cjs` with bracket/bisect surface extraction, internal-air-safe 3D carving/sedimentation, and strict finite compute budgets. See `api.md`.
- `server.cjs` — Loopback-only (`127.0.0.1`) HTTP server with strict CSP, Host/Origin validation, 256 KiB JSON cap, allowlisted static files, and in-memory `/api/example` and `/api/solve` endpoints.
- `index.html`, `app.js`, `app.css` — Modular browser UI with interactive X-Z basal horizon sketcher + numeric table, stratigraphic layer & ordered tectonic event editors, explicit `STALE` vs `SOLVED` state, WebGL2 exposed-face 3D volume inspector (with Canvas 2D orthographic fallback), synchronized XYZ orthogonal cuts & 2D sections of the same volume, voxel pick/distance measurement, editable Project JSON save/open, VTK Legacy `STRUCTURED_POINTS` export, and quantitative budget export.

## Launch Commands
Requires **Node.js v22** (zero external packages to install):

```bash
node server.cjs
```

Optional custom port (binds strictly to `127.0.0.1`):

```bash
PORT=8766 node server.cjs
```

Then open `http://127.0.0.1:8766` in a local browser.

## Verification & Test Commands
> **Note**: The baseline passed 26 tests; see [project program](docs/PROGRAM.md) for what remains unverified.

Run individual suites or all tests with Node's built-in test runner:

```bash
node --test structure.test.cjs
node --test landscape.test.cjs
node --test integration.test.cjs
node --test
```

## Reproducible Acceptance Criteria (Separated)

### 1. Observation & Output Consistency
- **Project JSON round-trip**: Saving and reopening a project JSON preserves schema v1 fields, enforces the 256 KiB import cap, and surfaces validation errors (`422`) without losing user edits.
- **Explicit solve state**: Any edit to domain, basal horizon, layers, events, or surface parameters marks the UI `STALE` until `POST /api/solve` succeeds.
- **Single-volume consistency**: The 3D WebGL2 exposed-face view, XYZ cut sliders, and XZ/YZ/XY 2D cross-section canvases all render directly from the same decoded `Uint16Array` volume (`idx = ix + nx * (iy + ny * iz)`).
- **Portable VTK export**: Exported `.vtk` Legacy `STRUCTURED_POINTS` files record exact voxel-center `ORIGIN`, physical `SPACING (dx, dy, dz)`, `DIMENSIONS (nx, ny, nz)`, and `x`-fast `material_id` and `fault_block` scalar arrays.
- **Localhost security**: Server binds only to `127.0.0.1`, enforces loopback `Host`/`Origin`, strict `Content-Security-Policy` (`script-src 'self'`, `style-src 'self'`), and escapes all untrusted labels via `textContent`.

### 2. Independently Verifiable Scientific & Mathematical Benchmarks
- **Kinematic invertibility & volume preservation**: Exact analytic `forwardPoint` / `pullbackPoint` round-trip and unit Jacobian determinant (`det(J) === 1`) on smooth blocks for `fold`, `planarFault`, and `listricFault`.
- **Fault geometry**: Invariant footwall and on-block inverse kinematic tests, plus `C^1` monotonic dip flattening on `listricFault` from `surfaceDipDeg` at `z0` to `minDipDeg` at `zDetachment`.
- **Surface-process routing & analytic benchmarks**: Exact metric D8 distances on non-square (`dx !== dy`) grids, flat-surface invariance, analytic sloping-plane stream-power incision, independent mass-balance residual audit (`finalIncisedM3 - (finalStoredSedimentM3 + boundaryExportM3)`), and `dt`/`dx` refinement convergence.
- **Surface-to-volume coupling**: Bracket/bisect surface precision (`dz / 2^17`), explicit clipping/hole reporting, and preservation of internal air pockets below bedrock overhangs.

## Explicit Out-of-Scope & Unshipped Directions
- **Not claimed or shipped on `main`**:
  - Field validation, site-specific geological calibration, subsurface drilling/engineering accuracy, or hazard forecasting.
  - Real-image / georeferenced DEM conditioning, borehole/outcrop/seismic fitting, automated inverse timeline optimization, or side-by-side target-vs-simulation replay (tracked separately in [docs/ROADMAP.md](docs/ROADMAP.md) and gated on independent verification).
  - Finite fault tip propagation, elastic/plastic stress-balanced restoration, or hydrodynamic shallow-water flow.
- **External reference concepts (not shipped, installed, or implying equivalence/endorsement)**:
  - **GemPy** / **LoopStructural**: Implicit 3D geological modeling conditioned on structural observations.
  - **Landlab SPACE**: Coupled stream-power incision and alluvial/bedrock sediment transport modeling.

## Documentation Map
- [docs/ROADMAP.md](docs/ROADMAP.md) — Current `main` vs. in-progress georeferenced simulation/replay track, scientific limits, and reproducibility gates.
- [docs/GEOLOGY-VALIDATION.md](docs/GEOLOGY-VALIDATION.md) — Implemented kinematic/surface controls, analytical gates, and claim limits.
- [docs/LANDSCAPE-REFINEMENT.md](docs/LANDSCAPE-REFINEMENT.md) — Fixed-domain D8 grid-refinement and timestep diagnostic.
- [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md) — Reproducible blank-project synthetic authoring and VTK verification sheet.
- [docs/PROGRAM.md](docs/PROGRAM.md) — Engineering roles, milestones, and release gates.
- [contract.md](contract.md), [landscape-method.md](landscape-method.md), [api.md](api.md) — Module and HTTP contracts.

## Public Attribution References
Cited for conceptual attribution and deterministic comparison only (never installed or depended on):
- Natali et al. (2014), *Rapid modelling of interactive geological illustrations*: https://vis.uib.no/publications/Natali14Rapid/
- Kinematic normal-fault geometry background, A method for automatically determining normal fault geometry at depth: https://agupubs.onlinelibrary.wiley.com/doi/10.1029/91JB02565
- Shobe, Tucker & Barnhart (2017), The SPACE 1.0 model (reference only; not implemented as SPACE here): https://gmd.copernicus.org/articles/10/4577/2017/
- `morluto/rea` (evidence and deterministic comparison reference only): https://github.com/morluto/rea
