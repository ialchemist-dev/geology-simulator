#!/usr/bin/env python3
"""
CP118-A/B R2 (`DEV3-DIAGNOSTICS-V1`) — Strictly DEV-3-Only (S1, S4, S8)
Diagnostic Configuration, Hard Anti-Leakage & Track 2 Metric Firewalls,
Exact CP117-C R2 Operators, Local Per-Cell face_Sc Guard (HB-2), Failure-
Isolated Wave/Finalize Pipeline (HB-1), Locked PERM_4A-1 Wrapper & MECE CLI.

Closures over CP118A_INDEPENDENT_READINESS_REVIEW.md (3ef5fd86...):
  - HB-1: Atomic structured failure receipts in _worker_run_arm(); wave loop
          isolates per-future exceptions and continues all remaining arms;
          run_finalize(), evaluators, selectors, and media renderers handle
          ok=False / None metrics cleanly to reach ABORT_GUARD_FAIL deterministically.
  - HB-2: Exact spatially local per-cell cell_Sc & face_Sc = 0.5*(Sc_u + Sc_v)
          from saved Track 2 (eta, H) matching space_lem_v2_fv.cpp L2178-2219,
          L2714, L2768-2801; guard enforces frac_4nb_gt_Sc_local_pct <= 0.10%
          AND max_s4_over_Sc_local <= 1.35; un-stacked cliff_D_gamma on
          T2-S4-LITH1-TIGHT (0.40) and T2-S4-LITH2-CYCLIC (0.35).
  - NB-1: ensure_perm4a1_dylib(allow_build=False) also checks existing BUILD_DIR.
  - NB-3: H1-A paired median(P50_sim - P50_CP117) >= +0.03 aligned with spec.
  - NB-4: rconn.close() in finally:; realistic overhead weights in LPT estimator.
  - 26/26 immutable upstream + R1 sibling SHA-256 pins verified untouched.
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
CP118_R1_DIR = PHASE3_DIR / "v10_8_cp118_dev3_diagnostics"
FROZEN_DEM_DIR = CP117B_R12_DIR / "results_t1" / "frozen_dems"
MANIFEST_PATH = CP117B_R12_DIR / "results_t1" / "manifest_9site_frozen.json"

CHECKPOINT_ID = "CP118-A-B-R2"
SCOPE_ID = "DEV3-DIAGNOSTICS-V1"

DX_M = 25.0
DY_M = 25.0
DEFAULT_MESH_SEED = 1001
TRACK2_SEED_ID = "s_1"

WALL_CAP_MINUTES = 90.0
RESULTS_DISK_CAP_BYTES = 160 * 1024 * 1024          # 167,772,160 B (160 MiB)
CONTACT_SHEET_PNG_CAP_BYTES = 4 * 1024 * 1024       # 4.0 MiB
SITE_PLATE_PNG_CAP_BYTES = int(1.2 * 1024 * 1024)   # 1.2 MiB
TREND_PNG_CAP_BYTES = int(2.5 * 1024 * 1024)        # 2.5 MiB

# HB-2 Track 2 local per-cell face_Sc guard thresholds
TRACK2_FRAC_4NB_PCT_MAX = 0.10
TRACK2_MAX_S4_OVER_SC_LOCAL_MAX = 1.35

# ---------------------------------------------------------------------------
# Hard DEV-3-Only Scope & Anti-Leakage Constants
# ---------------------------------------------------------------------------
FROZEN_DEV3_SITES: tuple[str, ...] = ("S1", "S4", "S8")
EVAL_RETEST_EXPOSED_6: tuple[str, ...] = ("S2", "S3", "S5", "S6", "S7", "S9")

SITE_SHORT_LABELS: dict[str, str] = {
    "S1": "Elder Creek, CA",
    "S4": "Upper Twin Cr., OH",
    "S8": "Arroyo Seco, CA (S8-B)",
}

TRACK2_SEED_S1_DEF: dict[str, Any] = {
    "seed_id": "s_1",
    "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_1",
    "seed_uint32": 0x2243E60B,
    "verified_sha256_240": "2d334e030bb4b332d2a2f12549a0a0759c63964db0e487848fde9caf2e7be7a6",
    "expected_modes_240": 1748,
    "fv_mesh_seed": 1001,
}

CP117_T1_DEV3_ROCK_ERODED_M3: dict[str, float] = {
    "S1": 1250847058.831381,
    "S4": 726988406.263581,
    "S8": 3271009347.539757,
}

# ---------------------------------------------------------------------------
# 26 Pinned Immutable Anchors (12 Upstream + 3 DEV-3 DEMs + 6 CP117 NPZ + 5 R1)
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

PINNED_DEV3_DEMS_3: dict[str, dict[str, Any]] = {
    "S1": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S1_elder_creek_ca_25m_frozen.npz",
        "bytes": 1240101,
        "sha256": "f5feaa7740b007f48a028df4da7d8b1c0af05a926b09a8482ef7d623a1d6414f",
    },
    "S4": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S4_upper_twin_creek_oh_25m_frozen.npz",
        "bytes": 2181139,
        "sha256": "67c21d5fa326f6b01017febcc807dadf8a40cffee913a76341d6bf1a9fdd8765",
    },
    "S8": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/results_t1/frozen_dems/S8_arroyo_seco_ca_25m_frozen.npz",
        "bytes": 2401026,
        "sha256": "8f146b51d954698d399c89e149657227d83c630401810a49e86113f15e42a10f",
    },
}

PINNED_CP117_DEV3_NPZ_6: dict[str, dict[str, Any]] = {
    "T1_S1": {
        "site_id": "S1", "track": "TRACK1",
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/results/track1_npz/t1_REGIME_P_S1_PERM_4A1_m1001.npz",
        "bytes": 655213,
        "sha256": "8883c173d65ab8d0eceff2d0261f9a39269b9184fa2fbe368ff459e70314f7d1",
    },
    "T1_S4": {
        "site_id": "S4", "track": "TRACK1",
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/results/track1_npz/t1_REGIME_P_S4_PERM_4A1_m1001.npz",
        "bytes": 1273260,
        "sha256": "1e41a1d7c15773a3b4c5a8b5daf31ea31af6727f14e76297eb1dc315820a6298",
    },
    "T1_S8": {
        "site_id": "S8", "track": "TRACK1",
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/results/track1_npz/t1_REGIME_P_S8_PERM_4A1_m1001.npz",
        "bytes": 1375046,
        "sha256": "6b54dea7fbf428d5ec284b9c4caf5c4357ddcf7a5e8f067d074b3ddf75639ed4",
    },
    "T2_S1": {
        "site_id": "S1", "track": "TRACK2",
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/results/track2_npz/t2_REGIME_G_SHARED_PERM_4A1_s_1.npz",
        "bytes": 812638,
        "sha256": "ca88dc0d2c5cd125fc954acadfe634a9f5bb0c8eab7466848f973740816ec0ba",
    },
    "T2_S4": {
        "site_id": "S4", "track": "TRACK2",
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/results/track2_npz/t2_REGIME_P_S4_PERM_4A1_s_1.npz",
        "bytes": 829831,
        "sha256": "0d502f3aa5d6e179bf5c23f0f38d9a378e25e0fc9cef6bc549144cd81966277d",
    },
    "T2_S8": {
        "site_id": "S8", "track": "TRACK2",
        "rel_path": "v10_7_cp117c_r2_9site_benchmark_run/results/track2_npz/t2_REGIME_P_S8_PERM_4A1_s_1.npz",
        "bytes": 815398,
        "sha256": "5617524475fcd33678c13392c46ad832b5f986804ffc73a1fd110ee28cc0e946",
    },
}

PINNED_CP118_R1_SIBLING_5: dict[str, dict[str, Any]] = {
    "R1_SPEC": {
        "rel_path": "v10_8_cp118_dev3_diagnostics/CP118A_DEV3_DIAGNOSTICS_PREREGISTRATION_AND_SPEC.md",
        "bytes": 33755,
        "sha256": "d7c0bc2a538cdcaa381ae6bfa3c1b5a84b61657b71e0e1b4e24cd142eb67eec2",
    },
    "R1_RUNNER": {
        "rel_path": "v10_8_cp118_dev3_diagnostics/cp118_config_and_runner.py",
        "bytes": 149405,
        "sha256": "14f69c2017d99349a32fd9225d0f800e6caedaf3b743cf4c8d9b15d643362e6e",
    },
    "R1_MEDIA": {
        "rel_path": "v10_8_cp118_dev3_diagnostics/cp118_media_and_reporting.py",
        "bytes": 64237,
        "sha256": "59f5418e27aa2ca01f49e13f77b4c9ddb1b9b25b17b60fb632d5167b3676c7b9",
    },
    "R1_TESTS": {
        "rel_path": "v10_8_cp118_dev3_diagnostics/test_cp118_offline_readiness.py",
        "bytes": 37682,
        "sha256": "5847badc89d014c3199ff6484731bfcb14028e5ebe278945739dc69a116fc38a",
    },
    "R1_REVIEW": {
        "rel_path": "v10_8_cp118_dev3_diagnostics/CP118A_INDEPENDENT_READINESS_REVIEW.md",
        "bytes": 25735,
        "sha256": "3ef5fd863094a9de91ce825cdc854f21fa76deb0096ab67f1233f84894ef0335",
    },
}


# ---------------------------------------------------------------------------
# Exceptions & Hard Firewalls (DEV-3-Only LeakageGuardError + Track 2 Firewall)
# ---------------------------------------------------------------------------
class GuardError(RuntimeError):
    """Fail-closed error for anchor, ABI, build, disk-cap, or contract violations."""


class LeakageGuardError(GuardError):
    """Hard-blocks any attempt to touch EVAL_RETEST_EXPOSED_6 (S2, S3, S5, S6, S7, S9)."""


class MetricFirewallError(GuardError):
    """Hard-blocks Track 1 georegistered metrics from leaking into Track 2 outputs."""


FORBIDDEN_KEY_RE = re.compile(
    r"(rmse|chamfer|pixel_resid|ss_b0|delta_rmse|rmf1|channel_f1|f1_50m|f1_25m|(^|_)f1(_|$))",
    re.IGNORECASE,
)


def enforce_dev3_only(site_id: str, context: str = "CP118-R2") -> str:
    """HARD DEV-3-ONLY ANTI-LEAKAGE FIREWALL. Raises LeakageGuardError for all non-DEV-3 sites."""
    sid = str(site_id).strip().upper()
    if sid in EVAL_RETEST_EXPOSED_6:
        raise LeakageGuardError(
            f"LeakageGuardError [{context}]: site {sid!r} belongs to EVAL_RETEST_EXPOSED_6 "
            f"{EVAL_RETEST_EXPOSED_6} and is HARD-FORBIDDEN in DEV-3-only CP118-A/B diagnostics."
        )
    if sid not in FROZEN_DEV3_SITES:
        raise LeakageGuardError(
            f"LeakageGuardError [{context}]: site {site_id!r} is outside FROZEN_DEV3_SITES "
            f"{FROZEN_DEV3_SITES}."
        )
    return sid


def assert_track2_firewall(obj: Any, context: str = "Track 2 output") -> None:
    """Recursively assert ZERO forbidden georegistered keys exist in any Track 2 structure."""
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
    """Assert ZERO forbidden georegistered column names exist in Track 2 CSV headers."""
    bad = [str(c) for c in columns if FORBIDDEN_KEY_RE.search(str(c))]
    if bad:
        raise MetricFirewallError(
            f"MetricFirewallError: forbidden Track 2 CSV columns {bad!r} in {context}"
        )


def to_repo_rel_path(path: Path | str, rel_base: Path | None = None) -> str:
    """Return strictly relative POSIX path (closes CP117 note H-1; zero absolute host paths)."""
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
# Strict JSON, Hashing & 26-Pin Verification Helpers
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


def verify_all_26_pins(phase3_dir: Path = PHASE3_DIR) -> dict[str, Any]:
    """Cryptographically verify all 26 immutable anchors (21 upstream/DEV-3 + 5 R1 sibling files)."""
    p3 = Path(phase3_dir)
    upstream = {k: _verify_one_pin(p3, k, pin) for k, pin in PINNED_UPSTREAM_12.items()}
    dev3_dems = {
        enforce_dev3_only(sid, "verify_all_26_pins"): _verify_one_pin(p3, f"DEM_{sid}", pin)
        for sid, pin in PINNED_DEV3_DEMS_3.items()
    }
    cp117_npz = {
        k: {
            "site_id": enforce_dev3_only(str(pin["site_id"]), "verify_all_26_pins"),
            "track": str(pin["track"]),
            **_verify_one_pin(p3, f"CP117_NPZ_{k}", pin),
        }
        for k, pin in PINNED_CP117_DEV3_NPZ_6.items()
    }
    r1_sibling = {k: _verify_one_pin(p3, k, pin) for k, pin in PINNED_CP118_R1_SIBLING_5.items()}
    total = len(upstream) + len(dev3_dems) + len(cp117_npz) + len(r1_sibling)
    if total != 26:
        raise GuardError(f"Expected 26 pinned files, got {total}")
    return {
        "pass": True,
        "n_upstream_pins": len(upstream),
        "n_dev3_dem_pins": len(dev3_dems),
        "n_cp117_dev3_npz_pins": len(cp117_npz),
        "n_r1_sibling_pins": len(r1_sibling),
        "total_verified_pins": total,
        "upstream": upstream,
        "dev3_dems": dev3_dems,
        "cp117_dev3_npz": cp117_npz,
        "r1_sibling": r1_sibling,
    }


def load_frozen_manifest_dev3_only(phase3_dir: Path = PHASE3_DIR) -> dict[str, dict[str, Any]]:
    """Verify frozen manifest SHA-256 and return ONLY DEV-3 (S1, S4, S8) site entries."""
    p3 = Path(phase3_dir)
    _verify_one_pin(p3, "MANIFEST_9SITE_FROZEN", PINNED_UPSTREAM_12["MANIFEST_9SITE_FROZEN"])
    man = strict_json_load(p3 / PINNED_UPSTREAM_12["MANIFEST_9SITE_FROZEN"]["rel_path"])
    if man.get("persisted_raw_tif_count") != 0:
        raise GuardError("Frozen manifest reports non-zero persisted_raw_tif_count")
    out: dict[str, dict[str, Any]] = {}
    for entry in man["sites"]:
        sid = str(entry["site_id"])
        if sid in FROZEN_DEV3_SITES:
            if not entry.get("gate_c1_all_passed"):
                raise GuardError(f"DEV-3 site {sid} did not pass Gate C1")
            out[sid] = dict(entry)
    if tuple(out.keys()) != FROZEN_DEV3_SITES:
        raise GuardError(f"Unexpected DEV-3 site set in manifest: {list(out.keys())}")
    return out


def load_dev3_site_entry(
    site_id: str,
    dev3_entries: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    sid = enforce_dev3_only(site_id, "load_dev3_site_entry")
    entries = dict(dev3_entries) if dev3_entries is not None else load_frozen_manifest_dev3_only()
    return dict(entries[sid])


def load_dev3_site_dem(
    site_id: str,
    dev3_entries: Mapping[str, Mapping[str, Any]] | None = None,
    phase3_dir: Path = PHASE3_DIR,
) -> dict[str, Any]:
    sid = enforce_dev3_only(site_id, "load_dev3_site_dem")
    entry = load_dev3_site_entry(sid, dev3_entries=dev3_entries)
    pin = PINNED_DEV3_DEMS_3[sid]
    fp = Path(phase3_dir) / pin["rel_path"]
    if sha256_file(fp) != pin["sha256"] or fp.stat().st_size != int(pin["bytes"]):
        raise GuardError(f"SHA-256/byte mismatch loading DEV-3 DEM {sid}")
    if str(entry["npz_sha256"]) != pin["sha256"]:
        raise GuardError(f"Manifest SHA-256 mismatch for DEV-3 DEM {sid}")
    with np.load(fp, allow_pickle=False) as dat:
        return {
            "site_id": sid,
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


def load_cp117_dev3_baseline_npz(
    track: str,
    site_id: str,
    phase3_dir: Path = PHASE3_DIR,
) -> dict[str, np.ndarray]:
    sid = enforce_dev3_only(site_id, "load_cp117_dev3_baseline_npz")
    trk = str(track).upper()
    key = ("T1_" if "1" in trk else "T2_") + sid
    if key not in PINNED_CP117_DEV3_NPZ_6:
        raise GuardError(f"Unknown baseline .npz key: {key}")
    pin = PINNED_CP117_DEV3_NPZ_6[key]
    fp = Path(phase3_dir) / pin["rel_path"]
    if sha256_file(fp) != pin["sha256"] or fp.stat().st_size != int(pin["bytes"]):
        raise GuardError(f"CP117 baseline .npz SHA mismatch for {key}")
    with np.load(fp, allow_pickle=False) as dat:
        out = {"eta": np.array(dat["eta"], dtype=np.float64, copy=True)}
        if "H" in dat.files:
            out["H"] = np.array(dat["H"], dtype=np.float64, copy=True)
    return out


def load_cp117_dev3_baselines(phase3_dir: Path = PHASE3_DIR) -> dict[str, Any]:
    p3 = Path(phase3_dir)
    _verify_one_pin(p3, "CP117C_R2_TRACK1_CSV", PINNED_UPSTREAM_12["CP117C_R2_TRACK1_CSV"])
    _verify_one_pin(p3, "CP117C_R2_TRACK2_SITE_CSV", PINNED_UPSTREAM_12["CP117C_R2_TRACK2_SITE_CSV"])
    _verify_one_pin(p3, "CP117C_R2_TRACK2_SEED_CSV", PINNED_UPSTREAM_12["CP117C_R2_TRACK2_SEED_CSV"])

    def _parse_val(v: str) -> Any:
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

    t1_base: dict[str, dict[str, Any]] = {}
    with open(p3 / PINNED_UPSTREAM_12["CP117C_R2_TRACK1_CSV"]["rel_path"], "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if (
                row["site_id"] in FROZEN_DEV3_SITES
                and row["param_regime"] == "REGIME-P"
                and row["solver"] == "PERM_4A1"
                and row["mesh_seed"] == "1001"
            ):
                sid = row["site_id"]
                parsed = {k: _parse_val(v) for k, v in row.items()}
                parsed["total_rock_eroded_m3"] = CP117_T1_DEV3_ROCK_ERODED_M3[sid]
                t1_base[sid] = parsed

    t2_s1_base: dict[str, dict[str, Any]] = {}
    with open(p3 / PINNED_UPSTREAM_12["CP117C_R2_TRACK2_SEED_CSV"]["rel_path"], "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if (
                row["site_id"] in FROZEN_DEV3_SITES
                and row["param_regime"] == "REGIME-P"
                and row["solver"] == "PERM_4A1"
                and row["seed_id"] == TRACK2_SEED_ID
            ):
                t2_s1_base[row["site_id"]] = {k: _parse_val(v) for k, v in row.items()}

    t2_3seed_base: dict[str, dict[str, Any]] = {}
    with open(p3 / PINNED_UPSTREAM_12["CP117C_R2_TRACK2_SITE_CSV"]["rel_path"], "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if (
                row["site_id"] in FROZEN_DEV3_SITES
                and row["param_regime"] == "REGIME-P"
                and row["solver"] == "PERM_4A1"
            ):
                t2_3seed_base[row["site_id"]] = {k: _parse_val(v) for k, v in row.items()}

    if set(t1_base) != set(FROZEN_DEV3_SITES) or set(t2_s1_base) != set(FROZEN_DEV3_SITES) or set(t2_3seed_base) != set(FROZEN_DEV3_SITES):
        raise GuardError("Failed to load complete DEV-3 baselines from CP117-C R2 CSVs")

    assert_track2_firewall(t2_s1_base, context="CP117_DEV3_T2_s1_baselines")
    assert_track2_firewall(t2_3seed_base, context="CP117_DEV3_T2_3seed_baselines")
    return {
        "track1_m1001": t1_base,
        "track2_s1": t2_s1_base,
        "track2_3seed_summary": t2_3seed_base,
    }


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
    """Verify exact LP64 ctypes ABI (736/40/128/96 B) & C++ physics lines in space_lem_v2_fv.cpp."""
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
# Locked PERM_4A-1 Binary Loader (NB-1: Checks Pre-Built AND BUILD_DIR)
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

    # NB-1 closure: also check already-built local BUILD_DIR binary before failing when allow_build=False
    broot = Path(build_dir).resolve()
    lib_path = broot / f"libspace_lem_v2_fv_{src_pin['sha256'][:12]}{_lib_suffix()}"
    if not force_rebuild and lib_path.is_file() and not lib_path.is_symlink():
        return {
            "source_mode": "OUT_OF_TREE_CP118_BUILD",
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
        or CP118_R1_DIR.resolve() in (broot, *broot.parents)
    ):
        raise GuardError(f"Refusing build outside CP118-R2 package: {broot.name}")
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
        "source_mode": "OUT_OF_TREE_CP118_BUILD",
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
# Deterministic Track 2 Pink-Noise Initial Condition (Seed s_1, 0.00% B0)
# ---------------------------------------------------------------------------
def generate_pink_noise_ic(
    seed_id: str = TRACK2_SEED_ID,
    nx: int = 240,
    ny: int = 240,
    dx: float = DX_M,
) -> tuple[np.ndarray, dict[str, Any]]:
    if seed_id != TRACK2_SEED_S1_DEF["seed_id"]:
        raise GuardError(f"CP118 Track 2 only permits seed_id={TRACK2_SEED_ID!r}, got {seed_id!r}")
    sd = TRACK2_SEED_S1_DEF
    seed_u32 = int(hashlib.sha256(sd["tag"].encode("utf-8")).hexdigest()[:8], 16)
    if seed_u32 != int(sd["seed_uint32"]):
        raise GuardError("Pink-noise seed tag hash mismatch for s_1")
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
            raise GuardError("Pink-noise 240x240 SHA-256 / mode count mismatch for s_1")
    return z, {"sha256": sh, "n_modes": n_modes, "seed_uint32": seed_u32}


# ---------------------------------------------------------------------------
# Base SimConfig / FVConfig Builders & Deterministic 46-Arm Registry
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
    fv_mesh_seed: int = DEFAULT_MESH_SEED,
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


def build_track1_base_cfg(
    site_id: str,
    dev3_entries: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    sid = enforce_dev3_only(site_id, "build_track1_base_cfg")
    entry = load_dev3_site_entry(sid, dev3_entries=dev3_entries)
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


def build_track2_base_cfg(
    site_id: str,
    dev3_entries: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    sid = enforce_dev3_only(site_id, "build_track2_base_cfg")
    entry = load_dev3_site_entry(sid, dev3_entries=dev3_entries)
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


def _cfg_digest(cfg: Mapping[str, Any], fv_cfg: Mapping[str, Any]) -> str:
    payload = {"cfg": dict(cfg), "fv_cfg": dict(fv_cfg)}
    return sha256_bytes(dumps_strict(payload).encode("utf-8"))[:16]


def _est_t1_wall_s(site_id: str, cfg: Mapping[str, Any]) -> float:
    base_300 = {"S1": 52.0, "S4": 101.0, "S8": 152.0}[site_id]
    mult = float(cfg["n_steps"]) / 300.0
    if int(cfg.get("routing_mode", 2)) == 3:
        mult *= 1.18
    if int(cfg.get("cliff_diff_enable", 0)) != 0:
        mult *= 1.08
    return base_300 * mult


def _est_t1_npz_bytes(site_id: str) -> int:
    return {"S1": 660000, "S4": 1280000, "S8": 1380000}[site_id]


def _est_t2_wall_s(site_id: str, cfg: Mapping[str, Any], arm_id: str) -> float:
    """NB-4: include routing_mode=3, cliff_diff_enable, lith_mode, and V_settle weights for tighter LPT packing."""
    if "NC_U0" in arm_id:
        return 260.0
    if "NC_DHIGH" in arm_id:
        return 920.0
    base_8000 = {"S1": 696.0, "S4": 583.0, "S8": 711.0}[site_id]
    mult = float(cfg["n_steps"]) / 8000.0
    if int(cfg.get("routing_mode", 2)) == 3:
        mult *= 1.24
    if int(cfg.get("lith_mode", 0)) >= 1:
        mult *= 1.05
    if int(cfg.get("cliff_diff_enable", 0)) != 0:
        mult *= 1.10
    if float(cfg.get("V_settle", 0.85)) >= 2.0:
        mult *= 1.10
    return base_8000 * mult


def _make_arm_record(
    *,
    arm_id: str,
    display_label: str,
    wave: str,
    track: str,
    block: str,
    arm_family: str,
    site_id: str,
    role: str,
    description: str,
    cfg: dict[str, Any],
    fv_cfg: dict[str, Any],
) -> dict[str, Any]:
    sid = enforce_dev3_only(site_id, f"arm:{arm_id}")
    s_eff = (
        max(float(cfg["S_crit"]), float(cfg["S_cliff"]))
        if int(cfg.get("cliff_diff_enable", 0)) != 0
        else float(cfg["S_crit"])
    )
    if track == "TRACK1_B9_DEM_RECON":
        est_wall = _est_t1_wall_s(sid, cfg)
        est_bytes = _est_t1_npz_bytes(sid)
    else:
        est_wall = _est_t2_wall_s(sid, cfg, arm_id)
        est_bytes = 840000
    return {
        "arm_id": arm_id,
        "display_label": display_label,
        "wave": wave,
        "track": track,
        "block": block,
        "arm_family": arm_family,
        "site_id": sid,
        "role": role,
        "description": description,
        "is_stratified": int(cfg.get("lith_mode", 0)) >= 1,
        "s_crit_eff": s_eff,
        "cfg": cfg,
        "fv_cfg": fv_cfg,
        "cfg_hash": _cfg_digest(cfg, fv_cfg),
        "est_wall_s": round(est_wall, 1),
        "est_npz_bytes": est_bytes,
    }


def build_all_46_arms(
    dev3_entries: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build exact preregistered 46-arm DEV-3 diagnostic matrix (28 T1 + 18 T2, HB-2 un-stacked D_cliff)."""
    entries = dict(dev3_entries) if dev3_entries is not None else load_frozen_manifest_dev3_only()
    fv_1001 = build_fv_cfg(fv_mesh_seed=DEFAULT_MESH_SEED)
    arms: list[dict[str, Any]] = []

    # =========================================================================
    # TRACK 1 (B9-DEM-RECON) — 28 ARMS
    # =========================================================================
    for sid in FROZEN_DEV3_SITES:
        c = build_track1_base_cfg(sid, entries)
        c["A_crit"] = 2.5e4
        arms.append(_make_arm_record(
            arm_id=f"T1_ACRIT_25K_{sid}", display_label=f"T1-ACRIT-25K ({sid})",
            wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-A",
            arm_family="T1-ACRIT-25K", site_id=sid, role="primary",
            description="Universal drainage-area threshold A_crit=2.5e4 m^2",
            cfg=c, fv_cfg=dict(fv_1001),
        ))
    for sid in FROZEN_DEV3_SITES:
        c = build_track1_base_cfg(sid, entries)
        c["omega_crit"] = 0.65 * (c["uniform_U"] / c["K_r"])
        arms.append(_make_arm_record(
            arm_id=f"T1_OMEGA_SCALED_{sid}", display_label=f"T1-OMEGA-SCALED ({sid})",
            wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-A",
            arm_family="T1-OMEGA-SCALED", site_id=sid, role="primary",
            description="Dimensionally scaled omega_crit=0.65*(U/K_r)",
            cfg=c, fv_cfg=dict(fv_1001),
        ))
    for sid in FROZEN_DEV3_SITES:
        c = build_track1_base_cfg(sid, entries)
        c.update({
            "routing_mode": 3, "mfd_p": 2.0, "mfd_p_chan": 8.0,
            "A_trans": 5.0e4, "A_crit": 2.5e4,
        })
        arms.append(_make_arm_record(
            arm_id=f"T1_HYBRID_R3_{sid}", display_label=f"T1-HYBRID-R3 ({sid})",
            wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-A",
            arm_family="T1-HYBRID-R3", site_id=sid, role="primary",
            description="Hybrid routing_mode=3 (p_chan=8, A_trans=5e4) + A_crit=2.5e4",
            cfg=c, fv_cfg=dict(fv_1001),
        ))

    for sid in FROZEN_DEV3_SITES:
        c = build_track1_base_cfg(sid, entries)
        c["K_r"] *= 1.50
        c["K_s"] *= 1.50
        c["D_hill"] *= 0.40
        c["A_crit"] = 2.5e4
        arms.append(_make_arm_record(
            arm_id=f"T1_REGD_KUP_{sid}", display_label=f"T1-REGD-KUP ({sid})",
            wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-B",
            arm_family="T1-REGD-KUP", site_id=sid, role="primary",
            description="K_r=K_s=1.50x prior, D_hill=0.40x prior, A_crit=2.5e4",
            cfg=c, fv_cfg=dict(fv_1001),
        ))
    for sid in FROZEN_DEV3_SITES:
        c = build_track1_base_cfg(sid, entries)
        c["uniform_U"] *= 0.50
        c["K_r"] *= 1.25
        c["K_s"] *= 1.25
        c["D_hill"] *= 0.40
        c["omega_crit"] = 0.50 * (c["uniform_U"] / c["K_r"])
        arms.append(_make_arm_record(
            arm_id=f"T1_REGD_ULOW_{sid}", display_label=f"T1-REGD-ULOW ({sid})",
            wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-B",
            arm_family="T1-REGD-ULOW", site_id=sid, role="primary",
            description="U=0.50x, K=1.25x, D=0.40x, omega_crit=0.50*(U_eff/K_r_eff)",
            cfg=c, fv_cfg=dict(fv_1001),
        ))
    for sid in FROZEN_DEV3_SITES:
        c = build_track1_base_cfg(sid, entries)
        c["uniform_U"] *= 0.60
        c["K_r"] *= 1.40
        c["K_s"] *= 1.40
        c["D_hill"] *= 0.30
        c.update({
            "A_crit": 2.5e4, "routing_mode": 3, "mfd_p": 2.0,
            "mfd_p_chan": 8.0, "A_trans": 5.0e4,
        })
        arms.append(_make_arm_record(
            arm_id=f"T1_REGD_COMBO_{sid}", display_label=f"T1-REGD-COMBO ({sid})",
            wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-B",
            arm_family="T1-REGD-COMBO", site_id=sid, role="primary",
            description="U=0.60x, K=1.40x, D=0.30x, A_crit=2.5e4, routing_mode=3",
            cfg=c, fv_cfg=dict(fv_1001),
        ))

    c_t1_lith1 = build_track1_base_cfg("S4", entries)
    ut_s4_t1 = c_t1_lith1["uniform_U"] * c_t1_lith1["duration_yr"]
    c_t1_lith1.update({
        "lith_mode": 1, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
        "lith_K_ratio": 0.25, "lith_thick": 110.0, "lith_trans_w": 15.0,
        "lith_log_blend": 1, "lith_z_mid": 140.0 - ut_s4_t1,
    })
    arms.append(_make_arm_record(
        arm_id="T1_S4_LITH1", display_label="T1-S4-LITH1",
        wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-C",
        arm_family="T1-S4-LITH1", site_id="S4", role="stratigraphy",
        description="S4 horizontal sandstone caprock [85, 195] m at t=T_1 (lith_mode=1)",
        cfg=c_t1_lith1, fv_cfg=dict(fv_1001),
    ))

    c_t1_cliff = build_track1_base_cfg("S4", entries)
    c_t1_cliff["uniform_U"] *= 0.50
    c_t1_cliff["K_r"] *= 1.50
    c_t1_cliff["K_s"] = c_t1_cliff["K_r"]
    c_t1_cliff["D_hill"] *= 0.50
    ut_s4_t1_eff = c_t1_cliff["uniform_U"] * c_t1_cliff["duration_yr"]
    c_t1_cliff.update({
        "A_crit": 2.5e4,
        "lith_mode": 1, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
        "lith_K_ratio": 0.20, "lith_thick": 110.0, "lith_trans_w": 15.0,
        "lith_log_blend": 1, "lith_z_mid": 140.0 - ut_s4_t1_eff,
        "cliff_diff_enable": 1, "S_cliff": 1.25, "cliff_D_gamma": 0.25,
    })
    arms.append(_make_arm_record(
        arm_id="T1_S4_LITH1_CLIFF", display_label="T1-S4-LITH1-CLIFF",
        wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-C",
        arm_family="T1-S4-LITH1-CLIFF", site_id="S4", role="stratigraphy",
        description="S4 caprock + cliff_diff_enable=1 (S_cliff=S_crit=1.25; acts via cliff_D_gamma=0.25)",
        cfg=c_t1_cliff, fv_cfg=dict(fv_1001),
    ))

    c_t1_buried = build_track1_base_cfg("S4", entries)
    c_t1_buried.update({
        "lith_mode": 1, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
        "lith_K_ratio": 0.25, "lith_thick": 110.0, "lith_trans_w": 15.0,
        "lith_log_blend": 1, "lith_z_mid": -300.0,
    })
    arms.append(_make_arm_record(
        arm_id="T1_S4_NC_BURIED", display_label="T1-S4-NC-BURIED",
        wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-C",
        arm_family="T1-S4-NC-BURIED", site_id="S4", role="negative_control",
        description="Negative Control 1: buried sandstone bed at lith_z_mid=-300 m",
        cfg=c_t1_buried, fv_cfg=dict(fv_1001),
    ))

    c_t1_inv = build_track1_base_cfg("S4", entries)
    c_t1_inv.update({
        "lith_mode": 1, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
        "lith_K_ratio": 0.25, "lith_thick": 60.0, "lith_trans_w": 15.0,
        "lith_log_blend": 1, "lith_z_mid": 30.0 - ut_s4_t1,
    })
    arms.append(_make_arm_record(
        arm_id="T1_S4_NC_INV", display_label="T1-S4-NC-INV",
        wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-C",
        arm_family="T1-S4-NC-INV", site_id="S4", role="negative_control",
        description="Negative Control 2: inverted valley-floor resistance [0, 60] m at t=T_1",
        cfg=c_t1_inv, fv_cfg=dict(fv_1001),
    ))

    for sid in FROZEN_DEV3_SITES:
        c = build_track1_base_cfg(sid, entries)
        c["uniform_U"] = 0.0
        arms.append(_make_arm_record(
            arm_id=f"T1_NC_U0_{sid}", display_label=f"T1-NC-U0 ({sid})",
            wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-D",
            arm_family="T1-NC-U0", site_id=sid, role="negative_control",
            description="Negative Control 3: zero-uplift incision-only control (U=0)",
            cfg=c, fv_cfg=dict(fv_1001),
        ))
    for sid in ("S1", "S4"):
        c = build_track1_base_cfg(sid, entries)
        c["omega_crit"] = 3.0 * (c["uniform_U"] / c["K_r"])
        arms.append(_make_arm_record(
            arm_id=f"T1_NC_OMEGA_KILL_{sid}", display_label=f"T1-NC-OMEGA-KILL ({sid})",
            wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-D",
            arm_family="T1-NC-OMEGA-KILL", site_id=sid, role="negative_control",
            description="Negative Control 4: incision-freeze omega_crit=3.0*(U/K_r)",
            cfg=c, fv_cfg=dict(fv_1001),
        ))
    c_t1_dt2 = dict(c_t1_lith1)
    c_t1_dt2["n_steps"] = 600
    arms.append(_make_arm_record(
        arm_id="T1_S4_LITH1_DT2", display_label="T1-S4-LITH1-DT2",
        wave="track1", track="TRACK1_B9_DEM_RECON", block="T1-D",
        arm_family="T1-S4-LITH1-DT2", site_id="S4", role="dt_convergence",
        description="Timestep convergence check: exact T1-S4-LITH1 at dt/2 (n_steps=600)",
        cfg=c_t1_dt2, fv_cfg=dict(fv_1001),
    ))

    # =========================================================================
    # TRACK 2 (B9-NEARFLAT, 0% B0, 240x240, seed s_1) — 18 ARMS
    # =========================================================================
    c_t2_s4_base = build_track2_base_cfg("S4", entries)
    ut_s4_t2 = c_t2_s4_base["uniform_U"] * c_t2_s4_base["duration_yr"]  # 562.5 m

    c_t2_l1_base = dict(c_t2_s4_base)
    c_t2_l1_base["K_r"] = 1.50 * c_t2_s4_base["K_r"]          # 6.00e-6
    c_t2_l1_base["K_s"] = 1.80 * c_t2_l1_base["K_r"]          # 1.08e-5
    c_t2_l1_base.update({
        "D_hill": 2.50e-3, "S_crit": 0.78,
        "lith_mode": 1, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
        "lith_K_ratio": 0.20, "lith_thick": 70.0, "lith_trans_w": 15.0,
        "lith_log_blend": 1, "lith_z_mid": 120.0 - ut_s4_t2,  # -442.5 m
        "cliff_diff_enable": 0,
    })
    arms.append(_make_arm_record(
        arm_id="T2_S4_LITH1_BASE", display_label="T2-S4-LITH1-BASE",
        wave="track2-s4", track="TRACK2_B9_NEARFLAT", block="T2-A",
        arm_family="T2-S4-LITH1-BASE", site_id="S4", role="stratigraphy",
        description="S4 caprock lith_mode=1 (K_shale=1.50x, z_T in [85, 155] m, cliff=0)",
        cfg=c_t2_l1_base, fv_cfg=dict(fv_1001),
    ))

    c_t2_l1_cliff = dict(c_t2_l1_base)
    c_t2_l1_cliff.update({
        "cliff_diff_enable": 1, "S_cliff": 1.15, "cliff_D_gamma": 0.20,
    })
    arms.append(_make_arm_record(
        arm_id="T2_S4_LITH1_CLIFF", display_label="T2-S4-LITH1-CLIFF",
        wave="track2-s4", track="TRACK2_B9_NEARFLAT", block="T2-A",
        arm_family="T2-S4-LITH1-CLIFF", site_id="S4", role="stratigraphy",
        description="Exact T2-S4-LITH1-BASE + cliff_diff_enable=1 (S_cliff=1.15, gamma=0.20)",
        cfg=c_t2_l1_cliff, fv_cfg=dict(fv_1001),
    ))

    # HB-2 closure: un-stack cliff_D_gamma on TIGHT (0.40 -> D_cliff=5.0e-4, q(S_cliff)/U=294 m > 255 m)
    c_t2_l1_tight = dict(c_t2_s4_base)
    c_t2_l1_tight["K_r"] = 1.80 * c_t2_s4_base["K_r"]         # 7.20e-6
    c_t2_l1_tight["K_s"] = 1.80 * c_t2_l1_tight["K_r"]        # 1.296e-5
    c_t2_l1_tight["D_hill"] = 0.50 * c_t2_s4_base["D_hill"]   # 1.25e-3
    c_t2_l1_tight.update({
        "S_crit": 0.78, "lith_mode": 1, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
        "lith_K_ratio": 0.15, "lith_thick": 65.0, "lith_trans_w": 15.0,
        "lith_log_blend": 1, "lith_z_mid": 115.0 - ut_s4_t2,  # -447.5 m
        "cliff_diff_enable": 1, "S_cliff": 1.20, "cliff_D_gamma": 0.40,
    })
    arms.append(_make_arm_record(
        arm_id="T2_S4_LITH1_TIGHT", display_label="T2-S4-LITH1-TIGHT",
        wave="track2-s4", track="TRACK2_B9_NEARFLAT", block="T2-A",
        arm_family="T2-S4-LITH1-TIGHT", site_id="S4", role="stratigraphy",
        description="Tighter S4 caprock (K_shale=1.80x, D=0.50x, ratio=0.15, S_cliff=1.20, gamma=0.40)",
        cfg=c_t2_l1_tight, fv_cfg=dict(fv_1001),
    ))

    # HB-2 closure: un-stack cliff_D_gamma on CYCLIC (0.35 -> D_cliff=5.25e-4, q(S_cliff)/U=296 m > 255 m)
    c_t2_l2_cyc = dict(c_t2_s4_base)
    c_t2_l2_cyc["K_r"] = 1.65 * c_t2_s4_base["K_r"]           # 6.60e-6
    c_t2_l2_cyc["K_s"] = 1.80 * c_t2_l2_cyc["K_r"]            # 1.188e-5
    c_t2_l2_cyc["D_hill"] = 0.60 * c_t2_s4_base["D_hill"]     # 1.50e-3
    c_t2_l2_cyc.update({
        "S_crit": 0.78, "lith_mode": 2, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
        "lith_z_mid": 130.0 - ut_s4_t2,                       # -432.5 m
        "lith_thick": 55.0, "lith_K_ratio": 0.18,
        "lith2_z_offset": -85.0, "lith2_thick": 20.0, "lith2_K_ratio": 0.25,
        "lith_trans_w": 12.0, "lith_log_blend": 1,
        "cliff_diff_enable": 1, "S_cliff": 1.15, "cliff_D_gamma": 0.35,
    })
    arms.append(_make_arm_record(
        arm_id="T2_S4_LITH2_CYCLIC", display_label="T2-S4-LITH2-CYCLIC",
        wave="track2-s4", track="TRACK2_B9_NEARFLAT", block="T2-A",
        arm_family="T2-S4-LITH2-CYCLIC", site_id="S4", role="stratigraphy",
        description="Cyclic 2-bed S4 strata: upper caprock (z_T=130 m) + lower Berea bench (z_T=45 m, gamma=0.35)",
        cfg=c_t2_l2_cyc, fv_cfg=dict(fv_1001),
    ))

    c_t2_buried = dict(c_t2_s4_base)
    c_t2_buried.update({
        "lith_mode": 1, "lith_dip_deg": 0.0, "lith_plunge_y": 0.0,
        "lith_K_ratio": 0.20, "lith_thick": 70.0, "lith_trans_w": 15.0,
        "lith_log_blend": 1, "lith_z_mid": -900.0,
    })
    arms.append(_make_arm_record(
        arm_id="T2_S4_NC_BURIED", display_label="T2-S4-NC-BURIED",
        wave="track2-s4", track="TRACK2_B9_NEARFLAT", block="T2-A",
        arm_family="T2-S4-NC-BURIED", site_id="S4", role="negative_control",
        description="Negative Control 5: buried bed at lith_z_mid=-900 m (z_T=-337.5 m)",
        cfg=c_t2_buried, fv_cfg=dict(fv_1001),
    ))

    c_t2_eroded = dict(c_t2_l1_cliff)
    c_t2_eroded["lith_z_mid"] = -150.0  # z_T = +412.5 m (eroded away before t=T)
    arms.append(_make_arm_record(
        arm_id="T2_S4_NC_ERODED", display_label="T2-S4-NC-ERODED",
        wave="track2-s4", track="TRACK2_B9_NEARFLAT", block="T2-A",
        arm_family="T2-S4-NC-ERODED", site_id="S4", role="negative_control",
        description="Negative Control 6: eroded bed at lith_z_mid=-150 m (z_T=+412.5 m; local Sc=0.78)",
        cfg=c_t2_eroded, fv_cfg=dict(fv_1001),
    ))

    c_t2_dt2 = dict(c_t2_l1_cliff)
    c_t2_dt2["n_steps"] = 16000
    arms.append(_make_arm_record(
        arm_id="T2_S4_LITH1_DT2", display_label="T2-S4-LITH1-DT2",
        wave="track2-s4", track="TRACK2_B9_NEARFLAT", block="T2-A",
        arm_family="T2-S4-LITH1-DT2", site_id="S4", role="dt_convergence",
        description="Timestep convergence check: exact T2-S4-LITH1-CLIFF at dt/2 (16,000 steps)",
        cfg=c_t2_dt2, fv_cfg=dict(fv_1001),
    ))

    for sid in ("S1", "S8"):
        c = build_track2_base_cfg(sid, entries)
        c["K_r"] *= 0.72
        c["K_s"] = 1.80 * c["K_r"]
        arms.append(_make_arm_record(
            arm_id=f"T2_REGD_KFV072_{sid}", display_label=f"T2-REGD-KFV072 ({sid})",
            wave="track2-regd", track="TRACK2_B9_NEARFLAT", block="T2-B",
            arm_family="T2-REGD-KFV072", site_id=sid, role="primary",
            description="Universal Voronoi efficiency factor c_K_fv=0.72x on K_r and K_s",
            cfg=c, fv_cfg=dict(fv_1001),
        ))

    for sid, c_kfv in (("S1", 0.72), ("S4", 1.35), ("S8", 0.72)):
        c = build_track2_base_cfg(sid, entries)
        c["K_r"] *= c_kfv
        c["K_s"] = 1.80 * c["K_r"]
        c["D_hill"] *= 0.50
        arms.append(_make_arm_record(
            arm_id=f"T2_REGD_DLOW_{sid}", display_label=f"T2-REGD-DLOW ({sid})",
            wave="track2-regd", track="TRACK2_B9_NEARFLAT", block="T2-B",
            arm_family="T2-REGD-DLOW", site_id=sid, role="primary",
            description=f"c_K_fv={c_kfv:.2f}x + D_hill=0.50x prior (Dd boost & steepening)",
            cfg=c, fv_cfg=dict(fv_1001),
        ))

    for sid in ("S1", "S8"):
        c = build_track2_base_cfg(sid, entries)
        c["K_r"] *= 0.72
        c["K_s"] = 1.80 * c["K_r"]
        c.update({"V_settle": 2.50, "F_f": 0.05, "A_crit": 1.5e4})
        arms.append(_make_arm_record(
            arm_id=f"T2_REGD_ALLUV_{sid}", display_label=f"T2-REGD-ALLUV ({sid})",
            wave="track2-regd", track="TRACK2_B9_NEARFLAT", block="T2-B",
            arm_family="T2-REGD-ALLUV", site_id=sid, role="primary",
            description="c_K_fv=0.72x + alluvial valley flattening (V_settle=2.5, F_f=0.05, A_crit=1.5e4)",
            cfg=c, fv_cfg=dict(fv_1001),
        ))

    for sid, c_kfv in (("S1", 0.72), ("S4", 1.30)):
        c = build_track2_base_cfg(sid, entries)
        c["K_r"] *= c_kfv
        c["K_s"] = 1.80 * c["K_r"]
        c.update({"routing_mode": 3, "mfd_p": 2.0, "mfd_p_chan": 8.0, "A_trans": 5.0e4})
        arms.append(_make_arm_record(
            arm_id=f"T2_REGD_HYBRID_{sid}", display_label=f"T2-REGD-HYBRID ({sid})",
            wave="track2-regd", track="TRACK2_B9_NEARFLAT", block="T2-B",
            arm_family="T2-REGD-HYBRID", site_id=sid, role="primary",
            description=f"c_K_fv={c_kfv:.2f}x + hybrid routing_mode=3 (mfd_p_chan=8, A_trans=5e4)",
            cfg=c, fv_cfg=dict(fv_1001),
        ))

    c_t2_u0 = build_track2_base_cfg("S1", entries)
    c_t2_u0["uniform_U"] = 0.0
    arms.append(_make_arm_record(
        arm_id="T2_NC_U0_S1", display_label="T2-NC-U0 (S1)",
        wave="track2-regd", track="TRACK2_B9_NEARFLAT", block="T2-C",
        arm_family="T2-NC-U0", site_id="S1", role="negative_control",
        description="Negative Control 7: zero-uplift null on S1 (must give R_sub1 < 5.0 m)",
        cfg=c_t2_u0, fv_cfg=dict(fv_1001),
    ))

    c_t2_dhigh = build_track2_base_cfg("S1", entries)
    c_t2_dhigh["D_hill"] *= 4.0
    arms.append(_make_arm_record(
        arm_id="T2_NC_DHIGH_S1", display_label="T2-NC-DHIGH (S1)",
        wave="track2-regd", track="TRACK2_B9_NEARFLAT", block="T2-C",
        arm_family="T2-NC-DHIGH", site_id="S1", role="negative_control",
        description="Negative Control 8: over-diffusive D_hill=4.0x prior on S1",
        cfg=c_t2_dhigh, fv_cfg=dict(fv_1001),
    ))

    ids = [a["arm_id"] for a in arms]
    if len(arms) != 46 or len(set(ids)) != 46:
        raise GuardError(f"Expected 46 unique arms, got total={len(arms)}, unique={len(set(ids))}")
    return arms


