# Public Scientific Benchmark Note — `v6.1` `OAB-1` Pure 2D Nonlinear Roering Analytic Benchmark (`CP68–69`)

- **Design, Execution & Independent Audits Date (UTC):** `2026-12-13` *(CP68 preregistration design, static-math/mock contract verification, independent exact-byte lock approval, CP69 pre-execution runner audit cycle, single `12`-call unchanged-binary run, separate post-execution numeric and direct visual certification, and this public benchmark note were all completed on `2026-12-13 UTC`)*
- **Target Documentation Path (Staged Directly Atop Native `7102b03ed06651a8ca8e60876e6c762513c45b4b`):** `terrain_fit_v3/docs/CP68-69-V61-OAB1-PURE-2D-ROERING-BENCHMARK-NOTE.md`
- **Epistemic Scope Label:** **`SYNTHETIC_PURE_2D_NONLINEAR_ROERING_DIFFUSION_ONLY`** *(strictly standalone pure 2D isotropic nonlinear hillslope diffusion with `K_r = K_s = 0`, `H === 0.0`, zero routing, zero fluvial sediment, and zero colluvial `H`; **zero** claims of coupled `C0` convergence, real-terrain accuracy, field calibration, inverse fitting, engine edits, or replay acceptance)*
- **Binding Independent Audit Verdicts:**
  - **CP68 Pre-Execution Preregistration Sign-Off (`0` Solver Calls, `6/6` Static/Mock Contract Tests PASS):** **`LOCK_APPROVED_FOR_OAB1_FUTURE_EXECUTION_GATE`**
  - **CP69 Pre-Execution Runner R2 Binding Audit (`0` Solver Calls, `7/7` Mock Contract Tests PASS):** **`APPROVE_V61_OAB1_RUNNER_FOR_SINGLE_EXECUTION`**
  - **CP69 Separate Post-Execution Numeric & Direct Visual Audit (`0` Extra Solver Calls):** **`CERTIFIED_V61_OAB1_EXECUTION_AND_PURE_2D_ROERING_VERDICT`**
  - **Certified Canonical `16`-State Benchmark Verdict (`(B1, B2, B3, B4) = (True, True, True, True)`):** **`Priority 5: OAB1_PURE_2D_ROERING_SPATIAL_O2_AND_TEMPORAL_O1_CERTIFIED`** (`subcode = null`)
- **Strict Purity & Preservation Accounting:** CP69 executed **exactly `12 / 12` declared raw C forward calls** (`0.1489 s <= 60.0 s`, `0` optimizer calls, `0` C++ rebuilds, `0` `solve_ivp` calls, `0` retries/reruns, `0` threshold relaxations, `0` external downloads) strictly on unchanged immutable `E0_LOCKED` (`8196430a...`). All prior holds remain active and untouched (`v5.9` R1/R2 Stage 2 HOLD, `v6.0` R1/R2 `F1` HOLD, CP60 2D hard stop, CP63 `v5.8` R2 Priority 1 hard stop, `Path C3` hard stop, `CASE_A`–`CASE_D` real-site holds, Mount Hillers `v4.21` Gate 0 STOP, permanently spent `CASE_F` Notch Peak, `SYN_4`, `v4.16`, `v4.18`, `Path B1-M0` flume metadata hard stop, isolated UI `v4_23`), locked baselines, and `main`.

> **MANDATORY EXPLICIT SCOPE LIMITATION (FROZEN PURE-DIFFUSION ARMS ONLY; DOES NOT RULE OUT COUPLED `C0` OR REAL-TERRAIN ERRORS):**
> Certified spatial $O(\Delta x^2)$ accuracy and temporal $O(\Delta t)$ convergence in `CP68–69` apply **exclusively to the frozen pure-diffusion `OAB-1` synthetic arms** (`K_r = K_s = 0`, `H === 0.0`, `n_inflows = 0`, single `0.125 Ma` epoch, exact radial Dirichlet rim, strictly convex-upward surface with zero colluvial deposition). This benchmark **does NOT definitively rule out related or coupled numerical errors in full `C0` or natural/real terrain** — specifically: (1) dynamic 2D IMFD routing-DAG switching and fluvial stream-power incision, (2) `V_s = 2.4` SPACE alluvial sediment transport and `H = 0` alluvial-bedrock transition kinks, (3) hillslope colluvial `H > 0` deposition and `phi = 0.25` porosity capacity jumps, (4) `[H, F]` hillslope-fluvial operator splitting, (5) multi-epoch `1.0 Ma` `128 × 128` coupled `C0` bulk non-convergence, or (6) field/natural terrain calibration, geological history, flume matching, or replay fidelity.

