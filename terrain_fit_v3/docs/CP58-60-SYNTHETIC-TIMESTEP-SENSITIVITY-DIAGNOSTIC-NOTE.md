# Public Scientific Diagnostic Note — Synthetic 1D Convergence vs. 2D Bulk Time-Step Non-Convergence (`v5.6`–`v5.7`, CP58–60)

- **Experiments & Independent Audits Date (UTC):** `2026-12-13` *(CP58 pre-fit hard stop & rejection audit, CP59 isolated contract-verified runner repair, CP60 immutable `v5.7` Rev 2 forward-only time-step sensitivity execution & certification, and this public diagnostic note were all completed on `2026-12-13 UTC`)*
- **Target Documentation Path (Staged Directly Atop `1dd85f3c2858f88294d01d09815a186e03d6ad18`):** `terrain_fit_v3/docs/CP58-60-SYNTHETIC-TIMESTEP-SENSITIVITY-DIAGNOSTIC-NOTE.md`
- **Epistemic Scope Label:** **`SYNTHETIC_NUMERICAL_TIMESTEP_DIAGNOSTIC_ONLY`** *(strictly synthetic forward-only numerical convergence diagnostic; zero inverse fitting, zero field calibration, zero replay claims)*
- **Binding Independent Audit Verdicts:**
  - **CP58 (`v5.6 Path C3` Pre-Fit Run — Preserved Rejected):** **`REJECTED_V56_PATH_C3_RUN_INVALIDATED_BY_CTYPES_ARG_SHIFT_AND_PREFLIGHT_SCHEMA_BUGS__HOLD_CP58_PUBLIC_NOTE`**
  - **CP59 (`v5.6` Isolated Runner Repair — Contract-Tested Only, Not Rerun):** **`APPROVE_V56_R2_RUNNER_CONTRACT_REPAIR`**
  - **CP60 (`v5.7` Rev 2 Time-Step Sensitivity Decomposition — Single Certified Run):** **`CERTIFIED_V57_R2_EXECUTION_AND_GENUINE_2D_BULK_NONCONVERGENCE_FINDING`** -> Protocol Priority 2 Verdict: **`GENUINE_OPERATOR_SPLITTING_DEFECT` (`SUBCODE_2D_BULK_NONCONVERGENT`)**
- **Strict Purity & Preservation Accounting:** CP60 executed **exactly `39 / 39` declared forward calls** (`35.57 s <= 180 s`, `0` optimizer calls, `0` C++ rebuilds, `0` retuning/reruns, `0` external downloads) directly on unchanged immutable `E0_LOCKED` (`8196430a...`) and isolated `E1_EXP_N5` (`9ee8b4bd...`). Both `2D` and `Path C3` hard stops remain upheld; all prior real-site holds (`CASE_A`–`CASE_D`, Mount Hillers `v4.21` Gate 0 STOP, permanently spent `CASE_F` Notch Peak, `SYN_4`, `v4.16`, `v4.18`, `Path B1-M0` flume metadata hard stop, isolated UI `v4_23`), locked baselines, and `main` remain untouched.

> **MANDATORY SCOPE & UNPROVEN-CAUSE DISCLOSURE (NOT ROOT-CAUSE PROOF, FIELD VALIDATION, OR REPLAY):**
> Results below apply **strictly** to locked synthetic 1D and 2D fixtures on unchanged binaries (`E0_LOCKED` and `E1_EXP_N5`). While CP60 rigorously establishes first-order $O(\Delta t)$ convergence in 1D and in 2D pure nonlinear diffusion versus pointwise and distributional non-convergence in coupled 2D fluvial-hillslope evolution, **specific mechanistic root causes of the 2D failure (e.g., 2D routing-topology updates vs. 2D operator ordering / time discretization vs. coupled interaction) remain UNPROVEN hypotheses** awaiting a dedicated synthetic discriminator. Nothing herein implies field validation, real-terrain calibration, engine promotion, or replay acceptance.

---

## 1. Chronology From Rejected `Path C3` Pre-Fit Run (`CP58`) to Certified `v5.7` Rev 2 Decomposition (`CP60`)

