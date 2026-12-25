#!/usr/bin/env python3
"""
CP118-C (`LOCKED-9SITE-RETEST-AND-S4-PIVOT-V1`) — Mandatory 24-PNG Visual QA
& Reporting Engine (Full 9-Site Media Contract + Strictly Separated S4 Pivot).

Deliverables (24 PNGs Total):
  - Track 1 9-Site Locked Retest (11 PNGs):
      * bench9_cp118c_t1_3x3_PERM_4A1_T1_ULOW.png
      * track1_ulow_sites/bench9_cp118c_t1_site_{S1..S9}_T1_ULOW.png (9 plates)
      * cp118c_track1_9site_progression_trend.png
  - Track 2 9-Site Uniform-Rock Locked Retest (11 PNGs, scale-free only, 0.0% clip):
      * bench9_cp118c_t2_3x3_PERM_4A1_T2_KFV072.png
      * track2_kfv072_sites/bench9_cp118c_t2_site_{S1..S9}_T2_KFV072.png (9 plates)
      * cp118c_track2_9site_progression_trend.png
  - Strictly Separated DEV-3 S4 Mild-Stratigraphy Pivot (2 PNGs, S4 ONLY):
      * cp118c_t2_s4_mild_strat_pivot_2x2.png
      * cp118c_t2_s4_strat_progression_trend.png

Governance Closures Enforced Across All 24 Renders:
  - Epistemic Labeling: Every 9-site figure & receipt stamps EPISTEMIC_STAMP
    (`LOCKED_DEV3_TO_9SITE_RETEST (EVAL_RETEST_EXPOSED_6 — NOT INDEPENDENT UNSEEN VALIDATION)`).
  - Three-Way Firewall: Track 2 9-site renderers reject stratified S4 pivot rows
    via enforce_uniform_9site_scoreboard() and enforce assert_track2_firewall().
    S4 pivot renderers enforce enforce_s4_pivot_only() and assert_track2_firewall().
  - HB-1: Abort/GUARD_FAIL resilience across all grids, plates, and trends.
  - NB-2: Atomic PNG writes via temp file + os.replace() within strict byte caps.
  - H-1:  Repo-relative POSIX paths ONLY in every media receipt.
  - V-1:  Shared figure-level horizontal legend strip above trend subplots.
  - V-2:  Adaptive zero-collision CDF callout & legend layout on all Track 2 & S4 CDFs.
"""

from __future__ import annotations

from contextlib import contextmanager
import math
import os
from pathlib import Path
import tempfile
from typing import Any, Iterator, Mapping, Sequence

import numpy as np

from cp118c_config_and_runner import (
    ALL_9_SITES,
    DEV_3_SITES,
    DX_M,
    EPISTEMIC_STAMP,
    EPISTEMIC_STAMP_SHORT,
    EVAL_RETEST_EXPOSED_6,
    GRID_3X3_PNG_CAP_BYTES,
    LANE_S4_PIVOT_SEPARATED,
    LANE_T2_9SITE_UNIFORM,
    REPO_ROOT,
    S4_PIVOT_ARM_IDS,
    SITE_SHORT_LABELS,
    SITE_SPLIT_GROUP,
    SITE_PLATE_PNG_CAP_BYTES,
    TREND_PNG_CAP_BYTES,
    GuardError,
    assert_track2_firewall,
    d8_topology,
    enforce_s4_pivot_only,
    enforce_uniform_9site_scoreboard,
    enforce_valid_site,
    finite_or_none,
    sha256_file,
    to_repo_rel_path,
)

GRID_3X3_INITIAL_DPI = 120
SITE_PLATE_INITIAL_DPI = 120
TREND_INITIAL_DPI = 135

_ACTIVE_MPL_BATCH_DIR: str | None = None


@contextmanager
def matplotlib_media_batch() -> Iterator[None]:
    """Share ONE cleaned-up temporary MPLCONFIGDIR across a batch of renders (0 /tmp leftovers)."""
    global _ACTIVE_MPL_BATCH_DIR
    if _ACTIVE_MPL_BATCH_DIR is not None:
        yield
        return
    prev = os.environ.get("MPLCONFIGDIR")
    with tempfile.TemporaryDirectory(prefix="cp118c_mpl_") as td:
        _ACTIVE_MPL_BATCH_DIR = td
        os.environ["MPLCONFIGDIR"] = td
        try:
            yield
        finally:
            try:
                import matplotlib.pyplot as plt_c
                plt_c.close("all")
            except Exception:
                pass
            _ACTIVE_MPL_BATCH_DIR = None
            if prev is None:
                os.environ.pop("MPLCONFIGDIR", None)
            else:
                os.environ["MPLCONFIGDIR"] = prev


@contextmanager
def _matplotlib_agg() -> Iterator[tuple[Any, Any, Any]]:
    if _ACTIVE_MPL_BATCH_DIR is not None:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.colors import LightSource, TwoSlopeNorm
        try:
            yield plt, LightSource, TwoSlopeNorm
        finally:
            plt.close("all")
        return

    with matplotlib_media_batch():
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.colors import LightSource, TwoSlopeNorm
        try:
            yield plt, LightSource, TwoSlopeNorm
        finally:
            plt.close("all")


def _fmt(v: Any, spec: str = ".2f", na: str = "NA") -> str:
    f = finite_or_none(v)
    return format(f, spec) if f is not None else na


def _badge_color(badge: str) -> tuple[str, str]:
    b = str(badge).upper()
    if b == "PASS":
        return "#1B7837", "#E6F5E9"
    if b == "ISO_PASS_MORPH_GAP":
        return "#B35900", "#FFF3E0"
    if b in ("FAIL", "GUARD_FAIL"):
        return "#C62828", "#FFEBEE"
    return "#455A64", "#ECEFF1"


def _draw_abort_placeholder(
    ax: Any,
    title: str,
    run_id: str,
    abort_error: Any = None,
    *,
    title_fontsize: float = 9.0,
    body_fontsize: float = 7.4,
) -> None:
    """HB-1 closure: crisp diagnostic placeholder panel when a solver run aborted or lacked output."""
    ax.set_facecolor("#FFF5F5")
    for sp in ax.spines.values():
        sp.set_edgecolor("#C62828")
        sp.set_linewidth(1.4)
    err_txt = str(abort_error or "solver failed / missing output")
    if len(err_txt) > 78:
        err_txt = err_txt[:75] + "..."
    ax.text(
        0.5, 0.5,
        f"SOLVER ABORT / GUARD_FAIL\n{run_id}\n{err_txt}",
        ha="center", va="center", transform=ax.transAxes,
        fontsize=body_fontsize, fontweight="bold", color="#B71C1C",
        bbox=dict(boxstyle="round,pad=0.30", facecolor="#FFEBEE", edgecolor="#C62828", lw=0.9),
    )
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(title, fontsize=title_fontsize, fontweight="bold", color="#B71C1C")


