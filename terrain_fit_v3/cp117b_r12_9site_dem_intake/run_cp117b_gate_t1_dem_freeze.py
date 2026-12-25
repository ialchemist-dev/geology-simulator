#!/usr/bin/env python3
"""
CP117-B R9 (BENCH-9SITE-V1) — Wave 1B (`Gate-9S-T1`) Bounded Public DEM Acquisition & Freeze Runner.

DEFAULT MODE (`--dry-run-check`): 100% OFFLINE & READ-ONLY (0 network calls, 0 file writes).
LIVE EXECUTION REQUIRES: `--execute-live-gate-t1` AFTER Gate-9S-T0 passes 9/9 AND readiness approval!

Preserves R1–R7 security/budget/closure invariants & compact lossless CP117-A R2 L291 NPZ schema
while implementing deterministic CP117-A R2 Table 2.3 T1-failure -> preregistered S_k-B promotion:
  - When a PRIMARY site S_k fails Gate-9S-T1 hard closure, 13/13 Gate C1, or <= 3.00 MiB NPZ:
    unlinks any unverified primary .npz, logs `t1_primary_failure_receipt`, runs strict T0
    KS-1..KS-7 screening on the single preregistered backup S_k-B using a separate strict
    `stage="T0"` `BoundedFederalHttpClient` (persisted in `t1_backup_t0_http_ledger.json`),
    and ONLY if S_k-B passes all KS-1..KS-7 acquires & verifies S_k-B under the exact same T1
    client (charging primary + backup T1 wire bytes honestly against 80 MB/site & 640 MB total).
  - Never promotes a second backup if the failing site was already promoted at T0.
  - Never swallows `HttpGuardError` or `HttpBudgetExceededError` (immediate hard abort).
  - Evaluates all 9 sites before deciding PASS (9/9 full 13/13 Gate C1 -> 0o444 freeze) vs
    HOLD (`HOLD_GATE_C1_FAIL`, exit code 3, diagnostic `t1_failure_report.json`, NO 0o444 freeze).

Closes CP117-B R1 audit blockers H3, H4, and H6:
  - H3: `_acquire_site_dem_once` NEVER catches `HttpBudgetExceededError` or `HttpGuardError`
        to trigger fallback; live per-chunk wire bytes charged on aborted Path A streams always
        count permanently against the 80 MB/site and 640 MB aggregate caps.
  - H4: `t1_http_ledger.json` is written unconditionally inside `finally:` even on mid-run abort.
  - H6: Enforces FULL `13/13` (`12/12` R2 `Gate C1` + `outer_2px_border_zero_touch`) closure
        across ALL 9/9 sites (returning non-zero exit code 3 + `HOLD_GATE_C1_FAIL` if any single
        `Gate C1` check fails — NEVER exiting 0 / printing PASS on partial Gate C1 failure!);
        includes `manifest_9site_frozen.json` and `cp117b_9site_summary.csv` inside the verified
        `<= 30 MiB` total persistent archive cap.
"""

from __future__ import annotations

import argparse
import atexit
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

# Configure writable ephemeral MPLCONFIGDIR BEFORE importing matplotlib (0 /tmp leftovers!)
_cur_mpl = os.environ.get("MPLCONFIGDIR")
if not _cur_mpl or not os.access(_cur_mpl, os.W_OK):
    _ephemeral_mpl = tempfile.mkdtemp(prefix="cp117b_mpl_")
    os.environ["MPLCONFIGDIR"] = _ephemeral_mpl
    atexit.register(shutil.rmtree, _ephemeral_mpl, True)

import matplotlib
matplotlib.use("Agg")
from matplotlib.colors import LightSource
import matplotlib.pyplot as plt

from cp117b_gis_core import (
    BoundedFederalHttpClient,
    Cp117bError,
    HttpBudgetExceededError,
    HttpGuardError,
    HttpRangeCogReader,
    WatershedClosureError,
    build_ic400_and_ic_bc,
    compute_morphometric_summary,
    delineate_closed_watershed,
    extract_m_sub_match,
    fetch_and_resample_imageserver_utm25m,
    intersecting_1deg_tile_keys,
    mosaic_and_resample_cogs_to_utm25m,
    utm_bounds_to_geo_bbox,
)
from cp117b_site_roster_config import (
    CHECKPOINT_ID,
    PACKAGE_DIR,
    SCOPE_ID,
    T0_MAX_BYTES_PER_SITE,
    T0_MAX_GETS_PER_SITE,
    T0_MAX_GETS_TOTAL,
    T0_MAX_HEADS_TOTAL,
    T0_MAX_TOTAL_BYTES,
    T1_MAX_BYTES_PER_SITE,
    T1_MAX_FROZEN_ARCHIVE_BYTES,
    T1_MAX_OVERVIEW_PNG_BYTES,
    T1_MAX_SITE_NPZ_BYTES,
    T1_MAX_TOTAL_BYTES,
    TARGET_DX_M,
    get_site_by_id,
    resolve_phase3_path,
    sha256_file,
    verify_immutable_anchors,
)
from run_cp117b_gate_t0_metadata import (
    collect_candidate_evidence,
    evaluate_kill_switches,
)


# ==============================================================================
# 1. FROZEN T0 ROSTER LOADER & INTEGRITY VALIDATOR
# ==============================================================================

def load_and_verify_t0_roster(roster_path: Path) -> Dict[str, Any]:
    """Load `t0_verified_9site_roster.json` and verify cryptographic hash + 9/9 pass."""
    if not roster_path.is_file():
        raise Cp117bError("T0_ROSTER_MISSING", f"Frozen Gate-9S-T0 roster not found: {roster_path}")
    with roster_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    claimed_sha = str(data.get("roster_sha256") or "")
    check_copy = dict(data)
    check_copy.pop("roster_sha256", None)
    computed_sha = hashlib.sha256(json.dumps(check_copy, sort_keys=True).encode("utf-8")).hexdigest()
    if claimed_sha != computed_sha:
        raise Cp117bError(
            "T0_ROSTER_SHA_MISMATCH",
            f"Roster SHA-256 mismatch: file={claimed_sha[:16]} vs computed={computed_sha[:16]}",
        )
    if not bool(data.get("gate_t0_passed")) or int(data.get("n_verified", 0)) != 9 or len(data.get("sites", [])) != 9:
        raise Cp117bError(
            "T0_GATE_NOT_PASSED_9_OF_9",
            f"Gate-9S-T0 did not pass 9/9 (passed={data.get('gate_t0_passed')}, n={data.get('n_verified')})",
        )
    return data


# ==============================================================================
# 2. 3x3 GROUND-TRUTH 9-SITE DEM OVERVIEW PNG RENDERER (<= 4.0 MiB)
# ==============================================================================

