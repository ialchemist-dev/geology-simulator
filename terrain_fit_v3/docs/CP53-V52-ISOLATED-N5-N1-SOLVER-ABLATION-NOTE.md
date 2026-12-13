# Public Scientific Benchmark Note — Isolated 1-Factor `N5` (Specific-Discharge) & `N1` (Tangent-Projected $D_\infty$) Solver Ablation (`v5.2`, CP53)

- **Ablation & Independent Review Date (UTC):** `2026-12-13` *(design memo, pre-execution independent lock, out-of-tree compilation, 4-arm execution, independent diff/quantitative/visual audit, and this V2 note were all completed on `2026-12-13 UTC`; supersedes held draft `6f4e2c15`)*
- **Target Documentation Path (Staged Directly Atop `b7ba6bcab8a5c28b36229f7d4205d5f2f2aca1d6`):** `terrain_fit_v3/docs/CP53-V52-ISOLATED-N5-N1-SOLVER-ABLATION-NOTE.md`
- **Epistemic Scope Label:** **`NUMERICAL_AND_FORWARD_PROCESS_BENCHMARK_ONLY`**
- **Binding Independent Verdict:** **`VERIFIED_V52_PARTIAL_IMPROVEMENT_RESIDUAL_BOUNDED__STOP_PATCHING_ROUTE_NEXT`** *(honest partial improvement with zero threshold relaxation; stops Cartesian micro-patching cleanly and routes next to fixed-`dx` `Path C2` identifiability)*
- **Strict Isolation & Preservation Accounting:** All experimental C++ code (`+108 / -2` lines strictly in `2` hunks inside `step_fluvial_imfd_space`, zero ABI edits, zero `B1 alpha_crit` edits, zero compiler warnings under `-Wall -Wextra -Werror`) lived and compiled strictly out-of-tree inside an isolated lab directory (`66.94 s` wall clock). Locked `release_src/engine/space_lem.cpp` (`1239dfd5...`), immutable `libspace_lem_1239dfd52731.dylib` (`8196430a...`), untouched `v4.13` `preflight_gate.py` (`9303194f...`), frozen `v5.1` (`2f28574e...`), all prior hard stops (`CASE_A/B/C/D`, Mount Hillers `v4.21` STOP, permanently spent `CASE_F` Notch Peak, `SYN_4`, `v4.16`, `v4.18`, CP50 Option D1 hold on legacy caches, isolated UI `v4_23`), and `main` remain **100% untouched**.

> **MANDATORY BENCHMARK SCOPE DISCLOSURE (NOT FIELD VALIDATION OR PRODUCTION ENGINE REPLACEMENT):**
> This ablation tests **ONLY** two isolated, pre-locked numerical discretizations on synthetic analytical and closed-domain benchmarks (`v5.1` Rev 3 `B1`–`B5`). Neither intervention replaces the locked engine, and neither provides any evidence of real-terrain calibration, field validation, unique geological history reconstruction, or published replay acceptance.

---

## 1. Pre-Locked 4-Arm Experimental Design & Binding Guards (`PASS`)

Following `v5.1`'s independent isolation of `N5` (`B5` `Q_c ~ dx` multi-grid divergence) and `N1` (`B4b` 8-neighbor star-locking anisotropy), four zero-ABI-drift arms were adjudicated on the **exact unchanged frozen `v5.1` Rev 3 `B1`–`B5` benchmark and thresholds**:
- **Arm 0 (Control):** Unchanged immutable `libspace_lem_1239dfd52731.dylib` (`0.000e+00` bit-exact reproduction of `v5.1` summary `b5868230...`).
- **Arm 1 (`N5` ONLY — Specific-Discharge Normalization):** Scales stream-power discharge on `routing_mode == 2` to grid-invariant $Q_{\text{eff}} = \max(0, Q_c)\cdot(W_{\text{ref}}/w_{\text{cont}})$ (`W_ref = 50.0 m`, `w_cont = dy` for `ny = 1`, `sqrt(dx*dy)` for `ny > 1`) inside `ws.Qm` **ONLY**, while preserving raw `Q_c` inside `f_trap = V_s dA / (Q_c + V_s dA)` per the exact continuum invariance proof ($D_s = (V_s/Q_c)Q_{s,\text{out}} = (V_s/q)q_{s,\text{out}}$).
- **Arm 2 (`N1` ONLY — Trig-Free Tangent-Projected 8-Facet $D_\infty$):** Replaces unweighted Holmgren MFD + biased `mfd_L_eff` on `routing_mode == 2` with Tarboton-style 8-facet steepest descent using trig-free exact tangent weights (`w2 = (h1*s2)/(h2*s1)`, `w1 = 1 - w2`, `L_f = h1*hypot(s1,s2)/s1`), clean `ny == 1`/edge cardinal fallback, and Y-mirror facet-pair averaging via `sym_sum8` (`0 / 10,000` adversarial DAG violations pre-verified).
- **Arm 3 (`N5 + N1` Combined — Conditionally Triggered):** Executed ONLY after Arm 1 and Arm 2 both cleared all non-regression locks and strictly improved their pre-declared primary targets (`4/4` `B5` metrics for Arm 1; both `B4b` dome PA and `45°` L2 for Arm 2).

