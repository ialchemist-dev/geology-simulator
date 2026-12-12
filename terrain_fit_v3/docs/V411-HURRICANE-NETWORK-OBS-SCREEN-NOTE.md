# Public Diagnostic Note — Bounded Hurricane Cliffs (`Trunk T1`) Official Public Watershed & Network Observation Admissibility Screen (`v4.11`)

- **Date (UTC):** `2026-12-12`
- **Disposition:** **`NO_ADMISSIBLE_INDEPENDENT_NETWORK_OBSERVATION_FOR_HURRICANE_T1`** *(Strictly bounded to the screened official public records listed below; `v4.10` Tier 1 `56.0 km²` hard stop and `H13` failure preserved untouched; `100.0 km²` Tier 2 ceiling was **not** fetched or tested)*
- **Scope, Strict Purity & Qualified Provenance Discipline:**
  - **Tiny Read-Only Official Public Metadata/Tabular Queries Only (`10` Files, `53,913 B` Total, Queried `2026-12-12 UTC`):** Executed strictly `returnGeometry=false`, `format=rdb`, and `returnCountOnly=true` official USGS catalog/tabular queries (`0` vector geometries, `0` rasters, `0` bulk payloads, `0` Tier 2 fetches, `0` fitting, `0` simulations, `0` `H13` reruns, `0` blind-site or Notch Peak [`CASE_F`, permanently spent] accesses, `0` replays, `0` locked-engine/`main` edits). Locked `space_lem.cpp` (`1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01`), immutable `.dylib` (`8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9`), `v3.2` selector (`4a34eb1a20dc817b5f6bc70448c23042e35d1ddc59313c18396ace8537c2d52e`), and retro dev-set `v3.5` (`4b3df1448d86f800c747958f308ea672d9e6966de1cabeabf8f69def18b9a62a`, **NOT blind-tested**) remain untouched.
  - **Bounded Scope of Negative Finding & Qualified Lineage:** Among the screened official public records (`USGS NHDPlus_HR`, `WBD`, `3DHP`, `NWIS`, `NHDPlusGage`, plus catalog attestations for `Utah DWR`, `WCWCD`, and `USDA NRCS Warner Draw / Gould Wash Plan–EIS`), no admissible provenance-independent boundary observation was identified to constrain Hurricane `Trunk T1` contributing area, rim entry location, or geological-timescale incision flux. This does not rule out unscreened, proprietary, or future field records. Hydrography products sharing USGS 3DEP/topographic elevation lineage corroborate regional scale strictly as derived catalog context, not independent physical evidence.

---

## 1. Source-by-Source Official Public Observation Admissibility Matrix (Hurricane `Trunk T1`)

| Official Public Source & Source-Specific Date | Qualified Lineage vs. 3DEP DEM | Scale / Outlet Relevance to `CASE_D` (`T1`) | Area / Entry / Flux Admissible? | Verified Findings & Honest Classification |
|---|---|---|---|---|
| **`USGS NHDPlus_HR`** (`MapServer/3` & `0`; service refreshed `Oct 2022`, queried `2026-12-12 UTC`) | **DERIVED_FROM_3DEP** *(service metadata: built from NHD, WBD, and USGS 3DEP `1/3` arc-sec `10 m` DEM)* | Local reach crosses Core/Buffer (`4` segments, `4.94 km`, `fcode=46007` ephemeral) | **NO / NO / NO** *(shared 3DEP DEM lineage; no measured flux)* | Identifies `Trunk T1` as 4th-order ephemeral reach `15010008000005` (`totdasqkm = 161.62 → 166.12 km²`), suggesting regional scale as derived catalog context. `NHDPlusGage`: **`0 / 3`** gages on Gould Wash (all 3 on Virgin River mainstem, `956–1,314 sq mi`). |
| **`USGS WBD HUC12`** (`MapServer/6`; `loaddate 2024-08-15 UTC`, queried `2026-12-12 UTC`) | **TOPO_ELEVATION_DERIVED** *(delineated from USGS topographic/elevation sources per WBD lineage; not independent flux)* | Coarse regional HUC12 (`80–112 km²` units; far coarser than `T1` rim entry) | **NO / NO / NO** | `150100080901` Upper Gould Wash (`111.57 km²`) → `150100080902` Lower Gould Wash (`80.39 km²`; combined **`191.96 km²`**). |
| **`USGS 3DHP_all`** (`MapServer`; service refreshed `2026-09-04`, queried `2026-12-12 UTC`) | **DERIVED_FROM_3DEP** *(USGS Elevation-Derived Hydrography program built on 3DEP)* | **`0`** Layer 94 `Elevation Workunit Area` features over Tier 1 (`138` legacy NHD flowlines) | **NO / NO / NO** | No published 3DEP-EDH workunit over `HUC 15010008` in queried metadata; catchments and drainage-area derivatives explicitly unpopulated in service metadata. |
| **`USGS NWIS`** (`waterservices.usgs.gov`, `siteStatus=all`, queried `2026-12-12 UTC`; sample dates `1981-08-28..1982-05-07`) | **INDEPENDENT PHYSICAL** *(where active/historical gages exist)* | **`0 / 25`** `ST` sites inside or upstream of `CASE_D` (all `25` lie north at `lat >= 37.17109°N > Tier 1 37.16353°N`) | **NO / NO / NO** | Lone Gould Wash site `371130113193001` (`GOULD WASH AT MOUTH, UT`) lies **`5.97 km` NW downstream** at Virgin River confluence, blank `drain_area_va`, strictly **`n = 2`** discrete `1981-08-28..1982-05-07` `qw` grab visits (`0` continuous `dv/uv`, `0` peak `pk`). |
| **Utah DWR / WCWCD & USDA NRCS Plan–EIS** *(catalog attestations checked `2026-12-12 UTC`; no cached state/district API download)* | **MISSING / SYNTHETIC_MODEL** *(ungaged `TR-20/HEC-HMS` event flood modeling)* | Targets downstream urban Hurricane City flood mitigation; ungaged ephemeral wash | **NO / NO / NO** | Screened public catalog records show no continuous state/district streamgage upstream of Hurricane City; NRCS `~64.5 sq mi` flood hydrographs are synthetic rainfall-runoff models, not at-site discharge observations or `10^5–10^6 yr` incision flux. |

