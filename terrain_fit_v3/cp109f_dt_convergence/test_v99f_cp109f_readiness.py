#!/usr/bin/env python3
"""Offline readiness tests for CP109 / ATT-109-F (execution label ATT-109-G): Elder Creek Pure Numerical Timestep-Convergence Verification (dt = 500 -> 250 -> 100 yr on Locked K4 & E3).

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v test_v99f_cp109f_readiness.py
No dylib is ever loaded: ctypes.CDLL, ctypes.PyDLL, ctypes.cdll.LoadLibrary and
ctypes.LibraryLoader.LoadLibrary are hard-blocked in this process for the whole run, and
child-process tests use fake targets only. All writes go to temp dirs and are cleaned up.
This file imports only the CP109F runner (never any predecessor runner).
"""

import csv
import ctypes
import itertools
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE))
import run_v99f_cp109f_dt_convergence as R  # noqa: E402  (the CP109F runner only)


def _blocked(*a, **k):
    raise AssertionError("dylib load attempted during offline tests")


ctypes.CDLL = _blocked
ctypes.PyDLL = _blocked
ctypes.cdll.LoadLibrary = _blocked
ctypes.LibraryLoader.LoadLibrary = _blocked

ROOT = R.default_repo_root()
_CACHE = {}


def ctx():
    if "c" not in _CACHE:
        _CACHE["c"] = R.prepare_context(HERE, ROOT)
    return _CACHE["c"]


def fake_child_ok(conn, lib_abs, lib_sha, root, cfgv, R0, H0):
    conn.send({"rc": 0, "diag": {"ok": 1}, "eta": np.asarray(R0, dtype=np.float64).ravel() + 1.0,
               "load_wall_s": 0.0, "call_wall_s": 0.01, "error": None})
    conn.close()


def fake_child_sleep(conn, lib_abs, lib_sha, root, cfgv, R0, H0):
    time.sleep(30)
    conn.close()


def _solve_shobe_H_ode_py(H0, a, b, H_star, dt):
    """Exact pure-Python mirror of space_lem.cpp L37-L70 solve_shobe_H_ode (0 dylibs)."""
    if dt <= 0.0:
        return H0
    if H0 <= 1e-18 and a <= 1e-18:
        return 0.0
    if b <= 1e-18:
        return max(0.0, H0 + a * dt)
    diff = a - b
    gamma = (diff / H_star) * dt
    if abs(gamma) < 1e-8:
        arg = (b * dt / H_star) * math.exp(-H0 / H_star)
        return max(0.0, H0 + H_star * math.log1p(arg))
    if gamma > 0.0:
        ratio = b / diff
        term = ratio * math.exp(-H0 / H_star) * (-math.expm1(-gamma))
        return max(0.0, H0 + diff * dt + H_star * math.log1p(max(0.0, term)))
    x1 = (H0 / H_star) + gamma
    c2 = (b / (b - a)) * (-math.expm1(gamma))
    if c2 <= 1e-300:
        return max(0.0, H_star * x1)
    if x1 < 100.0:
        val = math.exp(x1) + c2
        return (H_star * math.log(val)) if val > 1.0 else 0.0
    x2 = math.log(c2)
    m = max(x1, x2)
    lse = m + math.log1p(math.exp(-abs(x1 - x2)))
    return max(0.0, H_star * lse)


def _mirror_multistep_imfd_space(R_in, H_in, Q, Lc, K_r, K_s, omega_c, uniform_U,
                                 n_steps, duration_yr=150000.0, gs_iters=6,
                                 phi=0.3, F_f=0.2, V_set=1.0, H_star=0.5, dA=625.0):
    """Pure-Python multi-step mirror of space_lem.cpp dt = duration_yr / n_steps (L2206-L2282),
    mech_id==5 uplift (L417-L421, L747-L751, L2208-L2221), and IMFD SPACE fluvial step (L1505-L1700)
    on a 1D downstream cascade (index 0 = fixed Dirichlet outlet with zero uplift)."""
    N = len(R_in)
    R_arr = [float(x) for x in R_in]
    H = [float(x) for x in H_in]
    eta = [R_arr[i] + H[i] for i in range(N)]
    one_m_phi = 1.0 - phi
    inv_one_m_phi = 1.0 / one_m_phi
    one_m_Ff = 1.0 - F_f
    inv_H_star = 1.0 / H_star
    omega_w = 0.1 * omega_c
    has_omega = omega_c > 1e-15
    dt = float(duration_yr) / float(n_steps)
    val_tot = float(uniform_U) * float(duration_yr)
    tect_lin = [0.0 if i == 0 else val_tot for i in range(N)]
    w_prev = [0.0] * N
    M_init = sum((R_arr[i] + one_m_phi * H[i]) * dA for i in range(N))
    tot_tect = tot_rock = tot_fines = tot_fluv_out = 0.0
    Qm = [math.sqrt(Q[i]) for i in range(N)]
    f_trap = [(V_set * dA) / (Q[i] + V_set * dA) for i in range(N)]

    for step in range(1, int(n_steps) + 1):
        frac = float(step) / float(n_steps)
        for c in range(N):
            w_curr = frac * tect_lin[c]
            dw = w_curr - w_prev[c]
            w_prev[c] = w_curr
            if dw != 0.0:
                R_arr[c] += dw
                eta[c] = R_arr[c] + H[c]
                tot_tect += dw * dA
        eta_trial = list(eta)
        theta_bar = [math.exp(-H[i] * inv_H_star) if H[i] > 1e-15 else 1.0 for i in range(N)]
        H_new = list(H)
        Qs_in = [0.0] * N
        Qs_out = [0.0] * N
        slope_arr = [0.0] * N
        dEr_arr = [0.0] * N
        for c in range(N - 1, -1, -1):
            Qs_in[c] = Qs_out[c + 1] if c + 1 < N else 0.0
            if c == 0:
                Qs_out[c] = Qs_in[c]
                continue
            S0 = max(0.0, (eta[c] - eta[c - 1]) / Lc)
            Er = K_r * Qm[c] * S0 * theta_bar[c]
            Es = K_s * Qm[c] * S0 * (1.0 - theta_bar[c])
            Qs_out[c] = max(0.0, (Qs_in[c] + (one_m_Ff * Er + Es) * dA) * (1.0 - f_trap[c]))
        for p in range(max(2, gs_iters)):
            eta_prev = list(eta_trial)
            for c in range(N):
                if c == 0:
                    eta_trial[c] = eta[c]
                    slope_arr[c] = 0.0
                    continue
                eta_dn = eta_trial[c - 1]
                Kr_eff = K_r
                if has_omega:
                    S_old = max(0.0, (eta_prev[c] - eta_dn) / Lc)
                    sp = Qm[c] * S_old
                    psi = R._softplus_cpp(sp - omega_c, omega_w)
                    Kr_eff *= max(0.0, min(1.0, psi / sp)) if sp > 1e-18 else 0.0
                th = theta_bar[c]
                f_t = f_trap[c]
                K_net = (Kr_eff * th * (1.0 - f_t * one_m_Ff * inv_one_m_phi)
                         + K_s * (1.0 - th) * (1.0 - f_t) * inv_one_m_phi)
                B_imp = (f_t * inv_one_m_phi / dA) * (Qs_in[c] * dt)
                if K_net >= 0.0:
                    A_imp = (K_net * Qm[c] * dt) / Lc
                    eta_new_c = (eta[c] + B_imp + A_imp * eta_dn) / (1.0 + A_imp)
                    if eta_new_c < eta_dn:
                        eta_new_c = eta[c] + B_imp
                else:
                    S_old = max(0.0, (eta_prev[c] - eta_dn) / Lc)
                    eta_new_c = eta[c] + B_imp - K_net * Qm[c] * S_old * dt
                eta_trial[c] = eta_new_c
                slope_arr[c] = max(0.0, (eta_new_c - eta_dn) / Lc)
            max_deta = 0.0
            for c in range(N - 1, -1, -1):
                Qs_in[c] = Qs_out[c + 1] if c + 1 < N else 0.0
                if c == 0:
                    Qs_out[c] = Qs_in[c]
                    continue
                sp_c = Qm[c] * slope_arr[c]
                psi_r = R._softplus_cpp(sp_c - omega_c, omega_w) if has_omega else sp_c
                th = theta_bar[c]
                f_t = f_trap[c]
                Er_rate = K_r * psi_r * th
                Es_cap = K_s * sp_c
                Es_rate = Es_cap * (1.0 - th)
                Ds_eff = (f_t / dA) * (Qs_in[c] + (one_m_Ff * Er_rate + Es_rate) * dA)
                if Ds_eff <= 1e-18 and H[c] <= 1e-18:
                    H_next, th_next = 0.0, 1.0
                else:
                    H_next = _solve_shobe_H_ode_py(H[c], Ds_eff * inv_one_m_phi, Es_cap * inv_one_m_phi, H_star, dt)
                    dH = H_next - H[c]
                    Es_cap_dt = Es_cap * dt
                    if Es_cap_dt > 1e-15:
                        Es_bar_dt = max(0.0, min(Es_cap_dt, Ds_eff * dt - one_m_phi * dH))
                        th_next = max(0.0, min(1.0, 1.0 - Es_bar_dt / Es_cap_dt))
                    else:
                        th_next = math.exp(-0.5 * (H[c] + H_next) * inv_H_star)
                H_new[c] = H_next
                theta_bar[c] = th_next
                dEr_arr[c] = K_r * psi_r * th_next * dt
                dH = H_next - H[c]
                Qs_out[c] = max(0.0, Qs_in[c] + ((one_m_Ff * dEr_arr[c] - one_m_phi * dH) * dA) / dt)
                max_deta = max(max_deta, abs(eta_trial[c] - eta_prev[c]))
            if p >= 1 and max_deta < 1e-4:
                break
        for c in range(N - 1, -1, -1):
            Qs_in[c] = Qs_out[c + 1] if c + 1 < N else 0.0
            if c == 0:
                tot_fluv_out += Qs_in[c] * dt
                Qs_out[c] = Qs_in[c]
                continue
            dEr = max(0.0, dEr_arr[c])
            dH = max(-H[c], H_new[c] - H[c])
            avail_solid = Qs_in[c] * dt + one_m_Ff * dEr * dA
            max_dH = avail_solid * (inv_one_m_phi / dA)
            if dH > max_dH:
                dH = max_dH
            Qs_out[c] = max(0.0, (avail_solid - one_m_phi * dH * dA) / dt)
            R_arr[c] -= dEr
            H[c] = max(0.0, H[c] + dH)
            eta[c] = R_arr[c] + H[c]
            tot_rock += dEr * dA
            tot_fines += F_f * dEr * dA

    M_final = sum((R_arr[i] + one_m_phi * H[i]) * dA for i in range(N))
    dM_obs = M_final - M_init
    dM_exp = tot_tect - tot_fines - tot_fluv_out
    denom = max(1.0, abs(tot_tect) + tot_rock + abs(tot_fluv_out))
    return {
        "eta": np.asarray(eta, dtype=np.float64),
        "R": np.asarray(R_arr, dtype=np.float64),
        "H": np.asarray(H, dtype=np.float64),
        "total_tectonic_solid_m3": tot_tect,
        "rel_closure_err": abs(dM_obs - dM_exp) / denom,
    }


