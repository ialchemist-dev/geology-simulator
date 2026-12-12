# Public Diagnostic Note — Hurricane Cliffs (`CASE_D`) External Bedrock Map Prior Comparison (`UGS M-293DR`)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`NEGATIVE_WITHIN_CAPROCK_OUTCROP_PRIOR__POSITIVE_SYMMETRIC_FAULT_ALIGNMENT__STOP_NO_FULL_OPTIMIZER`** *(cheap `<= 60`-eval local diagnostic halted cleanly; no full optimizer executed; `v3.2` locks and `v3.5` control remain untouched)*
- **Scope, Attribution & Non-Redistribution Disclosures:**
  - **Already-Exposed Development Site Only (`Retro Dev-Set — NOT Blind`):** Conducted strictly on already-exposed `CASE_D_HURRICANE_BUFFER` (`4.4 × 3.8 km`, `EPSG:26912`). Site-by-site provenance screening confirmed `CASE_D` is the **sole qualifying dev site** (`CASE_A` Mount Nebo: marginal, `0` live `1:24k` hits & unlayered `M6`; `CASE_C` Comb Ridge: too coarse at `1:500,000` `±254.0 m` NMAS = `64%–195%` of Navajo outcrop width; `CASE_B` Mona Fan: `0` bedrock contacts).
  - **Source Attribution & Non-Redistribution:** Map observations are derived from **Biek, R. F. (2022), *Geologic Map of the Hurricane Quadrangle, Washington County, Utah (GIS Reproduction of UGS Map M-187 [2003])*: Utah Geological Survey Map `M-293DR`, scale `1:24,000`, `doi:10.34191/M-293DR`** (UGS copyright, openly accessible for non-commercial research with attribution). Map layers were cached strictly locally for evaluation and are **NOT redistributed or tracked in this repository**.
  - **Shared Topographic-Base Lineage Disclosure:** `M-293DR` `Layer 55` contains `'Bedding, inclined, photogrammetric (3-point)'` and a 1D FIT-55% elevation-threshold baseline (`M_strat_naive`) achieves `W45 IoU = 0.7524` on the plateau caprock complex (`Pk*/Ptb + TRmt`), confirming `M-187 (2003)` mapped stratigraphic contacts on the USGS `1:24,000` Hurricane 7.5' topographic quadrangle base prior to 2022 GeMS digitization. Accordingly, mapped classes are treated strictly as **geological field observations with shared topo-base lineage**, NOT infallible ground truth.
  - **Governance Disclosures:** Zero Notch Peak (`CASE_F`, permanently spent) or new blind-site access; `v3.5` (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`) was **NOT blind-tested**; zero solver C++ edits (executed against exact immutable binary `libspace_lem_1239dfd52731.dylib`, `sha256: 8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`).

---

## 1. Pre-Fit Georegistration, Common Masks & Dual Anti-Leakage Verification

- **CRS, Fault Alignment & Neatline Mask (`PASS <= 25 m`):** All four `M-293DR` layers (`Geologic Units id=60`, `GeologicLines id=58`, `GeologicSymbols id=55`, `StructureLines id=57`) arrived natively in `EPSG:26912`. Primary Hurricane Fault scarp-toe alignment against the `10 m` 3DEP DEM is **`|median| = 13.48 m`** (`signed -4.00 m`; `W45 |med| = 11.70 m`, `signed -1.43 m`, ~1× `1:24k` NMAS `±12.19 m`, zero datum shift). Accounting for the exact NAD27→NAD83 eastern quadrangle neatline leaves **`97.80%`** valid common-mask coverage at `25 m` (`97.83%` at `40 m`, `0` overlaps). `Layer 55` footwall plateau bedding dips have medians of `4.0°` (`FIT 55%`, `78.6% <= 10°`) and `3.0°` (`W45`, `88.9% <= 10°`).
- **Pre-Committed Rock-Competence Classes:** Official UGS unit descriptions identify `TRmt` (*Timpoweap Mbr, Moenkopi Fm*, `41.63%` of box) as planar-bedded cherty limestone forming the Hurricane Plateau caprock above `Pkh/Pkf/Pkt/Ptb` (`16.15%`). Locked primary plateau caprock target **`Pk*/Ptb + TRmt`** (`56.41%` FIT55, `62.23%` W45) and secondary literal Permian **`Pk*/Ptb`** (`19.15%` FIT55, `13.36%` W45) were scored separately; Quaternary basalt `Class V` (`Qbgw/Qbi/Qbv2`: `2.05%` FIT55, `0.03%` W45) was tracked explicitly (yielding identical 3-seed median `W45` scores to `4` d.p., max per-seed difference `0.0001`, whether excluded or treated as non-`H`).
- **Dual Anti-Leakage (`Gate M1: PASS`):** Every withheld `W45` map cell (`j >= 52` @ 40 m, `j >= 83` @ 25 m) was poisoned to `INVALID (-1)` during fitting. Simultaneous `W45` DEM poisoning (`NaN` / `+999,999`) + random `W45` map scrambling produced **bit-exact `0.0 m` elevation and `0.0` loss difference** across both `Arm 2` and `Arm 3` (mass closure `<= 5.46e-13`).

---

## 2. Negative Result — Within-`M1_CAPROCK` Rock-Unit Outcrop Prior (`Gates M2 & M3: FAIL`)

Starting from frozen `v3.5` `CASE_D` 3-seed basins (`[101, 202, 303]`), four compute-fair arms ran at `40 m` (`<= 60` Powell evals/seed on 6 stratigraphic/throw/diffusivity DOFs) with zero-retune `25 m` evaluation against matched baselines (`B0 W45 = 111.27 m`, `B1 W45 = 71.14 m`, `M_strat_naive` `25 m W45 +TRmt IoU = 0.7524 / Ch = 153.36 m`; `Pk*/Ptb IoU = 0.1552 / Ch = 350.77 m`). All `5/5` rendered `25 m` PNGs were inspected by a strictly non-author visual evaluator under unchanged Phase 1–3 rubrics.

| `25 m` Arm (`3`-Seed Medians, Common Valid Mask) | Rep Seed | `W45 +TRmt IoU` (`M_naive = .7524`) | `W45 +TRmt Ch Mean` | `Pk*/Ptb W45 IoU` | `W45 DEM RMSE` | `W45 Slope L1` | `FULL / W45 wb` | Independent Visual (`Ov / Loc`) | Gates `M2 / M3` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **Arm 0 (`v3.5` Frozen)** | `202` *(ref `101`)* | `0.2849` | `217.08 m` | **`0.1177`** | **`53.14 m`** | **`0.4015`** | `0.56 / 0.67` | `71/57` *(`s101: 76/62`)* | Baseline |
| **Arm 1 (`DEM Polish`, 60e)** | `202` | `0.3193` | `213.71 m` | `0.1113` | `53.90 m` | `0.4689` | `0.55 / 0.67` | `70/55` (`-1/-2`) | Control |
| **Arm 2 (`+FIT Map Dice`, 60e)** | `202` | `0.3604` (`+0.041` vs A1) | `209.16 m` (`-3.65%`) | `0.0945` | `53.81 m` (`+1.26%`) | **`0.4713` (`+0.070` FAIL)** | `0.54 / 0.67` | `70/56` (`-1/-1`) | **FAIL / FAIL** |
| **Arm 3 (`+Dice + Thick 87.1 m`)** | `101` | `0.3700` (`+0.051` vs A1) | `215.61 m` (`-0.68%`) | `0.1095` | **`55.39 m` (`+4.24%` FAIL)** | `0.4124` (`+0.011`) | `0.63 / 0.72` | `74/60` (`-2/-2` vs `A0 s101`) | **FAIL / FAIL** |

- **Diagnosed Structural Ceiling:** Although `Arm 3`'s dip-corrected FIT-55% cliff-face thickness prior (`87.08 m`, `sigma = 25 m`) contracted 3-seed `lith_thick` std **`-66.7%`** (`15.01 → 4.99 m`) and `log10(K_hard1)` std **`-62.9%`** (`0.0653 → 0.0242`), it expanded `W_tot` std `4.5×` (`2.65 → 11.89 m`) and failed both `M2` (`W45 IoU = 0.360–0.370 < 0.5× M_strat_naive`) and `M3` (`+4.24%` DEM RMSE; visual `-2/-2`). Direct outcrop inspection identified a **structural ceiling inside `M1_CAPROCK_FAULT`**: because `M1_CAPROCK` enforces a flat `lith_dip = 0°` bed with thin initial cover (`H0 = 0.5 m`) and zero syn-tectonic hanging-wall alluvial fill, any shallower `lith_top_rel` lifting `Bed 1` onto the gently tilted eastern plateau simultaneously exposes false-positive bare bedrock across the NW Quaternary alluvial valley floor, whereas lifting `Bed 1` via `W_tot` degrades withheld `W45` DEM RMSE.

---

## 3. Qualified Positive Result — Symmetric `Layer 58` Fault-Location Prior (`40 m`, 30 Evals)

Separately from `L_map^FIT` (preventing layered-only cross-family bias), applying **only** the symmetric FIT-55% `Layer 58` Hurricane Fault trace prior (`x0_frac = 0.07453`, `strike = +19.94°`, `<= 30` Powell evals) equally across all three competing mechanisms yielded a qualified positive geometric alignment result:

| Mechanism Family (Rep Seed) | `L_fit` (+FaultPri) Before → After | `40 m W45 RMSE` Before → After | Strike Before → After (`Layer 58 FULL: +22.48°`) | **Withheld `W45` Fault Offset Before → After** |
|---|---:|---:|---:|---:|
| **`M1_CAPROCK_FAULT` (`s101`)** | `0.3739 →` **`0.3656` (`#1`)** | `49.87 → 50.14 m` | `+25.73° → +21.56°` | **`130.36 → 30.65 m` (`4.25×` cut)** |
| **`M3_MONOCLINE` (`s101`)** | `0.4395 → 0.3928` (`#2`) | `83.33 → 67.14 m` (`-19.4%`) | `+35.00° → +23.08°` | **`236.08 → 36.91 m` (`6.40×` cut)** |
| **`M1_CURVED_FAULT` (`s303`)** | `2.2824 → 1.0292` (`#3`) | `110.14 → 59.42 m` (`-46.0%`) | `-26.58° → +19.95°` | **`1143.53 → 22.06 m` (`51.8×` cut)** |

- **Practical Distinction & Untracked Archive Digests:** Independent `1:24,000` fault polylines cleanly localize surface fault strike/position across competing families (`4.25×–51.8×` withheld fault-offset reduction while keeping `M1_CAPROCK` `#1`; note that on `M1_CURVED_FAULT` `s303`, relocating only `(x0_frac, strike_deg, W_tot)` cut `W45` RMSE `-46.0%` while pure `FIT` DEM loss rose `0.419 → 1.029` because the remaining parameters stayed frozen in the prior wrong-side basin), whereas rock-unit outcrop priors fail inside fixed horizontal `M1_CAPROCK_FAULT` due to its structural model ceiling. Because this fault check is single-site and unblinded and does not cure plateau topography, no full optimizer was run and `v3.5` remains untouched. Full SHA-256 digests of untracked local archives:
  - `PREFIT-M293DR-VALIDATION.md`: `62a9e9eea3e8bfe1b4f6fc4ae03f29daec5d2eda350568de2c9de6aebcab0cc1`
  - `FROZEN_CASE_D_MAP_DIAGNOSTIC_PROTOCOL.json`: `395ba8601b5c07caafeb1ebeefe8da93ba8e0922bb70f131548f426fc0e31e94`
  - `case_d_cheap_map_diagnostic_summary.json`: `af2561024e195d19f8ffc11f135b7736e3cffa2cd4f17a8aca3ff796231166a7`
  - `CASE-D-MAP-PRIOR-INDEPENDENT-AUDIT.md`: `19be9c4e068ffec38a01fa60572f8ba4eb13e9b9772b61e4ae20c06e40a742eb`
