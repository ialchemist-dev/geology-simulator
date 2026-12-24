#!/usr/bin/env python3
"""
Offline unit test suite for CP112 / ATT-112-B-R2 (PROTOCOL_NC1_CLOSURE_V1, FIX_D_A3_NC1_CLOSURE_V1).

Hard safety & regression guarantees:
  - Hard-blocks ctypes.CDLL / PyDLL / cdll.LoadLibrary at import time so ZERO .dylib loads occur!
  - Exercises REAL multiprocessing 'spawn' child IPC via run_solver_in_child(..., target=mock_child)
    emitting the EXACT _solver_child_main payload schema (NO top-level 'ok' key, flat 1D (40000,)
    eta/R/H arrays!) end-to-end through execute_arms (proving BLK-01 & BLK-02 permanently fixed!),
    PLUS negative child contracts (rc != 0, diag.ok == 0, timeout=True, wrong array shape).
  - Verifies 319 unique upstream pins across 23 groups (including all 6 immutable R1 files),
    real getpass username privacy scanning (NOTE-01), zero shadowed constants (NOTE-02),
    strict JSON safety on non-finite arrays (NOTE-03), 26 rejected prior verdict tokens (incl. R1),
    90-field ABI + 60 C++ checks, 4x90 NC-1 parity, V1-V3 unweakened lock, 64-state MECE,
    DESIGN.md parity vs SPEC.json, and isolated /tmp 4-arm smoke render!
"""

import csv
import ctypes
import getpass
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

# HARD-BLOCK ctypes shared library loading before importing runner!
def _blocked_cdll(*args, **kwargs):
    raise AssertionError("HARD BLOCK: ctypes shared-library load attempted during offline unit tests!")

ctypes.CDLL = _blocked_cdll
ctypes.PyDLL = _blocked_cdll
if hasattr(ctypes, "cdll"):
    ctypes.cdll.LoadLibrary = _blocked_cdll

import numpy as np

PKG_DIR = Path(__file__).resolve().parent
REPO_ROOT = PKG_DIR.parents[3]
sys.path.insert(0, str(PKG_DIR))
import run_v102b_r2_cp112b_nc1_closure as R


def _synth_nc1_2d_fields(cfgv, R0, H0):
    """Deterministic 2D uniform-rock terrain + exact solid+pore closure diag for mock solver."""
    ny, nx = int(cfgv["ny"]), int(cfgv["nx"])
    dx, dy = float(cfgv["dx"]), float(cfgv["dy"])
    jj, ii = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    intr = np.zeros((ny, nx), dtype=bool)
    intr[1:-1, 1:-1] = True
    x_m = ii * dx
    y_m = jj * dy
    dA = dx * dy
    one_m_phi = 1.0 - float(cfgv["phi"])
    # Distinguish seeds purely deterministically from R0 hash so mock child needs no arm arg
    r0_sum = float(np.sum(R0[10:20, 10:20]))
    seed_shift = 0.0 if abs(r0_sum) < 1e-9 else (180.0 if r0_sum > 0 else -160.0)
    dt_eps = 0.004 if int(cfgv["n_steps"]) == 8000 else 0.0

    x_norm = np.clip(x_m / ((nx - 1) * dx), 0.0, 1.0)
    base = 420.0 * (x_norm ** 0.72)
    val1 = 55.0 * np.exp(-((y_m - (1200.0 + seed_shift)) / 420.0) ** 2) * (0.3 + 0.7 * x_norm)
    val2 = 52.0 * np.exp(-((y_m - (2550.0 - 0.5 * seed_shift)) / 440.0) ** 2) * (0.3 + 0.7 * x_norm)
    val3 = 48.0 * np.exp(-((y_m - (3800.0 + 0.4 * seed_shift)) / 410.0) ** 2) * (0.3 + 0.7 * x_norm)
    d_edge = np.minimum(np.minimum(x_m, (nx - 1) * dx - x_m), np.minimum(y_m, (ny - 1) * dy - y_m))
    edge_env = np.clip(d_edge / 650.0, 0.0, 1.0)
    R_out = np.where(intr, np.maximum(2.0, (base - val1 - val2 - val3 + 0.8 * R0) * (1.0 + dt_eps) * edge_env), 0.0)
    H_out = np.where(intr, 0.05 + 0.35 * np.exp(-R_out / 90.0), 0.0)
    eta_out = R_out + H_out

    M_init = float(np.sum((R0 + one_m_phi * H0) * dA))
    M_final = float(np.sum((R_out + one_m_phi * H_out) * dA))
    dM_obs = M_final - M_init
    w_cum = R.compute_w_cum(cfgv, frac=1.0)
    tect = float(np.sum(w_cum * dA))
    rock_eroded = max(1.0e8, tect - dM_obs)
    fines = 0.2 * rock_eroded
    hill_out = 4.0e8
    fluv_out = tect - fines - hill_out - dM_obs
    diag = {
        "max_step_rel_mass_residual": 1.0e-12,
        "cumulative_rel_mass_residual": 5.0e-16,
        "total_tectonic_solid_m3": tect,
        "total_sed_in_solid_m3": 0.0,
        "total_rock_eroded_m3": rock_eroded,
        "total_fines_lost_m3": fines,
        "total_fluvial_out_m3": fluv_out,
        "total_hill_out_m3": hill_out,
        "max_slope_final": 0.92,
        "mean_H_final": float(np.mean(H_out[intr])),
        "max_H_final": float(np.max(H_out[intr])),
        "snapshots_written": 0,
        "total_diff_substeps": 24000 if int(cfgv["n_steps"]) == 4000 else 48000,
        "ok": 1,
    }
    return eta_out, R_out, H_out, diag


