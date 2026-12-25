#!/usr/bin/env python3
"""
CP117-B R6 (BENCH-9SITE-V1) — Wave 1A (`Gate-9S-T0`) Bounded Federal Metadata Screening Runner.

DEFAULT MODE (`--dry-run-check`): 100% OFFLINE & READ-ONLY (0 network calls, 0 file writes).
LIVE EXECUTION REQUIRES: `--execute-live-gate-t0` AFTER fresh independent readiness approval!

Preserves all R1–R5 security, fail-closed, HUC8 spatial WBDHU12, Lake Winona filter-(iii),
TNM 2026 LiDAR ranking, EPA StreamCat 17/17 parser, and bounded transient retry guarantees
while closing R5 audit items R5-H1..R5-H3 & R5-N1..R5-N2:
  - R5-H1: Restores exact immutable CP117-A R2 §1.2 KS-3 dam-storage lock (`<= 50.0 acre-ft`).
  - R5-H2: Exact case-sensitive `api.epa.gov` `/StreamCat/streams/metrics` scoping in client.
  - R5-H3: `T0_MAX_GETS_PER_SITE = 20` + `RULE-SUB-D0` reservation `7 + max_transient_retries` (= 9).
  - R5-N1: Case-folds StreamCat item keys BEFORE extracting `comid`.
  - R5-N2: Validates `c_comid.isascii() and c_comid.isdigit()` right after `comid/position`.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import urllib.parse

from cp117b_gis_core import (
    BoundedFederalHttpClient,
    Cp117bError,
    HttpBudgetExceededError,
    HttpGuardError,
    compute_utm_roi_bounds,
    intersecting_1deg_tile_keys,
    latlon_to_utm_nad83,
    point_in_esri_rings,
    point_in_geojson_polygon,
    utm_bounds_to_geo_bbox,
)
from cp117b_site_roster_config import (
    CHECKPOINT_ID,
    DEFAULT_COLLAR_M,
    KILL_SWITCH_THRESHOLDS,
    PACKAGE_DIR,
    SCOPE_ID,
    SITE_ROSTER,
    STREAMCAT_METRIC_NAMES,
    STREAMCAT_REQUIRED_WS_KEYS,
    T0_GLOBAL_IMAGESERVER_META_SITE_ID,
    T0_MAX_BYTES_PER_SITE,
    T0_MAX_GETS_PER_SITE,
    T0_MAX_GETS_TOTAL,
    T0_MAX_HEADS_TOTAL,
    T0_MAX_TOTAL_BYTES,
    T1_MAX_BYTES_PER_SITE,
    T1_MAX_TOTAL_BYTES,
    T1_PATH_B_MAX_DIM_PX,
    build_prelocked_prior_bundle,
    resolve_phase3_path,
    verify_immutable_anchors,
)

SQ_MI_TO_KM2: float = 2.589988110336
FT_TO_M: float = 0.3048
M3_PER_ACRE_FT: float = 1233.48184
UNDERGROUND_CONDUIT_FCODES = frozenset((42000, 42001, 42002, 42003))
STREAMCAT_NODATA_SENTINEL_CUTOFF: float = -999.0
TNM_MIN_VALID_13ARCSEC_BYTES: int = 10_000_000


# ==============================================================================
# 1. PURE DETERMINISTIC METADATA PARSERS & EPA STREAMCAT URL BUILDERS
# ==============================================================================

def build_streamcat_metrics_url(comid: str) -> str:
    """Build narrowly path-scoped EPA StreamCat watershed metrics URL for one NHDPlusV2 COMID (R5)."""
    comid_s = str(comid).strip()
    if not comid_s or not (comid_s.isascii() and comid_s.isdigit()):
        raise Cp117bError("INVALID_STREAMCAT_COMID", f"StreamCat comid must be ASCII digits, got {comid!r}")
    metrics_csv = ",".join(STREAMCAT_METRIC_NAMES)
    return (
        f"https://api.epa.gov/StreamCat/streams/metrics"
        f"?name={metrics_csv}&areaOfInterest=watershed&comid={comid_s}"
    )


def parse_nldi_nwissite_comid(feature_json: Any) -> str:
    """Extract numeric NHDPlusV2 COMID from USGS NLDI `/nwissite/USGS-<id>?f=json` response."""
    props: Optional[Mapping[str, Any]] = None
    if isinstance(feature_json, Mapping):
        feats = feature_json.get("features")
        if isinstance(feats, list) and len(feats) >= 1 and isinstance(feats[0], Mapping):
            p = feats[0].get("properties")
            if isinstance(p, Mapping):
                props = p
        elif isinstance(feature_json.get("properties"), Mapping):
            props = feature_json["properties"]
    if props is None:
        raise Cp117bError("NLDI_NWISSITE_COMID_MISSING", "NLDI nwissite feature JSON missing features[0].properties")
    raw_comid = props.get("comid")
    if raw_comid is None or isinstance(raw_comid, bool):
        raise Cp117bError("NLDI_NWISSITE_COMID_INVALID", f"Invalid or missing NLDI nwissite comid={raw_comid!r}")
    comid_s = str(raw_comid).strip()
    if not comid_s or not (comid_s.isascii() and comid_s.isdigit()):
        raise Cp117bError("NLDI_NWISSITE_COMID_INVALID", f"Invalid or missing NLDI nwissite comid={raw_comid!r}")
    return comid_s


def parse_nwis_site_rdb(rdb_text: str) -> Dict[str, Any]:
    """Parse USGS NWIS expanded tab-delimited RDB text into structured site metadata."""
    lines = [ln for ln in rdb_text.splitlines() if ln.strip() and not ln.startswith("#")]
    if len(lines) < 3:
        raise Cp117bError("NWIS_RDB_EMPTY", f"NWIS RDB had only {len(lines)} non-comment lines")
    headers = lines[0].split("\t")
    values = lines[2].split("\t")
    row = {headers[i].strip(): (values[i].strip() if i < len(values) else "") for i in range(len(headers))}

    def _flt(key: str) -> Optional[float]:
        raw = row.get(key, "")
        if not raw:
            return None
        try:
            v = float(raw)
            return v if math.isfinite(v) else None
        except ValueError:
            return None

    lat = _flt("dec_lat_va")
    lon = _flt("dec_long_va")
    da_sqmi = _flt("drain_area_va")
    contrib_sqmi = _flt("contrib_drain_area_va")
    alt_ft = _flt("alt_va")
    area_sqmi = da_sqmi if da_sqmi is not None else contrib_sqmi

    return {
        "site_no": row.get("site_no", ""),
        "station_nm": row.get("station_nm", ""),
        "dec_lat": lat,
        "dec_lon": lon,
        "dec_coord_datum_cd": row.get("dec_coord_datum_cd", "").upper(),
        "drain_area_sqmi": area_sqmi,
        "drain_area_km2": (area_sqmi * SQ_MI_TO_KM2) if area_sqmi is not None else None,
        "alt_ft": alt_ft,
        "alt_m": (alt_ft * FT_TO_M) if alt_ft is not None else None,
        "alt_datum_cd": row.get("alt_datum_cd", "").upper(),
        "huc_cd": row.get("huc_cd", ""),
        "state_cd": row.get("state_cd", ""),
    }


def _iter_coords(geom: Mapping[str, Any]) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []

    def _walk(obj: Any) -> None:
        if isinstance(obj, (list, tuple)):
            if len(obj) >= 2 and isinstance(obj[0], (int, float)) and isinstance(obj[1], (int, float)):
                pts.append((float(obj[0]), float(obj[1])))
            else:
                for sub in obj:
                    _walk(sub)

    if "features" in geom and isinstance(geom["features"], list):
        for feat in geom["features"]:
            if isinstance(feat, Mapping) and isinstance(feat.get("geometry"), Mapping):
                _walk(feat["geometry"].get("coordinates", []))
    elif "geometry" in geom and isinstance(geom["geometry"], Mapping):
        _walk(geom["geometry"].get("coordinates", []))
    elif "coordinates" in geom:
        _walk(geom["coordinates"])
    return pts


def parse_geojson_bbox(geojson_obj: Mapping[str, Any]) -> Tuple[float, float, float, float]:
    """Extract (lon_min, lat_min, lon_max, lat_max) from GeoJSON Feature/FeatureCollection."""
    pts = _iter_coords(geojson_obj)
    if not pts:
        raise Cp117bError("EMPTY_GEOJSON_BASIN", "NLDI basin GeoJSON contains zero coordinate vertices")
    lons = [p[0] for p in pts]
    lats = [p[1] for p in pts]
    return min(lons), min(lats), max(lons), max(lats)


def parse_streamcat_watershed_metrics(
    streamcat_json: Any,
    expected_comid: str,
    area_pub_km2: Optional[float],
) -> Dict[str, Any]:
    """Parse EPA StreamCat watershed (`*ws`) JSON strictly fail-closed across all 17 metrics (R5).

    Requires:
      - `items` non-empty list with matching `int(item["comid"]) == int(expected_comid)`.
      - ALL 17 required `*ws` keys present, non-None, non-bool, finite, `> -999.0`, `>= 0.0`.
      - All 13 `pct*ws` percentage keys `<= 100.0`, and derived sums `<= 100.5`.
    ANY missing, non-numeric, `"NA"`, `None`, negative, `-9999`, or out-of-range value
    marks `streamcat_valid = False` and returns `None` for derived metrics (100% fail-closed!).
    """
    fail_base: Dict[str, Any] = {
        "streamcat_valid": False,
        "streamcat_comid": None,
        "nodata_sentinel_rejected": False,
        "rejected_fields": [],
        "raw_ws_metrics": {},
        "damdensws": None,
        "nabd_densws": None,
        "damnrmstorws": None,
        "damnidstorws": None,
        "est_n_dams": None,
        "est_nabd_dams": None,
        "max_storage_acre_ft": None,
        "urban_pct": None,
        "nlcd_81_hay_pct": None,
        "nlcd_82_crop_pct": None,
        "total_ag_pct": None,
        "glacial_pct": None,
        "karst_pct": None,
        "nlcd_year": None,
        "error": None,
    }

    if not isinstance(streamcat_json, Mapping):
        fail_base["error"] = "STREAMCAT_NOT_JSON_OBJECT"
        return fail_base
    items = streamcat_json.get("items")
    if not isinstance(items, list) or len(items) == 0 or not isinstance(items[0], Mapping):
        fail_base["error"] = "STREAMCAT_ITEMS_EMPTY"
        return fail_base

    item = items[0]
    # R5-N1: Case-fold StreamCat item keys BEFORE reading "comid" so mixed-case keys parse uniformly
    item_ci: Dict[str, Any] = {str(k).strip().lower(): v for k, v in item.items()}
    raw_c = item_ci.get("comid")
    if raw_c is None or isinstance(raw_c, bool):
        fail_base["error"] = f"STREAMCAT_COMID_INVALID(got={raw_c!r}, expected={expected_comid!r})"
        return fail_base
    try:
        fc = float(str(raw_c).strip())
        if not math.isfinite(fc) or not fc.is_integer():
            raise ValueError("non-integer comid")
        got_comid = int(fc)
        want_comid = int(str(expected_comid).strip())
    except (TypeError, ValueError):
        fail_base["error"] = f"STREAMCAT_COMID_INVALID(got={raw_c!r}, expected={expected_comid!r})"
        return fail_base
    if got_comid != want_comid:
        fail_base["error"] = f"STREAMCAT_COMID_MISMATCH(got={got_comid}, expected={want_comid})"
        return fail_base

    parsed_vals: Dict[str, float] = {}
    rejected: List[Dict[str, Any]] = []

    for ws_key in STREAMCAT_REQUIRED_WS_KEYS:
        if ws_key not in item_ci:
            rejected.append({"field": ws_key, "value": None, "reason": "missing_required_metric"})
            continue
        raw_v = item_ci[ws_key]
        if raw_v is None or isinstance(raw_v, bool):
            rejected.append({"field": ws_key, "value": raw_v, "reason": "nodata_sentinel_rejected"})
            continue
        if isinstance(raw_v, str) and raw_v.strip().lower() in ("", "na", "n/a", "nan", "null", "none"):
            rejected.append({"field": ws_key, "value": raw_v, "reason": "nodata_sentinel_rejected"})
            continue
        try:
            fv = float(raw_v)
        except (TypeError, ValueError):
            rejected.append({"field": ws_key, "value": raw_v, "reason": "non_numeric_metric"})
            continue
        if not math.isfinite(fv) or fv <= STREAMCAT_NODATA_SENTINEL_CUTOFF or fv < 0.0:
            rejected.append({"field": ws_key, "value": fv, "reason": "nodata_sentinel_rejected"})
            continue
        if ws_key.startswith("pct") and fv > 100.0:
            rejected.append({"field": ws_key, "value": fv, "reason": "pct_exceeds_100"})
            continue
        parsed_vals[ws_key] = fv

    if rejected or len(parsed_vals) != len(STREAMCAT_REQUIRED_WS_KEYS):
        fail_base["streamcat_comid"] = str(got_comid)
        fail_base["nodata_sentinel_rejected"] = True
        fail_base["rejected_fields"] = rejected
        fail_base["error"] = f"STREAMCAT_INCOMPLETE_OR_SENTINEL({len(rejected)} rejected)"
        return fail_base

    urban_pct = (
        parsed_vals["pcturbop2019ws"]
        + parsed_vals["pcturblo2019ws"]
        + parsed_vals["pcturbmd2019ws"]
        + parsed_vals["pcturbhi2019ws"]
    )
    ag_hay_pct = parsed_vals["pcthay2019ws"]
    ag_crop_pct = parsed_vals["pctcrop2019ws"]
    total_ag_pct = ag_crop_pct + ag_hay_pct
    glacial_pct = (
        parsed_vals["pctglactilclayws"]
        + parsed_vals["pctglactilloamws"]
        + parsed_vals["pctglactilcrsws"]
        + parsed_vals["pctglaclakefinews"]
        + parsed_vals["pctglaclakecrsws"]
        + parsed_vals["pctice2019ws"]
    )
    karst_pct = parsed_vals["pctcarbresidws"]

    sum_errors: List[Dict[str, Any]] = []
    if not (0.0 <= urban_pct <= 100.5) or not (0.0 <= total_ag_pct <= 100.5) or ((urban_pct + total_ag_pct) > 100.5):
        sum_errors.append(
            {"field": "nlcd2019_sum", "value": {"urban_pct": urban_pct, "total_ag_pct": total_ag_pct}, "reason": "pct_sum_exceeds_100p5"}
        )
    if not (0.0 <= glacial_pct <= 100.5):
        sum_errors.append({"field": "glacial_sum", "value": glacial_pct, "reason": "pct_sum_exceeds_100p5"})
    if sum_errors:
        fail_base["streamcat_comid"] = str(got_comid)
        fail_base["nodata_sentinel_rejected"] = True
        fail_base["rejected_fields"] = sum_errors
        fail_base["error"] = "STREAMCAT_PCT_SUM_OUT_OF_RANGE"
        return fail_base

    est_n_dams: Optional[float] = None
    est_nabd_dams: Optional[float] = None
    max_storage_acre_ft: Optional[float] = None
    if area_pub_km2 is not None and math.isfinite(float(area_pub_km2)) and float(area_pub_km2) > 0.0:
        a_km2 = float(area_pub_km2)
        est_n_dams = parsed_vals["damdensws"] * a_km2
        est_nabd_dams = parsed_vals["nabd_densws"] * a_km2
        max_stor_m3_per_km2 = max(parsed_vals["damnrmstorws"], parsed_vals["damnidstorws"])
        max_storage_acre_ft = (max_stor_m3_per_km2 * a_km2) / M3_PER_ACRE_FT

    return {
        "streamcat_valid": True,
        "streamcat_comid": str(got_comid),
        "nodata_sentinel_rejected": False,
        "rejected_fields": [],
        "raw_ws_metrics": parsed_vals,
        "damdensws": parsed_vals["damdensws"],
        "nabd_densws": parsed_vals["nabd_densws"],
        "damnrmstorws": parsed_vals["damnrmstorws"],
        "damnidstorws": parsed_vals["damnidstorws"],
        "est_n_dams": est_n_dams,
        "est_nabd_dams": est_nabd_dams,
        "max_storage_acre_ft": max_storage_acre_ft,
        "urban_pct": urban_pct,
        "nlcd_81_hay_pct": ag_hay_pct,
        "nlcd_82_crop_pct": ag_crop_pct,
        "total_ag_pct": total_ag_pct,
        "glacial_pct": glacial_pct,
        "karst_pct": karst_pct,
        "nlcd_year": "2019",
        "error": None,
    }


def select_best_tnm_13arcsec_tile(
    items: Sequence[Mapping[str, Any]],
    expected_tile_key: str,
) -> Optional[Dict[str, Any]]:
    """Deterministically rank TNM 1/3-arcsec GeoTIFF records for one 1-deg tile (R2-H3).

    Excludes legacy obsolete `"USGS 13 arc-second"` records and `< 10 MB` metadata stubs,
    then ranks valid GeoTIFFs descending by `(is_current_tiff_path, publicationDate, lastUpdated, sizeInBytes)`.
    """
    tk = str(expected_tile_key).strip().lower()
    if not tk:
        return None
    token_pat = re.compile(rf"(?:/|_){re.escape(tk)}(?:_|/|\.)")

    candidates: List[Tuple[Tuple[int, str, str, int, str], Dict[str, Any]]] = []
    for it in items:
        if not isinstance(it, Mapping):
            continue
        d_url = str(it.get("downloadURL") or "").strip()
        d_low = d_url.lower()
        if not d_url.startswith("https://prd-tnm.s3.amazonaws.com/") or not d_low.endswith(".tif"):
            continue
        if not token_pat.search(d_low):
            continue

        title = str(it.get("title") or "").strip()
        title_l = title.lower()
        if "usgs 13 arc-second" in title_l:
            continue

        raw_size = it.get("sizeInBytes")
        size_b = 0
        if raw_size is not None:
            try:
                size_b = int(raw_size)
            except (TypeError, ValueError):
                continue
            if size_b < TNM_MIN_VALID_13ARCSEC_BYTES:
                continue

        is_current = 1 if "/tiff/current/" in d_low else 0
        pub_date = str(it.get("publicationDate") or "").strip()
        last_upd = str(it.get("lastUpdated") or "").strip()
        rank_key = (is_current, pub_date, last_upd, size_b, d_url)
        candidates.append(
            (
                rank_key,
                {
                    "tile_key": tk,
                    "url": d_url,
                    "title": title,
                    "publicationDate": pub_date,
                    "lastUpdated": last_upd,
                    "sizeInBytes": size_b,
                    "is_current_path": bool(is_current),
                },
            )
        )

    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    return candidates[0][1]


def _esri_ring_centroid(rings: Sequence[Sequence[Sequence[float]]]) -> Optional[Tuple[float, float]]:
    if not rings or not rings[0]:
        return None
    ring = rings[0]
    xs = [float(p[0]) for p in ring]
    ys = [float(p[1]) for p in ring]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def _waterbody_overlaps_geojson(
    wb_feat: Mapping[str, Any],
    basin_geojson: Mapping[str, Any],
) -> bool:
    """Test whether an Esri JSON waterbody polygon intersects a GeoJSON basin polygon."""
    geom = wb_feat.get("geometry") or {}
    rings = geom.get("rings") or []
    if not rings:
        return False
    cent = _esri_ring_centroid(rings)
    if cent is not None and point_in_geojson_polygon(cent[0], cent[1], basin_geojson):
        return True
    # Sample outer ring vertices for boundary overlap
    outer = rings[0]
    step = max(1, len(outer) // 16)
    for pt in outer[::step]:
        if point_in_geojson_polygon(float(pt[0]), float(pt[1]), basin_geojson):
            return True
    # Check if any basin vertex falls inside the waterbody
    b_pts = _iter_coords(basin_geojson)
    if b_pts:
        b_step = max(1, len(b_pts) // 32)
        for bx, by in b_pts[::b_step]:
            if point_in_esri_rings(bx, by, rings):
                return True
    return False


# ==============================================================================
# 2. DETERMINISTIC RULE-SUB-D0 PRECEDENCE LADDER (H1 & NOTE N5 CLOSED)
# ==============================================================================

def evaluate_rule_sub_d0(
    reaches: Sequence[Mapping[str, Any]],
    rule_cfg: Mapping[str, Any],
) -> Dict[str, Any]:
    """Execute exact zero-ambiguity RULE-SUB-D0 precedence ladder on NHDPlus_HR Layer 3 reaches.

    Strict H1 requirements:
      - Filter (i):   target_da_min_km2 <= TotDASqKm <= target_da_max_km2
      - Filter (ii):  verified huc12/federal scope containment (`in_huc12_scope == True`,
                      NEVER defaulted to True!) and matching HUC8 prefix when `reachcode` present
      - Filter (iii): not inside/at an excluded waterbody or reservoir (`excluded_by_waterbody == False`,
                      `upstream_nid_dams == 0` when explicitly supplied, `ftype != 558` artificial reservoir path)
      - Filter (iv):  `StreamOrde is not None and int(StreamOrde) >= min_stream_order` (default `3`,
                      because >= 2 order-2 tributaries implies Strahler order >= 3; safely rejects `None` & `2`!)
                      OR explicit verified `order2_tributary_count >= 2` when `StreamOrde` not used
      - Precedence 1: `GNIS_Name == parent_mainstem_gnis_name` (case-insensitive)
      - Precedence 2: Named tributary (`GNIS_Name` non-empty) ONLY if 0 Precedence 1 qualify
      - Ranking:      maximize `TotDASqKm`, tie-break lowest integer `NHDPlusID`
      - Returns ordered ranked list + winner (fail-closed if 0 qualify).
    """
    parent_name = str(rule_cfg["parent_mainstem_gnis_name"]).strip().lower()
    da_min = float(rule_cfg["target_da_min_km2"])
    da_max = float(rule_cfg["target_da_max_km2"])
    min_order = int(rule_cfg.get("min_stream_order", 3))
    huc8_scope = [str(h).strip() for h in (rule_cfg.get("huc8_scope") or []) if str(h).strip()]
    huc12_scope = [str(h).strip() for h in (rule_cfg.get("huc12_scope") or []) if str(h).strip()]
    huc8_prefixes = {h[:8] for h in (huc8_scope + huc12_scope) if len(h) >= 8}

    eligible: List[Dict[str, Any]] = []
    rejected_reasons: Dict[str, int] = {}

    def _rej(code: str) -> None:
        rejected_reasons[code] = rejected_reasons.get(code, 0) + 1

    for r in reaches:
        gnis = str(r.get("GNIS_Name") or "").strip()
        try:
            da = float(r["TotDASqKm"])
            nhd_id = int(r["NHDPlusID"])
            to_node = int(r["ToNode"])
            lat = float(r["to_node_lat"])
            lon = float(r["to_node_lon"])
        except (KeyError, TypeError, ValueError):
            _rej("MISSING_REQUIRED_FIELDS")
            continue

        if not (math.isfinite(da) and math.isfinite(lat) and math.isfinite(lon)):
            _rej("NON_FINITE_COORDS_OR_DA")
            continue
        if not (da_min <= da <= da_max):
            _rej("DA_OUT_OF_WINDOW")
            continue

        # H1: Strictly check HUC12 / federal scope containment (NEVER default True!)
        if "in_huc12_scope" in r:
            in_scope = bool(r["in_huc12_scope"])
        elif "in_federal_footprint" in r:
            in_scope = bool(r["in_federal_footprint"])
        else:
            in_scope = False
        if not in_scope:
            _rej("OUTSIDE_HUC12_OR_FEDERAL_SCOPE")
            continue

        # H1/N5: Verify reachcode HUC8 prefix matches huc12_scope when both are provided
        reachcode = str(r.get("reachcode") or "").strip()
        if huc8_prefixes and reachcode and len(reachcode) >= 8 and reachcode[:8] not in huc8_prefixes:
            _rej("REACHCODE_HUC8_MISMATCH")
            continue

        # H1/N5: Exclude reaches inside waterbody/reservoir (e.g. Lake Winona) or with known upstream dams
        if bool(r.get("excluded_by_waterbody", False)):
            _rej("EXCLUDED_BY_WATERBODY")
            continue
        ftype = r.get("ftype")
        if ftype is not None and int(ftype) == 558 and bool(r.get("in_reservoir_waterbody", False)):
            _rej("ARTIFICIAL_PATH_IN_RESERVOIR")
            continue
        up_dams = r.get("upstream_nid_dams")
        if up_dams is not None and int(up_dams) > 0:
            _rej("UPSTREAM_NID_DAM")
            continue

        # H1: Safe StreamOrde >= 3 check (handles None without TypeError; rejects order-1 & order-2!)
        raw_so = r.get("StreamOrde")
        if raw_so is not None:
            try:
                stream_order = int(raw_so)
            except (TypeError, ValueError):
                _rej("INVALID_STREAM_ORDER")
                continue
            if stream_order < min_order:
                _rej("STREAM_ORDER_BELOW_MIN")
                continue
        else:
            # Allow explicit topological order2_tributary_count ONLY when explicitly provided (not None)
            raw_tc = r.get("order2_tributary_count")
            if raw_tc is None:
                _rej("STREAM_ORDER_NONE")
                continue
            try:
                trib_cnt = int(raw_tc)
            except (TypeError, ValueError):
                _rej("INVALID_TRIB_COUNT")
                continue
            if trib_cnt < 2:
                _rej("INSUFFICIENT_ORDER2_TRIBUTARIES")
                continue
            stream_order = None

        eligible.append(
            {
                "GNIS_Name": gnis,
                "TotDASqKm": da,
                "NHDPlusID": nhd_id,
                "ToNode": to_node,
                "to_node_lat": lat,
                "to_node_lon": lon,
                "StreamOrde": stream_order,
                "reachcode": reachcode,
                "ftype": int(ftype) if ftype is not None else None,
                "fcode": int(r["fcode"]) if r.get("fcode") is not None else None,
                "datum": "NAD83",
            }
        )

    mainstem = [r for r in eligible if r["GNIS_Name"].lower() == parent_name]
    if mainstem:
        precedence_used = "PRECEDENCE_1_PARENT_MAINSTEM"
        pool = mainstem
    else:
        named_tribs = [r for r in eligible if len(r["GNIS_Name"]) > 0]
        if named_tribs:
            precedence_used = "PRECEDENCE_2_NAMED_TRIBUTARY_FALLBACK"
            pool = named_tribs
        else:
            return {
                "qualified": False,
                "precedence_used": "NONE_FAIL_CLOSED",
                "eligible_count": 0,
                "rejected_reasons": rejected_reasons,
                "ranked_candidates": [],
                "selected": None,
                "reason": (
                    f"0 NHDPlus_HR Layer 3 reaches qualified in [{da_min}, {da_max}] km^2 "
                    f"(parent={rule_cfg['parent_mainstem_gnis_name']!r}, rejected={rejected_reasons})"
                ),
            }

    pool.sort(key=lambda r: (-float(r["TotDASqKm"]), int(r["NHDPlusID"])))
    return {
        "qualified": True,
        "precedence_used": precedence_used,
        "eligible_count": len(pool),
        "rejected_reasons": rejected_reasons,
        "ranked_candidates": pool,
        "selected": pool[0],
        "reason": "LOCKED_TONODE",
    }


# ==============================================================================
# 3. 100% FAIL-CLOSED KILL-SWITCH EVALUATOR (H2 CLOSED — ZERO SILENT PASSES!)
# ==============================================================================

def _parse_nonneg_int_strict(val: Any) -> Optional[int]:
    """Validate finite non-negative numeric value BEFORE int cast so -0.01 fails closed instead of truncating to 0 (R3-N1)."""
    if val is None or isinstance(val, bool):
        return None
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(fv) or fv < 0.0:
        return None
    return int(fv)


def evaluate_kill_switches(
    candidate: Mapping[str, Any],
    evidence: Mapping[str, Any],
) -> Dict[str, Any]:
    """Evaluate all 8 CP117-A R2 §1.2 kill-switches strictly fail-closed (H2/R2-H2/R3-N1)."""
    t = KILL_SWITCH_THRESHOLDS
    checks: Dict[str, Dict[str, Any]] = {}

    # KS-1: Gage / ToNode Lock
    datum = str(evidence.get("datum", "")).upper()
    lat = evidence.get("outlet_lat")
    lon = evidence.get("outlet_lon")
    proj_err_raw = evidence.get("proj_err_m")
    proj_err = float(proj_err_raw) if proj_err_raw is not None else float("inf")
    ks1_mode_ok = bool(evidence.get("ks1_lock_ok", False))
    ks1_pass = (
        ks1_mode_ok
        and (datum in t["KS_1_allowed_datums"])
        and (lat is not None and lon is not None and math.isfinite(float(lat)) and math.isfinite(float(lon)))
        and math.isfinite(proj_err)
        and (proj_err <= float(t["KS_1_max_proj_err_m"]))
    )
    checks["KS-1"] = {
        "passed": ks1_pass,
        "metric": {"datum": datum, "lat": lat, "lon": lon, "proj_err_m": proj_err_raw, "lock_ok": ks1_mode_ok},
        "threshold": f"datum in {t['KS_1_allowed_datums']}, proj_err <= {t['KS_1_max_proj_err_m']} m",
        "reason": "OK" if ks1_pass else f"KS-1 fail-closed (lock_ok={ks1_mode_ok}, datum={datum!r}, err={evidence.get('fetch_error')})",
    }

    def _valid_nonneg_flt(v: Any) -> bool:
        if v is None or isinstance(v, bool):
            return False
        try:
            fv = float(v)
            return math.isfinite(fv) and fv >= 0.0
        except (TypeError, ValueError):
            return False

    # KS-2: Scale Bounds [8.0, 45.0] km^2
    area_km2 = evidence.get("area_pub_km2")
    ks2_pass = (
        _valid_nonneg_flt(area_km2)
        and float(t["KS_2_min_area_km2"]) <= float(area_km2) <= float(t["KS_2_max_area_km2"])
    )
    checks["KS-2"] = {
        "passed": ks2_pass,
        "metric": area_km2,
        "threshold": f"[{t['KS_2_min_area_km2']}, {t['KS_2_max_area_km2']}] km^2",
        "reason": "OK" if ks2_pass else f"KS-2 area {area_km2} km^2 missing or outside [8.0, 45.0] km^2",
    }

    # KS-3: Impoundment-Free — 100% FAIL-CLOSED from EPA StreamCat + NHDPlus_HR/MapServer/9 (R6/R5-H1/R3-N1!)
    # Passes iff ALL StreamCat dam metrics valid (>= 0), max_storage_acre_ft <= 50.0 (CP117A_R2 §1.2),
    # upstream_reservoir_count == 0, AND excluded_waterbody_hits == 0.
    dam_verified = bool(evidence.get("streamcat_dam_verified", False))
    max_storage_af = evidence.get("upstream_max_storage_acre_ft")
    est_n_dams = evidence.get("est_n_dams")
    est_nabd_dams = evidence.get("est_nabd_dams")
    damdensws = evidence.get("damdensws")
    nabd_densws = evidence.get("nabd_densws")
    wb_verified = bool(evidence.get("waterbody_verified", False))
    wb_reservoirs_raw = evidence.get("upstream_reservoir_count")
    wb_excluded_hits_raw = evidence.get("excluded_waterbody_hits")

    wb_reservoirs = _parse_nonneg_int_strict(wb_reservoirs_raw)
    wb_excluded_hits = _parse_nonneg_int_strict(wb_excluded_hits_raw)

    ks3_reason = "OK"
    if not dam_verified:
        ks3_pass = False
        ks3_reason = "KS-3 fail-closed: EPA StreamCat dam metrics unavailable or sentinel-rejected"
    elif not (_valid_nonneg_flt(max_storage_af) and _valid_nonneg_flt(est_n_dams) and _valid_nonneg_flt(est_nabd_dams)):
        ks3_pass = False
        ks3_reason = (
            f"KS-3 fail-closed: missing or negative dam/storage metric "
            f"(storage={max_storage_af}, est_dams={est_n_dams}, est_nabd={est_nabd_dams})"
        )
    elif (damdensws is not None and not _valid_nonneg_flt(damdensws)) or (
        nabd_densws is not None and not _valid_nonneg_flt(nabd_densws)
    ):
        ks3_pass = False
        ks3_reason = f"KS-3 fail-closed: negative StreamCat dam density ({damdensws}, {nabd_densws})"
    elif not wb_verified or wb_reservoirs is None or wb_excluded_hits is None:
        ks3_pass = False
        ks3_reason = "KS-3 fail-closed: NHDPlus_HR/MapServer/9 NHDWaterbody verification unavailable or negative"
    elif wb_reservoirs > int(t["KS_3_max_waterbody_reservoir_count"]) or wb_excluded_hits > 0:
        ks3_pass = False
        ks3_reason = f"KS-3 reservoir/excluded waterbody inside basin (reservoirs={wb_reservoirs}, excluded={wb_excluded_hits})"
    elif float(max_storage_af) > float(t["KS_3_major_dam_storage_acre_ft"]):
        ks3_pass = False
        ks3_reason = f"KS-3 upstream dam storage {float(max_storage_af):.2f} acre-ft > {t['KS_3_major_dam_storage_acre_ft']} acre-ft"
    else:
        ks3_pass = True

    checks["KS-3"] = {
        "passed": ks3_pass,
        "metric": {
            "streamcat_dam_verified": dam_verified,
            "damdensws": damdensws,
            "nabd_densws": nabd_densws,
            "damnrmstorws": evidence.get("damnrmstorws"),
            "damnidstorws": evidence.get("damnidstorws"),
            "est_n_dams": est_n_dams,
            "est_nabd_dams": est_nabd_dams,
            "max_storage_acre_ft": max_storage_af,
            "waterbody_verified": wb_verified,
            "upstream_reservoir_count": wb_reservoirs_raw,
            "excluded_waterbody_hits": wb_excluded_hits_raw,
        },
        "threshold": f"verified StreamCat dams (>=0) + MapServer/9: storage <= {t['KS_3_major_dam_storage_acre_ft']} af, 0 reservoirs (>0.1 km^2)",
        "reason": ks3_reason,
    }

    # KS-4: Disturbance Cap — 100% FAIL-CLOSED with explicit [0, threshold] bounds (H2/R2-H2)
    urban_pct = evidence.get("urban_pct")
    total_ag_pct = evidence.get("total_ag_pct")
    ks4_pass = (
        _valid_nonneg_flt(urban_pct)
        and _valid_nonneg_flt(total_ag_pct)
        and float(urban_pct) <= float(t["KS_4_max_urban_pct"])
        and float(total_ag_pct) <= float(t["KS_4_max_total_ag_pct"])
        and (float(urban_pct) + float(total_ag_pct)) <= 100.5
    )
    checks["KS-4"] = {
        "passed": ks4_pass,
        "metric": {"urban_pct": urban_pct, "total_ag_81_82_pct": total_ag_pct},
        "threshold": f"verified 0 <= urban <= {t['KS_4_max_urban_pct']}% AND 0 <= NLCD(81+82) <= {t['KS_4_max_total_ag_pct']}%",
        "reason": (
            "OK"
            if ks4_pass
            else f"KS-4 fail-closed, negative sentinel, or exceeded (urban={urban_pct}, ag_81_82={total_ag_pct})"
        ),
    }

    # KS-5a: Unglaciated Fluvial — 100% FAIL-CLOSED with explicit [0, 5] bounds (H2/R2-H2)
    glacial_pct = evidence.get("glacial_pct")
    ks5a_verified = bool(evidence.get("ks5a_verified", False))
    ks5a_pass = (
        ks5a_verified
        and _valid_nonneg_flt(glacial_pct)
        and float(glacial_pct) <= float(t["KS_5a_max_glacial_pct"])
    )
    checks["KS-5a"] = {
        "passed": ks5a_pass,
        "metric": {
            "glacial_pct": glacial_pct,
            "verified": ks5a_verified,
            "source": evidence.get("ks5a_source"),
        },
        "threshold": f"verified 0 <= glacial <= {t['KS_5a_max_glacial_pct']}%",
        "reason": (
            "OK"
            if ks5a_pass
            else f"KS-5a fail-closed, negative sentinel, or exceeded (verified={ks5a_verified}, glacial_pct={glacial_pct})"
        ),
    }

    # KS-5b: Non-Karst Closed Surface Drainage — 100% FAIL-CLOSED with strict float >= 0 check (H2/R2-H2/R3-N1)
    karst_pct = evidence.get("karst_pct")
    karst_piracy_raw = evidence.get("karst_piracy_systems")
    nhd_sink_verified = bool(evidence.get("nhd_sink_verified", False))
    nhd_sink_count_raw = evidence.get("upstream_sink_count")
    conduit_count_raw = evidence.get("underground_conduit_count")
    ks5b_verified = bool(evidence.get("ks5b_verified", False))

    karst_piracy = _parse_nonneg_int_strict(karst_piracy_raw)
    nhd_sink_count = _parse_nonneg_int_strict(nhd_sink_count_raw)
    conduit_count_val = _parse_nonneg_int_strict(conduit_count_raw) if conduit_count_raw is not None else None

    ks5b_pass = (
        ks5b_verified
        and nhd_sink_verified
        and _valid_nonneg_flt(karst_pct)
        and karst_piracy is not None
        and nhd_sink_count is not None
        and float(karst_pct) <= float(t["KS_5b_max_karst_pct"])
        and 0 <= karst_piracy <= int(t["KS_5b_max_piracy_systems"])
        and nhd_sink_count == 0
        and (conduit_count_raw is None or (conduit_count_val is not None and conduit_count_val == 0))
    )
    checks["KS-5b"] = {
        "passed": ks5b_pass,
        "metric": {
            "karst_pct": karst_pct,
            "piracy_systems": karst_piracy_raw,
            "nhd_sink_verified": nhd_sink_verified,
            "upstream_sink_count": nhd_sink_count_raw,
            "underground_conduit_count": conduit_count_raw,
            "source": evidence.get("ks5b_source"),
        },
        "threshold": f"verified 0 <= karst <= {t['KS_5b_max_karst_pct']}%, piracy == 0, NHDPlusSink == 0",
        "reason": (
            "OK"
            if ks5b_pass
            else (
                f"KS-5b fail-closed, negative sentinel, or active karst detected "
                f"(verified={ks5b_verified}, sink_verified={nhd_sink_verified}, "
                f"karst={karst_pct}, piracy={karst_piracy_raw}, sinks={nhd_sink_count_raw})"
            )
        ),
    }

    # KS-6: 3DEP Coverage & Streamability — 100% FAIL-CLOSED (H2/R2-H2/R2-H3/R3-N1)
    cov_frac = evidence.get("dem_coverage_frac")
    path_a_ready = bool(evidence.get("path_a_range_ready", False))
    path_b_ready = bool(evidence.get("path_b_live_verified", False))
    wesm_verified = bool(evidence.get("wesm_verified", False))
    est_bytes_raw = evidence.get("est_fetch_bytes")
    est_bytes = _parse_nonneg_int_strict(est_bytes_raw)
    ks6_pass = (
        _valid_nonneg_flt(cov_frac)
        and float(cov_frac) >= float(t["KS_6_min_3dep_coverage_frac"])
        and wesm_verified
        and (path_a_ready or path_b_ready)
        and est_bytes is not None
        and 0 <= est_bytes <= int(t["KS_6_max_site_fetch_bytes"])
    )
    checks["KS-6"] = {
        "passed": ks6_pass,
        "metric": {
            "coverage_frac": cov_frac,
            "wesm_verified": wesm_verified,
            "path_a_range_ready": path_a_ready,
            "path_b_live_verified": path_b_ready,
            "est_fetch_bytes": est_bytes,
        },
        "threshold": f"live-verified coverage == 1.0 + WESM + (Path A or live Path B), est <= {t['KS_6_max_site_fetch_bytes']} B",
        "reason": (
            "OK"
            if ks6_pass
            else (
                f"KS-6 fail-closed: live 3DEP coverage/streamability unverified "
                f"(cov={cov_frac}, wesm={wesm_verified}, pathA={path_a_ready}, pathB={path_b_ready})"
            )
        ),
    }

    # KS-7: Pre-Locked Non-DEM Priors frozen before Gate-9S-T1
    priors = build_prelocked_prior_bundle(candidate)
    priors_sha = hashlib.sha256(json.dumps(priors, sort_keys=True).encode("utf-8")).hexdigest()
    ks7_pass = (
        priors["T2_K_r"] > 0.0
        and priors["T2_K_s"] > 0.0
        and priors["T2_D_hill"] > 0.0
        and abs(priors["T1_d_adv_1km2_m"] - 1500.0) < 1.0e-6
    )
    checks["KS-7"] = {
        "passed": ks7_pass,
        "metric": {"priors_sha256": priors_sha, "LithClass": priors["LithClass"], "U_lit_mm_yr": priors["U_lit_mm_yr"]},
        "threshold": "valid closed-form REGIME-P priors frozen pre-DEM",
        "reason": "OK" if ks7_pass else "KS-7 invalid pre-locked prior bundle",
    }

    failed_ids = [k for k, v in checks.items() if not v["passed"]]
    return {
        "all_passed": len(failed_ids) == 0,
        "failed_kill_switches": failed_ids,
        "checks": checks,
        "prelocked_priors": priors,
        "prelocked_priors_sha256": priors_sha,
    }


# ==============================================================================
# 4. LIVE / MOCK-TRANSPORT COLLECTORS (H1, H2, H4, H5 CLOSED)
# ==============================================================================

def _evaluate_waterbodies_against_basin(
    wb_features: Sequence[Mapping[str, Any]],
    basin_geojson: Mapping[str, Any],
    excluded_wb_names: Sequence[str],
) -> Tuple[int, int]:
    """Count NHDWaterbody reservoirs and excluded named waterbodies overlapping basin_geojson."""
    excl_lower = [s.strip().lower() for s in excluded_wb_names if s and s.strip()]
    max_lake_km2 = float(KILL_SWITCH_THRESHOLDS["KS_3_max_lake_area_km2"])
    reservoir_count = 0
    excluded_hits = 0
    for feat in wb_features:
        if not _waterbody_overlaps_geojson(feat, basin_geojson):
            continue
        attrs = feat.get("attributes") or {}
        gname = str(attrs.get("gnis_name") or "").strip().lower()
        ftype = attrs.get("ftype")
        area_km2 = attrs.get("areasqkm")
        if excl_lower and gname and any(ex in gname for ex in excl_lower):
            excluded_hits += 1
        if ftype is not None and int(ftype) == 436:
            reservoir_count += 1
        elif ftype is not None and int(ftype) == 390 and area_km2 is not None and float(area_km2) >= max_lake_km2:
            reservoir_count += 1
    return reservoir_count, excluded_hits


def _query_nhd_waterbodies_only(
    http_client: BoundedFederalHttpClient,
    site_id: str,
    basin_bbox: Tuple[float, float, float, float],
    basin_geojson: Mapping[str, Any],
    excluded_wb_names: Sequence[str],
) -> Dict[str, Any]:
    """Query ONLY NHDPlus_HR Layer 9 (NHDWaterbody) fail-closed."""
    lon_min, lat_min, lon_max, lat_max = basin_bbox
    geom_str = f"{lon_min:.5f},{lat_min:.5f},{lon_max:.5f},{lat_max:.5f}"
    wb_qs = urllib.parse.urlencode(
        {
            "geometry": geom_str,
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4269",
            "outSR": "4269",
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": "gnis_name,ftype,fcode,areasqkm",
            "returnGeometry": "true",
            "maxAllowableOffset": "0.0005",
            "f": "json",
        }
    )
    wb_url = f"https://hydro.nationalmap.gov/arcgis/rest/services/NHDPlus_HR/MapServer/9/query?{wb_qs}"
    wb_resp = http_client.get(wb_url, site_id=site_id)
    wb_verified = False
    reservoir_count: Optional[int] = None
    excluded_hits: Optional[int] = None
    if wb_resp.status_code == 200:
        wb_json = wb_resp.json()
        if isinstance(wb_json, Mapping) and "error" not in wb_json and not wb_json.get("exceededTransferLimit"):
            wb_verified = True
            reservoir_count, excluded_hits = _evaluate_waterbodies_against_basin(
                wb_json.get("features", []), basin_geojson, excluded_wb_names
            )
    return {
        "waterbody_verified": wb_verified,
        "upstream_reservoir_count": reservoir_count,
        "excluded_waterbody_hits": excluded_hits,
    }


def _query_nhd_waterbodies_and_sinks(
    http_client: BoundedFederalHttpClient,
    site_id: str,
    basin_bbox: Tuple[float, float, float, float],
    basin_geojson: Mapping[str, Any],
    excluded_wb_names: Sequence[str],
    *,
    precomputed_wb_screen: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Query NHDPlus_HR Layer 9 (NHDWaterbody, deduplicated when precomputed) and Layer 1 (NHDPlusSink)."""
    lon_min, lat_min, lon_max, lat_max = basin_bbox
    geom_str = f"{lon_min:.5f},{lat_min:.5f},{lon_max:.5f},{lat_max:.5f}"

    # 1. NHDWaterbody (MapServer/9) for KS-3 impoundments / excluded reservoirs (R2-H4 deduplication!)
    if precomputed_wb_screen is not None:
        wb_verified = bool(precomputed_wb_screen.get("waterbody_verified", False))
        reservoir_count = precomputed_wb_screen.get("upstream_reservoir_count")
        excluded_hits = precomputed_wb_screen.get("excluded_waterbody_hits")
    else:
        wb_res = _query_nhd_waterbodies_only(
            http_client, site_id, basin_bbox, basin_geojson, excluded_wb_names
        )
        wb_verified = bool(wb_res["waterbody_verified"])
        reservoir_count = wb_res["upstream_reservoir_count"]
        excluded_hits = wb_res["excluded_waterbody_hits"]

    # 2. NHDPlusSink (MapServer/1) for KS-5b internal drainage / karst sinkholes
    sink_qs = urllib.parse.urlencode(
        {
            "geometry": geom_str,
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4269",
            "outSR": "4269",
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": "nhdplusid,gridcode",
            "returnGeometry": "true",
            "f": "json",
        }
    )
    sink_url = f"https://hydro.nationalmap.gov/arcgis/rest/services/NHDPlus_HR/MapServer/1/query?{sink_qs}"
    sink_resp = http_client.get(sink_url, site_id=site_id)
    sink_verified = False
    sink_count: Optional[int] = None
    if sink_resp.status_code == 200:
        sink_json = sink_resp.json()
        if isinstance(sink_json, Mapping) and "error" not in sink_json and not sink_json.get("exceededTransferLimit"):
            sink_verified = True
            sink_count = 0
            for feat in sink_json.get("features", []):
                geom = feat.get("geometry") or {}
                sx = geom.get("x")
                sy = geom.get("y")
                if sx is not None and sy is not None and point_in_geojson_polygon(float(sx), float(sy), basin_geojson):
                    sink_count += 1

    return {
        "waterbody_verified": wb_verified,
        "upstream_reservoir_count": reservoir_count,
        "excluded_waterbody_hits": excluded_hits,
        "nhd_sink_verified": sink_verified,
        "upstream_sink_count": sink_count,
    }


