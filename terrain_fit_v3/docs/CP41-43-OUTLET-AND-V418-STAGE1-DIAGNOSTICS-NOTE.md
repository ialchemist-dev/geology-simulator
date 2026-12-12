# Public Diagnostics & Negative-Results Note — Read-Only Outlet-Area Audit (`v4.17`) & Non-Quenched V-Trough Stage 1 Hard Stop (`v4.18`, `CP41–CP43`)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`VERIFIED_CP41_43_SYNTHETIC_DIAGNOSTICS__V418_STAGE1_C3_80M_HARD_STOP__ZERO_PDE_SOLVER_CALLS`**
  - `CP41` (`v4.17` Read-Only Outlet Diagnostic): **`VERIFIED_V417_READ_ONLY_DIAGNOSTIC__DUAL_FINDING_CONFIRMED__CP40_HARD_STOP_INTACT`**
  - `CP42` (`v4.18` Zero-CPU Symbolic Spec): **`GO__V418_INDEPENDENTLY_DEFENSIBLE_FOR_FUTURE_STAGE1_EXECUTION`** *(zero CPU/Python execution)*
  - `CP43` (`v4.18` Stage 1 Execution): **`VERIFIED_V418_STAGE1_C3_80M_HARD_STOP__C1_AND_C2_PASS__STAGE2_BLOCKED__ZERO_SOLVER_CALLS`**
- **Scope, Preservation & Non-Overclaiming Disclosure:**
  - **Synthetic Mechanical Diagnostics Only:** Across `CP41–CP43`, there were **zero** PDE solver calls (`cRebuildsCount = 0`), **zero** C++ engine edits, **zero** external data downloads, **zero** real-world DEM fits, **zero** blind-site or Notch Peak (`CASE_F`) accesses, and **zero** replay videos.
  - **Prior Notes, Hard Stops & Baselines Preserved Untouched:** Corrected `CP38–CP40` hard-stop documentation was published externally as commit `62ca927cee7387f82b8a56d24d33a1c966e6614d`. `CP40` (`v4.16` Stage 1) remains permanently **FAILED**, `CP38` (`v4.15`) remains halted, and real-site hard stops on Hurricane Cliffs (`v4.10`/`v4.11`), Comb Ridge (`v4.12`), and permanently spent Notch Peak (`CASE_F`) remain unchanged alongside locked `space_lem.cpp` (`1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), immutable compiled library (`8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`), `v3.2` selector (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`), retro dev-set `v3.5` selector (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**), and untouched `v4.13` preflight gate (`9303194fe773bf1d10759d1a7c02f658bcf973b80afff3663a77608306908720`).

---

## 1. CP41 (`v4.17`): Read-Only Outlet-Capture vs. Fixed-Width Cross-Section Diagnostic on CP40

Strictly read-only analysis of existing `CP39`/`CP40` outputs (`0` solver calls, `0` shared-library loads, `0` `preflight_gate` calls, `0` CP40 reruns, `0` retroactive passing; failed `CP40` `M2` scores retained unchanged).

| Diagnostic Question | Independently Verified Dual Finding (`v4.17` on Frozen `v4.16` `80 m` & `40 m` Surfaces) |
|---|---|
| **1. Metric Grid Sensitivity** | **Confirmed:** Single-pixel `CORE_INTERIOR` D8 area shrinks **`-12.24%`** (`S`), **`-8.14%`** (`E`), and **`-7.34%`** (`N`) from `80 m → 40 m`, whereas enclosing routing-independent `G3 s_ODE` cross-sections (`hw >= 320 m`, exact 1D cell-interval overlap) stabilize `80 → 40 m` shift to **`-0.2%` to `-2.7%`** (`-0.3% E`, `-0.2% S`, `+1.3% W`, `-2.7% N`). |
| **2. Persistent `v4.16` Collar Ambiguity** | **Confirmed — fixed-width integration does NOT cure `v4.16`:** `V_W`'s D8 exit (`3,400 / 3,420 m`) sits **`224.4 m`** from `G3 s_ODE`, **`547.0 m`** from `G1 s_ray`, and **`569.4 m`** from `G2 s_trough`, so all three `hw = 160 m` routing-independent windows miss `T1` entirely (`0.32–0.70 km²` at `40 m`). Narrow windows exhibit **`+44.5%`** (`S @ G3 ±160 m`) and **`+51.0%`** (`W @ G3 ±240 m`) edge jumps; scale-invariant `G3 ±320 m` captures only **`15.4%–32.7%`** of edge discharge (leaving **`67%–85%`** diffuse collar outflow); and `N` splits `T3` & `T5` by **`880 m` (`80 m`) / `920 m` (`40 m`)**. |
| **Disposition of `CP40` (`v4.16`)** | **Permanently FAILED (`CP40` hard stop intact):** No retroactive pass and no threshold relaxation. |

