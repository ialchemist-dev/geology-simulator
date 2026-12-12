# Public Negative-Results Note — Synthetic Closed-Control Rehearsal (`v4.15`) & Procedural Twin Gate Hard Stops (`v4.16`, `CP38–CP40`)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`VERIFIED_SYNTHETIC_CONTROL_HARD_STOPS__ZERO_VIDEO__ZERO_STAGE2_SOLVER_CALLS`**
  - `CP38` (`v4.15` `SYN_4_CLOSED_HORST`): **`VERIFIED_V415_HONEST_HARD_STOP__EXISTING_SYN4_CONTROL_FAILS_CLOSURE_AND_REGISTRATION_GATES__ZERO_VIDEO_GENERATED`**
  - `CP39` (`v4.16` Rev 2 Spec): **`FEASIBLE_PREREGISTERED_V416_SPEC_APPROVED`** *(design & calculus audit only; `0` solver runs)*
  - `CP40` (`v4.16` Stage 1): **`VERIFIED_V416_STAGE1_M2_HARD_STOP__STAGE2_BLOCKED__ZERO_SOLVER_CALLS`**
- **Scope, Preservation & Non-Overclaiming Disclosure:**
  - **Mechanical Synthetic Diagnostics Only:** `CP38–CP40` test strictly synthetic/procedural drainage-enclosure preflight discrimination, 2D spatial registration, and unchanged forward-PDE mechanics. Across all three checkpoints, there were **zero** external data downloads, **zero** real-world DEM fits, **zero** C++ engine edits (`cRebuildsCount = 0`), **zero** blind-site intakes, and **zero** promotional replay videos.
  - **All Real Hard Stops & Protected Baselines Preserved Untouched:** Real-site hard stops on Hurricane Cliffs (`v4.10`/`v4.11`), Comb Ridge (`v4.12`), and permanently spent Notch Peak (`CASE_F`) remain unchanged, alongside locked `space_lem.cpp` (`1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), immutable compiled library (`8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`), `v3.2` selector (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`), retro dev-set `v3.5` selector (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**), and untouched `v4.13` preflight gate (`9303194fe773bf1d10759d1a7c02f658bcf973b80afff3663a77608306908720`).

---

## 1. CP38 (`v4.15`): Rehearsal on Earlier Phase-2 Synthetic Control `SYN_4_CLOSED_HORST` — Honest Hard Stop

One synthetic control previously qualified only as an earlier Phase-2 synthetic mechanism-recovery control—and **NOT** certified hydrologically enclosed—(`M6_ASYMMETRIC_FAULT_RANGE`, `80×50 @ 80 m = 6.4 × 4.0 km`, `25.6 km²`; known true mechanism separated from display outputs; unchanged immutable `v3.2` binary via direct `ctypes.CDLL`, `cRebuildsCount = 0`, `2.73 s`) was tested under pre-frozen diagnostic Gates 1–3; Gate 4 replay did not run (barred unconditionally by the Gate 1 hard stop).

| Rehearsal Gate | Independently Audited Measurement (`v4.15`, `SYN_4_CLOSED_HORST`) |
|---|---|
| **Gate 1 — Live Untouched `v4.13` Preflight Gate** | **FAIL (`HARD STOP`):** Returned `BLOCK_EVIDENCE_INCONCLUSIVE_OR_MISSING` (`fitAllowed = False`, `gatesTriggered = ['S3', 'S5']`: `22.99 m` pit-bridge from `22.12 m` observation noise + `S5`). |
| **Gate 1 Zero-Pit Counterfactual** | **STILL FAIL (`BLOCK_CLIPPED_AND_OUTLET_INCOMPATIBLE`):** Clearing all `S3` pit flags left `4/4` Priority-Flood (PF) unanimous `TRUNCATED` (`min IoU = 0.99485`), `K = 10` trunks, `3,920.0 m` cumulative inward rim contact across N/S/W rims (including pit-clean South-rim `T5` [`1,840.0 m`, `maxPit = 0.86 m`] & `T9` [`320.0 m`, `maxPit = 0.0 m`]), plus `BC_OPEN_WE` (`outlet_mask = 3`) deflected **`6.55% >= 5.0%`** of full-grid flow (`SIGNIFICANT_NS_WALL_ARTIFACT`). Root cause: `M6` hard-floors along-strike uplift (`amp_mod >= 0.10`), extruding across both North and South walls. |
| **Gate 2 — Unchanged Forward Evolution *(Diagnostic Only)*** | **PASS (`13 / 13`):** `51` PDE snapshots (`0.00..1.00 Ma`, `dt = 0.02 Ma`), `maxStepRelMassResidual = 2.71e-14`, `cumulativeRelMassResidual = 2.06e-16`, `0.0 m` deterministic repeatability & `2×` rate-scaling symmetry, midpoint (`0.50 Ma`) non-morphing `RMS = 118.77 m` (`max = 314.64 m`), monotonic relief `434.40 → 1,328.40 → 1,924.54 m`, exact zero-datum-shift raw Phase-2 RMSE parity (`FULL 108.57 m`, `FIT_55 74.64 m`, `BLIND_25 169.62 m`). |
| **Gate 3 — Two-Scale Matched Overlays (`0 m` & `240 m`) *(Diagnostic Only)*** | **FAIL (`17/18` at `0 m`, `16/18` at `240 m`):** Beat `M0` null strongly on macro fit (`FULL R² = 0.9560 / 0.9715`, `M6/M0 RMSE = 0.1761 / 0.1438`; honest `BLIND_25` north drift `169.62 m` vs `FIT_55 74.64 m` disclosed), but failed `3` checks: non-zero `2D NCC` lag (`[1, -1]` at `0 m`; `[-8, -1]` N–S translational ridge degeneracy at `240 m`) and `FULL chan_disp = 252.03 m > 240.0 m` at `240 m`. |
| **Gate 4 — Replay Video** | **SKIPPED (`0` videos generated):** Gate 1 hard stop barred replay video generation unconditionally. |