---

## 1. Benchmark Design, Closed-Form Oracle & Pre-Execution Governance (`CP68–69`)

1. **Why `OAB-1` Was Constructed (`CP68`):** After CP65–67 Stage 2 and `F1` designs remained in `HOLD`, `v6.1` `OAB-1` isolated unchanged `E0_LOCKED` (`8196430a...`) on a single-process, closed-form 2D axisymmetric nonlinear Roering (1999) steady-state and transient diffusion problem without routing, fluvial sediment, or colluvial storage (`has_fluvial === false`, `H === 0.0` bit-exact everywhere).
2. **Closed-Form Continuous Reference & Grid Geometry:**
   - **PDE on $[-L/2, L/2]^2$ ($L = 1280.0\text{ m}$):** $\nabla \cdot \left(\frac{D_0 \nabla z}{1 - |\nabla z|^2 / S_c^2}\right) + U = 0$ with $D_0 = 3.6 \times 10^{-2}\text{ m}^2/\text{yr}$, $S_c = 0.90$, $\alpha_{\text{crit}} = 0.92$, $\phi = 0.25$, $T = 0.125\text{ Ma}$, `mech_id = 5`, `bc_mode = 0`, `outlet_mask = 15`.
   - **Exact Radial Solution:** $z^*(r; U) = \frac{D_0 S_c^2}{U}\left[\sqrt{1+(aR_0)^2} - \sqrt{1+(ar)^2} - \ln\frac{1+\sqrt{1+(aR_0)^2}}{1+\sqrt{1+(ar)^2}}\right]$, where $a = U/(D_0 S_c)$ and grid-independent corner radius $R_0 = 640\sqrt{2} \approx 905.097\text{ m}$, applied on all rim and corner Dirichlet cells (`ws.eta[rim] === z*(r_rim)` bit-exact across `16×16`, `32×32`, `64×64` grids).
   - **Declared `12`-Call Breakdown:** `3` steady spatial-convergence calls (`OAB1_S_16/32/64`, $U = 1.882 \times 10^{-4}\text{ m/yr}$, $s^*(R_0) = 0.744948$, $n = 80$), `1` steady Newton-drift check (`OAB1_S_32_n40`), `1` unconditionally stable anisotropy negative control (`OAB1_NC_32`, `diff_2d_iso = 0`, $n = 80$), `4` steep `45°`-diagonal transient calls (`OAB1_T_n10/20/40/80`, $A = 20\text{ m}$ cosine deficit, $S = 0.723$, $\mu = 8.99$, $\rho = 0.252$), and `3` mild linear-limit temporal controls (`OAB1_MILD_n20/40/80`, $U = 1.4 \times 10^{-5}\text{ m/yr}$, $A = 25\text{ m}$).
3. **Pre-Execution Non-Author Audit Gates (`0` Solver Calls):**
   - **CP68 Lock Sign-Off (`835e196d...`):** Approved with `0` blocking defects and `3` required runner invariants (`V61-N1` consistent `iso_2d` face-gradient diagnostic, `V61-N2` distinct full `init_R_sha256` & `90/90` `SimConfig` provenance, `V61-N3` strict native Python integer guards).
   - **CP69 Runner Pre-Exec Cycle:** R1 hold caught `4` runner/plotting/test defects (`V61-RUN-D1`–`V61-RUN-D4`: nonfinite/zero-run plotting guards, post-call `#12` `60 s` wall-clock enforcement, and directory allowlist alignment); R2 independently verified repairs (`7/7` mock contract tests PASS with `ctypes.CDLL` blocked) and signed off single execution (`550053a5...`).

---

## 2. Independently Certified `12`-Call Execution Results (`CP69`)

