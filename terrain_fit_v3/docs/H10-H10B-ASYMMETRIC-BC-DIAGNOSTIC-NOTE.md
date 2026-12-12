# Public Diagnostic Note — Post-Blind Asymmetric Boundary Condition Ablations (`H10` & `H10b`)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`PRESERVE_H10_AS_SYNTHETIC_ONLY_FINDING`** *(bounded search closed; NOT promoted into default real-terrain release)*
- **Scope & Disclosures:**
  - Strictly post-blind development experiments conducted on **existing retrospective development sites (`CASE_A`, `CASE_B`, `CASE_C`, `CASE_D`) and new 100%-synthetic controls (`SYN_ASYM_1`, `SYN_ASYM_2`, plus `SYN_1..4`) ONLY**.
  - **Zero Notch Peak access or retest:** `CASE_F_HOUSE_RANGE_NOTCH_PEAK` remains permanently spent from its audited single-shot `v3.2` blind run (`Governance PASS | Blind Terrain-Fit FAIL | REPLAY_NOT_WARRANTED`).
  - **`v3.5` was NOT blind-tested:** `v3.5` (`selector_v35_minimal.py`, `sha256: 4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`) remains untouched as a retrospective development-set control.
  - **Strict 1-factor isolation:** `H10` and `H10b` isolate FIT-only asymmetric East–West boundary conditions only (`east_bc_mode`, `east_base_frac` $\gamma_E \in [0, 0.90]$); cliff `S_crit` and oblique canyon physics (`H11`) were held strictly unchanged.

---

## 1. Motivation & Tested Mechanism

The audited `v3.2` blind run exposed a boundary-condition failure mode when an open-east domain terminates high on an elevated backslope rather than an eastern valley floor (`+930 m` East-vs-West base-level offset under pinned `bc_mode=0, outlet_mask=3`).

- **`H10` (`east_bc_mode = 1`, `+1` physical DOF $\gamma_E \in [0, 0.90]$):** Couples the open East Dirichlet outlet smoothly to the tectonic uplift field (`z_E = z0 + sx*(Lx - dx) + gamma_E * W_tot`), preserving `0.0 m` off-switch parity (`V15a`), reducing `V15b` 1-cell East edge jump from `53.7–65.2 m` (`M1/M3/M5`; `425–635 m` East-10% zone drop, `660.3 m` East base-level error) down to `1.0–14.1 m` (`<= 2.1e-12 m` analytical East base-level error) with solid-equivalent mass closure `<= 2.2e-13` (`V15b`), `0.0 m` pure-IMFD y-mirror symmetry (`V15c`), and `0.0` Clean/`NaN`/`+999,999` FIT-55% anti-leakage (`V15d`).
- **3-Arm Bounded Follow-Up (`H10b`, Fixed Seeds `[101, 202, 303]`, Matched `v3.5` Control):**
  - **Arm 0 (`v3.5` Control):** Matched `v3.5` (`east_bc_mode = 0`, verified bit-exact `0.0 m` to locked `v3.5`).
  - **Arm 1 (`v3.5 + H10`):** Identical `v3.5` + FIT-55% `_resolve_bc_h10` (`open_we_asym` when `alpha_EW_fit > 0.28` or `s_EW_fit > 0.040`; bit-exact `0.0 m` invariant on `CASE_B/C/D` and `SYN_1..4`).
  - **Arm 2 (`v3.5 + H10 + FIT dz_EW Prior`):** Identical to Arm 1 plus a single FIT-55%-only Gaussian MAP term `lambda_prior * (((gamma_E * W_tot + sx * (Lx - dx)) - dz_EW_fit) / (0.12 * R_fit))^2` (`lambda_prior = 0.015`).

---

## 2. Exact 3-Arm Quantitative & Independent Visual Results (`H10b`)

All non-asymmetric controls (`CASE_B`, `CASE_C`, `CASE_D`, `SYN_1..4`) verified **`7/7` bit-exact `0.0 m` invariance** (`Arm 0 == Arm 1 == Arm 2`; `4/4` real dev & `6/6` total blind synthetic recovery on Arms 1 & 2). All `19/19` diagnostic sheets were inspected by a strictly non-author visual evaluator under unchanged Phase 1–3 rubrics (`Overall /100`, Pass `>= 75`; `Strict Local Detail /100`).

