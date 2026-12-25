#!/usr/bin/env python3
"""
CP115-B R2 / ATT-115-B-R2 -> ATT-115-C: PERM_4A-0 Zero-Parameter FSAL Strang Splitting
+ Deterministic Diffusion-Only OpenMP Engine (`space_lem_v2.cpp`) Readiness & Runner.

SEPARATE PERM_4A-0 AUTHORIZATION (CP115A-R3-PERM4A0-1, Option 1:
PERM_4A-0 then PERM_4A-1 ONLY; anchored to CP115A_R3 46c55259... & R3 Review 141c6a66...)
— ISOLATED space_lem_v2.cpp (0 NEW PHYSICAL PARAMETERS; B1 OpenMP row_maxdz RACE-FREE FIX)
— IMMUTABLE space_lem.cpp (1239dfd5...), E0_LOCKED (8196430a...), att105d2 (955ff7d6...),
ALL PRIOR CP108-CP115A RECORDS & R1 (v10_5_cp115b_perm4a0_strang_omp/ + 4fc94c09...)
100% UNTOUCHED — SYNTHETIC NUMERICAL VERIFICATION ROWS STRICTLY SEPARATED FROM
COAST RANGE ELDER CREEK DEV_ONLY ROWS — ZERO RMSE/F1 COLUMNS.

Subcommands:
  readiness-check   Verify all 20 offline immutable pins, ABI (736 B / 128 B + row_maxdz),
                    -Wall -Wextra -Werror out-of-tree build, MECE 16-state router, guards,
                    privacy/denylist, SPEC/DESIGN parity, and absence of results/ (0 real calls).
  execute           Fail-closed bounded offline execution (27 calls, 0 retries) requiring
                    --require-review-sha256 and --require-manifest-sha256; refuses if
                    results/ already exists. Runs ALL solver calls BEFORE post-hoc load
                    of frozen att105d2 & certified terminal .npz baselines.
"""

from __future__ import annotations

import argparse
import ast
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import ctypes
import getpass
import hashlib
import heapq
import json
import math
import multiprocessing
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------------------
# Protocol identity, banners, authorization anchor & fail-closed constants
# ---------------------------------------------------------------------------
CHECKPOINT = "CP115-B"
PREREG_ATTEMPT = "ATT-115-B-R2"
EXEC_ATTEMPT = "ATT-115-C"
PERM_SCOPE = "PERM_4A-0"
PROTOCOL_ID = "PROTOCOL_PERM4A0_STRANG_OMP_V1_R2"
PUBLIC_SCOPE_ID = "CP115A-R3-PERM4A0-1"

BANNER = (
    "PERM_4A-0 (CP115-B R2 / ATT-115-B-R2->C) — 0-PARAMETER FSAL STRANG SPLITTING + "
    "DETERMINISTIC DIFFUSION-ONLY OPENMP (ISOLATED space_lem_v2.cpp, B1 row_maxdz FIX) — "
    "AUTHORIZED UNDER CP115A-R3-PERM4A0-1 (OPTION 1: 4A-0 -> 4A-1 ONLY) — "
    "E0_LOCKED (8196430a...), space_lem.cpp (1239dfd5...) & R1 (4fc94c09...) 100% UNTOUCHED — "
    "SYNTHETIC NUMERICAL VERIFICATION SEPARATED FROM COAST RANGE DEV_ONLY"
)

P3 = "inverse-pilot/terrain-fit-overnight/phase3_local_detail"
PKG_REL = P3 + "/v10_5_cp115b_r2_perm4a0_strang_omp"

SRC_V2_NAME = "space_lem_v2.cpp"
BUILDER_NAME = "build_space_lem_v2.py"
SPEC_NAME = "FROZEN_V105B_R2_CP115B_SPEC.json"
DESIGN_NAME = "V105B_R2_CP115B_DESIGN.md"
RUNNER_NAME = "run_v105b_r2_cp115b_perm4a0_strang_omp.py"
TESTS_NAME = "test_v105b_r2_cp115b_readiness.py"
MANIFEST_NAME = "cp115b_r2_readiness_manifest.json"
REVIEW_NAME = "V105B_R2_CP115B_INDEPENDENT_READINESS_REVIEW.md"

PACKAGE_FILES = [
    SRC_V2_NAME,
    BUILDER_NAME,
    SPEC_NAME,
    DESIGN_NAME,
    RUNNER_NAME,
    TESTS_NAME,
]

LEDGER_CSV_NAME = "cp115b_r2_perm4a0_ledger.csv"
FAILURES_CSV_NAME = "cp115b_r2_failures.csv"
SUMMARY_JSON_NAME = "cp115b_r2_run_summary.json"
COMPARISON_PNG_NAME = "cp115b_r2_t2p1_strang_vs_e0_vs_elder_creek.png"
SUMMARY_PNG_NAME = "cp115b_r2_perm4a0_numerical_and_speedup_summary.png"

CLEAR_VERDICT_LINE = "VERDICT: CLEAR_V105B_R2_CP115B_READY_FOR_LIMITED_RUN"
HOLD_VERDICT_LINE = "VERDICT: HOLD_V105B_R2_CP115B_READINESS"

PRIOR_VERDICT_LINES = (
    ("cp111b_clear", "VERDICT: CLEAR_V101B_CP111B_READY_FOR_LIMITED_RUN"),
    ("cp111b_hold", "VERDICT: HOLD_V101B_CP111B_READINESS"),
    ("cp111c_cert", "VERDICT: CERTIFIED_V101B_CP111C_OUTCOME"),
    ("cp112b_r2_clear", "VERDICT: CLEAR_V102B_R2_CP112B_READY_FOR_LIMITED_RUN"),
    ("cp112b_r2_hold", "VERDICT: HOLD_V102B_R2_CP112B_READINESS"),
    ("cp112c_r2_cert", "VERDICT: CERTIFIED_V102B_R2_CP112C_OUTCOME"),
    ("cp113b_clear", "VERDICT: CLEAR_V103B_CP113B_READY_FOR_LIMITED_RUN"),
    ("cp113b_hold", "VERDICT: HOLD_V103B_CP113B_READINESS"),
    ("cp113c_cert", "VERDICT: CERTIFIED_V103B_CP113C_OUTCOME"),
    ("cp114b_clear", "VERDICT: CLEAR_V104B_CP114B_READY_FOR_LIMITED_RUN"),
    ("cp114b_hold", "VERDICT: HOLD_V104B_CP114B_READINESS"),
    ("cp114c_cert", "VERDICT: CERTIFIED_V104B_CP114C_OUTCOME"),
    ("cp115a_r3_endorse", "VERDICT: ENDORSE_SEPARATE_PERM_SCOPE_PROPOSAL"),
    ("cp115a_r2_revise", "VERDICT: REVISE_SEPARATE_PERM_SCOPE_PROPOSAL"),
    ("cp115b_r1_clear", "VERDICT: CLEAR_V105B_CP115B_READY_FOR_LIMITED_RUN"),
    ("cp115b_r1_hold", "VERDICT: HOLD_V105B_CP115B_READINESS"),
)

# Constructed via concatenation so zero literal denylist tokens appear in package files.
DENYLIST_SUBSTRINGS = (
    "sea" + "led",
    "not" + "ch",
    "case" + "_f",
    "case" + "-f",
    "roun" + "d5",
    "roun" + "d_5",
    "40" + "m",
)
HEX64 = re.compile(r"^[0-9a-f]{64}$")
FORBIDDEN_KEY_RE = re.compile(r"(^|_)(rmse|f1|rmf1|channel_f1)(_|$)", re.IGNORECASE)

# ---------------------------------------------------------------------------
# Immutable Upstream Pins (Strictly READ-ONLY — verified before build/execute)
# ---------------------------------------------------------------------------
IMMUTABLE_UPSTREAM_PINS = {
    "e0_source_cpp": {
        "path": P3 + "/release_src/engine/space_lem.cpp",
        "sha256": "1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01",
        "bytes": 101718,
    },
    "e0_dylib": {
        "path": P3 + "/preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib",
        "sha256": "8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9",
        "bytes": 120872,
    },
    "obsH_npz": {
        "path": P3 + "/v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_obsH_25m_frozen.npz",
        "sha256": "955ff7d67ad5b6aeb0248ddb17b3e2b520f58060dc0bfe2260493a2899ca697f",
        "bytes": 1196841,
    },
    "cp115a_r3_proposal": {
        "path": P3 + "/v10_5_cp115a_feasibility_and_scope/CP115A_R3_SEPARATE_PERM_SCOPE_PROPOSAL.md",
        "sha256": "46c552599ae8168ab9973a68af855ad1ce9ed10eb40e716127bf7567dc850363",
        "bytes": 38821,
    },
    "cp115a_r3_review": {
        "path": P3 + "/v10_5_cp115a_feasibility_and_scope/CP115A_R3_INDEPENDENT_SCOPE_REVIEW.md",
        "sha256": "141c6a66dc263cc65d7a618d90c1f0b39429d33ff55974a3497b7336e32fda6b",
        "bytes": 20044,
    },
    "ref_npz_cp111_FS_P1": {
        "path": P3 + "/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm01_FS-P1_terminal_eta_H.npz",
        "sha256": "93bbdd4bc6e633602b614d300f479955b6282f53901860678dc69b605ab97e7f",
        "bytes": 976697,
    },
    "ref_npz_cp112_NC1_s1": {
        "path": P3 + "/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_arm01_NC-1_s1_terminal_eta_H.npz",
        "sha256": "5a1d7e9cf4cea0f2f2299a68506f06550e306e50e8583dedd4676be2a805d695",
        "bytes": 971667,
    },
    "ref_npz_cp113_T1_P1": {
        "path": P3 + "/v10_3_cp113b_real_nearflat_coast_range/results/cp113b_arm01_T1-P1_terminal_eta_H.npz",
        "sha256": "4385418d07fedaa45b7a682dcb22c365ea082f739dd4625123a0ba8fc59a8ba1",
        "bytes": 672386,
    },
    "ref_npz_cp114_T2_P1": {
        "path": P3 + "/v10_4_cp114b_real_nearflat_coast_range_v2/results/cp114b_arm01_T2-P1_terminal_eta_H.npz",
        "sha256": "4f731e20d8e853bbcb4850f90bac592feefdcb3eb81b9fd4aab50c1e3ec96432",
        "bytes": 1074866,
    },
    "ref_npz_cp114_T2_P1_DT": {
        "path": P3 + "/v10_4_cp114b_real_nearflat_coast_range_v2/results/cp114b_arm04_T2-P1-DT_terminal_eta_H.npz",
        "sha256": "b6ae3cbba57c623560eddb351613dfaa97d39cc2150e31b4a73339f0006d4c64",
        "bytes": 1084029,
    },
    "ref_npz_cp114_T2_ABL_J0": {
        "path": P3 + "/v10_4_cp114b_real_nearflat_coast_range_v2/results/cp114b_arm09_T2-ABL-J0_terminal_eta_H.npz",
        "sha256": "f1d09570143e908c3e0c00c2de2880bebcc4a11d147deffd68c9c9819ec98bc8",
        "bytes": 1090796,
    },
    "ref_summary_cp114": {
        "path": P3 + "/v10_4_cp114b_real_nearflat_coast_range_v2/results/cp114b_run_summary.json",
        "sha256": "7cf7fcf3db47fe7f920e720cc07508b6009492ab3bcfa361e0470651085fffd3",
        "bytes": 76387,
    },
    # All 8 immutable R1 sibling files (preserved 100% untouched!)
    "r1_space_lem_v2_cpp": {
        "path": P3 + "/v10_5_cp115b_perm4a0_strang_omp/space_lem_v2.cpp",
        "sha256": "b6d4b82718b546952c6bdf187aca6424a9840e2d8f32f7ac82629939f9d9a4b9",
        "bytes": 129111,
    },
    "r1_build_space_lem_v2_py": {
        "path": P3 + "/v10_5_cp115b_perm4a0_strang_omp/build_space_lem_v2.py",
        "sha256": "7954298dcc7a344351eb6ea65319ae588778f4a8e46bd60fe39251fc2f249d8c",
        "bytes": 5362,
    },
    "r1_spec_json": {
        "path": P3 + "/v10_5_cp115b_perm4a0_strang_omp/FROZEN_V105B_CP115B_SPEC.json",
        "sha256": "dab9917c68cb4fbb54a111d4f18a553976b864eb8aee3e6b54dfea7ff9190345",
        "bytes": 86351,
    },
    "r1_design_md": {
        "path": P3 + "/v10_5_cp115b_perm4a0_strang_omp/V105B_CP115B_DESIGN.md",
        "sha256": "7e95cd3fa9a0dc88a133ee67811cf59372142118c65845088322061e18dfb6f7",
        "bytes": 10397,
    },
    "r1_runner_py": {
        "path": P3 + "/v10_5_cp115b_perm4a0_strang_omp/run_v105b_cp115b_perm4a0_strang_omp.py",
        "sha256": "da7ad2045fca69f16f47f0155ef08e048e808b3e14103ed51bab69f8c4d39ac6",
        "bytes": 105418,
    },
    "r1_tests_py": {
        "path": P3 + "/v10_5_cp115b_perm4a0_strang_omp/test_v105b_cp115b_readiness.py",
        "sha256": "46562cd83aad524dc0908ebb1e5d93271fb2ce74a3cbf5b1dcb199367f2614a9",
        "bytes": 16801,
    },
    "r1_manifest_json": {
        "path": P3 + "/v10_5_cp115b_perm4a0_strang_omp/cp115b_readiness_manifest.json",
        "sha256": "8d68e0609741ee4d0f4079eb334d6520611fe4271ce59fa00eba88d60e39f565",
        "bytes": 5045,
    },
    "r1_independent_review_md": {
        "path": P3 + "/v10_5_cp115b_perm4a0_strang_omp/V105B_CP115B_INDEPENDENT_READINESS_REVIEW.md",
        "sha256": "4fc94c09b8bb8e72717e9b446a363a90fd7e992aaa53d3814144e15752fbb8e7",
        "bytes": 20525,
    },
}

# ---------------------------------------------------------------------------
# Frozen Real Coast Range Target Anchors (identical to CP113-B / CP114-B)
# ---------------------------------------------------------------------------
REAL_TARGET_ANCHORS = {
    "M_BASIN": {
        "n_cells": 27033,
        "area_km2": 16.895625,
        "z_min_m": 425.4188928222656,
        "z_max_m": 1289.576787109375,
        "relief_m": 864.1578942871092,
        "p95_minus_p05_m": 642.8890432421873,
        "HI": 0.4929862453938302,
        "s50": 0.5007162548515905,
        "s90": 0.7016662673576557,
        "n_gt_1p25": 0,
        "Dd_km_per_km2": 2.0065329791383935,
        "valley_2edt_med_m": 291.54759474226506,
        "k_sn_050_m": 123.18862442778467,
        "theta": 0.45638592066233685,
        "mask_sha256": "3838c5c1e7c7e649d28ac11138c0ccb3f4f28c69d3971cb3f5b4ad6c5531e9ad",
        "epistemic_label": "EXPOSED_DEV_ONLY_BENCHMARK",
    },
    "EC_NEIGHBORS_AB": {
        "n_cells": 17242,
        "area_km2": 10.77625,
        "z_min_m": 435.05041044921876,
        "z_max_m": 1133.0281470703126,
        "relief_m": 697.9777366210938,
        "p95_minus_p05_m": 461.2724786767577,
        "HI": 0.40640886578155877,
        "s50": 0.4016165335361908,
        "s90": 0.6019217491630028,
        "n_gt_1p25": 0,
        "Dd_km_per_km2": 1.9460616057291622,
        "valley_2edt_med_m": 300.0,
        "k_sn_050_m": 98.69609167470038,
        "theta": 0.6402561899595509,
        "mask_sha256": "1dc0d9ea5cac58db759bc7cb2e2bb5456477b71da4abdc65cb17405b8425e855",
        "epistemic_label": "UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY",
    },
}