---

## 2. CP39 (`v4.16` Spec): Procedural Positive/Negative Twin Preregistration (Design Only)

- **Noise-Free $C^\infty$ Twin Construction (`0` Solver Runs):**
  - Positive closed massif (`PROC_POS_4OPEN_MASSIF`): `7,200 × 6,400 m` (`46.08 km²`), four-open-edge `BC_OPEN4` (`outlet_mask = 15`), dyadic `80 m` (`90×80`) and `40 m` (`180×160`) grids, exact `2 MAX / 1 SADDLE / 0 MIN` Morse topology, and scorecard-independent chiral triad `(P, S, C)` (signed area `Δ = -143,361.9 m²`, chirality `-1`).
  - Negative clipped twin (`PROC_NEG_CLIPPED_TWIN`): bit-exact eastern 1/3 crop (`[4,800, 7,200] × [0, 6,400] m`, `0` pits) orthogonally slicing the primary East-draining incised valley trunk (`V_E`) cleanly across the western border (`x_cut = 4,800 m`).
- **Pre-Execution Calculus Catch:** Independent feasibility review caught a Dirichlet boundary-layer D8 cardinal-locking offset (`~224–244 m` relative to continuous steepest-descent ODE mouths on `V_W`) before any code executed. Rev 2 locked exact D8-vs-ODE bounds cleanly (`FEASIBLE_PREREGISTERED_V416_SPEC_APPROVED`) with zero solver calls.

---

## 3. CP40 (`v4.16` Stage 1): Clean-Surface Gate Hard Stop Before Stage 2

Executed Stage 1 ONLY (`1.28 s`, `0` solver calls, `0` shared-library loads, `0` C++ rebuilds, `0` video; exact `0.0 m` sub-grid crop parity at `80 m` and `40 m`).

