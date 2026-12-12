# Public Diagnostic Note — Bounded `v4.10` Tier 1 Hurricane Cliffs `10 m` DEM Extension Hard Stop

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`VERIFIED_V410_TIER1_UNCLOSED_HARD_STOP`** *(Unanimous `4 / 4` Priority-Flood variants — **`EXT_INCONCLUSIVE_OR_UNCLOSED_HARD_STOP`**, `E5_unclosedOnTier1OuterRim = true`, **`DO_NOT_FETCH_TIER2`**, zero extrapolation; `H13` remains preserved as FAILED)*
- **Scope, Cache Isolation & Mandatory Present-Day vs. Geological-History Disclosure:**
  - **Development-Only Pre-Signed Extension (`CASE_D`, NOT Blind):** Executed ONLY the independently signed Tier 1 diagnostic probe (`800 × 700` px, `56.00 km²`, `+3.6 km` East & `+3.2 km` South from cached Buffer) from the exact same official public USGS 3DEP Seamless Elevation ImageServer (`EPSG:26912` `NAD83 / UTM zone 12N`, `NAVD88` orthometric meters, `10.0 m`, `Float32`, `RSP_BilinearInterpolation`, Public Domain `17 U.S.C. § 105`, Attribution: *U.S. Geological Survey, The National Map, 3D Elevation Program (3DEP)*). Stored strictly in an isolated local cache (`2,754,008 B <= 3,500,000 B` cap, SHA-256 & receipt verified) with **zero redistribution** in source control.
  - **Strictly Read-Only Pure Python (`5.61 s`):** Re-executed solely the frozen `v4.9` present-day drainage-closure audit (`0` `ctypes`/`.dylib` loads, `'space_wrapper' not in sys.modules`, `0` simulations, `0` optimizer fits, `0` extrapolated boundary sources, `0` Tier 2 fetches, `0` Notch Peak (`CASE_F`, permanently spent) or blind-site accesses, `0` replays). Locked `space_lem.cpp` (`1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), immutable `.dylib` (`8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`), `v3.2` selector (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`), retro dev-set `v3.5` (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**), `H13` Stage 1 archives, and `v4.9` audit remain untouched.
  - **Present-Day Flow Direction vs. Geological History:** Deterministic D8 and Priority-Flood DEM routing measures **strictly present-day topographic surface-water flow direction, modern pits, and modern contributing-area enclosure within raster bounds**. It **cannot** by itself prove geological or paleodrainage formation history.

---

## 1. Registration, Overlap Parity & Frozen Tier 1 Drainage-Closure Results

