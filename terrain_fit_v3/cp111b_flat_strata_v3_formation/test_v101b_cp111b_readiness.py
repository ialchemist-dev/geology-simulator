#!/usr/bin/env python3
"""Offline readiness unit tests for CP111 / ATT-111-B (execution label ATT-111-C):
Target-Independent Synthetic Flat-Strata Formation Protocol V3 (PROTOCOL_FLAT_STRATA_V3, FIX-D / A3).

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v test_v101b_cp111b_readiness.py

ZERO .dylib loads: ctypes.CDLL, ctypes.PyDLL, ctypes.cdll.LoadLibrary,
ctypes.LibraryLoader.LoadLibrary, and _ctypes.dlopen are hard-blocked for the entire process.
All write/render tests execute in temporary directories that are unconditionally cleaned up.
Imports ONLY the CP111B runner (never any predecessor runner).
"""

import csv
import ctypes
import json
import math
import os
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
import run_v101b_cp111b_flat_strata_v3 as R  # noqa: E402  (CP111B runner only)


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
    """Construct clean synthetic 11-arm records satisfying ALL 13 subgates (G1..G7)
    including exact C_4 NC-3 antithetic orbit + <=0.02 equivariance -> SUPPORTED_FLAT_STRATA_V3."""
    recs = []
    # Base NC-3_0 asymmetric capture that cancels identically across the C_4 orbit:
    f0 = [0.42, 0.23, 0.14, 0.21]  # W, S, E, N (sum = 1.0)
    mu0 = (0.13, -0.06)            # (mu_x, mu_y)
    for arm in R.ARMS:
        aid = arm["arm_id"]
        is_nc2 = (aid == "NC-2")
        is_nc1 = (aid == "NC-1")
        is_nc3 = aid.startswith("NC-3_")
        is_nc4 = (aid == "NC-4")
        is_dt = (aid == "FS-DT")
        rk = arm["c4_rot_k"]
        seed_jitter = {"FS-P1": 1.00, "FS-P2": 1.02, "FS-P3": 0.98, "FS-DT": 1.015}.get(aid, 1.0)

        if is_nc3:
            f_vec = [f0[(j - rk) % 4] for j in range(4)]
            if rk == 0:
                mx, my = mu0
            elif rk == 1:
                mx, my = -mu0[1], mu0[0]
            elif rk == 2:
                mx, my = -mu0[0], -mu0[1]
            else:
                mx, my = mu0[1], -mu0[0]
            fW, fS, fE, fN = f_vec
        elif is_nc2:
            mx, my = 0.0, 0.0
            fW, fS, fE, fN = 0.25, 0.25, 0.25, 0.25
        else:
            mx, my = 0.72 * seed_jitter, 0.02
            fW, fS, fE, fN = 0.61, 0.14, 0.11, 0.14

        rec = {
            "arm_num": arm["arm_num"],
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
                "max_H_final": 6.5 if not is_nc2 else 0.0,
                "total_diff_substeps": 140000 if not is_dt else 260000,
                "total_rock_eroded_m3": 1.5e8 if not is_nc2 else 0.0,
            },
            "solid_pore_closure": {"complete_diag_budget": True, "rel_closure_err": 1.0e-15},
            "diffusion_substeps_audit": {
                "n_steps": arm["n_steps"],
                "total_diff_substeps": 140000 if not is_dt else 260000,
                "pcg_iter_cap": arm["pcg_iter_cap"],
                "pcg_warn_half_cap": arm["pcg_warn_half_cap"],
                "frac_of_cap": 0.036,
                "strict_lt_cap": True,
                "warning_ge_50pct": False,
            },
            "steep_slope_guard": {"n_4nb_gt_Sc_eff": 0, "n_4nb_gt_1p25": 5 if not is_nc1 else 0},
            "relief": {
                "relief_max_min_m": 1.6 if is_nc2 else (440.0 if is_nc1 else 486.0 * seed_jitter),
                "initial_relief_m": 5.5712,
                "hypsometric_integral": 0.50 if is_nc2 else (0.51 if is_nc1 else (0.55 if is_nc4 else 0.64 * seed_jitter)),
                "mean_rock_eroded_m": 0.40 if is_nc2 else 160.0,
            },
            "stratigraphy": {
                "hard_exposed_frac": 0.0 if is_nc1 else (1.0 if is_nc2 else (0.58 if is_nc4 else 0.46)),
                "soft_exposed_frac": 1.0 if is_nc1 else (0.0 if is_nc2 else (0.39 if is_nc4 else 0.51)),
                "Delta_hf_rc_exposure_polarity": 0.0 if (is_nc1 or is_nc2) else (-0.80 if is_nc4 else 0.47),
                "hard_frac_channels_A010": 0.0 if is_nc1 else (0.86 if is_nc4 else 0.36),
            },
            "slope_xband": {
                "R_slope_xband": None if is_nc2 else (0.78 if is_nc1 else (1.58 if is_nc3 else 1.66 * seed_jitter)),
            },
            "slope_xband_NC1_ridge_trimmed_companion": 0.80 if is_nc1 else None,
            "trunks": {
                "n_qualifying_trunk_crossings": 0 if is_nc2 else (0 if is_nc4 else 5),
                "R_ksn_contact": None if (is_nc2 or is_nc4) else (0.96 if is_nc1 else 2.01 * seed_jitter),
                "R_ksn_contact_5trunk_mean_companion": None if (is_nc2 or is_nc4) else (0.97 if is_nc1 else 2.03 * seed_jitter),
                "R_ksn_offlip_companion": None if (is_nc2 or is_nc4) else (0.92 if is_nc1 else 0.85 * seed_jitter),
                "knickzone_contact_offset_m": None if (is_nc2 or is_nc4) else (25.0 if not is_nc1 else 90.0),
                "ksn_lower_half_trunks_med": 208.0 if is_nc4 else 95.0,
                "ksn_soft_trunks_med": 100.0,
            },
            "ksn_contact_step_ratio": None if (is_nc2 or is_nc4) else (0.96 if is_nc1 else 2.01 * seed_jitter),
            "ksn_soft_bg_med": None if is_nc2 else 100.0,
            "drainage": {
                "Dd_km_per_km2": 0.0 if is_nc2 else 1.55 * seed_jitter,
                "hack_h": None if is_nc2 else 0.55,
            },
            "tilt": {
                "mu_tilt": mx,
                "mu_x": mx,
                "mu_y": my,
                "f_exit_W": fW,
                "f_exit_S": fS,
                "f_exit_E": fE,
                "f_exit_N": fN,
            },
            "hygiene": {
                "E_grid_iso": None if is_nc2 else (1.28 if is_nc3 else 1.12),
                "flute_4_8_excess": None if is_nc2 else 0.56,
                "psd_beta_2d_200_1000": None if is_nc2 else 2.85,
            },
        }
        recs.append(rec)
    return recs


