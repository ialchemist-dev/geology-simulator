# Public Diagnostic Note — Pre-Inspection Frozen Read-Only Cached Comb Ridge (`CASE_C`) Domain-Adequacy & Two-Sided Outlet Audit (`v4.12`)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`VERIFIED_V412_DOMAIN_INADEQUATE_TRUNCATED__AND__SIGNIFICANT_NS_WALL_ARTIFACT`** *(Unanimous `4 / 4` Priority-Flood variants — **`HARD STOP`**, zero auto-pivot to another site, zero extrapolation; Hurricane Cliffs `v4.10`/`v4.11` hard stop and `H13` failure preserved untouched)*
- **Scope, Pre-Inspection Discipline & Present-Day vs. Geological-History Disclosure:**
  - **Pre-Inspection Frozen Criteria:** All physical masks, pit/outlet thresholds, symmetric 4-edge outer-rim rules (`N/S/E/W`), `BC_OPEN4` vs. existing `M5` two-sided `open_we` (`outlet_mask = 3`) diagnostics, and mutually exclusive verdicts (`DIAGNOSIS_NOT_IDENTIFIABLE_FROM_COVERAGE → DOMAIN_INADEQUATE_TRUNCATED → DOMAIN_ADEQUATE_CONTAINED`) were frozen by a non-author evaluator strictly **before** reading any Comb Ridge elevation pixels or routing arrays (lazy GeoTIFF header tags, non-elevation bbox/split metadata, and verified `v3.5` `M5` `domainClass = "open_we"` code only). Neither Comb Wash nor Butler Wash closure was assumed a priori.
  - **Strictly Read-Only Pure Python (`3.19 s`):** Executed solely on existing cached `10 m` Comb Ridge USGS 3DEP GeoTIFFs (`EPSG:26912`, Core `2.4 × 1.8 km` [`180×240`] & Buffer `4.4 × 3.8 km` [`380×440`, `+1 km` symmetric margin]) with **`0`** downloads, **`0`** `ctypes`/`.dylib` loads (`'space_wrapper' not in sys.modules`), **`0`** simulations, **`0`** inverse fitting, **`0`** extrapolated boundary sources, **`0`** auto-pivots, **`0`** new blind-site or Notch Peak (`CASE_F`, permanently spent) accesses, and **`0`** replays. Locked `space_lem.cpp` (`1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), immutable `.dylib` (`8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`), `v3.2` selector (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`), and retro dev-set `v3.5` (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**) remain untouched.
  - **Present-Day Flow Direction vs. Geological History:** Deterministic D8 and Priority-Flood DEM routing measures **strictly present-day topographic surface-water flow direction, modern pits, and modern contributing-area enclosure within cached DEM bounds**. It **cannot** by itself prove geological or paleodrainage formation history.

---

## 1. Registration, Core-vs-Buffer Domain Adequacy & Two-Sided `M5` Solver-BC Audit

