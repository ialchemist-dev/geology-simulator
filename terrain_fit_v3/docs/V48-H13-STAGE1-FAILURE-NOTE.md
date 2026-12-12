# Public Diagnostic Note — `H13` South-Boundary Upstream Catchment Inflow Stage 1 Synthetic Failure (`v4.8`)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`STAGE1_FAIL__STOP_NO_HURRICANE_RUN`** *(Pre-Exposure Stage 1 Synthetic Falsification; **`G1.1 = PASS`**, **`G1.2 = FAIL`**, **`G1.3 = PASS`** [non-unimodal caveat], **`G1.4 = FAIL`**, **`G1.5 = FAIL`**)*
- **Scope, Hard-Stop Compliance & Preservation:**
  - **Real Hurricane Cliffs (`CASE_D`) Strictly Unexecuted:** Stage 1 failed 3 of 5 preregistered synthetic gates (`G1.2`, `G1.4`, `G1.5`), triggering the mandatory hard stop (`stage2Executed = false`, `caseDRealAccessed = false`). `H13` is preserved as failed with **zero retuning**, **zero threshold edits**, and **zero real-site runs**.
  - **Zero Engine / Baseline Modifications:** Executed solely via direct `ctypes` load of the unchanged immutable `v3.2` `.dylib` (`8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`; `cRebuildsCount = 0`, `spaceWrapperInSysModules = false`, `evalsUsed == 60 <= 60` per arm/seed, total `1535.72 s`), exercising the existing `space_lem` external boundary inflow API (`setup_inflows`: `Q_ext = r * (u_Q^2 * 10^6 m^2)` over a `sigma = 120 m` Gaussian inflow distribution on the South `FIT 55%` rim). Locked `space_lem.cpp` (`1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), `v3.2` selector (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`), retro dev-set `v3.5` (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**), Notch Peak (`CASE_F`, permanently spent), `v4.6` (REJECTED), and `v4.7` remain untouched.

---

## 1. Preregistered Stage 1 Gate-by-Gate Results (`G1.1–G1.5`)

| Gate | Verdict | Independently Verified Stage 1 Evidence (Synthetic `M1_CAPROCK` Scarp Fixtures, `4.8 × 4.0 km`, `25 m` Eval / `40 m` Search) |
|---|---|---|
| **`G1.1` (Numerical & Anti-Leakage)** | **PASS** | `V18a` off-switch (`u_Q = 0`) bit-exact `0.0 m / 0.0 m`; `V18b` mass closure `maxStepRelMass = 4.31e-13`, `maxCumRelMass = 7.16e-15 <= 1e-12`; `V18c_1` IMFD & `V18c_2` subcritical 10-step Roering y-mirror `0.0 m`; `V18d` dual `W45` anti-leakage `0.0 m / 0.0 / 0.0`. |
| **`G1.2` (Fixture Validity & Forward Sep.)** | **FAIL** | **Closed North-wall rim flow violated `< 0.25 * Q_ext` by `> 8×` on all `4/4` `POS` runs:** `northWallMaxQFrac` = **`2.0815–2.1813`** (post-hoc D8) matching PDE `out_Q` **`2.0797–2.1818`**. **Off-switch `W45` channel separability failed on both seeds (`25 m`):** `POS 9301` `Δchan0 = +8.93 m < 20 m`, `Δchan160 = +9.51 m < 30 m` (`Δrmse0 = +14.55 m`); `POS 9302` `Δchan0 = +5.03 m < 20 m`, `Δchan160 = +15.09 m < 30 m` (`Δrmse0 = +23.43 m`). |
| **`G1.3` (Identifiability)** | **PASS** *(caveat)* | Normalized `[0,1]` `8×8` Fisher at truth: `diag > 0`, `cond(F_2) = 10.01 <= 100`, `cond(F_8) = 106.9 <= 5e4`, `max\|ρ_cov(H13,8)\| = 0.6064 <= 0.85` (`max\|ρ_jac\| = 0.7232`). Cross-seed `9302` 1D argmins: `x_in = 0.76` (`\|Δ\| = 0.04 <= 0.08`), `u_Q = 4.25` (`\|Δ\| = 0.75 <= 0.80`) — **yet globally non-unimodal:** razor trench `x_in ∈ [0.72, 0.76]` (`0.217`) bounded by flat shelves (`0.333–0.348`) and a **`+0.136` bifurcation wall at `u_Q = 2.75` (`0.4644`)**. |
| **`G1.4` (`SYN_POS 9301` Recovery, `25 m`)** | **FAIL** | `3`-seed median `Arm 1` (`24 + 36 = 60` evals) vs `Arm 0` (`60` evals, `B0 = 136.67 m`, `B1 = 62.59 m`, `mass <= 7.45e-13`): `W45 chan_disp @ σ=0 m` `70.97 → 69.58 m` (**`+1.97%` / `+1.40 m`**, fails `>= 15% & >= 12 m`; `2/3` seeds improved); **`σ=160 m` `150.02 → 154.95 m` (`-3.29%` / `-4.94 m` WORSE**, `1/3` seeds improved; `W45_int` `143.65 → 141.69 m`). **Parameter recovery failed:** median `x_in = 0.5370` vs `0.80` (`\|Δ\| = 0.263`), `u_Q = 2.1263` vs `3.5` (`\|Δ\| = 1.374`). Non-deterioration failed on `C_ln_q95_s160` (`0.1790 → 0.2345`) and `D_B_meso` (`0.0334 → 0.1960`). *(RMSE improved `44.36 → 39.02 m` @ `0 m` and `29.89 → 24.16 m` @ `160 m`, showing RMSE improvement can coexist with degraded mesoscale channel placement.)* |
| **`G1.5` (`SYN_NEG 9401` Null, `25 m`)** | **FAIL** | `3`-seed median `Arm 1` vs `Arm 0` (`u_Q* = 0.0`, `B0 = 141.04 m`, `B1 = 62.75 m`, `mass <= 8.34e-13`): median `u_Q = 0.379 <= 1.0`, **but `s = 303` hallucinated `u_Q = 2.8316` (`A_ext = 8.02 km²`)** (seeds `0.335 / 0.379 / 2.832`). **`W45 RMSE` degraded `+8.9%`** @ `0 m` (`39.34 → 42.85 m`) & **`+10.6%`** @ `160 m` (`27.73 → 30.67 m`); **`chan_disp @ 160 m` degraded `+27.4%`** (`106.78 → 136.04 m`; `W45_int` `117.29 → 146.46 m`); `9` non-deterioration checks failed (`RMSE_2pct_s0/s160`, `B_ridge_disp_s0/s160`, `C_slope_l1_s0/s160`, `D_B_sub40`, `D_B_fine`, `D_B_meso`). |

