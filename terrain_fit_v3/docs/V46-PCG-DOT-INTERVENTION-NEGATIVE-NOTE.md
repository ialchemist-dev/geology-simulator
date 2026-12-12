# Public Diagnostic Note — Isolated Experimental `v4.6` Numerical Intervention (`M3_PCG_DOT` ONLY) Negative Stop

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`NEGATIVE_INTERVENTION_STOP__DO_NOT_PROMOTE_OR_TUNE`** *(One-shot frozen gates: **`I1 = True`**, **`I2 = False`**, **`I3 = False`** [solely `I3(e)` on `F7a`], **`I4 = True`** — halted cleanly with zero tuning loops and zero locked-engine edits)*
- **Scope, Preservation & Explicit Limitation Disclosures:**
  - **Strictly Experimental Copy Only — Locked Baseline Untouched:** Tested exclusively in an isolated experimental C++ copy (`space_lem_v46_exp.cpp`) compiled out-of-tree (`0` warnings under `-O3 -std=c++17 -Wall -Wextra -Werror -fno-math-errno -shared -fPIC`) against the **unchanged** immutable binary `libspace_lem_1239dfd52731.dylib` (`sha256: 8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`). Locked `release_src/engine/space_lem.cpp` (`1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), `v3.2` selector (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`), and retro dev-set `v3.5` (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**) remain 100% untouched.
  - **Strictly Limited to Tested Miniature Forward Controls:** Executed in `19.79 s` (`<= 45.0 s`) across `34` miniature analytic/manufactured controls + `V1–V11 + V4d` with **`0`** optimizer/fitting calls, **`0`** real DEMs, **`0`** prior caprock fixtures (`v4.3`/`v4.4`), **`0`** Notch Peak (`CASE_F`, permanently spent) or new blind-site access, and **`0`** second patches.

---

## 1. Isolated Pathway & Minimal Diff (`Gate I1: PASS`)

- **Targeted Pathway (`M3_PCG_DOT` ONLY):** Replaced ONLY the `5` sequential `idx = 0..N-1` Jacobi-PCG inner-product reductions inside `step_hillslope_diffusion` with a standalone `static double sym_dot_y(...)` row-pair helper pairing `(j, ny - 1 - j)` (plus center row `ny & 1`) under a strictly local FP-contraction guard (`#pragma clang fp contract(off)` / `#pragma STDC FP_CONTRACT OFF`), preserving identical global build flags and leaving **`M2_PF_TIE`** (`barnes_priority_flood`, `MinHeap`, `D8`, all `D = 0` pathways) **100% untouched**.
- **Exact Diff Audit:** **`+37 / -14` lines**, `4` hunks, **`0` hunks outside `sym_dot_y` and `step_hillslope_diffusion`**.

---

## 2. Head-to-Head Verification vs Unchanged Immutable Binary (`34` Controls)

| Pre-Committed Gate | Verdict | Verified Quantitative Evidence (`Unchanged` → `Experimental`) |
|---|---|---|
| **Gate `I1` (Build & Locks)** | **`PASS`** | `0` warnings (`-Werror`); `0` hunks outside target function; `22 / 22` protected locks untouched |
| **Gate `I2` (Targeted `v4.5` + Held-Out `H1–H4`)** | **`FAIL`** | Non-vacuous unchanged baseline PASS (`F8c = 0.6109 m > 0.1 m`; `4/4` held-out `> 1e-12 m` w/ `H3 = 2.764 m`); **`10 / 10` targeted `v4.5` + `3 / 4` held-out (`H1: 4.49e-8 → 0.0 m`, `H3: 2.764 → 0.0 m`, `H4: 6.31e-6 → 0.0 m`) achieved bit-exact `0.000e+00 m`**, BUT **`H2_RECT_40x36_NONDYADIC` stayed `2.481e-05 m > 1e-12 m`** (`5.737e-05 → 2.481e-05 m`, cut `2.31×`) |
| **Gate `I3a–d` (Analytic, `V1–V11`, Mass, `D = 0`)** | **`PASS`** | `C0a rel_L2 = 0.0456%` (`\|Δ\| = 2.13e-17`); `C0b = 0.0000%` (`0.0 m`); ALL `V1–V11 + V4d` PASS explicitly bound to `exp_dylib`; `34/34` `diag_ok = True`, mass `<= 4.420e-13`; ALL `15` untargeted + `4` pit-check `D = 0` controls bit-exact **`0.0 m`** vs unchanged (`F4a = 4.295 m`, `F4b = 0.255 m` untouched) |
| **Gate `I3e` (Smooth `D > 0` Primal Fidelity)** | **`FAIL`** | `5 / 6` uncoupled controls passed (`C0a 2.50e-12`, `F1a 2.96e-12`, `F1b 8.53e-14`, `F2 2.27e-13`, `F10b 1.14e-13 m <= 1e-10 m`), BUT **`F7a_COUPLED_UNIFORM_ROERING` shifted `primalΔ = mirrorΔ = 0.1039 m > 1e-10 m`** |
| **Gate `I4` (Interleaved ABBAAB Timing)** | **`PASS`** | `1` warmup + `3` ABBAAB pairs `[0.9826, 0.9945, 0.9864]` → **`median = 0.9864× <= 1.15×`**; wall clock **`19.79 s <= 45.0 s`** |

