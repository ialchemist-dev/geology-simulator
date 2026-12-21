#!/usr/bin/env python3
"""Offline readiness tests for CP108 / ATT-108-A (Elder Creek real terrain).

Run: PYTHONDONTWRITEBYTECODE=1 python3 -B test_v98_cp108_readiness.py
No dylib is ever loaded: ctypes.CDLL / cdll.LoadLibrary are hard-blocked in this process for
the whole test run, and child-process tests use fake targets only. All writes go to temp dirs.
"""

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
import run_v98_cp108_elder_creek as R  # noqa: E402  (the CP108 runner only)


def _blocked(*a, **k):
    raise AssertionError("dylib load attempted during offline tests")


ctypes.CDLL = _blocked
ctypes.cdll.LoadLibrary = _blocked
ctypes.LibraryLoader.LoadLibrary = _blocked

ROOT = R.default_repo_root()
_CACHE = {}


def frozen():
    if "f" not in _CACHE:
        arrs, topo, d = R.build_frozen_arrays(ROOT)
        _CACHE["f"] = (arrs, topo, d)
    return _CACHE["f"]


# ---- fake child targets (no dylib) -------------------------------------------------------
def fake_child_ok(conn, lib_abs, lib_sha, root, cfgv, R0, H0):
    conn.send({"rc": 0, "diag": {"ok": 1}, "eta": np.asarray(R0, dtype=np.float64).ravel() + 1.0,
               "load_wall_s": 0.0, "call_wall_s": 0.01, "error": None})
    conn.close()


def fake_child_sleep(conn, lib_abs, lib_sha, root, cfgv, R0, H0):
    time.sleep(30)
    conn.close()


class TestPinsAndInputs(unittest.TestCase):
    def test_pins_match(self):
        out = R.verify_pins(ROOT)
        self.assertEqual(set(out), set(R.PINS))

    def test_pin_mismatch_fails_closed(self):
        saved = R.PINS["intake_receipt"]["sha256"]
        try:
            R.PINS["intake_receipt"]["sha256"] = "0" * 64
            with self.assertRaises(R.GuardError):
                R.verify_pins(ROOT, names=["intake_receipt"])
        finally:
            R.PINS["intake_receipt"]["sha256"] = saved

    def test_no_denylisted_pins(self):
        for p in R.PINS.values():
            R.check_denylist(p["path"])
        for bad in ("x/sealed/y", "Notch_data", "CASE_F", "round5", "dem_40m.npz"):
            with self.assertRaises(R.GuardError):
                R.check_denylist(bad)


class TestProjectionAndCoverage(unittest.TestCase):
    def test_tm_reference_points(self):
        e, n = R.tm_forward(np.array([-123.0]), np.array([0.0]))
        self.assertAlmostEqual(float(e[0]), 500000.0, places=6)
        self.assertAlmostEqual(float(n[0]), 0.0, places=6)
        # GRS80 meridian arc to 45 deg = 4984944.378 m; scaled by k0
        e, n = R.tm_forward(np.array([-123.0]), np.array([45.0]))
        self.assertAlmostEqual(float(n[0]), 0.9996 * 4984944.378, delta=0.05)

    def test_nldi_matches_independent_att105c_review(self):
        arrs, topo, d = frozen()
        cov, m = R.nldi_coverage(ROOT, arrs["M_BASIN"])
        # ATT-105C independent review: 16.773771 km2, E [444437.328, 450951.108], N [4393217.890, 4398503.878]
        self.assertAlmostEqual(cov["nldi_polygon_area_km2"], 16.773771, delta=2e-6)
        self.assertAlmostEqual(cov["nldi_bbox_E"][0], 444437.328, delta=0.01)
        self.assertAlmostEqual(cov["nldi_bbox_E"][1], 450951.108, delta=0.01)
        self.assertAlmostEqual(cov["nldi_bbox_N"][0], 4393217.890, delta=0.01)
        self.assertAlmostEqual(cov["nldi_bbox_N"][1], 4398503.878, delta=0.01)
        self.assertTrue(cov["pass"])
        self.assertLessEqual(abs(cov["area_rel_diff_basin_vs_nldi_polygon"]), 0.02)
        self.assertGreaterEqual(cov["iou_raster"], 0.80)
        self.assertTrue(np.array_equal(m, arrs["M_NLDI_DIAG"]))

    def test_point_in_polygon_square(self):
        vx = np.array([0.0, 1.0, 1.0, 0.0, 0.0])
        vy = np.array([0.0, 0.0, 1.0, 1.0, 0.0])
        px = np.array([0.5, 1.5, -0.1, 0.99])
        py = np.array([0.5, 0.5, 0.5, 0.01])
        self.assertEqual(R.point_in_polygon(px, py, vx, vy).tolist(), [True, False, False, True])