1. **`Path B1-M0` Hard Stop & `Path C3` Preregistration (`CP57`):** Metadata-only qualification of a public laboratory flume record (`Zenodo 6890372`, CC BY 4.0) halted at a verified metadata blocker (`0` archive bytes downloaded). Effort routed to a strictly synthetic cross-resolution `Path C3` design (`40 m` target -> `80 m` recovery).
2. **`CP58` Pre-Fit Rejection (`0` Optimizer Calls; Invalid Output Not Used as Evidence):** The single `v5.6 Path C3` run halted at pre-fit gate `C3-G0` (`0` TRF calls, `0` C++ rebuilds). Fresh non-author review caught `4` blocking runner/interface defects (`R1` off-by-one `ctypes` argument shift discarding initial bedrock `z0_analytic`, `R2` tautological `v5.4` parity check, `R3` invalid preflight schema wrapper, `R4` visual colorbar overlap, plus minor `R5`), invalidating the CP58 outputs and holding any CP58 public note. Read-only inspection simultaneously flagged large `40 m` `dt`-halving discrepancies on the uncorrupted double-Gaussian massif.
3. **`CP59` Isolated Contract Repair & `v5.7` Design (`0` Real Solver Calls):** Preserving all CP58 artifacts byte-for-byte, `R1–R5` were repaired in an isolated copy and verified exclusively via `7 / 7` zero-solver-call mocked-ABI/schema/plot contract tests (`ctypes.CDLL` blocked; **not rerun**). A parallel forward-only `v5.7` time-step sensitivity decomposition was drafted, audited, and refined to immutable Rev 2 (`V57-D1`–`V57-D4`: exact `39`-call cap, explicit `K_s_E1 = c_80 * K_s_base`, `100%`-coverage `21`-ring radial profile & robust quantile relief `R_98 = Q_99 - Q_01`, `8`-item lock parity & `2 × 4` figure spec).
4. **`CP60` Single Certified Forward-Only Run (`39 / 39` Calls, `35.57 s`):** Following fresh pre-execution sign-off (`LOCK_APPROVED_FOR_V57_R2_EXECUTION`), `v5.7` Rev 2 executed **once** (`2` `80 m` `v5.4` parity + `5` `NC2` pure-diffusion + `10` `T1a` 1D exact-reference + `12` `T1b` 1D coupled + `8` `T2` 2D coupled + `2` `+1 ULP K_r` perturbation calls = **`39`**) with verified `11 / 11` startup and shutdown cryptographic lock checks.

---

## 2. Certified Quantitative Evidence: Clean `1D` & `2D` Pure-Diffusion Convergence vs. Coupled `2D` Failure

### 2.1 Infrastructure, `v5.4` Parity & `NC2` Pure 2D Nonlinear-Diffusion Control (`G_INFRA = PASS`)

- **Non-Tautological `2`-Run `v5.4` `80 m` Parity (`E0_LOCKED` at `theta_true` & saved `Arm 3 best_start`):** Exact **`0.0` (`0.000e+00`)** max absolute difference across all `5 / 5` checked metrics (`holdout_zT = 0.289879 m`, `holdout_z05T = 0.234831 m`, `full_interior_zT = 0.313882 m`, `full_interior_z05T = 0.298379 m`, `qs_rel_rmse = 0.002806`; tolerance `<= 1.0e-10`).
- **`NC2` `40 m` 2D Pure Nonlinear Roering Diffusion (`K_r = K_s = 0`, `D_hill = 0.11`, `n ∈ {10, 20, 40, 80}`):** Strictly monotone first-order $O(\Delta t)$ halving on coarsened `40 -> 80 m` `FULL_INTERIOR` (`0.1736 -> 0.0873 -> 0.0437 m` at `z(0.5T)`; `0.1029 -> 0.0515 -> 0.0258 m` at `z(T)`, consecutive ratios `0.500–0.503`, well under `0.50 / 0.25 / 0.15 m` ceilings) and exact **`0.0 m`** difference `E1_EXP_N5 == E0_LOCKED` at `n = 10`.
- **Global Numerical Safety (`39 / 39` Runs):** `0` NaN/Inf, max step relative mass residual `2.202e-12 <= 1e-11`, max cumulative relative mass residual `1.575e-13 <= 1e-11`, max slope `0.6049` (C++) / `0.6089` (central-diff) `< 0.765 = 0.85 S_crit`.

