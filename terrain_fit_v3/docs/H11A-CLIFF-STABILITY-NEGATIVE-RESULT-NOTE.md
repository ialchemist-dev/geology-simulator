# Public Diagnostic Note — Negative Result for Cover-Gated Cliff Stability Ablation (`H11a`)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`STOP_H11A_AT_STAGE_B`** *(cheap falsifiable diagnostic failed 3 of 13 Stage B hard-stop kill gates; Stage C full optimization was NOT executed; zero solver parameter changes or post-kill retuning after the failed Stage B gate; `v3.5` control remains untouched)*
- **Scope & Disclosures:**
  - Strictly isolated cheap diagnostic conducted on **two 100%-synthetic identifiability controls (`SYN_CLIFF_ID_1`, `SYN_CLIFF_ID_2`) and existing retrospective development sites (`CASE_D`, `CASE_C`, plus `0.0 m` silence checks on `CASE_B` and `CASE_A`) ONLY**.
  - **Zero Notch Peak access or retest:** `CASE_F_HOUSE_RANGE_NOTCH_PEAK` remains permanently spent from its audited single-shot `v3.2` blind run (`Governance PASS | Blind Terrain-Fit FAIL | REPLAY_NOT_WARRANTED`).
  - **No `H10/H10b` continuation:** Asymmetric BC ablations (`H10/H10b`) remain preserved strictly as synthetic-only findings (`H10-H10B-ASYMMETRIC-BC-DIAGNOSTIC-NOTE.md`).
  - **`v3.5` was NOT blind-tested:** `v3.5` (`selector_v35_minimal.py`, `sha256: 4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`) remains untouched as a retrospective development-set control.

---

## 1. Orthogonal Hypothesis Selection & Pre-Code Rejection of Along-Edge Boundary Extrapolation

Two orthogonal real-terrain detail mechanisms were evaluated strictly on FIT-55%-only estimability and identifiability before writing code:

1. **Rejected Before Coding — FIT-55%-Only Along-Edge Varying Boundary Shape (`z_E(y), z_W(y)`):** Tested directly across the 4 cached retrospective development DEMs, extrapolating FIT-55% linear or quadratic boundary profiles into withheld `W45` rows **worsened `W45` edge RMSE by `1.7×–5.0×` on 4 of 8 edges** (`CASE_D West`: `134.8 → 257.7 m`; `CASE_A West`: `17.7 → 65.9 / 87.9 m`; `CASE_B East`: `13.7 → 29.8 m`; `CASE_C West`: `3.9 → 6.7 m`; quadratic diverged on `CASE_A East` `74 → 109 m` and `CASE_D East` `39 → 129 m`). Rejected as non-transferable box-clipping rather than generalizable physics.
2. **Selected for Cheap Diagnostic Only — `H11a` Cover-Gated Bedrock Cliff Stability & Harmonic/Donor Face Diffusion:** In `space_lem.cpp` (`lines 1788–1789`), arithmetic face averaging `0.5 * (Sc_a + Sc_b)` between hardcoded `S_cliff = 1.30` and `S_crit = 0.708` clips cliff faces at `0.92 × 1.005 = 0.924` (`CASE_D 25 m` `W45 q99 = 0.943` vs `1.284` observed). `H11a` adds `+1` physical DOF (`dS_rock = S_rock - S_talus in [0.0, 1.80]`), bare-rock cover gating `chi_bare = exp(-H / H_star)` (multiplied by `hard_frac` when `lith_mode > 0`, forced to `0.0` on `M4` fans), harmonic diffusivity `D_ab = 2 D_a D_b / (D_a + D_b)`, smooth pre-step frozen upslope-donor `Sc_ab`, and a zero-centered Gaussian MAP prior `(dS_rock / 1.20)^2 * 0.015`.

---

## 2. Verification (`V1–V16d`) & Stage A `4×4` Identifiability Gate (`PASS_LAYERED_ONLY`)