class TestRoutingAndHoldout(unittest.TestCase):
    def test_d8_reproduces_archived(self):
        arrs, topo, d = frozen()
        self.assertEqual(float(np.max(np.abs(topo["A_m2"] / 1e6 - d["A_d8_km2"]))), 0.0)
        self.assertTrue(np.array_equal((topo["A_m2"] >= 0.10e6) & arrs["M_BASIN"], d["chan_d8_0p10"]))
        self.assertTrue(topo["downhill_ok"])
        self.assertEqual(topo["pits"], 0)
        up = R.upstream_mask(topo["recv"], R.FROZEN["site"]["outlet_rc"])
        self.assertTrue(np.array_equal(up, arrs["M_BASIN"]))

    def test_holdout_reproduction_and_partition(self):
        arrs, topo, d = frozen()
        mh, mc, mb = arrs["M_HOLD"], arrs["M_CAL"], arrs["M_BASIN"]
        hf = mh.sum() / float(mb.sum())
        self.assertLessEqual(abs(hf - 0.331151), 0.002)
        self.assertEqual(int(np.sum(mh & mc)), 0)
        self.assertEqual(int(np.sum(mh | mc)), int(mb.sum()))
        bad, rr = R.drains_to_own_root(topo["recv"], mh, mc, R.FROZEN["holdout"]["roots_rc"])
        self.assertEqual(bad, 0)
        self.assertTrue(rr)
        ch = topo["A_m2"] >= 0.10e6
        self.assertGreaterEqual(float(np.sum(topo["L"][ch & mh])), 5000.0)
        self.assertGreaterEqual(float(np.sum(topo["L"][ch & mc])), 5000.0)
        self.assertEqual(R.count_cc4(mh), 2)
        self.assertEqual(R.count_cc4(mc), 1)

    def test_holdout_matches_receipt_diagnostics(self):
        rec = R.strict_json_load(ROOT / R.PINS["intake_receipt"]["path"])
        c0 = rec["gateC2SplitDetails"]["splitDiagnostics"]["nearestRejectedCandidates"][0]
        self.assertEqual(c0["rootsRc"], R.FROZEN["holdout"]["roots_rc"])
        arrs, topo, d = frozen()
        ch = topo["A_m2"] >= 0.10e6
        self.assertAlmostEqual(float(np.sum(topo["L"][ch & arrs["M_HOLD"]])), c0["min_obs_len_hold_0p10_m"], places=6)
        self.assertAlmostEqual(float(np.sum(topo["L"][ch & arrs["M_CAL"]])), c0["min_obs_len_cal_0p10_m"], places=6)

    def test_drain_check_detects_violation(self):
        arrs, topo, d = frozen()
        mh = arrs["M_HOLD"].copy()
        mc = arrs["M_CAL"].copy()
        r, c = R.FROZEN["holdout"]["roots_rc"][0]
        mh[r, c] = False
        mc[r, c] = True
        bad, _ = R.drains_to_own_root(topo["recv"], mh, mc, R.FROZEN["holdout"]["roots_rc"])
        self.assertGreater(bad, 0)


