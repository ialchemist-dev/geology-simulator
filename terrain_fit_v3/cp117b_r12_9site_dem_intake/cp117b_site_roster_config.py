#!/usr/bin/env python3
"""
CP117-B R12 (BENCH-9SITE-V1) — Frozen Pre-Outcome Site Roster, Governance Locks & Non-DEM Prior Config.

Pure declarative configuration + closed-form prior algebra matching approved
CP117-A R2 (`3cd9a463...`) Table 2.3 & §3.3A/B byte-for-byte, incorporating
independent review notes N1–N6, R1–R11 audit closures (`cd6a9595...`,
`1f825768...`, `56d4620b...`, `f1b9aa5c...`, `dd9549fe...`, `ebcd3468...`,
`de6d3420...`, `21b3cde1...`, `e5e56224...`, `4920568b...`, `a2ad8caa...`),
and R12 ConnectTimeout MRO & full-graph SSLError scan closures (R11-H1/R11-N1).

Strictly zero external GIS dependencies, zero hardcoded user paths, and zero
live network side effects on import.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple


# ==============================================================================
# 1. DYNAMIC WORKSPACE-RELATIVE PATH RESOLUTION (ZERO HARDCODED USER PATHS)
# ==============================================================================

PACKAGE_DIR: Path = Path(__file__).resolve().parent
PHASE3_DIR: Path = PACKAGE_DIR.parent
REPO_ROOT: Path = PACKAGE_DIR.parents[3]

SCOPE_ID: str = "BENCH-9SITE-V1"
CHECKPOINT_ID: str = "CP117-B-R12"
CP117B_VERSION: str = CHECKPOINT_ID


def resolve_phase3_path(rel_path: str) -> Path:
    """Resolve a path relative to phase3_local_detail dynamically."""
    return (PHASE3_DIR / rel_path).resolve()


# ==============================================================================
# 2. CRYPTOGRAPHICALLY PINNED IMMUTABLE UPSTREAM & R1–R11 ANCHORS (16/16)
# ==============================================================================

IMMUTABLE_ANCHORS: Tuple[Dict[str, Any], ...] = (
    {
        "anchor_id": "CP117A_R2_DESIGN",
        "phase3_rel_path": (
            "v10_7_cp117a_9site_benchmark_design/"
            "CP117A_R2_9SITE_BENCHMARK_PREREGISTRATION_DESIGN.md"
        ),
        "bytes": 72961,
        "sha256": "3cd9a46308667fcd944682b077a66ca7e152c2182079a453d068f1dd519df5ba",
    },
    {
        "anchor_id": "CP117A_R2_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117a_9site_benchmark_design/"
            "CP117A_R2_INDEPENDENT_9SITE_DESIGN_REVIEW.md"
        ),
        "bytes": 27947,
        "sha256": "73eda9941730584c97245ab9dbedaa4cc2811be33894857d820fe9e8cd0027a0",
    },
    {
        "anchor_id": "S1_ATT105D2_NPZ",
        "phase3_rel_path": (
            "v9_5_att105d2_elder_creek_intake_execution/results/"
            "att105d2_elder_creek_obsH_25m_frozen.npz"
        ),
        "bytes": 1196841,
        "sha256": "955ff7d67ad5b6aeb0248ddb17b3e2b520f58060dc0bfe2260493a2899ca697f",
    },
    {
        "anchor_id": "S1_ATT105D2_RECEIPT",
        "phase3_rel_path": (
            "v9_5_att105d2_elder_creek_intake_execution/results/"
            "att105d2_elder_creek_post_intake_receipt.json"
        ),
        "bytes": 30056,
        "sha256": "97b1fbca36447111aafe3075875ef2ccb8e996dfb0ec3d6ee9a326e527daf601",
    },
    {
        "anchor_id": "ATT105D_R3_REFERENCE",
        "phase3_rel_path": (
            "v9_5_att105d1_r3_elder_creek_intake_readiness_runner/"
            "run_att105d_r3_elder_creek_intake.py"
        ),
        "bytes": 276416,
        "sha256": "5cbb95b2a6f83bb16e6a5b1ed342d61da005aae7af649eaf1518606d68067f8c",
    },
    {
        "anchor_id": "CP117B_R1_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_9site_dem_intake/"
            "CP117B_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 29847,
        "sha256": "cd6a9595eec39daf1543110fdb9193d398f29acfcf4f5a47a2d7f402d028ab17",
    },
    {
        "anchor_id": "CP117B_R2_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_r2_9site_dem_intake/"
            "CP117B_R2_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 26059,
        "sha256": "1f825768fd62575d8cecfd50f44dc022969a65035d45cf7338b107dcf2d008de",
    },
    {
        "anchor_id": "CP117B_R3_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_r3_9site_dem_intake/"
            "CP117B_R3_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 26518,
        "sha256": "56d4620b8e69ecef9d5bae95c964c9679a36b34a35349cad4d7beb1b3c10edd4",
    },
    {
        "anchor_id": "CP117B_R4_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_r4_9site_dem_intake/"
            "CP117B_R4_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 20316,
        "sha256": "f1b9aa5c770948ccc25576e749cb31731f78444bc4bf25aac52d044da8a17a57",
    },
    {
        "anchor_id": "CP117B_R5_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_r5_9site_dem_intake/"
            "CP117B_R5_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 20736,
        "sha256": "dd9549fe686eea88b62a7c1a0471e7ba9324c9b178ab4860b55df4d8b059f758",
    },
    {
        "anchor_id": "CP117B_R6_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_r6_9site_dem_intake/"
            "CP117B_R6_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 17266,
        "sha256": "ebcd346881c740704973c41b30f2eba8a621f8a85660cf079b6efff3f6b376fb",
    },
    {
        "anchor_id": "CP117B_R7_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_r7_9site_dem_intake/"
            "CP117B_R7_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 13601,
        "sha256": "de6d34208fadeaa59f1636ad4ba8d1db9cc14d1d77daf85a67906fea63fe0ff9",
    },
    {
        "anchor_id": "CP117B_R8_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_r8_9site_dem_intake/"
            "CP117B_R8_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 17799,
        "sha256": "21b3cde12904eba0c9acacd4535449439c672fb26fe0ee9cab507b099092592c",
    },
    {
        "anchor_id": "CP117B_R9_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_r9_9site_dem_intake/"
            "CP117B_R9_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 13423,
        "sha256": "e5e5622418990b8b69777f896a2d409adb01d650757a374941b5c97025978fcf",
    },
    {
        "anchor_id": "CP117B_R10_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_r10_9site_dem_intake/"
            "CP117B_R10_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 11451,
        "sha256": "4920568bd44faaa34e6b5ed3f6590197a42fe92481757664dd79539bed4a6c6e",
    },
    {
        "anchor_id": "CP117B_R11_REVIEW",
        "phase3_rel_path": (
            "v10_7_cp117b_r11_9site_dem_intake/"
            "CP117B_R11_INDEPENDENT_READINESS_REVIEW.md"
        ),
        "bytes": 15788,
        "sha256": "a2ad8caa9102c982b59ea81d9d6c028a575fff9b68312af9c5dbd63c5d60145c",
    },
)


def sha256_file(path: Path) -> Tuple[str, int]:
    """Return `(hex_sha256, file_bytes)` for a file using streaming reads."""
    h = hashlib.sha256()
    total = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
            total += len(chunk)
    return h.hexdigest(), total


def verify_immutable_anchors(
    anchors: Tuple[Dict[str, Any], ...] = IMMUTABLE_ANCHORS,
) -> Dict[str, Any]:
    """Verify every pinned upstream immutable anchor by byte length and SHA-256."""
    results: List[Dict[str, Any]] = []
    mismatches: List[str] = []
    for item in anchors:
        p = resolve_phase3_path(item["phase3_rel_path"])
        if not p.is_file():
            mismatches.append(f"{item['anchor_id']}: missing file {item['phase3_rel_path']}")
            results.append(
                {
                    "anchor_id": item["anchor_id"],
                    "rel_path": item["phase3_rel_path"],
                    "passed": False,
                    "reason": "MISSING",
                }
            )
            continue
        got_sha, got_bytes = sha256_file(p)
        ok = (got_sha == item["sha256"]) and (got_bytes == int(item["bytes"]))
        if not ok:
            mismatches.append(
                f"{item['anchor_id']}: got ({got_bytes} B, {got_sha[:12]}), "
                f"expected ({item['bytes']} B, {item['sha256'][:12]})"
            )
        results.append(
            {
                "anchor_id": item["anchor_id"],
                "rel_path": item["phase3_rel_path"],
                "bytes": got_bytes,
                "sha256": got_sha,
                "passed": ok,
            }
        )
    return {
        "passed": len(mismatches) == 0,
        "verified_count": sum(1 for r in results if r["passed"]),
        "expected_count": len(anchors),
        "mismatches": mismatches,
        "anchors": results,
    }


# ==============================================================================
# 3. EXACT ALLOWLISTED US FEDERAL HOSTS (10 HOSTS: 9 R2 §1.2 + SCOPED EPA STREAMCAT)
# ==============================================================================

# 7 core T0 metadata hosts from CP117-A R2 §1.2
T0_METADATA_GET_HOSTS: Tuple[str, ...] = (
    "waterservices.usgs.gov",
    "api.water.usgs.gov",
    "hydro.nationalmap.gov",
    "index.nationalmap.gov",
    "tnmaccess.nationalmap.gov",
    "nid.sec.usace.army.mil",
    "www.mrlc.gov",
)

# 10th US Federal host (R5): official EPA StreamCat API replacing retired USGS NLDI /tot.
# STRICTLY path-scoped inside BoundedFederalHttpClient to T0 GET /StreamCat/streams/metrics ONLY!
T0_STREAMCAT_GET_ONLY_HOSTS: Tuple[str, ...] = (
    "api.epa.gov",
)

# In T0 (KS-6):
#  - prd-tnm.s3.amazonaws.com may ONLY receive HTTP HEAD (0 body bytes).
#  - elevation.nationalmap.gov may ONLY receive JSON service metadata GET
#    (/arcgis/rest/services/3DEPElevation/ImageServer?f=json, 0 B DEM raster;
#    exportImage is HARD-FORBIDDEN in stage T0!).
T0_HEAD_ONLY_HOSTS: Tuple[str, ...] = (
    "prd-tnm.s3.amazonaws.com",
)
T0_IMAGESERVER_META_ONLY_HOSTS: Tuple[str, ...] = (
    "elevation.nationalmap.gov",
)

# In T1, DEM acquisition is restricted exclusively to Path A (COG Range) and Path B (ImageServer).
T1_DEM_ALLOWED_HOSTS: Tuple[str, ...] = (
    "prd-tnm.s3.amazonaws.com",
    "elevation.nationalmap.gov",
)

ALL_AUTHORIZED_FEDERAL_HOSTS: Tuple[str, ...] = tuple(
    dict.fromkeys(T0_METADATA_GET_HOSTS + T0_STREAMCAT_GET_ONLY_HOSTS + T1_DEM_ALLOWED_HOSTS)
)
AUTHORIZED_FEDERAL_HOSTS: Tuple[str, ...] = ALL_AUTHORIZED_FEDERAL_HOSTS

# H6: Strictly single-hop canonical redirect cap matching CP117-A R2 §1.2 (A4)
HTTP_MAX_REDIRECT_HOPS: int = 1
HTTP_DEFAULT_TIMEOUT_S: float = 30.0
HTTP_MAX_TRANSIENT_RETRIES: int = 2
HTTP_RETRY_BACKOFF_S: Tuple[float, ...] = (2.0, 5.0)

# Hard operational budgets (strictly within CP117-A R2 §1.2 & §5.3A ceilings; R5 StreamCat + retry headroom)
T0_GLOBAL_IMAGESERVER_META_SITE_ID: str = "GLOBAL_IMAGESERVER_META"
T0_MAX_TOTAL_BYTES: int = int(3.2 * 1024 * 1024)       # 3,355,443 B (<= R2 3.6 MiB ceiling)
T0_R2_HARD_CEILING_BYTES: int = int(3.6 * 1024 * 1024)  # 3,774,873 B
T0_MAX_BYTES_PER_SITE: int = 450 * 1024                # 460,800 B per candidate & GLOBAL_IMAGESERVER_META
T0_MAX_BYTES_PER_REQUEST: int = 200 * 1024             # 204,800 B per request
T0_MAX_GETS_PER_SITE: int = 20                         # R5-H3: 3 RULE-SUB-D0 cands + out-of-bbox + transient retries
T0_MAX_GETS_TOTAL: int = 160                           # accommodates 8 primaries + backups + transient 502/503/504 retries
T0_MAX_HEADS_TOTAL: int = 48                           # zero-body S3 Range probes budgeted separately from GETs

# R5: Exact 17 authoritative EPA StreamCat watershed (`*ws`) metrics replacing retired USGS NLDI /tot.
# Sourced from exact federal datasets: USACE NID, MRLC NLCD 2019, and USGS Soller/Olson Surficial & Lithology.
STREAMCAT_METRIC_NAMES: Tuple[str, ...] = (
    # KS-3: USACE NID & NABD dam density & storage
    "damdens",
    "damnrmstor",
    "damnidstor",
    "nabd_dens",
    # KS-4: MRLC NLCD 2019 Urban (21..24) & Agriculture (81, 82)
    "pcturbop2019",
    "pcturblo2019",
    "pcturbmd2019",
    "pcturbhi2019",
    "pctcrop2019",
    "pcthay2019",
    # KS-5b: USGS Lithology carbonate residual bedrock
    "pctcarbresid",
    # KS-5a: 5-class USGS Surficial Glacial partition + NLCD 2019 Perennial Ice/Snow
    "pctglactilclay",
    "pctglactilloam",
    "pctglactilcrs",
    "pctglaclakefine",
    "pctglaclakecrs",
    "pctice2019",
)
STREAMCAT_REQUIRED_WS_KEYS: Tuple[str, ...] = tuple(f"{m}ws" for m in STREAMCAT_METRIC_NAMES)

T1_MAX_BYTES_PER_SITE: int = 80 * 1000 * 1000          # 80 MB/site hard cap
T1_MAX_TOTAL_BYTES: int = 640 * 1000 * 1000            # 640 MB 8-site aggregate cap (<< 1.2 GB)
T1_MAX_COG_HEADER_BYTES: int = 512 * 1024              # <= 512 KiB IFD/header discovery per COG
T1_PATH_B_MAX_DIM_PX: int = 4000                       # ImageServer max width/height
T1_MAX_SITE_NPZ_BYTES: int = 3 * 1024 * 1024           # <= 3 MiB per frozen site .npz
T1_MAX_FROZEN_ARCHIVE_BYTES: int = 30 * 1024 * 1024    # <= 30 MiB total 9-site frozen archive (incl. manifest!)
T1_MAX_OVERVIEW_PNG_BYTES: int = 4 * 1024 * 1024       # <= 4 MiB 3x3 ground-truth overview PNG

# Grid & collar geometry
TARGET_DX_M: float = 25.0
DEFAULT_COLLAR_M: float = 750.0
MIN_COLLAR_GATE_C1_M: float = 500.0
OUTER_BORDER_NO_TOUCH_PX: int = 2
IC400_SIGMA_M: float = 400.0
IC_BC_BAND_WIDTH_CELLS: int = 8  # 200 m measured-edge transition band (matching CP108-C / CP109)


# ==============================================================================
# 4. KILL-SWITCH (KS-1..KS-7) & GATE C1 NUMERIC THRESHOLDS
# ==============================================================================

KILL_SWITCH_THRESHOLDS: Dict[str, Any] = {
    "KS_1_allowed_datums": ("NAD83", "WGS84"),
    "KS_1_max_proj_err_m": 5.0,
    "KS_2_min_area_km2": 8.0,
    "KS_2_max_area_km2": 45.0,
    "KS_3_max_major_dams": 0,
    "KS_3_major_dam_storage_acre_ft": 50.0,  # R5-H1: Exact immutable CP117-A R2 §1.2 (3cd9a463...) threshold!
    "KS_3_max_waterbody_reservoir_count": 0,
    "KS_3_max_lake_area_km2": 0.10,
    "KS_4_max_urban_pct": 5.0,          # NLCD 21 + 22 + 23 + 24
    "KS_4_max_total_ag_pct": 35.0,      # NLCD 81 (Pasture/Hay) + NLCD 82 (Cultivated Crops)
    "KS_5a_max_glacial_pct": 5.0,       # Pleistocene cirque / moraine / thick till
    "KS_5b_max_karst_pct": 10.0,        # Active cavernous carbonate karst outcrop
    "KS_5b_max_piracy_systems": 0,      # Documented losing-stream / cave-conduit / NHDPlusSink piracy
    "KS_6_min_3dep_coverage_frac": 1.0,
    "KS_6_max_site_fetch_bytes": T1_MAX_BYTES_PER_SITE,
    "KS_6_max_total_fetch_bytes": T1_MAX_TOTAL_BYTES,
}

GATE_C1_THRESHOLDS: Dict[str, Any] = {
    "min_exterior_collar_margin_m": 500.0,
    "outer_border_no_touch_px": 2,
    "max_f_edge_area_d8": 0.0,
    "max_f_edge_area_dinf": 0.0,
    "max_L_inward_entry_m": 0.0,
    "required_n_basin_outlets_d8": 1,
    "snap_search_radius_m": 150.0,       # 6 px bounded snap search window
    "strict_outlet_snap_dist_m": 75.0,   # CP117-A R2 §1.2 strict Gate C1
    "max_rel_area_err_coarse": 0.10,     # hard intake abort bound (10%)
    "strict_rel_area_err_vs_pub": 0.05,  # CP117-A R2 §1.2 strict Gate C1 (5%)
    "max_f_pit_area_basin": 0.05,
    "max_d_pit_p99_basin_m": 5.0,
    "required_unanimous_4PF_flag": 1,
    "min_basin_chan05_IoU_4PF": 0.90,
    "max_n_nodata_roi": 0,
}

M_SUB_MATCH_SPEC: Dict[str, Any] = {
    "min_area_km2": 3.0,
    "max_area_km2": 10.0,
    "target_area_km2": 5.5,
    "max_subcatchments": 3,
    "fallback_min_area_km2": 2.0,
    "fallback_max_area_km2": 10.0,
    "aggregation_rule": "equal_weight_mean_plus_per_subcatchment",
}


# ==============================================================================
# 5. PRE-LOCKED 5-CLASS NON-DEM PRIOR TABLE (CP117-A R2 §3.3A/B + NOTE N1)
# ==============================================================================

SCALING_REFERENCE_ANCHOR: Dict[str, Any] = {
    "label": "CP116 FV-P1..P3 3-seed mean",
    "U_ref_mm_yr": 0.300,
    "R_sub1_ref_m": 456.8,
    "k_sn_ref_m": 83.5,
    "s50_ref": 0.453,
    "K_r2_ref": 2.25e-5,
    "K_s2_ref": 4.05e-5,
    "K_s_over_K_r_T2": 1.80,
    "D_2_ref": 1.30e-2,
    "T_2_ref_Myr": 4.0,
    "dt_2_ref_yr": 500.0,
    "n_steps_T2": 8000,
    "m_exp_T2": 0.43,
    "V_settle_T2": 0.85,
    "K_r1_ref": 1.00e-5,
    "K_s1_ref": 1.00e-5,
    "K_s_over_K_r_T1": 1.00,
    "D_1_ref": 2.50e-2,
    "S_crit_T1": 1.25,
    "omega_crit_T1": 0.0,
    "T_1_ref_kyr": 150.0,
    "dt_1_ref_yr": 500.0,
    "n_steps_T1": 300,
    "m_exp_T1": 0.50,
    "V_settle_T1": 1.00,
    "F_f": 0.20,
    "H_star": 0.50,
    "phi": 0.30,
    "roering_L_m": 125.0,
    "d_adv_A_m2": 1.0e6,
}

LITH_CLIMATE_PRIOR_TABLE: Dict[Tuple[str, str], Dict[str, float]] = {
    ("L1_ACTIVE_CLASTIC", "HUMID"): {
        "K_r_T2": 2.25e-5,
        "K_s_T2": 4.05e-5,
        "D_hill_T2": 1.30e-2,
        "S_crit_T2": 0.89,
    },
    ("L2_VOLCANIC_OROGENIC", "HUMID"): {
        "K_r_T2": 6.75e-6,
        "K_s_T2": 1.215e-5,
        "D_hill_T2": 4.00e-3,
        "S_crit_T2": 0.89,
    },
    ("L2_VOLCANIC_OROGENIC", "SEMIARID"): {
        "K_r_T2": 6.75e-6,
        "K_s_T2": 1.215e-5,
        "D_hill_T2": 3.30e-3,
        "S_crit_T2": 0.95,
    },
    ("L3_FRESH_CRYST_APPAL", "HUMID"): {
        "K_r_T2": 1.62e-6,
        "K_s_T2": 2.916e-6,
        "D_hill_T2": 1.15e-3,
        "S_crit_T2": 0.89,
    },
    ("L4_PASSIVE_SHALE_CLAST", "HUMID"): {
        "K_r_T2": 4.00e-6,
        "K_s_T2": 7.200e-6,
        "D_hill_T2": 2.50e-3,
        "S_crit_T2": 0.78,
    },
    ("L5_SAPROLITE_PIEDMONT", "HUMID"): {
        "K_r_T2": 4.50e-6,
        "K_s_T2": 8.100e-6,
        "D_hill_T2": 3.50e-3,
        "S_crit_T2": 0.65,
    },
}


def compute_regime_p_parameters(
    lith_class: str,
    climate_class: str,
    u_lit_mm_yr: float,
    est_relief_basin_m: Optional[float] = None,
    est_relief_sub_m: Optional[float] = None,
) -> Dict[str, Any]:
    """Compute exact closed-form Track 1 & Track 2 REGIME-P parameters (CP117-A R2 §3.3A/B)."""
    key = (lith_class, climate_class)
    if key not in LITH_CLIMATE_PRIOR_TABLE:
        raise KeyError(f"Unknown (LithClass, ClimateClass) prior key: {key!r}")
    row = LITH_CLIMATE_PRIOR_TABLE[key]
    ref = SCALING_REFERENCE_ANCHOR

    u_m_yr = float(u_lit_mm_yr) * 1.0e-3
    u_ref_m_yr = float(ref["U_ref_mm_yr"]) * 1.0e-3

    k_r2 = float(row["K_r_T2"])
    k_s2 = float(ref["K_s_over_K_r_T2"]) * k_r2
    d_2 = float(row["D_hill_T2"])
    s_crit_2 = float(row["S_crit_T2"])
    lam = k_r2 / float(ref["K_r2_ref"])

    t_2k_myr = float(ref["T_2_ref_Myr"]) / lam
    dt_2k_yr = float(ref["dt_2_ref_yr"]) / lam
    ut_2k_m = u_m_yr * (t_2k_myr * 1.0e6)

    ratio_uk = (u_m_yr / k_r2) / (u_ref_m_yr / float(ref["K_r2_ref"]))
    pred_r_sub1_m = float(ref["R_sub1_ref_m"]) * ratio_uk
    pred_k_sn_m = float(ref["k_sn_ref_m"]) * ratio_uk

    d2_dt_ratio = (d_2 * dt_2k_yr) / (float(ref["D_2_ref"]) * float(ref["dt_2_ref_yr"]))
    u_over_d2_ratio = (u_m_yr / d_2) / (u_ref_m_yr / float(ref["D_2_ref"]))

    x_roer = (u_m_yr * float(ref["roering_L_m"])) / (d_2 * s_crit_2)
    r_roer = (-1.0 + math.sqrt(1.0 + 4.0 * x_roer * x_roer)) / (2.0 * x_roer)
    s_roer_125m = s_crit_2 * r_roer

    k_r1 = float(ref["K_r1_ref"]) * lam
    k_s1 = k_r1
    d_1 = float(ref["D_1_ref"]) * (d_2 / float(ref["D_2_ref"]))
    t_1k_kyr = float(ref["T_1_ref_kyr"]) / lam
    dt_1k_yr = float(ref["dt_1_ref_yr"]) / lam
    ut_1k_m = u_m_yr * (t_1k_kyr * 1.0e3)
    d_adv_1km2_m = k_r1 * (float(ref["d_adv_A_m2"]) ** float(ref["m_exp_T1"])) * (t_1k_kyr * 1.0e3)
    k_sn_eq_t1_m = (u_m_yr / k_r1) * (1.0 + float(ref["V_settle_T1"]) * (1.0 - float(ref["F_f"])))

    out: Dict[str, Any] = {
        "reference_anchor_label": ref["label"],
        "LithClass": lith_class,
        "ClimateClass": climate_class,
        "U_lit_mm_yr": float(u_lit_mm_yr),
        "lambda_eff": float(lam),
        "T2_K_r": k_r2,
        "T2_K_s": k_s2,
        "T2_D_hill": d_2,
        "T2_S_crit": s_crit_2,
        "T2_T_Myr": t_2k_myr,
        "T2_dt_yr": dt_2k_yr,
        "T2_n_steps": int(ref["n_steps_T2"]),
        "T2_UT_m": ut_2k_m,
        "T2_pred_R_sub1_m": pred_r_sub1_m,
        "T2_pred_k_sn_m": pred_k_sn_m,
        "T2_D_dt_over_ref": d2_dt_ratio,
        "T2_U_over_D_ratio": u_over_d2_ratio,
        "T2_S_roer_125m": s_roer_125m,
        "T1_K_r": k_r1,
        "T1_K_s": k_s1,
        "T1_D_hill": d_1,
        "T1_S_crit": float(ref["S_crit_T1"]),
        "T1_omega_crit": float(ref["omega_crit_T1"]),
        "T1_T_kyr": t_1k_kyr,
        "T1_dt_yr": dt_1k_yr,
        "T1_n_steps": int(ref["n_steps_T1"]),
        "T1_UT_m": ut_1k_m,
        "T1_d_adv_1km2_m": d_adv_1km2_m,
        "T1_k_sn_eq_m": k_sn_eq_t1_m,
    }
    if est_relief_basin_m is not None and est_relief_basin_m > 0.0:
        out["T2_UT_over_R_basin"] = ut_2k_m / float(est_relief_basin_m)
    if est_relief_sub_m is not None and est_relief_sub_m > 0.0:
        out["T2_UT_over_R_sub"] = ut_2k_m / float(est_relief_sub_m)
    return out


# ==============================================================================
# 6. FROZEN 9-SITE SPECIFICATION (S1–S9 PRIMARIES + S2-B..S9-B BACKUPS)
# ==============================================================================

SITE_ROSTER: Tuple[Dict[str, Any], ...] = (
    {
        "site_id": "S1",
        "slug": "elder_creek_ca",
        "split": "DEV_3_EXPOSED",
        "split_group": "DEV-3",
        "primary": {
            "candidate_id": "S1",
            "name": "Elder Creek near Branscomb, CA",
            "state": "CA",
            "federal_footprint": "Active HBN, Angelo Coast Range Reserve",
            "outlet_mode": "ARCHIVED_FROZEN",
            "usgs_site_no": "11475560",
            "verification_status": "ARCHIVE_FROZEN_VERIFIED",
            "utm_zone": 10,
            "est_area_km2": 16.8349,
            "frozen_area_km2": 16.895625,
            "est_relief_basin_m": 864.0,
            "est_relief_sub_m": 520.0,
            "province": "Pacific Border — CA Coast Ranges",
            "LithClass": "L1_ACTIVE_CLASTIC",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.3000,
            "literature_ref": "Fuller 2009 10Be; Rempe & Dietrich 2014/2018",
            "outlet_anchor_nad83": {
                "lat": 39.72956555,
                "lon": -123.643883,
                "utm_e_m": 444821.922,
                "utm_n_m": 4397940.515,
                "alt_navd88_m": 430.268,
            },
            "rule_sub_d0": None,
        },
        "backup": None,
    },
    {
        "site_id": "S2",
        "slug": "nf_bull_run_or",
        "split": "HOLDOUT_6_BLIND",
        "split_group": "HOLDOUT-6",
        "primary": {
            "candidate_id": "S2",
            "name": "North Fork Bull Run River near Multnomah Falls, OR",
            "state": "OR",
            "federal_footprint": "Mt. Hood NF Closed Watershed (upstream of Bull Run Res. #1)",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "14138900",
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 10,
            "est_area_km2": 21.7,
            "est_relief_basin_m": 800.0,
            "est_relief_sub_m": 480.0,
            "province": "Cascade–Sierra — Western Cascades",
            "LithClass": "L2_VOLCANIC_OROGENIC",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.1300,
            "literature_ref": "Regional W. Cascades 10Be/incision; active USGS gage",
            "exclude_waterbody_names": ["Bull Run Reservoir Number 1", "Bull Run Reservoir"],
            "ks3_note": "Verify outlet strictly upstream of Bull Run Reservoir #1",
            "rule_sub_d0": None,
        },
        "backup": {
            "candidate_id": "S2-B",
            "slug": "fir_creek_or",
            "name": "Fir Creek near Brightwood, OR",
            "state": "OR",
            "federal_footprint": "Mt. Hood NF Bull Run old-growth",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "14138870",
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 10,
            "est_area_km2": 14.1,
            "est_relief_basin_m": 680.0,
            "est_relief_sub_m": 420.0,
            "province": "Cascade–Sierra — Western Cascades",
            "LithClass": "L2_VOLCANIC_OROGENIC",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.1300,
            "literature_ref": "Regional W. Cascades 10Be/incision; lower-elev unglaciated Bull Run",
            "exclude_waterbody_names": ["Bull Run Reservoir Number 1", "Bull Run Reservoir"],
            "rule_sub_d0": None,
        },
    },
    {
        "site_id": "S3",
        "slug": "noland_creek_nc",
        "split": "HOLDOUT_6_BLIND",
        "split_group": "HOLDOUT-6",
        "primary": {
            "candidate_id": "S3",
            "name": "Noland Creek near Bryson City, NC",
            "state": "NC",
            "federal_footprint": "Great Smoky Mountains NP",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "03513500",
            "verification_status": "REPO_VERIFIED_OFFLINE",
            "utm_zone": 17,
            "est_area_km2": 35.74,
            "est_relief_basin_m": 1100.0,
            "est_relief_sub_m": 620.0,
            "province": "Blue Ridge Province — Southern Blue Ridge",
            "LithClass": "L3_FRESH_CRYST_APPAL",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.0270,
            "literature_ref": "Matmon et al. 2003 direct GSMNP 10Be (27 +/- 5 m/Myr)",
            "rule_sub_d0": None,
        },
        "backup": {
            "candidate_id": "S3-B",
            "slug": "staunton_river_va",
            "name": "Staunton River near Maddox, VA",
            "state": "VA",
            "federal_footprint": "Shenandoah NP Blue Ridge crystalline",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "01662800",
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 17,
            "est_area_km2": 10.7,
            "est_relief_basin_m": 780.0,
            "est_relief_sub_m": 480.0,
            "province": "Blue Ridge Province — Northern Blue Ridge",
            "LithClass": "L3_FRESH_CRYST_APPAL",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.0270,
            "literature_ref": "Regional Blue Ridge crystalline 10Be",
            "rule_sub_d0": None,
        },
    },
    {
        "site_id": "S4",
        "slug": "upper_twin_creek_oh",
        "split": "DEV_3_NEW",
        "split_group": "DEV-3",
        "primary": {
            "candidate_id": "S4",
            "name": "Upper Twin Creek at McGaw, OH",
            "state": "OH",
            "federal_footprint": "Active HBN, Shawnee State Forest",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "03237280",
            "verification_status": "REPO_VERIFIED_OFFLINE",
            "utm_zone": 17,
            "est_area_km2": 31.60,
            "est_relief_basin_m": 198.0,
            "est_relief_sub_m": 155.0,
            "province": "Appalachian Plateaus — Unglaciated Kanawha Plateau",
            "LithClass": "L4_PASSIVE_SHALE_CLAST",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.0250,
            "literature_ref": "Portenga & Bierman 2011 unglaciated plateau 10Be; active HBN",
            "rule_sub_d0": None,
        },
        "backup": {
            "candidate_id": "S4-B",
            "slug": "elklick_run_wv",
            "name": "Elklick Run, Fernow Experimental Forest, WV",
            "state": "WV",
            "federal_footprint": "Monongahela NF / Fernow Experimental Forest",
            "outlet_mode": "RULE_SUB_D0",
            "usgs_site_no": None,
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 17,
            "est_area_km2": 14.2,
            "est_relief_basin_m": 450.0,
            "est_relief_sub_m": 320.0,
            "province": "Appalachian Plateaus — Allegheny Mountain Section",
            "LithClass": "L4_PASSIVE_SHALE_CLAST",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.0250,
            "literature_ref": "Regional unglaciated Devonian clastic plateau 10Be; USFS Fernow EF",
            "rule_sub_d0": {
                "parent_mainstem_gnis_name": "Elklick Run",
                "parent_usgs_hbn_site_no": None,
                "target_da_min_km2": 8.0,
                "target_da_max_km2": 25.0,
                "min_stream_order": 3,
                "federal_unit_scope": "Fernow Experimental Forest / Monongahela NF, Tucker County, WV",
                "state_abbr": "WV",
                "counties": ["Tucker"],
                "search_bbox_nad83": [-79.72, 39.02, -79.60, 39.10],
                "huc8_scope": ["05020004"],
                "exclude_downstream_waterbody": None,
            },
        },
    },
    {
        "site_id": "S5",
        "slug": "bixler_run_pa",
        "split": "HOLDOUT_6_BLIND",
        "split_group": "HOLDOUT-6",
        "primary": {
            "candidate_id": "S5",
            "name": "Bixler Run near Loysville, PA",
            "state": "PA",
            "federal_footprint": "Middle Valley & Ridge USGS gage (strict KS-4 NLCD 81+82 <= 35%)",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "01567500",
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 18,
            "est_area_km2": 38.9,
            "est_relief_basin_m": 300.0,
            "est_relief_sub_m": 210.0,
            "province": "Valley and Ridge Province — Folded Appalachians",
            "LithClass": "L4_PASSIVE_SHALE_CLAST",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.0225,
            "literature_ref": "Miller et al. 2013 / Portenga et al. 2013 Valley & Ridge 10Be",
            "ks4_note": "High-priority KS-4 check: NLCD 81 (Pasture/Hay) + NLCD 82 (Crops) <= 35.0%",
            "rule_sub_d0": None,
        },
        "backup": {
            "candidate_id": "S5-B",
            "slug": "paine_run_va",
            "name": "Paine Run near Harriston, VA",
            "state": "VA",
            "federal_footprint": "Shenandoah NP (100% forested Cambrian Chilhowee clastics)",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "01627400",
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 17,
            "est_area_km2": 12.64,
            "est_relief_basin_m": 520.0,
            "est_relief_sub_m": 340.0,
            "province": "Valley and Ridge / Blue Ridge Folded Clastics",
            "LithClass": "L4_PASSIVE_SHALE_CLAST",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.0225,
            "literature_ref": "Regional Appalachian folded clastic 10Be; USGS SWAS gage",
            "rule_sub_d0": None,
        },
    },
    {
        "site_id": "S6",
        "slug": "south_alum_creek_ar",
        "split": "HOLDOUT_6_BLIND",
        "split_group": "HOLDOUT-6",
        "primary": {
            "candidate_id": "S6",
            "slug": "south_alum_creek_ar",
            "name": "South Alum Creek near Jessieville, AR",
            "state": "AR",
            "federal_footprint": "Ouachita National Forest (non-karst siliciclastic, HUC 08040203, upstream of Lake Winona)",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "07362579",
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 15,
            "est_area_km2": 13.75,
            "est_relief_basin_m": 240.0,
            "est_relief_sub_m": 180.0,
            "province": "Interior Highlands — Ouachita Province",
            "LithClass": "L4_PASSIVE_SHALE_CLAST",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.0225,
            "literature_ref": "Regional Interior Highlands clastic denudation; USFS Ouachita Exp. Watershed",
            "exclude_waterbody_names": ["Lake Winona"],
            "ks3_note": "Verify USGS 07362579 basin strictly upstream of Lake Winona impoundment",
            "rule_sub_d0": None,
        },
        "backup": {
            "candidate_id": "S6-B",
            "slug": "jack_creek_ar",
            "name": "Jack Creek near Winfrey, AR",
            "state": "AR",
            "federal_footprint": "Ozark National Forest, Boston Mountains (non-karst Pennsylvanian Atoka sandstone/shale, HUC 11110201)",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "07250974",
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 15,
            "est_area_km2": 17.87,
            "est_relief_basin_m": 320.0,
            "est_relief_sub_m": 220.0,
            "province": "Interior Highlands — Boston Mountains (Ozark NF)",
            "LithClass": "L4_PASSIVE_SHALE_CLAST",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.0225,
            "literature_ref": "Regional Interior Highlands non-karst Atoka sandstone/shale denudation",
            "rule_sub_d0": None,
        },
    },
    {
        "site_id": "S7",
        "slug": "upper_mogollon_creek_nm",
        "split": "HOLDOUT_6_BLIND",
        "split_group": "HOLDOUT-6",
        "primary": {
            "candidate_id": "S7",
            "name": "Upper Mogollon Creek Sub-Basin, Gila Wilderness, NM",
            "state": "NM",
            "federal_footprint": "Gila Wilderness / Gila NF (inside HBN 09430600)",
            "outlet_mode": "RULE_SUB_D0",
            "usgs_site_no": None,
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 12,
            "est_area_km2": 30.0,
            "est_relief_basin_m": 750.0,
            "est_relief_sub_m": 460.0,
            "province": "Mogollon–Datil Volcanic Field / Mexican Highland Transition Zone",
            "LithClass": "L2_VOLCANIC_OROGENIC",
            "ClimateClass": "SEMIARID",
            "U_lit_mm_yr": 0.0800,
            "literature_ref": "SW Mogollon–Datil volcanic canyon incision; parent HBN 09430600",
            "rule_sub_d0": {
                "parent_mainstem_gnis_name": "Mogollon Creek",
                "parent_usgs_hbn_site_no": "09430600",
                "target_da_min_km2": 18.0,
                "target_da_max_km2": 40.0,
                "min_stream_order": 3,
                "federal_unit_scope": "Gila Wilderness / Gila National Forest, Catron & Grant Counties, NM (HUC8 15040001)",
                "state_abbr": "NM",
                "counties": ["Catron", "Grant"],
                "search_bbox_nad83": [-108.76, 33.16, -108.50, 33.42],
                "huc8_scope": ["15040001"],
                "exclude_downstream_waterbody": None,
            },
        },
        "backup": {
            "candidate_id": "S7-B",
            "slug": "red_butte_creek_ut",
            "name": "Red Butte Creek at Fort Douglas, UT",
            "state": "UT",
            "federal_footprint": "USFS Research Natural Area, Wasatch–Cache NF",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "10172200",
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 12,
            "est_area_km2": 18.8,
            "est_relief_basin_m": 920.0,
            "est_relief_sub_m": 540.0,
            "province": "Middle Rocky Mountains / Wasatch Semi-Arid Transition",
            "LithClass": "L2_VOLCANIC_OROGENIC",
            "ClimateClass": "SEMIARID",
            "U_lit_mm_yr": 0.0800,
            "literature_ref": "Active USGS gage 10172200; USFS Red Butte Canyon RNA",
            "rule_sub_d0": None,
        },
    },
    {
        "site_id": "S8",
        "slug": "steptoe_creek_nv",
        "split": "DEV_3_NEW",
        "split_group": "DEV-3",
        "primary": {
            "candidate_id": "S8",
            "name": "Steptoe Creek near Ely, NV",
            "state": "NV",
            "federal_footprint": "Active HBN, Humboldt–Toiyabe NF, Schell Creek Range",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "10244950",
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 11,
            "est_area_km2": 28.8,
            "est_relief_basin_m": 950.0,
            "est_relief_sub_m": 560.0,
            "province": "Basin and Range — Great Basin Fault Block",
            "LithClass": "L2_VOLCANIC_OROGENIC",
            "ClimateClass": "SEMIARID",
            "U_lit_mm_yr": 0.1000,
            "literature_ref": "Great Basin range-front fault slip & 10Be denudation; active HBN",
            "ks5a_note": "High-priority KS-5a glaciation (2270–3300+ m) & KS-3 diversion screen",
            "rule_sub_d0": None,
        },
        "backup": {
            "candidate_id": "S8-B",
            "slug": "arroyo_seco_ca",
            "name": "Arroyo Seco near Pasadena, CA",
            "state": "CA",
            "federal_footprint": "Angeles National Forest (Transverse Ranges province-shift & KS-3 debris-dam check)",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "11098000",
            "verification_status": "REPO_VERIFIED_OFFLINE",
            "utm_zone": 11,
            "est_area_km2": 41.44,
            "est_relief_basin_m": 1250.0,
            "est_relief_sub_m": 680.0,
            "province": "Pacific Border — California Transverse Ranges (province shift disclosed per A2)",
            "LithClass": "L2_VOLCANIC_OROGENIC",
            "ClimateClass": "SEMIARID",
            "U_lit_mm_yr": 0.1000,
            "literature_ref": "DiBiase et al. 2010 San Gabriel Mountains 10Be",
            "ks3_note": "Verify 0 debris/check-dams upstream of gage 11098000",
            "rule_sub_d0": None,
        },
    },
    {
        "site_id": "S9",
        "slug": "holiday_creek_va",
        "split": "HOLDOUT_6_BLIND",
        "split_group": "HOLDOUT-6",
        "primary": {
            "candidate_id": "S9",
            "name": "Holiday Creek near Andersonville, VA",
            "state": "VA",
            "federal_footprint": "Active HBN, Appomattox–Buckingham State Forest",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "02038850",
            "verification_status": "REPO_VERIFIED_OFFLINE",
            "utm_zone": 17,
            "est_area_km2": 22.10,
            "est_relief_basin_m": 136.0,
            "est_relief_sub_m": 95.0,
            "province": "Piedmont Province — Piedmont Upland",
            "LithClass": "L5_SAPROLITE_PIEDMONT",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.0150,
            "literature_ref": "Pavich 1985 / Reusser et al. 2015 Piedmont 10Be & saprolite equilibrium",
            "low_relief_note": "Low relief (136 m): report RMSE_B0, rel_RMSE_pct, and sigma_IC/L_v explicitly",
            "rule_sub_d0": None,
        },
        "backup": {
            "candidate_id": "S9-B",
            "slug": "morgan_creek_nc",
            "name": "Morgan Creek near White Cross, NC",
            "state": "NC",
            "federal_footprint": "Rural Piedmont Slate Belt active USGS gage",
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": "02097464",
            "verification_status": "PROPOSED_PENDING_GATE_9S_T0_NWIS_VERIFY",
            "utm_zone": 17,
            "est_area_km2": 21.6,
            "est_relief_basin_m": 120.0,
            "est_relief_sub_m": 85.0,
            "province": "Piedmont Province — Carolina Slate Belt",
            "LithClass": "L5_SAPROLITE_PIEDMONT",
            "ClimateClass": "HUMID",
            "U_lit_mm_yr": 0.0150,
            "literature_ref": "Regional Piedmont saprolite 10Be; active USGS gage",
            "rule_sub_d0": None,
        },
    },
)


R2_TABLE_33B_EXPECTED: Dict[str, Dict[str, float]] = {
    "S1": {
        "U_lit": 0.3000, "lam": 1.000, "T2_Myr": 4.00, "dt2_yr": 500.0,
        "UT2_m": 1200.0, "UT2_xRbas": 1.39, "UT2_xRsub": 2.31,
        "pred_R_sub1": 456.8, "pred_k_sn": 83.5, "D2_dt_ref": 1.00,
        "UD_ref": 1.00, "S_roer": 0.763, "T1_kyr": 150.0, "UT1_m": 45.0, "ksn1": 54.0,
    },
    "S2": {
        "U_lit": 0.1300, "lam": 0.300, "T2_Myr": 13.33, "dt2_yr": 1666.7,
        "UT2_m": 1733.0, "UT2_xRbas": 2.17, "UT2_xRsub": 3.61,
        "pred_R_sub1": 659.8, "pred_k_sn": 120.6, "D2_dt_ref": 1.03,
        "UD_ref": 1.41, "S_roer": 0.798, "T1_kyr": 500.0, "UT1_m": 65.0, "ksn1": 78.0,
    },
    "S3": {
        "U_lit": 0.0270, "lam": 0.072, "T2_Myr": 55.56, "dt2_yr": 6944.4,
        "UT2_m": 1500.0, "UT2_xRbas": 1.36, "UT2_xRsub": 2.42,
        "pred_R_sub1": 571.0, "pred_k_sn": 104.4, "D2_dt_ref": 1.23,
        "UD_ref": 1.02, "S_roer": 0.765, "T1_kyr": 2083.3, "UT1_m": 56.25, "ksn1": 67.5,
    },
    "S4": {
        "U_lit": 0.0250, "lam": 0.178, "T2_Myr": 22.50, "dt2_yr": 2812.5,
        "UT2_m": 563.0, "UT2_xRbas": 2.84, "UT2_xRsub": 3.63,
        "pred_R_sub1": 214.1, "pred_k_sn": 39.1, "D2_dt_ref": 1.08,
        "UD_ref": 0.43, "S_roer": 0.574, "T1_kyr": 843.8, "UT1_m": 21.1, "ksn1": 25.3,
    },
    "S5": {
        "U_lit": 0.0225, "lam": 0.178, "T2_Myr": 22.50, "dt2_yr": 2812.5,
        "UT2_m": 506.0, "UT2_xRbas": 1.69, "UT2_xRsub": 2.41,
        "pred_R_sub1": 192.7, "pred_k_sn": 35.2, "D2_dt_ref": 1.08,
        "UD_ref": 0.39, "S_roer": 0.555, "T1_kyr": 843.8, "UT1_m": 19.0, "ksn1": 22.8,
    },
    "S6": {
        "U_lit": 0.0225, "lam": 0.178, "T2_Myr": 22.50, "dt2_yr": 2812.5,
        "UT2_m": 506.0, "UT2_xRbas": 2.11, "UT2_xRsub": 2.81,
        "pred_R_sub1": 192.7, "pred_k_sn": 35.2, "D2_dt_ref": 1.08,
        "UD_ref": 0.39, "S_roer": 0.555, "T1_kyr": 843.8, "UT1_m": 19.0, "ksn1": 22.8,
    },
    "S7": {
        "U_lit": 0.0800, "lam": 0.300, "T2_Myr": 13.33, "dt2_yr": 1666.7,
        "UT2_m": 1067.0, "UT2_xRbas": 1.42, "UT2_xRsub": 2.32,
        "pred_R_sub1": 406.0, "pred_k_sn": 74.2, "D2_dt_ref": 0.85,
        "UD_ref": 1.05, "S_roer": 0.813, "T1_kyr": 500.0, "UT1_m": 40.0, "ksn1": 48.0,
    },
    "S8": {
        "U_lit": 0.1000, "lam": 0.300, "T2_Myr": 13.33, "dt2_yr": 1666.7,
        "UT2_m": 1333.0, "UT2_xRbas": 1.40, "UT2_xRsub": 2.38,
        "pred_R_sub1": 507.6, "pred_k_sn": 92.8, "D2_dt_ref": 0.85,
        "UD_ref": 1.31, "S_roer": 0.838, "T1_kyr": 500.0, "UT1_m": 50.0, "ksn1": 60.0,
    },
    "S9": {
        "U_lit": 0.0150, "lam": 0.200, "T2_Myr": 20.00, "dt2_yr": 2500.0,
        "UT2_m": 300.0, "UT2_xRbas": 2.21, "UT2_xRsub": 3.16,
        "pred_R_sub1": 114.2, "pred_k_sn": 20.9, "D2_dt_ref": 1.35,
        "UD_ref": 0.19, "S_roer": 0.366, "T1_kyr": 750.0, "UT1_m": 11.3, "ksn1": 13.5,
    },
}


def get_site_by_id(site_id: str) -> Dict[str, Any]:
    """Return site specification dict for S1..S9."""
    for entry in SITE_ROSTER:
        if entry["site_id"] == site_id:
            return entry
    raise KeyError(f"Unknown site_id: {site_id!r}")


def get_rule_sub_d0_candidates() -> List[Dict[str, Any]]:
    """Return all primary & backup candidates using RULE-SUB-D0 (S4-B, S6, S6-B, S7)."""
    out: List[Dict[str, Any]] = []
    for entry in SITE_ROSTER:
        for role in ("primary", "backup"):
            cand = entry.get(role)
            if cand is not None and cand.get("outlet_mode") == "RULE_SUB_D0":
                out.append(cand)
    return out


def build_prelocked_prior_bundle(candidate: Mapping[str, Any]) -> Dict[str, Any]:
    """Build deterministic pre-locked non-DEM prior record for KS-7 freezing in Gate-9S-T0."""
    return compute_regime_p_parameters(
        lith_class=str(candidate["LithClass"]),
        climate_class=str(candidate["ClimateClass"]),
        u_lit_mm_yr=float(candidate["U_lit_mm_yr"]),
        est_relief_basin_m=float(candidate["est_relief_basin_m"]),
        est_relief_sub_m=float(candidate["est_relief_sub_m"]),
    )
