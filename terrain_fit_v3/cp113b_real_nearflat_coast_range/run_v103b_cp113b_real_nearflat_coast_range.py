#!/usr/bin/env python3
"""
CP113 / ATT-113-B -> ATT-113-C: Revised Track 1 Real-Site Near-Flat Coast Range Benchmark
(PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V1, COAST_RANGE_NEARFLAT_2D_COUPLED_V1, 8 Offline Arms,
100% Unmodified E0_LOCKED 8196430a..., ZERO Track 2 / Hurricane Cliffs Reopening).

SEPARATE PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V1 (TARGET-INDEPENDENT NEAR-FLAT IC, ZERO B0 LEAKAGE)
— ELDER CREEK ROI DEV_ONLY (M_BASIN EXPOSED + UNSIMULATED ADJACENT EC_SW_BASIN_A/B METRIC-INSPECTED
IN DESIGN, NOT ZERO-PEEK BLIND) — NO POINTWISE RMSE/F1 — CP112 5/6 & CP111 12/13 & CP108-109
41-TRIAL LEDGERS UNTOUCHED.

Incorporates ALL 6 Mandatory Fixes from CP113A_INDEPENDENT_SCIENTIFIC_CHALLENGE.md (d2716a76...):
  - Fix 1: Decoupled & dropped Track 2 completely; Revised Track 1 ONLY (8 calls, 0 retries, ~34-38 min).
  - Fix 2: 2D colluvial-shielding calibrated (K_r=9.5e-6, K_s=2.85e-5, U=5.0e-4, T=2.5 Myr, n=10000),
           explicit runoff_r=1.0 & m_exp=0.5, ALL 90 SimConfig fields explicitly frozen.
  - Fix 3: Primary G5 scoring on emergent closed catchments M_EMERGENT_GE2 (A >= 2.0 km^2) + area-matched
           Relief gate R_sub1 in [500, 920] m + identical frozen operators for real DEM & simulation.
  - Fix 4: Honest epistemic labeling (M_BASIN EXPOSED_DEV_ONLY_BENCHMARK; EC_SW_BASIN_A/B
           UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY).
  - Fix 5: Zero-extra-call CP113-D staged 3D video snapshot cube: T1-P1 record_stride=25 -> 401 exact
           float64 snapshots written atomically from child to results/cp113b_arm01_T1-P1_401snaps.npz
           with 0.0 m step-0 and terminal bit-identity verified vs R0 and out_eta/out_H.
  - Fix 6: Exhaustive 2^7 = 128-state 4-outcome MECE verdict tree (ABORT_NUMERICAL_OR_SNAPSHOT_INVALIDITY,
           V1_COAST_RANGE_NEARFLAT_PASS, V2_BRACKET_OFFSET_ONLY, V3_FALSIFIED_OR_NUMERIC_FAIL).

Subcommands:
  readiness-check   Run all 12 offline gates (0 .dylib loads, 0 .npz loads, results/ absent).
  execute           Fail-closed 8-arm offline execution requiring --require-review-sha256
                    and --require-manifest-sha256; refuses if results/ already exists.
                    Runs ALL 8 solver calls from pink-noise ICs BEFORE loading att105d2 read-only!
"""

import argparse
import ast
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
# Protocol identity, paths, banners & fail-closed constants (ATT-113-B)
# ---------------------------------------------------------------------------
CHECKPOINT = "CP113"
PREREG_ATTEMPT = "ATT-113-B"
EXEC_ATTEMPT = "ATT-113-C"
PROTOCOL_ID = "PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V1"
REGIME_ID = "COAST_RANGE_NEARFLAT_2D_COUPLED_V1"

BANNER = (
    "SEPARATE PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V1 "
    "(TARGET-INDEPENDENT NEAR-FLAT IC, ZERO B0 LEAKAGE) "
    "— ELDER CREEK ROI DEV_ONLY "
    "(M_BASIN EXPOSED + UNSIMULATED ADJACENT EC_SW_BASIN_A/B METRIC-INSPECTED IN DESIGN, NOT ZERO-PEEK BLIND) "
    "— NO POINTWISE RMSE/F1 "
    "— CP112 5/6 & CP111 12/13 & CP108-109 41-TRIAL LEDGERS UNTOUCHED"
)

P3 = "inverse-pilot/terrain-fit-overnight/phase3_local_detail"
PKG_REL = P3 + "/v10_3_cp113b_real_nearflat_coast_range"
R1_REL = P3 + "/v10_0_cp110a_flat_strata_and_dt_bifurcation_design"
R2_REL = P3 + "/v10_0_cp110a_r2_flat_strata_and_dt_bifurcation_design"
CP110B_REL = P3 + "/v10_0_cp110b_flat_strata_formation"
CP110D_DESIGN_REL = P3 + "/v10_0_cp110d_flat_strata_v2_design"
CP110D_REL = P3 + "/v10_0_cp110d_flat_strata_v2_formation"
CP111A_DESIGN_REL = P3 + "/v10_1_cp111a_nc3_and_dt_contact_design"
CP111B_REL = P3 + "/v10_1_cp111b_flat_strata_v3_formation"
CP112A_REL = P3 + "/v10_2_cp112a_nc1_closure_design"
CP112B_R1_REL = P3 + "/v10_2_cp112b_nc1_closure_followup"
CP112B_R2_REL = P3 + "/v10_2_cp112b_r2_nc1_closure_followup"
CP113A_REL = P3 + "/v10_3_cp113a_archival_real_site_design"

SPEC_NAME = "FROZEN_V103B_CP113B_SPEC.json"
DESIGN_NAME = "V103B_CP113B_DESIGN.md"
RUNNER_NAME = "run_v103b_cp113b_real_nearflat_coast_range.py"
TESTS_NAME = "test_v103b_cp113b_readiness.py"
MANIFEST_NAME = "cp113b_readiness_manifest.json"
REVIEW_NAME = "V103B_CP113B_INDEPENDENT_READINESS_REVIEW.md"
PACKAGE_FILES = [SPEC_NAME, DESIGN_NAME, RUNNER_NAME, TESTS_NAME]

LEDGER_CSV_NAME = "cp113_real_nearflat_coast_range_v1_ledger.csv"
FAILURES_CSV_NAME = "cp113b_failures.csv"
SUMMARY_JSON_NAME = "cp113b_run_summary.json"
SUITE_SUMMARY_PNG_NAME = "cp113b_coast_range_nearflat_summary.png"
SIMPLE_CHART_PNG_NAME = "cp113_real_nearflat_simple_chart.png"
ARM01_SNAPS_NPZ_NAME = "cp113b_arm01_T1-P1_401snaps.npz"

CLEAR_VERDICT_LINE = "VERDICT: CLEAR_V103B_CP113B_READY_FOR_LIMITED_RUN"
HOLD_VERDICT_LINE = "VERDICT: HOLD_V103B_CP113B_READINESS"
PRIOR_VERDICT_LINES = (
    ("att108a", "VERDICT: CLEAR_V98_CP108_READY_FOR_LIMITED_RUN"),
    ("att108c", "VERDICT: CLEAR_V98C_CP108C_READY_FOR_LIMITED_RUN"),
    ("att108e", "VERDICT: CLEAR_V98E_CP108E_READY_FOR_LIMITED_RUN"),
    ("att108g", "VERDICT: CLEAR_V98G_CP108G_READY_FOR_LIMITED_RUN"),
    ("att108i", "VERDICT: CLEAR_V98I_CP108I_READY_FOR_LIMITED_RUN"),
    ("att108k", "VERDICT: CLEAR_V98K_CP108K_READY_FOR_LIMITED_RUN"),
    ("att108m", "VERDICT: CLEAR_V98M_CP108M_READY_FOR_LIMITED_RUN"),
    ("att109a", "VERDICT: APPROVE_V99A_CP109A_DESIGN_PROPOSAL"),
    ("att109b", "VERDICT: CLEAR_V99B_CP109B_READY_FOR_LIMITED_RUN"),
    ("att109d", "VERDICT: CLEAR_V99D_CP109D_READY_FOR_LIMITED_RUN"),
    ("att109f", "VERDICT: CLEAR_V99F_CP109F_READY_FOR_LIMITED_RUN"),
    ("att110a_r1_hold", "VERDICT: HOLD_V100A_CP110A_DESIGN_PROPOSAL"),
    ("att110a_r1_appr", "VERDICT: APPROVE_V100A_CP110A_DESIGN_PROPOSAL"),
    ("att110a_r2_hold", "VERDICT: HOLD_V100A_R2_CP110A_DESIGN_PROPOSAL"),
    ("att110a_r2_appr", "VERDICT: APPROVE_V100A_R2_CP110A_DESIGN_PROPOSAL"),
    ("att110b_clear", "VERDICT: CLEAR_V100B_CP110B_READY_FOR_LIMITED_RUN"),
    ("att110b_hold", "VERDICT: HOLD_V100B_CP110B_READINESS"),
    ("att110c_cert", "VERDICT: CERTIFIED_V100B_CP110C_OUTCOME"),
    ("att110d_clear", "VERDICT: CLEAR_V100D_CP110D_READY_FOR_LIMITED_RUN"),
    ("att110d_hold", "VERDICT: HOLD_V100D_CP110D_READINESS"),
    ("att110e_cert", "VERDICT: CERTIFIED_V100D_CP110E_OUTCOME"),
    ("att111b_clear", "VERDICT: CLEAR_V101B_CP111B_READY_FOR_LIMITED_RUN"),
    ("att111b_hold", "VERDICT: HOLD_V101B_CP111B_READINESS"),
    ("att111c_cert", "VERDICT: CERTIFIED_V101B_CP111C_OUTCOME"),
    ("att112b_r1_clear", "VERDICT: CLEAR_V102B_CP112B_READY_FOR_LIMITED_RUN"),
    ("att112b_r1_hold", "VERDICT: HOLD_V102B_CP112B_READINESS"),
    ("att112b_r2_clear", "VERDICT: CLEAR_V102B_R2_CP112B_READY_FOR_LIMITED_RUN"),
    ("att112b_r2_hold", "VERDICT: HOLD_V102B_R2_CP112B_READINESS"),
    ("att112c_r2_cert", "VERDICT: CERTIFIED_V102B_R2_CP112C_OUTCOME"),
    ("att113a_revise", "VERDICT: REVISE_CP113A_BEFORE_PREREGISTRATION"),
)

DENYLIST_SUBSTRINGS = ("sealed", "notch", "case_f", "case-f", "round5", "round_5", "40m")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

