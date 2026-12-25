# `CP115-B R2 / ATT-115-B-R2` Engineering & Preregistration Design (`PERM_4A-0` — FSAL Strang Splitting + Deterministic Diffusion-Only OpenMP)

**Mandatory Scope, Immutability & Epistemic Banner:**
`PERM_4A-0 (CP115-B R2 / ATT-115-B-R2->C) — 0-PARAMETER FSAL STRANG SPLITTING + DETERMINISTIC DIFFUSION-ONLY OPENMP (ISOLATED space_lem_v2.cpp, B1 row_maxdz FIX) — AUTHORIZED UNDER CP115A-R3-PERM4A0-1 (OPTION 1: 4A-0 -> 4A-1 ONLY) — E0_LOCKED (8196430a...), space_lem.cpp (1239dfd5...) & R1 (4fc94c09...) 100% UNTOUCHED — SYNTHETIC NUMERICAL VERIFICATION SEPARATED FROM COAST RANGE DEV_ONLY`

## 1. Governance Anchor, R1 Audit Disposition & Strict Scope Isolation

- **Authorization Anchor:** Explicit scope authorization (`CP115A-R3-PERM4A0-1`, Option 1: `PERM_4A-0` then `PERM_4A-1` ONLY), anchored directly to `CP115A_R3_SEPARATE_PERM_SCOPE_PROPOSAL.md` (`46c55259…`, §2.2) and `CP115A_R3_INDEPENDENT_SCOPE_REVIEW.md` (`141c6a66…`).
- **Clean Sibling R2 Remediation of R1 Review (`4fc94c09…`):** R1 (`v10_5_cp115b_perm4a0_strang_omp/`) and its independent review `V105B_CP115B_INDEPENDENT_READINESS_REVIEW.md` (`4fc94c09…`, `HOLD_V105B_CP115B_READINESS`) are preserved **`100%` READ-ONLY and pinned** in `cp115b_r2_readiness_manifest.json` (`20` immutable pins total: `12` upstream + `8` R1 files). This sibling R2 package closes hard blocker **`B1`** and all `4` non-blocking notes **`N1–N4`**:
  - **`B1` (Closed — Zero-Overhead `Workspace::row_maxdz`):** Added dedicated `std::vector<double> row_maxdz` (resized in `Workspace::ensure_rows(ny)`) in `space_lem_v2.cpp` and replaced `ws.row_acc1[j]` in the Newton `cg_x` / `max_dz` loop with `ws.row_maxdz[j]`. Formally eliminates BOTH un-barriered read-after-write races on `ws.row_acc1` (under `is_linear == true` / `S_crit >= 1e4` AND under `iso_2d == false` / `diff_2d_iso == 0` where final X-face `nowait` previously overwrote `row_acc1` before sibling threads finished reading `max_dz`, causing divergent `break` and barrier deadlock). Verified across `5×` repeated `4T` and `8T` stress runs on `(diff_2d_iso=0, S_crit=0.89)`, `(diff_2d_iso=1, S_crit=1e5)`, and `(diff_2d_iso=0, S_crit=1e5)` with `0` deadlocks and `0.0 m` bit-exactness (`eta` and `H`).
  - **`N1` (Closed — Same-Thread-Count Speedup Lock):** `P0-G2` `_omp_block` now requires a **single** thread count `t in {4, 8}` (`pass_4t or pass_8t`) to simultaneously satisfy `diff_speedup >= 2.5x` AND `full_speedup >= 1.15x` (prohibiting cherry-picking `max` across different thread counts).
  - **`N2` (Closed — `None`-Safe Failure Paths):** Guarded `max_H_final_m` subtraction for `None`, added `_fmt_f(...)` `None`/non-finite-safe formatting across both PNG renderers, and added `failures.append(...)` in Phase 1C (`P0_G2_P4_SEQ` and `P0_G2_P4_CONC`).
  - **`N3` (Closed — Visual Aspect & Precision Polish):** `render_comparison_png` now plots `obs_dem` (`273×322` @ `25 m` = `8.05 × 6.825 km`) with exact physical extent `[0.0, 8.05, 0.0, 6.825]` and `aspect="equal"` (zero `1.18×` aspect distortion), and formats `strang_max_H_jump_m` to `:.3f`.
  - **`N4` (Closed — Strict `H` Snapshot Parity & Exact Modulo `calc_expected_snaps`):** `calc_expected_snaps(n_steps, stride)` implements `1 + (n_steps // stride) + (1 if n_steps % stride else 0)` matching `space_lem_v2.cpp`; ledger schema adds `snap_step0_H_diff_m` and `snap_terminal_H_diff_m` (`51` columns, zero RMSE/F1); `P0-G3` `snaps_ok` gates all four `eta`/`H` step-0 & terminal snapshot diffs `== 0.0 m`.
