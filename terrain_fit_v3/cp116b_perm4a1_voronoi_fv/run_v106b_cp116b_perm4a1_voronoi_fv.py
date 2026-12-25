#!/usr/bin/env python3
"""
CP116-B / ATT-116-B -> ATT-116-C: PERM_4A-1 Standalone C++17 Voronoi-Delaunay
Finite-Volume SPACE 1.0 + Roering Engine (`space_lem_v2_fv.cpp`) Readiness & Runner.

SEPARATE PERM_4A-1 AUTHORIZATION (CP115A-R3-PERM4A0-1, Option 1:
PERM_4A-0 then PERM_4A-1 ONLY; anchored to CP115A_R3 46c55259..., R3 Review 141c6a66...,
and verified architecture CP116A_PERM4A1_VORONOI_FV_ARCHITECTURE.md e30ec559...)
— ISOLATED space_lem_v2_fv.cpp (0 NEW PHYSICAL PARAMETERS, 0 EXTERNAL C++ LIBS,
EXACT SHEWCHUK PREDICATES, BRIDSON POISSON-DISK + 2 LLOYD PASSES, EXACT CLIPPED VORONOI,
FSAL STRANG + RACE-FREE FIXED-BLOCK OPENMP) — IMMUTABLE space_lem.cpp (1239dfd5...),
E0_LOCKED (8196430a...), att105d2 (955ff7d6...), AND ALL PRIOR DIRECTORIES 100% UNTOUCHED
— SYNTHETIC_VERIFICATION_V1_V2 STRICTLY SEPARATED FROM COAST_RANGE_J0_DEV_ONLY
— G5 MORPHOMETRICS LOGGED STRICTLY AS NON-GATING DIAGNOSTIC (DECOUPLED PER R3 B2)
— ZERO RMSE/F1 COLUMNS.

Subcommands:
  readiness-check   Verify all 10 offline immutable pins, 4-struct ABI (736/40/128/96 B),
                    -Wall -Wextra -Werror -fno-fast-math out-of-tree build, MECE 32-state
                    router, guards, AST firewall, privacy/denylist, SPEC/DESIGN/MANIFEST
                    parity, 3-seed pink-noise IC SHAs, and absence of results/ (0 real calls).
  execute           Fail-closed bounded offline execution (20 calls, 0 retries) requiring
                    --require-review-sha256 and --require-manifest-sha256; refuses if
                    results/ already exists. Runs ALL 20 solver calls BEFORE post-hoc load
                    of frozen att105d2 & certified E0_LOCKED T2-ABL-J0 .npz baselines.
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
import tempfile
import time
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------------------
# Protocol identity, banners, authorization anchor & fail-closed constants
# ---------------------------------------------------------------------------
CHECKPOINT = "CP116-B"
PREREG_ATTEMPT = "ATT-116-B"
EXEC_ATTEMPT = "ATT-116-C"
PERM_SCOPE = "PERM_4A-1"
PROTOCOL_ID = "PROTOCOL_PERM4A1_VORONOI_FV_V1"
SCOPE_ID = "CP115A-R3-PERM4A0-1"

BANNER = (
    "PERM_4A-1 (CP116-B / ATT-116-B->C) — 0-PARAMETER STANDALONE VORONOI-DELAUNAY FV "
    "SPACE 1.0 + ROERING ENGINE (ISOLATED space_lem_v2_fv.cpp, FSAL STRANG + RACE-FREE OPENMP) "
    "— AUTHORIZED UNDER CP115A-R3-PERM4A0-1 (OPTION 1: 4A-0 -> 4A-1 ONLY) "
    "— E0_LOCKED (8196430a...) & space_lem.cpp (1239dfd5...) 100% UNTOUCHED "
    "— SYNTHETIC_VERIFICATION_V1_V2 SEPARATED FROM COAST_RANGE_J0_DEV_ONLY "
    "— G5 STRICTLY DIAGNOSTIC (R3 B2 DECOUPLED)"
)

P3 = "inverse-pilot/terrain-fit-overnight/phase3_local_detail"
PKG_REL = P3 + "/v10_6_cp116b_perm4a1_voronoi_fv"

SRC_FV_NAME = "space_lem_v2_fv.cpp"
BUILDER_NAME = "build_space_lem_v2_fv.py"
SPEC_NAME = "FROZEN_V106B_CP116B_SPEC.json"
DESIGN_NAME = "V106B_CP116B_DESIGN.md"
RUNNER_NAME = "run_v106b_cp116b_perm4a1_voronoi_fv.py"
TESTS_NAME = "test_v106b_cp116b_readiness.py"
MANIFEST_NAME = "cp116b_readiness_manifest.json"
REVIEW_NAME = "V106B_CP116B_INDEPENDENT_READINESS_REVIEW.md"

PACKAGE_FILES = [
    SRC_FV_NAME,
    BUILDER_NAME,
    SPEC_NAME,
    DESIGN_NAME,
    RUNNER_NAME,
    TESTS_NAME,
]

LEDGER_CSV_NAME = "cp116b_perm4a1_voronoi_fv_ledger.csv"
FAILURES_CSV_NAME = "cp116b_failures.csv"
SUMMARY_JSON_NAME = "cp116b_run_summary.json"
COMPARISON_PNG_NAME = "cp116b_fvp1_vs_e0_j0_vs_elder_creek.png"
SUMMARY_PNG_NAME = "cp116b_perm4a1_v1_v4_verification_summary.png"
FVP1_SNAP_NPZ_NAME = "cp116b_arm13_FV-P1_401snaps.npz"

CLEAR_VERDICT_LINE = "VERDICT: CLEAR_V106B_CP116B_READY_FOR_LIMITED_RUN"
HOLD_VERDICT_LINE = "VERDICT: HOLD_V106B_CP116B_READINESS"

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
    ("cp115b_r2_clear", "VERDICT: CLEAR_V105B_R2_CP115B_READY_FOR_LIMITED_RUN"),
    ("cp115b_r2_hold", "VERDICT: HOLD_V105B_R2_CP115B_READINESS"),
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
    "cp116a_voronoi_architecture": {
        "path": P3 + "/v10_6_cp116a_perm4a1_voronoi_design/CP116A_PERM4A1_VORONOI_FV_ARCHITECTURE.md",
        "sha256": "e30ec559d7e2d9d5747b31b05fdefbdf1df326fd03805610f299abc9b173618b",
        "bytes": 40534,
    },
    "ref_npz_cp114_T2_P1": {
        "path": P3 + "/v10_4_cp114b_real_nearflat_coast_range_v2/results/cp114b_arm01_T2-P1_terminal_eta_H.npz",
        "sha256": "4f731e20d8e853bbcb4850f90bac592feefdcb3eb81b9fd4aab50c1e3ec96432",
        "bytes": 1074866,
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
    "cp115b_r2_space_lem_v2_cpp": {
        "path": P3 + "/v10_5_cp115b_r2_perm4a0_strang_omp/space_lem_v2.cpp",
        "sha256": "518cc8f7d537fe394bfb4fcd25ad117fd634cb7c29084bebe5459f281eb8410b",
        "bytes": 129715,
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

# Certified CP114-C E0_LOCKED uniform-rock T2-ABL-J0 baselines (from cp114b_run_summary.json 7cf7fcf3...)
CERTIFIED_E0_J0_BASELINES = {
    "T2_ABL_J0_E_grid_iso_full": 1.7399995093868623,
    "T2_ABL_J0_E_grid_iso_crop160": 1.7636522086299564,
    "T2_ABL_J0_cardinal_0_90_ratio": 2.0797882621384858,
    "T2_ABL_J0_diagonal_45_135_ratio": 1.4025958828694565,
    "T2_ABL_J0_flute_4_8_excess": 0.2058676464578149,
    "T2_ABL_J0_beta_2D": 3.9446398772487923,
    "T2_ABL_J0_R_sub1_m": 602.9551457667407,
    "T2_ABL_J0_p95_minus_p05_m": 390.9496475296271,
    "T2_ABL_J0_s50": 0.5277136437380663,
    "T2_ABL_J0_s90": 0.6071429844313978,
    "T2_ABL_J0_slope_IQR": 0.1296612242562596,
    "T2_ABL_J0_k_sn_050_m": 102.14046483397945,
    "T2_ABL_J0_W1_slope_M_BASIN": 0.0586030849760677,
    "T2_ABL_J0_W1_slope_EC_AB": 0.09452796180880091,
}

# ---------------------------------------------------------------------------
# Preregistered PERM_4A-1 Gate Thresholds (CP115A_R3 §2.3 & CP116A §4.1)
# ---------------------------------------------------------------------------
GATE_THRESHOLDS = {
    # G0: Mesh & ABI invariants
    "G0_area_rel_err_max": 1.0e-12,
    "G0_min_d_ij_over_h_min": 0.50,
    "G0_euler_chi_eq": 1,
    "G0_neg_L_edges_eq": 0,
    "G0_obtuse_outside_eq": 0,
    "G0_missed_pixels_eq": 0,
    # V1: Planar ramp azimuthal invariance
    "V1_Q_span_pct_max": 1.0,
    "V1_Er_span_pct_max": 1.0,
    "V1_E_iso_max": 1.05,
    # V2a: Sub-critical radial Roering cone
    "V2a_radial_rms_pct_max": 1.0,
    "V2a_azim_std_pct_max": 2.0,
    # V2b: 1D coupled SPACE+Roering strip & pure-SPACE H_eq
    "V2b_coupled_rms_pct_max": 1.0,
    "V2b_pure_space_Heq_rms_pct_max": 1.0,
    # V2c: Supercritical R=3000 m circular disk statistical isotropy
    "V2c_disk_E_grid_iso_max": 1.15,
    # V3: Numerical hygiene (G1, G3, G4, G6)
    "V3_G1_cum_rel_mass_residual_max": 1.0e-12,
    "V3_G1_steep_cells_gt_Sc_max": 0,
    "V3_G1_ring_err_max_m": 0.0,
    "V3_G1_eta_RH_tol_m": 1.0e-10,
    "V3_G1_max_H_lt_m_non_dlow": 25.0,
    "V3_G1_omp_parity_max_diff_m": 0.0,
    "V3_G1_p1_snaps_expected": 401,
    "V3_G1_p1_snap_parity_max_diff_m": 0.0,
    "V3_G3_core3_drift_max": 0.025,
    "V3_G3_all6_drift_max": 0.050,
    "V3_G3_W1_znorm_self_max": 0.03,
    "V3_G3_W1_slope_self_max": 0.03,
    "V3_G4_min_emergent_ge2": 2,
    "V3_G4_min_A_sub1_km2": 3.0,
    "V3_G4_cv_max": 0.10,
    "V3_G4_pairwise_rms_min_m": 30.0,
    "V3_G6_u0_relief_lt_m": 10.0,
    "V3_G6_u0_W1_slope_gt": 0.35,
    "V3_G6_dlow_Dd_gt": 2.60,
    "V3_G6_dlow_s90_gt": 0.85,
    "V3_G6_dlow_W1_slope_gt": 0.14,
    "V3_G6_dlow_E_grid_iso_gt": 1.45,
    "V3_G6_dlow_n_4nb_gt_Sc_gt": 39,
    # V4: Decisive G2 isotropy closure on 3/3 J=0 seeds (full AND 160x160 central crop!)
    "V4_G2_E_grid_iso_full_max": 1.25,
    "V4_G2_E_grid_iso_crop160_max": 1.25,
    "V4_G2_flute_4_8_max": 2.00,
    "V4_G2_beta_2d_min": 2.8,
    "V4_G2_beta_2d_max": 4.6,
    # Non-gating CP113-B G5 diagnostic reference bands (STRICTLY DIAGNOSTIC per R3 B2!)
    "DIAG_G5_R_sub1_min_m": 500.0,
    "DIAG_G5_R_sub1_max_m": 920.0,
    "DIAG_G5_p95_minus_p05_min_m": 380.0,
    "DIAG_G5_p95_minus_p05_max_m": 720.0,
    "DIAG_G5_W1_znorm_vs_M_BASIN_max": 0.10,
    "DIAG_G5_W1_slope_vs_M_BASIN_max": 0.10,
    "DIAG_G5_W1_znorm_vs_EC_AB_max": 0.14,
    "DIAG_G5_W1_slope_vs_EC_AB_max": 0.09,
    "DIAG_G5_s50_min": 0.36,
    "DIAG_G5_s50_max": 0.56,
    "DIAG_G5_s90_min": 0.54,
    "DIAG_G5_s90_max": 0.82,
    "DIAG_G5_n_gt_1p25_eq": 0,
    "DIAG_G5_Dd_min": 1.65,
    "DIAG_G5_Dd_max": 2.35,
    "DIAG_G5_2edt_med_min_m": 230.0,
    "DIAG_G5_2edt_med_max_m": 390.0,
    "DIAG_G5_ksn_050_min_m": 85.0,
    "DIAG_G5_ksn_050_max_m": 155.0,
    "DIAG_G5_theta_min": 0.35,
    "DIAG_G5_theta_max": 0.65,
}

CAPS = {
    "max_solver_calls": 20,
    "retries": 0,
    "per_call_wall_s": 2400.0,
    "total_wall_s": 5400.0,
    "results_storage_bytes": 471859200,  # 450 MiB
    "png_bytes_each": 4194304,           # 4 MiB
}

DX = 25.0
DY = 25.0
EMERGENT_MIN_AREA_KM2 = 2.0
EMERGENT_SUB1_RELIEF_MIN_KM2 = 3.0

SEED_DEFS = {
    "s_1": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_1",
        "seed_uint32": 0x2243E60B,
        "verified_sha256_240": "2d334e030bb4b332d2a2f12549a0a0759c63964db0e487848fde9caf2e7be7a6",
        "expected_modes_240": 1748,
    },
    "s_2": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_2",
        "seed_uint32": 0x3FA1C6B1,
        "verified_sha256_240": "51a1ff333015caac1cf42debb5b70564d5c3f354740a4351b51611b08f10b95a",
        "expected_modes_240": 1748,
    },
    "s_3": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_3",
        "seed_uint32": 0x3D32CBE3,
        "verified_sha256_240": "acf0a9c1d787fdf9204cd57e37108b48bbad455e0d58776da1f5cf8a516d1edc",
        "expected_modes_240": 1748,
    },
}

# ---------------------------------------------------------------------------
# Exact C ABI ctypes Structs (736 B / 40 B / 128 B / 96 B LP64)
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

FVCONFIG_FIELDS = [
    ("fv_domain_shape", _I),
    ("fv_mesh_seed", _I),
    ("fv_lloyd_iters", _I),
    ("fv_strang_split", _I),
    ("fv_n_threads", _I),
    ("fv_reserved", _I),
    ("fv_r_min_frac", _D),
    ("fv_disk_radius_m", _D),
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

FVDIAG_FIELDS = [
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


def _make_fv_cfg(**overrides) -> dict:
    fv = {
        "fv_domain_shape": 0,
        "fv_mesh_seed": 1001,
        "fv_lloyd_iters": 2,
        "fv_strang_split": 1,
        "fv_n_threads": 1,
        "fv_reserved": 0,
        "fv_r_min_frac": 0.80,
        "fv_disk_radius_m": 0.0,
    }
    fv.update(overrides)
    return fv


# Exact Coast Range R_MID uniform-rock (joint_amp = 0.0, 0 new physical parameters!)
CFG_COAST_RANGE_RMID_J0 = _make_cfg(
    nx=240, ny=240, dx=25.0, dy=25.0, n_steps=8000, duration_yr=2.0e6,
    outlet_mask=15, bc_mode=0, routing_mode=2, mfd_p=2.0, runoff_r=1.0,
    K_r=4.5e-5, K_s=8.1e-5, m_exp=0.43, V_settle=0.85, H_star=0.5, phi=0.3, F_f=0.2,
    space_gs_iters=6, D_hill=0.026, S_crit=0.89, alpha_crit=0.92, diff_2d_iso=1,
    mech_id=5, uniform_U=6.0e-4, record_stride=0, lith_mode=0, lith_K_ratio=1.0,
    S_cliff=1.55, cliff_D_gamma=0.25, joint_amp=0.0, joint_angle_deg=27.0,
    joint_lambda_m=260.0, joint_seed=101, strang_split=1, omp_threads=1,
)

V1_AZIMUTHS_DEG = (0.0, 15.0, 22.5, 30.0, 45.0, 67.5)
V1_DISK_RADIUS_M = 1200.0
V2A_DISK_RADIUS_M = 1000.0
V2C_DISK_RADIUS_M = 3000.0


def _build_suite_arms() -> list[dict]:
    arms = []
    # Stage V1: 6-azimuth planar ramp on R=1200 m disk (seed 101)
    v1_names = ("V1-AZ-000", "V1-AZ-015", "V1-AZ-022P5", "V1-AZ-030", "V1-AZ-045", "V1-AZ-067P5")
    for idx, (aid, deg) in enumerate(zip(v1_names, V1_AZIMUTHS_DEG), start=1):
        rad = math.radians(deg)
        ca, sa = math.cos(rad), math.sin(rad)
        arms.append({
            "arm_num": idx, "arm_id": aid, "group": "V1_PLANAR_RAMP",
            "row_domain": "SYNTHETIC_VERIFICATION_V1_V2",
            "ic_kind": "analytical", "seed_id": None, "azimuth_deg": deg,
            "want_nodes": True, "want_grid": True, "allow_steep_slope_nc": False,
            "cfg": _make_cfg(
                nx=97, ny=97, dx=25.0, dy=25.0, n_steps=1, duration_yr=1.0,
                outlet_mask=15, bc_mode=0, routing_mode=2, mfd_p=2.0,
                z0=1000.0, sx=-0.10 * ca, sy=-0.10 * sa,
                runoff_r=1.0, K_r=1.0e-5, K_s=1.0e-5, m_exp=0.5, V_settle=0.0,
                H_star=0.5, phi=0.3, F_f=0.2, space_gs_iters=4,
                D_hill=0.0, S_crit=0.89, alpha_crit=0.92, diff_2d_iso=1,
                mech_id=0, uniform_U=0.0, lith_mode=0, lith_K_ratio=1.0,
                S_cliff=1.55, cliff_D_gamma=0.25, strang_split=0, omp_threads=1,
            ),
            "fv_cfg": _make_fv_cfg(
                fv_domain_shape=1, fv_mesh_seed=101, fv_lloyd_iters=2,
                fv_strang_split=0, fv_n_threads=1, fv_disk_radius_m=V1_DISK_RADIUS_M,
            ),
        })

    # Stage V2a: Sub-critical radial Roering cone (R=1000 m, U=3e-5, D=0.026, S_c=0.89, T=40 Myr)
    arms.append({
        "arm_num": 7, "arm_id": "V2A-ROERING-CONE", "group": "V2A_RADIAL_CONE",
        "row_domain": "SYNTHETIC_VERIFICATION_V1_V2",
        "ic_kind": "analytical", "seed_id": None, "azimuth_deg": None,
        "want_nodes": True, "want_grid": True, "allow_steep_slope_nc": False,
        "cfg": _make_cfg(
            nx=81, ny=81, dx=25.0, dy=25.0, n_steps=4000, duration_yr=4.0e7,
            outlet_mask=15, bc_mode=0, routing_mode=2, mfd_p=2.0,
            runoff_r=1.0, K_r=0.0, K_s=0.0, m_exp=0.5, V_settle=0.0,
            H_star=0.5, phi=0.3, F_f=0.2, space_gs_iters=4,
            D_hill=0.026, S_crit=0.89, alpha_crit=0.92, diff_2d_iso=1,
            mech_id=5, uniform_U=3.0e-5, lith_mode=0, lith_K_ratio=1.0,
            S_cliff=1.55, cliff_D_gamma=0.25, strang_split=1, omp_threads=4,
        ),
        "fv_cfg": _make_fv_cfg(
            fv_domain_shape=1, fv_mesh_seed=201, fv_lloyd_iters=2,
            fv_strang_split=1, fv_n_threads=4, fv_disk_radius_m=V2A_DISK_RADIUS_M,
        ),
    })

    # Stage V2b: 1D coupled SPACE + Roering strip & pure-SPACE H_eq invariant (1000 x 200 m)
    arms.append({
        "arm_num": 8, "arm_id": "V2B-STRIP-COUPLED", "group": "V2B_STRIP_1D",
        "row_domain": "SYNTHETIC_VERIFICATION_V1_V2",
        "ic_kind": "analytical", "seed_id": None, "azimuth_deg": None,
        "want_nodes": True, "want_grid": True, "allow_steep_slope_nc": False,
        "cfg": _make_cfg(
            nx=41, ny=9, dx=25.0, dy=25.0, n_steps=2000, duration_yr=1.0e6,
            outlet_mask=1, bc_mode=0, routing_mode=2, mfd_p=2.0,
            runoff_r=1.0, K_r=4.0e-5, K_s=8.0e-5, m_exp=0.5, V_settle=2.0,
            H_star=0.5, phi=0.3, F_f=0.2, space_gs_iters=6,
            D_hill=1.5, S_crit=0.89, alpha_crit=0.92, diff_2d_iso=1,
            mech_id=5, uniform_U=1.0e-4, lith_mode=0, lith_K_ratio=1.0,
            S_cliff=1.55, cliff_D_gamma=0.25, strang_split=1, omp_threads=1,
        ),
        "fv_cfg": _make_fv_cfg(
            fv_domain_shape=2, fv_mesh_seed=301, fv_lloyd_iters=2,
            fv_strang_split=1, fv_n_threads=1, fv_disk_radius_m=0.0,
        ),
    })
    arms.append({
        "arm_num": 9, "arm_id": "V2B-STRIP-PURE-SPACE", "group": "V2B_STRIP_1D",
        "row_domain": "SYNTHETIC_VERIFICATION_V1_V2",
        "ic_kind": "analytical", "seed_id": None, "azimuth_deg": None,
        "want_nodes": True, "want_grid": True, "allow_steep_slope_nc": False,
        "cfg": _make_cfg(
            nx=41, ny=9, dx=25.0, dy=25.0, n_steps=1600, duration_yr=8.0e5,
            outlet_mask=1, bc_mode=0, routing_mode=2, mfd_p=2.0,
            runoff_r=1.0, K_r=4.0e-5, K_s=8.0e-5, m_exp=0.5, V_settle=2.0,
            H_star=0.5, phi=0.3, F_f=0.2, space_gs_iters=6,
            D_hill=0.0, S_crit=0.89, alpha_crit=0.92, diff_2d_iso=1,
            mech_id=5, uniform_U=1.0e-4, lith_mode=0, lith_K_ratio=1.0,
            S_cliff=1.55, cliff_D_gamma=0.25, strang_split=1, omp_threads=1,
        ),
        "fv_cfg": _make_fv_cfg(
            fv_domain_shape=2, fv_mesh_seed=301, fv_lloyd_iters=2,
            fv_strang_split=1, fv_n_threads=1, fv_disk_radius_m=0.0,
        ),
    })

    # Stage V2c: Supercritical circular Dirichlet disk (R=3000 m, R_MID, J=0.0, Pe=5078)
    arms.append({
        "arm_num": 10, "arm_id": "V2C-DISK-RMID", "group": "V2C_SUPERCRIT_DISK",
        "row_domain": "SYNTHETIC_VERIFICATION_V1_V2",
        "ic_kind": "pink", "seed_id": "s_1", "azimuth_deg": None,
        "want_nodes": False, "want_grid": True, "allow_steep_slope_nc": False,
        "cfg": dict(CFG_COAST_RANGE_RMID_J0),
        "fv_cfg": _make_fv_cfg(
            fv_domain_shape=1, fv_mesh_seed=401, fv_lloyd_iters=2,
            fv_strang_split=1, fv_n_threads=1, fv_disk_radius_m=V2C_DISK_RADIUS_M,
        ),
    })

    # Stage V3 OpenMP parity arms (240x240, 200 steps, 1T vs 4T -> 0.0 m exact!)
    arms.append({
        "arm_num": 11, "arm_id": "FV-OMP-1T", "group": "V3_OMP_PARITY",
        "row_domain": "SYNTHETIC_VERIFICATION_V1_V2",
        "ic_kind": "pink", "seed_id": "s_1", "azimuth_deg": None,
        "want_nodes": False, "want_grid": True, "allow_steep_slope_nc": False,
        "cfg": _make_cfg(**{**CFG_COAST_RANGE_RMID_J0, "n_steps": 200, "duration_yr": 50000.0, "omp_threads": 1}),
        "fv_cfg": _make_fv_cfg(fv_domain_shape=0, fv_mesh_seed=1001, fv_strang_split=1, fv_n_threads=1),
    })
    arms.append({
        "arm_num": 12, "arm_id": "FV-OMP-4T", "group": "V3_OMP_PARITY",
        "row_domain": "SYNTHETIC_VERIFICATION_V1_V2",
        "ic_kind": "pink", "seed_id": "s_1", "azimuth_deg": None,
        "want_nodes": False, "want_grid": True, "allow_steep_slope_nc": False,
        "cfg": _make_cfg(**{**CFG_COAST_RANGE_RMID_J0, "n_steps": 200, "duration_yr": 50000.0, "omp_threads": 4}),
        "fv_cfg": _make_fv_cfg(fv_domain_shape=0, fv_mesh_seed=1001, fv_strang_split=1, fv_n_threads=4),
    })

    # Stages V3 & V4: 6x6 km Coast Range R_MID, UNIFORM ROCK (joint_amp = 0.0)
    coast_specs = [
        (13, "FV-P1", "V3_V4_COAST_RANGE", "s_1", 1001, {"record_stride": 20}, 1, False),
        (14, "FV-P2", "V3_V4_COAST_RANGE", "s_2", 1002, {}, 1, False),
        (15, "FV-P3", "V3_V4_COAST_RANGE", "s_3", 1003, {}, 1, False),
        (16, "FV-P1-DT", "V3_V4_COAST_RANGE", "s_1", 1001, {"n_steps": 16000, "omp_threads": 2}, 2, False),
        (17, "FV-NC-U0", "V3_V4_COAST_RANGE", "s_1", 1001, {"uniform_U": 0.0}, 1, False),
        (18, "FV-NC-DLOW", "V3_V4_COAST_RANGE", "s_1", 1001, {"D_hill": 0.0010}, 1, True),
        (19, "FV-KLO", "V3_V4_COAST_RANGE_BRACKET", "s_1", 1001, {"K_r": 2.925e-5, "K_s": 5.265e-5}, 1, False),
        (20, "FV-KHI", "V3_V4_COAST_RANGE_BRACKET", "s_1", 1001, {"K_r": 6.075e-5, "K_s": 1.0935e-4}, 1, False),
    ]
    for num, aid, grp, sid, mseed, ov, nthr, allow_nc in coast_specs:
        arms.append({
            "arm_num": num, "arm_id": aid, "group": grp,
            "row_domain": "COAST_RANGE_J0_DEV_ONLY",
            "ic_kind": "pink", "seed_id": sid, "azimuth_deg": None,
            "want_nodes": False, "want_grid": True, "allow_steep_slope_nc": allow_nc,
            "cfg": _make_cfg(**{**CFG_COAST_RANGE_RMID_J0, **ov}),
            "fv_cfg": _make_fv_cfg(fv_domain_shape=0, fv_mesh_seed=mseed, fv_strang_split=1, fv_n_threads=nthr),
        })
    return arms


SUITE_ARMS = _build_suite_arms()

MECE_STATE_KEYS = ("G0_MESH_ABI", "V1_V2AB_SYNTHETIC", "V2C_DISK_ISO", "V3_HYGIENE_G1_G3_G4_G6", "V4_G2_ISOTROPY_CLOSURE")
MECE_BRANCHES = (
    "ABORT_MESH_ABI_OR_NUMERIC_INVALIDITY",
    "V1_PERM4A1_VORONOI_ISOTROPY_PASS",
    "V2_PARTIAL_ISOTROPY_SPLIT",
    "V3_ISOTROPY_PASS_HYGIENE_DEFICIT",
    "V4_SYNTHETIC_OR_ISOTROPY_FALSIFIED",
)

# Dedicated CP116-B ledger schema (strictly ZERO rmse/f1 columns; explicit row_domain separation!)
LEDGER_CSV_COLS = [
    "arm_num", "arm_id", "group", "row_domain", "checkpoint", "attempt", "perm_scope",
    "domain_shape", "mesh_seed", "seed_id", "nx", "ny", "n_nodes", "n_tris", "n_edges",
    "n_steps", "duration_yr", "dt_yr", "record_stride", "fv_strang_split", "fv_n_threads",
    "rc", "diag_ok", "finite_ok",
    "area_rel_err", "min_d_ij_over_h", "n_neg_L_edges", "n_obtuse_outside", "n_missed_pixels",
    "euler_chi", "dual_azim_ratio_045",
    "cum_rel_mass_residual", "max_step_rel_mass_residual", "ring_err_m", "eta_RH_err_m",
    "total_diff_substeps", "n_4nb_gt_Sc", "max_slope_final", "mean_H_final_m", "max_H_final_m",
    "snapshots_written", "snap_step0_eta_diff_m", "snap_step0_H_diff_m",
    "snap_terminal_eta_diff_m", "snap_terminal_H_diff_m",
    "wall_mesh_s", "wall_diff_s", "wall_fluvial_s", "wall_proj_s", "wall_total_s", "child_wall_s",
    "synth_metric_primary", "synth_metric_secondary",
    "E_grid_iso_full", "E_grid_iso_crop160", "E_grid_iso_cardinal", "E_grid_iso_diagonal",
    "flute_4_8_excess", "psd_beta_2d_200_1000",
    "n_emergent_ge2", "A_sub1_km2", "R_sub1_m", "p95_minus_p05_m", "HI",
    "s50", "s90", "slope_IQR", "Dd_km_per_km2", "valley_2edt_med_m", "k_sn_050_m", "theta",
    "W1_znorm_vs_M_BASIN", "W1_slope_vs_M_BASIN", "W1_znorm_vs_EC_AB", "W1_slope_vs_EC_AB",
    "diag_G5_n_passed_of_13", "suite_verdict", "suite_branch",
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


def abi_check_fv(pkg_dir: Path | str, repo_root: Path | str) -> dict:
    src_fv = Path(pkg_dir) / SRC_FV_NAME
    src_e0 = Path(repo_root) / IMMUTABLE_UPSTREAM_PINS["e0_source_cpp"]["path"]
    if not src_fv.is_file() or not src_e0.is_file():
        raise GuardError("Missing space_lem_v2_fv.cpp or immutable space_lem.cpp")
    txt_fv = src_fv.read_text(encoding="utf-8")
    txt_e0 = src_e0.read_text(encoding="utf-8")

    e0_cfg = parse_cpp_struct(txt_e0, "SimConfig")
    fv_scfg = parse_cpp_struct(txt_fv, "SimConfig")
    fv_fcfg = parse_cpp_struct(txt_fv, "FVConfig")
    e0_diag = parse_cpp_struct(txt_e0, "SimDiagnostics")
    fv_sdiag = parse_cpp_struct(txt_fv, "SimDiagnostics")
    fv_fdiag = parse_cpp_struct(txt_fv, "FVDiagnostics")

    e0_cfg_offs, _ = c_layout(e0_cfg)
    fv_scfg_offs, fv_scfg_sz = c_layout(fv_scfg)
    fv_fcfg_offs, fv_fcfg_sz = c_layout(fv_fcfg)
    e0_diag_offs, _ = c_layout(e0_diag)
    fv_sdiag_offs, fv_sdiag_sz = c_layout(fv_sdiag)
    fv_fdiag_offs, fv_fdiag_sz = c_layout(fv_fdiag)

    def _py_fields(flist):
        out = []
        for fname, ft in flist:
            if hasattr(ft, "_length_"):
                out.append((fname, "int32_t" if ft._type_ is _I else "double", ft._length_))
            else:
                out.append((fname, "int32_t" if ft is _I else "double", 1))
        return out

    def _py_offs(cls, flist):
        return [getattr(cls, f[0]).offset for f in flist]

    cfg_ok = (
        fv_scfg[:len(e0_cfg)] == e0_cfg
        and fv_scfg_offs[:len(e0_cfg)] == e0_cfg_offs
        and fv_scfg == _py_fields(V2_SIMCONFIG_FIELDS)
        and fv_scfg_sz == ctypes.sizeof(SimConfigV2) == 736
        and fv_scfg_offs == _py_offs(SimConfigV2, V2_SIMCONFIG_FIELDS)
    )
    fcfg_ok = (
        fv_fcfg == _py_fields(FVCONFIG_FIELDS)
        and fv_fcfg_sz == ctypes.sizeof(FVConfig) == 40
        and fv_fcfg_offs == _py_offs(FVConfig, FVCONFIG_FIELDS)
    )
    sdiag_ok = (
        fv_sdiag[:len(e0_diag)] == e0_diag
        and fv_sdiag_offs[:len(e0_diag)] == e0_diag_offs
        and fv_sdiag == _py_fields(V2_SIMDIAG_FIELDS)
        and fv_sdiag_sz == ctypes.sizeof(SimDiagnosticsV2) == 128
        and fv_sdiag_offs == _py_offs(SimDiagnosticsV2, V2_SIMDIAG_FIELDS)
    )
    fdiag_ok = (
        fv_fdiag == _py_fields(FVDIAG_FIELDS)
        and fv_fdiag_sz == ctypes.sizeof(FVDiagnostics) == 96
        and fv_fdiag_offs == _py_offs(FVDiagnostics, FVDIAG_FIELDS)
    )

    has_abi_info = bool(re.search(r"void\s+space_lem_v2_fv_abi_info\s*\(", txt_fv))
    has_omp = "#pragma omp parallel" in txt_fv and "blk_maxdz" in txt_fv
    has_shewchuk = "orient2d_exact" in txt_fv and "incircle_exact" in txt_fv
    has_nb_slot = "nb_slot" in txt_fv
    has_static_asserts = len(re.findall(r"static_assert\s*\(", txt_fv)) >= 14
    no_ext_deps = not any(tok in txt_fv for tok in ("CGAL", "qhull", "Eigen/"))

    return {
        "pass": bool(cfg_ok and fcfg_ok and sdiag_ok and fdiag_ok and has_abi_info and has_omp and has_shewchuk and has_nb_slot and has_static_asserts and no_ext_deps),
        "SimConfig": {"sizeof": fv_scfg_sz, "n_fields": len(fv_scfg), "pass": cfg_ok},
        "FVConfig": {"sizeof": fv_fcfg_sz, "n_fields": len(fv_fcfg), "pass": fcfg_ok},
        "SimDiagnostics": {"sizeof": fv_sdiag_sz, "n_fields": len(fv_sdiag), "pass": sdiag_ok},
        "FVDiagnostics": {"sizeof": fv_fdiag_sz, "n_fields": len(fv_fdiag), "pass": fdiag_ok},
        "has_abi_info": has_abi_info,
        "has_race_free_blk_maxdz_omp": has_omp,
        "has_exact_shewchuk": has_shewchuk,
        "has_bw_nb_slot_guard": has_nb_slot,
        "has_static_asserts": has_static_asserts,
        "zero_external_cpp_deps": no_ext_deps,
    }


# ---------------------------------------------------------------------------
# Deterministic Pink-Noise ICs (s_1, s_2, s_3 — ZERO target DEM!)
# ---------------------------------------------------------------------------
def generate_pink_noise_ic(seed_id: str, nx: int = 240, ny: int = 240, dx: float = DX) -> tuple[np.ndarray, dict]:
    if seed_id not in SEED_DEFS:
        raise GuardError("Unknown seed_id: %r" % (seed_id,))
    sd = SEED_DEFS[seed_id]
    seed_u32 = int(hashlib.sha256(sd["tag"].encode("utf-8")).hexdigest()[:8], 16)
    if seed_u32 != sd["seed_uint32"]:
        raise GuardError("Pink-noise seed tag hash mismatch for %s" % seed_id)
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
        if sh != sd["verified_sha256_240"] or n_modes != sd["expected_modes_240"]:
            raise GuardError("Pink-noise 240x240 SHA/mode mismatch for %s" % seed_id)
    return z, {"sha256": sh, "n_modes": n_modes}


def build_ic_for_arm(arm: dict) -> np.ndarray | None:
    if arm["ic_kind"] == "analytical":
        return None
    if arm["ic_kind"] == "pink":
        cfg = arm["cfg"]
        z, _ = generate_pink_noise_ic(arm["seed_id"], int(cfg["nx"]), int(cfg["ny"]), float(cfg["dx"]))
        return z
    raise GuardError("Unknown ic_kind: %r" % (arm["ic_kind"],))


# ---------------------------------------------------------------------------
# Spawned Child Process Solver Execution (SOLE ctypes.CDLL site!)
# ---------------------------------------------------------------------------
def _fill_struct(cls, fields, v: dict):
    obj = cls()
    for name, ft in fields:
        val = v[name]
        if hasattr(ft, "_length_"):
            arr = getattr(obj, name)
            for k in range(ft._length_):
                arr[k] = val[k]
        else:
            setattr(obj, name, val)
    return obj


def calc_expected_snaps(n_steps: int, record_stride: int) -> int:
    if record_stride <= 0:
        return 0
    return 1 + (n_steps // record_stride) + (1 if (n_steps % record_stride) != 0 else 0)


def _solver_child_main(
    conn,
    lib_abs: str,
    lib_sha: str,
    repo_root_str: str,
    cfg_values: dict,
    fv_values: dict,
    R0: np.ndarray | None,
    want_nodes: bool,
    snap_npz_out: str | None,
) -> None:
    """Fresh spawned child executing strictly ONE space_lem_v2_fv call."""
    msg = {}
    try:
        os.environ["KMP_BLOCKTIME"] = "1"
        t0 = time.perf_counter()
        if sha256_file(lib_abs) != lib_sha:
            raise GuardError("libspace_lem_v2_fv sha256 mismatch in child")
        lib = ctypes.CDLL(lib_abs)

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
            raise GuardError("FV ABI/OpenMP check failed in child")

        qfn = lib.fv_query_mesh_size
        qfn.argtypes = [ctypes.POINTER(SimConfigV2), ctypes.POINTER(FVConfig), ip, ip]
        qfn.restype = _I

        pfn = lib.fv_project_init_grid
        pfn.argtypes = [ctypes.POINTER(SimConfigV2), ctypes.POINTER(FVConfig), dp, dp]
        pfn.restype = _I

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
        ny = int(cfg_values["ny"])
        nx = int(cfg_values["nx"])
        G = ny * nx

        null = dp()
        if R0 is not None:
            R0c = np.ascontiguousarray(R0, dtype=np.float64).ravel()
            if R0c.size != G:
                raise GuardError("R0 size mismatch")
            r0_ptr = R0c.ctypes.data_as(dp)
        else:
            R0c = None
            r0_ptr = null

        max_nodes = 0
        out_nx = out_ny = out_nA = out_neta = out_nH = out_nR = out_nQ = None
        if want_nodes:
            qn, qt = _I(), _I()
            rcq = qfn(ctypes.byref(cfg), ctypes.byref(fv_cfg), ctypes.byref(qn), ctypes.byref(qt))
            if rcq != 0 or qn.value <= 0:
                raise GuardError("fv_query_mesh_size failed rc=%d" % int(rcq))
            max_nodes = int(qn.value)
            out_nx = np.empty(max_nodes, dtype=np.float64)
            out_ny = np.empty(max_nodes, dtype=np.float64)
            out_nA = np.empty(max_nodes, dtype=np.float64)
            out_neta = np.empty(max_nodes, dtype=np.float64)
            out_nH = np.empty(max_nodes, dtype=np.float64)
            out_nR = np.empty(max_nodes, dtype=np.float64)
            out_nQ = np.empty(max_nodes, dtype=np.float64)

        out_eta = np.empty(G, dtype=np.float64)
        out_R = np.empty(G, dtype=np.float64)
        out_H = np.empty(G, dtype=np.float64)
        diag = SimDiagnosticsV2()
        fdiag = FVDiagnostics()
        out_n_nodes = _I()

        stride = int(cfg_values["record_stride"])
        n_steps = int(cfg_values["n_steps"])
        expected_snaps = calc_expected_snaps(n_steps, stride)
        if expected_snaps > 0:
            snap_eta = np.empty(expected_snaps * G, dtype=np.float64)
            snap_H = np.empty(expected_snaps * G, dtype=np.float64)
            snap_eta_ptr = snap_eta.ctypes.data_as(dp)
            snap_H_ptr = snap_H.ctypes.data_as(dp)
        else:
            snap_eta = snap_H = None
            snap_eta_ptr = snap_H_ptr = null

        t1 = time.perf_counter()
        rc = fn(
            ctypes.byref(cfg), ctypes.byref(fv_cfg),
            r0_ptr, null,
            out_eta.ctypes.data_as(dp), out_R.ctypes.data_as(dp), out_H.ctypes.data_as(dp),
            null, null, snap_eta_ptr, snap_H_ptr,
            ctypes.c_int32(expected_snaps), ctypes.c_int32(max_nodes), ctypes.byref(out_n_nodes),
            out_nx.ctypes.data_as(dp) if want_nodes else null,
            out_ny.ctypes.data_as(dp) if want_nodes else null,
            out_nA.ctypes.data_as(dp) if want_nodes else null,
            out_neta.ctypes.data_as(dp) if want_nodes else null,
            out_nH.ctypes.data_as(dp) if want_nodes else null,
            out_nR.ctypes.data_as(dp) if want_nodes else null,
            out_nQ.ctypes.data_as(dp) if want_nodes else null,
            ctypes.byref(diag), ctypes.byref(fdiag),
        )
        t2 = time.perf_counter()

        snap_info = None
        if expected_snaps > 0 and int(rc) == 0 and int(diag.ok) == 1:
            n_written = int(diag.snapshots_written)
            if n_written != expected_snaps:
                raise GuardError("snapshots_written mismatch: %d != %d" % (n_written, expected_snaps))
            # Exact step-0 Voronoi-projected initial condition parity check (proves pre-D(dt/2) snapshot!)
            r0_proj = np.empty(G, dtype=np.float64)
            rcp = pfn(ctypes.byref(cfg), ctypes.byref(fv_cfg), r0_ptr, r0_proj.ctypes.data_as(dp))
            if rcp != 0:
                raise GuardError("fv_project_init_grid failed rc=%d" % int(rcp))
            s_eta_3d = snap_eta.reshape(expected_snaps, ny, nx)
            s_H_3d = snap_H.reshape(expected_snaps, ny, nx)
            out_eta_2d = out_eta.reshape(ny, nx)
            out_H_2d = out_H.reshape(ny, nx)
            r0_proj_2d = r0_proj.reshape(ny, nx)
            snap_sha = None
            snap_bytes = None
            if snap_npz_out:
                np.savez_compressed(
                    snap_npz_out,
                    eta_snaps=s_eta_3d,
                    H_snaps=s_H_3d,
                    dt_yr=np.float64(float(cfg_values["duration_yr"]) / max(1, n_steps)),
                    record_stride=np.int32(stride),
                )
                os.chmod(snap_npz_out, 0o644)
                snap_sha = sha256_file(snap_npz_out)
                snap_bytes = Path(snap_npz_out).stat().st_size
            snap_info = {
                "snap_count": n_written,
                "expected_snaps": expected_snaps,
                "snap_step0_eta_max_diff_m": float(np.max(np.abs(s_eta_3d[0] - r0_proj_2d))),
                "snap_step0_H_max_diff_m": float(np.max(np.abs(s_H_3d[0]))),
                "snap_terminal_eta_max_diff_m": float(np.max(np.abs(s_eta_3d[-1] - out_eta_2d))),
                "snap_terminal_H_max_diff_m": float(np.max(np.abs(s_H_3d[-1] - out_H_2d))),
                "snap_step0_vs_input_rms_m": float(np.sqrt(np.mean((s_eta_3d[0] - R0c.reshape(ny, nx)) ** 2))) if R0c is not None else 0.0,
                "snap_npz_sha256": snap_sha,
                "snap_npz_bytes": snap_bytes,
            }

        msg = {
            "rc": int(rc),
            "diag": {
                f[0]: (int(getattr(diag, f[0])) if f[1] is _I else finite_or_none(getattr(diag, f[0])))
                for f in V2_SIMDIAG_FIELDS
            },
            "fv_diag": {
                f[0]: (int(getattr(fdiag, f[0])) if f[1] is _I else finite_or_none(getattr(fdiag, f[0])))
                for f in FVDIAG_FIELDS
            },
            "eta": out_eta,
            "R": out_R,
            "H": out_H,
            "nodes": (
                {"x": out_nx, "y": out_ny, "A": out_nA, "eta": out_neta, "H": out_nH, "R": out_nR, "Q": out_nQ}
                if want_nodes else None
            ),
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


def run_fv_in_child(
    lib_abs: str,
    lib_sha: str,
    repo_root: Path | str,
    cfg_values: dict,
    fv_values: dict,
    R0: np.ndarray | None,
    want_nodes: bool = False,
    snap_npz_out: str | None = None,
    timeout_s: float = CAPS["per_call_wall_s"],
    target=None,
) -> dict:
    ctx = multiprocessing.get_context("spawn")
    rconn, wconn = ctx.Pipe(duplex=False)
    tgt = target if target is not None else _solver_child_main
    p = ctx.Process(
        target=tgt,
        args=(wconn, str(lib_abs), str(lib_sha), str(repo_root), cfg_values, fv_values, R0, bool(want_nodes), snap_npz_out),
    )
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
    fdiag_d = msg.get("fv_diag") if isinstance(msg.get("fv_diag"), dict) else None
    msg["ok"] = bool(
        not msg.get("timeout")
        and msg.get("error") is None
        and msg.get("rc") == 0
        and diag_d is not None
        and diag_d.get("ok") == 1
        and fdiag_d is not None
        and msg.get("eta") is not None
        and msg.get("R") is not None
        and msg.get("H") is not None
    )
    return msg


def _run_concurrent_fv_worker(args: tuple) -> tuple[str, dict]:
    arm_id, lib_abs, lib_sha, repo_root_str, cfg_values, fv_values, R0, want_nodes, snap_npz_out, timeout_s = args
    res = run_fv_in_child(
        lib_abs, lib_sha, repo_root_str, cfg_values, fv_values, R0,
        want_nodes=want_nodes, snap_npz_out=snap_npz_out, timeout_s=timeout_s,
    )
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
# Analytical Verification References (V1, V2a, V2b)
# ---------------------------------------------------------------------------
def exact_radial_roering_cone(r_eval: np.ndarray, R: float = 1000.0, U: float = 3.0e-5,
                              D: float = 0.026, Sc: float = 0.89) -> tuple[np.ndarray, float]:
    """Exact steady-state 1D radial Roering cone: S(r)/(1 - (S/Sc)^2) = U*r/(2*D)."""
    rs = np.linspace(0.0, R, 20001)
    c = U / (2.0 * D)
    cr = c * rs
    S = np.zeros_like(rs)
    pos = rs > 0.0
    a_r = cr[pos] / (Sc * Sc)
    S[pos] = (-1.0 + np.sqrt(1.0 + 4.0 * a_r * cr[pos])) / (2.0 * a_r)
    dr = rs[1] - rs[0]
    # Trapezoidal integration inward from r = R (eta(R) = 0)
    seg = 0.5 * (S[:-1] + S[1:]) * dr
    eta = np.zeros_like(rs)
    eta[:-1] = np.cumsum(seg[::-1])[::-1]
    return np.interp(r_eval, rs, eta), float(eta[0])


def solve_1d_coupled_strip_reference(
    w_eff: float, Lx: float = 1000.0, U: float = 1.0e-4, Kr: float = 4.0e-5, Ks: float = 8.0e-5,
    Vs: float = 2.0, Ff: float = 0.2, phi: float = 0.3, Hstar: float = 0.5,
    D: float = 1.5, Sc: float = 0.89, n_cells: int = 401, n_steps: int = 4000, dt: float = 250.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fine-resolution 1D finite-volume steady reference for V2b coupled SPACE + Roering strip."""
    dx1 = Lx / float(n_cells - 1)
    xs = np.linspace(0.0, Lx, n_cells)
    R1 = np.zeros(n_cells, dtype=np.float64)
    H1 = np.zeros(n_cells, dtype=np.float64)
    eta1 = np.zeros(n_cells, dtype=np.float64)
    Q1 = w_eff * (Lx - xs + 0.5 * dx1)
    Q1[0] = w_eff * Lx
    Qm1 = np.sqrt(Q1)
    ft1 = (Vs * dx1 * w_eff) / (Q1 + Vs * dx1 * w_eff)
    one_m_phi = 1.0 - phi
    one_m_Ff = 1.0 - Ff

    for _ in range(n_steps):
        R1[1:] += U * dt
        eta1 = R1 + H1
        Qs = np.zeros(n_cells, dtype=np.float64)
        for i in range(n_cells - 1, 0, -1):
            S = max(0.0, (eta1[i] - eta1[i - 1]) / dx1)
            th = math.exp(-H1[i] / Hstar)
            Er = Kr * Qm1[i] * S * th
            Es = Ks * Qm1[i] * S * (1.0 - th)
            Ds = (ft1[i] / (dx1 * w_eff)) * (Qs[i] + (one_m_Ff * Er + Es) * dx1 * w_eff)
            dH = (Ds - Es) * dt / one_m_phi
            if H1[i] + dH < 0.0:
                dH = -H1[i]
            R1[i] -= Er * dt
            H1[i] += dH
            eta1[i] = R1[i] + H1[i]
            Qs[i - 1] = max(0.0, Qs[i] + (one_m_Ff * Er * dt - one_m_phi * dH) * dx1 * w_eff / dt)

        S_f = (eta1[1:] - eta1[:-1]) / dx1
        r2 = np.minimum(0.92, np.abs(S_f) / Sc) ** 2
        c = (D / (1.0 - r2)) * dt / (dx1 * dx1)
        cap = np.where(H1 > 1e-6, one_m_phi, 1.0)
        a = np.zeros(n_cells, dtype=np.float64)
        b = np.ones(n_cells, dtype=np.float64)
        cc = np.zeros(n_cells, dtype=np.float64)
        d = eta1.copy()
        d[0] = 0.0
        for i in range(1, n_cells):
            cL = c[i - 1]
            cR = c[i] if i < n_cells - 1 else 0.0
            a[i] = -cL
            b[i] = cap[i] + cL + cR
            cc[i] = -cR
            d[i] = cap[i] * eta1[i]
        for i in range(1, n_cells):
            w = a[i] / b[i - 1]
            b[i] -= w * cc[i - 1]
            d[i] -= w * d[i - 1]
        znew = np.zeros(n_cells, dtype=np.float64)
        znew[-1] = d[-1] / b[-1]
        for i in range(n_cells - 2, -1, -1):
            znew[i] = (d[i] - cc[i] * znew[i + 1]) / b[i]
        S_n = (znew[1:] - znew[:-1]) / dx1
        r2n = np.minimum(0.92, np.abs(S_n) / Sc) ** 2
        q_n = D * S_n / (1.0 - r2n) * dt
        for i in range(1, n_cells):
            dv = (q_n[i] if i < n_cells - 1 else 0.0) - q_n[i - 1]
            if dv > 0.0:
                H1[i] += dv / (one_m_phi * dx1)
            else:
                vreq = -dv
                hav = one_m_phi * H1[i] * dx1
                if vreq <= hav:
                    H1[i] -= vreq / (one_m_phi * dx1)
                else:
                    H1[i] = 0.0
                    R1[i] -= (vreq - hav) / dx1
        eta1 = R1 + H1
    return xs, eta1, H1


