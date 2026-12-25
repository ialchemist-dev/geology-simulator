#!/usr/bin/env python3
"""
CP118-C (`LOCKED-9SITE-RETEST-AND-S4-PIVOT-V1`) — Locked One-Shot 9-Site Retest
(CP118C-T1-ULOW & CP118C-T2-KFV072) + Strictly Separated DEV-3 S4 Mild-
Stratigraphy Pivot (Block S4-STRAT-R2) Runner, Evaluator & MECE Pipeline.

Epistemic & Governance Contract:
  - LOCKED_DEV3_TO_9SITE_RETEST (EVAL_RETEST_EXPOSED_6 — NOT INDEPENDENT UNSEEN VALIDATION)
  - All 9-site parameters strictly locked from guard-clean DEV-3 winners certified
    in CP118-B R2 (68d52ea8...) with ZERO tuning on EVAL_RETEST_EXPOSED_6.
  - Strict Track 1 vs Track 2 Metric Firewall (FORBIDDEN_KEY_RE).
  - Strict Firewall between 9-site uniform-rock Track 2 scoreboard (lith_mode=0)
    and DEV-3 S4 mild-stratigraphy pivot (Block S4-STRAT-R2, S4 ONLY).
  - Exact 0.000e+00 parity with CP117-C R2 & CP118-B R2 operators, HB-1 atomic
    failure-receipt isolation, HB-2 exact local per-cell face_Sc guard, NB-1
    prebuilt/build fallback, H-1 repo-relative paths ONLY, <= 140.0 MiB disk cap,
    and 0o444 freeze on finalize.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import ctypes
import hashlib
import heapq
import json
import math
import multiprocessing
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import time
from typing import Any, Mapping, Sequence

import numpy as np
from scipy import ndimage

# ---------------------------------------------------------------------------
# Relative Path Resolution & Hard Budget Constants (Zero Hardcoded User Paths)
# ---------------------------------------------------------------------------
PKG_DIR = Path(__file__).resolve().parent
PHASE3_DIR = PKG_DIR.parent
REPO_ROOT = PHASE3_DIR.parent.parent.parent
BUILD_DIR = PKG_DIR / "build"
RESULTS_DIR = PKG_DIR / "results"

CP117B_R12_DIR = PHASE3_DIR / "v10_7_cp117b_r12_9site_dem_intake"
CP117C_R2_DIR = PHASE3_DIR / "v10_7_cp117c_r2_9site_benchmark_run"
CP118B_R2_DIR = PHASE3_DIR / "v10_8_cp118_r2_dev3_diagnostics"
FROZEN_DEM_DIR = CP117B_R12_DIR / "results_t1" / "frozen_dems"

CHECKPOINT_ID = "CP118-C"
SCOPE_ID = "LOCKED-9SITE-RETEST-AND-S4-PIVOT-V1"
EPISTEMIC_STAMP = (
    "LOCKED_DEV3_TO_9SITE_RETEST "
    "(EVAL_RETEST_EXPOSED_6 — NOT INDEPENDENT UNSEEN VALIDATION)"
)
EPISTEMIC_STAMP_SHORT = (
    "LOCKED_DEV3_TO_9SITE_RETEST | "
    "EVAL_RETEST_EXPOSED_6 — NOT INDEPENDENT UNSEEN VALIDATION"
)

DX_M = 25.0
DY_M = 25.0
TRACK1_MESH_SEED = 1001

WALL_CAP_MINUTES = 110.0
RESULTS_DISK_CAP_BYTES = 140 * 1024 * 1024          # 146,800,640 B (140.0 MiB)
GRID_3X3_PNG_CAP_BYTES = 4 * 1024 * 1024            # 4.0 MiB
SITE_PLATE_PNG_CAP_BYTES = int(1.2 * 1024 * 1024)   # 1.2 MiB
TREND_PNG_CAP_BYTES = int(2.5 * 1024 * 1024)        # 2.5 MiB

# HB-2 Track 2 local per-cell face_Sc guard thresholds
TRACK2_FRAC_4NB_PCT_MAX = 0.10
TRACK2_MAX_S4_OVER_SC_LOCAL_MAX = 1.35

# Scoreboard Lane Identifiers (Enforced Programmatically)
LANE_T1_9SITE = "LOCKED_9SITE_TRACK1"
LANE_T2_9SITE_UNIFORM = "LOCKED_9SITE_TRACK2_UNIFORM_ROCK"
LANE_S4_PIVOT_SEPARATED = "DEV3_S4_STRAT_PIVOT_SEPARATED"

# ---------------------------------------------------------------------------
# Fixed 9-Site Order & Strictly Honest Split Labels (Zero Forbidden Terms)
# ---------------------------------------------------------------------------
ALL_9_SITES: tuple[str, ...] = ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9")
DEV_3_SITES: tuple[str, ...] = ("S1", "S4", "S8")
EVAL_RETEST_EXPOSED_6: tuple[str, ...] = ("S2", "S3", "S5", "S6", "S7", "S9")

SITE_SPLIT_GROUP: dict[str, str] = {
    sid: ("DEV-3" if sid in DEV_3_SITES else "EVAL_RETEST_EXPOSED_6")
    for sid in ALL_9_SITES
}

SITE_SHORT_LABELS: dict[str, str] = {
    "S1": "Elder Creek, CA",
    "S2": "Fir Creek, OR (S2-B)",
    "S3": "Noland Creek, NC",
    "S4": "Upper Twin Cr., OH",
    "S5": "Paine Run, VA (S5-B)",
    "S6": "S. Alum Creek, AR",
    "S7": "U. Mogollon Cr., NM",
    "S8": "Arroyo Seco, CA (S8-B)",
    "S9": "Holiday Creek, VA",
}

# Track 2 8 unique realizations -> scored sites (S5 & S6 share L4_PASSIVE_SHALE_CLAST, U=0.0225)
T2_REALIZATION_ORDER: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("S1", ("S1",), "wave2-t2a"),
    ("S2", ("S2",), "wave2-t2a"),
    ("S3", ("S3",), "wave2-t2a"),
    ("S4", ("S4",), "wave2-t2a"),
    ("S5_S6_SHARED", ("S5", "S6"), "wave3-t2b"),
    ("S7", ("S7",), "wave3-t2b"),
    ("S8", ("S8",), "wave3-t2b"),
    ("S9", ("S9",), "wave3-t2b"),
)

SITE_TO_T2_REALIZATION: dict[str, str] = {
    "S1": "S1", "S2": "S2", "S3": "S3", "S4": "S4",
    "S5": "S5_S6_SHARED", "S6": "S5_S6_SHARED",
    "S7": "S7", "S8": "S8", "S9": "S9",
}

# Exact CP116 / CP117 Track 2 deterministic pink-noise seeds paired 1:1 with Voronoi mesh seeds
TRACK2_SEED_DEFS: dict[str, dict[str, Any]] = {
    "s_1": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_1",
        "seed_uint32": 0x2243E60B,
        "verified_sha256_240": "2d334e030bb4b332d2a2f12549a0a0759c63964db0e487848fde9caf2e7be7a6",
        "expected_modes_240": 1748,
        "fv_mesh_seed": 1001,
    },
    "s_2": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_2",
        "seed_uint32": 0x3FA1C6B1,
        "verified_sha256_240": "51a1ff333015caac1cf42debb5b70564d5c3f354740a4351b51611b08f10b95a",
        "expected_modes_240": 1748,
        "fv_mesh_seed": 1002,
    },
    "s_3": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_3",
        "seed_uint32": 0x3D32CBE3,
        "verified_sha256_240": "acf0a9c1d787fdf9204cd57e37108b48bbad455e0d58776da1f5cf8a516d1edc",
        "expected_modes_240": 1748,
        "fv_mesh_seed": 1003,
    },
}
TRACK2_SEEDS: tuple[str, ...] = ("s_1", "s_2", "s_3")

# Certified CP118-B config hashes for the 5 DEV-3 bit-parity self-verification runs
CP118B_EXPECTED_CFG_HASHES: dict[str, str] = {
    "CP118C_T1_ULOW_S1": "f42a2ab6a070c6b8",
    "CP118C_T1_ULOW_S4": "8199b44f71beecb6",
    "CP118C_T1_ULOW_S8": "7f3026707e5b5256",
    "CP118C_T2_KFV072_S1_s_1": "1ad4fb8559eb1a60",
    "CP118C_T2_KFV072_S8_s_1": "8dbc6990eadc7752",
}

S4_PIVOT_ARM_IDS: tuple[str, ...] = (
    "S4_LITH2_MILD40",
    "S4_LITH2_MILD50",
    "S4_LITH1_MIDBENCH",
    "S4_MILD_NC_BURIED",
)

# ---------------------------------------------------------------------------
# 33 Pinned Immutable Upstream Anchors (12 CP117/Solver + 9 DEMs + 12 CP118-B)
# ---------------------------------------------------------------------------
PINNED_UPSTREAM_12: dict[str, dict[str, Any]] = {
    "CP117A_R2_DESIGN": {
        "rel_path": "v10_7_cp117a_9site_benchmark_design/CP117A_R2_9SITE_BENCHMARK_PREREGISTRATION_DESIGN.md",
        "bytes": 72961,
        "sha256": "3cd9a46308667fcd944682b077a66ca7e152c2182079a453d068f1dd519df5ba",
    },
    "CP117A_R2_REVIEW": {
        "rel_path": "v10_7_cp117a_9site_benchmark_design/CP117A_R2_INDEPENDENT_9SITE_DESIGN_REVIEW.md",
        "bytes": 27947,
        "sha256": "73eda9941730584c97245ab9dbedaa4cc2811be33894857d820fe9e8cd0027a0",
    },
    "MANIFEST_9SITE_FROZEN": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/manifest_9site_frozen.json",
        "bytes": 72730,
        "sha256": "f84bcc9c52660268718e4a4b7f4188e4a9fdaeac9ef431b21ab832482795abfc",
    },
    "CP117B_R12_AUDIT": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/CP117B_R12_9SITE_ARCHIVE_INDEPENDENT_AUDIT.md",
        "bytes": 22136,
        "sha256": "67cb8d032bc6950206139c70c069f6770a6147d4208c3238fc009ef51cf5a548",
    },
    "PERM4A1_SOURCE_CPP": {
        "rel_path": "v10_6_cp116b_perm4a1_voronoi_fv/space_lem_v2_fv.cpp",
        "bytes": 148743,
        "sha256": "0d27d92cb0e7a503641f8093626ffc08a8be083df4883c0b5f64d24ae0dfe9b7",
    },
    "PERM4A1_BUILDER_PY": {
        "rel_path": "v10_6_cp116b_perm4a1_voronoi_fv/build_space_lem_v2_fv.py",
        "bytes": 5482,
        "sha256": "7cfb8729e0d281cd38b5fb3384f031f20f9086296604d9fb0214745707731d7a",
    },
    "CP117C_R2_PERM4A1_DYLIB": {
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/build/libspace_lem_v2_fv_0d27d92cb0e7.dylib",
        "bytes": 163200,
        "sha256": "c869a223e932704f723557b4817153ff8c3176f1fbc52eece314427b3a16410c",
    },
    "CP117C_R2_TRACK1_CSV": {
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/results/cp117c_track1_metrics.csv",
        "bytes": 51366,
        "sha256": "da0d52ff2f5bc85761aa0d26abc81f1a159d44a0941e560956b4036d0c9ff249",
    },
    "CP117C_R2_TRACK2_SITE_CSV": {
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/results/cp117c_track2_site_summary.csv",
        "bytes": 30622,
        "sha256": "acccf476493e4dc2cd4fb918f83883a69cb55f80b3b8d9021a50f0d067fc07aa",
    },
    "CP117C_R2_TRACK2_SEED_CSV": {
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/results/cp117c_track2_per_seed_metrics.csv",
        "bytes": 99860,
        "sha256": "86f95692e018e477ec225f04bb2fc52e04cf5e60405485c0092c92519914fc78",
    },
    "CP117C_R2_MASTER_JSON": {
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/results/cp117c_master_summary.json",
        "bytes": 55113,
        "sha256": "365010f14f7b44922f70abd3025c8c3d19d9b266b29aff22101e190595ba87e7",
    },
    "CP117C_R2_OUTCOME_AUDIT": {
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/CP117C_R2_OUTCOME_AND_MEDIA_INDEPENDENT_AUDIT.md",
        "bytes": 33968,
        "sha256": "26f10249f54d9ec09974c5771c31193f2a4cc97aeb61ad0dcabab008532bef5e",
    },
}

PINNED_FROZEN_DEMS_9: dict[str, dict[str, Any]] = {
    "S1": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S1_elder_creek_ca_25m_frozen.npz",
        "bytes": 1240101,
        "sha256": "f5feaa7740b007f48a028df4da7d8b1c0af05a926b09a8482ef7d623a1d6414f",
    },
    "S2": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S2_fir_creek_or_25m_frozen.npz",
        "bytes": 1036807,
        "sha256": "7070659b1139542e1469bdca55e3cb8632f1619a657adf3655db0f903fb06c03",
    },
    "S3": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S3_noland_creek_nc_25m_frozen.npz",
        "bytes": 2048467,
        "sha256": "26f014bf27b2e1e1dd1acb3ed8d1dec267b0961c12ba58866dbbd2570fe5d4a5",
    },
    "S4": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S4_upper_twin_creek_oh_25m_frozen.npz",
        "bytes": 2181139,
        "sha256": "67c21d5fa326f6b01017febcc807dadf8a40cffee913a76341d6bf1a9fdd8765",
    },
    "S5": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S5_paine_run_va_25m_frozen.npz",
        "bytes": 1114708,
        "sha256": "3cc217b2228340a2f10fb16047499b63a24618578840745f3224b9a05d989921",
    },
    "S6": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S6_south_alum_creek_ar_25m_frozen.npz",
        "bytes": 893382,
        "sha256": "456aecac9c9816dc72399c0975b51160b3d0e40527c13496d0a9150ad4919c6a",
    },
    "S7": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S7_upper_mogollon_creek_nm_25m_frozen.npz",
        "bytes": 2870363,
        "sha256": "12d3bb9041d00ee71a75362f44eb758f59435cf72f521240cc25ba7a0b6dc509",
    },
    "S8": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S8_arroyo_seco_ca_25m_frozen.npz",
        "bytes": 2401026,
        "sha256": "8f146b51d954698d399c89e149657227d83c630401810a49e86113f15e42a10f",
    },
    "S9": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S9_holiday_creek_va_25m_frozen.npz",
        "bytes": 1519668,
        "sha256": "8df47e0cef1c8be608c214591185f89b3ce2e0ea80b62e7183290a0b6e100aaf",
    },
}

PINNED_CP118B_CERTIFIED_12: dict[str, dict[str, Any]] = {
    "CP118B_R2_SPEC": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/CP118A_R2_DEV3_DIAGNOSTICS_PREREGISTRATION_AND_SPEC.md",
        "bytes": 27255,
        "sha256": "8655e90915a2fbc0b7ae6b10d071fe426df28543225963a0f8563d3a8f2086f7",
    },
    "CP118B_R2_OUTCOME_AUDIT": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/CP118B_R2_OUTCOME_AND_MEDIA_INDEPENDENT_AUDIT.md",
        "bytes": 28900,
        "sha256": "68d52ea8642120830c7c1c481ab2faa586519869fd92a01b3a1ea678ef8b7ae0",
    },
    "CP118B_R2_MASTER_JSON": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/results/cp118_master_summary.json",
        "bytes": 34679,
        "sha256": "4eb42db8cf475a113f221c420487369bf3e7e9564716b6e29862beba71f40720",
    },
    "CP118B_R2_TRACK1_CSV": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/results/cp118_track1_metrics.csv",
        "bytes": 23591,
        "sha256": "81dd2b5a6a46cf38e52dab7ba2d0e6508f87f73ccf0b1ce70ccfd07f7677085b",
    },
    "CP118B_R2_TRACK2_CSV": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/results/cp118_track2_metrics.csv",
        "bytes": 20117,
        "sha256": "3b98f15022d6c762dea5ac88df903d91e8b3c15f758b42f82db7524b12ba22af",
    },
    "CP118B_R2_TRACK1_SUMMARY": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/results/cp118_track1_summary.json",
        "bytes": 14842,
        "sha256": "0675a374f2bf1045bc722466a0ce2263dc48d50c57e0b513dca1bf1de2d3f7e1",
    },
    "CP118B_R2_TRACK2_SUMMARY": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/results/cp118_track2_summary.json",
        "bytes": 17420,
        "sha256": "06313064ca8559feb381b887a867637b6626570cbfdb96281cb233a243d5be5e",
    },
    "CP118B_PARITY_T1_S1": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/results/track1_npz/T1_REGD_ULOW_S1.npz",
        "bytes": 655788,
        "sha256": "aae836171da23357b5ab574f4523f54f3be0c408b8d87bddc97ee409dd56e3f0",
    },
    "CP118B_PARITY_T1_S4": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/results/track1_npz/T1_REGD_ULOW_S4.npz",
        "bytes": 1276436,
        "sha256": "40a804dfa1d898f591bd033682ae516fd53ac7ec0a4e27750e41131340388f0e",
    },
    "CP118B_PARITY_T1_S8": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/results/track1_npz/T1_REGD_ULOW_S8.npz",
        "bytes": 1377602,
        "sha256": "8aba48e6b376fdc5192510d1b7e44beb42afa193a58893f79840d1f30f04c81a",
    },
    "CP118B_PARITY_T2_S1": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/results/track2_npz/T2_REGD_KFV072_S1.npz",
        "bytes": 788235,
        "sha256": "46952ab7913e91d83a9add5ffe4c9c364a90f4bd5241fc43aae72df62385bed1",
    },
    "CP118B_PARITY_T2_S8": {
        "rel_path": "v10_8_cp118_r2_dev3_diagnostics/results/track2_npz/T2_REGD_KFV072_S8.npz",
        "bytes": 789136,
        "sha256": "5e0354dc427cdcf0f96a3a9ad302ef4dc7068287c1071b09cd9cd3d4017f4a83",
    },
}


# ---------------------------------------------------------------------------
# Exceptions & Hard Three-Way Firewalls
# ---------------------------------------------------------------------------
class GuardError(RuntimeError):
    """Fail-closed error for anchor, ABI, build, disk-cap, or contract violations."""


class LeakageGuardError(GuardError):
    """Hard-blocks invalid site/scope leakage (e.g. non-S4 sites in Block S4-STRAT-R2)."""


class ScoreboardIsolationError(LeakageGuardError):
    """Hard-bans stratified DEV-3 S4 pivot runs from the 9-site uniform-rock Track 2 scoreboard."""


class MetricFirewallError(GuardError):
    """Hard-blocks Track 1 georegistered metrics from leaking into Track 2 or S4 pivot outputs."""


FORBIDDEN_KEY_RE = re.compile(
    r"(rmse|chamfer|pixel_resid|ss_b0|delta_rmse|rmf1|channel_f1|f1_50m|f1_25m|(^|_)f1(_|$))",
    re.IGNORECASE,
)


def enforce_valid_site(site_id: str, context: str = "CP118-C") -> str:
    sid = str(site_id).strip().upper()
    if sid not in SITE_SPLIT_GROUP:
        raise LeakageGuardError(f"LeakageGuardError [{context}]: unknown site_id {site_id!r}")
    return sid


def enforce_s4_pivot_only(site_id: str, context: str = "Block S4-STRAT-R2") -> str:
    """Block S4-STRAT-R2 is strictly DEV-3 S4 ONLY."""
    sid = enforce_valid_site(site_id, context=context)
    if sid != "S4":
        raise LeakageGuardError(
            f"LeakageGuardError [{context}]: Block S4-STRAT-R2 permits DEV-3 site 'S4' ONLY, got {sid!r}."
        )
    return sid


def enforce_uniform_9site_scoreboard(
    rows: Sequence[Mapping[str, Any]],
    context: str = "Track 2 9-site scoreboard",
) -> None:
    """HARD-BAN any stratified or S4-STRAT-R2 row from entering the 9-site uniform-rock Track 2 scoreboard."""
    for idx, r in enumerate(rows):
        lane = str(r.get("scoreboard_lane", ""))
        blk = str(r.get("block", ""))
        aid = str(r.get("arm_id", r.get("run_id", "")))
        is_strat = bool(r.get("is_stratified", False))
        lith_m = int(r.get("lith_mode", 0)) if r.get("lith_mode") is not None else 0
        if (
            is_strat
            or lith_m >= 1
            or lane == LANE_S4_PIVOT_SEPARATED
            or "S4-STRAT" in blk.upper()
            or "LITH" in aid.upper()
            or "MIDBENCH" in aid.upper()
            or "MILD" in aid.upper()
        ):
            raise ScoreboardIsolationError(
                f"ScoreboardIsolationError [{context}]: row[{idx}] ({aid!r}, lane={lane!r}, "
                f"is_stratified={is_strat}, lith_mode={lith_m}) is HARD-BANNED from the 9-site "
                f"uniform-rock Track 2 scoreboard and MECE verdict."
            )
        if lane and lane != LANE_T2_9SITE_UNIFORM:
            raise ScoreboardIsolationError(
                f"ScoreboardIsolationError [{context}]: unexpected scoreboard_lane {lane!r} for {aid!r}"
            )


def assert_track2_firewall(obj: Any, context: str = "Track 2 output") -> None:
    """Recursively assert ZERO forbidden georegistered keys exist in any Track 2 / S4-pivot structure."""
    if isinstance(obj, Mapping):
        for k, v in obj.items():
            ks = str(k)
            if FORBIDDEN_KEY_RE.search(ks):
                raise MetricFirewallError(
                    f"MetricFirewallError: forbidden Track 2 key {ks!r} in {context}"
                )
            assert_track2_firewall(v, context=f"{context}.{ks}")
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            if isinstance(item, (Mapping, list, tuple)):
                assert_track2_firewall(item, context=f"{context}[{idx}]")


def assert_track2_csv_columns(columns: Sequence[str], context: str = "Track 2 CSV") -> None:
    bad = [str(c) for c in columns if FORBIDDEN_KEY_RE.search(str(c))]
    if bad:
        raise MetricFirewallError(
            f"MetricFirewallError: forbidden Track 2 CSV columns {bad!r} in {context}"
        )


def to_repo_rel_path(path: Path | str, rel_base: Path | None = None) -> str:
    """Return strictly repo-relative POSIX path (closes H-1; zero absolute host paths)."""
    p = Path(path).resolve()
    base = Path(rel_base).resolve() if rel_base is not None else REPO_ROOT.resolve()
    try:
        rel = p.relative_to(base).as_posix()
    except ValueError as exc:
        raise GuardError(f"Path {p.name!r} is outside allowed relative base {base.name!r}") from exc
    if rel.startswith("/") or ("/" + "Users/") in rel or ("/" + "home/") in rel:
        raise GuardError(f"Non-portable path rejected by H-1 guard: {rel!r}")
    return rel


# ---------------------------------------------------------------------------
# Strict JSON, Atomic I/O & 33-Pin Verification Helpers
# ---------------------------------------------------------------------------
def sha256_file(path: Path | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def finite_or_none(v: Any) -> float | None:
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def strict_json_load(path: Path | str) -> Any:
    def _no_const(tok: str) -> None:
        raise GuardError(f"Non-strict JSON constant {tok!r} in {Path(path).name}")

    def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise GuardError(f"Duplicate JSON key {k!r} in {Path(path).name}")
            out[k] = v
        return out

    return json.loads(
        Path(path).read_text(encoding="utf-8"),
        parse_constant=_no_const,
        object_pairs_hook=_no_dup,
    )


def dumps_strict(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=False, allow_nan=False) + "\n"


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".tmp_{path.name}_{os.getpid()}"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _atomic_write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".tmp_{path.name}_{os.getpid()}"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(fieldnames), extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fieldnames})
    os.replace(tmp, path)


def _verify_one_pin(phase3_dir: Path, key: str, pin: Mapping[str, Any]) -> dict[str, Any]:
    fp = Path(phase3_dir) / str(pin["rel_path"])
    if not fp.is_file() or fp.is_symlink():
        raise GuardError(f"Missing pinned anchor {key}: {pin['rel_path']}")
    sz = fp.stat().st_size
    sh = sha256_file(fp)
    if sz != int(pin["bytes"]) or sh != str(pin["sha256"]):
        raise GuardError(
            f"Pinned anchor mismatch for {key}: bytes={sz} (exp {pin['bytes']}), "
            f"sha256={sh} (exp {pin['sha256']})"
        )
    return {"rel_path": str(pin["rel_path"]), "bytes": sz, "sha256": sh}


def verify_all_33_pins(phase3_dir: Path = PHASE3_DIR) -> dict[str, Any]:
    """Cryptographically verify all 33 immutable upstream pins (12 CP117/solver + 9 DEMs + 12 CP118-B)."""
    p3 = Path(phase3_dir)
    upstream = {k: _verify_one_pin(p3, k, pin) for k, pin in PINNED_UPSTREAM_12.items()}
    frozen_dems = {
        enforce_valid_site(sid, "verify_all_33_pins"): _verify_one_pin(p3, f"DEM_{sid}", pin)
        for sid, pin in PINNED_FROZEN_DEMS_9.items()
    }
    cp118b = {k: _verify_one_pin(p3, k, pin) for k, pin in PINNED_CP118B_CERTIFIED_12.items()}
    total = len(upstream) + len(frozen_dems) + len(cp118b)
    if total != 33:
        raise GuardError(f"Expected 33 pinned files, got {total}")
    return {
        "pass": True,
        "n_upstream_pins": len(upstream),
        "n_frozen_dem_pins": len(frozen_dems),
        "n_cp118b_certified_pins": len(cp118b),
        "total_verified_pins": total,
        "upstream": upstream,
        "frozen_dems": frozen_dems,
        "cp118b_certified": cp118b,
    }


def load_frozen_manifest_9site(phase3_dir: Path = PHASE3_DIR) -> dict[str, dict[str, Any]]:
    """Verify frozen 9-site manifest SHA-256 and return site entries with CP118-C honest split labels."""
    p3 = Path(phase3_dir)
    _verify_one_pin(p3, "MANIFEST_9SITE_FROZEN", PINNED_UPSTREAM_12["MANIFEST_9SITE_FROZEN"])
    man = strict_json_load(p3 / PINNED_UPSTREAM_12["MANIFEST_9SITE_FROZEN"]["rel_path"])
    if man.get("n_sites_frozen") != 9 or not man.get("gate_c1_all_9_passed"):
        raise GuardError("Frozen manifest does not certify 9/9 Gate C1 PASS sites")
    if man.get("persisted_raw_tif_count") != 0:
        raise GuardError("Frozen manifest reports non-zero persisted_raw_tif_count")
    out: dict[str, dict[str, Any]] = {}
    for raw_entry in man["sites"]:
        sid = enforce_valid_site(str(raw_entry["site_id"]), "load_frozen_manifest_9site")
        if not raw_entry.get("gate_c1_all_passed"):
            raise GuardError(f"Site {sid} did not pass Gate C1")
        entry = dict(raw_entry)
        # Strictly remap split labels to CP118-C epistemic labels (DEV-3 / EVAL_RETEST_EXPOSED_6)
        sg = SITE_SPLIT_GROUP[sid]
        entry["split"] = sg
        entry["split_group"] = sg
        out[sid] = entry
    if tuple(out.keys()) != ALL_9_SITES:
        raise GuardError(f"Unexpected site order in frozen manifest: {list(out.keys())}")

    # Verify S5 & S6 Track 2 exact mathematical identity
    s5_pr = out["S5"]["prelocked_priors"]
    s6_pr = out["S6"]["prelocked_priors"]
    t2_id_keys = (
        "LithClass", "ClimateClass", "U_lit_mm_yr", "lambda_eff",
        "T2_K_r", "T2_K_s", "T2_D_hill", "T2_S_crit", "T2_T_Myr", "T2_dt_yr", "T2_n_steps",
    )
    if not all(s5_pr[k] == s6_pr[k] for k in t2_id_keys):
        raise GuardError("Expected S5 and S6 Track 2 priors to be identical")
    return out


def load_site_dem(
    site_id: str,
    site_entries: Mapping[str, Mapping[str, Any]] | None = None,
    phase3_dir: Path = PHASE3_DIR,
) -> dict[str, Any]:
    sid = enforce_valid_site(site_id, "load_site_dem")
    entries = dict(site_entries) if site_entries is not None else load_frozen_manifest_9site(phase3_dir)
    entry = dict(entries[sid])
    pin = PINNED_FROZEN_DEMS_9[sid]
    fp = Path(phase3_dir) / pin["rel_path"]
    if sha256_file(fp) != pin["sha256"] or fp.stat().st_size != int(pin["bytes"]):
        raise GuardError(f"SHA-256/byte mismatch loading frozen DEM {sid}")
    if str(entry["npz_sha256"]) != pin["sha256"]:
        raise GuardError(f"Manifest SHA-256 mismatch for frozen DEM {sid}")
    with np.load(fp, allow_pickle=False) as dat:
        return {
            "site_id": sid,
            "split_group": SITE_SPLIT_GROUP[sid],
            "obsH_25m": np.array(dat["obsH_25m"], dtype=np.float64, copy=True),
            "IC_BC": np.array(dat["IC_BC"], dtype=np.float64, copy=True),
            "A_d8_cells": np.array(dat["A_d8_cells"], dtype=np.int32, copy=True),
            "M_BASIN": np.array(dat["M_BASIN"], dtype=bool, copy=True),
            "M_SUB_MATCH_UNION": np.array(dat["M_SUB_MATCH_UNION"], dtype=bool, copy=True),
            "M_SUB_MATCH_LABELS": np.array(dat["M_SUB_MATCH_LABELS"], dtype=np.int8, copy=True),
            "M_SUB_MATCH_OUTLETS_RC": np.array(dat["M_SUB_MATCH_OUTLETS_RC"], dtype=np.int64, copy=True),
            "OBS_DD_CH": np.array(dat["OBS_DD_CH"], dtype=bool, copy=True),
            "OBS_MAIN_CH": np.array(dat["OBS_MAIN_CH"], dtype=bool, copy=True),
            "outlet_rc": tuple(int(x) for x in dat["outlet_rc"].tolist()),
            "z_outlet_m": float(dat["z_outlet_m"][0]),
            "roi_utm_bounds": tuple(float(x) for x in dat["roi_utm_bounds"].tolist()),
            "grid_dx_m": float(dat["grid_dx_m"][0]),
            "utm_zone": int(dat["utm_zone"][0]),
            "site_entry": entry,
        }


def _parse_csv_val(v: str) -> Any:
    if v == "":
        return None
    if v == "True":
        return True
    if v == "False":
        return False
    try:
        iv = int(v)
        if str(iv) == v:
            return iv
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def _clean_split_fields(row: dict[str, Any]) -> dict[str, Any]:
    sid = str(row.get("site_id", "")).strip().upper()
    if sid in SITE_SPLIT_GROUP:
        sg = SITE_SPLIT_GROUP[sid]
        row["split"] = sg
        row["split_group"] = sg
    return row


def load_cp117_9site_baselines(phase3_dir: Path = PHASE3_DIR) -> dict[str, Any]:
    """Load verified CP117-C R2 9-site REGIME-P baselines for E0_LOCKED and PERM_4A1 (remapping splits cleanly)."""
    p3 = Path(phase3_dir)
    _verify_one_pin(p3, "CP117C_R2_TRACK1_CSV", PINNED_UPSTREAM_12["CP117C_R2_TRACK1_CSV"])
    _verify_one_pin(p3, "CP117C_R2_TRACK2_SITE_CSV", PINNED_UPSTREAM_12["CP117C_R2_TRACK2_SITE_CSV"])
    _verify_one_pin(p3, "CP117C_R2_TRACK2_SEED_CSV", PINNED_UPSTREAM_12["CP117C_R2_TRACK2_SEED_CSV"])

    t1_p4a1: dict[str, dict[str, Any]] = {}
    t1_e0: dict[str, dict[str, Any]] = {}
    with open(p3 / PINNED_UPSTREAM_12["CP117C_R2_TRACK1_CSV"]["rel_path"], "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["param_regime"] != "REGIME-P":
                continue
            sid = row["site_id"]
            parsed = _clean_split_fields({k: _parse_csv_val(v) for k, v in row.items()})
            if row["solver"] == "PERM_4A1" and row["mesh_seed"] == "1001":
                t1_p4a1[sid] = parsed
            elif row["solver"] == "E0_LOCKED":
                t1_e0[sid] = parsed

    t2_site_p4a1: dict[str, dict[str, Any]] = {}
    t2_site_e0: dict[str, dict[str, Any]] = {}
    with open(p3 / PINNED_UPSTREAM_12["CP117C_R2_TRACK2_SITE_CSV"]["rel_path"], "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["param_regime"] != "REGIME-P":
                continue
            sid = row["site_id"]
            parsed = _clean_split_fields({k: _parse_csv_val(v) for k, v in row.items()})
            if row["solver"] == "PERM_4A1":
                t2_site_p4a1[sid] = parsed
            elif row["solver"] == "E0_LOCKED":
                t2_site_e0[sid] = parsed

    t2_seed_p4a1: dict[tuple[str, str], dict[str, Any]] = {}
    with open(p3 / PINNED_UPSTREAM_12["CP117C_R2_TRACK2_SEED_CSV"]["rel_path"], "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["param_regime"] == "REGIME-P" and row["solver"] == "PERM_4A1":
                parsed = _clean_split_fields({k: _parse_csv_val(v) for k, v in row.items()})
                t2_seed_p4a1[(row["site_id"], row["seed_id"])] = parsed

    for name, d in (
        ("t1_p4a1", t1_p4a1), ("t1_e0", t1_e0),
        ("t2_site_p4a1", t2_site_p4a1), ("t2_site_e0", t2_site_e0),
    ):
        if set(d.keys()) != set(ALL_9_SITES):
            raise GuardError(f"Incomplete 9-site CP117 baseline {name}: {sorted(d.keys())}")
    if len(t2_seed_p4a1) != 27:
        raise GuardError(f"Expected 27 CP117 Track 2 per-seed PERM_4A1 rows, got {len(t2_seed_p4a1)}")

    assert_track2_firewall(t2_site_p4a1, context="CP117_T2_site_PERM4A1")
    assert_track2_firewall(t2_site_e0, context="CP117_T2_site_E0")
    assert_track2_firewall({f"{k[0]}_{k[1]}": v for k, v in t2_seed_p4a1.items()}, context="CP117_T2_seed_PERM4A1")
    return {
        "track1_regime_p_perm4a1": t1_p4a1,
        "track1_regime_p_e0": t1_e0,
        "track2_regime_p_perm4a1_site": t2_site_p4a1,
        "track2_regime_p_e0_site": t2_site_e0,
        "track2_regime_p_perm4a1_seed": t2_seed_p4a1,
    }


def load_cp118b_certified_baselines(phase3_dir: Path = PHASE3_DIR) -> dict[str, Any]:
    """Load certified CP118-B Track 1 & Track 2 rows (including S4 stratigraphy progression history)."""
    p3 = Path(phase3_dir)
    _verify_one_pin(p3, "CP118B_R2_TRACK1_CSV", PINNED_CP118B_CERTIFIED_12["CP118B_R2_TRACK1_CSV"])
    _verify_one_pin(p3, "CP118B_R2_TRACK2_CSV", PINNED_CP118B_CERTIFIED_12["CP118B_R2_TRACK2_CSV"])

    t1_by_id: dict[str, dict[str, Any]] = {}
    with open(p3 / PINNED_CP118B_CERTIFIED_12["CP118B_R2_TRACK1_CSV"]["rel_path"], "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            t1_by_id[row["arm_id"]] = _clean_split_fields({k: _parse_csv_val(v) for k, v in row.items()})

    t2_by_id: dict[str, dict[str, Any]] = {}
    with open(p3 / PINNED_CP118B_CERTIFIED_12["CP118B_R2_TRACK2_CSV"]["rel_path"], "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            t2_by_id[row["arm_id"]] = _clean_split_fields({k: _parse_csv_val(v) for k, v in row.items()})

    assert_track2_firewall(t2_by_id, context="CP118B_certified_T2_csv")
    return {"track1_by_id": t1_by_id, "track2_by_id": t2_by_id}


def load_cp117_inventory_sha_map(phase3_dir: Path = PHASE3_DIR) -> dict[str, tuple[int, str]]:
    """Verify CP117-C master summary and return basename -> (bytes, sha256) map for read-only NPZ checks."""
    p3 = Path(phase3_dir)
    _verify_one_pin(p3, "CP117C_R2_MASTER_JSON", PINNED_UPSTREAM_12["CP117C_R2_MASTER_JSON"])
    master = strict_json_load(p3 / PINNED_UPSTREAM_12["CP117C_R2_MASTER_JSON"]["rel_path"])
    out: dict[str, tuple[int, str]] = {}
    for item in master.get("inventory", []):
        rp = str(item["rel_path"])
        out[Path(rp).name] = (int(item["bytes"]), str(item["sha256"]))
    return out


def load_cp117_track2_baseline_npz(
    site_id: str,
    seed_id: str,
    *,
    inv_map: Mapping[str, tuple[int, str]] | None = None,
    phase3_dir: Path = PHASE3_DIR,
) -> dict[str, np.ndarray]:
    """Read-only verified load of a CP117-C REGIME-P PERM_4A-1 Track 2 .npz for CDF baseline overlay."""
    sid = enforce_valid_site(site_id, "load_cp117_track2_baseline_npz")
    if seed_id not in TRACK2_SEED_DEFS:
        raise GuardError(f"Unknown seed_id: {seed_id!r}")
    if sid == "S1":
        real_id = "REGIME_G_SHARED"
    elif sid in ("S5", "S6"):
        real_id = "REGIME_P_S5_S6_SHARED"
    else:
        real_id = f"REGIME_P_{sid}"
    fname = f"t2_{real_id}_PERM_4A1_{seed_id}.npz"
    fp = Path(phase3_dir) / "v10_7_cp117c_r2_9site_benchmark_run" / "results" / "track2_npz" / fname
    imap = inv_map if inv_map is not None else load_cp117_inventory_sha_map(phase3_dir)
    if fname not in imap:
        raise GuardError(f"CP117 inventory missing {fname}")
    exp_b, exp_sha = imap[fname]
    if not fp.is_file() or fp.stat().st_size != exp_b or sha256_file(fp) != exp_sha:
        raise GuardError(f"CP117 baseline .npz SHA/size mismatch for {fname}")
    with np.load(fp, allow_pickle=False) as dat:
        out = {"eta": np.array(dat["eta"], dtype=np.float64, copy=True)}
        if "H" in dat.files:
            out["H"] = np.array(dat["H"], dtype=np.float64, copy=True)
    return out


# ---------------------------------------------------------------------------
# Exact Locked PERM_4A-1 ctypes Struct Definitions & Static C++ Verifier
# ---------------------------------------------------------------------------
_I = ctypes.c_int32
_D = ctypes.c_double

V2_SIMCONFIG_FIELDS: list[tuple[str, Any]] = [
    ("nx", _I), ("ny", _I), ("dx", _D), ("dy", _D), ("n_steps", _I), ("duration_yr", _D),
    ("outlet_mask", _I), ("bc_mode", _I), ("routing_mode", _I), ("mfd_p", _D),
    ("z0", _D), ("sx", _D), ("sy", _D), ("H0", _D), ("noise_rms", _D),
    ("runoff_r", _D), ("K_r", _D), ("K_s", _D), ("m_exp", _D), ("V_settle", _D), ("H_star", _D),
    ("phi", _D), ("F_f", _D), ("A_crit", _D), ("space_gs_iters", _I),
    ("D_hill", _D), ("S_crit", _D), ("alpha_crit", _D), ("diff_2d_iso", _I),
    ("mech_id", _I), ("uniform_U", _D), ("facing", _D), ("W_tot", _D), ("x0_m", _D), ("strike_deg", _D),
    ("kappa_f", _D), ("dip_deg", _D), ("hinge_w", _D), ("f_hw", _D), ("g_y", _D), ("c_y", _D),
    ("u_fw", _D), ("g_fw", _D), ("lambda_flex", _D), ("a_roll", _D), ("L_roll", _D), ("a_grab", _D),
    ("w_grab", _D),
    ("n_inflows", _I), ("inflow_edge", _I * 2), ("inflow_pos", _D * 2), ("inflow_sigma", _D * 2),
    ("inflow_A_ext", _D * 2), ("inflow_beta_sed", _D * 2), ("inflow_d_apex", _D * 2),
    ("record_stride", _I),
    ("lith_mode", _I), ("lith_K_ratio", _D), ("lith_z_mid", _D), ("lith_thick", _D), ("lith_dip_deg", _D),
    ("lith_strike_deg", _D), ("lith_kappa", _D), ("lith_plunge_y", _D), ("lith_trans_w", _D),
    ("lith_x0_m", _D), ("lith2_z_offset", _D), ("lith2_thick", _D), ("lith2_K_ratio", _D),
    ("range_width_m", _D), ("range_east_w", _D), ("range_asym", _D),
    ("inflow_p_fan", _D * 2), ("range_east_dstrike_deg", _D), ("sy_hw", _D), ("inflow_front_strike_deg", _D),
    ("mfd_p_chan", _D), ("A_trans", _D), ("omega_crit", _D),
    ("lith_log_blend", _I), ("cliff_diff_enable", _I), ("S_cliff", _D), ("cliff_D_gamma", _D),
    ("joint_amp", _D), ("joint_angle_deg", _D), ("joint_lambda_m", _D), ("joint_seed", _I),
    ("micro_rough_m", _D), ("inflow_L_inf_m", _D), ("range_convex_shoulder", _I),
    ("strang_split", _I), ("omp_threads", _I),
]

FVCONFIG_FIELDS: list[tuple[str, Any]] = [
    ("fv_domain_shape", _I), ("fv_mesh_seed", _I), ("fv_lloyd_iters", _I), ("fv_strang_split", _I),
    ("fv_n_threads", _I), ("fv_reserved", _I), ("fv_r_min_frac", _D), ("fv_disk_radius_m", _D),
]

V2_SIMDIAG_FIELDS: list[tuple[str, Any]] = [
    ("max_step_rel_mass_residual", _D), ("cumulative_rel_mass_residual", _D),
    ("total_tectonic_solid_m3", _D), ("total_sed_in_solid_m3", _D), ("total_rock_eroded_m3", _D),
    ("total_fines_lost_m3", _D), ("total_fluvial_out_m3", _D), ("total_hill_out_m3", _D),
    ("max_slope_final", _D), ("mean_H_final", _D), ("max_H_final", _D),
    ("snapshots_written", _I), ("total_diff_substeps", _I), ("ok", _I),
    ("wall_diff_s", _D), ("wall_fluvial_s", _D), ("wall_total_s", _D),
]

FVDIAG_FIELDS: list[tuple[str, Any]] = [
    ("n_nodes", _I), ("n_boundary_nodes", _I), ("n_tris", _I), ("n_undirected_edges", _I),
    ("n_neg_L_edges", _I), ("n_obtuse_outside", _I), ("n_missed_pixels", _I), ("euler_chi", _I),
    ("area_exact_m2", _D), ("area_sum_m2", _D), ("area_rel_err", _D),
    ("min_d_ij_m", _D), ("max_L_asym_m", _D), ("dual_azim_ratio_045", _D),
    ("wall_mesh_s", _D), ("wall_proj_s", _D),
]


class SimConfigV2(ctypes.Structure):
    _fields_ = V2_SIMCONFIG_FIELDS


class FVConfig(ctypes.Structure):
    _fields_ = FVCONFIG_FIELDS


class SimDiagnosticsV2(ctypes.Structure):
    _fields_ = V2_SIMDIAG_FIELDS


class FVDiagnostics(ctypes.Structure):
    _fields_ = FVDIAG_FIELDS


def _parse_cpp_struct(cpp_text: str, name: str) -> list[tuple[str, str, int]]:
    m = re.search(rf"struct\s+{name}\s*\{{(.*?)\n\}};", cpp_text, re.S)
    if not m:
        raise GuardError(f"struct {name} not found in C++ source")
    fields: list[tuple[str, str, int]] = []
    for line in m.group(1).splitlines():
        line = line.split("//")[0].strip()
        if not line:
            continue
        mm = re.match(r"^(int32_t|double)\s+(\w+)\s*(\[(\d+)\])?\s*;$", line)
        if not mm:
            raise GuardError(f"Unparsed C++ struct line in {name}: {line}")
        fields.append((mm.group(2), mm.group(1), int(mm.group(4)) if mm.group(4) else 1))
    return fields


def _c_layout(fields: list[tuple[str, str, int]]) -> tuple[list[int], int]:
    size_of = {"int32_t": 4, "double": 8}
    off = 0
    maxal = 1
    offs: list[int] = []
    for _, t, cnt in fields:
        al = size_of[t]
        off = (off + al - 1) // al * al
        offs.append(off)
        off += size_of[t] * cnt
        maxal = max(maxal, al)
    size = (off + maxal - 1) // maxal * maxal
    return offs, size


def _py_struct_desc(
    cls: type[ctypes.Structure],
    flist: Sequence[tuple[str, Any]],
) -> tuple[list[tuple[str, str, int]], list[int], int]:
    fields: list[tuple[str, str, int]] = []
    offs: list[int] = []
    for fname, ft in flist:
        if hasattr(ft, "_length_"):
            fields.append((fname, "int32_t" if ft._type_ is _I else "double", int(ft._length_)))
        else:
            fields.append((fname, "int32_t" if ft is _I else "double", 1))
        offs.append(getattr(cls, fname).offset)
    return fields, offs, ctypes.sizeof(cls)


def verify_perm4a1_abi(phase3_dir: Path = PHASE3_DIR) -> dict[str, Any]:
    """Verify exact LP64 ctypes ABI (736/40/128/96 B) & C++ physics invariants in space_lem_v2_fv.cpp."""
    p3 = Path(phase3_dir)
    _verify_one_pin(p3, "PERM4A1_SOURCE_CPP", PINNED_UPSTREAM_12["PERM4A1_SOURCE_CPP"])
    txt = (p3 / PINNED_UPSTREAM_12["PERM4A1_SOURCE_CPP"]["rel_path"]).read_text(encoding="utf-8")

    checks: dict[str, bool] = {}
    sizes: dict[str, int] = {}
    specs = (
        ("FV_SimConfig", "SimConfig", SimConfigV2, V2_SIMCONFIG_FIELDS, 736),
        ("FV_FVConfig", "FVConfig", FVConfig, FVCONFIG_FIELDS, 40),
        ("FV_SimDiagnostics", "SimDiagnostics", SimDiagnosticsV2, V2_SIMDIAG_FIELDS, 128),
        ("FV_FVDiagnostics", "FVDiagnostics", FVDiagnostics, FVDIAG_FIELDS, 96),
    )
    for label, sname, cls, flist, exp_sz in specs:
        cpp_f = _parse_cpp_struct(txt, sname)
        cpp_o, cpp_sz = _c_layout(cpp_f)
        py_f, py_o, py_sz = _py_struct_desc(cls, flist)
        checks[label] = (cpp_f == py_f) and (cpp_o == py_o) and (cpp_sz == py_sz == exp_sz)
        sizes[label] = py_sz

    lines = txt.splitlines()
    checks["zero_dirichlet_rim_guard"] = (
        "zero_dirichlet_rim = (cfg.bc_mode == 0 && cfg.z0 == 0.0 && cfg.sx == 0.0 && cfg.sy == 0.0);" in lines[3087]
        and "zero_dirichlet_rim = (cfg.bc_mode == 0 && cfg.z0 == 0.0 && cfg.sx == 0.0 && cfg.sy == 0.0);" in lines[3163]
    )
    checks["mech5_uniform_uplift_interior_only"] = (
        "const double val = cfg.uniform_U * cfg.duration_yr;" in txt
        and "ws.tect_lin_rate[i] = (cfg.bc_mode == 0 && mesh.is_outlet[i]) ? 0.0 : val;" in txt
    )
    checks["lagrangian_strata_zeta_formula"] = (
        "const double z_mid1 = cfg.z0 + cfg.lith_z_mid;" in txt
        and "const double z_mid2 = z_mid1 + cfg.lith2_z_offset;" in txt
        and "const double zeta = (ws.R[i] - ws.w_prev[i]) + ws.lith_s_bed[i] - ws.lith_plunge[i];" in txt
    )
    checks["cliff_diff_face_Sc_formula"] = (
        "const double Sc_uv = use_cliff_diff ? (0.5 * (ws.cell_Sc[u] + ws.cell_Sc[v])) : Sc;" in txt
        and "const double chi_cliff = std::clamp(ws.hard_frac[u] * cover_exp, 0.0, 1.0);" in txt
        and "ws.cell_Sc[u] = Sc_base + chi_cliff * (Sc_cliff - Sc_base);" in txt
        and "ws.cell_D0[u] = cfg.D_hill * (1.0 - (1.0 - gamma_D) * chi_cliff);" in txt
    )
    return {"pass": all(checks.values()), "checks": checks, "sizes_bytes": sizes}


# ---------------------------------------------------------------------------
# Locked PERM_4A-1 Binary Loader (Pre-Built Read-Only + Out-of-Tree Fallback)
# ---------------------------------------------------------------------------
LIBOMP_INCLUDE_CANDIDATES = (
    "/opt/homebrew/opt/libomp/include",
    "/usr/local/opt/libomp/include",
)
LIBOMP_LIB_CANDIDATES = (
    "/opt/homebrew/opt/libomp/lib",
    "/usr/local/opt/libomp/lib",
)


def _default_compiler() -> str:
    env_cxx = os.environ.get("CXX")
    if env_cxx:
        return env_cxx
    if platform.system() == "Darwin" and Path("/usr/bin/clang++").exists():
        return "/usr/bin/clang++"
    for cand in ("clang++", "g++", "c++"):
        found = shutil.which(cand)
        if found:
            return found
    raise GuardError("No C++17 compiler found")


def _lib_suffix() -> str:
    sys_name = platform.system()
    if sys_name == "Darwin":
        return ".dylib"
    if sys_name == "Windows":
        return ".dll"
    return ".so"


def _find_libomp() -> tuple[str, str]:
    inc_dir = os.environ.get("LIBOMP_INCLUDE")
    lib_dir = os.environ.get("LIBOMP_LIB")
    if not inc_dir:
        for cand in LIBOMP_INCLUDE_CANDIDATES:
            if (Path(cand) / "omp.h").is_file():
                inc_dir = cand
                break
    if not lib_dir:
        for cand in LIBOMP_LIB_CANDIDATES:
            if (Path(cand) / "libomp.dylib").is_file() or (Path(cand) / "libomp.so").is_file():
                lib_dir = cand
                break
    if not inc_dir or not lib_dir:
        raise GuardError("OpenMP runtime (libomp) not found")
    return inc_dir, lib_dir


def _build_compile_command(src_cpp: Path, out_lib: Path) -> list[str]:
    cxx = _default_compiler()
    cmd = [
        cxx, "-O3", "-std=c++17", "-Wall", "-Wextra", "-Werror",
        "-fno-math-errno", "-fno-fast-math", "-shared", "-fPIC",
    ]
    if platform.system() == "Darwin":
        inc_dir, lib_dir = _find_libomp()
        cmd.extend([
            "-Xpreprocessor", "-fopenmp",
            f"-I{inc_dir}", f"-L{lib_dir}", "-lomp", f"-Wl,-rpath,{lib_dir}",
        ])
    else:
        cmd.append("-fopenmp")
    cmd.extend([str(src_cpp), "-o", str(out_lib)])
    return cmd


def ensure_perm4a1_dylib(
    *,
    allow_build: bool = False,
    force_rebuild: bool = False,
    build_dir: Path = BUILD_DIR,
    phase3_dir: Path = PHASE3_DIR,
) -> dict[str, Any]:
    """Reuse verified pre-built CP117-C R2 binary read-only, check BUILD_DIR (NB-1), or build out-of-tree."""
    p3 = Path(phase3_dir)
    src_pin = PINNED_UPSTREAM_12["PERM4A1_SOURCE_CPP"]
    bld_pin = PINNED_UPSTREAM_12["PERM4A1_BUILDER_PY"]
    pre_pin = PINNED_UPSTREAM_12["CP117C_R2_PERM4A1_DYLIB"]
    _verify_one_pin(p3, "PERM4A1_SOURCE_CPP", src_pin)
    _verify_one_pin(p3, "PERM4A1_BUILDER_PY", bld_pin)

    prebuilt_fp = (p3 / pre_pin["rel_path"]).resolve()
    if not force_rebuild and prebuilt_fp.is_file() and not prebuilt_fp.is_symlink():
        sz = prebuilt_fp.stat().st_size
        sh = sha256_file(prebuilt_fp)
        if sz != int(pre_pin["bytes"]) or sh != str(pre_pin["sha256"]):
            raise GuardError(f"Pre-built PERM_4A-1 binary SHA/size mismatch: bytes={sz}, sha256={sh}")
        return {
            "source_mode": "VERIFIED_PREBUILT_READONLY",
            "src_name": "space_lem_v2_fv.cpp",
            "src_sha256": src_pin["sha256"],
            "dylib_path": str(prebuilt_fp),
            "dylib_rel_path": to_repo_rel_path(prebuilt_fp),
            "dylib_name": prebuilt_fp.name,
            "dylib_bytes": sz,
            "dylib_sha256": sh,
            "rebuilt": False,
        }

    broot = Path(build_dir).resolve()
    lib_path = broot / f"libspace_lem_v2_fv_{src_pin['sha256'][:12]}{_lib_suffix()}"
    if not force_rebuild and lib_path.is_file() and not lib_path.is_symlink():
        return {
            "source_mode": "OUT_OF_TREE_CP118C_BUILD",
            "src_name": "space_lem_v2_fv.cpp",
            "src_sha256": src_pin["sha256"],
            "dylib_path": str(lib_path),
            "dylib_rel_path": to_repo_rel_path(lib_path),
            "dylib_name": lib_path.name,
            "dylib_bytes": lib_path.stat().st_size,
            "dylib_sha256": sha256_file(lib_path),
            "rebuilt": False,
        }

    if not allow_build:
        raise GuardError("Neither pre-built CP117C binary nor local BUILD_DIR binary found and allow_build=False")

    src_cpp = (p3 / src_pin["rel_path"]).resolve()
    if (
        src_cpp.parent in (broot, *broot.parents)
        or CP117C_R2_DIR.resolve() in (broot, *broot.parents)
        or CP118B_R2_DIR.resolve() in (broot, *broot.parents)
    ):
        raise GuardError(f"Refusing build outside CP118-C package: {broot.name}")
    broot.mkdir(parents=True, exist_ok=True)
    tmp_out = broot / f".tmp_fv_{os.getpid()}{_lib_suffix()}"
    proc = subprocess.run(_build_compile_command(src_cpp, tmp_out), capture_output=True, text=True)
    if proc.returncode != 0 or proc.stderr.strip() or proc.stdout.strip():
        if tmp_out.exists():
            tmp_out.unlink()
        raise GuardError(f"Out-of-tree compile failed (rc={proc.returncode}): {proc.stderr} {proc.stdout}")
    os.chmod(tmp_out, 0o755)
    os.replace(tmp_out, lib_path)
    return {
        "source_mode": "OUT_OF_TREE_CP118C_BUILD",
        "src_name": "space_lem_v2_fv.cpp",
        "src_sha256": src_pin["sha256"],
        "dylib_path": str(lib_path),
        "dylib_rel_path": to_repo_rel_path(lib_path),
        "dylib_name": lib_path.name,
        "dylib_bytes": lib_path.stat().st_size,
        "dylib_sha256": sha256_file(lib_path),
        "rebuilt": True,
    }


# ---------------------------------------------------------------------------
# Deterministic Track 2 Pink-Noise Initial Conditions (s_1, s_2, s_3; 0% B0)
# ---------------------------------------------------------------------------
def generate_pink_noise_ic(
    seed_id: str,
    nx: int = 240,
    ny: int = 240,
    dx: float = DX_M,
) -> tuple[np.ndarray, dict[str, Any]]:
    if seed_id not in TRACK2_SEED_DEFS:
        raise GuardError(f"Unknown Track 2 seed_id: {seed_id!r}")
    sd = TRACK2_SEED_DEFS[seed_id]
    seed_u32 = int(hashlib.sha256(sd["tag"].encode("utf-8")).hexdigest()[:8], 16)
    if seed_u32 != int(sd["seed_uint32"]):
        raise GuardError(f"Pink-noise seed tag hash mismatch for {seed_id}")
    rng = np.random.default_rng(np.random.PCG64(seed_u32))
    white = rng.standard_normal((ny, nx))
    F = np.fft.fft2(white)
    fx = np.fft.fftfreq(nx, d=dx)[None, :]
    fy = np.fft.fftfreq(ny, d=dx)[:, None]
    fr = np.hypot(fx, fy)
    mask = (fr >= 1.0 / 1500.0) & (fr <= 1.0 / 250.0)
    F_filt = np.zeros_like(F)
    F_filt[mask] = F[mask] / fr[mask]
    z0 = np.fft.ifft2(F_filt).real
    jj, ii = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    d_edge = np.minimum(np.minimum(ii, nx - 1 - ii), np.minimum(jj, ny - 1 - jj)) * dx
    w = np.where(d_edge < 100.0, 0.5 * (1.0 - np.cos(math.pi * d_edge / 100.0)), 1.0)
    c_w = float(np.sum((z0 * w)[1:-1, 1:-1]) / np.sum(w[1:-1, 1:-1]))
    z = (z0 - c_w) * w
    z = z * (0.75 / float(np.std(z[1:-1, 1:-1])))
    z[0, :] = z[-1, :] = z[:, 0] = z[:, -1] = 0.0
    z = np.ascontiguousarray(z, dtype=np.float64)
    sh = sha256_bytes(z.tobytes())
    n_modes = int(np.sum(mask))
    if nx == 240 and ny == 240:
        if sh != sd["verified_sha256_240"] or n_modes != int(sd["expected_modes_240"]):
            raise GuardError(f"Pink-noise 240x240 SHA-256/mode mismatch for {seed_id}")
    return z, {"sha256": sh, "n_modes": n_modes, "seed_uint32": seed_u32}


# ---------------------------------------------------------------------------
# Base SimConfig / FVConfig Builders & Preregistered 37-Run Matrix
# ---------------------------------------------------------------------------
def _zero_v2_cfg() -> dict[str, Any]:
    cfg: dict[str, Any] = {}
    for name, ft in V2_SIMCONFIG_FIELDS:
        if hasattr(ft, "_length_"):
            cfg[name] = [0 if ft._type_ is _I else 0.0 for _ in range(ft._length_)]
        else:
            cfg[name] = 0 if ft is _I else 0.0
    return cfg


def build_fv_cfg(
    *,
    fv_mesh_seed: int = TRACK1_MESH_SEED,
    fv_domain_shape: int = 0,
    fv_lloyd_iters: int = 2,
    fv_strang_split: int = 1,
    fv_n_threads: int = 1,
    fv_r_min_frac: float = 0.80,
    fv_disk_radius_m: float = 0.0,
) -> dict[str, Any]:
    return {
        "fv_domain_shape": int(fv_domain_shape),
        "fv_mesh_seed": int(fv_mesh_seed),
        "fv_lloyd_iters": int(fv_lloyd_iters),
        "fv_strang_split": int(fv_strang_split),
        "fv_n_threads": int(fv_n_threads),
        "fv_reserved": 0,
        "fv_r_min_frac": float(fv_r_min_frac),
        "fv_disk_radius_m": float(fv_disk_radius_m),
    }


def _cfg_digest(cfg: Mapping[str, Any], fv_cfg: Mapping[str, Any]) -> str:
    payload = {"cfg": dict(cfg), "fv_cfg": dict(fv_cfg)}
    return sha256_bytes(dumps_strict(payload).encode("utf-8"))[:16]


def build_track1_regime_p_base_cfg(
    site_id: str,
    site_entries: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    sid = enforce_valid_site(site_id, "build_track1_regime_p_base_cfg")
    entries = dict(site_entries) if site_entries is not None else load_frozen_manifest_9site()
    entry = entries[sid]
    pr = entry["prelocked_priors"]
    ny, nx = int(entry["grid_shape_ny_nx"][0]), int(entry["grid_shape_ny_nx"][1])
    z_out = float(entry["z_outlet_m"])
    z0_pin = z_out if abs(z_out) > 1e-12 else 1.0

    cfg = _zero_v2_cfg()
    cfg.update({
        "nx": nx, "ny": ny, "dx": DX_M, "dy": DY_M,
        "n_steps": int(pr["T1_n_steps"]),
        "duration_yr": float(pr["T1_T_kyr"]) * 1.0e3,
        "outlet_mask": 15, "bc_mode": 0, "routing_mode": 2, "mfd_p": 2.0,
        "z0": z0_pin, "H0": 0.0, "runoff_r": 1.0,
        "K_r": float(pr["T1_K_r"]), "K_s": float(pr["T1_K_s"]),
        "m_exp": 0.50, "V_settle": 1.00, "H_star": 0.50, "phi": 0.30, "F_f": 0.20,
        "A_crit": 0.0, "space_gs_iters": 6,
        "D_hill": float(pr["T1_D_hill"]), "S_crit": float(pr["T1_S_crit"]),
        "alpha_crit": 0.92, "diff_2d_iso": 1, "mech_id": 5,
        "uniform_U": float(pr["U_lit_mm_yr"]) * 1.0e-3,
        "record_stride": 0, "lith_mode": 0, "lith_K_ratio": 1.0,
        "omega_crit": 0.0, "S_cliff": 1.55, "cliff_D_gamma": 0.25,
        "joint_amp": 0.0, "strang_split": 1, "omp_threads": 1,
    })
    return cfg


def build_track2_regime_p_base_cfg(
    site_id: str,
    site_entries: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    sid = enforce_valid_site(site_id, "build_track2_regime_p_base_cfg")
    entries = dict(site_entries) if site_entries is not None else load_frozen_manifest_9site()
    entry = entries[sid]
    pr = entry["prelocked_priors"]

    cfg = _zero_v2_cfg()
    cfg.update({
        "nx": 240, "ny": 240, "dx": DX_M, "dy": DY_M,
        "n_steps": int(pr["T2_n_steps"]),
        "duration_yr": float(pr["T2_T_Myr"]) * 1.0e6,
        "outlet_mask": 15, "bc_mode": 0, "routing_mode": 2, "mfd_p": 2.0,
        "z0": 0.0, "H0": 0.0, "runoff_r": 1.0,
        "K_r": float(pr["T2_K_r"]), "K_s": float(pr["T2_K_s"]),
        "m_exp": 0.43, "V_settle": 0.85, "H_star": 0.50, "phi": 0.30, "F_f": 0.20,
        "A_crit": 0.0, "space_gs_iters": 6,
        "D_hill": float(pr["T2_D_hill"]), "S_crit": float(pr["T2_S_crit"]),
        "alpha_crit": 0.92, "diff_2d_iso": 1, "mech_id": 5,
        "uniform_U": float(pr["U_lit_mm_yr"]) * 1.0e-3,
        "record_stride": 0, "lith_mode": 0, "lith_K_ratio": 1.0,
        "omega_crit": 0.0, "S_cliff": 1.55, "cliff_D_gamma": 0.25,
        "joint_amp": 0.0, "strang_split": 1, "omp_threads": 1,
    })
    return cfg


# Realistic empirical timing/size estimates calibrated directly from CP117-C & CP118-B receipts
_EST_T1_ULOW_WALL_S: dict[str, float] = {
    "S1": 53.2, "S2": 65.0, "S3": 145.0, "S4": 139.1,
    "S5": 65.0, "S6": 50.0, "S7": 315.0, "S8": 220.8, "S9": 85.0,
}
_EST_T1_NPZ_BYTES: dict[str, int] = {
    "S1": 656000, "S2": 592000, "S3": 1195000, "S4": 1278000,
    "S5": 645000, "S6": 520000, "S7": 1690000, "S8": 1380000, "S9": 890000,
}
_EST_T2_KFV072_WALL_S: dict[str, float] = {
    "S1": 734.0, "S2": 865.0, "S3": 795.0, "S4": 665.0,
    "S5_S6_SHARED": 605.0, "S7": 720.0, "S8": 766.0, "S9": 565.0,
}
_EST_S4_PIVOT_WALL_S: dict[str, float] = {
    "S4_LITH2_MILD40": 720.0,
    "S4_LITH2_MILD50": 710.0,
    "S4_LITH1_MIDBENCH": 695.0,
    "S4_MILD_NC_BURIED": 620.0,
}


def build_s4_strat_pivot_arms(
    site_entries: Mapping[str, Mapping[str, Any]] | None = None,
    *,
    site_id: str = "S4",
) -> list[dict[str, Any]]:
    """Build strictly separated 4-arm DEV-3 S4 mild-stratigraphy pivot (Block S4-STRAT-R2, S4 ONLY)."""
    sid = enforce_s4_pivot_only(site_id, "build_s4_strat_pivot_arms")
    entries = dict(site_entries) if site_entries is not None else load_frozen_manifest_9site()
    base = build_track2_regime_p_base_cfg(sid, entries)
    fv_1001 = build_fv_cfg(fv_mesh_seed=TRACK2_SEED_DEFS["s_1"]["fv_mesh_seed"])
    ut_m = base["uniform_U"] * base["duration_yr"]  # 562.5 m
    if not math.isclose(ut_m, 562.5, rel_tol=1e-12):
        raise GuardError(f"Expected S4 Track 2 U*T == 562.5 m, got {ut_m}")

    specs: list[tuple[str, str, str, str, dict[str, Any]]] = [
        (
            "S4_LITH2_MILD40",
            "S4-LITH2-MILD40",
            "stratigraphy",
            "Mild 2-bed strata: K_shale=1.35x, D=0.60x, Bed 1 z_T=135 m (thick 40 m, ratio 0.40), Bed 2 z_T=55 m (thick 20 m, ratio 0.45), S_cliff=0.95, gamma=0.45",
            {
                "K_r": 1.35 * base["K_r"],
                "K_s": 1.80 * (1.35 * base["K_r"]),
                "D_hill": 0.60 * base["D_hill"],
                "S_crit": 0.78,
                "lith_mode": 2, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
                "lith_z_mid": 135.0 - ut_m,     # -427.5 m
                "lith_thick": 40.0, "lith_K_ratio": 0.40,
                "lith2_z_offset": -80.0,        # z_T = 55.0 m
                "lith2_thick": 20.0, "lith2_K_ratio": 0.45,
                "lith_trans_w": 12.0, "lith_log_blend": 1,
                "cliff_diff_enable": 1, "S_cliff": 0.95, "cliff_D_gamma": 0.45,
            },
        ),
        (
            "S4_LITH2_MILD50",
            "S4-LITH2-MILD50",
            "stratigraphy",
            "Milder 2-bed strata: K_shale=1.25x, D=0.55x, Bed 1 z_T=135 m (thick 40 m, ratio 0.50), Bed 2 z_T=55 m (thick 20 m, ratio 0.55), S_cliff=0.95, gamma=0.50",
            {
                "K_r": 1.25 * base["K_r"],
                "K_s": 1.80 * (1.25 * base["K_r"]),
                "D_hill": 0.55 * base["D_hill"],
                "S_crit": 0.78,
                "lith_mode": 2, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
                "lith_z_mid": 135.0 - ut_m,     # -427.5 m
                "lith_thick": 40.0, "lith_K_ratio": 0.50,
                "lith2_z_offset": -80.0,        # z_T = 55.0 m
                "lith2_thick": 20.0, "lith2_K_ratio": 0.55,
                "lith_trans_w": 12.0, "lith_log_blend": 1,
                "cliff_diff_enable": 1, "S_cliff": 0.95, "cliff_D_gamma": 0.50,
            },
        ),
        (
            "S4_LITH1_MIDBENCH",
            "S4-LITH1-MIDBENCH",
            "stratigraphy",
            "Pre-breached mid-wall sandstone bench (NB-A3): K_shale=1.30x, D=0.55x, z_T=105 m (thick 45 m -> [82.5, 127.5] m, top shale), ratio 0.35, S_cliff=0.95, gamma=0.45",
            {
                "K_r": 1.30 * base["K_r"],
                "K_s": 1.80 * (1.30 * base["K_r"]),
                "D_hill": 0.55 * base["D_hill"],
                "S_crit": 0.78,
                "lith_mode": 1, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
                "lith_z_mid": 105.0 - ut_m,     # -457.5 m
                "lith_thick": 45.0, "lith_K_ratio": 0.35,
                "lith_trans_w": 12.0, "lith_log_blend": 1,
                "cliff_diff_enable": 1, "S_cliff": 0.95, "cliff_D_gamma": 0.45,
            },
        ),
        (
            "S4_MILD_NC_BURIED",
            "S4-MILD-NC-BURIED",
            "negative_control",
            "Matched buried host negative control: exact S4_LITH2_MILD40 host except lith_z_mid=-900.0 m (z_T=-337.5 m, hard_frac < 1e-8)",
            {
                "K_r": 1.35 * base["K_r"],
                "K_s": 1.80 * (1.35 * base["K_r"]),
                "D_hill": 0.60 * base["D_hill"],
                "S_crit": 0.78,
                "lith_mode": 2, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
                "lith_z_mid": -900.0,           # z_T = -337.5 m (strictly buried)
                "lith_thick": 40.0, "lith_K_ratio": 0.40,
                "lith2_z_offset": -80.0,        # z_T = -417.5 m
                "lith2_thick": 20.0, "lith2_K_ratio": 0.45,
                "lith_trans_w": 12.0, "lith_log_blend": 1,
                "cliff_diff_enable": 1, "S_cliff": 0.95, "cliff_D_gamma": 0.45,
            },
        ),
    ]

    out: list[dict[str, Any]] = []
    for arm_id, disp, role, desc, upd in specs:
        c = dict(base)
        c.update(upd)
        fv = dict(fv_1001)
        out.append({
            "run_id": arm_id,
            "arm_id": arm_id,
            "display_label": disp,
            "wave": "wave1b-s4-pivot",
            "track": "TRACK2_B9_NEARFLAT",
            "block": "S4-STRAT-R2",
            "scoreboard_lane": LANE_S4_PIVOT_SEPARATED,
            "realization_id": arm_id,
            "site_id": "S4",
            "scored_sites": ["S4"],
            "split_group": "DEV-3",
            "seed_id": "s_1",
            "fv_mesh_seed": int(fv["fv_mesh_seed"]),
            "role": role,
            "is_stratified": True,
            "s_crit_eff": max(float(c["S_crit"]), float(c["S_cliff"])),
            "description": desc,
            "cfg": c,
            "fv_cfg": fv,
            "cfg_hash": _cfg_digest(c, fv),
            "est_wall_s": _EST_S4_PIVOT_WALL_S[arm_id],
            "est_npz_bytes": 820000,
        })
    return out


def build_all_37_runs(
    site_entries: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build exact preregistered 37-run offline matrix (9 T1 + 24 T2 + 4 separated S4 pivot)."""
    entries = dict(site_entries) if site_entries is not None else load_frozen_manifest_9site()
    runs: list[dict[str, Any]] = []

    # Part 1 — Locked 9-Site Track 1 Retest (CP118C-T1-ULOW, 9 runs, wave1-t1)
    fv_1001 = build_fv_cfg(fv_mesh_seed=TRACK1_MESH_SEED)
    for sid in ALL_9_SITES:
        c = build_track1_regime_p_base_cfg(sid, entries)
        c["uniform_U"] *= 0.50
        c["K_r"] *= 1.25
        c["K_s"] *= 1.25
        c["D_hill"] *= 0.40
        c["omega_crit"] = 0.50 * (c["uniform_U"] / c["K_r"])
        rid = f"CP118C_T1_ULOW_{sid}"
        fv = dict(fv_1001)
        runs.append({
            "run_id": rid,
            "arm_id": rid,
            "display_label": f"CP118C-T1-ULOW ({sid})",
            "wave": "wave1-t1",
            "track": "TRACK1_B9_DEM_RECON",
            "block": "CP118C-T1-ULOW",
            "scoreboard_lane": LANE_T1_9SITE,
            "realization_id": sid,
            "site_id": sid,
            "scored_sites": [sid],
            "split_group": SITE_SPLIT_GROUP[sid],
            "seed_id": None,
            "fv_mesh_seed": TRACK1_MESH_SEED,
            "role": "locked_retest",
            "is_stratified": False,
            "s_crit_eff": float(c["S_crit"]),
            "description": "Locked DEV-3 T1-REGD-ULOW rule: U=0.50x, K=1.25x, D=0.40x, omega_crit=0.50*(U_eff/K_r_eff)",
            "cfg": c,
            "fv_cfg": fv,
            "cfg_hash": _cfg_digest(c, fv),
            "est_wall_s": _EST_T1_ULOW_WALL_S[sid],
            "est_npz_bytes": _EST_T1_NPZ_BYTES[sid],
        })

    # Part 2 — Locked 9-Site Track 2 Uniform-Rock Retest (CP118C-T2-KFV072, 24 runs: 8 realizations x 3 seeds)
    for real_id, scored_sites, wave_name in T2_REALIZATION_ORDER:
        rep_sid = scored_sites[0]
        base = build_track2_regime_p_base_cfg(rep_sid, entries)
        for seed_id in TRACK2_SEEDS:
            c = dict(base)
            c["K_r"] *= 0.72
            c["K_s"] = 1.80 * c["K_r"]
            fv_seed = int(TRACK2_SEED_DEFS[seed_id]["fv_mesh_seed"])
            fv = build_fv_cfg(fv_mesh_seed=fv_seed)
            rid = f"CP118C_T2_KFV072_{real_id}_{seed_id}"
            runs.append({
                "run_id": rid,
                "arm_id": rid,
                "display_label": f"CP118C-T2-KFV072 ({real_id}, {seed_id})",
                "wave": wave_name,
                "track": "TRACK2_B9_NEARFLAT",
                "block": "CP118C-T2-KFV072",
                "scoreboard_lane": LANE_T2_9SITE_UNIFORM,
                "realization_id": real_id,
                "site_id": rep_sid,
                "scored_sites": list(scored_sites),
                "split_group": SITE_SPLIT_GROUP[rep_sid],
                "seed_id": seed_id,
                "fv_mesh_seed": fv_seed,
                "role": "locked_retest",
                "is_stratified": False,
                "s_crit_eff": float(c["S_crit"]),
                "description": "Locked DEV-3 T2-REGD-KFV072 rule: K_r=0.72x prior, K_s=1.80*K_r, uniform lith_mode=0",
                "cfg": c,
                "fv_cfg": fv,
                "cfg_hash": _cfg_digest(c, fv),
                "est_wall_s": _EST_T2_KFV072_WALL_S[real_id],
                "est_npz_bytes": 820000,
            })

    # Part 3 — Strictly Separated DEV-3 S4 Mild-Stratigraphy Pivot (Block S4-STRAT-R2, 4 runs, wave1b-s4-pivot)
    runs.extend(build_s4_strat_pivot_arms(entries))

    ids = [r["run_id"] for r in runs]
    if len(runs) != 37 or len(set(ids)) != 37:
        raise GuardError(f"Expected 37 unique runs, got total={len(runs)}, unique={len(set(ids))}")
    return runs