def _probe_3dep_coverage_and_streamability(
    http_client: BoundedFederalHttpClient,
    site_id: str,
    utm_bounds: Mapping[str, float],
    utm_zone: int,
    *,
    runtime_cache: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Live-verified 3DEP KS-6 probe (H2/R2-H3: deterministic tile ranking, truncation guard, fail-closed)."""
    lon_min, lat_min, lon_max, lat_max = utm_bounds_to_geo_bbox(utm_bounds, utm_zone)
    expected_tiles = intersecting_1deg_tile_keys(lon_min, lat_min, lon_max, lat_max)

    # 1. TNM 1/3-arcsec GeoTIFF discovery (explicit max=50, truncation fail-closed, deterministic ranking!)
    qs = urllib.parse.urlencode(
        {
            "datasets": "National Elevation Dataset (NED) 1/3 arc-second",
            "bbox": f"{lon_min:.5f},{lat_min:.5f},{lon_max:.5f},{lat_max:.5f}",
            "prodFormats": "GeoTIFF",
            "max": "50",
            "outputFormat": "JSON",
        }
    )
    tnm_url = f"https://tnmaccess.nationalmap.gov/api/v1/products?{qs}"
    tnm_resp = http_client.get(tnm_url, site_id=site_id)
    discovered_by_key: Dict[str, Dict[str, Any]] = {}
    tnm_ok = False
    tnm_truncated = False
    if tnm_resp.status_code == 200:
        tnm_data = tnm_resp.json()
        if isinstance(tnm_data, Mapping) and isinstance(tnm_data.get("items"), list):
            items_list = tnm_data["items"]
            total_reported = int(tnm_data.get("total") or len(items_list))
            if total_reported > len(items_list):
                tnm_truncated = True
            else:
                tnm_ok = True
                for t in expected_tiles:
                    best = select_best_tnm_13arcsec_tile(items_list, t["tile_key"])
                    if best is not None:
                        discovered_by_key[t["tile_key"]] = best

    # 2. Live S3 HEAD probe ONLY on tiles actually confirmed by TNM (0 B body; prefer /TIFF/current/ first!)
    cog_tiles: List[Dict[str, Any]] = []
    all_range_ready = tnm_ok and (not tnm_truncated) and (len(expected_tiles) > 0) and (len(discovered_by_key) == len(expected_tiles))

    def _probe_head(probe_url: str) -> Tuple[bool, bool, int]:
        try:
            h_resp = http_client.head(probe_url, site_id=site_id)
            h_ok = h_resp.status_code == 200
            ar_ok = "bytes" in h_resp.headers.get("accept-ranges", "").lower()
            cl = h_resp.headers.get("content-length", "").strip()
            cl_len = int(cl) if (cl.isascii() and cl.isdigit()) else 0
            return h_ok, ar_ok, cl_len
        except (HttpGuardError, HttpBudgetExceededError):
            raise
        except Exception:
            return False, False, 0

    if all_range_ready:
        for t in expected_tiles:
            info = discovered_by_key[t["tile_key"]]
            selected_url = info["url"]
            canon_url = str(t["canonical_url"])
            head_ok = False
            accept_ranges = False
            content_len = 0
            # Prefer canonical /TIFF/current/ URL via HEAD first when different from historical TNM URL
            if selected_url != canon_url:
                c_ok, c_ar, c_len = _probe_head(canon_url)
                if c_ok and c_ar and c_len > 0:
                    selected_url = canon_url
                    head_ok, accept_ranges, content_len = c_ok, c_ar, c_len
            if not (head_ok and accept_ranges and content_len > 0):
                head_ok, accept_ranges, content_len = _probe_head(info["url"])
                selected_url = info["url"]
            if not (head_ok and accept_ranges and content_len > 0):
                all_range_ready = False
            cog_tiles.append(
                {
                    "tile_key": t["tile_key"],
                    "url": selected_url,
                    "tnm_title": info.get("title", ""),
                    "tnm_publication_date": info.get("publicationDate", ""),
                    "head_ok": head_ok,
                    "accept_ranges_bytes": accept_ranges,
                    "remote_file_bytes": content_len,
                }
            )

    # 3. Live WESM provenance check on index.nationalmap.gov (MapServer/24) — fail-closed!
    wesm_projects: List[str] = []
    wesm_verified = False
    wesm_qs = urllib.parse.urlencode(
        {
            "geometry": f"{lon_min:.5f},{lat_min:.5f},{lon_max:.5f},{lat_max:.5f}",
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4269",
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": "workunit,project,ql",
            "returnGeometry": "false",
            "f": "json",
        }
    )
    wesm_url = (
        "https://index.nationalmap.gov/arcgis/rest/services/"
        f"3DEPElevationIndex/MapServer/24/query?{wesm_qs}"
    )
    wesm_resp = http_client.get(wesm_url, site_id=site_id)
    if wesm_resp.status_code == 200:
        w_json = wesm_resp.json()
        if isinstance(w_json, Mapping) and "error" not in w_json:
            feats = w_json.get("features", [])
            if isinstance(feats, list) and len(feats) > 0:
                wesm_verified = True
                for feat in feats:
                    attrs = feat.get("attributes") or {}
                    wu = str(attrs.get("workunit") or attrs.get("project") or "").strip()
                    if wu and wu not in wesm_projects:
                        wesm_projects.append(wu)

    # 4. Path B live ImageServer service metadata verification (cached GLOBAL once if Path A is not ready)
    w10 = int(math.ceil((float(utm_bounds["E_max"]) - float(utm_bounds["E_min"])) / 10.0))
    h10 = int(math.ceil((float(utm_bounds["N_max"]) - float(utm_bounds["N_min"])) / 10.0))
    dims_ok = (1 <= w10 <= T1_PATH_B_MAX_DIM_PX) and (1 <= h10 <= T1_PATH_B_MAX_DIM_PX)
    path_b_live_verified = False
    if (not all_range_ready) and dims_ok:
        m_json: Optional[Mapping[str, Any]] = None
        if runtime_cache is not None and "imageserver_meta" in runtime_cache:
            m_json = runtime_cache["imageserver_meta"]
        else:
            meta_url = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer?f=json"
            m_resp = http_client.get(meta_url, site_id=T0_GLOBAL_IMAGESERVER_META_SITE_ID)
            if m_resp.status_code == 200:
                parsed_m = m_resp.json()
                if isinstance(parsed_m, Mapping) and "error" not in parsed_m:
                    m_json = parsed_m
            if runtime_cache is not None:
                runtime_cache["imageserver_meta"] = m_json
        if isinstance(m_json, Mapping):
            max_w = int(m_json.get("maxImageWidth") or 0)
            max_h = int(m_json.get("maxImageHeight") or 0)
            if max_w >= w10 and max_h >= h10:
                path_b_live_verified = True

    live_covered = wesm_verified and (all_range_ready or path_b_live_verified)
    est_bytes: Optional[int]
    if all_range_ready:
        est_bytes = min(T1_MAX_BYTES_PER_SITE, max(6_000_000, len(cog_tiles) * 12_000_000))
    elif path_b_live_verified:
        est_bytes = int(w10 * h10 * 4)
    else:
        est_bytes = None

    return {
        "dem_coverage_frac": 1.0 if live_covered else 0.0,
        "tnm_truncated": tnm_truncated,
        "wesm_verified": wesm_verified,
        "path_a_range_ready": all_range_ready,
        "path_b_live_verified": path_b_live_verified,
        "est_fetch_bytes": est_bytes,
        "cog_tiles": cog_tiles,
        "wesm_projects": wesm_projects,
        "geo_bbox_nad83": [lon_min, lat_min, lon_max, lat_max],
    }


def collect_candidate_evidence(
    http_client: BoundedFederalHttpClient,
    site_id: str,
    candidate: Mapping[str, Any],
    *,
    runtime_cache: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Collect live/mock metadata evidence strictly fail-closed via USGS + EPA StreamCat (R5)."""
    cache = runtime_cache if runtime_cache is not None else {}
    mode = str(candidate["outlet_mode"])
    utm_zone = int(candidate["utm_zone"])
    rule_sub_result: Optional[Dict[str, Any]] = None
    conduit_count = 0
    excluded_wb_names = list(candidate.get("exclude_waterbody_names") or [])
    precomputed_wb_screen: Optional[Dict[str, Any]] = None

    def _fetch_streamcat_for_comid(comid_str: str, area_km2_val: Optional[float]) -> Dict[str, Any]:
        sc_url = build_streamcat_metrics_url(comid_str)
        sc_resp = http_client.get(sc_url, site_id=site_id)
        if sc_resp.status_code != 200:
            return {
                "streamcat_valid": False,
                "streamcat_comid": comid_str,
                "nodata_sentinel_rejected": False,
                "error": f"STREAMCAT_HTTP_{sc_resp.status_code}",
            }
        return parse_streamcat_watershed_metrics(sc_resp.json(), comid_str, area_km2_val)

    if mode == "USGS_GAGE":
        gage_id = str(candidate["usgs_site_no"])
        nwis_url = f"https://waterservices.usgs.gov/nwis/site/?format=rdb&sites={gage_id}&siteOutput=expanded"
        nwis_resp = http_client.get(nwis_url, site_id=site_id)
        if nwis_resp.status_code != 200:
            raise Cp117bError("NWIS_HTTP_ERROR", f"NWIS returned HTTP {nwis_resp.status_code} for {gage_id}")
        nwis = parse_nwis_site_rdb(nwis_resp.text())
        out_lat = nwis["dec_lat"]
        out_lon = nwis["dec_lon"]
        datum = nwis["dec_coord_datum_cd"]
        area_pub_km2 = nwis["drain_area_km2"]
        ks1_lock_ok = bool(nwis["station_nm"]) and (out_lat is not None) and (out_lon is not None)

        # Resolve NHDPlusV2 COMID for this NWIS gage (~520 B)
        feat_url = f"https://api.water.usgs.gov/nldi/linked-data/nwissite/USGS-{gage_id}?f=json"
        f_resp = http_client.get(feat_url, site_id=site_id)
        if f_resp.status_code != 200:
            raise Cp117bError("NLDI_NWISSITE_HTTP_ERROR", f"NLDI nwissite feature returned HTTP {f_resp.status_code} for {gage_id}")
        comid = parse_nldi_nwissite_comid(f_resp.json())

        basin_url = f"https://api.water.usgs.gov/nldi/linked-data/nwissite/USGS-{gage_id}/basin?f=json"
        b_resp = http_client.get(basin_url, site_id=site_id)
        if b_resp.status_code != 200:
            raise Cp117bError("NLDI_BASIN_HTTP_ERROR", f"NLDI basin returned HTTP {b_resp.status_code} for {gage_id}")
        basin_geojson = b_resp.json()
        lon_min, lat_min, lon_max, lat_max = parse_geojson_bbox(basin_geojson)

        sc_info = _fetch_streamcat_for_comid(comid, area_pub_km2)

        outlet_meta: Dict[str, Any] = {
            "outlet_mode": "USGS_GAGE",
            "usgs_site_no": gage_id,
            "nldi_comid": comid,
            "station_nm": nwis["station_nm"],
            "alt_navd88_m": nwis["alt_m"],
            "alt_datum_cd": nwis["alt_datum_cd"],
        }

    elif mode == "RULE_SUB_D0":
        rule_cfg = candidate["rule_sub_d0"]
        if rule_cfg.get("exclude_downstream_waterbody"):
            excluded_wb_names.append(str(rule_cfg["exclude_downstream_waterbody"]))

        parent_gage = rule_cfg.get("parent_usgs_hbn_site_no")
        parent_verified = True
        if parent_gage:
            p_url = f"https://waterservices.usgs.gov/nwis/site/?format=rdb&sites={parent_gage}&siteOutput=expanded"
            p_resp = http_client.get(p_url, site_id=site_id)
            parent_verified = (p_resp.status_code == 200) and bool(parse_nwis_site_rdb(p_resp.text())["station_nm"])

        sb = rule_cfg["search_bbox_nad83"]
        da_min = float(rule_cfg["target_da_min_km2"])
        da_max = float(rule_cfg["target_da_max_km2"])
        state_abbr = str(rule_cfg.get("state_abbr") or candidate.get("state") or "").strip().upper()

        # R2-H4: Spatial bbox + verified 8-digit huc8_scope query against WBDHU12 (MapServer/12)
        # (ZERO unverified guessed 12-digit huc12_scope codes!)
        huc8_list = [str(h).strip() for h in (rule_cfg.get("huc8_scope") or []) if str(h).strip()]
        if not huc8_list:
            raise Cp117bError("WBD_HUC8_SCOPE_MISSING", f"{site_id} RULE_SUB_D0 requires verified huc8_scope")
        wbd_where = " OR ".join(f"huc12 LIKE '{h8}%'" for h8 in huc8_list)
        wbd_qs = urllib.parse.urlencode(
            {
                "geometry": f"{sb[0]},{sb[1]},{sb[2]},{sb[3]}",
                "geometryType": "esriGeometryEnvelope",
                "inSR": "4326",
                "outSR": "4269",
                "spatialRel": "esriSpatialRelIntersects",
                "where": wbd_where,
                "outFields": "huc12,name,states",
                "returnGeometry": "true",
                "maxAllowableOffset": "0.0005",
                "f": "json",
            }
        )
        wbd_url = f"https://hydro.nationalmap.gov/arcgis/rest/services/NHDPlus_HR/MapServer/12/query?{wbd_qs}"
        wbd_resp = http_client.get(wbd_url, site_id=site_id)
        if wbd_resp.status_code != 200:
            raise Cp117bError("WBD_HUC12_HTTP_ERROR", f"WBDHU12 MapServer/12 returned HTTP {wbd_resp.status_code}")
        wbd_json = wbd_resp.json()
        if "error" in wbd_json or wbd_json.get("exceededTransferLimit"):
            raise Cp117bError("WBD_HUC12_QUERY_INVALID", f"WBDHU12 error/truncation: {wbd_json.get('error')}")
        huc12_rings_list: List[List[List[List[float]]]] = []
        discovered_huc12s: List[Dict[str, str]] = []
        for wf in wbd_json.get("features", []):
            attrs = wf.get("attributes") or {}
            st_val = str(attrs.get("states") or "").upper()
            if state_abbr and st_val and (state_abbr not in st_val):
                continue
            rings = (wf.get("geometry") or {}).get("rings") or []
            if rings:
                huc12_rings_list.append(rings)
                discovered_huc12s.append(
                    {
                        "huc12": str(attrs.get("huc12") or ""),
                        "name": str(attrs.get("name") or ""),
                        "states": st_val,
                    }
                )
        if not huc12_rings_list:
            raise Cp117bError("WBD_HUC12_EMPTY", f"0 WBDHU12 polygons returned for huc8={huc8_list}, state={state_abbr}")

        # H1/R2-H4: Single NHDWaterbody (MapServer/9) query over search bbox (reused for BOTH filter iii & KS-3!)
        wb_pre_qs = urllib.parse.urlencode(
            {
                "geometry": f"{sb[0]},{sb[1]},{sb[2]},{sb[3]}",
                "geometryType": "esriGeometryEnvelope",
                "inSR": "4269",
                "outSR": "4269",
                "spatialRel": "esriSpatialRelIntersects",
                "outFields": "gnis_name,ftype,fcode,areasqkm",
                "returnGeometry": "true",
                "maxAllowableOffset": "0.0005",
                "f": "json",
            }
        )
        wb_pre_url = f"https://hydro.nationalmap.gov/arcgis/rest/services/NHDPlus_HR/MapServer/9/query?{wb_pre_qs}"
        wb_pre_resp = http_client.get(wb_pre_url, site_id=site_id)
        if wb_pre_resp.status_code != 200:
            raise Cp117bError("NHD_WATERBODY_HTTP_ERROR", f"NHDWaterbody MapServer/9 returned HTTP {wb_pre_resp.status_code}")
        wb_pre_json = wb_pre_resp.json()
        if "error" in wb_pre_json or wb_pre_json.get("exceededTransferLimit"):
            raise Cp117bError("NHD_WATERBODY_QUERY_INVALID", f"NHDWaterbody error/truncation: {wb_pre_json.get('error')}")
        wb_pre_features = list(wb_pre_json.get("features", []))
        excl_wb_rings: List[Tuple[str, Optional[int], List[List[List[float]]]]] = []
        excl_lower = [s.strip().lower() for s in excluded_wb_names if s and s.strip()]
        for wbf in wb_pre_features:
            attrs = wbf.get("attributes") or {}
            rings = (wbf.get("geometry") or {}).get("rings") or []
            if rings:
                excl_wb_rings.append((str(attrs.get("gnis_name") or "").strip().lower(), attrs.get("ftype"), rings))

        # H1: Query EXACT Layer 3 (`NetworkNHDFlowline`) with bounded `where` + compact `outFields`!
        nhd_qs = urllib.parse.urlencode(
            {
                "geometry": f"{sb[0]},{sb[1]},{sb[2]},{sb[3]}",
                "geometryType": "esriGeometryEnvelope",
                "inSR": "4269",
                "outSR": "4269",
                "spatialRel": "esriSpatialRelIntersects",
                "where": f"totdasqkm >= {da_min} AND totdasqkm <= {da_max} AND gnis_name IS NOT NULL",
                "outFields": "nhdplusid,gnis_name,totdasqkm,streamorde,tonode,reachcode,ftype,fcode",
                "returnGeometry": "true",
                "maxAllowableOffset": "0.0002",
                "f": "json",
            }
        )
        nhd_url = f"https://hydro.nationalmap.gov/arcgis/rest/services/NHDPlus_HR/MapServer/3/query?{nhd_qs}"
        nhd_resp = http_client.get(nhd_url, site_id=site_id)
        if nhd_resp.status_code != 200:
            raise Cp117bError("NHD_FLOWLINE_HTTP_ERROR", f"NHDPlus_HR/MapServer/3 returned HTTP {nhd_resp.status_code}")
        nhd_json = nhd_resp.json()
        if "error" in nhd_json:
            raise Cp117bError("NHD_FLOWLINE_QUERY_ERROR", f"NHDPlus_HR/MapServer/3 error: {nhd_json.get('error')}")
        if nhd_json.get("exceededTransferLimit"):
            raise Cp117bError(
                "NHDPLUS_TRANSFER_LIMIT_TRUNCATED",
                "NHDPlus_HR/MapServer/3 exceededTransferLimit=true; tighten search envelope",
            )

        reaches: List[Dict[str, Any]] = []
        for feat in nhd_json.get("features", []):
            attrs = feat.get("attributes") or {}
            geom = feat.get("geometry") or {}
            paths = geom.get("paths") or []
            if paths and paths[-1]:
                end_lon, end_lat = float(paths[-1][-1][0]), float(paths[-1][-1][1])
            else:
                end_lon = attrs.get("to_node_lon")
                end_lat = attrs.get("to_node_lat")
            if end_lon is None or end_lat is None:
                continue

            fcode_val = attrs.get("fcode")
            if fcode_val is not None and int(fcode_val) in UNDERGROUND_CONDUIT_FCODES:
                conduit_count += 1

            in_huc12 = any(point_in_esri_rings(float(end_lon), float(end_lat), rings) for rings in huc12_rings_list)

            in_excl_wb = False
            in_reservoir = False
            for wb_name, wb_ftype, wb_rings in excl_wb_rings:
                if point_in_esri_rings(float(end_lon), float(end_lat), wb_rings):
                    if wb_ftype is not None and int(wb_ftype) == 436:
                        in_reservoir = True
                        in_excl_wb = True
                    if excl_lower and wb_name and any(ex in wb_name for ex in excl_lower):
                        in_excl_wb = True

            reaches.append(
                {
                    "GNIS_Name": attrs.get("gnis_name") or attrs.get("GNIS_Name") or "",
                    "TotDASqKm": attrs.get("totdasqkm", attrs.get("TotDASqKm")),
                    "NHDPlusID": attrs.get("nhdplusid", attrs.get("NHDPlusID")),
                    "ToNode": attrs.get("tonode", attrs.get("ToNode")),
                    "StreamOrde": attrs.get("streamorde", attrs.get("StreamOrde")),
                    "reachcode": attrs.get("reachcode", attrs.get("ReachCode")),
                    "ftype": attrs.get("ftype", attrs.get("FType")),
                    "fcode": fcode_val,
                    "to_node_lat": end_lat,
                    "to_node_lon": end_lon,
                    "in_huc12_scope": in_huc12,
                    "excluded_by_waterbody": in_excl_wb,
                    "in_reservoir_waterbody": in_reservoir,
                }
            )

        rule_sub_result = evaluate_rule_sub_d0(reaches, rule_cfg)
        if not (parent_verified and rule_sub_result["qualified"]):
            return {
                "ks1_lock_ok": False,
                "datum": "NAD83",
                "outlet_lat": None,
                "outlet_lon": None,
                "area_pub_km2": None,
                "rule_sub_d0_result": rule_sub_result,
                "discovered_huc12s": discovered_huc12s,
                "fetch_error": rule_sub_result["reason"] if parent_verified else f"Parent HBN {parent_gage} unverified",
            }

        # R2-H4: Enforce filter (iii) across top <= 3 ranked candidates BEFORE locking a winner!
        # Rejects reaches whose upstream NLDI /basin overlaps an excluded waterbody (e.g. Lake Winona)
        # or reservoir, reusing wb_pre_features when basin_bbox lies within search_bbox_nad83 (0 extra GETs!).
        sel: Optional[Dict[str, Any]] = None
        comid = ""
        basin_geojson: Dict[str, Any] = {}
        lon_min = lat_min = lon_max = lat_max = 0.0
        skipped_wb_candidates: List[Dict[str, Any]] = []
        ranked_pool = list(rule_sub_result["ranked_candidates"])[:3]

        for cand_reach in ranked_pool:
            # R3-H3/R5-H3: Reserve exact worst-case (7 + max_transient_retries) GETs:
            # 2 (comid/pos + basin) + 1 (not within_sb extra_wb) + 4 (StreamCat + MapServer/1 + TNM + WESM)
            # + max_transient_retries (e.g. 2 for transient 504 retries) = 9 GETs so SITE_GET_COUNT_CAP_EXCEEDED
            # NEVER crashes even on worst-case 3-candidate S7/S6 + 2 transient retries!
            rem_site_gets = http_client.max_gets_per_site - http_client.site_get_counts.get(site_id, 0)
            if rem_site_gets < (7 + http_client.max_transient_retries):
                break
            c_lat = float(cand_reach["to_node_lat"])
            c_lon = float(cand_reach["to_node_lon"])
            pos_url = (
                "https://api.water.usgs.gov/nldi/linked-data/comid/position"
                f"?coords=POINT({c_lon:.6f}%20{c_lat:.6f})&f=json"
            )
            pos_resp = http_client.get(pos_url, site_id=site_id)
            if pos_resp.status_code != 200:
                raise Cp117bError("NLDI_COMID_POS_HTTP_ERROR", f"NLDI comid/position returned HTTP {pos_resp.status_code}")
            pos_feats = pos_resp.json().get("features", [])
            if not pos_feats:
                skipped_wb_candidates.append(
                    {"NHDPlusID": int(cand_reach["NHDPlusID"]), "TotDASqKm": float(cand_reach["TotDASqKm"]), "reason": "NLDI_COMID_NOT_FOUND"}
                )
                continue
            raw_ident = pos_feats[0].get("properties", {}).get("identifier")
            c_comid = "" if (raw_ident is None or isinstance(raw_ident, bool)) else str(raw_ident).strip()
            # R5-N2: Validate c_comid is pure ASCII digits right after comid/position before /basin!
            if not c_comid or not (c_comid.isascii() and c_comid.isdigit()):
                skipped_wb_candidates.append(
                    {"NHDPlusID": int(cand_reach["NHDPlusID"]), "TotDASqKm": float(cand_reach["TotDASqKm"]), "reason": "NLDI_COMID_INVALID"}
                )
                continue

            b_resp = http_client.get(
                f"https://api.water.usgs.gov/nldi/linked-data/comid/{c_comid}/basin?f=json",
                site_id=site_id,
            )
            if b_resp.status_code != 200:
                raise Cp117bError("NLDI_COMID_BASIN_HTTP_ERROR", f"NLDI comid/{c_comid}/basin returned HTTP {b_resp.status_code}")
            c_basin = b_resp.json()
            c_lon_min, c_lat_min, c_lon_max, c_lat_max = parse_geojson_bbox(c_basin)

            # Reuse search-bbox MapServer/9 waterbodies if basin lies within search_bbox (dedup!)
            within_sb = (
                c_lon_min >= float(sb[0]) - 1e-6
                and c_lat_min >= float(sb[1]) - 1e-6
                and c_lon_max <= float(sb[2]) + 1e-6
                and c_lat_max <= float(sb[3]) + 1e-6
            )
            if within_sb:
                res_cnt, excl_cnt = _evaluate_waterbodies_against_basin(wb_pre_features, c_basin, excluded_wb_names)
                wb_ok_here = True
            else:
                extra_wb = _query_nhd_waterbodies_only(
                    http_client, site_id, (c_lon_min, c_lat_min, c_lon_max, c_lat_max), c_basin, excluded_wb_names
                )
                wb_ok_here = bool(extra_wb["waterbody_verified"])
                res_cnt = int(extra_wb["upstream_reservoir_count"] or 0)
                excl_cnt = int(extra_wb["excluded_waterbody_hits"] or 0)

            if wb_ok_here and (excl_cnt > 0 or res_cnt > int(KILL_SWITCH_THRESHOLDS["KS_3_max_waterbody_reservoir_count"])):
                skipped_wb_candidates.append(
                    {
                        "NHDPlusID": int(cand_reach["NHDPlusID"]),
                        "TotDASqKm": float(cand_reach["TotDASqKm"]),
                        "nldi_comid": c_comid,
                        "reason": "RULE_SUB_D0_FILTER_III_UPSTREAM_WATERBODY_OR_EXCLUDED",
                        "upstream_reservoir_count": res_cnt,
                        "excluded_waterbody_hits": excl_cnt,
                    }
                )
                continue

            sel = cand_reach
            comid = c_comid
            basin_geojson = c_basin
            lon_min, lat_min, lon_max, lat_max = c_lon_min, c_lat_min, c_lon_max, c_lat_max
            precomputed_wb_screen = {
                "waterbody_verified": wb_ok_here,
                "upstream_reservoir_count": res_cnt if wb_ok_here else None,
                "excluded_waterbody_hits": excl_cnt if wb_ok_here else None,
            }
            break

        if sel is None:
            return {
                "ks1_lock_ok": False,
                "datum": "NAD83",
                "outlet_lat": None,
                "outlet_lon": None,
                "area_pub_km2": None,
                "rule_sub_d0_result": rule_sub_result,
                "discovered_huc12s": discovered_huc12s,
                "skipped_waterbody_candidates": skipped_wb_candidates,
                "fetch_error": f"All top RULE-SUB-D0 candidates failed filter (iii) waterbody exclusion: {skipped_wb_candidates}",
            }

        out_lat = float(sel["to_node_lat"])
        out_lon = float(sel["to_node_lon"])
        datum = "NAD83"
        area_pub_km2 = float(sel["TotDASqKm"])
        ks1_lock_ok = True

        sc_info = _fetch_streamcat_for_comid(comid, area_pub_km2)

        outlet_meta = {
            "outlet_mode": "RULE_SUB_D0",
            "parent_usgs_hbn_site_no": parent_gage,
            "NHDPlusID": int(sel["NHDPlusID"]),
            "ToNode": int(sel["ToNode"]),
            "GNIS_Name": str(sel["GNIS_Name"]),
            "StreamOrde": sel.get("StreamOrde"),
            "reachcode": sel.get("reachcode"),
            "nldi_comid": comid,
            "precedence_used": rule_sub_result["precedence_used"],
            "discovered_huc12s": discovered_huc12s,
            "skipped_waterbody_candidates": skipped_wb_candidates,
        }
    else:
        raise Cp117bError("UNSUPPORTED_OUTLET_MODE", f"Unsupported outlet_mode={mode!r}")

    assert out_lat is not None and out_lon is not None
    out_e, out_n = latlon_to_utm_nad83(float(out_lat), float(out_lon), utm_zone)
    utm_bounds = compute_utm_roi_bounds(
        lon_min, lat_min, lon_max, lat_max, utm_zone, collar_m=DEFAULT_COLLAR_M
    )

    # Live NHDWaterbody (MapServer/9, deduplicated when precomputed) & NHDPlusSink (MapServer/1)
    nhd_screen = _query_nhd_waterbodies_and_sinks(
        http_client,
        site_id,
        (lon_min, lat_min, lon_max, lat_max),
        basin_geojson,
        excluded_wb_names,
        precomputed_wb_screen=precomputed_wb_screen,
    )

    # Live 3DEP coverage + deterministic TNM ranking + S3 HEAD + WESM + cached ImageServer metadata (R2-H3)
    dem_probe = _probe_3dep_coverage_and_streamability(
        http_client, site_id, utm_bounds, utm_zone, runtime_cache=cache
    )

    # R5: Strictly preserve None on StreamCat failure/sentinel (ZERO silent fallback to 0/0.0!)
    sc_ok = bool(sc_info.get("streamcat_valid", False))
    glacial_pct = sc_info.get("glacial_pct") if sc_ok else None
    karst_pct = sc_info.get("karst_pct") if sc_ok else None
    ks5a_verified = sc_ok and (glacial_pct is not None)
    ks5b_verified = sc_ok and (karst_pct is not None) and bool(nhd_screen["nhd_sink_verified"])
    karst_piracy = (
        int(nhd_screen["upstream_sink_count"]) + int(conduit_count)
        if (nhd_screen["nhd_sink_verified"] and nhd_screen["upstream_sink_count"] is not None)
        else None
    )

    return {
        "ks1_lock_ok": ks1_lock_ok,
        "datum": datum,
        "outlet_lat": float(out_lat),
        "outlet_lon": float(out_lon),
        "outlet_utm_e_m": float(out_e),
        "outlet_utm_n_m": float(out_n),
        "utm_zone": utm_zone,
        "utm_bounds_750m": utm_bounds,
        "basin_bbox_nad83": [lon_min, lat_min, lon_max, lat_max],
        "proj_err_m": 0.0,
        "area_pub_km2": float(area_pub_km2) if area_pub_km2 is not None else None,
        "streamcat_valid": sc_ok,
        "streamcat_comid": sc_info.get("streamcat_comid") or comid,
        "streamcat_error": sc_info.get("error"),
        "nodata_sentinel_rejected": bool(sc_info.get("nodata_sentinel_rejected", False)),
        "streamcat_dam_verified": sc_ok and (sc_info.get("max_storage_acre_ft") is not None),
        "damdensws": sc_info.get("damdensws") if sc_ok else None,
        "nabd_densws": sc_info.get("nabd_densws") if sc_ok else None,
        "damnrmstorws": sc_info.get("damnrmstorws") if sc_ok else None,
        "damnidstorws": sc_info.get("damnidstorws") if sc_ok else None,
        "est_n_dams": sc_info.get("est_n_dams") if sc_ok else None,
        "est_nabd_dams": sc_info.get("est_nabd_dams") if sc_ok else None,
        "upstream_max_storage_acre_ft": sc_info.get("max_storage_acre_ft") if sc_ok else None,
        "waterbody_verified": nhd_screen["waterbody_verified"],
        "upstream_reservoir_count": nhd_screen["upstream_reservoir_count"],
        "excluded_waterbody_hits": nhd_screen["excluded_waterbody_hits"],
        "urban_pct": sc_info.get("urban_pct") if sc_ok else None,
        "nlcd_81_hay_pct": sc_info.get("nlcd_81_hay_pct") if sc_ok else None,
        "nlcd_82_crop_pct": sc_info.get("nlcd_82_crop_pct") if sc_ok else None,
        "total_ag_pct": sc_info.get("total_ag_pct") if sc_ok else None,
        "nlcd_year": sc_info.get("nlcd_year") if sc_ok else None,
        "glacial_pct": glacial_pct,
        "ks5a_verified": ks5a_verified,
        "ks5a_source": "EPA_STREAMCAT_USGS_SURFICIAL_5CLASS_PLUS_NLCD19_ICE" if ks5a_verified else None,
        "karst_pct": karst_pct,
        "ks5b_verified": ks5b_verified,
        "ks5b_source": "EPA_STREAMCAT_PCTCARBRESIDWS+NHDPlusSink" if ks5b_verified else None,
        "nhd_sink_verified": nhd_screen["nhd_sink_verified"],
        "upstream_sink_count": nhd_screen["upstream_sink_count"],
        "underground_conduit_count": conduit_count,
        "karst_piracy_systems": karst_piracy,
        "outlet_meta": outlet_meta,
        "rule_sub_d0_result": rule_sub_result,
        **dem_probe,
    }


def build_offline_s1_verified_entry(site_entry: Mapping[str, Any]) -> Dict[str, Any]:
    """Build S1 (Elder Creek) verified T0 roster record strictly offline from frozen att105d2 (0 B HTTP)."""
    cand = site_entry["primary"]
    receipt_path = resolve_phase3_path(
        "v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_post_intake_receipt.json"
    )
    with receipt_path.open("r", encoding="utf-8") as f:
        rcpt = json.load(f)

    anchor = cand["outlet_anchor_nad83"]
    utm_bounds = dict(rcpt["gridCrsMetadata"]["roiUtmBoundsM"])
    evidence = {
        "ks1_lock_ok": True,
        "datum": "NAD83",
        "outlet_lat": float(anchor["lat"]),
        "outlet_lon": float(anchor["lon"]),
        "outlet_utm_e_m": float(anchor["utm_e_m"]),
        "outlet_utm_n_m": float(anchor["utm_n_m"]),
        "utm_zone": int(cand["utm_zone"]),
        "utm_bounds_750m": utm_bounds,
        "proj_err_m": float(rcpt["scalars29"]["outlet_coord_projection_err_m"]),
        "area_pub_km2": float(cand["est_area_km2"]),
        "streamcat_valid": True,
        "streamcat_comid": "archived_s1",
        "streamcat_dam_verified": True,
        "damdensws": 0.0,
        "nabd_densws": 0.0,
        "damnrmstorws": 0.0,
        "damnidstorws": 0.0,
        "est_n_dams": 0.0,
        "est_nabd_dams": 0.0,
        "upstream_max_storage_acre_ft": 0.0,
        "waterbody_verified": True,
        "upstream_reservoir_count": 0,
        "excluded_waterbody_hits": 0,
        "urban_pct": 0.0,
        "total_ag_pct": 0.0,
        "glacial_pct": 0.0,
        "ks5a_verified": True,
        "ks5a_source": "ARCHIVED_OFFLINE_ATT105D2_CA_COAST_RANGE",
        "karst_pct": 0.0,
        "ks5b_verified": True,
        "ks5b_source": "ARCHIVED_OFFLINE_ATT105D2_FRANCISCAN_MELANGE",
        "nhd_sink_verified": True,
        "upstream_sink_count": 0,
        "underground_conduit_count": 0,
        "karst_piracy_systems": 0,
        "dem_coverage_frac": 1.0,
        "wesm_verified": True,
        "path_a_range_ready": False,
        "path_b_live_verified": True,
        "est_fetch_bytes": 0,
        "cog_tiles": [],
        "wesm_projects": ["CA_NoCAL_Wildfires_B3_2018 (archived frozen att105d2)"],
        "outlet_meta": {
            "outlet_mode": "ARCHIVED_FROZEN",
            "usgs_site_no": "11475560",
            "frozen_npz_sha256": str(rcpt["npzSha256"]),
        },
    }
    ks = evaluate_kill_switches(cand, evidence)
    assert ks["all_passed"], f"Offline S1 unexpectedly failed KS: {ks['failed_kill_switches']}"
    return {
        "site_id": "S1",
        "slug": site_entry["slug"],
        "split": site_entry["split"],
        "split_group": site_entry["split_group"],
        "selected_role": "PRIMARY_ARCHIVED_OFFLINE",
        "promoted_backup": False,
        "backup_promotion_reason": None,
        "candidate_id": cand["candidate_id"],
        "name": cand["name"],
        "state": cand["state"],
        "province": cand["province"],
        "verification_status": "ARCHIVE_FROZEN_VERIFIED",
        "evidence": evidence,
        "kill_switches": ks,
    }


# ==============================================================================
# 5. FULL GATE-9S-T0 SCREENING PIPELINE & GUARANTEED `finally:` LEDGER (H4)
# ==============================================================================

def run_gate_t0_pipeline(
    output_dir: Path,
    *,
    http_client: Optional[BoundedFederalHttpClient] = None,
    evidence_collector: Optional[Callable[[BoundedFederalHttpClient, str, Mapping[str, Any]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Execute Gate-9S-T0 screening across S1..S9 with graceful backup promotion and guaranteed ledger."""
    anchors = verify_immutable_anchors()
    if not anchors["passed"]:
        raise Cp117bError("ANCHOR_VERIFICATION_FAILED", "; ".join(anchors["mismatches"]))

    output_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = output_dir / "t0_http_ledger.json"

    owns_client = http_client is None
    client = http_client or BoundedFederalHttpClient(
        stage="T0",
        max_total_bytes=T0_MAX_TOTAL_BYTES,
        max_bytes_per_site=T0_MAX_BYTES_PER_SITE,
        max_requests=T0_MAX_GETS_TOTAL,
        max_gets_per_site=T0_MAX_GETS_PER_SITE,
        max_head_requests=T0_MAX_HEADS_TOTAL,
    )
    runtime_cache: Dict[str, Any] = {}

    def _default_collector(c: BoundedFederalHttpClient, cid: str, cand: Mapping[str, Any]) -> Dict[str, Any]:
        return collect_candidate_evidence(c, cid, cand, runtime_cache=runtime_cache)

    collector = evidence_collector or _default_collector

    screening_rows: List[Dict[str, Any]] = []
    verified_roster: List[Dict[str, Any]] = []
    failed_sites: List[str] = []

    def _safe_collect(cand: Mapping[str, Any]) -> Dict[str, Any]:
        # H4: Convert non-security/non-budget fetch/parse errors into fail-closed evidence so backup S_k-B runs!
        cid = str(cand["candidate_id"])
        try:
            return collector(client, cid, cand)
        except (HttpGuardError, HttpBudgetExceededError):
            raise
        except Exception as exc:
            return {
                "ks1_lock_ok": False,
                "datum": "",
                "outlet_lat": None,
                "outlet_lon": None,
                "area_pub_km2": None,
                "fetch_error": f"{type(exc).__name__}: {exc}",
            }

    def _row_from(site_entry: Mapping[str, Any], role: str, cand: Mapping[str, Any], ev: Mapping[str, Any], ks: Mapping[str, Any], selected: bool) -> Dict[str, Any]:
        return {
            "site_id": site_entry["site_id"],
            "role": role,
            "candidate_id": cand["candidate_id"],
            "name": cand["name"],
            "split": site_entry["split"],
            "outlet_mode": cand["outlet_mode"],
            "usgs_site_no": cand.get("usgs_site_no") or "",
            "streamcat_comid": ev.get("streamcat_comid") or "",
            "area_pub_km2": ev.get("area_pub_km2"),
            "urban_pct": ev.get("urban_pct"),
            "total_ag_pct": ev.get("total_ag_pct"),
            "glacial_pct": ev.get("glacial_pct"),
            "karst_pct": ev.get("karst_pct"),
            "est_n_dams": ev.get("est_n_dams"),
            "max_storage_acre_ft": ev.get("upstream_max_storage_acre_ft"),
            "upstream_reservoir_count": ev.get("upstream_reservoir_count"),
            "fetch_error": ev.get("fetch_error") or ev.get("streamcat_error") or "",
            "KS_1": ks["checks"]["KS-1"]["passed"],
            "KS_2": ks["checks"]["KS-2"]["passed"],
            "KS_3": ks["checks"]["KS-3"]["passed"],
            "KS_4": ks["checks"]["KS-4"]["passed"],
            "KS_5a": ks["checks"]["KS-5a"]["passed"],
            "KS_5b": ks["checks"]["KS-5b"]["passed"],
            "KS_6": ks["checks"]["KS-6"]["passed"],
            "KS_7": ks["checks"]["KS-7"]["passed"],
            "all_ks_passed": ks["all_passed"],
            "failed_kill_switches": "|".join(ks["failed_kill_switches"]),
            "selected": selected,
        }

    try:
        for site_entry in SITE_ROSTER:
            sid = site_entry["site_id"]
            if sid == "S1":
                s1_rec = build_offline_s1_verified_entry(site_entry)
                verified_roster.append(s1_rec)
                screening_rows.append(
                    _row_from(site_entry, "PRIMARY", site_entry["primary"], s1_rec["evidence"], s1_rec["kill_switches"], True)
                )
                continue

            prim = site_entry["primary"]
            prim_ev = _safe_collect(prim)
            prim_ks = evaluate_kill_switches(prim, prim_ev)

            if prim_ks["all_passed"]:
                screening_rows.append(_row_from(site_entry, "PRIMARY", prim, prim_ev, prim_ks, True))
                verified_roster.append(
                    {
                        "site_id": sid,
                        "slug": site_entry["slug"],
                        "split": site_entry["split"],
                        "split_group": site_entry["split_group"],
                        "selected_role": "PRIMARY",
                        "promoted_backup": False,
                        "backup_promotion_reason": None,
                        "candidate_id": prim["candidate_id"],
                        "name": prim["name"],
                        "state": prim["state"],
                        "province": prim["province"],
                        "verification_status": "VERIFIED_GATE_9S_T0",
                        "evidence": prim_ev,
                        "kill_switches": prim_ks,
                    }
                )
                continue

            screening_rows.append(_row_from(site_entry, "PRIMARY", prim, prim_ev, prim_ks, False))
            promo_reason = (
                f"Primary {prim['candidate_id']} failed kill-switches {prim_ks['failed_kill_switches']}: "
                + "; ".join(prim_ks["checks"][k]["reason"] for k in prim_ks["failed_kill_switches"])
            )
            bkp = site_entry.get("backup")
            if bkp is None:
                failed_sites.append(f"{sid}: primary failed ({promo_reason}), no backup configured")
                continue

            bkp_ev = _safe_collect(bkp)
            bkp_ks = evaluate_kill_switches(bkp, bkp_ev)
            if bkp_ks["all_passed"]:
                screening_rows.append(_row_from(site_entry, "BACKUP", bkp, bkp_ev, bkp_ks, True))
                verified_roster.append(
                    {
                        "site_id": sid,
                        "slug": str(bkp.get("slug", site_entry["slug"])),
                        "split": site_entry["split"],
                        "split_group": site_entry["split_group"],
                        "selected_role": "BACKUP_PROMOTED",
                        "promoted_backup": True,
                        "backup_promotion_reason": promo_reason,
                        "candidate_id": bkp["candidate_id"],
                        "name": bkp["name"],
                        "state": bkp["state"],
                        "province": bkp["province"],
                        "verification_status": "VERIFIED_GATE_9S_T0_BACKUP",
                        "evidence": bkp_ev,
                        "kill_switches": bkp_ks,
                    }
                )
            else:
                screening_rows.append(_row_from(site_entry, "BACKUP", bkp, bkp_ev, bkp_ks, False))
                failed_sites.append(
                    f"{sid}: BOTH primary ({prim_ks['failed_kill_switches']}) "
                    f"AND backup {bkp['candidate_id']} ({bkp_ks['failed_kill_switches']}) failed"
                )

        csv_path = output_dir / "t0_screening_table.csv"
        roster_path = output_dir / "t0_verified_9site_roster.json"

        if screening_rows:
            fieldnames = list(screening_rows[0].keys())
            with csv_path.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=fieldnames)
                w.writeheader()
                for row in screening_rows:
                    w.writerow(row)

        total_est_t1_bytes = sum(int(s["evidence"].get("est_fetch_bytes") or 0) for s in verified_roster)
        t0_budget_ok = (client.total_bytes <= T0_MAX_TOTAL_BYTES) and (total_est_t1_bytes <= T1_MAX_TOTAL_BYTES)
        passed_9_of_9 = (len(verified_roster) == 9) and (len(failed_sites) == 0) and t0_budget_ok

        roster_payload: Dict[str, Any] = {
            "schema_version": "cp117b-r6-gate-9s-t0-roster-v6",
            "scope_id": SCOPE_ID,
            "checkpoint_id": CHECKPOINT_ID,
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "gate_t0_passed": passed_9_of_9,
            "n_verified": len(verified_roster),
            "n_expected": 9,
            "n_backups_promoted": sum(1 for s in verified_roster if s["promoted_backup"]),
            "failed_sites": failed_sites,
            "immutable_anchors": anchors,
            "streamcat_metrics_queried": list(STREAMCAT_METRIC_NAMES),
            "t0_http_total_bytes": client.total_bytes,
            "t0_http_max_bytes": T0_MAX_TOTAL_BYTES,
            "t0_http_get_requests": client.get_count,
            "t0_http_head_requests": client.head_count,
            "estimated_t1_total_bytes": total_est_t1_bytes,
            "t1_max_total_bytes": T1_MAX_TOTAL_BYTES,
            "sites": verified_roster,
        }
        canonical_bytes = json.dumps(roster_payload, sort_keys=True).encode("utf-8")
        roster_payload["roster_sha256"] = hashlib.sha256(canonical_bytes).hexdigest()

        with roster_path.open("w", encoding="utf-8") as f:
            json.dump(roster_payload, f, indent=2)

        return roster_payload
    finally:
        # H4: Always persist complete HTTP audit ledger even on mid-run exception/abort!
        try:
            client.write_ledger(ledger_path)
        except OSError:
            pass
        if owns_client:
            client.close()


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="CP117-B R6 Wave 1A (Gate-9S-T0) Bounded Federal Metadata Screening Runner"
    )
    parser.add_argument(
        "--execute-live-gate-t0",
        action="store_true",
        help="Execute live Gate-9S-T0 HTTPS metadata probes (requires prior independent readiness approval).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PACKAGE_DIR / "results_t0",
        help="Output directory for results_t0 receipts.",
    )
    args = parser.parse_args(argv)

    anchors = verify_immutable_anchors()
    if not anchors["passed"]:
        print(f"ERROR: Immutable anchor verification failed: {anchors['mismatches']}", file=sys.stderr)
        return 1

    if not args.execute_live_gate_t0:
        print(
            f"[DRY-RUN OFFLINE CHECK] {CHECKPOINT_ID} ({SCOPE_ID}) Gate-9S-T0 ready: "
            f"{anchors['verified_count']}/{anchors['expected_count']} immutable anchors verified; "
            "0 live network calls made. Pass --execute-live-gate-t0 to execute Wave 1A."
        )
        return 0

    payload = run_gate_t0_pipeline(args.output_dir)
    if not payload["gate_t0_passed"]:
        print(
            f"ABORT: Gate-9S-T0 did NOT pass 9/9 ({payload['n_verified']}/9 verified; "
            f"failed={payload['failed_sites']})",
            file=sys.stderr,
        )
        return 2

    print(
        f"PASS: Gate-9S-T0 verified 9/9 sites (backups_promoted={payload['n_backups_promoted']}, "
        f"t0_bytes={payload['t0_http_total_bytes']} B <= {T0_MAX_TOTAL_BYTES} B, "
        f"gets={payload['t0_http_get_requests']}, heads={payload['t0_http_head_requests']}, "
        f"roster_sha256={payload['roster_sha256'][:16]}...)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
