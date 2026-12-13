# Public Scientific Negative-Result Note — `v5.8` Rev 2 Unchanged-Binary 2D Discriminator Fail-Closed Priority 1 Stop (`CP61–63`)

- **Design, Execution & Independent Audits Date (UTC):** `2026-12-13` *(CP61 R1 hold audit, CP62 Rev 2 preregistration lock sign-off, CP63 pre-execution runner audit cycle, single `24`-call `E0_LOCKED` run, separate post-execution numeric/visual certification, and this public negative-result note were all completed on `2026-12-13 UTC`)*
- **Target Documentation Path (Staged Directly Atop Native `2e63805cc4214aa4e1bd63e35e9f5d24d2842628`, Remote Feature `e0293d5`):** `terrain_fit_v3/docs/CP63-V58-R2-PRIORITY1-NEGATIVE-RESULT-NOTE.md`
- **Epistemic Scope Label:** **`SYNTHETIC_NUMERICAL_DISCRIMINATOR_NEGATIVE_RESULT_ONLY`** *(strictly synthetic forward-only unchanged-binary diagnostic; **NO mechanism separated**; zero field calibration, inverse fitting, engine edits, or replay claims)*
- **Binding Independent Audit Verdicts:**
  - **CP62 Pre-Execution Preregistration Sign-Off (`0` Solver Calls):** **`LOCK_APPROVED_FOR_V58_R2_FUTURE_EXECUTION`**
  - **CP63 Pre-Execution Runner R2 Binding Audit (`0` Solver Calls, `7/7` Mock Contract Tests PASS):** **`APPROVE_V58_R2_RUNNER_FOR_SINGLE_EXECUTION`**
  - **CP63 Separate Post-Execution Numeric & Direct Visual Audit (`0` Extra Solver Calls):** **`CERTIFIED_V58_R2_EXECUTION_AND_PRIORITY1_FAIL_CLOSED_DIAGNOSTIC`**
  - **Binding Protocol Verdict (`(B1, B2, B3, B4a, B4b, B5) = (False, False, False, False, False, False)`):** **`Priority 1: INFRASTRUCTURE_OR_CONTRACT_FAIL`** (`subcode = None`)
- **Strict Purity & Preservation Accounting:** CP63 executed **exactly `24 / 24` declared forward calls** (`79.44 s <= 180.0 s`, `0` optimizer calls, `0` C++ rebuilds, `0` retries/reruns, `0` threshold relaxations, `0` external downloads) strictly on unchanged immutable `E0_LOCKED` (`8196430a...`). Both CP60's 2D hard stop and `Path C3`'s hard stop remain active; all prior real-site holds (`CASE_A`–`CASE_D`, Mount Hillers `v4.21` Gate 0 STOP, permanently spent `CASE_F` Notch Peak, `SYN_4`, `v4.16`, `v4.18`, `Path B1-M0` flume metadata hard stop, isolated UI `v4_23`), locked baselines, and `main` remain untouched.

> **MANDATORY FAIL-CLOSED & NON-SEPARATION DISCLOSURE (NO MECHANISM SEPARATED; NO UNIVERSAL CAUSAL CLAIMS):**
> The `v5.8` Rev 2 unchanged-binary discriminator ended in a **binding `Priority 1: INFRASTRUCTURE_OR_CONTRACT_FAIL` stop**: all `8 / 8` no-hillslope (`D_hill = 0.0`) calls breached the frozen native `40 m` `< 1.50` slope safety ceiling (`1.6727–1.8821`), and the smooth `A1` geometric control failed to hold routing topology stable (`B2 = False`, `TV = 0.3763`, `47.78%` nontrivial receiver flips vs. `<= 2.0%`). **No 2D failure mechanism (routing-topology updates vs. operator ordering vs. time discretization) was separated by CP63.** Section 2 reports strictly contract-compliant measurements (never overriding Priority 1); Section 3 segregates contract-breaching Roering-OFF outputs as **non-certifying exploratory diagnostics** from which no causal conclusions are drawn.

---

## 1. Protocol Summary & Exact Cause of the Binding `Priority 1` Stop