# Certified CP114-C Lie-Trotter T2-P1 vs T2-P1-DT baselines (from cp114b_run_summary.json 7cf7fcf3...)
CERTIFIED_LT_T2_BASELINES = {
    "T2_P1_max_H_final_m": 1.7982219403042685,
    "T2_P1_DT_max_H_final_m": 1.2335234020871817,
    "LT_max_H_jump_m": 0.5646985382170868,
    "T2_P1_mean_H_final_m": 0.13008063603912934,
    "T2_P1_DT_mean_H_final_m": 0.11459420765152091,
    "T2_P1_H_ch_med_m": 0.940270,
    "T2_P1_DT_H_ch_med_m": 0.750830,
    "T2_P1_R_sub1_m": 598.9516973159441,
    "T2_P1_s50": 0.5286769728420021,
    "T2_P1_k_sn_050_m": 100.58638339817875,
    "T2_P1_p95_minus_p05_m": 389.01235969392803,
    "T2_P1_W1_slope_M_BASIN": 0.04926437924821498,
    "T2_P1_W1_slope_EC_AB": 0.09766366053534259,
    "T2_P1_E_grid_iso": 1.4013232364326493,
    "T2_P1_beta_2D": 4.312501357352472,
}

# ---------------------------------------------------------------------------
# Preregistered PERM_4A-0 Gate Thresholds (CP115A_R3 §2.2 — 46c55259...)
# ---------------------------------------------------------------------------
GATE_THRESHOLDS = {
    "P0_G1_legacy_max_abs_eta_m": 1.0e-13,
    "P0_G1_legacy_max_abs_H_m": 1.0e-13,
    "P0_G2_omp_max_abs_eta_m": 0.0,
    "P0_G2_omp_max_abs_H_m": 0.0,
    "P0_G2_diff_kernel_speedup_min": 2.5,
    "P0_G2_full_step_speedup_min": 1.15,
    "P0_G2_p4_concurrent_max_abs_eta_m": 0.0,
    "P0_G2_p4_concurrent_speedup_min": 2.0,
    "P0_G3_cum_rel_mass_residual_max": 1.0e-12,
    "P0_G3_step_rel_mass_residual_log_ref": 1.0e-10,
    "P0_G3_steep_cells_gt_Sc_max": 0,
    "P0_G3_smooth_Hpos_p_eff_min": 1.5,
    "P0_G3_max_H_jump_reduction_min": 1.5,
    "P0_G3_max_H_jump_max_m": CERTIFIED_LT_T2_BASELINES["LT_max_H_jump_m"] / 1.5,
    "P0_G3_core3_macro_drift_max": 0.025,
    "P0_G3_all6_macro_drift_max": 0.050,
    "P0_G3_snaps_expected": 401,
    "P0_G3_snap_parity_max_diff_m": 0.0,
}

CAPS = {
    "max_solver_calls": 27,
    "retries": 0,
    "per_call_wall_s": 1200.0,
    "total_wall_s": 5400.0,
    "results_storage_bytes": 104857600,  # 100 MiB
    "png_bytes_each": 4194304,           # 4 MiB
}

DX = 25.0
DY = 25.0
EMERGENT_MIN_AREA_KM2 = 2.0
EMERGENT_SUB1_RELIEF_MIN_KM2 = 3.0
PINK_SEED_TAG_S1 = "PROTOCOL_FLAT_STRATA_V1|SEED_1"
PINK_SEED_U32_S1 = 0x2243E60B
PINK_IC_SHAS_S1 = {
    120: ("fb844fd65182bde2f2224ef26075439f178587e2119ebe5a9f108ee5140227eb", 432),
    200: ("099d2f5c6e43f37e2b7033ce1a9c8381a9c826247260c80c4434c551ead73863", 1220),
    240: ("2d334e030bb4b332d2a2f12549a0a0759c63964db0e487848fde9caf2e7be7a6", 1748),
    320: ("a57ff8785c1f240af59b7b24eec3280cc393bd902da2458d77745be24a74a6e5", 3120),
}

# ---------------------------------------------------------------------------
# ABI-Safe V2 ctypes Structs (92-field 736 B SimConfig, 17-field 128 B SimDiagnostics)
# ---------------------------------------------------------------------------
_I, _D = ctypes.c_int32, ctypes.c_double
LEGACY_SIMCONFIG_FIELDS = [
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
V2_SIMCONFIG_FIELDS = LEGACY_SIMCONFIG_FIELDS + [
    ("strang_split", _I),
    ("omp_threads", _I),
]

LEGACY_SIMDIAG_FIELDS = [
    ("max_step_rel_mass_residual", _D), ("cumulative_rel_mass_residual", _D),
    ("total_tectonic_solid_m3", _D), ("total_sed_in_solid_m3", _D), ("total_rock_eroded_m3", _D),
    ("total_fines_lost_m3", _D), ("total_fluvial_out_m3", _D), ("total_hill_out_m3", _D),
    ("max_slope_final", _D), ("mean_H_final", _D), ("max_H_final", _D),
    ("snapshots_written", _I), ("total_diff_substeps", _I), ("ok", _I),
]
V2_SIMDIAG_FIELDS = LEGACY_SIMDIAG_FIELDS + [
    ("wall_diff_s", _D),
    ("wall_fluvial_s", _D),
    ("wall_total_s", _D),
]


class SimConfigV2(ctypes.Structure):
    _fields_ = V2_SIMCONFIG_FIELDS


class SimDiagnosticsV2(ctypes.Structure):
    _fields_ = V2_SIMDIAG_FIELDS


def _zero_v2_cfg() -> dict:
    cfg = {}
    for name, ft in V2_SIMCONFIG_FIELDS:
        if hasattr(ft, "_length_"):
            cfg[name] = [0 if ft._type_ is _I else 0.0 for _ in range(ft._length_)]
        else:
            cfg[name] = 0 if ft is _I else 0.0
    return cfg


def _make_cfg(**overrides) -> dict:
    cfg = _zero_v2_cfg()
    cfg.update(overrides)
    return cfg


# Exact 92-field baseline templates matching CP111, CP112, CP113, CP114
CFG_CP111_FS_P1 = _make_cfg(
    nx=200, ny=200, dx=25.0, dy=25.0, n_steps=4000, duration_yr=1.0e6,
    outlet_mask=15, bc_mode=0, routing_mode=2, mfd_p=2.0, runoff_r=1.0,
    K_r=1.2e-5, K_s=3.6e-5, m_exp=0.5, V_settle=0.5, H_star=0.5, phi=0.3, F_f=0.2,
    space_gs_iters=6, D_hill=0.04, S_crit=1.25, alpha_crit=0.92, diff_2d_iso=1,
    mech_id=6, facing=1.0, W_tot=400.0, x0_m=-2500.0, dip_deg=80.0, hinge_w=60.0,
    lambda_flex=1.0e9, L_roll=200.0, w_grab=100.0,
    lith_mode=1, lith_K_ratio=0.15, lith_z_mid=50.0, lith_thick=300.0, lith_trans_w=25.0,
    lith_x0_m=2500.0, lith2_z_offset=-200.0, lith2_thick=40.0, lith2_K_ratio=1.0,
    range_width_m=10000.0, range_east_w=80.0, range_asym=0.6, inflow_p_fan=[3.0, 3.0],
    mfd_p_chan=12.0, A_trans=50000.0, lith_log_blend=1, cliff_diff_enable=1,
    S_cliff=1.55, cliff_D_gamma=0.25, joint_lambda_m=220.0, joint_seed=101,
    strang_split=0, omp_threads=1,
)

CFG_CP112_NC1_S1 = _make_cfg(**{**CFG_CP111_FS_P1, "lith_mode": 0, "lith_K_ratio": 1.0})

CFG_CP113_T1_P1 = _make_cfg(
    nx=200, ny=200, dx=25.0, dy=25.0, n_steps=10000, duration_yr=2.5e6,
    outlet_mask=15, bc_mode=0, routing_mode=2, mfd_p=2.0, runoff_r=1.0,
    K_r=9.5e-6, K_s=2.85e-5, m_exp=0.5, V_settle=0.5, H_star=0.5, phi=0.3, F_f=0.2,
    space_gs_iters=6, D_hill=0.025, S_crit=1.25, alpha_crit=0.92, diff_2d_iso=1,
    mech_id=5, uniform_U=5.0e-4, record_stride=0, lith_mode=0, lith_K_ratio=1.0,
    S_cliff=1.55, cliff_D_gamma=0.25, strang_split=0, omp_threads=1,
)

CFG_CP114_T2_P1_BASE = _make_cfg(
    nx=240, ny=240, dx=25.0, dy=25.0, n_steps=8000, duration_yr=2.0e6,
    outlet_mask=15, bc_mode=0, routing_mode=2, mfd_p=2.0, runoff_r=1.0,
    K_r=4.5e-5, K_s=8.1e-5, m_exp=0.43, V_settle=0.85, H_star=0.5, phi=0.3, F_f=0.2,
    space_gs_iters=6, D_hill=0.026, S_crit=0.89, alpha_crit=0.92, diff_2d_iso=1,
    mech_id=5, uniform_U=6.0e-4, record_stride=0, lith_mode=0, lith_K_ratio=1.0,
    S_cliff=1.55, cliff_D_gamma=0.25, joint_amp=0.22, joint_angle_deg=27.0,
    joint_lambda_m=260.0, joint_seed=101, strang_split=0, omp_threads=1,
)

CFG_CP114_T2_ABL_J0 = _make_cfg(**{**CFG_CP114_T2_P1_BASE, "joint_amp": 0.0})

CFG_SMOOTH_VALLEY_BASE = _make_cfg(
    nx=32, ny=32, dx=25.0, dy=25.0, n_steps=3200, duration_yr=800000.0,
    outlet_mask=1, bc_mode=0, routing_mode=2, mfd_p=2.0, runoff_r=1.0,
    K_r=3.5e-5, K_s=6.3e-5, m_exp=0.43, V_settle=1.5, H_star=0.5, phi=0.3, F_f=0.2,
    space_gs_iters=6, D_hill=0.030, S_crit=0.89, alpha_crit=0.92, diff_2d_iso=1,
    mech_id=5, uniform_U=5.0e-4, record_stride=0, lith_mode=0, lith_K_ratio=1.0,
    S_cliff=1.55, cliff_D_gamma=0.25, strang_split=1, omp_threads=4,
)

# ---------------------------------------------------------------------------
# Complete 27-Call Preregistered PERM_4A-0 Suite Matrix (0 Retries)
# ---------------------------------------------------------------------------
SUITE_ARMS = [
    # Group 1: P0-G1 Legacy Regression Lock (5 certified points, P=4 concurrent, omp=1, strang=0)
    {"arm_num": 1, "arm_id": "P0-LEG-FS-P1", "group": "P0_G1_LEGACY", "row_domain": "LEGACY_REGRESSION_LOCK",
     "ic_kind": "pink_s1", "ref_npz_key": "ref_npz_cp111_FS_P1", "cfg": dict(CFG_CP111_FS_P1)},
    {"arm_num": 2, "arm_id": "P0-LEG-NC1", "group": "P0_G1_LEGACY", "row_domain": "LEGACY_REGRESSION_LOCK",
     "ic_kind": "pink_s1", "ref_npz_key": "ref_npz_cp112_NC1_s1", "cfg": dict(CFG_CP112_NC1_S1)},
    {"arm_num": 3, "arm_id": "P0-LEG-T1-P1", "group": "P0_G1_LEGACY", "row_domain": "LEGACY_REGRESSION_LOCK",
     "ic_kind": "pink_s1", "ref_npz_key": "ref_npz_cp113_T1_P1", "cfg": dict(CFG_CP113_T1_P1)},
    {"arm_num": 4, "arm_id": "P0-LEG-T2-P1", "group": "P0_G1_LEGACY", "row_domain": "LEGACY_REGRESSION_LOCK",
     "ic_kind": "pink_s1", "ref_npz_key": "ref_npz_cp114_T2_P1", "cfg": dict(CFG_CP114_T2_P1_BASE)},
    {"arm_num": 5, "arm_id": "P0-LEG-T2-J0", "group": "P0_G1_LEGACY", "row_domain": "LEGACY_REGRESSION_LOCK",
     "ic_kind": "pink_s1", "ref_npz_key": "ref_npz_cp114_T2_ABL_J0", "cfg": dict(CFG_CP114_T2_ABL_J0)},

    # Group 2A: P0-G2 240x240 Coast Range T2-P1 Strang OpenMP timing & 0.0 m determinism (sequential P=1!)
    {"arm_num": 6, "arm_id": "P0-OMP-240-1T", "group": "P0_G2_OMP_240", "row_domain": "COAST_RANGE_DEV_ONLY",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "strang_split": 1, "omp_threads": 1})},
    {"arm_num": 7, "arm_id": "P0-OMP-240-4T", "group": "P0_G2_OMP_240", "row_domain": "COAST_RANGE_DEV_ONLY",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "strang_split": 1, "omp_threads": 4})},
    {"arm_num": 8, "arm_id": "P0-OMP-240-8T", "group": "P0_G2_OMP_240", "row_domain": "COAST_RANGE_DEV_ONLY",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "strang_split": 1, "omp_threads": 8})},

    # Group 2B: P0-G2 320x320 Coast Range R_MID Strang OpenMP timing & 0.0 m determinism (sequential P=1!)
    {"arm_num": 9, "arm_id": "P0-OMP-320-1T", "group": "P0_G2_OMP_320", "row_domain": "COAST_RANGE_DEV_ONLY",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 320, "ny": 320, "n_steps": 2000, "duration_yr": 1.0e6, "strang_split": 1, "omp_threads": 1})},
    {"arm_num": 10, "arm_id": "P0-OMP-320-4T", "group": "P0_G2_OMP_320", "row_domain": "COAST_RANGE_DEV_ONLY",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 320, "ny": 320, "n_steps": 2000, "duration_yr": 1.0e6, "strang_split": 1, "omp_threads": 4})},
    {"arm_num": 11, "arm_id": "P0-OMP-320-8T", "group": "P0_G2_OMP_320", "row_domain": "COAST_RANGE_DEV_ONLY",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 320, "ny": 320, "n_steps": 2000, "duration_yr": 1.0e6, "strang_split": 1, "omp_threads": 8})},

    # Group 2C: P0-G2 Suite-Level P=4 Multi-Process Concurrency Determinism & Speedup (120x120 synthetic)
    {"arm_num": 12, "arm_id": "P0-P4-SEQ-A", "group": "P0_G2_P4_SEQ", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 120, "ny": 120, "n_steps": 400, "duration_yr": 100000.0, "K_r": 4.275e-5, "K_s": 7.695e-5, "strang_split": 1, "omp_threads": 1})},
    {"arm_num": 13, "arm_id": "P0-P4-SEQ-B", "group": "P0_G2_P4_SEQ", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 120, "ny": 120, "n_steps": 400, "duration_yr": 100000.0, "K_r": 4.500e-5, "K_s": 8.100e-5, "strang_split": 1, "omp_threads": 1})},
    {"arm_num": 14, "arm_id": "P0-P4-SEQ-C", "group": "P0_G2_P4_SEQ", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 120, "ny": 120, "n_steps": 400, "duration_yr": 100000.0, "K_r": 4.725e-5, "K_s": 8.505e-5, "strang_split": 1, "omp_threads": 1})},
    {"arm_num": 15, "arm_id": "P0-P4-SEQ-D", "group": "P0_G2_P4_SEQ", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 120, "ny": 120, "n_steps": 400, "duration_yr": 100000.0, "K_r": 4.950e-5, "K_s": 8.910e-5, "strang_split": 1, "omp_threads": 1})},
    {"arm_num": 16, "arm_id": "P0-P4-CONC-A", "group": "P0_G2_P4_CONC", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 120, "ny": 120, "n_steps": 400, "duration_yr": 100000.0, "K_r": 4.275e-5, "K_s": 7.695e-5, "strang_split": 1, "omp_threads": 1})},
    {"arm_num": 17, "arm_id": "P0-P4-CONC-B", "group": "P0_G2_P4_CONC", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 120, "ny": 120, "n_steps": 400, "duration_yr": 100000.0, "K_r": 4.500e-5, "K_s": 8.100e-5, "strang_split": 1, "omp_threads": 1})},
    {"arm_num": 18, "arm_id": "P0-P4-CONC-C", "group": "P0_G2_P4_CONC", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 120, "ny": 120, "n_steps": 400, "duration_yr": 100000.0, "K_r": 4.725e-5, "K_s": 8.505e-5, "strang_split": 1, "omp_threads": 1})},
    {"arm_num": 19, "arm_id": "P0-P4-CONC-D", "group": "P0_G2_P4_CONC", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "nx": 120, "ny": 120, "n_steps": 400, "duration_yr": 100000.0, "K_r": 4.950e-5, "K_s": 8.910e-5, "strang_split": 1, "omp_threads": 1})},

    # Group 3A: P0-G3 Controlled Smooth Interior H > 0 Convergence Triplet (32x32 synthetic — NOT FIELD ERROR!)
    {"arm_num": 20, "arm_id": "P0-CONV-LT-500", "group": "P0_G3_CONV_LT", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "smooth_valley", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_SMOOTH_VALLEY_BASE, "n_steps": 1600, "strang_split": 0, "omp_threads": 4})},
    {"arm_num": 21, "arm_id": "P0-CONV-LT-250", "group": "P0_G3_CONV_LT", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "smooth_valley", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_SMOOTH_VALLEY_BASE, "n_steps": 3200, "strang_split": 0, "omp_threads": 4})},
    {"arm_num": 22, "arm_id": "P0-CONV-LT-125", "group": "P0_G3_CONV_LT", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "smooth_valley", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_SMOOTH_VALLEY_BASE, "n_steps": 6400, "strang_split": 0, "omp_threads": 4})},
    {"arm_num": 23, "arm_id": "P0-CONV-STR-500", "group": "P0_G3_CONV_STR", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "smooth_valley", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_SMOOTH_VALLEY_BASE, "n_steps": 1600, "strang_split": 1, "omp_threads": 4})},
    {"arm_num": 24, "arm_id": "P0-CONV-STR-250", "group": "P0_G3_CONV_STR", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "smooth_valley", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_SMOOTH_VALLEY_BASE, "n_steps": 3200, "strang_split": 1, "omp_threads": 4})},
    {"arm_num": 25, "arm_id": "P0-CONV-STR-125", "group": "P0_G3_CONV_STR", "row_domain": "SYNTHETIC_NUMERICAL_VERIFICATION",
     "ic_kind": "smooth_valley", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_SMOOTH_VALLEY_BASE, "n_steps": 6400, "strang_split": 1, "omp_threads": 4})},

    # Group 3B: P0-G3 Coast Range T2-P1 401-Snap Parity + T2-P1-DT (dt=125 yr) FSAL Strang Convergence (DEV_ONLY)
    {"arm_num": 26, "arm_id": "P0-STR-T2-P1-SNAPS", "group": "P0_G3_COAST_RANGE", "row_domain": "COAST_RANGE_DEV_ONLY",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "record_stride": 20, "strang_split": 1, "omp_threads": 4})},
    {"arm_num": 27, "arm_id": "P0-STR-T2-P1-DT", "group": "P0_G3_COAST_RANGE", "row_domain": "COAST_RANGE_DEV_ONLY",
     "ic_kind": "pink_s1", "ref_npz_key": None,
     "cfg": _make_cfg(**{**CFG_CP114_T2_P1_BASE, "n_steps": 16000, "record_stride": 0, "strang_split": 1, "omp_threads": 4})},
]