def _make_fake_solver_for_smoke():
    """Fast, physically smooth, strictly C_4-equivariant (on zero-tilt arms) fake solver (0 dylibs)
    producing 200x200 FIX-D (eta, R, H) with exact solid+pore closure and ZERO G1 violations."""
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
    edge_ramp = np.clip(d_any / 420.0, 0.0, 1.0)

    def solver(cfgv, R0, H0, timeout_s):
        w_cum = R.compute_w_cum(cfgv, frac=1.0)
        mech_id = int(cfgv["mech_id"])
        lith_mode = int(cfgv["lith_mode"])
        r_asym = float(cfgv["range_asym"])
        z_mid = float(cfgv["lith_z_mid"])
        n_steps = int(cfgv["n_steps"])
        dt_scale = 1.003 if n_steps == 8000 else 1.0

        # Strictly C_4-equivariant smooth perturbation derived directly from R0
        sn = ndimage.gaussian_filter(R0, sigma=4.0)
        sn = sn / max(1e-9, float(np.std(sn[intr])))

        if mech_id == 0:
            eta = ndimage.gaussian_filter(R0, sigma=3.0)
            eta[~intr] = 0.0
            H_arr = np.zeros_like(eta)
            R_arr = eta.copy()
        elif abs(r_asym) < 1e-9:
            u = np.clip(d_any / 1950.0, 0.0, 1.0)
            z_c = w_cum - 100.0
            u_c = 0.50 + 0.08 * np.tanh(sn)
            soft_p = np.maximum(0.0, z_c * np.clip(u / np.maximum(u_c, 0.15), 0.0, 1.0) ** 0.60)
            t_s = 0.5 * (1.0 + np.tanh((u - u_c) / 0.07))
            hard_p = z_c + 92.0 * (0.30 + 0.70 * np.clip((u - u_c) / (1.0 - u_c + 1e-6), 0.0, 1.0) ** 0.48)
            R_arr = ((1.0 - t_s) * soft_p + t_s * hard_p) * edge_ramp + 6.0 * sn * edge_ramp
            H_arr = np.clip(2.4 * np.exp(-((u - 0.30) / 0.10) ** 2), 0.0, 5.0) * edge_ramp
            R_arr[~intr] = 0.0
            H_arr[~intr] = 0.0
            eta = R_arr + H_arr
        else:
            y_tr = np.minimum(np.abs(y_m - 1250.0), np.minimum(np.abs(y_m - 2500.0), np.abs(y_m - 3750.0)))
            d_west_ch = 0.52 * dW + 0.45 * y_tr
            d_other = np.minimum(dE * 1.55, np.minimum(dS * 1.35, dN * 1.35))
            d_eff = np.minimum(d_west_ch, d_other)
            u = np.clip(d_eff / 2150.0, 0.0, 1.0)
            if lith_mode == 0:
                R_arr = w_cum * (u ** 0.58) * 0.82 * edge_ramp + 2.0 * sn * edge_ramp
                H_arr = np.clip(1.6 * np.exp(-((u - 0.18) / 0.12) ** 2), 0.0, 3.0) * edge_ramp
            elif z_mid > 0.0:
                z_c = w_cum - 100.0
                u_c = 0.52 + 0.02 * sn
                soft_p = np.maximum(0.0, z_c * np.clip(u / np.maximum(u_c, 0.15), 0.0, 1.0) ** 0.60)
                t_s = 0.5 * (1.0 + np.tanh((u - u_c) / 0.07))
                hard_p = z_c + 95.0 * (0.30 + 0.70 * np.clip((u - u_c) / (1.0 - u_c + 1e-6), 0.0, 1.0) ** 0.48)
                R_arr = ((1.0 - t_s) * soft_p + t_s * hard_p) * edge_ramp * dt_scale + 1.8 * sn * edge_ramp
                H_arr = np.clip(2.4 * np.exp(-((u - 0.30) / 0.10) ** 2), 0.0, 5.0) * edge_ramp
            else:
                z_c = w_cum - 100.0
                u_c = 0.62 + 0.02 * sn
                hard_g = np.maximum(0.0, z_c * np.clip(u / np.maximum(u_c, 0.2), 0.0, 1.0) ** 0.84)
                t_s = 0.5 * (1.0 + np.tanh((u - u_c) / 0.08))
                soft_c = z_c + 50.0 * np.clip((u - u_c) / (1.0 - u_c + 1e-6), 0.0, 1.0) ** 0.42
                R_arr = ((1.0 - t_s) * hard_g + t_s * soft_c) * edge_ramp + 1.8 * sn * edge_ramp
                H_arr = np.clip(1.5 * np.exp(-((u - 0.52) / 0.12) ** 2), 0.0, 3.5) * edge_ramp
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
            "max_slope_final": 0.90,
            "mean_H_final": float(np.mean(H_arr)),
            "max_H_final": float(np.max(H_arr)),
            "snapshots_written": 0,
            "total_diff_substeps": 90000 if n_steps == 4000 else 180000,
            "ok": 1,
        }
        return {
            "rc": 0, "diag": diag, "eta": eta.ravel(), "R": R_arr.ravel(), "H": H_arr.ravel(),
            "load_wall_s": 0.0, "call_wall_s": 0.05, "child_wall_s": 0.05, "timeout": False, "error": None,
        }

    return solver