- **Numerical Verification (`100% PASS`):** Zero compiler warnings (`-Wall -Wextra -Werror`); `V1–V11 + V4d` regression PASS; `V16a` bit-exact **`0.0 m`** off-switch parity across all 6 families plus `0.0 m` silence on `M4` fans even at `cliff_rock_mode = 1, dS_rock = 1.60`; `V16b` cliff-over-talus bimodality (`S_max = 1.472` above `0.556` talus apron vs legacy `1.030` clip) with solid-equivalent mass closure **`<= 1.23e-13`**; `V16c` bit-exact **`0.0 m`** face symmetry, pure-IMFD mirror, and 2D Roering Newton-PCG y-mirror equivariance; `V16d` bit-exact **`0.0`** Clean vs `NaN` vs `+999,999` FIT-55% anti-leakage on both `orig_v35` (`..0.98`) and `q99`-extended slope-quantile objectives.
- **Stage A `4×4` Fisher Identifiability over `(dS_rock, S_talus, log10_D_hill, log10_K_r)` (Zero Real Data):**

| Synthetic Control (`lith_mode`, True `dS* / S_t*`) | `rho(dS, S_talus)` | `rho(dS, log10D)` | `rho(dS, log10K)` | `max\|rho\|` (`<=0.85`) | `cond(F)` | `dS_hat / true` | `dL_prof` (`>=0.015`) | Stage A Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **`SYN_CLIFF_ID_1`** (`M1_CAPROCK`, `lith_mode=2`, `1.00 / 0.72`) | **`-0.348`** | `+0.275` | `+0.064` | **`0.348`** | `59.0` | **`1.00 / 1.00`** | **`0.0242`** | **PASS** |
| **`SYN_CLIFF_ID_2`** (`M6_HORST`, `lith_mode=0`, `0.90 / 0.78`) | **`-0.971`** | `+0.132` | `+0.065` | **`0.971`** | `380.0` | `0.80 / 0.90` | `0.0352` | **FAIL (Collinear)** |

- **Key Identifiability Finding:** On unlayered bare-rock mountains (`lith_mode = 0`), net erosion sets `H = 0` over most of the range so `chi_bare = 1.0` everywhere, collapsing `dS_rock` into near-perfect collinearity with `S_talus` (`rho = -0.971`). Stratigraphic demarcation (`hard_frac`, `lith_mode > 0`) is strictly required for single-snapshot cliff identifiability. Accordingly, Stage B was automatically restricted to layered dev sites (`CASE_D`, `CASE_C`), keeping `CASE_A` (`M6`) and `CASE_B` (`M4`) `0.0 m` untouched.

---

## 3. Stage B Cheap Real-Dev Diagnostic & Independent Visual Audit (`STOP_H11A_AT_STAGE_B`)

A cheap `2×2` decoupled local polish (`cliff_rock_mode in {0, 1}` × `sq_grid in {orig_v35, q99_ext}`, `<= 45` FIT-55% evals/site) plus 1D sweep (`dS_rock in {0.0, 0.4, 0.8, 1.2, 1.6}`) ran on existing `CASE_D 25 m` and `CASE_C 20 m` starting from frozen `v3.5` champion parameters. All `7/7` rendered PNGs were directly inspected by a strictly non-author visual evaluator under unchanged Phase 1–3 rubrics.