class TestMetrics(unittest.TestCase):
    def masks(self):
        arrs, topo, d = frozen()
        return {"M_CAL": arrs["M_CAL"], "M_HOLD": arrs["M_HOLD"], "M_BASIN": arrs["M_BASIN"]}

    def test_obs_vs_obs(self):
        arrs, topo, d = frozen()
        m = R.compute_metrics(arrs["obs"], arrs["obs"], topo, self.masks())
        for k, v in m.items():
            self.assertEqual(v["rmse_m"], 0.0)
            self.assertEqual(v["f1"], 1.0)
            self.assertEqual(v["dd_ratio"], 1.0)
        self.assertAlmostEqual(m["M_BASIN"]["dd_obs"], 2.0065329791383935, places=9)

    def test_constant_shift(self):
        arrs, topo, d = frozen()
        m = R.compute_metrics(arrs["obs"] + 3.0, arrs["obs"], topo, self.masks())
        for v in m.values():
            self.assertAlmostEqual(v["rmse_m"], 3.0, places=9)
            self.assertAlmostEqual(v["bias_m"], 3.0, places=9)
            self.assertEqual(v["f1"], 1.0)
            self.assertAlmostEqual(v["dd_ratio"], 1.0, places=12)

    def test_flat_surface_empty_channels_f1_zero(self):
        f = R._f1(np.zeros((10, 10), bool), np.ones((10, 10), bool), np.ones((10, 10), bool), 2)
        self.assertEqual(f["f1"], 0.0)

    def test_f1_tolerance(self):
        o = np.zeros((20, 20), bool)
        o[10, :] = True
        s = np.zeros((20, 20), bool)
        s[12, :] = True
        m = np.ones((20, 20), bool)
        self.assertEqual(R._f1(s, o, m, 2)["f1"], 1.0)
        s2 = np.zeros((20, 20), bool)
        s2[13, :] = True
        self.assertEqual(R._f1(s2, o, m, 2)["f1"], 0.0)

    def test_b0_metrics_deterministic_and_frozen(self):
        arrs, topo, d = frozen()
        m1 = R.compute_metrics(arrs["IC"], arrs["obs"], topo, self.masks())
        fz = R.load_frozen_npz(HERE)
        m2 = R.compute_metrics(fz["IC"], fz["obs"], topo, self.masks())
        self.assertEqual(json.dumps(m1, sort_keys=True), json.dumps(m2, sort_keys=True))
        spec = R.strict_json_load(HERE / R.SPEC_NAME)
        b0 = spec["readiness_evidence"]["B0_metrics"]
        for k in m1:
            self.assertAlmostEqual(b0[k]["rmse_m"], m1[k]["rmse_m"], places=9)
            self.assertAlmostEqual(b0[k]["f1"], m1[k]["f1"], places=12)
            self.assertAlmostEqual(b0[k]["dd_ratio"], m1[k]["dd_ratio"], places=12)


class TestFrozenPackage(unittest.TestCase):
    def test_npz_parity(self):
        arrs, topo, d = frozen()
        fz = R.load_frozen_npz(HERE)
        self.assertEqual(sorted(fz), sorted(arrs))
        for k, v in arrs.items():
            if k == "IC":
                self.assertLessEqual(float(np.max(np.abs(fz[k] - v))), 1e-9)
            else:
                self.assertTrue(np.array_equal(fz[k], v), k)
        self.assertTrue(np.array_equal(fz["obs"], d["obsH_25m"]))

    def test_ic_properties(self):
        fz = R.load_frozen_npz(HERE)
        ic, obs = fz["IC"], fz["obs"]
        self.assertEqual(ic.shape, (273, 322))
        self.assertEqual(ic.dtype, np.float64)
        self.assertTrue(np.all(np.isfinite(ic)))
        self.assertGreaterEqual(ic.min(), obs.min())
        self.assertLessEqual(ic.max(), obs.max())
        self.assertAlmostEqual(float(ic.mean()), float(obs.mean()), delta=1.0)  # reflect mode ~ mean preserving

    def test_spec_strict_json_and_parity(self):
        spec = R.strict_json_load(HERE / R.SPEC_NAME)
        self.assertEqual(spec["frozen_design"], json.loads(json.dumps(R.FROZEN)))
        self.assertEqual(spec["pinned_inputs"], json.loads(json.dumps(R.PINS)))
        self.assertEqual([t["K_r"] for t in spec["frozen_design"]["trials"] if t["kind"] == "candidate"], R.KR_GRID)

    def test_file_modes_and_no_pycache(self):
        for f in R.PACKAGE_FILES + [R.MANIFEST_NAME]:
            p = HERE / f
            if p.exists():
                self.assertEqual(p.stat().st_mode & 0o777, 0o644, f)
                self.assertFalse(p.is_symlink())
        self.assertFalse((HERE / "__pycache__").exists())
        self.assertFalse((HERE / "results").exists())

    def test_privacy(self):
        files = [HERE / f for f in R.PACKAGE_FILES + [R.MANIFEST_NAME] if (HERE / f).exists()]
        self.assertEqual(R.privacy_scan(files), [])


