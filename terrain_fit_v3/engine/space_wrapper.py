"""
Python ctypes wrapper for the C++17 SPACE 1.0 + Roering Nonlinear Diffusion kernel.

Compiles the shared library on demand via `build.ensure_library()` into an out-of-tree
temporary directory so the source tree remains 100% binary-free and path-independent.

References:
  - Shobe, C. M., Tucker, G. E., & Barnhart, K. R. (2017). The SPACE 1.0 model. GMD.
  - Roering, J. J., Kirchner, J. W., & Dietrich, W. E. (1999). Water Resources Research.
  - Barnes, R., Lehman, C., & Mulla, D. (2014). Priority-Flood. Computers & Geosciences.
  - Holmgren, P. (1994). Multiple flow direction algorithms. Hydrological Processes.
"""

import ctypes
from pathlib import Path
import sys
import numpy as np

_ENGINE_DIR = Path(__file__).resolve().parent
if str(_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(_ENGINE_DIR))

from build import ensure_library

_LIB_PATH = ensure_library()
_lib = ctypes.CDLL(str(_LIB_PATH))


class SimConfig(ctypes.Structure):
    _fields_ = [
        # Grid & time
        ("nx", ctypes.c_int32),
        ("ny", ctypes.c_int32),
        ("dx", ctypes.c_double),
        ("dy", ctypes.c_double),
        ("n_steps", ctypes.c_int32),
        ("duration_yr", ctypes.c_double),
        ("outlet_mask", ctypes.c_int32),
        ("bc_mode", ctypes.c_int32),
        ("routing_mode", ctypes.c_int32),
        ("mfd_p", ctypes.c_double),
        # Independent initial surface
        ("z0", ctypes.c_double),
        ("sx", ctypes.c_double),
        ("sy", ctypes.c_double),
        ("H0", ctypes.c_double),
        ("noise_rms", ctypes.c_double),
        # Fluvial SPACE 1.0 physics
        ("runoff_r", ctypes.c_double),
        ("K_r", ctypes.c_double),
        ("K_s", ctypes.c_double),
        ("m_exp", ctypes.c_double),
        ("V_settle", ctypes.c_double),
        ("H_star", ctypes.c_double),
        ("phi", ctypes.c_double),
        ("F_f", ctypes.c_double),
        ("A_crit", ctypes.c_double),
        ("space_gs_iters", ctypes.c_int32),
        # Nonlinear hillslope diffusion
        ("D_hill", ctypes.c_double),
        ("S_crit", ctypes.c_double),
        ("alpha_crit", ctypes.c_double),
        ("diff_2d_iso", ctypes.c_int32),
        # Tectonic mechanism
        ("mech_id", ctypes.c_int32),
        ("uniform_U", ctypes.c_double),
        ("facing", ctypes.c_double),
        ("W_tot", ctypes.c_double),
        ("x0_m", ctypes.c_double),
        ("strike_deg", ctypes.c_double),
        ("kappa_f", ctypes.c_double),
        ("dip_deg", ctypes.c_double),
        ("hinge_w", ctypes.c_double),
        ("f_hw", ctypes.c_double),
        ("g_y", ctypes.c_double),
        ("c_y", ctypes.c_double),
        ("u_fw", ctypes.c_double),
        ("g_fw", ctypes.c_double),
        ("lambda_flex", ctypes.c_double),
        ("a_roll", ctypes.c_double),
        ("L_roll", ctypes.c_double),
        ("a_grab", ctypes.c_double),
        ("w_grab", ctypes.c_double),
        # Open-boundary conserved hydrological inflows
        ("n_inflows", ctypes.c_int32),
        ("inflow_edge", ctypes.c_int32 * 2),
        ("inflow_pos", ctypes.c_double * 2),
        ("inflow_sigma", ctypes.c_double * 2),
        ("inflow_A_ext", ctypes.c_double * 2),
        ("inflow_beta_sed", ctypes.c_double * 2),
        ("inflow_d_apex", ctypes.c_double * 2),
        # Snapshot stride
        ("record_stride", ctypes.c_int32),
        # 3D Lagrangian advected stratigraphic differential erodibility
        ("lith_mode", ctypes.c_int32),
        ("lith_K_ratio", ctypes.c_double),
        ("lith_z_mid", ctypes.c_double),
        ("lith_thick", ctypes.c_double),
        ("lith_dip_deg", ctypes.c_double),
        ("lith_strike_deg", ctypes.c_double),
        ("lith_kappa", ctypes.c_double),
        ("lith_plunge_y", ctypes.c_double),
        ("lith_trans_w", ctypes.c_double),
        ("lith_x0_m", ctypes.c_double),
        ("lith2_z_offset", ctypes.c_double),
        ("lith2_thick", ctypes.c_double),
        ("lith2_K_ratio", ctypes.c_double),
        # M6 Asymmetric Fault-Bounded Range (closed-divide whole watershed)
        ("range_width_m", ctypes.c_double),
        ("range_east_w", ctypes.c_double),
        ("range_asym", ctypes.c_double),
        # Radial alluvial fan boundary flux decay exponent
        ("inflow_p_fan", ctypes.c_double * 2),
        # M6 decoupled eastern flank / summit divide strike delta [deg]
        ("range_east_dstrike_deg", ctypes.c_double),
        # Optional dam-free hanging-wall-only initial along-strike tilt [m/m]
        ("sy_hw", ctypes.c_double),
        # Optional oblique mountain-front strike [deg] for M4 alluvial fan feeder
        ("inflow_front_strike_deg", ctypes.c_double),
        # Phase-3 H1: Area-thresholded hybrid hillslope-to-channel IMFD (routing_mode == 3)
        ("mfd_p_chan", ctypes.c_double),
        ("A_trans", ctypes.c_double),
        ("omega_crit", ctypes.c_double),
        # Phase-3 H2: Log-space stratigraphic contact blending + cliff-vs-talus diffusion
        ("lith_log_blend", ctypes.c_int32),
        ("cliff_diff_enable", ctypes.c_int32),
        ("S_cliff", ctypes.c_double),
        ("cliff_D_gamma", ctypes.c_double),
        # Phase-3 H3: Deterministic structural jointing & micro-roughness (ZERO target copying!)
        ("joint_amp", ctypes.c_double),
        ("joint_angle_deg", ctypes.c_double),
        ("joint_lambda_m", ctypes.c_double),
        ("joint_seed", ctypes.c_int32),
        ("micro_rough_m", ctypes.c_double),
        # Phase-3 H4: Alluvial fan porous-bed water infiltration length [m]
        ("inflow_L_inf_m", ctypes.c_double),
        # Phase-3 R2: Broad-shouldered convex asymmetric horst profile in M6 (0=legacy, 1=convex)
        ("range_convex_shoulder", ctypes.c_int32),
    ]


