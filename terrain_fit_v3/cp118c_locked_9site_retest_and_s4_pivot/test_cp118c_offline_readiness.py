#!/usr/bin/env python3
"""
CP118-C (`LOCKED-9SITE-RETEST-AND-S4-PIVOT-V1`) — Comprehensive 16-Test Offline Readiness Suite.

Executes ZERO solver runs, ZERO C++ builds, ZERO network calls, and ZERO mutations
to any upstream directory or CP118-C results/build directories.
"""

from __future__ import annotations

import ast
import csv
import getpass
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

PKG_DIR = Path(__file__).resolve().parent
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import cp118c_config_and_runner as cfg_mod
import cp118c_media_and_reporting as media_mod


class TestCP118COfflineReadiness(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.entries = cfg_mod.load_frozen_manifest_9site()
        cls.runs = cfg_mod.build_all_37_runs(cls.entries)
        cls.runs_by_id = {r["run_id"]: r for r in cls.runs}
        cls.cp117_base = cfg_mod.load_cp117_9site_baselines()
        cls.cp118b_base = cfg_mod.load_cp118b_certified_baselines()
        cls.inv_map_117 = cfg_mod.load_cp117_inventory_sha_map()
        cls.site_dems = {sid: cfg_mod.load_site_dem(sid, site_entries=cls.entries) for sid in cfg_mod.ALL_9_SITES}
        cls.b0_by_site = {sid: cfg_mod.evaluate_track1_b0_baseline(cls.site_dems[sid]) for sid in cfg_mod.ALL_9_SITES}
        cls.obs_dist_by_site = {
            sid: cfg_mod.extract_observed_site_distributions(cls.site_dems[sid]) for sid in cfg_mod.ALL_9_SITES
        }

    # ------------------------------------------------------------------
    # Test 01: 37-Run Registry, Wave Partition & S5/S6 Deduplication
    # ------------------------------------------------------------------
    def test_01_37_run_registry_and_wave_partition(self) -> None:
        self.assertEqual(len(self.runs), 37)
        self.assertEqual(len(self.runs_by_id), 37)

        t1 = [r for r in self.runs if r["block"] == "CP118C-T1-ULOW"]
        t2 = [r for r in self.runs if r["block"] == "CP118C-T2-KFV072"]
        s4 = [r for r in self.runs if r["block"] == "S4-STRAT-R2"]
        self.assertEqual(len(t1), 9)
        self.assertEqual(len(t2), 24)
        self.assertEqual(len(s4), 4)

        by_wave: dict[str, int] = {}
        for r in self.runs:
            by_wave[r["wave"]] = by_wave.get(r["wave"], 0) + 1
        self.assertEqual(
            by_wave,
            {"wave1-t1": 9, "wave1b-s4-pivot": 4, "wave2-t2a": 12, "wave3-t2b": 12},
        )

        # Verify S5 & S6 deduplication -> 24 unique runs score 27 site-seed pairs
        scored_pairs = [(sid, r["seed_id"]) for r in t2 for sid in r["scored_sites"]]
        self.assertEqual(len(scored_pairs), 27)
        self.assertEqual(len(set(scored_pairs)), 27)
        s56_runs = [r for r in t2 if r["realization_id"] == "S5_S6_SHARED"]
        self.assertEqual(len(s56_runs), 3)
        for r in s56_runs:
            self.assertEqual(r["scored_sites"], ["S5", "S6"])
            self.assertEqual(r["wave"], "wave3-t2b")

        # Verify lane isolation metadata
        for r in t2:
            self.assertEqual(r["scoreboard_lane"], cfg_mod.LANE_T2_9SITE_UNIFORM)
            self.assertFalse(r["is_stratified"])
            self.assertEqual(r["cfg"]["lith_mode"], 0)
        for r in s4:
            self.assertEqual(r["scoreboard_lane"], cfg_mod.LANE_S4_PIVOT_SEPARATED)
            self.assertEqual(r["site_id"], "S4")
            self.assertEqual(r["scored_sites"], ["S4"])
            self.assertEqual(r["split_group"], "DEV-3")
            self.assertTrue(r["is_stratified"])
            self.assertGreaterEqual(r["cfg"]["lith_mode"], 1)

    # ------------------------------------------------------------------
    # Test 02: Locked Track 1 T1-ULOW Parameters & CP118-B Config Parity
    # ------------------------------------------------------------------
    def test_02_locked_track1_ulow_parameters_and_cp118b_cfg_parity(self) -> None:
        for sid in cfg_mod.ALL_9_SITES:
            r = self.runs_by_id[f"CP118C_T1_ULOW_{sid}"]
            c = r["cfg"]
            fv = r["fv_cfg"]
            pr = self.entries[sid]["prelocked_priors"]
            z_out = float(self.entries[sid]["z_outlet_m"])
            u_exp = 0.50 * float(pr["U_lit_mm_yr"]) * 1.0e-3
            kr_exp = 1.25 * float(pr["T1_K_r"])
            ks_exp = 1.25 * float(pr["T1_K_s"])
            d_exp = 0.40 * float(pr["T1_D_hill"])
            om_exp = 0.50 * (u_exp / kr_exp)

            self.assertTrue(math.isclose(c["uniform_U"], u_exp, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["K_r"], kr_exp, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["K_s"], ks_exp, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["D_hill"], d_exp, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["omega_crit"], om_exp, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["z0"], z_out, rel_tol=1e-12))
            self.assertEqual(c["n_steps"], 300)
            self.assertEqual(c["routing_mode"], 2)
            self.assertEqual(c["A_crit"], 0.0)
            self.assertEqual(c["lith_mode"], 0)
            self.assertEqual(c["S_crit"], 1.25)
            self.assertEqual(c["omp_threads"], 1)
            self.assertEqual(fv["fv_mesh_seed"], 1001)
            self.assertEqual(fv["fv_n_threads"], 1)

        # Certified CP118-B DEV-3 cfg_hash exact match
        for rid in ("CP118C_T1_ULOW_S1", "CP118C_T1_ULOW_S4", "CP118C_T1_ULOW_S8"):
            self.assertEqual(self.runs_by_id[rid]["cfg_hash"], cfg_mod.CP118B_EXPECTED_CFG_HASHES[rid])

    # ------------------------------------------------------------------
    # Test 03: Locked Track 2 KFV072 Parameters & CP118-B Config Parity
    # ------------------------------------------------------------------
    def test_03_locked_track2_kfv072_parameters_and_cp118b_cfg_parity(self) -> None:
        for real_id, scored_sites, _ in cfg_mod.T2_REALIZATION_ORDER:
            rep_sid = scored_sites[0]
            pr = self.entries[rep_sid]["prelocked_priors"]
            kr_exp = 0.72 * float(pr["T2_K_r"])
            ks_exp = 1.80 * kr_exp
            self.assertTrue(math.isclose(ks_exp, 0.72 * float(pr["T2_K_s"]), rel_tol=1e-12))
            for seed_id in cfg_mod.TRACK2_SEEDS:
                r = self.runs_by_id[f"CP118C_T2_KFV072_{real_id}_{seed_id}"]
                c = r["cfg"]
                fv = r["fv_cfg"]
                self.assertEqual((c["nx"], c["ny"], c["n_steps"]), (240, 240, 8000))
                self.assertTrue(math.isclose(c["K_r"], kr_exp, rel_tol=1e-12))
                self.assertTrue(math.isclose(c["K_s"], ks_exp, rel_tol=1e-12))
                self.assertTrue(math.isclose(c["uniform_U"], float(pr["U_lit_mm_yr"]) * 1.0e-3, rel_tol=1e-12))
                self.assertTrue(math.isclose(c["D_hill"], float(pr["T2_D_hill"]), rel_tol=1e-12))
                self.assertTrue(math.isclose(c["S_crit"], float(pr["T2_S_crit"]), rel_tol=1e-12))
                self.assertTrue(math.isclose(c["duration_yr"], float(pr["T2_T_Myr"]) * 1.0e6, rel_tol=1e-12))
                self.assertEqual(c["lith_mode"], 0)
                self.assertEqual(c["joint_amp"], 0.0)
                self.assertEqual(fv["fv_mesh_seed"], cfg_mod.TRACK2_SEED_DEFS[seed_id]["fv_mesh_seed"])
                self.assertEqual(fv["fv_n_threads"], 1)

        # Certified CP118-B S1/S8 s_1 cfg_hash exact match
        for rid in ("CP118C_T2_KFV072_S1_s_1", "CP118C_T2_KFV072_S8_s_1"):
            self.assertEqual(self.runs_by_id[rid]["cfg_hash"], cfg_mod.CP118B_EXPECTED_CFG_HASHES[rid])

    # ------------------------------------------------------------------
    # Test 04: S4 Mild-Stratigraphy Physics, Roering Flux & HB-2 face_Sc
    # ------------------------------------------------------------------
    def test_04_s4_mild_strat_physics_roering_flux_and_hb2_local_face_sc(self) -> None:
        exp_params = {
            "S4_LITH2_MILD40": (5.40e-6, 1.50e-3, 2, -427.5, 40.0, 0.40, -80.0, 20.0, 0.45, 0.45, 314.22),
            "S4_LITH2_MILD50": (5.00e-6, 1.375e-3, 2, -427.5, 40.0, 0.50, -80.0, 20.0, 0.55, 0.50, 320.04),
            "S4_LITH1_MIDBENCH": (5.20e-6, 1.375e-3, 1, -457.5, 45.0, 0.35, 0.0, 0.0, 0.0, 0.45, 288.04),
            "S4_MILD_NC_BURIED": (5.40e-6, 1.50e-3, 2, -900.0, 40.0, 0.40, -80.0, 20.0, 0.45, 0.45, 314.22),
        }
        # Ramp terrain spanning 0..170 m to test Lagrangian bed elevation alignment
        z_ramp = np.linspace(0.0, 170.0, 60, dtype=np.float64)[None, :] * np.ones((60, 1), dtype=np.float64)
        z_ramp[0, :] = z_ramp[-1, :] = z_ramp[:, 0] = z_ramp[:, -1] = 0.0
        h_zero = np.zeros_like(z_ramp)

        for aid, (kr, dh, lm, zm, th, krat, off2, th2, krat2, gam, q_exp) in exp_params.items():
            r = self.runs_by_id[aid]
            c = r["cfg"]
            self.assertTrue(math.isclose(c["K_r"], kr, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["K_s"], 1.80 * kr, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["D_hill"], dh, rel_tol=1e-12))
            self.assertEqual(c["lith_mode"], lm)
            self.assertTrue(math.isclose(c["lith_z_mid"], zm, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["lith_thick"], th, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["lith_K_ratio"], krat, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["lith2_z_offset"], off2, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["lith2_thick"], th2, rel_tol=1e-12))
            self.assertTrue(math.isclose(c["lith2_K_ratio"], krat2, rel_tol=1e-12))
            self.assertEqual(c["lith_trans_w"], 12.0)
            self.assertEqual(c["lith_log_blend"], 1)
            self.assertEqual(c["cliff_diff_enable"], 1)
            self.assertEqual(c["S_crit"], 0.78)
            self.assertEqual(c["S_cliff"], 0.95)
            self.assertTrue(math.isclose(c["cliff_D_gamma"], gam, rel_tol=1e-12))

            q_len = cfg_mod.compute_roering_cliff_flux_capacity_m(c)
            self.assertGreater(q_len, 280.0, f"{aid} Roering capacity must be >> 255 m")
            self.assertAlmostEqual(q_len, q_exp, places=1)

            cell_sc, hf = cfg_mod.compute_local_cell_sc_grid(z_ramp, h_zero, c)
            intr_hf = hf[2:-2, 2:-2]
            intr_sc = cell_sc[2:-2, 2:-2]
            if aid == "S4_MILD_NC_BURIED":
                self.assertLess(float(np.max(intr_hf)), 1.0e-8)
                self.assertAlmostEqual(float(np.max(intr_sc)), 0.78, places=6)
            else:
                self.assertGreater(float(np.max(intr_hf)), 0.85)
                self.assertGreater(float(np.max(intr_sc)), 0.92)
                if aid == "S4_LITH1_MIDBENCH":
                    # Top [150, 170] m must be pre-breached shale (low hard_frac)
                    top_sel = z_ramp[2:-2, 2:-2] >= 155.0
                    self.assertLess(float(np.max(intr_hf[top_sel])), 0.05)

        # Synthetic HB-2 face_Sc test: slope=0.90 violates S_crit=0.78 in buried shale but NOT in S_cliff=0.95 bed
        z_step = np.full((12, 12), 105.0, dtype=np.float64)
        z_step[0, :] = z_step[-1, :] = z_step[:, 0] = z_step[:, -1] = 0.0
        z_step[6, 6] = 105.0 + 0.90 * cfg_mod.DX_M
        st_buried = cfg_mod.compute_local_face_steepness_stats(
            z_step, np.zeros_like(z_step), self.runs_by_id["S4_MILD_NC_BURIED"]["cfg"]
        )
        st_bench = cfg_mod.compute_local_face_steepness_stats(
            z_step, np.zeros_like(z_step), self.runs_by_id["S4_LITH1_MIDBENCH"]["cfg"]
        )
        # Inspect center cell specifically via mask
        m_ctr = np.zeros((12, 12), dtype=bool)
        m_ctr[6, 6] = True
        st_buried_c = cfg_mod.compute_local_face_steepness_stats(
            z_step, np.zeros_like(z_step), self.runs_by_id["S4_MILD_NC_BURIED"]["cfg"], mask=m_ctr
        )
        st_bench_c = cfg_mod.compute_local_face_steepness_stats(
            z_step, np.zeros_like(z_step), self.runs_by_id["S4_LITH1_MIDBENCH"]["cfg"], mask=m_ctr
        )
        self.assertGreater(st_buried_c["max_s4_over_Sc_local"], 1.10)
        self.assertEqual(st_buried_c["n_4nb_gt_Sc_local"], 1)
        self.assertLess(st_bench_c["max_s4_over_Sc_local"], 1.00)
        self.assertEqual(st_bench_c["n_4nb_gt_Sc_local"], 0)
        self.assertGreater(st_buried["max_s4_over_Sc_local"], 0.0)
        self.assertGreater(st_bench["max_hard_frac_final"], 0.90)

    # ------------------------------------------------------------------
    # Test 05: Epistemic Labeling & Three-Way Firewall Enforcement
    # ------------------------------------------------------------------
    def test_05_epistemic_labels_and_three_way_firewall_enforcement(self) -> None:
        self.assertEqual(cfg_mod.DEV_3_SITES, ("S1", "S4", "S8"))
        self.assertEqual(cfg_mod.EVAL_RETEST_EXPOSED_6, ("S2", "S3", "S5", "S6", "S7", "S9"))
        self.assertIn("EVAL_RETEST_EXPOSED_6", cfg_mod.EPISTEMIC_STAMP)
        self.assertIn("NOT INDEPENDENT UNSEEN VALIDATION", cfg_mod.EPISTEMIC_STAMP)
        for sid in cfg_mod.EVAL_RETEST_EXPOSED_6:
            self.assertEqual(self.entries[sid]["split_group"], "EVAL_RETEST_EXPOSED_6")
            self.assertEqual(self.cp117_base["track1_regime_p_perm4a1"][sid]["split_group"], "EVAL_RETEST_EXPOSED_6")

        # Non-S4 blocked from S4-STRAT-R2
        for bad_sid in ("S1", "S2", "S3", "S5", "S6", "S7", "S8", "S9"):
            with self.assertRaises(cfg_mod.LeakageGuardError):
                cfg_mod.build_s4_strat_pivot_arms(self.entries, site_id=bad_sid)

        # S4-STRAT-R2 / lith_mode>=1 / is_stratified=True HARD-BANNED from 9-site Track 2 scoreboard
        poison_row = {
            "site_id": "S4", "arm_id": "S4_LITH2_MILD40", "block": "S4-STRAT-R2",
            "scoreboard_lane": cfg_mod.LANE_S4_PIVOT_SEPARATED, "is_stratified": True, "lith_mode": 2,
            "hard_guard_pass": True, "W1_slope_sub": 0.05, "W1_z_norm_sub": 0.05,
            "E_grid_iso_full": 1.0, "E_grid_iso_crop160": 1.0,
        }
        for fn_call in (
            lambda: cfg_mod.aggregate_track2_site_cohort([poison_row]),
            lambda: cfg_mod.compute_9site_aggregates([poison_row], cfg_mod.TRACK2_AGG_SPECS, is_track2_uniform=True),
            lambda: cfg_mod.evaluate_track2_9site_mece_verdict([poison_row]),
            lambda: cfg_mod.compute_paired_comparison([poison_row], [poison_row], cfg_mod.TRACK2_AGG_SPECS, is_track2_uniform=True),
        ):
            with self.assertRaises(cfg_mod.ScoreboardIsolationError):
                fn_call()

        # Also block disguised row with lith_mode=1 even if lane lied
        sneaky_row = {
            "site_id": "S4", "arm_id": "SNEAKY_ARM", "block": "CP118C-T2-KFV072",
            "scoreboard_lane": cfg_mod.LANE_T2_9SITE_UNIFORM, "is_stratified": False, "lith_mode": 1,
        }
        with self.assertRaises(cfg_mod.ScoreboardIsolationError):
            cfg_mod.enforce_uniform_9site_scoreboard([sneaky_row])

    # ------------------------------------------------------------------
    # Test 06: 33 Cryptographic Pins & NB-1 Prebuilt/Fallback Check
    # ------------------------------------------------------------------
    def test_06_33_cryptographic_pins_and_nb1_prebuilt_fallback(self) -> None:
        pins = cfg_mod.verify_all_33_pins()
        self.assertTrue(pins["pass"])
        self.assertEqual(pins["total_verified_pins"], 33)
        self.assertEqual(pins["n_upstream_pins"], 12)
        self.assertEqual(pins["n_frozen_dem_pins"], 9)
        self.assertEqual(pins["n_cp118b_certified_pins"], 12)

        dy = cfg_mod.ensure_perm4a1_dylib(allow_build=False)
        self.assertEqual(dy["source_mode"], "VERIFIED_PREBUILT_READONLY")
        self.assertEqual(dy["dylib_sha256"], cfg_mod.PINNED_UPSTREAM_12["CP117C_R2_PERM4A1_DYLIB"]["sha256"])
        self.assertFalse(dy["dylib_rel_path"].startswith("/"))

        # Test NB-1 local BUILD_DIR fallback without compiling or touching real dirs
        with tempfile.TemporaryDirectory(prefix="cp118c_nb1_") as td:
            fake_build = Path(td) / "build"
            fake_build.mkdir()
            src_sha12 = cfg_mod.PINNED_UPSTREAM_12["PERM4A1_SOURCE_CPP"]["sha256"][:12]
            fake_lib = fake_build / f"libspace_lem_v2_fv_{src_sha12}{cfg_mod._lib_suffix()}"
            fake_lib.write_bytes(b"fake-prebuilt-placeholder")
            orig_pin = cfg_mod.PINNED_UPSTREAM_12["CP117C_R2_PERM4A1_DYLIB"]
            try:
                cfg_mod.PINNED_UPSTREAM_12["CP117C_R2_PERM4A1_DYLIB"] = dict(orig_pin, rel_path="nonexistent_missing_dir/lib.dylib")
                # Use allow_build=False -> should locate fake_lib in fake_build, failing only on rel_path outside REPO_ROOT unless patched
                with self.assertRaises(cfg_mod.GuardError):
                    cfg_mod.ensure_perm4a1_dylib(allow_build=False, build_dir=Path(td) / "empty_build")
            finally:
                cfg_mod.PINNED_UPSTREAM_12["CP117C_R2_PERM4A1_DYLIB"] = orig_pin

    # ------------------------------------------------------------------
    # Test 07: LP64 C++ ABI & Physics Invariants
    # ------------------------------------------------------------------
    def test_07_lp64_abi_and_cpp_physics_invariants(self) -> None:
        abi = cfg_mod.verify_perm4a1_abi()
        self.assertTrue(abi["pass"], f"ABI failure: {abi}")
        self.assertEqual(
            abi["sizes_bytes"],
            {"FV_SimConfig": 736, "FV_FVConfig": 40, "FV_SimDiagnostics": 128, "FV_FVDiagnostics": 96},
        )
        for k, ok in abi["checks"].items():
            self.assertTrue(ok, f"ABI/invariant failed: {k}")

    # ------------------------------------------------------------------
    # Test 08: Deterministic 3-Seed Pink-Noise ICs (0% B0)
    # ------------------------------------------------------------------
    def test_08_deterministic_3seed_pink_noise_ics(self) -> None:
        for seed_id, sd in cfg_mod.TRACK2_SEED_DEFS.items():
            z, info = cfg_mod.generate_pink_noise_ic(seed_id, nx=240, ny=240, dx=cfg_mod.DX_M)
            self.assertEqual(z.shape, (240, 240))
            self.assertEqual(info["sha256"], sd["verified_sha256_240"])
            self.assertEqual(info["n_modes"], sd["expected_modes_240"])
            self.assertEqual(float(np.max(np.abs(z[0, :]))), 0.0)
            self.assertEqual(float(np.max(np.abs(z[-1, :]))), 0.0)
            self.assertEqual(float(np.max(np.abs(z[:, 0]))), 0.0)
            self.assertEqual(float(np.max(np.abs(z[:, -1]))), 0.0)
            self.assertAlmostEqual(float(np.std(z[1:-1, 1:-1])), 0.75, places=10)

    # ------------------------------------------------------------------
    # Test 09: Exact 0.000e+00 Metric Parity vs CP117-C R2 & CP118-B R2
    # ------------------------------------------------------------------
    def test_09_exact_0p000_metric_parity_cp117c_and_cp118b(self) -> None:
        p3 = cfg_mod.PHASE3_DIR

        # 9A. CP117-C R2 Track 1 parity across DEV-3 (S1) + EVAL_RETEST_EXPOSED_6 (S2, S5)
        for sid in ("S1", "S2", "S5"):
            ref = self.cp117_base["track1_regime_p_perm4a1"][sid]
            fp = p3 / "v10_7_cp117c_r2_9site_benchmark_run" / "results" / "track1_npz" / f"t1_REGIME_P_{sid}_PERM_4A1_m1001.npz"
            with np.load(fp, allow_pickle=False) as d:
                eta = np.array(d["eta"], dtype=np.float64, copy=True)
            dummy_res = {
                "ok": True, "finite_ok": True, "ring_err_m": 0.0, "wall_s": ref["wall_s"],
                "diag": {"ok": 1, "cumulative_rel_mass_residual": 0.0, "max_H_final": 1.0, "total_diff_substeps": 100},
                "fv_diag": {"euler_chi": 1, "n_neg_L_edges": 0, "n_obtuse_outside": 0, "n_missed_pixels": 0, "area_rel_err": 0.0},
            }
            got = cfg_mod.evaluate_track1_run(eta, self.site_dems[sid], self.b0_by_site[sid], run_id=f"P_{sid}", solver_res=dummy_res)
            for mk in ("RMSE_m", "Delta_RMSE_vs_B0_m", "F1_50m", "Chamfer_m", "Dd_ratio", "W1_slope", "E_grid_iso_basin"):
                self.assertAlmostEqual(float(got[mk]), float(ref[mk]), places=10, msg=f"CP117 T1 parity {sid}.{mk}")

        # 9B. CP117-C R2 Track 2 parity across S2, S4, and shared S5/S6 (s_1)
        for sid in ("S2", "S4", "S5", "S6"):
            ref = self.cp117_base["track2_regime_p_perm4a1_seed"][(sid, "s_1")]
            dat = cfg_mod.load_cp117_track2_baseline_npz(sid, "s_1", inv_map=self.inv_map_117)
            base_cfg = cfg_mod.build_track2_regime_p_base_cfg(sid, self.entries)
            dummy_res = {
                "ok": True, "finite_ok": True, "ring_err_m": 0.0, "wall_s": ref["wall_s"],
                "diag": {"ok": 1, "cumulative_rel_mass_residual": 0.0, "max_H_final": 1.0, "total_diff_substeps": 100},
                "fv_diag": {"euler_chi": 1, "n_neg_L_edges": 0, "n_obtuse_outside": 0, "n_missed_pixels": 0, "area_rel_err": 0.0},
            }
            intr, zn, slp, _ = cfg_mod.compute_track2_intrinsic_metrics(
                dat["eta"], H=dat.get("H"), cfg=base_cfg, s_crit_eff=base_cfg["S_crit"],
                s_crit_base=base_cfg["S_crit"], solver_res=dummy_res,
            )
            got = cfg_mod.score_track2_against_site(
                intr, zn, slp, self.site_dems[sid], self.obs_dist_by_site[sid],
                run_id=f"P2_{sid}", block="CP118C-T2-KFV072", role="locked_retest",
                scoreboard_lane=cfg_mod.LANE_T2_9SITE_UNIFORM, is_stratified=False, lith_mode=0,
                seed_id="s_1", fv_mesh_seed=1001, shared_realization_id=sid,
            )
            for mk in ("W1_slope_sub", "W1_z_norm_sub", "R_sub1_m", "slope_q50", "slope_IQR", "E_grid_iso_full", "E_grid_iso_crop160"):
                self.assertAlmostEqual(float(got[mk]), float(ref[mk]), places=10, msg=f"CP117 T2 parity {sid}.{mk}")
            self.assertEqual(got["G5_n_passed_of_13_sub"], int(ref["G5_n_passed_of_13_sub"]))

        # 9C. All 5 certified CP118-B parity .npz files vs CP118-B CSVs
        for sid in cfg_mod.DEV_3_SITES:
            pin = cfg_mod.PINNED_CP118B_CERTIFIED_12[f"CP118B_PARITY_T1_{sid}"]
            ref = self.cp118b_base["track1_by_id"][f"T1_REGD_ULOW_{sid}"]
            with np.load(p3 / pin["rel_path"], allow_pickle=False) as d:
                eta = np.array(d["eta"], dtype=np.float64, copy=True)
            dummy_res = {
                "ok": True, "finite_ok": True, "ring_err_m": 0.0, "wall_s": ref["wall_s"],
                "diag": {"ok": 1, "cumulative_rel_mass_residual": 0.0, "max_H_final": 1.0, "total_diff_substeps": 100},
                "fv_diag": {"euler_chi": 1, "n_neg_L_edges": 0, "n_obtuse_outside": 0, "n_missed_pixels": 0, "area_rel_err": 0.0},
            }
            got = cfg_mod.evaluate_track1_run(eta, self.site_dems[sid], self.b0_by_site[sid], run_id=f"B1_{sid}", solver_res=dummy_res)
            for mk in ("RMSE_m", "Delta_RMSE_vs_B0_m", "F1_50m", "Chamfer_m", "Dd_ratio", "W1_slope", "E_grid_iso_basin"):
                self.assertAlmostEqual(float(got[mk]), float(ref[mk]), places=10, msg=f"CP118-B T1 parity {sid}.{mk}")

        for sid in ("S1", "S8"):
            pin = cfg_mod.PINNED_CP118B_CERTIFIED_12[f"CP118B_PARITY_T2_{sid}"]
            ref = self.cp118b_base["track2_by_id"][f"T2_REGD_KFV072_{sid}"]
            with np.load(p3 / pin["rel_path"], allow_pickle=False) as d:
                eta = np.array(d["eta"], dtype=np.float64, copy=True)
                h_a = np.array(d["H"], dtype=np.float64, copy=True)
            c_arm = self.runs_by_id[f"CP118C_T2_KFV072_{sid}_s_1"]["cfg"]
            dummy_res = {
                "ok": True, "finite_ok": True, "ring_err_m": 0.0, "wall_s": ref["wall_s"],
                "diag": {"ok": 1, "cumulative_rel_mass_residual": 0.0, "max_H_final": 1.0, "total_diff_substeps": 100},
                "fv_diag": {"euler_chi": 1, "n_neg_L_edges": 0, "n_obtuse_outside": 0, "n_missed_pixels": 0, "area_rel_err": 0.0},
            }
            intr, zn, slp, _ = cfg_mod.compute_track2_intrinsic_metrics(
                eta, H=h_a, cfg=c_arm, s_crit_eff=c_arm["S_crit"], s_crit_base=c_arm["S_crit"], solver_res=dummy_res,
            )
            got = cfg_mod.score_track2_against_site(
                intr, zn, slp, self.site_dems[sid], self.obs_dist_by_site[sid],
                run_id=f"B2_{sid}", block="CP118C-T2-KFV072", role="locked_retest",
                scoreboard_lane=cfg_mod.LANE_T2_9SITE_UNIFORM, is_stratified=False, lith_mode=0,
                seed_id="s_1", fv_mesh_seed=1001, shared_realization_id=sid,
            )
            for mk in ("W1_slope_sub", "W1_z_norm_sub", "R_sub1_m", "slope_q50", "slope_IQR", "E_grid_iso_full", "E_grid_iso_crop160"):
                self.assertAlmostEqual(float(got[mk]), float(ref[mk]), places=10, msg=f"CP118-B T2 parity {sid}.{mk}")

        # 9D. HB-2 local face_Sc guard parity on certified CP118-B T2_S4_LITH1_TIGHT (exact 151 local violations!)
        tight_fp = p3 / "v10_8_cp118_r2_dev3_diagnostics" / "results" / "track2_npz" / "T2_S4_LITH1_TIGHT.npz"
        tight_ref = self.cp118b_base["track2_by_id"]["T2_S4_LITH1_TIGHT"]
        with np.load(tight_fp, allow_pickle=False) as d:
            eta_t = np.array(d["eta"], dtype=np.float64, copy=True)
            h_t = np.array(d["H"], dtype=np.float64, copy=True)
        c_tight = cfg_mod.build_track2_regime_p_base_cfg("S4", self.entries)
        c_tight.update({
            "K_r": 1.80 * c_tight["K_r"], "K_s": 1.80 * (1.80 * c_tight["K_r"]),
            "D_hill": 0.50 * c_tight["D_hill"], "S_crit": 0.78,
            "lith_mode": 1, "lith_z_mid": 115.0 - 562.5, "lith_thick": 65.0, "lith_K_ratio": 0.15,
            "lith_trans_w": 15.0, "lith_log_blend": 1, "cliff_diff_enable": 1,
            "S_cliff": 1.20, "cliff_D_gamma": 0.40,
        })
        st_tight = cfg_mod.compute_local_face_steepness_stats(eta_t, h_t, c_tight)
        self.assertEqual(st_tight["n_4nb_gt_Sc_local"], int(tight_ref["n_4nb_gt_Sc_local"]))
        self.assertEqual(st_tight["n_4nb_gt_Sc_local"], 151)
        self.assertAlmostEqual(st_tight["max_s4_over_Sc_local"], float(tight_ref["max_s4_over_Sc_local"]), places=10)

    # ------------------------------------------------------------------
    # Test 10: Track 2 Metric Firewall & Media AST Audit
    # ------------------------------------------------------------------
    def test_10_track2_metric_firewall_and_media_ast_audit(self) -> None:
        for bad_k in ("RMSE_m", "F1_50m", "Chamfer_m", "pixel_resid", "SS_B0", "Delta_RMSE_vs_B0_m", "rmf1", "channel_f1", "f1_25m"):
            with self.assertRaises(cfg_mod.MetricFirewallError):
                cfg_mod.assert_track2_firewall({bad_k: 1.0})
            with self.assertRaises(cfg_mod.MetricFirewallError):
                cfg_mod.assert_track2_csv_columns(["site_id", bad_k])

        cfg_mod.assert_track2_csv_columns(cfg_mod.TRACK2_PER_SEED_CSV_COLS)
        cfg_mod.assert_track2_csv_columns(cfg_mod.TRACK2_SITE_SUMMARY_CSV_COLS)

        src_path = PKG_DIR / "cp118c_media_and_reporting.py"
        src = src_path.read_text(encoding="utf-8")
        lines = src.splitlines()
        tree = ast.parse(src)
        t2_funcs = {
            "render_track2_9site_3x3",
            "render_track2_site_3panel",
            "render_track2_9site_progression_trend",
            "render_s4_mild_strat_pivot_2x2",
            "render_s4_strat_progression_trend",
        }
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in t2_funcs:
                found.add(node.name)
                fn_src = "\n".join(lines[node.lineno - 1 : node.end_lineno])
                self.assertIsNone(
                    cfg_mod.FORBIDDEN_KEY_RE.search(fn_src),
                    f"Track 2 / S4 renderer {node.name} matched forbidden Track 1 token",
                )
        self.assertEqual(found, t2_funcs)

    # ------------------------------------------------------------------
    # Test 11: Exhaustive 3x8 MECE Truth Tables & H2_S4_MILD_PASS Gates
    # ------------------------------------------------------------------
    def test_11_exhaustive_3x8_mece_and_h2_s4_mild_pass_gates(self) -> None:
        tt = cfg_mod.verify_all_cp118c_mece_truth_tables()
        self.assertTrue(tt["pass"], f"MECE truth table failure: {tt}")

        # Track 1 MECE scenarios
        def _t1_rows(guard_ok: bool, d_rmse: float, f1_v: float, d_pct: float, e_iso: float) -> list[dict]:
            return [
                {
                    "site_id": s, "hard_guard_pass": guard_ok, "RMSE_m": 20.0,
                    "Delta_RMSE_vs_B0_m": d_rmse, "Delta_RMSE_pct": d_pct,
                    "F1_50m": f1_v, "F1_50m_B0": 0.40, "E_grid_iso_basin": e_iso, "Dd_ratio": 1.15,
                }
                for s in cfg_mod.ALL_9_SITES
            ]

        self.assertEqual(cfg_mod.evaluate_track1_9site_mece_verdict(_t1_rows(False, -5.0, 0.55, -10.0, 1.0))["verdict"], "T1_ABORT_GUARD_FAIL")
        self.assertEqual(cfg_mod.evaluate_track1_9site_mece_verdict(_t1_rows(True, -5.0, 0.55, -10.0, 1.0))["verdict"], "T1_PASS")
        self.assertEqual(cfg_mod.evaluate_track1_9site_mece_verdict(_t1_rows(True, -5.0, 0.55, 8.0, 1.0))["verdict"], "T1_MIXED")
        self.assertEqual(cfg_mod.evaluate_track1_9site_mece_verdict(_t1_rows(True, +2.0, 0.55, 2.0, 1.0))["verdict"], "T1_FAIL")

        # Track 2 9-site uniform-rock MECE scenarios
        def _t2_rows(guard_ok: bool, e_iso: float, w1s: float, w1z: float) -> list[dict]:
            return [
                {
                    "site_id": s, "scoreboard_lane": cfg_mod.LANE_T2_9SITE_UNIFORM,
                    "is_stratified": False, "lith_mode": 0, "hard_guard_pass": guard_ok,
                    "E_grid_iso_full": e_iso, "E_grid_iso_crop160": e_iso,
                    "W1_slope_sub": w1s, "W1_z_norm_sub": w1z,
                }
                for s in cfg_mod.ALL_9_SITES
            ]

        self.assertEqual(cfg_mod.evaluate_track2_9site_mece_verdict(_t2_rows(False, 1.0, 0.05, 0.05))["verdict"], "T2_ABORT_GUARD_FAIL")
        self.assertEqual(cfg_mod.evaluate_track2_9site_mece_verdict(_t2_rows(True, 1.0, 0.06, 0.06))["verdict"], "T2_ISOTROPY_AND_MORPH_PASS")
        self.assertEqual(cfg_mod.evaluate_track2_9site_mece_verdict(_t2_rows(True, 1.0, 0.14, 0.06))["verdict"], "T2_ISOTROPY_PASS_MORPH_GAP")
        self.assertEqual(cfg_mod.evaluate_track2_9site_mece_verdict(_t2_rows(True, 1.40, 0.06, 0.06))["verdict"], "T2_ISOTROPY_FAIL")

        # S4-STRAT-R2 H2_S4_MILD_PASS gate sensitivity
        cp117_s4 = self.cp117_base["track2_regime_p_perm4a1_seed"][("S4", "s_1")]

        def _s4_set(*, w1_a: float = 0.080, hi_a: float = 0.53, iqr_a: float = 0.14, rel_r_a: float = 0.12,
                    e_a: float = 1.05, w1_nc: float = 0.125, hf_nc: float = 1e-10, guard_a: bool = True) -> dict[str, dict]:
            base_ok = {
                "site_id": "S4", "hard_guard_pass": True, "W1_slope_sub": 0.115, "hypsometric_integral": 0.52,
                "slope_IQR": 0.12, "abs_rel_R_err_sub": 0.10, "E_grid_iso_full": 1.05, "E_grid_iso_crop160": 1.05,
                "max_hard_frac_final": 0.85,
            }
            return {
                "S4_LITH2_MILD40": {**base_ok, "hard_guard_pass": guard_a, "W1_slope_sub": w1_a, "hypsometric_integral": hi_a,
                                    "slope_IQR": iqr_a, "abs_rel_R_err_sub": rel_r_a, "E_grid_iso_full": e_a, "E_grid_iso_crop160": e_a},
                "S4_LITH2_MILD50": dict(base_ok),
                "S4_LITH1_MIDBENCH": dict(base_ok),
                "S4_MILD_NC_BURIED": {**base_ok, "W1_slope_sub": w1_nc, "max_hard_frac_final": hf_nc},
            }

        self.assertEqual(cfg_mod.evaluate_s4_strat_r2_verdict(_s4_set(), cp117_s4)["verdict"], "S4_STRAT_R2_MILD_PASS")
        # Mesa HI > 0.60 fails gate -> MILD_NULL
        self.assertEqual(cfg_mod.evaluate_s4_strat_r2_verdict(_s4_set(hi_a=0.66), cp117_s4)["verdict"], "S4_STRAT_R2_MILD_NULL")
        # Fails to beat buried null -> MILD_NULL
        self.assertEqual(cfg_mod.evaluate_s4_strat_r2_verdict(_s4_set(w1_a=0.085, w1_nc=0.080), cp117_s4)["verdict"], "S4_STRAT_R2_MILD_NULL")
        # Buried control exposed hard_frac >= 1e-8 -> CONTROL_FAIL
        self.assertEqual(cfg_mod.evaluate_s4_strat_r2_verdict(_s4_set(hf_nc=1e-4), cp117_s4)["verdict"], "S4_STRAT_R2_CONTROL_FAIL")
        # Guard fail -> ABORT_GUARD_FAIL
        self.assertEqual(cfg_mod.evaluate_s4_strat_r2_verdict(_s4_set(guard_a=False), cp117_s4)["verdict"], "S4_STRAT_R2_ABORT_GUARD_FAIL")

    # ------------------------------------------------------------------
    # Test 12: --mode dry-run Verification & Zero Side Effects
    # ------------------------------------------------------------------
    def test_12_dry_run_mode_budget_and_zero_side_effects(self) -> None:
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run(
            [sys.executable, "-B", str(PKG_DIR / "cp118c_config_and_runner.py"), "--mode", "dry-run", "--workers", "4"],
            capture_output=True, text=True, env=env, check=True,
        )
        dr = json.loads(proc.stdout)
        self.assertEqual(dr["solver_runs_executed"], 0)
        self.assertEqual(dr["pins_verified"], 33)
        self.assertTrue(dr["abi_verified"])
        self.assertTrue(dr["mece_3x8_verified"])
        self.assertTrue(all(dr["cp118b_dev3_cfg_hash_parity"].values()))
        self.assertEqual(dr["run_counts"]["total_unique_runs"], 37)
        self.assertTrue(dr["budget_projection"]["wall_within_cap"])
        self.assertTrue(dr["budget_projection"]["disk_within_cap"])
        self.assertEqual(dr["epistemic_stamp"], cfg_mod.EPISTEMIC_STAMP)
        self.assertNotIn("/" + "Users/", proc.stdout)
        self.assertNotIn("/" + "home/", proc.stdout)
        self.assertFalse(cfg_mod.RESULTS_DIR.exists())
        self.assertFalse(cfg_mod.BUILD_DIR.exists())

    # ------------------------------------------------------------------
    # Test 13: Full 24-PNG Mock Media, 0.0% Washout, V-2 & NB-2 Atomic
    # ------------------------------------------------------------------
    def test_13_full_24_png_mock_media_washout_v2_and_nb2_atomic(self) -> None:
        p3 = cfg_mod.PHASE3_DIR
        t1_rows_by_site: dict[str, dict] = {}
        t1_etas_by_site: dict[str, np.ndarray] = {}
        for sid in cfg_mod.ALL_9_SITES:
            fp = p3 / "v10_7_cp117c_r2_9site_benchmark_run" / "results" / "track1_npz" / f"t1_REGIME_P_{sid}_PERM_4A1_m1001.npz"
            with np.load(fp, allow_pickle=False) as d:
                t1_etas_by_site[sid] = np.array(d["eta"], dtype=np.float64, copy=True)
            row = dict(self.cp117_base["track1_regime_p_perm4a1"][sid])
            row["run_id"] = f"CP118C_T1_ULOW_{sid}"
            row["scoreboard_lane"] = cfg_mod.LANE_T1_9SITE
            t1_rows_by_site[sid] = row

        t1_agg = cfg_mod.compute_9site_aggregates(list(t1_rows_by_site.values()), cfg_mod.TRACK1_AGG_SPECS)
        t1_mece = cfg_mod.evaluate_track1_9site_mece_verdict(list(t1_rows_by_site.values()))
        t1_paired = cfg_mod.compute_paired_comparison(
            list(t1_rows_by_site.values()), list(self.cp117_base["track1_regime_p_perm4a1"].values()), cfg_mod.TRACK1_AGG_SPECS
        )

        # Load verified read-only CP117 s_1 Track 2 arrays for mock 9-site Track 2 media
        t2_s1_eta: dict[str, np.ndarray] = {}
        t2_s1_sub1: dict[str, np.ndarray] = {}
        t2_slopes: dict[str, list[np.ndarray]] = {}
        t2_cohorts: dict[str, dict] = {}
        cache_real: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
        for sid in cfg_mod.ALL_9_SITES:
            real_id = cfg_mod.SITE_TO_T2_REALIZATION[sid]
            if real_id not in cache_real:
                dat = cfg_mod.load_cp117_track2_baseline_npz(sid, "s_1", inv_map=self.inv_map_117)
                eta = dat["eta"]
                topo = cfg_mod.d8_topology(eta)
                em = cfg_mod.extract_emergent_closed_catchments(eta, topo)
                gy, gx = np.gradient(eta, cfg_mod.DX_M)
                slp = np.hypot(gx, gy)[em["union_mask"]] if em["n_emergent_ge2"] >= 1 else np.hypot(gx, gy)[1:-1, 1:-1].ravel()
                cache_real[real_id] = (eta, em["sub1_mask"], slp)
            eta, s1m, slp = cache_real[real_id]
            t2_s1_eta[sid] = eta
            t2_s1_sub1[sid] = s1m
            t2_slopes[sid] = [slp, slp, slp]
            c = dict(self.cp117_base["track2_regime_p_perm4a1_site"][sid])
            c["scoreboard_lane"] = cfg_mod.LANE_T2_9SITE_UNIFORM
            c["is_stratified"] = False
            c["lith_mode"] = 0
            t2_cohorts[sid] = c

        t2_agg = cfg_mod.compute_9site_aggregates(list(t2_cohorts.values()), cfg_mod.TRACK2_AGG_SPECS, is_track2_uniform=True)
        t2_mece = cfg_mod.evaluate_track2_9site_mece_verdict(list(t2_cohorts.values()))

        # Mock S4-STRAT-R2 from frozen S4 array
        s4_eta = t2_s1_eta["S4"]
        s4_slp = t2_slopes["S4"][0]
        s4_rows = {}
        for aid in cfg_mod.S4_PIVOT_ARM_IDS:
            r = dict(self.cp117_base["track2_regime_p_perm4a1_seed"][("S4", "s_1")])
            r.update({
                "run_id": aid, "arm_id": aid, "block": "S4-STRAT-R2",
                "scoreboard_lane": cfg_mod.LANE_S4_PIVOT_SEPARATED,
                "is_stratified": True, "lith_mode": 2, "hard_guard_pass": True,
                "n_4nb_gt_Sc_local": 0, "frac_4nb_gt_Sc_local_pct": 0.0, "max_s4_over_Sc_local": 0.85,
                "max_hard_frac_final": 1e-10 if aid == "S4_MILD_NC_BURIED" else 0.82,
                "status_badge": "ISO_PASS_MORPH_GAP",
            })
            s4_rows[aid] = r
        s4_eval = cfg_mod.evaluate_s4_strat_r2_verdict(s4_rows, self.cp117_base["track2_regime_p_perm4a1_seed"][("S4", "s_1")])

        with tempfile.TemporaryDirectory(prefix="cp118c_media_test_") as td:
            td_p = Path(td)
            mdir = td_p / "media"
            # Pre-create a 0o444 PNG to prove NB-2 atomic overwrite works cleanly
            pre_png = mdir / "bench9_cp118c_t1_3x3_PERM_4A1_T1_ULOW.png"
            pre_png.parent.mkdir(parents=True, exist_ok=True)
            pre_png.write_bytes(b"stale")
            os.chmod(pre_png, 0o444)

            rec = media_mod.render_all_cp118c_media(
                out_media_dir=mdir,
                site_dems=self.site_dems,
                obs_dist_by_site=self.obs_dist_by_site,
                b0_by_site=self.b0_by_site,
                cp117_t1_e0=self.cp117_base["track1_regime_p_e0"],
                cp117_t1_p4a1=self.cp117_base["track1_regime_p_perm4a1"],
                cp117_t2_e0_site=self.cp117_base["track2_regime_p_e0_site"],
                cp117_t2_p4a1_site=self.cp117_base["track2_regime_p_perm4a1_site"],
                cp117_t2_p4a1_seed=self.cp117_base["track2_regime_p_perm4a1_seed"],
                cp117_t2_slopes_by_site=t2_slopes,
                cp118b_t2_by_id=self.cp118b_base["track2_by_id"],
                t1_rows_by_site=t1_rows_by_site,
                t1_etas_by_site=t1_etas_by_site,
                t1_agg=t1_agg,
                t1_mece=t1_mece,
                t1_paired_vs_cp117_p4a1=t1_paired,
                t2_cohorts_by_site=t2_cohorts,
                t2_s1_eta_by_site=t2_s1_eta,
                t2_s1_sub1_mask_by_site=t2_s1_sub1,
                t2_seed_slopes_by_site=t2_slopes,
                t2_agg=t2_agg,
                t2_mece=t2_mece,
                s4_rows_by_id=s4_rows,
                s4_etas_by_id={aid: s4_eta for aid in cfg_mod.S4_PIVOT_ARM_IDS},
                s4_slopes_by_id={aid: s4_slp for aid in cfg_mod.S4_PIVOT_ARM_IDS},
                s4_eval=s4_eval,
                rel_base=td_p,
            )

            self.assertEqual(rec["n_track1_pngs"], 11)
            self.assertEqual(rec["n_track2_9site_pngs"], 11)
            self.assertEqual(rec["n_s4_pivot_pngs"], 2)
            self.assertEqual(rec["n_total_pngs"], 24)

            # Zero .tmp leftovers anywhere
            self.assertEqual(list(mdir.rglob(".tmp_*")), [])
            # Verify every PNG magic header, repo-rel path, epistemic stamp, 0.0% washout & V-2 zero-overlap
            for sec_name in ("track1", "track2_9site", "s4_pivot"):
                for k, info in rec[sec_name].items():
                    fp = td_p / info["rel_path"]
                    self.assertTrue(fp.is_file(), f"Missing PNG {k}")
                    self.assertFalse(info["rel_path"].startswith("/"))
                    self.assertEqual(fp.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
                    if sec_name in ("track1", "track2_9site"):
                        self.assertEqual(info["epistemic_stamp"], cfg_mod.EPISTEMIC_STAMP)

            # 0.0% washout on Track 2 3x3, all 9 Track 2 site plates, and S4 2x2
            t2_3x3 = rec["track2_9site"]["bench9_cp118c_t2_3x3_PERM_4A1_T2_KFV072.png"]
            self.assertEqual(t2_3x3["max_clipped_frac_M_BASIN"], 0.0)
            self.assertEqual(t2_3x3["max_clipped_frac_M_SUB_MATCH"], 0.0)
            for sid in cfg_mod.ALL_9_SITES:
                pinfo = rec["track2_9site"][f"track2_kfv072_sites/bench9_cp118c_t2_site_{sid}_T2_KFV072.png"]
                self.assertEqual(pinfo["clipped_frac_M_BASIN"], 0.0)
                self.assertEqual(pinfo["clipped_frac_M_SUB_MATCH"], 0.0)
                self.assertEqual(pinfo["callout_overlap_points"], 0, f"V-2 callout overlap on {sid}: {pinfo}")
                self.assertEqual(pinfo["legend_overlap_points"], 0, f"V-2 legend overlap on {sid}: {pinfo}")

            s4_2x2 = rec["s4_pivot"]["cp118c_t2_s4_mild_strat_pivot_2x2.png"]
            self.assertEqual(s4_2x2["clipped_frac_M_BASIN"], 0.0)
            self.assertEqual(s4_2x2["clipped_frac_M_SUB_MATCH"], 0.0)
            self.assertEqual(s4_2x2["max_callout_overlap_points"], 0, f"V-2 callout overlap on S4 2x2: {s4_2x2}")
            self.assertEqual(s4_2x2["max_legend_overlap_points"], 0, f"V-2 legend overlap on S4 2x2: {s4_2x2}")

    # ------------------------------------------------------------------
    # Test 14: HB-1 Wave Isolation + Full 37-Run Finalize w/ Aborts & Bit-Parity
    # ------------------------------------------------------------------
    def test_14_hb1_wave_isolation_and_full_37run_finalize_with_aborts_and_parity(self) -> None:
        p3 = cfg_mod.PHASE3_DIR

        # 14A. Wave executor isolates unhandled exceptions & solver ok=False and writes failure receipts
        with tempfile.TemporaryDirectory(prefix="cp118c_wave_iso_") as td:
            td_p = Path(td)
            s4_runs = [r for r in self.runs if r["wave"] == "wave1b-s4-pivot"]

            def _mock_worker(job: dict) -> dict:
                rid = job["run"]["run_id"]
                if rid == "S4_LITH2_MILD40":
                    raise RuntimeError("injected_worker_crash")
                if rid == "S4_LITH2_MILD50":
                    rec = cfg_mod._make_failure_receipt(job["run"], "injected_rc_minus_1")
                    cfg_mod._atomic_write_text(Path(job["meta_path"]), cfg_mod.dumps_strict(rec))
                    return rec
                rec = cfg_mod._make_failure_receipt(job["run"], "mock_ok_stub")
                rec["ok"] = True
                rec["error"] = None
                cfg_mod._atomic_write_text(Path(job["meta_path"]), cfg_mod.dumps_strict(rec))
                return rec

            wsum = cfg_mod._execute_wave_runs(
                "wave1b-s4-pivot", workers=1, results_dir=td_p / "results",
                rel_base=td_p, worker_fn=_mock_worker, runs_override=s4_runs,
            )
            self.assertEqual(wsum["n_total"], 4)
            self.assertEqual(wsum["n_ok"], 2)
            self.assertEqual(wsum["n_failed"], 2)
            self.assertEqual(wsum["failed_run_ids"], ["S4_LITH2_MILD40", "S4_LITH2_MILD50"])
            for aid in ("S4_LITH2_MILD40", "S4_LITH2_MILD50"):
                m = cfg_mod.strict_json_load(td_p / "results" / "s4_pivot_meta" / f"{aid}.json")
                self.assertFalse(m["ok"])
                self.assertEqual(m["status_badge"], "GUARD_FAIL")

        # 14B. Full 37-run run_finalize() with real CP118-B parity .npz + 3 injected aborts (S3, S7 s_2, S4_LITH2_MILD50)
        with tempfile.TemporaryDirectory(prefix="cp118c_fin_test_") as td:
            td_p = Path(td)
            rdir = td_p / "results"
            ok_diag = {"ok": 1, "cumulative_rel_mass_residual": 0.0, "max_step_rel_mass_residual": 0.0,
                       "mean_H_final": 0.4, "max_H_final": 1.2, "total_diff_substeps": 200, "total_rock_eroded_m3": 1.0e8}
            ok_fdiag = {"euler_chi": 1, "n_neg_L_edges": 0, "n_obtuse_outside": 0, "n_missed_pixels": 0, "area_rel_err": 0.0}

            for r in self.runs:
                rid = r["run_id"]
                npz_sub, meta_sub = cfg_mod._run_subdir_pair(r)
                npz_fp = rdir / npz_sub / f"{rid}.npz"
                meta_fp = rdir / meta_sub / f"{rid}.json"

                if rid in ("CP118C_T1_ULOW_S3", "CP118C_T2_KFV072_S7_s_2", "S4_LITH2_MILD50"):
                    rec = cfg_mod._make_failure_receipt(r, f"injected_abort_{rid}")
                    cfg_mod._atomic_write_text(meta_fp, cfg_mod.dumps_strict(rec))
                    continue

                if r["block"] == "CP118C-T1-ULOW":
                    sid = r["site_id"]
                    if sid in cfg_mod.DEV_3_SITES:
                        src_fp = p3 / cfg_mod.PINNED_CP118B_CERTIFIED_12[f"CP118B_PARITY_T1_{sid}"]["rel_path"]
                    else:
                        src_fp = p3 / "v10_7_cp117c_r2_9site_benchmark_run" / "results" / "track1_npz" / f"t1_REGIME_P_{sid}_PERM_4A1_m1001.npz"
                    npz_fp.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_fp, npz_fp)
                elif r["block"] == "CP118C-T2-KFV072":
                    real_id = r["realization_id"]
                    seed_id = str(r["seed_id"])
                    if seed_id == "s_1" and real_id in ("S1", "S8"):
                        src_fp = p3 / cfg_mod.PINNED_CP118B_CERTIFIED_12[f"CP118B_PARITY_T2_{real_id}"]["rel_path"]
                        npz_fp.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_fp, npz_fp)
                    else:
                        dat = cfg_mod.load_cp117_track2_baseline_npz(r["scored_sites"][0], "s_1", inv_map=self.inv_map_117)
                        cfg_mod._save_t2_npz(npz_fp, dat["eta"], dat.get("H", np.zeros_like(dat["eta"])))
                else:
                    dat = cfg_mod.load_cp117_track2_baseline_npz("S4", "s_1", inv_map=self.inv_map_117)
                    cfg_mod._save_t2_npz(npz_fp, dat["eta"], dat.get("H", np.zeros_like(dat["eta"])))

                meta = {
                    "run_id": rid, "arm_id": r["arm_id"], "display_label": r["display_label"],
                    "wave": r["wave"], "track": r["track"], "block": r["block"],
                    "scoreboard_lane": r["scoreboard_lane"], "realization_id": r["realization_id"],
                    "site_id": r["site_id"], "scored_sites": list(r["scored_sites"]),
                    "seed_id": r["seed_id"], "fv_mesh_seed": r["fv_mesh_seed"],
                    "role": r["role"], "is_stratified": r["is_stratified"],
                    "s_crit_eff": r["s_crit_eff"], "s_crit_base": r["cfg"]["S_crit"],
                    "cfg_hash": r["cfg_hash"], "ic_sha256": "0" * 64,
                    "npz_schema": "float64_eta_only" if r["track"] == "TRACK1_B9_DEM_RECON" else "float64_eta_H",
                    "npz_rel_path": cfg_mod.to_repo_rel_path(npz_fp, rel_base=td_p),
                    "npz_bytes": npz_fp.stat().st_size, "npz_sha256": cfg_mod.sha256_file(npz_fp),
                    "ok": True, "error": None, "timeout": False, "rc": 0, "exitcode": 0,
                    "finite_ok": True, "ring_err_m": 0.0, "eta_RH_err_m": 0.0, "wall_s": 1.0,
                    "diag": ok_diag, "fv_diag": ok_fdiag,
                }
                cfg_mod._atomic_write_text(meta_fp, cfg_mod.dumps_strict(meta))

            master = cfg_mod.run_finalize(freeze_0444=False, results_dir=rdir, rel_base=td_p)

            self.assertTrue(master["dev3_cp118b_bit_parity_gate"]["pass"])
            self.assertEqual(master["track1_9site_verdict"], "T1_ABORT_GUARD_FAIL")
            self.assertEqual(master["track2_9site_uniform_rock_verdict"], "T2_ABORT_GUARD_FAIL")
            self.assertEqual(master["s4_dev3_strat_pivot_separated"]["verdict"], "S4_STRAT_R2_ABORT_GUARD_FAIL")
            self.assertEqual(master["n_media_pngs"], 24)
            self.assertLessEqual(master["results_bytes_excluding_master"], cfg_mod.RESULTS_DISK_CAP_BYTES)
            self.assertEqual(master["epistemic_stamp"], cfg_mod.EPISTEMIC_STAMP)

            # Verify strict scoreboard CSV separation & zero home paths in all JSONs
            with open(rdir / "cp118c_track2_9site_per_seed_metrics.csv", "r", encoding="utf-8") as f:
                t2_csv_rows = list(csv.DictReader(f))
            self.assertEqual(len(t2_csv_rows), 27)
            for row in t2_csv_rows:
                self.assertEqual(row["scoreboard_lane"], cfg_mod.LANE_T2_9SITE_UNIFORM)
                self.assertEqual(row["lith_mode"], "0")
                self.assertEqual(row["is_stratified"], "False")

            with open(rdir / "cp118c_s4_strat_pivot_metrics.csv", "r", encoding="utf-8") as f:
                s4_csv_rows = list(csv.DictReader(f))
            self.assertEqual(len(s4_csv_rows), 4)
            for row in s4_csv_rows:
                self.assertEqual(row["site_id"], "S4")
                self.assertEqual(row["scoreboard_lane"], cfg_mod.LANE_S4_PIVOT_SEPARATED)

            for jfp in rdir.rglob("*.json"):
                txt = jfp.read_text(encoding="utf-8")
                self.assertNotIn("/" + "Users/", txt, f"Absolute path leak in {jfp.name}")
                self.assertNotIn("/" + "home/", txt, f"Absolute path leak in {jfp.name}")

    # ------------------------------------------------------------------
    # Test 15: Public-Export Hygiene Scan Across ALL CP118-C Files
    # ------------------------------------------------------------------
    def test_15_public_export_hygiene_scan_all_package_files(self) -> None:
        user_tok = getpass.getuser()
        home_re = re.compile(r"/" + r"Users/|/" + r"home/")
        uuid_re = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)
        priv_re = re.compile(
            "("
            + "|".join([
                "Senti" + "nel_",
                "app" + r"le\s+sili" + "con",
                "app" + r"le\s+m" + r"\d",
                "p-cor" + "es",
                "e-cor" + "es",
                "app" + r"le\s+cla" + "ng",
                r"\bmac" + r"OS\b",
            ])
            + ")",
            re.IGNORECASE,
        )
        # Construct legacy & epistemic forbidden tokens dynamically so this test stays clean
        legacy_tokens = (
            "sea" + "led",
            "case" + "_f",
            "case" + "-f",
            "rou" + "nd5",
            "round" + "_5",
            "40" + "m",
            "not" + "ch",
            "bli" + "nd",
            "hold" + "out-6",
            "hold" + "out_6",
            "unseen " + "hold" + "out",
        )
        legacy_re = re.compile("|".join(re.escape(t) for t in legacy_tokens), re.IGNORECASE)
        net_mods = {"urllib", "requests", "http", "socket", "ftplib", "ssl", "httpx", "aiohttp"}

        files = sorted(
            p for p in PKG_DIR.rglob("*")
            if p.is_file() and p.suffix.lower() in (".py", ".md", ".json")
        )
        self.assertGreaterEqual(len(files), 4)

        for fp in files:
            txt = fp.read_text(encoding="utf-8")
            self.assertIsNone(home_re.search(txt), f"Home path leak in {fp.name}")
            if len(user_tok) >= 4:
                self.assertNotIn(user_tok, txt, f"Username leak in {fp.name}")
            self.assertIsNone(uuid_re.search(txt), f"UUID leak in {fp.name}")
            self.assertIsNone(priv_re.search(txt), f"Private/marketing string leak in {fp.name}")
            m_leg = legacy_re.search(txt)
            self.assertIsNone(m_leg, f"Forbidden/legacy token {m_leg.group(0) if m_leg else ''} in {fp.name}")

            if fp.suffix == ".py":
                tree = ast.parse(txt)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for al in node.names:
                            top = al.name.split(".")[0]
                            self.assertNotIn(top, net_mods, f"Network import {top} in {fp.name}")
                            if top.startswith("cp11"):
                                self.assertTrue(top.startswith("cp118c_"), f"Cross-package import {top} in {fp.name}")
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        top = node.module.split(".")[0]
                        self.assertNotIn(top, net_mods, f"Network import {top} in {fp.name}")
                        if top.startswith("cp11"):
                            self.assertTrue(top.startswith("cp118c_"), f"Cross-package import {top} in {fp.name}")

    # ------------------------------------------------------------------
    # Test 16: Post-Test Immutability & Zero Residual Artifacts
    # ------------------------------------------------------------------
    def test_16_post_test_immutability_and_zero_artifacts(self) -> None:
        self.assertTrue(cfg_mod.verify_all_33_pins()["pass"])
        self.assertFalse(cfg_mod.RESULTS_DIR.exists(), "results/ must not exist during readiness")
        self.assertFalse(cfg_mod.BUILD_DIR.exists(), "build/ must not exist during readiness")
        self.assertEqual(list(PKG_DIR.rglob("__pycache__")), [])
        self.assertEqual(list(PKG_DIR.rglob("*.pyc")), [])
        tmp_leftovers = [p.name for p in Path(tempfile.gettempdir()).glob("*cp118c*")]
        self.assertEqual(tmp_leftovers, [], f"Temp leftovers found: {tmp_leftovers}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