MECE_STATE_KEYS = ("G0_BUILD_ABI", "P0_G1", "P0_G2", "P0_G3")
MECE_BRANCHES = (
    "ABORT_BUILD_ABI_OR_NUMERIC_INVALIDITY",
    "V1_PERM4A0_STRANG_OMP_PASS",
    "V2_PARTIAL_STRANG_OR_OMP_DEFICIT",
    "V3_LEGACY_REGRESSION_OR_FULL_FAIL",
)

# Separate CP115-B ledger schema (strictly ZERO rmse/f1 columns; explicit row_domain separation!)
LEDGER_CSV_COLS = [
    "arm_num", "arm_id", "group", "row_domain", "checkpoint", "attempt", "perm_scope",
    "nx", "ny", "n_steps", "duration_yr", "dt_yr", "record_stride",
    "strang_split", "omp_threads", "rc", "diag_ok", "finite_ok",
    "cum_rel_mass_residual", "max_step_rel_mass_residual",
    "total_diff_substeps", "n_4nb_gt_Sc", "max_slope_final",
    "mean_H_final_m", "max_H_final_m", "H_ch_med_m",
    "snapshots_written",
    "snap_step0_eta_diff_m", "snap_step0_H_diff_m",
    "snap_terminal_eta_diff_m", "snap_terminal_H_diff_m",
    "wall_diff_s", "wall_fluvial_s", "wall_total_s", "child_wall_s", "f_diff",
    "max_abs_eta_vs_ref_m", "max_abs_H_vs_ref_m",
    "R_sub1_m", "p95_minus_p05_m", "HI", "s50", "s90", "Dd_km_per_km2", "k_sn_050_m",
    "W1_slope_vs_M_BASIN", "W1_slope_vs_EC_AB", "E_grid_iso", "psd_beta_2d_200_1000",
    "suite_verdict", "suite_branch",
]
FAIL_COLS = ["arm_num", "arm_id", "stage", "reason", "detail"]


# ---------------------------------------------------------------------------
# Helpers: strict JSON, hashing, hygiene, ABI verification
# ---------------------------------------------------------------------------
class GuardError(RuntimeError):
    pass