---

## 2. Complete Audited 4-Arm Quantitative Comparison (Exact Frozen `v5.1` Rev 3 Thresholds)

| Metric / Gate (Frozen Target) | Arm 0 (Immutable Control) | Arm 1 (`N5` Specific-Q ONLY) | Arm 2 (`N1` Tangent $D_\infty$ ONLY) | Arm 3 (`N5 + N1` Combined) |
|---|---|---|---|---|
| **Non-Reg `B1_subcrit–B4a` & Untouched `D8`/`HYBRID` (`<= 1e-12`)** | `0.000e+00` (**PASS**) | `0.000e+00` (**PASS**) | `0.000e+00` (**PASS**) | `0.000e+00` (**PASS**) |
| **Max Fluvial Solid Mass Residual (`< 1e-12`)** | `4.16e-13` (**PASS**) | `3.09e-13` (**PASS**) | `3.54e-13` (**PASS**) | `2.13e-13` (**PASS**) |
| **`V7` Y-Mirror Pure Fluvial / Coupled Roering (`0.0 / < 1e-8 m`)** | `0.0 / 0.0 m` (**PASS**) | `0.0 / 0.0 m` (**PASS**) | `0.0 / 0.0 m` (**PASS**) | `0.0 / 0.0 m` (**PASS**) |
| **Planar `0°/22.5°/45°` `max|S_c - S_0|` (`< 1e-12` on $D_\infty$)** | `1.76e-02` (`17.6%`) | `1.76e-02` | **`9.10e-14`** (**PASS**) | **`9.10e-14`** (**PASS**) |
| **`B4b (mode 2)` Dome Polar Anisotropy (`<= 3.0%`)** | `17.10%` (FAIL) | `13.46%` (FAIL) | **`10.62%`** (`-38%`, FAIL) | `10.97%` (FAIL) |
| **`B4b (mode 2)` Ellipse Relief Drift (`<= 3.0%`)** | `3.49%` (FAIL) | `3.66%` (FAIL) | **`11.04%`** (`+3.16×` worse, FAIL) | `8.07%` (FAIL) |
| **`B4b (mode 2)` `45°` Rot-Back Interior `rel_L2`** | `25.93%` | `23.80%` | `23.03%` | **`18.29%`** (`-29.5%`) |
| **`B5` `40 vs 20 m` Relief Rel. Diff (`<= 3.0%`)** | `20.40%` (`194.5→217.6→273.4 m`) | **`3.89%`** (`5.24×` cut; `231.6→194.4→187.1 m`, FAIL) | `17.77%` (`163.1→195.0→237.1 m`, FAIL) | `12.29%` (`199.6→178.3→158.8 m`, FAIL) |
| **`B5` `40 vs 20 m` Radial-Mean `z_bar` (`<= 3.0%`)** | `23.32%` (FAIL) | **`8.65%`** (`2.70×` cut, FAIL) | `17.42%` (FAIL) | `18.45%` (FAIL) |
| **`B5` `40 vs 20 m` `slope_pdf_L1` (`<= 0.08`)** | `0.786` (FAIL) | `0.326` (`2.41×` cut, FAIL) | `0.678` (FAIL) | **`0.302`** (`-61.6%`, FAIL) |
| **`B5` `40 vs 20 m` Mean Alluvium `H` (`<= 5.0%`)** | `26.74%` (`0.72→1.15→1.57 m`) | `23.72%` (`0.86→1.09→1.43 m`, FAIL) | `23.83%` (FAIL) | **`17.38%`** (`-35.0%`, FAIL) |

*(Untouched pure-diffusion `B4a` (`K_r = K_s = 0`) carries an identical Arm 0 mass residual `1.16e-12` [`Δ = 0.0`] across all four arms, reported transparently.)*

---

## 3. Physical Findings, Visual Audit Confirmation & Stopping Decision

