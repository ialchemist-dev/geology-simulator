# Public Scientific Benchmark Note — Multi-Path Direction Pivot & Independent Clean-Room Solver Fidelity Audit (`v5.1`, CP52)

- **Benchmark & Independent Review Date (UTC):** `2026-12-13` *(multi-path selection, pre-execution Rev 1–Rev 3 locks, CPU-only execution, independent quantitative & direct visual audit, and this V2 note were all completed on `2026-12-13 UTC`; supersedes held draft `f091ad6d`)*
- **Target Documentation Path (Staged Directly Atop `84f26470158a2ca289eb9993429f4822bc597483`):** `terrain_fit_v3/docs/CP52-V51-INDEPENDENT-SOLVER-FIDELITY-BENCHMARK-NOTE.md`
- **Epistemic Scope Label:** **`NUMERICAL_AND_FORWARD_PROCESS_BENCHMARK_ONLY`**
- **Binding Independent Verdict:** **`VERIFIED_V51_DIAGNOSTIC_DEFECTS_ISOLATED_ROUTE_NEXT`** *(`5 / 8` pre-locked sub-gates PASS to near-machine accuracy; `3 / 8` isolate concrete line-numbered engine defects under `DIAGNOSTIC_FAIL_DEFECT_ISOLATED` with zero threshold relaxation)*
- **Purity & Strict Preservation Accounting:** Executed in `15.36 s` CPU-only via direct `ctypes.CDLL` binding to the unchanged immutable `libspace_lem_1239dfd52731.dylib` (`0` C++ rebuilds, `0` edits to locked `space_lem.cpp`, `0` external downloads, `0` shared engine code in clean-room `ref_space_scipy.py`). All prior scientific hard stops (`CASE_A` Willow Creek `v4.24`, `CASE_B` Mona Fan, `CASE_C` Comb Ridge `v4.12`, `CASE_D` Hurricane Cliffs `v4.9–v4.11`, Mount Hillers `v4.21` Gate 0 STOP, permanently spent `CASE_F` Notch Peak, `SYN_4`, `v4.16`, `v4.18`, CP50 Option D1 conservative hold on legacy caches, isolated UI `v4_23`, and `main`) remain untouched.

> **MANDATORY BENCHMARK SCOPE DISCLOSURE (NOT FIELD VALIDATION OR GEOLOGICAL REPLAY):**
> This benchmark evaluates **ONLY** analytical PDE accuracy, transient time-integration convergence, 2D rotational invariance, and multi-grid spatial convergence of the locked `SPACE 1.0 + Roering` forward solver against published closed-form solutions and an independent clean-room Python/NumPy/SciPy reference solver. Passing or failing provides **ZERO** evidence of real-terrain calibration, field validation, unique geological history reconstruction, or published replay acceptance.

---

## 1. Multi-Path Evaluation & Why Unified `Path B2 + C1` (`v5.1`) Executed First