---

## 2. Distinct Alternative Decision (No Guessed Boundary)

- **Preserve Hurricane Cliffs Hard Stop Without Extrapolation:** In `v4.10`, the tested **`56.0 km²` (`800×700`) Tier 1 trial failed to close `Trunk T1`** (`A_tier1 = 20.694 km²`, `L_inward = 4,270 m` across East and South outer rims); the planned **`100.0 km²` Tier 2 ceiling was not fetched or tested**; **derived regional mapping (`NHDPlus_HR` `161.62–166.12 km²`, `WBD` `191.96 km²`) suggests the small local footprint is inadequate** to enclose modern Gould Wash; and no admissible provenance-independent boundary observation was found among the screened official public records. Hurricane Cliffs therefore remains stopped with zero further expansion or inferred discharge.
- **Single Approved Alternative (Recorded Prior to Testing):** Pivot next read-only domain-adequacy testing to already-exposed, already-cached **`CASE_C_COMB_RIDGE`** (`comb-ridge-core-10m.tif` `77becc0e...` + `comb-ridge-buffer-10m.tif` `71f29088...`, `20 m` fine grid, `15 / 27` `v4.7` `OBSERVABLY_WRONG` spatial morphology cells, `0` new downloads; `CASE_A_WHOLE_WATERSHED` retained as secondary backup; open-boundary `CASE_B_MONA_FAN` excluded), **strictly gated on a pre-frozen read-only `v4.9`-style DEM domain-adequacy audit first** (without assuming Comb/Butler Wash closure and comparing `BC_OPEN4` against `CASE_C`'s existing `M5` two-sided outlet configuration).

---

## 3. Untracked Local Archive SHA-256 Digests

- `HURRICANE-T1-NETWORK-OBS-ADMISSIBILITY-SCREEN.md`: `cba7dda67fa938e83f50e16adb9c211c82f1286f6d01d88b500b92df1742c3cf`
- `v411_network_obs_admissibility_screen.json`: `525ef0a4b1b0e73e7987928f3d1a116765e9c372aa251e9111c009081f4add62`
- `V411-NETWORK-OBS-INDEPENDENT-AUDIT.md`: `51a819d80be0f785f199894a2decfdd05dbd945214db9b142199b2d11e9bde57`
- `usgs_wbd_huc12_meta.json`: `df06b280a87f6abd6c96290f4dc9395014a4308ee995a74921eebb9fb6208dd3`
- `usgs_wbd_gould_chain.json`: `b3c4b6842d900c4f2404691862ee73e87b15488f259f776d300d54cab2896c27`
- `usgs_nhdplushr_t1_tabular.json`: `2e9fdaec86fe5e6b7de51f1f12a3f1437b05e547586ce968ade09b0394a1c31f`
- `usgs_nhdplushr_gages.json`: `e6ce016db20f682845ec71cefaa9958d147859ae75de83db6b86c7b9643e0075`
- `usgs_3dhp_lineage_hurricane.json`: `1ecb07ddf5034517cfd605633c6d3c709ef26734f979612d7e62bca879472b19`
- `usgs_nwis_sites_basic.rdb`: `11f4afd877e6e03ff6ae9e31a6d857a42fdbac793cbf682a46160ce26bb943ed`
- `usgs_nwis_gould_mouth_series.rdb`: `64814fc3928a69c7e34da0c3ae474509a9085b29654e600c9e091104e70ca8f3`
