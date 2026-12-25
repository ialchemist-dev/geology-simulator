# `CP116-B / ATT-116-B` Engineering & Preregistration Design (`PERM_4A-1` — Standalone C++17 Voronoi–Delaunay Finite-Volume Engine)

**Mandatory Scope, Immutability & Epistemic Banner:**
`PERM_4A-1 (CP116-B / ATT-116-B->C) — 0-PARAMETER STANDALONE VORONOI-DELAUNAY FV SPACE 1.0 + ROERING ENGINE (ISOLATED space_lem_v2_fv.cpp, FSAL STRANG + RACE-FREE OPENMP) — AUTHORIZED UNDER CP115A-R3-PERM4A0-1 (OPTION 1: 4A-0 -> 4A-1 ONLY) — E0_LOCKED (8196430a...) & space_lem.cpp (1239dfd5...) 100% UNTOUCHED — SYNTHETIC_VERIFICATION_V1_V2 SEPARATED FROM COAST_RANGE_J0_DEV_ONLY — G5 STRICTLY DIAGNOSTIC (R3 B2 DECOUPLED)`

## 1. Governance Anchor & Strict Scope Isolation

- **Authorization Anchor:** Explicit separate-permission scope authorization (`CP115A-R3-PERM4A0-1`, Option 1: `PERM_4A-0` then `PERM_4A-1` ONLY), anchored directly to:
  - `CP115A_R3_SEPARATE_PERM_SCOPE_PROPOSAL.md` (`46c55259…`, §2.3),
  - `CP115A_R3_INDEPENDENT_SCOPE_REVIEW.md` (`141c6a66…`), and
  - Verified architecture blueprint `v10_6_cp116a_perm4a1_voronoi_design/CP116A_PERM4A1_VORONOI_FV_ARCHITECTURE.md` (`e30ec559…`).
- **Strict Immutability & `0` New Physical Parameters:** `release_src/engine/space_lem.cpp` (`1239dfd5…`), `libspace_lem_1239dfd52731.dylib` (`8196430a…`), `att105d2_elder_creek_obsH_25m_frozen.npz` (`955ff7d6…`), `v10_5_cp115b_r2_perm4a0_strang_omp/`, `v10_6_cp116a_perm4a1_voronoi_design/`, and all prior `CP108–CP115` records remain **`100%` untouched** (`10` immutable upstream pins verified before every readiness check and execution). Isolated `space_lem_v2_fv.cpp` discretizes the **exact same SPACE 1.0 + Roering nonlinear diffusion PDE** as `E0_LOCKED` with **`0` new physical parameters**, **`0` external C++ libraries** (zero CGAL/Qhull/Eigen/Boost, standard C++17 STL + `libomp` only), and **`0` network/downloads**.
- **Out-of-Tree Zero-Warning Compilation:** `build_space_lem_v2_fv.py` compiles `space_lem_v2_fv.cpp` strictly out-of-tree into `$SPACE_LEM_V2_FV_BUILD_DIR` (default `/tmp/space_lem_v2_fv_build/libspace_lem_v2_fv_<sha12>.dylib`) with `-O3 -std=c++17 -Wall -Wextra -Werror -fno-math-errno -fno-fast-math -shared -fPIC -Xpreprocessor -fopenmp ...` (mandatory `-fno-fast-math` preserves IEEE-754 Shewchuk exact predicates and bit-exact fixed-block OpenMP reductions). Zero compiled binaries or `__pycache__`/`.pyc` files reside in the package directory.

## 2. Standalone C++17 Engine Architecture (`space_lem_v2_fv.cpp`)

### 2.1 Verified Algorithmic Safeguards (`e30ec559…`)

