#!/usr/bin/env python3
"""
CP117-C R2 (`BENCH-9SITE-V1`) — Track 1 & Track 2 Metrics, Aggregate Statistics,
MECE Verdict Evaluation, and Mandatory 9-Site Milestone Media Engine.

Closures implemented in R2 (from CP117C R1 Review 09bd3d6a...):
  - HB-1: Tuned PNG DPI (115 DPI for 3x3 grids, 120 DPI for zoomable 3-panel plates)
          paired with float64(eta)-only Track 1 .npz storage for verified <= 180 MiB headroom.
  - HB-2: Track 2 Ground-Truth relief scale vmax_shared = max(R_basin_obs, R_sim, 50 m),
          guaranteeing 0.0% clipped white washout inside M_BASIN & M_SUB_MATCH across all 9 sites.
  - HB-3: Parameterized solver_label across BOTH render_track1_site_3panel & render_track2_site_3panel
          for exact CP117A_R2 §5.4 36 per-site plates (E0_LOCKED & PERM_4A-1 REGIME-P on T1 & T2).
  - NB-1: Symmetric M_BASIN-masked channel masks in _channel_f1_and_chamfer.
  - NB-2: Documented pooled M_SUB_MATCH W1 + companion W1_slope_sub_eqmean / W1_z_norm_sub_eqmean.
  - NB-4: Improved trend axis margins + e0_seed_slopes included in Panel 3 s_max.
  - NB-5: Reusable matplotlib_media_batch() temp MPLCONFIGDIR (0 /tmp leftovers, 1x font cache).
"""

from __future__ import annotations

import heapq
import math
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence

import numpy as np
from scipy import ndimage

from cp117c_config_and_solvers import (
    ALL_9_SITES,
    DEV_3_SITES,
    DX_M,
    GRID_3X3_PNG_CAP_BYTES,
    HOLDOUT_6_SITES,
    SITE_SHORT_LABELS,
    SITE_PLATE_PNG_CAP_BYTES,
    SOLVER_DISPLAY_NAMES,
    TREND_PNG_CAP_BYTES,
    GuardError,
    assert_track2_firewall,
    classify_track1_mece,
    classify_track2_mece,
    finite_or_none,
)

# ---------------------------------------------------------------------------
# Hydrological, Morphometric & Spectral Operators (Matches CP109D / CP116B)
# ---------------------------------------------------------------------------
SQRT2 = math.sqrt(2.0)
D8_DIRS: tuple[tuple[int, int, float], ...] = (
    (0, 1, 1.0),
    (-1, 1, SQRT2),
    (-1, 0, 1.0),
    (-1, -1, SQRT2),
    (0, -1, 1.0),
    (1, -1, SQRT2),
    (1, 0, 1.0),
    (1, 1, SQRT2),
)

EMERGENT_MIN_AREA_KM2 = 2.0
EMERGENT_SUB1_RELIEF_MIN_KM2 = 3.0

GRID_3X3_INITIAL_DPI = 115
SITE_PLATE_INITIAL_DPI = 120
TREND_INITIAL_DPI = 135


def priority_flood_eps(z: np.ndarray, eps: float = 1.0e-5) -> np.ndarray:
    """Barnes Priority-Flood with strict positive epsilon elevation increment."""
    z = np.ascontiguousarray(z, dtype=np.float64)
    ny, nx = z.shape
    n = ny * nx
    zl = z.ravel().tolist()
    zf = [0.0] * n
    vis = bytearray(n)
    heap: list[tuple[float, int, int, int]] = []
    for r in range(ny):
        cols = range(nx) if (r == 0 or r == ny - 1) else (0, nx - 1)
        for c in cols:
            idx = r * nx + c
            zf[idx] = zl[idx]
            vis[idx] = 1
            heap.append((zl[idx], r, c, idx))
    heapq.heapify(heap)
    nbrs = tuple((dr, dc, eps * df) for dr, dc, df in D8_DIRS)
    pop = heapq.heappop
    push = heapq.heappush
    ny1, nx1 = ny - 1, nx - 1
    while heap:
        zu, r, c, _ = pop(heap)
        for dr, dc, se in nbrs:
            nr = r + dr
            nc = c + dc
            if 0 <= nr <= ny1 and 0 <= nc <= nx1:
                ni = nr * nx + nc
                if not vis[ni]:
                    vis[ni] = 1
                    zc = zl[ni]
                    zm = zu + se
                    if zc < zm:
                        zc = zm
                    zf[ni] = zc
                    push(heap, (zc, nr, nc, ni))
    return np.asarray(zf, dtype=np.float64).reshape(ny, nx)


def d8_topology(z: np.ndarray, dx: float = DX_M) -> dict[str, Any]:
    """Barnes PF + D8 steepest-descent receiver, drainage area, path length, and slope."""
    z = np.ascontiguousarray(z, dtype=np.float64)
    zf = priority_flood_eps(z)
    ny, nx = zf.shape
    best_s = np.zeros((ny - 2, nx - 2), dtype=np.float64)
    best_k = np.full((ny - 2, nx - 2), -1, dtype=np.int64)
    zc = zf[1:-1, 1:-1]
    for k, (dr, dc, df) in enumerate(D8_DIRS):
        zn = zf[1 + dr : ny - 1 + dr, 1 + dc : nx - 1 + dc]
        s = (zc - zn) / (dx * df)
        better = s > best_s
        best_s = np.where(better, s, best_s)
        best_k = np.where(better, k, best_k)
    dr_l = np.array([d[0] for d in D8_DIRS], dtype=np.int64)
    dc_l = np.array([d[1] for d in D8_DIRS], dtype=np.int64)
    df_l = np.array([d[2] for d in D8_DIRS], dtype=np.float64)
    valid = best_k >= 0
    ks = np.where(valid, best_k, 0)
    rr = np.arange(1, ny - 1)[:, None] + dr_l[ks]
    cc = np.arange(1, nx - 1)[None, :] + dc_l[ks]
    recv = np.full((ny, nx), -1, dtype=np.int64)
    L = np.zeros((ny, nx), dtype=np.float64)
    recv[1:-1, 1:-1] = np.where(valid, rr * nx + cc, -1)
    L[1:-1, 1:-1] = np.where(valid, dx * df_l[ks], 0.0)
    rf = recv.ravel()
    zff = zf.ravel()
    act = np.flatnonzero(rf >= 0)
    order = np.lexsort((np.arange(zff.size), -zff))
    A = np.full(zff.size, dx * dx, dtype=np.float64)
    rl = rf.tolist()
    Al = A.tolist()
    for u in order.tolist():
        v = rl[u]
        if v >= 0:
            Al[v] += Al[u]
    A = np.asarray(Al, dtype=np.float64).reshape(ny, nx)
    z_raw_f = z.ravel()
    S_d8 = np.zeros(zff.size, dtype=np.float64)
    if act.size > 0:
        v_act = rf[act]
        L_act = L.ravel()[act]
        ok_l = L_act > 0.0
        a_v = act[ok_l]
        S_d8[a_v] = np.maximum(0.0, (z_raw_f[a_v] - z_raw_f[v_act[ok_l]]) / L_act[ok_l])
    S_d8 = S_d8.reshape(ny, nx)
    return {"zf": zf, "recv": recv, "L": L, "A_m2": A, "S_d8": S_d8, "order": order}


def w1_distance_1d(u: np.ndarray, v: np.ndarray) -> float | None:
    """Exact 1D Wasserstein-1 (earth-mover) distance between empirical distributions."""
    u = np.asarray(u, dtype=np.float64).ravel()
    v = np.asarray(v, dtype=np.float64).ravel()
    if u.size == 0 or v.size == 0:
        return None
    u = np.sort(u)
    v = np.sort(v)
    all_v = np.concatenate([u, v])
    all_v.sort(kind="mergesort")
    deltas = np.diff(all_v)
    u_cdf = np.searchsorted(u, all_v[:-1], side="right") / float(u.size)
    v_cdf = np.searchsorted(v, all_v[:-1], side="right") / float(v.size)
    return float(np.sum(np.abs(u_cdf - v_cdf) * deltas))


def plane_detrend(z: np.ndarray) -> np.ndarray:
    z = np.asarray(z, dtype=np.float64)
    ny, nx = z.shape
    yy, xx = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    A = np.column_stack([np.ones(z.size, dtype=np.float64), xx.ravel(), yy.ravel()])
    coef, _, _, _ = np.linalg.lstsq(A, z.ravel(), rcond=None)
    return z - (coef[0] + coef[1] * xx + coef[2] * yy)


def compute_e_grid_iso_decomposition(z_patch: np.ndarray) -> dict[str, float | None]:
    """2-4-cell cardinal+diagonal FFT grid-anisotropy ratio E_grid_iso (exact CP116 formula)."""
    z_det = plane_detrend(z_patch)
    h, w = z_det.shape
    if h < 8 or w < 8 or float(np.max(np.abs(z_det))) <= 1e-12:
        return {"E_grid_iso": None, "cardinal_0_90_ratio": None, "diagonal_45_135_ratio": None}
    win = np.outer(np.hanning(h), np.hanning(w))
    P = np.abs(np.fft.fft2(z_det * win)) ** 2
    fx = np.fft.fftfreq(w)[None, :]
    fy = np.fft.fftfreq(h)[:, None]
    fr = np.hypot(fx, fy)
    band = (fr >= 0.25) & (fr <= 0.50)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0

    def _ang_dist(target_deg: float) -> np.ndarray:
        d = np.abs(ang - target_deg)
        return np.minimum(d, 180.0 - d)

    m_card = band & ((_ang_dist(0.0) <= 5.0) | (_ang_dist(90.0) <= 5.0))
    m_diag = band & ((_ang_dist(45.0) <= 5.0) | (_ang_dist(135.0) <= 5.0))
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)
    grid_band = band & (d45 <= 5.0)
    n_band = int(np.sum(band))
    tot_p = float(np.sum(P[band]))
    if n_band == 0 or tot_p <= 0.0:
        return {"E_grid_iso": None, "cardinal_0_90_ratio": None, "diagonal_45_135_ratio": None}

    def _nr(mask: np.ndarray) -> float | None:
        cnt = int(np.sum(mask))
        return float((float(np.sum(P[mask])) / tot_p) / (float(cnt) / float(n_band))) if cnt > 0 else None

    return {
        "E_grid_iso": _nr(grid_band),
        "cardinal_0_90_ratio": _nr(m_card),
        "diagonal_45_135_ratio": _nr(m_diag),
    }


def compute_flute_4_8_excess(z_patch: np.ndarray, dx: float = DX_M) -> dict[str, float | None]:
    """Exact CP116 off-axis 4-8-cell fluting excess and 200-1000 m 2D PSD slope beta_2D."""
    z_det = plane_detrend(z_patch)
    h, w = z_det.shape
    if h < 16 or w < 16 or float(np.max(np.abs(z_det))) <= 1e-12:
        return {"flute": None, "beta_2D": None}
    win = np.outer(np.hanning(h), np.hanning(w))
    P = np.abs(np.fft.fft2(z_det * win)) ** 2
    fx = np.fft.fftfreq(w, d=dx)[None, :]
    fy = np.fft.fftfreq(h, d=dx)[:, None]
    fr = np.hypot(fx, fy)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)
    off_axis = d45 > 5.0
    k = 2.0 * math.pi * fr
    ref_mask = off_axis & (fr >= 1.0 / 1000.0) & (fr <= 1.0 / 200.0)
    if int(np.sum(ref_mask)) < 12:
        return {"flute": None, "beta_2D": None}
    edges = np.linspace(math.log(2.0 * math.pi / 1000.0), math.log(2.0 * math.pi / 200.0), 13)
    lk_ref = np.log(k[ref_mask])
    P_ref = P[ref_mask]
    bx: list[float] = []
    by: list[float] = []
    for b in range(12):
        sel = (
            (lk_ref >= edges[b]) & (lk_ref < edges[b + 1])
            if b < 11
            else (lk_ref >= edges[b]) & (lk_ref <= edges[b + 1])
        )
        if np.any(sel):
            mp = float(np.mean(P_ref[sel]))
            if mp > 0.0:
                bx.append(float(np.mean(lk_ref[sel])))
                by.append(math.log(mp))
    if len(bx) < 3:
        return {"flute": None, "beta_2D": None}
    slope, c0 = np.polyfit(np.asarray(bx, dtype=np.float64), np.asarray(by, dtype=np.float64), 1)
    beta_2d = float(-slope)
    flute_mask = off_axis & (fr > 1.0 / 200.0) & (fr <= 1.0 / 100.0)
    if not np.any(flute_mask):
        return {"flute": None, "beta_2D": beta_2d}
    P_obs = float(np.sum(P[flute_mask]))
    P_fit = float(np.sum(np.exp(float(c0) - beta_2d * np.log(k[flute_mask]))))
    return {"flute": (P_obs / P_fit) if P_fit > 0.0 else None, "beta_2D": beta_2d}


def compute_steep_slope_count(
    eta: np.ndarray,
    dx: float,
    dy: float,
    s_crit: float,
    mask: np.ndarray | None = None,
) -> int:
    """Count interior (or masked) cells whose max 4-neighbor cardinal face slope exceeds S_crit."""
    sx = np.abs(eta[:, 1:] - eta[:, :-1]) / float(dx)
    sy = np.abs(eta[1:, :] - eta[:-1, :]) / float(dy)
    s4 = np.zeros_like(eta, dtype=np.float64)
    s4[:, :-1] = np.maximum(s4[:, :-1], sx)
    s4[:, 1:] = np.maximum(s4[:, 1:], sx)
    s4[:-1, :] = np.maximum(s4[:-1, :], sy)
    s4[1:, :] = np.maximum(s4[1:, :], sy)
    thr = max(1e-3, float(s_crit))
    if mask is not None:
        return int(np.sum(s4[np.asarray(mask, dtype=bool)] > thr))
    return int(np.sum(s4[1:-1, 1:-1] > thr))


