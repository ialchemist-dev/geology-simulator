#!/usr/bin/env python3
"""Offline readiness unit tests for CP110 / ATT-110-B (execution label ATT-110-C):
Target-Independent Synthetic Flat-Strata Formation Protocol (PROTOCOL_FLAT_STRATA_V1, FIX-B).

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v test_v100b_cp110b_readiness.py

ZERO .dylib loads: ctypes.CDLL, ctypes.PyDLL, ctypes.cdll.LoadLibrary,
ctypes.LibraryLoader.LoadLibrary, and _ctypes.dlopen are hard-blocked for the entire process.
All write/render tests execute in temporary directories that are unconditionally cleaned up.
Imports ONLY the CP110B runner (never any predecessor runner).
"""

import csv
import ctypes
import json
import math
import os
import re
import shutil
import stat
import sys
import tempfile
import time
import unittest
import warnings
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE))
import run_v100b_cp110b_flat_strata as R  # noqa: E402  (CP110B runner only)


def _blocked(*a, **k):
    raise AssertionError("dylib load attempted during offline tests")


ctypes.CDLL = _blocked
ctypes.PyDLL = _blocked
ctypes.cdll.LoadLibrary = _blocked
ctypes.LibraryLoader.LoadLibrary = _blocked
try:
    import _ctypes
    _ctypes.dlopen = _blocked
except Exception:
    pass

ROOT = R.default_repo_root()


def fake_child_ok(conn, lib_abs, lib_sha, root, cfgv, R0, H0):
    r0 = np.asarray(R0, dtype=np.float64).ravel()
    h0 = np.asarray(H0, dtype=np.float64).ravel()
    conn.send({
        "rc": 0,
        "diag": {"ok": 1},
        "eta": r0 + h0,
        "R": r0,
        "H": h0,
        "load_wall_s": 0.0,
        "call_wall_s": 0.01,
        "error": None,
    })
    conn.close()


def fake_child_sleep(conn, lib_abs, lib_sha, root, cfgv, R0, H0):
    time.sleep(30)
    conn.close()


def _make_supported_arm_records():
    """Construct clean synthetic arm records satisfying ALL 13 subgates (G1..G7) -> SUPPORTED_FLAT_STRATA_V1."""
    recs = []
    for arm in R.ARMS:
        aid = arm["arm_id"]
        is_nc2 = (aid == "NC-2")
        is_nc1 = (aid == "NC-1")
        is_nc3 = (aid == "NC-3")
        is_nc4 = (aid == "NC-4")
        is_dt = (aid == "FS-DT")
        seed_jitter = {"FS-P1": 1.00, "FS-P2": 1.02, "FS-P3": 0.98, "FS-DT": 1.015}.get(aid, 1.0)
        rec = {
            "trial_index": arm["trial_index"],
            "arm_id": aid,
            "arm_role": arm["arm_role"],
            "seed_id": arm["seed_id"],
            "lith_order": arm["lith_order"],
            "dt_yr": arm["dt_yr"],
            "n_steps": arm["n_steps"],
            "comparable": True,
            "rc": 0,
            "finite_ok": True,
            "max_abs_eta_minus_R_plus_H_m": 0.0,
            "max_abs_perimeter_ring_err_m": 0.0,
            "diag": {
                "ok": 1,
                "max_H_final": 4.2 if not is_nc2 else 0.0,
                "total_diff_substeps": 50000 if not is_dt else 98000,
                "total_rock_eroded_m3": 1.0e8 if not is_nc2 else 0.0,
            },
            "solid_pore_closure": {"complete_diag_budget": True, "rel_closure_err": 1.0e-14},
            "diffusion_substeps_audit": {
                "n_steps": arm["n_steps"],
                "total_diff_substeps": 50000 if not is_dt else 98000,
                "pcg_iter_cap": arm["pcg_iter_cap"],
                "pcg_warn_half_cap": arm["pcg_warn_half_cap"],
                "frac_of_cap": 0.035,
                "strict_lt_cap": True,
                "warning_ge_50pct": False,
            },
            "steep_slope_guard": {"n_4nb_gt_Sc_eff": 0, "n_4nb_gt_1p25": 5 if not is_nc1 else 0},
            "relief": {
                "relief_max_min_m": 2.4 if is_nc2 else (320.0 if is_nc1 else 385.0 * seed_jitter),
                "initial_relief_m": 5.5712,
                "hypsometric_integral": 0.50 if is_nc2 else (0.39 if is_nc1 else (0.46 if is_nc4 else 0.53 * seed_jitter)),
                "mean_rock_eroded_m": 0.05 if is_nc2 else 110.0,
            },
            "stratigraphy": {
                "hard_exposed_frac": 0.0 if is_nc1 else (1.0 if is_nc2 else (0.62 if is_nc4 else 0.48)),
                "soft_exposed_frac": 1.0 if is_nc1 else (0.0 if is_nc2 else (0.35 if is_nc4 else 0.50)),
                "Delta_hf_rc_exposure_polarity": 0.0 if (is_nc1 or is_nc2) else (-0.42 if is_nc4 else 0.48),
                "hard_frac_channels_A010": 0.0 if is_nc1 else (0.85 if is_nc4 else 0.28),
            },
            "slope_xband": {
                "R_slope_xband": None if is_nc2 else (0.96 if is_nc1 else (1.42 if is_nc3 else 1.38 * seed_jitter)),
            },
            "slope_xband_NC1_ridge_trimmed_companion": 0.99 if is_nc1 else None,
            "trunks": {
                "n_qualifying_trunk_crossings": 0 if is_nc2 else (2 if is_nc4 else 4),
                "R_ksn_contact": None if is_nc2 else (1.03 if is_nc1 else (0.62 if is_nc4 else 2.85 * seed_jitter)),
                "R_ksn_offlip_companion": None if is_nc2 else (1.01 if is_nc1 else (0.66 if is_nc4 else 1.62 * seed_jitter)),
                "knickzone_contact_offset_m": None if is_nc2 else (30.0 if not is_nc1 else 100.0),
                "ksn_lower_half_trunks_med": 190.0 if is_nc4 else 72.0,
                "ksn_soft_trunks_med": 70.0,
            },
            "ksn_contact_step_ratio": None if is_nc2 else (1.03 if is_nc1 else (0.62 if is_nc4 else 2.85 * seed_jitter)),
            "ksn_soft_bg_med": None if is_nc2 else 70.0,
            "drainage": {
                "Dd_km_per_km2": 0.0 if is_nc2 else 1.85 * seed_jitter,
                "hack_h": None if is_nc2 else 0.54,
            },
            "tilt": {
                "mu_tilt": 0.0 if (is_nc2 or is_nc3) else 0.44 * seed_jitter,
                "f_exit_W": 0.25 if (is_nc2 or is_nc3) else 0.51,
            },
            "hygiene": {
                "E_grid_iso": None if is_nc2 else 1.12,
                "flute_4_8_excess": None if is_nc2 else 0.94,
                "psd_beta_2d_200_1000": None if is_nc2 else 3.95,
            },
        }
        recs.append(rec)
    return recs


