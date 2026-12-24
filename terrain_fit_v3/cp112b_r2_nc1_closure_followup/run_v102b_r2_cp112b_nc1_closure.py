#!/usr/bin/env python3
"""
CP112 / ATT-112-B-R2 -> ATT-112-C: Uniform-Rock Negative-Control Closure Follow-Up
(PROTOCOL_NC1_CLOSURE_V1, FIX_D_A3_NC1_CLOSURE_V1, 4 Offline Arms, Unmodified E0_LOCKED).

SEPARATE FOLLOW-UP PROTOCOL_NC1_CLOSURE_V1 (UNIFORM-ROCK NULL CLOSURE, w_virt=0) —
CP111 ATT-111-C 12/13 NEGATIVE RESULT RETAINED UNCHANGED — NOT A REAL-SITE FIT OR RMSE BENCHMARK.

Revision ATT-112-B-R2 (Clean-Room Remediation of R1 Independent HOLD 14e48c24...):
  - R1 (v10_2_cp112b_nc1_closure_followup/, 6 files including HOLD review 14e48c24...) is preserved
    100% immutable and cryptographically pinned as group 23 (319 unique upstream pins total).
  - BLK-01 FIXED: run_solver_in_child normalizes msg["ok"] explicitly across timeout/error/rc/diag.ok/
    array presence, AND execute_arms validates every contract layer explicitly with descriptive reasons.
  - BLK-02 FIXED: _unpack_solver_arrays_2d explicitly validates flat 1D (40000,) or 2D (200, 200)
    solver outputs, reshapes to contiguous 2D (NY, NX), and verifies 100% finiteness before metrics.
  - NOTE-01..NOTE-05 FIXED: import getpass for real username privacy scan; zero duplicate shadowed
    constants; None (never float("nan")) on non-finite paths + single trailing newline from dumps_strict;
    Panel 4 metric badge rendered on ax2 (zorder=10) above red k_sn(s); dynamic y-headroom on Panel 3/5
    and collision-free centered Panel 1 pill.
  - Physics, 4 arms, frozen ATT-111-C anchors, unweakened C1..C6 gates, 64-state MECE router, and
    dedicated separate 61-column cp112_nc1_closure_ledger.csv are 100% unchanged vs R1.

Subcommands:
  readiness-check   Run all 12 offline gates (0 .dylib loads, 0 .npz loads, results/ absent).
  execute           Fail-closed 4-arm offline execution requiring --require-review-sha256
                    and --require-manifest-sha256; refuses if results/ already exists.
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
import shutil
import sys
import tempfile
import time
import warnings
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------------------
# Protocol identity, paths, banners & fail-closed constants (ATT-112-B-R2)
# ---------------------------------------------------------------------------
CHECKPOINT = "CP112"
PREREG_ATTEMPT = "ATT-112-B-R2"
EXEC_ATTEMPT = "ATT-112-C"
PROTOCOL_ID = "PROTOCOL_NC1_CLOSURE_V1"
REGIME_ID = "FIX_D_A3_NC1_CLOSURE_V1"

BANNER = (
    "SEPARATE FOLLOW-UP PROTOCOL_NC1_CLOSURE_V1 (UNIFORM-ROCK NULL CLOSURE, w_virt=0) "
    "— CP111 ATT-111-C 12/13 NEGATIVE RESULT RETAINED UNCHANGED "
    "— NOT A REAL-SITE FIT OR RMSE BENCHMARK"
)
CP112A_MEMO_BANNER = (
    "SEPARATE FOLLOW-UP PROTOCOL_NC1_CLOSURE_V1 "
    "— TARGET-INDEPENDENT SYNTHETIC UNIFORM-ROCK NEGATIVE-CONTROL CLOSURE (CP112 / ATT-112-B -> ATT-112-C) "
    "— CP111 ATT-111-C 12/13 NEGATIVE RESULT RETAINED UNCHANGED "
    "— NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION"
)

P3 = "inverse-pilot/terrain-fit-overnight/phase3_local_detail"
PKG_REL = P3 + "/v10_2_cp112b_r2_nc1_closure_followup"
R1_REL = P3 + "/v10_0_cp110a_flat_strata_and_dt_bifurcation_design"
R2_REL = P3 + "/v10_0_cp110a_r2_flat_strata_and_dt_bifurcation_design"
CP110B_REL = P3 + "/v10_0_cp110b_flat_strata_formation"
CP110D_DESIGN_REL = P3 + "/v10_0_cp110d_flat_strata_v2_design"
CP110D_REL = P3 + "/v10_0_cp110d_flat_strata_v2_formation"
CP111A_DESIGN_REL = P3 + "/v10_1_cp111a_nc3_and_dt_contact_design"
CP111B_REL = P3 + "/v10_1_cp111b_flat_strata_v3_formation"
CP112A_REL = P3 + "/v10_2_cp112a_nc1_closure_design"
CP112B_R1_REL = P3 + "/v10_2_cp112b_nc1_closure_followup"

SPEC_NAME = "FROZEN_V102B_R2_CP112B_SPEC.json"
DESIGN_NAME = "V102B_R2_CP112B_DESIGN.md"
RUNNER_NAME = "run_v102b_r2_cp112b_nc1_closure.py"
TESTS_NAME = "test_v102b_r2_cp112b_readiness.py"
MANIFEST_NAME = "cp112b_r2_readiness_manifest.json"
REVIEW_NAME = "V102B_R2_CP112B_INDEPENDENT_READINESS_REVIEW.md"
PACKAGE_FILES = [SPEC_NAME, DESIGN_NAME, RUNNER_NAME, TESTS_NAME]

LEDGER_CSV_NAME = "cp112_nc1_closure_ledger.csv"
FAILURES_CSV_NAME = "cp112b_r2_failures.csv"
SUMMARY_JSON_NAME = "cp112b_r2_run_summary.json"
SUITE_SUMMARY_PNG_NAME = "cp112b_r2_nc1_closure_summary.png"
SIMPLE_CHART_PNG_NAME = "cp112_nc1_closure_simple_chart.png"

CLEAR_VERDICT_LINE = "VERDICT: CLEAR_V102B_R2_CP112B_READY_FOR_LIMITED_RUN"
HOLD_VERDICT_LINE = "VERDICT: HOLD_V102B_R2_CP112B_READINESS"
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
)

DENYLIST_SUBSTRINGS = ("sealed", "notch", "case_f", "case-f", "round5", "round_5", "40m")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

# ---------------------------------------------------------------------------
# Upstream pinned files: 319 unique files across 23 groups (131,935,350 B)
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
}

EXPECTED_TOTAL_UPSTREAM_PINS = 319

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
]

# ---------------------------------------------------------------------------
# Grid, pink-noise IC, exact locked FIX-D NC-1 SimConfig & frozen ATT-111-C anchors
# (Note: single authoritative definitions of SQRT2, D8_DIRS, PF_EPS appear in the D8 section)
# ---------------------------------------------------------------------------
NX = 200
NY = 200
DX = 25.0
DY = 25.0
INTERIOR_CELLS = (NY - 2) * (NX - 2)  # 39,204
INTERIOR_AREA_KM2 = INTERIOR_CELLS * DX * DY / 1.0e6  # 24.5025 km^2

MAX_NEWTON_2D = 12
MAX_CG_2D = 80
CLOSURE_REL_MAX = 1.0e-11
STEEP_SC_EFF_CELLS_MAX = 39
STEEP_SC_EFF_FRAC_MAX = 0.001
MAX_H_FINAL_LT_M = 25.0

XBAND_N_STRIPS = 6
XBAND_STRIP_COLS = 33
XBAND_MIN_CELLS_PER_UNIT = 20

W_TOT_M = 400.0
DURATION_YR = 1000000.0
U_MEAN_M_YR = W_TOT_M / DURATION_YR
U_TILT_GRAD_M_YR_PER_KM = 2.0 * 0.60 * U_MEAN_M_YR / 5.0
W_VIRT_M = 0.0  # Exact physical transition half-width on lith_mode = 0 homogeneous rock
ETA_CHI_THETA_REF = 0.5
ETA_CHI_A0_M2 = 1.0
ETA_CHI_S_MIN_M = 100.0
THREE_BAND_DELTAS = (-0.10, 0.0, +0.10)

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
    "max_solver_calls": 4,
    "retries": 0,
    "per_call_wall_s": 600.0,
    "total_wall_s": 1800.0,
    "results_storage_bytes": 20971520,  # 20 MiB
    "png_bytes_each": 3670016,          # 3.5 MiB
}

# Frozen certified ATT-111-C paired anchors (verified against cp111b_run_summary.json dca9f8b7...
# and CP112A_NC1_CLOSURE_DESIGN_MEMO.md 6e2ecefa...)
FROZEN_ATT111C_ANCHORS = {
    "FS-P1": {
        "npz_pin_key": "att111c_arm01_npz",
        "npz_sha256": "93bbdd4bc6e633602b614d300f479955b6282f53901860678dc69b605ab97e7f",
        "hard_exposed_frac": 0.4709213345576982,
        "soft_exposed_frac": 0.503749617385981,
        "relief_max_min_m": 484.9820467765666,
        "hypsometric_integral": 0.5390168558134144,
        "Dd_km_per_km2": 1.4755110822843487,
        "R_slope_xband_orig": 1.542659573219323,
        "R_slope_xband_sym_m05": 1.518274929638893,
        "R_ksn_contact_orig": 1.6800660014946283,
        "R_ksn_contact_sym_m05": 1.6800660014946283,
        "R_ksn_mean_sym_m05": 1.864025054836,
        "dx_kz_contact_m": 18.18427108054493,
        "eta_chi_r2_min": 0.884187,
        "eta_chi_r2_med": 0.925203,
        "eta_chi_r2_max": 0.946790,
        "mu_tilt": 0.7156344750901175,
        "E_grid_iso": 1.0924872284665912,
        "flute_4_8_excess": 0.46264505676919376,
    },
    "FS-P2": {
        "npz_pin_key": "att111c_arm02_npz",
        "npz_sha256": "d1b5b7610563936e52531f91d2682f6884ec2bcff83382e8589e2097318267b0",
        "hard_exposed_frac": 0.4596979900010203,
        "soft_exposed_frac": 0.5132129374553617,
        "relief_max_min_m": 484.54598980574883,
        "hypsometric_integral": 0.5353332273532118,
        "Dd_km_per_km2": 1.5448617227786627,
        "R_slope_xband_orig": 1.58272358268843,
        "R_slope_xband_sym_m05": 1.566115082871573,
        "R_ksn_contact_orig": 1.85137808718535,
        "R_ksn_contact_sym_m05": 1.85137808718535,
        "R_ksn_mean_sym_m05": 1.981034332732,
        "dx_kz_contact_m": 14.703889680474504,
        "eta_chi_r2_min": 0.834930,
        "eta_chi_r2_med": 0.938739,
        "eta_chi_r2_max": 0.948189,
        "mu_tilt": 0.7578078263874635,
        "E_grid_iso": 1.1251783135012254,
        "flute_4_8_excess": 0.7011394380649977,
    },
    "FS-P3": {
        "npz_pin_key": "att111c_arm03_npz",
        "npz_sha256": "4df9a3277b97aca60334ed33ed43e11d2424c23bd26758af927f82600dd2a5cc",
        "hard_exposed_frac": 0.46462095704519946,
        "soft_exposed_frac": 0.5085960616263646,
        "relief_max_min_m": 485.3709647956538,
        "hypsometric_integral": 0.5361551211915231,
        "Dd_km_per_km2": 1.5381422181999187,
        "R_slope_xband_orig": 1.620947631301602,
        "R_slope_xband_sym_m05": 1.595164847557484,
        "R_ksn_contact_orig": 1.5680819917651299,
        "R_ksn_contact_sym_m05": 1.831086981463,
        "R_ksn_mean_sym_m05": 1.820083925258,
        "dx_kz_contact_m": 21.835346795433452,
        "eta_chi_r2_min": 0.916325,
        "eta_chi_r2_med": 0.932956,
        "eta_chi_r2_max": 0.966361,
        "mu_tilt": 0.6771107462286079,
        "E_grid_iso": 1.1207872609237473,
        "flute_4_8_excess": 0.3405076449999433,
    },
    "FS-DT": {
        "npz_pin_key": "att111c_arm11_npz",
        "npz_sha256": "17d7a508a707a4d42ff8f28318cc69130d772c3b0a9c584cfe8f82f94c8b8bfa",
        "hard_exposed_frac": 0.4746964595449444,
        "soft_exposed_frac": 0.5012243648607285,
        "relief_max_min_m": 485.14778875598023,
        "hypsometric_integral": 0.5403549381768352,
        "Dd_km_per_km2": 1.4806851133136985,
        "R_slope_xband_orig": 1.525518381311112,
        "R_slope_xband_sym_m05": 1.510501523751940,
        "R_ksn_contact_orig": 1.7517648698271906,
        "R_ksn_contact_sym_m05": 1.7517648698271906,
        "R_ksn_mean_sym_m05": 1.802785792357,
        "dx_kz_contact_m": 17.955549095926926,
        "eta_chi_r2_min": 0.879230,
        "eta_chi_r2_med": 0.924470,
        "eta_chi_r2_max": 0.947292,
        "mu_tilt": 0.7124767605841987,
        "E_grid_iso": 1.0685114723338989,
        "flute_4_8_excess": 0.44690343439932984,
    },
    "NC-1_ATT111C_PARITY": {
        "npz_pin_key": "att111c_arm04_npz",
        "npz_sha256": "5a1d7e9cf4cea0f2f2299a68506f06550e306e50e8583dedd4676be2a805d695",
        "relief_max_min_m": 437.4167128560595,
        "hypsometric_integral": 0.42684541146090876,
        "Dd_km_per_km2": 1.4754737596372112,
        "mu_tilt": 0.531367713275549,
        "E_grid_iso": 1.464029722468924,
        "flute_4_8_excess": 0.58294907864317,
        "expected_w0_R_slope_xband": 0.762337100801823,
        "expected_w0_R_ksn_contact": 1.1697845,
        "expected_w0_R_ksn_offlip": 1.0005285,
        "expected_w0_R_ksn_3band": 0.940666,
    },
}

# Exact locked FIX-D / A3 NC-1 SimConfig (90/90 identical to ATT-111-B NC-1!)
BASE_NC1_FIXD_SIM_CONFIG = {
    'nx': 200,
    'ny': 200,
    'dx': 25.0,
    'dy': 25.0,
    'n_steps': 4000,
    'duration_yr': 1000000.0,
    'outlet_mask': 15,
    'bc_mode': 0,
    'routing_mode': 2,
    'mfd_p': 2.0,
    'z0': 0.0,
    'sx': 0.0,
    'sy': 0.0,
    'H0': 0.0,
    'noise_rms': 0.0,
    'runoff_r': 1.0,
    'K_r': 1.2e-05,
    'K_s': 3.6e-05,
    'm_exp': 0.5,
    'V_settle': 0.5,
    'H_star': 0.5,
    'phi': 0.3,
    'F_f': 0.2,
    'A_crit': 0.0,
    'space_gs_iters': 6,
    'D_hill': 0.04,
    'S_crit': 1.25,
    'alpha_crit': 0.92,
    'diff_2d_iso': 1,
    'mech_id': 6,
    'uniform_U': 0.0,
    'facing': 1.0,
    'W_tot': 400.0,
    'x0_m': -2500.0,
    'strike_deg': 0.0,
    'kappa_f': 0.0,
    'dip_deg': 80.0,
    'hinge_w': 60.0,
    'f_hw': 0.0,
    'g_y': 0.0,
    'c_y': 0.0,
    'u_fw': 0.0,
    'g_fw': 0.0,
    'lambda_flex': 1000000000.0,
    'a_roll': 0.0,
    'L_roll': 200.0,
    'a_grab': 0.0,
    'w_grab': 100.0,
    'n_inflows': 0,
    'inflow_edge': [0, 0],
    'inflow_pos': [0.0, 0.0],
    'inflow_sigma': [0.0, 0.0],
    'inflow_A_ext': [0.0, 0.0],
    'inflow_beta_sed': [0.0, 0.0],
    'inflow_d_apex': [0.0, 0.0],
    'record_stride': 0,
    'lith_mode': 0,
    'lith_K_ratio': 1.0,
    'lith_z_mid': 50.0,
    'lith_thick': 300.0,
    'lith_dip_deg': 0.0,
    'lith_strike_deg': 0.0,
    'lith_kappa': 0.0,
    'lith_plunge_y': 0.0,
    'lith_trans_w': 25.0,
    'lith_x0_m': 2500.0,
    'lith2_z_offset': -200.0,
    'lith2_thick': 40.0,
    'lith2_K_ratio': 1.0,
    'range_width_m': 10000.0,
    'range_east_w': 80.0,
    'range_asym': 0.6,
    'inflow_p_fan': [3.0, 3.0],
    'range_east_dstrike_deg': 0.0,
    'sy_hw': 0.0,
    'inflow_front_strike_deg': 0.0,
    'mfd_p_chan': 12.0,
    'A_trans': 50000.0,
    'omega_crit': 0.0,
    'lith_log_blend': 1,
    'cliff_diff_enable': 1,
    'S_cliff': 1.55,
    'cliff_D_gamma': 0.25,
    'joint_amp': 0.0,
    'joint_angle_deg': 0.0,
    'joint_lambda_m': 220.0,
    'joint_seed': 101,
    'micro_rough_m': 0.0,
    'inflow_L_inf_m': 0.0,
    'range_convex_shoulder': 0,
}

ARMS = [
    {
        "arm_num": 1,
        "closure_trial_index": 1,
        "arm_id": "NC-1_s1",
        "arm_role": "NC1_PARITY_ANCHOR_S1",
        "seed_id": "s_1",
        "paired_fs_arm_id": "FS-P1",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 4000 * MAX_NEWTON_2D * MAX_CG_2D,
        "overrides": {},
        "diff_keys_vs_att111b_nc1": [],
        "requires_att111c_bit_parity": True,
        "unseen_replicate": False,
        "description": "Uniform-rock negative control (s_1, dt=250 yr): deterministic 0.0 m bit-parity anchor vs frozen ATT-111-C NC-1 (5a1d7e9c...) paired with FS-P1.",
    },
    {
        "arm_num": 2,
        "closure_trial_index": 2,
        "arm_id": "NC-1_s2",
        "arm_role": "NC1_SEED_REPLICATE_S2",
        "seed_id": "s_2",
        "paired_fs_arm_id": "FS-P2",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 4000 * MAX_NEWTON_2D * MAX_CG_2D,
        "overrides": {},
        "diff_keys_vs_att111b_nc1": [],
        "requires_att111c_bit_parity": False,
        "unseen_replicate": True,
        "description": "Unseen uniform-rock negative control replicate (locked seed s_2, dt=250 yr) paired with frozen ATT-111-C FS-P2.",
    },
    {
        "arm_num": 3,
        "closure_trial_index": 3,
        "arm_id": "NC-1_s3",
        "arm_role": "NC1_SEED_REPLICATE_S3",
        "seed_id": "s_3",
        "paired_fs_arm_id": "FS-P3",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 4000 * MAX_NEWTON_2D * MAX_CG_2D,
        "overrides": {},
        "diff_keys_vs_att111b_nc1": [],
        "requires_att111c_bit_parity": False,
        "unseen_replicate": True,
        "description": "Unseen uniform-rock negative control replicate (locked seed s_3, dt=250 yr) paired with frozen ATT-111-C FS-P3.",
    },
    {
        "arm_num": 4,
        "closure_trial_index": 4,
        "arm_id": "NC-1_DT",
        "arm_role": "NC1_DT_SENSITIVITY_S1",
        "seed_id": "s_1",
        "paired_fs_arm_id": "FS-DT",
        "dt_yr": 125.0,
        "n_steps": 8000,
        "pcg_iter_cap": 8000 * MAX_NEWTON_2D * MAX_CG_2D,
        "overrides": {"n_steps": 8000},
        "diff_keys_vs_att111b_nc1": ["n_steps"],
        "requires_att111c_bit_parity": False,
        "unseen_replicate": True,
        "description": "Unseen uniform-rock dt/2 sensitivity control (s_1, dt=125 yr, n_steps=8000) paired with FS-DT and checked for <10% drift vs NC-1_s1.",
    },
]

# Exact unweakened C1..C6 thresholds (100% V1-V3 thresholds preserved, ZERO threshold weakening)
CLOSURE_GATE_THRESHOLDS = {
    "C1_closure_rel_max": 1.0e-11,
    "C1_steep_cells_max": 39,
    "C1_max_H_lt_m": 25.0,
    "C1_eta_RH_tol_m": 1.0e-10,
    "C1_ring_err_max_m": 0.0,
    "C1_s1_bit_parity_max_abs_m": 0.0,
    "C2_nc1_R_slope_max": 1.10,
    "C2_fs_minus_nc1_R_slope_min": 0.20,
    "C3a_min_trunks_per_seed": 1,
    "C3a_min_pooled_trunks_3seed": 5,
    "C3a_pooled_R_ksn_min": 0.85,
    "C3a_pooled_R_ksn_max": 1.15,
    "C3b_3band_R_ksn_min": 0.85,
    "C3b_3band_R_ksn_max": 1.15,
    "C3b_offlip_R_ksn_min": 0.85,
    "C3b_offlip_R_ksn_max": 1.15,
    "C3b_single_arm_R_ksn_lt": 1.35,
    "C3c_eta_chi_r2_min": 0.990,
    "C4_fs_minus_nc1_HI_min": 0.05,
    "C5_E_grid_iso_max": 1.50,
    "C5_flute_4_8_max": 2.00,
    "C6_dt_rel_drift_lt": 0.10,
}

MECE_GATE_KEYS = ("C1", "C2", "C3", "C4", "C5", "C6")
MECE_BRANCHES = (
    "ABORT_NC1_NUMERICAL_OR_PARITY_INVALIDITY",
    "FALSIFIED_NC1_GEOMORPHIC_NULL_CONTAMINATION",
    "FALSIFIED_NC1_SPECTRAL_HYGIENE_ONLY",
    "FALSIFIED_NC1_DT_INVARIANCE_ONLY",
    "SUPPORTED_NC1_CLOSURE_V1",
)

# Dedicated separate 61-column CP112 closure ledger schema (ZERO rmse_*/f1_*/rmF1_* columns!)
CLOSURE_CSV_COLS = [
    "closure_trial_index", "checkpoint", "attempt", "protocol_id", "regime_id",
    "arm_num", "arm_id", "arm_role", "seed_id", "seed_sha256_prefix",
    "paired_fs_arm_id", "unseen_replicate", "dt_yr", "n_steps", "w_virt_m",
    "hf_ref_paired_fs", "eta_c_virt_m",
    "rc", "diag_ok", "finite_ok", "max_abs_perimeter_ring_err_m",
    "max_abs_eta_minus_R_plus_H_m", "solid_pore_rel_closure_err",
    "total_diff_substeps", "pcg_iter_cap", "n_4nb_gt_Sc_eff", "max_H_final_m",
    "parity_s1_checked", "parity_s1_max_abs_eta_m", "parity_s1_max_abs_R_m",
    "parity_s1_max_abs_H_m", "parity_s1_exact_match",
    "relief_max_min_m", "Dd_km_per_km2", "hypsometric_integral",
    "fs_HI_anchor", "delta_HI_fs_minus_nc1",
    "n_valid_xband_strips", "R_slope_xband_w0", "R_slope_xband_ridge_trim_w0",
    "fs_R_slope_orig", "fs_R_slope_sym_m05", "delta_R_slope_fs_minus_nc1_orig",
    "delta_R_slope_fs_minus_nc1_sym",
    "n_trunks_contact_w0", "R_ksn_contact_w0", "R_ksn_offlip_w0",
    "n_trunks_3band_w0", "R_ksn_3band_w0", "dx_kz_contact_w0_m",
    "eta_chi_r2_min", "eta_chi_r2_med", "eta_chi_rms_max_m",
    "mu_tilt", "f_exit_W", "E_grid_iso", "flute_4_8_excess",
    "arm_G1_pass", "call_wall_s", "suite_verdict", "suite_branch",
]
FAIL_COLS = ["closure_trial_index", "arm_id", "stage", "reason", "detail"]
FORBIDDEN_KEY_RE = re.compile(r"(^|_)(rmse|f1|rmf1|elder_creek|obsh)(_|$)", re.IGNORECASE)


def build_arm_cfg(arm):
    cfg = dict(BASE_NC1_FIXD_SIM_CONFIG)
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


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return finite_or_none(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return None
    if isinstance(o, Path):
        return o.name
    raise TypeError(type(o))


def verify_all_upstream_pins(repo_root, groups=None):
    """Verify all 319 unique upstream pinned files across 23 groups byte-for-byte
    (zero symlinks, zero denylist hits, exact bytes & SHA-256, exact predecessor dir file counts).
    Strictly reads raw file bytes for hashing — NEVER loads Elder Creek DEM arrays or CSVs."""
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


# ----------------------------------------------------------------------------------------
# ctypes ABI (LP64 728 B SimConfig & 104 B SimDiagnostics) & C++ source equations audit
# ----------------------------------------------------------------------------------------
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


def verify_cpp_flat_strata_equations(cpp_path):
    """Verify exact mech_id=6 tilt, lith_mode=0/1 Lagrangian stratigraphy (L665-L739),
    cliff_diff_enable=1 (L1786-L1886), dynamic PCG cap (L1890, L1999, L2247-L2248),
    solid+pore conservation (L2177-L2183, L2276-L2282), main Lie-Trotter loop (L2206-L2235),
    and (out_eta, out_R, out_H) export (L2305-L2311) directly on unmodified space_lem.cpp (1239dfd5...)."""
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
        # Coordinate & mech_id == 6 linear tilt (L445-L521, L747-L751)
        "L444_y_from_row_j": _ln(444) == "const double y = (j + 0.5) * cfg.dy;",
        "L453_idx_j_nx_plus_i": _ln(453) == "const int idx = j * nx + i;",
        "L454_dirichlet_outlet_zero_tect": _ln(454) == "if (cfg.bc_mode == 0 && ws.is_outlet[idx]) {",
        "L460_x_from_col_i": _ln(460) == "const double x = (i + 0.5) * cfg.dx;",
        "L492_mech_id_6": _ln(492) == "} else if (cfg.mech_id == 6) {",
        "L498_w_W_formula": _ln(498) == "const double w_W = std::max(80.0, 0.35 * std::max(100.0, A_tot) / tan_dip);",
        "L502_sig_W": _ln(502) == "const double sig_W = 0.5 * (1.0 + std::tanh(s_W / w_W));",
        "L503_sig_E": _ln(503) == "const double sig_E = 0.5 * (1.0 + std::tanh(s_E / east_w));",
        "L505_frac_x": _ln(505) == "const double frac_x = std::clamp(s_W / local_w_proj, 0.0, 1.0);",
        "L518_linear_horst_prof": _ln(518) == "horst_prof = std::max(0.15, 1.0 + cfg.range_asym * (2.0 * frac_x - 1.0));",
        "L520_tect_lin_rate": _ln(520) == "ws.tect_lin_rate[idx] = hw_shift + A_tot * sig_W * sig_E * horst_prof;",
        "L747_fast_mech_6": _ln(747) == "if (cfg.mech_id == 3 || cfg.mech_id == 5 || cfg.mech_id == 6) {",
        "L749_w_curr_frac": _ln(749) == "ws.w_curr[idx] = frac * ws.tect_lin_rate[idx];",
        # lith_mode == 0/1 Lagrangian advection & log-blend (L665-L739)
        "L665_precomp_lith0_hard_frac_zero": _ln(665) == "std::fill(ws.hard_frac.begin(), ws.hard_frac.begin() + N, 0.0);",
        "L693_update_lithology_fn": _ln(693) == "static void update_lithology_erodibility(const SimConfig& cfg, Workspace& ws) {",
        "L696_update_lith0_hard_frac_zero": _ln(696) == "std::fill(ws.hard_frac.begin(), ws.hard_frac.begin() + N, 0.0);",
        "L703_z_mid1_rel_z0": _ln(703) == "const double z_mid1 = cfg.z0 + cfg.lith_z_mid;",
        "L718_lagrangian_zeta": _ln(718) == "const double zeta = (ws.R[idx] - ws.w_prev[idx]) + ws.lith_s_bed[idx] - ws.lith_plunge[idx];",
        "L719_m1_tanh_lo": "const double m1 = 0.5 * (std::tanh((zeta - (z_mid1 - half_h1)) * inv_w)" in _ln(719),
        "L720_m1_tanh_hi": "- std::tanh((zeta - (z_mid1 + half_h1)) * inv_w));" in _ln(720),
        "L726_hard_frac_clamp": _ln(726) == "ws.hard_frac[idx] = std::clamp(m1 + m2, 0.0, 1.0);",
        "L728_if_use_log": _ln(728) == "if (use_log) {",
        "L730_log_blend_exp": _ln(730) == "mult = std::exp(m1 * log_r1 + (has_bed2 ? (m2 * log_r2) : 0.0));",
        "L737_Kr_arr_assign": _ln(737) == "ws.K_r_arr[idx] = cfg.K_r * mult * ws.joint_mult[idx];",
        # cliff_diff_enable == 1 (L1788-L1886)
        "L1788_xface_D_ab": _ln(1788) == "const double D_ab = use_cliff_diff ? (0.5 * (ws.cell_D0[a] + ws.cell_D0[b])) : D0;",
        "L1789_xface_Sc_ab": _ln(1789) == "const double Sc_ab = use_cliff_diff ? (0.5 * (ws.cell_Sc[a] + ws.cell_Sc[b])) : Sc;",
        "L1818_yface_D_ab": _ln(1818) == "const double D_ab = use_cliff_diff ? (0.5 * (ws.cell_D0[a] + ws.cell_D0[b])) : D0;",
        "L1819_yface_Sc_ab": _ln(1819) == "const double Sc_ab = use_cliff_diff ? (0.5 * (ws.cell_Sc[a] + ws.cell_Sc[b])) : Sc;",
        "L1871_is_linear": _ln(1871) == "const bool is_linear = (cfg.S_crit >= 1e4);",
        "L1874_use_cliff_diff": _ln(1874) == "const bool use_cliff_diff = (cfg.cliff_diff_enable != 0 && !is_linear);",
        "L1883_cover_exp": _ln(1883) == "const double cover_exp = (ws.H[idx] > 1e-15) ? std::exp(-ws.H[idx] * inv_Hs) : 1.0;",
        "L1884_chi_cliff": _ln(1884) == "const double chi_cliff = std::clamp(ws.hard_frac[idx] * cover_exp, 0.0, 1.0);",
        "L1885_cell_Sc": _ln(1885) == "ws.cell_Sc[idx] = Sc_base + chi_cliff * (Sc_cliff - Sc_base);",
        "L1886_cell_D0": _ln(1886) == "ws.cell_D0[idx] = cfg.D_hill * (1.0 - (1.0 - gamma_D) * chi_cliff);",
        # Dynamic PCG cap, solid+pore conservation, main loop, and output copy
        "L1890_max_newton_12": _ln(1890) == "const int max_newton = is_linear ? 1 : (ny == 1 ? 15 : 12);",
        "L1999_max_cg_80": _ln(1999) == "const int max_cg = (ny <= 5) ? 200 : 80;",
        "L2177_compute_solid_mass": _ln(2177) == "auto compute_solid_mass = [&]() -> double {",
        "L2180_solid_pore_formula": _ln(2180) == "m += ((ws.R[idx] - cfg.z0) + one_m_phi * ws.H[idx]) * dA;",
        "L2206_dt_formula": _ln(2206) == "const double dt = (cfg.n_steps > 0) ? (cfg.duration_yr / static_cast<double>(cfg.n_steps)) : 0.0;",
        "L2211_tect_step": _ln(2211) == "compute_tectonic_field_fast(cfg, frac, ws);",
        "L2215_w_prev_update": _ln(2215) == "ws.w_prev[idx] = ws.w_curr[idx];",
        "L2217_R_plus_dw": _ln(2217) == "ws.R[idx] += dw;",
        "L2228_update_lithology_call": _ln(2228) == "update_lithology_erodibility(cfg, ws);",
        "L2235_imfd_dispatch": _ln(2235) == "step_fluvial_imfd_space(cfg, dt, ws, step_rock_eroded_m3, step_fines_lost_m3, step_fluvial_out_m3);",
        "L2247_diffusion_dispatch": _ln(2247) == "step_hillslope_diffusion(cfg, dt, ws, step_hill_out_m3, step_diff_flux_m3, diff_iters);",
        "L2248_diff_substeps_accum": _ln(2248) == "diag.total_diff_substeps += diff_iters;",
        "L2276_dM_tot_obs": _ln(2276) == "const double dM_tot_obs = M_prev - M_init;",
        "L2277_dM_tot_exp": _ln(2277) == "const double dM_tot_exp = diag.total_tectonic_solid_m3 + diag.total_sed_in_solid_m3",
        "L2278_dM_tot_exp_out": _ln(2278) == "- diag.total_fines_lost_m3 - diag.total_fluvial_out_m3 - diag.total_hill_out_m3;",
        "L2282_cum_rel_mass_res": _ln(2282) == "diag.cumulative_rel_mass_residual = std::abs(dM_tot_obs - dM_tot_exp) / tot_denom;",
        "L2305_copy_out_eta": _ln(2305) == "std::memcpy(out_eta, ws.eta.data(), sizeof(double) * N);",
        "L2306_copy_out_R": _ln(2306) == "if (out_R) std::memcpy(out_R, ws.R.data(), sizeof(double) * N);",
        "L2307_copy_out_H": _ln(2307) == "if (out_H) std::memcpy(out_H, ws.H.data(), sizeof(double) * N);",
        # FIX-C K_s independence of lith_K_ratio, V_settle f_trap/K_net>0, exact solve_shobe_H_ode (L40, L1487-L1627)
        "L40_solve_shobe_H_ode_fn": _ln(40) == "inline double solve_shobe_H_ode(double H0, double a, double b, double H_star, double dt) {",
        "L1487_f_trap_V_set": _ln(1487) == "ws.f_trap[idx] = (V_set > 0.0) ? ((V_set * dA) / (Qc + V_set * dA)) : 0.0;",
        "L1528_seed_Es_cfg_Ks": _ln(1528) == "const double Es = cfg.K_s * Qm * S0 * (1.0 - th);",
        "L1564_K_net_rock_term": _ln(1564) == "const double K_net = Kr_eff * th * (1.0 - f_t * one_m_Ff * inv_one_m_phi)",
        "L1565_K_net_sed_term_cfg_Ks": _ln(1565) == "+ cfg.K_s * (1.0 - th) * (1.0 - f_t) * inv_one_m_phi;",
        "L1613_Es_cap_cfg_Ks": _ln(1613) == "const double Es_cap = cfg.K_s * sp_c;",
        "L1627_call_solve_shobe_H_ode": _ln(1627) == "H_next = solve_shobe_H_ode(ws.H[c], a, b, H_star, dt);",
    }
    checks["n_checks"] = len(checks)
    checks["pass"] = all(v for k, v in checks.items() if k != "n_checks")
    return checks


def validate_arm_cfg_against_cpp(v, arm):
    issues = []
    if set(v.keys()) != set(f[0] for f in SIMCONFIG_FIELDS):
        issues.append("SimConfig field key set mismatch")
    if int(v["nx"]) != NX or int(v["ny"]) != NY or float(v["dx"]) != DX or float(v["dy"]) != DY:
        issues.append("grid mismatch")
    if float(v["duration_yr"]) != DURATION_YR:
        issues.append("duration_yr != 1e6")
    if int(v["n_steps"]) != int(arm["n_steps"]):
        issues.append("n_steps mismatch")
    if abs(float(v["duration_yr"]) / float(v["n_steps"]) - float(arm["dt_yr"])) > 1e-12:
        issues.append("dt_yr mismatch")
    if int(v["lith_mode"]) != 0 or float(v["lith_K_ratio"]) != 1.0:
        issues.append("NC-1 requires lith_mode=0 and lith_K_ratio=1.0")
    if int(v["mech_id"]) != 6 or float(v["W_tot"]) != W_TOT_M or float(v["range_asym"]) != 0.60:
        issues.append("NC-1 requires mech_id=6, W_tot=400.0, range_asym=0.60")
    if float(v["D_hill"]) != 0.040 or float(v["lith_trans_w"]) != 25.0:
        issues.append("FIX-D requires D_hill=0.040, lith_trans_w=25.0")
    if float(v["K_r"]) != 1.2e-5 or float(v["K_s"]) != 3.6e-5 or float(v["V_settle"]) != 0.5:
        issues.append("FIX-D fluvial params mismatch")
    if int(v["routing_mode"]) != 2 or float(v["mfd_p"]) != 2.0 or float(v["omega_crit"]) != 0.0:
        issues.append("routing/omega mismatch")
    if int(v["bc_mode"]) != 0 or int(v["outlet_mask"]) != 15:
        issues.append("BC mismatch")
    return issues


def compute_w_cum(cfgv, frac=1.0):
    """Exact double-precision mirror of space_lem.cpp L409-L521, L747-L751 for mech_id in {0, 6}."""
    nx, ny = int(cfgv["nx"]), int(cfgv["ny"])
    dx, dy = float(cfgv["dx"]), float(cfgv["dy"])
    mech_id = int(cfgv["mech_id"])
    w_cum = np.zeros((ny, nx), dtype=np.float64)
    if frac <= 0.0 or mech_id == 0:
        return w_cum
    if mech_id != 6:
        raise GuardError("compute_w_cum supports mech_id in {0, 6}, got %d" % mech_id)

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

    Ly = ny * dy
    yc = 0.5 * Ly
    strike_rad = math.radians(float(cfgv["strike_deg"]))
    tan_strike = math.tan(strike_rad)
    cos_strike = math.cos(strike_rad)
    east_str_rad = math.radians(float(cfgv["strike_deg"]) + float(cfgv["range_east_dstrike_deg"]))
    tan_east_str = math.tan(east_str_rad)
    cos_east_str = math.cos(east_str_rad)
    facing = 1.0 if float(cfgv["facing"]) >= 0.0 else -1.0
    hw_shift = 0.0 if bc_mode == 0 else (-float(cfgv["f_hw"]) * float(cfgv["W_tot"]))
    tan_dip = math.tan(math.radians(min(80.0, max(15.0, float(cfgv["dip_deg"])))))
    r_width = max(200.0, float(cfgv["range_width_m"]))
    east_w = max(80.0, float(cfgv["range_east_w"]))
    r_asym = float(cfgv["range_asym"])
    convex = int(cfgv["range_convex_shoulder"]) != 0
    x0_m = float(cfgv["x0_m"])
    kappa_f = float(cfgv["kappa_f"])
    g_y = float(cfgv["g_y"])
    c_y = float(cfgv["c_y"])
    W_tot = float(cfgv["W_tot"])

    jj = np.arange(ny, dtype=np.float64)[:, None]
    ii = np.arange(nx, dtype=np.float64)[None, :]
    y = (jj + 0.5) * dy
    x = (ii + 0.5) * dx
    dy_c = y - yc
    y_tilde = (2.0 * y / Ly - 1.0) if Ly > 0.0 else np.zeros_like(y)
    x_trace = x0_m + tan_strike * dy_c + kappa_f * dy_c * dy_c
    amp_mod = np.maximum(0.10, 1.0 + g_y * y_tilde - c_y * y_tilde * y_tilde)
    A_tot = W_tot * amp_mod
    s = facing * (x - x_trace) * cos_strike
    w_W = np.maximum(80.0, 0.35 * np.maximum(100.0, A_tot) / tan_dip)
    x_E = x0_m + r_width + tan_east_str * dy_c + kappa_f * dy_c * dy_c
    s_E = (x_E - x) * cos_east_str
    sig_W = 0.5 * (1.0 + np.tanh(s / w_W))
    sig_E = 0.5 * (1.0 + np.tanh(s_E / east_w))
    local_w_proj = np.maximum(200.0, (x_E - x_trace) * cos_strike)
    frac_x = np.clip(s / local_w_proj, 0.0, 1.0)
    if convex:
        xi_peak = min(0.85, max(0.25, 0.50 + 0.40 * r_asym))
        gamma_sh = 0.62
        expo = math.log(0.5) / math.log(xi_peak)
        xi_tilde = np.where(frac_x <= 0.0, 0.0, np.where(frac_x >= 1.0, 1.0, np.power(np.maximum(frac_x, 1e-300), expo)))
        s_sin = np.maximum(0.0, np.sin(math.pi * xi_tilde))
        horst_prof = gamma_sh + (1.0 - gamma_sh) * np.power(s_sin, 1.2)
    else:
        horst_prof = np.maximum(0.15, 1.0 + r_asym * (2.0 * frac_x - 1.0))

    lin = hw_shift + A_tot * sig_W * sig_E * horst_prof
    if bc_mode == 0:
        lin = np.where(is_out, 0.0, lin)
    w_cum = frac * lin
    return np.ascontiguousarray(w_cum, dtype=np.float64)


def compute_lagrangian_lithology(R, w_cum, cfgv):
    """Exact double-precision mirror of space_lem.cpp L660-L739."""
    R = np.asarray(R, dtype=np.float64)
    w_cum = np.asarray(w_cum, dtype=np.float64)
    ny, nx = R.shape
    dx, dy = float(cfgv["dx"]), float(cfgv["dy"])
    lith_mode = int(cfgv["lith_mode"])
    K_r = float(cfgv["K_r"])
    zeta = R - w_cum
    if lith_mode <= 0:
        return {
            "zeta": np.ascontiguousarray(zeta, dtype=np.float64),
            "hard_frac": np.zeros((ny, nx), dtype=np.float64),
            "K_r_arr": np.full((ny, nx), K_r, dtype=np.float64),
        }

    # General dip/plunge terms (0.0 for all horizontal FIX-B beds, included for exactness)
    if (abs(float(cfgv["lith_dip_deg"])) > 0.0 or abs(float(cfgv["lith_plunge_y"])) > 0.0):
        Ly = ny * dy
        yc = 0.5 * Ly
        str_rad = math.radians(float(cfgv["lith_strike_deg"]))
        tan_str = math.tan(str_rad)
        cos_str = math.cos(str_rad)
        tan_dip = math.tan(math.radians(min(65.0, max(-65.0, float(cfgv["lith_dip_deg"])))))
        jj = np.arange(ny, dtype=np.float64)[:, None]
        ii = np.arange(nx, dtype=np.float64)[None, :]
        y = (jj + 0.5) * dy
        x = (ii + 0.5) * dx
        dy_c = y - yc
        y_tilde = (2.0 * y / Ly - 1.0) if Ly > 0.0 else np.zeros_like(y)
        x_ref = float(cfgv["lith_x0_m"]) + tan_str * dy_c + float(cfgv["lith_kappa"]) * dy_c * dy_c
        s_bed = (x - x_ref) * cos_str
        zeta = zeta + s_bed * tan_dip - float(cfgv["lith_plunge_y"]) * y_tilde

    inv_w = 1.0 / max(2.0, float(cfgv["lith_trans_w"]))
    z_mid1 = float(cfgv["z0"]) + float(cfgv["lith_z_mid"])
    half_h1 = 0.5 * max(4.0, float(cfgv["lith_thick"]))
    r1 = min(1.0, max(1.0e-5, float(cfgv["lith_K_ratio"])))
    log_r1 = math.log(r1)
    m1 = 0.5 * (np.tanh((zeta - (z_mid1 - half_h1)) * inv_w) - np.tanh((zeta - (z_mid1 + half_h1)) * inv_w))
    has_bed2 = (lith_mode >= 2)
    if has_bed2:
        z_mid2 = z_mid1 + float(cfgv["lith2_z_offset"])
        half_h2 = 0.5 * max(4.0, float(cfgv["lith2_thick"]))
        r2 = min(1.0, max(1.0e-5, float(cfgv["lith2_K_ratio"])))
        log_r2 = math.log(r2)
        m2 = 0.5 * (np.tanh((zeta - (z_mid2 - half_h2)) * inv_w) - np.tanh((zeta - (z_mid2 + half_h2)) * inv_w))
    else:
        m2 = np.zeros_like(m1)
        r2 = 1.0
        log_r2 = 0.0
    hard_frac = np.clip(m1 + m2, 0.0, 1.0)
    if int(cfgv["lith_log_blend"]) != 0:
        mult = np.exp(m1 * log_r1 + (m2 * log_r2 if has_bed2 else 0.0))
    else:
        mult = 1.0 - (1.0 - r1) * m1
        if has_bed2:
            mult = mult * (1.0 - (1.0 - r2) * m2)
    K_r_arr = K_r * mult
    return {
        "zeta": np.ascontiguousarray(zeta, dtype=np.float64),
        "hard_frac": np.ascontiguousarray(hard_frac, dtype=np.float64),
        "K_r_arr": np.ascontiguousarray(K_r_arr, dtype=np.float64),
    }



def generate_pink_noise_ic(seed_id, nx=NX, ny=NY, dx=DX):
    """Exact deterministic SHA-256-seeded 2D isotropic pink-noise microrelief generator (zero DEM input):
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


