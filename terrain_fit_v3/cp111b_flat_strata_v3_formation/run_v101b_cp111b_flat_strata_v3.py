#!/usr/bin/env python3
"""CP111 / ATT-111-B (preregistration & readiness) -> ATT-111-C (execution label):
Target-Independent Synthetic Flat-Strata Formation Protocol V3 (PROTOCOL_FLAT_STRATA_V3, FIX-D / A3 Regime).

Implements the offline calibrated 3-knob FIX-D (A3) physics solution and exact 4-fold C_4 antithetic
NC-3 directional control documented in v10_1_cp111a_nc3_and_dt_contact_design/CP111A_DESIGN_AND_PHYSICS_MEMO.md
(sha256 083524a4...) following certified ATT-110-E (09fdf3a0..., ALL 6/6 primary geomorphic gates G1..G6 PASS)
on 100% unmodified E0_LOCKED (libspace_lem_1239dfd52731.dylib, sha256 8196430a...; space_lem.cpp, sha256 1239dfd5...).

ZERO GATE WEAKENING & ZERO SEED CHERRY-PICKING:
  - ALL 13/13 G1..G7 numeric thresholds remain 100% IDENTICAL to FROZEN_V100B_CP110B_SPEC.json
    and FROZEN_V100D_CP110D_SPEC.json.
  - G5_nc3 is strictly STRONGER via the exact 4-fold C_4 antithetic orbit {NC-3_0, NC-3_90, NC-3_180, NC-3_270}
    of locked seed s_1 PLUS an explicit <= 0.02 pairwise C_4 equivariance falsifier.
  - G7_nc enforces E_grid_iso <= 1.50 AND flute_4_8_excess <= 2.00 on ALL 6 non-null NC arms
    (NC-1, NC-3_0, NC-3_90, NC-3_180, NC-3_270, NC-4).
  - G7_primary retains exact 5-trunk MEDIAN R_ksn_contact in G4 and FS-DT < 10% across all 6 observables
    (logging 5-trunk MEAN R_ksn strictly as a non-gating companion diagnostic only).

IRONCLAD ANTI-MIXING FIREWALL (F1..F5):
  - F1: 100% target-independent near-flat pink-noise microrelief ICs (locked s_1, s_2, s_3 plus exact
        C_4 rotations R^1..R^3(s_1), z0 = 0.0 m, std = 0.75 m, 1,220 FFT modes, R_ring = H_ring = 0.0 m).
        ZERO Elder Creek DEM (obsH_25m) input in IC, solver calls, or scoring.
  - F2: ZERO pointwise elevation RMSE or pixel-matched channel F1 against Elder Creek;
        all rmse_* / f1_* / rmF1_* keys are structurally forbidden.
  - F3: Writes exclusively to dedicated cumulative 27-row, 70-column cp110_flat_strata_benchmark_trend.csv
        (rows 1-16 copied verbatim from certified ATT-110-E d8de7e70..., rows 17-27 appended for ATT-111-C);
        NEVER loads, compares, or appends to cp108_elder_creek_benchmark_trend.csv (41 trials untouched).
  - F4: Mandatory protocol banner stamped on every JSON, Markdown, and PNG header.
  - F5: Elder Creek distribution stats appear strictly as optional one-way real-terrain context
        overlays and NEVER enter any G1..G7 threshold, denominator, or parameter rule.

Exact 11-Arm Offline Suite (ATT-111-C, cumulative trials 17..27 of PROTOCOL_FLAT_STRATA_V3, <= 11 calls, 0 retries):
  Strictly 3 FIX-D (A3) SimConfig knobs change vs ATT-110-D (87/90 fields identical!):
    1. lith_trans_w: 10.0 m -> 25.0 m (resolves stratigraphic contact over ~3 waterfall pixels)
    2. D_hill: 0.032 -> 0.040 m^2/yr (cliff_D_gamma = 0.25 unchanged -> D_hard = 0.0100 m^2/yr)
    3. n_steps / dt: base 4000 (dt = 250 yr, pcg_cap = 3,840,000); FS-DT 8000 (dt = 125 yr, pcg_cap = 7,680,000)

Modes
-----
readiness-check (default)  Offline. Verifies all 278 unique upstream pinned files (20 groups),
                           unmodified E0_LOCKED ABI + 60 C++17 source checks, exact V1/V2 gate threshold
                           lock + 3-knob FIX-D diff parity vs FROZEN_V100D_CP110D_SPEC.json,
                           exact mech_id=6 / lith_mode=1 (w=25 m) / D=0.040 / C_4 rotation & equivariance
                           math, bit-exact pink-noise ICs & C_4 orbit hashes, R2-ADV-01 flute_4_8_excess &
                           Parseval decomposition, 8,192-state exhaustive 5-branch MECE proof, Firewall
                           F1..F5 AST/schema audit, spec/manifest/guard self-tests, results/ absent,
                           0 privacy hits. NEVER loads any .dylib.
execute                    Real bounded offline run (<= 11 solver calls, 0 retries, per-call cap 600 s,
                           total wall cap 3600 s, results cap 50 MiB, per-PNG cap 3.5 MiB). Requires
                           --require-review-sha256 and --require-manifest-sha256; refuses if results/ exists.

Python 3.9 compatible. Run with: PYTHONDONTWRITEBYTECODE=1 python3 -B <this file> [mode]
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
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

# ----------------------------------------------------------------------------------------
# Paths, governance tokens, banners, and firewall constants
# ----------------------------------------------------------------------------------------
P3 = "inverse-pilot/terrain-fit-overnight/phase3_local_detail"
PKG_REL = P3 + "/v10_1_cp111b_flat_strata_v3_formation"
CP110B_REL = P3 + "/v10_0_cp110b_flat_strata_formation"
CP110D_DESIGN_REL = P3 + "/v10_0_cp110d_flat_strata_v2_design"
CP110D_REL = P3 + "/v10_0_cp110d_flat_strata_v2_formation"
CP111A_DESIGN_REL = P3 + "/v10_1_cp111a_nc3_and_dt_contact_design"
R1_REL = P3 + "/v10_0_cp110a_flat_strata_and_dt_bifurcation_design"
R2_REL = P3 + "/v10_0_cp110a_r2_flat_strata_and_dt_bifurcation_design"

REVIEW_NAME = "V101B_CP111B_INDEPENDENT_READINESS_REVIEW.md"
MANIFEST_NAME = "cp111b_readiness_manifest.json"
SPEC_NAME = "FROZEN_V101B_CP111B_SPEC.json"
DESIGN_NAME = "V101B_CP111B_DESIGN.md"
RUNNER_NAME = "run_v101b_cp111b_flat_strata_v3.py"
TESTS_NAME = "test_v101b_cp111b_readiness.py"
PACKAGE_FILES = [SPEC_NAME, DESIGN_NAME, RUNNER_NAME, TESTS_NAME]

CLEAR_VERDICT_LINE = "VERDICT: CLEAR_V101B_CP111B_READY_FOR_LIMITED_RUN"
HOLD_VERDICT_LINE = "VERDICT: HOLD_V101B_CP111B_READINESS"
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
)

PROTOCOL_ID = "PROTOCOL_FLAT_STRATA_V3"
CHECKPOINT = "CP111"
PREREG_ATTEMPT = "ATT-111-B"
EXEC_ATTEMPT = "ATT-111-C"
REGIME_ID = "FIX_D_A3_RESOLVED_V3"

BANNER = (
    "TARGET-INDEPENDENT SYNTHETIC FORWARD RUN FROM NEAR-FLAT LAYERED STRATA "
    "(PROTOCOL_FLAT_STRATA_V3) \u2014 NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION"
)
R2_FIREWALL_BANNER = (
    "SYNTHETIC TARGET-INDEPENDENT FLAT-STRATA FORMATION EXPERIMENT (V3 / FIX-D) \u2014 "
    "ZERO DEM INPUT \u2014 NOT AN ELDER CREEK RECONSTRUCTION OR POINTWISE RMSE BENCHMARK"
)

LEDGER_CSV_NAME = "cp110_flat_strata_benchmark_trend.csv"
FAILURES_CSV_NAME = "cp111b_failures.csv"
SUMMARY_JSON_NAME = "cp111b_run_summary.json"
SUITE_SUMMARY_PNG_NAME = "cp111b_flat_strata_v3_suite_summary.png"
CUMULATIVE_TREND_PNG_NAME = "cp110_flat_strata_27trial_trend.png"

DENYLIST_SUBSTRINGS = ("sealed", "notch", "case_f", "case-f", "round5", "round_5", "40m")
FORBIDDEN_KEYS = [
    "rmse_cal", "rmse_hold", "rmse_basin", "rmse_vs_obs",
    "f1_cal", "f1_hold", "f1_basin", "f1_vs_obs", "rmF1_50",
]
FORBIDDEN_KEY_RE = re.compile(r"^(rmse_|f1_|rmf1_)", re.IGNORECASE)

# ----------------------------------------------------------------------------------------
# 278 unique upstream pinned files (20 groups; verified byte-for-byte, zero modifications)
# ----------------------------------------------------------------------------------------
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
}

EXPECTED_TOTAL_UPSTREAM_PINS = 278

# Directory file-count integrity checks across all 18 predecessor directories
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
]

# ----------------------------------------------------------------------------------------
# Exact 70-column PROTOCOL_FLAT_STRATA_V1 CSV ledger schema (ZERO rmse_* / f1_* columns!)
# ----------------------------------------------------------------------------------------
FLAT_STRATA_CSV_COLS = [
    "trial_index",
    "attempt",
    "protocol_id",
    "arm_id",
    "arm_role",
    "seed_id",
    "grid_nx",
    "grid_ny",
    "dx_m",
    "duration_yr",
    "dt_yr",
    "n_steps",
    "routing_mode",
    "mfd_p",
    "lith_mode",
    "lith_order",
    "K_base",
    "lith_K_ratio",
    "lith_thick_m",
    "lith_z_mid_m",
    "lith_dip_deg",
    "lith_log_blend",
    "cliff_diff_enable",
    "D_hill_m2_yr",
    "S_crit",
    "omega_crit",
    "A_crit_m2",
    "mech_id",
    "U_mean_m_yr",
    "U_tilt_grad_m_yr_per_km",
    "micro_rms_m",
    "rc",
    "diag_ok",
    "finite_ok",
    "rel_closure_err",
    "pcg_substeps",
    "pcg_cap",
    "pcg_frac",
    "max_H_final_m",
    "n_4nb_gt_Sc_eff",
    "n_4nb_gt_1p25",
    "call_wall_s",
    "relief_max_min_m",
    "relief_p95_p05_m",
    "hypsometric_integral",
    "hard_exposed_frac",
    "soft_exposed_frac",
    "contact_breached_flag",
    "slope_med_hard_xband",
    "slope_med_soft_xband",
    "hard_soft_slope_ratio_xband",
    "slope_p90_all",
    "slope_p99_all",
    "ksn_hard_lip_med",
    "ksn_soft_bg_med",
    "ksn_contact_step_ratio",
    "knickzone_contact_offset_m",
    "Dd_km_per_km2",
    "valley_spacing_2edt_m",
    "hack_h",
    "hack_r2",
    "theta_all",
    "trunk_flow_cos_downtilt",
    "trunk_flow_resultant_R",
    "E_grid_iso",
    "flute_4_8_excess",
    "psd_beta_2d_200_1000",
    "hard_valid_pass",
    "protocol_gates_pass",
    "gate_verdict",
]

FAIL_COLS = [
    "trial_index", "attempt", "arm_id", "arm_role", "seed_id",
    "reason", "rc", "diag_ok", "child_wall_s",
]

# ----------------------------------------------------------------------------------------
# Frozen physics, grid, pink-noise IC & C_4 orbit, 11-arm FIX-D (A3) matrix, V1/V2-locked G1..G7
# ----------------------------------------------------------------------------------------
NX = 200
NY = 200
DX = 25.0
DY = 25.0
INTERIOR_CELLS = (NX - 2) * (NY - 2)  # 39,204
INTERIOR_AREA_KM2 = float(INTERIOR_CELLS) * DX * DY / 1.0e6  # 24.5025 km^2
DURATION_YR = 1000000.0
W_TOT_M = 400.0
U_MEAN_M_YR = W_TOT_M / DURATION_YR            # 4.0e-4 m/yr
U_TILT_GRAD_M_YR_PER_KM = 48.0 / DURATION_YR   # 4.8e-5 m/yr/km (2.748088 deg terminal tilt)
MAX_NEWTON_2D = 12
MAX_CG_2D = 80
CLOSURE_REL_MAX = 1.0e-11
STEEP_SC_EFF_FRAC_MAX = 0.001
STEEP_SC_EFF_CELLS_MAX = 39
MAX_H_FINAL_LT_M = 25.0
CONTACT_ZETA_C_M = -100.0
LITH_TRANS_W_M = 25.0
HARD_MASK_MIN = 0.70
SOFT_MASK_MAX = 0.30
# Identical G3 incised-wall & adjacent-substratum mask bounds to ATT-110-B/D (zero gate weakening)
HARD_INC_ZETA_MAX_M = -20.0
SOFT_ADJ_ZETA_MIN_M = -280.0
XBAND_N_STRIPS = 6
XBAND_STRIP_COLS = 33  # 6 * 33 = 198 interior cols (825 m each)
XBAND_MIN_CELLS_PER_UNIT = 25

PINK_IC_LAMBDA_MIN_M = 250.0
PINK_IC_LAMBDA_MAX_M = 1500.0
PINK_IC_TAPER_M = 100.0
PINK_IC_TARGET_STD_M = 0.75
PINK_IC_EXPECTED_MODES = 1220
PINK_IC_ISO_RANGE = [0.85, 1.15]

# Exact same 3 locked cryptographic PCG64 seeds as ATT-110-B..E (zero seed cherry-picking)
SEED_DEFS = {
    "s_1": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_1",
        "seed_uint32_hex": "0x2243e60b",
        "seed_uint32": 574875147,
        "verified_min_max_m": [-2.8197, 2.7515],
        "verified_initial_relief_m": 5.5712,
        "verified_grad_med": 0.00797,
        "verified_iso_band": 1.0503,
        "verified_sha256": "099d2f5c6e43f37e2b7033ce1a9c8381a9c826247260c80c4434c551ead73863",
    },
    "s_2": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_2",
        "seed_uint32_hex": "0x3fa1c6b1",
        "seed_uint32": 1067566769,
        "verified_min_max_m": [-2.8384, 2.7138],
        "verified_initial_relief_m": 5.5522,
        "verified_grad_med": 0.00846,
        "verified_iso_band": 0.9764,
        "verified_sha256": "b88d989c68f0dfe7a98347d226d89670f61074a349cb6e54a25f5a1efbc2ae45",
    },
    "s_3": {
        "tag": "PROTOCOL_FLAT_STRATA_V1|SEED_3",
        "seed_uint32_hex": "0x3d32cbe3",
        "seed_uint32": 1026739171,
        "verified_min_max_m": [-2.7526, 2.5010],
        "verified_initial_relief_m": 5.2536,
        "verified_grad_med": 0.00797,
        "verified_iso_band": 0.9659,
        "verified_sha256": "413eca076b9054d891a5916084ef16215e3b8f396d1073150f169cef59c44edf",
    },
}

# Exact 4-fold C_4 antithetic rotation orbit of locked s_1: R^1(Z) = np.ascontiguousarray(Z[::-1, :].T) (90 deg CCW)
C4_ORBIT_DEFS = {
    "s_1": {"base_seed": "s_1", "rot_k": 0, "deg_ccw": 0, "verified_sha256": "099d2f5c6e43f37e2b7033ce1a9c8381a9c826247260c80c4434c551ead73863"},
    "s_1_rot90": {"base_seed": "s_1", "rot_k": 1, "deg_ccw": 90, "verified_sha256": "bd591b71535458abc67d26e8b4c8f0cccde01b286c9f47d720be4752912a5552"},
    "s_1_rot180": {"base_seed": "s_1", "rot_k": 2, "deg_ccw": 180, "verified_sha256": "45f1ee7b48b9500785438eae7d582c992ab50023a1a4b30dad471873d25fda66"},
    "s_1_rot270": {"base_seed": "s_1", "rot_k": 3, "deg_ccw": 270, "verified_sha256": "c9019ec7881efe61d4f54a30d92c2c9ce2ca70bb21aa42a6804d2f08e9610ae3"},
}
NC3_C4_ARM_IDS = ["NC-3_0", "NC-3_90", "NC-3_180", "NC-3_270"]
C4_EQUIVARIANCE_MAX_ERR = 0.02

# Exact 90-field FIX-D (A3) baseline SimConfig (FS-P1): strictly 3 knobs changed vs ATT-110-D (87/90 identical!)
BASE_FIXD_SIM_CONFIG = {
    "nx": 200,
    "ny": 200,
    "dx": 25.0,
    "dy": 25.0,
    "n_steps": 4000,
    "duration_yr": 1000000.0,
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
    "K_r": 1.2e-05,
    "K_s": 3.6e-05,
    "m_exp": 0.5,
    "V_settle": 0.5,
    "H_star": 0.5,
    "phi": 0.3,
    "F_f": 0.2,
    "A_crit": 0.0,
    "space_gs_iters": 6,
    "D_hill": 0.04,
    "S_crit": 1.25,
    "alpha_crit": 0.92,
    "diff_2d_iso": 1,
    "mech_id": 6,
    "uniform_U": 0.0,
    "facing": 1.0,
    "W_tot": 400.0,
    "x0_m": -2500.0,
    "strike_deg": 0.0,
    "kappa_f": 0.0,
    "dip_deg": 80.0,
    "hinge_w": 60.0,
    "f_hw": 0.0,
    "g_y": 0.0,
    "c_y": 0.0,
    "u_fw": 0.0,
    "g_fw": 0.0,
    "lambda_flex": 1000000000.0,
    "a_roll": 0.0,
    "L_roll": 200.0,
    "a_grab": 0.0,
    "w_grab": 100.0,
    "n_inflows": 0,
    "inflow_edge": [0, 0],
    "inflow_pos": [0.0, 0.0],
    "inflow_sigma": [0.0, 0.0],
    "inflow_A_ext": [0.0, 0.0],
    "inflow_beta_sed": [0.0, 0.0],
    "inflow_d_apex": [0.0, 0.0],
    "record_stride": 0,
    "lith_mode": 1,
    "lith_K_ratio": 0.15,
    "lith_z_mid": 50.0,
    "lith_thick": 300.0,
    "lith_dip_deg": 0.0,
    "lith_strike_deg": 0.0,
    "lith_kappa": 0.0,
    "lith_plunge_y": 0.0,
    "lith_trans_w": 25.0,
    "lith_x0_m": 2500.0,
    "lith2_z_offset": -200.0,
    "lith2_thick": 40.0,
    "lith2_K_ratio": 1.0,
    "range_width_m": 10000.0,
    "range_east_w": 80.0,
    "range_asym": 0.6,
    "inflow_p_fan": [3.0, 3.0],
    "range_east_dstrike_deg": 0.0,
    "sy_hw": 0.0,
    "inflow_front_strike_deg": 0.0,
    "mfd_p_chan": 12.0,
    "A_trans": 50000.0,
    "omega_crit": 0.0,
    "lith_log_blend": 1,
    "cliff_diff_enable": 1,
    "S_cliff": 1.55,
    "cliff_D_gamma": 0.25,
    "joint_amp": 0.0,
    "joint_angle_deg": 0.0,
    "joint_lambda_m": 220.0,
    "joint_seed": 101,
    "micro_rough_m": 0.0,
    "inflow_L_inf_m": 0.0,
    "range_convex_shoulder": 0,
}

FIXD_3KNOB_DIFFS_VS_ATT110D = [
    {"knob_num": 1, "fields": ["lith_trans_w"], "fixc": "10.0 m (0-1 cell sub-grid contact shock)", "fixd": "25.0 m (73.6 m 5-95% span ~ 3 waterfall pixels; all 11 arms)", "role": "Eliminates sub-grid waterfall phase jumps on 25 m grid; lifts R_ksn (~2.0) and halves per-trunk dt jumps (13.6% -> 6.6%)."},
    {"knob_num": 2, "fields": ["D_hill"], "fixc": "0.032 m^2/yr (D_hard = 0.0080 m^2/yr)", "fixd": "0.040 m^2/yr (cliff_D_gamma = 0.25 unchanged -> D_hard = 0.0100 m^2/yr; all 11 arms)", "role": "Selectively rounds NC-3 steep soft 1-cell N-S gorge walls (E_grid_iso: 1.5165 -> ~1.22-1.35 << 1.50) while lifting G3 R_slope (~1.66-1.72)."},
    {"knob_num": 3, "fields": ["n_steps"], "fixc": "Base 2000 (dt = 500 yr, cap 1.92M); FS-DT 4000 (dt = 250 yr, cap 3.84M)", "fixd": "Base 4000 (dt = 250 yr, cap 3.84M); FS-DT 8000 (dt = 125 yr, cap 7.68M)", "role": "Halves A_imp,max (2.52 -> 1.26) & H sawtooth (max_H ~ 5-8 m << 25 m); locks 3-seed FS-DT R_ksn drift at 0.4%-3.7% << 10%."},
]

ARMS = [
    {
        "arm_num": 1,
        "trial_index": 17,
        "arm_id": "FS-P1",
        "arm_role": "PRIMARY_STRATA",
        "seed_id": "s_1",
        "c4_rot_k": None,
        "lith_order": "HARD_OVER_SOFT",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 3840000,
        "pcg_warn_half_cap": 1920000,
        "diff_keys_vs_FS_P1": [],
        "overrides": {},
        "U_mean_m_yr": U_MEAN_M_YR,
        "U_tilt_grad_m_yr_per_km": U_TILT_GRAD_M_YR_PER_KM,
        "solver_calls": 1,
        "purpose": "Primary FIX-D (A3) tilted hard-over-soft plateau (w=25 m, D_hill=0.040, dt=250 yr, n=4000); paired seed s_1 vs NC-1..NC-4 and FS-DT.",
    },
    {
        "arm_num": 2,
        "trial_index": 18,
        "arm_id": "FS-P2",
        "arm_role": "SEED_REPLICATE",
        "seed_id": "s_2",
        "c4_rot_k": None,
        "lith_order": "HARD_OVER_SOFT",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 3840000,
        "pcg_warn_half_cap": 1920000,
        "diff_keys_vs_FS_P1": [],
        "overrides": {},
        "U_mean_m_yr": U_MEAN_M_YR,
        "U_tilt_grad_m_yr_per_km": U_TILT_GRAD_M_YR_PER_KM,
        "solver_calls": 1,
        "purpose": "Independent locked pink-noise seed s_2 for multi-seed macroscopic invariance (CV < 10%).",
    },
    {
        "arm_num": 3,
        "trial_index": 19,
        "arm_id": "FS-P3",
        "arm_role": "SEED_REPLICATE",
        "seed_id": "s_3",
        "c4_rot_k": None,
        "lith_order": "HARD_OVER_SOFT",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 3840000,
        "pcg_warn_half_cap": 1920000,
        "diff_keys_vs_FS_P1": [],
        "overrides": {},
        "U_mean_m_yr": U_MEAN_M_YR,
        "U_tilt_grad_m_yr_per_km": U_TILT_GRAD_M_YR_PER_KM,
        "solver_calls": 1,
        "purpose": "Independent locked pink-noise seed s_3 for multi-seed macroscopic invariance (CV < 10%).",
    },
    {
        "arm_num": 4,
        "trial_index": 20,
        "arm_id": "NC-1",
        "arm_role": "NC1_UNIFORM_NULL",
        "seed_id": "s_1",
        "c4_rot_k": None,
        "lith_order": "UNIFORM",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 3840000,
        "pcg_warn_half_cap": 1920000,
        "diff_keys_vs_FS_P1": ["lith_K_ratio", "lith_mode"],
        "overrides": {"lith_mode": 0, "lith_K_ratio": 1.0},
        "U_mean_m_yr": U_MEAN_M_YR,
        "U_tilt_grad_m_yr_per_km": U_TILT_GRAD_M_YR_PER_KM,
        "solver_calls": 1,
        "purpose": "Uniform-erodibility negative control (s_1, FIX-D D_hill=0.040, dt=250 yr, lith_mode=0 -> hard_frac=0 identically so cliff_diff is inactive); tests G3_nc1 & G4_nc1.",
    },
    {
        "arm_num": 5,
        "trial_index": 21,
        "arm_id": "NC-2",
        "arm_role": "NC2_ZERO_UPLIFT",
        "seed_id": "s_1",
        "c4_rot_k": None,
        "lith_order": "HARD_OVER_SOFT",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 3840000,
        "pcg_warn_half_cap": 1920000,
        "diff_keys_vs_FS_P1": ["W_tot", "mech_id", "range_asym"],
        "overrides": {"mech_id": 0, "W_tot": 0.0, "range_asym": 0.0},
        "U_mean_m_yr": 0.0,
        "U_tilt_grad_m_yr_per_km": 0.0,
        "solver_calls": 1,
        "purpose": "Zero-uplift negative control (s_1, FIX-D caprock & D_hill=0.040, dt=250 yr); falsifies spurious relief growth or boundary leakage.",
    },
    {
        "arm_num": 6,
        "trial_index": 22,
        "arm_id": "NC-3_0",
        "arm_role": "NC3_NO_TILT_C4_0",
        "seed_id": "s_1",
        "c4_rot_k": 0,
        "lith_order": "HARD_OVER_SOFT",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 3840000,
        "pcg_warn_half_cap": 1920000,
        "diff_keys_vs_FS_P1": ["range_asym"],
        "overrides": {"range_asym": 0.0},
        "U_mean_m_yr": U_MEAN_M_YR,
        "U_tilt_grad_m_yr_per_km": 0.0,
        "solver_calls": 1,
        "purpose": "Zero-tilt C_4 orbit arm k=0 (R^0(s_1), 0 deg CCW, exact mean W=400.0 m); tests G5_nc3 antithetic symmetry, <=0.02 C_4 equivariance, and G7_nc E_grid_iso <= 1.50.",
    },
    {
        "arm_num": 7,
        "trial_index": 23,
        "arm_id": "NC-3_90",
        "arm_role": "NC3_NO_TILT_C4_90",
        "seed_id": "s_1_rot90",
        "c4_rot_k": 1,
        "lith_order": "HARD_OVER_SOFT",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 3840000,
        "pcg_warn_half_cap": 1920000,
        "diff_keys_vs_FS_P1": ["range_asym"],
        "overrides": {"range_asym": 0.0},
        "U_mean_m_yr": U_MEAN_M_YR,
        "U_tilt_grad_m_yr_per_km": 0.0,
        "solver_calls": 1,
        "purpose": "Zero-tilt C_4 orbit arm k=1 (R^1(s_1) = Z[::-1,:].T, 90 deg CCW); exact antithetic partner + C_4 equivariance & G7_nc check.",
    },
    {
        "arm_num": 8,
        "trial_index": 24,
        "arm_id": "NC-3_180",
        "arm_role": "NC3_NO_TILT_C4_180",
        "seed_id": "s_1_rot180",
        "c4_rot_k": 2,
        "lith_order": "HARD_OVER_SOFT",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 3840000,
        "pcg_warn_half_cap": 1920000,
        "diff_keys_vs_FS_P1": ["range_asym"],
        "overrides": {"range_asym": 0.0},
        "U_mean_m_yr": U_MEAN_M_YR,
        "U_tilt_grad_m_yr_per_km": 0.0,
        "solver_calls": 1,
        "purpose": "Zero-tilt C_4 orbit arm k=2 (R^2(s_1), 180 deg); exact antithetic partner + C_4 equivariance & G7_nc check.",
    },
    {
        "arm_num": 9,
        "trial_index": 25,
        "arm_id": "NC-3_270",
        "arm_role": "NC3_NO_TILT_C4_270",
        "seed_id": "s_1_rot270",
        "c4_rot_k": 3,
        "lith_order": "HARD_OVER_SOFT",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 3840000,
        "pcg_warn_half_cap": 1920000,
        "diff_keys_vs_FS_P1": ["range_asym"],
        "overrides": {"range_asym": 0.0},
        "U_mean_m_yr": U_MEAN_M_YR,
        "U_tilt_grad_m_yr_per_km": 0.0,
        "solver_calls": 1,
        "purpose": "Zero-tilt C_4 orbit arm k=3 (R^3(s_1), 270 deg CCW); exact antithetic partner + C_4 equivariance & G7_nc check.",
    },
    {
        "arm_num": 10,
        "trial_index": 26,
        "arm_id": "NC-4",
        "arm_role": "NC4_INVERTED_STRATA",
        "seed_id": "s_1",
        "c4_rot_k": None,
        "lith_order": "SOFT_OVER_HARD",
        "dt_yr": 250.0,
        "n_steps": 4000,
        "pcg_iter_cap": 3840000,
        "pcg_warn_half_cap": 1920000,
        "diff_keys_vs_FS_P1": ["lith_thick", "lith_z_mid"],
        "overrides": {"lith_z_mid": -550.0, "lith_thick": 900.0},
        "U_mean_m_yr": U_MEAN_M_YR,
        "U_tilt_grad_m_yr_per_km": U_TILT_GRAD_M_YR_PER_KM,
        "solver_calls": 1,
        "purpose": "Opposite stratigraphic polarity control (Forte et al., 2016): 100 m soft overburden over [-1000, -100] m resistant basement (r_K=0.15, w=25 m, dt=250 yr).",
    },
    {
        "arm_num": 11,
        "trial_index": 27,
        "arm_id": "FS-DT",
        "arm_role": "DT_SENSITIVITY",
        "seed_id": "s_1",
        "c4_rot_k": None,
        "lith_order": "HARD_OVER_SOFT",
        "dt_yr": 125.0,
        "n_steps": 8000,
        "pcg_iter_cap": 7680000,
        "pcg_warn_half_cap": 3840000,
        "diff_keys_vs_FS_P1": ["n_steps"],
        "overrides": {"n_steps": 8000},
        "U_mean_m_yr": U_MEAN_M_YR,
        "U_tilt_grad_m_yr_per_km": U_TILT_GRAD_M_YR_PER_KM,
        "solver_calls": 1,
        "purpose": "Paired 2x timestep refinement check (dt = 125 yr, n_steps = 8000, pcg_cap = 7,680,000) verifying < 10% macroscopic invariance across all 6 observables.",
    },
]

# Exact 5-branch MECE Verdict Table (100% bijective to FROZEN_V100B & FROZEN_V100D across all 8,192 states)
MECE_BRANCHES = {
    "ABORT_NUMERICAL_INVALIDITY": {
        "scientific_verdict": "ABORTED_INVALID",
        "condition": "not G1",
        "equivalent_v1_branch_id": "ABORT_NUMERICAL_INVALIDITY",
        "next_action": "Hard-abort scientific claims; audit solver conservation/PCG/slope stability or max_H sawtooth offline before re-preregistering.",
    },
    "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION": {
        "scientific_verdict": "FALSIFIED",
        "condition": "G1 and (not all_NC_subgates_pass)",
        "equivalent_v1_branch_id": "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION",
        "next_action": "Reject primary claims; isolate exact failing NC (NC-3 C_4 equivariance > 0.02, NC-3 E_grid_iso > 1.50, NC-1, NC-2, or NC-4) before any rerun.",
    },
    "FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL": {
        "scientific_verdict": "FALSIFIED",
        "condition": "G1 and all_NC_subgates_pass and (not all_G2_to_G6_primary_pass)",
        "equivalent_v1_branch_id": "FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL",
        "next_action": "Diagnose 2D deviation vs FIX-D (A3) mirror on unmodified E0_LOCKED without relaxing any preregistered threshold.",
    },
    "FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY": {
        "scientific_verdict": "FALSIFIED",
        "condition": "G1 and all_NC_subgates_pass and all_G2_to_G6_primary_pass and (not G7_primary_pass)",
        "equivalent_v1_branch_id": "FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY",
        "next_action": "Diagnose residual FS-DT/CV/hygiene drift; only trigger Owner PERM_4 (e.g., Strang splitting) or dx=12.5 m refinement if irreducible on unmodified E0_LOCKED.",
    },
    "SUPPORTED_FLAT_STRATA_V3": {
        "scientific_verdict": "SUPPORTED",
        "condition": "G1 and all_NC_subgates_pass and all_G2_to_G6_primary_pass and G7_primary_pass",
        "equivalent_v1_branch_id": "SUPPORTED_FLAT_STRATA_V1",
        "next_action": "Certify PROTOCOL_FLAT_STRATA_V3 (FIX-D / A3) on unmodified E0_LOCKED; clear path for Owner PERM_1..PERM_3 real flat-strata watershed validation (#2 U3a Upper Twin Creek OH USGS 03237280 / #1 U3b Noland Creek NC USGS 03513500).",
    },
}

# One-way real-terrain distribution context (STRICTLY CONTEXT ONLY; NEVER a fitting target or gate!)
ELDER_CREEK_ONE_WAY_CONTEXT = {
    "role": "ONE_WAY_REAL_TERRAIN_CONTEXT_ONLY__NEVER_FITTING_TARGET_OR_PASS_FAIL_GATE",
    "geology_note": "Elder Creek (USGS 11475560) is steeply dipping Franciscan Complex Yager Terrane turbidites, NOT flat sedimentary strata.",
    "hypsometric_curve_a_over_A": [0.0, 0.10, 0.25, 0.50, 0.75, 0.90, 1.0],
    "hypsometric_curve_h_over_H": [1.0, 0.802, 0.667, 0.499, 0.318, 0.178, 0.0],
    "hypsometric_integral": 0.493,
    "relief_max_min_m": 864.16,
    "Dd_obs_km_per_km2": 2.0065,
    "hack_h_A_ge_0p10": 0.5195,
    "E_grid_iso": 0.917386,
}

# Exact G1..G7 thresholds: 100% IDENTICAL to FROZEN_V100B_CP110B_SPEC.json & FROZEN_V100D_CP110D_SPEC.json (ZERO weakening!)
GATE_THRESHOLDS = {
    "G1": {
        "diag_ok": 1,
        "finite_pct": 100.0,
        "max_abs_perimeter_ring_err_m": 0.0,
        "rel_closure_err_max": CLOSURE_REL_MAX,
        "pcg_substeps_strict_lt_cap": True,
        "pcg_warn_frac": 0.5,
        "interior_4nb_gt_Sc_eff_frac_max": STEEP_SC_EFF_FRAC_MAX,
        "interior_4nb_gt_Sc_eff_cells_max": STEEP_SC_EFF_CELLS_MAX,
        "max_H_final_lt_m": MAX_H_FINAL_LT_M,
    },
    "G2": {
        "primary_relief_max_min_min_m": 200.0,
        "primary_hard_exposed_frac_range": [0.15, 0.85],
        "primary_soft_exposed_frac_range": [0.15, 0.85],
        "nc2_relief_strictly_lt_initial": True,
        "nc2_relief_max_min_max_m": 5.0,
        "nc2_mean_rock_eroded_max_m": 1.0,
    },
    "G3": {
        "primary_R_slope_xband_min": 1.25,
        "nc1_R_slope_xband_max": 1.10,
        "nc1_ideal_symmetric_reference_band": [0.90, 1.10],
        "primary_minus_nc1_R_slope_xband_min": 0.20,
    },
    "G4": {
        "primary_min_qualifying_trunks": 1,
        "primary_R_ksn_contact_min": 1.50,
        "primary_median_knick_offset_max_m": 150.0,
        "nc1_R_ksn_contact_range": [0.85, 1.15],
        "lip_window_m": [0.0, 150.0],
        "off_apron_soft_window_m": [-450.0, -150.0],
        "companion_offlip_window_m": [100.0, 350.0],
    },
    "G5": {
        "primary_mu_tilt_min": 0.20,
        "primary_f_exit_W_min": 0.35,
        "nc3_abs_mu_tilt_max": 0.10,
        "nc3_f_exit_W_range": [0.18, 0.32],
    },
    "G6": {
        "primary_ridge_minus_channel_hard_frac_min": 0.25,
        "primary_HI_minus_NC1_HI_min": 0.05,
        "nc4_ridge_minus_channel_hard_frac_max": -0.25,
        "nc4_R_ksn_up_dn_max_if_crossings_ge_1": 0.80,
        "nc4_hard_frac_ch_minus_p1_min_if_crossings_eq_0": 0.30,
        "nc4_ksn_lower_over_p1_soft_min_if_crossings_eq_0": 1.50,
    },
    "G7": {
        "primary_E_grid_iso_max": 1.50,
        "primary_flute_4_8_excess_max": 2.00,
        "primary_Dd_range_km_per_km2": [0.8, 3.5],
        "primary_hack_h_range": [0.45, 0.65],
        "multiseed_CV_max_frac": 0.10,
        "multiseed_CV_observables": [
            "relief_max_min_m",
            "Dd_km_per_km2",
            "hypsometric_integral",
            "hard_soft_slope_ratio_xband",
            "ksn_contact_step_ratio",
        ],
        "FS_DT_max_rel_drift_frac": 0.10,
        "FS_DT_drift_observables": [
            "relief_max_min_m",
            "Dd_km_per_km2",
            "hypsometric_integral",
            "hard_soft_slope_ratio_xband",
            "ksn_contact_step_ratio",
            "trunk_flow_cos_downtilt",
        ],
        "nc_E_grid_iso_max": 1.50,
        "nc_flute_4_8_excess_max": 2.00,
    },
}

C4_NC3_STRICTER_CONTROL = {
    "orbit_arm_ids": NC3_C4_ARM_IDS,
    "base_seed": "s_1",
    "rotation_operator": "R^1(Z) = np.ascontiguousarray(Z[::-1, :].T)  # 90 deg CCW Cartesian: (x',y')=(L-y,x)",
    "edge_cycle_under_R1": "W -> S -> E -> N -> W",
    "mu_xy_transform_under_R1": "(mu_x, mu_y) -> (-mu_y, +mu_x) where mu_x = mean(-vx), mu_y = mean(-vy)",
    "locked_orbit_mean_abs_mu_tilt_max": 0.10,
    "locked_orbit_mean_f_exit_W_range": [0.18, 0.32],
    "stricter_c4_max_pairwise_f_exit_err": C4_EQUIVARIANCE_MAX_ERR,
    "stricter_c4_max_pairwise_mu_xy_err": C4_EQUIVARIANCE_MAX_ERR,
    "g7_nc_enforced_on_all_4_c4_arms_individually": True,
    "orbit_ic_hashes": C4_ORBIT_DEFS,
}

CAPS = {
    "max_solver_calls": 11,
    "retries": 0,
    "per_call_wall_s": 600.0,
    "total_wall_s": 3600.0,
    "results_storage_bytes": 52428800,  # 50 MiB
    "png_bytes_each": 3670016,          # 3.5 MiB
}


def build_arm_cfg(arm):
    """Build exact 90-field SimConfig dict for one ATT-111-C FIX-D (A3) arm."""
    v = {}
    for k, val in BASE_FIXD_SIM_CONFIG.items():
        v[k] = list(val) if isinstance(val, list) else val
    for k, val in arm["overrides"].items():
        v[k] = list(val) if isinstance(val, list) else val
    return v


FROZEN = {
    "schema": "v10.1b-cp111b-frozen-spec-v1",
    "checkpoint": CHECKPOINT,
    "attempt": PREREG_ATTEMPT,
    "execution_attempt_label": EXEC_ATTEMPT,
    "protocol_id": PROTOCOL_ID,
    "hypothesis_name": "H_FLAT_STRATA_FORMATION_V3",
    "regime_id": REGIME_ID,
    "banner": BANNER,
    "upstream_scientific_anchors": {
        "att110b_spec_json": CP110B_REL + "/FROZEN_V100B_CP110B_SPEC.json",
        "att110b_spec_sha256": UPSTREAM_PIN_GROUPS["cp110bc_pins"]["att110b_spec"]["sha256"],
        "att110d_spec_json": CP110D_REL + "/FROZEN_V100D_CP110D_SPEC.json",
        "att110d_spec_sha256": UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110d_spec"]["sha256"],
        "att110d_readiness_review_md": CP110D_REL + "/V100D_CP110D_INDEPENDENT_READINESS_REVIEW.md",
        "att110d_readiness_review_sha256": UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110d_readiness_review"]["sha256"],
        "att110e_outcome_audit_md": CP110D_REL + "/V100D_CP110E_OUTCOME_INDEPENDENT_AUDIT.md",
        "att110e_outcome_audit_sha256": UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110e_outcome_audit"]["sha256"],
        "att110e_outcome_audit_verdict": "CERTIFIED_V100D_CP110E_OUTCOME",
        "att110e_trend_csv": CP110D_REL + "/results/cp110_flat_strata_benchmark_trend.csv",
        "att110e_trend_csv_sha256": UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110e_trend_csv"]["sha256"],
        "cp111a_design_memo_md": CP111A_DESIGN_REL + "/CP111A_DESIGN_AND_PHYSICS_MEMO.md",
        "cp111a_design_memo_sha256": UPSTREAM_PIN_GROUPS["cp111a_design_pins"]["cp111a_design_and_physics_memo"]["sha256"],
    },
    "fixd_3knob_diff_vs_att110d": FIXD_3KNOB_DIFFS_VS_ATT110D,
    "c4_nc3_antithetic_control": C4_NC3_STRICTER_CONTROL,
    "engine_binary": {
        "relpath": UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_dylib"]["path"],
        "sha256": UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_dylib"]["sha256"],
        "source_cpp_relpath": UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"],
        "source_cpp_sha256": UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["sha256"],
        "unmodified_e0_locked": True,
        "new_cpp_build_required": False,
    },
    "grid": {
        "nx": NX,
        "ny": NY,
        "dx_m": DX,
        "dy_m": DY,
        "domain_km": [NX * DX / 1000.0, NY * DY / 1000.0],
        "interior_cells": INTERIOR_CELLS,
        "interior_area_km2": INTERIOR_AREA_KM2,
        "coordinate_convention": "idx = j * nx + i; axis 0 = row j (y: S=0 -> N=199), axis 1 = col i (x: W=0 -> E=199); downtilt West = (-1, 0) Cartesian = (drow=0, dcol=-1) NumPy",
    },
    "pink_noise_ic": {
        "z0_m": 0.0,
        "bandpass_lambda_m": [PINK_IC_LAMBDA_MIN_M, PINK_IC_LAMBDA_MAX_M],
        "active_fft_modes": PINK_IC_EXPECTED_MODES,
        "cosine_taper_width_m": PINK_IC_TAPER_M,
        "interior_mean_m": 0.0,
        "interior_std_m": PINK_IC_TARGET_STD_M,
        "perimeter_ring_R_m": 0.0,
        "perimeter_ring_H_m": 0.0,
        "iso_band_required_range": PINK_IC_ISO_RANGE,
        "bit_identical_to_att110b_to_e": True,
        "seeds": SEED_DEFS,
        "c4_orbit_of_s1": C4_ORBIT_DEFS,
    },
    "protocol_firewall": {
        "protocol_id": PROTOCOL_ID,
        "strictly_separate_from": "PROTOCOL_IC400_ELDER_CREEK",
        "banner": BANNER,
        "r2_protocol_banner": R2_FIREWALL_BANNER,
        "dedicated_csv_filename": LEDGER_CSV_NAME,
        "dedicated_csv_column_count": len(FLAT_STRATA_CSV_COLS),
        "dedicated_csv_columns": FLAT_STRATA_CSV_COLS,
        "cumulative_csv_rows_expected": 27,
        "cumulative_csv_att110ce_verbatim_rows": "1..16",
        "cumulative_csv_att111c_appended_rows": "17..27",
        "forbidden_keys": FORBIDDEN_KEYS,
        "elder_creek_trials_untouched": 41,
        "elder_creek_csv_never_loaded_or_appended": True,
        "elder_creek_dem_never_loaded": True,
        "elder_creek_one_way_context": ELDER_CREEK_ONE_WAY_CONTEXT,
    },
    "v3_enhancements_and_companions": {
        "R2-ADV-01": "flute_4_8_excess strictly uses ln(mean(P_2D)) vs mean(ln k) over 12 equal log-k bins in off-axis lambda in [200, 1000] m.",
        "R2-ADV-02": "Logs BOTH primary G4 caprock-lip [0..+150 m] vs off-apron [-450..-150 m] AND companion off-lip [+100..+350 m] R_ksn_contact.",
        "R2-ADV-03": "Logs primary G3_nc1 alongside ridge-trimmed NC-1 & NC-3 C_4 slope companions; separates geometric Delta_hf_rc from dynamic HI/k_sn polarity in G6.",
        "R2-ADV-04": "Every numerical table in V101B_CP111B_DESIGN.md is programmatically generated from FROZEN_V101B_CP111B_SPEC.json with automated cell-by-cell parity unit tests.",
        "V2-DIAG-01": "Per-arm gorge_alluvium_diagnostics & Parseval cardinal (0/90 deg) vs diagonal (45/135 deg) band energies logged in cp111b_run_summary.json.",
        "V3-C4-01": "4-fold C_4 antithetic NC-3 orbit {NC-3_0, NC-3_90, NC-3_180, NC-3_270} eliminates IC capture noise, enforces <= 0.02 pairwise C_4 equivariance falsifier, logs C4_pointwise_eta_rms_m, and enforces G7_nc on all 4 arms individually.",
        "V3-COMP-01": "Logs 5-trunk MEAN R_ksn_contact & FS-DT 5-trunk MEAN drift strictly as non-gating companion diagnostics (G4/G7 retain exact 5-trunk MEDIAN).",
        "V3-PLOT-01": "13 crisp PNGs (<= 3.5 MiB each, F4 banner): 11 arm 6-panel plates with clean Panel 4 top-headroom legend, 1 11-arm V3 suite summary PNG, and 1 phone-readable 2x3 portrait 27-trial cumulative line chart (cp110_flat_strata_27trial_trend.png).",
    },
    "arms": [
        {
            "arm_num": a["arm_num"],
            "trial_index": a["trial_index"],
            "arm_id": a["arm_id"],
            "arm_role": a["arm_role"],
            "seed_id": a["seed_id"],
            "c4_rot_k": a["c4_rot_k"],
            "lith_order": a["lith_order"],
            "dt_yr": a["dt_yr"],
            "n_steps": a["n_steps"],
            "pcg_iter_cap": a["pcg_iter_cap"],
            "pcg_warn_half_cap": a["pcg_warn_half_cap"],
            "diff_keys_vs_FS_P1": a["diff_keys_vs_FS_P1"],
            "U_mean_m_yr": a["U_mean_m_yr"],
            "U_tilt_grad_m_yr_per_km": a["U_tilt_grad_m_yr_per_km"],
            "solver_calls": a["solver_calls"],
            "purpose": a["purpose"],
            "sim_config": build_arm_cfg(a),
        }
        for a in ARMS
    ],
    "gate_thresholds": GATE_THRESHOLDS,
    "mece_verdict_branches": MECE_BRANCHES,
    "caps": CAPS,
    "claim_limits": [
        "TARGET-INDEPENDENT SYNTHETIC FORWARD RUN FROM NEAR-FLAT LAYERED STRATA (PROTOCOL_FLAT_STRATA_V3) \u2014 NOT A REAL-SITE FIT OR HISTORICAL RECONSTRUCTION.",
        "Zero Elder Creek DEM input, zero pointwise RMSE/F1 comparison, and zero rows appended to cp108_elder_creek_benchmark_trend.csv (all 41 Elder Creek trials untouched).",
        "Unmodified E0_LOCKED (8196430a...) and space_lem.cpp (1239dfd5...); zero C++ edits, zero rebuilds, zero network calls.",
        "Zero gate weakening & zero seed cherry-picking: all 13/13 G1..G7 thresholds are 100% locked to V1/V2 (FROZEN_V100B & FROZEN_V100D), locked seeds s_1..s_3 are untouched, and G5_nc3 adds a strictly stronger <= 0.02 C_4 equivariance falsifier.",
        "Offline ATT-111-B/C evaluates flat-strata differential-erosion mechanics under FIX-D (A3), negative controls NC-1, NC-2, NC-3 C_4 orbit, NC-4, 3-seed CV, and paired dt=250->125 yr invariance ONLY; real-world field validation remains strictly gated behind Owner PERM_1..PERM_3.",
        "Macroscopic and distribution-level convergence only (no ill-posed pointwise dt-Cauchy gates on stochastic flat-IC branching PDEs).",
        "No formation-age, uplift-history, geological-history, causal-history, or site-specific historical-reconstruction claims.",
    ],
}

# ----------------------------------------------------------------------------------------
# Generic helpers, strict JSON, privacy scanner, and 278-pin verifier
# ----------------------------------------------------------------------------------------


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
    """Verify all 278 unique upstream pinned files across 20 groups byte-for-byte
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


