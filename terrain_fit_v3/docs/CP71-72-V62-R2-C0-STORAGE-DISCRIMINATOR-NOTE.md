# Public Scientific Benchmark Note — `v6.2` Rev 2 `C0` Storage-Transition Discriminator (`CP71–72`)

- **Design, Execution & Independent Audits Date (UTC):** `2026-12-13` *(CP70 Rev 1 HOLD audit, CP71 Rev 2 preregistration lock sign-off, CP72 first-pass pre-execution runner audit, single `16`-call unchanged-binary run, separate post-execution numeric and direct visual certification, and this public note were all completed on `2026-12-13 UTC`)*
- **Target Documentation Path (Staged Directly Atop Native `471ad03d5b4c117e8dc1fa702943f4faa8525774`):** `terrain_fit_v3/docs/CP71-72-V62-R2-C0-STORAGE-DISCRIMINATOR-NOTE.md`
- **Epistemic Scope Label:** **`SYNTHETIC_C0_STAGE1_STORAGE_TRANSITION_DISCRIMINATOR_ONLY`** *(strictly synthetic forward-only unchanged-binary diagnostic on `C0` Stage 1 `T = 0.50 Ma`; **zero** unique-mechanism inference from joint ablations; **zero** claims of natural/field terrain accuracy, calibration, inverse fitting, engine edits, or replay acceptance)*
- **Binding Independent Audit Verdicts:**
  - **CP71 Pre-Execution Preregistration Sign-Off (`0` Solver Calls, `6/6` Static/Mock Contract Tests PASS):** **`LOCK_APPROVED_FOR_V62_R2_FUTURE_EXECUTION_GATE`**
  - **CP72 Pre-Execution Runner First-Pass Audit (`0` Solver Calls, `7/7` Mock Preflight Tests PASS):** **`APPROVE_V62_R2_RUNNER_FOR_SINGLE_EXECUTION`**
  - **CP72 Separate Post-Execution Numeric & Direct Visual Audit (`0` Extra Solver Calls):** **`CERTIFIED_V62_R2_EXECUTION_AND_PRIORITY5_VERDICT`**
  - **Certified Canonical `16`-State Verdict (`(B1, B2, B3, B4) = (True, False, False, False)`):** **`Priority 5: STORAGE_TRANSITIONS_RULED_OUT__DYNAMIC_2D_IMFD_ROUTING_OR_HF_SPLITTING_DOMINATES`** (`subcode = B4=False`, `priority5_modifier = MOD_STORAGE_NEGLIGIBLE`)
- **Strict Purity & Preservation Accounting:** CP72 executed **exactly `16 / 16` declared raw C forward calls** (`18.272 s <= 60.0 s`, `28 / 28` startup & shutdown locks exact, `0` optimizer calls, `0` C++ rebuilds, `0` `solve_ivp` calls, `0` retries/retuning, `0` threshold relaxations, `0` external downloads) strictly on unchanged immutable `E0_LOCKED` (`8196430a...`). All prior locks and holds remain untouched (`v6.1` CP68–69 `OAB-1`, CP70 `v6.2` Rev 1 HOLD, `v5.9` Stage 2 HOLD, `v6.0` `F1` HOLD, CP60/CP63/Path C3 hard stops, legacy blocked Utah windows `CASE_A`–`CASE_D`, Mount Hillers `v4.21` STOP, permanently spent `CASE_F` Notch Peak, `SYN_4`, `v4.16`, `v4.18`, `Path B1-M0`, isolated UI `v4_23`), locked baselines, and `main`.