def evaluate_v1_planar_ramp(v1_nodes_by_id: dict[str, dict], v1_fdiags: dict[str, dict]) -> dict:
    R_d = V1_DISK_RADIUS_M
    weffs, ers, az_ratios = [], [], []
    per_az = {}
    for arm in [a for a in SUITE_ARMS if a["group"] == "V1_PLANAR_RAMP"]:
        aid = arm["arm_id"]
        nd = v1_nodes_by_id.get(aid)
        fd = v1_fdiags.get(aid)
        if not nd or not fd:
            return {"pass": False, "per_az": per_az}
        deg = float(arm["azimuth_deg"])
        rad = math.radians(deg)
        ca, sa = math.cos(rad), math.sin(rad)
        x, y, Q, R = nd["x"], nd["y"], nd["Q"], nd["R"]
        mask = (x * x + y * y) <= (0.62 * R_d) ** 2
        x_par = x[mask] * ca + y[mask] * sa
        y_perp = -x[mask] * sa + y[mask] * ca
        L_up = x_par + np.sqrt(np.maximum(0.0, R_d * R_d - y_perp * y_perp))
        R0_n = 1000.0 - 0.10 * x_par
        dEr = R0_n - R[mask]
        w_eff = float(np.mean(Q[mask] / L_up))
        er_norm = float(np.mean(dEr / (np.sqrt(L_up) * 0.10 * 1.0e-5)))
        az_r = float(fd["dual_azim_ratio_045"])
        weffs.append(w_eff)
        ers.append(er_norm)
        az_ratios.append(az_r)
        per_az[aid] = {"azimuth_deg": deg, "w_eff_m": w_eff, "Er_norm": er_norm, "dual_azim_ratio_045": az_r}

    q_span_pct = (max(weffs) - min(weffs)) / float(np.mean(weffs)) * 100.0
    er_span_pct = (max(ers) - min(ers)) / float(np.mean(ers)) * 100.0
    max_az_ratio = max(az_ratios)
    T = GATE_THRESHOLDS
    passed = bool(
        q_span_pct <= T["V1_Q_span_pct_max"]
        and er_span_pct <= T["V1_Er_span_pct_max"]
        and max_az_ratio <= T["V1_E_iso_max"]
    )
    return {
        "pass": passed,
        "Q_span_pct": q_span_pct,
        "Er_span_pct": er_span_pct,
        "max_dual_azim_ratio_045": max_az_ratio,
        "per_az": per_az,
    }


