#!/usr/bin/env python3
"""
CP118-A/B R2 (`DEV3-DIAGNOSTICS-V1-R2`) — Mandatory Phone-Legible Diagnostic Visual QA
& Reporting Engine (Strictly DEV-3 Only: S1, S4, S8).

Closures Incorporated in R2 (over CP118-A R1 Review & CP117-C R2 Audit Notes):
  - HB-1 Closure: Failure/Abort Visual Resilience across ALL trend plots, 3-panel plates,
                  contact sheets, and best-arm selectors. Aborted/GUARD_FAIL arms with
                  missing .npz or None metrics NEVER raise TypeError; they render clean
                  crimson ABORT / GUARD_FAIL markers on both error trend plots and crisp
                  diagnostic abort placeholder panels on paired plates & contact sheets.
  - NB-2 Closure: Atomic PNG writes in _save_png_within_cap() via temp file + os.replace()
                  (zero partial PNGs on interruption; clean atomic overwrite).
  - NB-4 Closure: Track 2 12-plate showcase prepends all 3 per-site winning arms alongside
                  the 5 S4 stratigraphy/control arms so winning REGIME-D arms always receive
                  a dedicated 3-panel plate.
  - NB-5 Closure: Track 2 Panel 2 observed M_SUB_MATCH slope_IQR reference lines are read
                  dynamically from t2_rows_ordered (zero hardcoded observed values).
  - H-1 Closure:  Every saved PNG receipt stores strictly repo-relative POSIX paths via
                  to_repo_rel_path() (ZERO absolute host/user paths in JSON).
  - V-1 Closure:  Trend plots use a shared figure-level horizontal legend strip above
                  subplots so legends NEVER collide with data peaks or annotations.
  - V-2 Closure:  Track 2 Panel 3 slope CDF adaptively evaluates curve occupancy across
                  candidate layouts and selects the zero-collision callout & legend layout.
  - Zero Track 2 White-Washout Clipping: vmax_shared = max(R_basin_obs, R_sim, 50.0)
                  guarantees 0.0% clipped pixels in M_BASIN and M_SUB_MATCH.
  - Strict Track 2 Metric Firewall: ZERO georegistered keys or labels in any Track 2
                  renderer or receipt.
"""

from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import tempfile
from typing import Any, Iterator, Mapping, Sequence

import numpy as np

from cp118_config_and_runner import (
    CONTACT_SHEET_PNG_CAP_BYTES,
    DX_M,
    FROZEN_DEV3_SITES,
    REPO_ROOT,
    SITE_PLATE_PNG_CAP_BYTES,
    SITE_SHORT_LABELS,
    TREND_PNG_CAP_BYTES,
    GuardError,
    assert_track2_firewall,
    d8_topology,
    enforce_dev3_only,
    finite_or_none,
    sha256_file,
    to_repo_rel_path,
)