| Stage 1 Criterion | Independently Audited Result (`v4.16`, `PROC_POS` & `PROC_NEG` @ `80 m` & `40 m`) |
|---|---|
| **`M1` — Live Untouched Preflight Closure Discrimination** | **PASS (`50 / 50`):** `POS_80m` & `POS_40m` → `PASS_PRESENT_DAY_ENCLOSURE_ONLY` (`fitAllowed = True`, `0` pits, `L_inward = 0.0 m`, `D_rim = 0.0 m`, `4/4` PF `IoU = 1.0000`). Bit-exact `NEG_80m` & `NEG_40m` → `BLOCK_DRAINAGE_CLIPPED` (`fitAllowed = False`, `gatesTriggered = []`, `0` pits [`S3 = False`], `T1 & T2` on `W` rim, `D_rim = 78.97 / 83.59 m`, `drop_80m = 20.09 / 21.10 m`, `L_inward = 720.0 m`, `f_perim = 0.1250 / 0.1233`, `4/4` PF `IoU = 1.0000`). |
| **`M3` — Scorecard-Independent Chiral Registration & Adversarial Probes** | **PASS (`25 / 25`):** Exact `(P, S, C)` triad localized within `0.34–0.80 h <= 1.5 h` (`80 m`: `27.3 / 28.3 / 63.8 m`; `40 m`: `19.8 / 16.8 / 24.9 m`), `chiralitySign = -1`, zero-lag `2D NCC = [0, 0]` (`80 m`, `40 m`, and `80↔40 m` `0.99999955`), and all `5` adversarial transforms (`x_flip`, `y_flip`, `rot_180`, `shift_±2` all 4 dirs, `rot_90/transpose`) cleanly discriminated. |
| **`M2` — Distinct 4-Edge Single-Pixel D8 Dominant Trunk Area** | **FAIL (`M5` HARD STOP):** All `4/4` cardinal edges `{W, E, S, N}` carried trunks `>= 0.50 km²`, exit coordinates matched R2 D8 anchors within `10–70 m`, total edge outflow areas matched continuous sectors within `0.30%–2.92%`, and `80↔40 m` stability was `20–60 m` / `0.07%–0.37%`. However, single-pixel D8 dominant trunk area failed on **`S @ 80 m`** (`0.6144 km² < 1.00` & `< 0.8825 km²`), **`S @ 40 m`** (`0.5392 km² < 1.00` & `< 0.8825 km²`), and **`N @ 40 m`** (`1.4944 < 1.5945 km²` with the north edge draining through two separate north outlet components, `T3` [`1.4944 km²`] and `T5` [`0.5120 km²`]). |
| **Root Physical Cause of `M2` Failure** | The multiplicative Dirichlet envelope $\sin(\pi x/L_x)\sin(\pi y/L_y)$ quenches lateral slopes in the outer collar (`|z_perp / z_par| = O(d_rim)`), shearing outer valley flanks into parallel 1-pixel D8 ribbons rather than concentrating sector outflow into one dominant pixel. |
| **Stage 2 (`M4` — Forward PDE Evolution)** | **BLOCKED / NOT EXECUTED (`0` solver calls):** Halted strictly under `M5` with zero parameter tuning, zero threshold changes, and zero video. |

---

## 4. Explicit Epistemic Boundary

- **What `CP38–CP40` Validate:** Software, routing, boundary-geometry, and fail-closed hard-stop discipline of the untouched `v4.13` preflight gate; objective chiral 2D registration sensitivity; and diagnostic mass-conservation/repeatability checks of the unchanged `v3.2` binary.
- **What `CP38–CP40` Provide ZERO Evidence Of:** Real-world geological calibration, lithologic erodibility recovery, paleodrainage or fault-slip history, robustness to real 3DEP DEM noise, road/bridge pits, or karst sinks, or blind geographic generalization to any unseen field site.

---

## 5. Untracked Local Archive SHA-256 Digests

- `FROZEN_V415_REHEARSAL_SPEC.md`: `135de4b7deb7ff9f263b174916c7b5ccc1d040294be18e281cfdfac3023b5327`
- `FROZEN_V415_REHEARSAL_PROTOCOL.json`: `dc09d693112fa9b80dd03a4f39d528acb5c5be46d387d4668c92e1d3ae436b4d`
- `REHEARSAL_DISPLAY_SUMMARY.json`: `474a61bf4f00d035952d256a036b6df3a6c3b7cdfd99ed4ad417e4291cba6b64`
- `V415-SYNTHETIC-REHEARSAL-INDEPENDENT-AUDIT.md`: `83ce29ff694cfbc25a53c2c3e4035978b5b5ac6dac34e49909e3d0225cace1ba`
- `PREREGISTERED_V416_PROCEDURAL_CONTROL_SPEC.md`: `b8f989807c68259cf87812ed8a7cc4a5e268b86c8b74ec38efd959d698d200a6`
- `PREREGISTERED_V416_PROCEDURAL_CONTROL_PROTOCOL.json`: `8343750642f1f28df584ad13069d74aa5dcc0f9fee7253bf8f4d3441752e99f1`
- `V416-INDEPENDENT-FEASIBILITY-AND-PROTOCOL-AUDIT.md`: `3e29e6c76d410be45a03e3a607388412085f40435f0132ce1768d52e60e5bff5`
- `V416-INDEPENDENT-FEASIBILITY-AND-PROTOCOL-AUDIT-R2.md`: `86d3f16fab994e2558530b913d03ab651d00139598c8a3cdb7b96c1acf2201bf`
- `v416_stage1_receipt.json`: `cae6c3d59e951d4890293bf56c08b43b427c131e0faeac72454158e6493e3f19`
- `V416-STAGE1-INDEPENDENT-AUDIT.md`: `acf3441d27847c9eba7aa4da43ea3d926440dd4bfa7392691a8b12b7e2eb9929`
