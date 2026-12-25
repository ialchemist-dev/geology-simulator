#!/usr/bin/env python3
"""
Unit & tiny synthetic build/ABI/determinism/deadlock-stress/Strang smoke tests
for CP115-B R2 (PERM_4A-0).

Verifies:
  1. All 20 immutable pins untouched (12 upstream + all 8 R1 sibling files incl. review 4fc94c09...).
  2. ABI-safe struct layouts (`SimConfigV2` == 736 B, `SimDiagnosticsV2` == 128 B, zero shift
     of all 90 legacy `SimConfig` and 14 legacy `SimDiagnostics` fields, plus `row_maxdz`).
  3. Out-of-tree `-Wall -Wextra -Werror` OpenMP build + `space_lem_v2_abi_info()` (`736, 128, 1`)
     with zero compiled binaries inside package directory.
  4. Tiny 32x32 synthetic legacy regression lock vs immutable `E0_LOCKED` (`<= 1e-13 m`, exact 0.0 m).
  5. Tiny 32x32 synthetic bit-exact OpenMP determinism (`1 vs 4 vs 8` threads == `0.0 m`) +
     `steady_clock` wall-time diagnostics (`wall_diff_s`, `wall_fluvial_s`, `wall_total_s`).
  6. B1 Deadlock & Race Stress Regression Test: 32x32, 400 steps across BOTH
     `(diff_2d_iso=0, S_crit=0.89)` AND `(diff_2d_iso=1, S_crit=1e5)` AND `(diff_2d_iso=0, S_crit=1e5)`
     at `1T, 4T, 8T`, repeated 5x each under strict timeout guard -> 0 deadlocks AND 0.0 m bit-exact!
  7. Tiny 32x32 synthetic FSAL Strang mass conservation (`<= 1e-12`), `record_stride` snapshot
     parity (`0.0 m` on both `eta` and `H`, incl. non-divisible modulo `calc_expected_snaps`),
     and controlled smooth interior `H > 0` convergence (`p_eff >= 1.5`).
  8. Exhaustive 16-state MECE verdict router + N1 same-thread-count lock + N2 None-safe paths +
     N4 strict H snapshot parity gating.
  9. Review-SHA / manifest-SHA / existing-results / all 16 prior-verdict fail-closed guards & AST firewall.
  10. Isolated `/tmp` mock-run 27-call `execute_suite` smoke test & both PNG plot renders (N3).
  11. `readiness_check` 12/12 gates pass, `0` privacy hits, `0` denylist hits, `results/` absent.
"""

from __future__ import annotations

import csv
import ctypes
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

PKG_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PKG_DIR))

import build_space_lem_v2 as B
import run_v105b_r2_cp115b_perm4a0_strang_omp as R

REPO_ROOT = R.default_repo_root()