- **Strict Immutability & `PERM_4A-0` Scope:** `release_src/engine/space_lem.cpp` (`1239dfd5…`), `libspace_lem_1239dfd52731.dylib` (`8196430a…`), `att105d2_elder_creek_obsH_25m_frozen.npz` (`955ff7d6…`), all prior `CP108–CP115-A` directories, and all `8` R1 files remain `100%` untouched. Isolated `space_lem_v2.cpp` adds **zero new physical parameters** (no Voronoi yet, no `PERM_1..3`/`PERM_4A-2`/`PERM_4B`, zero network/downloads). Out-of-tree builder `build_space_lem_v2.py` compiles strictly to `$SPACE_LEM_V2_BUILD_DIR` (default `/tmp/space_lem_v2_r2_build/libspace_lem_v2_<sha12>.dylib`) with `-Wall -Wextra -Werror` so **zero compiled binaries** reside inside `v10_5_cp115b_r2_perm4a0_strang_omp/`.

## 2. Isolated Engine Architecture (`space_lem_v2.cpp`)

### 2.1 ABI-Safe Appended Struct Fields (`Zero Shift` of Legacy Fields)

| Struct | Legacy Layout (`space_lem.cpp`) | Appended `PERM_4A-0` Fields (Strictly at End) | Verified LP64 Size |
|---|---|---|---|
| `SimConfig` | `90` fields (`0..723 B`, `range_convex_shoulder` @ `720 B`) | `int32_t strang_split` (`@ 724 B`), `int32_t omp_threads` (`@ 728 B`) | **`736 B`** (`static_assert`) |
| `SimDiagnostics` | `14` fields (`0..99 B`, `ok` @ `96 B`) | `double wall_diff_s` (`@ 104 B`), `double wall_fluvial_s` (`@ 112 B`), `double wall_total_s` (`@ 120 B`) | **`128 B`** (`static_assert`) |

- `run_space_lem(...)` keeps its exact C ABI signature; `extern "C" void space_lem_v2_abi_info(int32_t* cfg_size, int32_t* diag_size, int32_t* omp_enabled)` lets Python strictly verify compiled sizes (`736`, `128`) and `_OPENMP` enablement (`1`) before any call.

### 2.2 Symmetric FSAL Strang Splitting (`strang_split == 1`, R3 §2.2 & `A3`)

- **Step 0:** `write_snapshot()` captures exact initial state `(R0, H0)` (`0.0 m` step-0 `eta` and `H` parity), followed by leading half-diffusion `D(dt/2)` (with `update_lithology_erodibility` when `cliff_diff_enable != 0`) and exact mass accounting.
- **Interior steps `step = 1..n_steps`:**
  1. First half tectonics `T(dt/2)` to `frac_mid = (step - 0.5) / n_steps`.
  2. Full fluvial SPACE 1.0 step `F(dt)` at midpoint tectonic state (timed into `wall_fluvial_s`).
  3. Second half tectonics `T(dt/2)` to `frac_end = step / n_steps` (telescoping identically to `U * T` at `step == n_steps`).
  4. **FSAL Diffusion Fusion:** On snapshot steps (`record_stride > 0 && (step % record_stride == 0 || step == n_steps)`) or final step (`step == n_steps`), executes trailing `D(dt/2)` -> mass accounting -> `write_snapshot()` -> (if `step < n_steps`, next leading `D(dt/2)`). On non-snapshot interior steps, fuses trailing `D(dt/2)` + next leading `D(dt/2)` into a single `D(dt)` call (`~1.0x` diffusion cost).
- **Explicit `H = 0` Clamp Disclosure (`A3`):** Formal `O(dt^2)` accuracy on `H` holds where `H_fluv > 0.5 * q_col * dt / (1 - phi)`; where bare-bedrock stripping hits `H = 0`, clamping retains a half-amplitude `O(dt^1)` residual while strictly conserving solid+pore mass (`cumulative_rel_mass_residual <= 1e-12`).

### 2.3 Deterministic Diffusion-Only OpenMP (`L1755–2030` Equivalent, R3 §2.2, `R2-B1` & `B1` Formal Race-Freedom)

