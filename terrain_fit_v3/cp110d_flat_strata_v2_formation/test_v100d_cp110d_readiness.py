#!/usr/bin/env python3
"""Offline readiness unit tests for CP110 / ATT-110-D (execution label ATT-110-E):
Target-Independent Synthetic Flat-Strata Formation Protocol V2 (PROTOCOL_FLAT_STRATA_V2, FIX-C / M7).

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v test_v100d_cp110d_readiness.py

ZERO .dylib loads: ctypes.CDLL, ctypes.PyDLL, ctypes.cdll.LoadLibrary,
ctypes.LibraryLoader.LoadLibrary, and _ctypes.dlopen are hard-blocked for the entire process.
All write/render tests execute in temporary directories that are unconditionally cleaned up.
Imports ONLY the CP110D runner (never any predecessor runner).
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
import run_v100d_cp110d_flat_strata_v2 as R  # noqa: E402  (CP110D runner only)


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
    """Construct clean synthetic arm records satisfying ALL 13 subgates (G1..G7) -> SUPPORTED_FLAT_STRATA_V2."""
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
                "max_H_final": 10.8 if not is_nc2 else 0.0,
                "total_diff_substeps": 75000 if not is_dt else 145000,
                "total_rock_eroded_m3": 1.5e8 if not is_nc2 else 0.0,
            },
            "solid_pore_closure": {"complete_diag_budget": True, "rel_closure_err": 1.0e-14},
            "diffusion_substeps_audit": {
                "n_steps": arm["n_steps"],
                "total_diff_substeps": 75000 if not is_dt else 145000,
                "pcg_iter_cap": arm["pcg_iter_cap"],
                "pcg_warn_half_cap": arm["pcg_warn_half_cap"],
                "frac_of_cap": 0.039,
                "strict_lt_cap": True,
                "warning_ge_50pct": False,
            },
            "steep_slope_guard": {"n_4nb_gt_Sc_eff": 0, "n_4nb_gt_1p25": 5 if not is_nc1 else 0},
            "relief": {
                "relief_max_min_m": 2.0 if is_nc2 else (445.0 if is_nc1 else 502.0 * seed_jitter),
                "initial_relief_m": 5.5712,
                "hypsometric_integral": 0.50 if is_nc2 else (0.52 if is_nc1 else (0.56 if is_nc4 else 0.68 * seed_jitter)),
                "mean_rock_eroded_m": 0.40 if is_nc2 else 160.0,
            },
            "stratigraphy": {
                "hard_exposed_frac": 0.0 if is_nc1 else (1.0 if is_nc2 else (0.24 if is_nc4 else 0.52)),
                "soft_exposed_frac": 1.0 if is_nc1 else (0.0 if is_nc2 else (0.74 if is_nc4 else 0.45)),
                "Delta_hf_rc_exposure_polarity": 0.0 if (is_nc1 or is_nc2) else (-0.85 if is_nc4 else 0.52),
                "hard_frac_channels_A010": 0.0 if is_nc1 else (0.88 if is_nc4 else 0.36),
            },
            "slope_xband": {
                "R_slope_xband": None if is_nc2 else (0.58 if is_nc1 else (1.37 if is_nc3 else 1.36 * seed_jitter)),
            },
            "slope_xband_NC1_ridge_trimmed_companion": 0.64 if is_nc1 else None,
            "trunks": {
                "n_qualifying_trunk_crossings": 0 if is_nc2 else (2 if is_nc4 else 5),
                "R_ksn_contact": None if is_nc2 else (0.96 if is_nc1 else (0.48 if is_nc4 else 1.70 * seed_jitter)),
                "R_ksn_offlip_companion": None if is_nc2 else (0.92 if is_nc1 else (0.50 if is_nc4 else 0.62 * seed_jitter)),
                "knickzone_contact_offset_m": None if is_nc2 else (14.0 if not is_nc1 else 100.0),
                "ksn_lower_half_trunks_med": 175.0 if is_nc4 else 95.0,
                "ksn_soft_trunks_med": 100.0,
            },
            "ksn_contact_step_ratio": None if is_nc2 else (0.96 if is_nc1 else (0.48 if is_nc4 else 1.70 * seed_jitter)),
            "ksn_soft_bg_med": None if is_nc2 else 100.0,
            "drainage": {
                "Dd_km_per_km2": 0.0 if is_nc2 else 1.75 * seed_jitter,
                "hack_h": None if is_nc2 else 0.55,
            },
            "tilt": {
                "mu_tilt": 0.04 if is_nc3 else (0.0 if is_nc2 else 0.74 * seed_jitter),
                "f_exit_W": 0.25 if (is_nc2 or is_nc3) else 0.71,
            },
            "hygiene": {
                "E_grid_iso": None if is_nc2 else (1.24 if is_nc3 else 1.12),
                "flute_4_8_excess": None if is_nc2 else 0.38,
                "psd_beta_2d_200_1000": None if is_nc2 else 2.85,
            },
        }
        recs.append(rec)
    return recs


def _make_fake_solver_for_smoke():
    """Fast, physically smooth fake solver (0 dylibs) producing realistic 200x200 FIX-C (eta, R, H)
    with exact solid+pore closure and ZERO steep-slope G1 violations across all 8 arms."""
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
    # Smooth 420 m perimeter ramp keeps max edge gradient strictly < 1.25 even at W_E = 518 m
    edge_ramp = np.clip(d_any / 420.0, 0.0, 1.0)

    def solver(cfgv, R0, H0, timeout_s):
        w_cum = R.compute_w_cum(cfgv, frac=1.0)
        mech_id = int(cfgv["mech_id"])
        lith_mode = int(cfgv["lith_mode"])
        r_asym = float(cfgv["range_asym"])
        z_mid = float(cfgv["lith_z_mid"])
        n_steps = int(cfgv["n_steps"])
        dt_scale = 1.004 if n_steps == 4000 else 1.0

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
            eta = ndimage.gaussian_filter(R0, sigma=2.8)
            eta[~intr] = 0.0
            H_arr = np.zeros_like(eta)
            R_arr = eta.copy()
        else:
            if abs(r_asym) < 1e-9:
                ang = np.arctan2(y_m - 2500.0, x_m - 2500.0)
                rad = np.hypot(x_m - 2500.0, y_m - 2500.0)
                val_mod = 0.68 + 0.32 * np.cos(4.0 * ang + 0.3) * np.clip(rad / 1600.0, 0.0, 1.0)
                d_eff = np.minimum(d_any * val_mod, 1950.0)
            else:
                y_tr = np.minimum(np.abs(y_m - 1250.0), np.minimum(np.abs(y_m - 2500.0), np.abs(y_m - 3750.0)))
                d_west_ch = 0.52 * dW + 0.45 * y_tr
                d_other = np.minimum(dE * 1.55, np.minimum(dS * 1.35, dN * 1.35))
                d_eff = np.minimum(d_west_ch, d_other)

            u = np.clip(d_eff / 2150.0, 0.0, 1.0)
            if lith_mode == 0:
                R_arr = w_cum * (u ** 0.58) * 0.82 * edge_ramp + 1.8 * sn * edge_ramp
                H_arr = np.clip(1.6 * np.exp(-((u - 0.18) / 0.12) ** 2), 0.0, 3.0) * edge_ramp
            elif z_mid > 0.0:
                z_c = w_cum - 100.0
                u_c = 0.52 + 0.02 * sn
                soft_p = np.maximum(0.0, z_c * np.clip(u / np.maximum(u_c, 0.15), 0.0, 1.0) ** 0.60)
                t_s = 0.5 * (1.0 + np.tanh((u - u_c) / 0.07))
                hard_p = z_c + 95.0 * (0.30 + 0.70 * np.clip((u - u_c) / (1.0 - u_c + 1e-6), 0.0, 1.0) ** 0.48)
                R_arr = ((1.0 - t_s) * soft_p + t_s * hard_p) * edge_ramp * dt_scale + 1.6 * sn * edge_ramp
                H_arr = np.clip(3.2 * np.exp(-((u - 0.30) / 0.10) ** 2), 0.0, 6.0) * edge_ramp
            else:
                z_c = w_cum - 100.0
                u_c = 0.62 + 0.02 * sn
                hard_g = np.maximum(0.0, z_c * np.clip(u / np.maximum(u_c, 0.2), 0.0, 1.0) ** 0.84)
                t_s = 0.5 * (1.0 + np.tanh((u - u_c) / 0.08))
                soft_c = z_c + 50.0 * np.clip((u - u_c) / (1.0 - u_c + 1e-6), 0.0, 1.0) ** 0.42
                R_arr = ((1.0 - t_s) * hard_g + t_s * soft_c) * edge_ramp + 1.6 * sn * edge_ramp
                H_arr = np.clip(1.8 * np.exp(-((u - 0.52) / 0.12) ** 2), 0.0, 3.5) * edge_ramp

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
            "total_diff_substeps": 60000 if n_steps == 2000 else 120000,
            "ok": 1,
        }
        return {
            "rc": 0, "diag": diag, "eta": eta.ravel(), "R": R_arr.ravel(), "H": H_arr.ravel(),
            "load_wall_s": 0.0, "call_wall_s": 0.05, "child_wall_s": 0.05, "timeout": False, "error": None,
        }

    return solver


def _mirror_1d_lagrangian_space_fixc(n_cells, n_steps, lith_mode=1, lith_z_mid=50.0, lith_thick=300.0,
                                     range_asym=0.6, duration_yr=1000000.0, W_tot=400.0,
                                     K_base=1.2e-5, K_s=3.6e-5, lith_K_ratio=0.15,
                                     phi=0.3, F_f=0.2, V_set=0.5, H_star=0.5):
    """Pure-Python 1D coupled Lagrangian SPACE mirror parameterized with exact FIX-C (M7)
    constants (0 dylibs), verifying exact solid+pore closure, Lagrangian advection, and dt stability."""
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
                m1 = 0.5 * (math.tanh((zeta - z_lo) / 10.0) - math.tanh((zeta - z_hi) / 10.0))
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


class TestCP110DReadiness(unittest.TestCase):

    def test_01_all_249_upstream_pins_match_and_unique(self):
        res = R.verify_all_upstream_pins(ROOT)
        self.assertTrue(res["pass"])
        self.assertEqual(res["groups_verified"], 18)
        self.assertEqual(res["total_unique_files"], 249)
        self.assertEqual(res["total_bytes"], 93635525)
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
            R.UPSTREAM_PIN_GROUPS["cp110bc_pins"]["att110b_readiness_review"]["sha256"],
            "f8f6142469cb753cbacbfd99be85d821a07b15e6e974dadc806a89590a5aa4d9",
        )
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["cp110bc_pins"]["att110c_outcome_audit"]["sha256"],
            "a178ef619f59e13e3e552a1baffa27d548d6949b6394b7bd6964b43b31664694",
        )
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["cp110bc_pins"]["att110c_trend_csv"]["sha256"],
            "e0ef3750fa4dc45b236c0e5efd6485a39b31eb6a617e8292068619601f26efac",
        )
        self.assertEqual(
            R.UPSTREAM_PIN_GROUPS["cp110d_design_pins"]["cp110d_fixc_physics_memo"]["sha256"],
            "b4aad0510d8c05154ff65539d9e0b5a06e28ef34e9ec04009584d88574f323f8",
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

    def test_03_zero_moving_goalposts_v1_threshold_lock_and_exact_7knob_diff(self):
        # Directly load FROZEN_V100B_CP110B_SPEC.json and verify ZERO moving goalposts!
        spec_b = R.strict_json_load(ROOT / R.UPSTREAM_PIN_GROUPS["cp110bc_pins"]["att110b_spec"]["path"])
        spec_d = R.strict_json_load(HERE / R.SPEC_NAME)
        self.assertEqual(R.GATE_THRESHOLDS, spec_b["frozen_design"]["gate_thresholds"])
        self.assertEqual(spec_d["frozen_design"]["gate_thresholds"], spec_b["frozen_design"]["gate_thresholds"])
        self.assertEqual(
            spec_d["frozen_design"]["protocol_firewall"]["dedicated_csv_columns"],
            spec_b["frozen_design"]["protocol_firewall"]["dedicated_csv_columns"],
        )

        # Verify exact 7-knob FIX-C diff audit across all 8 arms
        lock = R.check_v1_threshold_lock_and_fixc_diff(ROOT)
        self.assertTrue(lock["pass"], msg=f"V1 lock / FIX-C diff failed: {lock}")
        self.assertTrue(lock["att110c_outcome_certified"])
        self.assertTrue(lock["v1_13subgate_thresholds_exact_lock"])
        self.assertTrue(lock["csv_70_cols_match_v1"])
        self.assertTrue(lock["att110c_8row_baseline_csv_ok"])
        self.assertTrue(lock["mece_5branch_isomorphism_ok"])
        for arm in R.ARMS:
            aid = arm["arm_id"]
            ad = lock["arm_7knob_diff_audit"][aid]
            self.assertTrue(ad["pass"], msg=f"Arm {aid} failed 7-knob diff audit: {ad}")
            self.assertEqual(ad["cfg_validation_issues"], [])
            cfg = R.build_arm_cfg(arm)
            self.assertEqual(cfg["duration_yr"], 1000000.0)
            self.assertEqual(cfg["K_s"], 3.6e-5)
            self.assertEqual(cfg["V_settle"], 0.5)
            self.assertEqual(cfg["D_hill"], 0.032)
            self.assertEqual(cfg["cliff_D_gamma"], 0.25)
            self.assertEqual(cfg["S_crit"], 1.25)
            self.assertEqual(cfg["S_cliff"], 1.55)
            self.assertEqual(cfg["K_r"], 1.2e-5)
            if aid == "NC-1":
                self.assertEqual(cfg["lith_mode"], 0)
                self.assertEqual(cfg["lith_K_ratio"], 1.0)
            else:
                self.assertEqual(cfg["lith_mode"], 1)
                self.assertEqual(cfg["lith_K_ratio"], 0.15)
            if aid == "NC-2":
                self.assertEqual(cfg["mech_id"], 0)
                self.assertEqual(cfg["W_tot"], 0.0)
            else:
                self.assertEqual(cfg["mech_id"], 6)
                self.assertEqual(cfg["W_tot"], 400.0)
            if aid == "NC-4":
                self.assertEqual(cfg["lith_z_mid"], -550.0)
                self.assertEqual(cfg["lith_thick"], 900.0)
            else:
                self.assertEqual(cfg["lith_z_mid"], 50.0)
                self.assertEqual(cfg["lith_thick"], 300.0)
            if aid == "FS-DT":
                self.assertEqual(cfg["n_steps"], 4000)
                self.assertEqual(arm["pcg_iter_cap"], 3840000)
            else:
                self.assertEqual(cfg["n_steps"], 2000)
                self.assertEqual(arm["pcg_iter_cap"], 1920000)

    def test_04_mech6_400m_tilt_lith1_100m_knet_and_space_math(self):
        m = R.verify_mech6_and_lith1_math()
        self.assertTrue(m["pass"])
        self.assertAlmostEqual(m["mean_w_tilted_m"], 400.0, places=12)
        self.assertAlmostEqual(m["mean_w_uniform_m"], 400.0, places=12)
        self.assertEqual(m["abs_mean_uplift_diff_m"], 0.0)
        self.assertAlmostEqual(m["w_min_interior_W_m"], 281.8, places=10)
        self.assertAlmostEqual(m["w_max_interior_E_m"], 518.2, places=10)
        self.assertAlmostEqual(m["step_dw_per_cell_m"], 1.2, places=12)
        self.assertAlmostEqual(m["terminal_bedding_tilt_deg"], 2.74808826, places=6)
        self.assertEqual(m["perimeter_ring_max_abs_w_m"], 0.0)
        self.assertEqual(m["NC1_hard_frac_max_zero_cliff_inactive"], 0.0)
        self.assertAlmostEqual(m["D_soft_m2_yr"], 0.032, places=12)
        self.assertAlmostEqual(m["D_hard_m2_yr"], 0.008, places=12)
        self.assertAlmostEqual(m["f_trap_max_at_ridge"], 1.0 / 3.0, places=12)
        self.assertGreater(m["K_net_rock_min_factor"], 0.61)
        self.assertGreater(m["K_net_sed_min_factor"], 0.66)
        self.assertAlmostEqual(m["space_ksn_soft_eq_m"], 37.7777777778, places=6)
        self.assertAlmostEqual(m["space_ksn_hard_eq_m"], 226.6666666667, places=6)
        self.assertAlmostEqual(m["space_ksn_eq_ratio_hard_over_soft"], 6.0, places=12)
        self.assertAlmostEqual(m["space_ksn_soft_transport_share"], 4.0 / 34.0, places=12)
        self.assertGreater(m["perron_spacing_soft_cells"], 12.5)
        self.assertGreater(m["perron_spacing_hard_cells"], 16.5)

    def test_05_offline_1d_lagrangian_space_fixc_mirror_conservation_and_dt(self):
        r_500 = _mirror_1d_lagrangian_space_fixc(80, 2000, lith_mode=1, lith_z_mid=50.0, lith_thick=300.0)
        r_250 = _mirror_1d_lagrangian_space_fixc(80, 4000, lith_mode=1, lith_z_mid=50.0, lith_thick=300.0)
        r_nc1 = _mirror_1d_lagrangian_space_fixc(80, 2000, lith_mode=0)
        r_nc4 = _mirror_1d_lagrangian_space_fixc(80, 2000, lith_mode=1, lith_z_mid=-550.0, lith_thick=900.0)
        for tag, res in (("FS-P1", r_500), ("FS-DT", r_250), ("NC-1", r_nc1), ("NC-4", r_nc4)):
            self.assertLess(res["rel_closure_err"], 1e-13, msg=f"{tag} closure err {res['rel_closure_err']}")
            self.assertEqual(res["eta"][0], 0.0)
        self.assertGreater(r_500["relief"], r_nc1["relief"])
        rel_dt = abs(r_250["relief"] - r_500["relief"]) / r_500["relief"]
        self.assertLess(rel_dt, 0.10)

    def test_06_pink_noise_ic_bit_identical_to_att110b_and_firewall_f1(self):
        expected_shas = {
            "s_1": "099d2f5c6e43f37e2b7033ce1a9c8381a9c826247260c80c4434c551ead73863",
            "s_2": "b88d989c68f0dfe7a98347d226d89670f61074a349cb6e54a25f5a1efbc2ae45",
            "s_3": "413eca076b9054d891a5916084ef16215e3b8f396d1073150f169cef59c44edf",
        }
        ics = {}
        for sid, sdef in R.SEED_DEFS.items():
            z1, m1 = R.generate_pink_noise_ic(sid)
            z2, _ = R.generate_pink_noise_ic(sid)
            self.assertTrue(np.array_equal(z1, z2))
            self.assertEqual(m1["sha256"], expected_shas[sid])
            self.assertEqual(m1["n_modes"], 1220)
            self.assertEqual(m1["max_abs_ring_m"], 0.0)
            self.assertLess(abs(m1["mean_int_m"]), 1e-14)
            self.assertAlmostEqual(m1["std_int_m"], 0.75, places=12)
            self.assertTrue(0.85 <= m1["iso_band"] <= 1.15)
            R.assert_firewall_zero_dem_ic(z1, np.zeros_like(z1), sid)
            ics[sid] = z1
        self.assertFalse(np.array_equal(ics["s_1"], ics["s_2"]))
        with self.assertRaises(R.GuardError):
            R.assert_firewall_zero_dem_ic(ics["s_1"] + 0.01, np.zeros_like(ics["s_1"]), "s_1")
        with self.assertRaises(R.GuardError):
            R.assert_firewall_zero_dem_ic(ics["s_1"], np.ones_like(ics["s_1"]), "s_1")

    def test_07_r2_adv01_flute_calibration_jensen_guard_and_parseval_decomp(self):
        st = R._metrics_and_r2_adv01_selftest()
        self.assertTrue(st["pass"])
        self.assertAlmostEqual(st["flute_k_minus_4"], 1.0443, places=4)
        self.assertAlmostEqual(st["flute_2p5x_fluted"], 5.8709, places=4)
        self.assertLess(st["flute_adversarial_cliff_mesa"], 1.0)
        self.assertLess(st["E_grid_iso_parseval_cardinal_diag_err"], 1e-12)

        # Verify Parseval cardinal vs diagonal discrimination cleanly
        h = w = 198
        jj, ii = np.meshgrid(np.arange(h, dtype=np.float64), np.arange(w, dtype=np.float64), indexing="ij")
        wave_card = np.sin(2.0 * math.pi * ii / 3.0)
        wave_diag = np.sin(2.0 * math.pi * (ii + jj) / (3.0 * math.sqrt(2.0)))
        dc = R.compute_e_grid_iso_decomposition(wave_card, dx=R.DX)
        dd = R.compute_e_grid_iso_decomposition(wave_diag, dx=R.DX)
        self.assertGreater(dc["cardinal_0_90_ratio"], 5.0)
        self.assertLess(dc["diagonal_45_135_ratio"], 0.1)
        self.assertGreater(dd["diagonal_45_135_ratio"], 5.0)
        self.assertLess(dd["cardinal_0_90_ratio"], 0.1)

        # Verify Jensen bias of wrong mean(ln P_2D)
        rng = np.random.default_rng(42)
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
            by_wrong.append(float(np.mean(np.log(Pr[sel]))))
        sl_w, c0_w = np.polyfit(bx, by_wrong, 1)
        fm = off & (fr > 1.0 / 200.0) & (fr <= 1.0 / 100.0)
        wrong_excess = float(np.sum(P[fm]) / np.sum(np.exp(c0_w + sl_w * np.log(k[fm]))))
        self.assertGreater(wrong_excess, 1.70)

    def test_08_adv03_unit_consistent_steep_slope_guard_fixc(self):
        cfg_p1 = R.build_arm_cfg(R.ARMS[0])
        cfg_nc1 = R.build_arm_cfg(R.ARMS[3])
        eta = np.zeros((R.NY, R.NX), dtype=np.float64)
        eta[100, 100] = 1.40 * R.DX
        H0 = np.zeros((R.NY, R.NX), dtype=np.float64)
        g_hard = R.compute_steep_slope_guard(eta, H0, np.ones((R.NY, R.NX)), cfg_p1)
        self.assertEqual(g_hard["n_4nb_gt_Sc_eff"], 0)
        self.assertGreater(g_hard["n_4nb_gt_1p25"], 0)
        self.assertEqual(g_hard["n_4nb_gt_1p55"], 0)
        g_soft = R.compute_steep_slope_guard(eta, H0, np.zeros((R.NY, R.NX)), cfg_nc1)
        self.assertGreater(g_soft["n_4nb_gt_Sc_eff"], 0)
        self.assertEqual(g_soft["cell_Sc_max_interior"], 1.25)

    def test_09_gorge_alluvium_diagnostics_and_core_breach_geometry(self):
        arm = R.ARMS[0]
        cfgv = R.build_arm_cfg(arm)
        r0, _ = R.generate_pink_noise_ic("s_1")
        out = _make_fake_solver_for_smoke()(cfgv, r0, np.zeros_like(r0), 60.0)
        eta = out["eta"].reshape((R.NY, R.NX))
        R_arr = out["R"].reshape((R.NY, R.NX))
        H_arr = out["H"].reshape((R.NY, R.NX))
        rec = R.compute_arm_metrics(arm, cfgv, r0, eta, R_arr, H_arr, out["diag"], 0.05)
        ga = rec["gorge_alluvium_diagnostics"]
        for k in (
            "off_apron_med_H_exported_m", "off_apron_med_exp_neg_H_over_Hstar",
            "lip_med_H_exported_m", "core_1to4km_soft_exposed_frac",
            "perimeter_500m_soft_share", "max_inward_soft_penetration_m",
            "spectral_cardinal_vs_diagonal",
        ):
            self.assertIn(k, ga)
            self.assertIsNotNone(ga[k], msg=f"Missing gorge_alluvium_diagnostics[{k}]")
        self.assertGreater(ga["core_1to4km_soft_exposed_frac"], 0.0)
        self.assertLessEqual(ga["core_1to4km_soft_exposed_frac"], 1.0)
        self.assertGreaterEqual(ga["perimeter_500m_soft_share"], 0.0)
        self.assertLessEqual(ga["perimeter_500m_soft_share"], 1.0)
        self.assertAlmostEqual(
            ga["off_apron_med_exp_neg_H_over_Hstar"],
            math.exp(-ga["off_apron_med_H_exported_m"] / 0.5),
            places=6,
        )
        sd = ga["spectral_cardinal_vs_diagonal"]
        self.assertAlmostEqual(sd["E_grid_iso"], rec["hygiene"]["E_grid_iso"], places=12)

    def test_10_r2_adv02_offlip_r2_adv03_xband_and_g6_zero_dead_zone(self):
        recs_ge1 = _make_supported_arm_records()
        ev1 = R.evaluate_protocol_flat_strata_v2(recs_ge1)
        self.assertEqual(ev1["verdict"], "SUPPORTED")
        self.assertEqual(ev1["branch_id"], "SUPPORTED_FLAT_STRATA_V2")
        self.assertEqual(
            ev1["gates"]["G6_polarity_and_nc4"]["G6_nc4"]["zero_dead_zone_branch_used"],
            "n_crossings_ge_1_R_ksn_up_dn",
        )
        self.assertIsNotNone(ev1["gates"]["G4_contact_ksn_and_nc1"]["G4_primary"]["FS-P1"]["R_ksn_offlip_companion_R2_ADV_02"])
        self.assertIsNotNone(ev1["gates"]["G3_xband_slope_and_nc1"]["G3_nc1"]["R_slope_xband_NC1_ridge_trimmed_companion_R2_ADV_03"])
        self.assertIsNotNone(ev1["gates"]["G3_xband_slope_and_nc1"]["G3_nc1"]["R_slope_xband_NC3_uniform_U_companion_R2_ADV_03"])

        # Zero-dead-zone NC-4 branch (n_crossings == 0)
        recs_eq0 = _make_supported_arm_records()
        nc4 = [r for r in recs_eq0 if r["arm_id"] == "NC-4"][0]
        nc4["trunks"]["n_qualifying_trunk_crossings"] = 0
        nc4["trunks"]["R_ksn_contact"] = None
        nc4["ksn_contact_step_ratio"] = None
        nc4["stratigraphy"]["hard_frac_channels_A010"] = 0.88  # vs FS-P1 0.36 -> +0.52 >= +0.30
        nc4["trunks"]["ksn_lower_half_trunks_med"] = 162.0     # vs FS-P1 100.0 -> 1.62 >= 1.50
        ev0 = R.evaluate_protocol_flat_strata_v2(recs_eq0)
        self.assertEqual(ev0["verdict"], "SUPPORTED")
        self.assertEqual(
            ev0["gates"]["G6_polarity_and_nc4"]["G6_nc4"]["zero_dead_zone_branch_used"],
            "n_crossings_eq_0_exhumed_hard_core",
        )
        nc4["trunks"]["ksn_lower_half_trunks_med"] = 147.0     # 1.47 < 1.50 -> FAIL G6_nc4
        ev0_fail = R.evaluate_protocol_flat_strata_v2(recs_eq0)
        self.assertFalse(ev0_fail["subgates"]["G6_nc4"])
        self.assertEqual(ev0_fail["branch_id"], "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION")

    def test_11_exhaustive_8192_mece_v1_bijection_and_all_5_branches(self):
        mece = R._mece_8192_exhaustive_check()
        self.assertTrue(mece["pass"])
        self.assertEqual(mece["total_states"], 8192)
        self.assertEqual(mece["branch_counts"], {
            "ABORT_NUMERICAL_INVALIDITY": 4096,
            "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION": 4032,
            "FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL": 62,
            "FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY": 1,
            "SUPPORTED_FLAT_STRATA_V2": 1,
        })
        # Verify exact 8,192-state bijection to FROZEN_V100B_CP110B_SPEC.json
        spec_b = R.strict_json_load(ROOT / R.UPSTREAM_PIN_GROUPS["cp110bc_pins"]["att110b_spec"]["path"])
        v1_mece = spec_b["frozen_design"]["mece_verdict_branches"]
        keys = [
            "G1", "G2_primary", "G2_nc2", "G3_primary", "G3_nc1",
            "G4_primary", "G4_nc1", "G5_primary", "G5_nc3",
            "G6_primary", "G6_nc4", "G7_primary", "G7_nc",
        ]
        for mask in range(1 << len(keys)):
            sg = {k: bool((mask >> i) & 1) for i, k in enumerate(keys)}
            d2 = R.classify_protocol_flat_strata_v2_branch(sg)
            eq_v1 = R.MECE_BRANCHES[d2["branch_id"]]["equivalent_v1_branch_id"]
            self.assertEqual(d2["scientific_verdict"], v1_mece[eq_v1]["scientific_verdict"])

        # All 5 concrete verdict branches
        ev = R.evaluate_protocol_flat_strata_v2(_make_supported_arm_records())
        self.assertEqual(ev["branch_id"], "SUPPORTED_FLAT_STRATA_V2")

        r1 = _make_supported_arm_records()
        r1[0]["solid_pore_closure"]["rel_closure_err"] = 5.0e-11
        self.assertEqual(R.evaluate_protocol_flat_strata_v2(r1)["branch_id"], "ABORT_NUMERICAL_INVALIDITY")

        r2 = _make_supported_arm_records()
        [r for r in r2 if r["arm_id"] == "NC-3"][0]["hygiene"]["E_grid_iso"] = 1.502
        self.assertEqual(R.evaluate_protocol_flat_strata_v2(r2)["branch_id"], "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION")

        r3 = _make_supported_arm_records()
        r3[0]["slope_xband"]["R_slope_xband"] = 1.19
        self.assertEqual(R.evaluate_protocol_flat_strata_v2(r3)["branch_id"], "FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL")

        r4 = _make_supported_arm_records()
        [r for r in r4 if r["arm_id"] == "FS-DT"][0]["ksn_contact_step_ratio"] = 2.20
        self.assertEqual(R.evaluate_protocol_flat_strata_v2(r4)["branch_id"], "FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY")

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
            "(PROTOCOL_FLAT_STRATA_V2) \u2014 NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION",
        )

    def test_13_review_manifest_budget_18_prior_tokens_and_spawned_child(self):
        gs = R.guard_selftest(ROOT)
        for k, v in gs.items():
            self.assertTrue(v, msg=f"guard_selftest[{k}] failed")
        self.assertEqual(len(R.PRIOR_VERDICT_LINES), 18)
        prior_tags = {t for t, _ in R.PRIOR_VERDICT_LINES}
        self.assertTrue({"att110b_clear", "att110b_hold", "att110c_cert"}.issubset(prior_tags))

        r0, _ = R.generate_pink_noise_ic("s_1")
        h0 = np.zeros_like(r0)
        cfgv = R.build_arm_cfg(R.ARMS[0])
        res_ok = R.run_solver_in_child(ROOT, cfgv, r0, h0, timeout_s=10.0, target=fake_child_ok)
        self.assertFalse(res_ok["timeout"])
        self.assertEqual(res_ok["rc"], 0)
        self.assertIsNone(res_ok["error"])
        self.assertEqual(res_ok["eta"].size, R.NX * R.NY)

        res_to = R.run_solver_in_child(ROOT, cfgv, r0, h0, timeout_s=0.4, target=fake_child_sleep)
        self.assertTrue(res_to["timeout"])

    def test_14_design_md_exact_cell_by_cell_parity_with_frozen_spec(self):
        md_p = HERE / R.DESIGN_NAME
        self.assertTrue(md_p.is_file())
        self.assertLessEqual(md_p.stat().st_size, 32768)
        md = md_p.read_text(encoding="utf-8")
        spec = R.strict_json_load(HERE / R.SPEC_NAME)
        fd = spec["frozen_design"]
        ev = spec["readiness_evidence"]

        # Exact banner, governance tokens, pin totals
        self.assertIn(R.BANNER, md)
        self.assertIn(R.CLEAR_VERDICT_LINE, md)
        self.assertIn(R.HOLD_VERDICT_LINE, md)
        self.assertIn(f"{ev['upstream_pins_249']['total_unique_files']}", md)
        self.assertIn(f"{ev['upstream_pins_249']['total_bytes']:,}", md)

        # Exact cell-by-cell arm table parity
        for a in fd["arms"]:
            c = a["sim_config"]
            dk = ", ".join(f"`{k}`" for k in a["diff_keys_vs_FS_P1"]) if a["diff_keys_vs_FS_P1"] else "*(baseline)*"
            expected_row = (
                f"| `{a['arm_num']}` (`T{a['trial_index']:02d}`) | **`{a['arm_id']}`** | `{a['arm_role']}` | `{a['seed_id']}` | `{a['lith_order']}` "
                f"| `{c['mech_id']}` / `{c['W_tot']:.0f}` / `{c['range_asym']:.2f}` | `{c['lith_mode']}` / `{c['lith_z_mid']:+.0f}` / `{c['lith_thick']:.0f}` / `{c['lith_K_ratio']:.2f}` "
                f"| `{a['dt_yr']:.0f}` / `{a['n_steps']}` / `{a['pcg_iter_cap']:,}` | {dk} |"
            )
            self.assertIn(expected_row, md, msg=f"Arm row mismatch in DESIGN.md: {expected_row}")

        # Exact cell-by-cell seed table parity
        for sid, sdef in fd["pink_noise_ic"]["seeds"].items():
            im = ev["pink_noise_ics"][sid]
            srow = (
                f"| `{sid}` | `{sdef['tag']}` | `{sdef['seed_uint32_hex']}` (`{sdef['seed_uint32']}`) | `{im['n_modes']}` "
                f"| `{im['min_m']:.4f}` / `{im['max_m']:.4f}` | `{im['initial_relief_m']:.4f}` | `{im['grad_med']:.5f}` | `{im['iso_band']:.4f}` | `{im['sha256'][:16]}...` |"
            )
            self.assertIn(srow, md, msg=f"Seed row mismatch in DESIGN.md: {srow}")

        # Exact cell-by-cell pin group table parity
        for gname, tbl in spec["upstream_pin_groups"].items():
            gbytes = sum(v["bytes"] for v in tbl.values())
            prow = f"| `{gname}` | `{len(tbl)}` | `{gbytes:,}` |"
            self.assertIn(prow, md, msg=f"Pin group row mismatch in DESIGN.md: {prow}")

        # All 5 MECE branches & state counts + all 70 CSV columns verbatim
        for bid, cnt in ev["mece_8192_check"]["branch_counts"].items():
            self.assertIn(f"| **`{bid}`** |", md)
            self.assertIn(f"| `{cnt}` |", md)
        for col in fd["protocol_firewall"]["dedicated_csv_columns"]:
            self.assertIn(f"`{col}`", md)

    def test_15_isolated_tmp_fake_solver_16row_csv_and_10_png_smoke(self):
        tmp = Path(tempfile.mkdtemp(prefix="cp110d_unit_smoke_"))
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                summary = R.execute_arms(tmp, ROOT, solver=_make_fake_solver_for_smoke())
            legend_warns = [w for w in caught if "No artists with labels" in str(w.message)]
            self.assertEqual(legend_warns, [], msg=f"Unexpected legend warnings: {legend_warns}")

            res_dir = tmp / "results"
            self.assertTrue(res_dir.is_dir())
            self.assertEqual(summary["solver_calls_used"], 8)
            self.assertEqual(summary["cumulative_csv_total_rows"], 16)
            self.assertLessEqual(summary["results_bytes"], R.CAPS["results_storage_bytes"])
            self.assertTrue(
                summary["protocol_evaluation"]["subgates"]["G1"],
                msg=f"G1 failed on fake solver: {summary['protocol_evaluation']['gates']['G1_hard_numerical_validity']}",
            )

            # Verify all 8 .npz files & 8 arm plates <= 3.5 MiB
            for arm in R.ARMS:
                stem = "cp110d_arm%02d_%s" % (arm["arm_num"], arm["arm_id"])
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

            # Verify 9th & 10th PNGs (V2 suite summary + cumulative 16-trial trend) <= 3.5 MiB
            for png_name in (R.SUITE_SUMMARY_PNG_NAME, R.CUMULATIVE_TREND_PNG_NAME):
                p = res_dir / png_name
                self.assertTrue(p.is_file(), msg=f"Missing PNG: {png_name}")
                self.assertLessEqual(p.stat().st_size, R.CAPS["png_bytes_each"])
                self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o644)
            self.assertEqual(len(list(res_dir.glob("*.png"))), 10)

            # Verify cumulative 16-row, 70-col CSV: rows 1-8 VERBATIM identical to certified ATT-110-C!
            v1_csv_p = ROOT / R.UPSTREAM_PIN_GROUPS["cp110bc_pins"]["att110c_trend_csv"]["path"]
            with open(v1_csv_p, "r", newline="", encoding="utf-8") as f:
                v1_rows = list(csv.reader(f))
            csv_p = res_dir / R.LEDGER_CSV_NAME
            with open(csv_p, "r", newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], R.FLAT_STRATA_CSV_COLS)
            self.assertEqual(len(rows[0]), 70)
            self.assertEqual(len(rows), 17)  # header + 16 rows
            self.assertEqual(rows[:9], v1_rows, msg="Rows 1-8 do not match certified ATT-110-C CSV verbatim!")
            for idx, r in enumerate(rows[9:], start=9):
                self.assertEqual(int(r[0]), idx)
                self.assertEqual(r[1], "ATT-110-E")
                self.assertEqual(r[2], "PROTOCOL_FLAT_STRATA_V2")
            for c in rows[0]:
                self.assertFalse(R.FORBIDDEN_KEY_RE.search(c), msg=f"Forbidden CSV col: {c}")

            # Verify failures CSV is header-only & summary JSON strict + gorge_alluvium_diagnostics present + 0 privacy hits
            fcsv = res_dir / R.FAILURES_CSV_NAME
            with open(fcsv, "r", newline="", encoding="utf-8") as f:
                self.assertEqual(list(csv.reader(f)), [R.FAIL_COLS])
            sjson = res_dir / R.SUMMARY_JSON_NAME
            parsed = R.strict_json_load(sjson)
            self.assertEqual(parsed["banner"], R.BANNER)
            self.assertEqual(len(parsed["arms"]), 8)
            for arm_r in parsed["arms"]:
                self.assertIn("gorge_alluvium_diagnostics", arm_r)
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
