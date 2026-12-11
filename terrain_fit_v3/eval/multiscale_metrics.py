"""
Multiscale Local-Terrain-Detail & Partitioned Morphology Evaluator.

Pure NumPy/SciPy evaluator (using the out-of-tree compiled Barnes Priority-Flood D8
helper when available, with a pure-NumPy D8 fallback) that explicitly separates:
  1. Partitioned elevation accuracy & simple baselines (FIT55 / DEV20 / N25 / W45 vs B0 / B1)
  2. Ridgeline / crest extraction & displacement (Chamfer distance, +/-2-cell F1, N-S crest RMSE)
  3. Channel network extraction & alignment (Chamfer distance, +/-2-cell F1, density ratio, logA corr)
  4. Cliff / bench & bimodal slope PDF fidelity (slope_pdf_l1, q50/q90 ratios, cliff & bench fracs)
  5. Local roughness & 2D radial FFT Power Spectral Density (60-250 m local & 250-800 m meso bands)
  6. Composite Local Detail Index (`local_detail_index_0_100`), kept strictly distinct from
     global elevation RMSE and model-family selection.
"""

from pathlib import Path
import math
import sys
import numpy as np
from scipy import ndimage

_EVAL_DIR = Path(__file__).resolve().parent
_ENGINE_DIR = _EVAL_DIR.parent / "engine"
if str(_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(_ENGINE_DIR))

try:
    from space_wrapper import compute_d8_acc_fast as _cpp_d8_acc
except Exception:
    _cpp_d8_acc = None


