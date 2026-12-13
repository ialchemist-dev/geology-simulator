# Public Scientific Governance Note — Option B Public-Catalog Metadata Eligibility Screen (`v4.20`, CP45) & Mount Hillers Gate 0 Source-Metadata Stop (`v4.21`, CP46)

- **Screen & Gate 0 Audit Date (UTC):** `2026-12-12` *(both CP45 `v4.20` and CP46 `v4.21` executed and were independently audited on `2026-12-12 UTC`)*
- **Note Revision Date (UTC):** `2026-12-13` *(replacement V2 note staged directly atop `4e706900440e933f0e3690417f4439a36e06d0da`; supersedes held commit `1552d923`)*
- **Target Documentation Path:** `terrain_fit_v3/docs/CP45-46-METADATA-ELIGIBILITY-AND-GATE0-STOP-NOTE.md`
- **Binding Independent Outcomes:**
  - **CP45 (`v4.20` Metadata Eligibility Screen):** `VERIFIED_V420_OPTION_B_METADATA_SCREEN__CONDITIONAL_SINGLE_PROPOSAL_CAND1_MOUNT_HILLERS_DEV_ONLY__NOT_AUTHORIZED_FOR_ACQUISITION`
  - **CP46 (`v4.21` Mount Hillers Gate 0 FGDC XML Audit):** **`STOP`** (`STOP__GATE0_FAILED_UNVERIFIED_QL_GEOID_VALID_COVERAGE_AND_STAGE1A_PROVENANCE_MISMATCH`)
- **Zero-Acquisition & Strict Preservation Accounting:** Across both CP45 and CP46 combined, **`0` rasters, `0` DEMs, `0` vector geometries, `0` browse images, `0` preflight executions, `0` solver or fitting runs, `0` Option A runs, and `0` replay videos** were acquired or executed. All prior hard stops (`Hurricane Cliffs v4.10/v4.11`, `Comb Ridge v4.12`, `SYN_4 v4.15`, `v4.16`, `v4.18`, permanently spent `Notch Peak CASE_F`, `H10–H13`, `v4.6` REJECTED) and locked engine/selector baselines remain untouched.

> **MANDATORY SCIENTIFIC & EPISTEMIC DISCLAIMER:**
> Public watershed, hydrography, and elevation catalog metadata (USGS Watershed Boundary Dataset, USGS NHDPlus High Resolution, USGS National Map Access API, USGS ScienceBase catalog, and USGS Geographic Names Information System) **cannot prove present-day hydrological closure** and **cannot verify realized raster completeness**. Those catalogs are coarse, largely derived from the same USGS 3DEP topographic lineage, and blind to grid-scale DEM pits, narrow rim saddles, internal `NoData` voids, anthropogenic disturbances, and sub-polygon boundary leaks. All spatial tile checks in CP45–46 establish **nominal catalog bounding-box footprint overlap ONLY — NOT verified valid-pixel coverage, NOT zero-`NoData` confirmation, and NOT realized seamless elevation data**. CP45 estimated only prior likelihood of compact four-open-edge (`BC_OPEN4`) watershed isolation for retrospective `DEV_ONLY` screening (never blind evaluation), and CP46 stopped fail-closed before any raster download.

---

## 1. CP45 (`v4.20`) — Candidate-Agnostic Criteria Lock & Metadata-Only Eligibility Screen

1. **Pre-Query Governance Sequencing (`PASS`):**
   - Candidate-agnostic selection criteria (Rev 2) were locked and independently signed off (`LOCK_APPROVED_FOR_OPTION_B_METADATA_SCREEN`) strictly **before** viewing candidates, fixing footprints, or executing any catalog query.
   - Strictly prior to the first query, a cryptographic pre-query nomination lock froze exactly **`3` `DEV_ONLY`** existing public-land landforms with compact `6.0 × 6.0 km` (`36.0 km² <= 64.0 km²`) regions of interest and `+1.0 km` (`8.0 × 8.0 km`, `64.0 km²`) outer rim collars, each separated by **`>= 110.7 km`** from all permanently excluded prior sites (`CASE_A`, `CASE_B`, `CASE_C`, `CASE_D`, `CASE_F`) and outside restricted military/defense ranges. Zero post-query candidate additions, substitutions, or footprint adjustments occurred.
