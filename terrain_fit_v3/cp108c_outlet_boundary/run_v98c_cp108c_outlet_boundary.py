#!/usr/bin/env python3
"""CP108 / ATT-108-C (preregistration) -> ATT-108-D (execution label): Elder Creek outlet /
base-level boundary correction.

ONE change relative to the completed ATT-108-A/B experiment: the initial surface handed to the
frozen E0 engine is IC_BC instead of IC. IC_BC equals IC except in an 8-cell (200 m) outer edge
band, where it blends linearly to the measured elevations (edge ring = measured, Dirichlet).
Targets, masks, metrics, thresholds, baseline B0, K_r grid, engine config, D8 routing and the
selection rule are byte-identical to ATT-108-A.

Modes
-----
readiness-check (default)  Offline. Pins (incl. every ATT-108-A/B file), target/mask identity,
                           IC_BC invariants, independent gage/outlet verification, B0 parity with
                           ATT-108-B trial 1, ATT-108-B per-K reproduction from frozen eta files,
                           metric sanity, ABI source parse, config/code parity with ATT-108-A,
                           guards, privacy. Never loads any dylib. Writes nothing.
execute                    Real limited run (<= 4 solver calls, B0 NOT re-run). Requires
                           --require-review-sha256 and --require-manifest-sha256; refuses if
                           results/ exists.

There is deliberately NO smoke-abi mode: the ABI was validated in ATT-108-A with the same dylib and
the same struct definitions; here the struct lists are re-checked against the pinned C++ source
(source parse + LP64 layout) and checked textually identical to the ATT-108-A runner.

Provenance: this file started as a copy of the ATT-108-A runner
  inverse-pilot/terrain-fit-overnight/phase3_local_detail/v9_8_cp108_elder_creek_real_terrain/run_v98_cp108_elder_creek.py
  (sha256 0e65e6bc99e373d5d7646749bcc47b190e63ceb7a566758818c82fb333d3a804).
It does NOT import that module. Functions listed in SHARED_CODE_NAMES are kept textually identical
and that identity is verified at readiness/execute time by AST source-segment comparison.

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
# Paths and pins (repo-relative)
# ----------------------------------------------------------------------------------------
P3 = "inverse-pilot/terrain-fit-overnight/phase3_local_detail"
PKG_REL = P3 + "/v9_8_cp108c_elder_creek_outlet_boundary"
A_REL = P3 + "/v9_8_cp108_elder_creek_real_terrain"
REVIEW_NAME = "V98C_CP108C_INDEPENDENT_READINESS_REVIEW.md"
MANIFEST_NAME = "cp108c_readiness_manifest.json"
SPEC_NAME = "FROZEN_V98C_CP108C_SPEC.json"
DESIGN_NAME = "V98C_CP108C_DESIGN.md"
NPZ_NAME = "cp108c_frozen_inputs.npz"
RUNNER_NAME = "run_v98c_cp108c_outlet_boundary.py"
TESTS_NAME = "test_v98c_cp108c_readiness.py"
PACKAGE_FILES = [SPEC_NAME, DESIGN_NAME, NPZ_NAME, RUNNER_NAME, TESTS_NAME]
CLEAR_VERDICT_LINE = "VERDICT: CLEAR_V98C_CP108C_READY_FOR_LIMITED_RUN"
NPZ_KEYS = ["IC_BC", "M_BAND_CHANGED"]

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

# Every ATT-108-A package file and every ATT-108-B result file (read-only; never modified).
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

DENYLIST_SUBSTRINGS = ("sealed", "notch", "case_f", "case-f", "round5", "round_5", "40m")

# ----------------------------------------------------------------------------------------
# Frozen design (single source of truth; the SPEC json must equal this dict exactly)
# ----------------------------------------------------------------------------------------
DX = 25.0
NY, NX = 273, 322
KR_GRID = [1.0e-6, 3.0e-6, 1.0e-5, 3.0e-5]
BAND_W = 8
OUTLET_RC = (220, 45)
EXEC_ATTEMPT = "ATT-108-D"
PRIOR_ATTEMPT = "ATT-108-B"
BOUNDARY_B = "IC_EDGES"
BOUNDARY_D = "MEASURED_EDGE_BAND"

ENGINE_FIXED = {
    "dx": 25.0, "dy": 25.0, "n_steps": 300, "duration_yr": 150000.0,
    "outlet_mask": 15, "bc_mode": 0, "routing_mode": 0, "mfd_p": 2.0,
    "z0": 0.0, "sx": 0.0, "sy": 0.0, "H0": 0.0, "noise_rms": 0.0,
    "runoff_r": 1.0, "m_exp": 0.5, "V_settle": 1.0, "H_star": 0.5, "phi": 0.3, "F_f": 0.2,
    "A_crit": 0.0, "space_gs_iters": 6,
    "D_hill": 0.005, "S_crit": 1.25, "alpha_crit": 0.92, "diff_2d_iso": 1,
    "mech_id": 5, "uniform_U": 1.5e-4,
    "n_inflows": 0, "record_stride": 0, "lith_mode": 0,
    "lith_log_blend": 0, "cliff_diff_enable": 0, "joint_amp": 0.0, "micro_rough_m": 0.0,
    "inflow_L_inf_m": 0.0, "range_convex_shoulder": 0, "omega_crit": 0.0, "sy_hw": 0.0,
    "K_s_rule": "K_s = K_r",
    "init_R_override": "IC_BC (cp108c frozen npz key IC_BC; equals IC outside the 8-cell measured-edge band)",
    "init_H_override": "zeros",
    "unit_noise": "NULL",
}
ENGINE_ONLY_DIFF_KEY = "init_R_override"

# Keys whose values must equal ATT-108-A frozen_design exactly.
SHARED_FROZEN_KEYS = ["site", "flow_routing", "holdout", "initial_condition", "metrics",
                      "comparable_trial_rule", "caps"]

TRIALS = [
    {"index": 6, "id": "D1_BC_Kr_1e-06", "kind": "candidate", "attempt": EXEC_ATTEMPT, "K_r": 1.0e-6,
     "solver_calls": 1, "paired_att108b_trial": {"index": 2, "id": "C1_Kr_1e-06"}},
    {"index": 7, "id": "D2_BC_Kr_3e-06", "kind": "candidate", "attempt": EXEC_ATTEMPT, "K_r": 3.0e-6,
     "solver_calls": 1, "paired_att108b_trial": {"index": 3, "id": "C2_Kr_3e-06"}},
    {"index": 8, "id": "D3_BC_Kr_1e-05", "kind": "candidate", "attempt": EXEC_ATTEMPT, "K_r": 1.0e-5,
     "solver_calls": 1, "paired_att108b_trial": {"index": 4, "id": "C3_Kr_1e-05"}},
    {"index": 9, "id": "D4_BC_Kr_3e-05", "kind": "candidate", "attempt": EXEC_ATTEMPT, "K_r": 3.0e-5,
     "solver_calls": 1, "paired_att108b_trial": {"index": 5, "id": "C4_Kr_3e-05"}},
]

GAGE_EXPECTED = {"site_no": "11475560", "dec_lat_va": "39.72956555", "dec_long_va": "-123.643883",
                 "dec_coord_datum_cd": "NAD83", "coord_acy_cd": "F", "coord_meth_cd": "M",
                 "alt_va": "1411.64", "alt_datum_cd": "NAVD88", "alt_acy_va": ".33", "drain_area_va": "6.50"}

FROZEN = {
    "schema": "v9.8c-cp108c-frozen-design-v1",
    "checkpoint": "CP108",
    "attempt": "ATT-108-C",
    "execution_attempt_label": EXEC_ATTEMPT,
    "predecessors": {"preregistration": "ATT-108-A", "execution": PRIOR_ATTEMPT,
                     "att108b_selected_trial_index_as_recorded": 4,
                     "relationship": "ATT-108-A/B results stand as recorded; nothing in them is re-scored, re-selected or modified"},
    "single_change": "initial surface handed to E0 (init_R_override) = IC_BC instead of IC; IC_BC differs from IC only in the 8-cell outer edge band (base-level / outlet boundary correction). Everything else is identical to ATT-108-A.",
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
    "targets_and_masks": {
        "source": "ATT-108-A frozen npz (att108a_npz, pinned by sha256) keys obs, IC, M_BASIN, M_CAL, M_HOLD, OBS_MAIN_CH, OBS_DD_CH; referenced, not copied",
        "identity_rule": "arrays are used as stored in the pinned ATT-108-A npz and must also equal a fresh recomputation from the pinned obsH (IC within 1e-9 m, all others array_equal)",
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
    "outlet_verification": {
        "role": "diagnostic only; nothing here is fitted or used to set any value",
        "gage_metadata_expected": GAGE_EXPECTED,
        "projection": "own Kruger-series TM (GRS80, UTM 10N, lon0=-123, k0=0.9996, FE=500000) cross-checked by an independent Snyder (USGS PP 1395) series; NAD83 lat/lon to EPSG:26910 needs no datum shift",
        "cell_rule": "i = floor((E - E_min)/dx), j = floor((N - N_min)/dx); rc = (j, i)",
        "acceptance": "located cell within Chebyshev distance 1 of frozen outlet_rc AND gage-to-frozen-outlet-centre offset within the NWIS stated horizontal accuracy (coord_acy_cd F = +/-5 arc-seconds) AND both projections agree to < 1 mm",
        "navd88": "alt_va 1411.64 ft (international ft and US survey ft both reported) vs obs at located cell, at frozen outlet cell, and the median of obs cells whose centres lie within 25 m of the projected gage point",
        "d8_exit_path": "D8 path on the frozen obs topology from frozen outlet_rc until a perimeter cell: exit cell, path length, cell count, obs/IC/IC_BC at exit, band cells on path, max IC on path",
    },
    "baseline": {
        "trial_index": 1, "id": "B0_IC_NEUTRAL", "attempt": PRIOR_ATTEMPT, "rerun": False, "solver_calls": 0,
        "rule": "B0 is the same low-pass IC scored as-is. It is NOT re-run as a new trial; its row is seeded from the frozen ATT-108-B trend CSV and its recomputed metrics must equal ATT-108-B trial 1 exactly (all 3 masks, every reported field), else execute refuses before results/ exists.",
    },
    "trials": TRIALS,
    "engine_fixed": ENGINE_FIXED,
    "routing_note": "routing_mode 0 (D8 + implicit SPACE) exactly as ATT-108-A. MFD routing is explicitly a separate future test, not part of this attempt.",
    "selection_rule": "Among comparable ATT-108-D candidates D1..D4 only: minimize M_CAL elevation RMSE; tie-break higher M_CAL main-channel F1. Holdout metrics never used for selection. Identical rule (same code) as ATT-108-A.",
    "comparable_trial_rule": "rc == 0 AND diag.ok == 1 AND all terminal eta finite AND no cap abort AND no child error",
    "hypothesis_H_BC": {
        "statement": "For K_r >= 1e-5 (D3 vs C3 at 1e-5 and D4 vs C4 at 3e-5), the boundary-corrected run lowers the mean residual (sim - obs) on observed main-channel cells in M_BASIN relative to the same-K ATT-108-B run.",
        "quantity": "mc_resid_basin = mean(z - obs) over OBS_MAIN_CH AND M_BASIN (759 cells); ATT-108-B values recomputed from the pinned ATT-108-B terminal eta files",
        "test": "delta_K = mc_resid_basin(ATT-108-D, K) - mc_resid_basin(ATT-108-B, K) for K in {1e-5, 3e-5}",
        "outcomes": {
            "SUPPORTED": "both ATT-108-D trials comparable and delta_K < 0 for both",
            "FALSIFIED": "any comparable ATT-108-D trial at K >= 1e-5 has delta_K >= 0",
            "NOT_TESTABLE": "no comparable delta_K >= 0 and at least one of the two ATT-108-D trials is non-comparable",
        },
        "sign_convention": "signed decrease; |mc_resid| change is reported descriptively but does not decide H_BC",
        "no_retuning": "no threshold, mask, metric, selection rule or engine value may change after any ATT-108-D metric exists",
    },
    "reporting": {
        "paired_deltas": "per K: ATT-108-D minus ATT-108-B for rmse, bias, f1, dd_ratio on M_CAL, M_HOLD and M_BASIN; outlet-cell residual z[220,45]-obs[220,45]; main-channel mean residual on M_CAL, M_HOLD and M_BASIN",
        "vs_B0": "every ATT-108-D candidate minus B0 for the same quantities",
        "holdout_wording": "M_HOLD results are changes relative to B0 and relative to ATT-108-B only",
    },
    "trend": {
        "csv": "results/cp108_elder_creek_benchmark_trend.csv",
        "png": "results/cp108_elder_creek_benchmark_trend.png",
        "seed": "frozen ATT-108-B trend CSV (att108b_trend_csv, sha256 verified first); seeded rows copied verbatim as trial indices 1-5 with attempt ATT-108-B and boundary IC_EDGES",
        "append": "comparable ATT-108-D trials appended as trial indices 6-9 with attempt ATT-108-D and boundary MEASURED_EDGE_BAND",
        "columns_added": ["attempt", "boundary"],
        "failures_csv": "results/cp108c_failures.csv, always created (header only if no failures); failed/non-comparable trials go only there",
    },
    "caps": {"max_solver_calls": 4, "retries": 0, "per_call_wall_s": 3600.0, "total_wall_s": 3600.0,
             "results_storage_bytes": 52428800, "png_bytes_each": 3670016},
    "banner": "SYNTHETIC FORWARD RUN FROM LOW-PASS IC WITH MEASURED-EDGE BASE LEVEL \u2014 NOT A HISTORICAL RECONSTRUCTION",
    "claim_limits": [
        "Present-day morphology consistency only (elevation RMSE, main-channel F1, Dd ratio vs measured 3DEP-derived 25 m surface).",
        "Holdout (M_HOLD) results are stated only as change relative to B0 and relative to the same-K ATT-108-B run.",
        "No formation-age, uplift-history or causal-history claims.",
        "No field-validation claim beyond the stated spatial-holdout metrics.",
        "uniform_U = 1.5e-4 m/yr is nominal forcing, not a validation target.",
        "CP107 ALT-2 freeze is preserved; no mechanism is added. All CP108 (ATT-108-A/B) archives are preserved unmodified.",
    ],
}

# Code kept textually identical to the ATT-108-A runner (verified by AST source comparison).
SHARED_CODE_NAMES = [
    "DENYLIST_SUBSTRINGS", "DX", "KR_GRID", "SQRT2", "D8_DIRS", "PF_EPS", "GRS80_A", "GRS80_F",
    "SIMCONFIG_FIELDS", "SIMDIAG_FIELDS", "TREND_COLS",
    "sha256_file", "check_denylist", "finite_or_none", "strict_json_load", "dumps_strict", "load_obs",
    "priority_flood_eps", "d8_topology", "upstream_mask", "count_cc4", "holdout_masks", "tm_forward",
    "make_ic", "_dd", "_f1", "compute_metrics", "parse_cpp_struct", "c_layout", "abi_check",
    "default_cfg_values", "trial_cfg_values", "validate_cfg_against_cpp", "_fill_cfg", "_solver_child_main",
    "run_solver_in_child", "SolverBudget", "hillshade", "_trend_row", "select_candidate",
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
# Flow routing (copied verbatim from the ATT-108-A runner; identity verified by AST)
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
# Projections: Kruger n-series TM (verbatim from ATT-108-A) + independent Snyder series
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


def tm_forward_snyder(lon_deg, lat_deg, lon0_deg=-123.0, k0=0.9996, fe=500000.0, fn=0.0):
    """Independent formulation: Snyder (1987, USGS PP 1395) eqs. 8-9, 8-10, 3-21 (GRS80)."""
    a, f = GRS80_A, GRS80_F
    e2 = f * (2.0 - f)
    ep2 = e2 / (1.0 - e2)
    phi = math.radians(float(lat_deg))
    lam = math.radians(float(lon_deg) - lon0_deg)
    s, c = math.sin(phi), math.cos(phi)
    Nn = a / math.sqrt(1.0 - e2 * s * s)
    T = math.tan(phi) ** 2
    C = ep2 * c * c
    A = lam * c
    e4, e6 = e2 * e2, e2 ** 3
    M = a * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
             + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi) - (35 * e6 / 3072) * math.sin(6 * phi))
    x = k0 * Nn * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * ep2) * A ** 5 / 120)
    y = k0 * (M + Nn * math.tan(phi) * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * A ** 4 / 24
                                        + (61 - 58 * T + T * T + 600 * C - 330 * ep2) * A ** 6 / 720))
    return fe + x, fn + y

# ----------------------------------------------------------------------------------------
# Inputs: ATT-108-A targets (by hash), IC, IC_BC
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


def build_npz_arrays(a_arrs):
    ic_bc, band, _ = make_ic_bc(a_arrs["obs"], a_arrs["IC"])
    return {"IC_BC": ic_bc, "M_BAND_CHANGED": ic_bc != a_arrs["IC"]}


def load_att108a_npz(repo_root):
    _verify_pin_table(repo_root, AB_PINS, names=["att108a_npz"])
    with np.load(Path(repo_root) / AB_PINS["att108a_npz"]["path"], allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def load_frozen_npz(pkg_dir):
    with np.load(Path(pkg_dir) / NPZ_NAME, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def recompute_targets(repo_root):
    """Fresh recomputation of the ATT-108-A targets from the pinned obsH (same code as ATT-108-A)."""
    d = load_obs(repo_root)
    obs = d["obsH_25m"]
    m_basin = np.asarray(d["M_BASIN"], dtype=bool)
    topo = d8_topology(obs)
    m_hold, m_cal, m1, m2 = holdout_masks(topo, m_basin)
    arrs = {"obs": obs, "IC": make_ic(obs), "M_BASIN": m_basin, "M_CAL": m_cal, "M_HOLD": m_hold,
            "OBS_MAIN_CH": topo["A_m2"] >= FROZEN["metrics"]["main_channel_area_km2"] * 1e6,
            "OBS_DD_CH": topo["A_m2"] >= FROZEN["metrics"]["dd_area_km2"] * 1e6}
    return arrs, topo, d

# ----------------------------------------------------------------------------------------
# Metrics (verbatim from ATT-108-A; identical code path for obs and every surface)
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
# ctypes ABI (field lists verbatim from the ATT-108-A runner, itself copied from
# release_src/engine/space_wrapper.py sha256 b3e08234...91af; NOT imported)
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


def validate_cfg_against_cpp(v):
    """Checks mirroring the C++ behaviour (space_lem.cpp) for the frozen values."""
    issues = []
    if v["nx"] < 1 or v["ny"] < 1 or v["dx"] <= 0 or v["dy"] <= 0 or v["n_steps"] < 0:
        issues.append("run_space_lem returns -2 for these grid values")
    if v["outlet_mask"] == 0:
        issues.append("outlet_mask 0 disables fluvial (has_fluvial false)")
    if not (0.5 <= v["alpha_crit"] <= 0.995):
        issues.append("alpha_crit would be clamped to [0.5, 0.995]")
    if v["S_crit"] < 1e-3 or v["S_crit"] >= 1e4:
        issues.append("S_crit outside nonlinear range [1e-3, 1e4)")
    if not (0.0 <= v["phi"] <= 0.45):
        issues.append("phi outside documented [0, 0.45]")
    if not (0.0 <= v["F_f"] <= 0.5):
        issues.append("F_f outside documented [0, 0.5]")
    if v["H_star"] < 1e-4:
        issues.append("H_star clamped to >= 1e-4")
    if abs(v["m_exp"] - 0.5) > 1e-12:
        issues.append("m_exp != 0.5 (not the sqrt fast path)")
    if v["mech_id"] != 5:
        issues.append("mech_id must be 5 (uniform U)")
    if v["routing_mode"] != 0 or v["bc_mode"] != 0:
        issues.append("routing_mode/bc_mode must be 0")
    if v["joint_amp"] > 1e-9 or v["micro_rough_m"] != 0.0 or v["cliff_diff_enable"] != 0 or v["lith_mode"] != 0:
        issues.append("feature flags not off")
    if v["n_inflows"] != 0 or v["noise_rms"] != 0.0 or v["record_stride"] != 0:
        issues.append("inflow/noise/snapshots not off")
    if v["K_r"] <= 0 or v["K_s"] != v["K_r"]:
        issues.append("K_r must be > 0 and K_s == K_r")
    return issues

# ----------------------------------------------------------------------------------------
# Solver child process (the ONLY place a dylib is ever loaded; verbatim from ATT-108-A)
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
# Parity with ATT-108-A (spec values + verbatim code), read-only, never imported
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
    a_src = (Path(repo_root) / AB_PINS["att108a_runner"]["path"]).read_text(encoding="utf-8")
    own_src = Path(own_path or os.path.abspath(__file__)).read_text(encoding="utf-8")
    a_seg, o_seg = _named_segments(a_src), _named_segments(own_src)
    diffs = [n for n in SHARED_CODE_NAMES if n not in a_seg or n not in o_seg or a_seg[n] != o_seg[n]]
    imports_a = bool(re.search(r"^\s*(import|from)\s+run_v98_cp108_elder_creek", own_src, re.M))
    return {"n_shared": len(SHARED_CODE_NAMES), "differing": diffs, "imports_att108a_runner": imports_a,
            "pass": bool(not diffs and not imports_a)}


def spec_parity_with_att108a(repo_root):
    _verify_pin_table(repo_root, AB_PINS, names=["att108a_spec"])
    a = strict_json_load(Path(repo_root) / AB_PINS["att108a_spec"]["path"])["frozen_design"]
    mine = json.loads(json.dumps(FROZEN))
    res = {"shared_keys_equal": {k: a.get(k) == mine.get(k) for k in SHARED_FROZEN_KEYS}}
    ea, em = a["engine_fixed"], mine["engine_fixed"]
    res["engine_keys_equal_set"] = sorted(ea.keys()) == sorted(em.keys())
    res["engine_differing_keys"] = sorted(k for k in set(ea) | set(em) if ea.get(k) != em.get(k))
    a_k = [t["K_r"] for t in a["trials"] if t["kind"] == "candidate"]
    m_k = [t["K_r"] for t in mine["trials"] if t["kind"] == "candidate"]
    res["kr_grid_equal"] = a_k == m_k == KR_GRID
    res["att108a_baseline_id"] = [t["id"] for t in a["trials"] if t["kind"] == "baseline"]
    cfg_eq = {}
    for k in KR_GRID:
        v = trial_cfg_values(k)
        ref = default_cfg_values(NX, NY, DX)
        for kk, val in ea.items():
            if kk in ref:
                ref[kk] = val
        ref["K_r"] = float(k)
        ref["K_s"] = float(k)
        cfg_eq[repr(k)] = v == ref
    res["cfg_values_equal_att108a"] = cfg_eq
    res["pass"] = bool(all(res["shared_keys_equal"].values()) and res["engine_keys_equal_set"]
                       and res["engine_differing_keys"] == [ENGINE_ONLY_DIFF_KEY] and res["kr_grid_equal"]
                       and res["att108a_baseline_id"] == [FROZEN["baseline"]["id"]] and all(cfg_eq.values()))
    return res

# ----------------------------------------------------------------------------------------
# ATT-108-B reference (frozen trend CSV + eta files)
# ----------------------------------------------------------------------------------------
TREND_COLS = ["trial_index", "trial_id", "kind", "K_r", "rmse_cal", "rmse_hold", "rmse_basin", "bias_cal",
              "bias_hold", "f1_cal", "f1_hold", "f1_basin", "dd_ratio_cal", "dd_ratio_hold", "dd_ratio_basin",
              "abs_ln_dd_cal", "abs_ln_dd_hold", "rc", "diag_ok", "call_wall_s"]
BENCH_COLS = ["trial_index", "attempt", "boundary"] + TREND_COLS[1:]
FAIL_COLS = ["trial_index", "attempt", "trial_id", "K_r", "reason", "rc", "diag_ok", "child_wall_s"]
_METRIC_COLS = {"rmse": "rmse_m", "bias": "bias_m", "f1": "f1", "dd_ratio": "dd_ratio", "abs_ln_dd": "abs_ln_dd_ratio"}
_SIDE = {"cal": "M_CAL", "hold": "M_HOLD", "basin": "M_BASIN"}


def read_att108b_trend(repo_root):
    _verify_pin_table(repo_root, AB_PINS, names=["att108b_trend_csv"])
    with open(Path(repo_root) / AB_PINS["att108b_trend_csv"]["path"], "r", newline="") as f:
        rd = csv.reader(f)
        rows = [r for r in rd]
    if rows[0] != TREND_COLS:
        raise GuardError("ATT-108-B trend CSV header differs from frozen TREND_COLS")
    body = [dict(zip(TREND_COLS, r)) for r in rows[1:]]
    if [int(r["trial_index"]) for r in body] != [1, 2, 3, 4, 5]:
        raise GuardError("ATT-108-B trend CSV must hold exactly trials 1-5")
    return body


def att108b_eta(repo_root, index):
    key = "att108b_t%02d_eta" % index
    _verify_pin_table(repo_root, AB_PINS, names=[key])
    with np.load(Path(repo_root) / AB_PINS[key]["path"], allow_pickle=False) as z:
        if z.files != ["eta"]:
            raise GuardError("unexpected keys in %s" % key)
        return np.ascontiguousarray(z["eta"], dtype=np.float64)


def _csv_float(s):
    return None if s == "" else float(s)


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


def prepare_context(pkg_dir, repo_root, require_npz=True):
    """Everything execute needs before results/ may be created. Raises GuardError on any mismatch."""
    verify_pins(repo_root)
    verify_ab_pins(repo_root)
    a = load_att108a_npz(repo_root)
    for k in ("obs", "IC", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH"):
        if k not in a:
            raise GuardError("ATT-108-A npz lacks key %s" % k)
    fresh, obs_topo, raw = recompute_targets(repo_root)
    ident = {}
    for k in ("obs", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH"):
        ident[k] = bool(np.array_equal(fresh[k], a[k]) and fresh[k].dtype == a[k].dtype)
    ident["IC_max_abs_diff_m"] = float(np.max(np.abs(fresh["IC"] - a["IC"])))
    ident["IC_exact"] = bool(np.array_equal(fresh["IC"], a["IC"]))
    if not all(ident[k] for k in ("obs", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH")) \
            or ident["IC_max_abs_diff_m"] > 1e-9:
        raise GuardError("ATT-108-A targets differ from fresh recomputation: %s" % ident)
    arrs = {k: a[k] for k in ("obs", "IC", "M_BASIN", "M_CAL", "M_HOLD", "OBS_MAIN_CH", "OBS_DD_CH")}
    expect = build_npz_arrays(arrs)
    npz_par = None
    if require_npz:
        fz = load_frozen_npz(pkg_dir)
        npz_par = {"keys": sorted(fz.keys()) == sorted(NPZ_KEYS)}
        for k in NPZ_KEYS:
            npz_par[k] = bool(k in fz and fz[k].dtype == expect[k].dtype and np.array_equal(fz[k], expect[k]))
        if not all(npz_par.values()):
            raise GuardError("cp108c npz differs from recomputation: %s" % npz_par)
        arrs["IC_BC"] = np.ascontiguousarray(fz["IC_BC"], dtype=np.float64)
        arrs["M_BAND_CHANGED"] = fz["M_BAND_CHANGED"]
    else:
        arrs.update(expect)
    masks = {"M_CAL": arrs["M_CAL"], "M_HOLD": arrs["M_HOLD"], "M_BASIN": arrs["M_BASIN"]}
    seed = read_att108b_trend(repo_root)
    b0 = compute_metrics(arrs["IC"], arrs["obs"], obs_topo, masks)
    b0_bad = metrics_match_trend_row(b0, seed[0])
    b0_sum = b0_summary_parity(repo_root, b0)
    if b0_bad or b0_sum["mismatched_fields"] or seed[0]["trial_id"] != FROZEN["baseline"]["id"]:
        raise GuardError("B0 does not reproduce ATT-108-B trial 1 exactly: %s %s" % (b0_bad, b0_sum["mismatched_fields"]))
    b_ref = {}
    for t in TRIALS:
        bi = t["paired_att108b_trial"]["index"]
        row = seed[bi - 1]
        if row["trial_id"] != t["paired_att108b_trial"]["id"] or float(row["K_r"]) != t["K_r"]:
            raise GuardError("ATT-108-B pairing mismatch for %s" % t["id"])
        z = att108b_eta(repo_root, bi)
        m = compute_metrics(z, arrs["obs"], obs_topo, masks)
        bad = metrics_match_trend_row(m, row)
        if bad:
            raise GuardError("ATT-108-B trial %d metrics not reproduced from frozen eta: %s" % (bi, bad))
        b_ref[t["K_r"]] = {"index": bi, "id": row["trial_id"], "metrics": m, "extra": extra_diag(z, arrs)}
    return {"arrs": arrs, "masks": masks, "obs_topo": obs_topo, "raw": raw, "seed": seed, "b0": b0,
            "b0_extra": extra_diag(arrs["IC"], arrs), "b_ref": b_ref, "target_identity": ident,
            "npz_parity": npz_par, "b0_summary_parity": b0_sum}

# ----------------------------------------------------------------------------------------
# Boundary-band invariants and independent outlet verification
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


def parse_rdb(path):
    lines = [ln for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
    header = lines[0].split("\t")
    rows = [dict(zip(header, ln.split("\t"))) for ln in lines[2:]]
    if len(rows) != 1:
        raise GuardError("expected exactly one site row in gage RDB")
    return {k: v.strip() for k, v in rows[0].items()}


def outlet_verification(repo_root, arrs, obs_topo):
    verify_pins(repo_root, names=["gage_rdb", "intake_receipt"])
    meta = parse_rdb(Path(repo_root) / PINS["gage_rdb"]["path"])
    meta_ok = {k: meta.get(k) == v for k, v in GAGE_EXPECTED.items()}
    lat, lon = float(meta["dec_lat_va"]), float(meta["dec_long_va"])
    Ek, Nk = tm_forward(np.array([lon]), np.array([lat]))
    Ek, Nk = float(Ek[0]), float(Nk[0])
    Es, Ns = tm_forward_snyder(lon, lat)
    b = FROZEN["site"]["grid"]["roi_utm_bounds_EminEmaxNminNmax"]
    i, j = int(math.floor((Ek - b[0]) / DX)), int(math.floor((Nk - b[2]) / DX))
    cen = lambda rr, cc: (b[0] + (cc + 0.5) * DX, b[2] + (rr + 0.5) * DX)
    ce, cn = cen(j, i)
    oe, on = cen(*OUTLET_RC)
    # NWIS coord_acy_cd F = +/- 5 arc-seconds -> ground metres (meridional / prime-vertical radii)
    e2 = GRS80_F * (2.0 - GRS80_F)
    sp = math.sin(math.radians(lat))
    Mr = GRS80_A * (1 - e2) / (1 - e2 * sp * sp) ** 1.5
    Nr = GRS80_A / math.sqrt(1 - e2 * sp * sp)
    dlt = math.radians(5.0 / 3600.0)
    acc_n, acc_e = Mr * dlt, Nr * math.cos(math.radians(lat)) * dlt
    obs, ic, icbc = arrs["obs"], arrs["IC"], arrs["IC_BC"]
    ys = b[2] + (np.arange(NY) + 0.5) * DX
    xs = b[0] + (np.arange(NX) + 0.5) * DX
    XX, YY = np.meshgrid(xs, ys)
    near = np.hypot(XX - Ek, YY - Nk) <= 25.0
    ft = float(meta["alt_va"])
    gage_m = ft * 0.3048
    gage_m_us = ft * 1200.0 / 3937.0
    rec = strict_json_load(Path(repo_root) / PINS["intake_receipt"]["path"])
    ovs = rec.get("outletVerticalSanity", {})
    # D8 exit path on the frozen obs topology
    rf, Lf = obs_topo["recv"].ravel(), obs_topo["L"].ravel()
    d = edge_distance()
    u = OUTLET_RC[0] * NX + OUTLET_RC[1]
    path = [u]
    length = 0.0
    while rf[u] >= 0:
        length += float(Lf[u])
        u = int(rf[u])
        path.append(u)
        if len(path) > NX * NY:
            raise GuardError("D8 cycle")
    er, ec = divmod(u, NX)
    pidx = np.asarray(path)
    pdist = d.ravel()[pidx]
    loc_rc = (j, i)
    loc_on_path = int(loc_rc[0] * NX + loc_rc[1]) in set(path)
    out = {
        "gage_metadata": {k: meta.get(k) for k in GAGE_EXPECTED}, "gage_metadata_matches_expected": meta_ok,
        "gage_E_N_kruger_m": [Ek, Nk], "gage_E_N_snyder_m": [Es, Ns],
        "kruger_vs_snyder_m": float(math.hypot(Ek - Es, Nk - Ns)),
        "located_cell_rc": [j, i], "frozen_outlet_rc": list(OUTLET_RC),
        "located_equals_frozen_outlet": loc_rc == OUTLET_RC,
        "located_chebyshev_offset_cells": int(max(abs(j - OUTLET_RC[0]), abs(i - OUTLET_RC[1]))),
        "dist_gage_to_located_cell_center_m": float(math.hypot(Ek - ce, Nk - cn)),
        "dist_gage_to_frozen_outlet_center_m": float(math.hypot(Ek - oe, Nk - on)),
        "gage_minus_frozen_outlet_center_dE_dN_m": [Ek - oe, Nk - on],
        "nwis_horizontal_accuracy_m_EN": [acc_e, acc_n],
        "offset_within_nwis_accuracy": bool(abs(Ek - oe) <= acc_e and abs(Nk - on) <= acc_n),
        "intake_receipt_outlet_snap_dist_m": rec.get("scalars29", {}).get("outlet_snap_dist_m"),
        "located_cell_in_M_BASIN": bool(arrs["M_BASIN"][j, i]),
        "located_cell_on_outlet_exit_path": bool(loc_on_path),
        "located_cell_A_km2": float(obs_topo["A_m2"][j, i] / 1e6),
        "frozen_outlet_A_km2": float(obs_topo["A_m2"][OUTLET_RC] / 1e6),
        "nwis_drain_area_km2": float(meta["drain_area_va"]) * 2.589988110336,
        "navd88": {
            "gage_alt_m_international_ft": gage_m, "gage_alt_m_us_survey_ft": gage_m_us,
            "gage_alt_accuracy_m": float(meta["alt_acy_va"]) * 0.3048,
            "obs_located_cell_m": float(obs[j, i]), "obs_frozen_outlet_cell_m": float(obs[OUTLET_RC]),
            "obs_median_cells_within_25m_m": float(np.median(obs[near])), "n_cells_within_25m": int(near.sum()),
            "located_cell_minus_gage_m": float(obs[j, i] - gage_m),
            "frozen_outlet_minus_gage_m": float(obs[OUTLET_RC] - gage_m),
            "median25_minus_gage_m": float(np.median(obs[near]) - gage_m),
            "intake_1m_median_within_25m_m": ovs.get("outletMedian25mM"),
            "IC_frozen_outlet_m": float(ic[OUTLET_RC]), "IC_BC_frozen_outlet_m": float(icbc[OUTLET_RC]),
        },
        "d8_exit_path": {
            "exit_cell_rc": [er, ec], "exit_on_perimeter": bool(d[er, ec] == 0),
            "path_length_m": length, "path_cells": len(path),
            "obs_exit_m": float(obs[er, ec]), "IC_exit_m": float(ic[er, ec]), "IC_BC_exit_m": float(icbc[er, ec]),
            "IC_BC_exit_equals_obs": bool(icbc[er, ec] == obs[er, ec]),
            "obs_drop_outlet_to_exit_m": float(obs[OUTLET_RC] - obs[er, ec]),
            "IC_drop_outlet_to_exit_m": float(ic[OUTLET_RC] - ic[er, ec]),
            "IC_BC_drop_outlet_to_exit_m": float(icbc[OUTLET_RC] - icbc[er, ec]),
            "path_cells_in_band": int(np.sum(pdist < BAND_W)),
            "path_cells_outside_band": int(np.sum(pdist >= BAND_W)),
            "max_IC_on_path_m": float(ic.ravel()[pidx].max()),
            "max_IC_on_path_outside_band_m": float(ic.ravel()[pidx[pdist >= BAND_W]].max()),
            "exit_A_km2": float(obs_topo["A_m2"][er, ec] / 1e6),
        },
    }
    out["pass"] = bool(all(meta_ok.values()) and out["located_chebyshev_offset_cells"] <= 1
                       and out["offset_within_nwis_accuracy"] and out["kruger_vs_snyder_m"] < 1e-3
                       and out["d8_exit_path"]["exit_on_perimeter"] and out["d8_exit_path"]["IC_BC_exit_equals_obs"])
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
    for table, key in ((PINS, "pinned_inputs"), (AB_PINS, "att108ab_pins")):
        if sorted(man[key].keys()) != sorted(table.keys()):
            raise GuardError("manifest %s key set mismatch" % key)
        for name, pin in table.items():
            if man[key][name]["sha256"] != pin["sha256"] or man[key][name]["path"] != pin["path"]:
                raise GuardError("manifest pin mismatch: %s" % name)
    verify_pins(repo_root)
    verify_ab_pins(repo_root)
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
    if spec.get("pinned_inputs") != json.loads(json.dumps(PINS)) or spec.get("att108ab_pins") != json.loads(json.dumps(AB_PINS)):
        raise GuardError("SPEC pins differ from runner pins")
    sp = spec_parity_with_att108a(repo_root)
    if not sp["pass"]:
        raise GuardError("config/spec parity with ATT-108-A failed: %s" % sp)
    cp = code_parity(repo_root)
    if not cp["pass"]:
        raise GuardError("code parity with ATT-108-A failed: %s" % cp["differing"])
    if not abi_check(repo_root)["pass"]:
        raise GuardError("ABI source-parse check failed")
    for t in TRIALS:
        issues = validate_cfg_against_cpp(trial_cfg_values(t["K_r"]))
        if issues:
            raise GuardError("cfg validation failed: %s" % issues)
    if sum(t["solver_calls"] for t in TRIALS) > FROZEN["caps"]["max_solver_calls"]:
        raise GuardError("planned solver calls exceed cap")
    return man

# ----------------------------------------------------------------------------------------
# Privacy scan
# ----------------------------------------------------------------------------------------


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
        data = Path(p).read_bytes()
        for t in toks:
            if t in data:
                hits.append(Path(p).name)
                break
    return hits

# ----------------------------------------------------------------------------------------
# Plotting (execute only; MPLCONFIGDIR redirected to a temp dir)
# ----------------------------------------------------------------------------------------


def _mpl():
    if "MPLCONFIGDIR" not in os.environ:
        os.environ["MPLCONFIGDIR"] = tempfile.mkdtemp(prefix="cp108c_mpl_")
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


def render_trial_png(path, obs, z, arrs, metrics, sim_topo, title, footer_extra=""):
    """Measured vs simulated, identical extent and colour scale; simulated panel shows observed and
    simulated main channels in distinct colours with a legend."""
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
        fig, axs = plt.subplots(1, 2, figsize=(14.0, 6.6))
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
            ax.set_title(lab, fontsize=10)
            ax.set_xlabel("UTM 10N E (km)")
            ax.set_ylabel("UTM 10N N (km)")
        axs[1].imshow(chmap, origin="lower", extent=ext, cmap=ListedColormap(ccols), vmin=0.5, vmax=3.5,
                      alpha=0.95, interpolation="nearest")
        handles = [Patch(color=ccols[0], label="observed main channel only"),
                   Patch(color=ccols[1], label="simulated main channel only"),
                   Patch(color=ccols[2], label="both (same cell)"),
                   Line2D([0], [0], color="k", lw=1.0, label="basin (M_BASIN)"),
                   Line2D([0], [0], color="m", lw=1.0, label="holdout (M_HOLD)"),
                   Line2D([0], [0], color="0.25", lw=0.9, ls=":", label="inner edge of 200 m measured-edge band"),
                   Line2D([0], [0], marker="v", color="white", mec="k", ls="none", label="gage outlet cell (220, 45)")]
        axs[1].legend(handles=handles, loc="lower right", fontsize=6.5, framealpha=0.85,
                      title="main channels: A >= 0.25 km2", title_fontsize=6.5)
        fig.subplots_adjust(left=0.06, right=0.86, top=0.87, bottom=0.24, wspace=0.25)
        cax = fig.add_axes([0.88, 0.27, 0.015, 0.58])
        fig.colorbar(im, cax=cax, label="elevation (m NAVD88); both panels, scale = obs basin range")
        lines = []
        for mname in ("M_CAL", "M_HOLD", "M_BASIN"):
            mm = metrics[mname]
            r = mm["dd_ratio"]
            lines.append("%s: RMSE %.2f m  bias %+.2f m  F1 %.3f  Dd ratio %s" % (
                mname, mm["rmse_m"], mm["bias_m"], mm["f1"], ("%.3f" % r) if r is not None else "n/a"))
        fig.text(0.01, 0.01, "\n".join(lines) + ("\n" + footer_extra if footer_extra else ""),
                 fontsize=7.5, family="monospace", va="bottom")
        fig.suptitle(FROZEN["banner"], fontsize=11, fontweight="bold")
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
             "trial_id": r["trial_id"], "kind": r["kind"]}
        for c in TREND_COLS[4:17]:
            d[c] = _csv_float(r[c])
        out.append(d)
    return out


def render_benchmark_trend_png(path, rows, sel_d, sel_b):
    plt = _mpl()
    rows = sorted(rows, key=lambda r: r["trial_index"])
    base = [r for r in rows if r["kind"] == "baseline"]
    fig, axs = plt.subplots(3, 1, figsize=(9.0, 10.0), sharex=True)
    specs = (("rmse", "elevation RMSE (m)"), ("f1", "main-channel F1"), ("dd_ratio", "Dd ratio sim/obs"))
    style = {PRIOR_ATTEMPT: {"cal": ("tab:blue", "o", "-"), "hold": ("tab:red", "o", "-")},
             EXEC_ATTEMPT: {"cal": ("tab:green", "s", "--"), "hold": ("tab:purple", "s", "--")}}
    for ax, (key, lab) in zip(axs, specs):
        ax.axvspan(5.5, 9.5, color="0.93", zorder=0)
        ax.axvline(5.5, color="0.4", lw=0.8, ls=":")
        for side in ("cal", "hold"):
            col_b = style[PRIOR_ATTEMPT][side][0]
            if base and base[0].get(key + "_" + side) is not None:
                ax.axhline(base[0][key + "_" + side], color=col_b, ls=(0, (4, 3)), lw=0.9,
                           label="B0 reference " + side.upper())
            for att in (PRIOR_ATTEMPT, EXEC_ATTEMPT):
                col, mk, ls = style[att][side]
                sel = [r for r in rows if r["attempt"] == att and r["kind"] == "candidate"
                       and r.get(key + "_" + side) is not None]
                if att == PRIOR_ATTEMPT:
                    sel = [r for r in rows if r["attempt"] == att and r.get(key + "_" + side) is not None]
                if sel:
                    ax.plot([r["trial_index"] for r in sel], [r[key + "_" + side] for r in sel], marker=mk, ls=ls,
                            color=col, label="%s %s" % (att, side.upper()))
            for r in rows:
                v = r.get(key + "_" + side)
                if v is None:
                    continue
                if sel_d is not None and r["trial_index"] == sel_d:
                    ax.plot([r["trial_index"]], [v], "*", ms=16, color="gold", mec="k", zorder=5)
                if sel_b is not None and r["trial_index"] == sel_b:
                    ax.plot([r["trial_index"]], [v], "*", ms=14, mfc="none", mec="k", zorder=5)
        if key == "dd_ratio":
            ax.axhline(1.0, color="gray", lw=0.6)
        ax.set_ylabel(lab)
        ax.legend(fontsize=6.5, ncol=3, loc="best", framealpha=0.6)
    ticks = list(range(1, 10))
    labs = {r["trial_index"]: "%d %s" % (r["trial_index"], r["trial_id"]) for r in rows}
    for t in TRIALS:
        labs.setdefault(t["index"], "%d %s (failed)" % (t["index"], t["id"]))
    axs[-1].set_xticks(ticks)
    axs[-1].set_xticklabels([labs.get(t, str(t)) for t in ticks], rotation=25, fontsize=7, ha="right")
    axs[-1].set_xlim(0.5, 9.5)
    axs[-1].set_xlabel("trial index  |  1-5 ATT-108-B (IC edges)  |  6-9 ATT-108-D (measured-edge band, shaded)\n"
                       "gold star = ATT-108-D selected by M_CAL RMSE; hollow star = ATT-108-B selected (as recorded)")
    fig.suptitle("CP108 Elder Creek fixed-site benchmark trend (comparable trials only)\n" + FROZEN["banner"], fontsize=9)
    fig.subplots_adjust(bottom=0.16, top=0.92, left=0.1, right=0.97)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100)
    plt.close(fig)
    data = buf.getvalue()
    if len(data) > FROZEN["caps"]["png_bytes_each"]:
        return None
    _write_bytes(path, data)
    return len(data)

# ----------------------------------------------------------------------------------------
# Execute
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
    """Seed rows are copied verbatim (string cells) from the frozen ATT-108-B trend CSV."""
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(BENCH_COLS)
        for r in seed_rows:
            w.writerow([r["trial_index"], PRIOR_ATTEMPT, BOUNDARY_B] + [r[c] for c in TREND_COLS[1:]])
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


def compare_block(m_new, x_new, m_ref, x_ref):
    out = {}
    for mk in ("M_CAL", "M_HOLD", "M_BASIN"):
        out[mk] = {f: _sub(m_new[mk][f], m_ref[mk][f]) for f in ("rmse_m", "bias_m", "f1", "dd_ratio")}
        out[mk]["mc_resid_m"] = _sub(x_new["mc_resid_" + mk], x_ref["mc_resid_" + mk])
    out["outlet_resid_m"] = _sub(x_new["outlet_resid_m"], x_ref["outlet_resid_m"])
    return out


def evaluate_h_bc(trials_out, b_ref):
    deltas = {}
    comparable = {}
    for t in TRIALS:
        if t["K_r"] < 1.0e-5:
            continue
        rec = [r for r in trials_out if r["index"] == t["index"]][0]
        comparable[repr(t["K_r"])] = bool(rec.get("comparable"))
        if rec.get("comparable"):
            deltas[repr(t["K_r"])] = rec["extra"]["mc_resid_M_BASIN"] - b_ref[t["K_r"]]["extra"]["mc_resid_M_BASIN"]
    if any(v >= 0 for v in deltas.values()):
        verdict = "FALSIFIED"
    elif len(deltas) == 2 and all(v < 0 for v in deltas.values()):
        verdict = "SUPPORTED"
    else:
        verdict = "NOT_TESTABLE"
    return {"delta_mc_resid_basin_m": deltas, "comparable": comparable, "verdict": verdict,
            "statement": FROZEN["hypothesis_H_BC"]["statement"]}


def execute_trials(pkg_dir, repo_root, solver=None, budget=None):
    """Run the 4 ATT-108-D candidates. `solver(cfg_values, R0, H0, timeout_s)` defaults to the spawned child."""
    pkg_dir = Path(pkg_dir)
    res = pkg_dir / "results"
    if res.exists():
        raise GuardError("results/ already exists; refusing")
    t_start = time.perf_counter()
    ctx = prepare_context(pkg_dir, repo_root)  # all identity/parity checks before results/ exists
    arrs, masks, obs_topo, b_ref = ctx["arrs"], ctx["masks"], ctx["obs_topo"], ctx["b_ref"]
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
    fail_csv = res / "cp108c_failures.csv"
    _write_csv_header(fail_csv, FAIL_COLS)
    seed_benchmark_trend(trend_csv, ctx["seed"])
    sel_b = FROZEN["predecessors"]["att108b_selected_trial_index_as_recorded"]
    d_rows, trials_out = [], []
    stop_reason = None

    def _redraw(sel):
        try:
            return render_benchmark_trend_png(trend_png, _parse_bench_rows(trend_csv), sel, sel_b)
        except Exception as exc:  # presentation only; never abort the run
            return "render error: %s" % type(exc).__name__

    _redraw(None)
    for t in TRIALS:
        rec = {"index": t["index"], "id": t["id"], "kind": t["kind"], "attempt": EXEC_ATTEMPT,
               "boundary": BOUNDARY_D, "K_r": t["K_r"], "paired_att108b_trial": t["paired_att108b_trial"]}

        def _fail(reason, **kw):
            rec.update({"comparable": False, "reason": reason})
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
        x = extra_diag(z, arrs)
        x["edge_ring_equals_init"] = bool(np.array_equal(z[edge], r0[edge]))
        ref = b_ref[t["K_r"]]
        vs_b = compare_block(m, x, ref["metrics"], ref["extra"])
        vs_b0 = compare_block(m, x, ctx["b0"], ctx["b0_extra"])
        stem = "cp108c_trial%02d_%s" % (t["index"], t["id"])
        np.savez_compressed(res / (stem + "_terminal_eta.npz"), eta=z)
        os.chmod(res / (stem + "_terminal_eta.npz"), 0o644)
        footer = ("%s vs same-K %s trial %d: dRMSE cal %+.2f hold %+.2f m | d main-ch resid cal %+.2f hold %+.2f m | "
                  "d outlet resid %+.2f m\nblack = basin, magenta = holdout, dotted = band inner edge; init = IC_BC "
                  "(IC with 200 m measured-edge band)" % (
                      EXEC_ATTEMPT, PRIOR_ATTEMPT, ref["index"], vs_b["M_CAL"]["rmse_m"], vs_b["M_HOLD"]["rmse_m"],
                      vs_b["M_CAL"]["mc_resid_m"], vs_b["M_HOLD"]["mc_resid_m"], vs_b["outlet_resid_m"]))
        try:
            png_b = render_trial_png(res / (stem + "_terminal.png"), obs, z, arrs, m, sim_topo,
                                     "%s trial %02d %s (K_r = %g)" % (EXEC_ATTEMPT, t["index"], t["id"], t["K_r"]),
                                     footer_extra=footer)
        except Exception as exc:  # presentation only
            png_b = "render error: %s" % type(exc).__name__
        row = _trend_row(t, m, rc, ok, wall)
        row.update({"attempt": EXEC_ATTEMPT, "boundary": BOUNDARY_D})
        d_rows.append(row)
        _append_csv(trend_csv, BENCH_COLS, row)
        _redraw(select_candidate(d_rows))
        rec.update({"comparable": True, "metrics": m, "extra": x, "delta_vs_att108b_same_K": vs_b,
                    "delta_vs_B0": vs_b0, "png_bytes": png_b})
        trials_out.append(rec)
        if _dir_bytes(res) > caps["results_storage_bytes"]:
            stop_reason = "results storage cap exceeded"
    sel = select_candidate(d_rows)
    _redraw(sel)
    summary = {
        "schema": "v9.8c-cp108c-run-summary-v1", "checkpoint": "CP108", "attempt": EXEC_ATTEMPT,
        "preregistration": FROZEN["attempt"], "boundary": BOUNDARY_D, "banner": FROZEN["banner"],
        "single_change": FROZEN["single_change"],
        "solver_calls_used": budget.used, "solver_call_cap": budget.max_calls,
        "selected_trial_index": sel, "selection_rule": FROZEN["selection_rule"],
        "att108b_selected_trial_index_as_recorded": sel_b, "stop_reason": stop_reason,
        "total_wall_s": time.perf_counter() - t_start,
        "baseline_B0": {"trial_index": 1, "rerun": False, "metrics": ctx["b0"], "extra": ctx["b0_extra"],
                        "equals_att108b_trial1_exactly": True},
        "att108b_same_K_reference": {repr(k): v for k, v in b_ref.items()},
        "trials": trials_out,
        "hypothesis_H_BC": evaluate_h_bc(trials_out, b_ref),
        "claim_limits": FROZEN["claim_limits"],
    }
    txt = dumps_strict(json.loads(json.dumps(summary, default=_json_default), parse_constant=lambda c: None))
    _write_bytes(res / "cp108c_run_summary.json", txt.encode("utf-8"))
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
    rep = {"schema": "v9.8c-cp108c-readiness-report-v1", "dylib_loaded": False}
    rep["pins"] = verify_pins(repo_root)
    rep["att108ab_pins"] = verify_ab_pins(repo_root)
    gates["G1_PINS_AND_ATT108AB_UNCHANGED"] = True
    npz_present = (pkg_dir / NPZ_NAME).is_file()
    try:
        ctx = prepare_context(pkg_dir, repo_root, require_npz=npz_present)
        rep["target_identity"] = ctx["target_identity"]
        rep["npz_parity"] = ctx["npz_parity"]
        gates["G2_TARGET_MASK_IDENTITY"] = True
        gates["G3b_NPZ_PARITY"] = bool(npz_present)
        gates["G5_B0_PARITY_ATT108B_T1"] = True
        gates["G5b_ATT108B_REPRODUCED_FROM_ETA"] = True
    except GuardError as e:
        rep["context_error"] = str(e)
        for g in ("G2_TARGET_MASK_IDENTITY", "G3b_NPZ_PARITY", "G5_B0_PARITY_ATT108B_T1", "G5b_ATT108B_REPRODUCED_FROM_ETA"):
            gates[g] = False
        rep["gates"] = gates
        rep["verdict"] = "NOT_READY"
        return rep
    arrs, masks, topo = ctx["arrs"], ctx["masks"], ctx["obs_topo"]
    rep["B0_metrics"] = ctx["b0"]
    rep["B0_extra"] = ctx["b0_extra"]
    rep["B0_summary_parity"] = ctx["b0_summary_parity"]
    rep["att108b_same_K_reference"] = {repr(k): {"index": v["index"], "id": v["id"], "extra": v["extra"],
                                                 "rmse_cal": v["metrics"]["M_CAL"]["rmse_m"],
                                                 "rmse_hold": v["metrics"]["M_HOLD"]["rmse_m"]}
                                       for k, v in ctx["b_ref"].items()}
    rep["band"] = band_invariants(arrs)
    gates["G3_IC_BC_INVARIANTS"] = rep["band"]["pass"]
    rep["outlet_verification"] = outlet_verification(repo_root, arrs, topo)
    gates["G4_OUTLET_VERIFICATION"] = rep["outlet_verification"]["pass"]
    mo = compute_metrics(arrs["obs"], arrs["obs"], topo, masks, sim_topo=topo)
    rep["obs_vs_obs"] = {k: {"rmse_m": v["rmse_m"], "f1": v["f1"], "dd_ratio": v["dd_ratio"]} for k, v in mo.items()}
    gates["G6_METRIC_SANITY"] = bool(all(v["rmse_m"] == 0.0 and v["f1"] == 1.0 and v["dd_ratio"] == 1.0 for v in mo.values())
                                     and abs(mo["M_BASIN"]["dd_obs"] - FROZEN["metrics"]["archived_obs_DdD8_km_per_km2"]) < 1e-6)
    ms = compute_metrics(arrs["IC_BC"], arrs["obs"], topo, masks)
    rep["IC_BC_static_diagnostic_not_a_trial"] = {
        "note": "IC_BC scored as a surface (no solver) to show the band alone does not change basin scoring",
        "metrics_equal_B0": json.dumps(ms, sort_keys=True) == json.dumps(ctx["b0"], sort_keys=True),
        "rmse_cal": ms["M_CAL"]["rmse_m"], "f1_cal": ms["M_CAL"]["f1"], "dd_ratio_cal": ms["M_CAL"]["dd_ratio"]}
    rep["abi"] = abi_check(repo_root)
    gates["G7_ABI_SOURCE_PARSE"] = rep["abi"]["pass"]
    rep["spec_parity_att108a"] = spec_parity_with_att108a(repo_root)
    iss = {t["id"]: validate_cfg_against_cpp(trial_cfg_values(t["K_r"])) for t in TRIALS}
    rep["cfg_validation_issues"] = iss
    gates["G8_CONFIG_PARITY_ATT108A"] = bool(rep["spec_parity_att108a"]["pass"] and all(len(v) == 0 for v in iss.values()))
    rep["code_parity_att108a"] = code_parity(repo_root)
    gates["G8b_CODE_PARITY_ATT108A"] = rep["code_parity_att108a"]["pass"]
    sp = pkg_dir / SPEC_NAME
    if sp.is_file():
        spec = strict_json_load(sp)
        gates["G9_SPEC_PARITY"] = bool(spec.get("frozen_design") == json.loads(json.dumps(FROZEN))
                                       and spec.get("pinned_inputs") == json.loads(json.dumps(PINS))
                                       and spec.get("att108ab_pins") == json.loads(json.dumps(AB_PINS)))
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
    rep["trend_seed"] = {"att108b_trend_csv_sha256": AB_PINS["att108b_trend_csv"]["sha256"],
                         "seed_rows": len(ctx["seed"]), "bench_cols": BENCH_COLS}
    gates["G14_TREND_SEED"] = len(ctx["seed"]) == 5
    rep["gates"] = gates
    rep["verdict"] = "READY_FOR_INDEPENDENT_REVIEW" if all(gates.values()) else "NOT_READY"
    return rep


def guard_selftest(repo_root):
    out = {}
    with tempfile.TemporaryDirectory(prefix="cp108c_guard_") as td:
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
        (td / REVIEW_NAME).write_text("VERDICT: HOLD_V98C_CP108C\n" + CLEAR_VERDICT_LINE + "\n")
        try:
            check_review(td, sha256_file(td / REVIEW_NAME))
            out["refuses_hold_review"] = False
        except GuardError:
            out["refuses_hold_review"] = True
        (td / REVIEW_NAME).write_text("# r\n" + CLEAR_VERDICT_LINE + "\n" + CLEAR_VERDICT_LINE + "\n")
        try:
            check_review(td, sha256_file(td / REVIEW_NAME))
            out["refuses_duplicate_clear_line"] = False
        except GuardError:
            out["refuses_duplicate_clear_line"] = True
        (td / REVIEW_NAME).write_text("# r\nVERDICT: CLEAR_V98_CP108_READY_FOR_LIMITED_RUN\n")
        try:
            check_review(td, sha256_file(td / REVIEW_NAME))
            out["refuses_att108a_verdict_line"] = False
        except GuardError:
            out["refuses_att108a_verdict_line"] = True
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
    ap = argparse.ArgumentParser(description="CP108C Elder Creek outlet/base-level boundary runner")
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
