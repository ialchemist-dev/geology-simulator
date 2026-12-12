# Public Diagnostic Note — Read-Only Scale-Aware Real-Terrain Detail Scorecard (`v4.7`, Cached `v3.5` Dev Outputs)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`VERIFIED_READ_ONLY_SCALE_AWARE_SCORECARD`** *(Strictly `Retro Dev-Set — NOT Blind`; `108` `W45` cells = **`61 OBSERVABLY_WRONG / 24 MATCHED_WITHIN_FLOOR / 13 ARTIFACT_GAP / 10 INCONCLUSIVE_OR_CHAOTIC_CONFOUNDED / 0 SCALE_OR_RESOLUTION_LIMITED`**)*
- **Scope, Preservation & Explicit Limitation Disclosures:**
  - **Resolution Conclusion Strictly Limited to Tested Scales & Saved Outputs:** All conclusions — including the `0 / 108` `SCALE_OR_RESOLUTION_LIMITED` count — apply **strictly to the tested physical scales (`σ ∈ {0, 40, 80, 160, 320} m` within domain validity `σ >= max(dx, dy)` and `4σ <= min(Lx, H_P)`) and the 4 cached single-seed `v3.5` representative outputs (`CASE_A`, `CASE_B`, `CASE_C`, `CASE_D`)** compared against their matched cached `10 m` USGS 3DEP GeoTIFFs and `e8` native chaotic ceilings. They do **not** claim general resolution independence across arbitrary grids, unobserved regions, or untested solvers.
  - **Strictly Read-Only Pure NumPy/SciPy (`4.71 s <= 30.0 s`):** Executed with **`0`** `.dylib` loads (`'space_wrapper' not in sys.modules` asserted before & after), **`0`** fresh simulations, **`0`** optimizer fits, **`0`** new datasets/map fetches, **`0`** Notch Peak (`CASE_F`, permanently spent) or new blind-site accesses, and **`0`** replays. `v4.6` (`M3_PCG_DOT`) remains REJECTED; locked `v3.2` (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`), `space_lem.cpp` (`1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), immutable `.dylib` (`8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`), and retro dev-set `v3.5` (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**) remain untouched.

---

## 1. Provenance Parity & Explicit Artifact-Gap Ledger (No Gaps Filled by Guesswork)

- **Verified `10 m` Parent DEM Co-Registration & `σ = 0` Parity (`4 / 4` Sites):** Reproducing area-conservative downsampling on Y-flipped (`tif[::-1, :]`) cached `10 m` USGS 3DEP GeoTIFFs matched saved `obsH` to **`<= 1.364e-12 m`** (`CASE_A: 1.364e-12 m`, `CASE_B: 0.0 m`, `CASE_C: 0.0 m`, `CASE_D: 4.547e-13 m`); `DoG` telescoping identity `0.0 m`; un-rimmed `σ = 0` `W45` parity vs `v35-e5-minimal-summary.json` `|Δslope_pdf_l1| <= 0.000032` (`<= 0.005`), `|Δchan_disp| <= 0.002 m`, `|Δridge_disp| <= 0.004 m`.
- **Non-Saturating Matched-Scale Reference Floor:** Sub-grid floor (`Comparison 0`) compares native `Obs_10m` directly against native `Obs_fine` (physical cell-center `cKDTree` Chamfer + native slope distributions, avoiding NN-upsampling staircase artifacts; NN used only for sub-grid elevation RMSE). Matched-scale floor for `σ > 0` uses $\mathcal{F}_{\text{matched}}(\sigma) = \max(\mathcal{F}_{\text{res}}(\sigma), \mathcal{F}_{\text{kern}}(\sigma))$ (propagated `10 m → fine` error at scale `σ` and `1.1×` kernel-perturbation sensitivity); cross-scale `metric(Obs_fine, G_σ(Obs_fine))` is reported solely as descriptive blur attenuation.
- **Explicit Artifact Gaps Recorded (Never Guessed):** `GAP-1` (`e8` saved JSON ceilings only, `0` 10-seed 2D `.npz` arrays → multi-scale `σ > 0` chaotic spread unpersisted); `GAP-2` (`e5` `.npz` saved `obsH`/`snapshotsEta` only, `0` 2D alluvium `H` or `hard_frac` arrays); `GAP-3` (`0` native-coarse `.npz` arrays); `GAP-4` (`1`-row `round` vs `floor` split difference logged transparently); plus `13` `OUT_OF_DOMAIN_W45` cells (`4σ > H_W45` on `σ = 320 m` / `B_meso` / `B_macro` plus `λ_hi = 800 m > 1.05 H_W45` on `CASE_B PSD_meso`) on compact `CASE_B/C`.

---

## 2. Primary `W45` Scale-Aware Attribution Summary (`108` Cells Across `4` Cached `v3.5` Dev Sites)

