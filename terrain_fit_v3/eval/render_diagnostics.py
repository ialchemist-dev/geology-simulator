#!/usr/bin/env python3
"""
Upgraded 8-Panel Synchronized Local-Terrain-Detail Diagnostic Sheet Renderer.

Produces a crisp 2000x1250 PNG comparing an Observed DEM against a Forward-Simulated DEM:
  Panel 1 : Observed Top-Down Hillshade + Hypsometric Relief (az=315, alt=35)
  Panel 2 : Simulated Top-Down Hillshade + Hypsometric Relief (IDENTICAL color/sun scale)
  Panel 3 : Translucent Observed (cyan) / Simulated (warm amber) Hillshade + Contour Overlay
  Panel 4 : Ridgeline & Channel Skeleton Overlay (Obs ridge=navy, Sim ridge=crimson,
            Obs chan=cyan, Sim chan=orange) with exact displacement & F1 readouts
  Panel 5 : Elevation Residual Map (Sim - Obs, symmetric +/-dz) + Partition RMSE vs B1
  Panel 6 : Matched 3D Oblique Perspectives (Observed vs Simulated, IDENTICAL camera/z-scale)
  Panel 7 : Mean Cross-Front E-W Profiles (South FIT vs North Withheld)
  Panel 8 : Bimodal Slope-Angle PDF (top) + 2D Radial Roughness PSD (bottom) +
            explicit readout separating Mechanism Selected vs Local Detail Metrics.
"""

from pathlib import Path
import json
import math
import os
import sys
import numpy as np

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_space_lem_cache")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec

_EVAL_DIR = Path(__file__).resolve().parent
if str(_EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(_EVAL_DIR))

from multiscale_metrics import evaluate_multiscale_terrain, default_partition_masks


def _terrain_cmap():
    return LinearSegmentedColormap.from_list(
        "geology_hypso",
        [
            (0.00, "#1c3d72"),
            (0.18, "#2983b3"),
            (0.36, "#49b879"),
            (0.55, "#b7d96c"),
            (0.73, "#e6cf8b"),
            (0.88, "#9c7c66"),
            (1.00, "#f5f4f2"),
        ],
    )


def _hillshade_gray(z: np.ndarray, dx: float, dy: float, az_deg: float = 315.0, alt_deg: float = 35.0, ve: float = 1.6) -> np.ndarray:
    gy, gx = np.gradient(z * ve, dy, dx)
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    az = math.radians(az_deg)
    alt = math.radians(alt_deg)
    hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    return np.clip(hs, 0.05, 1.0)


def _shaded_hypso_rgb(z: np.ndarray, dx: float, dy: float, zmin: float, zmax: float, cmap) -> np.ndarray:
    norm = np.clip((z - zmin) / max(1e-6, zmax - zmin), 0.0, 1.0)
    rgb = cmap(norm)[:, :, :3]
    hs = _hillshade_gray(z, dx, dy, az_deg=315.0, alt_deg=35.0, ve=1.6)
    return np.clip(rgb * (0.35 + 0.72 * hs[:, :, None]), 0.0, 1.0)


