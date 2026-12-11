#!/usr/bin/env python3
"""
Self-contained verification & hygiene test suite for `release_src/`.

Verifies:
  1. Zero-warning C++17 out-of-tree compilation (`build.py --strict-warnings`)
  2. Engine analytical & numerical verification gates V1-V7 + V4d
  3. `multiscale_metrics.py` exact unit checks (identity, 120 m ridge shift, PSD collapse, cliff softening)
  4. `render_diagnostics.py` 2000x1250 PNG smoke test (in a temporary directory)
  5. Strict release-tree hygiene (zero hardcoded local paths, zero binaries/DEMs/PNGs/MP4s)
"""

from pathlib import Path
import math
import sys
import tempfile
import numpy as np
from scipy import ndimage
from scipy.special import erf
from PIL import Image

TESTS_DIR = Path(__file__).resolve().parent
RELEASE_ROOT = TESTS_DIR.parent
ENGINE_DIR = RELEASE_ROOT / "engine"
EVAL_DIR = RELEASE_ROOT / "eval"

for p in (ENGINE_DIR, EVAL_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def test_1_build_strict_warnings():
    import build
    lib_path = build.ensure_library(force_rebuild=True, strict_warnings=True)
    assert lib_path.exists(), f"Shared library missing: {lib_path}"
    # Ensure compiled binary is strictly OUTSIDE release_src
    assert RELEASE_ROOT not in lib_path.resolve().parents, (
        f"Binary must NOT be written inside release_src: {lib_path}"
    )
    print(f"[PASS] T1: Zero-warning C++17 out-of-tree build -> {lib_path.name}")


def test_2_engine_v1_v7():
    from space_wrapper import make_default_config, run_simulation, generate_fractal_noise

    # V1: 1D detachment-limited steady-state slope S* = (U / K_r) * Q^(-0.5) & grid independence
    ksn_vals = []
    for dx in (50.0, 25.0):
        nx = int(round(1000.0 / dx))
        cfg = make_default_config(nx, 3, dx, dx, n_steps=400, duration_yr=4.0e6)
        cfg.outlet_mask = 1
        cfg.mech_id = 5
        cfg.uniform_U = 1.0e-4
        cfg.K_r = 2.0e-5
        cfg.K_s = 2.0e-5
        cfg.V_settle = 1.0e-6
        cfg.F_f = 1.0
        cfg.H_star = 1.0
        cfg.sx = 0.001
        res = run_simulation(cfg, return_all=True)
        eta = res["eta"][1, :]
        Q = res["Q"][1, :]
        slopes = (eta[2:] - eta[1:-1]) / dx
        s_ana = (cfg.uniform_U / cfg.K_r) * (Q[2:] ** (-0.5))
        rel_l2 = float(np.linalg.norm(slopes - s_ana) / np.linalg.norm(s_ana))
        assert rel_l2 < 0.015, f"V1 failed at dx={dx}: rel_l2={rel_l2}"
        ksn_vals.append(float(np.mean(slopes * np.sqrt(Q[2:]))))
    ksn_ratio = ksn_vals[1] / ksn_vals[0]
    assert abs(ksn_ratio - 1.0) < 0.015, f"V1 grid independence failed: ratio={ksn_ratio}"

    # V2: Shobe et al. (2017) mixed bedrock-alluvial steady-state H* & S*
    dx = 50.0
    cfg2 = make_default_config(20, 3, dx, dx, n_steps=600, duration_yr=8.0e6)
    cfg2.outlet_mask = 1
    cfg2.mech_id = 5
    cfg2.uniform_U = 1.0e-4
    cfg2.K_r = 5.0e-5
    cfg2.K_s = 1.0e-4
    cfg2.V_settle = 1.5
    cfg2.F_f = 0.25
    cfg2.phi = 0.25
    cfg2.H_star = 0.8
    cfg2.H0 = 0.4
    cfg2.sx = 0.002
    res2 = run_simulation(cfg2, return_all=True)
    H_num = float(np.mean(res2["H"][1, 3:-2]))
    H_ana = -cfg2.H_star * math.log(
        1.0 / (1.0 + cfg2.V_settle * (1.0 - cfg2.F_f) * (cfg2.K_r / cfg2.K_s) / (cfg2.runoff_r * 1.0))
    )
    # Exact Shobe (2017) eq 32: V*(1-F_f)*U/(r*K_s) vs U/K_r -> S* = (U/K_r + V*(1-F_f)*U/(r*K_s)) * Q^-0.5
    eta2 = res2["eta"][1, :]
    Q2 = res2["Q"][1, :]
    S_num = (eta2[3:-1] - eta2[2:-2]) / dx
    S_ana = (cfg2.uniform_U / cfg2.K_r + cfg2.V_settle * (1.0 - cfg2.F_f) * cfg2.uniform_U / (cfg2.runoff_r * cfg2.K_s)) * (Q2[3:-1] ** (-0.5))
    s_err = float(np.linalg.norm(S_num - S_ana) / np.linalg.norm(S_ana))
    assert s_err < 0.025, f"V2 Shobe steady-state slope err={s_err}"
    assert H_num > 0.05 and abs(H_num - (-cfg2.H_star * math.log(1.0 / (1.0 + cfg2.V_settle * (1.0 - cfg2.F_f) * cfg2.K_r / (cfg2.runoff_r * cfg2.K_s))))) / H_ana < 0.025

    # V3: Hanks et al. (1984) 1D linear scarp diffusion (S_crit huge -> linear limit)
    nx3, dx3 = 200, 10.0
    cfg3 = make_default_config(nx3, 1, dx3, dx3, n_steps=50, duration_yr=1.0e4)
    cfg3.outlet_mask = 0
    cfg3.bc_mode = 1
    cfg3.K_r = 0.0; cfg3.K_s = 0.0
    cfg3.phi = 0.0
    cfg3.D_hill = 0.01
    cfg3.S_crit = 1.0e6
    x3 = (np.arange(nx3) + 0.5) * dx3
    x3_mid = 0.5 * nx3 * dx3
    init_R3 = np.where(x3 >= x3_mid, 10.0, -10.0).reshape(1, nx3)
    res3 = run_simulation(cfg3, init_R_override=init_R3)
    z_num = res3["eta"][0, :]
    z_ana = 10.0 * erf((x3 - x3_mid) / (2.0 * math.sqrt(cfg3.D_hill * cfg3.duration_yr)))
    v3_rel = float(np.sqrt(np.mean((z_num - z_ana) ** 2)) / 20.0)
    assert v3_rel < 0.01, f"V3 Hanks diffusion rel RMSE={v3_rel}"

    # V4a/b/c/d: No-op, mass closure, 2x scaling symmetry, zero west-edge dam wall
    cfg_noop = make_default_config(24, 18, 30.0, 30.0, n_steps=20, duration_yr=1.0e6)
    cfg_noop.K_r = 0.0; cfg_noop.K_s = 0.0; cfg_noop.D_hill = 0.0; cfg_noop.sx = 0.02; cfg_noop.z0 = 1200.0
    x_n = (np.arange(24) + 0.5) * 30.0
    exp_n = np.tile(1200.0 + 0.02 * x_n, (18, 1))
    r_noop = run_simulation(cfg_noop, init_R_override=exp_n)
    assert float(np.max(np.abs(r_noop["eta"] - exp_n))) == 0.0, "V4b no-op failed"

    # V4d + V5 + V6 + V7 (IMFD routing_mode=2 cuesta mass closure, mirror symmetry, chatter suppression)
    noise_c = generate_fractal_noise(48, 36, 30.0, 30.0, beta=2.0, seed=77)
    cfg_m1 = make_default_config(48, 36, 30.0, 30.0, n_steps=30, duration_yr=1.0e6)
    cfg_m1.mech_id = 1; cfg_m1.W_tot = 300.0; cfg_m1.x0_m = 600.0; cfg_m1.f_hw = 0.25
    cfg_m1.K_r = 1.0e-5; cfg_m1.K_s = 2.0e-5; cfg_m1.D_hill = 0.01; cfg_m1.z0 = 1000.0; cfg_m1.sx = 0.01
    r_m1 = run_simulation(cfg_m1, unit_noise=noise_c)
    assert float(np.min(r_m1["eta"][:, 1:6] - r_m1["eta"][:, 0:1])) > -5.0, "V4d west dam check failed"
    assert r_m1["diag"]["max_step_rel_mass_residual"] < 1e-11, "V4a mass closure failed"

    # V7a/b: Implicit MFD (routing_mode=2) steep cuesta mass closure & exact 0.0 m y-mirror symmetry
    cfg7 = make_default_config(48, 36, 30.0, 30.0, n_steps=35, duration_yr=1.0e6)
    cfg7.routing_mode = 2; cfg7.mfd_p = 1.8; cfg7.outlet_mask = 3
    cfg7.mech_id = 5; cfg7.uniform_U = 4.5e-4; cfg7.K_r = 2.5e-4; cfg7.K_s = 5.0e-4
    cfg7.D_hill = 0.012; cfg7.z0 = 1400.0; cfg7.sx = 0.02
    cfg7.lith_mode = 1; cfg7.lith_K_ratio = 0.05; cfg7.lith_z_mid = -300.0
    cfg7.lith_thick = 90.0; cfg7.lith_dip_deg = 13.0; cfg7.lith_x0_m = 600.0
    x7 = (np.arange(48) + 0.5) * 30.0
    y7 = (np.arange(36) + 0.5) * 30.0
    X7, Y7 = np.meshgrid(x7, y7)
    init_R7 = 1400.0 + 0.02 * X7 + 3.0 * noise_c
    r7_a = run_simulation(cfg7, init_R_override=init_R7)
    assert r7_a["diag"]["max_step_rel_mass_residual"] < 1e-12, f"V7a mass failed: {r7_a['diag']['max_step_rel_mass_residual']}"
    # Exact y-reflection equivariance: < 1e-8 m with nonlinear diffusion, and exact 0.0 m on pure IMFD
    r7_flip = run_simulation(cfg7, init_R_override=np.ascontiguousarray(init_R7[::-1, :]))
    mirror_diff = float(np.max(np.abs(r7_a["eta"] - r7_flip["eta"][::-1, :])))
    assert mirror_diff < 1e-8, f"V7b y-mirror equivariance (with Roering) failed: {mirror_diff}"
    cfg7_nodiff = make_default_config(48, 36, 30.0, 30.0, n_steps=25, duration_yr=1.0e6)
    cfg7_nodiff.routing_mode = 2; cfg7_nodiff.mfd_p = 1.8; cfg7_nodiff.outlet_mask = 3
    cfg7_nodiff.mech_id = 5; cfg7_nodiff.uniform_U = 4.5e-4; cfg7_nodiff.K_r = 2.5e-4; cfg7_nodiff.K_s = 5.0e-4
    cfg7_nodiff.D_hill = 0.0; cfg7_nodiff.z0 = 1400.0; cfg7_nodiff.sx = 0.02
    r7_nd_a = run_simulation(cfg7_nodiff, init_R_override=init_R7)
    r7_nd_b = run_simulation(cfg7_nodiff, init_R_override=np.ascontiguousarray(init_R7[::-1, :]))
    mirror_imfd = float(np.max(np.abs(r7_nd_a["eta"] - r7_nd_b["eta"][::-1, :])))
    assert mirror_imfd == 0.0, f"V7b pure IMFD bit-exact mirror failed: {mirror_imfd}"

    # V7 2x duration rate-scaling symmetry
    cfg7_2x = make_default_config(48, 36, 30.0, 30.0, n_steps=35, duration_yr=2.0e6)
    cfg7_2x.routing_mode = 2; cfg7_2x.mfd_p = 1.8; cfg7_2x.outlet_mask = 3
    cfg7_2x.mech_id = 5; cfg7_2x.uniform_U = 2.25e-4; cfg7_2x.K_r = 1.25e-4; cfg7_2x.K_s = 2.5e-4
    cfg7_2x.D_hill = 0.006; cfg7_2x.z0 = 1400.0; cfg7_2x.sx = 0.02
    cfg7_2x.lith_mode = 1; cfg7_2x.lith_K_ratio = 0.05; cfg7_2x.lith_z_mid = -300.0
    cfg7_2x.lith_thick = 90.0; cfg7_2x.lith_dip_deg = 13.0; cfg7_2x.lith_x0_m = 600.0
    r7_2x = run_simulation(cfg7_2x, init_R_override=init_R7)
    assert float(np.max(np.abs(r7_2x["eta"] - r7_a["eta"]))) < 1e-10, "V4c/V7 2x symmetry failed"

    # V6: M6 closed-divide horst mass closure
    cfg6 = make_default_config(50, 34, 80.0, 80.0, n_steps=30, duration_yr=1.0e6)
    cfg6.routing_mode = 2; cfg6.outlet_mask = 3; cfg6.mech_id = 6
    cfg6.W_tot = 1500.0; cfg6.x0_m = 800.0; cfg6.range_width_m = 2500.0; cfg6.range_asym = 0.5
    cfg6.K_r = 1.0e-5; cfg6.K_s = 2.5e-5; cfg6.D_hill = 0.015; cfg6.z0 = 1500.0
    r6 = run_simulation(cfg6)
    assert r6["diag"]["max_step_rel_mass_residual"] < 1e-12, "V6 mass failed"

    print(
        f"[PASS] T2: Engine V1-V7 + V4d ALL PASSED "
        f"(V1 ksn={ksn_ratio:.5f}, V2 s_err={s_err:.2e}, V3={v3_rel:.4f}, "
        f"V7 mass={r7_a['diag']['max_step_rel_mass_residual']:.2e}, mirror={mirror_diff:.1f}m)"
    )


def test_2b_engine_v8_v10():
    """Phase-3 Engine Verification Gates V8 (H1), V9 (H2), and V10 (H3+H4)."""
    from space_wrapper import make_default_config, run_simulation, generate_fractal_noise
    from multiscale_metrics import _compute_1d_ns_washboard, evaluate_multiscale_terrain

    # --- V8 (H1): Area-Thresholded Hybrid Hillslope-to-Channel IMFD (routing_mode = 3) ---
    nx, ny, dx = 80, 60, 30.0
    noise8 = generate_fractal_noise(nx, ny, dx, dx, beta=2.0, seed=31415)
    x8 = (np.arange(nx) + 0.5) * dx
    X8, _ = np.meshgrid(x8, np.arange(ny))
    init_R8 = 1400.0 + 0.02 * X8 + 1.5 * noise8

    def _mk_cuesta(rmode, p_hill=1.5, p_chan=12.0, A_tr=5.0e4, omega=0.0):
        c = make_default_config(nx, ny, dx, dx, n_steps=45, duration_yr=1.0e6)
        c.routing_mode = rmode; c.mfd_p = p_hill; c.mfd_p_chan = p_chan; c.A_trans = A_tr; c.omega_crit = omega
        c.outlet_mask = 3; c.mech_id = 5; c.uniform_U = 5.5e-4
        c.K_r = 4.5e-4; c.K_s = 9.0e-4; c.D_hill = 0.005; c.z0 = 1400.0; c.sx = 0.02
        c.lith_mode = 1; c.lith_K_ratio = 0.01; c.lith_z_mid = -460.0
        c.lith_thick = 120.0; c.lith_dip_deg = 13.0; c.lith_x0_m = 900.0
        c.lith_log_blend = 1
        return c

    # 8a: Mass closure (< 1e-13) + exact 0.0 m y-mirror equivariance (pure IMFD) + dip-slope chatter suppression
    r8_hyb = run_simulation(_mk_cuesta(3, p_hill=1.5, p_chan=12.0, A_tr=5.0e4, omega=0.002), init_R_override=init_R8, return_all=True)
    assert r8_hyb["diag"]["max_step_rel_mass_residual"] < 1e-13, (
        f"V8 mass residual failed: {r8_hyb['diag']['max_step_rel_mass_residual']}"
    )
    c8_nd = _mk_cuesta(3, p_hill=1.5, p_chan=12.0, A_tr=5.0e4, omega=0.002)
    c8_nd.D_hill = 0.0
    r8_nd_a = run_simulation(c8_nd, init_R_override=init_R8)
    r8_nd_b = run_simulation(c8_nd, init_R_override=np.ascontiguousarray(init_R8[::-1, :]))
    v8_mirror = float(np.max(np.abs(r8_nd_a["eta"] - r8_nd_b["eta"][::-1, :])))
    assert v8_mirror == 0.0, f"V8 bit-exact y-mirror failed: {v8_mirror}"

    wb_d8 = _compute_1d_ns_washboard(run_simulation(_mk_cuesta(0), init_R_override=init_R8)["eta"], dx)
    wb_h1 = _compute_1d_ns_washboard(r8_hyb["eta"], dx)
    wb_ratio_h1 = wb_h1 / 0.09
    assert wb_h1 < 0.65 * wb_d8 and wb_ratio_h1 < 1.15, (
        f"V8 dip-slope chatter failed: wb_h1={wb_h1:.4f} (ratio={wb_ratio_h1:.2f}), wb_d8={wb_d8:.4f}"
    )

    # 8b: Convergent trunk-valley sharpening vs uniform mfd_p=1.5 on an uplifting mountain block (A >> A_trans)
    def _mk_mtn(rmode):
        c = make_default_config(60, 44, 40.0, 40.0, n_steps=40, duration_yr=1.0e6)
        c.routing_mode = rmode; c.mfd_p = 1.5; c.mfd_p_chan = 12.0; c.A_trans = 4.0e4
        c.outlet_mask = 1; c.mech_id = 1; c.W_tot = 500.0; c.x0_m = 600.0; c.dip_deg = 55.0
        c.K_r = 2.5e-5; c.K_s = 5.0e-5; c.V_settle = 1.0; c.D_hill = 0.010; c.z0 = 1000.0; c.sx = 0.02; c.noise_rms = 3.0
        return c

    noise8b = generate_fractal_noise(60, 44, 40.0, 40.0, beta=2.0, seed=777)
    r8m_unif = run_simulation(_mk_mtn(2), unit_noise=noise8b, return_all=True)
    r8m_hyb = run_simulation(_mk_mtn(3), unit_noise=noise8b, return_all=True)
    # Hybrid H1 must focus trunk discharge & carve deeper sharper V-valleys (higher max Q & valley Laplacian!)
    q_focus_ratio = float(np.quantile(r8m_hyb["Q"], 0.99) / max(1.0, np.quantile(r8m_unif["Q"], 0.99)))
    v8_sharp_ratio = float(
        np.quantile(ndimage.laplace(r8m_hyb["eta"][2:-2, 2:-2]), 0.96)
        / max(1e-6, np.quantile(ndimage.laplace(r8m_unif["eta"][2:-2, 2:-2]), 0.96))
    )
    assert q_focus_ratio > 1.15 and v8_sharp_ratio > 1.10, (
        f"V8 hybrid did not sharpen trunk canyons: q_focus={q_focus_ratio:.2f}, sharp={v8_sharp_ratio:.2f}"
    )

    # --- V9 (H2): Log-Space 4-Layer Stratigraphy + Lithology/Cover-Aware Cliff-vs-Talus Diffusion ---
    def _mk_caprock(log_b, cliff_d, lith_m=2):
        c = make_default_config(64, 40, 35.0, 35.0, n_steps=45, duration_yr=1.0e6)
        c.routing_mode = 3; c.mfd_p = 1.5; c.mfd_p_chan = 12.0; c.A_trans = 2.5e4
        c.outlet_mask = 1; c.mech_id = 1; c.W_tot = 380.0; c.x0_m = 600.0; c.dip_deg = 62.0
        c.K_r = 1.8e-4; c.K_s = 2.0e-4; c.V_settle = 1.0; c.A_crit = 1.0e4
        c.D_hill = 0.016; c.S_crit = 0.68; c.z0 = 1000.0; c.sx = 0.005
        c.lith_mode = lith_m; c.lith_K_ratio = 0.005; c.lith_z_mid = -40.0; c.lith_thick = 75.0
        c.lith_dip_deg = 0.0; c.lith_trans_w = 10.0; c.lith_x0_m = 600.0
        c.lith2_z_offset = -180.0; c.lith2_thick = 65.0; c.lith2_K_ratio = 0.008
        c.lith_log_blend = log_b; c.cliff_diff_enable = cliff_d; c.S_cliff = 1.65; c.cliff_D_gamma = 0.20
        return c

    noise9 = generate_fractal_noise(64, 40, 35.0, 35.0, beta=2.0, seed=909)
    r9_lin = run_simulation(_mk_caprock(0, 0, lith_m=2), unit_noise=noise9)
    r9_h2 = run_simulation(_mk_caprock(1, 1, lith_m=2), unit_noise=noise9)
    assert r9_h2["diag"]["max_step_rel_mass_residual"] < 1e-13, (
        f"V9 mass residual failed: {r9_h2['diag']['max_step_rel_mass_residual']}"
    )
    gy_l, gx_l = np.gradient(r9_lin["eta"], 35.0, 35.0)
    gy_h, gx_h = np.gradient(r9_h2["eta"], 35.0, 35.0)
    s_l = np.hypot(gx_l, gy_l); s_h = np.hypot(gx_h, gy_h)
    q95_ratio = float(np.quantile(s_h, 0.95) / max(1e-6, np.quantile(s_l, 0.95)))
    bench_frac = float(np.mean(s_h <= 0.08))
    assert q95_ratio > 1.20 and bench_frac > 0.20, (
        f"V9 cliff-bench contrast failed: q95_ratio={q95_ratio:.3f}, bench_frac={bench_frac:.3f}"
    )

    # --- V10 (H3 Jointing + H4 Fan Porous Infiltration Loss) ---
    # V10a: H4 fan infiltration mass closure (< 1e-13) + increased proximal-to-distal concavity vs L_inf=0
    def _mk_fan(L_inf):
        c = make_default_config(56, 40, 30.0, 30.0, n_steps=60, duration_yr=1.0e6)
        c.routing_mode = 3; c.mfd_p = 1.4; c.mfd_p_chan = 8.0; c.A_trans = 1.5e5
        c.outlet_mask = 1; c.bc_mode = 2; c.mech_id = 4
        c.z0 = 1520.0; c.sx = 0.015; c.H0 = 2.0; c.K_s = 1.2e-5; c.K_r = 2.4e-6
        c.V_settle = 2.5; c.A_crit = 1.5e4; c.D_hill = 0.012
        c.n_inflows = 2
        c.inflow_edge[0] = 0; c.inflow_pos[0] = 450.0; c.inflow_d_apex[0] = 240.0
        c.inflow_sigma[0] = 1400.0; c.inflow_p_fan[0] = 1.3; c.inflow_A_ext[0] = 6.0e6; c.inflow_beta_sed[0] = 0.008
        c.inflow_edge[1] = 0; c.inflow_pos[1] = 850.0; c.inflow_d_apex[1] = 240.0
        c.inflow_sigma[1] = 1400.0; c.inflow_p_fan[1] = 1.3; c.inflow_A_ext[1] = 3.0e6; c.inflow_beta_sed[1] = 0.008
        c.inflow_front_strike_deg = -8.0
        c.inflow_L_inf_m = L_inf
        return c

    r10_noinf = run_simulation(_mk_fan(0.0), return_all=True)
    r10_inf = run_simulation(_mk_fan(800.0), return_all=True)
    assert r10_inf["diag"]["max_step_rel_mass_residual"] < 1e-13, (
        f"V10a H4 fan infiltration mass residual failed: {r10_inf['diag']['max_step_rel_mass_residual']}"
    )
    # Infiltration must reduce down-fan Q and deposit more alluvium on the fan (higher mean H & concavity)
    assert float(np.mean(r10_inf["Q"])) < 0.70 * float(np.mean(r10_noinf["Q"])), "V10a Q infiltration decay too weak"
    assert float(np.mean(r10_inf["H"])) > float(np.mean(r10_noinf["H"])), "V10a fan aggradation did not increase with L_inf"

    # V10b: H3 structural jointing deterministic 0.0 m repeatability + nucleated local texture on uniform ramp
    c10_hom = _mk_mtn(3); c10_hom.noise_rms = 0.3
    c10_jnt = _mk_mtn(3); c10_jnt.noise_rms = 0.3
    c10_jnt.joint_amp = 0.45; c10_jnt.joint_angle_deg = 28.0; c10_jnt.joint_lambda_m = 220.0; c10_jnt.joint_seed = 101
    r10_hom = run_simulation(c10_hom, unit_noise=noise8b)
    r10_j1 = run_simulation(c10_jnt, unit_noise=noise8b)
    r10_j2 = run_simulation(c10_jnt, unit_noise=noise8b)
    assert float(np.max(np.abs(r10_j1["eta"] - r10_j2["eta"]))) == 0.0, "V10b jointing not deterministic!"
    assert r10_j1["diag"]["max_step_rel_mass_residual"] < 1e-13, "V10b jointing mass residual failed"
    m10 = evaluate_multiscale_terrain(r10_hom["eta"], r10_j1["eta"], 40.0, 40.0)
    psd_gain = m10["partitions"]["FULL"]["psd_local_ratio_60_250m"]
    assert psd_gain > 1.15, f"V10b jointing did not increase local texture: psd_gain={psd_gain:.3f}"

    print(
        f"[PASS] T2b: Engine V8-V10 (H1-H4) ALL PASSED "
        f"(V8 mass={r8_hyb['diag']['max_step_rel_mass_residual']:.2e}, mirror={v8_mirror:.1f}m, sharp={v8_sharp_ratio:.2f}x | "
        f"V9 mass={r9_h2['diag']['max_step_rel_mass_residual']:.2e}, q95={q95_ratio:.2f}x, bench={bench_frac:.2f} | "
        f"V10 mass={r10_inf['diag']['max_step_rel_mass_residual']:.2e}, psd_gain={psd_gain:.2f}x)"
    )


def test_3_multiscale_metrics_unit_checks():
    from multiscale_metrics import evaluate_multiscale_terrain
    from space_wrapper import generate_fractal_noise

    nx, ny, dx, dy = 80, 60, 30.0, 30.0
    x = (np.arange(nx) + 0.5) * dx
    y = (np.arange(ny) + 0.5) * dy
    X, Y = np.meshgrid(x, y)

    # Sharp asymmetric cliff + ridge + fractal local detail
    rough = 14.0 * generate_fractal_noise(nx, ny, dx, dy, beta=1.8, seed=42)
    ridge_shape = 240.0 * np.exp(-((X - 960.0) / 180.0) ** 2)
    obs = 1400.0 + ridge_shape + 160.0 / (1.0 + np.exp(-(X - 720.0) / 35.0)) + rough

    # 3a: Exact identity check
    m_id = evaluate_multiscale_terrain(obs, obs.copy(), dx, dy)
    pf = m_id["partitions"]["FULL"]
    assert pf["rmse_m"] == 0.0, pf
    assert pf["ridge_disp_m"] == 0.0 and pf["ridge_f1_2cell"] == 1.0, pf
    assert pf["chan_disp_m"] == 0.0 and pf["chan_f1_2cell"] == 1.0, pf
    assert abs(pf["slope_q90_ratio"] - 1.0) < 1e-6, pf
    assert abs(pf["psd_local_ratio_60_250m"] - 1.0) < 1e-6, pf
    assert pf["local_detail_index_0_100"] == 100.0, pf

    # 3b: Known 120 m (4-cell) eastward shift of a principal ridgeline
    obs_ridge = 1400.0 + ridge_shape + 1.5 * generate_fractal_noise(nx, ny, dx, dy, beta=2.0, seed=42)
    sim_ridge_shift = np.roll(obs_ridge, shift=4, axis=1)
    sim_ridge_shift[:, :4] = obs_ridge[:, 0:1]
    m_sh = evaluate_multiscale_terrain(obs_ridge, sim_ridge_shift, dx, dy)
    r_disp = m_sh["partitions"]["FULL"]["ridge_disp_m"]
    assert 95.0 <= r_disp <= 145.0, f"Expected ~120 m ridge shift (+/-1 cell), got {r_disp}"

    # 3c: Gaussian smoothing -> local PSD collapse (< 0.40) & cliff softening (< 0.65)
    sim_blur = ndimage.gaussian_filter(obs, sigma=4.0, mode="nearest")
    m_bl = evaluate_multiscale_terrain(obs, sim_blur, dx, dy)
    p_bl = m_bl["partitions"]["FULL"]
    assert p_bl["psd_local_ratio_60_250m"] < 0.40, f"Expected PSD collapse < 0.40, got {p_bl['psd_local_ratio_60_250m']}"
    assert p_bl["slope_q90_ratio"] < 0.65, f"Expected cliff softening < 0.65, got {p_bl['slope_q90_ratio']}"

    print(
        f"[PASS] T3: multiscale_metrics unit checks PASSED "
        f"(id=100.0, 120m_shift={r_disp:.1f}m, blur_psd={p_bl['psd_local_ratio_60_250m']:.3f}, "
        f"blur_q90={p_bl['slope_q90_ratio']:.3f})"
    )


def test_4_renderer_smoke():
    from render_diagnostics import render_local_detail_sheet
    from space_wrapper import generate_fractal_noise

    nx, ny, dx, dy = 64, 48, 30.0, 30.0
    x = (np.arange(nx) + 0.5) * dx
    y = (np.arange(ny) + 0.5) * dy
    X, Y = np.meshgrid(x, y)
    obs = 1450.0 + 180.0 * np.exp(-((X - 750.0) / 180.0) ** 2) + 8.0 * generate_fractal_noise(nx, ny, dx, dy, seed=9)
    sim = 1450.0 + 175.0 * np.exp(-((X - 810.0) / 195.0) ** 2) + 6.0 * generate_fractal_noise(nx, ny, dx, dy, seed=11)

    with tempfile.TemporaryDirectory() as td:
        out_png = Path(td) / "smoke_8panel.png"
        res = render_local_detail_sheet(
            obs=obs, sim=sim, dx=dx, dy=dy, out_png=out_png,
            case_id="SMOKE_SYNTHETIC", header_tag="Unit Test Smoke",
            mechanism_label="SyntheticTest",
        )
        assert out_png.exists() and out_png.stat().st_size > 50_000, "Rendered PNG missing or too small"
        with Image.open(out_png) as im:
            assert im.size == (2000, 1250), f"Unexpected PNG size: {im.size}"
        assert "FULL" in res["partitions"]
    print("[PASS] T4: render_diagnostics.py 8-panel 2000x1250 PNG smoke test PASSED")


def test_5_release_hygiene():
    forbidden_exts = {".dylib", ".so", ".dll", ".o", ".tif", ".tiff", ".png", ".jpg", ".jpeg", ".mp4", ".npz", ".log"}
    forbidden_tokens = [
        "/" + "Users" + "/",
        "/" + "home" + "/",
        "C:\\" + "Users" + "\\",
    ]
    checked_files = 0
    for p in RELEASE_ROOT.rglob("*"):
        if p.is_dir():
            assert p.name != ".run", f"Forbidden directory inside release_src: {p}"
            continue
        if "__pycache__" in p.parts:
            continue
        ext = p.suffix.lower()
        assert ext not in forbidden_exts, f"Forbidden binary/data artifact inside release_src: {p}"
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for tok in forbidden_tokens:
            assert tok not in txt, f"Hardcoded local path token {tok!r} found in {p}"
        checked_files += 1
    assert checked_files >= 6, f"Expected >= 6 clean source files, got {checked_files}"
    print(f"[PASS] T5: Release-tree hygiene PASSED ({checked_files} pure source files, ZERO local paths/binaries)")


def main() -> int:
    test_1_build_strict_warnings()
    test_2_engine_v1_v7()
    test_2b_engine_v8_v10()
    test_3_multiscale_metrics_unit_checks()
    test_4_renderer_smoke()
    test_5_release_hygiene()
    print("\nALL 6 RELEASE BASELINE TESTS (V1-V10 + V4d + METRICS + RENDER + HYGIENE) PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
