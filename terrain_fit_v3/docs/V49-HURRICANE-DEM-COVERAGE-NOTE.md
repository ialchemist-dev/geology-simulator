# Public Diagnostic Note — Read-Only Cached Hurricane Cliffs `10 m` DEM Coverage & Domain-Adequacy Audit (`v4.9`)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`VERIFIED_V49_DOMAIN_INADEQUATE_TRUNCATED`** *(Unanimous `4 / 4` Priority-Flood variants — **`HARD STOP`** + structured missing-evidence receipt; `H13` remains preserved as FAILED with zero retuning or real-site runs)*
- **Scope, Strict Purity & Mandatory Present-Day vs. Geological-History Disclosure:**
  - **Pre-Inspection Frozen Criteria:** All masks, routing modes, pit/rim diagnostics, and mutually exclusive verdict rules (`DIAGNOSIS_NOT_IDENTIFIABLE_FROM_COVERAGE → DOMAIN_INADEQUATE_TRUNCATED → DOMAIN_ADEQUATE_CONTAINED`) were frozen by a non-author evaluator strictly **before** reading any elevation pixels, statistics, or routing arrays (lazy GeoTIFF header tags and bounding-box metadata only).
  - **Strictly Read-Only Pure Python (`2.78 s`):** Executed solely on the existing cached `10 m` Hurricane Cliffs USGS 3DEP GeoTIFFs (`EPSG:26912`, Core `2.4 × 1.8 km` [`180×240`] & Buffer `4.4 × 3.8 km` [`380×440`, `+1 km` symmetric margin]) with **`0`** `ctypes`/`.dylib` loads (`'space_wrapper' not in sys.modules`), **`0`** simulations, **`0`** optimizer fits, **`0`** extrapolated boundary sources, **`0`** new data fetches, **`0`** Notch Peak (`CASE_F`, permanently spent) or blind-site accesses, and **`0`** replays. Locked `space_lem.cpp` (`1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), immutable `.dylib` (`8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`), `v3.2` selector (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`), retro dev-set `v3.5` (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**), and `H13` Stage 1 archives remain untouched.
  - **Present-Day Flow Direction vs. Geological History:** Deterministic D8 and Priority-Flood DEM routing measures **strictly present-day topographic surface-water flow direction, modern closed depressions/pits, and modern contributing-area enclosure within cached DEM bounds**. It **cannot** by itself prove geological or paleodrainage formation history (fault-slip chronology, antecedent vs. superimposed incision, paleocapture/reversal, or burial history).

---

## 1. Registration Parity, Common-Mask Core-vs-Buffer Comparison & Artifact Isolation