# ----------------------------------------------------------------------------------------
# Config validation, analytical mech_id=6 / lith_mode=1 mirrors, and pink-noise IC generator
# ----------------------------------------------------------------------------------------


def validate_arm_cfg_against_cpp(v, arm):
    """Validate every 90-field arm SimConfig against unmodified space_lem.cpp & FIX-D (A3) freeze."""
    issues = []
    if set(v.keys()) != set(f[0] for f in SIMCONFIG_FIELDS):
        issues.append("field set does not match 90-field SimConfig")
    if v["nx"] != NX or v["ny"] != NY or v["dx"] != DX or v["dy"] != DY:
        issues.append("grid dimensions must be 200x200 at dx=dy=25.0 m")
    if abs(v["duration_yr"] - DURATION_YR) > 1e-9:
        issues.append("duration_yr must be 1000000.0")
    if v["n_steps"] != int(arm["n_steps"]):
        issues.append("n_steps mismatch vs arm spec")
    dt_calc = v["duration_yr"] / float(v["n_steps"])
    if abs(dt_calc - float(arm["dt_yr"])) > 1e-12:
        issues.append("dt_yr mismatch: %r != %r" % (dt_calc, arm["dt_yr"]))
    if v["outlet_mask"] != 15 or v["bc_mode"] != 0:
        issues.append("outlet_mask must be 15 and bc_mode must be 0")
    if v["routing_mode"] != 2 or abs(v["mfd_p"] - 2.0) > 1e-12:
        issues.append("routing_mode must be 2 and mfd_p must be 2.0")
    if v["z0"] != 0.0 or v["H0"] != 0.0 or v["noise_rms"] != 0.0 or v["micro_rough_m"] != 0.0:
        issues.append("z0, H0, noise_rms, micro_rough_m must all be 0.0 (init_R_override carries IC)")
    if abs(v["K_r"] - 1.2e-5) > 1e-18 or abs(v["K_s"] - 3.6e-5) > 1e-18:
        issues.append("K_r must be 1.2e-5 and K_s must be 3.6e-5 (3.0 x K_base)")
    if abs(v["V_settle"] - 0.5) > 1e-12:
        issues.append("V_settle must be 0.5")
    if abs(v["D_hill"] - 0.04) > 1e-12 or abs(v["S_crit"] - 1.25) > 1e-12 or abs(v["alpha_crit"] - 0.92) > 1e-12:
        issues.append("D_hill/S_crit/alpha_crit must be 0.04/1.25/0.92")
    if v["omega_crit"] != 0.0 or v["A_crit"] != 0.0 or v["space_gs_iters"] != 6:
        issues.append("omega_crit and A_crit must be 0.0 and space_gs_iters must be 6")
    if v["cliff_diff_enable"] != 1 or abs(v["S_cliff"] - 1.55) > 1e-12 or abs(v["cliff_D_gamma"] - 0.25) > 1e-12:
        issues.append("cliff_diff_enable=1, S_cliff=1.55, cliff_D_gamma=0.25 must match FIX-D (A3)")
    if v["lith_log_blend"] != 1 or abs(v["lith_trans_w"] - 25.0) > 1e-12:
        issues.append("lith_log_blend must be 1 and lith_trans_w must be 25.0")
    if v["n_inflows"] != 0 or v["joint_amp"] != 0.0 or v["record_stride"] != 0 or v["inflow_L_inf_m"] != 0.0:
        issues.append("inflows/jointing/snapshots/infiltration must be off")
    diffs = sorted(k for k in BASE_FIXD_SIM_CONFIG if v[k] != BASE_FIXD_SIM_CONFIG[k])
    if diffs != sorted(arm["diff_keys_vs_FS_P1"]):
        issues.append("diff_keys_vs_FS_P1 %r != expected %r" % (diffs, arm["diff_keys_vs_FS_P1"]))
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


def rotate_c4_ccw(Z, k=1):
    """Exact Cartesian 90 deg CCW rotation R^k on (row=y, col=x) arrays:
    R^1(Z) = np.ascontiguousarray(Z[::-1, :].T) maps (x',y')=(L-y, x) and permutes edges W->S->E->N->W."""
    out = np.ascontiguousarray(Z, dtype=np.float64)
    for _ in range(int(k) % 4):
        out = np.ascontiguousarray(out[::-1, :].T, dtype=np.float64)
    return out