# ---------------------------------------------------------------------------
# Upstream pinned files: 343 unique files across 25 groups (140,563,279 B)
# ---------------------------------------------------------------------------
UPSTREAM_PIN_GROUPS = {
    'pinned_inputs': {
        'obsH_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_obsH_25m_frozen.npz', "sha256": '955ff7d67ad5b6aeb0248ddb17b3e2b520f58060dc0bfe2260493a2899ca697f', "bytes": 1196841},
        'intake_receipt': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_post_intake_receipt.json', "sha256": '97b1fbca36447111aafe3075875ef2ccb8e996dfb0ec3d6ee9a326e527daf601', "bytes": 30056},
        'nldi_basin': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_5_att105c_official_metadata_verification/raw_metadata/c1_04_nldi_usgs_11475560_basin.json', "sha256": 'c2b7c369aabba4619e74c2f153c178b612b97c2d6df8b04c6e4782169d5c8e28', "bytes": 1169},
        'e0_dylib': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib', "sha256": '8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9', "bytes": 120872},
        'e0_source_cpp': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/release_src/engine/space_lem.cpp', "sha256": '1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01', "bytes": 101718},
        'cp107_freeze_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_7_cp107_alt1_mass_wasting_vs_alt2_freeze_design/V97_CP107_ALT1_VS_ALT2_DESIGN_INDEPENDENT_REVIEW.md', "sha256": '80153de3bc4f973d007b6ee8aa89dc65cd8655d27aada9105206b803b5dba9a3', "bytes": 27852},
        'gage_rdb': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_5_att105c_official_metadata_verification/raw_metadata/c1_01_nwis_11475560_expanded.rdb', "sha256": '878ffda2b5a117932e4cdeac5b7cab55900e710f5b5cb199e11796094a9d0e97', "bytes": 3157},
    },
    'att108ab_pins': {
        'att108a_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/FROZEN_V98_CP108_SPEC.json', "sha256": 'b0251a7c1bc96fade654e98f56156c56bea1248c35dad69640d460038446fbbc', "bytes": 18545},
        'att108a_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/V98_CP108_DESIGN.md', "sha256": '223acb53bede37349e4ef1b541296d8ee55f5fee23d7e0d3bfe1ebbe0d8159dc', "bytes": 16005},
        'att108a_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/cp108_frozen_inputs.npz', "sha256": '43ac56e92434c3b606d7dcee83ceedaba0d277b6cdcee22276aa9d588fcd0f7a', "bytes": 1171467},
        'att108a_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/run_v98_cp108_elder_creek.py', "sha256": '0e65e6bc99e373d5d7646749bcc47b190e63ceb7a566758818c82fb333d3a804', "bytes": 69191},
        'att108a_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/test_v98_cp108_readiness.py', "sha256": 'ad5857d9ad89c2eb6f402bf85a8e780fc5fc0260d7676118380ff6827b9943a6', "bytes": 16095},
        'att108a_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/cp108_readiness_manifest.json', "sha256": '6c5cdc81b6682ad32a3c15d0301ebd83334f58957f92a4545a2200785338371f', "bytes": 6275},
        'att108a_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/V98_CP108_INDEPENDENT_READINESS_REVIEW.md', "sha256": '1539b6cec4582960134cd730912d9b4c262e22dcc62b05f09ac3e21242eae1ce', "bytes": 17232},
        'att108b_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/V98_CP108_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": 'e47d725e596f3be4d5d5e761f5922d9ff9b6f7928634e4e415d1e9dd87b3ebf4', "bytes": 17373},
        'att108b_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_elder_creek_trend.csv', "sha256": '77fe6e512bc5833bbb51f47bbf9be728d3cff610795f84d800b312505d1feadc', "bytes": 1679},
        'att108b_trend_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_elder_creek_trend.png', "sha256": 'c206f4be2adf6acaabccd11f08fa36d8703b0a6ec2ba5027cf9465cdaf02269c', "bytes": 84342},
        'att108b_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_run_summary.json', "sha256": 'e4f3920449aba6226d954c44f73be32a86296e815a7b2206b0ccbcdb0895d37e', "bytes": 12149},
        'att108b_t01_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_trial01_B0_IC_NEUTRAL_terminal.png', "sha256": '5f8a9ad471bb92fee850d087340c2f6b511639ef2bc0a293d9d51243632a8bda', "bytes": 678216},
        'att108b_t01_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_trial01_B0_IC_NEUTRAL_terminal_eta.npz', "sha256": 'd5687bf4351b8ce18fce910c16e47a3054e8cdaf7bab65794d6f11775591ce16', "bytes": 654861},
        'att108b_t02_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_trial02_C1_Kr_1e-06_terminal.png', "sha256": '949abba197dc298b604ef9f865db32c3651b560eee43cee621da9c00f6c35af1', "bytes": 669501},
        'att108b_t02_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_trial02_C1_Kr_1e-06_terminal_eta.npz', "sha256": 'ac6d68c14a4766e7693a6b446f36bfebc3ce29577a6c2902f38e3336c5af312c', "bytes": 654556},
        'att108b_t03_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_trial03_C2_Kr_3e-06_terminal.png', "sha256": 'ced28cb4f7bd523f7361703790e9d86560de29a373f9fb03d1e398683967e514', "bytes": 701262},
        'att108b_t03_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_trial03_C2_Kr_3e-06_terminal_eta.npz', "sha256": '3832c9191f6774fc0e8241ce8f98a7a7acd5508cb0b6a9d4173a5d4d43a760a7', "bytes": 654412},
        'att108b_t04_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_trial04_C3_Kr_1e-05_terminal.png', "sha256": '7002b8c757d78d835984c7d71e776f2b836dd4a439bc3b93a0332ddbef1b9606', "bytes": 755546},
        'att108b_t04_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_trial04_C3_Kr_1e-05_terminal_eta.npz', "sha256": 'c32548a2f4b9688fdd1bd25a76b2a015edda704f0bb0fcce20401cac93971abd', "bytes": 654787},
        'att108b_t05_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_trial05_C4_Kr_3e-05_terminal.png', "sha256": '855212c5ea63dc7c3ce9c680d323e804471c70f496eb159a66a1302bde04f7c2', "bytes": 841760},
        'att108b_t05_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/results/cp108_trial05_C4_Kr_3e-05_terminal_eta.npz', "sha256": '1a7b5fdfdae4b1bd6e8b1144e42cdc6e4151129f5af0fe45ad56eb2f75c24bd0', "bytes": 655823},
    },
    'att108cd_pins': {
        'att108c_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/FROZEN_V98C_CP108C_SPEC.json', "sha256": 'ab37268b8330e0a9043a1efea6b4cf8fa5527a18b2bc5bd9b458c2e380806c25', "bytes": 37641},
        'att108c_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/V98C_CP108C_DESIGN.md', "sha256": '6c04f39cf58e270cf77a6cd7a0516969226e1eef5b2b3823b5502a2f6d0d4f7a', "bytes": 14757},
        'att108c_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/cp108c_frozen_inputs.npz', "sha256": '21c5d62d3e75ff203c51febddd474f490eb2fb0b88371686687d22d5608c3951', "bytes": 655854},
        'att108c_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/run_v98c_cp108c_outlet_boundary.py', "sha256": 'cd32d1448597e4423158d90fbebb67350aaf0726ec5a7eaebef70bc1c62762fe', "bytes": 103345},
        'att108c_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/test_v98c_cp108c_readiness.py', "sha256": 'a1e1bd7b65b3fbb09916282208ef7a6f8b9f1b800f2c04cc9931058cf6651963', "bytes": 18092},
        'att108c_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/cp108c_readiness_manifest.json', "sha256": '9ed9cbf3a7998277f2951450f2c18165b10db0708859a409d74b57b465d5ac2e', "bytes": 14690},
        'att108c_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/V98C_CP108C_INDEPENDENT_READINESS_REVIEW.md', "sha256": '86cf51b8d5f79a4d0b79b31d7fd6c62a5afaf2747d1701c13d1c9974b1d50a9e', "bytes": 14291},
        'att108d_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/V98C_CP108D_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": 'a87ac6d5dd71299d63d86b64e080f3195111d1d1ef40c1c62b44c55d3850f426', "bytes": 14761},
        'att108d_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108_elder_creek_benchmark_trend.csv', "sha256": '9615a2c50c0abc282e04745e77ce04340b20d4c73180e3a15bed9aa056a41596', "bytes": 3105},
        'att108d_trend_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108_elder_creek_benchmark_trend.png', "sha256": 'ff5c09fdf866e66d85fd687a742ebc301412b9004b45b7bcc6597ac8003d2115', "bytes": 136321},
        'att108d_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108c_failures.csv', "sha256": '96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2', "bytes": 65},
        'att108d_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108c_run_summary.json', "sha256": 'fd7f6d454f2d7c9d2461a26f6975042b5bc6a24fb7be84b2deae00c8af741f10', "bytes": 28980},
        'att108d_t06_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108c_trial06_D1_BC_Kr_1e-06_terminal.png', "sha256": 'd8d148ab10dc3a0969d0f8eca5835f219c6ddfdc0d2b16fda00b6a22cd8820d4', "bytes": 687322},
        'att108d_t06_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108c_trial06_D1_BC_Kr_1e-06_terminal_eta.npz', "sha256": '1503754f2ab452dd8a1f72159b1fb0c15afc20da1327e9c9998d273c36265498', "bytes": 654720},
        'att108d_t07_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108c_trial07_D2_BC_Kr_3e-06_terminal.png', "sha256": 'fc21982ac23a76cea3b645981b9d3f57a6c1aa10898af25d73f1528c2082eabc', "bytes": 714703},
        'att108d_t07_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108c_trial07_D2_BC_Kr_3e-06_terminal_eta.npz', "sha256": 'd240438def1a9ba5d33bfd58aecc8deff7abad785fff657b3fe9d91e2c903b1f', "bytes": 654622},
        'att108d_t08_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108c_trial08_D3_BC_Kr_1e-05_terminal.png', "sha256": '770421529fc53a9dda65d494e3e285d55683cd8e38311f14527dc65b40311bd9', "bytes": 780666},
        'att108d_t08_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108c_trial08_D3_BC_Kr_1e-05_terminal_eta.npz', "sha256": 'b2e2819dc7b12790a8d1f2cab1c4c47d713e939cb15c55ea94a5a5bec6325a51', "bytes": 655614},
        'att108d_t09_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108c_trial09_D4_BC_Kr_3e-05_terminal.png', "sha256": 'a1416198dda185abab342c547b04d4549a352ab553e122dbdb2cf10ba786d884', "bytes": 865399},
        'att108d_t09_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108c_elder_creek_outlet_boundary/results/cp108c_trial09_D4_BC_Kr_3e-05_terminal_eta.npz', "sha256": '322800964b7214bfbc839e7e3105450f7608abf2ff564f6aa39280cd713c53ac', "bytes": 657290},
    },
    'att108ef_pins': {
        'att108e_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/FROZEN_V98E_CP108E_SPEC.json', "sha256": '69fcef6feac8938135b38c63843838a8a504f6e845dd13354eda2cdbcf2eb150', "bytes": 53936},
        'att108e_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/V98E_CP108E_DESIGN.md', "sha256": '86e3fcdd0c9a8ed17b57a71f75e9285f32761a5f91fe99264fd7fc6710300255', "bytes": 17911},
        'att108e_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/run_v98e_cp108e_mfd_routing.py', "sha256": 'cee6815ba8b291698654ab94ba30cb71c623948ca3e21790098998757f65feae', "bytes": 125555},
        'att108e_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/test_v98e_cp108e_readiness.py', "sha256": 'ecfc99d363ea4b9f3db553758d4f08336beba9ecf9a81dbfd2f34d94ace7b3a8', "bytes": 23624},
        'att108e_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/cp108e_readiness_manifest.json', "sha256": 'abd082b89b991530e0040dde2f1d9bfe60db3e9a4246df68978e456d9bfde35b', "bytes": 18752},
        'att108e_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/V98E_CP108E_INDEPENDENT_READINESS_REVIEW.md', "sha256": 'b3c3c607d0ab53f824d2419d77016df9f09edfb60e7ec4bcf0bbceb98b1e454c', "bytes": 20982},
        'att108f_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/V98E_CP108F_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": 'cb66e94fb54bcd446b1ac4b82bb551d38eebef74f776c3208881f9036a7b443f', "bytes": 34723},
        'att108f_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108_elder_creek_benchmark_trend.csv', "sha256": 'f520b34c13fa868ef568fed333fed6b48d09b9fa6b55486bfb79c14d341a7d04', "bytes": 4502},
        'att108f_trend_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108_elder_creek_benchmark_trend.png', "sha256": '5665a186155e06422c2a01ff699311caa6e55506160c8444840901b0828829cb', "bytes": 170223},
        'att108f_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108e_failures.csv', "sha256": '96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2', "bytes": 65},
        'att108f_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108e_run_summary.json', "sha256": 'f285ead5bde011a915b6bc4e921e88235ef91413c0a9425107a2946e81120eba', "bytes": 52550},
        'att108f_t10_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108e_trial10_E1_MFD_Kr_1e-06_terminal.png', "sha256": '6ce757ff310063bd2cad52e727270fe9d4d7d9fbd53f5e6cfeab252764060ced', "bytes": 749957},
        'att108f_t10_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108e_trial10_E1_MFD_Kr_1e-06_terminal_eta.npz', "sha256": '944db6c77994cac631b668ac97ea2b0aae307df2ea7055c0614935716365656f', "bytes": 654913},
        'att108f_t11_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108e_trial11_E2_MFD_Kr_3e-06_terminal.png', "sha256": '647fff1fd76f3905e1ec661eb3443179a43e18afaa85dfe58db2b6eb99338fe7', "bytes": 766366},
        'att108f_t11_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108e_trial11_E2_MFD_Kr_3e-06_terminal_eta.npz', "sha256": 'e2c23a0600dd9b947cf77ad78a510f6ffc6882c17d724560ffbdafeae7125f9d', "bytes": 655162},
        'att108f_t12_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108e_trial12_E3_MFD_Kr_1e-05_terminal.png', "sha256": '4f25093c326ce18620cbfb2a9a72fb9e694da9ea2b5f61a7e731c6788e4e6a58', "bytes": 846258},
        'att108f_t12_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108e_trial12_E3_MFD_Kr_1e-05_terminal_eta.npz', "sha256": 'd13cd458627044b9f998f5371314b9b38fbaafc08f8933a18dc6c91fc1dc65e1', "bytes": 655970},
        'att108f_t13_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108e_trial13_E4_MFD_Kr_3e-05_terminal.png', "sha256": '6dd275990f81097db9416d6f63369a5a97080e13e9072ef46250f1a0004f3b27', "bytes": 986246},
        'att108f_t13_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108e_elder_creek_mfd_routing/results/cp108e_trial13_E4_MFD_Kr_3e-05_terminal_eta.npz', "sha256": 'e313211b239d585dcce695d5eaf49733eef222e6a36a508c1a2987877651def5', "bytes": 657362},
    },
    'att108gh_pins': {
        'att108g_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/FROZEN_V98G_CP108G_SPEC.json', "sha256": '376560635bfddad83b2c0cced66481fae97adeb2b3c1d17e5aa755705aebec45', "bytes": 105309},
        'att108g_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/V98G_CP108G_DESIGN.md', "sha256": '266974624fdd51e6cc131d1072a9d70a9a8e525b10639c86f1fc86d414b64723', "bytes": 21911},
        'att108g_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/run_v98g_cp108g_acrit_channel_init.py', "sha256": '4ec4bfdd417b4e3dc3f175f10281b1ab75f489e4fa2fe8fcf1baf60f14676a10', "bytes": 162293},
        'att108g_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/test_v98g_cp108g_readiness.py', "sha256": 'c8ff16b45a0f43c84bf44be98afec73e5881ae7a6164b6ed23c1e1c2cb8b162d', "bytes": 28477},
        'att108g_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/cp108g_readiness_manifest.json', "sha256": 'b803349a686743c989d402aca87a25477910eca439b37ae8158e7bb079c19d96', "bytes": 25120},
        'att108g_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/V98G_CP108G_INDEPENDENT_READINESS_REVIEW.md', "sha256": 'bd2be86b1a49e6d59fe7fa0b2e27da0825a074955cd1f9a5e807e4ec71a66e19', "bytes": 23779},
        'att108h_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/V98G_CP108H_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": 'e1fe77ca7f11045b8d48855945a685b40cf23e112f820464b912e68c460933e4', "bytes": 45585},
        'att108h_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108_elder_creek_benchmark_trend.csv', "sha256": 'f5ead2a5cd6891b4ef310c34832ba38985ac3a93b2052974a52367f6d93fa963', "bytes": 5949},
        'att108h_trend_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108_elder_creek_benchmark_trend.png', "sha256": '8b883b84f64c8ed75c0ff465b2eb7f45af29e44fe182f813a8e8c682b149900e', "bytes": 199930},
        'att108h_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108g_failures.csv', "sha256": '96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2', "bytes": 65},
        'att108h_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108g_run_summary.json', "sha256": '8d3c557fd76f004d408effcb81cdad7cb2e9aee66fb4f65935bd89f9368760ca', "bytes": 124568},
        'att108h_t14_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108g_trial14_F1_ACRIT_Kr_1e-06_terminal.png', "sha256": 'bb232fa669863efac0fbd5487e14e47988fd6b1fdc29e10f28dce687851a6b05', "bytes": 769290},
        'att108h_t14_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108g_trial14_F1_ACRIT_Kr_1e-06_terminal_eta.npz', "sha256": '860bce27ecb76b1030b8051099917b53565d739c2ccf42b5100744d938696ebf', "bytes": 654858},
        'att108h_t15_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108g_trial15_F2_ACRIT_Kr_3e-06_terminal.png', "sha256": '3d0b70f9e465cb80c0a37ad68e6e47384a5360954fddadba5bdd569451b8f4c3', "bytes": 781899},
        'att108h_t15_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108g_trial15_F2_ACRIT_Kr_3e-06_terminal_eta.npz', "sha256": 'ad8f3eeddf23f0eb905a42923038ce3f4db3058548d89ac198c45d4d41b70996', "bytes": 655067},
        'att108h_t16_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108g_trial16_F3_ACRIT_Kr_1e-05_terminal.png', "sha256": '9aa64c26a7f4c7da69ed5408c1187f672916c3139abb8d0c9ab7dabfcefc5cd5', "bytes": 831726},
        'att108h_t16_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108g_trial16_F3_ACRIT_Kr_1e-05_terminal_eta.npz', "sha256": '63edc27134b70606dc1ac2420c5148b65466523eba7f5c4d81d46db31e64ad37', "bytes": 655273},
        'att108h_t17_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108g_trial17_F4_ACRIT_Kr_3e-05_terminal.png', "sha256": '89baaa1693248b1e2c3356e0f8cdd30c8edcf2e904a2b5af971fb2d5be89096a', "bytes": 921480},
        'att108h_t17_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108g_elder_creek_acrit_channel_init/results/cp108g_trial17_F4_ACRIT_Kr_3e-05_terminal_eta.npz', "sha256": '52a0a5b8337174ca6c9567e84b5f0c59dd475bd318dc207a666ddb9d42bafce9', "bytes": 656034},
    },
    'att108ij_pins': {
        'att108i_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/FROZEN_V98I_CP108I_SPEC.json', "sha256": 'df9fe549a4bfa15c13b4c906f85ee4b6aed887ea3be3e1abd88f6228697ca6a9', "bytes": 225422},
        'att108i_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/V98I_CP108I_DESIGN.md', "sha256": '6101feeaf0a0756e58e099ede46f9f8494d11504d0134bd399b91d5c9398fff6', "bytes": 22512},
        'att108i_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/run_v98i_cp108i_dhill_diffusivity.py', "sha256": 'fd5a7b67e30c71f58d097a786441ce44b61e041bc785b5c0daaa010b366e4e16', "bytes": 199055},
        'att108i_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/test_v98i_cp108i_readiness.py', "sha256": '06a16ef55a21286bf551a292ea699822ab19bae6fa174db04256d020c3b947a4', "bytes": 30646},
        'att108i_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/cp108i_readiness_manifest.json', "sha256": '48548ebedc76786b73a649c9dde75272d9a05ddd6293b796fa63d269ed86f14a', "bytes": 31222},
        'att108i_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/V98I_CP108I_INDEPENDENT_READINESS_REVIEW.md', "sha256": 'fce332c709c58eee15f4228b39f3eabd1b9335dc3152d0762e92a1e8a1cb6fde', "bytes": 23248},
        'att108j_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/V98I_CP108J_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": '30fe6e57d9e980c37a7375bc7bdbaa2c23014b071a1964d22808680f4d78f320', "bytes": 33274},
        'att108j_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108_elder_creek_benchmark_trend.csv', "sha256": 'fb3c920b21860b15783ec6b869f94f3bc55fbed752d450031a63a9947e7c1881', "bytes": 7453},
        'att108j_trend_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108_elder_creek_benchmark_trend.png', "sha256": '5405fd49b53b3e8734a287c970c711cf2eb6966c0c2e1877b0fed1eadfa8ba04', "bytes": 296722},
        'att108j_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108i_failures.csv', "sha256": '96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2', "bytes": 65},
        'att108j_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108i_run_summary.json', "sha256": '296ce3a1e9278d9d9c1df98b914eced5318a5bc484b6935245f7c1ed9dd08a05', "bytes": 287885},
        'att108j_t18_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108i_trial18_G1_DHILL_Kr_1e-06_terminal.png', "sha256": '041aedabca8e2979e137dfe3614e9aa112eacd780bcc10935996fa43589fe3af', "bytes": 780676},
        'att108j_t18_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108i_trial18_G1_DHILL_Kr_1e-06_terminal_eta.npz', "sha256": 'f08046ead8d432f00420164a2ecb9eaeb6e4a55ad40b2319a376d914ce9f656e', "bytes": 654769},
        'att108j_t19_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108i_trial19_G2_DHILL_Kr_3e-06_terminal.png', "sha256": '69ae5210951c77067ffdb08b2a8fdb431d6672fab107cc4e8e42f0cf2937c049', "bytes": 792561},
        'att108j_t19_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108i_trial19_G2_DHILL_Kr_3e-06_terminal_eta.npz', "sha256": '0dc27041c3c5afbeb0443cac56017645629dfa119956e5c4ed1eb75cd837a689', "bytes": 654804},
        'att108j_t20_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108i_trial20_G3_DHILL_Kr_1e-05_terminal.png', "sha256": '022903e8dba2d6a398fc8160c0abbecf6f2c705abe45b326b886d6c91a0b3f35', "bytes": 833952},
        'att108j_t20_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108i_trial20_G3_DHILL_Kr_1e-05_terminal_eta.npz', "sha256": '38d062b8eebb13f3715d1884f74c009164a0b866bd2ca8f2260d182dd45315a3', "bytes": 655645},
        'att108j_t21_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108i_trial21_G4_DHILL_Kr_3e-05_terminal.png', "sha256": '0e1e8289ef9b1d665f879ac78654ae1f5c66048972c7d7048871f22450177514', "bytes": 939644},
        'att108j_t21_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108i_elder_creek_dhill_diffusivity/results/cp108i_trial21_G4_DHILL_Kr_3e-05_terminal_eta.npz', "sha256": '656501b967f9e03327cee26875f0498359c5e673f25cd707d8f8aa966e4476c9', "bytes": 656828},
    },
    'att108kl_pins': {
        'att108k_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/FROZEN_V98K_CP108K_SPEC.json', "sha256": 'b5367832a22fb9ee5ee31f336f6983bf31ecf7f3630d4628edf25c397e0ffaa9', "bytes": 268904},
        'att108k_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/V98K_CP108K_DESIGN.md', "sha256": '8fe5a5064858e1f36a404afbc47ca7a0fee7f08db28ed4290154d217b0e629b2', "bytes": 21606},
        'att108k_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/run_v98k_cp108k_dhill_mid.py', "sha256": 'cfd2af3e82d5971b511da3d686dfcd650fe6a82485d731c9fd330126209eb925', "bytes": 221171},
        'att108k_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/test_v98k_cp108k_readiness.py', "sha256": 'ab1b411f5078d23c79126c059309cbd3f68f2df0c2c434019896b5f3380beabb', "bytes": 34031},
        'att108k_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/cp108k_readiness_manifest.json', "sha256": 'f2be671bf6fbaa86e15dd5279f9369c53dfde54239f6a2d96272efdb494dfa4e', "bytes": 37387},
        'att108k_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/V98K_CP108K_INDEPENDENT_READINESS_REVIEW.md', "sha256": '505203fb583111c116d9c0b7b784a10f631372ab449f230e78bc1a2c3fd34d1b', "bytes": 22707},
        'att108l_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/V98K_CP108L_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": 'c0768595096a328e0ff05247c8ceda2bfd53a937707fbdbf2953ab188dfb25e0', "bytes": 42283},
        'att108l_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108_elder_creek_benchmark_trend.csv', "sha256": '5886e0de87a5e1220fbfa149af4e554a2ec8ffe678da6ee2ff46f5a7d6d7c458', "bytes": 8876},
        'att108l_trend_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108_elder_creek_benchmark_trend.png', "sha256": '8140aae0135f12c507d44f34a7256dcb47c27090cb59bdb958930fca6f40b386', "bytes": 331632},
        'att108l_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108k_failures.csv', "sha256": '96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2', "bytes": 65},
        'att108l_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108k_run_summary.json', "sha256": 'e27d4447c4f739f02f25a9fe325d8df3a007c0f9b15474258dffb8bec13860b9', "bytes": 344057},
        'att108l_t22_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108k_trial22_H1_DHILL_MID_Kr_1e-06_terminal.png', "sha256": 'e17b7fe0500f812090cea50a74562d74423add4c88a95676f58a41f712b73075', "bytes": 781723},
        'att108l_t22_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108k_trial22_H1_DHILL_MID_Kr_1e-06_terminal_eta.npz', "sha256": '34d22eeeef4c44bf03fe14a85d17118e7367c000ad7d943f02de3b9f8950bdd8', "bytes": 654850},
        'att108l_t23_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108k_trial23_H2_DHILL_MID_Kr_3e-06_terminal.png', "sha256": '862c40c41a2935ed854e28f7afe18fea3c4edafe46b81a8b5c842d7fcba95855', "bytes": 797061},
        'att108l_t23_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108k_trial23_H2_DHILL_MID_Kr_3e-06_terminal_eta.npz', "sha256": '072aa6c9b1da828142077e4ee2f39935d35b3f618312691a2c2404d2b255b549', "bytes": 655116},
        'att108l_t24_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108k_trial24_H3_DHILL_MID_Kr_1e-05_terminal.png', "sha256": '5ffd85a0d9e770265ed61a8e5cbeaf30ae718b4be0f5cb34df01011dcd5b8c4c', "bytes": 853829},
        'att108l_t24_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108k_trial24_H3_DHILL_MID_Kr_1e-05_terminal_eta.npz', "sha256": '542d6b487a9dd74553db90e13f1fc63ba6deeb0502bfb08d27b98c75dcb507e4', "bytes": 655735},
        'att108l_t25_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108k_trial25_H4_DHILL_MID_Kr_3e-05_terminal.png', "sha256": 'f4e9dbc0841ec108a4ec27cbda1ac402ae6567daa20c84ee41cb8a95d6f13e0e', "bytes": 982566},
        'att108l_t25_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108k_elder_creek_dhill_mid/results/cp108k_trial25_H4_DHILL_MID_Kr_3e-05_terminal_eta.npz', "sha256": '42f01a0b9809cdd9d170491ea59ab9cc02277968955e29e8f3af17de78250982', "bytes": 657113},
    },
    'att108mn_pins': {
        'att108m_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/FROZEN_V98M_CP108M_SPEC.json', "sha256": '8f6df7b7852daf0126e95da4d6b5f3cce639af5b63f1e65b95f04a31eba38a93', "bytes": 313693},
        'att108m_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/V98M_CP108M_DESIGN.md', "sha256": '7aaf37e8f80ad488a33ab404ed8ce10baf3044be4bd93ffaea838fd1cbfd51a8', "bytes": 25106},
        'att108m_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/run_v98m_cp108m_hybrid_imfd.py', "sha256": 'efc3bafbfbe562b4d8861fa42f746a55cd4e6baae1ed4ff0d7db205d55fdac4f', "bytes": 244489},
        'att108m_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/test_v98m_cp108m_readiness.py', "sha256": '82e5fd0643d4d6cda1e6762c4f6d2414e751ded8af0f6c24b55e452ddc3ad13b', "bytes": 39014},
        'att108m_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/cp108m_readiness_manifest.json', "sha256": '78551bc4a5d7f2b5eb207619709c3e27e12a21bac31fca401dc669246c6650cb', "bytes": 43457},
        'att108m_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/V98M_CP108M_INDEPENDENT_READINESS_REVIEW.md', "sha256": '0192594d8fe78364562c57c311a4dcfb420868418adcdc61b24549a35d7c51b6', "bytes": 19007},
        'att108n_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/V98M_CP108N_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": 'a43c169b8f35a8be3fa6639925af9c0dfbebfb5972f05c6afe3b9fbb4a915757', "bytes": 35596},
        'att108n_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108_elder_creek_benchmark_trend.csv', "sha256": 'b1a142ea2fc031b11564c0c2a3f5eab87085726a8229b0ce21ff537201e661b9', "bytes": 10299},
        'att108n_trend_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108_elder_creek_benchmark_trend.png', "sha256": '0e77e5299605880fc3e8462be9f3f406e06335300008c3316d9868ab2684c338', "bytes": 381865},
        'att108n_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108m_failures.csv', "sha256": '96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2', "bytes": 65},
        'att108n_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108m_run_summary.json', "sha256": 'b5dfb8409f576f5b9998478142f2da600871d8c061b2dd5e3302ce68b66186d3', "bytes": 399695},
        'att108n_t26_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108m_trial26_I1_HYBRID_Kr_1e-06_terminal.png', "sha256": '954bd83bd5225c72d6737ff8fc70f815f0748f4d3bdef76af1fe1c543de8dc75', "bytes": 783506},
        'att108n_t26_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108m_trial26_I1_HYBRID_Kr_1e-06_terminal_eta.npz', "sha256": 'fab2cc9d32bc158c472b0dba28b9addd8c4936206d931e675b92cc4126e8882d', "bytes": 654957},
        'att108n_t27_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108m_trial27_I2_HYBRID_Kr_3e-06_terminal.png', "sha256": 'd9ea8bd46c80bd76d41f89114ff52b05697a38dd360e9ffa5071b5d19cdde32d', "bytes": 805802},
        'att108n_t27_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108m_trial27_I2_HYBRID_Kr_3e-06_terminal_eta.npz', "sha256": 'da4d879ca76a57084388cf3c0a3517a783407029b9ff1c0bab8dda3f0afaaf8c', "bytes": 655098},
        'att108n_t28_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108m_trial28_I3_HYBRID_Kr_1e-05_terminal.png', "sha256": '545dc5ac04a12bec60240916b0cfc218d19cd7e20e9a74f4b0e63a6f9243172a', "bytes": 896544},
        'att108n_t28_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108m_trial28_I3_HYBRID_Kr_1e-05_terminal_eta.npz', "sha256": '19cdcd1ffa7df27d31188709f5b71bf54d9d61c13c9739867814cf5f5f35e14b', "bytes": 655948},
        'att108n_t29_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108m_trial29_I4_HYBRID_Kr_3e-05_terminal.png', "sha256": '105a350a269f04e60c25339116a0f7aaf3840c49ba2b5d9534a92f44a1262492', "bytes": 1029871},
        'att108n_t29_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108m_elder_creek_hybrid_imfd/results/cp108m_trial29_I4_HYBRID_Kr_3e-05_terminal_eta.npz', "sha256": '408aa9a88918457019905cd88a274bb3d07c58abb5e9e656f837787f15745ca5', "bytes": 657336},
    },
    'cp109a_pins': {
        'cp109a_proposal': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109a_mechanism_and_transfer_design/V99A_CP109A_PROPOSAL.md', "sha256": 'e2feec1f4abba4ff733b7c4c16522c22f1a2f0c40716787a1efe6a03aceec554', "bytes": 35165},
        'cp109a_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109a_mechanism_and_transfer_design/FROZEN_V99A_CP109A_DESIGN_SPEC.json', "sha256": '697307393814906c412384f6b7cac254d0a416f5a4ea54a479f3e9a333d712ad', "bytes": 61516},
        'cp109a_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109a_mechanism_and_transfer_design/V99A_CP109A_INDEPENDENT_SCIENTIFIC_REVIEW.md', "sha256": '2ed8e51ef1e760e5f43212e904712e1990ec40d67b6815be530ff6f47f9347e8', "bytes": 28603},
        'cp109a_r01_forensics': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109a_mechanism_and_transfer_design/research/01_forensics_east_west_fluting_and_engine.md', "sha256": 'afb0c4fe9aa2eb3b373118073596ace3f4efbd8670ed220afcce97fd6b3baac7', "bytes": 51481},
        'cp109a_r02_literature': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109a_mechanism_and_transfer_design/research/02_literature_and_opensource_lem_survey.md', "sha256": '0247ffe1e356d90f6d515b2350b56dfe400d3891a367723ea80a88a7443e2598', "bytes": 61728},
        'cp109a_r03_transfer': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109a_mechanism_and_transfer_design/research/03_untouched_catchment_transfer_plan.md', "sha256": '7d1abffc4164f2700c8b8892cfa5de4274a529e16ea6aa9162289fc9fd692b6c', "bytes": 49415},
    },
    'cp109b_r1_pins': {
        'cp109b_r1_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_elder_creek_omega_dhill/FROZEN_V99B_CP109B_SPEC.json', "sha256": '8c4e39ebf46d7f84dd969a27429c53cc90d25e81fcc9bed78d26642c9eec83e2', "bytes": 358116},
        'cp109b_r1_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_elder_creek_omega_dhill/V99B_CP109B_DESIGN.md', "sha256": '46166ecb775f040f472bf3091365295c61fbdf8febe8821c9cf2f963d7708eb2', "bytes": 25578},
        'cp109b_r1_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_elder_creek_omega_dhill/run_v99b_cp109b_omega_dhill.py', "sha256": 'a15edcadd0c0d238735ee906b2c272e4dea3b7caf4ca8b218fcca854063a0ac7', "bytes": 273235},
        'cp109b_r1_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_elder_creek_omega_dhill/test_v99b_cp109b_readiness.py', "sha256": 'd64b2ca8b122a39fd830c2b5f6eec9d91c7d6dcdcbee38f9348dac8c5c326fe6', "bytes": 49182},
        'cp109b_r1_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_elder_creek_omega_dhill/cp109b_readiness_manifest.json', "sha256": '04f35dd5e2f2df14b457f35a94fffca0fd907833e88811d3de606cfd09a7b469', "bytes": 50930},
        'cp109b_r1_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_elder_creek_omega_dhill/V99B_CP109B_INDEPENDENT_READINESS_REVIEW.md', "sha256": '05afec2c4ac699b9ea0510b0a7b32251c46237c3410184a4724933bc5ae3fd52', "bytes": 25053},
    },
    'cp109bc_pins': {
        'att109b_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/FROZEN_V99B_CP109B_SPEC.json', "sha256": 'f8c3eaea0b74019ae9a51b4ac79efff45c55abee096aa4ec2c2b31da9ed5aff6', "bytes": 359973},
        'att109b_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/V99B_CP109B_DESIGN.md', "sha256": '3dce654894270c770f02530aad7c30d65136e4e06b959f944f5fcb952122a520', "bytes": 26105},
        'att109b_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/run_v99b_cp109b_omega_dhill.py', "sha256": '1bf963770afd01d3e44a783605f2c642e325f3a4a74e5cb5e31f4dc85e4db4f5', "bytes": 273915},
        'att109b_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/test_v99b_cp109b_readiness.py', "sha256": '38aa82f923928fe900c72874153ce9a9023cce68ef5c14e94a3e72dab9496e62', "bytes": 55856},
        'att109b_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/cp109b_readiness_manifest.json', "sha256": '14e46ff4850e28e615de7c131323b3643311f3c46f7026811e86b177304ae757', "bytes": 51534},
        'att109b_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/V99B_CP109B_INDEPENDENT_READINESS_REVIEW.md', "sha256": '076ad8ede611bbc063e1985ae69cb15b4e95f6831115d31e673ffa9728d4b224', "bytes": 21425},
        'att109c_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/V99B_CP109C_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": 'e490bfe90211b3891af12deaeaa0775eb1aef181c7eabcf4c8ed782f5d74cc15', "bytes": 47270},
        'att109c_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp108_elder_creek_benchmark_trend.csv', "sha256": 'b1106d16bbe54167c7c1f4464af076f568acd3a9e08526867fec2c0299702499', "bytes": 11738},
        'att109c_trend_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp108_elder_creek_benchmark_trend.png', "sha256": '8d3d8e9a45828b44bc1fadab733df8e849556b26d5aca96a7d1bd729421af89c', "bytes": 415363},
        'att109c_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp109b_failures.csv', "sha256": '96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2', "bytes": 65},
        'att109c_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp109b_run_summary.json', "sha256": 'd6169df86956025f09d21286cd5fc1a780e89edfc0b0630976e0c35cd7cdecc8', "bytes": 456797},
        'att109c_t30_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp109b_trial30_J1_OMEGA30_DHILL025_Kr_1e-06_terminal.png', "sha256": '8f970f2494e09b5a4974e96569287e8f8ed961fd9d9759799e7031497cfd5766', "bytes": 854164},
        'att109c_t30_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp109b_trial30_J1_OMEGA30_DHILL025_Kr_1e-06_terminal_eta.npz', "sha256": '832f281b7c16a71fb15b2ad2ce69df512329a37c0f70bdcdece5322a83960cba', "bytes": 654858},
        'att109c_t31_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp109b_trial31_J2_OMEGA30_DHILL025_Kr_3e-06_terminal.png', "sha256": '146d5466eee48c07fd5adf06bec7c14ecfd65d262006804eb5f77eae8af7112d', "bytes": 864070},
        'att109c_t31_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp109b_trial31_J2_OMEGA30_DHILL025_Kr_3e-06_terminal_eta.npz', "sha256": '3af483a3dd92fcb3ef3ee914e5aa9d199be8c984681337d58470bc9bd389a124', "bytes": 654833},
        'att109c_t32_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp109b_trial32_J3_OMEGA30_DHILL025_Kr_1e-05_terminal.png', "sha256": '10af6935f0e489fd6e0b601816c3c00a8e691e681f33cb4dc8dff26423068944', "bytes": 896355},
        'att109c_t32_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp109b_trial32_J3_OMEGA30_DHILL025_Kr_1e-05_terminal_eta.npz', "sha256": 'c8906e049cd4b6c61b0acf3ab72d8103981bc50787ea67de4a5b17125054b4d3', "bytes": 655418},
        'att109c_t33_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp109b_trial33_J4_OMEGA30_DHILL025_Kr_3e-05_terminal.png', "sha256": '5b11253589bb1db77b0c8a529edce8960167467be4c1617daaca3630cfc58ea7', "bytes": 996159},
        'att109c_t33_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109b_r2_elder_creek_omega_dhill/results/cp109b_trial33_J4_OMEGA30_DHILL025_Kr_3e-05_terminal_eta.npz', "sha256": 'b014a42f28a724b1ccaf8d4c667ca88c8dc6f9282d3090038a3ed2e730e6a8c2', "bytes": 656010},
    },
    'cp109de_pins': {
        'att109d_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/FROZEN_V99D_CP109D_SPEC.json', "sha256": 'c12001e346287abece5fafc7ffb02e44566d0c60f6a7b89b27fc3ad378ae6769', "bytes": 461873},
        'att109d_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/V99D_CP109D_DESIGN.md', "sha256": 'a6a9cb10bb79f694efb08c2527c55e21358e9f824f2361c071a3ad7535291334', "bytes": 24577},
        'att109d_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/run_v99d_cp109d_uplift_omega_dhill.py', "sha256": '9314f9548a8d7f59af4517e7e7c875fe23871b1c26adfc6ed557ed65a1822bc6', "bytes": 299958},
        'att109d_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/test_v99d_cp109d_readiness.py', "sha256": 'b707578228c11ec4e1353bb5987f8e9268b83e0602e2d8b29d11bf2ca5521360', "bytes": 56971},
        'att109d_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/cp109d_readiness_manifest.json', "sha256": 'd16d55b3fac0704a0a8cdfc2ac806c285d98bbadca396d9c9ed55e94601bd953', "bytes": 60128},
        'att109d_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/V99D_CP109D_INDEPENDENT_READINESS_REVIEW.md', "sha256": '42ede2ae040ef71e56d05a6f1e8543fd32ac399d4a731b9ffe4f0496d91ccb87', "bytes": 23154},
        'att109e_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/V99D_CP109E_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": 'ec4503d04023c12fd66aecda9c54340faaefb26c55ccc0542a66be3058b5265f', "bytes": 47179},
        'att109e_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp108_elder_creek_benchmark_trend.csv', "sha256": '267eded781bf89cd151dc3a725c89b0d52a3cfacea38882cd69794b445524c6d', "bytes": 13193},
        'att109e_trend_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp108_elder_creek_benchmark_trend.png', "sha256": '30e36d7689ee3a8bdf75335704e9fab487915430b3cd0cac5469f503269a2802', "bytes": 477680},
        'att109e_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp109d_failures.csv', "sha256": '96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2', "bytes": 65},
        'att109e_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp109d_run_summary.json', "sha256": '0b52a896fc292b0b4ce6c49f1ddca883b687ecb0dcdd05f90d7844a4ee6313e9', "bytes": 565625},
        'att109e_t34_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp109d_trial34_K1_U30_OMEGA30_DHILL025_Kr_1e-06_terminal.png', "sha256": '21995f64124a92710b8d6584cd616b7f7751e8d96698a4720dc5255c0ae6cff3', "bytes": 866394},
        'att109e_t34_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp109d_trial34_K1_U30_OMEGA30_DHILL025_Kr_1e-06_terminal_eta.npz', "sha256": '68e7aab6d32a1cd55b7b40b259b27be318049abb5fe2aeb7904e95541c921e1e', "bytes": 654195},
        'att109e_t35_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp109d_trial35_K2_U30_OMEGA30_DHILL025_Kr_3e-06_terminal.png', "sha256": '7f2d4e49bb6252c021a5cce610dfab15ce615042b0d14d4c46f0df05cd1a3825', "bytes": 876061},
        'att109e_t35_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp109d_trial35_K2_U30_OMEGA30_DHILL025_Kr_3e-06_terminal_eta.npz', "sha256": '7dfcae3f2dee93524ad8eca5e96c32cc61e28b21c6e87721f804c484827dbd46', "bytes": 654248},
        'att109e_t36_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp109d_trial36_K3_U30_OMEGA30_DHILL025_Kr_1e-05_terminal.png', "sha256": '88bb783a972ae0cc04dd7a8904d5e2bc5f15d0adcc4b4836d0a4be50a7bd47b7', "bytes": 910031},
        'att109e_t36_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp109d_trial36_K3_U30_OMEGA30_DHILL025_Kr_1e-05_terminal_eta.npz', "sha256": 'dc17afd960e0e0e1c79fb64483e11bb76f9e2a3eae188215f3053173d65e5e59', "bytes": 655033},
        'att109e_t37_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp109d_trial37_K4_U30_OMEGA30_DHILL025_Kr_3e-05_terminal.png', "sha256": 'bcbaaefe44d497f017ec412067eee67fdc995544222aa2624122487921c2cbf8', "bytes": 1014675},
        'att109e_t37_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109d_elder_creek_uplift_omega_dhill/results/cp109d_trial37_K4_U30_OMEGA30_DHILL025_Kr_3e-05_terminal_eta.npz', "sha256": '98d6e8a28ba80b2b791c5deb73c773e238831522896e35892e5791196bba3576', "bytes": 655697},
    },
    'cp109fg_pins': {
        'att109f_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/FROZEN_V99F_CP109F_SPEC.json', "sha256": '0072e36bf9fc28b77f75757620e2c69f0c776e8bc74cc327ff2114668fb7b2d4', "bytes": 505117},
        'att109f_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/V99F_CP109F_DESIGN.md', "sha256": 'fd4a4d4723c2f6ac9397e3e387fb11ae5bbde972636e09526db202d3b376c44a', "bytes": 23946},
        'att109f_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/run_v99f_cp109f_dt_convergence.py', "sha256": 'f1a66b11ffa121070858408e71bc762600ae9f16361efd72ab372ed2d240785b', "bytes": 316243},
        'att109f_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/test_v99f_cp109f_readiness.py', "sha256": '1e55e97938957b5a8e186ee668ad3d80c637e2462a32a4883fe3d4d7f29d9199', "bytes": 56936},
        'att109f_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/cp109f_readiness_manifest.json', "sha256": '0a286939e4bb1fafa13f017d4e00bd8f76287d1e6bafca6a3236ae96180b5700', "bytes": 65156},
        'att109f_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/V99F_CP109F_INDEPENDENT_READINESS_REVIEW.md', "sha256": '1eca7953f37ba1aa45371839e7c4707dee1b6e05743849a430109c0f07428f53', "bytes": 18898},
        'att109g_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/V99F_CP109G_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": '7e18d1af0bef3c1caa77b8b403447415e84caf1ccd23e6540368cc7f5da08aef', "bytes": 48697},
        'att109g_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp108_elder_creek_benchmark_trend.csv', "sha256": 'c8d3ae5879ec4c090c49b31a8a920cf7d78cc60cd5fa921efc933bb11163fad3', "bytes": 14600},
        'att109g_trend_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp108_elder_creek_benchmark_trend.png', "sha256": '80ad51f0319097094ce599da104b46137c1e31a04c54eabca9c58c8db3a66446', "bytes": 522939},
        'att109g_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp109f_failures.csv', "sha256": '96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2', "bytes": 65},
        'att109g_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp109f_run_summary.json', "sha256": 'c994bbbf63635e0e764b79006993a2b81d282736fd3f0c410e51fbe411b9beaa', "bytes": 178622},
        'att109g_t38_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp109f_trial38_L1_K4_DT250_N600_terminal.png', "sha256": '8fcd09fb1c31804436fbf1fcae0c06678f3e50e5ffbf6d09cbb86daaf19660e6', "bytes": 1018128},
        'att109g_t38_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp109f_trial38_L1_K4_DT250_N600_terminal_eta.npz', "sha256": '5b065cea1f7ae7e426d0e7976ca2989ebcd3b488679c1483f4f6819b9bbf25d6', "bytes": 655654},
        'att109g_t39_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp109f_trial39_L2_K4_DT100_N1500_terminal.png', "sha256": 'bb61c9f3da26e54407d9004b218db1538d7ae82d790f634e132a9419799d36bd', "bytes": 1017789},
        'att109g_t39_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp109f_trial39_L2_K4_DT100_N1500_terminal_eta.npz', "sha256": '81996b2b2b6953efeda46ec8adaa148a10dcf57e85d969f4418b5aac509d1611', "bytes": 655756},
        'att109g_t40_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp109f_trial40_L3_E3_DT250_N600_terminal.png', "sha256": 'd0ca85912135e64cb18bb0bb5ecc03a4a89b47aa1ce0fe8f660d0ab10162b059', "bytes": 990037},
        'att109g_t40_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp109f_trial40_L3_E3_DT250_N600_terminal_eta.npz', "sha256": 'c14f3cec59d71334e8643c5a808dde987e55b0197e52426def8b1095face688b', "bytes": 655959},
        'att109g_t41_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp109f_trial41_L4_E3_DT100_N1500_terminal.png', "sha256": '857b0060f36981f2dcb257307fc9245d0be1d8ed66a140d7b71143cdb2171e25', "bytes": 991460},
        'att109g_t41_eta': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_9_cp109f_elder_creek_dt_convergence/results/cp109f_trial41_L4_E3_DT100_N1500_terminal_eta.npz', "sha256": '19b4cf88142aea96da00be784333331f934d412886e70ca219830b821f31ca62', "bytes": 655829},
    },
    'cp110a_research_pins': {
        '01_e0_locked_lithology_uplift_capabilities.md': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110a_flat_strata_and_dt_bifurcation_design/research/01_e0_locked_lithology_uplift_capabilities.md', "sha256": '3bc69df841b0c68c7f86d268dc050983e834b2b450df47ce902faa2fbcbea876', "bytes": 55361},
        '02_local_public_geology_and_flat_ic_protocol.md': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110a_flat_strata_and_dt_bifurcation_design/research/02_local_public_geology_and_flat_ic_protocol.md', "sha256": 'aa6e8b72302ba0513c85ad3618d189492feeb5e80a92472026c80b92f723f752', "bytes": 56707},
        '03_dt_bifurcation_archived_forensics.md': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110a_flat_strata_and_dt_bifurcation_design/research/03_dt_bifurcation_archived_forensics.md', "sha256": 'd7f493d10066587c7f5b1f7c24ea7822577a928781f1f0023754f981a1218c87', "bytes": 61557},
    },
    'cp110a_r1_pins': {
        'r1_proposal_md': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110a_flat_strata_and_dt_bifurcation_design/V100A_CP110A_DESIGN_PROPOSAL.md', "sha256": '02144a6778320277d88537b62b5a5437cb473b86f7c6dc08dc464887b7790954', "bytes": 49310},
        'r1_design_spec_json': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110a_flat_strata_and_dt_bifurcation_design/FROZEN_V100A_CP110A_DESIGN_SPEC.json', "sha256": '8833a96225fbdb2a47ec85733b9b182cd2db599ef9bce94545a5194c6a92342c', "bytes": 130281},
        'r1_independent_review_hold': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110a_flat_strata_and_dt_bifurcation_design/V100A_CP110A_INDEPENDENT_FEASIBILITY_REVIEW.md', "sha256": 'ab767657b895db67424cc06961b62b29b2eaed5e76565b86fa171c7f1c4d7de3', "bytes": 35577},
    },
    'cp110a_r2_pins': {
        'r2_proposal_md': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110a_r2_flat_strata_and_dt_bifurcation_design/V100A_R2_CP110A_DESIGN_PROPOSAL.md', "sha256": 'ffcb6f96b62bc6c9e80c911ea077c5c06bd03111c2e2feac0fcf66ababc774be', "bytes": 48094},
        'r2_design_spec_json': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110a_r2_flat_strata_and_dt_bifurcation_design/FROZEN_V100A_R2_CP110A_DESIGN_SPEC.json', "sha256": 'ed86fa53af8bc848b64fe65a43e4dfae9d0c633ad50e298da759e3cb0ffa316f', "bytes": 141196},
        'r2_independent_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110a_r2_flat_strata_and_dt_bifurcation_design/V100A_R2_CP110A_INDEPENDENT_FEASIBILITY_REVIEW.md', "sha256": 'd26ad68315fc4dc6c1ed403d73c7276af6e8a532ef9d9716b8ddcc301e4c687f', "bytes": 26678},
    },
    'cp110bc_pins': {
        'att110b_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/FROZEN_V100B_CP110B_SPEC.json', "sha256": '1a775e036cfe01241f1162753fd8d97b066c7bc028efe56a0a7c9bfd7153d83b', "bytes": 119678},
        'att110b_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/V100B_CP110B_DESIGN.md', "sha256": 'e676f9c62da39feff4dd81ee16eeb4b89300f3d8cd89b3940bad4e2ae0174ca3', "bytes": 21917},
        'att110b_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/run_v100b_cp110b_flat_strata.py', "sha256": '2d62cccad2869ec9d403460ea361fa994ab0a737eebec5f134e47415b5b07b40', "bytes": 268837},
        'att110b_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/test_v100b_cp110b_readiness.py', "sha256": 'a2fc9d0642aeaaabe6e802cadba3285e22a78007e2fc13bc21d544acf1a1297c', "bytes": 37483},
        'att110b_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/cp110b_readiness_manifest.json', "sha256": '8af3274c77fe16a460dae66da5477c8e9e6ad5bddb1a77952a794dc2728901ad', "bytes": 72119},
        'att110b_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/V100B_CP110B_INDEPENDENT_READINESS_REVIEW.md', "sha256": 'f8f6142469cb753cbacbfd99be85d821a07b15e6e974dadc806a89590a5aa4d9', "bytes": 18644},
        'att110c_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/V100B_CP110C_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": 'a178ef619f59e13e3e552a1baffa27d548d6949b6394b7bd6964b43b31664694', "bytes": 41510},
        'att110c_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110_flat_strata_benchmark_trend.csv', "sha256": 'e0ef3750fa4dc45b236c0e5efd6485a39b31eb6a617e8292068619601f26efac', "bytes": 7124},
        'att110c_suite_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110_flat_strata_suite_summary.png', "sha256": '3a86fb211c53e3d62a520e94a6fbc24d76173e03ed405204dce5673e3bf7bfb6', "bytes": 220162},
        'att110c_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_failures.csv', "sha256": 'f900d4762289f01ed8bb0d730bb41f14ce5c35020e767d8631bb734b4d420e59', "bytes": 76},
        'att110c_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_run_summary.json', "sha256": '98d3366e131355d4561585fc92757a307d3043eb8b3144c9dff4b754483846f4', "bytes": 116725},
        'att110c_arm01_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm01_FS-P1_plate.png', "sha256": '2881aa0b36ea6c4e034f5052d1cb7d8990623499e6bbe6d11371c6ae27420ccc', "bytes": 791338},
        'att110c_arm01_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm01_FS-P1_terminal_eta_H.npz', "sha256": '1fb36069a585739b49e2f11bbdeb093189b8b4f23d939c2ff015c60d6a50dfd6', "bytes": 978991},
        'att110c_arm02_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm02_FS-P2_plate.png', "sha256": 'b0fe30502075e9b75ea774ec91757f54522f24a5751c82b9530833061876f1d4', "bytes": 785736},
        'att110c_arm02_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm02_FS-P2_terminal_eta_H.npz', "sha256": '855905ca3877c479c7029db904ca798565e92efe93f83cf8e53fdcb2396e1dde', "bytes": 972506},
        'att110c_arm03_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm03_FS-P3_plate.png', "sha256": '8c108ca6d0b9f4d20820a1e0d4f7e8c7119b85f055152fbccb282ef62b6cc63e', "bytes": 785017},
        'att110c_arm03_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm03_FS-P3_terminal_eta_H.npz', "sha256": '7205584e02e5e73160c4f9232a09e79bb55eca0831014a0a8cc53ebbcc9ba751', "bytes": 976983},
        'att110c_arm04_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm04_NC-1_plate.png', "sha256": '3ca229dffa34170b56586b9215e3628d41668951cdbe0814bcfb3de6e3b918ad', "bytes": 863939},
        'att110c_arm04_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm04_NC-1_terminal_eta_H.npz', "sha256": 'c58d71576382b4d6374f8346e8c29fb400c9b82c557d8a9a2910d62b30c448f2', "bytes": 1049902},
        'att110c_arm05_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm05_NC-2_plate.png', "sha256": 'e2bc498feeac1621c51e1b0f793afe597a424a2cd3f8e54e8a270d57a6094370', "bytes": 761684},
        'att110c_arm05_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm05_NC-2_terminal_eta_H.npz', "sha256": '7291a266f21de824315869f49f0668dc39c978e8f1cfde99a2ca72ecfb457b28', "bytes": 1138142},
        'att110c_arm06_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm06_NC-3_plate.png', "sha256": '89664197e6daaf1e7b27d2e9ef250ad756147c2ea44c520bdfa57041ce3969eb', "bytes": 742477},
        'att110c_arm06_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm06_NC-3_terminal_eta_H.npz', "sha256": '87611e05335c4c492524b7473ce23bf84d5c45cb090c82404488bf922699dc5f', "bytes": 980373},
        'att110c_arm07_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm07_NC-4_plate.png', "sha256": '3bc95be82f8177dfcd4a28623313c655cd684e4b985d007a1e9ff5028636be25', "bytes": 849296},
        'att110c_arm07_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm07_NC-4_terminal_eta_H.npz', "sha256": '04c5cb89124d2ad11c1735256a0a2aafb9a3826360feb1ee1ea666cb0ee6cdfb', "bytes": 1040787},
        'att110c_arm08_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm08_FS-DT_plate.png', "sha256": 'f614f6ba01f21ad3bdea5c3b1d5742ca4fc2028b18846a4745e31ce451d6f94e', "bytes": 789132},
        'att110c_arm08_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110b_flat_strata_formation/results/cp110b_arm08_FS-DT_terminal_eta_H.npz', "sha256": '24a1b0d720688033dfd8fae84cc8e982dc3f5eb861794cd28484f31d99e8ff9d', "bytes": 980293},
    },
    'cp110d_design_pins': {
        'cp110d_fixc_physics_memo': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_design/CP110D_FIXC_PHYSICS_MEMO.md', "sha256": 'b4aad0510d8c05154ff65539d9e0b5a06e28ef34e9ec04009584d88574f323f8', "bytes": 32322},
    },
    'cp110de_pins': {
        'att110d_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/FROZEN_V100D_CP110D_SPEC.json', "sha256": 'ecc07f54dd97721c2f897bab3ac5279b28c7bf3c7f7007b3726544d122b5b1e9', "bytes": 137698},
        'att110d_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/V100D_CP110D_DESIGN.md', "sha256": '6697d1d2df7aaec1bab247bad7217b2249adc618b704da9ec30ba15e1626f6b8', "bytes": 20746},
        'att110d_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/run_v100d_cp110d_flat_strata_v2.py', "sha256": '324eb99a158726f0e01c15fc309e2c765be78de71cdc3e89dbe4581d81c9aaa2', "bytes": 307247},
        'att110d_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/test_v100d_cp110d_readiness.py', "sha256": 'd9f3bcf8b6f5cdfb515fe098d86c9491d189b7ad96d5da4195170b64423dd254', "bytes": 43872},
        'att110d_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/cp110d_readiness_manifest.json', "sha256": '60127c74afc11ded6043a0ef0bdfff01f495de3823b2c23cadd6d15860c607c9', "bytes": 80701},
        'att110d_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/V100D_CP110D_INDEPENDENT_READINESS_REVIEW.md', "sha256": '04880ea62bfb0dfbd86b3e113d187abc4059028fa2e3158cc9e803703a3e8e36', "bytes": 17718},
        'att110e_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/V100D_CP110E_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": '09fdf3a09c244378e07838e328899314790bfcf56b350884474a7295709a4f9b', "bytes": 41412},
        'att110e_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110_flat_strata_benchmark_trend.csv', "sha256": 'd8de7e7080285a0092c8984a83a58d9a38831351e156a3ddaea62e68ee527758', "bytes": 13159},
        'att110e_cum_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110_flat_strata_cumulative_trend.png', "sha256": '0a27103a94d4c8f4da18cd97e2ca071c2bb9eb369642b32d5dd8a6162dc98b5f', "bytes": 217206},
        'att110e_suite_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_flat_strata_v2_suite_summary.png', "sha256": '1538da1121df871dd120c28fb5309698fffba933152f0ebda10f3249cf3481f8', "bytes": 220045},
        'att110e_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_failures.csv', "sha256": 'f900d4762289f01ed8bb0d730bb41f14ce5c35020e767d8631bb734b4d420e59', "bytes": 76},
        'att110e_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_run_summary.json', "sha256": '3807e3b37fad52f7b3baca58193b2a30130cb873eec220a8698bc55ee7cfe737', "bytes": 125542},
        'att110e_arm01_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm01_FS-P1_plate.png', "sha256": 'df0eca8b6443ceef0b5031ca2ecf748bce83e86ee84b362b8edf52c66c1a0f50', "bytes": 859842},
        'att110e_arm01_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm01_FS-P1_terminal_eta_H.npz', "sha256": '3e95ceba48bf2eb83f30b53c5ad2d236712518af67f1e933c4d009c00b429b91', "bytes": 979146},
        'att110e_arm02_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm02_FS-P2_plate.png', "sha256": '4a141b5b485a8d2993d462e43d677ba483b2329107009af7d57b6c1b0e2294dd', "bytes": 861304},
        'att110e_arm02_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm02_FS-P2_terminal_eta_H.npz', "sha256": 'f3aee0a4fa6840bc341852956a59d9186f6481a1153f6a108913149674c6c3a3', "bytes": 982477},
        'att110e_arm03_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm03_FS-P3_plate.png', "sha256": '0f8b17694911873ddedfedb6e492e4d2cd20c9f4d92a1f639c470a869cf22cac', "bytes": 871552},
        'att110e_arm03_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm03_FS-P3_terminal_eta_H.npz', "sha256": '5c35312c7f015e9cc6727e813d1a900a4b5663b0034478f8c898ee3876d424f8', "bytes": 979889},
        'att110e_arm04_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm04_NC-1_plate.png', "sha256": '2c8243b93208fcc10108a4206046063868deb9f77a58e13910e5b92b103f370a', "bytes": 953099},
        'att110e_arm04_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm04_NC-1_terminal_eta_H.npz', "sha256": 'ab4e49088e52d5fd244cbb9de201a5f58d7564f9a29919f6e0dc99efd5683ea2', "bytes": 972203},
        'att110e_arm05_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm05_NC-2_plate.png', "sha256": 'a948c892358cb9216d7cb38b65aa6bd774b5d9d3c1678f2ca1cc6adfc46b9858', "bytes": 733254},
        'att110e_arm05_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm05_NC-2_terminal_eta_H.npz', "sha256": '165a5f1870bba676b0c65bd2d4005e1826a51909add04a46fc204927a641e812', "bytes": 1116868},
        'att110e_arm06_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm06_NC-3_plate.png', "sha256": '2f928cb75a187ae0d14bab5bd5a72fa138411a6de1733926b4d7fc96a327deec', "bytes": 857970},
        'att110e_arm06_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm06_NC-3_terminal_eta_H.npz', "sha256": '991cbdafe7c22c7a8708527e55e4a31fdf782a2a421d9848e8cfab4092c92d9b', "bytes": 973485},
        'att110e_arm07_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm07_NC-4_plate.png', "sha256": '6ca0d4faff4866412794e0c184a5db8df710dff42bb1463fb98816a45f4ee035', "bytes": 900582},
        'att110e_arm07_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm07_NC-4_terminal_eta_H.npz', "sha256": '13243b36ef83007c9de8262f484b3f2ae8dac68959b5f096486b2d3bfdddff9e', "bytes": 963053},
        'att110e_arm08_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm08_FS-DT_plate.png', "sha256": '08145e7d08ab1391f910a1a79b91201b22184d3239bac7e07c35cbabbf7c42c5', "bytes": 855363},
        'att110e_arm08_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_0_cp110d_flat_strata_v2_formation/results/cp110d_arm08_FS-DT_terminal_eta_H.npz', "sha256": '4f4da349b44f68b70109126c3e260842df166f7da48c1a2f108b07d1a694e31d', "bytes": 980854},
    },
    'cp111a_design_pins': {
        'cp111a_design_and_physics_memo': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111a_nc3_and_dt_contact_design/CP111A_DESIGN_AND_PHYSICS_MEMO.md', "sha256": '083524a4f314d8dd6f93ff226b50c7d9d8adec687ea4561a8b79d23f7212dd5a', "bytes": 38191},
    },
    'cp111bc_pins': {
        'att111b_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/FROZEN_V101B_CP111B_SPEC.json', "sha256": '50e51604e0799cdc74f858d9354a6d4f36fefd917a88811971118b80a03558d7', "bytes": 159806},
        'att111b_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/V101B_CP111B_DESIGN.md', "sha256": '5b914fbcb6d6b1850f441fe434857e6e74dc9d2bb0e6c75885d8d3625d82f251', "bytes": 19651},
        'att111b_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/run_v101b_cp111b_flat_strata_v3.py', "sha256": 'f0b28922bdea55b9472e21b04976260aff204d4a5f4e9d4d5a77b40ed533a81c', "bytes": 329318},
        'att111b_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/test_v101b_cp111b_readiness.py', "sha256": 'e9531425bf7d9680e8dd2e2fecfd1fd418417e39d9e11cdc31544fb124011126', "bytes": 43686},
        'att111b_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/cp111b_readiness_manifest.json', "sha256": '6edb61cb342ac1e267ca9c042a378eeece224bb4d37e3875b5bb33900204b56f', "bytes": 89496},
        'att111b_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/V101B_CP111B_INDEPENDENT_READINESS_REVIEW.md', "sha256": 'cf22370ba6ed4dfe01841a9ff0d8b6269e01f46f94acc350d2c6e929c7995c24', "bytes": 16358},
        'att111c_outcome_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/V101B_CP111C_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": '67722272fef62b015c0122114a03fb270371cf008be3fd455070bd6440f9161a', "bytes": 33915},
        'att111c_trend_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp110_flat_strata_benchmark_trend.csv', "sha256": '882951a29172f667a67654efd0c223f5f887159e5c1325299cb4f4e382aed443', "bytes": 21569},
        'att111c_trend_27_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp110_flat_strata_27trial_trend.png', "sha256": 'e5e30c7d7215b524c5759747312155b1bd09ab6f1ecd40efdd7b3f1521c3545c', "bytes": 385352},
        'att111c_suite_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_flat_strata_v3_suite_summary.png', "sha256": '54bd8cf581273a64681606c664c6edfe3bc23c90eeda004dedad3985a22174a9', "bytes": 240832},
        'att111c_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_failures.csv', "sha256": 'f900d4762289f01ed8bb0d730bb41f14ce5c35020e767d8631bb734b4d420e59', "bytes": 76},
        'att111c_run_summary': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_run_summary.json', "sha256": 'dca9f8b7e84e2bfd37394e023e1b40bf9a804512c8afefb94667aa765790414f', "bytes": 182955},
        'att111c_arm01_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm01_FS-P1_plate.png', "sha256": 'fc9179b46c744abccd663973b4b11506bab4d80a89802020329a78c1a4847a0e', "bytes": 844801},
        'att111c_arm01_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm01_FS-P1_terminal_eta_H.npz', "sha256": '93bbdd4bc6e633602b614d300f479955b6282f53901860678dc69b605ab97e7f', "bytes": 976697},
        'att111c_arm02_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm02_FS-P2_plate.png', "sha256": 'f603b3a1c4b00473067dc3fe46406c86303794faa6ab984de80416e7e2853e76', "bytes": 848208},
        'att111c_arm02_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm02_FS-P2_terminal_eta_H.npz', "sha256": 'd1b5b7610563936e52531f91d2682f6884ec2bcff83382e8589e2097318267b0', "bytes": 979301},
        'att111c_arm03_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm03_FS-P3_plate.png', "sha256": 'fbfa2d2e03d92067fb5bf5c97be5dc4de08a6dd47a4743b19cc3cfe131681526', "bytes": 859547},
        'att111c_arm03_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm03_FS-P3_terminal_eta_H.npz', "sha256": '4df9a3277b97aca60334ed33ed43e11d2424c23bd26758af927f82600dd2a5cc', "bytes": 978194},
        'att111c_arm04_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm04_NC-1_plate.png', "sha256": 'f4ccdb35dcf3dcb3178a32da288fc5867a73b464da06a2397be9c4db6446373b', "bytes": 896341},
        'att111c_arm04_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm04_NC-1_terminal_eta_H.npz', "sha256": '5a1d7e9cf4cea0f2f2299a68506f06550e306e50e8583dedd4676be2a805d695', "bytes": 971667},
        'att111c_arm05_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm05_NC-2_plate.png', "sha256": 'f5a16d14e4bc467d8aaa0e79d5c039a6353b9eb4c0412419b3f7eb71c64fa165', "bytes": 719897},
        'att111c_arm05_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm05_NC-2_terminal_eta_H.npz', "sha256": 'b36b2aef4a00ac855b2c6fd2449526bfa373067c9cd8bfc1277bf0818e34f6e7', "bytes": 1115752},
        'att111c_arm06_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm06_NC-3_0_plate.png', "sha256": '72dbba4094db1ab9399c535006c57ea3a4029799694aa52fc72800034bcc9810', "bytes": 844072},
        'att111c_arm06_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm06_NC-3_0_terminal_eta_H.npz', "sha256": 'b2fda8c93b91fc6d0bc9703656e249747c0a89f545224bc1fbc5a7029fb20670', "bytes": 968272},
        'att111c_arm07_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm07_NC-3_90_plate.png', "sha256": '89091d7e78d3b6ff3c3179c38b3eeb0536f74965aebe1be902a4d8995b5f389d', "bytes": 844852},
        'att111c_arm07_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm07_NC-3_90_terminal_eta_H.npz', "sha256": '3cc56c35d16598cfe0397a284272725eca20cb07ecde43cc5ae5a9e69f1576f5', "bytes": 967153},
        'att111c_arm08_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm08_NC-3_180_plate.png', "sha256": 'e7295817ad9335855e3291ad536dcb22a2dcdd9b8e3178dd83a5ef62eec78f7a', "bytes": 850368},
        'att111c_arm08_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm08_NC-3_180_terminal_eta_H.npz', "sha256": '336f2a9f37c53e9f003b26021076351a275da0afb0f8e7932ffb8d2af5d49932', "bytes": 968032},
        'att111c_arm09_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm09_NC-3_270_plate.png', "sha256": 'd15bd1cd7c3decba31196c986e8bfde554ee73873c5aa7db7db03016b3f9fd73', "bytes": 846886},
        'att111c_arm09_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm09_NC-3_270_terminal_eta_H.npz', "sha256": 'e9bd3a962bd46b502a5903d5c7acf99804a2345b1319519676ddc4c0e0549933', "bytes": 967146},
        'att111c_arm10_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm10_NC-4_plate.png', "sha256": 'ec90f40c6bc9ca42bb548fea1014b7b616d7f14f51c8d8146415d998d1bb8e9e', "bytes": 871168},
        'att111c_arm10_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm10_NC-4_terminal_eta_H.npz', "sha256": 'a7f45caf08bdf99d9d6de585ec5787b446c258010d605f2f3547f391ba447f54', "bytes": 944109},
        'att111c_arm11_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm11_FS-DT_plate.png', "sha256": 'fdfcfc21667bd0cfd1480f8b18375487084ae9c5884dd2c78e55ba154eea6676', "bytes": 846021},
        'att111c_arm11_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_1_cp111b_flat_strata_v3_formation/results/cp111b_arm11_FS-DT_terminal_eta_H.npz', "sha256": '17d7a508a707a4d42ff8f28318cc69130d772c3b0a9c584cfe8f82f94c8b8bfa', "bytes": 977488},
    },
    'cp112a_design_pins': {
        'cp112a_nc1_closure_memo': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112a_nc1_closure_design/CP112A_NC1_CLOSURE_DESIGN_MEMO.md', "sha256": '6e2ecefa16894f146b2d07e9ebb0b71bf5a194e79e5fcb1335b61323e22c3d27', "bytes": 29217},
    },
    'cp112b_r1_pins': {
        'cp112b_r1_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_nc1_closure_followup/FROZEN_V102B_CP112B_SPEC.json', "sha256": 'ec68ea2c2c1a3105b9c58a30ae72e827db2e16aedd25fcbc19da5471427d407d', "bytes": 124966},
        'cp112b_r1_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_nc1_closure_followup/V102B_CP112B_DESIGN.md', "sha256": '12712a9b641fe54d3a2dc26a99e2d8b120628791e797079742b099d625073ddd', "bytes": 10336},
        'cp112b_r1_runner': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_nc1_closure_followup/run_v102b_cp112b_nc1_closure.py', "sha256": '04f137d54bf7d7631521bcc6978ce5b9ec2006bf3b039c68b1aeb6782fccc16c', "bytes": 277199},
        'cp112b_r1_tests': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_nc1_closure_followup/test_v102b_cp112b_readiness.py', "sha256": '60827599cdb1bbfeb1a8f68bcab55944a8522cbf7aee59ec96f1b6d3b52c0be5', "bytes": 21339},
        'cp112b_r1_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_nc1_closure_followup/cp112b_readiness_manifest.json', "sha256": '9fb7ba6b1f6ab2145189ed5d1888ad3ca81b1eb24511813291275ac7fcb066c2', "bytes": 100041},
        'cp112b_r1_hold_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_nc1_closure_followup/V102B_CP112B_INDEPENDENT_READINESS_REVIEW.md', "sha256": '14e48c24ce2385620cf39d5fa64d3070543c11ba480f15fab471c05b158fdbe4', "bytes": 23187},
    },
    'cp112b_r2_pins': {
        'cp112b_r2_frozen_v102b_r2_cp112b_spec': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/FROZEN_V102B_R2_CP112B_SPEC.json', "sha256": 'e1712ce330ffe1f8ae2be6446e6a86e2dbe1fbaee818ed7c3fb850e5a4bd84ad', "bytes": 127621},
        'cp112b_r2_v102b_r2_cp112b_design': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/V102B_R2_CP112B_DESIGN.md', "sha256": '0636109b564743ad95ce4b40fbca1aac3ee9648568f4a32fba23722caf0a3105', "bytes": 10871},
        'cp112b_r2_v102b_r2_cp112b_independent_readiness_review': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/V102B_R2_CP112B_INDEPENDENT_READINESS_REVIEW.md', "sha256": '9588b4214dcf4b4533e73a6b2a729d074d1ca750a789a8a95efffbb484c85c29', "bytes": 16989},
        'cp112b_r2_v102b_r2_cp112c_outcome_independent_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/V102B_R2_CP112C_OUTCOME_INDEPENDENT_AUDIT.md', "sha256": '3e5e9ca9f679d1bf6627803943ef930983030f6d373d1aa0a0a784187e984d26', "bytes": 31313},
        'cp112b_r2_cp112b_r2_readiness_manifest': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/cp112b_r2_readiness_manifest.json', "sha256": '46f30cc82ecbfbc7ea0c47747eeedc2af623a7f1dfa804b42fd914a49ebc36d0', "bytes": 101914},
        'cp112b_r2_run_v102b_r2_cp112b_nc1_closure': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/run_v102b_r2_cp112b_nc1_closure.py', "sha256": '5f0037fc9c9f49723f9e2426d6858c78999dbb609e9bbdcbe731f19b84d3bb4c', "bytes": 281386},
        'cp112b_r2_test_v102b_r2_cp112b_readiness': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/test_v102b_r2_cp112b_readiness.py', "sha256": 'b17945cb11b23122b25d5c11df1020760fd7952cd3e167388bc69b0394d1f638', "bytes": 25336},
        'cp112c_r2_res_cp112_nc1_closure_ledger_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112_nc1_closure_ledger.csv', "sha256": '0d740ac46245be3d0aec45965931a514156b44c2709a8866064f8355ceee1d39', "bytes": 3969},
        'cp112c_r2_res_cp112_nc1_closure_simple_chart_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112_nc1_closure_simple_chart.png', "sha256": '016094227c87b678a996e2f24e83867857e20259c29c37b1d5dd208caa55c1a8', "bytes": 318340},
        'cp112c_r2_res_cp112b_r2_arm01_nc_1_s1_plate_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_arm01_NC-1_s1_plate.png', "sha256": '66938830e57d51c4ac9de16f50ae4abf3dd9b966b4100c395e386a7d0d01fbae', "bytes": 842576},
        'cp112c_r2_res_cp112b_r2_arm01_nc_1_s1_terminal_eta_h_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_arm01_NC-1_s1_terminal_eta_H.npz', "sha256": '5a1d7e9cf4cea0f2f2299a68506f06550e306e50e8583dedd4676be2a805d695', "bytes": 971667},
        'cp112c_r2_res_cp112b_r2_arm02_nc_1_s2_plate_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_arm02_NC-1_s2_plate.png', "sha256": 'd8d48abcaaebfd67769cbd94a7687691d2b8fec903f6e231f4897409a780943c', "bytes": 862135},
        'cp112c_r2_res_cp112b_r2_arm02_nc_1_s2_terminal_eta_h_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_arm02_NC-1_s2_terminal_eta_H.npz', "sha256": '87e8adb193113ba22f255a302dd81640e03f29a853e735358570d3fcfc9339fe', "bytes": 972262},
        'cp112c_r2_res_cp112b_r2_arm03_nc_1_s3_plate_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_arm03_NC-1_s3_plate.png', "sha256": '16bb2fd318739f9ab8ebc9608f458566604139e3f863d089866dc0d972ee1f80', "bytes": 824629},
        'cp112c_r2_res_cp112b_r2_arm03_nc_1_s3_terminal_eta_h_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_arm03_NC-1_s3_terminal_eta_H.npz', "sha256": '3b245bfb30604fc7d96ad891efe892b05174bd1ac1c9081a7045f6adcd405345', "bytes": 971159},
        'cp112c_r2_res_cp112b_r2_arm04_nc_1_dt_plate_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_arm04_NC-1_DT_plate.png', "sha256": '221fa56c14427e88ceb7aba29df8f0deada7deeae23638706a132a01b7003974', "bytes": 837481},
        'cp112c_r2_res_cp112b_r2_arm04_nc_1_dt_terminal_eta_h_npz': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_arm04_NC-1_DT_terminal_eta_H.npz', "sha256": '8c80b4ce2a7c0d792e71b512d74ac9262ed8f4efd203093970efcfb4066bc6da', "bytes": 973858},
        'cp112c_r2_res_cp112b_r2_failures_csv': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_failures.csv', "sha256": 'fc73bf66510caaba382f8dd74254e519184bc11ab3ae1ce3443b2f2bd814c06c', "bytes": 48},
        'cp112c_r2_res_cp112b_r2_nc1_closure_summary_png': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_nc1_closure_summary.png', "sha256": 'ba8be5d075779c05057fd5c42b6aef3fc144f877484ae77a112da86c37a69767', "bytes": 197452},
        'cp112c_r2_res_cp112b_r2_run_summary_json': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_2_cp112b_r2_nc1_closure_followup/results/cp112b_r2_run_summary.json', "sha256": '56749e1b7adabe12d22b678ac3ee9e42dba4b0ba92e8a3360a24e4ea33774b54', "bytes": 65996},
    },
    'cp113a_design_pins': {
        'cp113a_01_archival_real_site_inventory_and_completeness': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_3_cp113a_archival_real_site_design/01_archival_real_site_inventory_and_completeness.md', "sha256": 'bd0e2f1e85c4339781cc212e807f4f97fad41f30745263fa83fa67879f8242a8', "bytes": 48836},
        'cp113a_02_geologic_constraints_e0_fit_and_holdout_audit': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_3_cp113a_archival_real_site_design/02_geologic_constraints_e0_fit_and_holdout_audit.md', "sha256": 'c068e79552da9ffda274d23a4d032ce0601cc9387feb29f13336b83cc0795c67', "bytes": 50496},
        'cp113a_03_near_flat_experiment_and_staged_video_proposal': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_3_cp113a_archival_real_site_design/03_near_flat_experiment_and_staged_video_proposal.md', "sha256": 'a7542cae4868d39df76969d8a77ea27e19c6ca2d898fc70ab7f682b812d710d9', "bytes": 46387},
        'cp113a_cp113a_independent_scientific_challenge': {"path": 'inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_3_cp113a_archival_real_site_design/CP113A_INDEPENDENT_SCIENTIFIC_CHALLENGE.md', "sha256": 'd2716a76606a0ba551147feb68b25d352869af03cc2a724ad36c6dfeefaa3278', "bytes": 45208},
    },
}

