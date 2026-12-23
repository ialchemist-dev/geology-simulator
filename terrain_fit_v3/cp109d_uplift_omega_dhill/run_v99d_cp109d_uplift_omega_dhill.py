#!/usr/bin/env python3
"""CP109 / ATT-109-D (preregistration) -> ATT-109-E (execution label): Elder Creek Published Coast Range Uplift (uniform_U = 3.0e-4 m/yr = 0.30 mm/yr, exact 2x) atop Coupled Bedrock Incision Threshold (omega_crit = 30.0 m^1.5/yr^0.5) + Hillslope Diffusivity (D_hill = 0.025 m^2/yr).

ONE parameter changed relative to certified ATT-109-B-R2 / ATT-109-C (J1..J4: routing_mode = 2,
mfd_p = 2.0, A_crit = 0.0, D_hill = 0.025 m^2/yr, omega_crit = 30.0 m^1.5/yr^0.5, IC_BC,
unmodified E0_LOCKED libspace_lem_1239dfd52731.dylib, T = 150 kyr, n_steps = 300, dt = 500 yr):
uniform_U changes from 1.5e-4 m/yr (0.15 mm/yr) to 3.0e-4 m/yr (0.30 mm/yr, exact 2x) — the exact
midpoint of published Elder Creek / Northern California Coast Range uplift rates (0.20-0.40 mm/yr;
Fuller et al. 2009 Geology DOI 10.1130/G25487A.1; Rempe & Dietrich 2014 PNAS DOI
10.1073/pnas.1314787111). Across all 90 SimConfig fields:
  - vs certified ATT-109-B/C (J1..J4): ONLY ["uniform_U"] differs (0.00015 -> 0.00030 m/yr);
  - vs certified ATT-108-I/J (G1..G4): ONLY ["omega_crit", "uniform_U"] differ;
  - vs certified ATT-108-E/F (E1..E4): ONLY ["D_hill", "omega_crit", "uniform_U"] differ.

Scientific rationale verified by certified ATT-109-C Independent Outcome Audit (e490bfe9...):
  - In ATT-109-C, J4 (K_r = 3e-5, omega_crit = 30.0, D_hill = 0.025) passed 6/7 H_OMEGA_DHILL
    sub-clauses, set #1/33 records on unbiased M_CAL RMSE (43.583 m, r = 0.9787, std ratio 1.0040),
    M_HOLD rmF1_50 (0.4444), M_HOLD_WEST rmF1_50 (0.7263), and M_HOLD_WEST RMSE (34.621 m), with
    0/0 steep slopes and max_H_final = 8.563 m (-66.9% vs F4), missing ONLY Clause 1a (48.473 m vs
    E3 46.607 m) due to a -21.218 m uniform vertical bias (bias^2 = 19.16% of total M_CAL MSE).
  - Direct .npz forensics proved IC (sigma = 400 m) upper-20% ridges start -44.50 m below obs
    (-40.04 m on M_CAL), so nominal U = 0.15 mm/yr * 150 kyr = +22.50 m imposed an insurmountable
    -22.00 m ridge ceiling even at zero ridge erosion (J4 eroded only 6.07 m of ridges vs 44.38 m
    in G4), while exact-overlap obs_MC cells (-29.76 m) matched ridges (-28.08 m) with zero global
    n = 1 relief compression.
  - Setting uniform_U = 0.00030 m/yr yields U * T = 45.00 m (total tectonic solid volume
    2,439,000,000 m^3 across 86,720 interior cells; 0.0 m on the 1,186 fixed Dirichlet perimeter
    ring cells), matching the 44.50 m IC ridge deficit and lifting smooth steady-state k_sn_eq_SPACE
    from 35.146 m to 42.284 m (+20.3%) at K_r = 3e-5 and from 49.763 m to 74.311 m (+49.3%) at
    K_r = 1e-5 with ZERO holdout tuning.

Exact C++ uplift, omega_crit & D_hill equations verified on unmodified space_lem.cpp (1239dfd5...):
  - L302-L303: int32_t mech_id; double uniform_U;
  - L409, L417-L421, L2173: precompute_tectonics sets val = cfg.uniform_U * cfg.duration_yr (= 45.0 m),
    tect_lin_rate[idx] = (cfg.bc_mode == 0 && ws.is_outlet[idx]) ? 0.0 : val.
  - L741, L747-L751: compute_tectonic_field_fast computes w_curr[idx] = frac * tect_lin_rate[idx].
  - L2208-L2221: incremental bedrock uplift dw = w_curr - w_prev added to ws.R[idx] and
    ws.eta[idx] = ws.R[idx] + ws.H[idx] with exact solid mass accounting step_tect_m3 += dw * dA.
  - L23-L30, L369, L1379-L1381, L1557-L1563, L1610-L1614, L1640, L1651, L2056-L2074, L2077, L2165,
    L2177-L2183, L2234-L2235, L2276-L2282: exact omega_crit softplus + D_hill diffusion equations.

Targets, masks, IC_BC measured-edge boundary surface, D8 post-run metric extractor, striping
metrics, 4-8-cell fluting metrics, steep-slope/ridge diagnostics, density-inflation channel
diagnostics, diffusion-substeps audit, solid+pore closure, baseline B0, K_r grid, selection rule
and 25-column benchmark trend CSV schema (rows 1-33 verbatim from ATT-109-C; rows 34-37 appended)
are carried forward byte/AST-identically (61 AST-verified definitions; never importing any
predecessor runner).

Modes
-----
readiness-check (default)  Offline. Pins (7 base + 21 A/B + 20 C/D + 19 E/F + 19 G/H + 19 I/J
                           + 19 K/L + 19 M/N + 6 CP109-A + 6 CP109-B-R1 + 19 CP109-B-R2/C = 174
                           unique upstream files), target/mask/IC_BC identity (referenced by hash,
                           zero local .npz), IC_BC band invariants, bit-exact reproduction of all
                           33 historical rows (B0, C1..C4 .. J1..J4) from pinned terminal eta
                           archives, metric/striping/fluting/density-inflation sanity, 33-trial
                           rank_matched bounds, ABI & C++ uniform_U/omega_crit/D_hill source parse,
                           config/spec/code parity with ATT-108-A/C/E/G/I/K/M and ATT-109-B (61
                           AST-verified definitions), guards (rejecting HOLD + all 9 prior verdict
                           tokens), privacy, trend seed. Never loads any dylib.
execute                    Real limited run (<= 4 solver calls, B0 NOT re-run). Requires
                           --require-review-sha256 and --require-manifest-sha256; refuses if
                           results/ exists.

Python 3.9 compatible. Run with: PYTHONDONTWRITEBYTECODE=1 python3 -B <this file> [mode]
"""

import argparse
import ast
import csv
import ctypes
import getpass
import hashlib
import heapq
import io
import json
import math
import multiprocessing
import os
import re
import sys
import tempfile
import time
from collections import deque
from pathlib import Path

import numpy as np

# ----------------------------------------------------------------------------------------
# Paths and pins (repo-relative; 174 unique upstream pinned files)
# ----------------------------------------------------------------------------------------
P3 = "inverse-pilot/terrain-fit-overnight/phase3_local_detail"
PKG_REL = P3 + "/v9_9_cp109d_elder_creek_uplift_omega_dhill"
A_REL = P3 + "/v9_8_cp108_elder_creek_real_terrain"
C_REL = P3 + "/v9_8_cp108c_elder_creek_outlet_boundary"
E_REL = P3 + "/v9_8_cp108e_elder_creek_mfd_routing"
G_REL = P3 + "/v9_8_cp108g_elder_creek_acrit_channel_init"
I_REL = P3 + "/v9_8_cp108i_elder_creek_dhill_diffusivity"
K_REL = P3 + "/v9_8_cp108k_elder_creek_dhill_mid"
M_REL = P3 + "/v9_8_cp108m_elder_creek_hybrid_imfd"
CP109A_REL = P3 + "/v9_9_cp109a_mechanism_and_transfer_design"
CP109B_R1_REL = P3 + "/v9_9_cp109b_elder_creek_omega_dhill"
CP109BC_REL = P3 + "/v9_9_cp109b_r2_elder_creek_omega_dhill"
REVIEW_NAME = "V99D_CP109D_INDEPENDENT_READINESS_REVIEW.md"
MANIFEST_NAME = "cp109d_readiness_manifest.json"
SPEC_NAME = "FROZEN_V99D_CP109D_SPEC.json"
DESIGN_NAME = "V99D_CP109D_DESIGN.md"
RUNNER_NAME = "run_v99d_cp109d_uplift_omega_dhill.py"
TESTS_NAME = "test_v99d_cp109d_readiness.py"
PACKAGE_FILES = [SPEC_NAME, DESIGN_NAME, RUNNER_NAME, TESTS_NAME]
CLEAR_VERDICT_LINE = "VERDICT: CLEAR_V99D_CP109D_READY_FOR_LIMITED_RUN"
HOLD_VERDICT_LINE = "VERDICT: HOLD_V99D_CP109D_READINESS"

PINS = {
    "obsH_npz": {
        "path": P3 + "/v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_obsH_25m_frozen.npz",
        "sha256": "955ff7d67ad5b6aeb0248ddb17b3e2b520f58060dc0bfe2260493a2899ca697f",
    },
    "intake_receipt": {
        "path": P3 + "/v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_post_intake_receipt.json",
        "sha256": "97b1fbca36447111aafe3075875ef2ccb8e996dfb0ec3d6ee9a326e527daf601",
    },
    "nldi_basin": {
        "path": P3 + "/v9_5_att105c_official_metadata_verification/raw_metadata/c1_04_nldi_usgs_11475560_basin.json",
        "sha256": "c2b7c369aabba4619e74c2f153c178b612b97c2d6df8b04c6e4782169d5c8e28",
    },
    "e0_dylib": {
        "path": P3 + "/preregistration_lock_v32_immutable/libspace_lem_1239dfd52731.dylib",
        "sha256": "8196430af6a9e400be0701e5e119cc9280509eca50804c1389b255b4be1479a9",
    },
    "e0_source_cpp": {
        "path": P3 + "/release_src/engine/space_lem.cpp",
        "sha256": "1239dfd527313fe3018256ee0d8cae40e8108e6fbc9baed0bb5dab97bd87be01",
    },
    "cp107_freeze_review": {
        "path": P3 + "/v9_7_cp107_alt1_mass_wasting_vs_alt2_freeze_design/V97_CP107_ALT1_VS_ALT2_DESIGN_INDEPENDENT_REVIEW.md",
        "sha256": "80153de3bc4f973d007b6ee8aa89dc65cd8655d27aada9105206b803b5dba9a3",
    },
    "gage_rdb": {
        "path": P3 + "/v9_5_att105c_official_metadata_verification/raw_metadata/c1_01_nwis_11475560_expanded.rdb",
        "sha256": "878ffda2b5a117932e4cdeac5b7cab55900e710f5b5cb199e11796094a9d0e97",
    },
}

# ATT-108-A/B (21 files)
_AB = {
    "att108a_spec": ("FROZEN_V98_CP108_SPEC.json", "b0251a7c1bc96fade654e98f56156c56bea1248c35dad69640d460038446fbbc"),
    "att108a_design": ("V98_CP108_DESIGN.md", "223acb53bede37349e4ef1b541296d8ee55f5fee23d7e0d3bfe1ebbe0d8159dc"),
    "att108a_npz": ("cp108_frozen_inputs.npz", "43ac56e92434c3b606d7dcee83ceedaba0d277b6cdcee22276aa9d588fcd0f7a"),
    "att108a_runner": ("run_v98_cp108_elder_creek.py", "0e65e6bc99e373d5d7646749bcc47b190e63ceb7a566758818c82fb333d3a804"),
    "att108a_tests": ("test_v98_cp108_readiness.py", "ad5857d9ad89c2eb6f402bf85a8e780fc5fc0260d7676118380ff6827b9943a6"),
    "att108a_manifest": ("cp108_readiness_manifest.json", "6c5cdc81b6682ad32a3c15d0301ebd83334f58957f92a4545a2200785338371f"),
    "att108a_readiness_review": ("V98_CP108_INDEPENDENT_READINESS_REVIEW.md", "1539b6cec4582960134cd730912d9b4c262e22dcc62b05f09ac3e21242eae1ce"),
    "att108b_outcome_audit": ("V98_CP108_OUTCOME_INDEPENDENT_AUDIT.md", "e47d725e596f3be4d5d5e761f5922d9ff9b6f7928634e4e415d1e9dd87b3ebf4"),
    "att108b_trend_csv": ("results/cp108_elder_creek_trend.csv", "77fe6e512bc5833bbb51f47bbf9be728d3cff610795f84d800b312505d1feadc"),
    "att108b_trend_png": ("results/cp108_elder_creek_trend.png", "c206f4be2adf6acaabccd11f08fa36d8703b0a6ec2ba5027cf9465cdaf02269c"),
    "att108b_run_summary": ("results/cp108_run_summary.json", "e4f3920449aba6226d954c44f73be32a86296e815a7b2206b0ccbcdb0895d37e"),
    "att108b_t01_png": ("results/cp108_trial01_B0_IC_NEUTRAL_terminal.png", "5f8a9ad471bb92fee850d087340c2f6b511639ef2bc0a293d9d51243632a8bda"),
    "att108b_t01_eta": ("results/cp108_trial01_B0_IC_NEUTRAL_terminal_eta.npz", "d5687bf4351b8ce18fce910c16e47a3054e8cdaf7bab65794d6f11775591ce16"),
    "att108b_t02_png": ("results/cp108_trial02_C1_Kr_1e-06_terminal.png", "949abba197dc298b604ef9f865db32c3651b560eee43cee621da9c00f6c35af1"),
    "att108b_t02_eta": ("results/cp108_trial02_C1_Kr_1e-06_terminal_eta.npz", "ac6d68c14a4766e7693a6b446f36bfebc3ce29577a6c2902f38e3336c5af312c"),
    "att108b_t03_png": ("results/cp108_trial03_C2_Kr_3e-06_terminal.png", "ced28cb4f7bd523f7361703790e9d86560de29a373f9fb03d1e398683967e514"),
    "att108b_t03_eta": ("results/cp108_trial03_C2_Kr_3e-06_terminal_eta.npz", "3832c9191f6774fc0e8241ce8f98a7a7acd5508cb0b6a9d4173a5d4d43a760a7"),
    "att108b_t04_png": ("results/cp108_trial04_C3_Kr_1e-05_terminal.png", "7002b8c757d78d835984c7d71e776f2b836dd4a439bc3b93a0332ddbef1b9606"),
    "att108b_t04_eta": ("results/cp108_trial04_C3_Kr_1e-05_terminal_eta.npz", "c32548a2f4b9688fdd1bd25a76b2a015edda704f0bb0fcce20401cac93971abd"),
    "att108b_t05_png": ("results/cp108_trial05_C4_Kr_3e-05_terminal.png", "855212c5ea63dc7c3ce9c680d323e804471c70f496eb159a66a1302bde04f7c2"),
    "att108b_t05_eta": ("results/cp108_trial05_C4_Kr_3e-05_terminal_eta.npz", "1a7b5fdfdae4b1bd6e8b1144e42cdc6e4151129f5af0fe45ad56eb2f75c24bd0"),
}
AB_PINS = {k: {"path": A_REL + "/" + v[0], "sha256": v[1]} for k, v in _AB.items()}
AB_RESULTS_FILE_COUNT = 13

# ATT-108-C/D (20 files)
_CD = {
    "att108c_spec": ("FROZEN_V98C_CP108C_SPEC.json", "ab37268b8330e0a9043a1efea6b4cf8fa5527a18b2bc5bd9b458c2e380806c25"),
    "att108c_design": ("V98C_CP108C_DESIGN.md", "6c04f39cf58e270cf77a6cd7a0516969226e1eef5b2b3823b5502a2f6d0d4f7a"),
    "att108c_npz": ("cp108c_frozen_inputs.npz", "21c5d62d3e75ff203c51febddd474f490eb2fb0b88371686687d22d5608c3951"),
    "att108c_runner": ("run_v98c_cp108c_outlet_boundary.py", "cd32d1448597e4423158d90fbebb67350aaf0726ec5a7eaebef70bc1c62762fe"),
    "att108c_tests": ("test_v98c_cp108c_readiness.py", "a1e1bd7b65b3fbb09916282208ef7a6f8b9f1b800f2c04cc9931058cf6651963"),
    "att108c_manifest": ("cp108c_readiness_manifest.json", "9ed9cbf3a7998277f2951450f2c18165b10db0708859a409d74b57b465d5ac2e"),
    "att108c_readiness_review": ("V98C_CP108C_INDEPENDENT_READINESS_REVIEW.md", "86cf51b8d5f79a4d0b79b31d7fd6c62a5afaf2747d1701c13d1c9974b1d50a9e"),
    "att108d_outcome_audit": ("V98C_CP108D_OUTCOME_INDEPENDENT_AUDIT.md", "a87ac6d5dd71299d63d86b64e080f3195111d1d1ef40c1c62b44c55d3850f426"),
    "att108d_trend_csv": ("results/cp108_elder_creek_benchmark_trend.csv", "9615a2c50c0abc282e04745e77ce04340b20d4c73180e3a15bed9aa056a41596"),
    "att108d_trend_png": ("results/cp108_elder_creek_benchmark_trend.png", "ff5c09fdf866e66d85fd687a742ebc301412b9004b45b7bcc6597ac8003d2115"),
    "att108d_failures_csv": ("results/cp108c_failures.csv", "96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2"),
    "att108d_run_summary": ("results/cp108c_run_summary.json", "fd7f6d454f2d7c9d2461a26f6975042b5bc6a24fb7be84b2deae00c8af741f10"),
    "att108d_t06_png": ("results/cp108c_trial06_D1_BC_Kr_1e-06_terminal.png", "d8d148ab10dc3a0969d0f8eca5835f219c6ddfdc0d2b16fda00b6a22cd8820d4"),
    "att108d_t06_eta": ("results/cp108c_trial06_D1_BC_Kr_1e-06_terminal_eta.npz", "1503754f2ab452dd8a1f72159b1fb0c15afc20da1327e9c9998d273c36265498"),
    "att108d_t07_png": ("results/cp108c_trial07_D2_BC_Kr_3e-06_terminal.png", "fc21982ac23a76cea3b645981b9d3f57a6c1aa10898af25d73f1528c2082eabc"),
    "att108d_t07_eta": ("results/cp108c_trial07_D2_BC_Kr_3e-06_terminal_eta.npz", "d240438def1a9ba5d33bfd58aecc8deff7abad785fff657b3fe9d91e2c903b1f"),
    "att108d_t08_png": ("results/cp108c_trial08_D3_BC_Kr_1e-05_terminal.png", "770421529fc53a9dda65d494e3e285d55683cd8e38311f14527dc65b40311bd9"),
    "att108d_t08_eta": ("results/cp108c_trial08_D3_BC_Kr_1e-05_terminal_eta.npz", "b2e2819dc7b12790a8d1f2cab1c4c47d713e939cb15c55ea94a5a5bec6325a51"),
    "att108d_t09_png": ("results/cp108c_trial09_D4_BC_Kr_3e-05_terminal.png", "a1416198dda185abab342c547b04d4549a352ab553e122dbdb2cf10ba786d884"),
    "att108d_t09_eta": ("results/cp108c_trial09_D4_BC_Kr_3e-05_terminal_eta.npz", "322800964b7214bfbc839e7e3105450f7608abf2ff564f6aa39280cd713c53ac"),
}
CD_PINS = {k: {"path": C_REL + "/" + v[0], "sha256": v[1]} for k, v in _CD.items()}
CD_RESULTS_FILE_COUNT = 12

# ATT-108-E/F (19 files)
_EF = {
    "att108e_spec": ("FROZEN_V98E_CP108E_SPEC.json", "69fcef6feac8938135b38c63843838a8a504f6e845dd13354eda2cdbcf2eb150"),
    "att108e_design": ("V98E_CP108E_DESIGN.md", "86e3fcdd0c9a8ed17b57a71f75e9285f32761a5f91fe99264fd7fc6710300255"),
    "att108e_runner": ("run_v98e_cp108e_mfd_routing.py", "cee6815ba8b291698654ab94ba30cb71c623948ca3e21790098998757f65feae"),
    "att108e_tests": ("test_v98e_cp108e_readiness.py", "ecfc99d363ea4b9f3db553758d4f08336beba9ecf9a81dbfd2f34d94ace7b3a8"),
    "att108e_manifest": ("cp108e_readiness_manifest.json", "abd082b89b991530e0040dde2f1d9bfe60db3e9a4246df68978e456d9bfde35b"),
    "att108e_readiness_review": ("V98E_CP108E_INDEPENDENT_READINESS_REVIEW.md", "b3c3c607d0ab53f824d2419d77016df9f09edfb60e7ec4bcf0bbceb98b1e454c"),
    "att108f_outcome_audit": ("V98E_CP108F_OUTCOME_INDEPENDENT_AUDIT.md", "cb66e94fb54bcd446b1ac4b82bb551d38eebef74f776c3208881f9036a7b443f"),
    "att108f_trend_csv": ("results/cp108_elder_creek_benchmark_trend.csv", "f520b34c13fa868ef568fed333fed6b48d09b9fa6b55486bfb79c14d341a7d04"),
    "att108f_trend_png": ("results/cp108_elder_creek_benchmark_trend.png", "5665a186155e06422c2a01ff699311caa6e55506160c8444840901b0828829cb"),
    "att108f_failures_csv": ("results/cp108e_failures.csv", "96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2"),
    "att108f_run_summary": ("results/cp108e_run_summary.json", "f285ead5bde011a915b6bc4e921e88235ef91413c0a9425107a2946e81120eba"),
    "att108f_t10_png": ("results/cp108e_trial10_E1_MFD_Kr_1e-06_terminal.png", "6ce757ff310063bd2cad52e727270fe9d4d7d9fbd53f5e6cfeab252764060ced"),
    "att108f_t10_eta": ("results/cp108e_trial10_E1_MFD_Kr_1e-06_terminal_eta.npz", "944db6c77994cac631b668ac97ea2b0aae307df2ea7055c0614935716365656f"),
    "att108f_t11_png": ("results/cp108e_trial11_E2_MFD_Kr_3e-06_terminal.png", "647fff1fd76f3905e1ec661eb3443179a43e18afaa85dfe58db2b6eb99338fe7"),
    "att108f_t11_eta": ("results/cp108e_trial11_E2_MFD_Kr_3e-06_terminal_eta.npz", "e2c23a0600dd9b947cf77ad78a510f6ffc6882c17d724560ffbdafeae7125f9d"),
    "att108f_t12_png": ("results/cp108e_trial12_E3_MFD_Kr_1e-05_terminal.png", "4f25093c326ce18620cbfb2a9a72fb9e694da9ea2b5f61a7e731c6788e4e6a58"),
    "att108f_t12_eta": ("results/cp108e_trial12_E3_MFD_Kr_1e-05_terminal_eta.npz", "d13cd458627044b9f998f5371314b9b38fbaafc08f8933a18dc6c91fc1dc65e1"),
    "att108f_t13_png": ("results/cp108e_trial13_E4_MFD_Kr_3e-05_terminal.png", "6dd275990f81097db9416d6f63369a5a97080e13e9072ef46250f1a0004f3b27"),
    "att108f_t13_eta": ("results/cp108e_trial13_E4_MFD_Kr_3e-05_terminal_eta.npz", "e313211b239d585dcce695d5eaf49733eef222e6a36a508c1a2987877651def5"),
}
EF_PINS = {k: {"path": E_REL + "/" + v[0], "sha256": v[1]} for k, v in _EF.items()}
EF_TOP_FILE_COUNT = 7
EF_RESULTS_FILE_COUNT = 12

# ATT-108-G/H (19 files)
_GH = {
    "att108g_spec": ("FROZEN_V98G_CP108G_SPEC.json", "376560635bfddad83b2c0cced66481fae97adeb2b3c1d17e5aa755705aebec45"),
    "att108g_design": ("V98G_CP108G_DESIGN.md", "266974624fdd51e6cc131d1072a9d70a9a8e525b10639c86f1fc86d414b64723"),
    "att108g_runner": ("run_v98g_cp108g_acrit_channel_init.py", "4ec4bfdd417b4e3dc3f175f10281b1ab75f489e4fa2fe8fcf1baf60f14676a10"),
    "att108g_tests": ("test_v98g_cp108g_readiness.py", "c8ff16b45a0f43c84bf44be98afec73e5881ae7a6164b6ed23c1e1c2cb8b162d"),
    "att108g_manifest": ("cp108g_readiness_manifest.json", "b803349a686743c989d402aca87a25477910eca439b37ae8158e7bb079c19d96"),
    "att108g_readiness_review": ("V98G_CP108G_INDEPENDENT_READINESS_REVIEW.md", "bd2be86b1a49e6d59fe7fa0b2e27da0825a074955cd1f9a5e807e4ec71a66e19"),
    "att108h_outcome_audit": ("V98G_CP108H_OUTCOME_INDEPENDENT_AUDIT.md", "e1fe77ca7f11045b8d48855945a685b40cf23e112f820464b912e68c460933e4"),
    "att108h_trend_csv": ("results/cp108_elder_creek_benchmark_trend.csv", "f5ead2a5cd6891b4ef310c34832ba38985ac3a93b2052974a52367f6d93fa963"),
    "att108h_trend_png": ("results/cp108_elder_creek_benchmark_trend.png", "8b883b84f64c8ed75c0ff465b2eb7f45af29e44fe182f813a8e8c682b149900e"),
    "att108h_failures_csv": ("results/cp108g_failures.csv", "96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2"),
    "att108h_run_summary": ("results/cp108g_run_summary.json", "8d3c557fd76f004d408effcb81cdad7cb2e9aee66fb4f65935bd89f9368760ca"),
    "att108h_t14_png": ("results/cp108g_trial14_F1_ACRIT_Kr_1e-06_terminal.png", "bb232fa669863efac0fbd5487e14e47988fd6b1fdc29e10f28dce687851a6b05"),
    "att108h_t14_eta": ("results/cp108g_trial14_F1_ACRIT_Kr_1e-06_terminal_eta.npz", "860bce27ecb76b1030b8051099917b53565d739c2ccf42b5100744d938696ebf"),
    "att108h_t15_png": ("results/cp108g_trial15_F2_ACRIT_Kr_3e-06_terminal.png", "3d0b70f9e465cb80c0a37ad68e6e47384a5360954fddadba5bdd569451b8f4c3"),
    "att108h_t15_eta": ("results/cp108g_trial15_F2_ACRIT_Kr_3e-06_terminal_eta.npz", "ad8f3eeddf23f0eb905a42923038ce3f4db3058548d89ac198c45d4d41b70996"),
    "att108h_t16_png": ("results/cp108g_trial16_F3_ACRIT_Kr_1e-05_terminal.png", "9aa64c26a7f4c7da69ed5408c1187f672916c3139abb8d0c9ab7dabfcefc5cd5"),
    "att108h_t16_eta": ("results/cp108g_trial16_F3_ACRIT_Kr_1e-05_terminal_eta.npz", "63edc27134b70606dc1ac2420c5148b65466523eba7f5c4d81d46db31e64ad37"),
    "att108h_t17_png": ("results/cp108g_trial17_F4_ACRIT_Kr_3e-05_terminal.png", "89baaa1693248b1e2c3356e0f8cdd30c8edcf2e904a2b5af971fb2d5be89096a"),
    "att108h_t17_eta": ("results/cp108g_trial17_F4_ACRIT_Kr_3e-05_terminal_eta.npz", "52a0a5b8337174ca6c9567e84b5f0c59dd475bd318dc207a666ddb9d42bafce9"),
}
GH_PINS = {k: {"path": G_REL + "/" + v[0], "sha256": v[1]} for k, v in _GH.items()}
GH_TOP_FILE_COUNT = 7
GH_RESULTS_FILE_COUNT = 12

# ATT-108-I/J (19 files)
_IJ = {
    "att108i_spec": ("FROZEN_V98I_CP108I_SPEC.json", "df9fe549a4bfa15c13b4c906f85ee4b6aed887ea3be3e1abd88f6228697ca6a9"),
    "att108i_design": ("V98I_CP108I_DESIGN.md", "6101feeaf0a0756e58e099ede46f9f8494d11504d0134bd399b91d5c9398fff6"),
    "att108i_runner": ("run_v98i_cp108i_dhill_diffusivity.py", "fd5a7b67e30c71f58d097a786441ce44b61e041bc785b5c0daaa010b366e4e16"),
    "att108i_tests": ("test_v98i_cp108i_readiness.py", "06a16ef55a21286bf551a292ea699822ab19bae6fa174db04256d020c3b947a4"),
    "att108i_manifest": ("cp108i_readiness_manifest.json", "48548ebedc76786b73a649c9dde75272d9a05ddd6293b796fa63d269ed86f14a"),
    "att108i_readiness_review": ("V98I_CP108I_INDEPENDENT_READINESS_REVIEW.md", "fce332c709c58eee15f4228b39f3eabd1b9335dc3152d0762e92a1e8a1cb6fde"),
    "att108j_outcome_audit": ("V98I_CP108J_OUTCOME_INDEPENDENT_AUDIT.md", "30fe6e57d9e980c37a7375bc7bdbaa2c23014b071a1964d22808680f4d78f320"),
    "att108j_trend_csv": ("results/cp108_elder_creek_benchmark_trend.csv", "fb3c920b21860b15783ec6b869f94f3bc55fbed752d450031a63a9947e7c1881"),
    "att108j_trend_png": ("results/cp108_elder_creek_benchmark_trend.png", "5405fd49b53b3e8734a287c970c711cf2eb6966c0c2e1877b0fed1eadfa8ba04"),
    "att108j_failures_csv": ("results/cp108i_failures.csv", "96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2"),
    "att108j_run_summary": ("results/cp108i_run_summary.json", "296ce3a1e9278d9d9c1df98b914eced5318a5bc484b6935245f7c1ed9dd08a05"),
    "att108j_t18_png": ("results/cp108i_trial18_G1_DHILL_Kr_1e-06_terminal.png", "041aedabca8e2979e137dfe3614e9aa112eacd780bcc10935996fa43589fe3af"),
    "att108j_t18_eta": ("results/cp108i_trial18_G1_DHILL_Kr_1e-06_terminal_eta.npz", "f08046ead8d432f00420164a2ecb9eaeb6e4a55ad40b2319a376d914ce9f656e"),
    "att108j_t19_png": ("results/cp108i_trial19_G2_DHILL_Kr_3e-06_terminal.png", "69ae5210951c77067ffdb08b2a8fdb431d6672fab107cc4e8e42f0cf2937c049"),
    "att108j_t19_eta": ("results/cp108i_trial19_G2_DHILL_Kr_3e-06_terminal_eta.npz", "0dc27041c3c5afbeb0443cac56017645629dfa119956e5c4ed1eb75cd837a689"),
    "att108j_t20_png": ("results/cp108i_trial20_G3_DHILL_Kr_1e-05_terminal.png", "022903e8dba2d6a398fc8160c0abbecf6f2c705abe45b326b886d6c91a0b3f35"),
    "att108j_t20_eta": ("results/cp108i_trial20_G3_DHILL_Kr_1e-05_terminal_eta.npz", "38d062b8eebb13f3715d1884f74c009164a0b866bd2ca8f2260d182dd45315a3"),
    "att108j_t21_png": ("results/cp108i_trial21_G4_DHILL_Kr_3e-05_terminal.png", "0e1e8289ef9b1d665f879ac78654ae1f5c66048972c7d7048871f22450177514"),
    "att108j_t21_eta": ("results/cp108i_trial21_G4_DHILL_Kr_3e-05_terminal_eta.npz", "656501b967f9e03327cee26875f0498359c5e673f25cd707d8f8aa966e4476c9"),
}
IJ_PINS = {k: {"path": I_REL + "/" + v[0], "sha256": v[1]} for k, v in _IJ.items()}
IJ_TOP_FILE_COUNT = 7
IJ_RESULTS_FILE_COUNT = 12

# ATT-108-K/L (19 files)
_KL = {
    "att108k_spec": ("FROZEN_V98K_CP108K_SPEC.json", "b5367832a22fb9ee5ee31f336f6983bf31ecf7f3630d4628edf25c397e0ffaa9"),
    "att108k_design": ("V98K_CP108K_DESIGN.md", "8fe5a5064858e1f36a404afbc47ca7a0fee7f08db28ed4290154d217b0e629b2"),
    "att108k_runner": ("run_v98k_cp108k_dhill_mid.py", "cfd2af3e82d5971b511da3d686dfcd650fe6a82485d731c9fd330126209eb925"),
    "att108k_tests": ("test_v98k_cp108k_readiness.py", "ab1b411f5078d23c79126c059309cbd3f68f2df0c2c434019896b5f3380beabb"),
    "att108k_manifest": ("cp108k_readiness_manifest.json", "f2be671bf6fbaa86e15dd5279f9369c53dfde54239f6a2d96272efdb494dfa4e"),
    "att108k_readiness_review": ("V98K_CP108K_INDEPENDENT_READINESS_REVIEW.md", "505203fb583111c116d9c0b7b784a10f631372ab449f230e78bc1a2c3fd34d1b"),
    "att108l_outcome_audit": ("V98K_CP108L_OUTCOME_INDEPENDENT_AUDIT.md", "c0768595096a328e0ff05247c8ceda2bfd53a937707fbdbf2953ab188dfb25e0"),
    "att108l_trend_csv": ("results/cp108_elder_creek_benchmark_trend.csv", "5886e0de87a5e1220fbfa149af4e554a2ec8ffe678da6ee2ff46f5a7d6d7c458"),
    "att108l_trend_png": ("results/cp108_elder_creek_benchmark_trend.png", "8140aae0135f12c507d44f34a7256dcb47c27090cb59bdb958930fca6f40b386"),
    "att108l_failures_csv": ("results/cp108k_failures.csv", "96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2"),
    "att108l_run_summary": ("results/cp108k_run_summary.json", "e27d4447c4f739f02f25a9fe325d8df3a007c0f9b15474258dffb8bec13860b9"),
    "att108l_t22_png": ("results/cp108k_trial22_H1_DHILL_MID_Kr_1e-06_terminal.png", "e17b7fe0500f812090cea50a74562d74423add4c88a95676f58a41f712b73075"),
    "att108l_t22_eta": ("results/cp108k_trial22_H1_DHILL_MID_Kr_1e-06_terminal_eta.npz", "34d22eeeef4c44bf03fe14a85d17118e7367c000ad7d943f02de3b9f8950bdd8"),
    "att108l_t23_png": ("results/cp108k_trial23_H2_DHILL_MID_Kr_3e-06_terminal.png", "862c40c41a2935ed854e28f7afe18fea3c4edafe46b81a8b5c842d7fcba95855"),
    "att108l_t23_eta": ("results/cp108k_trial23_H2_DHILL_MID_Kr_3e-06_terminal_eta.npz", "072aa6c9b1da828142077e4ee2f39935d35b3f618312691a2c2404d2b255b549"),
    "att108l_t24_png": ("results/cp108k_trial24_H3_DHILL_MID_Kr_1e-05_terminal.png", "5ffd85a0d9e770265ed61a8e5cbeaf30ae718b4be0f5cb34df01011dcd5b8c4c"),
    "att108l_t24_eta": ("results/cp108k_trial24_H3_DHILL_MID_Kr_1e-05_terminal_eta.npz", "542d6b487a9dd74553db90e13f1fc63ba6deeb0502bfb08d27b98c75dcb507e4"),
    "att108l_t25_png": ("results/cp108k_trial25_H4_DHILL_MID_Kr_3e-05_terminal.png", "f4e9dbc0841ec108a4ec27cbda1ac402ae6567daa20c84ee41cb8a95d6f13e0e"),
    "att108l_t25_eta": ("results/cp108k_trial25_H4_DHILL_MID_Kr_3e-05_terminal_eta.npz", "42f01a0b9809cdd9d170491ea59ab9cc02277968955e29e8f3af17de78250982"),
}
KL_PINS = {k: {"path": K_REL + "/" + v[0], "sha256": v[1]} for k, v in _KL.items()}
KL_TOP_FILE_COUNT = 7
KL_RESULTS_FILE_COUNT = 12

# ATT-108-M/N (19 files)
_MN = {
    "att108m_spec": ("FROZEN_V98M_CP108M_SPEC.json", "8f6df7b7852daf0126e95da4d6b5f3cce639af5b63f1e65b95f04a31eba38a93"),
    "att108m_design": ("V98M_CP108M_DESIGN.md", "7aaf37e8f80ad488a33ab404ed8ce10baf3044be4bd93ffaea838fd1cbfd51a8"),
    "att108m_runner": ("run_v98m_cp108m_hybrid_imfd.py", "efc3bafbfbe562b4d8861fa42f746a55cd4e6baae1ed4ff0d7db205d55fdac4f"),
    "att108m_tests": ("test_v98m_cp108m_readiness.py", "82e5fd0643d4d6cda1e6762c4f6d2414e751ded8af0f6c24b55e452ddc3ad13b"),
    "att108m_manifest": ("cp108m_readiness_manifest.json", "78551bc4a5d7f2b5eb207619709c3e27e12a21bac31fca401dc669246c6650cb"),
    "att108m_readiness_review": ("V98M_CP108M_INDEPENDENT_READINESS_REVIEW.md", "0192594d8fe78364562c57c311a4dcfb420868418adcdc61b24549a35d7c51b6"),
    "att108n_outcome_audit": ("V98M_CP108N_OUTCOME_INDEPENDENT_AUDIT.md", "a43c169b8f35a8be3fa6639925af9c0dfbebfb5972f05c6afe3b9fbb4a915757"),
    "att108n_trend_csv": ("results/cp108_elder_creek_benchmark_trend.csv", "b1a142ea2fc031b11564c0c2a3f5eab87085726a8229b0ce21ff537201e661b9"),
    "att108n_trend_png": ("results/cp108_elder_creek_benchmark_trend.png", "0e77e5299605880fc3e8462be9f3f406e06335300008c3316d9868ab2684c338"),
    "att108n_failures_csv": ("results/cp108m_failures.csv", "96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2"),
    "att108n_run_summary": ("results/cp108m_run_summary.json", "b5dfb8409f576f5b9998478142f2da600871d8c061b2dd5e3302ce68b66186d3"),
    "att108n_t26_png": ("results/cp108m_trial26_I1_HYBRID_Kr_1e-06_terminal.png", "954bd83bd5225c72d6737ff8fc70f815f0748f4d3bdef76af1fe1c543de8dc75"),
    "att108n_t26_eta": ("results/cp108m_trial26_I1_HYBRID_Kr_1e-06_terminal_eta.npz", "fab2cc9d32bc158c472b0dba28b9addd8c4936206d931e675b92cc4126e8882d"),
    "att108n_t27_png": ("results/cp108m_trial27_I2_HYBRID_Kr_3e-06_terminal.png", "d9ea8bd46c80bd76d41f89114ff52b05697a38dd360e9ffa5071b5d19cdde32d"),
    "att108n_t27_eta": ("results/cp108m_trial27_I2_HYBRID_Kr_3e-06_terminal_eta.npz", "da4d879ca76a57084388cf3c0a3517a783407029b9ff1c0bab8dda3f0afaaf8c"),
    "att108n_t28_png": ("results/cp108m_trial28_I3_HYBRID_Kr_1e-05_terminal.png", "545dc5ac04a12bec60240916b0cfc218d19cd7e20e9a74f4b0e63a6f9243172a"),
    "att108n_t28_eta": ("results/cp108m_trial28_I3_HYBRID_Kr_1e-05_terminal_eta.npz", "19cdcd1ffa7df27d31188709f5b71bf54d9d61c13c9739867814cf5f5f35e14b"),
    "att108n_t29_png": ("results/cp108m_trial29_I4_HYBRID_Kr_3e-05_terminal.png", "105a350a269f04e60c25339116a0f7aaf3840c49ba2b5d9534a92f44a1262492"),
    "att108n_t29_eta": ("results/cp108m_trial29_I4_HYBRID_Kr_3e-05_terminal_eta.npz", "408aa9a88918457019905cd88a274bb3d07c58abb5e9e656f837787f15745ca5"),
}
MN_PINS = {k: {"path": M_REL + "/" + v[0], "sha256": v[1]} for k, v in _MN.items()}
MN_TOP_FILE_COUNT = 7
MN_RESULTS_FILE_COUNT = 12

# CP109-A approved design proposal, frozen spec, 3 research reports, and independent review (6 files)
_CP109A = {
    "cp109a_proposal": ("V99A_CP109A_PROPOSAL.md", "e2feec1f4abba4ff733b7c4c16522c22f1a2f0c40716787a1efe6a03aceec554"),
    "cp109a_spec": ("FROZEN_V99A_CP109A_DESIGN_SPEC.json", "697307393814906c412384f6b7cac254d0a416f5a4ea54a479f3e9a333d712ad"),
    "cp109a_review": ("V99A_CP109A_INDEPENDENT_SCIENTIFIC_REVIEW.md", "2ed8e51ef1e760e5f43212e904712e1990ec40d67b6815be530ff6f47f9347e8"),
    "cp109a_r01_forensics": ("research/01_forensics_east_west_fluting_and_engine.md", "afb0c4fe9aa2eb3b373118073596ace3f4efbd8670ed220afcce97fd6b3baac7"),
    "cp109a_r02_literature": ("research/02_literature_and_opensource_lem_survey.md", "0247ffe1e356d90f6d515b2350b56dfe400d3891a367723ea80a88a7443e2598"),
    "cp109a_r03_transfer": ("research/03_untouched_catchment_transfer_plan.md", "7d1abffc4164f2700c8b8892cfa5de4274a529e16ea6aa9162289fc9fd692b6c"),
}
CP109A_PINS = {k: {"path": CP109A_REL + "/" + v[0], "sha256": v[1]} for k, v in _CP109A.items()}
CP109A_TOP_FILE_COUNT = 3
CP109A_RESEARCH_FILE_COUNT = 3

# ATT-109-B-R1 immutable HOLD package (6 files, results/ strictly absent)
_CP109B_R1 = {
    "cp109b_r1_spec": ("FROZEN_V99B_CP109B_SPEC.json", "8c4e39ebf46d7f84dd969a27429c53cc90d25e81fcc9bed78d26642c9eec83e2"),
    "cp109b_r1_design": ("V99B_CP109B_DESIGN.md", "46166ecb775f040f472bf3091365295c61fbdf8febe8821c9cf2f963d7708eb2"),
    "cp109b_r1_runner": ("run_v99b_cp109b_omega_dhill.py", "a15edcadd0c0d238735ee906b2c272e4dea3b7caf4ca8b218fcca854063a0ac7"),
    "cp109b_r1_tests": ("test_v99b_cp109b_readiness.py", "d64b2ca8b122a39fd830c2b5f6eec9d91c7d6dcdcbee38f9348dac8c5c326fe6"),
    "cp109b_r1_manifest": ("cp109b_readiness_manifest.json", "04f35dd5e2f2df14b457f35a94fffca0fd907833e88811d3de606cfd09a7b469"),
    "cp109b_r1_readiness_review": ("V99B_CP109B_INDEPENDENT_READINESS_REVIEW.md", "05afec2c4ac699b9ea0510b0a7b32251c46237c3410184a4724933bc5ae3fd52"),
}
CP109B_R1_PINS = {k: {"path": CP109B_R1_REL + "/" + v[0], "sha256": v[1]} for k, v in _CP109B_R1.items()}
CP109B_R1_TOP_FILE_COUNT = 6

# ATT-109-B-R2 / ATT-109-C certified package and results (19 files: 7 top + 12 results)
_CP109BC = {
    "att109b_spec": ("FROZEN_V99B_CP109B_SPEC.json", "f8c3eaea0b74019ae9a51b4ac79efff45c55abee096aa4ec2c2b31da9ed5aff6"),
    "att109b_design": ("V99B_CP109B_DESIGN.md", "3dce654894270c770f02530aad7c30d65136e4e06b959f944f5fcb952122a520"),
    "att109b_runner": ("run_v99b_cp109b_omega_dhill.py", "1bf963770afd01d3e44a783605f2c642e325f3a4a74e5cb5e31f4dc85e4db4f5"),
    "att109b_tests": ("test_v99b_cp109b_readiness.py", "38aa82f923928fe900c72874153ce9a9023cce68ef5c14e94a3e72dab9496e62"),
    "att109b_manifest": ("cp109b_readiness_manifest.json", "14e46ff4850e28e615de7c131323b3643311f3c46f7026811e86b177304ae757"),
    "att109b_readiness_review": ("V99B_CP109B_INDEPENDENT_READINESS_REVIEW.md", "076ad8ede611bbc063e1985ae69cb15b4e95f6831115d31e673ffa9728d4b224"),
    "att109c_outcome_audit": ("V99B_CP109C_OUTCOME_INDEPENDENT_AUDIT.md", "e490bfe90211b3891af12deaeaa0775eb1aef181c7eabcf4c8ed782f5d74cc15"),
    "att109c_trend_csv": ("results/cp108_elder_creek_benchmark_trend.csv", "b1106d16bbe54167c7c1f4464af076f568acd3a9e08526867fec2c0299702499"),
    "att109c_trend_png": ("results/cp108_elder_creek_benchmark_trend.png", "8d3d8e9a45828b44bc1fadab733df8e849556b26d5aca96a7d1bd729421af89c"),
    "att109c_failures_csv": ("results/cp109b_failures.csv", "96b64095132f0486079d9d7d68f1dcb9311a6b1298f94597d7e5cf41901540f2"),
    "att109c_run_summary": ("results/cp109b_run_summary.json", "d6169df86956025f09d21286cd5fc1a780e89edfc0b0630976e0c35cd7cdecc8"),
    "att109c_t30_png": ("results/cp109b_trial30_J1_OMEGA30_DHILL025_Kr_1e-06_terminal.png", "8f970f2494e09b5a4974e96569287e8f8ed961fd9d9759799e7031497cfd5766"),
    "att109c_t30_eta": ("results/cp109b_trial30_J1_OMEGA30_DHILL025_Kr_1e-06_terminal_eta.npz", "832f281b7c16a71fb15b2ad2ce69df512329a37c0f70bdcdece5322a83960cba"),
    "att109c_t31_png": ("results/cp109b_trial31_J2_OMEGA30_DHILL025_Kr_3e-06_terminal.png", "146d5466eee48c07fd5adf06bec7c14ecfd65d262006804eb5f77eae8af7112d"),
    "att109c_t31_eta": ("results/cp109b_trial31_J2_OMEGA30_DHILL025_Kr_3e-06_terminal_eta.npz", "3af483a3dd92fcb3ef3ee914e5aa9d199be8c984681337d58470bc9bd389a124"),
    "att109c_t32_png": ("results/cp109b_trial32_J3_OMEGA30_DHILL025_Kr_1e-05_terminal.png", "10af6935f0e489fd6e0b601816c3c00a8e691e681f33cb4dc8dff26423068944"),
    "att109c_t32_eta": ("results/cp109b_trial32_J3_OMEGA30_DHILL025_Kr_1e-05_terminal_eta.npz", "c8906e049cd4b6c61b0acf3ab72d8103981bc50787ea67de4a5b17125054b4d3"),
    "att109c_t33_png": ("results/cp109b_trial33_J4_OMEGA30_DHILL025_Kr_3e-05_terminal.png", "5b11253589bb1db77b0c8a529edce8960167467be4c1617daaca3630cfc58ea7"),
    "att109c_t33_eta": ("results/cp109b_trial33_J4_OMEGA30_DHILL025_Kr_3e-05_terminal_eta.npz", "b014a42f28a724b1ccaf8d4c667ca88c8dc6f9282d3090038a3ed2e730e6a8c2"),
}
CP109BC_PINS = {k: {"path": CP109BC_REL + "/" + v[0], "sha256": v[1]} for k, v in _CP109BC.items()}
CP109BC_TOP_FILE_COUNT = 7
CP109BC_RESULTS_FILE_COUNT = 12

DENYLIST_SUBSTRINGS = ("sealed", "notch", "case_f", "case-f", "round5", "round_5", "40m")

# ----------------------------------------------------------------------------------------
# Frozen design (single source of truth; FROZEN_V99D_CP109D_SPEC.json must equal this dict)
# ----------------------------------------------------------------------------------------
DX = 25.0
NY, NX = 273, 322
KR_GRID = [1.0e-6, 3.0e-6, 1.0e-5, 3.0e-5]
BAND_W = 8
OUTLET_RC = (220, 45)
HOLD_EAST_ROOT_RC = (168, 183)
HOLD_WEST_ROOT_RC = (176, 154)
HOLD_WEST_EXPECTED_CELLS = 3199
HOLD_EAST_EXPECTED_CELLS = 5753
# Observed unchannelized-hillslope zone threshold (0.05 km^2) used inside AST-identical
# steep_slope_and_relief_diag; solver SimConfig.A_crit is strictly SOLVER_ACRIT_M2 = 0.0!
ACRIT_M2 = 50000.0
SOLVER_ACRIT_M2 = 0.0
DHILL_BASE_M2_YR = 0.005
DHILL_MID_M2_YR = 0.0125
DHILL_HIGH_M2_YR = 0.025
OMEGA_CRIT_VAL = 30.0
OMEGA_W_VAL = 3.0
UNIFORM_U_NOMINAL_M_YR = 1.5e-4
UNIFORM_U_COAST_RANGE_M_YR = 3.0e-4
UPLIFT_DURATION_YR = 150000.0
UPLIFT_TOTAL_M = UNIFORM_U_COAST_RANGE_M_YR * UPLIFT_DURATION_YR
INTERIOR_CELLS = NY * NX - (2 * (NY + NX) - 4)
EXPECTED_TECTONIC_SOLID_M3 = float(INTERIOR_CELLS) * UPLIFT_TOTAL_M * DX * DX
IMFD_ROUTING_MODE = 2
IMFD_MFD_P = 2.0
SCRIT_SLOPE = 1.25
PCG_ITER_CAP_300_12_80 = 300 * 12 * 80
PCG_WARN_HALF_CAP = PCG_ITER_CAP_300_12_80 // 2
CLOSURE_REL_MAX = 1.0e-11
STEEP_4NB_CELLS_MAX = 13
STEEP_4NB_FRAC_MAX = 0.0005
ABS_BIAS_MAX_M = 10.0
F4_MAX_H_FINAL_REF_M = 25.873394024683904
G4_MAX_H_FINAL_REF_M = 11.156044320423236
J4_MAX_H_FINAL_REF_M = 8.563299673406146
E3_M_CAL_RMSE_REF_M = 46.60748803779774
G4_M_CAL_RMSE_REF_M = 78.36861016436302
G4_RESCUE_FACTOR = 0.70
G4_RESCUE_RMSE_MAX_M = G4_RESCUE_FACTOR * G4_M_CAL_RMSE_REF_M
E3_M_CAL_RMF1_REF = 0.3524263522759741
FLUTE_RATIO_MAX = 2.0
STRIPE_FACTOR_VS_D = 0.75
DD_BASIN_MIN = 0.75
DD_BASIN_MAX = 1.25
EXEC_ATTEMPT = "ATT-109-E"
PRIOR_B_ATTEMPT = "ATT-108-B"
PRIOR_D_ATTEMPT = "ATT-108-D"
PRIOR_F_ATTEMPT = "ATT-108-F"
PRIOR_H_ATTEMPT = "ATT-108-H"
PRIOR_J_ATTEMPT = "ATT-108-J"
PRIOR_L_ATTEMPT = "ATT-108-L"
PRIOR_N_ATTEMPT = "ATT-108-N"
PRIOR_C109_ATTEMPT = "ATT-109-C"
BOUNDARY_B = "IC_EDGES"
BOUNDARY_D = "MEASURED_EDGE_BAND"
ROUTING_NONE = "NONE"
ROUTING_D8 = "D8"
ROUTING_IMFD = "IMFD_P2"
ROUTING_HYBRID = "HYBRID_IMFD_P12"
ACRIT_NONE_STR = ""
ACRIT_ZERO_STR = "0.0"
ACRIT_H_STR = "50000.0"
DHILL_NONE_STR = ""
DHILL_BASE_STR = "0.005"
DHILL_MID_STR = "0.0125"
DHILL_HIGH_STR = "0.025"

ENGINE_FIXED = {
    "dx": 25.0, "dy": 25.0, "n_steps": 300, "duration_yr": 150000.0,
    "outlet_mask": 15, "bc_mode": 0, "routing_mode": 2, "mfd_p": 2.0,
    "z0": 0.0, "sx": 0.0, "sy": 0.0, "H0": 0.0, "noise_rms": 0.0,
    "runoff_r": 1.0, "m_exp": 0.5, "V_settle": 1.0, "H_star": 0.5, "phi": 0.3, "F_f": 0.2,
    "A_crit": 0.0, "space_gs_iters": 6,
    "D_hill": 0.025, "S_crit": 1.25, "alpha_crit": 0.92, "diff_2d_iso": 1,
    "mech_id": 5, "uniform_U": 3.0e-4,
    "n_inflows": 0, "record_stride": 0, "lith_mode": 0,
    "lith_log_blend": 0, "cliff_diff_enable": 0, "joint_amp": 0.0, "micro_rough_m": 0.0,
    "inflow_L_inf_m": 0.0, "range_convex_shoulder": 0, "omega_crit": 30.0, "sy_hw": 0.0,
    "K_s_rule": "K_s = K_r",
    "init_R_override": "IC_BC (cp108c frozen npz key IC_BC; equals IC outside the 8-cell measured-edge band)",
    "init_H_override": "zeros",
    "unit_noise": "NULL",
}
ENGINE_ONLY_DIFF_KEY_VS_109B = "uniform_U"
ENGINE_DIFF_KEYS_VS_I = ["omega_crit", "uniform_U"]
ENGINE_DIFF_KEYS_VS_E = ["D_hill", "omega_crit", "uniform_U"]
ENGINE_DIFF_KEYS_VS_K = ["D_hill", "omega_crit", "uniform_U"]
ENGINE_DIFF_KEYS_VS_G = ["A_crit", "D_hill", "omega_crit", "uniform_U"]
ENGINE_DIFF_KEYS_VS_M = ["D_hill", "omega_crit", "routing_mode", "uniform_U"]
ENGINE_DIFF_KEYS_VS_C = ["D_hill", "omega_crit", "routing_mode", "uniform_U"]
ENGINE_DIFF_KEYS_VS_A = ["D_hill", "init_R_override", "omega_crit", "routing_mode", "uniform_U"]

# Keys whose values must equal ATT-108-A, C, E, G, I, K, M and ATT-109-B frozen_design exactly.
SHARED_FROZEN_KEYS = ["site", "flow_routing", "holdout", "initial_condition", "metrics",
                      "comparable_trial_rule", "caps"]

TRIALS = [
    {"index": 34, "id": "K1_U30_OMEGA30_DHILL025_Kr_1e-06", "kind": "candidate", "attempt": EXEC_ATTEMPT, "K_r": 1.0e-6,
     "solver_calls": 1,
     "paired_att109c_trial": {"index": 30, "id": "J1_OMEGA30_DHILL025_Kr_1e-06"},
     "paired_att108f_trial": {"index": 10, "id": "E1_MFD_Kr_1e-06"},
     "paired_att108j_trial": {"index": 18, "id": "G1_DHILL_Kr_1e-06"},
     "paired_att108n_trial": {"index": 26, "id": "I1_HYBRID_Kr_1e-06"},
     "paired_att108l_trial": {"index": 22, "id": "H1_DHILL_MID_Kr_1e-06"},
     "paired_att108h_trial": {"index": 14, "id": "F1_ACRIT_Kr_1e-06"},
     "paired_att108d_trial": {"index": 6, "id": "D1_BC_Kr_1e-06"},
     "paired_att108b_trial": {"index": 2, "id": "C1_Kr_1e-06"}},
    {"index": 35, "id": "K2_U30_OMEGA30_DHILL025_Kr_3e-06", "kind": "candidate", "attempt": EXEC_ATTEMPT, "K_r": 3.0e-6,
     "solver_calls": 1,
     "paired_att109c_trial": {"index": 31, "id": "J2_OMEGA30_DHILL025_Kr_3e-06"},
     "paired_att108f_trial": {"index": 11, "id": "E2_MFD_Kr_3e-06"},
     "paired_att108j_trial": {"index": 19, "id": "G2_DHILL_Kr_3e-06"},
     "paired_att108n_trial": {"index": 27, "id": "I2_HYBRID_Kr_3e-06"},
     "paired_att108l_trial": {"index": 23, "id": "H2_DHILL_MID_Kr_3e-06"},
     "paired_att108h_trial": {"index": 15, "id": "F2_ACRIT_Kr_3e-06"},
     "paired_att108d_trial": {"index": 7, "id": "D2_BC_Kr_3e-06"},
     "paired_att108b_trial": {"index": 3, "id": "C2_Kr_3e-06"}},
    {"index": 36, "id": "K3_U30_OMEGA30_DHILL025_Kr_1e-05", "kind": "candidate", "attempt": EXEC_ATTEMPT, "K_r": 1.0e-5,
     "solver_calls": 1,
     "paired_att109c_trial": {"index": 32, "id": "J3_OMEGA30_DHILL025_Kr_1e-05"},
     "paired_att108f_trial": {"index": 12, "id": "E3_MFD_Kr_1e-05"},
     "paired_att108j_trial": {"index": 20, "id": "G3_DHILL_Kr_1e-05"},
     "paired_att108n_trial": {"index": 28, "id": "I3_HYBRID_Kr_1e-05"},
     "paired_att108l_trial": {"index": 24, "id": "H3_DHILL_MID_Kr_1e-05"},
     "paired_att108h_trial": {"index": 16, "id": "F3_ACRIT_Kr_1e-05"},
     "paired_att108d_trial": {"index": 8, "id": "D3_BC_Kr_1e-05"},
     "paired_att108b_trial": {"index": 4, "id": "C3_Kr_1e-05"}},
    {"index": 37, "id": "K4_U30_OMEGA30_DHILL025_Kr_3e-05", "kind": "candidate", "attempt": EXEC_ATTEMPT, "K_r": 3.0e-5,
     "solver_calls": 1,
     "paired_att109c_trial": {"index": 33, "id": "J4_OMEGA30_DHILL025_Kr_3e-05"},
     "paired_att108f_trial": {"index": 13, "id": "E4_MFD_Kr_3e-05"},
     "paired_att108j_trial": {"index": 21, "id": "G4_DHILL_Kr_3e-05"},
     "paired_att108n_trial": {"index": 29, "id": "I4_HYBRID_Kr_3e-05"},
     "paired_att108l_trial": {"index": 25, "id": "H4_DHILL_MID_Kr_3e-05"},
     "paired_att108h_trial": {"index": 17, "id": "F4_ACRIT_Kr_3e-05"},
     "paired_att108d_trial": {"index": 9, "id": "D4_BC_Kr_3e-05"},
     "paired_att108b_trial": {"index": 5, "id": "C4_Kr_3e-05"}},
]


def _softplus_cpp(u, w):
    """Overflow-free C^1 softplus mirroring space_lem.cpp L23-L30 verbatim."""
    u = float(u)
    w = float(w)
    if w <= 1.0e-12:
        return u if u > 0.0 else 0.0
    x = u / w
    if x > 35.0:
        return u
    if x < -35.0:
        return 0.0
    return (u + w * math.log1p(math.exp(-x))) if x > 0.0 else (w * math.log1p(math.exp(x)))


def _ksn_eq_space_roots(K_r, omega_c=OMEGA_CRIT_VAL, omega_w=OMEGA_W_VAL, uniform_U=None):
    """Compute steady-state SPACE equilibrium steepness k_sn_eq (m) for no-threshold,
    sharp-threshold quadratic (X - omega_c)(1 - b/X) = a, and exact smooth C++
    softplus(X - omega_c, omega_w)*(1 - b/X) = a at given uniform_U (defaults to
    ENGINE_FIXED['uniform_U'] = 3.0e-4 m/yr)."""
    U = float(ENGINE_FIXED["uniform_U"] if uniform_U is None else uniform_U)
    Ff = float(ENGINE_FIXED["F_f"])
    V = float(ENGINE_FIXED["V_settle"])
    r = float(ENGINE_FIXED["runoff_r"])
    Kr = float(K_r)
    Ks = Kr
    a = U / Kr
    b = (1.0 - Ff) * U * V / (Ks * r)
    no_thr = a + b
    B = omega_c + a + b
    sharp = 0.5 * (B + math.sqrt(B * B - 4.0 * omega_c * b))
    lo, hi = max(b + 1.0e-12, 1.0e-9), max(300.0, sharp * 2.0)
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if _softplus_cpp(mid - omega_c, omega_w) * (1.0 - b / mid) - a < 0.0:
            lo = mid
        else:
            hi = mid
    smooth = 0.5 * (lo + hi)
    return {
        "uniform_U_m_yr": U,
        "no_threshold_m": no_thr,
        "sharp_threshold_m": sharp,
        "sharp_vs_no_thr_factor": sharp / no_thr,
        "smooth_softplus_m": smooth,
        "smooth_vs_no_thr_factor": smooth / no_thr,
        "smooth_vs_sharp_rel_diff_pct": 100.0 * (smooth / sharp - 1.0),
    }


_KSN_U30_1E5 = _ksn_eq_space_roots(1.0e-5, uniform_U=UNIFORM_U_COAST_RANGE_M_YR)
_KSN_U30_3E5 = _ksn_eq_space_roots(3.0e-5, uniform_U=UNIFORM_U_COAST_RANGE_M_YR)
_KSN_U15_1E5 = _ksn_eq_space_roots(1.0e-5, uniform_U=UNIFORM_U_NOMINAL_M_YR)
_KSN_U15_3E5 = _ksn_eq_space_roots(3.0e-5, uniform_U=UNIFORM_U_NOMINAL_M_YR)

FROZEN = {
    "schema": "v9.9d-cp109d-frozen-design-v1",
    "checkpoint": "CP109",
    "attempt": "ATT-109-D",
    "execution_attempt_label": EXEC_ATTEMPT,
    "predecessors": {
        "att108ab": {
            "preregistration": "ATT-108-A", "execution": PRIOR_B_ATTEMPT,
            "selected_trial_index_as_recorded": 4,
            "selected_trial_id_as_recorded": "C3_Kr_1e-05",
        },
        "att108cd": {
            "preregistration": "ATT-108-C", "execution": PRIOR_D_ATTEMPT,
            "selected_trial_index_as_recorded": 8,
            "selected_trial_id_as_recorded": "D3_BC_Kr_1e-05",
        },
        "att108ef": {
            "preregistration": "ATT-108-E", "execution": PRIOR_F_ATTEMPT,
            "selected_trial_index_as_recorded": 12,
            "selected_trial_id_as_recorded": "E3_MFD_Kr_1e-05",
        },
        "att108gh": {
            "preregistration": "ATT-108-G", "execution": PRIOR_H_ATTEMPT,
            "selected_trial_index_as_recorded": 17,
            "selected_trial_id_as_recorded": "F4_ACRIT_Kr_3e-05",
            "hypothesis_H_ACRIT_verdict_as_certified": "FALSIFIED",
        },
        "att108ij": {
            "preregistration": "ATT-108-I", "execution": PRIOR_J_ATTEMPT,
            "selected_trial_index_as_recorded": 20,
            "selected_trial_id_as_recorded": "G3_DHILL_Kr_1e-05",
            "hypothesis_H_DHILL_verdict_as_certified": "FALSIFIED",
        },
        "att108kl": {
            "preregistration": "ATT-108-K", "execution": PRIOR_L_ATTEMPT,
            "selected_trial_index_as_recorded": 24,
            "selected_trial_id_as_recorded": "H3_DHILL_MID_Kr_1e-05",
            "hypothesis_H_DHILL_MID_verdict_as_certified": "FALSIFIED",
        },
        "att108mn": {
            "preregistration": "ATT-108-M", "execution": PRIOR_N_ATTEMPT,
            "selected_trial_index_as_recorded": 28,
            "selected_trial_id_as_recorded": "I3_HYBRID_Kr_1e-05",
            "hypothesis_H_HYBRID_verdict_as_certified": "FALSIFIED",
        },
        "att109a": {
            "design_proposal": "ATT-109-A",
            "review_verdict": "APPROVE_V99A_CP109A_DESIGN_PROPOSAL",
            "selected_hypothesis": "H_OMEGA_DHILL",
            "literature_survey_scope": "50 verified primary sources (48 with publisher DOIs + 2 classic book/supplement chapters without publisher DOIs)",
        },
        "att109b_r1_hold": {
            "package_dir": CP109B_R1_REL,
            "review_file": CP109B_R1_REL + "/V99B_CP109B_INDEPENDENT_READINESS_REVIEW.md",
            "review_sha256": "05afec2c4ac699b9ea0510b0a7b32251c46237c3410184a4724933bc5ae3fd52",
            "review_verdict": "HOLD_V99B_CP109B_READINESS",
        },
        "att109bc": {
            "preregistration": "ATT-109-B-R2", "execution": PRIOR_C109_ATTEMPT,
            "package_dir": CP109BC_REL,
            "readiness_review_sha256": "076ad8ede611bbc063e1985ae69cb15b4e95f6831115d31e673ffa9728d4b224",
            "outcome_audit_sha256": "e490bfe90211b3891af12deaeaa0775eb1aef181c7eabcf4c8ed782f5d74cc15",
            "selected_trial_index_as_recorded": 33,
            "selected_trial_id_as_recorded": "J4_OMEGA30_DHILL025_Kr_3e-05",
            "hypothesis_H_OMEGA_DHILL_verdict_as_certified": "FALSIFIED",
            "certified_subclauses_passed": "6/7 (1b, 2a, 2b, 2c, 3a, 3b PASS; ONLY 1a failed: J4 48.473 m vs E3 46.607 m due to -21.218 m uniform bias, bias^2 = 19.16% of MSE; J4 unbiased M_CAL RMSE = 43.583 m #1/33)",
        },
        "relationship": "All 143 CP108/base pinned files + 6 CP109-A files + 6 immutable ATT-109-B-R1 files + 19 certified ATT-109-B-R2/C files (174 unique upstream pins total; trials 1-33 and recorded selections 4 C3, 8 D3, 12 E3, 17 F4, 20 G3, 24 H3, 28 I3, 33 J4) stand untouched and are pinned read-only by sha256",
    },
    "single_change": "Pure single-factor test relative to certified ATT-109-B-R2/C (J1..J4: routing_mode = 2, mfd_p = 2.0, A_crit = 0.0, D_hill = 0.025 m^2/yr, omega_crit = 30.0 m^1.5/yr^0.5, IC_BC, unmodified E0_LOCKED libspace_lem_1239dfd52731.dylib, fixed T = 150 kyr, n_steps = 300, dt = 500 yr): uniform_U changes from 1.5e-4 m/yr (0.15 mm/yr) to 3.0e-4 m/yr (0.30 mm/yr, exact 2x; space_lem.cpp L302-L303, L409, L417-L421, L741, L747-L751, L2173, L2208-L2221). Across all 90 SimConfig fields, ONLY uniform_U differs vs ATT-109-B/C, ONLY [omega_crit, uniform_U] differ vs ATT-108-I/J, and ONLY [D_hill, omega_crit, uniform_U] differ vs certified best balanced base ATT-108-E/F.",
    "site": {
        "id": "ELDER_CREEK_USGS_11475560",
        "selected_alternative": "A",
        "grid": {"ny": NY, "nx": NX, "dx_m": DX, "origin": "lower (row 0 = south)",
                 "crs": "EPSG:26910", "roi_utm_bounds_EminEmaxNminNmax": [443675.0, 451725.0, 4392450.0, 4399275.0],
                 "cell_center_rule": "E = E_min + (i + 0.5) * dx ; N = N_min + (j + 0.5) * dx"},
        "outlet_rc": [220, 45],
        "m_basin_cells": 27033,
    },
    "flow_routing": {
        "depression_handling": "Barnes (2014) priority-flood seeded with all ROI perimeter cells; heap key (z, row, col); "
                               "neighbor order E,SE,S,SW,W,NW,N,NE (row-1 = south); filled z >= parent + eps*d, eps = 1e-5 m per cardinal step (x sqrt2 diagonal)",
        "eps_m": 1.0e-5,
        "d8": "interior cells only; steepest strictly-positive drop (z - z_nb)/(dx*d); first maximum in E..NE order wins ties; perimeter cells are sinks",
        "accumulation": "cell area 625 m2 summed downstream in descending filled-z order",
    },
    "holdout": {
        "roots_rc": [[168, 183], [176, 154]],
        "rule": "M_HOLD = (D8 upstream(root1) OR upstream(root2)) AND M_BASIN; M_CAL = M_BASIN AND NOT M_HOLD",
        "expected_hold_area_frac": 0.331150815669737,
        "hold_frac_abs_tol": 0.002,
        "min_obs_channel_len_m_each_side": 5000.0,
        "channel_len_area_threshold_km2": 0.10,
        "contiguity_rule": "CP108 non-retroactive rule: M_HOLD may be exactly 2 complete D8 tributary sub-basins (2 4-connected components); M_CAL must be 1 component",
        "source": "D2 intake receipt gateC2SplitDetails.splitDiagnostics.nearestRejectedCandidates[0] (written 2026-12-18, before CP108)",
    },
    "initial_condition": {"method": "scipy.ndimage.gaussian_filter on full-ROI obsH", "sigma_m": 400.0,
                          "sigma_cells": 16.0, "mode": "reflect", "truncate": 4.0,
                          "shared_by_all_trials": True},
    "metrics": {
        "masks": ["M_CAL", "M_HOLD", "M_BASIN"],
        "rmse": "sqrt(mean((z - obs)^2)) over mask cells, no vertical shift or registration; bias = mean(z - obs) (diagnostic)",
        "main_channel_area_km2": 0.25,
        "main_channel_tolerance_cells": 2,
        "main_channel_tolerance_m": 50.0,
        "f1": "channels from full-ROI surfaces; P = |sim_ch in mask within 2 cells (EDT) of obs_ch| / |sim_ch in mask|; "
              "R = |obs_ch in mask within 2 cells of sim_ch| / |obs_ch in mask|; F1 = 2PR/(P+R); 0 if either set empty",
        "dd_area_km2": 0.10,
        "dd": "sum of D8 flow-step length (25 m cardinal, 25*sqrt2 diagonal) of cells with A >= 0.10 km2 inside mask / mask area (km/km2)",
        "dd_ratio": "Dd_sim / Dd_obs; also |ln ratio| (null if Dd_sim == 0)",
        "archived_obs_DdD8_km_per_km2": 2.0065329791383935,
    },
    "post_run_scoring_extractor_note": "Post-run scoring (RMSE, F1, Dd ratio, network-geometry diagnostics) uses the exact same D8 extractor as ATT-108-A/B, C/D, E/F, G/H, I/J, K/L, M/N and ATT-109-B/C (61 AST-verified definitions) to preserve strict apples-to-apples comparability across all 37 benchmark trials and fixed observed target masks.",
    "targets_and_masks": {
        "att108a_source": "ATT-108-A frozen npz (att108a_npz, pinned by sha256) keys obs, IC, M_BASIN, M_CAL, M_HOLD, OBS_MAIN_CH, OBS_DD_CH; referenced, not copied",
        "att108c_source": "ATT-108-C frozen npz (att108c_npz, pinned by sha256) keys IC_BC, M_BAND_CHANGED; referenced, not copied",
        "no_local_npz": True,
        "identity_rule": "arrays are read from the pinned ATT-108-A and ATT-108-C npz archives and must equal fresh recomputations from pinned obsH (IC within 1e-9 m, all others array_equal)",
    },
    "boundary_correction": {
        "id": BOUNDARY_D,
        "band_width_cells": BAND_W,
        "band_width_m": BAND_W * DX,
        "distance": "d = min(row, ny-1-row, col, nx-1-col): Chebyshev cell distance to the nearest grid edge; band = cells with d <= 7",
        "weight": "w = 1 - d/8 (w = 1 on the edge ring d = 0, w = 0.125 at d = 7)",
        "formula": "IC_BC = w*obs + (1-w)*IC on band cells (float64, evaluated exactly as written); IC_BC = IC (exact copy) on all other cells",
        "edge_ring": "d = 0 cells equal obs exactly and remain Dirichlet (bc_mode 0, outlet_mask 15: all four ROI edges held at their init_R value, no uplift)",
        "npz": "cp108c_frozen_inputs.npz keys IC_BC (float64, 273x322) and M_BAND_CHANGED (bool, IC_BC != IC)",
        "invariants": [
            "no band cell is in M_BASIN (hence none in M_CAL or M_HOLD)",
            "minimum centre-to-centre distance from any band cell to any M_BASIN cell >= 475 m",
            "IC_BC == IC exactly on every M_BASIN cell and on every non-band cell",
            "IC_BC == obs exactly on the edge ring",
            "M_BAND_CHANGED is a subset of the band",
        ],
        "min_band_to_basin_distance_m_required": 475.0,
        "obs_use_disclosure": "IC_BC uses measured (obs) elevations inside the 200 m perimeter collar band, which lies outside every scoring mask (>= 475 m from M_BASIN). This is a small, explicit use of observed data for the boundary only; it was recommended by the certified ATT-108-B outcome audit section 7.",
    },
    "uplift_omega_dhill_mechanism_change": {
        "base_configuration": "Certified ATT-109-B-R2 / ATT-109-C (J1..J4: routing_mode = 2, mfd_p = 2.0, A_crit = 0.0, D_hill = 0.025 m^2/yr, omega_crit = 30.0 m^1.5/yr^0.5, IC_BC, T = 150 kyr, n_steps = 300, dt = 500 yr). Single-factor change uniform_U: 1.5e-4 -> 3.0e-4 m/yr (exact 2x).",
        "from_uniform_U_m_yr": UNIFORM_U_NOMINAL_M_YR,
        "to_uniform_U_m_yr": UNIFORM_U_COAST_RANGE_M_YR,
        "uplift_multiplier": 2.0,
        "duration_yr": UPLIFT_DURATION_YR,
        "n_steps": 300,
        "dt_yr": 500.0,
        "cumulative_uplift_U_T_m": UPLIFT_TOTAL_M,
        "prior_cumulative_uplift_U_T_m": UNIFORM_U_NOMINAL_M_YR * UPLIFT_DURATION_YR,
        "interior_uplifted_cells": INTERIOR_CELLS,
        "perimeter_dirichlet_zero_uplift_cells": NY * NX - INTERIOR_CELLS,
        "expected_total_tectonic_solid_m3": EXPECTED_TECTONIC_SOLID_M3,
        "omega_crit": OMEGA_CRIT_VAL,
        "softplus_width_omega_w": OMEGA_W_VAL,
        "D_hill_m2_yr": DHILL_HIGH_M2_YR,
        "A_crit_m2": SOLVER_ACRIT_M2,
        "routing_mode": IMFD_ROUTING_MODE,
        "mfd_p": IMFD_MFD_P,
        "S_crit": SCRIT_SLOPE,
        "alpha_crit": 0.92,
        "diff_2d_iso": 1,
        "published_coast_range_literature_anchors": [
            {
                "citation": "Fuller, T. K., Perg, L. A., Willenbring, J. K., & Lepper, K. (2009). Field evidence for climate-driven changes in sediment supply leading to strath terrace formation. Geology, 37(5), 467-470.",
                "doi": "10.1130/G25487A.1",
                "published_rate_range_mm_yr": "0.20-0.40 mm/yr regional Coastal Belt / South Fork Eel River Late Pleistocene bedrock incision & rock uplift (modern 10Be basin-average erosion ~0.16-0.18 mm/yr)",
            },
            {
                "citation": "Rempe, D. M., & Dietrich, W. E. (2014). A bottom-up control on fresh-bedrock topography under landscapes. PNAS, 111(18), 6576-6581.",
                "doi": "10.1073/pnas.1314787111",
                "published_rate_range_mm_yr": "0.20-0.40 mm/yr Elder Creek / Coast Range uplift context; exact midpoint = 0.30 mm/yr (3.0e-4 m/yr)",
            },
        ],
        "zero_holdout_tuning_justification": {
            "IC_M_BASIN_ridge_top20_deficit_m": -44.503278,
            "IC_M_CAL_ridge_top20_deficit_m": -40.039318,
            "ATT109C_J4_M_CAL_bias_m": -21.21759122029127,
            "ATT109C_J4_M_CAL_unbiased_rmse_m": 43.58287015569725,
            "ATT109C_J4_M_CAL_bias_sq_frac_mse": 0.19159689768469146,
            "nominal_U_T_m": 22.5,
            "published_midpoint_U_T_m": 45.0,
            "extra_uplift_increment_m": 22.5,
            "holdout_used_in_parameter_choice": False,
        },
        "cpp_lines_verified": {
            "SimConfig_mech_id_uniform_U": "L302-L303",
            "precompute_tectonics_mech5": "L409, L417-L421, L2173",
            "compute_tectonic_field_fast": "L741, L747-L751",
            "incremental_uplift_step_loop": "L2208-L2221",
            "softplus": "L23-L30",
            "SimConfig_omega_crit": "L369",
            "omega_params": "L1379-L1381",
            "Kr_eff_linearization": "L1557-L1563",
            "Er_throttled_vs_Es_cap_unthrottled": "L1610-L1614, L1640",
            "gs_min_two_passes_break": "L1651",
            "hillslope_diffusive_bedrock_stripping": "L2056-L2074",
            "run_space_lem_entry": "L2077",
            "precompute_jointing_and_micro": "L2165",
            "compute_solid_mass": "L2177-L2183",
            "imfd_dispatch": "L2234-L2235",
            "cumulative_rel_mass_residual": "L2276-L2282",
        },
        "equilibrium_steepness_k_sn_eq_SPACE": {
            "U_3p0e-4_ATT109E": {
                "Kr_1e-05": _KSN_U30_1E5,
                "Kr_3e-05": _KSN_U30_3E5,
            },
            "U_1p5e-4_ATT109C_reference": {
                "Kr_1e-05": _KSN_U15_1E5,
                "Kr_3e-05": _KSN_U15_3E5,
            },
            "smooth_lift_vs_ATT109C": {
                "Kr_1e-05_ratio": _KSN_U30_1E5["smooth_softplus_m"] / _KSN_U15_1E5["smooth_softplus_m"],
                "Kr_3e-05_ratio": _KSN_U30_3E5["smooth_softplus_m"] / _KSN_U15_3E5["smooth_softplus_m"],
            },
            "note": "Exact sharp-threshold quadratic (X - 30)(1 - b/X) = a and exact C++ smooth softplus(X - 30, 3)*(1 - b/X) = a roots at U = 3.0e-4 m/yr: 74.310989 / 74.310988 m (-0.000001%, 1.376x no-thr, +49.3% vs ATT-109-C) at K_r = 1e-5, and 42.330303 / 42.283884 m (-0.110%, 2.349x no-thr, +20.3% vs ATT-109-C) at K_r = 3e-5.",
        },
        "physical_expectation_K3_vs_K4": "In certified ATT-109-C, J3 (K_r = 1e-5) already had positive M_CAL bias (+14.57 m) and under-incised Dd_basin (0.506), so doubling U to 0.30 mm/yr will push K3 higher while K4 (K_r = 3e-5, right edge of the fixed 4-point grid) is the decisive candidate where +22.50 m extra uplift directly offsets J4's -21.22 m bias while preserving J4's #1/33 unbiased shape (43.583 m), 0/0 steep slopes, and low max_H (8.56 m).",
        "cp78_dt_sensitivity_disclosure": "Prior CP78 / ATT-078-A verification documented dynamic-DAG and operator-splitting dt-sensitivity in E0_LOCKED step_fluvial_imfd_space. ATT-109-E results are therefore strictly scoped to the fixed discretization dt = 500 yr (300 steps over 150 kyr), matching ATT-108-B..N and ATT-109-C, with no timestep-convergence claim.",
        "untouched_catchment_generalization_reserve": "Elder Creek now spans 9 sequential attempts (37 cumulative trials across CP108 B/D/F/H/J/L/N + CP109 C/E). Even though M_HOLD / M_HOLD_WEST / M_HOLD_EAST are strictly reporting-only and never used in design, parameter choice, hypothesis thresholds, or trial selection, repeated inspection creates indirect adaptive exposure. Any true out-of-sample or field-generalization claim MUST be reserved for a completely untouched complete watershed (Gate-T0 -> Gate-T1 -> Gate-T2 starting with #1 U3b Noland Creek, NC).",
    },
    "striping_metrics": {
        "grid_orient_energy_ratio": {
            "symbol": "E_grid_iso",
            "domain": "tight bounding box of M_BASIN: rows [27..241], cols [44..292] (215 x 249 cells; IC_BC == IC identically on the entire bounding box)",
            "signal": "diff = z[rmin:rmax+1, cmin:cmax+1] - IC[rmin:rmax+1, cmin:cmax+1]; mean-subtracted over the box, multiplied by separable 2D Hann window outer(hanning(h), hanning(w)); null if diff == 0 identically (as for B0)",
            "spectrum": "P = abs(fft2(win_diff))**2; fx = fftfreq(w), fy = fftfreq(h), fr = hypot(fx, fy)",
            "wavelength_band": "2 to 4 cells: 0.25 <= fr <= 0.50 (31540 FFT bins)",
            "grid_orientation_bins": "ang = degrees(arctan2(fy, fx)) % 180.0; d45 = abs(((ang + 22.5) % 45.0) - 22.5) <= 5.0 deg around {0, 45, 90, 135} deg (7024 FFT bins; isotropic fraction 7024/31540)",
            "formula": "(sum(P[grid_band]) / sum(P[band])) / (count(grid_band) / count(band))",
        },
        "channel_set": "D8 channel cells with A >= 0.10 km2 inside M_BASIN (from the surface's own D8 topology)",
        "dir_entropy_bits": "Shannon entropy (base 2, max 3.0 bits) of the 8 D8 flow direction codes on the channel set",
        "straight_run_frac": "share of channel cells whose D8 receiver is an interior cell (not a perimeter sink) with the exact same D8 direction code",
        "parallel_lane_frac": {
            "definition": "share of channel cells (r, c) with D8 direction k having another channel cell (nr, nc) in the same channel set at perpendicular lattice offset s * (pr, pc) for s in {-2, -1, +1, +2} with the same D8 direction k and neither cell being the D8 receiver of the other",
            "d8_to_perp_step_rc": {
                "0_E_0_+1": [-1, 0], "1_SE_-1_+1": [-1, -1], "2_S_-1_0": [0, -1], "3_SW_-1_-1": [1, -1],
                "4_W_0_-1": [1, 0], "5_NW_+1_-1": [1, 1], "6_N_+1_0": [0, 1], "7_NE_+1_+1": [-1, 1],
            },
        },
    },
    "fluting_4_8_metrics": {
        "domain": "exact same tight bounding box of M_BASIN as E_grid_iso: rows [27..241], cols [44..292] (215 x 249 cells; IC_BC == IC identically on the entire bounding box)",
        "signal": "diff = z[rmin:rmax+1, cmin:cmax+1] - IC[rmin:rmax+1, cmin:cmax+1]; mean-subtracted over the box, multiplied by separable 2D Hann window outer(hanning(h), hanning(w)); P = abs(fft2(win_diff))**2",
        "wavelength_band": "disjoint 4 to 8 cells: 0.125 <= fr < 0.25 cycles/cell (7892 FFT bins; strictly disjoint from 2-4-cell band 0.25 <= fr <= 0.50)",
        "off_grid_bins": "exact complement of +-5.0 deg grid-aligned mask: ang = degrees(arctan2(fy, fx)) % 180.0; d45 = abs(((ang + 22.5) % 45.0) - 22.5) > 5.0 deg (6144 off-grid bins, 1748 grid-aligned bins; off_bin_frac = 6144/7892)",
        "P_off_4_8": "sum(P[off_grid_4_8]); reproduces ATT-108-F audit section 4.2 verbatim (obs 8.553e9, E3 1.360e10 = 1.59x obs, E4 5.389e10 = 6.30x obs)",
        "flute_ratio_4_8": "P_off_4_8(z - IC) / P_off_4_8(obs - IC)",
        "masked_basin_sensitivity": "descriptive cross-check zeroing all non-M_BASIN cells inside the tight bbox after M_BASIN-mean subtraction before the same 2D Hann FFT: P_off_4_8_masked_basin and flute_ratio_4_8_masked_basin",
    },
    "channel_density_diagnostics": {
        "never_used_for_selection": True,
        "does_not_alter_frozen_benchmark_csv_cols": True,
        "masks": ["M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"],
        "f1_25m": "1-cell (25 m) EDT tolerance F1, precision_25m and recall_25m computed via unchanged _f1(sim_main_ch, OBS_MAIN_CH, mask, tol_cells=1)",
        "buf_cov_50m_and_lift_50m": "buf_cov_50m = mean((EDT(~sim_main_ch) <= 2.0)[mask]) (0.0 if sim_main_ch is empty); spatial enrichment lift_50m = recall_50m / buf_cov_50m (null if buf_cov_50m == 0)",
        "rank_matched_f1": {
            "primary_audit_parity_definition": "Matches ATT-108-H outcome audit section 4.4 verbatim and is coordinate/tie-order invariant: let N_obs = |OBS_MAIN_CH & mask| and A_thr = sorted(A_sim[mask])[-N_obs] (the N_obs-th largest D8 drainage area inside mask). Define full-ROI rank-matched channel mask sim_ch_rm = (A_sim >= A_thr) and evaluate unchanged _f1(sim_ch_rm, OBS_MAIN_CH, mask, tol_cells) at tol_cells = 2 (rank_matched_f1_50m) and tol_cells = 1 (rank_matched_f1_25m).",
            "exact_n_row_major_companion": "Companion cross-check rank_matched_exact_n_f1_50m / rank_matched_exact_n_f1_25m restricting strictly inside mask to the exact top N_obs cells ranked by (A_sim, -row, -col) descending (np.lexsort((col, row, -A_sim))[:N_obs]). Across all 33 historical trials (trials 1-33), |rank_matched_f1_50m - rank_matched_exact_n_f1_50m| remains <= 0.0051 on M_HOLD (max 0.005022 on F1) and <= 0.0090 across all 5 masks (max 0.008944 on G2 M_HOLD_WEST).",
            "historical_33_trial_verified_bounds": {
                "max_abs_diff_M_HOLD_bound": 0.0051,
                "max_abs_diff_M_HOLD_observed": 0.0050222928304207715,
                "max_abs_diff_M_HOLD_trial": "F1_ACRIT_Kr_1e-06 (trial 14)",
                "max_abs_diff_all_5_masks_bound": 0.0090,
                "max_abs_diff_all_5_masks_observed": 0.008943563287968137,
                "max_abs_diff_all_5_masks_trial_mask": "G2_DHILL_Kr_3e-06 (trial 19) M_HOLD_WEST",
            },
            "audit_section_4_4_verified_targets": {
                "E3_M_HOLD": 0.3859, "F4_M_HOLD": 0.4039,
                "E3_M_HOLD_EAST": 0.2254, "F4_M_HOLD_EAST": 0.3906,
                "E3_M_HOLD_WEST": 0.6449, "F4_M_HOLD_WEST": 0.4302,
            },
        },
    },
    "diagnostic_breakdowns": {
        "never_used_for_selection": True,
        "holdout_subbasins": {
            "M_HOLD_WEST": "D8 upstream(root=(176, 154)) AND M_BASIN (3199 cells, 86 obs main-ch cells); scored with identical compute_metrics (RMSE, bias, F1, Dd ratio)",
            "M_HOLD_EAST": "D8 upstream(root=(168, 183)) AND M_BASIN (5753 cells, 142 obs main-ch cells); scored with identical compute_metrics (RMSE, bias, F1, Dd ratio)",
            "audit_parity": "reproduces ATT-108-F outcome audit section 4.1 and ATT-108-H outcome audit section 3.1/4.4 verbatim",
        },
        "steep_slope_and_relief": {
            "S_crit_m_per_m": 1.25,
            "max_slope_final_grid": "max over all horizontal/vertical grid faces of |z[j,i+1]-z[j,i]|/dx and |z[j+1,i]-z[j,i]|/dy (matches space_lem.cpp L2286-L2303 diag.max_slope_final exactly)",
            "basin_slope_4nb": "per-cell max cardinal face slope S_max4(r,c) = max(|z[r,c+-1]-z[r,c]|/dx, |z[r+-1,c]-z[r,c]|/dy) over in-bounds neighbors; reports max, count and fraction of M_BASIN cells with S_max4 > 1.25",
            "basin_slope_cgrad": "per-cell central-difference gradient magnitude S_cgrad = hypot(dz/dx, dz/dy) via numpy.gradient(z, 25.0); reports max, count and fraction of M_BASIN cells with S_cgrad > 1.25",
            "ridge_vs_channel_bias": "mean(z - obs) inside M_BASIN on (a) unchannelized hillslope zone A_obs < 5.0e4 m^2 (25471 cells), (b) upper-20% observed elevation ridge/divide zone obs >= p80(obs[M_BASIN]) (5407 cells), and (c) OBS_MAIN_CH (759 cells)",
        },
    },
    "baseline": {
        "trial_index": 1, "id": "B0_IC_NEUTRAL", "attempt": PRIOR_B_ATTEMPT, "rerun": False, "solver_calls": 0,
        "rule": "B0 is the same low-pass IC scored as-is. It is NOT re-run as a new trial; its row is seeded from the frozen ATT-109-C benchmark trend CSV (itself seeded verbatim from ATT-108-N, L, J, H, F, D and B) and its recomputed metrics must equal ATT-108-B/D/F/H/J/L/N and ATT-109-C trial 1 exactly (all 3 masks, every reported field), else execute refuses before results/ exists.",
    },
    "trials": TRIALS,
    "engine_fixed": ENGINE_FIXED,
    "selection_rule": "Among numerically valid comparable ATT-109-E candidates K1..K4 only: minimize M_CAL elevation RMSE; tie-break higher M_CAL main-channel F1 (select_candidate AST-identical to ATT-108-A/C/E/G/I/K/M and ATT-109-B). M_HOLD, M_HOLD_WEST and M_HOLD_EAST are strictly reporting-only and never used for selection. Prior recorded selections (4 C3, 8 D3, 12 E3, 17 F4, 20 G3, 24 H3, 28 I3, 33 J4) remain untouched.",
    "comparable_trial_rule": "rc == 0 AND diag.ok == 1 AND all terminal eta finite AND no cap abort AND no child error",
    "hypothesis_H_UPLIFT_OMEGA_DHILL": {
        "statement": "Raising uniform uplift from nominal 1.5e-4 m/yr to published Coast Range midpoint uniform_U = 3.0e-4 m/yr (0.30 mm/yr, exact 2x; U*T = 45.0 m over fixed T = 150 kyr, n_steps = 300, dt = 500 yr) atop certified ATT-109-C (omega_crit = 30.0, D_hill = 0.025, routing_mode = 2, mfd_p = 2.0, A_crit = 0.0, IC_BC, unmodified E0_LOCKED) passes ALL 4 hard numerical validity gates on ALL 4 trials K1..K4 AND ALL 7 strictly non-holdout-leaking falsification sub-clauses on selected K* (min M_CAL RMSE among numerically valid comparable K1..K4) and K4 (K_r = 3e-5): (1a) M_CAL rmse_m(K*) < 46.60748803779774 m (E3 exact); (1b) |M_CAL bias_m(K*)| < 10.0 m (bias-elimination mechanism gate vs J4 -21.22 m) AND M_CAL rmse_m(K4) <= 54.858027115054114 m (0.70 * G4 exact); (2a) tight-bbox flute_ratio_4_8(K*) <= 2.000000 (masked-M_BASIN & 2-8c spectrum companion); (2b) E_grid_iso(K*) <= 0.75 * E_grid_iso(D_matched); (2c) M_BASIN 4nb > 1.25 <= 13 cells (<= 0.05% of 27,033) on BOTH K* AND K4 AND max_H_final(K*) < 25.873394024683904 m (F4 exact; cgrad > 1.25 companion); (3a) 0.75 <= Dd_ratio_basin(K*) <= 1.25; (3b) rank_matched_f1_50m(M_CAL, K*) > 0.3524263522759741 (E3 exact).",
        "strictly_non_holdout_leaking": True,
        "hard_numerical_validity_all_4_trials": {
            "diag_ok": 1,
            "solid_pore_rel_closure_max": CLOSURE_REL_MAX,
            "total_diff_substeps_strict_lt": PCG_ITER_CAP_300_12_80,
            "total_diff_substeps_warning_ge_50pct": PCG_WARN_HALF_CAP,
            "edge_ring_equals_init": True,
        },
        "clauses": {
            "clause_1a_beat_E3_cal_rmse": {
                "metric": "M_CAL rmse_m(K*)",
                "operator": "<",
                "threshold": E3_M_CAL_RMSE_REF_M,
            },
            "clause_1b_bias_elimination_and_G4_ridge_rescue": {
                "abs_bias_metric": "|M_CAL bias_m(K*)|",
                "abs_bias_operator": "<",
                "abs_bias_threshold_m": ABS_BIAS_MAX_M,
                "k4_rmse_metric": "M_CAL rmse_m(K4)",
                "k4_rmse_operator": "<=",
                "factor_of_G4": G4_RESCUE_FACTOR,
                "ref_G4_M_CAL_rmse_m": G4_M_CAL_RMSE_REF_M,
                "k4_rmse_threshold_m": G4_RESCUE_RMSE_MAX_M,
            },
            "clause_2a_fluting_cap_on_K_star": {
                "metric": "flute_ratio_4_8(K*)",
                "operator": "<=",
                "threshold": FLUTE_RATIO_MAX,
                "companion_masked_basin_and_2_8c_reported": True,
            },
            "clause_2b_anti_striping_unchanged_gate": {
                "metric": "E_grid_iso(K*)",
                "operator": "<=",
                "factor_of_D_matched": STRIPE_FACTOR_VS_D,
            },
            "clause_2c_cp103_steep_slope_and_sediment_trap_guard": {
                "steep_K_star_metric": "M_BASIN basin_count_slope_4nb_gt_Scrit(K*)",
                "steep_K4_metric": "M_BASIN basin_count_slope_4nb_gt_Scrit(K4)",
                "max_cells": STEEP_4NB_CELLS_MAX,
                "max_frac": STEEP_4NB_FRAC_MAX,
                "max_H_final_K_star_metric": "diag.max_H_final(K*)",
                "max_H_final_operator": "<",
                "max_H_final_threshold_m": F4_MAX_H_FINAL_REF_M,
                "ref_J4_max_H_final_m": J4_MAX_H_FINAL_REF_M,
                "companion_cgrad_gt_1p25_logged": True,
            },
            "clause_3a_dd_ratio_basin_band": {
                "metric": "Dd_ratio_basin(K*)",
                "min_floor": DD_BASIN_MIN,
                "max_ceiling": DD_BASIN_MAX,
            },
            "clause_3b_cal_rank_matched_f1_improvement": {
                "metric": "rank_matched_f1_50m(M_CAL, K*)",
                "operator": ">",
                "threshold": E3_M_CAL_RMF1_REF,
            },
        },
        "outcomes": {
            "SUPPORTED": "ALL 4 trials K1..K4 comparable & numerically valid (diag.ok == 1, rel_closure_err <= 1e-11, total_diff_substeps < 288000, edge_ring_equals_init == True) AND ALL 7 sub-clauses (1a, 1b [|bias(K*)| < 10.0 m AND RMSE(K4) <= 54.858 m], 2a, 2b, 2c [both K* & K4 steep + K* max_H], 3a, 3b) pass",
            "FALSIFIED": "any completed trial fails hard numerical validity OR any non-required trial crashes/violates all-4 hard validity OR any comparable required trial (K* or K4) fails any sub-clause",
            "NOT_TESTABLE": "only if required K* or K4 is missing/crashed with undefined metrics (or all 4 trials pass hard validity with no failing clause yet a required metric is undefined)",
        },
        "preregistered_mece_fallback_tree": {
            "SUPPORTED": "Cryptographically lock winner theta_CP109 = (K_r(K*), uniform_U=3.0e-4, D_hill=0.025, omega_crit=30.0) + unmodified E0_LOCKED SHA-256 and advance to Untouched Complete-Watershed Blind Transfer (Gate-T0 -> Gate-T1 -> Gate-T2 starting with #1 U3b Noland Creek, NC; subject to Owner PERM_1..3).",
            "NOT_TESTABLE": "Diagnose crash/timeout/undefined-metric root cause offline before any new preregistration (0 retries inside ATT-109-E).",
            "FALSIFIED_F_NUM": "Hard numerical validity failed on any K1..K4 trial (diag.ok != 1, rel_closure_err > 1e-11, total_diff_substeps >= 288000, or edge_ring != init) -> halt U=0.30 mm/yr at dt=500 yr, diagnose stiffness/GS behavior offline, and route to Fallback F2 (A_crit=50,000 m^2, D_hill=0.025) or dt-diagnostic preregistration.",
            "FALSIFIED_F_POS_BIAS": "All 4 valid AND M_CAL bias_m(K*) >= +10.0 m -> U=0.30 mm/yr over-uplifted the basin relative to 150 kyr incision; route to bracket U=0.225 mm/yr (exact midpoint between 0.15 and 0.30) OR longer duration F1b (T=300 kyr, n_steps=600 at fixed dt=500 yr) / lower omega_crit=15.0 (omega_w=1.5).",
            "FALSIFIED_F_NEG_BIAS": "All 4 valid AND M_CAL bias_m(K*) <= -10.0 m -> negative vertical bias persisted despite U=0.30 mm/yr; route to upper published Coast Range rate U=0.40 mm/yr (Fuller et al. 2009 / Rempe & Dietrich 2014 upper bound) OR Fallback F1b (T=300 kyr, n_steps=600 at fixed dt=500 yr).",
            "FALSIFIED_F_MORPH": "All 4 valid AND |M_CAL bias_m(K*)| < 10.0 m (bias eliminated) YET any morphological/fluting/striping/steep/max_H/Dd/alignment gate (2a, 2b, 2c, 3a, 3b) failed (or K* beat E3 with all morph passing while non-selected K4 failed 1b ridge-rescue) -> route to Fallback F2 (A_crit=50,000 m^2 + D_hill=0.025) or higher D_hill / refined omega_crit.",
            "FALSIFIED_F_UNBIASED_FLOOR": "All 4 valid AND |M_CAL bias_m(K*)| < 10.0 m AND all morphology/fluting/striping/steep/Dd/alignment gates (2a, 2b, 2c, 3a, 3b) pass YET M_CAL rmse_m(K*) >= 46.607488 m (1a failed) -> uniform bias eliminated while unbiased error floor remains >= E3 under linear n=1 -> escalate to Tier-2 isolated C++ nonlinear n=1.5 implicit Newton-Raphson extension (PERM_4).",
        },
        "claim_boundary": "H_UPLIFT_OMEGA_DHILL = SUPPORTED measures ONLY present-day calibration RMSE improvement over E3, bias elimination (|M_CAL bias| < 10 m) & G4 ridge-collapse rescue, 4-8-cell fluting containment, D8 anti-striping, CP103 steep-slope/sediment-trap safety, balanced basin drainage density, and M_CAL rank-matched channel alignment on Elder Creek; it is NOT a claim of holdout improvement, out-of-sample field generalization (reserved strictly for untouched complete watershed Gate-T0..T2), geological/historical reconstruction, or formation-age/uplift-history proof.",
        "no_retuning": "no threshold, mask, metric, selection rule or engine value may change after any ATT-109-E metric exists",
    },
    "reporting": {
        "primary_paired_deltas": "per K: ATT-109-E minus ATT-109-C (K_k - J_k; exact single-factor uniform_U 1.5e-4 -> 3.0e-4 m/yr delta, omega_crit=30, D_hill=0.025, routing_mode=2, mfd_p=2, A_crit=0, IC_BC constant) for rmse, bias, f1, dd_ratio, channel_density on M_CAL, M_HOLD, M_BASIN, M_HOLD_WEST and M_HOLD_EAST; outlet-cell residual; main-channel mean residual; striping metrics; 4-8-cell fluting metrics; steep-slope/ridge-bias diagnostics; and unbiased RMSE decomposition",
        "vs_att108f": "per K: ATT-109-E minus ATT-108-F (K_k - E_k; vs certified best balanced base) for the same quantities",
        "vs_att108j": "per K: ATT-109-E minus ATT-108-J (K_k - G_k; exact two-factor [omega_crit, uniform_U] delta) for the same quantities",
        "vs_att108n": "per K: ATT-109-E minus ATT-108-N (K_k - I_k; vs Hybrid IMFD) for the same quantities",
        "vs_att108l": "per K: ATT-109-E minus ATT-108-L (K_k - H_k; vs D_hill = 0.0125) for the same quantities",
        "vs_att108h": "per K: ATT-109-E minus ATT-108-H (K_k - F_k; vs A_crit = 5e4 m^2) for the same quantities",
        "vs_att108d": "per K: ATT-109-E minus ATT-108-D (K_k - D_k; vs pure D8/BC) for the same quantities",
        "vs_att108b": "per K: ATT-109-E minus ATT-108-B (K_k - C_k) for the same quantities",
        "vs_B0": "every ATT-109-E candidate minus B0 (K_k - B0) for the same quantities",
        "holdout_wording": "M_HOLD (and M_HOLD_WEST / M_HOLD_EAST) results are stated only as changes relative to B0 and same-K predecessors (ATT-109-C, ATT-108-F, J, N, L, H, D, B); strictly reporting-only",
    },
    "trend": {
        "csv": "results/cp108_elder_creek_benchmark_trend.csv",
        "png": "results/cp108_elder_creek_benchmark_trend.png",
        "png_panels": 4,
        "seed": "frozen ATT-109-C benchmark trend CSV (att109c_trend_csv, sha256 verified first); rows 1-33 copied verbatim byte-for-byte with unchanged 25-column schema (trial_index..D_hill_m2_yr..call_wall_s)",
        "append": "numerically valid comparable ATT-109-E trials appended as trial indices 34-37 with attempt ATT-109-E, boundary MEASURED_EDGE_BAND, routing IMFD_P2, A_crit_m2 0.0 and D_hill_m2_yr 0.025",
        "column_added": None,
        "failures_csv": "results/cp109d_failures.csv, always created (header only if no failures); failed/non-comparable/hard-validity-failing trials go only there",
    },
    "caps": {"max_solver_calls": 4, "retries": 0, "per_call_wall_s": 3600.0, "total_wall_s": 3600.0,
             "results_storage_bytes": 52428800, "png_bytes_each": 3670016},
    "banner": "SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL, COAST RANGE UPLIFT U=0.30 MM/YR, OMEGA_CRIT=30 AND D_HILL=0.025 — NOT A HISTORICAL RECONSTRUCTION",
    "claim_limits": [
        "Present-day morphology consistency only (elevation RMSE, unbiased RMSE, main-channel F1, precision/lift/rank-matched F1, Dd ratio, striping, 4-8-cell fluting and steep-slope diagnostics vs measured 3DEP-derived 25 m surface).",
        "H_UPLIFT_OMEGA_DHILL = SUPPORTED tests ONLY the 7 non-holdout-leaking Elder Creek mechanism clauses + 4-trial hard numerical validity; it is NOT a claim of holdout improvement, out-of-sample generalization, geological/historical reconstruction, or field validation.",
        "Holdout (M_HOLD, M_HOLD_WEST, M_HOLD_EAST) is strictly reporting-only and stated only as change relative to B0 and same-K predecessors (ATT-109-C, ATT-108-F, J, N, L, H, D, B).",
        "Untouched-catchment generalization reserve: Elder Creek spans 9 sequential attempts (37 cumulative trials); true out-of-sample generalization claims are strictly reserved for an untouched complete watershed (Gate-T0 -> Gate-T1 -> Gate-T2 starting with #1 U3b Noland Creek, NC).",
        "Observed data enter the solver input only via the 200 m perimeter band (>= 500 m from M_BASIN, inherited from ATT-108-C/D) and the low-pass IC (inherited from ATT-108-A/B).",
        "CP78 E0_LOCKED step_fluvial_imfd_space dynamic-DAG dt-sensitivity caveat applies equally at U = 0.30 mm/yr and omega_crit = 30.0: results hold strictly at fixed dt = 500 yr (300 steps over 150 kyr), with no timestep-convergence claim.",
        "Hard numerical validity enforces diag.ok == 1, rel_closure_err <= 1e-11 (space_lem.cpp L2177-L2183, L2276-L2282), strict total_diff_substeps < 288,000 (warning >= 144,000), and edge_ring_equals_init == True on ALL 4 trials; 3.5 MiB per-PNG cap and 50 MiB total results cap enforced.",
        "No formation-age, uplift-history, geological-history, causal-history, historical-reconstruction or field-validation claims.",
        "uniform_U = 3.0e-4 m/yr (0.30 mm/yr) is literature-anchored regional Coast Range forcing (Fuller et al. 2009; Rempe & Dietrich 2014), not a paleo-uplift validation or historical reconstruction claim.",
        "CP107 ALT-2 freeze is preserved; no C++ code or binary is modified. All 174 unique upstream pinned files (143 CP108/base + 6 CP109-A + 6 immutable ATT-109-B-R1 + 19 certified ATT-109-B-R2/C) and prior selections (4 C3, 8 D3, 12 E3, 17 F4, 20 G3, 24 H3, 28 I3, 33 J4) stand untouched.",
    ],
}

# Code kept textually identical to ATT-108-A, C, E, G, I, K, M and ATT-109-B runners (39 names, AST-verified).
SHARED_CODE_NAMES = [
    "DENYLIST_SUBSTRINGS", "DX", "KR_GRID", "SQRT2", "D8_DIRS", "PF_EPS", "GRS80_A", "GRS80_F",
    "SIMCONFIG_FIELDS", "SIMDIAG_FIELDS", "TREND_COLS",
    "sha256_file", "check_denylist", "finite_or_none", "strict_json_load", "dumps_strict", "load_obs",
    "priority_flood_eps", "d8_topology", "upstream_mask", "count_cc4", "holdout_masks", "tm_forward",
    "make_ic", "_dd", "_f1", "compute_metrics", "parse_cpp_struct", "c_layout", "abi_check",
    "default_cfg_values", "trial_cfg_values", "_fill_cfg", "_solver_child_main",
    "run_solver_in_child", "SolverBudget", "hillshade", "_trend_row", "select_candidate",
]

# Code kept textually identical to ATT-108-C, E, G, I, K, M and ATT-109-B runners (7 additional names, AST-verified).
SHARED_C_CODE_NAMES = [
    "edge_distance", "make_ic_bc", "extra_diag", "_named_segments",
    "metrics_match_trend_row", "b0_summary_parity", "band_invariants",
]

# Code kept textually identical to ATT-108-E, G, I, K, M and ATT-109-B runners (5 additional striping names, AST-verified).
SHARED_E_CODE_NAMES = [
    "D8_PERP_STEPS", "_d8_dir_codes_from_recv", "compute_grid_orient_energy_ratio",
    "striping_metrics", "striping_sanity_controls",
]

# Code kept textually identical to ATT-108-G, I, K, M and ATT-109-B runners (3 additional fluting/steep-slope names, AST-verified).
SHARED_G_CODE_NAMES = [
    "compute_fluting_4_8", "fluting_sanity_controls", "steep_slope_and_relief_diag",
]

# Code kept textually identical to ATT-108-I, K, M and ATT-109-B runners (5 additional density/C++/guard/compare names, AST-verified).
SHARED_I_CODE_NAMES = [
    "compute_channel_density_diag", "channel_density_sanity_controls",
    "verify_cpp_dhill_equations", "check_review", "compare_block",
]

# Code kept textually identical to ATT-108-K, M and ATT-109-B runners (2 additional numerical-hygiene names, AST-verified).
SHARED_K_CODE_NAMES = [
    "compute_solid_pore_closure", "diffusion_substeps_audit",
]

# ----------------------------------------------------------------------------------------
# Generic helpers
# ----------------------------------------------------------------------------------------


class GuardError(RuntimeError):
    """Fail-closed refusal."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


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


def _verify_pin_table(repo_root, table, names=None):
    out = {}
    for name, pin in table.items():
        if names is not None and name not in names:
            continue
        check_denylist(pin["path"])
        p = Path(repo_root) / pin["path"]
        if not p.is_file():
            raise GuardError("pinned input missing: %s" % pin["path"])
        got = sha256_file(p)
        if got != pin["sha256"]:
            raise GuardError("sha256 mismatch for %s: %s" % (pin["path"], got))
        out[name] = {"path": pin["path"], "sha256": got, "bytes": p.stat().st_size}
    return out


def verify_pins(repo_root, names=None):
    return _verify_pin_table(repo_root, PINS, names)


def verify_ab_pins(repo_root, names=None):
    out = _verify_pin_table(repo_root, AB_PINS, names)
    if names is None:
        res = Path(repo_root) / A_REL / "results"
        files = sorted(p.name for p in res.iterdir())
        if len(files) != AB_RESULTS_FILE_COUNT:
            raise GuardError("ATT-108-B results/ file set changed (%d files)" % len(files))
    return out


def verify_cd_pins(repo_root, names=None):
    out = _verify_pin_table(repo_root, CD_PINS, names)
    if names is None:
        res = Path(repo_root) / C_REL / "results"
        files = sorted(p.name for p in res.iterdir())
        if len(files) != CD_RESULTS_FILE_COUNT:
            raise GuardError("ATT-108-D results/ file set changed (%d files)" % len(files))
    return out


def verify_ef_pins(repo_root, names=None):
    out = _verify_pin_table(repo_root, EF_PINS, names)
    if names is None:
        ed = Path(repo_root) / E_REL
        top_files = sorted(p.name for p in ed.iterdir() if p.is_file())
        if len(top_files) != EF_TOP_FILE_COUNT:
            raise GuardError("ATT-108-E top-level file set changed (%d files)" % len(top_files))
        res = ed / "results"
        files = sorted(p.name for p in res.iterdir())
        if len(files) != EF_RESULTS_FILE_COUNT:
            raise GuardError("ATT-108-F results/ file set changed (%d files)" % len(files))
    return out


def verify_gh_pins(repo_root, names=None):
    out = _verify_pin_table(repo_root, GH_PINS, names)
    if names is None:
        gd = Path(repo_root) / G_REL
        top_files = sorted(p.name for p in gd.iterdir() if p.is_file())
        if len(top_files) != GH_TOP_FILE_COUNT:
            raise GuardError("ATT-108-G top-level file set changed (%d files)" % len(top_files))
        res = gd / "results"
        files = sorted(p.name for p in res.iterdir())
        if len(files) != GH_RESULTS_FILE_COUNT:
            raise GuardError("ATT-108-H results/ file set changed (%d files)" % len(files))
    return out


def verify_ij_pins(repo_root, names=None):
    out = _verify_pin_table(repo_root, IJ_PINS, names)
    if names is None:
        id_dir = Path(repo_root) / I_REL
        top_files = sorted(p.name for p in id_dir.iterdir() if p.is_file())
        if len(top_files) != IJ_TOP_FILE_COUNT:
            raise GuardError("ATT-108-I top-level file set changed (%d files)" % len(top_files))
        res = id_dir / "results"
        files = sorted(p.name for p in res.iterdir())
        if len(files) != IJ_RESULTS_FILE_COUNT:
            raise GuardError("ATT-108-J results/ file set changed (%d files)" % len(files))
    return out


def verify_kl_pins(repo_root, names=None):
    out = _verify_pin_table(repo_root, KL_PINS, names)
    if names is None:
        kd_dir = Path(repo_root) / K_REL
        top_files = sorted(p.name for p in kd_dir.iterdir() if p.is_file())
        if len(top_files) != KL_TOP_FILE_COUNT:
            raise GuardError("ATT-108-K top-level file set changed (%d files)" % len(top_files))
        res = kd_dir / "results"
        files = sorted(p.name for p in res.iterdir())
        if len(files) != KL_RESULTS_FILE_COUNT:
            raise GuardError("ATT-108-L results/ file set changed (%d files)" % len(files))
    return out


def verify_mn_pins(repo_root, names=None):
    out = _verify_pin_table(repo_root, MN_PINS, names)
    if names is None:
        md_dir = Path(repo_root) / M_REL
        top_files = sorted(p.name for p in md_dir.iterdir() if p.is_file())
        if len(top_files) != MN_TOP_FILE_COUNT:
            raise GuardError("ATT-108-M top-level file set changed (%d files)" % len(top_files))
        res = md_dir / "results"
        files = sorted(p.name for p in res.iterdir())
        if len(files) != MN_RESULTS_FILE_COUNT:
            raise GuardError("ATT-108-N results/ file set changed (%d files)" % len(files))
    return out


def verify_cp109a_pins(repo_root, names=None):
    out = _verify_pin_table(repo_root, CP109A_PINS, names)
    if names is None:
        ad_dir = Path(repo_root) / CP109A_REL
        top_files = sorted(p.name for p in ad_dir.iterdir() if p.is_file())
        if len(top_files) != CP109A_TOP_FILE_COUNT:
            raise GuardError("CP109-A top-level file set changed (%d files)" % len(top_files))
        res_dir = ad_dir / "research"
        res_files = sorted(p.name for p in res_dir.iterdir() if p.is_file())
        if len(res_files) != CP109A_RESEARCH_FILE_COUNT:
            raise GuardError("CP109-A research/ file set changed (%d files)" % len(res_files))
    return out


def verify_cp109b_r1_pins(repo_root, names=None):
    out = _verify_pin_table(repo_root, CP109B_R1_PINS, names)
    if names is None:
        r1_dir = Path(repo_root) / CP109B_R1_REL
        top_files = sorted(p.name for p in r1_dir.iterdir() if p.is_file())
        if len(top_files) != CP109B_R1_TOP_FILE_COUNT:
            raise GuardError("ATT-109-B-R1 top-level file set changed (%d files)" % len(top_files))
        if (r1_dir / "results").exists():
            raise GuardError("ATT-109-B-R1 immutable HOLD dir unexpectedly has results/")
    return out


def verify_cp109bc_pins(repo_root, names=None):
    out = _verify_pin_table(repo_root, CP109BC_PINS, names)
    if names is None:
        bc_dir = Path(repo_root) / CP109BC_REL
        top_files = sorted(p.name for p in bc_dir.iterdir() if p.is_file())
        if len(top_files) != CP109BC_TOP_FILE_COUNT:
            raise GuardError("ATT-109-B-R2 top-level file set changed (%d files)" % len(top_files))
        res = bc_dir / "results"
        files = sorted(p.name for p in res.iterdir())
        if len(files) != CP109BC_RESULTS_FILE_COUNT:
            raise GuardError("ATT-109-C results/ file set changed (%d files)" % len(files))
    return out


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


def load_obs(repo_root):
    verify_pins(repo_root, names=["obsH_npz"])
    with np.load(Path(repo_root) / PINS["obsH_npz"]["path"], allow_pickle=False) as z:
        d = {k: z[k] for k in z.files}
    obs = np.ascontiguousarray(d["obsH_25m"], dtype=np.float64)
    if obs.shape != (NY, NX) or not np.all(np.isfinite(obs)):
        raise GuardError("obsH shape/finiteness check failed")
    if str(d["grid_origin"]) != "lower" or str(d["horizontal_crs"]) != "EPSG:26910":
        raise GuardError("obsH grid convention mismatch")
    if not np.allclose(d["roi_utm_bounds"], FROZEN["site"]["grid"]["roi_utm_bounds_EminEmaxNminNmax"]):
        raise GuardError("roi bounds mismatch")
    if float(d["grid_dx_m"][0]) != DX or list(map(int, d["outlet_rc"])) != FROZEN["site"]["outlet_rc"]:
        raise GuardError("dx/outlet mismatch")
    return d

# ----------------------------------------------------------------------------------------
# Flow routing (verbatim from ATT-108-A, C, E, G, I, K & M; identity verified by AST)
# ----------------------------------------------------------------------------------------
SQRT2 = math.sqrt(2.0)
D8_DIRS = ((0, 1, 1.0), (-1, 1, SQRT2), (-1, 0, 1.0), (-1, -1, SQRT2),
           (0, -1, 1.0), (1, -1, SQRT2), (1, 0, 1.0), (1, 1, SQRT2))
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
    """Return dict(zf, recv, L, A_m2, pits, cycles_ok) for a full-ROI surface."""
    zf = priority_flood_eps(z)
    ny, nx = zf.shape
    best_s = np.zeros((ny - 2, nx - 2))
    best_k = np.full((ny - 2, nx - 2), -1, dtype=np.int64)
    zc = zf[1:-1, 1:-1]
    for k, (dr, dc, df) in enumerate(D8_DIRS):
        zn = zf[1 + dr:ny - 1 + dr, 1 + dc:nx - 1 + dc]
        s = (zc - zn) / (dx * df)
        better = s > best_s
        best_s = np.where(better, s, best_s)
        best_k = np.where(better, k, best_k)
    dr_l = np.array([d[0] for d in D8_DIRS])
    dc_l = np.array([d[1] for d in D8_DIRS])
    df_l = np.array([d[2] for d in D8_DIRS])
    valid = best_k >= 0
    ks = np.where(valid, best_k, 0)
    rr = np.arange(1, ny - 1)[:, None] + dr_l[ks]
    cc = np.arange(1, nx - 1)[None, :] + dc_l[ks]
    recv = np.full((ny, nx), -1, dtype=np.int64)
    L = np.zeros((ny, nx))
    recv[1:-1, 1:-1] = np.where(valid, rr * nx + cc, -1)
    L[1:-1, 1:-1] = np.where(valid, dx * df_l[ks], 0.0)
    pits = int(np.sum(~valid))
    rf = recv.ravel()
    zff = zf.ravel()
    act = np.flatnonzero(rf >= 0)
    downhill_ok = bool(np.all(zff[rf[act]] < zff[act]))
    order = np.lexsort((np.arange(zff.size), -zff))  # descending filled z => topological
    A = np.full(zff.size, dx * dx)
    rl = rf.tolist()
    Al = A.tolist()
    for u in order.tolist():
        v = rl[u]
        if v >= 0:
            Al[v] += Al[u]
    A = np.asarray(Al).reshape(ny, nx)
    return {"zf": zf, "recv": recv, "L": L, "A_m2": A, "pits": pits, "downhill_ok": downhill_ok}


def upstream_mask(recv, root_rc):
    ny, nx = recv.shape
    rf = recv.ravel()
    donors = [[] for _ in range(rf.size)]
    for u, v in enumerate(rf.tolist()):
        if v >= 0:
            donors[v].append(u)
    root = int(root_rc[0]) * nx + int(root_rc[1])
    m = np.zeros(rf.size, dtype=bool)
    m[root] = True
    q = deque([root])
    while q:
        u = q.popleft()
        for p in donors[u]:
            if not m[p]:
                m[p] = True
                q.append(p)
    return m.reshape(ny, nx)


def count_cc4(mask):
    from scipy import ndimage
    _, n = ndimage.label(mask, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
    return int(n)


def holdout_masks(obs_topo, m_basin):
    roots = FROZEN["holdout"]["roots_rc"]
    m1 = upstream_mask(obs_topo["recv"], roots[0]) & m_basin
    m2 = upstream_mask(obs_topo["recv"], roots[1]) & m_basin
    m_hold = m1 | m2
    m_cal = m_basin & ~m_hold
    return m_hold, m_cal, m1, m2

# ----------------------------------------------------------------------------------------
# Projection (verbatim from ATT-108-A, C, E, G, I, K & M)
# ----------------------------------------------------------------------------------------
GRS80_A = 6378137.0
GRS80_F = 1.0 / 298.257222101


def tm_forward(lon_deg, lat_deg, lon0_deg=-123.0, k0=0.9996, fe=500000.0, fn=0.0):
    a, f = GRS80_A, GRS80_F
    n = f / (2.0 - f)
    e = 2.0 * math.sqrt(n) / (1.0 + n)
    n2, n3, n4, n5, n6 = n * n, n ** 3, n ** 4, n ** 5, n ** 6
    A = a / (1.0 + n) * (1.0 + n2 / 4.0 + n4 / 64.0 + n6 / 256.0)
    alpha = [
        n / 2.0 - 2.0 * n2 / 3.0 + 5.0 * n3 / 16.0 + 41.0 * n4 / 180.0 - 127.0 * n5 / 288.0 + 7891.0 * n6 / 37800.0,
        13.0 * n2 / 48.0 - 3.0 * n3 / 5.0 + 557.0 * n4 / 1440.0 + 281.0 * n5 / 630.0 - 1983433.0 * n6 / 1935360.0,
        61.0 * n3 / 240.0 - 103.0 * n4 / 140.0 + 15061.0 * n5 / 26880.0 + 167603.0 * n6 / 181440.0,
        49561.0 * n4 / 161280.0 - 179.0 * n5 / 168.0 + 6601661.0 * n6 / 7257600.0,
        34729.0 * n5 / 80640.0 - 3418889.0 * n6 / 1995840.0,
        212378941.0 * n6 / 319334400.0,
    ]
    lam = np.radians(np.asarray(lon_deg, dtype=np.float64) - lon0_deg)
    phi = np.radians(np.asarray(lat_deg, dtype=np.float64))
    sphi = np.sin(phi)
    t = np.sinh(np.arctanh(sphi) - e * np.arctanh(e * sphi))
    xi_p = np.arctan2(t, np.cos(lam))
    eta_p = np.arctanh(np.sin(lam) / np.sqrt(1.0 + t * t))
    xi = xi_p.copy()
    eta = eta_p.copy()
    for j, aj in enumerate(alpha, start=1):
        xi = xi + aj * np.sin(2 * j * xi_p) * np.cosh(2 * j * eta_p)
        eta = eta + aj * np.cos(2 * j * xi_p) * np.sinh(2 * j * eta_p)
    return fe + k0 * A * eta, fn + k0 * A * xi

# ----------------------------------------------------------------------------------------
# Inputs: ATT-108-A targets and ATT-108-C IC_BC (referenced by hash, never copied locally)
# ----------------------------------------------------------------------------------------


def make_ic(obs):
    from scipy import ndimage
    ic = FROZEN["initial_condition"]
    return np.ascontiguousarray(ndimage.gaussian_filter(obs, sigma=ic["sigma_cells"], mode=ic["mode"],
                                                        truncate=ic["truncate"]), dtype=np.float64)


def edge_distance(ny=NY, nx=NX):
    r = np.arange(ny)[:, None]
    c = np.arange(nx)[None, :]
    return np.minimum(np.minimum(r, ny - 1 - r), np.minimum(c, nx - 1 - c)).astype(np.int64)


def make_ic_bc(obs, ic, width=BAND_W):
    """IC_BC = w*obs + (1-w)*IC on the edge band (d < width, w = 1 - d/width); IC elsewhere."""
    obs = np.ascontiguousarray(obs, dtype=np.float64)
    ic = np.ascontiguousarray(ic, dtype=np.float64)
    d = edge_distance(*obs.shape)
    band = d < int(width)
    w = 1.0 - d.astype(np.float64) / float(width)
    out = ic.copy()
    out[band] = w[band] * obs[band] + (1.0 - w[band]) * ic[band]
    return np.ascontiguousarray(out, dtype=np.float64), band, d


def load_att108a_npz(repo_root):
    _verify_pin_table(repo_root, AB_PINS, names=["att108a_npz"])
    with np.load(Path(repo_root) / AB_PINS["att108a_npz"]["path"], allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def load_att108c_npz(repo_root):
    _verify_pin_table(repo_root, CD_PINS, names=["att108c_npz"])
    with np.load(Path(repo_root) / CD_PINS["att108c_npz"]["path"], allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def recompute_targets(repo_root):
    """Fresh recomputation of ATT-108-A targets and ATT-108-C IC_BC from pinned obsH."""
    d = load_obs(repo_root)
    obs = d["obsH_25m"]
    m_basin = np.asarray(d["M_BASIN"], dtype=bool)
    topo = d8_topology(obs)
    m_hold, m_cal, m_east, m_west = holdout_masks(topo, m_basin)
    ic = make_ic(obs)
    ic_bc, _, _ = make_ic_bc(obs, ic)
    arrs = {"obs": obs, "IC": ic, "M_BASIN": m_basin, "M_CAL": m_cal, "M_HOLD": m_hold,
            "M_HOLD_EAST": m_east, "M_HOLD_WEST": m_west,
            "OBS_MAIN_CH": topo["A_m2"] >= FROZEN["metrics"]["main_channel_area_km2"] * 1e6,
            "OBS_DD_CH": topo["A_m2"] >= FROZEN["metrics"]["dd_area_km2"] * 1e6,
            "IC_BC": ic_bc, "M_BAND_CHANGED": ic_bc != ic}
    return arrs, topo, d

# ----------------------------------------------------------------------------------------
# Metrics (verbatim from ATT-108-A, C, E, G, I, K & M; identical D8 extractor for all 33 trials)
# ----------------------------------------------------------------------------------------


def _dd(topo, mask):
    ch = topo["A_m2"] >= FROZEN["metrics"]["dd_area_km2"] * 1e6
    length_km = float(np.sum(topo["L"][ch & mask])) / 1000.0
    area_km2 = float(mask.sum()) * DX * DX / 1e6
    return length_km / area_km2


def _f1(sim_ch, obs_ch, mask, tol_cells):
    from scipy import ndimage
    s_in = sim_ch & mask
    o_in = obs_ch & mask
    ns, no = int(s_in.sum()), int(o_in.sum())
    if ns == 0 or no == 0 or not sim_ch.any() or not obs_ch.any():
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0, "n_sim": ns, "n_obs": no}
    d_to_obs = ndimage.distance_transform_edt(~obs_ch)
    d_to_sim = ndimage.distance_transform_edt(~sim_ch)
    P = float(np.sum(s_in & (d_to_obs <= tol_cells))) / ns
    R = float(np.sum(o_in & (d_to_sim <= tol_cells))) / no
    F = 0.0 if (P + R) == 0 else 2.0 * P * R / (P + R)
    return {"precision": P, "recall": R, "f1": F, "n_sim": ns, "n_obs": no}


def compute_metrics(z, obs, obs_topo, masks, sim_topo=None):
    if sim_topo is None:
        sim_topo = d8_topology(z)
    thr = FROZEN["metrics"]["main_channel_area_km2"] * 1e6
    tol = FROZEN["metrics"]["main_channel_tolerance_cells"]
    sim_ch = sim_topo["A_m2"] >= thr
    obs_ch = obs_topo["A_m2"] >= thr
    out = {}
    for name, m in masks.items():
        diff = z[m] - obs[m]
        rmse = float(np.sqrt(np.mean(diff * diff)))
        bias = float(np.mean(diff))
        f1 = _f1(sim_ch, obs_ch, m, tol)
        dd_s = _dd(sim_topo, m)
        dd_o = _dd(obs_topo, m)
        ratio = dd_s / dd_o if dd_o > 0 else None
        aln = abs(math.log(ratio)) if (ratio is not None and ratio > 0) else None
        out[name] = {"rmse_m": rmse, "bias_m": bias, "f1": f1["f1"], "precision": f1["precision"],
                     "recall": f1["recall"], "n_sim_main_ch": f1["n_sim"], "n_obs_main_ch": f1["n_obs"],
                     "dd_sim": dd_s, "dd_obs": dd_o, "dd_ratio": ratio, "abs_ln_dd_ratio": aln}
    return out


def extra_diag(z, arrs):
    """New CP108C diagnostics (not selection inputs): outlet / exit residuals, main-channel residuals."""
    obs = arrs["obs"]
    r, c = OUTLET_RC
    out = {"outlet_resid_m": float(z[r, c] - obs[r, c]), "outlet_z_m": float(z[r, c])}
    for name in ("M_CAL", "M_HOLD", "M_BASIN"):
        m = arrs["OBS_MAIN_CH"] & arrs[name]
        out["mc_resid_" + name] = float(np.mean(z[m] - obs[m]))
        out["mc_n_" + name] = int(m.sum())
    return out

# ----------------------------------------------------------------------------------------
# Striping & network-geometry diagnostics (verbatim from ATT-108-E, G, I, K & M; AST-verified)
# ----------------------------------------------------------------------------------------
# Exact perpendicular unit lattice vector (pr, pc) = (-dc, dr) for each D8_DIRS[k] = (dr, dc, df).
D8_PERP_STEPS = tuple((-dc, dr) for dr, dc, _ in D8_DIRS)


def _d8_dir_codes_from_recv(recv):
    ny, nx = recv.shape
    dcode = np.full((ny, nx), -1, dtype=np.int64)
    act_r, act_c = np.where(recv >= 0)
    if act_r.size == 0:
        return dcode
    vr = recv[act_r, act_c] // nx
    vc = recv[act_r, act_c] % nx
    dr_a = vr - act_r
    dc_a = vc - act_c
    for k, (dr, dc, _) in enumerate(D8_DIRS):
        sel = (dr_a == dr) & (dc_a == dc)
        dcode[act_r[sel], act_c[sel]] = k
    return dcode


def compute_grid_orient_energy_ratio(z, ic, m_basin):
    """2-4-cell grid-orientation spectral energy ratio E_grid_iso of (z - IC) on tight M_BASIN bbox."""
    rows, cols = np.where(m_basin)
    rmin, rmax = int(rows.min()), int(rows.max())
    cmin, cmax = int(cols.min()), int(cols.max())
    diff = np.asarray(z[rmin:rmax + 1, cmin:cmax + 1], dtype=np.float64) - np.asarray(
        ic[rmin:rmax + 1, cmin:cmax + 1], dtype=np.float64)
    h, w = diff.shape
    fx = np.fft.fftfreq(w)[None, :]
    fy = np.fft.fftfreq(h)[:, None]
    fr = np.hypot(fx, fy)
    band = (fr >= 0.25) & (fr <= 0.50)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)
    grid_band = band & (d45 <= 5.0)
    n_band = int(np.sum(band))
    n_grid_band = int(np.sum(grid_band))
    bin_frac = float(n_grid_band) / float(n_band) if n_band > 0 else None
    out = {
        "grid_orient_energy_ratio": None,
        "grid_energy_frac": None,
        "grid_bin_frac": bin_frac,
        "n_band_bins": n_band,
        "n_grid_band_bins": n_grid_band,
        "bbox_rc": [rmin, rmax, cmin, cmax],
    }
    if n_band == 0 or n_grid_band == 0 or np.all(diff == 0.0):
        return out
    diff_zm = diff - float(np.mean(diff))
    win = np.outer(np.hanning(h), np.hanning(w))
    P = np.abs(np.fft.fft2(diff_zm * win)) ** 2
    tot_p = float(np.sum(P[band]))
    if tot_p <= 0.0:
        return out
    grid_e_frac = float(np.sum(P[grid_band])) / tot_p
    out["grid_energy_frac"] = grid_e_frac
    out["grid_orient_energy_ratio"] = grid_e_frac / bin_frac
    return out


def striping_metrics(z, ic, m_basin, sim_topo=None):
    """Preregistered striping and network-geometry diagnostics (not selection inputs)."""
    if sim_topo is None:
        sim_topo = d8_topology(z)
    spec_res = compute_grid_orient_energy_ratio(z, ic, m_basin)
    recv = sim_topo["recv"]
    ny, nx = recv.shape
    dcode = _d8_dir_codes_from_recv(recv)
    ch = (sim_topo["A_m2"] >= FROZEN["metrics"]["dd_area_km2"] * 1e6) & m_basin
    ch_rc = np.argwhere(ch)
    n_ch = int(ch_rc.shape[0])
    codes = dcode[ch]
    valid_codes = codes[codes >= 0]
    if valid_codes.size == 0:
        ent = 0.0
    else:
        counts = np.bincount(valid_codes, minlength=8).astype(np.float64)
        probs = counts[counts > 0] / float(valid_codes.size)
        ent = float(-np.sum(probs * np.log2(probs)))
    straight = 0
    parallel = 0
    for r, c in ch_rc:
        r_i, c_i = int(r), int(c)
        k = int(dcode[r_i, c_i])
        if k < 0:
            continue
        v = int(recv[r_i, c_i])
        vr, vc = divmod(v, nx)
        if dcode[vr, vc] == k:
            straight += 1
        pr, pc = D8_PERP_STEPS[k]
        found_par = False
        for s in (-2, -1, 1, 2):
            nr = r_i + s * pr
            nc = c_i + s * pc
            if 0 <= nr < ny and 0 <= nc < nx and ch[nr, nc] and dcode[nr, nc] == k:
                if recv[r_i, c_i] != nr * nx + nc and recv[nr, nc] != r_i * nx + c_i:
                    found_par = True
                    break
        if found_par:
            parallel += 1
    out = {
        "n_ch_cells": n_ch,
        "dir_entropy_bits": ent,
        "straight_run_frac": float(straight) / float(n_ch) if n_ch > 0 else 0.0,
        "parallel_lane_frac": float(parallel) / float(n_ch) if n_ch > 0 else 0.0,
    }
    out.update(spec_res)
    return out


def striping_sanity_controls(arrs, obs_topo):
    """Deterministic synthetic orientation controls verifying E_grid_iso sensitivity & unbiasedness."""
    mb = arrs["M_BASIN"]
    ic = arrs["IC"]
    yy, xx = np.meshgrid(np.arange(NY, dtype=np.float64), np.arange(NX, dtype=np.float64), indexing="ij")
    # 3-cell wavelength (fr = 1/3 in [0.25, 0.50]):
    # (a) 0 deg (grid-aligned E-W wave) -> strong excess above isotropic (>> 2.0)
    z_grid_0 = ic + np.cos(2.0 * math.pi * xx / 3.0)
    # (b) 45 deg (grid diagonal wave, k = (1/3)/sqrt(2) along x and y, fr = 1/3) -> strong excess (>> 2.0)
    z_grid_45 = ic + np.cos(2.0 * math.pi * (xx + yy) / (3.0 * SQRT2))
    # (c) 22.5 deg (strictly mid-way between 0 and 45 deg, fr = 1/3) -> near-zero grid energy (<< 0.5)
    th = math.radians(22.5)
    z_off_225 = ic + np.cos(2.0 * math.pi * (math.cos(th) * xx + math.sin(th) * yy) / 3.0)
    e0 = compute_grid_orient_energy_ratio(z_grid_0, ic, mb)["grid_orient_energy_ratio"]
    e45 = compute_grid_orient_energy_ratio(z_grid_45, ic, mb)["grid_orient_energy_ratio"]
    e225 = compute_grid_orient_energy_ratio(z_off_225, ic, mb)["grid_orient_energy_ratio"]
    obs_s = striping_metrics(arrs["obs"], ic, mb, sim_topo=obs_topo)
    b0_s = striping_metrics(ic, ic, mb)
    ok = bool(e0 is not None and e0 > 3.0 and e45 is not None and e45 > 3.0
              and e225 is not None and e225 < 0.2
              and obs_s["grid_orient_energy_ratio"] is not None
              and 0.8 <= obs_s["grid_orient_energy_ratio"] <= 1.1
              and b0_s["grid_orient_energy_ratio"] is None)
    return {
        "synthetic_0deg_3cell_E_grid_iso": e0,
        "synthetic_45deg_3cell_E_grid_iso": e45,
        "synthetic_22p5deg_3cell_E_grid_iso": e225,
        "obs_striping": obs_s,
        "B0_striping": b0_s,
        "pass": ok,
    }

# ----------------------------------------------------------------------------------------
# Frozen 4-8-cell fluting metric & steep-slope diagnostics (verbatim from ATT-108-G, I, K & M; AST-verified)
# ----------------------------------------------------------------------------------------


def compute_fluting_4_8(z, ic, m_basin, obs_p_off_4_8=None, obs_p_off_4_8_masked=None):
    """Frozen 4-8-cell off-grid fluting spectral power on tight M_BASIN bbox (disjoint from 2-4 band),
    plus strictly-masked M_BASIN sensitivity cross-check. Reproduces ATT-108-F audit section 4.2."""
    rows, cols = np.where(m_basin)
    rmin, rmax = int(rows.min()), int(rows.max())
    cmin, cmax = int(cols.min()), int(cols.max())
    mb_box = np.asarray(m_basin[rmin:rmax + 1, cmin:cmax + 1], dtype=bool)
    diff = np.asarray(z[rmin:rmax + 1, cmin:cmax + 1], dtype=np.float64) - np.asarray(
        ic[rmin:rmax + 1, cmin:cmax + 1], dtype=np.float64)
    h, w = diff.shape
    fx = np.fft.fftfreq(w)[None, :]
    fy = np.fft.fftfreq(h)[:, None]
    fr = np.hypot(fx, fy)
    band_4_8 = (fr >= 0.125) & (fr < 0.25)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)
    grid_4_8 = band_4_8 & (d45 <= 5.0)
    off_4_8 = band_4_8 & (d45 > 5.0)
    n_band = int(np.sum(band_4_8))
    n_grid = int(np.sum(grid_4_8))
    n_off = int(np.sum(off_4_8))
    off_bin_frac = float(n_off) / float(n_band) if n_band > 0 else None
    out = {
        "P_off_4_8": 0.0,
        "P_tot_4_8": 0.0,
        "P_grid_4_8": 0.0,
        "off_energy_frac_4_8": None,
        "off_bin_frac_4_8": off_bin_frac,
        "flute_ratio_4_8": 0.0 if (obs_p_off_4_8 is not None and obs_p_off_4_8 > 0.0) else None,
        "P_off_4_8_masked_basin": 0.0,
        "flute_ratio_4_8_masked_basin": (
            0.0 if (obs_p_off_4_8_masked is not None and obs_p_off_4_8_masked > 0.0) else None
        ),
        "n_band_4_8_bins": n_band,
        "n_grid_4_8_bins": n_grid,
        "n_off_4_8_bins": n_off,
        "bbox_rc": [rmin, rmax, cmin, cmax],
    }
    if n_band == 0 or n_off == 0 or np.all(diff == 0.0):
        return out
    win = np.outer(np.hanning(h), np.hanning(w))
    diff_zm = diff - float(np.mean(diff))
    P = np.abs(np.fft.fft2(diff_zm * win)) ** 2
    p_off = float(np.sum(P[off_4_8]))
    p_tot = float(np.sum(P[band_4_8]))
    p_grid = float(np.sum(P[grid_4_8]))
    # Descriptive sensitivity cross-check: M_BASIN-mean subtracted, zeroed outside M_BASIN
    diff_m = np.where(mb_box, diff - float(np.mean(diff[mb_box])), 0.0)
    Pm = np.abs(np.fft.fft2(diff_m * win)) ** 2
    p_off_m = float(np.sum(Pm[off_4_8]))
    out["P_off_4_8"] = p_off
    out["P_tot_4_8"] = p_tot
    out["P_grid_4_8"] = p_grid
    out["off_energy_frac_4_8"] = (p_off / p_tot) if p_tot > 0.0 else None
    out["P_off_4_8_masked_basin"] = p_off_m
    if obs_p_off_4_8 is not None and obs_p_off_4_8 > 0.0:
        out["flute_ratio_4_8"] = p_off / float(obs_p_off_4_8)
    if obs_p_off_4_8_masked is not None and obs_p_off_4_8_masked > 0.0:
        out["flute_ratio_4_8_masked_basin"] = p_off_m / float(obs_p_off_4_8_masked)
    return out


def fluting_sanity_controls(arrs, obs_fluting):
    """Deterministic synthetic controls verifying 4-8-cell band selectivity, orientation complement,
    quadratic power scaling and disjointness from the 2-4-cell band."""
    mb = arrs["M_BASIN"]
    ic = arrs["IC"]
    obs_p = obs_fluting["P_off_4_8"]
    obs_pm = obs_fluting["P_off_4_8_masked_basin"]
    yy, xx = np.meshgrid(np.arange(NY, dtype=np.float64), np.arange(NX, dtype=np.float64), indexing="ij")
    th = math.radians(22.5)
    # (a) 6-cell off-grid wave (fr = 1/6 in [0.125, 0.25), angle 22.5 deg)
    w6_off = np.cos(2.0 * math.pi * (math.cos(th) * xx + math.sin(th) * yy) / 6.0)
    f6_off = compute_fluting_4_8(ic + w6_off, ic, mb, obs_p, obs_pm)
    f6_off_2x = compute_fluting_4_8(ic + 2.0 * w6_off, ic, mb, obs_p, obs_pm)
    # (b) 6-cell grid-aligned wave (0 deg) -> falls inside grid_4_8, excluded from off_4_8
    w6_grid = np.cos(2.0 * math.pi * xx / 6.0)
    f6_grid = compute_fluting_4_8(ic + w6_grid, ic, mb, obs_p, obs_pm)
    # (c) 3-cell off-grid wave (fr = 1/3 in 2-4 band, outside 4-8 band) -> near-zero 4-8 power
    w3_off = np.cos(2.0 * math.pi * (math.cos(th) * xx + math.sin(th) * yy) / 3.0)
    f3_off = compute_fluting_4_8(ic + w3_off, ic, mb, obs_p, obs_pm)
    scale_ratio = f6_off_2x["P_off_4_8"] / f6_off["P_off_4_8"] if f6_off["P_off_4_8"] > 0.0 else None
    leak_3_vs_6 = f3_off["P_off_4_8"] / f6_off["P_off_4_8"] if f6_off["P_off_4_8"] > 0.0 else None
    # Verify exact disjointness between [0.125, 0.25) and [0.25, 0.50]
    rmin, rmax, cmin, cmax = obs_fluting["bbox_rc"]
    h, w = rmax - rmin + 1, cmax - cmin + 1
    fr = np.hypot(np.fft.fftfreq(w)[None, :], np.fft.fftfreq(h)[:, None])
    overlap_bins = int(np.sum(((fr >= 0.125) & (fr < 0.25)) & ((fr >= 0.25) & (fr <= 0.50))))
    ok = bool(
        overlap_bins == 0
        and f6_off["n_band_4_8_bins"] == 7892
        and f6_off["n_grid_4_8_bins"] == 1748
        and f6_off["n_off_4_8_bins"] == 6144
        and f6_off["off_energy_frac_4_8"] is not None and f6_off["off_energy_frac_4_8"] > 0.99
        and f6_grid["off_energy_frac_4_8"] is not None and f6_grid["off_energy_frac_4_8"] < 0.01
        and scale_ratio is not None and abs(scale_ratio - 4.0) < 1e-10
        and leak_3_vs_6 is not None and leak_3_vs_6 < 1e-4
        and abs(obs_fluting["flute_ratio_4_8"] - 1.0) < 1e-12
    )
    return {
        "band_overlap_with_2_4_bins": overlap_bins,
        "synthetic_6cell_22p5deg_off_frac": f6_off["off_energy_frac_4_8"],
        "synthetic_6cell_0deg_off_frac": f6_grid["off_energy_frac_4_8"],
        "synthetic_6cell_2x_amp_power_ratio": scale_ratio,
        "synthetic_3cell_to_6cell_power_ratio": leak_3_vs_6,
        "obs_P_off_4_8": obs_p,
        "obs_P_off_4_8_masked_basin": obs_pm,
        "pass": ok,
    }


def steep_slope_and_relief_diag(z, arrs, obs_topo, solver_diag=None):
    """CP103 steep-slope safeguard and ridge-vs-channel bias diagnostics (never used for selection)."""
    z = np.ascontiguousarray(z, dtype=np.float64)
    obs = arrs["obs"]
    mb = arrs["M_BASIN"]
    # Exact solver max_slope_final formula (space_lem.cpp L2286-L2303)
    sx = np.abs(z[:, 1:] - z[:, :-1]) / DX
    sy = np.abs(z[1:, :] - z[:-1, :]) / DX
    max_s_grid = float(max(float(np.max(sx)), float(np.max(sy))))
    # Per-cell max 4-neighbor cardinal face slope
    s4 = np.zeros_like(z)
    s4[:, :-1] = np.maximum(s4[:, :-1], sx)
    s4[:, 1:] = np.maximum(s4[:, 1:], sx)
    s4[:-1, :] = np.maximum(s4[:-1, :], sy)
    s4[1:, :] = np.maximum(s4[1:, :], sy)
    s4_mb = s4[mb]
    # Per-cell central-difference slope magnitude
    gy, gx = np.gradient(z, DX)
    sc_mb = np.hypot(gx, gy)[mb]
    # Ridge vs hillslope vs main-channel bias inside M_BASIN
    m_hill = mb & (obs_topo["A_m2"] < ACRIT_M2)
    p80 = float(np.percentile(obs[mb], 80.0))
    m_ridge = mb & (obs >= p80)
    m_mc = mb & arrs["OBS_MAIN_CH"]
    diff = z - obs
    out = {
        "max_slope_final_grid": max_s_grid,
        "solver_diag_max_slope_final": (
            finite_or_none(solver_diag.get("max_slope_final")) if isinstance(solver_diag, dict) else None
        ),
        "basin_max_slope_4nb": float(np.max(s4_mb)),
        "basin_count_slope_4nb_gt_Scrit": int(np.sum(s4_mb > SCRIT_SLOPE)),
        "basin_frac_slope_4nb_gt_Scrit": float(np.mean(s4_mb > SCRIT_SLOPE)),
        "basin_max_slope_cgrad": float(np.max(sc_mb)),
        "basin_count_slope_cgrad_gt_Scrit": int(np.sum(sc_mb > SCRIT_SLOPE)),
        "basin_frac_slope_cgrad_gt_Scrit": float(np.mean(sc_mb > SCRIT_SLOPE)),
        "hillslope_acrit_bias_m": float(np.mean(diff[m_hill])),
        "hillslope_acrit_n": int(np.sum(m_hill)),
        "ridge_top20_bias_m": float(np.mean(diff[m_ridge])),
        "ridge_top20_n": int(np.sum(m_ridge)),
        "main_channel_bias_m": float(np.mean(diff[m_mc])),
        "main_channel_n": int(np.sum(m_mc)),
    }
    return out

# ----------------------------------------------------------------------------------------
# Frozen density-inflation-aware channel diagnostics (verbatim from ATT-108-I, K & M; AST-verified)
# ----------------------------------------------------------------------------------------


def compute_channel_density_diag(sim_topo, obs_topo, all_masks):
    """Density-inflation-aware channel diagnostics across M_CAL, M_HOLD, M_BASIN, M_HOLD_WEST
    and M_HOLD_EAST (reproduces ATT-108-H outcome audit section 4.4 verbatim).

    For each mask:
      - f1_50m, precision_50m, recall_50m (tol = 2 cells = 50 m, identical to compute_metrics)
      - f1_25m, precision_25m, recall_25m (tol = 1 cell  = 25 m)
      - buf_cov_50m = fraction of mask cells within 50 m (EDT <= 2 cells) of sim_main_ch
      - lift_50m = recall_50m / buf_cov_50m (None if buf_cov_50m == 0)
      - rank_matched_f1_50m, rank_matched_f1_25m: tie-order-invariant full-ROI rank-threshold
        equal-channel-count F1 matching ATT-108-H audit section 4.4 verbatim:
        A_thr = sorted(A_sim[mask])[-N_obs], sim_ch_rm = (A_sim >= A_thr).
      - rank_matched_exact_n_f1_50m, rank_matched_exact_n_f1_25m: companion strict exact-N_obs
        mask-only cross-check ranked by (A_sim, -row, -col) descending (row-major tie-break:
        np.lexsort((col, row, -A_sim))[:N_obs]).
    """
    from scipy import ndimage
    thr = FROZEN["metrics"]["main_channel_area_km2"] * 1e6
    A_sim = np.asarray(sim_topo["A_m2"], dtype=np.float64)
    sim_ch = A_sim >= thr
    obs_ch = np.asarray(obs_topo["A_m2"], dtype=np.float64) >= thr
    has_sim = bool(sim_ch.any())
    d_to_sim = ndimage.distance_transform_edt(~sim_ch) if has_sim else None
    out = {}
    for name, m in all_masks.items():
        f50 = _f1(sim_ch, obs_ch, m, 2)
        f25 = _f1(sim_ch, obs_ch, m, 1)
        bc50 = float(np.mean((d_to_sim <= 2.0)[m])) if (has_sim and m.any()) else 0.0
        lift50 = (float(f50["recall"]) / bc50) if bc50 > 0.0 else None
        no = int(f50["n_obs"])
        if no == 0 or int(m.sum()) < no:
            rm50 = {"f1": 0.0, "precision": 0.0, "recall": 0.0, "n_sim": 0, "n_obs": no}
            rm25 = {"f1": 0.0, "precision": 0.0, "recall": 0.0, "n_sim": 0, "n_obs": no}
            ex50 = {"f1": 0.0}
            ex25 = {"f1": 0.0}
            thr_rm = None
        else:
            vals = np.sort(A_sim[m])
            thr_rm = float(vals[-no])
            sim_ch_rm = A_sim >= thr_rm
            rm50 = _f1(sim_ch_rm, obs_ch, m, 2)
            rm25 = _f1(sim_ch_rm, obs_ch, m, 1)
            rr, cc = np.where(m)
            ord_idx = np.lexsort((cc, rr, -A_sim[rr, cc]))[:no]
            sim_ch_ex = np.zeros(m.shape, dtype=bool)
            sim_ch_ex[rr[ord_idx], cc[ord_idx]] = True
            ex50 = _f1(sim_ch_ex, obs_ch, m, 2)
            ex25 = _f1(sim_ch_ex, obs_ch, m, 1)
        out[name] = {
            "n_sim_main_ch": int(f50["n_sim"]),
            "n_obs_main_ch": no,
            "f1_50m": float(f50["f1"]),
            "precision_50m": float(f50["precision"]),
            "recall_50m": float(f50["recall"]),
            "f1_25m": float(f25["f1"]),
            "precision_25m": float(f25["precision"]),
            "recall_25m": float(f25["recall"]),
            "buf_cov_50m": bc50,
            "lift_50m": lift50,
            "rank_matched_thr_m2": thr_rm,
            "rank_matched_n_sim": int(rm50["n_sim"]),
            "rank_matched_f1_50m": float(rm50["f1"]),
            "rank_matched_precision_50m": float(rm50["precision"]),
            "rank_matched_recall_50m": float(rm50["recall"]),
            "rank_matched_f1_25m": float(rm25["f1"]),
            "rank_matched_exact_n_f1_50m": float(ex50["f1"]),
            "rank_matched_exact_n_f1_25m": float(ex25["f1"]),
        }
    return out


def channel_density_sanity_controls(arrs, obs_topo, all_masks, f_ref, h_ref):
    """Deterministic controls verifying density-inflation diagnostics:
    (1) obs vs obs gives 1.0 on f1_50m/f1_25m/rank_matched_f1_50m/25m & exact_n and high lift;
    (2) 3x uniform area inflation expands buf_cov_50m, lowers precision_50m & lift_50m, yet leaves
        rank_matched_f1_50m and rank_matched_f1_25m strictly invariant (== 1.0);
    (3) empty sim_main_ch (A_sim == 0) yields buf_cov_50m == 0.0 and lift_50m is None;
    (4) exact parity against ATT-108-H outcome audit section 4.4 on E3 and F4."""
    obs_cd = compute_channel_density_diag(obs_topo, obs_topo, all_masks)
    obs_ok = all(
        obs_cd[k]["f1_50m"] == 1.0 and obs_cd[k]["f1_25m"] == 1.0
        and obs_cd[k]["rank_matched_f1_50m"] == 1.0 and obs_cd[k]["rank_matched_f1_25m"] == 1.0
        and obs_cd[k]["rank_matched_exact_n_f1_50m"] == 1.0
        and obs_cd[k]["lift_50m"] is not None and obs_cd[k]["lift_50m"] > 6.0
        for k in all_masks
    )
    inf_topo = {"A_m2": 3.0 * np.asarray(obs_topo["A_m2"], dtype=np.float64)}
    inf_cd = compute_channel_density_diag(inf_topo, obs_topo, all_masks)
    inf_ok = all(
        inf_cd[k]["n_sim_main_ch"] > obs_cd[k]["n_sim_main_ch"]
        and inf_cd[k]["buf_cov_50m"] > obs_cd[k]["buf_cov_50m"]
        and inf_cd[k]["precision_50m"] < 0.85
        and inf_cd[k]["lift_50m"] is not None and inf_cd[k]["lift_50m"] < obs_cd[k]["lift_50m"]
        and inf_cd[k]["rank_matched_f1_50m"] == 1.0
        and inf_cd[k]["rank_matched_f1_25m"] == 1.0
        and inf_cd[k]["rank_matched_exact_n_f1_50m"] == 1.0
        for k in all_masks
    )
    zero_topo = {"A_m2": np.zeros_like(obs_topo["A_m2"], dtype=np.float64)}
    zero_cd = compute_channel_density_diag(zero_topo, obs_topo, {"M_HOLD": all_masks["M_HOLD"]})
    zero_ok = (zero_cd["M_HOLD"]["buf_cov_50m"] == 0.0 and zero_cd["M_HOLD"]["lift_50m"] is None
               and zero_cd["M_HOLD"]["f1_50m"] == 0.0 and zero_cd["M_HOLD"]["f1_25m"] == 0.0)
    # Audit §4.4 parity checks on E3 and F4
    e3_cd = f_ref[1.0e-5]["channel_density"]
    f4_cd = h_ref[3.0e-5]["channel_density"]
    audit_checks = {
        "E3_M_HOLD_rm50_0p3859": abs(e3_cd["M_HOLD"]["rank_matched_f1_50m"] - 0.3859) < 1e-4,
        "F4_M_HOLD_rm50_0p4039": abs(f4_cd["M_HOLD"]["rank_matched_f1_50m"] - 0.4039) < 1e-4,
        "E3_EAST_rm50_0p2254": abs(e3_cd["M_HOLD_EAST"]["rank_matched_f1_50m"] - 0.2254) < 1e-4,
        "F4_EAST_rm50_0p3906": abs(f4_cd["M_HOLD_EAST"]["rank_matched_f1_50m"] - 0.3906) < 1e-4,
        "E3_WEST_rm50_0p6449": abs(e3_cd["M_HOLD_WEST"]["rank_matched_f1_50m"] - 0.6449) < 1e-4,
        "F4_WEST_rm50_0p4302": abs(f4_cd["M_HOLD_WEST"]["rank_matched_f1_50m"] - 0.4302) < 1e-4,
        "E3_M_HOLD_lift_3p52": abs(e3_cd["M_HOLD"]["lift_50m"] - 3.5174) < 1e-4,
        "F4_M_HOLD_lift_3p22": abs(f4_cd["M_HOLD"]["lift_50m"] - 3.2197) < 1e-4,
    }
    return {
        "obs_vs_obs_pass": obs_ok,
        "area_3x_inflation_rank_invariance_pass": inf_ok,
        "empty_channel_zero_div_guard_pass": zero_ok,
        "att108h_audit_4_4_parity": audit_checks,
        "inf_M_HOLD_sample": {
            "n_sim_obs": obs_cd["M_HOLD"]["n_sim_main_ch"],
            "n_sim_3x": inf_cd["M_HOLD"]["n_sim_main_ch"],
            "precision_50m_3x": inf_cd["M_HOLD"]["precision_50m"],
            "buf_cov_50m_obs": obs_cd["M_HOLD"]["buf_cov_50m"],
            "buf_cov_50m_3x": inf_cd["M_HOLD"]["buf_cov_50m"],
            "lift_50m_obs": obs_cd["M_HOLD"]["lift_50m"],
            "lift_50m_3x": inf_cd["M_HOLD"]["lift_50m"],
            "rank_matched_f1_50m_3x": inf_cd["M_HOLD"]["rank_matched_f1_50m"],
        },
        "pass": bool(obs_ok and inf_ok and zero_ok and all(audit_checks.values())),
    }

# ----------------------------------------------------------------------------------------
# Diffusion substep & solid+pore mass-budget closure monitoring (verbatim from ATT-108-K & M; AST-verified)
# ----------------------------------------------------------------------------------------


def compute_solid_pore_closure(z, r0, diag):
    """Exact solid+pore volume budget closure matching space_lem.cpp L2274-L2283."""
    dA = DX * DX
    N = int(z.size)
    phi = float(ENGINE_FIXED["phi"])
    M_init = float(dA * np.sum(np.asarray(r0, dtype=np.float64)))
    out = {
        "M_init_m3": M_init,
        "M_final_m3": None,
        "dM_obs_m3": None,
        "dM_exp_m3": None,
        "abs_closure_err_m3": None,
        "tot_denom_m3": None,
        "rel_closure_err": None,
        "diag_cumulative_rel_mass_residual": None,
        "diag_max_step_rel_mass_residual": None,
        "complete_diag_budget": False,
    }
    if not isinstance(diag, dict):
        return out
    out["diag_cumulative_rel_mass_residual"] = finite_or_none(diag.get("cumulative_rel_mass_residual"))
    out["diag_max_step_rel_mass_residual"] = finite_or_none(diag.get("max_step_rel_mass_residual"))
    req = ("mean_H_final", "total_tectonic_solid_m3", "total_sed_in_solid_m3",
           "total_rock_eroded_m3", "total_fines_lost_m3", "total_fluvial_out_m3", "total_hill_out_m3")
    if not all(finite_or_none(diag.get(k)) is not None for k in req):
        return out
    mean_H = float(diag["mean_H_final"])
    v_tect = float(diag["total_tectonic_solid_m3"])
    v_sed = float(diag["total_sed_in_solid_m3"])
    v_rock = float(diag["total_rock_eroded_m3"])
    v_fines = float(diag["total_fines_lost_m3"])
    v_fluv = float(diag["total_fluvial_out_m3"])
    v_hill = float(diag["total_hill_out_m3"])
    M_final = float(dA * np.sum(np.asarray(z, dtype=np.float64)) - phi * dA * N * mean_H)
    dM_obs = M_final - M_init
    dM_exp = v_tect + v_sed - v_fines - v_fluv - v_hill
    abs_err = abs(dM_obs - dM_exp)
    tot_denom = max(1.0, abs(v_tect) + v_sed + v_rock + abs(v_fluv) + abs(v_hill))
    out.update({
        "M_final_m3": M_final,
        "dM_obs_m3": dM_obs,
        "dM_exp_m3": dM_exp,
        "abs_closure_err_m3": abs_err,
        "tot_denom_m3": tot_denom,
        "rel_closure_err": abs_err / tot_denom,
        "complete_diag_budget": True,
    })
    return out


def diffusion_substeps_audit(diag):
    """Monitor diag.total_diff_substeps against the 300 x 12 x 80 = 288,000 PCG cap."""
    raw = diag.get("total_diff_substeps") if isinstance(diag, dict) else None
    val = int(raw) if (raw is not None and not isinstance(raw, bool)) else None
    return {
        "total_diff_substeps": val,
        "pcg_iter_cap": PCG_ITER_CAP_300_12_80,
        "frac_of_cap": (float(val) / float(PCG_ITER_CAP_300_12_80)) if val is not None else None,
        "within_cap": (val <= PCG_ITER_CAP_300_12_80) if val is not None else None,
    }

# ----------------------------------------------------------------------------------------
# ctypes ABI (field lists verbatim from ATT-108-A, C, E, G, I, K & M; NOT imported)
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
    """Independent natural-alignment (LP64) layout from parsed C++ declarations."""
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
    verify_pins(repo_root, names=["e0_source_cpp"])
    txt = (Path(repo_root) / PINS["e0_source_cpp"]["path"]).read_text(encoding="utf-8")
    res = {"static_asserts_in_cpp": len(re.findall(r"static_assert", txt))}
    for sname, cls, flist in (("SimConfig", SimConfig, SIMCONFIG_FIELDS), ("SimDiagnostics", SimDiagnostics, SIMDIAG_FIELDS)):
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
            "n_fields_cpp": len(cf), "n_fields_ctypes": len(py),
            "names_types_order_match": cf == py,
            "cpp_layout_size": size, "ctypes_sizeof": ctypes.sizeof(cls),
            "offsets_match": offs == py_offs,
        }
        res[sname]["pass"] = bool(res[sname]["names_types_order_match"] and size == ctypes.sizeof(cls)
                                  and res[sname]["offsets_match"])
    sig = re.search(r"int32_t\s+run_space_lem\s*\((.*?)\)\s*\{", txt, re.S).group(1)
    params = [p.strip() for p in sig.split(",")]
    exp = ["const SimConfig* cfg_ptr", "const double* unit_noise", "const double* init_R_override",
           "const double* init_H_override", "double* out_eta", "double* out_R", "double* out_H", "double* out_Q",
           "double* out_Qs", "double* out_snap_eta", "double* out_snap_H", "int32_t max_snaps",
           "SimDiagnostics* diag_out"]
    res["run_space_lem_signature_match"] = [re.sub(r"\s+", " ", p) for p in params] == exp
    res["pass"] = bool(res["SimConfig"]["pass"] and res["SimDiagnostics"]["pass"] and res["run_space_lem_signature_match"])
    return res


def verify_cpp_dhill_equations(repo_root):
    """Verify exact D_hill / roering_flux_and_jac / eval_diffusion_res_and_jac /
    step_hillslope_diffusion / max_cg / IMFD dispatch lines in space_lem.cpp."""
    verify_pins(repo_root, names=["e0_source_cpp"])
    lines = (Path(repo_root) / PINS["e0_source_cpp"]["path"]).read_text(encoding="utf-8").splitlines()

    def _ln(i):
        return lines[i - 1].strip() if 1 <= i <= len(lines) else ""

    checks = {
        "L291_SimConfig_A_crit": "double A_crit;" in _ln(291),
        "L295_SimConfig_D_hill": "double D_hill;" in _ln(295),
        "L296_SimConfig_S_crit": "double S_crit;" in _ln(296),
        "L297_SimConfig_alpha_crit": "double alpha_crit;" in _ln(297),
        "L298_SimConfig_diff_2d_iso": "int32_t diff_2d_iso;" in _ln(298),
        "L1328_step_fluvial_imfd_space": "step_fluvial_imfd_space(" in _ln(1328),
        "L1346_Qc_sq_disabled_when_Acrit_0": "const double Qc_sq = (cfg.A_crit > 0.0)" in _ln(1346),
        "L1435_p_local_2_fastpath": "(p_local == 2.0) ? (ratio * ratio)" in _ln(1435),
        "L1704_roering_flux_and_jac": "inline void roering_flux_and_jac(" in _ln(1704),
        "L1718_roering_q_out": "q_out = D0 * s_par * inv_omr2;" in _ln(1718),
        "L1726_roering_dq_cap": "const double dq_cap = D0 * (1.0 + alpha * alpha) * (inv_a2 * inv_a2);" in _ln(1726),
        "L1744_eval_D0_cfg_D_hill": "const double D0 = cfg.D_hill;" in _ln(1744),
        "L1749_eval_iso_2d": "const bool iso_2d = (cfg.diff_2d_iso != 0 && ny > 1 && nx > 1 && !is_linear);" in _ln(1749),
        "L1791_xface_roering_call": "roering_flux_and_jac(s_par, s_perp, D_ab, Sc_ab, alpha, is_linear, q_val, dq_val);" in _ln(1791),
        "L1821_yface_roering_call": "roering_flux_and_jac(s_par, s_perp, D_ab, Sc_ab, alpha, is_linear, q_val, dq_val);" in _ln(1821),
        "L1856_step_hillslope_diffusion": "static void step_hillslope_diffusion(" in _ln(1856),
        "L1890_max_newton_12": "const int max_newton = is_linear ? 1 : (ny == 1 ? 15 : 12);" in _ln(1890),
        "L1999_max_cg_80": "const int max_cg = (ny <= 5) ? 200 : 80;" in _ln(1999),
        "L2235_imfd_dispatch": "step_fluvial_imfd_space(" in _ln(2235),
        "L2247_diffusion_dispatch": "step_hillslope_diffusion(cfg, dt, ws, step_hill_out_m3, step_diff_flux_m3, diff_iters);" in _ln(2247),
        "L2303_max_slope_final": "diag.max_slope_final = max_S;" in _ln(2303),
    }
    checks["pass"] = all(checks.values())
    return checks


def verify_cpp_omega_crit_equations(cpp_path):
    """Verify exact omega_crit, softplus, Kr_eff linearization, Er-throttled vs Es_cap-unthrottled,
    min-2-pass GS break, ADV-02 diffusive bedrock stripping (L2056-L2074, L2077, L2165),
    compute_solid_mass (L2177-L2183), and cumulative residual (L2276-L2282) directly from
    space_lem.cpp (1239dfd5...). Accepts either the path to space_lem.cpp or repo_root."""
    p = Path(cpp_path)
    if p.is_dir():
        p = p / PINS["e0_source_cpp"]["path"]
    if not p.is_file():
        raise GuardError("space_lem.cpp missing: %s" % p)
    got_sha = sha256_file(p)
    if got_sha != PINS["e0_source_cpp"]["sha256"]:
        raise GuardError("space_lem.cpp sha256 mismatch: %s" % got_sha)
    lines = p.read_text(encoding="utf-8").splitlines()

    def _ln(i):
        return lines[i - 1].strip() if 1 <= i <= len(lines) else ""

    checks = {
        "L23_softplus_sig": _ln(23) == "inline double softplus(double u, double w) {",
        "L24_softplus_zero_w": _ln(24) == "if (w <= 1e-12) return (u > 0.0) ? u : 0.0;",
        "L25_softplus_x": _ln(25) == "const double x = u / w;",
        "L26_softplus_hi_clamp": _ln(26) == "if (x > 35.0) return u;",
        "L27_softplus_lo_clamp": _ln(27) == "if (x < -35.0) return 0.0;",
        "L28_softplus_pos": _ln(28) == "return (x > 0.0) ? (u + w * std::log1p(std::exp(-x)))",
        "L29_softplus_neg": _ln(29) == ": (w * std::log1p(std::exp(x)));",
        "L30_softplus_end": _ln(30) == "}",
        "L369_SimConfig_omega_crit": "double omega_crit;" in _ln(369),
        "L1379_omega_c": _ln(1379) == "const double omega_c = std::max(0.0, cfg.omega_crit);",
        "L1380_omega_w": _ln(1380) == "const double omega_w = 0.1 * omega_c;",
        "L1381_has_omega": _ln(1381) == "const bool has_omega = (omega_c > 1e-15);",
        "L1557_Kr_eff_init": _ln(1557) == "double Kr_eff = ws.K_r_arr[c];",
        "L1558_if_has_omega": _ln(1558) == "if (has_omega) {",
        "L1559_S_old_lagged": _ln(1559) == "const double S_old = std::max(0.0, (ws.eta_prev_iter[c] - eta_dn) / Lc);",
        "L1560_sp_Qm_S_old": _ln(1560) == "const double sp = Qm * S_old;",
        "L1561_psi_softplus": _ln(1561) == "const double psi = softplus(sp - omega_c, omega_w);",
        "L1562_Kr_eff_scale": _ln(1562) == "Kr_eff *= (sp > 1e-18) ? std::clamp(psi / sp, 0.0, 1.0) : 0.0;",
        "L1563_if_has_omega_end": _ln(1563) == "}",
        "L1610_sp_c": _ln(1610) == "const double sp_c = Qm * Sc;",
        "L1611_psi_r_throttled": _ln(1611) == "const double psi_r = has_omega ? softplus(sp_c - omega_c, omega_w) : sp_c;",
        "L1612_Er_rate_throttled": _ln(1612) == "const double Er_rate = ws.K_r_arr[c] * psi_r * th;",
        "L1613_Es_cap_unthrottled": _ln(1613) == "const double Es_cap = cfg.K_s * sp_c;",
        "L1614_Es_rate": _ln(1614) == "const double Es_rate = Es_cap * (1.0 - th);",
        "L1640_dEr_throttled": _ln(1640) == "const double dEr = ws.K_r_arr[c] * psi_r * th_next * dt;",
        "L1651_gs_min_2_passes": _ln(1651) == "if (pass >= 1 && max_deta < 1e-4) break;",
        "L2056_diff_apply_loop": _ln(2056) == "for (int idx = 0; idx < N; ++idx) {",
        "L2060_diff_dep_H": _ln(2060) == "ws.H[idx] += dV * (inv_one_m_phi / dA);",
        "L2063_diff_H_avail": _ln(2063) == "const double H_avail_solid = one_m_phi * ws.H[idx] * dA;",
        "L2068_diff_V_bed": _ln(2068) == "const double V_bed = V_req - H_avail_solid;",
        "L2070_diff_strip_R": _ln(2070) == "ws.R[idx] -= V_bed / dA;",
        "L2073_diff_eta_sum": _ln(2073) == "ws.eta[idx] = ws.R[idx] + ws.H[idx];",
        "L2074_diff_apply_end": _ln(2074) == "}",
        "L2077_run_space_lem": _ln(2077) == "int32_t run_space_lem(const SimConfig* cfg_ptr,",
        "L2165_precompute_jointing_micro": _ln(2165) == "precompute_jointing_and_micro(cfg, (init_R_override == nullptr), ws);",
        "L2177_compute_solid_mass": _ln(2177) == "auto compute_solid_mass = [&]() -> double {",
        "L2180_solid_pore_sum": _ln(2180) == "m += ((ws.R[idx] - cfg.z0) + one_m_phi * ws.H[idx]) * dA;",
        "L2183_compute_solid_mass_end": _ln(2183) == "};",
        "L2234_routing_mode_2_or_3": _ln(2234) == "} else if (cfg.routing_mode == 2 || cfg.routing_mode == 3) {",
        "L2235_imfd_dispatch": _ln(2235) == "step_fluvial_imfd_space(cfg, dt, ws, step_rock_eroded_m3, step_fines_lost_m3, step_fluvial_out_m3);",
        "L2276_dM_tot_obs": _ln(2276) == "const double dM_tot_obs = M_prev - M_init;",
        "L2277_dM_tot_exp": _ln(2277) == "const double dM_tot_exp = diag.total_tectonic_solid_m3 + diag.total_sed_in_solid_m3",
        "L2278_dM_tot_exp_out": _ln(2278) == "- diag.total_fines_lost_m3 - diag.total_fluvial_out_m3 - diag.total_hill_out_m3;",
        "L2282_cumulative_rel_mass_residual": _ln(2282) == "diag.cumulative_rel_mass_residual = std::abs(dM_tot_obs - dM_tot_exp) / tot_denom;",
    }
    checks["pass"] = all(checks.values())
    return checks


def default_cfg_values(nx, ny, dx):
    """Unused-field defaults copied from space_wrapper.make_default_config (provenance above),
    then every frozen CP108 field overridden explicitly."""
    v = {
        "nx": int(nx), "ny": int(ny), "dx": dx, "dy": dx, "n_steps": 60, "duration_yr": 1.0e6,
        "outlet_mask": 1, "bc_mode": 0, "routing_mode": 0, "mfd_p": 2.0, "z0": 0.0, "sx": 0.0, "sy": 0.0,
        "H0": 0.0, "noise_rms": 0.0, "runoff_r": 1.0, "K_r": 1.0e-5, "K_s": 2.0e-5, "m_exp": 0.5,
        "V_settle": 1.0, "H_star": 0.5, "phi": 0.25, "F_f": 0.15, "A_crit": 0.0, "space_gs_iters": 6,
        "D_hill": 0.0, "S_crit": 0.80, "alpha_crit": 0.92, "diff_2d_iso": 1, "mech_id": 0, "uniform_U": 0.0,
        "facing": 1.0, "W_tot": 0.0, "x0_m": 0.5 * nx * dx, "strike_deg": 0.0, "kappa_f": 0.0,
        "dip_deg": 50.0, "hinge_w": 500.0, "f_hw": 0.0, "g_y": 0.0, "c_y": 0.0, "u_fw": 0.0, "g_fw": 0.0,
        "lambda_flex": 8000.0, "a_roll": 0.0, "L_roll": 400.0, "a_grab": 0.0, "w_grab": 250.0,
        "n_inflows": 0, "inflow_edge": [0, 0], "inflow_pos": [0.5 * ny * dx] * 2, "inflow_sigma": [100.0] * 2,
        "inflow_A_ext": [0.0] * 2, "inflow_beta_sed": [0.0] * 2, "inflow_d_apex": [0.0] * 2,
        "record_stride": 0, "lith_mode": 0, "lith_K_ratio": 1.0, "lith_z_mid": 0.0, "lith_thick": 80.0,
        "lith_dip_deg": 0.0, "lith_strike_deg": 0.0, "lith_kappa": 0.0, "lith_plunge_y": 0.0,
        "lith_trans_w": 15.0, "lith_x0_m": 0.5 * nx * dx, "lith2_z_offset": 150.0, "lith2_thick": 40.0,
        "lith2_K_ratio": 1.0, "range_width_m": 0.65 * nx * dx, "range_east_w": 400.0, "range_asym": 0.35,
        "inflow_p_fan": [3.0] * 2, "range_east_dstrike_deg": 0.0, "sy_hw": 0.0, "inflow_front_strike_deg": 0.0,
        "mfd_p_chan": 12.0, "A_trans": 5.0e4, "omega_crit": 0.0, "lith_log_blend": 0, "cliff_diff_enable": 0,
        "S_cliff": 1.55, "cliff_D_gamma": 0.25, "joint_amp": 0.0, "joint_angle_deg": 0.0,
        "joint_lambda_m": 220.0, "joint_seed": 101, "micro_rough_m": 0.0, "inflow_L_inf_m": 0.0,
        "range_convex_shoulder": 0,
    }
    return v


def trial_cfg_values(K_r, nx=NX, ny=NY, n_steps=None, duration_yr=None):
    v = default_cfg_values(nx, ny, DX)
    for k, val in ENGINE_FIXED.items():
        if k in v:
            v[k] = val
    v["K_r"] = float(K_r)
    v["K_s"] = float(K_r)
    if n_steps is not None:
        v["n_steps"] = int(n_steps)
    if duration_yr is not None:
        v["duration_yr"] = float(duration_yr)
    if set(v.keys()) != set(f[0] for f in SIMCONFIG_FIELDS):
        raise GuardError("cfg field set does not match SimConfig")
    return v



def verify_cpp_uplift_equations(cpp_path):
    """Verify exact mech_id == 5 uniform_U tectonic uplift lines directly on unmodified
    space_lem.cpp (1239dfd5...): L302-L303, L409, L417-L421, L741, L747-L751, L2173, L2208-L2221.
    Accepts either the path to space_lem.cpp or repo_root."""
    p = Path(cpp_path)
    if p.is_dir():
        p = p / PINS["e0_source_cpp"]["path"]
    if not p.is_file():
        raise GuardError("space_lem.cpp missing: %s" % p)
    got_sha = sha256_file(p)
    if got_sha != PINS["e0_source_cpp"]["sha256"]:
        raise GuardError("space_lem.cpp sha256 mismatch: %s" % got_sha)
    lines = p.read_text(encoding="utf-8").splitlines()

    def _ln(i):
        return lines[i - 1].strip() if 1 <= i <= len(lines) else ""

    checks = {
        "L302_SimConfig_mech_id": "int32_t mech_id;" in _ln(302),
        "L303_SimConfig_uniform_U": "double uniform_U;" in _ln(303),
        "L409_precompute_tectonics": _ln(409) == "static void precompute_tectonics(const SimConfig& cfg, Workspace& ws) {",
        "L417_mech_id_5": _ln(417) == "if (cfg.mech_id == 5) {",
        "L418_uniform_U_times_duration": _ln(418) == "const double val = cfg.uniform_U * cfg.duration_yr;",
        "L419_loop_N": _ln(419) == "for (int idx = 0; idx < N; ++idx) {",
        "L420_outlet_zero_interior_val": _ln(420) == "ws.tect_lin_rate[idx] = (cfg.bc_mode == 0 && ws.is_outlet[idx]) ? 0.0 : val;",
        "L741_compute_tectonic_field_fast": _ln(741) == "static void compute_tectonic_field_fast(const SimConfig& cfg, double frac, Workspace& ws) {",
        "L747_linear_mech_5": _ln(747) == "if (cfg.mech_id == 3 || cfg.mech_id == 5 || cfg.mech_id == 6) {",
        "L749_w_curr_frac_tect": _ln(749) == "ws.w_curr[idx] = frac * ws.tect_lin_rate[idx];",
        "L2173_call_precompute_tectonics": _ln(2173) == "precompute_tectonics(cfg, ws);",
        "L2208_time_loop": _ln(2208) == "for (int step = 1; step <= cfg.n_steps; ++step) {",
        "L2209_step_frac": _ln(2209) == "const double frac = static_cast<double>(step) / static_cast<double>(cfg.n_steps);",
        "L2211_tect_call": _ln(2211) == "compute_tectonic_field_fast(cfg, frac, ws);",
        "L2214_dw": _ln(2214) == "const double dw = ws.w_curr[idx] - ws.w_prev[idx];",
        "L2217_R_plus_dw": _ln(2217) == "ws.R[idx] += dw;",
        "L2218_eta_R_plus_H": _ln(2218) == "ws.eta[idx] = ws.R[idx] + ws.H[idx];",
        "L2219_step_tect_m3": _ln(2219) == "step_tect_m3 += dw * dA;",
    }
    checks["pass"] = all(checks.values())
    return checks


def validate_cfg_against_cpp(v):
    """Checks mirroring the C++ behaviour (space_lem.cpp) for the frozen CP109 / ATT-109-D/E values."""
    issues = []
    if v["nx"] < 1 or v["ny"] < 1 or v["dx"] <= 0 or v["dy"] <= 0 or v["n_steps"] < 0:
        issues.append("run_space_lem returns -2 for these grid values")
    if v["outlet_mask"] != 15:
        issues.append("outlet_mask must be 15")
    if not (0.5 <= v["alpha_crit"] <= 0.995):
        issues.append("alpha_crit would be clamped to [0.5, 0.995]")
    if abs(v["S_crit"] - SCRIT_SLOPE) > 1e-12:
        issues.append("S_crit must be 1.25")
    if abs(v["D_hill"] - DHILL_HIGH_M2_YR) > 1e-12:
        issues.append("D_hill must be 0.025 m^2/yr (matching ATT-109-B/C)")
    if abs(v["omega_crit"] - OMEGA_CRIT_VAL) > 1e-12:
        issues.append("omega_crit must be 30.0 m^1.5/yr^0.5 (matching ATT-109-B/C)")
    if v["diff_2d_iso"] != 1:
        issues.append("diff_2d_iso must be 1")
    if not (0.0 <= v["phi"] <= 0.45):
        issues.append("phi outside documented [0, 0.45]")
    if not (0.0 <= v["F_f"] <= 0.5):
        issues.append("F_f outside documented [0, 0.5]")
    if v["H_star"] < 1e-4:
        issues.append("H_star clamped to >= 1e-4")
    if abs(v["m_exp"] - 0.5) > 1e-12:
        issues.append("m_exp != 0.5 (not the sqrt fast path)")
    if abs(v["runoff_r"] - 1.0) > 1e-12:
        issues.append("runoff_r must be 1.0")
    if v["mech_id"] != 5:
        issues.append("mech_id must be 5 (uniform U)")
    if abs(v["uniform_U"] - UNIFORM_U_COAST_RANGE_M_YR) > 1e-15:
        issues.append("uniform_U must be 3.0e-4 m/yr (0.30 mm/yr, single-factor change vs ATT-109-B/C)")
    if v["n_steps"] != 300 or abs(v["duration_yr"] - 150000.0) > 1e-9:
        issues.append("n_steps must be 300 and duration_yr must be 150000.0")
    if v["routing_mode"] != IMFD_ROUTING_MODE:
        issues.append("routing_mode must be 2 (uniform Holmgren IMFD p=2.0)")
    if v["bc_mode"] != 0:
        issues.append("bc_mode must be 0")
    if abs(v["mfd_p"] - IMFD_MFD_P) > 1e-12:
        issues.append("mfd_p must be 2.0")
    if abs(v["A_crit"] - SOLVER_ACRIT_M2) > 1e-12:
        issues.append("A_crit must be 0.0")
    if v["space_gs_iters"] != 6:
        issues.append("space_gs_iters must be 6")
    if v["joint_amp"] > 1e-9 or v["micro_rough_m"] != 0.0 or v["cliff_diff_enable"] != 0 or v["lith_mode"] != 0:
        issues.append("feature flags not off")
    if v["n_inflows"] != 0 or v["noise_rms"] != 0.0 or v["record_stride"] != 0 or v["inflow_L_inf_m"] != 0.0:
        issues.append("inflow/noise/snapshots/infiltration not off")
    if v["K_r"] <= 0 or v["K_s"] != v["K_r"]:
        issues.append("K_r must be > 0 and K_s == K_r")
    return issues

# Solver child process (the ONLY place a dylib is ever loaded; verbatim from ATT-108-A/C/E/G/I/K/M)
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
        diag = SimDiagnostics()
        null = dp()
        t1 = time.perf_counter()
        rc = fn(ctypes.byref(cfg), null, R0c.ctypes.data_as(dp), H0c.ctypes.data_as(dp),
                out_eta.ctypes.data_as(dp), null, null, null, null, null, null, ctypes.c_int32(0),
                ctypes.byref(diag))
        t2 = time.perf_counter()
        msg = {"rc": int(rc), "diag": {f[0]: (int(getattr(diag, f[0])) if f[1] is _I else finite_or_none(getattr(diag, f[0])))
                                       for f in SIMDIAG_FIELDS},
               "eta": out_eta, "load_wall_s": t1 - t0, "call_wall_s": t2 - t1, "error": None}
    except BaseException as exc:  # report, never raise across the pipe
        msg = {"error": ("%s: %s" % (type(exc).__name__, exc)).replace(repo_root_str, "<repo>")}
    try:
        conn.send(msg)
    finally:
        conn.close()


def run_solver_in_child(repo_root, cfg_values, R0, H0, timeout_s, target=None):
    """Spawn a fresh interpreter, run exactly one solver call, enforce a hard wall cap."""
    ctx = multiprocessing.get_context("spawn")
    rconn, wconn = ctx.Pipe(duplex=False)
    lib_abs = str(Path(repo_root) / PINS["e0_dylib"]["path"])
    tgt = target if target is not None else _solver_child_main
    p = ctx.Process(target=tgt, args=(wconn, lib_abs, PINS["e0_dylib"]["sha256"], str(repo_root),
                                      cfg_values, R0, H0))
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
# Parity with ATT-108-A, C, E, G, I, K and M (spec values + 61 verbatim AST definitions)
# ----------------------------------------------------------------------------------------


def _named_segments(src):
    tree = ast.parse(src)
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            out[node.name] = ast.get_source_segment(src, node)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    out[t.id] = ast.get_source_segment(src, node)
                elif isinstance(t, ast.Tuple):
                    for e in t.elts:
                        if isinstance(e, ast.Name):
                            out[e.id] = ast.get_source_segment(src, node)
    return out



def code_parity(repo_root, own_path=None):
    _verify_pin_table(repo_root, AB_PINS, names=["att108a_runner"])
    _verify_pin_table(repo_root, CD_PINS, names=["att108c_runner"])
    _verify_pin_table(repo_root, EF_PINS, names=["att108e_runner"])
    _verify_pin_table(repo_root, GH_PINS, names=["att108g_runner"])
    _verify_pin_table(repo_root, IJ_PINS, names=["att108i_runner"])
    _verify_pin_table(repo_root, KL_PINS, names=["att108k_runner"])
    _verify_pin_table(repo_root, MN_PINS, names=["att108m_runner"])
    _verify_pin_table(repo_root, CP109BC_PINS, names=["att109b_runner"])
    a_src = (Path(repo_root) / AB_PINS["att108a_runner"]["path"]).read_text(encoding="utf-8")
    c_src = (Path(repo_root) / CD_PINS["att108c_runner"]["path"]).read_text(encoding="utf-8")
    e_src = (Path(repo_root) / EF_PINS["att108e_runner"]["path"]).read_text(encoding="utf-8")
    g_src = (Path(repo_root) / GH_PINS["att108g_runner"]["path"]).read_text(encoding="utf-8")
    i_src = (Path(repo_root) / IJ_PINS["att108i_runner"]["path"]).read_text(encoding="utf-8")
    k_src = (Path(repo_root) / KL_PINS["att108k_runner"]["path"]).read_text(encoding="utf-8")
    m_src = (Path(repo_root) / MN_PINS["att108m_runner"]["path"]).read_text(encoding="utf-8")
    b109_src = (Path(repo_root) / CP109BC_PINS["att109b_runner"]["path"]).read_text(encoding="utf-8")
    own_src = Path(own_path or os.path.abspath(__file__)).read_text(encoding="utf-8")
    a_seg, c_seg = _named_segments(a_src), _named_segments(c_src)
    e_seg, g_seg = _named_segments(e_src), _named_segments(g_src)
    i_seg, k_seg, m_seg = _named_segments(i_src), _named_segments(k_src), _named_segments(m_src)
    b109_seg = _named_segments(b109_src)
    o_seg = _named_segments(own_src)
    diffs_a = [n for n in SHARED_CODE_NAMES if n not in a_seg or n not in o_seg or a_seg[n] != o_seg[n]]
    diffs_c_shared = [n for n in SHARED_CODE_NAMES if n not in c_seg or n not in o_seg or c_seg[n] != o_seg[n]]
    diffs_e_shared = [n for n in SHARED_CODE_NAMES if n not in e_seg or n not in o_seg or e_seg[n] != o_seg[n]]
    diffs_g_shared = [n for n in SHARED_CODE_NAMES if n not in g_seg or n not in o_seg or g_seg[n] != o_seg[n]]
    diffs_i_shared = [n for n in SHARED_CODE_NAMES if n not in i_seg or n not in o_seg or i_seg[n] != o_seg[n]]
    diffs_k_shared = [n for n in SHARED_CODE_NAMES if n not in k_seg or n not in o_seg or k_seg[n] != o_seg[n]]
    diffs_m_shared = [n for n in SHARED_CODE_NAMES if n not in m_seg or n not in o_seg or m_seg[n] != o_seg[n]]
    diffs_109b_shared = [n for n in SHARED_CODE_NAMES if n not in b109_seg or n not in o_seg or b109_seg[n] != o_seg[n]]
    diffs_c_extra = [n for n in SHARED_C_CODE_NAMES if n not in c_seg or n not in o_seg or c_seg[n] != o_seg[n]]
    diffs_e_c_extra = [n for n in SHARED_C_CODE_NAMES if n not in e_seg or n not in o_seg or e_seg[n] != o_seg[n]]
    diffs_g_c_extra = [n for n in SHARED_C_CODE_NAMES if n not in g_seg or n not in o_seg or g_seg[n] != o_seg[n]]
    diffs_i_c_extra = [n for n in SHARED_C_CODE_NAMES if n not in i_seg or n not in o_seg or i_seg[n] != o_seg[n]]
    diffs_k_c_extra = [n for n in SHARED_C_CODE_NAMES if n not in k_seg or n not in o_seg or k_seg[n] != o_seg[n]]
    diffs_m_c_extra = [n for n in SHARED_C_CODE_NAMES if n not in m_seg or n not in o_seg or m_seg[n] != o_seg[n]]
    diffs_109b_c_extra = [n for n in SHARED_C_CODE_NAMES if n not in b109_seg or n not in o_seg or b109_seg[n] != o_seg[n]]
    diffs_e_extra = [n for n in SHARED_E_CODE_NAMES if n not in e_seg or n not in o_seg or e_seg[n] != o_seg[n]]
    diffs_g_e_extra = [n for n in SHARED_E_CODE_NAMES if n not in g_seg or n not in o_seg or g_seg[n] != o_seg[n]]
    diffs_i_e_extra = [n for n in SHARED_E_CODE_NAMES if n not in i_seg or n not in o_seg or i_seg[n] != o_seg[n]]
    diffs_k_e_extra = [n for n in SHARED_E_CODE_NAMES if n not in k_seg or n not in o_seg or k_seg[n] != o_seg[n]]
    diffs_m_e_extra = [n for n in SHARED_E_CODE_NAMES if n not in m_seg or n not in o_seg or m_seg[n] != o_seg[n]]
    diffs_109b_e_extra = [n for n in SHARED_E_CODE_NAMES if n not in b109_seg or n not in o_seg or b109_seg[n] != o_seg[n]]
    diffs_g_extra = [n for n in SHARED_G_CODE_NAMES if n not in g_seg or n not in o_seg or g_seg[n] != o_seg[n]]
    diffs_i_g_extra = [n for n in SHARED_G_CODE_NAMES if n not in i_seg or n not in o_seg or i_seg[n] != o_seg[n]]
    diffs_k_g_extra = [n for n in SHARED_G_CODE_NAMES if n not in k_seg or n not in o_seg or k_seg[n] != o_seg[n]]
    diffs_m_g_extra = [n for n in SHARED_G_CODE_NAMES if n not in m_seg or n not in o_seg or m_seg[n] != o_seg[n]]
    diffs_109b_g_extra = [n for n in SHARED_G_CODE_NAMES if n not in b109_seg or n not in o_seg or b109_seg[n] != o_seg[n]]
    diffs_i_extra = [n for n in SHARED_I_CODE_NAMES if n not in i_seg or n not in o_seg or i_seg[n] != o_seg[n]]
    diffs_k_i_extra = [n for n in SHARED_I_CODE_NAMES if n not in k_seg or n not in o_seg or k_seg[n] != o_seg[n]]
    diffs_m_i_extra = [n for n in SHARED_I_CODE_NAMES if n not in m_seg or n not in o_seg or m_seg[n] != o_seg[n]]
    diffs_109b_i_extra = [n for n in SHARED_I_CODE_NAMES if n not in b109_seg or n not in o_seg or b109_seg[n] != o_seg[n]]
    diffs_k_extra = [n for n in SHARED_K_CODE_NAMES if n not in k_seg or n not in o_seg or k_seg[n] != o_seg[n]]
    diffs_m_k_extra = [n for n in SHARED_K_CODE_NAMES if n not in m_seg or n not in o_seg or m_seg[n] != o_seg[n]]
    diffs_109b_k_extra = [n for n in SHARED_K_CODE_NAMES if n not in b109_seg or n not in o_seg or b109_seg[n] != o_seg[n]]
    imports_pred = bool(re.search(
        r"^\s*(import|from)\s+(run_v98_cp108_elder_creek|run_v98c_cp108c_outlet_boundary|"
        r"run_v98e_cp108e_mfd_routing|run_v98g_cp108g_acrit_channel_init|"
        r"run_v98i_cp108i_dhill_diffusivity|run_v98k_cp108k_dhill_mid|"
        r"run_v98m_cp108m_hybrid_imfd|run_v99b_cp109b_omega_dhill)",
        own_src, re.M))
    all_diffs = (
        diffs_a, diffs_c_shared, diffs_e_shared, diffs_g_shared, diffs_i_shared, diffs_k_shared, diffs_m_shared, diffs_109b_shared,
        diffs_c_extra, diffs_e_c_extra, diffs_g_c_extra, diffs_i_c_extra, diffs_k_c_extra, diffs_m_c_extra, diffs_109b_c_extra,
        diffs_e_extra, diffs_g_e_extra, diffs_i_e_extra, diffs_k_e_extra, diffs_m_e_extra, diffs_109b_e_extra,
        diffs_g_extra, diffs_i_g_extra, diffs_k_g_extra, diffs_m_g_extra, diffs_109b_g_extra,
        diffs_i_extra, diffs_k_i_extra, diffs_m_i_extra, diffs_109b_i_extra,
        diffs_k_extra, diffs_m_k_extra, diffs_109b_k_extra,
    )
    return {
        "n_shared_acegikm_109b": len(SHARED_CODE_NAMES),
        "n_shared_cegikm_109b_extra": len(SHARED_C_CODE_NAMES),
        "n_shared_egikm_109b_striping": len(SHARED_E_CODE_NAMES),
        "n_shared_gikm_109b_fluting_steep": len(SHARED_G_CODE_NAMES),
        "n_shared_ikm_109b_density_guard": len(SHARED_I_CODE_NAMES),
        "n_shared_km_109b_closure_diff": len(SHARED_K_CODE_NAMES),
        "n_total_ast_verified": (len(SHARED_CODE_NAMES) + len(SHARED_C_CODE_NAMES)
                                 + len(SHARED_E_CODE_NAMES) + len(SHARED_G_CODE_NAMES)
                                 + len(SHARED_I_CODE_NAMES) + len(SHARED_K_CODE_NAMES)),
        "differing_vs_att108a": diffs_a,
        "differing_vs_att108c_shared": diffs_c_shared,
        "differing_vs_att108e_shared": diffs_e_shared,
        "differing_vs_att108g_shared": diffs_g_shared,
        "differing_vs_att108i_shared": diffs_i_shared,
        "differing_vs_att108k_shared": diffs_k_shared,
        "differing_vs_att108m_shared": diffs_m_shared,
        "differing_vs_att109b_shared": diffs_109b_shared,
        "differing_vs_att108c_extra": diffs_c_extra,
        "differing_vs_att108e_c_extra": diffs_e_c_extra,
        "differing_vs_att108g_c_extra": diffs_g_c_extra,
        "differing_vs_att108i_c_extra": diffs_i_c_extra,
        "differing_vs_att108k_c_extra": diffs_k_c_extra,
        "differing_vs_att108m_c_extra": diffs_m_c_extra,
        "differing_vs_att109b_c_extra": diffs_109b_c_extra,
        "differing_vs_att108e_striping": diffs_e_extra,
        "differing_vs_att108g_striping": diffs_g_e_extra,
        "differing_vs_att108i_striping": diffs_i_e_extra,
        "differing_vs_att108k_striping": diffs_k_e_extra,
        "differing_vs_att108m_striping": diffs_m_e_extra,
        "differing_vs_att109b_striping": diffs_109b_e_extra,
        "differing_vs_att108g_fluting_steep": diffs_g_extra,
        "differing_vs_att108i_fluting_steep": diffs_i_g_extra,
        "differing_vs_att108k_fluting_steep": diffs_k_g_extra,
        "differing_vs_att108m_fluting_steep": diffs_m_g_extra,
        "differing_vs_att109b_fluting_steep": diffs_109b_g_extra,
        "differing_vs_att108i_density_guard": diffs_i_extra,
        "differing_vs_att108k_density_guard": diffs_k_i_extra,
        "differing_vs_att108m_density_guard": diffs_m_i_extra,
        "differing_vs_att109b_density_guard": diffs_109b_i_extra,
        "differing_vs_att108k_closure_diff": diffs_k_extra,
        "differing_vs_att108m_closure_diff": diffs_m_k_extra,
        "differing_vs_att109b_closure_diff": diffs_109b_k_extra,
        "imports_predecessor_runner": imports_pred,
        "pass": bool(all(not d for d in all_diffs) and not imports_pred),
    }


def spec_parity_with_predecessors(repo_root):
    _verify_pin_table(repo_root, AB_PINS, names=["att108a_spec"])
    _verify_pin_table(repo_root, CD_PINS, names=["att108c_spec"])
    _verify_pin_table(repo_root, EF_PINS, names=["att108e_spec"])
    _verify_pin_table(repo_root, GH_PINS, names=["att108g_spec"])
    _verify_pin_table(repo_root, IJ_PINS, names=["att108i_spec"])
    _verify_pin_table(repo_root, KL_PINS, names=["att108k_spec"])
    _verify_pin_table(repo_root, MN_PINS, names=["att108m_spec"])
    _verify_pin_table(repo_root, CP109BC_PINS, names=["att109b_spec"])
    a = strict_json_load(Path(repo_root) / AB_PINS["att108a_spec"]["path"])["frozen_design"]
    c = strict_json_load(Path(repo_root) / CD_PINS["att108c_spec"]["path"])["frozen_design"]
    e = strict_json_load(Path(repo_root) / EF_PINS["att108e_spec"]["path"])["frozen_design"]
    g = strict_json_load(Path(repo_root) / GH_PINS["att108g_spec"]["path"])["frozen_design"]
    i = strict_json_load(Path(repo_root) / IJ_PINS["att108i_spec"]["path"])["frozen_design"]
    k_spec = strict_json_load(Path(repo_root) / KL_PINS["att108k_spec"]["path"])["frozen_design"]
    m_spec = strict_json_load(Path(repo_root) / MN_PINS["att108m_spec"]["path"])["frozen_design"]
    b109_spec = strict_json_load(Path(repo_root) / CP109BC_PINS["att109b_spec"]["path"])["frozen_design"]
    mine = json.loads(json.dumps(FROZEN))
    res = {
        "shared_keys_equal_att108a": {k: a.get(k) == mine.get(k) for k in SHARED_FROZEN_KEYS},
        "shared_keys_equal_att108c": {k: c.get(k) == mine.get(k) for k in SHARED_FROZEN_KEYS},
        "shared_keys_equal_att108e": {k: e.get(k) == mine.get(k) for k in SHARED_FROZEN_KEYS},
        "shared_keys_equal_att108g": {k: g.get(k) == mine.get(k) for k in SHARED_FROZEN_KEYS},
        "shared_keys_equal_att108i": {k: i.get(k) == mine.get(k) for k in SHARED_FROZEN_KEYS},
        "shared_keys_equal_att108k": {k: k_spec.get(k) == mine.get(k) for k in SHARED_FROZEN_KEYS},
        "shared_keys_equal_att108m": {k: m_spec.get(k) == mine.get(k) for k in SHARED_FROZEN_KEYS},
        "shared_keys_equal_att109b": {k: b109_spec.get(k) == mine.get(k) for k in SHARED_FROZEN_KEYS},
        "boundary_correction_equal_predecessors": (
            c.get("boundary_correction") == mine.get("boundary_correction")
            and e.get("boundary_correction") == mine.get("boundary_correction")
            and g.get("boundary_correction") == mine.get("boundary_correction")
            and i.get("boundary_correction") == mine.get("boundary_correction")
            and k_spec.get("boundary_correction") == mine.get("boundary_correction")
            and m_spec.get("boundary_correction") == mine.get("boundary_correction")
            and b109_spec.get("boundary_correction") == mine.get("boundary_correction")
        ),
        "striping_metrics_equal_predecessors": (
            e.get("striping_metrics") == mine.get("striping_metrics")
            and g.get("striping_metrics") == mine.get("striping_metrics")
            and i.get("striping_metrics") == mine.get("striping_metrics")
            and k_spec.get("striping_metrics") == mine.get("striping_metrics")
            and m_spec.get("striping_metrics") == mine.get("striping_metrics")
            and b109_spec.get("striping_metrics") == mine.get("striping_metrics")
        ),
        "fluting_4_8_metrics_equal_predecessors": (
            g.get("fluting_4_8_metrics") == mine.get("fluting_4_8_metrics")
            and i.get("fluting_4_8_metrics") == mine.get("fluting_4_8_metrics")
            and k_spec.get("fluting_4_8_metrics") == mine.get("fluting_4_8_metrics")
            and m_spec.get("fluting_4_8_metrics") == mine.get("fluting_4_8_metrics")
            and b109_spec.get("fluting_4_8_metrics") == mine.get("fluting_4_8_metrics")
        ),
        "diagnostic_breakdowns_equal_predecessors": (
            i.get("diagnostic_breakdowns") == mine.get("diagnostic_breakdowns")
            and k_spec.get("diagnostic_breakdowns") == mine.get("diagnostic_breakdowns")
            and m_spec.get("diagnostic_breakdowns") == mine.get("diagnostic_breakdowns")
            and b109_spec.get("diagnostic_breakdowns") == mine.get("diagnostic_breakdowns")
        ),
    }
    ea, ec, ee, eg, ei, ek, em_prev, eb109, e_cur = (
        a["engine_fixed"], c["engine_fixed"], e["engine_fixed"],
        g["engine_fixed"], i["engine_fixed"], k_spec["engine_fixed"],
        m_spec["engine_fixed"], b109_spec["engine_fixed"], mine["engine_fixed"]
    )
    res["engine_keys_equal_set"] = (
        sorted(ea.keys()) == sorted(ec.keys()) == sorted(ee.keys())
        == sorted(eg.keys()) == sorted(ei.keys()) == sorted(ek.keys())
        == sorted(em_prev.keys()) == sorted(eb109.keys()) == sorted(e_cur.keys())
    )
    res["engine_differing_keys_vs_att109b"] = sorted(k for k in set(eb109) | set(e_cur) if eb109.get(k) != e_cur.get(k))
    res["engine_differing_keys_vs_att108i"] = sorted(k for k in set(ei) | set(e_cur) if ei.get(k) != e_cur.get(k))
    res["engine_differing_keys_vs_att108e"] = sorted(k for k in set(ee) | set(e_cur) if ee.get(k) != e_cur.get(k))
    res["engine_differing_keys_vs_att108k"] = sorted(k for k in set(ek) | set(e_cur) if ek.get(k) != e_cur.get(k))
    res["engine_differing_keys_vs_att108g"] = sorted(k for k in set(eg) | set(e_cur) if eg.get(k) != e_cur.get(k))
    res["engine_differing_keys_vs_att108m"] = sorted(k for k in set(em_prev) | set(e_cur) if em_prev.get(k) != e_cur.get(k))
    res["engine_differing_keys_vs_att108c"] = sorted(k for k in set(ec) | set(e_cur) if ec.get(k) != e_cur.get(k))
    res["engine_differing_keys_vs_att108a"] = sorted(k for k in set(ea) | set(e_cur) if ea.get(k) != e_cur.get(k))
    kr_lists = [
        [t["K_r"] for t in sp["trials"] if t["kind"] == "candidate"]
        for sp in (a, c, e, g, i, k_spec, m_spec, b109_spec, mine)
    ]
    res["kr_grid_equal"] = all(kl == KR_GRID for kl in kr_lists)

    cfg_diff_vs_109b = {}
    cfg_diff_vs_i = {}
    cfg_diff_vs_e = {}
    for k in KR_GRID:
        v = trial_cfg_values(k)
        ref_b109 = default_cfg_values(NX, NY, DX)
        for kk, val in eb109.items():
            if kk in ref_b109:
                ref_b109[kk] = val
        ref_b109["K_r"] = float(k)
        ref_b109["K_s"] = float(k)
        diffs_b109 = sorted(kk for kk in set(v) | set(ref_b109) if v.get(kk) != ref_b109.get(kk))
        cfg_diff_vs_109b[repr(k)] = {
            "differing_fields": diffs_b109,
            "ours_uniform_U": v["uniform_U"],
            "att109b_uniform_U": ref_b109["uniform_U"],
            "only_uniform_U_1p5e4_to_3e4": (
                diffs_b109 == ["uniform_U"]
                and abs(v["uniform_U"] - UNIFORM_U_COAST_RANGE_M_YR) < 1e-15
                and abs(ref_b109["uniform_U"] - UNIFORM_U_NOMINAL_M_YR) < 1e-15
            ),
        }
        ref_i = default_cfg_values(NX, NY, DX)
        for kk, val in ei.items():
            if kk in ref_i:
                ref_i[kk] = val
        ref_i["K_r"] = float(k)
        ref_i["K_s"] = float(k)
        diffs_i = sorted(kk for kk in set(v) | set(ref_i) if v.get(kk) != ref_i.get(kk))
        cfg_diff_vs_i[repr(k)] = {
            "differing_fields": diffs_i,
            "only_omega_crit_and_uniform_U": (
                diffs_i == ["omega_crit", "uniform_U"]
                and v["omega_crit"] == OMEGA_CRIT_VAL and ref_i["omega_crit"] == 0.0
                and abs(v["uniform_U"] - UNIFORM_U_COAST_RANGE_M_YR) < 1e-15
                and abs(ref_i["uniform_U"] - UNIFORM_U_NOMINAL_M_YR) < 1e-15
            ),
        }
        ref_e = default_cfg_values(NX, NY, DX)
        for kk, val in ee.items():
            if kk in ref_e:
                ref_e[kk] = val
        ref_e["K_r"] = float(k)
        ref_e["K_s"] = float(k)
        diffs_e = sorted(kk for kk in set(v) | set(ref_e) if v.get(kk) != ref_e.get(kk))
        cfg_diff_vs_e[repr(k)] = {
            "differing_fields": diffs_e,
            "only_Dhill_omega_crit_and_uniform_U": (
                diffs_e == ["D_hill", "omega_crit", "uniform_U"]
                and v["D_hill"] == DHILL_HIGH_M2_YR and ref_e["D_hill"] == DHILL_BASE_M2_YR
                and v["omega_crit"] == OMEGA_CRIT_VAL and ref_e["omega_crit"] == 0.0
                and abs(v["uniform_U"] - UNIFORM_U_COAST_RANGE_M_YR) < 1e-15
                and abs(ref_e["uniform_U"] - UNIFORM_U_NOMINAL_M_YR) < 1e-15
            ),
        }
    res["cfg_vs_att109b"] = cfg_diff_vs_109b
    res["cfg_vs_att108i"] = cfg_diff_vs_i
    res["cfg_vs_att108e"] = cfg_diff_vs_e
    res["pass"] = bool(
        all(res["shared_keys_equal_att108a"].values())
        and all(res["shared_keys_equal_att108c"].values())
        and all(res["shared_keys_equal_att108e"].values())
        and all(res["shared_keys_equal_att108g"].values())
        and all(res["shared_keys_equal_att108i"].values())
        and all(res["shared_keys_equal_att108k"].values())
        and all(res["shared_keys_equal_att108m"].values())
        and all(res["shared_keys_equal_att109b"].values())
        and res["boundary_correction_equal_predecessors"]
        and res["striping_metrics_equal_predecessors"]
        and res["fluting_4_8_metrics_equal_predecessors"]
        and res["diagnostic_breakdowns_equal_predecessors"]
        and res["engine_keys_equal_set"]
        and res["engine_differing_keys_vs_att109b"] == [ENGINE_ONLY_DIFF_KEY_VS_109B]
        and res["engine_differing_keys_vs_att108i"] == sorted(ENGINE_DIFF_KEYS_VS_I)
        and res["engine_differing_keys_vs_att108e"] == sorted(ENGINE_DIFF_KEYS_VS_E)
        and res["engine_differing_keys_vs_att108k"] == sorted(ENGINE_DIFF_KEYS_VS_K)
        and res["engine_differing_keys_vs_att108g"] == sorted(ENGINE_DIFF_KEYS_VS_G)
        and res["engine_differing_keys_vs_att108m"] == sorted(ENGINE_DIFF_KEYS_VS_M)
        and res["engine_differing_keys_vs_att108c"] == sorted(ENGINE_DIFF_KEYS_VS_C)
        and res["engine_differing_keys_vs_att108a"] == sorted(ENGINE_DIFF_KEYS_VS_A)
        and res["kr_grid_equal"]
        and all(x["only_uniform_U_1p5e4_to_3e4"] for x in cfg_diff_vs_109b.values())
        and all(x["only_omega_crit_and_uniform_U"] for x in cfg_diff_vs_i.values())
        and all(x["only_Dhill_omega_crit_and_uniform_U"] for x in cfg_diff_vs_e.values())
    )
    return res

# ----------------------------------------------------------------------------------------
# Predecessor trend CSVs and frozen terminal eta references (ATT-108-B..N + ATT-109-C)
# ----------------------------------------------------------------------------------------
TREND_COLS = ["trial_index", "trial_id", "kind", "K_r", "rmse_cal", "rmse_hold", "rmse_basin", "bias_cal",
              "bias_hold", "f1_cal", "f1_hold", "f1_basin", "dd_ratio_cal", "dd_ratio_hold", "dd_ratio_basin",
              "abs_ln_dd_cal", "abs_ln_dd_hold", "rc", "diag_ok", "call_wall_s"]
C_BENCH_COLS = ["trial_index", "attempt", "boundary"] + TREND_COLS[1:]
E_BENCH_COLS = ["trial_index", "attempt", "boundary", "routing"] + TREND_COLS[1:]
G_BENCH_COLS = ["trial_index", "attempt", "boundary", "routing", "A_crit_m2"] + TREND_COLS[1:]
BENCH_COLS = ["trial_index", "attempt", "boundary", "routing", "A_crit_m2", "D_hill_m2_yr"] + TREND_COLS[1:]
FAIL_COLS = ["trial_index", "attempt", "trial_id", "K_r", "reason", "rc", "diag_ok", "child_wall_s"]
_METRIC_COLS = {"rmse": "rmse_m", "bias": "bias_m", "f1": "f1", "dd_ratio": "dd_ratio", "abs_ln_dd": "abs_ln_dd_ratio"}
_SIDE = {"cal": "M_CAL", "hold": "M_HOLD", "basin": "M_BASIN"}


def read_att108b_trend(repo_root):
    _verify_pin_table(repo_root, AB_PINS, names=["att108b_trend_csv"])
    with open(Path(repo_root) / AB_PINS["att108b_trend_csv"]["path"], "r", newline="") as f:
        rows = list(csv.reader(f))
    if rows[0] != TREND_COLS:
        raise GuardError("ATT-108-B trend CSV header differs from frozen TREND_COLS")
    body = [dict(zip(TREND_COLS, r)) for r in rows[1:]]
    if [int(r["trial_index"]) for r in body] != [1, 2, 3, 4, 5]:
        raise GuardError("ATT-108-B trend CSV must hold exactly trials 1-5")
    return body


def read_att108d_trend(repo_root):
    _verify_pin_table(repo_root, CD_PINS, names=["att108d_trend_csv"])
    with open(Path(repo_root) / CD_PINS["att108d_trend_csv"]["path"], "r", newline="") as f:
        rows = list(csv.reader(f))
    if rows[0] != C_BENCH_COLS:
        raise GuardError("ATT-108-D trend CSV header differs from frozen C_BENCH_COLS")
    body = [dict(zip(C_BENCH_COLS, r)) for r in rows[1:]]
    if [int(r["trial_index"]) for r in body] != list(range(1, 10)):
        raise GuardError("ATT-108-D trend CSV must hold exactly trials 1-9")
    b_rows = read_att108b_trend(repo_root)
    for i in range(5):
        if body[i]["attempt"] != PRIOR_B_ATTEMPT or body[i]["boundary"] != BOUNDARY_B:
            raise GuardError("ATT-108-D CSV row %d attempt/boundary mismatch" % (i + 1))
        for c in TREND_COLS:
            if body[i][c] != b_rows[i][c]:
                raise GuardError("ATT-108-D CSV row %d differs from ATT-108-B in %s" % (i + 1, c))
    for i in range(5, 9):
        if body[i]["attempt"] != PRIOR_D_ATTEMPT or body[i]["boundary"] != BOUNDARY_D:
            raise GuardError("ATT-108-D CSV row %d attempt/boundary mismatch" % (i + 1))
    return body


def read_att108f_trend(repo_root):
    _verify_pin_table(repo_root, EF_PINS, names=["att108f_trend_csv"])
    with open(Path(repo_root) / EF_PINS["att108f_trend_csv"]["path"], "r", newline="") as f:
        rows = list(csv.reader(f))
    if rows[0] != E_BENCH_COLS:
        raise GuardError("ATT-108-F trend CSV header differs from frozen E_BENCH_COLS")
    body = [dict(zip(E_BENCH_COLS, r)) for r in rows[1:]]
    if [int(r["trial_index"]) for r in body] != list(range(1, 14)):
        raise GuardError("ATT-108-F trend CSV must hold exactly trials 1-13")
    d_rows = read_att108d_trend(repo_root)
    for i in range(9):
        exp_rt = ROUTING_NONE if i == 0 else ROUTING_D8
        if body[i]["routing"] != exp_rt:
            raise GuardError("ATT-108-F CSV row %d routing mismatch" % (i + 1))
        for c in C_BENCH_COLS:
            if body[i][c] != d_rows[i][c]:
                raise GuardError("ATT-108-F CSV row %d differs from ATT-108-D in %s" % (i + 1, c))
    for i in range(9, 13):
        if (body[i]["attempt"] != PRIOR_F_ATTEMPT or body[i]["boundary"] != BOUNDARY_D
                or body[i]["routing"] != ROUTING_IMFD):
            raise GuardError("ATT-108-F CSV row %d attempt/boundary/routing mismatch" % (i + 1))
    return body


def read_att108h_trend(repo_root):
    _verify_pin_table(repo_root, GH_PINS, names=["att108h_trend_csv"])
    with open(Path(repo_root) / GH_PINS["att108h_trend_csv"]["path"], "r", newline="") as f:
        rows = list(csv.reader(f))
    if rows[0] != G_BENCH_COLS:
        raise GuardError("ATT-108-H trend CSV header differs from frozen G_BENCH_COLS")
    body = [dict(zip(G_BENCH_COLS, r)) for r in rows[1:]]
    if [int(r["trial_index"]) for r in body] != list(range(1, 18)):
        raise GuardError("ATT-108-H trend CSV must hold exactly trials 1-17")
    f_rows = read_att108f_trend(repo_root)
    for i in range(13):
        exp_ac = ACRIT_NONE_STR if i == 0 else ACRIT_ZERO_STR
        if body[i]["A_crit_m2"] != exp_ac:
            raise GuardError("ATT-108-H CSV row %d A_crit_m2 mismatch" % (i + 1))
        for c in E_BENCH_COLS:
            if body[i][c] != f_rows[i][c]:
                raise GuardError("ATT-108-H CSV row %d differs from ATT-108-F in %s" % (i + 1, c))
    for i in range(13, 17):
        if (body[i]["attempt"] != PRIOR_H_ATTEMPT or body[i]["boundary"] != BOUNDARY_D
                or body[i]["routing"] != ROUTING_IMFD or body[i]["A_crit_m2"] != ACRIT_H_STR):
            raise GuardError("ATT-108-H CSV row %d attempt/boundary/routing/A_crit_m2 mismatch" % (i + 1))
    return body


def read_att108j_trend(repo_root):
    _verify_pin_table(repo_root, IJ_PINS, names=["att108j_trend_csv"])
    with open(Path(repo_root) / IJ_PINS["att108j_trend_csv"]["path"], "r", newline="") as f:
        rows = list(csv.reader(f))
    if rows[0] != BENCH_COLS:
        raise GuardError("ATT-108-J trend CSV header differs from frozen 25-column BENCH_COLS")
    body = [dict(zip(BENCH_COLS, r)) for r in rows[1:]]
    if [int(r["trial_index"]) for r in body] != list(range(1, 22)):
        raise GuardError("ATT-108-J trend CSV must hold exactly trials 1-21")
    h_rows = read_att108h_trend(repo_root)
    for i in range(17):
        exp_dh = DHILL_NONE_STR if i == 0 else DHILL_BASE_STR
        if body[i]["D_hill_m2_yr"] != exp_dh:
            raise GuardError("ATT-108-J CSV row %d D_hill_m2_yr mismatch" % (i + 1))
        for c in G_BENCH_COLS:
            if body[i][c] != h_rows[i][c]:
                raise GuardError("ATT-108-J CSV row %d differs from ATT-108-H in %s" % (i + 1, c))
    for i in range(17, 21):
        if (body[i]["attempt"] != PRIOR_J_ATTEMPT or body[i]["boundary"] != BOUNDARY_D
                or body[i]["routing"] != ROUTING_IMFD or body[i]["A_crit_m2"] != ACRIT_ZERO_STR
                or body[i]["D_hill_m2_yr"] != DHILL_HIGH_STR):
            raise GuardError("ATT-108-J CSV row %d attempt/boundary/routing/A_crit/D_hill mismatch" % (i + 1))
    return body


def read_att108l_trend(repo_root):
    _verify_pin_table(repo_root, KL_PINS, names=["att108l_trend_csv"])
    with open(Path(repo_root) / KL_PINS["att108l_trend_csv"]["path"], "r", newline="") as f:
        rows = list(csv.reader(f))
    if rows[0] != BENCH_COLS:
        raise GuardError("ATT-108-L trend CSV header differs from frozen 25-column BENCH_COLS")
    body = [dict(zip(BENCH_COLS, r)) for r in rows[1:]]
    if [int(r["trial_index"]) for r in body] != list(range(1, 26)):
        raise GuardError("ATT-108-L trend CSV must hold exactly trials 1-25")
    j_rows = read_att108j_trend(repo_root)
    for i in range(21):
        for c in BENCH_COLS:
            if body[i][c] != j_rows[i][c]:
                raise GuardError("ATT-108-L CSV row %d differs from ATT-108-J in %s" % (i + 1, c))
    for i in range(21, 25):
        if (body[i]["attempt"] != PRIOR_L_ATTEMPT or body[i]["boundary"] != BOUNDARY_D
                or body[i]["routing"] != ROUTING_IMFD or body[i]["A_crit_m2"] != ACRIT_ZERO_STR
                or body[i]["D_hill_m2_yr"] != DHILL_MID_STR):
            raise GuardError("ATT-108-L CSV row %d attempt/boundary/routing/A_crit/D_hill mismatch" % (i + 1))
    return body


def read_att108n_trend(repo_root):
    _verify_pin_table(repo_root, MN_PINS, names=["att108n_trend_csv"])
    with open(Path(repo_root) / MN_PINS["att108n_trend_csv"]["path"], "r", newline="") as f:
        rows = list(csv.reader(f))
    if rows[0] != BENCH_COLS:
        raise GuardError("ATT-108-N trend CSV header differs from frozen 25-column BENCH_COLS")
    body = [dict(zip(BENCH_COLS, r)) for r in rows[1:]]
    if [int(r["trial_index"]) for r in body] != list(range(1, 30)):
        raise GuardError("ATT-108-N trend CSV must hold exactly trials 1-29")
    l_rows = read_att108l_trend(repo_root)
    for i in range(25):
        for c in BENCH_COLS:
            if body[i][c] != l_rows[i][c]:
                raise GuardError("ATT-108-N CSV row %d differs from ATT-108-L in %s" % (i + 1, c))
    for i in range(25, 29):
        if (body[i]["attempt"] != PRIOR_N_ATTEMPT or body[i]["boundary"] != BOUNDARY_D
                or body[i]["routing"] != ROUTING_HYBRID or body[i]["A_crit_m2"] != ACRIT_ZERO_STR
                or body[i]["D_hill_m2_yr"] != DHILL_BASE_STR):
            raise GuardError("ATT-108-N CSV row %d attempt/boundary/routing/A_crit/D_hill mismatch" % (i + 1))
    return body


def att108b_eta(repo_root, index):
    key = "att108b_t%02d_eta" % index
    _verify_pin_table(repo_root, AB_PINS, names=[key])
    with np.load(Path(repo_root) / AB_PINS[key]["path"], allow_pickle=False) as z:
        if z.files != ["eta"]:
            raise GuardError("unexpected keys in %s" % key)
        return np.ascontiguousarray(z["eta"], dtype=np.float64)


def att108d_eta(repo_root, index):
    key = "att108d_t%02d_eta" % index
    _verify_pin_table(repo_root, CD_PINS, names=[key])
    with np.load(Path(repo_root) / CD_PINS[key]["path"], allow_pickle=False) as z:
        if z.files != ["eta"]:
            raise GuardError("unexpected keys in %s" % key)
        return np.ascontiguousarray(z["eta"], dtype=np.float64)


def att108f_eta(repo_root, index):
    key = "att108f_t%02d_eta" % index
    _verify_pin_table(repo_root, EF_PINS, names=[key])
    with np.load(Path(repo_root) / EF_PINS[key]["path"], allow_pickle=False) as z:
        if z.files != ["eta"]:
            raise GuardError("unexpected keys in %s" % key)
        return np.ascontiguousarray(z["eta"], dtype=np.float64)


def att108h_eta(repo_root, index):
    key = "att108h_t%02d_eta" % index
    _verify_pin_table(repo_root, GH_PINS, names=[key])
    with np.load(Path(repo_root) / GH_PINS[key]["path"], allow_pickle=False) as z:
        if z.files != ["eta"]:
            raise GuardError("unexpected keys in %s" % key)
        return np.ascontiguousarray(z["eta"], dtype=np.float64)


def att108j_eta(repo_root, index):
    key = "att108j_t%02d_eta" % index
    _verify_pin_table(repo_root, IJ_PINS, names=[key])
    with np.load(Path(repo_root) / IJ_PINS[key]["path"], allow_pickle=False) as z:
        if z.files != ["eta"]:
            raise GuardError("unexpected keys in %s" % key)
        return np.ascontiguousarray(z["eta"], dtype=np.float64)


def att108l_eta(repo_root, index):
    key = "att108l_t%02d_eta" % index
    _verify_pin_table(repo_root, KL_PINS, names=[key])
    with np.load(Path(repo_root) / KL_PINS[key]["path"], allow_pickle=False) as z:
        if z.files != ["eta"]:
            raise GuardError("unexpected keys in %s" % key)
        return np.ascontiguousarray(z["eta"], dtype=np.float64)


def att108n_eta(repo_root, index):
    key = "att108n_t%02d_eta" % index
    _verify_pin_table(repo_root, MN_PINS, names=[key])
    with np.load(Path(repo_root) / MN_PINS[key]["path"], allow_pickle=False) as z:
        if z.files != ["eta"]:
            raise GuardError("unexpected keys in %s" % key)
        return np.ascontiguousarray(z["eta"], dtype=np.float64)


def _csv_float(s):
    return None if s == "" else float(s)


def read_att109c_trend(repo_root):
    _verify_pin_table(repo_root, CP109BC_PINS, names=["att109c_trend_csv"])
    with open(Path(repo_root) / CP109BC_PINS["att109c_trend_csv"]["path"], "r", newline="") as f:
        rows = list(csv.reader(f))
    if rows[0] != BENCH_COLS:
        raise GuardError("ATT-109-C trend CSV header differs from frozen 25-column BENCH_COLS")
    body = [dict(zip(BENCH_COLS, r)) for r in rows[1:]]
    if [int(r["trial_index"]) for r in body] != list(range(1, 34)):
        raise GuardError("ATT-109-C trend CSV must hold exactly trials 1-33")
    n_rows = read_att108n_trend(repo_root)
    for i in range(29):
        for c in BENCH_COLS:
            if body[i][c] != n_rows[i][c]:
                raise GuardError("ATT-109-C CSV row %d differs from ATT-108-N in %s" % (i + 1, c))
    for i in range(29, 33):
        if (body[i]["attempt"] != PRIOR_C109_ATTEMPT or body[i]["boundary"] != BOUNDARY_D
                or body[i]["routing"] != ROUTING_IMFD or body[i]["A_crit_m2"] != ACRIT_ZERO_STR
                or body[i]["D_hill_m2_yr"] != DHILL_HIGH_STR):
            raise GuardError("ATT-109-C CSV row %d attempt/boundary/routing/A_crit/D_hill mismatch" % (i + 1))
    return body


def att109c_eta(repo_root, index):
    key = "att109c_t%02d_eta" % index
    _verify_pin_table(repo_root, CP109BC_PINS, names=[key])
    with np.load(Path(repo_root) / CP109BC_PINS[key]["path"], allow_pickle=False) as z:
        if z.files != ["eta"]:
            raise GuardError("unexpected keys in %s" % key)
        return np.ascontiguousarray(z["eta"], dtype=np.float64)


def metrics_match_trend_row(m, row):
    """Exact (bit-for-bit) equality of recomputed metrics with a frozen trend CSV row."""
    bad = []
    for col in TREND_COLS[4:17]:
        key, side = col.rsplit("_", 1)
        if key == "abs_ln_dd":
            val = m[_SIDE[side]]["abs_ln_dd_ratio"]
        else:
            val = m[_SIDE[side]][_METRIC_COLS[key]]
        ref = _csv_float(row[col])
        if not ((val is None and ref is None) or (val is not None and ref is not None and float(val) == ref)):
            bad.append(col)
    return bad


def b0_summary_parity(repo_root, b0):
    _verify_pin_table(repo_root, AB_PINS, names=["att108b_run_summary"])
    s = strict_json_load(Path(repo_root) / AB_PINS["att108b_run_summary"]["path"])
    t1 = [t for t in s["trials"] if t["index"] == 1][0]
    ref = t1["metrics"]
    bad = []
    for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
        for f, v in ref[mk].items():
            if b0[mk].get(f) != v:
                bad.append(mk + "." + f)
    return {"att108b_selected_trial_index": s.get("selected_trial_index"), "mismatched_fields": bad,
            "n_fields_compared": sum(len(ref[mk]) for mk in ref)}


def d_summary_parity(repo_root, b0, b0_extra, d_ref):
    _verify_pin_table(repo_root, CD_PINS, names=["att108d_run_summary"])
    s = strict_json_load(Path(repo_root) / CD_PINS["att108d_run_summary"]["path"])
    bad = []
    b0_ref = s["baseline_B0"]["metrics"]
    for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
        for f, v in b0_ref[mk].items():
            if b0[mk].get(f) != v:
                bad.append("B0." + mk + "." + f)
    for f, v in s["baseline_B0"]["extra"].items():
        if b0_extra.get(f) != v:
            bad.append("B0.extra." + f)
    for t_s in s["trials"]:
        k = float(t_s["K_r"])
        got = d_ref[k]
        for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
            for f, v in t_s["metrics"][mk].items():
                if got["metrics"][mk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], mk, f))
        for f, v in t_s["extra"].items():
            if f == "edge_ring_equals_init":
                continue
            if got["extra"].get(f) != v:
                bad.append("%s.extra.%s" % (t_s["id"], f))
    return {"att108d_selected_trial_index": s.get("selected_trial_index"), "mismatched_fields": bad}


def f_summary_parity(repo_root, b0, b0_extra, b0_striping, f_ref):
    _verify_pin_table(repo_root, EF_PINS, names=["att108f_run_summary"])
    s = strict_json_load(Path(repo_root) / EF_PINS["att108f_run_summary"]["path"])
    bad = []
    b0_ref = s["baseline_B0"]["metrics"]
    for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
        for f, v in b0_ref[mk].items():
            if b0[mk].get(f) != v:
                bad.append("B0." + mk + "." + f)
    for f, v in s["baseline_B0"]["extra"].items():
        if b0_extra.get(f) != v:
            bad.append("B0.extra." + f)
    for f, v in s["baseline_B0"]["striping"].items():
        if b0_striping.get(f) != v:
            bad.append("B0.striping." + f)
    for t_s in s["trials"]:
        k = float(t_s["K_r"])
        got = f_ref[k]
        for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
            for f, v in t_s["metrics"][mk].items():
                if got["metrics"][mk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], mk, f))
        for f, v in t_s["extra"].items():
            if f == "edge_ring_equals_init":
                continue
            if got["extra"].get(f) != v:
                bad.append("%s.extra.%s" % (t_s["id"], f))
        for f, v in t_s["striping"].items():
            if got["striping"].get(f) != v:
                bad.append("%s.striping.%s" % (t_s["id"], f))
        if t_s.get("diag") and t_s["diag"].get("max_slope_final") is not None:
            diff_s = abs(float(t_s["diag"]["max_slope_final"]) - got["steep_relief"]["max_slope_final_grid"])
            if diff_s > 1e-12:
                bad.append("%s.max_slope_final(diff=%g)" % (t_s["id"], diff_s))
    return {"att108f_selected_trial_index": s.get("selected_trial_index"), "mismatched_fields": bad}


def h_summary_parity(repo_root, b0, b0_sub, b0_extra, b0_striping, b0_fluting, b0_steep, h_ref):
    _verify_pin_table(repo_root, GH_PINS, names=["att108h_run_summary"])
    s = strict_json_load(Path(repo_root) / GH_PINS["att108h_run_summary"]["path"])
    bad = []
    f4_max_h = None
    for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
        for f, v in s["baseline_B0"]["metrics"][mk].items():
            if b0[mk].get(f) != v:
                bad.append("B0." + mk + "." + f)
    for sk in ("M_HOLD_WEST", "M_HOLD_EAST"):
        for f, v in s["baseline_B0"]["holdout_subbasins"][sk].items():
            if b0_sub[sk].get(f) != v:
                bad.append("B0." + sk + "." + f)
    for key, got_d in (("extra", b0_extra), ("striping", b0_striping),
                       ("fluting_4_8", b0_fluting), ("steep_relief", b0_steep)):
        for f, v in s["baseline_B0"][key].items():
            if got_d.get(f) != v:
                bad.append("B0.%s.%s" % (key, f))
    for t_s in s["trials"]:
        k = float(t_s["K_r"])
        got = h_ref[k]
        if t_s.get("index") == 17 and t_s.get("diag"):
            f4_max_h = float(t_s["diag"]["max_H_final"])
            if f4_max_h != F4_MAX_H_FINAL_REF_M:
                bad.append("F4.max_H_final(%r!=%r)" % (f4_max_h, F4_MAX_H_FINAL_REF_M))
        for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
            for f, v in t_s["metrics"][mk].items():
                if got["metrics"][mk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], mk, f))
        for sk in ("M_HOLD_WEST", "M_HOLD_EAST"):
            for f, v in t_s["holdout_subbasins"][sk].items():
                if got["holdout_subbasins"][sk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], sk, f))
        for key in ("extra", "striping", "fluting_4_8", "steep_relief"):
            for f, v in t_s[key].items():
                if f in ("edge_ring_equals_init", "solver_diag_max_slope_final"):
                    continue
                if got[key].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], key, f))
        if t_s.get("diag") and t_s["diag"].get("max_slope_final") is not None:
            diff_s = abs(float(t_s["diag"]["max_slope_final"]) - got["steep_relief"]["max_slope_final_grid"])
            if diff_s > 1e-12:
                bad.append("%s.max_slope_final(diff=%g)" % (t_s["id"], diff_s))
    return {
        "att108h_selected_trial_index": s.get("selected_trial_index"),
        "att108h_H_ACRIT_verdict": s.get("hypothesis_H_ACRIT", {}).get("verdict"),
        "F4_max_H_final_m": f4_max_h,
        "mismatched_fields": bad,
    }


def j_summary_parity(repo_root, b0, b0_sub, b0_cd, b0_extra, b0_striping, b0_fluting, b0_steep, j_ref):
    _verify_pin_table(repo_root, IJ_PINS, names=["att108j_run_summary"])
    s = strict_json_load(Path(repo_root) / IJ_PINS["att108j_run_summary"]["path"])
    bad = []
    g4_max_h = None
    for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
        for f, v in s["baseline_B0"]["metrics"][mk].items():
            if b0[mk].get(f) != v:
                bad.append("B0." + mk + "." + f)
    for sk in ("M_HOLD_WEST", "M_HOLD_EAST"):
        for f, v in s["baseline_B0"]["holdout_subbasins"][sk].items():
            if b0_sub[sk].get(f) != v:
                bad.append("B0." + sk + "." + f)
    for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
        for f, v in s["baseline_B0"]["channel_density"][mk].items():
            if b0_cd[mk].get(f) != v:
                bad.append("B0.channel_density.%s.%s" % (mk, f))
    for key, got_d in (("extra", b0_extra), ("striping", b0_striping),
                       ("fluting_4_8", b0_fluting), ("steep_relief", b0_steep)):
        for f, v in s["baseline_B0"][key].items():
            if got_d.get(f) != v:
                bad.append("B0.%s.%s" % (key, f))
    for t_s in s["trials"]:
        k = float(t_s["K_r"])
        got = j_ref[k]
        if t_s.get("index") == 21 and t_s.get("diag"):
            g4_max_h = float(t_s["diag"]["max_H_final"])
            if g4_max_h != G4_MAX_H_FINAL_REF_M:
                bad.append("G4.max_H_final(%r!=%r)" % (g4_max_h, G4_MAX_H_FINAL_REF_M))
        for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
            for f, v in t_s["metrics"][mk].items():
                if got["metrics"][mk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], mk, f))
        for sk in ("M_HOLD_WEST", "M_HOLD_EAST"):
            for f, v in t_s["holdout_subbasins"][sk].items():
                if got["holdout_subbasins"][sk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], sk, f))
        for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
            for f, v in t_s["channel_density"][mk].items():
                if got["channel_density"][mk].get(f) != v:
                    bad.append("%s.channel_density.%s.%s" % (t_s["id"], mk, f))
        for key in ("extra", "striping", "fluting_4_8", "steep_relief"):
            for f, v in t_s[key].items():
                if f in ("edge_ring_equals_init", "solver_diag_max_slope_final"):
                    continue
                if got[key].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], key, f))
        if t_s.get("diag") and t_s["diag"].get("max_slope_final") is not None:
            diff_s = abs(float(t_s["diag"]["max_slope_final"]) - got["steep_relief"]["max_slope_final_grid"])
            if diff_s > 1e-12:
                bad.append("%s.max_slope_final(diff=%g)" % (t_s["id"], diff_s))
    return {
        "att108j_selected_trial_index": s.get("selected_trial_index"),
        "att108j_H_DHILL_verdict": s.get("hypothesis_H_DHILL", {}).get("verdict"),
        "G4_max_H_final_m": g4_max_h,
        "mismatched_fields": bad,
    }


def l_summary_parity(repo_root, r0_icbc, b0, b0_sub, b0_cd, b0_extra, b0_striping, b0_fluting, b0_steep, l_ref):
    _verify_pin_table(repo_root, KL_PINS, names=["att108l_run_summary"])
    s = strict_json_load(Path(repo_root) / KL_PINS["att108l_run_summary"]["path"])
    bad = []
    for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
        for f, v in s["baseline_B0"]["metrics"][mk].items():
            if b0[mk].get(f) != v:
                bad.append("B0." + mk + "." + f)
    for sk in ("M_HOLD_WEST", "M_HOLD_EAST"):
        for f, v in s["baseline_B0"]["holdout_subbasins"][sk].items():
            if b0_sub[sk].get(f) != v:
                bad.append("B0." + sk + "." + f)
    for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
        for f, v in s["baseline_B0"]["channel_density"][mk].items():
            if b0_cd[mk].get(f) != v:
                bad.append("B0.channel_density.%s.%s" % (mk, f))
    for key, got_d in (("extra", b0_extra), ("striping", b0_striping),
                       ("fluting_4_8", b0_fluting), ("steep_relief", b0_steep)):
        for f, v in s["baseline_B0"][key].items():
            if got_d.get(f) != v:
                bad.append("B0.%s.%s" % (key, f))
    for t_s in s["trials"]:
        k = float(t_s["K_r"])
        got = l_ref[k]
        for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
            for f, v in t_s["metrics"][mk].items():
                if got["metrics"][mk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], mk, f))
        for sk in ("M_HOLD_WEST", "M_HOLD_EAST"):
            for f, v in t_s["holdout_subbasins"][sk].items():
                if got["holdout_subbasins"][sk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], sk, f))
        for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
            for f, v in t_s["channel_density"][mk].items():
                if got["channel_density"][mk].get(f) != v:
                    bad.append("%s.channel_density.%s.%s" % (t_s["id"], mk, f))
        for key in ("extra", "striping", "fluting_4_8", "steep_relief"):
            for f, v in t_s[key].items():
                if f in ("edge_ring_equals_init", "solver_diag_max_slope_final"):
                    continue
                if got[key].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], key, f))
        if t_s.get("diag"):
            if t_s["diag"].get("max_slope_final") is not None:
                diff_s = abs(float(t_s["diag"]["max_slope_final"]) - got["steep_relief"]["max_slope_final_grid"])
                if diff_s > 1e-12:
                    bad.append("%s.max_slope_final(diff=%g)" % (t_s["id"], diff_s))
            da = diffusion_substeps_audit(t_s["diag"])
            if da != t_s.get("diffusion_substeps_audit"):
                bad.append("%s.diffusion_substeps_audit" % t_s["id"])
            z_l = att108l_eta(repo_root, t_s["index"])
            cl = compute_solid_pore_closure(z_l, r0_icbc, t_s["diag"])
            if cl != t_s.get("solid_pore_closure"):
                bad.append("%s.solid_pore_closure" % t_s["id"])
    return {
        "att108l_selected_trial_index": s.get("selected_trial_index"),
        "att108l_H_DHILL_MID_verdict": s.get("hypothesis_H_DHILL_MID", {}).get("verdict"),
        "mismatched_fields": bad,
    }


def n_summary_parity(repo_root, r0_icbc, b0, b0_sub, b0_cd, b0_extra, b0_striping, b0_fluting, b0_steep, n_ref):
    _verify_pin_table(repo_root, MN_PINS, names=["att108n_run_summary"])
    s = strict_json_load(Path(repo_root) / MN_PINS["att108n_run_summary"]["path"])
    bad = []
    for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
        for f, v in s["baseline_B0"]["metrics"][mk].items():
            if b0[mk].get(f) != v:
                bad.append("B0." + mk + "." + f)
    for sk in ("M_HOLD_WEST", "M_HOLD_EAST"):
        for f, v in s["baseline_B0"]["holdout_subbasins"][sk].items():
            if b0_sub[sk].get(f) != v:
                bad.append("B0." + sk + "." + f)
    for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
        for f, v in s["baseline_B0"]["channel_density"][mk].items():
            if b0_cd[mk].get(f) != v:
                bad.append("B0.channel_density.%s.%s" % (mk, f))
    for key, got_d in (("extra", b0_extra), ("striping", b0_striping),
                       ("fluting_4_8", b0_fluting), ("steep_relief", b0_steep)):
        for f, v in s["baseline_B0"][key].items():
            if got_d.get(f) != v:
                bad.append("B0.%s.%s" % (key, f))
    for t_s in s["trials"]:
        k = float(t_s["K_r"])
        got = n_ref[k]
        for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
            for f, v in t_s["metrics"][mk].items():
                if got["metrics"][mk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], mk, f))
        for sk in ("M_HOLD_WEST", "M_HOLD_EAST"):
            for f, v in t_s["holdout_subbasins"][sk].items():
                if got["holdout_subbasins"][sk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], sk, f))
        for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
            for f, v in t_s["channel_density"][mk].items():
                if got["channel_density"][mk].get(f) != v:
                    bad.append("%s.channel_density.%s.%s" % (t_s["id"], mk, f))
        for key in ("extra", "striping", "fluting_4_8", "steep_relief"):
            for f, v in t_s[key].items():
                if f in ("edge_ring_equals_init", "solver_diag_max_slope_final"):
                    continue
                if got[key].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], key, f))
        if t_s.get("diag"):
            if t_s["diag"].get("max_slope_final") is not None:
                diff_s = abs(float(t_s["diag"]["max_slope_final"]) - got["steep_relief"]["max_slope_final_grid"])
                if diff_s > 1e-12:
                    bad.append("%s.max_slope_final(diff=%g)" % (t_s["id"], diff_s))
            da = diffusion_substeps_audit(t_s["diag"])
            if da != t_s.get("diffusion_substeps_audit"):
                bad.append("%s.diffusion_substeps_audit" % t_s["id"])
            z_n = att108n_eta(repo_root, t_s["index"])
            cl = compute_solid_pore_closure(z_n, r0_icbc, t_s["diag"])
            if cl != t_s.get("solid_pore_closure"):
                bad.append("%s.solid_pore_closure" % t_s["id"])
    return {
        "att108n_selected_trial_index": s.get("selected_trial_index"),
        "att108n_H_HYBRID_verdict": s.get("hypothesis_H_HYBRID", {}).get("verdict"),
        "mismatched_fields": bad,
    }


def compute_2_8c_spectrum(z, ic, m_basin, obs_spec=None):
    """Companion full 2-8-cell (0.125 <= fr <= 0.50) spectral breakdown (2-4c + 4-8c + combined 2-8c)
    on tight M_BASIN bbox, reported side-by-side alongside primary tight-bbox flute_ratio_4_8."""
    rows, cols = np.where(m_basin)
    rmin, rmax = int(rows.min()), int(rows.max())
    cmin, cmax = int(cols.min()), int(cols.max())
    diff = np.asarray(z[rmin:rmax + 1, cmin:cmax + 1], dtype=np.float64) - np.asarray(
        ic[rmin:rmax + 1, cmin:cmax + 1], dtype=np.float64)
    h, w = diff.shape
    fx = np.fft.fftfreq(w)[None, :]
    fy = np.fft.fftfreq(h)[:, None]
    fr = np.hypot(fx, fy)
    ang = np.degrees(np.arctan2(fy, fx)) % 180.0
    d45 = np.abs(((ang + 22.5) % 45.0) - 22.5)
    b24 = (fr >= 0.25) & (fr <= 0.50)
    b48 = (fr >= 0.125) & (fr < 0.25)
    b28 = (fr >= 0.125) & (fr <= 0.50)
    grid = d45 <= 5.0
    off = d45 > 5.0
    if np.all(diff == 0.0):
        P = np.zeros_like(diff)
    else:
        win = np.outer(np.hanning(h), np.hanning(w))
        P = np.abs(np.fft.fft2((diff - float(np.mean(diff))) * win)) ** 2
    out = {
        "P_tot_2_4": float(np.sum(P[b24])),
        "P_grid_2_4": float(np.sum(P[b24 & grid])),
        "P_off_2_4": float(np.sum(P[b24 & off])),
        "P_tot_4_8": float(np.sum(P[b48])),
        "P_grid_4_8": float(np.sum(P[b48 & grid])),
        "P_off_4_8": float(np.sum(P[b48 & off])),
        "P_tot_2_8": float(np.sum(P[b28])),
        "P_grid_2_8": float(np.sum(P[b28 & grid])),
        "P_off_2_8": float(np.sum(P[b28 & off])),
        "n_bins_2_8": int(np.sum(b28)),
    }
    if obs_spec is not None and obs_spec.get("P_tot_2_8", 0.0) > 0.0:
        out["ratio_P_tot_2_8_vs_obs"] = out["P_tot_2_8"] / float(obs_spec["P_tot_2_8"])
        out["ratio_P_off_2_8_vs_obs"] = out["P_off_2_8"] / float(obs_spec["P_off_2_8"])
    else:
        out["ratio_P_tot_2_8_vs_obs"] = None
        out["ratio_P_off_2_8_vs_obs"] = None
    return out



def compute_unbiased_rmse_diag(z, obs, all_masks):
    """Unbiased RMSE decomposition (RMSE^2 = unbRMSE^2 + bias^2), Pearson r, and std ratio
    across all 5 masks (diagnostic only; never alters AST-identical compute_metrics)."""
    z = np.ascontiguousarray(z, dtype=np.float64)
    obs = np.ascontiguousarray(obs, dtype=np.float64)
    out = {}
    for name, m in all_masks.items():
        zm = z[m]
        om = obs[m]
        diff = zm - om
        mse = float(np.mean(diff * diff))
        bias = float(np.mean(diff))
        unb = float(np.std(diff))
        bias_frac = (bias * bias / mse) if mse > 0.0 else 0.0
        sz = float(np.std(zm))
        so = float(np.std(om))
        sr = (sz / so) if so > 0.0 else None
        pr = float(np.corrcoef(zm, om)[0, 1]) if (sz > 0.0 and so > 0.0) else None
        out[name] = {
            "rmse_m": float(math.sqrt(mse)),
            "unbiased_rmse_m": unb,
            "bias_m": bias,
            "bias_sq_frac_mse": bias_frac,
            "std_ratio": sr,
            "pearson_r": pr,
        }
    return out


def c109_summary_parity(repo_root, r0_icbc, b0, b0_sub, b0_cd, b0_extra, b0_striping, b0_fluting, b0_steep, c109_ref):
    _verify_pin_table(repo_root, CP109BC_PINS, names=["att109c_run_summary"])
    s = strict_json_load(Path(repo_root) / CP109BC_PINS["att109c_run_summary"]["path"])
    bad = []
    j4_max_h = None
    for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
        for f, v in s["baseline_B0"]["metrics"][mk].items():
            if b0[mk].get(f) != v:
                bad.append("B0." + mk + "." + f)
    for sk in ("M_HOLD_WEST", "M_HOLD_EAST"):
        for f, v in s["baseline_B0"]["holdout_subbasins"][sk].items():
            if b0_sub[sk].get(f) != v:
                bad.append("B0." + sk + "." + f)
    for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
        for f, v in s["baseline_B0"]["channel_density"][mk].items():
            if b0_cd[mk].get(f) != v:
                bad.append("B0.channel_density.%s.%s" % (mk, f))
    for key, got_d in (("extra", b0_extra), ("striping", b0_striping),
                       ("fluting_4_8", b0_fluting), ("steep_relief", b0_steep)):
        for f, v in s["baseline_B0"][key].items():
            if got_d.get(f) != v:
                bad.append("B0.%s.%s" % (key, f))
    for t_s in s["trials"]:
        k = float(t_s["K_r"])
        got = c109_ref[k]
        if t_s.get("index") == 33 and t_s.get("diag"):
            j4_max_h = float(t_s["diag"]["max_H_final"])
            if abs(j4_max_h - J4_MAX_H_FINAL_REF_M) > 1e-12:
                bad.append("J4.max_H_final(%r!=%r)" % (j4_max_h, J4_MAX_H_FINAL_REF_M))
        for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
            for f, v in t_s["metrics"][mk].items():
                if got["metrics"][mk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], mk, f))
        for sk in ("M_HOLD_WEST", "M_HOLD_EAST"):
            for f, v in t_s["holdout_subbasins"][sk].items():
                if got["holdout_subbasins"][sk].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], sk, f))
        for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
            for f, v in t_s["channel_density"][mk].items():
                if got["channel_density"][mk].get(f) != v:
                    bad.append("%s.channel_density.%s.%s" % (t_s["id"], mk, f))
        for key in ("extra", "striping", "fluting_4_8", "steep_relief"):
            for f, v in t_s[key].items():
                if f in ("edge_ring_equals_init", "solver_diag_max_slope_final"):
                    continue
                if got[key].get(f) != v:
                    bad.append("%s.%s.%s" % (t_s["id"], key, f))
        if t_s.get("spectrum_2_8c") != got.get("spectrum_2_8c"):
            bad.append("%s.spectrum_2_8c" % t_s["id"])
        if t_s.get("diag"):
            if t_s["diag"].get("max_slope_final") is not None:
                diff_s = abs(float(t_s["diag"]["max_slope_final"]) - got["steep_relief"]["max_slope_final_grid"])
                if diff_s > 1e-12:
                    bad.append("%s.max_slope_final(diff=%g)" % (t_s["id"], diff_s))
            da = diffusion_substeps_audit(t_s["diag"])
            if da != t_s.get("diffusion_substeps_audit"):
                bad.append("%s.diffusion_substeps_audit" % t_s["id"])
            z_c = att109c_eta(repo_root, t_s["index"])
            cl = compute_solid_pore_closure(z_c, r0_icbc, t_s["diag"])
            if cl != t_s.get("solid_pore_closure"):
                bad.append("%s.solid_pore_closure" % t_s["id"])
    return {
        "att109c_selected_trial_index": s.get("selected_trial_index"),
        "att109c_H_OMEGA_DHILL_verdict": s.get("hypothesis_H_OMEGA_DHILL", {}).get("verdict"),
        "att109c_fallback_branch": s.get("hypothesis_H_OMEGA_DHILL", {}).get("fallback_decision", {}).get("branch"),
        "J4_max_H_final_m": j4_max_h,
        "mismatched_fields": bad,
    }


def prepare_context(pkg_dir, repo_root):
    """Everything execute needs before results/ may be created. Raises GuardError on any mismatch."""
    verify_pins(repo_root)
    verify_ab_pins(repo_root)
    verify_cd_pins(repo_root)
    verify_ef_pins(repo_root)
    verify_gh_pins(repo_root)
    verify_ij_pins(repo_root)
    verify_kl_pins(repo_root)
    verify_mn_pins(repo_root)
    verify_cp109a_pins(repo_root)
    verify_cp109b_r1_pins(repo_root)
    verify_cp109bc_pins(repo_root)
    a = load_att108a_npz(repo_root)
    c = load_att108c_npz(repo_root)
    for k in ("obs", "IC", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH"):
        if k not in a:
            raise GuardError("ATT-108-A npz lacks key %s" % k)
    for k in ("IC_BC", "M_BAND_CHANGED"):
        if k not in c:
            raise GuardError("ATT-108-C npz lacks key %s" % k)
    fresh, obs_topo, raw = recompute_targets(repo_root)
    ident = {}
    for k in ("obs", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH"):
        ident[k] = bool(np.array_equal(fresh[k], a[k]) and fresh[k].dtype == a[k].dtype)
    ident["IC_max_abs_diff_m"] = float(np.max(np.abs(fresh["IC"] - a["IC"])))
    ident["IC_exact"] = bool(np.array_equal(fresh["IC"], a["IC"]))
    ident["IC_BC_exact"] = bool(np.array_equal(fresh["IC_BC"], c["IC_BC"]) and fresh["IC_BC"].dtype == c["IC_BC"].dtype)
    ident["M_BAND_CHANGED_exact"] = bool(
        np.array_equal(fresh["M_BAND_CHANGED"], c["M_BAND_CHANGED"])
        and fresh["M_BAND_CHANGED"].dtype == c["M_BAND_CHANGED"].dtype)
    m_east = fresh["M_HOLD_EAST"]
    m_west = fresh["M_HOLD_WEST"]
    ident["holdout_subbasins_exact"] = bool(
        int(m_west.sum()) == HOLD_WEST_EXPECTED_CELLS
        and int(m_east.sum()) == HOLD_EAST_EXPECTED_CELLS
        and np.array_equal(m_west | m_east, a["M_HOLD"])
        and not np.any(m_west & m_east)
    )
    if not all(ident[k] for k in ("obs", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH",
                                  "IC_BC_exact", "M_BAND_CHANGED_exact", "holdout_subbasins_exact")) or ident["IC_max_abs_diff_m"] > 1e-9:
        raise GuardError("Pinned ATT-108-A/C arrays differ from fresh recomputation: %s" % ident)
    arrs = {k: a[k] for k in ("obs", "IC", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH")}
    arrs["M_HOLD_WEST"] = m_west
    arrs["M_HOLD_EAST"] = m_east
    arrs["IC_BC"] = np.ascontiguousarray(c["IC_BC"], dtype=np.float64)
    arrs["M_BAND_CHANGED"] = c["M_BAND_CHANGED"]
    masks = {"M_CAL": arrs["M_CAL"], "M_HOLD": arrs["M_HOLD"], "M_BASIN": arrs["M_BASIN"]}
    sub_masks = {"M_HOLD_WEST": m_west, "M_HOLD_EAST": m_east}
    all_masks = {"M_CAL": arrs["M_CAL"], "M_HOLD": arrs["M_HOLD"], "M_BASIN": arrs["M_BASIN"],
                 "M_HOLD_WEST": m_west, "M_HOLD_EAST": m_east}
    seed = read_att109c_trend(repo_root)
    obs_fluting_raw = compute_fluting_4_8(arrs["obs"], arrs["IC"], arrs["M_BASIN"])
    obs_p_off = obs_fluting_raw["P_off_4_8"]
    obs_p_off_m = obs_fluting_raw["P_off_4_8_masked_basin"]
    obs_fluting = compute_fluting_4_8(arrs["obs"], arrs["IC"], arrs["M_BASIN"], obs_p_off, obs_p_off_m)
    obs_spec28_raw = compute_2_8c_spectrum(arrs["obs"], arrs["IC"], arrs["M_BASIN"])
    obs_spec28 = compute_2_8c_spectrum(arrs["obs"], arrs["IC"], arrs["M_BASIN"], obs_spec28_raw)
    obs_striping = striping_metrics(arrs["obs"], arrs["IC"], arrs["M_BASIN"], sim_topo=obs_topo)
    obs_steep = steep_slope_and_relief_diag(arrs["obs"], arrs, obs_topo)
    obs_cd = compute_channel_density_diag(obs_topo, obs_topo, all_masks)
    b0_topo = d8_topology(arrs["IC"])
    b0 = compute_metrics(arrs["IC"], arrs["obs"], obs_topo, masks, sim_topo=b0_topo)
    b0_sub = compute_metrics(arrs["IC"], arrs["obs"], obs_topo, sub_masks, sim_topo=b0_topo)
    b0_extra = extra_diag(arrs["IC"], arrs)
    b0_striping = striping_metrics(arrs["IC"], arrs["IC"], arrs["M_BASIN"], sim_topo=b0_topo)
    b0_fluting = compute_fluting_4_8(arrs["IC"], arrs["IC"], arrs["M_BASIN"], obs_p_off, obs_p_off_m)
    b0_steep = steep_slope_and_relief_diag(arrs["IC"], arrs, obs_topo)
    b0_cd = compute_channel_density_diag(b0_topo, obs_topo, all_masks)
    b0_unb = compute_unbiased_rmse_diag(arrs["IC"], arrs["obs"], all_masks)
    b0_bad = metrics_match_trend_row(b0, seed[0])
    b0_sum = b0_summary_parity(repo_root, b0)
    if b0_bad or b0_sum["mismatched_fields"] or seed[0]["trial_id"] != FROZEN["baseline"]["id"]:
        raise GuardError("B0 does not reproduce ATT-108-B..N / ATT-109-C trial 1 exactly: %s %s" % (b0_bad, b0_sum["mismatched_fields"]))

    def _score_ref(z, row, idx, label, include_spec28=False):
        t_z = d8_topology(z)
        m_z = compute_metrics(z, arrs["obs"], obs_topo, masks, sim_topo=t_z)
        bad_z = metrics_match_trend_row(m_z, row)
        if bad_z:
            raise GuardError("%s trial %d metrics not reproduced from frozen eta: %s" % (label, idx, bad_z))
        item = {
            "index": idx,
            "id": row["trial_id"],
            "metrics": m_z,
            "unbiased_rmse": compute_unbiased_rmse_diag(z, arrs["obs"], all_masks),
            "holdout_subbasins": compute_metrics(z, arrs["obs"], obs_topo, sub_masks, sim_topo=t_z),
            "channel_density": compute_channel_density_diag(t_z, obs_topo, all_masks),
            "extra": extra_diag(z, arrs),
            "striping": striping_metrics(z, arrs["IC"], arrs["M_BASIN"], sim_topo=t_z),
            "fluting_4_8": compute_fluting_4_8(z, arrs["IC"], arrs["M_BASIN"], obs_p_off, obs_p_off_m),
            "steep_relief": steep_slope_and_relief_diag(z, arrs, obs_topo),
        }
        if include_spec28:
            item["spectrum_2_8c"] = compute_2_8c_spectrum(z, arrs["IC"], arrs["M_BASIN"], obs_spec28)
        return item

    b_ref, d_ref, f_ref, h_ref, j_ref, l_ref, n_ref, c109_ref = {}, {}, {}, {}, {}, {}, {}, {}
    hist_density_by_idx = {
        1: {
            "precision_50m": b0_cd["M_HOLD"]["precision_50m"],
            "rank_matched_f1_50m": b0_cd["M_HOLD"]["rank_matched_f1_50m"],
        }
    }
    all_hist_cd = {1: ("B0_IC_NEUTRAL", b0_cd)}
    for t in TRIALS:
        for key_pair, loader, target_map, label, inc_sp in (
            ("paired_att108b_trial", att108b_eta, b_ref, "ATT-108-B", False),
            ("paired_att108d_trial", att108d_eta, d_ref, "ATT-108-D", False),
            ("paired_att108f_trial", att108f_eta, f_ref, "ATT-108-F", False),
            ("paired_att108h_trial", att108h_eta, h_ref, "ATT-108-H", False),
            ("paired_att108j_trial", att108j_eta, j_ref, "ATT-108-J", False),
            ("paired_att108l_trial", att108l_eta, l_ref, "ATT-108-L", False),
            ("paired_att108n_trial", att108n_eta, n_ref, "ATT-108-N", False),
            ("paired_att109c_trial", att109c_eta, c109_ref, "ATT-109-C", True),
        ):
            pi = t[key_pair]["index"]
            prow = seed[pi - 1]
            if prow["trial_id"] != t[key_pair]["id"] or float(prow["K_r"]) != t["K_r"]:
                raise GuardError("%s pairing mismatch for %s" % (label, t["id"]))
            target_map[t["K_r"]] = _score_ref(loader(repo_root, pi), prow, pi, label, include_spec28=inc_sp)
            hist_density_by_idx[pi] = {
                "precision_50m": target_map[t["K_r"]]["channel_density"]["M_HOLD"]["precision_50m"],
                "rank_matched_f1_50m": target_map[t["K_r"]]["channel_density"]["M_HOLD"]["rank_matched_f1_50m"],
            }
            all_hist_cd[pi] = (prow["trial_id"], target_map[t["K_r"]]["channel_density"])

    max_rm_hold = (0.0, None)
    max_rm_all = (0.0, None)
    for idx in sorted(all_hist_cd):
        tid, cd_map = all_hist_cd[idx]
        for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST"):
            diff_rm = abs(cd_map[mk]["rank_matched_f1_50m"] - cd_map[mk]["rank_matched_exact_n_f1_50m"])
            if mk == "M_HOLD" and diff_rm > max_rm_hold[0]:
                max_rm_hold = (diff_rm, "%s (trial %d)" % (tid, idx))
            if diff_rm > max_rm_all[0]:
                max_rm_all = (diff_rm, "%s (trial %d) %s" % (tid, idx, mk))
    rm_diff_bounds = {
        "n_historical_trials": len(all_hist_cd),
        "max_abs_diff_M_HOLD": max_rm_hold[0],
        "max_abs_diff_M_HOLD_trial": max_rm_hold[1],
        "max_abs_diff_all_5_masks": max_rm_all[0],
        "max_abs_diff_all_5_masks_trial_mask": max_rm_all[1],
        "within_frozen_bounds": bool(max_rm_hold[0] <= 0.0051 and max_rm_all[0] <= 0.0090),
    }

    d_sum = d_summary_parity(repo_root, b0, b0_extra, d_ref)
    if d_sum["mismatched_fields"]:
        raise GuardError("ATT-108-D summary parity mismatch: %s" % d_sum["mismatched_fields"][:5])
    f_sum = f_summary_parity(repo_root, b0, b0_extra, b0_striping, f_ref)
    if f_sum["mismatched_fields"]:
        raise GuardError("ATT-108-F summary parity mismatch: %s" % f_sum["mismatched_fields"][:5])
    h_sum = h_summary_parity(repo_root, b0, b0_sub, b0_extra, b0_striping, b0_fluting, b0_steep, h_ref)
    if h_sum["mismatched_fields"]:
        raise GuardError("ATT-108-H summary parity mismatch: %s" % h_sum["mismatched_fields"][:5])
    j_sum = j_summary_parity(repo_root, b0, b0_sub, b0_cd, b0_extra, b0_striping, b0_fluting, b0_steep, j_ref)
    if j_sum["mismatched_fields"]:
        raise GuardError("ATT-108-J summary parity mismatch: %s" % j_sum["mismatched_fields"][:5])
    l_sum = l_summary_parity(repo_root, arrs["IC_BC"], b0, b0_sub, b0_cd, b0_extra,
                             b0_striping, b0_fluting, b0_steep, l_ref)
    if l_sum["mismatched_fields"]:
        raise GuardError("ATT-108-L summary parity mismatch: %s" % l_sum["mismatched_fields"][:5])
    n_sum = n_summary_parity(repo_root, arrs["IC_BC"], b0, b0_sub, b0_cd, b0_extra,
                             b0_striping, b0_fluting, b0_steep, n_ref)
    if n_sum["mismatched_fields"]:
        raise GuardError("ATT-108-N summary parity mismatch: %s" % n_sum["mismatched_fields"][:5])
    c109_sum = c109_summary_parity(repo_root, arrs["IC_BC"], b0, b0_sub, b0_cd, b0_extra,
                                   b0_striping, b0_fluting, b0_steep, c109_ref)
    if c109_sum["mismatched_fields"]:
        raise GuardError("ATT-109-C summary parity mismatch: %s" % c109_sum["mismatched_fields"][:5])
    return {
        "arrs": arrs, "masks": masks, "sub_masks": sub_masks, "all_masks": all_masks,
        "obs_topo": obs_topo, "raw": raw, "seed": seed,
        "b0": b0, "b0_sub": b0_sub, "b0_extra": b0_extra, "b0_striping": b0_striping,
        "b0_fluting": b0_fluting, "b0_steep": b0_steep, "b0_cd": b0_cd, "b0_unb": b0_unb,
        "obs_striping": obs_striping, "obs_fluting": obs_fluting, "obs_spec28": obs_spec28,
        "obs_steep": obs_steep, "obs_cd": obs_cd,
        "b_ref": b_ref, "d_ref": d_ref, "f_ref": f_ref, "h_ref": h_ref,
        "j_ref": j_ref, "l_ref": l_ref, "n_ref": n_ref, "c109_ref": c109_ref,
        "hist_density_by_idx": hist_density_by_idx, "rm_diff_bounds_33_trials": rm_diff_bounds,
        "target_identity": ident,
        "b0_summary_parity": b0_sum, "d_summary_parity": d_sum,
        "f_summary_parity": f_sum, "h_summary_parity": h_sum,
        "j_summary_parity": j_sum, "l_summary_parity": l_sum,
        "n_summary_parity": n_sum, "c109_summary_parity": c109_sum,
    }

# Boundary-band invariants (verbatim from ATT-108-C, E, G, I, K & M)
# ----------------------------------------------------------------------------------------


def band_invariants(arrs):
    from scipy import ndimage
    obs, ic, icbc, mb = arrs["obs"], arrs["IC"], arrs["IC_BC"], arrs["M_BASIN"]
    _, band, d = make_ic_bc(obs, ic)
    edge = d == 0
    changed = icbc != ic
    dist_to_basin = ndimage.distance_transform_edt(~mb) * DX
    per = (obs - ic)[edge]
    out = {
        "band_cells": int(band.sum()), "edge_ring_cells": int(edge.sum()), "changed_cells": int(changed.sum()),
        "changed_equals_npz_mask": bool(np.array_equal(changed, arrs["M_BAND_CHANGED"])),
        "changed_subset_of_band": bool(not np.any(changed & ~band)),
        "band_cells_in_M_BASIN": int(np.sum(band & mb)), "band_cells_in_M_CAL": int(np.sum(band & arrs["M_CAL"])),
        "band_cells_in_M_HOLD": int(np.sum(band & arrs["M_HOLD"])),
        "band_cells_on_obs_main_channels_in_basin": int(np.sum(band & arrs["OBS_MAIN_CH"] & mb)),
        "min_band_to_basin_distance_m": float(dist_to_basin[band].min()),
        "min_basin_edge_distance_cells": int(d[mb].min()),
        "icbc_equals_ic_on_M_BASIN": bool(np.array_equal(icbc[mb], ic[mb])),
        "icbc_equals_ic_off_band": bool(np.array_equal(icbc[~band], ic[~band])),
        "icbc_equals_obs_on_edge_ring": bool(np.array_equal(icbc[edge], obs[edge])),
        "icbc_finite": bool(np.all(np.isfinite(icbc))),
        "perimeter_obs_minus_ic_m": {"min": float(per.min()), "max": float(per.max()), "mean": float(per.mean())},
        "perimeter_min_obs_m": float(obs[edge].min()), "perimeter_min_ic_m": float(ic[edge].min()),
        "band_icbc_minus_ic_m": {"min": float((icbc - ic)[band].min()), "max": float((icbc - ic)[band].max()),
                                 "mean": float((icbc - ic)[band].mean())},
        "basin_cells_below_min_perimeter_init_frac": {
            "IC": float(np.mean(obs[mb] < ic[edge].min())), "IC_BC": float(np.mean(obs[mb] < icbc[edge].min()))},
    }
    out["pass"] = bool(out["band_cells_in_M_BASIN"] == 0 and out["min_band_to_basin_distance_m"] >= 475.0
                       and out["icbc_equals_ic_on_M_BASIN"] and out["icbc_equals_ic_off_band"]
                       and out["icbc_equals_obs_on_edge_ring"] and out["changed_equals_npz_mask"]
                       and out["changed_subset_of_band"] and out["icbc_finite"])
    return out



# ----------------------------------------------------------------------------------------
# Guards for execute
# ----------------------------------------------------------------------------------------
HEX64 = re.compile(r"^[0-9a-f]{64}$")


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
        raise GuardError("review must contain exactly one standalone line '%s' (found %d)" % (CLEAR_VERDICT_LINE, n_clear))
    others = [ln for ln in verdict_lines if ln != CLEAR_VERDICT_LINE]
    if others or len(verdict_lines) != 1:
        raise GuardError("review contains conflicting VERDICT line(s): %s" % others[:3])
    return True



def check_manifest(pkg_dir, repo_root, manifest_sha):
    if not manifest_sha or not HEX64.match(manifest_sha):
        raise GuardError("--require-manifest-sha256 missing or not 64 lowercase hex")
    p = Path(pkg_dir) / MANIFEST_NAME
    if not p.is_file():
        raise GuardError("manifest missing")
    if sha256_file(p) != manifest_sha:
        raise GuardError("manifest sha256 mismatch")
    man = strict_json_load(p)
    names = [e["name"] for e in man["package_files"]]
    if sorted(names) != sorted(PACKAGE_FILES):
        raise GuardError("manifest package file list mismatch")
    for e in man["package_files"]:
        fp = Path(pkg_dir) / e["name"]
        if not fp.is_file() or sha256_file(fp) != e["sha256"] or fp.stat().st_size != e["bytes"]:
            raise GuardError("package file changed since manifest: %s" % e["name"])
    for table, key in ((PINS, "pinned_inputs"), (AB_PINS, "att108ab_pins"),
                       (CD_PINS, "att108cd_pins"), (EF_PINS, "att108ef_pins"),
                       (GH_PINS, "att108gh_pins"), (IJ_PINS, "att108ij_pins"),
                       (KL_PINS, "att108kl_pins"), (MN_PINS, "att108mn_pins"),
                       (CP109A_PINS, "cp109a_pins"), (CP109B_R1_PINS, "cp109b_r1_pins"),
                       (CP109BC_PINS, "cp109bc_pins")):
        if sorted(man[key].keys()) != sorted(table.keys()):
            raise GuardError("manifest %s key set mismatch" % key)
        for name, pin in table.items():
            if man[key][name]["sha256"] != pin["sha256"] or man[key][name]["path"] != pin["path"]:
                raise GuardError("manifest pin mismatch: %s" % name)
    verify_pins(repo_root)
    verify_ab_pins(repo_root)
    verify_cd_pins(repo_root)
    verify_ef_pins(repo_root)
    verify_gh_pins(repo_root)
    verify_ij_pins(repo_root)
    verify_kl_pins(repo_root)
    verify_mn_pins(repo_root)
    verify_cp109a_pins(repo_root)
    verify_cp109b_r1_pins(repo_root)
    verify_cp109bc_pins(repo_root)
    return man


def preflight_execute(pkg_dir, repo_root, review_sha, manifest_sha):
    pkg_dir = Path(pkg_dir)
    if (pkg_dir / "results").exists():
        raise GuardError("results/ already exists; refusing (0 retries)")
    check_review(pkg_dir, review_sha)
    man = check_manifest(pkg_dir, repo_root, manifest_sha)
    spec = strict_json_load(pkg_dir / SPEC_NAME)
    if spec.get("frozen_design") != json.loads(json.dumps(FROZEN)):
        raise GuardError("SPEC frozen_design differs from runner FROZEN constants")
    for k_s, tbl in (
        ("pinned_inputs", PINS), ("att108ab_pins", AB_PINS), ("att108cd_pins", CD_PINS),
        ("att108ef_pins", EF_PINS), ("att108gh_pins", GH_PINS), ("att108ij_pins", IJ_PINS),
        ("att108kl_pins", KL_PINS), ("att108mn_pins", MN_PINS), ("cp109a_pins", CP109A_PINS),
        ("cp109b_r1_pins", CP109B_R1_PINS), ("cp109bc_pins", CP109BC_PINS),
    ):
        if spec.get(k_s) != json.loads(json.dumps(tbl)):
            raise GuardError("SPEC %s differs from runner pins" % k_s)
    sp = spec_parity_with_predecessors(repo_root)
    if not sp["pass"]:
        raise GuardError("config/spec parity with predecessors failed: %s" % sp)
    cp = code_parity(repo_root)
    if not cp["pass"]:
        raise GuardError("code parity with predecessors failed: %s" % cp)
    cpp_path = Path(repo_root) / PINS["e0_source_cpp"]["path"]
    if (not abi_check(repo_root)["pass"]
            or not verify_cpp_uplift_equations(cpp_path)["pass"]
            or not verify_cpp_omega_crit_equations(cpp_path)["pass"]
            or not verify_cpp_dhill_equations(repo_root)["pass"]):
        raise GuardError("ABI or C++ uniform_U/omega_crit/D_hill source-parse check failed")
    for t in TRIALS:
        issues = validate_cfg_against_cpp(trial_cfg_values(t["K_r"]))
        if issues:
            raise GuardError("cfg validation failed: %s" % issues)
    if sum(t["solver_calls"] for t in TRIALS) > FROZEN["caps"]["max_solver_calls"]:
        raise GuardError("planned solver calls exceed cap")
    return man

_UUID_RE = re.compile(rb"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_EMAIL_RE = re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def privacy_tokens():
    toks = [b"/" + b"Users" + b"/"]  # split literal so this file does not match itself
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
# Plotting (execute only; MPLCONFIGDIR redirected to a temp dir; 3.5 MiB per-PNG cap)
# ----------------------------------------------------------------------------------------


def _mpl():
    if "MPLCONFIGDIR" not in os.environ:
        os.environ["MPLCONFIGDIR"] = tempfile.mkdtemp(prefix="cp109d_mpl_")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def hillshade(z, dx=DX, az_deg=315.0, alt_deg=45.0):
    gy, gx = np.gradient(z, dx)  # gy: d/dNorth (origin lower), gx: d/dEast
    az, alt = math.radians(az_deg), math.radians(alt_deg)
    lx, ly, lz = math.sin(az) * math.cos(alt), math.cos(az) * math.cos(alt), math.sin(alt)
    nrm = np.sqrt(gx * gx + gy * gy + 1.0)
    return np.clip((-gx * lx - gy * ly + lz) / nrm, 0.0, 1.0)



def render_trial_png(path, obs, z, arrs, metrics, sim_topo, title, footer_extra="", unbiased=None):
    """Measured vs simulated, identical extent and colour scale; dedicated horizontal legend
    strip below both map panels (zero map overlap) and clean 9-line monospace footer including
    unbiased M_CAL RMSE and paired deltas vs ATT-109-C (J_k) and ATT-108-F (E_k)."""
    plt = _mpl()
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    b = FROZEN["site"]["grid"]["roi_utm_bounds_EminEmaxNminNmax"]
    ext = [b[0] / 1000.0, b[1] / 1000.0, b[2] / 1000.0, b[3] / 1000.0]
    mb = arrs["M_BASIN"]
    vmin, vmax = float(obs[mb].min()), float(obs[mb].max())
    xs = (b[0] + (np.arange(NX) + 0.5) * DX) / 1000.0
    ys = (b[2] + (np.arange(NY) + 0.5) * DX) / 1000.0
    thr = FROZEN["metrics"]["main_channel_area_km2"] * 1e6
    och = arrs["OBS_MAIN_CH"]
    sch = sim_topo["A_m2"] >= thr
    cls = np.zeros(obs.shape)
    cls[och & ~sch] = 1
    cls[sch & ~och] = 2
    cls[sch & och] = 3
    chmap = np.ma.masked_where(cls == 0, cls)
    ccols = ["#00e5ff", "#ff2d2d", "#ffd400"]
    bw = BAND_W * DX / 1000.0
    oe = (b[0] + (OUTLET_RC[1] + 0.5) * DX) / 1000.0
    on = (b[2] + (OUTLET_RC[0] + 0.5) * DX) / 1000.0

    def _draw(dpi):
        fig, axs = plt.subplots(1, 2, figsize=(15.4, 9.4))
        for ax, surf, lab in ((axs[0], obs, "Measured (USGS 3DEP 1 m -> 25 m)"), (axs[1], z, "Simulated: " + title)):
            im = ax.imshow(surf, origin="lower", extent=ext, cmap="terrain", vmin=vmin, vmax=vmax)
            ax.imshow(hillshade(surf), origin="lower", extent=ext, cmap="gray", alpha=0.35)
            ax.contour(xs, ys, mb.astype(float), levels=[0.5], colors="k", linewidths=1.0)
            ax.contour(xs, ys, arrs["M_HOLD"].astype(float), levels=[0.5], colors="m", linewidths=1.0)
            ax.plot([ext[0] + bw, ext[1] - bw, ext[1] - bw, ext[0] + bw, ext[0] + bw],
                    [ext[2] + bw, ext[2] + bw, ext[3] - bw, ext[3] - bw, ext[2] + bw], ls=":", color="0.25", lw=0.9)
            ax.plot([oe], [on], marker="v", ms=7, color="white", mec="k", ls="none")
            ax.set_xlim(ext[0], ext[1])
            ax.set_ylim(ext[2], ext[3])
            ax.set_title(lab, fontsize=9.6)
            ax.set_xlabel("UTM 10N E (km)")
            ax.set_ylabel("UTM 10N N (km)")
        axs[1].imshow(chmap, origin="lower", extent=ext, cmap=ListedColormap(ccols), vmin=0.5, vmax=3.5,
                      alpha=0.95, interpolation="nearest")
        handles = [Patch(color=ccols[0], label="observed main channel only (A >= 0.25 km2)"),
                   Patch(color=ccols[1], label="simulated main channel only (A >= 0.25 km2)"),
                   Patch(color=ccols[2], label="both main channels (same cell)"),
                   Line2D([0], [0], color="k", lw=1.0, label="basin (M_BASIN)"),
                   Line2D([0], [0], color="m", lw=1.0, label="holdout (M_HOLD)"),
                   Line2D([0], [0], color="0.25", lw=0.9, ls=":", label="inner edge of 200 m band"),
                   Line2D([0], [0], marker="v", color="white", mec="k", ls="none", label="gage outlet (220, 45)")]
        fig.subplots_adjust(left=0.055, right=0.875, top=0.905, bottom=0.390, wspace=0.18)
        fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.465, 0.236),
                   ncol=4, fontsize=7.2, framealpha=0.92, columnspacing=1.15)
        cax = fig.add_axes([0.892, 0.390, 0.015, 0.515])
        fig.colorbar(im, cax=cax, label="elevation (m NAVD88); both panels, scale = obs basin range")
        lines = []
        for mname in ("M_CAL", "M_HOLD", "M_BASIN"):
            mm = metrics[mname]
            r = mm["dd_ratio"]
            r_str = ("%.3f" % r) if r is not None else "n/a"
            if unbiased is not None and mname in unbiased:
                uu = unbiased[mname]
                if mname == "M_CAL":
                    lines.append("%-7s: RMSE %.2f m  unbRMSE %.2f m (bias^2 %.1f%%, r=%.4f)  bias %+.2f m  F1 %.3f  Dd ratio %s" % (
                        mname, mm["rmse_m"], uu["unbiased_rmse_m"], 100.0 * uu["bias_sq_frac_mse"],
                        uu["pearson_r"] if uu["pearson_r"] is not None else 0.0,
                        mm["bias_m"], mm["f1"], r_str))
                else:
                    lines.append("%-7s: RMSE %.2f m  unbRMSE %.2f m  bias %+.2f m  F1 %.3f  Dd ratio %s" % (
                        mname, mm["rmse_m"], uu["unbiased_rmse_m"], mm["bias_m"], mm["f1"], r_str))
            else:
                lines.append("%-7s: RMSE %.2f m  bias %+.2f m  F1 %.3f  Dd ratio %s" % (
                    mname, mm["rmse_m"], mm["bias_m"], mm["f1"], r_str))
        fig.text(0.014, 0.012, "\n".join(lines) + ("\n" + footer_extra if footer_extra else ""),
                 fontsize=6.9, family="monospace", va="bottom", linespacing=1.28)
        fig.suptitle(FROZEN["banner"], fontsize=7.5, fontweight="bold", y=0.974)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi)
        plt.close(fig)
        return buf.getvalue()

    data = _draw(100)
    if len(data) > FROZEN["caps"]["png_bytes_each"]:
        data = _draw(72)
    if len(data) > FROZEN["caps"]["png_bytes_each"]:
        return None
    _write_bytes(path, data)
    return len(data)


def _parse_bench_rows(csv_path):
    with open(csv_path, "r", newline="") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        d = {"trial_index": int(r["trial_index"]), "attempt": r["attempt"], "boundary": r["boundary"],
             "routing": r["routing"], "A_crit_m2": r["A_crit_m2"], "D_hill_m2_yr": r["D_hill_m2_yr"],
             "trial_id": r["trial_id"], "kind": r["kind"]}
        for c in TREND_COLS[4:17]:
            d[c] = _csv_float(r[c])
        out.append(d)
    return out


def render_benchmark_trend_png(path, rows, density_by_idx, sel_e, sel_c109, sel_n, sel_l, sel_j, sel_h, sel_f, sel_d, sel_b):
    """4-panel fixed-site benchmark trend across trials 1-37 (9 attempt bands: ATT-108-B/D/F/H/J/L/N + ATT-109-C + ATT-109-E):
      Panel 1: Elevation RMSE (m) (M_CAL & M_HOLD + B0 ref dotted)
      Panel 2: Main-Channel F1 (50 m) (M_CAL & M_HOLD + B0 ref dotted)
      Panel 3: Holdout Precision (50 m) & Equal-Count Rank-Matched F1 (50 m) (+ B0 ref dotted)
      Panel 4: Drainage Density Ratio Dd_sim / Dd_obs (M_CAL & M_HOLD + B0 ref dotted + Dd = 1.0 ref)
    Shared legend cleanly above Panel 1; 9 shaded attempt bands; hollow black rings mark all 8
    prior recorded selections (4 C3, 8 D3, 12 E3, 17 F4, 20 G3, 24 H3, 28 I3, 33 J4); gold stars
    mark ATT-109-E selection."""
    plt = _mpl()
    from matplotlib.lines import Line2D
    rows = sorted(rows, key=lambda r: r["trial_index"])
    base = [r for r in rows if r["kind"] == "baseline"]
    fig, axs = plt.subplots(4, 1, figsize=(19.4, 17.4), sharex=True)
    style = {
        PRIOR_B_ATTEMPT: {"cal": ("tab:blue", "o", "-"), "hold": ("tab:red", "o", "-")},
        PRIOR_D_ATTEMPT: {"cal": ("tab:green", "s", "--"), "hold": ("tab:purple", "s", "--")},
        PRIOR_F_ATTEMPT: {"cal": ("darkorange", "^", "-."), "hold": ("teal", "^", "-.")},
        PRIOR_H_ATTEMPT: {"cal": ("#163a70", "D", ":"), "hold": ("#d81b60", "D", ":")},
        PRIOR_J_ATTEMPT: {"cal": ("#0b6623", "P", "-"), "hold": ("#7b1fa2", "P", "-")},
        PRIOR_L_ATTEMPT: {"cal": ("#5d4037", "X", "-"), "hold": ("#0288d1", "X", "-")},
        PRIOR_N_ATTEMPT: {"cal": ("#4a148c", "v", "-"), "hold": ("#e65100", "v", "-")},
        PRIOR_C109_ATTEMPT: {"cal": ("#006064", "h", "-"), "hold": ("#c62828", "h", "-")},
        EXEC_ATTEMPT: {"cal": ("#0033cc", "p", "-"), "hold": ("#9c006b", "p", "-")},
    }
    att_markers = {
        PRIOR_B_ATTEMPT: "o",
        PRIOR_D_ATTEMPT: "s",
        PRIOR_F_ATTEMPT: "^",
        PRIOR_H_ATTEMPT: "D",
        PRIOR_J_ATTEMPT: "P",
        PRIOR_L_ATTEMPT: "X",
        PRIOR_N_ATTEMPT: "v",
        PRIOR_C109_ATTEMPT: "h",
        EXEC_ATTEMPT: "p",
    }
    prior_sels = set(x for x in (sel_b, sel_d, sel_f, sel_h, sel_j, sel_l, sel_n, sel_c109) if x is not None)
    all_atts = (PRIOR_B_ATTEMPT, PRIOR_D_ATTEMPT, PRIOR_F_ATTEMPT, PRIOR_H_ATTEMPT,
                PRIOR_J_ATTEMPT, PRIOR_L_ATTEMPT, PRIOR_N_ATTEMPT, PRIOR_C109_ATTEMPT, EXEC_ATTEMPT)

    def _decorate_bg(ax):
        ax.axvspan(5.5, 9.5, color="#eef0f3", zorder=0)
        ax.axvspan(9.5, 13.5, color="#fdf3e7", zorder=0)
        ax.axvspan(13.5, 17.5, color="#edf4fb", zorder=0)
        ax.axvspan(17.5, 21.5, color="#edf7f0", zorder=0)
        ax.axvspan(21.5, 25.5, color="#fff8e1", zorder=0)
        ax.axvspan(25.5, 29.5, color="#f3e8ff", zorder=0)
        ax.axvspan(29.5, 33.5, color="#e0f7fa", zorder=0)
        ax.axvspan(33.5, 37.5, color="#fce4ec", zorder=0)
        for xv in (5.5, 9.5, 13.5, 17.5, 21.5, 25.5, 29.5, 33.5):
            ax.axvline(xv, color="0.45", lw=0.8, ls=":")
        ax.grid(axis="y", color="0.85", lw=0.5, zorder=0)

    def _pad_ylim(ax):
        ymin, ymax = ax.get_ylim()
        span = (ymax - ymin) if ymax > ymin else 0.1
        ax.set_ylim(ymin - 0.05 * span, ymax + 0.09 * span)

    for ax, key, lab in (
        (axs[0], "rmse", "elevation RMSE (m)"),
        (axs[1], "f1", "main-channel F1 (50 m)"),
        (axs[3], "dd_ratio", "Dd ratio sim/obs"),
    ):
        _decorate_bg(ax)
        for side in ("cal", "hold"):
            col_b = style[PRIOR_B_ATTEMPT][side][0]
            if base and base[0].get(key + "_" + side) is not None:
                ax.axhline(base[0][key + "_" + side], color=col_b, ls=(0, (3, 3)), lw=0.9, zorder=1)
            for att in all_atts:
                col, mk, ls = style[att][side]
                if att == PRIOR_B_ATTEMPT:
                    sel = [r for r in rows if r["attempt"] == att and r.get(key + "_" + side) is not None]
                else:
                    sel = [r for r in rows if r["attempt"] == att and r["kind"] == "candidate"
                           and r.get(key + "_" + side) is not None]
                if sel:
                    lw = 2.1 if att == EXEC_ATTEMPT else 1.3
                    ax.plot([r["trial_index"] for r in sel], [r[key + "_" + side] for r in sel],
                            marker=mk, ms=4.8, ls=ls, lw=lw, color=col, zorder=3)
            for r in rows:
                v = r.get(key + "_" + side)
                if v is None:
                    continue
                if sel_e is not None and r["trial_index"] == sel_e:
                    ax.plot([r["trial_index"]], [v], marker="*", ms=15, color="gold", mec="k",
                            mew=1.0, ls="none", zorder=6)
                if r["trial_index"] in prior_sels:
                    ax.plot([r["trial_index"]], [v], marker="o", ms=13.0, mfc="none", mec="k",
                            mew=1.45, ls="none", zorder=5)
        if key == "dd_ratio":
            ax.axhline(1.0, color="gray", lw=0.8, zorder=1)
        ax.set_ylabel(lab, fontsize=8.8)
        _pad_ylim(ax)

    ax3 = axs[2]
    _decorate_bg(ax3)
    p3_prec_col = "#00695c"
    p3_rm_col = "#bf360c"
    if 1 in density_by_idx:
        if density_by_idx[1].get("precision_50m") is not None:
            ax3.axhline(density_by_idx[1]["precision_50m"], color=p3_prec_col, ls=(0, (3, 3)), lw=0.9, zorder=1)
        if density_by_idx[1].get("rank_matched_f1_50m") is not None:
            ax3.axhline(density_by_idx[1]["rank_matched_f1_50m"], color=p3_rm_col, ls=(0, (3, 3)), lw=0.9, zorder=1)
    for att in all_atts:
        mk = att_markers[att]
        if att == PRIOR_B_ATTEMPT:
            sel = [r for r in rows if r["attempt"] == att and r["trial_index"] in density_by_idx]
        else:
            sel = [r for r in rows if r["attempt"] == att and r["kind"] == "candidate"
                   and r["trial_index"] in density_by_idx]
        if sel:
            xs_a = [r["trial_index"] for r in sel]
            lw = 2.1 if att == EXEC_ATTEMPT else 1.3
            yp = [density_by_idx[idx]["precision_50m"] for idx in xs_a]
            yr = [density_by_idx[idx]["rank_matched_f1_50m"] for idx in xs_a]
            ax3.plot(xs_a, yp, marker=mk, ms=4.8, ls="-", lw=lw, color=p3_prec_col, zorder=3)
            ax3.plot(xs_a, yr, marker=mk, ms=4.8, ls="--", lw=lw, color=p3_rm_col, zorder=3)
    for r in rows:
        idx = r["trial_index"]
        if idx not in density_by_idx:
            continue
        for k_m in ("precision_50m", "rank_matched_f1_50m"):
            v = density_by_idx[idx].get(k_m)
            if v is None:
                continue
            if sel_e is not None and idx == sel_e:
                ax3.plot([idx], [v], marker="*", ms=15, color="gold", mec="k", mew=1.0, ls="none", zorder=6)
            if idx in prior_sels:
                ax3.plot([idx], [v], marker="o", ms=13.0, mfc="none", mec="k", mew=1.45, ls="none", zorder=5)
    ax3.set_ylabel("M_HOLD P50 & rank-F1 (50 m)", fontsize=8.6)
    _pad_ylim(ax3)

    # 9 cleanly separated attempt band headers above Panel 1 (zero overlap with shared top legend)
    for xc, lab, col, fw in (
        (3.0, "108-B (D8/IC)", "0.25", "normal"),
        (7.5, "108-D (D8/BC)", "0.25", "normal"),
        (11.5, "108-F (IMFD/BC)", "#8a4b00", "normal"),
        (15.5, "108-H (Acrit=5e4)", "#163a70", "normal"),
        (19.5, "108-J (D=.025)", "#0b6623", "normal"),
        (23.5, "108-L (D=.0125)", "#5d4037", "normal"),
        (27.5, "108-N (Hybrid)", "#4a148c", "normal"),
        (31.5, "109-C (w=30,U=.15)", "#006064", "normal"),
        (35.5, "109-E (U=.30,w=30)", "#0033cc", "bold"),
    ):
        axs[0].text(xc, 1.028, lab, transform=axs[0].get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=6.9, color=col, fontweight=fw)

    legend_handles = [
        Line2D([0], [0], color="tab:blue", marker="o", ms=4.4, ls="-", label="108-B CAL (D8/IC)"),
        Line2D([0], [0], color="tab:red", marker="o", ms=4.4, ls="-", label="108-B HOLD (D8/IC)"),
        Line2D([0], [0], color="tab:green", marker="s", ms=4.4, ls="--", label="108-D CAL (D8/BC)"),
        Line2D([0], [0], color="tab:purple", marker="s", ms=4.4, ls="--", label="108-D HOLD (D8/BC)"),
        Line2D([0], [0], color="darkorange", marker="^", ms=4.4, ls="-.", label="108-F CAL (IMFD/BC)"),
        Line2D([0], [0], color="teal", marker="^", ms=4.4, ls="-.", label="108-F HOLD (IMFD/BC)"),
        Line2D([0], [0], color="#163a70", marker="D", ms=4.4, ls=":", label="108-H CAL (Acrit=5e4)"),
        Line2D([0], [0], color="#d81b60", marker="D", ms=4.4, ls=":", label="108-H HOLD (Acrit=5e4)"),
        Line2D([0], [0], color="#0b6623", marker="P", ms=4.6, ls="-", label="108-J CAL (D=0.025)"),
        Line2D([0], [0], color="#7b1fa2", marker="P", ms=4.6, ls="-", label="108-J HOLD (D=0.025)"),
        Line2D([0], [0], color="#5d4037", marker="X", ms=4.6, ls="-", label="108-L CAL (D=0.0125)"),
        Line2D([0], [0], color="#0288d1", marker="X", ms=4.6, ls="-", label="108-L HOLD (D=0.0125)"),
        Line2D([0], [0], color="#4a148c", marker="v", ms=4.6, ls="-", label="108-N CAL (Hybrid)"),
        Line2D([0], [0], color="#e65100", marker="v", ms=4.6, ls="-", label="108-N HOLD (Hybrid)"),
        Line2D([0], [0], color="#006064", marker="h", ms=4.8, ls="-", label="109-C CAL (w=30,U=.15)"),
        Line2D([0], [0], color="#c62828", marker="h", ms=4.8, ls="-", label="109-C HOLD (w=30,U=.15)"),
        Line2D([0], [0], color="#0033cc", marker="p", ms=5.2, ls="-", lw=2.1, label="109-E CAL (U=.30,w=30)"),
        Line2D([0], [0], color="#9c006b", marker="p", ms=5.2, ls="-", lw=2.1, label="109-E HOLD (U=.30,w=30)"),
        Line2D([0], [0], color=p3_prec_col, ls="-", lw=1.5, label="Panel 3: HOLD P50"),
        Line2D([0], [0], color=p3_rm_col, ls="--", lw=1.5, label="Panel 3: HOLD rmF1_50"),
        Line2D([0], [0], color="0.35", ls=(0, (3, 3)), lw=1.0, label="B0 ref (dotted)"),
        Line2D([0], [0], color="gray", lw=0.9, label="Dd = 1.0 ref (Panel 4)"),
        Line2D([0], [0], marker="*", ms=8.4, color="gold", mec="k", ls="none", label="ATT-109-E sel (M_CAL RMSE)"),
        Line2D([0], [0], marker="o", ms=7.2, mfc="none", mec="k", mew=1.35, ls="none",
               label="prior sels (4,8,12,17,20,24,28,33)"),
    ]
    ticks = list(range(1, 38))
    labs = {r["trial_index"]: "%d %s" % (r["trial_index"], r["trial_id"]) for r in rows}
    for t in TRIALS:
        labs.setdefault(t["index"], "%d %s (failed)" % (t["index"], t["id"]))
    axs[-1].set_xticks(ticks)
    axs[-1].set_xticklabels([labs.get(t, str(t)) for t in ticks], rotation=48, fontsize=5.8, ha="right")
    axs[-1].set_xlim(0.5, 37.5)
    axs[-1].set_xlabel(
        "trial index | 1-5 B | 6-9 D | 10-13 F (IMFD) | 14-17 H (Acrit) | 18-21 J (D=.025) | 22-25 L (D=.0125) | 26-29 N (Hybrid) | 30-33 109-C (w=30,U=.15) | 34-37 109-E (U=.30,w=30,D=.025)",
        fontsize=7.2)
    fig.suptitle("CP108/CP109 Elder Creek fixed-site benchmark trend (comparable trials 1-37)\n" + FROZEN["banner"],
                 fontsize=7.7, fontweight="bold", y=0.988)
    fig.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(0.52, 0.946),
               ncol=6, fontsize=6.4, framealpha=0.95, columnspacing=0.95, labelspacing=0.62)
    fig.subplots_adjust(bottom=0.170, top=0.822, left=0.052, right=0.992, hspace=0.15)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100)
    plt.close(fig)
    data = buf.getvalue()
    if len(data) > FROZEN["caps"]["png_bytes_each"]:
        return None
    _write_bytes(path, data)
    return len(data)

# ----------------------------------------------------------------------------------------
# Execute & H_UPLIFT_OMEGA_DHILL evaluation (7 sub-clauses + 7-branch MECE fallback tree)
# ----------------------------------------------------------------------------------------


def _write_bytes(path, data):
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)


def _append_csv(path, cols, row):
    new = not Path(path).exists()
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if new:
            w.writeheader()
        w.writerow({c: ("" if row.get(c) is None else row.get(c)) for c in cols})
    os.chmod(path, 0o644)


def _write_csv_header(path, cols):
    with open(path, "w", newline="") as f:
        csv.writer(f).writerow(cols)
    os.chmod(path, 0o644)


def seed_benchmark_trend(path, seed_rows):
    """Seed rows 1-33 verbatim from the frozen ATT-109-C benchmark trend CSV (unchanged 25-column schema)."""
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(BENCH_COLS)
        for r in seed_rows:
            w.writerow([r[c] for c in BENCH_COLS])
    os.chmod(path, 0o644)


def _trend_row(t, metrics, rc, ok, wall):
    c, h, b = metrics["M_CAL"], metrics["M_HOLD"], metrics["M_BASIN"]
    return {"trial_index": t["index"], "trial_id": t["id"], "kind": t["kind"], "K_r": t.get("K_r"),
            "rmse_cal": c["rmse_m"], "rmse_hold": h["rmse_m"], "rmse_basin": b["rmse_m"],
            "bias_cal": c["bias_m"], "bias_hold": h["bias_m"], "f1_cal": c["f1"], "f1_hold": h["f1"],
            "f1_basin": b["f1"], "dd_ratio_cal": c["dd_ratio"], "dd_ratio_hold": h["dd_ratio"],
            "dd_ratio_basin": b["dd_ratio"], "abs_ln_dd_cal": c["abs_ln_dd_ratio"],
            "abs_ln_dd_hold": h["abs_ln_dd_ratio"], "rc": rc, "diag_ok": ok, "call_wall_s": wall}


def _dir_bytes(d):
    return sum(p.stat().st_size for p in Path(d).iterdir() if p.is_file())


def select_candidate(rows):
    cands = [r for r in rows if r["kind"] == "candidate"]
    if not cands:
        return None
    best = sorted(cands, key=lambda r: (r["rmse_cal"], -r["f1_cal"], r["trial_index"]))[0]
    return best["trial_index"]


def _sub(a, b):
    return None if (a is None or b is None) else float(a) - float(b)


def _div(a, b):
    return None if (a is None or b is None or float(b) == 0.0) else float(a) / float(b)


def compare_block(m_new, sub_new, cd_new, x_new, s_new, fl_new, st_new,
                  m_ref, sub_ref, cd_ref, x_ref, s_ref, fl_ref, st_ref):
    out = {}
    for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
        out[mk] = {f: _sub(m_new[mk][f], m_ref[mk][f]) for f in ("rmse_m", "bias_m", "f1", "dd_ratio")}
        out[mk]["mc_resid_m"] = _sub(x_new["mc_resid_" + mk], x_ref["mc_resid_" + mk])
    out["holdout_subbasins"] = {
        sk: {f: _sub(sub_new[sk][f], sub_ref[sk][f]) for f in ("rmse_m", "bias_m", "f1", "dd_ratio")}
        for sk in ("M_HOLD_WEST", "M_HOLD_EAST")
    }
    out["channel_density"] = {
        mk: {
            f: _sub(cd_new[mk][f], cd_ref[mk][f])
            for f in ("precision_50m", "recall_50m", "f1_25m", "buf_cov_50m", "lift_50m",
                      "rank_matched_f1_50m", "rank_matched_f1_25m")
        }
        for mk in ("M_CAL", "M_HOLD", "M_BASIN", "M_HOLD_WEST", "M_HOLD_EAST")
    }
    out["outlet_resid_m"] = _sub(x_new["outlet_resid_m"], x_ref["outlet_resid_m"])
    out["striping"] = {
        "grid_orient_energy_ratio_delta": _sub(s_new["grid_orient_energy_ratio"], s_ref["grid_orient_energy_ratio"]),
        "grid_orient_energy_ratio_rel": _div(s_new["grid_orient_energy_ratio"], s_ref["grid_orient_energy_ratio"]),
        "dir_entropy_bits_delta": _sub(s_new["dir_entropy_bits"], s_ref["dir_entropy_bits"]),
        "straight_run_frac_delta": _sub(s_new["straight_run_frac"], s_ref["straight_run_frac"]),
        "parallel_lane_frac_delta": _sub(s_new["parallel_lane_frac"], s_ref["parallel_lane_frac"]),
    }
    out["fluting_4_8"] = {
        "P_off_4_8_delta": _sub(fl_new["P_off_4_8"], fl_ref["P_off_4_8"]),
        "P_off_4_8_rel": _div(fl_new["P_off_4_8"], fl_ref["P_off_4_8"]),
        "flute_ratio_4_8_delta": _sub(fl_new["flute_ratio_4_8"], fl_ref["flute_ratio_4_8"]),
        "P_off_4_8_masked_basin_rel": _div(fl_new["P_off_4_8_masked_basin"], fl_ref["P_off_4_8_masked_basin"]),
    }
    out["steep_relief"] = {
        "max_slope_final_grid_delta": _sub(st_new["max_slope_final_grid"], st_ref["max_slope_final_grid"]),
        "basin_frac_slope_4nb_gt_Scrit_delta": _sub(
            st_new["basin_frac_slope_4nb_gt_Scrit"], st_ref["basin_frac_slope_4nb_gt_Scrit"]),
        "basin_frac_slope_cgrad_gt_Scrit_delta": _sub(
            st_new["basin_frac_slope_cgrad_gt_Scrit"], st_ref["basin_frac_slope_cgrad_gt_Scrit"]),
        "hillslope_acrit_bias_m_delta": _sub(st_new["hillslope_acrit_bias_m"], st_ref["hillslope_acrit_bias_m"]),
        "ridge_top20_bias_m_delta": _sub(st_new["ridge_top20_bias_m"], st_ref["ridge_top20_bias_m"]),
    }
    return out


def evaluate_hard_numerical_validity(rec):
    """Evaluate CP109 / ATT-109-B hard numerical validity on one trial (incorporating ADV-04):
      - comparable == True (rc == 0, finite eta, no timeout/child error)
      - diag.ok == 1
      - rel_closure_err <= 1e-11 (requires complete solid+pore budget)
      - total_diff_substeps < 288,000 (strict < per ADV-04; warning logged at >= 144,000)
      - edge_ring_equals_init == True
    """
    comp = bool(rec.get("comparable"))
    diag = rec.get("diag") if isinstance(rec.get("diag"), dict) else {}
    diag_ok = (diag.get("ok") == 1)
    cl = rec.get("solid_pore_closure") if isinstance(rec.get("solid_pore_closure"), dict) else {}
    rel_cl = finite_or_none(cl.get("rel_closure_err"))
    closure_ok = bool(cl.get("complete_diag_budget") and rel_cl is not None and rel_cl <= CLOSURE_REL_MAX)
    da = rec.get("diffusion_substeps_audit") if isinstance(rec.get("diffusion_substeps_audit"), dict) else {}
    substeps = da.get("total_diff_substeps")
    if substeps is None and diag.get("total_diff_substeps") is not None and not isinstance(diag.get("total_diff_substeps"), bool):
        substeps = int(diag.get("total_diff_substeps"))
    pcg_strict_ok = bool(substeps is not None and int(substeps) < PCG_ITER_CAP_300_12_80)
    pcg_warn = bool(substeps is not None and int(substeps) >= PCG_WARN_HALF_CAP)
    extra = rec.get("extra") if isinstance(rec.get("extra"), dict) else {}
    edge_ok = bool(extra.get("edge_ring_equals_init") is True)
    passed = bool(comp and diag_ok and closure_ok and pcg_strict_ok and edge_ok)
    reasons = []
    if not comp:
        reasons.append("not_comparable")
    if not diag_ok:
        reasons.append("diag_ok_ne_1")
    if comp and not closure_ok:
        reasons.append("rel_closure_err_gt_1e-11_or_incomplete")
    if comp and not pcg_strict_ok:
        reasons.append("total_diff_substeps_ge_288000_or_missing")
    if comp and not edge_ok:
        reasons.append("edge_ring_ne_init")
    return {
        "comparable": comp,
        "diag_ok_eq_1": diag_ok,
        "rel_closure_err": rel_cl,
        "rel_closure_le_1e11": closure_ok,
        "total_diff_substeps": substeps,
        "pcg_strict_lt_288000": pcg_strict_ok,
        "pcg_warning_ge_144000": pcg_warn,
        "edge_ring_equals_init": edge_ok,
        "pass": passed,
        "failure_reasons": reasons,
    }



def classify_fallback_branch(h_eval, trials_out):
    """100% MECE partition-exhaustive 7-branch fallback router for H_UPLIFT_OMEGA_DHILL."""
    tree = FROZEN["hypothesis_H_UPLIFT_OMEGA_DHILL"]["preregistered_mece_fallback_tree"]
    verdict = h_eval["verdict"]
    if verdict == "SUPPORTED":
        return {"branch": "SUPPORTED", "action": tree["SUPPORTED"]}
    if verdict == "NOT_TESTABLE":
        return {"branch": "NOT_TESTABLE", "action": tree["NOT_TESTABLE"]}
    if not h_eval["hard_numerical_validity_all_4_pass"]:
        return {"branch": "FALSIFIED_F_NUM", "action": tree["FALSIFIED_F_NUM"]}
    rec_by_idx = {r["index"]: r for r in trials_out}
    sel_idx = h_eval.get("selected_K_star_index")
    kstar = rec_by_idx.get(sel_idx) if sel_idx is not None else None
    bias_ks = finite_or_none(kstar["metrics"]["M_CAL"]["bias_m"]) if (kstar and kstar.get("metrics")) else None
    if bias_ks is not None and bias_ks >= ABS_BIAS_MAX_M:
        return {
            "branch": "FALSIFIED_F_POS_BIAS",
            "K_star_M_CAL_bias_m": bias_ks,
            "action": tree["FALSIFIED_F_POS_BIAS"],
        }
    if bias_ks is not None and bias_ks <= -ABS_BIAS_MAX_M:
        return {
            "branch": "FALSIFIED_F_NEG_BIAS",
            "K_star_M_CAL_bias_m": bias_ks,
            "action": tree["FALSIFIED_F_NEG_BIAS"],
        }
    cl = h_eval["clauses"]
    morph_keys = ("2a_flute_ratio_4_8_K_star", "2b_E_grid_iso_K_star",
                  "2c_steep_and_sediment_guard", "3a_Dd_ratio_basin_K_star",
                  "3b_cal_rank_matched_f1_K_star")
    failed_morph = [k for k in morph_keys if cl[k]["pass"] is not True]
    k4_rmse_failed = (cl["1b_bias_elimination_and_G4_rescue"]["K4_rmse_pass"] is False)
    if failed_morph or (cl["1a_beat_E3_cal_rmse"]["pass"] is True and k4_rmse_failed):
        return {
            "branch": "FALSIFIED_F_MORPH",
            "K_star_M_CAL_bias_m": bias_ks,
            "failed_morph_clauses": failed_morph,
            "K4_ridge_rescue_failed": k4_rmse_failed,
            "action": tree["FALSIFIED_F_MORPH"],
        }
    unb_cal = (kstar.get("unbiased_rmse", {}).get("M_CAL", {}).get("unbiased_rmse_m")
               if kstar else None)
    return {
        "branch": "FALSIFIED_F_UNBIASED_FLOOR",
        "K_star_M_CAL_bias_m": bias_ks,
        "K_star_M_CAL_rmse_m": cl["1a_beat_E3_cal_rmse"]["value"],
        "K_star_M_CAL_unbiased_rmse_m": unb_cal,
        "action": tree["FALSIFIED_F_UNBIASED_FLOOR"],
    }


def evaluate_h_uplift_omega_dhill(trials_out, d_ref, f_ref, j_ref):
    """Evaluate preregistered strictly non-holdout-leaking H_UPLIFT_OMEGA_DHILL hypothesis
    (CP109 / ATT-109-D/E): 4-trial hard numerical validity + all 7 sub-clauses + 7-branch MECE router."""
    rec_by_idx = {r["index"]: r for r in trials_out}
    hard_by_idx = {}
    completed_hard_fail = False
    valid_cand_rows = []
    for t in TRIALS:
        idx = t["index"]
        rec = rec_by_idx.get(idx)
        if rec is None:
            hard_by_idx[idx] = {
                "comparable": False, "diag_ok_eq_1": False, "rel_closure_err": None,
                "rel_closure_le_1e11": False, "total_diff_substeps": None,
                "pcg_strict_lt_288000": False, "pcg_warning_ge_144000": False,
                "edge_ring_equals_init": False, "pass": False, "failure_reasons": ["missing_trial"],
            }
            continue
        hv = evaluate_hard_numerical_validity(rec)
        hard_by_idx[idx] = hv
        if rec.get("comparable") and not hv["pass"]:
            completed_hard_fail = True
        if rec.get("comparable") and hv["pass"]:
            m = rec.get("metrics") or {}
            if "M_CAL" in m:
                valid_cand_rows.append({
                    "trial_index": idx,
                    "kind": "candidate",
                    "rmse_cal": float(m["M_CAL"]["rmse_m"]),
                    "f1_cal": float(m["M_CAL"]["f1"]),
                })
    all_4_hard_valid = all(hard_by_idx[t["index"]]["pass"] for t in TRIALS)
    sel_idx = select_candidate(valid_cand_rows)
    rec_ks = rec_by_idx.get(sel_idx) if sel_idx is not None else None
    rec_k4 = rec_by_idx.get(37)
    k4_comp = bool(rec_k4 is not None and rec_k4.get("comparable"))

    thr_1a = float(f_ref[1.0e-5]["metrics"]["M_CAL"]["rmse_m"])
    ref_g4_rmse = float(j_ref[3.0e-5]["metrics"]["M_CAL"]["rmse_m"])
    thr_1b_k4 = G4_RESCUE_FACTOR * ref_g4_rmse
    thr_3b = float(f_ref[1.0e-5]["channel_density"]["M_CAL"]["rank_matched_f1_50m"])
    thr_2c_maxH = F4_MAX_H_FINAL_REF_M

    c1a = c1b_abs_bias = c1b_k4_rmse = c1b = c2a = c2b = None
    c2c_ks_steep = c2c_k4_steep = c2c_ks_maxH = c2c = c3a = c3b = None
    ks_kr = rec_ks.get("K_r") if rec_ks is not None else None
    thr_2b = (STRIPE_FACTOR_VS_D * float(d_ref[ks_kr]["striping"]["grid_orient_energy_ratio"])) if (ks_kr in d_ref) else None

    if rec_ks is not None:
        m_ks = rec_ks.get("metrics") or {}
        fl_ks = rec_ks.get("fluting_4_8") or {}
        st_ks = rec_ks.get("striping") or {}
        sr_ks = rec_ks.get("steep_relief") or {}
        cd_ks = rec_ks.get("channel_density") or {}
        dg_ks = rec_ks.get("diag") if isinstance(rec_ks.get("diag"), dict) else {}
        rmse_ks = finite_or_none(m_ks.get("M_CAL", {}).get("rmse_m"))
        bias_ks = finite_or_none(m_ks.get("M_CAL", {}).get("bias_m"))
        abs_bias_ks = None if bias_ks is None else abs(bias_ks)
        flute_ks = finite_or_none(fl_ks.get("flute_ratio_4_8"))
        e_iso_ks = finite_or_none(st_ks.get("grid_orient_energy_ratio"))
        n4_ks = sr_ks.get("basin_count_slope_4nb_gt_Scrit")
        maxh_ks = finite_or_none(dg_ks.get("max_H_final"))
        dd_ks = finite_or_none(m_ks.get("M_BASIN", {}).get("dd_ratio"))
        rm_ks = finite_or_none(cd_ks.get("M_CAL", {}).get("rank_matched_f1_50m"))
        c1a = None if rmse_ks is None else bool(rmse_ks < thr_1a)
        c1b_abs_bias = None if abs_bias_ks is None else bool(abs_bias_ks < ABS_BIAS_MAX_M)
        c2a = None if flute_ks is None else bool(flute_ks <= FLUTE_RATIO_MAX)
        c2b = None if (e_iso_ks is None or thr_2b is None) else bool(e_iso_ks <= thr_2b)
        c2c_ks_steep = None if n4_ks is None else bool(int(n4_ks) <= STEEP_4NB_CELLS_MAX)
        c2c_ks_maxH = None if maxh_ks is None else bool(maxh_ks < thr_2c_maxH)
        c3a = None if dd_ks is None else bool(DD_BASIN_MIN <= dd_ks <= DD_BASIN_MAX)
        c3b = None if rm_ks is None else bool(rm_ks > thr_3b)
    else:
        rmse_ks = bias_ks = abs_bias_ks = flute_ks = e_iso_ks = n4_ks = maxh_ks = dd_ks = rm_ks = None

    if k4_comp:
        m_k4 = rec_k4.get("metrics") or {}
        sr_k4 = rec_k4.get("steep_relief") or {}
        rmse_k4 = finite_or_none(m_k4.get("M_CAL", {}).get("rmse_m"))
        n4_k4 = sr_k4.get("basin_count_slope_4nb_gt_Scrit")
        c1b_k4_rmse = None if rmse_k4 is None else bool(rmse_k4 <= thr_1b_k4)
        c2c_k4_steep = None if n4_k4 is None else bool(int(n4_k4) <= STEEP_4NB_CELLS_MAX)
    else:
        rmse_k4 = n4_k4 = None

    sub_1b = (c1b_abs_bias, c1b_k4_rmse)
    if any(x is False for x in sub_1b):
        c1b = False
    elif all(x is True for x in sub_1b):
        c1b = True
    else:
        c1b = None

    sub_2c = (c2c_ks_steep, c2c_k4_steep, c2c_ks_maxH)
    if any(x is False for x in sub_2c):
        c2c = False
    elif all(x is True for x in sub_2c):
        c2c = True
    else:
        c2c = None

    all_7 = (c1a, c1b, c2a, c2b, c2c, c3a, c3b)
    if completed_hard_fail:
        verdict = "FALSIFIED"
    elif c1b_k4_rmse is False or c2c_k4_steep is False:
        verdict = "FALSIFIED"
    elif (not k4_comp) or (rec_ks is None):
        verdict = "NOT_TESTABLE"
    elif not all_4_hard_valid:
        verdict = "FALSIFIED"
    elif any(c is False for c in all_7):
        verdict = "FALSIFIED"
    elif all(c is True for c in all_7):
        verdict = "SUPPORTED"
    else:
        verdict = "NOT_TESTABLE"

    out = {
        "verdict": verdict,
        "selected_K_star_index": sel_idx,
        "selected_K_star_id": (rec_ks["id"] if rec_ks is not None else None),
        "selected_K_star_K_r": ks_kr,
        "hard_numerical_validity_all_4_pass": all_4_hard_valid,
        "hard_numerical_validity_per_trial": {str(k): v for k, v in sorted(hard_by_idx.items())},
        "clauses": {
            "1a_beat_E3_cal_rmse": {
                "value": rmse_ks, "operator": "<", "threshold": thr_1a, "pass": c1a,
            },
            "1b_bias_elimination_and_G4_rescue": {
                "K_star_bias_m": bias_ks,
                "K_star_abs_bias_m": abs_bias_ks,
                "abs_bias_operator": "<",
                "abs_bias_threshold_m": ABS_BIAS_MAX_M,
                "K_star_abs_bias_pass": c1b_abs_bias,
                "K4_rmse_m": rmse_k4,
                "K4_rmse_operator": "<=",
                "K4_rmse_threshold_m": thr_1b_k4,
                "ref_G4_rmse": ref_g4_rmse,
                "K4_rmse_pass": c1b_k4_rmse,
                "pass": c1b,
            },
            "2a_flute_ratio_4_8_K_star": {
                "value": flute_ks, "operator": "<=", "threshold": FLUTE_RATIO_MAX, "pass": c2a,
                "companion_masked_basin": (rec_ks["fluting_4_8"].get("flute_ratio_4_8_masked_basin") if rec_ks else None),
            },
            "2b_E_grid_iso_K_star": {
                "value": e_iso_ks, "operator": "<=", "threshold": thr_2b, "pass": c2b,
            },
            "2c_steep_and_sediment_guard": {
                "K_star_4nb_gt_1p25_cells": n4_ks,
                "K_star_4nb_pass": c2c_ks_steep,
                "K4_4nb_gt_1p25_cells": n4_k4,
                "K4_4nb_pass": c2c_k4_steep,
                "max_4nb_cells": STEEP_4NB_CELLS_MAX,
                "K_star_cgrad_gt_1p25_cells_companion": (rec_ks["steep_relief"].get("basin_count_slope_cgrad_gt_Scrit") if rec_ks else None),
                "K4_cgrad_gt_1p25_cells_companion": (rec_k4["steep_relief"].get("basin_count_slope_cgrad_gt_Scrit") if k4_comp else None),
                "K_star_max_H_final_m": maxh_ks,
                "max_H_final_operator": "<",
                "max_H_final_threshold_m": thr_2c_maxH,
                "K_star_max_H_pass": c2c_ks_maxH,
                "pass": c2c,
            },
            "3a_Dd_ratio_basin_K_star": {
                "value": dd_ks, "min_floor": DD_BASIN_MIN, "max_ceiling": DD_BASIN_MAX, "pass": c3a,
            },
            "3b_cal_rank_matched_f1_K_star": {
                "value": rm_ks, "operator": ">", "threshold": thr_3b, "pass": c3b,
            },
        },
        "statement": FROZEN["hypothesis_H_UPLIFT_OMEGA_DHILL"]["statement"],
        "claim_boundary": FROZEN["hypothesis_H_UPLIFT_OMEGA_DHILL"]["claim_boundary"],
    }
    out["fallback_decision"] = classify_fallback_branch(out, trials_out)
    return out


def execute_trials(pkg_dir, repo_root, solver=None, budget=None):
    """Run the 4 ATT-109-E candidates (K1..K4). `solver(cfg_values, R0, H0, timeout_s)` defaults to the spawned child."""
    pkg_dir = Path(pkg_dir)
    res = pkg_dir / "results"
    if res.exists():
        raise GuardError("results/ already exists; refusing")
    t_start = time.perf_counter()
    ctx = prepare_context(pkg_dir, repo_root)  # all 174 pins & 33 historical trials verified before results/ exists
    arrs, masks, sub_masks, all_masks = ctx["arrs"], ctx["masks"], ctx["sub_masks"], ctx["all_masks"]
    obs_topo = ctx["obs_topo"]
    b_ref, d_ref, f_ref = ctx["b_ref"], ctx["d_ref"], ctx["f_ref"]
    h_ref, j_ref, l_ref, n_ref, c109_ref = ctx["h_ref"], ctx["j_ref"], ctx["l_ref"], ctx["n_ref"], ctx["c109_ref"]
    obs_p_off = ctx["obs_fluting"]["P_off_4_8"]
    obs_p_off_m = ctx["obs_fluting"]["P_off_4_8_masked_basin"]
    obs_spec28 = ctx["obs_spec28"]
    obs = arrs["obs"]
    r0 = np.ascontiguousarray(arrs["IC_BC"], dtype=np.float64)
    edge = edge_distance() == 0
    caps = FROZEN["caps"]
    if budget is None:
        budget = SolverBudget(caps["max_solver_calls"])
    if solver is None:
        def solver(cfgv, R0, H0, timeout_s):
            return run_solver_in_child(repo_root, cfgv, R0, H0, timeout_s)
    res.mkdir(mode=0o755)
    trend_csv = res / "cp108_elder_creek_benchmark_trend.csv"
    trend_png = res / "cp108_elder_creek_benchmark_trend.png"
    fail_csv = res / "cp109d_failures.csv"
    _write_csv_header(fail_csv, FAIL_COLS)
    seed_benchmark_trend(trend_csv, ctx["seed"])
    sel_b = FROZEN["predecessors"]["att108ab"]["selected_trial_index_as_recorded"]
    sel_d = FROZEN["predecessors"]["att108cd"]["selected_trial_index_as_recorded"]
    sel_f = FROZEN["predecessors"]["att108ef"]["selected_trial_index_as_recorded"]
    sel_h = FROZEN["predecessors"]["att108gh"]["selected_trial_index_as_recorded"]
    sel_j = FROZEN["predecessors"]["att108ij"]["selected_trial_index_as_recorded"]
    sel_l = FROZEN["predecessors"]["att108kl"]["selected_trial_index_as_recorded"]
    sel_n = FROZEN["predecessors"]["att108mn"]["selected_trial_index_as_recorded"]
    sel_c109 = FROZEN["predecessors"]["att109bc"]["selected_trial_index_as_recorded"]
    density_by_idx = dict(ctx["hist_density_by_idx"])
    valid_rows, trials_out = [], []
    stop_reason = None

    def _redraw(sel):
        try:
            return render_benchmark_trend_png(trend_png, _parse_bench_rows(trend_csv),
                                              density_by_idx, sel, sel_c109, sel_n, sel_l, sel_j, sel_h, sel_f, sel_d, sel_b)
        except Exception as exc:  # presentation only; never abort the run
            return "render error: %s" % type(exc).__name__

    _redraw(None)
    for t in TRIALS:
        rec = {"index": t["index"], "id": t["id"], "kind": t["kind"], "attempt": EXEC_ATTEMPT,
               "boundary": BOUNDARY_D, "routing": ROUTING_IMFD,
               "mfd_p": IMFD_MFD_P, "A_crit_m2": SOLVER_ACRIT_M2,
               "D_hill_m2_yr": DHILL_HIGH_M2_YR, "omega_crit": OMEGA_CRIT_VAL,
               "omega_w": OMEGA_W_VAL, "uniform_U_m_yr": UNIFORM_U_COAST_RANGE_M_YR,
               "K_r": t["K_r"],
               "paired_att109c_trial": t["paired_att109c_trial"],
               "paired_att108f_trial": t["paired_att108f_trial"],
               "paired_att108j_trial": t["paired_att108j_trial"],
               "paired_att108n_trial": t["paired_att108n_trial"],
               "paired_att108l_trial": t["paired_att108l_trial"],
               "paired_att108h_trial": t["paired_att108h_trial"],
               "paired_att108d_trial": t["paired_att108d_trial"],
               "paired_att108b_trial": t["paired_att108b_trial"]}

        def _fail(reason, **kw):
            rec.update({"comparable": False, "numerically_valid": False, "reason": reason})
            row = {"trial_index": t["index"], "attempt": EXEC_ATTEMPT, "trial_id": t["id"], "K_r": t["K_r"],
                   "reason": reason}
            row.update(kw)
            _append_csv(fail_csv, FAIL_COLS, row)
            trials_out.append(rec)

        if stop_reason is not None:
            _fail("not run: " + stop_reason)
            continue
        remaining = caps["total_wall_s"] - (time.perf_counter() - t_start)
        if remaining <= 1.0:
            stop_reason = "total wall cap reached"
            _fail("not run: " + stop_reason)
            continue
        cfgv = trial_cfg_values(t["K_r"])
        budget.consume()
        out = solver(cfgv, r0, np.zeros_like(r0), min(caps["per_call_wall_s"], remaining))
        rc = out.get("rc")
        diag = out.get("diag")
        ok = None if diag is None else diag.get("ok")
        wall = out.get("call_wall_s")
        eta = out.get("eta")
        reason = None
        if out.get("timeout"):
            reason = "cap abort: per-call/total wall cap"
        elif out.get("error"):
            reason = "child error: " + str(out["error"])[:300]
        elif rc != 0:
            reason = "nonzero rc %s" % rc
        elif ok != 1:
            reason = "diag.ok != 1"
        elif eta is None or eta.size != r0.size or not np.all(np.isfinite(eta)):
            reason = "nonfinite or missing terminal eta"
        rec.update({"rc": rc, "diag": diag, "call_wall_s": finite_or_none(wall),
                    "child_wall_s": finite_or_none(out.get("child_wall_s")),
                    "load_wall_s": finite_or_none(out.get("load_wall_s"))})
        if reason is not None:
            _fail(reason, rc=rc, diag_ok=ok, child_wall_s=out.get("child_wall_s"))
            if out.get("timeout"):
                stop_reason = "previous call hit wall cap"
            continue
        z = np.ascontiguousarray(eta.reshape(r0.shape), dtype=np.float64)
        sim_topo = d8_topology(z)
        m = compute_metrics(z, obs, obs_topo, masks, sim_topo=sim_topo)
        unb = compute_unbiased_rmse_diag(z, obs, all_masks)
        sub_m = compute_metrics(z, obs, obs_topo, sub_masks, sim_topo=sim_topo)
        cd = compute_channel_density_diag(sim_topo, obs_topo, all_masks)
        x = extra_diag(z, arrs)
        x["edge_ring_equals_init"] = bool(np.array_equal(z[edge], r0[edge]))
        st = striping_metrics(z, arrs["IC"], arrs["M_BASIN"], sim_topo=sim_topo)
        fl = compute_fluting_4_8(z, arrs["IC"], arrs["M_BASIN"], obs_p_off, obs_p_off_m)
        sp28 = compute_2_8c_spectrum(z, arrs["IC"], arrs["M_BASIN"], obs_spec28)
        sr = steep_slope_and_relief_diag(z, arrs, obs_topo, solver_diag=diag)
        diff_audit = diffusion_substeps_audit(diag)
        closure = compute_solid_pore_closure(z, r0, diag)
        ref_c109 = c109_ref[t["K_r"]]
        ref_f = f_ref[t["K_r"]]
        ref_j = j_ref[t["K_r"]]
        ref_n = n_ref[t["K_r"]]
        ref_l = l_ref[t["K_r"]]
        ref_h = h_ref[t["K_r"]]
        ref_d = d_ref[t["K_r"]]
        ref_b = b_ref[t["K_r"]]
        vs_c109 = compare_block(m, sub_m, cd, x, st, fl, sr,
                                ref_c109["metrics"], ref_c109["holdout_subbasins"], ref_c109["channel_density"],
                                ref_c109["extra"], ref_c109["striping"], ref_c109["fluting_4_8"], ref_c109["steep_relief"])
        vs_f = compare_block(m, sub_m, cd, x, st, fl, sr,
                             ref_f["metrics"], ref_f["holdout_subbasins"], ref_f["channel_density"],
                             ref_f["extra"], ref_f["striping"], ref_f["fluting_4_8"], ref_f["steep_relief"])
        vs_j = compare_block(m, sub_m, cd, x, st, fl, sr,
                             ref_j["metrics"], ref_j["holdout_subbasins"], ref_j["channel_density"],
                             ref_j["extra"], ref_j["striping"], ref_j["fluting_4_8"], ref_j["steep_relief"])
        vs_n = compare_block(m, sub_m, cd, x, st, fl, sr,
                             ref_n["metrics"], ref_n["holdout_subbasins"], ref_n["channel_density"],
                             ref_n["extra"], ref_n["striping"], ref_n["fluting_4_8"], ref_n["steep_relief"])
        vs_l = compare_block(m, sub_m, cd, x, st, fl, sr,
                             ref_l["metrics"], ref_l["holdout_subbasins"], ref_l["channel_density"],
                             ref_l["extra"], ref_l["striping"], ref_l["fluting_4_8"], ref_l["steep_relief"])
        vs_h = compare_block(m, sub_m, cd, x, st, fl, sr,
                             ref_h["metrics"], ref_h["holdout_subbasins"], ref_h["channel_density"],
                             ref_h["extra"], ref_h["striping"], ref_h["fluting_4_8"], ref_h["steep_relief"])
        vs_d = compare_block(m, sub_m, cd, x, st, fl, sr,
                             ref_d["metrics"], ref_d["holdout_subbasins"], ref_d["channel_density"],
                             ref_d["extra"], ref_d["striping"], ref_d["fluting_4_8"], ref_d["steep_relief"])
        vs_b = compare_block(m, sub_m, cd, x, st, fl, sr,
                             ref_b["metrics"], ref_b["holdout_subbasins"], ref_b["channel_density"],
                             ref_b["extra"], ref_b["striping"], ref_b["fluting_4_8"], ref_b["steep_relief"])
        vs_b0 = compare_block(m, sub_m, cd, x, st, fl, sr,
                              ctx["b0"], ctx["b0_sub"], ctx["b0_cd"], ctx["b0_extra"],
                              ctx["b0_striping"], ctx["b0_fluting"], ctx["b0_steep"])
        rec.update({
            "comparable": True, "metrics": m, "unbiased_rmse": unb, "holdout_subbasins": sub_m,
            "channel_density": cd, "extra": x,
            "striping": st, "fluting_4_8": fl, "spectrum_2_8c": sp28, "steep_relief": sr,
            "diffusion_substeps_audit": diff_audit, "solid_pore_closure": closure,
            "delta_vs_att109c_same_K": vs_c109, "delta_vs_att108f_same_K": vs_f,
            "delta_vs_att108j_same_K": vs_j, "delta_vs_att108n_same_K": vs_n,
            "delta_vs_att108l_same_K": vs_l, "delta_vs_att108h_same_K": vs_h,
            "delta_vs_att108d_same_K": vs_d, "delta_vs_att108b_same_K": vs_b, "delta_vs_B0": vs_b0,
        })
        hard_num = evaluate_hard_numerical_validity(rec)
        rec["hard_numerical_validity"] = hard_num
        rec["numerically_valid"] = hard_num["pass"]
        stem = "cp109d_trial%02d_%s" % (t["index"], t["id"])
        np.savez_compressed(res / (stem + "_terminal_eta.npz"), eta=z)
        os.chmod(res / (stem + "_terminal_eta.npz"), 0o644)
        e_val = st["grid_orient_energy_ratio"]
        e_ref_d = ref_d["striping"]["grid_orient_energy_ratio"]
        e_str = ("%.3f (%.2fx D%d)" % (e_val, e_val / e_ref_d, ref_d["index"] - 5)) if (e_val is not None and e_ref_d) else "n/a"
        fl_val = fl["flute_ratio_4_8"]
        fl_mval = fl["flute_ratio_4_8_masked_basin"]
        fl_str = ("%.3fx obs (masked %.3fx)" % (fl_val, fl_mval)) if (fl_val is not None and fl_mval is not None) else "n/a"
        mw, me = sub_m["M_HOLD_WEST"], sub_m["M_HOLD_EAST"]
        cd_c, cd_h, cd_w, cd_e = cd["M_CAL"], cd["M_HOLD"], cd["M_HOLD_WEST"], cd["M_HOLD_EAST"]
        lift_str = ("%.2fx" % cd_h["lift_50m"]) if cd_h["lift_50m"] is not None else "n/a"
        max_h_val = finite_or_none(diag.get("max_H_final")) if isinstance(diag, dict) else None
        max_h_str = ("%.2f m" % max_h_val) if max_h_val is not None else "n/a"
        footer = (
            "Holdout sub-basins: West F1 %.3f (RMSE %.2f m) | East F1 %.3f (RMSE %.2f m) | "
            "Steep: max_S %.3f | 4nb>1.25 %d (cgrad %d) | max_H %s\n"
            "Channel density: CAL P50 %.3f rmF1 %.3f | HOLD P50 %.3f R50 %.3f F25 %.3f rmF1 %.3f (W %.3f, E %.3f) | "
            "bufCov %.1f%% | lift %s\n"
            "Fluting/Striping (bbox/M_BASIN): flute_4_8 %s | E_grid_iso %s | dir_ent %.3f b | straight %.3f | par %.3f\n"
            "Delta vs ATT-109-C (J%d, single-factor U):     dRMSE cal %+.2f hold %+.2f m | dBias cal %+.2f m | dF1 cal %+.3f hold %+.3f | "
            "d rmF1 cal %+.3f | dDd bas %+.3f\n"
            "Delta vs ATT-108-F (E%d, best balanced base):  dRMSE cal %+.2f hold %+.2f m | dBias cal %+.2f m | dF1 cal %+.3f hold %+.3f | "
            "d rmF1 cal %+.3f | dDd bas %+.3f | dOut %+.2f m\n"
            "init=IC_BC (200 m band); U=0.30 mm/yr (U*T=45 m); routing=2 (IMFD p=2); A_crit=0; D_hill=0.025; omega_crit=30 (w=3); valid=%s; scoring=D8" % (
                mw["f1"], mw["rmse_m"], me["f1"], me["rmse_m"],
                sr["max_slope_final_grid"], sr["basin_count_slope_4nb_gt_Scrit"],
                sr["basin_count_slope_cgrad_gt_Scrit"], max_h_str,
                cd_c["precision_50m"], cd_c["rank_matched_f1_50m"],
                cd_h["precision_50m"], cd_h["recall_50m"], cd_h["f1_25m"],
                cd_h["rank_matched_f1_50m"], cd_w["rank_matched_f1_50m"], cd_e["rank_matched_f1_50m"],
                100.0 * cd_h["buf_cov_50m"], lift_str,
                fl_str, e_str, st["dir_entropy_bits"], st["straight_run_frac"], st["parallel_lane_frac"],
                ref_c109["index"] - 29, vs_c109["M_CAL"]["rmse_m"], vs_c109["M_HOLD"]["rmse_m"],
                vs_c109["M_CAL"]["bias_m"], vs_c109["M_CAL"]["f1"], vs_c109["M_HOLD"]["f1"],
                vs_c109["channel_density"]["M_CAL"]["rank_matched_f1_50m"], vs_c109["M_BASIN"]["dd_ratio"],
                ref_f["index"] - 9, vs_f["M_CAL"]["rmse_m"], vs_f["M_HOLD"]["rmse_m"],
                vs_f["M_CAL"]["bias_m"], vs_f["M_CAL"]["f1"], vs_f["M_HOLD"]["f1"],
                vs_f["channel_density"]["M_CAL"]["rank_matched_f1_50m"], vs_f["M_BASIN"]["dd_ratio"],
                vs_f["outlet_resid_m"],
                "PASS" if hard_num["pass"] else "FAIL"))
        try:
            png_b = render_trial_png(res / (stem + "_terminal.png"), obs, z, arrs, m, sim_topo,
                                     "%s trial %02d %s (K_r = %g)" % (EXEC_ATTEMPT, t["index"], t["id"], t["K_r"]),
                                     footer_extra=footer, unbiased=unb)
        except Exception as exc:  # presentation only
            png_b = "render error: %s" % type(exc).__name__
        rec["png_bytes"] = png_b
        if hard_num["pass"]:
            density_by_idx[t["index"]] = {
                "precision_50m": cd["M_HOLD"]["precision_50m"],
                "rank_matched_f1_50m": cd["M_HOLD"]["rank_matched_f1_50m"],
            }
            row = _trend_row(t, m, rc, ok, wall)
            row.update({"attempt": EXEC_ATTEMPT, "boundary": BOUNDARY_D, "routing": ROUTING_IMFD,
                        "A_crit_m2": ACRIT_ZERO_STR, "D_hill_m2_yr": DHILL_HIGH_STR})
            valid_rows.append(row)
            _append_csv(trend_csv, BENCH_COLS, row)
            _redraw(select_candidate(valid_rows))
        else:
            _append_csv(fail_csv, FAIL_COLS, {
                "trial_index": t["index"], "attempt": EXEC_ATTEMPT, "trial_id": t["id"], "K_r": t["K_r"],
                "reason": "hard numerical validity failed: " + ",".join(hard_num["failure_reasons"]),
                "rc": rc, "diag_ok": ok, "child_wall_s": out.get("child_wall_s"),
            })
        trials_out.append(rec)
        if _dir_bytes(res) > caps["results_storage_bytes"]:
            stop_reason = "results storage cap exceeded"
    sel = select_candidate(valid_rows)
    _redraw(sel)
    h_eval = evaluate_h_uplift_omega_dhill(trials_out, d_ref, f_ref, j_ref)
    summary = {
        "schema": "v9.9d-cp109d-run-summary-v1", "checkpoint": "CP109", "attempt": EXEC_ATTEMPT,
        "preregistration": FROZEN["attempt"], "boundary": BOUNDARY_D, "routing": ROUTING_IMFD,
        "mfd_p": IMFD_MFD_P, "A_crit_m2": SOLVER_ACRIT_M2,
        "D_hill_m2_yr": DHILL_HIGH_M2_YR, "omega_crit": OMEGA_CRIT_VAL, "omega_w": OMEGA_W_VAL,
        "uniform_U_m_yr": UNIFORM_U_COAST_RANGE_M_YR,
        "banner": FROZEN["banner"], "single_change": FROZEN["single_change"],
        "solver_calls_used": budget.used, "solver_call_cap": budget.max_calls,
        "selected_trial_index": sel, "selection_rule": FROZEN["selection_rule"],
        "att108b_selected_trial_index_as_recorded": sel_b,
        "att108d_selected_trial_index_as_recorded": sel_d,
        "att108f_selected_trial_index_as_recorded": sel_f,
        "att108h_selected_trial_index_as_recorded": sel_h,
        "att108j_selected_trial_index_as_recorded": sel_j,
        "att108l_selected_trial_index_as_recorded": sel_l,
        "att108n_selected_trial_index_as_recorded": sel_n,
        "att109c_selected_trial_index_as_recorded": sel_c109,
        "stop_reason": stop_reason, "total_wall_s": time.perf_counter() - t_start,
        "obs_reference": {"striping": ctx["obs_striping"], "fluting_4_8": ctx["obs_fluting"],
                          "spectrum_2_8c": ctx["obs_spec28"],
                          "steep_relief": ctx["obs_steep"], "channel_density": ctx["obs_cd"]},
        "baseline_B0": {"trial_index": 1, "rerun": False, "metrics": ctx["b0"],
                        "unbiased_rmse": ctx["b0_unb"],
                        "holdout_subbasins": ctx["b0_sub"], "channel_density": ctx["b0_cd"],
                        "extra": ctx["b0_extra"], "striping": ctx["b0_striping"],
                        "fluting_4_8": ctx["b0_fluting"], "steep_relief": ctx["b0_steep"],
                        "equals_att108b_to_att109c_trial1_exactly": True},
        "att109c_same_K_reference": {repr(k): v for k, v in c109_ref.items()},
        "att108f_same_K_reference": {repr(k): v for k, v in f_ref.items()},
        "att108j_same_K_reference": {repr(k): v for k, v in j_ref.items()},
        "att108n_same_K_reference": {repr(k): v for k, v in n_ref.items()},
        "att108l_same_K_reference": {repr(k): v for k, v in l_ref.items()},
        "att108h_same_K_reference": {repr(k): v for k, v in h_ref.items()},
        "att108d_same_K_reference": {repr(k): v for k, v in d_ref.items()},
        "att108b_same_K_reference": {repr(k): v for k, v in b_ref.items()},
        "trials": trials_out,
        "hypothesis_H_UPLIFT_OMEGA_DHILL": h_eval,
        "claim_limits": FROZEN["claim_limits"],
    }
    txt = dumps_strict(json.loads(json.dumps(summary, default=_json_default), parse_constant=lambda c: None))
    _write_bytes(res / "cp109d_run_summary.json", txt.encode("utf-8"))
    summary["results_bytes"] = _dir_bytes(res)
    return summary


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


# ----------------------------------------------------------------------------------------
# Readiness check
# ----------------------------------------------------------------------------------------


def readiness_check(pkg_dir=None, repo_root=None):
    pkg_dir = Path(pkg_dir) if pkg_dir else default_pkg_dir()
    repo_root = Path(repo_root) if repo_root else default_repo_root()
    gates = {}
    rep = {"schema": "v9.9d-cp109d-readiness-report-v1", "dylib_loaded": False}
    rep["pins"] = verify_pins(repo_root)
    rep["att108ab_pins"] = verify_ab_pins(repo_root)
    rep["att108cd_pins"] = verify_cd_pins(repo_root)
    rep["att108ef_pins"] = verify_ef_pins(repo_root)
    rep["att108gh_pins"] = verify_gh_pins(repo_root)
    rep["att108ij_pins"] = verify_ij_pins(repo_root)
    rep["att108kl_pins"] = verify_kl_pins(repo_root)
    rep["att108mn_pins"] = verify_mn_pins(repo_root)
    rep["cp109a_pins"] = verify_cp109a_pins(repo_root)
    rep["cp109b_r1_pins"] = verify_cp109b_r1_pins(repo_root)
    rep["cp109bc_pins"] = verify_cp109bc_pins(repo_root)
    gates["G1_PINS_AND_PREDECESSORS_UNCHANGED"] = True
    try:
        ctx = prepare_context(pkg_dir, repo_root)
        rep["target_identity"] = ctx["target_identity"]
        gates["G2_TARGET_MASK_AND_ICBC_IDENTITY"] = True
        gates["G4_B0_AND_PREDECESSORS_REPRODUCED"] = True
    except GuardError as e:
        rep["context_error"] = str(e)
        gates["G2_TARGET_MASK_AND_ICBC_IDENTITY"] = False
        gates["G4_B0_AND_PREDECESSORS_REPRODUCED"] = False
        rep["gates"] = gates
        rep["verdict"] = "NOT_READY"
        return rep
    arrs, masks, all_masks, topo = ctx["arrs"], ctx["masks"], ctx["all_masks"], ctx["obs_topo"]
    rep["B0_metrics"] = ctx["b0"]
    rep["B0_unbiased_rmse"] = ctx["b0_unb"]
    rep["B0_holdout_subbasins"] = ctx["b0_sub"]
    rep["B0_channel_density"] = ctx["b0_cd"]
    rep["B0_extra"] = ctx["b0_extra"]
    rep["B0_striping"] = ctx["b0_striping"]
    rep["B0_fluting_4_8"] = ctx["b0_fluting"]
    rep["B0_steep_relief"] = ctx["b0_steep"]
    rep["B0_summary_parity"] = ctx["b0_summary_parity"]
    rep["D_summary_parity"] = ctx["d_summary_parity"]
    rep["F_summary_parity"] = ctx["f_summary_parity"]
    rep["H_summary_parity"] = ctx["h_summary_parity"]
    rep["J_summary_parity"] = ctx["j_summary_parity"]
    rep["L_summary_parity"] = ctx["l_summary_parity"]
    rep["N_summary_parity"] = ctx["n_summary_parity"]
    rep["C109_summary_parity"] = ctx["c109_summary_parity"]
    rep["rm_diff_bounds_33_trials"] = ctx["rm_diff_bounds_33_trials"]

    def _ref_pack(ref_map):
        return {
            repr(k): {
                "index": v["index"],
                "id": v["id"],
                "rmse_cal": v["metrics"]["M_CAL"]["rmse_m"],
                "rmse_hold": v["metrics"]["M_HOLD"]["rmse_m"],
                "rmse_basin": v["metrics"]["M_BASIN"]["rmse_m"],
                "bias_cal": v["metrics"]["M_CAL"]["bias_m"],
                "bias_hold": v["metrics"]["M_HOLD"]["bias_m"],
                "f1_cal": v["metrics"]["M_CAL"]["f1"],
                "f1_hold": v["metrics"]["M_HOLD"]["f1"],
                "dd_ratio_cal": v["metrics"]["M_CAL"]["dd_ratio"],
                "dd_ratio_hold": v["metrics"]["M_HOLD"]["dd_ratio"],
                "dd_ratio_basin": v["metrics"]["M_BASIN"]["dd_ratio"],
                "unbiased_rmse": v["unbiased_rmse"],
                "holdout_subbasins": {
                    sk: {f: v["holdout_subbasins"][sk][f] for f in ("rmse_m", "bias_m", "f1", "dd_ratio")}
                    for sk in ("M_HOLD_WEST", "M_HOLD_EAST")
                },
                "channel_density": v["channel_density"],
                "extra": v["extra"],
                "striping": v["striping"],
                "fluting_4_8": v["fluting_4_8"],
                "steep_relief": v["steep_relief"],
            }
            for k, v in ref_map.items()
        }

    rep["diagnostic_references"] = {
        "obs": {"striping": ctx["obs_striping"], "fluting_4_8": ctx["obs_fluting"],
                "spectrum_2_8c": ctx["obs_spec28"],
                "steep_relief": ctx["obs_steep"], "channel_density": ctx["obs_cd"]},
        "B0": {"striping": ctx["b0_striping"], "fluting_4_8": ctx["b0_fluting"],
               "steep_relief": ctx["b0_steep"], "channel_density": ctx["b0_cd"],
               "unbiased_rmse": ctx["b0_unb"],
               "holdout_subbasins": {
                   sk: {f: ctx["b0_sub"][sk][f] for f in ("rmse_m", "bias_m", "f1", "dd_ratio")}
                   for sk in ("M_HOLD_WEST", "M_HOLD_EAST")
               }},
        "att108b": _ref_pack(ctx["b_ref"]),
        "att108d": _ref_pack(ctx["d_ref"]),
        "att108f": _ref_pack(ctx["f_ref"]),
        "att108h": _ref_pack(ctx["h_ref"]),
        "att108j": _ref_pack(ctx["j_ref"]),
        "att108l": _ref_pack(ctx["l_ref"]),
        "att108n": _ref_pack(ctx["n_ref"]),
        "att109c": _ref_pack(ctx["c109_ref"]),
        "H_UPLIFT_OMEGA_DHILL_thresholds": {
            "clause_1a_M_CAL_rmse_lt": ctx["f_ref"][1.0e-5]["metrics"]["M_CAL"]["rmse_m"],
            "clause_1b_M_CAL_abs_bias_lt": ABS_BIAS_MAX_M,
            "clause_1b_K4_M_CAL_rmse_le": G4_RESCUE_FACTOR * ctx["j_ref"][3.0e-5]["metrics"]["M_CAL"]["rmse_m"],
            "clause_2a_flute_ratio_4_8_le": FLUTE_RATIO_MAX,
            "clause_2b_E_grid_iso_le_by_K": {
                repr(k): STRIPE_FACTOR_VS_D * ctx["d_ref"][k]["striping"]["grid_orient_energy_ratio"]
                for k in KR_GRID
            },
            "clause_2c_4nb_gt_1p25_cells_le_Kstar_and_K4": STEEP_4NB_CELLS_MAX,
            "clause_2c_max_H_final_lt_F4_m": F4_MAX_H_FINAL_REF_M,
            "clause_3a_Dd_ratio_basin_band": [DD_BASIN_MIN, DD_BASIN_MAX],
            "clause_3b_M_CAL_rank_matched_f1_50m_gt": ctx["f_ref"][1.0e-5]["channel_density"]["M_CAL"]["rank_matched_f1_50m"],
            "hard_numerical_closure_le": CLOSURE_REL_MAX,
            "hard_numerical_pcg_strict_lt": PCG_ITER_CAP_300_12_80,
            "hard_numerical_pcg_warn_ge": PCG_WARN_HALF_CAP,
        },
    }
    rep["band"] = band_invariants(arrs)
    rmin, rmax, cmin, cmax = ctx["obs_striping"]["bbox_rc"]
    rep["band"]["icbc_equals_ic_on_basin_bbox"] = bool(
        np.array_equal(arrs["IC_BC"][rmin:rmax + 1, cmin:cmax + 1], arrs["IC"][rmin:rmax + 1, cmin:cmax + 1]))
    gates["G3_IC_BC_INVARIANTS"] = bool(rep["band"]["pass"] and rep["band"]["icbc_equals_ic_on_basin_bbox"])
    mo = compute_metrics(arrs["obs"], arrs["obs"], topo, masks, sim_topo=topo)
    rep["obs_vs_obs"] = {k: {"rmse_m": v["rmse_m"], "f1": v["f1"], "dd_ratio": v["dd_ratio"]} for k, v in mo.items()}
    rep["striping_controls"] = striping_sanity_controls(arrs, topo)
    rep["fluting_controls"] = fluting_sanity_controls(arrs, ctx["obs_fluting"])
    rep["channel_density_controls"] = channel_density_sanity_controls(
        arrs, topo, all_masks, ctx["f_ref"], ctx["h_ref"])
    gates["G5_METRIC_STRIPING_FLUTING_AND_DENSITY_SANITY"] = bool(
        all(v["rmse_m"] == 0.0 and v["f1"] == 1.0 and v["dd_ratio"] == 1.0 for v in mo.values())
        and abs(mo["M_BASIN"]["dd_obs"] - FROZEN["metrics"]["archived_obs_DdD8_km_per_km2"]) < 1e-6
        and rep["striping_controls"]["pass"]
        and rep["fluting_controls"]["pass"]
        and rep["channel_density_controls"]["pass"]
        and ctx["rm_diff_bounds_33_trials"]["within_frozen_bounds"])
    cpp_path = Path(repo_root) / PINS["e0_source_cpp"]["path"]
    rep["abi"] = abi_check(repo_root)
    rep["cpp_uplift_check"] = verify_cpp_uplift_equations(cpp_path)
    rep["cpp_omega_crit_check"] = verify_cpp_omega_crit_equations(cpp_path)
    rep["cpp_dhill_check"] = verify_cpp_dhill_equations(repo_root)
    gates["G6_ABI_SOURCE_PARSE"] = bool(
        rep["abi"]["pass"]
        and rep["cpp_uplift_check"]["pass"]
        and rep["cpp_omega_crit_check"]["pass"]
        and rep["cpp_dhill_check"]["pass"])
    rep["spec_parity_predecessors"] = spec_parity_with_predecessors(repo_root)
    iss = {t["id"]: validate_cfg_against_cpp(trial_cfg_values(t["K_r"])) for t in TRIALS}
    rep["cfg_validation_issues"] = iss
    gates["G7_CONFIG_AND_SPEC_PARITY_PREDECESSORS"] = bool(
        rep["spec_parity_predecessors"]["pass"] and all(len(v) == 0 for v in iss.values()))
    rep["code_parity_predecessors"] = code_parity(repo_root)
    gates["G8_CODE_PARITY_ATT108ACEGIKM_109B"] = rep["code_parity_predecessors"]["pass"]
    sp = pkg_dir / SPEC_NAME
    if sp.is_file():
        spec = strict_json_load(sp)
        gates["G9_SPEC_PARITY"] = bool(
            spec.get("frozen_design") == json.loads(json.dumps(FROZEN))
            and spec.get("pinned_inputs") == json.loads(json.dumps(PINS))
            and spec.get("att108ab_pins") == json.loads(json.dumps(AB_PINS))
            and spec.get("att108cd_pins") == json.loads(json.dumps(CD_PINS))
            and spec.get("att108ef_pins") == json.loads(json.dumps(EF_PINS))
            and spec.get("att108gh_pins") == json.loads(json.dumps(GH_PINS))
            and spec.get("att108ij_pins") == json.loads(json.dumps(IJ_PINS))
            and spec.get("att108kl_pins") == json.loads(json.dumps(KL_PINS))
            and spec.get("att108mn_pins") == json.loads(json.dumps(MN_PINS))
            and spec.get("cp109a_pins") == json.loads(json.dumps(CP109A_PINS))
            and spec.get("cp109b_r1_pins") == json.loads(json.dumps(CP109B_R1_PINS))
            and spec.get("cp109bc_pins") == json.loads(json.dumps(CP109BC_PINS)))
    else:
        gates["G9_SPEC_PARITY"] = False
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
    rep["guard_selftest"] = guard_selftest(repo_root)
    gates["G11_GUARDS"] = all(rep["guard_selftest"].values())
    gates["G12_RESULTS_ABSENT"] = not (pkg_dir / "results").exists()
    files = [pkg_dir / f for f in PACKAGE_FILES + [MANIFEST_NAME] if (pkg_dir / f).is_file()]
    hits = privacy_scan(files)
    rep["privacy_hits"] = hits
    gates["G13_PRIVACY"] = len(hits) == 0
    rep["trend_seed"] = {"att109c_trend_csv_sha256": CP109BC_PINS["att109c_trend_csv"]["sha256"],
                         "seed_rows": len(ctx["seed"]), "bench_cols": BENCH_COLS}
    gates["G14_TREND_SEED"] = (
        len(ctx["seed"]) == 33
        and len(BENCH_COLS) == 25
        and BENCH_COLS[2:6] == ["boundary", "routing", "A_crit_m2", "D_hill_m2_yr"]
    )
    rep["gates"] = gates
    rep["verdict"] = "READY_FOR_INDEPENDENT_REVIEW" if all(gates.values()) else "NOT_READY"
    return rep


def guard_selftest(repo_root):
    out = {}
    with tempfile.TemporaryDirectory(prefix="cp109d_guard_") as td:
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
        (td / REVIEW_NAME).write_text("# r\n" + HOLD_VERDICT_LINE + "\n")
        try:
            check_review(td, sha256_file(td / REVIEW_NAME))
            out["refuses_standalone_hold_review"] = False
        except GuardError:
            out["refuses_standalone_hold_review"] = True
        (td / REVIEW_NAME).write_text(HOLD_VERDICT_LINE + "\n" + CLEAR_VERDICT_LINE + "\n")
        try:
            check_review(td, sha256_file(td / REVIEW_NAME))
            out["refuses_hold_plus_clear_review"] = False
        except GuardError:
            out["refuses_hold_plus_clear_review"] = True
        (td / REVIEW_NAME).write_text("# r\n" + CLEAR_VERDICT_LINE + "\n" + CLEAR_VERDICT_LINE + "\n")
        try:
            check_review(td, sha256_file(td / REVIEW_NAME))
            out["refuses_duplicate_clear_line"] = False
        except GuardError:
            out["refuses_duplicate_clear_line"] = True
        for tag, old_line in (
            ("att108a", "VERDICT: CLEAR_V98_CP108_READY_FOR_LIMITED_RUN"),
            ("att108c", "VERDICT: CLEAR_V98C_CP108C_READY_FOR_LIMITED_RUN"),
            ("att108e", "VERDICT: CLEAR_V98E_CP108E_READY_FOR_LIMITED_RUN"),
            ("att108g", "VERDICT: CLEAR_V98G_CP108G_READY_FOR_LIMITED_RUN"),
            ("att108i", "VERDICT: CLEAR_V98I_CP108I_READY_FOR_LIMITED_RUN"),
            ("att108k", "VERDICT: CLEAR_V98K_CP108K_READY_FOR_LIMITED_RUN"),
            ("att108m", "VERDICT: CLEAR_V98M_CP108M_READY_FOR_LIMITED_RUN"),
            ("att109a", "VERDICT: APPROVE_V99A_CP109A_DESIGN_PROPOSAL"),
            ("att109b", "VERDICT: CLEAR_V99B_CP109B_READY_FOR_LIMITED_RUN"),
        ):
            (td / REVIEW_NAME).write_text("# r\n" + old_line + "\n")
            try:
                check_review(td, sha256_file(td / REVIEW_NAME))
                out["refuses_%s_verdict_line" % tag] = False
            except GuardError:
                out["refuses_%s_verdict_line" % tag] = True
        (td / REVIEW_NAME).write_text("# review\n" + CLEAR_VERDICT_LINE + "\n")
        try:
            check_review(td, "f" * 64)
            out["refuses_wrong_review_sha"] = False
        except GuardError:
            out["refuses_wrong_review_sha"] = True
        try:
            out["accepts_clear_review"] = check_review(td, sha256_file(td / REVIEW_NAME))
        except GuardError:
            out["accepts_clear_review"] = False
        (td / MANIFEST_NAME).write_text("{}\n")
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
    b = SolverBudget(FROZEN["caps"]["max_solver_calls"])
    try:
        for _ in range(5):
            b.consume()
        out["refuses_fifth_call"] = False
    except GuardError:
        out["refuses_fifth_call"] = b.used == 4
    return out

# ----------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------


def main(argv=None):
    ap = argparse.ArgumentParser(description="CP109D Elder Creek Coast Range uplift U=0.30 mm/yr + omega_crit=30 + D_hill=0.025 runner (execution label ATT-109-E)")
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
    summary = execute_trials(pkg, root)
    sys.stdout.write(dumps_strict({k: summary[k] for k in ("solver_calls_used", "selected_trial_index", "stop_reason",
                                                            "total_wall_s", "results_bytes")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