# ---------------------------------------------------------------------------
# Exact CP117-C R2 Hydrological, Morphometric, Spectral & Local face_Sc Ops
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
    HB-2 closure: exact spatially local per-cell hard_frac and cell_Sc matching
    space_lem_v2_fv.cpp L2178-2219 (update_lithology_erodibility_fv) & L2768-2801
    (step_hillslope_diffusion_fv) for horizontal strata (lith_dip_deg=0, lith_plunge_y=0).
    """
    z = np.asarray(eta, dtype=np.float64)
    ny, nx = z.shape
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
        m1 = 0.5 * (np.tanh((zeta - (z_mid1 - half_h1)) * inv_w) - np.tanh((zeta - (z_mid1 + half_h1)) * inv_w))
        if lith_mode >= 2:
            z_mid2 = z_mid1 + float(cfg.get("lith2_z_offset", 0.0))
            half_h2 = 0.5 * max(4.0, float(cfg.get("lith2_thick", 20.0)))
            m2 = 0.5 * (np.tanh((zeta - (z_mid2 - half_h2)) * inv_w) - np.tanh((zeta - (z_mid2 + half_h2)) * inv_w))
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
    """
    HB-2 closure: evaluate 4-neighbor cardinal faces against exact local face-average
    face_Sc = 0.5 * (cell_Sc[u] + cell_Sc[v]) matching eval_diffusion_fv_omp() L2714.
    """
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
    frac_pct = 100.0 * float(n_gt_local) / float(n_total)
    max_ratio = float(np.max(vals)) if vals.size > 0 else 0.0
    max_hf = float(np.max(hf_sel)) if hf_sel.size > 0 else 0.0
    return {
        "n_4nb_gt_Sc_local": n_gt_local,
        "frac_4nb_gt_Sc_local_pct": frac_pct,
        "max_s4_over_Sc_local": max_ratio,
        "max_hard_frac_final": max_hf,
        "n_cells_checked": n_total,
    }


def priority_flood_eps(z: np.ndarray, eps: float = 1.0e-5) -> np.ndarray:
    """Barnes Priority-Flood with strict positive epsilon elevation increment (exact CP117)."""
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
    enforce_dev3_only(str(site_dem["site_entry"]["site_id"]), "extract_observed_site_distributions")
    obs = np.asarray(site_dem["obsH_25m"], dtype=np.float64)
    m_basin = np.asarray(site_dem["M_BASIN"], dtype=bool)
    labels = np.asarray(site_dem["M_SUB_MATCH_LABELS"], dtype=np.int8)
    sub_union = np.asarray(site_dem["M_SUB_MATCH_UNION"], dtype=bool)
    gy, gx = np.gradient(obs, dx)
    cgrad = np.hypot(gx, gy)

    sub_ids = sorted(int(x) for x in np.unique(labels) if int(x) > 0)
    zn_sub_parts: list[np.ndarray] = []
    slp_sub_parts: list[np.ndarray] = []
    for sid in sub_ids:
        sm = labels == sid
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
    sid = enforce_dev3_only(str(entry["site_id"]), "evaluate_track1_b0_baseline")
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

    return {
        "site_id": sid, "candidate_id": str(entry["candidate_id"]), "name": str(entry["name"]),
        "R_obs_m": r_obs, "RMSE_B0_m": rmse_b0, "rel_RMSE_B0_pct": rel_rmse_b0,
        "MAE_B0_m": mae_b0, "bias_B0_m": bias_b0, "R2_B0": float(mb_info["R2_B0"]),
        "sigma_IC_over_Lv": finite_or_none(mb_info.get("sigma_IC_over_Lv")),
        "slope_RMSE_B0": slope_rmse_b0,
        "W1_slope_B0": w1_distance_1d(slp_b, slp_o), "W1_z_norm_B0": w1_distance_1d(zn_b, zn_o),
        "F1_50m_B0": float(dd_stats["F1_50m"]), "Chamfer_m_B0": finite_or_none(dd_stats["Chamfer_m"]),
        "F1_50m_main_B0": float(main_stats["F1_50m"]), "Dd_obs": float(mb_info["Dd_km_per_km2"]),
    }


def build_track1_guard_fail_row(
    arm: Mapping[str, Any],
    site_dem: Mapping[str, Any],
    b0_stats: Mapping[str, Any],
    meta: Mapping[str, Any],
) -> dict[str, Any]:
    """HB-1 closure: structured GUARD_FAIL Track 1 CSV/JSON row for an aborted/failed run."""
    entry = site_dem["site_entry"]
    sid = enforce_dev3_only(str(entry["site_id"]), f"build_track1_guard_fail_row:{arm['arm_id']}")
    diag = meta.get("diag") if isinstance(meta.get("diag"), Mapping) else {}
    return {
        "track": "TRACK1_B9_DEM_RECON",
        "arm_id": str(arm["arm_id"]),
        "block": str(arm["block"]),
        "arm_family": str(arm["arm_family"]),
        "role": str(arm["role"]),
        "site_id": sid,
        "name": str(entry["name"]),
        "solver": "PERM_4A1",
        "mesh_seed": DEFAULT_MESH_SEED,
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
    arm_id: str,
    block: str,
    arm_family: str,
    role: str,
    solver_res: Mapping[str, Any],
    s_crit_eff: float = 1.25,
    dx: float = DX_M,
) -> dict[str, Any]:
    entry = site_dem["site_entry"]
    sid = enforce_dev3_only(str(entry["site_id"]), f"evaluate_track1_run:{arm_id}")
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
        "arm_id": arm_id, "block": block, "arm_family": arm_family, "role": role,
        "site_id": sid, "name": str(entry["name"]), "solver": "PERM_4A1", "mesh_seed": DEFAULT_MESH_SEED,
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
    arm: Mapping[str, Any],
    site_dem: Mapping[str, Any],
    meta: Mapping[str, Any],
) -> dict[str, Any]:
    """HB-1 closure: structured GUARD_FAIL Track 2 CSV/JSON row (strictly passes Track 2 firewall)."""
    entry = site_dem["site_entry"]
    sid = enforce_dev3_only(str(entry["site_id"]), f"build_track2_guard_fail_row:{arm['arm_id']}")
    obs_sub = entry["morphometry"]["M_SUB_MATCH_equal_weight_mean"]
    obs_bas = entry["morphometry"]["M_BASIN"]
    diag = meta.get("diag") if isinstance(meta.get("diag"), Mapping) else {}
    row: dict[str, Any] = {
        "track": "TRACK2_B9_NEARFLAT",
        "arm_id": str(arm["arm_id"]),
        "block": str(arm["block"]),
        "arm_family": str(arm["arm_family"]),
        "role": str(arm["role"]),
        "is_stratified": bool(arm["is_stratified"]),
        "scoreboard_lane": "STRATIFIED_DIAGNOSTIC" if arm["is_stratified"] else "UNIFORM_ROCK_DEV3",
        "site_id": sid,
        "name": str(entry["name"]),
        "solver": "PERM_4A1",
        "seed_id": TRACK2_SEED_ID,
        "fv_mesh_seed": DEFAULT_MESH_SEED,
        "M_SUB_MATCH_w1_convention": "POOLED_PER_SUB_ZNORM",
        "R_obs_sub_m": float(obs_sub["R_basin_m"]),
        "slope_q50_obs_sub": float(obs_sub["slope_q50"]),
        "slope_IQR_obs_sub": float(obs_sub["slope_IQR"]),
        "Dd_obs_sub": float(obs_sub["Dd_km_per_km2"]),
        "k_sn_045_obs_sub": finite_or_none(obs_sub.get("k_sn_045_m")),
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
        "diag_ok": int(diag.get("ok") or 0),
        "finite_ok": bool(meta.get("finite_ok", False)),
        "cum_rel_mass_residual": finite_or_none(diag.get("cumulative_rel_mass_residual")),
        "max_step_rel_mass_residual": finite_or_none(diag.get("max_step_rel_mass_residual")),
        "ring_err_m": finite_or_none(meta.get("ring_err_m")),
        "eta_RH_err_m": finite_or_none(meta.get("eta_RH_err_m")),
        "n_4nb_gt_Sc_local": None, "frac_4nb_gt_Sc_local_pct": None,
        "max_s4_over_Sc_local": None, "max_hard_frac_final": None,
        "n_4nb_gt_Sc_base": None, "s_crit_eff": float(arm["s_crit_eff"]),
        "max_H_final_m": finite_or_none(diag.get("max_H_final")),
        "total_diff_substeps": int(diag.get("total_diff_substeps") or 0),
        "wall_s": finite_or_none(meta.get("wall_s")),
        "hard_guard_pass": False,
        "iso_pass": False,
        "morph_pass": False,
        "status_badge": "GUARD_FAIL",
        "abort_error": str(meta.get("error") or "solver_failed_without_output"),
    }
    assert_track2_firewall(row, context=f"build_track2_guard_fail_row:{arm['arm_id']}")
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
    """
    Compute site-independent emergent watershed morphometry & spectral isotropy on 240x240,
    with HB-2 exact spatially local per-cell face_Sc guard (frac <= 0.10% AND max_ratio <= 1.35).
    """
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

    # HB-2 closure: exact local per-cell face_Sc check directly from (eta, H, cfg)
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
        and ring_err is not None and ring_err == 0.0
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
    arm_id: str,
    block: str,
    arm_family: str,
    role: str,
    is_stratified: bool,
) -> dict[str, Any]:
    entry = site_dem["site_entry"]
    sid = enforce_dev3_only(str(entry["site_id"]), f"score_track2_against_site:{arm_id}")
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
        "arm_id": arm_id, "block": block, "arm_family": arm_family, "role": role,
        "is_stratified": bool(is_stratified),
        "scoreboard_lane": "STRATIFIED_DIAGNOSTIC" if is_stratified else "UNIFORM_ROCK_DEV3",
        "site_id": sid, "name": str(entry["name"]), "solver": "PERM_4A1",
        "seed_id": TRACK2_SEED_ID, "fv_mesh_seed": DEFAULT_MESH_SEED,
        "M_SUB_MATCH_w1_convention": "POOLED_PER_SUB_ZNORM",
        "R_obs_sub_m": r_obs_sub,
        "slope_q50_obs_sub": float(obs_sub["slope_q50"]),
        "slope_IQR_obs_sub": float(obs_sub["slope_IQR"]),
        "Dd_obs_sub": float(obs_sub["Dd_km_per_km2"]),
        "k_sn_045_obs_sub": ksn45_obs_sub,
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
    assert_track2_firewall(row, context=f"score_track2_against_site:{arm_id}")
    return row


# ---------------------------------------------------------------------------
# Three Boolean-Complete 2^3 = 8-State Deterministic MECE Classifiers (HB-1 Safe)
# ---------------------------------------------------------------------------
CP118_T1_VERDICTS: tuple[str, ...] = (
    "CP118_T1_ABORT_GUARD_FAIL",
    "CP118_T1_CONTROL_OR_DT_FAIL",
    "CP118_T1_CANDIDATE_READY_FOR_LOCKED_9SITE",
    "CP118_T1_DIAGNOSTIC_NEGATIVE_HOLD",
)

CP118_T2_S4_VERDICTS: tuple[str, ...] = (
    "CP118_T2_S4_ABORT_GUARD_FAIL",
    "CP118_T2_S4_CONTROL_OR_DT_FAIL",
    "CP118_T2_S4_STRAT_MECHANISM_CONFIRMED",
    "CP118_T2_S4_STRAT_NULL_OR_INSUFFICIENT",
)

CP118_T2_REGD_VERDICTS: tuple[str, ...] = (
    "CP118_T2_REGD_ABORT_GUARD_FAIL",
    "CP118_T2_REGD_CONTROL_FAIL",
    "CP118_T2_REGD_VORONOI_CAL_CONFIRMED",
    "CP118_T2_REGD_DIAGNOSTIC_NEGATIVE_HOLD",
)


def classify_cp118_t1_mece(g_num: bool, p_skill: bool, p_nc_dt: bool) -> str:
    if not bool(g_num):
        return "CP118_T1_ABORT_GUARD_FAIL"
    if not bool(p_nc_dt):
        return "CP118_T1_CONTROL_OR_DT_FAIL"
    if bool(p_skill):
        return "CP118_T1_CANDIDATE_READY_FOR_LOCKED_9SITE"
    return "CP118_T1_DIAGNOSTIC_NEGATIVE_HOLD"


def classify_cp118_t2_s4_mece(g_num: bool, p_strat: bool, p_nc_dt: bool) -> str:
    if not bool(g_num):
        return "CP118_T2_S4_ABORT_GUARD_FAIL"
    if not bool(p_nc_dt):
        return "CP118_T2_S4_CONTROL_OR_DT_FAIL"
    if bool(p_strat):
        return "CP118_T2_S4_STRAT_MECHANISM_CONFIRMED"
    return "CP118_T2_S4_STRAT_NULL_OR_INSUFFICIENT"


def classify_cp118_t2_regd_mece(g_num: bool, p_gain: bool, p_nc: bool) -> str:
    if not bool(g_num):
        return "CP118_T2_REGD_ABORT_GUARD_FAIL"
    if not bool(p_nc):
        return "CP118_T2_REGD_CONTROL_FAIL"
    if bool(p_gain):
        return "CP118_T2_REGD_VORONOI_CAL_CONFIRMED"
    return "CP118_T2_REGD_DIAGNOSTIC_NEGATIVE_HOLD"


def verify_all_cp118_mece_truth_tables() -> dict[str, Any]:
    c_t1 = {v: 0 for v in CP118_T1_VERDICTS}
    c_s4 = {v: 0 for v in CP118_T2_S4_VERDICTS}
    c_rd = {v: 0 for v in CP118_T2_REGD_VERDICTS}
    for mask in range(8):
        b0 = bool((mask >> 2) & 1)
        b1 = bool((mask >> 1) & 1)
        b2 = bool(mask & 1)
        c_t1[classify_cp118_t1_mece(b0, b1, b2)] += 1
        c_s4[classify_cp118_t2_s4_mece(b0, b1, b2)] += 1
        c_rd[classify_cp118_t2_regd_mece(b0, b1, b2)] += 1
    ok = (
        list(c_t1.values()) == [4, 2, 1, 1]
        and list(c_s4.values()) == [4, 2, 1, 1]
        and list(c_rd.values()) == [4, 2, 1, 1]
    )
    return {
        "pass": ok,
        "track1_counts": c_t1,
        "track2_s4_counts": c_s4,
        "track2_regd_counts": c_rd,
        "n_states_per_classifier": 8,
    }


def _row_f(row: Mapping[str, Any] | None, key: str) -> float | None:
    return finite_or_none(row.get(key)) if row is not None else None


def evaluate_cp118_track1_hypotheses_and_verdict(
    t1_rows_by_id: Mapping[str, Mapping[str, Any]],
    cp117_t1_base: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """HB-1 hardened Track 1 hypothesis, negative-control & MECE evaluator (zero TypeError on None metrics)."""
    complete = len(t1_rows_by_id) == 28
    g_num = complete and all(bool(r.get("hard_guard_pass")) for r in t1_rows_by_id.values())
    failed_guards = sorted(aid for aid, r in t1_rows_by_id.items() if not bool(r.get("hard_guard_pass")))

    # H1-A (NB-3 aligned: paired median(P50_sim - P50_CP117) >= +0.03)
    h1a_by_fam: dict[str, bool] = {}
    for fam in ("T1-ACRIT-25K", "T1-OMEGA-SCALED", "T1-HYBRID-R3"):
        prefix = fam.replace("-", "_")
        r_map = {s: t1_rows_by_id.get(f"{prefix}_{s}") for s in FROZEN_DEV3_SITES}
        if any(
            r_map[s] is None
            or _row_f(r_map[s], "Dd_ratio") is None
            or _row_f(r_map[s], "P50") is None
            or _row_f(r_map[s], "F1_50m") is None
            or _row_f(r_map[s], "E_grid_iso_basin") is None
            for s in FROZEN_DEV3_SITES
        ):
            h1a_by_fam[fam] = False
            continue
        dd_in_band = all(0.85 <= float(_row_f(r_map[s], "Dd_ratio")) <= 1.25 for s in FROZEN_DEV3_SITES)
        dd_trimmed = all(
            abs(float(_row_f(r_map[s], "Dd_ratio")) - 1.0) <= abs(float(cp117_t1_base[s]["Dd_ratio"]) - 1.0) - 0.15
            for s in ("S1", "S8")
        )
        dp50 = [float(_row_f(r_map[s], "P50")) - float(cp117_t1_base[s]["P50"]) for s in FROZEN_DEV3_SITES]
        f1_ok = all(float(_row_f(r_map[s], "F1_50m")) >= float(cp117_t1_base[s]["F1_50m"]) - 0.01 for s in FROZEN_DEV3_SITES)
        iso_ok = all(float(_row_f(r_map[s], "E_grid_iso_basin")) <= 1.25 for s in FROZEN_DEV3_SITES)
        h1a_by_fam[fam] = bool((dd_in_band or dd_trimmed) and float(np.median(dp50)) >= 0.03 and f1_ok and iso_ok)
    h1a_pass = any(h1a_by_fam.values())

    # H1-B: bounded REGIME-D
    base_med_drmse = float(np.median([float(cp117_t1_base[s]["Delta_RMSE_vs_B0_m"]) for s in FROZEN_DEV3_SITES]))
    h1b_by_fam: dict[str, bool] = {}
    for fam in ("T1-REGD-KUP", "T1-REGD-ULOW", "T1-REGD-COMBO"):
        prefix = fam.replace("-", "_")
        r_map = {s: t1_rows_by_id.get(f"{prefix}_{s}") for s in FROZEN_DEV3_SITES}
        if any(
            r_map[s] is None
            or _row_f(r_map[s], "Delta_RMSE_vs_B0_m") is None
            or _row_f(r_map[s], "F1_50m") is None
            or _row_f(r_map[s], "F1_50m_B0") is None
            or _row_f(r_map[s], "E_grid_iso_basin") is None
            for s in FROZEN_DEV3_SITES
        ):
            h1b_by_fam[fam] = False
            continue
        all_neg = all(float(_row_f(r_map[s], "Delta_RMSE_vs_B0_m")) < 0.0 for s in FROZEN_DEV3_SITES)
        med_drmse = float(np.median([float(_row_f(r_map[s], "Delta_RMSE_vs_B0_m")) for s in FROZEN_DEV3_SITES]))
        f1_gt_b0 = all(float(_row_f(r_map[s], "F1_50m")) > float(_row_f(r_map[s], "F1_50m_B0")) for s in FROZEN_DEV3_SITES)
        iso_ok = all(float(_row_f(r_map[s], "E_grid_iso_basin")) <= 1.25 for s in FROZEN_DEV3_SITES)
        h1b_by_fam[fam] = bool(all_neg and (med_drmse <= base_med_drmse - 1.5) and f1_gt_b0 and iso_ok)
    h1b_pass = any(h1b_by_fam.values())

    # H1-C: S4 horizontal stratigraphy
    s4_base_rmse = float(cp117_t1_base["S4"]["RMSE_m"])
    nc_inv = t1_rows_by_id.get("T1_S4_NC_INV")
    inv_rmse = _row_f(nc_inv, "RMSE_m")
    inv_w1 = _row_f(nc_inv, "W1_slope")
    h1c_by_arm: dict[str, bool] = {}
    for aid in ("T1_S4_LITH1", "T1_S4_LITH1_CLIFF"):
        r = t1_rows_by_id.get(aid)
        r_rmse = _row_f(r, "RMSE_m")
        r_w1 = _row_f(r, "W1_slope")
        r_iso = _row_f(r, "E_grid_iso_basin")
        if r_rmse is None or inv_rmse is None or r_iso is None:
            h1c_by_arm[aid] = False
            continue
        beats_inv = (r_rmse < inv_rmse) or (r_w1 is not None and inv_w1 is not None and r_w1 < inv_w1)
        h1c_by_arm[aid] = bool((r_rmse <= s4_base_rmse - 1.5) and beats_inv and (r_iso <= 1.25))
    h1c_pass = any(h1c_by_arm.values())

    # Negative controls & DT2 (fully guarded against None metrics!)
    bur_rmse = _row_f(t1_rows_by_id.get("T1_S4_NC_BURIED"), "RMSE_m")
    nc_t1_1_pass = bool(bur_rmse is not None and abs(bur_rmse - s4_base_rmse) <= 0.01)

    nc_t1_3_pass = all(
        (b_val := _row_f(t1_rows_by_id.get(f"T1_NC_U0_{s}"), "bias_m")) is not None
        and b_val < float(cp117_t1_base[s]["bias_m"]) - 10.0
        for s in FROZEN_DEV3_SITES
    )

    nc_t1_4_pass = True
    for s in ("S1", "S4"):
        rk = t1_rows_by_id.get(f"T1_NC_OMEGA_KILL_{s}")
        er_v = _row_f(rk, "total_rock_eroded_m3")
        f1_v = _row_f(rk, "F1_50m")
        dd_v = _row_f(rk, "Dd_sim")
        if er_v is None or f1_v is None or dd_v is None:
            nc_t1_4_pass = False
            break
        er_ok = er_v < 0.35 * float(cp117_t1_base[s]["total_rock_eroded_m3"])
        ch_ok = (f1_v < float(cp117_t1_base[s]["F1_50m"]) - 0.03) or (dd_v < 0.85 * float(cp117_t1_base[s]["Dd_sim"]))
        if not (er_ok and ch_ok):
            nc_t1_4_pass = False

    r_l1 = t1_rows_by_id.get("T1_S4_LITH1")
    r_dt2 = t1_rows_by_id.get("T1_S4_LITH1_DT2")
    l1_rmse, dt_rmse = _row_f(r_l1, "RMSE_m"), _row_f(r_dt2, "RMSE_m")
    l1_f1, dt_f1 = _row_f(r_l1, "F1_50m"), _row_f(r_dt2, "F1_50m")
    l1_iso, dt_iso = _row_f(r_l1, "E_grid_iso_basin"), _row_f(r_dt2, "E_grid_iso_basin")
    dt2_t1_pass = bool(
        l1_rmse is not None and dt_rmse is not None and abs(dt_rmse - l1_rmse) <= 0.25
        and l1_f1 is not None and dt_f1 is not None and abs(dt_f1 - l1_f1) <= 0.02
        and l1_iso is not None and dt_iso is not None and abs(dt_iso - l1_iso) <= 0.05
    )

    p_skill = bool(h1a_pass or h1b_pass)
    p_nc_dt = bool(nc_t1_1_pass and nc_t1_3_pass and nc_t1_4_pass and dt2_t1_pass)
    verdict = classify_cp118_t1_mece(g_num, p_skill, p_nc_dt) if complete else f"INCOMPLETE ({len(t1_rows_by_id)}/28)"
    return {
        "is_complete": complete,
        "n_completed": len(t1_rows_by_id),
        "n_guard_fail": len(failed_guards),
        "guard_fail_arm_ids": failed_guards,
        "G_t1_num": g_num,
        "P_t1_skill": p_skill,
        "P_t1_nc_dt": p_nc_dt,
        "verdict": verdict,
        "hypotheses": {
            "H1_A_pass": h1a_pass, "H1_A_by_family": h1a_by_fam,
            "H1_B_pass": h1b_pass, "H1_B_by_family": h1b_by_fam,
            "H1_C_pass": h1c_pass, "H1_C_by_arm": h1c_by_arm,
        },
        "controls_and_dt2": {
            "NC_T1_1_buried_pass": nc_t1_1_pass,
            "NC_T1_3_u0_bias_pass": nc_t1_3_pass,
            "NC_T1_4_omega_kill_pass": nc_t1_4_pass,
            "DT2_T1_convergence_pass": dt2_t1_pass,
        },
    }


def evaluate_cp118_track2_hypotheses_and_verdict(
    t2_rows_by_id: Mapping[str, Mapping[str, Any]],
    cp117_t2_s1_base: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """HB-1 hardened Track 2 hypothesis, negative-control & MECE evaluator (zero TypeError on None metrics)."""
    s4_ids = (
        "T2_S4_LITH1_BASE", "T2_S4_LITH1_CLIFF", "T2_S4_LITH1_TIGHT",
        "T2_S4_LITH2_CYCLIC", "T2_S4_NC_BURIED", "T2_S4_NC_ERODED", "T2_S4_LITH1_DT2",
    )
    regd_ids = (
        "T2_REGD_KFV072_S1", "T2_REGD_KFV072_S8",
        "T2_REGD_DLOW_S1", "T2_REGD_DLOW_S4", "T2_REGD_DLOW_S8",
        "T2_REGD_ALLUV_S1", "T2_REGD_ALLUV_S8",
        "T2_REGD_HYBRID_S1", "T2_REGD_HYBRID_S4",
        "T2_NC_U0_S1", "T2_NC_DHIGH_S1",
    )
    s4_complete = all(aid in t2_rows_by_id for aid in s4_ids)
    regd_complete = all(aid in t2_rows_by_id for aid in regd_ids)

    s4_fails = [aid for aid in s4_ids if aid in t2_rows_by_id and not bool(t2_rows_by_id[aid].get("hard_guard_pass"))]
    regd_fails = [aid for aid in regd_ids if aid in t2_rows_by_id and not bool(t2_rows_by_id[aid].get("hard_guard_pass"))]
    g_s4_num = s4_complete and len(s4_fails) == 0
    g_regd_num = regd_complete and len(regd_fails) == 0

    # H2-A: S4 horizontal stratigraphy
    nc_eroded = t2_rows_by_id.get("T2_S4_NC_ERODED")
    e_w1 = _row_f(nc_eroded, "W1_slope_sub")
    e_iqr = _row_f(nc_eroded, "slope_IQR")
    h2a_by_arm: dict[str, bool] = {}
    for aid in ("T2_S4_LITH1_BASE", "T2_S4_LITH1_CLIFF", "T2_S4_LITH1_TIGHT", "T2_S4_LITH2_CYCLIC"):
        r = t2_rows_by_id.get(aid)
        w1 = _row_f(r, "W1_slope_sub")
        iqr = _row_f(r, "slope_IQR")
        rel_r = _row_f(r, "abs_rel_R_err_sub")
        g5 = int(r.get("G5_n_passed_of_13_sub") or 0) if r is not None else 0
        iso_ok = bool(r.get("iso_pass")) if r is not None else False
        if w1 is None or iqr is None or rel_r is None or (e_w1 is None and e_iqr is None):
            h2a_by_arm[aid] = False
            continue
        beats_eroded = (
            (e_iqr is not None and iqr >= e_iqr + 0.015)
            or (e_w1 is not None and w1 <= e_w1 - 0.015)
        )
        h2a_by_arm[aid] = bool(w1 <= 0.085 and iqr >= 0.115 and rel_r <= 0.25 and g5 >= 9 and iso_ok and beats_eroded)
    h2a_pass = any(h2a_by_arm.values())

    # NC-T2-1 & DT2-T2 (fully guarded against None metrics!)
    nc_t2_buried = t2_rows_by_id.get("T2_S4_NC_BURIED")
    b_s4 = cp117_t2_s1_base["S4"]
    bur_r = _row_f(nc_t2_buried, "R_sub1_m")
    bur_w1 = _row_f(nc_t2_buried, "W1_slope_sub")
    nc_t2_1_pass = bool(
        bur_r is not None and abs(bur_r - float(b_s4["R_sub1_m"])) <= 0.50
        and bur_w1 is not None and abs(bur_w1 - float(b_s4["W1_slope_sub"])) <= 0.002
    )
    r_cliff = t2_rows_by_id.get("T2_S4_LITH1_CLIFF")
    r_dt2 = t2_rows_by_id.get("T2_S4_LITH1_DT2")
    cl_r, dt_r = _row_f(r_cliff, "R_sub1_m"), _row_f(r_dt2, "R_sub1_m")
    cl_s50, dt_s50 = _row_f(r_cliff, "slope_q50"), _row_f(r_dt2, "slope_q50")
    cl_w1, dt_w1 = _row_f(r_cliff, "W1_slope_sub"), _row_f(r_dt2, "W1_slope_sub")
    cl_e, dt_e = _row_f(r_cliff, "E_grid_iso_full"), _row_f(r_dt2, "E_grid_iso_full")
    dt2_t2_pass = bool(
        cl_r is not None and dt_r is not None and abs(dt_r - cl_r) / max(cl_r, 1.0) <= 0.08
        and cl_s50 is not None and dt_s50 is not None and abs(dt_s50 - cl_s50) <= 0.02
        and cl_w1 is not None and dt_w1 is not None and abs(dt_w1 - cl_w1) <= 0.02
        and cl_e is not None and dt_e is not None and abs(dt_e - cl_e) <= 0.08
    )

    p_s4_nc_dt = bool(nc_t2_1_pass and dt2_t2_pass)
    verdict_s4 = classify_cp118_t2_s4_mece(g_s4_num, h2a_pass, p_s4_nc_dt) if s4_complete else f"INCOMPLETE ({sum(a in t2_rows_by_id for a in s4_ids)}/7)"

    # H2-B: universal c_K_fv = 0.72x
    r_k_s1 = t2_rows_by_id.get("T2_REGD_KFV072_S1")
    r_k_s8 = t2_rows_by_id.get("T2_REGD_KFV072_S8")
    b_s1 = cp117_t2_s1_base["S1"]
    b_s8 = cp117_t2_s1_base["S8"]
    ks1_w1, ks8_w1 = _row_f(r_k_s1, "W1_slope_sub"), _row_f(r_k_s8, "W1_slope_sub")
    ks1_rr, ks8_rr = _row_f(r_k_s1, "abs_rel_R_err_sub"), _row_f(r_k_s8, "abs_rel_R_err_sub")
    h2b_pass = bool(
        ks1_w1 is not None and ks1_w1 <= 0.065
        and ks8_w1 is not None and ks8_w1 <= 0.085
        and ks1_rr is not None and ks1_rr <= float(b_s1["abs_rel_R_err_sub"]) - 0.10
        and ks8_rr is not None and ks8_rr <= float(b_s8["abs_rel_R_err_sub"]) - 0.10
        and bool(r_k_s1 and r_k_s1.get("iso_pass")) and bool(r_k_s8 and r_k_s8.get("iso_pass"))
    )

    # H2-C: slope_IQR widening
    h2c_by_arm: dict[str, bool] = {}
    for aid, sid in (
        ("T2_REGD_DLOW_S1", "S1"), ("T2_REGD_DLOW_S8", "S8"),
        ("T2_REGD_ALLUV_S1", "S1"), ("T2_REGD_ALLUV_S8", "S8"),
        ("T2_REGD_HYBRID_S1", "S1"),
    ):
        r = t2_rows_by_id.get(aid)
        base_r = cp117_t2_s1_base[sid]
        iqr_v = _row_f(r, "slope_IQR")
        w1_v = _row_f(r, "W1_slope_sub")
        h2c_by_arm[aid] = bool(
            r is not None
            and iqr_v is not None and iqr_v >= float(base_r["slope_IQR"]) + 0.025
            and w1_v is not None and w1_v <= float(base_r["W1_slope_sub"]) + 0.01
            and bool(r.get("iso_pass"))
        )
    h2c_pass = any(h2c_by_arm.values())

    # NC-T2-3 & NC-T2-4
    u0_r = _row_f(t2_rows_by_id.get("T2_NC_U0_S1"), "R_sub1_m")
    nc_t2_3_pass = bool(u0_r is not None and u0_r < 5.0)
    dh_dd = _row_f(t2_rows_by_id.get("T2_NC_DHIGH_S1"), "Dd_km_per_km2")
    dh_w1 = _row_f(t2_rows_by_id.get("T2_NC_DHIGH_S1"), "W1_slope_sub")
    nc_t2_4_pass = bool(
        dh_dd is not None and dh_dd < 1.50
        and dh_w1 is not None and dh_w1 > float(b_s1["W1_slope_sub"]) + 0.03
    )

    p_regd_gain = bool(h2b_pass or h2c_pass)
    p_regd_nc = bool(nc_t2_3_pass and nc_t2_4_pass)
    verdict_regd = classify_cp118_t2_regd_mece(g_regd_num, p_regd_gain, p_regd_nc) if regd_complete else f"INCOMPLETE ({sum(a in t2_rows_by_id for a in regd_ids)}/11)"

    out = {
        "is_complete_all_18": bool(s4_complete and regd_complete),
        "n_completed": len(t2_rows_by_id),
        "s4_stratigraphy": {
            "is_complete": s4_complete,
            "n_guard_fail": len(s4_fails),
            "guard_fail_arm_ids": s4_fails,
            "G_t2s4_num": g_s4_num,
            "P_t2s4_strat": h2a_pass,
            "P_t2s4_nc_dt": p_s4_nc_dt,
            "verdict": verdict_s4,
            "H2_A_pass": h2a_pass,
            "H2_A_by_arm": h2a_by_arm,
            "NC_T2_1_buried_pass": nc_t2_1_pass,
            "DT2_T2_convergence_pass": dt2_t2_pass,
        },
        "uniform_rock_regd": {
            "is_complete": regd_complete,
            "n_guard_fail": len(regd_fails),
            "guard_fail_arm_ids": regd_fails,
            "G_t2regd_num": g_regd_num,
            "P_t2regd_gain": p_regd_gain,
            "P_t2regd_nc": p_regd_nc,
            "verdict": verdict_regd,
            "H2_B_pass": h2b_pass,
            "H2_C_pass": h2c_pass,
            "H2_C_by_arm": h2c_by_arm,
            "NC_T2_3_u0_pass": nc_t2_3_pass,
            "NC_T2_4_dhigh_pass": nc_t2_4_pass,
        },
    }
    assert_track2_firewall(out, context="evaluate_cp118_track2_hypotheses_and_verdict")
    return out


# ---------------------------------------------------------------------------
# Isolated Spawned Child PERM_4A-1 Execution (NB-4: rconn.close() in finally:)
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
            "eta": eta2d,
            "R": R2d,
            "H": H2d,
            "ring_err_m": ring_err,
            "eta_RH_err_m": float(np.max(np.abs(eta2d - (R2d + H2d)))),
            "finite_ok": bool(np.all(np.isfinite(eta2d)) and np.all(np.isfinite(R2d)) and np.all(np.isfinite(H2d))),
            "load_wall_s": t1 - t0,
            "call_wall_s": t2 - t1,
            "error": None,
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
    """Run locked PERM_4A-1 Voronoi FV for a DEV-3 site in an isolated spawned child (NB-4 clean pipe close)."""
    enforce_dev3_only(site_id, "run_perm4a1_fv")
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
    arm: Mapping[str, Any],
    error_msg: str,
    *,
    solver_res: Mapping[str, Any] | None = None,
    ic_sha: str | None = None,
) -> dict[str, Any]:
    """HB-1 closure: build deterministic JSON-safe failure receipt (firewall-checked on Track 2)."""
    is_t1 = arm["track"] == "TRACK1_B9_DEM_RECON"
    res = solver_res if isinstance(solver_res, Mapping) else {}
    receipt: dict[str, Any] = {
        "arm_id": str(arm["arm_id"]),
        "display_label": str(arm["display_label"]),
        "wave": str(arm["wave"]),
        "track": str(arm["track"]),
        "block": str(arm["block"]),
        "arm_family": str(arm["arm_family"]),
        "role": str(arm["role"]),
        "site_id": enforce_dev3_only(str(arm["site_id"]), f"failure_receipt:{arm['arm_id']}"),
        "is_stratified": bool(arm["is_stratified"]),
        "s_crit_eff": float(arm["s_crit_eff"]),
        "s_crit_base": float(arm["cfg"]["S_crit"]),
        "cfg_hash": str(arm["cfg_hash"]),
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
        assert_track2_firewall(receipt, context=f"track2_failure_meta:{arm['arm_id']}")
    return receipt


def _worker_run_arm(job: dict[str, Any]) -> dict[str, Any]:
    """HB-1 hardened worker: atomically writes failure receipt on any solver failure or exception."""
    arm = job["arm"]
    arm_id = str(arm["arm_id"])
    sid = enforce_dev3_only(str(arm["site_id"]), f"_worker_run_arm:{arm_id}")
    npz_path = Path(job["npz_path"])
    meta_path = Path(job["meta_path"])
    cfg_hash = str(arm["cfg_hash"])
    rel_base = Path(job["rel_base"]) if job.get("rel_base") else REPO_ROOT
    is_t1 = arm["track"] == "TRACK1_B9_DEM_RECON"

    # HB-1: only skip completed runs where ok is strictly True and hashes match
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
            sdem = load_dev3_site_dem(sid)
            init_r = sdem["IC_BC"]
            ic_sha = sha256_bytes(np.ascontiguousarray(init_r, dtype=np.float64).tobytes())
        else:
            init_r, ic_info = generate_pink_noise_ic(TRACK2_SEED_ID, nx=240, ny=240, dx=DX_M)
            ic_sha = ic_info["sha256"]

        res = run_perm4a1_fv(sid, arm["cfg"], arm["fv_cfg"], init_r, dylib_info=job["dylib_info"])
        if not res.get("ok"):
            err_msg = _describe_solver_failure(res)
            receipt = _make_failure_receipt(arm, err_msg, solver_res=res, ic_sha=ic_sha)
            _atomic_write_text(meta_path, dumps_strict(receipt))
            return receipt

        npz_info = _save_t1_npz(npz_path, res["eta"]) if is_t1 else _save_t2_npz(npz_path, res["eta"], res["H"])
        meta = {
            "arm_id": arm_id,
            "display_label": arm["display_label"],
            "wave": arm["wave"],
            "track": arm["track"],
            "block": arm["block"],
            "arm_family": arm["arm_family"],
            "role": arm["role"],
            "site_id": sid,
            "is_stratified": bool(arm["is_stratified"]),
            "s_crit_eff": float(arm["s_crit_eff"]),
            "s_crit_base": float(arm["cfg"]["S_crit"]),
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
            assert_track2_firewall(meta, context=f"track2_meta:{arm_id}")
        _atomic_write_text(meta_path, dumps_strict(meta))
        return meta
    except Exception as exc:
        receipt = _make_failure_receipt(arm, f"{type(exc).__name__}: {exc}", ic_sha=ic_sha)
        _atomic_write_text(meta_path, dumps_strict(receipt))
        return receipt


def _execute_wave_arms(
    wave_name: str,
    workers: int,
    *,
    results_dir: Path = RESULTS_DIR,
    rel_base: Path = REPO_ROOT,
    worker_fn: Any = _worker_run_arm,
    arms_override: Sequence[Mapping[str, Any]] | None = None,
    dylib_info_override: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """HB-1 hardened wave executor: catches per-future failures, writes receipts, continues remaining arms."""
    if arms_override is None:
        verify_all_26_pins()
        if not verify_perm4a1_abi()["pass"]:
            raise GuardError("PERM_4A-1 ABI verification failed")
        dylib_info = dict(dylib_info_override) if dylib_info_override is not None else ensure_perm4a1_dylib(allow_build=True)
        dev3_entries = load_frozen_manifest_dev3_only()
        all_arms = build_all_46_arms(dev3_entries)
        wave_arms = [a for a in all_arms if a["wave"] == wave_name]
    else:
        dylib_info = dict(dylib_info_override) if dylib_info_override is not None else {}
        wave_arms = [dict(a) for a in arms_override]

    if not wave_arms:
        raise GuardError(f"No arms registered for wave {wave_name!r}")

    wave_arms_lpt = sorted(wave_arms, key=lambda a: (-float(a["est_wall_s"]), str(a["arm_id"])))
    is_t1 = wave_name == "track1"
    rdir = Path(results_dir)
    npz_dir = rdir / ("track1_npz" if is_t1 else "track2_npz")
    meta_dir = rdir / ("track1_meta" if is_t1 else "track2_meta")
    npz_dir.mkdir(parents=True, exist_ok=True)
    meta_dir.mkdir(parents=True, exist_ok=True)

    jobs = [
        {
            "arm": arm,
            "npz_path": str(npz_dir / f"{arm['arm_id']}.npz"),
            "meta_path": str(meta_dir / f"{arm['arm_id']}.json"),
            "rel_base": str(rel_base),
            "dylib_info": dylib_info,
        }
        for arm in wave_arms_lpt
    ]

    print(f"[CP118-R2 wave={wave_name}] Executing {len(jobs)} DEV-3 arms at P={workers} (OMP_NUM_THREADS=1)...", flush=True)
    metas: list[dict[str, Any]] = []
    failed_ids: list[str] = []

    def _record_meta(m: dict[str, Any], job: Mapping[str, Any]) -> None:
        aid = str(job["arm"]["arm_id"])
        metas.append(m)
        if m.get("ok") is True:
            print(f"  [DONE] {aid} (wall={m.get('wall_s') or 0.0:.1f}s, npz={m.get('npz_bytes', 0)/1048576:.2f} MiB)", flush=True)
        else:
            failed_ids.append(aid)
            print(f"  [FAIL] {aid} (GUARD_FAIL: {m.get('error')})", flush=True)

    if int(workers) <= 1:
        for j in jobs:
            try:
                m = worker_fn(j)
            except Exception as exc:
                m = _make_failure_receipt(j["arm"], f"worker_exception: {type(exc).__name__}: {exc}")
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
                    m = _make_failure_receipt(j["arm"], f"future_exception: {type(exc).__name__}: {exc}")
                    _atomic_write_text(Path(j["meta_path"]), dumps_strict(m))
                _record_meta(m, j)

    return {
        "wave": wave_name,
        "n_total": len(jobs),
        "n_ok": len(jobs) - len(failed_ids),
        "n_failed": len(failed_ids),
        "failed_arm_ids": sorted(failed_ids),
        "metas": metas,
    }


# ---------------------------------------------------------------------------
# Mode 1: dry-run (ZERO Solver Execution, ZERO Files Written)
# ---------------------------------------------------------------------------
def run_dry_run(*, workers: int = 4) -> dict[str, Any]:
    pins = verify_all_26_pins()
    abi = verify_perm4a1_abi()
    if not abi["pass"]:
        raise GuardError(f"PERM_4A-1 ABI verification failed: {abi}")
    mece = verify_all_cp118_mece_truth_tables()
    if not mece["pass"]:
        raise GuardError(f"MECE truth tables failed: {mece}")
    dylib = ensure_perm4a1_dylib(allow_build=False)
    dev3_entries = load_frozen_manifest_dev3_only()
    cp117_base = load_cp117_dev3_baselines()
    arms = build_all_46_arms(dev3_entries)

    t1_arms = [a for a in arms if a["track"] == "TRACK1_B9_DEM_RECON"]
    t2_arms = [a for a in arms if a["track"] == "TRACK2_B9_NEARFLAT"]
    p_eff = max(1, int(workers))

    def _wave_est(wname: str) -> dict[str, Any]:
        wa = [a for a in arms if a["wave"] == wname]
        core_s = sum(float(a["est_wall_s"]) for a in wa)
        loads = [0.0] * p_eff
        for a in sorted(wa, key=lambda x: -float(x["est_wall_s"])):
            i_min = int(np.argmin(loads))
            loads[i_min] += float(a["est_wall_s"])
        wall_min = max(loads) / 60.0 if loads else 0.0
        npz_mib = sum(int(a["est_npz_bytes"]) for a in wa) / float(1024 * 1024)
        return {
            "n_arms": len(wa),
            "est_core_min": round(core_s / 60.0, 2),
            "est_wall_min_p4": round(wall_min, 2),
            "est_npz_mib": round(npz_mib, 2),
        }

    w_t1 = _wave_est("track1")
    w_t2s4 = _wave_est("track2-s4")
    w_t2rd = _wave_est("track2-regd")
    proj_wall_min = round(w_t1["est_wall_min_p4"] + w_t2s4["est_wall_min_p4"] + w_t2rd["est_wall_min_p4"] + 2.0, 2)
    proj_npz_mib = round(w_t1["est_npz_mib"] + w_t2s4["est_npz_mib"] + w_t2rd["est_npz_mib"], 2)
    proj_media_mib = 26.5
    proj_meta_csv_mib = 1.5
    proj_total_mib = round(proj_npz_mib + proj_media_mib + proj_meta_csv_mib, 2)

    return {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "mode": "dry-run",
        "solver_runs_executed": 0,
        "dev3_sites_only": list(FROZEN_DEV3_SITES),
        "locked_out_sites_label": "EVAL_RETEST_EXPOSED_6",
        "locked_out_sites_count": len(EVAL_RETEST_EXPOSED_6),
        "pins_verified": pins["total_verified_pins"],
        "r1_sibling_pins_verified": pins["n_r1_sibling_pins"],
        "abi_verified": abi["pass"],
        "abi_sizes_bytes": abi["sizes_bytes"],
        "mece_3x8_verified": mece["pass"],
        "perm4a1_binary": {
            "source_mode": dylib["source_mode"],
            "dylib_rel_path": dylib["dylib_rel_path"],
            "dylib_bytes": dylib["dylib_bytes"],
            "dylib_sha256": dylib["dylib_sha256"],
            "src_sha256": dylib["src_sha256"],
        },
        "arm_counts": {
            "total": len(arms),
            "track1": len(t1_arms),
            "track2": len(t2_arms),
            "by_block": {
                blk: sum(1 for a in arms if a["block"] == blk)
                for blk in ("T1-A", "T1-B", "T1-C", "T1-D", "T2-A", "T2-B", "T2-C")
            },
        },
        "waves": {"track1": w_t1, "track2-s4": w_t2s4, "track2-regd": w_t2rd},
        "budget_projection": {
            "workers": p_eff,
            "omp_threads_per_worker": 1,
            "projected_total_wall_min": proj_wall_min,
            "hard_wall_cap_min": WALL_CAP_MINUTES,
            "wall_within_cap": proj_wall_min <= WALL_CAP_MINUTES,
            "projected_npz_mib": proj_npz_mib,
            "projected_media_mib": proj_media_mib,
            "projected_meta_csv_mib": proj_meta_csv_mib,
            "projected_total_disk_mib": proj_total_mib,
            "hard_disk_cap_mib": round(RESULTS_DISK_CAP_BYTES / float(1024 * 1024), 1),
            "disk_within_cap": proj_total_mib <= (RESULTS_DISK_CAP_BYTES / float(1024 * 1024)),
        },
        "cp117_dev3_baseline_pins_loaded": {
            "track1_sites": sorted(cp117_base["track1_m1001"].keys()),
            "track2_s1_sites": sorted(cp117_base["track2_s1"].keys()),
        },
    }


# ---------------------------------------------------------------------------
# Mode 5: finalize (HB-1 Failure-Resilient, HB-2 Local face_Sc, 0o444 Freeze)
# ---------------------------------------------------------------------------
TRACK1_CSV_COLS: tuple[str, ...] = (
    "arm_id", "block", "arm_family", "role", "site_id", "name", "solver", "mesh_seed",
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

TRACK2_CSV_COLS: tuple[str, ...] = (
    "arm_id", "block", "arm_family", "role", "is_stratified", "scoreboard_lane",
    "site_id", "name", "solver", "seed_id", "fv_mesh_seed", "M_SUB_MATCH_w1_convention",
    "R_obs_sub_m", "slope_q50_obs_sub", "slope_IQR_obs_sub", "Dd_obs_sub", "k_sn_045_obs_sub",
    "E_grid_iso_full", "E_grid_iso_crop160", "cardinal_0_90_ratio", "diagonal_45_135_ratio",
    "beta_2D", "flute", "n_emergent_ge2", "A_sub1_km2", "R_sub1_m", "p95_minus_p05_m",
    "slope_q50", "slope_q90", "slope_IQR", "k_sn_045_m", "k_sn_050_m", "theta",
    "Dd_km_per_km2", "valley_2edt_med_m", "hypsometric_integral", "n_gt_1p25",
    "W1_slope_sub", "W1_z_norm_sub", "W1_slope_sub_eqmean", "W1_z_norm_sub_eqmean",
    "rel_R_err_sub", "abs_rel_R_err_sub", "slope_q50_err_sub", "slope_IQR_err_sub",
    "k_sn_ratio_sub", "k_sn_050_ratio_sub", "G5_n_passed_of_13_sub",
    "macro_context_label", "R_obs_basin_macro_context_m", "W1_slope_basin",
    "W1_z_norm_basin", "rel_R_err_basin", "diag_ok", "finite_ok",
    "cum_rel_mass_residual", "max_step_rel_mass_residual", "ring_err_m", "eta_RH_err_m",
    "n_4nb_gt_Sc_local", "frac_4nb_gt_Sc_local_pct", "max_s4_over_Sc_local", "max_hard_frac_final",
    "n_4nb_gt_Sc_base", "s_crit_eff", "max_H_final_m",
    "total_diff_substeps", "wall_s", "hard_guard_pass", "iso_pass", "morph_pass",
    "status_badge", "abort_error",
)


def run_finalize(
    *,
    freeze_0444: bool = True,
    results_dir: Path = RESULTS_DIR,
    rel_base: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Verify all 46 receipts (including ok=False GUARD_FAIL), score, evaluate MECE, render all PNGs & freeze."""
    import cp118_media_and_reporting as media_mod

    t0 = time.perf_counter()
    rdir = Path(results_dir)
    pins = verify_all_26_pins()
    abi = verify_perm4a1_abi()
    if not abi["pass"]:
        raise GuardError("PERM_4A-1 ABI verification failed at finalize")
    dylib = ensure_perm4a1_dylib(allow_build=False)
    dev3_entries = load_frozen_manifest_dev3_only()
    cp117_base = load_cp117_dev3_baselines()
    arms = build_all_46_arms(dev3_entries)

    site_dems = {sid: load_dev3_site_dem(sid, dev3_entries=dev3_entries) for sid in FROZEN_DEV3_SITES}
    b0_by_site = {sid: evaluate_track1_b0_baseline(site_dems[sid], dx=DX_M) for sid in FROZEN_DEV3_SITES}
    obs_dist_by_site = {sid: extract_observed_site_distributions(site_dems[sid], dx=DX_M) for sid in FROZEN_DEV3_SITES}

    # Load & evaluate Track 1 (28 arms; HB-1 handles ok=False failure receipts cleanly!)
    t1_rows: list[dict[str, Any]] = []
    t1_rows_by_id: dict[str, dict[str, Any]] = {}
    t1_etas_by_id: dict[str, np.ndarray | None] = {}
    for arm in [a for a in arms if a["track"] == "TRACK1_B9_DEM_RECON"]:
        aid = arm["arm_id"]
        npz_fp = rdir / "track1_npz" / f"{aid}.npz"
        meta_fp = rdir / "track1_meta" / f"{aid}.json"
        if not meta_fp.is_file():
            raise GuardError(f"Missing Track 1 meta receipt for {aid}")
        meta = strict_json_load(meta_fp)
        if meta.get("cfg_hash") != arm["cfg_hash"]:
            raise GuardError(f"Track 1 cfg_hash mismatch for {aid}")
        if meta.get("ok") is not True:
            row = build_track1_guard_fail_row(arm, site_dems[arm["site_id"]], b0_by_site[arm["site_id"]], meta)
            eta: np.ndarray | None = None
        else:
            if not npz_fp.is_file() or sha256_file(npz_fp) != meta.get("npz_sha256"):
                raise GuardError(f"Track 1 .npz missing or SHA mismatch for ok=True arm {aid}")
            with np.load(npz_fp, allow_pickle=False) as d:
                eta = np.array(d["eta"], dtype=np.float64, copy=True)
            row = evaluate_track1_run(
                eta, site_dems[arm["site_id"]], b0_by_site[arm["site_id"]],
                arm_id=aid, block=arm["block"], arm_family=arm["arm_family"], role=arm["role"],
                solver_res=meta, s_crit_eff=float(arm["s_crit_eff"]), dx=DX_M,
            )
        t1_rows.append(row)
        t1_rows_by_id[aid] = row
        t1_etas_by_id[aid] = eta

    # Load & evaluate Track 2 (18 arms; HB-1 handles ok=False; HB-2 uses saved (eta, H, cfg) for local face_Sc!)
    t2_rows: list[dict[str, Any]] = []
    t2_rows_by_id: dict[str, dict[str, Any]] = {}
    t2_etas_by_id: dict[str, np.ndarray | None] = {}
    t2_slopes_by_id: dict[str, np.ndarray] = {}
    t2_sub1_masks_by_id: dict[str, np.ndarray | None] = {}
    for arm in [a for a in arms if a["track"] == "TRACK2_B9_NEARFLAT"]:
        aid = arm["arm_id"]
        npz_fp = rdir / "track2_npz" / f"{aid}.npz"
        meta_fp = rdir / "track2_meta" / f"{aid}.json"
        if not meta_fp.is_file():
            raise GuardError(f"Missing Track 2 meta receipt for {aid}")
        meta = strict_json_load(meta_fp)
        assert_track2_firewall(meta, context=f"finalize:track2_meta:{aid}")
        if meta.get("cfg_hash") != arm["cfg_hash"]:
            raise GuardError(f"Track 2 cfg_hash mismatch for {aid}")
        if meta.get("ok") is not True:
            row = build_track2_guard_fail_row(arm, site_dems[arm["site_id"]], meta)
            eta2: np.ndarray | None = None
            slp_em = np.array([], dtype=np.float64)
            sub1_m: np.ndarray | None = None
        else:
            if not npz_fp.is_file() or sha256_file(npz_fp) != meta.get("npz_sha256"):
                raise GuardError(f"Track 2 .npz missing or SHA mismatch for ok=True arm {aid}")
            with np.load(npz_fp, allow_pickle=False) as d:
                eta2 = np.array(d["eta"], dtype=np.float64, copy=True)
                h2 = np.array(d["H"], dtype=np.float64, copy=True) if "H" in d.files else None
            intr, zn_em, slp_em, sub1_m = compute_track2_intrinsic_metrics(
                eta2, H=h2, cfg=arm["cfg"],
                s_crit_eff=float(arm["s_crit_eff"]), s_crit_base=float(arm["cfg"]["S_crit"]),
                solver_res=meta, dx=DX_M,
            )
            row = score_track2_against_site(
                intr, zn_em, slp_em, site_dems[arm["site_id"]], obs_dist_by_site[arm["site_id"]],
                arm_id=aid, block=arm["block"], arm_family=arm["arm_family"],
                role=arm["role"], is_stratified=bool(arm["is_stratified"]),
            )
        t2_rows.append(row)
        t2_rows_by_id[aid] = row
        t2_etas_by_id[aid] = eta2
        t2_slopes_by_id[aid] = slp_em
        t2_sub1_masks_by_id[aid] = sub1_m

    assert_track2_csv_columns(TRACK2_CSV_COLS, context="cp118_track2_metrics.csv")
    _atomic_write_csv(rdir / "cp118_track1_metrics.csv", TRACK1_CSV_COLS, t1_rows)
    _atomic_write_csv(rdir / "cp118_track2_metrics.csv", TRACK2_CSV_COLS, t2_rows)

    t1_eval = evaluate_cp118_track1_hypotheses_and_verdict(t1_rows_by_id, cp117_base["track1_m1001"])
    t2_eval = evaluate_cp118_track2_hypotheses_and_verdict(t2_rows_by_id, cp117_base["track2_s1"])

    cp117_t1_etas = {sid: load_cp117_dev3_baseline_npz("TRACK1", sid)["eta"] for sid in FROZEN_DEV3_SITES}
    cp117_t2_loaded = {sid: load_cp117_dev3_baseline_npz("TRACK2", sid) for sid in FROZEN_DEV3_SITES}
    cp117_t2_etas = {sid: cp117_t2_loaded[sid]["eta"] for sid in FROZEN_DEV3_SITES}
    cp117_t2_slopes: dict[str, np.ndarray] = {}
    for sid in FROZEN_DEV3_SITES:
        bcfg = build_track2_base_cfg(sid, dev3_entries)
        _, _, slp_b, _ = compute_track2_intrinsic_metrics(
            cp117_t2_etas[sid], H=cp117_t2_loaded[sid].get("H"), cfg=bcfg,
            s_crit_eff=float(bcfg["S_crit"]), s_crit_base=float(bcfg["S_crit"]),
            solver_res={"ok": True, "finite_ok": True, "ring_err_m": 0.0, "diag": {"ok": 1, "cumulative_rel_mass_residual": 0.0}, "fv_diag": {"euler_chi": 1, "n_neg_L_edges": 0, "n_obtuse_outside": 0, "n_missed_pixels": 0, "area_rel_err": 0.0}},
            dx=DX_M,
        )
        cp117_t2_slopes[sid] = slp_b

    media_receipts = media_mod.render_all_cp118_media(
        out_media_dir=rdir / "media",
        site_dems=site_dems,
        obs_dist_by_site=obs_dist_by_site,
        cp117_t1_base=cp117_base["track1_m1001"],
        cp117_t2_s1_base=cp117_base["track2_s1"],
        cp117_t1_etas=cp117_t1_etas,
        cp117_t2_etas=cp117_t2_etas,
        cp117_t2_slopes=cp117_t2_slopes,
        t1_rows_by_id=t1_rows_by_id,
        t1_etas_by_id=t1_etas_by_id,
        t2_rows_by_id=t2_rows_by_id,
        t2_etas_by_id=t2_etas_by_id,
        t2_slopes_by_id=t2_slopes_by_id,
        t2_sub1_masks_by_id=t2_sub1_masks_by_id,
        t1_verdict_info=t1_eval,
        t2_verdict_info=t2_eval,
        solver_sha12=dylib["src_sha256"][:12],
        rel_base=rel_base,
    )

    t1_summary = {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "track": "TRACK1_B9_DEM_RECON",
        "dev3_sites": list(FROZEN_DEV3_SITES),
        "b0_baselines": b0_by_site,
        "cp117_dev3_baselines": cp117_base["track1_m1001"],
        "evaluation": t1_eval,
        "media": media_receipts["track1"],
    }
    t2_summary = {
        "checkpoint": CHECKPOINT_ID,
        "scope_id": SCOPE_ID,
        "track": "TRACK2_B9_NEARFLAT",
        "dev3_sites": list(FROZEN_DEV3_SITES),
        "cp117_dev3_s1_baselines": cp117_base["track2_s1"],
        "evaluation": t2_eval,
        "media": media_receipts["track2"],
    }
    assert_track2_firewall(t2_summary, context="cp118_track2_summary.json")
    _atomic_write_text(rdir / "cp118_track1_summary.json", dumps_strict(t1_summary))
    _atomic_write_text(rdir / "cp118_track2_summary.json", dumps_strict(t2_summary))

    inventory: list[dict[str, Any]] = []
    total_bytes = 0
    banned_exts = {".tif", ".tiff", ".mp4", ".mov", ".webm", ".gif", ".pyc"}
    master_fp = rdir / "cp118_master_summary.json"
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
        "dev3_sites_only": list(FROZEN_DEV3_SITES),
        "locked_out_sites_label": "EVAL_RETEST_EXPOSED_6",
        "pins_verified": pins["total_verified_pins"],
        "perm4a1_src_sha256": dylib["src_sha256"],
        "perm4a1_dylib_sha256": dylib["dylib_sha256"],
        "track1_verdict": t1_eval["verdict"],
        "track2_s4_verdict": t2_eval["s4_stratigraphy"]["verdict"],
        "track2_regd_verdict": t2_eval["uniform_rock_regd"]["verdict"],
        "n_track1_arms": len(t1_rows),
        "n_track2_arms": len(t2_rows),
        "n_track1_guard_fail": int(t1_eval["n_guard_fail"]),
        "n_track2_s4_guard_fail": int(t2_eval["s4_stratigraphy"]["n_guard_fail"]),
        "n_track2_regd_guard_fail": int(t2_eval["uniform_rock_regd"]["n_guard_fail"]),
        "n_media_pngs": int(media_receipts["n_total_pngs"]),
        "results_bytes_excluding_master": total_bytes,
        "hard_disk_cap_bytes": RESULTS_DISK_CAP_BYTES,
        "finalize_wall_s": round(time.perf_counter() - t0, 3),
        "inventory": inventory,
    }
    master_txt = dumps_strict(master)
    grand_bytes = total_bytes + len(master_txt.encode("utf-8"))
    if grand_bytes > RESULTS_DISK_CAP_BYTES:
        raise GuardError(f"Hard disk cap exceeded: {grand_bytes} B ({grand_bytes/1048576:.2f} MiB) > 160.0 MiB")
    _atomic_write_text(master_fp, master_txt)

    if freeze_0444:
        for fp in sorted(p for p in rdir.rglob("*") if p.is_file()):
            os.chmod(fp, 0o444)
    return master


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------
def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CP118-R2 DEV-3-Only Diagnostic Benchmark Runner")
    parser.add_argument(
        "--mode",
        choices=("dry-run", "track1", "track2-s4", "track2-regd", "finalize"),
        default="dry-run",
    )
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.mode == "dry-run":
        out = run_dry_run(workers=args.workers)
        print(dumps_strict(out), end="")
        return 0
    if args.mode in ("track1", "track2-s4", "track2-regd"):
        summary = _execute_wave_arms(args.mode, workers=args.workers)
        print(dumps_strict({
            "mode": args.mode,
            "n_total": summary["n_total"],
            "n_ok": summary["n_ok"],
            "n_failed": summary["n_failed"],
            "failed_arm_ids": summary["failed_arm_ids"],
        }), end="")
        return 0
    if args.mode == "finalize":
        master = run_finalize(freeze_0444=True)
        print(dumps_strict({
            "mode": "finalize",
            "track1_verdict": master["track1_verdict"],
            "track2_s4_verdict": master["track2_s4_verdict"],
            "track2_regd_verdict": master["track2_regd_verdict"],
            "n_media_pngs": master["n_media_pngs"],
            "results_mib": round(master["results_bytes_excluding_master"] / 1048576.0, 2),
        }), end="")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