- **Bit-Exact Legacy Lock (`strang_split == 0 && omp_threads <= 1`):** Dispatches to exact unmodified `step_hillslope_diffusion_legacy` (flat `0..N-1` dot products), guaranteeing **`0.000e+00 m` (`0` ULP)** parity vs immutable `E0_LOCKED` (`8196430a…`) even at `z = 600–800 m` where a single float64 ULP (`1.14e-13 m`) exceeds `1e-13 m`.
- **Single-Region Barrier-Minimized Deterministic OpenMP (`strang_split == 1` or `omp_threads >= 2`, `ny > 1`):**
  - Wraps the entire 2D Newton-Raphson + Jacobi-PCG + Armijo backtracking + final conservative `R/H` update inside **one** `#pragma omp parallel if(n_thr > 1) num_threads(n_thr)` region.
  - **Formal Disjoint-Buffer Barrier Separation:** Every row `j` owns its own writes (zero cross-row races, zero atomics, zero `#pragma omp reduction`). Six disjoint pre-allocated `ny`-length reduction buffers (`row_acc1..4`, `row_res2`, `row_maxdz`) guarantee `>= 1` intervening implicit `#pragma omp for` barrier between every read and subsequent write across ALL branches (`iso_2d in {false, true}`, `is_linear in {false, true}`, `res_norm2 <= res_abs_tol` early exit, `0` PCG iters, `pAp <= 1e-30` break, Armijo `0..8` iters, `nt -> nt+1` wrap-around, final `eval_diffusion` X-face `nowait` + Y-face barrier + `#pragma omp single nowait` + disjoint R/H `nowait`).
  - Each thread sums the small `ny`-element row buffers locally in fixed order `j = 0..ny-1` — eliminating all `#pragma omp single` barriers inside Newton/PCG while guaranteeing **`max|eta_omp - eta_1t| == 0.0 m`** and **`max|H_omp - H_1t| == 0.0 m`** across `1, 4, 8` threads!
- **Heterogeneous `10-core host (4P+6E)` Runtime Finding:** Setting `KMP_BLOCKTIME=1` (1 ms spin) in spawned child processes keeps internal PCG barrier latency sub-microsecond without thermal/power throttling during the single-threaded fluvial step. Peak isolated diffusion-kernel speedup occurs at **`omp_threads = 4`** (`~2.9–3.2x` matching the 4 homogeneous performance cores; `8` threads adds efficiency-core straggler wait at `~2.1–2.3x`). Both `4` and `8` threads are locked and benchmarked in `ATT-115-C` with `0.0 m` determinism verified on both, and `P0-G2` requires a single thread count `t in {4, 8}` to satisfy both `>= 2.5x` diff and `>= 1.15x` full-step speedup simultaneously.

## 3. Preregistered Bounded Offline Suite (`ATT-115-C`, `27` Calls, `0` Retries, `~38–42 min`)

| Group | Arms (`arm_id`) | Grid / Steps / Mode | Row Domain Label | Purpose & Binary Gate |
|---|---|---|---|---|
| `P0_G1_LEGACY` (`5` calls, `P=4` concurrent) | `P0-LEG-FS-P1`, `P0-LEG-NC1`, `P0-LEG-T1-P1`, `P0-LEG-T2-P1`, `P0-LEG-T2-J0` | Exact certified `CP111–CP114` configs (`strang=0, omp=1`) | `LEGACY_REGRESSION_LOCK` | **`P0-G1`:** `max\|eta_v2 - eta_E0\| <= 1e-13 m` and `max\|H_v2 - H_E0\| <= 1e-13 m` vs frozen certified terminal `.npz` files (`~6 min`). |
| `P0_G2_OMP_240` (`3` calls, seq `P=1`) | `P0-OMP-240-1T`, `P0-OMP-240-4T`, `P0-OMP-240-8T` | `240x240`, `8,000` steps (`dt=250 yr`, `T=2.0 Myr`), `strang=1` | `COAST_RANGE_DEV_ONLY` | **`P0-G2` (`240^2`):** `0.0 m` bit-exact (`4T, 8T` vs `1T`) + single `t in {4,8}` meeting `>= 2.5x` diff AND `>= 1.15x` full-step (`~15 min`). |
| `P0_G2_OMP_320` (`3` calls, seq `P=1`) | `P0-OMP-320-1T`, `P0-OMP-320-4T`, `P0-OMP-320-8T` | `320x320`, `2,000` steps (`dt=500 yr`, `T=1.0 Myr`), `strang=1` | `COAST_RANGE_DEV_ONLY` | **`P0-G2` (`320^2`):** `0.0 m` bit-exact (`4T, 8T` vs `1T`) + single `t in {4,8}` meeting `>= 2.5x` diff AND `>= 1.15x` full-step (`~7.5 min`). |
| `P0_G2_P4_SEQ/CONC` (`8` calls) | `P0-P4-SEQ-A..D`, `P0-P4-CONC-A..D` | `120x120`, `400` steps, `strang=1, omp=1` (`P=1` vs `P=4`) | `SYNTHETIC_NUMERICAL_VERIFICATION` | **`P0-G2` (`P=4`):** `0.0 m` concurrent vs sequential determinism + `>= 2.0x` suite speedup (`~0.3 min`). |
| `P0_G3_CONV_LT/STR` (`6` calls) | `P0-CONV-LT-500/250/125`, `P0-CONV-STR-500/250/125` | `32x32` smooth concave `H > 0` valley (`T=800 kyr`, `S_crit=0.89`) | `SYNTHETIC_NUMERICAL_VERIFICATION` | **`P0-G3a` (`NOT FIELD ERROR!`):** Richardson `p_eff(H>0.05 L2) >= 1.5` under FSAL Strang vs `O(dt^1)` Lie-Trotter (`~0.1 min`). |
| `P0_G3_COAST_RANGE` (`2` calls) | `P0-STR-T2-P1-SNAPS` (`stride=20 -> 401` snaps), `P0-STR-T2-P1-DT` (`16,000` steps, `dt=125 yr`) | `240x240`, `T=2.0 Myr`, `strang=1, omp=4` | `COAST_RANGE_DEV_ONLY` | **`P0-G3b`:** `cum_rel_mass <= 1e-12`, `0` steep spikes `> S_crit`, `401`-snap `0.0 m` parity (`eta` AND `H` at step 0 & terminal), `max_H` jump reduction `>= 1.5x` (`<= 0.3765 m` vs LT `0.5647 m`, logging `H_ch` & `mean_H`), `G3` drift `<= 2.5%` on `{s50, k_sn, p95-p05}` and `<= 5.0%` on all `6` metrics + full `DEV_ONLY` morphometrics vs `att105d2` (`~13 min`). |