def _mirror_1d_lagrangian_space_fixd(n_cells, n_steps, lith_mode=1, lith_z_mid=50.0, lith_thick=300.0,
                                     lith_trans_w=25.0, range_asym=0.6, duration_yr=1000000.0, W_tot=400.0,
                                     K_base=1.2e-5, K_s=3.6e-5, lith_K_ratio=0.15,
                                     phi=0.3, F_f=0.2, V_set=0.5, H_star=0.5):
    """Pure-Python 1D coupled Lagrangian SPACE mirror parameterized with exact FIX-D (A3)
    constants (w=25 m, dt=250/125 yr, 0 dylibs) verifying exact solid+pore closure & dt stability."""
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
    tect_tot = [0.0 if i == 0 else W_tot * (1.0 + range_asym * (2.0 * (i / float(n_cells - 1)) - 1.0) * 0.5) for i in range(n_cells)]
    Q = [max(dA, (n_cells - i) ** 1.65 * dA * 2.5) for i in range(n_cells)]
    Qm = [math.sqrt(q) for q in Q]
    f_trap = [(V_set * dA) / (q + V_set * dA) for q in Q]

    M_init = sum((R_arr[i] + one_m_phi * H_arr[i]) * dA for i in range(n_cells))
    tot_tect = tot_rock = tot_fines = tot_fluv_out = 0.0
    z_lo = lith_z_mid - 0.5 * lith_thick
    z_hi = lith_z_mid + 0.5 * lith_thick
    inv_w = 1.0 / float(lith_trans_w)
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
        K_r_arr = [K_base] * n_cells
        if lith_mode == 1:
            for i in range(n_cells):
                zeta = R_arr[i] - w_prev[i]
                m1 = 0.5 * (math.tanh((zeta - z_lo) * inv_w) - math.tanh((zeta - z_hi) * inv_w))
                K_r_arr[i] = K_base * math.exp(m1 * log_r1)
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
            dH_ent = min(H_arr[i] + dH_dep, K_s * Qm[i] * S_i * (1.0 - th) * dt * inv_one_m_phi)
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