def _tinted_hillshade_overlay(obs: np.ndarray, sim: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """50% cyan-tinted Observed hillshade blended over 50% warm-amber Simulated hillshade."""
    hs_o = _hillshade_gray(obs, dx, dy, az_deg=315.0, alt_deg=35.0, ve=1.8)
    hs_s = _hillshade_gray(sim, dx, dy, az_deg=315.0, alt_deg=35.0, ve=1.8)
    # Cyan tint for observed, warm amber tint for simulated
    rgb_o = np.stack([0.12 * hs_o, 0.85 * hs_o, 0.98 * hs_o], axis=-1)
    rgb_s = np.stack([1.00 * hs_s, 0.56 * hs_s, 0.14 * hs_s], axis=-1)
    blend = 0.52 * rgb_o + 0.52 * rgb_s
    return np.clip(blend, 0.0, 1.0)


def render_local_detail_sheet(
    obs: np.ndarray,
    sim: np.ndarray,
    dx: float,
    dy: float,
    out_png: Path,
    case_id: str,
    header_tag: str,
    mechanism_label: str,
    anthro_mask=None,
    residual_cap_m=None,
    extra_meta=None,
):
    """
    Compute multiscale local-detail metrics and render the upgraded 8-panel 2000x1250 PNG sheet.
    Returns the full multiscale metrics dictionary (without numpy overlay arrays).
    """
    obs_a = np.asarray(obs, dtype=np.float64)
    sim_a = np.asarray(sim, dtype=np.float64)
    ny, nx = obs_a.shape
    Lx_km = nx * dx / 1000.0
    Ly_km = ny * dy / 1000.0
    extent = [0.0, Lx_km, 0.0, Ly_km]

    masks = default_partition_masks(ny, nx, anthro_mask=anthro_mask)
    eval_res = evaluate_multiscale_terrain(
        obs_a, sim_a, dx, dy, masks_dict=masks, anthro_mask=anthro_mask, return_overlays=True
    )
    ov = eval_res.pop("overlays")
    parts = eval_res["partitions"]
    p_fit = parts["FIT55"]
    p_dev = parts["DEV20"]
    p_n25 = parts["N25"]
    p_w45 = parts["W45"]
    p_full = parts["FULL"]

    obs_f = ov["obs_filled"]
    sim_f = ov["sim_filled"]
    zmin = float(min(np.min(obs_f), np.min(sim_f)))
    zmax = float(max(np.max(obs_f), np.max(sim_f)))
    cmap = _terrain_cmap()

    j_fit = int(round(ny * 0.55))
    j_dev = int(round(ny * 0.75))
    y_fit_km = j_fit * dy / 1000.0
    y_dev_km = j_dev * dy / 1000.0

    def _draw_dividers(ax, label=False):
        ax.axhline(y_fit_km, color="#ffe066", ls="--", lw=1.0, alpha=0.9)
        ax.axhline(y_dev_km, color="#ff6b6b", ls=":", lw=1.0, alpha=0.9)
        if label:
            ax.text(0.03 * Lx_km, y_fit_km + 0.02 * Ly_km, "DEV20", color="#ffe066", fontsize=7.5, fontweight="bold")
            ax.text(0.03 * Lx_km, y_dev_km + 0.02 * Ly_km, "N25", color="#ff6b6b", fontsize=7.5, fontweight="bold")

    plt.rcParams.update({
        "figure.facecolor": "#0e1319",
        "axes.facecolor": "#121922",
        "axes.edgecolor": "#3b4754",
        "axes.labelcolor": "#dce4ee",
        "xtick.color": "#a8b6c7",
        "ytick.color": "#a8b6c7",
        "text.color": "#eaf0f6",
        "font.size": 8.5,
    })

    fig = plt.figure(figsize=(20.0, 12.5), dpi=100)
    gs = GridSpec(2, 4, figure=fig, left=0.04, right=0.985, top=0.88, bottom=0.055, wspace=0.22, hspace=0.25)

    # Top title banner (strictly concise, non-clipping, explicitly separating mechanism vs local detail)
    title_l1 = f"{header_tag} — {case_id} | Mechanism: {mechanism_label}"
    title_l2 = (
        f"Grid {nx}x{ny} @ {dx:.0f}m | Elevation [{zmin:.0f}..{zmax:.0f}m] | "
        f"FIT55={p_fit['rmse_m']:.1f}m  DEV20={p_dev['rmse_m']:.1f}m (R2={p_dev['r2']:+.3f})  "
        f"N25={p_n25['rmse_m']:.1f}m (R2={p_n25['r2']:+.3f})  W45={p_w45['rmse_m']:.1f}m (B1={p_w45['B1_rmse_m']:.1f}m)"
    )
    ridge_short = "LobeDisp" if p_full.get("ridge_metric_mode") == "lobe_crown_axis" else "RidgeDisp"
    ridge_lbl = "Lobe " if p_full.get("ridge_metric_mode") == "lobe_crown_axis" else "Ridge"
    title_l3 = (
        f"LOCAL DETAIL (FULL): Index={p_full['local_detail_index_0_100']:.1f}/100 | "
        f"{ridge_short}={p_full['ridge_disp_m']:.0f}m (F1={p_full['ridge_f1_2cell']:.2f}) | "
        f"ChanDisp={p_full['chan_disp_m']:.0f}m (F1={p_full['chan_f1_2cell']:.2f}, Dens={p_full['chan_density_ratio']:.2f}) | "
        f"SlopeQ90={p_full['slope_q90_ratio']:.2f} | PSD_loc={p_full['psd_local_ratio_60_250m']:.2f} | wb={p_full['wb_ratio']:.2f}"
    )
    fig.suptitle(title_l1, fontsize=13.5, fontweight="bold", y=0.972, color="#ffffff")
    fig.text(0.5, 0.942, title_l2, ha="center", va="center", fontsize=9.5, color="#b8d4f2", family="monospace")
    fig.text(0.5, 0.916, title_l3, ha="center", va="center", fontsize=9.5, color="#ffd166", fontweight="bold", family="monospace")

    # Panel 1: Observed Hillshade + Hypsometric Relief
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.imshow(_shaded_hypso_rgb(obs_f, dx, dy, zmin, zmax, cmap), origin="lower", extent=extent, aspect="auto")
    _draw_dividers(ax1, label=True)
    ax1.set_title(f"1. Observed DEM Hillshade (Relief {p_full['relief_obs_m']:.1f}m)", color="#7cc6ff", fontweight="bold", fontsize=10)
    ax1.set_xlabel("East (km)"); ax1.set_ylabel("North (km)")

    # Panel 2: Simulated Hillshade + Hypsometric Relief (IDENTICAL scale)
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.imshow(_shaded_hypso_rgb(sim_f, dx, dy, zmin, zmax, cmap), origin="lower", extent=extent, aspect="auto")
    _draw_dividers(ax2, label=False)
    ax2.set_title(f"2. Simulated Hillshade (Relief {p_full['relief_sim_m']:.1f}m)", color="#7cc6ff", fontweight="bold", fontsize=10)
    ax2.set_xlabel("East (km)"); ax2.set_ylabel("North (km)")

    # Panel 3: Translucent Observed (cyan) / Simulated (amber) Overlay + Contours
    ax3 = fig.add_subplot(gs[0, 2])
    ax3.imshow(_tinted_hillshade_overlay(obs_f, sim_f, dx, dy), origin="lower", extent=extent, aspect="auto")
    xs_km = (np.arange(nx) + 0.5) * dx / 1000.0
    ys_km = (np.arange(ny) + 0.5) * dy / 1000.0
    levels = np.linspace(zmin + 0.08 * (zmax - zmin), zmax - 0.08 * (zmax - zmin), 8)
    ax3.contour(xs_km, ys_km, obs_f, levels=levels, colors="#00e5ff", linewidths=0.85, alpha=0.80)
    ax3.contour(xs_km, ys_km, sim_f, levels=levels, colors="#ffb703", linewidths=0.85, linestyles="--", alpha=0.85)
    _draw_dividers(ax3, label=False)
    ax3.set_title("3. Translucent Overlay (Cyan=Obs, Amber--=Sim)", color="#7cc6ff", fontweight="bold", fontsize=10)
    ax3.set_xlabel("East (km)"); ax3.set_ylabel("North (km)")
    ax3.text(
        0.03, 0.04, "Cyan solid: Obs | Amber dashed: Sim\nWhite overlap = aligned slope/crest",
        transform=ax3.transAxes, fontsize=7.2, color="#ffffff",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#0d1218", alpha=0.78, edgecolor="#4b5a69"),
    )

    # Panel 4: Ridgeline & Channel Network Skeleton Overlay
    ax4 = fig.add_subplot(gs[0, 3])
    hs_bg = _hillshade_gray(obs_f, dx, dy, az_deg=315.0, alt_deg=35.0, ve=1.4)
    ax4.imshow(hs_bg, origin="lower", extent=extent, cmap="gray", vmin=0.0, vmax=1.0, alpha=0.68, aspect="auto")
    # Draw binary skeleton contours cleanly
    ax4.contour(xs_km, ys_km, ov["ridge_obs"].astype(float), levels=[0.5], colors="#1d4ed8", linewidths=1.35)
    ax4.contour(xs_km, ys_km, ov["ridge_sim"].astype(float), levels=[0.5], colors="#ef4444", linewidths=1.20, linestyles="--")
    ax4.contour(xs_km, ys_km, ov["chan_obs"].astype(float), levels=[0.5], colors="#00f5d4", linewidths=1.15)
    ax4.contour(xs_km, ys_km, ov["chan_sim"].astype(float), levels=[0.5], colors="#fb923c", linewidths=1.05, linestyles="--")
    _draw_dividers(ax4, label=False)
    ax4.set_title("4. Ridges & Channels Skeleton Overlay", color="#7cc6ff", fontweight="bold", fontsize=10)
    ax4.set_xlabel("East (km)"); ax4.set_ylabel("North (km)")
    ax4.text(
        0.03, 0.04,
        f"{ridge_lbl}: Navy=Obs, Red--=Sim ({p_full['ridge_disp_m']:.0f}m, F1={p_full['ridge_f1_2cell']:.2f})\n"
        f"Chan:  Cyan=Obs, Org--=Sim ({p_full['chan_disp_m']:.0f}m, F1={p_full['chan_f1_2cell']:.2f})",
        transform=ax4.transAxes, fontsize=7.2, color="#ffffff",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#0d1218", alpha=0.82, edgecolor="#4b5a69"),
    )

    # Panel 5: Elevation Residual Map (Sim - Obs)
    ax5 = fig.add_subplot(gs[1, 0])
    dz = sim_f - obs_f
    cap = float(residual_cap_m) if residual_cap_m is not None else max(25.0, 0.35 * max(1.0, p_full["relief_obs_m"]))
    im5 = ax5.imshow(dz, origin="lower", extent=extent, cmap="RdBu_r", vmin=-cap, vmax=cap, aspect="auto")
    _draw_dividers(ax5, label=False)
    cb = fig.colorbar(im5, ax=ax5, fraction=0.046, pad=0.03)
    cb.set_label("Sim - Obs (m)", fontsize=8)
    ax5.set_title(f"5. Residual Map (+/-{cap:.0f}m)", color="#7cc6ff", fontweight="bold", fontsize=10)
    ax5.set_xlabel("East (km)"); ax5.set_ylabel("North (km)")
    ax5.text(
        0.03, 0.04,
        f"FIT55: {p_fit['rmse_m']:.1f}m | DEV20: {p_dev['rmse_m']:.1f}m\n"
        f"N25:   {p_n25['rmse_m']:.1f}m | W45:   {p_w45['rmse_m']:.1f}m\n"
        f"B1 W45: {p_w45['B1_rmse_m']:.1f}m | Bias: {p_full['bias_m']:+.1f}m",
        transform=ax5.transAxes, fontsize=7.3, color="#ffffff", family="monospace",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#0d1218", alpha=0.84, edgecolor="#4b5a69"),
    )

    # Panel 6: Matched 3D Oblique Side-by-Side (Obs vs Sim, IDENTICAL camera/z-scale)
    gs6 = GridSpecFromSubplotSpec(1, 2, subplot_spec=gs[1, 1], wspace=0.02)
    stride = max(1, int(max(nx, ny) // 48))
    X3, Y3 = np.meshgrid(xs_km[::stride], ys_km[::stride])
    for idx_3d, (surf, lbl) in enumerate(((obs_f[::stride, ::stride], "6A. Obs 3D"), (sim_f[::stride, ::stride], "6B. Sim 3D"))):
        ax3d = fig.add_subplot(gs6[0, idx_3d], projection="3d")
        ax3d.set_facecolor("#0e1319")
        norm_s = np.clip((surf - zmin) / max(1e-6, zmax - zmin), 0.0, 1.0)
        fc = cmap(norm_s)
        ax3d.plot_surface(X3, Y3, surf, facecolors=fc, rstride=1, cstride=1, linewidth=0, antialiased=False, shade=True)
        ax3d.view_init(elev=30, azim=-128)
        ax3d.set_zlim(zmin, zmax)
        try:
            ax3d.set_box_aspect((Lx_km, Ly_km, 0.42 * max(Lx_km, Ly_km)))
        except Exception:
            pass
        ax3d.set_title(lbl, color="#7cc6ff", fontweight="bold", fontsize=9.2, pad=2)
        ax3d.tick_params(labelsize=6.5, pad=0)
        ax3d.set_xlabel("E", fontsize=6.5, labelpad=-6)
        ax3d.set_ylabel("N", fontsize=6.5, labelpad=-6)
        ax3d.xaxis.pane.fill = False; ax3d.yaxis.pane.fill = False; ax3d.zaxis.pane.fill = False

    # Panel 7: Mean Cross-Front E-W Profiles (South FIT vs North Withheld)
    ax7 = fig.add_subplot(gs[1, 2])
    prof_fit_o = np.mean(obs_f[:j_fit, :], axis=0)
    prof_fit_s = np.mean(sim_f[:j_fit, :], axis=0)
    prof_w45_o = np.mean(obs_f[j_fit:, :], axis=0)
    prof_w45_s = np.mean(sim_f[j_fit:, :], axis=0)
    ax7.plot(xs_km, prof_fit_o, color="#ffffff", lw=1.8, label="Obs South FIT55")
    ax7.plot(xs_km, prof_fit_s, color="#34d399", lw=1.6, ls="--", label="Sim South FIT55")
    ax7.plot(xs_km, prof_w45_o, color="#38bdf8", lw=1.8, label="Obs North W45")
    ax7.plot(xs_km, prof_w45_s, color="#f97316", lw=1.6, ls="--", label="Sim North W45")
    ax7.grid(True, color="#2a3542", ls=":", lw=0.7)
    ax7.legend(fontsize=7.3, loc="best", facecolor="#0e1319", edgecolor="#3b4754")
    ax7.set_title("7. Cross-Front Profiles (Cliff & Bench Check)", color="#7cc6ff", fontweight="bold", fontsize=10)
    ax7.set_xlabel("West -> East (km)"); ax7.set_ylabel("Mean Elevation (m)")
    ax7.text(
        0.03, 0.04,
        f"Crest N-S RMSE: FULL={p_full['crest_ns_rmse_m']:.1f}m | W45={p_w45['crest_ns_rmse_m']:.1f}m\n"
        f"Cliff frac (>={p_full['cliff_thresh_slope']:.2f}): Obs={p_full['cliff_frac_obs']:.2f}, Sim={p_full['cliff_frac_sim']:.2f}\n"
        f"Bench frac (<={p_full['bench_thresh_slope']:.2f}): Obs={p_full['bench_frac_obs']:.2f}, Sim={p_full['bench_frac_sim']:.2f}",
        transform=ax7.transAxes, fontsize=7.0, color="#ffffff", family="monospace",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#0d1218", alpha=0.84, edgecolor="#4b5a69"),
    )

    # Panel 8: Split Top = Slope-Angle Bimodal PDF | Bottom = 2D Radial Roughness PSD
    gs8 = GridSpecFromSubplotSpec(2, 1, subplot_spec=gs[1, 3], hspace=0.42)
    ax8a = fig.add_subplot(gs8[0, 0])
    s_o = ov["slope_obs"][masks["FULL"]]
    s_s = ov["slope_sim"][masks["FULL"]]
    s_hi = max(0.20, float(np.quantile(s_o, 0.99)) * 1.15)
    bins = np.linspace(0.0, s_hi, 28)
    ax8a.hist(np.clip(s_o, 0, s_hi), bins=bins, density=True, color="#38bdf8", alpha=0.45, label="Obs slope")
    ax8a.hist(np.clip(s_s, 0, s_hi), bins=bins, density=True, histtype="step", color="#fb923c", lw=1.8, label="Sim slope")
    ax8a.axvline(p_full["slope_q90_obs"], color="#38bdf8", ls=":", lw=1.0)
    ax8a.axvline(p_full["slope_q90_sim"], color="#fb923c", ls="--", lw=1.0)
    ax8a.grid(True, color="#2a3542", ls=":", lw=0.6)
    ax8a.legend(fontsize=6.8, loc="upper right", facecolor="#0e1319", edgecolor="#3b4754")
    ax8a.set_title(
        f"8A. Slope PDF (L1={p_full['slope_pdf_l1']:.2f}, q50={p_full['slope_q50_ratio']:.2f}, q90={p_full['slope_q90_ratio']:.2f})",
        color="#7cc6ff", fontweight="bold", fontsize=8.8,
    )
    ax8a.set_xlabel("Slope |grad z| (m/m)", fontsize=7.5); ax8a.set_ylabel("PDF", fontsize=7.5)

    ax8b = fig.add_subplot(gs8[1, 0])
    wl = np.array(p_full["spectrum_wavelengths_m"], dtype=np.float64)
    po_c = np.maximum(np.array(p_full["spectrum_psd_obs"], dtype=np.float64), 1e-12)
    ps_c = np.maximum(np.array(p_full["spectrum_psd_sim"], dtype=np.float64), 1e-12)
    if len(wl) > 0:
        ax8b.loglog(wl, po_c, color="#38bdf8", lw=1.7, marker="o", ms=3.0, label="Obs 2D PSD")
        ax8b.loglog(wl, ps_c, color="#fb923c", lw=1.7, ls="--", marker="s", ms=3.0, label="Sim 2D PSD")
        lb = p_full["local_band_m"]
        ax8b.axvspan(lb[0], lb[1], color="#ffd166", alpha=0.14, label=f"Local {lb[0]:.0f}-{lb[1]:.0f}m")
    ax8b.grid(True, which="both", color="#2a3542", ls=":", lw=0.6)
    ax8b.legend(fontsize=6.6, loc="lower right", facecolor="#0e1319", edgecolor="#3b4754")
    ax8b.set_title(
        f"8B. 2D Roughness PSD (Loc={p_full['psd_local_ratio_60_250m']:.2f}, Meso={p_full['psd_meso_ratio_250_800m']:.2f}, TPI60={p_full['tpi_60m_std_ratio']:.2f})",
        color="#7cc6ff", fontweight="bold", fontsize=8.5,
    )
    ax8b.set_xlabel("Wavelength (m)", fontsize=7.5); ax8b.set_ylabel("PSD", fontsize=7.5)

    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=100, facecolor=fig.get_facecolor())
    plt.close(fig)

    if extra_meta is not None:
        eval_res["extraMeta"] = extra_meta
    eval_res["caseId"] = case_id
    eval_res["headerTag"] = header_tag
    eval_res["mechanismLabel"] = mechanism_label
    return eval_res


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: render_diagnostics.py <payload.json> <output.png>", file=sys.stderr)
        return 2
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    ny, nx = int(payload["ny"]), int(payload["nx"])
    obs = np.asarray(payload["obsH"], dtype=np.float64).reshape(ny, nx)
    sim = np.asarray(payload["simH"], dtype=np.float64).reshape(ny, nx)
    anthro = payload.get("anthroMask")
    res = render_local_detail_sheet(
        obs=obs,
        sim=sim,
        dx=float(payload["dx"]),
        dy=float(payload["dy"]),
        out_png=Path(sys.argv[2]),
        case_id=str(payload["caseId"]),
        header_tag=str(payload.get("headerTag", "Diagnostic Comparison")),
        mechanism_label=str(payload.get("mechanismLabel", "Candidate")),
        anthro_mask=anthro,
        residual_cap_m=payload.get("residualColorCapM"),
        extra_meta=payload.get("extraMeta"),
    )
    print(json.dumps({"png": str(Path(sys.argv[2]).resolve()), "full": res["partitions"]["FULL"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