1. **Preregistered `24`-Call Unchanged-Binary Design (`CP61–62`):** Following CP60's certified 1D-vs-2D time-step non-convergence finding (`GENUINE_OPERATOR_SPLITTING_DEFECT / SUBCODE_2D_BULK_NONCONVERGENT`), `v5.8` Rev 2 tested whether unchanged `E0_LOCKED` (`8196430a...`) could separate 2D routing-topology changes from inner-solver or hillslope-coupled time discretization across `6` arms (`dx = 40 m`, `128 × 128`, `8 × 0.125 Ma` epochs, `U_1 = 3.6e-4 -> U_2 = 9.0e-5 m/yr`, `n ∈ {10, 20, 40, 80}`):
   - **`G_INFRA` (`4` calls):** `2` non-tautological `80 m` `v5.4` parity calls + `2` non-tautological `40 m` `C0` (`n = 40, 80`) parity calls.
   - **Roering-active arms (`< 0.765` slope cap, `36`-bin `[0, 0.90]` `slope_PDF_L1 <= 0.050`):** `A1` (`4` calls; multi-factor smooth convex-upward `z0_2d_fixed_dag`, `outlet_mask = 5`, gated on `8`-epoch `G_A1_DAG_PINNED` and dual `d_out`/`r_SW <= 2.0 m`), `A3a` (`4` calls; single-factor `space_gs_iters: 6 -> 24` on `C0`), and `A3b` (`4` calls; single-factor `mfd_p: 1.8 -> 1.0` linear dispersive MFD on `C0`).
   - **Roering-OFF arms (`< 1.50` slope cap, unclipped `60`-bin `[0, 1.50]` `slope_PDF_L1 <= 0.050`):** `A2a` (`4` calls; single-factor `D_hill = 0.0` on `C0`) and `A2b` (`4` calls; `3`-factor `D_hill = K_s = V_s = 0.0`, `max_gs = 1` on `C0`).
2. **Pre-Execution Audit Gate (`0` `.dylib` Calls):** Pre-execution non-author review caught `3` runner/figure/mock defects (`V58-RUN-D1`–`V58-RUN-D3`), verified their repair (`7 / 7` zero-solver-call mock contract tests PASS with `ctypes.CDLL` blocked; `90/90` `SimConfig` `728 B` & `14/14` `SimDiagnostics` `104 B` LP64 ABI parity; `0.00e+00` bit-exact pure-Python DAG replica parity; `11/11` verdict leaves unclipped), and approved single execution.
3. **Exact Trigger of `B1 = False` (`Priority 1: INFRASTRUCTURE_OR_CONTRACT_FAIL`):**
   - **Passed Cleanly:** `11 / 11` startup and shutdown cryptographic locks; bit-exact **`0.0`** parity on `v5.4` `80 m` (`5 / 5` metrics) and `CP60` `C0` `40 m` (`18 / 18` `40_vs_80` metrics); `0` NaN/Inf; global mass conservation across all `24 / 24` calls (`max_step_mass_res = 1.358e-12 <= 1e-11`, `max_cum_mass_res = 1.817e-14 <= 1e-11`); and all `16 / 16` Roering-active calls (`14 / 14` at `40 m`: `max_slope_cpp = 0.7567 < 0.765`, `max_slope_geom = 0.7459 < 0.765`).
   - **Failed Contract (`B1 = False`):** Exclusively all **`8 / 8` Roering-OFF calls** exceeded the frozen native `40 m` `< 1.50` slope ceiling on `max_slope_cpp` (`A2a`: `1.6865, 1.7580, 1.7713, 1.7043`; `A2b`: `1.6727, 1.8350, 1.8671, 1.8821`; `4 / 8` also exceeded `< 1.50` on `max_slope_geom`: `1.5018–1.5444`). The `< 1.50` limit was **not** loosened and CP63 was **not** rerun.

---

## 2. Confirmed Contract-Compliant Measurements (Locks, Parity & Roering-ON Arms `< 0.765` PASS)

*The measurements below come strictly from calls that cleared every lock, parity, mass (`<= 1.358e-12`), and `< 0.765` slope contract. They are recorded as bounded subordinate observations on the tested `40 m` synthetic fixtures and do **not** override the binding Priority 1 failure or establish universal causal claims:*

