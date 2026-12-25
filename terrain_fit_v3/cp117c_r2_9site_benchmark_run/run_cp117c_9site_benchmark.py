#!/usr/bin/env python3
"""
CP117-C R2 (`BENCH-9SITE-V1`) — Staged Wave 9-Site Real-Terrain Benchmark Runner.

CLI Modes:
  --mode dry-run               (default) Verify all 21 pinned anchors + R1 immutability, ABIs,
                               MECE tables, compile/verify out-of-tree .dylibs, print wave &
                               verified <= 180 MiB disk plan (0 benchmark runs).
  --mode smoke-a1              Execute mandatory A1 0-step + 5-step S1 (273x322, z0=425.4189 m)
                               rectangular smoke parity gate across E0_LOCKED, PERM_4A-0, PERM_4A-1.
  --mode wave1-track1          Execute all 60 Track 1 (B9-DEM-RECON) runs (float64 eta .npz)
                               + CSV/JSON + 4 3x3 grids + 18 REGIME-P site plates (E0 & P4A1) + trend.
  --mode wave2-track2-dev3     Execute 20 Track 2 runs (REGIME-G 6 + T-RATE-INV 2 + DEV-3 12).
  --mode wave3-track2-holdout  Execute Track 2 HOLDOUT-6 REGIME-P (--subwave all|3a|3b)
                               + 4 3x3 grids + 18 REGIME-P site plates (E0 & P4A1) + trend.
  --mode finalize              Verify anchors, 9/9 both tracks, T-RATE-INV, 46 PNGs, <= 180 MiB,
                               firewall, write master summary, chmod 0444.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import multiprocessing
import os
from pathlib import Path
import time
from typing import Any, Mapping, Sequence

import numpy as np

from cp117c_config_and_solvers import (
    ALL_9_SITES,
    BUILD_DIR,
    CHECKPOINT_ID,
    DEV_3_SITES,
    DX_M,
    GRID_3X3_PNG_CAP_BYTES,
    RESULTS_DIR,
    RESULTS_DISK_CAP_BYTES,
    SCOPE_ID,
    SITE_PLATE_PNG_CAP_BYTES,
    TRACK1_DEFAULT_MESH_SEED,
    TRACK1_DEV3_EXTRA_MESH_SEEDS,
    TRACK1_SOLVERS,
    TRACK2_SEED_DEFS,
    TRACK2_SEEDS,
    TRACK2_SOLVERS,
    TREND_PNG_CAP_BYTES,
    GuardError,
    assert_track2_csv_columns,
    assert_track2_firewall,
    build_fv_cfg,
    build_track1_cfg,
    build_track2_cfg,
    dumps_strict,
    ensure_cp117c_dylibs,
    finite_or_none,
    generate_pink_noise_ic,
    load_frozen_manifest,
    load_frozen_site_dem,
    run_e0_locked,
    run_perm4a0,
    run_perm4a1_fv,
    sha256_bytes,
    sha256_file,
    strict_json_load,
    verify_all_pinned_anchors,
    verify_mece_truth_tables,
    verify_solver_abis,
)
from cp117c_metrics_and_media import (
    aggregate_track2_site_cohort,
    compute_aggregate_stats,
    compute_paired_comparison,
    compute_track2_intrinsic_metrics,
    evaluate_track1_b0_baseline,
    evaluate_track1_mece_verdict,
    evaluate_track1_run,
    evaluate_track2_mece_verdict,
    extract_observed_site_distributions,
    matplotlib_media_batch,
    render_track1_3x3_grid,
    render_track1_error_trend,
    render_track1_site_3panel,
    render_track2_3x3_grid,
    render_track2_error_trend,
    render_track2_site_3panel,
    score_track2_against_site,
)

# ---------------------------------------------------------------------------
# Track 2 Realization Map (Documents Exact Mathematical Identity Reuse)
# ---------------------------------------------------------------------------
TRACK2_REGIME_P_REALIZATION_BY_SITE: dict[str, str] = {
    "S1": "REGIME_G_SHARED",
    "S2": "REGIME_P_S2",
    "S3": "REGIME_P_S3",
    "S4": "REGIME_P_S4",
    "S5": "REGIME_P_S5_S6_SHARED",
    "S6": "REGIME_P_S5_S6_SHARED",
    "S7": "REGIME_P_S7",
    "S8": "REGIME_P_S8",
    "S9": "REGIME_P_S9",
}

# Exact HB-3 media subdirectories for the 36 zoomable REGIME-P per-site 3-panel plates (CP117A_R2 §5.4)
SITE_PLATE_SUBDIRS: dict[tuple[str, str], str] = {
    ("t1", "E0_LOCKED"): "track1_regime_p_e0",
    ("t1", "PERM_4A1"): "track1_regime_p_perm4a1",
    ("t2", "E0_LOCKED"): "track2_regime_p_e0",
    ("t2", "PERM_4A1"): "track2_regime_p_perm4a1",
}

TRACK1_AGG_SPECS: tuple[tuple[str, str], ...] = (
    ("RMSE_m", "lower_better"),
    ("rel_RMSE_pct", "lower_better"),
    ("Delta_RMSE_vs_B0_m", "lower_better"),
    ("SS_B0", "higher_better"),
    ("MAE_m", "lower_better"),
    ("slope_RMSE", "lower_better"),
    ("F1_50m", "higher_better"),
    ("Chamfer_m", "lower_better"),
    ("W1_slope", "lower_better"),
    ("W1_z_norm", "lower_better"),
    ("E_grid_iso_basin", "lower_better"),
)

TRACK2_AGG_SPECS: tuple[tuple[str, str], ...] = (
    ("W1_slope_sub", "lower_better"),
    ("W1_z_norm_sub", "lower_better"),
    ("abs_rel_R_err_sub", "lower_better"),
    ("E_grid_iso_full", "lower_better"),
    ("E_grid_iso_crop160", "lower_better"),
    ("G5_n_passed_of_13_sub", "higher_better"),
    ("W1_slope_basin", "lower_better"),
)


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".tmp_{path.name}_{os.getpid()}"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _atomic_write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".tmp_{path.name}_{os.getpid()}"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(fieldnames), extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fieldnames})
    os.replace(tmp, path)


def _save_track1_terminal_npz(npz_path: Path, eta: np.ndarray) -> dict[str, Any]:
    """HB-1 closure: Track 1 stores float64(eta) ONLY (matching CP109D; max/mean H in meta JSON)."""
    npz_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = npz_path.parent / f".tmp_{npz_path.stem}_{os.getpid()}.npz"
    np.savez_compressed(tmp, eta=np.ascontiguousarray(eta, dtype=np.float64))
    os.replace(tmp, npz_path)
    return {"bytes": npz_path.stat().st_size, "sha256": sha256_file(npz_path)}


def _save_track2_terminal_npz(npz_path: Path, eta: np.ndarray, H: np.ndarray) -> dict[str, Any]:
    """Track 2 stores float64(eta, H) compressed per CP117A_R2 review Note N6."""
    npz_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = npz_path.parent / f".tmp_{npz_path.stem}_{os.getpid()}.npz"
    np.savez_compressed(
        tmp,
        eta=np.ascontiguousarray(eta, dtype=np.float64),
        H=np.ascontiguousarray(H, dtype=np.float64),
    )
    os.replace(tmp, npz_path)
    return {"bytes": npz_path.stat().st_size, "sha256": sha256_file(npz_path)}


def _cfg_digest(cfg: Mapping[str, Any], fv_cfg: Mapping[str, Any] | None = None) -> str:
    payload = {"cfg": dict(cfg), "fv_cfg": dict(fv_cfg) if fv_cfg is not None else None}
    return sha256_bytes(dumps_strict(payload).encode("utf-8"))[:16]


def _dispatch_solver(
    solver: str,
    cfg: Mapping[str, Any],
    fv_cfg: Mapping[str, Any] | None,
    init_R: np.ndarray,
    dylibs: Mapping[str, Mapping[str, Any]],
    *,
    compute_init_proj_rms: bool = False,
) -> dict[str, Any]:
    if solver == "E0_LOCKED":
        return run_e0_locked(cfg, init_R, None, dylib_info=dylibs["E0_LOCKED"])
    if solver == "PERM_4A0":
        return run_perm4a0(cfg, init_R, None, dylib_info=dylibs["PERM_4A0"])
    if solver == "PERM_4A1":
        if fv_cfg is None:
            raise GuardError("fv_cfg required for PERM_4A1")
        return run_perm4a1_fv(
            cfg, fv_cfg, init_R, None,
            compute_init_proj_rms=compute_init_proj_rms,
            dylib_info=dylibs["PERM_4A1"],
        )
    raise GuardError(f"Unknown solver: {solver!r}")


# ---------------------------------------------------------------------------
# Mode 1: dry-run (0 benchmark runs)
# ---------------------------------------------------------------------------
def run_dry_run() -> dict[str, Any]:
    anchors = verify_all_pinned_anchors()
    abis = verify_solver_abis()
    if not abis["pass"]:
        raise GuardError(f"ABI check failed: {abis}")
    mece = verify_mece_truth_tables()
    if not mece["pass"]:
        raise GuardError(f"MECE check failed: {mece}")
    dylibs = ensure_cp117c_dylibs(force_rebuild=False)
    manifest = load_frozen_manifest()

    plan = {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "mode": "dry-run",
        "benchmark_runs_executed": 0,
        "anchors_verified": anchors["total_verified_files"],
        "r1_sibling_files_untouched": anchors["n_r1_sibling_files_untouched"],
        "s5_s6_t2_regime_p_identical": anchors["s5_s6_t2_regime_p_identical"],
        "abis_verified": abis["pass"],
        "mece_8state_verified": mece["pass"],
        "dylibs": {
            k: {
                "dylib_name": v["dylib_name"],
                "dylib_bytes": v["dylib_bytes"],
                "dylib_sha256": v["dylib_sha256"],
                "src_sha256": v["src_sha256"],
                "rebuilt": v["rebuilt"],
            }
            for k, v in dylibs.items()
        },
        "wave_plan": {
            "wave1_track1": {
                "runs": 60,
                "npz_schema": "float64(eta) only (HB-1 closure; max/mean H in meta JSON)",
                "breakdown": "27 REGIME-G (9x3) + 27 REGIME-P (9x3) + 6 DEV-3 mesh-seed (1002,1003)",
                "est_wall_min_p4": "10-14",
                "est_npz_mib": 58.0,
                "media_pngs": 23,
                "media_breakdown": "4 3x3 grids (115 DPI) + 18 REGIME-P site plates (9 E0 + 9 P4A1, 120 DPI) + 1 trend",
            },
            "wave2_track2_dev3": {
                "runs": 20,
                "npz_schema": "float64(eta, H) compressed",
                "breakdown": "6 REGIME-G shared (also S1 REGIME-P) + 2 T-RATE-INV + 12 DEV-3 REGIME-P (S4, S8-B)",
                "est_wall_min_p4": "40-46",
                "est_npz_mib": 15.5,
                "completeness_note": "Stamps INCOMPLETE (3/9 REGIME-P) until Wave 3 completes",
            },
            "wave3_track2_holdout": {
                "runs": 30,
                "npz_schema": "float64(eta, H) compressed",
                "subwave_3a": "S2-B, S3, shared S5-B/S6 (L4 U=0.0225) = 18 runs (~35 min at P=4)",
                "subwave_3b": "S7, S9 = 12 runs (~24 min at P=4)",
                "est_wall_min_p4": "55-62",
                "est_npz_mib": 23.3,
                "media_pngs": 23,
                "media_breakdown": "4 3x3 grids (115 DPI) + 18 REGIME-P site plates (9 E0 + 9 P4A1, 120 DPI) + 1 trend",
            },
            "total_unique_runs": 110,
            "shared_realization_savings_runs": 12,
            "projected_total_results_mib": 146.0,
            "hard_disk_cap_mib": 180.0,
        },
        "sites": [
            {
                "site_id": s["site_id"],
                "candidate_id": s["candidate_id"],
                "split": s["split"],
                "grid": s["grid_shape_ny_nx"],
                "z_outlet_m": s["z_outlet_m"],
                "t2_realization_id": TRACK2_REGIME_P_REALIZATION_BY_SITE[s["site_id"]],
            }
            for s in manifest["sites"]
        ],
    }
    return plan


# ---------------------------------------------------------------------------
# Mode 2: smoke-a1 (Mandatory A1 Rectangular 273x322 z0 > 0 Smoke Parity Gate)
# ---------------------------------------------------------------------------
def run_smoke_a1(write_receipt: bool = True) -> dict[str, Any]:
    """Execute bounded A1 0-step + 5-step S1 (273x322, z0=425.4189 m, IC_BC) smoke gate (< 15 s)."""
    t_start = time.perf_counter()
    verify_all_pinned_anchors()
    abis = verify_solver_abis()
    if not abis["pass"]:
        raise GuardError("ABI verification failed before A1 smoke test")
    dylibs = ensure_cp117c_dylibs(force_rebuild=False)
    manifest = load_frozen_manifest()
    s1_dem = load_frozen_site_dem("S1", manifest=manifest)
    s1_entry = s1_dem["site_entry"]
    ic_bc = s1_dem["IC_BC"]
    m_basin = s1_dem["M_BASIN"]

    results_by_step: dict[str, dict[str, Any]] = {}
    eta_cache: dict[tuple[int, str], np.ndarray] = {}

    for n_steps, dur_yr in ((0, 0.0), (5, 2500.0)):
        step_key = f"step_{n_steps}"
        results_by_step[step_key] = {}
        cfg = build_track1_cfg(s1_entry, "REGIME-P", n_steps_override=n_steps, duration_yr_override=dur_yr)
        fv_cfg = build_fv_cfg(fv_mesh_seed=TRACK1_DEFAULT_MESH_SEED)

        for solver in TRACK1_SOLVERS:
            res = _dispatch_solver(
                solver, cfg, fv_cfg if solver == "PERM_4A1" else None, ic_bc, dylibs,
                compute_init_proj_rms=(solver == "PERM_4A1" and n_steps == 0),
            )
            if not res.get("ok"):
                raise GuardError(f"A1 smoke run failed for {solver} n_steps={n_steps}: {res.get('error')}")
            eta = np.asarray(res["eta"], dtype=np.float64)
            eta_cache[(n_steps, solver)] = eta
            diag = res["diag"]
            fdiag = res.get("fv_diag")
            rec: dict[str, Any] = {
                "rc": int(res["rc"]),
                "diag_ok": int(diag["ok"]),
                "finite_ok": bool(res["finite_ok"]),
                "wall_s": float(res["wall_s"]),
                "call_wall_s": float(res["call_wall_s"]),
                "ring_err_m": float(res["ring_err_m"]),
                "eta_RH_err_m": float(res["eta_RH_err_m"]),
                "cum_rel_mass_residual": float(diag["cumulative_rel_mass_residual"]),
                "max_step_rel_mass_residual": float(diag["max_step_rel_mass_residual"]),
                "max_abs_delta_vs_IC_BC_m": float(np.max(np.abs(eta - ic_bc))),
                "basin_rms_delta_vs_IC_BC_m": float(np.sqrt(np.mean((eta[m_basin] - ic_bc[m_basin]) ** 2))),
                "max_H_final_m": float(diag["max_H_final"]),
                "total_diff_substeps": int(diag["total_diff_substeps"]),
            }
            if solver == "PERM_4A1" and fdiag is not None:
                rec["fv_ring_err_m"] = float(res["fv_ring_err_m"])
                rec["fv_init_proj_rms_roi_m"] = finite_or_none(res.get("fv_init_proj_rms_m"))
                pgrid = res.get("fv_init_proj_grid")
                rec["fv_init_proj_rms_basin_m"] = (
                    float(np.sqrt(np.mean((np.asarray(pgrid, dtype=np.float64)[m_basin] - ic_bc[m_basin]) ** 2)))
                    if pgrid is not None else None
                )
                rec["euler_chi"] = int(fdiag["euler_chi"])
                rec["n_nodes"] = int(fdiag["n_nodes"])
                rec["n_tris"] = int(fdiag["n_tris"])
                rec["n_neg_L_edges"] = int(fdiag["n_neg_L_edges"])
                rec["n_obtuse_outside"] = int(fdiag["n_obtuse_outside"])
                rec["n_missed_pixels"] = int(fdiag["n_missed_pixels"])
                rec["area_rel_err"] = float(fdiag["area_rel_err"])
                rec["min_d_ij_over_h"] = float(fdiag["min_d_ij_m"]) / DX_M
                rec["wall_mesh_s"] = float(fdiag["wall_mesh_s"])
            results_by_step[step_key][solver] = rec

    p4a0_vs_e0_rms = float(np.sqrt(np.mean((eta_cache[(5, "PERM_4A0")][m_basin] - eta_cache[(5, "E0_LOCKED")][m_basin]) ** 2)))
    p4a1_vs_e0_rms = float(np.sqrt(np.mean((eta_cache[(5, "PERM_4A1")][m_basin] - eta_cache[(5, "E0_LOCKED")][m_basin]) ** 2)))

    fv0 = results_by_step["step_0"]["PERM_4A1"]
    fv5 = results_by_step["step_5"]["PERM_4A1"]
    e0_0 = results_by_step["step_0"]["E0_LOCKED"]
    v2_0 = results_by_step["step_0"]["PERM_4A0"]

    checks = {
        "fv0_euler_chi_eq_1": fv0["euler_chi"] == 1,
        "fv5_euler_chi_eq_1": fv5["euler_chi"] == 1,
        "fv_zero_neg_L_edges": fv0["n_neg_L_edges"] == 0 and fv5["n_neg_L_edges"] == 0,
        "fv_zero_obtuse_outside": fv0["n_obtuse_outside"] == 0 and fv5["n_obtuse_outside"] == 0,
        "fv_zero_missed_pixels": fv0["n_missed_pixels"] == 0 and fv5["n_missed_pixels"] == 0,
        "fv_area_rel_err_le_1e12": fv0["area_rel_err"] <= 1.0e-12 and fv5["area_rel_err"] <= 1.0e-12,
        "fv_min_d_ij_over_h_ge_0p50": fv0["min_d_ij_over_h"] >= 0.50 and fv5["min_d_ij_over_h"] >= 0.50,
        "fv_ring_err_le_1e12": fv0["fv_ring_err_m"] <= 1.0e-12 and fv5["fv_ring_err_m"] <= 1.0e-12,
        "fv_init_proj_rms_basin_le_0p10": (
            fv0["fv_init_proj_rms_basin_m"] is not None and fv0["fv_init_proj_rms_basin_m"] <= 0.10
        ),
        "fv_init_proj_rms_roi_le_0p50": (
            fv0["fv_init_proj_rms_roi_m"] is not None and fv0["fv_init_proj_rms_roi_m"] <= 0.50
        ),
        "cartesian_0step_exact_zero_delta": e0_0["max_abs_delta_vs_IC_BC_m"] == 0.0 and v2_0["max_abs_delta_vs_IC_BC_m"] == 0.0,
        "all_ring_err_le_1e12": all(
            results_by_step[sk][sv]["ring_err_m"] <= 1.0e-12
            for sk in ("step_0", "step_5") for sv in TRACK1_SOLVERS
        ),
        "all_cum_mass_le_1e11": all(
            results_by_step[sk][sv]["cum_rel_mass_residual"] <= 1.0e-11
            for sk in ("step_0", "step_5") for sv in TRACK1_SOLVERS
        ),
        "all_step_mass_le_1e10": all(
            results_by_step[sk][sv]["max_step_rel_mass_residual"] <= 1.0e-10
            for sk in ("step_0", "step_5") for sv in TRACK1_SOLVERS
        ),
        "all_eta_RH_le_1e10": all(
            results_by_step[sk][sv]["eta_RH_err_m"] <= 1.0e-10
            for sk in ("step_0", "step_5") for sv in TRACK1_SOLVERS
        ),
        "step5_nontrivial_evolution": all(
            results_by_step["step_5"][sv]["basin_rms_delta_vs_IC_BC_m"] > 0.1
            for sv in TRACK1_SOLVERS
        ),
        "step5_cross_solver_sanity": (p4a0_vs_e0_rms < 1.0 and p4a1_vs_e0_rms < 5.0),
    }

    receipt = {
        "gate": "A1_RECTANGULAR_273x322_Z0_SMOKE_PARITY",
        "checkpoint": CHECKPOINT_ID,
        "site_id": "S1",
        "grid_shape_ny_nx": [int(ic_bc.shape[0]), int(ic_bc.shape[1])],
        "cfg_z0_m": float(s1_entry["z_outlet_m"]),
        "total_wall_s": time.perf_counter() - t_start,
        "pass": all(checks.values()),
        "checks": checks,
        "cross_solver_step5_basin_rms_m": {
            "PERM_4A0_vs_E0_LOCKED": p4a0_vs_e0_rms,
            "PERM_4A1_vs_E0_LOCKED": p4a1_vs_e0_rms,
        },
        "runs": results_by_step,
    }
    if not receipt["pass"]:
        failed = [k for k, v in checks.items() if not v]
        raise GuardError(f"A1 smoke parity gate FAILED: {failed}")
    if write_receipt:
        _atomic_write_text(BUILD_DIR / "cp117c_smoke_a1_receipt.json", dumps_strict(receipt))
    return receipt


# ---------------------------------------------------------------------------
# Concurrent Worker Helpers (P=4 Process Pool, OMP_NUM_THREADS=1 per Worker)
# ---------------------------------------------------------------------------
def _worker_track1_job(job: dict[str, Any]) -> dict[str, Any]:
    run_key = str(job["run_key"])
    npz_path = Path(job["npz_path"])
    meta_path = Path(job["meta_path"])
    cfg_hash = str(job["cfg_hash"])

    if npz_path.is_file() and meta_path.is_file():
        meta = strict_json_load(meta_path)
        if meta.get("cfg_hash") == cfg_hash and sha256_file(npz_path) == meta.get("npz_sha256"):
            return meta

    sdem = load_frozen_site_dem(str(job["site_id"]))
    res = _dispatch_solver(
        str(job["solver"]),
        job["cfg"],
        job["fv_cfg"],
        sdem["IC_BC"],
        job["dylibs"],
    )
    if not res.get("ok"):
        raise GuardError(f"Track 1 job {run_key} failed: {res.get('error')}")
    # HB-1 closure: float64(eta) only on Track 1 (max/mean H stored in meta JSON)
    npz_info = _save_track1_terminal_npz(npz_path, res["eta"])
    meta = {
        "run_key": run_key,
        "site_id": str(job["site_id"]),
        "param_regime": str(job["param_regime"]),
        "solver": str(job["solver"]),
        "mesh_seed": job["mesh_seed"],
        "cfg_hash": cfg_hash,
        "npz_schema": "float64_eta_only",
        "npz_filename": npz_path.name,
        "npz_bytes": npz_info["bytes"],
        "npz_sha256": npz_info["sha256"],
        "ok": True,
        "rc": int(res["rc"]),
        "finite_ok": bool(res["finite_ok"]),
        "ring_err_m": finite_or_none(res.get("ring_err_m")),
        "fv_ring_err_m": finite_or_none(res.get("fv_ring_err_m")),
        "eta_RH_err_m": finite_or_none(res.get("eta_RH_err_m")),
        "wall_s": finite_or_none(res.get("wall_s")),
        "diag": res["diag"],
        "fv_diag": res.get("fv_diag"),
    }
    _atomic_write_text(meta_path, dumps_strict(meta))
    return meta


def _worker_track2_job(job: dict[str, Any]) -> dict[str, Any]:
    run_key = str(job["run_key"])
    npz_path = Path(job["npz_path"])
    meta_path = Path(job["meta_path"])
    cfg_hash = str(job["cfg_hash"])

    if npz_path.is_file() and meta_path.is_file():
        meta = strict_json_load(meta_path)
        if meta.get("cfg_hash") == cfg_hash and sha256_file(npz_path) == meta.get("npz_sha256"):
            return meta

    ic_pink, ic_info = generate_pink_noise_ic(str(job["seed_id"]), nx=240, ny=240, dx=DX_M)
    res = _dispatch_solver(
        str(job["solver"]),
        job["cfg"],
        job["fv_cfg"],
        ic_pink,
        job["dylibs"],
    )
    if not res.get("ok"):
        raise GuardError(f"Track 2 job {run_key} failed: {res.get('error')}")
    npz_info = _save_track2_terminal_npz(npz_path, res["eta"], res["H"])
    meta = {
        "run_key": run_key,
        "realization_id": str(job["realization_id"]),
        "param_regime": str(job["param_regime"]),
        "solver": str(job["solver"]),
        "seed_id": str(job["seed_id"]),
        "fv_mesh_seed": job["fv_cfg"]["fv_mesh_seed"] if job["fv_cfg"] else None,
        "s_crit": float(job["cfg"]["S_crit"]),
        "ic_sha256": ic_info["sha256"],
        "cfg_hash": cfg_hash,
        "npz_schema": "float64_eta_H",
        "npz_filename": npz_path.name,
        "npz_bytes": npz_info["bytes"],
        "npz_sha256": npz_info["sha256"],
        "ok": True,
        "rc": int(res["rc"]),
        "finite_ok": bool(res["finite_ok"]),
        "ring_err_m": finite_or_none(res.get("ring_err_m")),
        "eta_RH_err_m": finite_or_none(res.get("eta_RH_err_m")),
        "wall_s": finite_or_none(res.get("wall_s")),
        "diag": res["diag"],
        "fv_diag": res.get("fv_diag"),
    }
    assert_track2_firewall(meta, context=f"track2_meta:{run_key}")
    _atomic_write_text(meta_path, dumps_strict(meta))
    return meta


def _execute_pool(worker_fn: Any, jobs: Sequence[dict[str, Any]], workers: int) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    ctx = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=max(1, int(workers)), mp_context=ctx) as ex:
        futs = {ex.submit(worker_fn, job): job["run_key"] for job in jobs}
        for fut in as_completed(futs):
            rk = futs[fut]
            res = fut.result()
            results.append(res)
            print(f"  [DONE] {rk} (wall={res.get('wall_s', 0.0):.1f}s, npz={res.get('npz_bytes', 0)/1048576:.2f} MiB)", flush=True)
    return results


# ---------------------------------------------------------------------------
# Mode 3: wave1-track1 (60 Track 1 Runs + Evaluation + 23 Track 1 PNGs)
# ---------------------------------------------------------------------------
def run_wave1_track1(workers: int = 4) -> dict[str, Any]:
    t0 = time.perf_counter()
    verify_all_pinned_anchors()
    if not verify_solver_abis()["pass"]:
        raise GuardError("ABI check failed")
    dylibs = ensure_cp117c_dylibs(force_rebuild=False)
    manifest = load_frozen_manifest()
    sites_by_id = {s["site_id"]: s for s in manifest["sites"]}

    npz_dir = RESULTS_DIR / "track1_npz"
    meta_dir = RESULTS_DIR / "track1_meta"
    media_dir = RESULTS_DIR / "media"
    npz_dir.mkdir(parents=True, exist_ok=True)
    meta_dir.mkdir(parents=True, exist_ok=True)
    media_dir.mkdir(parents=True, exist_ok=True)

    jobs: list[dict[str, Any]] = []
    for regime in ("REGIME-G", "REGIME-P"):
        reg_tag = regime.replace("-", "_")
        for sid in ALL_9_SITES:
            cfg = build_track1_cfg(sites_by_id[sid], regime)
            for solver in TRACK1_SOLVERS:
                mseed = TRACK1_DEFAULT_MESH_SEED if solver == "PERM_4A1" else None
                fv_cfg = build_fv_cfg(fv_mesh_seed=mseed) if mseed is not None else None
                rk = f"t1_{reg_tag}_{sid}_{solver}" + (f"_m{mseed}" if mseed else "")
                jobs.append({
                    "run_key": rk,
                    "site_id": sid,
                    "param_regime": regime,
                    "solver": solver,
                    "mesh_seed": mseed,
                    "cfg": cfg,
                    "fv_cfg": fv_cfg,
                    "cfg_hash": _cfg_digest(cfg, fv_cfg),
                    "npz_path": str(npz_dir / f"{rk}.npz"),
                    "meta_path": str(meta_dir / f"{rk}.json"),
                    "dylibs": dylibs,
                })

    for sid in DEV_3_SITES:
        cfg = build_track1_cfg(sites_by_id[sid], "REGIME-P")
        for mseed in TRACK1_DEV3_EXTRA_MESH_SEEDS:
            fv_cfg = build_fv_cfg(fv_mesh_seed=mseed)
            rk = f"t1_REGIME_P_{sid}_PERM_4A1_m{mseed}"
            jobs.append({
                "run_key": rk,
                "site_id": sid,
                "param_regime": "REGIME-P",
                "solver": "PERM_4A1",
                "mesh_seed": mseed,
                "cfg": cfg,
                "fv_cfg": fv_cfg,
                "cfg_hash": _cfg_digest(cfg, fv_cfg),
                "npz_path": str(npz_dir / f"{rk}.npz"),
                "meta_path": str(meta_dir / f"{rk}.json"),
                "dylibs": dylibs,
            })

    print(f"[Wave 1 Track 1] Executing {len(jobs)} runs at P={workers} (OMP_NUM_THREADS=1)...", flush=True)
    metas = _execute_pool(_worker_track1_job, jobs, workers=workers)
    meta_by_key = {m["run_key"]: m for m in metas}

    site_dems = {sid: load_frozen_site_dem(sid, manifest=manifest) for sid in ALL_9_SITES}
    b0_by_site = {sid: evaluate_track1_b0_baseline(site_dems[sid], dx=DX_M) for sid in ALL_9_SITES}

    all_rows: list[dict[str, Any]] = []
    primary_rows: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    primary_etas: dict[tuple[str, str], dict[str, np.ndarray]] = {}
    dev3_mesh_rows: dict[str, list[dict[str, Any]]] = {sid: [] for sid in DEV_3_SITES}

    for job in jobs:
        rk = job["run_key"]
        m = meta_by_key[rk]
        sid = job["site_id"]
        npz_fp = npz_dir / str(m["npz_filename"])
        if sha256_file(npz_fp) != str(m["npz_sha256"]):
            raise GuardError(f"Track 1 .npz SHA-256 mismatch for {rk}")
        with np.load(npz_fp, allow_pickle=False) as d:
            eta = np.array(d["eta"], dtype=np.float64, copy=True)
        row = evaluate_track1_run(
            eta, site_dems[sid], b0_by_site[sid],
            solver=job["solver"], param_regime=job["param_regime"],
            mesh_seed=job["mesh_seed"], solver_res=m,
            s_crit=float(job["cfg"]["S_crit"]), dx=DX_M,
        )
        row["run_key"] = rk
        all_rows.append(row)
        is_primary = (job["solver"] != "PERM_4A1") or (job["mesh_seed"] == TRACK1_DEFAULT_MESH_SEED)
        if is_primary:
            k2 = (job["param_regime"], job["solver"])
            primary_rows.setdefault(k2, {})[sid] = row
            primary_etas.setdefault(k2, {})[sid] = eta
        if job["param_regime"] == "REGIME-P" and job["solver"] == "PERM_4A1" and sid in DEV_3_SITES:
            dev3_mesh_rows[sid].append(row)

    agg_table: dict[str, Any] = {}
    verdicts: dict[str, Any] = {}
    paired: dict[str, Any] = {}
    for regime in ("REGIME-G", "REGIME-P"):
        for solver in TRACK1_SOLVERS:
            rows_list = [primary_rows[(regime, solver)][s] for s in ALL_9_SITES]
            key_str = f"{regime}__{solver}"
            agg_table[key_str] = compute_aggregate_stats(rows_list, TRACK1_AGG_SPECS)
            verdicts[key_str] = evaluate_track1_mece_verdict(rows_list)
        base_rows = [primary_rows[(regime, "E0_LOCKED")][s] for s in ALL_9_SITES]
        for cand_s in ("PERM_4A0", "PERM_4A1"):
            cand_rows = [primary_rows[(regime, cand_s)][s] for s in ALL_9_SITES]
            paired[f"{regime}__{cand_s}_vs_E0_LOCKED"] = compute_paired_comparison(cand_rows, base_rows, TRACK1_AGG_SPECS)

    dev3_mesh_uncertainty: dict[str, Any] = {}
    for sid in DEV_3_SITES:
        rs = dev3_mesh_rows[sid]
        dev3_mesh_uncertainty[sid] = {}
        for mk in ("RMSE_m", "F1_50m", "Chamfer_m", "W1_slope", "E_grid_iso_basin"):
            vals = [finite_or_none(r.get(mk)) for r in rs]
            good = [v for v in vals if v is not None]
            if good:
                arr = np.asarray(good, dtype=np.float64)
                dev3_mesh_uncertainty[sid][mk] = {
                    "mean": float(np.mean(arr)),
                    "std": float(np.std(arr, ddof=1)) if arr.size >= 2 else 0.0,
                    "n": len(good),
                }

    csv_cols = [
        "run_key", "site_id", "candidate_id", "name", "split", "split_group",
        "param_regime", "solver", "mesh_seed", "R_obs_m", "RMSE_B0_m", "rel_RMSE_B0_pct",
        "R2_B0", "sigma_IC_over_Lv", "F1_50m_B0", "Chamfer_m_B0",
        "RMSE_m", "rel_RMSE_pct", "Delta_RMSE_vs_B0_m", "Delta_RMSE_pct", "SS_B0",
        "MAE_m", "bias_m", "unbiased_RMSE_m", "ridge_top20_bias_m", "slope_RMSE",
        "W1_slope", "W1_z_norm", "F1_50m", "P50", "R50", "Chamfer_m",
        "F1_50m_main", "rank_matched_f1_50m", "Dd_sim", "Dd_obs", "Dd_ratio",
        "E_grid_iso_basin", "flute_4_8", "psd_beta_2d",
        "diag_ok", "finite_ok", "cum_rel_mass_residual", "max_step_rel_mass_residual",
        "ring_err_m", "fv_ring_err_m", "eta_RH_err_m", "n_4nb_gt_Sc", "frac_4nb_gt_Sc_pct",
        "mean_H_final_m", "max_H_final_m", "total_diff_substeps", "wall_s", "hard_guard_pass", "status_badge",
    ]
    _atomic_write_csv(RESULTS_DIR / "cp117c_track1_metrics.csv", csv_cols, all_rows)

    # Render ALL 23 Track 1 PNGs using shared batch font cache (NB-5) & exact HB-3 per-site coverage
    media_receipts: dict[str, Any] = {}
    with matplotlib_media_batch():
        # 4 x 3x3 paired grids (REGIME-G & REGIME-P x E0_LOCKED & PERM_4A1)
        for regime in ("REGIME-G", "REGIME-P"):
            reg_tag = regime.replace("-", "_")
            for solver in ("E0_LOCKED", "PERM_4A1"):
                fname = f"bench9_t1_3x3_{solver}_{reg_tag}.png"
                key_str = f"{regime}__{solver}"
                media_receipts[fname] = render_track1_3x3_grid(
                    media_dir / fname,
                    site_dems,
                    primary_etas[(regime, solver)],
                    primary_rows[(regime, solver)],
                    agg_table[key_str],
                    solver_label=solver,
                    param_regime=regime,
                    verdict_str=verdicts[key_str]["verdict"],
                )

        # HB-3 closure: 18 zoomable Track 1 REGIME-P per-site plates (9 E0_LOCKED + 9 PERM_4A1)
        for solver in ("E0_LOCKED", "PERM_4A1"):
            subdir = SITE_PLATE_SUBDIRS[("t1", solver)]
            for sid in ALL_9_SITES:
                rel_key = f"{subdir}/bench9_t1_site_{sid}_{solver}_REGIME_P.png"
                comp_map = {
                    s_other: primary_rows[("REGIME-P", s_other)][sid]
                    for s_other in TRACK1_SOLVERS if s_other != solver
                }
                media_receipts[rel_key] = render_track1_site_3panel(
                    media_dir / rel_key,
                    site_dems[sid],
                    primary_etas[("REGIME-P", solver)][sid],
                    primary_rows[("REGIME-P", solver)][sid],
                    comp_map,
                    param_regime="REGIME-P",
                    solver_label=solver,
                    solver_sha12=dylibs[solver]["src_sha256"][:12],
                )

        stage_order = ["B0 (IC_BC)", "T1-G E0", "T1-G P4A0", "T1-G P4A1", "T1-P E0", "T1-P P4A0", "T1-P P4A1"]
        b0_trend_rows = {
            sid: {
                "RMSE_m": b0_by_site[sid]["RMSE_B0_m"],
                "F1_50m": b0_by_site[sid]["F1_50m_B0"],
                "E_grid_iso_basin": None,
            }
            for sid in ALL_9_SITES
        }
        stage_map = {
            "B0 (IC_BC)": b0_trend_rows,
            "T1-G E0": primary_rows[("REGIME-G", "E0_LOCKED")],
            "T1-G P4A0": primary_rows[("REGIME-G", "PERM_4A0")],
            "T1-G P4A1": primary_rows[("REGIME-G", "PERM_4A1")],
            "T1-P E0": primary_rows[("REGIME-P", "E0_LOCKED")],
            "T1-P P4A0": primary_rows[("REGIME-P", "PERM_4A0")],
            "T1-P P4A1": primary_rows[("REGIME-P", "PERM_4A1")],
        }
        trend_fname = "cp117c_track1_9site_error_trend.png"
        media_receipts[trend_fname] = render_track1_error_trend(
            media_dir / trend_fname,
            stage_order,
            stage_map,
            completeness_banner="COMPLETE (9/9 SITES)",
        )

    summary = {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "track": "TRACK1_B9_DEM_RECON",
        "n_runs_completed": len(all_rows),
        "wall_s": time.perf_counter() - t0,
        "b0_baselines": b0_by_site,
        "verdicts": verdicts,
        "aggregates": agg_table,
        "paired_comparisons": paired,
        "dev3_mesh_seed_uncertainty": dev3_mesh_uncertainty,
        "media": media_receipts,
    }
    _atomic_write_text(RESULTS_DIR / "cp117c_track1_summary.json", dumps_strict(summary))
    return summary


# ---------------------------------------------------------------------------
# Track 2 Job Builders & Shared Synthesizer (Wave 2 + Wave 3a/3b)
# ---------------------------------------------------------------------------
def _make_track2_realization_jobs(
    realization_id: str,
    param_regime: str,
    site_entry: Mapping[str, Any] | None,
    dylibs: Mapping[str, Mapping[str, Any]],
    *,
    seeds: Sequence[str] = TRACK2_SEEDS,
) -> list[dict[str, Any]]:
    npz_dir = RESULTS_DIR / "track2_npz"
    meta_dir = RESULTS_DIR / "track2_meta"
    cfg = build_track2_cfg(site_entry, param_regime)
    jobs: list[dict[str, Any]] = []
    for seed_id in seeds:
        mseed = int(TRACK2_SEED_DEFS[seed_id]["fv_mesh_seed"])
        for solver in TRACK2_SOLVERS:
            fv_cfg = build_fv_cfg(fv_mesh_seed=mseed) if solver == "PERM_4A1" else None
            rk = f"t2_{realization_id}_{solver}_{seed_id}"
            jobs.append({
                "run_key": rk,
                "realization_id": realization_id,
                "param_regime": param_regime,
                "solver": solver,
                "seed_id": seed_id,
                "cfg": cfg,
                "fv_cfg": fv_cfg,
                "cfg_hash": _cfg_digest(cfg, fv_cfg),
                "npz_path": str(npz_dir / f"{rk}.npz"),
                "meta_path": str(meta_dir / f"{rk}.json"),
                "dylibs": dylibs,
            })
    return jobs


def _synthesize_track2_outputs(
    manifest: Mapping[str, Any],
    dylibs: Mapping[str, Mapping[str, Any]],
    *,
    render_media_if_complete: bool = True,
) -> dict[str, Any]:
    npz_dir = RESULTS_DIR / "track2_npz"
    meta_dir = RESULTS_DIR / "track2_meta"
    media_dir = RESULTS_DIR / "media"
    media_dir.mkdir(parents=True, exist_ok=True)

    intrinsic_cache: dict[tuple[str, str, str], tuple[dict[str, Any], np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}
    for mf in sorted(meta_dir.glob("t2_*.json")):
        meta = strict_json_load(mf)
        npz_fp = npz_dir / str(meta["npz_filename"])
        if not npz_fp.is_file():
            continue
        # NB-3 closure: cryptographically verify cached .npz SHA-256 before loading
        if sha256_file(npz_fp) != str(meta["npz_sha256"]):
            raise GuardError(f"Track 2 .npz SHA-256 mismatch for {meta['run_key']}")
        with np.load(npz_fp, allow_pickle=False) as d:
            eta = np.array(d["eta"], dtype=np.float64, copy=True)
        intr, zn_em, slp_em, sub1_mask = compute_track2_intrinsic_metrics(
            eta, s_crit=float(meta["s_crit"]), solver=str(meta["solver"]), solver_res=meta, dx=DX_M
        )
        intrinsic_cache[(str(meta["realization_id"]), str(meta["solver"]), str(meta["seed_id"]))] = (
            intr, zn_em, slp_em, sub1_mask, eta
        )

    t_rate_inv: dict[str, Any] = {}
    for solver in TRACK2_SOLVERS:
        k_half = ("REGIME_G_SHARED", solver, "s_1")
        k_one = ("T_RATE_INV", solver, "s_1")
        if k_half in intrinsic_cache and k_one in intrinsic_cache:
            eta_h = intrinsic_cache[k_half][4]
            eta_1 = intrinsic_cache[k_one][4]
            intr_h = intrinsic_cache[k_half][0]
            intr_1 = intrinsic_cache[k_one][0]
            t_rate_inv[solver] = {
                "max_abs_eta_diff_m": float(np.max(np.abs(eta_h - eta_1))),
                "R_sub1_lambda_0p50_m": intr_h["R_sub1_m"],
                "R_sub1_lambda_1p00_m": intr_1["R_sub1_m"],
                "E_grid_iso_full_lambda_0p50": intr_h["E_grid_iso_full"],
                "E_grid_iso_full_lambda_1p00": intr_1["E_grid_iso_full"],
                "slope_q50_lambda_0p50": intr_h["slope_q50"],
                "slope_q50_lambda_1p00": intr_1["slope_q50"],
            }

    site_dems = {sid: load_frozen_site_dem(sid, manifest=manifest) for sid in ALL_9_SITES}
    obs_dists = {sid: extract_observed_site_distributions(site_dems[sid], dx=DX_M) for sid in ALL_9_SITES}

    per_seed_rows: list[dict[str, Any]] = []
    cohorts: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    s1_etas_for_media: dict[tuple[str, str], dict[str, np.ndarray]] = {}
    s1_sub1_for_media: dict[tuple[str, str], dict[str, np.ndarray]] = {}
    seed_slopes_for_media: dict[tuple[str, str], dict[str, list[np.ndarray]]] = {}

    for regime in ("REGIME-G", "REGIME-P"):
        for solver in TRACK2_SOLVERS:
            k2 = (regime, solver)
            cohorts[k2] = {}
            s1_etas_for_media[k2] = {}
            s1_sub1_for_media[k2] = {}
            seed_slopes_for_media[k2] = {}
            for sid in ALL_9_SITES:
                rid = "REGIME_G_SHARED" if regime == "REGIME-G" else TRACK2_REGIME_P_REALIZATION_BY_SITE[sid]
                if not all((rid, solver, sd) in intrinsic_cache for sd in TRACK2_SEEDS):
                    continue
                srows: list[dict[str, Any]] = []
                slp_list: list[np.ndarray] = []
                for sd in TRACK2_SEEDS:
                    intr, zn_em, slp_em, sub1_m, eta = intrinsic_cache[(rid, solver, sd)]
                    sr = score_track2_against_site(
                        intr, zn_em, slp_em, site_dems[sid], obs_dists[sid],
                        solver=solver, param_regime=regime, seed_id=sd,
                        shared_realization_id=rid,
                    )
                    srows.append(sr)
                    per_seed_rows.append(sr)
                    slp_list.append(slp_em)
                    if sd == "s_1":
                        s1_etas_for_media[k2][sid] = eta
                        s1_sub1_for_media[k2][sid] = sub1_m
                cohorts[k2][sid] = aggregate_track2_site_cohort(srows)
                seed_slopes_for_media[k2][sid] = slp_list

    agg_table: dict[str, Any] = {}
    verdicts: dict[str, Any] = {}
    paired: dict[str, Any] = {}
    for regime in ("REGIME-G", "REGIME-P"):
        for solver in TRACK2_SOLVERS:
            key_str = f"{regime}__{solver}"
            rows_list = [cohorts[(regime, solver)][s] for s in ALL_9_SITES if s in cohorts[(regime, solver)]]
            agg_table[key_str] = compute_aggregate_stats(rows_list, TRACK2_AGG_SPECS)
            verdicts[key_str] = evaluate_track2_mece_verdict(rows_list)
        base_r = [cohorts[(regime, "E0_LOCKED")][s] for s in ALL_9_SITES if s in cohorts[(regime, "E0_LOCKED")]]
        cand_r = [cohorts[(regime, "PERM_4A1")][s] for s in ALL_9_SITES if s in cohorts[(regime, "PERM_4A1")]]
        paired[f"{regime}__PERM_4A1_vs_E0_LOCKED"] = compute_paired_comparison(cand_r, base_r, TRACK2_AGG_SPECS)

    all_complete = all(
        agg_table[f"{reg}__{sv}"]["is_complete_9_of_9"]
        for reg in ("REGIME-G", "REGIME-P") for sv in TRACK2_SOLVERS
    )
    n_reg_p_done = len(cohorts[("REGIME-P", "PERM_4A1")])
    comp_banner = (
        "COMPLETE (9/9 SITES)"
        if all_complete
        else f"STATUS: INCOMPLETE ({n_reg_p_done}/9 REGIME-P SITES — NO 9-SITE CLAIM PERMITTED)"
    )

    media_receipts: dict[str, Any] = {}
    if all_complete:
        seed_cols = [
            "site_id", "candidate_id", "name", "split", "split_group", "param_regime", "solver",
            "seed_id", "shared_realization_id", "M_SUB_MATCH_tag", "M_SUB_MATCH_w1_convention", "R_obs_sub_m",
            "E_grid_iso_full", "E_grid_iso_crop160", "cardinal_0_90_ratio", "diagonal_45_135_ratio",
            "beta_2D", "flute", "n_emergent_ge2", "A_sub1_km2", "R_sub1_m", "p95_minus_p05_m",
            "slope_q50", "slope_q90", "slope_IQR", "k_sn_045_m", "k_sn_050_m", "theta",
            "Dd_km_per_km2", "valley_2edt_med_m", "hypsometric_integral", "n_gt_1p25",
            "W1_slope_sub", "W1_z_norm_sub", "W1_slope_sub_eqmean", "W1_z_norm_sub_eqmean",
            "rel_R_err_sub", "abs_rel_R_err_sub",
            "slope_q50_err_sub", "slope_IQR_err_sub", "k_sn_ratio_sub", "k_sn_050_ratio_sub",
            "G5_n_passed_of_13_sub",
            "macro_context_label", "R_obs_basin_macro_context_m", "W1_slope_basin", "W1_z_norm_basin", "rel_R_err_basin",
            "diag_ok", "finite_ok", "cum_rel_mass_residual", "max_step_rel_mass_residual",
            "ring_err_m", "eta_RH_err_m", "n_4nb_gt_Sc", "max_H_final_m", "total_diff_substeps",
            "wall_s", "hard_guard_pass",
        ]
        assert_track2_csv_columns(seed_cols, context="cp117c_track2_per_seed_metrics.csv")
        _atomic_write_csv(RESULTS_DIR / "cp117c_track2_per_seed_metrics.csv", seed_cols, per_seed_rows)

        site_summary_rows = [
            cohorts[(reg, sv)][s]
            for reg in ("REGIME-G", "REGIME-P")
            for sv in TRACK2_SOLVERS
            for s in ALL_9_SITES
        ]
        # NB-4 + NB-2: include k_sn_050_m and W1_slope_sub_eqmean / W1_z_norm_sub_eqmean
        site_cols = [
            "site_id", "candidate_id", "name", "split", "split_group", "param_regime", "solver",
            "n_seeds", "shared_realization_id", "M_SUB_MATCH_w1_convention", "macro_context_label", "R_obs_sub_m",
            "E_grid_iso_full", "E_grid_iso_full_std", "E_grid_iso_crop160", "E_grid_iso_crop160_std",
            "beta_2D", "flute", "R_sub1_m", "R_sub1_m_std", "R_sub1_m_cv_pct",
            "p95_minus_p05_m", "slope_q50", "slope_IQR", "k_sn_045_m", "k_sn_050_m", "Dd_km_per_km2", "hypsometric_integral",
            "W1_slope_sub", "W1_slope_sub_std", "W1_z_norm_sub", "W1_z_norm_sub_std",
            "W1_slope_sub_eqmean", "W1_z_norm_sub_eqmean",
            "rel_R_err_sub", "slope_q50_err_sub", "slope_IQR_err_sub", "k_sn_ratio_sub", "k_sn_050_ratio_sub",
            "G5_n_passed_of_13_sub", "W1_slope_basin", "rel_R_err_basin",
            "max_cum_rel_mass_residual", "max_step_rel_mass_residual", "max_ring_err_m",
            "max_n_4nb_gt_Sc", "wall_s", "hard_guard_pass", "iso_pass", "morph_pass", "status_badge",
        ]
        assert_track2_csv_columns(site_cols, context="cp117c_track2_site_summary.csv")
        _atomic_write_csv(RESULTS_DIR / "cp117c_track2_site_summary.csv", site_cols, site_summary_rows)

        if render_media_if_complete:
            with matplotlib_media_batch():
                # 4 x 3x3 paired grids (REGIME-G & REGIME-P x E0_LOCKED & PERM_4A1)
                for regime in ("REGIME-G", "REGIME-P"):
                    reg_tag = regime.replace("-", "_")
                    for solver in TRACK2_SOLVERS:
                        fname = f"bench9_t2_3x3_{solver}_{reg_tag}.png"
                        key_str = f"{regime}__{solver}"
                        media_receipts[fname] = render_track2_3x3_grid(
                            media_dir / fname,
                            site_dems,
                            s1_etas_for_media[(regime, solver)],
                            cohorts[(regime, solver)],
                            agg_table[key_str],
                            solver_label=solver,
                            param_regime=regime,
                            verdict_str=verdicts[key_str]["verdict"],
                        )

                # HB-3 closure: 18 zoomable Track 2 REGIME-P per-site plates (9 E0_LOCKED + 9 PERM_4A1)
                for solver in TRACK2_SOLVERS:
                    subdir = SITE_PLATE_SUBDIRS[("t2", solver)]
                    other_solver = "E0_LOCKED" if solver == "PERM_4A1" else "PERM_4A1"
                    for sid in ALL_9_SITES:
                        rel_key = f"{subdir}/bench9_t2_site_{sid}_{solver}_REGIME_P.png"
                        media_receipts[rel_key] = render_track2_site_3panel(
                            media_dir / rel_key,
                            site_dems[sid],
                            s1_etas_for_media[("REGIME-P", solver)][sid],
                            s1_sub1_for_media[("REGIME-P", solver)][sid],
                            obs_dists[sid]["sub_slope"],
                            seed_slopes_for_media[("REGIME-P", "PERM_4A1")][sid],
                            seed_slopes_for_media[("REGIME-P", "E0_LOCKED")][sid],
                            cohorts[("REGIME-P", solver)][sid],
                            cohorts[("REGIME-P", other_solver)][sid],
                            param_regime="REGIME-P",
                            solver_label=solver,
                            solver_sha12=dylibs[solver]["src_sha256"][:12],
                        )

                stage_order = ["T2-G E0", "T2-G P4A1", "T2-P E0", "T2-P P4A1"]
                stage_map = {
                    "T2-G E0": cohorts[("REGIME-G", "E0_LOCKED")],
                    "T2-G P4A1": cohorts[("REGIME-G", "PERM_4A1")],
                    "T2-P E0": cohorts[("REGIME-P", "E0_LOCKED")],
                    "T2-P P4A1": cohorts[("REGIME-P", "PERM_4A1")],
                }
                trend_fname = "cp117c_track2_9site_error_trend.png"
                media_receipts[trend_fname] = render_track2_error_trend(
                    media_dir / trend_fname,
                    stage_order,
                    stage_map,
                    completeness_banner=comp_banner,
                )

    summary: dict[str, Any] = {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "track": "TRACK2_B9_NEARFLAT",
        "is_complete_9_of_9": all_complete,
        "completeness_banner": comp_banner,
        "w1_sub_match_convention": "POOLED_PER_SUB_ZNORM (companion equal-weight mean logged as W1_*_sub_eqmean)",
        "shared_realization_documentation": {
            "S1_REGIME_P": "Reuses exact REGIME_G_SHARED realization (identical L1_ACTIVE_CLASTIC U=0.30 mm/yr vector).",
            "S5_S6_REGIME_P": "S5-B and S6 share exact L4_PASSIVE_SHALE_CLAST U=0.0225 mm/yr realization (REGIME_P_S5_S6_SHARED) and are scored independently against each site's frozen M_SUB_MATCH and M_BASIN.",
        },
        "t_rate_inv_control": t_rate_inv,
        "verdicts": verdicts,
        "aggregates": agg_table,
        "paired_comparisons": paired,
        "media": media_receipts,
    }
    assert_track2_firewall(summary, context="cp117c_track2_summary.json")
    return summary


# ---------------------------------------------------------------------------
# Mode 4: wave2-track2-dev3 (20 Track 2 Runs)
# ---------------------------------------------------------------------------
def run_wave2_track2_dev3(workers: int = 4) -> dict[str, Any]:
    t0 = time.perf_counter()
    verify_all_pinned_anchors()
    if not verify_solver_abis()["pass"]:
        raise GuardError("ABI check failed")
    dylibs = ensure_cp117c_dylibs(force_rebuild=False)
    manifest = load_frozen_manifest()
    sites_by_id = {s["site_id"]: s for s in manifest["sites"]}

    jobs: list[dict[str, Any]] = []
    jobs.extend(_make_track2_realization_jobs("REGIME_G_SHARED", "REGIME-G", None, dylibs))
    jobs.extend(_make_track2_realization_jobs("T_RATE_INV", "T-RATE-INV", None, dylibs, seeds=("s_1",)))
    jobs.extend(_make_track2_realization_jobs("REGIME_P_S4", "REGIME-P", sites_by_id["S4"], dylibs))
    jobs.extend(_make_track2_realization_jobs("REGIME_P_S8", "REGIME-P", sites_by_id["S8"], dylibs))

    print(f"[Wave 2 Track 2 DEV-3] Executing {len(jobs)} runs at P={workers} (OMP_NUM_THREADS=1)...", flush=True)
    _execute_pool(_worker_track2_job, jobs, workers=workers)
    summary = _synthesize_track2_outputs(manifest, dylibs, render_media_if_complete=False)
    summary["wave_wall_s"] = time.perf_counter() - t0
    _atomic_write_text(RESULTS_DIR / "cp117c_track2_wave2_dev3_summary.json", dumps_strict(summary))
    return summary


# ---------------------------------------------------------------------------
# Mode 5: wave3-track2-holdout (30 Runs, Optional --subwave 3a | 3b | all)
# ---------------------------------------------------------------------------
def run_wave3_track2_holdout(subwave: str = "all", workers: int = 4) -> dict[str, Any]:
    t0 = time.perf_counter()
    verify_all_pinned_anchors()
    if not verify_solver_abis()["pass"]:
        raise GuardError("ABI check failed")
    dylibs = ensure_cp117c_dylibs(force_rebuild=False)
    manifest = load_frozen_manifest()
    sites_by_id = {s["site_id"]: s for s in manifest["sites"]}

    jobs: list[dict[str, Any]] = []
    if subwave in ("all", "3a"):
        jobs.extend(_make_track2_realization_jobs("REGIME_P_S2", "REGIME-P", sites_by_id["S2"], dylibs))
        jobs.extend(_make_track2_realization_jobs("REGIME_P_S3", "REGIME-P", sites_by_id["S3"], dylibs))
        jobs.extend(_make_track2_realization_jobs("REGIME_P_S5_S6_SHARED", "REGIME-P", sites_by_id["S5"], dylibs))
    if subwave in ("all", "3b"):
        jobs.extend(_make_track2_realization_jobs("REGIME_P_S7", "REGIME-P", sites_by_id["S7"], dylibs))
        jobs.extend(_make_track2_realization_jobs("REGIME_P_S9", "REGIME-P", sites_by_id["S9"], dylibs))

    print(f"[Wave 3 Track 2 HOLDOUT subwave={subwave}] Executing {len(jobs)} runs at P={workers}...", flush=True)
    _execute_pool(_worker_track2_job, jobs, workers=workers)
    summary = _synthesize_track2_outputs(manifest, dylibs, render_media_if_complete=True)
    summary["wave_subwave"] = subwave
    summary["wave_wall_s"] = time.perf_counter() - t0
    out_name = "cp117c_track2_summary.json" if summary["is_complete_9_of_9"] else f"cp117c_track2_partial_{subwave}_summary.json"
    _atomic_write_text(RESULTS_DIR / out_name, dumps_strict(summary))
    return summary


# ---------------------------------------------------------------------------
# Mode 6: finalize (Anchors, 9/9, T-RATE-INV, 46 PNGs, <= 180 MiB, chmod 0444)
# ---------------------------------------------------------------------------
def run_finalize() -> dict[str, Any]:
    # NB-3 closure: re-verify all pinned immutable anchors + R1 immutability
    verify_all_pinned_anchors()

    t1_path = RESULTS_DIR / "cp117c_track1_summary.json"
    t2_path = RESULTS_DIR / "cp117c_track2_summary.json"
    if not t1_path.is_file() or not t2_path.is_file():
        raise GuardError("Cannot finalize: missing cp117c_track1_summary.json or cp117c_track2_summary.json")

    t1 = strict_json_load(t1_path)
    t2 = strict_json_load(t2_path)

    # 1. Verify 9/9 completeness on BOTH tracks & exact 60 Track 1 runs (NB-3)
    if int(t1.get("n_runs_completed", 0)) != 60:
        raise GuardError(f"Track 1 expected 60 completed runs, found {t1.get('n_runs_completed')}")
    for k, agg in t1["aggregates"].items():
        if not agg.get("is_complete_9_of_9"):
            raise GuardError(f"Track 1 incomplete for {k}")
    if not t2.get("is_complete_9_of_9"):
        raise GuardError("Track 2 is not 9/9 complete")

    # NB-3 closure: assert T-RATE-INV control present & exact for both E0_LOCKED & PERM_4A1
    tri = t2.get("t_rate_inv_control") or {}
    for sv in TRACK2_SOLVERS:
        if sv not in tri:
            raise GuardError(f"Missing T-RATE-INV control for {sv}")
        diff_m = finite_or_none(tri[sv].get("max_abs_eta_diff_m"))
        if diff_m is None or diff_m > 1.0e-10:
            raise GuardError(f"T-RATE-INV failed for {sv}: max_abs_eta_diff_m={diff_m}")

    # 2. Re-validate Track 2 metric firewall across ALL Track 2 JSON & CSV files
    assert_track2_firewall(t2, context="cp117c_track2_summary.json")
    for csv_name in ("cp117c_track2_per_seed_metrics.csv", "cp117c_track2_site_summary.csv"):
        cp = RESULTS_DIR / csv_name
        if not cp.is_file():
            raise GuardError(f"Missing Track 2 CSV: {csv_name}")
        with open(cp, "r", encoding="utf-8", newline="") as f:
            hdr = next(csv.reader(f))
        assert_track2_csv_columns(hdr, context=csv_name)

    # 3. Verify all 46 required media PNGs (HB-3 exact CP117A_R2 §5.4 coverage) & byte caps
    media_dir = RESULTS_DIR / "media"
    expected_pngs: list[tuple[str, int]] = []
    for tr in ("t1", "t2"):
        for reg in ("REGIME_G", "REGIME_P"):
            for sv in ("E0_LOCKED", "PERM_4A1"):
                expected_pngs.append((f"bench9_{tr}_3x3_{sv}_{reg}.png", GRID_3X3_PNG_CAP_BYTES))
        for sv in ("E0_LOCKED", "PERM_4A1"):
            subdir = SITE_PLATE_SUBDIRS[(tr, sv)]
            for sid in ALL_9_SITES:
                expected_pngs.append((f"{subdir}/bench9_{tr}_site_{sid}_{sv}_REGIME_P.png", SITE_PLATE_PNG_CAP_BYTES))
    expected_pngs.append(("cp117c_track1_9site_error_trend.png", TREND_PNG_CAP_BYTES))
    expected_pngs.append(("cp117c_track2_9site_error_trend.png", TREND_PNG_CAP_BYTES))

    for rel_png, cap in expected_pngs:
        fp = media_dir / rel_png
        if not fp.is_file():
            raise GuardError(f"Missing required media PNG: {rel_png}")
        if fp.stat().st_size > cap:
            raise GuardError(f"Media PNG exceeds cap ({fp.stat().st_size} > {cap}): {rel_png}")

    # 4. Compute exact disk usage <= 180 MiB
    master_path = RESULTS_DIR / "cp117c_master_summary.json"
    all_files = sorted(p for p in RESULTS_DIR.rglob("*") if p.is_file() and p != master_path)
    inventory = [
        {
            "rel_path": str(p.relative_to(RESULTS_DIR)),
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        }
        for p in all_files
    ]
    total_bytes = sum(e["bytes"] for e in inventory)
    master = {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "status": "FINALIZED_9_OF_9_BOTH_TRACKS",
        "n_media_pngs_verified": len(expected_pngs),
        "t_rate_inv_verified": True,
        "track1_verdicts": t1["verdicts"],
        "track2_verdicts": t2["verdicts"],
        "results_files_count": len(inventory) + 1,
        "results_bytes_excluding_master": total_bytes,
        "results_disk_cap_bytes": RESULTS_DISK_CAP_BYTES,
        "inventory": inventory,
    }
    _atomic_write_text(master_path, dumps_strict(master))
    grand_total = total_bytes + master_path.stat().st_size
    if grand_total > RESULTS_DISK_CAP_BYTES:
        raise GuardError(f"results/ disk usage {grand_total} B exceeds 180 MiB cap ({RESULTS_DISK_CAP_BYTES} B)")

    # 5. Freeze all files under results/ to 0o444
    for p in RESULTS_DIR.rglob("*"):
        if p.is_file():
            os.chmod(p, 0o444)

    return {
        "status": "FINALIZED_0O444",
        "n_files_frozen": len(inventory) + 1,
        "grand_total_bytes": grand_total,
        "grand_total_mib": round(grand_total / (1024 * 1024), 3),
        "master_sha256": sha256_file(master_path),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CP117-C R2 (BENCH-9SITE-V1) Staged 9-Site Benchmark Runner")
    parser.add_argument(
        "--mode",
        choices=("dry-run", "smoke-a1", "wave1-track1", "wave2-track2-dev3", "wave3-track2-holdout", "finalize"),
        default="dry-run",
    )
    parser.add_argument("--subwave", choices=("all", "3a", "3b"), default="all")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)

    if args.mode == "dry-run":
        out = run_dry_run()
    elif args.mode == "smoke-a1":
        out = run_smoke_a1(write_receipt=True)
    elif args.mode == "wave1-track1":
        out = run_wave1_track1(workers=args.workers)
    elif args.mode == "wave2-track2-dev3":
        out = run_wave2_track2_dev3(workers=args.workers)
    elif args.mode == "wave3-track2-holdout":
        out = run_wave3_track2_holdout(subwave=args.subwave, workers=args.workers)
    elif args.mode == "finalize":
        out = run_finalize()
    else:
        raise GuardError(f"Unknown mode: {args.mode!r}")

    print(dumps_strict(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