### 2.2 Non-Branching `1D` References (`G_T1 = PASS` on Both Immutable Binaries)

Executed natively in `space_lem.cpp` `128 × 1` (`dx = dy = 40.0 m`, `outlet_mask = 1`, `8 × 0.125 Ma` epochs, `U_1 = 3.6e-4 -> U_2 = 9.0e-5 m/yr`), with `E1_EXP_N5` scaled explicitly via `K_r_E1 = c_80 * K_r_base` and `K_s_E1 = c_80 * K_s_base` (`c_80 = sqrt(1.6)`):

| Experiment & Engine | Finest Elevation Error (`z(0.5T)` / `z(T)`) | Asymptotic Order `p_obs` (Ceiling) | Alluvium `dH` / Flux `q_s` Rel-RMSE | Gate |
|---|---|---|---|:---:|
| **`T1a` `E0_LOCKED`** (`1D` vs exact `expm`, `n=10..160`) | `e(160) = 0.1395 / 0.1665 m` (`<= 0.25 m`) | `0.963–0.983` (`[0.80, 1.25]`) | `H = 0`; `q_s = 0.143%` (`<= 0.5%`) | **PASS** |
| **`T1a` `E1_EXP_N5`** (`1D` vs exact `expm`, `n=10..160`) | `e(160) = 0.1428 / 0.1214 m` (`<= 0.25 m`) | `0.956–0.976` (`[0.80, 1.25]`) | `H = 0`; `q_s = 0.144%` (`<= 0.5%`) | **PASS** |
| **`T1b` `E0_LOCKED`** (`1D` coupled `SPACE + Roering`, `n=10..320`) | `d(80,160) = 0.0829 / 0.0649 m` (`<= 0.50`); `d(160,320) = 0.0406 / 0.0334 m` (`<= 0.25`) | `0.959 / 0.976` (`[0.75, 1.35]`) | `dH = 0.0051 / 0.0016 m` (`<= 0.02`); `q_s = 0.103%` | **PASS** |
| **`T1b` `E1_EXP_N5`** (`1D` coupled `SPACE + Roering`, `n=10..320`) | `d(80,160) = 0.0694 / 0.0487 m` (`<= 0.50`); `d(160,320) = 0.0352 / 0.0249 m` (`<= 0.25`) | `0.959 / 0.955` (`[0.75, 1.35]`) | `dH = 0.0036 / 0.0030 m` (`<= 0.02`); `q_s = 0.088%` | **PASS** |

*Both `T1a` and `T1b` real C++ outputs matched independent pure-Python reference implementations to `6` significant digits across every ladder rung.*

### 2.3 Matched `40 m` Coupled `2D` Decomposition (`G_T2_PW = FAIL` & `G_T2_DIST = FAIL`) and Fixed-`dt` `+1 ULP` Probe

On the `128 × 128` (`dx = 40.0 m`, `BC_OPEN4`, `routing_mode = 2`, `mfd_p = 1.8`, `space_gs_iters = 6`) double-Gaussian massif (`z0_analytic`) across `n ∈ {10, 20, 40, 80}` (`dt = 12,500 -> 1,562.5 yr`):