def compute_catchment_morphometrics(
    z: np.ndarray,
    topo: Mapping[str, Any],
    mask: np.ndarray,
    per_basin_masks: Sequence[np.ndarray],
    dx: float = DX_M,
) -> tuple[dict[str, Any], np.ndarray, np.ndarray]:
    """Compute unified scale-free morphometry (both k_sn_045 and k_sn_050) + empirical z_norm & slope."""
    z = np.asarray(z, dtype=np.float64)
    mask = np.asarray(mask, dtype=bool)
    n_cells = int(np.sum(mask))
    if n_cells == 0:
        return {
            "n_cells": 0,
            "area_km2": 0.0,
            "R_m": 0.0,
            "p95_minus_p05_m": None,
            "hypsometric_integral": None,
            "slope_q50": None,
            "slope_q90": None,
            "slope_IQR": None,
            "n_gt_1p25": 0,
            "Dd_km_per_km2": None,
            "valley_2edt_med_m": None,
            "k_sn_045_m": None,
            "k_sn_050_m": None,
            "theta": None,
        }, np.array([], dtype=np.float64), np.array([], dtype=np.float64)

    gy, gx = np.gradient(z, dx)
    cgrad = np.hypot(gx, gy)
    vals_z = z[mask]
    relief = float(np.max(vals_z) - np.min(vals_z))
    p95_p05 = float(np.percentile(vals_z, 95.0) - np.percentile(vals_z, 5.0))
    zn_parts: list[np.ndarray] = []
    for bm in per_basin_masks:
        zv = z[np.asarray(bm, dtype=bool)]
        if zv.size == 0:
            continue
        zlo = float(np.min(zv))
        rb = float(np.max(zv)) - zlo
        zn_parts.append((zv - zlo) / rb if rb > 1e-12 else np.zeros_like(zv))
    zn_pooled = np.concatenate(zn_parts) if zn_parts else np.array([], dtype=np.float64)
    hi = float(np.mean(zn_pooled)) if zn_pooled.size > 0 else None

    slp = cgrad[mask]
    s50 = float(np.median(slp))
    s90 = float(np.percentile(slp, 90.0))
    iqr = float(np.percentile(slp, 75.0) - np.percentile(slp, 25.0))
    n_gt_1p25 = int(np.sum(slp > 1.25))

    area_km2 = float(n_cells) * dx * dx / 1.0e6
    A_m2 = topo["A_m2"]
    L_m = topo["L"]
    S_d8 = topo["S_d8"]
    ch010 = mask & (A_m2 >= 0.10e6)
    dd = float(np.sum(L_m[ch010]) / 1000.0) / area_km2 if area_km2 > 0.0 else None
    edt_med = float(2.0 * np.median(ndimage.distance_transform_edt(~ch010)[mask]) * dx) if np.any(ch010) else None
    sel_k = ch010 & (S_d8 > 1.0e-4)
    ksn_045 = float(np.median(S_d8[sel_k] * (A_m2[sel_k] ** 0.45))) if np.any(sel_k) else None
    ksn_050 = float(np.median(S_d8[sel_k] * np.sqrt(A_m2[sel_k]))) if np.any(sel_k) else None
    sel_t = mask & (A_m2 >= 0.25e6) & (S_d8 > 1.0e-4)
    theta: float | None = None
    if int(np.sum(sel_t)) >= 5:
        x_t = np.log10(A_m2[sel_t])
        y_t = np.log10(S_d8[sel_t])
        if float(np.std(x_t)) > 1e-12:
            slope_t, _ = np.polyfit(x_t, y_t, 1)
            theta = float(-slope_t)

    return {
        "n_cells": n_cells,
        "area_km2": area_km2,
        "R_m": relief,
        "p95_minus_p05_m": p95_p05,
        "hypsometric_integral": hi,
        "slope_q50": s50,
        "slope_q90": s90,
        "slope_IQR": iqr,
        "n_gt_1p25": n_gt_1p25,
        "Dd_km_per_km2": dd,
        "valley_2edt_med_m": edt_med,
        "k_sn_045_m": ksn_045,
        "k_sn_050_m": ksn_050,
        "theta": theta,
    }, zn_pooled, slp


def extract_emergent_closed_catchments(z: np.ndarray, topo: Mapping[str, Any], dx: float = DX_M) -> dict[str, Any]:
    """Extract emergent closed catchments (A >= 2.0 km^2, primary R_sub1 >= 3.0 km^2) per CP116."""
    ny, nx = z.shape
    rf = topo["recv"].ravel().tolist()
    order = topo["order"].tolist()
    is_ring = np.zeros((ny, nx), dtype=bool)
    is_ring[0, :] = is_ring[-1, :] = is_ring[:, 0] = is_ring[:, -1] = True
    ring_f = is_ring.ravel()
    mouth_of = [-1] * (ny * nx)
    for u in reversed(order):
        if ring_f[u]:
            continue
        v = rf[u]
        if v < 0:
            continue
        mouth_of[u] = u if ring_f[v] else mouth_of[v]
    mouth_arr = np.asarray(mouth_of, dtype=np.int64).reshape(ny, nx)
    intr = ~is_ring
    uniq_m, counts = np.unique(mouth_arr[intr], return_counts=True)
    all_basins: list[tuple[int, int, int, float]] = []
    for mid, cnt in zip(uniq_m.tolist(), counts.tolist()):
        if mid < 0:
            continue
        all_basins.append((cnt, -mid, mid, float(cnt) * dx * dx / 1.0e6))
    all_basins.sort(reverse=True)
    selected: list[dict[str, Any]] = []
    selected_masks: list[np.ndarray] = []
    union_mask = np.zeros((ny, nx), dtype=bool)
    for rank_idx, (_cnt, _nmid, mid, area_km2) in enumerate(all_basins):
        if area_km2 + 1e-12 < EMERGENT_MIN_AREA_KM2:
            break
        bm = intr & (mouth_arr == mid)
        zv = z[bm]
        selected.append({"rank": rank_idx + 1, "area_km2": area_km2, "relief_m": float(np.max(zv) - np.min(zv))})
        selected_masks.append(bm)
        union_mask |= bm
    r_sub1 = selected[0]["relief_m"] if (selected and selected[0]["area_km2"] >= EMERGENT_SUB1_RELIEF_MIN_KM2) else 0.0
    return {
        "n_emergent_ge2": len(selected),
        "A_sub1_km2": selected[0]["area_km2"] if selected else 0.0,
        "R_sub1_m": r_sub1,
        "sub1_mask": selected_masks[0] if selected_masks else np.zeros((ny, nx), dtype=bool),
        "selected_masks": selected_masks,
        "union_mask": union_mask,
    }


def extract_observed_site_distributions(site_dem: Mapping[str, Any], dx: float = DX_M) -> dict[str, Any]:
    """Compute pooled and per-subcatchment empirical (z_norm, slope) arrays for M_SUB_MATCH and M_BASIN (NB-2)."""
    obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
    m_basin = np.asarray(site_dem["M_BASIN"], dtype=bool)
    labels = np.asarray(site_dem["M_SUB_MATCH_LABELS"], dtype=np.int8)
    sub_union = np.asarray(site_dem["M_SUB_MATCH_UNION"], dtype=bool)
    gy, gx = np.gradient(obs, dx)
    cgrad = np.hypot(gx, gy)

    sub_ids = sorted(int(x) for x in np.unique(labels) if int(x) > 0)
    zn_sub_parts: list[np.ndarray] = []
    slp_sub_parts: list[np.ndarray] = []
    for sid in sub_ids:
        sm = labels == sid
        zv = obs[sm]
        if zv.size == 0:
            continue
        zlo = float(np.min(zv))
        rb = float(np.max(zv)) - zlo
        zn_sub_parts.append((zv - zlo) / rb if rb > 1e-12 else np.zeros_like(zv))
        slp_sub_parts.append(cgrad[sm])
    if not zn_sub_parts:
        zv = obs[sub_union]
        zlo = float(np.min(zv))
        rb = float(np.max(zv)) - zlo
        zn_sub = (zv - zlo) / rb if rb > 1e-12 else np.zeros_like(zv)
        slp_sub = cgrad[sub_union]
        zn_sub_parts = [zn_sub]
        slp_sub_parts = [slp_sub]
    else:
        zn_sub = np.concatenate(zn_sub_parts)
        slp_sub = np.concatenate(slp_sub_parts)

    zv_b = obs[m_basin]
    zlo_b = float(np.min(zv_b))
    rb_b = float(np.max(zv_b)) - zlo_b
    zn_b = (zv_b - zlo_b) / rb_b if rb_b > 1e-12 else np.zeros_like(zv_b)
    slp_b = cgrad[m_basin]
    return {
        "sub_z_norm": zn_sub,
        "sub_slope": slp_sub,
        "per_sub_z_norm": zn_sub_parts,
        "per_sub_slope": slp_sub_parts,
        "basin_z_norm": zn_b,
        "basin_slope": slp_b,
        "cgrad_2d": cgrad,
    }


# ---------------------------------------------------------------------------
# Track 1 (B9-DEM-RECON) Evaluation (Georegistered Inside M_BASIN)
# ---------------------------------------------------------------------------
def _channel_f1_and_chamfer(
    sim_ch: np.ndarray,
    obs_ch: np.ndarray,
    mask: np.ndarray,
    *,
    tol_cells: int = 2,
    dx: float = DX_M,
) -> dict[str, float | int | None]:
    """Symmetric M_BASIN-masked F1_50m and Chamfer distance (closes NB-1)."""
    m = np.asarray(mask, dtype=bool)
    s_in = np.asarray(sim_ch, dtype=bool) & m
    o_in = np.asarray(obs_ch, dtype=bool) & m
    ns = int(np.sum(s_in))
    no = int(np.sum(o_in))
    if ns == 0 or no == 0:
        return {
            "P50": 0.0,
            "R50": 0.0,
            "F1_50m": 0.0,
            "Chamfer_m": None,
            "n_sim_ch": ns,
            "n_obs_ch": no,
        }
    d_to_obs = ndimage.distance_transform_edt(~o_in)
    d_to_sim = ndimage.distance_transform_edt(~s_in)
    P = float(np.sum(s_in & (d_to_obs <= tol_cells))) / float(ns)
    R = float(np.sum(o_in & (d_to_sim <= tol_cells))) / float(no)
    F1 = 0.0 if (P + R) <= 0.0 else (2.0 * P * R / (P + R))
    chamfer = 0.5 * (float(np.mean(d_to_obs[s_in])) + float(np.mean(d_to_sim[o_in]))) * float(dx)
    return {
        "P50": P,
        "R50": R,
        "F1_50m": F1,
        "Chamfer_m": chamfer,
        "n_sim_ch": ns,
        "n_obs_ch": no,
    }


def _track1_basin_spectral_metrics(
    z: np.ndarray,
    ic_bc: np.ndarray,
    obs: np.ndarray,
    m_basin: np.ndarray,
    dx: float = DX_M,
) -> dict[str, float | None]:
    """Exact CP109D tight-M_BASIN-bbox E_grid_iso and 4-8-cell flute ratio on (z - IC_BC)."""
    rows, cols = np.where(m_basin)
    rmin, rmax = int(rows.min()), int(rows.max())
    cmin, cmax = int(cols.min()), int(cols.max())
    diff_sim = z[rmin : rmax + 1, cmin : cmax + 1] - ic_bc[rmin : rmax + 1, cmin : cmax + 1]
    diff_obs = obs[rmin : rmax + 1, cmin : cmax + 1] - ic_bc[rmin : rmax + 1, cmin : cmax + 1]
    h, w = diff_sim.shape
    fx = np.fft.fftfreq(w)[None, :]
    fy = np.fft.fftfreq(h)[:, None]
    fr = np.hypot(fx, fy)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)

    band_2_4 = (fr >= 0.25) & (fr <= 0.50)
    grid_2_4 = band_2_4 & (d45 <= 5.0)
    band_4_8 = (fr >= 0.125) & (fr < 0.25)
    off_4_8 = band_4_8 & (d45 > 5.0)

    win = np.outer(np.hanning(h), np.hanning(w))
    e_iso: float | None = None
    flute_ratio: float | None = None
    if float(np.max(np.abs(diff_sim))) > 1e-12:
        P_sim = np.abs(np.fft.fft2((diff_sim - float(np.mean(diff_sim))) * win)) ** 2
        n_b = int(np.sum(band_2_4))
        n_g = int(np.sum(grid_2_4))
        tot_p = float(np.sum(P_sim[band_2_4]))
        if n_b > 0 and n_g > 0 and tot_p > 0.0:
            e_iso = (float(np.sum(P_sim[grid_2_4])) / tot_p) / (float(n_g) / float(n_b))
        P_obs = np.abs(np.fft.fft2((diff_obs - float(np.mean(diff_obs))) * win)) ** 2
        p_obs_off = float(np.sum(P_obs[off_4_8]))
        if p_obs_off > 0.0:
            flute_ratio = float(np.sum(P_sim[off_4_8])) / p_obs_off

    psd_info = compute_flute_4_8_excess(z[rmin : rmax + 1, cmin : cmax + 1], dx=dx)
    return {
        "E_grid_iso_basin": e_iso,
        "flute_4_8": flute_ratio,
        "psd_beta_2d": psd_info["beta_2D"],
    }


def evaluate_track1_b0_baseline(site_dem: Mapping[str, Any], dx: float = DX_M) -> dict[str, Any]:
    """Evaluate exact B0 (IC_BC) baseline inside M_BASIN for a frozen site."""
    obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
    ic_bc = np.asarray(site_dem["IC_BC"], dtype=np.float64)
    m_basin = np.asarray(site_dem["M_BASIN"], dtype=bool)
    obs_dd_ch = np.asarray(site_dem["OBS_DD_CH"], dtype=bool)
    obs_main_ch = np.asarray(site_dem["OBS_MAIN_CH"], dtype=bool)
    entry = site_dem["site_entry"]
    mb_info = entry["morphometry"]["M_BASIN"]
    r_obs = float(mb_info["R_basin_m"])

    diff = ic_bc[m_basin] - obs[m_basin]
    rmse_b0 = float(np.sqrt(np.mean(diff * diff)))
    mae_b0 = float(np.mean(np.abs(diff)))
    bias_b0 = float(np.mean(diff))
    rel_rmse_b0 = 100.0 * rmse_b0 / r_obs if r_obs > 1e-12 else 0.0

    gy_o, gx_o = np.gradient(obs, dx)
    slp_o = np.hypot(gx_o, gy_o)[m_basin]
    gy_b, gx_b = np.gradient(ic_bc, dx)
    slp_b = np.hypot(gx_b, gy_b)[m_basin]
    slope_rmse_b0 = float(np.sqrt(np.mean((slp_b - slp_o) ** 2)))

    topo_b0 = d8_topology(ic_bc, dx=dx)
    ch_b0_dd = (topo_b0["A_m2"] >= 0.10e6) & m_basin
    ch_b0_main = (topo_b0["A_m2"] >= 0.25e6) & m_basin
    dd_stats = _channel_f1_and_chamfer(ch_b0_dd, obs_dd_ch, m_basin, tol_cells=2, dx=dx)
    main_stats = _channel_f1_and_chamfer(ch_b0_main, obs_main_ch, m_basin, tol_cells=2, dx=dx)

    zv_o = obs[m_basin]
    zv_b = ic_bc[m_basin]
    zn_o = (zv_o - float(np.min(zv_o))) / max(1e-12, float(np.max(zv_o) - np.min(zv_o)))
    zn_b = (zv_b - float(np.min(zv_b))) / max(1e-12, float(np.max(zv_b) - np.min(zv_b)))

    return {
        "site_id": str(entry["site_id"]),
        "candidate_id": str(entry["candidate_id"]),
        "name": str(entry["name"]),
        "split": str(entry["split"]),
        "split_group": str(entry["split_group"]),
        "R_obs_m": r_obs,
        "RMSE_B0_m": rmse_b0,
        "rel_RMSE_B0_pct": rel_rmse_b0,
        "MAE_B0_m": mae_b0,
        "bias_B0_m": bias_b0,
        "R2_B0": float(mb_info["R2_B0"]),
        "sigma_IC_over_Lv": finite_or_none(mb_info.get("sigma_IC_over_Lv")),
        "slope_RMSE_B0": slope_rmse_b0,
        "W1_slope_B0": w1_distance_1d(slp_b, slp_o),
        "W1_z_norm_B0": w1_distance_1d(zn_b, zn_o),
        "F1_50m_B0": float(dd_stats["F1_50m"]),
        "Chamfer_m_B0": finite_or_none(dd_stats["Chamfer_m"]),
        "F1_50m_main_B0": float(main_stats["F1_50m"]),
        "Dd_obs": float(mb_info["Dd_km_per_km2"]),
    }