1. **Exact Adaptive Shewchuk Predicates (`orient2d`, `incircle`):** IEEE-754 `two_sum` / `two_diff` / `std::fma` `two_prod` + zero-heap-allocation stack expansion fallback (`double[384]`), compiled strictly under `-fno-fast-math`.
2. **Deterministic `splitmix64` Bridson Poisson-Disk + `2` Lloyd Centroidal Relaxation Passes:**
   - Default `r_min = 0.80 * h` (validated `[0.70, 0.88] * h`, exceeding the `R3` `N3` floor `>= 0.70 * h` and the Gabriel boundary non-encroachment threshold `h / sqrt(2) = 0.7071 * h`).
   - Supports all `3` R3 geometries cleanly:
     - `fv_domain_shape = 0`: Rectangle `[0, (nx-1)*dx] x [0, (ny-1)*dy]` with perimeter boundary nodes pinned at exact raster perimeter coordinates (guarantees `0.000e+00 m` Dirichlet outer-ring error!).
     - `fv_domain_shape = 1`: Circular Dirichlet disk `x^2 + y^2 <= R^2` with `M = max(16, round(2*pi*R / h))` uniform rim nodes starting at random `theta_0`, plus exact circular-arc clipping (`sum(A_i) == pi * R^2` to `~1e-15`).
     - `fv_domain_shape = 2`: 1D strip `[0, Lx] x [0, W]` with ONLY Dirichlet outlet `x = 0` pinned and unpinned full-area zero-flux Neumann walls (`y = 0, W, x = Lx`), eliminating the half-area wall ridge.
3. **Morton-Sorted Walking Bowyer–Watson Delaunay (`O(N log N)`):** 32-bit Z-order sort, asymmetric super-triangle, visibility walk (`~2.6` hops avg), edge-landing cavity guard, and **`O(1)` `nb_slot` twin recording BEFORE freeing cavity triangles** (eliminating free-list aliasing completely). Asserts CCW orientation and exact Euler characteristic `N - E_del + F_del == 1`.
4. **Exact Clipped Voronoi Dual (`A_i`, `L_ij >= 0`, `L_ij == L_ji`):** Local shifted-coordinate Sutherland–Hodgman half-plane clipping against Delaunay bisectors (+ exact quadratic-root circular-arc clipping on `shape = 1`), defensive symmetrization `L_sym = max(0, 0.5*(L_uv + L_vu))`, guaranteeing `|sum(A_i) - Area_exact| / Area_exact <= 1e-12`, `0` negative `L_ij`, and `0` active obtuse circumcenters outside `Omega`.
5. **Exact Finite-Volume SPACE 1.0:** Barnes Priority-Flood on Voronoi CSR, ascending topological DAG sort, contour-length-weighted MFD `w_ij ~ L_ij * (s_ij / s_max)^p_local`, **clamped receiver-centroid vector slope distance `L_eff[u] = max(0.5 * L_scalar, |sum w_uv (p_v - p_u)|)`** (exact planar ramp slope consistency!), multi-pass implicit Gauss–Seidel + verbatim `solve_shobe_H_ode`, and exact arbitrary-`A_i` solid+pore mass closure (`cumulative_rel_mass_residual <= 1e-12`).
6. **Conservative FV Roering Diffusion & Race-Free Fixed-Block OpenMP:**
   - Precomputes exact first-order-consistent `2x2` inverse WLS Green–Gauss metric `G_u^{-1}` at `t = 0` for `s_perp`.
   - Assembles exact conservative undirected-edge fluxes `q_val * L_e * dt` (`0.92 * S_crit` `C^1` tangent regularization) and lagged-`s_perp` SPD M-matrix Jacobian solved via Jacobi-PCG + `8`-step Armijo backtracking.
   - **Formal Race-Free Fixed-Block OpenMP (`kOmpBlocks = 256`):** Uses **`7` strictly disjoint fixed-size reduction arrays (`blk_res2`, `blk_rz`, `blk_r2`, `blk_pAp`, `blk_maxdz`, `blk_out`, `blk_flux`)** inside one parallel region; every shared buffer has `>= 1` intervening implicit OpenMP barrier between every read and subsequent write across ALL branches (`diff_2d_iso in {0, 1}`, `S_crit in {0.89, 1e5}`, early exit, `0`-PCG, Armijo, wrap-around), guaranteeing **`0` deadlocks** and **`0.0 m` bit-exactness across `1T / 4T / 8T`**.
7. **FSAL Strang Splitting & `O(N)` Spatial-Bucket Barycentric Projection:** Symmetric FSAL Strang splitting (`D(dt/2)` + fused `D(dt)` + exact pre-`D(dt/2)` step-0 and terminal snapshot projection onto the `nx x ny` raster). Sub-`1e-12` barycentric weights are snapped to `0.0` so Dirichlet outer-ring pixels evaluate to exact `0.000e+00 m`. Exported read-only geometry helper `fv_project_init_grid` enables exact `0.0 m` falsifiable step-0 snapshot parity verification.

### 2.2 Exact Verified 4-Struct C ABI (`static_assert` + `space_lem_v2_fv_abi_info`)

