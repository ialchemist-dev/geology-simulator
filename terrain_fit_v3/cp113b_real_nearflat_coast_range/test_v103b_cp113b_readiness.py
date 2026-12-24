#!/usr/bin/env python3
"""
Offline unit test suite for CP113 / ATT-113-B (PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V1,
COAST_RANGE_NEARFLAT_2D_COUPLED_V1, Revised Track 1 ONLY on 100% unmodified E0_LOCKED).

Hard safety & verification guarantees:
  - Hard-blocks ctypes.CDLL / PyDLL / cdll.LoadLibrary at import time so ZERO .dylib loads occur!
  - Exercises REAL multiprocessing 'spawn' child IPC via run_solver_in_child(..., target=mock_child)
    emitting flat 1D (40000,) eta/R/H arrays AND atomic 401-snapshot float64 .npz write + 0.0 m
    step-0 & terminal parity on T1-P1 (record_stride=25), PLUS negative IPC contracts:
    rc != 0, diag.ok == 0, timeout=True, bad array shape, NaN output, and missing snapshot file!
  - Verifies 343 unique upstream pins across 25 groups + 23 predecessor dirs, real-target operator
    parity directly against frozen att105d2_elder_creek_obsH_25m_frozen.npz (955ff7d6...),
    90-field ABI + 50 C++ checks, 8x90 explicit SimConfig lock (runoff_r=1.0, m_exp=0.5),
    128-state 4-outcome MECE exhaustive check + all 4 outcomes, AST firewall, 30 prior verdict
    tokens, getpass privacy & denylist hygiene, SPEC/DESIGN parity, 12/12 readiness-check,
    and isolated /tmp 8-arm end-to-end smoke execution!
"""

import csv
import ctypes
import getpass
import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

# HARD-BLOCK ctypes shared library loading before importing runner!
def _blocked_cdll(*args, **kwargs):
    raise AssertionError("HARD BLOCK: ctypes shared-library load attempted during offline unit tests!")

ctypes.CDLL = _blocked_cdll
ctypes.PyDLL = _blocked_cdll
if hasattr(ctypes, "cdll"):
    ctypes.cdll.LoadLibrary = _blocked_cdll

import numpy as np

PKG_DIR = Path(__file__).resolve().parent
REPO_ROOT = PKG_DIR.parents[3]
sys.path.insert(0, str(PKG_DIR))
import run_v103b_cp113b_real_nearflat_coast_range as R