| Engine & Epoch | Coarsened `RMSE_pw` (`10,20` -> `20,40` -> `40,80`) | `G_T2_PW` (`<= 1.0 m`, mono) | `40 vs 80` Passing `G_T2_DIST` Metrics (`mean_z`, `R_98`, `q_s`) | `40 vs 80` Failing `G_T2_DIST` Morphological Metrics | `G_T2_DIST` |
|---|---|:---:|---|---|:---:|
| **`E0_LOCKED` `z(0.5T)`** | `15.43 -> 18.55 -> 13.63 m` (ratio `0.735`) | **FAIL** | `mean_z +1.39 m (1.18%)`, `R_98 0.19%`, `q_s 1.49%` (`hypso_L1 0.0076`, `hypso_z 1.81 m`) | `slope_PDF_L1 = 0.1171` (`> 0.050`), `radial_RMSE = 2.808 m` (`> 2.0 m`) | **FAIL** |
| **`E0_LOCKED` `z(T)`** | `8.59 -> 12.91 -> 9.19 m` (ratio `0.712`) | **FAIL** | `mean_z +1.19 m (2.36%)`, `R_98 0.98%`, `q_s 1.49%` (`hypso_L1 0.0075`) | `slope_PDF_L1 = 0.1088` (`> 0.050`), `radial_RMSE = 2.419 m` (`> 2.0 m`), `hypso_z = 2.017 m` (`> 2.0 m`) | **FAIL** |
| **`E1_EXP_N5` `z(0.5T)`** | `14.89 -> 17.41 -> 12.60 m` (ratio `0.724`) | **FAIL** | `mean_z +1.21 m (1.36%)`, `R_98 0.53%`, `q_s 1.46%` (`hypso_L1 0.0095`, `hypso_z 1.66 m`) | `slope_PDF_L1 = 0.0874` (`> 0.050`), `radial_RMSE = 3.267 m` (`> 2.0 m`) | **FAIL** |
| **`E1_EXP_N5` `z(T)`** | `5.72 -> 7.95 -> 5.57 m` (ratio `0.701`) | **FAIL** | `mean_z +0.47 m (1.55%)`, `R_98 1.04%`, `q_s 1.46%` (`hypso_z 0.86 m`, `radial 1.72 m`) | `slope_PDF_L1 = 0.0583` (`> 0.050`), `hypso_L1_20q = 0.0283` (`> 0.015`) | **FAIL** |

- **Additional Ladder Behavior:** Across `n = 20 -> 40 -> 80`, domain-mean elevation shifted systematically upward (`E0 z(T)`: `47.80 -> 49.36 -> 50.55 m`; `E1 z(T)`: `29.19 -> 29.86 -> 30.33 m`), `R_98` at `z(T)` jumped upward across `20 -> 40` by `8.50%` (`E0`: `115.35 -> 126.06 m`) and `8.98%` (`E1`: `58.57 -> 64.35 m`, relative to `R_98(40)` per the protocol denominator; raw `max - min` shifts `13.54%` / `16.53%`), and `22.9%–51.9%` of coarsened interior cells still shifted by `>= 5 m` on `(40 vs 80)`.
- **Companion Fixed-`dt` `+1 ULP K_r` Probe (`E0_LOCKED`, `delta K_r = 3.39e-21`, Non-Gating):** Coarsened `RMSE_pw = 6.11e-10 m` (`z(0.5T)`) / `1.74e-10 m` (`z(T)`) at `n = 10` and `9.58e-10 m` / `7.67e-10 m` at `n = 40`, with `slope_PDF_L1 = 0.0` and `f_dipole_5m = 0.0`.
- **Direct Visual Audit:** Independent inspection of the `2 × 4` summary figure (`n_tightbbox_overlaps = 0`, `100%` numerical parity with JSON) confirmed visually distinguishable 1D $O(\Delta t)$ scaling versus 2D pointwise dipole residuals and failing distributional ratio bars *(noting one minor non-blocking cosmetic legend overlap with the leftmost marker in panel `P2` without obscuring curves or printed values)*.

---

## 3. What Is Established vs. Unproven Root-Cause Hypotheses & Hard-Stop Governance