def evaluate_v2a_cone(nd: dict | None, diag: dict | None) -> dict:
    if not nd or not diag:
        return {"pass": False}
    r_n = np.hypot(nd["x"], nd["y"])
    eta_ex, peak_ex = exact_radial_roering_cone(r_n, R=V2A_DISK_RADIUS_M, U=3.0e-5, D=0.026, Sc=0.89)
    rms_pct = 100.0 * float(np.sqrt(np.mean((nd["eta"] - eta_ex) ** 2))) / peak_ex
    ann = (r_n >= 0.45 * V2A_DISK_RADIUS_M) & (r_n <= 0.55 * V2A_DISK_RADIUS_M)
    ratio = nd["eta"][ann] / eta_ex[ann]
    az_pct = 100.0 * float(np.std(ratio) / np.mean(ratio))
    mres = finite_or_none(diag.get("cumulative_rel_mass_residual"))
    T = GATE_THRESHOLDS
    passed = bool(
        rms_pct <= T["V2a_radial_rms_pct_max"]
        and az_pct <= T["V2a_azim_std_pct_max"]
        and mres is not None and mres <= T["V3_G1_cum_rel_mass_residual_max"]
    )
    return {
        "pass": passed,
        "peak_sim_m": float(np.max(nd["eta"])),
        "peak_exact_m": peak_ex,
        "radial_rms_pct": rms_pct,
        "azim_std_pct": az_pct,
        "cum_rel_mass_residual": mres,
    }


