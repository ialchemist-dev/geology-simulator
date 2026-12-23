#!/usr/bin/env python3
"""Offline readiness tests for CP108 / ATT-108-M (execution label ATT-108-N): Elder Creek Hybrid IMFD (routing_mode = 3).

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B test_v98m_cp108m_readiness.py
No dylib is ever loaded: ctypes.CDLL, ctypes.PyDLL, ctypes.cdll.LoadLibrary and
ctypes.LibraryLoader.LoadLibrary are hard-blocked in this process for the whole run, and
child-process tests use fake targets only. All writes go to temp dirs.
This file imports only the CP108M runner (never ATT-108-A, C, E, G, I or K runners).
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
import run_v98m_cp108m_hybrid_imfd as R  # noqa: E402  (the CP108M runner only)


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


class TestPins(unittest.TestCase):
    def test_all_124_upstream_pins_match(self):
        b = R.verify_pins(ROOT)
        ab = R.verify_ab_pins(ROOT)
        cd = R.verify_cd_pins(ROOT)
        ef = R.verify_ef_pins(ROOT)
        gh = R.verify_gh_pins(ROOT)
        ij = R.verify_ij_pins(ROOT)
        kl = R.verify_kl_pins(ROOT)
        self.assertEqual(len(b), 7)
        self.assertEqual(len(ab), 21)
        self.assertEqual(len(cd), 20)
        self.assertEqual(len(ef), 19)
        self.assertEqual(len(gh), 19)
        self.assertEqual(len(ij), 19)
        self.assertEqual(len(kl), 19)
        self.assertEqual(len(b) + len(ab) + len(cd) + len(ef) + len(gh) + len(ij) + len(kl), 124)
        self.assertEqual(R.KL_PINS["att108l_trend_csv"]["sha256"],
                         "5886e0de87a5e1220fbfa149af4e554a2ec8ffe678da6ee2ff46f5a7d6d7c458")
        self.assertEqual(R.KL_PINS["att108l_run_summary"]["sha256"],
                         "e27d4447c4f739f02f25a9fe325d8df3a007c0f9b15474258dffb8bec13860b9")
        self.assertEqual(R.KL_PINS["att108l_outcome_audit"]["sha256"],
                         "c0768595096a328e0ff05247c8ceda2bfd53a937707fbdbf2953ab188dfb25e0")

    def test_pin_mismatch_fails_closed(self):
        saved = R.KL_PINS["att108l_trend_csv"]["sha256"]
        try:
            R.KL_PINS["att108l_trend_csv"]["sha256"] = "0" * 64
            with self.assertRaises(R.GuardError):
                R.read_att108l_trend(ROOT)
        finally:
            R.KL_PINS["att108l_trend_csv"]["sha256"] = saved

    def test_denylist(self):
        all_pins = (list(R.PINS.values()) + list(R.AB_PINS.values())
                    + list(R.CD_PINS.values()) + list(R.EF_PINS.values())
                    + list(R.GH_PINS.values()) + list(R.IJ_PINS.values())
                    + list(R.KL_PINS.values()))
        self.assertEqual(len(all_pins), 124)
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
    def test_b0_and_all_24_predecessors_exact_parity(self):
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
        self.assertEqual(c["h_summary_parity"]["att108h_H_ACRIT_verdict"], "FALSIFIED")
        self.assertEqual(c["j_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["j_summary_parity"]["att108j_selected_trial_index"], 20)
        self.assertEqual(c["j_summary_parity"]["att108j_H_DHILL_verdict"], "FALSIFIED")
        self.assertEqual(c["l_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["l_summary_parity"]["att108l_selected_trial_index"], 24)
        self.assertEqual(c["l_summary_parity"]["att108l_H_DHILL_MID_verdict"], "FALSIFIED")
        self.assertEqual(len(c["hist_density_by_idx"]), 25)
        for t in R.TRIALS:
            for ref in (c["b_ref"], c["d_ref"], c["f_ref"], c["h_ref"], c["j_ref"], c["l_ref"]):
                rv = ref[t["K_r"]]
                self.assertEqual(R.metrics_match_trend_row(rv["metrics"], c["seed"][rv["index"] - 1]), [])

    def test_exact_rank_matched_bounds_across_25_trials(self):
        rb = ctx()["rm_diff_bounds_25_trials"]
        self.assertEqual(rb["n_historical_trials"], 25)
        self.assertTrue(rb["within_frozen_bounds"])
        self.assertLessEqual(rb["max_abs_diff_M_HOLD"], 0.0051)
        self.assertAlmostEqual(rb["max_abs_diff_M_HOLD"], 0.005022, places=6)
        self.assertIn("F1", rb["max_abs_diff_M_HOLD_trial"])
        self.assertLessEqual(rb["max_abs_diff_all_5_masks"], 0.0090)
        self.assertAlmostEqual(rb["max_abs_diff_all_5_masks"], 0.008944, places=6)
        self.assertIn("G2", rb["max_abs_diff_all_5_masks_trial_mask"])
        self.assertIn("M_HOLD_WEST", rb["max_abs_diff_all_5_masks_trial_mask"])

    def test_holdout_subbasins_and_density_match_att108h_j_l_audits(self):
        c = ctx()
        e3 = c["f_ref"][1e-5]["channel_density"]
        e4 = c["f_ref"][3e-5]["channel_density"]
        f4 = c["h_ref"][3e-5]["channel_density"]
        g3 = c["j_ref"][1e-5]["channel_density"]
        h3 = c["l_ref"][1e-5]["channel_density"]
        h4 = c["l_ref"][3e-5]["channel_density"]
        for got, exp in (
            (e3["M_HOLD"]["rank_matched_f1_50m"], 0.3859),
            (e3["M_CAL"]["rank_matched_f1_50m"], 0.352426),
            (e4["M_CAL"]["rank_matched_f1_50m"], 0.337697),
            (f4["M_HOLD"]["rank_matched_f1_50m"], 0.4039),
            (g3["M_HOLD"]["precision_50m"], 0.4626),
            (h3["M_HOLD"]["rank_matched_f1_50m"], 0.3504),
            (h3["M_HOLD"]["precision_50m"], 0.3604),
            (h3["M_CAL"]["rank_matched_f1_50m"], 0.3768),
            (h4["M_HOLD"]["rank_matched_f1_50m"], 0.3742),
        ):
            self.assertAlmostEqual(got, exp, places=4)
        self.assertAlmostEqual(c["f_ref"][1e-5]["metrics"]["M_CAL"]["rmse_m"], 46.607488, places=6)
        self.assertAlmostEqual(c["l_ref"][1e-5]["metrics"]["M_BASIN"]["dd_ratio"], 0.866692, places=6)
        self.assertAlmostEqual(c["l_ref"][3e-5]["metrics"]["M_BASIN"]["dd_ratio"], 1.460987, places=6)

    def test_solid_pore_closure_and_diffusion_substeps_on_att108l(self):
        r0 = ctx()["arrs"]["IC_BC"]
        sl = R.strict_json_load(ROOT / R.KL_PINS["att108l_run_summary"]["path"])
        for t in sl["trials"]:
            z = R.att108l_eta(ROOT, t["index"])
            cl = R.compute_solid_pore_closure(z, r0, t["diag"])
            da = R.diffusion_substeps_audit(t["diag"])
            self.assertTrue(cl["complete_diag_budget"])
            self.assertLess(cl["rel_closure_err"], 5e-13)
            self.assertLess(cl["abs_closure_err_m3"], 1e-3)
            self.assertTrue(da["within_cap"])
            self.assertEqual(da["pcg_iter_cap"], 288000)
            self.assertLess(da["frac_of_cap"], 0.10)
        cl_empty = R.compute_solid_pore_closure(r0, r0, {"ok": 1})
        self.assertFalse(cl_empty["complete_diag_budget"])
        self.assertIsNone(cl_empty["rel_closure_err"])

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


class TestHybridMechanismAndHHybrid(unittest.TestCase):
    def test_hybrid_p_local_schedule_and_basin_fraction(self):
        c = ctx()
        mb = c["arrs"]["M_BASIN"]
        a_obs = c["obs_topo"]["A_m2"][mb]
        n_lt = int(np.sum(a_obs < R.HYBRID_A_TRANS_M2))
        self.assertEqual(n_lt, 25471)
        self.assertAlmostEqual(n_lt / float(mb.sum()), 25471.0 / 27033.0, places=12)
        self.assertAlmostEqual(R._p_local_hybrid(6250.0), 2.0 + 10.0 / 65.0, places=12)
        self.assertAlmostEqual(R._p_local_hybrid(50000.0), 7.0, places=12)
        self.assertAlmostEqual(R._p_local_hybrid(100000.0), 10.0, places=12)
        self.assertAlmostEqual(R._p_local_hybrid(250000.0), 2.0 + 10.0 / 1.04, places=12)
        self.assertGreaterEqual(R._p_local_hybrid(1000000.0), 11.975)

    def test_synthetic_striping_fluting_and_density_controls(self):
        c = ctx()
        s_ctrl = R.striping_sanity_controls(c["arrs"], c["obs_topo"])
        self.assertTrue(s_ctrl["pass"], s_ctrl)
        f_ctrl = R.fluting_sanity_controls(c["arrs"], c["obs_fluting"])
        self.assertTrue(f_ctrl["pass"], f_ctrl)
        cd_ctrl = R.channel_density_sanity_controls(
            c["arrs"], c["obs_topo"], c["all_masks"], c["f_ref"], c["h_ref"])
        self.assertTrue(cd_ctrl["pass"], cd_ctrl)
        self.assertEqual(cd_ctrl["inf_M_HOLD_sample"]["rank_matched_f1_50m_3x"], 1.0)
        self.assertGreater(cd_ctrl["inf_M_HOLD_sample"]["buf_cov_50m_3x"],
                           cd_ctrl["inf_M_HOLD_sample"]["buf_cov_50m_obs"])
        self.assertLess(cd_ctrl["inf_M_HOLD_sample"]["lift_50m_3x"],
                        cd_ctrl["inf_M_HOLD_sample"]["lift_50m_obs"])

    def test_rank_matched_row_major_tie_break_determinism(self):
        mask = np.ones((4, 4), dtype=bool)
        obs_A = np.zeros((4, 4), dtype=np.float64)
        obs_A[0, 0] = 3.0e5
        obs_A[0, 1] = 3.0e5
        sim_A = np.full((4, 4), 1.0e5, dtype=np.float64)
        sim_A[0, 0] = 2.0e5
        res = R.compute_channel_density_diag({"A_m2": sim_A}, {"A_m2": obs_A}, {"M": mask})["M"]
        self.assertEqual(res["n_obs_main_ch"], 2)
        self.assertEqual(res["n_sim_main_ch"], 0)
        self.assertEqual(res["buf_cov_50m"], 0.0)
        self.assertIsNone(res["lift_50m"])
        self.assertEqual(res["rank_matched_exact_n_f1_50m"], 1.0)
        self.assertEqual(res["rank_matched_exact_n_f1_25m"], 1.0)

    def test_steep_slope_diagnostic_controls(self):
        c = ctx()
        a, topo = c["arrs"], c["obs_topo"]
        xx = np.arange(R.NX, dtype=np.float64)[None, :] * R.DX
        z_steep = np.broadcast_to(1.5 * xx, (R.NY, R.NX)).copy()
        z_mild = np.broadcast_to(1.0 * xx, (R.NY, R.NX)).copy()
        sr_steep = R.steep_slope_and_relief_diag(z_steep, a, topo)
        sr_mild = R.steep_slope_and_relief_diag(z_mild, a, topo)
        self.assertAlmostEqual(sr_steep["max_slope_final_grid"], 1.5, places=12)
        self.assertEqual(sr_steep["basin_frac_slope_4nb_gt_Scrit"], 1.0)
        self.assertEqual(sr_mild["basin_frac_slope_4nb_gt_Scrit"], 0.0)
        self.assertEqual(c["h_ref"][3e-5]["steep_relief"]["basin_count_slope_4nb_gt_Scrit"], 82)
        self.assertEqual(c["l_ref"][3e-5]["steep_relief"]["basin_count_slope_4nb_gt_Scrit"], 0)

    def test_h_hybrid_verdict_all_three_clauses_and_edge_cases(self):
        f_ref = {
            1e-5: {
                "metrics": {"M_BASIN": {"dd_ratio": 1.10}, "M_CAL": {"rmse_m": 46.60}},
                "channel_density": {"M_CAL": {"rank_matched_f1_50m": 0.352}},
                "fluting_4_8": {"P_off_4_8": 100.0, "P_off_4_8_masked_basin": 90.0},
            },
            3e-5: {
                "metrics": {"M_BASIN": {"dd_ratio": 1.45}, "M_CAL": {"rmse_m": 87.10}},
                "channel_density": {"M_CAL": {"rank_matched_f1_50m": 0.338}},
                "fluting_4_8": {"P_off_4_8": 500.0, "P_off_4_8_masked_basin": 450.0},
            },
        }
        d_ref = {
            1e-5: {"striping": {"grid_orient_energy_ratio": 3.2}},
            3e-5: {"striping": {"grid_orient_energy_ratio": 4.0}},
        }
        mk = lambda idx, e, dd, rm_cal, rmse_cal, ok=True, p=120.0, pm=100.0: {
            "index": idx, "comparable": ok,
            "striping": {"grid_orient_energy_ratio": e},
            "metrics": {"M_BASIN": {"dd_ratio": dd}, "M_CAL": {"rmse_m": rmse_cal}},
            "channel_density": {"M_CAL": {"rank_matched_f1_50m": rm_cal}},
            "fluting_4_8": {"P_off_4_8": p, "flute_ratio_4_8": 1.2,
                            "P_off_4_8_masked_basin": pm, "flute_ratio_4_8_masked_basin": 1.1},
        }
        # Exact passing boundary across all 3 clauses (notice fluting > 0.70x E does NOT fail primary verdict,
        # and RMSE(M_CAL, I4) > E4 does NOT fail Clause 3 because RMSE non-regression applies at 1e-5 only!)
        res_ok = R.evaluate_h_hybrid(
            [mk(28, 2.4, 0.75, 0.3521, 46.60, p=120.0),
             mk(29, 3.0, 1.4499, 0.3381, 95.0, p=600.0)],
            f_ref, d_ref,
        )
        self.assertEqual(res_ok["verdict"], "SUPPORTED")
        self.assertTrue(res_ok["per_K"]["1e-05"]["clause_3b_cal_rmse_applies"])
        self.assertTrue(res_ok["per_K"]["1e-05"]["clause_3b_cal_rmse_pass"])
        self.assertFalse(res_ok["per_K"]["3e-05"]["clause_3b_cal_rmse_applies"])
        self.assertIsNone(res_ok["per_K"]["3e-05"]["clause_3b_cal_rmse_pass"])
        self.assertFalse(res_ok["per_K"]["1e-05"]["secondary_fluting_le_0p70x_E_met"])
        self.assertAlmostEqual(res_ok["per_K"]["1e-05"]["secondary_ratio_P_off_4_8_vs_E"], 1.2, places=9)

        # Clause 1 fail (striping relapse at 1e-5 or 3e-5) -> FALSIFIED
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, 2.4001, 0.95, 0.36, 46.0), mk(29, 2.5, 1.20, 0.35, 86.0)], f_ref, d_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, 1.5, 0.95, 0.36, 46.0), mk(29, 3.0001, 1.20, 0.35, 86.0)], f_ref, d_ref)["verdict"], "FALSIFIED")

        # Clause 2 fail: below 0.75 collapse floor OR >= E_k upper bound -> FALSIFIED
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, 1.5, 0.7499, 0.36, 46.0), mk(29, 2.0, 1.20, 0.35, 86.0)], f_ref, d_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, 1.5, 1.10, 0.36, 46.0), mk(29, 2.0, 1.20, 0.35, 86.0)], f_ref, d_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, 1.5, 0.95, 0.36, 46.0), mk(29, 2.0, 1.45, 0.35, 86.0)], f_ref, d_ref)["verdict"], "FALSIFIED")

        # Clause 3a fail: equal or lower M_CAL rank_matched_f1_50m (strict >) at 1e-5 or 3e-5 -> FALSIFIED
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, 1.5, 0.95, 0.352, 46.0), mk(29, 2.0, 1.20, 0.35, 86.0)], f_ref, d_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, 1.5, 0.95, 0.36, 46.0), mk(29, 2.0, 1.20, 0.338, 86.0)], f_ref, d_ref)["verdict"], "FALSIFIED")

        # Clause 3b fail: M_CAL RMSE regression at 1e-5 -> FALSIFIED
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, 1.5, 0.95, 0.36, 46.6001), mk(29, 2.0, 1.20, 0.35, 86.0)], f_ref, d_ref)["verdict"], "FALSIFIED")

        # One passes, other non-comparable -> NOT_TESTABLE
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, 1.5, 0.95, 0.36, 46.0), mk(29, None, None, None, None, ok=False)], f_ref, d_ref)["verdict"],
            "NOT_TESTABLE")
        # One fails, other non-comparable -> FALSIFIED
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, 1.5, 0.95, 0.36, 47.0), mk(29, None, None, None, None, ok=False)], f_ref, d_ref)["verdict"],
            "FALSIFIED")
        # Undefined E_grid_iso while other clauses pass -> NOT_TESTABLE; while another clause fails -> FALSIFIED
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, None, 0.95, 0.36, 46.0), mk(29, 2.0, 1.20, 0.35, 86.0)], f_ref, d_ref)["verdict"],
            "NOT_TESTABLE")
        self.assertEqual(R.evaluate_h_hybrid(
            [mk(28, None, 0.95, 0.34, 46.0), mk(29, 2.0, 1.20, 0.35, 86.0)], f_ref, d_ref)["verdict"],
            "FALSIFIED")


class TestParityAndAbi(unittest.TestCase):
    def test_spec_and_config_parity_with_att108a_c_e_g_i_k(self):
        sp = R.spec_parity_with_predecessors(ROOT)
        self.assertTrue(sp["pass"], sp)
        self.assertEqual(sp["engine_differing_keys_vs_att108e"], ["routing_mode"])
        self.assertEqual(sp["engine_differing_keys_vs_att108c"], ["routing_mode"])
        self.assertEqual(sp["engine_differing_keys_vs_att108a"], ["init_R_override", "routing_mode"])
        self.assertEqual(sp["engine_differing_keys_vs_att108g"], ["A_crit", "routing_mode"])
        self.assertEqual(sp["engine_differing_keys_vs_att108i"], ["D_hill", "routing_mode"])
        self.assertEqual(sp["engine_differing_keys_vs_att108k"], ["D_hill", "routing_mode"])
        for k in R.KR_GRID:
            self.assertTrue(sp["cfg_vs_att108e"][repr(k)]["only_routing_mode_2_to_3"])
            self.assertTrue(sp["cfg_vs_att108c"][repr(k)]["only_routing_mode_0_to_3"])

    def test_code_parity_with_att108a_c_e_g_i_k(self):
        cp = R.code_parity(ROOT)
        self.assertTrue(cp["pass"], cp)
        self.assertEqual(cp["n_shared_acegik"], 39)
        self.assertEqual(cp["n_shared_cegik_extra"], 7)
        self.assertEqual(cp["n_shared_egik_striping"], 5)
        self.assertEqual(cp["n_shared_gik_fluting_steep"], 3)
        self.assertEqual(cp["n_shared_ik_density_guard"], 5)
        self.assertEqual(cp["n_shared_k_closure_diff"], 2)
        self.assertEqual(cp["n_total_ast_verified"], 61)
        self.assertFalse(cp["imports_predecessor_runner"])

    def test_code_parity_detects_tamper(self):
        src = (HERE / R.RUNNER_NAME).read_text(encoding="utf-8")
        bad1 = src.replace("rmse = float(np.sqrt(np.mean(diff * diff)))",
                           "rmse = float(np.sqrt(np.mean(diff * diff))) * 1.0", 1)
        bad2 = src.replace("band_4_8 = (fr >= 0.125) & (fr < 0.25)",
                           "band_4_8 = (fr >= 0.125) & (fr <= 0.25)", 1)
        bad3 = src.replace("thr_rm = float(vals[-no])",
                           "thr_rm = float(vals[-no]) * 1.0", 1)
        bad4 = src.replace("dM_obs = M_final - M_init",
                           "dM_obs = (M_final - M_init) * 1.0", 1)
        self.assertNotEqual(src, bad1)
        self.assertNotEqual(src, bad2)
        self.assertNotEqual(src, bad3)
        self.assertNotEqual(src, bad4)
        with tempfile.TemporaryDirectory() as td:
            p1, p2, p3, p4 = [Path(td) / ("x%d.py" % i) for i in range(1, 5)]
            p1.write_text(bad1, encoding="utf-8")
            p2.write_text(bad2, encoding="utf-8")
            p3.write_text(bad3, encoding="utf-8")
            p4.write_text(bad4, encoding="utf-8")
            cp1 = R.code_parity(ROOT, own_path=str(p1))
            cp2 = R.code_parity(ROOT, own_path=str(p2))
            cp3 = R.code_parity(ROOT, own_path=str(p3))
            cp4 = R.code_parity(ROOT, own_path=str(p4))
        self.assertIn("compute_metrics", cp1["differing_vs_att108a"])
        self.assertIn("compute_metrics", cp1["differing_vs_att108k_shared"])
        self.assertFalse(cp1["pass"])
        self.assertIn("compute_fluting_4_8", cp2["differing_vs_att108k_fluting_steep"])
        self.assertFalse(cp2["pass"])
        self.assertIn("compute_channel_density_diag", cp3["differing_vs_att108k_density_guard"])
        self.assertFalse(cp3["pass"])
        self.assertIn("compute_solid_pore_closure", cp4["differing_vs_att108k_closure_diff"])
        self.assertFalse(cp4["pass"])

    def test_abi_cpp_hybrid_imfd_and_cfg(self):
        a = R.abi_check(ROOT)
        self.assertTrue(a["pass"], a)
        c_hyb = R.verify_cpp_hybrid_imfd_equations(ROOT)
        self.assertTrue(c_hyb["pass"], c_hyb)
        c_dh = R.verify_cpp_dhill_equations(ROOT)
        self.assertTrue(c_dh["pass"], c_dh)
        self.assertEqual(ctypes.sizeof(R.SimConfig), 728)
        self.assertEqual(ctypes.sizeof(R.SimDiagnostics), 104)
        for k in R.KR_GRID:
            v = R.trial_cfg_values(k)
            self.assertEqual(R.validate_cfg_against_cpp(v), [])
            self.assertEqual((v["routing_mode"], v["mfd_p"], v["mfd_p_chan"], v["A_trans"],
                              v["A_crit"], v["D_hill"]),
                             (3, 2.0, 12.0, 50000.0, 0.0, 0.005))
            self.assertEqual((v["bc_mode"], v["outlet_mask"], v["n_steps"], v["duration_yr"],
                              v["uniform_U"], v["space_gs_iters"], v["S_crit"], v["alpha_crit"], v["diff_2d_iso"]),
                             (0, 15, 300, 150000.0, 1.5e-4, 6, 1.25, 0.92, 1))
        for field, bad_val in (("routing_mode", 2), ("routing_mode", 0), ("mfd_p_chan", 8.0),
                               ("A_trans", 25000.0), ("D_hill", 0.0125), ("A_crit", 50000.0)):
            bv = R.trial_cfg_values(1e-5)
            bv[field] = bad_val
            self.assertTrue(len(R.validate_cfg_against_cpp(bv)) > 0, field)

    def test_cpp_hybrid_imfd_and_solid_pore_exact_line_keys(self):
        c_hyb = R.verify_cpp_hybrid_imfd_equations(ROOT)
        self.assertTrue(c_hyb["pass"], c_hyb)
        for req_key in (
            "L366_Hybrid_IMFD_comment", "L367_SimConfig_mfd_p_chan", "L368_SimConfig_A_trans",
            "L1373_is_hybrid_mode3", "L1374_p_chan_default_12", "L1375_A_trans_default_5e4",
            "L1426_A_pre_from_Q", "L1427_rat_A_trans_over_A_pre", "L1428_p_local_rational_blend",
            "L1439_w_sum_sym8", "L1440_inv_w_norm",
            "L1475_pass1_weights", "L1476_if_is_hybrid", "L1477_pass1_accumulate_Q",
            "L1478_pass2_hybrid_weights", "L1480_final_accumulate_Q",
            "L2177_compute_solid_mass", "L2180_solid_pore_sum",
            "L2234_routing_mode_2_or_3", "L2235_imfd_dispatch",
            "L2276_dM_tot_obs", "L2277_dM_tot_exp", "L2282_cumulative_rel_mass_residual",
        ):
            self.assertTrue(c_hyb.get(req_key), req_key)

    def test_no_smoke_mode(self):
        with self.assertRaises(SystemExit):
            R.main(["smoke-abi"])


class TestFrozenPackage(unittest.TestCase):
    def test_spec_strict_json_and_parity(self):
        spec = R.strict_json_load(HERE / R.SPEC_NAME)
        self.assertEqual(spec["frozen_design"], json.loads(json.dumps(R.FROZEN)))
        self.assertEqual(spec["pinned_inputs"], json.loads(json.dumps(R.PINS)))
        self.assertEqual(spec["att108ab_pins"], json.loads(json.dumps(R.AB_PINS)))
        self.assertEqual(spec["att108cd_pins"], json.loads(json.dumps(R.CD_PINS)))
        self.assertEqual(spec["att108ef_pins"], json.loads(json.dumps(R.EF_PINS)))
        self.assertEqual(spec["att108gh_pins"], json.loads(json.dumps(R.GH_PINS)))
        self.assertEqual(spec["att108ij_pins"], json.loads(json.dumps(R.IJ_PINS)))
        self.assertEqual(spec["att108kl_pins"], json.loads(json.dumps(R.KL_PINS)))
        self.assertEqual([t["index"] for t in spec["frozen_design"]["trials"]], [26, 27, 28, 29])
        self.assertEqual(spec["frozen_design"]["execution_attempt_label"], "ATT-108-N")
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["routing_mode"], 3)
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["mfd_p"], 2.0)
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["A_crit"], 0.0)
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["D_hill"], 0.005)
        self.assertAlmostEqual(spec["runtime_expectation"]["att108f_total_wall_s"], 92.051972167, places=6)
        self.assertAlmostEqual(spec["runtime_expectation"]["att108j_total_wall_s"], 84.203166375, places=6)
        self.assertAlmostEqual(spec["runtime_expectation"]["att108l_total_wall_s"], 89.833863417, places=6)
        self.assertIn("92.05", spec["runtime_expectation"]["note"])
        self.assertIn("84.20", spec["runtime_expectation"]["note"])
        self.assertIn("89.83", spec["runtime_expectation"]["note"])

    def test_file_modes_no_pycache_no_results_no_npz(self):
        for f in R.PACKAGE_FILES + [R.MANIFEST_NAME]:
            p = HERE / f
            self.assertTrue(p.is_file(), f)
            self.assertEqual(p.stat().st_mode & 0o777, 0o644, f)
            self.assertFalse(p.is_symlink())
        self.assertFalse((HERE / "__pycache__").exists())
        self.assertFalse((HERE / "results").exists())
        self.assertEqual(list(HERE.glob("*.npz")), [])

    def test_design_size_and_required_disclosures(self):
        p = HERE / R.DESIGN_NAME
        self.assertLess(p.stat().st_size, 28 * 1024)
        txt = p.read_text(encoding="utf-8")
        self.assertIn(R.FROZEN["banner"], txt)
        self.assertIn("untouched complete watershed", txt)
        self.assertIn("L366–L368", txt)
        self.assertIn("L2178–L2184", txt)
        self.assertIn("L2276–L2282", txt)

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
        for tag in ("att108a", "att108c", "att108e", "att108g", "att108i", "att108k"):
            self.assertTrue(g["refuses_%s_verdict_line" % tag])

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
    """Execute bookkeeping with a FAKE in-process solver in a temp package dir (no dylib)."""

    def _run(self, fail_k=None):
        calls = []
        obs = ctx()["arrs"]["obs"]

        def fake_solver(cfgv, R0, H0, timeout_s):
            calls.append((cfgv["K_r"], cfgv["routing_mode"], cfgv["mfd_p"], cfgv["mfd_p_chan"],
                          cfgv["A_trans"], cfgv["A_crit"], cfgv["D_hill"], R0))
            if cfgv["K_r"] == fail_k:
                return {"rc": -3, "diag": {"ok": 0}, "eta": None, "call_wall_s": 0.1, "error": None, "timeout": False}
            # Blend R0 toward obs inside the interior so Dd sits cleanly in [0.75, E_k), E_grid_iso ~ 0.92,
            # M_CAL rank_matched_f1_50m > E_k and M_CAL RMSE < E3!
            alpha = 0.55 if cfgv["K_r"] >= 1.0e-5 else 0.25
            z = R0.copy()
            z[1:-1, 1:-1] = (1.0 - alpha) * R0[1:-1, 1:-1] + alpha * obs[1:-1, 1:-1]
            dM = float(R.DX * R.DX * np.sum(z - R0))
            diag = {
                "ok": 1, "max_slope_final": 1.02, "total_diff_substeps": 4200,
                "max_H_final": 9.5, "mean_H_final": 0.0,
                "total_tectonic_solid_m3": 1.2195e9, "total_sed_in_solid_m3": 0.0,
                "total_rock_eroded_m3": 1.0e9, "total_fines_lost_m3": 2.0e8,
                "total_fluvial_out_m3": 1.2195e9 - 2.0e8 - dM, "total_hill_out_m3": 0.0,
                "max_step_rel_mass_residual": 1.0e-12, "cumulative_rel_mass_residual": 1.0e-13,
            }
            return {"rc": 0, "diag": diag, "eta": z.ravel(), "call_wall_s": 0.1, "error": None, "timeout": False}

        td = Path(tempfile.mkdtemp(prefix="cp108m_test_"))
        s = R.execute_trials(td, ROOT, solver=fake_solver)
        return td, s, calls

    def test_pipeline_all_4_comparable_29_row_trend(self):
        td, s, calls = self._run(fail_k=None)
        try:
            self.assertEqual(len(calls), 4)
            icbc = ctx()["arrs"]["IC_BC"]
            for kr, rm, mp, mpc, atr, ac, dh, r0 in calls:
                self.assertEqual((rm, mp, mpc, atr, ac, dh), (3, 2.0, 12.0, 50000.0, 0.0, 0.005))
                self.assertTrue(np.array_equal(r0, icbc))
            self.assertEqual(s["solver_calls_used"], 4)
            res = td / "results"
            with open(res / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], R.BENCH_COLS)
            self.assertEqual(len(R.BENCH_COLS), 25)
            self.assertEqual(len(rows), 30)  # header + 29 rows
            self.assertEqual([r[0] for r in rows[1:]], [str(i) for i in range(1, 30)])
            # Verify header + rows 1-25 match frozen ATT-108-L CSV verbatim byte-for-byte!
            with open(ROOT / R.KL_PINS["att108l_trend_csv"]["path"], newline="") as f:
                frozen_l = list(csv.reader(f))
            self.assertEqual(rows[:26], frozen_l)
            for r in rows[26:]:
                self.assertEqual(r[1:6], ["ATT-108-N", "MEASURED_EDGE_BAND", "HYBRID_IMFD_P12", "0.0", "0.005"])
            with open(res / "cp108m_failures.csv", newline="") as f:
                self.assertEqual(list(csv.reader(f)), [R.FAIL_COLS])
            summ = R.strict_json_load(res / "cp108m_run_summary.json")
            self.assertEqual(summ["attempt"], "ATT-108-N")
            self.assertEqual(summ["routing"], "HYBRID_IMFD_P12")
            self.assertEqual(summ["mfd_p_hill"], 2.0)
            self.assertEqual(summ["mfd_p_chan"], 12.0)
            self.assertEqual(summ["A_trans_m2"], 50000.0)
            self.assertEqual(summ["A_crit_m2"], 0.0)
            self.assertEqual(summ["D_hill_m2_yr"], 0.005)
            self.assertEqual(summ["att108b_selected_trial_index_as_recorded"], 4)
            self.assertEqual(summ["att108d_selected_trial_index_as_recorded"], 8)
            self.assertEqual(summ["att108f_selected_trial_index_as_recorded"], 12)
            self.assertEqual(summ["att108h_selected_trial_index_as_recorded"], 17)
            self.assertEqual(summ["att108j_selected_trial_index_as_recorded"], 20)
            self.assertEqual(summ["att108l_selected_trial_index_as_recorded"], 24)
            self.assertIn(summ["selected_trial_index"], (26, 27, 28, 29))
            self.assertEqual(summ["hypothesis_H_HYBRID"]["verdict"], "SUPPORTED")
            t28 = [t for t in summ["trials"] if t["index"] == 28][0]
            self.assertTrue(t28["extra"]["edge_ring_equals_init"])
            self.assertIsNotNone(t28["striping"]["grid_orient_energy_ratio"])
            self.assertIsNotNone(t28["fluting_4_8"]["flute_ratio_4_8"])
            self.assertEqual(t28["diffusion_substeps_audit"]["pcg_iter_cap"], 288000)
            self.assertTrue(t28["diffusion_substeps_audit"]["within_cap"])
            self.assertTrue(t28["solid_pore_closure"]["complete_diag_budget"])
            self.assertLess(t28["solid_pore_closure"]["rel_closure_err"], 1e-12)
            for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
                self.assertIn(mk, t28["channel_density"])
                for cf in ("f1_25m", "buf_cov_50m", "lift_50m", "rank_matched_f1_50m",
                           "rank_matched_f1_25m", "rank_matched_exact_n_f1_50m"):
                    self.assertIn(cf, t28["channel_density"][mk])
            for dk in ("delta_vs_att108f_same_K", "delta_vs_att108d_same_K",
                       "delta_vs_att108l_same_K", "delta_vs_att108j_same_K",
                       "delta_vs_att108h_same_K", "delta_vs_att108b_same_K", "delta_vs_B0"):
                self.assertIn(dk, t28)
                self.assertIn("channel_density", t28[dk])
                self.assertIn("fluting_4_8", t28[dk])
                self.assertIn("steep_relief", t28[dk])
            for p in res.iterdir():
                if p.suffix == ".png":
                    self.assertLessEqual(p.stat().st_size, R.FROZEN["caps"]["png_bytes_each"])
            self.assertTrue((res / "cp108_elder_creek_benchmark_trend.png").is_file())
            self.assertEqual(len(list(res.glob("cp108m_trial*_terminal.png"))), 4)
            self.assertEqual(len(list(res.glob("cp108m_trial*_terminal_eta.npz"))), 4)
            self.assertLessEqual(s["results_bytes"], R.FROZEN["caps"]["results_storage_bytes"])
            self.assertEqual(R.privacy_scan([p for p in res.iterdir()]), [])
            with self.assertRaises(R.GuardError):
                R.execute_trials(td, ROOT, solver=lambda *a: None)
        finally:
            shutil.rmtree(td)

    def test_pipeline_with_one_failure(self):
        td, s, calls = self._run(fail_k=3e-6)
        try:
            res = td / "results"
            with open(res / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows = list(csv.reader(f))
            exp_idx = [str(i) for i in range(1, 26)] + ["26", "28", "29"]
            self.assertEqual([r[0] for r in rows[1:]], exp_idx)
            with open(res / "cp108m_failures.csv", newline="") as f:
                fails = list(csv.reader(f))
            self.assertEqual(fails[0], R.FAIL_COLS)
            self.assertEqual(len(fails), 2)
            self.assertEqual(fails[1][1], "ATT-108-N")
            self.assertIn("nonzero rc", fails[1][4])
            self.assertEqual(len(list(res.glob("cp108m_trial*_terminal.png"))), 3)
        finally:
            shutil.rmtree(td)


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
