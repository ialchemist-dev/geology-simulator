# Public Scientific Negative-Result Note — Cache-Only `CASE_A` Willow Creek / Mount Nebo Domain-Adequacy Audit & Permanent Hard Stop (`v4.24`, CP49)

- **Audit & Independent Review Date (UTC):** `2026-12-13` *(CP49 pre-pixel lock, cache-only audit execution, and independent non-author verification were all completed on `2026-12-13 UTC`)*
- **Note Revision Date (UTC):** `2026-12-13` *(replacement V2 note staged directly atop `b3710d5f2f9784fde1800b444052d4b812845133`; supersedes held commit `4b45d220`)*
- **Target Documentation Path:** `terrain_fit_v3/docs/CP49-CASE-A-WILLOW-CREEK-CLOSURE-HARD-STOP-NOTE.md`
- **Site & Designation:** `CASE_A_WHOLE_WATERSHED` — **Willow Creek / Mount Nebo** (`Wasatch Range, Utah`, `10.0 × 5.5 km`, `55.0 km²` at `10 m` spacing; retrospective **`DEVELOPMENT_EXPOSED` / `DEV_ONLY` — NEVER blind**)
- **Binding Independent Verdict:** **`VERIFIED_V424_PERMANENT_CASE_A_HARD_STOP__BLOCK_DRAINAGE_CLIPPED`** *(both `BC_OPEN4` and `BC_M6_OPEN_WE` return `BLOCK_DRAINAGE_CLIPPED` through live untouched `v4.13` `preflight_gate.py`)*
- **Zero-Acquisition & Purity Accounting:** Pure Python (`numpy`, `scipy`, `PIL`, `matplotlib`, stdlib) cache-only audit on the already-cached `10 m` single-grid DEM (`0` downloads, `0` network calls, `0` `.dylib`/`ctypes`/`space_wrapper` loads, `0` forward simulations, `0` optimizer fits, `0` replay videos, `0` other-site or Notch Peak accesses, `0` edits to legacy app or locked baselines).

> **MANDATORY PRESENT-DAY TOPOGRAPHIC PREFLIGHT DISCLOSURE (NOT GEOLOGICAL HISTORY):**
> This preflight audit evaluates **ONLY** present-day surface-water routing enclosure and solver outlet-boundary compatibility on the cached `10 m` DEM. Failing or passing does **NOT** establish geological or paleodrainage formation history, fault timing, antecedent vs. superimposed incision, lithologic uniqueness, or blind generalization.

---

## 1. Pre-Pixel Lock, Single-Grid Honesty & Reliability Verification (`PASS`)

1. **Strict Pre-Pixel Governance Sequencing:** Both `FROZEN_V424_CASE_A_PROTOCOL.json` and `FROZEN_V424_CASE_A_CRITERIA.md` were frozen and independently signed off (`LOCK_APPROVED_FOR_CASE_A_CACHE_ONLY_CLOSURE_AUDIT`) **before** decoding any elevation pixel.
2. **Single-Grid Honesty (`NOT_APPLICABLE_SINGLE_GRID`):** Because no separate outer buffer GeoTIFF exists on disk for `CASE_A`, Gate `P0` verified single-grid integrity (`1000 × 550` Float32 at `10.0 m`, `0` NaN, `0` Inf, `0` sentinels, `2,115.1 m` measured total raster elevation range) and set `overlapParityBand = NOT_APPLICABLE_SINGLE_GRID`. Because single-grid parity is not applicable with no second raster to compare, the schema field `overlapMaxAbsDiffM = 0.0 m` is an **unused placeholder** rather than a measured core-vs-buffer overlap difference (and trunk `ampRatio = 1.0` reflects the single-grid identity `areaFull == areaCore` rather than a measured buffer amplification). Outer-rim clipping was tested symmetrically across all four boundaries (`N`, `S`, `E`, `W`) over `FULL_GRID` (`55.000 km²`), `CORE_INTERIOR` (`5`-cell rim guard, `53.460 km²`), `FIT_55` (`29.502 km²`), and `W45` (`23.958 km²`).
3. **Zero Pit Confounding (`S3` PASS) & `4 / 4` Unanimous PF Routing Stability (`S4` PASS):**
   - `S3` pits are minimal across `FULL_GRID` (`f_pit = 0.001893 << 0.15`, `d_pit_p99 = 0.0000 m << 10.0 m`, `maxBridgePit = 4.7437 m <= 5.0 m`; dominant Salt Creek and Willow Creek entry paths have `<= 1.02 m` pit depth).
   - All `4 / 4` Priority-Flood variants (`PF_EPS1E5_FWD`, `PF_EPS1E5_REV`, `PF_EPS1E4_FWD`, `PF_EPS0_BFS`) unanimously classify `TRUNCATED` with identical `17` major trunks (`>= 0.10 km²`) and `7,780.0 m` inward outer-rim contact (`min CORE_INTERIOR chan05 IoU = 0.98870 >> 0.85`). Even unconditioned `RAW_D8` independently classifies `TRUNCATED` (`IoU = 0.91429`, `6,870.0 m`).