def _make_fake_solver_for_smoke():
    """Fast, physically smooth fake solver (0 dylibs) producing realistic 200x200 (eta, R, H)
    with exact solid+pore closure and zero steep-slope G1 violations across all 8 arms."""
    jj, ii = np.meshgrid(np.arange(R.NY, dtype=np.float64), np.arange(R.NX, dtype=np.float64), indexing="ij")
    intr = np.zeros((R.NY, R.NX), dtype=bool)
    intr[1:-1, 1:-1] = True
    x_m = (ii + 0.5) * R.DX
    y_m = (jj + 0.5) * R.DY
    dW = x_m - 12.5
    dE = 4987.5 - x_m
    dS = y_m - 12.5
    dN = 4987.5 - y_m
    d_any = np.minimum(np.minimum(dW, dE), np.minimum(dS, dN))
    # Smooth taper to 0 on perimeter so no boundary-ring steep-slope jump occurs
    edge_ramp = np.clip(d_any / 300.0, 0.0, 1.0)

    def solver(cfgv, R0, H0, timeout_s):
        w_cum = R.compute_w_cum(cfgv, frac=1.0)
        mech_id = int(cfgv["mech_id"])
        lith_mode = int(cfgv["lith_mode"])
        r_asym = float(cfgv["range_asym"])
        z_mid = float(cfgv["lith_z_mid"])
        n_steps = int(cfgv["n_steps"])
        dt_scale = 1.004 if n_steps == 3000 else 1.0

        seed_loc = int(abs(float(np.sum(R0 * (ii + 1.0)))) * 1e6) % (2 ** 31 - 1)
        rng = np.random.default_rng(seed_loc)
        F = np.fft.fft2(rng.standard_normal((R.NY, R.NX)))
        fx = np.fft.fftfreq(R.NX, d=R.DX)[None, :]
        fy = np.fft.fftfreq(R.NY, d=R.DX)[:, None]
        fr = np.hypot(fx, fy)
        with np.errstate(divide="ignore"):
            amp = np.where((fr >= 1.0 / 2500.0) & (fr <= 1.0 / 250.0), fr ** (-2.0), 0.0)
        sn = np.fft.ifft2(F * amp).real
        sn = sn / max(1e-9, float(np.std(sn)))

        if mech_id == 0:
            eta = ndimage.gaussian_filter(R0, sigma=2.5)
            eta[~intr] = 0.0
            H_arr = np.zeros_like(eta)
            R_arr = eta.copy()
        else:
            if abs(r_asym) < 1e-9:
                ang = np.arctan2(y_m - 2500.0, x_m - 2500.0)
                rad = np.hypot(x_m - 2500.0, y_m - 2500.0)
                val_mod = 0.68 + 0.32 * np.cos(4.0 * ang + 0.3) * np.clip(rad / 1600.0, 0.0, 1.0)
                d_eff = np.minimum(d_any * val_mod, 1900.0)
            else:
                y_tr = np.minimum(np.abs(y_m - 1250.0), np.minimum(np.abs(y_m - 2500.0), np.abs(y_m - 3750.0)))
                d_west_ch = 0.52 * dW + 0.45 * y_tr
                d_other = np.minimum(dE * 1.55, np.minimum(dS * 1.35, dN * 1.35))
                d_eff = np.minimum(d_west_ch, d_other)

            u = np.clip(d_eff / 2150.0, 0.0, 1.0)
            if lith_mode == 0:
                R_arr = w_cum * (u ** 0.62) * 0.85 * edge_ramp + 1.8 * sn * edge_ramp
                H_arr = np.clip(2.0 * np.exp(-((u - 0.18) / 0.12) ** 2), 0.0, 3.5) * edge_ramp
            elif z_mid > 0.0:
                z_c = w_cum - 140.0
                u_c = 0.46 + 0.02 * sn
                soft_p = np.maximum(0.0, z_c * np.clip(u / np.maximum(u_c, 0.15), 0.0, 1.0) ** 0.65)
                t_s = 0.5 * (1.0 + np.tanh((u - u_c) / 0.07))
                hard_p = z_c + 115.0 * (0.30 + 0.70 * np.clip((u - u_c) / (1.0 - u_c + 1e-6), 0.0, 1.0) ** 0.50)
                R_arr = ((1.0 - t_s) * soft_p + t_s * hard_p) * edge_ramp * dt_scale + 1.6 * sn * edge_ramp
                H_arr = np.clip(2.4 * np.exp(-((u - 0.24) / 0.10) ** 2), 0.0, 4.0) * edge_ramp
            else:
                z_c = w_cum - 140.0
                u_c = 0.60 + 0.02 * sn
                hard_g = np.maximum(0.0, z_c * np.clip(u / np.maximum(u_c, 0.2), 0.0, 1.0) ** 0.82)
                t_s = 0.5 * (1.0 + np.tanh((u - u_c) / 0.08))
                soft_c = z_c + 60.0 * np.clip((u - u_c) / (1.0 - u_c + 1e-6), 0.0, 1.0) ** 0.42
                R_arr = ((1.0 - t_s) * hard_g + t_s * soft_c) * edge_ramp + 1.6 * sn * edge_ramp
                H_arr = np.clip(1.8 * np.exp(-((u - 0.50) / 0.12) ** 2), 0.0, 3.5) * edge_ramp

            R_arr[~intr] = 0.0
            H_arr[~intr] = 0.0
            eta = R_arr + H_arr

        dA = R.DX * R.DY
        one_m_phi = 1.0 - float(cfgv["phi"])
        M0 = float(np.sum((R0 + one_m_phi * H0) * dA))
        M1 = float(np.sum((R_arr + one_m_phi * H_arr) * dA))
        tect_m3 = float(np.sum(w_cum * dA))
        rock_eroded = max(0.0, float(np.sum(np.maximum(0.0, R0 + w_cum - R_arr) * dA)))
        fines = 0.2 * rock_eroded
        fluv_out = tect_m3 - fines - (M1 - M0)
        diag = {
            "max_step_rel_mass_residual": 1e-15,
            "cumulative_rel_mass_residual": 1e-15,
            "total_tectonic_solid_m3": tect_m3,
            "total_sed_in_solid_m3": 0.0,
            "total_rock_eroded_m3": rock_eroded,
            "total_fines_lost_m3": fines,
            "total_fluvial_out_m3": fluv_out,
            "total_hill_out_m3": 0.0,
            "max_slope_final": 0.85,
            "mean_H_final": float(np.mean(H_arr)),
            "max_H_final": float(np.max(H_arr)),
            "snapshots_written": 0,
            "total_diff_substeps": 45000 if n_steps == 1500 else 90000,
            "ok": 1,
        }
        return {
            "rc": 0, "diag": diag, "eta": eta.ravel(), "R": R_arr.ravel(), "H": H_arr.ravel(),
            "load_wall_s": 0.0, "call_wall_s": 0.05, "child_wall_s": 0.05, "timeout": False, "error": None,
        }

    return solver