EXPECTED_TOTAL_UPSTREAM_PINS = 343

PREDECESSOR_DIR_CHECKS = [
    (P3 + "/v9_8_cp108_elder_creek_real_terrain", 8, 13, None),
    (P3 + "/v9_8_cp108c_elder_creek_outlet_boundary", 8, 12, None),
    (P3 + "/v9_8_cp108e_elder_creek_mfd_routing", 7, 12, None),
    (P3 + "/v9_8_cp108g_elder_creek_acrit_channel_init", 7, 12, None),
    (P3 + "/v9_8_cp108i_elder_creek_dhill_diffusivity", 7, 12, None),
    (P3 + "/v9_8_cp108k_elder_creek_dhill_mid", 7, 12, None),
    (P3 + "/v9_8_cp108m_elder_creek_hybrid_imfd", 7, 12, None),
    (P3 + "/v9_9_cp109a_mechanism_and_transfer_design", 3, 0, 3),
    (P3 + "/v9_9_cp109b_elder_creek_omega_dhill", 6, 0, None),
    (P3 + "/v9_9_cp109b_r2_elder_creek_omega_dhill", 7, 12, None),
    (P3 + "/v9_9_cp109d_elder_creek_uplift_omega_dhill", 7, 12, None),
    (P3 + "/v9_9_cp109f_elder_creek_dt_convergence", 7, 12, None),
    (R1_REL, 3, 0, 3),
    (R2_REL, 3, 0, 0),
    (CP110B_REL, 7, 20, None),
    (CP110D_DESIGN_REL, 1, 0, None),
    (CP110D_REL, 7, 21, None),
    (CP111A_DESIGN_REL, 1, 0, None),
    (CP111B_REL, 7, 27, None),
    (CP112A_REL, 1, 0, None),
    (CP112B_R1_REL, 6, 0, None),
    (CP112B_R2_REL, 7, 13, None),
    (CP113A_REL, 4, 0, None),
]

# ---------------------------------------------------------------------------
# Grid, pink-noise IC, exact 90-field Track 1 SimConfig & frozen real anchors
# ---------------------------------------------------------------------------
NX = 200
NY = 200
DX = 25.0
DY = 25.0
INTERIOR_CELLS = (NY - 2) * (NX - 2)  # 39,204
INTERIOR_AREA_KM2 = INTERIOR_CELLS * DX * DY / 1.0e6  # 24.5025 km^2

DURATION_YR = 2500000.0
BASE_N_STEPS = 10000
BASE_DT_YR = 250.0
BASE_U_M_YR = 5.0e-4
BASE_KR = 9.5e-6
BASE_KS = 2.85e-5
BASE_DHILL = 0.025
BASE_RECORD_STRIDE_P1 = 25
EXPECTED_SNAPS_P1 = 1 + BASE_N_STEPS // BASE_RECORD_STRIDE_P1  # 401

MAX_NEWTON_2D = 12
MAX_CG_2D = 80
CLOSURE_REL_MAX = 1.0e-11
STEEP_SC_EFF_CELLS_MAX = 39
STEEP_SC_EFF_FRAC_MAX = 0.001
MAX_H_FINAL_LT_M = 25.0
EMERGENT_MIN_AREA_KM2 = 2.0
EMERGENT_MIN_CELLS = int(round(EMERGENT_MIN_AREA_KM2 * 1.0e6 / (DX * DY)))  # 3,200
EMERGENT_SUB1_RELIEF_MIN_KM2 = 3.0

PINK_IC_LAMBDA_MIN_M = 250.0
PINK_IC_LAMBDA_MAX_M = 1500.0
PINK_IC_TAPER_M = 100.0
PINK_IC_TARGET_STD_M = 0.75
PINK_IC_ISO_RANGE = (0.85, 1.15)
PINK_IC_EXPECTED_MODES = 1220

SEED_DEFS = {
    "s_1": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_1",
        "seed_uint32": 0x2243E60B,
        "verified_sha256": "099d2f5c6e43f37e2b7033ce1a9c8381a9c826247260c80c4434c551ead73863",
    },
    "s_2": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_2",
        "seed_uint32": 0x3FA1C6B1,
        "verified_sha256": "b88d989c68f0dfe7a98347d226d89670f61074a349cb6e54a25f5a1efbc2ae45",
    },
    "s_3": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_3",
        "seed_uint32": 0x3D32CBE3,
        "verified_sha256": "413eca076b9054d891a5916084ef16215e3b8f396d1073150f169cef59c44edf",
    },
}

CAPS = {
    "max_solver_calls": 8,
    "retries": 0,
    "per_call_wall_s": 1200.0,
    "total_wall_s": 5400.0,
    "results_storage_bytes": 367001600,  # 350 MiB (covers 401 float64 snaps + 8 terminal npz + 10 PNGs)
    "png_bytes_each": 3670016,           # 3.5 MiB
}

# Frozen real-site target morphometric anchors precomputed directly from
# att105d2_elder_creek_obsH_25m_frozen.npz (SHA 955ff7d6...) using the EXACT frozen
# operators scored on simulated emergent closed catchments (per-catchment z_norm pooled).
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
        "pour_points_rc": [[220, 45]],
        "epistemic_label": "EXPOSED_DEV_ONLY_BENCHMARK",
    },
    "M_HOLD": {
        "n_cells": 8952,
        "area_km2": 5.595,
        "z_min_m": 526.0270673828124,
        "z_max_m": 1250.6910462890626,
        "relief_m": 724.6639789062501,
        "p95_minus_p05_m": 507.3448837158202,
        "HI": 0.5237007052753316,
        "s50": 0.49120986496110486,
        "s90": 0.7006070164838132,
        "n_gt_1p25": 0,
        "Dd_km_per_km2": 1.906057574485524,
        "valley_2edt_med_m": 300.0,
        "k_sn_050_m": 125.16736346525565,
        "theta": 0.2763832360676363,
        "mask_sha256": "d3bd09064d4f4327ec8bb59a4bc7148b5a9cae9a9c92b26402a817efb4ea2610",
        "pour_points_rc": [[168, 183], [176, 154]],
        "epistemic_label": "EXPOSED_DEV_ONLY_BENCHMARK",
    },
    "EC_SW_BASIN_A": {
        "n_cells": 12115,
        "area_km2": 7.571875,
        "z_min_m": 451.22774697265623,
        "z_max_m": 1133.0281470703126,
        "relief_m": 681.8004000976564,
        "p95_minus_p05_m": 473.94746271484354,
        "HI": 0.3975649587841076,
        "s50": 0.41013376868276186,
        "s90": 0.6137593201844733,
        "n_gt_1p25": 0,
        "Dd_km_per_km2": 1.9559193121278515,
        "valley_2edt_med_m": 300.0,
        "k_sn_050_m": 103.68830269363603,
        "theta": 0.6613071173933679,
        "mask_sha256": "409306e2e37acf5d9326a4bbec2aee8ed8124bea019a8e082fdca53dbad1b9be",
        "pour_points_rc": [[11, 14]],
        "epistemic_label": "UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY",
    },
    "EC_W_BASIN_B": {
        "n_cells": 5127,
        "area_km2": 3.204375,
        "z_min_m": 435.05041044921876,
        "z_max_m": 937.4091037109375,
        "relief_m": 502.35869326171877,
        "p95_minus_p05_m": 374.31353730957034,
        "HI": 0.4273068437948455,
        "s50": 0.38594518362420877,
        "s90": 0.5646737766631883,
        "n_gt_1p25": 0,
        "Dd_km_per_km2": 1.9227680397022227,
        "valley_2edt_med_m": 316.22776601683796,
        "k_sn_050_m": 90.25835614972311,
        "theta": 0.6739107163974167,
        "mask_sha256": "367f62bfef3b2409ef182bfe0dc155630b282a856f4628eaf7758119822815f3",
        "pour_points_rc": [[126, 17]],
        "epistemic_label": "UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY",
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
        "pour_points_rc": [[11, 14], [126, 17]],
        "epistemic_label": "UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY",
    },
}

# Exact 90-field Track 1 Baseline SimConfig (ALL 90 fields explicitly frozen; runoff_r=1.0, m_exp=0.5!)
BASE_TRACK1_SIM_CONFIG = {
    "nx": 200,
    "ny": 200,
    "dx": 25.0,
    "dy": 25.0,
    "n_steps": 10000,
    "duration_yr": 2500000.0,
    "outlet_mask": 15,
    "bc_mode": 0,
    "routing_mode": 2,
    "mfd_p": 2.0,
    "z0": 0.0,
    "sx": 0.0,
    "sy": 0.0,
    "H0": 0.0,
    "noise_rms": 0.0,
    "runoff_r": 1.0,
    "K_r": 9.5e-6,
    "K_s": 2.85e-5,
    "m_exp": 0.5,
    "V_settle": 0.5,
    "H_star": 0.5,
    "phi": 0.30,
    "F_f": 0.20,
    "A_crit": 0.0,
    "space_gs_iters": 6,
    "D_hill": 0.025,
    "S_crit": 1.25,
    "alpha_crit": 0.92,
    "diff_2d_iso": 1,
    "mech_id": 5,
    "uniform_U": 5.0e-4,
    "facing": 0.0,
    "W_tot": 0.0,
    "x0_m": 0.0,
    "strike_deg": 0.0,
    "kappa_f": 0.0,
    "dip_deg": 0.0,
    "hinge_w": 0.0,
    "f_hw": 0.0,
    "g_y": 0.0,
    "c_y": 0.0,
    "u_fw": 0.0,
    "g_fw": 0.0,
    "lambda_flex": 0.0,
    "a_roll": 0.0,
    "L_roll": 0.0,
    "a_grab": 0.0,
    "w_grab": 0.0,
    "n_inflows": 0,
    "inflow_edge": [0, 0],
    "inflow_pos": [0.0, 0.0],
    "inflow_sigma": [0.0, 0.0],
    "inflow_A_ext": [0.0, 0.0],
    "inflow_beta_sed": [0.0, 0.0],
    "inflow_d_apex": [0.0, 0.0],
    "record_stride": 0,
    "lith_mode": 0,
    "lith_K_ratio": 1.0,
    "lith_z_mid": 0.0,
    "lith_thick": 0.0,
    "lith_dip_deg": 0.0,
    "lith_strike_deg": 0.0,
    "lith_kappa": 0.0,
    "lith_plunge_y": 0.0,
    "lith_trans_w": 0.0,
    "lith_x0_m": 0.0,
    "lith2_z_offset": 0.0,
    "lith2_thick": 0.0,
    "lith2_K_ratio": 0.0,
    "range_width_m": 0.0,
    "range_east_w": 0.0,
    "range_asym": 0.0,
    "inflow_p_fan": [0.0, 0.0],
    "range_east_dstrike_deg": 0.0,
    "sy_hw": 0.0,
    "inflow_front_strike_deg": 0.0,
    "mfd_p_chan": 0.0,
    "A_trans": 0.0,
    "omega_crit": 0.0,
    "lith_log_blend": 0,
    "cliff_diff_enable": 0,
    "S_cliff": 1.55,
    "cliff_D_gamma": 0.25,
    "joint_amp": 0.0,
    "joint_angle_deg": 0.0,
    "joint_lambda_m": 0.0,
    "joint_seed": 0,
    "micro_rough_m": 0.0,
    "inflow_L_inf_m": 0.0,
    "range_convex_shoulder": 0,
}

ARMS = [
    {
        "arm_num": 1,
        "trial_index": 1,
        "arm_id": "T1-P1",
        "arm_role": "PRIMARY_BASELINE_S1_VIDEO",
        "seed_id": "s_1",
        "dt_yr": 250.0,
        "n_steps": 10000,
        "record_stride": 25,
        "expected_snaps": 401,
        "snap_npz_name": ARM01_SNAPS_NPZ_NAME,
        "pcg_iter_cap": 10000 * MAX_NEWTON_2D * MAX_CG_2D,
        "allow_steep_slope_nc": False,
        "overrides": {"record_stride": 25},
        "diff_keys_vs_baseline": ["record_stride"],
        "description": "Primary 2D-coupled Coast Range baseline (s_1, K_r=9.5e-6, K_s=2.85e-5, U=5e-4, D=0.025, 2.5 Myr) + 401 exact float64 snapshots for CP113-D.",
    },
    {
        "arm_num": 2,
        "trial_index": 2,
        "arm_id": "T1-P2",
        "arm_role": "PRIMARY_SEED_REPLICATE_S2",
        "seed_id": "s_2",
        "dt_yr": 250.0,
        "n_steps": 10000,
        "record_stride": 0,
        "expected_snaps": 0,
        "snap_npz_name": None,
        "pcg_iter_cap": 10000 * MAX_NEWTON_2D * MAX_CG_2D,
        "allow_steep_slope_nc": False,
        "overrides": {},
        "diff_keys_vs_baseline": [],
        "description": "Primary baseline seed replicate #2 (locked pink-noise seed s_2, record_stride=0).",
    },
    {
        "arm_num": 3,
        "trial_index": 3,
        "arm_id": "T1-P3",
        "arm_role": "PRIMARY_SEED_REPLICATE_S3",
        "seed_id": "s_3",
        "dt_yr": 250.0,
        "n_steps": 10000,
        "record_stride": 0,
        "expected_snaps": 0,
        "snap_npz_name": None,
        "pcg_iter_cap": 10000 * MAX_NEWTON_2D * MAX_CG_2D,
        "allow_steep_slope_nc": False,
        "overrides": {},
        "diff_keys_vs_baseline": [],
        "description": "Primary baseline seed replicate #3 (locked pink-noise seed s_3, record_stride=0).",
    },
    {
        "arm_num": 4,
        "trial_index": 4,
        "arm_id": "T1-P1-DT",
        "arm_role": "DT_HALF_CONVERGENCE_S1",
        "seed_id": "s_1",
        "dt_yr": 125.0,
        "n_steps": 20000,
        "record_stride": 0,
        "expected_snaps": 0,
        "snap_npz_name": None,
        "pcg_iter_cap": 20000 * MAX_NEWTON_2D * MAX_CG_2D,
        "allow_steep_slope_nc": False,
        "overrides": {"n_steps": 20000},
        "diff_keys_vs_baseline": ["n_steps"],
        "description": "Mandatory dt/2 timestep convergence test on s_1 (n_steps=20000, dt=125.0 yr).",
    },
    {
        "arm_num": 5,
        "trial_index": 5,
        "arm_id": "T1-KLO",
        "arm_role": "PRIOR_BRACKET_STIFF_KLO",
        "seed_id": "s_1",
        "dt_yr": 250.0,
        "n_steps": 10000,
        "record_stride": 0,
        "expected_snaps": 0,
        "snap_npz_name": None,
        "pcg_iter_cap": 10000 * MAX_NEWTON_2D * MAX_CG_2D,
        "allow_steep_slope_nc": False,
        "overrides": {"K_r": 6.5e-6, "K_s": 1.95e-5},
        "diff_keys_vs_baseline": ["K_r", "K_s"],
        "description": "One-shot stiff erodibility prior bracket (K_r=6.5e-6, K_s=1.95e-5, k_2D,eq ~ 190 m; zero tuning loop).",
    },
    {
        "arm_num": 6,
        "trial_index": 6,
        "arm_id": "T1-KHI",
        "arm_role": "PRIOR_BRACKET_SOFT_KHI",
        "seed_id": "s_1",
        "dt_yr": 250.0,
        "n_steps": 10000,
        "record_stride": 0,
        "expected_snaps": 0,
        "snap_npz_name": None,
        "pcg_iter_cap": 10000 * MAX_NEWTON_2D * MAX_CG_2D,
        "allow_steep_slope_nc": False,
        "overrides": {"K_r": 1.35e-5, "K_s": 4.05e-5},
        "diff_keys_vs_baseline": ["K_r", "K_s"],
        "description": "One-shot soft erodibility prior bracket (K_r=1.35e-5, K_s=4.05e-5, k_2D,eq ~ 91 m; zero tuning loop).",
    },
    {
        "arm_num": 7,
        "trial_index": 7,
        "arm_id": "T1-NC-U0",
        "arm_role": "NEGATIVE_CONTROL_ZERO_UPLIFT",
        "seed_id": "s_1",
        "dt_yr": 250.0,
        "n_steps": 10000,
        "record_stride": 0,
        "expected_snaps": 0,
        "snap_npz_name": None,
        "pcg_iter_cap": 10000 * MAX_NEWTON_2D * MAX_CG_2D,
        "allow_steep_slope_nc": False,
        "overrides": {"uniform_U": 0.0},
        "diff_keys_vs_baseline": ["uniform_U"],
        "description": "Negative control #1: zero uplift (uniform_U=0.0); must fail relief (<10 m) and slope match (W1>0.35).",
    },
    {
        "arm_num": 8,
        "trial_index": 8,
        "arm_id": "T1-NC-DLOW",
        "arm_role": "NEGATIVE_CONTROL_LOW_DIFFUSION",
        "seed_id": "s_1",
        "dt_yr": 250.0,
        "n_steps": 10000,
        "record_stride": 0,
        "expected_snaps": 0,
        "snap_npz_name": None,
        "pcg_iter_cap": 10000 * MAX_NEWTON_2D * MAX_CG_2D,
        "allow_steep_slope_nc": True,
        "overrides": {"D_hill": 0.002},
        "diff_keys_vs_baseline": ["D_hill"],
        "description": "Negative control #2: suppressed hillslope diffusion (D_hill=0.002 m^2/yr); must trigger over-dissection/steepening/grid-bias.",
    },
]