> **MANDATORY NON-OVERCLAIMING & SAMPLING LIMITATION DISCLOSURE:**
> 1. **No Unique Mechanism Inferred From Joint Ablations:** Perturbing `phi: 0.25 -> 0.0` (`A_NO_PHI`) simultaneously modifies `6` coupled terms across hillslope capacity/deposition and fluvial `1/(1 - phi)` rates (`+76.19%` bare-headwater `K_net` shift, `-25%` alluvial `K_net`/`B_imp`/`H`-ODE rates, `33.3%` bare-cell deposition overshoot); setting `V_s = 0, phi = 0, K_r = K_s = K_eff` (`A_NO_STORAGE`) jointly removes alluvial deposition, porosity coupling, and the `3×` colluvial erodibility contrast at steady-state matched `K_eff`. Priority `5` rules out storage transitions as sufficient to restore `G_DIST` on `C0` Stage 1, while **leaving dynamic 2D IMFD routing-DAG switching (Option 1) and `[H, F]` Lie-Trotter splitting (Option 3) unseparated without a C++ test**.
> 2. **Quarter-Checkpoint Slopes vs. Continuous Trajectory Bounds:** Slope safety (`< 0.765`) was verified across all `16 × 5 = 80` recorded quarter-horizon snapshots (`t ∈ {0.0, 0.125, 0.25, 0.375, 0.5} Ma`, `record_stride = n_steps // 4`). Discrete `0.125 Ma` checkpoint checks are **not** continuous every-step trajectory bounds.

---

## 1. Protocol Summary & Closure of CP70 Audit Defects (`CP71–72`)

1. **Why `v6.2` Rev 2 Was Designed (`CP71`):** Following CP69's certification of standalone pure 2D Roering diffusion (`OAB-1`, `K_r = K_s = 0, H === 0`), `v6.2` tested whether alluvium/colluvial storage transitions (`phi` porosity coupling and `V_s = 2.4` alluvial transport) drive `C0`'s unresolved 2D `dt`-sensitivity on unchanged `E0_LOCKED` (`8196430a...`). After CP70's independent HOLD caught `3` defects (`V62-D1` 6-site `phi` overclaim, `V62-D2` Shobe `1.64×` `K_eff` confounder + `record_stride = 0` transient slope blindness, `V62-D3` incomplete `SimConfig` & missing `eval_g_budget`), `v6.2` Rev 2 closed all `7/7` items with zero threshold relaxations:
   - **`4` Arms × `4` Timestep Ladders (`16` Calls, `128 × 128`, `dx = 40 m`, `T = 0.50 Ma`, `n ∈ {40, 80, 160, 320}`, `dt ∈ {12500, 6250, 3125, 1562.5} yr`):**
     * `C0_STG1`: Failing-reference anchor (`K_r = 1.8e-5, K_s = 5.4e-5, V_s = 2.4, phi = 0.25, D_hill = 0.036, mfd_p = 1.8`).
     * `A_NO_PHI`: Coupled 6-site porosity ablation (`phi: 0.25 -> 0.0` only).
     * `A_NO_STORAGE`: Steady-state Shobe (2017) `K_eff`-matched storage-off arm (`K_r = K_s = K_r / 1.64 = 1.097561e-5, V_s = 0.0, phi = 0.0, D_hill = 0.036`), controlling the gross `1.64×` relief-collapse confounder while explicitly disclosing early-Stage-1 transient differences.
     * `NC_PURE_DIFF`: Unconditionally stable passing control (`K_r = K_s = V_s = 0.0, D_hill = 0.11, phi = 0.25`, matching CP60 `NC2`).
2. **Pre-Execution Non-Author Verification (`0` `.dylib` Calls):** Fresh pre-execution audit (`65fe233a...`) approved the CP72 runner on the first pass (`0` blockers, `7/7` mock preflight PASS pre- & post-report), verifying exact LP64 ABI (`90`-field `728 B` `SimConfig` zero-initialized across all `51/51` inactive fields, `14`-field `104 B` `SimDiagnostics`, `13`-arg `run_space_lem` with `max_snaps = 5`), `28/28` locks, exact-zero / `1e-12`-relative comparability, `9/9` corrupt-config fail-closed evaluators, `16`-call / `60 s` pre- & post-call watchdog, and crash-proof JSON-before-PNG visuals.

---

## 2. Independently Certified `16`-Call Execution Results (`CP72`)