- **Verified Efficacy vs Two Genuine Scientific Limits:**
  1. **Within-Scope Efficacy (`13 / 13` `D = 0`-Symmetric Controls):** On every tested case free of `D = 0` pit/tie breaks (including odd `ny = 33` `H1`, `F8c: 0.6109 m → 0.0 m`, and `H3: 2.764 m → 0.0 m`), `sym_dot_y` eliminated Y-mirror asymmetry to exact `0.000e+00 m` at `0.9864×` runtime with zero regression on `C0a/C0b`, `V1–V11 + V4d`, mass, or `D = 0` controls.
  2. **Limit #1 (`Gate I2` — Uncured `M2_PF_TIE` Confounder in `H2`):** Pre-specified `H2_D0_PITCHECK` already broke Y-mirror at **`6.027e-06 m`** identically on both binaries (`0.0 m` diff), proving fixing `M3_PCG_DOT` alone cannot guarantee Y-mirror symmetry where dynamic Priority-Flood pits/ties arise.
  3. **Limit #2 (`Gate I3(e)` — Chaotic Coupled Sensitivity on `F7a`):** Although `F7a_COUPLED_UNIFORM_ROERING` remained exact `0.0 m` Y-mirror symmetric on both binaries, `1-ULP` PCG dot-order changes shifted both primal and mirrored coupled trajectories symmetrically by `0.1039 m`, demonstrating genuine chaotic sensitivity of coupled fluvial-diffusive trajectories to floating-point associativity even on uniform bedrock.

---

## 3. Untracked Local Archive SHA-256 Digests

- `INTERVENTION-SPEC.md`: `5a4bae2cea9164e4de25ca12283a8c6b95861664b556fc9a5b622d0b93246d90`
- `FROZEN_V46_INTERVENTION_PROTOCOL.json`: `a6eb4fcf9e884490b51aa0aabd0a325bac21a87daad1c654b8ccd46e3b325946`
- `space_lem_v46_exp.cpp`: `625176558b9168c1153fba21397a19255f7579cfee3c97e3acc50c705d6e78ea`
- `v46_exact_diff.patch`: `b324c667057155af9179c6ec0ff381715bcfeee1122f62983c42d92ff2bcad60`
- `run_v46_intervention_verification.py`: `3fac859be25d4aa1556019b2e010dd1f6cd39b7939f1f6eb9c0fe4bd9e1abfc2`
- `v46_intervention_summary.json`: `61f44f69d0bd7ea91a58f882b4ea97859ede0c0c8a055772226d3d3571abf04a`
- `v46_head_to_head_ymirror.png`: `199cf3e4f68694f2422ff12569f3bfe8eb12e1db88b547996af4be349ff40162`
- `V46-INTERVENTION-INDEPENDENT-AUDIT.md`: `30680b81fcb0ed20677f96a1729197377f1bb1d6991b7232052acf3870735350`
