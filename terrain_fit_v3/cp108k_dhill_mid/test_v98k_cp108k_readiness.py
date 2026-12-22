#!/usr/bin/env python3
"""Offline readiness tests for CP108 / ATT-108-K (execution label ATT-108-L): Elder Creek midpoint D_hill = 0.0125.

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B test_v98k_cp108k_readiness.py
No dylib is ever loaded: ctypes.CDLL, ctypes.PyDLL, ctypes.cdll.LoadLibrary and
ctypes.LibraryLoader.LoadLibrary are hard-blocked in this process for the whole run, and
child-process tests use fake targets only. All writes go to temp dirs.
This file imports only the CP108K runner (never ATT-108-A, C, E, G or I runners).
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
import run_v98k_cp108k_dhill_mid as R  # noqa: E402  (the CP108K runner only)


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
    def test_all_105_upstream_pins_match(self):
        b = R.verify_pins(ROOT)
        ab = R.verify_ab_pins(ROOT)
        cd = R.verify_cd_pins(ROOT)
        ef = R.verify_ef_pins(ROOT)
        gh = R.verify_gh_pins(ROOT)
        ij = R.verify_ij_pins(ROOT)
        self.assertEqual(len(b), 7)
        self.assertEqual(len(ab), 21)
        self.assertEqual(len(cd), 20)
        self.assertEqual(len(ef), 19)
        self.assertEqual(len(gh), 19)
        self.assertEqual(len(ij), 19)
        self.assertEqual(len(b) + len(ab) + len(cd) + len(ef) + len(gh) + len(ij), 105)
        self.assertEqual(R.IJ_PINS["att108j_trend_csv"]["sha256"],
                         "fb3c920b21860b15783ec6b869f94f3bc55fbed752d450031a63a9947e7c1881")
        self.assertEqual(R.IJ_PINS["att108j_run_summary"]["sha256"],
                         "296ce3a1e9278d9d9c1df98b914eced5318a5bc484b6935245f7c1ed9dd08a05")
        self.assertEqual(R.IJ_PINS["att108j_outcome_audit"]["sha256"],
                         "30fe6e57d9e980c37a7375bc7bdbaa2c23014b071a1964d22808680f4d78f320")

    def test_pin_mismatch_fails_closed(self):
        saved = R.IJ_PINS["att108j_trend_csv"]["sha256"]
        try:
            R.IJ_PINS["att108j_trend_csv"]["sha256"] = "0" * 64
            with self.assertRaises(R.GuardError):
                R.read_att108j_trend(ROOT)
        finally:
            R.IJ_PINS["att108j_trend_csv"]["sha256"] = saved

    def test_denylist(self):
        all_pins = (list(R.PINS.values()) + list(R.AB_PINS.values())
                    + list(R.CD_PINS.values()) + list(R.EF_PINS.values())
                    + list(R.GH_PINS.values()) + list(R.IJ_PINS.values()))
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
    def test_b0_and_all_20_predecessors_exact_parity(self):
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
        self.assertEqual(len(c["hist_density_by_idx"]), 21)
        for t in R.TRIALS:
            for ref in (c["b_ref"], c["d_ref"], c["f_ref"], c["h_ref"], c["j_ref"]):
                rv = ref[t["K_r"]]
                self.assertEqual(R.metrics_match_trend_row(rv["metrics"], c["seed"][rv["index"] - 1]), [])

    def test_note_n1_exact_rank_matched_bounds_across_21_trials(self):
        rb = ctx()["rm_diff_bounds_21_trials"]
        self.assertEqual(rb["n_historical_trials"], 21)
        self.assertTrue(rb["within_frozen_bounds"])
        self.assertLessEqual(rb["max_abs_diff_M_HOLD"], 0.0051)
        self.assertAlmostEqual(rb["max_abs_diff_M_HOLD"], 0.005022, places=6)
        self.assertIn("F1", rb["max_abs_diff_M_HOLD_trial"])
        self.assertLessEqual(rb["max_abs_diff_all_5_masks"], 0.0090)
        self.assertAlmostEqual(rb["max_abs_diff_all_5_masks"], 0.008944, places=6)
        self.assertIn("G2", rb["max_abs_diff_all_5_masks_trial_mask"])
        self.assertIn("M_HOLD_WEST", rb["max_abs_diff_all_5_masks_trial_mask"])

    def test_holdout_subbasins_and_density_match_att108h_and_j_audits(self):
        c = ctx()
        e3 = c["f_ref"][1e-5]["channel_density"]
        e4 = c["f_ref"][3e-5]["channel_density"]
        f3 = c["h_ref"][1e-5]["channel_density"]
        f4 = c["h_ref"][3e-5]["channel_density"]
        g3 = c["j_ref"][1e-5]["channel_density"]
        g4 = c["j_ref"][3e-5]["channel_density"]
        for got, exp in (
            (e3["M_HOLD"]["rank_matched_f1_50m"], 0.3859),
            (e3["M_HOLD"]["precision_50m"], 0.4199),
            (e3["M_HOLD"]["lift_50m"], 3.5174),
            (e4["M_HOLD"]["rank_matched_f1_50m"], 0.3698),
            (f3["M_HOLD"]["rank_matched_f1_50m"], 0.3536),
            (f4["M_HOLD"]["rank_matched_f1_50m"], 0.4039),
            (f4["M_HOLD"]["precision_50m"], 0.4028),
            (f4["M_HOLD"]["lift_50m"], 3.2197),
            (e3["M_HOLD_EAST"]["rank_matched_f1_50m"], 0.2254),
            (f4["M_HOLD_EAST"]["rank_matched_f1_50m"], 0.3906),
            (e3["M_HOLD_WEST"]["rank_matched_f1_50m"], 0.6449),
            (f4["M_HOLD_WEST"]["rank_matched_f1_50m"], 0.4302),
            (g3["M_HOLD"]["precision_50m"], 0.4626),
            (g3["M_HOLD"]["lift_50m"], 4.1301),
            (g3["M_HOLD"]["rank_matched_f1_50m"], 0.3638),
            (g3["M_HOLD_WEST"]["precision_50m"], 0.8400),
            (g4["M_HOLD"]["rank_matched_f1_50m"], 0.3615),
        ):
            self.assertAlmostEqual(got, exp, places=4)
        self.assertAlmostEqual(c["j_ref"][1e-5]["metrics"]["M_BASIN"]["dd_ratio"], 0.602870, places=6)
        self.assertAlmostEqual(c["j_ref"][1e-5]["fluting_4_8"]["flute_ratio_4_8"], 0.172336, places=6)
        self.assertAlmostEqual(c["j_ref"][3e-5]["fluting_4_8"]["flute_ratio_4_8"], 1.785054, places=6)

    def test_solid_pore_closure_and_diffusion_substeps_on_att108j(self):
        r0 = ctx()["arrs"]["IC_BC"]
        sj = R.strict_json_load(ROOT / R.IJ_PINS["att108j_run_summary"]["path"])
        for t in sj["trials"]:
            z = R.att108j_eta(ROOT, t["index"])
            cl = R.compute_solid_pore_closure(z, r0, t["diag"])
            da = R.diffusion_substeps_audit(t["diag"])
            self.assertTrue(cl["complete_diag_budget"])
            self.assertLess(cl["rel_closure_err"], 1e-12)
            self.assertLess(cl["abs_closure_err_m3"], 1e-3)
            self.assertTrue(da["within_cap"])
            self.assertEqual(da["pcg_iter_cap"], 288000)
            self.assertLess(da["frac_of_cap"], 0.10)
        # Missing diag fields handled safely (returns None without crashing)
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


class TestStripingFlutingDensityAndHDhillMid(unittest.TestCase):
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
        self.assertEqual(c["j_ref"][3e-5]["steep_relief"]["basin_count_slope_4nb_gt_Scrit"], 0)

    def test_h_dhill_mid_verdict_logic_and_masked_companion(self):
        f_ref = {
            1e-5: {"fluting_4_8": {"P_off_4_8": 100.0, "P_off_4_8_masked_basin": 90.0},
                   "metrics": {"M_BASIN": {"dd_ratio": 1.10}}},
            3e-5: {"fluting_4_8": {"P_off_4_8": 500.0, "P_off_4_8_masked_basin": 450.0},
                   "metrics": {"M_BASIN": {"dd_ratio": 1.45}}},
        }
        d_ref = {
            1e-5: {"striping": {"grid_orient_energy_ratio": 3.2}},
            3e-5: {"striping": {"grid_orient_energy_ratio": 4.0}},
        }
        mk = lambda idx, p, dd, e, ok=True, pm=45.0: {
            "index": idx, "comparable": ok,
            "fluting_4_8": {"P_off_4_8": p, "P_off_4_8_masked_basin": pm, "flute_ratio_4_8_masked_basin": 0.5},
            "metrics": {"M_BASIN": {"dd_ratio": dd}},
            "striping": {"grid_orient_energy_ratio": e},
        }
        res_ok = R.evaluate_h_dhill_mid([mk(24, 70.0, 0.75, 2.4), mk(25, 350.0, 1.4499, 3.0)], f_ref, d_ref)
        self.assertEqual(res_ok["verdict"], "SUPPORTED")
        self.assertAlmostEqual(res_ok["per_K"]["1e-05"]["ratio_P_off_4_8_masked_basin_vs_E"], 0.5, places=9)
        # Channel-collapse floor guard: Dd < 0.75 fails C2 -> FALSIFIED
        self.assertEqual(R.evaluate_h_dhill_mid([mk(24, 50.0, 0.7499, 1.5), mk(25, 200.0, 1.10, 1.5)],
                                                f_ref, d_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_dhill_mid([mk(24, 50.0, 0.95, 1.5), mk(25, 200.0, 0.74, 1.5)],
                                                f_ref, d_ref)["verdict"], "FALSIFIED")
        # Exact equality on C2 upper bound fails strict < -> FALSIFIED
        self.assertEqual(R.evaluate_h_dhill_mid([mk(24, 50.0, 1.10, 1.5), mk(25, 200.0, 1.20, 1.5)],
                                                f_ref, d_ref)["verdict"], "FALSIFIED")
        # C1 fail at 1e-5 or 3e-5 -> FALSIFIED (even if e_new were None on a hypothetical surface)
        self.assertEqual(R.evaluate_h_dhill_mid([mk(24, 70.01, 0.95, 1.5), mk(25, 200.0, 1.2, 1.5)],
                                                f_ref, d_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_dhill_mid([mk(24, 70.01, 0.95, None), mk(25, 200.0, 1.2, 1.5)],
                                                f_ref, d_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_dhill_mid([mk(24, 50.0, 0.95, 1.5), mk(25, 350.01, 1.2, 1.5)],
                                                f_ref, d_ref)["verdict"], "FALSIFIED")
        # C3 striping relapse fail -> FALSIFIED
        self.assertEqual(R.evaluate_h_dhill_mid([mk(24, 50.0, 0.95, 2.4001), mk(25, 200.0, 1.2, 1.5)],
                                                f_ref, d_ref)["verdict"], "FALSIFIED")
        # One passes, other non-comparable -> NOT_TESTABLE
        self.assertEqual(R.evaluate_h_dhill_mid([mk(24, 50.0, 0.95, 1.5), mk(25, None, None, None, ok=False)],
                                                f_ref, d_ref)["verdict"], "NOT_TESTABLE")
        # One fails, other non-comparable -> FALSIFIED
        self.assertEqual(R.evaluate_h_dhill_mid([mk(24, 90.0, 0.95, 1.5), mk(25, None, None, None, ok=False)],
                                                f_ref, d_ref)["verdict"], "FALSIFIED")
        # Degenerate z == IC (E_grid_iso is None, P_off_4_8 == 0.0) -> NOT_TESTABLE
        self.assertEqual(R.evaluate_h_dhill_mid([mk(24, 0.0, 0.85, None, ok=True), mk(25, 200.0, 1.2, 1.5, ok=True)],
                                                f_ref, d_ref)["verdict"], "NOT_TESTABLE")


class TestParityAndAbi(unittest.TestCase):
    def test_spec_and_config_parity_with_att108a_c_e_g_i(self):
        sp = R.spec_parity_with_predecessors(ROOT)
        self.assertTrue(sp["pass"], sp)
        self.assertEqual(sp["engine_differing_keys_vs_att108e"], ["D_hill"])
        self.assertEqual(sp["engine_differing_keys_vs_att108i"], ["D_hill"])
        self.assertEqual(sp["engine_differing_keys_vs_att108g"], ["A_crit", "D_hill"])
        self.assertEqual(sp["engine_differing_keys_vs_att108c"], ["D_hill", "routing_mode"])
        self.assertEqual(sp["engine_differing_keys_vs_att108a"], ["D_hill", "init_R_override", "routing_mode"])

    def test_code_parity_with_att108a_c_e_g_i(self):
        cp = R.code_parity(ROOT)
        self.assertTrue(cp["pass"], cp)
        self.assertEqual(cp["n_shared_acegi"], 39)
        self.assertEqual(cp["n_shared_cegi_extra"], 7)
        self.assertEqual(cp["n_shared_egi_striping"], 5)
        self.assertEqual(cp["n_shared_gi_fluting_steep"], 3)
        self.assertEqual(cp["n_shared_i_density_guard"], 5)
        self.assertEqual(cp["n_total_ast_verified"], 59)
        self.assertFalse(cp["imports_predecessor_runner"])

    def test_code_parity_detects_tamper(self):
        src = (HERE / R.RUNNER_NAME).read_text(encoding="utf-8")
        bad1 = src.replace("rmse = float(np.sqrt(np.mean(diff * diff)))",
                           "rmse = float(np.sqrt(np.mean(diff * diff))) * 1.0", 1)
        bad2 = src.replace("band_4_8 = (fr >= 0.125) & (fr < 0.25)",
                           "band_4_8 = (fr >= 0.125) & (fr <= 0.25)", 1)
        bad3 = src.replace("thr_rm = float(vals[-no])",
                           "thr_rm = float(vals[-no]) * 1.0", 1)
        self.assertNotEqual(src, bad1)
        self.assertNotEqual(src, bad2)
        self.assertNotEqual(src, bad3)
        with tempfile.TemporaryDirectory() as td:
            p1, p2, p3 = Path(td) / "x1.py", Path(td) / "x2.py", Path(td) / "x3.py"
            p1.write_text(bad1, encoding="utf-8")
            p2.write_text(bad2, encoding="utf-8")
            p3.write_text(bad3, encoding="utf-8")
            cp1 = R.code_parity(ROOT, own_path=str(p1))
            cp2 = R.code_parity(ROOT, own_path=str(p2))
            cp3 = R.code_parity(ROOT, own_path=str(p3))
        self.assertIn("compute_metrics", cp1["differing_vs_att108a"])
        self.assertIn("compute_metrics", cp1["differing_vs_att108i_shared"])
        self.assertFalse(cp1["pass"])
        self.assertIn("compute_fluting_4_8", cp2["differing_vs_att108i_fluting_steep"])
        self.assertFalse(cp2["pass"])
        self.assertIn("compute_channel_density_diag", cp3["differing_vs_att108i_density_guard"])
        self.assertFalse(cp3["pass"])

    def test_abi_cpp_dhill_and_cfg(self):
        a = R.abi_check(ROOT)
        self.assertTrue(a["pass"], a)
        c_eq = R.verify_cpp_dhill_equations(ROOT)
        self.assertTrue(c_eq["pass"], c_eq)
        self.assertEqual(ctypes.sizeof(R.SimConfig), 728)
        self.assertEqual(ctypes.sizeof(R.SimDiagnostics), 104)
        for k in R.KR_GRID:
            v = R.trial_cfg_values(k)
            self.assertEqual(R.validate_cfg_against_cpp(v), [])
            self.assertEqual((v["routing_mode"], v["mfd_p"], v["A_crit"], v["D_hill"]),
                             (2, 2.0, 0.0, 0.0125))
            self.assertEqual((v["bc_mode"], v["outlet_mask"], v["n_steps"], v["duration_yr"],
                              v["uniform_U"], v["space_gs_iters"], v["S_crit"], v["alpha_crit"], v["diff_2d_iso"]),
                             (0, 15, 300, 150000.0, 1.5e-4, 6, 1.25, 0.92, 1))
        for field, bad_val in (("D_hill", 0.005), ("D_hill", 0.025), ("A_crit", 50000.0), ("routing_mode", 3)):
            bv = R.trial_cfg_values(1e-5)
            bv[field] = bad_val
            self.assertTrue(len(R.validate_cfg_against_cpp(bv)) > 0, field)

    def test_analytic_2d_diagonal_nyquist_formula(self):
        # L_D = sqrt(2) * dx at K_r = 1e-5, r = 1.0 => D_hill = 2 * dx^2 * K_r * sqrt(r) = 0.0125 exactly
        expected_D = 2.0 * (R.DX ** 2) * 1.0e-5 * math.sqrt(1.0)
        self.assertAlmostEqual(R.DHILL_TARGET_M2_YR, expected_D, places=15)
        L_D_1e5 = math.sqrt(R.DHILL_TARGET_M2_YR / 1.0e-5)
        self.assertAlmostEqual(L_D_1e5, math.sqrt(2.0) * R.DX, places=12)
        self.assertAlmostEqual(R.FROZEN["diffusivity_midpoint_change"]["stiffness_numbers_dt500_dx25"]["c_linear"], 0.01, places=15)
        self.assertAlmostEqual(R.FROZEN["diffusivity_midpoint_change"]["stiffness_numbers_dt500_dx25"]["c_max_nonlinear"], 0.7826063368, places=6)
        self.assertAlmostEqual(R.FROZEN["diffusivity_midpoint_change"]["stiffness_numbers_dt500_dx25"]["c_max_nonlinear_sediment_phi_0p3"], 1.1180090526, places=6)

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
        self.assertEqual([t["index"] for t in spec["frozen_design"]["trials"]], [22, 23, 24, 25])
        self.assertEqual(spec["frozen_design"]["execution_attempt_label"], "ATT-108-L")
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["D_hill"], 0.0125)
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["A_crit"], 0.0)
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["routing_mode"], 2)
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["mfd_p"], 2.0)

    def test_file_modes_no_pycache_no_results_no_npz(self):
        for f in R.PACKAGE_FILES + [R.MANIFEST_NAME]:
            p = HERE / f
            self.assertTrue(p.is_file(), f)
            self.assertEqual(p.stat().st_mode & 0o777, 0o644, f)
            self.assertFalse(p.is_symlink())
        self.assertFalse((HERE / "__pycache__").exists())
        self.assertFalse((HERE / "results").exists())
        self.assertEqual(list(HERE.glob("*.npz")), [])

    def test_design_size(self):
        self.assertLess((HERE / R.DESIGN_NAME).stat().st_size, 28 * 1024)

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
            (td / R.REVIEW_NAME).write_text("# r\nVERDICT: CLEAR_V98I_CP108I_READY_FOR_LIMITED_RUN\n")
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
        self.assertTrue(all(rep["gates"].values()), rep["gates"])


class TestExecutePipelineFake(unittest.TestCase):
    """Execute bookkeeping with a FAKE in-process solver in a temp package dir (no dylib)."""

    def _run(self, fail_k=None):
        calls = []
        yy, xx = np.meshgrid(np.arange(R.NY, dtype=np.float64), np.arange(R.NX, dtype=np.float64), indexing="ij")
        th = math.radians(22.5)
        wave3_off = np.cos(2.0 * math.pi * (math.cos(th) * xx + math.sin(th) * yy) / 3.0)

        def fake_solver(cfgv, R0, H0, timeout_s):
            calls.append((cfgv["K_r"], cfgv["routing_mode"], cfgv["mfd_p"], cfgv["A_crit"], cfgv["D_hill"], R0))
            if cfgv["K_r"] == fail_k:
                return {"rc": -3, "diag": {"ok": 0}, "eta": None, "call_wall_s": 0.1, "error": None, "timeout": False}
            z = R0.copy()
            # Interior-only small 3-cell off-grid perturbation: low 4-8 fluting, low E_grid_iso, Dd ~ 0.79 in [0.75, E_k)
            z[1:-1, 1:-1] = z[1:-1, 1:-1] - 1.2e6 * cfgv["K_r"] + 0.05 * wave3_off[1:-1, 1:-1]
            dM = float(R.DX * R.DX * np.sum(z - R0))
            diag = {
                "ok": 1, "max_slope_final": 1.05, "total_diff_substeps": 5400,
                "max_H_final": 8.0, "mean_H_final": 0.0,
                "total_tectonic_solid_m3": 1.2195e9, "total_sed_in_solid_m3": 0.0,
                "total_rock_eroded_m3": 1.0e9, "total_fines_lost_m3": 2.0e8,
                "total_fluvial_out_m3": 1.2195e9 - 2.0e8 - dM, "total_hill_out_m3": 0.0,
                "max_step_rel_mass_residual": 1.0e-12, "cumulative_rel_mass_residual": 1.0e-13,
            }
            return {"rc": 0, "diag": diag, "eta": z.ravel(), "call_wall_s": 0.1, "error": None, "timeout": False}

        td = Path(tempfile.mkdtemp(prefix="cp108k_test_"))
        s = R.execute_trials(td, ROOT, solver=fake_solver)
        return td, s, calls

    def test_pipeline_all_4_comparable_25_row_trend(self):
        td, s, calls = self._run(fail_k=None)
        try:
            self.assertEqual(len(calls), 4)
            icbc = ctx()["arrs"]["IC_BC"]
            for kr, rm, mp, ac, dh, r0 in calls:
                self.assertEqual((rm, mp, ac, dh), (2, 2.0, 0.0, 0.0125))
                self.assertTrue(np.array_equal(r0, icbc))
            self.assertEqual(s["solver_calls_used"], 4)
            res = td / "results"
            with open(res / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], R.BENCH_COLS)
            self.assertEqual(len(R.BENCH_COLS), 25)
            self.assertEqual(len(rows), 26)  # header + 25 rows
            self.assertEqual([r[0] for r in rows[1:]], [str(i) for i in range(1, 26)])
            # Verify rows 1-21 match frozen ATT-108-J CSV verbatim (zero column change!)
            with open(ROOT / R.IJ_PINS["att108j_trend_csv"]["path"], newline="") as f:
                frozen_j = list(csv.reader(f))
            self.assertEqual(rows[:22], frozen_j)
            for r in rows[22:]:
                self.assertEqual(r[1:6], ["ATT-108-L", "MEASURED_EDGE_BAND", "IMFD_P2", "0.0", "0.0125"])
            with open(res / "cp108k_failures.csv", newline="") as f:
                self.assertEqual(list(csv.reader(f)), [R.FAIL_COLS])
            summ = R.strict_json_load(res / "cp108k_run_summary.json")
            self.assertEqual(summ["attempt"], "ATT-108-L")
            self.assertEqual(summ["routing"], "IMFD_P2")
            self.assertEqual(summ["A_crit_m2"], 0.0)
            self.assertEqual(summ["D_hill_m2_yr"], 0.0125)
            self.assertEqual(summ["att108b_selected_trial_index_as_recorded"], 4)
            self.assertEqual(summ["att108d_selected_trial_index_as_recorded"], 8)
            self.assertEqual(summ["att108f_selected_trial_index_as_recorded"], 12)
            self.assertEqual(summ["att108h_selected_trial_index_as_recorded"], 17)
            self.assertEqual(summ["att108j_selected_trial_index_as_recorded"], 20)
            self.assertIn(summ["selected_trial_index"], (22, 23, 24, 25))
            self.assertEqual(summ["hypothesis_H_DHILL_MID"]["verdict"], "SUPPORTED")
            t24 = [t for t in summ["trials"] if t["index"] == 24][0]
            self.assertTrue(t24["extra"]["edge_ring_equals_init"])
            self.assertIsNotNone(t24["striping"]["grid_orient_energy_ratio"])
            self.assertIsNotNone(t24["fluting_4_8"]["flute_ratio_4_8"])
            self.assertEqual(t24["diffusion_substeps_audit"]["pcg_iter_cap"], 288000)
            self.assertTrue(t24["diffusion_substeps_audit"]["within_cap"])
            self.assertTrue(t24["solid_pore_closure"]["complete_diag_budget"])
            self.assertLess(t24["solid_pore_closure"]["rel_closure_err"], 1e-12)
            for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
                self.assertIn(mk, t24["channel_density"])
                for cf in ("f1_25m", "buf_cov_50m", "lift_50m", "rank_matched_f1_50m", "rank_matched_f1_25m"):
                    self.assertIn(cf, t24["channel_density"][mk])
            for dk in ("delta_vs_att108f_same_K", "delta_vs_att108j_same_K",
                       "delta_vs_att108h_same_K", "delta_vs_att108d_same_K",
                       "delta_vs_att108b_same_K", "delta_vs_B0"):
                self.assertIn(dk, t24)
                self.assertIn("channel_density", t24[dk])
                self.assertIn("fluting_4_8", t24[dk])
                self.assertIn("steep_relief", t24[dk])
            for p in res.iterdir():
                if p.suffix == ".png":
                    self.assertLessEqual(p.stat().st_size, R.FROZEN["caps"]["png_bytes_each"])
            self.assertTrue((res / "cp108_elder_creek_benchmark_trend.png").is_file())
            self.assertEqual(len(list(res.glob("cp108k_trial*_terminal.png"))), 4)
            self.assertEqual(len(list(res.glob("cp108k_trial*_terminal_eta.npz"))), 4)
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
            exp_idx = [str(i) for i in range(1, 22)] + ["22", "24", "25"]
            self.assertEqual([r[0] for r in rows[1:]], exp_idx)
            with open(res / "cp108k_failures.csv", newline="") as f:
                fails = list(csv.reader(f))
            self.assertEqual(fails[0], R.FAIL_COLS)
            self.assertEqual(len(fails), 2)
            self.assertEqual(fails[1][1], "ATT-108-L")
            self.assertIn("nonzero rc", fails[1][4])
            self.assertEqual(len(list(res.glob("cp108k_trial*_terminal.png"))), 3)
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
