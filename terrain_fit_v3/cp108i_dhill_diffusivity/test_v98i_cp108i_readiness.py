#!/usr/bin/env python3
"""Offline readiness tests for CP108 / ATT-108-I (execution label ATT-108-J): Elder Creek D_hill = 0.025 diffusivity scaling.

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B test_v98i_cp108i_readiness.py
No dylib is ever loaded: ctypes.CDLL, ctypes.PyDLL, ctypes.cdll.LoadLibrary and
ctypes.LibraryLoader.LoadLibrary are hard-blocked in this process for the whole run, and
child-process tests use fake targets only. All writes go to temp dirs.
This file imports only the CP108I runner (never ATT-108-A, C, E or G runners).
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
import run_v98i_cp108i_dhill_diffusivity as R  # noqa: E402  (the CP108I runner only)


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
    def test_all_86_upstream_pins_match(self):
        b = R.verify_pins(ROOT)
        ab = R.verify_ab_pins(ROOT)
        cd = R.verify_cd_pins(ROOT)
        ef = R.verify_ef_pins(ROOT)
        gh = R.verify_gh_pins(ROOT)
        self.assertEqual(len(b), 7)
        self.assertEqual(len(ab), 21)
        self.assertEqual(len(cd), 20)
        self.assertEqual(len(ef), 19)
        self.assertEqual(len(gh), 19)
        self.assertEqual(len(b) + len(ab) + len(cd) + len(ef) + len(gh), 86)
        self.assertEqual(R.GH_PINS["att108h_trend_csv"]["sha256"],
                         "f5ead2a5cd6891b4ef310c34832ba38985ac3a93b2052974a52367f6d93fa963")
        self.assertEqual(R.GH_PINS["att108g_readiness_review"]["sha256"],
                         "bd2be86b1a49e6d59fe7fa0b2e27da0825a074955cd1f9a5e807e4ec71a66e19")
        self.assertEqual(R.GH_PINS["att108h_outcome_audit"]["sha256"],
                         "e1fe77ca7f11045b8d48855945a685b40cf23e112f820464b912e68c460933e4")

    def test_pin_mismatch_fails_closed(self):
        saved = R.GH_PINS["att108h_trend_csv"]["sha256"]
        try:
            R.GH_PINS["att108h_trend_csv"]["sha256"] = "0" * 64
            with self.assertRaises(R.GuardError):
                R.read_att108h_trend(ROOT)
        finally:
            R.GH_PINS["att108h_trend_csv"]["sha256"] = saved

    def test_denylist(self):
        all_pins = (list(R.PINS.values()) + list(R.AB_PINS.values())
                    + list(R.CD_PINS.values()) + list(R.EF_PINS.values())
                    + list(R.GH_PINS.values()))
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
    def test_b0_and_all_16_predecessors_exact_parity(self):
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
        self.assertEqual(len(c["hist_density_by_idx"]), 17)
        for t in R.TRIALS:
            for ref in (c["b_ref"], c["d_ref"], c["f_ref"], c["h_ref"]):
                rv = ref[t["K_r"]]
                self.assertEqual(R.metrics_match_trend_row(rv["metrics"], c["seed"][rv["index"] - 1]), [])

    def test_holdout_subbasins_and_density_match_att108h_audit_section_4_4(self):
        c = ctx()
        e3 = c["f_ref"][1e-5]["channel_density"]
        e4 = c["f_ref"][3e-5]["channel_density"]
        f3 = c["h_ref"][1e-5]["channel_density"]
        f4 = c["h_ref"][3e-5]["channel_density"]
        # Certified ATT-108-H outcome audit §4.4 exact values (M_HOLD, East, West):
        for got, exp in (
            (e3["M_HOLD"]["rank_matched_f1_50m"], 0.3859),
            (e3["M_HOLD"]["rank_matched_f1_25m"], 0.2719),
            (e3["M_HOLD"]["f1_25m"], 0.2792),
            (e3["M_HOLD"]["precision_50m"], 0.4199),
            (e3["M_HOLD"]["lift_50m"], 3.5174),
            (e4["M_HOLD"]["rank_matched_f1_50m"], 0.3698),
            (f3["M_HOLD"]["rank_matched_f1_50m"], 0.3536),
            (f4["M_HOLD"]["rank_matched_f1_50m"], 0.4039),
            (f4["M_HOLD"]["rank_matched_f1_25m"], 0.3012),
            (f4["M_HOLD"]["f1_25m"], 0.3423),
            (f4["M_HOLD"]["precision_50m"], 0.4028),
            (f4["M_HOLD"]["lift_50m"], 3.2197),
            (e3["M_HOLD_EAST"]["rank_matched_f1_50m"], 0.2254),
            (f4["M_HOLD_EAST"]["rank_matched_f1_50m"], 0.3906),
            (f4["M_HOLD_EAST"]["rank_matched_f1_25m"], 0.2852),
            (e3["M_HOLD_WEST"]["rank_matched_f1_50m"], 0.6449),
            (f4["M_HOLD_WEST"]["rank_matched_f1_50m"], 0.4302),
        ):
            self.assertAlmostEqual(got, exp, places=4)
        # Companion exact-N_obs row-major cross-check agrees closely (exact when tie-free)
        self.assertAlmostEqual(e3["M_HOLD"]["rank_matched_exact_n_f1_50m"], 0.3859, places=4)
        self.assertAlmostEqual(e3["M_HOLD_WEST"]["rank_matched_exact_n_f1_50m"], 0.6449, places=4)
        self.assertAlmostEqual(f4["M_HOLD_WEST"]["rank_matched_exact_n_f1_50m"], 0.4302, places=4)
        self.assertAlmostEqual(f4["M_HOLD"]["rank_matched_exact_n_f1_50m"], 0.4056, places=4)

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


class TestStripingFlutingDensityAndHDhill(unittest.TestCase):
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
        # Tiny 4x4 synthetic grid: 2 obs channels at (0,0) and (0,1); all sim cells tied at A=1e5 except (0,0)=2e5.
        # Exact-N_obs row-major (A_sim, -row, -col) descending MUST select (0,0) and (0,1) -> exact F1 = 1.0!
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
        # Certified ATT-108-H F4 canyon-wall exceedance (82 / 110)
        self.assertEqual(c["h_ref"][3e-5]["steep_relief"]["basin_count_slope_4nb_gt_Scrit"], 82)
        self.assertEqual(c["h_ref"][3e-5]["steep_relief"]["basin_count_slope_cgrad_gt_Scrit"], 110)

    def test_h_dhill_verdict_logic_including_anti_collapse_floor(self):
        f_ref = {
            1e-5: {"fluting_4_8": {"P_off_4_8": 100.0}, "metrics": {"M_BASIN": {"dd_ratio": 1.10}}},
            3e-5: {"fluting_4_8": {"P_off_4_8": 500.0}, "metrics": {"M_BASIN": {"dd_ratio": 1.45}}},
        }
        d_ref = {
            1e-5: {"striping": {"grid_orient_energy_ratio": 3.2}},
            3e-5: {"striping": {"grid_orient_energy_ratio": 4.0}},
        }
        mk = lambda idx, p, dd, e, ok=True: {
            "index": idx, "comparable": ok,
            "fluting_4_8": {"P_off_4_8": p},
            "metrics": {"M_BASIN": {"dd_ratio": dd}},
            "striping": {"grid_orient_energy_ratio": e},
        }
        # Exact boundary pass on C1 (<= 0.70), C2 (>= 0.75 and < E_k), C3 (<= 0.75) -> SUPPORTED
        self.assertEqual(R.evaluate_h_dhill([mk(20, 70.0, 0.75, 2.4), mk(21, 350.0, 1.4499, 3.0)],
                                            f_ref, d_ref)["verdict"], "SUPPORTED")
        # Channel-collapse floor guard: Dd < 0.75 fails C2 -> FALSIFIED
        self.assertEqual(R.evaluate_h_dhill([mk(20, 50.0, 0.7499, 1.5), mk(21, 200.0, 1.10, 1.5)],
                                            f_ref, d_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_dhill([mk(20, 50.0, 0.95, 1.5), mk(21, 200.0, 0.74, 1.5)],
                                            f_ref, d_ref)["verdict"], "FALSIFIED")
        # Exact equality on C2 upper bound (Dd_ratio == E_k) fails strict < -> FALSIFIED
        self.assertEqual(R.evaluate_h_dhill([mk(20, 50.0, 1.10, 1.5), mk(21, 200.0, 1.20, 1.5)],
                                            f_ref, d_ref)["verdict"], "FALSIFIED")
        # C1 fail at 1e-5 or 3e-5 -> FALSIFIED
        self.assertEqual(R.evaluate_h_dhill([mk(20, 70.01, 0.95, 1.5), mk(21, 200.0, 1.2, 1.5)],
                                            f_ref, d_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_dhill([mk(20, 50.0, 0.95, 1.5), mk(21, 350.01, 1.2, 1.5)],
                                            f_ref, d_ref)["verdict"], "FALSIFIED")
        # C3 striping relapse fail -> FALSIFIED
        self.assertEqual(R.evaluate_h_dhill([mk(20, 50.0, 0.95, 2.4001), mk(21, 200.0, 1.2, 1.5)],
                                            f_ref, d_ref)["verdict"], "FALSIFIED")
        # One passes, other non-comparable -> NOT_TESTABLE
        self.assertEqual(R.evaluate_h_dhill([mk(20, 50.0, 0.95, 1.5), mk(21, None, None, None, ok=False)],
                                            f_ref, d_ref)["verdict"], "NOT_TESTABLE")
        # One fails, other non-comparable -> FALSIFIED
        self.assertEqual(R.evaluate_h_dhill([mk(20, 90.0, 0.95, 1.5), mk(21, None, None, None, ok=False)],
                                            f_ref, d_ref)["verdict"], "FALSIFIED")
        # Degenerate z == IC (E_grid_iso is None, P_off_4_8 == 0.0) -> NOT_TESTABLE (never SUPPORTED)
        self.assertEqual(R.evaluate_h_dhill([mk(20, 0.0, 0.85, None, ok=True), mk(21, 200.0, 1.2, 1.5, ok=True)],
                                            f_ref, d_ref)["verdict"], "NOT_TESTABLE")


class TestParityAndAbi(unittest.TestCase):
    def test_spec_and_config_parity_with_att108a_c_e_g(self):
        sp = R.spec_parity_with_predecessors(ROOT)
        self.assertTrue(sp["pass"], sp)
        self.assertEqual(sp["engine_differing_keys_vs_att108e"], ["D_hill"])
        self.assertEqual(sp["engine_differing_keys_vs_att108g"], ["A_crit", "D_hill"])
        self.assertEqual(sp["engine_differing_keys_vs_att108c"], ["D_hill", "routing_mode"])
        self.assertEqual(sp["engine_differing_keys_vs_att108a"], ["D_hill", "init_R_override", "routing_mode"])

    def test_code_parity_with_att108a_c_e_g(self):
        cp = R.code_parity(ROOT)
        self.assertTrue(cp["pass"], cp)
        self.assertEqual(cp["n_shared_aceg"], 39)
        self.assertEqual(cp["n_shared_ceg_extra"], 7)
        self.assertEqual(cp["n_shared_eg_striping"], 5)
        self.assertEqual(cp["n_shared_g_fluting_steep"], 3)
        self.assertEqual(cp["n_total_ast_verified"], 54)
        self.assertFalse(cp["imports_predecessor_runner"])

    def test_code_parity_detects_tamper(self):
        src = (HERE / R.RUNNER_NAME).read_text(encoding="utf-8")
        bad1 = src.replace("rmse = float(np.sqrt(np.mean(diff * diff)))",
                           "rmse = float(np.sqrt(np.mean(diff * diff))) * 1.0", 1)
        bad2 = src.replace("band_4_8 = (fr >= 0.125) & (fr < 0.25)",
                           "band_4_8 = (fr >= 0.125) & (fr <= 0.25)", 1)
        self.assertNotEqual(src, bad1)
        self.assertNotEqual(src, bad2)
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "x1.py"
            p1.write_text(bad1, encoding="utf-8")
            cp1 = R.code_parity(ROOT, own_path=str(p1))
            p2 = Path(td) / "x2.py"
            p2.write_text(bad2, encoding="utf-8")
            cp2 = R.code_parity(ROOT, own_path=str(p2))
        self.assertIn("compute_metrics", cp1["differing_vs_att108a"])
        self.assertIn("compute_metrics", cp1["differing_vs_att108g_shared"])
        self.assertFalse(cp1["pass"])
        self.assertIn("compute_fluting_4_8", cp2["differing_vs_att108g_fluting_steep"])
        self.assertFalse(cp2["pass"])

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
                             (2, 2.0, 0.0, 0.025))
            self.assertEqual((v["bc_mode"], v["outlet_mask"], v["n_steps"], v["duration_yr"],
                              v["uniform_U"], v["space_gs_iters"], v["S_crit"], v["alpha_crit"], v["diff_2d_iso"]),
                             (0, 15, 300, 150000.0, 1.5e-4, 6, 1.25, 0.92, 1))
        for field, bad_val in (("D_hill", 0.005), ("D_hill", 0.05), ("A_crit", 50000.0), ("routing_mode", 3)):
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
        self.assertEqual(spec["pinned_inputs"], json.loads(json.dumps(R.PINS)))
        self.assertEqual(spec["att108ab_pins"], json.loads(json.dumps(R.AB_PINS)))
        self.assertEqual(spec["att108cd_pins"], json.loads(json.dumps(R.CD_PINS)))
        self.assertEqual(spec["att108ef_pins"], json.loads(json.dumps(R.EF_PINS)))
        self.assertEqual(spec["att108gh_pins"], json.loads(json.dumps(R.GH_PINS)))
        self.assertEqual([t["index"] for t in spec["frozen_design"]["trials"]], [18, 19, 20, 21])
        self.assertEqual(spec["frozen_design"]["execution_attempt_label"], "ATT-108-J")
        self.assertEqual(spec["frozen_design"]["engine_fixed"]["D_hill"], 0.025)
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
            (td / R.REVIEW_NAME).write_text("# r\nVERDICT: HOLD_V98I_CP108I_NOT_READY\n")
            with self.assertRaises(R.GuardError):
                R.preflight_execute(td, ROOT, R.sha256_file(td / R.REVIEW_NAME), man_sha)
            (td / R.REVIEW_NAME).write_text("# r\nVERDICT: CLEAR_V98G_CP108G_READY_FOR_LIMITED_RUN\n")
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
            return {"rc": 0, "diag": {"ok": 1, "max_slope_final": 1.05, "total_diff_substeps": 4200, "max_H_final": 8.0},
                    "eta": z.ravel(), "call_wall_s": 0.1, "error": None, "timeout": False}

        td = Path(tempfile.mkdtemp(prefix="cp108i_test_"))
        s = R.execute_trials(td, ROOT, solver=fake_solver)
        return td, s, calls

    def test_pipeline_all_4_comparable_21_row_trend(self):
        td, s, calls = self._run(fail_k=None)
        try:
            self.assertEqual(len(calls), 4)
            icbc = ctx()["arrs"]["IC_BC"]
            for kr, rm, mp, ac, dh, r0 in calls:
                self.assertEqual((rm, mp, ac, dh), (2, 2.0, 0.0, 0.025))
                self.assertTrue(np.array_equal(r0, icbc))
            self.assertEqual(s["solver_calls_used"], 4)
            res = td / "results"
            with open(res / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], R.BENCH_COLS)
            self.assertEqual(len(rows), 22)  # header + 21 rows
            self.assertEqual([r[0] for r in rows[1:]], [str(i) for i in range(1, 22)])
            # Verify rows 1-17 match frozen ATT-108-H CSV verbatim with D_hill_m2_yr inserted at col 5
            with open(ROOT / R.GH_PINS["att108h_trend_csv"]["path"], newline="") as f:
                frozen_h = list(csv.reader(f))
            self.assertEqual(rows[1][1:6], ["ATT-108-B", "IC_EDGES", "NONE", "", ""])
            self.assertEqual(rows[1][:5] + rows[1][6:], frozen_h[1])
            for i in range(2, 6):
                self.assertEqual(rows[i][1:6], ["ATT-108-B", "IC_EDGES", "D8", "0.0", "0.005"])
                self.assertEqual(rows[i][:5] + rows[i][6:], frozen_h[i])
            for i in range(6, 10):
                self.assertEqual(rows[i][1:6], ["ATT-108-D", "MEASURED_EDGE_BAND", "D8", "0.0", "0.005"])
                self.assertEqual(rows[i][:5] + rows[i][6:], frozen_h[i])
            for i in range(10, 14):
                self.assertEqual(rows[i][1:6], ["ATT-108-F", "MEASURED_EDGE_BAND", "IMFD_P2", "0.0", "0.005"])
                self.assertEqual(rows[i][:5] + rows[i][6:], frozen_h[i])
            for i in range(14, 18):
                self.assertEqual(rows[i][1:6], ["ATT-108-H", "MEASURED_EDGE_BAND", "IMFD_P2", "50000.0", "0.005"])
                self.assertEqual(rows[i][:5] + rows[i][6:], frozen_h[i])
            for r in rows[18:]:
                self.assertEqual(r[1:6], ["ATT-108-J", "MEASURED_EDGE_BAND", "IMFD_P2", "0.0", "0.025"])
            with open(res / "cp108i_failures.csv", newline="") as f:
                self.assertEqual(list(csv.reader(f)), [R.FAIL_COLS])
            summ = R.strict_json_load(res / "cp108i_run_summary.json")
            self.assertEqual(summ["attempt"], "ATT-108-J")
            self.assertEqual(summ["routing"], "IMFD_P2")
            self.assertEqual(summ["A_crit_m2"], 0.0)
            self.assertEqual(summ["D_hill_m2_yr"], 0.025)
            self.assertEqual(summ["att108b_selected_trial_index_as_recorded"], 4)
            self.assertEqual(summ["att108d_selected_trial_index_as_recorded"], 8)
            self.assertEqual(summ["att108f_selected_trial_index_as_recorded"], 12)
            self.assertEqual(summ["att108h_selected_trial_index_as_recorded"], 17)
            self.assertIn(summ["selected_trial_index"], (18, 19, 20, 21))
            self.assertEqual(summ["hypothesis_H_DHILL"]["verdict"], "SUPPORTED")
            t20 = [t for t in summ["trials"] if t["index"] == 20][0]
            self.assertTrue(t20["extra"]["edge_ring_equals_init"])
            self.assertIsNotNone(t20["striping"]["grid_orient_energy_ratio"])
            self.assertIsNotNone(t20["fluting_4_8"]["flute_ratio_4_8"])
            self.assertIn("M_HOLD_WEST", t20["holdout_subbasins"])
            self.assertIn("M_HOLD_EAST", t20["holdout_subbasins"])
            for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
                self.assertIn(mk, t20["channel_density"])
                for cf in ("f1_25m", "buf_cov_50m", "lift_50m", "rank_matched_f1_50m", "rank_matched_f1_25m"):
                    self.assertIn(cf, t20["channel_density"][mk])
            for dk in ("delta_vs_att108f_same_K", "delta_vs_att108h_same_K",
                       "delta_vs_att108d_same_K", "delta_vs_att108b_same_K", "delta_vs_B0"):
                self.assertIn(dk, t20)
                self.assertIn("channel_density", t20[dk])
                self.assertIn("fluting_4_8", t20[dk])
                self.assertIn("steep_relief", t20[dk])
            for p in res.iterdir():
                if p.suffix == ".png":
                    self.assertLessEqual(p.stat().st_size, R.FROZEN["caps"]["png_bytes_each"])
            self.assertTrue((res / "cp108_elder_creek_benchmark_trend.png").is_file())
            self.assertEqual(len(list(res.glob("cp108i_trial*_terminal.png"))), 4)
            self.assertEqual(len(list(res.glob("cp108i_trial*_terminal_eta.npz"))), 4)
            self.assertLessEqual(s["results_bytes"], R.FROZEN["caps"]["results_storage_bytes"])
            self.assertEqual(R.privacy_scan([p for p in res.iterdir()]), [])
            # Refuses re-run when results/ already exists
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
            exp_idx = [str(i) for i in range(1, 18)] + ["18", "20", "21"]
            self.assertEqual([r[0] for r in rows[1:]], exp_idx)
            with open(res / "cp108i_failures.csv", newline="") as f:
                fails = list(csv.reader(f))
            self.assertEqual(fails[0], R.FAIL_COLS)
            self.assertEqual(len(fails), 2)
            self.assertEqual(fails[1][1], "ATT-108-J")
            self.assertIn("nonzero rc", fails[1][4])
            self.assertEqual(len(list(res.glob("cp108i_trial*_terminal.png"))), 3)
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