2. **Metadata-Only Query Purity (`PASS`):**
   - Exactly **`43` pure-JSON metadata files** were archived from official federal catalog services (USGS NHDPlus High Resolution, USGS Watershed Boundary Dataset, USGS Geographic Names Information System, USGS National Map Access API, USGS 3DEP WESM service, and linked USGS ScienceBase catalog metadata), staying well within all caps (`344,732 B <= 1.0 MB` cumulative; max single `49,385 B <= 150 KB`; programmatic `0` vector geometry arrays; `0` rasters or browse images).
   - During Step 2b (`2026-12-12 UTC`), the upstream USGS 3DEP WESM service experienced a server-side HTTP `500/400` outage across all three candidates equally. Original LiDAR acquisition windows, horizontal/vertical datums (`NAD83`/`NAVD88`), and public-domain status were recovered verbatim from linked USGS ScienceBase catalog records, while Quality Level (`QL`) and vertical `GEOID` model remained unverified and were explicitly deferred to Gate 0 FGDC XML verification.
3. **Candidate-by-Candidate Fail-Closed Outcomes:**
   - **`CAND_2` — Big Southern Butte (`Idaho`, BLM National Natural Landmark, `36.0 km²`):** **DISQUALIFIED (`G1.2 + G1.3`)** — maximum ROI contributing-area capture ratio `0.5168 > 0.50` (`18.61 km²`) lacked open-headwater WBD corroboration (overlapping WBD unit classified as `CLOSED BASIN` with karst/internal drainage), accompanied by **`10` mapped NHDPlus sinks** (including the `18.61 km²` top reach itself) and `1` waterbody.
   - **`CAND_3` — Kendrick Peak (`Arizona`, USFS Wilderness, `36.0 km²`):** **DISQUALIFIED (`G1.3`)** — despite a clean NHDPlus capture ratio (`0.1629 <= 0.50`, `+1.0 km` collar `7.50 km²`, zero order-`>= 4` streams), WBD included a non-contributing `CLOSED BASIN` unit alongside **`1` mapped interior NHDPlus sink** (`1.30 km²` 2nd-order flowline), **`6` impounded stock tanks/ponds**, and multi-project 1-meter nominal footprint fragmentation across `4` tile cells and `5` published LiDAR projects.
   - **`CAND_1` — Mount Hillers (`Utah`, BLM Henry Mountains, `36.0 km²`, `DEV_ONLY`):** **CONDITIONAL QUALIFIER (Proposal Only — Not Authorized)** — `55` natural intermittent ROI flowlines (`0` missing attributes, max stream order `3`, max capture `7.36 km²`, ratio `0.2046 <= 0.50`), `+1.0 km` collar (`106` flowlines, max `12.33 km²`, `0` order-`>= 4` streams, zero rim-proximity warning), **`6` radiating open standard WBD HUC12 units** (`0` closed basins), `0` mapped NHDPlus sinks, `0` waterbodies, and `0` populated places. Nominal catalog bounding-box intersection showed full ROI and collar footprint overlap by a single USGS 3DEP 1/3 arc-second (`~10 m`, `2026-06-30` vintage) published record and full ROI nominal footprint overlap by a single published 1-meter bare-earth project (`UT_StatewideSouth_2020_A20`, falling `0.644 km` short of the `+1.0 km` collar south edge and `0.064 km` short of its east edge), alongside an overlapping sparse Abandoned Mine Lands project (`UT_COUTAML_D24`, relative catalog transfer size `~6.6%` of `UT_StatewideSouth_2020_A20`). Independent non-author audit certified a single conditional follow-up manifest proposal (`803 × 803` @ `10.0 m` collar = `2.58 MB <= 3.5 MB`, embedding an aligned `602 × 603` core) strictly contingent on mandatory pre-download Gate 0 FGDC XML verification and explicit user authorization.