def evaluate_v2b_strip(nd_cp: dict | None, diag_cp: dict | None, nd_ps: dict | None, diag_ps: dict | None) -> dict:
    if not nd_cp or not diag_cp or not nd_ps or not diag_ps:
        return {"pass": False}
    T = GATE_THRESHOLDS
    # Pure-SPACE H_eq analytical invariant: H_eq = H_star * ln(1 + (Vs/r)*(1-Ff)*(Kr/Ks))
    H_eq_exact = 0.5 * math.log(1.0 + 2.0 * (1.0 - 0.2) * (4.0e-5 / 8.0e-5))
    int_ps = nd_ps["x"] > 50.0
    heq_rms_pct = 100.0 * float(np.sqrt(np.mean((nd_ps["H"][int_ps] - H_eq_exact) ** 2))) / H_eq_exact
    mres_ps = finite_or_none(diag_ps.get("cumulative_rel_mass_residual"))

    # Coupled strip vs fine 1D reference
    m_mid = (nd_cp["x"] > 100.0) & (nd_cp["x"] < 900.0)
    w_eff = float(np.mean(nd_cp["Q"][m_mid] / (1000.0 - nd_cp["x"][m_mid])))
    xs1, eta1, _H1 = solve_1d_coupled_strip_reference(w_eff)
    eta_ref_n = np.interp(nd_cp["x"], xs1, eta1)
    edges = np.linspace(0.0, 1000.0, 21)
    bsim, bref, bystd, bx = [], [], [], []
    for k in range(20):
        sel = (nd_cp["x"] >= edges[k]) & (nd_cp["x"] < edges[k + 1])
        if np.any(sel):
            bx.append(0.5 * (edges[k] + edges[k + 1]))
            bsim.append(float(np.mean(nd_cp["eta"][sel])))
            bref.append(float(np.mean(eta_ref_n[sel])))
            bystd.append(float(np.std(nd_cp["eta"][sel] - eta_ref_n[sel])))
    cp_rms_pct = 100.0 * float(np.sqrt(np.mean((np.asarray(bsim) - np.asarray(bref)) ** 2))) / float(np.max(eta1))
    mres_cp = finite_or_none(diag_cp.get("cumulative_rel_mass_residual"))

    passed = bool(
        cp_rms_pct <= T["V2b_coupled_rms_pct_max"]
        and heq_rms_pct <= T["V2b_pure_space_Heq_rms_pct_max"]
        and mres_cp is not None and mres_cp <= T["V3_G1_cum_rel_mass_residual_max"]
        and mres_ps is not None and mres_ps <= T["V3_G1_cum_rel_mass_residual_max"]
    )
    return {
        "pass": passed,
        "w_eff_m": w_eff,
        "coupled_peak_sim_m": float(np.max(nd_cp["eta"])),
        "coupled_peak_ref_m": float(np.max(eta1)),
        "coupled_width_avg_rms_pct": cp_rms_pct,
        "coupled_max_y_std_m": max(bystd) if bystd else None,
        "pure_space_Heq_exact_m": H_eq_exact,
        "pure_space_mean_H_m": float(np.mean(nd_ps["H"][int_ps])),
        "pure_space_Heq_rms_pct": heq_rms_pct,
        "cum_rel_mass_coupled": mres_cp,
        "cum_rel_mass_pure_space": mres_ps,
        "profile_bins": {"x_m": bx, "eta_sim_m": bsim, "eta_ref_m": bref},
    }