| Struct | LP64 Size | Fields | Key Invariant |
|---|---:|---:|---|
| `SimConfig` | **`736 B`** | `92` | Zero shift of all `90` legacy `space_lem.cpp` fields (`0..723 B`) + `strang_split` (`724 B`) + `omp_threads` (`728 B`) |
| `FVConfig` | **`40 B`** | `8` | `fv_domain_shape, fv_mesh_seed, fv_lloyd_iters, fv_strang_split, fv_n_threads, fv_reserved, fv_r_min_frac, fv_disk_radius_m` |
| `SimDiagnostics` | **`128 B`** | `17` | Zero shift of all `14` legacy `space_lem.cpp` fields (`0..99 B`) + `wall_diff_s, wall_fluvial_s, wall_total_s` |
| `FVDiagnostics` | **`96 B`** | `16` | `n_nodes, n_boundary_nodes, n_tris, n_undirected_edges, n_neg_L_edges, n_obtuse_outside, n_missed_pixels, euler_chi, area_exact_m2, area_sum_m2, area_rel_err, min_d_ij_m, max_L_asym_m, dual_azim_ratio_045, wall_mesh_s, wall_proj_s` |

## 3. Preregistered `ATT-116-C` Suite (`20` Calls, `0` Retries, `~22–28 min` at `P = 4`)

| Stage / Group | Arms (`20` Calls Total) | `row_domain` | Binary Pass/Fail Gate (`R3` §2.3 & `CP116A` §4.1) |
|---|---|---|---|
| **`V1`** (`6` calls) | `V1-AZ-000`, `015`, `022P5`, `030`, `045`, `067P5` (`R = 1,200 m` disk, `seed = 101`) | `SYNTHETIC_VERIFICATION_V1_V2` | `Q_span <= 1.0%`, `Er_span <= 1.0%`, `dual_azim_ratio_045 <= 1.05` (`< 1 s`) |
| **`V2a`** (`1` call) | `V2A-ROERING-CONE` (`R = 1,000 m, U = 3e-5, D = 0.026, S_c = 0.89, T = 40 Myr`) | `SYNTHETIC_VERIFICATION_V1_V2` | Radial RMS `<= 1.0%` vs exact 1D radial Roering ODE, azimuthal std `<= 2.0%`, `cum_mass_res <= 1e-12` (`~2 s`) |
| **`V2b`** (`2` calls) | `V2B-STRIP-COUPLED` (`1000 x 200 m, D = 1.5`), `V2B-STRIP-PURE-SPACE` (`D = 0.0`) | `SYNTHETIC_VERIFICATION_V1_V2` | Width-avg RMS `<= 1.0%` vs 1D coupled SPACE+Roering reference AND pure-SPACE `H_eq = 0.29389 m` RMS `<= 1.0%`, `cum_mass_res <= 1e-12` (`~2 s`) |
| **`V2c`** (`1` call, `P = 4`) | `V2C-DISK-RMID` (`R = 3,000 m, R_MID, J = 0.0, Pe = 5,078, s_1, 8,000 steps`) | `SYNTHETIC_VERIFICATION_V1_V2` | Inscribed `168x168` square `E_grid_iso <= 1.15`, `cum_mass_res <= 1e-12`, `0` steep spikes `> S_crit` (`~6–8 min`) |
| **`V3` OpenMP** (`2` calls) | `FV-OMP-1T`, `FV-OMP-4T` (`240x240, 200 steps`) | `SYNTHETIC_VERIFICATION_V1_V2` | `max|eta_4T - eta_1T| == 0.0 m`, `max|H_4T - H_1T| == 0.0 m` (`~20 s`) |
| **`V3` + `V4` Coast Range `J = 0.0`** (`8` calls, `P = 4`) | `FV-P1` (`s_1, seed=1001, stride=20 -> 401 snaps`), `FV-P2` (`s_2, 1002`), `FV-P3` (`s_3, 1003`), `FV-P1-DT` (`dt=125 yr, 16k steps`), `FV-NC-U0`, `FV-NC-DLOW`, `FV-KLO`, `FV-KHI` | `COAST_RANGE_J0_DEV_ONLY` | **`V3`:** `G1` (`mass <= 1e-12`, `0` steep spikes, `0.0 m` ring, `401` snaps `0.0 m` step-0/term `eta` & `H`), `G3` (`<= 2.5%` core-3, `<= 5.0%` all-6, self-`W1 <= 0.03`), `G4` (`3`-seed `CV <= 10%`, `RMS >= 30 m`, `n_emergent_ge2 >= 2`), `G6` (`NC-U0` & `NC-DLOW` rejected). **`V4` (Decisive `G2`):** **`E_grid_iso <= 1.25` across `3/3` seeds (`FV-P1..P3`) on BOTH full interior AND `160x160` central crop**, `flute_4_8 <= 2.0`, `beta_2D in [2.8, 4.6]`. **`G5`:** Logged strictly as `NON_GATING_G5_DIAGNOSTIC_DEV_ONLY` (`R3` `B2` decoupled!). |

