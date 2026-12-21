#!/usr/bin/env python3
"""CP108 / ATT-108-A -- Elder Creek (USGS 11475560) real-terrain forward test of frozen E0.

Modes
-----
readiness-check (default)  Offline: pins, NLDI coverage, holdout reproduction, metric sanity,
                           neutral baseline B0 metrics, IC parity, struct ABI parse, guards,
                           privacy scan. Never loads any dylib. Writes nothing.
smoke-abi                  ONE tiny synthetic E0 call (16x16, 4 steps) in a spawned child to
                           validate the ctypes ABI. Not a trial. Writes nothing.
execute                    Real limited run (B0 + <= 4 solver calls). Requires
                           --require-review-sha256 and --require-manifest-sha256; refuses if
                           results/ exists.

Python 3.9 compatible. Run with: PYTHONDONTWRITEBYTECODE=1 python3 -B <this file> [mode]
This module never imports any prior project runner/wrapper module. Small snippets were
re-implemented with provenance comments where noted.
"""

import argparse
import csv
import ctypes
import getpass
import hashlib
import heapq
import io
import json
import math
import multiprocessing
import os
import re
import sys
import tempfile
import time
from collections import deque
from pathlib import Path

import numpy as np

# ----------------------------------------------------------------------------------------
# Paths and pins (repo-relative)
# ----------------------------------------------------------------------------------------
P3 = "inverse-pilot/terrain-fit-overnight/phase3_local_detail"
PKG_REL = P3 + "/v9_8_cp108_elder_creek_real_terrain"
REVIEW_NAME = "V98_CP108_INDEPENDENT_READINESS_REVIEW.md"
MANIFEST_NAME = "cp108_readiness_manifest.json"
SPEC_NAME = "FROZEN_V98_CP108_SPEC.json"
DESIGN_NAME = "V98_CP108_DESIGN.md"
NPZ_NAME = "cp108_frozen_inputs.npz"
RUNNER_NAME = "run_v98_cp108_elder_creek.py"
TESTS_NAME = "test_v98_cp108_readiness.py"
PACKAGE_FILES = [SPEC_NAME, DESIGN_NAME, NPZ_NAME, RUNNER_NAME, TESTS_NAME]
CLEAR_VERDICT_LINE = "VERDICT: CLEAR_V98_CP108_READY_FOR_LIMITED_RUN"

PINS = {
    "obsH_npz": {
        "path": P3 + "/v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_obsH_25m_frozen.npz",
        "sha256": "955ff7d67ad5b6aeb0248ddb17b3e2b520f58060dc0bfe2260493a2899ca697f",
    },
    "intake_receipt": {
        "path": P3 + "/v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_post_intake_receipt.json",
        "sha256": "97b1fbca36447111aafe3075875ef2ccb8e996dfb0ec3d6ee9a326e527daf601",
    },
    "nldi_basin": {
        "path": P3 + "/v9_5_att105c_official_metadata_verification/raw_metadata/c1_04_nldi_usgs_11475560_basin.json",
        "sha256": "c2b7c369aabba4619e74c2f153c178b612b97c2d6df8b04c6e4782169d5c8e28",
    },
    "e0_dylib": {
        "path": P3 + "/preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib",
        "sha256": "8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9",
    },
    "e0_source_cpp": {
        "path": P3 + "/release_src/engine/space_lem.cpp",
        "sha256": "1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01",
    },
    "cp107_freeze_review": {
        "path": P3 + "/v9_7_cp107_alt1_mass_wasting_vs_alt2_freeze_design/V97_CP107_ALT1_VS_ALT2_DESIGN_INDEPENDENT_REVIEW.md",
        "sha256": "80153de3bc4f973d007b6ee8aa89dc65cd8655d27aada9105206b803b5dba9a3",
    },
}

DENYLIST_SUBSTRINGS = ("sealed", "notch", "case_f", "case-f", "round5", "round_5", "40m")

# ----------------------------------------------------------------------------------------
# Frozen design (single source of truth; the SPEC json must equal this dict exactly)
# ----------------------------------------------------------------------------------------
DX = 25.0
NY, NX = 273, 322
KR_GRID = [1.0e-6, 3.0e-6, 1.0e-5, 3.0e-5]

ENGINE_FIXED = {
    "dx": 25.0, "dy": 25.0, "n_steps": 300, "duration_yr": 150000.0,
    "outlet_mask": 15, "bc_mode": 0, "routing_mode": 0, "mfd_p": 2.0,
    "z0": 0.0, "sx": 0.0, "sy": 0.0, "H0": 0.0, "noise_rms": 0.0,
    "runoff_r": 1.0, "m_exp": 0.5, "V_settle": 1.0, "H_star": 0.5, "phi": 0.3, "F_f": 0.2,
    "A_crit": 0.0, "space_gs_iters": 6,
    "D_hill": 0.005, "S_crit": 1.25, "alpha_crit": 0.92, "diff_2d_iso": 1,
    "mech_id": 5, "uniform_U": 1.5e-4,
    "n_inflows": 0, "record_stride": 0, "lith_mode": 0,
    "lith_log_blend": 0, "cliff_diff_enable": 0, "joint_amp": 0.0, "micro_rough_m": 0.0,
    "inflow_L_inf_m": 0.0, "range_convex_shoulder": 0, "omega_crit": 0.0, "sy_hw": 0.0,
    "K_s_rule": "K_s = K_r",
    "init_R_override": "IC (frozen npz key IC)",
    "init_H_override": "zeros",
    "unit_noise": "NULL",
}

FROZEN = {
    "schema": "v9.8-cp108-frozen-design-v1",
    "checkpoint": "CP108",
    "attempt": "ATT-108-A",
    "site": {
        "id": "ELDER_CREEK_USGS_11475560",
        "selected_alternative": "A",
        "grid": {"ny": NY, "nx": NX, "dx_m": DX, "origin": "lower (row 0 = south)",
                 "crs": "EPSG:26910", "roi_utm_bounds_EminEmaxNminNmax": [443675.0, 451725.0, 4392450.0, 4399275.0],
                 "cell_center_rule": "E = E_min + (i + 0.5) * dx ; N = N_min + (j + 0.5) * dx"},
        "outlet_rc": [220, 45],
        "m_basin_cells": 27033,
    },
    "nldi_coverage_gate": {"max_abs_area_rel_diff": 0.02, "min_iou": 0.80,
                           "projection": "own Kruger-series Transverse Mercator, GRS80, UTM 10N (lon0=-123, k0=0.9996, FE=500000, FN=0)",
                           "rasterization": "cell-center even-odd point-in-polygon"},
    "flow_routing": {
        "depression_handling": "Barnes (2014) priority-flood seeded with all ROI perimeter cells; heap key (z, row, col); "
                               "neighbor order E,SE,S,SW,W,NW,N,NE (row-1 = south); filled z >= parent + eps*d, eps = 1e-5 m per cardinal step (x sqrt2 diagonal)",
        "eps_m": 1.0e-5,
        "d8": "interior cells only; steepest strictly-positive drop (z - z_nb)/(dx*d); first maximum in E..NE order wins ties; perimeter cells are sinks",
        "accumulation": "cell area 625 m2 summed downstream in descending filled-z order",
    },
    "holdout": {
        "roots_rc": [[168, 183], [176, 154]],
        "rule": "M_HOLD = (D8 upstream(root1) OR upstream(root2)) AND M_BASIN; M_CAL = M_BASIN AND NOT M_HOLD",
        "expected_hold_area_frac": 0.331150815669737,
        "hold_frac_abs_tol": 0.002,
        "min_obs_channel_len_m_each_side": 5000.0,
        "channel_len_area_threshold_km2": 0.10,
        "contiguity_rule": "CP108 non-retroactive rule: M_HOLD may be exactly 2 complete D8 tributary sub-basins (2 4-connected components); M_CAL must be 1 component",
        "source": "D2 intake receipt gateC2SplitDetails.splitDiagnostics.nearestRejectedCandidates[0] (written 2026-12-18, before CP108)",
    },
    "initial_condition": {"method": "scipy.ndimage.gaussian_filter on full-ROI obsH", "sigma_m": 400.0,
                          "sigma_cells": 16.0, "mode": "reflect", "truncate": 4.0,
                          "shared_by_all_trials": True},
    "metrics": {
        "masks": ["M_CAL", "M_HOLD", "M_BASIN"],
        "rmse": "sqrt(mean((z - obs)^2)) over mask cells, no vertical shift or registration; bias = mean(z - obs) (diagnostic)",
        "main_channel_area_km2": 0.25,
        "main_channel_tolerance_cells": 2,
        "main_channel_tolerance_m": 50.0,
        "f1": "channels from full-ROI surfaces; P = |sim_ch in mask within 2 cells (EDT) of obs_ch| / |sim_ch in mask|; "
              "R = |obs_ch in mask within 2 cells of sim_ch| / |obs_ch in mask|; F1 = 2PR/(P+R); 0 if either set empty",
        "dd_area_km2": 0.10,
        "dd": "sum of D8 flow-step length (25 m cardinal, 25*sqrt2 diagonal) of cells with A >= 0.10 km2 inside mask / mask area (km/km2)",
        "dd_ratio": "Dd_sim / Dd_obs; also |ln ratio| (null if Dd_sim == 0)",
        "archived_obs_DdD8_km_per_km2": 2.0065329791383935,
    },
    "trials": [
        {"index": 1, "id": "B0_IC_NEUTRAL", "kind": "baseline", "solver_calls": 0},
        {"index": 2, "id": "C1_Kr_1e-06", "kind": "candidate", "K_r": 1.0e-6, "solver_calls": 1},
        {"index": 3, "id": "C2_Kr_3e-06", "kind": "candidate", "K_r": 3.0e-6, "solver_calls": 1},
        {"index": 4, "id": "C3_Kr_1e-05", "kind": "candidate", "K_r": 1.0e-5, "solver_calls": 1},
        {"index": 5, "id": "C4_Kr_3e-05", "kind": "candidate", "K_r": 3.0e-5, "solver_calls": 1},
    ],
    "engine_fixed": ENGINE_FIXED,
    "selection_rule": "Among comparable candidates C1..C4 only: minimize M_CAL elevation RMSE; tie-break higher M_CAL main-channel F1. Holdout metrics never used for selection.",
    "comparable_trial_rule": "rc == 0 AND diag.ok == 1 AND all terminal eta finite AND no cap abort AND no child error",
    "caps": {"max_solver_calls": 4, "retries": 0, "per_call_wall_s": 3600.0, "total_wall_s": 3600.0,
             "results_storage_bytes": 52428800, "png_bytes_each": 3670016},
    "banner": "SYNTHETIC FORWARD RUN FROM LOW-PASS IC ON MEASURED ELDER CREEK \u2014 NOT A HISTORICAL RECONSTRUCTION",
    "claim_limits": [
        "Present-day morphology consistency only (elevation RMSE, main-channel F1, Dd ratio vs measured 3DEP-derived 25 m surface).",
        "No formation-age, uplift-history or causal-history claims.",
        "No field-validation claim beyond the stated spatial-holdout metrics.",
        "uniform_U = 1.5e-4 m/yr is nominal forcing, not a validation target; the 0.12-0.18 mm/yr 10Be range is project-local design text, not primary-verified.",
        "CP107 ALT-2 freeze is preserved; CP108 adds no mechanism and does not reverse the freeze.",
    ],
}