---

## 2. CP46 (`v4.21`) — Mount Hillers Gate 0 FGDC XML Audit & Binding `STOP`

1. **Strict Fetch Discipline (`PASS`):**
   - Strictly **`3 / 3`** exact official USGS tile-level FGDC XML metadata files specified by Gate 0 were fetched (`HTTP 200`, `40,198 B` cumulative, each `<= 14 KB << 150 KB`, `0` workarounds, `0` rasters, vectors, or browse images).
2. **Fields Verified Cleanly (`PASS`):**
   - **Public-Domain Reuse:** All `3 / 3` XMLs explicitly verify USGS Public Domain status, zero access constraints, and zero fees, subject only to standard USGS non-warranty, modification-disclosure, requested acknowledgement, and non-endorsement terms (`0` reuse blockers).
   - **Original Collection Windows & Nominal Bounding Boxes:** Confirmed exact original acquisition dates versus publication dates (summarized in §3) and nominal catalog bounding-box overlap with the locked `6 × 6 km` ROI.
3. **Decisive Fail-Closed Gate 0 Blockers & Stage 1A Provenance Defects (`FAIL -> STOP`):**
   - **`0 / 3` XMLs Report USGS Quality Level (`QL`) or Numeric `RMSEz`:** Both 1-meter tile-level XMLs defer positional accuracy and logical consistency to separate external workunit metadata files, while the 1/3 arc-second tile-level XML omits the FGDC data-quality section entirely and flags dataset progress `"In work"`.
   - **`0 / 3` XMLs Report a Vertical `GEOID` Model:** Formal vertical-datum blocks are omitted from both 1-meter XMLs (leaving `NAVD88` meters stated only in abstract prose), and the formal geodetic datum block is omitted from `UT_StatewideSouth_2020_A20`.
   - **`0 / 3` XMLs Contain Valid-Pixel / `NoData` Masks:** Tile-level FGDC XMLs cannot confirm valid bare-earth pixel completeness or absence of `NoData` voids inside the locked `6 × 6 km` ROI on `UT_StatewideSouth_2020_A20`, cannot delineate the partial Abandoned Mine Lands footprint of `UT_COUTAML_D24`, and cannot confirm whether `UT_StatewideSouth_2020_A20` lidar underlies the 1/3 arc-second surface at Mount Hillers.
   - **Stage 1A Static-Product vs. Live-Mosaic Provenance Mismatch & Uncodified `P0` Checks:** Independent 5-axis review confirmed that Stage 1A cited the static `2026-06-30` 1/3 arc-second product while proposing delivery via the dynamic live multi-resolution USGS 3DEP Elevation Image Service (which can blend underlying 1-meter sources server-side and drift over time rather than returning a pinned static tile crop), and had not yet codified single-pull in-memory `602 × 603` Core cropping and `P0` CRS/`NoData == 0`/finite-elevation sanity checks inside the manifest text.
4. **Binding Disposition:** Independent non-author review issued binding **`STOP`** (`STOP__GATE0_FAILED_UNVERIFIED_QL_GEOID_VALID_COVERAGE_AND_STAGE1A_PROVENANCE_MISMATCH`). **Zero raster acquisition is authorized.**

---

## 3. Published USGS 3DEP Project Identifiers Audited (Metadata Only — Nominal Footprint Overlap Only)