| Benchmark & Grid | Matched `B0 / B1` `W45` (`m`) | Arm 0 (`v3.5` Ctrl) `Rep W45` / `med±std` / `Vis Ov/Loc` | Arm 1 (`v3.5+H10`) `Rep W45` / `med±std` / `Vis Ov/Loc` | Arm 2 (`+FIT dz_EW Prior`) `Rep W45` / `med±std` / `Vis Ov/Loc` | Independent Audit Finding |
|---|---:|---|---|---|---|
| **`CASE_A` `80 m`** *(Mount Nebo, Retro Dev)* | `613.0 / 505.0` | **`216.4`** / `277.9±59.6` / **`78 / 66`** | `269.3` / **`269.3±41.7`** / `65 / 57` | `237.6` / `312.8±68.1` / `70 / 62` | **Arm 0 wins visually** (`Arm 2` flattens peak `-524 m`, `s303 = 404 m`). |
| **`CASE_A` `40 m`** *(Mount Nebo, 0-retune)* | `613.1 / 505.1` | `259.3` / **`265.4±40.2`** / **`81 / 73`** | `290.6` / `274.2±34.5` / `65 / 55` | **`235.1`** / `278.6±` **`86.8`** / `71 / 61` | **Arm 0 is the ONLY visual PASS (`2278/2106 m`)**; `Arm 2 s202` flattens peak `-484 m` (`Crest W45 = 396 m`) and `s303` hits `437.1 m` (`>2×` std). |
| **`SYN_ASYM_1` `50 m`** *(`FIT55 dz_EW +781 m, M6`)* | `351.4 / 191.0` | `141.2` / `221.0±74.5` / `62 / 55` | **`105.2` / `127.0±12.1` / `81 / 71`** | `121.9` / `130.4±32.1` / `75 / 65` | **Arm 1 wins (`6.2×` lower std)**; `Arm 2` inflates std `2.7×` (`s202 = 193.8 m > B1`). |
| **`SYN_ASYM_1` `25 m`** *(0-retune)* | `351.5 / 191.1` | `174.0` / `223.2±72.8` / `52 / 45` | **`130.9` / `141.4±21.6` / `72 / 63`** | `136.3` / `155.5±39.6` / `68 / 59` | **Arm 1 wins** (`1.0 m` East edge jump; localized West toe hatch persists). |
| **`SYN_ASYM_2` `40 m`** *(`FIT55 dz_EW +466 m, M1_CAP`)* | `250.9 / 175.2` | `172.1` (`M1_CURV` miss) / `158.9±14.6` / `33 / 29` | **`70.3` (`M1_CAP`) / `70.3±14.6` / `87 / 78`** | `101.6` / `77.3±29.5` / `81 / 71` | **Arm 1 strong PASS (`-59.9%` vs `B1`, `314 -> 0.9 m` East drop, `Crest = 9.5 m`)**; `Arm 2` doubles std. |
| **`SYN_ASYM_2` `25 m`** *(0-retune)* | `250.9 / 175.3` | `170.9` (miss) / `157.4±13.7` / `31 / 27` | **`78.0` / `78.0±13.1` / `85 / 77`** | `97.4` / `82.1±26.8` / `81 / 72` | **Arm 1 strong PASS (`Crest = 7.2 m`, `PSD = 0.97`, `wb = 0.09`)**; `Arm 2` doubles std. |

---

## 3. Practical Limitations & Root-Cause Diagnosis

1. **Synthetic Validation vs Real-Terrain Boundary Mismatch:** `Arm 1 (v3.5 + H10)` cleanly solves uniform-pedestal elevated-backslope synthetics (`SYN_ASYM_1`, `SYN_ASYM_2`) where East elevation is approximately `y`-invariant. However, on real Mount Nebo (`CASE_A`), the West Juab Valley edge is nearly level N–S (`dz_W/dy = +0.005`), whereas the East Salt Creek edge rises **`+402 m` S→N (`dz_E/dy = +0.103`, `20×` steeper)** as the NNW-striking Salt Creek trunk valley shifts west and the `E = 10 km` box edge climbs the opposite valley wall in `DEV20/N25` (`Δz_EW: +570 → +973 m`). A scalar `y`-invariant `γ_E` cannot represent differential N–S edge rise, and coupling `z_E = γ_E * W_tot` compresses effective East-flank uplift to `(1 - γ_E) * W_tot`, producing `-148` to `-484 m` summit deficits across all six `H10` `CASE_A` runs.
2. **Hyperbolic Collinear Ridge Under Sum-Prior (`Arm 2`):** Penalizing the composite sum `γ_E * W_tot + sx * (Lx - dx) ≈ dz_EW_fit` without separate regularization on `sx` or `W_tot` introduces a collinear optimization ridge where seeds slide to opposite degenerate poles with small `L_prior` (`0.0037–0.0067`): e.g., `sx` jumping `11×` on `SYN_ASYM_1 s202` (`W45 = 228.3 m`), `W_tot` collapsing to `1553 m` on `CASE_A s202` (RMSE-vs-relief trap: lower scalar RMSE `235.1 m` with `-484 m` flattened summit, visual `71/61`), and `sx → 0.000` with `strike = +29.3°` on `CASE_A s303` (`437.1 m`). This doubled 3-seed standard deviation across all three benchmarks (`CASE_A 40 m` `40.2 → 86.8 m`, `SYN_ASYM_1` `12.1 → 32.1 m`, `SYN_ASYM_2` `14.6 → 29.5 m`).
3. **Conclusion & Frozen Reference Digests:** Keep `v3.5` control intact for real-terrain development (`PREVIEW_NOT_WARRANTED` for `H10/H10b`); preserve `H10` strictly as a synthetic elevated-backslope finding. Untracked archive audit digests: `H10` audit `8e56b54d8b14702d687f5420a4543ce0bcf8d928e19fb9bfd38e8f9bf61b370f`; `H10b` audit `14268f3d9c19b86d90f156b0096dfca710d2206257659af4427d9ed5a4a11a25`; `space_lem_h10.cpp` `9845856251d452fbe83704373de43709a43d31d8283c9374a32e9d4b07029f66`; `selector_h10b.py` `438eb4f43f22644ebe639bbbc29f26621978cc535d9ccfd5ff53c1d8281b43ae`.