# ---------------------------------------------------------------------------
# Exact BENCH-9SITE-V1 / CP118-B Operators & Local Per-Cell face_Sc Guard
# ---------------------------------------------------------------------------
SQRT2 = math.sqrt(2.0)
D8_DIRS: tuple[tuple[int, int, float], ...] = (
    (0, 1, 1.0), (-1, 1, SQRT2), (-1, 0, 1.0), (-1, -1, SQRT2),
    (0, -1, 1.0), (1, -1, SQRT2), (1, 0, 1.0), (1, 1, SQRT2),
)
EMERGENT_MIN_AREA_KM2 = 2.0
EMERGENT_SUB1_RELIEF_MIN_KM2 = 3.0


def compute_ring_err_m(eta: np.ndarray, ref_ic: np.ndarray) -> float:
    top = np.max(np.abs(eta[0, :] - ref_ic[0, :]))
    bot = np.max(np.abs(eta[-1, :] - ref_ic[-1, :]))
    lft = np.max(np.abs(eta[:, 0] - ref_ic[:, 0]))
    rgt = np.max(np.abs(eta[:, -1] - ref_ic[:, -1]))
    return float(max(top, bot, lft, rgt))


def compute_local_cell_sc_grid(
    eta: np.ndarray,
    H: np.ndarray | None,
    cfg: Mapping[str, Any],
) -> tuple[np.ndarray, np.ndarray]:
    """
    HB-2 exact spatially local per-cell hard_frac and cell_Sc matching
    space_lem_v2_fv.cpp L2178-2219 & L2768-2801 for horizontal strata.
    For uniform lith_mode=0, hard_frac == 0 and cell_Sc == S_crit everywhere.
    """
    z = np.asarray(eta, dtype=np.float64)
    h_arr = np.zeros_like(z, dtype=np.float64) if H is None else np.asarray(H, dtype=np.float64)
    sc_base = max(1.0e-3, float(cfg.get("S_crit", 0.89)))
    lith_mode = int(cfg.get("lith_mode", 0))

    if lith_mode <= 0:
        hard_frac = np.zeros_like(z, dtype=np.float64)
    else:
        w_prev = np.zeros_like(z, dtype=np.float64)
        if int(cfg.get("mech_id", 5)) == 5:
            ut_m = float(cfg.get("uniform_U", 0.0)) * float(cfg.get("duration_yr", 0.0))
            if int(cfg.get("bc_mode", 0)) == 0:
                w_prev[1:-1, 1:-1] = ut_m
            else:
                w_prev[:, :] = ut_m
        R = z - h_arr
        zeta = R - w_prev
        inv_w = 1.0 / max(2.0, float(cfg.get("lith_trans_w", 15.0)))
        z_mid1 = float(cfg.get("z0", 0.0)) + float(cfg.get("lith_z_mid", 0.0))
        half_h1 = 0.5 * max(4.0, float(cfg.get("lith_thick", 70.0)))
        m1 = 0.5 * (
            np.tanh((zeta - (z_mid1 - half_h1)) * inv_w)
            - np.tanh((zeta - (z_mid1 + half_h1)) * inv_w)
        )
        if lith_mode >= 2:
            z_mid2 = z_mid1 + float(cfg.get("lith2_z_offset", 0.0))
            half_h2 = 0.5 * max(4.0, float(cfg.get("lith2_thick", 20.0)))
            m2 = 0.5 * (
                np.tanh((zeta - (z_mid2 - half_h2)) * inv_w)
                - np.tanh((zeta - (z_mid2 + half_h2)) * inv_w)
            )
        else:
            m2 = 0.0
        hard_frac = np.clip(m1 + m2, 0.0, 1.0)

    use_cliff = (int(cfg.get("cliff_diff_enable", 0)) != 0) and (sc_base < 1.0e4)
    if not use_cliff:
        cell_sc = np.full_like(z, sc_base, dtype=np.float64)
    else:
        s_cliff_cfg = float(cfg.get("S_cliff", 1.55))
        sc_cliff = max(sc_base, s_cliff_cfg if s_cliff_cfg > 0.0 else 1.55)
        inv_hs = 1.0 / max(1.0e-3, float(cfg.get("H_star", 0.50)))
        cover_exp = np.where(h_arr > 1.0e-15, np.exp(-h_arr * inv_hs), 1.0)
        chi_cliff = np.clip(hard_frac * cover_exp, 0.0, 1.0)
        cell_sc = sc_base + chi_cliff * (sc_cliff - sc_base)
    return cell_sc, hard_frac