def evaluate_track1_run(
    eta: np.ndarray,
    site_dem: Mapping[str, Any],
    b0_stats: Mapping[str, Any],
    *,
    solver: str,
    param_regime: str,
    mesh_seed: int | None,
    solver_res: Mapping[str, Any],
    s_crit: float = 1.25,
    dx: float = DX_M,
) -> dict[str, Any]:
    """Compute complete georegistered Track 1 (B9-DEM-RECON) metrics inside M_BASIN."""
    z = np.asarray(eta, dtype=np.float64)
    obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
    ic_bc = np.asarray(site_dem["IC_BC"], dtype=np.float64)
    m_basin = np.asarray(site_dem["M_BASIN"], dtype=bool)
    obs_dd_ch = np.asarray(site_dem["OBS_DD_CH"], dtype=bool)
    obs_main_ch = np.asarray(site_dem["OBS_MAIN_CH"], dtype=bool)
    entry = site_dem["site_entry"]
    r_obs = float(b0_stats["R_obs_m"])
    rmse_b0 = float(b0_stats["RMSE_B0_m"])
    f1_b0 = float(b0_stats["F1_50m_B0"])

    diff = z[m_basin] - obs[m_basin]
    rmse_m = float(np.sqrt(np.mean(diff * diff)))
    mae_m = float(np.mean(np.abs(diff)))
    bias_m = float(np.mean(diff))
    unbiased_rmse_m = float(np.sqrt(np.mean((diff - bias_m) ** 2)))
    rel_rmse_pct = 100.0 * rmse_m / r_obs if r_obs > 1e-12 else 0.0
    delta_rmse_m = rmse_m - rmse_b0
    delta_rmse_pct = 100.0 * delta_rmse_m / rmse_b0 if rmse_b0 > 1e-12 else 0.0
    ss_b0 = 1.0 - (rmse_m / rmse_b0) ** 2 if rmse_b0 > 1e-12 else 0.0

    p80 = float(np.percentile(obs[m_basin], 80.0))
    m_ridge = m_basin & (obs >= p80)
    ridge_top20_bias_m = float(np.mean((z - obs)[m_ridge])) if np.any(m_ridge) else 0.0

    gy_o, gx_o = np.gradient(obs, dx)
    slp_o = np.hypot(gx_o, gy_o)[m_basin]
    gy_s, gx_s = np.gradient(z, dx)
    slp_s = np.hypot(gx_s, gy_s)[m_basin]
    slope_rmse = float(np.sqrt(np.mean((slp_s - slp_o) ** 2)))
    w1_slope = w1_distance_1d(slp_s, slp_o)

    zv_o = obs[m_basin]
    zv_s = z[m_basin]
    zn_o = (zv_o - float(np.min(zv_o))) / max(1e-12, float(np.max(zv_o) - np.min(zv_o)))
    zn_s = (zv_s - float(np.min(zv_s))) / max(1e-12, float(np.max(zv_s) - np.min(zv_s)))
    w1_zn = w1_distance_1d(zn_s, zn_o)

    topo_sim = d8_topology(z, dx=dx)
    sim_dd_ch = (topo_sim["A_m2"] >= 0.10e6) & m_basin
    sim_main_ch = (topo_sim["A_m2"] >= 0.25e6) & m_basin
    dd_ch = _channel_f1_and_chamfer(sim_dd_ch, obs_dd_ch, m_basin, tol_cells=2, dx=dx)
    main_ch = _channel_f1_and_chamfer(sim_main_ch, obs_main_ch, m_basin, tol_cells=2, dx=dx)

    no_main = int(main_ch["n_obs_ch"])
    if no_main > 0 and int(np.sum(m_basin)) >= no_main:
        thr_rm = float(np.sort(topo_sim["A_m2"][m_basin])[-no_main])
        rm_ch = _channel_f1_and_chamfer((topo_sim["A_m2"] >= thr_rm) & m_basin, obs_main_ch, m_basin, tol_cells=2, dx=dx)
        rm_f1_50m = float(rm_ch["F1_50m"])
    else:
        rm_f1_50m = 0.0

    area_km2 = float(np.sum(m_basin)) * dx * dx / 1.0e6
    dd_sim = float(np.sum(topo_sim["L"][sim_dd_ch]) / 1000.0) / area_km2 if area_km2 > 0 else 0.0
    dd_obs = float(b0_stats["Dd_obs"])
    dd_ratio = (dd_sim / dd_obs) if dd_obs > 1e-12 else None

    spec = _track1_basin_spectral_metrics(z, ic_bc, obs, m_basin, dx=dx)
    diag = solver_res.get("diag") or {}
    fdiag = solver_res.get("fv_diag") or {}
    n_4nb = compute_steep_slope_count(z, dx, dx, s_crit, mask=m_basin)
    frac_4nb_pct = 100.0 * float(n_4nb) / float(max(1, int(np.sum(m_basin))))

    cum_mass = finite_or_none(diag.get("cumulative_rel_mass_residual"))
    step_mass = finite_or_none(diag.get("max_step_rel_mass_residual"))
    max_h = finite_or_none(diag.get("max_H_final"))
    mean_h = finite_or_none(diag.get("mean_H_final"))
    diff_substeps = int(diag.get("total_diff_substeps") or 0)
    diag_ok = int(diag.get("ok") or 0)
    finite_ok = bool(solver_res.get("finite_ok", False))
    ring_err = finite_or_none(solver_res.get("ring_err_m"))
    fv_ring_err = finite_or_none(solver_res.get("fv_ring_err_m")) if solver == "PERM_4A1" else ring_err

    fv_mesh_ok = True
    if solver == "PERM_4A1":
        fv_mesh_ok = bool(
            fdiag.get("euler_chi") == 1
            and fdiag.get("n_neg_L_edges") == 0
            and fdiag.get("n_obtuse_outside") == 0
            and fdiag.get("n_missed_pixels") == 0
            and finite_or_none(fdiag.get("area_rel_err")) is not None
            and float(fdiag["area_rel_err"]) <= 1.0e-12
        )

    hard_guard_pass = bool(
        solver_res.get("ok") is True
        and diag_ok == 1
        and finite_ok
        and cum_mass is not None and cum_mass <= 1.0e-11
        and ring_err is not None and ring_err <= 1.0e-12
        and frac_4nb_pct <= 0.10
        and max_h is not None and max_h < 30.0
        and diff_substeps < 288000
        and fv_mesh_ok
    )

    e_iso = spec["E_grid_iso_basin"]
    if not hard_guard_pass:
        badge = "GUARD_FAIL"
    elif delta_rmse_m < 0.0 and float(dd_ch["F1_50m"]) > f1_b0 and (e_iso is not None and e_iso <= 1.25):
        badge = "PASS"
    else:
        badge = "FAIL"

    return {
        "track": "TRACK1_B9_DEM_RECON",
        "site_id": str(entry["site_id"]),
        "candidate_id": str(entry["candidate_id"]),
        "name": str(entry["name"]),
        "split": str(entry["split"]),
        "split_group": str(entry["split_group"]),
        "param_regime": str(param_regime),
        "solver": str(solver),
        "mesh_seed": mesh_seed,
        "R_obs_m": r_obs,
        "RMSE_B0_m": rmse_b0,
        "rel_RMSE_B0_pct": float(b0_stats["rel_RMSE_B0_pct"]),
        "R2_B0": float(b0_stats["R2_B0"]),
        "sigma_IC_over_Lv": b0_stats.get("sigma_IC_over_Lv"),
        "F1_50m_B0": f1_b0,
        "Chamfer_m_B0": b0_stats.get("Chamfer_m_B0"),
        "RMSE_m": rmse_m,
        "rel_RMSE_pct": rel_rmse_pct,
        "Delta_RMSE_vs_B0_m": delta_rmse_m,
        "Delta_RMSE_pct": delta_rmse_pct,
        "SS_B0": ss_b0,
        "MAE_m": mae_m,
        "bias_m": bias_m,
        "unbiased_RMSE_m": unbiased_rmse_m,
        "ridge_top20_bias_m": ridge_top20_bias_m,
        "slope_RMSE": slope_rmse,
        "W1_slope": w1_slope,
        "W1_z_norm": w1_zn,
        "F1_50m": float(dd_ch["F1_50m"]),
        "P50": float(dd_ch["P50"]),
        "R50": float(dd_ch["R50"]),
        "Chamfer_m": finite_or_none(dd_ch["Chamfer_m"]),
        "F1_50m_main": float(main_ch["F1_50m"]),
        "rank_matched_f1_50m": rm_f1_50m,
        "Dd_sim": dd_sim,
        "Dd_obs": dd_obs,
        "Dd_ratio": dd_ratio,
        "E_grid_iso_basin": e_iso,
        "flute_4_8": spec["flute_4_8"],
        "psd_beta_2d": spec["psd_beta_2d"],
        "diag_ok": diag_ok,
        "finite_ok": finite_ok,
        "cum_rel_mass_residual": cum_mass,
        "max_step_rel_mass_residual": step_mass,
        "ring_err_m": ring_err,
        "fv_ring_err_m": fv_ring_err,
        "eta_RH_err_m": finite_or_none(solver_res.get("eta_RH_err_m")),
        "n_4nb_gt_Sc": n_4nb,
        "frac_4nb_gt_Sc_pct": frac_4nb_pct,
        "mean_H_final_m": mean_h,
        "max_H_final_m": max_h,
        "total_diff_substeps": diff_substeps,
        "wall_s": finite_or_none(solver_res.get("wall_s")),
        "hard_guard_pass": hard_guard_pass,
        "status_badge": badge,
    }