class TestPins(unittest.TestCase):
    def test_all_193_upstream_pins_match_and_unique(self):
        tables = (
            R.verify_pins(ROOT),
            R.verify_ab_pins(ROOT),
            R.verify_cd_pins(ROOT),
            R.verify_ef_pins(ROOT),
            R.verify_gh_pins(ROOT),
            R.verify_ij_pins(ROOT),
            R.verify_kl_pins(ROOT),
            R.verify_mn_pins(ROOT),
            R.verify_cp109a_pins(ROOT),
            R.verify_cp109b_r1_pins(ROOT),
            R.verify_cp109bc_pins(ROOT),
            R.verify_cp109de_pins(ROOT),
        )
        self.assertEqual(tuple(len(x) for x in tables), (7, 21, 20, 19, 19, 19, 19, 19, 6, 6, 19, 19))
        all_paths = [v["path"] for tbl in tables for v in tbl.values()]
        self.assertEqual(len(all_paths), 193)
        self.assertEqual(len(set(all_paths)), 193)
        self.assertEqual(R.CP109DE_PINS["att109e_trend_csv"]["sha256"],
                         "267eded781bf89cd151dc3a725c89b0d52a3cfacea38882cd69794b445524c6d")
        self.assertEqual(R.CP109DE_PINS["att109e_run_summary"]["sha256"],
                         "0b52a896fc292b0b4ce6c49f1ddca883b687ecb0dcdd05f90d7844a4ee6313e9")
        self.assertEqual(R.CP109DE_PINS["att109e_outcome_audit"]["sha256"],
                         "ec4503d04023c12fd66aecda9c54340faaefb26c55ccc0542a66be3058b5265f")
        self.assertEqual(R.CP109DE_PINS["att109d_readiness_review"]["sha256"],
                         "42ede2ae040ef71e56d05a6f1e8543fd32ac399d4a731b9ffe4f0496d91ccb87")

    def test_pin_mismatch_fails_closed(self):
        saved = R.CP109DE_PINS["att109e_trend_csv"]["sha256"]
        try:
            R.CP109DE_PINS["att109e_trend_csv"]["sha256"] = "0" * 64
            with self.assertRaises(R.GuardError):
                R.read_att109e_trend(ROOT)
        finally:
            R.CP109DE_PINS["att109e_trend_csv"]["sha256"] = saved

    def test_denylist(self):
        all_pins = (list(R.PINS.values()) + list(R.AB_PINS.values())
                    + list(R.CD_PINS.values()) + list(R.EF_PINS.values())
                    + list(R.GH_PINS.values()) + list(R.IJ_PINS.values())
                    + list(R.KL_PINS.values()) + list(R.MN_PINS.values())
                    + list(R.CP109A_PINS.values()) + list(R.CP109B_R1_PINS.values())
                    + list(R.CP109BC_PINS.values()) + list(R.CP109DE_PINS.values()))
        self.assertEqual(len(all_pins), 193)
        for p in all_pins:
            R.check_denylist(p["path"])
        for bad in ("x/sealed/y", "Notch_data", "CASE_F", "round5", "dem_40m.npz"):
            with self.assertRaises(R.GuardError):
                R.check_denylist(bad)


class TestTargetsAndBand(unittest.TestCase):
    def test_target_and_icbc_identity_without_local_npz(self):
        self.assertEqual(list(HERE.glob("*.npz")), [])
        ti = ctx()["target_identity"]
        for k in ("obs", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH",
                  "IC_exact", "IC_BC_exact", "M_BAND_CHANGED_exact", "holdout_subbasins_exact"):
            self.assertTrue(ti[k], k)
        self.assertEqual(ti["IC_max_abs_diff_m"], 0.0)
        a = ctx()["arrs"]
        self.assertEqual(int(a["M_HOLD_WEST"].sum()), 3199)
        self.assertEqual(int(a["M_HOLD_EAST"].sum()), 5753)
        self.assertTrue(np.array_equal(a["M_HOLD_WEST"] | a["M_HOLD_EAST"], a["M_HOLD"]))
        self.assertFalse(np.any(a["M_HOLD_WEST"] & a["M_HOLD_EAST"]))

    def test_band_invariants_and_bbox_equality(self):
        a = ctx()["arrs"]
        b = R.band_invariants(a)
        self.assertTrue(b["pass"], b)
        self.assertEqual(b["band_cells"], 9264)
        self.assertEqual(b["band_cells_in_M_BASIN"], 0)
        self.assertGreaterEqual(b["min_band_to_basin_distance_m"], 475.0)
        self.assertTrue(b["icbc_equals_ic_on_M_BASIN"])
        self.assertTrue(b["icbc_equals_obs_on_edge_ring"])
        rmin, rmax, cmin, cmax = ctx()["obs_striping"]["bbox_rc"]
        self.assertEqual([rmin, rmax, cmin, cmax], [27, 241, 44, 292])
        self.assertTrue(np.array_equal(a["IC_BC"][rmin:rmax + 1, cmin:cmax + 1],
                                       a["IC"][rmin:rmax + 1, cmin:cmax + 1]))