def compute_local_face_steepness_stats(
    eta: np.ndarray,
    H: np.ndarray | None,
    cfg: Mapping[str, Any],
    dx: float = DX_M,
    dy: float = DY_M,
    mask: np.ndarray | None = None,
) -> dict[str, Any]:
    """HB-2 exact 4-neighbor face steepness against local face_Sc = 0.5*(cell_Sc[u] + cell_Sc[v])."""
    z = np.asarray(eta, dtype=np.float64)
    cell_sc, hard_frac = compute_local_cell_sc_grid(z, H, cfg)
    sx = np.abs(z[:, 1:] - z[:, :-1]) / float(dx)
    sy = np.abs(z[1:, :] - z[:-1, :]) / float(dy)
    face_sc_x = np.maximum(1.0e-3, 0.5 * (cell_sc[:, 1:] + cell_sc[:, :-1]))
    face_sc_y = np.maximum(1.0e-3, 0.5 * (cell_sc[1:, :] + cell_sc[:-1, :]))
    rx = sx / face_sc_x
    ry = sy / face_sc_y

    ratio4 = np.zeros_like(z, dtype=np.float64)
    ratio4[:, :-1] = np.maximum(ratio4[:, :-1], rx)
    ratio4[:, 1:] = np.maximum(ratio4[:, 1:], rx)
    ratio4[:-1, :] = np.maximum(ratio4[:-1, :], ry)
    ratio4[1:, :] = np.maximum(ratio4[1:, :], ry)

    if mask is not None:
        sel = np.asarray(mask, dtype=bool)
        vals = ratio4[sel]
        hf_sel = hard_frac[sel]
    else:
        vals = ratio4[1:-1, 1:-1].ravel()
        hf_sel = hard_frac[1:-1, 1:-1].ravel()

    n_total = max(1, int(vals.size))
    n_gt_local = int(np.sum(vals > 1.0))
    return {
        "n_4nb_gt_Sc_local": n_gt_local,
        "frac_4nb_gt_Sc_local_pct": 100.0 * float(n_gt_local) / float(n_total),
        "max_s4_over_Sc_local": float(np.max(vals)) if vals.size > 0 else 0.0,
        "max_hard_frac_final": float(np.max(hf_sel)) if hf_sel.size > 0 else 0.0,
        "n_cells_checked": n_total,
    }


def compute_roering_cliff_flux_capacity_m(cfg: Mapping[str, Any]) -> float:
    """Exact linearized Roering cap flux length q(S_cliff)/U (space_lem_v2_fv.cpp L300-305)."""
    alpha = float(cfg.get("alpha_crit", 0.92))
    om_a2 = 1.0 - alpha * alpha
    inv_a2 = 1.0 / om_a2
    k_lin = alpha * inv_a2 + (1.0 + alpha * alpha) * (inv_a2 * inv_a2) * (1.0 - alpha)
    d_cliff = float(cfg["D_hill"]) * float(cfg.get("cliff_D_gamma", 1.0))
    s_cliff = float(cfg.get("S_cliff", cfg["S_crit"]))
    u_val = float(cfg["uniform_U"])
    if u_val <= 0.0:
        return float("inf")
    return (k_lin * d_cliff * s_cliff) / u_val


def priority_flood_eps(z: np.ndarray, eps: float = 1.0e-5) -> np.ndarray:
    z = np.ascontiguousarray(z, dtype=np.float64)
    ny, nx = z.shape
    n = ny * nx
    zl = z.ravel().tolist()
    zf = [0.0] * n
    vis = bytearray(n)
    heap: list[tuple[float, int, int, int]] = []
    for r in range(ny):
        cols = range(nx) if (r == 0 or r == ny - 1) else (0, nx - 1)
        for c in cols:
            idx = r * nx + c
            zf[idx] = zl[idx]
            vis[idx] = 1
            heap.append((zl[idx], r, c, idx))
    heapq.heapify(heap)
    nbrs = tuple((dr, dc, eps * df) for dr, dc, df in D8_DIRS)
    pop = heapq.heappop
    push = heapq.heappush
    ny1, nx1 = ny - 1, nx - 1
    while heap:
        zu, r, c, _ = pop(heap)
        for dr, dc, se in nbrs:
            nr = r + dr
            nc = c + dc
            if 0 <= nr <= ny1 and 0 <= nc <= nx1:
                ni = nr * nx + nc
                if not vis[ni]:
                    vis[ni] = 1
                    zc = zl[ni]
                    zm = zu + se
                    if zc < zm:
                        zc = zm
                    zf[ni] = zc
                    push(heap, (zc, nr, nc, ni))
    return np.asarray(zf, dtype=np.float64).reshape(ny, nx)