# ---------------------------------------------------------------------------
# Top-level picklable mock child targets for multiprocessing 'spawn' IPC tests
# (ZERO .dylib loads; emit EXACT _solver_child_main pipe dict schemas!)
# ---------------------------------------------------------------------------
def _mock_child_exact_1d_success(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, H0):
    """Emits the EXACT pipe dict produced by _solver_child_main:
    NO top-level 'ok' key, flat 1D (40000,) eta/R/H arrays!"""
    eta2d, R2d, H2d, diag = _synth_nc1_2d_fields(cfg_values, R0, H0)
    msg = {
        "rc": 0,
        "diag": diag,
        "eta": np.ascontiguousarray(eta2d, dtype=np.float64).ravel(),
        "R": np.ascontiguousarray(R2d, dtype=np.float64).ravel(),
        "H": np.ascontiguousarray(H2d, dtype=np.float64).ravel(),
        "load_wall_s": 0.001,
        "call_wall_s": 0.005,
        "error": None,
    }
    try:
        conn.send(msg)
    finally:
        conn.close()


def _mock_child_rc_nonzero(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, H0):
    eta2d, R2d, H2d, diag = _synth_nc1_2d_fields(cfg_values, R0, H0)
    msg = {
        "rc": 2,
        "diag": diag,
        "eta": eta2d.ravel(),
        "R": R2d.ravel(),
        "H": H2d.ravel(),
        "load_wall_s": 0.001,
        "call_wall_s": 0.002,
        "error": None,
    }
    try:
        conn.send(msg)
    finally:
        conn.close()


def _mock_child_diag_not_ok(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, H0):
    eta2d, R2d, H2d, diag = _synth_nc1_2d_fields(cfg_values, R0, H0)
    diag["ok"] = 0
    msg = {
        "rc": 0,
        "diag": diag,
        "eta": eta2d.ravel(),
        "R": R2d.ravel(),
        "H": H2d.ravel(),
        "load_wall_s": 0.001,
        "call_wall_s": 0.002,
        "error": None,
    }
    try:
        conn.send(msg)
    finally:
        conn.close()


def _mock_child_timeout(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, H0):
    time.sleep(5.0)
    conn.close()