| Arm & Causal Scope (`40 m`, `E0_LOCKED`, Roering ON) | `40 vs 80` Coarsened `RMSE_pw` (`0.5T` / `T`) | `40 vs 80` `mean_z` Shift (`0.5T` / `T`) | `40 vs 80` `slope_PDF_L1` (`<= 0.050`) | `40 vs 80` Profile RMSE (`<= 2.0 m`) | Worst-`8`-Epoch DAG `mean_TV` / `f_flip_nt` (`<= 0.020` on `A1`) | Gate Outcome |
|---|---|---|---|---|---|---|
| **`C0`** *(Reference Anchor, `0.0` parity vs CP60)* | `13.635 / 9.190 m` | `1.389 / 1.192 m` | `0.1171 / 0.1088` | `r = 2.808 / 2.419 m` (`hz = 2.017 m` at `T`) | `0.3412` / `43.75%` (`0` sinks) | `G_T2_DIST = FAIL` |
| **`A3a`** *(True single-factor on `C0`: `space_gs_iters: 6 -> 24`)* | `13.635 / 9.190 m` | `1.389 / 1.192 m` | `0.1165 / 0.1088` | `r = 2.809 / 2.419 m` (`hz = 2.017 m` at `T`) | `0.3412` / `43.75%` (`0` sinks) | **`B5 = False`** *(matches `C0` within `< 6e-4`)* |
| **`A3b`** *(True single-factor on `C0`: `mfd_p: 1.8 -> 1.0`)* | `14.662 / 10.710 m` | `0.490 / 0.874 m` | `0.1029 / 0.0678` | `r = 3.783 / 2.169 m` | `0.3296` / `47.70%` (`0` sinks) | **`G_A3b = FAIL`** (`MOD_MFDP1_STILL_DRIFTS`) |
| **`A1`** *(Multi-factor geometric contrast: `z0_2d_fixed_dag`, `outlet_mask = 5`)* | `19.696 / 12.417 m` | `2.155 / 2.137 m` | `0.1046 / 0.0838` | **`d_out = 7.732 / 7.180 m`**, **`r_SW = 6.151 / 6.042 m`** | **`0.3763` / `47.78%`** (`90.87%` vs `z(0)`, `0` sinks) | **`B2 = False`, `B3 = False`** *(spontaneously branched)* |

- **What These Confirmed Measurements Establish (Strictly Limited to Tested Fixtures):**
  1. **Single-Factor `A3a` (`space_gs_iters: 6 -> 24` on `C0`):** Reproducing `C0` within `< 6e-4` across every reported metric rules out `space_gs_iters = 6` inner Gauss-Seidel under-convergence as the cause of `C0`'s 2D non-convergence on this fixture.
  2. **Single-Factor `A3b` (`mfd_p: 1.8 -> 1.0` on `C0`):** Retaining `87.8%` of `C0`'s worst-epoch `slope_PDF_L1` (`0.1029` vs. `0.1171`) and `96.6%` of `C0`'s 8-epoch DAG `mean_TV` (`0.3296` vs. `0.3412`, `47.70%` nontrivial flips) while failing `G_T2_DIST` on both epochs rules out nonlinear Holmgren focusing (`mfd_p = 1.8` vs. linear `1.0`) as the sole driver on `C0`.
  3. **Multi-Factor `A1` (`z0_2d_fixed_dag`, `outlet_mask = 5`):** Failing `G_A1_DAG_PINNED` by `18.8×–23.9×` (`TV = 0.3763`, `flip_nt = 47.78%` vs. `<= 2.0%`; `90.87%` nontrivial flips relative to `z(0)`) proves that a smooth, un-incised convex-upward 2D surface spontaneously branches under coupled fluvial-hillslope evolution and **cannot hold routing topology fixed in unchanged `E0_LOCKED`** (and would independently trigger fail-closed Priority 3 even without `B1 = False`).

---

## 3. Strictly Non-Certifying Exploratory Outputs (Contract-Breaching Roering-OFF Calls)

*Because all `8 / 8` calls in `A2a` and `A2b` breached the frozen `< 1.50` native `40 m` slope contract (triggering `B1 = False`), the figures below are logged **solely for transparency as non-certifying exploratory diagnostics**. They do **not** satisfy `v5.8` Rev 2 validity gates and **must not** be cited as causal proof for or against routing-topology or operator-splitting mechanisms:*