---

## 2. Side-by-Side Matched Boundary-Condition Results (Live Untouched `v4.13` `preflight_gate.py`)

| Gate / Audited Metric | `CASE_A_BC_OPEN4` (`outlet_mask = 15`, All 4 Open) | `CASE_A_BC_M6_OPEN_WE` (`outlet_mask = 3`, S/N Closed) |
|---|---|---|
| **Live `v4.13` Preflight Status** | **`BLOCK_DRAINAGE_CLIPPED`** | **`BLOCK_DRAINAGE_CLIPPED`** |
| **`fitAllowed` / `precedenceTriggered` / `S0–S6`** | **`False`** / **`3`** / `[]` (`S0–S6` clean) | **`False`** / **`3`** / `[]` (`S0–S6` clean) |
| **Upstream Enclosure Verdict (`4 / 4` PF)** | **`TRUNCATED`** (`17` trunks `>= 0.10 km²`) | **`TRUNCATED`** (`17` trunks `>= 0.10 km²`) |
| **Cumulative Inward Outer-Rim Entry (`< 200 m` ceiling)** | **`7,780.0 m`** (`38.9×` ceiling; `E`, `N`, `S`) | **`7,780.0 m`** (`38.9×` ceiling; `E`, `N`, `S`) |
| **Per-Edge Inward Rim Breakdown** | `S = 3,010 m`, `N = 2,990 m`, `E = 1,780 m`, `W = 0 m` | `S = 3,010 m`, `N = 2,990 m`, `E = 1,780 m`, `W = 0 m` |
| **Max Outer-Rim Valley Prominence `D_rim`** | **`171.88 m`** (`T1 >= 15 m`; Salt Creek N-rim canyon, `drop_50m = 8.08 m`) | **`171.88 m`** (`T1 >= 15 m`; Salt Creek N-rim canyon, `drop_50m = 8.08 m`) |
| **Closed-Wall Area Capture (`< 10%` ceiling)** | N/A (open) | `N_wall = 6.18%`, `S_wall = 3.78%` (PASS) |
| **Flow Deflection `FULL_GRID` / `CORE_INTERIOR` (`< 5%`)** | `0.000%` / `0.000%` | `1.095%` / `0.238%` (PASS) |
| **`chan05` IoU `FULL_GRID` / `CORE_INTERIOR` (`>= 0.90`)** | `1.000` / `1.000` | `0.935` / `0.983` (PASS) |
| **Solver-BC Wall Artifact Flag (`outletIncompatible`)** | `NONE` (`False`) | **`NEGLIGIBLE_NS_WALL_ARTIFACT`** (`False`) |

- **Dominant Clipped Trunks & Threshold Invariance:** Outer-rim clipping affects `CORE_INTERIOR`, `FIT_55`, and `W45`, led by **Salt Creek** (`T02`, `14.99 km²`, `171.88 m` North-rim V-canyon with `drop_50m = 8.08 m`, triggering **BOTH `T1` and `T2`**, `2,880 m` combined N+E inward contact) and **Willow Creek** (`T01`, `21.01 km²`, `2,410 m` South-rim contact, triggering **`T2`**), plus **`4` additional `T2`-triggering trunks** (`T07` `380 m`, `T08` `360 m`, `T09` `1,050 m` on N; `T13` `600 m` on S). Classification remains invariant **`TRUNCATED`** across the entire `[0.05, 0.10, 0.25, 0.50] km²` trunk sensitivity sweep (`7,180–7,780 m`) and under the `4`-cell `V47_RIM4` descriptive rim mask (`7,790 m`).
- **Distinguishing Wall Artifacts vs. Outer-Rim Clipping:** Unlike Comb Ridge (`CASE_C`), `BC_M6_OPEN_WE` does **not** trigger an outlet-wall block (`NEGLIGIBLE_NS_WALL_ARTIFACT`) because the two largest basins drain out the open West and East sides — proving that **outer-rim watershed clipping (`7,780 m`)**, rather than N/S wall damming, breaks present-day drainage closure on `CASE_A`.

---

