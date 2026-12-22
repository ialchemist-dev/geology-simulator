#!/usr/bin/env python3
"""Offline readiness tests for CP108 / ATT-108-C (execution label ATT-108-D): Elder Creek outlet /
base-level boundary correction.

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B test_v98c_cp108c_readiness.py
No dylib is ever loaded: ctypes.CDLL / cdll.LoadLibrary are hard-blocked in this process for the
whole run, and child-process tests use fake targets only. All writes go to temp dirs.
This file imports only the CP108C runner (never the ATT-108-A runner).
"""

import csv
import ctypes
import json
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
import run_v98c_cp108c_outlet_boundary as R  # noqa: E402  (the CP108C runner only)


def _blocked(*a, **k):
    raise AssertionError("dylib load attempted during offline tests")


ctypes.CDLL = _blocked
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
    def test_pins_match(self):
        self.assertEqual(set(R.verify_pins(ROOT)), set(R.PINS))

    def test_att108ab_files_unchanged(self):
        out = R.verify_ab_pins(ROOT)
        self.assertEqual(set(out), set(R.AB_PINS))
        self.assertEqual(len(R.AB_PINS), 21)
        self.assertEqual(R.AB_PINS["att108b_trend_csv"]["sha256"],
                         "77fe6e512bc5833bbb51f47bbf9be728d3cff610795f84d800b312505d1feadc")

    def test_pin_mismatch_fails_closed(self):
        saved = R.AB_PINS["att108b_trend_csv"]["sha256"]
        try:
            R.AB_PINS["att108b_trend_csv"]["sha256"] = "0" * 64
            with self.assertRaises(R.GuardError):
                R.read_att108b_trend(ROOT)
        finally:
            R.AB_PINS["att108b_trend_csv"]["sha256"] = saved

    def test_denylist(self):
        for p in list(R.PINS.values()) + list(R.AB_PINS.values()):
            R.check_denylist(p["path"])
        for bad in ("x/sealed/y", "Notch_data", "CASE_F", "round5", "dem_40m.npz"):
            with self.assertRaises(R.GuardError):
                R.check_denylist(bad)