| Published USGS Project / Vintage Identifier | Candidate | Product Class | Original Collection Window | Publication Date & Status | Nominal Footprint & Metadata Caveats |
|---|---|---|---|---|---|
| `UT_StatewideSouth_2020_A20` | `CAND_1` Mount Hillers | `1 m` bare-earth LiDAR | `2020-05-02` to `2020-08-23` | `2021-12-17` (`Complete`) | Nominal bbox overlaps full `6 × 6 km` ROI (`0.644 km` S / `0.064 km` E collar shortfall); `QL`, `RMSEz`, `GEOID`, & valid-pixel mask unverified in tile XML |
| `UT_COUTAML_D24` | `CAND_1` Mount Hillers | `1 m` bare-earth LiDAR (AML) | `2024-09-12` to `2024-10-16` | `2026-06-30` (`Complete`) | Nominal bbox overlaps ROI, but relative transfer size (`~6.6%` of `A20`) indicates partial AML footprint; `QL`, `RMSEz`, `GEOID`, & valid-pixel mask unverified |
| `USGS 3DEP 1/3 arc-second (2026-06-30 vintage)` | `CAND_1` Mount Hillers | `~10 m` 3DEP 1/3 arc-second DEM | `2019-10-11` to `2023-10-04` | `2026-07-01` (`In work`) | Nominal bbox overlaps both ROI & `+1.0 km` collar; FGDC data-quality block omitted; `QL`, `GEOID`, valid-pixel mask, & underlying lidar lineage unverified |
| `ID_SouthernID_2018_D19` | `CAND_2` Big Southern Butte | `1 m` bare-earth LiDAR | `2019-09-23` to `2023-06-28` | `2024-05-27` (Catalog) | Nominal bbox overlaps ROI (`CAND_2` disqualified on `G1.2 + G1.3`); `QL` & `GEOID` absent during WESM outage |
| `AZ_Coconino_2019_B19` | `CAND_3` Kendrick Peak | `1 m` bare-earth LiDAR | `2019-08-16` to `2019-08-20` | `2021-01-06` (Catalog) | One of `5` overlapping published projects on `CAND_3` (`CAND_3` disqualified on `G1.3`); `QL` & `GEOID` absent during WESM outage |
| `AZ_NorthCentral_B23` | `CAND_3` Kendrick Peak | `1 m` bare-earth LiDAR | `2023-06-01` to `2023-08-11` | `2026-05-15` (Catalog) | Co-overlaps `CAND_3` alongside `AZ_Coconino_2019_B19`, `AZ_CentralCoconino_B22`, & `AZ_VerdeKaibab_B1/B2_2018` (`CAND_3` disqualified on `G1.3`) |

---

## 4. Governing Audit & Lock SHA-256 Anchors (`6` Core Governance Records)

| Governing Artifact | Role | Verified SHA-256 |
|---|---|---|
| `V420-OPTION-B-SELECTION-CRITERIA-LOCK.md` | CP45 Rev 2 Candidate-Agnostic Criteria Lock | `38290dd13169fb760e8ab3489bef9545eaa86a8c951aaebada709f8a7e71e34b` |
| `V420-CRITERIA-LOCK-SIGN-OFF-R2.md` | CP45 Non-Author Pre-Query Lock Sign-Off (`LOCK_APPROVED`) | `2bed34696fa58bac14c63f8427c1c193cbb719e3f64ffbff0163e6e98650b047` |
| `V420-CANDIDATE-NOMINATIONS-PREQUERY-LOCK.json` | CP45 Pre-Query Nominations & Footprint Lock (`0` queries prior) | `0d32df97b0137e71057b5673d4130daf8ce56cb04ec57e7c3315cb48feda2884` |
| `V420-OPTION-B-INDEPENDENT-AUDIT.md` | CP45 Non-Author Screen Audit (`CONDITIONAL_SINGLE_PROPOSAL`) | `5d136ab49984543b1fe43a463cf85a48fc013e609d8065cc2a64bdf746c1b623` |
| `v421_gate0_evidence_receipt.json` | CP46 Gate 0 FGDC XML Fetch Receipt (`3 / 3` XMLs, `0` rasters) | `89f712141202d4faff203889f6ccda91d3b5c3f8547eef508fd5a989f55c2388` |
| `V421-GATE0-AND-MANIFEST-INDEPENDENT-REVIEW.md` | CP46 Non-Author 5-Axis Review (Binding **`STOP`**) | `c13a5e0dc5568ec41f98ecf09055fc8c20c80e75ecf12b4fefb6c477f9bce934` |