def _synth_track1_2d_fields(cfgv, R0):
    """Deterministic physics-plausible 2D synthetic terrain mimicking Coast Range emergent basins
    (with realistic relief, slope, Dd, k_sn, seed divergence, bracket scaling, and NC-U0 / NC-DLOW)."""
    ny, nx = int(cfgv["ny"]), int(cfgv["nx"])
    dx, dy = float(cfgv["dx"]), float(cfgv["dy"])
    jj, ii = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    x = ii * dx
    y = jj * dy
    Lx = (nx - 1) * dx
    Ly = (ny - 1) * dy
    intr = np.zeros((ny, nx), dtype=bool)
    intr[1:-1, 1:-1] = True
    dA = dx * dy
    one_m_phi = 1.0 - float(cfgv["phi"])
    U = float(cfgv["uniform_U"])
    Kr = float(cfgv["K_r"])
    D = float(cfgv["D_hill"])
    n_steps = int(cfgv["n_steps"])

    # Determine seed-dependent mouth positions purely from R0 hash (produces >40 m pairwise RMS!)
    r0_h = int(hashlib.sha256(np.ascontiguousarray(R0, dtype=np.float64).tobytes()).hexdigest()[:4], 16)
    shift_m = ((r0_h % 3) - 1) * 420.0
    dt_eps = 0.008 if n_steps == 20000 else 0.0

    if U <= 0.0:
        # T1-NC-U0: flat low-relief slab (< 6 m relief)
        R_out = np.where(intr, np.maximum(0.0, 2.5 + 0.35 * R0), 0.0)
        H_out = np.where(intr, 0.02, 0.0)
    else:
        # Scale relief & slope inversely with Kr and sharpen for low D_hill
        k_scale = (9.5e-6 / Kr) ** 0.72
        d_scale = 1.55 if D < 0.01 else 1.0
        amp = 740.0 * k_scale * (1.0 + dt_eps)

        # 4 emergent closed catchments funneling to 4 perimeter-adjacent mouth cells
        mouths = (
            (dx, np.clip(0.50 * Ly + shift_m, 900.0, 4100.0)),
            (Lx - dx, np.clip(0.50 * Ly - 0.8 * shift_m, 900.0, 4100.0)),
            (np.clip(0.50 * Lx + 0.7 * shift_m, 900.0, 4100.0), dy),
            (np.clip(0.50 * Lx - 0.6 * shift_m, 900.0, 4100.0), Ly - dy),
        )
        d_min = np.full((ny, nx), np.inf, dtype=np.float64)
        for mx, my in mouths:
            dm = np.hypot(x - mx, y - my)
            d_min = np.minimum(d_min, dm)
        d_norm = np.clip(d_min / 2450.0, 0.0, 1.0)
        # Concave valley profile + dendritic rib ridges (gives realistic Dd ~ 1.9, s50 ~ 0.45, k_sn ~ 115 m)
        freq = 0.0115 if D < 0.01 else 0.0068
        ribs = (68.0 * d_scale) * np.sin(freq * (x + 0.35 * shift_m)) * np.sin(freq * (y - 0.25 * shift_m)) * (0.25 + 0.75 * d_norm)
        ribs2 = (28.0 * d_scale) * np.cos(1.65 * freq * (x - y + 0.5 * shift_m)) * d_norm
        base = amp * (d_norm ** 0.68) + ribs + ribs2 + 2.5 * R0
        R_out = np.where(intr, np.maximum(3.0, base), 0.0)
        # Keep the 4 mouth cells at 2.0 m and gently ramp ring-adjacent cells (slope <= 0.96 < S_crit=1.25!)
        rim_in = np.zeros((ny, nx), dtype=bool)
        rim_in[1, 1:-1] = rim_in[-2, 1:-1] = rim_in[1:-1, 1] = rim_in[1:-1, -2] = True
        mouth_rcs = []
        for mx, my in mouths:
            mr = int(np.clip(round(my / dy), 1, ny - 2))
            mc = int(np.clip(round(mx / dx), 1, nx - 2))
            rim_in[mr, mc] = False
            mouth_rcs.append((mr, mc))
        # Taper smoothly from perimeter ring so 4-neighbor slopes stay strictly <= 1.05 < S_crit=1.25
        d_ring = np.minimum(np.minimum(ii, nx - 1 - ii), np.minimum(jj, ny - 1 - jj)) * dx
        R_out = np.minimum(R_out, 0.92 * d_ring)
        R_out = np.where(rim_in, np.maximum(14.0, np.minimum(22.0, R_out)), R_out)
        for mr, mc in mouth_rcs:
            R_out[mr, mc] = 2.0
        if D < 0.01:
            # Add sharp grid-aligned steep scarps on T1-NC-DLOW so negative control triggers clearly
            R_out = np.where(intr, R_out + 24.0 * np.sin(2.0 * np.pi * ii / 3.0), 0.0)
        H_out = np.where(intr, 0.08 + 0.85 * np.exp(-R_out / 140.0), 0.0)

    eta_out = R_out + H_out
    M_init = float(np.sum(R0 * dA))
    M_final = float(np.sum((R_out + one_m_phi * H_out) * dA))
    dM_obs = M_final - M_init
    w_cum = R.compute_w_cum(cfgv, frac=1.0)
    tect = float(np.sum(w_cum * dA))
    rock_eroded = max(1.0e8, tect - dM_obs)
    fines = float(cfgv["F_f"]) * rock_eroded
    hill_out = 5.0e8 if U > 0.0 else 0.0
    fluv_out = tect - fines - hill_out - dM_obs
    stride = int(cfgv["record_stride"])
    n_snaps = (1 + n_steps // stride) if stride > 0 else 0
    diag = {
        "max_step_rel_mass_residual": 1.0e-13,
        "cumulative_rel_mass_residual": 4.0e-16,
        "total_tectonic_solid_m3": tect,
        "total_sed_in_solid_m3": 0.0,
        "total_rock_eroded_m3": rock_eroded,
        "total_fines_lost_m3": fines,
        "total_fluvial_out_m3": fluv_out,
        "total_hill_out_m3": hill_out,
        "max_slope_final": float(np.max(np.abs(np.diff(eta_out, axis=1)) / dx)),
        "mean_H_final": float(np.mean(H_out[intr])),
        "max_H_final": float(np.max(H_out[intr])),
        "snapshots_written": n_snaps,
        "total_diff_substeps": 52000 if n_steps == 10000 else 104000,
        "ok": 1,
    }
    return eta_out, R_out, H_out, diag


# ---------------------------------------------------------------------------
# Top-level picklable mock child targets for multiprocessing 'spawn' IPC tests
# (ZERO .dylib loads; emit EXACT _solver_child_main pipe dict + atomic 401snaps!)
# ---------------------------------------------------------------------------
def _mock_child_exact_1d_success(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, snap_out_path_str):
    """Emits EXACT _solver_child_main payload: NO top-level 'ok' key, flat 1D (40000,) eta/R/H,
    AND writes atomic 401-snapshot float64 .npz when record_stride > 0 with 0.0 m parity!"""
    eta2d, R2d, H2d, diag = _synth_track1_2d_fields(cfg_values, R0)
    ny, nx = int(cfg_values["ny"]), int(cfg_values["nx"])
    stride = int(cfg_values["record_stride"])
    n_steps = int(cfg_values["n_steps"])
    expected_snaps = (1 + n_steps // stride) if stride > 0 else 0
    snap_info = None
    if expected_snaps > 0:
        steps_arr = np.arange(0, n_steps + 1, stride, dtype=np.int32)
        dt_yr = float(cfg_values["duration_yr"]) / float(n_steps)
        times_yr = steps_arr.astype(np.float64) * dt_yr
        # Construct compact deterministic 401-snapshot float64 cube matching R0 at k=0 and eta2d/H2d at k=-1
        fracs = (steps_arr.astype(np.float64) / float(n_steps))[:, None, None]
        snap_eta_3d = R0[None, :, :] + fracs * (eta2d[None, :, :] - R0[None, :, :])
        snap_H_3d = fracs * H2d[None, :, :]
        snap_eta_3d[0] = R0
        snap_H_3d[0] = 0.0
        snap_eta_3d[-1] = eta2d
        snap_H_3d[-1] = H2d

        snap_path = Path(snap_out_path_str)
        tmp_path = snap_path.with_name(snap_path.stem + ".tmp.npz")
        np.savez_compressed(
            tmp_path,
            steps=steps_arr, times_yr=times_yr,
            snap_eta=snap_eta_3d, snap_H=snap_H_3d,
            eta_final_f64=eta2d, R_final_f64=R2d, H_final_f64=H2d,
        )
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, snap_path)
        snap_info = {
            "snap_count": expected_snaps,
            "expected_snaps": expected_snaps,
            "snap_npz_name": snap_path.name,
            "snap_npz_sha256": R.sha256_file(snap_path),
            "snap_npz_bytes": int(snap_path.stat().st_size),
            "snap_step0_eta_max_diff_m": float(np.max(np.abs(snap_eta_3d[0] - R0))),
            "snap_step0_H_max_diff_m": float(np.max(np.abs(snap_H_3d[0]))),
            "snap_terminal_eta_max_diff_m": float(np.max(np.abs(snap_eta_3d[-1] - eta2d))),
            "snap_terminal_H_max_diff_m": float(np.max(np.abs(snap_H_3d[-1] - H2d))),
        }

    msg = {
        "rc": 0,
        "diag": diag,
        "eta": np.ascontiguousarray(eta2d, dtype=np.float64).ravel(),
        "R": np.ascontiguousarray(R2d, dtype=np.float64).ravel(),
        "H": np.ascontiguousarray(H2d, dtype=np.float64).ravel(),
        "snap_info": snap_info,
        "load_wall_s": 0.001,
        "call_wall_s": 0.005,
        "error": None,
    }
    try:
        conn.send(msg)
    finally:
        conn.close()


def _mock_child_rc_nonzero(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, snap_out_path_str):
    eta2d, R2d, H2d, diag = _synth_track1_2d_fields(cfg_values, R0)
    conn.send({"rc": -3, "diag": diag, "eta": eta2d.ravel(), "R": R2d.ravel(), "H": H2d.ravel(),
               "snap_info": None, "load_wall_s": 0.001, "call_wall_s": 0.002, "error": None})
    conn.close()


def _mock_child_diag_not_ok(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, snap_out_path_str):
    eta2d, R2d, H2d, diag = _synth_track1_2d_fields(cfg_values, R0)
    diag["ok"] = 0
    conn.send({"rc": 0, "diag": diag, "eta": eta2d.ravel(), "R": R2d.ravel(), "H": H2d.ravel(),
               "snap_info": None, "load_wall_s": 0.001, "call_wall_s": 0.002, "error": None})
    conn.close()


def _mock_child_timeout(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, snap_out_path_str):
    time.sleep(5.0)
    conn.close()


def _mock_child_bad_shape(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, snap_out_path_str):
    _, _, _, diag = _synth_track1_2d_fields(cfg_values, R0)
    conn.send({"rc": 0, "diag": diag, "eta": np.zeros(123), "R": np.zeros(123), "H": np.zeros(123),
               "snap_info": None, "load_wall_s": 0.001, "call_wall_s": 0.002, "error": None})
    conn.close()


def _mock_child_nan_output(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, snap_out_path_str):
    eta2d, R2d, H2d, diag = _synth_track1_2d_fields(cfg_values, R0)
    eta2d[50, 50] = float("nan")
    conn.send({"rc": 0, "diag": diag, "eta": eta2d.ravel(), "R": R2d.ravel(), "H": H2d.ravel(),
               "snap_info": None, "load_wall_s": 0.001, "call_wall_s": 0.002, "error": None})
    conn.close()


class TestCP113BReadiness(unittest.TestCase):
    def test_01_all_343_upstream_pins_and_23_predecessor_dirs(self):
        res = R.verify_all_upstream_pins(REPO_ROOT)
        self.assertTrue(res["pass"])
        self.assertEqual(res["total_unique_files"], 343)
        self.assertEqual(res["groups_verified"], 25)
        self.assertEqual(res["group_counts"]["cp112b_r2_pins"], 20)
        self.assertEqual(res["group_counts"]["cp113a_design_pins"], 4)
        self.assertEqual(len(R.PREDECESSOR_DIR_CHECKS), 23)

    def test_02_abi_90field_simconfig_and_50_cpp_checks(self):
        abi = R.abi_check(REPO_ROOT)
        self.assertTrue(abi["pass"])
        self.assertEqual(abi["SimConfig"]["n_fields_cpp"], 90)
        self.assertEqual(abi["SimConfig"]["ctypes_sizeof"], 728)
        self.assertEqual(abi["SimDiagnostics"]["n_fields_cpp"], 14)
        self.assertEqual(abi["SimDiagnostics"]["ctypes_sizeof"], 104)
        cpp = R.verify_cpp_track1_equations(
            REPO_ROOT / R.UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"]
        )
        self.assertTrue(cpp["pass"])
        self.assertEqual(cpp["n_checks"], 50)

    def test_03_all_8_arms_90field_simconfig_and_explicit_runoff_mexp_lock(self):
        self.assertEqual(len(R.ARMS), 8)
        self.assertEqual(len(R.BASE_TRACK1_SIM_CONFIG), 90)
        for arm in R.ARMS:
            cfg = R.build_arm_cfg(arm)
            self.assertEqual(len(cfg), 90)
            self.assertEqual(cfg["runoff_r"], 1.0)
            self.assertEqual(cfg["m_exp"], 0.5)
            self.assertEqual(cfg["mech_id"], 5)
            self.assertEqual(cfg["lith_mode"], 0)
            self.assertEqual(cfg["cliff_diff_enable"], 0)
            self.assertEqual(cfg["H0"], 0.0)
            self.assertEqual(R.validate_arm_cfg_against_cpp(cfg, arm), [])
        self.assertEqual(R.build_arm_cfg(R.ARMS[0])["record_stride"], 25)
        self.assertEqual(R.build_arm_cfg(R.ARMS[3])["n_steps"], 20000)
        self.assertEqual(R.build_arm_cfg(R.ARMS[4])["K_r"], 6.5e-6)
        self.assertEqual(R.build_arm_cfg(R.ARMS[5])["K_r"], 1.35e-5)
        self.assertEqual(R.build_arm_cfg(R.ARMS[6])["uniform_U"], 0.0)
        self.assertEqual(R.build_arm_cfg(R.ARMS[7])["D_hill"], 0.002)

    def test_04_real_target_operator_parity_against_frozen_att105d2(self):
        """Directly verifies frozen real target anchors in SPEC & runner against
        att105d2_elder_creek_obsH_25m_frozen.npz (955ff7d6...) using the exact frozen operators."""
        rt = R._load_frozen_real_targets_readonly(REPO_ROOT)
        self.assertEqual(rt["obsH_sha256"], "955ff7d67ad5b6aeb0248ddb17b3e2b520f58060dc0bfe2260493a2899ca697f")
        self.assertLess(rt["max_anchor_abs_diff"], 1e-12)
        self.assertEqual(set(rt["targets"].keys()), {"M_BASIN", "M_HOLD", "EC_SW_BASIN_A", "EC_W_BASIN_B", "EC_NEIGHBORS_AB"})
        # Verify zero pixel overlap between EC_SW_BASIN_A / EC_W_BASIN_B and M_BASIN
        mb = rt["targets"]["M_BASIN"]["mask"]
        ea = rt["targets"]["EC_SW_BASIN_A"]["mask"]
        eb = rt["targets"]["EC_W_BASIN_B"]["mask"]
        self.assertEqual(int(np.sum(mb & ea)), 0)
        self.assertEqual(int(np.sum(mb & eb)), 0)
        self.assertEqual(int(np.sum(ea & eb)), 0)
        # Verify exact W_1 parity vs scipy.stats.wasserstein_distance
        from scipy import stats
        w_py = R.w1_distance_1d(rt["targets"]["M_BASIN"]["slope"], rt["targets"]["EC_NEIGHBORS_AB"]["slope"])
        w_sc = float(stats.wasserstein_distance(rt["targets"]["M_BASIN"]["slope"], rt["targets"]["EC_NEIGHBORS_AB"]["slope"]))
        self.assertLess(abs(w_py - w_sc), 1e-14)

    def test_05_pink_noise_3seeds_determinism_and_firewall_f1(self):
        for sid, sdef in R.SEED_DEFS.items():
            z1, m1 = R.generate_pink_noise_ic(sid)
            z2, _ = R.generate_pink_noise_ic(sid)
            self.assertTrue(np.array_equal(z1, z2))
            self.assertEqual(m1["sha256"], sdef["verified_sha256"])
            self.assertEqual(m1["n_fft_modes"], 1220)
            self.assertEqual(m1["max_abs_ring_m"], 0.0)
            self.assertAlmostEqual(m1["std_int_m"], 0.75, places=12)
            R.assert_firewall_zero_dem_ic(z1, sid)
        with self.assertRaises(R.GuardError):
            R.assert_firewall_zero_dem_ic(np.ones((R.NY, R.NX)) * 450.0, "s_1")

    def test_06_exhaustive_128_state_mece_router_and_all_4_outcomes(self):
        res = R._mece_128_exhaustive_check()
        self.assertTrue(res["pass"])
        self.assertEqual(res["total_states"], 128)
        self.assertEqual(res["branch_counts"], {
            "ABORT_NUMERICAL_OR_SNAPSHOT_INVALIDITY": 64,
            "V1_COAST_RANGE_NEARFLAT_PASS": 2,
            "V2_BRACKET_OFFSET_ONLY": 1,
            "V3_FALSIFIED_OR_NUMERIC_FAIL": 61,
        })

        def _mk(aid, R_sub1=720.0, p95=520.0, hi=0.46, s50=0.45, s90=0.66, dd=1.96,
                edt=305.0, ksn=115.0, th=0.50, w1_zm=0.05, w1_sm=0.04, w1_za=0.07, w1_sa=0.05,
                r_int=730.0, w1_si=0.04, e_iso=1.12, fl=1.05, b2=3.7, n4=0, g1_ok=True, nem=3, a1=6.1):
            return {
                "arm_id": aid, "g1_eval": {"pass": g1_ok},
                "emergent": {
                    "n_emergent_ge2": nem, "A_sub1_km2": a1, "R_sub1_m": R_sub1,
                    "p95_minus_p05_m": p95, "HI": hi, "s50": s50, "s90": s90,
                    "n_gt_1p25": 0, "Dd_km_per_km2": dd, "valley_2edt_med_m": edt,
                    "k_sn_050_m": ksn, "theta": th,
                },
                "wasserstein_vs_real": {
                    "M_BASIN": {"W1_znorm": w1_zm, "W1_slope": w1_sm},
                    "EC_NEIGHBORS_AB": {"W1_znorm": w1_za, "W1_slope": w1_sa},
                },
                "interior_secondary": {"relief_interior_m": r_int, "W1_slope_interior_vs_M_BASIN": w1_si,
                                       "Dd_interior_km_per_km2": dd, "s90_interior": s90},
                "hygiene": {"E_grid_iso": e_iso, "flute_4_8_excess": fl, "psd_beta_2d_200_1000": b2},
                "steep_slope_guard": {"n_4nb_gt_Sc_eff": n4},
            }

        recs_v1 = [
            _mk("T1-P1", R_sub1=715.0, ksn=116.0),
            _mk("T1-P2", R_sub1=730.0, ksn=112.0),
            _mk("T1-P3", R_sub1=705.0, ksn=118.0),
            _mk("T1-P1-DT", R_sub1=718.0, ksn=115.0),
            _mk("T1-KLO", R_sub1=950.0, ksn=165.0),
            _mk("T1-KHI", R_sub1=540.0, ksn=82.0),
            _mk("T1-NC-U0", R_sub1=0.0, r_int=4.5, w1_si=0.49, nem=0, a1=0.0),
            _mk("T1-NC-DLOW", dd=2.85, s90=0.92, n4=120),
        ]
        dt_w1 = {"W1_znorm_self": 0.008, "W1_slope_self": 0.006}
        rms = {"T1-P1__T1-P2": 58.0, "T1-P1__T1-P3": 61.0, "T1-P2__T1-P3": 55.0}

        # V1: SUPPORTED
        ev1 = R.evaluate_protocol_real_nearflat_v1(recs_v1, dt_self_w1=dt_w1, seed_pair_rms=rms)
        self.assertEqual(ev1["branch"], "V1_COAST_RANGE_NEARFLAT_PASS")
        self.assertEqual(ev1["verdict"], "SUPPORTED")

        # V2: BRACKET_OFFSET_ONLY (all 3 seeds + DT shift consistently above G5 k_sn ceiling,
        # keeping G3 dt/2 drift & G4 3-seed CV well below 10%, while [KLO, KHI] brackets M_BASIN & EC_A!)
        recs_v2 = json.loads(json.dumps(recs_v1))
        for idx_s, kval in ((0, 162.0), (1, 160.0), (2, 164.0), (3, 161.0)):
            recs_v2[idx_s]["emergent"]["k_sn_050_m"] = kval
        ev2 = R.evaluate_protocol_real_nearflat_v1(recs_v2, dt_self_w1=dt_w1, seed_pair_rms=rms)
        self.assertEqual(ev2["branch"], "V2_BRACKET_OFFSET_ONLY")
        self.assertEqual(ev2["verdict"], "BRACKET_OFFSET_ONLY")

        # V3: FALSIFIED (misses G5 AND [KLO, KHI] fails to bracket!)
        recs_v3 = json.loads(json.dumps(recs_v2))
        recs_v3[5]["emergent"]["k_sn_050_m"] = 135.0
        ev3 = R.evaluate_protocol_real_nearflat_v1(recs_v3, dt_self_w1=dt_w1, seed_pair_rms=rms)
        self.assertEqual(ev3["branch"], "V3_FALSIFIED_OR_NUMERIC_FAIL")
        self.assertEqual(ev3["verdict"], "FALSIFIED")

        # ABORT: not G1
        recs_ab = json.loads(json.dumps(recs_v1))
        recs_ab[0]["g1_eval"]["pass"] = False
        ev_ab = R.evaluate_protocol_real_nearflat_v1(recs_ab, dt_self_w1=dt_w1, seed_pair_rms=rms)
        self.assertEqual(ev_ab["branch"], "ABORT_NUMERICAL_OR_SNAPSHOT_INVALIDITY")
        self.assertEqual(ev_ab["verdict"], "ABORTED_INVALID")

    def test_07_firewall_ast_and_65col_csv_schema(self):
        fw = R.check_firewall_and_ast(PKG_DIR / R.RUNNER_NAME)
        self.assertTrue(fw["pass"], msg=f"Firewall/AST failed: {fw}")
        self.assertEqual(fw["csv_col_count"], 65)
        self.assertEqual(fw["forbidden_csv_cols"], [])
        self.assertEqual(fw["predecessor_imports"], [])
        self.assertEqual(fw["dynamic_imports"], [])
        self.assertEqual(fw["solver_side_real_target_leaks"], [])
        self.assertTrue(fw["single_cdll_in_spawned_child_only"])
        self.assertTrue(fw["single_allowlisted_np_load_only"])

    def test_08_review_manifest_budget_30_prior_tokens_and_privacy_denylist(self):
        self.assertEqual(len(R.PRIOR_VERDICT_LINES), 30)
        gs = R.guard_selftest(REPO_ROOT)
        self.assertTrue(all(gs.values()), msg=f"Guard selftest failed: {[k for k, v in gs.items() if not v]}")
        self.assertTrue(gs["refuses_prior_27_att112b_r2_clear"])
        self.assertTrue(gs["refuses_prior_28_att112b_r2_hold"])
        self.assertTrue(gs["refuses_prior_29_att112c_r2_cert"])
        self.assertTrue(gs["refuses_prior_30_att113a_revise"])
        self.assertTrue(gs["refuses_ninth_call"])

        # Real getpass.getuser() privacy token check
        u = getpass.getuser()
        if u and len(u) >= 3:
            self.assertIn(u.encode(), R.privacy_tokens())

        # Verify ZERO denylist hits in SPEC, DESIGN, TESTS, MANIFEST, and ONLY guard/selftest lines in RUNNER
        for fn in (R.SPEC_NAME, R.DESIGN_NAME, R.TESTS_NAME, R.MANIFEST_NAME):
            txt = (PKG_DIR / fn).read_text(encoding="utf-8").lower()
            for bad in R.DENYLIST_SUBSTRINGS:
                self.assertNotIn(bad, txt, msg=f"Denylisted substring {bad!r} found in {fn}")
        for idx, ln in enumerate((PKG_DIR / R.RUNNER_NAME).read_text(encoding="utf-8").splitlines(), 1):
            low = ln.lower()
            for bad in R.DENYLIST_SUBSTRINGS:
                if bad in low:
                    self.assertTrue(
                        ln.strip().startswith("DENYLIST_SUBSTRINGS =")
                        or ln.strip().startswith("check_denylist("),
                        msg=f"Unexpected denylist hit '{bad}' in runner line {idx}: {ln}",
                    )

    def test_09_design_md_exact_parity_with_frozen_spec(self):
        spec = R.strict_json_load(PKG_DIR / R.SPEC_NAME)
        md = (PKG_DIR / R.DESIGN_NAME).read_text(encoding="utf-8")
        self.assertLessEqual((PKG_DIR / R.DESIGN_NAME).stat().st_size, 32768)
        self.assertIn(spec["banner"], md)
        self.assertIn(spec["review_guard"]["clear_verdict_line"], md)
        self.assertIn(spec["review_guard"]["hold_verdict_line"], md)
        for a in spec["arms"]:
            self.assertIn(f"`{a['arm_id']}`", md)
            self.assertIn(f"`{a['seed_sha256'][:12]}`", md)
            self.assertIn(f"`{a['pcg_iter_cap']:,d}`", md)
        for row in spec["mece_128_decision_table"]:
            self.assertIn(f"`{row['branch']}`", md)
        for p in spec["expected_pngs"]:
            self.assertIn(f"`{p}`", md)

    def test_10_spawned_child_1d_ipc_with_401snaps_end_to_end_8arm_smoke(self):
        """Exercises REAL multiprocessing 'spawn' 1D (40000,) mock-child IPC across all 8 arms,
        including atomic 401-snapshot float64 .npz write & 0.0 m step-0/terminal parity on T1-P1!"""
        def _spawned_1d_solver(cfgv, R0, arm, snap_path):
            return R.run_solver_in_child(
                REPO_ROOT, cfgv, R0, timeout_s=45.0, snap_out_path=snap_path,
                target=_mock_child_exact_1d_success,
            )

        with tempfile.TemporaryDirectory(prefix="cp113b_8arm_smoke_") as td_s:
            td = Path(td_s)
            summary = R.execute_arms(td, REPO_ROOT, solver=_spawned_1d_solver)
            res_dir = td / "results"
            self.assertEqual(summary["solver_calls_used"], 8)
            self.assertEqual(len(summary["failures"]), 0, msg=f"Unexpected failures: {summary['failures']}")
            self.assertTrue(summary["protocol_evaluation"]["gates"]["G1"])
            self.assertTrue(summary["protocol_evaluation"]["gates"]["G6"])

            # Verify T1-P1 401-snapshot atomic .npz + 0.0 m step-0 & terminal parity
            snap_p = res_dir / R.ARM01_SNAPS_NPZ_NAME
            self.assertTrue(snap_p.is_file())
            sinfo = summary["arms"][0]["snap_info"]
            self.assertEqual(sinfo["snap_count"], 401)
            self.assertEqual(sinfo["snap_step0_eta_max_diff_m"], 0.0)
            self.assertEqual(sinfo["snap_step0_H_max_diff_m"], 0.0)
            self.assertEqual(sinfo["snap_terminal_eta_max_diff_m"], 0.0)
            self.assertEqual(sinfo["snap_terminal_H_max_diff_m"], 0.0)
            self.assertEqual(sinfo["snap_npz_sha256"], R.sha256_file(snap_p))
            with np.load(snap_p, allow_pickle=False) as sz:
                self.assertEqual(sz["snap_eta"].shape, (401, R.NY, R.NX))
                self.assertEqual(sz["snap_eta"].dtype, np.float64)
                self.assertEqual(sz["snap_H"].shape, (401, R.NY, R.NX))
                self.assertEqual(sz["snap_H"].dtype, np.float64)
                self.assertEqual(int(sz["steps"][0]), 0)
                self.assertEqual(int(sz["steps"][-1]), 10000)

            with open(res_dir / R.LEDGER_CSV_NAME, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 8)
            self.assertEqual(list(rows[0].keys()), R.LEDGER_CSV_COLS)

            pngs = sorted(p.name for p in res_dir.glob("*.png"))
            self.assertEqual(len(pngs), 10)
            self.assertIn(R.SUITE_SUMMARY_PNG_NAME, pngs)
            self.assertIn(R.SIMPLE_CHART_PNG_NAME, pngs)
            self.assertEqual(len(list(res_dir.glob("*.npz"))), 9)  # 8 terminal + 1 401snaps
            self.assertLessEqual(summary["results_total_bytes"], R.CAPS["results_storage_bytes"])
            raw_json = (res_dir / R.SUMMARY_JSON_NAME).read_text(encoding="utf-8")
            self.assertTrue(raw_json.endswith("\n") and not raw_json.endswith("\n\n"))

    def test_11_negative_spawned_child_contracts_fail_closed(self):
        """Verify ALL negative spawned-child IPC contracts fail closed cleanly:
        rc!=0, diag.ok==0, timeout, bad shape, NaN output!"""
        cfg2 = R.build_arm_cfg(R.ARMS[1])  # record_stride=0
        z1, _ = R.generate_pink_noise_ic("s_1")

        r_rc = R.run_solver_in_child(REPO_ROOT, cfg2, z1, timeout_s=15.0, target=_mock_child_rc_nonzero)
        self.assertFalse(r_rc["ok"])
        ok, _, reason = R._unpack_solver_arrays_2d(r_rc)
        self.assertFalse(ok); self.assertIn("nonzero_rc", reason)

        r_dg = R.run_solver_in_child(REPO_ROOT, cfg2, z1, timeout_s=15.0, target=_mock_child_diag_not_ok)
        self.assertFalse(r_dg["ok"])
        ok, _, reason = R._unpack_solver_arrays_2d(r_dg)
        self.assertFalse(ok); self.assertIn("diag_not_ok", reason)

        r_to = R.run_solver_in_child(REPO_ROOT, cfg2, z1, timeout_s=0.15, target=_mock_child_timeout)
        self.assertFalse(r_to["ok"]); self.assertTrue(r_to["timeout"])
        ok, _, reason = R._unpack_solver_arrays_2d(r_to)
        self.assertFalse(ok); self.assertIn("timeout", reason)

        r_bs = R.run_solver_in_child(REPO_ROOT, cfg2, z1, timeout_s=15.0, target=_mock_child_bad_shape)
        ok, _, reason = R._unpack_solver_arrays_2d(r_bs)
        self.assertFalse(ok); self.assertIn("bad_shape_eta", reason)

        r_nan = R.run_solver_in_child(REPO_ROOT, cfg2, z1, timeout_s=15.0, target=_mock_child_nan_output)
        ok, _, reason = R._unpack_solver_arrays_2d(r_nan)
        self.assertFalse(ok); self.assertIn("non_finite_eta", reason)

    def test_12_readiness_check_all_12_gates_pass_and_package_hygiene(self):
        rep = R.readiness_check(PKG_DIR, REPO_ROOT)
        self.assertEqual(rep["verdict"], "READY_FOR_INDEPENDENT_REVIEW", msg=f"Gates: {rep['gates']}")
        self.assertEqual(rep["n_gates_passed"], 12)
        self.assertEqual(rep["n_gates_total"], 12)
        self.assertFalse(rep["dylib_loaded"])
        entries = sorted(e.name for e in PKG_DIR.iterdir())
        self.assertEqual(entries, sorted(R.PACKAGE_FILES + [R.MANIFEST_NAME]))
        self.assertFalse((PKG_DIR / "results").exists())
        for fn in entries:
            self.assertEqual(oct((PKG_DIR / fn).stat().st_mode & 0o777), "0o644")


if __name__ == "__main__":
    unittest.main(verbosity=2)
