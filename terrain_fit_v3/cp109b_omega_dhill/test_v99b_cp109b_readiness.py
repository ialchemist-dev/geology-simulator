#!/usr/bin/env python3
"""Offline readiness tests for CP109 / ATT-109-B (execution label ATT-109-C): Elder Creek omega_crit=30 + D_hill=0.025.

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v test_v99b_cp109b_readiness.py
No dylib is ever loaded: ctypes.CDLL, ctypes.PyDLL, ctypes.cdll.LoadLibrary and
ctypes.LibraryLoader.LoadLibrary are hard-blocked in this process for the whole run, and
child-process tests use fake targets only. All writes go to temp dirs and are cleaned up.
This file imports only the CP109B runner (never any predecessor runner).
"""

import csv
import ctypes
import json
import math
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE))
import run_v99b_cp109b_omega_dhill as R  # noqa: E402  (the CP109B runner only)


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


def _mirror_imfd_space_step(R_in, H_in, Q, Lc, K_r, K_s, omega_c, dt=500.0, gs_iters=6,
                            phi=0.3, F_f=0.2, V_set=1.0, H_star=0.5, dA=625.0):
    """Exact pure-Python mirror of space_lem.cpp L1505-L1700 on a 1D downstream cascade
    (index 0 = fixed Dirichlet outlet; indices 1..N-1 flow strictly to index c-1).
    Verifies ADV-07: softplus, lagged-S_old GS convergence, bedrock-only throttling vs
    unthrottled alluvium Es_cap, and Step 7 < 1e-13 solid+pore mass closure."""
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

    Qm = [math.sqrt(Q[i]) for i in range(N)]
    f_trap = [(V_set * dA) / (Q[i] + V_set * dA) for i in range(N)]
    eta_trial = list(eta)
    theta_bar = [math.exp(-H[i] * inv_H_star) if H[i] > 1e-15 else 1.0 for i in range(N)]
    H_new = list(H)
    Qs_in = [0.0] * N
    Qs_out = [0.0] * N
    slope_arr = [0.0] * N
    dEr_arr = [0.0] * N
    Es_cap_arr = [0.0] * N

    M_init = sum((R_arr[i] + one_m_phi * H[i]) * dA for i in range(N))

    # Pass-0 seed (mirrors L1505-L1531)
    for c in range(N - 1, -1, -1):
        Qs_in[c] = Qs_out[c + 1] if c + 1 < N else 0.0
        if c == 0:
            Qs_out[c] = Qs_in[c]
            continue
        S0 = max(0.0, (eta[c] - eta[c - 1]) / Lc)
        Er = K_r * Qm[c] * S0 * theta_bar[c]
        Es = K_s * Qm[c] * S0 * (1.0 - theta_bar[c])
        Qs_out[c] = max(0.0, (Qs_in[c] + (one_m_Ff * Er + Es) * dA) * (1.0 - f_trap[c]))

    # Multi-pass coupled implicit GS (mirrors L1536-L1652)
    gs_passes_run = 0
    last_max_deta = 0.0
    for p in range(max(2, gs_iters)):
        gs_passes_run = p + 1
        eta_prev = list(eta_trial)
        # (a) Downstream-to-upstream implicit elevation solve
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

        # (b) Upstream-to-downstream exact Shobe H-ODE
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
            Es_cap_arr[c] = Es_cap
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
        last_max_deta = max_deta
        if p >= 1 and max_deta < 1e-4:
            break

    # Step 7 exact mass-closing pass (mirrors L1654-L1700)
    rock_m3 = fines_m3 = fluv_out_m3 = 0.0
    for c in range(N - 1, -1, -1):
        Qs_in[c] = Qs_out[c + 1] if c + 1 < N else 0.0
        if c == 0:
            fluv_out_m3 += Qs_in[c] * dt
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
        rock_m3 += dEr * dA
        fines_m3 += F_f * dEr * dA

    M_final = sum((R_arr[i] + one_m_phi * H[i]) * dA for i in range(N))
    dM_obs = M_final - M_init
    dM_exp = -fines_m3 - fluv_out_m3
    denom = max(1.0, rock_m3 + abs(fluv_out_m3))
    rel_closure = abs(dM_obs - dM_exp) / denom
    return {
        "R": R_arr, "H": H, "eta": eta, "dEr": dEr_arr, "Es_cap": Es_cap_arr, "slope": slope_arr,
        "gs_passes": gs_passes_run, "max_deta": last_max_deta, "rel_closure_err": rel_closure,
    }


