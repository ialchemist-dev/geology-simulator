# Public Diagnostic Note — Forward-Only Miniature Y-Mirror Numerical Isolation (`v4.5`, Unchanged Solver)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`CLASS_C_NONLINEAR_STIFFNESS_AMPLIFICATION`** *(Forward-only diagnostic on unchanged solver — **`CLASS_D = False`**, **`CLASS_A = False`**, **`CLASS_C = True`**, **`CLASS_B = False`**; Channel Flags: **`M2_PF_TIE = True`**, **`M3_PCG_DOT = True`**, **`M2_D8_TIE = False`**, **`M3_NONDYADIC_ULP = False`**)*
- **Scope, Preservation & Explicit Limitation Disclosures:**
  - **Strictly Limited to Tested Miniature Controls:** All conclusions in this note apply **strictly to the `26` tested miniature `32 × 32` (`dx = dy = 32 m`, `1024 × 1024 m`, plus non-dyadic `ny = 30` in `F9b`) analytic and manufactured forward controls** under `bc_mode = 0`, `joint_amp = 0.0`, and `record_stride = 1`. They do **not** claim general numerical invariance across arbitrary grid resolutions, real DEMs, unexamined `40 m ↔ 25 m` chaotic canyon divergence, or any modified solver.
  - **Unchanged Immutable Solver & Zero Fitting:** Executed in `1.64 s` (`<= 30.0 s` budget) strictly against the **unchanged** immutable binary `libspace_lem_1239dfd52731.dylib` (`sha256: 8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`) with **`0`** solver edits, **`0`** compilations, **`0`** inverse/optimizer calls, and **`0`** reads of real sites, prior caprock fixtures (`v4.3`/`v4.4`), Notch Peak (`CASE_F`, permanently spent), or new blind data. Locked `v3.2` (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`) and retrospective dev-set `v3.5` (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**) remain untouched.

---

## 1. Analytic References (`CLASS_D = False`) & Geometry/Indexing Checks (`CLASS_A = False`)

- **Closed-Form Analytic References (`CLASS_D = False`):**
  - **`C0a_ANALYTIC_ROERING` (Roering et al., 1999, Eq. 7, `T = 1.5e7 yr, n = 80`):** Unchanged solver peak **`254.802 m`** vs exact cell-center **`254.603 m`** (continuum `255.24 m`), **`rel_L2 = 0.0456%`** (`<= 1.5%`), Y-mirror **`0.000e+00 m`**, `max_step_rel_mass = 3.78e-15`.
  - **`C0b_ANALYTIC_FLUVIAL` (`routing_mode = 0` D8, 1D Flint steady state, `T = 2.0e6 yr, n = 80`):** Unchanged solver span **`39.059 m`** vs exact **`39.059 m`** (`rel_L2 = 0.0000% <= 1.0%`), Y-mirror **`0.000e+00 m`**, `max_step_rel_mass = 5.08e-15`.
  - **Conservation & Stability Across All `26` Controls:** `diag_ok = True`, `max_step_rel_mass <= 4.420e-13`, `cum_rel_mass <= 2.548e-14` (all `<= 1e-12`).
- **Zero Spatial, Stencil, or Smoothstep Indexing Bug (`CLASS_A = False`):** All `8 / 8` `CLASS_A` checks (`C0a`, `C0b`, `C0b_IMFD_SYM`, `F3a@k=1`, `F5b`, `F5c`, `F9a@k=1`, `F10a@k=1`) produced **`0.000e+00 m`** (`ny = 32` `k = 0` initial mirror parity `= 0.0 m`, including `F10a/b` executing `sy_hw = -0.010` smoothstep with `init_R_override = None`, where `F10a` stayed `0.0 m` through all `65` steps). Both `F9a` (`ny = 32`, `plunge = -6.144 m`) and non-dyadic `F9b` (`ny = 30`, `plunge = -5.76 m`) stayed exact **`0.000e+00 m`** (`M3_NONDYADIC_ULP = False`).

---

## 2. Factorial Isolation of Y-Mirror Symmetry Loss (`CLASS_C = True`)

| Control Group (Unchanged `v3.2` `.dylib`) | `k = 1` `max\|Δη\|` | Final `max\|Δη\|` | `k_on (1e-13 / 1e-6)` | `rho_amp` | Verified Attribution |
|---|---:|---:|---|---:|---|
| `F2`, `F3a/b`, `F5b/c`, `F6a/b/c`, `F7a`, `F9a/b`, `F10a` (`12` controls) | `0.0 m` | **`0.000e+00 m`** | `None / None` | `0.0` | Uncoupled/pit-free IMFD, `D = 0` `R = 115`, uniform coupled, non-dyadic `ny = 30` all exact `0.0 m` |
| `F5a` (`D8` exact N–S tie, `30` steps) | `0.0 m` | `5.969e-13 m` | `2 / None` | `0.91×` | Minor D8 tie break below `1e-12 m` gate (`M2_D8_TIE = False`; IMFD `F5b/c = 0.0 m`) |
| `F1a / F1b / F10b` (Linear PCG, `K = 0` or `sy_hw`) | `2.96e-12 / 0.0 / 5.68e-14 m` | `2.96e-12 / 8.53e-14 / 1.71e-13 m` | `1, 13, 48 / None` | `1.0–3.0×` | **`M3_PCG_DOT = True`**: bounded sequential `idx = 0..N-1` Jacobi-PCG dot-product roundoff (`smooth max = 2.956e-12 m`) |
| **`F4a / F4b` (Palindromic flat interior pit, `D = 0`)** | **`4.295 / 0.898 m`** | **`4.295 / 0.255 m`** | **`1 / 1`** | `1.0 / 0.28×` | **`M2_PF_TIE = True`**: immediate `O(1 m)` deterministic `MinHeap (idx < idx)` / South-first tie break |
| **`F7b`** (`R_soft = 115`, `D = 0.020`, `cliff = 0`, `n = 65`) | `0.0 m` | `1.311e-07 m` | `45 / None` | `3.07e5×` | Coupled sharp-contrast HW apron (`H = 3.55 m, hf = 0.28`) amplifies `M3_PCG_DOT` |
| **`F8a / F8b [=F7c] / F8c`** (`R = 115`, `cliff = 1`, `T = 1 Ma`, `n = 32 / 65 / 130`) | `0.0 m` | **`4.08e-11 → 5.53e-5 → 0.6109 m`** | `24, 45, 79 / —, 60, 104` | **`2.87e2 → 6.48e8 → 5.37e12×`** | **`CLASS_C = True`**: fixed-`T` step-count exponential Lyapunov growth on HW fan apron (`H = 3.13–6.53 m`) |

- **Bounded Conclusion:** Within these tested miniature controls, the unchanged solver exhibits **neither a physical PDE/conservation discrepancy (`CLASS_D = False`) nor a geometry/indexing bug (`CLASS_A = False`)**. Observed Y-mirror breaks arise strictly from two deterministic numerical seeds — (1) flat-depression tie-breaking in `barnes_priority_flood` (`M2_PF_TIE = True`, `O(1 m)` at `k = 1` on exact flat pits) and (2) sequential `idx = 0..N-1` Jacobi-PCG inner-product summation (`M3_PCG_DOT = True`, `<= 2.96e-12 m` in smooth cases) — with the PCG seed amplified exponentially across repeated discrete hanging-wall alluvial-apron steps when sharp `R_soft = 115` and `cliff_diff_enable = 1` are coupled (`F8a → F8b → F8c`).

---

## 3. Untracked Local Archive SHA-256 Digests

- `NUMERICAL-ISOLATION-SPEC.md`: `ab5954101aa1425b2f797e547d04cd101764a4ab7beb9786d57ff1761ca8ae73`
- `FROZEN_V45_ISOLATION_PROTOCOL.json`: `ec90007f5468e009c7300d93f619fbbab1e7a59757c4bfb0de77dc4a783b46e6`
- `run_v45_numerical_isolation.py`: `7ced14c0d0b7b70ed298628afaea6d40fd8b73106ae28fe3682b0e9e36afef67`
- `v45_numerical_isolation_summary.json`: `832dcf9a9e257d7bb189ccd01d83e30108ff461580a5a256b5a3ca6d528bf622`
- `v45_ymirror_isolation_diagnostics.png`: `dcf44fce81b68820572275ff9651dd57bbb0a15bcea3eff05c80e465629bfa79`
- `V45-NUMERICAL-ISOLATION-INDEPENDENT-AUDIT.md`: `916bb9ea88f270b76cefcddb70562e729fdbfc4da437307a05e1134e281a8254`