def d8_topology(z: np.ndarray, dx: float = DX_M) -> dict[str, Any]:
    z = np.ascontiguousarray(z, dtype=np.float64)
    zf = priority_flood_eps(z)
    ny, nx = zf.shape
    best_s = np.zeros((ny - 2, nx - 2), dtype=np.float64)
    best_k = np.full((ny - 2, nx - 2), -1, dtype=np.int64)
    zc = zf[1:-1, 1:-1]
    for k, (dr, dc, df) in enumerate(D8_DIRS):
        zn = zf[1 + dr : ny - 1 + dr, 1 + dc : nx - 1 + dc]
        s = (zc - zn) / (dx * df)
        better = s > best_s
        best_s = np.where(better, s, best_s)
        best_k = np.where(better, k, best_k)
    dr_l = np.array([d[0] for d in D8_DIRS], dtype=np.int64)
    dc_l = np.array([d[1] for d in D8_DIRS], dtype=np.int64)
    df_l = np.array([d[2] for d in D8_DIRS], dtype=np.float64)
    valid = best_k >= 0
    ks = np.where(valid, best_k, 0)
    rr = np.arange(1, ny - 1)[:, None] + dr_l[ks]
    cc = np.arange(1, nx - 1)[None, :] + dc_l[ks]
    recv = np.full((ny, nx), -1, dtype=np.int64)
    L = np.zeros((ny, nx), dtype=np.float64)
    recv[1:-1, 1:-1] = np.where(valid, rr * nx + cc, -1)
    L[1:-1, 1:-1] = np.where(valid, dx * df_l[ks], 0.0)
    rf = recv.ravel()
    zff = zf.ravel()
    act = np.flatnonzero(rf >= 0)
    order = np.lexsort((np.arange(zff.size), -zff))
    A = np.full(zff.size, dx * dx, dtype=np.float64)
    rl = rf.tolist()
    Al = A.tolist()
    for u in order.tolist():
        v = rl[u]
        if v >= 0:
            Al[v] += Al[u]
    A = np.asarray(Al, dtype=np.float64).reshape(ny, nx)
    z_raw_f = z.ravel()
    S_d8 = np.zeros(zff.size, dtype=np.float64)
    if act.size > 0:
        v_act = rf[act]
        L_act = L.ravel()[act]
        ok_l = L_act > 0.0
        a_v = act[ok_l]
        S_d8[a_v] = np.maximum(0.0, (z_raw_f[a_v] - z_raw_f[v_act[ok_l]]) / L_act[ok_l])
    S_d8 = S_d8.reshape(ny, nx)
    return {"zf": zf, "recv": recv, "L": L, "A_m2": A, "S_d8": S_d8, "order": order}


def w1_distance_1d(u: np.ndarray, v: np.ndarray) -> float | None:
    u = np.asarray(u, dtype=np.float64).ravel()
    v = np.asarray(v, dtype=np.float64).ravel()
    if u.size == 0 or v.size == 0:
        return None
    u = np.sort(u)
    v = np.sort(v)
    all_v = np.concatenate([u, v])
    all_v.sort(kind="mergesort")
    deltas = np.diff(all_v)
    u_cdf = np.searchsorted(u, all_v[:-1], side="right") / float(u.size)
    v_cdf = np.searchsorted(v, all_v[:-1], side="right") / float(v.size)
    return float(np.sum(np.abs(u_cdf - v_cdf) * deltas))


def plane_detrend(z: np.ndarray) -> np.ndarray:
    z = np.asarray(z, dtype=np.float64)
    ny, nx = z.shape
    yy, xx = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    A = np.column_stack([np.ones(z.size, dtype=np.float64), xx.ravel(), yy.ravel()])
    coef, _, _, _ = np.linalg.lstsq(A, z.ravel(), rcond=None)
    return z - (coef[0] + coef[1] * xx + coef[2] * yy)


def compute_e_grid_iso_decomposition(z_patch: np.ndarray) -> dict[str, float | None]:
    z_det = plane_detrend(z_patch)
    h, w = z_det.shape
    if h < 8 or w < 8 or float(np.max(np.abs(z_det))) <= 1e-12:
        return {"E_grid_iso": None, "cardinal_0_90_ratio": None, "diagonal_45_135_ratio": None}
    win = np.outer(np.hanning(h), np.hanning(w))
    P = np.abs(np.fft.fft2(z_det * win)) ** 2
    fx = np.fft.fftfreq(w)[None, :]
    fy = np.fft.fftfreq(h)[:, None]
    fr = np.hypot(fx, fy)
    band = (fr >= 0.25) & (fr <= 0.50)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0

    def _ang_dist(target_deg: float) -> np.ndarray:
        d = np.abs(ang - target_deg)
        return np.minimum(d, 180.0 - d)

    m_card = band & ((_ang_dist(0.0) <= 5.0) | (_ang_dist(90.0) <= 5.0))
    m_diag = band & ((_ang_dist(45.0) <= 5.0) | (_ang_dist(135.0) <= 5.0))
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)
    grid_band = band & (d45 <= 5.0)
    n_band = int(np.sum(band))
    tot_p = float(np.sum(P[band]))
    if n_band == 0 or tot_p <= 0.0:
        return {"E_grid_iso": None, "cardinal_0_90_ratio": None, "diagonal_45_135_ratio": None}

    def _nr(mask: np.ndarray) -> float | None:
        cnt = int(np.sum(mask))
        return float((float(np.sum(P[mask])) / tot_p) / (float(cnt) / float(n_band))) if cnt > 0 else None

    return {
        "E_grid_iso": _nr(grid_band),
        "cardinal_0_90_ratio": _nr(m_card),
        "diagonal_45_135_ratio": _nr(m_diag),
    }


def compute_flute_4_8_excess(z_patch: np.ndarray, dx: float = DX_M) -> dict[str, float | None]:
    z_det = plane_detrend(z_patch)
    h, w = z_det.shape
    if h < 16 or w < 16 or float(np.max(np.abs(z_det))) <= 1e-12:
        return {"flute": None, "beta_2D": None}
    win = np.outer(np.hanning(h), np.hanning(w))
    P = np.abs(np.fft.fft2(z_det * win)) ** 2
    fx = np.fft.fftfreq(w, d=dx)[None, :]
    fy = np.fft.fftfreq(h, d=dx)[:, None]
    fr = np.hypot(fx, fy)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)
    off_axis = d45 > 5.0
    k = 2.0 * math.pi * fr
    ref_mask = off_axis & (fr >= 1.0 / 1000.0) & (fr <= 1.0 / 200.0)
    if int(np.sum(ref_mask)) < 12:
        return {"flute": None, "beta_2D": None}
    edges = np.linspace(math.log(2.0 * math.pi / 1000.0), math.log(2.0 * math.pi / 200.0), 13)
    lk_ref = np.log(k[ref_mask])
    P_ref = P[ref_mask]
    bx: list[float] = []
    by: list[float] = []
    for b in range(12):
        sel = (
            (lk_ref >= edges[b]) & (lk_ref < edges[b + 1])
            if b < 11
            else (lk_ref >= edges[b]) & (lk_ref <= edges[b + 1])
        )
        if np.any(sel):
            mp = float(np.mean(P_ref[sel]))
            if mp > 0.0:
                bx.append(float(np.mean(lk_ref[sel])))
                by.append(math.log(mp))
    if len(bx) < 3:
        return {"flute": None, "beta_2D": None}
    slope, c0 = np.polyfit(np.asarray(bx, dtype=np.float64), np.asarray(by, dtype=np.float64), 1)
    beta_2d = float(-slope)
    flute_mask = off_axis & (fr > 1.0 / 200.0) & (fr <= 1.0 / 100.0)
    if not np.any(flute_mask):
        return {"flute": None, "beta_2D": beta_2d}
    P_obs = float(np.sum(P[flute_mask]))
    P_fit = float(np.sum(np.exp(float(c0) - beta_2d * np.log(k[flute_mask]))))
    return {"flute": (P_obs / P_fit) if P_fit > 0.0 else None, "beta_2D": beta_2d}


def compute_steep_slope_count(
    eta: np.ndarray,
    dx: float,
    dy: float,
    s_crit: float,
    mask: np.ndarray | None = None,
) -> int:
    sx = np.abs(eta[:, 1:] - eta[:, :-1]) / float(dx)
    sy = np.abs(eta[1:, :] - eta[:-1, :]) / float(dy)
    s4 = np.zeros_like(eta, dtype=np.float64)
    s4[:, :-1] = np.maximum(s4[:, :-1], sx)
    s4[:, 1:] = np.maximum(s4[:, 1:], sx)
    s4[:-1, :] = np.maximum(s4[:-1, :], sy)
    s4[1:, :] = np.maximum(s4[1:, :], sy)
    thr = max(1e-3, float(s_crit))
    if mask is not None:
        return int(np.sum(s4[np.asarray(mask, dtype=bool)] > thr))
    return int(np.sum(s4[1:-1, 1:-1] > thr))


def compute_catchment_morphometrics(
    z: np.ndarray,
    topo: Mapping[str, Any],
    mask: np.ndarray,
    per_basin_masks: Sequence[np.ndarray],
    dx: float = DX_M,
) -> tuple[dict[str, Any], np.ndarray, np.ndarray]:
    z = np.asarray(z, dtype=np.float64)
    mask = np.asarray(mask, dtype=bool)
    n_cells = int(np.sum(mask))
    if n_cells == 0:
        return {
            "n_cells": 0, "area_km2": 0.0, "R_m": 0.0, "p95_minus_p05_m": None,
            "hypsometric_integral": None, "slope_q50": None, "slope_q90": None,
            "slope_IQR": None, "n_gt_1p25": 0, "Dd_km_per_km2": None,
            "valley_2edt_med_m": None, "k_sn_045_m": None, "k_sn_050_m": None, "theta": None,
        }, np.array([], dtype=np.float64), np.array([], dtype=np.float64)

    gy, gx = np.gradient(z, dx)
    cgrad = np.hypot(gx, gy)
    vals_z = z[mask]
    relief = float(np.max(vals_z) - np.min(vals_z))
    p95_p05 = float(np.percentile(vals_z, 95.0) - np.percentile(vals_z, 5.0))
    zn_parts: list[np.ndarray] = []
    for bm in per_basin_masks:
        zv = z[np.asarray(bm, dtype=bool)]
        if zv.size == 0:
            continue
        zlo = float(np.min(zv))
        rb = float(np.max(zv)) - zlo
        zn_parts.append((zv - zlo) / rb if rb > 1e-12 else np.zeros_like(zv))
    zn_pooled = np.concatenate(zn_parts) if zn_parts else np.array([], dtype=np.float64)
    hi = float(np.mean(zn_pooled)) if zn_pooled.size > 0 else None

    slp = cgrad[mask]
    s50 = float(np.median(slp))
    s90 = float(np.percentile(slp, 90.0))
    iqr = float(np.percentile(slp, 75.0) - np.percentile(slp, 25.0))
    n_gt_1p25 = int(np.sum(slp > 1.25))

    area_km2 = float(n_cells) * dx * dx / 1.0e6
    A_m2 = topo["A_m2"]
    L_m = topo["L"]
    S_d8 = topo["S_d8"]
    ch010 = mask & (A_m2 >= 0.10e6)
    dd = float(np.sum(L_m[ch010]) / 1000.0) / area_km2 if area_km2 > 0.0 else None
    edt_med = float(2.0 * np.median(ndimage.distance_transform_edt(~ch010)[mask]) * dx) if np.any(ch010) else None
    sel_k = ch010 & (S_d8 > 1.0e-4)
    ksn_045 = float(np.median(S_d8[sel_k] * (A_m2[sel_k] ** 0.45))) if np.any(sel_k) else None
    ksn_050 = float(np.median(S_d8[sel_k] * np.sqrt(A_m2[sel_k]))) if np.any(sel_k) else None
    sel_t = mask & (A_m2 >= 0.25e6) & (S_d8 > 1.0e-4)
    theta: float | None = None
    if int(np.sum(sel_t)) >= 5:
        x_t = np.log10(A_m2[sel_t])
        y_t = np.log10(S_d8[sel_t])
        if float(np.std(x_t)) > 1e-12:
            slope_t, _ = np.polyfit(x_t, y_t, 1)
            theta = float(-slope_t)

    return {
        "n_cells": n_cells, "area_km2": area_km2, "R_m": relief,
        "p95_minus_p05_m": p95_p05, "hypsometric_integral": hi,
        "slope_q50": s50, "slope_q90": s90, "slope_IQR": iqr,
        "n_gt_1p25": n_gt_1p25, "Dd_km_per_km2": dd, "valley_2edt_med_m": edt_med,
        "k_sn_045_m": ksn_045, "k_sn_050_m": ksn_050, "theta": theta,
    }, zn_pooled, slp


def extract_emergent_closed_catchments(z: np.ndarray, topo: Mapping[str, Any], dx: float = DX_M) -> dict[str, Any]:
    ny, nx = z.shape
    rf = topo["recv"].ravel().tolist()
    order = topo["order"].tolist()
    is_ring = np.zeros((ny, nx), dtype=bool)
    is_ring[0, :] = is_ring[-1, :] = is_ring[:, 0] = is_ring[:, -1] = True
    ring_f = is_ring.ravel()
    mouth_of = [-1] * (ny * nx)
    for u in reversed(order):
        if ring_f[u]:
            continue
        v = rf[u]
        if v < 0:
            continue
        mouth_of[u] = u if ring_f[v] else mouth_of[v]
    mouth_arr = np.asarray(mouth_of, dtype=np.int64).reshape(ny, nx)
    intr = ~is_ring
    uniq_m, counts = np.unique(mouth_arr[intr], return_counts=True)
    all_basins: list[tuple[int, int, int, float]] = []
    for mid, cnt in zip(uniq_m.tolist(), counts.tolist()):
        if mid < 0:
            continue
        all_basins.append((cnt, -mid, mid, float(cnt) * dx * dx / 1.0e6))
    all_basins.sort(reverse=True)
    selected: list[dict[str, Any]] = []
    selected_masks: list[np.ndarray] = []
    union_mask = np.zeros((ny, nx), dtype=bool)
    for rank_idx, (_cnt, _nmid, mid, area_km2) in enumerate(all_basins):
        if area_km2 + 1e-12 < EMERGENT_MIN_AREA_KM2:
            break
        bm = intr & (mouth_arr == mid)
        zv = z[bm]
        selected.append({"rank": rank_idx + 1, "area_km2": area_km2, "relief_m": float(np.max(zv) - np.min(zv))})
        selected_masks.append(bm)
        union_mask |= bm
    r_sub1 = selected[0]["relief_m"] if (selected and selected[0]["area_km2"] >= EMERGENT_SUB1_RELIEF_MIN_KM2) else 0.0
    return {
        "n_emergent_ge2": len(selected),
        "A_sub1_km2": selected[0]["area_km2"] if selected else 0.0,
        "R_sub1_m": r_sub1,
        "sub1_mask": selected_masks[0] if selected_masks else np.zeros((ny, nx), dtype=bool),
        "selected_masks": selected_masks,
        "union_mask": union_mask,
    }


def extract_observed_site_distributions(site_dem: Mapping[str, Any], dx: float = DX_M) -> dict[str, Any]:
    enforce_valid_site(str(site_dem["site_entry"]["site_id"]), "extract_observed_site_distributions")
    obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
    m_basin = np.asarray(site_dem["M_BASIN"], dtype=bool)
    labels = np.asarray(site_dem["M_SUB_MATCH_LABELS"], dtype=np.int8)
    sub_union = np.asarray(site_dem["M_SUB_MATCH_UNION"], dtype=bool)
    gy, gx = np.gradient(obs, dx)
    cgrad = np.hypot(gx, gy)

    sub_ids = sorted(int(x) for x in np.unique(labels) if int(x) > 0)
    zn_sub_parts: list[np.ndarray] = []
    slp_sub_parts: list[np.ndarray] = []
    for sub_id in sub_ids:
        sm = labels == sub_id
        zv = obs[sm]
        if zv.size == 0:
            continue
        zlo = float(np.min(zv))
        rb = float(np.max(zv)) - zlo
        zn_sub_parts.append((zv - zlo) / rb if rb > 1e-12 else np.zeros_like(zv))
        slp_sub_parts.append(cgrad[sm])
    if not zn_sub_parts:
        zv = obs[sub_union]
        zlo = float(np.min(zv))
        rb = float(np.max(zv)) - zlo
        zn_sub = (zv - zlo) / rb if rb > 1e-12 else np.zeros_like(zv)
        slp_sub = cgrad[sub_union]
        zn_sub_parts = [zn_sub]
        slp_sub_parts = [slp_sub]
    else:
        zn_sub = np.concatenate(zn_sub_parts)
        slp_sub = np.concatenate(slp_sub_parts)

    zv_b = obs[m_basin]
    zlo_b = float(np.min(zv_b))
    rb_b = float(np.max(zv_b)) - zlo_b
    zn_b = (zv_b - zlo_b) / rb_b if rb_b > 1e-12 else np.zeros_like(zv_b)
    slp_b = cgrad[m_basin]
    return {
        "sub_z_norm": zn_sub, "sub_slope": slp_sub,
        "per_sub_z_norm": zn_sub_parts, "per_sub_slope": slp_sub_parts,
        "basin_z_norm": zn_b, "basin_slope": slp_b, "cgrad_2d": cgrad,
    }


def _channel_f1_and_chamfer(
    sim_ch: np.ndarray,
    obs_ch: np.ndarray,
    mask: np.ndarray,
    *,
    tol_cells: int = 2,
    dx: float = DX_M,
) -> dict[str, float | int | None]:
    m = np.asarray(mask, dtype=bool)
    s_in = np.asarray(sim_ch, dtype=bool) & m
    o_in = np.asarray(obs_ch, dtype=bool) & m
    ns = int(np.sum(s_in))
    no = int(np.sum(o_in))
    if ns == 0 or no == 0:
        return {"P50": 0.0, "R50": 0.0, "F1_50m": 0.0, "Chamfer_m": None, "n_sim_ch": ns, "n_obs_ch": no}
    d_to_obs = ndimage.distance_transform_edt(~o_in)
    d_to_sim = ndimage.distance_transform_edt(~s_in)
    P = float(np.sum(s_in & (d_to_obs <= tol_cells))) / float(ns)
    R = float(np.sum(o_in & (d_to_sim <= tol_cells))) / float(no)
    F1 = 0.0 if (P + R) <= 0.0 else (2.0 * P * R / (P + R))
    chamfer = 0.5 * (float(np.mean(d_to_obs[s_in])) + float(np.mean(d_to_sim[o_in]))) * float(dx)
    return {"P50": P, "R50": R, "F1_50m": F1, "Chamfer_m": chamfer, "n_sim_ch": ns, "n_obs_ch": no}


def _track1_basin_spectral_metrics(
    z: np.ndarray,
    ic_bc: np.ndarray,
    obs: np.ndarray,
    m_basin: np.ndarray,
    dx: float = DX_M,
) -> dict[str, float | None]:
    rows, cols = np.where(m_basin)
    rmin, rmax = int(rows.min()), int(rows.max())
    cmin, cmax = int(cols.min()), int(cols.max())
    diff_sim = z[rmin : rmax + 1, cmin : cmax + 1] - ic_bc[rmin : rmax + 1, cmin : cmax + 1]
    diff_obs = obs[rmin : rmax + 1, cmin : cmax + 1] - ic_bc[rmin : rmax + 1, cmin : cmax + 1]
    h, w = diff_sim.shape
    fx = np.fft.fftfreq(w)[None, :]
    fy = np.fft.fftfreq(h)[:, None]
    fr = np.hypot(fx, fy)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)

    band_2_4 = (fr >= 0.25) & (fr <= 0.50)
    grid_2_4 = band_2_4 & (d45 <= 5.0)
    band_4_8 = (fr >= 0.125) & (fr < 0.25)
    off_4_8 = band_4_8 & (d45 > 5.0)

    win = np.outer(np.hanning(h), np.hanning(w))
    e_iso: float | None = None
    flute_ratio: float | None = None
    if float(np.max(np.abs(diff_sim))) > 1e-12:
        P_sim = np.abs(np.fft.fft2((diff_sim - float(np.mean(diff_sim))) * win)) ** 2
        n_b = int(np.sum(band_2_4))
        n_g = int(np.sum(grid_2_4))
        tot_p = float(np.sum(P_sim[band_2_4]))
        if n_b > 0 and n_g > 0 and tot_p > 0.0:
            e_iso = (float(np.sum(P_sim[grid_2_4])) / tot_p) / (float(n_g) / float(n_b))
        P_obs = np.abs(np.fft.fft2((diff_obs - float(np.mean(diff_obs))) * win)) ** 2
        p_obs_off = float(np.sum(P_obs[off_4_8]))
        if p_obs_off > 0.0:
            flute_ratio = float(np.sum(P_sim[off_4_8])) / p_obs_off

    psd_info = compute_flute_4_8_excess(z[rmin : rmax + 1, cmin : cmax + 1], dx=dx)
    return {"E_grid_iso_basin": e_iso, "flute_4_8": flute_ratio, "psd_beta_2d": psd_info["beta_2D"]}


def evaluate_track1_b0_baseline(site_dem: Mapping[str, Any], dx: float = DX_M) -> dict[str, Any]:
    entry = site_dem["site_entry"]
    sid = enforce_valid_site(str(entry["site_id"]), "evaluate_track1_b0_baseline")
    obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
    ic_bc = np.asarray(site_dem["IC_BC"], dtype=np.float64)
    m_basin = np.asarray(site_dem["M_BASIN"], dtype=bool)
    obs_dd_ch = np.asarray(site_dem["OBS_DD_CH"], dtype=bool)
    obs_main_ch = np.asarray(site_dem["OBS_MAIN_CH"], dtype=bool)
    mb_info = entry["morphometry"]["M_BASIN"]
    r_obs = float(mb_info["R_basin_m"])

    diff = ic_bc[m_basin] - obs[m_basin]
    rmse_b0 = float(np.sqrt(np.mean(diff * diff)))
    mae_b0 = float(np.mean(np.abs(diff)))
    bias_b0 = float(np.mean(diff))
    rel_rmse_b0 = 100.0 * rmse_b0 / r_obs if r_obs > 1e-12 else 0.0

    gy_o, gx_o = np.gradient(obs, dx)
    slp_o = np.hypot(gx_o, gy_o)[m_basin]
    gy_b, gx_b = np.gradient(ic_bc, dx)
    slp_b = np.hypot(gx_b, gy_b)[m_basin]
    slope_rmse_b0 = float(np.sqrt(np.mean((slp_b - slp_o) ** 2)))

    topo_b0 = d8_topology(ic_bc, dx=dx)
    ch_b0_dd = (topo_b0["A_m2"] >= 0.10e6) & m_basin
    ch_b0_main = (topo_b0["A_m2"] >= 0.25e6) & m_basin
    dd_stats = _channel_f1_and_chamfer(ch_b0_dd, obs_dd_ch, m_basin, tol_cells=2, dx=dx)
    main_stats = _channel_f1_and_chamfer(ch_b0_main, obs_main_ch, m_basin, tol_cells=2, dx=dx)

    zv_o = obs[m_basin]
    zv_b = ic_bc[m_basin]
    zn_o = (zv_o - float(np.min(zv_o))) / max(1e-12, float(np.max(zv_o) - np.min(zv_o)))
    zn_b = (zv_b - float(np.min(zv_b))) / max(1e-12, float(np.max(zv_b) - np.min(zv_b)))

    sg = SITE_SPLIT_GROUP[sid]
    return {
        "site_id": sid, "candidate_id": str(entry["candidate_id"]), "name": str(entry["name"]),
        "split_group": sg, "R_obs_m": r_obs, "RMSE_B0_m": rmse_b0, "RMSE_m": rmse_b0,
        "Delta_RMSE_vs_B0_m": 0.0, "rel_RMSE_B0_pct": rel_rmse_b0,
        "MAE_B0_m": mae_b0, "bias_B0_m": bias_b0, "R2_B0": float(mb_info["R2_B0"]),
        "sigma_IC_over_Lv": finite_or_none(mb_info.get("sigma_IC_over_Lv")),
        "slope_RMSE_B0": slope_rmse_b0,
        "W1_slope_B0": w1_distance_1d(slp_b, slp_o), "W1_slope": w1_distance_1d(slp_b, slp_o),
        "W1_z_norm_B0": w1_distance_1d(zn_b, zn_o),
        "F1_50m_B0": float(dd_stats["F1_50m"]), "F1_50m": float(dd_stats["F1_50m"]),
        "Chamfer_m_B0": finite_or_none(dd_stats["Chamfer_m"]), "Chamfer_m": finite_or_none(dd_stats["Chamfer_m"]),
        "F1_50m_main_B0": float(main_stats["F1_50m"]), "Dd_obs": float(mb_info["Dd_km_per_km2"]),
        "Dd_ratio": None, "E_grid_iso_basin": None,
    }


def build_track1_guard_fail_row(
    run_spec: Mapping[str, Any],
    site_dem: Mapping[str, Any],
    b0_stats: Mapping[str, Any],
    meta: Mapping[str, Any],
) -> dict[str, Any]:
    """HB-1 closure: structured GUARD_FAIL Track 1 row for an aborted run."""
    entry = site_dem["site_entry"]
    sid = enforce_valid_site(str(entry["site_id"]), f"build_track1_guard_fail_row:{run_spec['run_id']}")
    sg = SITE_SPLIT_GROUP[sid]
    diag = meta.get("diag") if isinstance(meta.get("diag"), Mapping) else {}
    return {
        "track": "TRACK1_B9_DEM_RECON",
        "run_id": str(run_spec["run_id"]),
        "arm_id": str(run_spec["arm_id"]),
        "block": str(run_spec["block"]),
        "scoreboard_lane": LANE_T1_9SITE,
        "epistemic_stamp": EPISTEMIC_STAMP,
        "site_id": sid,
        "candidate_id": str(entry["candidate_id"]),
        "name": str(entry["name"]),
        "split_group": sg,
        "param_regime": "CP118C-T1-ULOW",
        "solver": "PERM_4A1",
        "mesh_seed": TRACK1_MESH_SEED,
        "R_obs_m": float(b0_stats["R_obs_m"]),
        "RMSE_B0_m": float(b0_stats["RMSE_B0_m"]),
        "rel_RMSE_B0_pct": float(b0_stats["rel_RMSE_B0_pct"]),
        "F1_50m_B0": float(b0_stats["F1_50m_B0"]),
        "Chamfer_m_B0": b0_stats.get("Chamfer_m_B0"),
        "RMSE_m": None, "rel_RMSE_pct": None, "Delta_RMSE_vs_B0_m": None,
        "Delta_RMSE_pct": None, "SS_B0": None, "MAE_m": None, "bias_m": None,
        "unbiased_RMSE_m": None, "ridge_top20_bias_m": None, "slope_RMSE": None,
        "W1_slope": None, "W1_z_norm": None, "F1_50m": None, "P50": None, "R50": None,
        "Chamfer_m": None, "F1_50m_main": None, "rank_matched_f1_50m": None,
        "Dd_sim": None, "Dd_obs": float(b0_stats["Dd_obs"]), "Dd_ratio": None,
        "E_grid_iso_basin": None, "flute_4_8": None, "psd_beta_2d": None,
        "total_rock_eroded_m3": finite_or_none(diag.get("total_rock_eroded_m3")),
        "diag_ok": int(diag.get("ok") or 0),
        "finite_ok": bool(meta.get("finite_ok", False)),
        "cum_rel_mass_residual": finite_or_none(diag.get("cumulative_rel_mass_residual")),
        "max_step_rel_mass_residual": finite_or_none(diag.get("max_step_rel_mass_residual")),
        "ring_err_m": finite_or_none(meta.get("ring_err_m")),
        "eta_RH_err_m": finite_or_none(meta.get("eta_RH_err_m")),
        "n_4nb_gt_Sc": None, "frac_4nb_gt_Sc_pct": None,
        "mean_H_final_m": finite_or_none(diag.get("mean_H_final")),
        "max_H_final_m": finite_or_none(diag.get("max_H_final")),
        "total_diff_substeps": int(diag.get("total_diff_substeps") or 0),
        "wall_s": finite_or_none(meta.get("wall_s")),
        "hard_guard_pass": False,
        "status_badge": "GUARD_FAIL",
        "abort_error": str(meta.get("error") or "solver_failed_without_output"),
    }