class SimDiagnostics(ctypes.Structure):
    _fields_ = [
        ("max_step_rel_mass_residual", ctypes.c_double),
        ("cumulative_rel_mass_residual", ctypes.c_double),
        ("total_tectonic_solid_m3", ctypes.c_double),
        ("total_sed_in_solid_m3", ctypes.c_double),
        ("total_rock_eroded_m3", ctypes.c_double),
        ("total_fines_lost_m3", ctypes.c_double),
        ("total_fluvial_out_m3", ctypes.c_double),
        ("total_hill_out_m3", ctypes.c_double),
        ("max_slope_final", ctypes.c_double),
        ("mean_H_final", ctypes.c_double),
        ("max_H_final", ctypes.c_double),
        ("snapshots_written", ctypes.c_int32),
        ("total_diff_substeps", ctypes.c_int32),
        ("ok", ctypes.c_int32),
    ]


_dbl_p = ctypes.POINTER(ctypes.c_double)

_lib.run_space_lem.argtypes = [
    ctypes.POINTER(SimConfig),
    _dbl_p,
    _dbl_p,
    _dbl_p,
    _dbl_p,
    _dbl_p,
    _dbl_p,
    _dbl_p,
    _dbl_p,
    _dbl_p,
    _dbl_p,
    ctypes.c_int32,
    ctypes.POINTER(SimDiagnostics),
]
_lib.run_space_lem.restype = ctypes.c_int32

_lib.compute_d8_acc_fast.argtypes = [
    ctypes.c_int32,
    ctypes.c_int32,
    ctypes.c_double,
    ctypes.c_double,
    _dbl_p,
    _dbl_p,
]
_lib.compute_d8_acc_fast.restype = ctypes.c_int32