def assert_firewall_zero_dem_ic(R0, H0, seed_id):
    """Anti-mixing Firewall F1: verify exact bit-level equality of IC to deterministic pink noise
    and exact zero H0 (guaranteeing ZERO Elder Creek DEM injection)."""
    z_exp, meta = generate_pink_noise_ic(seed_id)
    R0 = np.asarray(R0, dtype=np.float64)
    H0 = np.asarray(H0, dtype=np.float64)
    if R0.shape != (NY, NX) or H0.shape != (NY, NX):
        raise GuardError("Firewall F1: IC shape mismatch")
    if not np.array_equal(R0, z_exp):
        raise GuardError("Firewall F1: R0 does not match locked deterministic pink-noise IC %s" % seed_id)
    if float(np.max(np.abs(H0))) != 0.0:
        raise GuardError("Firewall F1: H0 must be identically 0.0")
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


def _solver_child_main(conn, lib_abs, lib_sha, repo_root_str, cfg_values, R0, H0):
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
        N = int(cfg_values["nx"]) * int(cfg_values["ny"])
        R0c = np.ascontiguousarray(R0, dtype=np.float64).ravel()
        H0c = np.ascontiguousarray(H0, dtype=np.float64).ravel()
        if R0c.size != N or H0c.size != N:
            raise GuardError("override size mismatch")
        out_eta = np.empty(N, dtype=np.float64)
        out_R = np.empty(N, dtype=np.float64)
        out_H = np.empty(N, dtype=np.float64)
        diag = SimDiagnostics()
        null = dp()
        t1 = time.perf_counter()
        rc = fn(
            ctypes.byref(cfg), null, R0c.ctypes.data_as(dp), H0c.ctypes.data_as(dp),
            out_eta.ctypes.data_as(dp), out_R.ctypes.data_as(dp), out_H.ctypes.data_as(dp),
            null, null, null, null, ctypes.c_int32(0), ctypes.byref(diag),
        )
        t2 = time.perf_counter()
        msg = {
            "rc": int(rc),
            "diag": {
                f[0]: (int(getattr(diag, f[0])) if f[1] is _I else finite_or_none(getattr(diag, f[0])))
                for f in SIMDIAG_FIELDS
            },
            "eta": out_eta,
            "R": out_R,
            "H": out_H,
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



def run_solver_in_child(repo_root, cfg_values, R0, H0, timeout_s, target=None):
    """Spawn a fresh Python interpreter, run exactly one solver call, enforce hard wall cap,
    and normalize msg['ok'] cleanly (BLK-01 fix: contract parity with _solver_child_main)."""
    ctx = multiprocessing.get_context("spawn")
    rconn, wconn = ctx.Pipe(duplex=False)
    e0_pin = UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_dylib"]
    lib_abs = str(Path(repo_root) / e0_pin["path"])
    tgt = target if target is not None else _solver_child_main
    p = ctx.Process(
        target=tgt,
        args=(wconn, lib_abs, e0_pin["sha256"], str(repo_root), cfg_values, R0, H0),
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


def _unpack_solver_arrays_2d(res, ny=NY, nx=NX):
    """Validate and unpack solver output arrays (BLK-01 & BLK-02 fix):
    Explicitly verifies timeout/error/rc/diag.ok/ok flag, accepts flat 1D (ny*nx,) arrays emitted
    by _solver_child_main OR 2D (ny, nx) arrays, reshapes to contiguous float64 (ny, nx), and
    checks 100% finiteness. Returns (True, (eta, R, H), None) or (False, None, reason_str)."""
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
    return True, (out[0], out[1], out[2]), None


class SolverBudget(object):
    def __init__(self, max_calls):
        self.max_calls = int(max_calls)
        self.used = 0

    def consume(self):
        if self.used >= self.max_calls:
            raise GuardError("solver call cap exceeded (%d)" % self.max_calls)
        self.used += 1


# ----------------------------------------------------------------------------------------
# D8 flow routing & target-independent geomorphometric, stratigraphic & spectral metrics
# ----------------------------------------------------------------------------------------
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
    """D8 priority-flood topology on full (ny, nx) grid."""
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
    return {
        "zf": zf, "recv": recv, "L": L, "A_m2": A,
        "order": order, "pits": pits, "downhill_ok": downhill_ok,
    }


def compute_solid_pore_closure_flat(R, H, R0, H0, diag, cfgv):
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
            "complete_diag_budget": False,
            "M_init_m3": M_init,
            "M_final_m3": M_final,
            "dM_obs_m3": dM_obs,
            "dM_exp_m3": None,
            "rel_closure_err": None,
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
        "complete_diag_budget": True,
        "M_init_m3": M_init,
        "M_final_m3": M_final,
        "dM_obs_m3": dM_obs,
        "dM_exp_m3": dM_exp,
        "denom_m3": denom,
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


def compute_steep_slope_guard(eta, H, hard_frac, cfgv):
    """Unit-consistent ADV-03 steep-slope guard mirroring space_lem.cpp L1786-L1886 exactly:
    S_c_face = 0.5 * (cell_Sc[a] + cell_Sc[b]), identically 1.25 on soft rock / NC-1 and <= 1.55 on bare hard caprock.
    Also logs raw 4nb > 1.25, 4nb > 1.55, cgrad > 1.25, and interior face exceedance count."""
    eta = np.asarray(eta, dtype=np.float64)
    H = np.asarray(H, dtype=np.float64)
    hf = np.asarray(hard_frac, dtype=np.float64)
    dx = float(cfgv["dx"])
    dy = float(cfgv["dy"])
    Sc_base = max(1e-3, float(cfgv["S_crit"]))
    is_linear = (Sc_base >= 1.0e4)
    use_cliff = (int(cfgv["cliff_diff_enable"]) != 0 and not is_linear)
    Sc_cliff = max(Sc_base, float(cfgv["S_cliff"]) if float(cfgv["S_cliff"]) > 0.0 else 1.55)
    inv_Hs = 1.0 / max(1e-3, float(cfgv["H_star"]))
    if use_cliff:
        cover_exp = np.where(H > 1e-15, np.exp(-H * inv_Hs), 1.0)
        chi_cliff = np.clip(hf * cover_exp, 0.0, 1.0)
        cell_Sc = Sc_base + chi_cliff * (Sc_cliff - Sc_base)
    else:
        cell_Sc = np.full_like(eta, Sc_base)

    sx_face = np.abs(eta[:, 1:] - eta[:, :-1]) / dx
    sy_face = np.abs(eta[1:, :] - eta[:-1, :]) / dy
    Sc_x = 0.5 * (cell_Sc[:, 1:] + cell_Sc[:, :-1])
    Sc_y = 0.5 * (cell_Sc[1:, :] + cell_Sc[:-1, :])

    # Per interior cell (1..ny-2, 1..nx-2): check all 4 incident cardinal faces
    ex_left = sx_face[1:-1, :-1] > Sc_x[1:-1, :-1]
    ex_right = sx_face[1:-1, 1:] > Sc_x[1:-1, 1:]
    ex_down = sy_face[:-1, 1:-1] > Sc_y[:-1, 1:-1]
    ex_up = sy_face[1:, 1:-1] > Sc_y[1:, 1:-1]
    cell_gt_Sc_eff = ex_left | ex_right | ex_down | ex_up
    n_cells_gt_Sc_eff = int(np.sum(cell_gt_Sc_eff))

    max4_int = np.maximum(
        np.maximum(sx_face[1:-1, :-1], sx_face[1:-1, 1:]),
        np.maximum(sy_face[:-1, 1:-1], sy_face[1:, 1:-1]),
    )
    n_4nb_gt_1p25 = int(np.sum(max4_int > 1.25))
    n_4nb_gt_1p55 = int(np.sum(max4_int > 1.55))

    # Interior face count (unique X/Y faces touching interior)
    n_faces_gt_Sc = int(np.sum(sx_face[1:-1, :] > Sc_x[1:-1, :]) + np.sum(sy_face[:, 1:-1] > Sc_y[:, 1:-1]))

    gy, gx = np.gradient(eta, dx)
    cgrad = np.hypot(gx, gy)
    n_cgrad_gt_1p25 = int(np.sum(cgrad[1:-1, 1:-1] > 1.25))
    max_s_grid = float(max(np.max(sx_face), np.max(sy_face)))
    return {
        "n_4nb_gt_Sc_eff": n_cells_gt_Sc_eff,
        "frac_4nb_gt_Sc_eff": float(n_cells_gt_Sc_eff) / float(INTERIOR_CELLS),
        "n_faces_gt_Sc_face": n_faces_gt_Sc,
        "n_4nb_gt_1p25": n_4nb_gt_1p25,
        "n_4nb_gt_1p55": n_4nb_gt_1p55,
        "n_cgrad_gt_1p25": n_cgrad_gt_1p25,
        "max_slope_final_grid": max_s_grid,
        "cell_Sc_min_interior": float(np.min(cell_Sc[1:-1, 1:-1])),
        "cell_Sc_max_interior": float(np.max(cell_Sc[1:-1, 1:-1])),
        "cgrad": cgrad,
        "max4_int": max4_int,
    }


def _weighted_median(values, weights):
    if not values:
        return None
    pairs = sorted(zip(values, weights), key=lambda x: x[0])
    tot = sum(w for _, w in pairs)
    if tot <= 0.0:
        return None
    half = 0.5 * tot
    cum = 0.0
    for idx, (val, w) in enumerate(pairs):
        cum += w
        if cum >= half:
            if cum == half and idx + 1 < len(pairs):
                return 0.5 * (float(val) + float(pairs[idx + 1][0]))
            return float(val)
    return float(pairs[-1][0])


def compute_xband_slope_contrast(cgrad, mask_upper, mask_lower, interior, max4_full=None, A_m2=None):
    """6-strip E-W x-band-matched cliff-vs-substratum slope ratio (BLK-02 & R2-ADV-03):
    Partitions 198 interior columns into 6 strips of 33 cols (825 m each, < +/-7% local U spread)."""
    ny, nx = cgrad.shape
    ratios, med_u_list, med_l_list, weights = [], [], [], []
    strips_detail = []
    cw_ratios, cw_weights = [], []
    r4_ratios, r4_weights = [], []
    p90_ratios, p90_weights = [], []
    for b in range(XBAND_N_STRIPS):
        c0 = 1 + b * XBAND_STRIP_COLS
        c1 = c0 + XBAND_STRIP_COLS
        band = np.zeros((ny, nx), dtype=bool)
        band[1:-1, c0:c1] = True
        bu = mask_upper & band & interior
        bl = mask_lower & band & interior
        nu, nl = int(np.sum(bu)), int(np.sum(bl))
        entry = {"strip": b, "col_range": [c0, c1 - 1], "n_upper": nu, "n_lower": nl, "valid": False}
        if nu >= XBAND_MIN_CELLS_PER_UNIT and nl >= XBAND_MIN_CELLS_PER_UNIT:
            mu = float(np.median(cgrad[bu]))
            ml = float(np.median(cgrad[bl]))
            if ml > 1e-9:
                r = mu / ml
                w = float(nu + nl)
                ratios.append(r)
                med_u_list.append(mu)
                med_l_list.append(ml)
                weights.append(w)
                entry.update({"valid": True, "med_upper": mu, "med_lower": ml, "ratio": r})
                p90_u = float(np.percentile(cgrad[bu], 90.0))
                p90_l = float(np.percentile(cgrad[bl], 90.0))
                if p90_l > 1e-9:
                    p90_ratios.append(p90_u / p90_l)
                    p90_weights.append(w)
                if max4_full is not None:
                    m4u = float(np.median(max4_full[bu]))
                    m4l = float(np.median(max4_full[bl]))
                    if m4l > 1e-9:
                        r4_ratios.append(m4u / m4l)
                        r4_weights.append(w)
        if A_m2 is not None:
            cw = (A_m2 >= 0.01e6)
            bu_cw = bu & cw
            bl_cw = bl & cw
            nu_cw, nl_cw = int(np.sum(bu_cw)), int(np.sum(bl_cw))
            if nu_cw >= 10 and nl_cw >= 10:
                mu_cw = float(np.median(cgrad[bu_cw]))
                ml_cw = float(np.median(cgrad[bl_cw]))
                if ml_cw > 1e-9:
                    cw_ratios.append(mu_cw / ml_cw)
                    cw_weights.append(float(nu_cw + nl_cw))
        strips_detail.append(entry)

    return {
        "n_valid_strips": len(ratios),
        "R_slope_xband": _weighted_median(ratios, weights),
        "slope_med_hard_xband": _weighted_median(med_u_list, weights),
        "slope_med_soft_xband": _weighted_median(med_l_list, weights),
        "R_slope_xband_p90_companion": _weighted_median(p90_ratios, p90_weights),
        "R_slope_xband_4nb_companion": _weighted_median(r4_ratios, r4_weights),
        "R_slope_xband_canyon_wall_A001_companion": _weighted_median(cw_ratios, cw_weights),
        "strips": strips_detail,
    }




def compute_tilt_alignment(topo, interior):
    """Down-tilt alignment (ADV-01 orientation guard):
    Cartesian West (-1, 0) == NumPy (drow=0, dcol=-1); isotropic 4-edge f_exit_W = 0.25."""
    recv = topo["recv"]
    A_m2 = topo["A_m2"]
    ny, nx = recv.shape
    ch = interior & (A_m2 >= 0.25e6) & (recv >= 0)
    rr, cc = np.where(ch)
    if rr.size > 0:
        vv = recv[rr, cc]
        vr = vv // nx
        vc = vv % nx
        dr = (vr - rr).astype(np.float64)
        dc = (vc - cc).astype(np.float64)
        norm = np.hypot(dr, dc)
        vx = dc / norm  # Cartesian East (+x)
        vy = dr / norm  # Cartesian North (+y)
        mu_tilt = float(np.mean(-vx))  # projection onto West (-1, 0) == NumPy (0, -1)
        mu_y = float(np.mean(-vy))     # projection onto South (0, -1) == NumPy (-1, 0)
        resultant_R = float(math.hypot(float(np.mean(vx)), float(np.mean(vy))))
    else:
        mu_tilt = None
        mu_y = None
        resultant_R = None

    # Trace every interior cell to its perimeter exit edge (exact O(N) downstream propagation)
    rf = recv.ravel().tolist()
    order = topo["order"].tolist()  # descending zf -> reverse is downstream-to-upstream
    exit_node = list(range(ny * nx))
    for u in reversed(order):
        v = rf[u]
        if v >= 0:
            exit_node[u] = exit_node[v]

    w_W = w_E = w_S = w_N = 0.0
    for r in range(1, ny - 1):
        base = r * nx
        for c in range(1, nx - 1):
            ex = exit_node[base + c]
            er, ec = divmod(ex, nx)
            edges = []
            if ec == 0:
                edges.append("W")
            if ec == nx - 1:
                edges.append("E")
            if er == 0:
                edges.append("S")
            if er == ny - 1:
                edges.append("N")
            if edges:
                share = 1.0 / float(len(edges))
                for e in edges:
                    if e == "W":
                        w_W += share
                    elif e == "E":
                        w_E += share
                    elif e == "S":
                        w_S += share
                    else:
                        w_N += share
    tot = w_W + w_E + w_S + w_N
    if tot > 0.0:
        fW, fE, fS, fN = w_W / tot, w_E / tot, w_S / tot, w_N / tot
    else:
        fW = fE = fS = fN = None
    return {
        "n_ch_cells_A025": int(rr.size),
        "mu_tilt": mu_tilt,
        "mu_x": mu_tilt,
        "mu_y": mu_y,
        "trunk_flow_resultant_R": resultant_R,
        "f_exit_W": fW,
        "f_exit_E": fE,
        "f_exit_S": fS,
        "f_exit_N": fN,
    }


def compute_hack_and_concavity(eta, topo, interior):
    """Dd (A >= 0.10 km^2), valley spacing 2*EDT, Hack's law (h, R^2), and concavity theta."""
    from scipy import ndimage
    ny, nx = eta.shape
    A_m2 = topo["A_m2"]
    L = topo["L"]
    recv = topo["recv"]
    ch010 = interior & (A_m2 >= 0.10e6)
    n_ch = int(np.sum(ch010))
    dd = float(np.sum(L[ch010])) / 1000.0 / INTERIOR_AREA_KM2
    if n_ch > 0:
        edt = ndimage.distance_transform_edt(~ch010)
        val_sp = float(2.0 * np.mean(edt[interior]) * DX)
    else:
        val_sp = None

    # Exact O(N) longest upstream flow path L_up (in meters)
    rf = recv.ravel().tolist()
    Lf = L.ravel().tolist()
    L_up = [0.0] * (ny * nx)
    for u in topo["order"].tolist():
        v = rf[u]
        if v >= 0:
            cand = L_up[u] + Lf[u]
            if cand > L_up[v]:
                L_up[v] = cand
    L_up_arr = np.asarray(L_up, dtype=np.float64).reshape(ny, nx)

    sel_h = ch010 & (L_up_arr > 0.0)
    if int(np.sum(sel_h)) >= 5:
        x_h = np.log10(A_m2[sel_h] / 1.0e6)
        y_h = np.log10(L_up_arr[sel_h] / 1000.0)
        if float(np.std(x_h)) > 1e-12 and float(np.std(y_h)) > 1e-12:
            slope_h, int_h = np.polyfit(x_h, y_h, 1)
            yhat = int_h + slope_h * x_h
            ss_res = float(np.sum((y_h - yhat) ** 2))
            ss_tot = float(np.sum((y_h - float(np.mean(y_h))) ** 2))
            hack_h = float(slope_h)
            hack_r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0.0 else None
        else:
            hack_h, hack_r2 = None, None
    else:
        hack_h, hack_r2 = None, None

    # Local D8 slope and concavity theta over A >= 0.10 km^2, S > 1e-4
    eta_f = eta.ravel()
    S_d8 = np.zeros(ny * nx, dtype=np.float64)
    act = np.flatnonzero(recv.ravel() >= 0)
    if act.size > 0:
        v_act = recv.ravel()[act]
        L_act = L.ravel()[act]
        valid_l = L_act > 0.0
        a_v = act[valid_l]
        S_d8[a_v] = np.maximum(0.0, (eta_f[a_v] - eta_f[v_act[valid_l]]) / L_act[valid_l])
    S_d8 = S_d8.reshape(ny, nx)

    sel_t = ch010 & (S_d8 > 1.0e-4)
    if int(np.sum(sel_t)) >= 5:
        x_t = np.log10(A_m2[sel_t])
        y_t = np.log10(S_d8[sel_t])
        if float(np.std(x_t)) > 1e-12:
            slope_t, _ = np.polyfit(x_t, y_t, 1)
            theta_all = float(-slope_t)
        else:
            theta_all = None
    else:
        theta_all = None

    return {
        "n_ch_cells_A010": n_ch,
        "Dd_km_per_km2": dd,
        "valley_spacing_2edt_m": val_sp,
        "hack_h": hack_h,
        "hack_r2": hack_r2,
        "theta_all": theta_all,
        "S_d8": S_d8,
    }


def plane_detrend(z):
    z = np.asarray(z, dtype=np.float64)
    ny, nx = z.shape
    yy, xx = np.meshgrid(np.arange(ny, dtype=np.float64), np.arange(nx, dtype=np.float64), indexing="ij")
    A = np.column_stack([np.ones(z.size, dtype=np.float64), xx.ravel(), yy.ravel()])
    coef, _, _, _ = np.linalg.lstsq(A, z.ravel(), rcond=None)
    return z - (coef[0] + coef[1] * xx + coef[2] * yy)


def compute_e_grid_iso_decomposition(z_int, dx=DX):
    """Target-independent 2-4-cell axial spectral energy ratio E_grid_iso AND exact Parseval
    cardinal (0/90 deg) vs diagonal (45/135 deg) decomposition on plane-detrended interior."""
    z_det = plane_detrend(z_int)
    h, w = z_det.shape
    if float(np.max(np.abs(z_det))) <= 1e-12:
        return None
    win = np.outer(np.hanning(h), np.hanning(w))
    P = np.abs(np.fft.fft2(z_det * win)) ** 2
    fx = np.fft.fftfreq(w)[None, :]  # cycles/cell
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

    p_card = float(np.sum(P[m_card]))
    p_diag = float(np.sum(P[m_diag]))
    return {
        "E_grid_iso": _norm_ratio(grid_band),
        "cardinal_0_90_ratio": _norm_ratio(m_card),
        "cardinal_0_ratio": _norm_ratio(m0),
        "cardinal_90_ratio": _norm_ratio(m90),
        "diagonal_45_135_ratio": _norm_ratio(m_diag),
        "diagonal_45_ratio": _norm_ratio(m45),
        "diagonal_135_ratio": _norm_ratio(m135),
        "band_2_4_total_power": tot_p,
        "band_2_4_cardinal_power_frac": p_card / tot_p,
        "band_2_4_diagonal_power_frac": p_diag / tot_p,
        "n_band_modes": n_band,
        "n_grid_modes": n_grid,
        "n_cardinal_modes": int(np.sum(m_card)),
        "n_diagonal_modes": int(np.sum(m_diag)),
    }


def compute_e_grid_iso_flat(z_int, dx=DX):
    """Target-independent 2-4-cell axial spectral energy ratio E_grid_iso on plane-detrended interior."""
    dec = compute_e_grid_iso_decomposition(z_int, dx=dx)
    return None if dec is None else dec["E_grid_iso"]


def compute_flute_4_8_excess(z_int, dx=DX):
    """Target-independent 4-8-cell fluting excess (BLK-04 & R2-ADV-01):
      1. Plane-detrend interior eta -> z_det; multiply by 2D Hann window; P_2D = |FFT2|^2.
      2. Off-axis mask: |theta - n*pi/4| > 5 deg around {0, 45, 90, 135} deg.
      3. Bin off-axis P_2D over lambda in [200, 1000] m into 12 equal log-k bins using
         bx = mean(ln k) and by = ln(mean(P_2D)) (R2-ADV-01 — NOT mean(ln P_2D)!).
         OLS fit ln P_fit(k) = c_0 - beta_2D * ln k.
      4. flute_4_8_excess = sum_{lam in [100,200] m, off-axis} P_2D / sum_{...} exp(c_0 - beta_2D * ln k).
    Zero Elder Creek denominator (100% Firewall F1/F2/F5 compliant)."""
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
        if b < 11:
            sel = (lk_ref >= edges[b]) & (lk_ref < edges[b + 1])
        else:
            sel = (lk_ref >= edges[b]) & (lk_ref <= edges[b + 1])
        if np.any(sel):
            mp = float(np.mean(P_ref[sel]))
            if mp > 0.0:
                bx.append(float(np.mean(lk_ref[sel])))
                by.append(math.log(mp))  # R2-ADV-01: ln(mean(P_2D)), NOT mean(ln P_2D)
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
        "P_obs_4_8_off": P_obs,
        "P_fit_4_8_off": P_fit,
    }



# ---------------------------------------------------------------------------
# CP112 / PROTOCOL_NC1_CLOSURE_V1 Core Physics & Metrics:
#   - Exact w_virt = 0 continuous-eta crossing interpolation
#   - Symmetric 3-contour paired band {hf_ref - 0.10, hf_ref, hf_ref + 0.10}
#   - Exact eta(chi) linear R^2 & RMS fit (theta_ref = 0.5, A >= 0.25 km^2, s >= 100 m)
#   - Execute-only SHA-verified ATT-111-C NC-1 bit-parity anchor loader
# ---------------------------------------------------------------------------
def compute_eta_chi_r2(s_arr, eta_arr, A_arr, theta_ref=ETA_CHI_THETA_REF,
                       A0_m2=ETA_CHI_A0_M2, s_min_m=ETA_CHI_S_MIN_M):
    """Integrate chi(s) = integral_0^s (A0 / A(u))^theta_ref du via trapezoid rule from mouth (s=0)
    upstream, then compute OLS linear fit eta(chi) = a + b*chi over (A >= 0.25 km^2 & s >= 100 m)."""
    s_arr = np.asarray(s_arr, dtype=np.float64)
    eta_arr = np.asarray(eta_arr, dtype=np.float64)
    A_arr = np.asarray(A_arr, dtype=np.float64)
    integrand = (float(A0_m2) / np.maximum(A_arr, 1.0)) ** float(theta_ref)
    ds = np.diff(s_arr)
    chi = np.zeros_like(s_arr, dtype=np.float64)
    if ds.size > 0:
        chi[1:] = np.cumsum(0.5 * (integrand[:-1] + integrand[1:]) * ds)
    m = (A_arr >= 0.25e6) & (s_arr >= float(s_min_m)) & np.isfinite(eta_arr) & np.isfinite(chi)
    n = int(np.sum(m))
    if n < 3:
        return {"n_pts": n, "r2": None, "ksn_chi": None, "intercept_m": None, "rms_m": None, "chi": chi}
    x = chi[m]
    y = eta_arr[m]
    xm = float(np.mean(x))
    ym = float(np.mean(y))
    dx = x - xm
    dy = y - ym
    sxx = float(np.sum(dx * dx))
    syy = float(np.sum(dy * dy))
    if sxx <= 0.0 or syy <= 0.0:
        return {"n_pts": n, "r2": None, "ksn_chi": None, "intercept_m": None, "rms_m": None, "chi": chi}
    slope = float(np.sum(dx * dy) / sxx)
    intercept = ym - slope * xm
    resid = y - (intercept + slope * x)
    r2 = 1.0 - float(np.sum(resid * resid)) / syy
    rms_m = float(np.sqrt(np.mean(resid * resid)))
    return {
        "n_pts": n,
        "r2": r2,
        "ksn_chi": slope,
        "intercept_m": intercept,
        "rms_m": rms_m,
        "chi": chi,
    }


def extract_trunks_w_virt_zero(eta, topo, eta_c_m, max_trunks=5, H=None, H_star=0.5):
    """Extract all A >= 0.25 km^2 mainstem trunks and evaluate exact w_virt = 0
    continuous-eta linear-interpolated virtual-contact crossing s_c (eta(s_c) = eta_c_m),
    sharp indicator masks (eta >= eta_c_m vs eta < eta_c_m), lip [0, +150 m], off-lip
    [+100, +350 m], off-apron [-450, -150 m], knickzone peak offset |dx_kz|, and eta(chi) R^2."""
    ny, nx = eta.shape
    recv = topo["recv"]
    L = topo["L"]
    A_m2 = topo["A_m2"]
    N = ny * nx
    rf = recv.ravel().tolist()
    donors = [[] for _ in range(N)]
    for u, v in enumerate(rf):
        if v >= 0:
            donors[v].append(u)

    is_out = np.zeros((ny, nx), dtype=bool)
    is_out[0, :] = True
    is_out[-1, :] = True
    is_out[:, 0] = True
    is_out[:, -1] = True
    out_flat = is_out.ravel()
    A_flat = A_m2.ravel()
    eta_flat = eta.ravel()
    L_flat = L.ravel()
    H_flat = np.asarray(H, dtype=np.float64).ravel() if H is not None else None

    mouths = []
    for r in range(1, ny - 1):
        for c in range(1, nx - 1):
            u = r * nx + c
            v = rf[u]
            if v >= 0 and out_flat[v] and A_flat[u] >= 0.25e6:
                mouths.append((float(A_flat[u]), -r, -c, u))
    mouths.sort(reverse=True)

    trunks_all = []
    qualifying = []
    eta_c = float(eta_c_m)

    for rank_idx, (a_mouth, _nr, _nc, u0) in enumerate(mouths):
        nodes = [u0]
        s_list = [0.0]
        cur = u0
        while True:
            ds = donors[cur]
            if not ds:
                break
            best_d = max(ds, key=lambda d: (A_flat[d], -(d // nx), -(d % nx)))
            if best_d in nodes:
                break
            step_len = float(L_flat[best_d]) if L_flat[best_d] > 0.0 else DX
            s_list.append(s_list[-1] + step_len)
            nodes.append(best_d)
            cur = best_d

        nodes_arr = np.asarray(nodes, dtype=np.int64)
        s_arr = np.asarray(s_list, dtype=np.float64)
        A_arr = A_flat[nodes_arr]
        eta_arr = eta_flat[nodes_arr]
        ksn_arr = np.zeros(nodes_arr.size, dtype=np.float64)
        S_arr = np.zeros(nodes_arr.size, dtype=np.float64)
        for k_i, u_i in enumerate(nodes):
            v_i = rf[u_i]
            if v_i >= 0 and L_flat[u_i] > 0.0:
                sl = max(0.0, (eta_flat[u_i] - eta_flat[v_i]) / L_flat[u_i])
                S_arr[k_i] = sl
                ksn_arr[k_i] = sl * math.sqrt(A_flat[u_i])

        chi_fit = compute_eta_chi_r2(s_arr, eta_arr, A_arr)
        chi_arr = chi_fit["chi"]
        chi_summary = {k: v for k, v in chi_fit.items() if k != "chi"}

        t_info = {
            "rank": rank_idx + 1,
            "mouth_rc": [int(u0 // nx), int(u0 % nx)],
            "A_mouth_km2": a_mouth / 1.0e6,
            "n_nodes": int(nodes_arr.size),
            "s_max_m": float(s_arr[-1]),
            "eta_max_A025_m": float(np.max(eta_arr[A_arr >= 0.25e6])) if np.any(A_arr >= 0.25e6) else None,
            "eta_chi_fit": chi_summary,
            "crossing": None,
            "_profile": {
                "s_m": s_arr, "eta_m": eta_arr, "ksn_m": ksn_arr,
                "A_m2": A_arr, "nodes": nodes_arr, "chi": chi_arr,
            },
        }
        trunks_all.append(t_info)

        # Continuous-eta exact crossing interpolation (w_virt -> 0+ limit) at A_interp >= 0.25 km^2
        if len(qualifying) < max_trunks:
            cross_idx = None
            s_c = None
            A_c = None
            for k_i in range(nodes_arr.size - 1):
                if A_arr[k_i] < 0.25e6 and A_arr[k_i + 1] < 0.25e6:
                    continue
                e0, e1 = float(eta_arr[k_i]), float(eta_arr[k_i + 1])
                if e0 < eta_c and e1 >= eta_c and (e1 - e0) > 1e-12:
                    frac_c = (eta_c - e0) / (e1 - e0)
                    A_interp = float(A_arr[k_i] + frac_c * (A_arr[k_i + 1] - A_arr[k_i]))
                    if A_interp >= 0.25e6:
                        s_c = float(s_arr[k_i] + frac_c * (s_arr[k_i + 1] - s_arr[k_i]))
                        A_c = A_interp
                        cross_idx = k_i
                        break

            if cross_idx is not None:
                up_mask = (s_arr >= s_c) & (s_arr <= s_c + 150.0) & (eta_arr >= eta_c)
                offlip_mask = (s_arr >= s_c + 100.0) & (s_arr <= s_c + 350.0) & (eta_arr >= eta_c)
                dn_mask = (s_arr >= s_c - 450.0) & (s_arr <= s_c - 150.0) & (eta_arr < eta_c)
                if np.any(up_mask) and np.any(dn_mask):
                    ksn_up = float(np.median(ksn_arr[up_mask]))
                    ksn_dn = float(np.median(ksn_arr[dn_mask]))
                    if ksn_dn > 1e-9:
                        r_ksn = ksn_up / ksn_dn
                        ksn_off = float(np.median(ksn_arr[offlip_mask])) if np.any(offlip_mask) else None
                        r_off = (ksn_off / ksn_dn) if ksn_off is not None else None
                        ch_idx = np.where(A_arr >= 0.10e6)[0]
                        ch_int = ch_idx[ch_idx >= 1] if np.any(ch_idx >= 1) else ch_idx
                        if ch_int.size >= 1:
                            pk_local = ch_int[int(np.argmax(ksn_arr[ch_int]))]
                            s_pk = float(s_arr[pk_local])
                            dx_knick = abs(s_pk - s_c)
                            ksn_pk = float(ksn_arr[pk_local])
                        else:
                            s_pk, dx_knick, ksn_pk = None, None, None
                        off_H_med = lip_H_med = None
                        if H_flat is not None:
                            H_arr = H_flat[nodes_arr]
                            off_H_med = float(np.median(H_arr[dn_mask]))
                            lip_H_med = float(np.median(H_arr[up_mask]))
                        cr = {
                            "rank": rank_idx + 1,
                            "mouth_rc": [int(u0 // nx), int(u0 % nx)],
                            "A_mouth_km2": a_mouth / 1.0e6,
                            "s_c_m": s_c,
                            "A_c_km2": A_c / 1.0e6,
                            "n_up": int(np.sum(up_mask)),
                            "n_dn": int(np.sum(dn_mask)),
                            "n_offlip": int(np.sum(offlip_mask)),
                            "ksn_up_lip_med": ksn_up,
                            "ksn_dn_offapron_med": ksn_dn,
                            "ksn_offlip_med": ksn_off,
                            "R_ksn_contact": r_ksn,
                            "R_ksn_offlip": r_off,
                            "s_knick_peak_m": s_pk,
                            "ksn_peak_m": ksn_pk,
                            "dx_knick_m": dx_knick,
                            "eta_chi_r2": chi_summary["r2"],
                            "eta_chi_ksn": chi_summary["ksn_chi"],
                            "eta_chi_rms_m": chi_summary["rms_m"],
                            "off_apron_H_med_m": off_H_med,
                            "lip_H_med_m": lip_H_med,
                        }
                        t_info["crossing"] = cr
                        qualifying.append(cr)

    r_vals = [q["R_ksn_contact"] for q in qualifying]
    off_vals = [q["R_ksn_offlip"] for q in qualifying if q["R_ksn_offlip"] is not None]
    dx_vals = [q["dx_knick_m"] for q in qualifying if q["dx_knick_m"] is not None]
    r2_vals = [q["eta_chi_r2"] for q in qualifying if q["eta_chi_r2"] is not None]
    rms_vals = [q["eta_chi_rms_m"] for q in qualifying if q["eta_chi_rms_m"] is not None]

    return {
        "eta_c_m": eta_c,
        "n_mouths_A025": len(mouths),
        "n_crossing_trunks": len(qualifying),
        "R_ksn_contact_med": float(np.median(r_vals)) if r_vals else None,
        "R_ksn_contact_mean": float(np.mean(r_vals)) if r_vals else None,
        "R_ksn_offlip_med": float(np.median(off_vals)) if off_vals else None,
        "dx_kz_contact_med_m": float(np.median(dx_vals)) if dx_vals else None,
        "eta_chi_r2_min": float(min(r2_vals)) if r2_vals else None,
        "eta_chi_r2_med": float(np.median(r2_vals)) if r2_vals else None,
        "eta_chi_rms_max_m": float(max(rms_vals)) if rms_vals else None,
        "qualifying": qualifying,
        "trunks_all": trunks_all,
    }


def compute_3band_ksn_w0(eta, topo, interior, hf_ref, deltas=THREE_BAND_DELTAS):
    """Symmetric 3-contour paired band {hf_ref - 0.10, hf_ref, hf_ref + 0.10} under w_virt = 0.
    Pools all qualifying trunk crossings across the 3 contours for per-arm C3b evaluation."""
    contour_details = []
    pooled_vals = []
    for dh in deltas:
        q_hard = float(hf_ref) + float(dh)
        eta_c = float(np.quantile(eta[interior], 1.0 - q_hard))
        res = extract_trunks_w_virt_zero(eta, topo, eta_c, max_trunks=5)
        vals = [q["R_ksn_contact"] for q in res["qualifying"]]
        pooled_vals.extend(vals)
        contour_details.append({
            "delta_hf": float(dh),
            "q_hard": q_hard,
            "eta_c_m": eta_c,
            "n_crossing_trunks": len(vals),
            "trunk_R_ksn_values": vals,
            "contour_median": float(np.median(vals)) if vals else None,
        })
    return {
        "hf_ref": float(hf_ref),
        "deltas": [float(d) for d in deltas],
        "n_pooled_trunks": len(pooled_vals),
        "pooled_R_ksn_values": pooled_vals,
        "R_ksn_3band_med": float(np.median(pooled_vals)) if pooled_vals else None,
        "R_ksn_3band_mean": float(np.mean(pooled_vals)) if pooled_vals else None,
        "contours": contour_details,
    }


def _load_frozen_att111c_nc1_parity_npz(repo_root):
    """SOLE allowlisted np.load helper in this runner (execute-only; NEVER called in readiness-check).
    Loads frozen ATT-111-C cp111b_arm04_NC-1_terminal_eta_H.npz strictly after verifying pin path,
    non-denylisted status, zero Elder Creek path tokens, and exact SHA-256 5a1d7e9c..."""
    pin = UPSTREAM_PIN_GROUPS["cp111bc_pins"]["att111c_arm04_npz"]
    rel = pin["path"]
    check_denylist(rel)
    low = rel.lower()
    if "elder_creek" in low or "obsh" in low or "cp108" in low:
        raise GuardError("Firewall F1: forbidden Elder Creek path in parity loader")
    fp = Path(repo_root) / rel
    if not fp.is_file() or fp.is_symlink():
        raise GuardError("Frozen ATT-111-C NC-1 parity .npz missing: %s" % rel)
    actual_sha = sha256_file(fp)
    if actual_sha != pin["sha256"] or fp.stat().st_size != pin["bytes"]:
        raise GuardError("Frozen ATT-111-C NC-1 parity .npz SHA/size mismatch")
    with np.load(fp, allow_pickle=False) as dat:
        out = {k: np.array(dat[k], dtype=np.float64, copy=True) for k in ("eta", "R", "H", "zeta", "w_cum")}
    return out


def compute_nc1_s1_bit_parity(eta, R, H, zeta, w_cum, frozen_arrays):
    """Exact deterministic bit-parity check of ATT-112-C NC-1_s1 vs frozen ATT-111-C NC-1 (5a1d7e9c...)."""
    if frozen_arrays is None:
        return {"checked": False, "exact_match": False}
    cur = {"eta": eta, "R": R, "H": H, "zeta": zeta, "w_cum": w_cum}
    max_abs = {}
    bit_eq = {}
    for k in ("eta", "R", "H", "zeta", "w_cum"):
        a = np.asarray(cur[k], dtype=np.float64)
        b = np.asarray(frozen_arrays[k], dtype=np.float64)
        if a.shape != b.shape:
            max_abs[k] = float("inf")
            bit_eq[k] = False
        else:
            max_abs[k] = float(np.max(np.abs(a - b)))
            bit_eq[k] = bool(np.array_equal(a, b))
    exact_all = bool(
        all(bit_eq[k] for k in ("eta", "R", "H", "zeta", "w_cum"))
        and all(max_abs[k] == 0.0 for k in ("eta", "R", "H", "zeta", "w_cum"))
    )
    return {
        "checked": True,
        "max_abs_eta_m": max_abs["eta"],
        "max_abs_R_m": max_abs["R"],
        "max_abs_H_m": max_abs["H"],
        "max_abs_zeta_m": max_abs["zeta"],
        "max_abs_w_cum_m": max_abs["w_cum"],
        "bit_equal_by_field": bit_eq,
        "exact_match": exact_all,
    }


def compute_nc1_arm_metrics(arm, cfgv, R0, eta, R, H, diag, call_wall_s, parity_arrays=None):
    """Compute complete CP112 / PROTOCOL_NC1_CLOSURE_V1 metrics for one uniform-rock NC-1 arm."""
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
    lith = compute_lagrangian_lithology(R, w_cum, cfgv)
    zeta = lith["zeta"]
    hard_frac = lith["hard_frac"]  # Identically 0.0 everywhere on lith_mode = 0

    closure = compute_solid_pore_closure_flat(R, H, R0, H0, diag, cfgv)
    diff_audit = diffusion_substeps_audit_for_steps(diag, cfgv["n_steps"])
    steep = compute_steep_slope_guard(eta, H, hard_frac, cfgv)
    cgrad = steep.pop("cgrad")
    max4_int = steep.pop("max4_int")
    max4_full = np.zeros_like(eta)
    max4_full[1:-1, 1:-1] = max4_int

    parity = (
        compute_nc1_s1_bit_parity(eta, R, H, zeta, w_cum, parity_arrays)
        if arm.get("requires_att111c_bit_parity")
        else {"checked": False, "exact_match": None}
    )

    interior = np.zeros((NY, NX), dtype=bool)
    interior[1:-1, 1:-1] = True
    z_int = eta[interior]
    z_min = float(np.min(z_int))
    z_max = float(np.max(z_int))
    relief = z_max - z_min
    hi = float((np.mean(z_int) - z_min) / relief) if relief > 1e-12 else 0.0

    topo = d8_topology(eta, dx=DX)
    A_m2 = topo["A_m2"]
    L_m = topo["L"]
    ch_a010 = interior & (A_m2 >= 0.10e6)
    Dd = float(np.sum(L_m[ch_a010]) / 1000.0) / INTERIOR_AREA_KM2

    # Paired frozen FS anchor & sharp w_virt = 0 virtual elevation contour eta_c_virt
    fs_id = arm["paired_fs_arm_id"]
    fs_anchor = FROZEN_ATT111C_ANCHORS[fs_id]
    hf_ref = float(fs_anchor["hard_exposed_frac"])
    eta_c_virt = float(np.quantile(eta[interior], 1.0 - hf_ref))

    # Sharp w_virt = 0 binary partition (eta >= eta_c_virt vs eta < eta_c_virt)
    mask_upper_w0 = interior & (eta >= eta_c_virt)
    mask_lower_w0 = interior & (eta < eta_c_virt)
    slope_xb = compute_xband_slope_contrast(
        cgrad, mask_upper_w0, mask_lower_w0, interior, max4_full=max4_full, A_m2=A_m2
    )
    ridge_top20 = np.zeros((NY, NX), dtype=bool)
    for b in range(XBAND_N_STRIPS):
        c0 = 1 + b * XBAND_STRIP_COLS
        c1 = c0 + XBAND_STRIP_COLS
        q80 = float(np.quantile(eta[1:-1, c0:c1], 0.80))
        ridge_top20[1:-1, c0:c1] = (eta[1:-1, c0:c1] >= q80)
    slope_trim = compute_xband_slope_contrast(
        cgrad, mask_upper_w0 & (~ridge_top20), mask_lower_w0, interior, max4_full=max4_full, A_m2=A_m2
    )

    # Exact w_virt = 0 continuous-eta trunk crossings & 3-contour band
    trunks_w0 = extract_trunks_w_virt_zero(eta, topo, eta_c_virt, max_trunks=5, H=H, H_star=float(cfgv["H_star"]))
    band_3c = compute_3band_ksn_w0(eta, topo, interior, hf_ref, deltas=THREE_BAND_DELTAS)

    # Tilt alignment & spectral hygiene
    tilt = compute_tilt_alignment(topo, interior)
    hack = compute_hack_and_concavity(eta, topo, interior)
    e_iso_decomp = compute_e_grid_iso_decomposition(eta[1:-1, 1:-1], dx=DX)
    flute_res = compute_flute_4_8_excess(eta[1:-1, 1:-1], dx=DX)

    r_slp = slope_xb["R_slope_xband"]
    delta_r_slp_orig = (float(fs_anchor["R_slope_xband_orig"]) - float(r_slp)) if r_slp is not None else None
    delta_r_slp_sym = (float(fs_anchor["R_slope_xband_sym_m05"]) - float(r_slp)) if r_slp is not None else None
    delta_hi = float(fs_anchor["hypsometric_integral"]) - hi

    rec = {
        "arm_num": arm["arm_num"],
        "closure_trial_index": arm["closure_trial_index"],
        "arm_id": arm["arm_id"],
        "arm_role": arm["arm_role"],
        "attempt": EXEC_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "regime_id": REGIME_ID,
        "seed_id": arm["seed_id"],
        "seed_sha256_prefix": SEED_DEFS[arm["seed_id"]]["verified_sha256"][:16],
        "paired_fs_arm_id": fs_id,
        "unseen_replicate": bool(arm["unseen_replicate"]),
        "dt_yr": float(arm["dt_yr"]),
        "n_steps": int(arm["n_steps"]),
        "w_virt_m": W_VIRT_M,
        "hf_ref_paired_fs": hf_ref,
        "eta_c_virt_m": eta_c_virt,
        "call_wall_s": float(call_wall_s),
        "finite_ok": finite_ok,
        "max_abs_perimeter_ring_err_m": ring_err,
        "max_abs_eta_minus_R_plus_H_m": eta_rh_err,
        "diag": diag,
        "solid_pore_closure": closure,
        "diffusion_substeps_audit": diff_audit,
        "steep_slope_guard": steep,
        "parity_s1_vs_att111c": parity,
        "relief": {
            "relief_max_min_m": relief,
            "z_min_interior_m": z_min,
            "z_max_interior_m": z_max,
            "hypsometric_integral": hi,
            "fs_HI_anchor": float(fs_anchor["hypsometric_integral"]),
            "delta_HI_fs_minus_nc1": delta_hi,
        },
        "drainage": {
            "n_ch_cells_A010": int(np.sum(ch_a010)),
            "Dd_km_per_km2": Dd,
            "hack_h": hack["hack_h"],
            "hack_r2": hack["hack_r2"],
            "theta_all": hack["theta_all"],
        },
        "slope_xband_w0": slope_xb,
        "slope_xband_ridge_trim_w0": slope_trim["R_slope_xband"],
        "paired_fs_slope_comparison": {
            "fs_R_slope_orig": float(fs_anchor["R_slope_xband_orig"]),
            "fs_R_slope_sym_m05": float(fs_anchor["R_slope_xband_sym_m05"]),
            "delta_R_slope_fs_minus_nc1_orig": delta_r_slp_orig,
            "delta_R_slope_fs_minus_nc1_sym": delta_r_slp_sym,
        },
        "trunks_w0": {k: v for k, v in trunks_w0.items() if k != "trunks_all"},
        "three_band_ksn_w0": band_3c,
        "tilt": tilt,
        "hygiene": {
            "E_grid_iso": e_iso_decomp["E_grid_iso"],
            "E_grid_iso_decomp": e_iso_decomp,
            "flute_4_8_excess": flute_res["flute_4_8_excess"],
            "psd_beta_2d_200_1000": flute_res["psd_beta_2d_200_1000"],
        },
        "hard_frac_max_abs_check": float(np.max(np.abs(hard_frac))),
        "_plot_cache": {
            "eta": eta, "R": R, "H": H, "zeta": zeta, "w_cum": w_cum,
            "cgrad": cgrad, "A_m2": A_m2, "trunks_all": trunks_w0["trunks_all"],
            "eta_c_virt": eta_c_virt, "band_contours": band_3c["contours"],
        },
    }
    return rec


def evaluate_arm_g1_validity(arm_rec, arm):
    """Evaluate per-arm G1 hard numerical validity (+ exact 0.0 m bit-parity on NC-1_s1)."""
    rc_ok = (arm_rec.get("rc") == 0)
    diag = arm_rec.get("diag") or {}
    diag_ok = (diag.get("ok") == 1)
    finite_ok = bool(arm_rec.get("finite_ok"))
    ring = finite_or_none(arm_rec.get("max_abs_perimeter_ring_err_m"))
    ring_ok = (ring is not None and ring == 0.0)
    erh = finite_or_none(arm_rec.get("max_abs_eta_minus_R_plus_H_m"))
    erh_ok = (erh is not None and erh <= CLOSURE_GATE_THRESHOLDS["C1_eta_RH_tol_m"])
    clos = arm_rec.get("solid_pore_closure") or {}
    rel_err = finite_or_none(clos.get("rel_closure_err"))
    clos_ok = (bool(clos.get("complete_diag_budget")) and rel_err is not None and rel_err <= CLOSURE_REL_MAX)
    da = arm_rec.get("diffusion_substeps_audit") or {}
    pcg_ok = (da.get("strict_lt_cap") is True)
    st = arm_rec.get("steep_slope_guard") or {}
    n_steep = st.get("n_4nb_gt_Sc_eff")
    steep_ok = (n_steep is not None and int(n_steep) <= STEEP_SC_EFF_CELLS_MAX)
    max_H = finite_or_none(diag.get("max_H_final"))
    h_ok = (max_H is not None and max_H < MAX_H_FINAL_LT_M)
    hf_zero_ok = (finite_or_none(arm_rec.get("hard_frac_max_abs_check")) == 0.0)
    par = arm_rec.get("parity_s1_vs_att111c") or {}
    if arm.get("requires_att111c_bit_parity"):
        parity_ok = bool(par.get("checked") is True and par.get("exact_match") is True)
    else:
        parity_ok = True
    passed = bool(
        rc_ok and diag_ok and finite_ok and ring_ok and erh_ok and clos_ok
        and pcg_ok and steep_ok and h_ok and hf_zero_ok and parity_ok
    )
    return {
        "rc_ok": rc_ok, "diag_ok": diag_ok, "finite_ok": finite_ok,
        "ring_ok": ring_ok, "eta_RH_ok": erh_ok, "closure_ok": clos_ok,
        "pcg_lt_cap_ok": pcg_ok, "steep_ok": steep_ok, "max_H_ok": h_ok,
        "hard_frac_zero_ok": hf_zero_ok, "parity_s1_ok": parity_ok,
        "pass": passed,
    }


def classify_protocol_nc1_closure_mece(gates):
    """Exact 2^6 = 64-state 5-branch MECE decision router for PROTOCOL_NC1_CLOSURE_V1."""
    c1 = bool(gates["C1"])
    c2 = bool(gates["C2"])
    c3 = bool(gates["C3"])
    c4 = bool(gates["C4"])
    c5 = bool(gates["C5"])
    c6 = bool(gates["C6"])
    if not c1:
        return "ABORTED_INVALID", "ABORT_NC1_NUMERICAL_OR_PARITY_INVALIDITY"
    if not (c2 and c3 and c4):
        return "FALSIFIED", "FALSIFIED_NC1_GEOMORPHIC_NULL_CONTAMINATION"
    if not c5:
        return "FALSIFIED", "FALSIFIED_NC1_SPECTRAL_HYGIENE_ONLY"
    if not c6:
        return "FALSIFIED", "FALSIFIED_NC1_DT_INVARIANCE_ONLY"
    return "SUPPORTED", "SUPPORTED_NC1_CLOSURE_V1"


def _arm_obs(rec, key):
    if key == "relief_max_min_m":
        return finite_or_none((rec.get("relief") or {}).get("relief_max_min_m"))
    if key == "Dd_km_per_km2":
        return finite_or_none((rec.get("drainage") or {}).get("Dd_km_per_km2"))
    if key == "hypsometric_integral":
        return finite_or_none((rec.get("relief") or {}).get("hypsometric_integral"))
    if key == "R_slope_xband_w0":
        return finite_or_none((rec.get("slope_xband_w0") or {}).get("R_slope_xband"))
    if key == "R_ksn_contact_w0":
        return finite_or_none((rec.get("trunks_w0") or {}).get("R_ksn_contact_med"))
    if key == "mu_tilt":
        return finite_or_none((rec.get("tilt") or {}).get("mu_tilt"))
    if key == "R_ksn_3band_w0":
        return finite_or_none((rec.get("three_band_ksn_w0") or {}).get("R_ksn_3band_med"))
    if key == "E_grid_iso":
        return finite_or_none((rec.get("hygiene") or {}).get("E_grid_iso"))
    return None


def evaluate_protocol_nc1_closure_v1(arm_records):
    """Evaluate all 6 unweakened gates C1..C6, 64-state 5-branch MECE verdict,
    and mandatory non-gating unseen-only {NC-1_s2, NC-1_s3} transparency diagnostics."""
    by_id = {r["arm_id"]: r for r in arm_records}
    all_4_ids = ("NC-1_s1", "NC-1_s2", "NC-1_s3", "NC-1_DT")
    seed_3_ids = ("NC-1_s1", "NC-1_s2", "NC-1_s3")
    unseen_2_ids = ("NC-1_s2", "NC-1_s3")
    T = CLOSURE_GATE_THRESHOLDS

    # C1: G1 hard numerical validity on all 4/4 arms + exact 0.0 m bit-parity on NC-1_s1
    c1_per_arm = {}
    for arm in ARMS:
        aid = arm["arm_id"]
        rec = by_id.get(aid)
        if rec is None:
            c1_per_arm[aid] = {"present": False, "pass": False}
        else:
            ev = rec.get("g1_eval") or evaluate_arm_g1_validity(rec, arm)
            c1_per_arm[aid] = {"present": True, **ev}
    C1 = all(c1_per_arm[aid]["pass"] for aid in all_4_ids)

    # C2: Paired G3_nc1 (w_virt = 0) on all 3 seeds k = 1, 2, 3
    c2_per_seed = {}
    for aid in seed_3_ids:
        rec = by_id.get(aid)
        r_slp = finite_or_none((rec.get("slope_xband_w0") or {}).get("R_slope_xband")) if rec else None
        pcomp = (rec.get("paired_fs_slope_comparison") or {}) if rec else {}
        d_orig = finite_or_none(pcomp.get("delta_R_slope_fs_minus_nc1_orig"))
        d_sym = finite_or_none(pcomp.get("delta_R_slope_fs_minus_nc1_sym"))
        ok_s = (
            r_slp is not None and d_orig is not None
            and r_slp <= T["C2_nc1_R_slope_max"]
            and d_orig >= T["C2_fs_minus_nc1_R_slope_min"]
        )
        c2_per_seed[aid] = {
            "R_slope_xband_w0": r_slp,
            "R_slope_xband_ridge_trim_w0": finite_or_none(rec.get("slope_xband_ridge_trim_w0")) if rec else None,
            "fs_R_slope_orig": finite_or_none(pcomp.get("fs_R_slope_orig")),
            "fs_R_slope_sym_m05": finite_or_none(pcomp.get("fs_R_slope_sym_m05")),
            "delta_orig": d_orig,
            "delta_sym_companion": d_sym,
            "pass": ok_s,
        }
    C2 = all(c2_per_seed[aid]["pass"] for aid in seed_3_ids)

    # C3 = C3a and C3b and C3c (exact unweakened [0.85, 1.15] + eta(chi) R^2 >= 0.990)
    pooled_3seed_vals = []
    unseen_2seed_vals = []
    per_seed_c3a = {}
    for aid in seed_3_ids:
        rec = by_id.get(aid)
        tw = (rec.get("trunks_w0") or {}) if rec else {}
        qlist = tw.get("qualifying") or []
        vals = [float(q["R_ksn_contact"]) for q in qlist if finite_or_none(q.get("R_ksn_contact")) is not None]
        pooled_3seed_vals.extend(vals)
        if aid in unseen_2_ids:
            unseen_2seed_vals.extend(vals)
        per_seed_c3a[aid] = {
            "n_tr": len(vals),
            "trunk_R_ksn_values": vals,
            "single_seed_R_ksn_med": float(np.median(vals)) if vals else None,
            "ge_1_trunk": len(vals) >= T["C3a_min_trunks_per_seed"],
        }
    pooled_3seed_med = float(np.median(pooled_3seed_vals)) if pooled_3seed_vals else None
    unseen_2seed_med = float(np.median(unseen_2seed_vals)) if unseen_2seed_vals else None
    C3a = bool(
        all(per_seed_c3a[aid]["ge_1_trunk"] for aid in seed_3_ids)
        and len(pooled_3seed_vals) >= T["C3a_min_pooled_trunks_3seed"]
        and pooled_3seed_med is not None
        and T["C3a_pooled_R_ksn_min"] <= pooled_3seed_med <= T["C3a_pooled_R_ksn_max"]
    )

    c3b_per_arm = {}
    c3c_per_arm = {}
    for aid in all_4_ids:
        rec = by_id.get(aid)
        tw = (rec.get("trunks_w0") or {}) if rec else {}
        b3 = (rec.get("three_band_ksn_w0") or {}) if rec else {}
        r_3b = finite_or_none(b3.get("R_ksn_3band_med"))
        r_off = finite_or_none(tw.get("R_ksn_offlip_med"))
        r_single = finite_or_none(tw.get("R_ksn_contact_med"))
        ok_3b = (
            r_3b is not None and T["C3b_3band_R_ksn_min"] <= r_3b <= T["C3b_3band_R_ksn_max"]
            and r_off is not None and T["C3b_offlip_R_ksn_min"] <= r_off <= T["C3b_offlip_R_ksn_max"]
            and r_single is not None and r_single < T["C3b_single_arm_R_ksn_lt"]
        )
        c3b_per_arm[aid] = {
            "R_ksn_3band_med": r_3b,
            "n_trunks_3band": int(b3.get("n_pooled_trunks") or 0),
            "R_ksn_offlip_med": r_off,
            "R_ksn_contact_single_arm": r_single,
            "pass": ok_3b,
        }
        qlist = tw.get("qualifying") or []
        r2s = [finite_or_none(q.get("eta_chi_r2")) for q in qlist]
        ok_c3c = bool(len(qlist) >= 1 and all(r is not None and r >= T["C3c_eta_chi_r2_min"] for r in r2s))
        c3c_per_arm[aid] = {
            "n_qualifying_trunks": len(qlist),
            "eta_chi_r2_values": r2s,
            "eta_chi_r2_min": min(r2s) if (r2s and all(r is not None for r in r2s)) else None,
            "eta_chi_rms_max_m": finite_or_none(tw.get("eta_chi_rms_max_m")),
            "pass": ok_c3c,
        }
    C3b = all(c3b_per_arm[aid]["pass"] for aid in all_4_ids)
    C3c = all(c3c_per_arm[aid]["pass"] for aid in all_4_ids)
    C3 = bool(C3a and C3b and C3c)

    # C4: Paired G6 plateau convexity on all 3 seeds k = 1, 2, 3
    c4_per_seed = {}
    for aid in seed_3_ids:
        rec = by_id.get(aid)
        rel = (rec.get("relief") or {}) if rec else {}
        hi_nc = finite_or_none(rel.get("hypsometric_integral"))
        hi_fs = finite_or_none(rel.get("fs_HI_anchor"))
        d_hi = finite_or_none(rel.get("delta_HI_fs_minus_nc1"))
        ok_hi = (d_hi is not None and d_hi >= T["C4_fs_minus_nc1_HI_min"])
        c4_per_seed[aid] = {"HI_nc1": hi_nc, "HI_fs_anchor": hi_fs, "delta_HI": d_hi, "pass": ok_hi}
    C4 = all(c4_per_seed[aid]["pass"] for aid in seed_3_ids)

    # C5: G7_nc spectral hygiene on all 4/4 arms
    c5_per_arm = {}
    for aid in all_4_ids:
        rec = by_id.get(aid)
        hyg = (rec.get("hygiene") or {}) if rec else {}
        e_iso = finite_or_none(hyg.get("E_grid_iso"))
        fl = finite_or_none(hyg.get("flute_4_8_excess"))
        ok_hyg = (
            e_iso is not None and e_iso <= T["C5_E_grid_iso_max"]
            and fl is not None and fl <= T["C5_flute_4_8_max"]
        )
        c5_per_arm[aid] = {"E_grid_iso": e_iso, "flute_4_8_excess": fl, "pass": ok_hyg}
    C5 = all(c5_per_arm[aid]["pass"] for aid in all_4_ids)

    # C6: G7_dt timestep invariance on NC-1_s1 vs NC-1_DT (< 10% across all 6 metrics)
    c6_keys = (
        "relief_max_min_m", "Dd_km_per_km2", "hypsometric_integral",
        "R_slope_xband_w0", "R_ksn_contact_w0", "mu_tilt",
    )
    c6_companions = ("R_ksn_3band_w0", "E_grid_iso")
    r_s1 = by_id.get("NC-1_s1")
    r_dt = by_id.get("NC-1_DT")
    c6_metrics = {}
    for k in c6_keys:
        v1 = _arm_obs(r_s1, k) if r_s1 else None
        v2 = _arm_obs(r_dt, k) if r_dt else None
        if v1 is not None and v2 is not None:
            drift = abs(v2 - v1) / max(abs(v1), 1.0e-12)
            ok_d = (drift < T["C6_dt_rel_drift_lt"])
        else:
            drift, ok_d = None, False
        c6_metrics[k] = {"NC-1_s1": v1, "NC-1_DT": v2, "rel_drift": drift, "pass": ok_d}
    c6_comp_out = {}
    for k in c6_companions:
        v1 = _arm_obs(r_s1, k) if r_s1 else None
        v2 = _arm_obs(r_dt, k) if r_dt else None
        drift = (abs(v2 - v1) / max(abs(v1), 1.0e-12)) if (v1 is not None and v2 is not None) else None
        c6_comp_out[k] = {"NC-1_s1": v1, "NC-1_DT": v2, "rel_drift": drift}
    C6 = all(c6_metrics[k]["pass"] for k in c6_keys)

    gates = {"C1": C1, "C2": C2, "C3": C3, "C4": C4, "C5": C5, "C6": C6}
    verdict, branch = classify_protocol_nc1_closure_mece(gates)
    return {
        "protocol_id": PROTOCOL_ID,
        "verdict": verdict,
        "branch": branch,
        "gates": gates,
        "n_gates_passed": sum(1 for v in gates.values() if v),
        "n_gates_total": len(MECE_GATE_KEYS),
        "C1_detail": c1_per_arm,
        "C2_detail": c2_per_seed,
        "C3_detail": {
            "C3a": C3a,
            "C3b": C3b,
            "C3c": C3c,
            "pooled_3seed_n_trunks": len(pooled_3seed_vals),
            "pooled_3seed_trunk_values": pooled_3seed_vals,
            "pooled_3seed_R_ksn_med": pooled_3seed_med,
            "per_seed": per_seed_c3a,
            "C3b_per_arm": c3b_per_arm,
            "C3c_per_arm": c3c_per_arm,
        },
        "C4_detail": c4_per_seed,
        "C5_detail": c5_per_arm,
        "C6_detail": {
            "gating_6_metrics": c6_metrics,
            "max_gating_rel_drift": max(
                (m["rel_drift"] for m in c6_metrics.values() if m["rel_drift"] is not None), default=None
            ),
            "non_gating_companions": c6_comp_out,
        },
        "transparency_diagnostics_non_gating": {
            "unseen_only_s2_s3_n_trunks": len(unseen_2seed_vals),
            "unseen_only_s2_s3_trunk_values": unseen_2seed_vals,
            "unseen_only_s2_s3_pooled_R_ksn_med": unseen_2seed_med,
            "unseen_only_s2_s3_in_085_115": (
                unseen_2seed_med is not None and 0.85 <= unseen_2seed_med <= 1.15
            ),
            "per_seed_single_contour_R_ksn_w0": {
                aid: per_seed_c3a[aid]["single_seed_R_ksn_med"] for aid in seed_3_ids
            },
            "frozen_att111c_fs_symmetric_m05_reference": {
                "FS-P1": FROZEN_ATT111C_ANCHORS["FS-P1"]["R_ksn_contact_sym_m05"],
                "FS-P2": FROZEN_ATT111C_ANCHORS["FS-P2"]["R_ksn_contact_sym_m05"],
                "FS-P3": FROZEN_ATT111C_ANCHORS["FS-P3"]["R_ksn_contact_sym_m05"],
                "FS-DT": FROZEN_ATT111C_ANCHORS["FS-DT"]["R_ksn_contact_sym_m05"],
                "pooled_3seed_sym_m05_med": 1.8264,
            },
        },
    }


# ---------------------------------------------------------------------------
# AST Anti-Mixing Firewall, ATT-111-B Config/Anchor Parity, Review & Manifest Guards
# ---------------------------------------------------------------------------
def check_firewall_and_ast(own_path=None):
    """Static AST firewall audit:
      - Zero forbidden rmse/f1/elder_creek/obsH CSV columns
      - Zero predecessor runner imports & zero dynamic imports
      - Single ctypes.CDLL strictly in _solver_child_main
      - Single allowlisted np.load strictly in _load_frozen_att111c_nc1_parity_npz"""
    forbidden_cols = [c for c in CLOSURE_CSV_COLS if FORBIDDEN_KEY_RE.search(c)]
    p = Path(own_path) if own_path else Path(__file__).resolve()
    tree = ast.parse(p.read_text(encoding="utf-8"))
    predecessor_imports = []
    dynamic_imports = []
    np_load_sites = []
    ctypes_load_sites = []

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
                if any(tok in nm for tok in ("run_v98", "run_v99", "run_v100", "run_v101", "run_v102b_cp112b", "v9_8_", "v9_9_", "v10_0_", "v10_1_", "v10_2_cp112b_nc1")):
                    predecessor_imports.append(nm)
                if nm == "importlib":
                    dynamic_imports.append(nm)

        def visit_ImportFrom(self, node):
            mod = node.module or ""
            if any(tok in mod for tok in ("run_v98", "run_v99", "run_v100", "run_v101", "run_v102b_cp112b", "v9_8_", "v9_9_", "v10_0_", "v10_1_", "v10_2_cp112b_nc1")):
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
                if attr in ("CDLL", "LoadLibrary", "dlopen"):
                    ctypes_load_sites.append((fn, attr, node.lineno))
            self.generic_visit(node)

    _Visitor().visit(tree)
    single_cdll_ok = (len(ctypes_load_sites) == 1 and ctypes_load_sites[0][0] == "_solver_child_main")
    single_npload_ok = (len(np_load_sites) == 1 and np_load_sites[0][0] == "_load_frozen_att111c_nc1_parity_npz")
    passed = bool(
        not forbidden_cols and not predecessor_imports and not dynamic_imports
        and single_cdll_ok and single_npload_ok
    )
    return {
        "csv_col_count": len(CLOSURE_CSV_COLS),
        "forbidden_csv_cols": forbidden_cols,
        "predecessor_imports": predecessor_imports,
        "dynamic_imports": dynamic_imports,
        "np_load_sites": np_load_sites,
        "single_allowlisted_np_load_only": single_npload_ok,
        "ctypes_load_sites": ctypes_load_sites,
        "single_cdll_in_spawned_child_only": single_cdll_ok,
        "pass": passed,
    }


def check_att111b_nc1_config_and_anchor_parity(repo_root):
    """Verify:
      1. 90/90 SimConfig parity of NC-1_s1..s3 (and 89/90 + n_steps=8000 on NC-1_DT)
         directly against frozen ATT-111-B SPEC (50e51604...) NC-1 arm.
      2. Frozen ATT-111-C audit (67722272...) certified VERDICT: CERTIFIED_V101B_CP111C_OUTCOME.
      3. Exact full-precision match of FROZEN_ATT111C_ANCHORS against certified
         cp111b_run_summary.json (dca9f8b7...) with ZERO .npz loads.
      4. Exact V1-V3 unweakened numeric threshold lock (1.10, +0.20, [0.85, 1.15], +0.05, 1.50, 2.00, 0.10)."""
    repo_root = Path(repo_root)
    spec111 = strict_json_load(repo_root / UPSTREAM_PIN_GROUPS["cp111bc_pins"]["att111b_spec"]["path"])
    audit111 = (repo_root / UPSTREAM_PIN_GROUPS["cp111bc_pins"]["att111c_outcome_audit"]["path"]).read_text(encoding="utf-8")
    sum111 = strict_json_load(repo_root / UPSTREAM_PIN_GROUPS["cp111bc_pins"]["att111c_run_summary"]["path"])

    audit_certified = ("VERDICT: CERTIFIED_V101B_CP111C_OUTCOME" in audit111)
    fd111 = spec111["frozen_design"]
    v3_nc1_cfg = None
    for a in fd111["arms"]:
        if a["arm_id"] == "NC-1":
            v3_nc1_cfg = a["sim_config"]
            break
    if v3_nc1_cfg is None:
        raise GuardError("NC-1 arm missing from FROZEN_V101B_CP111B_SPEC.json")

    def _norm(v):
        return v.decode("utf-8") if isinstance(v, bytes) else v

    arm_parity = {}
    for arm in ARMS:
        cfg = build_arm_cfg(arm)
        diffs = sorted(k for k in BASE_NC1_FIXD_SIM_CONFIG if _norm(cfg[k]) != _norm(v3_nc1_cfg[k]))
        issues = validate_arm_cfg_against_cpp(cfg, arm)
        ok_a = (diffs == arm["diff_keys_vs_att111b_nc1"] and not issues)
        arm_parity[arm["arm_id"]] = {
            "diff_keys_vs_att111b_nc1": diffs,
            "unchanged_field_count": len(BASE_NC1_FIXD_SIM_CONFIG) - len(diffs),
            "cfg_validation_issues": issues,
            "pass": ok_a,
        }

    # Verify frozen ATT-111-C anchor numbers against cp111b_run_summary.json
    by_s = {a["arm_id"]: a for a in sum111["arms"]}
    anchor_checks = {}
    for fs_id in ("FS-P1", "FS-P2", "FS-P3", "FS-DT"):
        anc = FROZEN_ATT111C_ANCHORS[fs_id]
        src = by_s[fs_id]
        diffs = {
            "hard_exposed_frac": abs(anc["hard_exposed_frac"] - src["stratigraphy"]["hard_exposed_frac"]),
            "relief_max_min_m": abs(anc["relief_max_min_m"] - src["relief"]["relief_max_min_m"]),
            "hypsometric_integral": abs(anc["hypsometric_integral"] - src["relief"]["hypsometric_integral"]),
            "R_slope_xband_orig": abs(anc["R_slope_xband_orig"] - src["slope_xband"]["R_slope_xband"]),
            "R_ksn_contact_orig": abs(anc["R_ksn_contact_orig"] - src["ksn_contact_step_ratio"]),
            "E_grid_iso": abs(anc["E_grid_iso"] - src["hygiene"]["E_grid_iso"]),
            "flute_4_8_excess": abs(anc["flute_4_8_excess"] - src["hygiene"]["flute_4_8_excess"]),
        }
        anchor_checks[fs_id] = {"max_abs_diff": max(diffs.values()), "pass": max(diffs.values()) < 1e-12}
    nc1_src = by_s["NC-1"]
    nc1_anc = FROZEN_ATT111C_ANCHORS["NC-1_ATT111C_PARITY"]
    nc1_diffs = {
        "relief_max_min_m": abs(nc1_anc["relief_max_min_m"] - nc1_src["relief"]["relief_max_min_m"]),
        "hypsometric_integral": abs(nc1_anc["hypsometric_integral"] - nc1_src["relief"]["hypsometric_integral"]),
        "Dd_km_per_km2": abs(nc1_anc["Dd_km_per_km2"] - nc1_src["drainage"]["Dd_km_per_km2"]),
        "mu_tilt": abs(nc1_anc["mu_tilt"] - nc1_src["tilt"]["mu_tilt"]),
        "E_grid_iso": abs(nc1_anc["E_grid_iso"] - nc1_src["hygiene"]["E_grid_iso"]),
        "flute_4_8_excess": abs(nc1_anc["flute_4_8_excess"] - nc1_src["hygiene"]["flute_4_8_excess"]),
    }
    anchor_checks["NC-1_ATT111C_PARITY"] = {"max_abs_diff": max(nc1_diffs.values()), "pass": max(nc1_diffs.values()) < 1e-12}

    # Verify V1-V3 unweakened numeric threshold lock directly against FROZEN_V101B_CP111B_SPEC.json
    gt111 = fd111["gate_thresholds"]
    T = CLOSURE_GATE_THRESHOLDS
    threshold_lock = {
        "C2_nc1_R_slope_max_eq_1p10": (T["C2_nc1_R_slope_max"] == gt111["G3"]["nc1_R_slope_xband_max"] == 1.10),
        "C2_fs_minus_nc1_min_eq_0p20": (T["C2_fs_minus_nc1_R_slope_min"] == gt111["G3"]["primary_minus_nc1_R_slope_xband_min"] == 0.20),
        "C3a_pooled_ksn_band_eq_085_115": (
            [T["C3a_pooled_R_ksn_min"], T["C3a_pooled_R_ksn_max"]] == gt111["G4"]["nc1_R_ksn_contact_range"] == [0.85, 1.15]
        ),
        "C3b_3band_and_offlip_eq_085_115": (
            T["C3b_3band_R_ksn_min"] == 0.85 and T["C3b_3band_R_ksn_max"] == 1.15
            and T["C3b_offlip_R_ksn_min"] == 0.85 and T["C3b_offlip_R_ksn_max"] == 1.15
        ),
        "C4_HI_margin_eq_0p05": (T["C4_fs_minus_nc1_HI_min"] == gt111["G6"]["primary_HI_minus_NC1_HI_min"] == 0.05),
        "C5_spectral_eq_1p50_2p00": (
            T["C5_E_grid_iso_max"] == gt111["G7"]["nc_E_grid_iso_max"] == 1.50
            and T["C5_flute_4_8_max"] == gt111["G7"]["nc_flute_4_8_excess_max"] == 2.00
        ),
        "C6_dt_drift_eq_0p10": (T["C6_dt_rel_drift_lt"] == gt111["G7"]["FS_DT_max_rel_drift_frac"] == 0.10),
    }

    passed = bool(
        audit_certified
        and all(v["pass"] for v in arm_parity.values())
        and all(v["pass"] for v in anchor_checks.values())
        and all(threshold_lock.values())
    )
    return {
        "att111c_outcome_certified": audit_certified,
        "arm_config_parity": arm_parity,
        "frozen_att111c_anchor_checks": anchor_checks,
        "v1_v3_unweakened_threshold_lock": threshold_lock,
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
    if not verify_cpp_flat_strata_equations(Path(repo_root) / UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"])["pass"]:
        raise GuardError("C++ flat-strata source equation check failed")
    if not check_att111b_nc1_config_and_anchor_parity(repo_root)["pass"]:
        raise GuardError("ATT-111-B NC-1 config / anchor parity failed")
    if not check_firewall_and_ast()["pass"]:
        raise GuardError("Anti-mixing firewall / AST check failed")
    return man


def guard_selftest(repo_root):
    out = {}
    with tempfile.TemporaryDirectory(prefix="cp112b_guard_") as td_s:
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
            assert_firewall_zero_dem_ic(np.ones((NY, NX)) * 300.0, np.zeros((NY, NX)), "s_1")
            out["refuses_non_pink_ic_firewall_f1"] = False
        except GuardError:
            out["refuses_non_pink_ic_firewall_f1"] = True

        b = SolverBudget(max_calls=4)
        for _ in range(4):
            b.consume()
        try:
            b.consume()
            out["refuses_fifth_call"] = False
        except GuardError:
            out["refuses_fifth_call"] = True
    return out


# ---------------------------------------------------------------------------
# Visualization: 4 Arm Plates + 4-Arm Summary PNG + Phone-Readable Simple Chart
# ---------------------------------------------------------------------------
def _mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from matplotlib.patches import Patch
    return plt, ListedColormap, BoundaryNorm, Patch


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


def render_nc1_arm_6panel_plate(path, arm, rec, g1_eval):
    """Render 6-panel uniform-rock diagnostic PNG (<= 3.5 MiB, non-retroactive F4 banner):
      (1) Shaded relief + drainage A>=0.25 km^2 + eta_c_virt + 3-contour band + A-A' transect
      (2) Virtual w_virt=0 binary elevation partition (upper vs lower) + alluvium H>=1.5 m
      (3) E-W cross-section A-A' with eta(x), R(x), H(x), eta_c_virt & 3-contour band
      (4) Trunk longitudinal profile eta(s) & k_sn(s) with s_c, top-headroom legend, eta(chi) R^2 badge
      (5) eta(chi) linear transform plot (all crossing trunks + OLS line vs R^2 >= 0.990)
      (6) Hypsometric curve (NC-1 vs paired FS-Pk HI marker) + upper/lower slope PDF"""
    plt, ListedColormap, BoundaryNorm, Patch = _mpl()
    pc = rec["_plot_cache"]
    eta = pc["eta"]
    R = pc["R"]
    H = pc["H"]
    cgrad = pc["cgrad"]
    A_m2 = pc["A_m2"]
    trunks_all = pc["trunks_all"]
    eta_c = pc["eta_c_virt"]
    band_contours = pc["band_contours"]

    ext = [0.0, (NX - 1) * DX / 1000.0, 0.0, (NY - 1) * DY / 1000.0]
    x_km = np.arange(NX, dtype=np.float64) * DX / 1000.0
    row_mid = NY // 2
    y_mid_km = row_mid * DY / 1000.0

    fig, axes = plt.subplots(2, 3, figsize=(16.8, 10.6), dpi=135)
    fig.patch.set_facecolor("white")
    fig.text(
        0.5, 0.985, BANNER, ha="center", va="top", fontsize=7.6, fontweight="bold",
        color="#7A1C1C",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFF2F2", edgecolor="#C44E52", lw=0.9),
    )
    fig.suptitle(
        "%s  |  Arm %d/4: %s (%s)  |  Seed %s  |  dt=%.0f yr (n=%d)  |  Paired %s (hf=%.3f, eta_c=%.1f m)"
        % (
            EXEC_ATTEMPT, arm["arm_num"], arm["arm_id"], arm["arm_role"],
            arm["seed_id"], arm["dt_yr"], arm["n_steps"],
            arm["paired_fs_arm_id"], rec["hf_ref_paired_fs"], eta_c,
        ),
        fontsize=10.2, fontweight="bold", y=0.955,
    )

    # Panel 1: Shaded relief + drainage + eta_c_virt & 3-contour band
    ax = axes[0, 0]
    hs = hillshade(eta, dx=DX)
    im = ax.imshow(eta, origin="lower", extent=ext, cmap="terrain", alpha=0.82)
    ax.imshow(hs, origin="lower", extent=ext, cmap="gray", alpha=0.28)
    ax.contour(eta, levels=[eta_c], colors=["#FFD700"], linewidths=1.5, origin="lower", extent=ext)
    for bc in band_contours:
        if abs(bc["delta_hf"]) > 1e-6:
            ax.contour(eta, levels=[bc["eta_c_m"]], colors=["#FFFFFF"], linewidths=0.8,
                       linestyles="--", alpha=0.85, origin="lower", extent=ext)
    ch_mask = A_m2 >= 0.25e6
    cy, cx = np.where(ch_mask)
    if cy.size > 0:
        ax.scatter(cx * DX / 1000.0, cy * DY / 1000.0, s=1.0, c="#0B3D91", alpha=0.72, linewidths=0)
    ax.axhline(y_mid_km, color="#D62728", ls="--", lw=1.0)
    ax.text(0.12, y_mid_km + 0.14, "A", color="#D62728", fontsize=8.5, fontweight="bold")
    ax.text(4.74, y_mid_km + 0.14, "A'", color="#D62728", fontsize=8.5, fontweight="bold")
    cb = fig.colorbar(im, ax=ax, fraction=0.044, pad=0.02)
    cb.set_label("eta (m)", fontsize=8)
    cb.ax.tick_params(labelsize=7.5)
    ax.set_title("1. Shaded Relief + Channels + eta_c (gold) & +/-10% Band", fontsize=8.8, fontweight="bold")
    ax.set_xlabel("x (km, West -> East)", fontsize=8)
    ax.set_ylabel("y (km)", fontsize=8)
    ax.tick_params(labelsize=7.5)

    # Panel 2: Virtual w_virt = 0 partition (upper vs lower) + alluvium
    ax = axes[0, 1]
    cat = np.zeros((NY, NX), dtype=np.int32)
    cat[eta >= eta_c] = 1
    cat[H >= 1.5] = 2
    cmap_cat = ListedColormap(["#8FB8DE", "#D98C4A", "#F2E27D"])
    norm_cat = BoundaryNorm([-0.5, 0.5, 1.5, 2.5], 3)
    ax.imshow(cat, origin="lower", extent=ext, cmap=cmap_cat, norm=norm_cat, interpolation="nearest")
    ax.contour(eta, levels=[eta_c], colors=["#222222"], linewidths=1.0, origin="lower", extent=ext)
    ax.axhline(y_mid_km, color="#D62728", ls="--", lw=0.9)
    leg_p2 = [
        Patch(facecolor="#D98C4A", label="Upper virtual (eta>=%.1f m)" % eta_c),
        Patch(facecolor="#8FB8DE", label="Lower virtual (eta<%.1f m)" % eta_c),
        Patch(facecolor="#F2E27D", label="Alluvium H>=1.5 m"),
    ]
    ax.legend(handles=leg_p2, loc="lower right", fontsize=6.9, framealpha=0.90)
    ax.set_title("2. Sharp w_virt=0 Virtual Partition (lith_mode=0 Uniform Rock)", fontsize=8.8, fontweight="bold")
    ax.set_xlabel("x (km)", fontsize=8)
    ax.set_ylabel("y (km)", fontsize=8)
    ax.tick_params(labelsize=7.5)

    # Panel 3: E-W cross-section A-A'
    ax = axes[0, 2]
    eta_s = eta[row_mid, :]
    R_s = R[row_mid, :]
    ax.fill_between(x_km, np.min(R_s) - 20.0, R_s, color="#BDD7EE", alpha=0.65, label="Uniform soft bedrock R(x)")
    ax.fill_between(x_km, R_s, eta_s, color="#F2E27D", alpha=0.90, label="Alluvium H(x)")
    ax.plot(x_km, eta_s, color="#111111", lw=1.4, label="Surface eta(x)")
    ax.axhline(eta_c, color="#B8860B", lw=1.4, ls="-", label="eta_c_virt=%.1f m" % eta_c)
    ec_lo = min(bc["eta_c_m"] for bc in band_contours)
    ec_hi = max(bc["eta_c_m"] for bc in band_contours)
    ax.axhspan(ec_lo, ec_hi, color="#FFE082", alpha=0.22, label="3-contour band (+/-10%)")
    ax.set_title("3. E-W Cross-Section A-A' (y=%.2f km)" % y_mid_km, fontsize=8.8, fontweight="bold")
    ax.set_xlabel("x (km, West -> East)", fontsize=8)
    ax.set_ylabel("Elevation (m)", fontsize=8)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper left", fontsize=6.7, framealpha=0.90)
    ax.tick_params(labelsize=7.5)

    # Panel 4: Trunk longitudinal profile + continuous-eta s_c + clean top-headroom legend + eta(chi) R^2 badge
    ax = axes[1, 0]
    chosen = None
    for t in trunks_all:
        if t["crossing"] is not None:
            chosen = t
            break
    if chosen is None and trunks_all:
        chosen = trunks_all[0]
    if chosen is not None:
        pr = chosen["_profile"]
        s_km = pr["s_m"] / 1000.0
        eta_t = pr["eta_m"]
        ksn_t = pr["ksn_m"]
        ax2 = ax.twinx()
        l1 = ax.plot(s_km, eta_t, color="#1F4E79", lw=1.6, label="eta(s)")
        l2 = ax2.plot(s_km, ksn_t, color="#C0392B", lw=1.1, alpha=0.80, label="k_sn(s)")
        lines_h = l1 + l2
        e_max = float(np.max(eta_t)) if eta_t.size else 500.0
        ax.set_ylim(0.0, max(50.0, e_max * 1.24))
        k_p98 = float(np.percentile(ksn_t[np.isfinite(ksn_t)], 98.0)) if np.any(np.isfinite(ksn_t)) else 150.0
        k_max = float(np.max(ksn_t[np.isfinite(ksn_t)])) if np.any(np.isfinite(ksn_t)) else 150.0
        ax2.set_ylim(0.0, max(50.0, max(k_max, k_p98) * 1.32))
        if chosen["crossing"] is not None:
            cr = chosen["crossing"]
            sc_km = cr["s_c_m"] / 1000.0
            l3 = ax.axvline(sc_km, color="#B8860B", ls="--", lw=1.3, label="s_c=%.2f km (w=0)" % sc_km)
            lines_h.append(l3)
            ax.axvspan(max(0.0, sc_km - 0.45), max(0.0, sc_km - 0.15), color="#5B9BD5", alpha=0.16)
            ax.axvspan(sc_km, sc_km + 0.15, color="#F39C12", alpha=0.22)
            ax2.text(
                0.98, 0.05,
                "T%d: R_ksn=%.3f  R_off=%.3f\neta(chi) R^2=%.5f (RMS %.2f m)" % (
                    cr["rank"], cr["R_ksn_contact"],
                    cr["R_ksn_offlip"] if cr["R_ksn_offlip"] is not None else float("nan"),
                    cr["eta_chi_r2"] if cr["eta_chi_r2"] is not None else float("nan"),
                    cr["eta_chi_rms_m"] if cr["eta_chi_rms_m"] is not None else float("nan"),
                ),
                transform=ax2.transAxes, ha="right", va="bottom", fontsize=7.0, fontweight="bold", zorder=10,
                bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#1F4E79", alpha=0.95),
            )
        ax.legend(lines_h, [h.get_label() for h in lines_h], loc="upper left", ncol=2, fontsize=6.6, framealpha=0.92)
        ax2.set_ylabel("k_sn (m)", fontsize=8, color="#C0392B")
        ax2.tick_params(axis="y", labelcolor="#C0392B", labelsize=7.5)
    ax.set_title("4. Trunk #1 Profile + Continuous-eta s_c (w_virt=0)", fontsize=8.8, fontweight="bold")
    ax.set_xlabel("Upstream distance s (km)", fontsize=8)
    ax.set_ylabel("Elevation eta (m)", fontsize=8, color="#1F4E79")
    ax.grid(True, alpha=0.25)
    ax.tick_params(labelsize=7.5)

    # Panel 5: eta(chi) linear transform plot across crossing trunks
    ax = axes[1, 1]
    colors_t = ["#1F4E79", "#D95F02", "#2E7D32", "#7B1FA2", "#00838F"]
    plotted_any = False
    for idx_t, t in enumerate(trunks_all):
        if t["crossing"] is None:
            continue
        pr = t["_profile"]
        m = (pr["A_m2"] >= 0.25e6) & (pr["s_m"] >= ETA_CHI_S_MIN_M)
        if not np.any(m):
            continue
        plotted_any = True
        col = colors_t[idx_t % len(colors_t)]
        chi_v = pr["chi"][m]
        eta_v = pr["eta_m"][m]
        cf = t["eta_chi_fit"]
        ax.scatter(chi_v, eta_v, s=7, color=col, alpha=0.72,
                   label="T%d: R^2=%.5f (RMS %.1f m)" % (t["rank"], cf["r2"] or 0.0, cf["rms_m"] or 0.0))
        if cf["ksn_chi"] is not None and cf["intercept_m"] is not None:
            xs = np.array([float(np.min(chi_v)), float(np.max(chi_v))])
            ax.plot(xs, cf["intercept_m"] + cf["ksn_chi"] * xs, color=col, lw=1.2, ls="--")
    if plotted_any:
        ax.axhline(eta_c, color="#B8860B", lw=1.0, ls=":", label="eta_c_virt=%.1f m" % eta_c)
        ax.legend(loc="upper left", fontsize=6.7, framealpha=0.92)
    else:
        ax.text(0.5, 0.5, "No qualifying crossing trunks", ha="center", va="center", transform=ax.transAxes)
    ax.set_title("5. Trunk eta(chi) Linearity (C3c Gate: R^2 >= 0.990)", fontsize=8.8, fontweight="bold")
    ax.set_xlabel("chi (m, theta_ref=0.5, A0=1 m^2)", fontsize=8)
    ax.set_ylabel("Elevation eta (m)", fontsize=8)
    ax.grid(True, alpha=0.25)
    ax.tick_params(labelsize=7.5)

    # Panel 6: Hypsometric curve + upper/lower slope PDF
    ax = axes[1, 2]
    interior = np.zeros((NY, NX), dtype=bool)
    interior[1:-1, 1:-1] = True
    z_int = eta[interior]
    z_min, z_max = float(np.min(z_int)), float(np.max(z_int))
    if z_max > z_min + 1e-9:
        z_norm = (z_int - z_min) / (z_max - z_min)
        qs = np.linspace(0.0, 1.0, 101)
        a_above = np.array([float(np.mean(z_norm >= q)) for q in qs])
        ax.plot(a_above, qs, color="#1F4E79", lw=1.8,
                label="Hypsometry (HI=%.3f; %s=%.3f)" % (
                    rec["relief"]["hypsometric_integral"], arm["paired_fs_arm_id"], rec["relief"]["fs_HI_anchor"]
                ))
        ax.fill_between(a_above, 0.0, qs, color="#1F4E79", alpha=0.10)
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.05)
    ax.set_xlabel("Area fraction above relative elevation (a/A)", fontsize=8)
    ax.set_ylabel("Relative elevation h/H", fontsize=8)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper right", fontsize=6.7, framealpha=0.92)
    ax.set_title("6. Hypsometry & Virtual Upper/Lower Slope PDF", fontsize=8.8, fontweight="bold")
    ax.tick_params(labelsize=7.5)

    # Inset slope PDF comparing virtual upper vs lower
    ax_in = ax.inset_axes([0.11, 0.10, 0.43, 0.37])
    mu_m = interior & (eta >= eta_c)
    ml_m = interior & (eta < eta_c)
    bins = np.linspace(0.0, 1.25, 32)
    if np.any(mu_m):
        ax_in.hist(cgrad[mu_m], bins=bins, density=True, histtype="step", lw=1.2, color="#D98C4A", label="Upper")
    if np.any(ml_m):
        ax_in.hist(cgrad[ml_m], bins=bins, density=True, histtype="step", lw=1.2, color="#2B6CB0", label="Lower")
    ax_in.set_title("Slope PDF (R=%.2f)" % (rec["slope_xband_w0"]["R_slope_xband"] or 0.0), fontsize=6.8)
    ax_in.tick_params(labelsize=6.0)
    ax_in.legend(loc="upper right", fontsize=5.8, framealpha=0.85)

    # Crisp bottom metrics footer
    tw = rec["trunks_w0"]
    b3 = rec["three_band_ksn_w0"]
    hyg = rec["hygiene"]
    par = rec["parity_s1_vs_att111c"]
    par_str = (
        ("bit-parity=%s (max=%.1e m)" % ("EXACT" if par.get("exact_match") else "FAIL", par.get("max_abs_eta_m", float("nan"))))
        if par.get("checked") else "unseen replicate"
    )
    footer = (
        "G1=%s | %s | Relief=%s m | HI=%s (dHI=%s) | R_slope(w0)=%s (dR=%s) | "
        "R_ksn(w0)=%s (n=%d) | R_3band=%s (n=%d) | R_off=%s | chi_R2_min=%s | E_iso=%s | flute=%s"
        % (
            "PASS" if g1_eval["pass"] else "FAIL",
            par_str,
            _fmt_opt(rec["relief"]["relief_max_min_m"], "%.1f"),
            _fmt_opt(rec["relief"]["hypsometric_integral"], "%.4f"),
            _fmt_opt(rec["relief"]["delta_HI_fs_minus_nc1"], "%+.4f"),
            _fmt_opt(rec["slope_xband_w0"]["R_slope_xband"], "%.3f"),
            _fmt_opt(rec["paired_fs_slope_comparison"]["delta_R_slope_fs_minus_nc1_orig"], "%+.3f"),
            _fmt_opt(tw["R_ksn_contact_med"], "%.3f"), int(tw["n_crossing_trunks"]),
            _fmt_opt(b3["R_ksn_3band_med"], "%.3f"), int(b3["n_pooled_trunks"]),
            _fmt_opt(tw["R_ksn_offlip_med"], "%.3f"),
            _fmt_opt(tw["eta_chi_r2_min"], "%.5f"),
            _fmt_opt(hyg["E_grid_iso"], "%.3f"),
            _fmt_opt(hyg["flute_4_8_excess"], "%.3f"),
        )
    )
    fig.text(
        0.5, 0.014, footer, ha="center", va="bottom", fontsize=7.5, family="monospace",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#F4F6F9", edgecolor="#B8C4D4", lw=0.8),
    )
    fig.subplots_adjust(left=0.055, right=0.955, top=0.905, bottom=0.085, wspace=0.28, hspace=0.28)
    fig.savefig(path, dpi=135)
    plt.close(fig)
    os.chmod(path, 0o644)


def render_nc1_closure_summary_png(path, arm_records, eval_res):
    """Render 6-panel 4-arm CP112 closure summary PNG (<= 3.5 MiB, ZERO Elder Creek RMSE/F1!)."""
    plt, _, _, _ = _mpl()
    by_id = {r["arm_id"]: r for r in arm_records}
    ids = [a["arm_id"] for a in ARMS]
    xs = np.arange(len(ids))
    pill = dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#D0D7DE", alpha=0.88, lw=0.6)

    fig, axes = plt.subplots(2, 3, figsize=(16.5, 9.8), dpi=135)
    fig.patch.set_facecolor("white")
    fig.text(
        0.5, 0.985, BANNER, ha="center", va="top", fontsize=7.6, fontweight="bold",
        color="#7A1C1C",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFF2F2", edgecolor="#C44E52", lw=0.9),
    )
    fig.suptitle(
        "CP112 / ATT-112-C 4-Arm Uniform-Rock Closure Suite Summary  |  Gates: %d/%d PASS  |  Verdict: %s (%s)"
        % (eval_res["n_gates_passed"], eval_res["n_gates_total"], eval_res["verdict"], eval_res["branch"]),
        fontsize=10.5, fontweight="bold", y=0.953,
    )

    # 1. C3 Contact k_sn ratios (single-arm, 3-band, off-lip + 3-seed pool + unseen s2/s3)
    ax = axes[0, 0]
    ax.axhspan(0.85, 1.15, color="#D5F5E3", alpha=0.55, label="Unweakened [0.85, 1.15]")
    ax.axhline(1.35, color="#C0392B", ls=":", lw=1.2, label="Single-arm cap <1.35")
    r_single = [by_id[i]["trunks_w0"]["R_ksn_contact_med"] or np.nan for i in ids]
    r_3b = [by_id[i]["three_band_ksn_w0"]["R_ksn_3band_med"] or np.nan for i in ids]
    r_off = [by_id[i]["trunks_w0"]["R_ksn_offlip_med"] or np.nan for i in ids]
    ax.bar(xs - 0.24, r_single, width=0.22, color="#1F4E79", label="Single-contour")
    ax.bar(xs, r_3b, width=0.22, color="#2E7D32", label="3-contour band")
    ax.bar(xs + 0.24, r_off, width=0.22, color="#7F8C8D", label="Off-lip")
    p3 = eval_res["C3_detail"]["pooled_3seed_R_ksn_med"]
    if p3 is not None:
        ax.axhline(p3, color="#8E44AD", ls="--", lw=1.4, label="3-seed pool=%.3f" % p3)
    ax.set_xticks(xs)
    ax.set_xticklabels(ids, fontsize=8.5)
    ax.set_ylim(0.5, 1.55)
    ax.set_ylabel("R_ksn (w_virt=0)", fontsize=8.5)
    ax.set_title("1. C3: Contact, 3-Band & Off-Lip R_ksn", fontsize=9.2, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper right", fontsize=6.6, ncol=2, framealpha=0.90)

    # 2. C3c eta(chi) Linearity R^2 (NC-1 vs frozen FS)
    ax = axes[0, 1]
    r2_nc = [by_id[i]["trunks_w0"]["eta_chi_r2_min"] or np.nan for i in ids]
    r2_fs = [FROZEN_ATT111C_ANCHORS[by_id[i]["paired_fs_arm_id"]]["eta_chi_r2_max"] for i in ids]
    ax.bar(xs - 0.18, r2_nc, width=0.34, color="#2E7D32", label="NC-1 min R^2 (w0)")
    ax.bar(xs + 0.18, r2_fs, width=0.34, color="#C0392B", alpha=0.80, label="Paired FS max R^2")
    ax.axhline(0.990, color="#1B5E20", ls="--", lw=1.4, label="C3c gate >= 0.990")
    ax.set_xticks(xs)
    ax.set_xticklabels(ids, fontsize=8.5)
    ax.set_ylim(0.80, 1.02)
    ax.set_ylabel("eta(chi) linear R^2", fontsize=8.5)
    ax.set_title("2. C3c: Trunk eta(chi) Linearity Separation", fontsize=9.2, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="lower right", fontsize=7.0, framealpha=0.90)

    # 3. C2 Paired R_slope_xband (NC-1 w0 vs FS orig & sym)
    ax = axes[0, 2]
    sl_nc = [by_id[i]["slope_xband_w0"]["R_slope_xband"] or np.nan for i in ids]
    sl_fs = [FROZEN_ATT111C_ANCHORS[by_id[i]["paired_fs_arm_id"]]["R_slope_xband_orig"] for i in ids]
    sl_fs_s = [FROZEN_ATT111C_ANCHORS[by_id[i]["paired_fs_arm_id"]]["R_slope_xband_sym_m05"] for i in ids]
    ax.bar(xs - 0.24, sl_nc, width=0.22, color="#1F4E79", label="NC-1 (w_virt=0)")
    ax.bar(xs, sl_fs, width=0.22, color="#D95F02", label="Paired FS (orig)")
    ax.bar(xs + 0.24, sl_fs_s, width=0.22, color="#F39C12", label="Paired FS (m>=0.5)")
    ax.axhline(1.10, color="#1F4E79", ls="--", lw=1.2, label="C2 NC-1 <= 1.10")
    ax.axhline(1.25, color="#D95F02", ls=":", lw=1.2, label="FS G3 >= 1.25")
    ax.set_xticks(xs)
    ax.set_xticklabels(ids, fontsize=8.5)
    ax.set_ylim(0.0, 1.95)
    ax.set_ylabel("R_slope_xband", fontsize=8.5)
    ax.set_title("3. C2: Paired x-Band Slope Contrast", fontsize=9.2, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper right", fontsize=6.6, ncol=2, framealpha=0.90)

    # 4. C4 Paired Hypsometric Integral HI
    ax = axes[1, 0]
    hi_nc = [by_id[i]["relief"]["hypsometric_integral"] for i in ids]
    hi_fs = [FROZEN_ATT111C_ANCHORS[by_id[i]["paired_fs_arm_id"]]["hypsometric_integral"] for i in ids]
    ax.bar(xs - 0.18, hi_nc, width=0.34, color="#5B9BD5", label="NC-1 HI")
    ax.bar(xs + 0.18, hi_fs, width=0.34, color="#2E7D32", label="Paired FS HI")
    for k_i in range(len(ids)):
        ax.text(xs[k_i], max(hi_nc[k_i], hi_fs[k_i]) + 0.015, "d=%+.3f" % (hi_fs[k_i] - hi_nc[k_i]),
                ha="center", va="bottom", fontsize=7.4, fontweight="bold", bbox=pill)
    ax.set_xticks(xs)
    ax.set_xticklabels(ids, fontsize=8.5)
    ax.set_ylim(0.0, 0.68)
    ax.set_ylabel("Hypsometric Integral (HI)", fontsize=8.5)
    ax.set_title("4. C4: Plateau Convexity Margin (dHI >= +0.05)", fontsize=9.2, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="lower right", fontsize=7.2, framealpha=0.90)

    # 5. C5 Spectral Hygiene (E_grid_iso <= 1.50 & flute <= 2.00)
    ax = axes[1, 1]
    e_iso = [by_id[i]["hygiene"]["E_grid_iso"] for i in ids]
    flute = [by_id[i]["hygiene"]["flute_4_8_excess"] for i in ids]
    ax.bar(xs - 0.18, e_iso, width=0.34, color="#8E44AD", label="E_grid_iso (<=1.50)")
    ax.bar(xs + 0.18, flute, width=0.34, color="#16A085", label="flute_4_8 (<=2.00)")
    ax.axhline(1.50, color="#C0392B", ls="--", lw=1.3, label="E_grid_iso <= 1.50")
    ax.axhline(2.00, color="#0E6251", ls=":", lw=1.3, label="flute <= 2.00")
    ax.set_xticks(xs)
    ax.set_xticklabels(ids, fontsize=8.5)
    _p5_vals = [v for v in (e_iso + flute) if v is not None and np.isfinite(v)]
    ax.set_ylim(0.0, max(2.35, (max(_p5_vals) + 0.35) if _p5_vals else 2.35))
    ax.set_ylabel("Spectral Ratio", fontsize=8.5)
    ax.set_title("5. C5: Spectral Hygiene on All 4/4 NC-1 Arms", fontsize=9.2, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper right", fontsize=6.7, ncol=2, framealpha=0.90)

    # 6. C6 Timestep Invariance (NC-1_DT vs NC-1_s1 across 6 metrics)
    ax = axes[1, 2]
    c6m = eval_res["C6_detail"]["gating_6_metrics"]
    m_keys = list(c6m.keys())
    m_lbls = ["Relief", "Dd", "HI", "R_slope", "R_ksn", "mu_tilt"]
    drifts_pct = [(c6m[k]["rel_drift"] * 100.0 if c6m[k]["rel_drift"] is not None else np.nan) for k in m_keys]
    bx = np.arange(len(m_keys))
    cols_d = ["#2E7D32" if (np.isfinite(d) and d < 10.0) else "#C0392B" for d in drifts_pct]
    ax.bar(bx, drifts_pct, color=cols_d, width=0.58)
    ax.axhline(10.0, color="#C0392B", ls="--", lw=1.4, label="C6 cap < 10.0%")
    for i_d, d in enumerate(drifts_pct):
        if np.isfinite(d):
            ax.text(bx[i_d], d + 0.35, "%.2f%%" % d, ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    ax.set_xticks(bx)
    ax.set_xticklabels(m_lbls, fontsize=8.0)
    ax.set_ylim(0.0, max(12.5, (max([d for d in drifts_pct if np.isfinite(d)], default=10.0) + 2.5)))
    ax.set_ylabel("Relative Drift (%)", fontsize=8.5)
    ax.set_title("6. C6: NC-1_DT (125 yr) vs NC-1_s1 (250 yr)", fontsize=9.2, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper right", fontsize=7.2, framealpha=0.90)

    unseen_med = eval_res["transparency_diagnostics_non_gating"]["unseen_only_s2_s3_pooled_R_ksn_med"]
    unseen_n = eval_res["transparency_diagnostics_non_gating"]["unseen_only_s2_s3_n_trunks"]
    footer = (
        "Gates C1..C6: %s  |  3-Seed Pooled R_ksn=%s (N=%d)  |  Unseen {s2,s3} Companion=%s (N=%d)  |  "
        "ZERO Elder Creek DEM / RMSE / F1"
        % (
            " ".join("%s=%s" % (k, "PASS" if eval_res["gates"][k] else "FAIL") for k in MECE_GATE_KEYS),
            _fmt_opt(eval_res["C3_detail"]["pooled_3seed_R_ksn_med"], "%.4f"),
            int(eval_res["C3_detail"]["pooled_3seed_n_trunks"]),
            _fmt_opt(unseen_med, "%.4f"),
            int(unseen_n),
        )
    )
    fig.text(
        0.5, 0.015, footer, ha="center", va="bottom", fontsize=7.8, family="monospace",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#F4F6F9", edgecolor="#B8C4D4", lw=0.8),
    )
    fig.subplots_adjust(left=0.055, right=0.975, top=0.895, bottom=0.085, wspace=0.24, hspace=0.30)
    fig.savefig(path, dpi=135)
    plt.close(fig)
    os.chmod(path, 0o644)


def render_nc1_closure_simple_chart_png(path, arm_records, eval_res):
    """Render phone-readable 2x3 portrait SIMPLE comparison chart (<= 3.5 MiB, BIG fonts,
    translucent pill labels, ZERO occluded markers, ZERO Elder Creek RMSE/F1!)."""
    plt, _, _, _ = _mpl()
    by_id = {r["arm_id"]: r for r in arm_records}
    ids = ["NC-1_s1", "NC-1_s2", "NC-1_s3", "NC-1_DT"]
    fs_ids = ["FS-P1", "FS-P2", "FS-P3", "FS-DT"]
    x_lbls = ["Seed 1\n(250 yr)", "Seed 2\n(250 yr)", "Seed 3\n(250 yr)", "Seed 1\n(dt/2=125)"]
    xs = np.arange(4, dtype=np.float64)
    pill = dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#CBD5E1", alpha=0.90, lw=0.7)

    fig, axes = plt.subplots(3, 2, figsize=(11.6, 14.8), dpi=140)
    fig.patch.set_facecolor("white")
    banner_2line = BANNER.replace(" — CP111", "\nCP111", 1)
    fig.text(
        0.5, 0.990, banner_2line, ha="center", va="top", fontsize=8.1, fontweight="bold",
        color="#7A1C1C",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#FFF2F2", edgecolor="#C44E52", lw=0.95),
    )
    fig.suptitle(
        "CP112 Layered Strata (Frozen ATT-111-C FS) vs Uniform Rock (ATT-112-C NC-1, w_virt=0)",
        fontsize=12.2, fontweight="bold", y=0.946,
    )

    # Shared legend at top
    from matplotlib.lines import Line2D
    top_handles = [
        Line2D([0], [0], color="#1F4E79", marker="o", ms=8, lw=2.3, label="Frozen Layered FS (ATT-111-C, sym m>=0.5)"),
        Line2D([0], [0], color="#4A90D9", marker="^", ms=7, lw=1.6, ls="--", label="Frozen Layered FS (orig 0.70/0.30)"),
        Line2D([0], [0], color="#D95F02", marker="s", ms=8, lw=2.3, label="Uniform Rock NC-1 (ATT-112-C, w_virt=0)"),
        Line2D([0], [0], color="#2E7D32", marker="D", ms=7, lw=1.8, ls=":", label="NC-1 3-Contour Band (+/-10%)"),
    ]
    fig.legend(handles=top_handles, loc="upper center", bbox_to_anchor=(0.5, 0.922),
               ncol=2, fontsize=9.1, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1")

    # 1. Contact k_sn Step Ratio
    ax = axes[0, 0]
    ax.axhspan(0.85, 1.15, color="#D5F5E3", alpha=0.55)
    ax.axhline(1.50, color="#1F4E79", ls="--", lw=1.5)
    fs_sym_k = [FROZEN_ATT111C_ANCHORS[f]["R_ksn_contact_sym_m05"] for f in fs_ids]
    fs_orig_k = [FROZEN_ATT111C_ANCHORS[f]["R_ksn_contact_orig"] for f in fs_ids]
    nc_k = [by_id[i]["trunks_w0"]["R_ksn_contact_med"] or np.nan for i in ids]
    nc_3b = [by_id[i]["three_band_ksn_w0"]["R_ksn_3band_med"] or np.nan for i in ids]
    ax.plot(xs, fs_sym_k, "-o", color="#1F4E79", lw=2.3, ms=8)
    ax.plot(xs, fs_orig_k, "--^", color="#4A90D9", lw=1.5, ms=6.5, alpha=0.85)
    ax.plot(xs, nc_k, "-s", color="#D95F02", lw=2.2, ms=7.5)
    ax.plot(xs, nc_3b, ":D", color="#2E7D32", lw=1.8, ms=6.5)
    p3 = eval_res["C3_detail"]["pooled_3seed_R_ksn_med"]
    u2 = eval_res["transparency_diagnostics_non_gating"]["unseen_only_s2_s3_pooled_R_ksn_med"]
    if p3 is not None:
        ax.scatter([1.0], [p3], marker="*", s=220, color="#8E44AD", zorder=6)
        ax.text(0.03, 0.06, "3-seed pool (*): %.3f  |  Unseen {s2,s3}: %s" % (p3, _fmt_opt(u2, "%.3f")),
                transform=ax.transAxes, fontsize=8.4, fontweight="bold", color="#4A235A", bbox=pill)
    ax.text(0.97, 0.91, "FS >= 1.50", transform=ax.transAxes, ha="right", fontsize=8.6, fontweight="bold", color="#1F4E79", bbox=pill)
    ax.text(0.50, 0.425, "NC-1 [0.85, 1.15]", transform=ax.transAxes, ha="center", fontsize=8.4, fontweight="bold", color="#1B5E20", bbox=pill, zorder=7)
    ax.set_ylim(0.55, 2.15)
    ax.set_xticks(xs); ax.set_xticklabels(x_lbls, fontsize=9.2)
    ax.set_ylabel("R_ksn", fontsize=10.5, fontweight="bold")
    ax.set_title("1. Contact k_sn Step Ratio (C3)", fontsize=11.0, fontweight="bold")
    ax.grid(True, alpha=0.28)

    # 2. Trunk eta(chi) Linearity R^2
    ax = axes[0, 1]
    ax.axhspan(0.990, 1.005, color="#D5F5E3", alpha=0.55)
    ax.axhline(0.990, color="#1B5E20", ls="--", lw=1.5)
    nc_r2 = [by_id[i]["trunks_w0"]["eta_chi_r2_min"] or np.nan for i in ids]
    fs_r2_med = [FROZEN_ATT111C_ANCHORS[f]["eta_chi_r2_med"] for f in fs_ids]
    fs_r2_max = [FROZEN_ATT111C_ANCHORS[f]["eta_chi_r2_max"] for f in fs_ids]
    ax.plot(xs, nc_r2, "-s", color="#D95F02", lw=2.3, ms=8)
    ax.plot(xs, fs_r2_med, "-o", color="#1F4E79", lw=2.3, ms=8)
    ax.plot(xs, fs_r2_max, "--^", color="#4A90D9", lw=1.4, ms=6.5, alpha=0.80)
    ax.text(0.97, 0.90, "NC-1 Gate >= 0.990", transform=ax.transAxes, ha="right", fontsize=8.6, fontweight="bold", color="#1B5E20", bbox=pill)
    ax.text(0.97, 0.14, "All FS Trunks <= 0.967", transform=ax.transAxes, ha="right", fontsize=8.4, fontweight="bold", color="#1F4E79", bbox=pill)
    ax.set_ylim(0.86, 1.015)
    ax.set_xticks(xs); ax.set_xticklabels(x_lbls, fontsize=9.2)
    ax.set_ylabel("eta(chi) Linear R^2", fontsize=10.5, fontweight="bold")
    ax.set_title("2. Trunk Profile Linearity eta(chi) R^2 (C3c)", fontsize=11.0, fontweight="bold")
    ax.grid(True, alpha=0.28)

    # 3. x-Band Slope Ratio R_slope
    ax = axes[1, 0]
    ax.axhspan(0.0, 1.10, color="#FFF3E0", alpha=0.42)
    ax.axhline(1.25, color="#1F4E79", ls="--", lw=1.5)
    ax.axhline(1.10, color="#B94A00", ls=":", lw=1.5)
    fs_sl_s = [FROZEN_ATT111C_ANCHORS[f]["R_slope_xband_sym_m05"] for f in fs_ids]
    fs_sl_o = [FROZEN_ATT111C_ANCHORS[f]["R_slope_xband_orig"] for f in fs_ids]
    nc_sl = [by_id[i]["slope_xband_w0"]["R_slope_xband"] or np.nan for i in ids]
    ax.plot(xs, fs_sl_s, "-o", color="#1F4E79", lw=2.3, ms=8)
    ax.plot(xs, fs_sl_o, "--^", color="#4A90D9", lw=1.5, ms=6.5, alpha=0.85)
    ax.plot(xs, nc_sl, "-s", color="#D95F02", lw=2.3, ms=8)
    ax.text(0.03, 0.90, "FS >= 1.25  |  FS - NC-1 >= +0.20", transform=ax.transAxes, fontsize=8.4, fontweight="bold", color="#1F4E79", bbox=pill)
    ax.text(0.97, 0.14, "NC-1 <= 1.10", transform=ax.transAxes, ha="right", fontsize=8.6, fontweight="bold", color="#B94A00", bbox=pill)
    _s3_vals = [v for v in (fs_sl_s + fs_sl_o + nc_sl) if v is not None and np.isfinite(v)]
    _s3_lo = min(0.45, (min(_s3_vals) - 0.12) if _s3_vals else 0.45)
    _s3_hi = max(1.85, (max(_s3_vals) + 0.15) if _s3_vals else 1.85)
    ax.set_ylim(_s3_lo, _s3_hi)
    ax.set_xticks(xs); ax.set_xticklabels(x_lbls, fontsize=9.2)
    ax.set_ylabel("R_slope_xband", fontsize=10.5, fontweight="bold")
    ax.set_title("3. Hard/Soft x-Band Slope Contrast (C2)", fontsize=11.0, fontweight="bold")
    ax.grid(True, alpha=0.28)

    # 4. Plateau Convexity HI
    ax = axes[1, 1]
    fs_hi = [FROZEN_ATT111C_ANCHORS[f]["hypsometric_integral"] for f in fs_ids]
    nc_hi = [by_id[i]["relief"]["hypsometric_integral"] for i in ids]
    ax.plot(xs, fs_hi, "-o", color="#1F4E79", lw=2.3, ms=8)
    ax.plot(xs, nc_hi, "-s", color="#D95F02", lw=2.3, ms=8)
    ax.fill_between(xs, nc_hi, fs_hi, color="#BBDEFB", alpha=0.35)
    for k_i in range(4):
        ax.text(xs[k_i], 0.5 * (fs_hi[k_i] + nc_hi[k_i]), "%+.3f" % (fs_hi[k_i] - nc_hi[k_i]),
                ha="center", va="center", fontsize=8.3, fontweight="bold", color="#0D47A1", bbox=pill)
    ax.text(0.97, 0.08, "Gate C4: FS - NC-1 >= +0.050", transform=ax.transAxes, ha="right", fontsize=8.6, fontweight="bold", color="#1F4E79", bbox=pill)
    ax.set_ylim(0.32, 0.62)
    ax.set_xticks(xs); ax.set_xticklabels(x_lbls, fontsize=9.2)
    ax.set_ylabel("Hypsometric Integral (HI)", fontsize=10.5, fontweight="bold")
    ax.set_title("4. Plateau Convexity Margin (C4)", fontsize=11.0, fontweight="bold")
    ax.grid(True, alpha=0.28)

    # 5. Spectral Hygiene E_grid_iso (dynamic headroom so off-scale C5 failures never clip)
    ax = axes[2, 0]
    fs_iso = [FROZEN_ATT111C_ANCHORS[f]["E_grid_iso"] for f in fs_ids]
    nc_iso = [by_id[i]["hygiene"]["E_grid_iso"] for i in ids]
    _i5_vals = [v for v in (fs_iso + nc_iso) if v is not None and np.isfinite(v)]
    _i5_lo = min(0.90, (min(_i5_vals) - 0.08) if _i5_vals else 0.90)
    _i5_hi = max(1.75, (max(_i5_vals) + 0.22) if _i5_vals else 1.75)
    ax.axhspan(1.50, _i5_hi + 0.05, color="#FADBD8", alpha=0.45)
    ax.axhline(1.50, color="#C0392B", ls="--", lw=1.6)
    ax.axhline(1.00, color="#7F8C8D", ls=":", lw=1.2)
    ax.plot(xs, fs_iso, "-o", color="#1F4E79", lw=2.3, ms=8)
    ax.plot(xs, nc_iso, "-s", color="#D95F02", lw=2.3, ms=8)
    ax.text(0.97, 0.88, "C5 Ceiling <= 1.50", transform=ax.transAxes, ha="right", fontsize=8.8, fontweight="bold", color="#922B21", bbox=pill, zorder=7)
    ax.text(0.03, 0.08, "Isotropic = 1.00", transform=ax.transAxes, fontsize=8.4, color="#566573", bbox=pill, zorder=7)
    ax.set_ylim(_i5_lo, _i5_hi)
    ax.set_xticks(xs); ax.set_xticklabels(x_lbls, fontsize=9.2)
    ax.set_ylabel("E_grid_iso", fontsize=10.5, fontweight="bold")
    ax.set_title("5. Anti-Striping Grid Isotropy (C5)", fontsize=11.0, fontweight="bold")
    ax.grid(True, alpha=0.28)

    # 6. NC-1 Timestep Invariance (dt=250 -> 125 yr)
    ax = axes[2, 1]
    c6m = eval_res["C6_detail"]["gating_6_metrics"]
    m_keys = list(c6m.keys())
    m_lbls = ["Relief", "Dd", "HI", "R_slope", "R_ksn", "mu_tilt"]
    drifts = [(c6m[k]["rel_drift"] * 100.0 if c6m[k]["rel_drift"] is not None else np.nan) for k in m_keys]
    bx = np.arange(len(m_keys))
    ax.axhspan(10.0, 14.0, color="#FADBD8", alpha=0.45)
    ax.axhline(10.0, color="#C0392B", ls="--", lw=1.6)
    cols = ["#2E7D32" if (np.isfinite(d) and d < 10.0) else "#C0392B" for d in drifts]
    ax.bar(bx, drifts, color=cols, width=0.58)
    for i_d, d in enumerate(drifts):
        if np.isfinite(d):
            ax.text(bx[i_d], d + 0.35, "%.1f%%" % d, ha="center", va="bottom", fontsize=8.4, fontweight="bold")
    ax.text(0.97, 0.87, "C6 Cap < 10.0%", transform=ax.transAxes, ha="right", fontsize=8.8, fontweight="bold", color="#922B21", bbox=pill)
    ax.set_xticks(bx); ax.set_xticklabels(m_lbls, fontsize=9.0)
    ax.set_ylim(0.0, max(13.0, max([d for d in drifts if np.isfinite(d)], default=10.0) + 3.0))
    ax.set_ylabel("Relative Drift (%)", fontsize=10.5, fontweight="bold")
    ax.set_title("6. NC-1 Timestep Drift (250 -> 125 yr, C6)", fontsize=11.0, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.28)

    footer = (
        "CP112 / ATT-112-C (%s): %d/%d Gates PASS  |  Verdict: %s (%s)\n"
        "Separate Ledger: cp112_nc1_closure_ledger.csv (4 rows)  |  "
        "CP111 27-Trial CSV & Elder Creek 41-Trial CSV 100%% Untouched  |  ZERO RMSE / F1"
        % (
            PROTOCOL_ID, eval_res["n_gates_passed"], eval_res["n_gates_total"],
            eval_res["verdict"], eval_res["branch"],
        )
    )
    fig.text(
        0.5, 0.012, footer, ha="center", va="bottom", fontsize=8.4, family="monospace",
        bbox=dict(boxstyle="round,pad=0.30", facecolor="#F4F6F9", edgecolor="#B8C4D4", lw=0.9),
    )
    fig.subplots_adjust(left=0.085, right=0.965, top=0.872, bottom=0.075, wspace=0.25, hspace=0.36)
    fig.savefig(path, dpi=140)
    plt.close(fig)
    os.chmod(path, 0o644)


# ---------------------------------------------------------------------------
# I/O helpers, separate 4-row CSV writer & execute_arms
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


def _build_closure_csv_row(arm, rec, g1_eval, verdict_str, branch_str):
    diag = rec.get("diag") or {}
    clos = rec.get("solid_pore_closure") or {}
    da = rec.get("diffusion_substeps_audit") or {}
    st = rec.get("steep_slope_guard") or {}
    par = rec.get("parity_s1_vs_att111c") or {}
    rel = rec.get("relief") or {}
    dr = rec.get("drainage") or {}
    sl = rec.get("slope_xband_w0") or {}
    pfs = rec.get("paired_fs_slope_comparison") or {}
    tw = rec.get("trunks_w0") or {}
    b3 = rec.get("three_band_ksn_w0") or {}
    tl = rec.get("tilt") or {}
    hy = rec.get("hygiene") or {}

    def _f(v):
        x = finite_or_none(v)
        return "" if x is None else repr(float(x))

    return {
        "closure_trial_index": arm["closure_trial_index"],
        "checkpoint": CHECKPOINT,
        "attempt": EXEC_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "regime_id": REGIME_ID,
        "arm_num": arm["arm_num"],
        "arm_id": arm["arm_id"],
        "arm_role": arm["arm_role"],
        "seed_id": arm["seed_id"],
        "seed_sha256_prefix": SEED_DEFS[arm["seed_id"]]["verified_sha256"][:16],
        "paired_fs_arm_id": arm["paired_fs_arm_id"],
        "unseen_replicate": int(bool(arm["unseen_replicate"])),
        "dt_yr": repr(float(arm["dt_yr"])),
        "n_steps": int(arm["n_steps"]),
        "w_virt_m": repr(float(W_VIRT_M)),
        "hf_ref_paired_fs": _f(rec.get("hf_ref_paired_fs")),
        "eta_c_virt_m": _f(rec.get("eta_c_virt_m")),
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
        "parity_s1_checked": int(bool(par.get("checked"))),
        "parity_s1_max_abs_eta_m": _f(par.get("max_abs_eta_m")),
        "parity_s1_max_abs_R_m": _f(par.get("max_abs_R_m")),
        "parity_s1_max_abs_H_m": _f(par.get("max_abs_H_m")),
        "parity_s1_exact_match": ("" if par.get("exact_match") is None else int(bool(par.get("exact_match")))),
        "relief_max_min_m": _f(rel.get("relief_max_min_m")),
        "Dd_km_per_km2": _f(dr.get("Dd_km_per_km2")),
        "hypsometric_integral": _f(rel.get("hypsometric_integral")),
        "fs_HI_anchor": _f(rel.get("fs_HI_anchor")),
        "delta_HI_fs_minus_nc1": _f(rel.get("delta_HI_fs_minus_nc1")),
        "n_valid_xband_strips": sl.get("n_valid_strips"),
        "R_slope_xband_w0": _f(sl.get("R_slope_xband")),
        "R_slope_xband_ridge_trim_w0": _f(rec.get("slope_xband_ridge_trim_w0")),
        "fs_R_slope_orig": _f(pfs.get("fs_R_slope_orig")),
        "fs_R_slope_sym_m05": _f(pfs.get("fs_R_slope_sym_m05")),
        "delta_R_slope_fs_minus_nc1_orig": _f(pfs.get("delta_R_slope_fs_minus_nc1_orig")),
        "delta_R_slope_fs_minus_nc1_sym": _f(pfs.get("delta_R_slope_fs_minus_nc1_sym")),
        "n_trunks_contact_w0": tw.get("n_crossing_trunks"),
        "R_ksn_contact_w0": _f(tw.get("R_ksn_contact_med")),
        "R_ksn_offlip_w0": _f(tw.get("R_ksn_offlip_med")),
        "n_trunks_3band_w0": b3.get("n_pooled_trunks"),
        "R_ksn_3band_w0": _f(b3.get("R_ksn_3band_med")),
        "dx_kz_contact_w0_m": _f(tw.get("dx_kz_contact_med_m")),
        "eta_chi_r2_min": _f(tw.get("eta_chi_r2_min")),
        "eta_chi_r2_med": _f(tw.get("eta_chi_r2_med")),
        "eta_chi_rms_max_m": _f(tw.get("eta_chi_rms_max_m")),
        "mu_tilt": _f(tl.get("mu_tilt")),
        "f_exit_W": _f(tl.get("f_exit_W")),
        "E_grid_iso": _f(hy.get("E_grid_iso")),
        "flute_4_8_excess": _f(hy.get("flute_4_8_excess")),
        "arm_G1_pass": int(bool(g1_eval.get("pass"))),
        "call_wall_s": _f(rec.get("call_wall_s")),
        "suite_verdict": verdict_str,
        "suite_branch": branch_str,
    }


def execute_arms(pkg_dir, repo_root, solver=None, budget=None, parity_anchor_arrays=None):
    """Execute the 4 bounded CP112 / ATT-112-C offline arms, write dedicated separate
    4-row ledger cp112_nc1_closure_ledger.csv, 4 terminal .npz files, 6 PNGs, failures CSV,
    and run summary JSON. Strictly NEVER touches cp110 or cp108 CSVs."""
    pkg_dir = Path(pkg_dir)
    repo_root = Path(repo_root)
    res_dir = pkg_dir / "results"
    if res_dir.exists():
        raise GuardError("results/ already exists")
    res_dir.mkdir(parents=False, exist_ok=False)

    if budget is None:
        budget = SolverBudget(max_calls=CAPS["max_solver_calls"])
    t_suite_0 = time.monotonic()

    # Load frozen ATT-111-C NC-1 parity anchor strictly once (SHA-verified) unless injected by smoke test
    if parity_anchor_arrays is None:
        parity_anchor_arrays = _load_frozen_att111c_nc1_parity_npz(repo_root)

    # Pre-generate and Firewall-F1 verify all 3 locked pink-noise ICs
    pink_ics = {}
    pink_meta = {}
    for sid in ("s_1", "s_2", "s_3"):
        z_ic, meta = generate_pink_noise_ic(sid)
        assert_firewall_zero_dem_ic(z_ic, np.zeros_like(z_ic), sid)
        pink_ics[sid] = z_ic
        pink_meta[sid] = meta

    failures = []
    arm_records = []
    stop_reason = "ALL_4_ARMS_COMPLETED"

    for arm in ARMS:
        wall_rem = float(CAPS["total_wall_s"]) - (time.monotonic() - t_suite_0)
        if wall_rem <= 5.0:
            stop_reason = "TOTAL_WALL_CAP_REACHED"
            failures.append({
                "closure_trial_index": arm["closure_trial_index"], "arm_id": arm["arm_id"],
                "stage": "budget", "reason": "wall_cap", "detail": "insufficient wall budget",
            })
            break
        budget.consume()
        cfgv = build_arm_cfg(arm)
        R0 = pink_ics[arm["seed_id"]].copy()
        H0 = np.zeros_like(R0)
        assert_firewall_zero_dem_ic(R0, H0, arm["seed_id"])

        call_timeout = min(float(CAPS["per_call_wall_s"]), max(5.0, wall_rem))
        t0 = time.monotonic()
        if solver is not None:
            res = solver(cfgv, R0, H0, arm)
        else:
            res = run_solver_in_child(repo_root, cfgv, R0, H0, timeout_s=call_timeout)
        call_wall_s = time.monotonic() - t0

        unpacked_ok, unpacked_arrs, unpack_reason = _unpack_solver_arrays_2d(res, ny=NY, nx=NX)
        if not unpacked_ok:
            failures.append({
                "closure_trial_index": arm["closure_trial_index"], "arm_id": arm["arm_id"],
                "stage": "solver", "reason": str(unpack_reason),
                "detail": str(res.get("error") or "") if isinstance(res, dict) else "",
            })
            rec = {
                "arm_num": arm["arm_num"], "closure_trial_index": arm["closure_trial_index"],
                "arm_id": arm["arm_id"], "arm_role": arm["arm_role"], "seed_id": arm["seed_id"],
                "paired_fs_arm_id": arm["paired_fs_arm_id"], "unseen_replicate": arm["unseen_replicate"],
                "dt_yr": arm["dt_yr"], "n_steps": arm["n_steps"],
                "rc": (res.get("rc", -1) if isinstance(res, dict) else -1),
                "finite_ok": False, "call_wall_s": call_wall_s,
                "diag": (dict(res.get("diag") or {}) if isinstance(res, dict) and isinstance(res.get("diag"), dict) else {}),
            }
            rec["g1_eval"] = evaluate_arm_g1_validity(rec, arm)
            arm_records.append(rec)
            continue

        eta, R_arr, H_arr = unpacked_arrs
        diag = dict(res.get("diag") or {})
        rec = compute_nc1_arm_metrics(
            arm, cfgv, R0, eta, R_arr, H_arr, diag, call_wall_s,
            parity_arrays=(parity_anchor_arrays if arm.get("requires_att111c_bit_parity") else None),
        )
        rec["rc"] = int(res.get("rc", 0))
        rec["load_wall_s"] = finite_or_none(res.get("load_wall_s"))
        rec["child_wall_s"] = finite_or_none(res.get("child_wall_s"))
        g1_eval = evaluate_arm_g1_validity(rec, arm)
        rec["g1_eval"] = g1_eval
        if not g1_eval["pass"]:
            failures.append({
                "closure_trial_index": arm["closure_trial_index"], "arm_id": arm["arm_id"],
                "stage": "C1_validity", "reason": "g1_or_parity_failed",
                "detail": dumps_strict({k: v for k, v in g1_eval.items() if v is False}),
            })

        # Save compressed terminal .npz (float64 eta, R, H, zeta, w_cum)
        pc = rec["_plot_cache"]
        npz_path = res_dir / ("cp112b_r2_arm%02d_%s_terminal_eta_H.npz" % (arm["arm_num"], arm["arm_id"]))
        np.savez_compressed(
            npz_path, eta=pc["eta"], R=pc["R"], H=pc["H"], zeta=pc["zeta"], w_cum=pc["w_cum"],
        )
        os.chmod(npz_path, 0o644)
        rec["npz_bytes"] = npz_path.stat().st_size

        # Render arm 6-panel plate PNG
        plate_path = res_dir / ("cp112b_r2_arm%02d_%s_plate.png" % (arm["arm_num"], arm["arm_id"]))
        render_nc1_arm_6panel_plate(plate_path, arm, rec, g1_eval)
        pb = plate_path.stat().st_size
        if pb > CAPS["png_bytes_each"]:
            raise GuardError("Plate PNG exceeds 3.5 MiB cap: %s (%d B)" % (plate_path.name, pb))
        rec["plate_png_bytes"] = pb
        rec.pop("_plot_cache", None)
        arm_records.append(rec)

    eval_res = evaluate_protocol_nc1_closure_v1(arm_records)

    # Render suite summary PNG & phone-readable simple comparison chart PNG
    suite_png = res_dir / SUITE_SUMMARY_PNG_NAME
    simple_png = res_dir / SIMPLE_CHART_PNG_NAME
    if len(arm_records) == 4 and all(r.get("finite_ok") for r in arm_records):
        render_nc1_closure_summary_png(suite_png, arm_records, eval_res)
        render_nc1_closure_simple_chart_png(simple_png, arm_records, eval_res)
        for pp in (suite_png, simple_png):
            if pp.stat().st_size > CAPS["png_bytes_each"]:
                raise GuardError("PNG exceeds 3.5 MiB cap: %s (%d B)" % (pp.name, pp.stat().st_size))

    # Write dedicated separate 4-row CP112 closure ledger CSV (NEVER touching cp110 or cp108!)
    csv_rows = []
    for arm, rec in zip(ARMS, arm_records):
        csv_rows.append(_build_closure_csv_row(
            arm, rec, rec["g1_eval"], eval_res["verdict"], eval_res["branch"]
        ))
    _write_csv_rows(res_dir / LEDGER_CSV_NAME, CLOSURE_CSV_COLS, csv_rows)
    _write_csv_rows(res_dir / FAILURES_CSV_NAME, FAIL_COLS, failures)

    summary = {
        "schema": "v10.2b-r2-cp112b-run-summary-v1",
        "checkpoint": CHECKPOINT,
        "attempt": EXEC_ATTEMPT,
        "prereg_attempt": PREREG_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "regime_id": REGIME_ID,
        "banner": BANNER,
        "cp112a_memo_banner": CP112A_MEMO_BANNER,
        "non_retroactive_governance": {
            "cp111_att111c_preserved_unchanged": True,
            "cp110_27trial_csv_touched": False,
            "cp108_41trial_elder_creek_csv_touched": False,
            "dedicated_separate_ledger_csv": LEDGER_CSV_NAME,
        },
        "solver_call_cap": CAPS["max_solver_calls"],
        "solver_calls_used": budget.used,
        "stop_reason": stop_reason,
        "total_wall_s": time.monotonic() - t_suite_0,
        "pink_noise_ics": pink_meta,
        "frozen_att111c_anchors": FROZEN_ATT111C_ANCHORS,
        "arms": arm_records,
        "failures": failures,
        "protocol_evaluation": eval_res,
        "suite_summary_png_bytes": suite_png.stat().st_size if suite_png.is_file() else None,
        "simple_chart_png_bytes": simple_png.stat().st_size if simple_png.is_file() else None,
        "claim_limits": [
            BANNER,
            "Target-independent synthetic uniform-rock negative-control closure only; zero Elder Creek DEM input and zero pointwise RMSE/F1 scoring.",
            "100% unmodified E0_LOCKED (8196430a...) and space_lem.cpp (1239dfd5...); zero C++ edits.",
            "CP111 ATT-111-C (12/13, FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION) remains permanently preserved unchanged in cp110_flat_strata_benchmark_trend.csv (882951a2...).",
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
def _w0_and_metrics_selftest():
    """Verify exact w_virt = 0 continuous-eta crossing, 3-contour band, eta(chi) R^2,
    and R2-ADV-01 flute/Parseval math on synthetic surfaces (0 .npz / 0 .dylib loads)."""
    # 1. Exact continuous-eta linear interpolation & eta(chi) R^2 = 1.0 on analytic steady-state profile
    s_arr = np.linspace(0.0, 5000.0, 201)
    A_arr = 2.5e6 * (1.0 - 0.85 * (s_arr / 5000.0)) ** 1.5
    integrand = (1.0 / A_arr) ** 0.5
    chi = np.zeros_like(s_arr)
    chi[1:] = np.cumsum(0.5 * (integrand[:-1] + integrand[1:]) * np.diff(s_arr))
    ksn_true = 85.0
    eta_smooth = ksn_true * chi
    fit_smooth = compute_eta_chi_r2(s_arr, eta_smooth, A_arr)

    # Stepped profile (2.0x ksn jump across chi_mid -> R^2 drops far below 0.990)
    chi_mid = float(np.median(chi))
    eta_step = np.where(chi <= chi_mid, 60.0 * chi, 60.0 * chi_mid + 180.0 * (chi - chi_mid))
    fit_step = compute_eta_chi_r2(s_arr, eta_step, A_arr)

    # 2. R2-ADV-01 spectral calibration (k^-4 isotropic ~1.0443 vs 2.5x fluted ~5.8709 & Parseval identity)
    rng = np.random.default_rng(42)
    n = 198
    fx = np.fft.fftfreq(n, d=DX)[None, :]
    fy = np.fft.fftfreq(n, d=DX)[:, None]
    fr = np.hypot(fx, fy)
    F = np.fft.fft2(rng.standard_normal((n, n)))
    with np.errstate(divide="ignore"):
        amp = np.where(fr > 0.0, fr ** (-2.0), 0.0)
    z_k4 = np.fft.ifft2(F * amp).real
    fl_k4 = compute_flute_4_8_excess(z_k4, dx=DX)

    amp_fl = amp.copy()
    amp_fl[(fr >= 1.0 / 200.0) & (fr <= 1.0 / 100.0)] *= 2.5
    z_fl = np.fft.ifft2(F * amp_fl).real
    fl_hi = compute_flute_4_8_excess(z_fl, dx=DX)

    iso_d = compute_e_grid_iso_decomposition(z_k4, dx=DX)
    parseval_err = abs(
        iso_d["E_grid_iso"]
        - (
            iso_d["n_cardinal_modes"] * iso_d["cardinal_0_90_ratio"]
            + iso_d["n_diagonal_modes"] * iso_d["diagonal_45_135_ratio"]
        ) / float(iso_d["n_grid_modes"])
    )

    ok = bool(
        fit_smooth["r2"] is not None and abs(fit_smooth["r2"] - 1.0) < 1e-12
        and abs(fit_smooth["ksn_chi"] - ksn_true) < 1e-9
        and fit_smooth["rms_m"] < 1e-10
        and fit_step["r2"] is not None and fit_step["r2"] < 0.970
        and 0.90 <= fl_k4["flute_4_8_excess"] <= 1.25
        and fl_hi["flute_4_8_excess"] > 4.5
        and parseval_err < 1e-12
    )
    return {
        "eta_chi_smooth_r2": fit_smooth["r2"],
        "eta_chi_smooth_ksn": fit_smooth["ksn_chi"],
        "eta_chi_stepped_r2": fit_step["r2"],
        "flute_k_minus_4": fl_k4["flute_4_8_excess"],
        "flute_2p5x_fluted": fl_hi["flute_4_8_excess"],
        "parseval_cardinal_diag_err": parseval_err,
        "pass": ok,
    }


def _mece_64_exhaustive_check():
    counts = {b: 0 for b in MECE_BRANCHES}
    for mask in range(1 << len(MECE_GATE_KEYS)):
        st = {k: bool((mask >> i) & 1) for i, k in enumerate(MECE_GATE_KEYS)}
        v, b = classify_protocol_nc1_closure_mece(st)
        if b not in counts:
            raise GuardError("Unexpected MECE branch: %s" % b)
        counts[b] += 1
    expected = {
        "ABORT_NC1_NUMERICAL_OR_PARITY_INVALIDITY": 32,
        "FALSIFIED_NC1_GEOMORPHIC_NULL_CONTAMINATION": 28,
        "FALSIFIED_NC1_SPECTRAL_HYGIENE_ONLY": 2,
        "FALSIFIED_NC1_DT_INVARIANCE_ONLY": 1,
        "SUPPORTED_NC1_CLOSURE_V1": 1,
    }
    return {
        "total_states": sum(counts.values()),
        "branch_counts": counts,
        "pass": (counts == expected and sum(counts.values()) == 64),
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
        "arms_count_4": len(spec.get("arms", [])) == 4,
        "gate_thresholds_match": spec.get("closure_gate_thresholds") == CLOSURE_GATE_THRESHOLDS,
        "csv_cols_match": spec.get("dedicated_csv_columns") == CLOSURE_CSV_COLS,
        "caps_match": spec.get("caps") == CAPS,
        "design_le_32kib": dp.stat().st_size <= 32768,
        "design_has_banner": BANNER in design_txt,
        "design_has_all_4_arms": all(a["arm_id"] in design_txt for a in ARMS),
        "design_has_all_5_branches": all(b in design_txt for b in MECE_BRANCHES),
    }
    return {"pass": all(checks.values()), **checks}


def readiness_check(pkg_dir=None, repo_root=None):
    """Run all 12 offline readiness gates (0 .dylib loads, 0 .npz loads, results/ absent)."""
    pkg_dir = Path(pkg_dir) if pkg_dir else default_pkg_dir()
    repo_root = Path(repo_root) if repo_root else default_repo_root()
    rep = {
        "schema": "v10.2b-r2-cp112b-readiness-report-v1",
        "checkpoint": CHECKPOINT,
        "attempt": PREREG_ATTEMPT,
        "execution_attempt_label": EXEC_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "regime_id": REGIME_ID,
        "banner": BANNER,
        "dylib_loaded": False,
    }
    gates = {}

    # G1: All 319 upstream pins unchanged + 21 predecessor directory counts (incl. immutable R1)
    rep["upstream_pins_319"] = verify_all_upstream_pins(repo_root)
    gates["G1_PINS_319_UNCHANGED"] = bool(rep["upstream_pins_319"]["pass"])

    # G2: 90-field SimConfig ABI + 60/60 C++17 flat-strata/NC-1 source checks
    rep["abi"] = abi_check(repo_root)
    cpp_path = repo_root / UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"]
    rep["cpp_flat_strata_equations"] = verify_cpp_flat_strata_equations(cpp_path)
    gates["G2_ABI_AND_CPP_SOURCE"] = bool(rep["abi"]["pass"] and rep["cpp_flat_strata_equations"]["pass"])

    # G3: ATT-111-B 90-field NC-1 parity, frozen ATT-111-C anchor parity & V1-V3 unweakened threshold lock
    rep["att111b_parity_and_lock"] = check_att111b_nc1_config_and_anchor_parity(repo_root)
    gates["G3_ATT111B_NC1_PARITY_AND_V1_V3_LOCK"] = bool(rep["att111b_parity_and_lock"]["pass"])

    # G4: Exact mech_id=6 uplift tilt & lith_mode=0 uniform-rock K_r invariance math
    w_cum = compute_w_cum(BASE_NC1_FIXD_SIM_CONFIG, frac=1.0)
    intr = np.zeros((NY, NX), dtype=bool)
    intr[1:-1, 1:-1] = True
    mean_w = float(np.mean(w_cum[intr]))
    lith0 = compute_lagrangian_lithology(np.zeros((NY, NX)), w_cum, BASE_NC1_FIXD_SIM_CONFIG)
    g4_ok = bool(
        abs(mean_w - W_TOT_M) < 1e-12
        and float(np.max(np.abs(lith0["hard_frac"]))) == 0.0
        and float(np.max(np.abs(lith0["K_r_arr"] - 1.2e-5))) == 0.0
    )
    rep["mech6_and_lith0_math"] = {
        "mean_w_cum_interior_m": mean_w,
        "w_west_m": float(w_cum[NY // 2, 1]),
        "w_east_m": float(w_cum[NY // 2, NX - 2]),
        "lith0_hard_frac_max": float(np.max(np.abs(lith0["hard_frac"]))),
        "lith0_Kr_max_err": float(np.max(np.abs(lith0["K_r_arr"] - 1.2e-5))),
        "pass": g4_ok,
    }
    gates["G4_MECH6_AND_LITH0_UNIFORM_MATH"] = g4_ok

    # G5: Locked 3-seed PCG64 pink-noise ICs deterministic & zero-DEM verified
    ics_rep = {}
    g5_ok = True
    for sid in ("s_1", "s_2", "s_3"):
        z1, m1 = generate_pink_noise_ic(sid)
        z2, _ = generate_pink_noise_ic(sid)
        assert_firewall_zero_dem_ic(z1, np.zeros_like(z1), sid)
        det = bool(np.array_equal(z1, z2))
        m1["deterministic_repeat"] = det
        ics_rep[sid] = m1
        if not det:
            g5_ok = False
    rep["pink_noise_ics"] = ics_rep
    gates["G5_PINK_NOISE_ICS_3SEEDS"] = g5_ok

    # G6: w_virt=0 eta(chi) linearity + R2-ADV-01 flute/Parseval self-test
    rep["w0_and_spectral_selftest"] = _w0_and_metrics_selftest()
    gates["G6_W0_CHI_AND_SPECTRAL_CALIBRATION"] = bool(rep["w0_and_spectral_selftest"]["pass"])

    # G7: Exhaustive 2^6 = 64-state 5-branch MECE router
    rep["mece_64_check"] = _mece_64_exhaustive_check()
    gates["G7_MECE_5BRANCH_64_EXHAUSTIVE"] = bool(rep["mece_64_check"]["pass"])

    # G8: Anti-mixing Firewall F1..F5 + AST audit
    rep["firewall_and_ast"] = check_firewall_and_ast()
    gates["G8_ANTI_MIXING_FIREWALL_F1_TO_F5"] = bool(rep["firewall_and_ast"]["pass"])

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

    # G11: Fail-closed review/manifest/budget/firewall guard self-tests (26 prior verdict tokens incl. R1)
    rep["guard_selftest"] = guard_selftest(repo_root)
    gates["G11_GUARDS_26_PRIOR_TOKENS"] = all(rep["guard_selftest"].values())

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
    ap = argparse.ArgumentParser(description="CP112 / ATT-112-B -> ATT-112-C Uniform-Rock Closure Runner")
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
