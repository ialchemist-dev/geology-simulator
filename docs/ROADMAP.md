# Roadmap, Scientific Limits, and Reproducibility Expectations

This document separates what runs on public `main` today from the in-progress georeferenced simulation and replay track, summarizes model limits, and sets reproducibility gates for upcoming work.

## 1. Existing Public `main` vs. In-Progress Track

| Dimension | Shipped on `main` today | In-progress development (not yet on `main`) |
| --- | --- | --- |
| Primary workflow | User-authored **synthetic** 3D kinematic forward modeling and stage inspection | **Real-image / georeferenced terrain -> automated geological time simulation -> side-by-side replay** |
| Inputs | Editable Project JSON v1 (domain in `m`, piecewise-linear basal horizon, layer thicknesses, ordered events, scalar surface parameters) | Explicitly licensed public DEMs, orthoimagery, and documented geological constraints mapped into metric project coordinates |
| Time & solver mode | Prescribed chronological kinematic stack (`fold`, `planarFault`, `listricFault`, optional along-strike `throwProfile`) followed by deterministic 2D D8 surface evolution (`yr`) | Automated forward simulation across geological time steps paired with bounded parameter/timeline optimization against observed terrain |
| Visual replay & outputs | Sequential stage preview (`initial -> tectonic prefixes -> post-landscape`), XYZ cuts, exploded strata, Project JSON v1, Legacy VTK `STRUCTURED_POINTS`, solid-volume budget | Synchronized side-by-side target-vs-simulation chronological replay, quantitative residual maps, and auditable timeline manifests |
| Availability | In this repository now (`node server.cjs`, `node --test`) | Developed on a separate track; benchmark and demo packages will be shared separately under review once independently verified |

Nothing in `main` currently ingests real imagery or georeferenced DEMs, fits inverse timelines automatically, or renders target-vs-simulation side-by-side replay.

## 2. Reader-Oriented Roadmap

1. **Synthetic Forward Workbench (Shipped on `main`)**
   - Zero-dependency Node.js v22 local workbench (`127.0.0.1`) with exact analytic forward/pullback kinematics, deterministic D8 stream-power incision and solid-settling deposition, single-volume 3D/2D cross-section inspection, sequential stage preview, and independent JSON/VTK verification ([WALKTHROUGH.md](WALKTHROUGH.md)).
2. **Forward Structural & Surface Reference Gates (Active Verification Baseline)**
   - Closed-form structural checks and controlled surface-process diagnostics ([GEOLOGY-VALIDATION.md](GEOLOGY-VALIDATION.md), [LANDSCAPE-REFINEMENT.md](LANDSCAPE-REFINEMENT.md)), including grid-spacing, D8 orientation, and timestep sensitivity reporting before conditioning on natural terrain.
3. **Georeferenced Terrain -> Automated Geological Time Simulation -> Side-by-Side Replay (In Progress)**
   - **Terrain & image conditioning**: Load public, explicitly licensed DEM and imagery products with preserved coordinate reference systems, vertical datums, spatial bounds, and observation uncertainties.
   - **Automated geological time simulation**: Evolve candidate stratigraphic, tectonic, and surface-process timelines in physical units (`m`, `yr`) under explicit forward-model budgets rather than unconstrained visual interpolation.
   - **Side-by-side replay**: Replay simulated geological history next to observed target terrain/imagery using matched scale, lighting/section conventions, and quantitative residual readouts.
4. **Reviewed Benchmarks & Demonstrations (Shared Separately When Verified)**
   - Benchmark comparisons, held-out real-terrain evaluations, and recorded replay demonstrations are gated on independent verification and will be shared separately under review rather than merged prematurely into `main`.

## 3. Scientific & Modeling Limits