def make_default_config(nx, ny, dx, dy, n_steps=60, duration_yr=1.0e6):
    cfg = SimConfig()
    cfg.nx = int(nx)
    cfg.ny = int(ny)
    cfg.dx = float(dx)
    cfg.dy = float(dy)
    cfg.n_steps = int(n_steps)
    cfg.duration_yr = float(duration_yr)
    cfg.outlet_mask = 1
    cfg.bc_mode = 0
    cfg.routing_mode = 0
    cfg.mfd_p = 2.0
    cfg.z0 = 0.0
    cfg.sx = 0.0
    cfg.sy = 0.0
    cfg.H0 = 0.0
    cfg.noise_rms = 0.0
    cfg.runoff_r = 1.0
    cfg.K_r = 1.0e-5
    cfg.K_s = 2.0e-5
    cfg.m_exp = 0.5
    cfg.V_settle = 1.0
    cfg.H_star = 0.5
    cfg.phi = 0.25
    cfg.F_f = 0.15
    cfg.A_crit = 0.0
    cfg.space_gs_iters = 6
    cfg.D_hill = 0.0
    cfg.S_crit = 0.80
    cfg.alpha_crit = 0.92
    cfg.diff_2d_iso = 1
    cfg.mech_id = 0
    cfg.uniform_U = 0.0
    cfg.facing = 1.0
    cfg.W_tot = 0.0
    cfg.x0_m = 0.5 * nx * dx
    cfg.strike_deg = 0.0
    cfg.kappa_f = 0.0
    cfg.dip_deg = 50.0
    cfg.hinge_w = 500.0
    cfg.f_hw = 0.0
    cfg.g_y = 0.0
    cfg.c_y = 0.0
    cfg.u_fw = 0.0
    cfg.g_fw = 0.0
    cfg.lambda_flex = 8000.0
    cfg.a_roll = 0.0
    cfg.L_roll = 400.0
    cfg.a_grab = 0.0
    cfg.w_grab = 250.0
    cfg.n_inflows = 0
    for k in range(2):
        cfg.inflow_edge[k] = 0
        cfg.inflow_pos[k] = 0.5 * ny * dy
        cfg.inflow_sigma[k] = 100.0
        cfg.inflow_A_ext[k] = 0.0
        cfg.inflow_beta_sed[k] = 0.0
        cfg.inflow_d_apex[k] = 0.0
        cfg.inflow_p_fan[k] = 3.0
    cfg.record_stride = 0
    cfg.lith_mode = 0
    cfg.lith_K_ratio = 1.0
    cfg.lith_z_mid = 0.0
    cfg.lith_thick = 80.0
    cfg.lith_dip_deg = 0.0
    cfg.lith_strike_deg = 0.0
    cfg.lith_kappa = 0.0
    cfg.lith_plunge_y = 0.0
    cfg.lith_trans_w = 15.0
    cfg.lith_x0_m = 0.5 * nx * dx
    cfg.lith2_z_offset = 150.0
    cfg.lith2_thick = 40.0
    cfg.lith2_K_ratio = 1.0
    cfg.range_width_m = 0.65 * nx * dx
    cfg.range_east_w = 400.0
    cfg.range_asym = 0.35
    cfg.range_east_dstrike_deg = 0.0
    cfg.sy_hw = 0.0
    cfg.inflow_front_strike_deg = 0.0
    # Phase-3 H1-H4 defaults (100% backward-compatible OFF defaults!)
    cfg.mfd_p_chan = 12.0
    cfg.A_trans = 5.0e4
    cfg.omega_crit = 0.0
    cfg.lith_log_blend = 0
    cfg.cliff_diff_enable = 0
    cfg.S_cliff = 1.55
    cfg.cliff_D_gamma = 0.25
    cfg.joint_amp = 0.0
    cfg.joint_angle_deg = 0.0
    cfg.joint_lambda_m = 220.0
    cfg.joint_seed = 101
    cfg.micro_rough_m = 0.0
    cfg.inflow_L_inf_m = 0.0
    cfg.range_convex_shoulder = 0
    return cfg


_NOISE_CACHE = {}


def generate_fractal_noise(nx, ny, dx, dy, beta=2.0, seed=20261211):
    """Deterministic target-independent isotropic 2D Fourier 1/f^beta micro-roughness."""
    Lx = nx * dx
    Ly = ny * dy
    key = (nx, ny, round(dx, 4), round(dy, 4), round(beta, 3), int(seed))
    if key in _NOISE_CACHE:
        return _NOISE_CACHE[key]

    rng = np.random.default_rng(int(seed))
    lam_min = max(60.0, 2.0 * max(dx, dy))
    lam_max = max(lam_min * 2.0, 0.6 * min(Lx, Ly))
    k_min = 2.0 * np.pi / lam_max
    k_max = 2.0 * np.pi / lam_min

    n_modes = 96
    u = (np.arange(n_modes) + 0.5) / n_modes
    k_mag = k_min * (k_max / k_min) ** u
    angles = rng.uniform(0.0, 2.0 * np.pi, size=n_modes)
    phases = rng.uniform(0.0, 2.0 * np.pi, size=n_modes)
    amps = (k_mag / k_min) ** (-0.5 * beta) * rng.normal(1.0, 0.2, size=n_modes)

    kx = k_mag * np.cos(angles)
    ky = k_mag * np.sin(angles)

    x = (np.arange(nx) + 0.5) * dx
    y = (np.arange(ny) + 0.5) * dy
    X, Y = np.meshgrid(x, y)

    field = np.zeros((ny, nx), dtype=np.float64)
    for m in range(n_modes):
        field += amps[m] * np.cos(kx[m] * X + ky[m] * Y + phases[m])

    field -= np.mean(field)
    std = float(np.std(field))
    if std > 1e-12:
        field /= std
    field = np.ascontiguousarray(field, dtype=np.float64)
    _NOISE_CACHE[key] = field
    return field