class TestTargetsAndNpz(unittest.TestCase):
    def test_target_identity_with_att108a(self):
        ti = ctx()["target_identity"]
        for k in ("obs", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH", "IC_exact"):
            self.assertTrue(ti[k], k)
        self.assertEqual(ti["IC_max_abs_diff_m"], 0.0)

    def test_npz_keys_and_parity(self):
        fz = R.load_frozen_npz(HERE)
        self.assertEqual(sorted(fz), sorted(R.NPZ_KEYS))
        self.assertEqual(fz["IC_BC"].dtype, np.float64)
        self.assertEqual(fz["M_BAND_CHANGED"].dtype, np.bool_)
        self.assertTrue(all(ctx()["npz_parity"].values()))

    def test_npz_does_not_copy_targets(self):
        fz = R.load_frozen_npz(HERE)
        for k in ("obs", "IC", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH"):
            self.assertNotIn(k, fz)


class TestBand(unittest.TestCase):
    def test_invariants(self):
        b = R.band_invariants(ctx()["arrs"])
        self.assertTrue(b["pass"], b)
        self.assertEqual(b["band_cells"], 9264)
        self.assertEqual(b["band_cells_in_M_BASIN"], 0)
        self.assertGreaterEqual(b["min_band_to_basin_distance_m"], 475.0)
        self.assertTrue(b["icbc_equals_ic_on_M_BASIN"])
        self.assertTrue(b["icbc_equals_obs_on_edge_ring"])
        self.assertAlmostEqual(b["perimeter_obs_minus_ic_m"]["min"], -146.48, places=2)
        self.assertAlmostEqual(b["perimeter_obs_minus_ic_m"]["max"], 102.77, places=2)
        self.assertAlmostEqual(b["perimeter_obs_minus_ic_m"]["mean"], -27.51, places=2)

    def test_weights_small_grid(self):
        obs = np.full((20, 20), 10.0)
        ic = np.zeros((20, 20))
        out, band, d = R.make_ic_bc(obs, ic, width=8)
        self.assertEqual(out[0, 10], 10.0)
        self.assertEqual(out[3, 10], 10.0 * (1 - 3 / 8.0))
        self.assertEqual(out[7, 10], 10.0 * (1 - 7 / 8.0))
        self.assertEqual(out[8, 10], 0.0)
        self.assertEqual(out[10, 10], 0.0)
        self.assertEqual(int(band.sum()), 20 * 20 - 4 * 4)
        self.assertEqual(int(d.max()), 9)

    def test_outlet_and_exit_values(self):
        a = ctx()["arrs"]
        self.assertEqual(a["IC_BC"][220, 45], a["IC"][220, 45])
        self.assertEqual(a["IC_BC"][272, 79], a["obs"][272, 79])


class TestOutlet(unittest.TestCase):
    def test_tm_reference_points(self):
        e, n = R.tm_forward(np.array([-123.0]), np.array([45.0]))
        self.assertAlmostEqual(float(n[0]), 0.9996 * 4984944.378, delta=0.05)
        es, ns = R.tm_forward_snyder(-123.0, 45.0)
        self.assertAlmostEqual(es, 500000.0, places=6)
        self.assertAlmostEqual(ns, 0.9996 * 4984944.378, delta=0.05)

    def test_outlet_verification(self):
        c = ctx()
        o = R.outlet_verification(ROOT, c["arrs"], c["obs_topo"])
        self.assertTrue(o["pass"], o)
        self.assertLess(o["kruger_vs_snyder_m"], 1e-3)
        self.assertEqual(o["located_cell_rc"], [219, 45])
        self.assertEqual(o["located_chebyshev_offset_cells"], 1)
        self.assertAlmostEqual(o["dist_gage_to_frozen_outlet_center_m"], o["intake_receipt_outlet_snap_dist_m"], delta=0.01)
        self.assertTrue(o["offset_within_nwis_accuracy"])
        p = o["d8_exit_path"]
        self.assertEqual(p["exit_cell_rc"], [272, 79])
        self.assertTrue(p["IC_BC_exit_equals_obs"])
        self.assertAlmostEqual(o["navd88"]["gage_alt_m_international_ft"], 430.268, delta=0.001)


class TestB0AndAtt108b(unittest.TestCase):
    def test_b0_equals_att108b_trial1_exactly(self):
        c = ctx()
        self.assertEqual(R.metrics_match_trend_row(c["b0"], c["seed"][0]), [])
        self.assertEqual(c["b0_summary_parity"]["mismatched_fields"], [])
        self.assertEqual(c["b0_summary_parity"]["n_fields_compared"], 33)
        self.assertEqual(c["b0_summary_parity"]["att108b_selected_trial_index"], 4)

    def test_att108b_candidates_reproduced(self):
        c = ctx()
        for t in R.TRIALS:
            ref = c["b_ref"][t["K_r"]]
            self.assertEqual(R.metrics_match_trend_row(ref["metrics"], c["seed"][ref["index"] - 1]), [])
        self.assertAlmostEqual(c["b_ref"][1e-5]["extra"]["mc_resid_M_CAL"], 74.40, places=2)
        self.assertAlmostEqual(c["b0_extra"]["mc_resid_M_CAL"], 85.02, places=2)

    def test_parity_check_detects_perturbation(self):
        c = ctx()
        m = json.loads(json.dumps(c["b0"]))
        m["M_HOLD"]["rmse_m"] += 1e-12
        self.assertEqual(R.metrics_match_trend_row(m, c["seed"][0]), ["rmse_hold"])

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

    def test_f1_tolerance(self):
        o = np.zeros((20, 20), bool)
        o[10, :] = True
        s = np.zeros((20, 20), bool)
        s[12, :] = True
        m = np.ones((20, 20), bool)
        self.assertEqual(R._f1(s, o, m, 2)["f1"], 1.0)
        s[12, :] = False
        s[13, :] = True
        self.assertEqual(R._f1(s, o, m, 2)["f1"], 0.0)


class TestParity(unittest.TestCase):
    def test_spec_and_config_parity(self):
        sp = R.spec_parity_with_att108a(ROOT)
        self.assertTrue(sp["pass"], sp)
        self.assertEqual(sp["engine_differing_keys"], ["init_R_override"])

    def test_code_parity(self):
        cp = R.code_parity(ROOT)
        self.assertTrue(cp["pass"], cp)
        self.assertFalse(cp["imports_att108a_runner"])

    def test_code_parity_detects_tamper(self):
        src = (HERE / R.RUNNER_NAME).read_text(encoding="utf-8")
        bad = src.replace('rmse = float(np.sqrt(np.mean(diff * diff)))', 'rmse = float(np.sqrt(np.mean(diff * diff))) * 1.0', 1)
        self.assertNotEqual(src, bad)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.py"
            p.write_text(bad, encoding="utf-8")
            cp = R.code_parity(ROOT, own_path=str(p))
        self.assertIn("compute_metrics", cp["differing"])
        self.assertFalse(cp["pass"])

    def test_abi_and_cfg(self):
        a = R.abi_check(ROOT)
        self.assertTrue(a["pass"], a)
        self.assertEqual(ctypes.sizeof(R.SimConfig), 728)
        for k in R.KR_GRID:
            v = R.trial_cfg_values(k)
            self.assertEqual(R.validate_cfg_against_cpp(v), [])
            self.assertEqual((v["routing_mode"], v["bc_mode"], v["outlet_mask"]), (0, 0, 15))
            self.assertEqual((v["n_steps"], v["duration_yr"], v["uniform_U"]), (300, 150000.0, 1.5e-4))

    def test_no_smoke_mode(self):
        with self.assertRaises(SystemExit):
            R.main(["smoke-abi"])


class TestFrozenPackage(unittest.TestCase):
    def test_spec_strict_json_and_parity(self):
        spec = R.strict_json_load(HERE / R.SPEC_NAME)
        self.assertEqual(spec["frozen_design"], json.loads(json.dumps(R.FROZEN)))
        self.assertEqual(spec["pinned_inputs"], json.loads(json.dumps(R.PINS)))
        self.assertEqual(spec["att108ab_pins"], json.loads(json.dumps(R.AB_PINS)))
        self.assertEqual([t["index"] for t in spec["frozen_design"]["trials"]], [6, 7, 8, 9])
        self.assertEqual(spec["frozen_design"]["execution_attempt_label"], "ATT-108-D")

    def test_file_modes_and_no_pycache(self):
        for f in R.PACKAGE_FILES + [R.MANIFEST_NAME]:
            p = HERE / f
            if p.exists():
                self.assertEqual(p.stat().st_mode & 0o777, 0o644, f)
                self.assertFalse(p.is_symlink())
        self.assertFalse((HERE / "__pycache__").exists())
        self.assertFalse((HERE / "results").exists())

    def test_design_size(self):
        self.assertLess((HERE / R.DESIGN_NAME).stat().st_size, 20 * 1024)

    def test_privacy(self):
        files = [HERE / f for f in R.PACKAGE_FILES + [R.MANIFEST_NAME] if (HERE / f).exists()]
        self.assertEqual(R.privacy_scan(files), [])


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
            (td / R.REVIEW_NAME).write_text("# r\nVERDICT: HOLD_V98C_CP108C_NOT_READY\n")
            with self.assertRaises(R.GuardError):
                R.preflight_execute(td, ROOT, R.sha256_file(td / R.REVIEW_NAME), man_sha)
            (td / R.REVIEW_NAME).write_text("# r\n" + R.CLEAR_VERDICT_LINE + "\n")
            with open(td / R.TESTS_NAME, "a") as f:
                f.write("\n# tamper\n")
            with self.assertRaises(R.GuardError):
                R.preflight_execute(td, ROOT, rev_sha, man_sha)

    def test_cli_execute_refuses_without_hashes(self):
        self.assertEqual(R.main(["execute"]), 4)


class TestExecutePipelineFake(unittest.TestCase):
    """Execute bookkeeping with a FAKE in-process solver in a temp package dir (no dylib)."""

    def _run(self, fail_k=None):
        calls = []

        def fake_solver(cfgv, R0, H0, timeout_s):
            calls.append((cfgv["K_r"], R0))
            if cfgv["K_r"] == fail_k:
                return {"rc": -3, "diag": {"ok": 0}, "eta": None, "call_wall_s": 0.1, "error": None, "timeout": False}
            z = R0.copy()
            z[1:-1, 1:-1] -= 1e6 * cfgv["K_r"]  # interior only, edges Dirichlet
            return {"rc": 0, "diag": {"ok": 1}, "eta": z.ravel(), "call_wall_s": 0.1, "error": None, "timeout": False}

        td = Path(tempfile.mkdtemp(prefix="cp108c_test_"))
        shutil.copy2(HERE / R.NPZ_NAME, td / R.NPZ_NAME)
        s = R.execute_trials(td, ROOT, solver=fake_solver)
        return td, s, calls

    def test_pipeline_with_one_failure(self):
        td, s, calls = self._run(fail_k=3e-6)
        try:
            self.assertEqual(len(calls), 4)
            icbc = R.load_frozen_npz(HERE)["IC_BC"]
            for _, r0 in calls:
                self.assertTrue(np.array_equal(r0, icbc))
            self.assertEqual(s["solver_calls_used"], 4)
            res = td / "results"
            with open(res / "cp108_elder_creek_benchmark_trend.csv", newline="") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], R.BENCH_COLS)
            self.assertEqual([r[0] for r in rows[1:]], ["1", "2", "3", "4", "5", "6", "8", "9"])
            with open(ROOT / R.AB_PINS["att108b_trend_csv"]["path"], newline="") as f:
                frozen = list(csv.reader(f))
            for i in range(1, 6):
                self.assertEqual(rows[i][1:3], ["ATT-108-B", "IC_EDGES"])
                self.assertEqual([rows[i][0]] + rows[i][3:], frozen[i])
            for r in rows[6:]:
                self.assertEqual(r[1:3], ["ATT-108-D", "MEASURED_EDGE_BAND"])
            with open(res / "cp108c_failures.csv", newline="") as f:
                fails = list(csv.reader(f))
            self.assertEqual(fails[0], R.FAIL_COLS)
            self.assertEqual(len(fails), 2)
            self.assertIn("nonzero rc", fails[1][4])
            summ = R.strict_json_load(res / "cp108c_run_summary.json")
            self.assertEqual(summ["attempt"], "ATT-108-D")
            self.assertEqual(summ["att108b_selected_trial_index_as_recorded"], 4)
            self.assertIn(summ["selected_trial_index"], (6, 8, 9))
            self.assertIn(summ["hypothesis_H_BC"]["verdict"], ("SUPPORTED", "FALSIFIED", "NOT_TESTABLE"))
            t8 = [t for t in summ["trials"] if t["index"] == 8][0]
            self.assertTrue(t8["extra"]["edge_ring_equals_init"])
            self.assertIn("mc_resid_m", t8["delta_vs_att108b_same_K"]["M_CAL"])
            self.assertIn("outlet_resid_m", t8["delta_vs_B0"])
            for p in res.iterdir():
                if p.suffix == ".png":
                    self.assertLessEqual(p.stat().st_size, R.FROZEN["caps"]["png_bytes_each"])
            self.assertTrue((res / "cp108_elder_creek_benchmark_trend.png").is_file())
            self.assertEqual(len(list(res.glob("cp108c_trial*_terminal.png"))), 3)
            self.assertEqual(len(list(res.glob("cp108c_trial*_terminal_eta.npz"))), 3)
            self.assertLessEqual(s["results_bytes"], R.FROZEN["caps"]["results_storage_bytes"])
            self.assertEqual(R.privacy_scan([p for p in res.iterdir()]), [])
            with self.assertRaises(R.GuardError):
                R.execute_trials(td, ROOT, solver=lambda *a: None)
        finally:
            shutil.rmtree(td)

    def test_pipeline_no_failures_header_only(self):
        td, s, calls = self._run(fail_k=None)
        try:
            with open(td / "results" / "cp108c_failures.csv", newline="") as f:
                self.assertEqual(list(csv.reader(f)), [R.FAIL_COLS])
            self.assertEqual(s["hypothesis_H_BC"]["verdict"] in ("SUPPORTED", "FALSIFIED"), True)
            self.assertEqual(sorted(p.name for p in (td / "results").iterdir() if p.suffix == ".csv"),
                             ["cp108_elder_creek_benchmark_trend.csv", "cp108c_failures.csv"])
        finally:
            shutil.rmtree(td)

    def test_h_bc_logic(self):
        b_ref = {1e-5: {"extra": {"mc_resid_M_BASIN": 75.0}}, 3e-5: {"extra": {"mc_resid_M_BASIN": -6.0}}}
        mk = lambda i, v, ok=True: {"index": i, "comparable": ok, "extra": {"mc_resid_M_BASIN": v}}
        self.assertEqual(R.evaluate_h_bc([mk(8, 50.0), mk(9, -10.0)], b_ref)["verdict"], "SUPPORTED")
        self.assertEqual(R.evaluate_h_bc([mk(8, 50.0), mk(9, -6.0)], b_ref)["verdict"], "FALSIFIED")
        self.assertEqual(R.evaluate_h_bc([mk(8, 50.0), mk(9, 0, ok=False)], b_ref)["verdict"], "NOT_TESTABLE")
        self.assertEqual(R.evaluate_h_bc([mk(8, 80.0), mk(9, 0, ok=False)], b_ref)["verdict"], "FALSIFIED")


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