def _mirror_1d_lagrangian_space(n_cells, n_steps, lith_mode=1, lith_z_mid=30.0, lith_thick=340.0,
                                range_asym=0.6, duration_yr=750000.0, W_tot=350.0,
                                K_base=1.2e-5, lith_K_ratio=0.2, phi=0.3, F_f=0.2, V_set=1.0, H_star=0.5):
    """Pure-Python 1D coupled Lagrangian SPACE mirror (0 dylibs) verifying exact solid+pore closure,
    Lagrangian advection zeta = R - w_cum, and dt=500 vs dt=250 yr stability."""
    dx = 25.0
    dA = dx * dx
    one_m_phi = 1.0 - phi
    inv_one_m_phi = 1.0 / one_m_phi
    one_m_Ff = 1.0 - F_f
    dt = float(duration_yr) / float(n_steps)
    R_arr = [0.0 if i == 0 else 0.02 * i for i in range(n_cells)]
    H_arr = [0.0] * n_cells
    eta = list(R_arr)
    w_prev = [0.0] * n_cells
    # Linear tilted uplift matching mech_id=6 interior profile
    tect_tot = [0.0 if i == 0 else W_tot * (1.0 + range_asym * (2.0 * (i / float(n_cells - 1)) - 1.0) * 0.5) for i in range(n_cells)]
    # Synthetic downstream-growing drainage area Q[i] (node 0 = outlet)
    Q = [max(dA, (n_cells - i) ** 1.65 * dA * 2.5) for i in range(n_cells)]
    Qm = [math.sqrt(q) for q in Q]
    f_trap = [(V_set * dA) / (q + V_set * dA) for q in Q]

    M_init = sum((R_arr[i] + one_m_phi * H_arr[i]) * dA for i in range(n_cells))
    tot_tect = tot_rock = tot_fines = tot_fluv_out = 0.0
    z_lo = lith_z_mid - 0.5 * lith_thick
    z_hi = lith_z_mid + 0.5 * lith_thick
    log_r1 = math.log(lith_K_ratio)

    for step in range(1, n_steps + 1):
        frac = float(step) / float(n_steps)
        for i in range(n_cells):
            w_now = frac * tect_tot[i]
            dw = w_now - w_prev[i]
            w_prev[i] = w_now
            if dw != 0.0:
                R_arr[i] += dw
                eta[i] = R_arr[i] + H_arr[i]
                tot_tect += dw * dA
        # Exact Lagrangian lithology update (L718-L737)
        K_r_arr = [K_base] * n_cells
        if lith_mode == 1:
            for i in range(n_cells):
                zeta = R_arr[i] - w_prev[i]
                m1 = 0.5 * (math.tanh((zeta - z_lo) / 10.0) - math.tanh((zeta - z_hi) / 10.0))
                K_r_arr[i] = K_base * math.exp(m1 * log_r1)
        # Coupled implicit fluvial sweep (upstream-to-downstream Qs + downstream-to-upstream implicit eta)
        Qs_in = [0.0] * n_cells
        Qs_out = [0.0] * n_cells
        for i in range(n_cells - 1, -1, -1):
            Qs_in[i] = Qs_out[i + 1] if i + 1 < n_cells else 0.0
            if i == 0:
                tot_fluv_out += Qs_in[0] * dt
                Qs_out[0] = Qs_in[0]
                continue
            th = math.exp(-H_arr[i] / H_star) if H_arr[i] > 1e-15 else 1.0
            A_imp = (K_r_arr[i] * th * Qm[i] * dt) / dx
            eta_new = (eta[i] + A_imp * eta[i - 1]) / (1.0 + A_imp)
            S_i = max(0.0, (eta_new - eta[i - 1]) / dx)
            dEr = K_r_arr[i] * Qm[i] * S_i * th * dt
            avail = Qs_in[i] * dt + one_m_Ff * dEr * dA
            dH_dep = f_trap[i] * avail * (inv_one_m_phi / dA)
            dH_ent = min(H_arr[i] + dH_dep, K_base * Qm[i] * S_i * (1.0 - th) * dt * inv_one_m_phi)
            dH = max(-H_arr[i], dH_dep - dH_ent)
            if one_m_phi * dH * dA > avail:
                dH = avail * (inv_one_m_phi / dA)
            Qs_out[i] = max(0.0, (avail - one_m_phi * dH * dA) / dt)
            R_arr[i] -= dEr
            H_arr[i] = max(0.0, H_arr[i] + dH)
            eta[i] = R_arr[i] + H_arr[i]
            tot_rock += dEr * dA
            tot_fines += F_f * dEr * dA

    M_final = sum((R_arr[i] + one_m_phi * H_arr[i]) * dA for i in range(n_cells))
    dM_obs = M_final - M_init
    dM_exp = tot_tect - tot_fines - tot_fluv_out
    denom = max(1.0, abs(tot_tect) + tot_rock + abs(tot_fluv_out))
    return {
        "eta": eta, "R": R_arr, "H": H_arr, "w_cum": w_prev,
        "rel_closure_err": abs(dM_obs - dM_exp) / denom,
        "relief": max(eta) - min(eta),
    }