| Audit Dimension | Independently Verified Measurement (Cached `10 m` Comb Ridge Core & Buffer, `EPSG:26912`) |
|---|---|
| **Gate `P0` (Registration & Overlap)** | **PASS (`12 / 12`):** `10.0 × 10.0 m`, Core `180×240` (`E 619000–621400, N 4142200–4144000`, `z = 1411.69–1660.80 m`), Buffer `380×440` (`E 618000–622400, N 4141200–4145000`, `z = 1399.72–1682.37 m`), `0` NaN/Inf/sentinel, South-to-North (`raw[::-1, :]`) overlap **`Δ_overlap = 0.000000e+00 m <= 1e-4 m`** (unflipped check `144.36 m`). |
| **Pit & PF Stability (`R0–R4`)** | **ALL CLEAR (`R0–R4 = false`):** Minimal pits (`BUFFER_FULL`: `699` sinks, `f_pit = 1.063% <= 15%`, `d_p99_all = 0.0077 m <= 10 m`, `max = 1.423 m`, `V_pit = 26,792.2 m³`; `CORE_INTERIOR`: `f_pit = 0.985%`, `max = 1.151 m`). **`4 / 4` unanimous PF verdict** (`PF_EPS1E5_FWD/REV`, `PF_EPS1E4_FWD`, `PF_EPS0_BFS`) with minimum `CORE_INTERIOR` `c05` **`IoU = 0.95702 >> 0.85`**, invariant across **`[0.05, 0.10, 0.25, 0.50] km²`** thresholds. |
| **Core vs. Buffer Common Masks (`BC_OPEN4`, `PF_EPS1E5_FWD`)** | `CORE_INTERIOR` (`50 m` rim guard): `max A: 1.8536 → 5.4962 km²` (`2.97×`), `c05 IoU = 0.8499`, `c25 IoU = 0.5928` (`Chamfer = 49.4 m`). **`FIT_55`** (`j_core ∈ [5, 100)`): `max A: 1.8536 → 5.4962 km²`, `78.3%` of `>= 0.25 km²` pixels amplified `>= 2×`. **`W45`** (`j_core ∈ [100, 175)`): `max A: 0.5737 → 3.5028 km²` (**`6.11×`**), `88.6%` of `>= 0.25 km²` amplified `>= 2×`, **`c25 IoU = 0.3370`** (`Chamfer = 69.4 m`). |
| **Major Trunk Outer-Buffer Truncation (`BC_OPEN4`, primary `>= 0.10 km²`)** | **Unanimous `DOMAIN_INADEQUATE_TRUNCATED` (`sumL_in = 2,990.0 m` across outer `N`, `E`, `W` rims; invariant `4/4` PF & `4/4` area thresholds):**<br>• **`T1` (East Flank / Butler Wash):** `A_buf = 5.4962 km²` vs `A_core = 1.8536 km²` (`2.97×`; traverses `FIT_55` & `W45`), **`L_in = 1,870.0 m` (`12.93%`)** on `N` (`1,030 m`, `D_rim = 8.626 m`) & `E` (`840 m`, `D_rim = 14.419 m`, `drop_50m = 2.638 m`), `maxPit = 1.310 m <= 5 m` → **`T2 = true`**.<br>• **`T2` (West Flank / Comb Wash):** **`A_buf = 2.8544 km²` vs `A_core = 0.0279 km²` (`102.31×`**; traverses `FIT_55` & `W45`), **`L_in = 1,120.0 m` (`12.50%`)** on `N` (`460 m`, `D_rim = 16.219 m`, `drop_50m = 0.690 m`) & `W` (`660 m`, `D_rim = 8.862 m`, `drop_50m = 7.717 m`), `maxPit = 0.675 m <= 5 m` → **`T2 = true`**.<br>• Contained `FIT_55` trunks `T3` (`1.002 km²`) & `T4` (`0.443 km²`; merges into `T1` on `PF_EPS1E4`/`PF_EPS0_BFS` leaving `sumL_in = 2,990.0 m` unchanged): `L_in = 0.0 m`. |
| **Open vs. Existing `M5` Two-Sided Outlet (`BC_M5_OPEN_WE`, `outlet_mask = 3`)** | **`SIGNIFICANT_NS_WALL_ARTIFACT` on BOTH Core & Buffer:** All `4 / 4` major trunks drain **North → South (`exitFlank = S`)**, so closing North & South walls in `M5` (`open_we`: W/E open, N/S closed) dams both flanking strike valleys against the South wall: **Core** `S_wall = 18.46% >= 10%`, `CORE_INTERIOR c05 IoU = 0.8717 < 0.90`; **Buffer** **`f_bc_deflected(CORE_INTERIOR) = 22.07% >> 5%`** (`FIT_55 = 26.43%`, `W45 = 16.55%`), **`c05 IoU = 0.2684 << 0.90`** (`Chamfer = 24.11 m`). |

---

## 2. Hard-Stop Disposition & Missing-Evidence Receipt

- **Clean Stop Without Auto-Pivot:** Both flanking strike-parallel valleys enter off-Buffer across **`East (E > 622400 m)`**, **`North (N > 4145000 m)`**, and **`West (E < 618000 m)`**, while existing `M5` `open_we` outlets conflict directly with southward strike drainage on both Core and Buffer. Per pre-frozen stop rules, this experiment halted cleanly with **zero downloads**, **zero extrapolated inflows**, **zero inverse fitting**, and **zero automatic pivot to another site**.

---

## 3. Untracked Local Archive SHA-256 Digests

- `comb-ridge-core-10m.tif` (cached input): `77becc0e8476ceae98bac34508ba1e7518b222fbbe1db47a3bf9c56e445beb76`
- `comb-ridge-buffer-10m.tif` (cached input): `71f290888ced872e7f7eb446565a985ef28e6464d45e7b1d713f2593fdc79214`
- `FROZEN_V412_COMB_RIDGE_CRITERIA.md`: `536d605f7e7d6b5a2c27fbedaef5463e79f7a814c99f740b1e6bc7922c755372`
- `FROZEN_V412_COMB_RIDGE_PROTOCOL.json`: `088ea1272b78a2c21ae68544c3a1ddaa75bd9f320658850274fc059e49c8a24a`
- `run_v412_comb_ridge_domain_adequacy.py`: `6a54c7110e18322803031605032c9d569604f8568ac351b9726eb7a2d860b199`
- `v412_comb_ridge_domain_adequacy_summary.json`: `b3ce0faf40d593c9cd338830be141d593b1eb9bc350c9dc4f1c4852fe5e839f4`
- `v412_comb_ridge_routing_audit.png`: `09ff1f27d0f3850f6b118c75d7f882a934e24f93dc750ad12267bef70b874768`
- `V412-COMB-RIDGE-DOMAIN-ADEQUACY-INDEPENDENT-AUDIT.md`: `4ed01c0462fa85c128bc8680a94769370f3c66c8434d74ca66fb49d9cefb384f`