1. **Established (Strictly on Tested Synthetic Fixtures):**
   - Non-branching 1D `SPACE 1.0` (detachment-limited and coupled with Roering diffusion) and 2D pure nonlinear Roering diffusion (`K_r = K_s = 0`) both converge cleanly at first order $O(\Delta t)$ with tight mass conservation (`<= 2.20e-12`).
   - Fixed-`dt` floating-point sensitivity (`+1 ULP K_r`) stays `< 1e-9 m` on `E0_LOCKED` at `n ∈ {10, 40}`, ruling out fixed-`dt` machine-precision chaos as the explanation for the `5.57–18.55 m` `dt`-halving discrepancies on this massif.
   - Coupled 2D evolution at `40 m` fails both pointwise and distributional (`slope_PDF_L1`, `radial_prof_RMSE`, `hypso_z_RMSE`, `hypso_L1_20q`) convergence gates across all `4 / 4` engine-epoch pairs, falsifying the hypothesis that 2D `dt`-sensitivity is purely pointwise valley-phase noise with converged bulk morphology.
2. **Explicitly UNPROVEN Root-Cause Hypotheses (NOT Separated by CP60):**
   - *Hypothesis A (2D Dynamic Routing-Topology / Flow-Partition Change Across $\Delta t$):* Explicit step-to-step updates of the 2D Holmgren IMFD routing DAG and nonlinear `mfd_p = 1.8` flow partitioning may reorganize valley capture across time steps.
   - *Hypothesis B (2D Operator Ordering / Time-Discretization / Inner-Solver Coupling):* 2D Lie-Trotter fluvial-vs-hillslope splitting order, uplift-vs-fluvial splitting, or finite `space_gs_iters = 6` Gauss-Seidel sweeps on convergent 2D networks may induce `dt`-dependent morphological drift even without topology switching.
   - *Hypothesis C (Coupled Routing × Hillslope-Splitting Interaction):* Both dynamic 2D routing and fluvial-hillslope coupling may be jointly required to produce the bulk failure.
   - **None of Hypotheses A–C is proven by CP60.** Separating routing-topology changes from operator ordering / time discretization requires a dedicated controlled synthetic discriminator before any engine edit or protocol change.
3. **Binding Hard Stops Upheld:** Both the `2D` Priority 2 hard stop and `Path C3` hard stop remain active. Do **not** relax temporal gates, promote `E1_EXP_N5`, or resume `Path C3` optimization until the 2D `dt` non-convergence mechanism is isolated and resolved.

---

## 4. Governing Lock, Deliverable & Independent Audit SHA-256 Anchors (`6` Core Records)

| Governing Artifact | Role | Verified SHA-256 |
|---|---|---|
| `V56_PATH_C3_G0_HARD_STOP_INDEPENDENT_AUDIT.md` | CP58 Independent Rejection Audit (`R1–R5` Caught; Note Held) | `45758a5e94643e806ab51861a2813f770840197ad830543580fda172cc05b723` |
| `CP59_R1_R5_RUNNER_REPAIR_INDEPENDENT_AUDIT.md` | CP59 Isolated `R1–R5` Contract-Test Approval (`0` Solver Calls) | `ae872d12ed8a8742a927304ddd1bda13cf0754f9a52bccee53b9f01640273b33` |
| `FROZEN_V57_R2_TIMESTEP_SENSITIVITY_SPEC.json` | Immutable `v5.7` Rev 2 Machine Spec (`V57TimestepSensitivitySpec/1.1`) | `3d591ee81e88fea35572d550406075f17bfe6a76d621d7bf1577ef7e4b5756a1` |
| `V57_R2_PREREGISTRATION_INDEPENDENT_SIGN_OFF.md` | CP60 Stage A Pre-Execution Lock Sign-Off (`LOCK_APPROVED`) | `40360f3e2f3972f22b82e3648e016ab0b09178ea9ca4491c91a069d93c971ed9` |
| `v57_r2_timestep_sensitivity_summary.json` | Canonical CP60 `39`-Call Forward-Only Output JSON | `0f7438a28f18edacb7e0ab6168715c23595a43d987785f54e616c262c301c69f` |
| `V57_R2_EXECUTION_INDEPENDENT_AUDIT.md` | CP60 Stage B Quantitative, Code & Direct Visual Certification | `5b1c278f8fd66739ec0ad130210a721854ecc19d59e36d8ef9e12c6b73e55ad3` |