def sha256_file(path: Path | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def default_pkg_dir() -> Path:
    return Path(__file__).resolve().parent


def default_repo_root() -> Path:
    p = default_pkg_dir()
    for anc in p.parents:
        if (anc / P3).is_dir():
            return anc
    raise GuardError("Could not locate workspace root above package directory")


def check_denylist(text: str) -> None:
    low = str(text).lower()
    for bad in DENYLIST_SUBSTRINGS:
        if bad in low:
            raise GuardError("Denylist token matched in input/path")


def finite_or_none(v):
    if v is None:
        return None
    f = float(v)
    return f if math.isfinite(f) else None


def strict_json_load(path: Path | str):
    def _no_const(tok):
        raise GuardError("Non-strict JSON constant %r" % (tok,))

    def _no_dup(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise GuardError("Duplicate JSON key %r" % (k,))
            out[k] = v
        return out

    return json.loads(
        Path(path).read_text(encoding="utf-8"),
        parse_constant=_no_const,
        object_pairs_hook=_no_dup,
    )


def dumps_strict(obj) -> str:
    return json.dumps(obj, indent=2, sort_keys=False, allow_nan=False) + "\n"


def privacy_tokens() -> list[bytes]:
    toks = [b"/" + b"Users/", b"/" + b"home/"]
    try:
        u = getpass.getuser()
        if u and len(u) >= 3:
            toks.append(u.encode("utf-8"))
    except Exception:
        pass
    return list(dict.fromkeys(toks))


def privacy_scan(paths: list[Path]) -> list[tuple[str, str]]:
    hits = []
    toks = privacy_tokens()
    for p in paths:
        raw = Path(p).read_bytes()
        for t in toks:
            if t in raw:
                hits.append((Path(p).name, t.decode("utf-8", errors="replace")))
    return hits


def denylist_scan(paths: list[Path]) -> list[tuple[str, str]]:
    hits = []
    for p in paths:
        low = Path(p).read_text(encoding="utf-8", errors="ignore").lower()
        for bad in DENYLIST_SUBSTRINGS:
            if bad in low:
                hits.append((Path(p).name, bad))
    return hits


def verify_immutable_upstream_pins(repo_root: Path | str) -> dict:
    repo = Path(repo_root)
    checked = {}
    for k, pin in IMMUTABLE_UPSTREAM_PINS.items():
        fp = repo / pin["path"]
        if not fp.is_file() or fp.is_symlink():
            raise GuardError("Missing immutable upstream pin: %s" % k)
        sz = fp.stat().st_size
        sh = sha256_file(fp)
        if sz != pin["bytes"] or sh != pin["sha256"]:
            raise GuardError("Immutable upstream pin tampered: %s" % k)
        checked[k] = {"bytes": sz, "sha256": sh}
    return {"pass": True, "n_pins": len(checked), "pins": checked}


def parse_cpp_struct(cpp_text: str, name: str) -> list[tuple[str, str, int]]:
    m = re.search(r"struct\s+%s\s*\{(.*?)\n\};" % name, cpp_text, re.S)
    if not m:
        raise GuardError("struct %s not found in C++ source" % name)
    fields = []
    for line in m.group(1).splitlines():
        line = line.split("//")[0].strip()
        if not line:
            continue
        mm = re.match(r"^(int32_t|double)\s+(\w+)\s*(\[(\d+)\])?\s*;$", line)
        if not mm:
            raise GuardError("unparsed C++ struct line: %s" % line)
        fields.append((mm.group(2), mm.group(1), int(mm.group(4)) if mm.group(4) else 1))
    return fields


def c_layout(fields: list[tuple[str, str, int]]) -> tuple[list[int], int]:
    size_of = {"int32_t": 4, "double": 8}
    off = 0
    maxal = 1
    offs = []
    for _, t, cnt in fields:
        al = size_of[t]
        off = (off + al - 1) // al * al
        offs.append(off)
        off += size_of[t] * cnt
        maxal = max(maxal, al)
    size = (off + maxal - 1) // maxal * maxal
    return offs, size


def abi_check_v2(pkg_dir: Path | str, repo_root: Path | str) -> dict:
    src_v2 = Path(pkg_dir) / SRC_V2_NAME
    src_e0 = Path(repo_root) / IMMUTABLE_UPSTREAM_PINS["e0_source_cpp"]["path"]
    if not src_v2.is_file() or not src_e0.is_file():
        raise GuardError("Missing space_lem_v2.cpp or immutable space_lem.cpp")
    txt_v2 = src_v2.read_text(encoding="utf-8")
    txt_e0 = src_e0.read_text(encoding="utf-8")

    e0_cfg = parse_cpp_struct(txt_e0, "SimConfig")
    v2_cfg = parse_cpp_struct(txt_v2, "SimConfig")
    e0_diag = parse_cpp_struct(txt_e0, "SimDiagnostics")
    v2_diag = parse_cpp_struct(txt_v2, "SimDiagnostics")

    e0_cfg_offs, _ = c_layout(e0_cfg)
    v2_cfg_offs, v2_cfg_sz = c_layout(v2_cfg)
    e0_diag_offs, _ = c_layout(e0_diag)
    v2_diag_offs, v2_diag_sz = c_layout(v2_diag)

    legacy_cfg_prefix_exact = (v2_cfg[:len(e0_cfg)] == e0_cfg) and (v2_cfg_offs[:len(e0_cfg)] == e0_cfg_offs)
    legacy_diag_prefix_exact = (v2_diag[:len(e0_diag)] == e0_diag) and (v2_diag_offs[:len(e0_diag)] == e0_diag_offs)

    py_cfg = []
    for fname, ft in V2_SIMCONFIG_FIELDS:
        if hasattr(ft, "_length_"):
            py_cfg.append((fname, "int32_t" if ft._type_ is _I else "double", ft._length_))
        else:
            py_cfg.append((fname, "int32_t" if ft is _I else "double", 1))
    py_diag = [(fname, "int32_t" if ft is _I else "double", 1) for fname, ft in V2_SIMDIAG_FIELDS]

    py_cfg_offs = [getattr(SimConfigV2, f[0]).offset for f in V2_SIMCONFIG_FIELDS]
    py_diag_offs = [getattr(SimDiagnosticsV2, f[0]).offset for f in V2_SIMDIAG_FIELDS]

    cfg_ok = (
        legacy_cfg_prefix_exact
        and v2_cfg == py_cfg
        and v2_cfg_sz == ctypes.sizeof(SimConfigV2) == 736
        and v2_cfg_offs == py_cfg_offs
    )
    diag_ok = (
        legacy_diag_prefix_exact
        and v2_diag == py_diag
        and v2_diag_sz == ctypes.sizeof(SimDiagnosticsV2) == 128
        and v2_diag_offs == py_diag_offs
    )
    has_abi_info = bool(re.search(r"void\s+space_lem_v2_abi_info\s*\(", txt_v2))
    has_omp_pragma = "#pragma omp parallel" in txt_v2 and "#pragma omp for schedule(static)" in txt_v2
    has_strang_branch = "if (cfg.strang_split == 0)" in txt_v2 and "run_diffusion_step(0.5 * dt" in txt_v2
    has_static_asserts = len(re.findall(r"static_assert\s*\(", txt_v2)) >= 8
    has_row_maxdz = ("std::vector<double> row_maxdz;" in txt_v2) and ("ws.row_maxdz[j]" in txt_v2)

    return {
        "pass": bool(cfg_ok and diag_ok and has_abi_info and has_omp_pragma and has_strang_branch and has_static_asserts and has_row_maxdz),
        "SimConfig": {
            "n_fields_e0": len(e0_cfg),
            "n_fields_v2": len(v2_cfg),
            "legacy_prefix_zero_shift": legacy_cfg_prefix_exact,
            "sizeof_bytes": v2_cfg_sz,
            "ctypes_sizeof": ctypes.sizeof(SimConfigV2),
            "offsets_match": v2_cfg_offs == py_cfg_offs,
            "pass": cfg_ok,
        },
        "SimDiagnostics": {
            "n_fields_e0": len(e0_diag),
            "n_fields_v2": len(v2_diag),
            "legacy_prefix_zero_shift": legacy_diag_prefix_exact,
            "sizeof_bytes": v2_diag_sz,
            "ctypes_sizeof": ctypes.sizeof(SimDiagnosticsV2),
            "offsets_match": v2_diag_offs == py_diag_offs,
            "pass": diag_ok,
        },
        "has_abi_info": has_abi_info,
        "has_omp_pragma": has_omp_pragma,
        "has_strang_branch": has_strang_branch,
        "has_static_asserts": has_static_asserts,
        "has_row_maxdz": has_row_maxdz,
    }


# ---------------------------------------------------------------------------
# Deterministic Initial Conditions (ZERO real DEM leakage!)
# ---------------------------------------------------------------------------
def generate_pink_noise_s1(nx: int, ny: int, dx: float = DX) -> tuple[np.ndarray, dict]:
    seed_u32 = int(hashlib.sha256(PINK_SEED_TAG_S1.encode("utf-8")).hexdigest()[:8], 16)
    if seed_u32 != PINK_SEED_U32_S1:
        raise GuardError("Pink-noise s_1 seed mismatch")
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
    z[0, :] = 0.0
    z[-1, :] = 0.0
    z[:, 0] = 0.0
    z[:, -1] = 0.0
    z = np.ascontiguousarray(z, dtype=np.float64)
    sh = sha256_bytes(z.tobytes())
    n_modes = int(np.sum(mask))
    if nx == ny and nx in PINK_IC_SHAS_S1:
        exp_sha, exp_modes = PINK_IC_SHAS_S1[nx]
        if sh != exp_sha or n_modes != exp_modes:
            raise GuardError("Pink-noise IC SHA/mode mismatch for %dx%d" % (ny, nx))
    return z, {"sha256": sh, "n_modes": n_modes}


def generate_smooth_valley_ic(nx: int = 32, ny: int = 32) -> np.ndarray:
    yy, xx = np.meshgrid(np.linspace(-1.0, 1.0, ny), np.linspace(0.0, 1.0, nx), indexing="ij")
    R_val = 40.0 * xx + 90.0 * (yy ** 2) * (0.15 + 0.85 * xx)
    R_val[:, 0] = 0.0
    return np.ascontiguousarray(R_val, dtype=np.float64)


def build_ic_for_arm(arm: dict) -> np.ndarray:
    cfg = arm["cfg"]
    kind = arm["ic_kind"]
    if kind == "pink_s1":
        z, _ = generate_pink_noise_s1(int(cfg["nx"]), int(cfg["ny"]), float(cfg["dx"]))
        return z
    if kind == "smooth_valley":
        return generate_smooth_valley_ic(int(cfg["nx"]), int(cfg["ny"]))
    raise GuardError("Unknown ic_kind: %r" % (kind,))


# ---------------------------------------------------------------------------
# Spawned Child Process Solver Execution (SOLE ctypes.CDLL site!)
# ---------------------------------------------------------------------------
def _fill_cfg_v2(v: dict) -> SimConfigV2:
    cfg = SimConfigV2()
    for name, ft in V2_SIMCONFIG_FIELDS:
        val = v[name]
        if hasattr(ft, "_length_"):
            arr = getattr(cfg, name)
            for k in range(ft._length_):
                arr[k] = val[k]
        else:
            setattr(cfg, name, val)
    return cfg


def calc_expected_snaps(n_steps: int, record_stride: int) -> int:
    """Exact snapshot count matching space_lem_v2.cpp: step 0 + stride multiples + final step."""
    if record_stride <= 0:
        return 0
    return 1 + (n_steps // record_stride) + (1 if (n_steps % record_stride) != 0 else 0)


def _solver_child_main(
    conn,
    lib_abs: str,
    lib_sha: str,
    repo_root_str: str,
    cfg_values: dict,
    R0: np.ndarray,
) -> None:
    """Fresh spawned child executing strictly ONE space_lem_v2 run_space_lem call.
    Sets KMP_BLOCKTIME=1 before dlopen so host performance cores keep low-latency OpenMP barriers
    during diffusion while avoiding thermal/power throttling during single-threaded fluvial steps."""
    msg = {}
    try:
        os.environ["KMP_BLOCKTIME"] = "1"
        t0 = time.perf_counter()
        if sha256_file(lib_abs) != lib_sha:
            raise GuardError("libspace_lem_v2 sha256 mismatch in child")
        lib = ctypes.CDLL(lib_abs)

        abi_fn = lib.space_lem_v2_abi_info
        abi_fn.argtypes = [ctypes.POINTER(_I), ctypes.POINTER(_I), ctypes.POINTER(_I)]
        abi_fn.restype = None
        cs, ds, oe = _I(), _I(), _I()
        abi_fn(ctypes.byref(cs), ctypes.byref(ds), ctypes.byref(oe))
        if cs.value != ctypes.sizeof(SimConfigV2) or ds.value != ctypes.sizeof(SimDiagnosticsV2) or oe.value != 1:
            raise GuardError(
                "V2 ABI/OpenMP check failed in child: cfg=%d diag=%d omp=%d" % (cs.value, ds.value, oe.value)
            )

        fn = lib.run_space_lem
        dp = ctypes.POINTER(ctypes.c_double)
        fn.argtypes = [ctypes.POINTER(SimConfigV2)] + [dp] * 10 + [_I, ctypes.POINTER(SimDiagnosticsV2)]
        fn.restype = _I

        cfg = _fill_cfg_v2(cfg_values)
        ny = int(cfg_values["ny"])
        nx = int(cfg_values["nx"])
        N = ny * nx
        R0c = np.ascontiguousarray(R0, dtype=np.float64).ravel()
        if R0c.size != N:
            raise GuardError("R0 size mismatch")

        out_eta = np.empty(N, dtype=np.float64)
        out_R = np.empty(N, dtype=np.float64)
        out_H = np.empty(N, dtype=np.float64)
        diag = SimDiagnosticsV2()
        null = dp()

        stride = int(cfg_values["record_stride"])
        n_steps = int(cfg_values["n_steps"])
        expected_snaps = calc_expected_snaps(n_steps, stride)
        if expected_snaps > 0:
            snap_eta = np.empty(expected_snaps * N, dtype=np.float64)
            snap_H = np.empty(expected_snaps * N, dtype=np.float64)
            snap_eta_ptr = snap_eta.ctypes.data_as(dp)
            snap_H_ptr = snap_H.ctypes.data_as(dp)
        else:
            snap_eta = None
            snap_H = None
            snap_eta_ptr = null
            snap_H_ptr = null

        t1 = time.perf_counter()
        rc = fn(
            ctypes.byref(cfg), null, R0c.ctypes.data_as(dp), null,
            out_eta.ctypes.data_as(dp), out_R.ctypes.data_as(dp), out_H.ctypes.data_as(dp),
            null, null, snap_eta_ptr, snap_H_ptr,
            ctypes.c_int32(expected_snaps), ctypes.byref(diag),
        )
        t2 = time.perf_counter()

        snap_info = None
        if expected_snaps > 0 and int(rc) == 0 and int(diag.ok) == 1:
            n_written = int(diag.snapshots_written)
            if n_written != expected_snaps:
                raise GuardError("snapshots_written mismatch: %d != %d" % (n_written, expected_snaps))
            snap_eta_3d = snap_eta.reshape(expected_snaps, ny, nx)
            snap_H_3d = snap_H.reshape(expected_snaps, ny, nx)
            out_eta_2d = out_eta.reshape(ny, nx)
            out_H_2d = out_H.reshape(ny, nx)
            R0_2d = R0c.reshape(ny, nx)
            snap_info = {
                "snap_count": n_written,
                "expected_snaps": expected_snaps,
                "snap_step0_eta_max_diff_m": float(np.max(np.abs(snap_eta_3d[0] - R0_2d))),
                "snap_step0_H_max_diff_m": float(np.max(np.abs(snap_H_3d[0]))),
                "snap_terminal_eta_max_diff_m": float(np.max(np.abs(snap_eta_3d[-1] - out_eta_2d))),
                "snap_terminal_H_max_diff_m": float(np.max(np.abs(snap_H_3d[-1] - out_H_2d))),
            }

        msg = {
            "rc": int(rc),
            "diag": {
                f[0]: (int(getattr(diag, f[0])) if f[1] is _I else finite_or_none(getattr(diag, f[0])))
                for f in V2_SIMDIAG_FIELDS
            },
            "eta": out_eta,
            "R": out_R,
            "H": out_H,
            "snap_info": snap_info,
            "load_wall_s": t1 - t0,
            "call_wall_s": t2 - t1,
            "error": None,
        }
    except BaseException as exc:
        msg = {"error": ("%s: %s" % (type(exc).__name__, exc)).replace(repo_root_str, "<repo>")}
    try:
        conn.send(msg)
    finally:
        conn.close()


def run_v2_in_child(
    lib_abs: str,
    lib_sha: str,
    repo_root: Path | str,
    cfg_values: dict,
    R0: np.ndarray,
    timeout_s: float = CAPS["per_call_wall_s"],
    target=None,
) -> dict:
    ctx = multiprocessing.get_context("spawn")
    rconn, wconn = ctx.Pipe(duplex=False)
    tgt = target if target is not None else _solver_child_main
    p = ctx.Process(target=tgt, args=(wconn, str(lib_abs), str(lib_sha), str(repo_root), cfg_values, R0))
    t0 = time.perf_counter()
    p.start()
    wconn.close()
    msg = None
    if rconn.poll(timeout_s):
        try:
            msg = rconn.recv()
        except EOFError:
            msg = {"error": "child exited without payload"}
    wall = time.perf_counter() - t0
    if msg is None:
        p.terminate()
        p.join(10)
        if p.is_alive():
            p.kill()
            p.join(5)
        return {"ok": False, "timeout": True, "error": "per-call wall cap exceeded", "child_wall_s": wall}
    p.join(30)
    if not isinstance(msg, dict):
        msg = {"error": "non-dict child payload"}
    msg["timeout"] = False
    msg["child_wall_s"] = wall
    msg["exitcode"] = p.exitcode
    diag_d = msg.get("diag") if isinstance(msg.get("diag"), dict) else None
    msg["ok"] = bool(
        not msg.get("timeout")
        and msg.get("error") is None
        and msg.get("rc") == 0
        and diag_d is not None
        and diag_d.get("ok") == 1
        and msg.get("eta") is not None
        and msg.get("R") is not None
        and msg.get("H") is not None
    )
    return msg


def _run_concurrent_worker(args: tuple) -> tuple[str, dict]:
    arm_id, lib_abs, lib_sha, repo_root_str, cfg_values, R0, timeout_s = args
    res = run_v2_in_child(lib_abs, lib_sha, repo_root_str, cfg_values, R0, timeout_s=timeout_s)
    return arm_id, res


class SolverBudget:
    def __init__(self, max_calls: int):
        self.max_calls = int(max_calls)
        self.used = 0

    def consume(self) -> None:
        if self.used >= self.max_calls:
            raise GuardError("solver call cap exceeded (%d)" % self.max_calls)
        self.used += 1


# ---------------------------------------------------------------------------
# Frozen Morphometric, Spectral, W1 & Guard Operators (identical to CP113/114)
# ---------------------------------------------------------------------------
SQRT2 = math.sqrt(2.0)
D8_DIRS = (
    (0, 1, 1.0), (-1, 1, SQRT2), (-1, 0, 1.0), (-1, -1, SQRT2),
    (0, -1, 1.0), (1, -1, SQRT2), (1, 0, 1.0), (1, 1, SQRT2),
)


def priority_flood_eps(z: np.ndarray, eps: float = 1.0e-5) -> np.ndarray:
    z = np.ascontiguousarray(z, dtype=np.float64)
    ny, nx = z.shape
    n = ny * nx
    zl = z.ravel().tolist()
    zf = [0.0] * n
    vis = bytearray(n)
    heap = []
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


def d8_topology(z: np.ndarray, dx: float = DX) -> dict:
    z = np.ascontiguousarray(z, dtype=np.float64)
    zf = priority_flood_eps(z)
    ny, nx = zf.shape
    best_s = np.zeros((ny - 2, nx - 2), dtype=np.float64)
    best_k = np.full((ny - 2, nx - 2), -1, dtype=np.int64)
    zc = zf[1:-1, 1:-1]
    for k, (dr, dc, df) in enumerate(D8_DIRS):
        zn = zf[1 + dr:ny - 1 + dr, 1 + dc:nx - 1 + dc]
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


def upstream_mask_from_pours(recv: np.ndarray, pour_rcs: list[tuple[int, int]]) -> np.ndarray:
    ny, nx = recv.shape
    donors = [[] for _ in range(ny * nx)]
    for u, v in enumerate(recv.ravel().tolist()):
        if v >= 0:
            donors[v].append(u)
    m = np.zeros(ny * nx, dtype=bool)
    stack = [int(r) * nx + int(c) for r, c in pour_rcs]
    while stack:
        u = stack.pop()
        if not m[u]:
            m[u] = True
            stack.extend(donors[u])
    return m.reshape(ny, nx)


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


def compute_catchment_morphometrics(
    z: np.ndarray, topo: dict, mask: np.ndarray, per_basin_masks: list[np.ndarray], dx: float = DX
) -> tuple[dict, np.ndarray, np.ndarray]:
    z = np.asarray(z, dtype=np.float64)
    mask = np.asarray(mask, dtype=bool)
    n_cells = int(np.sum(mask))
    if n_cells == 0:
        return {
            "n_cells": 0, "area_km2": 0.0, "relief_m": 0.0, "p95_minus_p05_m": None,
            "HI": None, "s50": None, "s90": None, "Dd_km_per_km2": None, "k_sn_050_m": None,
        }, np.array([], dtype=np.float64), np.array([], dtype=np.float64)

    gy, gx = np.gradient(z, dx)
    cgrad = np.hypot(gx, gy)
    vals_z = z[mask]
    relief = float(np.max(vals_z) - np.min(vals_z))
    p95_p05 = float(np.percentile(vals_z, 95.0) - np.percentile(vals_z, 5.0))
    zn_parts = []
    for bm in per_basin_masks:
        zv = z[bm]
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
    area_km2 = float(n_cells) * dx * dx / 1.0e6
    A_m2, L_m, S_d8 = topo["A_m2"], topo["L"], topo["S_d8"]
    ch010 = mask & (A_m2 >= 0.10e6)
    dd = float(np.sum(L_m[ch010]) / 1000.0) / area_km2
    sel_k = ch010 & (S_d8 > 1.0e-4)
    ksn = float(np.median(S_d8[sel_k] * np.sqrt(A_m2[sel_k]))) if np.any(sel_k) else None
    return {
        "n_cells": n_cells, "area_km2": area_km2, "relief_m": relief, "p95_minus_p05_m": p95_p05,
        "HI": hi, "s50": s50, "s90": s90, "Dd_km_per_km2": dd, "k_sn_050_m": ksn,
    }, zn_pooled, slp


def extract_emergent_closed_catchments(z: np.ndarray, topo: dict, dx: float = DX) -> dict:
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
    all_basins = []
    for mid, cnt in zip(uniq_m.tolist(), counts.tolist()):
        if mid < 0:
            continue
        all_basins.append((cnt, -mid, mid, float(cnt) * dx * dx / 1.0e6))
    all_basins.sort(reverse=True)
    selected = []
    selected_masks = []
    union_mask = np.zeros((ny, nx), dtype=bool)
    for rank_idx, (cnt, _nmid, mid, area_km2) in enumerate(all_basins):
        if area_km2 + 1e-12 < EMERGENT_MIN_AREA_KM2:
            break
        bm = intr & (mouth_arr == mid)
        zv = z[bm]
        selected.append({
            "rank": rank_idx + 1, "area_km2": area_km2,
            "relief_m": float(np.max(zv) - np.min(zv)),
        })
        selected_masks.append(bm)
        union_mask |= bm
    r_sub1 = selected[0]["relief_m"] if (selected and selected[0]["area_km2"] >= EMERGENT_SUB1_RELIEF_MIN_KM2) else 0.0
    return {
        "n_emergent_ge2": len(selected),
        "A_sub1_km2": selected[0]["area_km2"] if selected else 0.0,
        "R_sub1_m": r_sub1,
        "selected_masks": selected_masks,
        "union_mask": union_mask,
    }


def plane_detrend(z: np.ndarray) -> np.ndarray:
    z = np.asarray(z, dtype=np.float64)
    ny, nx = z.shape
    yy, xx = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    A = np.column_stack([np.ones(z.size, dtype=np.float64), xx.ravel(), yy.ravel()])
    coef, _, _, _ = np.linalg.lstsq(A, z.ravel(), rcond=None)
    return z - (coef[0] + coef[1] * xx + coef[2] * yy)


def compute_spectral_hygiene(z_int: np.ndarray, dx: float = DX) -> dict:
    z_det = plane_detrend(z_int)
    h, w = z_det.shape
    if float(np.max(np.abs(z_det))) <= 1e-12:
        return {"E_grid_iso": None, "psd_beta_2d_200_1000": None}
    win = np.outer(np.hanning(h), np.hanning(w))
    P = np.abs(np.fft.fft2(z_det * win)) ** 2
    fx_c = np.fft.fftfreq(w)[None, :]
    fy_c = np.fft.fftfreq(h)[:, None]
    fr_c = np.hypot(fx_c, fy_c)
    band = (fr_c >= 0.25) & (fr_c <= 0.50)
    ang = np.degrees(np.arctan2(fy_c, fx_c)) % 180.0
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)
    grid_band = band & (d45 <= 5.0)
    tot_p = float(np.sum(P[band]))
    e_iso = None
    if tot_p > 0.0 and np.any(grid_band):
        e_iso = float((float(np.sum(P[grid_band])) / tot_p) / (float(np.sum(grid_band)) / float(np.sum(band))))

    fx_m = np.fft.fftfreq(w, d=dx)[None, :]
    fy_m = np.fft.fftfreq(h, d=dx)[:, None]
    fr_m = np.hypot(fx_m, fy_m)
    k = 2.0 * math.pi * fr_m
    ref_mask = (d45 > 5.0) & (fr_m >= 1.0 / 1000.0) & (fr_m <= 1.0 / 200.0)
    beta_2d = None
    if int(np.sum(ref_mask)) >= 12:
        edges = np.linspace(math.log(2.0 * math.pi / 1000.0), math.log(2.0 * math.pi / 200.0), 13)
        lk = np.log(k[ref_mask])
        pr = P[ref_mask]
        bx, by = [], []
        for b in range(12):
            sel = (lk >= edges[b]) & (lk < edges[b + 1]) if b < 11 else (lk >= edges[b]) & (lk <= edges[b + 1])
            if np.any(sel):
                mp = float(np.mean(pr[sel]))
                if mp > 0.0:
                    bx.append(float(np.mean(lk[sel])))
                    by.append(math.log(mp))
        if len(bx) >= 3:
            slope, _ = np.polyfit(np.asarray(bx), np.asarray(by), 1)
            beta_2d = float(-slope)
    return {"E_grid_iso": e_iso, "psd_beta_2d_200_1000": beta_2d}


def compute_steep_slope_count(eta: np.ndarray, dx: float, dy: float, Sc: float) -> int:
    sx = np.abs(eta[:, 1:] - eta[:, :-1]) / dx
    sy = np.abs(eta[1:, :] - eta[:-1, :]) / dy
    max4 = np.maximum(np.maximum(sx[1:-1, :-1], sx[1:-1, 1:]), np.maximum(sy[:-1, 1:-1], sy[1:, 1:-1]))
    return int(np.sum(max4 > max(1e-3, float(Sc))))


def _load_frozen_posthoc_assets_readonly(repo_root: Path | str) -> dict:
    """SOLE allowlisted np.load helper (STRICTLY post-hoc AFTER all solver calls exit!)."""
    repo = Path(repo_root)
    obs_pin = IMMUTABLE_UPSTREAM_PINS["obsH_npz"]
    obs_fp = repo / obs_pin["path"]
    if sha256_file(obs_fp) != obs_pin["sha256"]:
        raise GuardError("Frozen att105d2 obsH SHA-256 mismatch")
    with np.load(obs_fp, allow_pickle=False) as dat:
        obs = np.array(dat["obsH_25m"], dtype=np.float64, copy=True)

    topo = d8_topology(obs, dx=DX)
    m_b = upstream_mask_from_pours(topo["recv"], [(220, 45)])
    m_a = upstream_mask_from_pours(topo["recv"], [(11, 14)])
    m_w = upstream_mask_from_pours(topo["recv"], [(126, 17)])
    m_ab = m_a | m_w

    targets = {}
    for name, m, pbm in (("M_BASIN", m_b, [m_b]), ("EC_NEIGHBORS_AB", m_ab, [m_a, m_w])):
        st, zn, slp = compute_catchment_morphometrics(obs, topo, m, pbm, dx=DX)
        msha = sha256_bytes(np.packbits(m.ravel()).tobytes())
        if msha != REAL_TARGET_ANCHORS[name]["mask_sha256"]:
            raise GuardError("Real target mask SHA mismatch for %s" % name)
        targets[name] = {"stats": st, "mask": m, "z_norm": zn, "slope": slp}

    ref_npzs = {}
    for k, pin in IMMUTABLE_UPSTREAM_PINS.items():
        if not k.startswith("ref_npz_"):
            continue
        fp = repo / pin["path"]
        if sha256_file(fp) != pin["sha256"]:
            raise GuardError("Certified reference .npz SHA mismatch: %s" % k)
        with np.load(fp, allow_pickle=False) as dat:
            ref_npzs[k] = {
                "eta": np.array(dat["eta"], dtype=np.float64, copy=True),
                "H": np.array(dat["H"], dtype=np.float64, copy=True),
            }
    return {"obs_25m": obs, "targets": targets, "ref_npzs": ref_npzs}


# ---------------------------------------------------------------------------
# MECE 16-State Verdict Router & Gate Evaluation (CP115A_R3 §2.2)
# ---------------------------------------------------------------------------
def classify_perm4a0_mece(g0_ok: bool, g1_ok: bool, g2_ok: bool, g3_ok: bool) -> tuple[str, str]:
    if not g0_ok:
        return "ABORT_BUILD_ABI_OR_NUMERIC_INVALIDITY", "ABORTED_INVALID"
    if g1_ok and g2_ok and g3_ok:
        return "V1_PERM4A0_STRANG_OMP_PASS", "SUPPORTED"
    if g1_ok and (g2_ok != g3_ok):
        return "V2_PARTIAL_STRANG_OR_OMP_DEFICIT", "PARTIAL_FAIL"
    return "V3_LEGACY_REGRESSION_OR_FULL_FAIL", "FALSIFIED"


def mece_16_exhaustive_check() -> dict:
    counts = {b: 0 for b in MECE_BRANCHES}
    for mask in range(16):
        g0 = bool((mask >> 3) & 1)
        g1 = bool((mask >> 2) & 1)
        g2 = bool((mask >> 1) & 1)
        g3 = bool(mask & 1)
        br, vd = classify_perm4a0_mece(g0, g1, g2, g3)
        if br not in counts or not vd:
            return {"pass": False}
        counts[br] += 1
    expected = {
        "ABORT_BUILD_ABI_OR_NUMERIC_INVALIDITY": 8,
        "V1_PERM4A0_STRANG_OMP_PASS": 1,
        "V2_PARTIAL_STRANG_OR_OMP_DEFICIT": 2,
        "V3_LEGACY_REGRESSION_OR_FULL_FAIL": 5,
    }
    return {"pass": (counts == expected and sum(counts.values()) == 16), "total_states": 16, "branch_counts": counts}


def evaluate_perm4a0_suite(arm_records: dict[str, dict], p4_timing: dict, conv_summary: dict, g0_ok: bool) -> dict:
    T = GATE_THRESHOLDS

    # G0: build/ABI + every arm rc==0, diag.ok==1, finite
    all_arms_ok = all(
        r.get("rc") == 0 and r.get("diag_ok") == 1 and r.get("finite_ok") is True
        for r in arm_records.values()
    )
    g0_pass = bool(g0_ok and all_arms_ok)

    # P0-G1: Legacy Regression Lock across 5 certified reference points (<= 1e-13 m)
    leg_ids = ["P0-LEG-FS-P1", "P0-LEG-NC1", "P0-LEG-T1-P1", "P0-LEG-T2-P1", "P0-LEG-T2-J0"]
    leg_detail = {}
    g1_pass = True
    for aid in leg_ids:
        r = arm_records.get(aid)
        if not r:
            g1_pass = False
            continue
        de = r.get("max_abs_eta_vs_ref_m")
        dh = r.get("max_abs_H_vs_ref_m")
        ok = (
            de is not None and dh is not None
            and de <= T["P0_G1_legacy_max_abs_eta_m"]
            and dh <= T["P0_G1_legacy_max_abs_H_m"]
        )
        leg_detail[aid] = {"max_abs_eta_m": de, "max_abs_H_m": dh, "pass": ok}
        g1_pass = g1_pass and ok

    # P0-G2: Deterministic OpenMP (0.0 m across 4T & 8T; ONE thread count in {4, 8} must
    # simultaneously satisfy >= 2.5x diff AND >= 1.15x full-step — N1 fix) + P=4 concurrency
    def _omp_block(id1, id4, id8):
        r1, r4, r8 = arm_records.get(id1), arm_records.get(id4), arm_records.get(id8)
        if not (r1 and r4 and r8):
            return {"pass": False}
        det4 = (r4.get("max_abs_eta_vs_ref_m") == 0.0 and r4.get("max_abs_H_vs_ref_m") == 0.0)
        det8 = (r8.get("max_abs_eta_vs_ref_m") == 0.0 and r8.get("max_abs_H_vs_ref_m") == 0.0)
        sp_diff_4 = r1["wall_diff_s"] / r4["wall_diff_s"] if (r1.get("wall_diff_s") and r4.get("wall_diff_s")) else 0.0
        sp_diff_8 = r1["wall_diff_s"] / r8["wall_diff_s"] if (r1.get("wall_diff_s") and r8.get("wall_diff_s")) else 0.0
        sp_tot_4 = r1["wall_total_s"] / r4["wall_total_s"] if (r1.get("wall_total_s") and r4.get("wall_total_s")) else 0.0
        sp_tot_8 = r1["wall_total_s"] / r8["wall_total_s"] if (r1.get("wall_total_s") and r8.get("wall_total_s")) else 0.0
        pass_4t = bool(
            sp_diff_4 >= T["P0_G2_diff_kernel_speedup_min"]
            and sp_tot_4 >= T["P0_G2_full_step_speedup_min"]
        )
        pass_8t = bool(
            sp_diff_8 >= T["P0_G2_diff_kernel_speedup_min"]
            and sp_tot_8 >= T["P0_G2_full_step_speedup_min"]
        )
        if pass_4t and pass_8t:
            best_thr = 4 if sp_tot_4 >= sp_tot_8 else 8
        elif pass_4t:
            best_thr = 4
        elif pass_8t:
            best_thr = 8
        else:
            best_thr = 4 if sp_diff_4 >= sp_diff_8 else 8
        best_diff = sp_diff_4 if best_thr == 4 else sp_diff_8
        best_tot = sp_tot_4 if best_thr == 4 else sp_tot_8
        ok = bool(det4 and det8 and (pass_4t or pass_8t))
        return {
            "det_4t_zero": det4, "det_8t_zero": det8,
            "diff_speedup_4t": sp_diff_4, "diff_speedup_8t": sp_diff_8,
            "full_speedup_4t": sp_tot_4, "full_speedup_8t": sp_tot_8,
            "pass_4t": pass_4t, "pass_8t": pass_8t,
            "best_omp_threads": best_thr, "best_diff_speedup": best_diff, "best_full_speedup": best_tot,
            "pass": ok,
        }

    omp240 = _omp_block("P0-OMP-240-1T", "P0-OMP-240-4T", "P0-OMP-240-8T")
    omp320 = _omp_block("P0-OMP-320-1T", "P0-OMP-320-4T", "P0-OMP-320-8T")
    p4_ok = bool(
        p4_timing.get("max_abs_eta_m") == 0.0
        and p4_timing.get("max_abs_H_m") == 0.0
        and (p4_timing.get("speedup") or 0.0) >= T["P0_G2_p4_concurrent_speedup_min"]
    )
    g2_pass = bool(omp240["pass"] and omp320["pass"] and p4_ok)

    # P0-G3: FSAL Strang Mass Conservation + Smooth H>0 p_eff >= 1.5 + Coast Range T2-P1 vs T2-P1-DT + 401 snaps
    strang_recs = [r for r in arm_records.values() if r.get("strang_split") == 1]
    mass_ok = all(
        (r.get("cum_rel_mass_residual") is not None and r["cum_rel_mass_residual"] <= T["P0_G3_cum_rel_mass_residual_max"])
        and (r.get("n_4nb_gt_Sc") is not None and r["n_4nb_gt_Sc"] <= T["P0_G3_steep_cells_gt_Sc_max"])
        for r in strang_recs
    )
    conv_ok = bool(
        conv_summary.get("strang_p_eff_Hpos_L2") is not None
        and conv_summary["strang_p_eff_Hpos_L2"] >= T["P0_G3_smooth_Hpos_p_eff_min"]
    )
    r_250 = arm_records.get("P0-OMP-240-4T")
    r_125 = arm_records.get("P0-STR-T2-P1-DT")
    r_snaps = arm_records.get("P0-STR-T2-P1-SNAPS")
    snaps_ok = bool(
        r_snaps is not None
        and r_snaps.get("snapshots_written") == T["P0_G3_snaps_expected"]
        and r_snaps.get("snap_step0_eta_diff_m") == 0.0
        and r_snaps.get("snap_step0_H_diff_m") == 0.0
        and r_snaps.get("snap_terminal_eta_diff_m") == 0.0
        and r_snaps.get("snap_terminal_H_diff_m") == 0.0
    )
    mh_250 = r_250.get("max_H_final_m") if r_250 else None
    mh_125 = r_125.get("max_H_final_m") if r_125 else None
    max_h_jump = abs(mh_250 - mh_125) if (mh_250 is not None and mh_125 is not None) else None
    jump_red = (CERTIFIED_LT_T2_BASELINES["LT_max_H_jump_m"] / max_h_jump) if (max_h_jump is not None and max_h_jump > 0.0) else (float("inf") if max_h_jump == 0.0 else 0.0)
    jump_ok = (max_h_jump is not None and max_h_jump <= T["P0_G3_max_H_jump_max_m"])

    core3_keys = ("s50", "k_sn_050_m", "p95_minus_p05_m")
    all6_keys = ("R_sub1_m", "HI", "s50", "s90", "Dd_km_per_km2", "k_sn_050_m")
    drifts = {}
    if r_250 and r_125:
        for k in set(core3_keys) | set(all6_keys):
            v1, v2 = r_250.get(k), r_125.get(k)
            if v1 is not None and v2 is not None and abs(v1) > 1e-12:
                drifts[k] = abs(v2 - v1) / abs(v1)
            else:
                drifts[k] = None
    core3_ok = all(drifts.get(k) is not None and drifts[k] <= T["P0_G3_core3_macro_drift_max"] for k in core3_keys)
    all6_ok = all(drifts.get(k) is not None and drifts[k] <= T["P0_G3_all6_macro_drift_max"] for k in all6_keys)
    g3_pass = bool(mass_ok and conv_ok and snaps_ok and jump_ok and core3_ok and all6_ok)

    branch, verdict = classify_perm4a0_mece(g0_pass, g1_pass, g2_pass, g3_pass)
    return {
        "gates": {"G0_BUILD_ABI": g0_pass, "P0_G1": g1_pass, "P0_G2": g2_pass, "P0_G3": g3_pass},
        "branch": branch,
        "verdict": verdict,
        "P0_G1_detail": leg_detail,
        "P0_G2_detail": {"grid_240": omp240, "grid_320": omp320, "p4_concurrent": p4_timing, "p4_pass": p4_ok},
        "P0_G3_detail": {
            "mass_and_steep_ok": mass_ok,
            "smooth_Hpos_conv": conv_summary,
            "smooth_Hpos_conv_ok": conv_ok,
            "snaps_401_ok": snaps_ok,
            "strang_max_H_250_m": mh_250,
            "strang_max_H_125_m": mh_125,
            "strang_max_H_jump_m": max_h_jump,
            "LT_certified_max_H_jump_m": CERTIFIED_LT_T2_BASELINES["LT_max_H_jump_m"],
            "max_H_jump_reduction_factor": jump_red if math.isfinite(jump_red) else None,
            "max_H_jump_ok": jump_ok,
            "strang_H_ch_med_250_m": r_250.get("H_ch_med_m") if r_250 else None,
            "strang_H_ch_med_125_m": r_125.get("H_ch_med_m") if r_125 else None,
            "strang_mean_H_250_m": r_250.get("mean_H_final_m") if r_250 else None,
            "strang_mean_H_125_m": r_125.get("mean_H_final_m") if r_125 else None,
            "macro_rel_drifts": drifts,
            "core3_drift_le_2p5pct": core3_ok,
            "all6_drift_le_5p0pct": all6_ok,
        },
    }


# ---------------------------------------------------------------------------
# AST Firewall, Review Guard & Manifest Verification
# ---------------------------------------------------------------------------
def check_firewall_and_ast(own_path: Path | None = None) -> dict:
    forbidden_cols = [c for c in LEDGER_CSV_COLS if FORBIDDEN_KEY_RE.search(c)]
    p = Path(own_path) if own_path else Path(__file__).resolve()
    tree = ast.parse(p.read_text(encoding="utf-8"))
    predecessor_imports = []
    dynamic_imports = []
    np_load_sites = []
    ctypes_load_sites = []
    solver_side_leaks = []
    solver_side_fns = {"_solver_child_main", "run_v2_in_child", "_fill_cfg_v2", "generate_pink_noise_s1", "build_ic_for_arm"}

    class _V(ast.NodeVisitor):
        def __init__(self):
            self.fn_stack = []

        def visit_FunctionDef(self, node):
            self.fn_stack.append(node.name)
            self.generic_visit(node)
            self.fn_stack.pop()

        def visit_Import(self, node):
            for a in node.names:
                if any(t in a.name for t in ("run_v98", "run_v99", "run_v100", "run_v101", "run_v102", "run_v103", "run_v104", "run_v105b_cp115b")):
                    predecessor_imports.append(a.name)
                if a.name == "importlib":
                    dynamic_imports.append(a.name)

        def visit_ImportFrom(self, node):
            mod = node.module or ""
            if any(t in mod for t in ("run_v98", "run_v99", "run_v100", "run_v101", "run_v102", "run_v103", "run_v104", "run_v105b_cp115b")):
                predecessor_imports.append(mod)
            if mod.startswith("importlib"):
                dynamic_imports.append(mod)

        def visit_Call(self, node):
            fn = self.fn_stack[-1] if self.fn_stack else "<module>"
            if isinstance(node.func, ast.Name):
                if node.func.id in ("__import__", "exec", "eval"):
                    dynamic_imports.append((fn, node.func.id, node.lineno))
                if node.func.id in ("CDLL", "PyDLL"):
                    ctypes_load_sites.append((fn, node.func.id, node.lineno))
            elif isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                if attr == "load" and isinstance(node.func.value, ast.Name) and node.func.value.id in ("np", "numpy"):
                    np_load_sites.append((fn, "np.load", node.lineno))
                    if fn in solver_side_fns:
                        solver_side_leaks.append((fn, "np.load", node.lineno))
                if attr in ("CDLL", "LoadLibrary", "dlopen"):
                    ctypes_load_sites.append((fn, attr, node.lineno))
            self.generic_visit(node)

    _V().visit(tree)
    single_cdll = (len(ctypes_load_sites) == 1 and ctypes_load_sites[0][0] == "_solver_child_main")
    single_npload = (len(np_load_sites) == 2 and all(s[0] == "_load_frozen_posthoc_assets_readonly" for s in np_load_sites))
    passed = bool(
        not forbidden_cols and not predecessor_imports and not dynamic_imports
        and single_cdll and single_npload and not solver_side_leaks
    )
    return {
        "csv_col_count": len(LEDGER_CSV_COLS),
        "forbidden_csv_cols": forbidden_cols,
        "predecessor_imports": predecessor_imports,
        "dynamic_imports": dynamic_imports,
        "np_load_sites": np_load_sites,
        "ctypes_load_sites": ctypes_load_sites,
        "single_cdll_in_spawned_child_only": single_cdll,
        "posthoc_only_np_load": single_npload,
        "solver_side_leaks": solver_side_leaks,
        "pass": passed,
    }


def check_review(pkg_dir: Path | str, review_sha: str) -> bool:
    if not review_sha or not HEX64.match(review_sha):
        raise GuardError("--require-review-sha256 missing or not 64 lowercase hex")
    p = Path(pkg_dir) / REVIEW_NAME
    if not p.is_file() or p.is_symlink():
        raise GuardError("Independent readiness review missing: %s" % p)
    if sha256_file(p) != review_sha:
        raise GuardError("Review SHA-256 mismatch")
    lines = [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines()]
    verdict_lines = [ln for ln in lines if ln.startswith("VERDICT:")]
    if HOLD_VERDICT_LINE in verdict_lines:
        raise GuardError("Review contains HOLD verdict")
    for _tag, prior in PRIOR_VERDICT_LINES:
        if prior in verdict_lines:
            raise GuardError("Review contains stale prior verdict token: %s" % prior)
    if verdict_lines.count(CLEAR_VERDICT_LINE) != 1 or len(verdict_lines) != 1:
        raise GuardError("Review must contain exactly one standalone %s" % CLEAR_VERDICT_LINE)
    return True


def check_manifest(pkg_dir: Path | str, repo_root: Path | str, manifest_sha: str) -> dict:
    if not manifest_sha or not HEX64.match(manifest_sha):
        raise GuardError("--require-manifest-sha256 missing or not 64 lowercase hex")
    p = Path(pkg_dir) / MANIFEST_NAME
    if not p.is_file() or p.is_symlink():
        raise GuardError("Manifest missing")
    if sha256_file(p) != manifest_sha:
        raise GuardError("Manifest SHA-256 mismatch")
    man = strict_json_load(p)
    names = [e["name"] for e in man["package_files"]]
    if sorted(names) != sorted(PACKAGE_FILES):
        raise GuardError("Manifest package file list mismatch")
    for e in man["package_files"]:
        fp = Path(pkg_dir) / e["name"]
        if not fp.is_file() or fp.is_symlink() or sha256_file(fp) != e["sha256"] or fp.stat().st_size != e["bytes"]:
            raise GuardError("Package file changed since manifest: %s" % e["name"])
    verify_immutable_upstream_pins(repo_root)
    return man


def preflight_execute(pkg_dir: Path | str, repo_root: Path | str, review_sha: str, manifest_sha: str) -> dict:
    pkg = Path(pkg_dir)
    if (pkg / "results").exists():
        raise GuardError("results/ already exists; refusing overwrite/retry")
    check_review(pkg, review_sha)
    man = check_manifest(pkg, repo_root, manifest_sha)
    if not abi_check_v2(pkg, repo_root)["pass"]:
        raise GuardError("V2 ABI check failed")
    if not check_firewall_and_ast()["pass"]:
        raise GuardError("AST firewall check failed")
    return man


def guard_selftest(repo_root: Path | str) -> dict:
    out = {}
    with tempfile.TemporaryDirectory(prefix="cp115b_guard_") as td_s:
        td = Path(td_s)
        (td / "results").mkdir()
        try:
            preflight_execute(td, repo_root, "a" * 64, "b" * 64)
            out["refuses_existing_results"] = False
        except GuardError:
            out["refuses_existing_results"] = True
        (td / "results").rmdir()

        try:
            check_review(td, "a" * 64)
            out["refuses_missing_review"] = False
        except GuardError:
            out["refuses_missing_review"] = True

        rp = td / REVIEW_NAME
        for key, txt in (
            ("refuses_hold", HOLD_VERDICT_LINE + "\n"),
            ("refuses_hold_plus_clear", HOLD_VERDICT_LINE + "\n" + CLEAR_VERDICT_LINE + "\n"),
            ("refuses_dup_clear", CLEAR_VERDICT_LINE + "\n" + CLEAR_VERDICT_LINE + "\n"),
        ):
            rp.write_text(txt, encoding="utf-8")
            try:
                check_review(td, sha256_file(rp))
                out[key] = False
            except GuardError:
                out[key] = True

        for tag, prior in PRIOR_VERDICT_LINES:
            rp.write_text(prior + "\n", encoding="utf-8")
            try:
                check_review(td, sha256_file(rp))
                out["refuses_prior_" + tag] = False
            except GuardError:
                out["refuses_prior_" + tag] = True

        rp.write_text("# Review\n\n" + CLEAR_VERDICT_LINE + "\n", encoding="utf-8")
        try:
            check_review(td, "f" * 64)
            out["refuses_wrong_review_sha"] = False
        except GuardError:
            out["refuses_wrong_review_sha"] = True
        out["accepts_clear_review"] = check_review(td, sha256_file(rp))

        (td / MANIFEST_NAME).write_text("{}\n", encoding="utf-8")
        try:
            check_manifest(td, repo_root, "e" * 64)
            out["refuses_wrong_manifest_sha"] = False
        except GuardError:
            out["refuses_wrong_manifest_sha"] = True

        b = SolverBudget(CAPS["max_solver_calls"])
        for _ in range(CAPS["max_solver_calls"]):
            b.consume()
        try:
            b.consume()
            out["refuses_over_cap"] = False
        except GuardError:
            out["refuses_over_cap"] = True
    return out


# ---------------------------------------------------------------------------
# Visualization (Terminal Comparison + Numerical/Speedup Summary PNGs)
# ---------------------------------------------------------------------------
def _mpl():
    os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mpl_cp115b_r2"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def _fmt_f(v, fmt: str = ".3f", default: str = "NA") -> str:
    if v is None:
        return default
    try:
        f = float(v)
        return format(f, fmt) if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def hillshade(z: np.ndarray, dx: float = DX, az_deg: float = 315.0, alt_deg: float = 45.0) -> np.ndarray:
    gy, gx = np.gradient(np.asarray(z, dtype=np.float64), dx)
    az = math.radians(az_deg)
    alt = math.radians(alt_deg)
    slp = np.arctan(np.hypot(gx, gy))
    asp = np.arctan2(-gx, gy)
    hs = np.sin(alt) * np.cos(slp) + np.cos(alt) * np.sin(slp) * np.cos(az - asp)
    return np.clip(hs, 0.0, 1.0)


def render_comparison_png(
    out_path: Path,
    eta_strang: np.ndarray,
    H_strang: np.ndarray,
    eta_e0: np.ndarray,
    H_e0: np.ndarray,
    obs_dem: np.ndarray,
    rec_strang: dict,
    ev: dict,
) -> None:
    plt = _mpl()
    fig, axes = plt.subplots(2, 3, figsize=(16.8, 10.2), dpi=130)
    jump_s = _fmt_f(ev["P0_G3_detail"].get("strang_max_H_jump_m"), ".3f")
    fig.suptitle(
        "CP115-B R2 / PERM_4A-0: Coast Range T2-P1 FSAL-Strang (v2) vs Certified E0_LOCKED vs Elder Creek 3DEP (DEV_ONLY)\n"
        f"Verdict={ev['verdict']} ({ev['branch']}) | max_H(250->125) jump={jump_s} m "
        f"(vs LT {CERTIFIED_LT_T2_BASELINES['LT_max_H_jump_m']:.3f} m)",
        fontsize=11, fontweight="bold", y=0.985,
    )

    ny_s, nx_s = eta_strang.shape
    ny_o, nx_o = obs_dem.shape
    ext_sim = [0.0, nx_s * DX / 1000.0, 0.0, ny_s * DY / 1000.0]
    ext_obs = [0.0, nx_o * DX / 1000.0, 0.0, ny_o * DY / 1000.0]
    rsub_s = _fmt_f(rec_strang.get("R_sub1_m"), ".1f")
    eiso_s = _fmt_f(rec_strang.get("E_grid_iso"), ".2f")
    for ax, arr, ext_p, ttl in (
        (axes[0, 0], eta_strang, ext_sim, f"T2-P1 FSAL-Strang (v2, 4T)\nR_sub1={rsub_s} m, E_iso={eiso_s}"),
        (axes[0, 1], eta_e0, ext_sim, f"Certified E0_LOCKED (Lie-Trotter)\nR_sub1={CERTIFIED_LT_T2_BASELINES['T2_P1_R_sub1_m']:.1f} m, E_iso={CERTIFIED_LT_T2_BASELINES['T2_P1_E_grid_iso']:.2f}"),
        (axes[0, 2], obs_dem - float(np.min(obs_dem)), ext_obs, f"Measured Elder Creek 3DEP (DEV_ONLY)\natt105d2 (955ff7d6...), {ext_obs[1]:.2f}x{ext_obs[3]:.3f} km @ 25 m"),
    ):
        im = ax.imshow(arr, cmap="terrain", vmin=0.0, vmax=900.0, origin="lower", extent=ext_p, aspect="equal")
        ax.imshow(hillshade(arr), cmap="gray", alpha=0.35, origin="lower", extent=ext_p, aspect="equal")
        ax.set_title(ttl, fontsize=9.5)
        ax.set_xlabel("x (km)")
        ax.set_ylabel("y (km)")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03, label="Rel. Elev (m)")

    im_hs = axes[1, 0].imshow(H_strang, cmap="YlGnBu", vmin=0.0, vmax=1.8, origin="lower", extent=ext_sim, aspect="equal")
    axes[1, 0].set_title(f"FSAL-Strang Alluvium H (m)\nmax={float(np.max(H_strang)):.3f}, mean={float(np.mean(H_strang)):.3f}", fontsize=9.5)
    axes[1, 0].set_xlabel("x (km)")
    axes[1, 0].set_ylabel("y (km)")
    fig.colorbar(im_hs, ax=axes[1, 0], fraction=0.046, pad=0.03, label="H (m)")

    diff_e = eta_strang - eta_e0
    vlim = max(1.0, float(np.percentile(np.abs(diff_e), 99.0)))
    im_de = axes[1, 1].imshow(diff_e, cmap="RdBu_r", vmin=-vlim, vmax=vlim, origin="lower", extent=ext_sim, aspect="equal")
    axes[1, 1].set_title(f"eta(Strang) - eta(E0_LOCKED) (m)\nRMS={float(np.sqrt(np.mean(diff_e**2))):.2f} m", fontsize=9.5)
    axes[1, 1].set_xlabel("x (km)")
    axes[1, 1].set_ylabel("y (km)")
    fig.colorbar(im_de, ax=axes[1, 1], fraction=0.046, pad=0.03, label="Delta eta (m)")

    # Slope CDF comparison
    ax_c = axes[1, 2]
    for arr, lbl, col, ls in (
        (eta_strang[1:-1, 1:-1], "T2-P1 FSAL-Strang (v2)", "#1f77b4", "-"),
        (eta_e0[1:-1, 1:-1], "T2-P1 E0_LOCKED (LT)", "#d62728", "--"),
        (obs_dem[1:-1, 1:-1], "Elder Creek ROI (DEV_ONLY)", "#2ca02c", ":"),
    ):
        gy, gx = np.gradient(arr, DX)
        s = np.sort(np.hypot(gx, gy).ravel())
        y = np.linspace(0.0, 1.0, s.size)
        ax_c.plot(s, y, label=lbl, color=col, linestyle=ls, linewidth=1.8)
    ax_c.set_xlim(0.0, 1.05)
    ax_c.set_ylim(0.0, 1.0)
    ax_c.set_xlabel("Gradient |grad eta| (m/m)")
    ax_c.set_ylabel("Empirical CDF")
    ax_c.set_title("Interior Slope Distribution Comparison (DEV_ONLY)", fontsize=9.5)
    ax_c.grid(alpha=0.3)
    ax_c.legend(fontsize=8.5, loc="lower right")

    fig.tight_layout(rect=[0.0, 0.01, 1.0, 0.93])
    fig.savefig(out_path, dpi=130)
    plt.close(fig)
    os.chmod(out_path, 0o644)


def render_summary_png(out_path: Path, arm_records: dict[str, dict], ev: dict) -> None:
    plt = _mpl()
    fig, axes = plt.subplots(2, 2, figsize=(15.0, 9.6), dpi=130)
    fig.suptitle(
        f"CP115-B R2 / PERM_4A-0 Numerical Verification & Speedup Summary — VERDICT: {ev['verdict']} ({ev['branch']})\n"
        "SYNTHETIC NUMERICAL VERIFICATION PANELS (A, C) STRICTLY SEPARATED FROM COAST RANGE DEV_ONLY PANELS (B, D)",
        fontsize=10.5, fontweight="bold", y=0.985,
    )

    # Panel A: P0-G1 Legacy Regression Parity
    ax = axes[0, 0]
    leg_ids = ["P0-LEG-FS-P1", "P0-LEG-NC1", "P0-LEG-T1-P1", "P0-LEG-T2-P1", "P0-LEG-T2-J0"]
    vals_e = [max(1e-17, float(ev["P0_G1_detail"].get(k, {}).get("max_abs_eta_m") or 0.0)) for k in leg_ids]
    vals_h = [max(1e-17, float(ev["P0_G1_detail"].get(k, {}).get("max_abs_H_m") or 0.0)) for k in leg_ids]
    x = np.arange(len(leg_ids))
    ax.bar(x - 0.18, vals_e, 0.35, label="max|eta_v2 - eta_E0|", color="#1f77b4")
    ax.bar(x + 0.18, vals_h, 0.35, label="max|H_v2 - H_E0|", color="#ff7f0e")
    ax.axhline(1e-13, color="#d62728", linestyle="--", label="P0-G1 Gate (1e-13 m)")
    ax.set_yscale("log")
    ax.set_ylim(1e-18, 1e-11)
    ax.set_xticks(x)
    ax.set_xticklabels([k.replace("P0-LEG-", "") for k in leg_ids], fontsize=8.5)
    ax.set_ylabel("Max Abs Diff (m, floor 1e-17)")
    ax.set_title(f"P0-G1: Legacy Lock vs E0_LOCKED ({'PASS' if ev['gates']['P0_G1'] else 'FAIL'})", fontsize=9.5)
    ax.grid(alpha=0.3, axis="y")
    ax.legend(fontsize=8)

    # Panel B: P0-G2 OpenMP & P=4 Speedups
    ax = axes[0, 1]
    g2 = ev["P0_G2_detail"]
    labels = ["240 Diff 4T", "240 Diff 8T", "320 Diff 4T", "320 Diff 8T", "240 Full 4T", "320 Full 4T", "Suite P=4"]
    sp_vals = [
        float(g2["grid_240"].get("diff_speedup_4t") or 0.0),
        float(g2["grid_240"].get("diff_speedup_8t") or 0.0),
        float(g2["grid_320"].get("diff_speedup_4t") or 0.0),
        float(g2["grid_320"].get("diff_speedup_8t") or 0.0),
        float(g2["grid_240"].get("full_speedup_4t") or 0.0),
        float(g2["grid_320"].get("full_speedup_4t") or 0.0),
        float(g2["p4_concurrent"].get("speedup") or 0.0),
    ]
    cols = ["#1f77b4", "#6baed6", "#2ca02c", "#74c476", "#ff7f0e", "#fd8d3c", "#9467bd"]
    ax.bar(np.arange(len(labels)), sp_vals, color=cols)
    ax.axhline(2.5, color="#1f77b4", linestyle="--", label="Diff Kernel Gate (>=2.5x)")
    ax.axhline(1.15, color="#ff7f0e", linestyle=":", label="Full-Step Gate (>=1.15x)")
    ax.set_xticks(np.arange(len(labels)))
    ax.set_xticklabels(labels, rotation=22, ha="right", fontsize=8)
    ax.set_ylabel("Wall-Time Speedup (x)")
    ax.set_title(f"P0-G2: Deterministic OpenMP (0.0 m) & P=4 ({'PASS' if ev['gates']['P0_G2'] else 'FAIL'})", fontsize=9.5)
    ax.grid(alpha=0.3, axis="y")
    ax.legend(fontsize=8)

    # Panel C: P0-G3 Smooth H > 0 Controlled Convergence (SYNTHETIC)
    ax = axes[1, 0]
    cv = ev["P0_G3_detail"]["smooth_Hpos_conv"]
    dts = [500.0, 250.0]
    lt_j = [float(cv.get("lt_L2_500_250") or 1e-6), float(cv.get("lt_L2_250_125") or 1e-6)]
    st_j = [float(cv.get("strang_L2_500_250") or 1e-6), float(cv.get("strang_L2_250_125") or 1e-6)]
    ax.loglog(dts, lt_j, "o--", color="#d62728", label=f"Lie-Trotter (p_eff={_fmt_f(cv.get('lt_p_eff_Hpos_L2'), '.2f')})")
    ax.loglog(dts, st_j, "s-", color="#1f77b4", label=f"FSAL-Strang (p_eff={_fmt_f(cv.get('strang_p_eff_Hpos_L2'), '.2f')} >= 1.5)")
    ax.set_xlabel("Coarse dt in Pair (yr)")
    ax.set_ylabel("||H(dt) - H(dt/2)||_2 on H>0.05 m (m)")
    ax.set_title("P0-G3a: SYNTHETIC_NUMERICAL_VERIFICATION — NOT FIELD ERROR!", fontsize=9.2)
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8.5)

    # Panel D: P0-G3b Coast Range max_H jump reduction & G3 drifts (DEV_ONLY)
    ax = axes[1, 1]
    g3 = ev["P0_G3_detail"]
    dr = g3.get("macro_rel_drifts") or {}
    m_keys = ["s50", "k_sn_050_m", "p95_minus_p05_m", "R_sub1_m", "HI", "s90", "Dd_km_per_km2"]
    m_vals = [100.0 * float(dr.get(k) or 0.0) for k in m_keys]
    ax.bar(np.arange(len(m_keys)), m_vals, color=["#1f77b4"] * 3 + ["#7f7f7f"] * 4)
    ax.axhline(2.5, color="#1f77b4", linestyle="--", label="Core-3 Gate (<=2.5%)")
    ax.axhline(5.0, color="#d62728", linestyle=":", label="All-6 Gate (<=5.0%)")
    ax.set_xticks(np.arange(len(m_keys)))
    ax.set_xticklabels(["s50", "k_sn", "p95-05", "R_sub1", "HI", "s90", "Dd"], fontsize=8.5)
    ax.set_ylabel("T2-P1 vs T2-P1-DT Rel. Drift (%)")
    ax.set_title(
        f"P0-G3b (DEV_ONLY): max_H Jump Red.={_fmt_f(g3.get('max_H_jump_reduction_factor'), '.2f')}x (>=1.5x)",
        fontsize=9.2,
    )
    ax.grid(alpha=0.3, axis="y")
    ax.legend(fontsize=8)

    fig.tight_layout(rect=[0.0, 0.01, 1.0, 0.92])
    fig.savefig(out_path, dpi=130)
    plt.close(fig)
    os.chmod(out_path, 0o644)