---

## 2. CP42 (`v4.18` Design): Zero-CPU Symbolic Preregistration of Non-Quenched V-Trough Roof

- **Pure Closed-Form Architecture (`0` Python/CPU/Solver Executions):**
  - Replaced `v4.16`'s vanishing Dirichlet envelope with a $C^\infty$ four-sector soft-min sustained-V-trough roof (`7,200 × 6,400 m = 46.08 km²`, `BC_OPEN4`, `outlet_mask = 15`, hyperbolic floor radius `delta = 10.0 m`, ridge smoothing `tau = 12.0 m`).
  - Exact 4-corner cycle compatibility fixed `a_N = 0.160272674` (`0.0 m` NW corner residual), dual-grid cell-center parity `s_e* ≡ 26 or 54 (mod 80)` eliminated 50/50 twin-channel ties on both `80 m` and `40 m` with $a_e / b_e \in [0.7317, 0.8617] > 0.6968$, and fixed routing-independent analytic outlet centers & cross-section widths (`±120 m` core, `±480 m` valley mouth) locked a 4-part connected-valley vs. diffuse-discharge check (`C2`).
  - Paired with a bit-exact eastern crop negative twin (`[5,280, 7,200] × [0, 6,400] m`, `0` pits) orthogonally slicing the East-draining sustained V-trough across the West cut.
- **Independent Zero-CPU Calculus Audit:**
  - Audited strictly via closed-form hand calculus (`GO__V418_INDEPENDENTLY_DEFENSIBLE_FOR_FUTURE_STAGE1_EXECUTION`), predicting smooth `tau = 12 m` summit shifts (`57.0 m` at `P`, `70.5 m` at `S`) and locking the mandatory rule that `C3` must reference exact 2D Newton roots of $\nabla z_{\text{roof}} = 0$ rather than piecewise-linear triple junctions.

---

## 3. CP43 (`v4.18` Stage 1): Clean-Surface Execution — `C1` & `C2` Pass, Honest `C5` Hard Stop on `C3 @ 80 m`

Executed Stage 1 ONLY (`1.46 s`, `0` PDE solver calls, `0` shared-library loads, `0` C++ rebuilds, `0` video) strictly after freezing the pre-generation Newton execution receipt (`a99a380a...`). Exact float64 derivation confirmed NW corner residual `2.27e-13 m` and exact `0.0 m` sub-grid crop parity; converged 2D Newton roots (`P = (2540.24, 2419.86) m`, `S = (4440.91, 3496.76) m`, `C = (3030.08, 2464.40) m`, `prom_S = 32.37 m`, `Delta = -221,426.15 m²`) matched `CP42` zero-CPU hand predictions to `0.009 m` / `0.08%`.