## 4. Exact `2^4 = 16`-State MECE Decision Table

| MECE Branch | Verdict | Condition (`G0_BUILD_ABI, P0_G1, P0_G2, P0_G3`) | States (`16`) | Action |
|---|---|---|---:|---|
| `ABORT_BUILD_ABI_OR_NUMERIC_INVALIDITY` | `ABORTED_INVALID` | `not G0_BUILD_ABI` | `8` | Hard abort; inspect compile/ABI/runtime invalidity. |
| `V1_PERM4A0_STRANG_OMP_PASS` | `SUPPORTED` | `G0_BUILD_ABI and P0_G1 and P0_G2 and P0_G3` | `1` | Certify `PERM_4A-0` (`space_lem_v2.cpp`) and advance to `PERM_4A-1` (Poisson-disk Voronoi–Delaunay FV). |
| `V2_PARTIAL_STRANG_OR_OMP_DEFICIT` | `PARTIAL_FAIL` | `G0_BUILD_ABI and P0_G1 and (P0_G2 != P0_G3)` | `2` | Hold `PERM_4A-1`; diagnose isolated OpenMP or FSAL Strang deficit. |
| `V3_LEGACY_REGRESSION_OR_FULL_FAIL` | `FALSIFIED` | `G0_BUILD_ABI and ((not P0_G1) or (not P0_G2 and not P0_G3))` | `5` | Hard stop; resolve legacy regression or dual failure. |

## 5. Outputs, Causal Isolation & Fail-Closed R2 Review Guard

- **Expected Outputs (Created ONLY during authorized `ATT-115-C` `execute`):** `results/cp115b_r2_perm4a0_ledger.csv` (`27` rows, `51` cols, `0` RMSE/F1 columns, explicit `row_domain` separation), `results/cp115b_r2_failures.csv`, `results/cp115b_r2_run_summary.json`, `results/cp115b_r2_t2p1_strang_vs_e0_vs_elder_creek.png`, `results/cp115b_r2_perm4a0_numerical_and_speedup_summary.png`, and 3 compact terminal `.npz` files (`< 30 MiB` total `<< 100 MiB` cap).
- **Fail-Closed R2 Review Guard:** `execute` refuses unless `results/` is absent, `--require-manifest-sha256` matches `cp115b_r2_readiness_manifest.json` + all `6` R2 package files + all `20` immutable pins (`12` upstream + `8` R1 files), and `--require-review-sha256` matches `V105B_R2_CP115B_INDEPENDENT_READINESS_REVIEW.md` containing strictly one standalone `VERDICT: CLEAR_V105B_R2_CP115B_READY_FOR_LIMITED_RUN` (rejecting `VERDICT: HOLD_V105B_R2_CP115B_READINESS` and all `16` prior verdict tokens including R1's tokens).
- **Causal Firewall:** Single `ctypes.CDLL` strictly inside `_solver_child_main`; `np.load` strictly inside `_load_frozen_posthoc_assets_readonly` (called strictly in Phase 2 AFTER all `27` solver calls exit); zero predecessor imports (including R1); zero privacy/denylist hits.