## 4. Exact `2^5 = 32`-State MECE Decision Table

| MECE Branch | Verdict | Condition (`G0, V1_V2AB, V2C, V3, V4`) | States (`32`) | Action |
|---|---|---|---:|---|
| `ABORT_MESH_ABI_OR_NUMERIC_INVALIDITY` | `ABORTED_INVALID` | `not G0` | `16` | Hard abort; inspect mesh, build, ABI, or non-finite runtime failure. |
| `V1_PERM4A1_VORONOI_ISOTROPY_PASS` | `SUPPORTED` | `G0 and V1_V2AB and V2C and V3 and V4` | `1` | Certify `PERM_4A-1` (`G2` uniform-rock isotropy closed!); inspect non-gating `G5` diagnostics to decide `PERM_1..3` vs conditional `PERM_4A-2`. |
| `V2_PARTIAL_ISOTROPY_SPLIT` | `PARTIAL_FAIL` | `G0 and V1_V2AB and V3 and (V2C != V4)` | `2` | Diagnose disk-vs-square isotropy discrepancy before advancing. |
| `V3_ISOTROPY_PASS_HYGIENE_DEFICIT` | `PARTIAL_FAIL` | `G0 and V1_V2AB and (not V3) and V2C and V4` | `1` | Isotropy succeeded; isolate numerical hygiene (`G1/G3/G4/G6`) gap. |
| `V4_SYNTHETIC_OR_ISOTROPY_FALSIFIED` | `FALSIFIED` | Remaining `G0 == True` states | `12` | Hard stop; resolve synthetic operator error or residual grid-locking failure. |

## 5. Outputs, Disk Cap (`<= 450 MiB`), Causal Firewall & Fail-Closed Review Guard

- **Expected Outputs (Created ONLY during authorized `ATT-116-C` `execute`):**
  - `results/cp116b_perm4a1_voronoi_fv_ledger.csv` (`20` rows, `78` cols, `0` RMSE/F1 columns, explicit `row_domain` separation),
  - `results/cp116b_failures.csv`, `results/cp116b_run_summary.json`,
  - `results/cp116b_arm13_FV-P1_401snaps.npz` (`~245 MiB`, `401` projected `240x240` snapshots for potential genuine isotropic 3D formation video!),
  - `9` compact terminal `.npz` files (`~9 MiB`),
  - `results/cp116b_fvp1_vs_e0_j0_vs_elder_creek.png` (`2x3`, exact physical extents `aspect="equal"` including `[0, 8.05, 0, 6.825]` km for Elder Creek 3DEP),
  - `results/cp116b_perm4a1_v1_v4_verification_summary.png` (`2x2`, strict visual separation between synthetic `V1–V2` and `COAST_RANGE_J0_DEV_ONLY` `V3–V4`).
  - Total disk footprint: `~260 MiB` (`<< 450 MiB` hard cap).
- **Fail-Closed Review Guard:** `execute` refuses unless `results/` is absent, `--require-manifest-sha256` matches `cp116b_readiness_manifest.json` + all `6` package files + all `10` immutable upstream pins, and `--require-review-sha256` matches `V106B_CP116B_INDEPENDENT_READINESS_REVIEW.md` containing strictly one standalone `VERDICT: CLEAR_V106B_CP116B_READY_FOR_LIMITED_RUN` (rejecting `VERDICT: HOLD_V106B_CP116B_READINESS` and all `18` prior verdict tokens).
- **Causal Firewall:** Single `ctypes.CDLL` strictly inside `_solver_child_main`; `np.load` strictly inside `_load_frozen_posthoc_assets_readonly` (called strictly in Phase 2 AFTER all `20` solver calls exit); zero predecessor imports; zero privacy/denylist hits.