| Stage 1 Gate / Sub-Check | Independently Audited Outcome (`v4.18`, `80 m` & `40 m`) |
|---|---|
| **`C1` — Live Untouched `v4.13` Preflight Gate** | **PASS (`46 / 46`):** `POS_80m` & `POS_40m` → `PASS_PRESENT_DAY_ENCLOSURE_ONLY` (`fitAllowed = True`, `gatesTriggered = []`, `4` trunks, `0` pits, `L_inward = 0.0 m`, `D_rim = 0.0 m`, `4/4` PF `IoU = 1.0000`). Bit-exact `NEG_80m` & `NEG_40m` → `BLOCK_DRAINAGE_CLIPPED` (`fitAllowed = False`, `gatesTriggered = []`, `1` trunk, `0` pits [`S3 = False`], `W` rim, `T1 = True` [`D_rim = 45.66 / 47.80 m`, `drop_80m = 16.16 m`], `T2 = True` [`L_inward = 2,400 / 2,480 m`, `f_perim = 0.263 / 0.265`], `4/4` PF `IoU = 1.0000`). |
| **`C2` — `PROC_V418_POS` Connected Valleys** | **PASS (`72 / 72`):** Exit localization `14.0 m` (`80 m`) / `6.0 m` (`40 m`, `80↔40 m` agreement `20.0 m`); `1-px` trunks `4.39–7.31 km²` with `O(1)` `40 m / 80 m` ratios **`0.9964–1.0068`**; `C_core = 0.8135–0.8623` (`>= 0.70`); `pk/med = 30.6×–106.2×` (`>= 10×`); edge area error `0.06%–0.17%`; single connected `A >= 0.50 km²` inland reach `1,640–3,100 m` from outer edge. |
| **`C2` — Explicit `W @ 80 m` Inset Caveat** | **Disclosed Transparently:** Measured strictly past the `160 m` `CORE_INTERIOR` inset boundary, `W @ 80 m` reaches **`1,480 m`** (`20 m` short of `1,500 m`), whereas `W @ 40 m` reaches `1,660 m` from edge / `1,500 m` past inset and `E/S/N` reach `1,720–2,940 m` under both definitions. |
| **`C2` — `DIFFUSE_RAMP_NULL_CONTROL`** | **REJECTED `3 / 3` DISCRIMINATORS (`15 / 72`):** Despite matching `10.01–13.31 km²/edge` total outflow, the planar ramp failed concentration (`C_core = 0.2445–0.2555`), density & `1-px` scaling (`pk/med = 1.04×–1.33×`, `40m/80m 1-px = 0.500–0.506`), and upstream continuity (`reach = 0 m`), empirically proving integrated mass alone cannot pass `C2`. |
| **`C3` — `fine_40m` & `80↔40 m` NCC** | **PASS (`12 / 12` + cross-res `NCC = [0, 0]`):** Exact `2` interior maxima, `dP = 0.27 m`, `dS = 19.36 m`, `dC = 46.50 m <= 60 m`, `prom_S = 32.02 m`, `Delta = -204,000 m²`, `rot_180 dS = 1,821.65 m > 1,800 m`, `NCC = [0, 0]`, all `5` adversarial transforms discriminated. |
| **`C3` — `coarse_80m` Hard-Stop Failures** | **FAIL (`10 / 12` → `C5` HARD STOP):** Two locked checks failed: (1) **`dC = 187.79 m > 120.0 m`** — sub-grid `tau = 12 m` vs `80 m` crease aliasing yields `2` shallow ridge ripples (`4` interior local maxima) and displaces discrete minimax col `C_hat` along the gentle `+0.0127` central ridge; (2) **`rot_180 dS = 1,770.88 m < 1,800.0 m`** on quantized `S = (4440, 3480)` (noting exact continuous `|S_root - rot_180(S_root)| = 1,783.47 m < 1,800 m`, while `dP = 2,641.21 m`). |
| **Stage 2 (`C4` — Forward PDE Evolution)** | **BLOCKED / NOT EXECUTED (`0` solver calls):** Halted strictly under `C5` with zero parameter tuning, zero threshold relaxation, and zero replay video. |

---

## 4. Explicit Epistemic Boundary

- **What `CP41–CP43` Validate:** Read-only cross-section sensitivity diagnostics on `v4.16`, closed-form elimination of Dirichlet-collar sheetflow in `v4.18` Stage 1 (`C1` & `C2` + empirical diffuse-ramp rejection), and fail-closed `C5` hard-stop enforcement when `80 m` sampling under-resolves a `tau = 12 m` ridge crease (`C3`).
- **What `CP41–CP43` Provide ZERO Evidence Of:** Real-world geological calibration, lithologic erodibility recovery, paleodrainage or tectonic history, field-site closure eligibility, robustness to real 3DEP DEM noise/pits/bridges/karst, or blind field generalization.

---

## 5. Untracked Local Archive SHA-256 Digests

- `V417-OUTLET-CAPTURE-READ-ONLY-DIAGNOSTIC.md`: `97a72ec429c54bb9ee10dcf96a4e73ab40a841a3b4b6aa51800ace1007d75736`
- `v417_outlet_diagnostic_summary.json`: `73f8447644bc057ab301fc98b6ee2094f34c3543d29142a7b3459210d751f7a3`
- `V417-OUTLET-DIAGNOSTIC-INDEPENDENT-AUDIT.md`: `1937f56981334121dac0527bd9755b7b8c6a9ec7815341b2840e91a1b30bb508`
- `PREREGISTERED_V418_NONQUENCHED_VTROUGH_SPEC.md`: `953c083c9e8f1d8e7a305ed8e1d6b3a3b867263a54055b58b93f1eb869a0426b`
- `PREREGISTERED_V418_NONQUENCHED_VTROUGH_PROTOCOL.json`: `62a0e417b0b368af41269daf23768ea9923457826a68bdeb4ada3f6f020a7f82`
- `V418-INDEPENDENT-ZERO-CPU-FEASIBILITY-AUDIT.md`: `d3e37127e340c47442ddda4dcbf3f94a398391c1d3e84746cbccdc6d918e05b9`
- `PRE_GENERATION_EXECUTION_RECEIPT.json`: `a99a380adb67122b013e2e397598fc651fc19db20d2ab7b09ac15dbbe135582c`
- `v418_stage1_receipt.json`: `02473a585884f97ab146b34300f8c35dcb10633252c30c50b37526da32055567`
- `V418-STAGE1-INDEPENDENT-AUDIT.md`: `692176d7e0022e09d824f74296beece8fadcf1b22040c09da5fc4225718b5162`
