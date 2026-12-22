#!/usr/bin/env python3
"""Offline readiness tests for CP108 / ATT-108-E (execution label ATT-108-F): Elder Creek MFD routing.

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B test_v98e_cp108e_readiness.py
No dylib is ever loaded: ctypes.CDLL, ctypes.PyDLL, ctypes.cdll.LoadLibrary and
ctypes.LibraryLoader.LoadLibrary are hard-blocked in this process for the whole run, and
child-process tests use fake targets only. All writes go to temp dirs.
This file imports only the CP108E runner (never ATT-108-A or ATT-108-C runners).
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
import run_v98e_cp108e_mfd_routing as R  # noqa: E402  (the CP108E runner only)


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
    def test_base_pins_match(self):
        out = R.verify_pins(ROOT)
        self.assertEqual(set(out), set(R.PINS))
        self.assertEqual(len(R.PINS), 7)

    def test_att108ab_files_unchanged(self):
        out = R.verify_ab_pins(ROOT)
        self.assertEqual(set(out), set(R.AB_PINS))
        self.assertEqual(len(R.AB_PINS), 21)
        self.assertEqual(R.AB_PINS["att108b_trend_csv"]["sha256"],
                         "77fe6e512bc5833bbb51f47bbf9be728d3cff610795f84d800b312505d1feadc")

    def test_att108cd_files_unchanged(self):
        out = R.verify_cd_pins(ROOT)
        self.assertEqual(set(out), set(R.CD_PINS))
        self.assertEqual(len(R.CD_PINS), 20)
        self.assertEqual(R.CD_PINS["att108d_trend_csv"]["sha256"],
                         "9615a2c50c0abc282e04745e77ce04340b20d4c73180e3a15bed9aa056a41596")

    def test_pin_mismatch_fails_closed(self):
        saved = R.CD_PINS["att108d_trend_csv"]["sha256"]
        try:
            R.CD_PINS["att108d_trend_csv"]["sha256"] = "0" * 64
            with self.assertRaises(R.GuardError):
                R.read_att108d_trend(ROOT)
        finally:
            R.CD_PINS["att108d_trend_csv"]["sha256"] = saved

    def test_denylist(self):
        for p in list(R.PINS.values()) + list(R.AB_PINS.values()) + list(R.CD_PINS.values()):
            R.check_denylist(p["path"])
        for bad in ("x/sealed/y", "Notch_data", "CASE_F", "round5", "dem_40m.npz"):
            with self.assertRaises(R.GuardError):
                R.check_denylist(bad)


class TestTargetsAndBand(unittest.TestCase):
    def test_target_and_icbc_identity_without_local_npz(self):
        self.assertEqual(list(HERE.glob("*.npz")), [])
        ti = ctx()["target_identity"]
        for k in ("obs", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH",
                  "IC_exact", "IC_BC_exact", "M_BAND_CHANGED_exact"):
            self.assertTrue(ti[k], k)
        self.assertEqual(ti["IC_max_abs_diff_m"], 0.0)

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
    def test_b0_equals_att108b_and_att108d_trial1_exactly(self):
        c = ctx()
        self.assertEqual(R.metrics_match_trend_row(c["b0"], c["seed"][0]), [])
        self.assertEqual(c["b0_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["b0_summary_parity"]["n_fields_compared"], 33)
        self.assertEqual(c["b0_summary_parity"]["att108b_selected_trial_index"], 4)
        self.assertEqual(c["d_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["d_summary_parity"]["att108d_selected_trial_index"], 8)

    def test_att108b_and_att108d_candidates_reproduced(self):
        c = ctx()
        for t in R.TRIALS:
            rb = c["b_ref"][t["K_r"]]
            self.assertEqual(R.metrics_match_trend_row(rb["metrics"], c["seed"][rb["index"] - 1]), [])
            rd = c["d_ref"][t["K_r"]]
            self.assertEqual(R.metrics_match_trend_row(rd["metrics"], c["seed"][rd["index"] - 1]), [])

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


class TestStripingAndHMfd(unittest.TestCase):
    def test_synthetic_orientation_controls(self):
        c = ctx()
        ctrl = R.striping_sanity_controls(c["arrs"], c["obs_topo"])
        self.assertTrue(ctrl["pass"], ctrl)
        self.assertGreater(ctrl["synthetic_0deg_3cell_E_grid_iso"], 4.0)
        self.assertGreater(ctrl["synthetic_45deg_3cell_E_grid_iso"], 4.0)
        self.assertLess(ctrl["synthetic_22p5deg_3cell_E_grid_iso"], 1e-4)

    def test_reference_striping_matches_certified_audit(self):
        c = ctx()
        obs_s = c["obs_striping"]
        b0_s = c["b0_striping"]
        self.assertEqual(obs_s["n_ch_cells"], 1156)
        self.assertAlmostEqual(obs_s["dir_entropy_bits"], 2.654904, places=5)
        self.assertAlmostEqual(obs_s["straight_run_frac"], 0.508651, places=5)
        self.assertAlmostEqual(obs_s["parallel_lane_frac"], 0.013841, places=5)
        self.assertAlmostEqual(obs_s["grid_orient_energy_ratio"], 0.917386, places=5)
        self.assertEqual(b0_s["n_ch_cells"], 799)
        self.assertAlmostEqual(b0_s["dir_entropy_bits"], 1.475146, places=5)
        self.assertAlmostEqual(b0_s["straight_run_frac"], 0.739675, places=5)
        self.assertAlmostEqual(b0_s["parallel_lane_frac"], 0.429287, places=5)
        self.assertIsNone(b0_s["grid_orient_energy_ratio"])
        self.assertAlmostEqual(c["b_ref"][1e-5]["striping"]["grid_orient_energy_ratio"], 3.144320, places=5)
        self.assertAlmostEqual(c["b_ref"][3e-5]["striping"]["grid_orient_energy_ratio"], 3.698256, places=5)
        self.assertAlmostEqual(c["d_ref"][1e-5]["striping"]["grid_orient_energy_ratio"], 3.138904, places=5)
        self.assertAlmostEqual(c["d_ref"][3e-5]["striping"]["grid_orient_energy_ratio"], 3.617279, places=5)

    def test_straight_run_and_parallel_lane_small_grid(self):
        # Construct a tiny 10x10 tilted plane draining due East (k=0, dr=0, dc=+1):
        # two parallel E-flowing channel lanes at rows 3 and 4 (1 cell apart perpendicular to E).
        ny, nx = 10, 10
        recv = np.full((ny, nx), -1, dtype=np.int64)
        for r in range(1, ny - 1):
            for c in range(1, nx - 1):
                recv[r, c] = r * nx + (c + 1)  # E
        A = np.zeros((ny, nx), dtype=np.float64)
        A[3, 2:8] = 2.0e5  # 6 cells draining E; cell (3,7) receiver is (3,8) interior E
        A[4, 2:8] = 2.0e5  # parallel lane 1 cell away in perp direction
        mb = np.zeros((ny, nx), dtype=bool)
        mb[1:9, 1:9] = True
        z = np.arange(nx, dtype=np.float64)[None, :] * (-1.0) + np.zeros((ny, 1))
        topo = {"recv": recv, "A_m2": A}
        sm = R.striping_metrics(z, np.zeros_like(z), mb, sim_topo=topo)
        self.assertEqual(sm["n_ch_cells"], 12)
        self.assertAlmostEqual(sm["dir_entropy_bits"], 0.0, places=12)
        self.assertAlmostEqual(sm["straight_run_frac"], 1.0, places=12)
        self.assertAlmostEqual(sm["parallel_lane_frac"], 1.0, places=12)
        # Separate lanes by 3 cells (> 2): parallel_lane_frac must drop to 0.
        A2 = np.zeros((ny, nx), dtype=np.float64)
        A2[2, 2:8] = 2.0e5
        A2[5, 2:8] = 2.0e5
        sm2 = R.striping_metrics(z, np.zeros_like(z), mb, sim_topo={"recv": recv, "A_m2": A2})
        self.assertAlmostEqual(sm2["parallel_lane_frac"], 0.0, places=12)
        # Receiver is a perimeter sink (col 8 -> col 9 has recv == -1): straight_run drops for col 8.
        A3 = np.zeros((ny, nx), dtype=np.float64)
        A3[2, 8] = 2.0e5
        sm3 = R.striping_metrics(z, np.zeros_like(z), mb, sim_topo={"recv": recv, "A_m2": A3})
        self.assertAlmostEqual(sm3["straight_run_frac"], 0.0, places=12)

    def test_h_mfd_verdict_logic(self):
        d_ref = {
            1e-5: {"striping": {"grid_orient_energy_ratio": 3.2}},
            3e-5: {"striping": {"grid_orient_energy_ratio": 4.0}},
        }
        mk = lambda idx, e, ok=True: {"index": idx, "comparable": ok, "striping": {"grid_orient_energy_ratio": e}}
        # Exact 0.75 boundary passes (<= 0.75 * D_k)
        self.assertEqual(R.evaluate_h_mfd([mk(12, 2.4), mk(13, 3.0)], d_ref)["verdict"], "SUPPORTED")
        # Well below passes
        self.assertEqual(R.evaluate_h_mfd([mk(12, 1.5), mk(13, 1.8)], d_ref)["verdict"], "SUPPORTED")
        # Either above 0.75 fails -> FALSIFIED
        self.assertEqual(R.evaluate_h_mfd([mk(12, 2.4001), mk(13, 2.0)], d_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_mfd([mk(12, 1.5), mk(13, 3.0001)], d_ref)["verdict"], "FALSIFIED")
        # One passes, other non-comparable -> NOT_TESTABLE
        self.assertEqual(R.evaluate_h_mfd([mk(12, 1.5), mk(13, None, ok=False)], d_ref)["verdict"], "NOT_TESTABLE")
        # One fails, other non-comparable -> FALSIFIED
        self.assertEqual(R.evaluate_h_mfd([mk(12, 2.9), mk(13, None, ok=False)], d_ref)["verdict"], "FALSIFIED")
        # Degenerate None E_grid_iso on comparable trial -> NOT_TESTABLE (never SUPPORTED)
        self.assertEqual(R.evaluate_h_mfd([mk(12, None, ok=True), mk(13, 1.5, ok=True)], d_ref)["verdict"], "NOT_TESTABLE")


class TestParityAndAbi(unittest.TestCase):
    def test_spec_and_config_parity_with_att108a_and_att108c(self):
        sp = R.spec_parity_with_predecessors(ROOT)
        self.assertTrue(sp["pass"], sp)
        self.assertEqual(sp["engine_differing_keys_vs_att108c"], ["routing_mode"])
        self.assertEqual(sp["engine_differing_keys_vs_att108a"], ["init_R_override", "routing_mode"])

    def test_code_parity_with_att108a_and_att108c(self):
        cp = R.code_parity(ROOT)
        self.assertTrue(cp["pass"], cp)
        self.assertEqual(cp["n_shared_ac"], 39)
        self.assertEqual(cp["n_shared_c_extra"], 7)
        self.assertFalse(cp["imports_predecessor_runner"])

    def test_code_parity_detects_tamper(self):
        src = (HERE / R.RUNNER_NAME).read_text(encoding="utf-8")
        bad = src.replace("rmse = float(np.sqrt(np.mean(diff * diff)))",
                          "rmse = float(np.sqrt(np.mean(diff * diff))) * 1.0", 1)
        self.assertNotEqual(src, bad)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.py"
            p.write_text(bad, encoding="utf-8")
            cp = R.code_parity(ROOT, own_path=str(p))
        self.assertIn("compute_metrics", cp["differing_vs_att108a"])
        self.assertIn("compute_metrics", cp["differing_vs_att108c_shared"])
        self.assertFalse(cp["pass"])

    def test_abi_and_cfg(self):
        a = R.abi_check(ROOT)
        self.assertTrue(a["pass"], a)
        self.assertEqual(ctypes.sizeof(R.SimConfig), 728)
        self.assertEqual(ctypes.sizeof(R.SimDiagnostics), 104)
        for k in R.KR_GRID:
            v = R.trial_cfg_values(k)
            self.assertEqual(R.validate_cfg_against_cpp(v), [])
            self.assertEqual((v["routing_mode"], v["mfd_p"], v["bc_mode"], v["outlet_mask"]), (2, 2.0, 0, 15))
            self.assertEqual((v["n_steps"], v["duration_yr"], v["uniform_U"], v["space_gs_iters"]),
                             (300, 150000.0, 1.5e-4, 6))
        bad_v = R.trial_cfg_values(1e-5)
        bad_v["routing_mode"] = 0
        self.assertTrue(len(R.validate_cfg_against_cpp(bad_v)) > 0)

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
        self.assertEqual([t["index"] for t in spec["frozen_design"]["trials"]], [10, 11, 12, 13])
        self.assertEqual(spec["frozen_design"]["execution_attempt_label"], "ATT-108-F")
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
        self.assertLess((HERE / R.DESIGN_NAME).stat().st_size, 20 * 1024)

    def test_privacy(self):
        files = [HERE / f for f in R.PACKAGE_FILES + [R.MANIFEST_NAME] if (HERE / f).exists()]
        self.assertEqual(R.privacy_scan(files), [])
        # Also verify privacy_scan catches synthetic leaks (path, uuid, email)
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
            (td / R.REVIEW_NAME).write_text("# r\nVERDICT: HOLD_V98E_CP108E_NOT_READY\n")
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
        wave_off = np.cos(2.0 * math.pi * (math.cos(th) * xx + math.sin(th) * yy) / 3.0)

        def fake_solver(cfgv, R0, H0, timeout_s):
            calls.append((cfgv["K_r"], cfgv["routing_mode"], cfgv["mfd_p"], R0))
            if cfgv["K_r"] == fail_k:
                return {"rc": -3, "diag": {"ok": 0}, "eta": None, "call_wall_s": 0.1, "error": None, "timeout": False}
            z = R0.copy()
            # Spatially varying off-axis perturbation on interior only (edges strictly Dirichlet)
            z[1:-1, 1:-1] = z[1:-1, 1:-1] - 1e6 * cfgv["K_r"] + 0.5 * wave_off[1:-1, 1:-1]
            return {"rc": 0, "diag": {"ok": 1}, "eta": z.ravel(), "call_wall_s": 0.1, "error": None, "timeout": False}

        td = Path(tempfile.mkdtemp(prefix="cp108e_test_"))
        s = R.execute_trials(td, ROOT, solver=fake_solver)
        return td, s, calls

    def test_pipeline_all_4_comparable_13_row_trend(self):
        td, s, calls = self._run(fail_k=None)
        try:
            self.assertEqual(len(calls), 4)
            icbc = ctx()["arrs"]["IC_BC"]
            for kr, rm, mp, r0 in calls:
                self.assertEqual(rm, 2)
                self.assertEqual(mp, 2.0)
                self.assertTrue(np.array_equal(r0, icbc))
            self.assertEqual(s["solver_calls_used"], 4)
            res = td / "results"
            with open(res / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], R.BENCH_COLS)
            self.assertEqual(len(rows), 14)  # header + 13 rows
            self.assertEqual([r[0] for r in rows[1:]], [str(i) for i in range(1, 14)])
            # Verify rows 1-9 match frozen ATT-108-D CSV verbatim with routing inserted at col 3
            with open(ROOT / R.CD_PINS["att108d_trend_csv"]["path"], newline="") as f:
                frozen_d = list(csv.reader(f))
            self.assertEqual(rows[1][1:4], ["ATT-108-B", "IC_EDGES", "NONE"])
            self.assertEqual(rows[1][:3] + rows[1][4:], frozen_d[1])
            for i in range(2, 6):
                self.assertEqual(rows[i][1:4], ["ATT-108-B", "IC_EDGES", "D8"])
                self.assertEqual(rows[i][:3] + rows[i][4:], frozen_d[i])
            for i in range(6, 10):
                self.assertEqual(rows[i][1:4], ["ATT-108-D", "MEASURED_EDGE_BAND", "D8"])
                self.assertEqual(rows[i][:3] + rows[i][4:], frozen_d[i])
            for r in rows[10:]:
                self.assertEqual(r[1:4], ["ATT-108-F", "MEASURED_EDGE_BAND", "IMFD_P2"])
            with open(res / "cp108e_failures.csv", newline="") as f:
                self.assertEqual(list(csv.reader(f)), [R.FAIL_COLS])
            summ = R.strict_json_load(res / "cp108e_run_summary.json")
            self.assertEqual(summ["attempt"], "ATT-108-F")
            self.assertEqual(summ["routing"], "IMFD_P2")
            self.assertEqual(summ["att108b_selected_trial_index_as_recorded"], 4)
            self.assertEqual(summ["att108d_selected_trial_index_as_recorded"], 8)
            self.assertIn(summ["selected_trial_index"], (10, 11, 12, 13))
            self.assertEqual(summ["hypothesis_H_MFD"]["verdict"], "SUPPORTED")
            t12 = [t for t in summ["trials"] if t["index"] == 12][0]
            self.assertTrue(t12["extra"]["edge_ring_equals_init"])
            self.assertIsNotNone(t12["striping"]["grid_orient_energy_ratio"])
            self.assertIn("striping", t12["delta_vs_att108d_same_K"])
            self.assertIn("striping", t12["delta_vs_att108b_same_K"])
            self.assertIn("outlet_resid_m", t12["delta_vs_B0"])
            for p in res.iterdir():
                if p.suffix == ".png":
                    self.assertLessEqual(p.stat().st_size, R.FROZEN["caps"]["png_bytes_each"])
            self.assertTrue((res / "cp108_elder_creek_benchmark_trend.png").is_file())
            self.assertEqual(len(list(res.glob("cp108e_trial*_terminal.png"))), 4)
            self.assertEqual(len(list(res.glob("cp108e_trial*_terminal_eta.npz"))), 4)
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
            self.assertEqual([r[0] for r in rows[1:]], ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "12", "13"])
            with open(res / "cp108e_failures.csv", newline="") as f:
                fails = list(csv.reader(f))
            self.assertEqual(fails[0], R.FAIL_COLS)
            self.assertEqual(len(fails), 2)
            self.assertEqual(fails[1][1], "ATT-108-F")
            self.assertIn("nonzero rc", fails[1][4])
            self.assertEqual(len(list(res.glob("cp108e_trial*_terminal.png"))), 3)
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