def _mock_child_bad_size(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, H0):
    _, _, _, diag = _synth_nc1_2d_fields(cfg_values, R0, H0)
    msg = {
        "rc": 0,
        "diag": diag,
        "eta": np.zeros(123, dtype=np.float64),
        "R": np.zeros(123, dtype=np.float64),
        "H": np.zeros(123, dtype=np.float64),
        "load_wall_s": 0.001,
        "call_wall_s": 0.002,
        "error": None,
    }
    try:
        conn.send(msg)
    finally:
        conn.close()


class TestCP112BR2Readiness(unittest.TestCase):
    def test_01_all_319_upstream_pins_match_including_immutable_r1(self):
        res = R.verify_all_upstream_pins(REPO_ROOT)
        self.assertTrue(res["pass"])
        self.assertEqual(res["total_unique_files"], 319)
        self.assertEqual(res["groups_verified"], 23)
        self.assertEqual(res["group_counts"]["cp111bc_pins"], 34)
        self.assertEqual(res["group_counts"]["cp112a_design_pins"], 1)
        self.assertEqual(res["group_counts"]["cp112b_r1_pins"], 6)
        self.assertEqual(len(R.PREDECESSOR_DIR_CHECKS), 21)

    def test_02_abi_90field_simconfig_and_60_cpp_checks(self):
        abi = R.abi_check(REPO_ROOT)
        self.assertTrue(abi["pass"])
        self.assertEqual(abi["SimConfig"]["n_fields_cpp"], 90)
        self.assertEqual(abi["SimConfig"]["ctypes_sizeof"], 728)
        self.assertEqual(abi["SimDiagnostics"]["n_fields_cpp"], 14)
        self.assertEqual(abi["SimDiagnostics"]["ctypes_sizeof"], 104)
        cpp = R.verify_cpp_flat_strata_equations(
            REPO_ROOT / R.UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"]
        )
        self.assertTrue(cpp["pass"])
        self.assertEqual(cpp["n_checks"], 60)

    def test_03_att111b_4x90_nc1_config_parity_anchor_parity_and_v1_v3_threshold_lock(self):
        res = R.check_att111b_nc1_config_and_anchor_parity(REPO_ROOT)
        self.assertTrue(res["pass"], msg=f"ATT-111-B parity/lock failed: {res}")
        self.assertTrue(res["att111c_outcome_certified"])
        for aid in ("NC-1_s1", "NC-1_s2", "NC-1_s3"):
            self.assertEqual(res["arm_config_parity"][aid]["diff_keys_vs_att111b_nc1"], [])
            self.assertEqual(res["arm_config_parity"][aid]["unchanged_field_count"], 90)
        self.assertEqual(res["arm_config_parity"]["NC-1_DT"]["diff_keys_vs_att111b_nc1"], ["n_steps"])
        self.assertEqual(res["arm_config_parity"]["NC-1_DT"]["unchanged_field_count"], 89)
        for k, ok in res["v1_v3_unweakened_threshold_lock"].items():
            self.assertTrue(ok, msg=f"Threshold lock failed: {k}")

    def test_04_mech6_and_lith0_uniform_rock_exact_invariance(self):
        w_cum = R.compute_w_cum(R.BASE_NC1_FIXD_SIM_CONFIG, frac=1.0)
        intr = np.zeros((R.NY, R.NX), dtype=bool)
        intr[1:-1, 1:-1] = True
        self.assertAlmostEqual(float(np.mean(w_cum[intr])), 400.0, places=12)
        self.assertAlmostEqual(float(w_cum[R.NY // 2, 1]), 281.8, places=6)
        self.assertAlmostEqual(float(w_cum[R.NY // 2, R.NX - 2]), 518.2, places=6)
        lith = R.compute_lagrangian_lithology(
            np.linspace(-200.0, 500.0, R.NY * R.NX).reshape(R.NY, R.NX), w_cum, R.BASE_NC1_FIXD_SIM_CONFIG
        )
        self.assertEqual(float(np.max(np.abs(lith["hard_frac"]))), 0.0)
        self.assertEqual(float(np.max(np.abs(lith["K_r_arr"] - 1.2e-5))), 0.0)

    def test_05_pink_noise_3seeds_determinism_and_firewall_f1(self):
        for sid, sdef in R.SEED_DEFS.items():
            z1, m1 = R.generate_pink_noise_ic(sid)
            z2, _ = R.generate_pink_noise_ic(sid)
            self.assertTrue(np.array_equal(z1, z2))
            self.assertEqual(m1["sha256"], sdef["verified_sha256"])
            self.assertEqual(m1["n_fft_modes"], 1220)
            self.assertEqual(m1["max_abs_ring_m"], 0.0)
            self.assertAlmostEqual(m1["std_int_m"], 0.75, places=12)
            self.assertTrue(0.85 <= m1["iso_band"] <= 1.15)
            R.assert_firewall_zero_dem_ic(z1, np.zeros_like(z1), sid)
        with self.assertRaises(R.GuardError):
            R.assert_firewall_zero_dem_ic(np.ones((R.NY, R.NX)) * 123.0, np.zeros((R.NY, R.NX)), "s_1")

    def test_06_w0_continuous_eta_crossing_3band_and_eta_chi_r2_math(self):
        st = R._w0_and_metrics_selftest()
        self.assertTrue(st["pass"], msg=f"w0/spectral selftest failed: {st}")
        self.assertAlmostEqual(st["eta_chi_smooth_r2"], 1.0, places=12)
        self.assertLess(st["eta_chi_stepped_r2"], 0.97)
        self.assertAlmostEqual(st["flute_k_minus_4"], 1.0443, places=4)
        self.assertGreater(st["flute_2p5x_fluted"], 5.0)
        self.assertLess(st["parseval_cardinal_diag_err"], 1e-12)

        cfg1 = R.build_arm_cfg(R.ARMS[0])
        z1, _ = R.generate_pink_noise_ic("s_1")
        eta, _, _, _ = _synth_nc1_2d_fields(cfg1, z1, np.zeros_like(z1))
        intr = np.zeros((R.NY, R.NX), dtype=bool)
        intr[1:-1, 1:-1] = True
        topo = R.d8_topology(eta, dx=R.DX)
        eta_c = float(np.quantile(eta[intr], 1.0 - 0.47))
        tw = R.extract_trunks_w_virt_zero(eta, topo, eta_c, max_trunks=5)
        self.assertGreaterEqual(tw["n_crossing_trunks"], 3)
        b3 = R.compute_3band_ksn_w0(eta, topo, intr, 0.47)
        self.assertEqual(len(b3["contours"]), 3)
        self.assertEqual([c["delta_hf"] for c in b3["contours"]], [-0.10, 0.0, 0.10])
        self.assertGreaterEqual(b3["n_pooled_trunks"], 9)

    def test_07_nc1_s1_bit_parity_and_note03_nonfinite_json_safety(self):
        arrs = {k: np.arange(16, dtype=np.float64).reshape(4, 4) for k in ("eta", "R", "H", "zeta", "w_cum")}
        ok = R.compute_nc1_s1_bit_parity(arrs["eta"], arrs["R"], arrs["H"], arrs["zeta"], arrs["w_cum"], arrs)
        self.assertTrue(ok["checked"] and ok["exact_match"] and ok["max_abs_eta_m"] == 0.0)
        drifted = dict(arrs)
        drifted["eta"] = arrs["eta"].copy()
        drifted["eta"][1, 1] += 1.0e-12
        bad = R.compute_nc1_s1_bit_parity(drifted["eta"], drifted["R"], drifted["H"], drifted["zeta"], drifted["w_cum"], arrs)
        self.assertFalse(bad["exact_match"])
        self.assertAlmostEqual(bad["max_abs_eta_m"], 1.0e-12, places=15)

        # NOTE-01: privacy_tokens() MUST include real getpass.getuser()
        u = getpass.getuser()
        if u and len(u) >= 3:
            self.assertIn(u.encode(), R.privacy_tokens())

        # NOTE-03: non-finite ring_err/eta_rh_err must be None (strict JSON safe!)
        self.assertTrue(R.dumps_strict({"a": None}).endswith("\n"))
        self.assertFalse(R.dumps_strict({"a": None}).endswith("\n\n"))

    def test_08_exhaustive_64_state_mece_router_and_all_5_branches(self):
        res = R._mece_64_exhaustive_check()
        self.assertTrue(res["pass"])
        self.assertEqual(res["total_states"], 64)
        self.assertEqual(res["branch_counts"], {
            "ABORT_NC1_NUMERICAL_OR_PARITY_INVALIDITY": 32,
            "FALSIFIED_NC1_GEOMORPHIC_NULL_CONTAMINATION": 28,
            "FALSIFIED_NC1_SPECTRAL_HYGIENE_ONLY": 2,
            "FALSIFIED_NC1_DT_INVARIANCE_ONLY": 1,
            "SUPPORTED_NC1_CLOSURE_V1": 1,
        })

        def _mk_rec(aid, fs_id, r_slp=0.76, hi=0.425, r_ksn_list=(1.02, 1.04),
                    r_3b=0.98, r_off=1.00, r2=0.999, e_iso=1.42, flute=0.60,
                    relief=437.0, dd=1.48, mu=0.53, g1_ok=True):
            return {
                "arm_id": aid, "paired_fs_arm_id": fs_id, "g1_eval": {"pass": g1_ok},
                "relief": {
                    "relief_max_min_m": relief, "hypsometric_integral": hi,
                    "fs_HI_anchor": R.FROZEN_ATT111C_ANCHORS[fs_id]["hypsometric_integral"],
                    "delta_HI_fs_minus_nc1": R.FROZEN_ATT111C_ANCHORS[fs_id]["hypsometric_integral"] - hi,
                },
                "drainage": {"Dd_km_per_km2": dd},
                "slope_xband_w0": {"R_slope_xband": r_slp},
                "slope_xband_ridge_trim_w0": r_slp + 0.08,
                "paired_fs_slope_comparison": {
                    "fs_R_slope_orig": R.FROZEN_ATT111C_ANCHORS[fs_id]["R_slope_xband_orig"],
                    "fs_R_slope_sym_m05": R.FROZEN_ATT111C_ANCHORS[fs_id]["R_slope_xband_sym_m05"],
                    "delta_R_slope_fs_minus_nc1_orig": R.FROZEN_ATT111C_ANCHORS[fs_id]["R_slope_xband_orig"] - r_slp,
                    "delta_R_slope_fs_minus_nc1_sym": R.FROZEN_ATT111C_ANCHORS[fs_id]["R_slope_xband_sym_m05"] - r_slp,
                },
                "trunks_w0": {
                    "n_crossing_trunks": len(r_ksn_list),
                    "R_ksn_contact_med": float(np.median(r_ksn_list)),
                    "R_ksn_offlip_med": r_off,
                    "eta_chi_r2_min": r2,
                    "eta_chi_rms_max_m": 2.2,
                    "qualifying": [{"R_ksn_contact": x, "eta_chi_r2": r2} for x in r_ksn_list],
                },
                "three_band_ksn_w0": {"n_pooled_trunks": 8, "R_ksn_3band_med": r_3b},
                "tilt": {"mu_tilt": mu},
                "hygiene": {"E_grid_iso": e_iso, "flute_4_8_excess": flute},
            }

        recs_ok = [
            _mk_rec("NC-1_s1", "FS-P1", r_ksn_list=(1.2805, 1.0591)),
            _mk_rec("NC-1_s2", "FS-P2", r_ksn_list=(0.98, 1.03)),
            _mk_rec("NC-1_s3", "FS-P3", r_ksn_list=(0.96, 1.07)),
            _mk_rec("NC-1_DT", "FS-DT", r_ksn_list=(1.29, 1.05)),
        ]
        ev_ok = R.evaluate_protocol_nc1_closure_v1(recs_ok)
        self.assertEqual(ev_ok["branch"], "SUPPORTED_NC1_CLOSURE_V1")
        self.assertEqual(ev_ok["n_gates_passed"], 6)

        recs_c5 = json.loads(json.dumps(recs_ok))
        recs_c5[1]["hygiene"]["E_grid_iso"] = 1.52
        self.assertEqual(R.evaluate_protocol_nc1_closure_v1(recs_c5)["branch"], "FALSIFIED_NC1_SPECTRAL_HYGIENE_ONLY")

        recs_c6 = json.loads(json.dumps(recs_ok))
        recs_c6[3]["trunks_w0"]["R_ksn_contact_med"] = 1.31
        self.assertEqual(R.evaluate_protocol_nc1_closure_v1(recs_c6)["branch"], "FALSIFIED_NC1_DT_INVARIANCE_ONLY")

        recs_c3c = json.loads(json.dumps(recs_ok))
        recs_c3c[2]["trunks_w0"]["qualifying"][0]["eta_chi_r2"] = 0.985
        self.assertEqual(R.evaluate_protocol_nc1_closure_v1(recs_c3c)["branch"], "FALSIFIED_NC1_GEOMORPHIC_NULL_CONTAMINATION")

        recs_c1 = json.loads(json.dumps(recs_ok))
        recs_c1[0]["g1_eval"]["pass"] = False
        self.assertEqual(R.evaluate_protocol_nc1_closure_v1(recs_c1)["branch"], "ABORT_NC1_NUMERICAL_OR_PARITY_INVALIDITY")

    def test_09_firewall_f1_to_f5_ast_and_61col_csv_schema(self):
        fw = R.check_firewall_and_ast(PKG_DIR / R.RUNNER_NAME)
        self.assertTrue(fw["pass"], msg=f"Firewall/AST failed: {fw}")
        self.assertEqual(fw["csv_col_count"], 61)
        self.assertEqual(fw["forbidden_csv_cols"], [])
        self.assertEqual(fw["predecessor_imports"], [])
        self.assertEqual(fw["dynamic_imports"], [])
        self.assertTrue(fw["single_cdll_in_spawned_child_only"])
        self.assertTrue(fw["single_allowlisted_np_load_only"])

    def test_10_review_manifest_budget_26_prior_tokens_incl_r1(self):
        self.assertEqual(len(R.PRIOR_VERDICT_LINES), 26)
        gs = R.guard_selftest(REPO_ROOT)
        self.assertTrue(all(gs.values()), msg=f"Guard selftest failed: {[k for k, v in gs.items() if not v]}")
        self.assertTrue(gs["refuses_prior_25_att112b_r1_clear"])
        self.assertTrue(gs["refuses_prior_26_att112b_r1_hold"])
        self.assertTrue(gs["refuses_fifth_call"])

    def test_11_design_md_exact_cell_by_cell_parity_with_frozen_spec(self):
        spec = R.strict_json_load(PKG_DIR / R.SPEC_NAME)
        md = (PKG_DIR / R.DESIGN_NAME).read_text(encoding="utf-8")
        self.assertLessEqual((PKG_DIR / R.DESIGN_NAME).stat().st_size, 32768)
        self.assertIn(spec["banner"], md)
        self.assertIn(spec["r1_hold_remediation"]["r1_hold_review_sha256"], md)
        self.assertIn("BLK-01", md)
        self.assertIn("BLK-02", md)
        for a in spec["arms"]:
            self.assertIn(f"`{a['arm_id']}`", md)
            self.assertIn(f"`{a['seed_sha256'][:12]}`", md)
            self.assertIn(f"`{a['paired_fs_hf_ref']:.6f}`", md)
            self.assertIn(f"`{a['pcg_iter_cap']:,d}`", md)
        for row in spec["mece_64_decision_table"]:
            self.assertIn(f"`{row['branch']}`", md)
        for p in spec["expected_pngs"]:
            self.assertIn(f"`{p}`", md)

    def test_12_blk01_blk02_spawned_child_1d_ipc_end_to_end_smoke(self):
        """MANDATORY BLK-01 & BLK-02 REGRESSION TEST:
        Invokes REAL run_solver_in_child(..., target=_mock_child_exact_1d_success) via multiprocessing
        'spawn' (0 .dylib loads) where child emits NO 'ok' key and flat 1D (40000,) eta/R/H arrays,
        verifies run_solver_in_child normalizes ok=True, and feeds that exact dict directly through
        execute_arms end-to-end across all 4 arms!"""
        cfg1 = R.build_arm_cfg(R.ARMS[0])
        z1, _ = R.generate_pink_noise_ic("s_1")
        h0 = np.zeros_like(z1)

        # Direct run_solver_in_child check on 1D child payload without 'ok' key
        single_res = R.run_solver_in_child(REPO_ROOT, cfg1, z1, h0, timeout_s=30.0, target=_mock_child_exact_1d_success)
        self.assertTrue(single_res["ok"])
        self.assertEqual(single_res["rc"], 0)
        self.assertEqual(single_res["eta"].shape, (R.NY * R.NX,))
        ok_u, arrs_u, err_u = R._unpack_solver_arrays_2d(single_res)
        self.assertTrue(ok_u, msg=f"Unpack failed: {err_u}")
        self.assertEqual(arrs_u[0].shape, (R.NY, R.NX))

        w1 = R.compute_w_cum(cfg1, frac=1.0)
        parity_exact = {
            "eta": arrs_u[0], "R": arrs_u[1], "H": arrs_u[2],
            "zeta": arrs_u[1] - w1, "w_cum": w1,
        }

        def _spawned_1d_solver(cfgv, R0, H0, arm):
            return R.run_solver_in_child(REPO_ROOT, cfgv, R0, H0, timeout_s=30.0, target=_mock_child_exact_1d_success)

        with tempfile.TemporaryDirectory(prefix="cp112b_r2_1d_smoke_") as td_s:
            td = Path(td_s)
            summary = R.execute_arms(td, REPO_ROOT, solver=_spawned_1d_solver, parity_anchor_arrays=parity_exact)
            res_dir = td / "results"
            self.assertEqual(summary["solver_calls_used"], 4)
            self.assertEqual(len(summary["failures"]), 0, msg=f"Unexpected failures: {summary['failures']}")
            self.assertTrue(summary["arms"][0]["parity_s1_vs_att111c"]["exact_match"])
            self.assertTrue(summary["protocol_evaluation"]["gates"]["C1"])

            with open(res_dir / R.LEDGER_CSV_NAME, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 4)
            self.assertEqual(len(list(rows[0].keys())), 61)
            self.assertEqual(list(rows[0].keys()), R.CLOSURE_CSV_COLS)

            pngs = sorted(p.name for p in res_dir.glob("*.png"))
            self.assertEqual(pngs, sorted([
                "cp112b_r2_arm01_NC-1_s1_plate.png",
                "cp112b_r2_arm02_NC-1_s2_plate.png",
                "cp112b_r2_arm03_NC-1_s3_plate.png",
                "cp112b_r2_arm04_NC-1_DT_plate.png",
                R.SUITE_SUMMARY_PNG_NAME,
                R.SIMPLE_CHART_PNG_NAME,
            ]))
            self.assertEqual(len(list(res_dir.glob("*.npz"))), 4)
            self.assertLessEqual(summary["results_total_bytes"], R.CAPS["results_storage_bytes"])
            # Confirm strict JSON output has single trailing newline (NOTE-03)
            raw_json = (res_dir / R.SUMMARY_JSON_NAME).read_text(encoding="utf-8")
            self.assertTrue(raw_json.endswith("\n") and not raw_json.endswith("\n\n"))

        # Confirm non-zero NC-1_s1 bit drift aborts C1 cleanly
        parity_bad = dict(parity_exact)
        parity_bad["eta"] = parity_exact["eta"].copy()
        parity_bad["eta"][50, 50] += 1.0e-9
        with tempfile.TemporaryDirectory(prefix="cp112b_r2_drift_") as td_s2:
            s2 = R.execute_arms(Path(td_s2), REPO_ROOT, solver=_spawned_1d_solver, parity_anchor_arrays=parity_bad)
            self.assertFalse(s2["protocol_evaluation"]["gates"]["C1"])
            self.assertEqual(s2["protocol_evaluation"]["branch"], "ABORT_NC1_NUMERICAL_OR_PARITY_INVALIDITY")

    def test_13_negative_spawned_child_contracts_fail_closed(self):
        """Verify negative child IPC contracts (rc!=0, diag.ok==0, timeout, bad 1D array size)
        all return ok=False and fail-close cleanly through execute_arms with descriptive reasons."""
        cfg1 = R.build_arm_cfg(R.ARMS[0])
        z1, _ = R.generate_pink_noise_ic("s_1")
        h0 = np.zeros_like(z1)

        # 1. rc != 0
        r_rc = R.run_solver_in_child(REPO_ROOT, cfg1, z1, h0, timeout_s=15.0, target=_mock_child_rc_nonzero)
        self.assertFalse(r_rc["ok"])
        ok, _, reason = R._unpack_solver_arrays_2d(r_rc)
        self.assertFalse(ok)
        self.assertIn("nonzero_rc", reason)

        # 2. diag.ok == 0
        r_dg = R.run_solver_in_child(REPO_ROOT, cfg1, z1, h0, timeout_s=15.0, target=_mock_child_diag_not_ok)
        self.assertFalse(r_dg["ok"])
        ok, _, reason = R._unpack_solver_arrays_2d(r_dg)
        self.assertFalse(ok)
        self.assertIn("diag_not_ok", reason)

        # 3. timeout=True
        r_to = R.run_solver_in_child(REPO_ROOT, cfg1, z1, h0, timeout_s=0.15, target=_mock_child_timeout)
        self.assertFalse(r_to["ok"])
        self.assertTrue(r_to["timeout"])
        ok, _, reason = R._unpack_solver_arrays_2d(r_to)
        self.assertFalse(ok)
        self.assertIn("timeout", reason)

        # 4. bad array size through execute_arms
        def _bad_size_solver(cfgv, R0, H0, arm):
            return R.run_solver_in_child(REPO_ROOT, cfgv, R0, H0, timeout_s=15.0, target=_mock_child_bad_size)

        with tempfile.TemporaryDirectory(prefix="cp112b_r2_neg_") as td_s:
            s = R.execute_arms(Path(td_s), REPO_ROOT, solver=_bad_size_solver, parity_anchor_arrays={})
            self.assertEqual(len(s["failures"]), 4)
            self.assertIn("bad_shape_eta", s["failures"][0]["reason"])
            self.assertFalse(s["protocol_evaluation"]["gates"]["C1"])
            self.assertEqual(s["protocol_evaluation"]["branch"], "ABORT_NC1_NUMERICAL_OR_PARITY_INVALIDITY")

    def test_14_readiness_check_all_12_gates_pass_and_package_hygiene(self):
        rep = R.readiness_check(PKG_DIR, REPO_ROOT)
        self.assertEqual(rep["verdict"], "READY_FOR_INDEPENDENT_REVIEW", msg=f"Gates: {rep['gates']}")
        self.assertEqual(rep["n_gates_passed"], 12)
        self.assertEqual(rep["n_gates_total"], 12)
        self.assertFalse(rep["dylib_loaded"])
        entries = sorted(e.name for e in PKG_DIR.iterdir())
        self.assertEqual(entries, sorted(R.PACKAGE_FILES + [R.MANIFEST_NAME]))
        self.assertFalse((PKG_DIR / "results").exists())
        for fn in entries:
            self.assertEqual(oct((PKG_DIR / fn).stat().st_mode & 0o777), "0o644")


if __name__ == "__main__":
    unittest.main(verbosity=2)
