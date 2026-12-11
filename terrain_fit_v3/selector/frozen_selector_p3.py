"""
Phase-3 Site-Agnostic Frozen FIT-Only Automatic Model Selector (`v3.2`).

Strict Scientific & Anti-Leakage Guarantees:
  1. Immediate poisoning on entry: every pixel outside `fit_mask` is overwritten to `NaN`
     before ANY target analysis, vertical datum alignment (`z0_shift`), global search,
     local polish, or 2-fold internal spatial cross-validation executes.
  2. 100% site-agnostic physical mechanism families (`M0`, `M1_CURVED`, `M1_CAPROCK`,
     `M3_MONOCLINE`, `M4_IMFD_OBLIQUE_FAN`, `M5_DIPPING_IMFD`, `M6_ASYMMETRIC_FAULT_RANGE`)
     with zero-centered Bayesian Gaussian MAP priors (`lambda_prior = 0.015`) on
     along-strike extrapolation gradients, rotation-invariant 4-direction corduroy guard
     (`0/45/90/135 deg`), and scale-invariant multiplicative Occam parsimony.
  3. 3-seed FIT-consensus selection (`seeds = (101, 202, 303)`) ranking candidate mechanism
     families strictly by median `J_p3` inside FIT-55% and reporting full 3-seed spread.
  4. Zero hardcoded local paths, zero target DEM injection, zero geometric morphing.
"""

from concurrent.futures import ProcessPoolExecutor
import hashlib
import math
from pathlib import Path
import sys
import time
import numpy as np
from scipy import ndimage
from scipy.optimize import differential_evolution, minimize

_SELECTOR_DIR = Path(__file__).resolve().parent
_RELEASE_ROOT = _SELECTOR_DIR.parent
_ENGINE_DIR = _RELEASE_ROOT / "engine"
if str(_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(_ENGINE_DIR))

from space_wrapper import (  # noqa: E402
    make_default_config,
    generate_fractal_noise,
    run_simulation,
    compute_d8_acc_fast,
)

SELECTOR_VERSION = "3.2.0-p3-site-agnostic"
LAMBDA_PRIOR = 0.015


def selector_source_sha256() -> str:
    """Return immutable SHA-256 hash of this frozen selector source file."""
    return hashlib.sha256(Path(__file__).resolve().read_bytes()).hexdigest()