1. **Arm 1 (`N5`) Validated the Continuum Specific-Discharge Diagnosis — Stopping Just Short of `3.0%`:** Normalizing stream-power discharge (`Q_eff`) while preserving continuum-invariant raw `Q_c` in `f_trap` slashed `B5` `40 vs 20 m` relief error **`5.24×`** (`20.40% → 3.89%`) and flipped accelerating upward divergence (`+23.2 m → +55.8 m`) into rapidly damping convergence (`-37.2 m → -7.3 m`), while cutting `z_bar` (`2.70×`) and `slope_L1` (`2.41×`) with exact `0.000e+00` non-regression.
2. **Arm 2 (`N1`) & Arm 3 (`N5 + N1`) Confirmed Both A Priori Cartesian-Lattice Limits:**
   - Exact tangent-projected $D_\infty$ eliminated planar slope bias (`1.76e-2 → 9.10e-14`) and flattened the `+11%` cardinal dome plateau to `+1.5%..+2.5%` (cutting PA `-38%` to `10.62%`), **but** zero cross-streamline numerical diffusion along `45°` diagonal rays versus maximal 2-vertex splitting at `22.5°` incised sharper `-8.5%` diagonal V-notches — tripling ellipse relief drift (`3.49% → 11.04%`).
   - Combining `N5 + N1` in Arm 3 delivered the lowest `45°` `rel_L2` (`18.29%`), `slope_L1` (`0.302`), and `mean_H` (`17.38%`), **yet** reversed `B5` relief convergence (`3.89% → 12.29%`, `199.6 → 178.3 → 158.8 m`) because sharper $D_\infty$ 1-cell thalwegs localize into sub-grid channels where pure `Q_c / h` over-amplifies erosion at `20 m` — directly confirming the sheetflow-to-channel width limit (Pelletier 2010; Perron et al. 2008) on structured Cartesian grids.
3. **Direct Visual Audit Confirmation & Clean Stop on Micro-Patching:** Non-author inspection of all three matched-scale diagnostic figures confirmed the flattened cardinal plateau vs. `-8.5%` diagonal notches (`Fig 1`), Arm 0 upward surge vs. Arm 3 downward thalweg incision (`Fig 2`), and zero-spin scorecard (`Fig 3`). **Decision:** **STOP Cartesian-grid micro-patching here** (locked `1239dfd5` untouched; clearing the final `~4–10%` floor requires explicit channel-width transitions and unstructured Voronoi meshing rather than further Cartesian tweaks).
4. **Independently Endorsed Next Route (Not Executed Here):** Route next inside Standard Sandbox to **fixed-`dx` `Path C2` known-history synthetic inverse identifiability** ($z(T)$ vs. $+Q_s(t)$ vs. $+z(0.5T)$ on unchanged `8196430a`, strictly subcritical `S < 0.85 S_c`, preflight-certified `BC_OPEN4`, varying tectonic history at fixed grid spacing/orientation so `B4b`/`B5` lattice residuals do not confound identifiability), while queueing **`Path B1`** (open-license curated lab flume DEM time-series) as the top external-intake step if later authorized.

---

## 4. Governing Lock, Diff & Independent Audit SHA-256 Anchors (`6` Core Records)

| Governing Artifact | Role | Verified SHA-256 |
|---|---|---|
| `FROZEN_V52_N5_N1_ABLATION_PROTOCOL.json` | Pre-Execution Frozen Machine Protocol (`V52AblationProtocol/1.0`) | `fc5964ec310d138edec303e9b0f6e0f21c5765b9aacfddcc7d7432d95748fc8f` |
| `V52-PREREGISTRATION-INDEPENDENT-SIGN-OFF.md` | Non-Author Pre-Execution Lock Sign-Off (`LOCK_APPROVED`) | `9ec232e9b3101ab6ac8d3bcdadcb9e4b0561859b136212244d0228622005ea08` |
| `v52_exact_diff.patch` | Exact Isolated Experimental Diff (`+108/-2` lines, `2` hunks) | `fe4abda2af86ba2ae090ff1fe9bc55ce082198f25de40101c5ac42c90d1816c9` |
| `libspace_lem_1239dfd52731.dylib` (immutable) | Unchanged Locked Arm 0 Control Binary | `8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9` |
| `v52_ablation_summary.json` | Complete Structured 4-Arm Benchmark Output | `5659db062e989aa939a8009c2a59e14d967a4e15e278141d533428fc432607c7` |
| `V52-INDEPENDENT-QUANTITATIVE-AND-VISUAL-AUDIT.md` | Non-Author Diff, Quantitative & Direct Visual Audit (`3/3` PNGs) | `2b9b3eeaff1110078d825632f47c3587f7ca82530009380a303ae7168a7395a0` |