# ---------------------------------------------------------------------------
# Output Writers & Full Bounded Execution Pipeline (`execute`)
# ---------------------------------------------------------------------------
def _write_csv(path: Path, cols: list[str], rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols})
    os.chmod(path, 0o644)


def _summarize_arm(arm: dict, res: dict) -> tuple[dict, np.ndarray | None, np.ndarray | None]:
    cfg = arm["cfg"]
    ny, nx = int(cfg["ny"]), int(cfg["nx"])
    diag = res.get("diag") if isinstance(res.get("diag"), dict) else {}
    eta2d = H2d = None
    finite_ok = False
    if res.get("ok"):
        eta2d = np.asarray(res["eta"], dtype=np.float64).reshape(ny, nx)
        H2d = np.asarray(res["H"], dtype=np.float64).reshape(ny, nx)
        finite_ok = bool(np.all(np.isfinite(eta2d)) and np.all(np.isfinite(H2d)))
    w_diff = finite_or_none(diag.get("wall_diff_s"))
    w_fluv = finite_or_none(diag.get("wall_fluvial_s"))
    w_tot = finite_or_none(diag.get("wall_total_s"))
    f_diff = (w_diff / w_tot) if (w_diff is not None and w_tot and w_tot > 0.0) else None
    sinfo = res.get("snap_info") or {}
    rec = {
        "arm_num": arm["arm_num"],
        "arm_id": arm["arm_id"],
        "group": arm["group"],
        "row_domain": arm["row_domain"],
        "checkpoint": CHECKPOINT,
        "attempt": EXEC_ATTEMPT,
        "perm_scope": PERM_SCOPE,
        "nx": nx,
        "ny": ny,
        "n_steps": int(cfg["n_steps"]),
        "duration_yr": float(cfg["duration_yr"]),
        "dt_yr": float(cfg["duration_yr"]) / float(cfg["n_steps"]),
        "record_stride": int(cfg["record_stride"]),
        "strang_split": int(cfg["strang_split"]),
        "omp_threads": int(cfg["omp_threads"]),
        "rc": res.get("rc"),
        "diag_ok": diag.get("ok"),
        "finite_ok": finite_ok,
        "cum_rel_mass_residual": finite_or_none(diag.get("cumulative_rel_mass_residual")),
        "max_step_rel_mass_residual": finite_or_none(diag.get("max_step_rel_mass_residual")),
        "total_diff_substeps": diag.get("total_diff_substeps"),
        "n_4nb_gt_Sc": compute_steep_slope_count(eta2d, float(cfg["dx"]), float(cfg["dy"]), float(cfg["S_crit"])) if finite_ok else None,
        "max_slope_final": finite_or_none(diag.get("max_slope_final")),
        "mean_H_final_m": finite_or_none(diag.get("mean_H_final")),
        "max_H_final_m": finite_or_none(diag.get("max_H_final")),
        "H_ch_med_m": None,
        "snapshots_written": diag.get("snapshots_written"),
        "snap_step0_eta_diff_m": sinfo.get("snap_step0_eta_max_diff_m"),
        "snap_step0_H_diff_m": sinfo.get("snap_step0_H_max_diff_m"),
        "snap_terminal_eta_diff_m": sinfo.get("snap_terminal_eta_max_diff_m"),
        "snap_terminal_H_diff_m": sinfo.get("snap_terminal_H_max_diff_m"),
        "wall_diff_s": w_diff,
        "wall_fluvial_s": w_fluv,
        "wall_total_s": w_tot,
        "child_wall_s": finite_or_none(res.get("child_wall_s")),
        "f_diff": f_diff,
        "max_abs_eta_vs_ref_m": None,
        "max_abs_H_vs_ref_m": None,
        "R_sub1_m": None, "p95_minus_p05_m": None, "HI": None, "s50": None, "s90": None,
        "Dd_km_per_km2": None, "k_sn_050_m": None,
        "W1_slope_vs_M_BASIN": None, "W1_slope_vs_EC_AB": None,
        "E_grid_iso": None, "psd_beta_2d_200_1000": None,
    }
    return rec, eta2d, H2d