| Exposed Dev Site (`v3.5` Rep Seed, Grid) | `WRONG` | `MATCH` | `INC / CHAOS` (`[GAP-1]`) | `GAP (OOD)` | `SCALE / RES` | `W45 → W45_int` Flips | Verified Scale-Aware Diagnosis (`W45`) |
|---|---:|---:|---:|---:|---:|---:|---|
| **`CASE_A`** (`Mt. Nebo`, `s202`, `40 m`) | `21` | `4` | `2` (`1`) | `0` | `0` | `0` | Drainage (`142.9 → 289.5 m` at `160 m`, `275.0 m` at `320 m`), Scarps (`0.500 → 0.889` at `160 m`, `0.846` at `320 m`), RMSE (`250.3 → 208.8 m` across `0–320 m`), Ridges `40–320 m` (`201.0 → 489.1 m` at `160 m`, `420.1 m` at `320 m`; `cBias +128 m`), `PSD_interm/meso` WRONG; `σ = 0` Ridges (`201 vs 194 m` `e8` ceil) & `B_fine` INC |
| **`CASE_B`** (`Mona Fan`, `s202`, `20 m`) | `7` | `7` | `6` (`6`) | `7` | `0` | `6` | Slopes (`0.701 → 0.607`), `σ = 0` Drainage (`101.8 m`), `PSD_fine/interm` WRONG; `σ = 160 m` Drainage (`19.1 m`, `az 0.3°`) & RMSE (`8.2 → 7.1 m`) MATCH; `W45_interior` uncovers seam dilution masking northern ridge `|cBias|` (`10.85 → 9.09 m`, flipping `4` ridge cells to WRONG) |
| **`CASE_C`** (`Comb Ridge`, `s303`, `20 m`) | `15` | `5` | `1` (`1`) | `6` | `0` | `2` | Ridges (`185.3 → 87.3 m`), Drainage `40–160 m` (`271.8 m`), Scarps (`0/40/160 m`; `80 m` flips WRONG on interior), RMSE (`34.7 → 25.3 m`), `PSD_fine` WRONG; `σ = 0` Drainage (`63.6 m`, `az 20.2°`) INC `[GAP-1]` |
| **`CASE_D`** (`Hurricane`, `s101`, `25 m`) | `18` | `8` | `1` (`0`) | `0` | `0` | `1` | **Texture-vs-Geometry Split:** `7 / 7` Family D texture/PSD bands MATCH (`|ln| <= 0.249`, `PSD_fine = 0.041`), yet **`15 / 15`** Drainage/Ridge/Scarp cells (`0..320 m`) are **WRONG** (`az = 39.6°` at `σ = 0`, `chan 83.2 → 338.4 m`, `ridge 200.7 → 481.7 m`, `slope_L1 0.349 → 0.545`) |
| **Total `W45` (`108` cells)** | **`61`** (`56.5%`) | **`24`** (`22.2%`) | **`10`** (`9.3%`, `8` `[GAP-1]`) | **`13`** (`12.0%`) | **`0`** (`0.0%`) | **`9`** | Seam-free `W45_interior`: **`66 WRONG / 20 MATCH / 14 GAP / 8 INC / 0 SCALE`** (`0 / 108` scale-limited under either mask) |

- **Bounded Scientific Takeaway:** Across the tested scales and cached `v3.5` dev outputs, `0 / 108` cells are `SCALE_OR_RESOLUTION_LIMITED`: model drainage, ridge, and scarp errors exceed the matched `Obs-vs-Obs` floor by `2.5×–309×` and persist or worsen at `σ = 160–320 m`. On `CASE_D`, matching all `7/7` band-pass roughness/PSD bands coexists with `15/15` misplaced spatial morphology cells, demonstrating that scalar roughness/PSD alone cannot certify structural realism. Meanwhile `10` cells remain honestly `INCONCLUSIVE_OR_CHAOTIC_CONFOUNDED`, and multi-scale ensemble spread / alluvium / lithology attribution remain unpersisted (`GAP-1..2`).

---

## 3. Untracked Local Archive SHA-256 Digests

- `SCALE-AWARE-SCORECARD-SPEC.md`: `685d8b8a0a4b5f0ed89ced1bd52b562e6e3fab5c1c9c5cc884f67dbf7942d923`
- `FROZEN_V47_SCORECARD_PROTOCOL.json`: `b890a7e40d4433e5920bbee48f60e21e0b4bd9d3d4fa559fb1c3cfacf038facd`
- `run_v47_scale_aware_scorecard.py`: `fc5d149e8de14bf85049090d37391c0e75b0e0c84538d062524307e8d016c580`
- `v47-scale-aware-scorecard-summary.json`: `9f263baba4733aea1049720ae3e8b7283d45f65ef68724aa173d10b4211e6c48`
- `v47_scale_aware_scorecard_heatmap.png`: `18d134663398d906f0904c3bf659321418f256c58706ae6851018aa138cac9ca`
- `v47_scale_decomposed_morph_profiles.png`: `07dc13dea711accf335229b390cd0af8cb8ca138ec73b94bee76eec6d4c4dc74`
- `V47-SCORECARD-INDEPENDENT-AUDIT.md`: `8145553b62bbbd380d34652b2c132de2c2dd8fada23f9bc4cbce662ed20aee5a`