| Site & Grid (`B0 / B1 W45`) | Arm (`cliff_rock_mode`, `sq_grid`) | `S_t / dS / D` | `W45 RMSE` (`R²`) | `W45 q99` (`Obs`) | `W45 >1.15%` (`Obs`) | `W45 L1` | `FULL LDI` | `FULL / W45 wb` | Independent Visual (`Ov / Loc`) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`CASE_D 25 m`** (`111.5 / 70.4 m`) | **`v3.5` ctrl (`m0`, `Sc=1.30`)** | `0.71 / 0.00 / 0.0189` | **`45.8 m` (`+.717`)** | `0.943` (`1.284`) | `0.01%` (`1.50%`) | `0.351` | **`60.0`** | `0.52 / 0.63` | **`77 / 66`** |
| | B1 sweep `dS=1.2` | `0.71 / 1.20 / 0.0189` | `46.2 m` (`+.711`) | `1.201` | `1.84%` | `0.309` | `58.1` | `0.78 / 0.96` | *(sweep)* |
| | B2 `m0_orig` / `m0_q99` | `1.06–1.14 / 0.00 / 0.011` | `47.2 / 47.4 m` | `1.06 / 1.07` | `0.05 / 0.12%` | `0.445 / 0.444` | `52.0 / 51.2` | `0.83–0.85 / 0.96–0.99` | *(ctrl polish)* |
| | B2 `m1_orig` (`H11a` only) | `0.95 / 0.30 / 0.0109` | `47.0 m` (`+.701`) | `1.065` | `0.17%` | `0.443` | `52.9` | `0.83 / 0.98` | *(H11a only)* |
| | **B2 `m1_q99` (`H11a + q99`)** | `0.99 / 0.63 / 0.0121` | `47.2 m` (`+3.19%` **KILL**) | **`1.234`** (`-85.4%` err) | `2.77%` | `0.403` | `50.8` (`-9.2`) | `1.02 /` **`1.17` (`+84.4%` KILL)** | **`71 / 59` (`-6/-7`, FAIL)** |
| **`CASE_C 20 m`** (`53.5 / 55.7 m`) | **`v3.5` ctrl (`m0`, `Sc=1.65`)** | `1.08 / 0.00 / 0.0334` | `33.6 m` (`+.604`) | `1.430` (`1.706`) | `2.67%` (`2.10%`) | `0.496` | `51.4` | `0.93 / 4.44` | **`78 / 68`** |
| | B2 `m0_orig` / `m0_q99` | `0.76–0.78 / 0.00 / 0.043–0.050` | **`31.9 / 30.1 m`** | `1.36–1.40` | `2.12–2.42%` | **`0.444`** / `0.594` | `52.1 / 50.3` | `0.51–0.61 / 2.18–3.46` | *(ctrl polish)* |
| | B2 `m1_orig` (`H11a` only) | `1.04 / 0.58 / 0.0495` | `34.5 m` (`+.582`) | `1.363` | `2.65%` | `0.463` | `52.4` | `0.64 / 2.08` | *(H11a only)* |
| | **B2 `m1_q99` (`H11a + q99`)** | `1.08 / 0.00 / 0.0334` | `33.0 m` (`+.618`) | `1.109` | `0.60%` | **`0.609` (`+0.113` KILL)** | `54.3` | `0.86 / 3.51` | **`71 / 61` (`-7/-7`, FAIL)** |

---

## 4. Practical Limitations & Stopping Diagnosis

1. **Canyon-Wall Striping Amplification (`CASE_D`):** Although `H11a` genuinely broke the `0.924` arithmetic face clip (`W45 q99` error `-85.4%`), the `2×2` decoupled grid showed `m1_orig` failed to restore `q99` (`1.065`), while `m1_q99` only reached `1.234` by raising `S_talus` (`0.71 → 0.99`), simultaneously over-steepening all 7–8 simulated NW–SE canyon walls (`W45 wb +84.4%`, `SlopeQ90 1.02 → 1.35`, `PSD 0.99 → 1.40`, `Bench 0.23 → 0.19`, `LDI 60.0 → 50.8`, visual `-6/-7`).
2. **Diffusive Retreat Choking on Dipping Cuestas (`CASE_C`):** Under harmonic face diffusivity (`D_ab = 0.40 D_soil`), every positive `dS_rock in {0.4, 0.8, 1.2, 1.6}` monotonically worsened `CASE_C` `W45 RMSE` (`33.6 → 34.8 → 39.3 → 43.7 → 47.3 m`), forcing FIT polish to collapse `dS_rock → 0.00`, stripping the Navajo Sandstone cliff (`>1.15: 2.67% → 0.60%`, `W45 L1 +0.113`, visual `-7/-7`), whereas unmodified `m0_orig` improved `W45`, `L1`, and `wb`.
3. **Conclusion & Archive Reference Digests:** `H11a` was halted cleanly at Stage B (`zeroStageCExecuted = true`); `v3.5` control (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`) remains untouched. Untracked archive digests: `space_lem_h11a.cpp` `1e6f8088ba78a4bac267e96571da8b73547d0b5a4a1712dc3e037ea74389fe8a`; `h11a_stageA_stageB_summary.json` `dde22dcb31797d308627da7c160be162c3e6e291ad75fe2ce09e49fb0e0a05a5`; independent audit `H11A-CHEAP-DIAGNOSTIC-INDEPENDENT-AUDIT.md` `f75460571c05477c197805665dd24c0d2350261759ec01168ec752cd80a0ce61`.