def render_9site_overview_png(
    site_cards: Sequence[Mapping[str, Any]],
    out_png_path: Path,
    *,
    title: str = "BENCH-9SITE-V1 (CP117-B R9) — Frozen 9-Site Real-Terrain Ground-Truth DEMs (25 m UTM)",
) -> Dict[str, Any]:
    """Render crisp 3x3 Ground-Truth 9-Site DEM overview PNG (fixed S1..S9 order, <= 4 MiB)."""
    if len(site_cards) != 9:
        raise Cp117bError("OVERVIEW_REQUIRES_9_SITES", f"Expected 9 site cards, got {len(site_cards)}")

    fig, axes = plt.subplots(3, 3, figsize=(15.0, 12.6), dpi=135)
    fig.patch.set_facecolor("white")
    ls = LightSource(azdeg=315, altdeg=42)

    for idx, card in enumerate(site_cards):
        ax = axes[idx // 3, idx % 3]
        obs = np.asarray(card["obsH_25m"], dtype=np.float64)
        m_basin = np.asarray(card["M_BASIN"], dtype=bool)
        sub_labels = np.asarray(card["M_SUB_MATCH_LABELS"], dtype=np.int8)
        outlet_rc = card["outlet_rc"]
        dx_m = float(card.get("dx_m", TARGET_DX_M))
        ny, nx = obs.shape
        ext_km = [0.0, (nx * dx_m) / 1000.0, 0.0, (ny * dx_m) / 1000.0]

        z_lo = float(np.min(obs[m_basin])) if np.any(m_basin) else float(np.nanmin(obs))
        z_hi = float(np.max(obs[m_basin])) if np.any(m_basin) else float(np.nanmax(obs))
        if z_hi <= z_lo:
            z_hi = z_lo + 1.0

        rgb = ls.shade(
            obs,
            cmap=plt.get_cmap("terrain"),
            vert_exag=1.5,
            blend_mode="soft",
            vmin=z_lo,
            vmax=z_hi,
        )
        ax.imshow(rgb, origin="lower", extent=ext_km, aspect="equal", interpolation="nearest")

        ax.contour(
            m_basin.astype(np.float64),
            levels=[0.5],
            colors=["#111111"],
            linewidths=[1.4],
            linestyles=["--"],
            origin="lower",
            extent=ext_km,
        )

        sub_colors = ["#00E5FF", "#FFD600", "#FF4081"]
        max_lbl = int(np.max(sub_labels)) if sub_labels.size else 0
        for sid_sub in range(1, max_lbl + 1):
            sm = (sub_labels == sid_sub).astype(np.float64)
            if np.any(sm > 0.5):
                ax.contour(
                    sm,
                    levels=[0.5],
                    colors=[sub_colors[(sid_sub - 1) % len(sub_colors)]],
                    linewidths=[1.3],
                    linestyles=["-"],
                    origin="lower",
                    extent=ext_km,
                )

        out_x = (float(outlet_rc[1]) + 0.5) * dx_m / 1000.0
        out_y = (float(outlet_rc[0]) + 0.5) * dx_m / 1000.0
        ax.plot(out_x, out_y, marker="*", color="#D50000", markersize=8.5, markeredgecolor="white", markeredgewidth=0.7)

        split_tag = str(card.get("split_group", ""))
        src_tag = str(card.get("source_badge", ""))
        c1_ok = bool(card.get("gate_c1_all_passed", True))
        badge_bg = "#C62828" if not c1_ok else ("#1565C0" if "DEV" in split_tag else "#2E7D32")
        c1_str = "C1-PASS" if c1_ok else "C1-HOLD"
        header = (
            f"{card['site_id']} ({split_tag}): {card['short_name']}\n"
            f"A={card['area_km2']:.1f} km² | R={card['relief_m']:.0f} m | "
            f"s50={card['slope_q50']:.2f} | sub={card['n_sub_match']} | {src_tag}"
        )
        ax.set_title(header, fontsize=8.0, fontweight="bold", pad=4.0)
        ax.text(
            0.02,
            0.97,
            f"{split_tag} | {src_tag} | {c1_str}",
            transform=ax.transAxes,
            fontsize=6.6,
            fontweight="bold",
            color="white",
            va="top",
            ha="left",
            bbox={"boxstyle": "round,pad=0.22", "facecolor": badge_bg, "edgecolor": "none", "alpha": 0.88},
        )
        ax.set_xlabel("Easting rel. (km)", fontsize=7.5)
        ax.set_ylabel("Northing rel. (km)", fontsize=7.5)
        ax.tick_params(labelsize=7.0)
        ax.text(
            0.98,
            0.03,
            f"z:[{z_lo:.0f}, {z_hi:.0f}] m",
            transform=ax.transAxes,
            fontsize=6.8,
            color="#111111",
            va="bottom",
            ha="right",
            bbox={"boxstyle": "round,pad=0.2", "facecolor": "white", "edgecolor": "#555555", "alpha": 0.85},
        )

    fig.suptitle(title, fontsize=12.5, fontweight="bold", y=0.985)
    fig.text(
        0.5,
        0.008,
        "Dashed black = M_BASIN closed boundary | Solid cyan/gold/magenta = M_SUB_MATCH ([3, 10] km²) | Red star = locked outlet",
        ha="center",
        va="bottom",
        fontsize=8.8,
        color="#333333",
    )
    fig.subplots_adjust(left=0.05, right=0.98, top=0.92, bottom=0.05, wspace=0.24, hspace=0.34)
    out_png_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png_path, dpi=135, bbox_inches=None)
    plt.close(fig)

    png_sha, png_bytes = sha256_file(out_png_path)
    if png_bytes > T1_MAX_OVERVIEW_PNG_BYTES:
        raise Cp117bError(
            "OVERVIEW_PNG_EXCEEDS_4MIB",
            f"Overview PNG size {png_bytes} B > cap {T1_MAX_OVERVIEW_PNG_BYTES} B",
        )
    return {"path": str(out_png_path), "bytes": png_bytes, "sha256": png_sha}


# ==============================================================================
# 3. SINGLE-SITE ACQUISITION, PACKAGING & FULL GATE C1 AUDIT
# ==============================================================================

def _package_site_npz(
    out_npz_path: Path,
    *,
    obsH_25m: np.ndarray,
    ic_bundle: Mapping[str, Any],
    delin: Mapping[str, Any],
    sub_match: Mapping[str, Any],
    utm_bounds: Mapping[str, float],
    utm_zone: int,
    horizontal_crs: str,
    vertical_datum: str,
    dx_m: float = TARGET_DX_M,
) -> Tuple[str, int]:
    """Write compact lossless CP117-A R2 L291 frozen site NPZ (obsH_25m + IC_BC + int32 A_d8_cells)."""
    out_npz_path.parent.mkdir(parents=True, exist_ok=True)
    bounds_arr = np.asarray(
        [utm_bounds["E_min"], utm_bounds["E_max"], utm_bounds["N_min"], utm_bounds["N_max"]],
        dtype=np.float64,
    )
    cell_area_m2 = float(dx_m) * float(dx_m)
    a_m2 = np.asarray(delin["A_d8_m2"], dtype=np.float64)
    a_cells_f = np.rint(a_m2 / cell_area_m2)
    max_cell_err_m2 = float(np.max(np.abs(a_cells_f * cell_area_m2 - a_m2))) if a_m2.size else 0.0
    if max_cell_err_m2 > 1.0e-6 or (a_cells_f.size and (float(np.min(a_cells_f)) < 0.0 or float(np.max(a_cells_f)) >= 2**31)):
        raise Cp117bError(
            "A_D8_CELLS_LOSSLESS_CHECK_FAILED",
            f"A_d8_m2 cannot be represented losslessly in int32 (max_err_m2={max_cell_err_m2})",
        )
    a_d8_cells = np.ascontiguousarray(a_cells_f, dtype=np.int32)

    np.savez_compressed(
        out_npz_path,
        obsH_25m=np.ascontiguousarray(obsH_25m, dtype=np.float64),
        IC_BC=np.ascontiguousarray(ic_bundle["IC_BC"], dtype=np.float64),
        A_d8_cells=a_d8_cells,
        M_BASIN=np.ascontiguousarray(delin["M_BASIN"], dtype=bool),
        M_SUB_MATCH_UNION=np.ascontiguousarray(sub_match["union_mask"], dtype=bool),
        M_SUB_MATCH_LABELS=np.ascontiguousarray(sub_match["labels"], dtype=np.int8),
        M_SUB_MATCH_OUTLETS_RC=np.ascontiguousarray(sub_match["outlets_rc"], dtype=np.int64),
        OBS_DD_CH=np.ascontiguousarray(delin["OBS_DD_CH"], dtype=bool),
        OBS_MAIN_CH=np.ascontiguousarray(delin["OBS_MAIN_CH"], dtype=bool),
        outlet_rc=np.asarray(delin["outlet_rc"], dtype=np.int64),
        z_outlet_m=np.asarray([delin["z_outlet_m"]], dtype=np.float64),
        roi_utm_bounds=bounds_arr,
        grid_dx_m=np.asarray([dx_m], dtype=np.float64),
        utm_zone=np.asarray([int(utm_zone)], dtype=np.int64),
        horizontal_crs=np.asarray(horizontal_crs),
        vertical_datum=np.asarray(vertical_datum),
        grid_origin=np.asarray("lower"),
    )
    npz_sha, npz_bytes = sha256_file(out_npz_path)
    if npz_bytes > T1_MAX_SITE_NPZ_BYTES:
        try:
            out_npz_path.unlink()
        except OSError:
            pass
        raise Cp117bError(
            "SITE_NPZ_EXCEEDS_3MIB",
            f"{out_npz_path.name} is {npz_bytes} B > cap {T1_MAX_SITE_NPZ_BYTES} B",
        )
    return npz_sha, npz_bytes