# ---------------------------------------------------------------------------
# Frozen CP113-B / CP114-B Morphometric & Spectral Operators (100% Unchanged!)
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
    from scipy import ndimage
    z = np.asarray(z, dtype=np.float64)
    mask = np.asarray(mask, dtype=bool)
    n_cells = int(np.sum(mask))
    if n_cells == 0:
        return {
            "n_cells": 0, "area_km2": 0.0, "relief_m": 0.0, "p95_minus_p05_m": None,
            "HI": None, "s50": None, "s90": None, "slope_IQR": None, "n_gt_1p25": 0,
            "Dd_km_per_km2": None, "valley_2edt_med_m": None, "k_sn_050_m": None, "theta": None,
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
    iqr = float(np.percentile(slp, 75.0) - np.percentile(slp, 25.0))
    n_gt_1p25 = int(np.sum(slp > 1.25))

    area_km2 = float(n_cells) * dx * dx / 1.0e6
    A_m2, L_m, S_d8 = topo["A_m2"], topo["L"], topo["S_d8"]
    ch010 = mask & (A_m2 >= 0.10e6)
    dd = float(np.sum(L_m[ch010]) / 1000.0) / area_km2
    edt_med = float(2.0 * np.median(ndimage.distance_transform_edt(~ch010)[mask]) * dx) if np.any(ch010) else None
    sel_k = ch010 & (S_d8 > 1.0e-4)
    ksn = float(np.median(S_d8[sel_k] * np.sqrt(A_m2[sel_k]))) if np.any(sel_k) else None
    sel_t = mask & (A_m2 >= 0.25e6) & (S_d8 > 1.0e-4)
    theta = None
    if int(np.sum(sel_t)) >= 5:
        x_t = np.log10(A_m2[sel_t])
        y_t = np.log10(S_d8[sel_t])
        if float(np.std(x_t)) > 1e-12:
            slope_t, _ = np.polyfit(x_t, y_t, 1)
            theta = float(-slope_t)

    return {
        "n_cells": n_cells, "area_km2": area_km2, "relief_m": relief, "p95_minus_p05_m": p95_p05,
        "HI": hi, "s50": s50, "s90": s90, "slope_IQR": iqr, "n_gt_1p25": n_gt_1p25,
        "Dd_km_per_km2": dd, "valley_2edt_med_m": edt_med, "k_sn_050_m": ksn, "theta": theta,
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
    selected, selected_masks = [], []
    union_mask = np.zeros((ny, nx), dtype=bool)
    for rank_idx, (cnt, _nmid, mid, area_km2) in enumerate(all_basins):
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


def compute_e_grid_iso_decomposition(z_int: np.ndarray) -> dict | None:
    z_det = plane_detrend(z_int)
    h, w = z_det.shape
    if float(np.max(np.abs(z_det))) <= 1e-12:
        return None
    win = np.outer(np.hanning(h), np.hanning(w))
    P = np.abs(np.fft.fft2(z_det * win)) ** 2
    fx = np.fft.fftfreq(w)[None, :]
    fy = np.fft.fftfreq(h)[:, None]
    fr = np.hypot(fx, fy)
    band = (fr >= 0.25) & (fr <= 0.50)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0

    def _ang_dist(target_deg):
        d = np.abs(ang - target_deg)
        return np.minimum(d, 180.0 - d)

    m_card = band & ((_ang_dist(0.0) <= 5.0) | (_ang_dist(90.0) <= 5.0))
    m_diag = band & ((_ang_dist(45.0) <= 5.0) | (_ang_dist(135.0) <= 5.0))
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)
    grid_band = band & (d45 <= 5.0)
    n_band = int(np.sum(band))
    tot_p = float(np.sum(P[band]))
    if n_band == 0 or tot_p <= 0.0:
        return None

    def _nr(mask):
        cnt = int(np.sum(mask))
        return float((float(np.sum(P[mask])) / tot_p) / (float(cnt) / float(n_band))) if cnt > 0 else None

    return {
        "E_grid_iso": _nr(grid_band),
        "cardinal_0_90_ratio": _nr(m_card),
        "diagonal_45_135_ratio": _nr(m_diag),
    }


def compute_flute_4_8_excess(z_int: np.ndarray, dx: float = DX) -> dict:
    z_det = plane_detrend(z_int)
    h, w = z_det.shape
    if float(np.max(np.abs(z_det))) <= 1e-12:
        return {"flute_4_8_excess": None, "psd_beta_2d_200_1000": None}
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
        return {"flute_4_8_excess": None, "psd_beta_2d_200_1000": None}
    edges = np.linspace(math.log(2.0 * math.pi / 1000.0), math.log(2.0 * math.pi / 200.0), 13)
    lk_ref = np.log(k[ref_mask])
    P_ref = P[ref_mask]
    bx, by = [], []
    for b in range(12):
        sel = (lk_ref >= edges[b]) & (lk_ref < edges[b + 1]) if b < 11 else (lk_ref >= edges[b]) & (lk_ref <= edges[b + 1])
        if np.any(sel):
            mp = float(np.mean(P_ref[sel]))
            if mp > 0.0:
                bx.append(float(np.mean(lk_ref[sel])))
                by.append(math.log(mp))
    if len(bx) < 3:
        return {"flute_4_8_excess": None, "psd_beta_2d_200_1000": None}
    slope, c0 = np.polyfit(np.asarray(bx, dtype=np.float64), np.asarray(by, dtype=np.float64), 1)
    beta_2d = float(-slope)
    flute_mask = off_axis & (fr > 1.0 / 200.0) & (fr <= 1.0 / 100.0)
    if not np.any(flute_mask):
        return {"flute_4_8_excess": None, "psd_beta_2d_200_1000": beta_2d}
    P_obs = float(np.sum(P[flute_mask]))
    P_fit = float(np.sum(np.exp(float(c0) - beta_2d * np.log(k[flute_mask]))))
    return {"flute_4_8_excess": (P_obs / P_fit) if P_fit > 0.0 else None, "psd_beta_2d_200_1000": beta_2d}


def compute_steep_slope_count(eta: np.ndarray, dx: float, dy: float, Sc: float) -> int:
    sx = np.abs(eta[:, 1:] - eta[:, :-1]) / dx
    sy = np.abs(eta[1:, :] - eta[:-1, :]) / dy
    max4 = np.maximum(np.maximum(sx[1:-1, :-1], sx[1:-1, 1:]), np.maximum(sy[:-1, 1:-1], sy[1:, 1:-1]))
    return int(np.sum(max4 > max(1e-3, float(Sc))))


def evaluate_g5_diagnostic(rec: dict | None) -> dict:
    """Compute FULL CP113-B 13-check G5 morphometrics strictly as NON-GATING DIAGNOSTIC (R3 B2!)."""
    T = GATE_THRESHOLDS
    r = rec or {}

    def _in(v, lo, hi):
        f = finite_or_none(v)
        return f is not None and lo <= f <= hi

    def _le(v, hi):
        f = finite_or_none(v)
        return f is not None and f <= hi

    checks = {
        "R_sub1_in_500_920": _in(r.get("R_sub1_m"), T["DIAG_G5_R_sub1_min_m"], T["DIAG_G5_R_sub1_max_m"]),
        "p95_p05_in_380_720": _in(r.get("p95_minus_p05_m"), T["DIAG_G5_p95_minus_p05_min_m"], T["DIAG_G5_p95_minus_p05_max_m"]),
        "W1_zn_M_BASIN_le_010": _le(r.get("W1_znorm_vs_M_BASIN"), T["DIAG_G5_W1_znorm_vs_M_BASIN_max"]),
        "W1_slp_M_BASIN_le_010": _le(r.get("W1_slope_vs_M_BASIN"), T["DIAG_G5_W1_slope_vs_M_BASIN_max"]),
        "W1_zn_EC_AB_le_014": _le(r.get("W1_znorm_vs_EC_AB"), T["DIAG_G5_W1_znorm_vs_EC_AB_max"]),
        "W1_slp_EC_AB_le_009": _le(r.get("W1_slope_vs_EC_AB"), T["DIAG_G5_W1_slope_vs_EC_AB_max"]),
        "s50_in_036_056": _in(r.get("s50"), T["DIAG_G5_s50_min"], T["DIAG_G5_s50_max"]),
        "s90_in_054_082": _in(r.get("s90"), T["DIAG_G5_s90_min"], T["DIAG_G5_s90_max"]),
        "n_gt_1p25_eq_0": (r.get("n_gt_1p25_emergent") == 0 and (r.get("n_emergent_ge2") or 0) >= 1),
        "Dd_in_165_235": _in(r.get("Dd_km_per_km2"), T["DIAG_G5_Dd_min"], T["DIAG_G5_Dd_max"]),
        "2edt_in_230_390": _in(r.get("valley_2edt_med_m"), T["DIAG_G5_2edt_med_min_m"], T["DIAG_G5_2edt_med_max_m"]),
        "ksn_050_in_85_155": _in(r.get("k_sn_050_m"), T["DIAG_G5_ksn_050_min_m"], T["DIAG_G5_ksn_050_max_m"]),
        "theta_in_035_065": _in(r.get("theta"), T["DIAG_G5_theta_min"], T["DIAG_G5_theta_max"]),
    }
    return {
        "epistemic_role": "NON_GATING_G5_DIAGNOSTIC_DEV_ONLY",
        "checks": checks,
        "n_passed": sum(1 for v in checks.values() if v),
        "n_total": len(checks),
        "all_13_pass": all(checks.values()),
    }


def _load_frozen_posthoc_assets_readonly(repo_root: Path | str) -> dict:
    """SOLE allowlisted np.load helper (STRICTLY post-hoc AFTER all 20 solver calls exit!)."""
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

    ref_j0_pin = IMMUTABLE_UPSTREAM_PINS["ref_npz_cp114_T2_ABL_J0"]
    j0_fp = repo / ref_j0_pin["path"]
    if sha256_file(j0_fp) != ref_j0_pin["sha256"]:
        raise GuardError("Certified E0_LOCKED T2-ABL-J0 .npz SHA mismatch")
    with np.load(j0_fp, allow_pickle=False) as dat:
        e0_j0 = {
            "eta": np.array(dat["eta"], dtype=np.float64, copy=True),
            "H": np.array(dat["H"], dtype=np.float64, copy=True),
        }
    return {"obs_25m": obs, "targets": targets, "e0_j0": e0_j0}


# ---------------------------------------------------------------------------
# MECE 32-State Verdict Router & Gate Evaluation (CP115A_R3 §2.3)
# ---------------------------------------------------------------------------
def classify_perm4a1_mece(g0: bool, v1_v2ab: bool, v2c: bool, v3: bool, v4: bool) -> tuple[str, str]:
    if not g0:
        return "ABORT_MESH_ABI_OR_NUMERIC_INVALIDITY", "ABORTED_INVALID"
    if v1_v2ab and v2c and v3 and v4:
        return "V1_PERM4A1_VORONOI_ISOTROPY_PASS", "SUPPORTED"
    if v1_v2ab and v3 and (v2c != v4):
        return "V2_PARTIAL_ISOTROPY_SPLIT", "PARTIAL_FAIL"
    if v1_v2ab and (not v3) and v2c and v4:
        return "V3_ISOTROPY_PASS_HYGIENE_DEFICIT", "PARTIAL_FAIL"
    return "V4_SYNTHETIC_OR_ISOTROPY_FALSIFIED", "FALSIFIED"


def mece_32_exhaustive_check() -> dict:
    counts = {b: 0 for b in MECE_BRANCHES}
    for mask in range(32):
        g0 = bool((mask >> 4) & 1)
        v12 = bool((mask >> 3) & 1)
        v2c = bool((mask >> 2) & 1)
        v3 = bool((mask >> 1) & 1)
        v4 = bool(mask & 1)
        br, vd = classify_perm4a1_mece(g0, v12, v2c, v3, v4)
        if br not in counts or not vd:
            return {"pass": False}
        counts[br] += 1
    expected = {
        "ABORT_MESH_ABI_OR_NUMERIC_INVALIDITY": 16,
        "V1_PERM4A1_VORONOI_ISOTROPY_PASS": 1,
        "V2_PARTIAL_ISOTROPY_SPLIT": 2,
        "V3_ISOTROPY_PASS_HYGIENE_DEFICIT": 1,
        "V4_SYNTHETIC_OR_ISOTROPY_FALSIFIED": 12,
    }
    return {"pass": (counts == expected and sum(counts.values()) == 32), "total_states": 32, "branch_counts": counts}


def evaluate_perm4a1_suite(
    arm_records: dict[str, dict],
    v1_eval: dict,
    v2a_eval: dict,
    v2b_eval: dict,
    omp_parity: dict,
    dt_self_w1: dict,
    seed_pair_rms: dict,
    g0_build_ok: bool,
) -> dict:
    T = GATE_THRESHOLDS

    # G0: Build/ABI + all 20 arms valid + mesh geometry invariants
    mesh_ok = True
    for a in SUITE_ARMS:
        r = arm_records.get(a["arm_id"])
        if not r:
            mesh_ok = False
            continue
        ok_a = bool(
            r.get("rc") == 0 and r.get("diag_ok") == 1 and r.get("finite_ok") is True
            and r.get("euler_chi") == T["G0_euler_chi_eq"]
            and r.get("n_neg_L_edges") == T["G0_neg_L_edges_eq"]
            and r.get("n_obtuse_outside") == T["G0_obtuse_outside_eq"]
            and r.get("n_missed_pixels") == T["G0_missed_pixels_eq"]
            and r.get("area_rel_err") is not None and r["area_rel_err"] <= T["G0_area_rel_err_max"]
            and r.get("min_d_ij_over_h") is not None and r["min_d_ij_over_h"] >= T["G0_min_d_ij_over_h_min"]
        )
        mesh_ok = mesh_ok and ok_a
    g0_pass = bool(g0_build_ok and mesh_ok)

    # V1 + V2a + V2b synthetic verification
    v1_v2ab_pass = bool(v1_eval.get("pass") and v2a_eval.get("pass") and v2b_eval.get("pass"))

    # V2c supercritical circular disk (R=3000 m, R_MID, J=0.0 -> E_grid_iso <= 1.15 on 168x168 inscribed square)
    r_v2c = arm_records.get("V2C-DISK-RMID")
    v2c_iso = finite_or_none(r_v2c.get("E_grid_iso_crop160")) if r_v2c else None
    v2c_mass = finite_or_none(r_v2c.get("cum_rel_mass_residual")) if r_v2c else None
    v2c_steep = r_v2c.get("n_4nb_gt_Sc") if r_v2c else None
    v2c_pass = bool(
        v2c_iso is not None and v2c_iso <= T["V2c_disk_E_grid_iso_max"]
        and v2c_mass is not None and v2c_mass <= T["V3_G1_cum_rel_mass_residual_max"]
        and v2c_steep is not None and int(v2c_steep) <= T["V3_G1_steep_cells_gt_Sc_max"]
    )

    # V3: Coast Range numerical hygiene (G1, G3, G4, G6)
    coast_ids = ("FV-P1", "FV-P2", "FV-P3", "FV-P1-DT", "FV-NC-U0", "FV-NC-DLOW", "FV-KLO", "FV-KHI")
    g1_per_arm = {}
    for aid in coast_ids:
        r = arm_records.get(aid)
        if not r:
            g1_per_arm[aid] = False
            continue
        is_dlow = (aid == "FV-NC-DLOW")
        steep_ok = True if is_dlow else (r.get("n_4nb_gt_Sc") is not None and int(r["n_4nb_gt_Sc"]) <= T["V3_G1_steep_cells_gt_Sc_max"])
        max_h_ok = True if is_dlow else (r.get("max_H_final_m") is not None and r["max_H_final_m"] < T["V3_G1_max_H_lt_m_non_dlow"])
        snaps_ok = True
        if aid == "FV-P1":
            snaps_ok = bool(
                r.get("snapshots_written") == T["V3_G1_p1_snaps_expected"]
                and r.get("snap_step0_eta_diff_m") == 0.0
                and r.get("snap_step0_H_diff_m") == 0.0
                and r.get("snap_terminal_eta_diff_m") == 0.0
                and r.get("snap_terminal_H_diff_m") == 0.0
            )
        g1_per_arm[aid] = bool(
            r.get("cum_rel_mass_residual") is not None and r["cum_rel_mass_residual"] <= T["V3_G1_cum_rel_mass_residual_max"]
            and r.get("ring_err_m") == 0.0
            and r.get("eta_RH_err_m") is not None and r["eta_RH_err_m"] <= T["V3_G1_eta_RH_tol_m"]
            and steep_ok and max_h_ok and snaps_ok
        )
    omp_ok = bool(
        omp_parity.get("max_abs_eta_m") == 0.0
        and omp_parity.get("max_abs_H_m") == 0.0
    )
    g1_pass = bool(all(g1_per_arm.values()) and omp_ok)

    # G3: dt/2 convergence (FV-P1-DT vs FV-P1)
    r_p1 = arm_records.get("FV-P1")
    r_dt = arm_records.get("FV-P1-DT")
    core3_keys = ("s50", "k_sn_050_m", "p95_minus_p05_m")
    all6_keys = ("R_sub1_m", "HI", "s50", "s90", "Dd_km_per_km2", "k_sn_050_m")
    g3_drifts = {}
    if r_p1 and r_dt:
        for k in set(core3_keys) | set(all6_keys):
            v1, v2 = finite_or_none(r_p1.get(k)), finite_or_none(r_dt.get(k))
            g3_drifts[k] = (abs(v2 - v1) / abs(v1)) if (v1 is not None and v2 is not None and abs(v1) > 1e-12) else None
    g3_core3_ok = all(g3_drifts.get(k) is not None and g3_drifts[k] <= T["V3_G3_core3_drift_max"] for k in core3_keys)
    g3_all6_ok = all(g3_drifts.get(k) is not None and g3_drifts[k] <= T["V3_G3_all6_drift_max"] for k in all6_keys)
    w1z_self = finite_or_none(dt_self_w1.get("W1_znorm_self"))
    w1s_self = finite_or_none(dt_self_w1.get("W1_slope_self"))
    g3_w1_ok = bool(
        w1z_self is not None and w1z_self <= T["V3_G3_W1_znorm_self_max"]
        and w1s_self is not None and w1s_self <= T["V3_G3_W1_slope_self_max"]
    )
    g3_pass = bool(g3_core3_ok and g3_all6_ok and g3_w1_ok)

    # G4: 3-seed robustness & non-trivial chaos (FV-P1, FV-P2, FV-P3)
    primary_3 = ("FV-P1", "FV-P2", "FV-P3")
    g4_basins_ok = all(
        arm_records.get(aid) is not None
        and (arm_records[aid].get("n_emergent_ge2") or 0) >= T["V3_G4_min_emergent_ge2"]
        and (finite_or_none(arm_records[aid].get("A_sub1_km2")) or 0.0) >= T["V3_G4_min_A_sub1_km2"]
        for aid in primary_3
    )
    g4_cv_keys = ("R_sub1_m", "HI", "s50", "Dd_km_per_km2", "k_sn_050_m")
    g4_cvs = {}
    for k in g4_cv_keys:
        vals = [finite_or_none((arm_records.get(aid) or {}).get(k)) for aid in primary_3]
        if all(v is not None for v in vals):
            arr = np.asarray(vals, dtype=np.float64)
            m = float(np.mean(arr))
            s = float(np.std(arr, ddof=1))
            g4_cvs[k] = (s / abs(m)) if abs(m) > 1e-12 else None
        else:
            g4_cvs[k] = None
    g4_cv_ok = all(g4_cvs.get(k) is not None and g4_cvs[k] <= T["V3_G4_cv_max"] for k in g4_cv_keys)
    pair_keys = ("FV-P1__FV-P2", "FV-P1__FV-P3", "FV-P2__FV-P3")
    g4_rms_ok = all(
        finite_or_none(seed_pair_rms.get(pk)) is not None
        and seed_pair_rms[pk] >= T["V3_G4_pairwise_rms_min_m"]
        for pk in pair_keys
    )
    g4_pass = bool(g4_basins_ok and g4_cv_ok and g4_rms_ok)

    # G6: Negative controls cleanly rejected (BOTH FV-NC-U0 and FV-NC-DLOW)
    r_u0 = arm_records.get("FV-NC-U0") or {}
    u0_rel = finite_or_none(r_u0.get("relief_interior_m"))
    u0_w1s = finite_or_none(r_u0.get("W1_slope_interior_vs_M_BASIN"))
    u0_ok = bool(
        u0_rel is not None and u0_rel < T["V3_G6_u0_relief_lt_m"]
        and u0_w1s is not None and u0_w1s > T["V3_G6_u0_W1_slope_gt"]
    )
    r_dl = arm_records.get("FV-NC-DLOW") or {}
    use_em_dl = (r_dl.get("n_emergent_ge2") or 0) >= 1
    dl_dd = finite_or_none(r_dl.get("Dd_km_per_km2") if use_em_dl else r_dl.get("Dd_interior_km_per_km2"))
    dl_s90 = finite_or_none(r_dl.get("s90") if use_em_dl else r_dl.get("s90_interior"))
    dl_w1s = finite_or_none(r_dl.get("W1_slope_vs_M_BASIN") if use_em_dl else r_dl.get("W1_slope_interior_vs_M_BASIN"))
    dl_iso = finite_or_none(r_dl.get("E_grid_iso_full"))
    dl_n4 = r_dl.get("n_4nb_gt_Sc")
    dlow_triggers = {
        "Dd_gt_2p60": bool(dl_dd is not None and dl_dd > T["V3_G6_dlow_Dd_gt"]),
        "s90_gt_0p85": bool(dl_s90 is not None and dl_s90 > T["V3_G6_dlow_s90_gt"]),
        "W1_slope_gt_0p14": bool(dl_w1s is not None and dl_w1s > T["V3_G6_dlow_W1_slope_gt"]),
        "E_grid_iso_gt_1p45": bool(dl_iso is not None and dl_iso > T["V3_G6_dlow_E_grid_iso_gt"]),
        "n_4nb_gt_Sc_gt_39": bool(dl_n4 is not None and int(dl_n4) > T["V3_G6_dlow_n_4nb_gt_Sc_gt"]),
    }
    dlow_ok = any(dlow_triggers.values())
    g6_pass = bool(u0_ok and dlow_ok)

    v3_pass = bool(g1_pass and g3_pass and g4_pass and g6_pass)

    # V4: Decisive G2 isotropy closure on 3/3 J=0 seeds (BOTH full interior AND 160x160 central crop!)
    v4_detail = {}
    for aid in ("FV-P1", "FV-P2", "FV-P3", "FV-P1-DT"):
        r = arm_records.get(aid) or {}
        ef = finite_or_none(r.get("E_grid_iso_full"))
        ec = finite_or_none(r.get("E_grid_iso_crop160"))
        fl = finite_or_none(r.get("flute_4_8_excess"))
        b2 = finite_or_none(r.get("psd_beta_2d_200_1000"))
        ok_s = bool(
            ef is not None and ef <= T["V4_G2_E_grid_iso_full_max"]
            and ec is not None and ec <= T["V4_G2_E_grid_iso_crop160_max"]
            and fl is not None and fl <= T["V4_G2_flute_4_8_max"]
            and b2 is not None and T["V4_G2_beta_2d_min"] <= b2 <= T["V4_G2_beta_2d_max"]
        )
        v4_detail[aid] = {
            "E_grid_iso_full": ef, "E_grid_iso_crop160": ec,
            "flute_4_8_excess": fl, "beta_2D": b2, "pass": ok_s,
        }
    v4_pass = all(v4_detail[aid]["pass"] for aid in primary_3)

    # Non-gating G5 diagnostics (strictly decoupled per R3 B2!)
    g5_diag = {
        aid: evaluate_g5_diagnostic(arm_records.get(aid))
        for aid in ("FV-P1", "FV-P2", "FV-P3", "FV-P1-DT", "FV-KLO", "FV-KHI")
    }

    branch, verdict = classify_perm4a1_mece(g0_pass, v1_v2ab_pass, v2c_pass, v3_pass, v4_pass)
    return {
        "gates": {
            "G0_MESH_ABI": g0_pass,
            "V1_V2AB_SYNTHETIC": v1_v2ab_pass,
            "V2C_DISK_ISO": v2c_pass,
            "V3_HYGIENE_G1_G3_G4_G6": v3_pass,
            "V4_G2_ISOTROPY_CLOSURE": v4_pass,
        },
        "branch": branch,
        "verdict": verdict,
        "V1_detail": v1_eval,
        "V2a_detail": v2a_eval,
        "V2b_detail": v2b_eval,
        "V2c_detail": {"E_grid_iso_inscribed_168": v2c_iso, "cum_rel_mass_residual": v2c_mass, "n_4nb_gt_Sc": v2c_steep, "pass": v2c_pass},
        "V3_detail": {
            "G1_pass": g1_pass, "G1_per_arm": g1_per_arm, "omp_parity": omp_parity, "omp_ok": omp_ok,
            "G3_pass": g3_pass, "G3_drifts": g3_drifts, "G3_self_W1": dt_self_w1,
            "G4_pass": g4_pass, "G4_cvs": g4_cvs, "G4_pairwise_rms": seed_pair_rms,
            "G6_pass": g6_pass, "G6_u0_ok": u0_ok, "G6_dlow_ok": dlow_ok, "G6_dlow_triggers": dlow_triggers,
        },
        "V4_detail": v4_detail,
        "NON_GATING_G5_DIAGNOSTIC_DEV_ONLY": g5_diag,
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
    solver_side_fns = {"_solver_child_main", "run_fv_in_child", "_fill_struct", "generate_pink_noise_ic", "build_ic_for_arm"}

    class _V(ast.NodeVisitor):
        def __init__(self):
            self.fn_stack = []

        def visit_FunctionDef(self, node):
            self.fn_stack.append(node.name)
            self.generic_visit(node)
            self.fn_stack.pop()

        def visit_Import(self, node):
            for a in node.names:
                if any(t in a.name for t in ("run_v98", "run_v99", "run_v100", "run_v101", "run_v102", "run_v103", "run_v104", "run_v105b")):
                    predecessor_imports.append(a.name)
                if a.name == "importlib":
                    dynamic_imports.append(a.name)

        def visit_ImportFrom(self, node):
            mod = node.module or ""
            if any(t in mod for t in ("run_v98", "run_v99", "run_v100", "run_v101", "run_v102", "run_v103", "run_v104", "run_v105b")):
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
    posthoc_npload = (len(np_load_sites) == 2 and all(s[0] == "_load_frozen_posthoc_assets_readonly" for s in np_load_sites))
    passed = bool(
        not forbidden_cols and not predecessor_imports and not dynamic_imports
        and single_cdll and posthoc_npload and not solver_side_leaks
    )
    return {
        "csv_col_count": len(LEDGER_CSV_COLS),
        "forbidden_csv_cols": forbidden_cols,
        "predecessor_imports": predecessor_imports,
        "dynamic_imports": dynamic_imports,
        "np_load_sites": np_load_sites,
        "ctypes_load_sites": ctypes_load_sites,
        "single_cdll_in_spawned_child_only": single_cdll,
        "posthoc_only_np_load": posthoc_npload,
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
    if not abi_check_fv(pkg, repo_root)["pass"]:
        raise GuardError("FV ABI check failed")
    if not check_firewall_and_ast()["pass"]:
        raise GuardError("AST firewall check failed")
    return man


def guard_selftest(repo_root: Path | str) -> dict:
    out = {}
    with tempfile.TemporaryDirectory(prefix="cp116b_guard_") as td_s:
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
# Visualization (FV-P1 vs E0_LOCKED J=0 vs Elder Creek + V1-V4 Summary PNGs)
# ---------------------------------------------------------------------------
def _mpl():
    os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mpl_cp116b"))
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
    return np.clip(np.sin(alt) * np.cos(slp) + np.cos(alt) * np.sin(slp) * np.cos(az - asp), 0.0, 1.0)


def _azimuthal_power_profile(z_int: np.ndarray, n_bins: int = 36) -> tuple[np.ndarray, np.ndarray]:
    z_det = plane_detrend(z_int)
    h, w = z_det.shape
    edges = np.linspace(0.0, 180.0, n_bins + 1)
    centers = 0.5 * (edges[:-1] + edges[1:])
    if float(np.max(np.abs(z_det))) <= 1e-12:
        return centers, np.ones(n_bins, dtype=np.float64)
    win = np.outer(np.hanning(h), np.hanning(w))
    P = np.abs(np.fft.fft2(z_det * win)) ** 2
    fx = np.fft.fftfreq(w)[None, :]
    fy = np.fft.fftfreq(h)[:, None]
    fr = np.hypot(fx, fy)
    band = (fr >= 0.25) & (fr <= 0.50)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0
    mean_p = float(np.mean(P[band])) if np.any(band) else 1.0
    prof = np.ones(n_bins, dtype=np.float64)
    for k in range(n_bins):
        sel = band & (ang >= edges[k]) & (ang < edges[k + 1])
        if np.any(sel) and mean_p > 0.0:
            prof[k] = float(np.mean(P[sel])) / mean_p
    return centers, prof


def render_comparison_png(
    out_path: Path,
    eta_fvp1: np.ndarray,
    eta_v2c: np.ndarray | None,
    eta_e0_j0: np.ndarray,
    obs_dem: np.ndarray,
    rec_fvp1: dict,
    ev: dict,
) -> None:
    plt = _mpl()
    from matplotlib.patches import Rectangle
    fig, axes = plt.subplots(2, 3, figsize=(17.2, 10.4), dpi=130)
    ef_s = _fmt_f(rec_fvp1.get("E_grid_iso_full"), ".3f")
    ec_s = _fmt_f(rec_fvp1.get("E_grid_iso_crop160"), ".3f")
    fig.suptitle(
        f"CP116-B / PERM_4A-1: Voronoi-Delaunay FV FV-P1 (J=0.0) vs Certified E0_LOCKED T2-ABL-J0 (J=0.0) vs Elder Creek 3DEP (DEV_ONLY)\n"
        f"Verdict={ev['verdict']} ({ev['branch']}) | FV-P1 E_grid_iso={ef_s} full / {ec_s} crop160 "
        f"(vs E0_LOCKED J=0: {CERTIFIED_E0_J0_BASELINES['T2_ABL_J0_E_grid_iso_full']:.3f} / {CERTIFIED_E0_J0_BASELINES['T2_ABL_J0_E_grid_iso_crop160']:.3f})",
        fontsize=10.8, fontweight="bold", y=0.985,
    )

    ny_s, nx_s = eta_fvp1.shape
    ny_o, nx_o = obs_dem.shape
    ext_fv = [0.0, (nx_s - 1) * DX / 1000.0, 0.0, (ny_s - 1) * DY / 1000.0]
    ext_e0 = [0.0, nx_s * DX / 1000.0, 0.0, ny_s * DY / 1000.0]
    ext_obs = [0.0, nx_o * DX / 1000.0, 0.0, ny_o * DY / 1000.0]
    for ax, arr, ext_p, ttl in (
        (axes[0, 0], eta_fvp1, ext_fv, f"FV-P1 Voronoi FV (J=0.0, s_1)\nR_sub1={_fmt_f(rec_fvp1.get('R_sub1_m'), '.1f')} m | E_iso={ef_s}/{ec_s}"),
        (axes[0, 1], eta_e0_j0, ext_e0, f"Certified E0_LOCKED T2-ABL-J0 (J=0.0)\nR_sub1={CERTIFIED_E0_J0_BASELINES['T2_ABL_J0_R_sub1_m']:.1f} m | E_iso=1.740/1.764"),
        (axes[0, 2], obs_dem - float(np.min(obs_dem)), ext_obs, f"Measured Elder Creek 3DEP (DEV_ONLY)\natt105d2 (955ff7d6...), {ext_obs[1]:.2f}x{ext_obs[3]:.3f} km @ 25 m"),
    ):
        im = ax.imshow(arr, cmap="terrain", vmin=0.0, vmax=900.0, origin="lower", extent=ext_p, aspect="equal")
        ax.imshow(hillshade(arr), cmap="gray", alpha=0.35, origin="lower", extent=ext_p, aspect="equal")
        ax.set_title(ttl, fontsize=9.2)
        ax.set_xlabel("x (km)")
        ax.set_ylabel("y (km)")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03, label="Rel. Elev (m)")

    # (1, 0): V2c supercritical circular disk R = 3000 m + inscribed 168x168 box
    ax_d = axes[1, 0]
    if eta_v2c is not None:
        ext_d = [-3.0, 3.0, -3.0, 3.0]
        im_d = ax_d.imshow(eta_v2c, cmap="terrain", vmin=0.0, vmax=900.0, origin="lower", extent=ext_d, aspect="equal")
        ax_d.imshow(hillshade(eta_v2c), cmap="gray", alpha=0.35, origin="lower", extent=ext_d, aspect="equal")
        ax_d.add_patch(Rectangle((-2.1, -2.1), 4.2, 4.2, fill=False, edgecolor="#d62728", linestyle="--", linewidth=1.4))
        v2c_iso_s = _fmt_f((ev.get("V2c_detail") or {}).get("E_grid_iso_inscribed_168"), ".3f")
        ax_d.set_title(f"V2c Supercritical Disk (R=3 km, J=0.0)\nInscribed 168x168 E_iso={v2c_iso_s} (<=1.15)", fontsize=9.2)
        ax_d.set_xlabel("x (km)")
        ax_d.set_ylabel("y (km)")
        fig.colorbar(im_d, ax=ax_d, fraction=0.046, pad=0.03, label="Elev (m)")
    else:
        ax_d.text(0.5, 0.5, "V2c Disk Missing", ha="center", va="center")

    # (1, 1): Azimuthal FFT spectral power in [50, 100] m band
    ax_a = axes[1, 1]
    ang_fv, p_fv = _azimuthal_power_profile(eta_fvp1[1:-1, 1:-1])
    ang_e0, p_e0 = _azimuthal_power_profile(eta_e0_j0[1:-1, 1:-1])
    ax_a.plot(ang_e0, p_e0, "--", color="#d62728", linewidth=1.7, label="E0_LOCKED T2-ABL-J0 (Cartesian)")
    ax_a.plot(ang_fv, p_fv, "-", color="#1f77b4", linewidth=2.0, label="FV-P1 (Voronoi-Delaunay FV)")
    ax_a.axhline(1.0, color="#555555", linestyle=":", linewidth=1.0, label="Isotropic Ideal (1.0)")
    for d in (0, 45, 90, 135):
        ax_a.axvline(d, color="#999999", linestyle=":", alpha=0.5)
    ax_a.set_xlim(0.0, 180.0)
    ax_a.set_xlabel("Wavevector Azimuth (deg)")
    ax_a.set_ylabel("Normalized [50-100 m] Power")
    ax_a.set_title("Azimuthal High-k Spectral Power (J=0.0)", fontsize=9.2)
    ax_a.grid(alpha=0.25)
    ax_a.legend(fontsize=8.2, loc="upper right")

    # (1, 2): Slope CDF & G5 diagnostic comparison (DEV_ONLY)
    ax_c = axes[1, 2]
    for arr, lbl, col, ls in (
        (eta_fvp1[1:-1, 1:-1], f"FV-P1 Voronoi (J=0, IQR={_fmt_f(rec_fvp1.get('slope_IQR'), '.3f')})", "#1f77b4", "-"),
        (eta_e0_j0[1:-1, 1:-1], f"E0_LOCKED J=0 (IQR={CERTIFIED_E0_J0_BASELINES['T2_ABL_J0_slope_IQR']:.3f})", "#d62728", "--"),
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
    ax_c.set_title("Slope CDF (Non-Gating G5 Diagnostic, DEV_ONLY)", fontsize=9.2)
    ax_c.grid(alpha=0.3)
    ax_c.legend(fontsize=8.0, loc="lower right")

    fig.tight_layout(rect=[0.0, 0.01, 1.0, 0.93])
    fig.savefig(out_path, dpi=130)
    plt.close(fig)
    os.chmod(out_path, 0o644)


def render_summary_png(out_path: Path, arm_records: dict[str, dict], ev: dict, v2a_nodes: dict | None = None) -> None:
    plt = _mpl()
    fig, axes = plt.subplots(2, 2, figsize=(15.4, 9.8), dpi=130)
    fig.suptitle(
        f"CP116-B / PERM_4A-1 Verification (V1-V4) & E_grid_iso Summary — VERDICT: {ev['verdict']} ({ev['branch']})\n"
        "SYNTHETIC_VERIFICATION_V1_V2 PANELS (A, B) STRICTLY SEPARATED FROM COAST_RANGE_J0_DEV_ONLY PANELS (C, D)",
        fontsize=10.5, fontweight="bold", y=0.985,
    )

    # Panel A: V1 (6 azimuths) + V2a radial cone summary (SYNTHETIC)
    ax = axes[0, 0]
    v1d = (ev.get("V1_detail") or {}).get("per_az") or {}
    degs = list(V1_AZIMUTHS_DEG)
    v1_names = ("V1-AZ-000", "V1-AZ-015", "V1-AZ-022P5", "V1-AZ-030", "V1-AZ-045", "V1-AZ-067P5")
    q_vals = [float((v1d.get(n) or {}).get("w_eff_m") or 0.0) for n in v1_names]
    q_mean = float(np.mean(q_vals)) if any(v > 0 for v in q_vals) else 1.0
    q_rel = [100.0 * (v / q_mean - 1.0) if v > 0 else 0.0 for v in q_vals]
    er_vals = [float((v1d.get(n) or {}).get("Er_norm") or 0.0) for n in v1_names]
    er_mean = float(np.mean(er_vals)) if any(v > 0 for v in er_vals) else 1.0
    er_rel = [100.0 * (v / er_mean - 1.0) if v > 0 else 0.0 for v in er_vals]
    xs = np.arange(len(degs))
    ax.bar(xs - 0.18, q_rel, 0.35, label="Q/L_up dev (%)", color="#1f77b4")
    ax.bar(xs + 0.18, er_rel, 0.35, label="Er_norm dev (%)", color="#ff7f0e")
    ax.axhline(0.5, color="#d62728", linestyle="--", linewidth=1.0, label="+-0.5% (1% span band)")
    ax.axhline(-0.5, color="#d62728", linestyle="--", linewidth=1.0)
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{d:g} deg" for d in degs], fontsize=8.5)
    ax.set_ylabel("Deviation from 6-Azimuth Mean (%)")
    v2a = ev.get("V2a_detail") or {}
    ax.set_title(
        f"SYNTHETIC V1 (Q={_fmt_f((ev.get('V1_detail') or {}).get('Q_span_pct'), '.2f')}%, Er={_fmt_f((ev.get('V1_detail') or {}).get('Er_span_pct'), '.2f')}%) "
        f"| V2a Cone RMS={_fmt_f(v2a.get('radial_rms_pct'), '.3f')}%",
        fontsize=8.9,
    )
    ax.grid(alpha=0.25, axis="y")
    ax.legend(fontsize=8.0)

    # Panel B: V2b Coupled 1D Strip Profile (SYNTHETIC)
    ax = axes[0, 1]
    v2b = ev.get("V2b_detail") or {}
    pb = v2b.get("profile_bins") or {}
    if pb.get("x_m"):
        ax.plot(pb["x_m"], pb["eta_ref_m"], "--", color="#d62728", linewidth=2.0, label="1D Coupled SPACE+Roering Ref")
        ax.plot(pb["x_m"], pb["eta_sim_m"], "o-", color="#1f77b4", markersize=4.5, linewidth=1.5, label="Voronoi FV Width-Avg")
        ax.legend(fontsize=8.2, loc="lower right")
    ax.set_xlabel("Distance from Outlet x (m)")
    ax.set_ylabel("Steady Elevation eta (m)")
    ax.set_title(
        f"SYNTHETIC V2b Strip: Coupled RMS={_fmt_f(v2b.get('coupled_width_avg_rms_pct'), '.2f')}% (<=1%) | "
        f"Pure-SPACE H_eq RMS={_fmt_f(v2b.get('pure_space_Heq_rms_pct'), '.2f')}%",
        fontsize=8.9,
    )
    ax.grid(alpha=0.25)

    # Panel C: Decisive V4 G2 E_grid_iso Closure vs E0_LOCKED T2-ABL-J0 (COAST_RANGE_J0_DEV_ONLY)
    ax = axes[1, 0]
    labels = ["E0 J=0\n(Cart.)", "V2c\nDisk", "FV-P1\n(s_1)", "FV-P2\n(s_2)", "FV-P3\n(s_3)", "FV-DT\n(dt/2)"]
    full_vals = [
        CERTIFIED_E0_J0_BASELINES["T2_ABL_J0_E_grid_iso_full"],
        float((ev.get("V2c_detail") or {}).get("E_grid_iso_inscribed_168") or 0.0),
        float((arm_records.get("FV-P1") or {}).get("E_grid_iso_full") or 0.0),
        float((arm_records.get("FV-P2") or {}).get("E_grid_iso_full") or 0.0),
        float((arm_records.get("FV-P3") or {}).get("E_grid_iso_full") or 0.0),
        float((arm_records.get("FV-P1-DT") or {}).get("E_grid_iso_full") or 0.0),
    ]
    crop_vals = [
        CERTIFIED_E0_J0_BASELINES["T2_ABL_J0_E_grid_iso_crop160"],
        float((ev.get("V2c_detail") or {}).get("E_grid_iso_inscribed_168") or 0.0),
        float((arm_records.get("FV-P1") or {}).get("E_grid_iso_crop160") or 0.0),
        float((arm_records.get("FV-P2") or {}).get("E_grid_iso_crop160") or 0.0),
        float((arm_records.get("FV-P3") or {}).get("E_grid_iso_crop160") or 0.0),
        float((arm_records.get("FV-P1-DT") or {}).get("E_grid_iso_crop160") or 0.0),
    ]
    x = np.arange(len(labels))
    ax.bar(x[0] - 0.18, full_vals[0], 0.35, color="#d62728", label="E0_LOCKED J=0 (Full / Crop)")
    ax.bar(x[0] + 0.18, crop_vals[0], 0.35, color="#ff9896")
    ax.bar(x[1:] - 0.18, full_vals[1:], 0.35, color="#1f77b4", label="Voronoi FV Full (or V2c 168^2)")
    ax.bar(x[1:] + 0.18, crop_vals[1:], 0.35, color="#6baed6", label="Voronoi FV Central 160x160")
    ax.axhline(1.25, color="#2ca02c", linestyle="--", linewidth=1.4, label="V4 G2 Gate (<=1.25)")
    ax.axhline(1.15, color="#9467bd", linestyle=":", linewidth=1.2, label="V2c Disk Gate (<=1.15)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.3)
    ax.set_ylabel("E_grid_iso (Ideal 1.00)")
    ax.set_title(f"COAST_RANGE_J0_DEV_ONLY V4: G2 Isotropy Closure ({'PASS' if ev['gates']['V4_G2_ISOTROPY_CLOSURE'] else 'FAIL'})", fontsize=9.0)
    ax.grid(alpha=0.25, axis="y")
    ax.legend(fontsize=7.8, loc="upper right")

    # Panel D: V3 G3 dt/2 Drifts & G4 CVs + Non-Gating G5 Diagnostic Summary (DEV_ONLY)
    ax = axes[1, 1]
    v3 = ev.get("V3_detail") or {}
    dr = v3.get("G3_drifts") or {}
    m_keys = ["s50", "k_sn_050_m", "p95_minus_p05_m", "R_sub1_m", "HI", "s90", "Dd_km_per_km2"]
    m_vals = [100.0 * float(dr.get(k) or 0.0) for k in m_keys]
    ax.bar(np.arange(len(m_keys)), m_vals, color=["#1f77b4"] * 3 + ["#7f7f7f"] * 4)
    ax.axhline(2.5, color="#1f77b4", linestyle="--", label="Core-3 Gate (<=2.5%)")
    ax.axhline(5.0, color="#d62728", linestyle=":", label="All-6 Gate (<=5.0%)")
    ax.set_xticks(np.arange(len(m_keys)))
    ax.set_xticklabels(["s50", "k_sn", "p95-05", "R_sub1", "HI", "s90", "Dd"], fontsize=8.5)
    ax.set_ylabel("FV-P1 vs FV-P1-DT Rel. Drift (%)")
    g5_p1 = (ev.get("NON_GATING_G5_DIAGNOSTIC_DEV_ONLY") or {}).get("FV-P1") or {}
    ax.set_title(
        f"V3 G3 Drifts ({'PASS' if v3.get('G3_pass') else 'FAIL'}) | "
        f"Non-Gating G5 Diag FV-P1: {g5_p1.get('n_passed', 'NA')}/13",
        fontsize=9.0,
    )
    ax.grid(alpha=0.25, axis="y")
    ax.legend(fontsize=8.0)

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


def _summarize_fv_arm(arm: dict, res: dict) -> tuple[dict, np.ndarray | None, np.ndarray | None, np.ndarray | None]:
    cfg = arm["cfg"]
    fv = arm["fv_cfg"]
    ny, nx = int(cfg["ny"]), int(cfg["nx"])
    diag = res.get("diag") if isinstance(res.get("diag"), dict) else {}
    fdiag = res.get("fv_diag") if isinstance(res.get("fv_diag"), dict) else {}
    eta2d = R2d = H2d = None
    finite_ok = False
    ring_err = None
    eta_rh_err = None
    if res.get("ok"):
        eta2d = np.asarray(res["eta"], dtype=np.float64).reshape(ny, nx)
        R2d = np.asarray(res["R"], dtype=np.float64).reshape(ny, nx)
        H2d = np.asarray(res["H"], dtype=np.float64).reshape(ny, nx)
        finite_ok = bool(np.all(np.isfinite(eta2d)) and np.all(np.isfinite(R2d)) and np.all(np.isfinite(H2d)))
        if finite_ok:
            eta_rh_err = float(np.max(np.abs(eta2d - (R2d + H2d))))
            if int(fv["fv_domain_shape"]) == 0:
                ring_err = float(max(
                    np.max(np.abs(eta2d[0, :])), np.max(np.abs(eta2d[-1, :])),
                    np.max(np.abs(eta2d[:, 0])), np.max(np.abs(eta2d[:, -1])),
                    np.max(np.abs(H2d[0, :])), np.max(np.abs(H2d[-1, :])),
                    np.max(np.abs(H2d[:, 0])), np.max(np.abs(H2d[:, -1])),
                ))
    h = math.sqrt(float(cfg["dx"]) * float(cfg["dy"]))
    min_d = finite_or_none(fdiag.get("min_d_ij_m"))
    sinfo = res.get("snap_info") or {}
    n_steps = int(cfg["n_steps"])
    rec = {
        "arm_num": arm["arm_num"],
        "arm_id": arm["arm_id"],
        "group": arm["group"],
        "row_domain": arm["row_domain"],
        "checkpoint": CHECKPOINT,
        "attempt": EXEC_ATTEMPT,
        "perm_scope": PERM_SCOPE,
        "domain_shape": int(fv["fv_domain_shape"]),
        "mesh_seed": int(fv["fv_mesh_seed"]),
        "seed_id": arm.get("seed_id"),
        "nx": nx,
        "ny": ny,
        "n_nodes": fdiag.get("n_nodes"),
        "n_tris": fdiag.get("n_tris"),
        "n_edges": fdiag.get("n_undirected_edges"),
        "n_steps": n_steps,
        "duration_yr": float(cfg["duration_yr"]),
        "dt_yr": float(cfg["duration_yr"]) / float(max(1, n_steps)),
        "record_stride": int(cfg["record_stride"]),
        "fv_strang_split": int(fv["fv_strang_split"]),
        "fv_n_threads": int(fv["fv_n_threads"]),
        "rc": res.get("rc"),
        "diag_ok": diag.get("ok"),
        "finite_ok": finite_ok,
        "area_rel_err": finite_or_none(fdiag.get("area_rel_err")),
        "min_d_ij_over_h": (min_d / h) if min_d is not None else None,
        "n_neg_L_edges": fdiag.get("n_neg_L_edges"),
        "n_obtuse_outside": fdiag.get("n_obtuse_outside"),
        "n_missed_pixels": fdiag.get("n_missed_pixels"),
        "euler_chi": fdiag.get("euler_chi"),
        "dual_azim_ratio_045": finite_or_none(fdiag.get("dual_azim_ratio_045")),
        "cum_rel_mass_residual": finite_or_none(diag.get("cumulative_rel_mass_residual")),
        "max_step_rel_mass_residual": finite_or_none(diag.get("max_step_rel_mass_residual")),
        "ring_err_m": ring_err,
        "eta_RH_err_m": eta_rh_err,
        "total_diff_substeps": diag.get("total_diff_substeps"),
        "n_4nb_gt_Sc": compute_steep_slope_count(eta2d, float(cfg["dx"]), float(cfg["dy"]), float(cfg["S_crit"])) if finite_ok else None,
        "max_slope_final": finite_or_none(diag.get("max_slope_final")),
        "mean_H_final_m": finite_or_none(diag.get("mean_H_final")),
        "max_H_final_m": finite_or_none(diag.get("max_H_final")),
        "snapshots_written": diag.get("snapshots_written"),
        "snap_step0_eta_diff_m": sinfo.get("snap_step0_eta_max_diff_m"),
        "snap_step0_H_diff_m": sinfo.get("snap_step0_H_max_diff_m"),
        "snap_terminal_eta_diff_m": sinfo.get("snap_terminal_eta_max_diff_m"),
        "snap_terminal_H_diff_m": sinfo.get("snap_terminal_H_max_diff_m"),
        "wall_mesh_s": finite_or_none(fdiag.get("wall_mesh_s")),
        "wall_diff_s": finite_or_none(diag.get("wall_diff_s")),
        "wall_fluvial_s": finite_or_none(diag.get("wall_fluvial_s")),
        "wall_proj_s": finite_or_none(fdiag.get("wall_proj_s")),
        "wall_total_s": finite_or_none(diag.get("wall_total_s")),
        "child_wall_s": finite_or_none(res.get("child_wall_s")),
        "synth_metric_primary": None,
        "synth_metric_secondary": None,
        "E_grid_iso_full": None,
        "E_grid_iso_crop160": None,
        "E_grid_iso_cardinal": None,
        "E_grid_iso_diagonal": None,
        "flute_4_8_excess": None,
        "psd_beta_2d_200_1000": None,
        "n_emergent_ge2": None,
        "A_sub1_km2": None,
        "R_sub1_m": None,
        "p95_minus_p05_m": None,
        "HI": None,
        "s50": None,
        "s90": None,
        "slope_IQR": None,
        "Dd_km_per_km2": None,
        "valley_2edt_med_m": None,
        "k_sn_050_m": None,
        "theta": None,
        "W1_znorm_vs_M_BASIN": None,
        "W1_slope_vs_M_BASIN": None,
        "W1_znorm_vs_EC_AB": None,
        "W1_slope_vs_EC_AB": None,
        "diag_G5_n_passed_of_13": None,
    }
    return rec, eta2d, R2d, H2d


def execute_suite(
    out_root: Path | str,
    repo_root: Path | str,
    lib_abs: str,
    lib_sha: str,
    solver=None,
) -> dict:
    """Execute the 20-call bounded offline PERM_4A-1 suite in 2 strict causal phases:
    Phase 1 runs ALL 20 Voronoi FV solver calls BEFORE Phase 2 loads frozen att105d2 & E0_LOCKED J=0."""
    t_suite_start = time.perf_counter()
    res_dir = Path(out_root) / "results"
    if res_dir.exists():
        raise GuardError("results/ already exists")
    res_dir.mkdir(parents=True, exist_ok=False)

    budget = SolverBudget(CAPS["max_solver_calls"])
    arm_records: dict[str, dict] = {}
    arrays_cache: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    nodes_cache: dict[str, dict] = {}
    diag_cache: dict[str, dict] = {}
    fdiag_cache: dict[str, dict] = {}
    failures: list[dict] = []

    def _record_result(arm: dict, res: dict):
        aid = arm["arm_id"]
        rec, e2, r2, h2 = _summarize_fv_arm(arm, res)
        arm_records[aid] = rec
        if isinstance(res.get("diag"), dict):
            diag_cache[aid] = res["diag"]
        if isinstance(res.get("fv_diag"), dict):
            fdiag_cache[aid] = res["fv_diag"]
        if res.get("nodes") is not None:
            nodes_cache[aid] = res["nodes"]
        if e2 is not None and r2 is not None and h2 is not None:
            arrays_cache[aid] = (e2, r2, h2)
        else:
            failures.append({"arm_num": arm["arm_num"], "arm_id": aid, "stage": "solver", "reason": str(res.get("error")), "detail": ""})

    def _run_one(arm: dict, snap_out: str | None = None):
        budget.consume()
        if time.perf_counter() - t_suite_start > CAPS["total_wall_s"]:
            raise GuardError("Total suite wall cap exceeded")
        R0 = build_ic_for_arm(arm)
        if solver is not None:
            return solver(arm, R0, snap_out)
        return run_fv_in_child(
            lib_abs, lib_sha, repo_root, arm["cfg"], arm["fv_cfg"], R0,
            want_nodes=bool(arm.get("want_nodes")), snap_npz_out=snap_out,
            timeout_s=CAPS["per_call_wall_s"],
        )

    # Phase 1A: Fast synthetic verification V1, V2a, V2b + V3 OpenMP parity (11 calls, ~25 s total)
    fast_groups = ("V1_PLANAR_RAMP", "V2A_RADIAL_CONE", "V2B_STRIP_1D", "V3_OMP_PARITY")
    for arm in [a for a in SUITE_ARMS if a["group"] in fast_groups]:
        _record_result(arm, _run_one(arm))

    # Phase 1B: 9 heavy arms (V2c disk + 8 Coast Range J=0 arms) via P=4 concurrent processes!
    # Schedule longest critical-path arm (FV-P1-DT) first for optimal makespan!
    heavy_order = ("FV-P1-DT", "FV-P1", "FV-P2", "FV-P3", "V2C-DISK-RMID", "FV-NC-DLOW", "FV-KLO", "FV-KHI", "FV-NC-U0")
    arm_by_id = {a["arm_id"]: a for a in SUITE_ARMS}
    heavy_arms = [arm_by_id[aid] for aid in heavy_order]

    if solver is not None:
        for a in heavy_arms:
            sp = str(res_dir / FVP1_SNAP_NPZ_NAME) if a["arm_id"] == "FV-P1" else None
            _record_result(a, _run_one(a, snap_out=sp))
    else:
        for _ in heavy_arms:
            budget.consume()
        work = []
        for a in heavy_arms:
            sp = str(res_dir / FVP1_SNAP_NPZ_NAME) if a["arm_id"] == "FV-P1" else None
            work.append((
                a["arm_id"], lib_abs, lib_sha, str(repo_root),
                a["cfg"], a["fv_cfg"], build_ic_for_arm(a),
                bool(a.get("want_nodes")), sp, CAPS["per_call_wall_s"],
            ))
        with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
            futs = [pool.submit(_run_concurrent_fv_worker, w) for w in work]
            for fut in as_completed(futs):
                aid, res = fut.result()
                _record_result(arm_by_id[aid], res)

    # Phase 2: Post-hoc evaluation AFTER all 20 solver calls have finished!
    assets = _load_frozen_posthoc_assets_readonly(repo_root)

    # 2A. Evaluate V1, V2a, V2b synthetic verification
    v1_eval = evaluate_v1_planar_ramp(
        {aid: nodes_cache[aid] for aid in nodes_cache if aid.startswith("V1-AZ-")},
        {aid: fdiag_cache[aid] for aid in fdiag_cache if aid.startswith("V1-AZ-")},
    )
    for aid, pd in (v1_eval.get("per_az") or {}).items():
        if aid in arm_records:
            arm_records[aid]["synth_metric_primary"] = pd["w_eff_m"]
            arm_records[aid]["synth_metric_secondary"] = pd["Er_norm"]

    v2a_eval = evaluate_v2a_cone(nodes_cache.get("V2A-ROERING-CONE"), diag_cache.get("V2A-ROERING-CONE"))
    if "V2A-ROERING-CONE" in arm_records:
        arm_records["V2A-ROERING-CONE"]["synth_metric_primary"] = v2a_eval.get("radial_rms_pct")
        arm_records["V2A-ROERING-CONE"]["synth_metric_secondary"] = v2a_eval.get("azim_std_pct")

    v2b_eval = evaluate_v2b_strip(
        nodes_cache.get("V2B-STRIP-COUPLED"), diag_cache.get("V2B-STRIP-COUPLED"),
        nodes_cache.get("V2B-STRIP-PURE-SPACE"), diag_cache.get("V2B-STRIP-PURE-SPACE"),
    )
    if "V2B-STRIP-COUPLED" in arm_records:
        arm_records["V2B-STRIP-COUPLED"]["synth_metric_primary"] = v2b_eval.get("coupled_width_avg_rms_pct")
        arm_records["V2B-STRIP-COUPLED"]["synth_metric_secondary"] = v2b_eval.get("w_eff_m")
    if "V2B-STRIP-PURE-SPACE" in arm_records:
        arm_records["V2B-STRIP-PURE-SPACE"]["synth_metric_primary"] = v2b_eval.get("pure_space_Heq_rms_pct")
        arm_records["V2B-STRIP-PURE-SPACE"]["synth_metric_secondary"] = v2b_eval.get("pure_space_mean_H_m")

    # 2B. V2c supercritical circular disk inscribed 168x168 E_grid_iso
    if "V2C-DISK-RMID" in arrays_cache:
        e_disk, _, _ = arrays_cache["V2C-DISK-RMID"]
        inscribed = e_disk[36:204, 36:204]
        dec_d = compute_e_grid_iso_decomposition(inscribed)
        fl_d = compute_flute_4_8_excess(inscribed, dx=DX)
        r_d = arm_records["V2C-DISK-RMID"]
        if dec_d:
            r_d["E_grid_iso_crop160"] = dec_d["E_grid_iso"]
            r_d["E_grid_iso_full"] = dec_d["E_grid_iso"]
            r_d["E_grid_iso_cardinal"] = dec_d["cardinal_0_90_ratio"]
            r_d["E_grid_iso_diagonal"] = dec_d["diagonal_45_135_ratio"]
            r_d["synth_metric_primary"] = dec_d["E_grid_iso"]
        r_d["flute_4_8_excess"] = fl_d["flute_4_8_excess"]
        r_d["psd_beta_2d_200_1000"] = fl_d["psd_beta_2d_200_1000"]

    # 2C. OpenMP 1T vs 4T bit-exactness parity
    omp_parity = {"max_abs_eta_m": None, "max_abs_H_m": None}
    if "FV-OMP-1T" in arrays_cache and "FV-OMP-4T" in arrays_cache:
        e1, _, h1 = arrays_cache["FV-OMP-1T"]
        e4, _, h4 = arrays_cache["FV-OMP-4T"]
        omp_parity["max_abs_eta_m"] = float(np.max(np.abs(e4 - e1)))
        omp_parity["max_abs_H_m"] = float(np.max(np.abs(h4 - h1)))
        arm_records["FV-OMP-4T"]["synth_metric_primary"] = omp_parity["max_abs_eta_m"]
        arm_records["FV-OMP-4T"]["synth_metric_secondary"] = omp_parity["max_abs_H_m"]

    # 2D. Coast Range J=0 spectral hygiene (full + 160x160 central crop) & full morphometrics
    emerg_arrays = {}
    for aid in ("FV-P1", "FV-P2", "FV-P3", "FV-P1-DT", "FV-NC-U0", "FV-NC-DLOW", "FV-KLO", "FV-KHI"):
        if aid not in arrays_cache:
            continue
        eta2d, _, _ = arrays_cache[aid]
        dec_full = compute_e_grid_iso_decomposition(eta2d[1:-1, 1:-1])
        dec_crop = compute_e_grid_iso_decomposition(eta2d[40:200, 40:200])
        fl_res = compute_flute_4_8_excess(eta2d[1:-1, 1:-1], dx=DX)
        topo = d8_topology(eta2d, dx=DX)
        emerg = extract_emergent_closed_catchments(eta2d, topo, dx=DX)
        st, zn_em, slp_em = compute_catchment_morphometrics(eta2d, topo, emerg["union_mask"], emerg["selected_masks"], dx=DX)
        emerg_arrays[aid] = (zn_em, slp_em)

        intr = np.zeros_like(eta2d, dtype=bool)
        intr[1:-1, 1:-1] = True
        st_in, _, slp_in = compute_catchment_morphometrics(eta2d, topo, intr, [intr], dx=DX)

        r = arm_records[aid]
        if dec_full:
            r["E_grid_iso_full"] = dec_full["E_grid_iso"]
            r["E_grid_iso_cardinal"] = dec_full["cardinal_0_90_ratio"]
            r["E_grid_iso_diagonal"] = dec_full["diagonal_45_135_ratio"]
        if dec_crop:
            r["E_grid_iso_crop160"] = dec_crop["E_grid_iso"]
        r["flute_4_8_excess"] = fl_res["flute_4_8_excess"]
        r["psd_beta_2d_200_1000"] = fl_res["psd_beta_2d_200_1000"]
        r["n_emergent_ge2"] = emerg["n_emergent_ge2"]
        r["A_sub1_km2"] = emerg["A_sub1_km2"]
        r["R_sub1_m"] = emerg["R_sub1_m"]
        r["p95_minus_p05_m"] = st["p95_minus_p05_m"]
        r["HI"] = st["HI"]
        r["s50"] = st["s50"]
        r["s90"] = st["s90"]
        r["slope_IQR"] = st["slope_IQR"]
        r["n_gt_1p25_emergent"] = st["n_gt_1p25"]
        r["Dd_km_per_km2"] = st["Dd_km_per_km2"]
        r["valley_2edt_med_m"] = st["valley_2edt_med_m"]
        r["k_sn_050_m"] = st["k_sn_050_m"]
        r["theta"] = st["theta"]
        r["W1_znorm_vs_M_BASIN"] = w1_distance_1d(zn_em, assets["targets"]["M_BASIN"]["z_norm"]) if zn_em.size > 0 else None
        r["W1_slope_vs_M_BASIN"] = w1_distance_1d(slp_em, assets["targets"]["M_BASIN"]["slope"]) if slp_em.size > 0 else None
        r["W1_znorm_vs_EC_AB"] = w1_distance_1d(zn_em, assets["targets"]["EC_NEIGHBORS_AB"]["z_norm"]) if zn_em.size > 0 else None
        r["W1_slope_vs_EC_AB"] = w1_distance_1d(slp_em, assets["targets"]["EC_NEIGHBORS_AB"]["slope"]) if slp_em.size > 0 else None
        r["relief_interior_m"] = st_in["relief_m"]
        r["Dd_interior_km_per_km2"] = st_in["Dd_km_per_km2"]
        r["s90_interior"] = st_in["s90"]
        r["W1_slope_interior_vs_M_BASIN"] = w1_distance_1d(slp_in, assets["targets"]["M_BASIN"]["slope"]) if slp_in.size > 0 else None
        r["diag_G5_n_passed_of_13"] = evaluate_g5_diagnostic(r)["n_passed"]

    # G3 self-W1 (FV-P1-DT vs FV-P1) & G4 pairwise interior RMS (FV-P1, FV-P2, FV-P3)
    dt_self_w1 = {"W1_znorm_self": None, "W1_slope_self": None}
    if "FV-P1" in emerg_arrays and "FV-P1-DT" in emerg_arrays:
        zn1, sl1 = emerg_arrays["FV-P1"]
        zn2, sl2 = emerg_arrays["FV-P1-DT"]
        dt_self_w1["W1_znorm_self"] = w1_distance_1d(zn1, zn2)
        dt_self_w1["W1_slope_self"] = w1_distance_1d(sl1, sl2)

    seed_pair_rms = {}
    for a1, a2 in (("FV-P1", "FV-P2"), ("FV-P1", "FV-P3"), ("FV-P2", "FV-P3")):
        if a1 in arrays_cache and a2 in arrays_cache:
            e1 = arrays_cache[a1][0][1:-1, 1:-1]
            e2 = arrays_cache[a2][0][1:-1, 1:-1]
            seed_pair_rms[f"{a1}__{a2}"] = float(np.sqrt(np.mean((e1 - e2) ** 2)))

    ev = evaluate_perm4a1_suite(
        arm_records, v1_eval, v2a_eval, v2b_eval, omp_parity, dt_self_w1, seed_pair_rms,
        g0_build_ok=(len(failures) == 0),
    )

    # Save compact terminal .npz files for heavy arms
    for aid in heavy_order:
        if aid in arrays_cache:
            e2, r2, h2 = arrays_cache[aid]
            npz_p = res_dir / f"cp116b_{aid}_terminal_eta_H.npz"
            np.savez_compressed(npz_p, eta=e2, R=r2, H=h2)
            os.chmod(npz_p, 0o644)

    rows = []
    for a in SUITE_ARMS:
        r = dict(arm_records[a["arm_id"]])
        r["suite_verdict"] = ev["verdict"]
        r["suite_branch"] = ev["branch"]
        rows.append(r)

    _write_csv(res_dir / LEDGER_CSV_NAME, LEDGER_CSV_COLS, rows)
    _write_csv(res_dir / FAILURES_CSV_NAME, FAIL_COLS, failures)

    if "FV-P1" in arrays_cache:
        render_comparison_png(
            res_dir / COMPARISON_PNG_NAME,
            arrays_cache["FV-P1"][0],
            arrays_cache["V2C-DISK-RMID"][0] if "V2C-DISK-RMID" in arrays_cache else None,
            assets["e0_j0"]["eta"],
            assets["obs_25m"],
            arm_records["FV-P1"],
            ev,
        )
    render_summary_png(res_dir / SUMMARY_PNG_NAME, arm_records, ev, nodes_cache.get("V2A-ROERING-CONE"))

    total_bytes = sum(p.stat().st_size for p in res_dir.rglob("*") if p.is_file())
    if total_bytes > CAPS["results_storage_bytes"]:
        failures.append({"arm_num": 0, "arm_id": "SUITE", "stage": "storage_cap", "reason": "results_storage_bytes exceeded", "detail": str(total_bytes)})
    summary = {
        "schema": "cp116b_perm4a1_voronoi_fv_run_summary_v1",
        "checkpoint": CHECKPOINT,
        "attempt_prereg": PREREG_ATTEMPT,
        "attempt": EXEC_ATTEMPT,
        "perm_scope": PERM_SCOPE,
        "scope_id": SCOPE_ID,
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
    gates["05_fv_4struct_abi"] = abi_check_fv(pkg, repo)
    gates["06_mece_32_router"] = mece_32_exhaustive_check()
    gates["07_firewall_and_ast"] = check_firewall_and_ast(pkg / RUNNER_NAME)
    gs = guard_selftest(repo)
    gates["08_guard_selftest"] = {"pass": all(gs.values()), "checks": gs}

    import sys as _sys
    if str(pkg) not in _sys.path:
        _sys.path.insert(0, str(pkg))
    import build_space_lem_v2_fv as B
    with tempfile.TemporaryDirectory(prefix="cp116b_rc_build_") as bdir:
        lib_p = B.ensure_library_v2_fv(force_rebuild=True, build_dir=bdir, src_cpp=pkg / SRC_FV_NAME)
        lib_ok = lib_p.is_file() and lib_p.stat().st_size > 20000
        lib_sha = sha256_file(lib_p) if lib_ok else ""
    gates["09_out_of_tree_werror_build"] = {"pass": lib_ok, "lib_sha256_prefix": lib_sha[:12]}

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
            and spec.get("scope_id") == SCOPE_ID
            and len(spec.get("arms", [])) == len(SUITE_ARMS)
            and spec.get("gate_thresholds") == GATE_THRESHOLDS
            and spec.get("ledger_csv_cols") == LEDGER_CSV_COLS
            and CLEAR_VERDICT_LINE in des_txt
            and HOLD_VERDICT_LINE in des_txt
            and man.get("n_immutable_upstream_pins") == len(IMMUTABLE_UPSTREAM_PINS)
            and sorted(e["name"] for e in man.get("package_files", [])) == sorted(PACKAGE_FILES)
            and all(sha256_file(pkg / e["name"]) == e["sha256"] for e in man["package_files"])
        )
    gates["11_spec_design_manifest_parity"] = {"pass": sd_ok}

    ic_ok = True
    for sid in ("s_1", "s_2", "s_3"):
        _, meta = generate_pink_noise_ic(sid, 240, 240)
        if meta["sha256"] != SEED_DEFS[sid]["verified_sha256_240"]:
            ic_ok = False
    gates["12_pink_noise_3seed_ic_hashes"] = {"pass": ic_ok}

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
    ap = argparse.ArgumentParser(description="CP116-B / PERM_4A-1 Voronoi-Delaunay FV readiness & execution runner")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("readiness-check", help="Run all 12 offline readiness gates (0 real suite calls)")
    p_ex = sub.add_parser("execute", help="Fail-closed bounded PERM_4A-1 execution (requires review + manifest SHA)")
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
    import build_space_lem_v2_fv as B
    lib_p = B.ensure_library_v2_fv(force_rebuild=False, build_dir=args.build_dir, src_cpp=pkg / SRC_FV_NAME)
    lib_sha = sha256_file(lib_p)
    summary = execute_suite(pkg, repo, str(lib_p), lib_sha)
    ev = summary["protocol_evaluation"]
    print(f"ATT-116-C DONE: verdict={ev['verdict']} branch={ev['branch']} calls={summary['solver_calls_used']} wall={summary['suite_wall_s']:.1f}s bytes={summary['results_total_bytes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