- **Prescribed kinematics, not geomechanics**: `structure.cjs` applies analytic vertical shear (`fold`) and fault-relative vertical shear (`planarFault`, `listricFault`). Smooth blocks preserve local volume (`det(J) = 1` away from discontinuities and linear throw-profile knots), but the model does not solve stress, strain, fault propagation, mechanical rollover, or balanced restoration.
- **Simplified D8 surface law, not hydrodynamics or Landlab SPACE**: `landscape.cjs` computes steepest-descent D8 stream-power incision (`E = K A^m S^n`) with a metric-scaled zero-porosity solid-settling fraction. It omits spatial rainfall/runoff routing, shallow-water flow, multi-grain transport, compaction, and Priority-Flood depression spilling.
- **Post-structure heightfield coupling & grid dependence**: Surface evolution operates after tectonic events on one top elevation per `(x, y)` column, not as coupled syn-tectonic sedimentation and deformation. Incised, stored, and exported volumes vary with grid spacing (`dx, dy`), D8 grid alignment, adaptive substep drop caps, and domain clipping/holes; near-zero mass-balance residuals confirm solid-volume accounting, not continuum convergence or physical calibration ([LANDSCAPE-REFINEMENT.md](LANDSCAPE-REFINEMENT.md)).
- **Inverse non-uniqueness (equifinality)**: Present-day topography and surface imagery do not uniquely determine 3D subsurface geometry or past tectonic and erosional rates. Distinct event timelines can produce comparable surfaces; agreement on fitted terrain does not license subsurface engineering, drilling, resource, or hazard-forecasting claims.
- **No implied equivalence or endorsement**: Cited publications and open-source tools provide conceptual background or independent reference definitions only. They do not imply solver equivalence, field calibration, proprietary solver reconstruction, or external benchmark endorsement.

## 4. Reproducibility Expectations

Future public releases, benchmarks, and side-by-side replay packages are expected to ship with verifiable records across six areas:

1. **Public data**: Use publicly accessible datasets pinned by persistent identifier, version or retrieval date, spatial bounding box, native and resampled resolution, CRS, horizontal/vertical datum, preprocessing steps (reprojection, cropping, nodata/sink handling), and stated elevation or pick uncertainties. Unpublished, proprietary, or undocumented raw data are excluded.
2. **Licensing & attribution**: Respect original repository authorship and license boundaries, and require explicit redistribution-compatible open licenses plus full upstream attribution notices for every external DEM, image, geological map, or benchmark fixture before inclusion. Separate conceptual literature citations from bundled third-party data or code.
3. **Physics timeline**: Record every simulated geological history as a deterministic, machine-readable specification in SI and geological units (`m`, `m^2`, `m^3`, `yr`), including chronological event order, base/strata/fault/fold and surface parameters, tectonic-to-surface coupling schedule, grid dimensions and spacing (`nx, ny, nz`, `dx, dy, dz`), boundary conditions (`open` vs. `closed`), clipping/hole flags, and independent solid-volume mass-balance residuals.
4. **Optimizer**: Declare the optimized parameter vector and physical bounds, objective terms (with units and weights), priors/regularization, initialization and deterministic random seeds, evaluation budget and stopping criteria, exact solver commit SHA, and sensitivity or ensemble spread documenting non-uniqueness across candidate timelines.
5. **Held-out evidence**: Separate fitting inputs from evaluation targets using spatially or structurally independent hold-outs (such as held-out transects, drainage sub-basins, mapped contacts/orientations, or whole boreholes — not random nearby pixels sampled from the fitted DEM). Report metrics in unexaggerated physical units (elevation and contact residuals in `m`, slope/dip errors in `deg`, drainage/relief diagnostics, and cross-cutting topology checks) alongside simple baselines and negative or failure cases.
6. **Video**: Treat walkthrough and side-by-side replay videos as supplementary visual communication rather than standalone proof. Pair any published or reviewed capture with the tested commit SHA, runnable configuration/timeline manifest, explicit physical scale and vertical exaggeration factor, matched camera/cut conventions between target and simulation, stated scientific limits, and clean capture hygiene (no private file paths, desktop clutter, or third-party vendor assets).