---

## 2. Diagnostic Takeaway & Limitation Scope

- **Why Stage 1 Falsified Fitted South-Rim Inflow (`H13`):** On a West-only (`outlet_mask = 1`) tilted caprock block (`sy = -0.016`, `R_soft = 30.0`), scarp-gully capture inside `FIT 55%` and strong closed North-wall rim routing (`> 2.08× Q_ext`) prevent the South-rim inflow from generating strong `W45` channel separability (`G1.2`). Although local Fisher curvature around exact truth appears well conditioned (`G1.3`), divide-switching creates flat plateaus and a `+0.136` objective barrier at `u_Q = 2.75`, trapping `60`-eval local optimization (`G1.4`) while splitting budget on a null domain induces bedrock under-convergence and phantom-catchment hallucination (`G1.5`).
- **Bounded Conclusion:** These results falsify the preregistered 2-DOF fitted South-rim inflow parameterization (`H13`) under the tested `M1_CAPROCK` synthetic protocol and `<= 60`-eval budget. They do **not** establish whether the actual cached Hurricane Cliffs DEM contains or truncates real upstream trunk drainage — a separate domain-adequacy question that must be audited directly on the cached DEM rather than inferred by fitting synthetic boundary inflow.

---

## 3. Untracked Local Archive SHA-256 Digests

- `HURRICANE-SPATIAL-PLACEMENT-SPEC.md` (Rev 2): `40b74c53ee141875126a338687aebc9c29f489d4ca0c3d162aca10fc588fd3f6`
- `FROZEN_V48_PLACEMENT_PROTOCOL.json`: `79d395ed865dc1f00f2cb43e028a8c0128b75266a03ad08520f28c94a448dfa1`
- `run_stage1_v48_synthetic_screen.py`: `b8c3e1b058025c1e8ca5755ee9c8531722176f35dc45d790a4915d7595e12286`
- `v48_stage1_synthetic_summary.json`: `fa02ba53b5bee6e3ea3851274c36a698c7a66d59ae475cc3d6fb0a27aaa38b84`
- `v48_stage1_fisher_and_basins.png`: `8c18dd1423094e8a4f5bda5b5c5c9cb9fcf0f6a7474552f4059b1bb4de412317`
- `v48_stage1_pos_and_neg_25m.png`: `c2d32c1aadedbbb99e86541ae529e4832f1cc0446860efe55c3b88b0a882092f`
- `V48-STAGE1-INDEPENDENT-AUDIT.md`: `83ddf7880412adfb147c1c64cb0d4abf8dbaba7fc6791e080fa2f0c06cee05a3`