## 3. Relationship to Prior Audited Physics Caveats & Complete `4 / 4` Legacy Utah Unclosed Ledger

- **Pre-Logged Attribution, Measured Relief & Qualitative Glaciation Caveats:** This closure failure compounds — and does not replace — prior audited `v4.7`, `v4.11`, and `H10` limitations on `CASE_A`: `21 / 27` `W45` scale-aware metrics `OBSERVABLY_WRONG` (`0 / 27` resolution-limited, `RMSE 250.3 -> 208.8 m`, `ridge_disp 201.0 -> 489.1 m`, `crestBias +128 m`), a **`+402 m` S→N sloped eastern Salt Creek valley rim**, and **`2,115.1 m` of measured total raster elevation range** across the Wasatch Range window (this measured elevation span is a topographic range across the raster, **not** an attribution of total relief to glaciation). Separately and qualitatively, high-elevation alpine glacial/cirque processes in the Mount Nebo massif are unmodeled by the fluvial-diffusive solver (`SPACE 1.0 + Roering`).
- **Permanent Stopping Action:** Per the frozen stopping rule, `CASE_A_WHOLE_WATERSHED` enters a **permanent hard stop** (`0` DEM extensions, `0` threshold tuning, `0` fitting restarts, `0` replay rendering).
- **Complete `4 / 4` Legacy Utah Development-Site Unclosed Ledger:**

| Legacy Utah Dev Site (`DEV_ONLY`, Never Blind) | Audited Closure / Boundary Disposition | Audit Phase |
|---|---|---|
| **`CASE_A` — Willow Creek / Mount Nebo** (`55.0 km²`) | **Permanent Hard Stop — `BLOCK_DRAINAGE_CLIPPED`** (`7,780 m` E/N/S inward rim, `171.88 m` Salt Creek gorge, `M6` wall artifact negligible; separately, qualitative unmodeled alpine glacial/cirque processes) | `v4.24` (CP49) |
| **`CASE_B` — Mona Fan** (`2.76 km²`) | **Disqualified Open-Boundary Piedmont Apron** (fed by off-domain mountain-front canyons; `6` `W45_interior` seam flips) | `v4.11` / `v4.7` |
| **`CASE_C` — Comb Ridge** (`4.32 / 16.72 km²`) | **Permanent Hard Stop — `BLOCK_CLIPPED_AND_OUTLET_INCOMPATIBLE`** (`2,990 m` E/N/W inward rim + `SIGNIFICANT_NS_WALL_ARTIFACT` `22.07%` interior deflection) | `v4.12` |
| **`CASE_D` — Hurricane Cliffs** (`4.32 / 16.72 / 56.0 km²`) | **Permanent Hard Stop — `BLOCK_CLIPPED_AND_OUTLET_INCOMPATIBLE`** (`161–192 km²` regional Gould Wash trunk, `4,270 m` Tier 1 rim contact, `0` admissible streamgages) | `v4.9–v4.11` |

---

## 4. Governing Audit & Lock SHA-256 Anchors (`6` Core Governance Records)

| Governing Artifact | Role | Verified SHA-256 |
|---|---|---|
| `FROZEN_V424_CASE_A_PROTOCOL.json` | CP49 Pre-Pixel Frozen Machine Protocol | `4afe46a89b3cff667f22969b5dd4450a2766c7e8bc34c1398d7dd1e40b79b244` |
| `FROZEN_V424_CASE_A_CRITERIA.md` | CP49 Pre-Pixel Frozen Criteria Lock | `e6804e5a24e09c79c38ce972b42d36ae6f91294c3ede3656e7d70e472fbd41c4` |
| `V424-CASE-A-PROTOCOL-LOCK-SIGN-OFF.md` | CP49 Non-Author Pre-Pixel Lock Sign-Off (`LOCK_APPROVED`) | `167b2d1e559c246dbeb69fda5a2fd9f0a0ed19b7b65f6e37f47396437576f53c` |
| `preflight_gate.py` (`v4.13` untouched) | Immutable Live Fail-Closed Preflight Evaluator | `9303194fe773bf1d10759d1a7c02f658bcf973b80afff3663a77608306908720` |
| `v424_case_a_closure_audit_summary.json` | CP49 Structured Cache-Only Audit Output | `e632c4116f862d1097b8139bd5d8d369dd484de7ad81df35394aafefc652f714` |
| `V424-CASE-A-CLOSURE-INDEPENDENT-AUDIT.md` | CP49 Independent Non-Author Audit (Binding Hard Stop) | `20be854171b5b6ab3e109cb826a1d154d3bbc6cdaa9772bbac16f2cfedeb0011` |