def evaluate_track1_run(
    eta: np.ndarray,
    site_dem: Mapping[str, Any],
    b0_stats: Mapping[str, Any],
    *,
    run_id: str,
    block: str = "CP118C-T1-ULOW",
    solver_res: Mapping[str, Any],
    s_crit_eff: float = 1.25,
    dx: float = DX_M,
) -> dict[str, Any]:
    entry = site_dem["site_entry"]
    sid = enforce_valid_site(str(entry["site_id"]), f"evaluate_track1_run:{run_id}")
    sg = SITE_SPLIT_GROUP[sid]
    z = np.asarray(eta, dtype=np.float64)
    obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
    ic_bc = np.asarray(site_dem["IC_BC"], dtype=np.float64)
    m_basin = np.asarray(site_dem["M_BASIN"], dtype=bool)
    obs_dd_ch = np.asarray(site_dem["OBS_DD_CH"], dtype=bool)
    obs_main_ch = np.asarray(site_dem["OBS_MAIN_CH"], dtype=bool)
    r_obs = float(b0_stats["R_obs_m"])
    rmse_b0 = float(b0_stats["RMSE_B0_m"])
    f1_b0 = float(b0_stats["F1_50m_B0"])

    diff = z[m_basin] - obs[m_basin]
    rmse_m = float(np.sqrt(np.mean(diff * diff)))
    mae_m = float(np.mean(np.abs(diff)))
    bias_m = float(np.mean(diff))
    unbiased_rmse_m = float(np.sqrt(np.mean((diff - bias_m) ** 2)))
    rel_rmse_pct = 100.0 * rmse_m / r_obs if r_obs > 1e-12 else 0.0
    delta_rmse_m = rmse_m - rmse_b0
    delta_rmse_pct = 100.0 * delta_rmse_m / rmse_b0 if rmse_b0 > 1e-12 else 0.0
    ss_b0 = 1.0 - (rmse_m / rmse_b0) ** 2 if rmse_b0 > 1e-12 else 0.0

    p80 = float(np.percentile(obs[m_basin], 80.0))
    m_ridge = m_basin & (obs >= p80)
    ridge_top20_bias_m = float(np.mean((z - obs)[m_ridge])) if np.any(m_ridge) else 0.0

    gy_o, gx_o = np.gradient(obs, dx)
    slp_o = np.hypot(gx_o, gy_o)[m_basin]
    gy_s, gx_s = np.gradient(z, dx)
    slp_s = np.hypot(gx_s, gy_s)[m_basin]
    slope_rmse = float(np.sqrt(np.mean((slp_s - slp_o) ** 2)))
    w1_slope = w1_distance_1d(slp_s, slp_o)

    zv_o = obs[m_basin]
    zv_s = z[m_basin]
    zn_o = (zv_o - float(np.min(zv_o))) / max(1e-12, float(np.max(zv_o) - np.min(zv_o)))
    zn_s = (zv_s - float(np.min(zv_s))) / max(1e-12, float(np.max(zv_s) - np.min(zv_s)))
    w1_zn = w1_distance_1d(zn_s, zn_o)

    topo_sim = d8_topology(z, dx=dx)
    sim_dd_ch = (topo_sim["A_m2"] >= 0.10e6) & m_basin
    sim_main_ch = (topo_sim["A_m2"] >= 0.25e6) & m_basin
    dd_ch = _channel_f1_and_chamfer(sim_dd_ch, obs_dd_ch, m_basin, tol_cells=2, dx=dx)
    main_ch = _channel_f1_and_chamfer(sim_main_ch, obs_main_ch, m_basin, tol_cells=2, dx=dx)

    no_main = int(main_ch["n_obs_ch"])
    if no_main > 0 and int(np.sum(m_basin)) >= no_main:
        thr_rm = float(np.sort(topo_sim["A_m2"][m_basin])[-no_main])
        rm_ch = _channel_f1_and_chamfer((topo_sim["A_m2"] >= thr_rm) & m_basin, obs_main_ch, m_basin, tol_cells=2, dx=dx)
        rm_f1_50m = float(rm_ch["F1_50m"])
    else:
        rm_f1_50m = 0.0

    area_km2 = float(np.sum(m_basin)) * dx * dx / 1.0e6
    dd_sim = float(np.sum(topo_sim["L"][sim_dd_ch]) / 1000.0) / area_km2 if area_km2 > 0 else 0.0
    dd_obs = float(b0_stats["Dd_obs"])
    dd_ratio = (dd_sim / dd_obs) if dd_obs > 1e-12 else None

    spec = _track1_basin_spectral_metrics(z, ic_bc, obs, m_basin, dx=dx)
    diag = solver_res.get("diag") or {}
    fdiag = solver_res.get("fv_diag") or {}
    n_4nb = compute_steep_slope_count(z, dx, dx, s_crit_eff, mask=m_basin)
    frac_4nb_pct = 100.0 * float(n_4nb) / float(max(1, int(np.sum(m_basin))))

    cum_mass = finite_or_none(diag.get("cumulative_rel_mass_residual"))
    step_mass = finite_or_none(diag.get("max_step_rel_mass_residual"))
    max_h = finite_or_none(diag.get("max_H_final"))
    mean_h = finite_or_none(diag.get("mean_H_final"))
    rock_eroded = finite_or_none(diag.get("total_rock_eroded_m3"))
    diff_substeps = int(diag.get("total_diff_substeps") or 0)
    diag_ok = int(diag.get("ok") or 0)
    finite_ok = bool(solver_res.get("finite_ok", False))
    ring_err = finite_or_none(solver_res.get("ring_err_m"))

    fv_mesh_ok = bool(
        fdiag.get("euler_chi") == 1
        and fdiag.get("n_neg_L_edges") == 0
        and fdiag.get("n_obtuse_outside") == 0
        and fdiag.get("n_missed_pixels") == 0
        and finite_or_none(fdiag.get("area_rel_err")) is not None
        and float(fdiag["area_rel_err"]) <= 1.0e-12
    )
    hard_guard_pass = bool(
        solver_res.get("ok") is True
        and diag_ok == 1
        and finite_ok
        and cum_mass is not None and cum_mass <= 1.0e-11
        and ring_err is not None and ring_err <= 1.0e-12
        and frac_4nb_pct <= 0.10
        and max_h is not None and max_h < 30.0
        and diff_substeps < 288000
        and fv_mesh_ok
    )

    e_iso = spec["E_grid_iso_basin"]
    if not hard_guard_pass:
        badge = "GUARD_FAIL"
    elif delta_rmse_m < 0.0 and float(dd_ch["F1_50m"]) > f1_b0 and (e_iso is not None and e_iso <= 1.25):
        badge = "PASS"
    else:
        badge = "FAIL"

    return {
        "track": "TRACK1_B9_DEM_RECON",
        "run_id": run_id, "arm_id": run_id, "block": block,
        "scoreboard_lane": LANE_T1_9SITE,
        "epistemic_stamp": EPISTEMIC_STAMP,
        "site_id": sid, "candidate_id": str(entry["candidate_id"]), "name": str(entry["name"]),
        "split_group": sg, "param_regime": "CP118C-T1-ULOW",
        "solver": "PERM_4A1", "mesh_seed": TRACK1_MESH_SEED,
        "R_obs_m": r_obs, "RMSE_B0_m": rmse_b0, "rel_RMSE_B0_pct": float(b0_stats["rel_RMSE_B0_pct"]),
        "F1_50m_B0": f1_b0, "Chamfer_m_B0": b0_stats.get("Chamfer_m_B0"),
        "RMSE_m": rmse_m, "rel_RMSE_pct": rel_rmse_pct,
        "Delta_RMSE_vs_B0_m": delta_rmse_m, "Delta_RMSE_pct": delta_rmse_pct, "SS_B0": ss_b0,
        "MAE_m": mae_m, "bias_m": bias_m, "unbiased_RMSE_m": unbiased_rmse_m,
        "ridge_top20_bias_m": ridge_top20_bias_m, "slope_RMSE": slope_rmse,
        "W1_slope": w1_slope, "W1_z_norm": w1_zn,
        "F1_50m": float(dd_ch["F1_50m"]), "P50": float(dd_ch["P50"]), "R50": float(dd_ch["R50"]),
        "Chamfer_m": finite_or_none(dd_ch["Chamfer_m"]),
        "F1_50m_main": float(main_ch["F1_50m"]), "rank_matched_f1_50m": rm_f1_50m,
        "Dd_sim": dd_sim, "Dd_obs": dd_obs, "Dd_ratio": dd_ratio,
        "E_grid_iso_basin": e_iso, "flute_4_8": spec["flute_4_8"], "psd_beta_2d": spec["psd_beta_2d"],
        "total_rock_eroded_m3": rock_eroded,
        "diag_ok": diag_ok, "finite_ok": finite_ok,
        "cum_rel_mass_residual": cum_mass, "max_step_rel_mass_residual": step_mass,
        "ring_err_m": ring_err, "eta_RH_err_m": finite_or_none(solver_res.get("eta_RH_err_m")),
        "n_4nb_gt_Sc": n_4nb, "frac_4nb_gt_Sc_pct": frac_4nb_pct,
        "mean_H_final_m": mean_h, "max_H_final_m": max_h,
        "total_diff_substeps": diff_substeps, "wall_s": finite_or_none(solver_res.get("wall_s")),
        "hard_guard_pass": hard_guard_pass, "status_badge": badge, "abort_error": None,
    }


def build_track2_guard_fail_row(
    run_spec: Mapping[str, Any],
    site_dem: Mapping[str, Any],
    meta: Mapping[str, Any],
) -> dict[str, Any]:
    """HB-1 closure: structured GUARD_FAIL Track 2 or S4-pivot row (strictly passes Track 2 firewall)."""
    entry = site_dem["site_entry"]
    sid = enforce_valid_site(str(entry["site_id"]), f"build_track2_guard_fail_row:{run_spec['run_id']}")
    sg = SITE_SPLIT_GROUP[sid]
    obs_sub = entry["morphometry"]["M_SUB_MATCH_equal_weight_mean"]
    obs_bas = entry["morphometry"]["M_BASIN"]
    diag = meta.get("diag") if isinstance(meta.get("diag"), Mapping) else {}
    row: dict[str, Any] = {
        "track": "TRACK2_B9_NEARFLAT",
        "run_id": str(run_spec["run_id"]),
        "arm_id": str(run_spec["arm_id"]),
        "block": str(run_spec["block"]),
        "role": str(run_spec["role"]),
        "is_stratified": bool(run_spec["is_stratified"]),
        "lith_mode": int(run_spec["cfg"].get("lith_mode", 0)),
        "scoreboard_lane": str(run_spec["scoreboard_lane"]),
        "site_id": sid,
        "candidate_id": str(entry["candidate_id"]),
        "name": str(entry["name"]),
        "split_group": sg,
        "solver": "PERM_4A1",
        "seed_id": str(run_spec["seed_id"]),
        "fv_mesh_seed": int(run_spec["fv_mesh_seed"]),
        "shared_realization_id": str(run_spec["realization_id"]),
        "M_SUB_MATCH_w1_convention": "POOLED_PER_SUB_ZNORM",
        "R_obs_sub_m": float(obs_sub["R_basin_m"]),
        "slope_q50_obs_sub": float(obs_sub["slope_q50"]),
        "slope_IQR_obs_sub": float(obs_sub["slope_IQR"]),
        "Dd_obs_sub": float(obs_sub["Dd_km_per_km2"]),
        "k_sn_045_obs_sub": finite_or_none(obs_sub.get("k_sn_045_m")),
        "k_sn_050_obs_sub": finite_or_none(obs_sub.get("k_sn_050_m")),
        "HI_obs_sub": finite_or_none(obs_sub.get("hypsometric_integral")),
        "E_grid_iso_full": None, "E_grid_iso_crop160": None,
        "cardinal_0_90_ratio": None, "diagonal_45_135_ratio": None,
        "beta_2D": None, "flute": None,
        "n_emergent_ge2": None, "A_sub1_km2": None, "R_sub1_m": None,
        "p95_minus_p05_m": None, "slope_q50": None, "slope_q90": None, "slope_IQR": None,
        "k_sn_045_m": None, "k_sn_050_m": None, "theta": None,
        "Dd_km_per_km2": None, "valley_2edt_med_m": None, "hypsometric_integral": None, "n_gt_1p25": None,
        "W1_slope_sub": None, "W1_z_norm_sub": None,
        "W1_slope_sub_eqmean": None, "W1_z_norm_sub_eqmean": None,
        "rel_R_err_sub": None, "abs_rel_R_err_sub": None,
        "slope_q50_err_sub": None, "slope_IQR_err_sub": None,
        "k_sn_ratio_sub": None, "k_sn_050_ratio_sub": None,
        "G5_n_passed_of_13_sub": 0,
        "macro_context_label": "MACRO_CONTEXT_ONLY",
        "R_obs_basin_macro_context_m": float(obs_bas["R_basin_m"]),
        "W1_slope_basin": None, "W1_z_norm_basin": None, "rel_R_err_basin": None,
        "ok": False,
        "diag_ok": int(diag.get("ok") or 0),
        "finite_ok": bool(meta.get("finite_ok", False)),
        "cum_rel_mass_residual": finite_or_none(diag.get("cumulative_rel_mass_residual")),
        "max_step_rel_mass_residual": finite_or_none(diag.get("max_step_rel_mass_residual")),
        "ring_err_m": finite_or_none(meta.get("ring_err_m")),
        "eta_RH_err_m": finite_or_none(meta.get("eta_RH_err_m")),
        "n_4nb_gt_Sc_local": None, "frac_4nb_gt_Sc_local_pct": None,
        "max_s4_over_Sc_local": None, "max_hard_frac_final": None,
        "n_4nb_gt_Sc_base": None, "s_crit_eff": float(run_spec["s_crit_eff"]),
        "max_H_final_m": finite_or_none(diag.get("max_H_final")),
        "total_diff_substeps": int(diag.get("total_diff_substeps") or 0),
        "wall_s": finite_or_none(meta.get("wall_s")),
        "hard_guard_pass": False,
        "iso_pass": False,
        "morph_pass": False,
        "status_badge": "GUARD_FAIL",
        "abort_error": str(meta.get("error") or "solver_failed_without_output"),
    }
    assert_track2_firewall(row, context=f"build_track2_guard_fail_row:{run_spec['run_id']}")
    return row