def run_simulation(
    cfg: SimConfig,
    unit_noise=None,
    init_R_override=None,
    init_H_override=None,
    return_all=False,
    record_snapshots=False,
):
    """Execute the C++17 SPACE 1.0 kernel and return final elevation + diagnostics."""
    nx, ny = int(cfg.nx), int(cfg.ny)
    N = nx * ny
    out_eta = np.empty(N, dtype=np.float64)
    out_R = np.empty(N, dtype=np.float64) if return_all else None
    out_H = np.empty(N, dtype=np.float64) if return_all else None
    out_Q = np.empty(N, dtype=np.float64) if return_all else None
    out_Qs = np.empty(N, dtype=np.float64) if return_all else None

    if record_snapshots and cfg.record_stride > 0:
        max_snaps = (cfg.n_steps // cfg.record_stride) + 3
        out_snap_eta = np.empty((max_snaps, N), dtype=np.float64)
        out_snap_H = np.empty((max_snaps, N), dtype=np.float64)
    else:
        max_snaps = 0
        out_snap_eta = None
        out_snap_H = None

    def as_ptr(arr):
        if arr is None:
            return _dbl_p()
        arr_c = np.ascontiguousarray(arr, dtype=np.float64)
        return arr_c.ctypes.data_as(_dbl_p)

    noise_c = np.ascontiguousarray(unit_noise, dtype=np.float64) if unit_noise is not None else None
    initR_c = np.ascontiguousarray(init_R_override, dtype=np.float64) if init_R_override is not None else None
    initH_c = np.ascontiguousarray(init_H_override, dtype=np.float64) if init_H_override is not None else None

    diag = SimDiagnostics()
    rc = _lib.run_space_lem(
        ctypes.byref(cfg),
        as_ptr(noise_c),
        as_ptr(initR_c),
        as_ptr(initH_c),
        as_ptr(out_eta),
        as_ptr(out_R),
        as_ptr(out_H),
        as_ptr(out_Q),
        as_ptr(out_Qs),
        as_ptr(out_snap_eta),
        as_ptr(out_snap_H),
        ctypes.c_int32(max_snaps),
        ctypes.byref(diag),
    )
    if rc != 0:
        raise RuntimeError(f"run_space_lem failed with error code {rc}")

    res = {
        "eta": out_eta.reshape(ny, nx),
        "diag": {
            "max_step_rel_mass_residual": float(diag.max_step_rel_mass_residual),
            "cumulative_rel_mass_residual": float(diag.cumulative_rel_mass_residual),
            "total_tectonic_solid_m3": float(diag.total_tectonic_solid_m3),
            "total_sed_in_solid_m3": float(diag.total_sed_in_solid_m3),
            "total_rock_eroded_m3": float(diag.total_rock_eroded_m3),
            "total_fines_lost_m3": float(diag.total_fines_lost_m3),
            "total_fluvial_out_m3": float(diag.total_fluvial_out_m3),
            "total_hill_out_m3": float(diag.total_hill_out_m3),
            "max_slope_final": float(diag.max_slope_final),
            "mean_H_final": float(diag.mean_H_final),
            "max_H_final": float(diag.max_H_final),
            "snapshots_written": int(diag.snapshots_written),
            "total_diff_substeps": int(diag.total_diff_substeps),
            "ok": bool(diag.ok),
        },
    }
    if return_all:
        res["R"] = out_R.reshape(ny, nx)
        res["H"] = out_H.reshape(ny, nx)
        res["Q"] = out_Q.reshape(ny, nx)
        res["Qs"] = out_Qs.reshape(ny, nx)
    if record_snapshots and out_snap_eta is not None:
        ns = int(diag.snapshots_written)
        res["snap_eta"] = out_snap_eta[:ns].reshape(ns, ny, nx)
        res["snap_H"] = out_snap_H[:ns].reshape(ns, ny, nx)
    return res


def compute_d8_acc_fast(eta_2d, dx, dy):
    """Fast C++ Barnes Priority-Flood + D8 flow accumulation (cells count)."""
    arr = np.ascontiguousarray(eta_2d, dtype=np.float64)
    ny, nx = arr.shape
    out = np.empty(ny * nx, dtype=np.float64)
    rc = _lib.compute_d8_acc_fast(
        ctypes.c_int32(nx),
        ctypes.c_int32(ny),
        ctypes.c_double(dx),
        ctypes.c_double(dy),
        arr.ctypes.data_as(_dbl_p),
        out.ctypes.data_as(_dbl_p),
    )
    if rc != 0:
        raise RuntimeError(f"compute_d8_acc_fast failed: {rc}")
    return out.reshape(ny, nx)