class TestCP115BR2Readiness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp_build = tempfile.TemporaryDirectory(prefix="cp115b_r2_unit_build_")
        cls.lib_v2_path = B.ensure_library_v2(
            force_rebuild=True, build_dir=cls._tmp_build.name, src_cpp=PKG_DIR / R.SRC_V2_NAME
        )
        cls.lib_v2_sha = R.sha256_file(cls.lib_v2_path)

    @classmethod
    def tearDownClass(cls):
        cls._tmp_build.cleanup()

    def test_01_immutable_20_pins_untouched(self):
        res = R.verify_immutable_upstream_pins(REPO_ROOT)
        self.assertTrue(res["pass"])
        self.assertEqual(res["n_pins"], 20)
        self.assertIn("r1_independent_review_md", res["pins"])

    def test_02_abi_zero_shift_736_128_and_row_maxdz(self):
        abi = R.abi_check_v2(PKG_DIR, REPO_ROOT)
        self.assertTrue(abi["pass"], msg=f"ABI failed: {abi}")
        self.assertTrue(abi["has_row_maxdz"])
        self.assertEqual(abi["SimConfig"]["n_fields_e0"], 90)
        self.assertEqual(abi["SimConfig"]["n_fields_v2"], 92)
        self.assertTrue(abi["SimConfig"]["legacy_prefix_zero_shift"])
        self.assertEqual(abi["SimConfig"]["sizeof_bytes"], 736)
        self.assertEqual(abi["SimDiagnostics"]["n_fields_e0"], 14)
        self.assertEqual(abi["SimDiagnostics"]["n_fields_v2"], 17)
        self.assertTrue(abi["SimDiagnostics"]["legacy_prefix_zero_shift"])
        self.assertEqual(abi["SimDiagnostics"]["sizeof_bytes"], 128)

    def test_03_out_of_tree_werror_build_and_abi_info(self):
        self.assertTrue(self.lib_v2_path.is_file())
        self.assertNotIn(PKG_DIR.resolve(), self.lib_v2_path.resolve().parents)
        lib = ctypes.CDLL(str(self.lib_v2_path))
        cs, ds, oe = ctypes.c_int32(), ctypes.c_int32(), ctypes.c_int32()
        lib.space_lem_v2_abi_info(ctypes.byref(cs), ctypes.byref(ds), ctypes.byref(oe))
        self.assertEqual(cs.value, 736)
        self.assertEqual(ds.value, 128)
        self.assertEqual(oe.value, 1)

    def test_04_tiny_32x32_legacy_parity_vs_e0_locked(self):
        nx, ny = 32, 32
        rng = np.random.default_rng(2026)
        R0 = rng.normal(0.0, 0.75, size=(ny, nx))
        R0[0, :] = R0[-1, :] = R0[:, 0] = R0[:, -1] = 0.0
        R0 = np.ascontiguousarray(R0, dtype=np.float64)

        cfg_v2 = R._make_cfg(**{
            **R.CFG_CP114_T2_P1_BASE,
            "nx": nx, "ny": ny, "n_steps": 400, "duration_yr": 100000.0,
            "record_stride": 0, "strang_split": 0, "omp_threads": 1,
        })
        res_v2 = R.run_v2_in_child(str(self.lib_v2_path), self.lib_v2_sha, REPO_ROOT, cfg_v2, R0, timeout_s=60.0)
        self.assertTrue(res_v2["ok"], msg=f"v2 failed: {res_v2.get('error')}")

        e0_path = REPO_ROOT / R.IMMUTABLE_UPSTREAM_PINS["e0_dylib"]["path"]
        lib_e0 = ctypes.CDLL(str(e0_path))

        class _CfgE0(ctypes.Structure):
            _fields_ = R.LEGACY_SIMCONFIG_FIELDS

        class _DiagE0(ctypes.Structure):
            _fields_ = R.LEGACY_SIMDIAG_FIELDS

        dp = ctypes.POINTER(ctypes.c_double)
        lib_e0.run_space_lem.argtypes = [ctypes.POINTER(_CfgE0)] + [dp] * 10 + [ctypes.c_int32, ctypes.POINTER(_DiagE0)]
        lib_e0.run_space_lem.restype = ctypes.c_int32

        c0 = _CfgE0()
        for name, ft in R.LEGACY_SIMCONFIG_FIELDS:
            val = cfg_v2[name]
            if hasattr(ft, "_length_"):
                arr = getattr(c0, name)
                for k in range(ft._length_):
                    arr[k] = val[k]
            else:
                setattr(c0, name, val)
        eta0 = np.empty(nx * ny, dtype=np.float64)
        R_out0 = np.empty(nx * ny, dtype=np.float64)
        H0 = np.empty(nx * ny, dtype=np.float64)
        d0 = _DiagE0()
        null = dp()
        rc0 = lib_e0.run_space_lem(
            ctypes.byref(c0), null, R0.ctypes.data_as(dp), null,
            eta0.ctypes.data_as(dp), R_out0.ctypes.data_as(dp), H0.ctypes.data_as(dp),
            null, null, null, null, 0, ctypes.byref(d0),
        )
        self.assertEqual(rc0, 0)
        self.assertEqual(d0.ok, 1)
        self.assertEqual(float(np.max(np.abs(res_v2["eta"] - eta0))), 0.0)
        self.assertEqual(float(np.max(np.abs(res_v2["H"] - H0))), 0.0)

    def test_05_tiny_32x32_bit_exact_openmp_1_4_8_and_wall_timers(self):
        nx, ny = 32, 32
        rng = np.random.default_rng(77)
        R0 = rng.normal(0.0, 0.75, size=(ny, nx))
        R0[0, :] = R0[-1, :] = R0[:, 0] = R0[:, -1] = 0.0
        R0 = np.ascontiguousarray(R0, dtype=np.float64)

        outs = {}
        for thr in (1, 4, 8):
            cfg = R._make_cfg(**{
                **R.CFG_CP114_T2_P1_BASE,
                "nx": nx, "ny": ny, "n_steps": 300, "duration_yr": 75000.0,
                "record_stride": 0, "strang_split": 1, "omp_threads": thr,
            })
            res = R.run_v2_in_child(str(self.lib_v2_path), self.lib_v2_sha, REPO_ROOT, cfg, R0, timeout_s=60.0)
            self.assertTrue(res["ok"], msg=f"thr={thr} failed: {res.get('error')}")
            d = res["diag"]
            self.assertGreater(d["wall_diff_s"], 0.0)
            self.assertGreater(d["wall_fluvial_s"], 0.0)
            self.assertGreaterEqual(d["wall_total_s"], d["wall_diff_s"] + d["wall_fluvial_s"])
            self.assertLessEqual(d["cumulative_rel_mass_residual"], 1.0e-12)
            outs[thr] = res

        for thr in (4, 8):
            self.assertEqual(float(np.max(np.abs(outs[thr]["eta"] - outs[1]["eta"]))), 0.0)
            self.assertEqual(float(np.max(np.abs(outs[thr]["H"] - outs[1]["H"]))), 0.0)
            self.assertEqual(outs[thr]["diag"]["total_diff_substeps"], outs[1]["diag"]["total_diff_substeps"])

    def test_06_b1_deadlock_and_race_stress_5x_non_iso_and_linear(self):
        """Regression test for R1 B1: 32x32, 400 steps across diff_2d_iso=0 (nonlinear),
        S_crit=1e5 (linear, diff_2d_iso=1), and (diff_2d_iso=0, S_crit=1e5) at 1T, 4T, 8T,
        repeated 5x each under a strict 15s timeout guard -> 0 deadlocks & 0.0 m bit-exact!"""
        nx, ny = 32, 32
        rng = np.random.default_rng(1152)
        R0 = rng.normal(0.0, 0.75, size=(ny, nx))
        R0[0, :] = R0[-1, :] = R0[:, 0] = R0[:, -1] = 0.0
        R0 = np.ascontiguousarray(R0, dtype=np.float64)

        modes = (
            ("non_iso_nonlinear", {"diff_2d_iso": 0, "S_crit": 0.89}),
            ("iso_linear", {"diff_2d_iso": 1, "S_crit": 1.0e5}),
            ("non_iso_linear", {"diff_2d_iso": 0, "S_crit": 1.0e5}),
        )
        for label, overrides in modes:
            cfg_1t = R._make_cfg(**{
                **R.CFG_CP114_T2_P1_BASE,
                **overrides,
                "nx": nx, "ny": ny, "n_steps": 400, "duration_yr": 100000.0,
                "record_stride": 0, "strang_split": 1, "omp_threads": 1,
            })
            ref = R.run_v2_in_child(str(self.lib_v2_path), self.lib_v2_sha, REPO_ROOT, cfg_1t, R0, timeout_s=15.0)
            self.assertTrue(ref["ok"], msg=f"B1 stress 1T {label} failed: {ref.get('error')}")
            self.assertLessEqual(ref["diag"]["cumulative_rel_mass_residual"], 1.0e-12)
            for thr in (4, 8):
                cfg_t = {**cfg_1t, "omp_threads": thr}
                for rep in range(5):
                    res = R.run_v2_in_child(str(self.lib_v2_path), self.lib_v2_sha, REPO_ROOT, cfg_t, R0, timeout_s=15.0)
                    self.assertFalse(res.get("timeout"), msg=f"B1 DEADLOCK on {label} {thr}T rep={rep}")
                    self.assertTrue(res["ok"], msg=f"B1 stress {label} {thr}T rep={rep} failed: {res.get('error')}")
                    self.assertEqual(
                        float(np.max(np.abs(res["eta"] - ref["eta"]))), 0.0,
                        msg=f"B1 eta race on {label} {thr}T rep={rep}",
                    )
                    self.assertEqual(
                        float(np.max(np.abs(res["H"] - ref["H"]))), 0.0,
                        msg=f"B1 H race on {label} {thr}T rep={rep}",
                    )
                    self.assertLessEqual(res["diag"]["cumulative_rel_mass_residual"], 1.0e-12)

    def test_07_tiny_32x32_fsal_strang_mass_snaps_modulo_and_smooth_Hpos_conv(self):
        # 7a. Exact calc_expected_snaps including non-divisible stride (N4)
        self.assertEqual(R.calc_expected_snaps(8000, 20), 401)
        self.assertEqual(R.calc_expected_snaps(100, 10), 11)
        self.assertEqual(R.calc_expected_snaps(105, 10), 12)  # step 0, 10..100, 105
        self.assertEqual(R.calc_expected_snaps(100, 0), 0)

        nx, ny = 32, 32
        R_val = R.generate_smooth_valley_ic(nx, ny)
        for n_steps, stride, exp_sn in ((100, 10, 11), (105, 10, 12)):
            cfg_sn = R._make_cfg(**{
                **R.CFG_SMOOTH_VALLEY_BASE,
                "n_steps": n_steps, "duration_yr": 250.0 * n_steps,
                "record_stride": stride, "strang_split": 1, "omp_threads": 4,
            })
            res_sn = R.run_v2_in_child(str(self.lib_v2_path), self.lib_v2_sha, REPO_ROOT, cfg_sn, R_val, timeout_s=60.0)
            self.assertTrue(res_sn["ok"], msg=f"snap run failed: {res_sn.get('error')}")
            self.assertLessEqual(res_sn["diag"]["cumulative_rel_mass_residual"], 1.0e-12)
            sinfo = res_sn["snap_info"]
            self.assertEqual(sinfo["snap_count"], exp_sn)
            self.assertEqual(sinfo["snap_step0_eta_max_diff_m"], 0.0)
            self.assertEqual(sinfo["snap_step0_H_max_diff_m"], 0.0)
            self.assertEqual(sinfo["snap_terminal_eta_max_diff_m"], 0.0)
            self.assertEqual(sinfo["snap_terminal_H_max_diff_m"], 0.0)

        # 7b. Controlled smooth interior H > 0 convergence triplet (dt=500, 250, 125 yr, T=800 kyr)
        hs_str = []
        for n_steps in (1600, 3200, 6400):
            cfg = R._make_cfg(**{**R.CFG_SMOOTH_VALLEY_BASE, "n_steps": n_steps, "strang_split": 1, "omp_threads": 4})
            res = R.run_v2_in_child(str(self.lib_v2_path), self.lib_v2_sha, REPO_ROOT, cfg, R_val, timeout_s=60.0)
            self.assertTrue(res["ok"])
            self.assertLessEqual(res["diag"]["cumulative_rel_mass_residual"], 1.0e-12)
            hs_str.append(res["H"].reshape(ny, nx))
        mask = (hs_str[0] > 0.05) & (hs_str[1] > 0.05) & (hs_str[2] > 0.05)
        self.assertGreater(int(np.sum(mask)), 100)
        d12 = float(np.linalg.norm(hs_str[0][mask] - hs_str[1][mask]))
        d23 = float(np.linalg.norm(hs_str[1][mask] - hs_str[2][mask]))
        p_eff = float(np.log2(d12 / d23))
        self.assertGreaterEqual(p_eff, 1.5, msg=f"Expected FSAL Strang p_eff >= 1.5, got {p_eff:.3f}")

    def test_08_mece_16_and_n1_n2_n4_gate_edge_cases(self):
        res = R.mece_16_exhaustive_check()
        self.assertTrue(res["pass"])
        self.assertEqual(res["total_states"], 16)
        self.assertEqual(R.classify_perm4a0_mece(False, True, True, True), ("ABORT_BUILD_ABI_OR_NUMERIC_INVALIDITY", "ABORTED_INVALID"))
        self.assertEqual(R.classify_perm4a0_mece(True, True, True, True), ("V1_PERM4A0_STRANG_OMP_PASS", "SUPPORTED"))
        self.assertEqual(R.classify_perm4a0_mece(True, True, True, False), ("V2_PARTIAL_STRANG_OR_OMP_DEFICIT", "PARTIAL_FAIL"))
        self.assertEqual(R.classify_perm4a0_mece(True, True, False, True), ("V2_PARTIAL_STRANG_OR_OMP_DEFICIT", "PARTIAL_FAIL"))
        self.assertEqual(R.classify_perm4a0_mece(True, False, True, True), ("V3_LEGACY_REGRESSION_OR_FULL_FAIL", "FALSIFIED"))
        self.assertEqual(R.classify_perm4a0_mece(True, True, False, False), ("V3_LEGACY_REGRESSION_OR_FULL_FAIL", "FALSIFIED"))

        # Helper baseline synthetic passing arm_records for N1/N2/N4 unit tests
        def _base_recs():
            recs = {}
            for aid in ("P0-LEG-FS-P1", "P0-LEG-NC1", "P0-LEG-T1-P1", "P0-LEG-T2-P1", "P0-LEG-T2-J0"):
                recs[aid] = {"rc": 0, "diag_ok": 1, "finite_ok": True, "strang_split": 0, "max_abs_eta_vs_ref_m": 0.0, "max_abs_H_vs_ref_m": 0.0}
            for pfx in ("P0-OMP-240", "P0-OMP-320"):
                recs[pfx + "-1T"] = {"rc": 0, "diag_ok": 1, "finite_ok": True, "strang_split": 1, "cum_rel_mass_residual": 1e-15, "n_4nb_gt_Sc": 0, "wall_diff_s": 100.0, "wall_total_s": 300.0, "max_abs_eta_vs_ref_m": 0.0, "max_abs_H_vs_ref_m": 0.0}
                recs[pfx + "-4T"] = {"rc": 0, "diag_ok": 1, "finite_ok": True, "strang_split": 1, "cum_rel_mass_residual": 1e-15, "n_4nb_gt_Sc": 0, "wall_diff_s": 33.0, "wall_total_s": 250.0, "max_abs_eta_vs_ref_m": 0.0, "max_abs_H_vs_ref_m": 0.0, "max_H_final_m": 1.30, "mean_H_final_m": 0.12, "H_ch_med_m": 0.85, "R_sub1_m": 600.0, "HI": 0.48, "s50": 0.52, "s90": 0.70, "Dd_km_per_km2": 2.0, "k_sn_050_m": 100.0, "p95_minus_p05_m": 390.0}
                recs[pfx + "-8T"] = {"rc": 0, "diag_ok": 1, "finite_ok": True, "strang_split": 1, "cum_rel_mass_residual": 1e-15, "n_4nb_gt_Sc": 0, "wall_diff_s": 44.0, "wall_total_s": 265.0, "max_abs_eta_vs_ref_m": 0.0, "max_abs_H_vs_ref_m": 0.0}
            recs["P0-STR-T2-P1-SNAPS"] = {"rc": 0, "diag_ok": 1, "finite_ok": True, "strang_split": 1, "cum_rel_mass_residual": 1e-15, "n_4nb_gt_Sc": 0, "snapshots_written": 401, "snap_step0_eta_diff_m": 0.0, "snap_step0_H_diff_m": 0.0, "snap_terminal_eta_diff_m": 0.0, "snap_terminal_H_diff_m": 0.0}
            recs["P0-STR-T2-P1-DT"] = {"rc": 0, "diag_ok": 1, "finite_ok": True, "strang_split": 1, "cum_rel_mass_residual": 1e-15, "n_4nb_gt_Sc": 0, "max_H_final_m": 1.15, "mean_H_final_m": 0.115, "H_ch_med_m": 0.82, "R_sub1_m": 601.0, "HI": 0.481, "s50": 0.521, "s90": 0.701, "Dd_km_per_km2": 2.01, "k_sn_050_m": 100.5, "p95_minus_p05_m": 391.0}
            return recs

        p4_ok = {"max_abs_eta_m": 0.0, "max_abs_H_m": 0.0, "speedup": 3.2}
        conv_ok = {"strang_p_eff_Hpos_L2": 1.95}

        # Baseline passes all gates
        ev_ok = R.evaluate_perm4a0_suite(_base_recs(), p4_ok, conv_ok, g0_ok=True)
        self.assertEqual(ev_ok["verdict"], "SUPPORTED")

        # N1: cherry-picking 4T diff (3.0x, tot 1.10x) + 8T tot (diff 2.2x, tot 1.25x) MUST FAIL P0-G2!
        recs_n1 = _base_recs()
        recs_n1["P0-OMP-240-4T"]["wall_diff_s"] = 33.3
        recs_n1["P0-OMP-240-4T"]["wall_total_s"] = 272.7  # tot=1.10x < 1.15x
        recs_n1["P0-OMP-240-8T"]["wall_diff_s"] = 45.4    # diff=2.20x < 2.5x
        recs_n1["P0-OMP-240-8T"]["wall_total_s"] = 240.0  # tot=1.25x >= 1.15x
        ev_n1 = R.evaluate_perm4a0_suite(recs_n1, p4_ok, conv_ok, g0_ok=True)
        self.assertFalse(ev_n1["gates"]["P0_G2"])
        self.assertFalse(ev_n1["P0_G2_detail"]["grid_240"]["pass_4t"])
        self.assertFalse(ev_n1["P0_G2_detail"]["grid_240"]["pass_8t"])

        # N2: None max_H_final_m on failed arm MUST NOT raise TypeError; _fmt_f handles None/NaN!
        recs_n2 = _base_recs()
        recs_n2["P0-STR-T2-P1-DT"]["max_H_final_m"] = None
        recs_n2["P0-STR-T2-P1-DT"]["rc"] = -1
        recs_n2["P0-STR-T2-P1-DT"]["finite_ok"] = False
        ev_n2 = R.evaluate_perm4a0_suite(recs_n2, p4_ok, conv_ok, g0_ok=False)
        self.assertEqual(ev_n2["verdict"], "ABORTED_INVALID")
        self.assertIsNone(ev_n2["P0_G3_detail"]["strang_max_H_jump_m"])
        self.assertEqual(R._fmt_f(None, ".3f"), "NA")
        self.assertEqual(R._fmt_f(float("nan"), ".3f"), "NA")
        self.assertEqual(R._fmt_f(0.123456, ".3f"), "0.123")

        # N4: nonzero snap_terminal_H_diff_m or snap_step0_H_diff_m MUST FAIL P0-G3 snaps_ok!
        recs_n4 = _base_recs()
        recs_n4["P0-STR-T2-P1-SNAPS"]["snap_terminal_H_diff_m"] = 1.0e-6
        ev_n4 = R.evaluate_perm4a0_suite(recs_n4, p4_ok, conv_ok, g0_ok=True)
        self.assertFalse(ev_n4["P0_G3_detail"]["snaps_401_ok"])
        self.assertFalse(ev_n4["gates"]["P0_G3"])
        recs_n4b = _base_recs()
        recs_n4b["P0-STR-T2-P1-SNAPS"]["snap_step0_H_diff_m"] = 1.0e-6
        ev_n4b = R.evaluate_perm4a0_suite(recs_n4b, p4_ok, conv_ok, g0_ok=True)
        self.assertFalse(ev_n4b["P0_G3_detail"]["snaps_401_ok"])
        self.assertFalse(ev_n4b["gates"]["P0_G3"])

    def test_09_guards_16_prior_verdicts_and_ast_firewall(self):
        gs = R.guard_selftest(REPO_ROOT)
        self.assertTrue(all(gs.values()), msg=f"Guard failed: {[k for k, v in gs.items() if not v]}")
        self.assertEqual(len(R.PRIOR_VERDICT_LINES), 16)
        self.assertTrue(gs["refuses_prior_cp115b_r1_clear"])
        self.assertTrue(gs["refuses_prior_cp115b_r1_hold"])
        fw = R.check_firewall_and_ast(PKG_DIR / R.RUNNER_NAME)
        self.assertTrue(fw["pass"], msg=f"Firewall failed: {fw}")
        self.assertEqual(fw["csv_col_count"], 51)
        self.assertEqual(fw["forbidden_csv_cols"], [])
        self.assertEqual(fw["predecessor_imports"], [])
        self.assertTrue(fw["single_cdll_in_spawned_child_only"])
        self.assertTrue(fw["posthoc_only_np_load"])

    def test_10_tmp_mock_27call_execute_and_smoke_plot_render(self):
        assets = R._load_frozen_posthoc_assets_readonly(REPO_ROOT)

        def _mock_solver(arm, R0):
            cfg = arm["cfg"]
            ny, nx = int(cfg["ny"]), int(cfg["nx"])
            aid = arm["arm_id"]
            if arm["ref_npz_key"] is not None:
                ref = assets["ref_npzs"][arm["ref_npz_key"]]
                eta2d = ref["eta"].copy()
                H2d = ref["H"].copy()
            elif aid.startswith("P0-OMP-240-") or aid.startswith("P0-STR-T2-P1"):
                ref = assets["ref_npzs"]["ref_npz_cp114_T2_P1"]
                eta2d = ref["eta"].copy()
                H2d = ref["H"].copy() * (0.65 if aid.endswith("-DT") else 0.72)
            elif aid.startswith("P0-CONV-"):
                yy, xx = np.meshgrid(np.linspace(-1, 1, ny), np.linspace(0, 1, nx), indexing="ij")
                dt = float(cfg["duration_yr"]) / float(cfg["n_steps"])
                scale = (dt / 500.0) ** (2.0 if cfg["strang_split"] == 1 else 1.0)
                eta2d = 40.0 * xx + 90.0 * (yy ** 2)
                H2d = np.full((ny, nx), 0.60 + 0.15 * scale, dtype=np.float64)
                H2d[:, 0] = 0.0
            else:
                yy, xx = np.meshgrid(np.linspace(-1, 1, ny), np.linspace(-1, 1, nx), indexing="ij")
                d_edge = np.minimum(1.0 - np.abs(xx), 1.0 - np.abs(yy))
                eta2d = 500.0 * d_edge
                H2d = 0.15 * d_edge
            thr = int(cfg["omp_threads"])
            w_diff = 100.0 if thr <= 1 else (33.0 if thr == 4 else 45.0)
            w_fluv = 250.0
            w_tot = w_diff + w_fluv
            stride = int(cfg["record_stride"])
            exp_sn = R.calc_expected_snaps(int(cfg["n_steps"]), stride)
            sinfo = {
                "snap_count": exp_sn,
                "expected_snaps": exp_sn,
                "snap_step0_eta_max_diff_m": 0.0,
                "snap_step0_H_max_diff_m": 0.0,
                "snap_terminal_eta_max_diff_m": 0.0,
                "snap_terminal_H_max_diff_m": 0.0,
            } if exp_sn > 0 else None
            return {
                "ok": True, "rc": 0, "error": None, "timeout": False,
                "child_wall_s": 0.01,
                "eta": eta2d.ravel(), "R": (eta2d - H2d).ravel(), "H": H2d.ravel(),
                "snap_info": sinfo,
                "diag": {
                    "max_step_rel_mass_residual": 1.0e-12,
                    "cumulative_rel_mass_residual": 2.0e-15,
                    "total_tectonic_solid_m3": 1.0e9, "total_sed_in_solid_m3": 0.0,
                    "total_rock_eroded_m3": 5.0e8, "total_fines_lost_m3": 1.0e8,
                    "total_fluvial_out_m3": 4.0e8, "total_hill_out_m3": 1.0e7,
                    "max_slope_final": 0.72,
                    "mean_H_final": float(np.mean(H2d)),
                    "max_H_final": float(np.max(H2d)),
                    "snapshots_written": exp_sn,
                    "total_diff_substeps": 5000,
                    "ok": 1,
                    "wall_diff_s": w_diff,
                    "wall_fluvial_s": w_fluv,
                    "wall_total_s": w_tot,
                },
            }

        with tempfile.TemporaryDirectory(prefix="cp115b_r2_mock_exec_") as td_s:
            td = Path(td_s)
            old_mpl = os.environ.get("MPLCONFIGDIR")
            os.environ["MPLCONFIGDIR"] = str(td / "mpl_cfg")
            try:
                summary = R.execute_suite(td, REPO_ROOT, str(self.lib_v2_path), self.lib_v2_sha, solver=_mock_solver)
            finally:
                if old_mpl is None:
                    os.environ.pop("MPLCONFIGDIR", None)
                else:
                    os.environ["MPLCONFIGDIR"] = old_mpl
            res_dir = td / "results"
            self.assertEqual(summary["solver_calls_used"], 27)
            self.assertEqual(len(summary["failures"]), 0)
            self.assertTrue((res_dir / R.LEDGER_CSV_NAME).is_file())
            self.assertTrue((res_dir / R.FAILURES_CSV_NAME).is_file())
            self.assertTrue((res_dir / R.SUMMARY_JSON_NAME).is_file())
            self.assertTrue((res_dir / R.COMPARISON_PNG_NAME).is_file())
            self.assertTrue((res_dir / R.SUMMARY_PNG_NAME).is_file())
            self.assertGreater((res_dir / R.COMPARISON_PNG_NAME).stat().st_size, 20000)
            self.assertGreater((res_dir / R.SUMMARY_PNG_NAME).stat().st_size, 20000)

            with open(res_dir / R.LEDGER_CSV_NAME, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 27)
            self.assertEqual(list(rows[0].keys()), R.LEDGER_CSV_COLS)
            domains = {r["row_domain"] for r in rows}
            self.assertEqual(domains, {"LEGACY_REGRESSION_LOCK", "COAST_RANGE_DEV_ONLY", "SYNTHETIC_NUMERICAL_VERIFICATION"})

    def test_11_readiness_check_12_of_12_and_hygiene(self):
        rep = R.readiness_check(PKG_DIR, REPO_ROOT)
        self.assertEqual(rep["verdict"], "READY_FOR_INDEPENDENT_REVIEW", msg=f"Readiness failed: {rep['gates']}")
        self.assertEqual(rep["n_gates_passed"], 12)
        self.assertEqual(rep["n_gates_total"], 12)
        self.assertFalse((PKG_DIR / "results").exists())
        entries = sorted(e.name for e in PKG_DIR.iterdir())
        self.assertEqual(entries, sorted(R.PACKAGE_FILES + [R.MANIFEST_NAME]))
        for fn in entries:
            self.assertEqual(oct((PKG_DIR / fn).stat().st_mode & 0o777), "0o644")


if __name__ == "__main__":
    unittest.main(verbosity=2)