class TestPredecessorsAndMetrics(unittest.TestCase):
    def test_b0_and_all_36_predecessors_exact_parity(self):
        c = ctx()
        self.assertEqual(R.metrics_match_trend_row(c["b0"], c["seed"][0]), [])
        self.assertEqual(c["b0_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["b0_summary_parity"]["att108b_selected_trial_index"], 4)
        self.assertEqual(c["d_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["d_summary_parity"]["att108d_selected_trial_index"], 8)
        self.assertEqual(c["f_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["f_summary_parity"]["att108f_selected_trial_index"], 12)
        self.assertEqual(c["f_summary_parity"]["E3_max_H_final_m"], R.E3_MAX_H_FINAL_REF_M)
        self.assertEqual(c["h_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["h_summary_parity"]["att108h_selected_trial_index"], 17)
        self.assertEqual(c["h_summary_parity"]["F4_max_H_final_m"], R.F4_MAX_H_FINAL_REF_M)
        self.assertEqual(c["j_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["j_summary_parity"]["att108j_selected_trial_index"], 20)
        self.assertEqual(c["j_summary_parity"]["G4_max_H_final_m"], R.G4_MAX_H_FINAL_REF_M)
        self.assertEqual(c["l_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["l_summary_parity"]["att108l_selected_trial_index"], 24)
        self.assertEqual(c["n_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["n_summary_parity"]["att108n_selected_trial_index"], 28)
        self.assertEqual(c["c109_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["c109_summary_parity"]["att109c_selected_trial_index"], 33)
        self.assertEqual(c["c109_summary_parity"]["J4_max_H_final_m"], R.J4_MAX_H_FINAL_REF_M)
        self.assertEqual(c["e109_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["e109_summary_parity"]["att109e_selected_trial_index"], 37)
        self.assertEqual(c["e109_summary_parity"]["att109e_H_UPLIFT_OMEGA_DHILL_verdict"], "SUPPORTED")
        self.assertEqual(c["e109_summary_parity"]["att109e_fallback_branch"], "SUPPORTED")
        self.assertEqual(c["e109_summary_parity"]["K4_max_H_final_m"], R.K4_MAX_H_FINAL_REF_M)
        self.assertEqual(len(c["hist_density_by_idx"]), 37)
        for kr in R.KR_GRID:
            for ref in (c["b_ref"], c["d_ref"], c["f_ref"], c["h_ref"], c["j_ref"],
                        c["l_ref"], c["n_ref"], c["c109_ref"], c["e109_ref"]):
                rv = ref[kr]
                self.assertEqual(R.metrics_match_trend_row(rv["metrics"], c["seed"][rv["index"] - 1]), [])
        # Exact locked K4 & E3 parent reference values
        self.assertEqual(c["e109_ref"][3.0e-5]["metrics"]["M_CAL"]["rmse_m"], R.K4_M_CAL_RMSE_REF_M)
        self.assertEqual(c["f_ref"][1.0e-5]["metrics"]["M_CAL"]["rmse_m"], R.E3_M_CAL_RMSE_REF_M)
        self.assertEqual(c["d_ref"][3.0e-5]["striping"]["grid_orient_energy_ratio"], R.D4_E_GRID_ISO_REF)
        self.assertEqual(0.75 * c["d_ref"][3.0e-5]["striping"]["grid_orient_energy_ratio"], R.E_GRID_ISO_K4_MAX)

    def test_exact_rank_matched_bounds_across_37_trials(self):
        rb = ctx()["rm_diff_bounds_37_trials"]
        self.assertEqual(rb["n_historical_trials"], 37)
        self.assertTrue(rb["within_frozen_bounds"])
        self.assertLessEqual(rb["max_abs_diff_M_HOLD"], 0.0051)
        self.assertAlmostEqual(rb["max_abs_diff_M_HOLD"], 0.005022, places=6)
        self.assertIn("F1", rb["max_abs_diff_M_HOLD_trial"])
        self.assertLessEqual(rb["max_abs_diff_all_5_masks"], 0.0090)
        self.assertAlmostEqual(rb["max_abs_diff_all_5_masks"], 0.008944, places=6)
        self.assertIn("G2", rb["max_abs_diff_all_5_masks_trial_mask"])

    def test_solid_pore_closure_and_dynamic_diffusion_substeps(self):
        r0 = ctx()["arrs"]["IC_BC"]
        se = R.strict_json_load(ROOT / R.CP109DE_PINS["att109e_run_summary"]["path"])
        for t in se["trials"]:
            z = R.att109e_eta(ROOT, t["index"])
            cl = R.compute_solid_pore_closure(z, r0, t["diag"])
            da300 = R.diffusion_substeps_audit(t["diag"])
            da_dyn = R.diffusion_substeps_audit_for_steps(t["diag"], 300)
            self.assertTrue(cl["complete_diag_budget"])
            self.assertLess(cl["rel_closure_err"], 1e-13)
            self.assertTrue(da300["within_cap"])
            self.assertEqual(da_dyn["pcg_iter_cap"], 288000)
            self.assertEqual(da_dyn["pcg_warn_half_cap"], 144000)
            self.assertTrue(da_dyn["strict_lt_cap"])
            self.assertFalse(da_dyn["warning_ge_50pct"])
        # Dynamic cap checks at n_steps = 600 and 1500
        d600_ok = R.diffusion_substeps_audit_for_steps({"total_diff_substeps": 575999}, 600)
        d600_sat = R.diffusion_substeps_audit_for_steps({"total_diff_substeps": 576000}, 600)
        self.assertEqual((d600_ok["pcg_iter_cap"], d600_ok["pcg_warn_half_cap"]), (576000, 288000))
        self.assertTrue(d600_ok["strict_lt_cap"] and d600_ok["warning_ge_50pct"])
        self.assertFalse(d600_sat["strict_lt_cap"])
        d1500_ok = R.diffusion_substeps_audit_for_steps({"total_diff_substeps": 1439999}, 1500)
        d1500_sat = R.diffusion_substeps_audit_for_steps({"total_diff_substeps": 1440000}, 1500)
        self.assertEqual((d1500_ok["pcg_iter_cap"], d1500_ok["pcg_warn_half_cap"]), (1440000, 720000))
        self.assertTrue(d1500_ok["strict_lt_cap"] and d1500_ok["warning_ge_50pct"])
        self.assertFalse(d1500_sat["strict_lt_cap"])


class TestDtConvergencePhysicsAndOrderMirror(unittest.TestCase):
    def test_cauchy_convergence_controls_and_richardson_order(self):
        c = ctx()
        self.assertTrue(R.striping_sanity_controls(c["arrs"], c["obs_topo"])["pass"])
        self.assertTrue(R.fluting_sanity_controls(c["arrs"], c["obs_fluting"])["pass"])
        self.assertTrue(R.channel_density_sanity_controls(
            c["arrs"], c["obs_topo"], c["all_masks"], c["f_ref"], c["h_ref"])["pass"])
        cc = R.cauchy_convergence_sanity_controls(c["arrs"], c["all_masks"])
        self.assertTrue(cc["pass"], cc)
        # Verify exact Richardson ratios for p = 0.5, 1.0, 2.0
        for p_true in (0.5, 1.0, 1.5, 2.0):
            d01 = (500.0 ** p_true) - (250.0 ** p_true)
            d12 = (250.0 ** p_true) - (100.0 ** p_true)
            est = R.estimate_effective_convergence_order(d01, d12)
            self.assertTrue(est["monotone_shrinking"])
            self.assertAlmostEqual(est["p_eff"], p_true, places=10)
        # Edge cases: zero coarse diff, zero fine diff
        self.assertIsNone(R.estimate_effective_convergence_order(0.0, 0.0)["cauchy_ratio"])
        self.assertEqual(R.estimate_effective_convergence_order(1.0, 0.0)["cauchy_ratio"], 0.0)
        self.assertIsNone(R.estimate_effective_convergence_order(1.0, 0.0)["p_eff"])

    def test_offline_3level_dt_refinement_mirror_K4_and_E3(self):
        """Pure-Python 3-level dt = 500 -> 250 -> 100 yr convergence mirror (0 dylibs)
        verifying exact tectonic volume invariance, Dirichlet outlet invariance, <1e-13 closure,
        and monotonic ~O(dt^1) Cauchy convergence for both K4-like and E3-like cascades."""
        Lc = 25.0
        Q = [1.0e6, 5.0e5, 6.25e4, 4.0e3, 6.25e2]
        R_init = [0.0, 3.0, 7.0, 13.0, 22.0]
        H_init = [0.0, 0.05, 0.20, 0.50, 0.0]
        for label, kr, om, u_rate in (
            ("K4_like", 3.0e-5, 30.0, 3.0e-4),
            ("E3_like", 1.0e-5, 0.0, 1.5e-4),
        ):
            r500 = _mirror_multistep_imfd_space(R_init, H_init, Q, Lc, kr, kr, om, u_rate, n_steps=300)
            r250 = _mirror_multistep_imfd_space(R_init, H_init, Q, Lc, kr, kr, om, u_rate, n_steps=600)
            r100 = _mirror_multistep_imfd_space(R_init, H_init, Q, Lc, kr, kr, om, u_rate, n_steps=1500)
            exp_tect = 4.0 * u_rate * 150000.0 * 625.0
            for res in (r500, r250, r100):
                self.assertAlmostEqual(res["total_tectonic_solid_m3"], exp_tect, places=6, msg=label)
                self.assertEqual(res["eta"][0], R_init[0], msg=label)
                self.assertLess(res["rel_closure_err"], 1e-13, msg=label)
            d01 = float(np.sqrt(np.mean((r250["eta"] - r500["eta"]) ** 2)))
            d12 = float(np.sqrt(np.mean((r100["eta"] - r250["eta"]) ** 2)))
            self.assertGreater(d01, 0.0, msg=label)
            self.assertLess(d12, d01, msg=label)
            est = R.estimate_effective_convergence_order(d01, d12)
            self.assertTrue(est["monotone_shrinking"], msg=label)
            self.assertIsNotNone(est["p_eff"], msg=label)
            self.assertGreater(est["p_eff"], 0.7, msg=label)
            self.assertLess(est["p_eff"], 1.3, msg=label)


class TestHDtConvergenceClausesAndMeceFallback(unittest.TestCase):
    def _mk_trial(self, idx, fam, n_steps, rmse_cal, bias_cal=0.8, dd_basin=1.10, rm_cal=0.37,
                  flute=1.85, e_iso=1.08, n4nb=0, max_h=9.1, rel_cl=1e-13,
                  substeps=25000, edge_ok=True, comp=True, diag_ok=1):
        kr = 3.0e-5 if fam == "K4" else 1.0e-5
        if not comp:
            return {"index": idx, "id": "L%d" % (idx - 37), "parent_family": fam, "K_r": kr,
                    "n_steps": n_steps, "comparable": False, "diag": {"ok": diag_ok}, "reason": "crashed"}
        da = R.diffusion_substeps_audit_for_steps({"total_diff_substeps": substeps}, n_steps)
        return {
            "index": idx, "id": R.TRIALS[idx - 38]["id"], "parent_family": fam, "K_r": kr,
            "n_steps": n_steps, "comparable": True,
            "diag": {"ok": diag_ok, "max_H_final": max_h, "total_diff_substeps": substeps},
            "metrics": {
                "M_CAL": {"rmse_m": rmse_cal, "bias_m": bias_cal, "f1": 0.34},
                "M_BASIN": {"dd_ratio": dd_basin},
            },
            "channel_density": {"M_CAL": {"rank_matched_f1_50m": rm_cal}},
            "fluting_4_8": {"flute_ratio_4_8": flute, "flute_ratio_4_8_masked_basin": flute * 0.70},
            "striping": {"grid_orient_energy_ratio": e_iso},
            "steep_relief": {"basin_count_slope_4nb_gt_Scrit": n4nb, "basin_count_slope_cgrad_gt_Scrit": 0},
            "extra": {"edge_ring_equals_init": edge_ok},
            "solid_pore_closure": {"complete_diag_budget": True, "rel_closure_err": rel_cl},
            "diffusion_substeps_audit": da,
        }

    def _mk_cauchy(self, d01=1.2, d12=0.7):
        return {
            "K4_family": {
                "cauchy_500_to_250": {"M_BASIN": {"rms_diff_m": d01}},
                "cauchy_250_to_100": {"M_BASIN": {"rms_diff_m": d12}},
            },
        }

    def _base_4_passing(self):
        return [
            self._mk_trial(38, "K4", 600, 43.80, substeps=30000),
            self._mk_trial(39, "K4", 1500, 43.85, bias_cal=0.9, dd_basin=1.11, rm_cal=0.370,
                           flute=1.87, e_iso=1.09, n4nb=0, max_h=9.2, substeps=70000),
            self._mk_trial(40, "E3", 600, 46.65, bias_cal=-2.8, dd_basin=1.10, rm_cal=0.352, substeps=20000),
            self._mk_trial(41, "E3", 1500, 46.70, bias_cal=-2.9, dd_basin=1.10, rm_cal=0.351, substeps=48000),
        ]

    def test_supported_and_every_clause_boundary(self):
        c = ctx()
        d_ref, f_ref = c["d_ref"], c["f_ref"]
        res = R.evaluate_h_dt_convergence(self._base_4_passing(), d_ref, f_ref, self._mk_cauchy(1.2, 0.7))
        self.assertEqual(res["verdict"], "SUPPORTED")
        self.assertEqual(res["fallback_decision"]["branch"], "SUPPORTED")
        self.assertEqual(res["selected_trial_index"], 38)

        # Clause 1a strict < boundary: d12 == d01 fails -> FALSIFIED_F_CAUCHY_DIVERGE
        r1a = R.evaluate_h_dt_convergence(self._base_4_passing(), d_ref, f_ref, self._mk_cauchy(1.2, 1.2))
        self.assertEqual(r1a["verdict"], "FALSIFIED")
        self.assertEqual(r1a["fallback_decision"]["branch"], "FALSIFIED_F_CAUCHY_DIVERGE")

        # Clause 1b <= 5.0 boundary: 5.0 passes (with d01=6.0); 5.0001 fails
        self.assertEqual(
            R.evaluate_h_dt_convergence(self._base_4_passing(), d_ref, f_ref, self._mk_cauchy(6.0, 5.0))["verdict"],
            "SUPPORTED")
        r1b = R.evaluate_h_dt_convergence(self._base_4_passing(), d_ref, f_ref, self._mk_cauchy(6.0, 5.0001))
        self.assertEqual(r1b["verdict"], "FALSIFIED")
        self.assertEqual(r1b["fallback_decision"]["branch"], "FALSIFIED_F_CAUCHY_DIVERGE")

        # Clause 2 sub-clauses 2a..2g exact boundaries -> FALSIFIED_F_K4_CRITERIA_LOST
        for mutator, sub_key in (
            (lambda a: a[1]["metrics"]["M_CAL"].__setitem__("rmse_m", R.E3_M_CAL_RMSE_REF_M), "2a_M_CAL_rmse_L2"),
            (lambda a: a[3]["metrics"]["M_CAL"].__setitem__("rmse_m", 43.85), "2a_M_CAL_rmse_L2"),
            (lambda a: a[1]["metrics"]["M_CAL"].__setitem__("bias_m", 10.0), "2b_M_CAL_abs_bias_L2"),
            (lambda a: a[1]["metrics"]["M_CAL"].__setitem__("bias_m", -10.0), "2b_M_CAL_abs_bias_L2"),
            (lambda a: a[1]["fluting_4_8"].__setitem__("flute_ratio_4_8", 2.0001), "2c_flute_ratio_4_8_L2"),
            (lambda a: a[1]["striping"].__setitem__("grid_orient_energy_ratio", R.E_GRID_ISO_K4_MAX + 1e-6), "2d_E_grid_iso_L2"),
            (lambda a: a[0]["steep_relief"].__setitem__("basin_count_slope_4nb_gt_Scrit", 14), "2e_steep_L1_L2_and_max_H_L2"),
            (lambda a: a[1]["steep_relief"].__setitem__("basin_count_slope_4nb_gt_Scrit", 14), "2e_steep_L1_L2_and_max_H_L2"),
            (lambda a: a[1]["diag"].__setitem__("max_H_final", R.F4_MAX_H_FINAL_REF_M), "2e_steep_L1_L2_and_max_H_L2"),
            (lambda a: a[1]["metrics"]["M_BASIN"].__setitem__("dd_ratio", 0.7499), "2f_Dd_ratio_basin_L2"),
            (lambda a: a[1]["metrics"]["M_BASIN"].__setitem__("dd_ratio", 1.2501), "2f_Dd_ratio_basin_L2"),
            (lambda a: a[1]["channel_density"]["M_CAL"].__setitem__("rank_matched_f1_50m", R.E3_M_CAL_RMF1_REF), "2g_M_CAL_rank_matched_f1_L2"),
            (lambda a: a[3]["channel_density"]["M_CAL"].__setitem__("rank_matched_f1_50m", 0.370), "2g_M_CAL_rank_matched_f1_L2"),
        ):
            ts = self._base_4_passing()
            mutator(ts)
            rx = R.evaluate_h_dt_convergence(ts, d_ref, f_ref, self._mk_cauchy())
            self.assertEqual(rx["verdict"], "FALSIFIED", sub_key)
            self.assertFalse(rx["clauses"]["clause_2_preserve_all_7_K4_criteria_at_dt100"]["subclauses"][sub_key]["pass"], sub_key)
            self.assertEqual(rx["fallback_decision"]["branch"], "FALSIFIED_F_K4_CRITERIA_LOST", sub_key)

        # Clause 3 exact >= 1.50 m boundary -> FALSIFIED_F_MARGIN_VANISHED when C1 & C2 pass
        ts = self._base_4_passing()
        ts[1]["metrics"]["M_CAL"]["rmse_m"] = 45.00
        ts[3]["metrics"]["M_CAL"]["rmse_m"] = 46.50
        self.assertEqual(
            R.evaluate_h_dt_convergence(ts, d_ref, f_ref, self._mk_cauchy())["verdict"], "SUPPORTED")
        ts[3]["metrics"]["M_CAL"]["rmse_m"] = 46.4999
        r3 = R.evaluate_h_dt_convergence(ts, d_ref, f_ref, self._mk_cauchy())
        self.assertEqual(r3["verdict"], "FALSIFIED")
        self.assertTrue(r3["clauses"]["clause_1_monotonic_cauchy_convergence_K4"]["pass"])
        self.assertTrue(r3["clauses"]["clause_2_preserve_all_7_K4_criteria_at_dt100"]["pass"])
        self.assertFalse(r3["clauses"]["clause_3_K4_margin_over_E3_preserved_at_dt100"]["pass"])
        self.assertEqual(r3["fallback_decision"]["branch"], "FALSIFIED_F_MARGIN_VANISHED")

    def test_exhaustive_mece_6_branches_and_dynamic_pcg_hard_validity(self):
        c = ctx()
        d_ref, f_ref = c["d_ref"], c["f_ref"]
        # Exhaustive 2^3 = 8 combinations of (c1, c2, c3) under all_4_hard_valid=True
        seen_branches = set()
        for c1_ok, c2_ok, c3_ok in itertools.product((True, False), repeat=3):
            ts = self._base_4_passing()
            cauchy = self._mk_cauchy(1.2, 0.7 if c1_ok else 1.5)
            if not c2_ok:
                ts[1]["fluting_4_8"]["flute_ratio_4_8"] = 2.5
            if not c3_ok:
                ts[1]["metrics"]["M_CAL"]["rmse_m"] = 45.20
                ts[3]["metrics"]["M_CAL"]["rmse_m"] = 46.20  # 1.0 m < 1.50 m, yet L2 < L4 & < E3_500
            r = R.evaluate_h_dt_convergence(ts, d_ref, f_ref, cauchy)
            br = r["fallback_decision"]["branch"]
            seen_branches.add(br)
            if c1_ok and c2_ok and c3_ok:
                self.assertEqual((r["verdict"], br), ("SUPPORTED", "SUPPORTED"))
            elif not c1_ok:
                self.assertEqual((r["verdict"], br), ("FALSIFIED", "FALSIFIED_F_CAUCHY_DIVERGE"))
            elif not c2_ok:
                self.assertEqual((r["verdict"], br), ("FALSIFIED", "FALSIFIED_F_K4_CRITERIA_LOST"))
            else:
                self.assertEqual((r["verdict"], br), ("FALSIFIED", "FALSIFIED_F_MARGIN_VANISHED"))
        self.assertEqual(seen_branches, {
            "SUPPORTED", "FALSIFIED_F_CAUCHY_DIVERGE",
            "FALSIFIED_F_K4_CRITERIA_LOST", "FALSIFIED_F_MARGIN_VANISHED",
        })

        # Dynamic PCG strict < boundary on L1 (576,000) and L2 (1,440,000)
        ts = self._base_4_passing()
        ts[0]["diag"]["total_diff_substeps"] = 575999
        ts[0]["diffusion_substeps_audit"] = R.diffusion_substeps_audit_for_steps(ts[0]["diag"], 600)
        ts[1]["diag"]["total_diff_substeps"] = 1439999
        ts[1]["diffusion_substeps_audit"] = R.diffusion_substeps_audit_for_steps(ts[1]["diag"], 1500)
        r_ok = R.evaluate_h_dt_convergence(ts, d_ref, f_ref, self._mk_cauchy())
        self.assertEqual(r_ok["verdict"], "SUPPORTED")
        self.assertTrue(r_ok["hard_numerical_validity_per_trial"]["38"]["pcg_warning_ge_50pct"])
        self.assertTrue(r_ok["hard_numerical_validity_per_trial"]["39"]["pcg_warning_ge_50pct"])

        ts[1]["diag"]["total_diff_substeps"] = 1440000
        ts[1]["diffusion_substeps_audit"] = R.diffusion_substeps_audit_for_steps(ts[1]["diag"], 1500)
        r_sat = R.evaluate_h_dt_convergence(ts, d_ref, f_ref, self._mk_cauchy())
        self.assertEqual((r_sat["verdict"], r_sat["fallback_decision"]["branch"]), ("FALSIFIED", "FALSIFIED_F_NUM"))

        # Any crashed required trial (L1..L4) -> NOT_TESTABLE
        for crash_i in range(4):
            ts_c = self._base_4_passing()
            fam = R.TRIALS[crash_i]["parent_family"]
            ns = R.TRIALS[crash_i]["n_steps"]
            ts_c[crash_i] = self._mk_trial(38 + crash_i, fam, ns, 0.0, comp=False, diag_ok=0)
            rc = R.evaluate_h_dt_convergence(ts_c, d_ref, f_ref, self._mk_cauchy())
            self.assertEqual((rc["verdict"], rc["fallback_decision"]["branch"]),
                             ("NOT_TESTABLE", "NOT_TESTABLE"), crash_i)


class TestParityAndAbi(unittest.TestCase):
    def test_spec_and_config_parity_with_all_9_predecessors(self):
        sp = R.spec_parity_with_predecessors(ROOT)
        self.assertTrue(sp["pass"], sp)
        self.assertTrue(sp["engine_fixed_equals_att109d_K4_parent"])
        self.assertTrue(sp["engine_fixed_E3_equals_att108e_E3_parent"])
        self.assertTrue(sp["predecessor_kr_grids_equal"])
        self.assertTrue(sp["att109f_trial_specs_exact"])
        for t in R.TRIALS:
            iso = sp["per_trial_90field_isolation"][t["id"]]
            self.assertTrue(iso["exact_1key_n_steps_only"], t["id"])
            self.assertEqual(iso["differing_fields_vs_parent"], ["n_steps"], t["id"])
            self.assertTrue(iso["duration_yr_identical"], t["id"])

    def test_code_parity_with_all_9_predecessors(self):
        cp = R.code_parity(ROOT)
        self.assertTrue(cp["pass"], cp)
        self.assertEqual(cp["n_total_ast_verified"], 61)
        self.assertFalse(cp["imports_predecessor_runner"])

    def test_code_parity_detects_tamper(self):
        src = (HERE / R.RUNNER_NAME).read_text(encoding="utf-8")
        bad1 = src.replace("rmse = float(np.sqrt(np.mean(diff * diff)))",
                           "rmse = float(np.sqrt(np.mean(diff * diff))) * 1.0", 1)
        bad2 = src.replace("return {\n        \"total_diff_substeps\": val,",
                           "return {\n        \"total_diff_substeps\": val,  # tamper", 1)
        self.assertNotEqual(src, bad1)
        self.assertNotEqual(src, bad2)
        with tempfile.TemporaryDirectory() as td:
            p1, p2 = Path(td) / "x1.py", Path(td) / "x2.py"
            p1.write_text(bad1, encoding="utf-8")
            p2.write_text(bad2, encoding="utf-8")
            cp1 = R.code_parity(ROOT, own_path=str(p1))
            cp2 = R.code_parity(ROOT, own_path=str(p2))
        self.assertFalse(cp1["pass"])
        self.assertIn("compute_metrics", cp1["differing_vs_att109d_shared"])
        self.assertFalse(cp2["pass"])
        self.assertIn("diffusion_substeps_audit", cp2["differing_vs_att109d_closure_diff"])

    def test_abi_cpp_dt_uplift_omega_dhill_and_cfg(self):
        a = R.abi_check(ROOT)
        self.assertTrue(a["pass"], a)
        cpp_path = ROOT / R.PINS["e0_source_cpp"]["path"]
        c_dt = R.verify_cpp_dt_stepping_equations(cpp_path)
        self.assertTrue(c_dt["pass"], c_dt)
        self.assertTrue(R.verify_cpp_dt_stepping_equations(ROOT)["pass"])
        self.assertTrue(R.verify_cpp_uplift_equations(cpp_path)["pass"])
        self.assertTrue(R.verify_cpp_omega_crit_equations(cpp_path)["pass"])
        self.assertTrue(R.verify_cpp_dhill_equations(ROOT)["pass"])
        self.assertEqual(ctypes.sizeof(R.SimConfig), 728)
        self.assertEqual(ctypes.sizeof(R.SimDiagnostics), 104)
        for t in R.TRIALS:
            v = R.build_trial_cfg(t)
            self.assertEqual(R.validate_cfg_against_cpp(
                v, expected_family=t["parent_family"], expected_n_steps=t["n_steps"]), [])
        # Reject wrong n_steps (300 or 900) and any tuned/mixed physics parameters
        for field, bad_val in (("n_steps", 300), ("n_steps", 900), ("duration_yr", 300000.0),
                               ("uniform_U", 2.0e-4), ("omega_crit", 15.0), ("D_hill", 0.0125),
                               ("K_r", 2.0e-5), ("routing_mode", 3), ("A_crit", 50000.0)):
            bv = R.build_trial_cfg(R.TRIALS[0])
            bv[field] = bad_val
            if field == "K_r":
                bv["K_s"] = bad_val
            self.assertTrue(len(R.validate_cfg_against_cpp(bv)) > 0, field)

    def test_no_smoke_mode(self):
        with self.assertRaises(SystemExit):
            R.main(["smoke-abi"])


class TestFrozenPackage(unittest.TestCase):
    def test_spec_strict_json_and_parity(self):
        spec = R.strict_json_load(HERE / R.SPEC_NAME)
        self.assertEqual(spec["frozen_design"], json.loads(json.dumps(R.FROZEN)))
        for k_s, tbl in (
            ("pinned_inputs", R.PINS), ("att108ab_pins", R.AB_PINS), ("att108cd_pins", R.CD_PINS),
            ("att108ef_pins", R.EF_PINS), ("att108gh_pins", R.GH_PINS), ("att108ij_pins", R.IJ_PINS),
            ("att108kl_pins", R.KL_PINS), ("att108mn_pins", R.MN_PINS), ("cp109a_pins", R.CP109A_PINS),
            ("cp109b_r1_pins", R.CP109B_R1_PINS), ("cp109bc_pins", R.CP109BC_PINS), ("cp109de_pins", R.CP109DE_PINS),
        ):
            self.assertEqual(spec[k_s], json.loads(json.dumps(tbl)), k_s)
        self.assertEqual([t["index"] for t in spec["frozen_design"]["trials"]], [38, 39, 40, 41])
        self.assertEqual(spec["frozen_design"]["execution_attempt_label"], "ATT-109-G")
        self.assertEqual(spec["frozen_design"]["caps"]["png_bytes_each"], 3670016)
        self.assertEqual(spec["frozen_design"]["caps"]["results_storage_bytes"], 52428800)
        self.assertIn("v9_9_cp109f_elder_creek_dt_convergence", spec["execute_command_template"])

    def test_file_modes_no_pycache_no_results_no_npz(self):
        for f in R.PACKAGE_FILES + [R.MANIFEST_NAME]:
            p = HERE / f
            self.assertTrue(p.is_file(), f)
            self.assertEqual(p.stat().st_mode & 0o777, 0o644, f)
            self.assertFalse(p.is_symlink())
        self.assertEqual(sorted(p.name for p in HERE.iterdir()),
                         sorted(R.PACKAGE_FILES + [R.MANIFEST_NAME]))
        self.assertFalse((HERE / "__pycache__").exists())
        self.assertFalse((HERE / "results").exists())
        self.assertEqual(list(HERE.glob("*.npz")), [])

    def test_design_size_and_required_content(self):
        p = HERE / R.DESIGN_NAME
        self.assertLessEqual(p.stat().st_size, 34 * 1024)
        txt = p.read_text(encoding="utf-8")
        self.assertIn(R.FROZEN["banner"], txt)
        self.assertIn("H_DT_CONVERGENCE", txt)
        self.assertIn("FALSIFIED_F_NUM", txt)
        self.assertIn("FALSIFIED_F_CAUCHY_DIVERGE", txt)
        self.assertIn("FALSIFIED_F_K4_CRITERIA_LOST", txt)
        self.assertIn("FALSIFIED_F_MARGIN_VANISHED", txt)
        self.assertIn("576,000", txt)
        self.assertIn("1,440,000", txt)
        self.assertIn("v9_9_cp109f_elder_creek_dt_convergence", txt)
        self.assertIn("ec4503d0", txt)

    def test_design_md_section2_table_parity(self):
        """Automated cell-by-cell verification of ALL 38 rows x 10 columns = 380 cells
        (obs + trials 1..37) in V99F_CP109F_DESIGN.md Section 2 directly against certified archives."""
        txt = (HERE / R.DESIGN_NAME).read_text(encoding="utf-8")
        lines = txt.splitlines()
        start = None
        for i, ln in enumerate(lines):
            if ln.startswith("| # | Trial | `M_CAL` `RMSE`"):
                start = i
                break
        self.assertIsNotNone(start, "Section 2 table header not found")
        end = start
        while end < len(lines) and lines[end].startswith("|"):
            end += 1
        data_rows = lines[start + 2:end]
        self.assertEqual(len(data_rows), 38, "Expected obs + 37 historical trial rows")

        with open(ROOT / R.CP109DE_PINS["att109e_trend_csv"]["path"], newline="", encoding="utf-8") as f:
            csv_by_idx = {int(r["trial_index"]): r for r in csv.DictReader(f)}
        spec = R.strict_json_load(HERE / R.SPEC_NAME)
        dr = spec["readiness_evidence"]["diagnostic_references"]
        ref_by_idx = {}
        for gkey in ("att108b", "att108d", "att108f", "att108h", "att108j",
                     "att108l", "att108n", "att109c", "att109e"):
            for item in dr[gkey].values():
                ref_by_idx[int(item["index"])] = item
        max_h_by_idx = {}
        for sp_path in (
            R.AB_PINS["att108b_run_summary"]["path"],
            R.CD_PINS["att108d_run_summary"]["path"],
            R.EF_PINS["att108f_run_summary"]["path"],
            R.GH_PINS["att108h_run_summary"]["path"],
            R.IJ_PINS["att108j_run_summary"]["path"],
            R.KL_PINS["att108l_run_summary"]["path"],
            R.MN_PINS["att108n_run_summary"]["path"],
            R.CP109BC_PINS["att109c_run_summary"]["path"],
            R.CP109DE_PINS["att109e_run_summary"]["path"],
        ):
            sd = R.strict_json_load(ROOT / sp_path)
            for t in sd["trials"]:
                max_h_by_idx[int(t["index"])] = (t.get("diag") or {}).get("max_H_final")

        def _clean(cell):
            return cell.replace("**", "").replace("`", "").strip()

        def _parse_pair(s):
            m = re.fullmatch(r"([0-9.]+)\s+\(([0-9.]+)\)", s)
            self.assertIsNotNone(m, "Bad pair format: %r" % (s,))
            return m.group(1), m.group(2)

        def _parse_triple(s):
            m = re.fullmatch(r"([0-9.]+)\s+\(([0-9.]+)/([0-9.]+)\)", s)
            self.assertIsNotNone(m, "Bad triple format: %r" % (s,))
            return m.group(1), m.group(2), m.group(3)

        cells_checked = 0

        # Row 0: obs
        cols0 = [_clean(c) for c in data_rows[0].strip().strip("|").split("|")]
        self.assertEqual(len(cols0), 10)
        self.assertEqual((cols0[0], cols0[1]), ("—", "obs"))
        obs_dr = dr["obs"]
        self.assertEqual(_parse_pair(cols0[2]), ("0.00", "%.3f" % obs_dr["channel_density"]["M_CAL"]["rank_matched_f1_50m"]))
        self.assertEqual(_parse_triple(cols0[3]), (
            "%.3f" % obs_dr["channel_density"]["M_HOLD"]["f1_50m"],
            "%.3f" % obs_dr["channel_density"]["M_HOLD"]["precision_50m"],
            "%.3f" % obs_dr["channel_density"]["M_HOLD"]["recall_50m"],
        ))
        self.assertEqual(_parse_triple(cols0[4]), (
            "%.4f" % obs_dr["channel_density"]["M_HOLD"]["rank_matched_f1_50m"],
            "%.4f" % obs_dr["channel_density"]["M_HOLD_WEST"]["rank_matched_f1_50m"],
            "%.4f" % obs_dr["channel_density"]["M_HOLD_EAST"]["rank_matched_f1_50m"],
        ))
        self.assertEqual(_parse_pair(cols0[5]), (
            "%.3f" % obs_dr["fluting_4_8"]["flute_ratio_4_8"],
            "%.3f" % obs_dr["fluting_4_8"]["flute_ratio_4_8_masked_basin"],
        ))
        self.assertEqual(cols0[6], "%.3f" % obs_dr["striping"]["grid_orient_energy_ratio"])
        self.assertEqual(cols0[7], "1.000")
        self.assertEqual(cols0[8], str(int(obs_dr["steep_relief"]["basin_count_slope_4nb_gt_Scrit"])))
        self.assertEqual(cols0[9], "—")
        cells_checked += 10

        # Rows 1..37
        for idx in range(1, 38):
            cols = [_clean(c) for c in data_rows[idx].strip().strip("|").split("|")]
            self.assertEqual(len(cols), 10, "Row %d column count" % idx)
            self.assertEqual(int(cols[0]), idx)
            crow = csv_by_idx[idx]
            src = dr["B0"] if idx == 1 else ref_by_idx[idx]
            exp_short = crow["trial_id"].split("_", 1)[0]
            self.assertTrue(cols[1].startswith(exp_short), "Row %d label %r vs %r" % (idx, cols[1], exp_short))
            exp_rmse = "%.2f" % float(crow["rmse_cal"])
            exp_cal_rm = "%.3f" % src["channel_density"]["M_CAL"]["rank_matched_f1_50m"]
            self.assertEqual(_parse_pair(cols[2]), (exp_rmse, exp_cal_rm), "Row %d M_CAL RMSE/rmF1" % idx)
            self.assertEqual(_parse_triple(cols[3]), (
                "%.3f" % float(crow["f1_hold"]),
                "%.3f" % src["channel_density"]["M_HOLD"]["precision_50m"],
                "%.3f" % src["channel_density"]["M_HOLD"]["recall_50m"],
            ), "Row %d M_HOLD F50/P50/R50" % idx)
            self.assertEqual(_parse_triple(cols[4]), (
                "%.4f" % src["channel_density"]["M_HOLD"]["rank_matched_f1_50m"],
                "%.4f" % src["channel_density"]["M_HOLD_WEST"]["rank_matched_f1_50m"],
                "%.4f" % src["channel_density"]["M_HOLD_EAST"]["rank_matched_f1_50m"],
            ), "Row %d M_HOLD rmF1_50 W/E" % idx)
            self.assertEqual(_parse_pair(cols[5]), (
                "%.3f" % src["fluting_4_8"]["flute_ratio_4_8"],
                "%.3f" % src["fluting_4_8"]["flute_ratio_4_8_masked_basin"],
            ), "Row %d flute_4_8" % idx)
            eiso = src["striping"]["grid_orient_energy_ratio"]
            self.assertEqual(cols[6], "n/a" if eiso is None else ("%.3f" % eiso), "Row %d E_grid_iso" % idx)
            self.assertEqual(cols[7], "%.3f" % float(crow["dd_ratio_basin"]), "Row %d Dd_basin" % idx)
            self.assertEqual(cols[8], str(int(src["steep_relief"]["basin_count_slope_4nb_gt_Scrit"])), "Row %d 4nb>1.25" % idx)
            mh = max_h_by_idx[idx]
            if idx == 1:
                self.assertIsNone(mh)
                self.assertEqual(cols[9], "—")
            else:
                self.assertIsNotNone(mh, "Row %d must have certified numeric max_H" % idx)
                self.assertEqual(cols[9], "%.2f" % mh, "Row %d max_H" % idx)
            cells_checked += 10
        self.assertEqual(cells_checked, 380)

    def test_privacy(self):
        files = [HERE / f for f in R.PACKAGE_FILES + [R.MANIFEST_NAME] if (HERE / f).exists()]
        self.assertEqual(R.privacy_scan(files), [])
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "leak_path.txt"
            p1.write_bytes(b"foo " + b"/" + b"Users" + b"/someone/file\n")
            p2 = Path(td) / "leak_uuid.txt"
            p2.write_bytes(b"id=" + b"12345678-" + b"1234-" + b"1234-" + b"1234-" + b"123456789abc\n")
            p3 = Path(td) / "leak_email.txt"
            p3.write_bytes(b"contact=alice" + b"@" + b"example.org\n")
            self.assertEqual(sorted(R.privacy_scan([p1, p2, p3])),
                             ["leak_email.txt", "leak_path.txt", "leak_uuid.txt"])


class TestGuards(unittest.TestCase):
    def test_guard_selftest(self):
        g = R.guard_selftest(ROOT)
        self.assertTrue(all(g.values()), g)
        for tag in ("att108a", "att108c", "att108e", "att108g", "att108i",
                    "att108k", "att108m", "att109a", "att109b", "att109d"):
            self.assertTrue(g["refuses_%s_verdict_line" % tag], tag)

    def test_budget_cap(self):
        b = R.SolverBudget(4)
        for _ in range(4):
            b.consume()
        with self.assertRaises(R.GuardError):
            b.consume()

    def test_preflight_full_chain_in_temp(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            for f in R.PACKAGE_FILES + [R.MANIFEST_NAME]:
                shutil.copy2(HERE / f, td / f)
            man_sha = R.sha256_file(td / R.MANIFEST_NAME)
            (td / R.REVIEW_NAME).write_text("# r\n" + R.CLEAR_VERDICT_LINE + "\n")
            rev_sha = R.sha256_file(td / R.REVIEW_NAME)
            R.preflight_execute(td, ROOT, rev_sha, man_sha)  # passes
            with self.assertRaises(R.GuardError):
                R.preflight_execute(td, ROOT, rev_sha, "a" * 64)
            with self.assertRaises(R.GuardError):
                R.preflight_execute(td, ROOT, None, man_sha)
            (td / R.REVIEW_NAME).write_text("# r\n" + R.HOLD_VERDICT_LINE + "\n")
            with self.assertRaises(R.GuardError):
                R.preflight_execute(td, ROOT, R.sha256_file(td / R.REVIEW_NAME), man_sha)
            for old_tok in (
                "VERDICT: CLEAR_V98_CP108_READY_FOR_LIMITED_RUN",
                "VERDICT: CLEAR_V98C_CP108C_READY_FOR_LIMITED_RUN",
                "VERDICT: CLEAR_V98E_CP108E_READY_FOR_LIMITED_RUN",
                "VERDICT: CLEAR_V98G_CP108G_READY_FOR_LIMITED_RUN",
                "VERDICT: CLEAR_V98I_CP108I_READY_FOR_LIMITED_RUN",
                "VERDICT: CLEAR_V98K_CP108K_READY_FOR_LIMITED_RUN",
                "VERDICT: CLEAR_V98M_CP108M_READY_FOR_LIMITED_RUN",
                "VERDICT: APPROVE_V99A_CP109A_DESIGN_PROPOSAL",
                "VERDICT: CLEAR_V99B_CP109B_READY_FOR_LIMITED_RUN",
                "VERDICT: CLEAR_V99D_CP109D_READY_FOR_LIMITED_RUN",
            ):
                (td / R.REVIEW_NAME).write_text("# r\n" + old_tok + "\n")
                with self.assertRaises(R.GuardError):
                    R.preflight_execute(td, ROOT, R.sha256_file(td / R.REVIEW_NAME), man_sha)
            (td / R.REVIEW_NAME).write_text("# r\n" + R.CLEAR_VERDICT_LINE + "\n")
            with open(td / R.TESTS_NAME, "a") as f:
                f.write("\n# tamper\n")
            with self.assertRaises(R.GuardError):
                R.preflight_execute(td, ROOT, rev_sha, man_sha)

    def test_cli_execute_refuses_without_hashes(self):
        self.assertEqual(R.main(["execute"]), 4)

    def test_readiness_check_full_pass(self):
        rep = R.readiness_check(HERE, ROOT)
        self.assertFalse(rep["dylib_loaded"])
        self.assertEqual(rep["verdict"], "READY_FOR_INDEPENDENT_REVIEW", rep["gates"])
        self.assertEqual(len(rep["gates"]), 14)
        self.assertTrue(all(rep["gates"].values()), rep["gates"])


class TestExecutePipelineFake(unittest.TestCase):
    """Execute bookkeeping & PNG rendering smoke test with FAKE in-process solver in temp dir (0 dylibs)."""

    def _run(self, fail_idx=None, pcg_sat_idx=None):
        calls = []
        c = ctx()
        k4_eta = c["k4_eta"]
        e3_eta = c["e3_eta"]
        obs = c["arrs"]["obs"]

        def fake_solver(cfgv, R0, H0, timeout_s):
            idx = len(calls) + 38
            calls.append((cfgv["K_r"], cfgv["n_steps"], cfgv["duration_yr"], cfgv["uniform_U"],
                          cfgv["omega_crit"], cfgv["D_hill"], cfgv["routing_mode"], cfgv["A_crit"], R0))
            if idx == fail_idx:
                return {"rc": -3, "diag": {"ok": 0}, "eta": None, "call_wall_s": 0.1, "error": None, "timeout": False}
            is_k4 = cfgv["omega_crit"] > 0.0
            base_z = k4_eta if is_k4 else e3_eta
            # Exact O(dt^1)-like tiny interior perturbation toward obs so Cauchy shrinks monotonically
            # (500 -> 250 shifts by 0.015; 250 -> 100 shifts by additional 0.009, ratio = 0.60, p_eff = 1.0)
            w = 0.015 if cfgv["n_steps"] == 600 else 0.024
            z = base_z.copy()
            z[1:-1, 1:-1] = (1.0 - w) * base_z[1:-1, 1:-1] + w * obs[1:-1, 1:-1]
            dM = float(R.DX * R.DX * np.sum(z - R0))
            tect = R.EXPECTED_TECTONIC_SOLID_K4_M3 if is_k4 else R.EXPECTED_TECTONIC_SOLID_E3_M3
            cap = cfgv["n_steps"] * R.MAX_NEWTON_2D * R.MAX_CG_2D
            substeps = cap if idx == pcg_sat_idx else (28000 if cfgv["n_steps"] == 600 else 68000)
            diag = {
                "ok": 1, "max_slope_final": 1.09, "total_diff_substeps": substeps,
                "max_H_final": 9.1 if is_k4 else 9.9, "mean_H_final": 0.0,
                "total_tectonic_solid_m3": tect, "total_sed_in_solid_m3": 0.0,
                "total_rock_eroded_m3": 1.0e9, "total_fines_lost_m3": 2.0e8,
                "total_fluvial_out_m3": tect - 2.0e8 - dM, "total_hill_out_m3": 0.0,
                "max_step_rel_mass_residual": 1.0e-12, "cumulative_rel_mass_residual": 1.0e-13,
            }
            return {"rc": 0, "diag": diag, "eta": z.ravel(), "call_wall_s": 0.1, "error": None, "timeout": False}

        td = Path(tempfile.mkdtemp(prefix="cp109f_test_"))
        s = R.execute_trials(td, ROOT, solver=fake_solver)
        return td, s, calls

    def test_pipeline_all_4_valid_41_row_trend_and_render(self):
        td, s, calls = self._run()
        try:
            self.assertEqual(len(calls), 4)
            icbc = ctx()["arrs"]["IC_BC"]
            exp_tuples = [
                (3.0e-5, 600, 150000.0, 3.0e-4, 30.0, 0.025, 2, 0.0),
                (3.0e-5, 1500, 150000.0, 3.0e-4, 30.0, 0.025, 2, 0.0),
                (1.0e-5, 600, 150000.0, 1.5e-4, 0.0, 0.005, 2, 0.0),
                (1.0e-5, 1500, 150000.0, 1.5e-4, 0.0, 0.005, 2, 0.0),
            ]
            for got, exp in zip(calls, exp_tuples):
                self.assertEqual(got[:-1], exp)
                self.assertTrue(np.array_equal(got[-1], icbc))
            self.assertEqual(s["solver_calls_used"], 4)
            res = td / "results"
            with open(res / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], R.BENCH_COLS)
            self.assertEqual(len(R.BENCH_COLS), 25)
            self.assertEqual(len(rows), 42)  # header + 41 rows
            self.assertEqual([r[0] for r in rows[1:]], [str(i) for i in range(1, 42)])
            # Header + rows 1-37 match frozen ATT-109-E CSV verbatim byte-for-byte
            with open(ROOT / R.CP109DE_PINS["att109e_trend_csv"]["path"], newline="") as f:
                frozen_e = list(csv.reader(f))
            self.assertEqual(rows[:38], frozen_e)
            self.assertEqual(rows[38][1:6], ["ATT-109-G", "MEASURED_EDGE_BAND", "IMFD_P2", "0.0", "0.025"])
            self.assertEqual(rows[39][1:6], ["ATT-109-G", "MEASURED_EDGE_BAND", "IMFD_P2", "0.0", "0.025"])
            self.assertEqual(rows[40][1:6], ["ATT-109-G", "MEASURED_EDGE_BAND", "IMFD_P2", "0.0", "0.005"])
            self.assertEqual(rows[41][1:6], ["ATT-109-G", "MEASURED_EDGE_BAND", "IMFD_P2", "0.0", "0.005"])
            with open(res / "cp109f_failures.csv", newline="") as f:
                self.assertEqual(list(csv.reader(f)), [R.FAIL_COLS])
            summ = R.strict_json_load(res / "cp109f_run_summary.json")
            self.assertEqual(summ["attempt"], "ATT-109-G")
            self.assertEqual(summ["hypothesis_H_DT_CONVERGENCE"]["verdict"], "SUPPORTED")
            self.assertEqual(summ["hypothesis_H_DT_CONVERGENCE"]["fallback_decision"]["branch"], "SUPPORTED")
            ord_k4 = summ["dt_convergence_diagnostics"]["K4_family"]["convergence_order_by_mask"]["M_BASIN"]
            self.assertAlmostEqual(ord_k4["cauchy_ratio"], 0.6, places=10)
            self.assertAlmostEqual(ord_k4["p_eff"], 1.0, places=9)
            for p in res.iterdir():
                if p.suffix == ".png":
                    self.assertLessEqual(p.stat().st_size, R.FROZEN["caps"]["png_bytes_each"])
            self.assertTrue((res / "cp108_elder_creek_benchmark_trend.png").is_file())
            self.assertEqual(len(list(res.glob("cp109f_trial*_terminal.png"))), 4)
            self.assertEqual(len(list(res.glob("cp109f_trial*_terminal_eta.npz"))), 4)
            self.assertLessEqual(s["results_bytes"], R.FROZEN["caps"]["results_storage_bytes"])
            self.assertEqual(R.privacy_scan([p for p in res.iterdir()]), [])
            with self.assertRaises(R.GuardError):
                R.execute_trials(td, ROOT, solver=lambda *a: None)
        finally:
            shutil.rmtree(td)

    def test_pipeline_with_crash_and_dynamic_pcg_saturation(self):
        td, _, _ = self._run(fail_idx=41)
        try:
            res = td / "results"
            with open(res / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual([r[0] for r in rows[1:]], [str(i) for i in range(1, 41)])
            summ = R.strict_json_load(res / "cp109f_run_summary.json")
            self.assertEqual(summ["hypothesis_H_DT_CONVERGENCE"]["verdict"], "NOT_TESTABLE")
        finally:
            shutil.rmtree(td)

        td2, _, _ = self._run(pcg_sat_idx=39)
        try:
            res2 = td2 / "results"
            with open(res2 / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows2 = list(csv.reader(f))
            self.assertEqual([r[0] for r in rows2[1:]], [str(i) for i in range(1, 39)] + ["40", "41"])
            with open(res2 / "cp109f_failures.csv", newline="") as f:
                fails2 = list(csv.reader(f))
            self.assertEqual(len(fails2), 2)
            self.assertIn("total_diff_substeps_ge_1440000", fails2[1][4])
            summ2 = R.strict_json_load(res2 / "cp109f_run_summary.json")
            self.assertEqual(summ2["hypothesis_H_DT_CONVERGENCE"]["verdict"], "FALSIFIED")
            self.assertEqual(summ2["hypothesis_H_DT_CONVERGENCE"]["fallback_decision"]["branch"], "FALSIFIED_F_NUM")
        finally:
            shutil.rmtree(td2)


class TestChildProcess(unittest.TestCase):
    def test_child_roundtrip_fake(self):
        R0 = np.arange(16.0).reshape(4, 4)
        out = R.run_solver_in_child(ROOT, {"nx": 4, "ny": 4}, R0, np.zeros_like(R0), 60.0, target=fake_child_ok)
        self.assertFalse(out["timeout"])
        self.assertEqual(out["rc"], 0)
        self.assertTrue(np.array_equal(out["eta"], R0.ravel() + 1.0))

    def test_child_wall_cap(self):
        R0 = np.zeros((4, 4))
        out = R.run_solver_in_child(ROOT, {"nx": 4, "ny": 4}, R0, R0, 2.0, target=fake_child_sleep)
        self.assertTrue(out["timeout"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