def freeze_s1_offline(site_rec: Mapping[str, Any], frozen_dems_dir: Path) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Package S1 Elder Creek strictly offline from frozen att105d2 (0 network bytes)."""
    src_npz_path = resolve_phase3_path(
        "v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_obsH_25m_frozen.npz"
    )
    with np.load(src_npz_path, allow_pickle=False) as z:
        obsH = np.ascontiguousarray(z["obsH_25m"], dtype=np.float64)
        m_basin_ref = np.ascontiguousarray(z["M_BASIN"], dtype=bool)
        outlet_rc_ref = tuple(int(v) for v in z["outlet_rc"].tolist())
        b = [float(v) for v in z["roi_utm_bounds"].tolist()]
        utm_bounds = {"E_min": b[0], "E_max": b[1], "N_min": b[2], "N_max": b[3]}
        dx_m = float(z["grid_dx_m"].ravel()[0])
        h_crs = str(z["horizontal_crs"])
        v_datum = str(z["vertical_datum"])

    ev = site_rec["evidence"]
    delin = delineate_closed_watershed(
        obsH,
        utm_bounds,
        float(ev["outlet_utm_e_m"]),
        float(ev["outlet_utm_n_m"]),
        float(ev["area_pub_km2"]),
        dx_m=dx_m,
    )
    if delin["outlet_rc"] != outlet_rc_ref or not np.array_equal(delin["M_BASIN"], m_basin_ref):
        raise WatershedClosureError(
            "S1_ATT105D2_PARITY_MISMATCH",
            f"S1 recomputed outlet {delin['outlet_rc']} / M_BASIN differed from frozen att105d2 {outlet_rc_ref}",
        )

    sub_match = extract_m_sub_match(obsH, delin["M_BASIN"], delin["d8"], dx_m=dx_m, donors=delin["donors"])
    ic_bundle = build_ic400_and_ic_bc(obsH, dx_m=dx_m)
    morph = compute_morphometric_summary(obsH, delin["d8"], delin["M_BASIN"], sub_match, ic_bundle["IC400"], dx_m=dx_m)

    out_npz = frozen_dems_dir / f"S1_{site_rec['slug']}_25m_frozen.npz"
    npz_sha, npz_bytes = _package_site_npz(
        out_npz,
        obsH_25m=obsH,
        ic_bundle=ic_bundle,
        delin=delin,
        sub_match=sub_match,
        utm_bounds=utm_bounds,
        utm_zone=int(ev["utm_zone"]),
        horizontal_crs=h_crs,
        vertical_datum=v_datum,
        dx_m=dx_m,
    )

    manifest_entry = {
        "site_id": "S1",
        "candidate_id": site_rec["candidate_id"],
        "name": site_rec["name"],
        "split": site_rec["split"],
        "split_group": site_rec["split_group"],
        "promoted_backup": False,
        "promoted_at_stage": "NONE",
        "backup_promotion_reason": None,
        "acquisition_path": "ARCHIVED_OFFLINE_ATT105D2",
        "path_a_fallback_reason": None,
        "http_bytes_fetched": 0,
        "npz_filename": out_npz.name,
        "npz_bytes": npz_bytes,
        "npz_sha256": npz_sha,
        "grid_shape_ny_nx": [int(obsH.shape[0]), int(obsH.shape[1])],
        "utm_bounds": utm_bounds,
        "utm_zone": int(ev["utm_zone"]),
        "horizontal_crs": h_crs,
        "vertical_datum": v_datum,
        "outlet_rc": list(delin["outlet_rc"]),
        "z_outlet_m": float(delin["z_outlet_m"]),
        "closure_metrics": delin["metrics"],
        "gate_c1_checks": delin["gate_c1_checks"],
        "gate_c1_failed_checks": delin["gate_c1_failed_checks"],
        "gate_c1_all_passed": bool(delin["gate_c1_all_passed"]),
        "morphometry": morph,
        "prelocked_priors": site_rec["kill_switches"]["prelocked_priors"],
    }
    card = {
        "site_id": "S1",
        "short_name": "Elder Creek, CA",
        "split_group": site_rec["split_group"],
        "source_badge": "Archived",
        "gate_c1_all_passed": bool(delin["gate_c1_all_passed"]),
        "obsH_25m": obsH,
        "M_BASIN": delin["M_BASIN"],
        "M_SUB_MATCH_LABELS": sub_match["labels"],
        "outlet_rc": delin["outlet_rc"],
        "dx_m": dx_m,
        "area_km2": delin["metrics"]["area_delin_km2"],
        "relief_m": morph["M_BASIN"]["R_basin_m"],
        "slope_q50": morph["M_BASIN"]["slope_q50"],
        "n_sub_match": sub_match["n_subcatchments"],
    }
    return manifest_entry, card


def _acquire_site_dem_once(
    http_client: BoundedFederalHttpClient,
    site_rec: Mapping[str, Any],
    utm_bounds: Mapping[str, float],
    tmp_dir: Path,
) -> Tuple[Dict[str, Any], Optional[str]]:
    """Try Path A (HTTP-Range COG streamer); on non-security/non-budget failure ONLY, run Path B (H3)."""
    sid = str(site_rec["site_id"])
    ev = site_rec["evidence"]
    utm_zone = int(ev["utm_zone"])
    path_a_err: Optional[str] = None

    lon_min, lat_min, lon_max, lat_max = utm_bounds_to_geo_bbox(utm_bounds, utm_zone)
    needed_tiles = intersecting_1deg_tile_keys(lon_min, lat_min, lon_max, lat_max)
    url_by_key = {str(t["tile_key"]): str(t["url"]) for t in ev.get("cog_tiles", []) if t.get("url")}

    if bool(ev.get("path_a_range_ready", False)):
        try:
            cog_readers: List[Tuple[str, HttpRangeCogReader]] = []
            for t in needed_tiles:
                tkey = t["tile_key"]
                url = url_by_key.get(tkey, t["canonical_url"])
                cog_readers.append((tkey, HttpRangeCogReader(http_client, url, site_id=sid)))
            dem_res = mosaic_and_resample_cogs_to_utm25m(cog_readers, utm_bounds, utm_zone, dx_m=TARGET_DX_M)
            if int(dem_res["n_nodata_roi"]) == 0:
                return dem_res, None
            path_a_err = f"Path A produced {dem_res['n_nodata_roi']} NoData pixels in ROI"
        except (HttpBudgetExceededError, HttpGuardError):
            # H3: NEVER swallow budget or security guard violations to fall back to Path B!
            raise
        except Exception as exc:
            path_a_err = f"{type(exc).__name__}: {exc}"
    else:
        path_a_err = "Gate-9S-T0 reported Path A COG/Range unavailable"

    dem_res_b = fetch_and_resample_imageserver_utm25m(
        http_client, sid, utm_bounds, utm_zone, tmp_dir, dx_m=TARGET_DX_M
    )
    return dem_res_b, path_a_err


def acquire_and_freeze_remote_site(
    http_client: BoundedFederalHttpClient,
    site_rec: Mapping[str, Any],
    frozen_dems_dir: Path,
    tmp_dir: Path,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Acquire S2..S9 via Path A (or Path B fallback), verify closure (auto-expanding collar once), and freeze."""
    sid = str(site_rec["site_id"])
    ev = site_rec["evidence"]
    utm_zone = int(ev["utm_zone"])
    utm_bounds = dict(ev["utm_bounds_750m"])
    bytes_before = http_client.site_bytes.get(sid, 0)

    dem_res, path_a_err = _acquire_site_dem_once(http_client, site_rec, utm_bounds, tmp_dir)
    if int(dem_res["n_nodata_roi"]) > 0:
        raise WatershedClosureError(
            "SITE_ROI_NODATA",
            f"{sid} has {dem_res['n_nodata_roi']} NoData pixels after {dem_res['acquisition_path']}",
        )

    delin = delineate_closed_watershed(
        dem_res["obsH_25m"],
        utm_bounds,
        float(ev["outlet_utm_e_m"]),
        float(ev["outlet_utm_n_m"]),
        float(ev["area_pub_km2"]),
        dx_m=TARGET_DX_M,
    )

    collar_expanded = False
    if delin["metrics"]["outer_2px_border_touches"] > 0 or delin["metrics"]["tight_edges"]:
        expand_m = 750.0
        tight = set(delin["metrics"]["tight_edges"]) or {"west", "east", "south", "north"}
        if "west" in tight:
            utm_bounds["E_min"] -= expand_m
        if "east" in tight:
            utm_bounds["E_max"] += expand_m
        if "south" in tight:
            utm_bounds["N_min"] -= expand_m
        if "north" in tight:
            utm_bounds["N_max"] += expand_m
        collar_expanded = True
        dem_res, path_a_err = _acquire_site_dem_once(http_client, site_rec, utm_bounds, tmp_dir)
        if int(dem_res["n_nodata_roi"]) > 0:
            raise WatershedClosureError("SITE_ROI_NODATA_AFTER_EXPAND", f"{sid} NoData > 0 after collar expand")
        delin = delineate_closed_watershed(
            dem_res["obsH_25m"],
            utm_bounds,
            float(ev["outlet_utm_e_m"]),
            float(ev["outlet_utm_n_m"]),
            float(ev["area_pub_km2"]),
            dx_m=TARGET_DX_M,
        )

    if not delin["hard_intake_closure_passed"]:
        raise WatershedClosureError(
            "SITE_WATERSHED_CLOSURE_FAILED",
            f"{sid} failed hard closure: {delin['metrics']}",
        )

    obsH = dem_res["obsH_25m"]
    sub_match = extract_m_sub_match(obsH, delin["M_BASIN"], delin["d8"], dx_m=TARGET_DX_M, donors=delin["donors"])
    ic_bundle = build_ic400_and_ic_bc(obsH, dx_m=TARGET_DX_M)
    morph = compute_morphometric_summary(obsH, delin["d8"], delin["M_BASIN"], sub_match, ic_bundle["IC400"], dx_m=TARGET_DX_M)

    out_npz = frozen_dems_dir / f"{sid}_{site_rec['slug']}_25m_frozen.npz"
    npz_sha, npz_bytes = _package_site_npz(
        out_npz,
        obsH_25m=obsH,
        ic_bundle=ic_bundle,
        delin=delin,
        sub_match=sub_match,
        utm_bounds=utm_bounds,
        utm_zone=utm_zone,
        horizontal_crs=str(dem_res["horizontal_crs"]),
        vertical_datum=str(dem_res["vertical_datum"]),
        dx_m=TARGET_DX_M,
    )
    bytes_fetched = http_client.site_bytes.get(sid, 0) - bytes_before
    src_badge = "Path A" if dem_res["acquisition_path"] == "PATH_A_COG_HTTP_RANGE" else "Path B"

    promoted_at_t0 = bool(site_rec.get("promoted_backup", False))
    manifest_entry = {
        "site_id": sid,
        "candidate_id": site_rec["candidate_id"],
        "name": site_rec["name"],
        "split": site_rec["split"],
        "split_group": site_rec["split_group"],
        "promoted_backup": promoted_at_t0,
        "promoted_at_stage": ("T0" if promoted_at_t0 else "NONE"),
        "backup_promotion_reason": site_rec.get("backup_promotion_reason"),
        "acquisition_path": dem_res["acquisition_path"],
        "path_a_fallback_reason": path_a_err,
        "collar_auto_expanded": collar_expanded,
        "http_bytes_fetched": int(bytes_fetched),
        "npz_filename": out_npz.name,
        "npz_bytes": npz_bytes,
        "npz_sha256": npz_sha,
        "grid_shape_ny_nx": [int(obsH.shape[0]), int(obsH.shape[1])],
        "utm_bounds": utm_bounds,
        "utm_zone": utm_zone,
        "horizontal_crs": str(dem_res["horizontal_crs"]),
        "vertical_datum": str(dem_res["vertical_datum"]),
        "utm_areal_distortion_pct": float(dem_res.get("utm_areal_distortion_pct", 0.0)),
        "outlet_rc": list(delin["outlet_rc"]),
        "z_outlet_m": float(delin["z_outlet_m"]),
        "closure_metrics": delin["metrics"],
        "gate_c1_checks": delin["gate_c1_checks"],
        "gate_c1_failed_checks": delin["gate_c1_failed_checks"],
        "gate_c1_all_passed": bool(delin["gate_c1_all_passed"]),
        "morphometry": morph,
        "prelocked_priors": site_rec["kill_switches"]["prelocked_priors"],
    }
    short_nm = f"{site_rec['name'].split(',')[0][:22]}, {site_rec['state']}"
    card = {
        "site_id": sid,
        "short_name": short_nm,
        "split_group": site_rec["split_group"],
        "source_badge": src_badge,
        "gate_c1_all_passed": bool(delin["gate_c1_all_passed"]),
        "obsH_25m": obsH,
        "M_BASIN": delin["M_BASIN"],
        "M_SUB_MATCH_LABELS": sub_match["labels"],
        "outlet_rc": delin["outlet_rc"],
        "dx_m": TARGET_DX_M,
        "area_km2": delin["metrics"]["area_delin_km2"],
        "relief_m": morph["M_BASIN"]["R_basin_m"],
        "slope_q50": morph["M_BASIN"]["slope_q50"],
        "n_sub_match": sub_match["n_subcatchments"],
    }
    return manifest_entry, card