class TestPins(unittest.TestCase):
    def test_all_149_upstream_pins_match(self):
        b = R.verify_pins(ROOT)
        ab = R.verify_ab_pins(ROOT)
        cd = R.verify_cd_pins(ROOT)
        ef = R.verify_ef_pins(ROOT)
        gh = R.verify_gh_pins(ROOT)
        ij = R.verify_ij_pins(ROOT)
        kl = R.verify_kl_pins(ROOT)
        mn = R.verify_mn_pins(ROOT)
        a109 = R.verify_cp109a_pins(ROOT)
        self.assertEqual((len(b), len(ab), len(cd), len(ef), len(gh), len(ij), len(kl), len(mn), len(a109)),
                         (7, 21, 20, 19, 19, 19, 19, 19, 6))
        self.assertEqual(sum(len(x) for x in (b, ab, cd, ef, gh, ij, kl, mn, a109)), 149)
        self.assertEqual(R.MN_PINS["att108n_trend_csv"]["sha256"],
                         "b1a142ea2fc031b11564c0c2a3f5eab87085726a8229b0ce21ff537201e661b9")
        self.assertEqual(R.MN_PINS["att108n_run_summary"]["sha256"],
                         "b5dfb8409f576f5b9998478142f2da600871d8c061b2dd5e3302ce68b66186d3")
        self.assertEqual(R.CP109A_PINS["cp109a_review"]["sha256"],
                         "2ed8e51ef1e760e5f43212e904712e1990ec40d67b6815be530ff6f47f9347e8")

    def test_pin_mismatch_fails_closed(self):
        saved = R.MN_PINS["att108n_trend_csv"]["sha256"]
        try:
            R.MN_PINS["att108n_trend_csv"]["sha256"] = "0" * 64
            with self.assertRaises(R.GuardError):
                R.read_att108n_trend(ROOT)
        finally:
            R.MN_PINS["att108n_trend_csv"]["sha256"] = saved
        saved_a = R.CP109A_PINS["cp109a_review"]["sha256"]
        try:
            R.CP109A_PINS["cp109a_review"]["sha256"] = "0" * 64
            with self.assertRaises(R.GuardError):
                R.verify_cp109a_pins(ROOT)
        finally:
            R.CP109A_PINS["cp109a_review"]["sha256"] = saved_a

    def test_denylist(self):
        all_pins = (list(R.PINS.values()) + list(R.AB_PINS.values())
                    + list(R.CD_PINS.values()) + list(R.EF_PINS.values())
                    + list(R.GH_PINS.values()) + list(R.IJ_PINS.values())
                    + list(R.KL_PINS.values()) + list(R.MN_PINS.values())
                    + list(R.CP109A_PINS.values()))
        self.assertEqual(len(all_pins), 149)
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
    def test_b0_and_all_28_predecessors_exact_parity(self):
        c = ctx()
        self.assertEqual(R.metrics_match_trend_row(c["b0"], c["seed"][0]), [])
        self.assertEqual(c["b0_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["b0_summary_parity"]["att108b_selected_trial_index"], 4)
        self.assertEqual(c["d_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["d_summary_parity"]["att108d_selected_trial_index"], 8)
        self.assertEqual(c["f_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["f_summary_parity"]["att108f_selected_trial_index"], 12)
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
        self.assertEqual(c["n_summary_parity"]["att108n_H_HYBRID_verdict"], "FALSIFIED")
        self.assertEqual(len(c["hist_density_by_idx"]), 29)
        for t in R.TRIALS:
            for ref in (c["b_ref"], c["d_ref"], c["f_ref"], c["h_ref"], c["j_ref"], c["l_ref"], c["n_ref"]):
                rv = ref[t["K_r"]]
                self.assertEqual(R.metrics_match_trend_row(rv["metrics"], c["seed"][rv["index"] - 1]), [])

    def test_exact_rank_matched_bounds_across_29_trials(self):
        rb = ctx()["rm_diff_bounds_29_trials"]
        self.assertEqual(rb["n_historical_trials"], 29)
        self.assertTrue(rb["within_frozen_bounds"])
        self.assertLessEqual(rb["max_abs_diff_M_HOLD"], 0.0051)
        self.assertAlmostEqual(rb["max_abs_diff_M_HOLD"], 0.005022, places=6)
        self.assertIn("F1", rb["max_abs_diff_M_HOLD_trial"])
        self.assertLessEqual(rb["max_abs_diff_all_5_masks"], 0.0090)
        self.assertAlmostEqual(rb["max_abs_diff_all_5_masks"], 0.008944, places=6)
        self.assertIn("G2", rb["max_abs_diff_all_5_masks_trial_mask"])

    def test_solid_pore_closure_and_diffusion_substeps_on_att108n(self):
        r0 = ctx()["arrs"]["IC_BC"]
        sn = R.strict_json_load(ROOT / R.MN_PINS["att108n_run_summary"]["path"])
        for t in sn["trials"]:
            z = R.att108n_eta(ROOT, t["index"])
            cl = R.compute_solid_pore_closure(z, r0, t["diag"])
            da = R.diffusion_substeps_audit(t["diag"])
            self.assertTrue(cl["complete_diag_budget"])
            self.assertLess(cl["rel_closure_err"], 5e-13)
            self.assertTrue(da["within_cap"])
            self.assertLess(da["total_diff_substeps"], 288000)

    def test_obs_vs_obs_and_shift(self):
        c = ctx()
        a, topo, masks = c["arrs"], c["obs_topo"], c["masks"]
        m = R.compute_metrics(a["obs"], a["obs"], topo, masks, sim_topo=topo)
        for v in m.values():
            self.assertEqual((v["rmse_m"], v["f1"], v["dd_ratio"]), (0.0, 1.0, 1.0))
        m = R.compute_metrics(a["obs"] + 3.0, a["obs"], topo, masks)
        for v in m.values():
            self.assertAlmostEqual(v["rmse_m"], 3.0, places=9)
            self.assertEqual(v["f1"], 1.0)


class TestOmegaDhillPhysicsAndAdv07Mirror(unittest.TestCase):
    def test_adv01_sharp_and_smooth_ksn_eq_and_ic_active_fractions(self):
        k1 = R._ksn_eq_space_roots(1.0e-5)
        k3 = R._ksn_eq_space_roots(3.0e-5)
        self.assertAlmostEqual(k1["no_threshold_m"], 27.0, places=12)
        self.assertAlmostEqual(k1["sharp_threshold_m"], 49.766170318136744, places=12)
        self.assertAlmostEqual(k1["smooth_softplus_m"], 49.762503529822752, places=9)
        self.assertAlmostEqual(k3["no_threshold_m"], 9.0, places=12)
        self.assertAlmostEqual(k3["sharp_threshold_m"], 35.632265804901678, places=12)
        self.assertAlmostEqual(k3["smooth_softplus_m"], 35.145813910493771, places=9)
        self.assertAlmostEqual(k3["smooth_vs_no_thr_factor"], 3.9050904, places=5)
        self.assertAlmostEqual(k3["smooth_vs_sharp_rel_diff_pct"], -1.365200, places=4)
        cal = R.FROZEN["omega_dhill_mechanism_change"]["calibration_only_derivation_zero_holdout_tuning"]
        self.assertAlmostEqual(cal["softplus_frac_at_IC_ridge_med"], 0.00023502539317428445, places=12)
        self.assertAlmostEqual(cal["softplus_frac_at_IC_ridge_p90"], 0.0013792406032916656, places=12)
        self.assertAlmostEqual(cal["softplus_frac_at_IC_mc_p10"], 0.21960551692851035, places=12)
        self.assertAlmostEqual(cal["softplus_frac_at_IC_mc_med"], 0.5821727390885726, places=12)
        self.assertFalse(cal["holdout_used_in_parameter_choice"])

    def test_adv07_offline_softplus_gs_convergence_bedrock_alluvium_decoupling_and_closure(self):
        """ADV-07: Pure-Python mirror of space_lem.cpp L23-30, L37-70, L1505-1700 (0 dylibs)."""
        # 1. Overflow-free softplus across extreme arguments & strict C^1 monotonicity
        for u in (-3000.0, -108.0, -104.9, -30.0, -3.0, 0.0, 3.0, 30.0, 104.9, 108.0, 3000.0):
            v = R._softplus_cpp(u, 3.0)
            self.assertTrue(math.isfinite(v) and v >= 0.0)
        self.assertEqual(R._softplus_cpp(-106.0, 3.0), 0.0)
        self.assertEqual(R._softplus_cpp(106.0, 3.0), 106.0)
        self.assertAlmostEqual(R._softplus_cpp(0.0, 3.0), 3.0 * math.log(2.0), places=14)
        us = np.linspace(-120.0, 120.0, 481)
        vs = [R._softplus_cpp(u, 3.0) for u in us]
        self.assertTrue(all(vs[i + 1] >= vs[i] for i in range(len(vs) - 1)))

        # 2. Multi-cell cascade: outlet (0), main channel (1, sp ~ 85), transition (2, sp ~ 30),
        #    sub-threshold alluvium-covered ridge (3, sp ~ 10, H0 = 1.0 m), bare ridge (4, sp ~ 7)
        Lc = 25.0
        Q = [1.0e6, 5.0e5, 6.25e4, 4.0e3, 6.25e2]
        R_init = [0.0, 3.0, 6.0, 10.0, 17.0]
        H_init = [0.0, 0.05, 0.20, 1.00, 0.0]

        res_w30 = _mirror_imfd_space_step(R_init, H_init, Q, Lc, 3.0e-5, 3.0e-5, omega_c=30.0, dt=500.0, gs_iters=6)
        res_w0 = _mirror_imfd_space_step(R_init, H_init, Q, Lc, 3.0e-5, 3.0e-5, omega_c=0.0, dt=500.0, gs_iters=6)

        # (a) Lagged-S_old GS converges cleanly within space_gs_iters = 6 (at least 2 passes per L1651)
        self.assertGreaterEqual(res_w30["gs_passes"], 2)
        self.assertLessEqual(res_w30["gs_passes"], 6)
        self.assertLess(res_w30["max_deta"], 1.0e-4)

        # (b) Exact solid+pore mass closure < 1e-13 (2+ orders tighter than 1e-11 gate)
        self.assertLess(res_w30["rel_closure_err"], 1.0e-13)
        self.assertLess(res_w0["rel_closure_err"], 1.0e-13)

        # (c) Sub-threshold bare ridge (cell 4, sp ~ 7 << 30): bedrock dEr suppressed > 99.9%
        self.assertLess(res_w30["dEr"][4], 0.001 * res_w0["dEr"][4])

        # (d) Sub-threshold sediment-covered cell (cell 3, sp ~ 10, H0 = 1.0 m):
        #     bedrock dEr suppressed > 99%, YET alluvium Es_cap = K_s * Qm * S is 100% UNTHROTTLED
        #     so alluvium actively entrains (H_final < H_init) with zero A_crit sediment-trap buildup!
        self.assertLess(res_w30["dEr"][3], 0.01 * res_w0["dEr"][3])
        self.assertAlmostEqual(res_w30["Es_cap"][3], 3.0e-5 * math.sqrt(Q[3]) * res_w30["slope"][3], places=15)
        self.assertLess(res_w30["H"][3], H_init[3])

        # (e) Super-threshold main channel (cell 1, sp > 70): active bedrock incision continues
        self.assertGreater(res_w30["dEr"][1], 0.40 * res_w0["dEr"][1])

    def test_synthetic_striping_fluting_spectrum_2_8c_and_density_controls(self):
        c = ctx()
        self.assertTrue(R.striping_sanity_controls(c["arrs"], c["obs_topo"])["pass"])
        self.assertTrue(R.fluting_sanity_controls(c["arrs"], c["obs_fluting"])["pass"])
        self.assertTrue(R.channel_density_sanity_controls(
            c["arrs"], c["obs_topo"], c["all_masks"], c["f_ref"], c["h_ref"])["pass"])
        sp_obs = c["obs_spec28"]
        self.assertAlmostEqual(sp_obs["P_tot_2_4"] + sp_obs["P_tot_4_8"], sp_obs["P_tot_2_8"], places=2)
        self.assertAlmostEqual(sp_obs["ratio_P_tot_2_8_vs_obs"], 1.0, places=12)
        self.assertAlmostEqual(sp_obs["ratio_P_off_2_8_vs_obs"], 1.0, places=12)


class TestHOmegaDhillClausesAndAdvisories(unittest.TestCase):
    def _mk_trial(self, idx, kr, rmse_cal, bias_cal=-5.0, dd_basin=1.00, rm_cal=0.38,
                  flute=1.40, e_iso=1.10, n4nb=0, max_h=12.0, rel_cl=1e-13,
                  substeps=8000, edge_ok=True, comp=True, diag_ok=1, mc_resid=25.0):
        if not comp:
            return {"index": idx, "id": "J%d" % (idx - 29), "K_r": kr, "comparable": False,
                    "diag": {"ok": diag_ok}, "reason": "crashed"}
        return {
            "index": idx, "id": "J%d_OMEGA30_DHILL025_Kr_%g" % (idx - 29, kr),
            "K_r": kr, "comparable": True,
            "diag": {"ok": diag_ok, "max_H_final": max_h, "total_diff_substeps": substeps},
            "metrics": {
                "M_CAL": {"rmse_m": rmse_cal, "bias_m": bias_cal, "f1": 0.40},
                "M_BASIN": {"dd_ratio": dd_basin},
            },
            "channel_density": {"M_CAL": {"rank_matched_f1_50m": rm_cal}},
            "fluting_4_8": {"flute_ratio_4_8": flute, "flute_ratio_4_8_masked_basin": flute * 0.75},
            "striping": {"grid_orient_energy_ratio": e_iso},
            "steep_relief": {"basin_count_slope_4nb_gt_Scrit": n4nb, "basin_count_slope_cgrad_gt_Scrit": 0},
            "extra": {"edge_ring_equals_init": edge_ok, "mc_resid_M_CAL": mc_resid},
            "solid_pore_closure": {"complete_diag_budget": True, "rel_closure_err": rel_cl},
            "diffusion_substeps_audit": {"total_diff_substeps": substeps, "pcg_iter_cap": 288000,
                                         "frac_of_cap": substeps / 288000.0, "within_cap": substeps <= 288000},
        }

    def _base_4_passing(self):
        return [
            self._mk_trial(30, 1e-6, 58.0, dd_basin=0.50),
            self._mk_trial(31, 3e-6, 56.0, dd_basin=0.55),
            self._mk_trial(32, 1e-5, 50.0, dd_basin=0.65),
            self._mk_trial(33, 3e-5, 44.0, bias_cal=-8.0, dd_basin=1.05, rm_cal=0.39, flute=1.50, e_iso=1.15, n4nb=2, max_h=14.0),
        ]

    def test_supported_and_exact_boundaries(self):
        c = ctx()
        d_ref, f_ref, j_ref = c["d_ref"], c["f_ref"], c["j_ref"]
        res = R.evaluate_h_omega_dhill(self._base_4_passing(), d_ref, f_ref, j_ref)
        self.assertEqual(res["verdict"], "SUPPORTED")
        self.assertEqual(res["selected_J_star_index"], 33)
        self.assertEqual(res["fallback_decision"]["branch"], "SUPPORTED")

        # Clause 1a strict < boundary: exact E3 fails
        ts = self._base_4_passing()
        ts[3]["metrics"]["M_CAL"]["rmse_m"] = R.E3_M_CAL_RMSE_REF_M
        r1a = R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)
        self.assertEqual(r1a["verdict"], "FALSIFIED")
        self.assertFalse(r1a["clauses"]["1a_beat_E3_cal_rmse"]["pass"])
        self.assertEqual(r1a["fallback_decision"]["branch"], "FALSIFIED_F_MID")

        # Clause 1b <= boundary (when J3 is J* < 46.61, J4 at exact 0.70*G4 passes, +1e-6 fails)
        ts = self._base_4_passing()
        ts[2]["metrics"]["M_CAL"]["rmse_m"] = 44.0
        ts[2]["metrics"]["M_BASIN"]["dd_ratio"] = 0.95
        ts[3]["metrics"]["M_CAL"]["rmse_m"] = R.G4_RESCUE_RMSE_MAX_M
        self.assertEqual(R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)["verdict"], "SUPPORTED")
        ts[3]["metrics"]["M_CAL"]["rmse_m"] = R.G4_RESCUE_RMSE_MAX_M + 1e-6
        r1b = R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)
        self.assertEqual(r1b["verdict"], "FALSIFIED")
        self.assertFalse(r1b["clauses"]["1b_rescue_G4_cal_rmse"]["pass"])

        # Clause 2a, 2b, 3a, 3b boundaries
        for mutator, cl_key in (
            (lambda a: a[3]["fluting_4_8"].__setitem__("flute_ratio_4_8", 2.0001), "2a_flute_ratio_4_8_J_star"),
            (lambda a: a[3]["striping"].__setitem__("grid_orient_energy_ratio", 2.7130), "2b_E_grid_iso_J_star"),
            (lambda a: a[3]["metrics"]["M_BASIN"].__setitem__("dd_ratio", 0.7499), "3a_Dd_ratio_basin_J_star"),
            (lambda a: a[3]["metrics"]["M_BASIN"].__setitem__("dd_ratio", 1.2501), "3a_Dd_ratio_basin_J_star"),
            (lambda a: a[3]["channel_density"]["M_CAL"].__setitem__("rank_matched_f1_50m", R.E3_M_CAL_RMF1_REF), "3b_cal_rank_matched_f1_J_star"),
        ):
            ts = self._base_4_passing()
            mutator(ts)
            rx = R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)
            self.assertEqual(rx["verdict"], "FALSIFIED", cl_key)
            self.assertFalse(rx["clauses"][cl_key]["pass"], cl_key)

    def test_adv04_strict_pcg_lt_288000_and_hard_validity(self):
        c = ctx()
        d_ref, f_ref, j_ref = c["d_ref"], c["f_ref"], c["j_ref"]
        # 287999 passes strict < 288000 with >= 144000 warning True
        ts = self._base_4_passing()
        ts[0]["diag"]["total_diff_substeps"] = 287999
        ts[0]["diffusion_substeps_audit"]["total_diff_substeps"] = 287999
        r_ok = R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)
        self.assertEqual(r_ok["verdict"], "SUPPORTED")
        self.assertTrue(r_ok["hard_numerical_validity_per_trial"]["30"]["pcg_warning_ge_144000"])
        self.assertFalse(r_ok["hard_numerical_validity_per_trial"]["31"]["pcg_warning_ge_144000"])

        # Exactly 288000 FAILS strict < 288000 (even on non-selected J1!) -> FALSIFIED / F_NUM
        ts[0]["diag"]["total_diff_substeps"] = 288000
        ts[0]["diffusion_substeps_audit"]["total_diff_substeps"] = 288000
        r_sat = R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)
        self.assertEqual(r_sat["verdict"], "FALSIFIED")
        self.assertFalse(r_sat["hard_numerical_validity_all_4_pass"])
        self.assertEqual(r_sat["fallback_decision"]["branch"], "FALSIFIED_F_NUM")

        # Closure > 1e-11 or edge_ring != init -> FALSIFIED / F_NUM
        ts2 = self._base_4_passing()
        ts2[1]["solid_pore_closure"]["rel_closure_err"] = 1.01e-11
        self.assertEqual(R.evaluate_h_omega_dhill(ts2, d_ref, f_ref, j_ref)["verdict"], "FALSIFIED")
        ts3 = self._base_4_passing()
        ts3[2]["extra"]["edge_ring_equals_init"] = False
        self.assertEqual(R.evaluate_h_omega_dhill(ts3, d_ref, f_ref, j_ref)["verdict"], "FALSIFIED")

    def test_adv05_clause_2c_binds_both_Jstar_and_J4_plus_max_H(self):
        c = ctx()
        d_ref, f_ref, j_ref = c["d_ref"], c["f_ref"], c["j_ref"]
        # Case where J* == J3 (clean 4nb=0) and J4 satisfies 1b (RMSE 50 <= 54.86) BUT J4 has cliff spikes (4nb=14 > 13)!
        ts = self._base_4_passing()
        ts[2]["metrics"]["M_CAL"]["rmse_m"] = 43.0
        ts[2]["metrics"]["M_BASIN"]["dd_ratio"] = 0.95
        ts[3]["metrics"]["M_CAL"]["rmse_m"] = 50.0
        ts[3]["steep_relief"]["basin_count_slope_4nb_gt_Scrit"] = 13
        self.assertEqual(R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)["verdict"], "SUPPORTED")
        ts[3]["steep_relief"]["basin_count_slope_4nb_gt_Scrit"] = 14
        r_j4_cliff = R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)
        self.assertEqual(r_j4_cliff["selected_J_star_index"], 32)
        self.assertEqual(r_j4_cliff["verdict"], "FALSIFIED")
        self.assertFalse(r_j4_cliff["clauses"]["2c_steep_and_sediment_guard_ADV05"]["J4_4nb_pass"])
        self.assertFalse(r_j4_cliff["clauses"]["2c_steep_and_sediment_guard_ADV05"]["pass"])

        # max_H_final strict < F4 exact
        ts_h = self._base_4_passing()
        ts_h[3]["diag"]["max_H_final"] = R.F4_MAX_H_FINAL_REF_M
        r_h = R.evaluate_h_omega_dhill(ts_h, d_ref, f_ref, j_ref)
        self.assertEqual(r_h["verdict"], "FALSIFIED")
        self.assertFalse(r_h["clauses"]["2c_steep_and_sediment_guard_ADV05"]["J_star_max_H_pass"])

    def test_adv06_mece_fallback_branches_and_not_testable(self):
        c = ctx()
        d_ref, f_ref, j_ref = c["d_ref"], c["f_ref"], c["j_ref"]
        # F_OVER: bias(J4) < -25 m
        ts = self._base_4_passing()
        ts[3]["metrics"]["M_CAL"]["rmse_m"] = 60.0
        ts[3]["metrics"]["M_CAL"]["bias_m"] = -35.0
        self.assertEqual(R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)["fallback_decision"]["branch"], "FALSIFIED_F_OVER")

        # F_STALL: Dd < 0.75 with bias >= -25
        ts = self._base_4_passing()
        ts[3]["metrics"]["M_BASIN"]["dd_ratio"] = 0.65
        self.assertEqual(R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)["fallback_decision"]["branch"], "FALSIFIED_F_STALL")

        # F_MID (ADV-06 middle zone): 1b passes (<=54.86), bias >= -25, Dd >= 0.75, yet 1a fails (>=46.61)
        ts = self._base_4_passing()
        ts[3]["metrics"]["M_CAL"]["rmse_m"] = 48.0
        ts[3]["extra"]["mc_resid_M_CAL"] = 55.0
        r_mid1 = R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)
        self.assertEqual(r_mid1["fallback_decision"]["branch"], "FALSIFIED_F_MID")
        self.assertEqual(r_mid1["fallback_decision"]["sub_regime"], "mild_under_incision_mc_resid_gt_40m")
        ts[3]["extra"]["mc_resid_M_CAL"] = 20.0
        r_mid2 = R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)
        self.assertEqual(r_mid2["fallback_decision"]["branch"], "FALSIFIED_F_MID")
        self.assertEqual(r_mid2["fallback_decision"]["sub_regime"], "relief_compression_mc_resid_le_40m")

        # F_OTHER: 1a passes, bias >= -25, Dd in [0.75, 1.25], yet 3b fails
        ts = self._base_4_passing()
        ts[3]["channel_density"]["M_CAL"]["rank_matched_f1_50m"] = 0.30
        self.assertEqual(R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)["fallback_decision"]["branch"], "FALSIFIED_F_OTHER")

        # NOT_TESTABLE: J4 crashed/missing
        ts = self._base_4_passing()
        ts[3] = self._mk_trial(33, 3e-5, 0.0, comp=False, diag_ok=0)
        r_nt = R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)
        self.assertEqual(r_nt["verdict"], "NOT_TESTABLE")
        self.assertEqual(r_nt["fallback_decision"]["branch"], "NOT_TESTABLE")

        # NOT_TESTABLE: undefined E_grid_iso while all other clauses pass
        ts = self._base_4_passing()
        ts[3]["striping"]["grid_orient_energy_ratio"] = None
        self.assertEqual(R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)["verdict"], "NOT_TESTABLE")

        # Non-required J1 crashed while J2..J4 valid -> FALSIFIED (fails all-4 hard validity)
        ts = self._base_4_passing()
        ts[0] = self._mk_trial(30, 1e-6, 0.0, comp=False, diag_ok=0)
        r_j1 = R.evaluate_h_omega_dhill(ts, d_ref, f_ref, j_ref)
        self.assertEqual(r_j1["verdict"], "FALSIFIED")
        self.assertEqual(r_j1["fallback_decision"]["branch"], "FALSIFIED_F_NUM")