All **`28 / 28` startup & shutdown locks** matched bit-for-bit (`16 / 16` raw C calls in `18.272 s <= 60.0 s`), all `16 × 90 = 1,440` `SimConfig` fields and `init_R` / `rim` hashes verified exact, and all **`16 × 5 = 80` quarter-checkpoint frames** cleared `G_SAFETY_ALL16` (`snapshots_written == 5`, `snap[4] === out_eta` & `out_H` to `0.0 m`, `qckpt_max_slope_cpp[4] == diag_max_slope_final` exact, global max slope `0.5924 < 0.765`, `max_step_rel_mass_residual <= 1.460e-12 <= 1e-11`, `cum_mass_residual <= 2.648e-15 <= 1e-11`). CP60 `z(0.5T)` parity held to `<= 7.92e-15 m` on `NC_PURE_DIFF` and `<= 8.53e-14` on `C0_STG1`:

| Arm (`160 vs 320` Finest Pair, `80 m` Coarsened) | `RMSE_80m` `40v80 / 80v160 / 160v320` (m) | `p_pair` (`80..320`) | `slope_L1` (`<= 0.05`) | `radial` (`<= 2.0 m`) | `hypso_z` (`<= 2.0 m`) | `mean_z_abs` (`<= 1.5 m`) | `qs_rel` (`40v80 -> 160v320`) | `mean_z(320)` / `R_98(320)` (m) | Peak `face_grad` (`< 0.765`) | `4`-Ckpt DAG `mean_TV` / `f_flip` | `G_DIST` / `G_PW` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| **`C0_STG1`** *(Failing Anchor)* | `15.427 / 18.546 / 13.635` | `0.444` | `0.1171` (`2.34×`) | `2.808` (`1.40×`) | `1.811` | `1.389` | `0.0217 -> 0.0149` | `117.44 / 240.43` | `0.5615` | `0.309 / 40.4%` | **FAIL (7/9) / FAIL** |
| **`A_NO_PHI`** *(`phi: 0.25 -> 0`)* | `14.395 / 19.083 / 15.158` | `0.332` | `0.0975` (`1.95×`) | `3.805` (`1.90×`) | `2.482` | `1.863` | `0.0166 -> 0.0175` | `118.60 / 242.47` | `0.5637` | `0.285 / 37.6%` | **FAIL (4/9) / FAIL** |
| **`A_NO_STORAGE`** *(`K_eff`-Matched)* | `9.298 / 6.120 / 4.003` | `0.612` | `0.0600` (`1.20×`) | `1.317` | `1.169` | `1.007` | `0.0180 -> 0.0092` | `152.24 / 263.69` | `0.4806` | `0.051 / 6.8%` | **FAIL (8/9) / FAIL** |
| **`NC_PURE_DIFF`** *(Passing Control)* | `0.174 / 0.087 / 0.044` | `0.996` | `0.0048` | `0.046` | `0.044` | `0.030` | `0.0044 -> 0.0011` | `210.58 / 252.58` | `0.5924` | `null` | **PASS (9/9) / PASS** |

- **Key Diagnostic Contrast & Direct Visual Audit:**
  1. **`A_NO_PHI` (`B2 = False`):** Removing `phi = 0.25` degraded `G_DIST` (`4/9` vs. `7/9` on `C0_STG1`; `radial = 3.805 m`, `hypso_z = 2.482 m`, `mean_z_abs = 1.863 m`, `RMSE_80m = 15.158 m`), ruling out coupled porosity removal as a fix.
  2. **`A_NO_STORAGE` (`B3 = False`, `B4 = False`, `MOD_STORAGE_NEGLIGIBLE`):** Matching steady-state `K_eff` prevented CP63 `A2b`'s relief collapse (`mean_z = 152.24 m [+29.62%]`, `R_98 = 263.69 m [+9.67%]`, matching CP71's early-Stage-1 transient caveat), slashed `RMSE_80m` by `-70.64%` (`13.635 -> 4.003 m`) and `4`-checkpoint DAG `mean_TV` by `-83.5%` (`0.309 -> 0.051`), and cleared `8 / 9` `G_DIST` sub-gates — yet STILL failed `G_DIST` on `slope_L1 = 0.060048 > 0.050` (`ratio = 0.5127 > 0.50`, missing `MOD_STORAGE_PARTIAL_REDUCTION` by `+0.0127`) and failed `G_PW` (`4.003 m > 1.0 m`, `max|dz| = 26.854 m`).
  3. **Direct Visual Audit (`PASS`):** Independent pixel-level inspection of the `2 × 2` figure (`2,511 × 1,798 px`, `0.376 MB <= 3.5 MB`, `n_tightbbox_overlaps = 0`, `suptitle_in_canvas = True`, `intra_panel_annotation_bbox_overlap = 0`) confirmed `100%` verbatim JSON-to-figure parity across all `4` panels (`3` minor non-blocking cosmetic notes recorded transparently: `P3` callout edge touching SW dotted frame cleanly, `P3` showing `A_NO_STORAGE` map + `Ref C0_STG1` box per approved runner, and closely overlaid `C0_STG1`/`A_NO_PHI` curves on `P4` matching `<= 0.005` difference).