def compute_d8_accumulation(z_2d: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """Compute D8 flow accumulation (in cells) via Barnes Priority-Flood C++ kernel (or NumPy fallback)."""
    arr = np.ascontiguousarray(z_2d, dtype=np.float64)
    if _cpp_d8_acc is not None:
        return _cpp_d8_acc(arr, float(dx), float(dy))
    # Pure-NumPy steepest-descent fallback (strictly acyclic via descending elevation order)
    ny, nx = arr.shape
    acc = np.ones((ny, nx), dtype=np.float64)
    order = np.argsort(arr.ravel())[::-1]
    dirs = [(-1, 0, dx), (1, 0, dx), (0, -1, dy), (0, 1, dy),
            (-1, -1, math.hypot(dx, dy)), (1, -1, math.hypot(dx, dy)),
            (-1, 1, math.hypot(dx, dy)), (1, 1, math.hypot(dx, dy))]
    for flat in order:
        j, i = divmod(int(flat), nx)
        z0 = arr[j, i]
        best_s = 0.0
        bj, bi = -1, -1
        for di, dj, dist in dirs:
            ni, nj = i + di, j + dj
            if 0 <= ni < nx and 0 <= nj < ny:
                s = (z0 - arr[nj, ni]) / dist
                if s > best_s:
                    best_s = s
                    bi, bj = ni, nj
        if bi >= 0:
            acc[bj, bi] += acc[j, i]
    return acc


def _fill_invalid_nearest(arr: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    if np.all(valid_mask):
        return np.array(arr, dtype=np.float64, copy=True)
    if not np.any(valid_mask):
        return np.zeros_like(arr, dtype=np.float64)
    _, idx = ndimage.distance_transform_edt(~valid_mask, return_indices=True)
    return np.asarray(arr, dtype=np.float64)[tuple(idx)]


def _fit_simple_baselines(obs: np.ndarray, fit_mask: np.ndarray, dx: float, dy: float):
    """Fit B0 (constant mean) and B1 (2D linear plane) strictly on FIT valid cells."""
    ny, nx = obs.shape
    yy, xx = np.meshgrid(
        (np.arange(ny, dtype=np.float64) + 0.5) * dy,
        (np.arange(nx, dtype=np.float64) + 0.5) * dx,
        indexing="ij",
    )
    m = fit_mask & np.isfinite(obs)
    z_fit = obs[m]
    b0_val = float(np.mean(z_fit))
    b0_surf = np.full((ny, nx), b0_val, dtype=np.float64)

    A = np.column_stack([np.ones_like(z_fit), xx[m], yy[m]])
    coef, *_ = np.linalg.lstsq(A, z_fit, rcond=None)
    b1_surf = coef[0] + coef[1] * xx + coef[2] * yy
    return b0_surf, b1_surf


def _extract_ridge_mask(
    z_2d: np.ndarray,
    acc_cells: np.ndarray,
    dx: float,
    dy: float,
    interior_mask: np.ndarray,
    relief_ref: float = 0.0,
) -> np.ndarray:
    """
    Extract principal ridgelines strictly independently on a DEM using multi-scale positive TPI,
    a physical prominence floor (`max(2.5 m, 0.015 * relief)`), and ridge-normal NMS (Lindeberg/Eberly).
    """
    h = max(dx, dy)
    sig1 = max(1.2, max(90.0, 2.2 * h) / h)
    sig2 = max(2.5, max(200.0, 5.0 * h) / h)
    tpi1 = z_2d - ndimage.gaussian_filter(z_2d, sigma=sig1, mode="nearest")
    tpi2 = z_2d - ndimage.gaussian_filter(z_2d, sigma=sig2, mode="nearest")
    s1 = max(1e-6, float(np.std(tpi1[interior_mask])))
    s2 = max(1e-6, float(np.std(tpi2[interior_mask])))
    score = 0.55 * (tpi1 / s1) + 0.45 * (tpi2 / s2)

    # Penalize active valley bottoms (high accumulation) so divides stay on true crests
    acc_q60 = float(np.quantile(acc_cells[interior_mask], 0.60))
    divide_ok = interior_mask & (acc_cells <= max(3.0, acc_q60))
    if np.sum(divide_ok) < 20:
        divide_ok = interior_mask

    # Differential-geometry principal ridgeline extraction (Lindeberg / Eberly):
    # Smooth ridge-prominence field slightly, compute Hessian principal curvature direction (nx, ny)
    # perpendicular to the crest, and apply 1-pixel ridge-normal non-maximum suppression.
    ss = ndimage.gaussian_filter(score, sigma=0.9, mode="nearest")
    sy, sx = np.gradient(ss)
    syy, syx = np.gradient(sy)
    sxy, sxx = np.gradient(sx)
    # Eigenvector of minimum (most negative) eigenvalue of [[sxx, sxy], [sxy, syy]]
    tr = sxx + syy
    disc = np.sqrt(np.maximum(0.0, (sxx - syy) ** 2 + 4.0 * sxy * sxy))
    lam_min = 0.5 * (tr - disc)
    # Unit normal perpendicular to ridge axis
    vx = np.where(np.abs(sxy) > 1e-12, sxy, np.where(sxx <= syy, 1.0, 0.0))
    vy = np.where(np.abs(sxy) > 1e-12, lam_min - sxx, np.where(sxx <= syy, 0.0, 1.0))
    vnorm = np.hypot(vx, vy)
    vx = np.where(vnorm > 1e-12, vx / vnorm, 1.0)
    vy = np.where(vnorm > 1e-12, vy / vnorm, 0.0)

    ny, nx = ss.shape
    jj, ii = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    s_plus = ndimage.map_coordinates(ss, [np.clip(jj + vy, 0, ny - 1), np.clip(ii + vx, 0, nx - 1)], order=1, mode="nearest")
    s_minus = ndimage.map_coordinates(ss, [np.clip(jj - vy, 0, ny - 1), np.clip(ii - vx, 0, nx - 1)], order=1, mode="nearest")
    is_crest = (ss >= s_plus) & (ss >= s_minus) & (lam_min < 0.0)

    # Physical prominence floor prevents sub-meter micro-noise from being misclassified as bedrock ridges,
    # capped at 10 m so high-relief (2000+ m) alpine ridges at 40 m grid spacing keep crisp valid masks!
    prom_floor = min(10.0, max(2.5, 0.005 * float(relief_ref))) if relief_ref > 50.0 else 0.0
    thr = float(np.quantile(ss[divide_ok], 0.80))
    ridge = divide_ok & is_crest & (ss >= thr) & (tpi1 >= prom_floor)
    if np.sum(ridge) < 5:
        ridge = divide_ok & is_crest & (ss >= thr) & (tpi1 > 0.0)
    if np.sum(ridge) < 5:
        thr2 = float(np.quantile(ss[interior_mask], 0.88))
        ridge = interior_mask & is_crest & (ss >= thr2)
    if np.sum(ridge) < 5:
        ridge = interior_mask & (ss >= float(np.quantile(ss[interior_mask], 0.94)))
    return ridge


def _extract_fan_lobe_crown_mask(z_2d: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    """
    For gentle unfaulted alluvial fans (`slope_q90_obs < 0.18`), extract the cross-fan convex
    lobe-crown axis `argmax_y z_smooth(y, x)` across each valid E-W column transect.
    """
    ny, nx = z_2d.shape
    z_sm = ndimage.gaussian_filter(z_2d, sigma=(1.5, 1.0), mode="nearest")
    lobe = np.zeros((ny, nx), dtype=bool)
    for i in range(1, max(2, nx - 1)):
        col_rows = np.where(valid_mask[:, i])[0]
        if len(col_rows) < 6:
            continue
        vals = z_sm[col_rows, i]
        j_best = int(col_rows[int(np.argmax(vals))])
        lobe[j_best, i] = True
    return lobe


def _fan_lobe_crown_metrics(obs_f: np.ndarray, sim_f: np.ndarray, mask: np.ndarray, dy: float, tol_cells: float = 2.0):
    """
    Mean N-S cross-fan lobe-crown axis displacement D_lobe [m] and +/-tol_cells agreement fraction
    between observed and simulated cross-fan convex crowns per E-W column transect.
    """
    ny, nx = obs_f.shape
    o_sm = ndimage.gaussian_filter(obs_f, sigma=(1.5, 1.0), mode="nearest")
    s_sm = ndimage.gaussian_filter(sim_f, sigma=(1.5, 1.0), mode="nearest")
    diffs_m = []
    for i in range(1, max(2, nx - 1)):
        rows = np.where(mask[:, i])[0]
        if len(rows) < 6:
            continue
        jo = int(rows[int(np.argmax(o_sm[rows, i]))])
        js = int(rows[int(np.argmax(s_sm[rows, i]))])
        diffs_m.append(abs(js - jo) * dy)
    if not diffs_m:
        return 0.0, 1.0, 1.0, 1.0
    d_arr = np.asarray(diffs_m, dtype=np.float64)
    d_lobe = float(np.mean(d_arr))
    tol_m = tol_cells * dy
    agree = float(np.mean(d_arr <= tol_m + 1e-9))
    return d_lobe, agree, agree, agree


def _extract_channel_mask(acc_cells: np.ndarray, dx: float, dy: float, interior_mask: np.ndarray, area_thresh_m2: float) -> np.ndarray:
    """Extract channel network at a matched physical drainage area threshold [m^2]."""
    area_m2 = acc_cells * (dx * dy)
    return interior_mask & (area_m2 >= area_thresh_m2)


def _binary_chamfer_and_f1(mask_obs: np.ndarray, mask_sim: np.ndarray, dx: float, dy: float, tol_cells: float = 2.0):
    """Symmetric bidirectional Chamfer distance [m] and +/-tol_cells tolerance F1 score."""
    n_obs = int(np.sum(mask_obs))
    n_sim = int(np.sum(mask_sim))
    h = max(dx, dy)
    tol_m = tol_cells * h
    if n_obs == 0 and n_sim == 0:
        return 0.0, 1.0, 1.0, 1.0
    if n_obs == 0 or n_sim == 0:
        diag_m = math.hypot(mask_obs.shape[1] * dx, mask_obs.shape[0] * dy)
        return float(diag_m), 0.0, 0.0, 0.0

    dist_to_sim = ndimage.distance_transform_edt(~mask_sim, sampling=(dy, dx))
    dist_to_obs = ndimage.distance_transform_edt(~mask_obs, sampling=(dy, dx))
    d_o2s = dist_to_sim[mask_obs]
    d_s2o = dist_to_obs[mask_sim]

    chamfer = float(0.5 * (np.mean(d_o2s) + np.mean(d_s2o)))
    recall = float(np.mean(d_o2s <= tol_m + 1e-9))
    precision = float(np.mean(d_s2o <= tol_m + 1e-9))
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 1e-12 else 0.0
    return chamfer, float(f1), precision, recall


def _compute_1d_ns_washboard(z_2d: np.ndarray, dy: float) -> float:
    ny, nx = z_2d.shape
    if ny < 6:
        return 0.0
    sub = z_2d[:, nx // 3 :]
    y = np.arange(ny, dtype=np.float64)[:, None]
    y_c = y - np.mean(y)
    slope = np.sum(y_c * (sub - np.mean(sub, axis=0, keepdims=True)), axis=0, keepdims=True) / max(1e-12, np.sum(y_c ** 2))
    detr = sub - np.mean(sub, axis=0, keepdims=True) - slope * y_c
    win = np.hanning(ny)[:, None]
    spec = np.abs(np.fft.rfft(detr * win, axis=0)) ** 2
    pwr = np.mean(spec, axis=1)
    freqs = np.fft.rfftfreq(ny, d=dy)
    valid_f = freqs > 0.0
    tot = float(np.sum(pwr[valid_f]))
    if tot <= 1e-12:
        return 0.0
    lam = np.where(valid_f, 1.0 / np.maximum(freqs, 1e-12), np.inf)
    lo_m = max(100.0, 3.0 * dy)
    hi_m = max(280.0, 9.0 * dy)
    band = (lam >= lo_m) & (lam <= hi_m)
    return float(np.sum(pwr[band]) / tot)


def _compute_2d_radial_psd(obs_2d: np.ndarray, sim_2d: np.ndarray, dx: float, dy: float):
    """
    2D Hann-windowed radial FFT Power Spectral Density on linearly detrended surfaces.
    Returns exact local (60-250 m, or Nyquist-adapted) & mesoscale (250-800 m) amplitude ratios
    plus binned radial spectrum curves for visualization.
    """
    ny, nx = obs_2d.shape
    yy, xx = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    A = np.column_stack([np.ones(nx * ny), xx.ravel(), yy.ravel()])

    def _psd2d(z):
        c, *_ = np.linalg.lstsq(A, z.ravel(), rcond=None)
        detr = z - (c[0] + c[1] * xx + c[2] * yy)
        win = np.outer(np.hanning(ny), np.hanning(nx))
        w_norm = max(1e-12, float(np.sum(win * win)))
        F = np.fft.rfft2(detr * win)
        return (np.abs(F) ** 2) / w_norm

    p_obs = _psd2d(obs_2d)
    p_sim = _psd2d(sim_2d)

    fy = np.fft.fftfreq(ny, d=dy)[:, None]
    fx = np.fft.rfftfreq(nx, d=dx)[None, :]
    f_rad = np.hypot(fx, fy)
    valid_f = f_rad > 0.0
    lam = np.where(valid_f, 1.0 / np.maximum(f_rad, 1e-12), np.inf)

    h = max(dx, dy)
    loc_lo = max(60.0, 2.0 * h)
    loc_hi = max(250.0, 6.0 * h)
    meso_lo = max(250.0, 6.0 * h)
    meso_hi = max(800.0, 14.0 * h)

    m_loc = valid_f & (lam >= loc_lo) & (lam <= loc_hi)
    m_meso = valid_f & (lam > meso_lo) & (lam <= meso_hi)

    def _amp_ratio(mask):
        if not np.any(mask):
            return 1.0
        po = float(np.mean(p_obs[mask]))
        ps = float(np.mean(p_sim[mask]))
        return float(math.sqrt(max(ps, 1e-18) / max(po, 1e-18)))

    loc_ratio = _amp_ratio(m_loc)
    meso_ratio = _amp_ratio(m_meso)

    # Log-spaced radial wavelength bins for plotting
    lam_min_plot = max(2.0 * h, 50.0)
    lam_max_plot = min(1600.0, 0.85 * min(nx * dx, ny * dy))
    edges = np.geomspace(lam_min_plot, max(lam_min_plot * 2.0, lam_max_plot), 15)
    centers, curve_obs, curve_sim = [], [], []
    for k in range(len(edges) - 1):
        mb = valid_f & (lam >= edges[k]) & (lam < edges[k + 1])
        if np.any(mb):
            centers.append(float(math.sqrt(edges[k] * edges[k + 1])))
            curve_obs.append(float(np.mean(p_obs[mb])))
            curve_sim.append(float(np.mean(p_sim[mb])))

    return {
        "psd_local_ratio_60_250m": round(loc_ratio, 4),
        "psd_meso_ratio_250_800m": round(meso_ratio, 4),
        "local_band_m": [round(loc_lo, 1), round(loc_hi, 1)],
        "meso_band_m": [round(meso_lo, 1), round(meso_hi, 1)],
        "spectrum_wavelengths_m": [round(v, 1) for v in centers],
        "spectrum_psd_obs": curve_obs,
        "spectrum_psd_sim": curve_sim,
    }


def default_partition_masks(ny: int, nx: int, anthro_mask=None):
    """Standard South-55% FIT | Middle-North-20% DEV20 | North-25% N25 | Withheld-45% masks."""
    j_fit = int(round(ny * 0.55))
    j_dev = int(round(ny * 0.75))
    valid = np.ones((ny, nx), dtype=bool)
    if anthro_mask is not None:
        valid &= (np.asarray(anthro_mask, dtype=np.uint8).reshape(ny, nx) == 0)
    fit = np.zeros((ny, nx), dtype=bool); fit[:j_fit, :] = True
    dev = np.zeros((ny, nx), dtype=bool); dev[j_fit:j_dev, :] = True
    n25 = np.zeros((ny, nx), dtype=bool); n25[j_dev:, :] = True
    w45 = np.zeros((ny, nx), dtype=bool); w45[j_fit:, :] = True
    return {
        "FIT55": fit & valid,
        "DEV20": dev & valid,
        "N25": n25 & valid,
        "W45": w45 & valid,
        "FULL": valid,
    }


def _eval_block_detail(
    obs_f: np.ndarray,
    sim_f: np.ndarray,
    acc_obs: np.ndarray,
    acc_sim: np.ndarray,
    ridge_obs: np.ndarray,
    ridge_sim: np.ndarray,
    chan_obs: np.ndarray,
    chan_sim: np.ndarray,
    slope_obs: np.ndarray,
    slope_sim: np.ndarray,
    b0_surf: np.ndarray,
    b1_surf: np.ndarray,
    mask: np.ndarray,
    dx: float,
    dy: float,
    row_slice=None,
    is_gentle_fan_domain: bool = False,
):
    """Compute elevation, baseline, ridge, channel, cliff/bench, and spectral detail metrics on `mask`."""
    ny, nx = obs_f.shape
    h = max(dx, dy)
    m = mask & np.isfinite(obs_f) & np.isfinite(sim_f)
    o = obs_f[m]
    s = sim_f[m]
    dz = s - o

    rmse = float(np.sqrt(np.mean(dz * dz)))
    mae = float(np.mean(np.abs(dz)))
    bias = float(np.mean(dz))
    ss_tot = float(np.sum((o - np.mean(o)) ** 2))
    r2 = 1.0 - float(np.sum(dz * dz)) / max(1e-12, ss_tot)
    b0_rmse = float(np.sqrt(np.mean((b0_surf[m] - o) ** 2)))
    b1_rmse = float(np.sqrt(np.mean((b1_surf[m] - o) ** 2)))
    relief_obs = float(np.max(o) - np.min(o))
    relief_sim = float(np.max(s) - np.min(s))

    # Ridge metrics (steep bedrock: Eberly principal ridgelines; gentle alluvial fan: cross-fan lobe-crown axis D_lobe)
    if is_gentle_fan_domain:
        r_disp, r_f1, r_prec, r_rec = _fan_lobe_crown_metrics(obs_f, sim_f, m, dy, tol_cells=2.0)
        ridge_mode = "lobe_crown_axis"
    else:
        r_disp, r_f1, r_prec, r_rec = _binary_chamfer_and_f1(ridge_obs & m, ridge_sim & m, dx, dy, tol_cells=2.0)
        ridge_mode = "eberly_bedrock_ridge"

    # N-S main crest elevation profile RMSE across active rows
    rows = np.where(np.any(m, axis=1))[0]
    crest_o, crest_s = [], []
    for j in rows:
        mj = m[j, :]
        if np.sum(mj) >= 4:
            crest_o.append(float(np.quantile(obs_f[j, mj], 0.97)))
            crest_s.append(float(np.quantile(sim_f[j, mj], 0.97)))
    crest_ns_rmse = float(np.sqrt(np.mean((np.array(crest_s) - np.array(crest_o)) ** 2))) if crest_o else 0.0

    # Channel metrics
    c_disp, c_f1, c_prec, c_rec = _binary_chamfer_and_f1(chan_obs & m, chan_sim & m, dx, dy, tol_cells=2.0)
    n_co = int(np.sum(chan_obs & m))
    n_cs = int(np.sum(chan_sim & m))
    chan_density_ratio = float(n_cs / max(1, n_co)) if n_co > 0 else (1.0 if n_cs == 0 else 2.0)

    la_o = np.log1p(acc_obs)
    la_s = np.log1p(acc_sim)
    la_o_sm = ndimage.gaussian_filter(la_o, sigma=2.0, mode="nearest")[m]
    la_s_sm = ndimage.gaussian_filter(la_s, sigma=2.0, mode="nearest")[m]
    if np.std(la_o_sm) > 1e-8 and np.std(la_s_sm) > 1e-8:
        drain_corr_logA = float(np.corrcoef(la_o_sm, la_s_sm)[0, 1])
    else:
        drain_corr_logA = 0.0

    # Cliff / Bench & Bimodal Slope Fidelity
    so = slope_obs[m]
    ss = slope_sim[m]
    s_hi = max(0.20, float(np.quantile(so, 0.99)) * 1.15)
    bins = np.linspace(0.0, s_hi, 26)
    ho, _ = np.histogram(np.clip(so, 0.0, s_hi), bins=bins)
    hs, _ = np.histogram(np.clip(ss, 0.0, s_hi), bins=bins)
    po = ho / max(1, int(np.sum(ho)))
    ps = hs / max(1, int(np.sum(hs)))
    slope_pdf_l1 = float(np.sum(np.abs(po - ps)))

    sq50_o = float(np.quantile(so, 0.50))
    sq50_s = float(np.quantile(ss, 0.50))
    sq90_o = float(np.quantile(so, 0.90))
    sq90_s = float(np.quantile(ss, 0.90))
    slope_q50_ratio = float(sq50_s / max(1e-4, sq50_o))
    slope_q90_ratio = float(sq90_s / max(1e-4, sq90_o))

    cliff_thr = 0.40 if float(np.quantile(so, 0.95)) >= 0.40 else float(np.quantile(so, 0.85))
    bench_thr = 0.08 if sq50_o >= 0.08 else float(np.quantile(so, 0.25))
    cliff_frac_obs = float(np.mean(so >= cliff_thr))
    cliff_frac_sim = float(np.mean(ss >= cliff_thr))
    bench_frac_obs = float(np.mean(so <= bench_thr))
    bench_frac_sim = float(np.mean(ss <= bench_thr))

    q_grid = np.linspace(0.0, 1.0, 21)
    hypsometric_diff = float(np.mean(np.abs(np.quantile(s, q_grid) - np.quantile(o, q_grid))) / max(1.0, relief_obs))

    # Multi-scale TPI std ratios (60m, 150m, 300m physical scales)
    tpi_ratios = {}
    for label, phys_m in (("tpi_60m_std_ratio", 60.0), ("tpi_150m_std_ratio", 150.0), ("tpi_300m_std_ratio", 300.0)):
        sg = max(1.0, phys_m / h)
        to = (obs_f - ndimage.gaussian_filter(obs_f, sigma=sg, mode="nearest"))[m]
        ts = (sim_f - ndimage.gaussian_filter(sim_f, sigma=sg, mode="nearest"))[m]
        tpi_ratios[label] = round(float((np.std(ts) + 1e-4) / (np.std(to) + 1e-4)), 4)

    # 2D PSD & washboard on contiguous rectangular slice
    if row_slice is not None:
        r0, r1 = row_slice
        obs_sub = obs_f[r0:r1, :]
        sim_sub = sim_f[r0:r1, :]
    else:
        obs_sub = obs_f
        sim_sub = sim_f

    psd_info = _compute_2d_radial_psd(obs_sub, sim_sub, dx, dy)
    wb_o = max(0.03, _compute_1d_ns_washboard(obs_sub, dy))
    wb_s = _compute_1d_ns_washboard(sim_sub, dy)
    wb_ratio = float(wb_s / wb_o)

    # Explicit Composite Local Detail Index (0..100), strictly separate from global RMSE & model selection
    s_ridge = 25.0 * (0.55 * r_f1 + 0.45 * math.exp(-r_disp / max(1.0, 5.0 * h)))
    s_chan = 25.0 * (
        0.45 * c_f1
        + 0.35 * math.exp(-c_disp / max(1.0, 5.0 * h))
        + 0.20 * math.exp(-abs(math.log(max(1e-3, chan_density_ratio))))
    )
    s_cliff = 25.0 * (
        0.40 * math.exp(-1.5 * slope_pdf_l1)
        + 0.35 * math.exp(-2.0 * abs(math.log(max(1e-3, slope_q90_ratio))))
        + 0.25 * math.exp(-2.0 * abs(math.log(max(1e-3, slope_q50_ratio))))
    )
    wb_factor = math.exp(-0.35 * max(0.0, wb_ratio - 1.35))
    s_rough = 25.0 * wb_factor * (
        0.45 * math.exp(-1.5 * abs(math.log(max(1e-3, psd_info["psd_local_ratio_60_250m"]))))
        + 0.30 * math.exp(-1.5 * abs(math.log(max(1e-3, tpi_ratios["tpi_60m_std_ratio"]))))
        + 0.25 * math.exp(-1.5 * abs(math.log(max(1e-3, tpi_ratios["tpi_150m_std_ratio"]))))
    )
    local_detail_index = round(float(np.clip(s_ridge + s_chan + s_cliff + s_rough, 0.0, 100.0)), 2)

    return {
        "rmse_m": round(rmse, 3),
        "mae_m": round(mae, 3),
        "bias_m": round(bias, 3),
        "r2": round(r2, 4),
        "B0_rmse_m": round(b0_rmse, 3),
        "B1_rmse_m": round(b1_rmse, 3),
        "relief_obs_m": round(relief_obs, 2),
        "relief_sim_m": round(relief_sim, 2),
        "ridge_metric_mode": ridge_mode,
        "ridge_disp_m": round(r_disp, 2),
        "ridge_f1_2cell": round(r_f1, 4),
        "ridge_precision": round(r_prec, 4),
        "ridge_recall": round(r_rec, 4),
        "crest_ns_rmse_m": round(crest_ns_rmse, 2),
        "chan_disp_m": round(c_disp, 2),
        "chan_f1_2cell": round(c_f1, 4),
        "chan_precision": round(c_prec, 4),
        "chan_recall": round(c_rec, 4),
        "chan_density_ratio": round(chan_density_ratio, 4),
        "drain_corr_logA": round(drain_corr_logA, 4),
        "slope_pdf_l1": round(slope_pdf_l1, 4),
        "slope_q50_obs": round(sq50_o, 4),
        "slope_q50_sim": round(sq50_s, 4),
        "slope_q50_ratio": round(slope_q50_ratio, 4),
        "slope_q90_obs": round(sq90_o, 4),
        "slope_q90_sim": round(sq90_s, 4),
        "slope_q90_ratio": round(slope_q90_ratio, 4),
        "cliff_thresh_slope": round(cliff_thr, 4),
        "cliff_frac_obs": round(cliff_frac_obs, 4),
        "cliff_frac_sim": round(cliff_frac_sim, 4),
        "bench_thresh_slope": round(bench_thr, 4),
        "bench_frac_obs": round(bench_frac_obs, 4),
        "bench_frac_sim": round(bench_frac_sim, 4),
        "hypsometric_diff": round(hypsometric_diff, 4),
        **tpi_ratios,
        "wb_ratio": round(wb_ratio, 4),
        **psd_info,
        "local_detail_index_0_100": local_detail_index,
        "local_detail_subscores": {
            "ridge_0_25": round(s_ridge, 2),
            "channel_0_25": round(s_chan, 2),
            "cliff_slope_0_25": round(s_cliff, 2),
            "roughness_psd_0_25": round(s_rough, 2),
        },
    }


def evaluate_multiscale_terrain(
    obs: np.ndarray,
    sim: np.ndarray,
    dx: float,
    dy: float,
    masks_dict=None,
    anthro_mask=None,
    return_overlays: bool = False,
):
    """
    Evaluate multiscale local terrain detail across all requested partitions (`FIT55`, `DEV20`,
    `N25`, `W45`, `FULL`) strictly separating global elevation metrics from local detail metrics.
    """
    obs_a = np.asarray(obs, dtype=np.float64)
    sim_a = np.asarray(sim, dtype=np.float64)
    if obs_a.shape != sim_a.shape:
        raise ValueError(f"Shape mismatch: obs={obs_a.shape} vs sim={sim_a.shape}")
    ny, nx = obs_a.shape

    if masks_dict is None:
        masks = default_partition_masks(ny, nx, anthro_mask=anthro_mask)
    else:
        masks = {k: np.asarray(v, dtype=bool).reshape(ny, nx) for k, v in masks_dict.items()}

    valid_full = masks.get("FULL", np.ones((ny, nx), dtype=bool)) & np.isfinite(obs_a) & np.isfinite(sim_a)
    obs_f = _fill_invalid_nearest(obs_a, valid_full)
    sim_f = _fill_invalid_nearest(sim_a, valid_full)

    fit_mask = masks.get("FIT55", valid_full)
    b0_surf, b1_surf = _fit_simple_baselines(obs_f, fit_mask, dx, dy)

    # Interior mask (trim 1-cell border to avoid edge-effect artifacts in ridge/channel extraction)
    interior = valid_full.copy()
    if ny >= 6 and nx >= 6:
        interior[0, :] = False; interior[-1, :] = False
        interior[:, 0] = False; interior[:, -1] = False

    acc_obs = compute_d8_accumulation(obs_f, dx, dy)
    acc_sim = compute_d8_accumulation(sim_f, dx, dy)

    area_obs_int = acc_obs[interior] * (dx * dy)
    chan_area_thresh = max(15.0 * dx * dy, float(np.quantile(area_obs_int, 0.92)))

    gy_o, gx_o = np.gradient(obs_f, dy, dx)
    gy_s, gx_s = np.gradient(sim_f, dy, dx)
    slope_obs = np.hypot(gx_o, gy_o)
    slope_sim = np.hypot(gx_s, gy_s)

    relief_full_obs = float(np.max(obs_f[valid_full]) - np.min(obs_f[valid_full]))
    slope_q90_full_obs = float(np.quantile(slope_obs[valid_full], 0.90))
    is_gentle_fan_domain = bool(slope_q90_full_obs < 0.18)

    if is_gentle_fan_domain:
        ridge_obs = _extract_fan_lobe_crown_mask(obs_f, interior)
        ridge_sim = _extract_fan_lobe_crown_mask(sim_f, interior)
    else:
        ridge_obs = _extract_ridge_mask(obs_f, acc_obs, dx, dy, interior, relief_ref=relief_full_obs)
        ridge_sim = _extract_ridge_mask(sim_f, acc_sim, dx, dy, interior, relief_ref=relief_full_obs)
    chan_obs = _extract_channel_mask(acc_obs, dx, dy, interior, chan_area_thresh)
    chan_sim = _extract_channel_mask(acc_sim, dx, dy, interior, chan_area_thresh)

    partitions_out = {}
    for pname, pmask in masks.items():
        rows = np.where(np.any(pmask, axis=1))[0]
        rslice = (int(rows[0]), int(rows[-1]) + 1) if len(rows) >= 6 else (0, ny)
        partitions_out[pname] = _eval_block_detail(
            obs_f, sim_f, acc_obs, acc_sim,
            ridge_obs, ridge_sim, chan_obs, chan_sim,
            slope_obs, slope_sim, b0_surf, b1_surf,
            pmask, dx, dy, row_slice=rslice,
            is_gentle_fan_domain=is_gentle_fan_domain,
        )

    out = {
        "grid": {"nx": nx, "ny": ny, "dx": float(dx), "dy": float(dy)},
        "channel_area_threshold_m2": round(float(chan_area_thresh), 1),
        "ridge_metric_mode": "lobe_crown_axis" if is_gentle_fan_domain else "eberly_bedrock_ridge",
        "partitions": partitions_out,
    }
    if return_overlays:
        out["overlays"] = {
            "obs_filled": obs_f,
            "sim_filled": sim_f,
            "ridge_obs": ridge_obs,
            "ridge_sim": ridge_sim,
            "chan_obs": chan_obs,
            "chan_sim": chan_sim,
            "slope_obs": slope_obs,
            "slope_sim": slope_sim,
            "acc_obs": acc_obs,
            "acc_sim": acc_sim,
        }
    return out