All **`20 / 20` startup and shutdown cryptographic locks** matched bit-for-bit, `actual_raw_c_calls == 12 / 12` (`0.1489 s <= 60.0 s`), and all **`12 / 12` calls** cleared `G_COMPARABILITY = True` and `G_SAFETY_ALL12 = True` (`ok == 1`, `0` NaN/Inf, `max_H_final == mean_H_final == 0.0`, `max_rim_drift_m == 0.0`, `max_step_mass_res ∈ [3.94e-14, 1.74e-12] <= 1.0e-11`, `cum_mass_res ∈ [1.98e-15, 7.12e-14] <= 1.0e-11`, `max_slope_cpp <= 0.7030 < 0.765`, `max_slope_geom <= 0.7555 < 0.765`, gated `max_face_grad_mag <= 0.7393 < 0.765`, and non-gating `OAB1_NC_32` `iso_2d = True` diagnostic `0.7580 < 0.765`):

| Pre-Locked Gate | Metric | Certified CP69 Measurement | Pre-Locked `CP68` Static Prediction | Pre-Locked `CP68` Gate Threshold | Status |
|---|---|---:|---:|---|:---:|
| **`G_NC_DISCRIM`** | `rmse_NC32` (`diff_2d_iso = 0`, `m`) | `3.577129` (`max\|e\| = 5.538529`) | `3.2234–3.6660` | `>= 0.50` | **PASS** (`7.15×` above) |
| **`G_NC_DISCRIM`** | `rmse_NC32 / rmse_S32` ratio | **`167.6515×`** | `151–171.5×` | `>= 10.0×` | **PASS** (`16.8×` above) |
| **`B2 = G_SPATIAL_O2`** | `e_16 / e_32 / e_64` (`m`, `n = 80`) | `0.089394 / 0.021337 / 0.005204` | `0.089551 / 0.021372 / 0.005213` | `e_64 < e_32 < e_16`; `e_32 <= 0.05`, `e_64 <= 0.015` | **PASS** (`-0.17%` vs pred) |
| **`B2 = G_SPATIAL_O2`** | `p_space(16->32)` / `p_space(32->64)` | **`2.0668`** / **`2.0356`** | `2.0670` / `2.0356` | `∈ [1.75, 2.25]` | **PASS** |
| **`B2 = G_SPATIAL_O2`** | `max\|e\|_64` (`m`) | `0.016690` | `0.016717` | `<= 0.05` | **PASS** (`3.0×` below) |
| **`B2 = G_SPATIAL_O2`** | Steady drift `S32(n40 vs n80)` (`m`) | `3.785e-5` (`max = 1.029e-4`) | `3.593e-5` (`max = 1.029e-4`) | `<= 5.0e-3` (`max <= 0.02`) | **PASS** (`132×` below) |
| **`B3 = G_MILD_CTRL`** | `d_mild(20, 40)` / `d_mild(40, 80)` (`m`) | `5.257e-4` / `2.633e-4` (`max = 4.720e-4`) | `5.30e-4` / `2.66e-4` | `d24 >= 1e-4`, `d48 <= 0.01`, `max <= 0.05` | **PASS** |
| **`B3 = G_MILD_CTRL`** | `p_pair_mild(20, 40, 80)` | **`0.9977`** | `0.9977` | `∈ [0.85, 1.15]` | **PASS** |
| **`B4 = G_TEMPORAL_STEEP_O1`** | `d_steep(10, 20)` / `(20, 40)` / `(40, 80)` (`m`) | `0.025331` / `0.012955` / `0.006552` (`max = 0.011335`) | `0.025275` / `0.012938` / `0.006546` | `d12 >= 0.005`, `d48 <= 0.05`, `max <= 0.20` | **PASS** |
| **`B4 = G_TEMPORAL_STEEP_O1`** | `p_pair_steep(20, 40, 80)` *(diag `10,20,40`)* | **`0.9835`** *(`0.9674`)* | `0.9828` | `∈ [0.80, 1.25]` | **PASS** |