class TestCP110BReadiness(unittest.TestCase):

    def test_01_all_221_upstream_pins_match_and_unique(self):
        res = R.verify_all_upstream_pins(ROOT)
        self.assertTrue(res["pass"])
        self.assertEqual(res["groups_verified"], 16)
        self.assertEqual(res["total_unique_files"], 221)
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_dylib"]["sha256"],
            "8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9",
        )
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["sha256"],
            "1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01",
        )
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["cp109fg_pins"]["att109g_trend_csv"]["sha256"],
            "c8d3ae5879ec4c090c49b31a8a920cf7d78cc60cd5fa921efc933bb11163fad3",
        )
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["cp110a_r1_pins"]["r1_independent_review_hold"]["sha256"],
            "ab767657b895db67424cc06961b62b29b2eaed5e76565b86fa171c7f1c4d7de3",
        )
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["cp110a_r2_pins"]["r2_independent_review"]["sha256"],
            "d26ad68315fc4dc6c1ed403d73c7276af6e8a532ef9d9716b8ddcc301e4c687f",
        )

    def test_02_abi_90field_simconfig_and_r2_8arm_parity(self):
        abi = R.abi_check(ROOT)
        self.assertTrue(abi["pass"])
        self.assertEqual(abi["SimConfig"]["n_fields_cpp"], 90)
        self.assertEqual(abi["SimConfig"]["ctypes_sizeof"], 728)
        self.assertEqual(abi["SimDiagnostics"]["n_fields_cpp"], 14)
        self.assertEqual(abi["SimDiagnostics"]["ctypes_sizeof"], 104)
        self.assertTrue(abi["run_space_lem_signature_match"])

        r2p = R.check_r2_spec_and_review_parity(ROOT)
        self.assertTrue(r2p["pass"])
        self.assertTrue(r2p["r2_review_approved"])
        self.assertTrue(r2p["csv_70_cols_match_r2"])
        self.assertTrue(r2p["mece_5_branch_ids_match_r2"])
        for arm in R.ARMS:
            ap = r2p["arm_parity"][arm["arm_id"]]
            self.assertTrue(ap["pass"], msg=f"Arm {arm['arm_id']} failed R2 parity: {ap}")
            self.assertEqual(ap["sim_config_90_diff_fields"], [])
            self.assertEqual(ap["cfg_validation_issues"], [])

    def test_03_cpp_flat_strata_equations_53_checks(self):
        cpp_p = ROOT / R.UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"]
        chk = R.verify_cpp_flat_strata_equations(cpp_p)
        self.assertTrue(chk["pass"], msg=f"Failed C++ checks: {[k for k, v in chk.items() if v is False]}")
        self.assertEqual(chk["n_checks"], 53)

    def test_04_mech6_zero_bias_tilt_and_lith1_lagrangian_math(self):
        m = R.verify_mech6_and_lith1_math()
        self.assertTrue(m["pass"])
        self.assertAlmostEqual(m["mean_w_tilted_m"], 350.0, places=12)
        self.assertAlmostEqual(m["mean_w_uniform_m"], 350.0, places=12)
        self.assertEqual(m["abs_mean_uplift_diff_m"], 0.0)
        self.assertAlmostEqual(m["w_min_interior_W_m"], 246.575, places=10)
        self.assertAlmostEqual(m["w_max_interior_E_m"], 453.425, places=10)
        self.assertAlmostEqual(m["terminal_bedding_tilt_deg"], 2.40500926, places=6)
        self.assertEqual(m["perimeter_ring_max_abs_w_m"], 0.0)
        self.assertEqual(m["NC1_hard_frac_max_zero_cliff_inactive"], 0.0)
        self.assertGreater(m["perron_spacing_soft_m"], 250.0)
        self.assertGreater(m["perron_spacing_hard_m"], 280.0)
        self.assertAlmostEqual(m["max_dEr_step_omega350_dt500_m"], 2.10, places=9)

    def test_05_offline_1d_lagrangian_space_mirror_conservation_and_dt(self):
        r_500 = _mirror_1d_lagrangian_space(80, 1500, lith_mode=1, lith_z_mid=30.0, lith_thick=340.0)
        r_250 = _mirror_1d_lagrangian_space(80, 3000, lith_mode=1, lith_z_mid=30.0, lith_thick=340.0)
        r_nc1 = _mirror_1d_lagrangian_space(80, 1500, lith_mode=0)
        r_nc4 = _mirror_1d_lagrangian_space(80, 1500, lith_mode=1, lith_z_mid=-570.0, lith_thick=860.0)
        for tag, res in (("FS-P1", r_500), ("FS-DT", r_250), ("NC-1", r_nc1), ("NC-4", r_nc4)):
            self.assertLess(res["rel_closure_err"], 1e-13, msg=f"{tag} closure err {res['rel_closure_err']}")
            self.assertEqual(res["eta"][0], 0.0)
        # Hard-over-soft sustains higher relief than uniform soft rock
        self.assertGreater(r_500["relief"], r_nc1["relief"])
        # Paired dt/2 drift on macroscopic relief stays well below 10%
        rel_dt = abs(r_250["relief"] - r_500["relief"]) / r_500["relief"]
        self.assertLess(rel_dt, 0.10)

    def test_06_pink_noise_ic_determinism_taper_isotropy_and_firewall_f1(self):
        ics = {}
        for sid, sdef in R.SEED_DEFS.items():
            z1, m1 = R.generate_pink_noise_ic(sid)
            z2, _ = R.generate_pink_noise_ic(sid)
            self.assertTrue(np.array_equal(z1, z2))
            self.assertEqual(m1["n_modes"], 1220)
            self.assertEqual(m1["max_abs_ring_m"], 0.0)
            self.assertLess(abs(m1["mean_int_m"]), 1e-14)
            self.assertAlmostEqual(m1["std_int_m"], 0.75, places=12)
            self.assertAlmostEqual(m1["min_m"], sdef["verified_min_max_m"][0], places=3)
            self.assertAlmostEqual(m1["max_m"], sdef["verified_min_max_m"][1], places=3)
            self.assertAlmostEqual(m1["iso_band"], sdef["verified_iso_band"], places=3)
            self.assertTrue(0.85 <= m1["iso_band"] <= 1.15)
            R.assert_firewall_zero_dem_ic(z1, np.zeros_like(z1), sid)
            ics[sid] = z1
        # Seeds must be distinct
        self.assertFalse(np.array_equal(ics["s_1"], ics["s_2"]))
        self.assertFalse(np.array_equal(ics["s_1"], ics["s_3"]))
        # Firewall F1 refuses any modified / DEM / nonzero-H0 IC
        with self.assertRaises(R.GuardError):
            R.assert_firewall_zero_dem_ic(ics["s_1"] + 0.01, np.zeros_like(ics["s_1"]), "s_1")
        with self.assertRaises(R.GuardError):
            R.assert_firewall_zero_dem_ic(ics["s_1"], np.ones_like(ics["s_1"]), "s_1")
        with self.assertRaises(R.GuardError):
            R.assert_firewall_zero_dem_ic(ics["s_2"], np.zeros_like(ics["s_2"]), "s_1")

    def test_07_r2_adv01_flute_4_8_excess_calibration_and_jensen_guard(self):
        st = R._metrics_and_r2_adv01_selftest()
        self.assertTrue(st["pass"])
        self.assertAlmostEqual(st["flute_k_minus_4"], 1.0443, places=4)
        self.assertAlmostEqual(st["flute_2p5x_fluted"], 5.8709, places=4)
        self.assertGreater(st["flute_2p5x_fluted"], 5.0)
        self.assertLess(st["flute_adversarial_cliff_mesa"], 1.0)
        # Prove R2-ADV-01: wrong mean(ln P_2D) Jensen-inflates synthetic k^-4 by ~exp(gamma) ~ 1.78x
        rng = np.random.default_rng(42)
        h = w = 198
        F = np.fft.fft2(rng.standard_normal((h, w)))
        fx = np.fft.fftfreq(w, d=R.DX)[None, :]
        fy = np.fft.fftfreq(h, d=R.DX)[:, None]
        fr = np.hypot(fx, fy)
        with np.errstate(divide="ignore"):
            amp = np.where(fr > 0.0, fr ** (-2.0), 0.0)
        z_k4 = np.fft.ifft2(F * amp).real
        z_det = R.plane_detrend(z_k4)
        P = np.abs(np.fft.fft2(z_det * np.outer(np.hanning(h), np.hanning(w)))) ** 2
        ang = np.degrees(np.arctan2(fy, fx)) % 180.0
        off = np.abs(((ang + 22.5) % 45.0) - 22.5) > 5.0
        k = 2.0 * math.pi * fr
        ref = off & (fr >= 1.0 / 1000.0) & (fr <= 1.0 / 200.0)
        edges = np.linspace(math.log(2.0 * math.pi / 1000.0), math.log(2.0 * math.pi / 200.0), 13)
        lk = np.log(k[ref])
        Pr = P[ref]
        bx, by_wrong = [], []
        for b in range(12):
            sel = (lk >= edges[b]) & (lk < edges[b + 1] if b < 11 else lk <= edges[b + 1])
            bx.append(float(np.mean(lk[sel])))
            by_wrong.append(float(np.mean(np.log(Pr[sel]))))  # wrong Jensen-biased aggregation
        sl_w, c0_w = np.polyfit(bx, by_wrong, 1)
        fm = off & (fr > 1.0 / 200.0) & (fr <= 1.0 / 100.0)
        wrong_excess = float(np.sum(P[fm]) / np.sum(np.exp(c0_w + sl_w * np.log(k[fm]))))
        self.assertGreater(wrong_excess, 1.70)
        self.assertLess(abs(st["flute_k_minus_4"] - 1.0443), 1e-4)

    def test_08_adv03_unit_consistent_steep_slope_guard(self):
        # Construct an interior step with face slope = 1.40 (between S_crit=1.25 and S_cliff=1.55)
        cfg_p1 = R.build_arm_cfg(R.ARMS[0])
        cfg_nc1 = R.build_arm_cfg(R.ARMS[3])
        eta = np.zeros((R.NY, R.NX), dtype=np.float64)
        eta[100, 100] = 1.40 * R.DX  # 35.0 m spike -> 4 cardinal faces with slope 1.40
        H0 = np.zeros((R.NY, R.NX), dtype=np.float64)
        hf_hard = np.ones((R.NY, R.NX), dtype=np.float64)
        hf_soft = np.zeros((R.NY, R.NX), dtype=np.float64)
        # On bare hard caprock with cliff_diff_enable=1: S_c_face = 1.55 > 1.40 -> 0 violations!
        g_hard = R.compute_steep_slope_guard(eta, H0, hf_hard, cfg_p1)
        self.assertEqual(g_hard["n_4nb_gt_Sc_eff"], 0)
        self.assertGreater(g_hard["n_4nb_gt_1p25"], 0)
        self.assertEqual(g_hard["n_4nb_gt_1p55"], 0)
        # On uniform NC-1 (hard_frac=0) or soft rock: S_c_face = 1.25 < 1.40 -> violations detected!
        g_soft = R.compute_steep_slope_guard(eta, H0, hf_soft, cfg_nc1)
        self.assertGreater(g_soft["n_4nb_gt_Sc_eff"], 0)
        self.assertEqual(g_soft["cell_Sc_max_interior"], 1.25)

    def test_09_r2_adv02_offlip_r2_adv03_xband_and_g6_zero_dead_zone(self):
        # Verify BOTH G6_nc4 branches (n_crossings >= 1 AND n_crossings == 0) cleanly!
        recs_ge1 = _make_supported_arm_records()
        ev1 = R.evaluate_protocol_flat_strata_v1(recs_ge1)
        self.assertEqual(ev1["verdict"], "SUPPORTED")
        self.assertEqual(ev1["branch_id"], "SUPPORTED_FLAT_STRATA_V1")
        self.assertEqual(
            ev1["gates"]["G6_polarity_and_nc4"]["G6_nc4"]["zero_dead_zone_branch_used"],
            "n_crossings_ge_1_R_ksn_up_dn",
        )
        # Confirm R2-ADV-02 off-lip companion & R2-ADV-03 companions are logged
        self.assertIsNotNone(ev1["gates"]["G4_contact_ksn_and_nc1"]["G4_primary"]["FS-P1"]["R_ksn_offlip_companion_R2_ADV_02"])
        self.assertIsNotNone(ev1["gates"]["G3_xband_slope_and_nc1"]["G3_nc1"]["R_slope_xband_NC1_ridge_trimmed_companion_R2_ADV_03"])
        self.assertIsNotNone(ev1["gates"]["G3_xband_slope_and_nc1"]["G3_nc1"]["R_slope_xband_NC3_uniform_U_companion_R2_ADV_03"])

        # Now set NC-4 n_qualifying_trunk_crossings == 0 (stripped-channel exhumed hard core branch!)
        recs_eq0 = _make_supported_arm_records()
        nc4 = [r for r in recs_eq0 if r["arm_id"] == "NC-4"][0]
        nc4["trunks"]["n_qualifying_trunk_crossings"] = 0
        nc4["trunks"]["R_ksn_contact"] = None
        nc4["ksn_contact_step_ratio"] = None
        nc4["stratigraphy"]["hard_frac_channels_A010"] = 0.88  # vs FS-P1 0.28 -> diff +0.60 >= +0.30
        nc4["trunks"]["ksn_lower_half_trunks_med"] = 180.0     # vs FS-P1 70.0 -> ratio 2.57 >= 1.50
        ev0 = R.evaluate_protocol_flat_strata_v1(recs_eq0)
        self.assertEqual(ev0["verdict"], "SUPPORTED")
        self.assertEqual(
            ev0["gates"]["G6_polarity_and_nc4"]["G6_nc4"]["zero_dead_zone_branch_used"],
            "n_crossings_eq_0_exhumed_hard_core",
        )
        # Verify failure if exhumed hard core fails ksn_lower ratio < 1.50
        nc4["trunks"]["ksn_lower_half_trunks_med"] = 90.0  # ratio 1.29 < 1.50
        ev0_fail = R.evaluate_protocol_flat_strata_v1(recs_eq0)
        self.assertFalse(ev0_fail["subgates"]["G6_nc4"])
        self.assertEqual(ev0_fail["branch_id"], "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION")

    def test_10_exhaustive_8192_mece_and_all_5_verdict_branches(self):
        mece = R._mece_8192_exhaustive_check()
        self.assertTrue(mece["pass"])
        self.assertEqual(mece["total_states"], 8192)
        self.assertEqual(mece["branch_counts"], {
            "ABORT_NUMERICAL_INVALIDITY": 4096,
            "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION": 4032,
            "FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL": 62,
            "FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY": 1,
            "SUPPORTED_FLAT_STRATA_V1": 1,
        })
        # Branch 5: SUPPORTED_FLAT_STRATA_V1
        r_ok = _make_supported_arm_records()
        ev = R.evaluate_protocol_flat_strata_v1(r_ok)
        self.assertEqual(ev["branch_id"], "SUPPORTED_FLAT_STRATA_V1")
        self.assertEqual(ev["verdict"], "SUPPORTED")

        # Branch 1: ABORT_NUMERICAL_INVALIDITY (G1 fails on closure > 1e-11)
        r_b1 = _make_supported_arm_records()
        r_b1[0]["solid_pore_closure"]["rel_closure_err"] = 5.0e-11
        ev1 = R.evaluate_protocol_flat_strata_v1(r_b1)
        self.assertEqual(ev1["branch_id"], "ABORT_NUMERICAL_INVALIDITY")
        self.assertEqual(ev1["verdict"], "ABORTED_INVALID")

        # Branch 2: FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION (NC-1 spurious slope > 1.10)
        r_b2 = _make_supported_arm_records()
        [r for r in r_b2 if r["arm_id"] == "NC-1"][0]["slope_xband"]["R_slope_xband"] = 1.18
        ev2 = R.evaluate_protocol_flat_strata_v1(r_b2)
        self.assertEqual(ev2["branch_id"], "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION")
        self.assertEqual(ev2["verdict"], "FALSIFIED")

        # Branch 3: FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL (FS-P1 relief < 200 m)
        r_b3 = _make_supported_arm_records()
        r_b3[0]["relief"]["relief_max_min_m"] = 150.0
        ev3 = R.evaluate_protocol_flat_strata_v1(r_b3)
        self.assertEqual(ev3["branch_id"], "FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL")
        self.assertEqual(ev3["verdict"], "FALSIFIED")

        # Branch 4: FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY (FS-DT relief drift >= 10%)
        r_b4 = _make_supported_arm_records()
        [r for r in r_b4 if r["arm_id"] == "FS-DT"][0]["relief"]["relief_max_min_m"] = 450.0
        ev4 = R.evaluate_protocol_flat_strata_v1(r_b4)
        self.assertEqual(ev4["branch_id"], "FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY")
        self.assertEqual(ev4["verdict"], "FALSIFIED")

    def test_11_firewall_f1_to_f5_ast_and_70col_csv_schema(self):
        fw = R.check_firewall_and_ast(HERE / R.RUNNER_NAME)
        self.assertTrue(fw["pass"], msg=f"Firewall/AST failed: {fw}")
        self.assertEqual(fw["csv_col_count"], 70)
        self.assertEqual(fw["forbidden_csv_cols"], [])
        self.assertEqual(fw["predecessor_imports"], [])
        self.assertEqual(fw["dynamic_imports"], [])
        self.assertEqual(fw["np_load_calls"], [])
        self.assertTrue(fw["single_cdll_in_spawned_child_only"])
        self.assertEqual(
            R.BANNER,
            "TARGET-INDEPENDENT SYNTHETIC FORWARD RUN FROM NEAR-FLAT LAYERED STRATA "
            "(PROTOCOL_FLAT_STRATA_V1) \u2014 NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION",
        )

    def test_12_review_manifest_budget_and_spawned_fake_child_guards(self):
        gs = R.guard_selftest(ROOT)
        for k, v in gs.items():
            self.assertTrue(v, msg=f"guard_selftest[{k}] failed")
        self.assertGreaterEqual(len(R.PRIOR_VERDICT_LINES), 15)

        # Spawned fake child success & timeout test (0 dylibs loaded)
        r0, _ = R.generate_pink_noise_ic("s_1")
        h0 = np.zeros_like(r0)
        cfgv = R.build_arm_cfg(R.ARMS[0])
        res_ok = R.run_solver_in_child(ROOT, cfgv, r0, h0, timeout_s=10.0, target=fake_child_ok)
        self.assertFalse(res_ok["timeout"])
        self.assertEqual(res_ok["rc"], 0)
        self.assertIsNone(res_ok["error"])
        self.assertEqual(res_ok["eta"].size, R.NX * R.NY)
        self.assertEqual(res_ok["R"].size, R.NX * R.NY)
        self.assertEqual(res_ok["H"].size, R.NX * R.NY)

        res_to = R.run_solver_in_child(ROOT, cfgv, r0, h0, timeout_s=0.4, target=fake_child_sleep)
        self.assertTrue(res_to["timeout"])

    def test_13_design_md_parity_with_frozen_spec_r2_adv04(self):
        md_p = HERE / R.DESIGN_NAME
        self.assertTrue(md_p.is_file())
        sz = md_p.stat().st_size
        self.assertLessEqual(sz, 32768, msg=f"DESIGN.md exceeds 32 KiB: {sz} B")
        md = md_p.read_text(encoding="utf-8")
        spec = R.strict_json_load(HERE / R.SPEC_NAME)
        fd = spec["frozen_design"]

        # Exact banner & governance tokens
        self.assertIn(R.BANNER, md)
        self.assertIn(R.CLEAR_VERDICT_LINE, md)
        self.assertIn(R.HOLD_VERDICT_LINE, md)
        self.assertIn("221", md)
        # Zero stale R2-ADV-04 typo
        self.assertNotIn("0.602", md)
        # All 8 arm IDs, roles, seeds, PCG caps, and diff keys present
        for arm in fd["arms"]:
            self.assertIn(arm["arm_id"], md)
            self.assertIn(arm["arm_role"], md)
            self.assertIn(arm["seed_id"], md)
            self.assertIn(arm["lith_order"], md)
        # All 3 cryptographic seeds present
        for sid, sdef in fd["pink_noise_ic"]["seeds"].items():
            self.assertIn(sdef["seed_uint32_hex"], md)
            self.assertIn(str(sdef["seed_uint32"]), md)
        # All 5 exact MECE branch IDs present
        for bid in fd["mece_verdict_branches"]:
            self.assertIn(bid, md)
        # All 70 CSV column names present verbatim
        for col in fd["protocol_firewall"]["dedicated_csv_columns"]:
            self.assertIn(col, md)
        # All 4 R2 advisories documented
        for adv in ("R2-ADV-01", "R2-ADV-02", "R2-ADV-03", "R2-ADV-04"):
            self.assertIn(adv, md)

    def test_14_isolated_tmp_fake_solver_execute_and_render_smoke(self):
        tmp = Path(tempfile.mkdtemp(prefix="cp110b_unit_smoke_"))
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                summary = R.execute_arms(tmp, ROOT, solver=_make_fake_solver_for_smoke())
            # Filter to UserWarnings from our plotting code (ignore matplotlib font-cache info if any)
            legend_warns = [w for w in caught if "No artists with labels" in str(w.message)]
            self.assertEqual(legend_warns, [], msg=f"Unexpected legend warnings: {legend_warns}")

            res_dir = tmp / "results"
            self.assertTrue(res_dir.is_dir())
            self.assertEqual(summary["solver_calls_used"], 8)
            self.assertLessEqual(summary["results_bytes"], R.CAPS["results_storage_bytes"])
            # All 8 arms passed G1 hard numerical validity cleanly!
            self.assertTrue(summary["protocol_evaluation"]["subgates"]["G1"],
                            msg=f"G1 details: {summary['protocol_evaluation']['gates']['G1_hard_numerical_validity']}")

            # Verify all 8 .npz files (float64 eta, R, H, zeta, w_cum) & 8 6-panel plates <= 3.5 MiB
            for arm in R.ARMS:
                stem = "cp110b_arm%02d_%s" % (arm["trial_index"], arm["arm_id"])
                npz_p = res_dir / (stem + "_terminal_eta_H.npz")
                png_p = res_dir / (stem + "_plate.png")
                self.assertTrue(npz_p.is_file())
                self.assertTrue(png_p.is_file())
                self.assertLessEqual(png_p.stat().st_size, R.CAPS["png_bytes_each"])
                self.assertEqual(stat.S_IMODE(npz_p.stat().st_mode), 0o644)
                self.assertEqual(stat.S_IMODE(png_p.stat().st_mode), 0o644)
                with np.load(npz_p, allow_pickle=False) as z:
                    self.assertEqual(sorted(z.files), ["H", "R", "eta", "w_cum", "zeta"])
                    for k in z.files:
                        self.assertEqual(z[k].shape, (R.NY, R.NX))
                        self.assertEqual(z[k].dtype, np.float64)
                        self.assertTrue(np.all(np.isfinite(z[k])))

            # Verify suite summary PNG <= 3.5 MiB
            spng = res_dir / R.SUITE_SUMMARY_PNG_NAME
            self.assertTrue(spng.is_file())
            self.assertLessEqual(spng.stat().st_size, R.CAPS["png_bytes_each"])
            self.assertEqual(stat.S_IMODE(spng.stat().st_mode), 0o644)

            # Verify 70-col dedicated CSV ledger (8 rows, ZERO rmse_*/f1_* columns)
            csv_p = res_dir / R.LEDGER_CSV_NAME
            with open(csv_p, "r", newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], R.FLAT_STRATA_CSV_COLS)
            self.assertEqual(len(rows[0]), 70)
            self.assertEqual(len(rows), 9)  # header + 8 arms
            for c in rows[0]:
                self.assertFalse(R.FORBIDDEN_KEY_RE.search(c), msg=f"Forbidden CSV col: {c}")

            # Verify failures CSV is header-only (0 failures!)
            fcsv = res_dir / R.FAILURES_CSV_NAME
            with open(fcsv, "r", newline="", encoding="utf-8") as f:
                frows = list(csv.reader(f))
            self.assertEqual(frows, [R.FAIL_COLS])

            # Verify strict JSON run summary & zero privacy hits
            sjson = res_dir / R.SUMMARY_JSON_NAME
            parsed = R.strict_json_load(sjson)
            self.assertEqual(parsed["banner"], R.BANNER)
            self.assertEqual(len(parsed["arms"]), 8)
            self.assertEqual(R.privacy_scan([csv_p, fcsv, sjson]), [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_15_readiness_check_all_12_gates_pass_and_package_hygiene(self):
        rep = R.readiness_check(HERE, ROOT)
        self.assertFalse(rep["dylib_loaded"])
        self.assertEqual(rep["verdict"], "READY_FOR_INDEPENDENT_REVIEW",
                         msg=f"Failed gates: {[k for k, v in rep['gates'].items() if not v]}")
        self.assertEqual(rep["n_gates_passed"], 12)
        self.assertEqual(rep["n_gates_total"], 12)
        # Verify strictly ONLY the 5 package files exist, all 0o644, results/ absent, 0 .npz, 0 __pycache__
        entries = sorted(p.name for p in HERE.iterdir())
        self.assertEqual(entries, sorted(R.PACKAGE_FILES + [R.MANIFEST_NAME]))
        for fn in entries:
            fp = HERE / fn
            self.assertTrue(fp.is_file() and not fp.is_symlink())
            self.assertEqual(stat.S_IMODE(fp.stat().st_mode), 0o644, msg=f"{fn} mode != 0o644")


if __name__ == "__main__":
    unittest.main()