# ----------------------------------------------------------------------------------------
# Generic helpers
# ----------------------------------------------------------------------------------------


class GuardError(RuntimeError):
    """Fail-closed refusal."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def default_pkg_dir():
    return Path(os.path.dirname(os.path.abspath(__file__)))


def default_repo_root():
    pkg = default_pkg_dir()
    root = pkg.parents[3]
    if (root / PKG_REL).resolve() != pkg.resolve():
        raise GuardError("package directory is not at the expected repo-relative location")
    return root


def check_denylist(rel_path):
    low = str(rel_path).lower()
    for bad in DENYLIST_SUBSTRINGS:
        if bad in low:
            raise GuardError("denylisted path component '%s' in %s" % (bad, rel_path))


def verify_pins(repo_root, names=None):
    out = {}
    for name, pin in PINS.items():
        if names is not None and name not in names:
            continue
        check_denylist(pin["path"])
        p = Path(repo_root) / pin["path"]
        if not p.is_file():
            raise GuardError("pinned input missing: %s" % pin["path"])
        got = sha256_file(p)
        if got != pin["sha256"]:
            raise GuardError("sha256 mismatch for %s: %s" % (pin["path"], got))
        out[name] = {"path": pin["path"], "sha256": got, "bytes": p.stat().st_size}
    return out


def finite_or_none(x):
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def strict_json_load(path):
    def _bad_const(c):
        raise ValueError("non-finite JSON constant %s" % c)

    def _no_dups(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError("duplicate JSON key %s" % k)
            d[k] = v
        return d

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f, parse_constant=_bad_const, object_pairs_hook=_no_dups)


def dumps_strict(obj):
    return json.dumps(obj, indent=2, sort_keys=False, allow_nan=False, ensure_ascii=False) + "\n"


def load_obs(repo_root):
    verify_pins(repo_root, names=["obsH_npz"])
    with np.load(Path(repo_root) / PINS["obsH_npz"]["path"], allow_pickle=False) as z:
        d = {k: z[k] for k in z.files}
    obs = np.ascontiguousarray(d["obsH_25m"], dtype=np.float64)
    if obs.shape != (NY, NX) or not np.all(np.isfinite(obs)):
        raise GuardError("obsH shape/finiteness check failed")
    if str(d["grid_origin"]) != "lower" or str(d["horizontal_crs"]) != "EPSG:26910":
        raise GuardError("obsH grid convention mismatch")
    if not np.allclose(d["roi_utm_bounds"], FROZEN["site"]["grid"]["roi_utm_bounds_EminEmaxNminNmax"]):
        raise GuardError("roi bounds mismatch")
    if float(d["grid_dx_m"][0]) != DX or list(map(int, d["outlet_rc"])) != FROZEN["site"]["outlet_rc"]:
        raise GuardError("dx/outlet mismatch")
    return d

# ----------------------------------------------------------------------------------------
# Flow routing. Provenance: algorithmic conventions re-implemented to match the archived
# v9_5_att105d1_r3 runner (priority_flood_variant 'PF_EPS1E5_FWD' and extract_d8) so that the
# archived A_d8_km2 / chan_d8_0p10 / DdD8 can be reproduced; code written fresh for CP108.
# ----------------------------------------------------------------------------------------
SQRT2 = math.sqrt(2.0)
D8_DIRS = ((0, 1, 1.0), (-1, 1, SQRT2), (-1, 0, 1.0), (-1, -1, SQRT2),
           (0, -1, 1.0), (1, -1, SQRT2), (1, 0, 1.0), (1, 1, SQRT2))
PF_EPS = 1.0e-5


def priority_flood_eps(z, eps=PF_EPS):
    z = np.ascontiguousarray(z, dtype=np.float64)
    ny, nx = z.shape
    n = ny * nx
    zl = z.ravel().tolist()
    zf = [0.0] * n
    vis = bytearray(n)
    heap = []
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


def d8_topology(z, dx=DX):
    """Return dict(zf, recv, L, A_m2, pits, cycles_ok) for a full-ROI surface."""
    zf = priority_flood_eps(z)
    ny, nx = zf.shape
    best_s = np.zeros((ny - 2, nx - 2))
    best_k = np.full((ny - 2, nx - 2), -1, dtype=np.int64)
    zc = zf[1:-1, 1:-1]
    for k, (dr, dc, df) in enumerate(D8_DIRS):
        zn = zf[1 + dr:ny - 1 + dr, 1 + dc:nx - 1 + dc]
        s = (zc - zn) / (dx * df)
        better = s > best_s
        best_s = np.where(better, s, best_s)
        best_k = np.where(better, k, best_k)
    dr_l = np.array([d[0] for d in D8_DIRS])
    dc_l = np.array([d[1] for d in D8_DIRS])
    df_l = np.array([d[2] for d in D8_DIRS])
    valid = best_k >= 0
    ks = np.where(valid, best_k, 0)
    rr = np.arange(1, ny - 1)[:, None] + dr_l[ks]
    cc = np.arange(1, nx - 1)[None, :] + dc_l[ks]
    recv = np.full((ny, nx), -1, dtype=np.int64)
    L = np.zeros((ny, nx))
    recv[1:-1, 1:-1] = np.where(valid, rr * nx + cc, -1)
    L[1:-1, 1:-1] = np.where(valid, dx * df_l[ks], 0.0)
    pits = int(np.sum(~valid))
    rf = recv.ravel()
    zff = zf.ravel()
    act = np.flatnonzero(rf >= 0)
    downhill_ok = bool(np.all(zff[rf[act]] < zff[act]))
    order = np.lexsort((np.arange(zff.size), -zff))  # descending filled z => topological
    A = np.full(zff.size, dx * dx)
    rl = rf.tolist()
    Al = A.tolist()
    for u in order.tolist():
        v = rl[u]
        if v >= 0:
            Al[v] += Al[u]
    A = np.asarray(Al).reshape(ny, nx)
    return {"zf": zf, "recv": recv, "L": L, "A_m2": A, "pits": pits, "downhill_ok": downhill_ok}


def upstream_mask(recv, root_rc):
    ny, nx = recv.shape
    rf = recv.ravel()
    donors = [[] for _ in range(rf.size)]
    for u, v in enumerate(rf.tolist()):
        if v >= 0:
            donors[v].append(u)
    root = int(root_rc[0]) * nx + int(root_rc[1])
    m = np.zeros(rf.size, dtype=bool)
    m[root] = True
    q = deque([root])
    while q:
        u = q.popleft()
        for p in donors[u]:
            if not m[p]:
                m[p] = True
                q.append(p)
    return m.reshape(ny, nx)


def count_cc4(mask):
    from scipy import ndimage
    _, n = ndimage.label(mask, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
    return int(n)


def holdout_masks(obs_topo, m_basin):
    roots = FROZEN["holdout"]["roots_rc"]
    m1 = upstream_mask(obs_topo["recv"], roots[0]) & m_basin
    m2 = upstream_mask(obs_topo["recv"], roots[1]) & m_basin
    m_hold = m1 | m2
    m_cal = m_basin & ~m_hold
    return m_hold, m_cal, m1, m2


def drains_to_own_root(recv, m_hold, m_cal, roots):
    """Every M_HOLD cell must reach one of the roots along D8 without touching M_CAL."""
    ny, nx = recv.shape
    rf = recv.ravel()
    hf = m_hold.ravel()
    cf = m_cal.ravel()
    root_idx = set(int(r) * nx + int(c) for r, c in roots)
    status = {}
    bad = 0
    for start in np.flatnonzero(hf).tolist():
        path = []
        u = start
        ok = None
        while True:
            if u in status:
                ok = status[u]
                break
            path.append(u)
            if cf[u] or not hf[u]:
                ok = False
                break
            if u in root_idx:
                ok = True
                break
            v = rf[u]
            if v < 0:
                ok = False
                break
            u = int(v)
        for p in path:
            status[p] = ok
        if not ok:
            bad += 1
    root_recv_in_cal = all(bool(cf[rf[i]]) for i in root_idx)
    return bad, root_recv_in_cal

# ----------------------------------------------------------------------------------------
# NLDI coverage: own Transverse Mercator (Kruger n-series, Karney 2011) + rasterization
# ----------------------------------------------------------------------------------------
GRS80_A = 6378137.0
GRS80_F = 1.0 / 298.257222101


def tm_forward(lon_deg, lat_deg, lon0_deg=-123.0, k0=0.9996, fe=500000.0, fn=0.0):
    a, f = GRS80_A, GRS80_F
    n = f / (2.0 - f)
    e = 2.0 * math.sqrt(n) / (1.0 + n)
    n2, n3, n4, n5, n6 = n * n, n ** 3, n ** 4, n ** 5, n ** 6
    A = a / (1.0 + n) * (1.0 + n2 / 4.0 + n4 / 64.0 + n6 / 256.0)
    alpha = [
        n / 2.0 - 2.0 * n2 / 3.0 + 5.0 * n3 / 16.0 + 41.0 * n4 / 180.0 - 127.0 * n5 / 288.0 + 7891.0 * n6 / 37800.0,
        13.0 * n2 / 48.0 - 3.0 * n3 / 5.0 + 557.0 * n4 / 1440.0 + 281.0 * n5 / 630.0 - 1983433.0 * n6 / 1935360.0,
        61.0 * n3 / 240.0 - 103.0 * n4 / 140.0 + 15061.0 * n5 / 26880.0 + 167603.0 * n6 / 181440.0,
        49561.0 * n4 / 161280.0 - 179.0 * n5 / 168.0 + 6601661.0 * n6 / 7257600.0,
        34729.0 * n5 / 80640.0 - 3418889.0 * n6 / 1995840.0,
        212378941.0 * n6 / 319334400.0,
    ]
    lam = np.radians(np.asarray(lon_deg, dtype=np.float64) - lon0_deg)
    phi = np.radians(np.asarray(lat_deg, dtype=np.float64))
    sphi = np.sin(phi)
    t = np.sinh(np.arctanh(sphi) - e * np.arctanh(e * sphi))
    xi_p = np.arctan2(t, np.cos(lam))
    eta_p = np.arctanh(np.sin(lam) / np.sqrt(1.0 + t * t))
    xi = xi_p.copy()
    eta = eta_p.copy()
    for j, aj in enumerate(alpha, start=1):
        xi = xi + aj * np.sin(2 * j * xi_p) * np.cosh(2 * j * eta_p)
        eta = eta + aj * np.cos(2 * j * xi_p) * np.sinh(2 * j * eta_p)
    return fe + k0 * A * eta, fn + k0 * A * xi


def shoelace_area(E, N):
    return 0.5 * abs(float(np.sum(E[:-1] * N[1:] - E[1:] * N[:-1])))


def point_in_polygon(px, py, vx, vy):
    """Even-odd rule; vx, vy closed ring."""
    inside = np.zeros(px.shape, dtype=bool)
    for k in range(len(vx) - 1):
        x1, y1, x2, y2 = vx[k], vy[k], vx[k + 1], vy[k + 1]
        if y1 == y2:
            continue
        cond = (py >= min(y1, y2)) & (py < max(y1, y2))
        xint = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
        inside ^= cond & (px < xint)
    return inside


def nldi_coverage(repo_root, m_basin):
    verify_pins(repo_root, names=["nldi_basin"])
    gj = strict_json_load(Path(repo_root) / PINS["nldi_basin"]["path"])
    feats = gj["features"]
    if len(feats) != 1 or feats[0]["geometry"]["type"] != "Polygon":
        raise GuardError("unexpected NLDI geometry")
    rings = feats[0]["geometry"]["coordinates"]
    if len(rings) != 1:
        raise GuardError("NLDI polygon has holes; unexpected")
    ring = np.asarray(rings[0], dtype=np.float64)
    E, N = tm_forward(ring[:, 0], ring[:, 1])
    if not (E[0] == E[-1] and N[0] == N[-1]):
        E = np.append(E, E[0])
        N = np.append(N, N[0])
    area_km2 = shoelace_area(E, N) / 1e6
    b = FROZEN["site"]["grid"]["roi_utm_bounds_EminEmaxNminNmax"]
    cx = b[0] + (np.arange(NX) + 0.5) * DX
    cy = b[2] + (np.arange(NY) + 0.5) * DX
    PX, PY = np.meshgrid(cx, cy)
    m_nldi = point_in_polygon(PX, PY, E, N)
    a_basin = float(m_basin.sum()) * DX * DX / 1e6
    a_nldi_r = float(m_nldi.sum()) * DX * DX / 1e6
    inter = float(np.sum(m_nldi & m_basin))
    union = float(np.sum(m_nldi | m_basin))
    rel = (a_basin - area_km2) / area_km2
    iou = inter / union
    g = FROZEN["nldi_coverage_gate"]
    return {
        "nldi_vertices": int(ring.shape[0]),
        "nldi_polygon_area_km2": area_km2,
        "nldi_raster_area_km2": a_nldi_r,
        "m_basin_area_km2": a_basin,
        "area_rel_diff_basin_vs_nldi_polygon": rel,
        "iou_raster": iou,
        "nldi_bbox_E": [float(E.min()), float(E.max())],
        "nldi_bbox_N": [float(N.min()), float(N.max())],
        "pass": bool(abs(rel) <= g["max_abs_area_rel_diff"] and iou >= g["min_iou"]),
    }, m_nldi

# ----------------------------------------------------------------------------------------
# Inputs: IC, masks
# ----------------------------------------------------------------------------------------


def make_ic(obs):
    from scipy import ndimage
    ic = FROZEN["initial_condition"]
    return np.ascontiguousarray(ndimage.gaussian_filter(obs, sigma=ic["sigma_cells"], mode=ic["mode"],
                                                        truncate=ic["truncate"]), dtype=np.float64)


def build_frozen_arrays(repo_root):
    d = load_obs(repo_root)
    obs = d["obsH_25m"]
    m_basin = np.asarray(d["M_BASIN"], dtype=bool)
    topo = d8_topology(obs)
    m_hold, m_cal, _, _ = holdout_masks(topo, m_basin)
    _, m_nldi = nldi_coverage(repo_root, m_basin)
    arrs = {
        "obs": obs,
        "IC": make_ic(obs),
        "M_BASIN": m_basin,
        "M_CAL": m_cal,
        "M_HOLD": m_hold,
        "OBS_MAIN_CH": topo["A_m2"] >= FROZEN["metrics"]["main_channel_area_km2"] * 1e6,
        "OBS_DD_CH": topo["A_m2"] >= FROZEN["metrics"]["dd_area_km2"] * 1e6,
        "M_NLDI_DIAG": m_nldi,
    }
    return arrs, topo, d


def load_frozen_npz(pkg_dir):
    with np.load(Path(pkg_dir) / NPZ_NAME, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}

# ----------------------------------------------------------------------------------------
# Metrics (identical code path for obs and every surface)
# ----------------------------------------------------------------------------------------


def _dd(topo, mask):
    ch = topo["A_m2"] >= FROZEN["metrics"]["dd_area_km2"] * 1e6
    length_km = float(np.sum(topo["L"][ch & mask])) / 1000.0
    area_km2 = float(mask.sum()) * DX * DX / 1e6
    return length_km / area_km2


def _f1(sim_ch, obs_ch, mask, tol_cells):
    from scipy import ndimage
    s_in = sim_ch & mask
    o_in = obs_ch & mask
    ns, no = int(s_in.sum()), int(o_in.sum())
    if ns == 0 or no == 0 or not sim_ch.any() or not obs_ch.any():
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0, "n_sim": ns, "n_obs": no}
    d_to_obs = ndimage.distance_transform_edt(~obs_ch)
    d_to_sim = ndimage.distance_transform_edt(~sim_ch)
    P = float(np.sum(s_in & (d_to_obs <= tol_cells))) / ns
    R = float(np.sum(o_in & (d_to_sim <= tol_cells))) / no
    F = 0.0 if (P + R) == 0 else 2.0 * P * R / (P + R)
    return {"precision": P, "recall": R, "f1": F, "n_sim": ns, "n_obs": no}


def compute_metrics(z, obs, obs_topo, masks, sim_topo=None):
    if sim_topo is None:
        sim_topo = d8_topology(z)
    thr = FROZEN["metrics"]["main_channel_area_km2"] * 1e6
    tol = FROZEN["metrics"]["main_channel_tolerance_cells"]
    sim_ch = sim_topo["A_m2"] >= thr
    obs_ch = obs_topo["A_m2"] >= thr
    out = {}
    for name, m in masks.items():
        diff = z[m] - obs[m]
        rmse = float(np.sqrt(np.mean(diff * diff)))
        bias = float(np.mean(diff))
        f1 = _f1(sim_ch, obs_ch, m, tol)
        dd_s = _dd(sim_topo, m)
        dd_o = _dd(obs_topo, m)
        ratio = dd_s / dd_o if dd_o > 0 else None
        aln = abs(math.log(ratio)) if (ratio is not None and ratio > 0) else None
        out[name] = {"rmse_m": rmse, "bias_m": bias, "f1": f1["f1"], "precision": f1["precision"],
                     "recall": f1["recall"], "n_sim_main_ch": f1["n_sim"], "n_obs_main_ch": f1["n_obs"],
                     "dd_sim": dd_s, "dd_obs": dd_o, "dd_ratio": ratio, "abs_ln_dd_ratio": aln}
    return out

# ----------------------------------------------------------------------------------------
# ctypes ABI (field list copied from release_src/engine/space_wrapper.py, sha256
# b3e082341c2914dc825a213e42b8fc90bebec4753f7cd6731252a7f3bee391af; NOT imported)
# ----------------------------------------------------------------------------------------
_I, _D = ctypes.c_int32, ctypes.c_double
SIMCONFIG_FIELDS = [
    ("nx", _I), ("ny", _I), ("dx", _D), ("dy", _D), ("n_steps", _I), ("duration_yr", _D),
    ("outlet_mask", _I), ("bc_mode", _I), ("routing_mode", _I), ("mfd_p", _D),
    ("z0", _D), ("sx", _D), ("sy", _D), ("H0", _D), ("noise_rms", _D),
    ("runoff_r", _D), ("K_r", _D), ("K_s", _D), ("m_exp", _D), ("V_settle", _D), ("H_star", _D),
    ("phi", _D), ("F_f", _D), ("A_crit", _D), ("space_gs_iters", _I),
    ("D_hill", _D), ("S_crit", _D), ("alpha_crit", _D), ("diff_2d_iso", _I),
    ("mech_id", _I), ("uniform_U", _D), ("facing", _D), ("W_tot", _D), ("x0_m", _D), ("strike_deg", _D),
    ("kappa_f", _D), ("dip_deg", _D), ("hinge_w", _D), ("f_hw", _D), ("g_y", _D), ("c_y", _D),
    ("u_fw", _D), ("g_fw", _D), ("lambda_flex", _D), ("a_roll", _D), ("L_roll", _D), ("a_grab", _D),
    ("w_grab", _D),
    ("n_inflows", _I), ("inflow_edge", _I * 2), ("inflow_pos", _D * 2), ("inflow_sigma", _D * 2),
    ("inflow_A_ext", _D * 2), ("inflow_beta_sed", _D * 2), ("inflow_d_apex", _D * 2),
    ("record_stride", _I),
    ("lith_mode", _I), ("lith_K_ratio", _D), ("lith_z_mid", _D), ("lith_thick", _D), ("lith_dip_deg", _D),
    ("lith_strike_deg", _D), ("lith_kappa", _D), ("lith_plunge_y", _D), ("lith_trans_w", _D),
    ("lith_x0_m", _D), ("lith2_z_offset", _D), ("lith2_thick", _D), ("lith2_K_ratio", _D),
    ("range_width_m", _D), ("range_east_w", _D), ("range_asym", _D),
    ("inflow_p_fan", _D * 2), ("range_east_dstrike_deg", _D), ("sy_hw", _D), ("inflow_front_strike_deg", _D),
    ("mfd_p_chan", _D), ("A_trans", _D), ("omega_crit", _D),
    ("lith_log_blend", _I), ("cliff_diff_enable", _I), ("S_cliff", _D), ("cliff_D_gamma", _D),
    ("joint_amp", _D), ("joint_angle_deg", _D), ("joint_lambda_m", _D), ("joint_seed", _I),
    ("micro_rough_m", _D), ("inflow_L_inf_m", _D), ("range_convex_shoulder", _I),
]
SIMDIAG_FIELDS = [
    ("max_step_rel_mass_residual", _D), ("cumulative_rel_mass_residual", _D),
    ("total_tectonic_solid_m3", _D), ("total_sed_in_solid_m3", _D), ("total_rock_eroded_m3", _D),
    ("total_fines_lost_m3", _D), ("total_fluvial_out_m3", _D), ("total_hill_out_m3", _D),
    ("max_slope_final", _D), ("mean_H_final", _D), ("max_H_final", _D),
    ("snapshots_written", _I), ("total_diff_substeps", _I), ("ok", _I),
]


class SimConfig(ctypes.Structure):
    _fields_ = SIMCONFIG_FIELDS


class SimDiagnostics(ctypes.Structure):
    _fields_ = SIMDIAG_FIELDS


def parse_cpp_struct(cpp_text, name):
    m = re.search(r"struct\s+%s\s*\{(.*?)\n\};" % name, cpp_text, re.S)
    if not m:
        raise GuardError("struct %s not found in C++ source" % name)
    fields = []
    for line in m.group(1).splitlines():
        line = line.split("//")[0].strip()
        if not line:
            continue
        mm = re.match(r"^(int32_t|double)\s+(\w+)\s*(\[(\d+)\])?\s*;$", line)
        if not mm:
            raise GuardError("unparsed C++ struct line: %s" % line)
        fields.append((mm.group(2), mm.group(1), int(mm.group(4)) if mm.group(4) else 1))
    return fields


def c_layout(fields):
    """Independent natural-alignment (LP64) layout from parsed C++ declarations."""
    size_of = {"int32_t": 4, "double": 8}
    off = 0
    maxal = 1
    offs = []
    for _, t, cnt in fields:
        al = size_of[t]
        off = (off + al - 1) // al * al
        offs.append(off)
        off += size_of[t] * cnt
        maxal = max(maxal, al)
    size = (off + maxal - 1) // maxal * maxal
    return offs, size


def abi_check(repo_root):
    verify_pins(repo_root, names=["e0_source_cpp"])
    txt = (Path(repo_root) / PINS["e0_source_cpp"]["path"]).read_text(encoding="utf-8")
    res = {"static_asserts_in_cpp": len(re.findall(r"static_assert", txt))}
    for sname, cls, flist in (("SimConfig", SimConfig, SIMCONFIG_FIELDS), ("SimDiagnostics", SimDiagnostics, SIMDIAG_FIELDS)):
        cf = parse_cpp_struct(txt, sname)
        py = []
        for fname, ft in flist:
            if hasattr(ft, "_length_"):
                base = "int32_t" if ft._type_ is _I else "double"
                py.append((fname, base, ft._length_))
            else:
                py.append((fname, "int32_t" if ft is _I else "double", 1))
        offs, size = c_layout(cf)
        py_offs = [getattr(cls, f[0]).offset for f in flist]
        res[sname] = {
            "n_fields_cpp": len(cf), "n_fields_ctypes": len(py),
            "names_types_order_match": cf == py,
            "cpp_layout_size": size, "ctypes_sizeof": ctypes.sizeof(cls),
            "offsets_match": offs == py_offs,
        }
        res[sname]["pass"] = bool(res[sname]["names_types_order_match"] and size == ctypes.sizeof(cls)
                                  and res[sname]["offsets_match"])
    sig = re.search(r"int32_t\s+run_space_lem\s*\((.*?)\)\s*\{", txt, re.S).group(1)
    params = [p.strip() for p in sig.split(",")]
    exp = ["const SimConfig* cfg_ptr", "const double* unit_noise", "const double* init_R_override",
           "const double* init_H_override", "double* out_eta", "double* out_R", "double* out_H", "double* out_Q",
           "double* out_Qs", "double* out_snap_eta", "double* out_snap_H", "int32_t max_snaps",
           "SimDiagnostics* diag_out"]
    res["run_space_lem_signature_match"] = [re.sub(r"\s+", " ", p) for p in params] == exp
    res["pass"] = bool(res["SimConfig"]["pass"] and res["SimDiagnostics"]["pass"] and res["run_space_lem_signature_match"])
    return res


def default_cfg_values(nx, ny, dx):
    """Unused-field defaults copied from space_wrapper.make_default_config (provenance above),
    then every frozen CP108 field overridden explicitly."""
    v = {
        "nx": int(nx), "ny": int(ny), "dx": dx, "dy": dx, "n_steps": 60, "duration_yr": 1.0e6,
        "outlet_mask": 1, "bc_mode": 0, "routing_mode": 0, "mfd_p": 2.0, "z0": 0.0, "sx": 0.0, "sy": 0.0,
        "H0": 0.0, "noise_rms": 0.0, "runoff_r": 1.0, "K_r": 1.0e-5, "K_s": 2.0e-5, "m_exp": 0.5,
        "V_settle": 1.0, "H_star": 0.5, "phi": 0.25, "F_f": 0.15, "A_crit": 0.0, "space_gs_iters": 6,
        "D_hill": 0.0, "S_crit": 0.80, "alpha_crit": 0.92, "diff_2d_iso": 1, "mech_id": 0, "uniform_U": 0.0,
        "facing": 1.0, "W_tot": 0.0, "x0_m": 0.5 * nx * dx, "strike_deg": 0.0, "kappa_f": 0.0,
        "dip_deg": 50.0, "hinge_w": 500.0, "f_hw": 0.0, "g_y": 0.0, "c_y": 0.0, "u_fw": 0.0, "g_fw": 0.0,
        "lambda_flex": 8000.0, "a_roll": 0.0, "L_roll": 400.0, "a_grab": 0.0, "w_grab": 250.0,
        "n_inflows": 0, "inflow_edge": [0, 0], "inflow_pos": [0.5 * ny * dx] * 2, "inflow_sigma": [100.0] * 2,
        "inflow_A_ext": [0.0] * 2, "inflow_beta_sed": [0.0] * 2, "inflow_d_apex": [0.0] * 2,
        "record_stride": 0, "lith_mode": 0, "lith_K_ratio": 1.0, "lith_z_mid": 0.0, "lith_thick": 80.0,
        "lith_dip_deg": 0.0, "lith_strike_deg": 0.0, "lith_kappa": 0.0, "lith_plunge_y": 0.0,
        "lith_trans_w": 15.0, "lith_x0_m": 0.5 * nx * dx, "lith2_z_offset": 150.0, "lith2_thick": 40.0,
        "lith2_K_ratio": 1.0, "range_width_m": 0.65 * nx * dx, "range_east_w": 400.0, "range_asym": 0.35,
        "inflow_p_fan": [3.0] * 2, "range_east_dstrike_deg": 0.0, "sy_hw": 0.0, "inflow_front_strike_deg": 0.0,
        "mfd_p_chan": 12.0, "A_trans": 5.0e4, "omega_crit": 0.0, "lith_log_blend": 0, "cliff_diff_enable": 0,
        "S_cliff": 1.55, "cliff_D_gamma": 0.25, "joint_amp": 0.0, "joint_angle_deg": 0.0,
        "joint_lambda_m": 220.0, "joint_seed": 101, "micro_rough_m": 0.0, "inflow_L_inf_m": 0.0,
        "range_convex_shoulder": 0,
    }
    return v


def trial_cfg_values(K_r, nx=NX, ny=NY, n_steps=None, duration_yr=None):
    v = default_cfg_values(nx, ny, DX)
    for k, val in ENGINE_FIXED.items():
        if k in v:
            v[k] = val
    v["K_r"] = float(K_r)
    v["K_s"] = float(K_r)
    if n_steps is not None:
        v["n_steps"] = int(n_steps)
    if duration_yr is not None:
        v["duration_yr"] = float(duration_yr)
    if set(v.keys()) != set(f[0] for f in SIMCONFIG_FIELDS):
        raise GuardError("cfg field set does not match SimConfig")
    return v


def validate_cfg_against_cpp(v):
    """Checks mirroring the C++ behaviour (space_lem.cpp) for the frozen values."""
    issues = []
    if v["nx"] < 1 or v["ny"] < 1 or v["dx"] <= 0 or v["dy"] <= 0 or v["n_steps"] < 0:
        issues.append("run_space_lem returns -2 for these grid values")
    if v["outlet_mask"] == 0:
        issues.append("outlet_mask 0 disables fluvial (has_fluvial false)")
    if not (0.5 <= v["alpha_crit"] <= 0.995):
        issues.append("alpha_crit would be clamped to [0.5, 0.995]")
    if v["S_crit"] < 1e-3 or v["S_crit"] >= 1e4:
        issues.append("S_crit outside nonlinear range [1e-3, 1e4)")
    if not (0.0 <= v["phi"] <= 0.45):
        issues.append("phi outside documented [0, 0.45]")
    if not (0.0 <= v["F_f"] <= 0.5):
        issues.append("F_f outside documented [0, 0.5]")
    if v["H_star"] < 1e-4:
        issues.append("H_star clamped to >= 1e-4")
    if abs(v["m_exp"] - 0.5) > 1e-12:
        issues.append("m_exp != 0.5 (not the sqrt fast path)")
    if v["mech_id"] != 5:
        issues.append("mech_id must be 5 (uniform U)")
    if v["routing_mode"] != 0 or v["bc_mode"] != 0:
        issues.append("routing_mode/bc_mode must be 0")
    if v["joint_amp"] > 1e-9 or v["micro_rough_m"] != 0.0 or v["cliff_diff_enable"] != 0 or v["lith_mode"] != 0:
        issues.append("feature flags not off")
    if v["n_inflows"] != 0 or v["noise_rms"] != 0.0 or v["record_stride"] != 0:
        issues.append("inflow/noise/snapshots not off")
    if v["K_r"] <= 0 or v["K_s"] != v["K_r"]:
        issues.append("K_r must be > 0 and K_s == K_r")
    return issues

# ----------------------------------------------------------------------------------------
# Solver child process (the ONLY place a dylib is ever loaded)
# ----------------------------------------------------------------------------------------


def _fill_cfg(v):
    cfg = SimConfig()
    for name, ft in SIMCONFIG_FIELDS:
        val = v[name]
        if hasattr(ft, "_length_"):
            arr = getattr(cfg, name)
            for k in range(ft._length_):
                arr[k] = val[k]
        else:
            setattr(cfg, name, val)
    return cfg


def _solver_child_main(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, H0):
    msg = {}
    try:
        t0 = time.perf_counter()
        if sha256_file(lib_abs) != lib_sha:
            raise GuardError("dylib sha256 mismatch in child")
        lib = ctypes.CDLL(lib_abs)
        fn = lib.run_space_lem
        dp = ctypes.POINTER(ctypes.c_double)
        fn.argtypes = [ctypes.POINTER(SimConfig)] + [dp] * 10 + [ctypes.c_int32, ctypes.POINTER(SimDiagnostics)]
        fn.restype = ctypes.c_int32
        cfg = _fill_cfg(cfg_values)
        N = int(cfg_values["nx"]) * int(cfg_values["ny"])
        R0c = np.ascontiguousarray(R0, dtype=np.float64).ravel()
        H0c = np.ascontiguousarray(H0, dtype=np.float64).ravel()
        if R0c.size != N or H0c.size != N:
            raise GuardError("override size mismatch")
        out_eta = np.empty(N, dtype=np.float64)
        diag = SimDiagnostics()
        null = dp()
        t1 = time.perf_counter()
        rc = fn(ctypes.byref(cfg), null, R0c.ctypes.data_as(dp), H0c.ctypes.data_as(dp),
                out_eta.ctypes.data_as(dp), null, null, null, null, null, null, ctypes.c_int32(0),
                ctypes.byref(diag))
        t2 = time.perf_counter()
        msg = {"rc": int(rc), "diag": {f[0]: (int(getattr(diag, f[0])) if f[1] is _I else finite_or_none(getattr(diag, f[0])))
                                       for f in SIMDIAG_FIELDS},
               "eta": out_eta, "load_wall_s": t1 - t0, "call_wall_s": t2 - t1, "error": None}
    except BaseException as exc:  # report, never raise across the pipe
        msg = {"error": ("%s: %s" % (type(exc).__name__, exc)).replace(repo_root_str, "<repo>")}
    try:
        conn.send(msg)
    finally:
        conn.close()


def run_solver_in_child(repo_root, cfg_values, R0, H0, timeout_s, target=None):
    """Spawn a fresh interpreter, run exactly one solver call, enforce a hard wall cap."""
    ctx = multiprocessing.get_context("spawn")
    rconn, wconn = ctx.Pipe(duplex=False)
    lib_abs = str(Path(repo_root) / PINS["e0_dylib"]["path"])
    tgt = target if target is not None else _solver_child_main
    p = ctx.Process(target=tgt, args=(wconn, lib_abs, PINS["e0_dylib"]["sha256"], str(repo_root),
                                      cfg_values, R0, H0))
    t0 = time.perf_counter()
    p.start()
    wconn.close()
    msg = None
    if rconn.poll(timeout_s):
        try:
            msg = rconn.recv()
        except EOFError:
            msg = {"error": "child exited without result"}
    wall = time.perf_counter() - t0
    if msg is None:
        p.terminate()
        p.join(10)
        if p.is_alive():
            p.kill()
            p.join(5)
        return {"timeout": True, "error": "per-call wall cap exceeded", "child_wall_s": wall}
    p.join(30)
    msg["timeout"] = False
    msg["child_wall_s"] = wall
    msg["exitcode"] = p.exitcode
    return msg


class SolverBudget(object):
    def __init__(self, max_calls):
        self.max_calls = int(max_calls)
        self.used = 0

    def consume(self):
        if self.used >= self.max_calls:
            raise GuardError("solver call cap exceeded (%d)" % self.max_calls)
        self.used += 1

# ----------------------------------------------------------------------------------------
# Guards for execute
# ----------------------------------------------------------------------------------------
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def check_review(pkg_dir, review_sha):
    if not review_sha or not HEX64.match(review_sha):
        raise GuardError("--require-review-sha256 missing or not 64 lowercase hex")
    p = Path(pkg_dir) / REVIEW_NAME
    if not p.is_file() or p.is_symlink():
        raise GuardError("independent readiness review file missing")
    if sha256_file(p) != review_sha:
        raise GuardError("review sha256 mismatch")
    lines = [ln.rstrip("\r") for ln in p.read_text(encoding="utf-8").split("\n")]
    verdict_lines = [ln.strip() for ln in lines if ln.strip().startswith("VERDICT:")]
    if CLEAR_VERDICT_LINE not in lines:
        raise GuardError("review lacks standalone line '%s'" % CLEAR_VERDICT_LINE)
    others = [ln for ln in verdict_lines if ln != CLEAR_VERDICT_LINE]
    if others:
        raise GuardError("review contains conflicting VERDICT line(s): %s" % others[:3])
    return True


def check_manifest(pkg_dir, repo_root, manifest_sha):
    if not manifest_sha or not HEX64.match(manifest_sha):
        raise GuardError("--require-manifest-sha256 missing or not 64 lowercase hex")
    p = Path(pkg_dir) / MANIFEST_NAME
    if not p.is_file():
        raise GuardError("manifest missing")
    if sha256_file(p) != manifest_sha:
        raise GuardError("manifest sha256 mismatch")
    man = strict_json_load(p)
    names = [e["name"] for e in man["package_files"]]
    if sorted(names) != sorted(PACKAGE_FILES):
        raise GuardError("manifest package file list mismatch")
    for e in man["package_files"]:
        fp = Path(pkg_dir) / e["name"]
        if not fp.is_file() or sha256_file(fp) != e["sha256"] or fp.stat().st_size != e["bytes"]:
            raise GuardError("package file changed since manifest: %s" % e["name"])
    for name, pin in PINS.items():
        if man["pinned_inputs"][name]["sha256"] != pin["sha256"] or man["pinned_inputs"][name]["path"] != pin["path"]:
            raise GuardError("manifest pin mismatch: %s" % name)
    verify_pins(repo_root)
    return man


def preflight_execute(pkg_dir, repo_root, review_sha, manifest_sha):
    pkg_dir = Path(pkg_dir)
    if (pkg_dir / "results").exists():
        raise GuardError("results/ already exists; refusing (0 retries)")
    check_review(pkg_dir, review_sha)
    man = check_manifest(pkg_dir, repo_root, manifest_sha)
    spec = strict_json_load(pkg_dir / SPEC_NAME)
    if spec.get("frozen_design") != json.loads(json.dumps(FROZEN)):
        raise GuardError("SPEC frozen_design differs from runner FROZEN constants")
    for t in FROZEN["trials"]:
        if t["kind"] == "candidate":
            issues = validate_cfg_against_cpp(trial_cfg_values(t["K_r"]))
            if issues:
                raise GuardError("cfg validation failed: %s" % issues)
    if sum(t["solver_calls"] for t in FROZEN["trials"]) > FROZEN["caps"]["max_solver_calls"]:
        raise GuardError("planned solver calls exceed cap")
    return man

# ----------------------------------------------------------------------------------------
# Privacy scan
# ----------------------------------------------------------------------------------------


def privacy_tokens():
    toks = [b"/" + b"Users" + b"/"]  # split literal so this file does not match itself
    try:
        u = getpass.getuser()
        if u and len(u) >= 3:
            toks.append(u.encode())
    except Exception:
        pass
    home = str(Path.home())
    if len(home) > 1:
        toks.append(home.encode())
    return toks


def privacy_scan(paths):
    toks = privacy_tokens()
    hits = []
    for p in paths:
        data = Path(p).read_bytes()
        for t in toks:
            if t in data:
                hits.append(Path(p).name)
                break
    return hits

# ----------------------------------------------------------------------------------------
# Plotting (execute only; MPLCONFIGDIR redirected to a temp dir)
# ----------------------------------------------------------------------------------------


def _mpl():
    if "MPLCONFIGDIR" not in os.environ:
        os.environ["MPLCONFIGDIR"] = tempfile.mkdtemp(prefix="cp108_mpl_")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def hillshade(z, dx=DX, az_deg=315.0, alt_deg=45.0):
    gy, gx = np.gradient(z, dx)  # gy: d/dNorth (origin lower), gx: d/dEast
    az, alt = math.radians(az_deg), math.radians(alt_deg)
    lx, ly, lz = math.sin(az) * math.cos(alt), math.cos(az) * math.cos(alt), math.sin(alt)
    nrm = np.sqrt(gx * gx + gy * gy + 1.0)
    return np.clip((-gx * lx - gy * ly + lz) / nrm, 0.0, 1.0)


def render_trial_png(path, obs, z, arrs, metrics, title):
    plt = _mpl()
    b = FROZEN["site"]["grid"]["roi_utm_bounds_EminEmaxNminNmax"]
    ext = [b[0] / 1000.0, b[1] / 1000.0, b[2] / 1000.0, b[3] / 1000.0]
    mb = arrs["M_BASIN"]
    vmin, vmax = float(obs[mb].min()), float(obs[mb].max())
    xs = (b[0] + (np.arange(NX) + 0.5) * DX) / 1000.0
    ys = (b[2] + (np.arange(NY) + 0.5) * DX) / 1000.0

    def _draw(dpi):
        fig, axs = plt.subplots(1, 2, figsize=(14.0, 6.4))
        for ax, surf, lab in ((axs[0], obs, "Measured (USGS 3DEP 1 m -> 25 m)"), (axs[1], z, "Simulated: " + title)):
            im = ax.imshow(surf, origin="lower", extent=ext, cmap="terrain", vmin=vmin, vmax=vmax)
            ax.imshow(hillshade(surf), origin="lower", extent=ext, cmap="gray", alpha=0.35)
            ax.contour(xs, ys, mb.astype(float), levels=[0.5], colors="k", linewidths=1.0)
            ax.contour(xs, ys, arrs["M_HOLD"].astype(float), levels=[0.5], colors="m", linewidths=1.0)
            ax.set_title(lab, fontsize=10)
            ax.set_xlabel("UTM 10N E (km)")
            ax.set_ylabel("UTM 10N N (km)")
        och = np.ma.masked_where(~arrs["OBS_MAIN_CH"], np.ones_like(obs))
        from matplotlib.colors import ListedColormap
        axs[1].imshow(och, origin="lower", extent=ext, cmap=ListedColormap(["cyan"]), vmin=0, vmax=1, alpha=0.9,
                      interpolation="nearest")
        fig.subplots_adjust(left=0.06, right=0.86, top=0.88, bottom=0.22, wspace=0.25)
        cax = fig.add_axes([0.88, 0.25, 0.015, 0.6])
        fig.colorbar(im, cax=cax, label="elevation (m NAVD88); scale = obs basin range")
        lines = []
        for mname in ("M_CAL", "M_HOLD", "M_BASIN"):
            mm = metrics[mname]
            r = mm["dd_ratio"]
            lines.append("%s: RMSE %.2f m  bias %+.2f m  F1 %.3f  Dd ratio %s" % (
                mname, mm["rmse_m"], mm["bias_m"], mm["f1"], ("%.3f" % r) if r is not None else "n/a"))
        fig.text(0.01, 0.01, "\n".join(lines) + "\nblack = basin, magenta = holdout, cyan = obs main channels (A >= 0.25 km2)",
                 fontsize=8, family="monospace", va="bottom")
        fig.suptitle(FROZEN["banner"], fontsize=11, fontweight="bold")
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi)
        plt.close(fig)
        return buf.getvalue()

    data = _draw(100)
    if len(data) > FROZEN["caps"]["png_bytes_each"]:
        data = _draw(72)
    if len(data) > FROZEN["caps"]["png_bytes_each"]:
        return None
    _write_bytes(path, data)
    return len(data)


def render_trend_png(path, rows, selected_index):
    plt = _mpl()
    rows = sorted(rows, key=lambda r: r["trial_index"])
    base = [r for r in rows if r["kind"] == "baseline"]
    fig, axs = plt.subplots(3, 1, figsize=(8.0, 9.0), sharex=True)
    specs = (("rmse", "elevation RMSE (m)"), ("f1", "main-channel F1"), ("dd_ratio", "Dd ratio sim/obs"))
    for ax, (key, lab) in zip(axs, specs):
        for side, col in (("cal", "tab:blue"), ("hold", "tab:red")):
            xs = [r["trial_index"] for r in rows if r.get(key + "_" + side) is not None]
            ys = [r[key + "_" + side] for r in rows if r.get(key + "_" + side) is not None]
            ax.plot(xs, ys, "o-", color=col, label=side.upper())
            if base and base[0].get(key + "_" + side) is not None:
                ax.axhline(base[0][key + "_" + side], color=col, ls="--", lw=0.8, label="B0 " + side.upper())
            for r in rows:
                if r["trial_index"] == selected_index and r.get(key + "_" + side) is not None:
                    ax.plot([r["trial_index"]], [r[key + "_" + side]], "*", ms=16, color="gold", mec="k")
        if key == "dd_ratio":
            ax.axhline(1.0, color="gray", lw=0.6)
        ax.set_ylabel(lab)
        ax.legend(fontsize=7, ncol=4)
    axs[-1].set_xticks([t["index"] for t in FROZEN["trials"]])
    axs[-1].set_xticklabels(["%d %s" % (t["index"], t["id"]) for t in FROZEN["trials"]], rotation=20, fontsize=8)
    axs[-1].set_xlim(0.5, len(FROZEN["trials"]) + 0.5)
    axs[-1].set_xlabel("trial index (star = selected by M_CAL RMSE)")
    fig.suptitle("CP108 Elder Creek trend (comparable trials only)\n" + FROZEN["banner"], fontsize=9)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100)
    plt.close(fig)
    data = buf.getvalue()
    if len(data) > FROZEN["caps"]["png_bytes_each"]:
        return None
    _write_bytes(path, data)
    return len(data)

# ----------------------------------------------------------------------------------------
# Execute
# ----------------------------------------------------------------------------------------
TREND_COLS = ["trial_index", "trial_id", "kind", "K_r", "rmse_cal", "rmse_hold", "rmse_basin", "bias_cal",
              "bias_hold", "f1_cal", "f1_hold", "f1_basin", "dd_ratio_cal", "dd_ratio_hold", "dd_ratio_basin",
              "abs_ln_dd_cal", "abs_ln_dd_hold", "rc", "diag_ok", "call_wall_s"]
FAIL_COLS = ["trial_index", "trial_id", "K_r", "reason", "rc", "diag_ok", "child_wall_s"]


def _write_bytes(path, data):
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)


def _append_csv(path, cols, row):
    new = not Path(path).exists()
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if new:
            w.writeheader()
        w.writerow({c: ("" if row.get(c) is None else row.get(c)) for c in cols})
    os.chmod(path, 0o644)


def _trend_row(t, metrics, rc, ok, wall):
    c, h, b = metrics["M_CAL"], metrics["M_HOLD"], metrics["M_BASIN"]
    return {"trial_index": t["index"], "trial_id": t["id"], "kind": t["kind"], "K_r": t.get("K_r"),
            "rmse_cal": c["rmse_m"], "rmse_hold": h["rmse_m"], "rmse_basin": b["rmse_m"],
            "bias_cal": c["bias_m"], "bias_hold": h["bias_m"], "f1_cal": c["f1"], "f1_hold": h["f1"],
            "f1_basin": b["f1"], "dd_ratio_cal": c["dd_ratio"], "dd_ratio_hold": h["dd_ratio"],
            "dd_ratio_basin": b["dd_ratio"], "abs_ln_dd_cal": c["abs_ln_dd_ratio"],
            "abs_ln_dd_hold": h["abs_ln_dd_ratio"], "rc": rc, "diag_ok": ok, "call_wall_s": wall}


def _dir_bytes(d):
    return sum(p.stat().st_size for p in Path(d).iterdir() if p.is_file())


def select_candidate(rows):
    cands = [r for r in rows if r["kind"] == "candidate"]
    if not cands:
        return None
    best = sorted(cands, key=lambda r: (r["rmse_cal"], -r["f1_cal"], r["trial_index"]))[0]
    return best["trial_index"]


def execute_trials(pkg_dir, repo_root, solver=None, budget=None):
    """Run B0 + candidates. `solver(cfg_values, R0, H0, timeout_s)` defaults to the spawned child."""
    pkg_dir = Path(pkg_dir)
    res = pkg_dir / "results"
    if res.exists():
        raise GuardError("results/ already exists; refusing")
    t_start = time.perf_counter()
    arrs = load_frozen_npz(pkg_dir)
    fresh, obs_topo, _ = build_frozen_arrays(repo_root)
    for k in ("obs", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH", "M_NLDI_DIAG"):
        if not np.array_equal(fresh[k], arrs[k]):
            raise GuardError("frozen npz array %s differs from recomputation" % k)
    if float(np.max(np.abs(fresh["IC"] - arrs["IC"]))) > 1e-9:
        raise GuardError("frozen IC differs from recomputation")
    res.mkdir(mode=0o755)
    obs = arrs["obs"]
    ic = np.ascontiguousarray(arrs["IC"], dtype=np.float64)
    masks = {"M_CAL": arrs["M_CAL"], "M_HOLD": arrs["M_HOLD"], "M_BASIN": arrs["M_BASIN"]}
    caps = FROZEN["caps"]
    if budget is None:
        budget = SolverBudget(caps["max_solver_calls"])
    if solver is None:
        def solver(cfgv, R0, H0, timeout_s):
            return run_solver_in_child(repo_root, cfgv, R0, H0, timeout_s)
    trend_csv = res / "cp108_elder_creek_trend.csv"
    fail_csv = res / "cp108_elder_creek_failures.csv"
    trend_png = res / "cp108_elder_creek_trend.png"
    rows, trials_out = [], []
    stop_reason = None
    for t in FROZEN["trials"]:
        rec = {"index": t["index"], "id": t["id"], "kind": t["kind"], "K_r": t.get("K_r")}
        if t["kind"] == "baseline":
            z, rc, ok, wall, diag = ic.copy(), 0, 1, 0.0, None
        else:
            if stop_reason is not None:
                rec.update({"comparable": False, "reason": "not run: " + stop_reason})
                _append_csv(fail_csv, FAIL_COLS, {"trial_index": t["index"], "trial_id": t["id"],
                                                  "K_r": t["K_r"], "reason": rec["reason"]})
                trials_out.append(rec)
                continue
            elapsed = time.perf_counter() - t_start
            remaining = caps["total_wall_s"] - elapsed
            if remaining <= 1.0:
                stop_reason = "total wall cap reached"
                rec.update({"comparable": False, "reason": "not run: " + stop_reason})
                _append_csv(fail_csv, FAIL_COLS, {"trial_index": t["index"], "trial_id": t["id"],
                                                  "K_r": t["K_r"], "reason": rec["reason"]})
                trials_out.append(rec)
                continue
            cfgv = trial_cfg_values(t["K_r"])
            budget.consume()
            out = solver(cfgv, ic, np.zeros_like(ic), min(caps["per_call_wall_s"], remaining))
            rc = out.get("rc")
            diag = out.get("diag")
            ok = None if diag is None else diag.get("ok")
            wall = out.get("call_wall_s")
            eta = out.get("eta")
            reason = None
            if out.get("timeout"):
                reason = "cap abort: per-call/total wall cap"
            elif out.get("error"):
                reason = "child error: " + str(out["error"])[:300]
            elif rc != 0:
                reason = "nonzero rc %s" % rc
            elif ok != 1:
                reason = "diag.ok != 1"
            elif eta is None or eta.size != ic.size or not np.all(np.isfinite(eta)):
                reason = "nonfinite or missing terminal eta"
            rec.update({"rc": rc, "diag": diag, "call_wall_s": finite_or_none(wall),
                        "child_wall_s": finite_or_none(out.get("child_wall_s")),
                        "load_wall_s": finite_or_none(out.get("load_wall_s"))})
            if reason is not None:
                rec.update({"comparable": False, "reason": reason})
                _append_csv(fail_csv, FAIL_COLS, {"trial_index": t["index"], "trial_id": t["id"], "K_r": t["K_r"],
                                                  "reason": reason, "rc": rc, "diag_ok": ok,
                                                  "child_wall_s": out.get("child_wall_s")})
                trials_out.append(rec)
                if out.get("timeout"):
                    stop_reason = "previous call hit wall cap"
                continue
            z = eta.reshape(ic.shape)
        m = compute_metrics(z, obs, obs_topo, masks)
        np.savez_compressed(res / ("cp108_trial%02d_%s_terminal_eta.npz" % (t["index"], t["id"])), eta=z)
        os.chmod(res / ("cp108_trial%02d_%s_terminal_eta.npz" % (t["index"], t["id"])), 0o644)
        png_b = render_trial_png(res / ("cp108_trial%02d_%s_terminal.png" % (t["index"], t["id"])), obs, z, arrs, m, t["id"])
        row = _trend_row(t, m, rc, ok, wall)
        rows.append(row)
        _append_csv(trend_csv, TREND_COLS, row)
        render_trend_png(trend_png, rows, select_candidate(rows))
        rec.update({"comparable": True, "metrics": m, "png_bytes": png_b})
        trials_out.append(rec)
        if _dir_bytes(res) > caps["results_storage_bytes"]:
            stop_reason = "results storage cap exceeded"
    sel = select_candidate(rows)
    render_trend_png(trend_png, rows, sel)
    summary = {
        "schema": "v9.8-cp108-run-summary-v1", "checkpoint": "CP108", "attempt": "ATT-108-A",
        "banner": FROZEN["banner"], "solver_calls_used": budget.used, "solver_call_cap": budget.max_calls,
        "selected_trial_index": sel, "selection_rule": FROZEN["selection_rule"], "stop_reason": stop_reason,
        "total_wall_s": time.perf_counter() - t_start, "trials": trials_out,
        "claim_limits": FROZEN["claim_limits"],
    }
    txt = dumps_strict(json.loads(json.dumps(summary, default=_json_default), parse_constant=lambda c: None))
    _write_bytes(res / "cp108_run_summary.json", txt.encode("utf-8"))
    summary["results_bytes"] = _dir_bytes(res)
    return summary


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return finite_or_none(o)
    if isinstance(o, np.ndarray):
        return None
    if isinstance(o, Path):
        return o.name
    raise TypeError(type(o))

# ----------------------------------------------------------------------------------------
# Readiness check
# ----------------------------------------------------------------------------------------


def readiness_check(pkg_dir=None, repo_root=None):
    pkg_dir = Path(pkg_dir) if pkg_dir else default_pkg_dir()
    repo_root = Path(repo_root) if repo_root else default_repo_root()
    gates = {}
    rep = {"schema": "v9.8-cp108-readiness-report-v1", "dylib_loaded": False}
    rep["pins"] = verify_pins(repo_root)
    gates["G1_PINS"] = True
    arrs, topo, d = build_frozen_arrays(repo_root)
    obs, mb = arrs["obs"], arrs["M_BASIN"]
    # D8 reproduction of archived extractor
    a_km2 = topo["A_m2"] / 1e6
    dA_max = float(np.max(np.abs(a_km2 - d["A_d8_km2"])))
    ch_eq = bool(np.array_equal((topo["A_m2"] >= 0.10e6) & mb, d["chan_d8_0p10"]))  # archived mask is basin-restricted
    up_out = upstream_mask(topo["recv"], FROZEN["site"]["outlet_rc"])
    rep["d8_reproduction"] = {"max_abs_A_diff_km2_vs_archived": dA_max, "chan_d8_0p10_in_basin_equal": ch_eq,
                              "upstream_of_outlet_equals_M_BASIN": bool(np.array_equal(up_out, mb)),
                              "interior_pits": topo["pits"], "all_links_strictly_downhill": topo["downhill_ok"]}
    gates["G3_D8_REPRODUCTION"] = bool(dA_max < 1e-9 and ch_eq and np.array_equal(up_out, mb) and topo["downhill_ok"])
    # NLDI
    cov, _ = nldi_coverage(repo_root, mb)
    rep["nldi_coverage"] = cov
    gates["G2_NLDI_COVERAGE"] = cov["pass"]
    # Holdout
    m_hold, m_cal, m1, m2 = arrs["M_HOLD"], arrs["M_CAL"], None, None
    _, _, m1, m2 = holdout_masks(topo, mb)
    hf = float(m_hold.sum()) / float(mb.sum())
    bad, rr_cal = drains_to_own_root(topo["recv"], m_hold, m_cal, FROZEN["holdout"]["roots_rc"])
    ch10 = topo["A_m2"] >= 0.10e6
    lh = float(np.sum(topo["L"][ch10 & m_hold]))
    lc = float(np.sum(topo["L"][ch10 & m_cal]))
    H = FROZEN["holdout"]
    rep["holdout"] = {"hold_cells": int(m_hold.sum()), "cal_cells": int(m_cal.sum()), "hold_area_frac": hf,
                      "expected": H["expected_hold_area_frac"], "abs_diff": abs(hf - H["expected_hold_area_frac"]),
                      "sub_basin_cells": [int(m1.sum()), int(m2.sum())], "sub_basins_overlap": int(np.sum(m1 & m2)),
                      "overlap_cal_hold": int(np.sum(m_hold & m_cal)), "n_cc4_hold": count_cc4(m_hold),
                      "n_cc4_cal": count_cc4(m_cal), "hold_cells_not_draining_to_own_root": bad,
                      "root_receivers_in_cal": rr_cal, "obs_channel_len_hold_m": lh, "obs_channel_len_cal_m": lc}
    gates["G4_HOLDOUT"] = bool(abs(hf - H["expected_hold_area_frac"]) <= H["hold_frac_abs_tol"]
                               and int(np.sum(m_hold & m_cal)) == 0 and bad == 0 and rr_cal
                               and lh >= H["min_obs_channel_len_m_each_side"] and lc >= H["min_obs_channel_len_m_each_side"]
                               and count_cc4(m_hold) == 2 and count_cc4(m_cal) == 1
                               and int((m_hold | m_cal).sum()) == int(mb.sum()))
    masks = {"M_CAL": m_cal, "M_HOLD": m_hold, "M_BASIN": mb}
    # Metric sanity
    mo = compute_metrics(obs, obs, topo, masks, sim_topo=topo)
    rep["obs_vs_obs"] = mo
    sane = all(abs(mo[k]["rmse_m"]) == 0.0 and mo[k]["f1"] == 1.0 and mo[k]["dd_ratio"] == 1.0 for k in mo)
    rep["obs_Dd_km_per_km2"] = {k: mo[k]["dd_obs"] for k in mo}
    rep["archived_DdD8_basin"] = FROZEN["metrics"]["archived_obs_DdD8_km_per_km2"]
    gates["G5_METRIC_SANITY"] = bool(sane and abs(mo["M_BASIN"]["dd_obs"] - FROZEN["metrics"]["archived_obs_DdD8_km_per_km2"]) < 1e-6)
    # B0
    ic = arrs["IC"]
    t0 = time.perf_counter()
    b0 = compute_metrics(ic, obs, topo, masks)
    rep["B0_metrics"] = b0
    rep["metric_eval_wall_s"] = time.perf_counter() - t0
    # IC props
    rep["ic"] = {"finite": bool(np.all(np.isfinite(ic))), "min": float(ic.min()), "max": float(ic.max()),
                 "obs_min": float(obs.min()), "obs_max": float(obs.max()),
                 "mean_abs_diff_obs_minus_ic_basin": float(np.mean(np.abs(obs[mb] - ic[mb]))),
                 "relief_basin_obs": float(obs[mb].max() - obs[mb].min()),
                 "relief_basin_ic": float(ic[mb].max() - ic[mb].min())}
    gates["G6_IC"] = bool(rep["ic"]["finite"] and ic.shape == (NY, NX) and ic.min() >= obs.min() - 1e-9
                          and ic.max() <= obs.max() + 1e-9)
    # NPZ parity (if present)
    npz_p = pkg_dir / NPZ_NAME
    if npz_p.is_file():
        fz = load_frozen_npz(pkg_dir)
        par = {}
        for k, v in arrs.items():
            if k == "IC":
                par[k] = bool(k in fz and float(np.max(np.abs(fz[k] - v))) <= 1e-9)
            else:
                par[k] = bool(k in fz and np.array_equal(fz[k], v))
        par["no_extra_keys"] = sorted(fz.keys()) == sorted(arrs.keys())
        rep["npz_parity"] = par
        gates["G6b_NPZ_PARITY"] = all(par.values())
    else:
        gates["G6b_NPZ_PARITY"] = False
    # ABI
    rep["abi"] = abi_check(repo_root)
    gates["G7_ABI_STRUCTS"] = rep["abi"]["pass"]
    # cfg validation
    iss = {t["id"]: validate_cfg_against_cpp(trial_cfg_values(t["K_r"])) for t in FROZEN["trials"] if t["kind"] == "candidate"}
    rep["cfg_validation_issues"] = iss
    gates["G8_CFG_VALID"] = all(len(v) == 0 for v in iss.values())
    # Spec parity
    sp = pkg_dir / SPEC_NAME
    if sp.is_file():
        spec = strict_json_load(sp)
        gates["G9_SPEC_PARITY"] = bool(spec.get("frozen_design") == json.loads(json.dumps(FROZEN))
                                       and spec.get("pinned_inputs", {}).keys() == PINS.keys())
    else:
        gates["G9_SPEC_PARITY"] = False
    # Manifest
    mp = pkg_dir / MANIFEST_NAME
    if mp.is_file():
        try:
            check_manifest(pkg_dir, repo_root, sha256_file(mp))
            gates["G10_MANIFEST"] = True
        except GuardError as e:
            rep["manifest_error"] = str(e)
            gates["G10_MANIFEST"] = False
    else:
        gates["G10_MANIFEST"] = False
    # Guards self-test (temp dirs only)
    rep["guard_selftest"] = guard_selftest(repo_root)
    gates["G11_GUARDS"] = all(rep["guard_selftest"].values())
    # Results absent + privacy
    gates["G12_RESULTS_ABSENT"] = not (pkg_dir / "results").exists()
    files = [pkg_dir / f for f in PACKAGE_FILES + [MANIFEST_NAME] if (pkg_dir / f).is_file()]
    hits = privacy_scan(files)
    rep["privacy_hits"] = hits
    gates["G13_PRIVACY"] = len(hits) == 0
    rep["gates"] = gates
    rep["verdict"] = "READY_FOR_INDEPENDENT_REVIEW" if all(gates.values()) else "NOT_READY"
    return rep


def guard_selftest(repo_root):
    out = {}
    with tempfile.TemporaryDirectory(prefix="cp108_guard_") as td:
        td = Path(td)
        (td / "results").mkdir()
        try:
            preflight_execute(td, repo_root, "0" * 64, "0" * 64)
            out["refuses_existing_results"] = False
        except GuardError as e:
            out["refuses_existing_results"] = "results/" in str(e)
        (td / "results").rmdir()
        try:
            check_review(td, "0" * 64)
            out["refuses_missing_review"] = False
        except GuardError:
            out["refuses_missing_review"] = True
        (td / REVIEW_NAME).write_text("VERDICT: HOLD_V98_CP108\n" + CLEAR_VERDICT_LINE + "\n")
        try:
            check_review(td, sha256_file(td / REVIEW_NAME))
            out["refuses_hold_review"] = False
        except GuardError:
            out["refuses_hold_review"] = True
        (td / REVIEW_NAME).write_text("# review\n" + CLEAR_VERDICT_LINE + "\n")
        try:
            check_review(td, "f" * 64)
            out["refuses_wrong_review_sha"] = False
        except GuardError:
            out["refuses_wrong_review_sha"] = True
        try:
            out["accepts_clear_review"] = check_review(td, sha256_file(td / REVIEW_NAME))
        except GuardError:
            out["accepts_clear_review"] = False
        (td / MANIFEST_NAME).write_text("{}\n")
        try:
            check_manifest(td, repo_root, "e" * 64)
            out["refuses_wrong_manifest_sha"] = False
        except GuardError:
            out["refuses_wrong_manifest_sha"] = True
    try:
        check_denylist(P3 + "/some_sealed_dir/x.npz")
        out["refuses_denylisted_path"] = False
    except GuardError:
        out["refuses_denylisted_path"] = True
    b = SolverBudget(FROZEN["caps"]["max_solver_calls"])
    try:
        for _ in range(5):
            b.consume()
        out["refuses_fifth_call"] = False
    except GuardError:
        out["refuses_fifth_call"] = b.used == 4
    return out

# ----------------------------------------------------------------------------------------
# Smoke ABI
# ----------------------------------------------------------------------------------------
SMOKE = {"nx": 16, "ny": 16, "n_steps": 4, "duration_yr": 2000.0, "K_r": 1.0e-5}


def smoke_surface():
    n = SMOKE["nx"]
    jj, ii = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    return 400.0 + 0.04 * DX * jj + 20.0 * np.exp(-(((ii - 7.5) ** 2 + (jj - 9.0) ** 2) / 18.0))


def smoke_abi(repo_root=None):
    repo_root = Path(repo_root) if repo_root else default_repo_root()
    verify_pins(repo_root, names=["e0_dylib", "e0_source_cpp"])
    abi = abi_check(repo_root)
    if not abi["pass"]:
        raise GuardError("ABI parse check failed; refusing to load dylib")
    v = trial_cfg_values(SMOKE["K_r"], nx=SMOKE["nx"], ny=SMOKE["ny"], n_steps=SMOKE["n_steps"],
                         duration_yr=SMOKE["duration_yr"])
    R0 = smoke_surface()
    out = run_solver_in_child(repo_root, v, R0, np.zeros_like(R0), 120.0)
    eta = out.pop("eta", None)
    rep = {k: out.get(k) for k in ("rc", "diag", "error", "timeout", "load_wall_s", "call_wall_s", "child_wall_s", "exitcode")}
    if eta is not None:
        e2 = eta.reshape(R0.shape)
        rep["eta_finite"] = bool(np.all(np.isfinite(e2)))
        rep["edge_cells_unchanged_dirichlet"] = bool(np.array_equal(e2[0, :], R0[0, :]) and np.array_equal(e2[-1, :], R0[-1, :])
                                                     and np.array_equal(e2[:, 0], R0[:, 0]) and np.array_equal(e2[:, -1], R0[:, -1]))
        inner = e2[1:-1, 1:-1] - R0[1:-1, 1:-1]
        rep["interior_dz_range_m"] = [float(inner.min()), float(inner.max())]
        rep["expected_uplift_m"] = ENGINE_FIXED["uniform_U"] * SMOKE["duration_yr"]
    scale = (NX * NY) / float(SMOKE["nx"] * SMOKE["ny"]) * (ENGINE_FIXED["n_steps"] / float(SMOKE["n_steps"]))
    if out.get("call_wall_s") is not None:
        rep["linear_scaling_factor"] = scale
        rep["naive_full_call_estimate_s"] = out["call_wall_s"] * scale
    rep["smoke_config"] = SMOKE
    return rep

# ----------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------


def main(argv=None):
    ap = argparse.ArgumentParser(description="CP108 Elder Creek real-terrain runner")
    ap.add_argument("mode", nargs="?", default="readiness-check", choices=["readiness-check", "smoke-abi", "execute"])
    ap.add_argument("--require-review-sha256", default=None)
    ap.add_argument("--require-manifest-sha256", default=None)
    a = ap.parse_args(argv)
    if a.mode == "readiness-check":
        rep = readiness_check()
        sys.stdout.write(dumps_strict(json.loads(json.dumps(rep, default=_json_default))))
        return 0 if rep["verdict"] == "READY_FOR_INDEPENDENT_REVIEW" else 2
    if a.mode == "smoke-abi":
        rep = smoke_abi()
        sys.stdout.write(dumps_strict(json.loads(json.dumps(rep, default=_json_default))))
        return 0 if rep.get("rc") == 0 else 3
    pkg, root = default_pkg_dir(), default_repo_root()
    try:
        preflight_execute(pkg, root, a.require_review_sha256, a.require_manifest_sha256)
    except GuardError as e:
        sys.stderr.write("REFUSED: %s\n" % e)
        return 4
    summary = execute_trials(pkg, root)
    sys.stdout.write(dumps_strict({k: summary[k] for k in ("solver_calls_used", "selected_trial_index", "stop_reason",
                                                            "total_wall_s", "results_bytes")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