class TestABI(unittest.TestCase):
    def test_struct_layout(self):
        a = R.abi_check(ROOT)
        self.assertTrue(a["pass"], a)
        self.assertEqual(a["SimConfig"]["n_fields_cpp"], 90)
        self.assertEqual(ctypes.sizeof(R.SimConfig), a["SimConfig"]["cpp_layout_size"])
        self.assertEqual(ctypes.sizeof(R.SimDiagnostics), a["SimDiagnostics"]["cpp_layout_size"])

    def test_cfg_values_frozen(self):
        for k in R.KR_GRID:
            v = R.trial_cfg_values(k)
            self.assertEqual(R.validate_cfg_against_cpp(v), [])
            self.assertEqual(v["K_s"], v["K_r"])
            self.assertEqual((v["nx"], v["ny"], v["n_steps"], v["duration_yr"]), (322, 273, 300, 150000.0))
            self.assertEqual((v["mech_id"], v["uniform_U"], v["outlet_mask"], v["bc_mode"]), (5, 1.5e-4, 15, 0))
            cfg = R._fill_cfg(v)
            self.assertEqual(cfg.K_r, k)
            self.assertEqual(cfg.D_hill, 0.005)
            self.assertEqual(cfg.S_crit, 1.25)

    def test_cfg_validation_catches_bad(self):
        v = R.trial_cfg_values(1e-5)
        v["alpha_crit"] = 0.999
        v["K_s"] = 2e-5
        self.assertGreaterEqual(len(R.validate_cfg_against_cpp(v)), 2)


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
            for f in R.PACKAGE_FILES:
                shutil.copy2(HERE / f, td / f)
            shutil.copy2(HERE / R.MANIFEST_NAME, td / R.MANIFEST_NAME)
            man_sha = R.sha256_file(td / R.MANIFEST_NAME)
            (td / R.REVIEW_NAME).write_text("# r\n" + R.CLEAR_VERDICT_LINE + "\n")
            rev_sha = R.sha256_file(td / R.REVIEW_NAME)
            R.preflight_execute(td, ROOT, rev_sha, man_sha)  # passes
            with self.assertRaises(R.GuardError):
                R.preflight_execute(td, ROOT, rev_sha, "a" * 64)
            with self.assertRaises(R.GuardError):
                R.preflight_execute(td, ROOT, None, man_sha)
            (td / R.REVIEW_NAME).write_text("# r\nVERDICT: HOLD_V98_CP108_NOT_READY\n")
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
    """Exercises execute bookkeeping with a FAKE in-process solver in a temp package dir."""

    def test_pipeline(self):
        calls = []

        def fake_solver(cfgv, R0, H0, timeout_s):
            calls.append(cfgv["K_r"])
            if cfgv["K_r"] == 3e-6:
                return {"rc": -3, "diag": {"ok": 0}, "eta": None, "call_wall_s": 0.1, "error": None, "timeout": False}
            return {"rc": 0, "diag": {"ok": 1}, "eta": (R0 + 1e6 * cfgv["K_r"]).ravel(), "call_wall_s": 0.1,
                    "error": None, "timeout": False}

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            shutil.copy2(HERE / R.NPZ_NAME, td / R.NPZ_NAME)
            s = R.execute_trials(td, ROOT, solver=fake_solver)
            self.assertEqual(len(calls), 4)
            self.assertEqual(s["solver_calls_used"], 4)
            res = td / "results"
            trend = (res / "cp108_elder_creek_trend.csv").read_text().strip().splitlines()
            fails = (res / "cp108_elder_creek_failures.csv").read_text().strip().splitlines()
            self.assertEqual(len(trend), 1 + 4)
            self.assertEqual(len(fails), 1 + 1)
            self.assertIn("nonzero rc", fails[1])
            self.assertEqual(s["selected_trial_index"], 2)  # smallest offset -> lowest RMSE
            for p in res.iterdir():
                if p.suffix == ".png":
                    self.assertLessEqual(p.stat().st_size, R.FROZEN["caps"]["png_bytes_each"])
            self.assertLessEqual(s["results_bytes"], R.FROZEN["caps"]["results_storage_bytes"])
            summ = R.strict_json_load(res / "cp108_run_summary.json")
            self.assertEqual(summ["selected_trial_index"], 2)
            self.assertEqual(R.privacy_scan([p for p in res.iterdir()]), [])
            with self.assertRaises(R.GuardError):
                R.execute_trials(td, ROOT, solver=fake_solver)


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