def compute_track2_intrinsic_metrics(
    eta: np.ndarray,
    *,
    H: np.ndarray | None = None,
    cfg: Mapping[str, Any] | None = None,
    s_crit_eff: float = 0.89,
    s_crit_base: float = 0.89,
    solver_res: Mapping[str, Any],
    dx: float = DX_M,
) -> tuple[dict[str, Any], np.ndarray, np.ndarray, np.ndarray]:
    """Compute site-independent emergent morphometry, spectral isotropy & HB-2 local face_Sc guard."""
    z = np.asarray(eta, dtype=np.float64)
    ny, nx = z.shape
    topo = d8_topology(z, dx=dx)
    em = extract_emergent_closed_catchments(z, topo, dx=dx)
    if em["n_emergent_ge2"] >= 1:
        morph, zn_em, slp_em = compute_catchment_morphometrics(
            z, topo, em["union_mask"], em["selected_masks"], dx=dx
        )
    else:
        intr = np.ones((ny, nx), dtype=bool)
        intr[0, :] = intr[-1, :] = intr[:, 0] = intr[:, -1] = False
        morph, zn_em, slp_em = compute_catchment_morphometrics(z, topo, intr, [intr], dx=dx)

    iso_full = compute_e_grid_iso_decomposition(z[1:-1, 1:-1])
    c0_y = max(1, (ny - 160) // 2)
    c0_x = max(1, (nx - 160) // 2)
    iso_crop = compute_e_grid_iso_decomposition(z[c0_y : c0_y + 160, c0_x : c0_x + 160])
    flute_psd = compute_flute_4_8_excess(z[1:-1, 1:-1], dx=dx)

    diag = solver_res.get("diag") or {}
    fdiag = solver_res.get("fv_diag") or {}

    eff_cfg = dict(cfg) if cfg is not None else {
        "S_crit": float(s_crit_base),
        "S_cliff": float(s_crit_eff),
        "cliff_diff_enable": 0,
        "lith_mode": 0,
        "H_star": 0.50,
    }
    local_sc = compute_local_face_steepness_stats(z, H, eff_cfg, dx=dx, dy=dx)
    n_4nb_base = compute_steep_slope_count(z, dx, dx, float(eff_cfg.get("S_crit", s_crit_base)))

    cum_mass = finite_or_none(diag.get("cumulative_rel_mass_residual"))
    step_mass = finite_or_none(diag.get("max_step_rel_mass_residual"))
    max_h = finite_or_none(diag.get("max_H_final"))
    diff_substeps = int(diag.get("total_diff_substeps") or 0)
    diag_ok = int(diag.get("ok") or 0)
    finite_ok = bool(solver_res.get("finite_ok", False))
    ring_err = finite_or_none(solver_res.get("ring_err_m"))

    fv_mesh_ok = bool(
        fdiag.get("euler_chi") == 1
        and fdiag.get("n_neg_L_edges") == 0
        and fdiag.get("n_obtuse_outside") == 0
        and fdiag.get("n_missed_pixels") == 0
        and finite_or_none(fdiag.get("area_rel_err")) is not None
        and float(fdiag["area_rel_err"]) <= 1.0e-12
    )
    local_slope_guard_ok = bool(
        local_sc["frac_4nb_gt_Sc_local_pct"] <= TRACK2_FRAC_4NB_PCT_MAX
        and local_sc["max_s4_over_Sc_local"] <= TRACK2_MAX_S4_OVER_SC_LOCAL_MAX
    )
    hard_guard_pass = bool(
        solver_res.get("ok") is True
        and diag_ok == 1
        and finite_ok
        and cum_mass is not None and cum_mass <= 1.0e-12
        and ring_err is not None and ring_err <= 1.0e-12
        and local_slope_guard_ok
        and fv_mesh_ok
    )

    out: dict[str, Any] = {
        "E_grid_iso_full": iso_full["E_grid_iso"],
        "E_grid_iso_crop160": iso_crop["E_grid_iso"],
        "cardinal_0_90_ratio": iso_full["cardinal_0_90_ratio"],
        "diagonal_45_135_ratio": iso_full["diagonal_45_135_ratio"],
        "beta_2D": flute_psd["beta_2D"],
        "flute": flute_psd["flute"],
        "n_emergent_ge2": int(em["n_emergent_ge2"]),
        "A_sub1_km2": float(em["A_sub1_km2"]),
        "R_sub1_m": float(em["R_sub1_m"]),
        "p95_minus_p05_m": morph["p95_minus_p05_m"],
        "slope_q50": morph["slope_q50"],
        "slope_q90": morph["slope_q90"],
        "slope_IQR": morph["slope_IQR"],
        "k_sn_045_m": morph["k_sn_045_m"],
        "k_sn_050_m": morph["k_sn_050_m"],
        "theta": morph["theta"],
        "Dd_km_per_km2": morph["Dd_km_per_km2"],
        "valley_2edt_med_m": morph["valley_2edt_med_m"],
        "hypsometric_integral": morph["hypsometric_integral"],
        "n_gt_1p25": int(morph["n_gt_1p25"]),
        "ok": True,
        "diag_ok": diag_ok,
        "finite_ok": finite_ok,
        "cum_rel_mass_residual": cum_mass,
        "max_step_rel_mass_residual": step_mass,
        "ring_err_m": ring_err,
        "eta_RH_err_m": finite_or_none(solver_res.get("eta_RH_err_m")),
        "n_4nb_gt_Sc_local": int(local_sc["n_4nb_gt_Sc_local"]),
        "frac_4nb_gt_Sc_local_pct": float(local_sc["frac_4nb_gt_Sc_local_pct"]),
        "max_s4_over_Sc_local": float(local_sc["max_s4_over_Sc_local"]),
        "max_hard_frac_final": float(local_sc["max_hard_frac_final"]),
        "n_4nb_gt_Sc_base": n_4nb_base,
        "s_crit_eff": float(s_crit_eff),
        "max_H_final_m": max_h,
        "total_diff_substeps": diff_substeps,
        "wall_s": finite_or_none(solver_res.get("wall_s")),
        "hard_guard_pass": hard_guard_pass,
        "abort_error": None,
    }
    assert_track2_firewall(out, context="compute_track2_intrinsic_metrics")
    return out, zn_em, slp_em, em["sub1_mask"]


def _evaluate_g5_13_vs_sub_match(
    sim_m: Mapping[str, Any],
    obs_sub: Mapping[str, Any],
    w1_slp: float | None,
    w1_zn: float | None,
) -> dict[str, Any]:
    def _band_ratio(val: Any, ref: Any, lo: float, hi: float) -> bool:
        fv, fr = finite_or_none(val), finite_or_none(ref)
        if fv is None or fr is None or fr <= 1e-12:
            return False
        r = fv / fr
        return lo <= r <= hi

    def _band_abs(val: Any, ref: Any, tol: float) -> bool:
        fv, fr = finite_or_none(val), finite_or_none(ref)
        return fv is not None and fr is not None and abs(fv - fr) <= tol

    s50_ref = finite_or_none(obs_sub.get("slope_q50")) or 0.3
    s90_ref = finite_or_none(obs_sub.get("slope_q90")) or 0.5
    checks = {
        "R_sub1_within_35pct": _band_ratio(sim_m.get("R_sub1_m"), obs_sub.get("R_basin_m"), 0.65, 1.35),
        "p95_p05_within_35pct": _band_ratio(sim_m.get("p95_minus_p05_m"), obs_sub.get("p95_minus_p05_m"), 0.65, 1.35),
        "W1_z_norm_sub_le_0p10": (w1_zn is not None and w1_zn <= 0.10),
        "W1_slope_sub_le_0p10": (w1_slp is not None and w1_slp <= 0.10),
        "HI_within_0p12": _band_abs(sim_m.get("hypsometric_integral"), obs_sub.get("hypsometric_integral"), 0.12),
        "slope_q50_within_band": _band_abs(sim_m.get("slope_q50"), s50_ref, max(0.05, 0.22 * s50_ref)),
        "slope_q90_within_band": _band_abs(sim_m.get("slope_q90"), s90_ref, max(0.07, 0.22 * s90_ref)),
        "slope_IQR_within_35pct": _band_ratio(sim_m.get("slope_IQR"), obs_sub.get("slope_IQR"), 0.65, 1.35),
        "n_gt_1p25_eq_0": (sim_m.get("n_gt_1p25") == 0 and (sim_m.get("n_emergent_ge2") or 0) >= 1),
        "Dd_within_20pct": _band_ratio(sim_m.get("Dd_km_per_km2"), obs_sub.get("Dd_km_per_km2"), 0.80, 1.20),
        "Lv_within_25pct": _band_ratio(sim_m.get("valley_2edt_med_m"), obs_sub.get("L_v_m"), 0.75, 1.25),
        "ksn_045_within_35pct": _band_ratio(sim_m.get("k_sn_045_m"), obs_sub.get("k_sn_045_m"), 0.65, 1.35),
        "theta_in_fluvial_band": (
            finite_or_none(sim_m.get("theta")) is not None
            and 0.30 <= float(sim_m["theta"]) <= 0.70
        ),
    }
    return {"G5_n_passed_of_13_sub": sum(1 for v in checks.values() if v), "G5_checks_sub": checks}


def score_track2_against_site(
    intrinsic: Mapping[str, Any],
    zn_em: np.ndarray,
    slp_em: np.ndarray,
    site_dem: Mapping[str, Any],
    obs_dist: Mapping[str, Any],
    *,
    run_id: str,
    block: str,
    role: str,
    scoreboard_lane: str,
    is_stratified: bool,
    lith_mode: int,
    seed_id: str,
    fv_mesh_seed: int,
    shared_realization_id: str,
) -> dict[str, Any]:
    entry = site_dem["site_entry"]
    sid = enforce_valid_site(str(entry["site_id"]), f"score_track2_against_site:{run_id}")
    if scoreboard_lane == LANE_S4_PIVOT_SEPARATED:
        enforce_s4_pivot_only(sid, f"score_track2_against_site:{run_id}")
    sg = SITE_SPLIT_GROUP[sid]
    obs_sub = entry["morphometry"]["M_SUB_MATCH_equal_weight_mean"]
    obs_bas = entry["morphometry"]["M_BASIN"]

    w1_slp_sub = w1_distance_1d(slp_em, obs_dist["sub_slope"])
    w1_zn_sub = w1_distance_1d(zn_em, obs_dist["sub_z_norm"])
    per_slp_w1 = [w1_distance_1d(slp_em, s_arr) for s_arr in obs_dist.get("per_sub_slope", [])]
    per_zn_w1 = [w1_distance_1d(zn_em, z_arr) for z_arr in obs_dist.get("per_sub_z_norm", [])]
    good_ps = [v for v in per_slp_w1 if v is not None]
    good_pz = [v for v in per_zn_w1 if v is not None]
    w1_slp_eq = float(np.mean(good_ps)) if good_ps else w1_slp_sub
    w1_zn_eq = float(np.mean(good_pz)) if good_pz else w1_zn_sub

    w1_slp_bas = w1_distance_1d(slp_em, obs_dist["basin_slope"])
    w1_zn_bas = w1_distance_1d(zn_em, obs_dist["basin_z_norm"])

    r_sim = float(intrinsic["R_sub1_m"])
    r_obs_sub = float(obs_sub["R_basin_m"])
    r_obs_bas = float(obs_bas["R_basin_m"])
    rel_r_sub = (r_sim - r_obs_sub) / r_obs_sub if r_obs_sub > 1e-12 else None
    rel_r_bas = (r_sim - r_obs_bas) / r_obs_bas if r_obs_bas > 1e-12 else None

    s50_sim = finite_or_none(intrinsic.get("slope_q50"))
    iqr_sim = finite_or_none(intrinsic.get("slope_IQR"))
    ksn45_sim = finite_or_none(intrinsic.get("k_sn_045_m"))
    ksn50_sim = finite_or_none(intrinsic.get("k_sn_050_m"))

    s50_err_sub = (s50_sim - float(obs_sub["slope_q50"])) if s50_sim is not None else None
    iqr_err_sub = (iqr_sim - float(obs_sub["slope_IQR"])) if iqr_sim is not None else None
    ksn45_obs_sub = finite_or_none(obs_sub.get("k_sn_045_m"))
    ksn50_obs_sub = finite_or_none(obs_sub.get("k_sn_050_m"))
    ksn_ratio_sub = (ksn45_sim / ksn45_obs_sub) if (ksn45_sim is not None and ksn45_obs_sub and ksn45_obs_sub > 1e-12) else None
    ksn50_ratio_sub = (ksn50_sim / ksn50_obs_sub) if (ksn50_sim is not None and ksn50_obs_sub and ksn50_obs_sub > 1e-12) else None

    g5 = _evaluate_g5_13_vs_sub_match(intrinsic, obs_sub, w1_slp_sub, w1_zn_sub)

    e_full = finite_or_none(intrinsic.get("E_grid_iso_full"))
    e_crop = finite_or_none(intrinsic.get("E_grid_iso_crop160"))
    iso_pass = bool(e_full is not None and e_full <= 1.25 and e_crop is not None and e_crop <= 1.25)
    morph_pass = bool(w1_slp_sub is not None and w1_slp_sub <= 0.10 and w1_zn_sub is not None and w1_zn_sub <= 0.10)
    if not bool(intrinsic.get("hard_guard_pass")):
        badge = "GUARD_FAIL"
    elif iso_pass and morph_pass:
        badge = "PASS"
    elif iso_pass:
        badge = "ISO_PASS_MORPH_GAP"
    else:
        badge = "FAIL"

    row: dict[str, Any] = {
        "track": "TRACK2_B9_NEARFLAT",
        "run_id": run_id, "arm_id": run_id, "block": block, "role": role,
        "is_stratified": bool(is_stratified), "lith_mode": int(lith_mode),
        "scoreboard_lane": scoreboard_lane,
        "site_id": sid, "candidate_id": str(entry["candidate_id"]), "name": str(entry["name"]),
        "split_group": sg, "solver": "PERM_4A1",
        "seed_id": seed_id, "fv_mesh_seed": int(fv_mesh_seed),
        "shared_realization_id": shared_realization_id,
        "M_SUB_MATCH_w1_convention": "POOLED_PER_SUB_ZNORM",
        "R_obs_sub_m": r_obs_sub,
        "slope_q50_obs_sub": float(obs_sub["slope_q50"]),
        "slope_IQR_obs_sub": float(obs_sub["slope_IQR"]),
        "Dd_obs_sub": float(obs_sub["Dd_km_per_km2"]),
        "k_sn_045_obs_sub": ksn45_obs_sub,
        "k_sn_050_obs_sub": ksn50_obs_sub,
        "HI_obs_sub": finite_or_none(obs_sub.get("hypsometric_integral")),
        **{k: v for k, v in intrinsic.items()},
        "W1_slope_sub": w1_slp_sub, "W1_z_norm_sub": w1_zn_sub,
        "W1_slope_sub_eqmean": w1_slp_eq, "W1_z_norm_sub_eqmean": w1_zn_eq,
        "rel_R_err_sub": rel_r_sub,
        "abs_rel_R_err_sub": abs(rel_r_sub) if rel_r_sub is not None else None,
        "slope_q50_err_sub": s50_err_sub, "slope_IQR_err_sub": iqr_err_sub,
        "k_sn_ratio_sub": ksn_ratio_sub, "k_sn_050_ratio_sub": ksn50_ratio_sub,
        "G5_n_passed_of_13_sub": int(g5["G5_n_passed_of_13_sub"]),
        "macro_context_label": "MACRO_CONTEXT_ONLY",
        "R_obs_basin_macro_context_m": r_obs_bas,
        "W1_slope_basin": w1_slp_bas, "W1_z_norm_basin": w1_zn_bas, "rel_R_err_basin": rel_r_bas,
        "iso_pass": iso_pass, "morph_pass": morph_pass, "status_badge": badge,
    }
    assert_track2_firewall(row, context=f"score_track2_against_site:{run_id}")
    return row


def aggregate_track2_site_cohort(seed_rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """HB-1 hardened 3-seed cohort aggregator for uniform-rock 9-site Track 2 (hard-bans S4-STRAT-R2!)."""
    if not seed_rows:
        raise GuardError("Cannot aggregate empty Track 2 seed cohort")
    enforce_uniform_9site_scoreboard(seed_rows, context="aggregate_track2_site_cohort")
    r0 = seed_rows[0]
    cohort_metrics = (
        "E_grid_iso_full", "E_grid_iso_crop160", "beta_2D", "flute",
        "R_sub1_m", "p95_minus_p05_m", "slope_q50", "slope_q90", "slope_IQR",
        "k_sn_045_m", "k_sn_050_m", "Dd_km_per_km2", "hypsometric_integral",
        "W1_slope_sub", "W1_z_norm_sub", "W1_slope_sub_eqmean", "W1_z_norm_sub_eqmean",
        "rel_R_err_sub", "abs_rel_R_err_sub",
        "slope_q50_err_sub", "slope_IQR_err_sub", "k_sn_ratio_sub", "k_sn_050_ratio_sub",
        "G5_n_passed_of_13_sub", "W1_slope_basin", "rel_R_err_basin", "wall_s",
    )

    def _safe_max(key: str, default: float | None = None) -> float | None:
        vs = [finite_or_none(r.get(key)) for r in seed_rows]
        good = [v for v in vs if v is not None]
        return float(max(good)) if good else default

    all_guards = all(bool(r.get("hard_guard_pass")) for r in seed_rows)
    n_ok = sum(1 for r in seed_rows if r.get("ok") is True)
    aborts = [str(r["abort_error"]) for r in seed_rows if r.get("abort_error")]

    out: dict[str, Any] = {
        "track": "TRACK2_B9_NEARFLAT",
        "scoreboard_lane": LANE_T2_9SITE_UNIFORM,
        "epistemic_stamp": EPISTEMIC_STAMP,
        "is_stratified": False,
        "lith_mode": 0,
        "site_id": str(r0["site_id"]),
        "candidate_id": str(r0["candidate_id"]),
        "name": str(r0["name"]),
        "split_group": SITE_SPLIT_GROUP[str(r0["site_id"])],
        "param_regime": "CP118C-T2-KFV072",
        "solver": "PERM_4A1",
        "n_seeds": len(seed_rows),
        "n_ok_seeds": n_ok,
        "shared_realization_id": r0.get("shared_realization_id"),
        "M_SUB_MATCH_w1_convention": "POOLED_PER_SUB_ZNORM",
        "macro_context_label": "MACRO_CONTEXT_ONLY",
        "R_obs_sub_m": r0.get("R_obs_sub_m"),
        "slope_q50_obs_sub": r0.get("slope_q50_obs_sub"),
        "slope_IQR_obs_sub": r0.get("slope_IQR_obs_sub"),
        "k_sn_045_obs_sub": r0.get("k_sn_045_obs_sub"),
        "k_sn_050_obs_sub": r0.get("k_sn_050_obs_sub"),
        "hard_guard_pass": all_guards,
        "max_cum_rel_mass_residual": _safe_max("cum_rel_mass_residual"),
        "max_step_rel_mass_residual": _safe_max("max_step_rel_mass_residual"),
        "max_ring_err_m": _safe_max("ring_err_m"),
        "max_frac_4nb_gt_Sc_local_pct": _safe_max("frac_4nb_gt_Sc_local_pct"),
        "max_s4_over_Sc_local": _safe_max("max_s4_over_Sc_local"),
        "abort_error": "; ".join(aborts) if aborts else None,
    }
    for mk in cohort_metrics:
        vals = [finite_or_none(r.get(mk)) for r in seed_rows if r.get("ok") is True]
        good = [v for v in vals if v is not None]
        if good:
            arr = np.asarray(good, dtype=np.float64)
            m = float(np.mean(arr))
            sd = float(np.std(arr, ddof=1)) if arr.size >= 2 else 0.0
            cv = (100.0 * sd / abs(m)) if abs(m) > 1e-12 else 0.0
            out[mk] = m
            out[f"{mk}_std"] = sd
            out[f"{mk}_cv_pct"] = cv
        else:
            out[mk] = None
            out[f"{mk}_std"] = None
            out[f"{mk}_cv_pct"] = None

    e_full = finite_or_none(out.get("E_grid_iso_full"))
    e_crop = finite_or_none(out.get("E_grid_iso_crop160"))
    w1_s = finite_or_none(out.get("W1_slope_sub"))
    w1_z = finite_or_none(out.get("W1_z_norm_sub"))
    iso_pass = bool(e_full is not None and e_full <= 1.25 and e_crop is not None and e_crop <= 1.25)
    morph_pass = bool(w1_s is not None and w1_s <= 0.10 and w1_z is not None and w1_z <= 0.10)
    out["iso_pass"] = iso_pass
    out["morph_pass"] = morph_pass
    if not all_guards:
        out["status_badge"] = "GUARD_FAIL"
    elif iso_pass and morph_pass:
        out["status_badge"] = "PASS"
    elif iso_pass:
        out["status_badge"] = "ISO_PASS_MORPH_GAP"
    else:
        out["status_badge"] = "FAIL"

    assert_track2_firewall(out, context="aggregate_track2_site_cohort")
    return out


# ---------------------------------------------------------------------------
# Aggregates, Paired W/T/L Comparisons & Three 2^3=8 MECE Classifiers
# ---------------------------------------------------------------------------
TRACK1_VERDICTS: tuple[str, ...] = (
    "T1_ABORT_GUARD_FAIL", "T1_PASS", "T1_MIXED", "T1_FAIL",
)
TRACK2_VERDICTS: tuple[str, ...] = (
    "T2_ABORT_GUARD_FAIL", "T2_ISOTROPY_AND_MORPH_PASS",
    "T2_ISOTROPY_PASS_MORPH_GAP", "T2_ISOTROPY_FAIL",
)
S4_STRAT_R2_VERDICTS: tuple[str, ...] = (
    "S4_STRAT_R2_ABORT_GUARD_FAIL", "S4_STRAT_R2_CONTROL_FAIL",
    "S4_STRAT_R2_MILD_PASS", "S4_STRAT_R2_MILD_NULL",
)


def classify_track1_mece(g_num: bool, p_skill: bool, p_rob: bool) -> str:
    if not bool(g_num):
        return "T1_ABORT_GUARD_FAIL"
    if not bool(p_skill):
        return "T1_FAIL"
    if bool(p_rob):
        return "T1_PASS"
    return "T1_MIXED"


def classify_track2_mece(g_num: bool, p_iso: bool, p_morph: bool) -> str:
    if not bool(g_num):
        return "T2_ABORT_GUARD_FAIL"
    if not bool(p_iso):
        return "T2_ISOTROPY_FAIL"
    if bool(p_morph):
        return "T2_ISOTROPY_AND_MORPH_PASS"
    return "T2_ISOTROPY_PASS_MORPH_GAP"


def classify_s4_strat_r2_mece(g_num: bool, p_mild_pass: bool, p_nc_ok: bool) -> str:
    if not bool(g_num):
        return "S4_STRAT_R2_ABORT_GUARD_FAIL"
    if not bool(p_nc_ok):
        return "S4_STRAT_R2_CONTROL_FAIL"
    if bool(p_mild_pass):
        return "S4_STRAT_R2_MILD_PASS"
    return "S4_STRAT_R2_MILD_NULL"


def verify_all_cp118c_mece_truth_tables() -> dict[str, Any]:
    c1 = {v: 0 for v in TRACK1_VERDICTS}
    c2 = {v: 0 for v in TRACK2_VERDICTS}
    c3 = {v: 0 for v in S4_STRAT_R2_VERDICTS}
    for mask in range(8):
        b0 = bool((mask >> 2) & 1)
        b1 = bool((mask >> 1) & 1)
        b2 = bool(mask & 1)
        c1[classify_track1_mece(b0, b1, b2)] += 1
        c2[classify_track2_mece(b0, b1, b2)] += 1
        c3[classify_s4_strat_r2_mece(b0, b1, b2)] += 1
    ok = (
        c1 == {"T1_ABORT_GUARD_FAIL": 4, "T1_PASS": 1, "T1_MIXED": 1, "T1_FAIL": 2}
        and c2 == {"T2_ABORT_GUARD_FAIL": 4, "T2_ISOTROPY_AND_MORPH_PASS": 1, "T2_ISOTROPY_PASS_MORPH_GAP": 1, "T2_ISOTROPY_FAIL": 2}
        and c3 == {"S4_STRAT_R2_ABORT_GUARD_FAIL": 4, "S4_STRAT_R2_CONTROL_FAIL": 2, "S4_STRAT_R2_MILD_PASS": 1, "S4_STRAT_R2_MILD_NULL": 1}
    )
    return {"pass": ok, "track1_counts": c1, "track2_counts": c2, "s4_strat_r2_counts": c3, "n_states_each": 8}


TRACK1_AGG_SPECS: tuple[tuple[str, str], ...] = (
    ("RMSE_m", "lower_better"),
    ("Delta_RMSE_vs_B0_m", "lower_better"),
    ("F1_50m", "higher_better"),
    ("Chamfer_m", "lower_better"),
    ("Dd_ratio", "lower_better"),
    ("W1_slope", "lower_better"),
    ("E_grid_iso_basin", "lower_better"),
)

TRACK2_AGG_SPECS: tuple[tuple[str, str], ...] = (
    ("W1_slope_sub", "lower_better"),
    ("W1_z_norm_sub", "lower_better"),
    ("E_grid_iso_full", "lower_better"),
    ("E_grid_iso_crop160", "lower_better"),
    ("abs_rel_R_err_sub", "lower_better"),
    ("G5_n_passed_of_13_sub", "higher_better"),
    ("slope_IQR", "higher_better"),
)


def _agg_one_group(
    rows_by_site: Mapping[str, Mapping[str, Any]],
    site_list: Sequence[str],
    metric_specs: Sequence[tuple[str, str]],
) -> dict[str, Any]:
    n_expected = len(site_list)
    present = [rows_by_site[s] for s in site_list if s in rows_by_site]
    n_completed = len(present)
    n_guard_fail = sum(1 for r in present if not bool(r.get("hard_guard_pass", False)))
    n_pass = sum(1 for r in present if r.get("status_badge") == "PASS")
    metrics_out: dict[str, Any] = {}
    for mk, direction in metric_specs:
        pairs: list[tuple[float, str, str]] = []
        for s in site_list:
            if s not in rows_by_site:
                continue
            r = rows_by_site[s]
            v = finite_or_none(r.get(mk))
            if v is not None:
                pairs.append((v, s, str(r.get("name", SITE_SHORT_LABELS.get(s, s)))))
        if not pairs:
            metrics_out[mk] = {
                "n": 0, "median": None, "q25": None, "q75": None, "iqr": None, "mean": None,
                "worst_value": None, "worst_site_id": None, "worst_site_name": None,
            }
            continue
        vals = np.asarray([p[0] for p in pairs], dtype=np.float64)
        q25 = float(np.percentile(vals, 25.0))
        q50 = float(np.percentile(vals, 50.0))
        q75 = float(np.percentile(vals, 75.0))
        worst = max(pairs, key=lambda x: x[0]) if direction == "lower_better" else min(pairs, key=lambda x: x[0])
        metrics_out[mk] = {
            "n": len(pairs), "median": q50, "q25": q25, "q75": q75, "iqr": q75 - q25,
            "mean": float(np.mean(vals)), "worst_value": float(worst[0]),
            "worst_site_id": worst[1], "worst_site_name": worst[2],
        }
    return {
        "n_expected": n_expected, "n_completed": n_completed,
        "n_incomplete": n_expected - n_completed,
        "n_pass": n_pass, "n_fail": n_completed - n_pass, "n_guard_fail": n_guard_fail,
        "metrics": metrics_out,
    }


def compute_9site_aggregates(
    rows: Sequence[Mapping[str, Any]],
    metric_specs: Sequence[tuple[str, str]],
    *,
    is_track2_uniform: bool = False,
) -> dict[str, Any]:
    if is_track2_uniform:
        enforce_uniform_9site_scoreboard(rows, context="compute_9site_aggregates(Track2)")
    rows_by_site = {str(r["site_id"]): r for r in rows}
    dev3 = _agg_one_group(rows_by_site, DEV_3_SITES, metric_specs)
    exp6 = _agg_one_group(rows_by_site, EVAL_RETEST_EXPOSED_6, metric_specs)
    all9 = _agg_one_group(rows_by_site, ALL_9_SITES, metric_specs)
    complete = (all9["n_completed"] == 9 and exp6["n_completed"] == 6)
    out = {
        "epistemic_stamp": EPISTEMIC_STAMP,
        "is_complete_9_of_9": complete,
        "completeness_banner": "COMPLETE (9/9 SITES)" if complete else f"INCOMPLETE ({all9['n_completed']}/9 SITES)",
        "DEV-3": dev3,
        "EVAL_RETEST_EXPOSED_6": exp6,
        "ALL-9": all9,
    }
    if is_track2_uniform:
        assert_track2_firewall(out, context="compute_9site_aggregates(Track2)")
    return out


def compute_paired_comparison(
    rows_cand: Sequence[Mapping[str, Any]],
    rows_base: Sequence[Mapping[str, Any]],
    metric_specs: Sequence[tuple[str, str]],
    *,
    tie_rel_tol: float = 0.02,
    is_track2_uniform: bool = False,
) -> dict[str, Any]:
    if is_track2_uniform:
        enforce_uniform_9site_scoreboard(rows_cand, context="compute_paired_comparison(Track2)")
    c_map = {str(r["site_id"]): r for r in rows_cand}
    b_map = {str(r["site_id"]): r for r in rows_base}
    out: dict[str, Any] = {"epistemic_stamp": EPISTEMIC_STAMP}
    for gname, slist in (
        ("DEV-3", DEV_3_SITES),
        ("EVAL_RETEST_EXPOSED_6", EVAL_RETEST_EXPOSED_6),
        ("ALL-9", ALL_9_SITES),
    ):
        g_res: dict[str, Any] = {}
        for mk, direction in metric_specs:
            deltas: list[tuple[float, str]] = []
            wins = ties = losses = 0
            for s in slist:
                if s not in c_map or s not in b_map:
                    continue
                vc = finite_or_none(c_map[s].get(mk))
                vb = finite_or_none(b_map[s].get(mk))
                if vc is None or vb is None:
                    continue
                d = vc - vb
                deltas.append((d, s))
                denom = max(abs(vb), 1e-12)
                if abs(d) / denom <= tie_rel_tol:
                    ties += 1
                elif (direction == "lower_better" and d < 0.0) or (direction == "higher_better" and d > 0.0):
                    wins += 1
                else:
                    losses += 1
            if not deltas:
                g_res[mk] = {
                    "n_paired": 0, "median_delta": None, "worst_delta": None,
                    "worst_site_id": None, "wins": 0, "ties": 0, "losses": 0,
                }
            else:
                arr = np.asarray([x[0] for x in deltas], dtype=np.float64)
                w_pair = max(deltas, key=lambda x: x[0]) if direction == "lower_better" else min(deltas, key=lambda x: x[0])
                g_res[mk] = {
                    "n_paired": len(deltas), "median_delta": float(np.median(arr)),
                    "worst_delta": float(w_pair[0]), "worst_site_id": w_pair[1],
                    "wins": wins, "ties": ties, "losses": losses,
                }
        out[gname] = g_res
    if is_track2_uniform:
        assert_track2_firewall(out, context="compute_paired_comparison(Track2)")
    return out


def evaluate_track1_9site_mece_verdict(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """HB-1 hardened exact CP117 Track 1 MECE evaluator on EVAL_RETEST_EXPOSED_6 + 9/9 guard gate."""
    by_s = {str(r["site_id"]): r for r in rows}
    complete = len(by_s) == 9 and all(s in by_s for s in ALL_9_SITES)
    if not complete:
        return {
            "epistemic_stamp": EPISTEMIC_STAMP,
            "verdict": f"INCOMPLETE ({len(by_s)}/9)",
            "is_complete": False, "G_num": False, "P_skill": False, "P_rob": False,
        }
    failed_guards = sorted(s for s in ALL_9_SITES if not bool(by_s[s].get("hard_guard_pass")))
    g_num = len(failed_guards) == 0
    exp_rows = [by_s[s] for s in EVAL_RETEST_EXPOSED_6]

    d_rmse_v = [finite_or_none(r.get("Delta_RMSE_vs_B0_m")) for r in exp_rows]
    d_pct_v = [finite_or_none(r.get("Delta_RMSE_pct")) for r in exp_rows]
    f1_v = [finite_or_none(r.get("F1_50m")) for r in exp_rows]
    f1_b0_v = [finite_or_none(r.get("F1_50m_B0")) for r in exp_rows]
    e_iso_v = [finite_or_none(r.get("E_grid_iso_basin")) for r in exp_rows]
    dd_rat_v = [finite_or_none(r.get("Dd_ratio")) for r in exp_rows]

    if all(v is not None for v in d_rmse_v + f1_v + f1_b0_v):
        med_drmse = float(np.median([float(v) for v in d_rmse_v]))
        med_f1 = float(np.median([float(v) for v in f1_v]))
        med_f1_b0 = float(np.median([float(v) for v in f1_b0_v]))
        p_skill = bool(med_drmse < 0.0 and med_f1 > med_f1_b0)
    else:
        med_drmse = med_f1 = med_f1_b0 = None
        p_skill = False

    if all(v is not None for v in d_pct_v + e_iso_v):
        n_reg5 = sum(1 for v in d_pct_v if float(v) > 5.0)
        med_e_iso = float(np.median([float(v) for v in e_iso_v]))
        p_rob = bool(n_reg5 <= 1 and med_e_iso <= 1.25)
    else:
        n_reg5 = None
        med_e_iso = None
        p_rob = False

    med_dd_rat = float(np.median([float(v) for v in dd_rat_v if v is not None])) if any(v is not None for v in dd_rat_v) else None
    return {
        "epistemic_stamp": EPISTEMIC_STAMP,
        "verdict": classify_track1_mece(g_num, p_skill, p_rob),
        "is_complete": True,
        "G_num": g_num, "P_skill": p_skill, "P_rob": p_rob,
        "n_guard_fail": len(failed_guards), "guard_fail_sites": failed_guards,
        "exposed6_median_Delta_RMSE_m": med_drmse,
        "exposed6_median_F1_50m": med_f1,
        "exposed6_median_F1_50m_B0": med_f1_b0,
        "exposed6_n_regress_gt_5pct": n_reg5,
        "exposed6_median_E_grid_iso": med_e_iso,
        "exposed6_median_Dd_ratio": med_dd_rat,
    }


def evaluate_track2_9site_mece_verdict(cohort_rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """HB-1 hardened exact CP117 Track 2 MECE evaluator on EVAL_RETEST_EXPOSED_6 (hard-bans S4-STRAT-R2!)."""
    enforce_uniform_9site_scoreboard(cohort_rows, context="evaluate_track2_9site_mece_verdict")
    by_s = {str(r["site_id"]): r for r in cohort_rows}
    complete = len(by_s) == 9 and all(s in by_s for s in ALL_9_SITES)
    if not complete:
        out = {
            "epistemic_stamp": EPISTEMIC_STAMP,
            "scoreboard_lane": LANE_T2_9SITE_UNIFORM,
            "verdict": f"INCOMPLETE ({len(by_s)}/9)",
            "is_complete": False, "G_num": False, "P_iso": False, "P_morph": False,
        }
        assert_track2_firewall(out, context="evaluate_track2_9site_mece_verdict")
        return out
    failed_guards = sorted(s for s in ALL_9_SITES if not bool(by_s[s].get("hard_guard_pass")))
    g_num = len(failed_guards) == 0
    exp_rows = [by_s[s] for s in EVAL_RETEST_EXPOSED_6]
    p_iso = all(
        finite_or_none(r.get("E_grid_iso_full")) is not None
        and float(r["E_grid_iso_full"]) <= 1.25
        and finite_or_none(r.get("E_grid_iso_crop160")) is not None
        and float(r["E_grid_iso_crop160"]) <= 1.25
        for r in exp_rows
    )
    w1_s_v = [finite_or_none(r.get("W1_slope_sub")) for r in exp_rows]
    w1_z_v = [finite_or_none(r.get("W1_z_norm_sub")) for r in exp_rows]
    if all(v is not None for v in w1_s_v) and all(v is not None for v in w1_z_v):
        med_w1_s = float(np.median([float(v) for v in w1_s_v]))
        med_w1_z = float(np.median([float(v) for v in w1_z_v]))
        worst_w1_s = float(max(float(v) for v in w1_s_v))
        p_morph = bool(med_w1_s <= 0.10 and med_w1_z <= 0.10 and worst_w1_s <= 0.18)
    else:
        med_w1_s = med_w1_z = worst_w1_s = None
        p_morph = False

    out = {
        "epistemic_stamp": EPISTEMIC_STAMP,
        "scoreboard_lane": LANE_T2_9SITE_UNIFORM,
        "verdict": classify_track2_mece(g_num, p_iso, p_morph),
        "is_complete": True,
        "G_num": g_num, "P_iso": p_iso, "P_morph": p_morph,
        "n_guard_fail": len(failed_guards), "guard_fail_sites": failed_guards,
        "exposed6_median_W1_slope_sub": med_w1_s,
        "exposed6_median_W1_z_norm_sub": med_w1_z,
        "exposed6_worst_W1_slope_sub": worst_w1_s,
    }
    assert_track2_firewall(out, context="evaluate_track2_9site_mece_verdict")
    return out


def evaluate_s4_strat_r2_verdict(
    s4_rows_by_id: Mapping[str, Mapping[str, Any]],
    cp117_s4_s1_base: Mapping[str, Any],
) -> dict[str, Any]:
    """Evaluate strictly separated DEV-3 S4 mild-stratigraphy pivot (H2_S4_MILD_PASS + 2^3=8 MECE)."""
    complete = all(aid in s4_rows_by_id for aid in S4_PIVOT_ARM_IDS)
    for aid, r in s4_rows_by_id.items():
        enforce_s4_pivot_only(str(r.get("site_id", "")), f"evaluate_s4_strat_r2_verdict:{aid}")
    failed_guards = sorted(aid for aid in S4_PIVOT_ARM_IDS if aid in s4_rows_by_id and not bool(s4_rows_by_id[aid].get("hard_guard_pass")))
    g_num = complete and len(failed_guards) == 0

    nc_row = s4_rows_by_id.get("S4_MILD_NC_BURIED")
    nc_hf = finite_or_none(nc_row.get("max_hard_frac_final")) if nc_row is not None else None
    nc_w1 = finite_or_none(nc_row.get("W1_slope_sub")) if nc_row is not None else None
    p_nc_ok = bool(
        nc_row is not None
        and bool(nc_row.get("hard_guard_pass"))
        and nc_hf is not None and nc_hf < 1.0e-8
        and nc_w1 is not None
    )

    cp117_w1 = float(cp117_s4_s1_base["W1_slope_sub"])
    by_arm: dict[str, dict[str, Any]] = {}
    for aid in ("S4_LITH2_MILD40", "S4_LITH2_MILD50", "S4_LITH1_MIDBENCH"):
        r = s4_rows_by_id.get(aid)
        if r is None:
            by_arm[aid] = {"pass": False, "gates": {}}
            continue
        w1 = finite_or_none(r.get("W1_slope_sub"))
        hi = finite_or_none(r.get("hypsometric_integral"))
        iqr = finite_or_none(r.get("slope_IQR"))
        rel_r = finite_or_none(r.get("abs_rel_R_err_sub"))
        e_f = finite_or_none(r.get("E_grid_iso_full"))
        e_c = finite_or_none(r.get("E_grid_iso_crop160"))
        gates = {
            "hard_guard_pass": bool(r.get("hard_guard_pass")),
            "W1_slope_sub_le_0p095": bool(w1 is not None and w1 <= 0.095),
            "beats_cp117_s4_W1": bool(w1 is not None and w1 < cp117_w1),
            "beats_buried_nc_W1": bool(w1 is not None and nc_w1 is not None and w1 < nc_w1),
            "HI_in_0p45_0p60": bool(hi is not None and 0.45 <= hi <= 0.60),
            "slope_IQR_ge_0p110": bool(iqr is not None and iqr >= 0.110),
            "abs_rel_R_err_le_0p25": bool(rel_r is not None and rel_r <= 0.25),
            "E_iso_le_1p25": bool(e_f is not None and e_f <= 1.25 and e_c is not None and e_c <= 1.25),
        }
        by_arm[aid] = {"pass": all(gates.values()), "gates": gates}

    h2_s4_mild_pass = any(v["pass"] for v in by_arm.values())
    verdict = classify_s4_strat_r2_mece(g_num, h2_s4_mild_pass, p_nc_ok) if complete else f"INCOMPLETE ({len(s4_rows_by_id)}/4)"
    out = {
        "scoreboard_lane": LANE_S4_PIVOT_SEPARATED,
        "strict_separation_notice": "DEV-3 S4 ONLY — HARD-BANNED FROM 9-SITE UNIFORM-ROCK TRACK 2 SCOREBOARD AND MECE VERDICT",
        "is_complete": complete,
        "G_s4_num": g_num,
        "P_s4_nc_ok": p_nc_ok,
        "H2_S4_MILD_PASS": h2_s4_mild_pass,
        "verdict": verdict,
        "n_guard_fail": len(failed_guards),
        "guard_fail_arm_ids": failed_guards,
        "cp117_s4_W1_slope_sub_ref": cp117_w1,
        "buried_nc_W1_slope_sub": nc_w1,
        "buried_nc_max_hard_frac_final": nc_hf,
        "by_arm": by_arm,
    }
    assert_track2_firewall(out, context="evaluate_s4_strat_r2_verdict")
    return out


# ---------------------------------------------------------------------------
# DEV-3 Self-Verification Bit-Parity Gate (0.000e+00 m vs Certified CP118-B)
# ---------------------------------------------------------------------------
def verify_dev3_cp118b_bit_parity(
    t1_etas_by_site: Mapping[str, np.ndarray | None],
    t2_s1_arrays_by_site: Mapping[str, Mapping[str, np.ndarray] | None],
    *,
    phase3_dir: Path = PHASE3_DIR,
) -> dict[str, Any]:
    """Assert 0.000e+00 m exact determinism on T1 S1/S4/S8 and T2 s_1 S1/S8 vs pinned CP118-B .npz."""
    p3 = Path(phase3_dir)
    t1_checks: dict[str, Any] = {}
    for sid in DEV_3_SITES:
        pin_key = f"CP118B_PARITY_T1_{sid}"
        pin = PINNED_CP118B_CERTIFIED_12[pin_key]
        _verify_one_pin(p3, pin_key, pin)
        eta_new = t1_etas_by_site.get(sid)
        if eta_new is None:
            t1_checks[sid] = {"pass": False, "max_abs_eta_diff_m": None, "reason": "missing_new_eta"}
            continue
        with np.load(p3 / pin["rel_path"], allow_pickle=False) as dat:
            eta_ref = np.array(dat["eta"], dtype=np.float64, copy=True)
        diff = float(np.max(np.abs(np.asarray(eta_new, dtype=np.float64) - eta_ref)))
        t1_checks[sid] = {"pass": diff == 0.0, "max_abs_eta_diff_m": diff}

    t2_checks: dict[str, Any] = {}
    for sid in ("S1", "S8"):
        pin_key = f"CP118B_PARITY_T2_{sid}"
        pin = PINNED_CP118B_CERTIFIED_12[pin_key]
        _verify_one_pin(p3, pin_key, pin)
        arrs = t2_s1_arrays_by_site.get(sid)
        if arrs is None or arrs.get("eta") is None or arrs.get("H") is None:
            t2_checks[sid] = {"pass": False, "max_abs_eta_diff_m": None, "max_abs_H_diff_m": None, "reason": "missing_new_arrays"}
            continue
        with np.load(p3 / pin["rel_path"], allow_pickle=False) as dat:
            eta_ref = np.array(dat["eta"], dtype=np.float64, copy=True)
            h_ref = np.array(dat["H"], dtype=np.float64, copy=True)
        d_eta = float(np.max(np.abs(np.asarray(arrs["eta"], dtype=np.float64) - eta_ref)))
        d_h = float(np.max(np.abs(np.asarray(arrs["H"], dtype=np.float64) - h_ref)))
        t2_checks[sid] = {"pass": (d_eta == 0.0 and d_h == 0.0), "max_abs_eta_diff_m": d_eta, "max_abs_H_diff_m": d_h}

    t1_all = all(v["pass"] for v in t1_checks.values())
    t2_all = all(v["pass"] for v in t2_checks.values())
    return {
        "pass": bool(t1_all and t2_all),
        "track1_dev3_pass": t1_all,
        "track2_s1_s8_pass": t2_all,
        "track1_checks": t1_checks,
        "track2_checks": t2_checks,
    }


# ---------------------------------------------------------------------------
# Isolated Spawned Child PERM_4A-1 Execution (NB-4 Clean Pipe Close)
# ---------------------------------------------------------------------------
def _fill_struct(
    cls: type[ctypes.Structure],
    fields: Sequence[tuple[str, Any]],
    values: Mapping[str, Any],
) -> Any:
    obj = cls()
    for name, ft in fields:
        val = values[name]
        if hasattr(ft, "_length_"):
            arr = getattr(obj, name)
            for k in range(ft._length_):
                arr[k] = val[k]
        else:
            setattr(obj, name, val)
    return obj


def _child_run_fv(
    conn: Any,
    dylib_path: str,
    dylib_sha: str,
    cfg_values: dict[str, Any],
    fv_values: dict[str, Any],
    init_R: np.ndarray,
) -> None:
    msg: dict[str, Any] = {}
    try:
        os.environ["OMP_NUM_THREADS"] = str(max(1, int(fv_values.get("fv_n_threads", 1))))
        os.environ["KMP_BLOCKTIME"] = "1"
        t0 = time.perf_counter()
        if sha256_file(dylib_path) != dylib_sha:
            raise GuardError("PERM_4A-1 binary SHA-256 mismatch in child")
        lib = ctypes.CDLL(dylib_path)

        ip = ctypes.POINTER(_I)
        dp = ctypes.POINTER(ctypes.c_double)
        abi_fn = lib.space_lem_v2_fv_abi_info
        abi_fn.argtypes = [ip, ip, ip, ip, ip]
        abi_fn.restype = None
        cs, fcs, ds, fds, oe = _I(), _I(), _I(), _I(), _I()
        abi_fn(ctypes.byref(cs), ctypes.byref(fcs), ctypes.byref(ds), ctypes.byref(fds), ctypes.byref(oe))
        if (cs.value, fcs.value, ds.value, fds.value, oe.value) != (
            ctypes.sizeof(SimConfigV2), ctypes.sizeof(FVConfig),
            ctypes.sizeof(SimDiagnosticsV2), ctypes.sizeof(FVDiagnostics), 1,
        ):
            raise GuardError("PERM_4A-1 runtime ABI check failed in child")

        fn = lib.run_space_lem_v2_fv
        fn.argtypes = [
            ctypes.POINTER(SimConfigV2), ctypes.POINTER(FVConfig),
            dp, dp, dp, dp, dp, dp, dp, dp, dp,
            _I, _I, ip, dp, dp, dp, dp, dp, dp, dp,
            ctypes.POINTER(SimDiagnosticsV2), ctypes.POINTER(FVDiagnostics),
        ]
        fn.restype = _I

        cfg = _fill_struct(SimConfigV2, V2_SIMCONFIG_FIELDS, cfg_values)
        fv_cfg = _fill_struct(FVConfig, FVCONFIG_FIELDS, fv_values)
        ny, nx = int(cfg_values["ny"]), int(cfg_values["nx"])
        N = ny * nx
        R0c = np.ascontiguousarray(init_R, dtype=np.float64).ravel()
        if R0c.size != N:
            raise GuardError("init_R size mismatch in PERM_4A-1 child")
        null = dp()
        out_eta = np.empty(N, dtype=np.float64)
        out_R = np.empty(N, dtype=np.float64)
        out_H = np.empty(N, dtype=np.float64)
        diag = SimDiagnosticsV2()
        fdiag = FVDiagnostics()
        out_n_nodes = _I()

        t1 = time.perf_counter()
        rc = fn(
            ctypes.byref(cfg), ctypes.byref(fv_cfg),
            R0c.ctypes.data_as(dp), null,
            out_eta.ctypes.data_as(dp), out_R.ctypes.data_as(dp), out_H.ctypes.data_as(dp),
            null, null, null, null,
            ctypes.c_int32(0), ctypes.c_int32(0), ctypes.byref(out_n_nodes),
            null, null, null, null, null, null, null,
            ctypes.byref(diag), ctypes.byref(fdiag),
        )
        t2 = time.perf_counter()

        eta2d = out_eta.reshape(ny, nx)
        R2d = out_R.reshape(ny, nx)
        H2d = out_H.reshape(ny, nx)
        ring_err = compute_ring_err_m(eta2d, R0c.reshape(ny, nx))
        msg = {
            "solver": "PERM_4A1",
            "rc": int(rc),
            "diag": {
                f[0]: (int(getattr(diag, f[0])) if f[1] is _I else finite_or_none(getattr(diag, f[0])))
                for f in V2_SIMDIAG_FIELDS
            },
            "fv_diag": {
                f[0]: (int(getattr(fdiag, f[0])) if f[1] is _I else finite_or_none(getattr(fdiag, f[0])))
                for f in FVDIAG_FIELDS
            },
            "eta": eta2d, "R": R2d, "H": H2d,
            "ring_err_m": ring_err,
            "eta_RH_err_m": float(np.max(np.abs(eta2d - (R2d + H2d)))),
            "finite_ok": bool(np.all(np.isfinite(eta2d)) and np.all(np.isfinite(R2d)) and np.all(np.isfinite(H2d))),
            "load_wall_s": t1 - t0, "call_wall_s": t2 - t1, "error": None,
        }
    except BaseException as exc:
        msg = {"error": f"{type(exc).__name__}: {exc}"}
    try:
        conn.send(msg)
    finally:
        conn.close()


def run_perm4a1_fv(
    site_id: str,
    cfg_values: Mapping[str, Any],
    fv_values: Mapping[str, Any],
    init_R: np.ndarray,
    *,
    dylib_info: Mapping[str, Any] | None = None,
    timeout_s: float = 3600.0,
) -> dict[str, Any]:
    enforce_valid_site(site_id, "run_perm4a1_fv")
    info = dict(dylib_info) if dylib_info is not None else ensure_perm4a1_dylib(allow_build=True)
    cfg = dict(cfg_values)
    cfg.setdefault("strang_split", 1)
    cfg.setdefault("omp_threads", 1)
    fv = dict(fv_values)
    fv.setdefault("fv_strang_split", 1)
    fv.setdefault("fv_n_threads", 1)

    ctx = multiprocessing.get_context("spawn")
    rconn, wconn = ctx.Pipe(duplex=False)
    proc = ctx.Process(
        target=_child_run_fv,
        args=(wconn, str(info["dylib_path"]), str(info["dylib_sha256"]), cfg, fv, init_R),
    )
    t0 = time.perf_counter()
    msg: dict[str, Any] | None = None
    try:
        proc.start()
        wconn.close()
        if rconn.poll(float(timeout_s)):
            try:
                msg = rconn.recv()
            except EOFError:
                msg = {"error": "child exited without payload"}
    finally:
        try:
            rconn.close()
        except Exception:
            pass
    wall = time.perf_counter() - t0
    if msg is None:
        proc.terminate()
        proc.join(10)
        if proc.is_alive():
            proc.kill()
            proc.join(5)
        return {
            "ok": False, "timeout": True, "rc": -1, "exitcode": proc.exitcode,
            "finite_ok": False, "error": "per-call wall cap exceeded", "wall_s": wall,
        }
    proc.join(30)
    if not isinstance(msg, dict):
        msg = {"error": "non-dict child payload"}
    msg["timeout"] = False
    msg["wall_s"] = wall
    msg["exitcode"] = proc.exitcode
    diag_d = msg.get("diag") if isinstance(msg.get("diag"), dict) else None
    msg["ok"] = bool(
        not msg.get("timeout")
        and msg.get("error") is None
        and msg.get("rc") == 0
        and diag_d is not None
        and diag_d.get("ok") == 1
        and msg.get("finite_ok") is True
        and msg.get("eta") is not None
        and msg.get("H") is not None
    )
    return msg


# ---------------------------------------------------------------------------
# Wave Execution Helpers (HB-1 Atomic Failure Receipts & Isolated Wave Loop)
# ---------------------------------------------------------------------------
def _save_t1_npz(npz_path: Path, eta: np.ndarray) -> dict[str, Any]:
    npz_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = npz_path.parent / f".tmp_{npz_path.stem}_{os.getpid()}.npz"
    np.savez_compressed(tmp, eta=np.ascontiguousarray(eta, dtype=np.float64))
    os.replace(tmp, npz_path)
    return {"bytes": npz_path.stat().st_size, "sha256": sha256_file(npz_path)}


def _save_t2_npz(npz_path: Path, eta: np.ndarray, H: np.ndarray) -> dict[str, Any]:
    npz_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = npz_path.parent / f".tmp_{npz_path.stem}_{os.getpid()}.npz"
    np.savez_compressed(
        tmp,
        eta=np.ascontiguousarray(eta, dtype=np.float64),
        H=np.ascontiguousarray(H, dtype=np.float64),
    )
    os.replace(tmp, npz_path)
    return {"bytes": npz_path.stat().st_size, "sha256": sha256_file(npz_path)}


def _describe_solver_failure(res: Mapping[str, Any] | None) -> str:
    if not isinstance(res, Mapping):
        return "solver returned non-mapping result"
    parts: list[str] = []
    if res.get("error"):
        parts.append(str(res["error"]))
    if res.get("timeout"):
        parts.append("timeout=True")
    if res.get("rc") not in (None, 0):
        parts.append(f"rc={res.get('rc')}")
    if res.get("exitcode") not in (None, 0):
        parts.append(f"exitcode={res.get('exitcode')}")
    diag = res.get("diag") if isinstance(res.get("diag"), Mapping) else None
    if diag is None or diag.get("ok") != 1:
        parts.append(f"diag_ok={None if diag is None else diag.get('ok')}")
    if res.get("finite_ok") is not True:
        parts.append(f"finite_ok={res.get('finite_ok')}")
    return "; ".join(parts) if parts else "solver failed with unspecified status"


def _make_failure_receipt(
    run_spec: Mapping[str, Any],
    error_msg: str,
    *,
    solver_res: Mapping[str, Any] | None = None,
    ic_sha: str | None = None,
) -> dict[str, Any]:
    is_t1 = run_spec["track"] == "TRACK1_B9_DEM_RECON"
    res = solver_res if isinstance(solver_res, Mapping) else {}
    receipt: dict[str, Any] = {
        "run_id": str(run_spec["run_id"]),
        "arm_id": str(run_spec["arm_id"]),
        "display_label": str(run_spec["display_label"]),
        "wave": str(run_spec["wave"]),
        "track": str(run_spec["track"]),
        "block": str(run_spec["block"]),
        "scoreboard_lane": str(run_spec["scoreboard_lane"]),
        "realization_id": str(run_spec["realization_id"]),
        "site_id": enforce_valid_site(str(run_spec["site_id"]), f"failure_receipt:{run_spec['run_id']}"),
        "scored_sites": list(run_spec["scored_sites"]),
        "seed_id": run_spec.get("seed_id"),
        "fv_mesh_seed": int(run_spec["fv_mesh_seed"]),
        "role": str(run_spec["role"]),
        "is_stratified": bool(run_spec["is_stratified"]),
        "s_crit_eff": float(run_spec["s_crit_eff"]),
        "s_crit_base": float(run_spec["cfg"]["S_crit"]),
        "cfg_hash": str(run_spec["cfg_hash"]),
        "ic_sha256": ic_sha,
        "npz_schema": "float64_eta_only" if is_t1 else "float64_eta_H",
        "npz_rel_path": None,
        "npz_bytes": 0,
        "npz_sha256": None,
        "ok": False,
        "error": str(error_msg),
        "timeout": bool(res.get("timeout", False)),
        "rc": int(res["rc"]) if res.get("rc") is not None else -1,
        "exitcode": res.get("exitcode"),
        "finite_ok": bool(res.get("finite_ok", False)),
        "ring_err_m": finite_or_none(res.get("ring_err_m")),
        "eta_RH_err_m": finite_or_none(res.get("eta_RH_err_m")),
        "wall_s": finite_or_none(res.get("wall_s")),
        "diag": res.get("diag") if isinstance(res.get("diag"), Mapping) else None,
        "fv_diag": res.get("fv_diag") if isinstance(res.get("fv_diag"), Mapping) else None,
        "hard_guard_pass": False,
        "status_badge": "GUARD_FAIL",
    }
    if not is_t1:
        assert_track2_firewall(receipt, context=f"track2_failure_meta:{run_spec['run_id']}")
    return receipt


def _run_subdir_pair(run_spec: Mapping[str, Any]) -> tuple[str, str]:
    lane = str(run_spec["scoreboard_lane"])
    if lane == LANE_T1_9SITE:
        return "track1_npz", "track1_meta"
    if lane == LANE_S4_PIVOT_SEPARATED:
        return "s4_pivot_npz", "s4_pivot_meta"
    return "track2_npz", "track2_meta"


def _worker_run_arm(job: dict[str, Any]) -> dict[str, Any]:
    """HB-1 hardened worker: atomically writes failure receipt on any solver failure or exception."""
    run_spec = job["run"]
    rid = str(run_spec["run_id"])
    sid = enforce_valid_site(str(run_spec["site_id"]), f"_worker_run_arm:{rid}")
    if run_spec["scoreboard_lane"] == LANE_S4_PIVOT_SEPARATED:
        enforce_s4_pivot_only(sid, f"_worker_run_arm:{rid}")
    npz_path = Path(job["npz_path"])
    meta_path = Path(job["meta_path"])
    cfg_hash = str(run_spec["cfg_hash"])
    rel_base = Path(job["rel_base"]) if job.get("rel_base") else REPO_ROOT
    is_t1 = run_spec["track"] == "TRACK1_B9_DEM_RECON"

    if npz_path.is_file() and meta_path.is_file():
        meta = strict_json_load(meta_path)
        if (
            meta.get("ok") is True
            and meta.get("cfg_hash") == cfg_hash
            and sha256_file(npz_path) == meta.get("npz_sha256")
        ):
            return meta

    ic_sha: str | None = None
    try:
        if is_t1:
            sdem = load_site_dem(sid)
            init_r = sdem["IC_BC"]
            ic_sha = sha256_bytes(np.ascontiguousarray(init_r, dtype=np.float64).tobytes())
        else:
            init_r, ic_info = generate_pink_noise_ic(str(run_spec["seed_id"]), nx=240, ny=240, dx=DX_M)
            ic_sha = ic_info["sha256"]

        res = run_perm4a1_fv(sid, run_spec["cfg"], run_spec["fv_cfg"], init_r, dylib_info=job["dylib_info"])
        if not res.get("ok"):
            receipt = _make_failure_receipt(run_spec, _describe_solver_failure(res), solver_res=res, ic_sha=ic_sha)
            _atomic_write_text(meta_path, dumps_strict(receipt))
            return receipt

        npz_info = _save_t1_npz(npz_path, res["eta"]) if is_t1 else _save_t2_npz(npz_path, res["eta"], res["H"])
        meta = {
            "run_id": rid,
            "arm_id": str(run_spec["arm_id"]),
            "display_label": str(run_spec["display_label"]),
            "wave": str(run_spec["wave"]),
            "track": str(run_spec["track"]),
            "block": str(run_spec["block"]),
            "scoreboard_lane": str(run_spec["scoreboard_lane"]),
            "realization_id": str(run_spec["realization_id"]),
            "site_id": sid,
            "scored_sites": list(run_spec["scored_sites"]),
            "seed_id": run_spec.get("seed_id"),
            "fv_mesh_seed": int(run_spec["fv_mesh_seed"]),
            "role": str(run_spec["role"]),
            "is_stratified": bool(run_spec["is_stratified"]),
            "s_crit_eff": float(run_spec["s_crit_eff"]),
            "s_crit_base": float(run_spec["cfg"]["S_crit"]),
            "cfg_hash": cfg_hash,
            "ic_sha256": ic_sha,
            "npz_schema": "float64_eta_only" if is_t1 else "float64_eta_H",
            "npz_rel_path": to_repo_rel_path(npz_path, rel_base=rel_base),
            "npz_bytes": npz_info["bytes"],
            "npz_sha256": npz_info["sha256"],
            "ok": True,
            "error": None,
            "timeout": False,
            "rc": int(res["rc"]),
            "exitcode": res.get("exitcode"),
            "finite_ok": bool(res["finite_ok"]),
            "ring_err_m": finite_or_none(res.get("ring_err_m")),
            "eta_RH_err_m": finite_or_none(res.get("eta_RH_err_m")),
            "wall_s": finite_or_none(res.get("wall_s")),
            "diag": res["diag"],
            "fv_diag": res.get("fv_diag"),
        }
        if not is_t1:
            assert_track2_firewall(meta, context=f"track2_meta:{rid}")
        _atomic_write_text(meta_path, dumps_strict(meta))
        return meta
    except Exception as exc:
        receipt = _make_failure_receipt(run_spec, f"{type(exc).__name__}: {exc}", ic_sha=ic_sha)
        _atomic_write_text(meta_path, dumps_strict(receipt))
        return receipt


def _execute_wave_runs(
    wave_name: str,
    workers: int,
    *,
    results_dir: Path = RESULTS_DIR,
    rel_base: Path = REPO_ROOT,
    worker_fn: Any = _worker_run_arm,
    runs_override: Sequence[Mapping[str, Any]] | None = None,
    dylib_info_override: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """HB-1 hardened wave executor: isolates per-future failures, writes receipts, continues remaining runs."""
    if runs_override is None:
        verify_all_33_pins()
        if not verify_perm4a1_abi()["pass"]:
            raise GuardError("PERM_4A-1 ABI verification failed")
        dylib_info = dict(dylib_info_override) if dylib_info_override is not None else ensure_perm4a1_dylib(allow_build=True)
        entries = load_frozen_manifest_9site()
        all_runs = build_all_37_runs(entries)
        wave_runs = [r for r in all_runs if r["wave"] == wave_name]
    else:
        dylib_info = dict(dylib_info_override) if dylib_info_override is not None else {}
        wave_runs = [dict(r) for r in runs_override]

    if not wave_runs:
        raise GuardError(f"No runs registered for wave {wave_name!r}")

    wave_runs_lpt = sorted(wave_runs, key=lambda r: (-float(r["est_wall_s"]), str(r["run_id"])))
    rdir = Path(results_dir)
    jobs: list[dict[str, Any]] = []
    for run_spec in wave_runs_lpt:
        npz_sub, meta_sub = _run_subdir_pair(run_spec)
        (rdir / npz_sub).mkdir(parents=True, exist_ok=True)
        (rdir / meta_sub).mkdir(parents=True, exist_ok=True)
        jobs.append({
            "run": run_spec,
            "npz_path": str(rdir / npz_sub / f"{run_spec['run_id']}.npz"),
            "meta_path": str(rdir / meta_sub / f"{run_spec['run_id']}.json"),
            "rel_base": str(rel_base),
            "dylib_info": dylib_info,
        })

    print(f"[CP118-C wave={wave_name}] Executing {len(jobs)} runs at P={workers} (OMP_NUM_THREADS=1)...", flush=True)
    metas: list[dict[str, Any]] = []
    failed_ids: list[str] = []

    def _record_meta(m: dict[str, Any], job: Mapping[str, Any]) -> None:
        rid = str(job["run"]["run_id"])
        metas.append(m)
        if m.get("ok") is True:
            print(f"  [DONE] {rid} (wall={m.get('wall_s') or 0.0:.1f}s, npz={m.get('npz_bytes', 0)/1048576:.2f} MiB)", flush=True)
        else:
            failed_ids.append(rid)
            print(f"  [FAIL] {rid} (GUARD_FAIL: {m.get('error')})", flush=True)

    if int(workers) <= 1:
        for j in jobs:
            try:
                m = worker_fn(j)
            except Exception as exc:
                m = _make_failure_receipt(j["run"], f"worker_exception: {type(exc).__name__}: {exc}")
                _atomic_write_text(Path(j["meta_path"]), dumps_strict(m))
            _record_meta(m, j)
    else:
        ctx = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=int(workers), mp_context=ctx) as ex:
            futs = {ex.submit(worker_fn, j): j for j in jobs}
            for fut in as_completed(futs):
                j = futs[fut]
                try:
                    m = fut.result()
                except Exception as exc:
                    m = _make_failure_receipt(j["run"], f"future_exception: {type(exc).__name__}: {exc}")
                    _atomic_write_text(Path(j["meta_path"]), dumps_strict(m))
                _record_meta(m, j)

    return {
        "wave": wave_name,
        "n_total": len(jobs),
        "n_ok": len(jobs) - len(failed_ids),
        "n_failed": len(failed_ids),
        "failed_run_ids": sorted(failed_ids),
        "metas": metas,
    }


# ---------------------------------------------------------------------------
# Mode 1: dry-run (ZERO Solver Execution, ZERO Files Written)
# ---------------------------------------------------------------------------
def run_dry_run(*, workers: int = 4) -> dict[str, Any]:
    pins = verify_all_33_pins()
    abi = verify_perm4a1_abi()
    if not abi["pass"]:
        raise GuardError(f"PERM_4A-1 ABI verification failed: {abi}")
    mece = verify_all_cp118c_mece_truth_tables()
    if not mece["pass"]:
        raise GuardError(f"MECE truth tables failed: {mece}")
    dylib = ensure_perm4a1_dylib(allow_build=False)
    entries = load_frozen_manifest_9site()
    cp117_base = load_cp117_9site_baselines()
    cp118b_base = load_cp118b_certified_baselines()
    runs = build_all_37_runs(entries)
    by_id = {r["run_id"]: r for r in runs}

    # Verify exact CP118-B cfg_hash parity on all 5 DEV-3 parity runs!
    cfg_parity = {
        rid: (by_id[rid]["cfg_hash"] == exp_h)
        for rid, exp_h in CP118B_EXPECTED_CFG_HASHES.items()
    }
    if not all(cfg_parity.values()):
        raise GuardError(f"CP118-B cfg_hash parity check failed: {cfg_parity}")

    p_eff = max(1, int(workers))

    def _wave_est(wname: str) -> dict[str, Any]:
        wr = [r for r in runs if r["wave"] == wname]
        core_s = sum(float(r["est_wall_s"]) for r in wr)
        loads = [0.0] * p_eff
        for r in sorted(wr, key=lambda x: -float(x["est_wall_s"])):
            i_min = int(np.argmin(loads))
            loads[i_min] += float(r["est_wall_s"])
        wall_min = max(loads) / 60.0 if loads else 0.0
        npz_mib = sum(int(r["est_npz_bytes"]) for r in wr) / float(1024 * 1024)
        return {
            "n_runs": len(wr),
            "est_core_min": round(core_s / 60.0, 2),
            "est_wall_min_p4": round(wall_min, 2),
            "est_npz_mib": round(npz_mib, 2),
        }

    w1 = _wave_est("wave1-t1")
    w1b = _wave_est("wave1b-s4-pivot")
    w2a = _wave_est("wave2-t2a")
    w3b = _wave_est("wave3-t2b")
    proj_wall_min = round(w1["est_wall_min_p4"] + w1b["est_wall_min_p4"] + w2a["est_wall_min_p4"] + w3b["est_wall_min_p4"] + 0.75, 2)
    proj_npz_mib = round(w1["est_npz_mib"] + w1b["est_npz_mib"] + w2a["est_npz_mib"] + w3b["est_npz_mib"], 2)
    proj_media_mib = 22.0
    proj_meta_csv_mib = 1.0
    proj_total_mib = round(proj_npz_mib + proj_media_mib + proj_meta_csv_mib, 2)

    s4_roering = {
        r["arm_id"]: round(compute_roering_cliff_flux_capacity_m(r["cfg"]), 2)
        for r in runs if r["block"] == "S4-STRAT-R2"
    }

    return {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "epistemic_stamp": EPISTEMIC_STAMP,
        "mode": "dry-run",
        "solver_runs_executed": 0,
        "dev3_sites": list(DEV_3_SITES),
        "eval_retest_exposed_6_sites": list(EVAL_RETEST_EXPOSED_6),
        "pins_verified": pins["total_verified_pins"],
        "abi_verified": abi["pass"],
        "abi_sizes_bytes": abi["sizes_bytes"],
        "mece_3x8_verified": mece["pass"],
        "cp118b_dev3_cfg_hash_parity": cfg_parity,
        "s4_strat_r2_roering_q_over_u_m": s4_roering,
        "perm4a1_binary": {
            "source_mode": dylib["source_mode"],
            "dylib_rel_path": dylib["dylib_rel_path"],
            "dylib_bytes": dylib["dylib_bytes"],
            "dylib_sha256": dylib["dylib_sha256"],
            "src_sha256": dylib["src_sha256"],
        },
        "run_counts": {
            "total_unique_runs": len(runs),
            "track1_9site_ulow": sum(1 for r in runs if r["block"] == "CP118C-T1-ULOW"),
            "track2_9site_kfv072_unique": sum(1 for r in runs if r["block"] == "CP118C-T2-KFV072"),
            "track2_9site_kfv072_scored_site_seeds": 27,
            "s4_strat_r2_pivot_separated": sum(1 for r in runs if r["block"] == "S4-STRAT-R2"),
        },
        "waves": {
            "wave1-t1": w1, "wave1b-s4-pivot": w1b,
            "wave2-t2a": w2a, "wave3-t2b": w3b,
        },
        "budget_projection": {
            "workers": p_eff,
            "omp_threads_per_worker": 1,
            "projected_total_wall_min": proj_wall_min,
            "hard_wall_cap_min": WALL_CAP_MINUTES,
            "wall_within_cap": proj_wall_min <= WALL_CAP_MINUTES,
            "projected_npz_mib": proj_npz_mib,
            "projected_media_24png_mib": proj_media_mib,
            "projected_meta_csv_mib": proj_meta_csv_mib,
            "projected_total_disk_mib": proj_total_mib,
            "hard_disk_cap_mib": round(RESULTS_DISK_CAP_BYTES / float(1024 * 1024), 1),
            "disk_within_cap": proj_total_mib <= (RESULTS_DISK_CAP_BYTES / float(1024 * 1024)),
        },
        "upstream_baselines_verified": {
            "cp117_track1_sites": len(cp117_base["track1_regime_p_perm4a1"]),
            "cp117_track2_sites": len(cp117_base["track2_regime_p_perm4a1_site"]),
            "cp118b_track1_arms": len(cp118b_base["track1_by_id"]),
            "cp118b_track2_arms": len(cp118b_base["track2_by_id"]),
        },
    }


# ---------------------------------------------------------------------------
# CSV Schemas & Mode 6: finalize (HB-1 Safe, Parity-Verified, 24 PNGs, 0o444)
# ---------------------------------------------------------------------------
TRACK1_CSV_COLS: tuple[str, ...] = (
    "run_id", "block", "scoreboard_lane", "site_id", "candidate_id", "name", "split_group",
    "param_regime", "solver", "mesh_seed",
    "R_obs_m", "RMSE_B0_m", "rel_RMSE_B0_pct", "F1_50m_B0", "Chamfer_m_B0",
    "RMSE_m", "rel_RMSE_pct", "Delta_RMSE_vs_B0_m", "Delta_RMSE_pct", "SS_B0",
    "MAE_m", "bias_m", "unbiased_RMSE_m", "ridge_top20_bias_m", "slope_RMSE",
    "W1_slope", "W1_z_norm", "F1_50m", "P50", "R50", "Chamfer_m",
    "F1_50m_main", "rank_matched_f1_50m", "Dd_sim", "Dd_obs", "Dd_ratio",
    "E_grid_iso_basin", "flute_4_8", "psd_beta_2d", "total_rock_eroded_m3",
    "diag_ok", "finite_ok", "cum_rel_mass_residual", "max_step_rel_mass_residual",
    "ring_err_m", "eta_RH_err_m", "n_4nb_gt_Sc", "frac_4nb_gt_Sc_pct",
    "mean_H_final_m", "max_H_final_m", "total_diff_substeps", "wall_s",
    "hard_guard_pass", "status_badge", "abort_error",
)

TRACK2_PER_SEED_CSV_COLS: tuple[str, ...] = (
    "run_id", "block", "role", "is_stratified", "lith_mode", "scoreboard_lane",
    "site_id", "candidate_id", "name", "split_group", "solver", "seed_id", "fv_mesh_seed",
    "shared_realization_id", "M_SUB_MATCH_w1_convention",
    "R_obs_sub_m", "slope_q50_obs_sub", "slope_IQR_obs_sub", "Dd_obs_sub", "k_sn_045_obs_sub", "HI_obs_sub",
    "E_grid_iso_full", "E_grid_iso_crop160", "cardinal_0_90_ratio", "diagonal_45_135_ratio",
    "beta_2D", "flute", "n_emergent_ge2", "A_sub1_km2", "R_sub1_m", "p95_minus_p05_m",
    "slope_q50", "slope_q90", "slope_IQR", "k_sn_045_m", "k_sn_050_m", "theta",
    "Dd_km_per_km2", "valley_2edt_med_m", "hypsometric_integral", "n_gt_1p25",
    "W1_slope_sub", "W1_z_norm_sub", "W1_slope_sub_eqmean", "W1_z_norm_sub_eqmean",
    "rel_R_err_sub", "abs_rel_R_err_sub", "slope_q50_err_sub", "slope_IQR_err_sub",
    "k_sn_ratio_sub", "k_sn_050_ratio_sub", "G5_n_passed_of_13_sub",
    "macro_context_label", "R_obs_basin_macro_context_m", "W1_slope_basin",
    "W1_z_norm_basin", "rel_R_err_basin", "ok", "diag_ok", "finite_ok",
    "cum_rel_mass_residual", "max_step_rel_mass_residual", "ring_err_m", "eta_RH_err_m",
    "n_4nb_gt_Sc_local", "frac_4nb_gt_Sc_local_pct", "max_s4_over_Sc_local", "max_hard_frac_final",
    "n_4nb_gt_Sc_base", "s_crit_eff", "max_H_final_m",
    "total_diff_substeps", "wall_s", "hard_guard_pass", "iso_pass", "morph_pass",
    "status_badge", "abort_error",
)

TRACK2_SITE_SUMMARY_CSV_COLS: tuple[str, ...] = (
    "scoreboard_lane", "site_id", "candidate_id", "name", "split_group", "param_regime", "solver",
    "n_seeds", "n_ok_seeds", "shared_realization_id", "M_SUB_MATCH_w1_convention", "macro_context_label",
    "R_obs_sub_m", "E_grid_iso_full", "E_grid_iso_full_std", "E_grid_iso_crop160", "E_grid_iso_crop160_std",
    "beta_2D", "flute", "R_sub1_m", "R_sub1_m_std", "R_sub1_m_cv_pct", "p95_minus_p05_m",
    "slope_q50", "slope_q90", "slope_IQR", "k_sn_045_m", "k_sn_050_m", "Dd_km_per_km2", "hypsometric_integral",
    "W1_slope_sub", "W1_slope_sub_std", "W1_z_norm_sub", "W1_z_norm_sub_std",
    "W1_slope_sub_eqmean", "W1_z_norm_sub_eqmean", "rel_R_err_sub", "abs_rel_R_err_sub",
    "slope_q50_err_sub", "slope_IQR_err_sub", "k_sn_ratio_sub", "k_sn_050_ratio_sub",
    "G5_n_passed_of_13_sub", "W1_slope_basin", "rel_R_err_basin",
    "max_cum_rel_mass_residual", "max_step_rel_mass_residual", "max_ring_err_m",
    "max_frac_4nb_gt_Sc_local_pct", "max_s4_over_Sc_local", "wall_s",
    "hard_guard_pass", "iso_pass", "morph_pass", "status_badge", "abort_error",
)


def _compute_emergent_slope_array_quick(z: np.ndarray, dx: float = DX_M) -> np.ndarray:
    """Extract emergent closed-catchment slope vector for CDF baseline overlay."""
    topo = d8_topology(z, dx=dx)
    em = extract_emergent_closed_catchments(z, topo, dx=dx)
    gy, gx = np.gradient(z, dx)
    cgrad = np.hypot(gx, gy)
    if em["n_emergent_ge2"] >= 1:
        return cgrad[em["union_mask"]]
    return cgrad[1:-1, 1:-1].ravel()


def run_finalize(
    *,
    freeze_0444: bool = True,
    results_dir: Path = RESULTS_DIR,
    rel_base: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Verify all 33 pins, all 37 receipts, 5 DEV-3 bit-parity gates, evaluate 3 MECE classifiers, render 24 PNGs & freeze."""
    import cp118c_media_and_reporting as media_mod

    t0 = time.perf_counter()
    rdir = Path(results_dir)
    pins = verify_all_33_pins()
    abi = verify_perm4a1_abi()
    if not abi["pass"]:
        raise GuardError("PERM_4A-1 ABI verification failed at finalize")
    dylib = ensure_perm4a1_dylib(allow_build=False)
    entries = load_frozen_manifest_9site()
    cp117_base = load_cp117_9site_baselines()
    cp118b_base = load_cp118b_certified_baselines()
    inv_map_117 = load_cp117_inventory_sha_map()
    runs = build_all_37_runs(entries)

    site_dems = {sid: load_site_dem(sid, site_entries=entries) for sid in ALL_9_SITES}
    b0_by_site = {sid: evaluate_track1_b0_baseline(site_dems[sid], dx=DX_M) for sid in ALL_9_SITES}
    obs_dist_by_site = {sid: extract_observed_site_distributions(site_dems[sid], dx=DX_M) for sid in ALL_9_SITES}

    # --- Part 1: Track 1 9-Site Locked Retest (CP118C-T1-ULOW, 9 runs) ---
    t1_rows: list[dict[str, Any]] = []
    t1_rows_by_site: dict[str, dict[str, Any]] = {}
    t1_etas_by_site: dict[str, np.ndarray | None] = {}
    for run_spec in [r for r in runs if r["block"] == "CP118C-T1-ULOW"]:
        rid = run_spec["run_id"]
        sid = run_spec["site_id"]
        npz_fp = rdir / "track1_npz" / f"{rid}.npz"
        meta_fp = rdir / "track1_meta" / f"{rid}.json"
        if not meta_fp.is_file():
            raise GuardError(f"Missing Track 1 meta receipt for {rid}")
        meta = strict_json_load(meta_fp)
        if meta.get("cfg_hash") != run_spec["cfg_hash"]:
            raise GuardError(f"Track 1 cfg_hash mismatch for {rid}")
        if meta.get("ok") is not True:
            row = build_track1_guard_fail_row(run_spec, site_dems[sid], b0_by_site[sid], meta)
            eta1: np.ndarray | None = None
        else:
            if not npz_fp.is_file() or sha256_file(npz_fp) != meta.get("npz_sha256"):
                raise GuardError(f"Track 1 .npz missing or SHA mismatch for ok=True run {rid}")
            with np.load(npz_fp, allow_pickle=False) as d:
                eta1 = np.array(d["eta"], dtype=np.float64, copy=True)
            row = evaluate_track1_run(
                eta1, site_dems[sid], b0_by_site[sid],
                run_id=rid, block=run_spec["block"], solver_res=meta,
                s_crit_eff=float(run_spec["s_crit_eff"]), dx=DX_M,
            )
        t1_rows.append(row)
        t1_rows_by_site[sid] = row
        t1_etas_by_site[sid] = eta1

    # --- Part 2: Track 2 9-Site Uniform-Rock Locked Retest (CP118C-T2-KFV072, 24 unique runs -> 27 site-seed rows) ---
    t2_per_seed_rows: list[dict[str, Any]] = []
    t2_seed_rows_by_site: dict[str, list[dict[str, Any]]] = {s: [] for s in ALL_9_SITES}
    t2_s1_eta_by_site: dict[str, np.ndarray | None] = {s: None for s in ALL_9_SITES}
    t2_s1_sub1_mask_by_site: dict[str, np.ndarray | None] = {s: None for s in ALL_9_SITES}
    t2_seed_slopes_by_site: dict[str, list[np.ndarray]] = {s: [] for s in ALL_9_SITES}
    t2_s1_arrays_for_parity: dict[str, dict[str, np.ndarray] | None] = {}

    for run_spec in [r for r in runs if r["block"] == "CP118C-T2-KFV072"]:
        rid = run_spec["run_id"]
        real_id = run_spec["realization_id"]
        seed_id = str(run_spec["seed_id"])
        npz_fp = rdir / "track2_npz" / f"{rid}.npz"
        meta_fp = rdir / "track2_meta" / f"{rid}.json"
        if not meta_fp.is_file():
            raise GuardError(f"Missing Track 2 meta receipt for {rid}")
        meta = strict_json_load(meta_fp)
        assert_track2_firewall(meta, context=f"finalize:track2_meta:{rid}")
        if meta.get("cfg_hash") != run_spec["cfg_hash"]:
            raise GuardError(f"Track 2 cfg_hash mismatch for {rid}")

        if meta.get("ok") is not True:
            for sid in run_spec["scored_sites"]:
                row_f = build_track2_guard_fail_row(run_spec, site_dems[sid], meta)
                t2_per_seed_rows.append(row_f)
                t2_seed_rows_by_site[sid].append(row_f)
            continue

        if not npz_fp.is_file() or sha256_file(npz_fp) != meta.get("npz_sha256"):
            raise GuardError(f"Track 2 .npz missing or SHA mismatch for ok=True run {rid}")
        with np.load(npz_fp, allow_pickle=False) as d:
            eta2 = np.array(d["eta"], dtype=np.float64, copy=True)
            h2 = np.array(d["H"], dtype=np.float64, copy=True) if "H" in d.files else None
        if seed_id == "s_1" and real_id in ("S1", "S8") and h2 is not None:
            t2_s1_arrays_for_parity[real_id] = {"eta": eta2, "H": h2}

        intr2, zn_em, slp_em, sub1_m = compute_track2_intrinsic_metrics(
            eta2, H=h2, cfg=run_spec["cfg"],
            s_crit_eff=float(run_spec["s_crit_eff"]), s_crit_base=float(run_spec["cfg"]["S_crit"]),
            solver_res=meta, dx=DX_M,
        )
        for sid in run_spec["scored_sites"]:
            row2 = score_track2_against_site(
                intr2, zn_em, slp_em, site_dems[sid], obs_dist_by_site[sid],
                run_id=rid, block=run_spec["block"], role=run_spec["role"],
                scoreboard_lane=LANE_T2_9SITE_UNIFORM, is_stratified=False, lith_mode=0,
                seed_id=seed_id, fv_mesh_seed=int(run_spec["fv_mesh_seed"]),
                shared_realization_id=real_id,
            )
            t2_per_seed_rows.append(row2)
            t2_seed_rows_by_site[sid].append(row2)
            t2_seed_slopes_by_site[sid].append(slp_em)
            if seed_id == "s_1":
                t2_s1_eta_by_site[sid] = eta2
                t2_s1_sub1_mask_by_site[sid] = sub1_m

    t2_site_cohorts = [aggregate_track2_site_cohort(t2_seed_rows_by_site[s]) for s in ALL_9_SITES]
    t2_cohorts_by_site = {c["site_id"]: c for c in t2_site_cohorts}

    # --- Part 3: Strictly Separated DEV-3 S4 Mild-Stratigraphy Pivot (Block S4-STRAT-R2, 4 runs) ---
    s4_rows: list[dict[str, Any]] = []
    s4_rows_by_id: dict[str, dict[str, Any]] = {}
    s4_etas_by_id: dict[str, np.ndarray | None] = {}
    s4_slopes_by_id: dict[str, np.ndarray] = {}
    for run_spec in [r for r in runs if r["block"] == "S4-STRAT-R2"]:
        rid = run_spec["run_id"]
        enforce_s4_pivot_only(run_spec["site_id"], f"finalize:{rid}")
        npz_fp = rdir / "s4_pivot_npz" / f"{rid}.npz"
        meta_fp = rdir / "s4_pivot_meta" / f"{rid}.json"
        if not meta_fp.is_file():
            raise GuardError(f"Missing S4-STRAT-R2 meta receipt for {rid}")
        meta = strict_json_load(meta_fp)
        assert_track2_firewall(meta, context=f"finalize:s4_pivot_meta:{rid}")
        if meta.get("cfg_hash") != run_spec["cfg_hash"]:
            raise GuardError(f"S4-STRAT-R2 cfg_hash mismatch for {rid}")
        if meta.get("ok") is not True:
            row_s4 = build_track2_guard_fail_row(run_spec, site_dems["S4"], meta)
            eta_s4: np.ndarray | None = None
            slp_s4 = np.array([], dtype=np.float64)
        else:
            if not npz_fp.is_file() or sha256_file(npz_fp) != meta.get("npz_sha256"):
                raise GuardError(f"S4-STRAT-R2 .npz missing or SHA mismatch for ok=True run {rid}")
            with np.load(npz_fp, allow_pickle=False) as d:
                eta_s4 = np.array(d["eta"], dtype=np.float64, copy=True)
                h_s4 = np.array(d["H"], dtype=np.float64, copy=True) if "H" in d.files else None
            intr_s4, zn_s4, slp_s4, _ = compute_track2_intrinsic_metrics(
                eta_s4, H=h_s4, cfg=run_spec["cfg"],
                s_crit_eff=float(run_spec["s_crit_eff"]), s_crit_base=float(run_spec["cfg"]["S_crit"]),
                solver_res=meta, dx=DX_M,
            )
            row_s4 = score_track2_against_site(
                intr_s4, zn_s4, slp_s4, site_dems["S4"], obs_dist_by_site["S4"],
                run_id=rid, block="S4-STRAT-R2", role=run_spec["role"],
                scoreboard_lane=LANE_S4_PIVOT_SEPARATED, is_stratified=True,
                lith_mode=int(run_spec["cfg"]["lith_mode"]),
                seed_id="s_1", fv_mesh_seed=int(run_spec["fv_mesh_seed"]),
                shared_realization_id=rid,
            )
        s4_rows.append(row_s4)
        s4_rows_by_id[rid] = row_s4
        s4_etas_by_id[rid] = eta_s4
        s4_slopes_by_id[rid] = slp_s4

    # --- DEV-3 Self-Verification Bit-Parity Gate vs Certified CP118-B ---
    parity_gate = verify_dev3_cp118b_bit_parity(t1_etas_by_site, t2_s1_arrays_for_parity)

    # --- Aggregates, Paired Comparisons & Three Independent MECE Classifiers ---
    t1_agg = compute_9site_aggregates(t1_rows, TRACK1_AGG_SPECS, is_track2_uniform=False)
    t1_mece = evaluate_track1_9site_mece_verdict(t1_rows)
    t1_paired_vs_cp117_p4a1 = compute_paired_comparison(
        t1_rows, list(cp117_base["track1_regime_p_perm4a1"].values()), TRACK1_AGG_SPECS,
    )
    t1_paired_vs_cp117_e0 = compute_paired_comparison(
        t1_rows, list(cp117_base["track1_regime_p_e0"].values()), TRACK1_AGG_SPECS,
    )
    t1_paired_vs_b0 = compute_paired_comparison(
        t1_rows, list(b0_by_site.values()),
        (("RMSE_m", "lower_better"), ("F1_50m", "higher_better"), ("Chamfer_m", "lower_better"), ("W1_slope", "lower_better")),
    )

    t2_agg = compute_9site_aggregates(t2_site_cohorts, TRACK2_AGG_SPECS, is_track2_uniform=True)
    t2_mece = evaluate_track2_9site_mece_verdict(t2_site_cohorts)
    t2_paired_vs_cp117_p4a1 = compute_paired_comparison(
        t2_site_cohorts, list(cp117_base["track2_regime_p_perm4a1_site"].values()),
        TRACK2_AGG_SPECS, is_track2_uniform=True,
    )
    t2_paired_vs_cp117_e0 = compute_paired_comparison(
        t2_site_cohorts, list(cp117_base["track2_regime_p_e0_site"].values()),
        TRACK2_AGG_SPECS, is_track2_uniform=True,
    )

    s4_eval = evaluate_s4_strat_r2_verdict(s4_rows_by_id, cp117_base["track2_regime_p_perm4a1_seed"][("S4", "s_1")])

    # --- Write Strictly Firewall-Checked CSVs ---
    assert_track2_csv_columns(TRACK2_PER_SEED_CSV_COLS, context="cp118c_track2_9site_per_seed_metrics.csv")
    assert_track2_csv_columns(TRACK2_SITE_SUMMARY_CSV_COLS, context="cp118c_track2_9site_site_summary.csv")
    enforce_uniform_9site_scoreboard(t2_per_seed_rows, context="write:cp118c_track2_9site_per_seed_metrics.csv")
    enforce_uniform_9site_scoreboard(t2_site_cohorts, context="write:cp118c_track2_9site_site_summary.csv")

    _atomic_write_csv(rdir / "cp118c_track1_9site_metrics.csv", TRACK1_CSV_COLS, t1_rows)
    _atomic_write_csv(rdir / "cp118c_track2_9site_per_seed_metrics.csv", TRACK2_PER_SEED_CSV_COLS, t2_per_seed_rows)
    _atomic_write_csv(rdir / "cp118c_track2_9site_site_summary.csv", TRACK2_SITE_SUMMARY_CSV_COLS, t2_site_cohorts)
    _atomic_write_csv(rdir / "cp118c_s4_strat_pivot_metrics.csv", TRACK2_PER_SEED_CSV_COLS, s4_rows)

    # --- Load Verified Read-Only CP117 Track 2 Slope Distributions for CDF Overlays (Cached per Realization) ---
    cp117_t2_slopes_by_real: dict[str, list[np.ndarray]] = {}
    for real_id, scored_sites, _ in T2_REALIZATION_ORDER:
        rep_sid = scored_sites[0]
        slp_list: list[np.ndarray] = []
        for seed_id in TRACK2_SEEDS:
            dat_b = load_cp117_track2_baseline_npz(rep_sid, seed_id, inv_map=inv_map_117)
            slp_list.append(_compute_emergent_slope_array_quick(dat_b["eta"], dx=DX_M))
        cp117_t2_slopes_by_real[real_id] = slp_list
    cp117_t2_slopes_by_site = {sid: cp117_t2_slopes_by_real[SITE_TO_T2_REALIZATION[sid]] for sid in ALL_9_SITES}

    # --- Render All 24 Mandatory PNG Deliverables (Atomic, V-1/V-2/H-1/HB-1, 0% Washout) ---
    media_receipts = media_mod.render_all_cp118c_media(
        out_media_dir=rdir / "media",
        site_dems=site_dems,
        obs_dist_by_site=obs_dist_by_site,
        b0_by_site=b0_by_site,
        cp117_t1_e0=cp117_base["track1_regime_p_e0"],
        cp117_t1_p4a1=cp117_base["track1_regime_p_perm4a1"],
        cp117_t2_e0_site=cp117_base["track2_regime_p_e0_site"],
        cp117_t2_p4a1_site=cp117_base["track2_regime_p_perm4a1_site"],
        cp117_t2_p4a1_seed=cp117_base["track2_regime_p_perm4a1_seed"],
        cp117_t2_slopes_by_site=cp117_t2_slopes_by_site,
        cp118b_t2_by_id=cp118b_base["track2_by_id"],
        t1_rows_by_site=t1_rows_by_site,
        t1_etas_by_site=t1_etas_by_site,
        t1_agg=t1_agg,
        t1_mece=t1_mece,
        t1_paired_vs_cp117_p4a1=t1_paired_vs_cp117_p4a1,
        t2_cohorts_by_site=t2_cohorts_by_site,
        t2_s1_eta_by_site=t2_s1_eta_by_site,
        t2_s1_sub1_mask_by_site=t2_s1_sub1_mask_by_site,
        t2_seed_slopes_by_site=t2_seed_slopes_by_site,
        t2_agg=t2_agg,
        t2_mece=t2_mece,
        s4_rows_by_id=s4_rows_by_id,
        s4_etas_by_id=s4_etas_by_id,
        s4_slopes_by_id=s4_slopes_by_id,
        s4_eval=s4_eval,
        solver_sha12=dylib["src_sha256"][:12],
        rel_base=rel_base,
    )
    if media_receipts["n_total_pngs"] != 24:
        raise GuardError(f"Expected exactly 24 PNGs, rendered {media_receipts['n_total_pngs']}")

    # --- Write Strictly Separated Summary JSONs (Repo-Relative Paths ONLY) ---
    t1_summary = {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "epistemic_stamp": EPISTEMIC_STAMP,
        "track": "TRACK1_B9_DEM_RECON",
        "scoreboard_lane": LANE_T1_9SITE,
        "parameter_rule_provenance": "Locked from guard-clean DEV-3 winner T1-REGD-ULOW certified in CP118-B R2 (68d52ea8...); ZERO tuning on EVAL_RETEST_EXPOSED_6",
        "dev3_sites": list(DEV_3_SITES),
        "eval_retest_exposed_6_sites": list(EVAL_RETEST_EXPOSED_6),
        "dev3_cp118b_bit_parity_gate": parity_gate["track1_checks"],
        "aggregates": t1_agg,
        "mece_evaluation": t1_mece,
        "paired_vs_cp117_perm4a1_regime_p": t1_paired_vs_cp117_p4a1,
        "paired_vs_cp117_e0_regime_p": t1_paired_vs_cp117_e0,
        "paired_vs_b0": t1_paired_vs_b0,
        "media": media_receipts["track1"],
    }

    t2_summary = {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "epistemic_stamp": EPISTEMIC_STAMP,
        "track": "TRACK2_B9_NEARFLAT",
        "scoreboard_lane": LANE_T2_9SITE_UNIFORM,
        "parameter_rule_provenance": "Locked from guard-clean DEV-3 winner T2-REGD-KFV072 (0.72x K_r, K_s=1.80*K_r, lith_mode=0) certified in CP118-B R2 (68d52ea8...); ZERO tuning on EVAL_RETEST_EXPOSED_6",
        "pre_disclosed_relief_tradeoff": "Universal 0.72x K_r raises equilibrium emergent relief across all 9 sites; may improve steep under-relieved basins (S1, S3, S5, S7, S8) while raising relief on S2, S4, S6, S9.",
        "s4_strat_pivot_isolation_notice": "Block S4-STRAT-R2 is strictly excluded from this uniform-rock 9-site scoreboard and MECE verdict.",
        "dev3_sites": list(DEV_3_SITES),
        "eval_retest_exposed_6_sites": list(EVAL_RETEST_EXPOSED_6),
        "dev3_cp118b_bit_parity_gate": parity_gate["track2_checks"],
        "aggregates": t2_agg,
        "mece_evaluation": t2_mece,
        "paired_vs_cp117_perm4a1_regime_p": t2_paired_vs_cp117_p4a1,
        "paired_vs_cp117_e0_regime_p": t2_paired_vs_cp117_e0,
        "media": media_receipts["track2_9site"],
    }
    assert_track2_firewall(t2_summary, context="cp118c_track2_9site_summary.json")

    s4_summary = {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "track": "TRACK2_B9_NEARFLAT",
        "scoreboard_lane": LANE_S4_PIVOT_SEPARATED,
        "site_scope": "DEV-3 S4 ONLY (HARD-BANNED FROM 9-SITE UNIFORM-ROCK SCOREBOARD)",
        "evaluation": s4_eval,
        "arms": s4_rows_by_id,
        "media": media_receipts["s4_pivot"],
    }
    assert_track2_firewall(s4_summary, context="cp118c_s4_strat_pivot_summary.json")

    _atomic_write_text(rdir / "cp118c_track1_9site_summary.json", dumps_strict(t1_summary))
    _atomic_write_text(rdir / "cp118c_track2_9site_summary.json", dumps_strict(t2_summary))
    _atomic_write_text(rdir / "cp118c_s4_strat_pivot_summary.json", dumps_strict(s4_summary))

    # --- Build Complete File Inventory & Enforce Hard <= 140.0 MiB Disk Cap ---
    inventory: list[dict[str, Any]] = []
    total_bytes = 0
    banned_exts = {".tif", ".tiff", ".mp4", ".mov", ".webm", ".gif", ".pyc"}
    master_fp = rdir / "cp118c_master_summary.json"
    for fp in sorted(p for p in rdir.rglob("*") if p.is_file()):
        if fp == master_fp:
            continue
        if fp.suffix.lower() in banned_exts:
            raise GuardError(f"Prohibited artifact extension found in results/: {fp.name}")
        sz = fp.stat().st_size
        total_bytes += sz
        inventory.append({
            "rel_path": to_repo_rel_path(fp, rel_base=rel_base),
            "bytes": sz,
            "sha256": sha256_file(fp),
        })

    master = {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "epistemic_stamp": EPISTEMIC_STAMP,
        "dev3_sites": list(DEV_3_SITES),
        "eval_retest_exposed_6_sites": list(EVAL_RETEST_EXPOSED_6),
        "pins_verified": pins["total_verified_pins"],
        "perm4a1_src_sha256": dylib["src_sha256"],
        "perm4a1_dylib_sha256": dylib["dylib_sha256"],
        "dev3_cp118b_bit_parity_gate": parity_gate,
        "track1_9site_verdict": t1_mece["verdict"],
        "track2_9site_uniform_rock_verdict": t2_mece["verdict"],
        "s4_dev3_strat_pivot_separated": {
            "scoreboard_lane": LANE_S4_PIVOT_SEPARATED,
            "verdict": s4_eval["verdict"],
            "H2_S4_MILD_PASS": s4_eval["H2_S4_MILD_PASS"],
            "n_guard_fail": s4_eval["n_guard_fail"],
        },
        "n_unique_runs_total": 37,
        "n_track1_runs": len(t1_rows),
        "n_track2_9site_unique_runs": 24,
        "n_track2_9site_scored_rows": len(t2_per_seed_rows),
        "n_s4_pivot_runs": len(s4_rows),
        "n_track1_guard_fail": int(t1_mece.get("n_guard_fail", 0)),
        "n_track2_9site_guard_fail": int(t2_mece.get("n_guard_fail", 0)),
        "n_media_pngs": int(media_receipts["n_total_pngs"]),
        "results_bytes_excluding_master": total_bytes,
        "hard_disk_cap_bytes": RESULTS_DISK_CAP_BYTES,
        "finalize_wall_s": round(time.perf_counter() - t0, 3),
        "inventory": inventory,
    }
    master_txt = dumps_strict(master)
    grand_bytes = total_bytes + len(master_txt.encode("utf-8"))
    if grand_bytes > RESULTS_DISK_CAP_BYTES:
        raise GuardError(
            f"Hard disk cap exceeded: {grand_bytes} B ({grand_bytes/1048576:.2f} MiB) > 140.0 MiB"
        )
    _atomic_write_text(master_fp, master_txt)

    if freeze_0444:
        for fp in sorted(p for p in rdir.rglob("*") if p.is_file()):
            os.chmod(fp, 0o444)
    return master


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------
def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CP118-C Locked 9-Site Retest & S4 Stratigraphy Pivot Runner")
    parser.add_argument(
        "--mode",
        choices=("dry-run", "wave1-t1", "wave1b-s4-pivot", "wave2-t2a", "wave3-t2b", "finalize"),
        default="dry-run",
    )
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.mode == "dry-run":
        print(dumps_strict(run_dry_run(workers=args.workers)), end="")
        return 0
    if args.mode in ("wave1-t1", "wave1b-s4-pivot", "wave2-t2a", "wave3-t2b"):
        summary = _execute_wave_runs(args.mode, workers=args.workers)
        print(dumps_strict({
            "mode": args.mode,
            "n_total": summary["n_total"],
            "n_ok": summary["n_ok"],
            "n_failed": summary["n_failed"],
            "failed_run_ids": summary["failed_run_ids"],
        }), end="")
        return 0
    if args.mode == "finalize":
        master = run_finalize(freeze_0444=True)
        print(dumps_strict({
            "mode": "finalize",
            "epistemic_stamp": master["epistemic_stamp"],
            "dev3_bit_parity_pass": master["dev3_cp118b_bit_parity_gate"]["pass"],
            "track1_9site_verdict": master["track1_9site_verdict"],
            "track2_9site_uniform_rock_verdict": master["track2_9site_uniform_rock_verdict"],
            "s4_dev3_strat_pivot_verdict": master["s4_dev3_strat_pivot_separated"]["verdict"],
            "n_media_pngs": master["n_media_pngs"],
            "results_mib": round(master["results_bytes_excluding_master"] / 1048576.0, 2),
        }), end="")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