class TestCP111BReadiness(unittest.TestCase):

    def test_01_all_278_upstream_pins_match_and_unique(self):
        res = R.verify_all_upstream_pins(ROOT)
        self.assertTrue(res["pass"])
        self.assertEqual(res["groups_verified"], 20)
        self.assertEqual(res["total_unique_files"], 278)
        self.assertEqual(res["total_bytes"], 109740079)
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
            R.UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110d_readiness_review"]["sha256"],
            "04880ea62bfb0dfbd86b3e113d187abc4059028fa2e3158cc9e803703a3e8e36",
        )
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110e_outcome_audit"]["sha256"],
            "09fdf3a09c244378e07838e328899314790bfcf56b350884474a7295709a4f9b",
        )
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110e_trend_csv"]["sha256"],
            "d8de7e7080285a0092c8984a83a58d9a38831351e156a3ddaea62e68ee527758",
        )
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["cp111a_design_pins"]["cp111a_design_and_physics_memo"]["sha256"],
            "083524a4f314d8dd6f93ff226b50c7d9d8adec687ea4561a8b79d23f7212dd5a",
        )

    def test_02_abi_90field_simconfig_and_60_cpp_checks(self):
        abi = R.abi_check(ROOT)
        self.assertTrue(abi["pass"])
        self.assertEqual(abi["SimConfig"]["n_fields_cpp"], 90)
        self.assertEqual(abi["SimConfig"]["ctypes_sizeof"], 728)
        self.assertEqual(abi["SimDiagnostics"]["n_fields_cpp"], 14)
        self.assertEqual(abi["SimDiagnostics"]["ctypes_sizeof"], 104)
        self.assertTrue(abi["run_space_lem_signature_match"])

        cpp_p = ROOT / R.UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"]
        chk = R.verify_cpp_flat_strata_equations(cpp_p)
        self.assertTrue(chk["pass"], msg=f"Failed C++ checks: {[k for k, v in chk.items() if v is False]}")
        self.assertEqual(chk["n_checks"], 60)

    def test_03_zero_gate_weakening_v1_v2_lock_and_strict_3knob_fixd_diff(self):
        spec_b = R.strict_json_load(ROOT / R.UPSTREAM_PIN_GROUPS["cp110bc_pins"]["att110b_spec"]["path"])
        spec_d = R.strict_json_load(ROOT / R.UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110d_spec"]["path"])
        spec_v3 = R.strict_json_load(HERE / R.SPEC_NAME)
        self.assertEqual(R.GATE_THRESHOLDS, spec_b["frozen_design"]["gate_thresholds"])
        self.assertEqual(R.GATE_THRESHOLDS, spec_d["frozen_design"]["gate_thresholds"])
        self.assertEqual(spec_v3["frozen_design"]["gate_thresholds"], spec_d["frozen_design"]["gate_thresholds"])

        lock = R.check_v1_v2_threshold_lock_and_fixd_diff(ROOT)
        self.assertTrue(lock["pass"], msg=f"V1/V2 lock or FIX-D 3-knob diff failed: {lock}")
        self.assertTrue(lock["att110e_outcome_certified"])
        self.assertTrue(lock["v1_13subgate_thresholds_exact_lock"])
        self.assertTrue(lock["v2_13subgate_thresholds_exact_lock"])
        self.assertTrue(lock["csv_70_cols_match_v1_v2"])
        self.assertTrue(lock["att110e_16row_baseline_csv_ok"])
        self.assertTrue(lock["mece_5branch_isomorphism_ok"])
        self.assertEqual(len(R.ARMS), 11)
        for arm in R.ARMS:
            aid = arm["arm_id"]
            ad = lock["arm_3knob_diff_audit"][aid]
            self.assertTrue(ad["pass"], msg=f"Arm {aid} failed 3-knob diff audit: {ad}")
            self.assertEqual(ad["changed_fields_vs_att110d"], ["D_hill", "lith_trans_w", "n_steps"])
            self.assertEqual(ad["unchanged_field_count"], 87)
            cfg = R.build_arm_cfg(arm)
            self.assertEqual(cfg["lith_trans_w"], 25.0)
            self.assertEqual(cfg["D_hill"], 0.04)
            self.assertEqual(cfg["cliff_D_gamma"], 0.25)
            if aid == "FS-DT":
                self.assertEqual(cfg["n_steps"], 8000)
                self.assertEqual(arm["dt_yr"], 125.0)
                self.assertEqual(arm["pcg_iter_cap"], 7680000)
            else:
                self.assertEqual(cfg["n_steps"], 4000)
                self.assertEqual(arm["dt_yr"], 250.0)
                self.assertEqual(arm["pcg_iter_cap"], 3840000)

    def test_04_mech6_lith1_w25_d040_and_c4_invariance_math(self):
        m = R.verify_mech6_and_lith1_math()
        self.assertTrue(m["pass"])
        self.assertAlmostEqual(m["mean_w_tilted_m"], 400.0, places=12)
        self.assertEqual(m["abs_mean_uplift_diff_m"], 0.0)
        self.assertEqual(m["w_nc3_c4_invariance_max_err_m"], 0.0)
        self.assertAlmostEqual(m["lith_trans_w_m"], 25.0, places=12)
        self.assertAlmostEqual(m["lith_5_95_span_m"], 73.610974, places=5)
        self.assertAlmostEqual(m["D_soft_m2_yr"], 0.04, places=12)
        self.assertAlmostEqual(m["D_hard_m2_yr"], 0.01, places=12)
        self.assertAlmostEqual(m["perron_spacing_soft_cells"], 14.510395, places=4)
        self.assertAlmostEqual(m["perron_spacing_hard_cells"], 18.732839, places=4)
        self.assertAlmostEqual(m["A_imp_max_dt250_6km2"], 1.259738, places=4)
        self.assertAlmostEqual(m["space_ksn_eq_ratio_hard_over_soft"], 6.0, places=12)

    def test_05_offline_1d_lagrangian_space_fixd_mirror_conservation_and_dt(self):
        r_250 = _mirror_1d_lagrangian_space_fixd(80, 4000, lith_mode=1, lith_z_mid=50.0, lith_thick=300.0, lith_trans_w=25.0)
        r_125 = _mirror_1d_lagrangian_space_fixd(80, 8000, lith_mode=1, lith_z_mid=50.0, lith_thick=300.0, lith_trans_w=25.0)
        r_nc1 = _mirror_1d_lagrangian_space_fixd(80, 4000, lith_mode=0)
        r_nc4 = _mirror_1d_lagrangian_space_fixd(80, 4000, lith_mode=1, lith_z_mid=-550.0, lith_thick=900.0, lith_trans_w=25.0)
        for tag, res in (("FS-P1", r_250), ("FS-DT", r_125), ("NC-1", r_nc1), ("NC-4", r_nc4)):
            self.assertLess(res["rel_closure_err"], 1e-13, msg=f"{tag} closure err {res['rel_closure_err']}")
            self.assertEqual(res["eta"][0], 0.0)
        self.assertGreater(r_250["relief"], r_nc1["relief"])
        rel_dt = abs(r_125["relief"] - r_250["relief"]) / r_250["relief"]
        self.assertLess(rel_dt, 0.05)

    def test_06_pink_noise_ic_c4_orbit_hashes_and_firewall_f1(self):
        # Verify locked s_1..s_3 AND exact C_4 orbit R^0..R^3(s_1) SHA-256 bit-exact matches!
        for sid, sdef in R.SEED_DEFS.items():
            z1, m1 = R.generate_pink_noise_ic(sid)
            self.assertEqual(m1["sha256"], sdef["verified_sha256"])
            self.assertEqual(m1["max_abs_ring_m"], 0.0)
            self.assertAlmostEqual(m1["std_int_m"], 0.75, places=12)
            R.assert_firewall_zero_dem_ic(z1, np.zeros_like(z1), sid)

        z0, _ = R.generate_pink_noise_ic("s_1")
        for cid, cdef in R.C4_ORBIT_DEFS.items():
            zc, mc = R.generate_pink_noise_ic(cid)
            self.assertEqual(mc["sha256"], cdef["verified_sha256"], msg=f"C_4 hash mismatch for {cid}")
            self.assertTrue(np.array_equal(zc, R.rotate_c4_ccw(z0, cdef["rot_k"])))
            self.assertEqual(mc["max_abs_ring_m"], 0.0)
            self.assertAlmostEqual(mc["std_int_m"], 0.75, places=12)
            R.assert_firewall_zero_dem_ic(zc, np.zeros_like(zc), cid)
        self.assertTrue(np.array_equal(R.rotate_c4_ccw(z0, 4), z0))

        with self.assertRaises(R.GuardError):
            R.assert_firewall_zero_dem_ic(z0, np.zeros_like(z0), "s_1_rot90")

    def test_07_c4_equivariance_transformation_and_stricter_0p02_falsifier(self):
        # 1. Exact algebraic C_4 pullback test (machine zero < 1e-15)
        f0 = (0.37, 0.13, 0.22, 0.28)  # (W, S, E, N)
        m0 = (0.27, -0.26)  # (mu_x, mu_y)
        rot_m = [
            (m0[0], m0[1]),
            (-m0[1], m0[0]),
            (-m0[0], -m0[1]),
            (m0[1], -m0[0]),
        ]
        by_alg = {}
        for k, aid in enumerate(R.NC3_C4_ARM_IDS):
            # Under R^k (90 deg CCW), W->S->E->N so new edge j receives old edge (j-k)%4
            fk = [f0[(j - k) % 4] for j in range(4)]
            by_alg[aid] = {
                "arm_id": aid,
                "comparable": True,
                "tilt": {
                    "mu_tilt": rot_m[k][0],
                    "mu_x": rot_m[k][0],
                    "mu_y": rot_m[k][1],
                    "f_exit_W": fk[0],
                    "f_exit_S": fk[1],
                    "f_exit_E": fk[2],
                    "f_exit_N": fk[3],
                },
            }
        c4_alg = R.evaluate_nc3_c4_orbit(by_alg)
        self.assertTrue(c4_alg["pass"])
        self.assertLess(abs(c4_alg["mean_C4_mu_tilt"]), 1e-15)
        self.assertAlmostEqual(c4_alg["mean_C4_f_exit_W"], 0.25, places=15)
        self.assertLess(c4_alg["c4_equiv_max_err"], 1e-15)

        # 2. Full 2D terrain D8 + compute_tilt_alignment C_4 test on an asymmetric incised terrain
        jj, ii = np.meshgrid(np.arange(R.NY, dtype=np.float64), np.arange(R.NX, dtype=np.float64), indexing="ij")
        intr = np.zeros((R.NY, R.NX), dtype=bool)
        intr[1:-1, 1:-1] = True
        x_m = ii * R.DX
        y_m = jj * R.DY
        pink, _ = R.generate_pink_noise_ic("s_1")
        dome = 480.0 - 0.08 * np.hypot(x_m - 3100.0, y_m - 1900.0)
        valley = 70.0 * np.exp(-((y_m - 1750.0 - 0.35 * (x_m - 2500.0)) / 520.0) ** 2)
        z0 = np.where(intr, dome - valley + 2.0 * pink, 0.0)
        by_id = {}
        etas = {}
        for k, aid in enumerate(R.NC3_C4_ARM_IDS):
            zk = R.rotate_c4_ccw(z0, k)
            etas[aid] = zk
            tl = R.compute_tilt_alignment(R.d8_topology(zk, dx=R.DX), intr)
            self.assertGreater(tl["n_ch_cells_A025"], 200, msg=f"Need convergent channels on {aid}: {tl}")
            by_id[aid] = {"arm_id": aid, "comparable": True, "tilt": tl}
        self.assertGreater(abs(by_id["NC-3_0"]["tilt"]["mu_x"]), 0.15)
        self.assertGreater(abs(by_id["NC-3_0"]["tilt"]["mu_y"]), 0.15)
        c4_ok = R.evaluate_nc3_c4_orbit(by_id, arm_etas=etas)
        self.assertTrue(c4_ok["pass"], msg=f"Exact C_4 rotated terrain failed: {c4_ok}")
        self.assertLess(abs(c4_ok["mean_C4_mu_tilt"]), 1e-12)
        self.assertAlmostEqual(c4_ok["mean_C4_f_exit_W"], 0.25, places=12)
        self.assertLess(c4_ok["c4_max_pairwise_mu_xy_err"], 1e-12)
        self.assertLess(c4_ok["c4_max_pairwise_f_exit_err"], 0.005)
        for v in c4_ok["C4_pointwise_eta_rms_m"].values():
            self.assertEqual(v, 0.0)

        # 3. Inject a +0.025 Westward engine bias on NC-3_90 -> MUST trip stricter <= 0.02 equivariance falsifier
        #    even though orbit mean |mu| <= 0.10 and mean f_W in [0.18, 0.32] still pass!
        by_id_bad = json.loads(json.dumps(by_id))
        by_id_bad["NC-3_90"]["tilt"]["f_exit_W"] += 0.025
        by_id_bad["NC-3_90"]["tilt"]["f_exit_E"] -= 0.025
        c4_fail_f = R.evaluate_nc3_c4_orbit(by_id_bad)
        self.assertTrue(c4_fail_f["locked_mean_pass"])
        self.assertFalse(c4_fail_f["stricter_c4_equiv_pass"])
        self.assertFalse(c4_fail_f["pass"])

        # 4. Inject a +0.025 mu_x bias on NC-3_180 -> MUST also trip <= 0.02 falsifier!
        by_id_bad2 = json.loads(json.dumps(by_id))
        by_id_bad2["NC-3_180"]["tilt"]["mu_tilt"] += 0.025
        by_id_bad2["NC-3_180"]["tilt"]["mu_x"] += 0.025
        c4_fail_m = R.evaluate_nc3_c4_orbit(by_id_bad2)
        self.assertTrue(c4_fail_m["locked_mean_pass"])
        self.assertFalse(c4_fail_m["stricter_c4_equiv_pass"])
        self.assertFalse(c4_fail_m["pass"])

    def test_08_r2_adv01_flute_calibration_jensen_guard_and_parseval_decomp(self):
        st = R._metrics_and_r2_adv01_selftest()
        self.assertTrue(st["pass"])
        self.assertAlmostEqual(st["flute_k_minus_4"], 1.0443, places=4)
        self.assertAlmostEqual(st["flute_2p5x_fluted"], 5.8709, places=4)
        self.assertLess(st["flute_adversarial_cliff_mesa"], 1.0)
        self.assertLess(st["E_grid_iso_parseval_cardinal_diag_err"], 1e-12)

        h = w = 198
        jj, ii = np.meshgrid(np.arange(h, dtype=np.float64), np.arange(w, dtype=np.float64), indexing="ij")
        dc = R.compute_e_grid_iso_decomposition(np.sin(2.0 * math.pi * ii / 3.0), dx=R.DX)
        dd = R.compute_e_grid_iso_decomposition(np.sin(2.0 * math.pi * (ii + jj) / (3.0 * math.sqrt(2.0))), dx=R.DX)
        self.assertGreater(dc["cardinal_0_90_ratio"], 5.0)
        self.assertLess(dc["diagonal_45_135_ratio"], 0.1)
        self.assertGreater(dd["diagonal_45_135_ratio"], 5.0)
        self.assertLess(dd["cardinal_0_90_ratio"], 0.1)

    def test_09_adv03_steep_slope_guard_and_gorge_alluvium_diagnostics(self):
        cfg_p1 = R.build_arm_cfg(R.ARMS[0])
        cfg_nc1 = R.build_arm_cfg(R.ARMS[3])
        eta = np.zeros((R.NY, R.NX), dtype=np.float64)
        eta[100, 100] = 1.40 * R.DX
        g_hard = R.compute_steep_slope_guard(eta, np.zeros_like(eta), np.ones_like(eta), cfg_p1)
        self.assertEqual(g_hard["n_4nb_gt_Sc_eff"], 0)
        g_soft = R.compute_steep_slope_guard(eta, np.zeros_like(eta), np.zeros_like(eta), cfg_nc1)
        self.assertGreater(g_soft["n_4nb_gt_Sc_eff"], 0)

        r0, _ = R.generate_pink_noise_ic("s_1")
        out = _make_fake_solver_for_smoke()(cfg_p1, r0, np.zeros_like(r0), 60.0)
        rec = R.compute_arm_metrics(
            R.ARMS[0], cfg_p1, r0,
            out["eta"].reshape((R.NY, R.NX)), out["R"].reshape((R.NY, R.NX)), out["H"].reshape((R.NY, R.NX)),
            out["diag"], 0.05,
        )
        ga = rec["gorge_alluvium_diagnostics"]
        for k in ("off_apron_med_H_exported_m", "core_1to4km_soft_exposed_frac", "perimeter_500m_soft_share", "spectral_cardinal_vs_diagonal"):
            self.assertIsNotNone(ga[k])
        self.assertIsNotNone(rec["trunks"]["R_ksn_contact_5trunk_mean_companion"])

    def test_10_g7_nc_all_4_c4_arms_and_nongating_5trunk_mean_companion(self):
        # Verify SUPPORTED on clean records + non-gating 5-trunk MEAN companion logged
        recs = _make_supported_arm_records()
        ev = R.evaluate_protocol_flat_strata_v3(recs)
        self.assertEqual(ev["verdict"], "SUPPORTED")
        self.assertEqual(ev["branch_id"], "SUPPORTED_FLAT_STRATA_V3")
        self.assertIsNotNone(ev["gates"]["G7_hygiene_multiseed_and_dt"]["R_ksn_5trunk_mean_nongating_companion"]["FS_DT_R_ksn_5trunk_mean_drift_companion"])

        # Verify that failing E_grid_iso on ANY single C_4 arm (e.g. NC-3_270) fails G7_nc!
        for c4_aid in R.NC3_C4_ARM_IDS:
            recs_c = _make_supported_arm_records()
            [r for r in recs_c if r["arm_id"] == c4_aid][0]["hygiene"]["E_grid_iso"] = 1.505
            ev_c = R.evaluate_protocol_flat_strata_v3(recs_c)
            self.assertFalse(ev_c["subgates"]["G7_nc"], msg=f"G7_nc did not catch E_iso>1.50 on {c4_aid}")
            self.assertEqual(ev_c["branch_id"], "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION")

        # Verify 5-trunk MEAN companion is strictly NON-GATING: huge MEAN drift with clean MEDIAN still PASSES!
        recs_ng = _make_supported_arm_records()
        [r for r in recs_ng if r["arm_id"] == "FS-DT"][0]["trunks"]["R_ksn_contact_5trunk_mean_companion"] = 4.50
        ev_ng = R.evaluate_protocol_flat_strata_v3(recs_ng)
        self.assertEqual(ev_ng["branch_id"], "SUPPORTED_FLAT_STRATA_V3")

    def test_11_exhaustive_8192_mece_v1_v2_bijection_and_all_5_branches(self):
        mece = R._mece_8192_exhaustive_check()
        self.assertTrue(mece["pass"])
        self.assertEqual(mece["total_states"], 8192)
        self.assertEqual(mece["branch_counts"], {
            "ABORT_NUMERICAL_INVALIDITY": 4096,
            "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION": 4032,
            "FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL": 62,
            "FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY": 1,
            "SUPPORTED_FLAT_STRATA_V3": 1,
        })
        spec_b = R.strict_json_load(ROOT / R.UPSTREAM_PIN_GROUPS["cp110bc_pins"]["att110b_spec"]["path"])
        v1_mece = spec_b["frozen_design"]["mece_verdict_branches"]
        keys = [
            "G1", "G2_primary", "G2_nc2", "G3_primary", "G3_nc1",
            "G4_primary", "G4_nc1", "G5_primary", "G5_nc3",
            "G6_primary", "G6_nc4", "G7_primary", "G7_nc",
        ]
        for mask in range(1 << len(keys)):
            sg = {k: bool((mask >> i) & 1) for i, k in enumerate(keys)}
            d3 = R.classify_protocol_flat_strata_v3_branch(sg)
            eq_v1 = R.MECE_BRANCHES[d3["branch_id"]]["equivalent_v1_branch_id"]
            self.assertEqual(d3["scientific_verdict"], v1_mece[eq_v1]["scientific_verdict"])

        # All 5 concrete branches
        self.assertEqual(R.evaluate_protocol_flat_strata_v3(_make_supported_arm_records())["branch_id"], "SUPPORTED_FLAT_STRATA_V3")
        r1 = _make_supported_arm_records()
        r1[0]["solid_pore_closure"]["rel_closure_err"] = 5.0e-11
        self.assertEqual(R.evaluate_protocol_flat_strata_v3(r1)["branch_id"], "ABORT_NUMERICAL_INVALIDITY")
        r2 = _make_supported_arm_records()
        [r for r in r2 if r["arm_id"] == "NC-3_180"][0]["tilt"]["f_exit_W"] += 0.05
        self.assertEqual(R.evaluate_protocol_flat_strata_v3(r2)["branch_id"], "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION")
        r3 = _make_supported_arm_records()
        r3[0]["slope_xband"]["R_slope_xband"] = 1.19
        self.assertEqual(R.evaluate_protocol_flat_strata_v3(r3)["branch_id"], "FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL")
        r4 = _make_supported_arm_records()
        [r for r in r4 if r["arm_id"] == "FS-DT"][0]["ksn_contact_step_ratio"] = 2.50
        self.assertEqual(R.evaluate_protocol_flat_strata_v3(r4)["branch_id"], "FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY")

    def test_12_firewall_f1_to_f5_ast_and_70col_csv_schema(self):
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
            "(PROTOCOL_FLAT_STRATA_V3) \u2014 NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION",
        )

    def test_13_review_manifest_budget_21_prior_tokens_and_spawned_child(self):
        gs = R.guard_selftest(ROOT)
        for k, v in gs.items():
            self.assertTrue(v, msg=f"guard_selftest[{k}] failed")
        self.assertEqual(len(R.PRIOR_VERDICT_LINES), 21)
        prior_tags = {t for t, _ in R.PRIOR_VERDICT_LINES}
        self.assertTrue({"att110d_clear", "att110d_hold", "att110e_cert"}.issubset(prior_tags))
        self.assertEqual(R.CAPS["max_solver_calls"], 11)
        self.assertEqual(R.CAPS["per_call_wall_s"], 600.0)

        r0, _ = R.generate_pink_noise_ic("s_1")
        h0 = np.zeros_like(r0)
        cfgv = R.build_arm_cfg(R.ARMS[0])
        res_ok = R.run_solver_in_child(ROOT, cfgv, r0, h0, timeout_s=10.0, target=fake_child_ok)
        self.assertFalse(res_ok["timeout"])
        self.assertEqual(res_ok["rc"], 0)
        res_to = R.run_solver_in_child(ROOT, cfgv, r0, h0, timeout_s=0.4, target=fake_child_sleep)
        self.assertTrue(res_to["timeout"])

    def test_14_design_md_exact_cell_by_cell_parity_with_frozen_spec(self):
        md_p = HERE / R.DESIGN_NAME
        self.assertTrue(md_p.is_file())
        self.assertLessEqual(md_p.stat().st_size, 32768)
        md = md_p.read_text(encoding="utf-8")
        for dsub in R.DENYLIST_SUBSTRINGS:
            self.assertNotIn(dsub, md.lower(), msg=f"Denylist substring {dsub!r} found in DESIGN.md")

        spec = R.strict_json_load(HERE / R.SPEC_NAME)
        fd = spec["frozen_design"]
        ev = spec["readiness_evidence"]
        self.assertIn(R.BANNER, md)
        self.assertIn(R.CLEAR_VERDICT_LINE, md)
        self.assertIn(R.HOLD_VERDICT_LINE, md)
        self.assertIn(f"{ev['upstream_pins_278']['total_unique_files']}", md)
        self.assertIn(f"{ev['upstream_pins_278']['total_bytes']:,}", md)

        for a in fd["arms"]:
            c = a["sim_config"]
            dk = ", ".join(f"`{k}`" for k in a["diff_keys_vs_FS_P1"]) if a["diff_keys_vs_FS_P1"] else "*(baseline)*"
            expected_row = (
                f"| `{a['arm_num']}` (`T{a['trial_index']:02d}`) | **`{a['arm_id']}`** | `{a['arm_role']}` | `{a['seed_id']}` | `{a['lith_order']}` "
                f"| `{c['mech_id']}` / `{c['W_tot']:.0f}` / `{c['range_asym']:.2f}` | `{c['lith_mode']}` / `{c['lith_z_mid']:+.0f}` / `{c['lith_thick']:.0f}` / `{c['lith_K_ratio']:.2f}` / `{c['lith_trans_w']:.0f}` "
                f"| `{a['dt_yr']:.0f}` / `{a['n_steps']}` / `{a['pcg_iter_cap']:,}` | {dk} |"
            )
            self.assertIn(expected_row, md, msg=f"Arm row mismatch in DESIGN.md: {expected_row}")

        for cid, cd in ev["c4_orbit_ics"].items():
            self.assertIn(cd["sha256"], md, msg=f"Missing C_4 hash for {cid} in DESIGN.md")
        for gname, tbl in spec["upstream_pin_groups"].items():
            gbytes = sum(v["bytes"] for v in tbl.values())
            self.assertIn(f"| `{gname}` | `{len(tbl)}` | `{gbytes:,}` |", md)
        for bid, cnt in ev["mece_8192_check"]["branch_counts"].items():
            self.assertIn(f"| **`{bid}`** |", md)
            self.assertIn(f"| `{cnt}` |", md)
        for col in fd["protocol_firewall"]["dedicated_csv_columns"]:
            self.assertIn(f"`{col}`", md)

    def test_15_isolated_tmp_fake_solver_11arm_27row_csv_and_13_png_smoke(self):
        tmp = Path(tempfile.mkdtemp(prefix="cp111b_unit_smoke_"))
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                summary = R.execute_arms(tmp, ROOT, solver=_make_fake_solver_for_smoke())
            legend_warns = [w for w in caught if "No artists with labels" in str(w.message)]
            self.assertEqual(legend_warns, [], msg=f"Unexpected legend warnings: {legend_warns}")

            res_dir = tmp / "results"
            self.assertTrue(res_dir.is_dir())
            self.assertEqual(summary["solver_calls_used"], 11)
            self.assertEqual(summary["cumulative_csv_total_rows"], 27)
            self.assertLessEqual(summary["results_bytes"], R.CAPS["results_storage_bytes"])
            self.assertTrue(
                summary["protocol_evaluation"]["subgates"]["G1"],
                msg=f"G1 failed: {summary['protocol_evaluation']['gates']['G1_hard_numerical_validity']}",
            )
            self.assertTrue(
                summary["protocol_evaluation"]["subgates"]["G5_nc3"],
                msg=f"G5_nc3 C_4 failed: {summary['protocol_evaluation']['gates']['G5_tilt_and_nc3']['G5_nc3_C4_orbit']}",
            )

            # Verify all 11 .npz files & 11 arm plates <= 3.5 MiB
            for arm in R.ARMS:
                stem = "cp111b_arm%02d_%s" % (arm["arm_num"], arm["arm_id"])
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

            # Verify 12th & 13th PNGs <= 3.5 MiB and total PNG count == 13
            for png_name in (R.SUITE_SUMMARY_PNG_NAME, R.CUMULATIVE_TREND_PNG_NAME):
                p = res_dir / png_name
                self.assertTrue(p.is_file(), msg=f"Missing PNG: {png_name}")
                self.assertLessEqual(p.stat().st_size, R.CAPS["png_bytes_each"])
                self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o644)
            self.assertEqual(len(list(res_dir.glob("*.png"))), 13)

            # Verify cumulative 27-row, 70-col CSV: rows 1-16 VERBATIM identical to certified ATT-110-E!
            prior_csv_p = ROOT / R.UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110e_trend_csv"]["path"]
            with open(prior_csv_p, "r", newline="", encoding="utf-8") as f:
                prior_rows = list(csv.reader(f))
            csv_p = res_dir / R.LEDGER_CSV_NAME
            with open(csv_p, "r", newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], R.FLAT_STRATA_CSV_COLS)
            self.assertEqual(len(rows[0]), 70)
            self.assertEqual(len(rows), 28)  # header + 27 rows
            self.assertEqual(rows[:17], prior_rows, msg="Rows 1-16 do not match certified ATT-110-E CSV verbatim!")
            for idx, r in enumerate(rows[17:], start=17):
                self.assertEqual(int(r[0]), idx)
                self.assertEqual(r[1], "ATT-111-C")
                self.assertEqual(r[2], "PROTOCOL_FLAT_STRATA_V3")
            for c in rows[0]:
                self.assertFalse(R.FORBIDDEN_KEY_RE.search(c), msg=f"Forbidden CSV col: {c}")

            # Verify failures CSV header-only, strict JSON summary, 0 privacy hits
            fcsv = res_dir / R.FAILURES_CSV_NAME
            with open(fcsv, "r", newline="", encoding="utf-8") as f:
                self.assertEqual(list(csv.reader(f)), [R.FAIL_COLS])
            sjson = res_dir / R.SUMMARY_JSON_NAME
            parsed = R.strict_json_load(sjson)
            self.assertEqual(parsed["banner"], R.BANNER)
            self.assertEqual(len(parsed["arms"]), 11)
            self.assertEqual(R.privacy_scan([csv_p, fcsv, sjson]), [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_16_readiness_check_all_12_gates_pass_and_package_hygiene(self):
        rep = R.readiness_check(HERE, ROOT)
        self.assertFalse(rep["dylib_loaded"])
        self.assertEqual(
            rep["verdict"], "READY_FOR_INDEPENDENT_REVIEW",
            msg=f"Failed gates: {[k for k, v in rep['gates'].items() if not v]}",
        )
        self.assertEqual(rep["n_gates_passed"], 12)
        self.assertEqual(rep["n_gates_total"], 12)
        entries = sorted(p.name for p in HERE.iterdir())
        self.assertEqual(entries, sorted(R.PACKAGE_FILES + [R.MANIFEST_NAME]))
        for fn in entries:
            fp = HERE / fn
            self.assertTrue(fp.is_file() and not fp.is_symlink())
            self.assertEqual(stat.S_IMODE(fp.stat().st_mode), 0o644, msg=f"{fn} mode != 0o644")


if __name__ == "__main__":
    unittest.main()