def verify_mech6_and_lith1_math():
    """Verify exact FIX-D (A3) mech_id=6 mean-preserving tilt (W_tot=400 m, tilt=2.748 deg),
    lith_mode=1 mirror beds at zeta=-100 m with w=25.0 m (73.6 m 5-95% span), NC-1 cliff_diff inactivity,
    Perron spacing (14.51/18.73 cells >> 8), K_net > 0, dt=250 yr A_imp_max=1.26, and SPACE steady-state k_sn."""
    cfg_p1 = build_arm_cfg(ARMS[0])
    cfg_nc1 = build_arm_cfg(ARMS[3])
    cfg_nc3 = build_arm_cfg(ARMS[5])
    cfg_nc4 = build_arm_cfg(ARMS[9])
    w_tilt = compute_w_cum(cfg_p1, frac=1.0)
    w_unif = compute_w_cum(cfg_nc3, frac=1.0)
    intr = np.zeros((NY, NX), dtype=bool)
    intr[1:-1, 1:-1] = True
    ring = ~intr

    mean_tilt = float(np.mean(w_tilt[intr]))
    mean_unif = float(np.mean(w_unif[intr]))
    abs_mean_diff = abs(mean_tilt - mean_unif)
    w_min_int = float(np.min(w_tilt[intr]))
    w_max_int = float(np.max(w_tilt[intr]))
    dw_row = np.diff(w_tilt[NY // 2, 1:-1])
    step_dw = float(np.mean(dw_row))
    step_dw_dev = float(np.max(np.abs(dw_row - 1.20)))
    tilt_deg = math.degrees(math.atan((w_max_int - w_min_int) / ((NX - 3) * DX)))
    ring_max = float(max(np.max(np.abs(w_tilt[ring])), np.max(np.abs(w_unif[ring]))))
    # Verify exact C_4 invariance of NC-3 uplift field
    w_nc3_c4_err = float(max(np.max(np.abs(w_unif - rotate_c4_ccw(w_unif, k))) for k in (1, 2, 3)))

    # Lithology probes at zeta = {0, -100, -180, -400, -500, -900} m with lith_trans_w = 25.0 m
    z_probes = np.array([[0.0, -100.0, -180.0, -400.0, -500.0, -900.0]], dtype=np.float64)
    zeros_p = np.zeros_like(z_probes)
    l_p1 = compute_lagrangian_lithology(z_probes, zeros_p, cfg_p1)
    l_nc4 = compute_lagrangian_lithology(z_probes, zeros_p, cfg_nc4)
    l_nc1 = compute_lagrangian_lithology(z_probes, zeros_p, cfg_nc1)

    K_soft = float(cfg_p1["K_r"])
    K_hard = K_soft * float(cfg_p1["lith_K_ratio"])
    K_s = float(cfg_p1["K_s"])
    V_set = float(cfg_p1["V_settle"])
    F_f = float(cfg_p1["F_f"])
    phi = float(cfg_p1["phi"])
    D_soft = float(cfg_p1["D_hill"])
    D_hard = D_soft * float(cfg_p1["cliff_D_gamma"])
    perron_soft_m = 2.0 * math.pi * math.sqrt(D_soft / K_soft)
    perron_hard_m = 2.0 * math.pi * math.sqrt(D_hard / K_hard)
    trans_span_5_95_m = 2.0 * LITH_TRANS_W_M * math.atanh(0.90)

    dA = DX * DY
    f_trap_max = (V_set * dA) / (dA + V_set * dA)
    knet_rock_min_factor = 1.0 - f_trap_max * (1.0 - F_f) / (1.0 - phi)
    knet_sed_min_factor = 1.0 - f_trap_max
    A_imp_max_dt250 = (K_s / (1.0 - phi)) * math.sqrt(6.0e6) * 250.0 / DX
    ksn_transport_m = U_MEAN_M_YR * V_set * (1.0 - F_f) / K_s
    ksn_soft_eq_m = U_MEAN_M_YR / K_soft + ksn_transport_m
    ksn_hard_eq_m = U_MEAN_M_YR / K_hard + ksn_transport_m
    ksn_eq_ratio = ksn_hard_eq_m / ksn_soft_eq_m
    transport_share_soft = ksn_transport_m / ksn_soft_eq_m
    t_emerge_W_frac = (100.0 / (w_min_int / DURATION_YR)) / DURATION_YR
    t_emerge_NC3_frac = (100.0 / (W_TOT_M / DURATION_YR)) / DURATION_YR

    ok = bool(
        abs(mean_tilt - 400.0) < 1e-12
        and abs(mean_unif - 400.0) < 1e-12
        and abs_mean_diff <= 1e-12
        and w_nc3_c4_err == 0.0
        and abs(w_min_int - 281.8) < 1e-11
        and abs(w_max_int - 518.2) < 1e-11
        and step_dw_dev < 1e-12
        and abs(tilt_deg - 2.74808826) < 1e-6
        and ring_max == 0.0
        and l_p1["hard_frac"][0, 0] > 0.9996
        and abs(l_p1["hard_frac"][0, 1] - 0.5) < 1e-10
        and l_p1["hard_frac"][0, 3] < 1e-10
        and l_nc4["hard_frac"][0, 0] < 5e-4
        and abs(l_nc4["hard_frac"][0, 1] - 0.5) < 1e-10
        and l_nc4["hard_frac"][0, 3] > 0.999999999
        and float(np.max(np.abs(l_nc1["hard_frac"]))) == 0.0
        and abs(D_soft - 0.04) < 1e-12
        and abs(D_hard - 0.01) < 1e-12
        and perron_soft_m > 360.0
        and perron_hard_m > 460.0
        and abs(trans_span_5_95_m - 73.6111) < 1e-3
        and abs(f_trap_max - (1.0 / 3.0)) < 1e-12
        and knet_rock_min_factor > 0.60
        and knet_sed_min_factor > 0.65
        and abs(ksn_eq_ratio - 6.0) < 1e-12
    )
    return {
        "mean_w_tilted_m": mean_tilt,
        "mean_w_uniform_m": mean_unif,
        "abs_mean_uplift_diff_m": abs_mean_diff,
        "w_nc3_c4_invariance_max_err_m": w_nc3_c4_err,
        "w_min_interior_W_m": w_min_int,
        "w_max_interior_E_m": w_max_int,
        "step_dw_per_cell_m": step_dw,
        "step_dw_max_fp_dev_m": step_dw_dev,
        "terminal_bedding_tilt_deg": tilt_deg,
        "perimeter_ring_max_abs_w_m": ring_max,
        "lith_trans_w_m": LITH_TRANS_W_M,
        "lith_5_95_span_m": trans_span_5_95_m,
        "P1_m1_at_0_m100_m400": [float(l_p1["hard_frac"][0, 0]), float(l_p1["hard_frac"][0, 1]), float(l_p1["hard_frac"][0, 3])],
        "NC4_m1_at_0_m100_m400": [float(l_nc4["hard_frac"][0, 0]), float(l_nc4["hard_frac"][0, 1]), float(l_nc4["hard_frac"][0, 3])],
        "NC1_hard_frac_max_zero_cliff_inactive": float(np.max(np.abs(l_nc1["hard_frac"]))),
        "D_soft_m2_yr": D_soft,
        "D_hard_m2_yr": D_hard,
        "perron_spacing_soft_m": perron_soft_m,
        "perron_spacing_hard_m": perron_hard_m,
        "perron_spacing_soft_cells": perron_soft_m / DX,
        "perron_spacing_hard_cells": perron_hard_m / DX,
        "f_trap_max_at_ridge": f_trap_max,
        "K_net_rock_min_factor": knet_rock_min_factor,
        "K_net_sed_min_factor": knet_sed_min_factor,
        "A_imp_max_dt250_6km2": A_imp_max_dt250,
        "space_ksn_soft_eq_m": ksn_soft_eq_m,
        "space_ksn_hard_eq_m": ksn_hard_eq_m,
        "space_ksn_transport_term_m": ksn_transport_m,
        "space_ksn_soft_transport_share": transport_share_soft,
        "space_ksn_eq_ratio_hard_over_soft": ksn_eq_ratio,
        "t_emerge_W_frac_of_T": t_emerge_W_frac,
        "t_emerge_NC3_frac_of_T": t_emerge_NC3_frac,
        "pass": ok,
    }


def generate_pink_noise_ic(seed_id, nx=NX, ny=NY, dx=DX):
    """Exact deterministic SHA-256-seeded 2D isotropic pink-noise microrelief generator (zero DEM input):
      - PCG64 seeded with uint32(SHA256('PROTOCOL_FLAT_STRATA_V1|SEED_k')[:8])
      - 2D FFT bandpass lambda in [250, 1500] m (1,220 active modes on 200x200), amplitude ~ 1/k
      - Smooth 100 m (4-cell) cosine taper into exact perimeter R_ring = 0.0 m
      - Taper-weighted interior zero-mean + exact interior std = 0.750000000000 m
    Reproduces R2 verified_min_max_m, verified_initial_relief_m, verified_grad_med, and verified_iso_band exactly."""
    if seed_id in C4_ORBIT_DEFS and C4_ORBIT_DEFS[seed_id]["rot_k"] > 0:
        c4d = C4_ORBIT_DEFS[seed_id]
        z_base, m_base = generate_pink_noise_ic(c4d["base_seed"], nx=nx, ny=ny, dx=dx)
        z_rot = rotate_c4_ccw(z_base, c4d["rot_k"])
        intr_r = z_rot[1:-1, 1:-1]
        ring_r = np.zeros((ny, nx), dtype=bool)
        ring_r[0, :] = ring_r[-1, :] = ring_r[:, 0] = ring_r[:, -1] = True
        sha_r = hashlib.sha256(z_rot.tobytes()).hexdigest()
        meta_r = dict(m_base)
        meta_r.update({
            "seed_id": seed_id,
            "base_seed_id": c4d["base_seed"],
            "c4_rot_k": c4d["rot_k"],
            "c4_deg_ccw": c4d["deg_ccw"],
            "sha256": sha_r,
            "mean_int_m": float(np.mean(intr_r)),
            "std_int_m": float(np.std(intr_r)),
            "min_m": float(np.min(intr_r)),
            "max_m": float(np.max(intr_r)),
            "initial_relief_m": float(np.max(intr_r) - np.min(intr_r)),
            "max_abs_ring_m": float(np.max(np.abs(z_rot[ring_r]))),
        })
        return z_rot, meta_r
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

    # Diagnostics on 198x198 interior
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
        "n_modes": n_modes,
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
    """Firewall F1 hard guard: verify R0 matches deterministic pink-noise generator bit-for-bit
    and H0 == 0.0 everywhere (refusing any DEM or external elevation field injection)."""
    R0c = np.ascontiguousarray(R0, dtype=np.float64)
    H0c = np.ascontiguousarray(H0, dtype=np.float64)
    exp_R0, meta = generate_pink_noise_ic(seed_id)
    if R0c.shape != (NY, NX) or H0c.shape != (NY, NX):
        raise GuardError("Firewall F1 violation: IC shape %r != (%d, %d)" % (R0c.shape, NY, NX))
    if not np.array_equal(R0c, exp_R0):
        raise GuardError("Firewall F1 violation: init_R_override does not match deterministic pink-noise IC for %s" % seed_id)
    if not np.all(H0c == 0.0):
        raise GuardError("Firewall F1 violation: init_H_override must be identically zero")
    if meta["max_abs_ring_m"] != 0.0:
        raise GuardError("Firewall F1 violation: perimeter ring must be 0.0 m")
    if not (PINK_IC_ISO_RANGE[0] <= meta["iso_band"] <= PINK_IC_ISO_RANGE[1]):
        raise GuardError("Firewall F1 violation: pink-noise iso_band %.4f outside %r" % (
            meta["iso_band"], PINK_IC_ISO_RANGE))
    return meta


# ----------------------------------------------------------------------------------------
# Spawned-child solver harness (the ONLY place ctypes.CDLL is ever called!)
# ----------------------------------------------------------------------------------------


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
    """Spawn a fresh Python interpreter, run exactly one solver call, enforce hard wall cap."""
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
        return {"timeout": True, "error": "per-call wall cap exceeded", "child_wall_s": wall}
    p.join(30)
    msg["timeout"] = False
    msg["child_wall_s"] = wall
    msg["exitcode"] = p.exitcode
    return msg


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


def extract_trunks_and_contact_ksn(eta, hf_field, topo, lith_order, is_uniform=False, max_trunks=5, H=None, H_star=0.5):
    """Extract top K=5 interior trunks (A >= 0.25 km^2) and evaluate:
      - Primary G4 off-apron R_ksn_contact: lip [0..+150 m] cap M_HARD vs off-apron [-450..-150 m] cap M_SOFT
      - Companion R2-ADV-02 pure-unit off-lip [+100..+350 m] cap M_HARD vs [-450..-150 m] cap M_SOFT
      - Knickzone peak k_sn (A >= 0.10 km^2) distance |Delta x_knick| to contact crossing s_c
      - NC-4 (SOFT_OVER_HARD) reversed crossing R_ksn_up_dn AND zero-dead-zone lower-half trunk k_sn."""
    ny, nx = eta.shape
    recv = topo["recv"]
    L = topo["L"]
    A_m2 = topo["A_m2"]
    N = ny * nx

    # Build donor adjacency list once
    donors = [[] for _ in range(N)]
    rf = recv.ravel().tolist()
    for u, v in enumerate(rf):
        if v >= 0:
            donors[v].append(u)

    # Identify perimeter outlet mask
    is_out = np.zeros((ny, nx), dtype=bool)
    is_out[0, :] = True
    is_out[-1, :] = True
    is_out[:, 0] = True
    is_out[:, -1] = True
    out_flat = is_out.ravel()
    A_flat = A_m2.ravel()
    eta_flat = eta.ravel()
    L_flat = L.ravel()
    hf_flat = hf_field.ravel()
    H_flat = np.asarray(H, dtype=np.float64).ravel() if H is not None else None

    # Find interior mouth cells draining directly to an outlet with A >= 0.25 km^2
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
    inverted = (lith_order == "SOFT_OVER_HARD")

    for rank_idx, (a_mouth, _nr, _nc, u0) in enumerate(mouths):
        # Trace mainstem upstream following max-area donor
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
        hf_arr = hf_flat[nodes_arr]
        # Local D8 slope and k_sn (theta_ref = 0.5)
        ksn_arr = np.zeros(nodes_arr.size, dtype=np.float64)
        S_arr = np.zeros(nodes_arr.size, dtype=np.float64)
        for k_i, u_i in enumerate(nodes):
            v_i = rf[u_i]
            if v_i >= 0 and L_flat[u_i] > 0.0:
                sl = max(0.0, (eta_flat[u_i] - eta_flat[v_i]) / L_flat[u_i])
                S_arr[k_i] = sl
                ksn_arr[k_i] = sl * math.sqrt(A_flat[u_i])

        # Lower-half trunk k_sn over active channel A >= 0.10 km^2 (for NC-4 zero-dead-zone branch)
        ch_idx = np.where(A_arr >= 0.10e6)[0]
        lower_half_ksn = None
        soft_trunk_ksn = None
        if ch_idx.size >= 2:
            s_max_ch = float(s_arr[ch_idx[-1]])
            lo_sel = (A_arr >= 0.10e6) & (s_arr <= 0.5 * s_max_ch)
            if np.any(lo_sel):
                lower_half_ksn = float(np.median(ksn_arr[lo_sel]))
            soft_sel = (A_arr >= 0.10e6) & (hf_arr <= SOFT_MASK_MAX)
            if np.any(soft_sel):
                soft_trunk_ksn = float(np.median(ksn_arr[soft_sel]))

        t_info = {
            "rank": rank_idx + 1,
            "mouth_rc": [int(u0 // nx), int(u0 % nx)],
            "A_mouth_km2": a_mouth / 1.0e6,
            "n_nodes": int(nodes_arr.size),
            "s_max_m": float(s_arr[-1]),
            "lower_half_ksn_med": lower_half_ksn,
            "soft_trunk_ksn_med": soft_trunk_ksn,
            "crossing": None,
            # Keep compact profile arrays in memory for plotting (stripped before JSON dump)
            "_profile": {
                "s_m": s_arr, "eta_m": eta_arr, "ksn_m": ksn_arr,
                "hf": hf_arr, "A_m2": A_arr, "nodes": nodes_arr,
            },
        }
        trunks_all.append(t_info)

        # Detect contact crossing at A >= 0.25 km^2
        if len(qualifying) < max_trunks:
            cross_idx = None
            s_c = None
            A_c = None
            for k_i in range(nodes_arr.size - 1):
                if A_arr[k_i] < 0.25e6 and A_arr[k_i + 1] < 0.25e6:
                    continue
                h0, h1 = float(hf_arr[k_i]), float(hf_arr[k_i + 1])
                if not inverted:
                    crossed = (h0 < 0.50 and h1 >= 0.50)
                else:
                    crossed = (h0 >= 0.50 and h1 < 0.50)
                if crossed and abs(h1 - h0) > 1e-12:
                    frac_c = (0.50 - h0) / (h1 - h0)
                    A_interp = float(A_arr[k_i] + frac_c * (A_arr[k_i + 1] - A_arr[k_i]))
                    if A_interp >= 0.25e6:
                        s_c = float(s_arr[k_i] + frac_c * (s_arr[k_i + 1] - s_arr[k_i]))
                        A_c = A_interp
                        cross_idx = k_i
                        break

            if cross_idx is not None:
                if not inverted:
                    up_mask = (s_arr >= s_c) & (s_arr <= s_c + 150.0) & (hf_arr >= HARD_MASK_MIN)
                    offlip_mask = (s_arr >= s_c + 100.0) & (s_arr <= s_c + 350.0) & (hf_arr >= HARD_MASK_MIN)
                    dn_mask = (s_arr >= s_c - 450.0) & (s_arr <= s_c - 150.0) & (hf_arr <= SOFT_MASK_MAX)
                else:
                    up_mask = (s_arr >= s_c) & (s_arr <= s_c + 150.0) & (hf_arr <= SOFT_MASK_MAX)
                    offlip_mask = (s_arr >= s_c + 100.0) & (s_arr <= s_c + 350.0) & (hf_arr <= SOFT_MASK_MAX)
                    dn_mask = (s_arr >= s_c - 450.0) & (s_arr <= s_c - 150.0) & (hf_arr >= HARD_MASK_MIN)

                if np.any(up_mask) and np.any(dn_mask):
                    ksn_up = float(np.median(ksn_arr[up_mask]))
                    ksn_dn = float(np.median(ksn_arr[dn_mask]))
                    if ksn_dn > 1e-9:
                        r_ksn = ksn_up / ksn_dn
                        r_offlip = None
                        ksn_offlip = None
                        if np.any(offlip_mask):
                            ksn_offlip = float(np.median(ksn_arr[offlip_mask]))
                            r_offlip = ksn_offlip / ksn_dn
                        # Peak k_sn on interior channel A >= 0.10 km^2 (excluding 1-cell perimeter mouth face k==0 when interior nodes exist)
                        ch_int = ch_idx[ch_idx >= 1] if np.any(ch_idx >= 1) else ch_idx
                        if ch_int.size >= 1:
                            pk_local = ch_int[int(np.argmax(ksn_arr[ch_int]))]
                            s_pk = float(s_arr[pk_local])
                            dx_knick = abs(s_pk - s_c)
                            ksn_pk = float(ksn_arr[pk_local])
                        else:
                            s_pk, dx_knick, ksn_pk = None, None, None
                        off_H_med = off_exp_med = lip_H_med = lip_exp_med = None
                        if H_flat is not None:
                            H_dn = H_flat[nodes_arr[dn_mask]]
                            H_up = H_flat[nodes_arr[up_mask]]
                            off_H_med = float(np.median(H_dn))
                            off_exp_med = float(np.median(np.exp(-H_dn / max(1e-9, float(H_star)))))
                            lip_H_med = float(np.median(H_up))
                            lip_exp_med = float(np.median(np.exp(-H_up / max(1e-9, float(H_star)))))
                        c_rec = {
                            "s_c_m": s_c,
                            "A_c_km2": A_c / 1.0e6,
                            "ksn_up_lip_med": ksn_up,
                            "ksn_dn_offapron_med": ksn_dn,
                            "R_ksn_contact": r_ksn,
                            "ksn_up_offlip_companion_med": ksn_offlip,
                            "R_ksn_offlip_companion": r_offlip,
                            "s_peak_ksn_m": s_pk,
                            "peak_ksn_m": ksn_pk,
                            "delta_x_knick_m": dx_knick,
                            "n_up_cells": int(np.sum(up_mask)),
                            "n_dn_cells": int(np.sum(dn_mask)),
                            "off_apron_med_H_exported_m": off_H_med,
                            "off_apron_med_exp_neg_H_over_Hstar": off_exp_med,
                            "lip_med_H_exported_m": lip_H_med,
                            "lip_med_exp_neg_H_over_Hstar": lip_exp_med,
                            "_H_dn_vals": (H_flat[nodes_arr[dn_mask]].tolist() if H_flat is not None else []),
                            "_H_up_vals": (H_flat[nodes_arr[up_mask]].tolist() if H_flat is not None else []),
                        }
                        t_info["crossing"] = c_rec
                        qualifying.append(t_info)

        if len(trunks_all) >= max(10, max_trunks * 2) and len(qualifying) >= max_trunks:
            break

    top5 = trunks_all[:max_trunks]
    lo_vals = [t["lower_half_ksn_med"] for t in top5 if t["lower_half_ksn_med"] is not None]
    sf_vals = [t["soft_trunk_ksn_med"] for t in top5 if t["soft_trunk_ksn_med"] is not None]

    if qualifying:
        r_list = [t["crossing"]["R_ksn_contact"] for t in qualifying]
        up_list = [t["crossing"]["ksn_up_lip_med"] for t in qualifying]
        dn_list = [t["crossing"]["ksn_dn_offapron_med"] for t in qualifying]
        off_list = [t["crossing"]["R_ksn_offlip_companion"] for t in qualifying if t["crossing"]["R_ksn_offlip_companion"] is not None]
        dx_list = [t["crossing"]["delta_x_knick_m"] for t in qualifying if t["crossing"]["delta_x_knick_m"] is not None]
        R_med = float(np.median(r_list))
        R_mean_comp = float(np.mean(r_list))
        up_med = float(np.median(up_list))
        dn_med = float(np.median(dn_list))
        off_med = float(np.median(off_list)) if off_list else None
        dx_med = float(np.median(dx_list)) if dx_list else None
    else:
        R_med = R_mean_comp = up_med = dn_med = off_med = dx_med = None

    return {
        "n_trunks_A025": len(mouths),
        "n_qualifying_trunk_crossings": len(qualifying),
        "R_ksn_contact": R_med,
        "R_ksn_contact_5trunk_mean_companion": R_mean_comp,
        "R_ksn_offlip_companion": off_med,
        "ksn_up_lip_med": up_med,
        "ksn_dn_offapron_med": dn_med,
        "knickzone_contact_offset_m": dx_med,
        "ksn_lower_half_trunks_med": float(np.median(lo_vals)) if lo_vals else None,
        "ksn_soft_trunks_med": float(np.median(sf_vals)) if sf_vals else None,
        "qualifying_trunks_summary": [
            {
                k: ({ck: cv for ck, cv in v.items() if not ck.startswith("_")} if k == "crossing" and isinstance(v, dict) else v)
                for k, v in t.items() if k != "_profile"
            }
            for t in qualifying
        ],
        "_qualifying_trunks_raw": qualifying,
        "_top_trunks_for_plot": (qualifying if qualifying else top5)[:5],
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


def compute_arm_metrics(arm, cfgv, R0, eta, R, H, diag, call_wall_s, ref_hard_exposed_frac=None):
    """Compute complete target-independent G1..G7 metrics + V2/V3 gorge_alluvium_diagnostics for one ATT-111-C arm."""
    eta = np.ascontiguousarray(eta, dtype=np.float64)
    R = np.ascontiguousarray(R, dtype=np.float64)
    H = np.ascontiguousarray(H, dtype=np.float64)
    R0 = np.ascontiguousarray(R0, dtype=np.float64)
    H0 = np.zeros_like(R0)

    interior = np.zeros((NY, NX), dtype=bool)
    interior[1:-1, 1:-1] = True
    ring = ~interior

    w_cum = compute_w_cum(cfgv, frac=1.0)
    lith = compute_lagrangian_lithology(R, w_cum, cfgv)
    zeta = lith["zeta"]
    hard_frac = lith["hard_frac"]
    K_r_arr = lith["K_r_arr"]

    # G1 numerical hygiene & conservation
    finite_ok = bool(np.all(np.isfinite(eta)) and np.all(np.isfinite(R)) and np.all(np.isfinite(H)))
    max_eta_rh_err = float(np.max(np.abs(eta - (R + H)))) if finite_ok else None
    ring_err = float(np.max(np.abs(eta[ring] - float(cfgv["z0"])))) if finite_ok else None
    closure = compute_solid_pore_closure_flat(R, H, R0, H0, diag, cfgv)
    diff_audit = diffusion_substeps_audit_for_steps(diag, arm["n_steps"])
    steep = compute_steep_slope_guard(eta, H, hard_frac, cfgv)
    cgrad = steep["cgrad"]
    max4_full = np.zeros((NY, NX), dtype=np.float64)
    max4_full[1:-1, 1:-1] = steep["max4_int"]

    # Relief & hypsometry
    eta_int = eta[interior]
    z_min, z_max = float(np.min(eta_int)), float(np.max(eta_int))
    relief_mm = z_max - z_min
    relief_p95_p05 = float(np.percentile(eta_int, 95.0) - np.percentile(eta_int, 5.0))
    hi = float((float(np.mean(eta_int)) - z_min) / relief_mm) if relief_mm > 1e-12 else None
    init_relief_m = float(np.max(R0[interior]) - np.min(R0[interior]))
    mean_net_bed_lower = float(np.mean(R0[interior] - R[interior]))
    fluv_rock_vol = finite_or_none(diag.get("total_rock_eroded_m3")) if isinstance(diag, dict) else None
    mean_fluv_rock_m = (fluv_rock_vol / (float(INTERIOR_CELLS) * DX * DY)) if fluv_rock_vol is not None else 0.0
    mean_rock_eroded_m = max(0.0, mean_net_bed_lower, mean_fluv_rock_m)

    # D8 topology, Dd, Hack, concavity, tilt
    topo = d8_topology(eta, dx=DX)
    hc = compute_hack_and_concavity(eta, topo, interior)
    tilt = compute_tilt_alignment(topo, interior)
    A_m2 = topo["A_m2"]
    S_d8 = hc["S_d8"]

    # Exposed lithology masks & NC-1 virtual elevation-quantile contact (BLK-02)
    is_uniform = (arm["lith_order"] == "UNIFORM")
    is_nc2 = (arm["arm_id"] == "NC-2")
    eta_c_virt_nc1 = None
    if is_uniform:
        hf_ref = float(ref_hard_exposed_frac) if ref_hard_exposed_frac is not None else 0.50
        hf_ref = min(0.95, max(0.05, hf_ref))
        eta_c_virt_nc1 = float(np.quantile(eta_int, 1.0 - hf_ref))
        m_virt = 0.5 * (1.0 + np.tanh((eta - eta_c_virt_nc1) / LITH_TRANS_W_M))
        mask_upper_slope = interior & (m_virt >= HARD_MASK_MIN)
        mask_lower_slope = interior & (m_virt <= SOFT_MASK_MAX)
        hf_for_trunks = m_virt
        hard_exp_frac = 0.0
        soft_exp_frac = 1.0
        contact_breached = 0
        # R2-ADV-03 companion: ridge-trimmed upper mask (excluding top 20% ridge crests per strip)
        ridge_top20 = np.zeros((NY, NX), dtype=bool)
        for b in range(XBAND_N_STRIPS):
            c0 = 1 + b * XBAND_STRIP_COLS
            c1 = c0 + XBAND_STRIP_COLS
            q80 = float(np.quantile(eta[1:-1, c0:c1], 0.80))
            ridge_top20[1:-1, c0:c1] = (eta[1:-1, c0:c1] >= q80)
        slope_trim_comp = compute_xband_slope_contrast(
            cgrad, mask_upper_slope & (~ridge_top20), mask_lower_slope, interior, max4_full=max4_full, A_m2=A_m2
        )
    else:
        M_HARD = interior & (hard_frac >= HARD_MASK_MIN)
        M_SOFT = interior & (hard_frac <= SOFT_MASK_MAX)
        hard_exp_frac = float(np.sum(M_HARD)) / float(INTERIOR_CELLS)
        soft_exp_frac = float(np.sum(M_SOFT)) / float(INTERIOR_CELLS)
        contact_breached = int(hard_exp_frac > 0.01 and soft_exp_frac > 0.01)
        mask_upper_slope = M_HARD & (zeta <= HARD_INC_ZETA_MAX_M)
        mask_lower_slope = M_SOFT & (zeta >= SOFT_ADJ_ZETA_MIN_M)
        hf_for_trunks = hard_frac
        slope_trim_comp = None

    # 6-strip x-band slope contrast (G3)
    slope_xb = compute_xband_slope_contrast(
        cgrad, mask_upper_slope, mask_lower_slope, interior, max4_full=max4_full, A_m2=A_m2
    )
    slope_p90 = float(np.percentile(cgrad[interior], 90.0))
    slope_p99 = float(np.percentile(cgrad[interior], 99.0))

    # Trunks & contact k_sn (G4, G6, R2-ADV-02)
    trunks = extract_trunks_and_contact_ksn(
        eta, hf_for_trunks, topo, arm["lith_order"], is_uniform=is_uniform, max_trunks=5,
        H=H, H_star=float(cfgv["H_star"]),
    )

    # Ridge-vs-channel exposure polarity Delta_hf_rc (G6, R2-ADV-03)
    M_RIDGE_TOP20_xband = np.zeros((NY, NX), dtype=bool)
    for b in range(XBAND_N_STRIPS):
        c0 = 1 + b * XBAND_STRIP_COLS
        c1 = c0 + XBAND_STRIP_COLS
        q80 = float(np.quantile(eta[1:-1, c0:c1], 0.80))
        M_RIDGE_TOP20_xband[1:-1, c0:c1] = (eta[1:-1, c0:c1] >= q80)
    M_CH_A010 = interior & (A_m2 >= 0.10e6)
    hf_ridge = float(np.mean(hard_frac[M_RIDGE_TOP20_xband])) if np.any(M_RIDGE_TOP20_xband) else None
    hf_chan = float(np.mean(hard_frac[M_CH_A010])) if np.any(M_CH_A010) else None
    delta_hf_rc = (hf_ridge - hf_chan) if (hf_ridge is not None and hf_chan is not None) else None
    if not is_uniform and np.any(interior & (hard_frac >= HARD_MASK_MIN)) and np.any(interior & (hard_frac <= SOFT_MASK_MAX)):
        raw_delta_z_hs = float(
            np.mean(eta[interior & (hard_frac >= HARD_MASK_MIN)])
            - np.mean(eta[interior & (hard_frac <= SOFT_MASK_MAX)])
        )
    else:
        raw_delta_z_hs = None

    # Target-independent spectral hygiene (G7 & R2-ADV-01 + V2 Parseval cardinal/diagonal; null/N/A on NC-2)
    if is_nc2:
        e_grid_decomp = None
        e_grid_iso = None
        flute_diag = {"flute_4_8_excess": None, "psd_beta_2d_200_1000": None, "c0": None, "n_bins_used": 0}
    else:
        e_grid_decomp = compute_e_grid_iso_decomposition(eta[1:-1, 1:-1], dx=DX)
        e_grid_iso = None if e_grid_decomp is None else e_grid_decomp["E_grid_iso"]
        flute_diag = compute_flute_4_8_excess(eta[1:-1, 1:-1], dx=DX)

    # V2-DIAG-01: Per-arm gorge alluvium, core [1,4]^2 km breach, perimeter 500 m share & Parseval spectral diagnostics
    jj_g, ii_g = np.meshgrid(np.arange(NY, dtype=np.float64), np.arange(NX, dtype=np.float64), indexing="ij")
    x_m_g = (ii_g + 0.5) * DX
    y_m_g = (jj_g + 0.5) * DY
    Lx_m = NX * DX
    Ly_m = NY * DY
    d_edge_g = np.minimum(np.minimum(x_m_g, Lx_m - x_m_g), np.minimum(y_m_g, Ly_m - y_m_g))
    core_mask = interior & (x_m_g >= 1000.0) & (x_m_g <= 4000.0) & (y_m_g >= 1000.0) & (y_m_g <= 4000.0)
    E_cum_g = R0 + w_cum - R
    n_core = int(np.sum(core_mask))
    if is_uniform:
        core_soft_frac = 1.0
        core_hard_frac = 0.0
        m_soft_all = interior
    else:
        m_soft_all = interior & (hard_frac <= SOFT_MASK_MAX)
        m_hard_all = interior & (hard_frac >= HARD_MASK_MIN)
        core_soft_frac = float(np.sum(core_mask & m_soft_all)) / float(n_core) if n_core > 0 else 0.0
        core_hard_frac = float(np.sum(core_mask & m_hard_all)) / float(n_core) if n_core > 0 else 0.0
    n_soft_all = int(np.sum(m_soft_all))
    if n_soft_all > 0 and not is_uniform:
        perim_500m_soft_share = float(np.sum(m_soft_all & (d_edge_g < 500.0))) / float(n_soft_all)
        max_inward_soft_m = float(np.max(d_edge_g[m_soft_all]))
    elif is_uniform:
        perim_500m_soft_share = float(np.sum(interior & (d_edge_g < 500.0))) / float(INTERIOR_CELLS)
        max_inward_soft_m = float(np.max(d_edge_g[interior]))
    else:
        perim_500m_soft_share = None
        max_inward_soft_m = 0.0

    q_raw = trunks.get("_qualifying_trunks_raw") or []
    H_star_f = max(1e-9, float(cfgv["H_star"]))
    pooled_dn_H = []
    pooled_up_H = []
    for qt in q_raw:
        cr = qt.get("crossing") or {}
        pooled_dn_H.extend(cr.get("_H_dn_vals") or [])
        pooled_up_H.extend(cr.get("_H_up_vals") or [])
    if pooled_dn_H:
        arr_dn = np.asarray(pooled_dn_H, dtype=np.float64)
        off_med_H = float(np.median(arr_dn))
        off_med_exp = float(np.median(np.exp(-arr_dn / H_star_f)))
    else:
        off_med_H = off_med_exp = None
    if pooled_up_H:
        arr_up = np.asarray(pooled_up_H, dtype=np.float64)
        lip_med_H = float(np.median(arr_up))
        lip_med_exp = float(np.median(np.exp(-arr_up / H_star_f)))
    else:
        lip_med_H = lip_med_exp = None
    t1_cr = (q_raw[0].get("crossing") if q_raw else None) or {}
    gorge_alluvium_diagnostics = {
        "off_apron_med_H_exported_m": off_med_H,
        "off_apron_med_exp_neg_H_over_Hstar": off_med_exp,
        "lip_med_H_exported_m": lip_med_H,
        "lip_med_exp_neg_H_over_Hstar": lip_med_exp,
        "trunk1_off_apron_med_H_m": t1_cr.get("off_apron_med_H_exported_m"),
        "trunk1_lip_med_H_m": t1_cr.get("lip_med_H_exported_m"),
        "n_offapron_cells_pooled": len(pooled_dn_H),
        "core_1to4km_soft_exposed_frac": core_soft_frac,
        "core_1to4km_hard_exposed_frac": core_hard_frac,
        "core_1to4km_mean_E_cum_m": float(np.mean(E_cum_g[core_mask])) if n_core > 0 else None,
        "core_1to4km_max_E_cum_m": float(np.max(E_cum_g[core_mask])) if n_core > 0 else None,
        "perimeter_500m_soft_share": perim_500m_soft_share,
        "max_inward_soft_penetration_m": max_inward_soft_m,
        "spectral_cardinal_vs_diagonal": e_grid_decomp,
    }

    # Estimated terminal max_dEr_step_m diagnostic (contact-crossing safety telemetry)
    cover_exp = np.where(H > 1e-15, np.exp(-H / float(cfgv["H_star"])), 1.0)
    dEr_field = K_r_arr * np.sqrt(A_m2) * S_d8 * cover_exp * float(arm["dt_yr"])
    max_dEr_step_est = float(np.max(dEr_field[interior]))
    total_H_solid_m3 = float(np.sum((1.0 - float(cfgv["phi"])) * H * DX * DY))

    # Map k_sn CSV columns cleanly for normal vs NC-4 vs NC-2
    if is_nc2:
        ksn_hard_csv = ksn_soft_csv = ksn_ratio_csv = knick_off_csv = None
    elif arm["lith_order"] == "SOFT_OVER_HARD":
        if trunks["n_qualifying_trunk_crossings"] >= 1:
            ksn_hard_csv = trunks["ksn_dn_offapron_med"]
            ksn_soft_csv = trunks["ksn_up_lip_med"]
            ksn_ratio_csv = trunks["R_ksn_contact"]
            knick_off_csv = trunks["knickzone_contact_offset_m"]
        else:
            ksn_hard_csv = trunks["ksn_lower_half_trunks_med"]
            ksn_soft_csv = None
            ksn_ratio_csv = None
            knick_off_csv = None
    else:
        ksn_hard_csv = trunks["ksn_up_lip_med"]
        ksn_soft_csv = trunks["ksn_dn_offapron_med"]
        ksn_ratio_csv = trunks["R_ksn_contact"]
        knick_off_csv = trunks["knickzone_contact_offset_m"]

    rec = {
        "arm_num": arm["arm_num"],
        "trial_index": arm["trial_index"],
        "attempt": EXEC_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "arm_id": arm["arm_id"],
        "arm_role": arm["arm_role"],
        "seed_id": arm["seed_id"],
        "lith_order": arm["lith_order"],
        "dt_yr": arm["dt_yr"],
        "n_steps": arm["n_steps"],
        "call_wall_s": finite_or_none(call_wall_s),
        "finite_ok": finite_ok,
        "max_abs_eta_minus_R_plus_H_m": max_eta_rh_err,
        "max_abs_perimeter_ring_err_m": ring_err,
        "solid_pore_closure": closure,
        "diffusion_substeps_audit": diff_audit,
        "steep_slope_guard": {k: v for k, v in steep.items() if k not in ("cgrad", "max4_int")},
        "relief": {
            "relief_max_min_m": relief_mm,
            "relief_p95_p05_m": relief_p95_p05,
            "z_min_interior_m": z_min,
            "z_max_interior_m": z_max,
            "initial_relief_m": init_relief_m,
            "hypsometric_integral": hi,
            "mean_net_bedrock_lowering_m": mean_net_bed_lower,
            "mean_fluvial_rock_eroded_m": mean_fluv_rock_m,
            "mean_rock_eroded_m": mean_rock_eroded_m,
        },
        "stratigraphy": {
            "hard_exposed_frac": hard_exp_frac,
            "soft_exposed_frac": soft_exp_frac,
            "contact_breached_flag": contact_breached,
            "eta_c_virt_NC1_m": eta_c_virt_nc1,
            "hard_frac_ridge_top20_xband": hf_ridge,
            "hard_frac_channels_A010": hf_chan,
            "Delta_hf_rc_exposure_polarity": delta_hf_rc,
            "raw_delta_z_hs_descriptive_m": raw_delta_z_hs,
        },
        "slope_xband": slope_xb,
        "slope_xband_NC1_ridge_trimmed_companion": (
            slope_trim_comp["R_slope_xband"] if slope_trim_comp is not None else None
        ),
        "slope_p90_all": slope_p90,
        "slope_p99_all": slope_p99,
        "trunks": {k: v for k, v in trunks.items() if not k.startswith("_")},
        "ksn_hard_lip_med": ksn_hard_csv,
        "ksn_soft_bg_med": ksn_soft_csv,
        "ksn_contact_step_ratio": ksn_ratio_csv,
        "knickzone_contact_offset_m": knick_off_csv,
        "drainage": {
            "n_ch_cells_A010": hc["n_ch_cells_A010"],
            "Dd_km_per_km2": hc["Dd_km_per_km2"],
            "valley_spacing_2edt_m": hc["valley_spacing_2edt_m"],
            "hack_h": hc["hack_h"],
            "hack_r2": hc["hack_r2"],
            "theta_all": hc["theta_all"],
        },
        "tilt": tilt,
        "hygiene": {
            "E_grid_iso": e_grid_iso,
            "flute_4_8_excess": flute_diag["flute_4_8_excess"],
            "psd_beta_2d_200_1000": flute_diag["psd_beta_2d_200_1000"],
            "flute_diag": flute_diag,
        },
        "gorge_alluvium_diagnostics": gorge_alluvium_diagnostics,
        "lie_trotter_diagnostics": {
            "total_rock_eroded_m3": fluv_rock_vol,
            "total_hill_out_m3": finite_or_none(diag.get("total_hill_out_m3")) if isinstance(diag, dict) else None,
            "total_H_solid_m3": total_H_solid_m3,
            "max_dEr_step_est_m": max_dEr_step_est,
        },
        "_arrays": {
            "eta": eta, "R": R, "H": H, "zeta": zeta, "w_cum": w_cum,
            "hard_frac": hard_frac, "cgrad": cgrad, "A_m2": A_m2, "S_d8": S_d8,
            "mask_upper_slope": mask_upper_slope, "mask_lower_slope": mask_lower_slope,
            "top_trunks_for_plot": trunks["_top_trunks_for_plot"],
        },
    }
    return rec


def evaluate_hard_numerical_validity_g1(arm_rec, arm):
    """Evaluate G1 hard numerical validity on one arm."""
    comp = bool(arm_rec.get("comparable"))
    diag = arm_rec.get("diag") if isinstance(arm_rec.get("diag"), dict) else {}
    diag_ok = (diag.get("ok") == 1)
    finite_ok = bool(arm_rec.get("finite_ok") is True)
    ring_err = finite_or_none(arm_rec.get("max_abs_perimeter_ring_err_m"))
    ring_ok = bool(ring_err is not None and ring_err == 0.0)
    cl = arm_rec.get("solid_pore_closure") if isinstance(arm_rec.get("solid_pore_closure"), dict) else {}
    rel_cl = finite_or_none(cl.get("rel_closure_err"))
    closure_ok = bool(cl.get("complete_diag_budget") and rel_cl is not None and rel_cl <= CLOSURE_REL_MAX)
    da = arm_rec.get("diffusion_substeps_audit") if isinstance(arm_rec.get("diffusion_substeps_audit"), dict) else {}
    pcg_ok = bool(da.get("strict_lt_cap") is True)
    st = arm_rec.get("steep_slope_guard") if isinstance(arm_rec.get("steep_slope_guard"), dict) else {}
    n_sc = st.get("n_4nb_gt_Sc_eff")
    steep_ok = bool(n_sc is not None and int(n_sc) <= STEEP_SC_EFF_CELLS_MAX)
    max_H = finite_or_none(diag.get("max_H_final"))
    max_H_ok = bool(max_H is not None and max_H < MAX_H_FINAL_LT_M)
    eta_rh_err = finite_or_none(arm_rec.get("max_abs_eta_minus_R_plus_H_m"))
    eta_rh_ok = bool(eta_rh_err is not None and eta_rh_err <= 1e-10)

    passed = bool(comp and diag_ok and finite_ok and ring_ok and closure_ok and pcg_ok and steep_ok and max_H_ok and eta_rh_ok)
    reasons = []
    if not comp:
        reasons.append("not_comparable")
    if not diag_ok:
        reasons.append("diag_ok_ne_1")
    if not finite_ok:
        reasons.append("nonfinite")
    if comp and not ring_ok:
        reasons.append("perimeter_ring_err_ne_0")
    if comp and not closure_ok:
        reasons.append("rel_closure_err_gt_1e-11")
    if comp and not pcg_ok:
        reasons.append("pcg_substeps_ge_%d" % arm["pcg_iter_cap"])
    if comp and not steep_ok:
        reasons.append("n_4nb_gt_Sc_eff_gt_%d" % STEEP_SC_EFF_CELLS_MAX)
    if comp and not max_H_ok:
        reasons.append("max_H_final_ge_25m")
    if comp and not eta_rh_ok:
        reasons.append("eta_ne_R_plus_H")
    return {
        "arm_id": arm["arm_id"],
        "comparable": comp,
        "diag_ok": diag_ok,
        "finite_ok": finite_ok,
        "ring_ok": ring_ok,
        "closure_ok": closure_ok,
        "pcg_ok": pcg_ok,
        "pcg_warning_ge_50pct": bool(da.get("warning_ge_50pct")),
        "steep_Sc_eff_ok": steep_ok,
        "max_H_ok": max_H_ok,
        "eta_rh_ok": eta_rh_ok,
        "pass": passed,
        "failure_reasons": reasons,
    }


def evaluate_nc3_c4_orbit(by_id, arm_etas=None):
    """Evaluate exact 4-fold C_4 antithetic NC-3 control {NC-3_0, NC-3_90, NC-3_180, NC-3_270}:
      1. Exact locked V1/V2 thresholds on C_4 orbit means:
         |mean_C4(mu_tilt)| <= 0.10 AND mean_C4(f_exit_W) in [0.18, 0.32].
      2. Stricter V3 C_4 equivariance falsifier (<= 0.02):
         Pulling each arm k in {0, 1, 2, 3} back to canonical k=0 frame via:
           f_canon[k] = [f_vec[k][(j + k) % 4] for j in range(4)] where f_vec=(fW, fS, fE, fN)
           mu_canon[k]: k=0 (mx,my), k=1 (+my,-mx), k=2 (-mx,-my), k=3 (-my,+mx)
         requires max pairwise diff across k in {0..3} <= 0.02 on BOTH f_exit AND (mu_x, mu_y).
      3. Logs non-gating C4_pointwise_eta_rms_m = ||eta_k - R^k(eta_0)||_RMS (interior 198x198)."""
    T5 = GATE_THRESHOLDS["G5"]
    lo5, hi5 = T5["nc3_f_exit_W_range"]
    per_arm = {}
    f_canons = {}
    mu_canons = {}
    mu_list = []
    fw_list = []
    all_present = True
    for k, aid in enumerate(NC3_C4_ARM_IDS):
        r = by_id.get(aid)
        if r is None or not r.get("comparable"):
            per_arm[aid] = {"rot_k": k, "present": False}
            all_present = False
            continue
        tl = r.get("tilt") or {}
        mx = finite_or_none(tl.get("mu_tilt"))
        my = finite_or_none(tl.get("mu_y"))
        fW = finite_or_none(tl.get("f_exit_W"))
        fS = finite_or_none(tl.get("f_exit_S"))
        fE = finite_or_none(tl.get("f_exit_E"))
        fN = finite_or_none(tl.get("f_exit_N"))
        if any(v is None for v in (mx, my, fW, fS, fE, fN)):
            per_arm[aid] = {"rot_k": k, "present": True, "complete_tilt": False}
            all_present = False
            continue
        f_vec = [fW, fS, fE, fN]
        f_can = [f_vec[(j + k) % 4] for j in range(4)]
        if k == 0:
            mu_can = [mx, my]
        elif k == 1:
            mu_can = [my, -mx]
        elif k == 2:
            mu_can = [-mx, -my]
        else:
            mu_can = [-my, mx]
        f_canons[aid] = f_can
        mu_canons[aid] = mu_can
        mu_list.append(mx)
        fw_list.append(fW)
        per_arm[aid] = {
            "rot_k": k,
            "present": True,
            "complete_tilt": True,
            "mu_x": mx,
            "mu_y": my,
            "f_exit_W_S_E_N": f_vec,
            "f_exit_canonical_k0": f_can,
            "mu_xy_canonical_k0": mu_can,
        }

    c4_rms = {}
    if isinstance(arm_etas, dict) and "NC-3_0" in arm_etas:
        e0 = arm_etas["NC-3_0"]
        for k, aid in enumerate(NC3_C4_ARM_IDS[1:], start=1):
            if aid in arm_etas:
                diff = arm_etas[aid][1:-1, 1:-1] - rotate_c4_ccw(e0, k)[1:-1, 1:-1]
                c4_rms["%s_vs_R%d_NC3_0_interior_rms_m" % (aid, k)] = float(np.sqrt(np.mean(diff * diff)))

    if not all_present or len(mu_list) != 4:
        return {
            "orbit_arms": NC3_C4_ARM_IDS,
            "all_4_present": False,
            "per_arm": per_arm,
            "mean_C4_mu_tilt": None,
            "mean_C4_f_exit_W": None,
            "c4_max_pairwise_f_exit_err": None,
            "c4_max_pairwise_mu_xy_err": None,
            "c4_equiv_max_err": None,
            "c4_equiv_threshold": C4_EQUIVARIANCE_MAX_ERR,
            "locked_mean_pass": False,
            "stricter_c4_equiv_pass": False,
            "C4_pointwise_eta_rms_m": c4_rms,
            "pass": False,
        }

    mean_mu = float(np.mean(mu_list))
    mean_fw = float(np.mean(fw_list))
    max_f_err = 0.0
    max_mu_err = 0.0
    for i in range(4):
        for j in range(i + 1, 4):
            ai, aj = NC3_C4_ARM_IDS[i], NC3_C4_ARM_IDS[j]
            max_f_err = max(max_f_err, max(abs(f_canons[ai][c] - f_canons[aj][c]) for c in range(4)))
            max_mu_err = max(max_mu_err, max(abs(mu_canons[ai][c] - mu_canons[aj][c]) for c in range(2)))
    equiv_err = max(max_f_err, max_mu_err)
    locked_ok = bool(abs(mean_mu) <= T5["nc3_abs_mu_tilt_max"] and lo5 <= mean_fw <= hi5)
    equiv_ok = bool(equiv_err <= C4_EQUIVARIANCE_MAX_ERR)
    return {
        "orbit_arms": NC3_C4_ARM_IDS,
        "all_4_present": True,
        "per_arm": per_arm,
        "mean_C4_mu_tilt": mean_mu,
        "mean_C4_f_exit_W": mean_fw,
        "c4_max_pairwise_f_exit_err": max_f_err,
        "c4_max_pairwise_mu_xy_err": max_mu_err,
        "c4_equiv_max_err": equiv_err,
        "c4_equiv_threshold": C4_EQUIVARIANCE_MAX_ERR,
        "locked_mean_pass": locked_ok,
        "stricter_c4_equiv_pass": equiv_ok,
        "C4_pointwise_eta_rms_m": c4_rms,
        "pass": bool(locked_ok and equiv_ok),
    }


def classify_protocol_flat_strata_v3_branch(subgates):
    """Exact 100% MECE 5-branch decision router over the 13 binary subgates
    (0 gaps, 0 overlaps across all 2^13 = 8,192 states; exact bijection to V1/V2):
      A = G1 (11/11 arms)
      B = G2_nc2 & G3_nc1 & G4_nc1 & G5_nc3 & G6_nc4 & G7_nc
      C = G2_primary & G3_primary & G4_primary & G5_primary & G6_primary
      D = G7_primary
    """
    A = bool(subgates["G1"])
    B = bool(
        subgates["G2_nc2"]
        and subgates["G3_nc1"]
        and subgates["G4_nc1"]
        and subgates["G5_nc3"]
        and subgates["G6_nc4"]
        and subgates["G7_nc"]
    )
    C = bool(
        subgates["G2_primary"]
        and subgates["G3_primary"]
        and subgates["G4_primary"]
        and subgates["G5_primary"]
        and subgates["G6_primary"]
    )
    D = bool(subgates["G7_primary"])

    if not A:
        branch_id = "ABORT_NUMERICAL_INVALIDITY"
    elif not B:
        branch_id = "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION"
    elif not C:
        branch_id = "FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL"
    elif not D:
        branch_id = "FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY"
    else:
        branch_id = "SUPPORTED_FLAT_STRATA_V3"

    binfo = MECE_BRANCHES[branch_id]
    return {
        "branch_id": branch_id,
        "scientific_verdict": binfo["scientific_verdict"],
        "A_G1": A,
        "B_all_NC": B,
        "C_G2_to_G6_primary": C,
        "D_G7_primary": D,
        "next_action": binfo["next_action"],
    }


def _arm_observable(rec, key):
    if rec is None or not rec.get("comparable"):
        return None
    if key == "relief_max_min_m":
        return finite_or_none((rec.get("relief") or {}).get("relief_max_min_m"))
    if key == "Dd_km_per_km2":
        return finite_or_none((rec.get("drainage") or {}).get("Dd_km_per_km2"))
    if key == "hypsometric_integral":
        return finite_or_none((rec.get("relief") or {}).get("hypsometric_integral"))
    if key == "hard_soft_slope_ratio_xband":
        return finite_or_none((rec.get("slope_xband") or {}).get("R_slope_xband"))
    if key == "ksn_contact_step_ratio":
        return finite_or_none(rec.get("ksn_contact_step_ratio"))
    if key == "trunk_flow_cos_downtilt":
        return finite_or_none((rec.get("tilt") or {}).get("mu_tilt"))
    return None


def evaluate_protocol_flat_strata_v3(arm_records, arm_etas=None):
    """Evaluate all 7 gates (13 subgates — 100% unweakened V1/V2 thresholds + stricter C_4 NC-3
    equivariance falsifier) and exact 5-branch MECE router for PROTOCOL_FLAT_STRATA_V3."""
    by_id = {r["arm_id"]: r for r in arm_records}
    T = GATE_THRESHOLDS

    # G1: ALL 11/11 arms
    g1_per_arm = {}
    for arm in ARMS:
        rec = by_id.get(arm["arm_id"])
        if rec is None:
            g1_per_arm[arm["arm_id"]] = {
                "arm_id": arm["arm_id"], "comparable": False, "pass": False,
                "failure_reasons": ["missing_arm"],
            }
        else:
            g1_per_arm[arm["arm_id"]] = evaluate_hard_numerical_validity_g1(rec, arm)
    g1_pass = all(g1_per_arm[a["arm_id"]]["pass"] for a in ARMS)

    def _get(aid):
        r = by_id.get(aid)
        return r if (r is not None and r.get("comparable")) else None

    r_p1, r_p2, r_p3 = _get("FS-P1"), _get("FS-P2"), _get("FS-P3")
    r_nc1, r_nc2, r_nc4, r_dt = _get("NC-1"), _get("NC-2"), _get("NC-4"), _get("FS-DT")
    r_nc3_0 = _get("NC-3_0")

    # G2_primary (FS-P1..P3)
    g2_p_arms = {}
    for aid, r in (("FS-P1", r_p1), ("FS-P2", r_p2), ("FS-P3", r_p3)):
        if r is None:
            g2_p_arms[aid] = {"pass": False, "reason": "missing_or_noncomparable"}
            continue
        rel = finite_or_none((r.get("relief") or {}).get("relief_max_min_m"))
        hf = finite_or_none((r.get("stratigraphy") or {}).get("hard_exposed_frac"))
        sf = finite_or_none((r.get("stratigraphy") or {}).get("soft_exposed_frac"))
        ok = bool(
            rel is not None and rel >= T["G2"]["primary_relief_max_min_min_m"]
            and hf is not None and T["G2"]["primary_hard_exposed_frac_range"][0] <= hf <= T["G2"]["primary_hard_exposed_frac_range"][1]
            and sf is not None and T["G2"]["primary_soft_exposed_frac_range"][0] <= sf <= T["G2"]["primary_soft_exposed_frac_range"][1]
        )
        g2_p_arms[aid] = {"relief_m": rel, "hard_frac": hf, "soft_frac": sf, "pass": ok}
    g2_primary = all(v["pass"] for v in g2_p_arms.values())

    # G2_nc2 (NC-2)
    if r_nc2 is None:
        g2_nc2_det = {"pass": False, "reason": "missing_or_noncomparable"}
    else:
        rel_f = finite_or_none((r_nc2.get("relief") or {}).get("relief_max_min_m"))
        rel_0 = finite_or_none((r_nc2.get("relief") or {}).get("initial_relief_m"))
        mre = finite_or_none((r_nc2.get("relief") or {}).get("mean_rock_eroded_m"))
        ok = bool(
            rel_f is not None and rel_0 is not None and rel_f < rel_0
            and rel_f <= T["G2"]["nc2_relief_max_min_max_m"]
            and mre is not None and mre <= T["G2"]["nc2_mean_rock_eroded_max_m"]
        )
        g2_nc2_det = {"relief_final_m": rel_f, "relief_init_m": rel_0, "mean_rock_eroded_m": mre, "pass": ok}
    g2_nc2 = g2_nc2_det["pass"]

    # G3_primary (FS-P1..P3) & G3_nc1 (NC-1) + R2-ADV-03 companions
    g3_p_arms = {}
    for aid, r in (("FS-P1", r_p1), ("FS-P2", r_p2), ("FS-P3", r_p3)):
        val = finite_or_none((r.get("slope_xband") or {}).get("R_slope_xband")) if r else None
        g3_p_arms[aid] = {"R_slope_xband": val, "pass": bool(val is not None and val >= T["G3"]["primary_R_slope_xband_min"])}
    g3_primary = all(v["pass"] for v in g3_p_arms.values())

    r_slp_p1 = finite_or_none((r_p1.get("slope_xband") or {}).get("R_slope_xband")) if r_p1 else None
    r_slp_nc1 = finite_or_none((r_nc1.get("slope_xband") or {}).get("R_slope_xband")) if r_nc1 else None
    r_slp_nc1_trim = finite_or_none(r_nc1.get("slope_xband_NC1_ridge_trimmed_companion")) if r_nc1 else None
    r_slp_nc3_0 = finite_or_none((r_nc3_0.get("slope_xband") or {}).get("R_slope_xband")) if r_nc3_0 else None
    nc3_slp_vals = [
        finite_or_none((_get(aid).get("slope_xband") or {}).get("R_slope_xband"))
        for aid in NC3_C4_ARM_IDS if _get(aid) is not None
    ]
    nc3_slp_vals = [v for v in nc3_slp_vals if v is not None]
    r_slp_nc3_c4_mean = float(np.mean(nc3_slp_vals)) if nc3_slp_vals else None
    diff_p1_nc1 = (r_slp_p1 - r_slp_nc1) if (r_slp_p1 is not None and r_slp_nc1 is not None) else None
    g3_nc1_det = {
        "R_slope_xband_NC1": r_slp_nc1,
        "R_slope_xband_FS_P1": r_slp_p1,
        "FS_P1_minus_NC1": diff_p1_nc1,
        "R_slope_xband_NC1_ridge_trimmed_companion_R2_ADV_03": r_slp_nc1_trim,
        "R_slope_xband_NC3_0_uniform_U_companion_R2_ADV_03": r_slp_nc3_0,
        "R_slope_xband_NC3_C4_mean_companion_R2_ADV_03": r_slp_nc3_c4_mean,
        "pass": bool(
            r_slp_nc1 is not None and r_slp_nc1 <= T["G3"]["nc1_R_slope_xband_max"]
            and diff_p1_nc1 is not None and diff_p1_nc1 >= T["G3"]["primary_minus_nc1_R_slope_xband_min"]
        ),
    }
    g3_nc1 = g3_nc1_det["pass"]

    # G4_primary (FS-P1..P3) & G4_nc1 (NC-1) + R2-ADV-02 off-lip + V3 non-gating 5-trunk MEAN companion
    g4_p_arms = {}
    for aid, r in (("FS-P1", r_p1), ("FS-P2", r_p2), ("FS-P3", r_p3)):
        if r is None:
            g4_p_arms[aid] = {"pass": False, "reason": "missing_or_noncomparable"}
            continue
        tr = r.get("trunks") or {}
        nq = int(tr.get("n_qualifying_trunk_crossings") or 0)
        rk = finite_or_none(tr.get("R_ksn_contact"))
        rk_mean_comp = finite_or_none(tr.get("R_ksn_contact_5trunk_mean_companion"))
        rk_off = finite_or_none(tr.get("R_ksn_offlip_companion"))
        dxk = finite_or_none(tr.get("knickzone_contact_offset_m"))
        ok = bool(
            nq >= T["G4"]["primary_min_qualifying_trunks"]
            and rk is not None and rk >= T["G4"]["primary_R_ksn_contact_min"]
            and dxk is not None and dxk <= T["G4"]["primary_median_knick_offset_max_m"]
        )
        g4_p_arms[aid] = {
            "n_qualifying_trunks": nq,
            "R_ksn_contact": rk,
            "R_ksn_contact_5trunk_mean_companion_nongating": rk_mean_comp,
            "R_ksn_offlip_companion_R2_ADV_02": rk_off,
            "knickzone_contact_offset_m": dxk,
            "pass": ok,
        }
    g4_primary = all(v["pass"] for v in g4_p_arms.values())

    if r_nc1 is None:
        g4_nc1_det = {"pass": False, "reason": "missing_or_noncomparable"}
    else:
        tr1 = r_nc1.get("trunks") or {}
        nq1 = int(tr1.get("n_qualifying_trunk_crossings") or 0)
        rk1 = finite_or_none(tr1.get("R_ksn_contact"))
        rk1_off = finite_or_none(tr1.get("R_ksn_offlip_companion"))
        lo4, hi4 = T["G4"]["nc1_R_ksn_contact_range"]
        g4_nc1_det = {
            "n_qualifying_trunks": nq1,
            "R_ksn_contact_NC1": rk1,
            "R_ksn_offlip_companion_NC1_R2_ADV_02": rk1_off,
            "pass": bool(nq1 >= 1 and rk1 is not None and lo4 <= rk1 <= hi4),
        }
    g4_nc1 = g4_nc1_det["pass"]

    # G5_primary (FS-P1..P3) & G5_nc3 (stricter C_4 antithetic orbit + <=0.02 equivariance falsifier)
    g5_p_arms = {}
    for aid, r in (("FS-P1", r_p1), ("FS-P2", r_p2), ("FS-P3", r_p3)):
        tl = (r.get("tilt") or {}) if r else {}
        mu = finite_or_none(tl.get("mu_tilt"))
        fw = finite_or_none(tl.get("f_exit_W"))
        ok = bool(
            mu is not None and mu >= T["G5"]["primary_mu_tilt_min"]
            and fw is not None and fw >= T["G5"]["primary_f_exit_W_min"]
        )
        g5_p_arms[aid] = {"mu_tilt": mu, "f_exit_W": fw, "pass": ok}
    g5_primary = all(v["pass"] for v in g5_p_arms.values())

    g5_nc3_det = evaluate_nc3_c4_orbit(by_id, arm_etas=arm_etas)
    g5_nc3 = g5_nc3_det["pass"]

    # G6_primary (FS-P1 vs NC-1) & G6_nc4 (NC-4 zero-dead-zone)
    dhf_p1 = finite_or_none((r_p1.get("stratigraphy") or {}).get("Delta_hf_rc_exposure_polarity")) if r_p1 else None
    hi_p1 = finite_or_none((r_p1.get("relief") or {}).get("hypsometric_integral")) if r_p1 else None
    hi_nc1 = finite_or_none((r_nc1.get("relief") or {}).get("hypsometric_integral")) if r_nc1 else None
    hi_nc4 = finite_or_none((r_nc4.get("relief") or {}).get("hypsometric_integral")) if r_nc4 else None
    hi_diff_p1_nc1 = (hi_p1 - hi_nc1) if (hi_p1 is not None and hi_nc1 is not None) else None
    hi_diff_p1_nc4 = (hi_p1 - hi_nc4) if (hi_p1 is not None and hi_nc4 is not None) else None
    g6_primary_det = {
        "geometric_exposure_polarity_Delta_hf_rc_FS_P1": dhf_p1,
        "dynamic_plateau_convexity_HI_FS_P1_minus_NC1": hi_diff_p1_nc1,
        "descriptive_HI_NC4": hi_nc4,
        "descriptive_HI_FS_P1_minus_NC4": hi_diff_p1_nc4,
        "R2_ADV_03_polarity_note": "Delta_hf_rc measures geometric stratigraphic exposure polarity (ridges vs incised channels; 0 on NC-1); dynamic differential-erosion polarity is jointly verified by HI(FS-P1)-HI(NC-1) >= +0.05 and NC-4 trunk k_sn clauses.",
        "pass": bool(
            dhf_p1 is not None and dhf_p1 >= T["G6"]["primary_ridge_minus_channel_hard_frac_min"]
            and hi_diff_p1_nc1 is not None and hi_diff_p1_nc1 >= T["G6"]["primary_HI_minus_NC1_HI_min"]
        ),
    }
    g6_primary = g6_primary_det["pass"]

    if r_nc4 is None:
        g6_nc4_det = {"pass": False, "reason": "missing_or_noncomparable"}
    else:
        dhf_nc4 = finite_or_none((r_nc4.get("stratigraphy") or {}).get("Delta_hf_rc_exposure_polarity"))
        tr4 = r_nc4.get("trunks") or {}
        nq4 = int(tr4.get("n_qualifying_trunk_crossings") or 0)
        geom_ok = bool(dhf_nc4 is not None and dhf_nc4 <= T["G6"]["nc4_ridge_minus_channel_hard_frac_max"])
        if nq4 >= 1:
            r_ud = finite_or_none(tr4.get("R_ksn_contact"))
            dyn_ok = bool(r_ud is not None and r_ud <= T["G6"]["nc4_R_ksn_up_dn_max_if_crossings_ge_1"])
            branch_used = "n_crossings_ge_1_R_ksn_up_dn"
            dyn_detail = {
                "R_ksn_up_dn_NC4": r_ud,
                "R_ksn_up_dn_offlip_companion_NC4": finite_or_none(tr4.get("R_ksn_offlip_companion")),
            }
        else:
            hf_ch_nc4 = finite_or_none((r_nc4.get("stratigraphy") or {}).get("hard_frac_channels_A010"))
            hf_ch_p1 = finite_or_none((r_p1.get("stratigraphy") or {}).get("hard_frac_channels_A010")) if r_p1 else None
            hf_ch_diff = (hf_ch_nc4 - hf_ch_p1) if (hf_ch_nc4 is not None and hf_ch_p1 is not None) else None
            ksn_lo_nc4 = finite_or_none(tr4.get("ksn_lower_half_trunks_med"))
            ksn_sf_p1 = finite_or_none(((r_p1.get("trunks") or {}).get("ksn_soft_trunks_med"))) if r_p1 else None
            if ksn_sf_p1 is None and r_p1 is not None:
                ksn_sf_p1 = finite_or_none(r_p1.get("ksn_soft_bg_med"))
            ksn_lo_ratio = (ksn_lo_nc4 / ksn_sf_p1) if (ksn_lo_nc4 is not None and ksn_sf_p1 is not None and ksn_sf_p1 > 1e-9) else None
            dyn_ok = bool(
                hf_ch_diff is not None and hf_ch_diff >= T["G6"]["nc4_hard_frac_ch_minus_p1_min_if_crossings_eq_0"]
                and ksn_lo_ratio is not None and ksn_lo_ratio >= T["G6"]["nc4_ksn_lower_over_p1_soft_min_if_crossings_eq_0"]
            )
            branch_used = "n_crossings_eq_0_exhumed_hard_core"
            dyn_detail = {
                "hard_frac_ch_NC4": hf_ch_nc4,
                "hard_frac_ch_FS_P1": hf_ch_p1,
                "hard_frac_ch_diff": hf_ch_diff,
                "ksn_lower_half_trunks_NC4": ksn_lo_nc4,
                "ksn_soft_trunks_FS_P1": ksn_sf_p1,
                "ksn_lower_over_p1_soft_ratio": ksn_lo_ratio,
            }
        g6_nc4_det = {
            "geometric_exposure_polarity_Delta_hf_rc_NC4": dhf_nc4,
            "n_qualifying_trunk_crossings_NC4": nq4,
            "zero_dead_zone_branch_used": branch_used,
            "geom_polarity_ok": geom_ok,
            "dynamic_polarity_ok": dyn_ok,
            "dynamic_detail": dyn_detail,
            "pass": bool(geom_ok and dyn_ok),
        }
    g6_nc4 = g6_nc4_det["pass"]

    # G7_primary (hygiene on FS-P1..P3 & FS-DT + 3-seed CV + FS-DT drift + non-gating 5-trunk MEAN companion)
    g7_hyg_p = {}
    for aid, r in (("FS-P1", r_p1), ("FS-P2", r_p2), ("FS-P3", r_p3), ("FS-DT", r_dt)):
        if r is None:
            g7_hyg_p[aid] = {"pass": False, "reason": "missing_or_noncomparable"}
            continue
        ei = finite_or_none((r.get("hygiene") or {}).get("E_grid_iso"))
        fl = finite_or_none((r.get("hygiene") or {}).get("flute_4_8_excess"))
        dd = finite_or_none((r.get("drainage") or {}).get("Dd_km_per_km2"))
        hh = finite_or_none((r.get("drainage") or {}).get("hack_h"))
        ok = bool(
            ei is not None and ei <= T["G7"]["primary_E_grid_iso_max"]
            and fl is not None and fl <= T["G7"]["primary_flute_4_8_excess_max"]
            and dd is not None and T["G7"]["primary_Dd_range_km_per_km2"][0] <= dd <= T["G7"]["primary_Dd_range_km_per_km2"][1]
            and hh is not None and T["G7"]["primary_hack_h_range"][0] <= hh <= T["G7"]["primary_hack_h_range"][1]
        )
        g7_hyg_p[aid] = {"E_grid_iso": ei, "flute_4_8_excess": fl, "Dd": dd, "hack_h": hh, "pass": ok}

    cv_map = {}
    for obs_k in T["G7"]["multiseed_CV_observables"]:
        vals = [_arm_observable(r, obs_k) for r in (r_p1, r_p2, r_p3)]
        if all(v is not None for v in vals) and abs(float(np.mean(vals))) > 1e-12:
            arr_v = np.asarray(vals, dtype=np.float64)
            mean_v = float(np.mean(arr_v))
            cv_s = float(np.std(arr_v, ddof=1) / abs(mean_v))
            cv_p = float(np.std(arr_v, ddof=0) / abs(mean_v))
            cv_map[obs_k] = {
                "values": vals, "mean": mean_v, "cv_sample_ddof1": cv_s,
                "cv_pop_ddof0": cv_p, "pass": bool(cv_s < T["G7"]["multiseed_CV_max_frac"]),
            }
        else:
            cv_map[obs_k] = {"values": vals, "mean": None, "cv_sample_ddof1": None, "cv_pop_ddof0": None, "pass": False}

    dt_drift_map = {}
    for obs_k in T["G7"]["FS_DT_drift_observables"]:
        v1 = _arm_observable(r_p1, obs_k)
        vdt = _arm_observable(r_dt, obs_k)
        if v1 is not None and vdt is not None and abs(v1) > 1e-12:
            rd = abs(vdt - v1) / abs(v1)
            dt_drift_map[obs_k] = {
                "FS_P1": v1, "FS_DT": vdt, "rel_drift": rd,
                "pass": bool(rd < T["G7"]["FS_DT_max_rel_drift_frac"]),
            }
        else:
            dt_drift_map[obs_k] = {"FS_P1": v1, "FS_DT": vdt, "rel_drift": None, "pass": False}

    # Strictly non-gating 5-trunk MEAN R_ksn companion diagnostic
    m_p1 = finite_or_none(((r_p1.get("trunks") or {}).get("R_ksn_contact_5trunk_mean_companion"))) if r_p1 else None
    m_dt = finite_or_none(((r_dt.get("trunks") or {}).get("R_ksn_contact_5trunk_mean_companion"))) if r_dt else None
    mean_dt_drift = (abs(m_dt - m_p1) / abs(m_p1)) if (m_p1 is not None and m_dt is not None and abs(m_p1) > 1e-12) else None
    r_ksn_5trunk_mean_companion = {
        "nongating_note": "Strictly non-gating companion diagnostic; G4 & G7_primary gate on exact 5-trunk MEDIAN R_ksn_contact.",
        "FS_P1_mean": m_p1,
        "FS_DT_mean": m_dt,
        "FS_DT_R_ksn_5trunk_mean_drift_companion": mean_dt_drift,
    }

    pw_rms = {}
    if isinstance(arm_etas, dict):
        intr_sl = (slice(1, -1), slice(1, -1))
        for a1, a2 in (("FS-P1", "FS-P2"), ("FS-P1", "FS-P3"), ("FS-P2", "FS-P3"), ("FS-P1", "FS-DT")):
            if a1 in arm_etas and a2 in arm_etas:
                d = arm_etas[a1][intr_sl] - arm_etas[a2][intr_sl]
                pw_rms["%s_vs_%s_interior_rms_m" % (a1, a2)] = float(np.sqrt(np.mean(d * d)))

    g7_primary = bool(
        all(v["pass"] for v in g7_hyg_p.values())
        and all(v["pass"] for v in cv_map.values())
        and all(v["pass"] for v in dt_drift_map.values())
    )

    # G7_nc: ENFORCED INDIVIDUALLY ON ALL 6 NON-NULL NC ARMS (NC-1, NC-3_0..270, NC-4; NC-2 is N/A)
    g7_nc_arms = {}
    for aid in ("NC-1", "NC-3_0", "NC-3_90", "NC-3_180", "NC-3_270", "NC-4"):
        r = _get(aid)
        if r is None:
            g7_nc_arms[aid] = {"pass": False, "reason": "missing_or_noncomparable"}
            continue
        ei = finite_or_none((r.get("hygiene") or {}).get("E_grid_iso"))
        fl = finite_or_none((r.get("hygiene") or {}).get("flute_4_8_excess"))
        ok = bool(
            ei is not None and ei <= T["G7"]["nc_E_grid_iso_max"]
            and fl is not None and fl <= T["G7"]["nc_flute_4_8_excess_max"]
        )
        g7_nc_arms[aid] = {"E_grid_iso": ei, "flute_4_8_excess": fl, "pass": ok}
    g7_nc = all(v["pass"] for v in g7_nc_arms.values())

    subgates = {
        "G1": g1_pass,
        "G2_primary": g2_primary,
        "G2_nc2": g2_nc2,
        "G3_primary": g3_primary,
        "G3_nc1": g3_nc1,
        "G4_primary": g4_primary,
        "G4_nc1": g4_nc1,
        "G5_primary": g5_primary,
        "G5_nc3": g5_nc3,
        "G6_primary": g6_primary,
        "G6_nc4": g6_nc4,
        "G7_primary": g7_primary,
        "G7_nc": g7_nc,
    }
    decision = classify_protocol_flat_strata_v3_branch(subgates)

    return {
        "protocol_id": PROTOCOL_ID,
        "hypothesis_name": "H_FLAT_STRATA_FORMATION_V3",
        "verdict": decision["scientific_verdict"],
        "branch_id": decision["branch_id"],
        "next_action": decision["next_action"],
        "subgates": subgates,
        "mece_partition": decision,
        "gates": {
            "G1_hard_numerical_validity": {"pass": g1_pass, "per_arm": g1_per_arm},
            "G2_dissection_and_nc2": {"G2_primary": g2_p_arms, "G2_nc2": g2_nc2_det, "pass": bool(g2_primary and g2_nc2)},
            "G3_xband_slope_and_nc1": {"G3_primary": g3_p_arms, "G3_nc1": g3_nc1_det, "pass": bool(g3_primary and g3_nc1)},
            "G4_contact_ksn_and_nc1": {"G4_primary": g4_p_arms, "G4_nc1": g4_nc1_det, "pass": bool(g4_primary and g4_nc1)},
            "G5_tilt_and_nc3": {"G5_primary": g5_p_arms, "G5_nc3_C4_orbit": g5_nc3_det, "pass": bool(g5_primary and g5_nc3)},
            "G6_polarity_and_nc4": {"G6_primary": g6_primary_det, "G6_nc4": g6_nc4_det, "pass": bool(g6_primary and g6_nc4)},
            "G7_hygiene_multiseed_and_dt": {
                "primary_hygiene": g7_hyg_p,
                "multiseed_CV": cv_map,
                "FS_DT_drift": dt_drift_map,
                "R_ksn_5trunk_mean_nongating_companion": r_ksn_5trunk_mean_companion,
                "descriptive_pointwise_rms_m": pw_rms,
                "nc_hygiene": g7_nc_arms,
                "nc2_hygiene_note": "N/A on near-flat diffused NC-2 surface",
                "pass": bool(g7_primary and g7_nc),
            },
        },
    }


# ----------------------------------------------------------------------------------------
# Firewall AST/schema audit, R2 parity check, and execution guards
# ----------------------------------------------------------------------------------------
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def check_firewall_and_ast(own_path=None):
    """Verify Firewall F1..F5 structurally on code and schemas:
      - Exact 70 CSV columns with ZERO forbidden rmse_*/f1_*/rmF1_* columns
      - ZERO predecessor runner imports and ZERO dynamic imports
      - ZERO np.load calls on Elder Creek DEM files
      - EXACTLY ONE ctypes.CDLL call site, strictly inside _solver_child_main."""
    src = Path(own_path or os.path.abspath(__file__)).read_text(encoding="utf-8")
    tree = ast.parse(src)

    # 1. Forbidden CSV columns check
    bad_cols = [c for c in FLAT_STRATA_CSV_COLS if (c in FORBIDDEN_KEYS or FORBIDDEN_KEY_RE.search(c))]
    # 2. Predecessor runner imports & dynamic imports
    pred_imports = []
    dyn_imports = []
    np_load_calls = []
    cdll_sites = []

    class _Visitor(ast.NodeVisitor):
        def __init__(self):
            self.fn_stack = []

        def visit_FunctionDef(self, node):
            self.fn_stack.append(node.name)
            self.generic_visit(node)
            self.fn_stack.pop()

        def visit_Import(self, node):
            for al in node.names:
                if al.name.startswith("run_v9") or al.name.startswith("run_v10"):
                    pred_imports.append(al.name)

        def visit_ImportFrom(self, node):
            mod = node.module or ""
            if mod.startswith("run_v9") or mod.startswith("run_v10"):
                pred_imports.append(mod)

        def visit_Call(self, node):
            func = node.func
            if isinstance(func, ast.Name) and func.id == "__import__":
                dyn_imports.append(node.lineno)
            elif isinstance(func, ast.Attribute):
                if func.attr in ("import_module", "spec_from_file_location"):
                    dyn_imports.append(node.lineno)
                if func.attr == "load" and isinstance(func.value, ast.Name) and func.value.id == "np":
                    np_load_calls.append((self.fn_stack[-1] if self.fn_stack else "<module>", node.lineno))
                if func.attr in ("CDLL", "PyDLL", "LoadLibrary", "dlopen"):
                    cdll_sites.append((self.fn_stack[-1] if self.fn_stack else "<module>", func.attr, node.lineno))
            self.generic_visit(node)

    _Visitor().visit(tree)
    single_cdll_ok = (len(cdll_sites) == 1 and cdll_sites[0][0] == "_solver_child_main" and cdll_sites[0][1] == "CDLL")
    ok = bool(
        len(FLAT_STRATA_CSV_COLS) == 70
        and len(bad_cols) == 0
        and len(pred_imports) == 0
        and len(dyn_imports) == 0
        and len(np_load_calls) == 0
        and single_cdll_ok
        and "PROTOCOL_FLAT_STRATA_V3" in BANNER
    )
    return {
        "csv_col_count": len(FLAT_STRATA_CSV_COLS),
        "forbidden_csv_cols": bad_cols,
        "predecessor_imports": pred_imports,
        "dynamic_imports": dyn_imports,
        "np_load_calls": np_load_calls,
        "ctypes_load_sites": cdll_sites,
        "single_cdll_in_spawned_child_only": single_cdll_ok,
        "pass": ok,
    }


def check_v1_v2_threshold_lock_and_fixd_diff(repo_root):
    """Verify ZERO GATE WEAKENING and exact 3-knob FIX-D (A3) diff vs pinned ATT-110-B/D/E:
      1. Certified ATT-110-E independent outcome audit verdict == CERTIFIED_V100D_CP110E_OUTCOME.
      2. Exact 13/13 GATE_THRESHOLDS == FROZEN_V100B_CP110B_SPEC.json == FROZEN_V100D_CP110D_SPEC.json.
      3. Exact 70-col CSV schema == V1/V2 & certified ATT-110-E 16-row CSV (trials 1..16).
      4. Exact 5-branch MECE condition & scientific_verdict bijection vs V1/V2.
      5. Strictly 3 changed SimConfig fields ["D_hill", "lith_trans_w", "n_steps"] per arm vs ATT-110-D
         (87/90 fields bit-identical across ALL 11 arms!)."""
    repo_root = Path(repo_root)
    spec_b = strict_json_load(repo_root / UPSTREAM_PIN_GROUPS["cp110bc_pins"]["att110b_spec"]["path"])
    spec_d = strict_json_load(repo_root / UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110d_spec"]["path"])
    audit_txt = (repo_root / UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110e_outcome_audit"]["path"]).read_text(encoding="utf-8")
    audit_verdicts = [ln.strip() for ln in audit_txt.splitlines() if ln.strip().startswith("VERDICT:")]
    att110e_certified = (audit_verdicts == ["VERDICT: CERTIFIED_V100D_CP110E_OUTCOME"])

    # Exact 13-subgate threshold lock against BOTH V1 and V2
    gt_json = json.loads(json.dumps(GATE_THRESHOLDS))
    thresholds_exact_lock_v1 = (gt_json == spec_b["frozen_design"]["gate_thresholds"])
    thresholds_exact_lock_v2 = (gt_json == spec_d["frozen_design"]["gate_thresholds"])

    # Exact 70-col CSV schema lock & certified ATT-110-E 16-row baseline CSV check
    v2_cols = spec_d["frozen_design"]["protocol_firewall"]["dedicated_csv_columns"]
    csv_70_cols_match_v1_v2 = (v2_cols == FLAT_STRATA_CSV_COLS == spec_b["frozen_design"]["protocol_firewall"]["dedicated_csv_columns"])
    csv_e_path = repo_root / UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110e_trend_csv"]["path"]
    with open(csv_e_path, "r", newline="", encoding="utf-8") as f:
        e_rows = list(csv.reader(f))
    att110e_csv_ok = bool(
        len(e_rows) == 17
        and e_rows[0] == FLAT_STRATA_CSV_COLS
        and [int(r[0]) for r in e_rows[1:]] == list(range(1, 17))
        and all(r[1] == "ATT-110-C" and r[2] == "PROTOCOL_FLAT_STRATA_V1" for r in e_rows[1:9])
        and all(r[1] == "ATT-110-E" and r[2] == "PROTOCOL_FLAT_STRATA_V2" for r in e_rows[9:17])
    )

    # Exact 5-branch MECE isomorphism vs V1/V2
    v1_mece = spec_b["frozen_design"]["mece_verdict_branches"]
    mece_v1_keys = list(v1_mece.keys())
    mece_v3_equiv = [MECE_BRANCHES[k]["equivalent_v1_branch_id"] for k in MECE_BRANCHES]
    mece_iso_ok = bool(
        mece_v3_equiv == mece_v1_keys
        and all(
            MECE_BRANCHES[k3]["scientific_verdict"] == v1_mece[MECE_BRANCHES[k3]["equivalent_v1_branch_id"]]["scientific_verdict"]
            and MECE_BRANCHES[k3]["condition"] == v1_mece[MECE_BRANCHES[k3]["equivalent_v1_branch_id"]]["condition"]
            for k3 in MECE_BRANCHES
        )
    )

    # Exact 3-knob SimConfig diff per arm vs ATT-110-D (map NC-3_0..NC-3_270 to ATT-110-D's NC-3)
    v2_arms_by_id = {a["arm_id"]: a for a in spec_d["frozen_design"]["arms"]}
    exp_3_fields = ["D_hill", "lith_trans_w", "n_steps"]
    arm_diff_audit = {}
    for arm in ARMS:
        aid = arm["arm_id"]
        v2_ref_id = "NC-3" if aid.startswith("NC-3_") else aid
        v2a = v2_arms_by_id[v2_ref_id]
        cfg_v3 = build_arm_cfg(arm)
        cfg_v2 = v2a["sim_config"]
        changed = sorted(k for k in set(cfg_v3) | set(cfg_v2) if cfg_v3.get(k) != cfg_v2.get(k))
        issues = validate_arm_cfg_against_cpp(cfg_v3, arm)
        arm_diff_audit[aid] = {
            "v2_reference_arm": v2_ref_id,
            "lith_order_match": arm["lith_order"] == v2a["lith_order"],
            "trial_index_v3": arm["trial_index"],
            "diff_keys_vs_FS_P1_match_v2": sorted(arm["diff_keys_vs_FS_P1"]) == sorted(v2a["diff_keys_vs_FS_P1"]),
            "changed_fields_vs_att110d": changed,
            "unchanged_field_count": 90 - len(changed),
            "exact_3knob_diff_match": (changed == exp_3_fields),
            "cfg_validation_issues": issues,
        }
        arm_diff_audit[aid]["pass"] = bool(
            arm_diff_audit[aid]["lith_order_match"]
            and arm_diff_audit[aid]["diff_keys_vs_FS_P1_match_v2"]
            and arm_diff_audit[aid]["exact_3knob_diff_match"]
            and len(issues) == 0
        )

    ok = bool(
        att110e_certified
        and thresholds_exact_lock_v1
        and thresholds_exact_lock_v2
        and csv_70_cols_match_v1_v2
        and att110e_csv_ok
        and mece_iso_ok
        and len(ARMS) == 11
        and all(v["pass"] for v in arm_diff_audit.values())
    )
    return {
        "att110e_outcome_certified": att110e_certified,
        "v1_13subgate_thresholds_exact_lock": thresholds_exact_lock_v1,
        "v2_13subgate_thresholds_exact_lock": thresholds_exact_lock_v2,
        "csv_70_cols_match_v1_v2": csv_70_cols_match_v1_v2,
        "att110e_16row_baseline_csv_ok": att110e_csv_ok,
        "mece_5branch_isomorphism_ok": mece_iso_ok,
        "arm_3knob_diff_audit": arm_diff_audit,
        "pass": ok,
    }


def check_review(pkg_dir, review_sha):
    if not review_sha or not HEX64.match(review_sha):
        raise GuardError("--require-review-sha256 missing or not 64 lowercase hex")
    p = Path(pkg_dir) / REVIEW_NAME
    if not p.is_file() or p.is_symlink():
        raise GuardError("independent readiness review file missing")
    if sha256_file(p) != review_sha:
        raise GuardError("review sha256 mismatch")
    lines = [ln.rstrip("\r") for ln in p.read_text(encoding="utf-8").split("\n")]
    verdict_lines = [ln.strip() for ln in lines if ln.strip().startswith("VERDICT:")]
    n_clear = sum(1 for ln in lines if ln == CLEAR_VERDICT_LINE)
    if n_clear != 1:
        raise GuardError("review must contain exactly one standalone line '%s' (found %d)" % (
            CLEAR_VERDICT_LINE, n_clear))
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
        raise GuardError("results/ already exists; refusing (0 retries)")
    check_review(pkg_dir, review_sha)
    man = check_manifest(pkg_dir, repo_root, manifest_sha)
    spec = strict_json_load(pkg_dir / SPEC_NAME)
    if spec.get("frozen_design") != json.loads(json.dumps(FROZEN)):
        raise GuardError("SPEC frozen_design differs from runner FROZEN")
    if spec.get("upstream_pin_groups") != json.loads(json.dumps(UPSTREAM_PIN_GROUPS)):
        raise GuardError("SPEC upstream_pin_groups differs from runner 278-pin tables")
    if not check_v1_v2_threshold_lock_and_fixd_diff(repo_root)["pass"]:
        raise GuardError("V1/V2 threshold lock / FIX-D 3-knob diff check failed")
    if not abi_check(repo_root)["pass"]:
        raise GuardError("ABI check failed")
    cpp_path = Path(repo_root) / UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"]
    if not verify_cpp_flat_strata_equations(cpp_path)["pass"]:
        raise GuardError("C++ flat-strata equations verification failed")
    if not check_firewall_and_ast()["pass"]:
        raise GuardError("Firewall F1..F5 / AST check failed")
    if sum(a["solver_calls"] for a in ARMS) > CAPS["max_solver_calls"]:
        raise GuardError("planned solver calls exceed cap")
    return man


def guard_selftest(repo_root):
    out = {}
    with tempfile.TemporaryDirectory(prefix="cp111b_guard_") as td:
        td = Path(td)
        (td / "results").mkdir()
        try:
            preflight_execute(td, repo_root, "0" * 64, "0" * 64)
            out["refuses_existing_results"] = False
        except GuardError as e:
            out["refuses_existing_results"] = "results/" in str(e)
        (td / "results").rmdir()
        try:
            check_review(td, "0" * 64)
            out["refuses_missing_review"] = False
        except GuardError:
            out["refuses_missing_review"] = True
        (td / REVIEW_NAME).write_text("# r\n" + HOLD_VERDICT_LINE + "\n", encoding="utf-8")
        try:
            check_review(td, sha256_file(td / REVIEW_NAME))
            out["refuses_standalone_hold_review"] = False
        except GuardError:
            out["refuses_standalone_hold_review"] = True
        (td / REVIEW_NAME).write_text(HOLD_VERDICT_LINE + "\n" + CLEAR_VERDICT_LINE + "\n", encoding="utf-8")
        try:
            check_review(td, sha256_file(td / REVIEW_NAME))
            out["refuses_hold_plus_clear_review"] = False
        except GuardError:
            out["refuses_hold_plus_clear_review"] = True
        (td / REVIEW_NAME).write_text("# r\n" + CLEAR_VERDICT_LINE + "\n" + CLEAR_VERDICT_LINE + "\n", encoding="utf-8")
        try:
            check_review(td, sha256_file(td / REVIEW_NAME))
            out["refuses_duplicate_clear_line"] = False
        except GuardError:
            out["refuses_duplicate_clear_line"] = True
        for tag, old_line in PRIOR_VERDICT_LINES:
            (td / REVIEW_NAME).write_text("# r\n" + old_line + "\n", encoding="utf-8")
            try:
                check_review(td, sha256_file(td / REVIEW_NAME))
                out["refuses_%s_verdict_line" % tag] = False
            except GuardError:
                out["refuses_%s_verdict_line" % tag] = True
        (td / REVIEW_NAME).write_text("# review\n" + CLEAR_VERDICT_LINE + "\n", encoding="utf-8")
        try:
            check_review(td, "f" * 64)
            out["refuses_wrong_review_sha"] = False
        except GuardError:
            out["refuses_wrong_review_sha"] = True
        try:
            out["accepts_clear_review"] = check_review(td, sha256_file(td / REVIEW_NAME))
        except GuardError:
            out["accepts_clear_review"] = False
        (td / MANIFEST_NAME).write_text("{}\n", encoding="utf-8")
        try:
            check_manifest(td, repo_root, "e" * 64)
            out["refuses_wrong_manifest_sha"] = False
        except GuardError:
            out["refuses_wrong_manifest_sha"] = True
    try:
        check_denylist(P3 + "/some_sealed_dir/x.npz")
        out["refuses_denylisted_path"] = False
    except GuardError:
        out["refuses_denylisted_path"] = True
    try:
        assert_firewall_zero_dem_ic(np.full((NY, NX), 500.0), np.zeros((NY, NX)), "s_1")
        out["refuses_non_pink_ic_firewall_f1"] = False
    except GuardError:
        out["refuses_non_pink_ic_firewall_f1"] = True
    b = SolverBudget(CAPS["max_solver_calls"])
    try:
        for _ in range(CAPS["max_solver_calls"] + 1):
            b.consume()
        out["refuses_twelfth_call"] = False
    except GuardError:
        out["refuses_twelfth_call"] = (b.used == CAPS["max_solver_calls"])
    return out


# ----------------------------------------------------------------------------------------
# Plotting (6-panel stratigraphic diagnostic plate & 8-arm suite summary; <= 3.5 MiB each)
# ----------------------------------------------------------------------------------------


def _mpl():
    if "MPLCONFIGDIR" not in os.environ:
        os.environ["MPLCONFIGDIR"] = tempfile.mkdtemp(prefix="cp111b_mpl_")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def hillshade(z, dx=DX, az_deg=315.0, alt_deg=45.0):
    gy, gx = np.gradient(z, dx)
    az, alt = math.radians(az_deg), math.radians(alt_deg)
    lx, ly, lz = math.sin(az) * math.cos(alt), math.cos(az) * math.cos(alt), math.sin(alt)
    nrm = np.sqrt(gx * gx + gy * gy + 1.0)
    return np.clip((-gx * lx - gy * ly + lz) / nrm, 0.0, 1.0)


def _fmt_opt(val, fmt="%.3f", na="n/a"):
    v = finite_or_none(val)
    return (fmt % v) if v is not None else na


def render_arm_6panel_plate(path, arm, rec, g1_eval):
    """Render dedicated 6-panel stratigraphic diagnostic PNG (<= 3.5 MiB, zero clipping/overlap):
      1. Shaded relief eta + drainage network (A >= 0.25 km^2) + A-A' transect
      2. Lagrangian exposed bedrock outcrop map (M_HARD vs M_SOFT vs transition + alluvium H >= 1.5 m)
      3. E-W stratigraphic cross-section A-A' (advected tilted contact z_c = -140 + w_cum, R, H)
      4. Trunk longitudinal river profile(s) with stratigraphic contact marker(s) & k_sn step
      5. Lithology-stratified slope-area (log10 S vs log10 A, hard vs soft)
      6. Hypsometric curve + x-band hard-vs-soft slope PDF (split sub-panels) + crisp G1..G7 footer."""
    plt = _mpl()
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D

    arrs = rec["_arrays"]
    eta = arrs["eta"]
    R = arrs["R"]
    H = arrs["H"]
    w_cum = arrs["w_cum"]
    hf = arrs["hard_frac"]
    cgrad = arrs["cgrad"]
    A_m2 = arrs["A_m2"]
    S_d8 = arrs["S_d8"]
    top_trunks = arrs["top_trunks_for_plot"]

    ext = [0.0, NX * DX / 1000.0, 0.0, NY * DY / 1000.0]
    xs_km = (np.arange(NX, dtype=np.float64) + 0.5) * DX / 1000.0
    ys_km = (np.arange(NY, dtype=np.float64) + 0.5) * DY / 1000.0
    y_mid_idx = NY // 2
    y_mid_km = ys_km[y_mid_idx]
    is_uniform = (arm["lith_order"] == "UNIFORM")
    is_inverted = (arm["lith_order"] == "SOFT_OVER_HARD")
    is_nc2 = (arm["arm_id"] == "NC-2")

    rel = rec["relief"]
    st = rec["stratigraphy"]
    sx = rec["slope_xband"]
    tr = rec["trunks"]
    dr = rec["drainage"]
    tl = rec["tilt"]
    hy = rec["hygiene"]
    cl = rec["solid_pore_closure"]
    da = rec["diffusion_substeps_audit"]
    sg = rec["steep_slope_guard"]
    diag = rec.get("diag") or {}

    ga = rec.get("gorge_alluvium_diagnostics") or {}
    footer = (
        "G1: ok=%s | clos=%s | PCG=%s/%d | 4nb>Sc=%d (>1.25:%d) | maxH=%s m   ||   "
        "G2: relief=%s m (p95-05:%s) | hard/soft=%.1f%%/%.1f%% (coreS=%.1f%%) | HI=%s\n"
        "G3: R_slp_xb=%s (H:%s S:%s) | trim_NC1=%s   ||   "
        "G4: n_tr=%d | R_ksn=%s (offlip:%s) | |dx_kz|=%s m | H_gorge=%s m\n"
        "G5: mu_tilt=%s | f_exit_W=%s | R_vec=%s   ||   "
        "G6: Delta_hf_rc=%s (exp. polarity)   ||   "
        "G7: E_iso=%s | flute=%s | beta2D=%s | Dd=%s | h=%s" % (
            "PASS" if g1_eval["pass"] else "FAIL",
            _fmt_opt(cl.get("rel_closure_err"), "%.2e"),
            str(da.get("total_diff_substeps")), da.get("pcg_iter_cap") or 0,
            sg["n_4nb_gt_Sc_eff"], sg["n_4nb_gt_1p25"], _fmt_opt(diag.get("max_H_final"), "%.2f"),
            _fmt_opt(rel.get("relief_max_min_m"), "%.1f"), _fmt_opt(rel.get("relief_p95_p05_m"), "%.1f"),
            100.0 * st["hard_exposed_frac"], 100.0 * st["soft_exposed_frac"],
            100.0 * (ga.get("core_1to4km_soft_exposed_frac") or 0.0),
            _fmt_opt(rel.get("hypsometric_integral"), "%.3f"),
            _fmt_opt(sx.get("R_slope_xband"), "%.3f"),
            _fmt_opt(sx.get("slope_med_hard_xband"), "%.3f"),
            _fmt_opt(sx.get("slope_med_soft_xband"), "%.3f"),
            _fmt_opt(rec.get("slope_xband_NC1_ridge_trimmed_companion"), "%.3f"),
            tr["n_qualifying_trunk_crossings"],
            _fmt_opt(rec.get("ksn_contact_step_ratio"), "%.3f"),
            _fmt_opt(tr.get("R_ksn_offlip_companion"), "%.3f"),
            _fmt_opt(rec.get("knickzone_contact_offset_m"), "%.1f"),
            _fmt_opt(ga.get("off_apron_med_H_exported_m"), "%.2f"),
            _fmt_opt(tl.get("mu_tilt"), "%+.3f"),
            _fmt_opt(tl.get("f_exit_W"), "%.3f"),
            _fmt_opt(tl.get("trunk_flow_resultant_R"), "%.3f"),
            _fmt_opt(st.get("Delta_hf_rc_exposure_polarity"), "%+.3f"),
            _fmt_opt(hy.get("E_grid_iso"), "%.3f"),
            _fmt_opt(hy.get("flute_4_8_excess"), "%.3f"),
            _fmt_opt(hy.get("psd_beta_2d_200_1000"), "%.2f"),
            _fmt_opt(dr.get("Dd_km_per_km2"), "%.2f"),
            _fmt_opt(dr.get("hack_h"), "%.3f"),
        )
    )

    def _draw(dpi):
        fig = plt.figure(figsize=(17.2, 11.4), facecolor="white")
        outer = fig.add_gridspec(2, 3, left=0.055, right=0.975, top=0.885, bottom=0.125, wspace=0.28, hspace=0.33)
        ax1 = fig.add_subplot(outer[0, 0])
        ax2 = fig.add_subplot(outer[0, 1])
        ax3 = fig.add_subplot(outer[0, 2])
        ax4 = fig.add_subplot(outer[1, 0])
        ax5 = fig.add_subplot(outer[1, 1])
        # Split Panel 6 cleanly into two non-overlapping sub-axes (Hypsometry | x-Band Slope PDF)
        sub6 = outer[1, 2].subgridspec(2, 1, hspace=0.46)
        ax6a = fig.add_subplot(sub6[0, 0])
        ax6b = fig.add_subplot(sub6[1, 0])

        # Banner + Title
        fig.text(0.5, 0.978, BANNER, ha="center", va="top", fontsize=8.8, fontweight="bold",
                 color="#7c1d1d", bbox=dict(boxstyle="round,pad=0.28", fc="#fff3f3", ec="#c97a7a", lw=0.8))
        fig.text(
            0.5, 0.935,
            "%s Arm %02d (T%02d): %s (%s) | %s | seed=%s | dt=%.0f yr (n=%d) | T=%.2f Myr | FIX-D (A3)" % (
                EXEC_ATTEMPT, arm["arm_num"], arm["trial_index"], arm["arm_id"], arm["arm_role"],
                arm["lith_order"], arm["seed_id"], arm["dt_yr"], arm["n_steps"], DURATION_YR / 1.0e6),
            ha="center", va="top", fontsize=11.5, fontweight="bold", color="#111111",
        )

        # Panel 1: Shaded relief eta + drainage network + A-A' transect
        vmin = float(np.percentile(eta[1:-1, 1:-1], 1.0))
        vmax = float(np.percentile(eta[1:-1, 1:-1], 99.5))
        if vmax <= vmin + 1e-6:
            vmax = vmin + 1.0
        im1 = ax1.imshow(eta, origin="lower", extent=ext, cmap="terrain", vmin=vmin, vmax=vmax)
        ax1.imshow(hillshade(eta), origin="lower", extent=ext, cmap="gray", alpha=0.35)
        ch010 = (A_m2 >= 0.10e6)
        ch025 = (A_m2 >= 0.25e6)
        if np.any(ch010):
            ax1.imshow(np.ma.masked_where(~ch010, np.ones_like(eta)), origin="lower", extent=ext,
                       cmap=ListedColormap(["#2b7bba"]), alpha=0.65)
        if np.any(ch025):
            ax1.imshow(np.ma.masked_where(~ch025, np.ones_like(eta)), origin="lower", extent=ext,
                       cmap=ListedColormap(["#00e5ff"]), alpha=0.95)
        ax1.axhline(y_mid_km, color="white", ls="--", lw=1.2, alpha=0.9)
        ax1.text(0.15, y_mid_km + 0.12, "A", color="white", fontsize=8.5, fontweight="bold",
                 bbox=dict(fc="#222222", alpha=0.65, pad=1.2, ec="none"))
        ax1.text(4.68, y_mid_km + 0.12, "A'", color="white", fontsize=8.5, fontweight="bold",
                 bbox=dict(fc="#222222", alpha=0.65, pad=1.2, ec="none"))
        if arm["U_tilt_grad_m_yr_per_km"] > 0.0:
            ax1.annotate("", xy=(0.65, 4.52), xytext=(1.95, 4.52),
                         arrowprops=dict(arrowstyle="->", color="#ffe066", lw=2.0))
            ax1.text(1.30, 4.65, "Down-tilt (W)", color="#ffe066", fontsize=7.8, ha="center", fontweight="bold",
                     bbox=dict(fc="#222222", alpha=0.6, pad=1.0, ec="none"))
        else:
            ax1.text(1.10, 4.58, "Zero Tilt", color="#ffe066", fontsize=7.8, ha="center", fontweight="bold",
                     bbox=dict(fc="#222222", alpha=0.6, pad=1.2, ec="none"))
        cb1 = fig.colorbar(im1, ax=ax1, fraction=0.044, pad=0.025)
        cb1.set_label("Elevation eta (m)", fontsize=8.0)
        cb1.ax.tick_params(labelsize=7.5)
        ax1.set_title("1. Shaded Relief & Channels (A>=0.25 km²)", fontsize=9.5, fontweight="bold")
        ax1.set_xlabel("x (km, W -> E)", fontsize=8.5)
        ax1.set_ylabel("y (km, S -> N)", fontsize=8.5)
        ax1.tick_params(labelsize=8.0)

        # Panel 2: Lagrangian exposed bedrock outcrop map + alluvium H >= 1.5 m
        if is_uniform:
            cls2 = np.zeros_like(eta, dtype=np.int32)
            ax2.imshow(cls2, origin="lower", extent=ext, cmap=ListedColormap(["#e8e0cf"]), vmin=0, vmax=2)
            if st["eta_c_virt_NC1_m"] is not None:
                ax2.contour(xs_km, ys_km, eta, levels=[st["eta_c_virt_NC1_m"]], colors=["#9b1d20"],
                            linestyles="--", linewidths=1.1)
            leg2 = [
                Patch(fc="#e8e0cf", ec="#666666", label="Uniform K_base"),
                Line2D([0], [0], color="#9b1d20", ls="--", lw=1.2, label="Virt. eta_c"),
                Patch(fc="#1f78b4", alpha=0.75, label="Alluv H>=1.5m"),
            ]
        else:
            cls2 = np.ones_like(eta, dtype=np.int32)  # 1 = transition
            cls2[hf <= SOFT_MASK_MAX] = 0
            cls2[hf >= HARD_MASK_MIN] = 2
            cmap2 = ListedColormap(["#f2e5c9", "#d6ad7a", "#8c4a1f"])
            ax2.imshow(cls2, origin="lower", extent=ext, cmap=cmap2, vmin=0, vmax=2)
            if np.min(hf) < 0.50 < np.max(hf):
                ax2.contour(xs_km, ys_km, hf, levels=[0.50], colors=["#9b1d20"], linewidths=0.9)
            leg2 = [
                Patch(fc="#8c4a1f", label="M_HARD (>=0.7)"),
                Patch(fc="#d6ad7a", label="Trans (0.3-0.7)"),
                Patch(fc="#f2e5c9", ec="#999999", label="M_SOFT (<=0.3)"),
                Patch(fc="#1f78b4", alpha=0.75, label="Alluv H>=1.5m"),
            ]
        alluv = (H >= 1.5)
        if np.any(alluv):
            ax2.imshow(np.ma.masked_where(~alluv, np.ones_like(eta)), origin="lower", extent=ext,
                       cmap=ListedColormap(["#1f78b4"]), alpha=0.75)
        ax2.axhline(y_mid_km, color="#111111", ls="--", lw=1.0, alpha=0.8)
        ax2.legend(handles=leg2, loc="upper right", fontsize=6.8, framealpha=0.88, borderpad=0.3, handlelength=1.2)
        ax2.set_title("2. Exposed Bedrock Outcrop & Alluvium", fontsize=9.5, fontweight="bold")
        ax2.set_xlabel("x (km, W -> E)", fontsize=8.5)
        ax2.set_ylabel("y (km, S -> N)", fontsize=8.5)
        ax2.tick_params(labelsize=8.0)

        # Panel 3: E-W Stratigraphic Cross-Section A-A' (interior contact avoids Dirichlet ring step)
        R_sec = R[y_mid_idx, :]
        eta_sec = eta[y_mid_idx, :]
        w_sec = w_cum[y_mid_idx, :]
        zc_int = CONTACT_ZETA_C_M + w_sec[1:-1]
        xs_int = xs_km[1:-1]
        R_int = R_sec[1:-1]
        z_bot = min(float(np.min(R_sec)) - 45.0, float(np.min(zc_int)) - 30.0, -50.0)
        z_data_max = max(float(np.max(eta_sec)), float(np.max(zc_int)), 20.0)
        z_top = z_data_max + max(50.0, 0.30 * (z_data_max - z_bot))
        if is_uniform:
            ax3.fill_between(xs_km, z_bot, R_sec, color="#e8e0cf", alpha=0.95, label="Uniform rock")
            if st["eta_c_virt_NC1_m"] is not None:
                ax3.axhline(st["eta_c_virt_NC1_m"], color="#9b1d20", ls="--", lw=1.0, label="Virt. eta_c")
        elif not is_inverted:
            ax3.fill_between(xs_int, z_bot, np.minimum(R_int, zc_int), color="#f2e5c9", alpha=0.95, label="Soft substratum")
            ax3.fill_between(xs_int, np.minimum(R_int, zc_int), R_int, where=(R_int > zc_int),
                             color="#8c4a1f", alpha=0.88, label="Hard caprock")
            ax3.plot(xs_int, zc_int, color="#9b1d20", ls="--", lw=1.2, label="Contact z_c(x)")
        else:
            ax3.fill_between(xs_int, z_bot, np.minimum(R_int, zc_int), color="#8c4a1f", alpha=0.88, label="Hard basement")
            ax3.fill_between(xs_int, np.minimum(R_int, zc_int), R_int, where=(R_int > zc_int),
                             color="#f2e5c9", alpha=0.95, label="Soft overburden")
            ax3.plot(xs_int, zc_int, color="#9b1d20", ls="--", lw=1.2, label="Contact z_c(x)")
        ax3.fill_between(xs_km, R_sec, eta_sec, where=(eta_sec > R_sec + 0.05), color="#1f78b4", alpha=0.85, label="Alluvium H")
        ax3.plot(xs_km, R_sec, color="#222222", lw=1.1, label="Bedrock R(x)")
        ax3.plot(xs_km, eta_sec, color="#006837", lw=1.2, label="Surface eta(x)")
        ax3.axhline(0.0, color="#666666", ls=":", lw=0.9, label="z0 = 0 m")
        ax3.set_xlim(0.0, 5.0)
        ax3.set_ylim(z_bot, z_top)
        ax3.legend(loc="upper left", fontsize=6.5, ncol=2, framealpha=0.90, borderpad=0.25, columnspacing=0.8)
        ax3.set_title("3. Stratigraphic Cross-Section A-A' (y=2.5 km)", fontsize=9.5, fontweight="bold")
        ax3.set_xlabel("x (km, W -> E)", fontsize=8.5)
        ax3.set_ylabel("Elevation (m)", fontsize=8.5)
        ax3.tick_params(labelsize=8.0)

        # Panel 4: Trunk Longitudinal Profiles & k_sn Contact Step
        if not top_trunks or is_nc2:
            ax4.text(0.5, 0.5, "No qualifying A >= 0.25 km² trunk\n(expected for NC-2 zero uplift)",
                     ha="center", va="center", transform=ax4.transAxes, fontsize=9.0, color="#555555")
            ax4.set_title("4. Trunk Profiles & Contact k_sn Step", fontsize=9.5, fontweight="bold")
            ax4.set_xlabel("Upstream distance s (km)", fontsize=8.5)
            ax4.set_ylabel("Elevation eta (m)", fontsize=8.5)
        else:
            colors_t = ["#1b4f72", "#2874a6", "#5499c7", "#7fb3d5", "#a9cce3"]
            for idx_t, tinfo in enumerate(top_trunks[:4]):
                pr = tinfo["_profile"]
                skm = pr["s_m"] / 1000.0
                lw_t = 1.8 if idx_t == 0 else 1.0
                ax4.plot(skm, pr["eta_m"], color=colors_t[idx_t], lw=lw_t,
                         label=("T1 (%.2f km²)" % tinfo["A_mouth_km2"]) if idx_t == 0 else ("T%d" % (idx_t + 1)))
                if tinfo["crossing"] is not None:
                    sc_km = tinfo["crossing"]["s_c_m"] / 1000.0
                    ax4.axvline(sc_km, color="#9b1d20", ls="--", lw=1.0 if idx_t == 0 else 0.6, alpha=0.85)
                    if idx_t == 0:
                        ax4.axvspan(max(0.0, sc_km - 0.45), max(0.0, sc_km - 0.15), color="#f2e5c9", alpha=0.45)
                        ax4.axvspan(sc_km, sc_km + 0.15, color="#d98850", alpha=0.35)
            # Twin axis: primary trunk local k_sn(s) (interior nodes k >= 1 to omit 1-cell boundary mouth face)
            pr0 = top_trunks[0]["_profile"]
            sl_p = slice(1, None) if pr0["s_m"].size > 2 else slice(None)
            ax4r = ax4.twinx()
            ksn_plot = pr0["ksn_m"][sl_p]
            ln_ksn, = ax4r.plot(pr0["s_m"][sl_p] / 1000.0, ksn_plot,
                                color="#c0392b", lw=1.1, alpha=0.80, ls="-.", label="T1 k_sn")
            ax4r.set_ylabel("Trunk 1 k_sn (m)", fontsize=8.0, color="#c0392b")
            ax4r.tick_params(axis="y", labelcolor="#c0392b", labelsize=7.5)
            # Dedicated top headroom on BOTH axes guarantees red k_sn spikes & eta curves NEVER touch legend!
            ylo4, yhi4 = ax4.get_ylim()
            ax4.set_ylim(ylo4, ylo4 + 1.32 * max(1.0, yhi4 - ylo4))
            ksn_max_v = float(np.max(ksn_plot)) if ksn_plot.size > 0 else 1.0
            ax4r.set_ylim(0.0, max(1.0, ksn_max_v) * 1.36)
            h1, l1 = ax4.get_legend_handles_labels()
            ax4r.legend(h1 + [ln_ksn], l1 + ["T1 k_sn"], loc="upper center",
                        bbox_to_anchor=(0.5, 0.995), fontsize=6.2, framealpha=0.92,
                        ncol=3, columnspacing=0.7, handlelength=1.4, borderpad=0.25)
            ax4.set_title("4. Trunk Profiles & k_sn Step (R=%s)" % _fmt_opt(rec.get("ksn_contact_step_ratio"), "%.2f"),
                          fontsize=9.5, fontweight="bold")
            ax4.set_xlabel("Upstream distance s (km)", fontsize=8.5)
            ax4.set_ylabel("Elevation eta (m)", fontsize=8.5)
            ax4.tick_params(labelsize=8.0)

        # Panel 5: Lithology-Stratified Slope-Area Scaling (log10 S vs log10 A)
        intr_mask = np.zeros((NY, NX), dtype=bool)
        intr_mask[1:-1, 1:-1] = True
        valid_sa = intr_mask & (A_m2 >= 625.0) & (S_d8 > 1e-4)
        if np.any(valid_sa):
            logA = np.log10(A_m2)
            logS = np.log10(np.maximum(S_d8, 1e-6))
            if is_uniform:
                sel_u = valid_sa
                ax5.scatter(logA[sel_u][::8], logS[sel_u][::8], s=4, c="#4a7c59", alpha=0.35, label="Uniform")
            else:
                sel_h = valid_sa & (hf >= HARD_MASK_MIN)
                sel_s = valid_sa & (hf <= SOFT_MASK_MAX)
                if np.any(sel_s):
                    ax5.scatter(logA[sel_s][::6], logS[sel_s][::6], s=4, c="#2a9d8f", alpha=0.30, label="M_SOFT")
                if np.any(sel_h):
                    ax5.scatter(logA[sel_h][::6], logS[sel_h][::6], s=4, c="#8c4a1f", alpha=0.30, label="M_HARD")
            # Theoretical FIX-D (A3) SPACE steady-state reference lines (ksn_soft=37.78 m, ksn_hard=226.67 m)
            xa_ref = np.linspace(4.0, 6.8, 50)
            ax5.plot(xa_ref, np.log10(37.7778) - 0.5 * xa_ref, color="#1d6f63", ls="--", lw=1.1, label="SPACE soft (38m)")
            if not is_uniform:
                ax5.plot(xa_ref, np.log10(226.6667) - 0.5 * xa_ref, color="#6e2c00", ls="--", lw=1.1, label="SPACE hard (227m)")
            ax5.set_xlim(2.7, 7.0)
            ax5.set_ylim(-3.6, 0.5)
            ax5.legend(loc="lower left", fontsize=6.6, framealpha=0.88, ncol=2)
        ax5.set_title("5. Stratified Slope-Area (theta=%s)" % _fmt_opt(dr.get("theta_all"), "%.2f"),
                      fontsize=9.5, fontweight="bold")
        ax5.set_xlabel("log10(A_D8 [m²])", fontsize=8.5)
        ax5.set_ylabel("log10(S_D8 [m/m])", fontsize=8.5)
        ax5.tick_params(labelsize=8.0)

        # Panel 6a: Hypsometric Curve (with faint labeled one-way Elder Creek context)
        zs_sorted = np.sort(eta[1:-1, 1:-1].ravel())[::-1]
        z_lo, z_hi = float(zs_sorted[-1]), float(zs_sorted[0])
        if z_hi > z_lo + 1e-9:
            qs = np.linspace(0.0, 1.0, 101)
            idx_q = np.clip((qs * (zs_sorted.size - 1)).astype(int), 0, zs_sorted.size - 1)
            h_norm = (zs_sorted[idx_q] - z_lo) / (z_hi - z_lo)
            ax6a.plot(qs, h_norm, color="#1b4f72", lw=1.6, label="Arm HI=%s" % _fmt_opt(rel.get("hypsometric_integral"), "%.3f"))
        ax6a.plot(
            ELDER_CREEK_ONE_WAY_CONTEXT["hypsometric_curve_a_over_A"],
            ELDER_CREEK_ONE_WAY_CONTEXT["hypsometric_curve_h_over_H"],
            color="#888888", ls=":", lw=1.0, label="Elder context (0.493)",
        )
        ax6a.set_xlim(0.0, 1.0)
        ax6a.set_ylim(0.0, 1.05)
        ax6a.legend(loc="upper right", fontsize=6.5, framealpha=0.85)
        ax6a.set_title("6a. Hypsometric Curve", fontsize=8.8, fontweight="bold")
        ax6a.set_xlabel("a / A", fontsize=7.8)
        ax6a.set_ylabel("h / H", fontsize=7.8)
        ax6a.tick_params(labelsize=7.5)

        # Panel 6b: x-Band Hard vs Soft Slope PDF
        mu_m = arrs["mask_upper_slope"]
        ml_m = arrs["mask_lower_slope"]
        if (not np.any(mu_m)) and (not np.any(ml_m)):
            ax6b.text(0.5, 0.5, "No incised cliff/substratum cells\n(expected for NC-2 zero uplift)",
                      ha="center", va="center", transform=ax6b.transAxes, fontsize=7.6, color="#555555")
        else:
            s_max_p = max(0.05, float(np.percentile(cgrad[1:-1, 1:-1], 99.0)) * 1.15)
            bins_s = np.linspace(0.0, min(2.0, s_max_p), 36)
            if np.any(ml_m):
                ax6b.hist(cgrad[ml_m], bins=bins_s, density=True, histtype="stepfilled",
                          color="#2a9d8f", alpha=0.45, ec="#1d6f63", lw=1.0,
                          label="Soft/Lower" if not is_uniform else "Lower virt.")
            if np.any(mu_m):
                ax6b.hist(cgrad[mu_m], bins=bins_s, density=True, histtype="stepfilled",
                          color="#8c4a1f", alpha=0.45, ec="#5d2c0d", lw=1.0,
                          label="Hard_inc" if not is_uniform else "Upper virt.")
            if ax6b.get_legend_handles_labels()[0]:
                ylo6, yhi6 = ax6b.get_ylim()
                ax6b.set_ylim(ylo6, yhi6 * 1.28)
                ax6b.legend(loc="upper right", fontsize=6.5, framealpha=0.88)
        ax6b.set_title("6b. Slope PDF (R_xband=%s)" % _fmt_opt(sx.get("R_slope_xband"), "%.2f"),
                       fontsize=8.8, fontweight="bold")
        ax6b.set_xlabel("Central slope |grad eta| (m/m)", fontsize=7.8)
        ax6b.set_ylabel("Density", fontsize=7.8)
        ax6b.tick_params(labelsize=7.5)

        # Monospace Footer
        fig.text(
            0.055, 0.014, footer, ha="left", va="bottom",
            family="monospace", fontsize=7.5, color="#1a1a1a",
            bbox=dict(boxstyle="round,pad=0.35", fc="#f7f8fa", ec="#c5ccd6", lw=0.7),
        )
        fig.savefig(path, dpi=dpi)
        plt.close(fig)
        return Path(path).stat().st_size

    sz = None
    for dpi in (150, 130, 110, 95):
        sz = _draw(dpi)
        if sz <= CAPS["png_bytes_each"]:
            break
    os.chmod(path, 0o644)
    return sz


def render_suite_summary_png(path, arm_records, eval_res):
    """Render compact 11-arm V3 suite comparison PNG (<= 3.5 MiB, ZERO Elder Creek RMSE axis!).
    Shows all 11 arms including the 4-arm C_4 NC-3 orbit and C_4 equivariance telemetry."""
    plt = _mpl()
    by_id = {r["arm_id"]: r for r in arm_records}
    ids = [a["arm_id"] for a in ARMS]
    x = np.arange(len(ids))
    palette = [
        "#1f5a8c", "#3b7fb6", "#6aa4d6",  # FS-P1..P3
        "#7f8c8d", "#b2bec3",             # NC-1, NC-2
        "#d35400", "#e67e22", "#f39c12", "#f5b041",  # NC-3 C_4 orbit (0, 90, 180, 270)
        "#8e44ad", "#16a085",             # NC-4, FS-DT
    ]

    def _vals(fn):
        out = []
        for aid in ids:
            r = by_id.get(aid)
            v = fn(r) if (r is not None and r.get("comparable")) else None
            out.append(0.0 if v is None else float(v))
        return out

    def _mask_none(fn):
        return [((by_id.get(aid) is None) or (not by_id[aid].get("comparable")) or (fn(by_id[aid]) is None)) for aid in ids]

    def _draw(dpi):
        fig, axs = plt.subplots(2, 4, figsize=(18.4, 10.0), facecolor="white")
        fig.subplots_adjust(left=0.050, right=0.985, top=0.862, bottom=0.160, wspace=0.26, hspace=0.45)
        fig.text(0.5, 0.976, BANNER, ha="center", va="top", fontsize=8.8, fontweight="bold",
                 color="#7c1d1d", bbox=dict(boxstyle="round,pad=0.28", fc="#fff3f3", ec="#c97a7a", lw=0.8))
        fig.text(
            0.5, 0.931,
            "ATT-111-C 11-Arm Controlled Matrix Summary (PROTOCOL_FLAT_STRATA_V3, FIX-D / A3)  |  Verdict: %s (%s)" % (
                eval_res["verdict"], eval_res["branch_id"]),
            ha="center", va="top", fontsize=11.0, fontweight="bold", color="#111111",
        )

        # 1. Total Relief
        ax = axs[0, 0]
        v1 = _vals(lambda r: (r.get("relief") or {}).get("relief_max_min_m"))
        ax.bar(x, v1, color=palette, width=0.68)
        ax.axhline(200.0, color="#196f3d", ls="--", lw=1.1, label="G2 >= 200 m")
        ax.axhline(5.0, color="#922b21", ls=":", lw=1.0, label="NC-2 <= 5 m")
        ax.set_ylim(0.0, max(260.0, max(v1) * 1.32))
        ax.set_title("1. Total Relief (m)", fontsize=9.2, fontweight="bold")
        ax.legend(loc="upper right", fontsize=6.4, framealpha=0.90)

        # 2. Exposed Hard / Soft Fraction
        ax = axs[0, 1]
        vh = _vals(lambda r: (r.get("stratigraphy") or {}).get("hard_exposed_frac"))
        vs = _vals(lambda r: (r.get("stratigraphy") or {}).get("soft_exposed_frac"))
        ax.bar(x - 0.18, vh, width=0.36, color="#8c4a1f", label="Hard frac")
        ax.bar(x + 0.18, vs, width=0.36, color="#2a9d8f", label="Soft frac")
        ax.axhspan(0.15, 0.85, color="#e8f8f5", alpha=0.45, zorder=0)
        ax.axhline(0.15, color="#196f3d", ls="--", lw=0.8)
        ax.axhline(0.85, color="#196f3d", ls="--", lw=0.8)
        ax.set_ylim(0.0, 1.32)
        ax.set_title("2. Exposed Hard / Soft Frac", fontsize=9.2, fontweight="bold")
        ax.legend(loc="upper right", fontsize=6.4, ncol=2, framealpha=0.90)

        # 3. x-Band Slope Ratio
        ax = axs[0, 2]
        v3 = _vals(lambda r: (r.get("slope_xband") or {}).get("R_slope_xband"))
        ax.bar(x, v3, color=palette, width=0.68)
        ax.axhline(1.25, color="#196f3d", ls="--", lw=1.1, label="G3 >= 1.25")
        ax.axhline(1.10, color="#922b21", ls=":", lw=1.0, label="NC-1 <= 1.10")
        ax.set_ylim(0.0, max(1.65, max(v3) * 1.32))
        ax.set_title("3. x-Band Slope Ratio R_slope", fontsize=9.2, fontweight="bold")
        ax.legend(loc="upper left", fontsize=6.4, framealpha=0.90)

        # 4. Contact k_sn Step + Off-Lip Companion
        ax = axs[0, 3]
        v4 = _vals(lambda r: r.get("ksn_contact_step_ratio"))
        v4o = _vals(lambda r: (r.get("trunks") or {}).get("R_ksn_offlip_companion"))
        m4o = _mask_none(lambda r: (r.get("trunks") or {}).get("R_ksn_offlip_companion"))
        ax.bar(x, v4, color=palette, width=0.62, label="G4 lip R_ksn")
        xs_o = [xi for xi, mn in zip(x, m4o) if not mn]
        ys_o = [yi for yi, mn in zip(v4o, m4o) if not mn]
        if xs_o:
            ax.scatter(xs_o, ys_o, color="#111111", marker="D", s=20, zorder=5, label="Off-lip comp.")
        ax.axhline(1.50, color="#196f3d", ls="--", lw=1.1, label="G4 >= 1.50")
        ax.axhspan(0.85, 1.15, color="#fdebd0", alpha=0.55, zorder=0, label="NC-1 [0.85,1.15]")
        ymax4 = max([2.2] + v4 + ys_o)
        ax.set_ylim(0.0, ymax4 * 1.38)
        ax.set_title("4. Contact k_sn Step (G4)", fontsize=9.2, fontweight="bold")
        ax.legend(loc="upper right", fontsize=5.9, ncol=2, framealpha=0.90)

        # 5. Spatial Tilt Alignment + C_4 NC-3 Orbit
        ax = axs[1, 0]
        v5f = _vals(lambda r: (r.get("tilt") or {}).get("f_exit_W"))
        v5m = _vals(lambda r: (r.get("tilt") or {}).get("mu_tilt"))
        ax.bar(x - 0.18, v5f, width=0.36, color="#2471a3", label="f_exit_W")
        ax.bar(x + 0.18, v5m, width=0.36, color="#d68910", label="mu_tilt")
        ax.axhline(0.35, color="#2471a3", ls="--", lw=0.9)
        ax.axhline(0.20, color="#d68910", ls="--", lw=0.9)
        ax.axhline(0.0, color="#555555", lw=0.7)
        ax.axvspan(4.5, 8.5, color="#fef5e7", alpha=0.6, zorder=0)
        ymin5 = min(-0.20, min(v5m) * 1.25)
        ymax5 = max(0.65, max(v5f + v5m) * 1.34)
        ax.set_ylim(ymin5, ymax5)
        ax.set_title("5. Tilt Alignment & C_4 Orbit", fontsize=9.2, fontweight="bold")
        ax.legend(loc="upper right", fontsize=6.4, ncol=2, framealpha=0.90)

        # 6. Stratigraphic Polarity (HI & Delta_hf_rc)
        ax = axs[1, 1]
        v6h = _vals(lambda r: (r.get("relief") or {}).get("hypsometric_integral"))
        v6d = _vals(lambda r: (r.get("stratigraphy") or {}).get("Delta_hf_rc_exposure_polarity"))
        ax.bar(x - 0.18, v6h, width=0.36, color="#1e8449", label="HI")
        ax.bar(x + 0.18, v6d, width=0.36, color="#7d3c98", label="Delta_hf_rc")
        ax.axhline(0.25, color="#7d3c98", ls="--", lw=0.8)
        ax.axhline(-0.25, color="#7d3c98", ls="--", lw=0.8)
        ax.axhline(0.0, color="#555555", lw=0.7)
        ymin6 = min(-0.40, min(v6d) * 1.25)
        ymax6 = max(0.75, max(v6h + v6d) * 1.38)
        ax.set_ylim(ymin6, ymax6)
        ax.set_title("6. Polarity (HI & Delta_hf_rc)", fontsize=9.2, fontweight="bold")
        ax.legend(loc="upper right", fontsize=6.4, ncol=2, framealpha=0.90)

        # 7. Anti-Fluting Hygiene (flute_4_8_excess)
        ax = axs[1, 2]
        v7 = _vals(lambda r: (r.get("hygiene") or {}).get("flute_4_8_excess"))
        ax.bar(x, v7, color=palette, width=0.68)
        ax.axhline(2.00, color="#922b21", ls="--", lw=1.1, label="G7 <= 2.00")
        ax.axhline(1.00, color="#777777", ls=":", lw=0.8, label="k^-4 ref (~1.0)")
        ax.set_ylim(0.0, max(2.45, max(v7) * 1.32))
        ax.set_title("7. Anti-Fluting flute_4_8_excess", fontsize=9.2, fontweight="bold")
        ax.legend(loc="upper right", fontsize=6.4, framealpha=0.90)

        # 8. Anti-Striping Hygiene (E_grid_iso — ALL 4 C_4 NC-3 arms individually gated!)
        ax = axs[1, 3]
        v8 = _vals(lambda r: (r.get("hygiene") or {}).get("E_grid_iso"))
        ax.bar(x, v8, color=palette, width=0.68)
        ax.axhline(1.50, color="#922b21", ls="--", lw=1.1, label="G7 <= 1.50")
        ax.axhline(1.00, color="#777777", ls=":", lw=0.8, label="Isotropic 1.0")
        ax.set_ylim(0.0, max(1.90, max(v8) * 1.32))
        ax.set_title("8. Anti-Striping E_grid_iso", fontsize=9.2, fontweight="bold")
        ax.legend(loc="upper right", fontsize=6.4, framealpha=0.90)

        for ax_i in axs.ravel():
            ax_i.set_xticks(x)
            ax_i.set_xticklabels(ids, rotation=38, ha="right", fontsize=7.0)
            ax_i.tick_params(axis="y", labelsize=7.8)
            ax_i.grid(axis="y", alpha=0.25, ls=":")

        sg = eval_res["subgates"]
        c4g = eval_res["gates"]["G5_tilt_and_nc3"]["G5_nc3_C4_orbit"]
        cv_g = eval_res["gates"]["G7_hygiene_multiseed_and_dt"]["multiseed_CV"]
        dt_g = eval_res["gates"]["G7_hygiene_multiseed_and_dt"]["FS_DT_drift"]
        cv_vals = [v["cv_sample_ddof1"] for v in cv_g.values() if v.get("cv_sample_ddof1") is not None]
        dt_vals = [v["rel_drift"] for v in dt_g.values() if v.get("rel_drift") is not None]
        max_cv_s = ("%.2f%%" % (100.0 * max(cv_vals))) if cv_vals else "n/a"
        max_dt_s = ("%.2f%%" % (100.0 * max(dt_vals))) if dt_vals else "n/a"
        sg_items = list(sg.items())
        sub_l1 = "  |  ".join("%s=%s" % (k, "PASS" if v else "FAIL") for k, v in sg_items[:7])
        sub_l2 = "  |  ".join("%s=%s" % (k, "PASS" if v else "FAIL") for k, v in sg_items[7:])
        foot = (
            "Subgates (1-7):  %s\n"
            "Subgates (8-13): %s\n"
            "NC-3 C_4 Orbit: mean_mu=%s (<=0.10) | mean_fW=%s ([0.18,0.32]) | max_C4_equiv_err=%s (<=0.02)\n"
            "Reproducibility: max 3-seed CV = %s (<10%%)  |  max FS-DT rel drift = %s (<10%%)  |  "
            "Firewall F1..F5: ZERO Elder Creek DEM / ZERO RMSE / ZERO F1"
            % (
                sub_l1, sub_l2,
                _fmt_opt(c4g.get("mean_C4_mu_tilt"), "%+.4f"),
                _fmt_opt(c4g.get("mean_C4_f_exit_W"), "%.4f"),
                _fmt_opt(c4g.get("c4_equiv_max_err"), "%.4f"),
                max_cv_s, max_dt_s,
            )
        )
        fig.text(
            0.050, 0.010, foot, ha="left", va="bottom",
            family="monospace", fontsize=7.2, color="#1a1a1a",
            bbox=dict(boxstyle="round,pad=0.32", fc="#f7f8fa", ec="#c5ccd6", lw=0.7),
        )
        fig.savefig(path, dpi=dpi)
        plt.close(fig)
        return Path(path).stat().st_size

    sz = None
    for dpi in (150, 130, 110, 95):
        sz = _draw(dpi)
        if sz <= CAPS["png_bytes_each"]:
            break
    os.chmod(path, 0o644)
    return sz


def render_cumulative_27trial_trend_png(path, all_27_csv_rows, eval_res):
    """Render 13th PNG: phone-readable 2x3 portrait cumulative 27-trial simple line chart
    (modeled directly on approved R2 chart 1b1e8965...) across T1-8 (FIX-B), T9-16 (FIX-C), T17-27 (FIX-D).
    Strict Firewall F2/F4/F5: ZERO Elder Creek RMSE/F1 axes!"""
    plt = _mpl()
    from matplotlib.lines import Line2D

    def _f(row, col):
        v = row.get(col)
        if v is None or v == "":
            return None
        try:
            fv = float(v)
            return fv if math.isfinite(fv) else None
        except Exception:
            return None

    # Group trials by semantic role for clean phone-readable line series across 3 phases
    def _series_points(col):
        groups = {
            "primary": [],   # FS-P1..P3
            "fs_dt": [],     # FS-DT
            "nc1": [],       # NC-1
            "nc2": [],       # NC-2
            "nc3": [],       # NC-3 & NC-3_0..NC-3_270
            "nc4": [],       # NC-4
        }
        for r in all_27_csv_rows:
            t = int(r["trial_index"])
            aid = r["arm_id"]
            val = _f(r, col)
            if val is None:
                continue
            if aid in ("FS-P1", "FS-P2", "FS-P3"):
                groups["primary"].append((t, val))
            elif aid == "FS-DT":
                groups["fs_dt"].append((t, val))
            elif aid == "NC-1":
                groups["nc1"].append((t, val))
            elif aid == "NC-2":
                groups["nc2"].append((t, val))
            elif aid == "NC-3" or aid.startswith("NC-3_"):
                groups["nc3"].append((t, val))
            elif aid == "NC-4":
                groups["nc4"].append((t, val))
        return groups

    styles = {
        "primary": dict(color="#1f5a8c", marker="o", ls="-", lw=2.0, ms=5.8, zorder=5),
        "fs_dt":   dict(color="#138d75", marker="D", ls=":", lw=1.7, ms=5.5, zorder=6),
        "nc1":     dict(color="#5d6d7e", marker="s", ls="--", lw=1.4, ms=5.0, zorder=4),
        "nc2":     dict(color="#d68910", marker="v", ls="--", lw=1.4, ms=5.2, zorder=4),
        "nc3":     dict(color="#d35400", marker="+", ls="-.", lw=1.5, ms=7.2, mew=1.8, zorder=5),
        "nc4":     dict(color="#7d3c98", marker="^", ls=":", lw=1.5, ms=5.6, zorder=4),
    }

    def _plot_series(ax, col, skip_keys=()):
        g = _series_points(col)
        # Connect contiguous phases cleanly (within-phase solid/dashed, across-phase subtle bridge)
        for k, pts in g.items():
            if k in skip_keys or not pts:
                continue
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            st = styles[k]
            if k == "primary":
                # Solid within each 3-seed cluster, light bridge between phases
                for p0, p1 in ((1, 3), (9, 11), (17, 19)):
                    seg = [(tx, ty) for tx, ty in pts if p0 <= tx <= p1]
                    if seg:
                        ax.plot([p[0] for p in seg], [p[1] for p in seg], **st)
                ax.plot(xs, ys, color=st["color"], ls="--", lw=0.9, alpha=0.45, zorder=3)
            elif k == "nc3":
                # Plot C_4 cluster as connected orange cross segment + bridge from T6 & T14
                ax.plot(xs, ys, color=st["color"], ls="-.", lw=1.1, alpha=0.55, zorder=3)
                ax.plot(xs, ys, color=st["color"], marker="+", ls="None", ms=7.5, mew=2.0, zorder=6)
            else:
                ax.plot(xs, ys, **st)
        return g

    def _decorate(ax, title, ylabel):
        ax.axvline(8.5, color="#555555", ls="--", lw=1.2, alpha=0.75)
        ax.axvline(16.5, color="#555555", ls="--", lw=1.2, alpha=0.75)
        ax.set_xlim(0.3, 27.7)
        ax.set_xticks([1, 4, 8, 12, 16, 20, 24, 27])
        ax.tick_params(axis="both", labelsize=8.6)
        ax.grid(True, axis="y", alpha=0.28, ls=":")
        ax.set_xlabel("Trial Number (1-27)", fontsize=9.2, fontweight="bold")
        ax.set_ylabel(ylabel, fontsize=9.2, fontweight="bold")
        ax.set_title(title, fontsize=10.6, fontweight="bold", pad=16)
        # Crisp phase headers directly above each panel
        ax.text(4.5 / 28.0, 1.02, "FIX-B (T1-8)", transform=ax.transAxes, ha="center", va="bottom",
                fontsize=7.6, fontweight="bold", color="#444444")
        ax.text(12.5 / 28.0, 1.02, "FIX-C (T9-16)", transform=ax.transAxes, ha="center", va="bottom",
                fontsize=7.6, fontweight="bold", color="#1f5a8c")
        ax.text(22.0 / 28.0, 1.02, "FIX-D (T17-27)", transform=ax.transAxes, ha="center", va="bottom",
                fontsize=7.6, fontweight="bold", color="#145a32")

    pill = dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.84)

    def _draw(dpi):
        fig, axs = plt.subplots(3, 2, figsize=(11.6, 14.8), facecolor="white")
        fig.subplots_adjust(left=0.085, right=0.975, top=0.842, bottom=0.090, wspace=0.24, hspace=0.40)

        # Verbatim mandatory F4 banner + subtitle
        fig.text(0.5, 0.978, BANNER, ha="center", va="top", fontsize=7.9, fontweight="bold",
                 color="#7c1d1d", bbox=dict(boxstyle="round,pad=0.32", fc="#fff3f3", ec="#c97a7a", lw=1.0))
        fig.text(
            0.5, 0.946,
            "CP110/CP111 Cumulative Synthetic Flat-Strata Metrics (Trials 1-27)  |  41-Trial Elder Creek CSV Untouched",
            ha="center", va="top", fontsize=10.4, fontweight="bold", color="#1a1a1a",
        )

        # Shared clean 2-row top legend
        leg_handles = [
            Line2D([0], [0], color="#1f5a8c", marker="o", lw=2.0, ms=6.0, label="Primary FS-P1..P3 (T1-3, T9-11, T17-19)"),
            Line2D([0], [0], color="#5d6d7e", marker="s", ls="--", lw=1.4, ms=5.2, label="NC-1 Uniform (T4, T12, T20)"),
            Line2D([0], [0], color="#d35400", marker="+", ls="-.", lw=1.5, ms=7.2, mew=1.8, label="NC-3 No-Tilt / C_4 Orbit (T6, T14, T22-25)"),
            Line2D([0], [0], color="#138d75", marker="D", ls=":", lw=1.7, ms=5.5, label="FS-DT dt/2 (T8, T16, T27)"),
            Line2D([0], [0], color="#d68910", marker="v", ls="--", lw=1.4, ms=5.2, label="NC-2 Zero Uplift (T5, T13, T21)"),
            Line2D([0], [0], color="#7d3c98", marker="^", ls=":", lw=1.5, ms=5.6, label="NC-4 Inverted Strata (T7, T15, T26)"),
        ]
        fig.legend(handles=leg_handles, loc="upper center", bbox_to_anchor=(0.5, 0.922),
                   ncol=2, fontsize=8.4, frameon=True, framealpha=0.95, edgecolor="#cccccc",
                   columnspacing=1.4, handlelength=2.2)

        # Panel 1: Total Relief (m)
        ax = axs[0, 0]
        g1 = _plot_series(ax, "relief_max_min_m")
        ax.axhline(200.0, color="#196f3d", ls="--", lw=1.4)
        ax.axhline(5.0, color="#922b21", ls=":", lw=1.1)
        all_y1 = [p[1] for pts in g1.values() for p in pts]
        ax.set_ylim(-20.0, max([560.0] + all_y1) * 1.15)
        ax.text(1.0, 214.0, "G2 >= 200 m", color="#196f3d", fontsize=7.8, fontweight="bold", bbox=pill)
        ax.text(21.0, 24.0, "NC-2 <= 5 m", color="#922b21", fontsize=7.8, fontweight="bold", bbox=pill)
        _decorate(ax, "1. Total Relief (m)", "Relief (m)")

        # Panel 2: Soft Bedrock Exposed Fraction
        ax = axs[0, 1]
        _plot_series(ax, "soft_exposed_frac")
        ax.axhspan(0.15, 0.85, color="#e8f8f5", alpha=0.55, zorder=0)
        ax.axhline(0.15, color="#196f3d", ls="--", lw=1.3)
        ax.axhline(0.85, color="#196f3d", ls="--", lw=1.3)
        ax.set_ylim(-0.06, 1.14)
        ax.text(17.2, 0.88, "G2 [0.15, 0.85]", color="#196f3d", fontsize=7.8, fontweight="bold", bbox=pill)
        _decorate(ax, "2. Soft Bedrock Exposed Fraction", "Soft Exposed Fraction")

        # Panel 3: Hard/Soft x-Band Slope Ratio (log scale)
        ax = axs[1, 0]
        g3 = _plot_series(ax, "hard_soft_slope_ratio_xband", skip_keys=("nc2",))
        ax.axhline(1.25, color="#196f3d", ls="--", lw=1.4)
        ax.axhline(1.10, color="#555555", ls=":", lw=1.2)
        ax.set_yscale("log")
        all_y3 = [p[1] for pts in g3.values() for p in pts if p[1] > 0]
        ax.set_ylim(0.28, max([6.5] + all_y3) * 1.35)
        ax.set_yticks([0.5, 1.0, 1.25, 2.0, 5.0])
        ax.set_yticklabels(["0.5", "1.0", "1.25", "2.0", "5.0"])
        ax.text(1.0, 1.40, "G3 >= 1.25", color="#196f3d", fontsize=7.8, fontweight="bold", bbox=pill)
        ax.text(17.2, 0.88, "NC-1 <= 1.10", color="#444444", fontsize=7.6, fontweight="bold", bbox=pill)
        _decorate(ax, "3. Hard/Soft x-Band Slope Ratio (R_slope)", "R_slope (log scale)")

        # Panel 4: Contact k_sn Step Ratio (G4)
        ax = axs[1, 1]
        g4 = _plot_series(ax, "ksn_contact_step_ratio", skip_keys=("nc2",))
        ax.axhspan(0.85, 1.15, color="#fdebd0", alpha=0.60, zorder=0)
        ax.axhline(1.50, color="#196f3d", ls="--", lw=1.4)
        all_y4 = [p[1] for pts in g4.values() for p in pts]
        ax.set_ylim(0.0, max([4.2] + all_y4) * 1.18)
        ax.text(1.0, 1.66, "G4 >= 1.50", color="#196f3d", fontsize=7.8, fontweight="bold", bbox=pill)
        ax.text(1.0, 0.54, "NC-1 [0.85, 1.15]", color="#9c640c", fontsize=7.6, fontweight="bold", bbox=pill)
        _decorate(ax, "4. Contact k_sn Step Ratio (R_ksn)", "R_ksn")

        # Panel 5: Down-Tilt Drainage Alignment (mu_tilt) + C_4 Mean
        ax = axs[2, 0]
        g5 = _plot_series(ax, "trunk_flow_cos_downtilt")
        ax.axhspan(-0.10, 0.10, color="#fdebd0", alpha=0.60, zorder=0)
        ax.axhline(0.20, color="#196f3d", ls="--", lw=1.4)
        ax.axhline(0.10, color="#d35400", ls=":", lw=1.0)
        ax.axhline(-0.10, color="#d35400", ls=":", lw=1.0)
        c4g = eval_res["gates"]["G5_tilt_and_nc3"]["G5_nc3_C4_orbit"]
        if c4g.get("mean_C4_mu_tilt") is not None:
            ax.scatter([23.5], [c4g["mean_C4_mu_tilt"]], color="#922b21", marker="*", s=110, zorder=8,
                       label="C_4 mean")
        all_y5 = [p[1] for pts in g5.values() for p in pts]
        ax.set_ylim(min([-0.26] + all_y5) - 0.10, max([0.92] + all_y5) * 1.12)
        ax.text(1.0, 0.24, "G5 >= 0.20", color="#196f3d", fontsize=7.8, fontweight="bold", bbox=pill)
        ax.text(1.0, -0.22, "NC-3 [-0.10, +0.10] (* = C_4 mean)", color="#b94a00", fontsize=7.5, fontweight="bold", bbox=pill)
        _decorate(ax, "5. Down-Tilt Drainage Alignment (mu_tilt)", "mu_tilt")

        # Panel 6: Anti-Striping Grid Isotropy (E_grid_iso)
        ax = axs[2, 1]
        g6 = _plot_series(ax, "E_grid_iso", skip_keys=("nc2",))
        all_y6 = [p[1] for pts in g6.values() for p in pts]
        ymax6 = max([1.80] + all_y6) * 1.15
        ax.axhspan(1.50, ymax6, color="#fadbd8", alpha=0.45, zorder=0)
        ax.axhline(1.50, color="#c0392b", ls="--", lw=1.5)
        ax.axhline(1.00, color="#777777", ls=":", lw=1.0)
        ax.set_ylim(0.85, ymax6)
        ax.text(1.0, 1.57, "G7 ceiling <= 1.50", color="#922b21", fontsize=7.8, fontweight="bold", bbox=pill)
        ax.text(1.0, 0.90, "Isotropic = 1.00", color="#555555", fontsize=7.6, bbox=pill)
        _decorate(ax, "6. Anti-Striping Grid Isotropy (E_grid_iso)", "E_grid_iso")

        v3_n_pass = sum(1 for v in (eval_res.get("subgates") or {}).values() if v)
        foot = (
            "ATT-110-C (FIX-B, T1-8): 9/13 PASS  |  ATT-110-E (FIX-C M7, T9-16): 10/13 PASS (ALL 6/6 G1-G6 PASS)\n"
            "ATT-111-C (FIX-D A3, T17-27, V1/V2-locked gates + C_4 NC-3): %d/13 PASS  |  Verdict: %s (%s)\n"
            "Cumulative Ledger: 27 rows x 70 cols (cp110_flat_strata_benchmark_trend.csv)  |  ZERO Elder Creek DEM / RMSE / F1"
            % (v3_n_pass, eval_res["verdict"], eval_res["branch_id"])
        )
        fig.text(
            0.5, 0.012, foot, ha="center", va="bottom",
            family="monospace", fontsize=7.6, color="#1a1a1a",
            bbox=dict(boxstyle="round,pad=0.35", fc="#f7f8fa", ec="#c5ccd6", lw=0.8),
        )
        fig.savefig(path, dpi=dpi)
        plt.close(fig)
        return Path(path).stat().st_size

    sz = None
    for dpi in (150, 130, 110, 95):
        sz = _draw(dpi)
        if sz <= CAPS["png_bytes_each"]:
            break
    os.chmod(path, 0o644)
    return sz


# ----------------------------------------------------------------------------------------
# Execution orchestrator (ATT-111-C, 11 offline arms -> cumulative 27-row ledger & 13 PNGs)
# ----------------------------------------------------------------------------------------


def _write_bytes(path, data):
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)


def _write_csv_rows(path, cols, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in cols})
    os.chmod(path, 0o644)


def _append_csv(path, cols, row):
    new = not Path(path).exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if new:
            w.writeheader()
        w.writerow({c: ("" if row.get(c) is None else row.get(c)) for c in cols})
    os.chmod(path, 0o644)


def _dir_bytes(d):
    return sum(p.stat().st_size for p in Path(d).iterdir() if p.is_file())


def _build_csv_row(arm, cfgv, rec, g1_eval, suite_pass, verdict_str):
    diag = rec.get("diag") if isinstance(rec.get("diag"), dict) else {}
    cl = rec.get("solid_pore_closure") or {}
    da = rec.get("diffusion_substeps_audit") or {}
    sg = rec.get("steep_slope_guard") or {}
    rel = rec.get("relief") or {}
    st = rec.get("stratigraphy") or {}
    sx = rec.get("slope_xband") or {}
    dr = rec.get("drainage") or {}
    tl = rec.get("tilt") or {}
    hy = rec.get("hygiene") or {}
    row = {
        "trial_index": arm["trial_index"],
        "attempt": EXEC_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "arm_id": arm["arm_id"],
        "arm_role": arm["arm_role"],
        "seed_id": arm["seed_id"],
        "grid_nx": cfgv["nx"],
        "grid_ny": cfgv["ny"],
        "dx_m": cfgv["dx"],
        "duration_yr": cfgv["duration_yr"],
        "dt_yr": arm["dt_yr"],
        "n_steps": cfgv["n_steps"],
        "routing_mode": cfgv["routing_mode"],
        "mfd_p": cfgv["mfd_p"],
        "lith_mode": cfgv["lith_mode"],
        "lith_order": arm["lith_order"],
        "K_base": cfgv["K_r"],
        "lith_K_ratio": cfgv["lith_K_ratio"],
        "lith_thick_m": cfgv["lith_thick"],
        "lith_z_mid_m": cfgv["lith_z_mid"],
        "lith_dip_deg": cfgv["lith_dip_deg"],
        "lith_log_blend": cfgv["lith_log_blend"],
        "cliff_diff_enable": cfgv["cliff_diff_enable"],
        "D_hill_m2_yr": cfgv["D_hill"],
        "S_crit": cfgv["S_crit"],
        "omega_crit": cfgv["omega_crit"],
        "A_crit_m2": cfgv["A_crit"],
        "mech_id": cfgv["mech_id"],
        "U_mean_m_yr": arm["U_mean_m_yr"],
        "U_tilt_grad_m_yr_per_km": arm["U_tilt_grad_m_yr_per_km"],
        "micro_rms_m": PINK_IC_TARGET_STD_M,
        "rc": rec.get("rc"),
        "diag_ok": diag.get("ok"),
        "finite_ok": int(bool(rec.get("finite_ok"))),
        "rel_closure_err": cl.get("rel_closure_err"),
        "pcg_substeps": da.get("total_diff_substeps"),
        "pcg_cap": da.get("pcg_iter_cap"),
        "pcg_frac": da.get("frac_of_cap"),
        "max_H_final_m": diag.get("max_H_final"),
        "n_4nb_gt_Sc_eff": sg.get("n_4nb_gt_Sc_eff"),
        "n_4nb_gt_1p25": sg.get("n_4nb_gt_1p25"),
        "call_wall_s": rec.get("call_wall_s"),
        "relief_max_min_m": rel.get("relief_max_min_m"),
        "relief_p95_p05_m": rel.get("relief_p95_p05_m"),
        "hypsometric_integral": rel.get("hypsometric_integral"),
        "hard_exposed_frac": st.get("hard_exposed_frac"),
        "soft_exposed_frac": st.get("soft_exposed_frac"),
        "contact_breached_flag": st.get("contact_breached_flag"),
        "slope_med_hard_xband": sx.get("slope_med_hard_xband"),
        "slope_med_soft_xband": sx.get("slope_med_soft_xband"),
        "hard_soft_slope_ratio_xband": sx.get("R_slope_xband"),
        "slope_p90_all": rec.get("slope_p90_all"),
        "slope_p99_all": rec.get("slope_p99_all"),
        "ksn_hard_lip_med": rec.get("ksn_hard_lip_med"),
        "ksn_soft_bg_med": rec.get("ksn_soft_bg_med"),
        "ksn_contact_step_ratio": rec.get("ksn_contact_step_ratio"),
        "knickzone_contact_offset_m": rec.get("knickzone_contact_offset_m"),
        "Dd_km_per_km2": dr.get("Dd_km_per_km2"),
        "valley_spacing_2edt_m": dr.get("valley_spacing_2edt_m"),
        "hack_h": dr.get("hack_h"),
        "hack_r2": dr.get("hack_r2"),
        "theta_all": dr.get("theta_all"),
        "trunk_flow_cos_downtilt": tl.get("mu_tilt"),
        "trunk_flow_resultant_R": tl.get("trunk_flow_resultant_R"),
        "E_grid_iso": hy.get("E_grid_iso"),
        "flute_4_8_excess": hy.get("flute_4_8_excess"),
        "psd_beta_2d_200_1000": hy.get("psd_beta_2d_200_1000"),
        "hard_valid_pass": int(bool(g1_eval["pass"])),
        "protocol_gates_pass": "" if suite_pass is None else int(bool(suite_pass)),
        "gate_verdict": verdict_str,
    }
    return row


def execute_arms(pkg_dir, repo_root, solver=None, budget=None):
    """Run all 11 ATT-111-C PROTOCOL_FLAT_STRATA_V3 (FIX-D / A3) offline arms, producing the
    cumulative 27-row 70-col ledger (rows 1-16 verbatim from certified ATT-110-E + rows 17-27 for ATT-111-C)
    and 13 crisp PNGs (11 arm plates + 11-arm V3 suite summary + phone-readable 27-trial trend chart)."""
    pkg_dir = Path(pkg_dir)
    res = pkg_dir / "results"
    if res.exists():
        raise GuardError("results/ already exists; refusing")
    t_start = time.perf_counter()
    if budget is None:
        budget = SolverBudget(CAPS["max_solver_calls"])
    if solver is None:
        def solver(cfgv, R0, H0, timeout_s):
            return run_solver_in_child(repo_root, cfgv, R0, H0, timeout_s)

    # Pre-generate & firewall-verify all 6 deterministic pink-noise ICs (s_1..s_3 + C_4 orbit of s_1)
    ic_cache = {}
    ic_metas = {}
    for sid in ("s_1", "s_2", "s_3", "s_1_rot90", "s_1_rot180", "s_1_rot270"):
        r0, meta = generate_pink_noise_ic(sid)
        assert_firewall_zero_dem_ic(r0, np.zeros_like(r0), sid)
        ic_cache[sid] = r0
        ic_metas[sid] = meta

    # Verify and read certified ATT-110-E 16-row cumulative CSV (rows 1-16 verbatim) strictly read-only
    prior_csv_pin = UPSTREAM_PIN_GROUPS["cp110de_pins"]["att110e_trend_csv"]
    prior_csv_path = Path(repo_root) / prior_csv_pin["path"]
    if not prior_csv_path.is_file() or sha256_file(prior_csv_path) != prior_csv_pin["sha256"]:
        raise GuardError("certified ATT-110-E 16-row baseline CSV missing or sha256 mismatch")
    with open(prior_csv_path, "r", newline="", encoding="utf-8") as f:
        pr_reader = csv.DictReader(f)
        if pr_reader.fieldnames != FLAT_STRATA_CSV_COLS:
            raise GuardError("ATT-110-E baseline CSV columns mismatch")
        prior_verbatim_rows = list(pr_reader)
    if len(prior_verbatim_rows) != 16:
        raise GuardError("ATT-110-E baseline CSV must have exactly 16 rows")

    res.mkdir(mode=0o755)
    ledger_csv = res / LEDGER_CSV_NAME
    fail_csv = res / FAILURES_CSV_NAME
    summary_json = res / SUMMARY_JSON_NAME
    suite_png = res / SUITE_SUMMARY_PNG_NAME
    cum_png = res / CUMULATIVE_TREND_PNG_NAME
    _write_csv_rows(fail_csv, FAIL_COLS, [])

    arm_records = []
    arm_etas = {}
    ref_hard_frac_p1 = None
    stop_reason = None
    csv_staging = []

    for arm in ARMS:
        cfgv = build_arm_cfg(arm)
        aid = arm["arm_id"]
        sid = arm["seed_id"]
        r0 = ic_cache[sid]
        h0 = np.zeros_like(r0)
        assert_firewall_zero_dem_ic(r0, h0, sid)

        def _fail(reason, **kw):
            frec = {
                "trial_index": arm["trial_index"], "attempt": EXEC_ATTEMPT, "protocol_id": PROTOCOL_ID,
                "arm_id": aid, "arm_role": arm["arm_role"], "seed_id": sid,
                "lith_order": arm["lith_order"], "dt_yr": arm["dt_yr"], "n_steps": arm["n_steps"],
                "comparable": False, "numerically_valid": False, "reason": reason,
                "rc": kw.get("rc"), "diag": kw.get("diag"), "call_wall_s": finite_or_none(kw.get("call_wall_s")),
                "child_wall_s": finite_or_none(kw.get("child_wall_s")),
            }
            _append_csv(fail_csv, FAIL_COLS, {
                "trial_index": arm["trial_index"], "attempt": EXEC_ATTEMPT, "arm_id": aid,
                "arm_role": arm["arm_role"], "seed_id": sid, "reason": reason,
                "rc": kw.get("rc"), "diag_ok": kw.get("diag_ok"), "child_wall_s": kw.get("child_wall_s"),
            })
            arm_records.append(frec)

        if stop_reason is not None:
            _fail("not run: " + stop_reason)
            continue
        remaining = CAPS["total_wall_s"] - (time.perf_counter() - t_start)
        if remaining <= 1.0:
            stop_reason = "total wall cap reached"
            _fail("not run: " + stop_reason)
            continue

        budget.consume()
        out = solver(cfgv, r0, h0, min(CAPS["per_call_wall_s"], remaining))
        rc = out.get("rc")
        diag = out.get("diag")
        ok = None if not isinstance(diag, dict) else diag.get("ok")
        wall = out.get("call_wall_s")
        eta_raw = out.get("eta")
        R_raw = out.get("R")
        H_raw = out.get("H")
        reason = None
        if out.get("timeout"):
            reason = "cap abort: per-call/total wall cap"
        elif out.get("error"):
            reason = "child error: " + str(out["error"])[:300]
        elif rc != 0:
            reason = "nonzero rc %s" % rc
        elif ok != 1:
            reason = "diag.ok != 1"
        elif (eta_raw is None or R_raw is None or H_raw is None
              or eta_raw.size != r0.size or R_raw.size != r0.size or H_raw.size != r0.size
              or not np.all(np.isfinite(eta_raw)) or not np.all(np.isfinite(R_raw)) or not np.all(np.isfinite(H_raw))):
            reason = "nonfinite or missing terminal (eta, R, H)"

        if reason is not None:
            _fail(reason, rc=rc, diag=diag, diag_ok=ok, call_wall_s=wall, child_wall_s=out.get("child_wall_s"))
            if out.get("timeout"):
                stop_reason = "previous call hit wall cap"
            continue

        eta = np.ascontiguousarray(eta_raw.reshape((NY, NX)), dtype=np.float64)
        R_arr = np.ascontiguousarray(R_raw.reshape((NY, NX)), dtype=np.float64)
        H_arr = np.ascontiguousarray(H_raw.reshape((NY, NX)), dtype=np.float64)
        arm_etas[aid] = eta

        rec = compute_arm_metrics(
            arm, cfgv, r0, eta, R_arr, H_arr, diag, wall,
            ref_hard_exposed_frac=ref_hard_frac_p1,
        )
        rec["comparable"] = True
        rec["rc"] = int(rc)
        rec["diag"] = diag
        rec["child_wall_s"] = finite_or_none(out.get("child_wall_s"))
        rec["load_wall_s"] = finite_or_none(out.get("load_wall_s"))
        g1_eval = evaluate_hard_numerical_validity_g1(rec, arm)
        rec["hard_numerical_validity_G1"] = g1_eval
        rec["numerically_valid"] = g1_eval["pass"]

        if aid == "FS-P1":
            ref_hard_frac_p1 = rec["stratigraphy"]["hard_exposed_frac"]

        # Persist float64 (eta, R, H, zeta, w_cum) compressed .npz
        stem = "cp111b_arm%02d_%s" % (arm["arm_num"], aid)
        npz_path = res / (stem + "_terminal_eta_H.npz")
        np.savez_compressed(
            npz_path,
            eta=rec["_arrays"]["eta"],
            R=rec["_arrays"]["R"],
            H=rec["_arrays"]["H"],
            zeta=rec["_arrays"]["zeta"],
            w_cum=rec["_arrays"]["w_cum"],
        )
        os.chmod(npz_path, 0o644)
        rec["npz_bytes"] = npz_path.stat().st_size

        # Render 6-panel stratigraphic diagnostic plate (<= 3.5 MiB)
        png_path = res / (stem + "_plate.png")
        try:
            rec["plate_png_bytes"] = render_arm_6panel_plate(png_path, arm, rec, g1_eval)
        except Exception as exc:
            rec["plate_png_bytes"] = "render error: %s" % type(exc).__name__

        if not g1_eval["pass"]:
            _append_csv(fail_csv, FAIL_COLS, {
                "trial_index": arm["trial_index"], "attempt": EXEC_ATTEMPT, "arm_id": aid,
                "arm_role": arm["arm_role"], "seed_id": sid,
                "reason": "G1 hard validity failed: " + ",".join(g1_eval["failure_reasons"]),
                "rc": rc, "diag_ok": ok, "child_wall_s": out.get("child_wall_s"),
            })

        csv_staging.append((arm, cfgv, rec, g1_eval))
        # Strip large plot arrays before retaining in summary list
        rec_clean = {k: v for k, v in rec.items() if k != "_arrays"}
        arm_records.append(rec_clean)

        if _dir_bytes(res) > CAPS["results_storage_bytes"]:
            stop_reason = "results storage cap exceeded"

    eval_res = evaluate_protocol_flat_strata_v3(arm_records, arm_etas=arm_etas)
    suite_pass = (eval_res["verdict"] == "SUPPORTED")
    verdict_str = eval_res["branch_id"]

    # Write cumulative 27-row, 70-column CSV ledger: rows 1-16 verbatim from ATT-110-E, rows 17-27 for ATT-111-C
    v3_csv_rows = [_build_csv_row(arm, cfgv, rec, g1e, suite_pass, verdict_str) for arm, cfgv, rec, g1e in csv_staging]
    all_27_rows = prior_verbatim_rows + v3_csv_rows
    _write_csv_rows(ledger_csv, FLAT_STRATA_CSV_COLS, all_27_rows)

    # Render 11-arm V3 suite summary PNG & phone-readable 27-trial cumulative line chart (both <= 3.5 MiB!)
    try:
        suite_png_bytes = render_suite_summary_png(suite_png, arm_records, eval_res)
    except Exception as exc:
        suite_png_bytes = "render error: %s" % type(exc).__name__
    try:
        cum_png_bytes = render_cumulative_27trial_trend_png(cum_png, all_27_rows, eval_res)
    except Exception as exc:
        cum_png_bytes = "render error: %s" % type(exc).__name__

    summary = {
        "schema": "v10.1b-cp111b-run-summary-v1",
        "checkpoint": CHECKPOINT,
        "preregistration": PREREG_ATTEMPT,
        "attempt": EXEC_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "regime_id": REGIME_ID,
        "banner": BANNER,
        "r2_protocol_banner": R2_FIREWALL_BANNER,
        "anti_mixing_firewall": {
            "F1_zero_dem_ic": True,
            "F2_zero_pointwise_rmse_or_f1": True,
            "F3_separate_ledger_csv": LEDGER_CSV_NAME,
            "F3_elder_creek_csv_untouched_41_trials": True,
            "F4_banner_stamped": True,
            "F5_one_way_context_only": True,
        },
        "pink_noise_ics": ic_metas,
        "solver_calls_used": budget.used,
        "solver_call_cap": budget.max_calls,
        "stop_reason": stop_reason,
        "total_wall_s": time.perf_counter() - t_start,
        "suite_summary_png_bytes": suite_png_bytes,
        "cumulative_trend_png_bytes": cum_png_bytes,
        "cumulative_csv_total_rows": len(all_27_rows),
        "att110e_baseline_csv_sha256": prior_csv_pin["sha256"],
        "arms": arm_records,
        "protocol_evaluation": eval_res,
        "claim_limits": FROZEN["claim_limits"],
    }
    txt = dumps_strict(json.loads(json.dumps(summary, default=_json_default), parse_constant=lambda c: None))
    _write_bytes(summary_json, txt.encode("utf-8"))
    summary["results_bytes"] = _dir_bytes(res)
    return summary


# ----------------------------------------------------------------------------------------
# Offline Readiness Check (ZERO .dylib loads, ZERO solver runs, ZERO local .npz)
# ----------------------------------------------------------------------------------------


def _metrics_and_r2_adv01_selftest():
    """Verify R2-ADV-01 flute_4_8_excess calibration (synthetic k^-4 ~ 1.0443, 2.5x fluted ~ 5.8709,
    adversarial steep-cliff mesa << 2.00), E_grid_iso controls, and ADV-01 orientation mapping."""
    rng = np.random.default_rng(42)
    h = w = 198
    F = np.fft.fft2(rng.standard_normal((h, w)))
    fx = np.fft.fftfreq(w, d=DX)[None, :]
    fy = np.fft.fftfreq(h, d=DX)[:, None]
    fr = np.hypot(fx, fy)
    with np.errstate(divide="ignore"):
        amp = np.where(fr > 0.0, fr ** (-2.0), 0.0)
    z_k4 = np.fft.ifft2(F * amp).real
    f_k4 = compute_flute_4_8_excess(z_k4, dx=DX)

    amp_fl = amp.copy()
    amp_fl[(fr >= 1.0 / 200.0) & (fr <= 1.0 / 100.0)] *= 2.5
    z_fl = np.fft.ifft2(F * amp_fl).real
    f_fl = compute_flute_4_8_excess(z_fl, dx=DX)

    # Adversarial sharp-cliff mesa + background k^-4 (must NOT trigger fluting false positive)
    jj, ii = np.meshgrid(np.arange(h, dtype=np.float64), np.arange(w, dtype=np.float64), indexing="ij")
    r_dist = np.hypot((ii - 99.0) * DX, (jj - 99.0) * DX)
    mesa = 75.0 * 0.5 * (1.0 - np.tanh((r_dist - 1200.0) / 35.0)) + 0.3 * (z_k4 / max(1e-9, float(np.std(z_k4)))) * 10.0
    f_mesa = compute_flute_4_8_excess(mesa, dx=DX)

    # E_grid_iso axial wave vs off-axis wave
    wave_ax = np.sin(2.0 * math.pi * ii / 3.0)
    wave_off = np.sin(2.0 * math.pi * (ii * math.cos(math.radians(22.5)) + jj * math.sin(math.radians(22.5))) / 3.0)
    e_ax_dec = compute_e_grid_iso_decomposition(wave_ax, dx=DX)
    e_ax = None if e_ax_dec is None else e_ax_dec["E_grid_iso"]
    e_off = compute_e_grid_iso_flat(wave_off, dx=DX)
    # Verify exact Parseval mode-count-weighted identity between E_grid_iso and (cardinal, diagonal)
    parseval_id_err = abs(
        e_ax_dec["E_grid_iso"]
        - (
            e_ax_dec["n_cardinal_modes"] * e_ax_dec["cardinal_0_90_ratio"]
            + e_ax_dec["n_diagonal_modes"] * e_ax_dec["diagonal_45_135_ratio"]
        ) / float(e_ax_dec["n_grid_modes"])
    )

    # ADV-01 orientation guard: West funnel (+), East mirror (-), and 4-edge isotropic symmetry (0, f_W=0.25)
    jj2, ii2 = np.meshgrid(np.arange(NY, dtype=np.float64), np.arange(NX, dtype=np.float64), indexing="ij")
    intr = np.zeros((NY, NX), dtype=bool)
    intr[1:-1, 1:-1] = True
    z_west = np.where(intr, 20.0 + 0.10 * np.hypot(ii2 * DX, 0.8 * (jj2 - 100.0) * DX), 9000.0)
    z_west[100, 0] = 0.0
    t_west = compute_tilt_alignment(d8_topology(z_west, dx=DX), intr)

    z_east = np.where(intr, 20.0 + 0.10 * np.hypot((NX - 1 - ii2) * DX, 0.8 * (jj2 - 100.0) * DX), 9000.0)
    z_east[100, -1] = 0.0
    t_east = compute_tilt_alignment(d8_topology(z_east, dx=DX), intr)

    d_edge_cells = np.minimum(np.minimum(ii2, NX - 1 - ii2), np.minimum(jj2, NY - 1 - jj2))
    z_iso = d_edge_cells * DX
    t_iso = compute_tilt_alignment(d8_topology(z_iso, dx=DX), intr)

    ok = bool(
        f_k4["flute_4_8_excess"] is not None and abs(f_k4["flute_4_8_excess"] - 1.0443) < 5e-4
        and f_fl["flute_4_8_excess"] is not None and f_fl["flute_4_8_excess"] > 5.0
        and abs(f_fl["flute_4_8_excess"] - 5.8709) < 5e-4
        and f_mesa["flute_4_8_excess"] is not None and f_mesa["flute_4_8_excess"] < 1.0
        and e_ax is not None and e_ax > 2.5 and parseval_id_err < 1e-12
        and e_off is not None and e_off < 0.2
        and t_west["mu_tilt"] is not None and t_west["mu_tilt"] > 0.55 and t_west["f_exit_W"] == 1.0
        and t_east["mu_tilt"] is not None and t_east["mu_tilt"] < -0.55 and t_east["f_exit_W"] == 0.0
        and abs(t_west["mu_tilt"] + t_east["mu_tilt"]) < 1e-12
        and t_iso["f_exit_W"] is not None and abs(t_iso["f_exit_W"] - 0.25) < 1e-6
    )
    return {
        "flute_k_minus_4": f_k4["flute_4_8_excess"],
        "beta_k_minus_4": f_k4["psd_beta_2d_200_1000"],
        "flute_2p5x_fluted": f_fl["flute_4_8_excess"],
        "flute_adversarial_cliff_mesa": f_mesa["flute_4_8_excess"],
        "E_grid_iso_axial_3c": e_ax,
        "E_grid_iso_parseval_cardinal_diag_err": parseval_id_err,
        "E_grid_iso_offaxis_22p5deg_3c": e_off,
        "orientation_west_mu_tilt": t_west["mu_tilt"],
        "orientation_west_f_exit_W": t_west["f_exit_W"],
        "orientation_east_mu_tilt": t_east["mu_tilt"],
        "orientation_east_f_exit_W": t_east["f_exit_W"],
        "orientation_iso_f_exit_W": t_iso["f_exit_W"],
        "pass": ok,
    }


def _mece_8192_exhaustive_check():
    """Exhaustively test all 2^13 = 8,192 subgate combinations for 0 gaps and 0 overlaps."""
    keys = [
        "G1", "G2_primary", "G2_nc2", "G3_primary", "G3_nc1",
        "G4_primary", "G4_nc1", "G5_primary", "G5_nc3",
        "G6_primary", "G6_nc4", "G7_primary", "G7_nc",
    ]
    counts = {k: 0 for k in MECE_BRANCHES}
    for mask in range(1 << len(keys)):
        sg = {k: bool((mask >> idx) & 1) for idx, k in enumerate(keys)}
        dec = classify_protocol_flat_strata_v3_branch(sg)
        counts[dec["branch_id"]] += 1
    expected = {
        "ABORT_NUMERICAL_INVALIDITY": 4096,
        "FALSIFIED_NEGATIVE_CONTROL_CONTAMINATION": 4032,
        "FALSIFIED_PRIMARY_STRATA_UNDERDISSECTED_OR_WEAK_SIGNAL": 62,
        "FALSIFIED_REPRODUCIBILITY_OR_HYGIENE_ONLY": 1,
        "SUPPORTED_FLAT_STRATA_V3": 1,
    }
    return {
        "total_states": sum(counts.values()),
        "branch_counts": counts,
        "pass": (counts == expected and sum(counts.values()) == 8192),
    }


def readiness_check(pkg_dir=None, repo_root=None):
    pkg_dir = Path(pkg_dir) if pkg_dir else default_pkg_dir()
    repo_root = Path(repo_root) if repo_root else default_repo_root()
    gates = {}
    rep = {
        "schema": "v10.1b-cp111b-readiness-report-v1",
        "checkpoint": CHECKPOINT,
        "attempt": PREREG_ATTEMPT,
        "execution_attempt_label": EXEC_ATTEMPT,
        "protocol_id": PROTOCOL_ID,
        "banner": BANNER,
        "dylib_loaded": False,
    }

    # G1: All 278 unique upstream pins intact
    try:
        rep["upstream_pins_278"] = verify_all_upstream_pins(repo_root)
        gates["G1_PINS_278_UNCHANGED"] = bool(rep["upstream_pins_278"]["pass"])
    except GuardError as e:
        rep["upstream_pins_error"] = str(e)
        gates["G1_PINS_278_UNCHANGED"] = False

    # G2: Unmodified E0_LOCKED ABI & C++ flat-strata equations
    cpp_path = Path(repo_root) / UPSTREAM_PIN_GROUPS["pinned_inputs"]["e0_source_cpp"]["path"]
    rep["abi"] = abi_check(repo_root)
    rep["cpp_flat_strata_equations"] = verify_cpp_flat_strata_equations(cpp_path)
    gates["G2_ABI_AND_CPP_FLAT_STRATA_SOURCE"] = bool(
        rep["abi"]["pass"] and rep["cpp_flat_strata_equations"]["pass"]
    )

    # G3: Zero gate weakening (exact V1/V2 threshold lock) & strictly 3-knob FIX-D diff vs ATT-110-D
    rep["v1_v2_lock_and_fixd_3knob_diff"] = check_v1_v2_threshold_lock_and_fixd_diff(repo_root)
    gates["G3_FIXD_3KNOB_DIFF_AND_V1_V2_LOCK"] = bool(rep["v1_v2_lock_and_fixd_3knob_diff"]["pass"])

    # G4: Analytical mech_id=6 tilt & lith_mode=1 Lagrangian math
    rep["mech6_lith1_math"] = verify_mech6_and_lith1_math()
    gates["G4_MECH6_TILT_AND_LITH1_LAGRANGIAN_MATH"] = bool(rep["mech6_lith1_math"]["pass"])

    # G5: Deterministic pink-noise IC generation, taper, zero-mean, std=0.75, isotropy
    ic_check = {}
    ic_ok = True
    for sid, sdef in SEED_DEFS.items():
        z_a, m_a = generate_pink_noise_ic(sid)
        z_b, _ = generate_pink_noise_ic(sid)
        assert_firewall_zero_dem_ic(z_a, np.zeros_like(z_a), sid)
        det_ok = bool(np.array_equal(z_a, z_b))
        exact_ok = bool(
            m_a["n_modes"] == PINK_IC_EXPECTED_MODES
            and m_a["max_abs_ring_m"] == 0.0
            and abs(m_a["mean_int_m"]) < 1e-14
            and abs(m_a["std_int_m"] - PINK_IC_TARGET_STD_M) < 1e-12
            and abs(m_a["min_m"] - sdef["verified_min_max_m"][0]) < 1e-4
            and abs(m_a["max_m"] - sdef["verified_min_max_m"][1]) < 1e-4
            and abs(m_a["initial_relief_m"] - sdef["verified_initial_relief_m"]) < 2e-4
            and abs(m_a["grad_med"] - sdef["verified_grad_med"]) < 1e-5
            and abs(m_a["iso_band"] - sdef["verified_iso_band"]) < 1e-4
            and PINK_IC_ISO_RANGE[0] <= m_a["iso_band"] <= PINK_IC_ISO_RANGE[1]
            and det_ok
        )
        m_a["deterministic_repeat"] = det_ok
        m_a["exact_r2_match"] = exact_ok
        ic_check[sid] = m_a
        ic_ok = ic_ok and exact_ok
    # Also verify exact C_4 rotation orbit hashes R^0..R^3(s_1) and R^4(s_1) == s_1
    c4_ic_check = {}
    c4_ic_ok = True
    z_s1, _ = generate_pink_noise_ic("s_1")
    for cid, cdef in C4_ORBIT_DEFS.items():
        zc, mc = generate_pink_noise_ic(cid)
        assert_firewall_zero_dem_ic(zc, np.zeros_like(zc), cid)
        ok_c = bool(
            mc["sha256"] == cdef["verified_sha256"]
            and mc["max_abs_ring_m"] == 0.0
            and abs(mc["mean_int_m"]) < 1e-14
            and abs(mc["std_int_m"] - PINK_IC_TARGET_STD_M) < 1e-12
        )
        c4_ic_check[cid] = {"rot_k": cdef["rot_k"], "deg_ccw": cdef["deg_ccw"], "sha256": mc["sha256"], "exact_hash_match": ok_c}
        c4_ic_ok = c4_ic_ok and ok_c
    r4_id_ok = bool(np.array_equal(rotate_c4_ccw(z_s1, 4), z_s1))
    rep["pink_noise_ic_verification"] = ic_check
    rep["c4_orbit_ic_verification"] = {"orbit": c4_ic_check, "R4_equals_identity": r4_id_ok, "pass": bool(c4_ic_ok and r4_id_ok)}
    gates["G5_PINK_NOISE_IC_AND_C4_ORBIT"] = bool(ic_ok and c4_ic_ok and r4_id_ok)

    # G6: Metrics, R2-ADV-01 flute_4_8_excess calibration, E_grid_iso, ADV-01 orientation
    rep["metrics_and_r2_adv01_selftest"] = _metrics_and_r2_adv01_selftest()
    gates["G6_METRICS_AND_R2_ADV01_CALIBRATION"] = bool(rep["metrics_and_r2_adv01_selftest"]["pass"])

    # G7: 8,192-state exhaustive 5-branch MECE verification
    rep["mece_8192_check"] = _mece_8192_exhaustive_check()
    gates["G7_MECE_5BRANCH_8192_EXHAUSTIVE"] = bool(rep["mece_8192_check"]["pass"])

    # G8: Firewall F1..F5 AST & 70-col schema audit
    rep["firewall_and_ast"] = check_firewall_and_ast()
    gates["G8_ANTI_MIXING_FIREWALL_F1_TO_F5"] = bool(rep["firewall_and_ast"]["pass"])

    # G9: SPEC JSON parity
    sp = pkg_dir / SPEC_NAME
    if sp.is_file():
        spec = strict_json_load(sp)
        gates["G9_SPEC_PARITY"] = bool(
            spec.get("frozen_design") == json.loads(json.dumps(FROZEN))
            and spec.get("upstream_pin_groups") == json.loads(json.dumps(UPSTREAM_PIN_GROUPS))
        )
    else:
        gates["G9_SPEC_PARITY"] = False

    # G10: Manifest check
    mp = pkg_dir / MANIFEST_NAME
    if mp.is_file():
        try:
            check_manifest(pkg_dir, repo_root, sha256_file(mp))
            gates["G10_MANIFEST"] = True
        except GuardError as e:
            rep["manifest_error"] = str(e)
            gates["G10_MANIFEST"] = False
    else:
        gates["G10_MANIFEST"] = False

    # G11: Fail-closed execution guards self-test
    rep["guard_selftest"] = guard_selftest(repo_root)
    gates["G11_GUARDS"] = all(rep["guard_selftest"].values())

    # G12: Hygiene (results/ absent, 0 local .npz, 0 __pycache__/.pyc, 0 symlinks, 0 privacy hits, DESIGN <= 32 KiB)
    res_absent = not (pkg_dir / "results").exists()
    local_npzs = list(pkg_dir.rglob("*.npz"))
    pycaches = [p for p in pkg_dir.rglob("*") if p.name == "__pycache__" or p.suffix == ".pyc"]
    symlinks = [p for p in pkg_dir.rglob("*") if p.is_symlink()]
    files = [pkg_dir / f for f in PACKAGE_FILES + [MANIFEST_NAME] if (pkg_dir / f).is_file()]
    priv_hits = privacy_scan(files)
    design_p = pkg_dir / DESIGN_NAME
    design_bytes = design_p.stat().st_size if design_p.is_file() else -1
    design_ok = (0 < design_bytes <= 32768)
    rep["hygiene"] = {
        "results_absent": res_absent,
        "local_npz_count": len(local_npzs),
        "pycache_or_pyc_count": len(pycaches),
        "symlink_count": len(symlinks),
        "privacy_hits": priv_hits,
        "design_md_bytes": design_bytes,
        "design_md_le_32kib": design_ok,
    }
    gates["G12_HYGIENE_AND_PRIVACY"] = bool(
        res_absent and len(local_npzs) == 0 and len(pycaches) == 0
        and len(symlinks) == 0 and len(priv_hits) == 0 and design_ok
    )

    rep["gates"] = gates
    rep["n_gates_passed"] = sum(1 for v in gates.values() if v)
    rep["n_gates_total"] = len(gates)
    rep["verdict"] = "READY_FOR_INDEPENDENT_REVIEW" if all(gates.values()) else "NOT_READY"
    return rep


# ----------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="CP111 / ATT-111-B -> ATT-111-C Flat-Strata Formation V3 Runner (PROTOCOL_FLAT_STRATA_V3, FIX-D / A3)"
    )
    ap.add_argument("mode", nargs="?", default="readiness-check", choices=["readiness-check", "execute"])
    ap.add_argument("--require-review-sha256", default=None)
    ap.add_argument("--require-manifest-sha256", default=None)
    a = ap.parse_args(argv)
    if a.mode == "readiness-check":
        rep = readiness_check()
        sys.stdout.write(dumps_strict(json.loads(json.dumps(rep, default=_json_default))))
        return 0 if rep["verdict"] == "READY_FOR_INDEPENDENT_REVIEW" else 2
    pkg, root = default_pkg_dir(), default_repo_root()
    try:
        preflight_execute(pkg, root, a.require_review_sha256, a.require_manifest_sha256)
    except GuardError as e:
        sys.stderr.write("REFUSED: %s\n" % e)
        return 4
    summary = execute_arms(pkg, root)
    sys.stdout.write(dumps_strict({
        "solver_calls_used": summary["solver_calls_used"],
        "verdict": summary["protocol_evaluation"]["verdict"],
        "branch_id": summary["protocol_evaluation"]["branch_id"],
        "stop_reason": summary["stop_reason"],
        "total_wall_s": summary["total_wall_s"],
        "results_bytes": summary["results_bytes"],
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