CONTACT_SHEET_INITIAL_DPI = 120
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
    with tempfile.TemporaryDirectory(prefix="cp118_mpl_") as td:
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
    arm_id: str,
    abort_error: Any = None,
    *,
    title_fontsize: float = 9.2,
    body_fontsize: float = 7.8,
) -> None:
    """HB-1 closure: crisp diagnostic placeholder panel when a solver run aborted or lacked output."""
    ax.set_facecolor("#FFF5F5")
    for sp in ax.spines.values():
        sp.set_edgecolor("#C62828")
        sp.set_linewidth(1.4)
    err_txt = str(abort_error or "solver failed / missing output")
    if len(err_txt) > 84:
        err_txt = err_txt[:81] + "..."
    ax.text(
        0.5, 0.5,
        f"SOLVER ABORT / GUARD_FAIL\n{arm_id}\n{err_txt}",
        ha="center", va="center", transform=ax.transAxes,
        fontsize=body_fontsize, fontweight="bold", color="#B71C1C",
        bbox=dict(boxstyle="round,pad=0.32", facecolor="#FFEBEE", edgecolor="#C62828", lw=0.9),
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


# ---------------------------------------------------------------------------
# 1. Track 1 DEV-3 Trial Error Trend PNG (All 28 Arms + CP117 Baselines, HB-1 + V-1)
# ---------------------------------------------------------------------------
def render_track1_dev3_error_trend(
    out_path: Path,
    cp117_t1_base: Mapping[str, Mapping[str, Any]],
    t1_rows_ordered: Sequence[Mapping[str, Any]],
    *,
    verdict_str: str,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """4-panel Track 1 trend across CP117 DEV-3 baselines + all 28 diagnostic arms (HB-1 + V-1)."""
    entries: list[dict[str, Any]] = []
    for sid in FROZEN_DEV3_SITES:
        b = cp117_t1_base[sid]
        entries.append({
            "label": f"CP117 {sid}",
            "site_id": sid,
            "role": "baseline",
            "block": "BASE",
            "Delta_RMSE_vs_B0_m": finite_or_none(b.get("Delta_RMSE_vs_B0_m")),
            "F1_50m": finite_or_none(b.get("F1_50m")),
            "Dd_ratio": finite_or_none(b.get("Dd_ratio")),
            "E_grid_iso_basin": finite_or_none(b.get("E_grid_iso_basin")),
            "status_badge": str(b.get("status_badge", "FAIL")),
            "hard_guard_pass": bool(b.get("hard_guard_pass", True)),
            "abort_error": None,
        })
    for r in t1_rows_ordered:
        sid = enforce_dev3_only(str(r["site_id"]), "render_track1_dev3_error_trend")
        short = str(r["arm_id"]).replace("T1_", "").replace("_", "-")
        entries.append({
            "label": short,
            "site_id": sid,
            "role": str(r.get("role", "primary")),
            "block": str(r.get("block", "")),
            "Delta_RMSE_vs_B0_m": finite_or_none(r.get("Delta_RMSE_vs_B0_m")),
            "F1_50m": finite_or_none(r.get("F1_50m")),
            "Dd_ratio": finite_or_none(r.get("Dd_ratio")),
            "E_grid_iso_basin": finite_or_none(r.get("E_grid_iso_basin")),
            "status_badge": str(r.get("status_badge", "FAIL")),
            "hard_guard_pass": bool(r.get("hard_guard_pass", False)),
            "abort_error": r.get("abort_error"),
        })

    n_guard_fail = sum(1 for e in entries if e["role"] != "baseline" and not e["hard_guard_pass"])
    site_colors = {"S1": "#1F77B4", "S4": "#D95F02", "S8": "#2CA02C"}
    role_markers = {"baseline": "D", "primary": "o", "stratigraphy": "s", "negative_control": "v", "dt_convergence": "^"}
    block_shades = {"BASE": "#F1F5F9", "T1-A": "#FFFFFF", "T1-B": "#F8FAFC", "T1-C": "#FFF8E7", "T1-D": "#FDF2F2"}

    with _matplotlib_agg() as (plt, _, _):
        from matplotlib.lines import Line2D

        fig, axes = plt.subplots(2, 2, figsize=(18.5, 10.6), facecolor="white", sharex=True)
        fig.subplots_adjust(left=0.055, right=0.985, top=0.815, bottom=0.205, wspace=0.14, hspace=0.18)
        xs = np.arange(len(entries), dtype=np.float64)
        labels = [e["label"] for e in entries]

        spans: list[tuple[int, int, str]] = []
        if entries:
            cur_b, start_i = entries[0]["block"], 0
            for idx, e in enumerate(entries):
                if e["block"] != cur_b:
                    spans.append((start_i, idx - 1, cur_b))
                    cur_b, start_i = e["block"], idx
            spans.append((start_i, len(entries) - 1, cur_b))

        panels = [
            (axes[0, 0], "Delta_RMSE_vs_B0_m", "Delta RMSE vs B0 (m; < 0 beats B0)", 0.0, None),
            (axes[0, 1], "F1_50m", "Channel F1_50m (A >= 0.10 km^2)", None, None),
            (axes[1, 0], "Dd_ratio", "Drainage Density Ratio (Dd_sim / Dd_obs)", 1.0, (0.85, 1.25)),
            (axes[1, 1], "E_grid_iso_basin", "Basin Grid Isotropy E_grid_iso (<= 1.25)", 1.25, None),
        ]

        for ax, mk, ylabel, ref_line, band in panels:
            for s0, s1, blk in spans:
                ax.axvspan(s0 - 0.5, s1 + 0.5, color=block_shades.get(blk, "#FFFFFF"), alpha=0.85, zorder=0)
                if s0 > 0:
                    ax.axvline(s0 - 0.5, color="#CBD5E1", lw=0.8, ls="-", zorder=1)
            if band is not None:
                ax.axhspan(band[0], band[1], color="#DCFCE7", alpha=0.55, zorder=1)
            if ref_line is not None:
                ax.axhline(ref_line, color="#15803D", ls="--", lw=1.3, zorder=2)

            vals: list[float] = []
            if ref_line is not None:
                vals.append(ref_line)
            aborted_xs: list[float] = []
            for xi, e in zip(xs, entries):
                v = e.get(mk)
                if v is None:
                    if e["role"] != "baseline":
                        aborted_xs.append(float(xi))
                    continue
                vals.append(float(v))
                is_fail = (e["status_badge"] in ("FAIL", "GUARD_FAIL")) and e["role"] not in ("negative_control", "baseline")
                col = site_colors[e["site_id"]]
                mk_shape = role_markers.get(e["role"], "o")
                ax.scatter(
                    [xi], [v], s=62 if e["role"] != "baseline" else 72,
                    color=col, marker=mk_shape,
                    edgecolors="#C62828" if is_fail else "#111111",
                    linewidths=1.8 if is_fail else 0.7,
                    zorder=4,
                )
                if not e["hard_guard_pass"]:
                    ax.axvspan(xi - 0.36, xi + 0.36, color="#FEE2E2", alpha=0.55, zorder=1)
                    ax.scatter([xi], [v], s=120, color="#C62828", marker="X", edgecolors="#7F1D1D", linewidths=0.8, zorder=6)
                    ax.annotate("GF", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=6.4, fontweight="bold", color="#991B1B", zorder=6)
                elif is_fail:
                    ax.annotate(
                        "F", (xi, v), textcoords="offset points", xytext=(0, 6),
                        ha="center", fontsize=6.5, fontweight="bold", color="#C62828", zorder=5,
                    )

            if vals:
                ylo, yhi = min(vals), max(vals)
                span_y = max(yhi - ylo, 0.12 * max(abs(yhi), 1.0))
                y_bot, y_top = ylo - 0.16 * span_y, yhi + 0.22 * span_y
            else:
                y_bot, y_top = 0.0, 1.0
            ax.set_ylim(y_bot, y_top)

            # HB-1: explicitly highlight aborted/missing-output arms with crimson band + X + ABORT tag
            y_abort = y_bot + 0.09 * (y_top - y_bot)
            for xi_ab in aborted_xs:
                ax.axvspan(xi_ab - 0.36, xi_ab + 0.36, color="#FEE2E2", alpha=0.78, zorder=1)
                ax.scatter([xi_ab], [y_abort], s=115, color="#C62828", marker="X", edgecolors="#7F1D1D", linewidths=0.8, zorder=6)
                ax.annotate(
                    "ABORT", (xi_ab, y_abort), textcoords="offset points", xytext=(0, 7),
                    ha="center", fontsize=6.0, fontweight="bold", color="#991B1B", zorder=6,
                )

            ax.set_ylabel(ylabel, fontsize=9.0, fontweight="bold")
            ax.grid(True, axis="y", alpha=0.28, zorder=1)
            ax.set_xlim(-0.7, len(entries) - 0.3)

        for ax in (axes[0, 0], axes[0, 1]):
            for s0, s1, blk in spans:
                xm = 0.5 * (s0 + s1)
                ax.text(
                    xm, 1.02, blk, transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#334155",
                )

        for ax in (axes[1, 0], axes[1, 1]):
            ax.set_xticks(xs)
            ax.set_xticklabels(labels, rotation=58, ha="right", fontsize=7.2)

        legend_handles = [
            Line2D([0], [0], marker="o", color="w", markerfacecolor=site_colors["S1"], markeredgecolor="#111", ms=7, label="S1 Elder Cr."),
            Line2D([0], [0], marker="o", color="w", markerfacecolor=site_colors["S4"], markeredgecolor="#111", ms=7, label="S4 Upper Twin Cr."),
            Line2D([0], [0], marker="o", color="w", markerfacecolor=site_colors["S8"], markeredgecolor="#111", ms=7, label="S8 Arroyo Seco"),
            Line2D([0], [0], marker="D", color="w", markerfacecolor="#64748B", markeredgecolor="#111", ms=7, label="CP117 Baseline"),
            Line2D([0], [0], marker="o", color="w", markerfacecolor="#64748B", markeredgecolor="#111", ms=7, label="Primary (T1-A/B)"),
            Line2D([0], [0], marker="s", color="w", markerfacecolor="#64748B", markeredgecolor="#111", ms=7, label="S4 Stratigraphy (T1-C)"),
            Line2D([0], [0], marker="v", color="w", markerfacecolor="#64748B", markeredgecolor="#111", ms=7, label="Negative Control"),
            Line2D([0], [0], marker="^", color="w", markerfacecolor="#64748B", markeredgecolor="#111", ms=7, label="dt/2 Check"),
            Line2D([0], [0], marker="o", color="w", markerfacecolor="#FFFFFF", markeredgecolor="#C62828", markeredgewidth=1.8, ms=7, label="F = Failed Primary/Strat"),
            Line2D([0], [0], marker="X", color="w", markerfacecolor="#C62828", markeredgecolor="#7F1D1D", ms=7.5, label="X = GUARD_FAIL / ABORT"),
        ]
        fig.legend(
            handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, 0.915),
            ncol=5, fontsize=7.9, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1",
        )
        fig.suptitle(
            f"CP118-R2 DEV-3 Track 1 (B9-DEM-RECON) — All 28 Diagnostic Trials + CP117 REGIME-P Baselines | Verdict: {verdict_str}",
            fontsize=11.4, fontweight="bold", y=0.972,
        )
        res = _save_png_within_cap(fig, out_path, TREND_PNG_CAP_BYTES, TREND_INITIAL_DPI, rel_base=rel_base)
        res["n_guard_fail_plotted"] = int(n_guard_fail)
        return res


# ---------------------------------------------------------------------------
# 2. Track 2 DEV-3 Trial Error Trend PNG (All 18 Arms + CP117 Baselines, Scale-Free)
# ---------------------------------------------------------------------------
def render_track2_dev3_error_trend(
    out_path: Path,
    cp117_t2_s1_base: Mapping[str, Mapping[str, Any]],
    t2_rows_ordered: Sequence[Mapping[str, Any]],
    *,
    verdict_s4: str,
    verdict_regd: str,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """4-panel strictly scale-free Track 2 trend across CP117 s_1 baselines + all 18 arms (HB-1 + NB-5 + V-1)."""
    entries: list[dict[str, Any]] = []
    for sid in FROZEN_DEV3_SITES:
        b = cp117_t2_s1_base[sid]
        e_full = finite_or_none(b.get("E_grid_iso_full"))
        e_crop = finite_or_none(b.get("E_grid_iso_crop160"))
        w1s = finite_or_none(b.get("W1_slope_sub"))
        w1z = finite_or_none(b.get("W1_z_norm_sub"))
        iso_ok = bool(e_full is not None and e_full <= 1.25 and e_crop is not None and e_crop <= 1.25)
        morph_ok = bool(w1s is not None and w1s <= 0.10 and w1z is not None and w1z <= 0.10)
        entries.append({
            "label": f"CP117 {sid}",
            "site_id": sid,
            "role": "baseline",
            "block": "BASE",
            "W1_slope_sub": w1s,
            "slope_IQR": finite_or_none(b.get("slope_IQR")),
            "R_sub1_m": finite_or_none(b.get("R_sub1_m")),
            "Dd_km_per_km2": finite_or_none(b.get("Dd_km_per_km2")),
            "E_grid_iso_full": e_full,
            "E_grid_iso_crop160": e_crop,
            "status_badge": "PASS" if (iso_ok and morph_ok) else ("ISO_PASS_MORPH_GAP" if iso_ok else "FAIL"),
            "hard_guard_pass": bool(b.get("hard_guard_pass", True)),
            "abort_error": None,
        })

    # NB-5 closure: read observed M_SUB_MATCH slope_IQR dynamically from rows (no hardcoded literals)
    obs_iqr_by_site: dict[str, float] = {}
    for r in t2_rows_ordered:
        sid = enforce_dev3_only(str(r["site_id"]), "render_track2_dev3_error_trend")
        v_obs_iqr = finite_or_none(r.get("slope_IQR_obs_sub"))
        if v_obs_iqr is not None and sid not in obs_iqr_by_site:
            obs_iqr_by_site[sid] = float(v_obs_iqr)
        short = str(r["arm_id"]).replace("T2_", "").replace("_", "-")
        entries.append({
            "label": short,
            "site_id": sid,
            "role": str(r.get("role", "primary")),
            "block": str(r.get("block", "")),
            "W1_slope_sub": finite_or_none(r.get("W1_slope_sub")),
            "slope_IQR": finite_or_none(r.get("slope_IQR")),
            "R_sub1_m": finite_or_none(r.get("R_sub1_m")),
            "Dd_km_per_km2": finite_or_none(r.get("Dd_km_per_km2")),
            "E_grid_iso_full": finite_or_none(r.get("E_grid_iso_full")),
            "E_grid_iso_crop160": finite_or_none(r.get("E_grid_iso_crop160")),
            "status_badge": str(r.get("status_badge", "FAIL")),
            "hard_guard_pass": bool(r.get("hard_guard_pass", False)),
            "abort_error": r.get("abort_error"),
        })
    for sid in FROZEN_DEV3_SITES:
        if sid not in obs_iqr_by_site and sid in cp117_t2_s1_base:
            v_obs_iqr = finite_or_none(cp117_t2_s1_base[sid].get("slope_IQR_obs_sub"))
            if v_obs_iqr is not None:
                obs_iqr_by_site[sid] = float(v_obs_iqr)

    n_guard_fail = sum(1 for e in entries if e["role"] != "baseline" and not e["hard_guard_pass"])
    site_colors = {"S1": "#1F77B4", "S4": "#D95F02", "S8": "#2CA02C"}
    role_markers = {"baseline": "D", "primary": "o", "stratigraphy": "s", "negative_control": "v", "dt_convergence": "^"}
    block_shades = {"BASE": "#F1F5F9", "T2-A": "#FFF8E7", "T2-B": "#FFFFFF", "T2-C": "#FDF2F2"}

    with _matplotlib_agg() as (plt, _, _):
        from matplotlib.lines import Line2D

        fig, axes = plt.subplots(2, 2, figsize=(18.5, 10.6), facecolor="white", sharex=True)
        fig.subplots_adjust(left=0.055, right=0.945, top=0.810, bottom=0.205, wspace=0.19, hspace=0.18)
        xs = np.arange(len(entries), dtype=np.float64)
        labels = [e["label"] for e in entries]

        spans: list[tuple[int, int, str]] = []
        if entries:
            cur_b, start_i = entries[0]["block"], 0
            for idx, e in enumerate(entries):
                if e["block"] != cur_b:
                    spans.append((start_i, idx - 1, cur_b))
                    cur_b, start_i = e["block"], idx
            spans.append((start_i, len(entries) - 1, cur_b))

        def _decorate_blocks(ax: Any) -> None:
            for s0, s1, blk in spans:
                ax.axvspan(s0 - 0.5, s1 + 0.5, color=block_shades.get(blk, "#FFFFFF"), alpha=0.85, zorder=0)
                if s0 > 0:
                    ax.axvline(s0 - 0.5, color="#CBD5E1", lw=0.8, zorder=1)
            ax.grid(True, axis="y", alpha=0.28, zorder=1)
            ax.set_xlim(-0.7, len(entries) - 0.3)

        def _mark_aborts(ax: Any, abort_xs: Sequence[float], y_bot: float, y_top: float) -> None:
            y_mark = y_bot + 0.09 * (y_top - y_bot)
            for xi_ab in abort_xs:
                ax.axvspan(xi_ab - 0.36, xi_ab + 0.36, color="#FEE2E2", alpha=0.78, zorder=1)
                ax.scatter([xi_ab], [y_mark], s=115, color="#C62828", marker="X", edgecolors="#7F1D1D", linewidths=0.8, zorder=6)
                ax.annotate(
                    "ABORT", (xi_ab, y_mark), textcoords="offset points", xytext=(0, 7),
                    ha="center", fontsize=6.0, fontweight="bold", color="#991B1B", zorder=6,
                )

        # Panel 1: W1_slope_sub
        ax1 = axes[0, 0]
        _decorate_blocks(ax1)
        ax1.axhline(0.10, color="#15803D", ls="--", lw=1.3, zorder=2)
        vals1 = [0.10]
        ab1: list[float] = []
        for xi, e in zip(xs, entries):
            v = e["W1_slope_sub"]
            if v is None:
                if e["role"] != "baseline":
                    ab1.append(float(xi))
                continue
            vals1.append(float(v))
            is_fail = (e["status_badge"] != "PASS") and e["role"] not in ("negative_control", "baseline")
            ax1.scatter(
                [xi], [v], s=64, color=site_colors[e["site_id"]], marker=role_markers.get(e["role"], "o"),
                edgecolors="#C62828" if is_fail else "#111111", linewidths=1.7 if is_fail else 0.7, zorder=4,
            )
            if not e["hard_guard_pass"]:
                ax1.axvspan(xi - 0.36, xi + 0.36, color="#FEE2E2", alpha=0.55, zorder=1)
                ax1.scatter([xi], [v], s=118, color="#C62828", marker="X", edgecolors="#7F1D1D", linewidths=0.8, zorder=6)
                ax1.annotate("GF", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=6.3, fontweight="bold", color="#991B1B")
            elif is_fail:
                ax1.annotate("F", (xi, v), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=6.5, fontweight="bold", color="#C62828")
        y1_top = max(vals1) * 1.24 + 0.02
        ax1.set_ylim(0.0, y1_top)
        _mark_aborts(ax1, ab1, 0.0, y1_top)
        ax1.set_ylabel("Scale-Matched W1(slope) vs M_SUB_MATCH", fontsize=9.0, fontweight="bold")

        # Panel 2: slope_IQR (NB-5 dynamic observed M_SUB_MATCH lines)
        ax2 = axes[0, 1]
        _decorate_blocks(ax2)
        vals2: list[float] = []
        ab2: list[float] = []
        for xi, e in zip(xs, entries):
            v = e["slope_IQR"]
            if v is None:
                if e["role"] != "baseline":
                    ab2.append(float(xi))
                continue
            vals2.append(float(v))
            ax2.scatter(
                [xi], [v], s=64, color=site_colors[e["site_id"]], marker=role_markers.get(e["role"], "o"),
                edgecolors="#C62828" if not e["hard_guard_pass"] else "#111111",
                linewidths=1.6 if not e["hard_guard_pass"] else 0.7, zorder=4,
            )
            if not e["hard_guard_pass"]:
                ax2.axvspan(xi - 0.36, xi + 0.36, color="#FEE2E2", alpha=0.55, zorder=1)
                ax2.scatter([xi], [v], s=118, color="#C62828", marker="X", edgecolors="#7F1D1D", linewidths=0.8, zorder=6)
                ax2.annotate("GF", (xi, v), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=6.3, fontweight="bold", color="#991B1B")
        for sid_r in FROZEN_DEV3_SITES:
            if sid_r in obs_iqr_by_site:
                iqr_obs = obs_iqr_by_site[sid_r]
                ax2.axhline(iqr_obs, color=site_colors[sid_r], ls=":", lw=1.1, alpha=0.75, zorder=2)
                vals2.append(iqr_obs)
        y2_top = max(vals2 + [0.10]) * 1.20 + 0.02
        ax2.set_ylim(0.0, y2_top)
        _mark_aborts(ax2, ab2, 0.0, y2_top)
        ax2.set_ylabel("Emergent slope_IQR (m/m; dotted = Obs)", fontsize=9.0, fontweight="bold")

        # Panel 3: R_sub1_m (left y) + Dd_km_per_km2 (right y)
        ax3 = axes[1, 0]
        _decorate_blocks(ax3)
        ax3_r = ax3.twinx()
        vals_r: list[float] = []
        vals_dd: list[float] = [1.5, 2.2]
        ab3: list[float] = []
        for xi, e in zip(xs, entries):
            vr = e["R_sub1_m"]
            vd = e["Dd_km_per_km2"]
            if vr is None and vd is None:
                if e["role"] != "baseline":
                    ab3.append(float(xi))
                continue
            if vr is not None:
                vals_r.append(float(vr))
                ax3.scatter(
                    [xi - 0.12], [vr], s=58, color=site_colors[e["site_id"]],
                    marker=role_markers.get(e["role"], "o"), edgecolors="#111111", linewidths=0.7, zorder=4,
                )
                if not e["hard_guard_pass"]:
                    ax3.axvspan(xi - 0.36, xi + 0.36, color="#FEE2E2", alpha=0.55, zorder=1)
                    ax3.scatter([xi - 0.12], [vr], s=110, color="#C62828", marker="X", edgecolors="#7F1D1D", linewidths=0.8, zorder=6)
            if vd is not None:
                vals_dd.append(float(vd))
                ax3_r.scatter(
                    [xi + 0.14], [vd], s=42, color="#6A1B9A", marker="+", linewidths=1.5, zorder=5,
                )
        y3_top = max(vals_r + [200.0]) * 1.18
        ax3.set_ylim(0.0, y3_top)
        ax3_r.set_ylim(0.0, max(vals_dd) * 1.25)
        _mark_aborts(ax3, ab3, 0.0, y3_top)
        ax3.set_ylabel("Emergent Relief R_sub1 (m, filled markers)", fontsize=8.8, fontweight="bold")
        ax3_r.set_ylabel("Drainage Density Dd (km/km^2, purple +)", fontsize=8.5, fontweight="bold", color="#6A1B9A")
        ax3_r.tick_params(axis="y", colors="#6A1B9A", labelsize=8.0)

        # Panel 4: E_grid_iso_full & E_grid_iso_crop160
        ax4 = axes[1, 1]
        _decorate_blocks(ax4)
        ax4.axhline(1.25, color="#15803D", ls="--", lw=1.3, zorder=2)
        vals4 = [1.25]
        ab4: list[float] = []
        for xi, e in zip(xs, entries):
            ef = e["E_grid_iso_full"]
            ec = e["E_grid_iso_crop160"]
            if ef is None and ec is None:
                if e["role"] != "baseline":
                    ab4.append(float(xi))
                continue
            if ef is not None:
                vals4.append(float(ef))
                ax4.scatter([xi - 0.10], [ef], s=56, color=site_colors[e["site_id"]], marker=role_markers.get(e["role"], "o"), edgecolors="#111111", linewidths=0.7, zorder=4)
                if not e["hard_guard_pass"]:
                    ax4.axvspan(xi - 0.36, xi + 0.36, color="#FEE2E2", alpha=0.55, zorder=1)
                    ax4.scatter([xi - 0.10], [ef], s=110, color="#C62828", marker="X", edgecolors="#7F1D1D", linewidths=0.8, zorder=6)
            if ec is not None:
                vals4.append(float(ec))
                ax4.scatter([xi + 0.12], [ec], s=48, facecolors="none", edgecolors=site_colors[e["site_id"]], marker="o", linewidths=1.4, zorder=4)
        y4_bot = max(0.6, min(vals4) - 0.12)
        y4_top = max(vals4) + 0.18
        ax4.set_ylim(y4_bot, y4_top)
        _mark_aborts(ax4, ab4, y4_bot, y4_top)
        ax4.set_ylabel("Grid Isotropy E_grid_iso (filled=full, ring=c160)", fontsize=8.8, fontweight="bold")

        for ax in (axes[0, 0], axes[0, 1]):
            for s0, s1, blk in spans:
                ax.text(
                    0.5 * (s0 + s1), 1.02, blk, transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#334155",
                )
        for ax in (axes[1, 0], axes[1, 1]):
            ax.set_xticks(xs)
            ax.set_xticklabels(labels, rotation=52, ha="right", fontsize=7.6)

        legend_handles = [
            Line2D([0], [0], marker="o", color="w", markerfacecolor=site_colors["S1"], markeredgecolor="#111", ms=7, label="S1 Elder Cr."),
            Line2D([0], [0], marker="o", color="w", markerfacecolor=site_colors["S4"], markeredgecolor="#111", ms=7, label="S4 Upper Twin Cr."),
            Line2D([0], [0], marker="o", color="w", markerfacecolor=site_colors["S8"], markeredgecolor="#111", ms=7, label="S8 Arroyo Seco"),
            Line2D([0], [0], marker="D", color="w", markerfacecolor="#64748B", markeredgecolor="#111", ms=7, label="CP117 s_1 Baseline"),
            Line2D([0], [0], marker="s", color="w", markerfacecolor="#64748B", markeredgecolor="#111", ms=7, label="S4 Stratigraphy (T2-A)"),
            Line2D([0], [0], marker="o", color="w", markerfacecolor="#64748B", markeredgecolor="#111", ms=7, label="Uniform REGIME-D (T2-B)"),
            Line2D([0], [0], marker="v", color="w", markerfacecolor="#64748B", markeredgecolor="#111", ms=7, label="Negative Control"),
            Line2D([0], [0], marker="^", color="w", markerfacecolor="#64748B", markeredgecolor="#111", ms=7, label="dt/2 Check"),
            Line2D([0], [0], marker="+", color="#6A1B9A", lw=0, mew=1.6, ms=8, label="Dd (km/km^2, Panel 3)"),
            Line2D([0], [0], marker="o", color="w", markerfacecolor="#FFFFFF", markeredgecolor="#C62828", markeredgewidth=1.7, ms=7, label="F = Non-PASS Primary/Strat"),
            Line2D([0], [0], marker="X", color="w", markerfacecolor="#C62828", markeredgecolor="#7F1D1D", ms=7.5, label="X = GUARD_FAIL / ABORT"),
        ]
        fig.legend(
            handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, 0.915),
            ncol=6, fontsize=7.6, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1",
        )
        fig.suptitle(
            f"CP118-R2 DEV-3 Track 2 (B9-NEARFLAT, Scale-Free Only) — All 18 Diagnostic Trials + CP117 s_1 Baselines\n"
            f"S4 Stratigraphy Verdict: {verdict_s4}  |  Uniform-Rock REGIME-D Verdict: {verdict_regd}",
            fontsize=11.0, fontweight="bold", y=0.978,
        )
        res = _save_png_within_cap(fig, out_path, TREND_PNG_CAP_BYTES, TREND_INITIAL_DPI, rel_base=rel_base)
        res["n_guard_fail_plotted"] = int(n_guard_fail)
        res["obs_iqr_ref_sites"] = sorted(obs_iqr_by_site.keys())
        assert_track2_firewall(res, context="render_track2_dev3_error_trend")
        return res


# ---------------------------------------------------------------------------
# 3. Track 1 Paired 3-Panel Plate (GT | Simulation | Residual Centered 0.0 m)
# ---------------------------------------------------------------------------
def render_track1_arm_3panel(
    out_path: Path,
    site_dem: Mapping[str, Any],
    sim_eta: np.ndarray | None,
    arm_row: Mapping[str, Any],
    cp117_base_row: Mapping[str, Any],
    *,
    solver_sha12: str = "0d27d92cb0e7",
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """Paired 3-panel Track 1 plate with HB-1 abort-placeholder resilience."""
    sid = enforce_dev3_only(str(arm_row["site_id"]), f"render_track1_arm_3panel:{arm_row.get('arm_id')}")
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

        fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.8), facecolor="white")
        fig.subplots_adjust(left=0.045, right=0.96, top=0.815, bottom=0.245, wspace=0.22)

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
                axes[1], f"Simulation ({arm_row['arm_id']}) [ABORT]",
                str(arm_row["arm_id"]), arm_row.get("abort_error"),
            )
            _draw_abort_placeholder(
                axes[2], "Spatial Residual [UNAVAILABLE]",
                str(arm_row["arm_id"]), "No simulation output (GUARD_FAIL)",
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
            axes[1].set_title(f"Simulation ({arm_row['arm_id']})", fontsize=10.0, fontweight="bold")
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
            axes[2].set_title("Spatial Residual (Simulation - Ground Truth)", fontsize=10.2, fontweight="bold")
            axes[2].set_xlabel("Easting offset (km)", fontsize=8.4)
            cbar_r = fig.colorbar(im_r, ax=axes[2], fraction=0.046, pad=0.03, shrink=0.88)
            cbar_r.set_label("Residual (m; 0.0 m centered)", fontsize=8.3)

        badge = str(arm_row.get("status_badge", "FAIL"))
        fg_b, bg_b = _badge_color(badge)
        fig.suptitle(
            f"{sid} {SITE_SHORT_LABELS[sid]} [DEV-3] — Track 1 {arm_row['arm_id']} ({arm_row['block']}, {arm_row['role']}) | PERM_4A-1 sha={solver_sha12}",
            fontsize=10.8, fontweight="bold", y=0.955,
        )
        fig.text(
            0.96, 0.945, badge, fontsize=9.2, fontweight="bold", ha="right", color=fg_b,
            bbox=dict(boxstyle="round,pad=0.24", facecolor=bg_b, edgecolor=fg_b, lw=1.0),
        )

        arm_rmse = finite_or_none(arm_row.get("RMSE_m"))
        base_rmse = finite_or_none(cp117_base_row.get("RMSE_m"))
        d_vs_cp117 = (arm_rmse - base_rmse) if (arm_rmse is not None and base_rmse is not None) else None
        footer = [
            f"CP118 Arm: RMSE={_fmt(arm_row.get('RMSE_m'), '.2f')} m (dB0={_fmt(arm_row.get('Delta_RMSE_vs_B0_m'), '+.2f')} m, dCP117={_fmt(d_vs_cp117, '+.2f')} m), "
            f"bias={_fmt(arm_row.get('bias_m'), '+.1f')} m, F1={_fmt(arm_row.get('F1_50m'), '.3f')} (P={_fmt(arm_row.get('P50'), '.3f')}/R={_fmt(arm_row.get('R50'), '.3f')}), "
            f"Dd_rat={_fmt(arm_row.get('Dd_ratio'), '.2f')}, E_iso={_fmt(arm_row.get('E_grid_iso_basin'), '.2f')}",
            f"CP117 Base: RMSE={_fmt(cp117_base_row.get('RMSE_m'), '.2f')} m (dB0={_fmt(cp117_base_row.get('Delta_RMSE_vs_B0_m'), '+.2f')} m), "
            f"F1={_fmt(cp117_base_row.get('F1_50m'), '.3f')} (B0={_fmt(arm_row.get('F1_50m_B0'), '.3f')}), "
            f"Chamfer={_fmt(arm_row.get('Chamfer_m'), '.1f')} vs {_fmt(cp117_base_row.get('Chamfer_m'), '.1f')} m, "
            f"Dd_rat={_fmt(cp117_base_row.get('Dd_ratio'), '.2f')}",
        ]
        fig.text(0.5, 0.024, "\n".join(footer), ha="center", va="bottom", fontsize=7.9, family="monospace", color="#1A1A1A")
        res = _save_png_within_cap(fig, out_path, SITE_PLATE_PNG_CAP_BYTES, SITE_PLATE_INITIAL_DPI, rel_base=rel_base)
        res["is_abort_placeholder"] = bool(sim_eta is None)
        return res


# ---------------------------------------------------------------------------
# 4. Track 2 Paired 3-Panel Plate (Adaptive V-2 CDF Layout + HB-1 + 0.0% Clipping)
# ---------------------------------------------------------------------------
def _choose_nonoverlapping_cdf_layout(
    grid_x: np.ndarray,
    cdf_curves: Sequence[np.ndarray],
    x_max: float,
) -> dict[str, Any]:
    """V-2 closure: evaluate candidate callout & legend boxes against CDF curves for zero overlap."""
    xn = np.asarray(grid_x, dtype=np.float64) / max(float(x_max), 1e-9)
    candidates = (
        ("upper_left_callout", (0.02, 0.40, 0.54, 0.98), (0.03, 0.97), "left", "top", (0.56, 0.98, 0.02, 0.25), "lower right", None),
        ("lower_right_callout_ul_leg", (0.58, 0.98, 0.03, 0.48), (0.97, 0.04), "right", "bottom", (0.02, 0.42, 0.74, 0.98), "upper left", None),
        ("lower_right_callout_stack", (0.58, 0.98, 0.03, 0.48), (0.97, 0.04), "right", "bottom", (0.58, 0.98, 0.52, 0.74), "center right", (0.98, 0.64)),
        ("mid_right_callout_lr_leg", (0.58, 0.98, 0.30, 0.76), (0.97, 0.75), "right", "top", (0.58, 0.98, 0.02, 0.25), "lower right", None),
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
        tot = c_hits * 3 + l_hits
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


def render_track2_arm_3panel(
    out_path: Path,
    site_dem: Mapping[str, Any],
    sim_eta: np.ndarray | None,
    sub1_mask: np.ndarray | None,
    obs_slopes_sub: np.ndarray,
    arm_slopes_em: np.ndarray | None,
    cp117_slopes_em: np.ndarray,
    arm_row: Mapping[str, Any],
    cp117_base_row: Mapping[str, Any],
    *,
    solver_sha12: str = "0d27d92cb0e7",
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """Paired 3-panel Track 2 plate: Ground Truth | Emergent Simulation | Scale-Free Slope CDF (HB-1 + V-2 + 0% clip)."""
    sid = enforce_dev3_only(str(arm_row["site_id"]), f"render_track2_arm_3panel:{arm_row.get('arm_id')}")
    with _matplotlib_agg() as (plt, LightSource, _):
        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
        m_b = np.asarray(site_dem["M_BASIN"], dtype=bool)
        m_sub = np.asarray(site_dem["M_SUB_MATCH_UNION"], dtype=bool)
        obs_rel = np.maximum(0.0, obs - float(np.min(obs[m_b])))
        r_obs_sub = float(site_dem["site_entry"]["morphometry"]["M_SUB_MATCH_equal_weight_mean"]["R_basin_m"])

        sim = np.maximum(0.0, np.asarray(sim_eta, dtype=np.float64)) if sim_eta is not None else None
        sim_max = float(np.max(sim)) if sim is not None else 0.0
        vmax_shared = max(float(np.max(obs_rel[m_b])), sim_max, 50.0)
        clip_b = float(np.mean(obs_rel[m_b] > vmax_shared)) if np.any(m_b) else 0.0
        clip_s = float(np.mean(obs_rel[m_sub] > vmax_shared)) if np.any(m_sub) else 0.0

        fig, axes = plt.subplots(1, 3, figsize=(15.8, 5.7), facecolor="white")
        fig.subplots_adjust(left=0.042, right=0.980, top=0.81, bottom=0.195, wspace=0.34)

        ext_gt = _extent_km(obs.shape)
        axes[0].imshow(_shade_terrain(obs_rel, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_gt, aspect="equal")
        axes[0].contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[1.0], linestyles="--", origin="lower", extent=ext_gt)
        axes[0].contour(m_sub.astype(float), levels=[0.5], colors=["#00E5FF"], linewidths=[1.3], origin="lower", extent=ext_gt)
        axes[0].set_title("Ground Truth (Observed Basin & M_SUB_MATCH)", fontsize=9.6, fontweight="bold")
        axes[0].set_xlabel("Physical extent (km) — UNALIGNED TARGET", fontsize=8.2)
        axes[0].set_ylabel("Physical extent (km)", fontsize=8.2)

        sm_rel = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=0.0, vmax=vmax_shared))
        sm_rel.set_array([])

        if sim is None:
            _draw_abort_placeholder(
                axes[1], f"Emergent {arm_row['arm_id']} [ABORT]",
                str(arm_row["arm_id"]), arm_row.get("abort_error"),
            )
            cbar = fig.colorbar(sm_rel, ax=[axes[0]], fraction=0.046, pad=0.03, shrink=0.88)
            cbar.set_label("Relief above outlet (m)", fontsize=8.3)
        else:
            ext_sim = _extent_km(sim.shape)
            axes[1].imshow(_shade_terrain(sim, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_sim, aspect="equal")
            if sub1_mask is not None and np.any(sub1_mask):
                axes[1].contour(np.asarray(sub1_mask, dtype=float), levels=[0.5], colors=["#FFD600"], linewidths=[1.1], origin="lower", extent=ext_sim)
            axes[1].set_title(f"Emergent {arm_row['arm_id']} (0% B0)", fontsize=9.4, fontweight="bold")
            axes[1].set_xlabel("Physical extent (km, 6 x 6 km)", fontsize=8.2)
            cbar = fig.colorbar(sm_rel, ax=[axes[0], axes[1]], fraction=0.024, pad=0.02, shrink=0.88)
            cbar.set_label("Relief above outlet (m, shared scale)", fontsize=8.3)

        # Panel 3: Scale-Free Slope CDF & Relief Comparison (V-2 adaptive non-overlapping placement)
        ax3 = axes[2]
        p99_list = [
            float(np.percentile(a, 99.0))
            for a in (obs_slopes_sub, arm_slopes_em, cp117_slopes_em)
            if a is not None and a.size > 0
        ]
        s_max = max(0.75, 1.30 * max(p99_list, default=0.8))
        grid_x = np.linspace(0.0, s_max, 250)
        cdf_curves: list[np.ndarray] = []

        if obs_slopes_sub.size > 0:
            so = np.sort(obs_slopes_sub)
            cy_o = np.searchsorted(so, grid_x, side="right") / float(so.size)
            ax3.plot(grid_x, cy_o, color="#111111", lw=2.2, label="Observed M_SUB_MATCH")
            cdf_curves.append(cy_o)
        if arm_slopes_em is not None and arm_slopes_em.size > 0:
            sa = np.sort(arm_slopes_em)
            cy_a = np.searchsorted(sa, grid_x, side="right") / float(sa.size)
            ax3.plot(grid_x, cy_a, color="#1F77B4", lw=2.1, label="CP118 Arm (s_1)")
            cdf_curves.append(cy_a)
        if cp117_slopes_em is not None and cp117_slopes_em.size > 0:
            sb = np.sort(cp117_slopes_em)
            cy_b = np.searchsorted(sb, grid_x, side="right") / float(sb.size)
            ax3.plot(grid_x, cy_b, color="#FF7F0E", lw=1.6, ls="--", label="CP117 Base (s_1)")
            cdf_curves.append(cy_b)

        layout = _choose_nonoverlapping_cdf_layout(grid_x, cdf_curves, s_max)
        ax3.set_xlim(0.0, s_max)
        ax3.set_ylim(0.0, 1.02)
        ax3.set_xlabel("Local Slope Magnitude (m/m)", fontsize=8.5)
        ax3.set_ylabel("Empirical CDF", fontsize=8.5)
        ax3.set_title("Scale-Free Slope CDF & Relief Comparison", fontsize=9.6, fontweight="bold")
        ax3.grid(True, alpha=0.25)
        if layout["legend_anchor"] is not None:
            ax3.legend(
                loc=layout["legend_loc"], bbox_to_anchor=layout["legend_anchor"],
                fontsize=7.3, framealpha=0.92,
            )
        else:
            ax3.legend(loc=layout["legend_loc"], fontsize=7.3, framealpha=0.92)

        status_line = "STATUS: GUARD_FAIL / ABORT\n" if sim is None else ""
        callout = (
            f"{status_line}"
            f"R_sub1: {_fmt(arm_row.get('R_sub1_m'), '.0f')} / {r_obs_sub:.0f} m\n"
            f"W1(slp): {_fmt(arm_row.get('W1_slope_sub'), '.3f')} (base {_fmt(cp117_base_row.get('W1_slope_sub'), '.3f')})\n"
            f"W1(z):   {_fmt(arm_row.get('W1_z_norm_sub'), '.3f')}\n"
            f"IQR:     {_fmt(arm_row.get('slope_IQR'), '.3f')} (obs {_fmt(arm_row.get('slope_IQR_obs_sub'), '.3f')})\n"
            f"Dd:      {_fmt(arm_row.get('Dd_km_per_km2'), '.2f')} km/km^2\n"
            f"E_iso:   {_fmt(arm_row.get('E_grid_iso_full'), '.2f')} / {_fmt(arm_row.get('E_grid_iso_crop160'), '.2f')}\n"
            f"G5_sub:  {arm_row.get('G5_n_passed_of_13_sub')}/13"
        )
        ax3.text(
            layout["callout_xy"][0], layout["callout_xy"][1], callout,
            transform=ax3.transAxes, va=layout["callout_va"], ha=layout["callout_ha"],
            fontsize=7.0, family="monospace",
            bbox=dict(
                boxstyle="round,pad=0.26",
                facecolor="#FFEBEE" if sim is None else "#F8FAFC",
                edgecolor="#C62828" if sim is None else "#94A3B8",
                lw=0.8,
            ),
        )

        badge = str(arm_row.get("status_badge", "FAIL"))
        fg_b, bg_b = _badge_color(badge)
        fig.suptitle(
            f"{sid} {SITE_SHORT_LABELS[sid]} [DEV-3] — Track 2 {arm_row['arm_id']} ({arm_row['scoreboard_lane']}) | PERM_4A-1 sha={solver_sha12}",
            fontsize=10.6, fontweight="bold", y=0.955,
        )
        fig.text(
            0.975, 0.945, badge, fontsize=8.8, fontweight="bold", ha="right", color=fg_b,
            bbox=dict(boxstyle="round,pad=0.24", facecolor=bg_b, edgecolor=fg_b, lw=1.0),
        )

        footer = [
            f"CP118 Arm (s_1): W1_slp={_fmt(arm_row.get('W1_slope_sub'), '.3f')}, W1_z={_fmt(arm_row.get('W1_z_norm_sub'), '.3f')}, "
            f"s50={_fmt(arm_row.get('slope_q50'), '.3f')}, IQR={_fmt(arm_row.get('slope_IQR'), '.3f')}, "
            f"R={_fmt(arm_row.get('R_sub1_m'), '.0f')} m, E_iso={_fmt(arm_row.get('E_grid_iso_full'), '.2f')}/{_fmt(arm_row.get('E_grid_iso_crop160'), '.2f')}",
            f"CP117 Base (s_1): W1_slp={_fmt(cp117_base_row.get('W1_slope_sub'), '.3f')}, W1_z={_fmt(cp117_base_row.get('W1_z_norm_sub'), '.3f')}, "
            f"s50={_fmt(cp117_base_row.get('slope_q50'), '.3f')}, IQR={_fmt(cp117_base_row.get('slope_IQR'), '.3f')}, "
            f"R={_fmt(cp117_base_row.get('R_sub1_m'), '.0f')} m, G5={cp117_base_row.get('G5_n_passed_of_13_sub')}/13",
        ]
        fig.text(0.5, 0.024, "\n".join(footer), ha="center", va="bottom", fontsize=7.8, family="monospace", color="#1A1A1A")
        res = _save_png_within_cap(fig, out_path, SITE_PLATE_PNG_CAP_BYTES, SITE_PLATE_INITIAL_DPI, rel_base=rel_base)
        res["clipped_frac_M_BASIN"] = clip_b
        res["clipped_frac_M_SUB_MATCH"] = clip_s
        res["vmax_shared_m"] = vmax_shared
        res["callout_layout"] = layout["layout_name"]
        res["callout_overlap_points"] = int(layout["callout_overlap_points"])
        res["legend_overlap_points"] = int(layout["legend_overlap_points"])
        res["is_abort_placeholder"] = bool(sim is None)
        assert_track2_firewall(res, context=f"render_track2_arm_3panel:{arm_row['arm_id']}")
        return res


# ---------------------------------------------------------------------------
# 5. S4 Track 2 Stratigraphy 2x3 Side-by-Side Comparison Contact Sheet (HB-1 Safe)
# ---------------------------------------------------------------------------
def render_t2_s4_stratigraphy_2x3(
    out_path: Path,
    s4_dem: Mapping[str, Any],
    cp117_s4_eta: np.ndarray,
    cp117_s4_row: Mapping[str, Any],
    t2_etas_by_id: Mapping[str, np.ndarray | None],
    t2_rows_by_id: Mapping[str, Mapping[str, Any]],
    *,
    verdict_s4: str,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """2x3 side-by-side S4 stratigraphy contact sheet on shared non-clipping relief scale (HB-1 + scale-free)."""
    enforce_dev3_only(str(s4_dem["site_entry"]["site_id"]), "render_t2_s4_stratigraphy_2x3")
    arm_slots = (
        ("T2_S4_LITH1_BASE", "T2-S4-LITH1-BASE (cliff=0)"),
        ("T2_S4_LITH1_CLIFF", "T2-S4-LITH1-CLIFF (cliff=1)"),
        ("T2_S4_LITH2_CYCLIC", "T2-S4-LITH2-CYCLIC (2-bed)"),
        ("T2_S4_NC_ERODED", "T2-S4-NC-ERODED (Control)"),
    )
    obs = np.asarray(s4_dem["obsH_25m"], dtype=np.float64)
    m_b = np.asarray(s4_dem["M_BASIN"], dtype=bool)
    m_sub = np.asarray(s4_dem["M_SUB_MATCH_UNION"], dtype=bool)
    obs_rel = np.maximum(0.0, obs - float(np.min(obs[m_b])))
    obs_sub = s4_dem["site_entry"]["morphometry"]["M_SUB_MATCH_equal_weight_mean"]

    valid_maxes = [float(np.max(cp117_s4_eta))]
    for aid, _ in arm_slots:
        arr = t2_etas_by_id.get(aid)
        if arr is not None:
            valid_maxes.append(float(np.max(arr)))
    vmax_shared = max(float(np.max(obs_rel[m_b])), max(valid_maxes), 50.0)
    clip_b = float(np.mean(obs_rel[m_b] > vmax_shared))
    clip_s = float(np.mean(obs_rel[m_sub] > vmax_shared))

    with _matplotlib_agg() as (plt, LightSource, _):
        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        fig, axes = plt.subplots(2, 3, figsize=(16.5, 10.6), facecolor="white")
        fig.subplots_adjust(left=0.035, right=0.915, top=0.88, bottom=0.06, wspace=0.14, hspace=0.28)

        ax0 = axes[0, 0]
        ext_gt = _extent_km(obs.shape)
        ax0.imshow(_shade_terrain(obs_rel, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_gt, aspect="equal")
        ax0.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[1.0], linestyles="--", origin="lower", extent=ext_gt)
        ax0.contour(m_sub.astype(float), levels=[0.5], colors=["#00E5FF"], linewidths=[1.3], origin="lower", extent=ext_gt)
        ax0.set_title("Ground Truth: S4 Upper Twin Cr., OH", fontsize=9.8, fontweight="bold")
        ax0.set_xlabel(
            f"Obs M_SUB: R={obs_sub['R_basin_m']:.0f} m | s50={obs_sub['slope_q50']:.3f} | IQR={obs_sub['slope_IQR']:.3f}",
            fontsize=8.0,
        )

        ax1 = axes[0, 1]
        sim_b = np.maximum(0.0, np.asarray(cp117_s4_eta, dtype=np.float64))
        ext_sim = _extent_km(sim_b.shape)
        ax1.imshow(_shade_terrain(sim_b, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_sim, aspect="equal")
        ax1.set_title("CP117 REGIME-P Uniform-Rock Base (s_1)", fontsize=9.6, fontweight="bold")
        ax1.set_xlabel(
            f"W1s={_fmt(cp117_s4_row.get('W1_slope_sub'), '.3f')} | IQR={_fmt(cp117_s4_row.get('slope_IQR'), '.3f')} | "
            f"R={_fmt(cp117_s4_row.get('R_sub1_m'), '.0f')} m | G5={cp117_s4_row.get('G5_n_passed_of_13_sub')}/13",
            fontsize=7.8,
        )

        slot_axes = (axes[0, 2], axes[1, 0], axes[1, 1], axes[1, 2])
        for ax, (aid, title) in zip(slot_axes, arm_slots):
            arr = t2_etas_by_id.get(aid)
            r = t2_rows_by_id.get(aid)
            if arr is not None and r is not None:
                sim_a = np.maximum(0.0, np.asarray(arr, dtype=np.float64))
                ax.imshow(_shade_terrain(sim_a, ls, cmap, 0.0, vmax_shared), origin="lower", extent=_extent_km(sim_a.shape), aspect="equal")
                ax.set_title(f"{title} [{r.get('status_badge')}]", fontsize=9.3, fontweight="bold")
                ax.set_xlabel(
                    f"W1s={_fmt(r.get('W1_slope_sub'), '.3f')} | IQR={_fmt(r.get('slope_IQR'), '.3f')} | "
                    f"R={_fmt(r.get('R_sub1_m'), '.0f')} m | E={_fmt(r.get('E_grid_iso_full'), '.2f')} | G5={r.get('G5_n_passed_of_13_sub')}/13",
                    fontsize=7.6,
                )
            else:
                err_msg = r.get("abort_error") if r is not None else "missing arm output"
                _draw_abort_placeholder(ax, f"{title} [GUARD_FAIL]", aid, err_msg)

        sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=0.0, vmax=vmax_shared))
        sm.set_array([])
        cax = fig.add_axes([0.935, 0.12, 0.016, 0.72])
        cbar = fig.colorbar(sm, cax=cax)
        cbar.set_label(f"Relief above outlet (m; shared [0, {vmax_shared:.0f}] m, 0% clip)", fontsize=9.0)

        fig.suptitle(
            f"CP118-R2 DEV-3 Track 2 (B9-NEARFLAT, Scale-Free Only) — S4 Horizontal Stratigraphy 2x3 Comparison\n"
            f"S4 Stratigraphy Verdict: {verdict_s4} | Shared non-clipping relief scale [0, {vmax_shared:.0f}] m",
            fontsize=11.4, fontweight="bold", y=0.965,
        )
        res = _save_png_within_cap(fig, out_path, CONTACT_SHEET_PNG_CAP_BYTES, CONTACT_SHEET_INITIAL_DPI, rel_base=rel_base)
        res["clipped_frac_M_BASIN"] = clip_b
        res["clipped_frac_M_SUB_MATCH"] = clip_s
        res["vmax_shared_m"] = vmax_shared
        assert_track2_firewall(res, context="render_t2_s4_stratigraphy_2x3")
        return res


# ---------------------------------------------------------------------------
# 6. DEV-3 3x2 Paired Best-vs-Baseline Contact Sheets (Track 1 & Track 2, HB-1 Safe)
# ---------------------------------------------------------------------------
def render_t1_dev3_best_vs_baseline_3x2(
    out_path: Path,
    site_dems: Mapping[str, Mapping[str, Any]],
    cp117_t1_etas: Mapping[str, np.ndarray],
    cp117_t1_base: Mapping[str, Mapping[str, Any]],
    best_t1_by_site: Mapping[str, tuple[Mapping[str, Any], np.ndarray | None]],
    *,
    verdict_str: str,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """3x2 Track 1 paired contact sheet: S1/S4/S8 x (CP117 Baseline vs Best CP118 Arm), HB-1 safe."""
    with _matplotlib_agg() as (plt, LightSource, _):
        from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
        from matplotlib.patches import Rectangle

        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        fig = plt.figure(figsize=(16.5, 13.5), facecolor="white")
        outer = GridSpec(3, 2, figure=fig, left=0.03, right=0.98, top=0.895, bottom=0.055, wspace=0.10, hspace=0.30)

        for r_idx, sid in enumerate(FROZEN_DEV3_SITES):
            sdem = site_dems[sid]
            obs = np.asarray(sdem["obsH_25m"], dtype=np.float64)
            m_b = np.asarray(sdem["M_BASIN"], dtype=bool)
            ext = _extent_km(obs.shape)
            vmin = float(np.min(obs[m_b]))
            vmax = float(np.max(obs[m_b]))
            best_row, best_eta = best_t1_by_site[sid]
            cols_spec = (
                (0, "CP117 REGIME-P Baseline", cp117_t1_base[sid], cp117_t1_etas[sid]),
                (1, f"Best CP118: {best_row['arm_id']}", best_row, best_eta),
            )
            for c_idx, card_title, row, eta in cols_spec:
                cell = outer[r_idx, c_idx]
                bb = cell.get_position(fig)
                inner = GridSpecFromSubplotSpec(1, 2, subplot_spec=cell, wspace=0.06)
                ax_gt = fig.add_subplot(inner[0, 0])
                ax_sim = fig.add_subplot(inner[0, 1])

                ax_gt.imshow(_shade_terrain(obs, ls, cmap, vmin, vmax), origin="lower", extent=ext, aspect="equal")
                ax_gt.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.9], linestyles="--", origin="lower", extent=ext)
                ax_gt.set_title("Ground Truth (3DEP)", fontsize=8.0, pad=2)
                ax_gt.tick_params(labelsize=6.6, pad=1)

                if eta is None:
                    _draw_abort_placeholder(
                        ax_sim, "Simulation [ABORT]", str(row["arm_id"]), row.get("abort_error"),
                        title_fontsize=8.0, body_fontsize=6.8,
                    )
                else:
                    ax_sim.imshow(_shade_terrain(eta, ls, cmap, vmin, vmax), origin="lower", extent=ext, aspect="equal")
                    ax_sim.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.9], linestyles="--", origin="lower", extent=ext)
                    ax_sim.set_title("Simulation (PERM_4A-1)", fontsize=8.0, pad=2)
                    ax_sim.tick_params(labelsize=6.6, pad=1, labelleft=False)

                x0, y0 = bb.x0 - 0.012, bb.y0 - 0.026
                wb, hb = bb.width + 0.022, bb.height + 0.056
                fig.add_artist(Rectangle((x0, y0), wb, hb, fill=False, edgecolor="#CBD5E1", linewidth=1.0, transform=fig.transFigure))
                badge = str(row.get("status_badge", "FAIL"))
                fg_b, bg_b = _badge_color(badge)
                fig.text(x0 + 0.006, y0 + hb - 0.013, f"{sid} {SITE_SHORT_LABELS[sid]} | {card_title}", fontsize=8.4, fontweight="bold")
                fig.text(
                    x0 + wb - 0.006, y0 + hb - 0.013, badge, fontsize=7.6, fontweight="bold", ha="right",
                    color=fg_b, bbox=dict(boxstyle="round,pad=0.16", facecolor=bg_b, edgecolor=fg_b, lw=0.8),
                )
                mline = (
                    f"RMSE={_fmt(row.get('RMSE_m'), '.2f')} m (dB0={_fmt(row.get('Delta_RMSE_vs_B0_m'), '+.2f')} m) | "
                    f"F1={_fmt(row.get('F1_50m'), '.3f')} | Dd_rat={_fmt(row.get('Dd_ratio'), '.2f')} | E_iso={_fmt(row.get('E_grid_iso_basin'), '.2f')}"
                )
                fig.text(x0 + 0.006, y0 + 0.005, mline, fontsize=7.8, color="#1E293B")

        fig.suptitle(
            f"CP118-R2 DEV-3 Track 1 (B9-DEM-RECON) — 3x2 Paired Best-vs-Baseline Summary | Verdict: {verdict_str}",
            fontsize=11.8, fontweight="bold", y=0.968,
        )
        fig.text(
            0.5, 0.012,
            "Rows: S1, S4, S8 (DEV-3 only). Left: CP117 REGIME-P baseline. Right: Best CP118 diagnostic arm per site. Identical per-site elevation scale.",
            ha="center", fontsize=8.5, color="#475569",
        )
        return _save_png_within_cap(fig, out_path, CONTACT_SHEET_PNG_CAP_BYTES, CONTACT_SHEET_INITIAL_DPI, rel_base=rel_base)