def _masked_gaussian(arr: np.ndarray, mask_f: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 1e-6:
        return arr.copy()
    num = ndimage.gaussian_filter(arr * mask_f, sigma=sigma, mode="nearest")
    den = ndimage.gaussian_filter(mask_f, sigma=sigma, mode="nearest")
    return np.where(den > 1e-8, num / np.maximum(den, 1e-8), 0.0)


def _fill_masked_nearest(arr: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    if np.all(valid_mask):
        return arr.copy()
    if not np.any(valid_mask):
        return np.zeros_like(arr)
    _, indices = ndimage.distance_transform_edt(~valid_mask, return_indices=True)
    return arr[tuple(indices)]


def _compute_1d_ns_washboard(z_2d: np.ndarray, dy: float) -> float:
    ny, nx = z_2d.shape
    if ny < 6:
        return 0.0
    sub = z_2d[:, nx // 3 :]
    y = np.arange(ny, dtype=np.float64)[:, None]
    y_c = y - np.mean(y)
    slope = np.sum(y_c * (sub - np.mean(sub, axis=0, keepdims=True)), axis=0, keepdims=True) / max(
        1e-12, float(np.sum(y_c ** 2))
    )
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
    return float(np.sum(pwr[(lam >= lo_m) & (lam <= hi_m)]) / tot)


def _corduroy_2d_sectors(z_2d: np.ndarray, dx: float, dy: float):
    """
    4-direction rotation-invariant 2D FFT corduroy sector powers on eastern 2/3 backslope/plateau
    across spatial wavelengths [max(100, 2.5*h), max(360, 10*h)] m:
      k=0:   0 deg wavevector (N-S stripes)
      k=1:  45 deg wavevector (NW-SE diagonal corduroy)
      k=2:  90 deg wavevector (E-W washboard)
      k=3: 135 deg wavevector (NE-SW diagonal corduroy)
    """
    ny, nx = z_2d.shape
    if ny < 6 or nx < 9:
        return np.zeros(4, dtype=np.float64), 1e-12, 1.0
    sub = z_2d[:, nx // 3 :]
    sy, sx = sub.shape
    h = max(dx, dy)
    yy, xx = np.meshgrid(np.arange(sy, dtype=np.float64), np.arange(sx, dtype=np.float64), indexing="ij")
    A = np.column_stack([np.ones(sy * sx), xx.ravel(), yy.ravel()])
    c, *_ = np.linalg.lstsq(A, sub.ravel(), rcond=None)
    detr = sub - (c[0] + c[1] * xx + c[2] * yy)
    win = np.outer(np.hanning(sy), np.hanning(sx))
    wnorm = float(np.sum(win ** 2))
    F = np.fft.rfft2(detr * win)
    P = np.abs(F) ** 2
    fy = np.fft.fftfreq(sy, d=dy)[:, None]
    fx = np.fft.rfftfreq(sx, d=dx)[None, :]
    fr = np.hypot(fx, fy)
    valid = fr > 0.0
    tot = float(np.sum(P[valid]))
    lam = np.where(valid, 1.0 / np.maximum(fr, 1e-12), np.inf)
    lo_m = max(100.0, 2.5 * h)
    hi_m = max(360.0, 10.0 * h)
    in_band = valid & (lam >= lo_m) & (lam <= hi_m)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0
    p_sec = np.zeros(4, dtype=np.float64)
    for k, ctr in enumerate((0.0, 45.0, 90.0, 135.0)):
        d_ang = np.abs(((ang - ctr + 90.0) % 180.0) - 90.0)
        m = in_band & (d_ang <= 22.5)
        p_sec[k] = float(np.sum(P[m])) if np.any(m) else 0.0
    return p_sec, max(1e-12, tot), 0.5 * (sy * sx) * wnorm


def _compute_4dir_corduroy_ratio(
    obs_2d: np.ndarray,
    sim_2d: np.ndarray,
    dx: float,
    dy: float,
    R_fit=None,
) -> float:
    """
    Rotation-invariant maximum striping ratio across 0/45/90/135 deg 2D FFT sectors plus 1D N-S washboard,
    with a gentle relief-scaled floor (`1.5%` of R_fit) so flat caprock benches are never falsely penalized.
    """
    r_ref = float(R_fit) if R_fit is not None else max(30.0, float(np.max(obs_2d) - np.min(obs_2d)))
    po, to, pscale = _corduroy_2d_sectors(obs_2d, dx, dy)
    ps, ts, _ = _corduroy_2d_sectors(sim_2d, dx, dy)
    rms_floor = max(1.0, 0.015 * r_ref)
    tot_floor = pscale * (rms_floor ** 2)
    fo = np.maximum(0.04, po / to)
    fs = ps / max(ts, tot_floor)
    wb_2d = float(np.max(fs / fo))
    wb_1d = float(_compute_1d_ns_washboard(sim_2d, dy) / max(0.03, _compute_1d_ns_washboard(obs_2d, dy)))
    return float(max(wb_2d, wb_1d))


class FitDetailTarget:
    """
    Strictly FIT-only multiscale morphology target.
    ALL cells outside `[r0, r1)` or non-finite in `dem_poisoned` are never accessed.
    """

    def __init__(
        self,
        dem_poisoned: np.ndarray,
        dx: float,
        dy: float,
        r0: int,
        r1: int,
        R_ref_override=None,
        is_gentle_override=None,
        fast_coarse: bool = False,
    ):
        ny_full, nx = dem_poisoned.shape
        self.nx = int(nx)
        self.ny_full = int(ny_full)
        self.r0 = int(r0)
        self.r1 = int(r1)
        self.dx = float(dx)
        self.dy = float(dy)
        self.Lx = nx * dx
        self.Ly = ny_full * dy
        self.fast_coarse = bool(fast_coarse)
        h = max(dx, dy)

        obs_blk = np.array(dem_poisoned[self.r0 : self.r1, :], dtype=np.float64, copy=True)
        self.mask = np.isfinite(obs_blk)
        if not np.any(self.mask):
            raise ValueError(f"Empty finite FIT mask in rows [{self.r0}, {self.r1})")
        self.mask_f = self.mask.astype(np.float64)
        obs_safe = np.where(self.mask, obs_blk, 0.0)
        self.obs_filled = _fill_masked_nearest(obs_safe, self.mask)
        self.obs_m = obs_blk[self.mask]

        self.z_min = float(np.min(self.obs_m))
        self.z_max = float(np.max(self.obs_m))
        self.z_mean = float(np.mean(self.obs_m))
        self.R_local = max(30.0, self.z_max - self.z_min)
        self.R_fit = float(R_ref_override) if R_ref_override is not None else self.R_local

        col_cnt = np.sum(self.mask_f, axis=0)
        self.valid_cols = col_cnt > 0.5
        self.col_cnt = np.maximum(col_cnt, 1.0)
        self.prof_obs = np.where(self.valid_cols, np.sum(obs_safe, axis=0) / self.col_cnt, 0.0)

        # 9-pt bimodal cliff-and-bench slope quantiles + flat-bench fraction strictly inside FIT-55%
        self.sq_grid = np.array([0.10, 0.25, 0.40, 0.55, 0.70, 0.82, 0.90, 0.95, 0.98], dtype=np.float64)
        gy0, gx0 = np.gradient(self.obs_filled, dy, dx)
        s0_m = np.hypot(gx0, gy0)[self.mask]
        self.slope_q_obs = np.quantile(s0_m, self.sq_grid)
        self.slope_mean_obs = max(0.04, float(np.mean(s0_m)))
        self.bench_frac_obs = float(np.mean(s0_m <= 0.08))
        self.is_gentle_fan = (
            bool(is_gentle_override) if is_gentle_override is not None else bool(self.slope_q_obs[-3] < 0.18)
        )

        self.sig_g1 = max(90.0, 2.2 * h) / h
        self.sig_g2 = max(180.0, 4.5 * h) / h
        o_g1 = _masked_gaussian(obs_safe, self.mask_f, self.sig_g1)
        o_g2 = _masked_gaussian(obs_safe, self.mask_f, self.sig_g2)
        self.gy1_obs, self.gx1_obs = np.gradient(o_g1, dy, dx)
        self.gy2_obs, self.gx2_obs = np.gradient(o_g2, dy, dx)
        self.g1_scale = max(0.03, float(np.mean(np.hypot(self.gx1_obs[self.mask], self.gy1_obs[self.mask]))))
        self.g2_scale = max(0.03, float(np.mean(np.hypot(self.gx2_obs[self.mask], self.gy2_obs[self.mask]))))

        self.fit_scarp_x0_frac, self.fit_scarp_strike_deg = self._estimate_escarpment_line()
        self.sy_prior_center = self._estimate_plateau_sy_center()

        self.tpi_sigmas = [max(60.0, 1.5 * h) / h, max(150.0, 3.5 * h) / h, max(300.0, 7.0 * h) / h]
        self.tpi_obs_m = []
        self.tpi_obs_std = []
        for sg in self.tpi_sigmas:
            tp = (obs_safe - _masked_gaussian(obs_safe, self.mask_f, sg))[self.mask]
            self.tpi_obs_m.append(tp)
            self.tpi_obs_std.append(max(0.25, float(np.std(tp))))

        # FIT-only blurred ridge skeleton target
        self.sig_ridge = max(90.0, 2.2 * h) / h
        tpi_r = self.obs_filled - ndimage.gaussian_filter(self.obs_filled, sigma=self.sig_ridge, mode="nearest")
        lap_r = ndimage.laplace(self.obs_filled)
        r_thr = float(np.quantile(tpi_r[self.mask], 0.88))
        r_bin_o = (self.mask & (tpi_r >= r_thr) & (lap_r < 0.0)).astype(np.float64)
        self.ridge_blur_obs = ndimage.gaussian_filter(r_bin_o, sigma=1.5, mode="nearest")[self.mask]
        self.ridge_norm_obs = max(1e-6, float(np.sum(self.ridge_blur_obs)))

        # FIT-only blurred drainage & channel skeleton target
        self.sig_d1 = max(90.0, 2.2 * h) / h
        self.sig_d2 = max(150.0, 4.0 * h) / h
        acc_o = np.log1p(compute_d8_acc_fast(self.obs_filled, dx, dy))
        self.la1_obs_m = ndimage.gaussian_filter(acc_o, sigma=self.sig_d1, mode="nearest")[self.mask]
        self.la2_obs_m = ndimage.gaussian_filter(acc_o, sigma=self.sig_d2, mode="nearest")[self.mask]
        c_thr = float(np.quantile(acc_o[self.mask], 0.88))
        c_bin_o = (self.mask & (acc_o >= c_thr)).astype(np.float64)
        self.chan_blur_obs = ndimage.gaussian_filter(c_bin_o, sigma=1.5, mode="nearest")[self.mask]
        self.chan_norm_obs = max(1e-6, float(np.sum(self.chan_blur_obs)))

        self.q_grid = np.linspace(0.0, 1.0, 21)
        self.hyp_obs = np.quantile(self.obs_m, self.q_grid)
        self.wb_obs = max(0.03, _compute_1d_ns_washboard(self.obs_filled, dy))

        # Precompute 4-direction rotation-invariant 2D corduroy geometry on eastern 2/3 of FIT block
        nry, nrx = self.obs_filled.shape
        self._wb_c0 = nrx // 3
        wb_sub_o = self.obs_filled[:, self._wb_c0 :]
        wsy, wsx = wb_sub_o.shape
        self._wb_has_2d = (wsy >= 6 and wsx >= 6)
        if self._wb_has_2d:
            wyy, wxx = np.meshgrid(np.arange(wsy, dtype=np.float64), np.arange(wsx, dtype=np.float64), indexing="ij")
            wA = np.column_stack([np.ones(wsy * wsx), wxx.ravel(), wyy.ravel()])
            self._wb_pinv = np.linalg.pinv(wA)
            self._wb_xx = wxx
            self._wb_yy = wyy
            self._wb_win = np.outer(np.hanning(wsy), np.hanning(wsx))
            self._wb_pscale = 0.5 * (wsy * wsx) * float(np.sum(self._wb_win ** 2))
            self._wb_tot_floor = self._wb_pscale * (max(1.0, 0.015 * self.R_fit) ** 2)
            wfy = np.fft.fftfreq(wsy, d=dy)[:, None]
            wfx = np.fft.rfftfreq(wsx, d=dx)[None, :]
            wfr = np.hypot(wfx, wfy)
            self._wb_valid = wfr > 0.0
            wlam = np.where(self._wb_valid, 1.0 / np.maximum(wfr, 1e-12), np.inf)
            wband = self._wb_valid & (wlam >= max(100.0, 2.5 * h)) & (wlam <= max(360.0, 10.0 * h))
            wang = np.degrees(np.arctan2(wfy, wfx)) % 180.0
            self._wb_sec_masks = []
            for ctr in (0.0, 45.0, 90.0, 135.0):
                d_ang = np.abs(((wang - ctr + 90.0) % 180.0) - 90.0)
                self._wb_sec_masks.append(wband & (d_ang <= 22.5))
            po_s, to_s = self._eval_wb_2d_sectors(self.obs_filled)
            self._wb_obs_4dir = np.maximum(0.04, po_s / max(1e-12, to_s))
        else:
            self._wb_obs_4dir = np.full(4, 0.04, dtype=np.float64)

        # 2D radial PSD geometry on FIT block (4 octave bins in local [max(60,2h), max(250,6h)] m)
        yy, xx = np.meshgrid(np.arange(nry, dtype=np.float64), np.arange(nrx, dtype=np.float64), indexing="ij")
        self._psd_A = np.column_stack([np.ones(nry * nrx), xx.ravel(), yy.ravel()])
        self._psd_pinv = np.linalg.pinv(self._psd_A)
        self._psd_xx = xx
        self._psd_yy = yy
        self._psd_win = np.outer(np.hanning(nry), np.hanning(nrx))
        self._psd_wnorm = max(1e-12, float(np.sum(self._psd_win ** 2)))
        fy = np.fft.fftfreq(nry, d=dy)[:, None]
        fx = np.fft.rfftfreq(nrx, d=dx)[None, :]
        fr = np.hypot(fx, fy)
        lam = np.where(fr > 0.0, 1.0 / np.maximum(fr, 1e-12), np.inf)
        lo_m = max(60.0, 2.0 * h)
        hi_m = max(250.0, 6.0 * h)
        edges = np.geomspace(lo_m, hi_m, 5)
        self._psd_masks = []
        # Robustly Winsorize >4.5*MAD localized 1-pixel outlier pits before 2D FFT so a single
        # man-made quarry/culvert inside FIT cannot distort the natural terrain PSD target.
        sm_hp = ndimage.gaussian_filter(self.obs_filled, sigma=1.5, mode="nearest")
        hp = self.obs_filled - sm_hp
        mad_hp = max(0.25, 1.4826 * float(np.median(np.abs(hp - np.median(hp)))))
        obs_psd_clean = sm_hp + np.clip(hp, -4.5 * mad_hp, 4.5 * mad_hp)
        p_o = self._compute_psd2d(obs_psd_clean)
        self._psd_obs_bins = []
        for k in range(4):
            mb = (fr > 0.0) & (lam >= edges[k]) & (lam < edges[k + 1])
            if np.any(mb):
                self._psd_masks.append(mb)
                self._psd_obs_bins.append(max(1e-6, float(np.mean(p_o[mb]))))

    def _eval_wb_2d_sectors(self, z_blk: np.ndarray):
        sub = z_blk[:, self._wb_c0 :]
        c = self._wb_pinv @ sub.ravel()
        detr = sub - (c[0] + c[1] * self._wb_xx + c[2] * self._wb_yy)
        P = np.abs(np.fft.rfft2(detr * self._wb_win)) ** 2
        tot = max(1e-12, float(np.sum(P[self._wb_valid])))
        p_sec = np.array([float(np.sum(P[m])) if np.any(m) else 0.0 for m in self._wb_sec_masks], dtype=np.float64)
        return p_sec, tot

    def _compute_psd2d(self, z_blk: np.ndarray) -> np.ndarray:
        c = self._psd_pinv @ z_blk.ravel()
        detr = z_blk - (c[0] + c[1] * self._psd_xx + c[2] * self._psd_yy)
        F = np.fft.rfft2(detr * self._psd_win)
        return (np.abs(F) ** 2) / self._psd_wnorm

    def _estimate_escarpment_line(self):
        """
        100% site-agnostic FIT-only dominant escarpment line via mid-elevation contour
        (`z_mid = 0.5*(q15 + q85)`) first West-to-East crossing + IRLS fit.
        Used strictly for 30% soft initial DE seeding (NEVER clamps search bounds!).
        """
        n_rows = self.r1 - self.r0
        if n_rows < 6 or self.nx < 12:
            return 0.28, 0.0
        sm = ndimage.gaussian_filter(self.obs_filled, sigma=2.0, mode="nearest")
        z_lo = float(np.quantile(sm[self.mask], 0.15))
        z_hi = float(np.quantile(sm[self.mask], 0.85))
        if (z_hi - z_lo) < 15.0:
            return 0.28, 0.0
        z_mid = 0.5 * (z_lo + z_hi)
        ys, xs = [], []
        for jl in range(1, n_rows - 1):
            row = sm[jl, :]
            crossings = np.where((row[:-1] <= z_mid) & (row[1:] >= z_mid))[0]
            if len(crossings) == 0:
                continue
            i0 = int(crossings[0])
            frac = (z_mid - row[i0]) / max(1e-6, row[i0 + 1] - row[i0])
            xs.append((i0 + frac + 0.5) * self.dx)
            ys.append((self.r0 + jl + 0.5) * self.dy)
        if len(xs) < 4:
            return 0.28, 0.0
        ys_a = np.array(ys)
        xs_a = np.array(xs)
        dy_c = ys_a - 0.5 * self.Ly
        w = np.ones_like(xs_a)
        x0, ts = float(np.median(xs_a)), 0.0
        for _ in range(5):
            A = np.column_stack([np.ones_like(dy_c), dy_c])
            try:
                sol, *_ = np.linalg.lstsq(A * w[:, None], xs_a * w, rcond=None)
                x0, ts = float(sol[0]), float(sol[1])
            except np.linalg.LinAlgError:
                break
            res = np.abs(xs_a - (x0 + ts * dy_c))
            w = 1.0 / np.maximum(1.0, res / (1.5 * max(30.0, float(np.median(res)))))
        return float(np.clip(x0 / self.Lx, 0.08, 0.48)), float(np.clip(math.degrees(math.atan(ts)), -28.0, 28.0))

    def _estimate_plateau_sy_center(self) -> float:
        """
        Estimate regional N-S plateau slope strictly inside eastern calm cells of FIT-55%.
        Only activates when the eastern half is genuinely gentle (`|sx_east| < 0.08`, e.g.,
        mesa plateau / cuesta dip-slope / piedmont fan); returns 0.0 on steep double-sided horsts.
        """
        n_rows = self.r1 - self.r0
        e_start = int(0.55 * self.nx)
        if n_rows < 6 or (self.nx - e_start) < 6:
            return 0.0
        east = self.obs_filled[:, e_start:]
        m_east = self.mask[:, e_start:]
        if int(np.sum(m_east)) < 25:
            return 0.0
        gy_e, gx_e = np.gradient(east, self.dy, self.dx)
        s_e = np.hypot(gx_e, gy_e)
        calm_e = m_east & (s_e <= float(np.quantile(s_e[m_east], 0.65)))
        if int(np.sum(calm_e)) < 20:
            calm_e = m_east
        yy_e, xx_e = np.meshgrid(
            (self.r0 + np.arange(n_rows) + 0.5) * self.dy,
            (np.arange(e_start, self.nx) + 0.5) * self.dx,
            indexing="ij",
        )
        Ae = np.column_stack([np.ones(int(np.sum(calm_e))), xx_e[calm_e], yy_e[calm_e]])
        try:
            sol, *_ = np.linalg.lstsq(Ae, east[calm_e], rcond=None)
            sx_e, sy_e = float(sol[1]), float(sol[2])
        except np.linalg.LinAlgError:
            return 0.0
        if abs(sx_e) >= 0.08:
            return 0.0
        return float(np.clip(sy_e, -0.012, 0.012))

    def evaluate_loss(self, sim_full: np.ndarray, fixed_z0_shift=None):
        if not np.all(np.isfinite(sim_full)):
            return 10.0, 0.0, {}

        sim_blk_raw = sim_full[self.r0 : self.r1, :]
        z0_shift = (
            float(np.mean(self.obs_m - sim_blk_raw[self.mask]))
            if fixed_z0_shift is None
            else float(fixed_z0_shift)
        )
        sim_blk = sim_blk_raw + z0_shift
        sim_m = sim_blk[self.mask]
        dz = sim_m - self.obs_m

        L_z = float(np.sqrt(np.mean(dz * dz))) / self.R_fit
        sim_safe = np.where(self.mask, sim_blk, 0.0)
        prof_sim = np.where(self.valid_cols, np.sum(sim_safe, axis=0) / self.col_cnt, 0.0)
        L_prof = float(np.sqrt(np.mean((prof_sim[self.valid_cols] - self.prof_obs[self.valid_cols]) ** 2))) / self.R_fit

        gy0_s, gx0_s = np.gradient(sim_blk, self.dy, self.dx)
        s0_s_m = np.hypot(gx0_s, gy0_s)[self.mask]
        L_sq = float(np.mean(np.abs(np.quantile(s0_s_m, self.sq_grid) - self.slope_q_obs))) / self.slope_mean_obs

        s_g1 = _masked_gaussian(sim_safe, self.mask_f, self.sig_g1)
        s_g2 = _masked_gaussian(sim_safe, self.mask_f, self.sig_g2)
        gy1_s, gx1_s = np.gradient(s_g1, self.dy, self.dx)
        gy2_s, gx2_s = np.gradient(s_g2, self.dy, self.dx)
        e_g1 = (
            np.sqrt(np.mean((gx1_s[self.mask] - self.gx1_obs[self.mask]) ** 2 + (gy1_s[self.mask] - self.gy1_obs[self.mask]) ** 2))
            / self.g1_scale
        )
        e_g2 = (
            np.sqrt(np.mean((gx2_s[self.mask] - self.gx2_obs[self.mask]) ** 2 + (gy2_s[self.mask] - self.gy2_obs[self.mask]) ** 2))
            / self.g2_scale
        )
        L_grad = float(0.5 * e_g1 + 0.5 * e_g2)

        amp_errs, corr_errs = [], []
        for idx, sg in enumerate(self.tpi_sigmas):
            tp_s = (sim_safe - _masked_gaussian(sim_safe, self.mask_f, sg))[self.mask]
            std_s = float(np.std(tp_s))
            ratio = (std_s + 1e-3) / (self.tpi_obs_std[idx] + 1e-3)
            if not (self.is_gentle_fan and idx == 0):
                amp_errs.append(abs(math.log(max(ratio, 1e-3))))
            if idx >= 1:
                r = float(np.corrcoef(tp_s, self.tpi_obs_m[idx])[0, 1]) if std_s > 1e-6 else 0.0
                corr_errs.append(0.5 * (1.0 - (r if np.isfinite(r) else 0.0)))
        L_tpi = float(0.50 * np.mean(amp_errs) + 0.50 * np.mean(corr_errs))

        # FIT-only blurred ridge skeleton Dice loss (suppressed on gentle unfaulted fans)
        if self.is_gentle_fan:
            L_ridge = 0.0
        else:
            tpi_rs = sim_blk - ndimage.gaussian_filter(sim_blk, sigma=self.sig_ridge, mode="nearest")
            lap_rs = ndimage.laplace(sim_blk)
            r_thr_s = float(np.quantile(tpi_rs[self.mask], 0.88))
            r_bin_s = (self.mask & (tpi_rs >= r_thr_s) & (lap_rs < 0.0)).astype(np.float64)
            rb_s = ndimage.gaussian_filter(r_bin_s, sigma=1.5, mode="nearest")[self.mask]
            r_dice = (2.0 * float(np.sum(np.minimum(rb_s, self.ridge_blur_obs)))) / max(
                1e-6, float(np.sum(rb_s)) + self.ridge_norm_obs
            )
            L_ridge = 1.0 - float(np.clip(r_dice, 0.0, 1.0))

        # FIT-only blurred drainage logA + channel skeleton F1 loss
        acc_s = np.log1p(compute_d8_acc_fast(sim_blk, self.dx, self.dy))
        la1_s = ndimage.gaussian_filter(acc_s, sigma=self.sig_d1, mode="nearest")[self.mask]
        la2_s = ndimage.gaussian_filter(acc_s, sigma=self.sig_d2, mode="nearest")[self.mask]
        r_d1 = float(np.corrcoef(la1_s, self.la1_obs_m)[0, 1]) if np.std(la1_s) > 1e-6 else 0.0
        r_d2 = float(np.corrcoef(la2_s, self.la2_obs_m)[0, 1]) if np.std(la2_s) > 1e-6 else 0.0
        r_d1 = r_d1 if np.isfinite(r_d1) else 0.0
        r_d2 = r_d2 if np.isfinite(r_d2) else 0.0
        c_thr_s = float(np.quantile(acc_s[self.mask], 0.88))
        c_bin_s = (self.mask & (acc_s >= c_thr_s)).astype(np.float64)
        cb_s = ndimage.gaussian_filter(c_bin_s, sigma=1.5, mode="nearest")[self.mask]
        c_dice = (2.0 * float(np.sum(np.minimum(cb_s, self.chan_blur_obs)))) / max(
            1e-6, float(np.sum(cb_s)) + self.chan_norm_obs
        )
        L_drain = 0.50 * (0.25 * (1.0 - r_d1) + 0.25 * (1.0 - r_d2)) + 0.50 * (1.0 - float(np.clip(c_dice, 0.0, 1.0)))

        L_hyp = float(np.mean(np.abs(np.quantile(sim_m, self.q_grid) - self.hyp_obs))) / self.R_fit

        # Active 4-direction rotation-invariant corduroy + 1D N-S washboard guard (strictly FIT-55%!)
        wb_1d_ratio = float(_compute_1d_ns_washboard(sim_blk, self.dy) / self.wb_obs)
        if self._wb_has_2d:
            ps_4, ts_4 = self._eval_wb_2d_sectors(sim_blk)
            fs_4 = ps_4 / max(ts_4, self._wb_tot_floor)
            wb_2d_ratio = float(np.max(fs_4 / self._wb_obs_4dir))
        else:
            wb_2d_ratio = 0.0
        wb_ratio = float(max(wb_1d_ratio, wb_2d_ratio))
        L_spec = float(min(4.0, max(0.0, wb_ratio - 1.25) ** 1.5))

        # Symmetric 60-250 m local 2D PSD fidelity + explicit excess-roughness guard + flat-bench fidelity (strictly FIT-55%!)
        if self._psd_masks:
            p_s = self._compute_psd2d(sim_blk)
            log_ratios = []
            for mb, po_b in zip(self._psd_masks, self._psd_obs_bins):
                ps_b = max(1e-6, float(np.mean(p_s[mb])))
                log_ratios.append(0.5 * math.log(ps_b / po_b))
            L_psd_loc = float(np.mean([min(1.2, abs(lr)) for lr in log_ratios]))
            amp_ratio_mean = math.exp(float(np.mean(log_ratios)))
            L_psd_excess = max(0.0, math.log(max(1e-3, amp_ratio_mean) / 1.25)) ** 1.5
        else:
            L_psd_loc = 0.0
            L_psd_excess = 0.0

        L_bench = abs(float(np.mean(s0_s_m <= 0.08)) - self.bench_frac_obs)

        if self.is_gentle_fan:
            L_tot = (
                0.38 * L_z
                + 0.14 * L_prof
                + 0.14 * L_sq
                + 0.10 * L_grad
                + 0.07 * L_tpi
                + 0.06 * L_drain
                + 0.06 * L_hyp
                + 0.025 * L_psd_loc
                + 0.09 * L_psd_excess
                + 0.09 * L_spec
            )
        else:
            L_tot = (
                0.29 * L_z
                + 0.11 * L_prof
                + 0.13 * L_sq
                + 0.09 * L_grad
                + 0.07 * L_tpi
                + 0.07 * L_ridge
                + 0.06 * L_drain
                + 0.05 * L_hyp
                + 0.05 * L_bench
                + 0.045 * L_psd_loc
                + 0.05 * L_psd_excess
                + 0.09 * L_spec
            )

        return float(L_tot), float(z0_shift), {
            "L_z": round(L_z, 5),
            "L_prof": round(L_prof, 5),
            "L_sq": round(L_sq, 5),
            "L_grad": round(L_grad, 5),
            "L_tpi": round(L_tpi, 5),
            "L_ridge": round(L_ridge, 5),
            "L_drain": round(L_drain, 5),
            "L_hyp": round(L_hyp, 5),
            "L_bench": round(L_bench, 5),
            "L_psd_loc": round(L_psd_loc, 5),
            "L_psd_excess": round(L_psd_excess, 5),
            "L_spec": round(L_spec, 5),
            "wb_ratio": round(wb_ratio, 4),
            "wb_2d_4dir": round(wb_2d_ratio, 4),
            "wb_1d_ns": round(wb_1d_ratio, 4),
        }


def compute_map_prior_penalty(
    params: dict,
    model_name: str,
    Lx: float,
    Ly: float,
    sy_center: float = 0.0,
) -> float:
    """
    100% site-agnostic Bayesian Gaussian MAP prior on along-strike extrapolation gradients
    and regional tilts (`v3.1`, `LAMBDA_PRIOR = 0.015`). `sy` centers on FIT-55% gentle-plateau
    estimate `sy_center` (`0.0` on steep double-sided horsts).
    """
    pen = 0.0
    sigma_sy = 0.008 if model_name in ("M6_ASYMMETRIC_FAULT_RANGE", "M0_DIFFUSION") else 0.006
    if "sy" in params:
        pen += ((float(params["sy"]) - float(sy_center)) / sigma_sy) ** 2
    if "sy_hw" in params:
        pen += (float(params["sy_hw"]) / 0.015) ** 2
    if "g_y" in params:
        pen += (float(params["g_y"]) / 0.08) ** 2
    if "lith_plunge_deg" in params:
        pen += (float(params["lith_plunge_deg"]) / 2.5) ** 2
    if "lith_kappa" in params:
        pen += (float(params["lith_kappa"]) / 8.0e-5) ** 2
    if "kappa_f" in params:
        pen += (float(params["kappa_f"]) / 1.5e-4) ** 2
    if "range_east_dstrike_deg" in params:
        pen += (float(params["range_east_dstrike_deg"]) / 15.0) ** 2
    if "inflow_front_strike_deg" in params:
        pen += (float(params["inflow_front_strike_deg"]) / 15.0) ** 2
    return float(LAMBDA_PRIOR * pen)


def _domain_bc(domain_class: str):
    if domain_class == "open_we":
        return 3, 0  # West + East fixed base-level outlets
    if domain_class == "open_w_fan":
        return 1, 2  # West open free-slope distal fan outlet
    return 1, 0  # Default open_w: West Dirichlet base-level outlet


def get_model_spec(model_name: str, target: FitDetailTarget, domain_class: str, fixed_seed: int = 101):
    """
    Return `(param_names, bounds, unpack_fn)` for a 100% site-agnostic mechanism family.
    All geometric bounds scale strictly from domain dimensions `(Lx, Ly)` and FIT-55% `R_fit` / `fit_scarp`.
    """
    Lx, Ly = target.Lx, target.Ly
    R_fit = target.R_fit
    x_est = target.fit_scarp_x0_frac
    s_est = target.fit_scarp_strike_deg
    outlet_mask, bc_mode = _domain_bc(domain_class)

    x_lo = 0.06
    x_hi = 0.55
    s_lo = -35.0
    s_hi = 35.0

    if model_name == "M0_DIFFUSION":
        names = ["sx", "sy", "log10_Kr", "log10_Vs", "log10_Ac", "log10_D", "S_crit"]
        bounds = [
            (-0.02, 0.14),
            (-0.02, 0.02),
            (-6.5, -3.8),
            (-0.6, 1.0),
            (3.2, 4.9),
            (-2.5, -1.2),
            (0.68, 1.15),
        ]

        def unpack(u, nx, ny, dx, dy, n_steps):
            c = make_default_config(nx, ny, dx, dy, n_steps=n_steps, duration_yr=1.0e6)
            c.outlet_mask = outlet_mask
            c.bc_mode = bc_mode
            c.routing_mode = 3
            c.mfd_p = 1.5
            c.mfd_p_chan = 10.0
            c.A_trans = 4.0e4
            c.mech_id = 0
            c.z0 = target.z_mean
            c.noise_rms = min(1.5, 0.003 * R_fit)
            c.sx = float(u[0])
            c.sy = float(u[1])
            c.K_r = 10.0 ** float(u[2])
            c.K_s = 1.5 * c.K_r
            c.V_settle = 10.0 ** float(u[3])
            c.A_crit = 10.0 ** float(u[4])
            c.D_hill = 10.0 ** float(u[5])
            c.S_crit = float(u[6])
            c.joint_seed = int(fixed_seed)
            p = {
                "sx": c.sx, "sy": c.sy, "K_r": c.K_r, "V_settle": c.V_settle,
                "A_crit": c.A_crit, "D_hill": c.D_hill, "S_crit": c.S_crit,
                "noise_rms": c.noise_rms,
            }
            return c, p

        return names, bounds, unpack

    if model_name == "M1_CURVED_FAULT":
        # Exact k = 17 DOFs (identical parity with M1_CAPROCK_FAULT!)
        W_lo = max(140.0, 0.50 * R_fit)
        W_hi = min(2800.0, 2.50 * R_fit)
        names = [
            "sx", "sy", "sy_hw", "log10_Kr", "log10_Vs", "log10_Ac", "log10_D",
            "S_crit", "mfd_p", "W_tot", "x0_frac", "strike_deg", "kappa_f",
            "dip_deg", "g_y", "u_fw", "joint_amp",
        ]
        bounds = [
            (-0.01, 0.045),
            (-0.02, 0.02),
            (-0.045, 0.045),
            (-6.4, -3.9),
            (-0.6, 0.9),
            (3.3, 4.9),
            (-2.4, -1.35),
            (0.68, 1.15),
            (1.1, 2.2),
            (W_lo, W_hi),
            (x_lo, x_hi),
            (s_lo, s_hi),
            (-2.2e-4, 2.2e-4),
            (38.0, 76.0),
            (-0.25, 0.25),
            (-0.02, 0.04),
            (0.0, 0.10),
        ]

        def unpack(u, nx, ny, dx, dy, n_steps):
            c = make_default_config(nx, ny, dx, dy, n_steps=n_steps, duration_yr=1.0e6)
            c.outlet_mask = outlet_mask
            c.bc_mode = bc_mode
            c.routing_mode = 3
            c.mfd_p_chan = 12.0
            c.A_trans = 3.0e4
            c.mech_id = 1
            c.z0 = target.z_min
            c.noise_rms = 1.5
            c.sx = float(u[0])
            c.sy = float(u[1])
            c.sy_hw = float(u[2])
            c.K_r = 10.0 ** float(u[3])
            c.K_s = 1.5 * c.K_r
            c.V_settle = 10.0 ** float(u[4])
            c.A_crit = 10.0 ** float(u[5])
            c.D_hill = 10.0 ** float(u[6])
            c.S_crit = float(u[7])
            c.mfd_p = float(u[8])
            c.W_tot = float(u[9])
            c.x0_m = float(u[10]) * Lx
            c.strike_deg = float(u[11])
            c.kappa_f = float(u[12])
            c.dip_deg = float(u[13])
            c.g_y = float(u[14])
            c.u_fw = float(u[15])
            c.joint_amp = float(u[16])
            c.joint_angle_deg = 45.0
            c.joint_lambda_m = 200.0
            c.joint_seed = int(fixed_seed)
            p = {
                "sx": c.sx, "sy": c.sy, "sy_hw": c.sy_hw, "K_r": c.K_r, "V_settle": c.V_settle,
                "A_crit": c.A_crit, "D_hill": c.D_hill, "S_crit": c.S_crit, "mfd_p": c.mfd_p,
                "W_tot": c.W_tot, "x0_frac": float(u[10]), "strike_deg": c.strike_deg,
                "kappa_f": c.kappa_f, "dip_deg": c.dip_deg, "g_y": c.g_y, "u_fw": c.u_fw,
                "joint_amp": c.joint_amp,
            }
            return c, p

        return names, bounds, unpack

    if model_name == "M1_CAPROCK_FAULT":
        # Exact k = 17 DOFs (parsimonious sub-horizontal 2-caprock plateau fault; exact parity with M1_CURVED!)
        W_lo = max(160.0, 0.55 * R_fit)
        W_hi = min(2400.0, 2.20 * R_fit)
        names = [
            "sx", "sy", "sy_hw", "log10_Khard1", "log10_Rsoft", "log10_Ac", "log10_D",
            "S_crit", "mfd_p", "W_tot", "x0_frac", "strike_deg", "kappa_f",
            "g_y", "lith_top_rel", "lith_thick", "joint_amp",
        ]
        bounds = [
            (-0.01, 0.035),
            (-0.02, 0.02),
            (-0.045, 0.045),
            (-7.0, -5.6),       # Decoupled K_hard1 in [1e-7, 2.5e-6]
            (1.08, 2.08),       # Stabilized R_soft = K_soft/K_hard1 in [12, 120]
            (3.4, 4.9),
            (-2.4, -1.45),
            (0.68, 1.15),
            (1.1, 2.2),
            (W_lo, W_hi),
            (x_lo, x_hi),
            (s_lo, s_hi),
            (-2.2e-4, 2.2e-4),
            (-0.22, 0.22),
            (-8.0, 28.0),
            (45.0, 155.0),
            (0.0, 0.10),
        ]

        def unpack(u, nx, ny, dx, dy, n_steps):
            c = make_default_config(nx, ny, dx, dy, n_steps=n_steps, duration_yr=1.0e6)
            c.outlet_mask = outlet_mask
            c.bc_mode = bc_mode
            c.routing_mode = 3
            c.mfd_p_chan = 12.0
            c.A_trans = 3.0e4
            c.mech_id = 1
            c.z0 = target.z_min
            c.noise_rms = 1.5
            c.sx = float(u[0])
            c.sy = float(u[1])
            c.sy_hw = float(u[2])
            K_hard1 = 10.0 ** float(u[3])
            R_soft = 10.0 ** float(u[4])
            c.K_r = min(1.2e-3, K_hard1 * R_soft)
            c.K_s = max(1.5e-5, 0.5 * c.K_r)
            c.V_settle = 1.8
            c.A_crit = 10.0 ** float(u[5])
            c.D_hill = 10.0 ** float(u[6])
            c.S_crit = float(u[7])
            c.mfd_p = float(u[8])
            c.W_tot = float(u[9])
            c.x0_m = float(u[10]) * Lx
            c.strike_deg = float(u[11])
            c.kappa_f = float(u[12])
            c.dip_deg = 62.0
            c.g_y = float(u[13])
            c.u_fw = 0.0
            # Stacked 2-caprock horizontal plateau stratigraphy (H2 log-space + cliff-talus diffusion)
            lith_top_rel = float(u[14])
            lith_thick = float(u[15])
            c.lith_mode = 2
            c.lith_log_blend = 1
            c.cliff_diff_enable = 1
            c.S_cliff = 1.30
            c.cliff_D_gamma = 0.25
            c.lith_K_ratio = max(1e-4, K_hard1 / max(1e-12, c.K_r))
            c.lith_z_mid = -lith_top_rel - 0.5 * lith_thick
            c.lith_thick = lith_thick
            c.lith_dip_deg = 0.0
            c.lith_strike_deg = 0.0
            c.lith_kappa = 0.0
            c.lith_plunge_y = 0.0
            c.lith_trans_w = 10.0
            c.lith_x0_m = c.x0_m
            # Coupled secondary lower resistant bench
            c.lith2_z_offset = -2.1 * lith_thick
            c.lith2_thick = 0.55 * lith_thick
            c.lith2_K_ratio = min(0.5, 1.5 * c.lith_K_ratio)
            c.joint_amp = float(u[16])
            c.joint_angle_deg = 45.0
            c.joint_lambda_m = 200.0
            c.joint_seed = int(fixed_seed)
            p = {
                "sx": c.sx, "sy": c.sy, "sy_hw": c.sy_hw, "K_hard1": K_hard1, "R_soft": R_soft,
                "A_crit": c.A_crit, "D_hill": c.D_hill, "S_crit": c.S_crit, "mfd_p": c.mfd_p,
                "W_tot": c.W_tot, "x0_frac": float(u[10]), "strike_deg": c.strike_deg,
                "kappa_f": c.kappa_f, "g_y": c.g_y, "lith_top_rel": lith_top_rel,
                "lith_thick": lith_thick, "joint_amp": c.joint_amp,
            }
            return c, p

        return names, bounds, unpack

    if model_name == "M3_MONOCLINE":
        W_lo = max(140.0, 0.50 * R_fit)
        W_hi = min(2400.0, 2.50 * R_fit)
        names = [
            "sx", "sy", "sy_hw", "log10_Kr", "log10_Vs", "log10_Ac", "log10_D",
            "S_crit", "mfd_p", "W_tot", "x0_frac", "strike_deg", "kappa_f",
            "hinge_w", "g_y", "u_fw", "joint_amp",
        ]
        bounds = [
            (-0.01, 0.045),
            (-0.02, 0.02),
            (-0.045, 0.045),
            (-6.4, -3.9),
            (-0.6, 0.9),
            (3.3, 4.9),
            (-2.4, -1.35),
            (0.68, 1.15),
            (1.1, 2.2),
            (W_lo, W_hi),
            (x_lo, x_hi),
            (s_lo, s_hi),
            (-2.2e-4, 2.2e-4),
            (max(80.0, 0.04 * Lx), min(1200.0, 0.35 * Lx)),
            (-0.25, 0.25),
            (-0.02, 0.04),
            (0.0, 0.10),
        ]

        def unpack(u, nx, ny, dx, dy, n_steps):
            c = make_default_config(nx, ny, dx, dy, n_steps=n_steps, duration_yr=1.0e6)
            c.outlet_mask = outlet_mask
            c.bc_mode = bc_mode
            c.routing_mode = 3
            c.mfd_p_chan = 12.0
            c.A_trans = 3.0e4
            c.mech_id = 3
            c.z0 = target.z_min
            c.noise_rms = 1.5
            c.sx = float(u[0])
            c.sy = float(u[1])
            c.sy_hw = float(u[2])
            c.K_r = 10.0 ** float(u[3])
            c.K_s = 1.5 * c.K_r
            c.V_settle = 10.0 ** float(u[4])
            c.A_crit = 10.0 ** float(u[5])
            c.D_hill = 10.0 ** float(u[6])
            c.S_crit = float(u[7])
            c.mfd_p = float(u[8])
            c.W_tot = float(u[9])
            c.x0_m = float(u[10]) * Lx
            c.strike_deg = float(u[11])
            c.kappa_f = float(u[12])
            c.hinge_w = float(u[13])
            c.g_y = float(u[14])
            c.u_fw = float(u[15])
            c.joint_amp = float(u[16])
            c.joint_angle_deg = 45.0
            c.joint_lambda_m = 200.0
            c.joint_seed = int(fixed_seed)
            p = {
                "sx": c.sx, "sy": c.sy, "sy_hw": c.sy_hw, "K_r": c.K_r, "V_settle": c.V_settle,
                "A_crit": c.A_crit, "D_hill": c.D_hill, "S_crit": c.S_crit, "mfd_p": c.mfd_p,
                "W_tot": c.W_tot, "x0_frac": float(u[10]), "strike_deg": c.strike_deg,
                "kappa_f": c.kappa_f, "hinge_w": c.hinge_w, "g_y": c.g_y, "u_fw": c.u_fw,
                "joint_amp": c.joint_amp,
            }
            return c, p

        return names, bounds, unpack

    if model_name == "M5_DIPPING_IMFD":
        # 4-layer dipping cuesta stratigraphy (k = 21; natural lith2_thick = 0.40 * lith_thick!)
        W_lo = max(200.0, 0.90 * R_fit)
        W_hi = min(1400.0, 4.20 * R_fit)
        names = [
            "sx", "sy", "log10_Khard1", "log10_Rsoft", "log10_Vs", "log10_Ac", "log10_D",
            "S_crit", "mfd_p", "log10_Atrans", "W_tot", "lith_exhumed_z", "lith_thick",
            "lith_dip_deg", "lith_strike_deg", "lith_kappa", "lith_plunge_deg",
            "lith_x0_frac", "lith2_frac", "joint_amp", "joint_angle_deg",
        ]
        bounds = [
            (0.004, 0.055),
            (-0.015, 0.015),
            (-7.0, -5.6),       # K_hard1 in [1e-7, 2.5e-6]
            (1.40, 2.70),       # R_soft in [25, 500]
            (-0.6, 0.8),
            (3.2, 4.4),
            (-2.1, -1.25),
            (0.72, 1.15),
            (1.1, 2.2),
            (4.08, 4.74),       # A_trans in [1.2e4, 5.5e4] m^2
            (W_lo, W_hi),
            (0.15 * R_fit, 1.35 * R_fit),
            (45.0, 165.0),
            (6.0, 32.0),        # Unclamped dip up to 32 deg!
            (-30.0, 30.0),      # Unclamped site-agnostic bedding strike!
            (-1.2e-4, 1.2e-4),
            (-8.0, 8.0),        # Angular plunge [deg], sigma_plunge = 2.5 deg!
            (0.06, 0.55),       # Unclamped site-agnostic reference x0!
            (0.25, 0.65),       # Physical 2nd-bed spacing fraction of Lx*sin(dip) -> outcrops on interior dip-slope!
            (0.0, 0.12),
            (0.0, 90.0),
        ]

        def unpack(u, nx, ny, dx, dy, n_steps):
            c = make_default_config(nx, ny, dx, dy, n_steps=n_steps, duration_yr=1.0e6)
            c.outlet_mask = outlet_mask
            c.bc_mode = bc_mode
            c.routing_mode = 3
            c.mfd_p_chan = 12.0
            c.mech_id = 5
            c.z0 = target.z_min
            c.noise_rms = 1.8
            c.sx = float(u[0])
            c.sy = float(u[1])
            K_hard1 = 10.0 ** float(u[2])
            R_soft = 10.0 ** float(u[3])
            c.K_r = min(1.2e-3, K_hard1 * R_soft)
            c.K_s = max(2.0e-5, 0.6 * c.K_r)
            c.V_settle = 10.0 ** float(u[4])
            c.A_crit = 10.0 ** float(u[5])
            c.D_hill = 10.0 ** float(u[6])
            c.S_crit = float(u[7])
            c.mfd_p = float(u[8])
            c.A_trans = 10.0 ** float(u[9])
            W_tot = float(u[10])
            c.uniform_U = W_tot / c.duration_yr
            lith_exhumed_z = float(u[11])
            c.lith_mode = 2
            c.lith_log_blend = 1
            c.cliff_diff_enable = 1
            c.S_cliff = 1.65
            c.cliff_D_gamma = 0.25
            c.lith_K_ratio = max(1e-4, K_hard1 / max(1e-12, c.K_r))
            c.lith_z_mid = lith_exhumed_z - W_tot
            c.lith_thick = float(u[12])
            c.lith_dip_deg = float(u[13])
            c.lith_strike_deg = float(u[14])
            c.lith_kappa = float(u[15])
            plunge_deg = float(u[16])
            c.lith_plunge_y = 0.5 * Ly * math.tan(math.radians(plunge_deg))
            c.lith_trans_w = 10.0
            c.lith_x0_m = float(u[17]) * Lx
            lith2_frac = float(u[18])
            c.lith2_z_offset = lith2_frac * Lx * math.sin(math.radians(c.lith_dip_deg))
            c.lith2_thick = 0.40 * c.lith_thick
            c.lith2_K_ratio = min(0.5, 2.0 * c.lith_K_ratio)
            c.joint_amp = float(u[19])
            c.joint_angle_deg = float(u[20])
            c.joint_lambda_m = 160.0
            c.joint_seed = int(fixed_seed)
            p = {
                "sx": c.sx, "sy": c.sy, "K_hard1": K_hard1, "R_soft": R_soft,
                "V_settle": c.V_settle, "A_crit": c.A_crit, "D_hill": c.D_hill,
                "S_crit": c.S_crit, "mfd_p": c.mfd_p, "A_trans": c.A_trans,
                "W_tot": W_tot, "lith_exhumed_z": lith_exhumed_z, "lith_thick": c.lith_thick,
                "lith_dip_deg": c.lith_dip_deg, "lith_strike_deg": c.lith_strike_deg,
                "lith_kappa": c.lith_kappa, "lith_plunge_deg": plunge_deg,
                "lith_x0_frac": float(u[17]), "lith2_frac": lith2_frac,
                "lith2_z_offset": c.lith2_z_offset,
                "lith2_thick": c.lith2_thick, "joint_amp": c.joint_amp,
                "joint_angle_deg": c.joint_angle_deg,
            }
            return c, p

        return names, bounds, unpack

    if model_name == "M4_IMFD_OBLIQUE_FAN":
        # H1 + H4 infiltration + 2-feeder coalescing bajada + gentle micro-roughness (joint_amp=0.0!)
        names = [
            "sx", "sy", "H0", "log10_Ks", "log10_Vs", "log10_Ac", "log10_D",
            "mfd_p", "log10_Atrans", "in1_y_frac", "in1_d_apex", "in1_sigma",
            "in1_p_fan", "log10_in1_Aext", "log10_in1_betased",
            "inflow_front_strike_deg", "log10_Linf", "in2_dy_m", "in2_ratio", "micro_rough_m",
        ]
        bounds = [
            (0.002, 0.024),     # Gentle piedmont basement slope (keeps fan genuinely depositional!)
            (-0.010, 0.010),
            (0.4, 5.0),
            (-6.5, -4.4),
            (0.30, 1.15),       # V_settle in [2.0, 14.1]
            (3.6, 4.9),
            (-2.3, -1.45),
            (1.1, 2.2),
            (4.3, 5.5),
            (0.18, 0.55),
            (80.0, 500.0),
            (600.0, 2600.0),
            (0.95, 2.00),
            (6.0, 7.3),
            (-3.2, -1.0),
            (-25.0, 25.0),
            (2.78, 3.60),       # L_inf in [600, 4000] m
            (0.20 * Ly, 0.90 * Ly),
            (0.0, 0.65),
            (0.0, 0.40),
        ]

        def unpack(u, nx, ny, dx, dy, n_steps):
            c = make_default_config(nx, ny, dx, dy, n_steps=n_steps, duration_yr=1.0e6)
            c.outlet_mask = outlet_mask
            c.bc_mode = bc_mode
            c.routing_mode = 3
            c.mfd_p_chan = 8.0
            c.mech_id = 4
            c.z0 = target.z_min
            c.noise_rms = 0.0
            c.sx = float(u[0])
            c.sy = float(u[1])
            c.H0 = float(u[2])
            c.K_s = 10.0 ** float(u[3])
            c.K_r = 0.25 * c.K_s
            c.V_settle = 10.0 ** float(u[4])
            c.A_crit = 10.0 ** float(u[5])
            c.D_hill = 10.0 ** float(u[6])
            c.S_crit = 0.85
            c.mfd_p = float(u[7])
            c.A_trans = 10.0 ** float(u[8])
            c.n_inflows = 2
            y1 = float(u[9]) * Ly
            d_ap = float(u[10])
            sig = float(u[11])
            p_f = float(u[12])
            A1 = 10.0 ** float(u[13])
            beta = 10.0 ** float(u[14])
            c.inflow_edge[0] = 0
            c.inflow_pos[0] = y1
            c.inflow_d_apex[0] = d_ap
            c.inflow_sigma[0] = sig
            c.inflow_p_fan[0] = p_f
            c.inflow_A_ext[0] = A1
            c.inflow_beta_sed[0] = beta
            c.inflow_front_strike_deg = float(u[15])
            c.inflow_L_inf_m = 10.0 ** float(u[16])
            in2_dy = float(u[17])
            in2_rat = float(u[18])
            c.inflow_edge[1] = 0
            c.inflow_pos[1] = min(1.15 * Ly, y1 + in2_dy)
            c.inflow_d_apex[1] = d_ap
            c.inflow_sigma[1] = sig
            c.inflow_p_fan[1] = p_f
            c.inflow_A_ext[1] = A1 * in2_rat
            c.inflow_beta_sed[1] = beta
            c.joint_amp = 0.0
            c.micro_rough_m = float(u[19])
            c.joint_seed = int(fixed_seed)
            p = {
                "sx": c.sx, "sy": c.sy, "H0": c.H0, "K_s": c.K_s, "V_settle": c.V_settle,
                "A_crit": c.A_crit, "D_hill": c.D_hill, "mfd_p": c.mfd_p, "A_trans": c.A_trans,
                "in1_y_frac": float(u[9]), "in1_d_apex": d_ap, "in1_sigma": sig, "in1_p_fan": p_f,
                "in1_A_ext": A1, "in1_beta_sed": beta,
                "inflow_front_strike_deg": c.inflow_front_strike_deg,
                "inflow_L_inf_m": c.inflow_L_inf_m, "in2_dy_m": in2_dy, "in2_ratio": in2_rat,
                "micro_rough_m": c.micro_rough_m,
            }
            return c, p

        return names, bounds, unpack

    if model_name == "M6_ASYMMETRIC_FAULT_RANGE":
        # Closed-divide broad-shouldered convex horst (k = 21, ZERO Q_ext, range_convex_shoulder=1, S_crit>=0.80!)
        W_lo = max(350.0, 0.70 * R_fit)
        W_hi = min(4200.0, 2.20 * R_fit)
        names = [
            "sx", "sy", "log10_Kr", "log10_Vs", "log10_Ac", "log10_D",
            "S_crit", "mfd_p", "log10_Atrans", "W_tot", "x0_frac", "strike_deg",
            "range_east_dstrike_deg", "kappa_f", "dip_deg", "g_y",
            "range_width_frac", "range_east_w_frac", "range_asym",
            "joint_amp", "joint_angle_deg",
        ]
        bounds = [
            (0.00, 0.08),
            (-0.018, 0.018),
            (-5.8, -4.1),
            (-0.6, 0.9),
            (3.6, 5.1),
            (-2.3, -1.35),
            (0.80, 1.15),       # Removes artificial 0.68 slope PDF wall!
            (1.1, 2.2),
            (4.3, 5.6),
            (W_lo, W_hi),
            (0.06, 0.45),       # Unclamped site-agnostic range-front x0!
            (-30.0, 30.0),      # Unclamped site-agnostic range-front strike!
            (-35.0, 15.0),
            (-1.2e-4, 1.2e-4),
            (42.0, 76.0),
            (-0.22, 0.22),
            (0.42, 0.85),
            (0.04, 0.22),
            (0.15, 0.85),
            (0.0, 0.25),
            (0.0, 90.0),
        ]

        def unpack(u, nx, ny, dx, dy, n_steps):
            c = make_default_config(nx, ny, dx, dy, n_steps=n_steps, duration_yr=1.0e6)
            c.outlet_mask = outlet_mask
            c.bc_mode = bc_mode
            c.routing_mode = 3
            c.mfd_p_chan = 12.0
            c.mech_id = 6
            c.range_convex_shoulder = 1
            c.n_inflows = 0
            c.z0 = target.z_min
            c.noise_rms = 2.0
            c.sx = float(u[0])
            c.sy = float(u[1])
            c.K_r = 10.0 ** float(u[2])
            c.K_s = 1.5 * c.K_r
            c.V_settle = 10.0 ** float(u[3])
            c.A_crit = 10.0 ** float(u[4])
            c.D_hill = 10.0 ** float(u[5])
            c.S_crit = float(u[6])
            c.mfd_p = float(u[7])
            c.A_trans = 10.0 ** float(u[8])
            c.W_tot = float(u[9])
            c.x0_m = float(u[10]) * Lx
            c.strike_deg = float(u[11])
            c.range_east_dstrike_deg = float(u[12])
            c.kappa_f = float(u[13])
            c.dip_deg = float(u[14])
            c.g_y = float(u[15])
            c.range_width_m = float(u[16]) * Lx
            c.range_east_w = float(u[17]) * Lx
            c.range_asym = float(u[18])
            c.joint_amp = float(u[19])
            c.joint_angle_deg = float(u[20])
            c.joint_lambda_m = max(180.0, 3.0 * max(dx, dy))
            c.joint_seed = int(fixed_seed)
            c.micro_rough_m = 1.5
            p = {
                "sx": c.sx, "sy": c.sy, "K_r": c.K_r, "V_settle": c.V_settle,
                "A_crit": c.A_crit, "D_hill": c.D_hill, "S_crit": c.S_crit,
                "mfd_p": c.mfd_p, "A_trans": c.A_trans, "W_tot": c.W_tot,
                "x0_frac": float(u[10]), "strike_deg": c.strike_deg,
                "range_east_dstrike_deg": c.range_east_dstrike_deg,
                "kappa_f": c.kappa_f, "dip_deg": c.dip_deg, "g_y": c.g_y,
                "range_width_frac": float(u[16]), "range_east_w_frac": float(u[17]),
                "range_asym": c.range_asym, "joint_amp": c.joint_amp,
                "joint_angle_deg": c.joint_angle_deg,
            }
            return c, p

        return names, bounds, unpack

    raise ValueError(f"Unknown mechanism family: {model_name}")


def _make_coarse_detail_target(
    dem_poisoned: np.ndarray,
    dx: float,
    dy: float,
    r0: int,
    r1: int,
    factor: int = 2,
    R_ref_override=None,
    is_gentle_override=None,
):
    """Strictly FIT-interior area-averaged 2x coarse target (zero boundary crossing, NaN-safe)."""
    ny, nx = dem_poisoned.shape
    nx_c = max(12, nx // factor)
    ny_c = max(12, ny // factor)
    dx_c = (nx * dx) / float(nx_c)
    dy_c = (ny * dy) / float(ny_c)
    r0_c = int(math.ceil(r0 / float(factor)))
    r1_c = int(math.floor(r1 / float(factor)))
    if r1_c - r0_c < 6:
        r0_c = int(r0 // factor)
        r1_c = min(ny_c, r0_c + 6)

    coarse = np.full((ny_c, nx_c), np.nan, dtype=np.float64)
    for jc in range(r0_c, r1_c):
        j0 = jc * factor
        j1 = min(r1, j0 + factor)
        if j1 <= j0:
            continue
        for ic in range(nx_c):
            i0 = ic * factor
            i1 = min(nx, i0 + factor)
            blk = dem_poisoned[j0:j1, i0:i1]
            if np.all(np.isfinite(blk)):
                coarse[jc, ic] = float(np.mean(blk))
    tgt = FitDetailTarget(
        coarse, dx_c, dy_c, r0_c, r1_c,
        R_ref_override=R_ref_override,
        is_gentle_override=is_gentle_override,
        fast_coarse=True,
    )
    return tgt, nx_c, ny_c, dx_c, dy_c


def _run_cma_es(eval_fn, x0, sigma0, n_gens, lam, seed, lo, hi):
    """Lightweight pure-NumPy CMA-ES bounded in `[lo, hi]` for fast high-DOF fine-grid polish."""
    rng = np.random.default_rng(int(seed))
    n = len(x0)
    mu = max(2, lam // 2)
    w = np.log(mu + 0.5) - np.log(np.arange(1, mu + 1, dtype=np.float64))
    w /= np.sum(w)
    mu_eff = 1.0 / float(np.sum(w * w))
    cc = (4.0 + mu_eff / n) / (n + 4.0 + 2.0 * mu_eff / n)
    cs = (mu_eff + 2.0) / (n + mu_eff + 5.0)
    c1 = 2.0 / ((n + 1.3) ** 2 + mu_eff)
    cmu = min(1.0 - c1, 2.0 * (mu_eff - 2.0 + 1.0 / mu_eff) / ((n + 2.0) ** 2 + mu_eff))
    damps = 1.0 + 2.0 * max(0.0, math.sqrt((mu_eff - 1.0) / (n + 1.0)) - 1.0) + cs
    chi_n = math.sqrt(n) * (1.0 - 1.0 / (4.0 * n) + 1.0 / (21.0 * n * n))

    mean = np.clip(np.asarray(x0, dtype=np.float64), lo, hi)
    sigma = float(sigma0)
    pc = np.zeros(n); ps = np.zeros(n)
    C = np.eye(n); B = np.eye(n); D = np.ones(n); invsqrtC = np.eye(n)
    best_u = mean.copy()
    best_f = float(eval_fn(best_u))
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        for gen in range(n_gens):
            zs = rng.standard_normal((lam, n))
            xs = [np.clip(mean + sigma * (B @ (D * zs[k])), lo, hi) for k in range(lam)]
            fs = [float(eval_fn(x)) for x in xs]
            order = np.argsort(fs)
            if fs[order[0]] < best_f:
                best_f = float(fs[order[0]])
                best_u = xs[order[0]].copy()
            old_m = mean.copy()
            mean = np.sum([w[i] * xs[order[i]] for i in range(mu)], axis=0)
            y_w = (mean - old_m) / max(sigma, 1e-12)
            ps = (1.0 - cs) * ps + math.sqrt(cs * (2.0 - cs) * mu_eff) * (invsqrtC @ y_w)
            hsig = 1.0 if (np.linalg.norm(ps) / math.sqrt(1.0 - (1.0 - cs) ** (2 * (gen + 1))) / chi_n < 1.4 + 2.0 / (n + 1.0)) else 0.0
            pc = (1.0 - cc) * pc + hsig * math.sqrt(cc * (2.0 - cc) * mu_eff) * y_w
            art = np.array([(xs[order[i]] - old_m) / max(sigma, 1e-12) for i in range(mu)])
            C = (1.0 - c1 - cmu) * C + c1 * (np.outer(pc, pc) + (1.0 - hsig) * cc * (2.0 - cc) * C) + cmu * (art.T @ (w[:, None] * art))
            C = 0.5 * (C + C.T)
            sigma = float(np.clip(sigma * math.exp((cs / damps) * (np.linalg.norm(ps) / chi_n - 1.0)), 1e-4, 0.25))
            ev, B = np.linalg.eigh(C)
            D = np.sqrt(np.maximum(ev, 1e-10))
            invsqrtC = B @ np.diag(1.0 / D) @ B.T
    return best_u, best_f


def _build_soft_seeded_init(
    names: list,
    bounds: list,
    target: FitDetailTarget,
    model_name: str,
    n_pop: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Build explicit `(n_pop, dim)` initial DE population strictly from FIT-55% observables:
      - 70% stratified Latin Hypercube across FULL wide physical bounds (ZERO bound clamping!)
      - 30% truncated Gaussian soft-seeding around FIT-only dominant scarp / plateau slope / braided fan prior.
    """
    dim = len(names)
    lo = np.array([b[0] for b in bounds], dtype=np.float64)
    hi = np.array([b[1] for b in bounds], dtype=np.float64)
    span = np.maximum(1e-12, hi - lo)

    pop = np.zeros((n_pop, dim), dtype=np.float64)
    for d in range(dim):
        perm = rng.permutation(n_pop)
        pop[:, d] = (perm + rng.uniform(0.0, 1.0, size=n_pop)) / float(n_pop)

    n_seed = max(4, int(round(0.30 * n_pop)))
    idx_map = {nm: i for i, nm in enumerate(names)}

    def _to_norm(nm, val):
        i = idx_map[nm]
        return float(np.clip((val - lo[i]) / span[i], 0.01, 0.99))

    def _seed_gauss(k_slice, nm, center_phys, std_phys):
        if nm not in idx_map:
            return
        i = idx_map[nm]
        mu_n = (center_phys - lo[i]) / span[i]
        sig_n = max(0.03, std_phys / span[i])
        pop[k_slice, i] = np.clip(rng.normal(mu_n, sig_n, size=len(k_slice)), 0.01, 0.99)

    # On closed-divide mountain ranges (M6), mid-elevation contours mix the western fault with the
    # oblique eastern back-flank, so use 100% unbiased stratified Latin Hypercube (ZERO contour forcing!).
    if model_name == "M6_ASYMMETRIC_FAULT_RANGE":
        return pop

    s_all = np.arange(0, n_seed)
    # 1. Soft-seed sy around FIT-only plateau slope center
    _seed_gauss(s_all, "sy", target.sy_prior_center, 0.005)

    # 2. Soft-seed single-scarp mechanisms strictly from FIT-55% observables
    if model_name in ("M1_CURVED_FAULT", "M1_CAPROCK_FAULT", "M3_MONOCLINE", "M5_DIPPING_IMFD"):
        x_nm = "lith_x0_frac" if model_name == "M5_DIPPING_IMFD" else "x0_frac"
        st_nm = "lith_strike_deg" if model_name == "M5_DIPPING_IMFD" else "strike_deg"
        _seed_gauss(s_all, x_nm, target.fit_scarp_x0_frac, 0.09)
        _seed_gauss(s_all, st_nm, target.fit_scarp_strike_deg, 15.0)
        _seed_gauss(s_all, "W_tot", 1.05 * target.R_fit, 0.30 * target.R_fit)
        _seed_gauss(s_all, "g_y", 0.0, 0.07)
        _seed_gauss(s_all, "kappa_f", 0.0, 8.0e-5)
        if model_name == "M1_CAPROCK_FAULT":
            _seed_gauss(s_all, "lith_top_rel", 4.0, 6.0)
            _seed_gauss(s_all, "lith_thick", 85.0, 25.0)
            _seed_gauss(s_all, "log10_Khard1", -6.4, 0.35)
            _seed_gauss(s_all, "log10_Rsoft", 1.65, 0.25)
        if model_name == "M5_DIPPING_IMFD":
            _seed_gauss(s_all, "lith_dip_deg", 16.0, 6.0)
            _seed_gauss(s_all, "lith_plunge_deg", 0.0, 2.0)
            _seed_gauss(s_all, "lith2_frac", 0.42, 0.12)
    elif model_name == "M4_IMFD_OBLIQUE_FAN":
        # Gentle braided alluvial fan physical seeding (still 70% full LHC!)
        _seed_gauss(s_all, "sx", 0.012, 0.005)
        _seed_gauss(s_all, "log10_Vs", 0.80, 0.20)        # V_settle ~ 4..10
        _seed_gauss(s_all, "log10_Linf", 3.25, 0.22)      # L_inf ~ 1000..3000 m
        _seed_gauss(s_all, "in2_ratio", 0.30, 0.14)
        _seed_gauss(s_all, "in1_y_frac", 0.38, 0.09)
        _seed_gauss(s_all, "log10_in1_betased", -2.55, 0.35)
        _seed_gauss(s_all, "micro_rough_m", 0.08, 0.08)

    return pop


def _budget_params(budget: str, k_active: int, n_cells: int, model_name: str = ""):
    is_big = n_cells >= 7500
    is_fan = (model_name == "M4_IMFD_OBLIQUE_FAN")
    if budget == "fast_test":
        return {
            "use_multigrid": n_cells >= 4500,
            "de_n_pop": max(16, int(round(1.5 * k_active))),
            "de_iter": 3, "n_basins": 1,
            "cma_gens": 2, "cma_lam": 6, "powell_evals": 14,
            "cv_n_pop": max(14, int(round(1.2 * k_active))),
            "cv_de_iter": 3, "cv_cma_gens": 2, "cv_cma_lam": 6, "cv_powell": 10,
            "n_steps_coarse": 20, "n_steps_fine": 28,
            "gs_coarse": 3, "gs_fine": 4,
        }
    if budget == "quick":
        return {
            "use_multigrid": n_cells >= 4500,
            "de_n_pop": max(32, int(round(3.2 * k_active))),
            "de_iter": 14, "n_basins": 2,
            "cma_gens": 5, "cma_lam": 8, "powell_evals": 36,
            "cv_n_pop": max(24, int(round(2.0 * k_active))),
            "cv_de_iter": 7, "cv_cma_gens": 4, "cv_cma_lam": 8, "cv_powell": 18,
            "n_steps_coarse": 38 if is_fan else 26, "n_steps_fine": 60 if is_fan else (44 if is_big else 50),
            "gs_coarse": 3, "gs_fine": 4,
        }
    # standard v3.1 budget: DOF-scaled explicit DE population + 22 iters + 30% FIT-only soft seeding
    # + top-2 distinct basins CMA-ES + Powell polish!
    return {
        "use_multigrid": n_cells >= 4500,
        "de_n_pop": max(42, int(round(4.5 * k_active))),
        "de_iter": 22,
        "n_basins": 2,
        "cma_gens": 6 if k_active >= 16 else 5,
        "cma_lam": 10 if k_active >= 16 else 8,
        "powell_evals": 70 if not is_big else 56,
        "cv_n_pop": max(28, int(round(2.5 * k_active))),
        "cv_de_iter": 10,
        "cv_cma_gens": 4,
        "cv_cma_lam": 8,
        "cv_powell": 24,
        "n_steps_coarse": 40 if is_fan else 26,
        "n_steps_fine": 64 if is_fan else (44 if is_big else 52),
        "gs_coarse": 3,
        "gs_fine": 4,
    }


def _run_internal_spatial_cv(
    dem_poisoned: np.ndarray,
    fit_r0: int,
    fit_r1: int,
    dx: float,
    dy: float,
    model_name: str,
    domain_class: str,
    target_full: FitDetailTarget,
    names: list,
    bounds: list,
    unpack_fn,
    unit_noise_fine: np.ndarray,
    seed: int,
    bcfg: dict,
):
    """
    Strictly FIT-internal 2-Fold Spatial Block CV (ZERO leakage into DEV/N25, ZERO leakage between train & val blocks!).
      Fold A: train South 65% of FIT, validate North 35% of FIT
      Fold B: train North 65% of FIT, validate South 35% of FIT
    Each fold builds its OWN soft-seeded DE pop strictly from its training rows `t_tr`,
    plus bounded trust-region (`+/-0.25`) fine CMA-ES + Powell polish, computing `z0_shift` ONLY on train rows!
    """
    n_fit = fit_r1 - fit_r0
    ny_full, nx = dem_poisoned.shape
    cut_a = fit_r0 + int(round(0.65 * n_fit))
    cut_b = fit_r0 + int(round(0.35 * n_fit))
    folds = [
        ("A", fit_r0, cut_a, cut_a, fit_r1),
        ("B", cut_b, fit_r1, fit_r0, cut_b),
    ]
    lo = np.array([b[0] for b in bounds], dtype=np.float64)
    hi = np.array([b[1] for b in bounds], dtype=np.float64)
    span = np.maximum(1e-12, hi - lo)
    dim = len(bounds)
    norm_bounds = [(0.0, 1.0)] * dim
    fold_losses = {}

    for f_idx, (fname, tr0, tr1, va0, va1) in enumerate(folds):
        dem_tr = np.full_like(dem_poisoned, np.nan)
        dem_tr[tr0:tr1, :] = dem_poisoned[tr0:tr1, :]
        t_tr = FitDetailTarget(
            dem_tr, dx, dy, tr0, tr1,
            R_ref_override=target_full.R_fit,
            is_gentle_override=target_full.is_gentle_fan,
            fast_coarse=True,
        )
        t_va = FitDetailTarget(
            dem_poisoned, dx, dy, va0, va1,
            R_ref_override=target_full.R_fit,
            is_gentle_override=target_full.is_gentle_fan,
            fast_coarse=True,
        )

        if bcfg["use_multigrid"]:
            t_tr_c, nx_c, ny_c, dx_c, dy_c = _make_coarse_detail_target(
                dem_tr, dx, dy, tr0, tr1, factor=2,
                R_ref_override=target_full.R_fit,
                is_gentle_override=target_full.is_gentle_fan,
            )
            noise_c = generate_fractal_noise(nx_c, ny_c, dx_c, dy_c, beta=2.0, seed=20261211 + int(seed))
        else:
            t_tr_c, nx_c, ny_c, dx_c, dy_c = t_tr, nx, ny_full, dx, dy
            noise_c = unit_noise_fine

        sy_tr_center = t_tr.sy_prior_center

        def eval_tr_coarse(u_norm):
            u_c = np.clip(u_norm, 0.0, 1.0)
            u_phys = lo + u_c * span
            cfg, p = unpack_fn(u_phys, nx_c, ny_c, dx_c, dy_c, bcfg["n_steps_coarse"])
            cfg.space_gs_iters = bcfg["gs_coarse"]
            res = run_simulation(cfg, unit_noise=noise_c)
            if not res["diag"]["ok"]:
                return 10.0
            loss_raw, _, _ = t_tr_c.evaluate_loss(res["eta"])
            pri = compute_map_prior_penalty(p, model_name, target_full.Lx, target_full.Ly, sy_center=sy_tr_center)
            return float(loss_raw + pri)

        def eval_tr_fine(u_norm):
            u_c = np.clip(u_norm, 0.0, 1.0)
            u_phys = lo + u_c * span
            cfg, p = unpack_fn(u_phys, nx, ny_full, dx, dy, bcfg["n_steps_fine"])
            cfg.space_gs_iters = bcfg["gs_fine"]
            res = run_simulation(cfg, unit_noise=unit_noise_fine)
            if not res["diag"]["ok"]:
                return 10.0
            loss_raw, _, _ = t_tr.evaluate_loss(res["eta"])
            pri = compute_map_prior_penalty(p, model_name, target_full.Lx, target_full.Ly, sy_center=sy_tr_center)
            return float(loss_raw + pri)

        rng_cv = np.random.default_rng(int(seed) * 1009 + f_idx * 97 + 13)
        cv_init = _build_soft_seeded_init(names, bounds, t_tr, model_name, bcfg["cv_n_pop"], rng_cv)
        res_de = differential_evolution(
            eval_tr_coarse,
            bounds=norm_bounds,
            init=cv_init,
            seed=int(seed) * 1009 + f_idx * 97 + 17,
            maxiter=bcfg["cv_de_iter"],
            tol=2e-3,
            mutation=(0.5, 1.0),
            recombination=0.75,
            polish=False,
            updating="deferred",
            workers=1,
        )
        u_b = np.clip(res_de.x, 0.0, 1.0)
        tr_lo = np.maximum(0.0, u_b - 0.25)
        tr_hi = np.minimum(1.0, u_b + 0.25)
        u_cma, f_cma = _run_cma_es(
            eval_tr_fine, u_b, 0.06, bcfg["cv_cma_gens"], bcfg["cv_cma_lam"],
            int(seed) * 17 + f_idx * 31 + 7, tr_lo, tr_hi,
        )
        res_p = minimize(
            eval_tr_fine, u_cma, method="Powell",
            bounds=[(float(tr_lo[d]), float(tr_hi[d])) for d in range(dim)],
            options={"maxfev": bcfg["cv_powell"], "ftol": 2e-3, "xtol": 1e-2},
        )
        u_best_fold = np.clip(res_p.x, tr_lo, tr_hi) if res_p.fun < f_cma else u_cma
        u_phys_fold = lo + u_best_fold * span
        cfg_f, p_f = unpack_fn(u_phys_fold, nx, ny_full, dx, dy, bcfg["n_steps_fine"])
        cfg_f.space_gs_iters = 5
        sim_f = run_simulation(cfg_f, unit_noise=unit_noise_fine)
        if not sim_f["diag"]["ok"]:
            fold_losses[fname] = 5.0
        else:
            _, z0_tr, _ = t_tr.evaluate_loss(sim_f["eta"])
            l_va_raw, _, _ = t_va.evaluate_loss(sim_f["eta"], fixed_z0_shift=z0_tr)
            pri_f = compute_map_prior_penalty(p_f, model_name, target_full.Lx, target_full.Ly, sy_center=sy_tr_center)
            fold_losses[fname] = float(l_va_raw + pri_f)

    L_cv = 0.5 * (fold_losses["A"] + fold_losses["B"])
    return float(L_cv), fold_losses


def fit_single_candidate(
    dem_full: np.ndarray,
    fit_mask: np.ndarray,
    dx: float,
    dy: float,
    model_name: str,
    domain_class: str,
    seed: int = 101,
    budget: str = "standard",
    run_cv: bool = True,
):
    """
    Fit one site-agnostic mechanism family strictly on `fit_mask` (`~fit_mask` poisoned to NaN on entry!).
    Uses 2x multigrid coarse DE -> top-2 distinct basins fine CMA-ES + Powell polish -> 2-fold FIT spatial CV.
    """
    t0 = time.time()
    dem_a = np.asarray(dem_full, dtype=np.float64)
    fit_m = np.asarray(fit_mask, dtype=bool).reshape(dem_a.shape)
    ny, nx = dem_a.shape

    # STRICT ANTI-LEAKAGE BARRIER: Poison EVERY non-FIT cell to NaN immediately upon entry!
    dem_poisoned = np.where(fit_m, dem_a, np.nan)
    fit_rows = np.where(np.any(fit_m, axis=1))[0]
    if len(fit_rows) < 6:
        raise ValueError("fit_mask must span at least 6 rows")
    fit_r0, fit_r1 = int(fit_rows[0]), int(fit_rows[-1]) + 1

    target = FitDetailTarget(dem_poisoned, dx, dy, fit_r0, fit_r1)
    names, bounds, unpack_fn = get_model_spec(model_name, target, domain_class, fixed_seed=seed)
    k_active = len(names)
    bcfg = _budget_params(budget, k_active, nx * ny, model_name=model_name)
    unit_noise = generate_fractal_noise(nx, ny, dx, dy, beta=2.0, seed=20261211 + int(seed))

    if bcfg["use_multigrid"]:
        target_c, nx_c, ny_c, dx_c, dy_c = _make_coarse_detail_target(
            dem_poisoned, dx, dy, fit_r0, fit_r1, factor=2,
            R_ref_override=target.R_fit,
            is_gentle_override=target.is_gentle_fan,
        )
        noise_c = generate_fractal_noise(nx_c, ny_c, dx_c, dy_c, beta=2.0, seed=20261211 + int(seed))
    else:
        target_c, nx_c, ny_c, dx_c, dy_c = target, nx, ny, dx, dy
        noise_c = unit_noise

    lo = np.array([b[0] for b in bounds], dtype=np.float64)
    hi = np.array([b[1] for b in bounds], dtype=np.float64)
    span = np.maximum(1e-12, hi - lo)
    norm_bounds = [(0.0, 1.0)] * k_active
    zeros_n = np.zeros(k_active, dtype=np.float64)
    ones_n = np.ones(k_active, dtype=np.float64)

    basin_archive = []
    sy_center = target.sy_prior_center

    def eval_de(u_norm):
        u_c = np.clip(u_norm, 0.0, 1.0)
        u_phys = lo + u_c * span
        cfg, p = unpack_fn(u_phys, nx_c, ny_c, dx_c, dy_c, bcfg["n_steps_coarse"])
        cfg.space_gs_iters = bcfg["gs_coarse"]
        res = run_simulation(cfg, unit_noise=noise_c)
        if not res["diag"]["ok"]:
            return 10.0
        l_raw, _, _ = target_c.evaluate_loss(res["eta"])
        pri = compute_map_prior_penalty(p, model_name, target.Lx, target.Ly, sy_center=sy_center)
        val = float(l_raw + pri)
        if len(basin_archive) < 24 or val < basin_archive[-1][0]:
            basin_archive.append((val, u_c.copy()))
            basin_archive.sort(key=lambda x: x[0])
            if len(basin_archive) > 24:
                basin_archive.pop()
        return val

    rng_de = np.random.default_rng(int(seed) * 37 + 13)
    init_pop = _build_soft_seeded_init(names, bounds, target, model_name, bcfg["de_n_pop"], rng_de)
    de_res = differential_evolution(
        eval_de,
        bounds=norm_bounds,
        init=init_pop,
        seed=int(seed) * 37 + 17,
        maxiter=bcfg["de_iter"],
        tol=1e-3,
        mutation=(0.5, 1.0),
        recombination=0.75,
        polish=False,
        updating="deferred",
        workers=1,
    )

    # Select top distinct basins from coarse DE for fine-grid CMA-ES + Powell polish
    distinct_starts = [np.clip(de_res.x, 0.0, 1.0)]
    for _, cand_u in basin_archive:
        if len(distinct_starts) >= bcfg["n_basins"]:
            break
        if all(float(np.linalg.norm(cand_u - prev)) > 0.35 for prev in distinct_starts):
            distinct_starts.append(cand_u)

    def eval_fine(u_norm):
        u_c = np.clip(u_norm, 0.0, 1.0)
        u_phys = lo + u_c * span
        cfg, p = unpack_fn(u_phys, nx, ny, dx, dy, bcfg["n_steps_fine"])
        cfg.space_gs_iters = bcfg["gs_fine"]
        res = run_simulation(cfg, unit_noise=unit_noise)
        if not res["diag"]["ok"]:
            return 10.0
        l_raw, _, _ = target.evaluate_loss(res["eta"])
        pri = compute_map_prior_penalty(p, model_name, target.Lx, target.Ly, sy_center=sy_center)
        return float(l_raw + pri)

    best_u = distinct_starts[0]
    best_fine = eval_fine(best_u)
    per_basin_powell = max(14, bcfg["powell_evals"] // len(distinct_starts))
    for b_idx, u_start in enumerate(distinct_starts):
        u_cma, f_cma = _run_cma_es(
            eval_fine, u_start, 0.075, bcfg["cma_gens"], bcfg["cma_lam"],
            int(seed) * 101 + b_idx * 43 + 9, zeros_n, ones_n,
        )
        opt = minimize(
            eval_fine,
            u_cma,
            method="Powell",
            bounds=norm_bounds,
            options={"maxfev": per_basin_powell, "ftol": 1e-3, "xtol": 5e-3},
        )
        u_cand = np.clip(opt.x, 0.0, 1.0) if opt.fun < f_cma else u_cma
        v_cand = eval_fine(u_cand)
        if v_cand < best_fine:
            best_fine = v_cand
            best_u = u_cand

    # Final clean forward simulation with exact FIT-only analytical z0 applied inside cfg.z0
    u_phys_best = lo + best_u * span
    final_steps = max(56, bcfg["n_steps_fine"])
    cfg_raw, params = unpack_fn(u_phys_best, nx, ny, dx, dy, final_steps)
    cfg_raw.space_gs_iters = 5
    res_raw = run_simulation(cfg_raw, unit_noise=unit_noise)
    l_raw, z0_shift, loss_parts = target.evaluate_loss(res_raw["eta"])
    cfg_final, params = unpack_fn(u_phys_best, nx, ny, dx, dy, final_steps)
    cfg_final.space_gs_iters = 5
    cfg_final.z0 = float(cfg_raw.z0 + z0_shift)
    params["z0M"] = float(cfg_final.z0)
    res_final = run_simulation(cfg_final, unit_noise=unit_noise)
    l_raw_f, z0_chk, loss_parts = target.evaluate_loss(res_final["eta"], fixed_z0_shift=0.0)
    l_prior = compute_map_prior_penalty(params, model_name, target.Lx, target.Ly, sy_center=sy_center)
    L_fit_full = float(l_raw_f + l_prior)

    if run_cv:
        L_cv, fold_losses = _run_internal_spatial_cv(
            dem_poisoned, fit_r0, fit_r1, dx, dy, model_name, domain_class,
            target, names, bounds, unpack_fn, unit_noise, seed, bcfg,
        )
    else:
        L_cv = L_fit_full
        fold_losses = {"A": L_fit_full, "B": L_fit_full}

    # Scale-invariant multiplicative Occam parsimony (`v3.0`)
    parsimony_mult = 1.0 + 0.025 * max(0, k_active - 7) / 12.0
    J_p3 = float((0.55 * L_fit_full + 0.45 * L_cv) * parsimony_mult)

    return {
        "selectorVersion": SELECTOR_VERSION,
        "modelName": model_name,
        "domainClass": domain_class,
        "seed": int(seed),
        "kActive": int(k_active),
        "uNorm": [float(v) for v in best_u],
        "params": params,
        "L_fit_raw": round(float(l_raw_f), 6),
        "L_prior": round(float(l_prior), 6),
        "L_fit_full": round(L_fit_full, 6),
        "L_fit_spatial_cv": round(float(L_cv), 6),
        "cvFolds": {k: round(float(v), 6) for k, v in fold_losses.items()},
        "parsimonyMultiplier": round(parsimony_mult, 6),
        "J_p3": round(J_p3, 6),
        "lossBreakdown": loss_parts,
        "z0ShiftResidualM": round(float(z0_chk), 6),
        "maxStepRelMass": float(res_final["diag"]["max_step_rel_mass_residual"]),
        "elapsedSec": round(time.time() - t0, 2),
        "simEta": res_final["eta"],
    }


def _fit_worker(args):
    dem_poisoned, fit_mask, dx, dy, model_name, domain_class, seed, budget, run_cv = args
    return fit_single_candidate(
        dem_poisoned, fit_mask, dx, dy, model_name, domain_class,
        seed=seed, budget=budget, run_cv=run_cv,
    )


def select_model_consensus(
    dem_full: np.ndarray,
    fit_mask: np.ndarray,
    dx: float,
    dy: float,
    candidate_models: list,
    domain_class: str,
    seeds=(101, 202, 303),
    budget: str = "standard",
    max_workers: int = 8,
):
    """
    3-seed FIT-consensus automatic model selection strictly on `fit_mask`.
    Ranks candidate model families strictly by median `J_p3` across `seeds` (ZERO holdout access!),
    and picks the winning family's best-FIT-`J_p3` seed as its canonical parameter vector while
    returning ALL seed runs for full repeatability reporting.
    """
    dem_a = np.asarray(dem_full, dtype=np.float64)
    fit_m = np.asarray(fit_mask, dtype=bool).reshape(dem_a.shape)
    dem_poisoned = np.where(fit_m, dem_a, np.nan)

    jobs = []
    for mname in candidate_models:
        for sd in seeds:
            jobs.append((dem_poisoned, fit_m, float(dx), float(dy), mname, domain_class, int(sd), budget, True))

    n_workers = min(max(1, int(max_workers)), len(jobs))
    if n_workers == 1:
        raw_results = [_fit_worker(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=n_workers) as ex:
            raw_results = list(ex.map(_fit_worker, jobs))

    by_model = {m: [] for m in candidate_models}
    for r in raw_results:
        by_model[r["modelName"]].append(r)

    family_rankings = []
    for mname in candidate_models:
        runs = sorted(by_model[mname], key=lambda r: r["seed"])
        js = np.array([r["J_p3"] for r in runs], dtype=np.float64)
        lfits = np.array([r["L_fit_full"] for r in runs], dtype=np.float64)
        lcvs = np.array([r["L_fit_spatial_cv"] for r in runs], dtype=np.float64)
        best_run = min(runs, key=lambda r: r["J_p3"])
        family_rankings.append({
            "modelName": mname,
            "kActive": runs[0]["kActive"],
            "J_p3_median": round(float(np.median(js)), 6),
            "J_p3_mean": round(float(np.mean(js)), 6),
            "J_p3_std": round(float(np.std(js)), 6),
            "L_fit_full_median": round(float(np.median(lfits)), 6),
            "L_fit_cv_median": round(float(np.median(lcvs)), 6),
            "bestSeedByFitJ": int(best_run["seed"]),
            "bestSeedJ_p3": float(best_run["J_p3"]),
            "seedRuns": runs,
        })

    family_rankings.sort(key=lambda x: (x["J_p3_median"], x["J_p3_mean"]))
    winner_family = family_rankings[0]
    winner_run = next(r for r in winner_family["seedRuns"] if r["seed"] == winner_family["bestSeedByFitJ"])

    return {
        "selectorVersion": SELECTOR_VERSION,
        "selectorSha256": selector_source_sha256(),
        "domainClass": domain_class,
        "seeds": [int(s) for s in seeds],
        "selectedModel": winner_family["modelName"],
        "selectedSeed": int(winner_run["seed"]),
        "selectedJ_p3_median": winner_family["J_p3_median"],
        "selectedRun": winner_run,
        "familyRankings": family_rankings,
    }


def simulate_at_resolution(
    params: dict,
    model_name: str,
    domain_class: str,
    dem_fit_only_target_grid: np.ndarray,
    fit_mask_target_grid: np.ndarray,
    dx_new: float,
    dy_new: float,
    n_steps: int = 65,
    fixed_seed: int = 101,
    record_stride: int = 0,
):
    """
    Run an ALREADY-FITTED parameter dictionary forward on a target grid (e.g. finer 20m/25m/40m grid
    or snapshot replay) with ZERO parameter re-tuning and strictly FIT-only analytical `z0` alignment.
    """
    dem_a = np.asarray(dem_fit_only_target_grid, dtype=np.float64)
    fit_m = np.asarray(fit_mask_target_grid, dtype=bool).reshape(dem_a.shape)
    ny, nx = dem_a.shape
    dem_poisoned = np.where(fit_m, dem_a, np.nan)
    fit_rows = np.where(np.any(fit_m, axis=1))[0]
    fit_r0, fit_r1 = int(fit_rows[0]), int(fit_rows[-1]) + 1
    Lx, Ly = nx * dx_new, ny * dy_new
    outlet_mask, bc_mode = _domain_bc(domain_class)

    c = make_default_config(nx, ny, dx_new, dy_new, n_steps=n_steps, duration_yr=1.0e6)
    c.outlet_mask = outlet_mask
    c.bc_mode = bc_mode
    c.routing_mode = 3
    c.joint_seed = int(fixed_seed)
    c.record_stride = int(record_stride)
    c.z0 = float(params.get("z0M", float(np.nanmin(dem_poisoned))))
    c.sx = float(params.get("sx", 0.0))
    c.sy = float(params.get("sy", 0.0))

    if model_name == "M0_DIFFUSION":
        c.mfd_p = 1.5; c.mfd_p_chan = 10.0; c.A_trans = 4.0e4; c.mech_id = 0
        c.noise_rms = float(params.get("noise_rms", 0.5))
        c.K_r = float(params["K_r"]); c.K_s = 1.5 * c.K_r; c.V_settle = float(params["V_settle"])
        c.A_crit = float(params["A_crit"]); c.D_hill = float(params["D_hill"]); c.S_crit = float(params["S_crit"])
    elif model_name == "M1_CURVED_FAULT":
        c.mfd_p = float(params["mfd_p"]); c.mfd_p_chan = 12.0; c.A_trans = 3.0e4; c.mech_id = 1; c.noise_rms = 1.5
        c.sy_hw = float(params["sy_hw"]); c.K_r = float(params["K_r"]); c.K_s = 1.5 * c.K_r
        c.V_settle = float(params["V_settle"]); c.A_crit = float(params["A_crit"])
        c.D_hill = float(params["D_hill"]); c.S_crit = float(params["S_crit"])
        c.W_tot = float(params["W_tot"]); c.x0_m = float(params["x0_frac"]) * Lx
        c.strike_deg = float(params["strike_deg"]); c.kappa_f = float(params["kappa_f"])
        c.dip_deg = float(params["dip_deg"]); c.g_y = float(params["g_y"]); c.u_fw = float(params["u_fw"])
        c.joint_amp = float(params["joint_amp"]); c.joint_angle_deg = 45.0; c.joint_lambda_m = 200.0
    elif model_name == "M1_CAPROCK_FAULT":
        c.mfd_p = float(params["mfd_p"]); c.mfd_p_chan = 12.0; c.A_trans = 3.0e4; c.mech_id = 1; c.noise_rms = 1.5
        c.sy_hw = float(params["sy_hw"])
        K_hard1 = float(params["K_hard1"]); R_soft = float(params["R_soft"])
        c.K_r = min(1.2e-3, K_hard1 * R_soft); c.K_s = max(1.5e-5, 0.5 * c.K_r); c.V_settle = 1.8
        c.A_crit = float(params["A_crit"]); c.D_hill = float(params["D_hill"]); c.S_crit = float(params["S_crit"])
        c.W_tot = float(params["W_tot"]); c.x0_m = float(params["x0_frac"]) * Lx
        c.strike_deg = float(params["strike_deg"]); c.kappa_f = float(params["kappa_f"])
        c.dip_deg = 62.0; c.g_y = float(params["g_y"]); c.u_fw = 0.0
        lith_top_rel = float(params["lith_top_rel"]); lith_thick = float(params["lith_thick"])
        c.lith_mode = 2; c.lith_log_blend = 1; c.cliff_diff_enable = 1; c.S_cliff = 1.30; c.cliff_D_gamma = 0.25
        c.lith_K_ratio = max(1e-4, K_hard1 / max(1e-12, c.K_r))
        c.lith_z_mid = -lith_top_rel - 0.5 * lith_thick; c.lith_thick = lith_thick
        c.lith_dip_deg = 0.0; c.lith_strike_deg = 0.0; c.lith_kappa = 0.0; c.lith_plunge_y = 0.0
        c.lith_trans_w = 10.0; c.lith_x0_m = c.x0_m
        c.lith2_z_offset = -2.1 * lith_thick; c.lith2_thick = 0.55 * lith_thick
        c.lith2_K_ratio = min(0.5, 1.5 * c.lith_K_ratio)
        c.joint_amp = float(params["joint_amp"]); c.joint_angle_deg = 45.0; c.joint_lambda_m = 200.0
    elif model_name == "M3_MONOCLINE":
        c.mfd_p = float(params["mfd_p"]); c.mfd_p_chan = 12.0; c.A_trans = 3.0e4; c.mech_id = 3; c.noise_rms = 1.5
        c.sy_hw = float(params["sy_hw"]); c.K_r = float(params["K_r"]); c.K_s = 1.5 * c.K_r
        c.V_settle = float(params["V_settle"]); c.A_crit = float(params["A_crit"])
        c.D_hill = float(params["D_hill"]); c.S_crit = float(params["S_crit"])
        c.W_tot = float(params["W_tot"]); c.x0_m = float(params["x0_frac"]) * Lx
        c.strike_deg = float(params["strike_deg"]); c.kappa_f = float(params["kappa_f"])
        c.hinge_w = float(params["hinge_w"]); c.g_y = float(params["g_y"]); c.u_fw = float(params["u_fw"])
        c.joint_amp = float(params["joint_amp"]); c.joint_angle_deg = 45.0; c.joint_lambda_m = 200.0
    elif model_name == "M5_DIPPING_IMFD":
        c.mfd_p = float(params["mfd_p"]); c.mfd_p_chan = 12.0; c.A_trans = float(params["A_trans"])
        c.mech_id = 5; c.noise_rms = 1.8
        K_hard1 = float(params["K_hard1"]); R_soft = float(params["R_soft"])
        c.K_r = min(1.2e-3, K_hard1 * R_soft); c.K_s = max(2.0e-5, 0.6 * c.K_r)
        c.V_settle = float(params["V_settle"]); c.A_crit = float(params["A_crit"])
        c.D_hill = float(params["D_hill"]); c.S_crit = float(params["S_crit"])
        W_tot = float(params["W_tot"]); c.uniform_U = W_tot / c.duration_yr
        c.lith_mode = 2; c.lith_log_blend = 1; c.cliff_diff_enable = 1; c.S_cliff = 1.65; c.cliff_D_gamma = 0.25
        c.lith_K_ratio = max(1e-4, K_hard1 / max(1e-12, c.K_r))
        c.lith_z_mid = float(params["lith_exhumed_z"]) - W_tot
        c.lith_thick = float(params["lith_thick"]); c.lith_dip_deg = float(params["lith_dip_deg"])
        c.lith_strike_deg = float(params["lith_strike_deg"]); c.lith_kappa = float(params["lith_kappa"])
        c.lith_plunge_y = 0.5 * Ly * math.tan(math.radians(float(params["lith_plunge_deg"])))
        c.lith_trans_w = 10.0; c.lith_x0_m = float(params["lith_x0_frac"]) * Lx
        c.lith2_z_offset = float(params["lith2_z_offset"]); c.lith2_thick = float(params.get("lith2_thick", 0.40 * c.lith_thick))
        c.lith2_K_ratio = min(0.5, 2.0 * c.lith_K_ratio)
        c.joint_amp = float(params["joint_amp"]); c.joint_angle_deg = float(params["joint_angle_deg"])
        c.joint_lambda_m = 160.0
    elif model_name == "M4_IMFD_OBLIQUE_FAN":
        c.mfd_p = float(params["mfd_p"]); c.mfd_p_chan = 8.0; c.A_trans = float(params["A_trans"])
        c.mech_id = 4; c.noise_rms = 0.0
        c.H0 = float(params["H0"]); c.K_s = float(params["K_s"]); c.K_r = 0.25 * c.K_s
        c.V_settle = float(params["V_settle"]); c.A_crit = float(params["A_crit"])
        c.D_hill = float(params["D_hill"]); c.S_crit = 0.85
        c.n_inflows = 2
        y1 = float(params["in1_y_frac"]) * Ly
        c.inflow_edge[0] = 0; c.inflow_pos[0] = y1
        c.inflow_d_apex[0] = float(params["in1_d_apex"]); c.inflow_sigma[0] = float(params["in1_sigma"])
        c.inflow_p_fan[0] = float(params["in1_p_fan"]); c.inflow_A_ext[0] = float(params["in1_A_ext"])
        c.inflow_beta_sed[0] = float(params["in1_beta_sed"])
        c.inflow_front_strike_deg = float(params["inflow_front_strike_deg"])
        c.inflow_L_inf_m = float(params["inflow_L_inf_m"])
        c.inflow_edge[1] = 0; c.inflow_pos[1] = min(1.15 * Ly, y1 + float(params["in2_dy_m"]))
        c.inflow_d_apex[1] = float(params["in1_d_apex"]); c.inflow_sigma[1] = float(params["in1_sigma"])
        c.inflow_p_fan[1] = float(params["in1_p_fan"])
        c.inflow_A_ext[1] = float(params["in1_A_ext"]) * float(params["in2_ratio"])
        c.inflow_beta_sed[1] = float(params["in1_beta_sed"])
        c.joint_amp = 0.0; c.micro_rough_m = float(params["micro_rough_m"])
    elif model_name == "M6_ASYMMETRIC_FAULT_RANGE":
        c.mfd_p = float(params["mfd_p"]); c.mfd_p_chan = 12.0; c.A_trans = float(params["A_trans"])
        c.mech_id = 6; c.range_convex_shoulder = 1; c.n_inflows = 0; c.noise_rms = 2.0
        c.K_r = float(params["K_r"]); c.K_s = 1.5 * c.K_r; c.V_settle = float(params["V_settle"])
        c.A_crit = float(params["A_crit"]); c.D_hill = float(params["D_hill"]); c.S_crit = float(params["S_crit"])
        c.W_tot = float(params["W_tot"]); c.x0_m = float(params["x0_frac"]) * Lx
        c.strike_deg = float(params["strike_deg"]); c.range_east_dstrike_deg = float(params["range_east_dstrike_deg"])
        c.kappa_f = float(params["kappa_f"]); c.dip_deg = float(params["dip_deg"]); c.g_y = float(params["g_y"])
        c.range_width_m = float(params["range_width_frac"]) * Lx
        c.range_east_w = float(params["range_east_w_frac"]) * Lx
        c.range_asym = float(params["range_asym"])
        c.joint_amp = float(params["joint_amp"]); c.joint_angle_deg = float(params["joint_angle_deg"])
        c.joint_lambda_m = max(180.0, 3.0 * max(dx_new, dy_new)); c.micro_rough_m = 1.5
    else:
        raise ValueError(f"Unknown mechanism family: {model_name}")

    unit_noise = generate_fractal_noise(nx, ny, dx_new, dy_new, beta=2.0, seed=20261211 + int(fixed_seed))
    # First run without snapshots to determine exact FIT-only scalar z0 alignment on target grid
    c_align = c
    c_align.record_stride = 0
    res0 = run_simulation(c_align, unit_noise=unit_noise)
    obs_fit = dem_poisoned[fit_r0:fit_r1, :]
    m_fit = np.isfinite(obs_fit)
    z0_shift = float(np.mean(obs_fit[m_fit] - res0["eta"][fit_r0:fit_r1, :][m_fit]))

    # Re-run cleanly with exact FIT-only z0 baked into initial datum (and optional snapshot recording!)
    c.z0 = float(c.z0 + z0_shift)
    c.record_stride = int(record_stride)
    return run_simulation(c, unit_noise=unit_noise, record_snapshots=(record_stride > 0))


def verify_anti_leakage_bit_identical(
    dem_full: np.ndarray,
    fit_mask: np.ndarray,
    dx: float,
    dy: float,
    model_name: str,
    domain_class: str,
    seed: int = 101,
) -> dict:
    """
    Prove 0.0 bit-identical parameter, objective, and simulation equality when EVERY non-FIT cell
    is replaced with NaN or +999,999.0!
    """
    dem_a = np.asarray(dem_full, dtype=np.float64)
    fit_m = np.asarray(fit_mask, dtype=bool).reshape(dem_a.shape)
    dem_nan = np.where(fit_m, dem_a, np.nan)
    dem_huge = np.where(fit_m, dem_a, 999999.0)

    r_clean = fit_single_candidate(dem_a, fit_m, dx, dy, model_name, domain_class, seed=seed, budget="fast_test", run_cv=True)
    r_nan = fit_single_candidate(dem_nan, fit_m, dx, dy, model_name, domain_class, seed=seed, budget="fast_test", run_cv=True)
    r_huge = fit_single_candidate(dem_huge, fit_m, dx, dy, model_name, domain_class, seed=seed, budget="fast_test", run_cv=True)

    d_nan_eta = float(np.max(np.abs(r_clean["simEta"] - r_nan["simEta"])))
    d_huge_eta = float(np.max(np.abs(r_clean["simEta"] - r_huge["simEta"])))
    d_nan_j = abs(r_clean["J_p3"] - r_nan["J_p3"])
    d_huge_j = abs(r_clean["J_p3"] - r_huge["J_p3"])
    ok = (d_nan_eta == 0.0) and (d_huge_eta == 0.0) and (d_nan_j == 0.0) and (d_huge_j == 0.0)
    return {
        "bitIdentical": ok,
        "maxAbsEtaDiffCleanVsNaN": d_nan_eta,
        "maxAbsEtaDiffCleanVs999999": d_huge_eta,
        "absJDiffCleanVsNaN": d_nan_j,
        "absJDiffCleanVs999999": d_huge_j,
    }