class TestParityAndAbi(unittest.TestCase):
    def test_spec_and_config_parity_with_att108a_c_e_g_i_k_m(self):
        sp = R.spec_parity_with_predecessors(ROOT)
        self.assertTrue(sp["pass"], sp)
        self.assertEqual(sp["engine_differing_keys_vs_att108i"], ["omega_crit"])
        self.assertEqual(sp["engine_differing_keys_vs_att108e"], ["D_hill", "omega_crit"])
        self.assertEqual(sp["engine_differing_keys_vs_att108k"], ["D_hill", "omega_crit"])
        self.assertEqual(sp["engine_differing_keys_vs_att108g"], ["A_crit", "D_hill", "omega_crit"])
        self.assertEqual(sp["engine_differing_keys_vs_att108m"], ["D_hill", "omega_crit", "routing_mode"])
        for k in R.KR_GRID:
            self.assertTrue(sp["cfg_vs_att108i"][repr(k)]["only_omega_crit_0_to_30"])
            self.assertTrue(sp["cfg_vs_att108e"][repr(k)]["only_Dhill_and_omega_crit"])

    def test_code_parity_with_att108a_c_e_g_i_k_m(self):
        cp = R.code_parity(ROOT)
        self.assertTrue(cp["pass"], cp)
        self.assertEqual(cp["n_total_ast_verified"], 61)
        self.assertFalse(cp["imports_predecessor_runner"])

    def test_code_parity_detects_tamper(self):
        src = (HERE / R.RUNNER_NAME).read_text(encoding="utf-8")
        bad1 = src.replace("rmse = float(np.sqrt(np.mean(diff * diff)))",
                           "rmse = float(np.sqrt(np.mean(diff * diff))) * 1.0", 1)
        bad2 = src.replace("dM_obs = M_final - M_init",
                           "dM_obs = (M_final - M_init) * 1.0", 1)
        self.assertNotEqual(src, bad1)
        self.assertNotEqual(src, bad2)
        with tempfile.TemporaryDirectory() as td:
            p1, p2 = Path(td) / "x1.py", Path(td) / "x2.py"
            p1.write_text(bad1, encoding="utf-8")
            p2.write_text(bad2, encoding="utf-8")
            cp1 = R.code_parity(ROOT, own_path=str(p1))
            cp2 = R.code_parity(ROOT, own_path=str(p2))
        self.assertFalse(cp1["pass"])
        self.assertIn("compute_metrics", cp1["differing_vs_att108m_shared"])
        self.assertFalse(cp2["pass"])
        self.assertIn("compute_solid_pore_closure", cp2["differing_vs_att108m_closure_diff"])

    def test_abi_cpp_omega_crit_adv02_and_cfg(self):
        a = R.abi_check(ROOT)
        self.assertTrue(a["pass"], a)
        cpp_path = ROOT / R.PINS["e0_source_cpp"]["path"]
        c_om = R.verify_cpp_omega_crit_equations(cpp_path)
        self.assertTrue(c_om["pass"], c_om)
        self.assertTrue(R.verify_cpp_omega_crit_equations(ROOT)["pass"])
        self.assertTrue(R.verify_cpp_dhill_equations(ROOT)["pass"])
        for req_key in (
            "L23_softplus_sig", "L28_softplus_pos", "L29_softplus_neg", "L30_softplus_end",
            "L369_SimConfig_omega_crit", "L1379_omega_c", "L1380_omega_w", "L1381_has_omega",
            "L1557_Kr_eff_init", "L1559_S_old_lagged", "L1561_psi_softplus", "L1562_Kr_eff_scale",
            "L1611_psi_r_throttled", "L1612_Er_rate_throttled", "L1613_Es_cap_unthrottled",
            "L1640_dEr_throttled", "L1651_gs_min_2_passes",
            "L2056_diff_apply_loop", "L2068_diff_V_bed", "L2070_diff_strip_R", "L2074_diff_apply_end",
            "L2077_run_space_lem", "L2165_precompute_jointing_micro",
            "L2177_compute_solid_mass", "L2180_solid_pore_sum", "L2276_dM_tot_obs", "L2282_cumulative_rel_mass_residual",
        ):
            self.assertTrue(c_om.get(req_key), req_key)
        self.assertEqual(ctypes.sizeof(R.SimConfig), 728)
        self.assertEqual(ctypes.sizeof(R.SimDiagnostics), 104)
        for k in R.KR_GRID:
            v = R.trial_cfg_values(k)
            self.assertEqual(R.validate_cfg_against_cpp(v), [])
            self.assertEqual((v["routing_mode"], v["mfd_p"], v["A_crit"], v["D_hill"], v["omega_crit"]),
                             (2, 2.0, 0.0, 0.025, 30.0))
        for field, bad_val in (("omega_crit", 0.0), ("omega_crit", 15.0), ("D_hill", 0.005),
                               ("routing_mode", 3), ("A_crit", 50000.0)):
            bv = R.trial_cfg_values(1e-5)
            bv[field] = bad_val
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
        ):
            self.assertEqual(spec[k_s], json.loads(json.dumps(tbl)), k_s)
        self.assertEqual([t["index"] for t in spec["frozen_design"]["trials"]], [30, 31, 32, 33])
        self.assertEqual(spec["frozen_design"]["execution_attempt_label"], "ATT-109-C")
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["omega_crit"], 30.0)
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["D_hill"], 0.025)
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["routing_mode"], 2)
        self.assertEqual(spec["frozen_design"]["caps"]["png_bytes_each"], 3670016)
        self.assertEqual(spec["frozen_design"]["caps"]["results_storage_bytes"], 52428800)
        self.assertEqual(spec["frozen_design"]["remediation_revision"], "ATT-109-B-R2")
        self.assertEqual(spec["frozen_design"]["predecessors"]["att109b_r1_hold"]["review_sha256"],
                         "05afec2c4ac699b9ea0510b0a7b32251c46237c3410184a4724933bc5ae3fd52")
        self.assertIn("v9_9_cp109b_r2_elder_creek_omega_dhill", spec["execute_command_template"])

    def test_file_modes_no_pycache_no_results_no_npz(self):
        for f in R.PACKAGE_FILES + [R.MANIFEST_NAME]:
            p = HERE / f
            self.assertTrue(p.is_file(), f)
            self.assertEqual(p.stat().st_mode & 0o777, 0o644, f)
            self.assertFalse(p.is_symlink())
        self.assertFalse((HERE / "__pycache__").exists())
        self.assertFalse((HERE / "results").exists())
        self.assertEqual(list(HERE.glob("*.npz")), [])

    def test_design_size_and_required_advisories(self):
        p = HERE / R.DESIGN_NAME
        self.assertLessEqual(p.stat().st_size, 32 * 1024)
        txt = p.read_text(encoding="utf-8")
        self.assertIn(R.FROZEN["banner"], txt)
        self.assertIn("35.145814 m", txt)
        self.assertIn("49.762504 m", txt)
        self.assertIn("L2056–L2074", txt)
        self.assertIn("48 with publisher DOIs", txt)
        self.assertIn("< 288,000", txt)
        self.assertIn("FALSIFIED_F_MID", txt)
        self.assertIn("PER-PNG", txt)
        self.assertIn("untouched complete watershed", txt)
        self.assertIn("v9_9_cp109b_r2_elder_creek_omega_dhill", txt)
        self.assertIn("05afec2c", txt)

    def test_design_md_section2_table_parity(self):
        """Automated cell-by-cell verification of ALL 30 rows (obs + trials 1..29) in V99B_CP109B_DESIGN.md Section 2."""
        import re as _re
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
        self.assertEqual(len(data_rows), 30, "Expected obs + 29 historical trial rows")

        with open(ROOT / R.MN_PINS["att108n_trend_csv"]["path"], newline="", encoding="utf-8") as f:
            csv_by_idx = {int(r["trial_index"]): r for r in csv.DictReader(f)}
        spec = R.strict_json_load(HERE / R.SPEC_NAME)
        dr = spec["readiness_evidence"]["diagnostic_references"]
        ref_by_idx = {}
        for gkey in ("att108b", "att108d", "att108f", "att108h", "att108j", "att108l", "att108n"):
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
        ):
            sd = R.strict_json_load(ROOT / sp_path)
            for t in sd["trials"]:
                max_h_by_idx[int(t["index"])] = (t.get("diag") or {}).get("max_H_final")

        def _clean(cell):
            return cell.replace("**", "").replace("`", "").strip()

        def _parse_pair(s):
            m = _re.fullmatch(r"([0-9.]+)\s+\(([0-9.]+)\)", s)
            self.assertIsNotNone(m, "Bad pair format: %r" % (s,))
            return m.group(1), m.group(2)

        def _parse_triple(s):
            m = _re.fullmatch(r"([0-9.]+)\s+\(([0-9.]+)/([0-9.]+)\)", s)
            self.assertIsNotNone(m, "Bad triple format: %r" % (s,))
            return m.group(1), m.group(2), m.group(3)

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

        # Rows 1..29
        for idx in range(1, 30):
            cols = [_clean(c) for c in data_rows[idx].strip().strip("|").split("|")]
            self.assertEqual(len(cols), 10, f"Row {idx} column count")
            self.assertEqual(int(cols[0]), idx)
            crow = csv_by_idx[idx]
            src = dr["B0"] if idx == 1 else ref_by_idx[idx]
            exp_rmse = "%.2f" % float(crow["rmse_cal"])
            exp_cal_rm = "%.3f" % src["channel_density"]["M_CAL"]["rank_matched_f1_50m"]
            self.assertEqual(_parse_pair(cols[2]), (exp_rmse, exp_cal_rm), f"Row {idx} M_CAL RMSE/rmF1")
            self.assertEqual(_parse_triple(cols[3]), (
                "%.3f" % float(crow["f1_hold"]),
                "%.3f" % src["channel_density"]["M_HOLD"]["precision_50m"],
                "%.3f" % src["channel_density"]["M_HOLD"]["recall_50m"],
            ), f"Row {idx} M_HOLD F50/P50/R50")
            self.assertEqual(_parse_triple(cols[4]), (
                "%.4f" % src["channel_density"]["M_HOLD"]["rank_matched_f1_50m"],
                "%.4f" % src["channel_density"]["M_HOLD_WEST"]["rank_matched_f1_50m"],
                "%.4f" % src["channel_density"]["M_HOLD_EAST"]["rank_matched_f1_50m"],
            ), f"Row {idx} M_HOLD rmF1_50 W/E")
            self.assertEqual(_parse_pair(cols[5]), (
                "%.3f" % src["fluting_4_8"]["flute_ratio_4_8"],
                "%.3f" % src["fluting_4_8"]["flute_ratio_4_8_masked_basin"],
            ), f"Row {idx} flute_4_8")
            eiso = src["striping"]["grid_orient_energy_ratio"]
            self.assertEqual(cols[6], "n/a" if eiso is None else ("%.3f" % eiso), f"Row {idx} E_grid_iso")
            self.assertEqual(cols[7], "%.3f" % float(crow["dd_ratio_basin"]), f"Row {idx} Dd_basin")
            self.assertEqual(cols[8], str(int(src["steep_relief"]["basin_count_slope_4nb_gt_Scrit"])), f"Row {idx} 4nb>1.25")
            mh = max_h_by_idx[idx]
            if idx == 1:
                self.assertIsNone(mh)
                self.assertEqual(cols[9], "—")
            else:
                self.assertIsNotNone(mh, f"Row {idx} must have certified numeric max_H")
                self.assertEqual(cols[9], "%.2f" % mh, f"Row {idx} max_H")
                if idx == 17:
                    self.assertEqual(_parse_pair(cols[2])[0], "45.72")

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
        for tag in ("att108a", "att108c", "att108e", "att108g", "att108i", "att108k", "att108m", "att109a"):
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

    def _run(self, fail_k=None, pcg_sat_k=None):
        calls = []
        obs = ctx()["arrs"]["obs"]

        def fake_solver(cfgv, R0, H0, timeout_s):
            calls.append((cfgv["K_r"], cfgv["routing_mode"], cfgv["mfd_p"],
                          cfgv["A_crit"], cfgv["D_hill"], cfgv["omega_crit"], R0))
            if cfgv["K_r"] == fail_k:
                return {"rc": -3, "diag": {"ok": 0}, "eta": None, "call_wall_s": 0.1, "error": None, "timeout": False}
            alpha = 0.60 if cfgv["K_r"] >= 3.0e-5 else (0.35 if cfgv["K_r"] >= 1.0e-5 else 0.15)
            z = R0.copy()
            z[1:-1, 1:-1] = (1.0 - alpha) * R0[1:-1, 1:-1] + alpha * obs[1:-1, 1:-1]
            dM = float(R.DX * R.DX * np.sum(z - R0))
            substeps = 288000 if cfgv["K_r"] == pcg_sat_k else 6400
            diag = {
                "ok": 1, "max_slope_final": 1.05, "total_diff_substeps": substeps,
                "max_H_final": 11.2, "mean_H_final": 0.0,
                "total_tectonic_solid_m3": 1.2195e9, "total_sed_in_solid_m3": 0.0,
                "total_rock_eroded_m3": 1.0e9, "total_fines_lost_m3": 2.0e8,
                "total_fluvial_out_m3": 1.2195e9 - 2.0e8 - dM, "total_hill_out_m3": 0.0,
                "max_step_rel_mass_residual": 1.0e-12, "cumulative_rel_mass_residual": 1.0e-13,
            }
            return {"rc": 0, "diag": diag, "eta": z.ravel(), "call_wall_s": 0.1, "error": None, "timeout": False}

        td = Path(tempfile.mkdtemp(prefix="cp109b_test_"))
        s = R.execute_trials(td, ROOT, solver=fake_solver)
        return td, s, calls

    def test_pipeline_all_4_valid_33_row_trend_and_render(self):
        td, s, calls = self._run(fail_k=None)
        try:
            self.assertEqual(len(calls), 4)
            icbc = ctx()["arrs"]["IC_BC"]
            for kr, rm, mp, ac, dh, om, r0 in calls:
                self.assertEqual((rm, mp, ac, dh, om), (2, 2.0, 0.0, 0.025, 30.0))
                self.assertTrue(np.array_equal(r0, icbc))
            self.assertEqual(s["solver_calls_used"], 4)
            res = td / "results"
            with open(res / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], R.BENCH_COLS)
            self.assertEqual(len(R.BENCH_COLS), 25)
            self.assertEqual(len(rows), 34)  # header + 33 rows
            self.assertEqual([r[0] for r in rows[1:]], [str(i) for i in range(1, 34)])
            # Header + rows 1-29 match frozen ATT-108-N CSV verbatim byte-for-byte
            with open(ROOT / R.MN_PINS["att108n_trend_csv"]["path"], newline="") as f:
                frozen_n = list(csv.reader(f))
            self.assertEqual(rows[:30], frozen_n)
            for r in rows[30:]:
                self.assertEqual(r[1:6], ["ATT-109-C", "MEASURED_EDGE_BAND", "IMFD_P2", "0.0", "0.025"])
            with open(res / "cp109b_failures.csv", newline="") as f:
                self.assertEqual(list(csv.reader(f)), [R.FAIL_COLS])
            summ = R.strict_json_load(res / "cp109b_run_summary.json")
            self.assertEqual(summ["attempt"], "ATT-109-C")
            self.assertEqual(summ["omega_crit"], 30.0)
            self.assertEqual(summ["D_hill_m2_yr"], 0.025)
            self.assertEqual(summ["selected_trial_index"], 33)
            self.assertEqual(summ["hypothesis_H_OMEGA_DHILL"]["verdict"], "SUPPORTED")
            t33 = [t for t in summ["trials"] if t["index"] == 33][0]
            self.assertTrue(t33["hard_numerical_validity"]["pass"])
            self.assertIn("spectrum_2_8c", t33)
            for dk in ("delta_vs_att108j_same_K", "delta_vs_att108f_same_K",
                       "delta_vs_att108n_same_K", "delta_vs_att108l_same_K",
                       "delta_vs_att108h_same_K", "delta_vs_att108d_same_K",
                       "delta_vs_att108b_same_K", "delta_vs_B0"):
                self.assertIn(dk, t33)
            for p in res.iterdir():
                if p.suffix == ".png":
                    self.assertLessEqual(p.stat().st_size, R.FROZEN["caps"]["png_bytes_each"])
            self.assertTrue((res / "cp108_elder_creek_benchmark_trend.png").is_file())
            self.assertEqual(len(list(res.glob("cp109b_trial*_terminal.png"))), 4)
            self.assertEqual(len(list(res.glob("cp109b_trial*_terminal_eta.npz"))), 4)
            self.assertLessEqual(s["results_bytes"], R.FROZEN["caps"]["results_storage_bytes"])
            self.assertEqual(R.privacy_scan([p for p in res.iterdir()]), [])
            with self.assertRaises(R.GuardError):
                R.execute_trials(td, ROOT, solver=lambda *a: None)
        finally:
            shutil.rmtree(td)

    def test_pipeline_with_j4_crash_and_pcg_saturation(self):
        td, s, _ = self._run(fail_k=3e-5)
        try:
            res = td / "results"
            with open(res / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual([r[0] for r in rows[1:]], [str(i) for i in range(1, 33)])
            summ = R.strict_json_load(res / "cp109b_run_summary.json")
            self.assertEqual(summ["hypothesis_H_OMEGA_DHILL"]["verdict"], "NOT_TESTABLE")
        finally:
            shutil.rmtree(td)

        td2, s2, _ = self._run(pcg_sat_k=1e-6)
        try:
            res2 = td2 / "results"
            with open(res2 / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows2 = list(csv.reader(f))
            self.assertEqual([r[0] for r in rows2[1:]], [str(i) for i in range(1, 30)] + ["31", "32", "33"])
            with open(res2 / "cp109b_failures.csv", newline="") as f:
                fails2 = list(csv.reader(f))
            self.assertEqual(len(fails2), 2)
            self.assertIn("total_diff_substeps_ge_288000", fails2[1][4])
            summ2 = R.strict_json_load(res2 / "cp109b_run_summary.json")
            self.assertEqual(summ2["hypothesis_H_OMEGA_DHILL"]["verdict"], "FALSIFIED")
            self.assertEqual(summ2["hypothesis_H_OMEGA_DHILL"]["fallback_decision"]["branch"], "FALSIFIED_F_NUM")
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