---

## 3. Bounded Interpretation & Priority 5 Stopping Rule

- **What Is Ruled Out (Strictly on `C0` Stage 1):** Neither coupled porosity removal (`A_NO_PHI`) nor `K_eff`-matched alluvial/colluvial storage removal (`A_NO_STORAGE`) restores `G_DIST` or `G_PW` on `C0` Stage 1 (`(B1, B2, B3, B4) = (T, F, F, F)`).
- **What Remains Open:** Dynamic 2D IMFD routing-DAG updates (Option 1) and `[H, F]` Lie-Trotter splitting (Option 3) remain unseparated without a C++ test; the `-70.6%` pointwise / `-83.5%` DAG reduction on `A_NO_STORAGE` is jointly confounded across `V_s = 0`, `phi = 0`, `K_s = K_r = K_eff`, and `+29.6%` higher transient relief; and no field/natural-terrain calibration is implied.
- **Stopping Rule Triggered:** Stop open-ended synthetic iteration (`0` `v6.2` Rev 3), freeze an explicit fixed-`dt` numerical uncertainty interpretation, and evaluate next admissible DEV / physical-flume evidence strictly under unchanged `v4.13` preflight and `F0–F5` QC gates (never reopening blocked legacy Utah windows, Mount Hillers, or spent Notch Peak).

---

## 4. Governing Lock, Deliverable & Independent Audit SHA-256 Anchors (`6` Core Records)

| Governing Artifact | Role | Verified SHA-256 |
|---|---|---|
| `FROZEN_V62_R2_C0_COUPLING_DISCRIMINATOR_SPEC.json` | Immutable `v6.2` Rev 2 Machine Spec (`V62R2C0CouplingDiscriminatorSpec/2.0`) | `bf69dc5f65f36a05957213843660d40ea5d2bd9e8b95f2e0a939369479547445` |
| `V62_R2_C0_COUPLING_DISCRIMINATOR_INDEPENDENT_AUDIT.md` | CP71 Pre-Execution Lock Sign-Off (`LOCK_APPROVED_FOR_V62_R2_FUTURE_EXECUTION_GATE`) | `772c9518c39fab3c6d8c5a68d7be44abd525154ce85b2109b5d7b8e60868079a` |
| `V62_R2_RUNNER_PREEXEC_INDEPENDENT_AUDIT.md` | CP72 First-Pass Pre-Execution Runner Approval (`APPROVE_V62_R2_RUNNER_FOR_SINGLE_EXECUTION`) | `65fe233a1d54e9780af464c30b2482191eb8e8f114b642bce8b3b9ee0df9c279` |
| `run_v62_r2_c0_coupling_discriminator.py` | Executed Locked `16`-Call Runner (`E0_LOCKED` Only) | `adcf2311467e549ba3c5dec05dd3c1f80fcdd985a1d4924d305c69f63a46773d` |
| `v62_r2_execution_summary.json` | Canonical CP72 `16`-Call Priority 5 Output JSON | `c9c9c8ac22bff36ec2b8f563c15bfb2059bdc68048ace978f6eb5dec999a0fa1` |
| `V62_R2_EXECUTION_INDEPENDENT_POST_AUDIT.md` | Separate Post-Execution Numeric & Direct Visual Certification | `be85a1b17608fa591960f424008908728a4efed9aac78f0575d70770bec8fae5` |