| Audit Dimension | Independently Verified Measurement (Cached `10 m` Hurricane Cliffs Core & Buffer, `EPSG:26912`) |
|---|---|
| **Gate `P0` (Registration & Overlap)** | **PASS (`11 / 11`):** `10.0 × 10.0 m`, `0` NaN/Inf/sentinel pixels, South-to-North (`raw[::-1, :]`) Core-in-Buffer `[100:280, 100:340]` overlap **`Δ_overlap = 0.000e+00 m <= 1e-4 m`** (unflipped negative check `157.86 m`). |
| **Pit / Flat Reliability (`R2–R3`)** | **ALL CLEAR (`R0–R4 = False`):** Sparse shallow pits (`BUFFER_FULL`: `446` sinks, `f_pit_area = 0.611% <= 15%`, `d_pit_p99_all = 0.0 m <= 10 m`, `max = 6.09 m`, `V_pit = 24,690 m³`; `CORE_INTERIOR`: `77` sinks, `f_pit_area = 0.353%`, `max = 2.97 m`). **`4 / 4` unanimous PF verdict** (`PF_EPS1E5_FWD`, `PF_EPS1E5_REV`, `PF_EPS1E4_FWD`, `PF_EPS0_BFS`) with minimum `CORE_INTERIOR` channel (`>= 0.05 km²`) **`IoU = 0.9882 >> 0.85`**. |
| **Core vs. Buffer on Common Physical Masks (`BC_OPEN4`, `PF_EPS1E5_FWD`)** | `CORE_INTERIOR` (`50 m` rim guard): `d8DirAgree = 1.000`, `c05 IoU = 0.905`, `c25 IoU = 0.802` (`Chamfer = 22.7 m`), `max A: 2.763 → 5.028 km²` (`R_amp = 1.82×`). **`FIT_55`** (`N < 4113600 m`): `max A: 2.228 → 4.494 km²`, `26.0%` of `>= 0.05 km²` (`46.8%` of `>= 0.25 km²`) channels amplified `>= 2.0×` (`c25 IoU = 0.756`, `Chamfer = 27.9 m`). **`W45`** (`N >= 4113600 m`): `max A: 2.763 → 5.028 km²`, `95.8%` of `>= 0.25 km²` pixels amplified `>= 1.25×`. |
| **Major Trunk Outer-Buffer Truncation (`BC_OPEN4`, `K = 2` trunks `>= 0.25 km²`)** | **Dominant `Trunk T1`** (pour point `E = 297585, N = 4114245`, `A_buf = 5.028 km²` vs `A_core = 2.763 km²`, traversing BOTH `FIT_55` & `W45`) triggers **BOTH `T1` AND `T2`** unanimously (`4/4` PF, stable across `0.10` & `0.50 km²` thresholds; `maxPitOnPath = 2.393 m <= 5.0 m`):<br>• **Outer `East` Rim (`E = 300195.0, N = 4112085.0, z = 1274.985 m`):** **`D_rim = 36.317 m >= 15.0 m`** (`W_rim = 140.0 m`, **`drop_50m = 2.995 m >= 2.0 m`**, `L_E = 90.0 m`) → **`T1 = True`**.<br>• **Outer `South` Rim (`E = 299195.0, N = 4111505.0, z = 1246.351 m`):** **`L_S = 1,100.0 m`** (`D_rim = 8.329 m`, `W_rim = 170.0 m`, `drop_50m = 6.472 m`). Combined **`L_inward = 1,190.0 m >= 250 m`**, **`f_perim = 0.08934 >= 0.05`** → **`T2 = True`**.<br>• Secondary SW scarp **`Trunk T2`** (`0.307 km²`, `FIT_55` only) is cleanly enclosed (`L_inward = 0.0 m`). |
| **Outlet / Rim Artifact Isolation (`BC_WEST1` vs. `BC_OPEN4`)** | Closing the North rim under solver-style `BC_WEST1` (`outlet_mask = 1`) captures **`13.627 km²` (`81.50%` of total `16.72 km²` Buffer area)** into an artificial closed-North-wall rim chute, deflecting **`13.48%`** of `BUFFER_FULL` (pooling directly north of Core inside `CASE_D_HURRICANE_BUFFER`'s northern `W45` zone; `0.235%` deflection inside `CORE_INTERIOR`). |

---

## 2. Exact Missing-Evidence Receipt & Hard-Stop Scope

- **Why the Audit Stopped Without Extrapolation:** The cached `4.4 × 3.8 km` Buffer fails to enclose the modern surface-water contributing area of dominant `Trunk T1` along **BOTH `East (E > 300200 m)`** (an incised `36.3 m`-deep, `140 m`-wide bedrock gorge) and **`South (N < 4111500 m)`** (`1,100 m` of inward-sloping headwater perimeter), directly impacting `CORE_INTERIOR`, `FIT_55`, and `W45`. Simultaneously, present-day `T1` flow exits the North rim, meaning a West-only (`outlet_mask = 1`) solver boundary artificially dams `81.50%` of the Buffer along the North wall.
- **Exact Missing Evidence Recorded:** Closing `Trunk T1`'s modern topographic divide requires bounded same-product USGS 3DEP DEM expansion **eastward (`E > 300200 m`)** and **southward (`N < 4111500 m`)** until the modern watershed boundary closes inside the raster without hitting outer-rim truncation. No boundary inflows were extrapolated, no upstream contributing area was guessed, and no new raster data were fetched during this audit.

---

## 3. Untracked Local Archive SHA-256 Digests

- `hurricane-cliffs-core-10m.tif` (cached input): `a0a8ced7b1e58a7584e4102cd738c089b7c5612fcdd7e8f3e26a00cc47338c6d`
- `hurricane-cliffs-buffer-10m.tif` (cached input): `5c1ed9ac67632ae83221111b47f2d09fadd8ab214248e77e52d88b5030fa4125`
- `FROZEN_V49_DOMAIN_ADEQUACY_CRITERIA.md`: `8da1bcb04cf51cd728198ed618e66187313ba47c10a80e58efbb66ef7f7a3aa5`
- `FROZEN_V49_DOMAIN_ADEQUACY_PROTOCOL.json`: `a232568f395dc1043c8d2af9cad09e812791c341cf43d8462c600525ccc30981`
- `run_v49_hurricane_domain_adequacy.py`: `c4c80b4228c2ae38acdeb89db3602afb63856d8038cabe574235612d789496df`
- `v49_domain_adequacy_summary.json`: `7374176162e8230f60ff5d796f56a2a93f453b701e2107057198660701fdac82`
- `v49_core_vs_buffer_routing_audit.png`: `d05496825f5c40f7d48e07da6300510ec0b32401138e442791ba003b9632f33a`
- `V49-DOMAIN-ADEQUACY-INDEPENDENT-AUDIT.md`: `af694f0493d7d5583f4b4c68ca7afdf82625e3a5f6537a1b8e064eb1654a4737`
