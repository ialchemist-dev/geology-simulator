# Public Diagnostic Note — `H12a` Surface-Conformal Caprock Stratigraphy Stage-1 Synthetic Hard Stop

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`STOP_H12A_AT_STAGE_1_SYNTHETIC_GATE__ZERO_REAL_CASE_D_EXECUTED`** | **`REPLAY_NOT_WARRANTED`**
- **Scope & Governance Disclosures:**
  - **Pre-Committed Hard Stop Honored (`3 / 14` Checks Passed, `stage1KillGate1Passed = false`):** `H12a` (`lith_conformal = true`, `0` extra DOFs, `0` C++ edits, aligning `lith_dip_deg` and `lith_plunge_y` to `(sx, sy)`) failed Stage-1 synthetic screening and was halted immediately. It is preserved as **FAILED** with **no post-failure retuning or retry under `H12a`'s name**.
  - **Zero Real-Site or Blind Access:** **ZERO** Stage-2 runs on real `CASE_D_HURRICANE_BUFFER`, **ZERO** reads of `UGS M-293DR`, **ZERO** Notch Peak (`CASE_F`, permanently spent) or new blind-site access, and **ZERO** map/binary/raw-data redistribution.
  - **Unmodified Locked Baselines:** Executed directly on the exact immutable compiled binary `libspace_lem_1239dfd52731.dylib` (`sha256: 8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`). Locked `v3.2` (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`) and undefeated retrospective dev-set `v3.5` (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**) remain untouched.

---

## 1. Stage-1 Synthetic Verification (`V17a–d`) & Positive Numerical Properties

Recorded honestly without overclaiming, `H12a` passed all four numerical/integrity checks (`V17a–d: 4 / 4 PASS`) and improved local Fisher conditioning around truth:
- **Numerical & Anti-Leakage Verification (`V17a–d`):** `V17a` off-switch parity `0.0 m / 0.0` `hard_frac`; `V17b` mass closure `2.18e-13` step / `6.46e-16` cumulative (`120 × 100 @ 40 m`); `V17c` y-mirror symmetry `0.0 m` (`1.87e-14` `hard_frac`) on pure IMFD (`D = 0`) and `9.75e-10 m` (`1.51e-11` `hard_frac`) on coupled 2D Roering (`D = 0.02`, matching pre-existing immutable `v3.2` sequential PCG reduction order); `V17d` exact `0.0 m / 0.0` dual anti-leakage across `W45` DEM poisoning, `W45` map scrambling, and baseline fits.
- **Local `6 × 6` Fisher Conditioning Around Truth:** Under `DEM + FIT-Map`, `H12a` improved condition number `1.87×` (`60.95 → 32.58`) and lowered worst pairwise correlation (`0.6909 → 0.5748 <= 0.85`); under `DEM-only`, condition number improved `911.37 → 833.10` (`max|ρ| = 0.7741 <= 0.85`).
- **NW Hanging-Wall `FP` & Slope Realism:** Across `25 m` `SYN_CAPROCK_CEILING`, `H12a` cut NW hanging-wall false-positive bedrock exposure from `68.8%–69.2%` to **`0.0%`** (3-seed median) and cut `W45` Slope PDF `L1` by **`-48.1%`** (`S1_DEM: 0.5061 → 0.2629`) / **`-47.4%`** (`S1_MAP: 0.5056 → 0.2662`).

---

## 2. Three-Way Diagnosis of Stage-1 Hard-Stop Failures (`11 / 14` Checks Failed)

| `SYN_CAPROCK_CEILING` `25 m` `W45` (`3`-Seed Medians; `B0 = 143.88 m`, `B1 = 69.52 m`) | `W45` Outcrop IoU | `W45` Contact Ch Mean | `W45` NW HW `FP` | `W45` DEM RMSE (`R²`) | `W45` Slope `L1` | Param Abs Err Med (`ltr / lt / W`) |
|---|---:|---:|---:|---:|---:|---|
| `M_strat_naive` (1D FIT thresh `1356.49 m`) | **`0.3763`** | `326.47 m` | — | — | — | — |
| `M_strat_plane_FIT` (3-param 2D FIT plane) | `0.3557` | `353.95 m` | — | — | — | — |
| **Legacy `v3.5` `S0_DEM`** (`s101/202/303`) | `0.2323` | `249.75 m` | `68.8%` | **`33.99 m`** (`0.935`) | `0.5061` | `8.92 / 22.07 / 44.17 m` |
| **Legacy `v3.5` `S0_MAP`** (`w_map = 0.08`) | `0.2324` | `249.81 m` | `69.2%` | **`33.97 m`** (`0.935`) | `0.5056` | `8.89 / 22.32 / 43.79 m` |
| **`H12a` `S1_DEM`** (`lith_conformal = true`) | **`0.0281`** | `424.82 m` | **`0.0%`** | `37.67 m` (`0.920`) | **`0.2629`** | `16.96 / 20.32 / 54.78 m` |
| **`H12a` `S1_MAP`** (`w_map = 0.08`) | **`0.0319`** | `425.48 m` | **`0.0%`** | `35.19 m` (`0.930`) | **`0.2662`** | `17.87 / 20.26 / 46.73 m` |

1. **Invalid Synthetic Fixture (Experimental-Design Failure — Explicitly NOT Used to Bypass Hard Stop):** Locked `SYN_CAPROCK_CEILING` truth (`seed = 8881`, `K_hard1* = 6.0e-7`, `R_soft* = 45.0` → `K_soft* = 2.7e-5`, `lith_top_rel* = 10.0 m`, `lith_thick* = 85.0 m`, `W_tot* = 260.0 m`, `sx* = +0.012`, `sy* = -0.014`) eroded too slowly to strip the broad footwall plateau, failing its own pre-committed truth-realism pre-check (`fwExposedFIT55 = 28.8%`, `fwExposedW45 = 38.8% < 65%`; `hwExposedFIT55 = 6.1%`, `hwExposedW45 = 21.8% > 5%`). Direct visual inspection of the `25 m` figure confirmed Bed 1 cropped out only in narrow chaotic NW–SE gullies rather than a stripped plateau cap. This experimental-design failure is logged transparently and **not used to excuse genuine model/optimizer failures**.
2. **Genuine Horizontal-Bed Non-Regression Failure (Real Model Trade-Off):** On existing flat-caprock benchmark `SYN_2_CAPROCK_FAULT` (genuinely horizontal `lith_dip_deg = 0°` beneath gentle `sx = +0.005, sy = -0.005` tilt), hard-wiring conformal `H12a` preserved `#1` `M1_CAPROCK_FAULT` selection (`J_p3 0.3986 → 0.3129`, `L_cv 0.5435 → 0.3314`) and raised `W45` outcrop IoU (`0.1447 → 0.3396`, Chamfer `220.14 → 64.16 m`), yet degraded withheld `W45` DEM RMSE by **`+3.44%`** (`81.33 → 84.13 m > +2.0%` gate). Thus conformal stratigraphy cannot blindly replace horizontal `M1_CAPROCK_FAULT`; if ever revisited, horizontal and conformal bedding must compete as separate models.
3. **Conformal Burial Zero-Gradient Basin Trap (Real Local-Optimizer Failure):** Under `<= 60`-eval local Powell with `v3.5`-identical bounds (`lith_top_rel ∈ [-8.0, 28.0]`), `2 / 3` seeds (`s101`, `s303`) drove `lith_top_rel` to `+26.96–27.93 m`, burying Bed 1 below plateau incision depth (`w45FwExposed = 3.4%–3.6%`), collapsing `25 m W45 IoU` to `0.0281 / 0.0319` (`Ch = 424.82 / 425.48 m`, failing both `S0` and naive baselines `M_strat_naive / M_strat_plane_FIT`). By contrast, shallow-start `s202` under `S1_MAP` landed near truth (`lith_top_rel = +10.42` vs `10.0 m`, `lith_thick = 87.02` vs `85.0 m`, `W_tot = 271.54` vs `260.0 m`; `W45 RMSE = 26.19 m`, `R² = 0.961`, `Ch = 119.33 m`), though chaotic gully-branch shifts on the unstripped fixture still capped its `W45 IoU` at `0.1984`.

---

## 3. Untracked Local Archive SHA-256 Digests

- `FROZEN_H12A_PROTOCOL.json`: `ca12350b739426ddca12a9cef585ce448eda1193e2a76470bf1a8cd502f271af`
- `run_stage1_h12a_synthetic_screen.py`: `77a04f5ebf7e43ee2b3cb51139a9213cbfd02f99743eb12aa24874719b8a735b`
- `stage1_h12a_synthetic_summary.json`: `4d389a38cab65b0290d661d17b1d035f53a02e6f1ff28c75fd90d38b11925228`
- `stage1_syn_caprock_ceiling_25m.png`: `e384a07c0e09b44f0288b13d698f6e166388eee8d02cbde77cd25ea71e477a11`
- `H12A-STAGE1-SYNTHETIC-INDEPENDENT-AUDIT.md`: `92d9294cffd0f86627a56414314372d53ea5de1cb431d2ef208b9697ced03174`