| Contract-Breaching Arm (`D_hill = 0.0`, `max_slope_cpp >= 1.50`) | Native `40 m` `max_slope_cpp` (`n = 10..80`) | `40 vs 80` `RMSE_pw` (`0.5T` / `T`) | `40 vs 80` `mean_z` Shift (`0.5T` / `T`) | `40 vs 80` `60`-Bin `slope_PDF_L1` (`== 36`-bin) | `40 vs 80` Radial RMSE / `q_s` | Worst-`8`-Ep DAG `mean_TV` / `f_flip_nt` | Contract Status |
|---|---|---|---|---|---|---|---|
| **`A2a`** *(single-factor `D_hill = 0` on `C0`)* | `1.6865–1.7713` (`>= 1.50` on `4/4`) | `18.332 / 8.909 m` | `0.244 / 0.240 m` | `0.1034 / 0.0571` | `3.496 / 1.177 m`; `0.667%` | `0.4585` / `52.75%` | **CONTRACT BREACH (`B1 = False`; `B4a = False`)** |
| **`A2b`** *(`3`-factor `D_hill = K_s = V_s = 0`)* | `1.6727–1.8821` (`>= 1.50` on `4/4`) | `9.549 / 2.496 m` | `0.233 / 0.009 m` | `0.0541 / 0.0375` | `4.142 / 0.671 m`; `0.957%` | `0.3903` / `44.95%` | **CONTRACT BREACH (`B1 = False`; `B4b = False`)** |

- **Direct Visual Audit Summary:** Independent pixel-level inspection of the `2 × 3` summary figure (`n_tightbbox_overlaps = 0`, unclipped 2-line Priority 1 suptitle, `100%` numerical parity with logged JSON) confirmed clear display of all `9` `G_T2_DIST` rows on `P1` (including `mean_z_abs`, `A1 r_SW`, and `A1 d_out`), `P3`–`P6` residual/PDF separation, and `P2` turnover clustering *(noting one minor non-blocking cosmetic text overprint on `P2` where physically coincident `C0`/`A3a` overlap and `A2a`'s segment crosses `A1`/`A3b` markers)*.
- **Boundary & Next-Step Implication:** Unchanged `E0_LOCKED` cannot hold routing fixed via smooth 2D geometry (`A1`) or keep `D_hill = 0` canyon walls below `1.50` (`A2a`/`A2b`), so **no mechanism has been separated**. Any future attempt to separate routing-topology updates from time discretization on identical `z0_analytic` and `H_DECEL` coefficients requires a separate, independently reviewed isolated Stage 2 design with explicit DAG-invariance and conservation controls before any implementation or execution.

---

## 4. Governing Lock, Deliverable & Independent Audit SHA-256 Anchors (`6` Core Records)

| Governing Artifact | Role | Verified SHA-256 |
|---|---|---|
| `FROZEN_V58_R2_2D_ROUTING_VS_SPLITTING_DISCRIMINATOR_SPEC.json` | Immutable `v5.8` Rev 2 Machine Spec (`V58RoutingVsSplittingDiscriminatorSpec/2.0`) | `c3d0f7ad79e817ea1df800b9ce6793ff22920593a88ccbf2e10acca7ad9262e2` |
| `V58_R2_PREREGISTRATION_INDEPENDENT_SIGN_OFF.md` | CP62 Pre-Execution Lock Sign-Off (`LOCK_APPROVED_FOR_V58_R2_FUTURE_EXECUTION`) | `4d194d01692dedaaff9acd65c6ceef973027a09aec684d958d3ed4712d9cad1b` |
| `V58_R2_RUNNER_PREEXEC_INDEPENDENT_AUDIT_R2.md` | CP63 Pre-Execution Runner R2 Approval (`APPROVE_V58_R2_RUNNER_FOR_SINGLE_EXECUTION`) | `df205fb4042dbf88bc3d0ba61257af952580480db21f53bc7a9515b2eefbf670` |
| `run_v58_r2_2d_routing_vs_splitting.py` | Executed Locked `24`-Call Runner (`E0_LOCKED` Only) | `25cd249a198af276ba4ea8337087a1a2380f8ce1b36db897b31766f82e6d3ec8` |
| `v58_r2_2d_routing_vs_splitting_summary.json` | Canonical CP63 `24`-Call Priority 1 Output JSON | `e1b3976f41c862f99f99a154213a98873a3dd8ab94a5b335b6ce00396a59470d` |
| `V58_R2_EXECUTION_INDEPENDENT_POST_AUDIT.md` | Separate Post-Execution Numeric & Direct Visual Certification | `120bbc451faa04d30de9adad0001c52860e8876eac672690854920a4f69561f5` |