- **Direct Visual Audit Summary:** Independent pixel-level inspection of the `2 × 2` figure (`2,449 × 1,767 px`, `0.3242 MB <= 3.5 MB`, `0` tight-bbox or intra-panel overlaps, `100%` numerical parity with JSON) verified: (P1) `OAB1-S` parallel to the slope-2 guide with `OAB1-NC` `167.7×` above; (P2) both `OAB1-T` and `OAB1-MILD` parallel to slope-1 guides; (P3) centimeter-scale symmetric positive central residual on `OAB1_S_32` (`±0.0656 m`) with exact zero rim; and (P4) meter-scale four-fold `45°` diagonal anisotropy lobes on `OAB1_NC_32` (`±5.5385 m`). Two minor non-blocking cosmetic notes were recorded transparently (`P1` minor scientific x-tick labels `3×10^1`/`6×10^1` alongside integer major ticks `20`/`40`/`80`, and `P2` ASCII `dt_{2n}` axis label plus `2`-sig-fig `0.00026 m` `:.5f` print formatting), with zero clipping or legibility impact.

---

## 3. Bounded Interpretation & Next Research Implication

1. **What Is Certified (Narrow Scope):** Within the frozen pure-diffusion `OAB-1` regime (`K_r = K_s = 0`, `H === 0.0`, convex-upward surface, exact radial Dirichlet boundary), unchanged `E0_LOCKED` (`8196430a...`) achieves second-order closed-form spatial accuracy (`p = 2.067 / 2.036`) and first-order temporal convergence (`p = 0.998` mild, `0.984` steep `45°` diagonal), while clearly flagging the `diff_2d_iso = 0` negative control (`167.65×` higher RMSE and four-fold diagonal lobes).
2. **What Is NOT Proven or Ruled Out:** Because `OAB-1` turns off fluvial incision, 2D routing, alluvial transport, colluvial `H > 0` deposition, and hillslope-fluvial coupling, it **does not** prove timestep convergence of coupled `C0`, **does not** definitively exclude related or coupled diffusion interactions (e.g., colluvial `H > 0` / `phi = 0.25` porosity transitions or `[H, F]` splitting), and **does not** establish real-terrain accuracy or field applicability.
3. **Next Step:** Narrow subsequent coupled `C0` timestep diagnosis to the excluded coupling mechanisms (dynamic 2D IMFD routing topology, alluvium/colluvial storage transition, or `[H, F]` operator splitting) via an independently preregistered single-factor design before any further execution.

---

## 4. Governing Lock, Deliverable & Independent Audit SHA-256 Anchors (`6` Core Records)

| Governing Artifact | Role | Verified SHA-256 |
|---|---|---|
| `FROZEN_V61_OAB1_RADIAL_ROERING_ANALYTIC_SPEC.json` | Immutable `v6.1` `OAB-1` Machine Spec (`V61Oab1RadialRoeringAnalyticSpec/1.0`) | `73450461635840a2b99d90c180ce03f532960619f2b84c664c4d04eb6b5581d5` |
| `V61_OAB1_RADIAL_ROERING_INDEPENDENT_AUDIT.md` | CP68 Pre-Execution Lock Sign-Off (`LOCK_APPROVED_FOR_OAB1_FUTURE_EXECUTION_GATE`) | `835e196d8f9872966a5e2272ee6ed470e29c99bc68d0e4bf71199bc2e5b4ce5c` |
| `V61_OAB1_RUNNER_PREEXEC_INDEPENDENT_AUDIT_R2.md` | CP69 Pre-Execution Runner R2 Approval (`APPROVE_V61_OAB1_RUNNER_FOR_SINGLE_EXECUTION`) | `550053a52c4b831c37ce11f6be8216c45139791c89c507a8864162a7cf43ce01` |
| `run_v61_oab1_radial_roering.py` | Executed Locked `12`-Call Runner (`E0_LOCKED` Only) | `ae0484665376019ae8de134704036da4841be8143976fcac8b60bcc9aea2bd08` |
| `v61_oab1_execution_summary.json` | Canonical CP69 `12`-Call Priority 5 Output JSON | `cb07420007d0ede887ef21f8dd1fd22db336ea989c111289752ee4d9acda1cc9` |
| `V61_OAB1_EXECUTION_INDEPENDENT_POST_AUDIT.md` | Separate Post-Execution Numeric & Direct Visual Certification | `f7e5f3c3cbb321d5845c4bf36494ba4f2d58ae144db4ab196d9a2f8849e50ff4` |
