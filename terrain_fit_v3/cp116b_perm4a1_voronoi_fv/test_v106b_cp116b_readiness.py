#!/usr/bin/env python3
"""
Unit & synthetic verification test suite for CP116-B (PERM_4A-1) Voronoi-Delaunay FV engine.

Verifies:
  1. All 10 immutable upstream pins untouched.
  2. Exact 4-struct LP64 ABI (SimConfig 736 B, FVConfig 40 B, SimDiagnostics 128 B,
     FVDiagnostics 96 B) + zero external C++ deps + Shewchuk + nb_slot + blk_maxdz.
  3. Out-of-tree `-Wall -Wextra -Werror -fno-math-errno -fno-fast-math` OpenMP build
     and `space_lem_v2_fv_abi_info()` returning `(736, 40, 128, 96, 1)`.
  4. Mesh geometry invariants on ALL 3 domain shapes (`0` rect, `1` disk, `2` strip):
     `|sum(A_i) - Area|/Area <= 1e-12`, `0` negative `L_ij`, `0` active obtuse outside,
     `0` missed pixels, `euler_chi == 1`, `min_d_ij >= 0.50*h`, `dual_azim_ratio <= 1.05`,
     and exact `0.0 m` Dirichlet outer ring on `shape = 0`.
  5. V1 Planar ramp across 6 azimuths `{0, 15, 22.5, 30, 45, 67.5} deg`:
     `Q_span <= 1.0%`, `Er_span <= 1.0%`, `E_iso <= 1.05`.
  6. V2a Sub-critical radial Roering cone (`R=1000 m, U=3e-5, D=0.026, Sc=0.89`):
     radial RMS `<= 1.0%` vs analytical 1D ODE, azimuthal std `<= 2.0%`, mass `<= 1e-12`.
  7. V2b Coupled SPACE+Roering strip (`1000x200 m`) `<= 1.0%` width-avg RMS AND
     pure-SPACE `H_eq = 0.29389 m` invariant `<= 1.0%` RMS, mass `<= 1e-12`.
  8. Race-free deterministic OpenMP (`0.0 m` bit-exact across `1T/4T/8T`) & `0/32`
     deadlock stress across `(diff_2d_iso in {0, 1}) x (S_crit in {0.89, 1e5})`.
  9. FSAL Strang solid+pore mass conservation (`<= 1e-12`) + exact `0.0 m` step-0
     and terminal snapshot parity on both divisible (`100%10==0`) & non-divisible (`105%10!=0`).
 10. Exhaustive 32-state MECE router, strict G5 decoupling (R3 B2), fail-closed
     review/manifest/existing-results guards (18 prior tokens rejected), AST firewall.
 11. Isolated `/tmp` mock 20-call `execute_suite` smoke test (incl. failed-arm None-safety)
     and both publication PNG renders.
 12. `readiness_check` 12/12 gates pass, `results/` absent, 0 binaries, 0 privacy/denylist hits.
"""

from __future__ import annotations

import csv
import ctypes
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

PKG_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PKG_DIR))

import build_space_lem_v2_fv as B
import run_v106b_cp116b_perm4a1_voronoi_fv as R

REPO_ROOT = R.default_repo_root()