Four independent paths (plus fallback `Option D`) were evaluated on time/cost, sandbox executability, disconfirming evidence, and explicit falsifiable outcomes before execution:
1. **Path A (New Instrumented `DEV_ONLY` Public Field Catchment):** Highest long-term field relevance (e.g., compact federal experimental weir basins or closed headwater rapidly incising tephra catchments), but blocked on external low-volume workunit `QL`/`GEOID` Gate 0 intake (`~50–70%` prior hard-stop risk across metrology, `preflight_gate.py`, and `RS0–RS6`).
2. **Path B1 (Curated Public Measured Lab Flume Time-Series DEMs):** Known closed-box BCs and multi-epoch measured evolution ($|\Delta z| \gg \text{LoD}_{95}$), but blocked on external curated archive/license intake and subject to silica/sand material mismatch vs. bedrock–alluvium `SPACE 1.0`.
3. **Unified `Path B2 + C1` (`v5.1` — Selected #1, Executed Now):** Immediately executable locally (`0` fetches, `0` C++ rebuilds), directly testing six previously untested numerical approximations in locked `space_lem.cpp` against published Shobe et al. (2017, *GMD* 10, 4577–4604) & Roering et al. (1999, *WRR* 35, 853–870) theory plus an independent clean-room SciPy `Radau` & full-Jacobian sparse-direct `spsolve` reference solver.
4. **Path C2 (Known-History Synthetic Inverse Identifiability — Queued #2):** Tests single-snapshot $z(T)$ equifinality vs. outlet sediment flux $Q_s(t)$ and mid-epoch surface $z(0.5T)$ on a closed Nyquist-safe twin-lobe dome + rotated out-of-sample control; properly sequenced **after** `v5.1` bounds forward rotational and resolution error. *(Optional `Path D` workflow UI remains fallback only.)*

---

## 2. Pre-Execution Preregistration Discipline & Live Preflight Certification (`8 / 8 PASS`)

- **Three Pre-Execution Independent Sign-Offs (Zero Threshold Relaxations):** Independent R1 review caught five algebraic/specification bugs before any solver call (`B3` knickpoint transit-time overrun and `tau_H = 14.9 yr` stiffness; `B4` pre-run ellipse boundary asymmetry; `B2` steady-state $K_{\text{net}} > 0$ proof & `ny = 3` side-wall artifact; `B1` equilibration duration & FV `L_eff = 1005 m`; `B5` binning spec). After R2 approval, live untouched `v4.13` `preflight_gate.py` halted cleanly **before any 2D `.dylib` call** when `B4b`'s dead-flat `< 1e-5` outer apron tripped Barnes `eps_pf = 1e-5` (`f_pit = 0.418`) and `B5`'s unchanneled divergent dome dropped below `0.10 km²` per spoke at `40/20 m`.
- **Rev 3 Pre-2D Geometry Resolution:** Adding a strictly radially symmetric conical apron (`0.002 * max(0, R_corner - r)`, `0.000%` intrinsic azimuthal bias) to `B4b` and four smooth convergent trunk valleys (smooth across all evaluated grid cell centers `r_min >= 14.1 m`) to `B5` achieved **`8 / 8` live `PASS_PRESENT_DAY_ENCLOSURE_ONLY`** certifications (`L_in = 0.0 m`, `f_pit = 0.0000`, `minIoU = 0.994–1.000` on `B4b`/`B5`; `f_pit = 0.0342`, `minIoU = 0.8944` on `B4a`) prior to any 2D solver execution.

---

## 3. Complete Audited `v5.1` Gate Results (`5 / 8 PASS`, `3 / 8 DIAGNOSTIC_FAIL_DEFECT_ISOLATED`)

| Sub-Gate | Independent Truth / Simple Baseline | Audited Numeric Result | Frozen Threshold | Disposition |
|---|---|---|---|---|
| **`B1_subcritical`** (`E* ∈ {0.5, 2, 4, 8}`) | Exact Roering (1999) Eq. 8 on FV `L_eff = 1005 m` vs. linear diffusion ($S_c\to\infty$) | `rel_L2(z) <= 0.0012%`, `rel_L2(S) <= 1.94e-6`, stationarity `<= 5.2e-8`; **`58,208×`** better than linear baseline at `E*=2` (`37.65%`) | `rel_L2 < 2.0%`, `> 5×` vs linear | **`PASS`** |
| **`B1_alpha_crit_probe`** (`E* ∈ {16, 24, 32, 40}`) | Exact Roering (1999) Eq. 8 (`S*/S_c < 1.0`) | **`E*=32`: `max S/S_c = 1.0469 > 1.0`** (`3.18%`); **`E*=40`: `max S/S_c = 1.0978 > 1.0`, `rel_L2(z) = 5.57%`** (`+29.07 m` overshoot) | `rel_L2 <= 5.0%` AND `max S < S_c` | **`DIAGNOSTIC_FAIL_DEFECT_ISOLATED`** (`space_lem.cpp:1712–1730`) |
| **`B2a_shobe_steady_state`** (`V/r ∈ [0, 15]`, `D8` & `IMFD`, `ny=1`) | Exact Shobe (2017) Eqs. 30–36 vs. detachment baseline (`V=0`) | `10 / 10` runs: `rel_L2(S) <= 4.17e-8`, `rel_L2(H) <= 5.62e-9`, `rel_L2(Q_s) <= 2.12e-8`, mass `<= 9.46e-15`; **`2.11e7×`** over `V=0` at `V/r=15` | `S, H < 2.5%`, `Q_s < 1.5%`, mass `< 1e-11` | **`PASS`** |
| **`B2b_transient_Knet_neg`** (`V/r=15`, bare bedrock `H0=0`) | Clean-room stiff `Radau` (`rtol=1e-9`) while `K_net < 0` fires on `8/24` cells | `n=320`: **`rel_L2(eta) = 0.0019%`, `rel_L2(H) = 0.0041%`**, mass `2.13e-13` (vs `V=0` baseline `66.1%`); rules out `N3` 1D fallback defect | `eta < 2.5%`, `H < 5.0%` | **`PASS`** |
| **`B3_transient_knickpoint_dt`** (`Δz_b=50 m`, `0.20 Myr`, `n=20..320`) | Clean-room stiff `Radau`, no-change null (`38.24 m`), `V=0` baseline (`21.00 m`) | **`p_dt = 0.928`**, `n=320` **`rel_rmse = 0.169%` (`0.0846 m`), `SS_RMSE = 0.9978`**; coarse `n=40` (`CFL=1.0`): `1.21%` (`0.606 m`), `SS_RMSE = 0.9842` | `p_dt >= 0.75`, `n=320 < 3.0%`, `SS > 0.85` | **`PASS`** |
| **`B4a_pure_2d_roering`** (`64×64`, `max S = 0.821 S_c`) | Clean-room full-Jacobian sparse Newton `spsolve` (`FD err 9.93e-10`, `max|R| <= 9.82e-12 m`) | **`diff_2d_iso = 1`**: vs matched-BE **`rel_L2 = 2.82e-9` (`3.44 µm`), `PA = 0.179%`** (vs `4× CN`: `0.038%`); legacy **`diff_2d_iso = 0`**: `±7.90 m` cloverleaf (`1.45%`, `PA = 1.00%`) | `iso=1 < 1.5%`, `PA < 2.0%` | **`PASS`** |
| **`B4b_coupled_rotational`** (`0°/22.5°/45°` dome & `2:1` ellipse) | Rotational invariance across `D8` (`0`), `IMFD` (`2`), `HYBRID` (`3`) | **`71×–101×` PA jump over `B4a`:** `D8` **`PA=12.76%`** (`6.49%` drift, `22.19%` `45° L2`); `IMFD` **`PA=17.10%`** (`3.49%`, `25.93%`); `HYBRID` **`PA=18.17%`** (`4.31%`, `21.94%`) | `PA <= 3.0%`, relief drift `<= 3.0%` | **`DIAGNOSTIC_FAIL_DEFECT_ISOLATED`** (`N1`, `L904–935, 1364–1448`) |
| **`B5_multigrid_80_40_20m`** (2-stage uplift-step 4-valley dome, `IMFD`) | Self-consistency & convergence across `dx ∈ {80, 40, 20} m` (`20 m` finest ref) | `mean Q(r~1.2 km)` halves strictly with `dx` (`0.475×, 0.510×`); relief **`194.5 → 217.6 → 273.4 m`** (`+23.2 m` then **`+55.8 m`, `2.41×` acceleration**); `40 vs 20 m`: **`z_bar 23.32%`, `relief 20.40%`, `slope_pdf_L1 0.786`, `mean_H 26.74%`** | `z_bar, relief <= 3%`, `slope_L1 <= 0.08`, `H <= 5%` | **`DIAGNOSTIC_FAIL_DEFECT_ISOLATED`** (`N5`, `L1451–1487`) |

---

## 4. Scientific Synthesis & Independently Endorsed Next Routing Step

- **Key Mechanism Isolation:** `v5.1` cleanly separates what locked `space_lem.cpp` (`1239dfd5`) already solves accurately (`1D` subcritical Roering, `1D` Shobe steady-state & `K_net < 0` transient aggradation, `1D` transient knickpoint retreat, and `2D` `diff_2d_iso = 1` nonlinear diffusion exact to `3.44 µm`) from the **two dominant 2D fluvial discretization defects**:
  1. **`N5` Cell-Total Discharge Grid Divergence (`B5`):** Stream power uses unnormalized cell discharge $Q_c = r A_c$ (`m^3/yr`) rather than contour-width-normalized specific discharge ($q_c = Q_c / w_c$), causing $Q_c \propto \Delta x$ halving on each refinement and accelerating `dx → 0` relief/cover divergence (`20.4%` relief and `26.7%` cover relative difference of `40 m` vs `20 m` — a `+25.6%` relief and `+36.5%` cover rise from `40 m` to `20 m` alone).
  2. **`N1` 8-Neighbor Star-Locking Anisotropy (`B4b`):** Lattice flow partitioning and scalar `mfd_L_eff` inflate polar anisotropy `71×–101×` (`12.76%–18.17%`) and distort rotated ridges by `21.9%–25.9%`.
  3. **`B1` Supercritical Regularization Breakdown:** `alpha_crit = 0.92` linear tangent continuation permits unphysical `S > S_c` once `E* >= 25`.
- **Direct Visual Audit Confirmation:** Non-author inspection of all four diagnostic figures confirmed matched colorbars/scales, explicit benchmark disclaimers, the `±7.90 m` `diff_2d_iso = 0` cloverleaf, 8-point fluvial star-locking in `D8`/`IMFD`/`HYBRID`, and surging ridges + migrating slope PDF across `80 → 40 → 20 m`.
- **Next Routed Step (Not Executed in CP52):** Route FIRST to an isolated experimental solver-copy 1-factor ablation lab (`v5.2`, keeping locked `1239dfd5` & `8196430a` untouched) testing `N5` specific-discharge width normalization (`Arm 1`) and `N1` isotropic contour-weighted angular routing (`Arm 2`) directly on frozen `v5.1` `B1–B5`, BEFORE launching `Path C2` (whose $+35^\circ$ rotated OOS control and `80 → 40 m` check are currently confounded by `N1`/`N5`).

---

## 5. Governing Lock, Deliverable & Independent Audit SHA-256 Anchors (`6` Core Records)

| Governing Artifact | Role | Verified SHA-256 |
|---|---|---|
| `FROZEN_V51_SOLVER_FIDELITY_PROTOCOL.json` (Rev 3) | Pre-2D Frozen Machine Benchmark Protocol (`V51SolverFidelityProtocol/1.2`) | `2f28574e3afb5c604803005c398e6290fb43ebae07e75104d529d98b37c4b0fb` |
| `FROZEN_V51_SOLVER_FIDELITY_CRITERIA.md` (Rev 3) | Pre-2D Frozen Threshold & Adjudication Lock | `0a15cf1403313a9d13a806400769a93aaa8f33bcdd866df2fe57750a7c8c9bdb` |
| `V51-PREREGISTRATION-INDEPENDENT-SIGN-OFF-R3.md` | Non-Author Pre-2D Lock Sign-Off (`LOCK_APPROVED_R3`) | `ed390f80d870e22fb6a0430375994a49457d82b51d594c32571e83f97c2eb84d` |
| `libspace_lem_1239dfd52731.dylib` (immutable) | Unchanged Compiled C++17 Engine (`0` rebuilds) | `8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9` |
| `v51_solver_fidelity_summary.json` | Complete Structured Benchmark Output (`B1–B5`) | `b5868230f707fa460d2e1afca1addb340c2584569feb9a25d6d1092e98c0ed18` |
| `V51-INDEPENDENT-QUANTITATIVE-AND-VISUAL-AUDIT.md` | Non-Author Quantitative & Direct Visual Audit (`4/4` PNGs) | `6ea0bea90cdb194c27e9bea966eab720380bfed22eaa00e2910677186c79e8aa` |
