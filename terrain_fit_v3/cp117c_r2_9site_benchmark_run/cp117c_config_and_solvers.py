#!/usr/bin/env python3
"""
CP117-C R2 (`BENCH-9SITE-V1`) — Immutable Anchors, Out-of-Tree Solver Builder,
Verified ctypes Wrappers, Anti-Leakage & Metric Firewalls, and MECE Verdicts.

Clean immutable sibling package closing all 3 hard blockers (HB-1, HB-2, HB-3)
and all 5 non-blocking precision notes (NB-1..NB-5) from CP117C R1 Review
(09bd3d6a...) while leaving R1 and all upstream anchors 100% untouched.

Strictly offline: ZERO network imports, ZERO edits to upstream C++ sources or
frozen archives, ZERO new solver permissions (`NO PERM_4A-2`, `NO PERM_4B`).
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import math
import multiprocessing
import os
import platform
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

# ---------------------------------------------------------------------------
# Relative Path Resolution (Zero Hardcoded User Paths)
# ---------------------------------------------------------------------------
PKG_DIR = Path(__file__).resolve().parent
PHASE3_DIR = PKG_DIR.parent
BUILD_DIR = PKG_DIR / "build"
RESULTS_DIR = PKG_DIR / "results"

CP117B_R12_DIR = PHASE3_DIR / "v10_7_cp117b_r12_9site_dem_intake"
FROZEN_DEM_DIR = CP117B_R12_DIR / "results_t1" / "frozen_dems"
MANIFEST_PATH = CP117B_R12_DIR / "results_t1" / "manifest_9site_frozen.json"

CHECKPOINT_ID = "CP117-C-R2"
SCOPE_ID = "BENCH-9SITE-V1"

DX_M = 25.0
DY_M = 25.0
RESULTS_DISK_CAP_BYTES = 180 * 1024 * 1024  # 188,743,680 B (180 MiB)
GRID_3X3_PNG_CAP_BYTES = 4 * 1024 * 1024    # 4.0 MiB
SITE_PLATE_PNG_CAP_BYTES = int(1.2 * 1024 * 1024)  # 1.2 MiB
TREND_PNG_CAP_BYTES = int(2.5 * 1024 * 1024)       # 2.5 MiB

# ---------------------------------------------------------------------------
# Pinned Immutable Upstream Anchors (12 Files Relative to PHASE3_DIR + 9 DEMs)
# ---------------------------------------------------------------------------
PINNED_ANCHORS: dict[str, dict[str, Any]] = {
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
    "CP117B_GIS_CORE": {
        "rel_path": "v10_7_cp117b_r12_9site_dem_intake/cp117b_gis_core.py",
        "bytes": 124901,
        "sha256": "b57ace142527d7122b5d1165ec3b40503f8d531e6d463f603de18f7a988038f7",
    },
    "CP117C_R1_REVIEW": {
        "rel_path": "v10_7_cp117c_9site_benchmark_run/CP117C_INDEPENDENT_READINESS_REVIEW.md",
        "bytes": 27994,
        "sha256": "09bd3d6a4816c98def8866e33f5322cd7e55b794814070198ac41ca9f59d9ab0",
    },
    "E0_SOURCE_CPP": {
        "rel_path": "release_src/engine/space_lem.cpp",
        "bytes": 101718,
        "sha256": "1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01",
    },
    "E0_LOCKED_DYLIB": {
        "rel_path": "preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib",
        "bytes": 120872,
        "sha256": "8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9",
    },
    "PERM4A0_SOURCE_CPP": {
        "rel_path": "v10_5_cp115b_r2_perm4a0_strang_omp/space_lem_v2.cpp",
        "bytes": 129715,
        "sha256": "518cc8f7d537fe394bfb4fcd25ad117fd634cb7c29084bebe5459f281eb8410b",
    },
    "PERM4A0_BUILDER_PY": {
        "rel_path": "v10_5_cp115b_r2_perm4a0_strang_omp/build_space_lem_v2.py",
        "bytes": 5371,
        "sha256": "adf3490f64f4a44a81e0ad4ba1c8ecfa246d2a3cd62ddcd7f8842daee7b75833",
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
}

# Immutable R1 sibling files (verified untouched)
CP117C_R1_SIBLING_PINS: dict[str, dict[str, Any]] = {
    "R1_config": {
        "rel_path": "v10_7_cp117c_9site_benchmark_run/cp117c_config_and_solvers.py",
        "bytes": 58493,
        "sha256": "c2f3a29fb9edc17f4f505c7665ee673a6b6aba02a5e5eb22e29f791b34c2bcd7",
    },
    "R1_media": {
        "rel_path": "v10_7_cp117c_9site_benchmark_run/cp117c_metrics_and_media.py",
        "bytes": 91074,
        "sha256": "27bd30eed6e9e9c2efeab5a4655f57abaa52ec8235c2dd8792ee934ef7d1033d",
    },
    "R1_runner": {
        "rel_path": "v10_7_cp117c_9site_benchmark_run/run_cp117c_9site_benchmark.py",
        "bytes": 53224,
        "sha256": "001de15dd17e79707b6dba71f68c07b5889486c610c2e9cfdf7e901229b88680",
    },
    "R1_tests": {
        "rel_path": "v10_7_cp117c_9site_benchmark_run/test_cp117c_readiness.py",
        "bytes": 21252,
        "sha256": "189fa551382df1dc9ef722d95474e7e0cdae9382c0b7aad7c0381181e83ded16",
    },
    "R1_spec": {
        "rel_path": "v10_7_cp117c_9site_benchmark_run/CP117C_READINESS_SPEC.md",
        "bytes": 14381,
        "sha256": "561d5897191615e0343d2dfceefeb5799f31484924624fa157c02bd7de14ba20",
    },
}

# ---------------------------------------------------------------------------
# Fixed Site Order, Splits & Anti-Leakage Constants
# ---------------------------------------------------------------------------
ALL_9_SITES: tuple[str, ...] = ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9")
DEV_3_SITES: tuple[str, ...] = ("S1", "S4", "S8")
HOLDOUT_6_SITES: tuple[str, ...] = ("S2", "S3", "S5", "S6", "S7", "S9")

SITE_SPLIT_MAP: dict[str, str] = {
    "S1": "DEV_3_EXPOSED",
    "S2": "HOLDOUT_6_BLIND",
    "S3": "HOLDOUT_6_BLIND",
    "S4": "DEV_3_NEW",
    "S5": "HOLDOUT_6_BLIND",
    "S6": "HOLDOUT_6_BLIND",
    "S7": "HOLDOUT_6_BLIND",
    "S8": "DEV_3_NEW",
    "S9": "HOLDOUT_6_BLIND",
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

TRACK1_SOLVERS: tuple[str, ...] = ("E0_LOCKED", "PERM_4A0", "PERM_4A1")
TRACK2_SOLVERS: tuple[str, ...] = ("E0_LOCKED", "PERM_4A1")

SOLVER_DISPLAY_NAMES: dict[str, str] = {
    "E0_LOCKED": "E0_LOCKED (Cartesian)",
    "PERM_4A0": "PERM_4A-0 (Strang)",
    "PERM_4A1": "PERM_4A-1 (Voronoi FV)",
}

TRACK1_DEFAULT_MESH_SEED = 1001
TRACK1_DEV3_EXTRA_MESH_SEEDS: tuple[int, ...] = (1002, 1003)

# Exact CP116 / CP117A_R2 §4.2 Track 2 deterministic pink-noise seeds paired 1:1 with Voronoi mesh seeds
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

# ---------------------------------------------------------------------------
# Exceptions & Programmatic Firewalls
# ---------------------------------------------------------------------------
class GuardError(RuntimeError):
    """Fail-closed error for anchor, ABI, build, or execution contract violations."""


class LeakageGuardError(GuardError):
    """Hard-blocks REGIME-D on HOLDOUT_6_BLIND sites and LITH1 on uniform scoreboards."""


class MetricFirewallError(GuardError):
    """Hard-blocks Track 1 georegistered metrics from leaking into Track 2 outputs."""


# Programmatic Track 2 metric firewall: blocks RMSE, F1, Chamfer, pixel residuals, SS_B0, Delta_RMSE
FORBIDDEN_KEY_RE = re.compile(
    r"(rmse|chamfer|pixel_resid|ss_b0|delta_rmse|rmf1|channel_f1|f1_50m|f1_25m|(^|_)f1(_|$))",
    re.IGNORECASE,
)


def enforce_regime_firewall(
    site_id: str,
    param_regime: str,
    *,
    uniform_rock_scoreboard: bool = True,
) -> None:
    """Enforce CP117A_R2 §3.2 anti-leakage firewall."""
    sid = str(site_id).upper()
    reg = str(param_regime).upper()
    if sid not in SITE_SPLIT_MAP:
        raise GuardError(f"Unknown site_id: {site_id!r}")
    is_holdout = SITE_SPLIT_MAP[sid] == "HOLDOUT_6_BLIND"
    if is_holdout and ("REGIME-D" in reg or "REGIME_D" in reg or "SITE_FITTED" in reg):
        raise LeakageGuardError(
            f"LeakageGuardError: {param_regime!r} is HARD-FORBIDDEN on HOLDOUT_6_BLIND site {sid}"
        )
    if uniform_rock_scoreboard and "LITH1" in reg:
        raise LeakageGuardError(
            f"LeakageGuardError: {param_regime!r} is HARD-BANNED from uniform-rock (lith_mode=0) scoreboards"
        )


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


# ---------------------------------------------------------------------------
# Boolean-Complete 2^3 = 8-State MECE Verdict Classifiers (CP117A_R2 §5.1A & §5.1B)
# ---------------------------------------------------------------------------
TRACK1_VERDICTS: tuple[str, ...] = (
    "T1_ABORT_GUARD_FAIL",
    "T1_PASS",
    "T1_MIXED",
    "T1_FAIL",
)

TRACK2_VERDICTS: tuple[str, ...] = (
    "T2_ABORT_GUARD_FAIL",
    "T2_ISOTROPY_AND_MORPH_PASS",
    "T2_ISOTROPY_PASS_MORPH_GAP",
    "T2_ISOTROPY_FAIL",
)


def classify_track1_mece(g_num: bool, p_skill: bool, p_rob: bool) -> str:
    """CP117A_R2 §5.1A Track 1 (B9-DEM-RECON) 2^3 = 8-state boolean-complete MECE classifier."""
    if not bool(g_num):
        return "T1_ABORT_GUARD_FAIL"
    if not bool(p_skill):
        return "T1_FAIL"
    if bool(p_rob):
        return "T1_PASS"
    return "T1_MIXED"


def classify_track2_mece(g_num: bool, p_iso: bool, p_morph: bool) -> str:
    """CP117A_R2 §5.1B Track 2 (B9-NEARFLAT) 2^3 = 8-state boolean-complete MECE classifier."""
    if not bool(g_num):
        return "T2_ABORT_GUARD_FAIL"
    if not bool(p_iso):
        return "T2_ISOTROPY_FAIL"
    if bool(p_morph):
        return "T2_ISOTROPY_AND_MORPH_PASS"
    return "T2_ISOTROPY_PASS_MORPH_GAP"


def verify_mece_truth_tables() -> dict[str, Any]:
    """Exhaustively prove 8/8 mutually exclusive & exhaustive states for §5.1A and §5.1B."""
    t1_counts = {v: 0 for v in TRACK1_VERDICTS}
    t2_counts = {v: 0 for v in TRACK2_VERDICTS}
    for mask in range(8):
        b0 = bool((mask >> 2) & 1)
        b1 = bool((mask >> 1) & 1)
        b2 = bool(mask & 1)
        v1 = classify_track1_mece(b0, b1, b2)
        v2 = classify_track2_mece(b0, b1, b2)
        if v1 not in t1_counts or v2 not in t2_counts:
            raise GuardError(f"Unmapped MECE state mask={mask}: v1={v1}, v2={v2}")
        t1_counts[v1] += 1
        t2_counts[v2] += 1
    exp_t1 = {"T1_ABORT_GUARD_FAIL": 4, "T1_PASS": 1, "T1_MIXED": 1, "T1_FAIL": 2}
    exp_t2 = {
        "T2_ABORT_GUARD_FAIL": 4,
        "T2_ISOTROPY_AND_MORPH_PASS": 1,
        "T2_ISOTROPY_PASS_MORPH_GAP": 1,
        "T2_ISOTROPY_FAIL": 2,
    }
    ok = (
        t1_counts == exp_t1
        and t2_counts == exp_t2
        and sum(t1_counts.values()) == 8
        and sum(t2_counts.values()) == 8
    )
    return {
        "pass": ok,
        "track1_counts": t1_counts,
        "track2_counts": t2_counts,
        "n_states_each": 8,
    }


# ---------------------------------------------------------------------------
# Strict JSON & Cryptographic Hashing Helpers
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
        raise GuardError(f"Non-strict JSON constant {tok!r} in {path}")

    def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise GuardError(f"Duplicate JSON key {k!r} in {path}")
            out[k] = v
        return out

    return json.loads(
        Path(path).read_text(encoding="utf-8"),
        parse_constant=_no_const,
        object_pairs_hook=_no_dup,
    )


def dumps_strict(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=False, allow_nan=False) + "\n"


def load_frozen_manifest(phase3_dir: Path = PHASE3_DIR) -> dict[str, Any]:
    """Load and cryptographically verify manifest_9site_frozen.json."""
    pin = PINNED_ANCHORS["MANIFEST_9SITE_FROZEN"]
    mp = Path(phase3_dir) / pin["rel_path"]
    if not mp.is_file() or mp.is_symlink():
        raise GuardError(f"Frozen manifest missing: {mp}")
    sz = mp.stat().st_size
    sh = sha256_file(mp)
    if sz != pin["bytes"] or sh != pin["sha256"]:
        raise GuardError(
            f"Frozen manifest tampered: bytes={sz} (exp {pin['bytes']}), sha256={sh} (exp {pin['sha256']})"
        )
    man = strict_json_load(mp)
    if man.get("n_sites_frozen") != 9 or not man.get("gate_c1_all_9_passed"):
        raise GuardError("Manifest does not certify 9/9 Gate C1 PASS sites")
    if man.get("persisted_raw_tif_count") != 0:
        raise GuardError("Manifest reports non-zero persisted_raw_tif_count")
    return man


def verify_r1_sibling_untouched(phase3_dir: Path = PHASE3_DIR) -> dict[str, Any]:
    """Verify all 5 R1 code/spec files plus R1 review remain 100% byte-untouched."""
    p3 = Path(phase3_dir)
    checked: dict[str, dict[str, Any]] = {}
    all_r1 = {**CP117C_R1_SIBLING_PINS, "CP117C_R1_REVIEW": PINNED_ANCHORS["CP117C_R1_REVIEW"]}
    for k, pin in all_r1.items():
        fp = p3 / pin["rel_path"]
        if not fp.is_file() or fp.is_symlink():
            raise GuardError(f"Missing R1 sibling file {k}: {pin['rel_path']}")
        sz = fp.stat().st_size
        sh = sha256_file(fp)
        if sz != pin["bytes"] or sh != pin["sha256"]:
            raise GuardError(f"R1 sibling modified for {k}: bytes={sz}, sha256={sh}")
        checked[k] = {"bytes": sz, "sha256": sh}
    return {"pass": True, "n_r1_files": len(checked), "files": checked}


def verify_all_pinned_anchors(phase3_dir: Path = PHASE3_DIR) -> dict[str, Any]:
    """Cryptographically verify all 12 upstream pins, all 9/9 frozen DEMs, and R1 sibling immutability."""
    p3 = Path(phase3_dir)
    verified_upstream: dict[str, dict[str, Any]] = {}
    for key, pin in PINNED_ANCHORS.items():
        fp = p3 / pin["rel_path"]
        if not fp.is_file() or fp.is_symlink():
            raise GuardError(f"Missing pinned anchor {key}: {pin['rel_path']}")
        sz = fp.stat().st_size
        sh = sha256_file(fp)
        if sz != pin["bytes"] or sh != pin["sha256"]:
            raise GuardError(
                f"Pinned anchor mismatch for {key}: bytes={sz} (exp {pin['bytes']}), "
                f"sha256={sh} (exp {pin['sha256']})"
            )
        verified_upstream[key] = {
            "rel_path": pin["rel_path"],
            "bytes": sz,
            "sha256": sh,
        }

    r1_check = verify_r1_sibling_untouched(p3)

    manifest = load_frozen_manifest(p3)
    dem_dir = p3 / "v10_7_cp117b_r12_9site_dem_intake" / "results_t1" / "frozen_dems"
    verified_dems: dict[str, dict[str, Any]] = {}
    site_ids_seen: list[str] = []
    for entry in manifest["sites"]:
        sid = str(entry["site_id"])
        site_ids_seen.append(sid)
        if not entry.get("gate_c1_all_passed"):
            raise GuardError(f"Frozen site {sid} did not pass Gate C1")
        if SITE_SPLIT_MAP.get(sid) != entry.get("split"):
            raise GuardError(f"Split mismatch for {sid}: {entry.get('split')} != {SITE_SPLIT_MAP.get(sid)}")
        npz_path = dem_dir / str(entry["npz_filename"])
        if not npz_path.is_file() or npz_path.is_symlink():
            raise GuardError(f"Missing frozen DEM .npz for {sid}: {entry['npz_filename']}")
        sz = npz_path.stat().st_size
        sh = sha256_file(npz_path)
        if sz != int(entry["npz_bytes"]) or sh != str(entry["npz_sha256"]):
            raise GuardError(
                f"Frozen DEM .npz tampered for {sid}: bytes={sz} (exp {entry['npz_bytes']}), "
                f"sha256={sh} (exp {entry['npz_sha256']})"
            )
        verified_dems[sid] = {
            "candidate_id": str(entry["candidate_id"]),
            "name": str(entry["name"]),
            "split": str(entry["split"]),
            "npz_filename": str(entry["npz_filename"]),
            "bytes": sz,
            "sha256": sh,
            "grid_shape_ny_nx": list(entry["grid_shape_ny_nx"]),
            "z_outlet_m": float(entry["z_outlet_m"]),
        }

    if tuple(site_ids_seen) != ALL_9_SITES:
        raise GuardError(f"Unexpected site order in manifest: {site_ids_seen}")

    # Verify S5-B and S6 Track 2 REGIME-P exact mathematical identity
    s5_pr = manifest["sites"][4]["prelocked_priors"]
    s6_pr = manifest["sites"][5]["prelocked_priors"]
    t2_id_keys = (
        "LithClass", "ClimateClass", "U_lit_mm_yr", "lambda_eff",
        "T2_K_r", "T2_K_s", "T2_D_hill", "T2_S_crit", "T2_T_Myr", "T2_dt_yr", "T2_n_steps",
    )
    s5_s6_t2_identical = all(s5_pr[k] == s6_pr[k] for k in t2_id_keys)
    if not s5_s6_t2_identical:
        raise GuardError("Expected S5-B and S6 Track 2 REGIME-P priors to be identical")

    return {
        "pass": True,
        "n_upstream_pins": len(verified_upstream),
        "n_frozen_dems": len(verified_dems),
        "n_r1_sibling_files_untouched": r1_check["n_r1_files"],
        "total_verified_files": len(verified_upstream) + len(verified_dems),
        "s5_s6_t2_regime_p_identical": s5_s6_t2_identical,
        "upstream": verified_upstream,
        "frozen_dems": verified_dems,
    }


def load_site_entry(site_id: str, manifest: Mapping[str, Any] | None = None) -> dict[str, Any]:
    man = dict(manifest) if manifest is not None else load_frozen_manifest()
    for s in man["sites"]:
        if s["site_id"] == site_id:
            return dict(s)
    raise GuardError(f"Site {site_id!r} not found in frozen manifest")


def load_frozen_site_dem(site_id: str, manifest: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Load and SHA-verify a single site's frozen 25 m DEM .npz archive (read-only)."""
    entry = load_site_entry(site_id, manifest=manifest)
    fp = FROZEN_DEM_DIR / str(entry["npz_filename"])
    if sha256_file(fp) != str(entry["npz_sha256"]):
        raise GuardError(f"SHA-256 mismatch loading {site_id} DEM .npz")
    with np.load(fp, allow_pickle=False) as dat:
        out: dict[str, Any] = {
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
    return out


# ---------------------------------------------------------------------------
# Exact C ABI ctypes Struct Definitions & Static C++ Layout Verifier
# ---------------------------------------------------------------------------
_I = ctypes.c_int32
_D = ctypes.c_double

LEGACY_SIMCONFIG_FIELDS: list[tuple[str, Any]] = [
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
]

V2_SIMCONFIG_FIELDS: list[tuple[str, Any]] = LEGACY_SIMCONFIG_FIELDS + [
    ("strang_split", _I),
    ("omp_threads", _I),
]

FVCONFIG_FIELDS: list[tuple[str, Any]] = [
    ("fv_domain_shape", _I),
    ("fv_mesh_seed", _I),
    ("fv_lloyd_iters", _I),
    ("fv_strang_split", _I),
    ("fv_n_threads", _I),
    ("fv_reserved", _I),
    ("fv_r_min_frac", _D),
    ("fv_disk_radius_m", _D),
]

LEGACY_SIMDIAG_FIELDS: list[tuple[str, Any]] = [
    ("max_step_rel_mass_residual", _D), ("cumulative_rel_mass_residual", _D),
    ("total_tectonic_solid_m3", _D), ("total_sed_in_solid_m3", _D), ("total_rock_eroded_m3", _D),
    ("total_fines_lost_m3", _D), ("total_fluvial_out_m3", _D), ("total_hill_out_m3", _D),
    ("max_slope_final", _D), ("mean_H_final", _D), ("max_H_final", _D),
    ("snapshots_written", _I), ("total_diff_substeps", _I), ("ok", _I),
]

V2_SIMDIAG_FIELDS: list[tuple[str, Any]] = LEGACY_SIMDIAG_FIELDS + [
    ("wall_diff_s", _D),
    ("wall_fluvial_s", _D),
    ("wall_total_s", _D),
]

FVDIAG_FIELDS: list[tuple[str, Any]] = [
    ("n_nodes", _I), ("n_boundary_nodes", _I), ("n_tris", _I), ("n_undirected_edges", _I),
    ("n_neg_L_edges", _I), ("n_obtuse_outside", _I), ("n_missed_pixels", _I), ("euler_chi", _I),
    ("area_exact_m2", _D), ("area_sum_m2", _D), ("area_rel_err", _D),
    ("min_d_ij_m", _D), ("max_L_asym_m", _D), ("dual_azim_ratio_045", _D),
    ("wall_mesh_s", _D), ("wall_proj_s", _D),
]


class SimConfigE0(ctypes.Structure):
    _fields_ = LEGACY_SIMCONFIG_FIELDS


class SimDiagnosticsE0(ctypes.Structure):
    _fields_ = LEGACY_SIMDIAG_FIELDS


class SimConfigV2(ctypes.Structure):
    _fields_ = V2_SIMCONFIG_FIELDS


class SimDiagnosticsV2(ctypes.Structure):
    _fields_ = V2_SIMDIAG_FIELDS


class FVConfig(ctypes.Structure):
    _fields_ = FVCONFIG_FIELDS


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


def _py_struct_desc(cls: type[ctypes.Structure], flist: Sequence[tuple[str, Any]]) -> tuple[list[tuple[str, str, int]], list[int], int]:
    fields: list[tuple[str, str, int]] = []
    offs: list[int] = []
    for fname, ft in flist:
        if hasattr(ft, "_length_"):
            fields.append((fname, "int32_t" if ft._type_ is _I else "double", int(ft._length_)))
        else:
            fields.append((fname, "int32_t" if ft is _I else "double", 1))
        offs.append(getattr(cls, fname).offset)
    return fields, offs, ctypes.sizeof(cls)


def verify_solver_abis(phase3_dir: Path = PHASE3_DIR) -> dict[str, Any]:
    """Verify exact LP64 ctypes ABI layout against all three frozen C++ sources."""
    p3 = Path(phase3_dir)
    t_e0 = (p3 / PINNED_ANCHORS["E0_SOURCE_CPP"]["rel_path"]).read_text(encoding="utf-8")
    t_v2 = (p3 / PINNED_ANCHORS["PERM4A0_SOURCE_CPP"]["rel_path"]).read_text(encoding="utf-8")
    t_fv = (p3 / PINNED_ANCHORS["PERM4A1_SOURCE_CPP"]["rel_path"]).read_text(encoding="utf-8")

    checks: dict[str, bool] = {}
    sizes: dict[str, int] = {}

    specs = (
        ("E0_SimConfig", t_e0, "SimConfig", SimConfigE0, LEGACY_SIMCONFIG_FIELDS, 728),
        ("E0_SimDiagnostics", t_e0, "SimDiagnostics", SimDiagnosticsE0, LEGACY_SIMDIAG_FIELDS, 104),
        ("V2_SimConfig", t_v2, "SimConfig", SimConfigV2, V2_SIMCONFIG_FIELDS, 736),
        ("V2_SimDiagnostics", t_v2, "SimDiagnostics", SimDiagnosticsV2, V2_SIMDIAG_FIELDS, 128),
        ("FV_SimConfig", t_fv, "SimConfig", SimConfigV2, V2_SIMCONFIG_FIELDS, 736),
        ("FV_FVConfig", t_fv, "FVConfig", FVConfig, FVCONFIG_FIELDS, 40),
        ("FV_SimDiagnostics", t_fv, "SimDiagnostics", SimDiagnosticsV2, V2_SIMDIAG_FIELDS, 128),
        ("FV_FVDiagnostics", t_fv, "FVDiagnostics", FVDiagnostics, FVDIAG_FIELDS, 96),
    )
    for label, txt, sname, cls, flist, exp_sz in specs:
        cpp_f = _parse_cpp_struct(txt, sname)
        cpp_o, cpp_sz = _c_layout(cpp_f)
        py_f, py_o, py_sz = _py_struct_desc(cls, flist)
        ok = (cpp_f == py_f) and (cpp_o == py_o) and (cpp_sz == py_sz == exp_sz)
        checks[label] = ok
        sizes[label] = py_sz

    # Verify zero_dirichlet_rim guard invariant at L3088 & L3164 in space_lem_v2_fv.cpp
    fv_lines = t_fv.splitlines()
    rim_guard_ok = (
        "zero_dirichlet_rim = (cfg.bc_mode == 0 && cfg.z0 == 0.0 && cfg.sx == 0.0 && cfg.sy == 0.0);" in fv_lines[3087]
        and "zero_dirichlet_rim = (cfg.bc_mode == 0 && cfg.z0 == 0.0 && cfg.sx == 0.0 && cfg.sy == 0.0);" in fv_lines[3163]
    )
    checks["FV_L3088_L3164_zero_dirichlet_rim_guard"] = rim_guard_ok
    return {"pass": all(checks.values()), "checks": checks, "sizes_bytes": sizes}


# ---------------------------------------------------------------------------
# Out-of-Tree C++17 + OpenMP Builder (Builds into v10_7_cp117c_r2.../build/)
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
    raise GuardError("No C++17 compiler found (tried $CXX, clang++, g++, c++)")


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
        raise GuardError("OpenMP runtime (libomp) not found; set LIBOMP_INCLUDE and LIBOMP_LIB")
    return inc_dir, lib_dir


def _build_compile_command(src_cpp: Path, out_lib: Path) -> list[str]:
    """Exact frozen compiler flags from build_space_lem_v2.py & build_space_lem_v2_fv.py."""
    cxx = _default_compiler()
    cmd = [
        cxx,
        "-O3",
        "-std=c++17",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-fno-math-errno",
        "-fno-fast-math",
        "-shared",
        "-fPIC",
    ]
    if platform.system() == "Darwin":
        inc_dir, lib_dir = _find_libomp()
        cmd.extend([
            "-Xpreprocessor",
            "-fopenmp",
            f"-I{inc_dir}",
            f"-L{lib_dir}",
            "-lomp",
            f"-Wl,-rpath,{lib_dir}",
        ])
    else:
        cmd.append("-fopenmp")
    cmd.extend([str(src_cpp), "-o", str(out_lib)])
    return cmd


def _compile_out_of_tree(
    src_cpp: Path,
    expected_src_sha256: str,
    stem_prefix: str,
    build_dir: Path,
    force_rebuild: bool = False,
) -> dict[str, Any]:
    src_cpp = Path(src_cpp).resolve()
    if not src_cpp.is_file() or src_cpp.is_symlink():
        raise GuardError(f"Missing C++ source: {src_cpp}")
    actual_sha = sha256_file(src_cpp)
    if actual_sha != expected_src_sha256:
        raise GuardError(
            f"C++ source SHA-256 mismatch before compile for {src_cpp.name}: "
            f"{actual_sha} != {expected_src_sha256}"
        )
    build_root = Path(build_dir).resolve()
    if src_cpp.parent in (build_root, *build_root.parents):
        raise GuardError(f"Refusing in-tree build inside upstream solver package: {build_root}")
    build_root.mkdir(parents=True, exist_ok=True)
    lib_path = build_root / f"{stem_prefix}_{actual_sha[:12]}{_lib_suffix()}"
    cmd = _build_compile_command(src_cpp, lib_path)

    rebuilt = False
    if force_rebuild or not lib_path.is_file():
        tmp_out = build_root / f".tmp_{stem_prefix}_{actual_sha[:12]}_{os.getpid()}{_lib_suffix()}"
        tmp_cmd = _build_compile_command(src_cpp, tmp_out)
        proc = subprocess.run(tmp_cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            if tmp_out.exists():
                tmp_out.unlink()
            raise GuardError(
                f"Compilation failed for {src_cpp.name} (rc={proc.returncode}):\n"
                f"STDERR:\n{proc.stderr}\nSTDOUT:\n{proc.stdout}"
            )
        if proc.stderr.strip() or proc.stdout.strip():
            if tmp_out.exists():
                tmp_out.unlink()
            raise GuardError(
                f"Compiler emitted non-empty diagnostics for {src_cpp.name}:\n"
                f"STDERR:\n{proc.stderr}\nSTDOUT:\n{proc.stdout}"
            )
        os.chmod(tmp_out, 0o755)
        os.replace(tmp_out, lib_path)
        rebuilt = True

    return {
        "src_name": src_cpp.name,
        "src_sha256": actual_sha,
        "dylib_path": str(lib_path),
        "dylib_name": lib_path.name,
        "dylib_bytes": lib_path.stat().st_size,
        "dylib_sha256": sha256_file(lib_path),
        "flags": cmd[1:-3],
        "rebuilt": rebuilt,
    }


def ensure_cp117c_dylibs(
    force_rebuild: bool = False,
    build_dir: Path = BUILD_DIR,
    phase3_dir: Path = PHASE3_DIR,
) -> dict[str, dict[str, Any]]:
    """Verify source & builder SHAs, verify read-only E0_LOCKED, and compile v2 & v2_fv out-of-tree."""
    p3 = Path(phase3_dir)
    for k in ("E0_LOCKED_DYLIB", "PERM4A0_BUILDER_PY", "PERM4A1_BUILDER_PY"):
        pin = PINNED_ANCHORS[k]
        fp = p3 / pin["rel_path"]
        if not fp.is_file() or sha256_file(fp) != pin["sha256"] or fp.stat().st_size != pin["bytes"]:
            raise GuardError(f"Frozen pin check failed for {k}")

    e0_path = (p3 / PINNED_ANCHORS["E0_LOCKED_DYLIB"]["rel_path"]).resolve()
    e0_info = {
        "src_name": "space_lem.cpp",
        "src_sha256": PINNED_ANCHORS["E0_SOURCE_CPP"]["sha256"],
        "dylib_path": str(e0_path),
        "dylib_name": e0_path.name,
        "dylib_bytes": e0_path.stat().st_size,
        "dylib_sha256": PINNED_ANCHORS["E0_LOCKED_DYLIB"]["sha256"],
        "readonly_frozen": True,
        "rebuilt": False,
    }

    v2_info = _compile_out_of_tree(
        p3 / PINNED_ANCHORS["PERM4A0_SOURCE_CPP"]["rel_path"],
        PINNED_ANCHORS["PERM4A0_SOURCE_CPP"]["sha256"],
        "libspace_lem_v2",
        build_dir=build_dir,
        force_rebuild=force_rebuild,
    )
    fv_info = _compile_out_of_tree(
        p3 / PINNED_ANCHORS["PERM4A1_SOURCE_CPP"]["rel_path"],
        PINNED_ANCHORS["PERM4A1_SOURCE_CPP"]["sha256"],
        "libspace_lem_v2_fv",
        build_dir=build_dir,
        force_rebuild=force_rebuild,
    )
    return {
        "E0_LOCKED": e0_info,
        "PERM_4A0": v2_info,
        "PERM_4A1": fv_info,
    }


# ---------------------------------------------------------------------------
# Deterministic Track 2 Pink-Noise Initial Conditions (0.00% Target Leakage)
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
            raise GuardError(f"Pink-noise 240x240 SHA/mode mismatch for {seed_id}")
    return z, {"sha256": sh, "n_modes": n_modes, "seed_uint32": seed_u32}


# ---------------------------------------------------------------------------
# Solver Config Constructors (CP117A_R2 §3.3 & §4.2 Exact Anchors)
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
    fv_mesh_seed: int = TRACK1_DEFAULT_MESH_SEED,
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


def build_track1_cfg(
    site_entry: Mapping[str, Any],
    param_regime: str,
    *,
    n_steps_override: int | None = None,
    duration_yr_override: float | None = None,
) -> dict[str, Any]:
    """Build exact CP117A_R2 §4.2 Track 1 (B9-DEM-RECON) SimConfigV2 dict."""
    sid = str(site_entry["site_id"])
    enforce_regime_firewall(sid, param_regime, uniform_rock_scoreboard=True)
    ny, nx = (int(site_entry["grid_shape_ny_nx"][0]), int(site_entry["grid_shape_ny_nx"][1]))
    z_out = float(site_entry["z_outlet_m"])
    z0_pin = z_out if abs(z_out) > 1e-12 else 1.0  # Disables space_lem_v2_fv.cpp zero_dirichlet_rim

    cfg = _zero_v2_cfg()
    cfg.update({
        "nx": nx,
        "ny": ny,
        "dx": DX_M,
        "dy": DY_M,
        "outlet_mask": 15,
        "bc_mode": 0,
        "routing_mode": 2,
        "mfd_p": 2.0,
        "z0": z0_pin,
        "H0": 0.0,
        "runoff_r": 1.0,
        "m_exp": 0.50,
        "V_settle": 1.00,
        "H_star": 0.50,
        "phi": 0.30,
        "F_f": 0.20,
        "A_crit": 0.0,
        "omega_crit": 0.0,
        "space_gs_iters": 6,
        "S_crit": 1.25,
        "alpha_crit": 0.92,
        "diff_2d_iso": 1,
        "mech_id": 5,
        "record_stride": 0,
        "lith_mode": 0,
        "lith_K_ratio": 1.0,
        "S_cliff": 1.55,
        "cliff_D_gamma": 0.25,
        "joint_amp": 0.0,
        "strang_split": 1,
        "omp_threads": 1,
    })

    reg = param_regime.upper()
    if reg == "REGIME-G":
        cfg.update({
            "uniform_U": 3.0e-4,
            "K_r": 1.0e-5,
            "K_s": 1.0e-5,
            "D_hill": 0.025,
            "duration_yr": 150000.0,
            "n_steps": 300,
        })
    elif reg == "REGIME-P":
        pr = site_entry["prelocked_priors"]
        cfg.update({
            "uniform_U": float(pr["U_lit_mm_yr"]) * 1.0e-3,
            "K_r": float(pr["T1_K_r"]),
            "K_s": float(pr["T1_K_s"]),
            "D_hill": float(pr["T1_D_hill"]),
            "S_crit": float(pr["T1_S_crit"]),
            "omega_crit": float(pr["T1_omega_crit"]),
            "duration_yr": float(pr["T1_T_kyr"]) * 1.0e3,
            "n_steps": int(pr["T1_n_steps"]),
        })
    else:
        raise GuardError(f"Unsupported Track 1 param_regime: {param_regime!r}")

    if n_steps_override is not None:
        cfg["n_steps"] = int(n_steps_override)
    if duration_yr_override is not None:
        cfg["duration_yr"] = float(duration_yr_override)
    return cfg


def build_track2_cfg(
    site_entry: Mapping[str, Any] | None,
    param_regime: str,
    *,
    n_steps_override: int | None = None,
    duration_yr_override: float | None = None,
) -> dict[str, Any]:
    """Build exact CP117A_R2 §4.2 Track 2 (B9-NEARFLAT) SimConfigV2 dict (240x240, z0=0.0)."""
    reg = param_regime.upper()
    if site_entry is not None:
        enforce_regime_firewall(str(site_entry["site_id"]), reg, uniform_rock_scoreboard=True)

    cfg = _zero_v2_cfg()
    cfg.update({
        "nx": 240,
        "ny": 240,
        "dx": DX_M,
        "dy": DY_M,
        "outlet_mask": 15,
        "bc_mode": 0,
        "routing_mode": 2,
        "mfd_p": 2.0,
        "z0": 0.0,
        "H0": 0.0,
        "runoff_r": 1.0,
        "m_exp": 0.43,
        "V_settle": 0.85,
        "H_star": 0.50,
        "phi": 0.30,
        "F_f": 0.20,
        "A_crit": 0.0,
        "omega_crit": 0.0,
        "space_gs_iters": 6,
        "alpha_crit": 0.92,
        "diff_2d_iso": 1,
        "mech_id": 5,
        "record_stride": 0,
        "lith_mode": 0,
        "lith_K_ratio": 1.0,
        "S_cliff": 1.55,
        "cliff_D_gamma": 0.25,
        "joint_amp": 0.0,
        "strang_split": 1,
        "omp_threads": 1,
    })

    if reg == "REGIME-G":
        cfg.update({
            "uniform_U": 3.0e-4,
            "K_r": 2.25e-5,
            "K_s": 4.05e-5,
            "D_hill": 0.0130,
            "S_crit": 0.89,
            "duration_yr": 4.0e6,
            "n_steps": 8000,
        })
    elif reg == "T-RATE-INV":
        cfg.update({
            "uniform_U": 6.0e-4,
            "K_r": 4.50e-5,
            "K_s": 8.10e-5,
            "D_hill": 0.0260,
            "S_crit": 0.89,
            "duration_yr": 2.0e6,
            "n_steps": 8000,
        })
    elif reg == "REGIME-P":
        if site_entry is None:
            raise GuardError("site_entry is required for Track 2 REGIME-P")
        pr = site_entry["prelocked_priors"]
        cfg.update({
            "uniform_U": float(pr["U_lit_mm_yr"]) * 1.0e-3,
            "K_r": float(pr["T2_K_r"]),
            "K_s": float(pr["T2_K_s"]),
            "D_hill": float(pr["T2_D_hill"]),
            "S_crit": float(pr["T2_S_crit"]),
            "duration_yr": float(pr["T2_T_Myr"]) * 1.0e6,
            "n_steps": int(pr["T2_n_steps"]),
        })
    else:
        raise GuardError(f"Unsupported Track 2 param_regime: {param_regime!r}")

    if n_steps_override is not None:
        cfg["n_steps"] = int(n_steps_override)
    if duration_yr_override is not None:
        cfg["duration_yr"] = float(duration_yr_override)
    return cfg


def compute_ring_err_m(eta: np.ndarray, ref_ic: np.ndarray) -> float:
    """Exact max abs elevation residual on the 2*(nx+ny)-4 outer 1-pixel Dirichlet ring."""
    top = np.max(np.abs(eta[0, :] - ref_ic[0, :]))
    bot = np.max(np.abs(eta[-1, :] - ref_ic[-1, :]))
    lft = np.max(np.abs(eta[:, 0] - ref_ic[:, 0]))
    rgt = np.max(np.abs(eta[:, -1] - ref_ic[:, -1]))
    return float(max(top, bot, lft, rgt))


# ---------------------------------------------------------------------------
# Isolated Spawned Child Solver Execution (Sole ctypes.CDLL Sites)
# ---------------------------------------------------------------------------
def _fill_struct(cls: type[ctypes.Structure], fields: Sequence[tuple[str, Any]], values: Mapping[str, Any]) -> Any:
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


def _child_run_e0(
    conn: Any,
    dylib_path: str,
    dylib_sha: str,
    cfg_values: dict[str, Any],
    init_R: np.ndarray,
    init_H: np.ndarray | None,
) -> None:
    msg: dict[str, Any] = {}
    try:
        os.environ["OMP_NUM_THREADS"] = "1"
        t0 = time.perf_counter()
        if sha256_file(dylib_path) != dylib_sha:
            raise GuardError("E0_LOCKED dylib SHA-256 mismatch in child")
        lib = ctypes.CDLL(dylib_path)
        fn = lib.run_space_lem
        dp = ctypes.POINTER(ctypes.c_double)
        fn.argtypes = [ctypes.POINTER(SimConfigE0)] + [dp] * 10 + [_I, ctypes.POINTER(SimDiagnosticsE0)]
        fn.restype = _I

        cfg = _fill_struct(SimConfigE0, LEGACY_SIMCONFIG_FIELDS, cfg_values)
        ny, nx = int(cfg_values["ny"]), int(cfg_values["nx"])
        N = ny * nx
        R0c = np.ascontiguousarray(init_R, dtype=np.float64).ravel()
        if R0c.size != N:
            raise GuardError("init_R size mismatch in E0_LOCKED child")
        null = dp()
        if init_H is not None:
            H0c = np.ascontiguousarray(init_H, dtype=np.float64).ravel()
            if H0c.size != N:
                raise GuardError("init_H size mismatch in E0_LOCKED child")
            h0_ptr = H0c.ctypes.data_as(dp)
        else:
            H0c = None
            h0_ptr = null

        out_eta = np.empty(N, dtype=np.float64)
        out_R = np.empty(N, dtype=np.float64)
        out_H = np.empty(N, dtype=np.float64)
        diag = SimDiagnosticsE0()

        t1 = time.perf_counter()
        rc = fn(
            ctypes.byref(cfg), null, R0c.ctypes.data_as(dp), h0_ptr,
            out_eta.ctypes.data_as(dp), out_R.ctypes.data_as(dp), out_H.ctypes.data_as(dp),
            null, null, null, null, ctypes.c_int32(0), ctypes.byref(diag),
        )
        t2 = time.perf_counter()
        eta2d = out_eta.reshape(ny, nx)
        R2d = out_R.reshape(ny, nx)
        H2d = out_H.reshape(ny, nx)
        msg = {
            "solver": "E0_LOCKED",
            "rc": int(rc),
            "diag": {
                f[0]: (int(getattr(diag, f[0])) if f[1] is _I else finite_or_none(getattr(diag, f[0])))
                for f in LEGACY_SIMDIAG_FIELDS
            },
            "fv_diag": None,
            "eta": eta2d,
            "R": R2d,
            "H": H2d,
            "ring_err_m": compute_ring_err_m(eta2d, R0c.reshape(ny, nx)),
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


def _child_run_v2(
    conn: Any,
    dylib_path: str,
    dylib_sha: str,
    cfg_values: dict[str, Any],
    init_R: np.ndarray,
    init_H: np.ndarray | None,
) -> None:
    msg: dict[str, Any] = {}
    try:
        os.environ["OMP_NUM_THREADS"] = str(max(1, int(cfg_values.get("omp_threads", 1))))
        os.environ["KMP_BLOCKTIME"] = "1"
        t0 = time.perf_counter()
        if sha256_file(dylib_path) != dylib_sha:
            raise GuardError("PERM_4A0 dylib SHA-256 mismatch in child")
        lib = ctypes.CDLL(dylib_path)

        ip = ctypes.POINTER(_I)
        dp = ctypes.POINTER(ctypes.c_double)
        abi_fn = lib.space_lem_v2_abi_info
        abi_fn.argtypes = [ip, ip, ip]
        abi_fn.restype = None
        cs, ds, oe = _I(), _I(), _I()
        abi_fn(ctypes.byref(cs), ctypes.byref(ds), ctypes.byref(oe))
        if (cs.value, ds.value, oe.value) != (ctypes.sizeof(SimConfigV2), ctypes.sizeof(SimDiagnosticsV2), 1):
            raise GuardError(f"PERM_4A0 runtime ABI check failed: {(cs.value, ds.value, oe.value)}")

        fn = lib.run_space_lem
        fn.argtypes = [ctypes.POINTER(SimConfigV2)] + [dp] * 10 + [_I, ctypes.POINTER(SimDiagnosticsV2)]
        fn.restype = _I

        cfg = _fill_struct(SimConfigV2, V2_SIMCONFIG_FIELDS, cfg_values)
        ny, nx = int(cfg_values["ny"]), int(cfg_values["nx"])
        N = ny * nx
        R0c = np.ascontiguousarray(init_R, dtype=np.float64).ravel()
        if R0c.size != N:
            raise GuardError("init_R size mismatch in PERM_4A0 child")
        null = dp()
        if init_H is not None:
            H0c = np.ascontiguousarray(init_H, dtype=np.float64).ravel()
            if H0c.size != N:
                raise GuardError("init_H size mismatch in PERM_4A0 child")
            h0_ptr = H0c.ctypes.data_as(dp)
        else:
            H0c = None
            h0_ptr = null

        out_eta = np.empty(N, dtype=np.float64)
        out_R = np.empty(N, dtype=np.float64)
        out_H = np.empty(N, dtype=np.float64)
        diag = SimDiagnosticsV2()

        t1 = time.perf_counter()
        rc = fn(
            ctypes.byref(cfg), null, R0c.ctypes.data_as(dp), h0_ptr,
            out_eta.ctypes.data_as(dp), out_R.ctypes.data_as(dp), out_H.ctypes.data_as(dp),
            null, null, null, null, ctypes.c_int32(0), ctypes.byref(diag),
        )
        t2 = time.perf_counter()
        eta2d = out_eta.reshape(ny, nx)
        R2d = out_R.reshape(ny, nx)
        H2d = out_H.reshape(ny, nx)
        msg = {
            "solver": "PERM_4A0",
            "rc": int(rc),
            "diag": {
                f[0]: (int(getattr(diag, f[0])) if f[1] is _I else finite_or_none(getattr(diag, f[0])))
                for f in V2_SIMDIAG_FIELDS
            },
            "fv_diag": None,
            "eta": eta2d,
            "R": R2d,
            "H": H2d,
            "ring_err_m": compute_ring_err_m(eta2d, R0c.reshape(ny, nx)),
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


def _child_run_fv(
    conn: Any,
    dylib_path: str,
    dylib_sha: str,
    cfg_values: dict[str, Any],
    fv_values: dict[str, Any],
    init_R: np.ndarray,
    init_H: np.ndarray | None,
    compute_init_proj_rms: bool,
) -> None:
    msg: dict[str, Any] = {}
    try:
        os.environ["OMP_NUM_THREADS"] = str(max(1, int(fv_values.get("fv_n_threads", 1))))
        os.environ["KMP_BLOCKTIME"] = "1"
        t0 = time.perf_counter()
        if sha256_file(dylib_path) != dylib_sha:
            raise GuardError("PERM_4A1 FV dylib SHA-256 mismatch in child")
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
            raise GuardError("PERM_4A1 runtime ABI check failed in child")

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
            raise GuardError("init_R size mismatch in PERM_4A1 child")
        null = dp()
        if init_H is not None:
            H0c = np.ascontiguousarray(init_H, dtype=np.float64).ravel()
            if H0c.size != N:
                raise GuardError("init_H size mismatch in PERM_4A1 child")
            h0_ptr = H0c.ctypes.data_as(dp)
        else:
            H0c = None
            h0_ptr = null

        out_eta = np.empty(N, dtype=np.float64)
        out_R = np.empty(N, dtype=np.float64)
        out_H = np.empty(N, dtype=np.float64)
        diag = SimDiagnosticsV2()
        fdiag = FVDiagnostics()
        out_n_nodes = _I()

        t1 = time.perf_counter()
        rc = fn(
            ctypes.byref(cfg), ctypes.byref(fv_cfg),
            R0c.ctypes.data_as(dp), h0_ptr,
            out_eta.ctypes.data_as(dp), out_R.ctypes.data_as(dp), out_H.ctypes.data_as(dp),
            null, null, null, null,
            ctypes.c_int32(0), ctypes.c_int32(0), ctypes.byref(out_n_nodes),
            null, null, null, null, null, null, null,
            ctypes.byref(diag), ctypes.byref(fdiag),
        )
        t2 = time.perf_counter()

        init_proj_rms_roi_m: float | None = None
        init_proj_grid: np.ndarray | None = None
        if compute_init_proj_rms and int(rc) == 0:
            pfn = lib.fv_project_init_grid
            pfn.argtypes = [ctypes.POINTER(SimConfigV2), ctypes.POINTER(FVConfig), dp, dp]
            pfn.restype = _I
            r0_proj = np.empty(N, dtype=np.float64)
            rcp = pfn(ctypes.byref(cfg), ctypes.byref(fv_cfg), R0c.ctypes.data_as(dp), r0_proj.ctypes.data_as(dp))
            if rcp != 0:
                raise GuardError(f"fv_project_init_grid failed rc={int(rcp)}")
            init_proj_rms_roi_m = float(np.sqrt(np.mean((r0_proj - R0c) ** 2)))
            init_proj_grid = r0_proj.reshape(ny, nx)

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
            "fv_ring_err_m": ring_err,
            "fv_init_proj_rms_m": init_proj_rms_roi_m,
            "fv_init_proj_grid": init_proj_grid,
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


def _spawn_and_collect(target: Any, args: tuple[Any, ...], timeout_s: float) -> dict[str, Any]:
    ctx = multiprocessing.get_context("spawn")
    rconn, wconn = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=target, args=(wconn, *args))
    t0 = time.perf_counter()
    proc.start()
    wconn.close()
    msg: dict[str, Any] | None = None
    if rconn.poll(timeout_s):
        try:
            msg = rconn.recv()
        except EOFError:
            msg = {"error": "child exited without payload"}
    wall = time.perf_counter() - t0
    if msg is None:
        proc.terminate()
        proc.join(10)
        if proc.is_alive():
            proc.kill()
            proc.join(5)
        return {"ok": False, "timeout": True, "error": "per-call wall cap exceeded", "wall_s": wall}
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


def run_e0_locked(
    cfg_values: Mapping[str, Any],
    init_R: np.ndarray,
    init_H: np.ndarray | None = None,
    *,
    dylib_info: Mapping[str, Any] | None = None,
    timeout_s: float = 2400.0,
) -> dict[str, Any]:
    """Run read-only frozen E0_LOCKED (8196430a...) in an isolated spawned child."""
    info = dict(dylib_info) if dylib_info is not None else ensure_cp117c_dylibs()["E0_LOCKED"]
    return _spawn_and_collect(
        _child_run_e0,
        (str(info["dylib_path"]), str(info["dylib_sha256"]), dict(cfg_values), init_R, init_H),
        timeout_s=float(timeout_s),
    )


def run_perm4a0(
    cfg_values: Mapping[str, Any],
    init_R: np.ndarray,
    init_H: np.ndarray | None = None,
    *,
    dylib_info: Mapping[str, Any] | None = None,
    timeout_s: float = 2400.0,
) -> dict[str, Any]:
    """Run out-of-tree PERM_4A-0 (space_lem_v2.cpp 518cc8f7..., Strang=1, omp=1) in a spawned child."""
    info = dict(dylib_info) if dylib_info is not None else ensure_cp117c_dylibs()["PERM_4A0"]
    cfg = dict(cfg_values)
    cfg.setdefault("strang_split", 1)
    cfg.setdefault("omp_threads", 1)
    return _spawn_and_collect(
        _child_run_v2,
        (str(info["dylib_path"]), str(info["dylib_sha256"]), cfg, init_R, init_H),
        timeout_s=float(timeout_s),
    )


def run_perm4a1_fv(
    cfg_values: Mapping[str, Any],
    fv_values: Mapping[str, Any],
    init_R: np.ndarray,
    init_H: np.ndarray | None = None,
    *,
    compute_init_proj_rms: bool = False,
    dylib_info: Mapping[str, Any] | None = None,
    timeout_s: float = 2400.0,
) -> dict[str, Any]:
    """Run out-of-tree PERM_4A-1 Voronoi FV (space_lem_v2_fv.cpp 0d27d92c...) in a spawned child."""
    info = dict(dylib_info) if dylib_info is not None else ensure_cp117c_dylibs()["PERM_4A1"]
    cfg = dict(cfg_values)
    cfg.setdefault("strang_split", 1)
    cfg.setdefault("omp_threads", 1)
    fv = dict(fv_values)
    fv.setdefault("fv_strang_split", 1)
    fv.setdefault("fv_n_threads", 1)
    return _spawn_and_collect(
        _child_run_fv,
        (
            str(info["dylib_path"]),
            str(info["dylib_sha256"]),
            cfg,
            fv,
            init_R,
            init_H,
            bool(compute_init_proj_rms),
        ),
        timeout_s=float(timeout_s),
    )