# ---------------------------------------------------------------------------
# Track 2 (B9-NEARFLAT) Evaluation (Strictly Scale-Free ONLY!)
# ---------------------------------------------------------------------------
def compute_track2_intrinsic_metrics(
    eta: np.ndarray,
    *,
    s_crit: float,
    solver: str,
    solver_res: Mapping[str, Any],
    dx: float = DX_M,
) -> tuple[dict[str, Any], np.ndarray, np.ndarray, np.ndarray]:
    """Compute site-independent emergent watershed morphometry & spectral isotropy on 240x240."""
    z = np.asarray(eta, dtype=np.float64)
    ny, nx = z.shape
    topo = d8_topology(z, dx=dx)
    em = extract_emergent_closed_catchments(z, topo, dx=dx)
    if em["n_emergent_ge2"] >= 1:
        morph, zn_em, slp_em = compute_catchment_morphometrics(
            z, topo, em["union_mask"], em["selected_masks"], dx=dx
        )
    else:
        intr = np.ones((ny, nx), dtype=bool)
        intr[0, :] = intr[-1, :] = intr[:, 0] = intr[:, -1] = False
        morph, zn_em, slp_em = compute_catchment_morphometrics(z, topo, intr, [intr], dx=dx)

    iso_full = compute_e_grid_iso_decomposition(z[1:-1, 1:-1])
    c0_y = max(1, (ny - 160) // 2)
    c0_x = max(1, (nx - 160) // 2)
    iso_crop = compute_e_grid_iso_decomposition(z[c0_y : c0_y + 160, c0_x : c0_x + 160])
    flute_psd = compute_flute_4_8_excess(z[1:-1, 1:-1], dx=dx)

    diag = solver_res.get("diag") or {}
    fdiag = solver_res.get("fv_diag") or {}
    n_4nb = compute_steep_slope_count(z, dx, dx, s_crit)
    cum_mass = finite_or_none(diag.get("cumulative_rel_mass_residual"))
    step_mass = finite_or_none(diag.get("max_step_rel_mass_residual"))
    max_h = finite_or_none(diag.get("max_H_final"))
    diff_substeps = int(diag.get("total_diff_substeps") or 0)
    diag_ok = int(diag.get("ok") or 0)
    finite_ok = bool(solver_res.get("finite_ok", False))
    ring_err = finite_or_none(solver_res.get("ring_err_m"))

    fv_mesh_ok = True
    if solver == "PERM_4A1":
        fv_mesh_ok = bool(
            fdiag.get("euler_chi") == 1
            and fdiag.get("n_neg_L_edges") == 0
            and fdiag.get("n_obtuse_outside") == 0
            and fdiag.get("n_missed_pixels") == 0
            and finite_or_none(fdiag.get("area_rel_err")) is not None
            and float(fdiag["area_rel_err"]) <= 1.0e-12
        )

    hard_guard_pass = bool(
        solver_res.get("ok") is True
        and diag_ok == 1
        and finite_ok
        and cum_mass is not None and cum_mass <= 1.0e-12
        and ring_err is not None and ring_err == 0.0
        and n_4nb == 0
        and fv_mesh_ok
    )

    out: dict[str, Any] = {
        "E_grid_iso_full": iso_full["E_grid_iso"],
        "E_grid_iso_crop160": iso_crop["E_grid_iso"],
        "cardinal_0_90_ratio": iso_full["cardinal_0_90_ratio"],
        "diagonal_45_135_ratio": iso_full["diagonal_45_135_ratio"],
        "beta_2D": flute_psd["beta_2D"],
        "flute": flute_psd["flute"],
        "n_emergent_ge2": int(em["n_emergent_ge2"]),
        "A_sub1_km2": float(em["A_sub1_km2"]),
        "R_sub1_m": float(em["R_sub1_m"]),
        "p95_minus_p05_m": morph["p95_minus_p05_m"],
        "slope_q50": morph["slope_q50"],
        "slope_q90": morph["slope_q90"],
        "slope_IQR": morph["slope_IQR"],
        "k_sn_045_m": morph["k_sn_045_m"],
        "k_sn_050_m": morph["k_sn_050_m"],
        "theta": morph["theta"],
        "Dd_km_per_km2": morph["Dd_km_per_km2"],
        "valley_2edt_med_m": morph["valley_2edt_med_m"],
        "hypsometric_integral": morph["hypsometric_integral"],
        "n_gt_1p25": int(morph["n_gt_1p25"]),
        "diag_ok": diag_ok,
        "finite_ok": finite_ok,
        "cum_rel_mass_residual": cum_mass,
        "max_step_rel_mass_residual": step_mass,
        "ring_err_m": ring_err,
        "eta_RH_err_m": finite_or_none(solver_res.get("eta_RH_err_m")),
        "n_4nb_gt_Sc": n_4nb,
        "max_H_final_m": max_h,
        "total_diff_substeps": diff_substeps,
        "wall_s": finite_or_none(solver_res.get("wall_s")),
        "hard_guard_pass": hard_guard_pass,
    }
    assert_track2_firewall(out, context="compute_track2_intrinsic_metrics")
    return out, zn_em, slp_em, em["sub1_mask"]


def _evaluate_g5_13_vs_sub_match(sim_m: Mapping[str, Any], obs_sub: Mapping[str, Any], w1_slp: float | None, w1_zn: float | None) -> dict[str, Any]:
    """Generalized 13-metric scale-matched G5 diagnostic against site's frozen M_SUB_MATCH."""
    def _band_ratio(val: Any, ref: Any, lo: float, hi: float) -> bool:
        fv, fr = finite_or_none(val), finite_or_none(ref)
        if fv is None or fr is None or fr <= 1e-12:
            return False
        r = fv / fr
        return lo <= r <= hi

    def _band_abs(val: Any, ref: Any, tol: float) -> bool:
        fv, fr = finite_or_none(val), finite_or_none(ref)
        return fv is not None and fr is not None and abs(fv - fr) <= tol

    s50_ref = finite_or_none(obs_sub.get("slope_q50")) or 0.3
    s90_ref = finite_or_none(obs_sub.get("slope_q90")) or 0.5
    checks = {
        "R_sub1_within_35pct": _band_ratio(sim_m.get("R_sub1_m"), obs_sub.get("R_basin_m"), 0.65, 1.35),
        "p95_p05_within_35pct": _band_ratio(sim_m.get("p95_minus_p05_m"), obs_sub.get("p95_minus_p05_m"), 0.65, 1.35),
        "W1_z_norm_sub_le_0p10": (w1_zn is not None and w1_zn <= 0.10),
        "W1_slope_sub_le_0p10": (w1_slp is not None and w1_slp <= 0.10),
        "HI_within_0p12": _band_abs(sim_m.get("hypsometric_integral"), obs_sub.get("hypsometric_integral"), 0.12),
        "slope_q50_within_band": _band_abs(sim_m.get("slope_q50"), s50_ref, max(0.05, 0.22 * s50_ref)),
        "slope_q90_within_band": _band_abs(sim_m.get("slope_q90"), s90_ref, max(0.07, 0.22 * s90_ref)),
        "slope_IQR_within_35pct": _band_ratio(sim_m.get("slope_IQR"), obs_sub.get("slope_IQR"), 0.65, 1.35),
        "n_gt_1p25_eq_0": (sim_m.get("n_gt_1p25") == 0 and (sim_m.get("n_emergent_ge2") or 0) >= 1),
        "Dd_within_20pct": _band_ratio(sim_m.get("Dd_km_per_km2"), obs_sub.get("Dd_km_per_km2"), 0.80, 1.20),
        "Lv_within_25pct": _band_ratio(sim_m.get("valley_2edt_med_m"), obs_sub.get("L_v_m"), 0.75, 1.25),
        "ksn_045_within_35pct": _band_ratio(sim_m.get("k_sn_045_m"), obs_sub.get("k_sn_045_m"), 0.65, 1.35),
        "theta_in_fluvial_band": (
            finite_or_none(sim_m.get("theta")) is not None
            and 0.30 <= float(sim_m["theta"]) <= 0.70
        ),
    }
    return {
        "G5_n_passed_of_13_sub": sum(1 for v in checks.values() if v),
        "G5_checks_sub": checks,
    }


def score_track2_against_site(
    intrinsic: Mapping[str, Any],
    zn_em: np.ndarray,
    slp_em: np.ndarray,
    site_dem: Mapping[str, Any],
    obs_dist: Mapping[str, Any],
    *,
    solver: str,
    param_regime: str,
    seed_id: str,
    shared_realization_id: str | None = None,
) -> dict[str, Any]:
    """Score one Track 2 emergent seed against frozen M_SUB_MATCH (primary) and M_BASIN (macro context)."""
    entry = site_dem["site_entry"]
    obs_sub = entry["morphometry"]["M_SUB_MATCH_equal_weight_mean"]
    obs_bas = entry["morphometry"]["M_BASIN"]

    # Primary: pooled M_SUB_MATCH (z_norm normalized per subcatchment, matching CP116B EC_NEIGHBORS_AB)
    w1_slp_sub = w1_distance_1d(slp_em, obs_dist["sub_slope"])
    w1_zn_sub = w1_distance_1d(zn_em, obs_dist["sub_z_norm"])

    # Companion diagnostic (NB-2): equal-weight mean of per-subcatchment W1
    per_slp_w1 = [w1_distance_1d(slp_em, s_arr) for s_arr in obs_dist.get("per_sub_slope", [])]
    per_zn_w1 = [w1_distance_1d(zn_em, z_arr) for z_arr in obs_dist.get("per_sub_z_norm", [])]
    good_ps = [v for v in per_slp_w1 if v is not None]
    good_pz = [v for v in per_zn_w1 if v is not None]
    w1_slp_sub_eqmean = float(np.mean(good_ps)) if good_ps else w1_slp_sub
    w1_zn_sub_eqmean = float(np.mean(good_pz)) if good_pz else w1_zn_sub

    w1_slp_bas = w1_distance_1d(slp_em, obs_dist["basin_slope"])
    w1_zn_bas = w1_distance_1d(zn_em, obs_dist["basin_z_norm"])

    r_sim = float(intrinsic["R_sub1_m"])
    r_obs_sub = float(obs_sub["R_basin_m"])
    r_obs_bas = float(obs_bas["R_basin_m"])
    rel_r_sub = (r_sim - r_obs_sub) / r_obs_sub if r_obs_sub > 1e-12 else None
    rel_r_bas = (r_sim - r_obs_bas) / r_obs_bas if r_obs_bas > 1e-12 else None

    s50_sim = finite_or_none(intrinsic.get("slope_q50"))
    iqr_sim = finite_or_none(intrinsic.get("slope_IQR"))
    ksn45_sim = finite_or_none(intrinsic.get("k_sn_045_m"))
    ksn50_sim = finite_or_none(intrinsic.get("k_sn_050_m"))

    s50_err_sub = (s50_sim - float(obs_sub["slope_q50"])) if s50_sim is not None else None
    iqr_err_sub = (iqr_sim - float(obs_sub["slope_IQR"])) if iqr_sim is not None else None
    ksn45_obs_sub = finite_or_none(obs_sub.get("k_sn_045_m"))
    ksn50_obs_sub = finite_or_none(obs_sub.get("k_sn_050_m"))
    ksn_ratio_sub = (ksn45_sim / ksn45_obs_sub) if (ksn45_sim is not None and ksn45_obs_sub and ksn45_obs_sub > 1e-12) else None
    ksn50_ratio_sub = (ksn50_sim / ksn50_obs_sub) if (ksn50_sim is not None and ksn50_obs_sub and ksn50_obs_sub > 1e-12) else None

    g5 = _evaluate_g5_13_vs_sub_match(intrinsic, obs_sub, w1_slp_sub, w1_zn_sub)

    row: dict[str, Any] = {
        "track": "TRACK2_B9_NEARFLAT",
        "site_id": str(entry["site_id"]),
        "candidate_id": str(entry["candidate_id"]),
        "name": str(entry["name"]),
        "split": str(entry["split"]),
        "split_group": str(entry["split_group"]),
        "param_regime": str(param_regime),
        "solver": str(solver),
        "seed_id": str(seed_id),
        "shared_realization_id": shared_realization_id,
        "M_SUB_MATCH_tag": str(entry["morphometry"]["M_SUB_MATCH_tag"]),
        "M_SUB_MATCH_w1_convention": "POOLED_PER_SUB_ZNORM",
        "R_obs_sub_m": r_obs_sub,
        "slope_q50_obs_sub": float(obs_sub["slope_q50"]),
        "slope_IQR_obs_sub": float(obs_sub["slope_IQR"]),
        "k_sn_045_obs_sub": ksn45_obs_sub,
        "k_sn_050_obs_sub": ksn50_obs_sub,
        **{k: v for k, v in intrinsic.items()},
        "W1_slope_sub": w1_slp_sub,
        "W1_z_norm_sub": w1_zn_sub,
        "W1_slope_sub_eqmean": w1_slp_sub_eqmean,
        "W1_z_norm_sub_eqmean": w1_zn_sub_eqmean,
        "rel_R_err_sub": rel_r_sub,
        "abs_rel_R_err_sub": abs(rel_r_sub) if rel_r_sub is not None else None,
        "slope_q50_err_sub": s50_err_sub,
        "slope_IQR_err_sub": iqr_err_sub,
        "k_sn_ratio_sub": ksn_ratio_sub,
        "k_sn_050_ratio_sub": ksn50_ratio_sub,
        "G5_n_passed_of_13_sub": int(g5["G5_n_passed_of_13_sub"]),
        # Macro-scale M_BASIN strictly labeled MACRO_CONTEXT_ONLY
        "macro_context_label": "MACRO_CONTEXT_ONLY",
        "R_obs_basin_macro_context_m": r_obs_bas,
        "W1_slope_basin": w1_slp_bas,
        "W1_z_norm_basin": w1_zn_bas,
        "rel_R_err_basin": rel_r_bas,
    }
    assert_track2_firewall(row, context="score_track2_against_site")
    return row


def aggregate_track2_site_cohort(seed_rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate 3-seed (s_1..s_3) Track 2 cohort for a single (site_id, solver, param_regime)."""
    if not seed_rows:
        raise GuardError("Cannot aggregate empty Track 2 seed cohort")
    r0 = seed_rows[0]
    cohort_metrics = (
        "E_grid_iso_full", "E_grid_iso_crop160", "beta_2D", "flute",
        "R_sub1_m", "p95_minus_p05_m", "slope_q50", "slope_IQR",
        "k_sn_045_m", "k_sn_050_m", "Dd_km_per_km2", "hypsometric_integral",
        "W1_slope_sub", "W1_z_norm_sub", "W1_slope_sub_eqmean", "W1_z_norm_sub_eqmean",
        "rel_R_err_sub", "abs_rel_R_err_sub",
        "slope_q50_err_sub", "slope_IQR_err_sub", "k_sn_ratio_sub", "k_sn_050_ratio_sub",
        "G5_n_passed_of_13_sub", "W1_slope_basin", "rel_R_err_basin", "wall_s",
    )
    out: dict[str, Any] = {
        "track": "TRACK2_B9_NEARFLAT",
        "site_id": str(r0["site_id"]),
        "candidate_id": str(r0["candidate_id"]),
        "name": str(r0["name"]),
        "split": str(r0["split"]),
        "split_group": str(r0["split_group"]),
        "param_regime": str(r0["param_regime"]),
        "solver": str(r0["solver"]),
        "n_seeds": len(seed_rows),
        "shared_realization_id": r0.get("shared_realization_id"),
        "M_SUB_MATCH_w1_convention": "POOLED_PER_SUB_ZNORM",
        "macro_context_label": "MACRO_CONTEXT_ONLY",
        "R_obs_sub_m": r0.get("R_obs_sub_m"),
        "slope_q50_obs_sub": r0.get("slope_q50_obs_sub"),
        "slope_IQR_obs_sub": r0.get("slope_IQR_obs_sub"),
        "k_sn_045_obs_sub": r0.get("k_sn_045_obs_sub"),
        "k_sn_050_obs_sub": r0.get("k_sn_050_obs_sub"),
        "hard_guard_pass": all(bool(r.get("hard_guard_pass")) for r in seed_rows),
        "max_cum_rel_mass_residual": max(
            (finite_or_none(r.get("cum_rel_mass_residual")) or 1.0) for r in seed_rows
        ),
        "max_step_rel_mass_residual": max(
            (finite_or_none(r.get("max_step_rel_mass_residual")) or 1.0) for r in seed_rows
        ),
        "max_ring_err_m": max((finite_or_none(r.get("ring_err_m")) or 1.0) for r in seed_rows),
        "max_n_4nb_gt_Sc": max(int(r.get("n_4nb_gt_Sc") or 0) for r in seed_rows),
    }
    for mk in cohort_metrics:
        vals = [finite_or_none(r.get(mk)) for r in seed_rows]
        good = [v for v in vals if v is not None]
        if good:
            arr = np.asarray(good, dtype=np.float64)
            m = float(np.mean(arr))
            sd = float(np.std(arr, ddof=1)) if arr.size >= 2 else 0.0
            cv = (100.0 * sd / abs(m)) if abs(m) > 1e-12 else 0.0
            out[mk] = m
            out[f"{mk}_std"] = sd
            out[f"{mk}_cv_pct"] = cv
        else:
            out[mk] = None
            out[f"{mk}_std"] = None
            out[f"{mk}_cv_pct"] = None

    e_full = finite_or_none(out.get("E_grid_iso_full"))
    e_crop = finite_or_none(out.get("E_grid_iso_crop160"))
    w1_s = finite_or_none(out.get("W1_slope_sub"))
    w1_z = finite_or_none(out.get("W1_z_norm_sub"))
    iso_pass = bool(e_full is not None and e_full <= 1.25 and e_crop is not None and e_crop <= 1.25)
    morph_pass = bool(w1_s is not None and w1_s <= 0.10 and w1_z is not None and w1_z <= 0.10)
    out["iso_pass"] = iso_pass
    out["morph_pass"] = morph_pass
    if not out["hard_guard_pass"]:
        out["status_badge"] = "GUARD_FAIL"
    elif iso_pass and morph_pass:
        out["status_badge"] = "PASS"
    elif iso_pass and not morph_pass:
        out["status_badge"] = "ISO_PASS_MORPH_GAP"
    else:
        out["status_badge"] = "FAIL"

    assert_track2_firewall(out, context="aggregate_track2_site_cohort")
    return out


# ---------------------------------------------------------------------------
# Aggregate Statistics, Paired Comparisons & MECE Verdict Evaluation
# ---------------------------------------------------------------------------
def _agg_one_group(
    rows_by_site: Mapping[str, Mapping[str, Any]],
    site_list: Sequence[str],
    metric_specs: Sequence[tuple[str, str]],
) -> dict[str, Any]:
    """Compute median, IQR, mean, worst-site (+ ID/name) & pass/fail/incomplete counters."""
    n_expected = len(site_list)
    present = [rows_by_site[s] for s in site_list if s in rows_by_site]
    n_completed = len(present)
    n_incomplete = n_expected - n_completed
    n_guard_fail = sum(1 for r in present if not bool(r.get("hard_guard_pass", False)))
    n_pass = sum(1 for r in present if r.get("status_badge") == "PASS")
    n_fail = n_completed - n_pass

    metrics_out: dict[str, Any] = {}
    for mk, direction in metric_specs:
        pairs: list[tuple[float, str, str]] = []
        for s in site_list:
            if s not in rows_by_site:
                continue
            r = rows_by_site[s]
            v = finite_or_none(r.get(mk))
            if v is not None:
                pairs.append((v, s, str(r.get("name", SITE_SHORT_LABELS.get(s, s)))))
        if not pairs:
            metrics_out[mk] = {
                "n": 0, "median": None, "q25": None, "q75": None, "iqr": None, "mean": None,
                "worst_value": None, "worst_site_id": None, "worst_site_name": None,
            }
            continue
        vals = np.asarray([p[0] for p in pairs], dtype=np.float64)
        q25 = float(np.percentile(vals, 25.0))
        q50 = float(np.percentile(vals, 50.0))
        q75 = float(np.percentile(vals, 75.0))
        worst = max(pairs, key=lambda x: x[0]) if direction == "lower_better" else min(pairs, key=lambda x: x[0])
        metrics_out[mk] = {
            "n": len(pairs),
            "median": q50,
            "q25": q25,
            "q75": q75,
            "iqr": q75 - q25,
            "mean": float(np.mean(vals)),
            "worst_value": float(worst[0]),
            "worst_site_id": worst[1],
            "worst_site_name": worst[2],
        }

    return {
        "n_expected": n_expected,
        "n_completed": n_completed,
        "n_incomplete": n_incomplete,
        "n_pass": n_pass,
        "n_fail": n_fail,
        "n_guard_fail": n_guard_fail,
        "metrics": metrics_out,
    }


def compute_aggregate_stats(
    rows: Sequence[Mapping[str, Any]],
    metric_specs: Sequence[tuple[str, str]],
) -> dict[str, Any]:
    """Compute DEV-3, HOLDOUT-6, and ALL-9 aggregate stats with mandatory INCOMPLETE stamping."""
    rows_by_site = {str(r["site_id"]): r for r in rows}
    dev3 = _agg_one_group(rows_by_site, DEV_3_SITES, metric_specs)
    hold6 = _agg_one_group(rows_by_site, HOLDOUT_6_SITES, metric_specs)
    all9 = _agg_one_group(rows_by_site, ALL_9_SITES, metric_specs)
    complete = (all9["n_completed"] == 9 and hold6["n_completed"] == 6)
    status = (
        "COMPLETE (9/9 SITES)"
        if complete
        else f"STATUS: INCOMPLETE ({all9['n_completed']}/9 SITES — NO 9-SITE CLAIM PERMITTED)"
    )
    return {
        "is_complete_9_of_9": complete,
        "completeness_banner": status,
        "DEV-3": dev3,
        "HOLDOUT-6": hold6,
        "ALL-9": all9,
    }


def compute_paired_comparison(
    rows_cand: Sequence[Mapping[str, Any]],
    rows_base: Sequence[Mapping[str, Any]],
    metric_specs: Sequence[tuple[str, str]],
    tie_rel_tol: float = 0.02,
) -> dict[str, Any]:
    """Paired cand - base median delta, worst-site delta, and win/tie/loss counts across splits."""
    c_map = {str(r["site_id"]): r for r in rows_cand}
    b_map = {str(r["site_id"]): r for r in rows_base}
    out: dict[str, Any] = {}
    for gname, slist in (("DEV-3", DEV_3_SITES), ("HOLDOUT-6", HOLDOUT_6_SITES), ("ALL-9", ALL_9_SITES)):
        g_res: dict[str, Any] = {}
        for mk, direction in metric_specs:
            deltas: list[tuple[float, str]] = []
            wins = ties = losses = 0
            for s in slist:
                if s not in c_map or s not in b_map:
                    continue
                vc = finite_or_none(c_map[s].get(mk))
                vb = finite_or_none(b_map[s].get(mk))
                if vc is None or vb is None:
                    continue
                d = vc - vb
                deltas.append((d, s))
                denom = max(abs(vb), 1e-12)
                rel = abs(d) / denom
                if rel <= tie_rel_tol:
                    ties += 1
                elif (direction == "lower_better" and d < 0.0) or (direction == "higher_better" and d > 0.0):
                    wins += 1
                else:
                    losses += 1
            if not deltas:
                g_res[mk] = {"n_paired": 0, "median_delta": None, "worst_delta": None, "worst_site_id": None, "wins": 0, "ties": 0, "losses": 0}
            else:
                arr = np.asarray([x[0] for x in deltas], dtype=np.float64)
                w_pair = max(deltas, key=lambda x: x[0]) if direction == "lower_better" else min(deltas, key=lambda x: x[0])
                g_res[mk] = {
                    "n_paired": len(deltas),
                    "median_delta": float(np.median(arr)),
                    "worst_delta": float(w_pair[0]),
                    "worst_site_id": w_pair[1],
                    "wins": wins,
                    "ties": ties,
                    "losses": losses,
                }
        out[gname] = g_res
    return out


def evaluate_track1_mece_verdict(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Evaluate CP117A_R2 §5.1A Track 1 MECE verdict on primary HOLDOUT-6 + 9/9 guard gate."""
    by_s = {str(r["site_id"]): r for r in rows}
    complete = len(by_s) == 9 and all(s in by_s for s in ALL_9_SITES)
    if not complete:
        return {
            "verdict": f"INCOMPLETE ({len(by_s)}/9)",
            "is_complete": False,
            "G_num": False,
            "P_skill": False,
            "P_rob": False,
        }
    g_num = all(bool(by_s[s].get("hard_guard_pass")) for s in ALL_9_SITES)
    hold_rows = [by_s[s] for s in HOLDOUT_6_SITES]
    med_delta_rmse = float(np.median([float(r["Delta_RMSE_vs_B0_m"]) for r in hold_rows]))
    med_f1 = float(np.median([float(r["F1_50m"]) for r in hold_rows]))
    med_f1_b0 = float(np.median([float(r["F1_50m_B0"]) for r in hold_rows]))
    p_skill = bool(med_delta_rmse < 0.0 and med_f1 > med_f1_b0)

    n_regress_gt5 = sum(1 for r in hold_rows if float(r["Delta_RMSE_pct"]) > 5.0)
    e_isos = [finite_or_none(r.get("E_grid_iso_basin")) for r in hold_rows]
    med_e_iso = float(np.median([v for v in e_isos if v is not None])) if all(v is not None for v in e_isos) else 999.0
    p_rob = bool(n_regress_gt5 <= 1 and med_e_iso <= 1.25)

    return {
        "verdict": classify_track1_mece(g_num, p_skill, p_rob),
        "is_complete": True,
        "G_num": g_num,
        "P_skill": p_skill,
        "P_rob": p_rob,
        "holdout6_median_Delta_RMSE_m": med_delta_rmse,
        "holdout6_median_F1_50m": med_f1,
        "holdout6_median_F1_50m_B0": med_f1_b0,
        "holdout6_n_regress_gt_5pct": n_regress_gt5,
        "holdout6_median_E_grid_iso": med_e_iso,
    }


def evaluate_track2_mece_verdict(cohort_rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Evaluate CP117A_R2 §5.1B Track 2 MECE verdict (isotropy decoupled from morphometry)."""
    by_s = {str(r["site_id"]): r for r in cohort_rows}
    complete = len(by_s) == 9 and all(s in by_s for s in ALL_9_SITES)
    if not complete:
        out = {
            "verdict": f"INCOMPLETE ({len(by_s)}/9)",
            "is_complete": False,
            "G_num": False,
            "P_iso": False,
            "P_morph": False,
        }
        assert_track2_firewall(out, context="evaluate_track2_mece_verdict")
        return out
    g_num = all(bool(by_s[s].get("hard_guard_pass")) for s in ALL_9_SITES)
    hold_rows = [by_s[s] for s in HOLDOUT_6_SITES]
    p_iso = all(
        finite_or_none(r.get("E_grid_iso_full")) is not None
        and float(r["E_grid_iso_full"]) <= 1.25
        and finite_or_none(r.get("E_grid_iso_crop160")) is not None
        and float(r["E_grid_iso_crop160"]) <= 1.25
        for r in hold_rows
    )
    w1_s_vals = [finite_or_none(r.get("W1_slope_sub")) for r in hold_rows]
    w1_z_vals = [finite_or_none(r.get("W1_z_norm_sub")) for r in hold_rows]
    if all(v is not None for v in w1_s_vals) and all(v is not None for v in w1_z_vals):
        med_w1_s = float(np.median([float(v) for v in w1_s_vals]))
        med_w1_z = float(np.median([float(v) for v in w1_z_vals]))
        worst_w1_s = float(max(float(v) for v in w1_s_vals))
        p_morph = bool(med_w1_s <= 0.10 and med_w1_z <= 0.10 and worst_w1_s <= 0.18)
    else:
        med_w1_s = med_w1_z = worst_w1_s = None
        p_morph = False

    out = {
        "verdict": classify_track2_mece(g_num, p_iso, p_morph),
        "is_complete": True,
        "G_num": g_num,
        "P_iso": p_iso,
        "P_morph": p_morph,
        "holdout6_median_W1_slope_sub": med_w1_s,
        "holdout6_median_W1_z_norm_sub": med_w1_z,
        "holdout6_worst_W1_slope_sub": worst_w1_s,
    }
    assert_track2_firewall(out, context="evaluate_track2_mece_verdict")
    return out


# ---------------------------------------------------------------------------
# Headless Matplotlib Media Engine (NB-5 Shared Batch Font Cache, 0 /tmp Leftovers)
# ---------------------------------------------------------------------------
_ACTIVE_MPL_BATCH_DIR: str | None = None


@contextmanager
def matplotlib_media_batch() -> Iterator[None]:
    """Share ONE cleaned-up temporary MPLCONFIGDIR across a batch of renders (closes NB-5)."""
    global _ACTIVE_MPL_BATCH_DIR
    if _ACTIVE_MPL_BATCH_DIR is not None:
        yield
        return
    prev = os.environ.get("MPLCONFIGDIR")
    with tempfile.TemporaryDirectory(prefix="cp117c_r2_mpl_") as td:
        _ACTIVE_MPL_BATCH_DIR = td
        os.environ["MPLCONFIGDIR"] = td
        try:
            yield
        finally:
            try:
                import matplotlib.pyplot as plt_c
                plt_c.close("all")
            except Exception:
                pass
            _ACTIVE_MPL_BATCH_DIR = None
            if prev is None:
                os.environ.pop("MPLCONFIGDIR", None)
            else:
                os.environ["MPLCONFIGDIR"] = prev


@contextmanager
def _matplotlib_agg() -> Iterator[tuple[Any, Any, Any]]:
    """Load headless matplotlib, reusing active batch MPLCONFIGDIR or creating/cleaning a temp one."""
    if _ACTIVE_MPL_BATCH_DIR is not None:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.colors import LightSource, TwoSlopeNorm
        try:
            yield plt, LightSource, TwoSlopeNorm
        finally:
            plt.close("all")
        return

    with matplotlib_media_batch():
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.colors import LightSource, TwoSlopeNorm
        try:
            yield plt, LightSource, TwoSlopeNorm
        finally:
            plt.close("all")


def _fmt(v: Any, spec: str = ".2f", na: str = "NA") -> str:
    f = finite_or_none(v)
    return format(f, spec) if f is not None else na


def _badge_color(badge: str) -> tuple[str, str]:
    b = str(badge).upper()
    if b == "PASS":
        return "#1B7837", "#E6F5E9"
    if b == "ISO_PASS_MORPH_GAP":
        return "#B35900", "#FFF3E0"
    if b in ("FAIL", "GUARD_FAIL"):
        return "#C62828", "#FFEBEE"
    return "#555555", "#ECEFF1"


def _solver_display(solver_key: str) -> str:
    return SOLVER_DISPLAY_NAMES.get(str(solver_key), str(solver_key))


def _save_png_within_cap(fig: Any, out_path: Path, max_bytes: int, initial_dpi: int) -> dict[str, Any]:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    dpi = int(initial_dpi)
    while dpi >= 72:
        fig.savefig(out_path, dpi=dpi, facecolor="white")
        sz = out_path.stat().st_size
        if sz <= max_bytes:
            return {"path": str(out_path), "bytes": sz, "dpi": dpi}
        dpi = int(dpi * 0.85)
    raise GuardError(f"PNG {out_path.name} exceeded cap {max_bytes} B even at {dpi} DPI ({out_path.stat().st_size} B)")


def _shade_terrain(z: np.ndarray, ls: Any, cmap: Any, vmin: float, vmax: float, dx: float = DX_M) -> np.ndarray:
    z_clean = np.nan_to_num(np.asarray(z, dtype=np.float64), nan=vmin)
    if vmax <= vmin + 1e-9:
        vmax = vmin + 1.0
    return ls.shade(z_clean, cmap=cmap, blend_mode="soft", vmin=vmin, vmax=vmax, dx=dx, dy=dx)


def _extent_km(shape_ny_nx: tuple[int, int], dx: float = DX_M) -> list[float]:
    ny, nx = shape_ny_nx
    return [0.0, (nx - 1) * dx / 1000.0, 0.0, (ny - 1) * dx / 1000.0]


def render_track1_3x3_grid(
    out_path: Path,
    site_dems: Mapping[str, Mapping[str, Any]],
    sim_etas: Mapping[str, np.ndarray],
    rows_by_site: Mapping[str, Mapping[str, Any]],
    agg_stats: Mapping[str, Any],
    *,
    solver_label: str,
    param_regime: str,
    verdict_str: str,
) -> dict[str, Any]:
    """Class 1: Readable 3x3 paired cards (Ground Truth left | Simulation right, shared scale, worst-site border)."""
    with _matplotlib_agg() as (plt, LightSource, _):
        from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
        from matplotlib.patches import Rectangle

        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        fig = plt.figure(figsize=(18.5, 13.5), facecolor="white")
        outer = GridSpec(3, 3, figure=fig, left=0.025, right=0.985, top=0.885, bottom=0.068, wspace=0.12, hspace=0.35)

        h6_rmse = agg_stats["HOLDOUT-6"]["metrics"].get("RMSE_m", {})
        worst_h6_id = h6_rmse.get("worst_site_id")

        for idx, sid in enumerate(ALL_9_SITES):
            r_idx, c_idx = divmod(idx, 3)
            cell = outer[r_idx, c_idx]
            cell_bb = cell.get_position(fig)
            inner = GridSpecFromSubplotSpec(1, 2, subplot_spec=cell, wspace=0.06)
            ax_gt = fig.add_subplot(inner[0, 0])
            ax_sim = fig.add_subplot(inner[0, 1])

            sdem = site_dems[sid]
            obs = np.asarray(sdem["obsH_25m"], dtype=np.float64)
            m_b = np.asarray(sdem["M_BASIN"], dtype=bool)
            ext = _extent_km(obs.shape)
            vmin = float(np.min(obs[m_b]))
            vmax = float(np.max(obs[m_b]))

            rgb_gt = _shade_terrain(obs, ls, cmap, vmin, vmax)
            ax_gt.imshow(rgb_gt, origin="lower", extent=ext, aspect="equal")
            ax_gt.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.9], linestyles="--", origin="lower", extent=ext)
            ax_gt.set_title("Ground Truth (3DEP)", fontsize=7.8, pad=2)
            ax_gt.tick_params(labelsize=6.2, pad=1)

            row = rows_by_site.get(sid)
            if sid in sim_etas and row is not None:
                sim = np.asarray(sim_etas[sid], dtype=np.float64)
                rgb_sim = _shade_terrain(sim, ls, cmap, vmin, vmax)
                ax_sim.imshow(rgb_sim, origin="lower", extent=ext, aspect="equal")
                ax_sim.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.9], linestyles="--", origin="lower", extent=ext)
                badge = str(row.get("status_badge", "FAIL"))
                metrics_line = (
                    f"RMSE={_fmt(row.get('RMSE_m'), '.1f')}m ({_fmt(row.get('rel_RMSE_pct'), '.1f')}%) | "
                    f"dB0={_fmt(row.get('Delta_RMSE_vs_B0_m'), '+.1f')}m | "
                    f"F1={_fmt(row.get('F1_50m'), '.2f')} | E_iso={_fmt(row.get('E_grid_iso_basin'), '.2f')}"
                )
            else:
                ax_sim.set_facecolor("#F2F2F2")
                ax_sim.text(0.5, 0.5, "INCOMPLETE", ha="center", va="center", fontsize=10, fontweight="bold", color="#777777", transform=ax_sim.transAxes)
                ax_sim.set_xticks([])
                ax_sim.set_yticks([])
                badge = "INCOMPLETE"
                metrics_line = "No simulation run available yet"
            ax_sim.set_title(f"Simulation ({solver_label})", fontsize=7.8, pad=2)
            ax_sim.tick_params(labelsize=6.2, pad=1, labelleft=False)

            x0 = cell_bb.x0 - 0.012
            y0 = cell_bb.y0 - 0.027
            w_box = cell_bb.width + 0.022
            h_box = cell_bb.height + 0.058
            is_worst = (sid == worst_h6_id)
            edge_col = "#D62728" if is_worst else "#CCCCCC"
            lw_box = 2.6 if is_worst else 0.9
            fig.add_artist(Rectangle((x0, y0), w_box, h_box, fill=False, edgecolor=edge_col, linewidth=lw_box, transform=fig.transFigure))

            split_tag = "DEV-3" if sid in DEV_3_SITES else "HOLDOUT-6"
            fg_b, bg_b = _badge_color(badge)
            hdr = f"{sid} {SITE_SHORT_LABELS[sid]} [{split_tag}] | z:[{vmin:.0f},{vmax:.0f}] m"
            fig.text(x0 + 0.005, y0 + h_box - 0.013, hdr, fontsize=7.9, fontweight="bold", color="#D62728" if is_worst else "#111111")
            fig.text(
                x0 + w_box - 0.005, y0 + h_box - 0.013, badge, fontsize=7.2, fontweight="bold",
                ha="right", color=fg_b, bbox=dict(boxstyle="round,pad=0.16", facecolor=bg_b, edgecolor=fg_b, lw=0.8),
            )
            fig.text(x0 + 0.005, y0 + 0.004, metrics_line, fontsize=7.3, color="#222222")
            if is_worst:
                fig.text(
                    x0 + w_box - 0.005, y0 + 0.004, "WORST HOLDOUT", fontsize=6.9, fontweight="bold",
                    ha="right", color="#FFFFFF", bbox=dict(boxstyle="round,pad=0.15", facecolor="#D62728", edgecolor="#D62728", lw=0.6),
                )

        banner_comp = agg_stats["completeness_banner"]
        worst_txt = (
            f"WORST HOLDOUT: {worst_h6_id} ({SITE_SHORT_LABELS.get(worst_h6_id, worst_h6_id)}, "
            f"RMSE={_fmt(h6_rmse.get('worst_value'), '.1f')} m)"
            if worst_h6_id else "WORST HOLDOUT: NA"
        )
        fig.suptitle(
            f"BENCH-9SITE-V1 Track 1 (B9-DEM-RECON) — {_solver_display(solver_label)} | {param_regime} | Verdict: {verdict_str}\n"
            f"HOLDOUT-6 Median RMSE={_fmt(h6_rmse.get('median'), '.1f')} m (IQR={_fmt(h6_rmse.get('iqr'), '.1f')} m) | "
            f"{worst_txt} | {banner_comp}",
            fontsize=11.5, fontweight="bold", y=0.975,
        )
        fig.text(
            0.5, 0.012,
            "Fixed S1–S9 order (never reordered). Each card shares identical per-site elevation [z_min, z_max] terrain scale & UTM km extent. Dashed line = M_BASIN.",
            ha="center", fontsize=8.5, color="#444444",
        )
        return _save_png_within_cap(fig, out_path, GRID_3X3_PNG_CAP_BYTES, initial_dpi=GRID_3X3_INITIAL_DPI)


def render_track2_3x3_grid(
    out_path: Path,
    site_dems: Mapping[str, Mapping[str, Any]],
    sim_etas: Mapping[str, np.ndarray],
    cohort_by_site: Mapping[str, Mapping[str, Any]],
    agg_stats: Mapping[str, Any],
    *,
    solver_label: str,
    param_regime: str,
    verdict_str: str,
) -> dict[str, Any]:
    """Class 1: Track 2 (B9-NEARFLAT) 3x3 paired cards on shared non-clipping relief scale (scale-free only)."""
    with _matplotlib_agg() as (plt, LightSource, _):
        from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
        from matplotlib.patches import Rectangle

        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        fig = plt.figure(figsize=(18.5, 13.5), facecolor="white")
        outer = GridSpec(3, 3, figure=fig, left=0.025, right=0.985, top=0.885, bottom=0.068, wspace=0.12, hspace=0.35)

        h6_w1 = agg_stats["HOLDOUT-6"]["metrics"].get("W1_slope_sub", {})
        worst_h6_id = h6_w1.get("worst_site_id")
        max_clip_basin = 0.0
        max_clip_sub = 0.0

        for idx, sid in enumerate(ALL_9_SITES):
            r_idx, c_idx = divmod(idx, 3)
            cell = outer[r_idx, c_idx]
            cell_bb = cell.get_position(fig)
            inner = GridSpecFromSubplotSpec(1, 2, subplot_spec=cell, wspace=0.07)
            ax_gt = fig.add_subplot(inner[0, 0])
            ax_sim = fig.add_subplot(inner[0, 1])

            sdem = site_dems[sid]
            obs = np.asarray(sdem["obsH_25m"], dtype=np.float64)
            m_b = np.asarray(sdem["M_BASIN"], dtype=bool)
            m_sub = np.asarray(sdem["M_SUB_MATCH_UNION"], dtype=bool)
            obs_rel = np.maximum(0.0, obs - float(np.min(obs[m_b])))
            r_obs_sub = float(sdem["site_entry"]["morphometry"]["M_SUB_MATCH_equal_weight_mean"]["R_basin_m"])

            row = cohort_by_site.get(sid)
            sim = np.asarray(sim_etas[sid], dtype=np.float64) if sid in sim_etas else None
            r_sim_max = float(np.max(sim)) if sim is not None else r_obs_sub
            # HB-2 closure: anchor shared relief vmax to full M_BASIN relief so 0.0% of M_BASIN/M_SUB_MATCH clips white!
            vmax_shared = max(float(np.max(obs_rel[m_b])), float(r_sim_max), 50.0)
            clip_b = float(np.mean(obs_rel[m_b] > vmax_shared)) if np.any(m_b) else 0.0
            clip_s = float(np.mean(obs_rel[m_sub] > vmax_shared)) if np.any(m_sub) else 0.0
            max_clip_basin = max(max_clip_basin, clip_b)
            max_clip_sub = max(max_clip_sub, clip_s)

            ext_gt = _extent_km(obs.shape)
            rgb_gt = _shade_terrain(obs_rel, ls, cmap, 0.0, vmax_shared)
            ax_gt.imshow(rgb_gt, origin="lower", extent=ext_gt, aspect="equal")
            ax_gt.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.8], linestyles="--", origin="lower", extent=ext_gt)
            ax_gt.contour(m_sub.astype(float), levels=[0.5], colors=["#00E5FF"], linewidths=[1.1], origin="lower", extent=ext_gt)
            ax_gt.set_title("Ground Truth (UNALIGNED)", fontsize=7.6, pad=2)
            ax_gt.tick_params(labelsize=6.2, pad=1)

            if sim is not None and row is not None:
                ext_sim = _extent_km(sim.shape)
                rgb_sim = _shade_terrain(np.maximum(0.0, sim), ls, cmap, 0.0, vmax_shared)
                ax_sim.imshow(rgb_sim, origin="lower", extent=ext_sim, aspect="equal")
                badge = str(row.get("status_badge", "FAIL"))
                metrics_line = (
                    f"W1s={_fmt(row.get('W1_slope_sub'), '.3f')}±{_fmt(row.get('W1_slope_sub_std'), '.3f')} | "
                    f"W1z={_fmt(row.get('W1_z_norm_sub'), '.3f')} | "
                    f"R={_fmt(row.get('R_sub1_m'), '.0f')}/{r_obs_sub:.0f}m | "
                    f"E={_fmt(row.get('E_grid_iso_full'), '.2f')}/{_fmt(row.get('E_grid_iso_crop160'), '.2f')}"
                )
            else:
                ax_sim.set_facecolor("#F2F2F2")
                ax_sim.text(0.5, 0.5, "INCOMPLETE", ha="center", va="center", fontsize=10, fontweight="bold", color="#777777", transform=ax_sim.transAxes)
                ax_sim.set_xticks([])
                ax_sim.set_yticks([])
                badge = "INCOMPLETE"
                metrics_line = "No simulation cohort available yet"
            ax_sim.set_title(f"Emergent {solver_label} (0% B0)", fontsize=7.6, pad=2)
            ax_sim.tick_params(labelsize=6.2, pad=1)

            x0 = cell_bb.x0 - 0.012
            y0 = cell_bb.y0 - 0.027
            w_box = cell_bb.width + 0.022
            h_box = cell_bb.height + 0.058
            is_worst = (sid == worst_h6_id)
            edge_col = "#D62728" if is_worst else "#CCCCCC"
            lw_box = 2.6 if is_worst else 0.9
            fig.add_artist(Rectangle((x0, y0), w_box, h_box, fill=False, edgecolor=edge_col, linewidth=lw_box, transform=fig.transFigure))

            split_tag = "DEV-3" if sid in DEV_3_SITES else "HOLDOUT-6"
            fg_b, bg_b = _badge_color(badge)
            badge_disp = "ISO/GAP" if badge == "ISO_PASS_MORPH_GAP" else badge
            hdr = f"{sid} {SITE_SHORT_LABELS[sid]} [{split_tag}] | R:[0,{vmax_shared:.0f}] m"
            fig.text(x0 + 0.005, y0 + h_box - 0.013, hdr, fontsize=7.8, fontweight="bold", color="#D62728" if is_worst else "#111111")
            fig.text(
                x0 + w_box - 0.005, y0 + h_box - 0.013, badge_disp, fontsize=7.0, fontweight="bold",
                ha="right", color=fg_b, bbox=dict(boxstyle="round,pad=0.16", facecolor=bg_b, edgecolor=fg_b, lw=0.8),
            )
            fig.text(x0 + 0.005, y0 + 0.004, metrics_line, fontsize=7.0, color="#222222")
            if is_worst:
                fig.text(
                    x0 + w_box - 0.005, y0 + 0.004, "WORST HOLDOUT", fontsize=6.7, fontweight="bold",
                    ha="right", color="#FFFFFF", bbox=dict(boxstyle="round,pad=0.14", facecolor="#D62728", edgecolor="#D62728", lw=0.6),
                )

        banner_comp = agg_stats["completeness_banner"]
        worst_txt = (
            f"WORST HOLDOUT: {worst_h6_id} ({SITE_SHORT_LABELS.get(worst_h6_id, worst_h6_id)}, "
            f"W1_slope={_fmt(h6_w1.get('worst_value'), '.3f')})"
            if worst_h6_id else "WORST HOLDOUT: NA"
        )
        fig.suptitle(
            f"BENCH-9SITE-V1 Track 2 (B9-NEARFLAT, Scale-Free Only) — {_solver_display(solver_label)} | {param_regime} | Verdict: {verdict_str}\n"
            f"HOLDOUT-6 Median W1(slope)={_fmt(h6_w1.get('median'), '.3f')} (IQR={_fmt(h6_w1.get('iqr'), '.3f')}) | "
            f"{worst_txt} | {banner_comp}",
            fontsize=11.3, fontweight="bold", y=0.975,
        )
        fig.text(
            0.5, 0.012,
            "Fixed S1–S9 order. Shared relief-above-outlet colorbar [0, max(R_basin_obs, R_sim)] m (0% clipping). Cyan = M_SUB_MATCH. ISO/GAP = ISO_PASS_MORPH_GAP. Scale-free metrics only.",
            ha="center", fontsize=8.3, color="#444444",
        )
        res = _save_png_within_cap(fig, out_path, GRID_3X3_PNG_CAP_BYTES, initial_dpi=GRID_3X3_INITIAL_DPI)
        res["max_clipped_frac_M_BASIN"] = max_clip_basin
        res["max_clipped_frac_M_SUB_MATCH"] = max_clip_sub
        return res


def render_track1_site_3panel(
    out_path: Path,
    site_dem: Mapping[str, Any],
    sim_eta: np.ndarray,
    primary_row: Mapping[str, Any],
    comparison_rows: Mapping[str, Mapping[str, Any]],
    *,
    param_regime: str,
    solver_label: str = "PERM_4A1",
    solver_sha12: str = "0d27d92cb0e7",
) -> dict[str, Any]:
    """Class 2: Zoomable Track 1 3-panel plate (Ground Truth | Simulation [solver_label] | Spatial Residual 0.0 m)."""
    with _matplotlib_agg() as (plt, LightSource, TwoSlopeNorm):
        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
        sim = np.asarray(sim_eta, dtype=np.float64)
        m_b = np.asarray(site_dem["M_BASIN"], dtype=bool)
        obs_ch = np.asarray(site_dem["OBS_DD_CH"], dtype=bool)
        sim_topo = d8_topology(sim, dx=DX_M)
        sim_ch = (sim_topo["A_m2"] >= 0.10e6) & m_b

        ext = _extent_km(obs.shape)
        vmin = float(np.min(obs[m_b]))
        vmax = float(np.max(obs[m_b]))
        r_obs = max(1.0, vmax - vmin)

        fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.8), facecolor="white")
        fig.subplots_adjust(left=0.045, right=0.96, top=0.82, bottom=0.25, wspace=0.22)

        # Panel 1: Ground Truth
        rgb_gt = _shade_terrain(obs, ls, cmap, vmin, vmax)
        axes[0].imshow(rgb_gt, origin="lower", extent=ext, aspect="equal")
        axes[0].contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[1.1], linestyles="--", origin="lower", extent=ext)
        axes[0].contour(obs_ch.astype(float), levels=[0.5], colors=["#004C99"], linewidths=[0.6], origin="lower", extent=ext)
        axes[0].set_title("Ground Truth (25 m 3DEP)", fontsize=10.5, fontweight="bold")
        axes[0].set_xlabel("Easting offset (km)", fontsize=8.5)
        axes[0].set_ylabel("Northing offset (km)", fontsize=8.5)

        # Panel 2: Simulation (parameterized solver_label — closes HB-3!)
        s_disp = _solver_display(solver_label)
        rgb_sim = _shade_terrain(sim, ls, cmap, vmin, vmax)
        axes[1].imshow(rgb_sim, origin="lower", extent=ext, aspect="equal")
        axes[1].contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[1.1], linestyles="--", origin="lower", extent=ext)
        axes[1].contour(sim_ch.astype(float), levels=[0.5], colors=["#004C99"], linewidths=[0.6], origin="lower", extent=ext)
        axes[1].set_title(f"Simulation ({s_disp})", fontsize=10.5, fontweight="bold")
        axes[1].set_xlabel("Easting offset (km)", fontsize=8.5)

        sm_elev = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=vmin, vmax=vmax))
        sm_elev.set_array([])
        cbar_e = fig.colorbar(sm_elev, ax=[axes[0], axes[1]], fraction=0.025, pad=0.02, shrink=0.88)
        cbar_e.set_label("Elevation (m NAVD88)", fontsize=8.5)

        # Panel 3: Spatial Residual (Simulation - Ground Truth) centered strictly at 0.0 m
        resid = np.where(m_b, sim - obs, np.nan)
        lim = max(50.0, 0.15 * r_obs)
        norm_r = TwoSlopeNorm(vmin=-lim, vcenter=0.0, vmax=lim)
        cmap_r = plt.cm.RdBu_r.copy()
        cmap_r.set_bad("#EFEFEF")
        im_r = axes[2].imshow(resid, origin="lower", extent=ext, aspect="equal", cmap=cmap_r, norm=norm_r)
        axes[2].contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[1.1], linestyles="--", origin="lower", extent=ext)
        axes[2].contour(obs_ch.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.55], origin="lower", extent=ext)
        axes[2].contour(sim_ch.astype(float), levels=[0.5], colors=["#00AA44"], linewidths=[0.55], origin="lower", extent=ext)
        axes[2].set_title("Spatial Residual (Simulation - Ground Truth)", fontsize=10.5, fontweight="bold")
        axes[2].set_xlabel("Easting offset (km)", fontsize=8.5)
        cbar_r = fig.colorbar(im_r, ax=axes[2], fraction=0.046, pad=0.03, shrink=0.88)
        cbar_r.set_label("Residual (m; 0.0 centered)", fontsize=8.5)

        sid = str(primary_row["site_id"])
        badge = str(primary_row.get("status_badge", "FAIL"))
        fg_b, bg_b = _badge_color(badge)
        fig.suptitle(
            f"{sid} {primary_row['name']} ({primary_row['split']}) — Track 1 B9-DEM-RECON | {s_disp} | {param_regime} | sha={solver_sha12}",
            fontsize=11.0, fontweight="bold", y=0.955,
        )
        fig.text(
            0.96, 0.945, badge, fontsize=9.5, fontweight="bold", ha="right", color=fg_b,
            bbox=dict(boxstyle="round,pad=0.25", facecolor=bg_b, edgecolor=fg_b, lw=1.0),
        )

        parts = [
            f"B0(IC_BC): RMSE={_fmt(primary_row.get('RMSE_B0_m'), '.1f')}m ({_fmt(primary_row.get('rel_RMSE_B0_pct'), '.1f')}%R), "
            f"F1={_fmt(primary_row.get('F1_50m_B0'), '.3f')}, sigma/Lv={_fmt(primary_row.get('sigma_IC_over_Lv'), '.2f')}",
            f"{solver_label} (shown): RMSE={_fmt(primary_row.get('RMSE_m'), '.1f')}m (dB0={_fmt(primary_row.get('Delta_RMSE_vs_B0_m'), '+.1f')}m, "
            f"SS={_fmt(primary_row.get('SS_B0'), '.3f')}), F1={_fmt(primary_row.get('F1_50m'), '.3f')}, "
            f"Chamfer={_fmt(primary_row.get('Chamfer_m'), '.1f')}m, W1s={_fmt(primary_row.get('W1_slope'), '.3f')}, E_iso={_fmt(primary_row.get('E_grid_iso_basin'), '.2f')}",
        ]
        for comp_key, cr in comparison_rows.items():
            if comp_key == solver_label or not cr:
                continue
            parts.append(
                f"{comp_key}: RMSE={_fmt(cr.get('RMSE_m'), '.1f')}m (dB0={_fmt(cr.get('Delta_RMSE_vs_B0_m'), '+.1f')}m), "
                f"F1={_fmt(cr.get('F1_50m'), '.3f')}, Chamfer={_fmt(cr.get('Chamfer_m'), '.1f')}m, E_iso={_fmt(cr.get('E_grid_iso_basin'), '.2f')}"
            )
        fig.text(0.5, 0.018, "\n".join(parts), ha="center", va="bottom", fontsize=7.8, family="monospace", color="#1A1A1A")
        return _save_png_within_cap(fig, out_path, SITE_PLATE_PNG_CAP_BYTES, initial_dpi=SITE_PLATE_INITIAL_DPI)


def render_track2_site_3panel(
    out_path: Path,
    site_dem: Mapping[str, Any],
    sim_eta_s1: np.ndarray,
    sub1_mask: np.ndarray,
    obs_slopes_sub: np.ndarray,
    p4a1_seed_slopes: Sequence[np.ndarray],
    e0_seed_slopes: Sequence[np.ndarray],
    primary_cohort: Mapping[str, Any],
    companion_cohort: Mapping[str, Any] | None,
    *,
    param_regime: str,
    solver_label: str = "PERM_4A1",
    solver_sha12: str = "0d27d92cb0e7",
) -> dict[str, Any]:
    """Class 2: Zoomable Track 2 3-panel plate — paired morphology CDF & relief diff (scale-free only)."""
    with _matplotlib_agg() as (plt, LightSource, _):
        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
        m_b = np.asarray(site_dem["M_BASIN"], dtype=bool)
        m_sub = np.asarray(site_dem["M_SUB_MATCH_UNION"], dtype=bool)
        obs_rel = np.maximum(0.0, obs - float(np.min(obs[m_b])))
        r_obs_sub = float(site_dem["site_entry"]["morphometry"]["M_SUB_MATCH_equal_weight_mean"]["R_basin_m"])

        sim = np.maximum(0.0, np.asarray(sim_eta_s1, dtype=np.float64))
        # HB-2 closure: anchor shared relief vmax to full M_BASIN relief -> 0.0% clipped pixels!
        vmax_shared = max(float(np.max(obs_rel[m_b])), float(np.max(sim)), 50.0)
        clip_b = float(np.mean(obs_rel[m_b] > vmax_shared)) if np.any(m_b) else 0.0
        clip_s = float(np.mean(obs_rel[m_sub] > vmax_shared)) if np.any(m_sub) else 0.0

        fig, axes = plt.subplots(1, 3, figsize=(15.8, 5.6), facecolor="white")
        fig.subplots_adjust(left=0.042, right=0.980, top=0.81, bottom=0.19, wspace=0.34)

        # Panel 1: Ground Truth (Observed Basin & M_SUB_MATCH, relief above outlet)
        ext_gt = _extent_km(obs.shape)
        axes[0].imshow(_shade_terrain(obs_rel, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_gt, aspect="equal")
        axes[0].contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[1.0], linestyles="--", origin="lower", extent=ext_gt)
        axes[0].contour(m_sub.astype(float), levels=[0.5], colors=["#00E5FF"], linewidths=[1.3], origin="lower", extent=ext_gt)
        axes[0].set_title("Ground Truth (Observed Basin & M_SUB_MATCH)", fontsize=9.8, fontweight="bold")
        axes[0].set_xlabel("Physical extent (km) — UNALIGNED TARGET", fontsize=8.2)
        axes[0].set_ylabel("Physical extent (km)", fontsize=8.2)

        # Panel 2: Emergent Simulation (parameterized solver_label — closes HB-3!)
        s_disp = _solver_display(solver_label)
        ext_sim = _extent_km(sim.shape)
        axes[1].imshow(_shade_terrain(sim, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_sim, aspect="equal")
        if sub1_mask is not None and np.any(sub1_mask):
            axes[1].contour(np.asarray(sub1_mask, dtype=float), levels=[0.5], colors=["#FFD600"], linewidths=[1.1], origin="lower", extent=ext_sim)
        axes[1].set_title(f"Emergent Simulation ({s_disp}, 0% B0)", fontsize=9.5, fontweight="bold")
        axes[1].set_xlabel("Physical extent (km, 6 x 6 km)", fontsize=8.2)

        sm_rel = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=0.0, vmax=vmax_shared))
        sm_rel.set_array([])
        cbar = fig.colorbar(sm_rel, ax=[axes[0], axes[1]], fraction=0.024, pad=0.02, shrink=0.88)
        cbar.set_label("Relief above outlet (m, shared scale)", fontsize=8.3)

        # Panel 3: Paired Morphology Distributions & Relief Diff (Strictly Scale-Free ONLY!)
        ax3 = axes[2]
        # NB-4: include both PERM_4A1 and E0_LOCKED seed slopes in s_max
        s_max = max(
            1.05,
            float(np.percentile(obs_slopes_sub, 99.0)) if obs_slopes_sub.size > 0 else 1.0,
            max((float(np.percentile(a, 99.0)) for a in p4a1_seed_slopes if a.size > 0), default=1.0),
            max((float(np.percentile(a, 99.0)) for a in e0_seed_slopes if a.size > 0), default=1.0),
        )
        grid_x = np.linspace(0.0, s_max, 250)

        def _cdf_band(arr_list: Sequence[np.ndarray]) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
            cdfs = []
            for a in arr_list:
                if a.size == 0:
                    continue
                sa = np.sort(a)
                cdfs.append(np.searchsorted(sa, grid_x, side="right") / float(sa.size))
            if not cdfs:
                return None
            M = np.vstack(cdfs)
            return np.mean(M, axis=0), np.min(M, axis=0), np.max(M, axis=0)

        if obs_slopes_sub.size > 0:
            so = np.sort(obs_slopes_sub)
            cdf_o = np.searchsorted(so, grid_x, side="right") / float(so.size)
            ax3.plot(grid_x, cdf_o, color="#111111", lw=2.2, label="Observed M_SUB_MATCH")
        b_fv = _cdf_band(p4a1_seed_slopes)
        if b_fv is not None:
            ax3.fill_between(grid_x, b_fv[1], b_fv[2], color="#1F77B4", alpha=0.22)
            ax3.plot(grid_x, b_fv[0], color="#1F77B4", lw=2.0, label="PERM_4A-1 (3-seed mean)")
        b_e0 = _cdf_band(e0_seed_slopes)
        if b_e0 is not None:
            ax3.fill_between(grid_x, b_e0[1], b_e0[2], color="#FF7F0E", alpha=0.16)
            ax3.plot(grid_x, b_e0[0], color="#FF7F0E", lw=1.6, ls="--", label="E0_LOCKED (3-seed mean)")

        ax3.set_xlim(0.0, s_max)
        ax3.set_ylim(0.0, 1.02)
        ax3.set_xlabel("Local Slope Magnitude (m/m)", fontsize=8.5)
        ax3.set_ylabel("Empirical CDF", fontsize=8.5)
        ax3.set_title("Paired Morphology Distributions & Relief Diff", fontsize=9.8, fontweight="bold")
        ax3.grid(True, alpha=0.25)
        ax3.legend(loc="lower right", fontsize=7.6, framealpha=0.92)

        callout = (
            f"Shown: {solver_label}\n"
            f"R_sub1: {_fmt(primary_cohort.get('R_sub1_m'), '.0f')} vs {r_obs_sub:.0f} m\n"
            f"p95-p05: {_fmt(primary_cohort.get('p95_minus_p05_m'), '.0f')} m\n"
            f"W1(slp): {_fmt(primary_cohort.get('W1_slope_sub'), '.3f')} ± {_fmt(primary_cohort.get('W1_slope_sub_std'), '.3f')}\n"
            f"W1(z):   {_fmt(primary_cohort.get('W1_z_norm_sub'), '.3f')}\n"
            f"E_iso:   {_fmt(primary_cohort.get('E_grid_iso_full'), '.2f')} / {_fmt(primary_cohort.get('E_grid_iso_crop160'), '.2f')}\n"
            f"G5_sub:  {_fmt(primary_cohort.get('G5_n_passed_of_13_sub'), '.1f')}/13"
        )
        ax3.text(
            0.03, 0.97, callout, transform=ax3.transAxes, va="top", ha="left",
            fontsize=7.3, family="monospace",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#F8FAFC", edgecolor="#94A3B8", lw=0.8),
        )

        sid = str(primary_cohort["site_id"])
        badge = str(primary_cohort.get("status_badge", "FAIL"))
        fg_b, bg_b = _badge_color(badge)
        fig.suptitle(
            f"{sid} {primary_cohort['name']} ({primary_cohort['split']}) — Track 2 B9-NEARFLAT | {s_disp} | {param_regime} | sha={solver_sha12}",
            fontsize=10.8, fontweight="bold", y=0.955,
        )
        fig.text(
            0.975, 0.945, badge, fontsize=9.0, fontweight="bold", ha="right", color=fg_b,
            bbox=dict(boxstyle="round,pad=0.25", facecolor=bg_b, edgecolor=fg_b, lw=1.0),
        )

        other_lbl = "E0_LOCKED" if solver_label == "PERM_4A1" else "PERM_4A1"
        footer = [
            f"{solver_label} (shown, 3-seed): W1_slp={_fmt(primary_cohort.get('W1_slope_sub'), '.3f')}, W1_z={_fmt(primary_cohort.get('W1_z_norm_sub'), '.3f')}, "
            f"s50={_fmt(primary_cohort.get('slope_q50'), '.3f')} (IQR={_fmt(primary_cohort.get('slope_IQR'), '.3f')}), "
            f"k_sn={_fmt(primary_cohort.get('k_sn_045_m'), '.1f')}, E_iso={_fmt(primary_cohort.get('E_grid_iso_full'), '.2f')}/{_fmt(primary_cohort.get('E_grid_iso_crop160'), '.2f')}",
        ]
        if companion_cohort:
            footer.append(
                f"{other_lbl} (3-seed): W1_slp={_fmt(companion_cohort.get('W1_slope_sub'), '.3f')}, W1_z={_fmt(companion_cohort.get('W1_z_norm_sub'), '.3f')}, "
                f"s50={_fmt(companion_cohort.get('slope_q50'), '.3f')} (IQR={_fmt(companion_cohort.get('slope_IQR'), '.3f')}), "
                f"k_sn={_fmt(companion_cohort.get('k_sn_045_m'), '.1f')}, E_iso={_fmt(companion_cohort.get('E_grid_iso_full'), '.2f')}/{_fmt(companion_cohort.get('E_grid_iso_crop160'), '.2f')}"
            )
        fig.text(0.5, 0.025, "\n".join(footer), ha="center", va="bottom", fontsize=7.8, family="monospace", color="#1A1A1A")
        res = _save_png_within_cap(fig, out_path, SITE_PLATE_PNG_CAP_BYTES, initial_dpi=SITE_PLATE_INITIAL_DPI)
        res["clipped_frac_M_BASIN"] = clip_b
        res["clipped_frac_M_SUB_MATCH"] = clip_s
        res["vmax_shared_m"] = vmax_shared
        return res


def render_track1_error_trend(
    out_path: Path,
    stage_order: Sequence[str],
    stage_rows_by_site: Mapping[str, Mapping[str, Mapping[str, Any]]],
    *,
    completeness_banner: str = "COMPLETE (9/9 SITES)",
) -> dict[str, Any]:
    """Class 3A: Strictly Track 1 (B9-DEM-RECON) error trend (RMSE_m, F1_50m, E_grid_iso_basin)."""
    with _matplotlib_agg() as (plt, _, _):
        fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.4), facecolor="white")
        fig.subplots_adjust(left=0.055, right=0.98, top=0.82, bottom=0.19, wspace=0.26)
        xs = np.arange(len(stage_order), dtype=np.float64)

        panel_cfg = [
            (axes[0], "RMSE_m", "Elevation RMSE (m)", "lower_better", None),
            (axes[1], "F1_50m", "Channel F1 (50 m, A>=0.10 km^2)", "higher_better", None),
            (axes[2], "E_grid_iso_basin", "Grid Isotropy E_grid_iso (M_BASIN)", "lower_better", 1.25),
        ]
        h6_colors = ["#1F77B4", "#2CA02C", "#9467BD", "#8C564B", "#E377C2", "#17BECF"]
        h6_cmap = {sid: h6_colors[i % len(h6_colors)] for i, sid in enumerate(HOLDOUT_6_SITES)}

        for ax, mk, ylabel, direction, guide in panel_cfg:
            all_vals: list[float] = []
            for sid in ALL_9_SITES:
                ys = [
                    finite_or_none((stage_rows_by_site.get(st, {}).get(sid) or {}).get(mk))
                    for st in stage_order
                ]
                if all(v is None for v in ys):
                    continue
                all_vals.extend(v for v in ys if v is not None)
                yarr = np.array([np.nan if v is None else v for v in ys], dtype=np.float64)
                if sid in DEV_3_SITES:
                    ax.plot(xs, yarr, color="#999999", ls="--", lw=1.0, alpha=0.55)
                else:
                    ax.plot(xs, yarr, color=h6_cmap[sid], lw=1.0, alpha=0.45)

            h6_med, h6_q25, h6_q75, dev_med, worst_v, worst_id = [], [], [], [], [], []
            for st in stage_order:
                st_map = stage_rows_by_site.get(st, {})
                hv = [(float(st_map[s][mk]), s) for s in HOLDOUT_6_SITES if s in st_map and finite_or_none(st_map[s].get(mk)) is not None]
                dv = [float(st_map[s][mk]) for s in DEV_3_SITES if s in st_map and finite_or_none(st_map[s].get(mk)) is not None]
                if hv:
                    vals = np.array([x[0] for x in hv], dtype=np.float64)
                    h6_med.append(float(np.median(vals)))
                    h6_q25.append(float(np.percentile(vals, 25.0)))
                    h6_q75.append(float(np.percentile(vals, 75.0)))
                    wp = max(hv, key=lambda x: x[0]) if direction == "lower_better" else min(hv, key=lambda x: x[0])
                    worst_v.append(wp[0])
                    worst_id.append(wp[1])
                else:
                    h6_med.append(np.nan)
                    h6_q25.append(np.nan)
                    h6_q75.append(np.nan)
                    worst_v.append(np.nan)
                    worst_id.append("")
                dev_med.append(float(np.median(dv)) if dv else np.nan)

            ax.fill_between(xs, h6_q25, h6_q75, color="#0B3D91", alpha=0.15, label="HOLDOUT-6 IQR")
            ax.plot(xs, h6_med, color="#0B3D91", lw=2.4, marker="o", ms=5.5, label="HOLDOUT-6 Median")
            ax.plot(xs, dev_med, color="#00897B", lw=1.8, ls="-.", marker="s", ms=4.5, label="DEV-3 Median")
            ax.plot(xs, worst_v, color="#D62728", lw=2.0, ls="--", marker="^", ms=5.5, label="HOLDOUT-6 Worst Site")
            for xi, wv, wid in zip(xs, worst_v, worst_id):
                if math.isfinite(wv) and wid:
                    ax.annotate(wid, (xi, wv), textcoords="offset points", xytext=(0, 6 if direction == "lower_better" else -11),
                                ha="center", fontsize=7.3, fontweight="bold", color="#D62728")
            if guide is not None:
                ax.axhline(guide, color="#2E7D32", ls=":", lw=1.4, label=f"Target ({guide})")
                all_vals.append(guide)
            # NB-4: generous top/bottom margins so worst-site labels never touch spines or legend
            if all_vals:
                ylo, yhi = min(all_vals), max(all_vals)
                span = max(yhi - ylo, 0.1 * max(abs(yhi), 1.0))
                ax.set_ylim(ylo - 0.14 * span, yhi + 0.24 * span)
            ax.set_xticks(xs)
            ax.set_xticklabels(stage_order, rotation=25, ha="right", fontsize=8.0)
            ax.set_ylabel(ylabel, fontsize=9.0)
            ax.grid(True, alpha=0.25)

        axes[0].legend(loc="upper right", fontsize=7.3, framealpha=0.92)
        axes[2].legend(loc="upper right", fontsize=7.3, framealpha=0.92)
        fig.suptitle(
            f"BENCH-9SITE-V1 Track 1 (B9-DEM-RECON) — 9-Site Error Trend Across Regimes & Solvers | {completeness_banner}",
            fontsize=11.5, fontweight="bold", y=0.955,
        )
        return _save_png_within_cap(fig, out_path, TREND_PNG_CAP_BYTES, initial_dpi=TREND_INITIAL_DPI)


def render_track2_error_trend(
    out_path: Path,
    stage_order: Sequence[str],
    stage_cohorts_by_site: Mapping[str, Mapping[str, Mapping[str, Any]]],
    *,
    completeness_banner: str = "COMPLETE (9/9 SITES)",
) -> dict[str, Any]:
    """Class 3B: Strictly Track 2 (B9-NEARFLAT) scale-free error trend (W1_slope_sub & E_grid_iso_full)."""
    with _matplotlib_agg() as (plt, _, _):
        fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.4), facecolor="white")
        fig.subplots_adjust(left=0.065, right=0.975, top=0.82, bottom=0.18, wspace=0.24)
        xs = np.arange(len(stage_order), dtype=np.float64)

        panel_cfg = [
            (axes[0], "W1_slope_sub", "Scale-Matched W1(slope) vs M_SUB_MATCH", 0.10, "Target <= 0.10"),
            (axes[1], "E_grid_iso_full", "Grid Isotropy E_grid_iso (Full Interior)", 1.25, "Isotropy Target <= 1.25"),
        ]
        h6_colors = ["#1F77B4", "#2CA02C", "#9467BD", "#8C564B", "#E377C2", "#17BECF"]
        h6_cmap = {sid: h6_colors[i % len(h6_colors)] for i, sid in enumerate(HOLDOUT_6_SITES)}

        for ax, mk, ylabel, guide, guide_lbl in panel_cfg:
            all_vals: list[float] = [guide]
            for sid in ALL_9_SITES:
                ys = [
                    finite_or_none((stage_cohorts_by_site.get(st, {}).get(sid) or {}).get(mk))
                    for st in stage_order
                ]
                if all(v is None for v in ys):
                    continue
                all_vals.extend(v for v in ys if v is not None)
                yarr = np.array([np.nan if v is None else v for v in ys], dtype=np.float64)
                if sid in DEV_3_SITES:
                    ax.plot(xs, yarr, color="#999999", ls="--", lw=1.0, alpha=0.55)
                else:
                    ax.plot(xs, yarr, color=h6_cmap[sid], lw=1.0, alpha=0.45)

            h6_med, h6_q25, h6_q75, dev_med, worst_v, worst_id = [], [], [], [], [], []
            for st in stage_order:
                st_map = stage_cohorts_by_site.get(st, {})
                hv = [(float(st_map[s][mk]), s) for s in HOLDOUT_6_SITES if s in st_map and finite_or_none(st_map[s].get(mk)) is not None]
                dv = [float(st_map[s][mk]) for s in DEV_3_SITES if s in st_map and finite_or_none(st_map[s].get(mk)) is not None]
                if hv:
                    vals = np.array([x[0] for x in hv], dtype=np.float64)
                    h6_med.append(float(np.median(vals)))
                    h6_q25.append(float(np.percentile(vals, 25.0)))
                    h6_q75.append(float(np.percentile(vals, 75.0)))
                    wp = max(hv, key=lambda x: x[0])
                    worst_v.append(wp[0])
                    worst_id.append(wp[1])
                else:
                    h6_med.append(np.nan)
                    h6_q25.append(np.nan)
                    h6_q75.append(np.nan)
                    worst_v.append(np.nan)
                    worst_id.append("")
                dev_med.append(float(np.median(dv)) if dv else np.nan)

            ax.fill_between(xs, h6_q25, h6_q75, color="#0B3D91", alpha=0.15, label="HOLDOUT-6 IQR")
            ax.plot(xs, h6_med, color="#0B3D91", lw=2.4, marker="o", ms=5.5, label="HOLDOUT-6 Median")
            ax.plot(xs, dev_med, color="#00897B", lw=1.8, ls="-.", marker="s", ms=4.5, label="DEV-3 Median")
            ax.plot(xs, worst_v, color="#D62728", lw=2.0, ls="--", marker="^", ms=5.5, label="HOLDOUT-6 Worst Site")
            for xi, wv, wid in zip(xs, worst_v, worst_id):
                if math.isfinite(wv) and wid:
                    ax.annotate(wid, (xi, wv), textcoords="offset points", xytext=(0, 6),
                                ha="center", fontsize=7.5, fontweight="bold", color="#D62728")
            ax.axhline(guide, color="#2E7D32", ls=":", lw=1.5, label=guide_lbl)
            # NB-4: generous headroom above worst-site label so legend never collides
            ylo, yhi = min(all_vals), max(all_vals)
            span = max(yhi - ylo, 0.05)
            ax.set_ylim(max(0.0, ylo - 0.10 * span), yhi + 0.30 * span)
            ax.set_xticks(xs)
            ax.set_xticklabels(stage_order, rotation=15, ha="right", fontsize=8.5)
            ax.set_ylabel(ylabel, fontsize=9.2)
            ax.grid(True, alpha=0.25)
            ax.legend(loc="upper right", fontsize=7.5, framealpha=0.92)

        fig.suptitle(
            f"BENCH-9SITE-V1 Track 2 (B9-NEARFLAT, Scale-Free Only) — 9-Site Morphology & Isotropy Trend | {completeness_banner}",
            fontsize=11.3, fontweight="bold", y=0.955,
        )
        return _save_png_within_cap(fig, out_path, TREND_PNG_CAP_BYTES, initial_dpi=TREND_INITIAL_DPI)