class TestCP116BReadiness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp_build = tempfile.TemporaryDirectory(prefix="cp116b_unit_build_")
        cls.lib_path = B.ensure_library_v2_fv(
            force_rebuild=True, build_dir=cls._tmp_build.name, src_cpp=PKG_DIR / R.SRC_FV_NAME
        )
        cls.lib_sha = R.sha256_file(cls.lib_path)

    @classmethod
    def tearDownClass(cls):
        cls._tmp_build.cleanup()

    def test_01_immutable_upstream_pins_untouched(self):
        res = R.verify_immutable_upstream_pins(REPO_ROOT)
        self.assertTrue(res["pass"])
        self.assertEqual(res["n_pins"], 10)
        self.assertIn("cp116a_voronoi_architecture", res["pins"])

    def test_02_four_struct_abi_and_zero_external_deps(self):
        abi = R.abi_check_fv(PKG_DIR, REPO_ROOT)
        self.assertTrue(abi["pass"], msg=f"ABI check failed: {abi}")
        self.assertEqual(abi["SimConfig"]["sizeof"], 736)
        self.assertEqual(abi["FVConfig"]["sizeof"], 40)
        self.assertEqual(abi["SimDiagnostics"]["sizeof"], 128)
        self.assertEqual(abi["FVDiagnostics"]["sizeof"], 96)
        self.assertTrue(abi["has_race_free_blk_maxdz_omp"])
        self.assertTrue(abi["has_exact_shewchuk"])
        self.assertTrue(abi["has_bw_nb_slot_guard"])
        self.assertTrue(abi["zero_external_cpp_deps"])

    def test_03_out_of_tree_werror_build_and_abi_info(self):
        self.assertTrue(self.lib_path.is_file())
        self.assertNotIn(PKG_DIR.resolve(), self.lib_path.resolve().parents)
        lib = ctypes.CDLL(str(self.lib_path))
        vals = [ctypes.c_int32() for _ in range(5)]
        lib.space_lem_v2_fv_abi_info(*[ctypes.byref(v) for v in vals])
        self.assertEqual(tuple(v.value for v in vals), (736, 40, 128, 96, 1))

    def test_04_mesh_geometry_invariants_all_3_shapes(self):
        rng = np.random.default_rng(116)
        r0_rect = rng.normal(0.0, 0.75, size=(45, 45))
        r0_rect[0, :] = r0_rect[-1, :] = r0_rect[:, 0] = r0_rect[:, -1] = 0.0
        cases = [
            ("rect", R._make_cfg(**{**R.CFG_COAST_RANGE_RMID_J0, "nx": 45, "ny": 45, "n_steps": 10, "duration_yr": 2500.0}),
             R._make_fv_cfg(fv_domain_shape=0, fv_mesh_seed=101, fv_n_threads=2), r0_rect),
            ("disk", R._make_cfg(**{**R.CFG_COAST_RANGE_RMID_J0, "nx": 81, "ny": 81, "n_steps": 0, "duration_yr": 0.0}),
             R._make_fv_cfg(fv_domain_shape=1, fv_mesh_seed=101, fv_disk_radius_m=1000.0), None),
            ("strip", R._make_cfg(**{**R.CFG_COAST_RANGE_RMID_J0, "nx": 41, "ny": 9, "outlet_mask": 1, "n_steps": 0, "duration_yr": 0.0}),
             R._make_fv_cfg(fv_domain_shape=2, fv_mesh_seed=101), None),
        ]
        for label, cfg, fv, r0 in cases:
            res = R.run_fv_in_child(str(self.lib_path), self.lib_sha, REPO_ROOT, cfg, fv, r0, want_nodes=False, timeout_s=30.0)
            self.assertTrue(res["ok"], msg=f"Mesh test {label} failed: {res.get('error')}")
            fd = res["fv_diag"]
            self.assertEqual(fd["euler_chi"], 1, msg=label)
            self.assertEqual(fd["n_neg_L_edges"], 0, msg=label)
            self.assertEqual(fd["n_obtuse_outside"], 0, msg=label)
            self.assertEqual(fd["n_missed_pixels"], 0, msg=label)
            self.assertLessEqual(fd["area_rel_err"], 1.0e-12, msg=label)
            self.assertGreaterEqual(fd["min_d_ij_m"], 0.50 * 25.0, msg=label)
            self.assertLessEqual(fd["dual_azim_ratio_045"], 1.05, msg=label)
            if label == "rect":
                g = res["eta"].reshape(45, 45)
                ring = float(max(np.max(np.abs(g[0, :])), np.max(np.abs(g[-1, :])), np.max(np.abs(g[:, 0])), np.max(np.abs(g[:, -1]))))
                self.assertEqual(ring, 0.0)

    def test_05_v1_planar_ramp_6_azimuths(self):
        v1_nodes, v1_fdiags = {}, {}
        for arm in [a for a in R.SUITE_ARMS if a["group"] == "V1_PLANAR_RAMP"]:
            res = R.run_fv_in_child(
                str(self.lib_path), self.lib_sha, REPO_ROOT, arm["cfg"], arm["fv_cfg"], None,
                want_nodes=True, timeout_s=30.0,
            )
            self.assertTrue(res["ok"], msg=f"{arm['arm_id']} failed: {res.get('error')}")
            v1_nodes[arm["arm_id"]] = res["nodes"]
            v1_fdiags[arm["arm_id"]] = res["fv_diag"]
        ev = R.evaluate_v1_planar_ramp(v1_nodes, v1_fdiags)
        self.assertTrue(ev["pass"], msg=f"V1 failed: {ev}")
        self.assertLessEqual(ev["Q_span_pct"], 1.0)
        self.assertLessEqual(ev["Er_span_pct"], 1.0)
        self.assertLessEqual(ev["max_dual_azim_ratio_045"], 1.05)

    def test_06_v2a_subcritical_radial_roering_cone(self):
        arm = next(a for a in R.SUITE_ARMS if a["arm_id"] == "V2A-ROERING-CONE")
        res = R.run_fv_in_child(
            str(self.lib_path), self.lib_sha, REPO_ROOT, arm["cfg"], arm["fv_cfg"], None,
            want_nodes=True, timeout_s=60.0,
        )
        self.assertTrue(res["ok"], msg=f"V2a failed: {res.get('error')}")
        ev = R.evaluate_v2a_cone(res["nodes"], res["diag"])
        self.assertTrue(ev["pass"], msg=f"V2a gate failed: {ev}")
        self.assertLessEqual(ev["radial_rms_pct"], 1.0)
        self.assertLessEqual(ev["azim_std_pct"], 2.0)
        self.assertLessEqual(ev["cum_rel_mass_residual"], 1.0e-12)

    def test_07_v2b_coupled_strip_and_pure_space_Heq(self):
        arm_cp = next(a for a in R.SUITE_ARMS if a["arm_id"] == "V2B-STRIP-COUPLED")
        arm_ps = next(a for a in R.SUITE_ARMS if a["arm_id"] == "V2B-STRIP-PURE-SPACE")
        res_cp = R.run_fv_in_child(
            str(self.lib_path), self.lib_sha, REPO_ROOT, arm_cp["cfg"], arm_cp["fv_cfg"], None,
            want_nodes=True, timeout_s=60.0,
        )
        res_ps = R.run_fv_in_child(
            str(self.lib_path), self.lib_sha, REPO_ROOT, arm_ps["cfg"], arm_ps["fv_cfg"], None,
            want_nodes=True, timeout_s=60.0,
        )
        self.assertTrue(res_cp["ok"] and res_ps["ok"])
        ev = R.evaluate_v2b_strip(res_cp["nodes"], res_cp["diag"], res_ps["nodes"], res_ps["diag"])
        self.assertTrue(ev["pass"], msg=f"V2b gate failed: {ev}")
        self.assertLessEqual(ev["coupled_width_avg_rms_pct"], 1.0)
        self.assertLessEqual(ev["pure_space_Heq_rms_pct"], 1.0)
        self.assertLessEqual(ev["cum_rel_mass_coupled"], 1.0e-12)
        self.assertLessEqual(ev["cum_rel_mass_pure_space"], 1.0e-12)

    def test_08_openmp_bit_exact_and_32run_deadlock_stress(self):
        rng = np.random.default_rng(1168)
        R0 = rng.normal(0.0, 0.75, size=(32, 32))
        R0[0, :] = R0[-1, :] = R0[:, 0] = R0[:, -1] = 0.0
        R0 = np.ascontiguousarray(R0, dtype=np.float64)

        modes = (
            ("iso_nl", {"diff_2d_iso": 1, "S_crit": 0.89}),
            ("noniso_nl", {"diff_2d_iso": 0, "S_crit": 0.89}),
            ("iso_lin", {"diff_2d_iso": 1, "S_crit": 1.0e5}),
            ("noniso_lin", {"diff_2d_iso": 0, "S_crit": 1.0e5}),
        )
        for label, ov in modes:
            cfg = R._make_cfg(**{
                **R.CFG_COAST_RANGE_RMID_J0, **ov,
                "nx": 32, "ny": 32, "n_steps": 250, "duration_yr": 62500.0,
            })
            fv1 = R._make_fv_cfg(fv_domain_shape=0, fv_mesh_seed=501, fv_strang_split=1, fv_n_threads=1)
            ref = R.run_fv_in_child(str(self.lib_path), self.lib_sha, REPO_ROOT, cfg, fv1, R0, timeout_s=15.0)
            self.assertTrue(ref["ok"], msg=f"1T {label} failed: {ref.get('error')}")
            self.assertLessEqual(ref["diag"]["cumulative_rel_mass_residual"], 1.0e-12)
            for thr in (4, 8):
                fvt = {**fv1, "fv_n_threads": thr}
                for rep in range(4):
                    res = R.run_fv_in_child(str(self.lib_path), self.lib_sha, REPO_ROOT, cfg, fvt, R0, timeout_s=15.0)
                    self.assertFalse(res.get("timeout"), msg=f"DEADLOCK on {label} {thr}T rep={rep}")
                    self.assertTrue(res["ok"], msg=f"{label} {thr}T rep={rep} failed: {res.get('error')}")
                    self.assertEqual(float(np.max(np.abs(res["eta"] - ref["eta"]))), 0.0)
                    self.assertEqual(float(np.max(np.abs(res["H"] - ref["H"]))), 0.0)
                    self.assertLessEqual(res["diag"]["cumulative_rel_mass_residual"], 1.0e-12)

    def test_09_fsal_strang_mass_and_snapshot_parity(self):
        self.assertEqual(R.calc_expected_snaps(8000, 20), 401)
        self.assertEqual(R.calc_expected_snaps(100, 10), 11)
        self.assertEqual(R.calc_expected_snaps(105, 10), 12)
        rng = np.random.default_rng(1169)
        R0 = rng.normal(0.0, 0.75, size=(32, 32))
        R0[0, :] = R0[-1, :] = R0[:, 0] = R0[:, -1] = 0.0
        R0 = np.ascontiguousarray(R0, dtype=np.float64)

        with tempfile.TemporaryDirectory(prefix="cp116b_snaps_") as td:
            for n_steps, stride, exp_sn in ((100, 10, 11), (105, 10, 12)):
                cfg = R._make_cfg(**{
                    **R.CFG_COAST_RANGE_RMID_J0,
                    "nx": 32, "ny": 32, "n_steps": n_steps, "duration_yr": 250.0 * n_steps,
                    "record_stride": stride,
                })
                fv = R._make_fv_cfg(fv_domain_shape=0, fv_mesh_seed=1001, fv_strang_split=1, fv_n_threads=4)
                sp = str(Path(td) / f"sn_{n_steps}.npz")
                res = R.run_fv_in_child(
                    str(self.lib_path), self.lib_sha, REPO_ROOT, cfg, fv, R0,
                    snap_npz_out=sp, timeout_s=30.0,
                )
                self.assertTrue(res["ok"], msg=f"snap run failed: {res.get('error')}")
                self.assertLessEqual(res["diag"]["cumulative_rel_mass_residual"], 1.0e-12)
                sinfo = res["snap_info"]
                self.assertEqual(sinfo["snap_count"], exp_sn)
                self.assertEqual(sinfo["snap_step0_eta_max_diff_m"], 0.0)
                self.assertEqual(sinfo["snap_step0_H_max_diff_m"], 0.0)
                self.assertEqual(sinfo["snap_terminal_eta_max_diff_m"], 0.0)
                self.assertEqual(sinfo["snap_terminal_H_max_diff_m"], 0.0)
                self.assertTrue(Path(sp).is_file())
                g = res["eta"].reshape(32, 32)
                self.assertEqual(float(max(np.max(np.abs(g[0, :])), np.max(np.abs(g[-1, :])), np.max(np.abs(g[:, 0])), np.max(np.abs(g[:, -1])))), 0.0)

    def test_10_mece_32_g5_decoupling_guards_and_firewall(self):
        mc = R.mece_32_exhaustive_check()
        self.assertTrue(mc["pass"])
        self.assertEqual(mc["total_states"], 32)
        self.assertEqual(R.classify_perm4a1_mece(False, True, True, True, True), ("ABORT_MESH_ABI_OR_NUMERIC_INVALIDITY", "ABORTED_INVALID"))
        self.assertEqual(R.classify_perm4a1_mece(True, True, True, True, True), ("V1_PERM4A1_VORONOI_ISOTROPY_PASS", "SUPPORTED"))
        self.assertEqual(R.classify_perm4a1_mece(True, True, True, True, False), ("V2_PARTIAL_ISOTROPY_SPLIT", "PARTIAL_FAIL"))
        self.assertEqual(R.classify_perm4a1_mece(True, True, False, True, True), ("V2_PARTIAL_ISOTROPY_SPLIT", "PARTIAL_FAIL"))
        self.assertEqual(R.classify_perm4a1_mece(True, True, True, False, True), ("V3_ISOTROPY_PASS_HYGIENE_DEFICIT", "PARTIAL_FAIL"))
        self.assertEqual(R.classify_perm4a1_mece(True, False, True, True, True), ("V4_SYNTHETIC_OR_ISOTROPY_FALSIFIED", "FALSIFIED"))

        # Confirm G5 is strictly non-gating (0/13 G5 diagnostic still yields SUPPORTED when G0+V1-V4 pass!)
        recs = {}
        for a in R.SUITE_ARMS:
            recs[a["arm_id"]] = {
                "rc": 0, "diag_ok": 1, "finite_ok": True,
                "euler_chi": 1, "n_neg_L_edges": 0, "n_obtuse_outside": 0, "n_missed_pixels": 0,
                "area_rel_err": 1e-15, "min_d_ij_over_h": 0.75,
                "cum_rel_mass_residual": 1e-15, "ring_err_m": 0.0, "eta_RH_err_m": 0.0,
                "n_4nb_gt_Sc": 0, "max_H_final_m": 1.2,
                "E_grid_iso_full": 1.05, "E_grid_iso_crop160": 1.06,
                "flute_4_8_excess": 0.3, "psd_beta_2d_200_1000": 3.8,
                "n_emergent_ge2": 3, "A_sub1_km2": 5.0,
                "R_sub1_m": 300.0, "p95_minus_p05_m": 200.0, "HI": 0.48, "s50": 0.50, "s90": 0.65,
                "Dd_km_per_km2": 2.0, "k_sn_050_m": 100.0,
                "W1_slope_vs_M_BASIN": 0.25, "W1_slope_vs_EC_AB": 0.25,  # deliberately fails G5!
            }
        recs["FV-P1"].update({
            "snapshots_written": 401, "snap_step0_eta_diff_m": 0.0, "snap_step0_H_diff_m": 0.0,
            "snap_terminal_eta_diff_m": 0.0, "snap_terminal_H_diff_m": 0.0,
        })
        recs["FV-NC-U0"].update({"relief_interior_m": 1.0, "W1_slope_interior_vs_M_BASIN": 0.50})
        recs["FV-NC-DLOW"].update({"Dd_km_per_km2": 3.0, "n_4nb_gt_Sc": 100})
        ev = R.evaluate_perm4a1_suite(
            recs, {"pass": True}, {"pass": True}, {"pass": True},
            {"max_abs_eta_m": 0.0, "max_abs_H_m": 0.0},
            {"W1_znorm_self": 0.01, "W1_slope_self": 0.01},
            {"FV-P1__FV-P2": 50.0, "FV-P1__FV-P3": 50.0, "FV-P2__FV-P3": 50.0},
            g0_build_ok=True,
        )
        self.assertEqual(ev["verdict"], "SUPPORTED")
        self.assertFalse(ev["NON_GATING_G5_DIAGNOSTIC_DEV_ONLY"]["FV-P1"]["all_13_pass"])

        fw = R.check_firewall_and_ast(PKG_DIR / R.RUNNER_NAME)
        self.assertTrue(fw["pass"], msg=f"AST firewall failed: {fw}")
        gs = R.guard_selftest(REPO_ROOT)
        self.assertTrue(all(gs.values()), msg=f"Guard selftest failed: {gs}")

    def test_11_isolated_tmp_mock_execute_suite_and_both_pngs(self):
        rng = np.random.default_rng(11611)

        def mock_solver(arm, R0, snap_out):
            cfg = arm["cfg"]
            ny, nx = int(cfg["ny"]), int(cfg["nx"])
            yy, xx = np.meshgrid(np.linspace(0, 1, ny), np.linspace(0, 1, nx), indexing="ij")
            base = 400.0 * np.sin(np.pi * xx) * np.sin(np.pi * yy) + 5.0 * rng.standard_normal((ny, nx))
            base[0, :] = base[-1, :] = base[:, 0] = base[:, -1] = 0.0
            H = np.full((ny, nx), 0.15, dtype=np.float64)
            H[0, :] = H[-1, :] = H[:, 0] = H[:, -1] = 0.0
            if arm["arm_id"] == "FV-NC-U0":
                base[:] = 0.0
            nodes = None
            if arm.get("want_nodes"):
                n_n = 200
                th = np.linspace(0, 2 * np.pi, n_n, endpoint=False)
                rr = np.linspace(50.0, 950.0, n_n)
                nodes = {
                    "x": rr * np.cos(th), "y": rr * np.sin(th), "A": np.full(n_n, 625.0),
                    "eta": np.linspace(0.0, 18.0, n_n), "H": np.full(n_n, 0.29389),
                    "R": np.full(n_n, 999.0), "Q": np.full(n_n, 1.0e4),
                }
            sinfo = None
            n_sn = 0
            if arm["arm_id"] == "FV-P1":
                n_sn = 401
                sinfo = {
                    "snap_count": 401, "expected_snaps": 401,
                    "snap_step0_eta_max_diff_m": 0.0, "snap_step0_H_max_diff_m": 0.0,
                    "snap_terminal_eta_max_diff_m": 0.0, "snap_terminal_H_max_diff_m": 0.0,
                    "snap_npz_sha256": "0" * 64,
                }
            return {
                "ok": True, "rc": 0, "child_wall_s": 0.01, "error": None,
                "eta": base.ravel(), "R": (base - H).ravel(), "H": H.ravel(),
                "nodes": nodes, "snap_info": sinfo,
                "diag": {
                    "ok": 1, "cumulative_rel_mass_residual": 1e-15, "max_step_rel_mass_residual": 1e-14,
                    "total_diff_substeps": 100, "max_slope_final": 0.65, "mean_H_final": 0.15, "max_H_final": 0.8,
                    "snapshots_written": n_sn, "wall_diff_s": 0.002, "wall_fluvial_s": 0.006, "wall_total_s": 0.01,
                },
                "fv_diag": {
                    "n_nodes": 5000, "n_boundary_nodes": 200, "n_tris": 9600, "n_undirected_edges": 14600,
                    "n_neg_L_edges": 0, "n_obtuse_outside": 0, "n_missed_pixels": 0, "euler_chi": 1,
                    "area_exact_m2": 1e6, "area_sum_m2": 1e6, "area_rel_err": 1e-15,
                    "min_d_ij_m": 19.0, "max_L_asym_m": 1e-14, "dual_azim_ratio_045": 1.005,
                    "wall_mesh_s": 0.001, "wall_proj_s": 0.0005,
                },
            }

        with tempfile.TemporaryDirectory(prefix="cp116b_mock_") as td:
            summary = R.execute_suite(td, REPO_ROOT, str(self.lib_path), self.lib_sha, solver=mock_solver)
            self.assertEqual(summary["solver_calls_used"], 20)
            res_dir = Path(td) / "results"
            for fn in (R.LEDGER_CSV_NAME, R.FAILURES_CSV_NAME, R.SUMMARY_JSON_NAME, R.COMPARISON_PNG_NAME, R.SUMMARY_PNG_NAME):
                fp = res_dir / fn
                self.assertTrue(fp.is_file(), msg=f"Missing output: {fn}")
            with open(res_dir / R.LEDGER_CSV_NAME, encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 20)
            self.assertEqual({r["row_domain"] for r in rows}, {"SYNTHETIC_VERIFICATION_V1_V2", "COAST_RANGE_J0_DEV_ONLY"})
            for png in (R.COMPARISON_PNG_NAME, R.SUMMARY_PNG_NAME):
                p = res_dir / png
                self.assertTrue(p.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertLessEqual(p.stat().st_size, R.CAPS["png_bytes_each"])

    def test_12_readiness_check_12_of_12_and_hygiene(self):
        rep = R.readiness_check(PKG_DIR, REPO_ROOT)
        self.assertEqual(rep["verdict"], "READY_FOR_INDEPENDENT_REVIEW", msg=f"Readiness failed: {rep}")
        self.assertEqual(rep["n_gates_passed"], 12)
        self.assertEqual(rep["n_gates_total"], 12)
        self.assertFalse((PKG_DIR / "results").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