def execute_suite(
    out_root: Path | str,
    repo_root: Path | str,
    lib_abs: str,
    lib_sha: str,
    solver=None,
    concurrent_executor=None,
) -> dict:
    """Execute the 27-call bounded offline PERM_4A-0 suite cleanly in 2 causal phases:
    Phase 1 runs ALL 27 solver calls BEFORE Phase 2 loads att105d2 & certified reference .npz files."""
    t_suite_start = time.perf_counter()
    res_dir = Path(out_root) / "results"
    if res_dir.exists():
        raise GuardError("results/ already exists")
    res_dir.mkdir(parents=True, exist_ok=False)

    budget = SolverBudget(CAPS["max_solver_calls"])
    arm_records: dict[str, dict] = {}
    arrays_cache: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    failures: list[dict] = []

    def _run_one(arm: dict) -> dict:
        budget.consume()
        if time.perf_counter() - t_suite_start > CAPS["total_wall_s"]:
            raise GuardError("Total suite wall cap exceeded")
        R0 = build_ic_for_arm(arm)
        if solver is not None:
            return solver(arm, R0)
        return run_v2_in_child(lib_abs, lib_sha, repo_root, arm["cfg"], R0, timeout_s=CAPS["per_call_wall_s"])

    # Phase 1A: Group 1 Legacy (5 certified points, P=4 concurrent!)
    leg_arms = [a for a in SUITE_ARMS if a["group"] == "P0_G1_LEGACY"]
    t_leg0 = time.perf_counter()
    if solver is not None:
        for a in leg_arms:
            res = _run_one(a)
            rec, e2, h2 = _summarize_arm(a, res)
            arm_records[a["arm_id"]] = rec
            if e2 is not None:
                arrays_cache[a["arm_id"]] = (e2, h2)
            else:
                failures.append({"arm_num": a["arm_num"], "arm_id": a["arm_id"], "stage": "solver", "reason": str(res.get("error")), "detail": ""})
    else:
        for _ in leg_arms:
            budget.consume()
        work = [
            (a["arm_id"], lib_abs, lib_sha, str(repo_root), a["cfg"], build_ic_for_arm(a), CAPS["per_call_wall_s"])
            for a in leg_arms
        ]
        arm_map = {a["arm_id"]: a for a in leg_arms}
        with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
            futs = [pool.submit(_run_concurrent_worker, w) for w in work]
            for fut in as_completed(futs):
                aid, res = fut.result()
                a = arm_map[aid]
                rec, e2, h2 = _summarize_arm(a, res)
                arm_records[aid] = rec
                if e2 is not None:
                    arrays_cache[aid] = (e2, h2)
                else:
                    failures.append({"arm_num": a["arm_num"], "arm_id": aid, "stage": "solver", "reason": str(res.get("error")), "detail": ""})
    leg_batch_wall_s = time.perf_counter() - t_leg0

    # Phase 1B: Groups 2A, 2B, 3A, 3B (strictly sequential P=1 for clean timing!)
    for grp in ("P0_G2_OMP_240", "P0_G2_OMP_320", "P0_G3_CONV_LT", "P0_G3_CONV_STR", "P0_G3_COAST_RANGE"):
        for a in [x for x in SUITE_ARMS if x["group"] == grp]:
            res = _run_one(a)
            rec, e2, h2 = _summarize_arm(a, res)
            arm_records[a["arm_id"]] = rec
            if e2 is not None:
                arrays_cache[a["arm_id"]] = (e2, h2)
            else:
                failures.append({"arm_num": a["arm_num"], "arm_id": a["arm_id"], "stage": "solver", "reason": str(res.get("error")), "detail": ""})

    # Phase 1C: Group 2C Suite-Level P=4 Sequential vs Concurrent Determinism & Speedup
    p4_seq_arms = [a for a in SUITE_ARMS if a["group"] == "P0_G2_P4_SEQ"]
    p4_conc_arms = [a for a in SUITE_ARMS if a["group"] == "P0_G2_P4_CONC"]
    t_s0 = time.perf_counter()
    for a in p4_seq_arms:
        res = _run_one(a)
        rec, e2, h2 = _summarize_arm(a, res)
        arm_records[a["arm_id"]] = rec
        if e2 is not None:
            arrays_cache[a["arm_id"]] = (e2, h2)
        else:
            failures.append({"arm_num": a["arm_num"], "arm_id": a["arm_id"], "stage": "solver", "reason": str(res.get("error")), "detail": ""})
    p4_seq_wall_s = time.perf_counter() - t_s0

    t_c0 = time.perf_counter()
    if solver is not None:
        for a in p4_conc_arms:
            res = _run_one(a)
            rec, e2, h2 = _summarize_arm(a, res)
            arm_records[a["arm_id"]] = rec
            if e2 is not None:
                arrays_cache[a["arm_id"]] = (e2, h2)
            else:
                failures.append({"arm_num": a["arm_num"], "arm_id": a["arm_id"], "stage": "solver", "reason": str(res.get("error")), "detail": ""})
    else:
        for _ in p4_conc_arms:
            budget.consume()
        work = [
            (a["arm_id"], lib_abs, lib_sha, str(repo_root), a["cfg"], build_ic_for_arm(a), CAPS["per_call_wall_s"])
            for a in p4_conc_arms
        ]
        arm_map = {a["arm_id"]: a for a in p4_conc_arms}
        with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
            futs = [pool.submit(_run_concurrent_worker, w) for w in work]
            for fut in as_completed(futs):
                aid, res = fut.result()
                a = arm_map[aid]
                rec, e2, h2 = _summarize_arm(a, res)
                arm_records[aid] = rec
                if e2 is not None:
                    arrays_cache[aid] = (e2, h2)
                else:
                    failures.append({"arm_num": a["arm_num"], "arm_id": aid, "stage": "solver", "reason": str(res.get("error")), "detail": ""})
    p4_conc_wall_s = time.perf_counter() - t_c0

    # Phase 2: Post-hoc evaluation AFTER all 27 solver calls have completed!
    assets = _load_frozen_posthoc_assets_readonly(repo_root)

    # 2A. Legacy parity vs frozen certified E0_LOCKED terminal .npz files
    for a in leg_arms:
        aid = a["arm_id"]
        if aid in arrays_cache:
            e2, h2 = arrays_cache[aid]
            ref = assets["ref_npzs"][a["ref_npz_key"]]
            arm_records[aid]["max_abs_eta_vs_ref_m"] = float(np.max(np.abs(e2 - ref["eta"])))
            arm_records[aid]["max_abs_H_vs_ref_m"] = float(np.max(np.abs(h2 - ref["H"])))

    # 2B. OpenMP determinism diffs (4T and 8T vs 1T)
    for id1, id4, id8 in (("P0-OMP-240-1T", "P0-OMP-240-4T", "P0-OMP-240-8T"), ("P0-OMP-320-1T", "P0-OMP-320-4T", "P0-OMP-320-8T")):
        if id1 in arrays_cache:
            e1, h1 = arrays_cache[id1]
            arm_records[id1]["max_abs_eta_vs_ref_m"] = 0.0
            arm_records[id1]["max_abs_H_vs_ref_m"] = 0.0
            for idx_t in (id4, id8):
                if idx_t in arrays_cache:
                    et, ht = arrays_cache[idx_t]
                    arm_records[idx_t]["max_abs_eta_vs_ref_m"] = float(np.max(np.abs(et - e1)))
                    arm_records[idx_t]["max_abs_H_vs_ref_m"] = float(np.max(np.abs(ht - h1)))

    # 2C. P=4 concurrent vs sequential determinism + speedup
    p4_max_e, p4_max_h = 0.0, 0.0
    for sfx in ("A", "B", "C", "D"):
        sid, cid = f"P0-P4-SEQ-{sfx}", f"P0-P4-CONC-{sfx}"
        if sid in arrays_cache and cid in arrays_cache:
            es, hs = arrays_cache[sid]
            ec, hc = arrays_cache[cid]
            de = float(np.max(np.abs(ec - es)))
            dh = float(np.max(np.abs(hc - hs)))
            arm_records[cid]["max_abs_eta_vs_ref_m"] = de
            arm_records[cid]["max_abs_H_vs_ref_m"] = dh
            p4_max_e = max(p4_max_e, de)
            p4_max_h = max(p4_max_h, dh)
    p4_timing = {
        "seq_wall_s": p4_seq_wall_s,
        "conc_wall_s": p4_conc_wall_s,
        "speedup": (p4_seq_wall_s / p4_conc_wall_s) if p4_conc_wall_s > 0.0 else 0.0,
        "max_abs_eta_m": p4_max_e,
        "max_abs_H_m": p4_max_h,
        "legacy_batch_p4_wall_s": leg_batch_wall_s,
        "legacy_sum_child_wall_s": sum(float(arm_records[a["arm_id"]].get("child_wall_s") or 0.0) for a in leg_arms),
    }

    # 2D. Controlled Smooth Interior H > 0 Convergence Summary (SYNTHETIC_NUMERICAL_VERIFICATION)
    def _conv_stats(ids3):
        if not all(i in arrays_cache for i in ids3):
            return {}
        hs = [arrays_cache[i][1] for i in ids3]
        mask = (hs[0] > 0.05) & (hs[1] > 0.05) & (hs[2] > 0.05)
        n_pos = int(np.sum(mask))
        d12 = float(np.linalg.norm(hs[0][mask] - hs[1][mask])) if n_pos > 0 else None
        d23 = float(np.linalg.norm(hs[1][mask] - hs[2][mask])) if n_pos > 0 else None
        peff = math.log2(d12 / d23) if (d12 and d23 and d23 > 0.0) else None
        mh = [float(np.max(h)) for h in hs]
        peff_mh = math.log2(abs(mh[0] - mh[1]) / max(1e-15, abs(mh[1] - mh[2]))) if abs(mh[1] - mh[2]) > 0 else None
        return {"n_pos_cells": n_pos, "L2_500_250": d12, "L2_250_125": d23, "p_eff_Hpos_L2": peff, "maxH_triplet": mh, "p_eff_maxH": peff_mh}

    lt_c = _conv_stats(["P0-CONV-LT-500", "P0-CONV-LT-250", "P0-CONV-LT-125"])
    st_c = _conv_stats(["P0-CONV-STR-500", "P0-CONV-STR-250", "P0-CONV-STR-125"])
    conv_summary = {
        "epistemic_label": "SYNTHETIC_NUMERICAL_VERIFICATION — NOT FIELD ERROR!",
        "lt_L2_500_250": lt_c.get("L2_500_250"),
        "lt_L2_250_125": lt_c.get("L2_250_125"),
        "lt_p_eff_Hpos_L2": lt_c.get("p_eff_Hpos_L2"),
        "lt_p_eff_maxH": lt_c.get("p_eff_maxH"),
        "strang_n_pos_cells": st_c.get("n_pos_cells"),
        "strang_L2_500_250": st_c.get("L2_500_250"),
        "strang_L2_250_125": st_c.get("L2_250_125"),
        "strang_p_eff_Hpos_L2": st_c.get("p_eff_Hpos_L2"),
        "strang_p_eff_maxH": st_c.get("p_eff_maxH"),
    }

    # 2E. Full CP114 Coast Range DEV_ONLY morphometrics on 240x240 Strang runs
    for aid in ("P0-OMP-240-1T", "P0-OMP-240-4T", "P0-OMP-240-8T", "P0-STR-T2-P1-SNAPS", "P0-STR-T2-P1-DT"):
        if aid not in arrays_cache:
            continue
        eta2d, H2d = arrays_cache[aid]
        topo = d8_topology(eta2d, dx=DX)
        intr = np.zeros_like(eta2d, dtype=bool)
        intr[1:-1, 1:-1] = True
        ch = intr & (topo["A_m2"] >= 0.10e6)
        arm_records[aid]["H_ch_med_m"] = float(np.median(H2d[ch])) if np.any(ch) else 0.0
        emerg = extract_emergent_closed_catchments(eta2d, topo, dx=DX)
        st, _zn, slp = compute_catchment_morphometrics(eta2d, topo, emerg["union_mask"], emerg["selected_masks"], dx=DX)
        hyg = compute_spectral_hygiene(eta2d[1:-1, 1:-1], dx=DX)
        r = arm_records[aid]
        r["R_sub1_m"] = emerg["R_sub1_m"]
        r["p95_minus_p05_m"] = st["p95_minus_p05_m"]
        r["HI"] = st["HI"]
        r["s50"] = st["s50"]
        r["s90"] = st["s90"]
        r["Dd_km_per_km2"] = st["Dd_km_per_km2"]
        r["k_sn_050_m"] = st["k_sn_050_m"]
        r["W1_slope_vs_M_BASIN"] = w1_distance_1d(slp, assets["targets"]["M_BASIN"]["slope"]) if slp.size > 0 else None
        r["W1_slope_vs_EC_AB"] = w1_distance_1d(slp, assets["targets"]["EC_NEIGHBORS_AB"]["slope"]) if slp.size > 0 else None
        r["E_grid_iso"] = hyg["E_grid_iso"]
        r["psd_beta_2d_200_1000"] = hyg["psd_beta_2d_200_1000"]

    ev = evaluate_perm4a0_suite(arm_records, p4_timing, conv_summary, g0_ok=(len(failures) == 0))

    # Save compact terminal .npz for key Strang runs & write CSV/JSON/PNG outputs
    for aid in ("P0-OMP-240-4T", "P0-STR-T2-P1-SNAPS", "P0-STR-T2-P1-DT"):
        if aid in arrays_cache:
            e2, h2 = arrays_cache[aid]
            npz_p = res_dir / f"cp115b_r2_{aid}_terminal_eta_H.npz"
            np.savez_compressed(npz_p, eta=e2, H=h2)
            os.chmod(npz_p, 0o644)

    rows = []
    for a in SUITE_ARMS:
        r = dict(arm_records[a["arm_id"]])
        r["suite_verdict"] = ev["verdict"]
        r["suite_branch"] = ev["branch"]
        rows.append(r)

    _write_csv(res_dir / LEDGER_CSV_NAME, LEDGER_CSV_COLS, rows)
    _write_csv(res_dir / FAILURES_CSV_NAME, FAIL_COLS, failures)

    if "P0-OMP-240-4T" in arrays_cache:
        e_st, h_st = arrays_cache["P0-OMP-240-4T"]
        ref_t2 = assets["ref_npzs"]["ref_npz_cp114_T2_P1"]
        render_comparison_png(
            res_dir / COMPARISON_PNG_NAME,
            e_st, h_st, ref_t2["eta"], ref_t2["H"], assets["obs_25m"],
            arm_records["P0-OMP-240-4T"], ev,
        )
    render_summary_png(res_dir / SUMMARY_PNG_NAME, arm_records, ev)

    total_bytes = sum(p.stat().st_size for p in res_dir.rglob("*") if p.is_file())
    summary = {
        "schema": "cp115b_r2_perm4a0_run_summary_v1",
        "checkpoint": CHECKPOINT,
        "attempt_prereg": PREREG_ATTEMPT,
        "attempt": EXEC_ATTEMPT,
        "perm_scope": PERM_SCOPE,
        "public_scope_id": PUBLIC_SCOPE_ID,
        "banner": BANNER,
        "solver_calls_used": budget.used,
        "suite_wall_s": time.perf_counter() - t_suite_start,
        "results_total_bytes": total_bytes,
        "failures": failures,
        "protocol_evaluation": ev,
        "arms": rows,
    }
    sum_p = res_dir / SUMMARY_JSON_NAME
    sum_p.write_text(dumps_strict(summary), encoding="utf-8")
    os.chmod(sum_p, 0o644)
    return summary


