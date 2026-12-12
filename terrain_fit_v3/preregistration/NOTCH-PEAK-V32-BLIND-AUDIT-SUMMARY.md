# Prospective Sealed Blind Audit Summary — `CASE_F_HOUSE_RANGE_NOTCH_PEAK` (`v3.2` Locked Single-Shot Run)

- **Site:** House Range — Notch Peak West Escarpment, Millard County, Utah (`EPSG:26912`, `NAVD88`, Buffered Domain `4.8 × 4.1 km`: `E 288,200–293,000 m`, `N 4,334,000–4,338,100 m`; Nested Core `2.8 × 2.1 km`: `E 289,200–292,000 m`, `N 4,335,000–4,337,100 m`).
- **Selector Executed:** Locked **`v3.2.0-p3-site-agnostic`** ONLY (`terrain_fit_v3/selector/frozen_selector_p3.py`, `sha256: 4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`).
- **Post-Blind Disclosure:** **`v3.5` was NOT blind-tested on Notch Peak.** `CASE_F_HOUSE_RANGE_NOTCH_PEAK` is permanently spent as a sealed blind site — zero refitting or retesting was or will be performed on it under `v3.2` or `v3.5`.
- **Preregistration Lock Verified Pre- & Post-Run:** Superseding V2 Receipt `PREREGISTRATION-RECEIPT-NOTCH-PEAK-V2.json` (`receiptIntegritySha256: 75ccbe02fb153569fe5fdef69ee0a7d4e5cee66b801e17a15b45181dcd8d9ad5`), C++17 source `space_lem.cpp` (`sha256: 1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), locked config/priors `notch_peak_prereg_config.json` (`sha256: 12d503a9100e96772a5f997d0c36f86dc1d723911c64e0a1328aa3b88b3f5484`), and isolated read-only immutable compiled binary `libspace_lem_1239dfd52731.dylib` (`sha256: 8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`, Mach-O UUID `D0B19B58-228A-39DE-BE2E-5F733959D088`; untracked).

---

## 1. Independent Non-Author Verdicts

| Audit Pillar | Verdict | Summary |
|---|---|---|
| **Pre-Fit Intake Validation (`BLIND_GATE_1..4`)** | **`GO`** (`G1 CONDITIONAL_PASS`, `G2–G4 PASS`) | All 3 public USGS 3DEP 10 m & USDA NAIP assets matched SHA-256 sidecars bit-exact (`0.00000000 m` Core-Buffer overlap across `58,800` px; `0` nodata/seams; eastern divide `100%` inside Buffer with `0.06% << 5%` East inflow; `0.00%` anthropogenic exclusion via NAIP + 10 m slope). Non-blocking `G1` disclosures: sidecar WESM dates & vertical datum fields were `null` (`SEAMLESS_10M_OFFICIAL`, GeoKey `4096` omitted, NAVD88 inferred from CONUS 3DEP spec); optional WESM/TNM/UGS files were not staged and no extra fetches occurred. |
| **Governance & Blind-Protocol Execution** | **`PASS`** | All V2 locks verified 100% bit-exact untouched pre- and post-run; `0.0` exact Clean vs `NaN` vs `+999,999` anti-leakage proven directly on Notch Peak (`M6` & `M1_CAPROCK`); exact `floor == round` spatial split (`120×102`: `FIT55 = [0..56)`, `DEV20 = [56..76)`, `SEALED BLIND25 = [76..102)`); NAIP strictly excluded from fitting; genuine forward-PDE snapshots (`23` frames, `MidNonlin = 249.85 m`, `maxRelMass = 7.98e-14`); zero post-exposure edits or retuning. |
| **Prospective Blind Terrain-Fit Acceptance** | **`FAIL`** | Honest quantitative and visual failure under locked rubrics. `0 / 6` physical models beat the simple FIT-only 2D linear plane `B1` (`W45 = 124.8 m`, `R² = +0.880`) on the Buffered domain (`167.4 .. 240.7 m`), and `#1 M3_MONOCLINE` also trailed `B1` on withheld nested Core rows (`118.8 m` vs `106.6 m`). Non-author visual inspection of all 10 diagnostic sheets scored top-3 models at `44–54 / 100` Overall and `43–47 / 100` Local Detail (well below `>= 75/100` Pass). |
| **Replay Video Candidate** | **`REPLAY_NOT_WARRANTED`** | Promotional MP4 replay withheld per independent audit. Forward-PDE evolution keyframe strip and snapshot archive are preserved strictly for internal audit provenance. |

---

## 2. Complete Quantitative & Independent Visual Scorecard (`FIT 55% / DEV 20% / SEALED BLIND 25%`)

Primary optimization grid: `120 × 102` (`dx = 40.000 m, dy = 40.196 m`, area-conservative block mean from 10 m buffered 3DEP DEM); fine zero-retune grid: `240 × 205` (`dx = dy = 20.000 m`). Fixed seeds: `(101, 202, 303)`; `domain_class = "open_we"`, `Q_ext = 0.0`.

| Rank / Model | Grid (`Seed`) | `J_p3` Median `± std` | `FIT55` (`m`) | `DEV20` (`m`, `R²`) | `BLIND25` (`m`, `R²`) | **`W45` (`m`, `R²`)** | Nested Core `20 m` (`FULL / W45`) | Relief Sim/Obs (`m`) | Overall `/100` | Local Detail `/100` | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| *Baseline `B0`* | *`40 m` mean* | *—* | *395.6* | *378.0 (`-.050`)* | *385.1 (`-.210`)* | *382.0* | *—* | *0 / 1397* | *—* | *—* | *Null ref* |
| ***Baseline `B1`*** | ***`40 m / 20 m` plane*** | *—* | ***122.1*** | ***117.8 (`+.898`)*** | ***129.9 (`+.862`)*** | ***124.8 (`+.880`)*** | ***`133.8 / 106.6`*** | *1578 / 1397* | *20 (plane)* | *15 (plane)* | ***W45 RMSE Winner*** |
| **#1 `M3_MONOCLINE`** | `40 m` (`s101`) | **`0.4134 ± 0.0340`** | `203.3` | `189.1 (+.737)` | `210.2 (+.639)` | `201.3 (+.688)` | — | `982 / 1397` | **47** | **44** | **FAIL** |
| **#1 `M3_MONOCLINE`** | `20 m` (0-retune) | *—* | `206.5` | `186.5 (+.745)` | `215.1 (+.621)` | `202.9 (+.683)` | `128.7 / 118.8` | `1096 / 1405` | **46** | **43** | **FAIL** |
| **#2 `M5_DIPPING_IMFD`** | `40 m` (`s101`) | `0.4189 ± 0.0169` | `241.0` | `244.2 (+.562)` | `237.9 (+.538)` | `240.7 (+.554)` | — | `648 / 1397` | **46** | **46** | **FAIL** |
| **#2 `M5_DIPPING_IMFD`** | `20 m` (0-retune) | *—* | `220.8` | `234.8 (+.596)` | `240.4 (+.526)` | `237.9 (+.564)` | `188.4 / —` | `840 / 1405` | **44** | **44** | **FAIL** |
| **#3 `M6_ASYMMETRIC`** | `40 m` (`s202`) | `0.4221 ± 0.0279` | `172.8` | `164.4 (+.801)` | `169.6 (+.765)` | `167.4 (+.784)` | — | `1296 / 1397` | **54** | **47** | **FAIL** |
| **#3 `M6_ASYMMETRIC`** | `20 m` (0-retune) | *—* | `188.0` | `172.4 (+.782)` | `174.8 (+.749)` | `173.7 (+.768)` | `183.8 / —` | `1303 / 1405` | **52** | **44** | **FAIL** |
| #4 `M1_CAPROCK_FAULT` | `40 m` (`s303`) | `0.4474 ± 0.0369` | `226.3` | `211.7 (+.671)` | `229.4 (+.571)` | `221.9 (+.621)` | — | `974 / 1397` | — | — | **FAIL** |
| #5 `M1_CURVED_FAULT` | `40 m` (`s202`) | `0.4593 ± 0.0166` | `205.0` | `200.6 (+.705)` | `215.0 (+.623)` | `208.8 (+.664)` | — | `1149 / 1397` | — | — | **FAIL** |
| #6 `M0_DIFFUSION` | `40 m` (`s303`) | `0.6655 ± 0.0329` | `221.0` | `210.2 (+.675)` | `238.5 (+.536)` | `226.6 (+.605)` | — | `673 / 1397` | **24** | **19** | **FAIL (Null)** |

---

## 3. Diagnosed Physical Root Causes & Mechanism Non-Identifiability

1. **Dominant Root Cause — `+930 m` Asymmetric East-vs-West Base Level Under `bc_mode=0, outlet_mask=3`:** Observed West edge (Tule Valley) averages `1592.5 m`, while observed East edge (upper eastern dip-slope, only `~0.9 km` east of the crestline) averages **`2522.5 m` (`+929.9 m` higher)**. Because `bc_mode=0, outlet_mask=3` pins both open edges to `z0 + sx * x` (`sx <= 0.045–0.08`), every active PDE model was forced to plunge `-600` to `-700 m` vertically at `E = 4.0–4.8 km` (`M3 20 m` West-of-crest `W45 = 134.6 m` vs East-of-crest **`365.0 m`, `-292.0 m` bias**).
2. **Sheer Cliff Saturation (`S_crit <= 1.15`):** Real Notch Peak contains `1405 m` relief and `> 1.5–3.2 m/m` Cambrian carbonate / Jurassic granite cliffs. `v3.2` clips hillslope critical gradient at `S_crit <= 1.15`, starving relief on `M3` (`982–1096 m`) and `M5` (`648–840 m`) while saturating `M6`'s eastern asymmetry bounds (`range_width_frac = 0.82/0.85`, `range_asym = 0.84/0.85`).
3. **Unmodeled Oblique Structural Canyon:** Post-hoc NAIP context shows a deep cross-cutting WNW–ESE structural canyon along the carbonate/granite stock contact, whereas 1D-strike models carved periodic parallel E–W grooves (`W45 wb = 1.52–2.06`).
4. **Five-Way Tectonic Non-Identifiability:** Pure diffusion (`M0 = 0.6655`) is decisively rejected, but `#1 M3 (0.4134)`, `#2 M5 (0.4189)`, and `#3 M6 (0.4221)` sit within **`0.0087` `J_p3` units** (`3–4×` smaller than within-family `±0.034` seed spread), with `#4 M1_CAPROCK (0.4474)` within `1σ`. All five active tectonic/stratigraphic mechanisms (`M3, M5, M6, M1_CAPROCK, M1_CURVED`) remain unseparated plausible alternatives.

---

## 4. Provenance & Public Data Checksums (Source-Only Metadata; No Rasters or Binaries Tracked)

- **USGS 3DEP 10 m Buffered DEM (`480×410`, Public Domain):** `sha256: 1d450fb2b0ad368bdc5d4951e755b46e59ab0f47ddc25807f18e2ff72f785f9f` (`1,049,864` bytes)
- **USGS 3DEP 10 m Core DEM (`280×210`, Public Domain):** `sha256: 0c667d5aa89911f0d993d703f5a37decbeda4c59b804d3b6e848debdf7773a33` (`394,424` bytes)
- **USDA NAIP Optical Context PNG (`960×720`, Public Domain, Context/Screening Only):** `sha256: 94493401cb5584886a31da555b7318b1a73c7f6a2cb215e05db2ebf4d148e54d` (`1,347,637` bytes)
- **Audit Record Digests (Untracked Local Archive):** Pre-fit intake audit `31d1b1554a570cc67228fdac7e7459dc2d0955f8e4045757f9da662ce6cd9583`; Single-shot results JSON `5262da72660e536573eb8a22fa9af8b05fb6fc812e84def9ece289eb9f32e198`; Independent blind audit `60d8fe7ce2333f3142ab06615bb0e55c0c0fc4f78cc0b3d4b2d7f28b54ea1daa`.