| Audit Dimension | Independently Verified Measurement (`v4.10` Tier 1: `E 295800–303800 × N 4108300–4115300`, `56.0 km²`) |
|---|---|
| **Gate `P0` & Overlap Parity** | **PASS (`7 / 7`):** `EPSG:26912`, `10.0 m`, `800×700`, tiepoint `(295800.0, 4115300.0)`, `0` NaN/Inf/sentinel, `z ∈ [993.48, 1674.23] m`, file size **`2,754,008 B <= 3,500,000 B`**. **`BAND_1_EXACT_PARITY_PASS`:** **`max\|Tier1 - Buffer\| = 0.000000e+00 m`** and **`max\|Tier1 - Core\| = 0.000000e+00 m`** (unflipped check `522.36 m`). Former Buffer South-edge warning (`RMS = 1.258 m`) independently verified via row-by-row 2nd-difference test as steep natural cliff topography (`seamHardFail = false`). |
| **Pit & Routing Stability (`E0–E4`)** | **ALL CLEAR (`E0–E4 = false`):** Minimal pits (`TIER1_FULL`: `1,216` sinks, `f_pit = 1.321% <= 15%`, `d_p99_all = 0.225 m <= 10 m`, `max = 7.44 m` west of `T1`; `T1` path `maxPit = 2.393 m <= 5.0 m`). **`4 / 4` unanimous PF verdict** (`min4PF_IoU = 0.9882 >> 0.85`), **`CORE_INTERIOR` `c05` & `c25` IoU vs. cached Buffer = `1.00000` (`0.0 m` Chamfer)**, stable across `0.10 / 0.25 / 0.50 km²` thresholds. |
| **Dominant `Trunk T1` Non-Closure (`E5 = true`)** | **Widens Instead of Closing:** Contributing area grows **`4.12×`** vs. cached Buffer (**`7.49×`** vs. Core): `A_core = 2.763 km² → A_buf = 5.028 km² →` **`A_tier1 = 20.694 km²`** (affecting BOTH `FIT_55` & `W45`). Active inward outer-rim contact widens **`3.59×`** (`1,190 m / 8.93%` → **`4,270.0 m / 14.03%`**), unanimously triggering **BOTH `T1` & `T2`**:<br>• **Outer `East` Rim (`E = 303795.0, N = 4108875.0, z = 1355.116 m`):** **`D_rim = 20.068 m >= 15.0 m`** (`W_rim = 60.0 m`, **`drop_50m = 2.557 m >= 2.0 m`**, `L_E = 1,980.0 m`) → **`T1 = true`**.<br>• **Outer `South` Rim (`E = 300735.0, N = 4108305.0, z = 1344.429 m`):** **`L_S = 2,290.0 m`** (`D_rim = 0.645 m`). Combined **`L_inward = 4,270.0 m >= 250 m`**, **`f_perim = 14.028% >= 5.0%`** → **`T2 = true`**.<br>• Secondary SW scarp **`Trunk T2`** (`0.307 km²`, `FIT_55` only) remains cleanly enclosed (`L_in = 0.0 m`). |
| **Solver-BC Artifact (`BC_WEST1`)** | Closing the North edge under diagnostic `BC_WEST1` (`outlet_mask = 1`) captures **`38.761 km²` (`69.22%` of Tier 1)** into an artificial North-wall rim chute (`6.11%` full-grid / `0.003%` core deflection). |

---

## 2. Hard-Stop Disposition (`DO_NOT_FETCH_TIER2`)

- **Why Execution Stopped Without Tier 2 or Extrapolation:** Extending `+3.6 km` East and `+3.2 km` South (`56.0 km²`) expanded `Trunk T1` to `20.694 km²` while expanding its open SE rim contact more than threefold (`1,190 → 4,270 m`), empirically confirming connection to the larger regional SE upland (Gould Wash scale) rather than closure against a local divide. Per the pre-signed stopping rules, **Tier 2 (`100 km²`) is NOT fetched**, no synthetic boundary inflows are extrapolated, `H13` is NOT reopened, and no further Hurricane DEM raster downloads are triggered.

---

## 3. Untracked Local Archive SHA-256 Digests

- `HURRICANE-T1-EXTENSION-MANIFEST-SPEC.md`: `29e5a50b2c7729745980360268ab3a9200725bdc88d885e52760f92267a486c0`
- `HURRICANE_T1_EXTENSION_MANIFEST.json`: `1bfe7c28023a347a163f6557bd70e690f6e7b01d789366dce4ba530fdbcd40c3`
- `V410-EXTENSION-MANIFEST-REVIEWER-SIGNOFF.md`: `73d91fb4e9a1b8b6ca24f58ffde45799ea4150538748d637faafa4743681d37e`
- `hurricane-cliffs-ext-t1-10m.tif` (isolated local cache, never redistributed): `3a05fc0d62d6dae44e9d1d8c909f476427448437e13ce3fc56ab53b22e40d9fb`
- `hurricane-cliffs-ext-t1-10m.tif.receipt.json`: `1ab9f27721ae2f8d167839e0a8c3113cad636923990d107397ecd24c43714d5b`
- `run_v410_tier1_closure_audit.py`: `0bbfe04683693c986d099de82e5a49bf56119743d475361026c513e9b62b693e`
- `v410_tier1_closure_summary.json`: `514d3aeb57d4f0dcf0833aa3c608d89a68812c8072c4bced9b4a720aef88c3c2`
- `v410_tier1_closure_audit.png`: `9e3e68f1a2b86249ef0d38d8eb94f7387aaaef081e6d22943eefafd6d49593ec`
- `V410-TIER1-CLOSURE-INDEPENDENT-AUDIT.md`: `f73cae091afe2146fcccda99c10abf9855fc19b64726b0ec55c49313cb2e3c6f`