# ---------------------------------------------------------------------------
# Offline Readiness Check (`readiness-check`, 0 real suite calls!)
# ---------------------------------------------------------------------------
def readiness_check(pkg_dir: Path | str, repo_root: Path | str) -> dict:
    pkg = Path(pkg_dir)
    repo = Path(repo_root)
    gates = {}

    gates["01_results_absent"] = {"pass": not (pkg / "results").exists()}
    gates["02_no_compiled_binaries_in_pkg"] = {
        "pass": not any(p.suffix in (".dylib", ".so", ".o", ".dll") for p in pkg.rglob("*") if p.is_file())
    }
    gates["03_no_pycache_or_pyc"] = {
        "pass": not any(p.name == "__pycache__" or p.suffix == ".pyc" for p in pkg.rglob("*"))
    }
    gates["04_immutable_upstream_pins"] = verify_immutable_upstream_pins(repo)
    gates["05_v2_abi_zero_shift"] = abi_check_v2(pkg, repo)
    gates["06_mece_16_router"] = mece_16_exhaustive_check()
    gates["07_firewall_and_ast"] = check_firewall_and_ast(pkg / RUNNER_NAME)
    gs = guard_selftest(repo)
    gates["08_guard_selftest"] = {"pass": all(gs.values()), "checks": gs}

    # Check out-of-tree compile with -Wall -Wextra -Werror into temp build dir and clean up!
    import sys as _sys
    if str(pkg) not in _sys.path:
        _sys.path.insert(0, str(pkg))
    import build_space_lem_v2 as B
    with tempfile.TemporaryDirectory(prefix="cp115b_rc_build_") as bdir:
        lib_p = B.ensure_library_v2(force_rebuild=True, build_dir=bdir, src_cpp=pkg / SRC_V2_NAME)
        lib_ok = lib_p.is_file() and lib_p.stat().st_size > 20000
        lib_sha = sha256_file(lib_p) if lib_ok else ""
    gates["09_out_of_tree_werror_build"] = {"pass": lib_ok, "lib_sha256_prefix": lib_sha[:12]}

    # Spec, Design, Manifest parity & hygiene scans
    all_pkg_paths = [pkg / fn for fn in PACKAGE_FILES + [MANIFEST_NAME] if (pkg / fn).is_file()]
    priv_hits = privacy_scan(all_pkg_paths)
    deny_hits = denylist_scan(all_pkg_paths)
    gates["10_privacy_and_denylist_zero"] = {
        "pass": (len(priv_hits) == 0 and len(deny_hits) == 0),
        "privacy_hits": priv_hits,
        "denylist_hits": deny_hits,
    }

    spec_p = pkg / SPEC_NAME
    des_p = pkg / DESIGN_NAME
    man_p = pkg / MANIFEST_NAME
    sd_ok = False
    if spec_p.is_file() and des_p.is_file() and man_p.is_file():
        spec = strict_json_load(spec_p)
        des_txt = des_p.read_text(encoding="utf-8")
        man = strict_json_load(man_p)
        sd_ok = (
            spec.get("checkpoint") == CHECKPOINT
            and spec.get("attempt_prereg") == PREREG_ATTEMPT
            and spec.get("public_scope_id") == PUBLIC_SCOPE_ID
            and len(spec.get("arms", [])) == len(SUITE_ARMS)
            and CLEAR_VERDICT_LINE in des_txt
            and HOLD_VERDICT_LINE in des_txt
            and man.get("n_immutable_upstream_pins") == len(IMMUTABLE_UPSTREAM_PINS)
            and sorted(e["name"] for e in man.get("package_files", [])) == sorted(PACKAGE_FILES)
            and all(sha256_file(pkg / e["name"]) == e["sha256"] for e in man["package_files"])
        )
    gates["11_spec_design_manifest_parity"] = {"pass": sd_ok}

    # Verify pink-noise IC hashes for all 4 grids (120, 200, 240, 320)
    ic_ok = True
    for n in (120, 200, 240, 320):
        _, meta = generate_pink_noise_s1(n, n)
        if meta["sha256"] != PINK_IC_SHAS_S1[n][0]:
            ic_ok = False
    gates["12_pink_noise_ic_hashes"] = {"pass": ic_ok}

    n_pass = sum(1 for g in gates.values() if g.get("pass"))
    n_tot = len(gates)
    return {
        "checkpoint": CHECKPOINT,
        "attempt": PREREG_ATTEMPT,
        "perm_scope": PERM_SCOPE,
        "n_gates_passed": n_pass,
        "n_gates_total": n_tot,
        "verdict": "READY_FOR_INDEPENDENT_REVIEW" if n_pass == n_tot else "NOT_READY",
        "gates": gates,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="CP115-B / PERM_4A-0 readiness & bounded execution runner")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("readiness-check", help="Run all 12 offline readiness gates (0 real suite calls)")
    p_ex = sub.add_parser("execute", help="Fail-closed bounded PERM_4A-0 execution (requires review + manifest SHA)")
    p_ex.add_argument("--require-review-sha256", required=True)
    p_ex.add_argument("--require-manifest-sha256", required=True)
    p_ex.add_argument("--build-dir", default=None)
    args = ap.parse_args(argv)

    pkg = default_pkg_dir()
    repo = default_repo_root()
    if args.cmd == "readiness-check":
        rep = readiness_check(pkg, repo)
        print(dumps_strict(rep))
        return 0 if rep["verdict"] == "READY_FOR_INDEPENDENT_REVIEW" else 1

    preflight_execute(pkg, repo, args.require_review_sha256, args.require_manifest_sha256)
    import sys as _sys
    if str(pkg) not in _sys.path:
        _sys.path.insert(0, str(pkg))
    import build_space_lem_v2 as B
    lib_p = B.ensure_library_v2(force_rebuild=True, build_dir=args.build_dir, src_cpp=pkg / SRC_V2_NAME)
    lib_sha = sha256_file(lib_p)
    summary = execute_suite(pkg, repo, str(lib_p), lib_sha)
    print(json.dumps({
        "verdict": summary["protocol_evaluation"]["verdict"],
        "branch": summary["protocol_evaluation"]["branch"],
        "gates": summary["protocol_evaluation"]["gates"],
        "solver_calls_used": summary["solver_calls_used"],
        "suite_wall_s": round(summary["suite_wall_s"], 2),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