def _save_png_within_cap(
    fig: Any,
    out_path: Path,
    max_bytes: int,
    initial_dpi: int,
    *,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """NB-2 + H-1 closure: atomic PNG write (.tmp + os.replace) within cap with repo-relative path."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    dpi = int(initial_dpi)
    base = rel_base if rel_base is not None else REPO_ROOT
    tmp_path = out_path.parent / f".tmp_{out_path.stem}_{os.getpid()}.png"
    try:
        while dpi >= 72:
            fig.savefig(tmp_path, dpi=dpi, facecolor="white")
            sz = tmp_path.stat().st_size
            if sz <= max_bytes:
                os.replace(tmp_path, out_path)
                return {
                    "rel_path": to_repo_rel_path(out_path, rel_base=base),
                    "bytes": sz,
                    "sha256": sha256_file(out_path),
                    "dpi": dpi,
                }
            dpi = int(dpi * 0.85)
        last_sz = tmp_path.stat().st_size if tmp_path.exists() else -1
        raise GuardError(
            f"PNG {out_path.name} exceeded cap {max_bytes} B even at {dpi} DPI ({last_sz} B)"
        )
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _shade_terrain(
    z: np.ndarray,
    ls: Any,
    cmap: Any,
    vmin: float,
    vmax: float,
    dx: float = DX_M,
) -> np.ndarray:
    z_clean = np.nan_to_num(np.asarray(z, dtype=np.float64), nan=vmin)
    if vmax <= vmin + 1e-9:
        vmax = vmin + 1.0
    return ls.shade(z_clean, cmap=cmap, blend_mode="soft", vmin=vmin, vmax=vmax, dx=dx, dy=dx)


def _extent_km(shape_ny_nx: tuple[int, int], dx: float = DX_M) -> list[float]:
    ny, nx = shape_ny_nx
    return [0.0, (nx - 1) * dx / 1000.0, 0.0, (ny - 1) * dx / 1000.0]


def _choose_nonoverlapping_cdf_layout(
    grid_x: np.ndarray,
    cdf_curves: Sequence[np.ndarray],
    x_max: float,
) -> dict[str, Any]:
    """V-2 closure: evaluate candidate callout & legend boxes against CDF curves for zero overlap."""
    xn = np.asarray(grid_x, dtype=np.float64) / max(float(x_max), 1e-9)
    candidates = (
        ("lower_right_callout_ul_leg", (0.56, 0.98, 0.02, 0.50), (0.97, 0.04), "right", "bottom", (0.02, 0.44, 0.72, 0.98), "upper left", None),
        ("lower_right_callout_stack", (0.56, 0.98, 0.02, 0.48), (0.97, 0.04), "right", "bottom", (0.56, 0.98, 0.52, 0.74), "center right", (0.98, 0.64)),
        ("upper_left_callout_lr_leg", (0.02, 0.44, 0.50, 0.98), (0.03, 0.97), "left", "top", (0.56, 0.98, 0.02, 0.28), "lower right", None),
        ("mid_right_callout_lr_leg", (0.58, 0.98, 0.30, 0.76), (0.97, 0.75), "right", "top", (0.58, 0.98, 0.02, 0.26), "lower right", None),
        ("far_right_callout_top_leg", (0.64, 0.98, 0.03, 0.48), (0.97, 0.04), "right", "bottom", (0.64, 0.98, 0.52, 0.76), "center right", (0.98, 0.64)),
    )

    def _box_hits(box: tuple[float, float, float, float]) -> int:
        x0, x1, y0, y1 = box
        hits = 0
        for cy in cdf_curves:
            hits += int(np.sum((xn >= x0) & (xn <= x1) & (cy >= y0) & (cy <= y1)))
        return hits

    best: dict[str, Any] | None = None
    for name, cbox, cxy, cha, cva, lbox, lloc, lanch in candidates:
        c_hits = _box_hits(cbox)
        l_hits = _box_hits(lbox)
        tot = c_hits * 4 + l_hits
        cand = {
            "layout_name": name,
            "callout_xy": cxy,
            "callout_ha": cha,
            "callout_va": cva,
            "legend_loc": lloc,
            "legend_anchor": lanch,
            "callout_overlap_points": c_hits,
            "legend_overlap_points": l_hits,
            "score": tot,
        }
        if best is None or cand["score"] < best["score"]:
            best = cand
    assert best is not None
    return best


def _cdf_band_curves(
    grid_x: np.ndarray,
    arr_list: Sequence[np.ndarray],
) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    cdfs: list[np.ndarray] = []
    for a in arr_list:
        aa = np.asarray(a, dtype=np.float64).ravel()
        if aa.size == 0:
            continue
        sa = np.sort(aa)
        cdfs.append(np.searchsorted(sa, grid_x, side="right") / float(sa.size))
    if not cdfs:
        return None
    mat = np.vstack(cdfs)
    return np.mean(mat, axis=0), np.min(mat, axis=0), np.max(mat, axis=0)


# ---------------------------------------------------------------------------
# 1. Track 1 9-Site 3x3 Paired Grid (Ground Truth | CP118C-T1-ULOW)
# ---------------------------------------------------------------------------
def render_track1_9site_3x3(
    out_path: Path,
    site_dems: Mapping[str, Mapping[str, Any]],
    t1_etas_by_site: Mapping[str, np.ndarray | None],
    t1_rows_by_site: Mapping[str, Mapping[str, Any]],
    t1_agg: Mapping[str, Any],
    t1_mece: Mapping[str, Any],
    *,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """Track 1 readable 3x3 paired grid with shared per-site scale, worst EXPOSED-6 border & HB-1 safety."""
    with _matplotlib_agg() as (plt, LightSource, _):
        from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
        from matplotlib.patches import Rectangle

        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        fig = plt.figure(figsize=(18.8, 13.8), facecolor="white")
        outer = GridSpec(3, 3, figure=fig, left=0.025, right=0.985, top=0.875, bottom=0.068, wspace=0.12, hspace=0.35)

        exp_m = t1_agg["EVAL_RETEST_EXPOSED_6"]["metrics"]
        exp_rmse = exp_m.get("RMSE_m", {})
        exp_dd = exp_m.get("Dd_ratio", {})
        worst_exp_id = exp_rmse.get("worst_site_id")
        if worst_exp_id is None:
            for s in EVAL_RETEST_EXPOSED_6:
                r = t1_rows_by_site.get(s)
                if r is not None and not bool(r.get("hard_guard_pass")):
                    worst_exp_id = s
                    break

        n_aborts = 0
        for idx, sid in enumerate(ALL_9_SITES):
            r_idx, c_idx = divmod(idx, 3)
            cell = outer[r_idx, c_idx]
            cell_bb = cell.get_position(fig)
            inner = GridSpecFromSubplotSpec(1, 2, subplot_spec=cell, wspace=0.06)
            ax_gt = fig.add_subplot(inner[0, 0])
            ax_sim = fig.add_subplot(inner[0, 1])

            sdem = site_dems[sid]
            obs = np.asarray(sdem["obsH_25m"], dtype=np.float64)
            m_b = np.asarray(sdem["M_BASIN"], dtype=bool)
            ext = _extent_km(obs.shape)
            vmin = float(np.min(obs[m_b]))
            vmax = float(np.max(obs[m_b]))

            ax_gt.imshow(_shade_terrain(obs, ls, cmap, vmin, vmax), origin="lower", extent=ext, aspect="equal")
            ax_gt.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.9], linestyles="--", origin="lower", extent=ext)
            ax_gt.set_title("Ground Truth (3DEP)", fontsize=7.8, pad=2)
            ax_gt.tick_params(labelsize=6.2, pad=1)

            row = t1_rows_by_site.get(sid)
            sim = t1_etas_by_site.get(sid)
            if sim is not None and row is not None:
                ax_sim.imshow(_shade_terrain(sim, ls, cmap, vmin, vmax), origin="lower", extent=ext, aspect="equal")
                ax_sim.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.9], linestyles="--", origin="lower", extent=ext)
                ax_sim.set_title("Simulation (T1-ULOW)", fontsize=7.8, pad=2)
                ax_sim.tick_params(labelsize=6.2, pad=1, labelleft=False)
                badge = str(row.get("status_badge", "FAIL"))
                metrics_line = (
                    f"RMSE={_fmt(row.get('RMSE_m'), '.1f')} m (dB0={_fmt(row.get('Delta_RMSE_vs_B0_m'), '+.1f')} m) | "
                    f"F1={_fmt(row.get('F1_50m'), '.2f')} | Dd={_fmt(row.get('Dd_ratio'), '.2f')} | E={_fmt(row.get('E_grid_iso_basin'), '.2f')}"
                )
            else:
                n_aborts += 1
                err_txt = row.get("abort_error") if row is not None else "missing simulation"
                _draw_abort_placeholder(
                    ax_sim, "Simulation [ABORT]", f"CP118C_T1_ULOW_{sid}", err_txt,
                    title_fontsize=7.6, body_fontsize=6.4,
                )
                badge = "GUARD_FAIL"
                metrics_line = "SOLVER ABORT / GUARD_FAIL — no elevation output"

            x0 = cell_bb.x0 - 0.012
            y0 = cell_bb.y0 - 0.027
            w_box = cell_bb.width + 0.022
            h_box = cell_bb.height + 0.058
            is_worst = (sid == worst_exp_id)
            edge_col = "#D62728" if is_worst else "#CBD5E1"
            lw_box = 2.6 if is_worst else 0.9
            fig.add_artist(Rectangle((x0, y0), w_box, h_box, fill=False, edgecolor=edge_col, linewidth=lw_box, transform=fig.transFigure))

            split_tag = "DEV-3" if sid in DEV_3_SITES else "EXPOSED-6"
            fg_b, bg_b = _badge_color(badge)
            hdr = f"{sid} {SITE_SHORT_LABELS[sid]} [{split_tag}] | z:[{vmin:.0f},{vmax:.0f}] m"
            fig.text(x0 + 0.005, y0 + h_box - 0.013, hdr, fontsize=7.8, fontweight="bold", color="#D62728" if is_worst else "#111111")
            fig.text(
                x0 + w_box - 0.005, y0 + h_box - 0.013, badge, fontsize=7.1, fontweight="bold",
                ha="right", color=fg_b, bbox=dict(boxstyle="round,pad=0.15", facecolor=bg_b, edgecolor=fg_b, lw=0.8),
            )
            fig.text(x0 + 0.005, y0 + 0.004, metrics_line, fontsize=7.1, color="#1E293B")
            if is_worst:
                fig.text(
                    x0 + w_box - 0.005, y0 + 0.004, "WORST EXPOSED-6", fontsize=6.6, fontweight="bold",
                    ha="right", color="#FFFFFF", bbox=dict(boxstyle="round,pad=0.14", facecolor="#D62728", edgecolor="#D62728", lw=0.6),
                )

        worst_txt = (
            f"WORST EXPOSED-6: {worst_exp_id} ({SITE_SHORT_LABELS.get(worst_exp_id, worst_exp_id)}, "
            f"RMSE={_fmt(exp_rmse.get('worst_value'), '.1f')} m)"
            if worst_exp_id else "WORST EXPOSED-6: NA"
        )
        verdict_str = str(t1_mece.get("verdict", "UNKNOWN"))
        fig.suptitle(
            f"CP118-C Track 1 (B9-DEM-RECON) — PERM_4A-1 Locked T1-ULOW | Verdict: {verdict_str}\n"
            f"{EPISTEMIC_STAMP}\n"
            f"EVAL_RETEST_EXPOSED_6 Median RMSE={_fmt(exp_rmse.get('median'), '.1f')} m (IQR={_fmt(exp_rmse.get('iqr'), '.1f')} m) | "
            f"Dd_ratio={_fmt(exp_dd.get('median'), '.2f')} | {worst_txt} | {t1_agg['completeness_banner']}",
            fontsize=10.6, fontweight="bold", y=0.980,
        )
        fig.text(
            0.5, 0.012,
            "Fixed S1-S9 order. Split tags: DEV-3 (S1,S4,S8) vs EVAL_RETEST_EXPOSED_6 (S2,S3,S5,S6,S7,S9; previously evaluated in CP117-C). "
            "Identical per-site elevation [z_min, z_max] scale. Dashed = M_BASIN.",
            ha="center", fontsize=8.2, color="#475569",
        )
        res = _save_png_within_cap(fig, out_path, GRID_3X3_PNG_CAP_BYTES, GRID_3X3_INITIAL_DPI, rel_base=rel_base)
        res["epistemic_stamp"] = EPISTEMIC_STAMP
        res["n_abort_placeholders"] = n_aborts
        return res


# ---------------------------------------------------------------------------
# 2. Track 1 Per-Site 3-Panel Plate (GT | Simulation | Residual Centered 0.0 m)
# ---------------------------------------------------------------------------
def render_track1_site_3panel(
    out_path: Path,
    site_dem: Mapping[str, Any],
    sim_eta: np.ndarray | None,
    t1_row: Mapping[str, Any],
    cp117_p4a1_row: Mapping[str, Any],
    cp117_e0_row: Mapping[str, Any],
    *,
    solver_sha12: str = "0d27d92cb0e7",
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """Zoomable Track 1 3-panel plate with 0.0 m-centered residual, Dd_ratio & HB-1 abort resilience."""
    sid = enforce_valid_site(str(t1_row["site_id"]), "render_track1_site_3panel")
    sg = SITE_SPLIT_GROUP[sid]
    with _matplotlib_agg() as (plt, LightSource, TwoSlopeNorm):
        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
        m_b = np.asarray(site_dem["M_BASIN"], dtype=bool)
        obs_ch = np.asarray(site_dem["OBS_DD_CH"], dtype=bool)
        ext = _extent_km(obs.shape)
        vmin = float(np.min(obs[m_b]))
        vmax = float(np.max(obs[m_b]))
        r_obs = max(1.0, vmax - vmin)

        fig, axes = plt.subplots(1, 3, figsize=(15.8, 6.1), facecolor="white")
        fig.subplots_adjust(left=0.045, right=0.96, top=0.79, bottom=0.255, wspace=0.22)

        axes[0].imshow(_shade_terrain(obs, ls, cmap, vmin, vmax), origin="lower", extent=ext, aspect="equal")
        axes[0].contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[1.1], linestyles="--", origin="lower", extent=ext)
        axes[0].contour(obs_ch.astype(float), levels=[0.5], colors=["#004C99"], linewidths=[0.6], origin="lower", extent=ext)
        axes[0].set_title("Ground Truth (25 m 3DEP)", fontsize=10.2, fontweight="bold")
        axes[0].set_xlabel("Easting offset (km)", fontsize=8.4)
        axes[0].set_ylabel("Northing offset (km)", fontsize=8.4)

        sm_elev = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=vmin, vmax=vmax))
        sm_elev.set_array([])

        if sim_eta is None:
            _draw_abort_placeholder(
                axes[1], "Simulation (CP118C T1-ULOW) [ABORT]",
                str(t1_row["run_id"]), t1_row.get("abort_error"),
            )
            _draw_abort_placeholder(
                axes[2], "Spatial Residual [UNAVAILABLE]",
                str(t1_row["run_id"]), "No simulation output (GUARD_FAIL)",
            )
            cbar_e = fig.colorbar(sm_elev, ax=[axes[0]], fraction=0.046, pad=0.03, shrink=0.88)
            cbar_e.set_label("Elevation (m NAVD88)", fontsize=8.3)
        else:
            sim = np.asarray(sim_eta, dtype=np.float64)
            sim_topo = d8_topology(sim, dx=DX_M)
            sim_ch = (sim_topo["A_m2"] >= 0.10e6) & m_b

            axes[1].imshow(_shade_terrain(sim, ls, cmap, vmin, vmax), origin="lower", extent=ext, aspect="equal")
            axes[1].contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[1.1], linestyles="--", origin="lower", extent=ext)
            axes[1].contour(sim_ch.astype(float), levels=[0.5], colors=["#004C99"], linewidths=[0.6], origin="lower", extent=ext)
            axes[1].set_title("Simulation (CP118C PERM_4A-1 T1-ULOW)", fontsize=9.8, fontweight="bold")
            axes[1].set_xlabel("Easting offset (km)", fontsize=8.4)

            cbar_e = fig.colorbar(sm_elev, ax=[axes[0], axes[1]], fraction=0.025, pad=0.02, shrink=0.88)
            cbar_e.set_label("Elevation (m NAVD88, shared scale)", fontsize=8.3)

            resid = np.where(m_b, sim - obs, np.nan)
            lim = max(50.0, 0.15 * r_obs)
            norm_r = TwoSlopeNorm(vmin=-lim, vcenter=0.0, vmax=lim)
            cmap_r = plt.cm.RdBu_r.copy()
            cmap_r.set_bad("#EFEFEF")
            im_r = axes[2].imshow(resid, origin="lower", extent=ext, aspect="equal", cmap=cmap_r, norm=norm_r)
            axes[2].contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[1.1], linestyles="--", origin="lower", extent=ext)
            axes[2].contour(obs_ch.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.55], origin="lower", extent=ext)
            axes[2].contour(sim_ch.astype(float), levels=[0.5], colors=["#00AA44"], linewidths=[0.55], origin="lower", extent=ext)
            axes[2].set_title("Spatial Residual (Simulation - Ground Truth)", fontsize=10.0, fontweight="bold")
            axes[2].set_xlabel("Easting offset (km)", fontsize=8.4)
            cbar_r = fig.colorbar(im_r, ax=axes[2], fraction=0.046, pad=0.03, shrink=0.88)
            cbar_r.set_label("Residual (m; 0.0 m centered)", fontsize=8.3)

        badge = str(t1_row.get("status_badge", "FAIL"))
        fg_b, bg_b = _badge_color(badge)
        fig.suptitle(
            f"{sid} {SITE_SHORT_LABELS[sid]} [{sg}] — Track 1 CP118C-T1-ULOW | PERM_4A-1 sha={solver_sha12}\n"
            f"{EPISTEMIC_STAMP_SHORT}",
            fontsize=10.4, fontweight="bold", y=0.968,
        )
        fig.text(
            0.96, 0.945, badge, fontsize=9.0, fontweight="bold", ha="right", color=fg_b,
            bbox=dict(boxstyle="round,pad=0.24", facecolor=bg_b, edgecolor=fg_b, lw=1.0),
        )

        footer = [
            f"CP118C T1-ULOW: RMSE={_fmt(t1_row.get('RMSE_m'), '.2f')} m (dB0={_fmt(t1_row.get('Delta_RMSE_vs_B0_m'), '+.2f')} m), "
            f"F1={_fmt(t1_row.get('F1_50m'), '.3f')}, Chamfer={_fmt(t1_row.get('Chamfer_m'), '.1f')} m, "
            f"Dd_rat={_fmt(t1_row.get('Dd_ratio'), '.2f')}, W1s={_fmt(t1_row.get('W1_slope'), '.3f')}, E_iso={_fmt(t1_row.get('E_grid_iso_basin'), '.2f')}",
            f"CP117 P4A1 REG: RMSE={_fmt(cp117_p4a1_row.get('RMSE_m'), '.2f')} m (dB0={_fmt(cp117_p4a1_row.get('Delta_RMSE_vs_B0_m'), '+.2f')} m), "
            f"F1={_fmt(cp117_p4a1_row.get('F1_50m'), '.3f')}, Chamfer={_fmt(cp117_p4a1_row.get('Chamfer_m'), '.1f')} m, "
            f"Dd_rat={_fmt(cp117_p4a1_row.get('Dd_ratio'), '.2f')}, E_iso={_fmt(cp117_p4a1_row.get('E_grid_iso_basin'), '.2f')}",
            f"CP117 E0   REG: RMSE={_fmt(cp117_e0_row.get('RMSE_m'), '.2f')} m (dB0={_fmt(cp117_e0_row.get('Delta_RMSE_vs_B0_m'), '+.2f')} m), "
            f"F1={_fmt(cp117_e0_row.get('F1_50m'), '.3f')}, B0 RMSE={_fmt(t1_row.get('RMSE_B0_m'), '.2f')} m, B0 F1={_fmt(t1_row.get('F1_50m_B0'), '.3f')}",
        ]
        fig.text(0.5, 0.016, "\n".join(footer), ha="center", va="bottom", fontsize=7.6, family="monospace", color="#1A1A1A")
        res = _save_png_within_cap(fig, out_path, SITE_PLATE_PNG_CAP_BYTES, SITE_PLATE_INITIAL_DPI, rel_base=rel_base)
        res["epistemic_stamp"] = EPISTEMIC_STAMP
        res["is_abort_placeholder"] = bool(sim_eta is None)
        return res


# ---------------------------------------------------------------------------
# 3. Track 1 9-Site Progression Trend (B0 -> CP117 E0 -> CP117 P4A1 -> CP118C)
# ---------------------------------------------------------------------------
def render_track1_9site_progression_trend(
    out_path: Path,
    b0_by_site: Mapping[str, Mapping[str, Any]],
    cp117_t1_e0: Mapping[str, Mapping[str, Any]],
    cp117_t1_p4a1: Mapping[str, Mapping[str, Any]],
    t1_rows_by_site: Mapping[str, Mapping[str, Any]],
    t1_mece: Mapping[str, Any],
    t1_paired_vs_cp117_p4a1: Mapping[str, Any],
    *,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """2x3 Track 1 progression trend with V-1 shared top legend, Dd_ratio trade-off, W/T/L card & HB-1 safety."""
    stages = [
        ("B0\n(IC_BC)", b0_by_site),
        ("CP117 E0\n(REGIME-P)", cp117_t1_e0),
        ("CP117 P4A1\n(REGIME-P)", cp117_t1_p4a1),
        ("CP118C P4A1\n(T1-ULOW)", t1_rows_by_site),
    ]
    stage_labels = [s[0] for s in stages]
    xs = np.arange(len(stages), dtype=np.float64)
    exp_colors = ["#1F77B4", "#2CA02C", "#9467BD", "#8C564B", "#E377C2", "#17BECF"]
    exp_cmap = {sid: exp_colors[i % len(exp_colors)] for i, sid in enumerate(EVAL_RETEST_EXPOSED_6)}

    n_gf = sum(1 for s in ALL_9_SITES if s in t1_rows_by_site and not bool(t1_rows_by_site[s].get("hard_guard_pass")))

    with _matplotlib_agg() as (plt, _, _):
        from matplotlib.lines import Line2D
        from matplotlib.patches import Patch

        fig, axes = plt.subplots(2, 3, figsize=(18.0, 10.2), facecolor="white")
        fig.subplots_adjust(left=0.055, right=0.985, top=0.805, bottom=0.105, wspace=0.22, hspace=0.34)

        panel_specs = [
            (axes[0, 0], "RMSE_m", "Elevation RMSE (m)", "lower_better", None, None),
            (axes[0, 1], "Delta_RMSE_vs_B0_m", "Delta RMSE vs B0 (m; < 0 beats B0)", "lower_better", 0.0, None),
            (axes[0, 2], "F1_50m", "Channel F1_50m (A >= 0.10 km^2)", "higher_better", None, None),
            (axes[1, 0], "Dd_ratio", "Drainage Density Ratio (Dd_sim / Dd_obs)", "lower_better", 1.0, (0.85, 1.25)),
            (axes[1, 1], "E_grid_iso_basin", "Basin Grid Isotropy E_grid_iso (<= 1.25)", "lower_better", 1.25, None),
        ]

        for ax, mk, ylabel, direction, guide, band in panel_specs:
            all_vals: list[float] = []
            if band is not None:
                ax.axhspan(band[0], band[1], color="#DCFCE7", alpha=0.55, zorder=0)
            if guide is not None:
                ax.axhline(guide, color="#15803D", ls=":", lw=1.4, zorder=1)
                all_vals.append(guide)

            for sid in ALL_9_SITES:
                ys = [finite_or_none((st_map.get(sid) or {}).get(mk)) for _, st_map in stages]
                if all(v is None for v in ys):
                    continue
                all_vals.extend(v for v in ys if v is not None)
                yarr = np.array([np.nan if v is None else v for v in ys], dtype=np.float64)
                if sid in DEV_3_SITES:
                    ax.plot(xs, yarr, color="#94A3B8", ls="--", lw=1.0, alpha=0.55, zorder=2)
                else:
                    ax.plot(xs, yarr, color=exp_cmap[sid], lw=1.0, alpha=0.45, zorder=2)

            exp_med, exp_q25, exp_q75, dev_med, worst_v, worst_id = [], [], [], [], [], []
            for _, st_map in stages:
                ev = [
                    (float(st_map[s][mk]), s)
                    for s in EVAL_RETEST_EXPOSED_6
                    if s in st_map and finite_or_none(st_map[s].get(mk)) is not None
                ]
                dv = [
                    float(st_map[s][mk])
                    for s in DEV_3_SITES
                    if s in st_map and finite_or_none(st_map[s].get(mk)) is not None
                ]
                if ev:
                    vals = np.array([x[0] for x in ev], dtype=np.float64)
                    exp_med.append(float(np.median(vals)))
                    exp_q25.append(float(np.percentile(vals, 25.0)))
                    exp_q75.append(float(np.percentile(vals, 75.0)))
                    wp = max(ev, key=lambda x: x[0]) if direction == "lower_better" else min(ev, key=lambda x: x[0])
                    worst_v.append(wp[0])
                    worst_id.append(wp[1])
                else:
                    exp_med.append(np.nan)
                    exp_q25.append(np.nan)
                    exp_q75.append(np.nan)
                    worst_v.append(np.nan)
                    worst_id.append("")
                dev_med.append(float(np.median(dv)) if dv else np.nan)

            ax.fill_between(xs, exp_q25, exp_q75, color="#0B3D91", alpha=0.16, zorder=2)
            ax.plot(xs, exp_med, color="#0B3D91", lw=2.4, marker="o", ms=5.5, zorder=4)
            ax.plot(xs, dev_med, color="#00897B", lw=1.9, ls="-.", marker="s", ms=4.8, zorder=4)
            ax.plot(xs, worst_v, color="#D62728", lw=2.0, ls="--", marker="^", ms=5.5, zorder=4)
            for xi, wv, wid in zip(xs, worst_v, worst_id):
                if math.isfinite(wv) and wid:
                    ax.annotate(
                        wid, (xi, wv), textcoords="offset points",
                        xytext=(0, 6 if direction == "lower_better" else -11),
                        ha="center", fontsize=7.4, fontweight="bold", color="#D62728", zorder=5,
                    )

            if all_vals:
                ylo, yhi = min(all_vals), max(all_vals)
                span = max(yhi - ylo, 0.12 * max(abs(yhi), 1.0))
                y_bot, y_top = ylo - 0.14 * span, yhi + 0.24 * span
            else:
                y_bot, y_top = 0.0, 1.0
            ax.set_ylim(y_bot, y_top)

            if n_gf > 0:
                ax.axvspan(xs[-1] - 0.22, xs[-1] + 0.22, color="#FEE2E2", alpha=0.65, zorder=1)
                ym = y_bot + 0.10 * (y_top - y_bot)
                ax.scatter([xs[-1]], [ym], s=110, color="#C62828", marker="X", edgecolors="#7F1D1D", lw=0.8, zorder=6)
                ax.annotate(
                    f"GF/ABORT ({n_gf})", (xs[-1], ym), textcoords="offset points", xytext=(0, 7),
                    ha="center", fontsize=6.6, fontweight="bold", color="#991B1B", zorder=6,
                )

            ax.set_xticks(xs)
            ax.set_xticklabels(stage_labels, fontsize=8.0)
            ax.set_ylabel(ylabel, fontsize=8.8, fontweight="bold")
            ax.grid(True, alpha=0.25)

        # Panel 6: Paired W/T/L & MECE Summary Card
        ax_card = axes[1, 2]
        ax_card.axis("off")
        p_exp = t1_paired_vs_cp117_p4a1.get("EVAL_RETEST_EXPOSED_6", {})
        p_all = t1_paired_vs_cp117_p4a1.get("ALL-9", {})

        def _wtl(g: Mapping[str, Any], k: str) -> str:
            d = g.get(k, {})
            return f"W/T/L={d.get('wins', 0)}/{d.get('ties', 0)}/{d.get('losses', 0)} (med={_fmt(d.get('median_delta'), '+.2f')})"

        card_lines = [
            "TRACK 1 PAIRED SUMMARY & MECE VERDICT",
            "CP118C T1-ULOW vs CP117 PERM_4A-1 REGIME-P",
            "-" * 44,
            f"Verdict:  {t1_mece.get('verdict')}",
            f"Gates:    G_num={t1_mece.get('G_num')} | P_skill={t1_mece.get('P_skill')} | P_rob={t1_mece.get('P_rob')}",
            f"EXPOSED-6 med dB0: {_fmt(t1_mece.get('exposed6_median_Delta_RMSE_m'), '+.2f')} m",
            f"EXPOSED-6 med F1:  {_fmt(t1_mece.get('exposed6_median_F1_50m'), '.3f')} (B0={_fmt(t1_mece.get('exposed6_median_F1_50m_B0'), '.3f')})",
            f"EXPOSED-6 med Dd:  {_fmt(t1_mece.get('exposed6_median_Dd_ratio'), '.2f')} (trade-off disclosed)",
            "",
            "Paired vs CP117 P4A1 (EVAL_RETEST_EXPOSED_6):",
            f"  RMSE_m:   {_wtl(p_exp, 'RMSE_m')}",
            f"  F1_50m:   {_wtl(p_exp, 'F1_50m')}",
            f"  Dd_ratio: {_wtl(p_exp, 'Dd_ratio')}",
            "Paired vs CP117 P4A1 (ALL-9):",
            f"  RMSE_m:   {_wtl(p_all, 'RMSE_m')}",
            f"  F1_50m:   {_wtl(p_all, 'F1_50m')}",
        ]
        ax_card.text(
            0.03, 0.96, "\n".join(card_lines), transform=ax_card.transAxes,
            va="top", ha="left", fontsize=7.8, family="monospace", color="#0F172A",
            bbox=dict(boxstyle="round,pad=0.45", facecolor="#F8FAFC", edgecolor="#94A3B8", lw=1.0),
        )

        legend_handles = [
            Line2D([0], [0], color="#0B3D91", lw=2.4, marker="o", ms=5.5, label="EVAL_RETEST_EXPOSED_6 Median"),
            Patch(facecolor="#0B3D91", alpha=0.18, label="EVAL_RETEST_EXPOSED_6 IQR"),
            Line2D([0], [0], color="#00897B", lw=1.9, ls="-.", marker="s", ms=4.8, label="DEV-3 Median (S1, S4, S8)"),
            Line2D([0], [0], color="#D62728", lw=2.0, ls="--", marker="^", ms=5.5, label="EVAL_RETEST_EXPOSED_6 Worst Site"),
            Line2D([0], [0], color="#15803D", lw=1.4, ls=":", label="Target / Neutral Reference"),
            Line2D([0], [0], marker="X", color="w", markerfacecolor="#C62828", markeredgecolor="#7F1D1D", ms=7.5, label="GUARD_FAIL / ABORT"),
        ]
        fig.legend(
            handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, 0.905),
            ncol=3, fontsize=8.2, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1",
        )
        fig.suptitle(
            f"CP118-C Track 1 (B9-DEM-RECON) — 9-Site Progression Trend | Verdict: {t1_mece.get('verdict')}\n"
            f"{EPISTEMIC_STAMP}",
            fontsize=11.0, fontweight="bold", y=0.975,
        )
        res = _save_png_within_cap(fig, out_path, TREND_PNG_CAP_BYTES, TREND_INITIAL_DPI, rel_base=rel_base)
        res["epistemic_stamp"] = EPISTEMIC_STAMP
        res["n_guard_fail_plotted"] = n_gf
        return res


# ---------------------------------------------------------------------------
# 4. Track 2 9-Site Uniform-Rock 3x3 Grid (Scale-Free ONLY, 0.0% Washout)
# ---------------------------------------------------------------------------
def render_track2_9site_3x3(
    out_path: Path,
    site_dems: Mapping[str, Mapping[str, Any]],
    t2_s1_eta_by_site: Mapping[str, np.ndarray | None],
    t2_s1_sub1_mask_by_site: Mapping[str, np.ndarray | None],
    t2_cohorts_by_site: Mapping[str, Mapping[str, Any]],
    t2_agg: Mapping[str, Any],
    t2_mece: Mapping[str, Any],
    *,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """Track 2 9-site uniform-rock 3x3 paired grid (scale-free distributions, 0.0% clip, HB-1 safe)."""
    enforce_uniform_9site_scoreboard(list(t2_cohorts_by_site.values()), context="render_track2_9site_3x3")

    with _matplotlib_agg() as (plt, LightSource, _):
        from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
        from matplotlib.patches import Rectangle

        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        fig = plt.figure(figsize=(18.8, 13.8), facecolor="white")
        outer = GridSpec(3, 3, figure=fig, left=0.025, right=0.985, top=0.875, bottom=0.068, wspace=0.12, hspace=0.35)

        exp_w1 = t2_agg["EVAL_RETEST_EXPOSED_6"]["metrics"].get("W1_slope_sub", {})
        worst_exp_id = exp_w1.get("worst_site_id")
        if worst_exp_id is None:
            for s in EVAL_RETEST_EXPOSED_6:
                r = t2_cohorts_by_site.get(s)
                if r is not None and not bool(r.get("hard_guard_pass")):
                    worst_exp_id = s
                    break

        max_clip_basin = 0.0
        max_clip_sub = 0.0
        n_aborts = 0

        for idx, sid in enumerate(ALL_9_SITES):
            r_idx, c_idx = divmod(idx, 3)
            cell = outer[r_idx, c_idx]
            cell_bb = cell.get_position(fig)
            inner = GridSpecFromSubplotSpec(1, 2, subplot_spec=cell, wspace=0.07)
            ax_gt = fig.add_subplot(inner[0, 0])
            ax_sim = fig.add_subplot(inner[0, 1])

            sdem = site_dems[sid]
            obs = np.asarray(sdem["obsH_25m"], dtype=np.float64)
            m_b = np.asarray(sdem["M_BASIN"], dtype=bool)
            m_sub = np.asarray(sdem["M_SUB_MATCH_UNION"], dtype=bool)
            obs_rel = np.maximum(0.0, obs - float(np.min(obs[m_b])))
            r_obs_sub = float(sdem["site_entry"]["morphometry"]["M_SUB_MATCH_equal_weight_mean"]["R_basin_m"])

            row = t2_cohorts_by_site.get(sid)
            sim_raw = t2_s1_eta_by_site.get(sid)
            sim = np.maximum(0.0, np.asarray(sim_raw, dtype=np.float64)) if sim_raw is not None else None
            r_sim_max = float(np.max(sim)) if sim is not None else 0.0

            vmax_shared = max(float(np.max(obs_rel[m_b])), r_sim_max, 50.0)
            clip_b = float(np.mean(obs_rel[m_b] > vmax_shared)) if np.any(m_b) else 0.0
            clip_s = float(np.mean(obs_rel[m_sub] > vmax_shared)) if np.any(m_sub) else 0.0
            max_clip_basin = max(max_clip_basin, clip_b)
            max_clip_sub = max(max_clip_sub, clip_s)

            ext_gt = _extent_km(obs.shape)
            ax_gt.imshow(_shade_terrain(obs_rel, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_gt, aspect="equal")
            ax_gt.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.8], linestyles="--", origin="lower", extent=ext_gt)
            ax_gt.contour(m_sub.astype(float), levels=[0.5], colors=["#00E5FF"], linewidths=[1.1], origin="lower", extent=ext_gt)
            ax_gt.set_title("Ground Truth (UNALIGNED)", fontsize=7.6, pad=2)
            ax_gt.tick_params(labelsize=6.2, pad=1)

            if sim is not None and row is not None:
                ext_sim = _extent_km(sim.shape)
                ax_sim.imshow(_shade_terrain(sim, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_sim, aspect="equal")
                sub1_m = t2_s1_sub1_mask_by_site.get(sid)
                if sub1_m is not None and np.any(sub1_m):
                    ax_sim.contour(np.asarray(sub1_m, dtype=float), levels=[0.5], colors=["#FFD600"], linewidths=[0.9], origin="lower", extent=ext_sim)
                ax_sim.set_title("Emergent KFV072 (0% B0)", fontsize=7.6, pad=2)
                ax_sim.tick_params(labelsize=6.2, pad=1)
                badge = str(row.get("status_badge", "FAIL"))
                metrics_line = (
                    f"W1s={_fmt(row.get('W1_slope_sub'), '.3f')}±{_fmt(row.get('W1_slope_sub_std'), '.3f')} | "
                    f"W1z={_fmt(row.get('W1_z_norm_sub'), '.3f')} | "
                    f"R={_fmt(row.get('R_sub1_m'), '.0f')}/{r_obs_sub:.0f} m | "
                    f"E={_fmt(row.get('E_grid_iso_full'), '.2f')}/{_fmt(row.get('E_grid_iso_crop160'), '.2f')}"
                )
            else:
                n_aborts += 1
                err_txt = row.get("abort_error") if row is not None else "missing s_1 cohort"
                _draw_abort_placeholder(
                    ax_sim, "Emergent [ABORT]", f"KFV072_{sid}_s_1", err_txt,
                    title_fontsize=7.6, body_fontsize=6.4,
                )
                badge = str(row.get("status_badge", "GUARD_FAIL")) if row is not None else "GUARD_FAIL"
                metrics_line = "SOLVER ABORT / GUARD_FAIL — partial or missing cohort"

            x0 = cell_bb.x0 - 0.012
            y0 = cell_bb.y0 - 0.027
            w_box = cell_bb.width + 0.022
            h_box = cell_bb.height + 0.058
            is_worst = (sid == worst_exp_id)
            edge_col = "#D62728" if is_worst else "#CBD5E1"
            lw_box = 2.6 if is_worst else 0.9
            fig.add_artist(Rectangle((x0, y0), w_box, h_box, fill=False, edgecolor=edge_col, linewidth=lw_box, transform=fig.transFigure))

            split_tag = "DEV-3" if sid in DEV_3_SITES else "EXPOSED-6"
            fg_b, bg_b = _badge_color(badge)
            badge_disp = "ISO/GAP" if badge == "ISO_PASS_MORPH_GAP" else badge
            hdr = f"{sid} {SITE_SHORT_LABELS[sid]} [{split_tag}] | R:[0,{vmax_shared:.0f}] m"
            fig.text(x0 + 0.005, y0 + h_box - 0.013, hdr, fontsize=7.7, fontweight="bold", color="#D62728" if is_worst else "#111111")
            fig.text(
                x0 + w_box - 0.005, y0 + h_box - 0.013, badge_disp, fontsize=7.0, fontweight="bold",
                ha="right", color=fg_b, bbox=dict(boxstyle="round,pad=0.15", facecolor=bg_b, edgecolor=fg_b, lw=0.8),
            )
            fig.text(x0 + 0.005, y0 + 0.004, metrics_line, fontsize=6.9, color="#1E293B")
            if is_worst:
                fig.text(
                    x0 + w_box - 0.005, y0 + 0.004, "WORST EXPOSED-6", fontsize=6.6, fontweight="bold",
                    ha="right", color="#FFFFFF", bbox=dict(boxstyle="round,pad=0.14", facecolor="#D62728", edgecolor="#D62728", lw=0.6),
                )

        worst_txt = (
            f"WORST EXPOSED-6: {worst_exp_id} ({SITE_SHORT_LABELS.get(worst_exp_id, worst_exp_id)}, "
            f"W1_slope={_fmt(exp_w1.get('worst_value'), '.3f')})"
            if worst_exp_id else "WORST EXPOSED-6: NA"
        )
        verdict_str = str(t2_mece.get("verdict", "UNKNOWN"))
        fig.suptitle(
            f"CP118-C Track 2 (B9-NEARFLAT, Uniform-Rock Scale-Free Only) — PERM_4A-1 Locked KFV072 | Verdict: {verdict_str}\n"
            f"{EPISTEMIC_STAMP}\n"
            f"EVAL_RETEST_EXPOSED_6 Median W1(slope)={_fmt(exp_w1.get('median'), '.3f')} (IQR={_fmt(exp_w1.get('iqr'), '.3f')}) | "
            f"{worst_txt} | {t2_agg['completeness_banner']}",
            fontsize=10.5, fontweight="bold", y=0.980,
        )
        fig.text(
            0.5, 0.012,
            "Fixed S1-S9 order. Uniform lith_mode=0 ONLY (S4-STRAT-R2 strictly excluded). Shared non-clipping relief scale [0, max(R_basin_obs, R_sim)] m (0.0% clip). "
            "Cyan = M_SUB_MATCH. Scale-free metrics only.",
            ha="center", fontsize=8.1, color="#475569",
        )
        res = _save_png_within_cap(fig, out_path, GRID_3X3_PNG_CAP_BYTES, GRID_3X3_INITIAL_DPI, rel_base=rel_base)
        res["epistemic_stamp"] = EPISTEMIC_STAMP
        res["scoreboard_lane"] = LANE_T2_9SITE_UNIFORM
        res["max_clipped_frac_M_BASIN"] = max_clip_basin
        res["max_clipped_frac_M_SUB_MATCH"] = max_clip_sub
        res["n_abort_placeholders"] = n_aborts
        assert_track2_firewall(res, context="render_track2_9site_3x3")
        return res


# ---------------------------------------------------------------------------
# 5. Track 2 Per-Site 3-Panel Plate (GT | Emergent Sim | Scale-Free Slope CDF)
# ---------------------------------------------------------------------------
def render_track2_site_3panel(
    out_path: Path,
    site_dem: Mapping[str, Any],
    sim_eta_s1: np.ndarray | None,
    sub1_mask: np.ndarray | None,
    obs_slopes_sub: np.ndarray,
    kfv_seed_slopes: Sequence[np.ndarray],
    cp117_seed_slopes: Sequence[np.ndarray],
    primary_cohort: Mapping[str, Any],
    cp117_p4a1_cohort: Mapping[str, Any],
    cp117_e0_cohort: Mapping[str, Any],
    *,
    solver_sha12: str = "0d27d92cb0e7",
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """Zoomable Track 2 3-panel plate with 0.0% clip, V-2 non-overlapping CDF & HB-1 abort safety."""
    enforce_uniform_9site_scoreboard([primary_cohort], context="render_track2_site_3panel")
    sid = enforce_valid_site(str(primary_cohort["site_id"]), "render_track2_site_3panel")
    sg = SITE_SPLIT_GROUP[sid]

    with _matplotlib_agg() as (plt, LightSource, _):
        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
        m_b = np.asarray(site_dem["M_BASIN"], dtype=bool)
        m_sub = np.asarray(site_dem["M_SUB_MATCH_UNION"], dtype=bool)
        obs_rel = np.maximum(0.0, obs - float(np.min(obs[m_b])))
        r_obs_sub = float(site_dem["site_entry"]["morphometry"]["M_SUB_MATCH_equal_weight_mean"]["R_basin_m"])

        sim = np.maximum(0.0, np.asarray(sim_eta_s1, dtype=np.float64)) if sim_eta_s1 is not None else None
        sim_max = float(np.max(sim)) if sim is not None else 0.0
        vmax_shared = max(float(np.max(obs_rel[m_b])), sim_max, 50.0)
        clip_b = float(np.mean(obs_rel[m_b] > vmax_shared)) if np.any(m_b) else 0.0
        clip_s = float(np.mean(obs_rel[m_sub] > vmax_shared)) if np.any(m_sub) else 0.0

        fig, axes = plt.subplots(1, 3, figsize=(16.0, 6.0), facecolor="white")
        fig.subplots_adjust(left=0.042, right=0.980, top=0.79, bottom=0.225, wspace=0.34)

        ext_gt = _extent_km(obs.shape)
        axes[0].imshow(_shade_terrain(obs_rel, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_gt, aspect="equal")
        axes[0].contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[1.0], linestyles="--", origin="lower", extent=ext_gt)
        axes[0].contour(m_sub.astype(float), levels=[0.5], colors=["#00E5FF"], linewidths=[1.3], origin="lower", extent=ext_gt)
        axes[0].set_title("Ground Truth (Observed Basin & M_SUB_MATCH)", fontsize=9.5, fontweight="bold")
        axes[0].set_xlabel("Physical extent (km) — UNALIGNED TARGET", fontsize=8.2)
        axes[0].set_ylabel("Physical extent (km)", fontsize=8.2)

        sm_rel = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=0.0, vmax=vmax_shared))
        sm_rel.set_array([])

        if sim is None:
            _draw_abort_placeholder(
                axes[1], "Emergent KFV072 (s_1) [ABORT]",
                f"CP118C_T2_KFV072_{sid}_s_1", primary_cohort.get("abort_error"),
            )
            cbar = fig.colorbar(sm_rel, ax=[axes[0]], fraction=0.046, pad=0.03, shrink=0.88)
            cbar.set_label("Relief above outlet (m)", fontsize=8.3)
        else:
            ext_sim = _extent_km(sim.shape)
            axes[1].imshow(_shade_terrain(sim, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_sim, aspect="equal")
            if sub1_mask is not None and np.any(sub1_mask):
                axes[1].contour(np.asarray(sub1_mask, dtype=float), levels=[0.5], colors=["#FFD600"], linewidths=[1.1], origin="lower", extent=ext_sim)
            axes[1].set_title("Emergent KFV072 (PERM_4A-1, 0% B0)", fontsize=9.4, fontweight="bold")
            axes[1].set_xlabel("Physical extent (km, 6 x 6 km)", fontsize=8.2)
            cbar = fig.colorbar(sm_rel, ax=[axes[0], axes[1]], fraction=0.024, pad=0.02, shrink=0.88)
            cbar.set_label("Relief above outlet (m, shared scale)", fontsize=8.3)

        # Panel 3: Scale-Free Slope CDF & Relief Comparison (V-2 non-overlapping layout)
        ax3 = axes[2]
        p99_pool = [float(np.percentile(obs_slopes_sub, 99.0))] if obs_slopes_sub.size > 0 else []
        for arr in (*kfv_seed_slopes, *cp117_seed_slopes):
            aa = np.asarray(arr, dtype=np.float64).ravel()
            if aa.size > 0:
                p99_pool.append(float(np.percentile(aa, 99.0)))
        s_max = max(0.85, 1.55 * max(p99_pool, default=0.80))
        grid_x = np.linspace(0.0, s_max, 250)
        cdf_curves: list[np.ndarray] = []

        if obs_slopes_sub.size > 0:
            so = np.sort(obs_slopes_sub)
            cy_o = np.searchsorted(so, grid_x, side="right") / float(so.size)
            ax3.plot(grid_x, cy_o, color="#111111", lw=2.2, label="Observed M_SUB_MATCH")
            cdf_curves.append(cy_o)

        b_kfv = _cdf_band_curves(grid_x, kfv_seed_slopes)
        if b_kfv is not None:
            ax3.fill_between(grid_x, b_kfv[1], b_kfv[2], color="#1F77B4", alpha=0.22)
            ax3.plot(grid_x, b_kfv[0], color="#1F77B4", lw=2.1, label="CP118C KFV072 (3-seed)")
            cdf_curves.extend([b_kfv[0], b_kfv[1], b_kfv[2]])

        b_117 = _cdf_band_curves(grid_x, cp117_seed_slopes)
        if b_117 is not None:
            ax3.fill_between(grid_x, b_117[1], b_117[2], color="#FF7F0E", alpha=0.16)
            ax3.plot(grid_x, b_117[0], color="#FF7F0E", lw=1.6, ls="--", label="CP117 P4A1 (3-seed)")
            cdf_curves.extend([b_117[0], b_117[1], b_117[2]])

        layout = _choose_nonoverlapping_cdf_layout(grid_x, cdf_curves, s_max)
        ax3.set_xlim(0.0, s_max)
        ax3.set_ylim(0.0, 1.02)
        ax3.set_xlabel("Local Slope Magnitude (m/m)", fontsize=8.5)
        ax3.set_ylabel("Empirical CDF", fontsize=8.5)
        ax3.set_title("Scale-Free Slope CDF & Relief Diff", fontsize=9.6, fontweight="bold")
        ax3.grid(True, alpha=0.25)
        if layout["legend_anchor"] is not None:
            ax3.legend(
                loc=layout["legend_loc"], bbox_to_anchor=layout["legend_anchor"],
                fontsize=7.2, framealpha=0.92,
            )
        else:
            ax3.legend(loc=layout["legend_loc"], fontsize=7.2, framealpha=0.92)

        r_sim_val = finite_or_none(primary_cohort.get("R_sub1_m"))
        r_diff_str = f"{r_sim_val - r_obs_sub:+.0f} m" if r_sim_val is not None else "NA"
        guard_tag = "STATUS: GUARD_FAIL\n" if not bool(primary_cohort.get("hard_guard_pass")) else ""
        callout = (
            f"{guard_tag}"
            f"R_sub1: {_fmt(r_sim_val, '.0f')} / {r_obs_sub:.0f} m ({r_diff_str})\n"
            f"W1(slp): {_fmt(primary_cohort.get('W1_slope_sub'), '.3f')}±{_fmt(primary_cohort.get('W1_slope_sub_std'), '.3f')}\n"
            f"W1(z):   {_fmt(primary_cohort.get('W1_z_norm_sub'), '.3f')}\n"
            f"IQR:     {_fmt(primary_cohort.get('slope_IQR'), '.3f')} (obs {_fmt(primary_cohort.get('slope_IQR_obs_sub'), '.3f')})\n"
            f"E_iso:   {_fmt(primary_cohort.get('E_grid_iso_full'), '.2f')} / {_fmt(primary_cohort.get('E_grid_iso_crop160'), '.2f')}\n"
            f"G5_sub:  {_fmt(primary_cohort.get('G5_n_passed_of_13_sub'), '.1f')}/13"
        )
        ax3.text(
            layout["callout_xy"][0], layout["callout_xy"][1], callout,
            transform=ax3.transAxes, va=layout["callout_va"], ha=layout["callout_ha"],
            fontsize=7.0, family="monospace",
            bbox=dict(
                boxstyle="round,pad=0.26",
                facecolor="#FFEBEE" if not bool(primary_cohort.get("hard_guard_pass")) else "#F8FAFC",
                edgecolor="#C62828" if not bool(primary_cohort.get("hard_guard_pass")) else "#94A3B8",
                lw=0.8,
            ),
        )

        badge = str(primary_cohort.get("status_badge", "FAIL"))
        fg_b, bg_b = _badge_color(badge)
        fig.suptitle(
            f"{sid} {SITE_SHORT_LABELS[sid]} [{sg}] — Track 2 CP118C-T2-KFV072 (Uniform Rock) | PERM_4A-1 sha={solver_sha12}\n"
            f"{EPISTEMIC_STAMP_SHORT}",
            fontsize=10.3, fontweight="bold", y=0.968,
        )
        fig.text(
            0.975, 0.945, badge, fontsize=8.6, fontweight="bold", ha="right", color=fg_b,
            bbox=dict(boxstyle="round,pad=0.24", facecolor=bg_b, edgecolor=fg_b, lw=1.0),
        )

        footer = [
            f"CP118C KFV072 (3s): W1s={_fmt(primary_cohort.get('W1_slope_sub'), '.3f')}, W1z={_fmt(primary_cohort.get('W1_z_norm_sub'), '.3f')}, "
            f"R={_fmt(primary_cohort.get('R_sub1_m'), '.0f')} m, s50={_fmt(primary_cohort.get('slope_q50'), '.3f')}, IQR={_fmt(primary_cohort.get('slope_IQR'), '.3f')}, "
            f"G5={_fmt(primary_cohort.get('G5_n_passed_of_13_sub'), '.1f')}/13, E={_fmt(primary_cohort.get('E_grid_iso_full'), '.2f')}/{_fmt(primary_cohort.get('E_grid_iso_crop160'), '.2f')}",
            f"CP117  P4A1   (3s): W1s={_fmt(cp117_p4a1_cohort.get('W1_slope_sub'), '.3f')}, W1z={_fmt(cp117_p4a1_cohort.get('W1_z_norm_sub'), '.3f')}, "
            f"R={_fmt(cp117_p4a1_cohort.get('R_sub1_m'), '.0f')} m, s50={_fmt(cp117_p4a1_cohort.get('slope_q50'), '.3f')}, IQR={_fmt(cp117_p4a1_cohort.get('slope_IQR'), '.3f')}, "
            f"G5={_fmt(cp117_p4a1_cohort.get('G5_n_passed_of_13_sub'), '.1f')}/13, E={_fmt(cp117_p4a1_cohort.get('E_grid_iso_full'), '.2f')}/{_fmt(cp117_p4a1_cohort.get('E_grid_iso_crop160'), '.2f')}",
            f"CP117  E0     (3s): W1s={_fmt(cp117_e0_cohort.get('W1_slope_sub'), '.3f')}, W1z={_fmt(cp117_e0_cohort.get('W1_z_norm_sub'), '.3f')}, "
            f"R={_fmt(cp117_e0_cohort.get('R_sub1_m'), '.0f')} m, G5={_fmt(cp117_e0_cohort.get('G5_n_passed_of_13_sub'), '.1f')}/13, "
            f"E={_fmt(cp117_e0_cohort.get('E_grid_iso_full'), '.2f')}/{_fmt(cp117_e0_cohort.get('E_grid_iso_crop160'), '.2f')}",
        ]
        fig.text(0.5, 0.016, "\n".join(footer), ha="center", va="bottom", fontsize=7.5, family="monospace", color="#1A1A1A")
        res = _save_png_within_cap(fig, out_path, SITE_PLATE_PNG_CAP_BYTES, SITE_PLATE_INITIAL_DPI, rel_base=rel_base)
        res["epistemic_stamp"] = EPISTEMIC_STAMP
        res["scoreboard_lane"] = LANE_T2_9SITE_UNIFORM
        res["clipped_frac_M_BASIN"] = clip_b
        res["clipped_frac_M_SUB_MATCH"] = clip_s
        res["vmax_shared_m"] = vmax_shared
        res["callout_layout"] = layout["layout_name"]
        res["callout_overlap_points"] = int(layout["callout_overlap_points"])
        res["legend_overlap_points"] = int(layout["legend_overlap_points"])
        res["is_abort_placeholder"] = bool(sim is None)
        assert_track2_firewall(res, context=f"render_track2_site_3panel:{sid}")
        return res


# ---------------------------------------------------------------------------
# 6. Track 2 9-Site Uniform-Rock Progression Trend (Scale-Free ONLY, V-1)
# ---------------------------------------------------------------------------
def render_track2_9site_progression_trend(
    out_path: Path,
    cp117_t2_e0_site: Mapping[str, Mapping[str, Any]],
    cp117_t2_p4a1_site: Mapping[str, Mapping[str, Any]],
    t2_cohorts_by_site: Mapping[str, Mapping[str, Any]],
    t2_mece: Mapping[str, Any],
    *,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """2x2 strictly scale-free Track 2 uniform-rock progression trend (V-1 top legend, HB-1 safe)."""
    enforce_uniform_9site_scoreboard(list(t2_cohorts_by_site.values()), context="render_track2_9site_progression_trend")
    stages = [
        ("CP117 E0\n(REGIME-P)", cp117_t2_e0_site),
        ("CP117 P4A1\n(REGIME-P)", cp117_t2_p4a1_site),
        ("CP118C P4A1\n(T2-KFV072)", t2_cohorts_by_site),
    ]
    stage_labels = [s[0] for s in stages]
    xs = np.arange(len(stages), dtype=np.float64)
    exp_colors = ["#1F77B4", "#2CA02C", "#9467BD", "#8C564B", "#E377C2", "#17BECF"]
    exp_cmap = {sid: exp_colors[i % len(exp_colors)] for i, sid in enumerate(EVAL_RETEST_EXPOSED_6)}
    n_gf = sum(1 for s in ALL_9_SITES if s in t2_cohorts_by_site and not bool(t2_cohorts_by_site[s].get("hard_guard_pass")))

    with _matplotlib_agg() as (plt, _, _):
        from matplotlib.lines import Line2D
        from matplotlib.patches import Patch

        fig, axes = plt.subplots(2, 2, figsize=(15.8, 9.8), facecolor="white")
        fig.subplots_adjust(left=0.065, right=0.975, top=0.795, bottom=0.105, wspace=0.22, hspace=0.33)

        panel_specs = [
            (axes[0, 0], "W1_slope_sub", "Scale-Matched W1(slope) vs M_SUB_MATCH", "lower_better", 0.10),
            (axes[0, 1], "E_grid_iso_full", "Grid Isotropy E_grid_iso (Full Interior)", "lower_better", 1.25),
            (axes[1, 0], "abs_rel_R_err_sub", "|Relative Relief Error| vs M_SUB_MATCH", "lower_better", 0.35),
            (axes[1, 1], "G5_n_passed_of_13_sub", "Scale-Matched G5 Metrics Passed (of 13)", "higher_better", 8.0),
        ]

        for ax, mk, ylabel, direction, guide in panel_specs:
            all_vals: list[float] = [guide]
            ax.axhline(guide, color="#15803D", ls=":", lw=1.4, zorder=1)

            for sid in ALL_9_SITES:
                ys = [finite_or_none((st_map.get(sid) or {}).get(mk)) for _, st_map in stages]
                if all(v is None for v in ys):
                    continue
                all_vals.extend(v for v in ys if v is not None)
                yarr = np.array([np.nan if v is None else v for v in ys], dtype=np.float64)
                if sid in DEV_3_SITES:
                    ax.plot(xs, yarr, color="#94A3B8", ls="--", lw=1.0, alpha=0.55, zorder=2)
                else:
                    ax.plot(xs, yarr, color=exp_cmap[sid], lw=1.0, alpha=0.45, zorder=2)

            exp_med, exp_q25, exp_q75, dev_med, worst_v, worst_id = [], [], [], [], [], []
            for _, st_map in stages:
                ev = [
                    (float(st_map[s][mk]), s)
                    for s in EVAL_RETEST_EXPOSED_6
                    if s in st_map and finite_or_none(st_map[s].get(mk)) is not None
                ]
                dv = [
                    float(st_map[s][mk])
                    for s in DEV_3_SITES
                    if s in st_map and finite_or_none(st_map[s].get(mk)) is not None
                ]
                if ev:
                    vals = np.array([x[0] for x in ev], dtype=np.float64)
                    exp_med.append(float(np.median(vals)))
                    exp_q25.append(float(np.percentile(vals, 25.0)))
                    exp_q75.append(float(np.percentile(vals, 75.0)))
                    wp = max(ev, key=lambda x: x[0]) if direction == "lower_better" else min(ev, key=lambda x: x[0])
                    worst_v.append(wp[0])
                    worst_id.append(wp[1])
                else:
                    exp_med.append(np.nan)
                    exp_q25.append(np.nan)
                    exp_q75.append(np.nan)
                    worst_v.append(np.nan)
                    worst_id.append("")
                dev_med.append(float(np.median(dv)) if dv else np.nan)

            ax.fill_between(xs, exp_q25, exp_q75, color="#0B3D91", alpha=0.16, zorder=2)
            ax.plot(xs, exp_med, color="#0B3D91", lw=2.4, marker="o", ms=5.8, zorder=4)
            ax.plot(xs, dev_med, color="#00897B", lw=1.9, ls="-.", marker="s", ms=5.0, zorder=4)
            ax.plot(xs, worst_v, color="#D62728", lw=2.0, ls="--", marker="^", ms=5.8, zorder=4)
            for xi, wv, wid in zip(xs, worst_v, worst_id):
                if math.isfinite(wv) and wid:
                    ax.annotate(
                        wid, (xi, wv), textcoords="offset points",
                        xytext=(0, 6 if direction == "lower_better" else -11),
                        ha="center", fontsize=7.6, fontweight="bold", color="#D62728", zorder=5,
                    )

            ylo, yhi = min(all_vals), max(all_vals)
            span = max(yhi - ylo, 0.12 * max(abs(yhi), 1.0))
            if mk == "G5_n_passed_of_13_sub":
                y_bot, y_top = 0.0, 13.8
            else:
                y_bot = max(0.0, ylo - 0.12 * span)
                y_top = yhi + 0.25 * span
            ax.set_ylim(y_bot, y_top)

            if n_gf > 0:
                ax.axvspan(xs[-1] - 0.20, xs[-1] + 0.20, color="#FEE2E2", alpha=0.65, zorder=1)
                ym = y_bot + 0.10 * (y_top - y_bot)
                ax.scatter([xs[-1]], [ym], s=110, color="#C62828", marker="X", edgecolors="#7F1D1D", lw=0.8, zorder=6)
                ax.annotate(
                    f"GF/ABORT ({n_gf})", (xs[-1], ym), textcoords="offset points", xytext=(0, 7),
                    ha="center", fontsize=6.6, fontweight="bold", color="#991B1B", zorder=6,
                )

            ax.set_xticks(xs)
            ax.set_xticklabels(stage_labels, fontsize=8.4)
            ax.set_ylabel(ylabel, fontsize=8.8, fontweight="bold")
            ax.grid(True, alpha=0.25)

        legend_handles = [
            Line2D([0], [0], color="#0B3D91", lw=2.4, marker="o", ms=5.5, label="EVAL_RETEST_EXPOSED_6 Median"),
            Patch(facecolor="#0B3D91", alpha=0.18, label="EVAL_RETEST_EXPOSED_6 IQR"),
            Line2D([0], [0], color="#00897B", lw=1.9, ls="-.", marker="s", ms=4.8, label="DEV-3 Median (S1, S4, S8)"),
            Line2D([0], [0], color="#D62728", lw=2.0, ls="--", marker="^", ms=5.5, label="EVAL_RETEST_EXPOSED_6 Worst Site"),
            Line2D([0], [0], color="#15803D", lw=1.4, ls=":", label="Target Threshold"),
            Line2D([0], [0], marker="X", color="w", markerfacecolor="#C62828", markeredgecolor="#7F1D1D", ms=7.5, label="GUARD_FAIL / ABORT"),
        ]
        fig.legend(
            handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, 0.898),
            ncol=3, fontsize=8.2, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1",
        )
        fig.suptitle(
            f"CP118-C Track 2 (B9-NEARFLAT, Uniform-Rock Scale-Free Only) — 9-Site Progression | Verdict: {t2_mece.get('verdict')}\n"
            f"{EPISTEMIC_STAMP} | Uniform lith_mode=0 ONLY (S4-STRAT-R2 Excluded)",
            fontsize=10.6, fontweight="bold", y=0.974,
        )
        res = _save_png_within_cap(fig, out_path, TREND_PNG_CAP_BYTES, TREND_INITIAL_DPI, rel_base=rel_base)
        res["epistemic_stamp"] = EPISTEMIC_STAMP
        res["scoreboard_lane"] = LANE_T2_9SITE_UNIFORM
        res["n_guard_fail_plotted"] = n_gf
        assert_track2_firewall(res, context="render_track2_9site_progression_trend")
        return res


# ---------------------------------------------------------------------------
# 7. Strictly Separated DEV-3 S4 Mild-Stratigraphy Pivot 2x2 Showcase
# ---------------------------------------------------------------------------
def render_s4_mild_strat_pivot_2x2(
    out_path: Path,
    s4_dem: Mapping[str, Any],
    obs_slopes_sub_s4: np.ndarray,
    cp117_s4_slopes: Sequence[np.ndarray],
    s4_rows_by_id: Mapping[str, Mapping[str, Any]],
    s4_etas_by_id: Mapping[str, np.ndarray | None],
    s4_slopes_by_id: Mapping[str, np.ndarray],
    s4_eval: Mapping[str, Any],
    *,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """2x2 paired terrain + slope-CDF showcase for Block S4-STRAT-R2 (DEV-3 S4 ONLY, 0.0% clip, V-2)."""
    enforce_s4_pivot_only(str(s4_dem["site_entry"]["site_id"]), "render_s4_mild_strat_pivot_2x2")
    for aid, r in s4_rows_by_id.items():
        enforce_s4_pivot_only(str(r.get("site_id", "")), f"render_s4_mild_strat_pivot_2x2:{aid}")

    obs = np.asarray(s4_dem["obsH_25m"], dtype=np.float64)
    m_b = np.asarray(s4_dem["M_BASIN"], dtype=bool)
    m_sub = np.asarray(s4_dem["M_SUB_MATCH_UNION"], dtype=bool)
    obs_rel = np.maximum(0.0, obs - float(np.min(obs[m_b])))
    obs_sub = s4_dem["site_entry"]["morphometry"]["M_SUB_MATCH_equal_weight_mean"]
    r_obs_sub = float(obs_sub["R_basin_m"])

    arm_meta = (
        ("S4_LITH2_MILD40", "S4-LITH2-MILD40 (2-bed K=0.40/0.45)"),
        ("S4_LITH2_MILD50", "S4-LITH2-MILD50 (2-bed K=0.50/0.55)"),
        ("S4_LITH1_MIDBENCH", "S4-LITH1-MIDBENCH (z_T=105 m, K=0.35)"),
        ("S4_MILD_NC_BURIED", "S4-MILD-NC-BURIED (Matched Null)"),
    )

    valid_maxes = [float(np.max(obs_rel[m_b]))]
    for aid, _ in arm_meta:
        arr = s4_etas_by_id.get(aid)
        if arr is not None:
            valid_maxes.append(float(np.max(arr)))
    vmax_shared = max(max(valid_maxes), 50.0)
    clip_b = float(np.mean(obs_rel[m_b] > vmax_shared)) if np.any(m_b) else 0.0
    clip_s = float(np.mean(obs_rel[m_sub] > vmax_shared)) if np.any(m_sub) else 0.0

    cp117_s1_slp = cp117_s4_slopes[0] if cp117_s4_slopes else np.array([], dtype=np.float64)
    max_callout_ov = 0
    max_legend_ov = 0
    n_aborts = 0

    with _matplotlib_agg() as (plt, LightSource, _):
        from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
        from matplotlib.patches import Rectangle

        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        fig = plt.figure(figsize=(18.6, 11.4), facecolor="white")
        outer = GridSpec(2, 2, figure=fig, left=0.025, right=0.985, top=0.865, bottom=0.065, wspace=0.11, hspace=0.28)
        ext_gt = _extent_km(obs.shape)

        for idx, (aid, title) in enumerate(arm_meta):
            r_idx, c_idx = divmod(idx, 2)
            cell = outer[r_idx, c_idx]
            bb = cell.get_position(fig)
            inner = GridSpecFromSubplotSpec(1, 3, subplot_spec=cell, width_ratios=[1.0, 1.0, 1.25], wspace=0.22)
            ax_gt = fig.add_subplot(inner[0, 0])
            ax_sim = fig.add_subplot(inner[0, 1])
            ax_cdf = fig.add_subplot(inner[0, 2])

            ax_gt.imshow(_shade_terrain(obs_rel, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_gt, aspect="equal")
            ax_gt.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.8], linestyles="--", origin="lower", extent=ext_gt)
            ax_gt.contour(m_sub.astype(float), levels=[0.5], colors=["#00E5FF"], linewidths=[1.1], origin="lower", extent=ext_gt)
            ax_gt.set_title("S4 Ground Truth", fontsize=8.0, pad=2)
            ax_gt.tick_params(labelsize=6.4, pad=1)

            row = s4_rows_by_id.get(aid) or {}
            sim_raw = s4_etas_by_id.get(aid)
            if sim_raw is not None:
                sim = np.maximum(0.0, np.asarray(sim_raw, dtype=np.float64))
                ax_sim.imshow(_shade_terrain(sim, ls, cmap, 0.0, vmax_shared), origin="lower", extent=_extent_km(sim.shape), aspect="equal")
                ax_sim.set_title("Emergent (s_1, 0% B0)", fontsize=8.0, pad=2)
                ax_sim.tick_params(labelsize=6.4, pad=1)
            else:
                n_aborts += 1
                _draw_abort_placeholder(
                    ax_sim, "Emergent [ABORT]", aid, row.get("abort_error"),
                    title_fontsize=7.8, body_fontsize=6.5,
                )

            arm_slp = s4_slopes_by_id.get(aid)
            p99_list = [
                float(np.percentile(a, 99.0))
                for a in (obs_slopes_sub_s4, arm_slp, cp117_s1_slp)
                if a is not None and np.asarray(a).size > 0
            ]
            s_max = max(0.85, 1.55 * max(p99_list, default=0.75))
            grid_x = np.linspace(0.0, s_max, 240)
            cdf_curves: list[np.ndarray] = []

            if obs_slopes_sub_s4.size > 0:
                so = np.sort(obs_slopes_sub_s4)
                cy_o = np.searchsorted(so, grid_x, side="right") / float(so.size)
                ax_cdf.plot(grid_x, cy_o, color="#111111", lw=2.0, label="Obs S4")
                cdf_curves.append(cy_o)
            if arm_slp is not None and np.asarray(arm_slp).size > 0:
                sa = np.sort(np.asarray(arm_slp, dtype=np.float64).ravel())
                cy_a = np.searchsorted(sa, grid_x, side="right") / float(sa.size)
                ax_cdf.plot(grid_x, cy_a, color="#1F77B4", lw=2.0, label="Arm (s_1)")
                cdf_curves.append(cy_a)
            if cp117_s1_slp.size > 0:
                sb = np.sort(cp117_s1_slp)
                cy_b = np.searchsorted(sb, grid_x, side="right") / float(sb.size)
                ax_cdf.plot(grid_x, cy_b, color="#FF7F0E", lw=1.5, ls="--", label="CP117 L0")
                cdf_curves.append(cy_b)

            layout = _choose_nonoverlapping_cdf_layout(grid_x, cdf_curves, s_max)
            max_callout_ov = max(max_callout_ov, int(layout["callout_overlap_points"]))
            max_legend_ov = max(max_legend_ov, int(layout["legend_overlap_points"]))
            ax_cdf.set_xlim(0.0, s_max)
            ax_cdf.set_ylim(0.0, 1.02)
            ax_cdf.set_xlabel("Slope (m/m)", fontsize=7.5)
            ax_cdf.set_ylabel("CDF", fontsize=7.5)
            ax_cdf.set_title("Scale-Free Slope CDF", fontsize=8.0, pad=2)
            ax_cdf.tick_params(labelsize=6.6)
            ax_cdf.grid(True, alpha=0.25)
            if layout["legend_anchor"] is not None:
                ax_cdf.legend(loc=layout["legend_loc"], bbox_to_anchor=layout["legend_anchor"], fontsize=6.5, framealpha=0.92)
            else:
                ax_cdf.legend(loc=layout["legend_loc"], fontsize=6.5, framealpha=0.92)

            arm_gate = (s4_eval.get("by_arm") or {}).get(aid)
            gate_lbl = ("H2_PASS" if arm_gate["pass"] else "H2_FAIL") if arm_gate is not None else "CONTROL"
            callout = (
                f"{gate_lbl}\n"
                f"W1s={_fmt(row.get('W1_slope_sub'), '.3f')}\n"
                f"HI={_fmt(row.get('hypsometric_integral'), '.3f')}\n"
                f"s50={_fmt(row.get('slope_q50'), '.3f')}\n"
                f"IQR={_fmt(row.get('slope_IQR'), '.3f')}\n"
                f"R={_fmt(row.get('R_sub1_m'), '.0f')}/{r_obs_sub:.0f}m\n"
                f"E={_fmt(row.get('E_grid_iso_full'), '.2f')}"
            )
            ax_cdf.text(
                layout["callout_xy"][0], layout["callout_xy"][1], callout,
                transform=ax_cdf.transAxes, va=layout["callout_va"], ha=layout["callout_ha"],
                fontsize=6.5, family="monospace",
                bbox=dict(
                    boxstyle="round,pad=0.22",
                    facecolor="#FFEBEE" if not bool(row.get("hard_guard_pass")) else "#F8FAFC",
                    edgecolor="#C62828" if not bool(row.get("hard_guard_pass")) else "#94A3B8",
                    lw=0.75,
                ),
            )

            x0, y0 = bb.x0 - 0.010, bb.y0 - 0.026
            wb, hb = bb.width + 0.020, bb.height + 0.056
            fig.add_artist(Rectangle((x0, y0), wb, hb, fill=False, edgecolor="#94A3B8", lw=1.1, transform=fig.transFigure))
            badge = str(row.get("status_badge", "GUARD_FAIL"))
            fg_b, bg_b = _badge_color(badge)
            fig.text(x0 + 0.005, y0 + hb - 0.014, f"{title} | R:[0,{vmax_shared:.0f}] m", fontsize=8.4, fontweight="bold")
            fig.text(
                x0 + wb - 0.005, y0 + hb - 0.014, badge, fontsize=7.4, fontweight="bold", ha="right",
                color=fg_b, bbox=dict(boxstyle="round,pad=0.16", facecolor=bg_b, edgecolor=fg_b, lw=0.8),
            )
            mline = (
                f"hf_max={_fmt(row.get('max_hard_frac_final'), '.3f')} | "
                f"n>Sc_loc={row.get('n_4nb_gt_Sc_local')} ({_fmt(row.get('frac_4nb_gt_Sc_local_pct'), '.3f')}%, max={_fmt(row.get('max_s4_over_Sc_local'), '.2f')}x) | "
                f"Dd={_fmt(row.get('Dd_km_per_km2'), '.2f')} km/km^2 | G5={row.get('G5_n_passed_of_13_sub')}/13"
            )
            fig.text(x0 + 0.005, y0 + 0.005, mline, fontsize=7.2, color="#1E293B")

        fig.suptitle(
            f"CP118-C Block S4-STRAT-R2 (DEV-3 S4 ONLY — STRICTLY SEPARATED FROM 9-SITE UNIFORM-ROCK SCOREBOARD)\n"
            f"S4 Mild-Stratigraphy Pivot 2x2 Showcase | Verdict: {s4_eval.get('verdict')} | H2_S4_MILD_PASS={s4_eval.get('H2_S4_MILD_PASS')}",
            fontsize=11.0, fontweight="bold", y=0.968,
        )
        fig.text(
            0.5, 0.012,
            f"DEV-3 S4 Upper Twin Cr. ONLY (seed s_1, 0% B0, scale-free). Shared non-clipping scale [0, {vmax_shared:.0f}] m (0.0% clip). "
            f"Obs M_SUB_MATCH: R={r_obs_sub:.0f} m, HI={obs_sub['hypsometric_integral']:.3f}, s50={obs_sub['slope_q50']:.3f}, IQR={obs_sub['slope_IQR']:.3f}.",
            ha="center", fontsize=8.1, color="#475569",
        )
        res = _save_png_within_cap(fig, out_path, GRID_3X3_PNG_CAP_BYTES, GRID_3X3_INITIAL_DPI, rel_base=rel_base)
        res["scoreboard_lane"] = LANE_S4_PIVOT_SEPARATED
        res["clipped_frac_M_BASIN"] = clip_b
        res["clipped_frac_M_SUB_MATCH"] = clip_s
        res["vmax_shared_m"] = vmax_shared
        res["max_callout_overlap_points"] = max_callout_ov
        res["max_legend_overlap_points"] = max_legend_ov
        res["n_abort_placeholders"] = n_aborts
        assert_track2_firewall(res, context="render_s4_mild_strat_pivot_2x2")
        return res


# ---------------------------------------------------------------------------
# 8. Strictly Separated DEV-3 S4 Stratigraphy Progression Trend (CP117->118B->118C)
# ---------------------------------------------------------------------------
def render_s4_strat_progression_trend(
    out_path: Path,
    s4_dem: Mapping[str, Any],
    cp117_s4_s1_row: Mapping[str, Any],
    cp118b_t2_by_id: Mapping[str, Mapping[str, Any]],
    s4_rows_by_id: Mapping[str, Mapping[str, Any]],
    s4_eval: Mapping[str, Any],
    *,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """2x3 DEV-3 S4 stratigraphy progression trend across CP117 LITH0 -> CP118-B -> CP118-C (V-1 + HB-1)."""
    enforce_s4_pivot_only(str(s4_dem["site_entry"]["site_id"]), "render_s4_strat_progression_trend")
    for aid, r in s4_rows_by_id.items():
        enforce_s4_pivot_only(str(r.get("site_id", "")), f"render_s4_strat_progression_trend:{aid}")

    obs_sub = s4_dem["site_entry"]["morphometry"]["M_SUB_MATCH_equal_weight_mean"]
    obs_hi = float(obs_sub["hypsometric_integral"])
    obs_s50 = float(obs_sub["slope_q50"])
    obs_iqr = float(obs_sub["slope_IQR"])
    obs_r = float(obs_sub["R_basin_m"])

    def _entry(label: str, epoch: str, role: str, row: Mapping[str, Any] | None) -> dict[str, Any]:
        r = row or {}
        return {
            "label": label, "epoch": epoch, "role": role,
            "W1_slope_sub": finite_or_none(r.get("W1_slope_sub")),
            "hypsometric_integral": finite_or_none(r.get("hypsometric_integral")),
            "slope_q50": finite_or_none(r.get("slope_q50")),
            "slope_IQR": finite_or_none(r.get("slope_IQR")),
            "R_sub1_m": finite_or_none(r.get("R_sub1_m")),
            "E_grid_iso_full": finite_or_none(r.get("E_grid_iso_full")),
            "hard_guard_pass": bool(r.get("hard_guard_pass", False)),
            "abort_error": r.get("abort_error"),
        }

    entries: list[dict[str, Any]] = [
        _entry("CP117\nLITH0", "CP117", "baseline", cp117_s4_s1_row),
        _entry("118B\nNC-BUR", "CP118-B", "negative_control", cp118b_t2_by_id.get("T2_S4_NC_BURIED")),
        _entry("118B\nNC-ERO", "CP118-B", "negative_control", cp118b_t2_by_id.get("T2_S4_NC_ERODED")),
        _entry("118B\nL1-BASE", "CP118-B", "strong_strat", cp118b_t2_by_id.get("T2_S4_LITH1_BASE")),
        _entry("118B\nL1-CLF", "CP118-B", "strong_strat", cp118b_t2_by_id.get("T2_S4_LITH1_CLIFF")),
        _entry("118B\nL1-TGT", "CP118-B", "strong_strat", cp118b_t2_by_id.get("T2_S4_LITH1_TIGHT")),
        _entry("118B\nL2-CYC", "CP118-B", "strong_strat", cp118b_t2_by_id.get("T2_S4_LITH2_CYCLIC")),
        _entry("118C\nMILD40", "CP118-C", "mild_strat", s4_rows_by_id.get("S4_LITH2_MILD40")),
        _entry("118C\nMILD50", "CP118-C", "mild_strat", s4_rows_by_id.get("S4_LITH2_MILD50")),
        _entry("118C\nMIDBCH", "CP118-C", "mild_strat", s4_rows_by_id.get("S4_LITH1_MIDBENCH")),
        _entry("118C\nNC-BUR", "CP118-C", "negative_control", s4_rows_by_id.get("S4_MILD_NC_BURIED")),
    ]

    epoch_shades = {"CP117": "#F1F5F9", "CP118-B": "#FFF8E7", "CP118-C": "#EEF6FF"}
    role_style = {
        "baseline": ("#475569", "D"),
        "negative_control": ("#7C3AED", "v"),
        "strong_strat": ("#D97706", "s"),
        "mild_strat": ("#1D4ED8", "o"),
    }
    n_gf_c = sum(1 for e in entries if e["epoch"] == "CP118-C" and not e["hard_guard_pass"])

    with _matplotlib_agg() as (plt, _, _):
        from matplotlib.lines import Line2D

        fig, axes = plt.subplots(2, 3, figsize=(18.2, 10.2), facecolor="white", sharex=True)
        fig.subplots_adjust(left=0.055, right=0.985, top=0.795, bottom=0.145, wspace=0.20, hspace=0.22)
        xs = np.arange(len(entries), dtype=np.float64)
        labels = [e["label"] for e in entries]

        spans = ((0, 0, "CP117 LITH0"), (1, 6, "CP118-B Strong (K=0.15-0.20)"), (7, 10, "CP118-C Mild/MidBench (K=0.35-0.50)"))
        panels = [
            (axes[0, 0], "W1_slope_sub", "W1(slope) vs S4 M_SUB (Pass <= 0.095)", 0.095, (0.0, 0.095), None),
            (axes[0, 1], "hypsometric_integral", "Hypsometric Integral HI (Pass [0.45, 0.60])", obs_hi, (0.45, 0.60), "Obs HI"),
            (axes[0, 2], "slope_q50", "Median Slope s50 (m/m; dashed = Obs)", obs_s50, None, "Obs s50"),
            (axes[1, 0], "slope_IQR", "Slope IQR (Pass >= 0.110; dashed = Obs)", obs_iqr, (0.110, 0.35), "Obs IQR"),
            (axes[1, 1], "R_sub1_m", "Emergent Relief R_sub1 (m; +/-25% band)", obs_r, (0.75 * obs_r, 1.25 * obs_r), "Obs R"),
            (axes[1, 2], "E_grid_iso_full", "Grid Isotropy E_grid_iso (Pass <= 1.25)", 1.25, None, None),
        ]

        for ax, mk, ylabel, ref_line, band, _ in panels:
            for s0, s1, lbl_sp in spans:
                ep = "CP117" if s0 == 0 else ("CP118-B" if s0 == 1 else "CP118-C")
                ax.axvspan(s0 - 0.5, s1 + 0.5, color=epoch_shades[ep], alpha=0.80, zorder=0)
                if s0 > 0:
                    ax.axvline(s0 - 0.5, color="#CBD5E1", lw=0.9, zorder=1)
            if band is not None:
                ax.axhspan(band[0], band[1], color="#DCFCE7", alpha=0.50, zorder=1)
            if ref_line is not None:
                ax.axhline(ref_line, color="#15803D", ls="--", lw=1.3, zorder=2)

            vals: list[float] = [ref_line] if ref_line is not None else []
            if mk == "slope_IQR":
                ax.axhline(0.110, color="#0F766E", ls=":", lw=1.2, zorder=2)
                vals.append(0.110)

            abort_xs: list[float] = []
            for xi, e in zip(xs, entries):
                v = e.get(mk)
                if v is None:
                    abort_xs.append(float(xi))
                    continue
                vals.append(float(v))
                col, shp = role_style[e["role"]]
                ax.scatter(
                    [xi], [v], s=72, color=col, marker=shp,
                    edgecolors="#C62828" if not e["hard_guard_pass"] else "#111111",
                    linewidths=1.8 if not e["hard_guard_pass"] else 0.8, zorder=4,
                )
                if not e["hard_guard_pass"]:
                    ax.axvspan(xi - 0.34, xi + 0.34, color="#FEE2E2", alpha=0.55, zorder=1)
                    ax.scatter([xi], [v], s=125, color="#C62828", marker="X", edgecolors="#7F1D1D", lw=0.8, zorder=6)
                    ax.annotate("GF", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=6.5, fontweight="bold", color="#991B1B")

            ylo, yhi = (min(vals), max(vals)) if vals else (0.0, 1.0)
            span_y = max(yhi - ylo, 0.12 * max(abs(yhi), 1.0))
            y_bot = max(0.0, ylo - 0.14 * span_y)
            y_top = yhi + 0.22 * span_y
            ax.set_ylim(y_bot, y_top)

            y_ab = y_bot + 0.09 * (y_top - y_bot)
            for xi_ab in abort_xs:
                ax.axvspan(xi_ab - 0.34, xi_ab + 0.34, color="#FEE2E2", alpha=0.75, zorder=1)
                ax.scatter([xi_ab], [y_ab], s=118, color="#C62828", marker="X", edgecolors="#7F1D1D", lw=0.8, zorder=6)
                ax.annotate("ABORT", (xi_ab, y_ab), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=6.2, fontweight="bold", color="#991B1B")

            ax.set_ylabel(ylabel, fontsize=8.4, fontweight="bold")
            ax.grid(True, axis="y", alpha=0.25)
            ax.set_xlim(-0.6, len(entries) - 0.4)

        for ax in (axes[0, 0], axes[0, 1], axes[0, 2]):
            for s0, s1, lbl_sp in spans:
                ax.text(
                    0.5 * (s0 + s1), 1.02, lbl_sp, transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=7.2, fontweight="bold", color="#334155",
                )
        for ax in (axes[1, 0], axes[1, 1], axes[1, 2]):
            ax.set_xticks(xs)
            ax.set_xticklabels(labels, fontsize=7.4)

        legend_handles = [
            Line2D([0], [0], marker="D", color="w", markerfacecolor="#475569", markeredgecolor="#111", ms=7, label="CP117 LITH0 Baseline"),
            Line2D([0], [0], marker="s", color="w", markerfacecolor="#D97706", markeredgecolor="#111", ms=7, label="CP118-B Strong Caprock (K=0.15-0.20)"),
            Line2D([0], [0], marker="o", color="w", markerfacecolor="#1D4ED8", markeredgecolor="#111", ms=7, label="CP118-C Mild / MidBench (K=0.35-0.50)"),
            Line2D([0], [0], marker="v", color="w", markerfacecolor="#7C3AED", markeredgecolor="#111", ms=7, label="Negative Control (Buried / Eroded)"),
            Line2D([0], [0], color="#15803D", ls="--", lw=1.4, label="Observed S4 / Pass Threshold"),
            Line2D([0], [0], marker="X", color="w", markerfacecolor="#C62828", markeredgecolor="#7F1D1D", ms=7.5, label="GUARD_FAIL / ABORT"),
        ]
        fig.legend(
            handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, 0.898),
            ncol=3, fontsize=8.1, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1",
        )
        fig.suptitle(
            f"CP118-C Block S4-STRAT-R2 (DEV-3 S4 ONLY — STRICTLY SEPARATED FROM 9-SITE UNIFORM-ROCK SCOREBOARD)\n"
            f"S4 Stratigraphy Progression Trend (CP117 -> CP118-B -> CP118-C) | Verdict: {s4_eval.get('verdict')} | H2_S4_MILD_PASS={s4_eval.get('H2_S4_MILD_PASS')}",
            fontsize=10.6, fontweight="bold", y=0.974,
        )
        res = _save_png_within_cap(fig, out_path, TREND_PNG_CAP_BYTES, TREND_INITIAL_DPI, rel_base=rel_base)
        res["scoreboard_lane"] = LANE_S4_PIVOT_SEPARATED
        res["n_cp118c_guard_fail_plotted"] = n_gf_c
        assert_track2_firewall(res, context="render_s4_strat_progression_trend")
        return res


# ---------------------------------------------------------------------------
# 9. Master 24-PNG Media Orchestrator
# ---------------------------------------------------------------------------
def render_all_cp118c_media(
    *,
    out_media_dir: Path,
    site_dems: Mapping[str, Mapping[str, Any]],
    obs_dist_by_site: Mapping[str, Mapping[str, Any]],
    b0_by_site: Mapping[str, Mapping[str, Any]],
    cp117_t1_e0: Mapping[str, Mapping[str, Any]],
    cp117_t1_p4a1: Mapping[str, Mapping[str, Any]],
    cp117_t2_e0_site: Mapping[str, Mapping[str, Any]],
    cp117_t2_p4a1_site: Mapping[str, Mapping[str, Any]],
    cp117_t2_p4a1_seed: Mapping[tuple[str, str], Mapping[str, Any]],
    cp117_t2_slopes_by_site: Mapping[str, Sequence[np.ndarray]],
    cp118b_t2_by_id: Mapping[str, Mapping[str, Any]],
    t1_rows_by_site: Mapping[str, Mapping[str, Any]],
    t1_etas_by_site: Mapping[str, np.ndarray | None],
    t1_agg: Mapping[str, Any],
    t1_mece: Mapping[str, Any],
    t1_paired_vs_cp117_p4a1: Mapping[str, Any],
    t2_cohorts_by_site: Mapping[str, Mapping[str, Any]],
    t2_s1_eta_by_site: Mapping[str, np.ndarray | None],
    t2_s1_sub1_mask_by_site: Mapping[str, np.ndarray | None],
    t2_seed_slopes_by_site: Mapping[str, Sequence[np.ndarray]],
    t2_agg: Mapping[str, Any],
    t2_mece: Mapping[str, Any],
    s4_rows_by_id: Mapping[str, Mapping[str, Any]],
    s4_etas_by_id: Mapping[str, np.ndarray | None],
    s4_slopes_by_id: Mapping[str, np.ndarray],
    s4_eval: Mapping[str, Any],
    solver_sha12: str = "0d27d92cb0e7",
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """Render all 24 mandatory CP118-C PNGs (11 Track 1 + 11 Track 2 9-site + 2 separated S4 pivot)."""
    mdir = Path(out_media_dir)
    mdir.mkdir(parents=True, exist_ok=True)
    enforce_uniform_9site_scoreboard(list(t2_cohorts_by_site.values()), context="render_all_cp118c_media")
    for aid in S4_PIVOT_ARM_IDS:
        if aid in s4_rows_by_id:
            enforce_s4_pivot_only(str(s4_rows_by_id[aid].get("site_id", "")), f"render_all_cp118c_media:{aid}")

    t1_media: dict[str, Any] = {}
    t2_media: dict[str, Any] = {}
    s4_media: dict[str, Any] = {}

    with matplotlib_media_batch():
        # Part 1 — Track 1 9-Site (11 PNGs)
        t1_media["bench9_cp118c_t1_3x3_PERM_4A1_T1_ULOW.png"] = render_track1_9site_3x3(
            mdir / "bench9_cp118c_t1_3x3_PERM_4A1_T1_ULOW.png",
            site_dems, t1_etas_by_site, t1_rows_by_site, t1_agg, t1_mece, rel_base=rel_base,
        )
        for sid in ALL_9_SITES:
            key = f"track1_ulow_sites/bench9_cp118c_t1_site_{sid}_T1_ULOW.png"
            t1_media[key] = render_track1_site_3panel(
                mdir / key, site_dems[sid], t1_etas_by_site.get(sid),
                t1_rows_by_site[sid], cp117_t1_p4a1[sid], cp117_t1_e0[sid],
                solver_sha12=solver_sha12, rel_base=rel_base,
            )
        t1_media["cp118c_track1_9site_progression_trend.png"] = render_track1_9site_progression_trend(
            mdir / "cp118c_track1_9site_progression_trend.png",
            b0_by_site, cp117_t1_e0, cp117_t1_p4a1, t1_rows_by_site,
            t1_mece, t1_paired_vs_cp117_p4a1, rel_base=rel_base,
        )

        # Part 2 — Track 2 9-Site Uniform-Rock (11 PNGs, strictly scale-free)
        t2_media["bench9_cp118c_t2_3x3_PERM_4A1_T2_KFV072.png"] = render_track2_9site_3x3(
            mdir / "bench9_cp118c_t2_3x3_PERM_4A1_T2_KFV072.png",
            site_dems, t2_s1_eta_by_site, t2_s1_sub1_mask_by_site,
            t2_cohorts_by_site, t2_agg, t2_mece, rel_base=rel_base,
        )
        for sid in ALL_9_SITES:
            key = f"track2_kfv072_sites/bench9_cp118c_t2_site_{sid}_T2_KFV072.png"
            t2_media[key] = render_track2_site_3panel(
                mdir / key, site_dems[sid], t2_s1_eta_by_site.get(sid),
                t2_s1_sub1_mask_by_site.get(sid), obs_dist_by_site[sid]["sub_slope"],
                t2_seed_slopes_by_site[sid], cp117_t2_slopes_by_site[sid],
                t2_cohorts_by_site[sid], cp117_t2_p4a1_site[sid], cp117_t2_e0_site[sid],
                solver_sha12=solver_sha12, rel_base=rel_base,
            )
        t2_media["cp118c_track2_9site_progression_trend.png"] = render_track2_9site_progression_trend(
            mdir / "cp118c_track2_9site_progression_trend.png",
            cp117_t2_e0_site, cp117_t2_p4a1_site, t2_cohorts_by_site, t2_mece, rel_base=rel_base,
        )

        # Part 3 — Strictly Separated DEV-3 S4 Mild-Stratigraphy Pivot (2 PNGs, S4 ONLY)
        s4_media["cp118c_t2_s4_mild_strat_pivot_2x2.png"] = render_s4_mild_strat_pivot_2x2(
            mdir / "cp118c_t2_s4_mild_strat_pivot_2x2.png",
            site_dems["S4"], obs_dist_by_site["S4"]["sub_slope"], cp117_t2_slopes_by_site["S4"],
            s4_rows_by_id, s4_etas_by_id, s4_slopes_by_id, s4_eval, rel_base=rel_base,
        )
        s4_media["cp118c_t2_s4_strat_progression_trend.png"] = render_s4_strat_progression_trend(
            mdir / "cp118c_t2_s4_strat_progression_trend.png",
            site_dems["S4"], cp117_t2_p4a1_seed[("S4", "s_1")], cp118b_t2_by_id,
            s4_rows_by_id, s4_eval, rel_base=rel_base,
        )

    assert_track2_firewall(t2_media, context="render_all_cp118c_media.track2_9site")
    assert_track2_firewall(s4_media, context="render_all_cp118c_media.s4_pivot")
    return {
        "track1": t1_media,
        "track2_9site": t2_media,
        "s4_pivot": s4_media,
        "n_track1_pngs": len(t1_media),
        "n_track2_9site_pngs": len(t2_media),
        "n_s4_pivot_pngs": len(s4_media),
        "n_total_pngs": len(t1_media) + len(t2_media) + len(s4_media),
    }