# Exact locked G1..G6 thresholds (Fix 3 & Fix 6 of CP113A_INDEPENDENT_SCIENTIFIC_CHALLENGE.md)
GATE_THRESHOLDS = {
    "G1_closure_rel_max": 1.0e-11,
    "G1_steep_cells_max_non_dlow": 39,
    "G1_max_H_lt_m_non_dlow": 25.0,
    "G1_eta_RH_tol_m": 1.0e-10,
    "G1_ring_err_max_m": 0.0,
    "G1_p1_snapshots_written": 401,
    "G1_p1_snap_parity_max_diff_m": 0.0,
    "G2_E_grid_iso_max": 1.45,
    "G2_flute_4_8_max": 2.00,
    "G2_beta_2d_min": 2.8,
    "G2_beta_2d_max": 4.6,
    "G3_dt_rel_drift_max": 0.10,
    "G3_W1_znorm_self_max": 0.03,
    "G3_W1_slope_self_max": 0.03,
    "G4_min_emergent_ge2_per_seed": 2,
    "G4_min_A_sub1_km2": 3.0,
    "G4_cv_max": 0.10,
    "G4_pairwise_rms_min_m": 30.0,
    "G5_R_sub1_min_m": 500.0,
    "G5_R_sub1_max_m": 920.0,
    "G5_p95_minus_p05_min_m": 380.0,
    "G5_p95_minus_p05_max_m": 720.0,
    "G5_W1_znorm_vs_M_BASIN_max": 0.10,
    "G5_W1_slope_vs_M_BASIN_max": 0.10,
    "G5_W1_znorm_vs_EC_AB_max": 0.14,
    "G5_W1_slope_vs_EC_AB_max": 0.09,
    "G5_s50_min": 0.36,
    "G5_s50_max": 0.56,
    "G5_s90_min": 0.54,
    "G5_s90_max": 0.82,
    "G5_n_gt_1p25_eq": 0,
    "G5_Dd_min": 1.65,
    "G5_Dd_max": 2.35,
    "G5_2edt_med_min_m": 230.0,
    "G5_2edt_med_max_m": 390.0,
    "G5_ksn_050_min_m": 85.0,
    "G5_ksn_050_max_m": 155.0,
    "G5_theta_min": 0.35,
    "G5_theta_max": 0.65,
    "G6_u0_relief_interior_lt_m": 10.0,
    "G6_u0_W1_slope_vs_M_BASIN_gt": 0.35,
    "G6_dlow_Dd_gt": 2.60,
    "G6_dlow_s90_gt": 0.85,
    "G6_dlow_W1_slope_vs_M_BASIN_gt": 0.14,
    "G6_dlow_E_grid_iso_gt": 1.45,
    "G6_dlow_n_4nb_gt_Sc_eff_gt": 39,
}

MECE_STATE_KEYS = ("G1", "G2", "G3", "G4", "G5", "G6", "bracket_spans_G5")
MECE_GATE_KEYS = ("G1", "G2", "G3", "G4", "G5", "G6")
MECE_BRANCHES = (
    "ABORT_NUMERICAL_OR_SNAPSHOT_INVALIDITY",
    "V1_COAST_RANGE_NEARFLAT_PASS",
    "V2_BRACKET_OFFSET_ONLY",
    "V3_FALSIFIED_OR_NUMERIC_FAIL",
)

# Dedicated separate 65-column CP113 Coast Range near-flat ledger schema
# (strictly bans rmse_*, f1_*, rmF1_*, channel_f1_* columns!)
LEDGER_CSV_COLS = [
    "trial_index", "checkpoint", "attempt", "protocol_id", "regime_id",
    "arm_num", "arm_id", "arm_role", "seed_id", "seed_sha256_prefix",
    "K_r", "K_s", "uniform_U", "D_hill", "duration_yr", "n_steps", "dt_yr", "record_stride",
    "rc", "diag_ok", "finite_ok", "max_abs_perimeter_ring_err_m",
    "max_abs_eta_minus_R_plus_H_m", "solid_pore_rel_closure_err",
    "total_diff_substeps", "pcg_iter_cap", "n_4nb_gt_Sc_eff", "max_H_final_m",
    "snapshots_written", "snap_terminal_eta_max_diff_m", "snap_terminal_H_max_diff_m", "snap_npz_sha256_prefix",
    "n_emergent_ge2", "emergent_union_area_km2", "A_sub1_km2", "R_sub1_m", "p95_minus_p05_m",
    "HI_emergent", "s50_emergent", "s90_emergent", "n_gt_1p25_emergent",
    "Dd_emergent_km_per_km2", "valley_2edt_med_emergent_m", "k_sn_050_emergent_m", "theta_emergent",
    "W1_znorm_vs_M_BASIN", "W1_slope_vs_M_BASIN",
    "W1_znorm_vs_EC_AB", "W1_slope_vs_EC_AB",
    "W1_znorm_vs_EC_A", "W1_slope_vs_EC_A",
    "W1_znorm_vs_EC_B", "W1_slope_vs_EC_B",
    "W1_znorm_vs_M_HOLD", "W1_slope_vs_M_HOLD",
    "relief_interior_m", "W1_slope_interior_vs_M_BASIN",
    "E_grid_iso", "flute_4_8_excess", "psd_beta_2d_200_1000",
    "arm_G1_pass", "arm_G5_pass", "call_wall_s", "suite_verdict", "suite_branch",
]
FAIL_COLS = ["trial_index", "arm_id", "stage", "reason", "detail"]
FORBIDDEN_KEY_RE = re.compile(r"(^|_)(rmse|f1|rmf1|channel_f1)(_|$)", re.IGNORECASE)


def build_arm_cfg(arm):
    cfg = dict(BASE_TRACK1_SIM_CONFIG)
    cfg.update(arm.get("overrides", {}))
    return cfg