def render_t2_dev3_best_vs_baseline_3x2(
    out_path: Path,
    site_dems: Mapping[str, Mapping[str, Any]],
    cp117_t2_etas: Mapping[str, np.ndarray],
    cp117_t2_s1_base: Mapping[str, Mapping[str, Any]],
    best_t2_by_site: Mapping[str, tuple[Mapping[str, Any], np.ndarray | None]],
    *,
    verdict_s4: str,
    verdict_regd: str,
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """3x2 Track 2 paired contact sheet: S1/S4/S8 x (CP117 s_1 Baseline vs Best CP118 Arm), HB-1 safe, 0% clipping."""
    max_clip_b = 0.0
    max_clip_s = 0.0
    with _matplotlib_agg() as (plt, LightSource, _):
        from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
        from matplotlib.patches import Rectangle

        ls = LightSource(azdeg=315, altdeg=45)
        cmap = plt.cm.terrain
        fig = plt.figure(figsize=(16.5, 13.5), facecolor="white")
        outer = GridSpec(3, 2, figure=fig, left=0.03, right=0.98, top=0.895, bottom=0.055, wspace=0.10, hspace=0.30)

        for r_idx, sid in enumerate(FROZEN_DEV3_SITES):
            sdem = site_dems[sid]
            obs = np.asarray(sdem["obsH_25m"], dtype=np.float64)
            m_b = np.asarray(sdem["M_BASIN"], dtype=bool)
            m_sub = np.asarray(sdem["M_SUB_MATCH_UNION"], dtype=bool)
            obs_rel = np.maximum(0.0, obs - float(np.min(obs[m_b])))
            r_obs_sub = float(sdem["site_entry"]["morphometry"]["M_SUB_MATCH_equal_weight_mean"]["R_basin_m"])
            ext_gt = _extent_km(obs.shape)

            best_row, best_eta = best_t2_by_site[sid]
            base_eta = np.maximum(0.0, np.asarray(cp117_t2_etas[sid], dtype=np.float64))
            best_eta_c = np.maximum(0.0, np.asarray(best_eta, dtype=np.float64)) if best_eta is not None else None
            best_max = float(np.max(best_eta_c)) if best_eta_c is not None else 0.0
            vmax_shared = max(float(np.max(obs_rel[m_b])), float(np.max(base_eta)), best_max, 50.0)
            max_clip_b = max(max_clip_b, float(np.mean(obs_rel[m_b] > vmax_shared)))
            max_clip_s = max(max_clip_s, float(np.mean(obs_rel[m_sub] > vmax_shared)))

            base_r = dict(cp117_t2_s1_base[sid])
            if "status_badge" not in base_r:
                iso_ok = (finite_or_none(base_r.get("E_grid_iso_full")) or 9.0) <= 1.25 and (finite_or_none(base_r.get("E_grid_iso_crop160")) or 9.0) <= 1.25
                m_ok = (finite_or_none(base_r.get("W1_slope_sub")) or 9.0) <= 0.10 and (finite_or_none(base_r.get("W1_z_norm_sub")) or 9.0) <= 0.10
                base_r["status_badge"] = "PASS" if (iso_ok and m_ok) else ("ISO_PASS_MORPH_GAP" if iso_ok else "FAIL")

            cols_spec = (
                (0, "CP117 REGIME-P s_1 Baseline", base_r, base_eta),
                (1, f"Best CP118: {best_row['arm_id']}", best_row, best_eta_c),
            )
            for c_idx, card_title, row, sim_z in cols_spec:
                cell = outer[r_idx, c_idx]
                bb = cell.get_position(fig)
                inner = GridSpecFromSubplotSpec(1, 2, subplot_spec=cell, wspace=0.07)
                ax_gt = fig.add_subplot(inner[0, 0])
                ax_sim = fig.add_subplot(inner[0, 1])

                ax_gt.imshow(_shade_terrain(obs_rel, ls, cmap, 0.0, vmax_shared), origin="lower", extent=ext_gt, aspect="equal")
                ax_gt.contour(m_b.astype(float), levels=[0.5], colors=["#111111"], linewidths=[0.8], linestyles="--", origin="lower", extent=ext_gt)
                ax_gt.contour(m_sub.astype(float), levels=[0.5], colors=["#00E5FF"], linewidths=[1.1], origin="lower", extent=ext_gt)
                ax_gt.set_title("Ground Truth (UNALIGNED)", fontsize=7.9, pad=2)
                ax_gt.tick_params(labelsize=6.6, pad=1)

                if sim_z is None:
                    _draw_abort_placeholder(
                        ax_sim, "Emergent [ABORT]", str(row["arm_id"]), row.get("abort_error"),
                        title_fontsize=7.9, body_fontsize=6.8,
                    )
                else:
                    ax_sim.imshow(_shade_terrain(sim_z, ls, cmap, 0.0, vmax_shared), origin="lower", extent=_extent_km(sim_z.shape), aspect="equal")
                    ax_sim.set_title("Emergent PERM_4A-1 (0% B0)", fontsize=7.9, pad=2)
                    ax_sim.tick_params(labelsize=6.6, pad=1)

                x0, y0 = bb.x0 - 0.012, bb.y0 - 0.026
                wb, hb = bb.width + 0.022, bb.height + 0.056
                fig.add_artist(Rectangle((x0, y0), wb, hb, fill=False, edgecolor="#CBD5E1", linewidth=1.0, transform=fig.transFigure))
                badge = str(row.get("status_badge", "FAIL"))
                fg_b, bg_b = _badge_color(badge)
                badge_disp = "ISO/GAP" if badge == "ISO_PASS_MORPH_GAP" else badge
                fig.text(x0 + 0.006, y0 + hb - 0.013, f"{sid} {SITE_SHORT_LABELS[sid]} | {card_title} | R:[0,{vmax_shared:.0f}] m", fontsize=8.0, fontweight="bold")
                fig.text(
                    x0 + wb - 0.006, y0 + hb - 0.013, badge_disp, fontsize=7.4, fontweight="bold", ha="right",
                    color=fg_b, bbox=dict(boxstyle="round,pad=0.15", facecolor=bg_b, edgecolor=fg_b, lw=0.8),
                )
                mline = (
                    f"W1s={_fmt(row.get('W1_slope_sub'), '.3f')} | IQR={_fmt(row.get('slope_IQR'), '.3f')} | "
                    f"R={_fmt(row.get('R_sub1_m'), '.0f')}/{r_obs_sub:.0f} m | G5={row.get('G5_n_passed_of_13_sub')}/13 | "
                    f"E={_fmt(row.get('E_grid_iso_full'), '.2f')}/{_fmt(row.get('E_grid_iso_crop160'), '.2f')}"
                )
                fig.text(x0 + 0.006, y0 + 0.005, mline, fontsize=7.5, color="#1E293B")

        fig.suptitle(
            f"CP118-R2 DEV-3 Track 2 (B9-NEARFLAT, Scale-Free Only) — 3x2 Paired Best-vs-Baseline Summary\n"
            f"S4 Stratigraphy: {verdict_s4}  |  Uniform-Rock REGIME-D: {verdict_regd}",
            fontsize=11.3, fontweight="bold", y=0.972,
        )
        fig.text(
            0.5, 0.012,
            "Rows: S1, S4, S8 (DEV-3 only). Shared non-clipping relief-above-outlet scale [0, max(R_basin_obs, R_sim)] m (0% clip). Cyan = M_SUB_MATCH. Scale-free only.",
            ha="center", fontsize=8.3, color="#475569",
        )
        res = _save_png_within_cap(fig, out_path, CONTACT_SHEET_PNG_CAP_BYTES, CONTACT_SHEET_INITIAL_DPI, rel_base=rel_base)
        res["max_clipped_frac_M_BASIN"] = max_clip_b
        res["max_clipped_frac_M_SUB_MATCH"] = max_clip_s
        assert_track2_firewall(res, context="render_t2_dev3_best_vs_baseline_3x2")
        return res


# ---------------------------------------------------------------------------
# 7. High-Level Media Orchestrator (Renders All 29 Mandatory PNGs, HB-1 + NB-4)
# ---------------------------------------------------------------------------
T1_SHOWCASE_PRIORITY: tuple[str, ...] = (
    "T1_S4_LITH1", "T1_S4_LITH1_CLIFF", "T1_S4_NC_INV", "T1_S4_NC_BURIED",
    "T1_NC_U0_S4", "T1_NC_OMEGA_KILL_S1",
    "T1_REGD_COMBO_S1", "T1_REGD_COMBO_S4", "T1_REGD_COMBO_S8",
    "T1_ACRIT_25K_S1", "T1_OMEGA_SCALED_S8", "T1_HYBRID_R3_S4",
)

T2_SHOWCASE_12: tuple[str, ...] = (
    "T2_S4_LITH1_BASE", "T2_S4_LITH1_CLIFF", "T2_S4_LITH1_TIGHT",
    "T2_S4_LITH2_CYCLIC", "T2_S4_NC_ERODED",
    "T2_REGD_KFV072_S1", "T2_REGD_KFV072_S8",
    "T2_REGD_DLOW_S1", "T2_REGD_DLOW_S8",
    "T2_REGD_ALLUV_S1", "T2_REGD_ALLUV_S8",
    "T2_NC_DHIGH_S1",
)


def _select_best_t1_per_site(
    t1_rows_by_id: Mapping[str, Mapping[str, Any]],
    t1_etas_by_id: Mapping[str, np.ndarray | None] | None = None,
) -> dict[str, str]:
    """HB-1 hardened Track 1 best-arm selector (zero TypeError on None RMSE_m or missing eta)."""
    best: dict[str, str] = {}
    for sid in FROZEN_DEV3_SITES:
        site_rows = [r for r in t1_rows_by_id.values() if r["site_id"] == sid]

        def _has_eta(r: Mapping[str, Any]) -> bool:
            return t1_etas_by_id is None or t1_etas_by_id.get(str(r["arm_id"])) is not None

        cands = [
            r for r in site_rows
            if r["role"] in ("primary", "stratigraphy")
            and bool(r.get("hard_guard_pass"))
            and finite_or_none(r.get("RMSE_m")) is not None
            and _has_eta(r)
        ]
        if not cands:
            cands = [
                r for r in site_rows
                if finite_or_none(r.get("RMSE_m")) is not None and _has_eta(r)
            ]
        if not cands:
            cands = site_rows
        best_r = min(
            cands,
            key=lambda r: (
                0 if finite_or_none(r.get("RMSE_m")) is not None else 1,
                float(finite_or_none(r.get("RMSE_m")) or 1.0e9),
                str(r["arm_id"]),
            ),
        )
        best[sid] = str(best_r["arm_id"])
    return best


def _select_best_t2_per_site(
    t2_rows_by_id: Mapping[str, Mapping[str, Any]],
    t2_etas_by_id: Mapping[str, np.ndarray | None] | None = None,
) -> dict[str, str]:
    """HB-1 hardened Track 2 best-arm selector (zero TypeError on None W1_slope_sub or missing eta)."""
    best: dict[str, str] = {}
    for sid in FROZEN_DEV3_SITES:
        site_rows = [r for r in t2_rows_by_id.values() if r["site_id"] == sid]

        def _has_eta(r: Mapping[str, Any]) -> bool:
            return t2_etas_by_id is None or t2_etas_by_id.get(str(r["arm_id"])) is not None

        cands = [
            r for r in site_rows
            if r["role"] in ("primary", "stratigraphy")
            and bool(r.get("hard_guard_pass"))
            and finite_or_none(r.get("W1_slope_sub")) is not None
            and _has_eta(r)
        ]
        if not cands:
            cands = [
                r for r in site_rows
                if finite_or_none(r.get("W1_slope_sub")) is not None and _has_eta(r)
            ]
        if not cands:
            cands = site_rows
        best_r = min(
            cands,
            key=lambda r: (
                0 if finite_or_none(r.get("W1_slope_sub")) is not None else 1,
                float(finite_or_none(r.get("W1_slope_sub")) or 999.0),
                str(r["arm_id"]),
            ),
        )
        best[sid] = str(best_r["arm_id"])
    return best


def render_all_cp118_media(
    *,
    out_media_dir: Path,
    site_dems: Mapping[str, Mapping[str, Any]],
    obs_dist_by_site: Mapping[str, Mapping[str, Any]],
    cp117_t1_base: Mapping[str, Mapping[str, Any]],
    cp117_t2_s1_base: Mapping[str, Mapping[str, Any]],
    cp117_t1_etas: Mapping[str, np.ndarray],
    cp117_t2_etas: Mapping[str, np.ndarray],
    cp117_t2_slopes: Mapping[str, np.ndarray],
    t1_rows_by_id: Mapping[str, Mapping[str, Any]],
    t1_etas_by_id: Mapping[str, np.ndarray | None],
    t2_rows_by_id: Mapping[str, Mapping[str, Any]],
    t2_etas_by_id: Mapping[str, np.ndarray | None],
    t2_slopes_by_id: Mapping[str, np.ndarray],
    t2_sub1_masks_by_id: Mapping[str, np.ndarray | None],
    t1_verdict_info: Mapping[str, Any],
    t2_verdict_info: Mapping[str, Any],
    solver_sha12: str = "0d27d92cb0e7",
    rel_base: Path | None = None,
) -> dict[str, Any]:
    """Render all 29 mandatory CP118-R2 PNGs (2 trends, 24 3-panel plates, 3 contact sheets; HB-1 + NB-4)."""
    mdir = Path(out_media_dir)
    mdir.mkdir(parents=True, exist_ok=True)
    t1_media: dict[str, Any] = {}
    t2_media: dict[str, Any] = {}

    best_t1_ids = _select_best_t1_per_site(t1_rows_by_id, t1_etas_by_id)
    best_t2_ids = _select_best_t2_per_site(t2_rows_by_id, t2_etas_by_id)

    t1_plate_ids: list[str] = []
    for aid in [*best_t1_ids.values(), *T1_SHOWCASE_PRIORITY]:
        if aid in t1_rows_by_id and aid not in t1_plate_ids:
            t1_plate_ids.append(aid)
        if len(t1_plate_ids) >= 12:
            break

    # NB-4 closure: guarantee all 5 S4 stratigraphy/eroded arms AND all 3 DEV-3 winning arms get 3-panel plates
    t2_plate_ids: list[str] = []
    for aid in [*T2_SHOWCASE_12[:5], *best_t2_ids.values(), *T2_SHOWCASE_12[5:]]:
        if aid in t2_rows_by_id and aid not in t2_plate_ids:
            t2_plate_ids.append(aid)
        if len(t2_plate_ids) >= 12:
            break

    t1_verdict = str(t1_verdict_info.get("verdict", "UNKNOWN"))
    t2_s4_verdict = str(t2_verdict_info["s4_stratigraphy"]["verdict"])
    t2_regd_verdict = str(t2_verdict_info["uniform_rock_regd"]["verdict"])

    with matplotlib_media_batch():
        t1_media["cp118_track1_dev3_error_trend.png"] = render_track1_dev3_error_trend(
            mdir / "cp118_track1_dev3_error_trend.png",
            cp117_t1_base, list(t1_rows_by_id.values()),
            verdict_str=t1_verdict, rel_base=rel_base,
        )
        t1_media["cp118_t1_dev3_best_vs_baseline_3x2.png"] = render_t1_dev3_best_vs_baseline_3x2(
            mdir / "cp118_t1_dev3_best_vs_baseline_3x2.png",
            site_dems, cp117_t1_etas, cp117_t1_base,
            {sid: (t1_rows_by_id[best_t1_ids[sid]], t1_etas_by_id.get(best_t1_ids[sid])) for sid in FROZEN_DEV3_SITES},
            verdict_str=t1_verdict, rel_base=rel_base,
        )
        for aid in t1_plate_ids:
            row = t1_rows_by_id[aid]
            sid = str(row["site_id"])
            key = f"track1_plates/cp118_{aid}.png"
            t1_media[key] = render_track1_arm_3panel(
                mdir / key, site_dems[sid], t1_etas_by_id.get(aid), row, cp117_t1_base[sid],
                solver_sha12=solver_sha12, rel_base=rel_base,
            )

        t2_media["cp118_track2_dev3_error_trend.png"] = render_track2_dev3_error_trend(
            mdir / "cp118_track2_dev3_error_trend.png",
            cp117_t2_s1_base, list(t2_rows_by_id.values()),
            verdict_s4=t2_s4_verdict, verdict_regd=t2_regd_verdict, rel_base=rel_base,
        )
        t2_media["cp118_t2_s4_stratigraphy_comparison.png"] = render_t2_s4_stratigraphy_2x3(
            mdir / "cp118_t2_s4_stratigraphy_comparison.png",
            site_dems["S4"], cp117_t2_etas["S4"], cp117_t2_s1_base["S4"],
            t2_etas_by_id, t2_rows_by_id, verdict_s4=t2_s4_verdict, rel_base=rel_base,
        )
        t2_media["cp118_t2_dev3_best_vs_baseline_3x2.png"] = render_t2_dev3_best_vs_baseline_3x2(
            mdir / "cp118_t2_dev3_best_vs_baseline_3x2.png",
            site_dems, cp117_t2_etas, cp117_t2_s1_base,
            {sid: (t2_rows_by_id[best_t2_ids[sid]], t2_etas_by_id.get(best_t2_ids[sid])) for sid in FROZEN_DEV3_SITES},
            verdict_s4=t2_s4_verdict, verdict_regd=t2_regd_verdict, rel_base=rel_base,
        )
        for aid in t2_plate_ids:
            row = t2_rows_by_id[aid]
            sid = str(row["site_id"])
            key = f"track2_plates/cp118_{aid}.png"
            t2_media[key] = render_track2_arm_3panel(
                mdir / key, site_dems[sid], t2_etas_by_id.get(aid), t2_sub1_masks_by_id.get(aid),
                obs_dist_by_site[sid]["sub_slope"], t2_slopes_by_id.get(aid), cp117_t2_slopes[sid],
                row, cp117_t2_s1_base[sid], solver_sha12=solver_sha12, rel_base=rel_base,
            )

    assert_track2_firewall(t2_media, context="render_all_cp118_media.track2")
    return {
        "track1": t1_media,
        "track2": t2_media,
        "best_t1_by_site": best_t1_ids,
        "best_t2_by_site": best_t2_ids,
        "t1_plate_ids": t1_plate_ids,
        "t2_plate_ids": t2_plate_ids,
        "n_track1_pngs": len(t1_media),
        "n_track2_pngs": len(t2_media),
        "n_total_pngs": len(t1_media) + len(t2_media),
    }