# ==============================================================================
# 4. FULL GATE-9S-T1 PIPELINE, DETERMINISTIC T1->S_k-B PROMOTION, LEDGERS & 0444 FREEZE
# ==============================================================================

def _unlink_if_exists(path: Path) -> bool:
    """Unlink an unverified/failed artifact if present; return True if removed."""
    try:
        if path.exists() or path.is_symlink():
            path.unlink()
            return True
    except OSError:
        pass
    return False


def _is_already_promoted_backup(site_rec: Mapping[str, Any]) -> bool:
    """Return True if site_rec was already promoted to backup S_k-B at Gate-9S-T0."""
    return (
        bool(site_rec.get("promoted_backup", False))
        or str(site_rec.get("selected_role", "")).upper() == "BACKUP_PROMOTED"
        or str(site_rec.get("candidate_id", "")).endswith("-B")
    )


def _safe_collect_t1_backup_t0(
    t0_client: BoundedFederalHttpClient,
    bkp_cid: str,
    backup_spec: Mapping[str, Any],
    *,
    runtime_cache: Dict[str, Any],
    collector: Optional[Callable[[BoundedFederalHttpClient, str, Mapping[str, Any]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Run strict T0 metadata screening on backup S_k-B; re-raise HttpGuardError/HttpBudgetExceededError."""
    if t0_client.stage != "T0":
        raise HttpGuardError(
            "T1_BACKUP_T0_CLIENT_WRONG_STAGE",
            f"Backup T0 screening requires stage='T0' client, got {t0_client.stage!r}",
        )
    try:
        if collector is not None:
            return collector(t0_client, bkp_cid, backup_spec)
        return collect_candidate_evidence(t0_client, bkp_cid, backup_spec, runtime_cache=runtime_cache)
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


def run_gate_t1_pipeline(
    t0_roster_path: Path,
    output_dir: Path,
    *,
    http_client: Optional[BoundedFederalHttpClient] = None,
    backup_t0_client: Optional[BoundedFederalHttpClient] = None,
    backup_t0_collector: Optional[Callable[[BoundedFederalHttpClient, str, Mapping[str, Any]], Dict[str, Any]]] = None,
    freeze_chmod_0444: bool = True,
    max_archive_bytes: int = T1_MAX_FROZEN_ARCHIVE_BYTES,
) -> Dict[str, Any]:
    """Execute Gate-9S-T1 DEM acquisition & freeze across all 9 T0-verified sites (H3/H4/H6/R8)."""
    anchors = verify_immutable_anchors()
    if not anchors["passed"]:
        raise Cp117bError("ANCHOR_VERIFICATION_FAILED", "; ".join(anchors["mismatches"]))

    roster = load_and_verify_t0_roster(t0_roster_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    frozen_dems_dir = output_dir / "frozen_dems"
    tmp_dir = output_dir / "_tmp_transient_tif"
    ledger_path = output_dir / "t1_http_ledger.json"
    backup_t0_ledger_path = output_dir / "t1_backup_t0_http_ledger.json"
    frozen_dems_dir.mkdir(parents=True, exist_ok=True)

    owns_client = http_client is None
    client = http_client or BoundedFederalHttpClient(
        stage="T1",
        max_total_bytes=T1_MAX_TOTAL_BYTES,
        max_bytes_per_site=T1_MAX_BYTES_PER_SITE,
    )
    if backup_t0_client is not None and backup_t0_client.stage != "T0":
        raise HttpGuardError(
            "T1_BACKUP_T0_CLIENT_WRONG_STAGE",
            f"backup_t0_client must have stage='T0', got {backup_t0_client.stage!r}",
        )
    owns_bkp_t0_client = backup_t0_client is None
    active_bkp_t0_client: Optional[BoundedFederalHttpClient] = backup_t0_client
    backup_t0_used = False
    backup_t0_cache: Dict[str, Any] = {}

    def _parse_strict_nonneg_int_roster_counter(key: str) -> int:
        if key not in roster:
            raise Cp117bError(
                "T0_ROSTER_BUDGET_METADATA_INVALID",
                f"Frozen T0 roster missing required cumulative budget counter {key!r}",
            )
        val = roster[key]
        if val is None or isinstance(val, bool) or not isinstance(val, int) or val < 0:
            raise Cp117bError(
                "T0_ROSTER_BUDGET_METADATA_INVALID",
                f"Frozen T0 roster {key!r} must be a non-negative integer, got {val!r}",
            )
        return int(val)

    def _get_backup_t0_client() -> BoundedFederalHttpClient:
        nonlocal active_bkp_t0_client, backup_t0_used
        if active_bkp_t0_client is None:
            # R8-H1: Fail-closed cumulative Wave 1A + Wave 1B T0 byte, GET & HEAD caps!
            prior_t0_bytes = _parse_strict_nonneg_int_roster_counter("t0_http_total_bytes")
            prior_t0_gets = _parse_strict_nonneg_int_roster_counter("t0_http_get_requests")
            prior_t0_heads = _parse_strict_nonneg_int_roster_counter("t0_http_head_requests")
            rem_t0_bytes = T0_MAX_TOTAL_BYTES - prior_t0_bytes
            rem_t0_gets = T0_MAX_GETS_TOTAL - prior_t0_gets
            rem_t0_heads = T0_MAX_HEADS_TOTAL - prior_t0_heads
            if rem_t0_bytes <= 0:
                raise HttpBudgetExceededError(
                    "T0_CUMULATIVE_BUDGET_EXHAUSTED",
                    f"Prior Gate-9S-T0 bytes ({prior_t0_bytes} B) left <= 0 B under {T0_MAX_TOTAL_BYTES} B cap",
                )
            if rem_t0_gets <= 0:
                raise HttpBudgetExceededError(
                    "T0_CUMULATIVE_GET_BUDGET_EXHAUSTED",
                    f"Prior Gate-9S-T0 GETs ({prior_t0_gets}) left <= 0 GETs under {T0_MAX_GETS_TOTAL} cap",
                )
            if rem_t0_heads < 0:
                raise HttpBudgetExceededError(
                    "T0_CUMULATIVE_HEAD_BUDGET_EXHAUSTED",
                    f"Prior Gate-9S-T0 HEADs ({prior_t0_heads}) exceeded {T0_MAX_HEADS_TOTAL} cap",
                )
            active_bkp_t0_client = BoundedFederalHttpClient(
                stage="T0",
                max_total_bytes=rem_t0_bytes,
                max_bytes_per_site=T0_MAX_BYTES_PER_SITE,
                max_requests=rem_t0_gets,
                max_gets_per_site=T0_MAX_GETS_PER_SITE,
                max_head_requests=rem_t0_heads,
            )
        backup_t0_used = True
        return active_bkp_t0_client

    manifest_sites: List[Dict[str, Any]] = []
    cards: List[Dict[str, Any]] = []
    failed_sites: List[Dict[str, Any]] = []
    t1_primary_failure_receipts: List[Dict[str, Any]] = []

    try:
        for site_rec in roster["sites"]:
            sid = str(site_rec["site_id"])
            if sid == "S1":
                entry, card = freeze_s1_offline(site_rec, frozen_dems_dir)
                if bool(entry["gate_c1_all_passed"]):
                    manifest_sites.append(entry)
                    cards.append(card)
                else:
                    _unlink_if_exists(frozen_dems_dir / entry["npz_filename"])
                    failed_sites.append(
                        {
                            "site_id": sid,
                            "candidate_id": site_rec["candidate_id"],
                            "stage": "T1",
                            "failed_checks": list(entry.get("gate_c1_failed_checks", [])),
                            "reason": f"S1 failed Gate C1: {entry.get('gate_c1_failed_checks')}",
                        }
                    )
                continue

            # Evaluate primary (or T0-promoted backup) remote site S2..S9
            site_bytes_start = client.site_bytes.get(sid, 0)
            prim_npz_expected = frozen_dems_dir / f"{sid}_{site_rec['slug']}_25m_frozen.npz"
            prim_entry: Optional[Dict[str, Any]] = None
            prim_card: Optional[Dict[str, Any]] = None
            prim_fail_code: Optional[str] = None
            prim_fail_reason: Optional[str] = None
            prim_failed_checks: List[str] = []
            prim_closure_metrics: Optional[Dict[str, Any]] = None

            try:
                cand_entry, cand_card = acquire_and_freeze_remote_site(client, site_rec, frozen_dems_dir, tmp_dir)
                if bool(cand_entry["gate_c1_all_passed"]):
                    prim_entry, prim_card = cand_entry, cand_card
                else:
                    prim_fail_code = "GATE_C1_FAILED"
                    prim_failed_checks = list(cand_entry.get("gate_c1_failed_checks", []))
                    prim_closure_metrics = dict(cand_entry.get("closure_metrics", {}))
                    prim_fail_reason = f"Failed Gate C1 checks: {prim_failed_checks}"
                    _unlink_if_exists(frozen_dems_dir / cand_entry["npz_filename"])
            except (HttpGuardError, HttpBudgetExceededError):
                # H3/R8: Security or byte-budget violations ALWAYS abort immediately!
                _unlink_if_exists(prim_npz_expected)
                raise
            except Cp117bError as exc:
                _unlink_if_exists(prim_npz_expected)
                prim_fail_code = exc.code
                prim_fail_reason = str(exc)
                prim_failed_checks = [exc.code]

            if prim_entry is not None and prim_card is not None:
                manifest_sites.append(prim_entry)
                cards.append(prim_card)
                continue

            # Primary (or T0-promoted backup) failed Gate-9S-T1!
            prim_bytes_used = client.site_bytes.get(sid, 0) - site_bytes_start
            prim_unlinked = not prim_npz_expected.exists()
            primary_failure_receipt: Dict[str, Any] = {
                "site_id": sid,
                "candidate_id": str(site_rec["candidate_id"]),
                "name": str(site_rec["name"]),
                "was_already_t0_backup": _is_already_promoted_backup(site_rec),
                "failure_stage": "T1",
                "failure_code": prim_fail_code,
                "failure_reason": prim_fail_reason,
                "gate_c1_failed_checks": prim_failed_checks,
                "closure_metrics": prim_closure_metrics,
                "http_bytes_fetched": int(prim_bytes_used),
                "primary_npz_unlinked": prim_unlinked,
            }
            t1_primary_failure_receipts.append(primary_failure_receipt)

            roster_entry = get_site_by_id(sid)
            backup_spec = roster_entry.get("backup")

            # CP117-A R2 Table 2.3: Promote single preregistered backup S_k-B ONLY if failing site was PRIMARY!
            if _is_already_promoted_backup(site_rec) or backup_spec is None:
                failed_sites.append(
                    {
                        "site_id": sid,
                        "candidate_id": str(site_rec["candidate_id"]),
                        "failed_checks": prim_failed_checks,
                        "reason": (
                            f"T0-promoted backup {site_rec['candidate_id']} failed Gate-9S-T1 "
                            f"(no second backup permitted): {prim_fail_reason}"
                        ),
                        "t1_primary_failure_receipt": primary_failure_receipt,
                    }
                )
                continue

            # Step 1: Run strict Gate-9S-T0 KS-1..KS-7 screening on preregistered backup S_k-B using stage="T0" client!
            bkp_cid = str(backup_spec["candidate_id"])
            t0_c = _get_backup_t0_client()
            bkp_ev = _safe_collect_t1_backup_t0(
                t0_c, bkp_cid, backup_spec, runtime_cache=backup_t0_cache, collector=backup_t0_collector
            )
            bkp_ks = evaluate_kill_switches(backup_spec, bkp_ev)

            if not bool(bkp_ks["all_passed"]):
                failed_sites.append(
                    {
                        "site_id": sid,
                        "candidate_id": bkp_cid,
                        "failed_checks": list(bkp_ks["failed_kill_switches"]),
                        "reason": (
                            f"Primary {site_rec['candidate_id']} failed T1 ({prim_fail_reason}) AND "
                            f"preregistered backup {bkp_cid} failed T0 kill switches {bkp_ks['failed_kill_switches']}"
                        ),
                        "t1_primary_failure_receipt": primary_failure_receipt,
                        "t1_backup_t0_kill_switches": bkp_ks,
                    }
                )
                continue

            # Step 2: Backup S_k-B passed T0! Acquire & verify S_k-B under the EXACT SAME T1 client (same sid -> 80 MB/site cap)!
            bkp_slug = str(backup_spec.get("slug", roster_entry["slug"]))
            bkp_site_rec: Dict[str, Any] = {
                "site_id": sid,
                "slug": bkp_slug,
                "split": roster_entry["split"],
                "split_group": roster_entry["split_group"],
                "selected_role": "BACKUP_PROMOTED",
                "promoted_backup": True,
                "backup_promotion_reason": f"Primary {site_rec['candidate_id']} failed Gate-9S-T1 ({prim_fail_code}): {prim_fail_reason}",
                "candidate_id": bkp_cid,
                "name": str(backup_spec["name"]),
                "state": str(backup_spec["state"]),
                "province": str(backup_spec["province"]),
                "verification_status": "VERIFIED_GATE_9S_T1_BACKUP",
                "evidence": bkp_ev,
                "kill_switches": bkp_ks,
            }
            bkp_npz_expected = frozen_dems_dir / f"{sid}_{bkp_slug}_25m_frozen.npz"
            bkp_bytes_before = client.site_bytes.get(sid, 0)
            bkp_fail_reason: Optional[str] = None
            bkp_failed_checks: List[str] = []

            try:
                bkp_entry, bkp_card = acquire_and_freeze_remote_site(client, bkp_site_rec, frozen_dems_dir, tmp_dir)
                if bool(bkp_entry["gate_c1_all_passed"]):
                    bkp_bytes_used = client.site_bytes.get(sid, 0) - bkp_bytes_before
                    bkp_entry["promoted_backup"] = True
                    bkp_entry["promoted_at_stage"] = "T1"
                    bkp_entry["backup_promotion_reason"] = bkp_site_rec["backup_promotion_reason"]
                    bkp_entry["t1_primary_failure_receipt"] = primary_failure_receipt
                    bkp_entry["t1_backup_t0_kill_switches"] = bkp_ks
                    bkp_entry["t1_backup_outlet_meta"] = bkp_ev.get("outlet_meta")
                    bkp_entry["t1_backup_wesm_projects"] = bkp_ev.get("wesm_projects")
                    bkp_entry["http_bytes_fetched_primary_failed"] = int(prim_bytes_used)
                    bkp_entry["http_bytes_fetched_backup"] = int(bkp_bytes_used)
                    # Report honest total site wire bytes (primary failed + backup) matching client.site_bytes[sid]!
                    bkp_entry["http_bytes_fetched"] = int(client.site_bytes.get(sid, 0) - site_bytes_start)
                    manifest_sites.append(bkp_entry)
                    cards.append(bkp_card)
                    continue
                bkp_failed_checks = list(bkp_entry.get("gate_c1_failed_checks", []))
                bkp_fail_reason = f"Backup {bkp_cid} failed Gate C1 checks: {bkp_failed_checks}"
                _unlink_if_exists(frozen_dems_dir / bkp_entry["npz_filename"])
            except (HttpGuardError, HttpBudgetExceededError):
                _unlink_if_exists(bkp_npz_expected)
                raise
            except Cp117bError as exc:
                _unlink_if_exists(bkp_npz_expected)
                bkp_failed_checks = [exc.code]
                bkp_fail_reason = str(exc)

            failed_sites.append(
                {
                    "site_id": sid,
                    "candidate_id": bkp_cid,
                    "failed_checks": bkp_failed_checks,
                    "reason": (
                        f"Primary {site_rec['candidate_id']} failed T1 ({prim_fail_reason}) AND "
                        f"preregistered backup {bkp_cid} failed T1 ({bkp_fail_reason})"
                    ),
                    "t1_primary_failure_receipt": primary_failure_receipt,
                    "t1_backup_t0_kill_switches": bkp_ks,
                    "http_bytes_fetched_total_site": int(client.site_bytes.get(sid, 0) - site_bytes_start),
                }
            )
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)
        # H4/R8: Always persist complete T1 (and backup-T0 if used) HTTP audit ledgers even on mid-run abort!
        try:
            client.write_ledger(ledger_path)
        except OSError:
            pass
        if backup_t0_used and active_bkp_t0_client is not None:
            try:
                active_bkp_t0_client.write_ledger(backup_t0_ledger_path)
            except OSError:
                pass
        if owns_bkp_t0_client and active_bkp_t0_client is not None:
            active_bkp_t0_client.close()
        if owns_client:
            client.close()

    # Verify ZERO persisted .tif/.tiff files anywhere inside output_dir
    leftover_tifs = [
        str(p.relative_to(output_dir))
        for p in output_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in (".tif", ".tiff")
    ]
    if leftover_tifs:
        raise Cp117bError("PERSISTED_RAW_TIF_FOUND", f"Unlinked .tif invariant violated: {leftover_tifs}")

    ledger_sha, ledger_bytes = sha256_file(ledger_path)
    bkp_t0_ledger_info: Optional[Dict[str, Any]] = None
    bkp_t0_ledger_bytes = 0
    if backup_t0_used and backup_t0_ledger_path.is_file():
        bt0_sha, bt0_bytes = sha256_file(backup_t0_ledger_path)
        bkp_t0_ledger_bytes = bt0_bytes
        bkp_t0_ledger_info = {
            "filename": backup_t0_ledger_path.name,
            "bytes": bt0_bytes,
            "sha256": bt0_sha,
            "t0_http_total_bytes": int(active_bkp_t0_client.total_bytes if active_bkp_t0_client is not None else 0),
        }

    # H6/R8: Full 9/9 Gate C1 check BEFORE rendering 3x3 overview, writing PASS manifest, or chmod 0444!
    c1_failed_entries = list(failed_sites)
    for s in manifest_sites:
        if not bool(s["gate_c1_all_passed"]):
            c1_failed_entries.append(
                {"site_id": s["site_id"], "candidate_id": s["candidate_id"], "failed_checks": s.get("gate_c1_failed_checks", [])}
            )
    all_c1_passed = (len(manifest_sites) == 9) and (len(c1_failed_entries) == 0)

    if not all_c1_passed:
        failure_report_path = output_dir / "t1_failure_report.json"
        failure_report: Dict[str, Any] = {
            "schema_version": "cp117b-r9-gate-9s-t1-failure-report-v9",
            "scope_id": SCOPE_ID,
            "checkpoint_id": CHECKPOINT_ID,
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "t0_roster_sha256": roster["roster_sha256"],
            "immutable_anchors": anchors,
            "n_sites_frozen": len(manifest_sites),
            "n_sites_failed": len(c1_failed_entries),
            "gate_c1_all_9_passed": False,
            "gate_c1_failed_sites": c1_failed_entries,
            "gate_t1_status": "HOLD_GATE_C1_FAIL",
            "persisted_raw_tif_count": 0,
            "t1_http_total_bytes": client.total_bytes,
            "t1_http_max_bytes": T1_MAX_TOTAL_BYTES,
            "t1_backup_t0_http_total_bytes": int(active_bkp_t0_client.total_bytes if (backup_t0_used and active_bkp_t0_client is not None) else 0),
            "http_ledger": {"filename": ledger_path.name, "bytes": ledger_bytes, "sha256": ledger_sha},
            "backup_t0_http_ledger": bkp_t0_ledger_info,
            "t1_primary_failure_receipts": t1_primary_failure_receipts,
            "passed_sites": manifest_sites,
        }
        with failure_report_path.open("w", encoding="utf-8") as f:
            json.dump(failure_report, f, indent=2)
        failure_report["actual_output_dir_bytes"] = int(
            sum(p.stat().st_size for p in output_dir.rglob("*") if p.is_file())
        )
        # R8: NEVER chmod 0444 on HOLD_GATE_C1_FAIL!
        return failure_report

    overview_png_path = output_dir / "cp117b_9site_ground_truth_dem_3x3.png"
    png_info = render_9site_overview_png(cards, overview_png_path)

    csv_path = output_dir / "cp117b_9site_summary.csv"
    csv_rows: List[Dict[str, Any]] = []
    for s in manifest_sites:
        mb = s["morphometry"]["M_BASIN"]
        sm = s["morphometry"]["M_SUB_MATCH_equal_weight_mean"]
        cm = s["closure_metrics"]
        csv_rows.append(
            {
                "site_id": s["site_id"],
                "candidate_id": s["candidate_id"],
                "name": s["name"],
                "split": s["split"],
                "promoted_backup": bool(s.get("promoted_backup", False)),
                "promoted_at_stage": str(s.get("promoted_at_stage", "NONE")),
                "backup_promotion_reason": str(s.get("backup_promotion_reason") or ""),
                "acquisition_path": s["acquisition_path"],
                "http_bytes_fetched": s["http_bytes_fetched"],
                "npz_bytes": s["npz_bytes"],
                "ny": s["grid_shape_ny_nx"][0],
                "nx": s["grid_shape_ny_nx"][1],
                "area_delin_km2": round(cm["area_delin_km2"], 4),
                "area_pub_km2": round(cm["area_pub_km2"], 4),
                "rel_area_err": round(cm["rel_area_err_vs_pub"], 5),
                "outlet_snap_dist_m": round(cm["outlet_snap_dist_m"], 2),
                "min_collar_m": round(cm["min_exterior_collar_margin_m"], 1),
                "gate_c1_all_passed": s["gate_c1_all_passed"],
                "gate_c1_failed_checks": "|".join(s.get("gate_c1_failed_checks", [])),
                "R_basin_m": round(mb["R_basin_m"], 2),
                "p95_minus_p05_m": round(mb["p95_minus_p05_m"], 2),
                "slope_q50": round(mb["slope_q50"], 4),
                "slope_IQR": round(mb["slope_IQR"], 4),
                "HI": round(mb["hypsometric_integral"], 4),
                "k_sn_045_m": round(mb["k_sn_045_m"], 2) if mb.get("k_sn_045_m") is not None else "",
                "k_sn_050_m": round(mb["k_sn_050_m"], 2) if mb.get("k_sn_050_m") is not None else "",
                "RMSE_B0_m": round(mb["RMSE_B0_m"], 2),
                "sigma_IC_over_Lv": round(mb["sigma_IC_over_Lv"], 4) if mb.get("sigma_IC_over_Lv") is not None else "",
                "n_sub_match": s["morphometry"]["M_SUB_MATCH_n"],
                "sub_match_mean_area_km2": round(sm["area_km2"], 3) if sm.get("area_km2") is not None else "",
                "sub_match_mean_R_m": round(sm["R_basin_m"], 2) if sm.get("R_basin_m") is not None else "",
                "sub_match_mean_s50": round(sm["slope_q50"], 4) if sm.get("slope_q50") is not None else "",
            }
        )

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        writer.writeheader()
        for r in csv_rows:
            writer.writerow(r)

    csv_sha, csv_bytes = sha256_file(csv_path)

    base_archive_bytes = (
        sum(int(s["npz_bytes"]) for s in manifest_sites)
        + png_info["bytes"]
        + csv_bytes
        + ledger_bytes
        + bkp_t0_ledger_bytes
    )

    manifest_path = output_dir / "manifest_9site_frozen.json"
    manifest: Dict[str, Any] = {
        "schema_version": "cp117b-r9-gate-9s-t1-manifest-v9",
        "scope_id": SCOPE_ID,
        "checkpoint_id": CHECKPOINT_ID,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "t0_roster_sha256": roster["roster_sha256"],
        "immutable_anchors": anchors,
        "n_sites_frozen": len(manifest_sites),
        "n_backups_promoted_t0": sum(1 for s in manifest_sites if s.get("promoted_at_stage") == "T0"),
        "n_backups_promoted_t1": sum(1 for s in manifest_sites if s.get("promoted_at_stage") == "T1"),
        "gate_c1_all_9_passed": True,
        "gate_c1_failed_sites": [],
        "gate_t1_status": "PASS_9_OF_9_GATE_C1",
        "persisted_raw_tif_count": 0,
        "t1_http_total_bytes": client.total_bytes,
        "t1_http_max_bytes": T1_MAX_TOTAL_BYTES,
        "t1_backup_t0_http_total_bytes": int(active_bkp_t0_client.total_bytes if active_bkp_t0_client is not None else 0),
        "total_frozen_archive_bytes": base_archive_bytes,
        "manifest_bytes": 0,
        "max_frozen_archive_bytes": int(max_archive_bytes),
        "overview_png": {"filename": overview_png_path.name, "bytes": png_info["bytes"], "sha256": png_info["sha256"]},
        "summary_csv": {"filename": csv_path.name, "bytes": csv_bytes, "sha256": csv_sha},
        "http_ledger": {"filename": ledger_path.name, "bytes": ledger_bytes, "sha256": ledger_sha},
        "backup_t0_http_ledger": bkp_t0_ledger_info,
        "t1_primary_failure_receipts": t1_primary_failure_receipts,
        "sites": manifest_sites,
    }

    # H6/R8: Serialize manifest, measure exact manifest_bytes, include ALL files (incl. backup T0 ledger) inside <= 30 MiB!
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    man_bytes_1 = manifest_path.stat().st_size
    manifest["manifest_bytes"] = int(man_bytes_1)
    manifest["total_frozen_archive_bytes"] = int(base_archive_bytes + man_bytes_1)
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    # Recompute exact on-disk total across EVERY file in output_dir (incl. manifest & backup T0 ledger!)
    actual_total_disk_bytes = sum(p.stat().st_size for p in output_dir.rglob("*") if p.is_file())
    if actual_total_disk_bytes > int(max_archive_bytes):
        raise Cp117bError(
            "FROZEN_ARCHIVE_EXCEEDS_30MIB",
            f"Persistent archive (incl. manifest & ledgers) {actual_total_disk_bytes} B > cap {max_archive_bytes} B",
        )
    manifest["actual_output_dir_bytes"] = int(actual_total_disk_bytes)

    if freeze_chmod_0444:
        for p in sorted(output_dir.rglob("*")):
            if p.is_file():
                os.chmod(p, 0o444)

    return manifest


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="CP117-B R9 Wave 1B (Gate-9S-T1) Bounded Public DEM Acquisition & Freeze Runner"
    )
    parser.add_argument(
        "--execute-live-gate-t1",
        action="store_true",
        help="Execute live Gate-9S-T1 bounded DEM intake (requires 9/9 Gate-9S-T0 + approval).",
    )
    parser.add_argument(
        "--t0-roster",
        type=Path,
        default=PACKAGE_DIR / "results_t0" / "t0_verified_9site_roster.json",
        help="Path to frozen Gate-9S-T0 verified 9-site roster JSON.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PACKAGE_DIR / "results_t1",
        help="Output directory for results_t1 frozen DEMs and manifests.",
    )
    args = parser.parse_args(argv)

    anchors = verify_immutable_anchors()
    if not anchors["passed"]:
        print(f"ERROR: Immutable anchor verification failed: {anchors['mismatches']}", file=sys.stderr)
        return 1

    if not args.execute_live_gate_t1:
        t0_status = "PRESENT" if args.t0_roster.is_file() else "ABSENT (run Gate-9S-T0 first)"
        print(
            f"[DRY-RUN OFFLINE CHECK] {CHECKPOINT_ID} ({SCOPE_ID}) Gate-9S-T1 ready: "
            f"{anchors['verified_count']}/{anchors['expected_count']} immutable anchors verified; "
            f"T0 roster={t0_status}; 0 live network calls made."
        )
        return 0

    try:
        manifest = run_gate_t1_pipeline(args.t0_roster, args.output_dir)
    except Cp117bError as exc:
        print(f"ABORT: Gate-9S-T1 failed: {exc}", file=sys.stderr)
        return 2

    # H6: NEVER return 0 or print PASS if ANY Gate C1 check failed on ANY site!
    if not bool(manifest.get("gate_c1_all_9_passed")):
        print(
            f"HOLD: Gate-9S-T1 did NOT pass 9/9 full Gate C1 "
            f"(failed_sites={manifest.get('gate_c1_failed_sites')})",
            file=sys.stderr,
        )
        return 3

    print(
        f"PASS: Gate-9S-T1 froze {manifest['n_sites_frozen']}/9 sites (full Gate C1 9/9 PASS; "
        f"t1_bytes={manifest['t1_http_total_bytes']} B <= {T1_MAX_TOTAL_BYTES} B, "
        f"archive={manifest['actual_output_dir_bytes']} B <= {T1_MAX_FROZEN_ARCHIVE_BYTES} B, "
        f"persisted_raw_tif_count=0)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