class GuardError(RuntimeError):
    """Fail-closed readiness or execution refusal."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def default_pkg_dir():
    return Path(os.path.dirname(os.path.abspath(__file__)))


def default_repo_root():
    pkg = default_pkg_dir()
    root = pkg.parents[3]
    if (root / PKG_REL).resolve() != pkg.resolve():
        raise GuardError("package directory is not at the expected repo-relative location")
    return root


def check_denylist(rel_path):
    low = str(rel_path).lower()
    for bad in DENYLIST_SUBSTRINGS:
        if bad in low:
            raise GuardError("denylisted path component '%s' in %s" % (bad, rel_path))


def finite_or_none(x):
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def strict_json_load(path):
    def _bad_const(c):
        raise ValueError("non-finite JSON constant %s" % c)

    def _no_dups(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError("duplicate JSON key %s" % k)
            d[k] = v
        return d

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f, parse_constant=_bad_const, object_pairs_hook=_no_dups)


def dumps_strict(obj):
    return json.dumps(obj, indent=2, sort_keys=False, allow_nan=False, ensure_ascii=False) + "\n"


def verify_all_upstream_pins(repo_root, groups=None):
    """Verify all 343 unique upstream pinned files across 25 groups byte-for-byte
    (zero symlinks, zero denylist hits, exact bytes & SHA-256, exact predecessor dir file counts).
    Reads raw bytes only for hashing — NEVER loads solver .dylib or .npz arrays."""
    repo_root = Path(repo_root)
    seen_paths = set()
    total_bytes = 0
    per_group = {}
    target_groups = list(UPSTREAM_PIN_GROUPS.keys()) if groups is None else list(groups)
    for gname in target_groups:
        tbl = UPSTREAM_PIN_GROUPS[gname]
        g_out = {}
        for name, pin in tbl.items():
            rel = pin["path"]
            check_denylist(rel)
            if rel in seen_paths:
                raise GuardError("duplicate upstream pin path: %s" % rel)
            seen_paths.add(rel)
            p = repo_root / rel
            if p.is_symlink():
                raise GuardError("symlink forbidden in upstream pin: %s" % rel)
            if not p.is_file():
                raise GuardError("upstream pinned file missing: %s" % rel)
            sz = p.stat().st_size
            got = sha256_file(p)
            if got != pin["sha256"]:
                raise GuardError("sha256 mismatch for %s: got %s expected %s" % (rel, got, pin["sha256"]))
            if sz != pin["bytes"]:
                raise GuardError("size mismatch for %s: got %d expected %d" % (rel, sz, pin["bytes"]))
            total_bytes += sz
            g_out[name] = {"path": rel, "sha256": got, "bytes": sz}
        per_group[gname] = g_out

    if groups is None:
        if len(seen_paths) != EXPECTED_TOTAL_UPSTREAM_PINS:
            raise GuardError("expected %d unique upstream pins, got %d" % (
                EXPECTED_TOTAL_UPSTREAM_PINS, len(seen_paths)))
        for drel, exp_top, exp_res, exp_rsch in PREDECESSOR_DIR_CHECKS:
            dpath = repo_root / drel
            if not dpath.is_dir():
                raise GuardError("predecessor dir missing: %s" % drel)
            top_files = [p for p in dpath.iterdir() if p.is_file()]
            if len(top_files) != exp_top:
                raise GuardError("predecessor top-level count changed in %s: %d != %d" % (
                    drel, len(top_files), exp_top))
            res_dir = dpath / "results"
            if exp_res == 0:
                if res_dir.exists():
                    raise GuardError("immutable dir unexpectedly has results/: %s" % drel)
            else:
                if not res_dir.is_dir():
                    raise GuardError("predecessor results/ missing in %s" % drel)
                n_res = len(list(res_dir.iterdir()))
                if n_res != exp_res:
                    raise GuardError("predecessor results/ count changed in %s: %d != %d" % (
                        drel, n_res, exp_res))
            if exp_rsch is not None:
                rsch_dir = dpath / "research"
                if exp_rsch == 0:
                    if rsch_dir.exists():
                        raise GuardError("R2 dir unexpectedly has duplicated research/: %s" % drel)
                else:
                    if not rsch_dir.is_dir():
                        raise GuardError("research/ missing in %s" % drel)
                    n_rsch = len([p for p in rsch_dir.iterdir() if p.is_file()])
                    if n_rsch != exp_rsch:
                        raise GuardError("research/ count changed in %s: %d != %d" % (
                            drel, n_rsch, exp_rsch))

    return {
        "groups_verified": len(per_group),
        "total_unique_files": len(seen_paths),
        "total_bytes": total_bytes,
        "group_counts": {k: len(v) for k, v in per_group.items()},
        "pass": True,
    }


_UUID_RE = re.compile(rb"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_EMAIL_RE = re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def privacy_tokens():
    toks = [b"/" + b"Users" + b"/"]
    try:
        u = getpass.getuser()
        if u and len(u) >= 3:
            toks.append(u.encode())
    except Exception:
        pass
    home = str(Path.home())
    if len(home) > 1:
        toks.append(home.encode())
    return toks


def privacy_scan(paths):
    toks = privacy_tokens()
    hits = []
    for p in paths:
        p = Path(p)
        data = p.read_bytes()
        bad = False
        for t in toks:
            if t in data:
                bad = True
                break
        if not bad and p.suffix.lower() not in (".png", ".npz"):
            if _UUID_RE.search(data) or _EMAIL_RE.search(data):
                bad = True
        if bad:
            hits.append(p.name)
    return hits


# ---------------------------------------------------------------------------
# ctypes ABI (LP64 728 B SimConfig & 104 B SimDiagnostics) & C++ source audit
# ---------------------------------------------------------------------------
_I, _D = ctypes.c_int32, ctypes.c_double
SIMCONFIG_FIELDS = [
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
SIMDIAG_FIELDS = [
    ("max_step_rel_mass_residual", _D), ("cumulative_rel_mass_residual", _D),
    ("total_tectonic_solid_m3", _D), ("total_sed_in_solid_m3", _D), ("total_rock_eroded_m3", _D),
    ("total_fines_lost_m3", _D), ("total_fluvial_out_m3", _D), ("total_hill_out_m3", _D),
    ("max_slope_final", _D), ("mean_H_final", _D), ("max_H_final", _D),
    ("snapshots_written", _I), ("total_diff_substeps", _I), ("ok", _I),
]


class SimConfig(ctypes.Structure):
    _fields_ = SIMCONFIG_FIELDS


class SimDiagnostics(ctypes.Structure):
    _fields_ = SIMDIAG_FIELDS


def parse_cpp_struct(cpp_text, name):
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


def c_layout(fields):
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


def abi_check(repo_root):
    cpp_pin = UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]
    p = Path(repo_root) / cpp_pin["path"]
    if not p.is_file() or sha256_file(p) != cpp_pin["sha256"]:
        raise GuardError("space_lem.cpp missing or sha256 mismatch")
    txt = p.read_text(encoding="utf-8")
    res = {"static_asserts_in_cpp": len(re.findall(r"static_assert", txt))}
    for sname, cls, flist in (
        ("SimConfig", SimConfig, SIMCONFIG_FIELDS),
        ("SimDiagnostics", SimDiagnostics, SIMDIAG_FIELDS),
    ):
        cf = parse_cpp_struct(txt, sname)
        py = []
        for fname, ft in flist:
            if hasattr(ft, "_length_"):
                base = "int32_t" if ft._type_ is _I else "double"
                py.append((fname, base, ft._length_))
            else:
                py.append((fname, "int32_t" if ft is _I else "double", 1))
        offs, size = c_layout(cf)
        py_offs = [getattr(cls, f[0]).offset for f in flist]
        res[sname] = {
            "n_fields_cpp": len(cf),
            "n_fields_ctypes": len(py),
            "names_types_order_match": cf == py,
            "cpp_layout_size": size,
            "ctypes_sizeof": ctypes.sizeof(cls),
            "offsets_match": offs == py_offs,
        }
        res[sname]["pass"] = bool(
            res[sname]["names_types_order_match"]
            and size == ctypes.sizeof(cls)
            and res[sname]["offsets_match"]
        )
    sig = re.search(r"int32_t\s+run_space_lem\s*\((.*?)\)\s*\{", txt, re.S).group(1)
    params = [re.sub(r"\s+", " ", q.strip()) for q in sig.split(",")]
    exp = [
        "const SimConfig* cfg_ptr", "const double* unit_noise", "const double* init_R_override",
        "const double* init_H_override", "double* out_eta", "double* out_R", "double* out_H",
        "double* out_Q", "double* out_Qs", "double* out_snap_eta", "double* out_snap_H",
        "int32_t max_snaps", "SimDiagnostics* diag_out",
    ]
    res["run_space_lem_signature_match"] = (params == exp)
    res["pass"] = bool(
        res["SimConfig"]["pass"]
        and res["SimDiagnostics"]["pass"]
        and res["run_space_lem_signature_match"]
    )
    return res


def verify_cpp_track1_equations(cpp_path):
    """Verify exact mech_id=5 uniform uplift, lith_mode=0 uniform rock, explicit runoff_r/m_exp
    handling, cliff_diff_enable=0 uniform Roering diffusion, record_stride snapshot capture,
    solid+pore mass closure, and (out_eta, out_R, out_H) export on unmodified space_lem.cpp."""
    cpp_pin = UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]
    p = Path(cpp_path)
    if p.is_dir():
        p = p / cpp_pin["path"]
    if not p.is_file():
        raise GuardError("space_lem.cpp missing: %s" % p)
    got_sha = sha256_file(p)
    if got_sha != cpp_pin["sha256"]:
        raise GuardError("space_lem.cpp sha256 mismatch: %s" % got_sha)
    lines = p.read_text(encoding="utf-8").splitlines()

    def _ln(i):
        return lines[i - 1].strip() if 1 <= i <= len(lines) else ""

    checks = {
        # mech_id == 5 uniform uplift (L417-L422, L747-L750)
        "L417_if_mech_5": _ln(417) == "if (cfg.mech_id == 5) {",
        "L418_mech5_val": _ln(418) == "const double val = cfg.uniform_U * cfg.duration_yr;",
        "L420_mech5_dirichlet_zero": _ln(420) == "ws.tect_lin_rate[idx] = (cfg.bc_mode == 0 && ws.is_outlet[idx]) ? 0.0 : val;",
        "L747_fast_mech_5": _ln(747) == "if (cfg.mech_id == 3 || cfg.mech_id == 5 || cfg.mech_id == 6) {",
        "L749_w_curr_frac": _ln(749) == "ws.w_curr[idx] = frac * ws.tect_lin_rate[idx];",
        # lith_mode == 0 uniform rock (L664-L669, L695-L700)
        "L664_precomp_lith0": _ln(664) == "if (cfg.lith_mode <= 0) {",
        "L665_precomp_lith0_hf_zero": _ln(665) == "std::fill(ws.hard_frac.begin(), ws.hard_frac.begin() + N, 0.0);",
        "L667_precomp_lith0_Kr": _ln(667) == "ws.K_r_arr[idx] = cfg.K_r * ws.joint_mult[idx];",
        "L695_update_lith0": _ln(695) == "if (cfg.lith_mode <= 0) {",
        "L696_update_lith0_hf_zero": _ln(696) == "std::fill(ws.hard_frac.begin(), ws.hard_frac.begin() + N, 0.0);",
        "L698_update_lith0_Kr": _ln(698) == "ws.K_r_arr[idx] = cfg.K_r * ws.joint_mult[idx];",
        # SPACE 1.0 IMFD runoff_r, m_exp, mfd_p, solve_shobe_H_ode (L40, L1342-L1346, L1487, L1564-1565, L1627)
        "L40_solve_shobe_H_ode_fn": _ln(40) == "inline double solve_shobe_H_ode(double H0, double a, double b, double H_star, double dt) {",
        "L1342_runoff_r_clamp": _ln(1342) == "const double r_runoff = std::max(1e-12, cfg.runoff_r);",
        "L1343_m_exp": _ln(1343) == "const double m_exp = cfg.m_exp;",
        "L1344_m_is_half": _ln(1344) == "const bool m_is_half = (std::abs(m_exp - 0.5) < 1e-12);",
        "L1345_p_mfd": _ln(1345) == "const double p_mfd = std::clamp(cfg.mfd_p, 0.5, 25.0);",
        "L1487_f_trap": _ln(1487) == "ws.f_trap[idx] = (V_set > 0.0) ? ((V_set * dA) / (Qc + V_set * dA)) : 0.0;",
        "L1564_K_net_rock": _ln(1564) == "const double K_net = Kr_eff * th * (1.0 - f_t * one_m_Ff * inv_one_m_phi)",
        "L1565_K_net_sed": _ln(1565) == "+ cfg.K_s * (1.0 - th) * (1.0 - f_t) * inv_one_m_phi;",
        "L1627_call_solve_shobe_H_ode": _ln(1627) == "H_next = solve_shobe_H_ode(ws.H[c], a, b, H_star, dt);",
        # Hillslope diffusion uniform Roering (L1788-1789, L1818-1819, L1871, L1874, L1890, L1999)
        "L1788_xface_D_ab": _ln(1788) == "const double D_ab = use_cliff_diff ? (0.5 * (ws.cell_D0[a] + ws.cell_D0[b])) : D0;",
        "L1789_xface_Sc_ab": _ln(1789) == "const double Sc_ab = use_cliff_diff ? (0.5 * (ws.cell_Sc[a] + ws.cell_Sc[b])) : Sc;",
        "L1818_yface_D_ab": _ln(1818) == "const double D_ab = use_cliff_diff ? (0.5 * (ws.cell_D0[a] + ws.cell_D0[b])) : D0;",
        "L1819_yface_Sc_ab": _ln(1819) == "const double Sc_ab = use_cliff_diff ? (0.5 * (ws.cell_Sc[a] + ws.cell_Sc[b])) : Sc;",
        "L1871_is_linear": _ln(1871) == "const bool is_linear = (cfg.S_crit >= 1e4);",
        "L1874_use_cliff_diff": _ln(1874) == "const bool use_cliff_diff = (cfg.cliff_diff_enable != 0 && !is_linear);",
        "L1890_max_newton_12": _ln(1890) == "const int max_newton = is_linear ? 1 : (ny == 1 ? 15 : 12);",
        "L1999_max_cg_80": _ln(1999) == "const int max_cg = (ny <= 5) ? 200 : 80;",
        # IC overrides, snapshot recording, solid+pore conservation & output copy
        "L2117_init_R_override": _ln(2117) == "if (init_R_override) {",
        "L2118_memcpy_R0": _ln(2118) == "std::memcpy(ws.R.data(), init_R_override, sizeof(double) * N);",
        "L2157_init_H_override": _ln(2157) == "if (init_H_override) {",
        "L2160_H0_default": _ln(2160) == "const double H0 = std::max(0.0, cfg.H0);",
        "L2177_compute_solid_mass": _ln(2177) == "auto compute_solid_mass = [&]() -> double {",
        "L2180_solid_pore_formula": _ln(2180) == "m += ((ws.R[idx] - cfg.z0) + one_m_phi * ws.H[idx]) * dA;",
        "L2192_write_snapshot_fn": _ln(2192) == "auto write_snapshot = [&]() {",
        "L2193_snap_guard": _ln(2193) == "if (cfg.record_stride <= 0 || !out_snap_eta || diag.snapshots_written >= max_snaps) return;",
        "L2194_snap_offset": _ln(2194) == "const size_t off = static_cast<size_t>(diag.snapshots_written) * static_cast<size_t>(N);",
        "L2195_snap_eta_copy": _ln(2195) == "std::memcpy(out_snap_eta + off, ws.eta.data(), sizeof(double) * N);",
        "L2197_snap_H_copy": _ln(2197) == "std::memcpy(out_snap_H + off, ws.H.data(), sizeof(double) * N);",
        "L2199_snap_inc": _ln(2199) == "diag.snapshots_written++;",
        "L2202_snap_step0": _ln(2202) == "write_snapshot();",
        "L2206_dt_formula": _ln(2206) == "const double dt = (cfg.n_steps > 0) ? (cfg.duration_yr / static_cast<double>(cfg.n_steps)) : 0.0;",
        "L2235_imfd_dispatch": _ln(2235) == "step_fluvial_imfd_space(cfg, dt, ws, step_rock_eroded_m3, step_fines_lost_m3, step_fluvial_out_m3);",
        "L2247_diffusion_dispatch": _ln(2247) == "step_hillslope_diffusion(cfg, dt, ws, step_hill_out_m3, step_diff_flux_m3, diff_iters);",
        "L2271_snap_stride_cond": _ln(2271) == "if (cfg.record_stride > 0 && (step % cfg.record_stride == 0 || step == cfg.n_steps)) {",
        "L2272_snap_loop_write": _ln(2272) == "write_snapshot();",
        "L2282_cum_rel_mass_res": _ln(2282) == "diag.cumulative_rel_mass_residual = std::abs(dM_tot_obs - dM_tot_exp) / tot_denom;",
        "L2305_copy_out_eta": _ln(2305) == "std::memcpy(out_eta, ws.eta.data(), sizeof(double) * N);",
        "L2306_copy_out_R": _ln(2306) == "if (out_R) std::memcpy(out_R, ws.R.data(), sizeof(double) * N);",
        "L2307_copy_out_H": _ln(2307) == "if (out_H) std::memcpy(out_H, ws.H.data(), sizeof(double) * N);",
    }
    checks["n_checks"] = len(checks)
    checks["pass"] = all(v for k, v in checks.items() if k != "n_checks")
    return checks


def validate_arm_cfg_against_cpp(v, arm):
    issues = []
    if set(v.keys()) != set(f[0] for f in SIMCONFIG_FIELDS):
        issues.append("SimConfig field key set mismatch (must be exact 90 fields)")
    if int(v["nx"]) != NX or int(v["ny"]) != NY or float(v["dx"]) != DX or float(v["dy"]) != DY:
        issues.append("grid mismatch")
    if float(v["duration_yr"]) != DURATION_YR:
        issues.append("duration_yr != 2.5e6")
    if int(v["n_steps"]) != int(arm["n_steps"]):
        issues.append("n_steps mismatch")
    if abs(float(v["duration_yr"]) / float(v["n_steps"]) - float(arm["dt_yr"])) > 1e-12:
        issues.append("dt_yr mismatch")
    if int(v["record_stride"]) != int(arm["record_stride"]):
        issues.append("record_stride mismatch")
    if float(v["runoff_r"]) != 1.0:
        issues.append("CRITICAL: runoff_r MUST be explicitly 1.0")
    if float(v["m_exp"]) != 0.5:
        issues.append("CRITICAL: m_exp MUST be explicitly 0.5")
    if int(v["mech_id"]) != 5:
        issues.append("mech_id must be 5 (uniform uplift)")
    if int(v["lith_mode"]) != 0 or float(v["lith_K_ratio"]) != 1.0:
        issues.append("lith_mode must be 0 and lith_K_ratio must be 1.0")
    if int(v["cliff_diff_enable"]) != 0 or float(v["S_cliff"]) != 1.55 or float(v["cliff_D_gamma"]) != 0.25:
        issues.append("cliff_diff fields mismatch")
    if int(v["outlet_mask"]) != 15 or int(v["bc_mode"]) != 0:
        issues.append("BC mismatch (requires outlet_mask=15, bc_mode=0)")
    if int(v["routing_mode"]) != 2 or float(v["mfd_p"]) != 2.0 or int(v["space_gs_iters"]) != 6:
        issues.append("routing mismatch")
    if float(v["V_settle"]) != 0.5 or float(v["H_star"]) != 0.5 or float(v["phi"]) != 0.30 or float(v["F_f"]) != 0.20:
        issues.append("SPACE sediment params mismatch")
    if float(v["A_crit"]) != 0.0 or float(v["omega_crit"]) != 0.0:
        issues.append("A_crit/omega_crit must be 0.0")
    if float(v["S_crit"]) != 1.25 or float(v["alpha_crit"]) != 0.92 or int(v["diff_2d_iso"]) != 1:
        issues.append("hillslope S_crit/alpha_crit/diff_2d_iso mismatch")
    if any(float(v[k]) != 0.0 for k in ("z0", "sx", "sy", "H0", "noise_rms", "joint_amp", "micro_rough_m", "inflow_L_inf_m", "sy_hw")):
        issues.append("zero-locked IC/inactive scalar nonzero")
    if int(v["n_inflows"]) != 0:
        issues.append("n_inflows must be 0")
    if abs(float(v["K_s"]) - 3.0 * float(v["K_r"])) > 1e-18:
        issues.append("K_s must equal 3.0 * K_r")
    diffs = sorted(k for k in BASE_TRACK1_SIM_CONFIG if v[k] != BASE_TRACK1_SIM_CONFIG[k])
    if diffs != sorted(arm["diff_keys_vs_baseline"]):
        issues.append("diff_keys_vs_baseline mismatch: %r != %r" % (diffs, arm["diff_keys_vs_baseline"]))
    return issues


def compute_w_cum(cfgv, frac=1.0):
    """Exact double-precision mirror of space_lem.cpp L414-L420, L747-L750 for mech_id == 5."""
    nx, ny = int(cfgv["nx"]), int(cfgv["ny"])
    mech_id = int(cfgv["mech_id"])
    w_cum = np.zeros((ny, nx), dtype=np.float64)
    if frac <= 0.0 or mech_id == 0:
        return w_cum
    if mech_id != 5:
        raise GuardError("compute_w_cum expects mech_id == 5, got %d" % mech_id)
    om = int(cfgv["outlet_mask"])
    bc_mode = int(cfgv["bc_mode"])
    is_out = np.zeros((ny, nx), dtype=bool)
    if om & 1:
        is_out[:, 0] = True
    if om & 2:
        is_out[:, nx - 1] = True
    if om & 4:
        is_out[0, :] = True
    if om & 8:
        is_out[ny - 1, :] = True
    val = float(cfgv["uniform_U"]) * float(cfgv["duration_yr"])
    lin = np.full((ny, nx), val, dtype=np.float64)
    if bc_mode == 0:
        lin = np.where(is_out, 0.0, lin)
    return np.ascontiguousarray(frac * lin, dtype=np.float64)


def compute_uniform_lithology(R, cfgv):
    """Exact double-precision mirror of space_lem.cpp L664-L669, L695-L700 for lith_mode == 0."""
    R = np.asarray(R, dtype=np.float64)
    if int(cfgv["lith_mode"]) != 0:
        raise GuardError("Revised Track 1 strictly requires lith_mode == 0")
    return {
        "hard_frac": np.zeros(R.shape, dtype=np.float64),
        "K_r_arr": np.full(R.shape, float(cfgv["K_r"]), dtype=np.float64),
    }


def generate_pink_noise_ic(seed_id, nx=NX, ny=NY, dx=DX):
    """Exact deterministic SHA-256-seeded 2D isotropic pink-noise microrelief generator (ZERO DEM input):
      - PCG64 seeded with uint32(SHA256('PROTOCOL_FLAT_STRATA_V1|SEED_k')[:8])
      - 2D FFT bandpass lambda in [250, 1500] m (1,220 active modes on 200x200), amplitude ~ 1/k
      - Smooth 100 m (4-cell) cosine taper into exact perimeter R_ring = 0.0 m
      - Taper-weighted interior zero-mean + exact interior std = 0.750000000000 m."""
    if seed_id not in SEED_DEFS:
        raise GuardError("unknown seed_id: %r" % (seed_id,))
    sdef = SEED_DEFS[seed_id]
    tag = sdef["tag"]
    seed_u32 = int(hashlib.sha256(tag.encode("utf-8")).hexdigest()[:8], 16)
    if seed_u32 != int(sdef["seed_uint32"]):
        raise GuardError("cryptographic seed mismatch for %s" % seed_id)

    rng = np.random.default_rng(np.random.PCG64(seed_u32))
    white = rng.standard_normal((ny, nx))
    F = np.fft.fft2(white)
    fx = np.fft.fftfreq(nx, d=dx)[None, :]
    fy = np.fft.fftfreq(ny, d=dx)[:, None]
    fr = np.hypot(fx, fy)
    kmin = 1.0 / PINK_IC_LAMBDA_MAX_M
    kmax = 1.0 / PINK_IC_LAMBDA_MIN_M
    mask = (fr >= kmin) & (fr <= kmax)
    n_modes = int(np.sum(mask))
    if n_modes != PINK_IC_EXPECTED_MODES:
        raise GuardError("Expected %d pink FFT modes, got %d" % (PINK_IC_EXPECTED_MODES, n_modes))
    F_filt = np.zeros_like(F)
    F_filt[mask] = F[mask] / fr[mask]
    z0 = np.fft.ifft2(F_filt).real

    jj, ii = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    d_edge = np.minimum(np.minimum(ii, nx - 1 - ii), np.minimum(jj, ny - 1 - jj)) * dx
    w = np.where(d_edge < PINK_IC_TAPER_M, 0.5 * (1.0 - np.cos(math.pi * d_edge / PINK_IC_TAPER_M)), 1.0)
    c_w = float(np.sum((z0 * w)[1:-1, 1:-1]) / np.sum(w[1:-1, 1:-1]))
    z = (z0 - c_w) * w
    std_raw = float(np.std(z[1:-1, 1:-1]))
    z = z * (PINK_IC_TARGET_STD_M / std_raw)
    z[0, :] = 0.0
    z[-1, :] = 0.0
    z[:, 0] = 0.0
    z[:, -1] = 0.0
    z = np.ascontiguousarray(z, dtype=np.float64)

    intr = z[1:-1, 1:-1]
    gy, gx = np.gradient(z, dx)
    grad_med = float(np.median(np.hypot(gx, gy)[1:-1, 1:-1]))
    h_i, w_i = intr.shape
    P = np.abs(np.fft.fft2((intr - float(np.mean(intr))) * np.outer(np.hanning(h_i), np.hanning(w_i)))) ** 2
    fx2 = np.fft.fftfreq(w_i, d=dx)[None, :]
    fy2 = np.fft.fftfreq(h_i, d=dx)[:, None]
    fr2 = np.hypot(fx2, fy2)
    b2 = (fr2 >= kmin) & (fr2 <= kmax)
    ang = np.degrees(np.arctan2(fy2, fx2)) % 180.0
    d90 = np.abs(((ang + 45.0) % 90.0) - 45.0)
    gb2 = b2 & (d90 <= 15.0)
    iso_band = float((np.sum(P[gb2]) / np.sum(P[b2])) / (float(np.sum(gb2)) / float(np.sum(b2))))

    meta = {
        "seed_id": seed_id,
        "tag": tag,
        "seed_uint32": seed_u32,
        "seed_uint32_hex": "0x%08x" % seed_u32,
        "n_fft_modes": n_modes,
        "sha256": sha256_bytes(z.tobytes()),
        "mean_int_m": float(np.mean(intr)),
        "std_int_m": float(np.std(intr)),
        "min_m": float(np.min(z)),
        "max_m": float(np.max(z)),
        "initial_relief_m": float(np.max(intr) - np.min(intr)),
        "grad_med": grad_med,
        "iso_band": iso_band,
        "max_abs_ring_m": float(max(
            np.max(np.abs(z[0, :])), np.max(np.abs(z[-1, :])),
            np.max(np.abs(z[:, 0])), np.max(np.abs(z[:, -1])),
        )),
    }
    return z, meta


def assert_firewall_zero_dem_ic(R0, seed_id):
    """Anti-mixing Firewall F1: verify exact bit-level equality of IC to locked deterministic
    pink-noise microrelief (guaranteeing ZERO B0 / real DEM leakage into init_R_override!)."""
    z_exp, meta = generate_pink_noise_ic(seed_id)
    R0 = np.asarray(R0, dtype=np.float64)
    if R0.shape != (NY, NX):
        raise GuardError("Firewall F1: IC shape mismatch")
    if not np.array_equal(R0, z_exp):
        raise GuardError("Firewall F1: R0 does not match locked deterministic pink-noise IC %s" % seed_id)
    if meta["sha256"] != SEED_DEFS[seed_id]["verified_sha256"]:
        raise GuardError("Firewall F1: pink-noise SHA-256 mismatch for %s" % seed_id)
    if not (PINK_IC_ISO_RANGE[0] <= meta["iso_band"] <= PINK_IC_ISO_RANGE[1]):
        raise GuardError("Firewall F1: pink-noise IC isotropy out of range")
    return meta


def _fill_cfg(v):
    cfg = SimConfig()
    for name, ft in SIMCONFIG_FIELDS:
        val = v[name]
        if hasattr(ft, "_length_"):
            arr = getattr(cfg, name)
            for k in range(ft._length_):
                arr[k] = val[k]
        else:
            setattr(cfg, name, val)
    return cfg


def _solver_child_main(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, snap_out_path_str):
    """Fresh spawned child executing strictly ONE E0_LOCKED run_space_lem call.
    SOLE ctypes.CDLL site in the entire package.
    When record_stride > 0 (Arm 1 T1-P1), captures 401 exact float64 snapshots and writes
    them atomically directly to snap_out_path_str on disk (NEVER pushing 256 MB over Pipe!)."""
    msg = {}
    try:
        t0 = time.perf_counter()
        if sha256_file(lib_abs) != lib_sha:
            raise GuardError("dylib sha256 mismatch in child")
        lib = ctypes.CDLL(lib_abs)
        fn = lib.run_space_lem
        dp = ctypes.POINTER(ctypes.c_double)
        fn.argtypes = [ctypes.POINTER(SimConfig)] + [dp] * 10 + [ctypes.c_int32, ctypes.POINTER(SimDiagnostics)]
        fn.restype = ctypes.c_int32
        cfg = _fill_cfg(cfg_values)
        ny = int(cfg_values["ny"])
        nx = int(cfg_values["nx"])
        N = ny * nx
        R0c = np.ascontiguousarray(R0, dtype=np.float64).ravel()
        if R0c.size != N:
            raise GuardError("R0 override size mismatch")
        out_eta = np.empty(N, dtype=np.float64)
        out_R = np.empty(N, dtype=np.float64)
        out_H = np.empty(N, dtype=np.float64)
        diag = SimDiagnostics()
        null = dp()

        stride = int(cfg_values["record_stride"])
        n_steps = int(cfg_values["n_steps"])
        expected_snaps = (1 + n_steps // stride) if stride > 0 else 0
        if expected_snaps > 0:
            if not snap_out_path_str:
                raise GuardError("snap_out_path_str required when record_stride > 0")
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
            out_R_2d = out_R.reshape(ny, nx)
            out_H_2d = out_H.reshape(ny, nx)
            R0_2d = R0c.reshape(ny, nx)

            step0_eta_diff = float(np.max(np.abs(snap_eta_3d[0] - R0_2d)))
            step0_H_diff = float(np.max(np.abs(snap_H_3d[0])))
            term_eta_diff = float(np.max(np.abs(snap_eta_3d[-1] - out_eta_2d)))
            term_H_diff = float(np.max(np.abs(snap_H_3d[-1] - out_H_2d)))
            steps_arr = np.arange(0, n_steps + 1, stride, dtype=np.int32)
            dt_yr = float(cfg_values["duration_yr"]) / float(n_steps)
            times_yr = steps_arr.astype(np.float64) * dt_yr

            snap_path = Path(snap_out_path_str)
            tmp_path = snap_path.with_name(snap_path.stem + ".tmp.npz")
            np.savez_compressed(
                tmp_path,
                steps=steps_arr,
                times_yr=times_yr,
                snap_eta=snap_eta_3d,
                snap_H=snap_H_3d,
                eta_final_f64=out_eta_2d,
                R_final_f64=out_R_2d,
                H_final_f64=out_H_2d,
            )
            os.chmod(tmp_path, 0o644)
            os.replace(tmp_path, snap_path)
            snap_info = {
                "snap_count": n_written,
                "expected_snaps": expected_snaps,
                "snap_npz_name": snap_path.name,
                "snap_npz_sha256": sha256_file(snap_path),
                "snap_npz_bytes": int(snap_path.stat().st_size),
                "snap_step0_eta_max_diff_m": step0_eta_diff,
                "snap_step0_H_max_diff_m": step0_H_diff,
                "snap_terminal_eta_max_diff_m": term_eta_diff,
                "snap_terminal_H_max_diff_m": term_H_diff,
            }

        msg = {
            "rc": int(rc),
            "diag": {
                f[0]: (int(getattr(diag, f[0])) if f[1] is _I else finite_or_none(getattr(diag, f[0])))
                for f in SIMDIAG_FIELDS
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


def run_solver_in_child(repo_root, cfg_values, R0, timeout_s, snap_out_path=None, target=None):
    """Spawn a fresh Python interpreter, run exactly one solver call, enforce hard wall cap,
    and normalize msg['ok'] cleanly across timeout/error/rc/diag.ok/arrays/snap_info."""
    ctx = multiprocessing.get_context("spawn")
    rconn, wconn = ctx.Pipe(duplex=False)
    e0_pin = UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_dylib"]
    lib_abs = str(Path(repo_root) / e0_pin["path"])
    tgt = target if target is not None else _solver_child_main
    snap_str = str(snap_out_path) if snap_out_path is not None else None
    p = ctx.Process(
        target=tgt,
        args=(wconn, lib_abs, e0_pin["sha256"], str(repo_root), cfg_values, R0, snap_str),
    )
    t0 = time.perf_counter()
    p.start()
    wconn.close()
    msg = None
    if rconn.poll(timeout_s):
        try:
            msg = rconn.recv()
        except EOFError:
            msg = {"error": "child exited without result"}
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
        msg = {"error": "child returned non-dict payload"}
    msg["timeout"] = False
    msg["child_wall_s"] = wall
    msg["exitcode"] = p.exitcode
    diag_d = msg.get("diag") if isinstance(msg.get("diag"), dict) else None
    stride = int(cfg_values.get("record_stride", 0))
    exp_snaps = (1 + int(cfg_values["n_steps"]) // stride) if stride > 0 else 0
    sinfo = msg.get("snap_info")
    snap_ok = True if exp_snaps == 0 else (
        isinstance(sinfo, dict)
        and sinfo.get("snap_count") == exp_snaps
        and bool(HEX64.match(str(sinfo.get("snap_npz_sha256") or "")))
    )
    msg["ok"] = bool(
        not msg.get("timeout")
        and msg.get("error") is None
        and msg.get("rc") == 0
        and diag_d is not None
        and diag_d.get("ok") == 1
        and msg.get("eta") is not None
        and msg.get("R") is not None
        and msg.get("H") is not None
        and snap_ok
    )
    return msg


def _unpack_solver_arrays_2d(res, ny=NY, nx=NX, expected_snaps=0, expected_snap_path=None):
    """Validate & unpack flat 1D (40000,) or 2D (200, 200) solver outputs + snapshot parity contract."""
    if not isinstance(res, dict):
        return False, None, "non_dict_solver_response"
    if res.get("timeout"):
        return False, None, "timeout:%s" % (res.get("error") or "per_call_wall_cap")
    if res.get("error") is not None:
        return False, None, "child_error:%s" % res.get("error")
    rc = res.get("rc")
    if rc != 0:
        return False, None, "nonzero_rc:%r" % (rc,)
    diag = res.get("diag")
    if not isinstance(diag, dict) or diag.get("ok") != 1:
        return False, None, "diag_not_ok:%r" % (diag.get("ok") if isinstance(diag, dict) else None,)
    if res.get("ok") is False:
        return False, None, "solver_ok_false"
    if "ok" in res and res.get("ok") is not True:
        return False, None, "solver_ok_not_true:%r" % (res.get("ok"),)
    expected_n = int(ny) * int(nx)
    out = []
    for k in ("eta", "R", "H"):
        raw = res.get(k)
        if raw is None:
            return False, None, "missing_array:%s" % k
        arr = np.asarray(raw, dtype=np.float64)
        if arr.size != expected_n or arr.shape not in ((expected_n,), (int(ny), int(nx))):
            return False, None, "bad_shape_%s:%r" % (k, arr.shape)
        arr2d = np.ascontiguousarray(arr.reshape((int(ny), int(nx))), dtype=np.float64)
        if not np.all(np.isfinite(arr2d)):
            return False, None, "non_finite_%s" % k
        out.append(arr2d)
    if expected_snaps > 0:
        sinfo = res.get("snap_info")
        if not isinstance(sinfo, dict) or sinfo.get("snap_count") != int(expected_snaps):
            return False, None, "bad_snap_info"
        if expected_snap_path is not None:
            sp = Path(expected_snap_path)
            if not sp.is_file() or sha256_file(sp) != sinfo.get("snap_npz_sha256"):
                return False, None, "snap_npz_missing_or_sha_mismatch"
    return True, (out[0], out[1], out[2]), None


class SolverBudget(object):
    def __init__(self, max_calls):
        self.max_calls = int(max_calls)
        self.used = 0

    def consume(self):
        if self.used >= self.max_calls:
            raise GuardError("solver call cap exceeded (%d)" % self.max_calls)
        self.used += 1


# ---------------------------------------------------------------------------
# Exact D8 routing, emergent closed catchments, 1D W_1 & spectral operators
# (Identical frozen operators used on both real DEM & simulated grids!)
# ---------------------------------------------------------------------------
SQRT2 = math.sqrt(2.0)
D8_DIRS = (
    (0, 1, 1.0), (-1, 1, SQRT2), (-1, 0, 1.0), (-1, -1, SQRT2),
    (0, -1, 1.0), (1, -1, SQRT2), (1, 0, 1.0), (1, 1, SQRT2),
)
PF_EPS = 1.0e-5


def priority_flood_eps(z, eps=PF_EPS):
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


def d8_topology(z, dx=DX):
    """Barnes Priority-Flood + D8 flow routing + along-D8-receiver slope S_d8 on raw z."""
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
    pits = int(np.sum(~valid))
    rf = recv.ravel()
    zff = zf.ravel()
    act = np.flatnonzero(rf >= 0)
    downhill_ok = bool(np.all(zff[rf[act]] < zff[act]))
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
    return {
        "zf": zf, "recv": recv, "L": L, "A_m2": A, "S_d8": S_d8,
        "order": order, "pits": pits, "downhill_ok": downhill_ok,
    }


def upstream_mask_from_pours(recv, pour_rcs):
    """Exact D8 upstream catchment mask for one or more (row, col) pour points."""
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


def w1_distance_1d(u, v):
    """Exact clean-room 1D empirical Wasserstein-1 distance integral |F_u(x) - F_v(x)| dx.
    Bit-equivalent to scipy.stats.wasserstein_distance(u, v)."""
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


def compute_catchment_morphometrics(z, topo, mask, per_basin_masks, dx=DX):
    """Frozen morphometric operator applied IDENTICALLY to real Elder Creek catchments and
    simulated emergent closed catchments M_EMERGENT_GE2."""
    from scipy import ndimage
    z = np.asarray(z, dtype=np.float64)
    mask = np.asarray(mask, dtype=bool)
    n_cells = int(np.sum(mask))
    if n_cells == 0:
        return {
            "n_cells": 0, "area_km2": 0.0, "z_min_m": None, "z_max_m": None,
            "relief_m": 0.0, "p95_minus_p05_m": None, "HI": None,
            "s50": None, "s90": None, "n_gt_1p25": 0,
            "Dd_km_per_km2": None, "valley_2edt_med_m": None,
            "k_sn_050_m": None, "theta": None,
        }, np.array([], dtype=np.float64), np.array([], dtype=np.float64)

    gy, gx = np.gradient(z, dx)
    cgrad = np.hypot(gx, gy)
    vals_z = z[mask]
    zmin = float(np.min(vals_z))
    zmax = float(np.max(vals_z))
    relief = zmax - zmin
    p95_p05 = float(np.percentile(vals_z, 95.0) - np.percentile(vals_z, 5.0))

    zn_parts = []
    for bm in per_basin_masks:
        zv = z[bm]
        if zv.size == 0:
            continue
        z_lo = float(np.min(zv))
        r_b = float(np.max(zv)) - z_lo
        if r_b > 1e-12:
            zn_parts.append((zv - z_lo) / r_b)
        else:
            zn_parts.append(np.zeros_like(zv))
    zn_pooled = np.concatenate(zn_parts) if zn_parts else np.array([], dtype=np.float64)
    hi = float(np.mean(zn_pooled)) if zn_pooled.size > 0 else None

    slp = cgrad[mask]
    s50 = float(np.median(slp))
    s90 = float(np.percentile(slp, 90.0))
    n_gt_1p25 = int(np.sum(slp > 1.25))

    area_km2 = float(n_cells) * dx * dx / 1.0e6
    A_m2 = topo["A_m2"]
    L_m = topo["L"]
    S_d8 = topo["S_d8"]
    ch010 = mask & (A_m2 >= 0.10e6)
    dd = float(np.sum(L_m[ch010]) / 1000.0) / area_km2
    if np.any(ch010):
        edt_med = float(2.0 * np.median(ndimage.distance_transform_edt(~ch010)[mask]) * dx)
    else:
        edt_med = None

    sel_k = ch010 & (S_d8 > 1.0e-4)
    if np.any(sel_k):
        ksn_050 = float(np.median(S_d8[sel_k] * np.sqrt(A_m2[sel_k])))
    else:
        ksn_050 = None

    sel_t = mask & (A_m2 >= 0.25e6) & (S_d8 > 1.0e-4)
    if int(np.sum(sel_t)) >= 5:
        x_t = np.log10(A_m2[sel_t])
        y_t = np.log10(S_d8[sel_t])
        if float(np.std(x_t)) > 1e-12:
            slope_t, _ = np.polyfit(x_t, y_t, 1)
            theta = float(-slope_t)
        else:
            theta = None
    else:
        theta = None

    stats_d = {
        "n_cells": n_cells,
        "area_km2": area_km2,
        "z_min_m": zmin,
        "z_max_m": zmax,
        "relief_m": relief,
        "p95_minus_p05_m": p95_p05,
        "HI": hi,
        "s50": s50,
        "s90": s90,
        "n_gt_1p25": n_gt_1p25,
        "Dd_km_per_km2": dd,
        "valley_2edt_med_m": edt_med,
        "k_sn_050_m": ksn_050,
        "theta": theta,
    }
    return stats_d, zn_pooled, slp


def extract_emergent_closed_catchments(z, topo, min_area_km2=EMERGENT_MIN_AREA_KM2, dx=DX):
    """Label all perimeter-draining closed D8 catchments strictly inside the interior domain
    (excluding the 1-cell Dirichlet perimeter ring) and select all with interior area >= min_area_km2."""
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
        if ring_f[v]:
            mouth_of[u] = u
        else:
            mouth_of[u] = mouth_of[v]
    mouth_arr = np.asarray(mouth_of, dtype=np.int64).reshape(ny, nx)
    intr = ~is_ring
    uniq_m, counts = np.unique(mouth_arr[intr], return_counts=True)
    all_basins = []
    for mid, cnt in zip(uniq_m.tolist(), counts.tolist()):
        if mid < 0:
            continue
        area_km2 = float(cnt) * dx * dx / 1.0e6
        all_basins.append((cnt, -mid, mid, area_km2))
    all_basins.sort(reverse=True)

    selected = []
    selected_masks = []
    basin_labels = np.zeros((ny, nx), dtype=np.int32)
    union_mask = np.zeros((ny, nx), dtype=bool)
    for rank_idx, (cnt, _nmid, mid, area_km2) in enumerate(all_basins):
        if area_km2 + 1e-12 < float(min_area_km2):
            break
        bm = intr & (mouth_arr == mid)
        zv = z[bm]
        r_b = float(np.max(zv) - np.min(zv))
        selected.append({
            "rank": rank_idx + 1,
            "mouth_rc": [int(mid // nx), int(mid % nx)],
            "n_cells": int(cnt),
            "area_km2": area_km2,
            "relief_m": r_b,
            "z_min_m": float(np.min(zv)),
            "z_max_m": float(np.max(zv)),
        })
        selected_masks.append(bm)
        basin_labels[bm] = rank_idx + 1
        union_mask |= bm

    a_sub1 = selected[0]["area_km2"] if selected else 0.0
    if selected and selected[0]["area_km2"] >= EMERGENT_SUB1_RELIEF_MIN_KM2:
        r_sub1 = selected[0]["relief_m"]
    else:
        r_sub1 = 0.0
    a_largest_any = all_basins[0][3] if all_basins else 0.0

    return {
        "n_emergent_ge2": len(selected),
        "A_sub1_km2": a_sub1,
        "R_sub1_m": r_sub1,
        "A_largest_any_km2": a_largest_any,
        "emergent_union_area_km2": float(np.sum(union_mask)) * dx * dx / 1.0e6,
        "selected_basins": selected,
        "selected_masks": selected_masks,
        "union_mask": union_mask,
        "basin_labels": basin_labels,
    }


def _load_frozen_real_targets_readonly(repo_root):
    """SOLE allowlisted np.load helper in this runner (STRICTLY post-hoc evaluation & static plotting;
    NEVER called inside readiness-check, NEVER called before all 8 solver calls finish, NEVER passed
    to init_R_override or SimConfig!). Verifies att105d2 SHA-256 == 955ff7d6... and exact anchor parity."""
    pin = UPSTREAM_PIN_GROUPS["pinned_inputs"]["obsH_npz"]
    rel = pin["path"]
    check_denylist(rel)
    fp = Path(repo_root) / rel
    if not fp.is_file() or fp.is_symlink():
        raise GuardError("Frozen att105d2 obsH .npz missing: %s" % rel)
    actual_sha = sha256_file(fp)
    if actual_sha != pin["sha256"] or fp.stat().st_size != pin["bytes"]:
        raise GuardError("Frozen att105d2 obsH .npz SHA-256/size mismatch")
    with np.load(fp, allow_pickle=False) as dat:
        obs = np.array(dat["obsH_25m"], dtype=np.float64, copy=True)

    topo = d8_topology(obs, dx=DX)
    m_b = upstream_mask_from_pours(topo["recv"], [(220, 45)])
    m_h = upstream_mask_from_pours(topo["recv"], [(168, 183), (176, 154)])
    m_a = upstream_mask_from_pours(topo["recv"], [(11, 14)])
    m_w = upstream_mask_from_pours(topo["recv"], [(126, 17)])
    m_ab = m_a | m_w

    targets = {}
    max_diff = 0.0
    for name, m, pbm in (
        ("M_BASIN", m_b, [m_b]),
        ("M_HOLD", m_h, [m_h]),
        ("EC_SW_BASIN_A", m_a, [m_a]),
        ("EC_W_BASIN_B", m_w, [m_w]),
        ("EC_NEIGHBORS_AB", m_ab, [m_a, m_w]),
    ):
        st, zn, slp = compute_catchment_morphometrics(obs, topo, m, pbm, dx=DX)
        msha = sha256_bytes(np.packbits(m.ravel()).tobytes())
        anc = REAL_TARGET_ANCHORS[name]
        if msha != anc["mask_sha256"]:
            raise GuardError("Real target mask_sha256 mismatch for %s" % name)
        for k in (
            "n_cells", "area_km2", "z_min_m", "z_max_m", "relief_m", "p95_minus_p05_m",
            "HI", "s50", "s90", "n_gt_1p25", "Dd_km_per_km2", "valley_2edt_med_m",
            "k_sn_050_m", "theta",
        ):
            d = abs(float(st[k]) - float(anc[k]))
            if d > max_diff:
                max_diff = d
            if d > 1.0e-10:
                raise GuardError("Real target anchor drift on %s.%s: %g" % (name, k, d))
        targets[name] = {
            "stats": st,
            "mask": m,
            "z_norm": zn,
            "slope": slp,
            "mask_sha256": msha,
            "epistemic_label": anc["epistemic_label"],
        }

    return {
        "obs_25m": obs,
        "topo": topo,
        "targets": targets,
        "max_anchor_abs_diff": max_diff,
        "obsH_sha256": actual_sha,
    }


def compute_solid_pore_closure(R, H, R0, H0, diag, cfgv):
    """Exact mirror of space_lem.cpp L2177-L2183, L2276-L2282 solid+pore mass balance."""
    dA = float(cfgv["dx"]) * float(cfgv["dy"])
    one_m_phi = 1.0 - float(cfgv["phi"])
    z0 = float(cfgv["z0"])
    M_init = float(np.sum(((np.asarray(R0, dtype=np.float64) - z0) + one_m_phi * np.asarray(H0, dtype=np.float64)) * dA))
    M_final = float(np.sum(((np.asarray(R, dtype=np.float64) - z0) + one_m_phi * np.asarray(H, dtype=np.float64)) * dA))
    dM_obs = M_final - M_init
    req_keys = (
        "total_tectonic_solid_m3", "total_sed_in_solid_m3", "total_rock_eroded_m3",
        "total_fines_lost_m3", "total_fluvial_out_m3", "total_hill_out_m3",
    )
    complete = isinstance(diag, dict) and all(finite_or_none(diag.get(k)) is not None for k in req_keys)
    if not complete:
        return {
            "complete_diag_budget": False, "M_init_m3": M_init, "M_final_m3": M_final,
            "dM_obs_m3": dM_obs, "dM_exp_m3": None, "rel_closure_err": None,
            "diag_cumulative_rel_mass_residual": finite_or_none(diag.get("cumulative_rel_mass_residual")) if isinstance(diag, dict) else None,
        }
    tect = float(diag["total_tectonic_solid_m3"])
    sed_in = float(diag["total_sed_in_solid_m3"])
    rock = float(diag["total_rock_eroded_m3"])
    fines = float(diag["total_fines_lost_m3"])
    fluv_out = float(diag["total_fluvial_out_m3"])
    hill_out = float(diag["total_hill_out_m3"])
    dM_exp = tect + sed_in - fines - fluv_out - hill_out
    denom = max(1.0, abs(tect) + sed_in + rock + abs(fluv_out) + abs(hill_out))
    rel_err = abs(dM_obs - dM_exp) / denom
    return {
        "complete_diag_budget": True, "M_init_m3": M_init, "M_final_m3": M_final,
        "dM_obs_m3": dM_obs, "dM_exp_m3": dM_exp, "denom_m3": denom,
        "rel_closure_err": rel_err,
        "diag_cumulative_rel_mass_residual": finite_or_none(diag.get("cumulative_rel_mass_residual")),
    }


def diffusion_substeps_audit_for_steps(diag, n_steps):
    n_steps = int(n_steps)
    cap = n_steps * MAX_NEWTON_2D * MAX_CG_2D
    warn = cap // 2
    raw = diag.get("total_diff_substeps") if isinstance(diag, dict) else None
    val = int(raw) if (raw is not None and not isinstance(raw, bool)) else None
    return {
        "n_steps": n_steps,
        "total_diff_substeps": val,
        "pcg_iter_cap": cap,
        "pcg_warn_half_cap": warn,
        "frac_of_cap": (float(val) / float(cap)) if (val is not None and cap > 0) else None,
        "strict_lt_cap": (val < cap) if val is not None else None,
        "warning_ge_50pct": (val >= warn) if val is not None else None,
    }


def compute_steep_slope_guard(eta, cfgv):
    """4-neighbor face steep-slope guard mirroring space_lem.cpp L1788-L1874 (cliff_diff_enable=0 -> Sc=1.25)."""
    eta = np.asarray(eta, dtype=np.float64)
    dx = float(cfgv["dx"])
    dy = float(cfgv["dy"])
    Sc = max(1e-3, float(cfgv["S_crit"]))
    sx_face = np.abs(eta[:, 1:] - eta[:, :-1]) / dx
    sy_face = np.abs(eta[1:, :] - eta[:-1, :]) / dy
    max4_int = np.maximum(
        np.maximum(sx_face[1:-1, :-1], sx_face[1:-1, 1:]),
        np.maximum(sy_face[:-1, 1:-1], sy_face[1:, 1:-1]),
    )
    n_cells_gt_Sc = int(np.sum(max4_int > Sc))
    gy, gx = np.gradient(eta, dx)
    cgrad = np.hypot(gx, gy)
    n_cgrad_gt_1p25 = int(np.sum(cgrad[1:-1, 1:-1] > 1.25))
    return {
        "n_4nb_gt_Sc_eff": n_cells_gt_Sc,
        "frac_4nb_gt_Sc_eff": float(n_cells_gt_Sc) / float(INTERIOR_CELLS),
        "n_cgrad_gt_1p25_interior": n_cgrad_gt_1p25,
        "max_slope_final_grid": float(max(np.max(sx_face), np.max(sy_face))),
        "cgrad": cgrad,
    }


def plane_detrend(z):
    z = np.asarray(z, dtype=np.float64)
    ny, nx = z.shape
    yy, xx = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    A = np.column_stack([np.ones(z.size, dtype=np.float64), xx.ravel(), yy.ravel()])
    coef, _, _, _ = np.linalg.lstsq(A, z.ravel(), rcond=None)
    return z - (coef[0] + coef[1] * xx + coef[2] * yy)


def compute_e_grid_iso_decomposition(z_int, dx=DX):
    """2-4-cell axial spectral energy ratio E_grid_iso & Parseval cardinal/diagonal decomposition."""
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

    m0 = band & (_ang_dist(0.0) <= 5.0)
    m90 = band & (_ang_dist(90.0) <= 5.0)
    m45 = band & (_ang_dist(45.0) <= 5.0)
    m135 = band & (_ang_dist(135.0) <= 5.0)
    m_card = m0 | m90
    m_diag = m45 | m135
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)
    grid_band = band & (d45 <= 5.0)
    n_band = int(np.sum(band))
    n_grid = int(np.sum(grid_band))
    if n_band == 0 or n_grid == 0:
        return None
    tot_p = float(np.sum(P[band]))
    if tot_p <= 0.0:
        return None

    def _norm_ratio(mask):
        cnt = int(np.sum(mask))
        if cnt == 0:
            return None
        return float((float(np.sum(P[mask])) / tot_p) / (float(cnt) / float(n_band)))

    return {
        "E_grid_iso": _norm_ratio(grid_band),
        "cardinal_0_90_ratio": _norm_ratio(m_card),
        "diagonal_45_135_ratio": _norm_ratio(m_diag),
        "n_band_modes": n_band,
        "n_grid_modes": n_grid,
        "n_cardinal_modes": int(np.sum(m_card)),
        "n_diagonal_modes": int(np.sum(m_diag)),
    }


def compute_flute_4_8_excess(z_int, dx=DX):
    """4-8-cell off-axis fluting excess & 2D radial PSD slope beta_2D over [200, 1000] m
    using 12 equal log-k bins with ln(mean(P_2D)) (R2-ADV-01)."""
    z_det = plane_detrend(z_int)
    h, w = z_det.shape
    if float(np.max(np.abs(z_det))) <= 1e-12:
        return {"flute_4_8_excess": None, "psd_beta_2d_200_1000": None, "c0": None, "n_bins_used": 0}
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
    k_ref = k[ref_mask]
    P_ref = P[ref_mask]
    if k_ref.size < 12:
        return {"flute_4_8_excess": None, "psd_beta_2d_200_1000": None, "c0": None, "n_bins_used": 0}

    edges = np.linspace(math.log(2.0 * math.pi / 1000.0), math.log(2.0 * math.pi / 200.0), 13)
    lk_ref = np.log(k_ref)
    bx, by = [], []
    for b in range(12):
        sel = (lk_ref >= edges[b]) & (lk_ref < edges[b + 1]) if b < 11 else (lk_ref >= edges[b]) & (lk_ref <= edges[b + 1])
        if np.any(sel):
            mp = float(np.mean(P_ref[sel]))
            if mp > 0.0:
                bx.append(float(np.mean(lk_ref[sel])))
                by.append(math.log(mp))
    if len(bx) < 3:
        return {"flute_4_8_excess": None, "psd_beta_2d_200_1000": None, "c0": None, "n_bins_used": len(bx)}

    slope, intercept = np.polyfit(np.asarray(bx, dtype=np.float64), np.asarray(by, dtype=np.float64), 1)
    beta_2d = float(-slope)
    c0 = float(intercept)
    flute_mask = off_axis & (fr > 1.0 / 200.0) & (fr <= 1.0 / 100.0)
    if not np.any(flute_mask):
        return {"flute_4_8_excess": None, "psd_beta_2d_200_1000": beta_2d, "c0": c0, "n_bins_used": len(bx)}
    P_obs = float(np.sum(P[flute_mask]))
    P_fit = float(np.sum(np.exp(c0 - beta_2d * np.log(k[flute_mask]))))
    excess = (P_obs / P_fit) if P_fit > 0.0 else None
    return {
        "flute_4_8_excess": excess,
        "psd_beta_2d_200_1000": beta_2d,
        "c0": c0,
        "n_bins_used": len(bx),
    }


# ---------------------------------------------------------------------------
# Per-Arm Scoring, G1..G6 Gates & 128-State 4-Outcome MECE Verdict Router
# ---------------------------------------------------------------------------
def compute_track1_arm_metrics(arm, cfgv, R0, eta, R, H, diag, call_wall_s, snap_info, real_targets):
    """Compute complete PROTOCOL_REAL_NEARFLAT_COAST_RANGE_V1 metrics for one arm."""
    eta = np.asarray(eta, dtype=np.float64)
    R = np.asarray(R, dtype=np.float64)
    H = np.asarray(H, dtype=np.float64)
    R0 = np.asarray(R0, dtype=np.float64)
    H0 = np.zeros_like(R0)

    finite_ok = bool(np.all(np.isfinite(eta)) and np.all(np.isfinite(R)) and np.all(np.isfinite(H)))
    ring_err = float(max(
        np.max(np.abs(eta[0, :])), np.max(np.abs(eta[-1, :])),
        np.max(np.abs(eta[:, 0])), np.max(np.abs(eta[:, -1])),
        np.max(np.abs(R[0, :])), np.max(np.abs(R[-1, :])),
        np.max(np.abs(R[:, 0])), np.max(np.abs(R[:, -1])),
        np.max(np.abs(H[0, :])), np.max(np.abs(H[-1, :])),
        np.max(np.abs(H[:, 0])), np.max(np.abs(H[:, -1])),
    )) if finite_ok else None
    eta_rh_err = float(np.max(np.abs(eta - (R + H)))) if finite_ok else None

    w_cum = compute_w_cum(cfgv, frac=1.0)
    lith = compute_uniform_lithology(R, cfgv)
    hard_frac_max = float(np.max(np.abs(lith["hard_frac"])))

    closure = compute_solid_pore_closure(R, H, R0, H0, diag, cfgv)
    diff_audit = diffusion_substeps_audit_for_steps(diag, cfgv["n_steps"])
    steep = compute_steep_slope_guard(eta, cfgv)
    cgrad = steep.pop("cgrad")

    topo = d8_topology(eta, dx=DX)
    emerg = extract_emergent_closed_catchments(eta, topo, min_area_km2=EMERGENT_MIN_AREA_KM2, dx=DX)
    emerg_stats, zn_em, slp_em = compute_catchment_morphometrics(
        eta, topo, emerg["union_mask"], emerg["selected_masks"], dx=DX
    )

    interior = np.zeros((NY, NX), dtype=bool)
    interior[1:-1, 1:-1] = True
    intr_stats, zn_intr, slp_intr = compute_catchment_morphometrics(
        eta, topo, interior, [interior], dx=DX
    )

    # Exact 1D Wasserstein distances on M_EMERGENT_GE2 against all 5 real targets
    tmap = real_targets["targets"]
    w1_em = {}
    for tname in ("M_BASIN", "EC_NEIGHBORS_AB", "EC_SW_BASIN_A", "EC_W_BASIN_B", "M_HOLD"):
        w1_em[tname] = {
            "W1_znorm": w1_distance_1d(zn_em, tmap[tname]["z_norm"]) if zn_em.size > 0 else None,
            "W1_slope": w1_distance_1d(slp_em, tmap[tname]["slope"]) if slp_em.size > 0 else None,
        }
    w1_slope_intr_mbasin = w1_distance_1d(slp_intr, tmap["M_BASIN"]["slope"]) if slp_intr.size > 0 else None

    e_iso_dec = compute_e_grid_iso_decomposition(eta[1:-1, 1:-1], dx=DX)
    flute_res = compute_flute_4_8_excess(eta[1:-1, 1:-1], dx=DX)

    rec = {
        "arm_num": arm["arm_num"],
        "trial_index": arm["trial_index"],
        "arm_id": arm["arm_id"],
        "arm_role": arm["arm_role"],
        "attempt": EXEC_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "regime_id": REGIME_ID,
        "seed_id": arm["seed_id"],
        "seed_sha256_prefix": SEED_DEFS[arm["seed_id"]]["verified_sha256"][:16],
        "K_r": float(cfgv["K_r"]),
        "K_s": float(cfgv["K_s"]),
        "uniform_U": float(cfgv["uniform_U"]),
        "D_hill": float(cfgv["D_hill"]),
        "duration_yr": float(cfgv["duration_yr"]),
        "n_steps": int(cfgv["n_steps"]),
        "dt_yr": float(arm["dt_yr"]),
        "record_stride": int(cfgv["record_stride"]),
        "call_wall_s": float(call_wall_s),
        "finite_ok": finite_ok,
        "max_abs_perimeter_ring_err_m": ring_err,
        "max_abs_eta_minus_R_plus_H_m": eta_rh_err,
        "hard_frac_max_abs_check": hard_frac_max,
        "diag": diag,
        "snap_info": snap_info,
        "solid_pore_closure": closure,
        "diffusion_substeps_audit": diff_audit,
        "steep_slope_guard": steep,
        "emergent": {
            "n_emergent_ge2": emerg["n_emergent_ge2"],
            "emergent_union_area_km2": emerg["emergent_union_area_km2"],
            "A_sub1_km2": emerg["A_sub1_km2"],
            "R_sub1_m": emerg["R_sub1_m"],
            "A_largest_any_km2": emerg["A_largest_any_km2"],
            "p95_minus_p05_m": emerg_stats["p95_minus_p05_m"],
            "HI": emerg_stats["HI"],
            "s50": emerg_stats["s50"],
            "s90": emerg_stats["s90"],
            "n_gt_1p25": emerg_stats["n_gt_1p25"],
            "Dd_km_per_km2": emerg_stats["Dd_km_per_km2"],
            "valley_2edt_med_m": emerg_stats["valley_2edt_med_m"],
            "k_sn_050_m": emerg_stats["k_sn_050_m"],
            "theta": emerg_stats["theta"],
            "selected_basins": emerg["selected_basins"],
        },
        "wasserstein_vs_real": w1_em,
        "interior_secondary": {
            "relief_interior_m": intr_stats["relief_m"],
            "HI_interior": intr_stats["HI"],
            "s50_interior": intr_stats["s50"],
            "s90_interior": intr_stats["s90"],
            "Dd_interior_km_per_km2": intr_stats["Dd_km_per_km2"],
            "W1_slope_interior_vs_M_BASIN": w1_slope_intr_mbasin,
        },
        "hygiene": {
            "E_grid_iso": e_iso_dec["E_grid_iso"] if e_iso_dec else None,
            "E_grid_iso_decomp": e_iso_dec,
            "flute_4_8_excess": flute_res["flute_4_8_excess"],
            "psd_beta_2d_200_1000": flute_res["psd_beta_2d_200_1000"],
        },
        "_cache": {
            "eta": eta, "R": R, "H": H, "w_cum": w_cum, "cgrad": cgrad,
            "topo": topo, "union_mask": emerg["union_mask"], "basin_labels": emerg["basin_labels"],
            "zn_em": zn_em, "slp_em": slp_em,
        },
    }
    return rec


def evaluate_arm_g1_validity(arm_rec, arm):
    """Evaluate per-arm G1 numerical health, mass closure & T1-P1 401-snapshot bit-identity."""
    T = GATE_THRESHOLDS
    rc_ok = (arm_rec.get("rc") == 0)
    diag = arm_rec.get("diag") or {}
    diag_ok = (diag.get("ok") == 1)
    finite_ok = bool(arm_rec.get("finite_ok"))
    ring = finite_or_none(arm_rec.get("max_abs_perimeter_ring_err_m"))
    ring_ok = (ring is not None and ring == 0.0)
    erh = finite_or_none(arm_rec.get("max_abs_eta_minus_R_plus_H_m"))
    erh_ok = (erh is not None and erh <= T["G1_eta_RH_tol_m"])
    clos = arm_rec.get("solid_pore_closure") or {}
    rel_err = finite_or_none(clos.get("rel_closure_err"))
    clos_ok = (bool(clos.get("complete_diag_budget")) and rel_err is not None and rel_err <= T["G1_closure_rel_max"])
    da = arm_rec.get("diffusion_substeps_audit") or {}
    pcg_ok = (da.get("strict_lt_cap") is True)
    hf_zero_ok = (finite_or_none(arm_rec.get("hard_frac_max_abs_check")) == 0.0)

    if arm.get("allow_steep_slope_nc"):
        steep_ok = True
        h_ok = True
    else:
        st = arm_rec.get("steep_slope_guard") or {}
        n_steep = st.get("n_4nb_gt_Sc_eff")
        steep_ok = (n_steep is not None and int(n_steep) <= T["G1_steep_cells_max_non_dlow"])
        max_H = finite_or_none(diag.get("max_H_final"))
        h_ok = (max_H is not None and max_H < T["G1_max_H_lt_m_non_dlow"])

    exp_snaps = int(arm["expected_snaps"])
    snaps_w = diag.get("snapshots_written")
    if exp_snaps > 0:
        sinfo = arm_rec.get("snap_info") or {}
        snap_ok = bool(
            snaps_w == exp_snaps
            and sinfo.get("snap_count") == exp_snaps
            and finite_or_none(sinfo.get("snap_step0_eta_max_diff_m")) == 0.0
            and finite_or_none(sinfo.get("snap_step0_H_max_diff_m")) == 0.0
            and finite_or_none(sinfo.get("snap_terminal_eta_max_diff_m")) == 0.0
            and finite_or_none(sinfo.get("snap_terminal_H_max_diff_m")) == 0.0
            and bool(HEX64.match(str(sinfo.get("snap_npz_sha256") or "")))
        )
    else:
        snap_ok = (snaps_w == 0)

    passed = bool(
        rc_ok and diag_ok and finite_ok and ring_ok and erh_ok and clos_ok
        and pcg_ok and steep_ok and h_ok and hf_zero_ok and snap_ok
    )
    return {
        "rc_ok": rc_ok, "diag_ok": diag_ok, "finite_ok": finite_ok,
        "ring_ok": ring_ok, "eta_RH_ok": erh_ok, "closure_ok": clos_ok,
        "pcg_lt_cap_ok": pcg_ok, "steep_ok": steep_ok, "max_H_ok": h_ok,
        "hard_frac_zero_ok": hf_zero_ok, "snapshot_parity_ok": snap_ok,
        "pass": passed,
    }


def evaluate_seed_g5(rec):
    """Evaluate all 13 locked G5 real Coast Range morphometric bands on one primary seed."""
    T = GATE_THRESHOLDS
    em = (rec.get("emergent") or {}) if rec else {}
    w1 = (rec.get("wasserstein_vs_real") or {}) if rec else {}
    w_mb = w1.get("M_BASIN") or {}
    w_ab = w1.get("EC_NEIGHBORS_AB") or {}

    def _in(val, lo, hi):
        v = finite_or_none(val)
        return v is not None and lo <= v <= hi

    def _le(val, hi):
        v = finite_or_none(val)
        return v is not None and v <= hi

    checks = {
        "R_sub1_in_500_920": _in(em.get("R_sub1_m"), T["G5_R_sub1_min_m"], T["G5_R_sub1_max_m"]),
        "p95_p05_in_380_720": _in(em.get("p95_minus_p05_m"), T["G5_p95_minus_p05_min_m"], T["G5_p95_minus_p05_max_m"]),
        "W1_zn_M_BASIN_le_010": _le(w_mb.get("W1_znorm"), T["G5_W1_znorm_vs_M_BASIN_max"]),
        "W1_slp_M_BASIN_le_010": _le(w_mb.get("W1_slope"), T["G5_W1_slope_vs_M_BASIN_max"]),
        "W1_zn_EC_AB_le_014": _le(w_ab.get("W1_znorm"), T["G5_W1_znorm_vs_EC_AB_max"]),
        "W1_slp_EC_AB_le_009": _le(w_ab.get("W1_slope"), T["G5_W1_slope_vs_EC_AB_max"]),
        "s50_in_036_056": _in(em.get("s50"), T["G5_s50_min"], T["G5_s50_max"]),
        "s90_in_054_082": _in(em.get("s90"), T["G5_s90_min"], T["G5_s90_max"]),
        "n_gt_1p25_eq_0": (em.get("n_gt_1p25") == T["G5_n_gt_1p25_eq"] and (em.get("n_emergent_ge2") or 0) >= 1),
        "Dd_in_165_235": _in(em.get("Dd_km_per_km2"), T["G5_Dd_min"], T["G5_Dd_max"]),
        "2edt_in_230_390": _in(em.get("valley_2edt_med_m"), T["G5_2edt_med_min_m"], T["G5_2edt_med_max_m"]),
        "ksn_050_in_85_155": _in(em.get("k_sn_050_m"), T["G5_ksn_050_min_m"], T["G5_ksn_050_max_m"]),
        "theta_in_035_065": _in(em.get("theta"), T["G5_theta_min"], T["G5_theta_max"]),
    }
    return {"checks": checks, "n_passed": sum(1 for v in checks.values() if v), "n_total": len(checks), "pass": all(checks.values())}


def classify_protocol_real_nearflat_mece(state):
    """Exact 2^7 = 128-state 4-outcome MECE verdict router (G1..G6 x bracket_spans_G5)."""
    g1 = bool(state["G1"])
    g2 = bool(state["G2"])
    g3 = bool(state["G3"])
    g4 = bool(state["G4"])
    g5 = bool(state["G5"])
    g6 = bool(state["G6"])
    brk = bool(state["bracket_spans_G5"])
    if not g1:
        return "ABORTED_INVALID", "ABORT_NUMERICAL_OR_SNAPSHOT_INVALIDITY"
    if g2 and g3 and g4 and g5 and g6:
        return "SUPPORTED", "V1_COAST_RANGE_NEARFLAT_PASS"
    if g2 and g3 and g4 and (not g5) and g6 and brk:
        return "BRACKET_OFFSET_ONLY", "V2_BRACKET_OFFSET_ONLY"
    return "FALSIFIED", "V3_FALSIFIED_OR_NUMERIC_FAIL"


def evaluate_protocol_real_nearflat_v1(arm_records, dt_self_w1=None, seed_pair_rms=None):
    """Evaluate all 6 gates G1..G6 + bracket_spans_G5 + 128-state 4-outcome MECE verdict."""
    by_id = {r["arm_id"]: r for r in arm_records}
    T = GATE_THRESHOLDS
    all_8_ids = [a["arm_id"] for a in ARMS]
    primary_3 = ("T1-P1", "T1-P2", "T1-P3")
    hyg_4 = ("T1-P1", "T1-P2", "T1-P3", "T1-P1-DT")

    # G1: All 8/8 arms valid + T1-P1 401 snapshots & 0.0 m parity
    g1_per_arm = {}
    for arm in ARMS:
        aid = arm["arm_id"]
        rec = by_id.get(aid)
        if rec is None:
            g1_per_arm[aid] = {"present": False, "pass": False}
        else:
            ev = rec.get("g1_eval") or evaluate_arm_g1_validity(rec, arm)
            g1_per_arm[aid] = {"present": True, **ev}
    G1 = all(g1_per_arm[aid]["pass"] for aid in all_8_ids)

    # G2: Spectral & grid hygiene on T1-P1..P3 & T1-P1-DT
    g2_per_arm = {}
    for aid in hyg_4:
        rec = by_id.get(aid)
        hyg = (rec.get("hygiene") or {}) if rec else {}
        e_iso = finite_or_none(hyg.get("E_grid_iso"))
        fl = finite_or_none(hyg.get("flute_4_8_excess"))
        b2 = finite_or_none(hyg.get("psd_beta_2d_200_1000"))
        ok_h = bool(
            e_iso is not None and e_iso <= T["G2_E_grid_iso_max"]
            and fl is not None and fl <= T["G2_flute_4_8_max"]
            and b2 is not None and T["G2_beta_2d_min"] <= b2 <= T["G2_beta_2d_max"]
        )
        g2_per_arm[aid] = {"E_grid_iso": e_iso, "flute_4_8_excess": fl, "beta_2D": b2, "pass": ok_h}
    G2 = all(g2_per_arm[aid]["pass"] for aid in hyg_4)

    # G3: dt/2 convergence (T1-P1-DT vs T1-P1) across 6 emergent observables + self-W1
    g3_keys = ("R_sub1_m", "HI", "s50", "s90", "Dd_km_per_km2", "k_sn_050_m")
    r_p1 = by_id.get("T1-P1")
    r_dt = by_id.get("T1-P1-DT")
    g3_metrics = {}
    for k in g3_keys:
        v1 = finite_or_none(((r_p1.get("emergent") or {}) if r_p1 else {}).get(k))
        v2 = finite_or_none(((r_dt.get("emergent") or {}) if r_dt else {}).get(k))
        if v1 is not None and v2 is not None and abs(v1) > 1e-12:
            drift = abs(v2 - v1) / abs(v1)
            ok_d = (drift <= T["G3_dt_rel_drift_max"])
        else:
            drift, ok_d = None, False
        g3_metrics[k] = {"T1-P1": v1, "T1-P1-DT": v2, "rel_drift": drift, "pass": ok_d}
    w1_z_self = finite_or_none((dt_self_w1 or {}).get("W1_znorm_self"))
    w1_s_self = finite_or_none((dt_self_w1 or {}).get("W1_slope_self"))
    w1_self_ok = bool(
        w1_z_self is not None and w1_z_self <= T["G3_W1_znorm_self_max"]
        and w1_s_self is not None and w1_s_self <= T["G3_W1_slope_self_max"]
    )
    G3 = bool(all(g3_metrics[k]["pass"] for k in g3_keys) and w1_self_ok)

    # G4: 3-seed ensemble robustness & non-trivial chaos (T1-P1..P3)
    g4_seed_basins = {}
    for aid in primary_3:
        em = ((by_id.get(aid) or {}).get("emergent") or {})
        nb = int(em.get("n_emergent_ge2") or 0)
        a1 = finite_or_none(em.get("A_sub1_km2")) or 0.0
        g4_seed_basins[aid] = {
            "n_emergent_ge2": nb, "A_sub1_km2": a1,
            "pass": bool(nb >= T["G4_min_emergent_ge2_per_seed"] and a1 >= T["G4_min_A_sub1_km2"]),
        }
    g4_cv_keys = ("R_sub1_m", "HI", "s50", "Dd_km_per_km2", "k_sn_050_m")
    g4_cvs = {}
    for k in g4_cv_keys:
        vals = [finite_or_none(((by_id.get(aid) or {}).get("emergent") or {}).get(k)) for aid in primary_3]
        if all(v is not None for v in vals):
            arr = np.asarray(vals, dtype=np.float64)
            mean_v = float(np.mean(arr))
            std_v = float(np.std(arr, ddof=1))
            cv = (std_v / abs(mean_v)) if abs(mean_v) > 1e-12 else None
            ok_c = (cv is not None and cv <= T["G4_cv_max"])
        else:
            mean_v = std_v = cv = None
            ok_c = False
        g4_cvs[k] = {"values": vals, "mean": mean_v, "sample_std": std_v, "cv": cv, "pass": ok_c}
    pairs_req = ("T1-P1__T1-P2", "T1-P1__T1-P3", "T1-P2__T1-P3")
    rms_dict = {}
    for pk in pairs_req:
        rv = finite_or_none((seed_pair_rms or {}).get(pk))
        rms_dict[pk] = {"rms_interior_m": rv, "pass": bool(rv is not None and rv >= T["G4_pairwise_rms_min_m"])}
    G4 = bool(
        all(g4_seed_basins[aid]["pass"] for aid in primary_3)
        and all(g4_cvs[k]["pass"] for k in g4_cv_keys)
        and all(rms_dict[pk]["pass"] for pk in pairs_req)
    )

    # G5: Real Coast Range morphometric reproduction (all 3/3 primary seeds pass core bands)
    g5_per_seed = {aid: evaluate_seed_g5(by_id.get(aid)) for aid in primary_3}
    G5 = all(g5_per_seed[aid]["pass"] for aid in primary_3)

    # G6: Negative controls rejected (BOTH T1-NC-U0 and T1-NC-DLOW)
    r_u0 = by_id.get("T1-NC-U0")
    u0_rel = finite_or_none(((r_u0 or {}).get("interior_secondary") or {}).get("relief_interior_m"))
    u0_w1s = finite_or_none(((r_u0 or {}).get("interior_secondary") or {}).get("W1_slope_interior_vs_M_BASIN"))
    u0_ok = bool(
        u0_rel is not None and u0_rel < T["G6_u0_relief_interior_lt_m"]
        and u0_w1s is not None and u0_w1s > T["G6_u0_W1_slope_vs_M_BASIN_gt"]
    )

    r_dl = by_id.get("T1-NC-DLOW")
    dl_em = ((r_dl or {}).get("emergent") or {})
    dl_in = ((r_dl or {}).get("interior_secondary") or {})
    dl_w1 = (((r_dl or {}).get("wasserstein_vs_real") or {}).get("M_BASIN") or {})
    dl_hy = ((r_dl or {}).get("hygiene") or {})
    dl_st = ((r_dl or {}).get("steep_slope_guard") or {})
    use_em_dl = int(dl_em.get("n_emergent_ge2") or 0) >= 1
    dl_dd = finite_or_none(dl_em.get("Dd_km_per_km2") if use_em_dl else dl_in.get("Dd_interior_km_per_km2"))
    dl_s90 = finite_or_none(dl_em.get("s90") if use_em_dl else dl_in.get("s90_interior"))
    dl_w1s = finite_or_none(dl_w1.get("W1_slope") if use_em_dl else dl_in.get("W1_slope_interior_vs_M_BASIN"))
    dl_iso = finite_or_none(dl_hy.get("E_grid_iso"))
    dl_n4 = dl_st.get("n_4nb_gt_Sc_eff")
    dlow_triggers = {
        "Dd_gt_2p60": bool(dl_dd is not None and dl_dd > T["G6_dlow_Dd_gt"]),
        "s90_gt_0p85": bool(dl_s90 is not None and dl_s90 > T["G6_dlow_s90_gt"]),
        "W1_slope_gt_0p14": bool(dl_w1s is not None and dl_w1s > T["G6_dlow_W1_slope_vs_M_BASIN_gt"]),
        "E_grid_iso_gt_1p45": bool(dl_iso is not None and dl_iso > T["G6_dlow_E_grid_iso_gt"]),
        "n_4nb_gt_Sc_eff_gt_39": bool(dl_n4 is not None and int(dl_n4) > T["G6_dlow_n_4nb_gt_Sc_eff_gt"]),
    }
    dlow_ok = any(dlow_triggers.values())
    G6 = bool(u0_ok and dlow_ok)

    # Prior bracket span check ([T1-KLO, T1-KHI] brackets M_BASIN & EC_SW_BASIN_A R_sub1 and k_sn_050)
    r_lo = by_id.get("T1-KLO")
    r_hi = by_id.get("T1-KHI")
    klo_R = finite_or_none(((r_lo or {}).get("emergent") or {}).get("R_sub1_m"))
    khi_R = finite_or_none(((r_hi or {}).get("emergent") or {}).get("R_sub1_m"))
    klo_k = finite_or_none(((r_lo or {}).get("emergent") or {}).get("k_sn_050_m"))
    khi_k = finite_or_none(((r_hi or {}).get("emergent") or {}).get("k_sn_050_m"))
    mb_R = REAL_TARGET_ANCHORS["M_BASIN"]["relief_m"]
    eca_R = REAL_TARGET_ANCHORS["EC_SW_BASIN_A"]["relief_m"]
    mb_k = REAL_TARGET_ANCHORS["M_BASIN"]["k_sn_050_m"]
    eca_k = REAL_TARGET_ANCHORS["EC_SW_BASIN_A"]["k_sn_050_m"]
    if all(v is not None and v > 0.0 for v in (klo_R, khi_R, klo_k, khi_k)):
        lo_R, hi_R = min(klo_R, khi_R), max(klo_R, khi_R)
        lo_k, hi_k = min(klo_k, khi_k), max(klo_k, khi_k)
        brk_R = (lo_R <= mb_R <= hi_R) and (lo_R <= eca_R <= hi_R)
        brk_k = (lo_k <= mb_k <= hi_k) and (lo_k <= eca_k <= hi_k)
        bracket_spans_G5 = bool(brk_R and brk_k)
    else:
        brk_R = brk_k = False
        bracket_spans_G5 = False

    state = {
        "G1": G1, "G2": G2, "G3": G3, "G4": G4, "G5": G5, "G6": G6,
        "bracket_spans_G5": bracket_spans_G5,
    }
    verdict, branch = classify_protocol_real_nearflat_mece(state)
    gates = {k: state[k] for k in MECE_GATE_KEYS}
    return {
        "protocol_id": PROTOCOL_ID,
        "verdict": verdict,
        "branch": branch,
        "gates": gates,
        "bracket_spans_G5": bracket_spans_G5,
        "n_gates_passed": sum(1 for v in gates.values() if v),
        "n_gates_total": len(MECE_GATE_KEYS),
        "G1_detail": g1_per_arm,
        "G2_detail": g2_per_arm,
        "G3_detail": {
            "gating_6_metrics": g3_metrics,
            "max_rel_drift": max((m["rel_drift"] for m in g3_metrics.values() if m["rel_drift"] is not None), default=None),
            "W1_znorm_self": w1_z_self,
            "W1_slope_self": w1_s_self,
            "w1_self_ok": w1_self_ok,
        },
        "G4_detail": {
            "seed_basins": g4_seed_basins,
            "ensemble_cvs": g4_cvs,
            "max_cv": max((m["cv"] for m in g4_cvs.values() if m["cv"] is not None), default=None),
            "pairwise_interior_rms": rms_dict,
        },
        "G5_detail": g5_per_seed,
        "G6_detail": {
            "T1_NC_U0": {"relief_interior_m": u0_rel, "W1_slope_interior_vs_M_BASIN": u0_w1s, "pass": u0_ok},
            "T1_NC_DLOW": {
                "used_emergent_mask": use_em_dl, "Dd": dl_dd, "s90": dl_s90,
                "W1_slope_vs_M_BASIN": dl_w1s, "E_grid_iso": dl_iso, "n_4nb_gt_Sc_eff": dl_n4,
                "triggers": dlow_triggers, "pass": dlow_ok,
            },
        },
        "bracket_detail": {
            "T1_KLO_R_sub1_m": klo_R, "T1_KHI_R_sub1_m": khi_R,
            "T1_KLO_ksn_050_m": klo_k, "T1_KHI_ksn_050_m": khi_k,
            "targets_R_m": {"M_BASIN": mb_R, "EC_SW_BASIN_A": eca_R},
            "targets_ksn_m": {"M_BASIN": mb_k, "EC_SW_BASIN_A": eca_k},
            "brackets_R": brk_R, "brackets_ksn": brk_k,
            "bracket_spans_G5": bracket_spans_G5,
        },
    }


# ---------------------------------------------------------------------------
# AST Anti-Mixing Firewall, Review Guard & Manifest Verification
# ---------------------------------------------------------------------------
def check_firewall_and_ast(own_path=None):
    """Static AST firewall audit:
      - Zero forbidden rmse/f1/rmF1/channel_f1 CSV columns
      - Zero predecessor runner imports & zero dynamic imports
      - Single ctypes.CDLL strictly inside _solver_child_main
      - Single np.load strictly inside _load_frozen_real_targets_readonly
      - ZERO references to _load_frozen_real_targets_readonly / np.load / obsH_25m / real_targets
        inside any solver/IC/SimConfig builder function!"""
    forbidden_cols = [c for c in LEDGER_CSV_COLS if FORBIDDEN_KEY_RE.search(c)]
    p = Path(own_path) if own_path else Path(__file__).resolve()
    tree = ast.parse(p.read_text(encoding="utf-8"))
    predecessor_imports = []
    dynamic_imports = []
    np_load_sites = []
    ctypes_load_sites = []
    solver_side_leaks = []
    solver_side_fns = {
        "_solver_child_main", "run_solver_in_child", "build_arm_cfg",
        "_fill_cfg", "generate_pink_noise_ic", "assert_firewall_zero_dem_ic",
    }

    class _Visitor(ast.NodeVisitor):
        def __init__(self):
            self.fn_stack = []

        def visit_FunctionDef(self, node):
            self.fn_stack.append(node.name)
            self.generic_visit(node)
            self.fn_stack.pop()

        def visit_Import(self, node):
            for alias in node.names:
                nm = alias.name
                if any(tok in nm for tok in ("run_v98", "run_v99", "run_v100", "run_v101", "run_v102", "v9_8_", "v9_9_", "v10_0_", "v10_1_", "v10_2_")):
                    predecessor_imports.append(nm)
                if nm == "importlib":
                    dynamic_imports.append(nm)

        def visit_ImportFrom(self, node):
            mod = node.module or ""
            if any(tok in mod for tok in ("run_v98", "run_v99", "run_v100", "run_v101", "run_v102", "v9_8_", "v9_9_", "v10_0_", "v10_1_", "v10_2_")):
                predecessor_imports.append(mod)
            if mod.startswith("importlib"):
                dynamic_imports.append(mod)

        def visit_Name(self, node):
            fn = self.fn_stack[-1] if self.fn_stack else "<module>"
            if fn in solver_side_fns and node.id in ("_load_frozen_real_targets_readonly", "real_targets", "obsH_25m"):
                solver_side_leaks.append((fn, node.id, node.lineno))
            self.generic_visit(node)

        def visit_Call(self, node):
            fn = self.fn_stack[-1] if self.fn_stack else "<module>"
            if isinstance(node.func, ast.Name):
                if node.func.id in ("__import__", "exec", "eval"):
                    dynamic_imports.append((fn, node.func.id, node.lineno))
                if node.func.id in ("CDLL", "PyDLL"):
                    ctypes_load_sites.append((fn, node.func.id, node.lineno))
                if fn in solver_side_fns and node.func.id == "_load_frozen_real_targets_readonly":
                    solver_side_leaks.append((fn, node.func.id, node.lineno))
            elif isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                if attr == "load" and isinstance(node.func.value, ast.Name) and node.func.value.id in ("np", "numpy"):
                    np_load_sites.append((fn, "np.load", node.lineno))
                    if fn in solver_side_fns:
                        solver_side_leaks.append((fn, "np.load", node.lineno))
                if attr in ("CDLL", "LoadLibrary", "dlopen"):
                    ctypes_load_sites.append((fn, attr, node.lineno))
            self.generic_visit(node)

    _Visitor().visit(tree)
    single_cdll_ok = (len(ctypes_load_sites) == 1 and ctypes_load_sites[0][0] == "_solver_child_main")
    single_npload_ok = (len(np_load_sites) == 1 and np_load_sites[0][0] == "_load_frozen_real_targets_readonly")
    passed = bool(
        not forbidden_cols and not predecessor_imports and not dynamic_imports
        and single_cdll_ok and single_npload_ok and not solver_side_leaks
    )
    return {
        "csv_col_count": len(LEDGER_CSV_COLS),
        "forbidden_csv_cols": forbidden_cols,
        "predecessor_imports": predecessor_imports,
        "dynamic_imports": dynamic_imports,
        "np_load_sites": np_load_sites,
        "single_allowlisted_np_load_only": single_npload_ok,
        "ctypes_load_sites": ctypes_load_sites,
        "single_cdll_in_spawned_child_only": single_cdll_ok,
        "solver_side_real_target_leaks": solver_side_leaks,
        "pass": passed,
    }


def check_review(pkg_dir, review_sha):
    if not review_sha or not HEX64.match(review_sha):
        raise GuardError("--require-review-sha256 missing or not 64 lowercase hex")
    p = Path(pkg_dir) / REVIEW_NAME
    if not p.is_file() or p.is_symlink():
        raise GuardError("independent readiness review missing: %s" % p)
    if sha256_file(p) != review_sha:
        raise GuardError("review sha256 mismatch")
    lines = [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines()]
    verdict_lines = [ln for ln in lines if ln.startswith("VERDICT:")]
    if HOLD_VERDICT_LINE in verdict_lines:
        raise GuardError("review contains HOLD verdict")
    for _tag, prior in PRIOR_VERDICT_LINES:
        if prior in verdict_lines:
            raise GuardError("review contains stale prior verdict token: %s" % prior)
    if verdict_lines.count(CLEAR_VERDICT_LINE) != 1:
        raise GuardError("review must contain exactly one standalone %s" % CLEAR_VERDICT_LINE)
    others = [ln for ln in verdict_lines if ln != CLEAR_VERDICT_LINE]
    if others or len(verdict_lines) != 1:
        raise GuardError("review contains conflicting VERDICT line(s): %s" % others[:3])
    return True


def check_manifest(pkg_dir, repo_root, manifest_sha):
    if not manifest_sha or not HEX64.match(manifest_sha):
        raise GuardError("--require-manifest-sha256 missing or not 64 lowercase hex")
    p = Path(pkg_dir) / MANIFEST_NAME
    if not p.is_file() or p.is_symlink():
        raise GuardError("manifest missing")
    if sha256_file(p) != manifest_sha:
        raise GuardError("manifest sha256 mismatch")
    man = strict_json_load(p)
    names = [e["name"] for e in man["package_files"]]
    if sorted(names) != sorted(PACKAGE_FILES):
        raise GuardError("manifest package file list mismatch")
    for e in man["package_files"]:
        fp = Path(pkg_dir) / e["name"]
        if not fp.is_file() or fp.is_symlink() or sha256_file(fp) != e["sha256"] or fp.stat().st_size != e["bytes"]:
            raise GuardError("package file changed since manifest: %s" % e["name"])
    man_groups = man.get("upstream_pin_groups")
    if not isinstance(man_groups, dict) or sorted(man_groups.keys()) != sorted(UPSTREAM_PIN_GROUPS.keys()):
        raise GuardError("manifest upstream_pin_groups key set mismatch")
    for gname, tbl in UPSTREAM_PIN_GROUPS.items():
        mg = man_groups[gname]
        if sorted(mg.keys()) != sorted(tbl.keys()):
            raise GuardError("manifest pin group %s key mismatch" % gname)
        for k, pin in tbl.items():
            if mg[k]["path"] != pin["path"] or mg[k]["sha256"] != pin["sha256"] or mg[k]["bytes"] != pin["bytes"]:
                raise GuardError("manifest pin mismatch: %s/%s" % (gname, k))
    verify_all_upstream_pins(repo_root)
    return man


def preflight_execute(pkg_dir, repo_root, review_sha, manifest_sha):
    pkg_dir = Path(pkg_dir)
    if (pkg_dir / "results").exists():
        raise GuardError("results/ already exists; refusing overwrite/retry")
    check_review(pkg_dir, review_sha)
    man = check_manifest(pkg_dir, repo_root, manifest_sha)
    if not abi_check(repo_root)["pass"]:
        raise GuardError("ABI check failed")
    if not verify_cpp_track1_equations(Path(repo_root) / UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"])["pass"]:
        raise GuardError("C++ Track 1 source equation check failed")
    if not check_firewall_and_ast()["pass"]:
        raise GuardError("Anti-mixing firewall / AST check failed")
    return man


def guard_selftest(repo_root):
    out = {}
    with tempfile.TemporaryDirectory(prefix="cp113b_guard_") as td_s:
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
        for key, txt in [
            ("refuses_standalone_hold", HOLD_VERDICT_LINE + "\n"),
            ("refuses_hold_plus_clear", HOLD_VERDICT_LINE + "\n" + CLEAR_VERDICT_LINE + "\n"),
            ("refuses_duplicate_clear", CLEAR_VERDICT_LINE + "\n" + CLEAR_VERDICT_LINE + "\n"),
        ]:
            rp.write_text(txt, encoding="utf-8")
            try:
                check_review(td, sha256_file(rp))
                out[key] = False
            except GuardError:
                out[key] = True

        for idx, (tag, prior) in enumerate(PRIOR_VERDICT_LINES, 1):
            rp.write_text(prior + "\n", encoding="utf-8")
            try:
                check_review(td, sha256_file(rp))
                out["refuses_prior_%02d_%s" % (idx, tag)] = False
            except GuardError:
                out["refuses_prior_%02d_%s" % (idx, tag)] = True

        rp.write_text("# Independent Readiness Review\n\n" + CLEAR_VERDICT_LINE + "\n", encoding="utf-8")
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

        try:
            check_denylist("inverse-pilot/sealed_holdout/file.npz")
            out["refuses_denylisted_path"] = False
        except GuardError:
            out["refuses_denylisted_path"] = True

        try:
            assert_firewall_zero_dem_ic(np.ones((NY, NX)) * 450.0, "s_1")
            out["refuses_non_pink_ic_firewall_f1"] = False
        except GuardError:
            out["refuses_non_pink_ic_firewall_f1"] = True

        b = SolverBudget(max_calls=8)
        for _ in range(8):
            b.consume()
        try:
            b.consume()
            out["refuses_ninth_call"] = False
        except GuardError:
            out["refuses_ninth_call"] = True
    return out


# ---------------------------------------------------------------------------
# Visualization: 8 Arm 6-Panel Plates + Suite Summary + Phone Simple Chart
# (Fixed 0-900 m relief scale, mandatory F4 banner, 0 collisions/clipping!)
# ---------------------------------------------------------------------------
def _mpl():
    os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mpl_cp113b"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    return plt, Line2D, Patch


def hillshade(z, dx=DX, az_deg=315.0, alt_deg=45.0):
    gy, gx = np.gradient(z, dx)
    az = math.radians(az_deg)
    alt = math.radians(alt_deg)
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    return np.clip(hs, 0.0, 1.0)


def _fmt_opt(val, fmt="%.3f", na="n/a"):
    v = finite_or_none(val)
    return (fmt % v) if v is not None else na


def _banner_3line():
    return BANNER.replace(" — ELDER CREEK", "\nELDER CREEK", 1).replace(" — NO POINTWISE", "\nNO POINTWISE", 1)


def _binned_sa_curve(A_m2, S_d8, mask):
    sel = mask & (A_m2 >= 0.05e6) & (S_d8 > 1.0e-4)
    if int(np.sum(sel)) < 8:
        return np.array([]), np.array([]), np.array([]), np.array([])
    a_km2 = A_m2[sel] / 1.0e6
    s_val = S_d8[sel]
    edges = np.logspace(math.log10(0.05), math.log10(max(1.0, float(np.max(a_km2)) * 1.01)), 13)
    cx, med, q25, q75 = [], [], [], []
    for i in range(len(edges) - 1):
        m = (a_km2 >= edges[i]) & (a_km2 < edges[i + 1])
        if int(np.sum(m)) >= 3:
            cx.append(math.sqrt(edges[i] * edges[i + 1]))
            med.append(float(np.median(s_val[m])))
            q25.append(float(np.percentile(s_val[m], 25.0)))
            q75.append(float(np.percentile(s_val[m], 75.0)))
    return np.asarray(cx), np.asarray(med), np.asarray(q25), np.asarray(q75)


def render_track1_arm_6panel_plate(path, arm, rec, g1_eval, real_targets):
    """Render fixed-scale 6-panel Track 1 arm plate (<= 3.5 MiB, 0 collisions):
      1. Fixed-scale simulated shaded relief (0-900 m) + gold emergent A>=2 km^2 divides + channels
      2. Fixed-scale slope map (0-1.25) + emergent catchment outline
      3. Fixed-scale static measured Elder Creek ROI (0-900 m local relief) with M_BASIN & EC_A/B
      4. Emergent Slope PDF vs measured M_BASIN, EC_SW_BASIN_A, EC_W_BASIN_B
      5. Hypsometric curve overlay vs measured targets
      6. Log-log S-A / k_sn scaling plot vs measured targets + G5 band"""
    plt, Line2D, _ = _mpl()
    pc = rec["_cache"]
    eta = pc["eta"]
    cgrad = pc["cgrad"]
    topo = pc["topo"]
    blab = pc["basin_labels"]
    um = pc["union_mask"]
    zn_em = pc["zn_em"]
    slp_em = pc["slp_em"]

    obs = real_targets["obs_25m"]
    obs_topo = real_targets["topo"]
    tmap = real_targets["targets"]
    obs_rel = obs - REAL_TARGET_ANCHORS["M_BASIN"]["z_min_m"]

    ext_sim = [0.0, (NX - 1) * DX / 1000.0, 0.0, (NY - 1) * DY / 1000.0]
    ny_o, nx_o = obs.shape
    ext_obs = [0.0, (nx_o - 1) * DX / 1000.0, 0.0, (ny_o - 1) * DY / 1000.0]
    pill = dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#CBD5E1", alpha=0.92, lw=0.7)

    fig, axes = plt.subplots(2, 3, figsize=(17.2, 11.2), dpi=135)
    fig.patch.set_facecolor("white")
    fig.text(
        0.5, 0.992, _banner_3line(), ha="center", va="top", fontsize=7.3, fontweight="bold",
        color="#7A1C1C",
        bbox=dict(boxstyle="round,pad=0.24", facecolor="#FFF2F2", edgecolor="#C44E52", lw=0.9),
    )
    em = rec["emergent"]
    fig.suptitle(
        "%s  |  Arm %d/8: %s (%s)  |  Seed %s  |  K_r=%.2e, U=%.1e, D=%.3f, dt=%.0f yr  |  Emergent>=2km2: %d (A1=%.2f km2)"
        % (
            EXEC_ATTEMPT, arm["arm_num"], arm["arm_id"], arm["arm_role"], arm["seed_id"],
            rec["K_r"], rec["uniform_U"], rec["D_hill"], rec["dt_yr"],
            em["n_emergent_ge2"], em["A_sub1_km2"],
        ),
        fontsize=9.8, fontweight="bold", y=0.934,
    )

    # Panel 1: Simulated fixed-scale shaded relief (0-900 m) + gold divides
    ax = axes[0, 0]
    hs_s = hillshade(eta, dx=DX)
    im1 = ax.imshow(eta, origin="lower", extent=ext_sim, cmap="terrain", vmin=0.0, vmax=900.0, alpha=0.84)
    ax.imshow(hs_s, origin="lower", extent=ext_sim, cmap="gray", alpha=0.28)
    if em["n_emergent_ge2"] > 0:
        for k_b in range(1, em["n_emergent_ge2"] + 1):
            ax.contour((blab == k_b).astype(float), levels=[0.5], colors=["#FFD700"],
                       linewidths=1.5, origin="lower", extent=ext_sim)
    cy, cx = np.where(topo["A_m2"] >= 0.25e6)
    if cy.size > 0:
        ax.scatter(cx * DX / 1000.0, cy * DY / 1000.0, s=0.9, c="#0B3D91", alpha=0.72, linewidths=0)
    cb1 = fig.colorbar(im1, ax=ax, fraction=0.044, pad=0.02)
    cb1.set_label("Sim eta (m, fixed 0-900)", fontsize=7.8)
    cb1.ax.tick_params(labelsize=7.2)
    ax.text(0.03, 0.96, "INFERRED FORWARD MODEL\nGold: emergent A>=2 km2", transform=ax.transAxes,
            va="top", ha="left", fontsize=6.9, fontweight="bold", color="#1B5E20",
            bbox=dict(boxstyle="round,pad=0.20", facecolor="#ECFDF5", edgecolor="#2E7D32", alpha=0.90))
    ax.set_title("1. Sim Shaded Relief (0-900 m Fixed) + Emergent Divides", fontsize=8.7, fontweight="bold")
    ax.set_xlabel("x (km)", fontsize=8)
    ax.set_ylabel("y (km)", fontsize=8)
    ax.tick_params(labelsize=7.4)

    # Panel 2: Fixed-scale slope map (0-1.25)
    ax = axes[0, 1]
    im2 = ax.imshow(cgrad, origin="lower", extent=ext_sim, cmap="inferno", vmin=0.0, vmax=1.25)
    if em["n_emergent_ge2"] > 0:
        ax.contour(um.astype(float), levels=[0.5], colors=["#00E5FF"], linewidths=1.3, origin="lower", extent=ext_sim)
    cb2 = fig.colorbar(im2, ax=ax, fraction=0.044, pad=0.02)
    cb2.set_label("|grad eta| (m/m, 0-1.25)", fontsize=7.8)
    cb2.ax.tick_params(labelsize=7.2)
    ax.text(0.03, 0.96, "s50=%s  s90=%s\n4nb>Sc=%d" % (
        _fmt_opt(em["s50"], "%.3f"), _fmt_opt(em["s90"], "%.3f"),
        int(rec["steep_slope_guard"]["n_4nb_gt_Sc_eff"]),
    ), transform=ax.transAxes, va="top", ha="left", fontsize=7.0, fontweight="bold", bbox=pill)
    ax.set_title("2. Central-Diff Slope (0-1.25 Fixed) + M_EMERGENT_GE2", fontsize=8.7, fontweight="bold")
    ax.set_xlabel("x (km)", fontsize=8)
    ax.set_ylabel("y (km)", fontsize=8)
    ax.tick_params(labelsize=7.4)

    # Panel 3: Static Measured Real Target (shared 0-900 m local relief scale!)
    ax = axes[0, 2]
    hs_o = hillshade(obs, dx=DX)
    im3 = ax.imshow(obs_rel, origin="lower", extent=ext_obs, cmap="terrain", vmin=0.0, vmax=900.0, alpha=0.84)
    ax.imshow(hs_o, origin="lower", extent=ext_obs, cmap="gray", alpha=0.28)
    ax.contour(tmap["M_BASIN"]["mask"].astype(float), levels=[0.5], colors=["#00E5FF"], linewidths=1.4, origin="lower", extent=ext_obs)
    ax.contour(tmap["EC_SW_BASIN_A"]["mask"].astype(float), levels=[0.5], colors=["#76FF03"], linewidths=1.4, origin="lower", extent=ext_obs)
    ax.contour(tmap["EC_W_BASIN_B"]["mask"].astype(float), levels=[0.5], colors=["#FF4081"], linewidths=1.4, origin="lower", extent=ext_obs)
    cb3 = fig.colorbar(im3, ax=ax, fraction=0.044, pad=0.02)
    cb3.set_label("3DEP relief (m, fixed 0-900)", fontsize=7.8)
    cb3.ax.tick_params(labelsize=7.2)
    ax.text(0.03, 0.96, "MEASURED 3DEP 25m (STATIC DEV_ONLY)\nCyan: M_BASIN | Lime: EC_A | Pink: EC_B",
            transform=ax.transAxes, va="top", ha="left", fontsize=6.6, fontweight="bold", color="#0C4A6E",
            bbox=dict(boxstyle="round,pad=0.20", facecolor="#F0F9FF", edgecolor="#0284C7", alpha=0.92))
    ax.set_title("3. Static Measured Real Target (Shared 0-900 m Scale)", fontsize=8.7, fontweight="bold")
    ax.set_xlabel("Easting rel. (km)", fontsize=8)
    ax.set_ylabel("Northing rel. (km)", fontsize=8)
    ax.tick_params(labelsize=7.4)

    # Panel 4: Slope PDF Overlay
    ax = axes[1, 0]
    bins = np.linspace(0.0, 1.30, 45)
    sim_slp_plot = slp_em if slp_em.size > 0 else cgrad[1:-1, 1:-1].ravel()
    sim_lbl = "Sim M_EMERGENT_GE2" if slp_em.size > 0 else "Sim Interior (n_em=0)"
    h_sim, _ = np.histogram(sim_slp_plot, bins=bins, density=True)
    h_mb, _ = np.histogram(tmap["M_BASIN"]["slope"], bins=bins, density=True)
    h_ea, _ = np.histogram(tmap["EC_SW_BASIN_A"]["slope"], bins=bins, density=True)
    h_eb, _ = np.histogram(tmap["EC_W_BASIN_B"]["slope"], bins=bins, density=True)
    bc = 0.5 * (bins[:-1] + bins[1:])
    ax.fill_between(bc, 0.0, h_sim, color="#1F4E79", alpha=0.22)
    ax.plot(bc, h_sim, color="#1F4E79", lw=2.0, label=sim_lbl)
    ax.plot(bc, h_mb, color="#C0392B", lw=1.6, label="Real M_BASIN")
    ax.plot(bc, h_ea, color="#2E7D32", lw=1.5, ls="--", label="Real EC_SW_BASIN_A")
    ax.plot(bc, h_eb, color="#7B1FA2", lw=1.4, ls=":", label="Real EC_W_BASIN_B")
    ax.axvline(1.25, color="#555555", ls="-.", lw=1.0, label="S_crit=1.25")
    ymax_p4 = max(float(np.max(h_sim)), float(np.max(h_mb)), float(np.max(h_ea)), float(np.max(h_eb)), 1.0)
    ax.set_ylim(0.0, ymax_p4 * 1.34)
    ax.set_xlim(0.0, 1.30)
    w1_mb_s = rec["wasserstein_vs_real"]["M_BASIN"]["W1_slope"]
    w1_ab_s = rec["wasserstein_vs_real"]["EC_NEIGHBORS_AB"]["W1_slope"]
    ax.text(0.97, 0.96, "W1(M_BASIN)=%s\nW1(EC_AB)=%s" % (
        _fmt_opt(w1_mb_s, "%.4f"), _fmt_opt(w1_ab_s, "%.4f"),
    ), transform=ax.transAxes, ha="right", va="top", fontsize=7.0, fontweight="bold", bbox=pill)
    ax.legend(loc="upper left", fontsize=6.5, framealpha=0.90)
    ax.set_title("4. Emergent Slope PDF vs Real Coast Range Targets", fontsize=8.7, fontweight="bold")
    ax.set_xlabel("|grad z| (m/m)", fontsize=8)
    ax.set_ylabel("Density", fontsize=8)
    ax.grid(True, alpha=0.25)
    ax.tick_params(labelsize=7.4)

    # Panel 5: Hypsometric Curve Overlay
    ax = axes[1, 1]
    qs = np.linspace(0.0, 1.0, 101)
    if zn_em.size > 0:
        a_sim = np.array([float(np.mean(zn_em >= q)) for q in qs])
        ax.plot(a_sim, qs, color="#1F4E79", lw=2.2, label="Sim M_EMERGENT_GE2 (HI=%s)" % _fmt_opt(em["HI"], "%.3f"))
    for tn, col, ls in (
        ("M_BASIN", "#C0392B", "-"),
        ("EC_SW_BASIN_A", "#2E7D32", "--"),
        ("EC_W_BASIN_B", "#7B1FA2", ":"),
    ):
        a_r = np.array([float(np.mean(tmap[tn]["z_norm"] >= q)) for q in qs])
        ax.plot(a_r, qs, color=col, lw=1.6, ls=ls, label="Real %s (HI=%.3f)" % (tn, REAL_TARGET_ANCHORS[tn]["HI"]))
    w1_mb_z = rec["wasserstein_vs_real"]["M_BASIN"]["W1_znorm"]
    w1_ab_z = rec["wasserstein_vs_real"]["EC_NEIGHBORS_AB"]["W1_znorm"]
    ax.text(0.03, 0.05, "W1(M_BASIN)=%s (<=0.10)\nW1(EC_AB)=%s (<=0.14)" % (
        _fmt_opt(w1_mb_z, "%.4f"), _fmt_opt(w1_ab_z, "%.4f"),
    ), transform=ax.transAxes, ha="left", va="bottom", fontsize=7.0, fontweight="bold", bbox=pill)
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.04)
    ax.legend(loc="upper right", fontsize=6.5, framealpha=0.90)
    ax.set_title("5. Hypsometric Curve (Per-Catchment z_norm)", fontsize=8.7, fontweight="bold")
    ax.set_xlabel("Area fraction above z_norm (a/A)", fontsize=8)
    ax.set_ylabel("Normalized elevation z_norm", fontsize=8)
    ax.grid(True, alpha=0.25)
    ax.tick_params(labelsize=7.4)

    # Panel 6: Log-log S-A / k_sn Scaling
    ax = axes[1, 2]
    a_ref = np.logspace(math.log10(0.05), math.log10(15.0), 60)
    ax.fill_between(a_ref, 85.0 / np.sqrt(a_ref * 1.0e6), 155.0 / np.sqrt(a_ref * 1.0e6),
                    color="#D5F5E3", alpha=0.45, label="G5 k_sn [85, 155] m")
    if em["n_emergent_ge2"] > 0:
        cx_s, m_s, q25_s, q75_s = _binned_sa_curve(topo["A_m2"], topo["S_d8"], um)
        if cx_s.size > 0:
            ax.fill_between(cx_s, q25_s, q75_s, color="#1F4E79", alpha=0.20)
            ax.plot(cx_s, m_s, "-o", color="#1F4E79", lw=2.0, ms=4.0, label="Sim M_EMERGENT_GE2")
    for tn, col, ls in (("M_BASIN", "#C0392B", "-"), ("EC_SW_BASIN_A", "#2E7D32", "--")):
        cx_r, m_r, _, _ = _binned_sa_curve(obs_topo["A_m2"], obs_topo["S_d8"], tmap[tn]["mask"])
        if cx_r.size > 0:
            ax.plot(cx_r, m_r, ls, color=col, lw=1.6, label="Real %s" % tn)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(0.045, 18.0)
    ax.set_ylim(5.0e-3, 1.5)
    ax.text(0.03, 0.05, "k_sn(0.50)=%s m  theta=%s\nDd=%s km/km2  2*EDT=%s m" % (
        _fmt_opt(em["k_sn_050_m"], "%.1f"), _fmt_opt(em["theta"], "%.3f"),
        _fmt_opt(em["Dd_km_per_km2"], "%.2f"), _fmt_opt(em["valley_2edt_med_m"], "%.0f"),
    ), transform=ax.transAxes, ha="left", va="bottom", fontsize=6.9, fontweight="bold", bbox=pill)
    ax.legend(loc="upper right", fontsize=6.5, framealpha=0.90)
    ax.set_title("6. Along-D8 Channel Slope-Area (S_d8 vs A_d8)", fontsize=8.7, fontweight="bold")
    ax.set_xlabel("Drainage area A_d8 (km^2)", fontsize=8)
    ax.set_ylabel("D8 slope S_d8 (m/m)", fontsize=8)
    ax.grid(True, which="both", alpha=0.22)
    ax.tick_params(labelsize=7.4)

    sinfo = rec.get("snap_info") or {}
    snap_str = (
        ("401snaps parity=%.1e/%.1e m" % (
            sinfo.get("snap_terminal_eta_max_diff_m", float("nan")),
            sinfo.get("snap_terminal_H_max_diff_m", float("nan")),
        )) if arm["expected_snaps"] > 0 else "snaps=0"
    )
    hyg = rec["hygiene"]
    footer = (
        "G1=%s | %s | R_sub1=%s m | p95-p05=%s m | HI=%s | s50=%s s90=%s | Dd=%s | 2EDT=%s m | "
        "k_sn=%s m | theta=%s | E_iso=%s | beta2D=%s"
        % (
            "PASS" if g1_eval["pass"] else "FAIL", snap_str,
            _fmt_opt(em["R_sub1_m"], "%.1f"), _fmt_opt(em["p95_minus_p05_m"], "%.1f"),
            _fmt_opt(em["HI"], "%.3f"), _fmt_opt(em["s50"], "%.3f"), _fmt_opt(em["s90"], "%.3f"),
            _fmt_opt(em["Dd_km_per_km2"], "%.2f"), _fmt_opt(em["valley_2edt_med_m"], "%.0f"),
            _fmt_opt(em["k_sn_050_m"], "%.1f"), _fmt_opt(em["theta"], "%.3f"),
            _fmt_opt(hyg["E_grid_iso"], "%.3f"), _fmt_opt(hyg["psd_beta_2d_200_1000"], "%.2f"),
        )
    )
    fig.text(
        0.5, 0.012, footer, ha="center", va="bottom", fontsize=7.4, family="monospace",
        bbox=dict(boxstyle="round,pad=0.26", facecolor="#F4F6F9", edgecolor="#B8C4D4", lw=0.8),
    )
    fig.subplots_adjust(left=0.052, right=0.962, top=0.884, bottom=0.082, wspace=0.27, hspace=0.29)
    fig.savefig(path, dpi=135)
    plt.close(fig)
    os.chmod(path, 0o644)


def render_suite_summary_png(path, arm_records, eval_res):
    """Render 6-panel 8-arm suite summary PNG (<= 3.5 MiB, dynamic y-headroom, 0 collisions)."""
    plt, _, _ = _mpl()
    by_id = {r["arm_id"]: r for r in arm_records}
    ids = [a["arm_id"] for a in ARMS]
    short_lbls = ["P1", "P2", "P3", "P1-DT", "KLO", "KHI", "NC-U0", "NC-DL"]
    xs = np.arange(len(ids), dtype=np.float64)
    bar_cols = ["#1F4E79", "#2B6CB0", "#3B82F6", "#0D9488", "#B45309", "#D97706", "#64748B", "#DC2626"]
    pill = dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#CBD5E1", alpha=0.92, lw=0.65)

    fig, axes = plt.subplots(2, 3, figsize=(17.0, 10.6), dpi=135)
    fig.patch.set_facecolor("white")
    fig.text(
        0.5, 0.992, _banner_3line(), ha="center", va="top", fontsize=7.3, fontweight="bold",
        color="#7A1C1C",
        bbox=dict(boxstyle="round,pad=0.24", facecolor="#FFF2F2", edgecolor="#C44E52", lw=0.9),
    )
    fig.suptitle(
        "CP113 / ATT-113-C Revised Track 1 (8 Arms, Unmodified E0_LOCKED)  |  Gates: %d/%d PASS  |  Verdict: %s (%s)"
        % (eval_res["n_gates_passed"], eval_res["n_gates_total"], eval_res["verdict"], eval_res["branch"]),
        fontsize=10.3, fontweight="bold", y=0.932,
    )

    def _vals(fn):
        return [fn(by_id[i]) if i in by_id and by_id[i].get("finite_ok") else np.nan for i in ids]

    # 1. Largest Emergent Basin Relief R_sub1 (m)
    ax = axes[0, 0]
    r_vals = _vals(lambda r: r["emergent"]["R_sub1_m"])
    ax.axhspan(500.0, 920.0, color="#D5F5E3", alpha=0.50, label="G5 [500, 920] m")
    ax.axhline(REAL_TARGET_ANCHORS["M_BASIN"]["relief_m"], color="#C0392B", ls="-", lw=1.2, label="M_BASIN (864 m)")
    ax.axhline(REAL_TARGET_ANCHORS["EC_SW_BASIN_A"]["relief_m"], color="#2E7D32", ls="--", lw=1.2, label="EC_A (682 m)")
    ax.axhline(REAL_TARGET_ANCHORS["EC_W_BASIN_B"]["relief_m"], color="#7B1FA2", ls=":", lw=1.2, label="EC_B (502 m)")
    ax.bar(xs, r_vals, color=bar_cols, width=0.62)
    ymax1 = max([960.0] + [v for v in r_vals if np.isfinite(v)]) * 1.16
    ax.set_ylim(0.0, ymax1)
    ax.set_xticks(xs); ax.set_xticklabels(short_lbls, fontsize=8.0)
    ax.set_ylabel("R_sub1 (m)", fontsize=8.5)
    ax.set_title("1. Largest Emergent Basin Relief R_sub1 (A>=3 km2)", fontsize=9.0, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper right", fontsize=6.4, ncol=2, framealpha=0.90)

    # 2. Channel Steepness k_sn(0.50)
    ax = axes[0, 1]
    k_vals = _vals(lambda r: r["emergent"]["k_sn_050_m"] if r["emergent"]["k_sn_050_m"] is not None else 0.0)
    ax.axhspan(85.0, 155.0, color="#D5F5E3", alpha=0.50, label="G5 [85, 155] m")
    ax.axhline(REAL_TARGET_ANCHORS["M_BASIN"]["k_sn_050_m"], color="#C0392B", ls="-", lw=1.2, label="M_BASIN (123 m)")
    ax.axhline(REAL_TARGET_ANCHORS["EC_SW_BASIN_A"]["k_sn_050_m"], color="#2E7D32", ls="--", lw=1.2, label="EC_A (104 m)")
    ax.axhline(REAL_TARGET_ANCHORS["EC_W_BASIN_B"]["k_sn_050_m"], color="#7B1FA2", ls=":", lw=1.2, label="EC_B (90 m)")
    ax.bar(xs, k_vals, color=bar_cols, width=0.62)
    ymax2 = max([175.0] + [v for v in k_vals if np.isfinite(v)]) * 1.22
    ax.set_ylim(0.0, ymax2)
    ax.set_xticks(xs); ax.set_xticklabels(short_lbls, fontsize=8.0)
    ax.set_ylabel("k_sn(0.50) (m)", fontsize=8.5)
    ax.set_title("2. Along-D8 Channel Steepness k_sn(0.50) & [KLO, KHI]", fontsize=9.0, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper right", fontsize=6.4, ncol=2, framealpha=0.90)

    # 3. Wasserstein W1 vs M_BASIN & EC_NEIGHBORS_AB
    ax = axes[0, 2]
    w_mb_z = _vals(lambda r: r["wasserstein_vs_real"]["M_BASIN"]["W1_znorm"] if r["wasserstein_vs_real"]["M_BASIN"]["W1_znorm"] is not None else np.nan)
    w_mb_s = _vals(lambda r: r["wasserstein_vs_real"]["M_BASIN"]["W1_slope"] if r["wasserstein_vs_real"]["M_BASIN"]["W1_slope"] is not None else r["interior_secondary"]["W1_slope_interior_vs_M_BASIN"])
    w_ab_s = _vals(lambda r: r["wasserstein_vs_real"]["EC_NEIGHBORS_AB"]["W1_slope"] if r["wasserstein_vs_real"]["EC_NEIGHBORS_AB"]["W1_slope"] is not None else np.nan)
    ax.bar(xs - 0.24, w_mb_z, width=0.22, color="#1F4E79", label="W1(z_norm vs M_BASIN <=0.10)")
    ax.bar(xs, w_mb_s, width=0.22, color="#C0392B", label="W1(slope vs M_BASIN <=0.10)")
    ax.bar(xs + 0.24, w_ab_s, width=0.22, color="#2E7D32", label="W1(slope vs EC_AB <=0.09)")
    ax.axhline(0.10, color="#C0392B", ls="--", lw=1.2)
    ax.axhline(0.35, color="#64748B", ls=":", lw=1.1, label="NC-U0 >0.35")
    ymax3 = max([0.42] + [v for v in (w_mb_z + w_mb_s + w_ab_s) if v is not None and np.isfinite(v)]) * 1.30
    ax.set_ylim(0.0, ymax3)
    ax.set_xticks(xs); ax.set_xticklabels(short_lbls, fontsize=8.0)
    ax.set_ylabel("1D Wasserstein W1", fontsize=8.5)
    ax.set_title("3. Distributional Match W1 (z_norm & Slope)", fontsize=9.0, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper left", fontsize=6.2, ncol=2, framealpha=0.90)

    # 4. Slope Quantiles s50 & s90
    ax = axes[1, 0]
    s50_v = _vals(lambda r: r["emergent"]["s50"] if r["emergent"]["s50"] is not None else r["interior_secondary"]["s50_interior"])
    s90_v = _vals(lambda r: r["emergent"]["s90"] if r["emergent"]["s90"] is not None else r["interior_secondary"]["s90_interior"])
    ax.axhspan(0.36, 0.56, color="#DBEAFE", alpha=0.45, label="G5 s50 [0.36,0.56]")
    ax.axhspan(0.54, 0.82, color="#D5F5E3", alpha=0.42, label="G5 s90 [0.54,0.82]")
    ax.axhline(0.85, color="#DC2626", ls="--", lw=1.2, label="DLOW s90>0.85")
    ax.bar(xs - 0.18, s50_v, width=0.34, color="#1F4E79", label="s50")
    ax.bar(xs + 0.18, s90_v, width=0.34, color="#D97706", label="s90")
    ymax4 = max([0.98] + [v for v in (s50_v + s90_v) if v is not None and np.isfinite(v)]) * 1.22
    ax.set_ylim(0.0, ymax4)
    ax.set_xticks(xs); ax.set_xticklabels(short_lbls, fontsize=8.0)
    ax.set_ylabel("Central-Diff Slope (m/m)", fontsize=8.5)
    ax.set_title("4. Emergent Slope Quantiles s50 & s90", fontsize=9.0, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper left", fontsize=6.3, ncol=2, framealpha=0.90)

    # 5. Drainage Density Dd (km/km^2)
    ax = axes[1, 1]
    dd_v = _vals(lambda r: r["emergent"]["Dd_km_per_km2"] if r["emergent"]["Dd_km_per_km2"] is not None else r["interior_secondary"]["Dd_interior_km_per_km2"])
    ax.axhspan(1.65, 2.35, color="#D5F5E3", alpha=0.50, label="G5 Dd [1.65, 2.35]")
    ax.axhline(2.60, color="#DC2626", ls="--", lw=1.2, label="DLOW Dd > 2.60")
    ax.axhline(REAL_TARGET_ANCHORS["M_BASIN"]["Dd_km_per_km2"], color="#C0392B", ls=":", lw=1.2, label="M_BASIN (2.01)")
    ax.bar(xs, dd_v, color=bar_cols, width=0.62)
    ymax5 = max([2.85] + [v for v in dd_v if v is not None and np.isfinite(v)]) * 1.20
    ax.set_ylim(0.0, ymax5)
    ax.set_xticks(xs); ax.set_xticklabels(short_lbls, fontsize=8.0)
    ax.set_ylabel("Dd (km / km^2)", fontsize=8.5)
    ax.set_title("5. Emergent Drainage Density Dd (A >= 0.10 km2)", fontsize=9.0, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper left", fontsize=6.4, ncol=2, framealpha=0.90)

    # 6. Spectral Hygiene E_grid_iso + G3/G4 Summary Pill
    ax = axes[1, 2]
    iso_v = _vals(lambda r: r["hygiene"]["E_grid_iso"])
    fl_v = _vals(lambda r: r["hygiene"]["flute_4_8_excess"])
    ax.bar(xs - 0.18, iso_v, width=0.34, color="#7C3AED", label="E_grid_iso (<=1.45)")
    ax.bar(xs + 0.18, fl_v, width=0.34, color="#0D9488", label="flute_4_8 (<=2.00)")
    ax.axhline(1.45, color="#C0392B", ls="--", lw=1.2, label="E_iso <= 1.45")
    ax.axhline(2.00, color="#0F766E", ls=":", lw=1.2, label="flute <= 2.00")
    ymax6 = max([2.35] + [v for v in (iso_v + fl_v) if v is not None and np.isfinite(v)]) * 1.30
    ax.set_ylim(0.0, ymax6)
    ax.set_xticks(xs); ax.set_xticklabels(short_lbls, fontsize=8.0)
    ax.set_ylabel("Spectral Ratio", fontsize=8.5)
    ax.set_title("6. Spectral Hygiene (E_grid_iso & flute_4_8)", fontsize=9.0, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper left", fontsize=6.3, ncol=2, framealpha=0.90)
    g3_max = eval_res["G3_detail"]["max_rel_drift"]
    g4_max = eval_res["G4_detail"]["max_cv"]
    ax.text(0.98, 0.96, "G3 dt/2 max=%s%%\nG4 3-seed CV=%s%%" % (
        _fmt_opt(None if g3_max is None else g3_max * 100.0, "%.2f"),
        _fmt_opt(None if g4_max is None else g4_max * 100.0, "%.2f"),
    ), transform=ax.transAxes, ha="right", va="top", fontsize=6.9, fontweight="bold", bbox=pill, zorder=10)

    footer = (
        "Gates G1..G6: %s  |  Bracket Spans G5: %s  |  Separate Ledger: %s (8 rows)  |  ZERO RMSE/F1"
        % (
            " ".join("%s=%s" % (k, "PASS" if eval_res["gates"][k] else "FAIL") for k in MECE_GATE_KEYS),
            "YES" if eval_res["bracket_spans_G5"] else "NO",
            LEDGER_CSV_NAME,
        )
    )
    fig.text(
        0.5, 0.012, footer, ha="center", va="bottom", fontsize=7.6, family="monospace",
        bbox=dict(boxstyle="round,pad=0.26", facecolor="#F4F6F9", edgecolor="#B8C4D4", lw=0.8),
    )
    fig.subplots_adjust(left=0.052, right=0.975, top=0.880, bottom=0.082, wspace=0.23, hspace=0.31)
    fig.savefig(path, dpi=135)
    plt.close(fig)
    os.chmod(path, 0o644)


def render_simple_chart_png(path, arm_records, eval_res):
    """Render phone-readable 3x2 portrait simple chart comparing all 8 arms against fixed measured
    real Coast Range targets (M_BASIN, EC_SW_BASIN_A, EC_W_BASIN_B), dynamic y-headroom, 0 occlusion."""
    plt, Line2D, Patch = _mpl()
    by_id = {r["arm_id"]: r for r in arm_records}
    ids = [a["arm_id"] for a in ARMS]
    x_lbls = ["P1\ns1", "P2\ns2", "P3\ns3", "P1\ndt/2", "KLO\nstiff", "KHI\nsoft", "NC\nU=0", "NC\nDlow"]
    xs = np.arange(len(ids), dtype=np.float64)
    cols = ["#1F4E79", "#2B6CB0", "#3B82F6", "#0D9488", "#B45309", "#D97706", "#64748B", "#DC2626"]
    pill = dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#CBD5E1", alpha=0.94, lw=0.7)

    fig, axes = plt.subplots(3, 2, figsize=(12.0, 15.6), dpi=140)
    fig.patch.set_facecolor("white")
    fig.text(
        0.5, 0.993, _banner_3line(), ha="center", va="top", fontsize=7.1, fontweight="bold",
        color="#7A1C1C",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFF2F2", edgecolor="#C44E52", lw=0.95),
    )
    fig.suptitle(
        "CP113 Near-Flat Coast Range Benchmark (8 Arms vs Fixed Measured Real Targets)",
        fontsize=11.8, fontweight="bold", y=0.935,
    )

    top_handles = [
        Patch(facecolor="#D5F5E3", edgecolor="#2E7D32", label="Preregistered G5 Target Band"),
        Line2D([0], [0], color="#C0392B", lw=2.0, label="Measured M_BASIN (16.9 km2, DEV_ONLY)"),
        Line2D([0], [0], color="#2E7D32", lw=1.8, ls="--", label="Measured EC_SW_BASIN_A (7.6 km2)"),
        Line2D([0], [0], color="#7B1FA2", lw=1.8, ls=":", label="Measured EC_W_BASIN_B (3.2 km2)"),
    ]
    fig.legend(handles=top_handles, loc="upper center", bbox_to_anchor=(0.5, 0.912),
               ncol=2, fontsize=8.8, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")

    def _vals(fn):
        return [fn(by_id[i]) if i in by_id and by_id[i].get("finite_ok") else np.nan for i in ids]

    # 1. Relief R_sub1 (m)
    ax = axes[0, 0]
    rv = _vals(lambda r: r["emergent"]["R_sub1_m"])
    ax.axhspan(500.0, 920.0, color="#D5F5E3", alpha=0.55)
    ax.axhline(REAL_TARGET_ANCHORS["M_BASIN"]["relief_m"], color="#C0392B", lw=1.8)
    ax.axhline(REAL_TARGET_ANCHORS["EC_SW_BASIN_A"]["relief_m"], color="#2E7D32", ls="--", lw=1.6)
    ax.axhline(REAL_TARGET_ANCHORS["EC_W_BASIN_B"]["relief_m"], color="#7B1FA2", ls=":", lw=1.6)
    ax.bar(xs, rv, color=cols, width=0.64)
    ymax = max([960.0] + [v for v in rv if np.isfinite(v)]) * 1.18
    ax.set_ylim(0.0, ymax)
    ax.text(0.98, 0.94, "G5: [500, 920] m", transform=ax.transAxes, ha="right", va="top", fontsize=8.4, fontweight="bold", color="#1B5E20", bbox=pill, zorder=10)
    ax.set_xticks(xs); ax.set_xticklabels(x_lbls, fontsize=8.4)
    ax.set_ylabel("R_sub1 (m)", fontsize=10.2, fontweight="bold")
    ax.set_title("1. Largest Emergent Basin Relief (R_sub1)", fontsize=10.8, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.28)

    # 2. Channel Steepness k_sn(0.50)
    ax = axes[0, 1]
    kv = _vals(lambda r: r["emergent"]["k_sn_050_m"] if r["emergent"]["k_sn_050_m"] is not None else 0.0)
    ax.axhspan(85.0, 155.0, color="#D5F5E3", alpha=0.55)
    ax.axhline(REAL_TARGET_ANCHORS["M_BASIN"]["k_sn_050_m"], color="#C0392B", lw=1.8)
    ax.axhline(REAL_TARGET_ANCHORS["EC_SW_BASIN_A"]["k_sn_050_m"], color="#2E7D32", ls="--", lw=1.6)
    ax.axhline(REAL_TARGET_ANCHORS["EC_W_BASIN_B"]["k_sn_050_m"], color="#7B1FA2", ls=":", lw=1.6)
    ax.bar(xs, kv, color=cols, width=0.64)
    ymax = max([175.0] + [v for v in kv if np.isfinite(v)]) * 1.22
    ax.set_ylim(0.0, ymax)
    ax.text(0.98, 0.94, "G5: [85, 155] m", transform=ax.transAxes, ha="right", va="top", fontsize=8.4, fontweight="bold", color="#1B5E20", bbox=pill, zorder=10)
    ax.set_xticks(xs); ax.set_xticklabels(x_lbls, fontsize=8.4)
    ax.set_ylabel("k_sn(0.50) (m)", fontsize=10.2, fontweight="bold")
    ax.set_title("2. Channel Steepness k_sn(0.50) & [KLO, KHI]", fontsize=10.8, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.28)

    # 3. Slope Match W1(slope) vs M_BASIN & EC_NEIGHBORS_AB
    ax = axes[1, 0]
    ws_mb = _vals(lambda r: r["wasserstein_vs_real"]["M_BASIN"]["W1_slope"] if r["wasserstein_vs_real"]["M_BASIN"]["W1_slope"] is not None else r["interior_secondary"]["W1_slope_interior_vs_M_BASIN"])
    ws_ab = _vals(lambda r: r["wasserstein_vs_real"]["EC_NEIGHBORS_AB"]["W1_slope"] if r["wasserstein_vs_real"]["EC_NEIGHBORS_AB"]["W1_slope"] is not None else np.nan)
    ax.axhspan(0.0, 0.09, color="#D5F5E3", alpha=0.55)
    ax.axhline(0.10, color="#C0392B", ls="--", lw=1.5)
    ax.axhline(0.35, color="#64748B", ls=":", lw=1.4)
    ax.bar(xs - 0.18, ws_mb, width=0.34, color="#C0392B", label="vs M_BASIN (<=0.10)")
    ax.bar(xs + 0.18, ws_ab, width=0.34, color="#2E7D32", label="vs EC_AB (<=0.09)")
    ymax = max([0.42] + [v for v in (ws_mb + ws_ab) if v is not None and np.isfinite(v)]) * 1.25
    ax.set_ylim(0.0, ymax)
    ax.legend(loc="upper left", fontsize=8.0, framealpha=0.92)
    ax.text(0.98, 0.94, "NC-U0 > 0.35", transform=ax.transAxes, ha="right", va="top", fontsize=8.2, fontweight="bold", color="#475569", bbox=pill, zorder=10)
    ax.set_xticks(xs); ax.set_xticklabels(x_lbls, fontsize=8.4)
    ax.set_ylabel("W1(slope)", fontsize=10.2, fontweight="bold")
    ax.set_title("3. Slope Distribution Match W1(slope)", fontsize=10.8, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.28)

    # 4. Hypsometry Match W1(z_norm) vs M_BASIN & EC_NEIGHBORS_AB
    ax = axes[1, 1]
    wz_mb = _vals(lambda r: r["wasserstein_vs_real"]["M_BASIN"]["W1_znorm"] if r["wasserstein_vs_real"]["M_BASIN"]["W1_znorm"] is not None else np.nan)
    wz_ab = _vals(lambda r: r["wasserstein_vs_real"]["EC_NEIGHBORS_AB"]["W1_znorm"] if r["wasserstein_vs_real"]["EC_NEIGHBORS_AB"]["W1_znorm"] is not None else np.nan)
    ax.axhspan(0.0, 0.10, color="#D5F5E3", alpha=0.55)
    ax.axhline(0.10, color="#C0392B", ls="--", lw=1.5)
    ax.axhline(0.14, color="#2E7D32", ls=":", lw=1.5)
    ax.bar(xs - 0.18, wz_mb, width=0.34, color="#1F4E79", label="vs M_BASIN (<=0.10)")
    ax.bar(xs + 0.18, wz_ab, width=0.34, color="#0D9488", label="vs EC_AB (<=0.14)")
    ymax = max([0.22] + [v for v in (wz_mb + wz_ab) if v is not None and np.isfinite(v)]) * 1.28
    ax.set_ylim(0.0, ymax)
    ax.legend(loc="upper left", fontsize=8.0, framealpha=0.92)
    ax.text(0.98, 0.94, "M<=0.10 | AB<=0.14", transform=ax.transAxes, ha="right", va="top", fontsize=8.2, fontweight="bold", color="#1B5E20", bbox=pill, zorder=10)
    ax.set_xticks(xs); ax.set_xticklabels(x_lbls, fontsize=8.4)
    ax.set_ylabel("W1(z_norm)", fontsize=10.2, fontweight="bold")
    ax.set_title("4. Hypsometry Match W1(z_norm)", fontsize=10.8, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.28)

    # 5. Dissection Dd (km/km^2)
    ax = axes[2, 0]
    ddv = _vals(lambda r: r["emergent"]["Dd_km_per_km2"] if r["emergent"]["Dd_km_per_km2"] is not None else r["interior_secondary"]["Dd_interior_km_per_km2"])
    ax.axhspan(1.65, 2.35, color="#D5F5E3", alpha=0.55)
    ax.axhline(REAL_TARGET_ANCHORS["M_BASIN"]["Dd_km_per_km2"], color="#C0392B", lw=1.6)
    ax.axhline(REAL_TARGET_ANCHORS["EC_SW_BASIN_A"]["Dd_km_per_km2"], color="#2E7D32", ls="--", lw=1.5)
    ax.axhline(2.60, color="#DC2626", ls="-.", lw=1.5)
    ax.bar(xs, ddv, color=cols, width=0.64)
    ymax = max([2.90] + [v for v in ddv if v is not None and np.isfinite(v)]) * 1.20
    ax.set_ylim(0.0, ymax)
    ax.text(0.98, 0.94, "G5: [1.65, 2.35] | DLOW>2.60", transform=ax.transAxes, ha="right", va="top", fontsize=8.1, fontweight="bold", color="#1B5E20", bbox=pill, zorder=10)
    ax.set_xticks(xs); ax.set_xticklabels(x_lbls, fontsize=8.4)
    ax.set_ylabel("Dd (km/km^2)", fontsize=10.2, fontweight="bold")
    ax.set_title("5. Emergent Drainage Density Dd (A >= 0.10 km2)", fontsize=10.8, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.28)

    # 6. Stability Check: G3 dt/2 Drifts & G4 3-Seed CVs (all <= 10.0%)
    ax = axes[2, 1]
    g3m = eval_res["G3_detail"]["gating_6_metrics"]
    g4c = eval_res["G4_detail"]["ensemble_cvs"]
    m_keys = ("R_sub1_m", "HI", "s50", "s90", "Dd_km_per_km2", "k_sn_050_m")
    m_lbls = ["R_sub1", "HI", "s50", "s90", "Dd", "k_sn"]
    bx = np.arange(len(m_keys), dtype=np.float64)
    d3 = [(g3m[k]["rel_drift"] * 100.0 if g3m[k]["rel_drift"] is not None else np.nan) for k in m_keys]
    d4 = [(g4c[k]["cv"] * 100.0 if (k in g4c and g4c[k]["cv"] is not None) else np.nan) for k in m_keys]
    ax.axhspan(0.0, 10.0, color="#D5F5E3", alpha=0.45)
    ax.axhline(10.0, color="#C0392B", ls="--", lw=1.6)
    ax.bar(bx - 0.18, d3, width=0.34, color="#0D9488", label="G3 dt/2 drift (%)")
    ax.bar(bx + 0.18, d4, width=0.34, color="#1F4E79", label="G4 3-seed CV (%)")
    ymax = max([12.5] + [v for v in (d3 + d4) if np.isfinite(v)]) * 1.24
    ax.set_ylim(0.0, ymax)
    ax.legend(loc="upper left", fontsize=8.0, framealpha=0.92)
    ax.text(0.98, 0.94, "Cap <= 10.0%", transform=ax.transAxes, ha="right", va="top", fontsize=8.4, fontweight="bold", color="#922B21", bbox=pill, zorder=10)
    ax.set_xticks(bx); ax.set_xticklabels(m_lbls, fontsize=8.8)
    ax.set_ylabel("Drift / CV (%)", fontsize=10.2, fontweight="bold")
    ax.set_title("6. Stability: dt/2 Convergence (G3) & 3-Seed CV (G4)", fontsize=10.8, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.28)

    footer = (
        "CP113 / ATT-113-C (%s): %d/%d Gates PASS  |  Verdict: %s (%s)\n"
        "Separate Ledger: %s (8 rows)  |  CP112 5/6 & CP111 12/13 & CP108-109 41-Trial CSVs Untouched"
        % (
            PROTOCOL_ID, eval_res["n_gates_passed"], eval_res["n_gates_total"],
            eval_res["verdict"], eval_res["branch"], LEDGER_CSV_NAME,
        )
    )
    fig.text(
        0.5, 0.011, footer, ha="center", va="bottom", fontsize=8.2, family="monospace",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#F4F6F9", edgecolor="#B8C4D4", lw=0.9),
    )
    fig.subplots_adjust(left=0.082, right=0.968, top=0.860, bottom=0.072, wspace=0.24, hspace=0.35)
    fig.savefig(path, dpi=140)
    plt.close(fig)
    os.chmod(path, 0o644)


# ---------------------------------------------------------------------------
# I/O helpers, dedicated 8-row CSV writer & causally isolated execute_arms
# ---------------------------------------------------------------------------
def _write_bytes(path, data):
    path = Path(path)
    path.write_bytes(data)
    os.chmod(path, 0o644)


def _write_csv_rows(path, cols, rows):
    path = Path(path)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    os.chmod(path, 0o644)


def _dir_bytes(d):
    return sum(p.stat().st_size for p in Path(d).rglob("*") if p.is_file())


def _build_ledger_csv_row(arm, rec, g1_eval, g5_eval, verdict_str, branch_str):
    diag = rec.get("diag") or {}
    clos = rec.get("solid_pore_closure") or {}
    da = rec.get("diffusion_substeps_audit") or {}
    st = rec.get("steep_slope_guard") or {}
    sinfo = rec.get("snap_info") or {}
    em = rec.get("emergent") or {}
    w1 = rec.get("wasserstein_vs_real") or {}
    intr = rec.get("interior_secondary") or {}
    hy = rec.get("hygiene") or {}

    def _f(v):
        x = finite_or_none(v)
        return "" if x is None else repr(float(x))

    return {
        "trial_index": arm["trial_index"],
        "checkpoint": CHECKPOINT,
        "attempt": EXEC_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "regime_id": REGIME_ID,
        "arm_num": arm["arm_num"],
        "arm_id": arm["arm_id"],
        "arm_role": arm["arm_role"],
        "seed_id": arm["seed_id"],
        "seed_sha256_prefix": SEED_DEFS[arm["seed_id"]]["verified_sha256"][:16],
        "K_r": _f(rec.get("K_r")),
        "K_s": _f(rec.get("K_s")),
        "uniform_U": _f(rec.get("uniform_U")),
        "D_hill": _f(rec.get("D_hill")),
        "duration_yr": _f(rec.get("duration_yr")),
        "n_steps": int(arm["n_steps"]),
        "dt_yr": repr(float(arm["dt_yr"])),
        "record_stride": int(arm["record_stride"]),
        "rc": rec.get("rc"),
        "diag_ok": diag.get("ok"),
        "finite_ok": int(bool(rec.get("finite_ok"))),
        "max_abs_perimeter_ring_err_m": _f(rec.get("max_abs_perimeter_ring_err_m")),
        "max_abs_eta_minus_R_plus_H_m": _f(rec.get("max_abs_eta_minus_R_plus_H_m")),
        "solid_pore_rel_closure_err": _f(clos.get("rel_closure_err")),
        "total_diff_substeps": da.get("total_diff_substeps"),
        "pcg_iter_cap": da.get("pcg_iter_cap"),
        "n_4nb_gt_Sc_eff": st.get("n_4nb_gt_Sc_eff"),
        "max_H_final_m": _f(diag.get("max_H_final")),
        "snapshots_written": diag.get("snapshots_written"),
        "snap_terminal_eta_max_diff_m": _f(sinfo.get("snap_terminal_eta_max_diff_m")),
        "snap_terminal_H_max_diff_m": _f(sinfo.get("snap_terminal_H_max_diff_m")),
        "snap_npz_sha256_prefix": str(sinfo.get("snap_npz_sha256") or "")[:16],
        "n_emergent_ge2": em.get("n_emergent_ge2"),
        "emergent_union_area_km2": _f(em.get("emergent_union_area_km2")),
        "A_sub1_km2": _f(em.get("A_sub1_km2")),
        "R_sub1_m": _f(em.get("R_sub1_m")),
        "p95_minus_p05_m": _f(em.get("p95_minus_p05_m")),
        "HI_emergent": _f(em.get("HI")),
        "s50_emergent": _f(em.get("s50")),
        "s90_emergent": _f(em.get("s90")),
        "n_gt_1p25_emergent": em.get("n_gt_1p25"),
        "Dd_emergent_km_per_km2": _f(em.get("Dd_km_per_km2")),
        "valley_2edt_med_emergent_m": _f(em.get("valley_2edt_med_m")),
        "k_sn_050_emergent_m": _f(em.get("k_sn_050_m")),
        "theta_emergent": _f(em.get("theta")),
        "W1_znorm_vs_M_BASIN": _f((w1.get("M_BASIN") or {}).get("W1_znorm")),
        "W1_slope_vs_M_BASIN": _f((w1.get("M_BASIN") or {}).get("W1_slope")),
        "W1_znorm_vs_EC_AB": _f((w1.get("EC_NEIGHBORS_AB") or {}).get("W1_znorm")),
        "W1_slope_vs_EC_AB": _f((w1.get("EC_NEIGHBORS_AB") or {}).get("W1_slope")),
        "W1_znorm_vs_EC_A": _f((w1.get("EC_SW_BASIN_A") or {}).get("W1_znorm")),
        "W1_slope_vs_EC_A": _f((w1.get("EC_SW_BASIN_A") or {}).get("W1_slope")),
        "W1_znorm_vs_EC_B": _f((w1.get("EC_W_BASIN_B") or {}).get("W1_znorm")),
        "W1_slope_vs_EC_B": _f((w1.get("EC_W_BASIN_B") or {}).get("W1_slope")),
        "W1_znorm_vs_M_HOLD": _f((w1.get("M_HOLD") or {}).get("W1_znorm")),
        "W1_slope_vs_M_HOLD": _f((w1.get("M_HOLD") or {}).get("W1_slope")),
        "relief_interior_m": _f(intr.get("relief_interior_m")),
        "W1_slope_interior_vs_M_BASIN": _f(intr.get("W1_slope_interior_vs_M_BASIN")),
        "E_grid_iso": _f(hy.get("E_grid_iso")),
        "flute_4_8_excess": _f(hy.get("flute_4_8_excess")),
        "psd_beta_2d_200_1000": _f(hy.get("psd_beta_2d_200_1000")),
        "arm_G1_pass": int(bool(g1_eval.get("pass"))),
        "arm_G5_pass": int(bool(g5_eval.get("pass"))) if g5_eval is not None else "",
        "call_wall_s": _f(rec.get("call_wall_s")),
        "suite_verdict": verdict_str,
        "suite_branch": branch_str,
    }


def execute_arms(pkg_dir, repo_root, solver=None, budget=None, real_targets_override=None):
    """Causally isolated 2-phase execution of the 8 bounded Revised Track 1 arms:
      Phase 1 (ZERO real DEM in memory!): Generate & Firewall-F1 verify pink-noise ICs s_1..s_3;
              run ALL 8 solver calls in fresh spawned children (T1-P1 writes 401snaps.npz atomically).
      Phase 2 (Post-hoc scoring ONLY!): Load frozen att105d2 read-only (SHA 955ff7d6...), verify exact
              real-target anchor parity, score G1..G6 + 128-state MECE, render 10 fixed-scale PNGs,
              write separate 8-row cp113_real_nearflat_coast_range_v1_ledger.csv & summary JSON."""
    pkg_dir = Path(pkg_dir)
    repo_root = Path(repo_root)
    res_dir = pkg_dir / "results"
    if res_dir.exists():
        raise GuardError("results/ already exists")
    res_dir.mkdir(parents=False, exist_ok=False)

    if budget is None:
        budget = SolverBudget(max_calls=CAPS["max_solver_calls"])
    t_suite_0 = time.monotonic()

    # PHASE 1: Target-independent pink-noise ICs + all 8 solver calls (0 bytes of real DEM loaded!)
    pink_ics = {}
    pink_meta = {}
    for sid in ("s_1", "s_2", "s_3"):
        z_ic, meta = generate_pink_noise_ic(sid)
        assert_firewall_zero_dem_ic(z_ic, sid)
        pink_ics[sid] = z_ic
        pink_meta[sid] = meta

    failures = []
    raw_runs = []
    stop_reason = "ALL_8_ARMS_COMPLETED"

    for arm in ARMS:
        wall_rem = float(CAPS["total_wall_s"]) - (time.monotonic() - t_suite_0)
        if wall_rem <= 5.0:
            stop_reason = "TOTAL_WALL_CAP_REACHED"
            failures.append({
                "trial_index": arm["trial_index"], "arm_id": arm["arm_id"],
                "stage": "budget", "reason": "wall_cap", "detail": "insufficient wall budget",
            })
            break
        budget.consume()
        cfgv = build_arm_cfg(arm)
        R0 = pink_ics[arm["seed_id"]].copy()
        assert_firewall_zero_dem_ic(R0, arm["seed_id"])
        snap_path = (res_dir / arm["snap_npz_name"]) if arm["snap_npz_name"] else None

        call_timeout = min(float(CAPS["per_call_wall_s"]), max(5.0, wall_rem))
        t0 = time.monotonic()
        if solver is not None:
            res = solver(cfgv, R0, arm, snap_path)
        else:
            res = run_solver_in_child(repo_root, cfgv, R0, timeout_s=call_timeout, snap_out_path=snap_path)
        call_wall_s = time.monotonic() - t0

        unpacked_ok, unpacked_arrs, unpack_reason = _unpack_solver_arrays_2d(
            res, ny=NY, nx=NX, expected_snaps=int(arm["expected_snaps"]), expected_snap_path=snap_path
        )
        raw_runs.append({
            "arm": arm, "cfgv": cfgv, "R0": R0, "snap_path": snap_path,
            "res": res, "call_wall_s": call_wall_s,
            "unpacked_ok": unpacked_ok, "unpacked_arrs": unpacked_arrs, "unpack_reason": unpack_reason,
        })

    # PHASE 2: Strictly post-hoc real target loading & scoring (ALL solver calls have exited!)
    real_targets = real_targets_override if real_targets_override is not None else _load_frozen_real_targets_readonly(repo_root)

    arm_records = []
    caches_by_id = {}
    for rr in raw_runs:
        arm = rr["arm"]
        cfgv = rr["cfgv"]
        res = rr["res"]
        if not rr["unpacked_ok"]:
            failures.append({
                "trial_index": arm["trial_index"], "arm_id": arm["arm_id"],
                "stage": "solver", "reason": str(rr["unpack_reason"]),
                "detail": str(res.get("error") or "") if isinstance(res, dict) else "",
            })
            rec = {
                "arm_num": arm["arm_num"], "trial_index": arm["trial_index"],
                "arm_id": arm["arm_id"], "arm_role": arm["arm_role"], "seed_id": arm["seed_id"],
                "K_r": float(cfgv["K_r"]), "K_s": float(cfgv["K_s"]),
                "uniform_U": float(cfgv["uniform_U"]), "D_hill": float(cfgv["D_hill"]),
                "duration_yr": float(cfgv["duration_yr"]), "n_steps": int(arm["n_steps"]),
                "dt_yr": float(arm["dt_yr"]), "record_stride": int(arm["record_stride"]),
                "rc": (res.get("rc", -1) if isinstance(res, dict) else -1),
                "finite_ok": False, "call_wall_s": rr["call_wall_s"],
                "diag": (dict(res.get("diag") or {}) if isinstance(res, dict) and isinstance(res.get("diag"), dict) else {}),
                "snap_info": (res.get("snap_info") if isinstance(res, dict) else None),
            }
            rec["g1_eval"] = evaluate_arm_g1_validity(rec, arm)
            arm_records.append(rec)
            continue

        eta, R_arr, H_arr = rr["unpacked_arrs"]
        diag = dict(res.get("diag") or {})
        snap_info = res.get("snap_info")
        rec = compute_track1_arm_metrics(
            arm, cfgv, rr["R0"], eta, R_arr, H_arr, diag, rr["call_wall_s"], snap_info, real_targets
        )
        rec["rc"] = int(res.get("rc", 0))
        rec["load_wall_s"] = finite_or_none(res.get("load_wall_s"))
        rec["child_wall_s"] = finite_or_none(res.get("child_wall_s"))
        g1_eval = evaluate_arm_g1_validity(rec, arm)
        rec["g1_eval"] = g1_eval
        if not g1_eval["pass"]:
            failures.append({
                "trial_index": arm["trial_index"], "arm_id": arm["arm_id"],
                "stage": "G1_validity", "reason": "g1_or_snapshot_failed",
                "detail": dumps_strict({k: v for k, v in g1_eval.items() if v is False}).strip(),
            })

        pc = rec["_cache"]
        npz_path = res_dir / ("cp113b_arm%02d_%s_terminal_eta_H.npz" % (arm["arm_num"], arm["arm_id"]))
        np.savez_compressed(
            npz_path, eta=pc["eta"], R=pc["R"], H=pc["H"],
            w_cum=pc["w_cum"], basin_labels=pc["basin_labels"],
        )
        os.chmod(npz_path, 0o644)
        rec["npz_bytes"] = int(npz_path.stat().st_size)

        plate_path = res_dir / ("cp113b_arm%02d_%s_plate.png" % (arm["arm_num"], arm["arm_id"]))
        render_track1_arm_6panel_plate(plate_path, arm, rec, g1_eval, real_targets)
        pb = int(plate_path.stat().st_size)
        if pb > CAPS["png_bytes_each"]:
            raise GuardError("Plate PNG exceeds 3.5 MiB cap: %s (%d B)" % (plate_path.name, pb))
        rec["plate_png_bytes"] = pb

        if arm["arm_id"] in ("T1-P1", "T1-P2", "T1-P3", "T1-P1-DT"):
            caches_by_id[arm["arm_id"]] = {
                "eta_int": pc["eta"][1:-1, 1:-1].copy(),
                "zn_em": pc["zn_em"].copy(),
                "slp_em": pc["slp_em"].copy(),
            }
        rec.pop("_cache", None)
        arm_records.append(rec)

    # Cross-arm G3 self-W1 & G4 pairwise interior RMS
    dt_self_w1 = {"W1_znorm_self": None, "W1_slope_self": None}
    if "T1-P1" in caches_by_id and "T1-P1-DT" in caches_by_id:
        dt_self_w1["W1_znorm_self"] = w1_distance_1d(caches_by_id["T1-P1"]["zn_em"], caches_by_id["T1-P1-DT"]["zn_em"])
        dt_self_w1["W1_slope_self"] = w1_distance_1d(caches_by_id["T1-P1"]["slp_em"], caches_by_id["T1-P1-DT"]["slp_em"])

    seed_pair_rms = {}
    for a1, a2 in (("T1-P1", "T1-P2"), ("T1-P1", "T1-P3"), ("T1-P2", "T1-P3")):
        if a1 in caches_by_id and a2 in caches_by_id:
            diff = caches_by_id[a1]["eta_int"] - caches_by_id[a2]["eta_int"]
            seed_pair_rms["%s__%s" % (a1, a2)] = float(np.sqrt(np.mean(diff * diff)))
        else:
            seed_pair_rms["%s__%s" % (a1, a2)] = None

    eval_res = evaluate_protocol_real_nearflat_v1(arm_records, dt_self_w1=dt_self_w1, seed_pair_rms=seed_pair_rms)

    suite_png = res_dir / SUITE_SUMMARY_PNG_NAME
    simple_png = res_dir / SIMPLE_CHART_PNG_NAME
    if len(arm_records) == 8 and all(r.get("finite_ok") for r in arm_records):
        render_suite_summary_png(suite_png, arm_records, eval_res)
        render_simple_chart_png(simple_png, arm_records, eval_res)
        for pp in (suite_png, simple_png):
            if pp.stat().st_size > CAPS["png_bytes_each"]:
                raise GuardError("PNG exceeds 3.5 MiB cap: %s (%d B)" % (pp.name, pp.stat().st_size))

    csv_rows = []
    for arm, rec in zip(ARMS, arm_records):
        g5_ev = eval_res["G5_detail"].get(arm["arm_id"])
        csv_rows.append(_build_ledger_csv_row(
            arm, rec, rec["g1_eval"], g5_ev, eval_res["verdict"], eval_res["branch"]
        ))
    _write_csv_rows(res_dir / LEDGER_CSV_NAME, LEDGER_CSV_COLS, csv_rows)
    _write_csv_rows(res_dir / FAILURES_CSV_NAME, FAIL_COLS, failures)

    summary = {
        "schema": "v10.3b-cp113b-run-summary-v1",
        "checkpoint": CHECKPOINT,
        "attempt": EXEC_ATTEMPT,
        "prereg_attempt": PREREG_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "regime_id": REGIME_ID,
        "banner": BANNER,
        "non_retroactive_governance": {
            "cp112_5_of_6_preserved_unchanged": True,
            "cp111_12_of_13_preserved_unchanged": True,
            "cp108_109_41trial_elder_creek_preserved_unchanged": True,
            "track2_hurricane_cliffs_reopened": False,
            "dedicated_separate_ledger_csv": LEDGER_CSV_NAME,
            "real_targets_loaded_strictly_after_all_solver_calls": True,
            "obsH_sha256_verified": real_targets["obsH_sha256"],
            "real_target_anchor_max_abs_diff": real_targets["max_anchor_abs_diff"],
        },
        "solver_call_cap": CAPS["max_solver_calls"],
        "solver_calls_used": budget.used,
        "stop_reason": stop_reason,
        "total_wall_s": time.monotonic() - t_suite_0,
        "pink_noise_ics": pink_meta,
        "real_target_anchors": REAL_TARGET_ANCHORS,
        "arms": arm_records,
        "failures": failures,
        "protocol_evaluation": eval_res,
        "suite_summary_png_bytes": suite_png.stat().st_size if suite_png.is_file() else None,
        "simple_chart_png_bytes": simple_png.stat().st_size if simple_png.is_file() else None,
        "claim_limits": [
            BANNER,
            "100% unmodified E0_LOCKED (8196430a...) and space_lem.cpp (1239dfd5...); zero C++ edits.",
            "Elder Creek M_BASIN is EXPOSED_DEV_ONLY_BENCHMARK; EC_SW_BASIN_A/B are UNSIMULATED_ADJACENT_REAL_CATCHMENTS__METRIC_INSPECTED_IN_DESIGN__DEV_ONLY (NOT zero-peek blind).",
            "True untouched blind cross-regime and real flat-lying layered-strata watershed validation remain gated behind future authorized PERM_1..PERM_3 intake.",
        ],
    }
    _write_bytes(res_dir / SUMMARY_JSON_NAME, dumps_strict(summary).encode("utf-8"))
    tot_b = _dir_bytes(res_dir)
    if tot_b > CAPS["results_storage_bytes"]:
        raise GuardError("results/ storage cap exceeded: %d > %d B" % (tot_b, CAPS["results_storage_bytes"]))
    summary["results_total_bytes"] = tot_b
    _write_bytes(res_dir / SUMMARY_JSON_NAME, dumps_strict(summary).encode("utf-8"))
    return summary


# ---------------------------------------------------------------------------
# Offline Self-Tests & 12-Gate Readiness Check (ZERO .dylib loads, ZERO .npz loads!)
# ---------------------------------------------------------------------------
def _emergent_w1_and_spectral_selftest():
    """Verify emergent closed catchment extraction, exact 1D W_1 identity & scipy parity,
    D8 channel scaling, and spectral Parseval/flute calibration on synthetic fields."""
    from scipy import stats
    rng = np.random.default_rng(113)

    # 1. Exact W_1 identity & shift test + bit-parity vs scipy.stats.wasserstein_distance
    u = rng.uniform(0.0, 1.0, 4000)
    v = u + 0.125
    w_zero = w1_distance_1d(u, u)
    w_shift = w1_distance_1d(u, v)
    w_scipy = float(stats.wasserstein_distance(u, v))

    # 2. Synthetic 4-mouth 200x200 terrain with 4 clean ~6.1 km^2 emergent closed catchments
    jj, ii = np.meshgrid(np.arange(NY, dtype=np.float64), np.arange(NX, dtype=np.float64), indexing="ij")
    x = ii * DX
    y = jj * DY
    intr = np.zeros((NY, NX), dtype=bool)
    intr[1:-1, 1:-1] = True
    Lx = (NX - 1) * DX
    Ly = (NY - 1) * DY
    mouths_xy = ((DX, 0.5 * Ly), (Lx - DX, 0.5 * Ly), (0.5 * Lx, DY), (0.5 * Lx, Ly - DY))
    d_min = np.full((NY, NX), np.inf, dtype=np.float64)
    for mx, my in mouths_xy:
        dm = np.hypot(x - mx, y - my)
        d_min = np.minimum(d_min, dm)
    z_syn = np.where(intr, 10.0 + 0.30 * d_min + 4.0 * np.sin(x / 400.0) * np.sin(y / 400.0), 0.0)
    # Carve clean mouth outlets into the 4 interior mouth cells so all 4 basins exit strictly through 1 mouth each
    z_syn[NY // 2, 1] = 2.0
    z_syn[NY // 2, NX - 2] = 2.0
    z_syn[1, NX // 2] = 2.0
    z_syn[NY - 2, NX // 2] = 2.0
    # Slightly lift non-mouth edge-adjacent cells so perimeter slivers merge into the 4 valleys
    rim_in = np.zeros((NY, NX), dtype=bool)
    rim_in[1, 1:-1] = rim_in[-2, 1:-1] = rim_in[1:-1, 1] = rim_in[1:-1, -2] = True
    rim_in[NY // 2, 1] = rim_in[NY // 2, NX - 2] = rim_in[1, NX // 2] = rim_in[NY - 2, NX // 2] = False
    z_syn = np.where(rim_in, z_syn + 45.0, z_syn)
    topo = d8_topology(z_syn, dx=DX)
    em = extract_emergent_closed_catchments(z_syn, topo, min_area_km2=2.0, dx=DX)
    st, zn, slp = compute_catchment_morphometrics(z_syn, topo, em["union_mask"], em["selected_masks"], dx=DX)

    # 3. Spectral k^-4 & Parseval calibration
    n = 198
    fx = np.fft.fftfreq(n, d=DX)[None, :]
    fy = np.fft.fftfreq(n, d=DX)[:, None]
    fr = np.hypot(fx, fy)
    F = np.fft.fft2(np.random.default_rng(42).standard_normal((n, n)))
    with np.errstate(divide="ignore"):
        amp = np.where(fr > 0.0, fr ** (-2.0), 0.0)
    z_k4 = np.fft.ifft2(F * amp).real
    fl_k4 = compute_flute_4_8_excess(z_k4, dx=DX)
    iso_d = compute_e_grid_iso_decomposition(z_k4, dx=DX)
    parseval_err = abs(
        iso_d["E_grid_iso"]
        - (
            iso_d["n_cardinal_modes"] * iso_d["cardinal_0_90_ratio"]
            + iso_d["n_diagonal_modes"] * iso_d["diagonal_45_135_ratio"]
        ) / float(iso_d["n_grid_modes"])
    )

    ok = bool(
        w_zero == 0.0
        and abs(w_shift - 0.125) < 1e-12
        and abs(w_shift - w_scipy) < 1e-12
        and topo["pits"] == 0 and topo["downhill_ok"]
        and em["n_emergent_ge2"] >= 2
        and em["A_sub1_km2"] >= 3.0
        and st["HI"] is not None and 0.0 < st["HI"] < 1.0
        and st["Dd_km_per_km2"] is not None and st["Dd_km_per_km2"] > 0.5
        and 0.90 <= fl_k4["flute_4_8_excess"] <= 1.25
        and 3.2 <= fl_k4["psd_beta_2d_200_1000"] <= 4.6
        and parseval_err < 1e-12
    )
    return {
        "w1_zero": w_zero,
        "w1_shift_err": abs(w_shift - 0.125),
        "w1_scipy_diff": abs(w_shift - w_scipy),
        "syn_n_emergent_ge2": em["n_emergent_ge2"],
        "syn_A_sub1_km2": em["A_sub1_km2"],
        "flute_k_minus_4": fl_k4["flute_4_8_excess"],
        "beta_2d_k_minus_4": fl_k4["psd_beta_2d_200_1000"],
        "parseval_cardinal_diag_err": parseval_err,
        "pass": ok,
    }


def _mece_128_exhaustive_check():
    counts = {b: 0 for b in MECE_BRANCHES}
    for mask in range(1 << len(MECE_STATE_KEYS)):
        st = {k: bool((mask >> i) & 1) for i, k in enumerate(MECE_STATE_KEYS)}
        _v, b = classify_protocol_real_nearflat_mece(st)
        if b not in counts:
            raise GuardError("Unexpected MECE branch: %s" % b)
        counts[b] += 1
    expected = {
        "ABORT_NUMERICAL_OR_SNAPSHOT_INVALIDITY": 64,
        "V1_COAST_RANGE_NEARFLAT_PASS": 2,
        "V2_BRACKET_OFFSET_ONLY": 1,
        "V3_FALSIFIED_OR_NUMERIC_FAIL": 61,
    }
    return {
        "total_states": sum(counts.values()),
        "branch_counts": counts,
        "pass": (counts == expected and sum(counts.values()) == 128),
    }


def _verify_spec_and_design_parity(pkg_dir):
    sp = Path(pkg_dir) / SPEC_NAME
    dp = Path(pkg_dir) / DESIGN_NAME
    if not sp.is_file() or not dp.is_file():
        return {"spec_exists": sp.is_file(), "design_exists": dp.is_file(), "pass": False}
    spec = strict_json_load(sp)
    design_txt = dp.read_text(encoding="utf-8")
    checks = {
        "protocol_id_match": spec.get("protocol_id") == PROTOCOL_ID,
        "regime_id_match": spec.get("regime_id") == REGIME_ID,
        "banner_match": spec.get("banner") == BANNER,
        "arms_count_8": len(spec.get("arms", [])) == 8,
        "real_target_anchors_match": spec.get("real_target_anchors") == REAL_TARGET_ANCHORS,
        "gate_thresholds_match": spec.get("gate_thresholds") == GATE_THRESHOLDS,
        "csv_cols_match": spec.get("dedicated_csv_columns") == LEDGER_CSV_COLS,
        "caps_match": spec.get("caps") == CAPS,
        "design_le_32kib": dp.stat().st_size <= 32768,
        "design_has_banner": BANNER in design_txt,
        "design_has_all_8_arms": all(a["arm_id"] in design_txt for a in ARMS),
        "design_has_all_4_branches": all(b in design_txt for b in MECE_BRANCHES),
    }
    return {"pass": all(checks.values()), **checks}


def readiness_check(pkg_dir=None, repo_root=None):
    """Run all 12 offline readiness gates (0 .dylib loads, 0 .npz loads, results/ absent)."""
    pkg_dir = Path(pkg_dir) if pkg_dir else default_pkg_dir()
    repo_root = Path(repo_root) if repo_root else default_repo_root()
    rep = {
        "schema": "v10.3b-cp113b-readiness-report-v1",
        "checkpoint": CHECKPOINT,
        "attempt": PREREG_ATTEMPT,
        "execution_attempt_label": EXEC_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "regime_id": REGIME_ID,
        "banner": BANNER,
        "dylib_loaded": False,
    }
    gates = {}

    # G1: All 343 upstream pins unchanged + 23 predecessor directory checks
    rep["upstream_pins_343"] = verify_all_upstream_pins(repo_root)
    gates["G1_PINS_343_UNCHANGED"] = bool(rep["upstream_pins_343"]["pass"])

    # G2: 90-field SimConfig ABI + C++17 source equations (incl. mech_id=5, runoff_r, record_stride)
    rep["abi"] = abi_check(repo_root)
    cpp_path = repo_root / UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"]
    rep["cpp_track1_equations"] = verify_cpp_track1_equations(cpp_path)
    gates["G2_ABI_AND_CPP_SOURCE"] = bool(rep["abi"]["pass"] and rep["cpp_track1_equations"]["pass"])

    # G3: All 8 x 90 SimConfig fields explicitly frozen & validated (incl. runoff_r=1.0, m_exp=0.5)
    arm_cfg_rep = {}
    for arm in ARMS:
        cfgv = build_arm_cfg(arm)
        iss = validate_arm_cfg_against_cpp(cfgv, arm)
        arm_cfg_rep[arm["arm_id"]] = {"n_fields": len(cfgv), "issues": iss, "pass": (len(iss) == 0)}
    rep["arm_simconfig_8x90"] = arm_cfg_rep
    gates["G3_ALL_8_ARMS_90FIELD_SIMCONFIG_LOCK"] = all(v["pass"] for v in arm_cfg_rep.values())

    # G4: mech_id=5 uniform uplift, lith_mode=0 uniform rock & record_stride=25 -> 401 snapshot math
    w_p1 = compute_w_cum(build_arm_cfg(ARMS[0]), frac=1.0)
    w_u0 = compute_w_cum(build_arm_cfg(ARMS[6]), frac=1.0)
    intr = np.zeros((NY, NX), dtype=bool)
    intr[1:-1, 1:-1] = True
    lith0 = compute_uniform_lithology(np.zeros((NY, NX)), build_arm_cfg(ARMS[0]))
    steps_p1 = np.arange(0, BASE_N_STEPS + 1, BASE_RECORD_STRIDE_P1, dtype=np.int32)
    g4_ok = bool(
        float(np.min(w_p1[intr])) == 1250.0 and float(np.max(w_p1[intr])) == 1250.0
        and float(np.max(np.abs(w_p1[~intr]))) == 0.0
        and float(np.max(np.abs(w_u0))) == 0.0
        and float(np.max(np.abs(lith0["hard_frac"]))) == 0.0
        and float(np.max(np.abs(lith0["K_r_arr"] - BASE_KR))) == 0.0
        and int(steps_p1.size) == EXPECTED_SNAPS_P1 and int(steps_p1[0]) == 0 and int(steps_p1[-1]) == BASE_N_STEPS
    )
    rep["mech5_lith0_snapshot_math"] = {
        "w_cum_p1_interior_m": float(np.mean(w_p1[intr])),
        "w_cum_p1_ring_max_m": float(np.max(np.abs(w_p1[~intr]))),
        "w_cum_u0_max_m": float(np.max(np.abs(w_u0))),
        "p1_expected_snaps": int(steps_p1.size),
        "p1_snap_cadence_kyr": (BASE_RECORD_STRIDE_P1 * BASE_DT_YR) / 1000.0,
        "pass": g4_ok,
    }
    gates["G4_MECH5_LITH0_AND_SNAPSHOT_MATH"] = g4_ok

    # G5: Locked 3-seed PCG64 pink-noise ICs deterministic & zero-DEM verified
    ics_rep = {}
    g5_ok = True
    for sid in ("s_1", "s_2", "s_3"):
        z1, m1 = generate_pink_noise_ic(sid)
        z2, _ = generate_pink_noise_ic(sid)
        assert_firewall_zero_dem_ic(z1, sid)
        det = bool(np.array_equal(z1, z2))
        m1["deterministic_repeat"] = det
        ics_rep[sid] = m1
        if not det:
            g5_ok = False
    rep["pink_noise_ics"] = ics_rep
    gates["G5_PINK_NOISE_ICS_3SEEDS"] = g5_ok

    # G6: Emergent catchment, exact W_1 & spectral Parseval self-test
    rep["emergent_w1_spectral_selftest"] = _emergent_w1_and_spectral_selftest()
    gates["G6_EMERGENT_BASIN_W1_AND_SPECTRAL"] = bool(rep["emergent_w1_spectral_selftest"]["pass"])

    # G7: Exhaustive 2^7 = 128-state 4-outcome MECE router
    rep["mece_128_check"] = _mece_128_exhaustive_check()
    gates["G7_MECE_4BRANCH_128_EXHAUSTIVE"] = bool(rep["mece_128_check"]["pass"])

    # G8: Anti-mixing Firewall + AST audit
    rep["firewall_and_ast"] = check_firewall_and_ast()
    gates["G8_ANTI_MIXING_FIREWALL_AND_AST"] = bool(rep["firewall_and_ast"]["pass"])

    # G9: SPEC & DESIGN.md parity
    rep["spec_and_design_parity"] = _verify_spec_and_design_parity(pkg_dir)
    gates["G9_SPEC_AND_DESIGN_PARITY"] = bool(rep["spec_and_design_parity"]["pass"])

    # G10: Manifest self-check
    mp = pkg_dir / MANIFEST_NAME
    if mp.is_file() and not mp.is_symlink():
        try:
            check_manifest(pkg_dir, repo_root, sha256_file(mp))
            gates["G10_MANIFEST"] = True
        except Exception as e:
            rep["manifest_error"] = str(e)
            gates["G10_MANIFEST"] = False
    else:
        gates["G10_MANIFEST"] = False

    # G11: Fail-closed review/manifest/budget/firewall guard self-tests (30 prior verdict tokens)
    rep["guard_selftest"] = guard_selftest(repo_root)
    gates["G11_GUARDS_30_PRIOR_TOKENS"] = all(rep["guard_selftest"].values())

    # G12: Package hygiene & privacy scan
    files = [pkg_dir / f for f in PACKAGE_FILES + [MANIFEST_NAME] if (pkg_dir / f).is_file()]
    priv_hits = privacy_scan(files)
    dp = pkg_dir / DESIGN_NAME
    hyg = {
        "results_absent": not (pkg_dir / "results").exists(),
        "local_npz_count": len(list(pkg_dir.rglob("*.npz"))),
        "pycache_or_pyc_count": len(list(pkg_dir.rglob("__pycache__"))) + len(list(pkg_dir.rglob("*.pyc"))),
        "symlink_count": len([x for x in pkg_dir.rglob("*") if x.is_symlink()]),
        "privacy_hits": priv_hits,
        "design_md_bytes": dp.stat().st_size if dp.is_file() else None,
        "design_md_le_32kib": (dp.stat().st_size <= 32768) if dp.is_file() else False,
    }
    rep["hygiene"] = hyg
    gates["G12_HYGIENE_AND_PRIVACY"] = bool(
        hyg["results_absent"] and hyg["local_npz_count"] == 0
        and hyg["pycache_or_pyc_count"] == 0 and hyg["symlink_count"] == 0
        and len(priv_hits) == 0 and hyg["design_md_le_32kib"]
    )

    rep["gates"] = gates
    rep["n_gates_passed"] = sum(1 for v in gates.values() if v)
    rep["n_gates_total"] = len(gates)
    rep["verdict"] = "READY_FOR_INDEPENDENT_REVIEW" if all(gates.values()) else "HOLD_READINESS_FAILED"
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description="CP113 / ATT-113-B -> ATT-113-C Real Near-Flat Coast Range Runner")
    ap.add_argument("cmd", choices=["readiness-check", "execute"])
    ap.add_argument("--pkg-dir", default=None)
    ap.add_argument("--repo-root", default=None)
    ap.add_argument("--require-review-sha256", default=None)
    ap.add_argument("--require-manifest-sha256", default=None)
    a = ap.parse_args(argv)
    pkg = Path(a.pkg_dir) if a.pkg_dir else default_pkg_dir()
    root = Path(a.repo_root) if a.repo_root else default_repo_root()
    if a.cmd == "readiness-check":
        rep = readiness_check(pkg, root)
        print(dumps_strict(rep))
        return 0 if rep["verdict"] == "READY_FOR_INDEPENDENT_REVIEW" else 2
    if a.cmd == "execute":
        preflight_execute(pkg, root, a.require_review_sha256, a.require_manifest_sha256)
        summary = execute_arms(pkg, root)
        ev = summary["protocol_evaluation"]
        print(dumps_strict({
            "attempt": EXEC_ATTEMPT,
            "protocol_id": PROTOCOL_ID,
            "verdict": ev["verdict"],
            "branch": ev["branch"],
            "gates": ev["gates"],
            "bracket_spans_G5": ev["bracket_spans_G5"],
            "n_gates_passed": ev["n_gates_passed"],
            "n_gates_total": ev["n_gates_total"],
            "solver_calls_used": summary["solver_calls_used"],
            "total_wall_s": summary["total_wall_s"],
            "results_total_bytes": summary["results_total_bytes"],
        }))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
