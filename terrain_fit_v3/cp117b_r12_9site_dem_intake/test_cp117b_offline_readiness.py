#!/usr/bin/env python3
"""
CP117-B R12 (BENCH-9SITE-V1) — Comprehensive 100% OFFLINE Readiness & Verification Suite (T1–T12).

ZERO real sockets or live network calls (real socket connections are actively blocked at
process level throughout execution). Run with:
    PYTHONDONTWRITEBYTECODE=1 python3 -B test_cp117b_offline_readiness.py

Verifies 16/16 immutable anchors (incl. R11 review a2ad8caa...), R11-H1 ConnectTimeout retry
preservation, R11-N1 full-graph SSLError scan (incl. .reason), Connection: close override
protection, mid-stream RemoteDisconnected dest_file reset + wire-byte charging, plus all R1–R11 suites.
"""

from __future__ import annotations

import ast
import getpass
import hashlib
import http.client
import io
import json
import math
from pathlib import Path
import re
import shutil
import socket
import struct
import sys
import tempfile
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
import urllib.parse
import zlib

import numpy as np
import requests

# Hard-block real outbound network sockets for the entire offline test suite!
def _blocked_socket(*args: Any, **kwargs: Any) -> Any:
    raise RuntimeError("OFFLINE_GUARD: Real network socket access is strictly forbidden during offline tests!")


socket.create_connection = _blocked_socket  # type: ignore[assignment]

from cp117b_gis_core import (
    BoundedFederalHttpClient,
    Cp117bError,
    HttpBudgetExceededError,
    HttpGuardError,
    HttpRangeCogReader,
    StreamRangeReader,
    build_ic400_and_ic_bc,
    compute_morphometric_summary,
    decode_tiff_window_float64,
    delineate_closed_watershed,
    extract_geotiff_grid_info,
    extract_m_sub_match,
    fetch_and_resample_imageserver_utm25m,
    latlon_to_utm_nad83,
    mosaic_and_resample_cogs_to_utm25m,
    parse_tiff_ifd_from_reader,
    transient_tif_context,
    utm_areal_distortion_pct,
    utm_to_latlon_nad83,
)
from cp117b_site_roster_config import (
    ALL_AUTHORIZED_FEDERAL_HOSTS,
    AUTHORIZED_FEDERAL_HOSTS,
    HTTP_MAX_REDIRECT_HOPS,
    HTTP_MAX_TRANSIENT_RETRIES,
    KILL_SWITCH_THRESHOLDS,
    PACKAGE_DIR,
    R2_TABLE_33B_EXPECTED,
    SCALING_REFERENCE_ANCHOR,
    SITE_ROSTER,
    STREAMCAT_METRIC_NAMES,
    STREAMCAT_REQUIRED_WS_KEYS,
    T0_GLOBAL_IMAGESERVER_META_SITE_ID,
    T0_MAX_GETS_PER_SITE,
    T0_MAX_GETS_TOTAL,
    T0_MAX_TOTAL_BYTES,
    T1_MAX_BYTES_PER_SITE,
    compute_regime_p_parameters,
    get_rule_sub_d0_candidates,
    get_site_by_id,
    resolve_phase3_path,
    verify_immutable_anchors,
)
from run_cp117b_gate_t0_metadata import (
    _probe_3dep_coverage_and_streamability,
    build_offline_s1_verified_entry,
    build_streamcat_metrics_url,
    collect_candidate_evidence,
    evaluate_kill_switches,
    evaluate_rule_sub_d0,
    parse_nldi_nwissite_comid,
    parse_nwis_site_rdb,
    parse_streamcat_watershed_metrics,
    run_gate_t0_pipeline,
    select_best_tnm_13arcsec_tile,
)
from run_cp117b_gate_t1_dem_freeze import (
    _acquire_site_dem_once,
    _package_site_npz,
    freeze_s1_offline,
    load_and_verify_t0_roster,
    main as gate_t1_main,
    render_9site_overview_png,
    run_gate_t1_pipeline,
)


# ==============================================================================
# HELPER: PURE-PYTHON SYNTHETIC TIFF / BIGTIFF + LZW / DEFLATE / PREDICTOR ENCODER
# ==============================================================================

def _encode_tiff_lzw(raw: bytes) -> bytes:
    """Pure-Python MSB-first TIFF 6.0 LZW encoder (early-change) for synthetic TIFF tests."""
    out = bytearray()
    bit_buf = 0
    bits_in_buf = 0

    def _emit(code: int, width: int) -> None:
        nonlocal bit_buf, bits_in_buf
        bit_buf = (bit_buf << width) | code
        bits_in_buf += width
        while bits_in_buf >= 8:
            bits_in_buf -= 8
            out.append((bit_buf >> bits_in_buf) & 0xFF)
            bit_buf &= (1 << bits_in_buf) - 1

    table: Dict[bytes, int] = {bytes((i,)): i for i in range(256)}
    next_code = 258
    code_size = 9
    _emit(256, code_size)

    w = b""
    for b in raw:
        k = bytes((b,))
        wk = w + k
        if wk in table:
            w = wk
        else:
            _emit(table[w], code_size)
            if next_code < 4094:
                table[wk] = next_code
                next_code += 1
                if next_code == 512 and code_size == 9:
                    code_size = 10
                elif next_code == 1024 and code_size == 10:
                    code_size = 11
                elif next_code == 2048 and code_size == 11:
                    code_size = 12
            else:
                _emit(256, code_size)
                table = {bytes((i,)): i for i in range(256)}
                next_code = 258
                code_size = 9
            w = k
    if w:
        _emit(table[w], code_size)
    _emit(257, code_size)
    if bits_in_buf > 0:
        out.append((bit_buf << (8 - bits_in_buf)) & 0xFF)
    return bytes(out)


def _apply_predictor_encode(block: np.ndarray, *, predictor: int, endian: str) -> bytes:
    h, w = block.shape
    dt = block.dtype
    if predictor == 1:
        return np.ascontiguousarray(block, dtype=dt.newbyteorder(endian)).tobytes()
    if predictor == 2:
        if dt == np.int16:
            u = np.ascontiguousarray(block, dtype="=i2").view("=u2")
            diff = np.empty_like(u)
            diff[:, 0] = u[:, 0]
            diff[:, 1:] = (u[:, 1:].astype(np.int32) - u[:, :-1].astype(np.int32)) & 0xFFFF
            return np.ascontiguousarray(diff, dtype=np.dtype(endian + "u2")).tobytes()
        if dt == np.float32:
            u = np.ascontiguousarray(block, dtype="=f4").view("=u4")
            diff = np.empty_like(u)
            diff[:, 0] = u[:, 0]
            diff[:, 1:] = (u[:, 1:].astype(np.int64) - u[:, :-1].astype(np.int64)) & 0xFFFFFFFF
            return np.ascontiguousarray(diff, dtype=np.dtype(endian + "u4")).tobytes()
        raise ValueError(f"Unsupported predictor=2 dtype={dt}")
    if predictor == 3:
        if dt == np.float32:
            be = np.ascontiguousarray(block, dtype=">f4").view(np.uint8).reshape(h, w, 4)
            planes = np.ascontiguousarray(be.transpose(0, 2, 1)).reshape(h, 4 * w)
        elif dt == np.float64:
            be = np.ascontiguousarray(block, dtype=">f8").view(np.uint8).reshape(h, w, 8)
            planes = np.ascontiguousarray(be.transpose(0, 2, 1)).reshape(h, 8 * w)
        else:
            raise ValueError(f"Predictor 3 requires float32/float64, got {dt}")
        diff = np.empty_like(planes)
        diff[:, 0] = planes[:, 0]
        diff[:, 1:] = (planes[:, 1:].astype(np.int16) - planes[:, :-1].astype(np.int16)) & 0xFF
        return diff.tobytes()
    raise ValueError(f"Unsupported predictor={predictor}")


def build_synthetic_geotiff_bytes(
    arr: np.ndarray,
    *,
    x_tie: float,
    y_tie: float,
    sx: float,
    sy: float,
    tiled: bool = True,
    tile_w: int = 32,
    tile_h: int = 32,
    compression: int = 8,
    predictor: int = 3,
    bigtiff: bool = False,
    endian: str = "<",
    raster_type_1025: int = 1,
    model_type_1024: int = 2,
    crs_key_id: int = 2048,
    crs_epsg: int = 4269,
    gdal_nodata: Optional[float] = -9999.0,
) -> bytes:
    """Build a spec-compliant synthetic GeoTIFF/COG (Classic TIFF or BigTIFF) in memory."""
    h, w = arr.shape
    dt = arr.dtype
    if dt == np.float32:
        bps, sfmt = 32, 3
    elif dt == np.float64:
        bps, sfmt = 64, 3
    elif dt == np.int16:
        bps, sfmt = 16, 2
    else:
        raise ValueError(f"Unsupported synthetic dtype {dt}")

    def _compress(raw: bytes) -> bytes:
        if compression == 1:
            return raw
        if compression == 5:
            return _encode_tiff_lzw(raw)
        if compression == 8:
            return zlib.compress(raw)
        raise ValueError(f"Unsupported compression {compression}")

    blocks: List[bytes] = []
    if tiled:
        n_tr = (h + tile_h - 1) // tile_h
        n_tc = (w + tile_w - 1) // tile_w
        for tr in range(n_tr):
            for tc in range(n_tc):
                blk = np.zeros((tile_h, tile_w), dtype=dt)
                r0, r1 = tr * tile_h, min(h, (tr + 1) * tile_h)
                c0, c1 = tc * tile_w, min(w, (tc + 1) * tile_w)
                blk[: r1 - r0, : c1 - c0] = arr[r0:r1, c0:c1]
                blocks.append(_compress(_apply_predictor_encode(blk, predictor=predictor, endian=endian)))
    else:
        rps = max(1, min(h, tile_h))
        for r0 in range(0, h, rps):
            r1 = min(h, r0 + rps)
            blocks.append(_compress(_apply_predictor_encode(arr[r0:r1, :], predictor=predictor, endian=endian)))

    geokeys = [1, 1, 0, 3, 1024, 0, 1, model_type_1024, 1025, 0, 1, raster_type_1025, crs_key_id, 0, 1, crs_epsg]
    inline_lim = 8 if bigtiff else 4
    off_ftype = 16 if bigtiff else 4
    off_fmt = "Q" if bigtiff else "I"

    def _pack_vals(ftype: int, vals: Sequence[Any]) -> bytes:
        if ftype == 2:
            return str(vals[0]).encode("ascii") + b"\x00"
        fmt_map = {3: "H", 4: "I", 12: "d", 16: "Q"}
        return struct.pack(endian + f"{len(vals)}{fmt_map[ftype]}", *vals)

    tag_specs: List[Tuple[int, int, int, bytes]] = [
        (256, 4, 1, _pack_vals(4, [w])),
        (257, 4, 1, _pack_vals(4, [h])),
        (258, 3, 1, _pack_vals(3, [bps])),
        (259, 3, 1, _pack_vals(3, [compression])),
        (277, 3, 1, _pack_vals(3, [1])),
        (317, 3, 1, _pack_vals(3, [predictor])),
        (339, 3, 1, _pack_vals(3, [sfmt])),
        (33550, 12, 3, _pack_vals(12, [sx, sy, 0.0])),
        (33922, 12, 6, _pack_vals(12, [0.0, 0.0, 0.0, x_tie, y_tie, 0.0])),
        (34735, 3, len(geokeys), _pack_vals(3, geokeys)),
    ]
    if gdal_nodata is not None:
        nd_b = _pack_vals(2, [f"{gdal_nodata}"])
        tag_specs.append((42113, 2, len(nd_b), nd_b))

    if tiled:
        tag_specs.append((322, 4, 1, _pack_vals(4, [tile_w])))
        tag_specs.append((323, 4, 1, _pack_vals(4, [tile_h])))
        tag_specs.append((324, off_ftype, len(blocks), b"\x00" * (len(blocks) * (8 if bigtiff else 4))))
        tag_specs.append((325, off_ftype, len(blocks), _pack_vals(off_ftype, [len(b) for b in blocks])))
    else:
        rps = max(1, min(h, tile_h))
        tag_specs.append((273, off_ftype, len(blocks), b"\x00" * (len(blocks) * (8 if bigtiff else 4))))
        tag_specs.append((278, 4, 1, _pack_vals(4, [rps])))
        tag_specs.append((279, off_ftype, len(blocks), _pack_vals(off_ftype, [len(b) for b in blocks])))

    tag_specs.sort(key=lambda t: t[0])
    hdr_len = 16 if bigtiff else 8
    entry_sz = 20 if bigtiff else 12
    ifd_cnt_sz = 8 if bigtiff else 2
    next_ifd_sz = 8 if bigtiff else 4
    ifd_off = hdr_len
    ifd_total_sz = ifd_cnt_sz + len(tag_specs) * entry_sz + next_ifd_sz

    cur = ifd_off + ifd_total_sz
    out_of_line_offsets: Dict[int, int] = {}
    for tid, _ft, _cnt, payload in tag_specs:
        if len(payload) > inline_lim:
            if cur % 2 == 1:
                cur += 1
            out_of_line_offsets[tid] = cur
            cur += len(payload)

    block_offsets: List[int] = []
    for blk in blocks:
        block_offsets.append(cur)
        cur += len(blk)

    off_tag_id = 324 if tiled else 273
    patched_specs: List[Tuple[int, int, int, bytes]] = []
    for tid, ft, cnt, payload in tag_specs:
        if tid == off_tag_id:
            payload = _pack_vals(off_ftype, block_offsets)
        patched_specs.append((tid, ft, cnt, payload))

    out = bytearray(cur)
    bom = b"II" if endian == "<" else b"MM"
    if bigtiff:
        out[0:16] = bom + struct.pack(endian + "HHHQ", 43, 8, 0, ifd_off)
        out[ifd_off : ifd_off + 8] = struct.pack(endian + "Q", len(patched_specs))
    else:
        out[0:8] = bom + struct.pack(endian + "HI", 42, ifd_off)
        out[ifd_off : ifd_off + 2] = struct.pack(endian + "H", len(patched_specs))

    pos = ifd_off + ifd_cnt_sz
    for tid, ft, cnt, payload in patched_specs:
        if len(payload) <= inline_lim:
            val_field = payload + b"\x00" * (inline_lim - len(payload))
        else:
            o = out_of_line_offsets[tid]
            val_field = struct.pack(endian + off_fmt, o)
            out[o : o + len(payload)] = payload
        if bigtiff:
            out[pos : pos + 20] = struct.pack(endian + "HHQ", tid, ft, cnt) + val_field
        else:
            out[pos : pos + 12] = struct.pack(endian + "HHI", tid, ft, cnt) + val_field
        pos += entry_sz

    for off, blk in zip(block_offsets, blocks):
        out[off : off + len(blk)] = blk

    return bytes(out)


class MockHTTPResponse:
    """In-memory mock HTTP response implementing requests.Response streaming interface."""

    def __init__(
        self,
        status_code: int,
        body: bytes = b"",
        headers: Optional[Mapping[str, str]] = None,
        *,
        chunk_size: int = 8192,
    ) -> None:
        self.status_code = int(status_code)
        self.headers = dict(headers or {})
        self._body = body
        self._chunk_size = int(chunk_size)
        self.closed = False

    def iter_content(self, chunk_size: int = 65536) -> Iterable[bytes]:
        step = min(chunk_size, self._chunk_size)
        for i in range(0, len(self._body), step):
            yield self._body[i : i + step]

    def close(self) -> None:
        self.closed = True


def make_range_mock_transport(file_map: Mapping[str, bytes]) -> Callable[[str, str, Dict[str, str], float], MockHTTPResponse]:
    def _transport(method: str, url: str, headers: Dict[str, str], timeout_s: float) -> MockHTTPResponse:
        if url not in file_map:
            return MockHTTPResponse(404, b"not found")
        blob = file_map[url]
        total = len(blob)
        if method.upper() == "HEAD":
            return MockHTTPResponse(
                200, b"", {"Accept-Ranges": "bytes", "Content-Length": str(total), "Content-Type": "image/tiff"}
            )
        rng = headers.get("Range")
        if rng:
            m = re.match(r"^bytes=(\d+)-(\d+)$", rng)
            if not m:
                return MockHTTPResponse(416, b"bad range")
            s, e = int(m.group(1)), min(int(m.group(2)), total - 1)
            if s > e or s >= total:
                return MockHTTPResponse(416, b"range oob")
            part = blob[s : e + 1]
            return MockHTTPResponse(
                206,
                part,
                {
                    "Content-Range": f"bytes {s}-{e}/{total}",
                    "Content-Length": str(len(part)),
                    "Accept-Ranges": "bytes",
                    "Content-Type": "image/tiff",
                },
            )
        return MockHTTPResponse(200, blob, {"Content-Length": str(total), "Content-Type": "image/tiff"})

    return _transport


# ==============================================================================
# T1: ANCHOR SHA-256 (16/16) & CP117-A R2 PARAMETER-TABLE ALGEBRAIC PARITY (126/126)
# ==============================================================================

def test_t1_anchors_and_126_cell_algebra() -> Dict[str, Any]:
    anchors = verify_immutable_anchors()
    assert anchors["passed"], f"Anchor mismatch: {anchors['mismatches']}"
    assert anchors["verified_count"] == 16
    assert KILL_SWITCH_THRESHOLDS["KS_3_major_dam_storage_acre_ft"] == 50.0
    assert T0_MAX_GETS_PER_SITE == 20 and T0_MAX_GETS_TOTAL == 160

    assert SCALING_REFERENCE_ANCHOR["label"] == "CP116 FV-P1..P3 3-seed mean"
    assert HTTP_MAX_REDIRECT_HOPS == 1
    expected_hosts = {
        "waterservices.usgs.gov",
        "api.water.usgs.gov",
        "hydro.nationalmap.gov",
        "index.nationalmap.gov",
        "tnmaccess.nationalmap.gov",
        "nid.sec.usace.army.mil",
        "www.mrlc.gov",
        "api.epa.gov",
        "prd-tnm.s3.amazonaws.com",
        "elevation.nationalmap.gov",
    }
    assert set(ALL_AUTHORIZED_FEDERAL_HOSTS) == expected_hosts
    assert set(AUTHORIZED_FEDERAL_HOSTS) == expected_hosts
    assert get_site_by_id("S5")["backup"]["usgs_site_no"] == "01627400"
    # R10: S6 & S6-B locked to official USGS NWIS gages while preserving exact L4_PASSIVE_SHALE_CLAST & Lake Winona guard!
    s6_site = get_site_by_id("S6")
    assert s6_site["slug"] == "south_alum_creek_ar"
    assert s6_site["primary"]["outlet_mode"] == "USGS_GAGE" and s6_site["primary"]["usgs_site_no"] == "07362579"
    assert abs(s6_site["primary"]["est_area_km2"] - 13.75) < 1e-6
    assert "Lake Winona" in s6_site["primary"]["exclude_waterbody_names"]
    assert s6_site["primary"]["rule_sub_d0"] is None
    assert s6_site["backup"]["slug"] == "jack_creek_ar"
    assert s6_site["backup"]["outlet_mode"] == "USGS_GAGE" and s6_site["backup"]["usgs_site_no"] == "07250974"
    assert abs(s6_site["backup"]["est_area_km2"] - 17.87) < 1e-6
    assert s6_site["backup"]["rule_sub_d0"] is None

    rule_cands = {c["candidate_id"]: c for c in get_rule_sub_d0_candidates()}
    assert set(rule_cands.keys()) == {"S4-B", "S7"}
    assert rule_cands["S7"]["rule_sub_d0"]["min_stream_order"] == 3
    assert rule_cands["S4-B"]["rule_sub_d0"]["min_stream_order"] == 3

    cells_checked = 0
    for entry in SITE_ROSTER:
        sid = entry["site_id"]
        prim = entry["primary"]
        exp = R2_TABLE_33B_EXPECTED[sid]
        p = compute_regime_p_parameters(
            prim["LithClass"],
            prim["ClimateClass"],
            prim["U_lit_mm_yr"],
            prim["est_relief_basin_m"],
            prim["est_relief_sub_m"],
        )
        checks = [
            ("U_lit", p["U_lit_mm_yr"], exp["U_lit"], 1e-6),
            ("lam", p["lambda_eff"], exp["lam"], 5e-4),
            ("T2_Myr", p["T2_T_Myr"], exp["T2_Myr"], 1e-2),
            ("dt2_yr", p["T2_dt_yr"], exp["dt2_yr"], 0.1),
            ("UT2_m", p["T2_UT_m"], exp["UT2_m"], 0.6),
            ("UT2_xRbas", p["T2_UT_over_R_basin"], exp["UT2_xRbas"], 0.01),
            ("UT2_xRsub", p["T2_UT_over_R_sub"], exp["UT2_xRsub"], 0.01),
            ("pred_R_sub1", p["T2_pred_R_sub1_m"], exp["pred_R_sub1"], 0.1),
            ("pred_k_sn", p["T2_pred_k_sn_m"], exp["pred_k_sn"], 0.1),
            ("D2_dt_ref", p["T2_D_dt_over_ref"], exp["D2_dt_ref"], 0.01),
            ("UD_ref", p["T2_U_over_D_ratio"], exp["UD_ref"], 0.01),
            ("S_roer", p["T2_S_roer_125m"], exp["S_roer"], 0.001),
            ("T1_kyr", p["T1_T_kyr"], exp["T1_kyr"], 0.1),
            ("UT1_m", p["T1_UT_m"], exp["UT1_m"], 0.1),
        ]
        for cname, got, want, tol in checks:
            assert abs(got - want) <= tol, f"{sid}.{cname}: got={got}, expected={want}, tol={tol}"
            cells_checked += 1
        assert abs(p["T1_k_sn_eq_m"] - exp["ksn1"]) <= 0.1
        assert abs(p["T1_d_adv_1km2_m"] - 1500.0) <= 1e-9
        assert abs(p["T2_K_s"] / p["T2_K_r"] - 1.80) <= 1e-12
        assert p["T2_UT_over_R_basin"] >= 1.36
        assert p["T2_UT_over_R_sub"] >= 2.307 and round(p["T2_UT_over_R_sub"], 2) >= 2.31
        assert 0.84 <= p["T2_D_dt_over_ref"] <= 1.35 and 0.85 <= round(p["T2_D_dt_over_ref"], 2) <= 1.35

    assert cells_checked == 126
    return {"anchors_verified": anchors["verified_count"], "table_cells_verified": cells_checked}


# ==============================================================================
# T2: KRUGER 6TH-ORDER NAD83 EPSG:4269 <-> EPSG:269xx PRECISION
# ==============================================================================

def _exact_grs80_meridian_arc_m(lat_deg: float) -> float:
    a = 6378137.0
    f = 1.0 / 298.257222101
    e2 = f * (2.0 - f)
    phi = math.radians(lat_deg)
    n = 1024
    h = phi / n
    s = 0.0
    for i in range(n + 1):
        t = i * h
        w = 1.0 if (i == 0 or i == n) else (4.0 if i % 2 == 1 else 2.0)
        st = math.sin(t)
        s += w * a * (1.0 - e2) / ((1.0 - e2 * st * st) ** 1.5)
    return s * h / 3.0


def test_t2_kruger_tm_precision() -> Dict[str, Any]:
    conus_pts = [
        (39.72956555, -123.643883, 10),
        (45.50500000, -122.025000, 10),
        (35.46000000, -83.420000, 17),
        (38.64500000, -83.215000, 17),
        (40.37100000, -77.402000, 18),
        (34.81000000, -92.900000, 15),
        (33.28000000, -108.620000, 12),
        (39.20000000, -114.680000, 11),
        (37.41500000, -78.635000, 17),
        (40.50000000, -105.000000, 13),
        (38.00000000, -98.500000, 14),
        (36.00000000, -86.500000, 16),
    ]
    max_rt_err_m = 0.0
    for lat, lon, zone in conus_pts:
        e, n = latlon_to_utm_nad83(lat, lon, zone)
        lat2, lon2 = utm_to_latlon_nad83(e, n, zone)
        e2, n2 = latlon_to_utm_nad83(lat2, lon2, zone)
        err = math.hypot(e2 - e, n2 - n)
        max_rt_err_m = max(max_rt_err_m, err)
        assert err < 1.0e-8

    max_meridian_err_m = 0.0
    for lat_test in (0.0, 15.0, 30.0, 39.72956555, 45.0, 60.0):
        e_cm, n_cm = latlon_to_utm_nad83(lat_test, -105.0, 13)
        n_exact = 0.9996 * _exact_grs80_meridian_arc_m(lat_test)
        err_cm = math.hypot(e_cm - 500000.0, n_cm - n_exact)
        max_meridian_err_m = max(max_meridian_err_m, err_cm)
        assert err_cm < 1.0e-4

    def _snyder_usgs_tm_grs80(lat_d: float, lon_d: float, zone_n: int) -> Tuple[float, float]:
        a = 6378137.0
        f = 1.0 / 298.257222101
        e2 = f * (2.0 - f)
        ep2 = e2 / (1.0 - e2)
        k0 = 0.9996
        phi = math.radians(lat_d)
        lam0 = math.radians(-183.0 + 6.0 * zone_n)
        dl = math.radians(lon_d) - lam0
        sphi, cphi, tphi = math.sin(phi), math.cos(phi), math.tan(phi)
        N = a / math.sqrt(1.0 - e2 * sphi * sphi)
        T = tphi * tphi
        C = ep2 * cphi * cphi
        A = dl * cphi
        M = _exact_grs80_meridian_arc_m(lat_d)
        e_val = 500000.0 + k0 * N * (
            A
            + (1.0 - T + C) * (A ** 3) / 6.0
            + (5.0 - 18.0 * T + T * T + 72.0 * C - 58.0 * ep2) * (A ** 5) / 120.0
            + (61.0 - 479.0 * T + 179.0 * T * T - T ** 3) * (A ** 7) / 5040.0
        )
        n_val = k0 * (
            M
            + N * tphi * (
                (A ** 2) / 2.0
                + (5.0 - T + 9.0 * C + 4.0 * C * C) * (A ** 4) / 24.0
                + (61.0 - 58.0 * T + T * T + 600.0 * C - 330.0 * ep2) * (A ** 6) / 720.0
                + (1385.0 - 3111.0 * T + 543.0 * T * T - T ** 3) * (A ** 8) / 40320.0
            )
        )
        return e_val, n_val

    max_snyder_err_m = 0.0
    for lat, lon, zone in conus_pts:
        ek, nk = latlon_to_utm_nad83(lat, lon, zone)
        es, ns = _snyder_usgs_tm_grs80(lat, lon, zone)
        err_s = math.hypot(ek - es, nk - ns)
        max_snyder_err_m = max(max_snyder_err_m, err_s)
        assert err_s < 1.0e-4

    lat_cr, lon_cr, z_cr = 45.0, -120.0, 10
    eps = 1.0e-6
    e_p, n_p = latlon_to_utm_nad83(lat_cr, lon_cr + math.degrees(eps), z_cr)
    e_m, n_m = latlon_to_utm_nad83(lat_cr, lon_cr - math.degrees(eps), z_cr)
    dE_dlam = (e_p - e_m) / (2.0 * eps)
    dN_dlam = (n_p - n_m) / (2.0 * eps)
    f_g = 1.0 / 298.257222101
    e2_g = f_g * (2.0 - f_g)
    phi0 = math.radians(lat_cr)
    dpsi_dphi = (1.0 - e2_g) / (math.cos(phi0) * (1.0 - e2_g * math.sin(phi0) ** 2))
    dphi = eps / dpsi_dphi
    e_np, n_np = latlon_to_utm_nad83(lat_cr + math.degrees(dphi), lon_cr, z_cr)
    e_nm, n_nm = latlon_to_utm_nad83(lat_cr - math.degrees(dphi), lon_cr, z_cr)
    dE_dpsi = (e_np - e_nm) / (2.0 * eps)
    dN_dpsi = (n_np - n_nm) / (2.0 * eps)
    cr_rel = (abs(dN_dpsi - dE_dlam) + abs(dE_dpsi + dN_dlam)) / math.hypot(dE_dlam, dN_dlam)
    assert cr_rel < 1.0e-9

    e_s1, n_s1 = latlon_to_utm_nad83(39.72956555, -123.643883, 10)
    err_s1 = math.hypot(e_s1 - 444821.922, n_s1 - 4397940.515)
    assert err_s1 < 1.0e-3
    assert utm_areal_distortion_pct(39.72956555, -123.643883, 10) < 0.10

    return {
        "max_roundtrip_err_m": max_rt_err_m,
        "max_meridian_elliptic_err_m": max_meridian_err_m,
        "max_snyder_cross_err_m": max_snyder_err_m,
        "cauchy_riemann_rel_err": cr_rel,
        "att105d2_anchor_err_m": err_s1,
    }


# ==============================================================================
# T3: SYNTHETIC GEOTIFF/COG, HTTP-RANGE STREAMER, 1025 PARITY, 2x2 SEAM & PATH B
# ==============================================================================

def test_t3_synthetic_tiff_cog_seam_and_path_b() -> Dict[str, Any]:
    h, w = 96, 96
    yy, xx = np.mgrid[0:h, 0:w]
    arr_f32 = (500.0 + 1.25 * yy + 0.75 * xx).astype(np.float32)
    arr_f32[10:14, 20:24] = np.float32(-9999.0)

    tif_lzw_p3 = build_synthetic_geotiff_bytes(
        arr_f32, x_tie=-115.0, y_tie=39.0, sx=0.001, sy=0.001,
        tiled=True, tile_w=32, tile_h=32, compression=5, predictor=3, bigtiff=False, endian="<",
    )
    url_a = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/test/lzw_p3.tif"
    client_a = BoundedFederalHttpClient(stage="T1", transport=make_range_mock_transport({url_a: tif_lzw_p3}))
    reader_a = HttpRangeCogReader(client_a, url_a, site_id="SYN_A", initial_window_bytes=2048)
    ifd_a = parse_tiff_ifd_from_reader(reader_a)
    dec_a = decode_tiff_window_float64(reader_a, ifd_a, 32, 64, 32, 64)
    assert float(np.max(np.abs(dec_a - arr_f32[32:64, 32:64]))) < 1.0e-6
    assert client_a.total_bytes < len(tif_lzw_p3)
    dec_nd = decode_tiff_window_float64(reader_a, ifd_a, 8, 16, 18, 26)
    assert int(np.sum(np.isnan(dec_nd))) == 16

    for endian in ("<", ">"):
        tif_bt = build_synthetic_geotiff_bytes(
            arr_f32, x_tie=-115.0, y_tie=39.0, sx=0.001, sy=0.001,
            tiled=True, tile_w=32, tile_h=32, compression=8, predictor=3, bigtiff=True, endian=endian,
        )
        r_bt = StreamRangeReader(io.BytesIO(tif_bt))
        ifd_bt = parse_tiff_ifd_from_reader(r_bt)
        assert ifd_bt["is_bigtiff"] is True and ifd_bt["endian"] == endian
        dec_bt = decode_tiff_window_float64(r_bt, ifd_bt, 32, 96, 32, 96)
        assert float(np.max(np.abs(dec_bt - arr_f32[32:96, 32:96]))) < 1.0e-6

    arr_i16 = (1000 + 2 * yy + 3 * xx).astype(np.int16)
    tif_i16 = build_synthetic_geotiff_bytes(
        arr_i16, x_tie=-115.0, y_tie=39.0, sx=0.001, sy=0.001,
        tiled=False, tile_h=16, compression=8, predictor=2, bigtiff=False, gdal_nodata=-32768.0,
    )
    r_i16 = StreamRangeReader(io.BytesIO(tif_i16))
    dec_i16 = decode_tiff_window_float64(r_i16, parse_tiff_ifd_from_reader(r_i16), 0, h, 0, w)
    assert float(np.max(np.abs(dec_i16 - arr_i16.astype(np.float64)))) == 0.0

    # GTRasterTypeGeoKey=1025 parity
    sx_deg = 1.0 / 3600.0
    sy_deg = sx_deg
    gw, gh = 64, 64
    lon_ul_area, lat_ul_area = -115.01, 39.01
    cols_c = lon_ul_area + (np.arange(gw) + 0.5) * sx_deg
    rows_c = lat_ul_area - (np.arange(gh) + 0.5) * sy_deg
    lg, bg = np.meshgrid(cols_c, rows_c)
    z_ramp = (700.0 + 1000.0 * (lg + 115.0) + 1500.0 * (bg - 39.0)).astype(np.float32)

    tif_area = build_synthetic_geotiff_bytes(
        z_ramp, x_tie=lon_ul_area, y_tie=lat_ul_area, sx=sx_deg, sy=sy_deg,
        tiled=True, tile_w=32, tile_h=32, compression=8, predictor=3, raster_type_1025=1,
    )
    tif_point = build_synthetic_geotiff_bytes(
        z_ramp, x_tie=lon_ul_area + 0.5 * sx_deg, y_tie=lat_ul_area - 0.5 * sy_deg, sx=sx_deg, sy=sy_deg,
        tiled=True, tile_w=32, tile_h=32, compression=8, predictor=3, raster_type_1025=2,
    )
    e0, n0 = latlon_to_utm_nad83(39.002, -115.002, 11)
    e_min_t = math.floor(e0 / 25.0) * 25.0 - 200.0
    n_min_t = math.floor(n0 / 25.0) * 25.0 - 200.0
    roi_1025 = {"E_min": e_min_t, "E_max": e_min_t + 400.0, "N_min": n_min_t, "N_max": n_min_t + 400.0}
    res_area = mosaic_and_resample_cogs_to_utm25m([("area", StreamRangeReader(io.BytesIO(tif_area)))], roi_1025, 11)
    res_point = mosaic_and_resample_cogs_to_utm25m([("point", StreamRangeReader(io.BytesIO(tif_point)))], roi_1025, 11)
    diff_1025 = float(np.max(np.abs(res_area["obsH_25m"] - res_point["obsH_25m"])))
    assert diff_1025 < 1.0e-12

    # 2x2 1-degree seam 4-tile COG mosaic
    px_d = 0.00025
    nt = 88
    tile_defs = [
        ("n39w116_SW", -115.02 - 4 * px_d, 39.0 + 4 * px_d),
        ("n39w115_SE", -115.00 - 4 * px_d, 39.0 + 4 * px_d),
        ("n40w116_NW", -115.02 - 4 * px_d, 39.02 + 4 * px_d),
        ("n40w115_NE", -115.00 - 4 * px_d, 39.02 + 4 * px_d),
    ]
    seam_files: Dict[str, bytes] = {}
    seam_urls: List[Tuple[str, str]] = []
    for tname, x0_t, y0_t in tile_defs:
        lon_c = x0_t + (np.arange(nt) + 0.5) * px_d
        lat_c = y0_t - (np.arange(nt) + 0.5) * px_d
        lg2, bg2 = np.meshgrid(lon_c, lat_c)
        z_t = (1234.5 + 800.0 * (lg2 + 115.0) + 1200.0 * (bg2 - 39.0)).astype(np.float32)
        blob = build_synthetic_geotiff_bytes(
            z_t, x_tie=x0_t, y_tie=y0_t, sx=px_d, sy=px_d,
            tiled=True, tile_w=32, tile_h=32, compression=5, predictor=3, raster_type_1025=1,
        )
        u = f"https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/{tname}/USGS_13_{tname}.tif"
        seam_files[u] = blob
        seam_urls.append((tname, u))

    e_seam, n_seam = latlon_to_utm_nad83(39.0, -115.0, 11)
    es0 = math.floor((e_seam - 450.0) / 25.0) * 25.0
    ns0 = math.floor((n_seam - 450.0) / 25.0) * 25.0
    roi_seam = {"E_min": es0, "E_max": es0 + 900.0, "N_min": ns0, "N_max": ns0 + 900.0}

    client_seam = BoundedFederalHttpClient(stage="T1", transport=make_range_mock_transport(seam_files))
    readers_seam = [
        (tname, HttpRangeCogReader(client_seam, u, site_id="SEAM4", initial_window_bytes=2048))
        for tname, u in seam_urls
    ]
    res_seam = mosaic_and_resample_cogs_to_utm25m(readers_seam, roi_seam, 11)
    assert len(res_seam["tiles_used"]) == 4 and res_seam["n_nodata_roi"] == 0
    assert res_seam["mean_conservation_err_m"] < 0.05

    # Path B 10m -> 25m 5m-GCD exact overlap weights + unlink
    roi_b = {"E_min": 500000.0, "E_max": 500100.0, "N_min": 4000000.0, "N_max": 4000100.0}
    arr_10m = np.arange(100, dtype=np.float32).reshape(10, 10) + 300.0
    tif_10m = build_synthetic_geotiff_bytes(
        arr_10m, x_tie=500000.0, y_tie=4000100.0, sx=10.0, sy=10.0,
        tiled=False, tile_h=5, compression=1, predictor=1, model_type_1024=1, crs_key_id=3072, crs_epsg=26911,
    )
    client_b = BoundedFederalHttpClient(
        stage="T1",
        transport=lambda m, u, h, t: MockHTTPResponse(200, tif_10m, {"Content-Length": str(len(tif_10m))}),
    )
    tmp_b = Path(tempfile.mkdtemp(prefix="cp117b_t3_pathb_"))
    try:
        res_b = fetch_and_resample_imageserver_utm25m(client_b, "PATHB_TEST", roi_b, 11, tmp_b)
        w_vec = np.array([2.0, 2.0, 1.0]) / 5.0
        expected_cell_00 = float(w_vec @ arr_10m[[9, 8, 7], :][:, [0, 1, 2]].astype(np.float64) @ w_vec)
        path_b_err = abs(float(res_b["obsH_25m"][0, 0]) - expected_cell_00)
        assert path_b_err < 1.0e-12
        assert list(tmp_b.glob("*.tif")) == []
    finally:
        shutil.rmtree(tmp_b, ignore_errors=True)

    return {
        "lzw_p3_range_bytes": client_a.total_bytes,
        "pixel_area_vs_point_diff_m": diff_1025,
        "seam4_tiles_used": len(res_seam["tiles_used"]),
        "path_b_gcd_err_m": path_b_err,
    }


# ==============================================================================
# T4: BoundedFederalHttpClient SECURITY, SINGLE-HOP REDIRECT, WIRE-BYTE & UNLINK
# ==============================================================================

def test_t4_http_security_budget_and_unlink_guards() -> Dict[str, Any]:
    checks_passed = 0

    def _expect_exc(fn: Callable[[], Any], exc_type: type) -> None:
        nonlocal checks_passed
        try:
            fn()
        except exc_type:
            checks_passed += 1
            return
        raise AssertionError(f"Expected {exc_type.__name__}, but call succeeded")

    c_t0 = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"ok"))
    _expect_exc(lambda: c_t0.get("https://example.com/data.json"), HttpGuardError)
    _expect_exc(lambda: c_t0.get("https://mrdata.usgs.gov/geology/state/"), HttpGuardError)
    _expect_exc(lambda: c_t0.get("http://waterservices.usgs.gov/nwis/site/"), HttpGuardError)
    _expect_exc(lambda: c_t0.get("https://prd-tnm.s3.amazonaws.com/StagedProducts/test.tif"), HttpGuardError)
    # T0 allows ImageServer?f=json metadata ONLY, blocks exportImage!
    _expect_exc(
        lambda: c_t0.get("https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?size=100,100"),
        HttpGuardError,
    )
    r_meta = c_t0.get("https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer?f=json")
    assert r_meta.status_code == 200
    checks_passed += 1
    r_head = c_t0.head("https://prd-tnm.s3.amazonaws.com/StagedProducts/test.tif")
    assert r_head.status_code == 200 and len(r_head.content) == 0
    checks_passed += 1

    c_bin = BoundedFederalHttpClient(
        stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"II*\x00" + b"\x00" * 64)
    )
    _expect_exc(lambda: c_bin.get("https://api.water.usgs.gov/nldi/linked-data/test"), HttpGuardError)

    c_t1 = BoundedFederalHttpClient(stage="T1", transport=lambda m, u, h, t: MockHTTPResponse(200, b"x"))
    _expect_exc(lambda: c_t1.get("https://prd-tnm.s3.amazonaws.com/StagedProducts/tile.tif"), HttpGuardError)
    _expect_exc(
        lambda: c_t1.get(
            "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?size=4001,100"
        ),
        HttpGuardError,
    )

    # Redirect guards (H6: default max_redirects == 1!)
    c_re1 = BoundedFederalHttpClient(
        stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(302, b"", {"Location": "https://evil.example.org/steal"})
    )
    _expect_exc(lambda: c_re1.get("https://waterservices.usgs.gov/nwis/site/"), HttpGuardError)

    c_re2 = BoundedFederalHttpClient(
        stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(301, b"", {"Location": "http://waterservices.usgs.gov/nwis/site/"})
    )
    _expect_exc(lambda: c_re2.get("https://waterservices.usgs.gov/nwis/site/"), HttpGuardError)

    hop_state = {"n": 0}

    def _redir_1hop(m: str, u: str, h: Dict[str, str], t: float) -> MockHTTPResponse:
        hop_state["n"] += 1
        if hop_state["n"] == 1:
            return MockHTTPResponse(302, b"", {"Location": "https://api.water.usgs.gov/nldi/ok"})
        return MockHTTPResponse(200, b'{"ok":true}', {"Content-Length": "11"})

    c_re_ok = BoundedFederalHttpClient(stage="T0", transport=_redir_1hop)
    r_ok = c_re_ok.get("https://waterservices.usgs.gov/nwis/site/")
    assert r_ok.status_code == 200 and len(r_ok.redirect_chain) == 1
    checks_passed += 1

    # Content-Length immediate reject (0 body read)
    body_read_flag = {"iterated": False}

    class _SpyResponse(MockHTTPResponse):
        def iter_content(self, chunk_size: int = 65536) -> Iterable[bytes]:
            body_read_flag["iterated"] = True
            return super().iter_content(chunk_size)

    c_cl = BoundedFederalHttpClient(
        stage="T0",
        max_bytes_per_request=100,
        transport=lambda m, u, h, t: _SpyResponse(200, b"a" * 200, {"Content-Length": "200"}),
    )
    _expect_exc(lambda: c_cl.get("https://waterservices.usgs.gov/nwis/site/"), HttpBudgetExceededError)
    assert body_read_flag["iterated"] is False
    checks_passed += 1

    # H3: Streaming overflow MUST permanently charge actual wire bytes received!
    c_str = BoundedFederalHttpClient(
        stage="T0",
        max_total_bytes=1024,
        max_bytes_per_site=1024,
        max_bytes_per_request=1024,
        transport=lambda m, u, h, t: MockHTTPResponse(200, b"z" * 4096, {}, chunk_size=512),
    )
    _expect_exc(lambda: c_str.get("https://waterservices.usgs.gov/nwis/site/", site_id="S2"), HttpBudgetExceededError)
    assert c_str.total_bytes == 1536 and c_str.site_bytes["S2"] == 1536
    assert len(c_str.ledger) == 1 and c_str.ledger[0]["bytes_received"] == 1536
    checks_passed += 1

    # Unconditional transient .tif unlink on both success and exception
    tmp_u = Path(tempfile.mkdtemp(prefix="cp117b_t4_unlink_"))
    try:
        with transient_tif_context(tmp_u) as p1:
            p1.write_bytes(b"transient")
        assert not p1.exists()
        checks_passed += 1
        try:
            with transient_tif_context(tmp_u) as p2:
                p2.write_bytes(b"transient_fail")
                raise RuntimeError("simulated decode failure")
        except RuntimeError:
            pass
        assert not p2.exists() and list(tmp_u.glob("*.tif")) == []
        checks_passed += 1
    finally:
        shutil.rmtree(tmp_u, ignore_errors=True)

    return {"security_and_budget_checks_passed": checks_passed}


# ==============================================================================
# T5: REAL FROZEN att105d2 ELDER CREEK END-TO-END HYDROLOGY, M_SUB_MATCH & IC400
# ==============================================================================

def test_t5_real_att105d2_elder_creek_end_to_end() -> Dict[str, Any]:
    npz_path = resolve_phase3_path(
        "v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_obsH_25m_frozen.npz"
    )
    with np.load(npz_path, allow_pickle=False) as z:
        obsH = np.ascontiguousarray(z["obsH_25m"], dtype=np.float64)
        m_basin_ref = np.ascontiguousarray(z["M_BASIN"], dtype=bool)
        outlet_ref = tuple(int(v) for v in z["outlet_rc"].tolist())
        b = [float(v) for v in z["roi_utm_bounds"].tolist()]
        utm_bounds = {"E_min": b[0], "E_max": b[1], "N_min": b[2], "N_max": b[3]}

    delin = delineate_closed_watershed(obsH, utm_bounds, 444821.922, 4397940.515, 16.8349, dx_m=25.0)
    assert delin["outlet_rc"] == outlet_ref == (220, 45)
    assert np.array_equal(delin["M_BASIN"], m_basin_ref)
    assert delin["metrics"]["n_basin_cells"] == 27033
    assert delin["gate_c1_all_passed"] is True and delin["gate_c1_failed_checks"] == []

    sub = extract_m_sub_match(obsH, delin["M_BASIN"], delin["d8"], dx_m=25.0, donors=delin["donors"])
    assert sub["n_subcatchments"] == 2 and sub["sub_match_fallback"] is False
    assert int(np.sum(sub["masks"][0] & sub["masks"][1])) == 0
    s0, s1 = sub["subcatchments"][0], sub["subcatchments"][1]
    assert s0["outlet_rc"] == [167, 182] and abs(s0["area_km2"] - 5.058125) < 1e-3
    assert s1["outlet_rc"] == [168, 183] and abs(s1["area_km2"] - 3.595625) < 1e-3

    ic = build_ic400_and_ic_bc(obsH, dx_m=25.0)
    assert np.array_equal(ic["IC_BC"][0, :], obsH[0, :])
    assert np.array_equal(ic["IC_BC"][delin["M_BASIN"]], ic["IC400"][delin["M_BASIN"]])

    morph = compute_morphometric_summary(obsH, delin["d8"], delin["M_BASIN"], sub, ic["IC400"], dx_m=25.0)
    mb = morph["M_BASIN"]

    tmp_p = Path(tempfile.mkdtemp(prefix="cp117b_t5_png_"))
    try:
        s1_t0_rec = build_offline_s1_verified_entry(SITE_ROSTER[0])
        s1_man, s1_card = freeze_s1_offline(s1_t0_rec, tmp_p / "frozen_dems")
        assert s1_man["http_bytes_fetched"] == 0
        # R7 compact lossless CP117-A R2 L291 schema assertions on S1
        assert s1_man["npz_bytes"] <= int(1.25 * 1024 * 1024), f"S1 compact npz too large: {s1_man['npz_bytes']} B"
        s1_npz_file = tmp_p / "frozen_dems" / s1_man["npz_filename"]
        with np.load(s1_npz_file, allow_pickle=False) as zf:
            expected_keys = {
                "obsH_25m", "IC_BC", "A_d8_cells", "M_BASIN", "M_SUB_MATCH_UNION",
                "M_SUB_MATCH_LABELS", "M_SUB_MATCH_OUTLETS_RC", "OBS_DD_CH", "OBS_MAIN_CH",
                "outlet_rc", "z_outlet_m", "roi_utm_bounds", "grid_dx_m", "utm_zone",
                "horizontal_crs", "vertical_datum", "grid_origin",
            }
            assert set(zf.keys()) == expected_keys, f"Unexpected NPZ keys: {sorted(zf.keys())}"
            assert "IC400" not in zf and "A_d8_km2" not in zf
            assert zf["obsH_25m"].dtype == np.float64 and zf["IC_BC"].dtype == np.float64
            assert zf["A_d8_cells"].dtype == np.int32
            dx_f = float(zf["grid_dx_m"].ravel()[0])
            rec_a_km2 = zf["A_d8_cells"].astype(np.float64) * (dx_f * dx_f / 1.0e6)
            a_rec_err_km2 = float(np.max(np.abs(rec_a_km2 - delin["A_d8_km2"])))
            assert a_rec_err_km2 < 1.0e-14, f"A_d8_cells recovery error {a_rec_err_km2} >= 1e-14 km^2"
            cp108c_path = resolve_phase3_path("v9_8_cp108c_elder_creek_outlet_boundary/cp108c_frozen_inputs.npz")
            with np.load(cp108c_path, allow_pickle=False) as z108:
                ic_bc_parity_err_m = float(np.max(np.abs(zf["IC_BC"] - z108["IC_BC"])))
            assert ic_bc_parity_err_m == 0.0, f"IC_BC parity mismatch vs cp108c: {ic_bc_parity_err_m}"

        # R7 synthetic S3-sized (507x319 = 161,733-cell) realistic DEM NPZ budget proof (<= 3.00 MiB!)
        rng = np.random.default_rng(11707)
        ny_s3, nx_s3 = 507, 319
        yy_s3, xx_s3 = np.meshgrid(np.linspace(0.0, 1.0, ny_s3), np.linspace(0.0, 1.0, nx_s3), indexing="ij")
        syn_obs = 600.0 + 1100.0 * (0.6 * yy_s3 + 0.4 * np.abs(xx_s3 - 0.5)) + rng.normal(0.0, 12.0, size=(ny_s3, nx_s3))
        syn_ic = build_ic400_and_ic_bc(syn_obs, dx_m=25.0)
        syn_cells = rng.integers(1, 60000, size=(ny_s3, nx_s3), dtype=np.int32)
        syn_delin = {
            "A_d8_m2": syn_cells.astype(np.float64) * 625.0,
            "M_BASIN": np.ones((ny_s3, nx_s3), dtype=bool),
            "OBS_DD_CH": syn_cells >= 160,
            "OBS_MAIN_CH": syn_cells >= 400,
            "outlet_rc": (10, 150),
            "z_outlet_m": float(syn_obs[10, 150]),
        }
        syn_sub = {
            "union_mask": np.zeros((ny_s3, nx_s3), dtype=bool),
            "labels": np.zeros((ny_s3, nx_s3), dtype=np.int8),
            "outlets_rc": np.zeros((0, 2), dtype=np.int64),
        }
        _, s3_syn_npz_bytes = _package_site_npz(
            tmp_p / "frozen_dems" / "S3_synthetic_507x319_25m_frozen.npz",
            obsH_25m=syn_obs,
            ic_bundle=syn_ic,
            delin=syn_delin,
            sub_match=syn_sub,
            utm_bounds={"E_min": 0.0, "E_max": nx_s3 * 25.0, "N_min": 0.0, "N_max": ny_s3 * 25.0},
            utm_zone=17,
            horizontal_crs="EPSG:26917",
            vertical_datum="NAVD88",
            dx_m=25.0,
        )
        assert s3_syn_npz_bytes <= 3 * 1024 * 1024, f"507x319 compact NPZ exceeded 3 MiB: {s3_syn_npz_bytes}"

        # R7 compatibility check: cleanly verifies frozen R6 9/9 Gate-9S-T0 roster without re-running T0!
        r6_roster_path = resolve_phase3_path("v10_7_cp117b_r6_9site_dem_intake/results_t0/t0_verified_9site_roster.json")
        r6_roster = load_and_verify_t0_roster(r6_roster_path)
        assert r6_roster["gate_t0_passed"] is True and r6_roster["n_verified"] == 9
        assert r6_roster["roster_sha256"] == "e0008c15cc3e8c35e0266c1a7ce71bc32414f90b25d540250a32b277dac5b11d"

        cards_9 = [{**s1_card, "site_id": f"S{i}", "split_group": "DEV-3" if i in (1, 4, 8) else "HOLDOUT-6"} for i in range(1, 10)]
        png_res = render_9site_overview_png(cards_9, tmp_p / "test_3x3.png")
        assert (tmp_p / "test_3x3.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
        assert png_res["bytes"] <= 4 * 1024 * 1024
        png_bytes = png_res["bytes"]
        s1_npz_bytes = s1_man["npz_bytes"]
    finally:
        shutil.rmtree(tmp_p, ignore_errors=True)

    return {
        "basin_cells": delin["metrics"]["n_basin_cells"],
        "gate_c1_passed": delin["gate_c1_all_passed"],
        "m_sub_match_areas_km2": [round(s0["area_km2"], 3), round(s1["area_km2"], 3)],
        "R_basin_m": round(mb["R_basin_m"], 2),
        "s1_frozen_npz_bytes": s1_npz_bytes,
        "a_d8_cells_rec_err_km2": a_rec_err_km2,
        "ic_bc_parity_err_m": ic_bc_parity_err_m,
        "s3_507x319_compact_npz_bytes": s3_syn_npz_bytes,
        "r6_t0_roster_verified": True,
        "overview_png_bytes": png_bytes,
    }


# ==============================================================================
# T6: RULE-SUB-D0 PRECEDENCE/TIE-BREAK & KS-1..KS-5b KILL-SWITCH / BACKUP TESTS
# ==============================================================================

def test_t6_rule_sub_d0_and_kill_switches() -> Dict[str, Any]:
    rule_s6 = {
        "parent_mainstem_gnis_name": "Alum Creek",
        "target_da_min_km2": 10.0,
        "target_da_max_km2": 35.0,
        "min_stream_order": 3,
        "huc12_scope": ["080402030201"],
    }
    reaches_1 = [
        {"GNIS_Name": "Big Tributary", "TotDASqKm": 34.0, "NHDPlusID": 100, "ToNode": 1, "StreamOrde": 3, "reachcode": "08040203000100", "to_node_lat": 34.8, "to_node_lon": -92.9, "in_huc12_scope": True},
        {"GNIS_Name": "Alum Creek", "TotDASqKm": 24.5, "NHDPlusID": 5002, "ToNode": 2, "StreamOrde": 3, "reachcode": "08040203000200", "to_node_lat": 34.81, "to_node_lon": -92.91, "in_huc12_scope": True},
        {"GNIS_Name": "Alum Creek", "TotDASqKm": 24.5, "NHDPlusID": 5001, "ToNode": 3, "StreamOrde": 3, "reachcode": "08040203000300", "to_node_lat": 34.82, "to_node_lon": -92.92, "in_huc12_scope": True},
        {"GNIS_Name": "Alum Creek", "TotDASqKm": 33.0, "NHDPlusID": 10, "ToNode": 4, "StreamOrde": 3, "reachcode": "08040203000400", "to_node_lat": 34.79, "to_node_lon": -92.85, "in_huc12_scope": True, "excluded_by_waterbody": True},
    ]
    r1 = evaluate_rule_sub_d0(reaches_1, rule_s6)
    assert r1["qualified"] is True and r1["precedence_used"] == "PRECEDENCE_1_PARENT_MAINSTEM"
    assert r1["selected"]["NHDPlusID"] == 5001 and r1["selected"]["ToNode"] == 3

    reaches_2 = [
        {"GNIS_Name": "Clear Fork", "TotDASqKm": 21.0, "NHDPlusID": 900, "ToNode": 6, "StreamOrde": 3, "reachcode": "08040203000500", "to_node_lat": 34.8, "to_node_lon": -92.9, "in_huc12_scope": True},
    ]
    r2 = evaluate_rule_sub_d0(reaches_2, rule_s6)
    assert r2["qualified"] is True and r2["precedence_used"] == "PRECEDENCE_2_NAMED_TRIBUTARY_FALLBACK"

    def _clean_ev(cand: Mapping[str, Any], overrides: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        ev = {
            "ks1_lock_ok": True,
            "datum": "NAD83",
            "outlet_lat": 38.0,
            "outlet_lon": -85.0,
            "outlet_utm_e_m": 500000.0,
            "outlet_utm_n_m": 4200000.0,
            "utm_zone": int(cand["utm_zone"]),
            "utm_bounds_750m": {"E_min": 495000.0, "E_max": 505000.0, "N_min": 4195000.0, "N_max": 4205000.0},
            "proj_err_m": 0.01,
            "area_pub_km2": float(cand["est_area_km2"]),
            "streamcat_valid": True,
            "streamcat_dam_verified": True,
            "damdensws": 0.0,
            "nabd_densws": 0.0,
            "damnrmstorws": 0.0,
            "damnidstorws": 0.0,
            "est_n_dams": 0.0,
            "est_nabd_dams": 0.0,
            "upstream_max_storage_acre_ft": 0.0,
            "waterbody_verified": True,
            "upstream_reservoir_count": 0,
            "excluded_waterbody_hits": 0,
            "urban_pct": 1.5,
            "total_ag_pct": 4.0,
            "glacial_pct": 0.0,
            "ks5a_verified": True,
            "karst_pct": 0.0,
            "ks5b_verified": True,
            "nhd_sink_verified": True,
            "upstream_sink_count": 0,
            "underground_conduit_count": 0,
            "karst_piracy_systems": 0,
            "dem_coverage_frac": 1.0,
            "wesm_verified": True,
            "path_a_range_ready": True,
            "path_b_live_verified": False,
            "est_fetch_bytes": 12_000_000,
            "cog_tiles": [],
        }
        if overrides:
            ev.update(overrides)
        return ev

    def _mock_collector_promo(client: BoundedFederalHttpClient, sid: str, cand: Mapping[str, Any]) -> Dict[str, Any]:
        if cand["candidate_id"] == "S5":
            return _clean_ev(cand, {"total_ag_pct": 38.5})
        if cand["candidate_id"] == "S6":
            return _clean_ev(cand, {"karst_pct": 65.0, "karst_piracy_systems": 1})
        return _clean_ev(cand)

    tmp_t0 = Path(tempfile.mkdtemp(prefix="cp117b_t6_t0_"))
    try:
        mock_client = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"{}"))
        res_a = run_gate_t0_pipeline(tmp_t0 / "run_a", http_client=mock_client, evidence_collector=_mock_collector_promo)
        assert res_a["gate_t0_passed"] is True and res_a["n_verified"] == 9 and res_a["n_backups_promoted"] == 2
        by_sid = {s["site_id"]: s for s in res_a["sites"]}
        assert by_sid["S5"]["candidate_id"] == "S5-B" and by_sid["S6"]["candidate_id"] == "S6-B"
        loaded_ok = load_and_verify_t0_roster(tmp_t0 / "run_a" / "t0_verified_9site_roster.json")
        assert loaded_ok["n_verified"] == 9
    finally:
        shutil.rmtree(tmp_t0, ignore_errors=True)

    return {"rule_sub_d0_passed": True, "ks_backup_promotions_verified": 2}


def _mock_streamcat_json(comid: str, overrides: Optional[Mapping[str, Any]] = None) -> bytes:
    """Build a complete valid 17-metric EPA StreamCat JSON response payload for offline testing."""
    row: Dict[str, Any] = {
        "comid": int(comid),
        "damdensws": 0.0,
        "damnrmstorws": 0.0,
        "damnidstorws": 0.0,
        "nabd_densws": 0.0,
        "pcturbop2019ws": 0.4,
        "pcturblo2019ws": 0.1,
        "pcturbmd2019ws": 0.0,
        "pcturbhi2019ws": 0.0,
        "pctcrop2019ws": 0.0,
        "pcthay2019ws": 0.5,
        "pctcarbresidws": 0.0,
        "pctglactilclayws": 0.0,
        "pctglactilloamws": 0.0,
        "pctglactilcrsws": 0.0,
        "pctglaclakefinews": 0.0,
        "pctglaclakecrsws": 0.0,
        "pctice2019ws": 0.0,
    }
    if overrides:
        row.update(overrides)
    return json.dumps({"items": [row]}).encode("utf-8")


# Local RULE-SUB-D0 Lake Winona fixture keeping 100% of H1 / R2-H4 / R3-H3 RULE-SUB-D0 coverage active in R10!
_RULE_SUB_D0_WINONA_FIXTURE: Dict[str, Any] = {
    "candidate_id": "S6_RULE_FIXTURE",
    "name": "Alum Creek Headwater Sub-Basin Fixture, Ouachita NF, AR",
    "state": "AR",
    "outlet_mode": "RULE_SUB_D0",
    "usgs_site_no": None,
    "utm_zone": 15,
    "est_area_km2": 22.0,
    "est_relief_basin_m": 240.0,
    "est_relief_sub_m": 180.0,
    "LithClass": "L4_PASSIVE_SHALE_CLAST",
    "ClimateClass": "HUMID",
    "U_lit_mm_yr": 0.0225,
    "exclude_waterbody_names": ["Lake Winona"],
    "rule_sub_d0": {
        "parent_mainstem_gnis_name": "Alum Creek",
        "parent_usgs_hbn_site_no": None,
        "target_da_min_km2": 10.0,
        "target_da_max_km2": 35.0,
        "min_stream_order": 3,
        "state_abbr": "AR",
        "counties": ["Saline", "Perry"],
        "search_bbox_nad83": [-93.02, 34.74, -92.78, 34.88],
        "huc8_scope": ["08040203"],
        "exclude_downstream_waterbody": "Lake Winona",
    },
}


# ==============================================================================
# T8: ADVERSARIAL REGRESSION SUITE DIRECTLY PROVING CLOSURE OF ALL H1–H6 BLOCKERS
# ==============================================================================

def test_t8_h1_to_h6_regression_suite() -> Dict[str, Any]:
    # --- H1: NHDPlus_HR/MapServer/3 Layer 3 + StreamOrde=None/2/3 + HUC12 + Lake Winona ---
    s6_cand = _RULE_SUB_D0_WINONA_FIXTURE
    s6_urls_seen: List[str] = []

    def _h1_transport(method: str, url: str, headers: Dict[str, str], timeout_s: float) -> MockHTTPResponse:
        s6_urls_seen.append(url)
        if "NHDPlus_HR/MapServer/2/" in url:
            raise AssertionError("H1 REGRESSION: Queried NHDPlus_HR/MapServer/2 (NHDPoint) instead of Layer 3!")
        if "NHDPlus_HR/MapServer/12/query" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "features": [
                            {
                                "attributes": {"huc12": "080402030201", "name": "Alum Creek", "states": "AR"},
                                "geometry": {"rings": [[[-93.00, 34.76], [-92.80, 34.76], [-92.80, 34.86], [-93.00, 34.86], [-93.00, 34.76]]]},
                            }
                        ]
                    }
                ).encode("utf-8"),
            )
        if "NHDPlus_HR/MapServer/9/query" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "features": [
                            {
                                "attributes": {"gnis_name": "Lake Winona", "ftype": 436, "fcode": 43600, "areasqkm": 4.2},
                                "geometry": {"rings": [[[-92.84, 34.77], [-92.81, 34.77], [-92.81, 34.80], [-92.84, 34.80], [-92.84, 34.77]]]},
                            }
                        ]
                    }
                ).encode("utf-8"),
            )
        if "NHDPlus_HR/MapServer/3/query" in url:
            assert "outFields=nhdplusid%2Cgnis_name%2Ctotdasqkm%2Cstreamorde%2Ctonode%2Creachcode%2Cftype%2Cfcode" in url
            assert "totdasqkm" in urllib.parse.unquote(url)
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "features": [
                            {"attributes": {"nhdplusid": 1001, "gnis_name": "Alum Creek", "totdasqkm": 32.0, "streamorde": None, "tonode": 11, "reachcode": "08040203000100", "ftype": 460, "fcode": 46006}, "geometry": {"paths": [[[-92.95, 34.83], [-92.92, 34.82]]]}},
                            {"attributes": {"nhdplusid": 1002, "gnis_name": "Alum Creek", "totdasqkm": 31.0, "streamorde": 2, "tonode": 12, "reachcode": "08040203000200", "ftype": 460, "fcode": 46006}, "geometry": {"paths": [[[-92.95, 34.83], [-92.91, 34.82]]]}},
                            {"attributes": {"nhdplusid": 1003, "gnis_name": "Alum Creek", "totdasqkm": 34.0, "streamorde": 3, "tonode": 13, "reachcode": "08040203000300", "ftype": 558, "fcode": 55800}, "geometry": {"paths": [[[-92.85, 34.79], [-92.825, 34.785]]]}},
                            {"attributes": {"nhdplusid": 1004, "gnis_name": "Alum Creek", "totdasqkm": 33.0, "streamorde": 3, "tonode": 14, "reachcode": "08040203000400", "ftype": 460, "fcode": 46006}, "geometry": {"paths": [[[-92.75, 34.82], [-92.72, 34.82]]]}},
                            {"attributes": {"nhdplusid": 1005, "gnis_name": "Alum Creek", "totdasqkm": 22.4, "streamorde": 3, "tonode": 15, "reachcode": "08040203000500", "ftype": 460, "fcode": 46006}, "geometry": {"paths": [[[-92.97, 34.84], [-92.90, 34.82]]]}},
                        ]
                    }
                ).encode("utf-8"),
            )
        if "comid/position" in url:
            return MockHTTPResponse(200, json.dumps({"features": [{"properties": {"identifier": "99001"}}]}).encode("utf-8"))
        if "/comid/99001/basin" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "type": "FeatureCollection",
                        "features": [
                            {
                                "type": "Feature",
                                "geometry": {"type": "Polygon", "coordinates": [[[-92.99, 34.81], [-92.88, 34.81], [-92.88, 34.85], [-92.99, 34.85], [-92.99, 34.81]]]},
                            }
                        ],
                    }
                ).encode("utf-8"),
            )
        if "api.epa.gov/StreamCat/streams/metrics" in url:
            return MockHTTPResponse(200, _mock_streamcat_json("99001"))
        if "NHDPlus_HR/MapServer/1/query" in url:
            return MockHTTPResponse(200, json.dumps({"features": []}).encode("utf-8"))
        if "tnmaccess.nationalmap.gov" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "total": 1,
                        "items": [
                            {
                                "title": "USGS 1/3 Arc Second n35w093 20260401",
                                "publicationDate": "2026-04-01",
                                "sizeInBytes": 412000000,
                                "downloadURL": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n35w093/USGS_13_n35w093.tif",
                            }
                        ],
                    }
                ).encode("utf-8"),
            )
        if "prd-tnm.s3.amazonaws.com" in url and method == "HEAD":
            return MockHTTPResponse(200, b"", {"Accept-Ranges": "bytes", "Content-Length": "412000000"})
        if "3DEPElevationIndex/MapServer/24/query" in url:
            return MockHTTPResponse(200, json.dumps({"features": [{"attributes": {"workunit": "AR_Ouachita_2021"}}]}).encode("utf-8"))
        return MockHTTPResponse(404, b"{}")

    c_h1 = BoundedFederalHttpClient(stage="T0", transport=_h1_transport)
    ev_s6 = collect_candidate_evidence(c_h1, "S6", s6_cand)
    ks_s6 = evaluate_kill_switches(s6_cand, ev_s6)
    assert ks_s6["all_passed"] is True, f"Expected valid S6 to pass: {ks_s6['failed_kill_switches']}"
    assert ev_s6["outlet_meta"]["NHDPlusID"] == 1005 and ev_s6["outlet_meta"]["StreamOrde"] == 3
    assert any("NHDPlus_HR/MapServer/3/query" in u for u in s6_urls_seen)

    # --- H2: 100% FAIL-CLOSED KS-3, KS-4, KS-5a, KS-5b, KS-6 on HTTP 500 / Missing Keys ---
    s8_cand = get_site_by_id("S8")["primary"]

    def _h2_all_500_transport(method: str, url: str, headers: Dict[str, str], timeout_s: float) -> MockHTTPResponse:
        if "waterservices.usgs.gov" in url:
            return MockHTTPResponse(
                200,
                (
                    "agency_cd\tsite_no\tstation_nm\tdec_lat_va\tdec_long_va\tdec_coord_datum_cd\tdrain_area_va\n"
                    "5s\t15s\t50s\t16s\t16s\t10s\t8s\n"
                    "USGS\t10244950\tSTEPTOE CREEK NR ELY NV\t39.200\t-114.680\tNAD83\t11.1\n"
                ).encode("utf-8"),
            )
        if "/nwissite/USGS-10244950?f=json" in url:
            return MockHTTPResponse(200, json.dumps({"features": [{"properties": {"comid": "102449501"}}]}).encode("utf-8"))
        if "/basin?f=json" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "type": "FeatureCollection",
                        "features": [
                            {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-114.72, 39.18], [-114.64, 39.18], [-114.64, 39.24], [-114.72, 39.24], [-114.72, 39.18]]]}}
                        ],
                    }
                ).encode("utf-8"),
            )
        return MockHTTPResponse(500, b"upstream error")

    c_h2 = BoundedFederalHttpClient(stage="T0", transport=_h2_all_500_transport)
    ev_h2 = collect_candidate_evidence(c_h2, "S8", s8_cand)
    ks_h2 = evaluate_kill_switches(s8_cand, ev_h2)
    for kname in ("KS-3", "KS-4", "KS-5a", "KS-5b", "KS-6"):
        assert ks_h2["checks"][kname]["passed"] is False, f"H2 REGRESSION: {kname} failed OPEN on HTTP 500!"

    # Also prove KS-3 fails CLOSED when storage is missing even with waterbody verified!
    ks3_dam_missing = evaluate_kill_switches(
        s8_cand,
        {
            "ks1_lock_ok": True, "datum": "NAD83", "outlet_lat": 39.2, "outlet_lon": -114.68,
            "proj_err_m": 0.0, "area_pub_km2": 28.8, "streamcat_dam_verified": True,
            "est_n_dams": 5.0, "est_nabd_dams": 5.0, "upstream_max_storage_acre_ft": None,
            "waterbody_verified": True, "upstream_reservoir_count": 0, "excluded_waterbody_hits": 0,
        },
    )
    assert ks3_dam_missing["checks"]["KS-3"]["passed"] is False

    # --- H3: Live Per-Chunk Wire-Byte Accounting Across Aborted Path A -> Path B ---
    # Path A transfers 60 MB then fails (corrupt/truncated); Path B tries 25 MB -> MUST abort (> 80 MB/site)!
    s2_rec = {
        "site_id": "S2",
        "evidence": {
            "utm_zone": 10,
            "path_a_range_ready": True,
            "cog_tiles": [
                {"tile_key": "n46w123", "url": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n46w123/USGS_13_n46w123.tif"}
            ],
        },
    }
    # Use scaled cap (800 KB/site) to prove exact 600 KB + 250 KB > 800 KB live wire-byte enforcement quickly!
    def _h3_transport(method: str, url: str, headers: Dict[str, str], timeout_s: float) -> MockHTTPResponse:
        if "prd-tnm.s3.amazonaws.com" in url:
            # Return 600 KB of garbage (not valid TIFF -> Path A fails after 600 KB already transferred!)
            return MockHTTPResponse(206, b"NOT_A_TIFF" + b"\x00" * (600_000 - 10), {"Content-Range": "bytes 0-599999/1000000"})
        if "elevation.nationalmap.gov" in url:
            # Path B tries to stream 250 KB (600 KB + 250 KB = 850 KB > 800 KB cap!)
            return MockHTTPResponse(200, b"\x00" * 250_000, {}, chunk_size=50_000)
        return MockHTTPResponse(404, b"")

    c_h3 = BoundedFederalHttpClient(
        stage="T1", max_bytes_per_site=800_000, max_total_bytes=2_000_000, max_bytes_per_request=800_000,
        transport=_h3_transport,
    )
    tmp_h3 = Path(tempfile.mkdtemp(prefix="cp117b_h3_"))
    try:
        utm_s2 = {"E_min": 570000.0, "E_max": 570500.0, "N_min": 5038000.0, "N_max": 5038500.0}
        try:
            _acquire_site_dem_once(c_h3, s2_rec, utm_s2, tmp_h3)
            raise AssertionError("H3 REGRESSION: Aborted 600 KB Path A + 250 KB Path B bypassed 800 KB/site cap!")
        except HttpBudgetExceededError:
            pass
        assert c_h3.site_bytes["S2"] > 800_000 and c_h3.total_bytes == c_h3.site_bytes["S2"]
    finally:
        shutil.rmtree(tmp_h3, ignore_errors=True)

    # --- H4: Primary HTTP 500 Cleanly Promotes Backup S_k-B + Ledger Written in finally: on Abort ---
    tmp_h4 = Path(tempfile.mkdtemp(prefix="cp117b_h4_"))
    try:
        def _h4_collector(client: BoundedFederalHttpClient, cid: str, cand: Mapping[str, Any]) -> Dict[str, Any]:
            # Issue a real client GET so the ledger records traffic
            client.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=00000000", site_id=cid)
            if cid == "S2":
                raise Cp117bError("NWIS_HTTP_ERROR", "Simulated HTTP 500 on primary S2")
            return {
                "ks1_lock_ok": True, "datum": "NAD83", "outlet_lat": 45.5, "outlet_lon": -122.0,
                "outlet_utm_e_m": 570000.0, "outlet_utm_n_m": 5038000.0, "utm_zone": int(cand["utm_zone"]),
                "utm_bounds_750m": {"E_min": 565000.0, "E_max": 575000.0, "N_min": 5033000.0, "N_max": 5043000.0},
                "proj_err_m": 0.0, "area_pub_km2": float(cand["est_area_km2"]), "streamcat_valid": True,
                "streamcat_dam_verified": True, "est_n_dams": 0.0, "est_nabd_dams": 0.0,
                "upstream_max_storage_acre_ft": 0.0,
                "waterbody_verified": True, "upstream_reservoir_count": 0, "excluded_waterbody_hits": 0,
                "urban_pct": 1.0, "total_ag_pct": 2.0, "glacial_pct": 0.0, "ks5a_verified": True,
                "karst_pct": 0.0, "ks5b_verified": True, "nhd_sink_verified": True, "upstream_sink_count": 0,
                "underground_conduit_count": 0, "karst_piracy_systems": 0, "dem_coverage_frac": 1.0,
                "wesm_verified": True, "path_a_range_ready": True, "path_b_live_verified": False,
                "est_fetch_bytes": 10_000_000, "cog_tiles": [],
            }

        c_h4 = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"ok"))
        res_h4 = run_gate_t0_pipeline(tmp_h4 / "promo", http_client=c_h4, evidence_collector=_h4_collector)
        assert res_h4["gate_t0_passed"] is True and res_h4["n_verified"] == 9
        s2_sel = {s["site_id"]: s for s in res_h4["sites"]}["S2"]
        assert s2_sel["candidate_id"] == "S2-B" and s2_sel["promoted_backup"] is True
        assert (tmp_h4 / "promo" / "t0_http_ledger.json").is_file()

        # Prove ledger IS persisted inside finally: even when mid-run HttpBudgetExceededError aborts T0!
        c_h4_abort = BoundedFederalHttpClient(
            stage="T0", max_requests=2, transport=lambda m, u, h, t: MockHTTPResponse(200, b"ok")
        )
        try:
            run_gate_t0_pipeline(tmp_h4 / "abort", http_client=c_h4_abort, evidence_collector=_h4_collector)
            raise AssertionError("Expected mid-run GET cap abort")
        except HttpBudgetExceededError:
            pass
        assert (tmp_h4 / "abort" / "t0_http_ledger.json").is_file()
    finally:
        shutil.rmtree(tmp_h4, ignore_errors=True)

    # --- H5: Explicit 17-metric StreamCat URL + Separate GET/HEAD + Per-Site GET Cap Enforced ---
    sc_url = build_streamcat_metrics_url("1920776")
    qs_sc = urllib.parse.parse_qs(urllib.parse.urlsplit(sc_url).query)
    assert qs_sc["areaOfInterest"] == ["watershed"] and qs_sc["comid"] == ["1920776"]
    assert len(qs_sc["name"][0].split(",")) == len(STREAMCAT_METRIC_NAMES) == 17

    c_h5 = BoundedFederalHttpClient(
        stage="T0", max_requests=10, max_gets_per_site=2, max_head_requests=5,
        transport=lambda m, u, h, t: MockHTTPResponse(200, b"ok"),
    )
    # 3 HEADs must NOT consume GET budget!
    for _ in range(3):
        c_h5.head("https://prd-tnm.s3.amazonaws.com/StagedProducts/test.tif", site_id="S2")
    assert c_h5.head_count == 3 and c_h5.get_count == 0
    c_h5.get("https://waterservices.usgs.gov/nwis/site/", site_id="S2")
    c_h5.get("https://waterservices.usgs.gov/nwis/site/", site_id="S2")
    try:
        c_h5.get("https://waterservices.usgs.gov/nwis/site/", site_id="S2")
        raise AssertionError("H5 REGRESSION: Per-site GET cap was not enforced!")
    except HttpBudgetExceededError as exc:
        assert exc.code == "SITE_GET_COUNT_CAP_EXCEEDED"

    # --- H6: Duplicate size=, Lowercase range extra_header, Negative Content-Length, 2-hop Redirect, Full Gate C1 & Manifest in 30 MiB ---
    c_h6_t1 = BoundedFederalHttpClient(stage="T1", transport=lambda m, u, h, t: MockHTTPResponse(200, b"ok"))
    for bad_fn, expected_code in (
        (
            lambda: c_h6_t1.get(
                "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?size=100,100&size=99999,99999"
            ),
            "T1_IMAGESERVER_SIZE_DUPLICATE",
        ),
        (
            lambda: c_h6_t1.get(
                "https://prd-tnm.s3.amazonaws.com/StagedProducts/tile.tif",
                range_header="bytes=0-10",
                extra_headers={"range": "bytes=0-999999999"},
            ),
            "EXTRA_HEADER_RANGE_FORBIDDEN",
        ),
    ):
        try:
            bad_fn()
            raise AssertionError(f"H6 REGRESSION: Expected {expected_code}")
        except HttpGuardError as exc:
            assert exc.code == expected_code

    c_h6_neg = BoundedFederalHttpClient(
        stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"ok", {"Content-Length": "-5"})
    )
    try:
        c_h6_neg.get("https://waterservices.usgs.gov/nwis/site/")
        raise AssertionError("H6 REGRESSION: Negative Content-Length accepted!")
    except HttpGuardError as exc:
        assert exc.code == "INVALID_CONTENT_LENGTH"

    # 2-hop redirect rejected under default HTTP_MAX_REDIRECT_HOPS=1
    c_h6_2hop = BoundedFederalHttpClient(
        stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(302, b"", {"Location": "https://api.water.usgs.gov/nldi/next"})
    )
    try:
        c_h6_2hop.get("https://waterservices.usgs.gov/nwis/site/")
        raise AssertionError("H6 REGRESSION: > 1 redirect hop accepted!")
    except HttpGuardError as exc:
        assert exc.code == "REDIRECT_LIMIT_EXCEEDED"

    # Full Gate C1 enforcement + manifest_9site_frozen.json inside 30 MiB archive cap!
    # Build a synthetic 9-site T0 roster whose S2..S9 point to a valid synthetic Path B GeoTIFF
    # where S2 fails strict Gate C1 (rel_area_err = 0.08 > 0.05 strict C1, while <= 0.10 coarse)
    # and verify gate_t1_main returns non-zero exit code 3 (HOLD_GATE_C1_FAIL) AND writes t1_http_ledger.json!
    tmp_h6 = Path(tempfile.mkdtemp(prefix="cp117b_h6_t1_"))
    try:
        s1_npz_path = resolve_phase3_path(
            "v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_obsH_25m_frozen.npz"
        )
        with np.load(s1_npz_path, allow_pickle=False) as z1:
            obs_s1 = np.ascontiguousarray(z1["obsH_25m"], dtype=np.float64)
            b1 = [float(v) for v in z1["roi_utm_bounds"].tolist()]
        # Clean synthetic closed watershed inside a >= 550 m 4-side collar (0 pits, 1 outlet at r=22, c=40)
        ny_f, nx_f = 84, 84  # 2100 m x 2100 m @ 25 m
        yy_f, xx_f = np.mgrid[0:ny_f, 0:nx_f].astype(np.float64)
        # Amphitheater centered at (r=42, c=42) with divide at radius=18 px; south rim breached ONLY at (r=24, c=42)
        rad = np.hypot(yy_f - 42.0, xx_f - 42.0)
        in_bowl = rad <= 18.0
        # Inside bowl: strictly downhill toward southern outlet (r=24, c=42) -> 0 pits!
        z_in = 500.0 + 6.0 * np.hypot(yy_f - 24.0, xx_f - 42.0)
        # Outside bowl: slopes strictly outward to perimeter so 0 exterior area enters the bowl!
        z_out = 760.0 - 5.0 * (rad - 18.0)
        z_closed = np.where(in_bowl, z_in, z_out)
        # Cut a clean 1-cell downhill exit gorge strictly south of outlet (r=0..24, c=42)
        for rr_slot in range(0, 25):
            z_closed[rr_slot, 42] = 440.0 + 2.5 * float(rr_slot)
        # Convert to 10 m UTM GeoTIFF (210 x 210 px) covering [500000..502100, 4000000..4002100]
        z_10m_s2n = np.repeat(np.repeat(z_closed, 5, axis=0), 5, axis=1)[::2, ::2].astype(np.float32)
        z_10m_n2s = z_10m_s2n[::-1, :]
        tif_funnel = build_synthetic_geotiff_bytes(
            z_10m_n2s, x_tie=500000.0, y_tie=4002100.0, sx=10.0, sy=10.0,
            tiled=False, tile_h=21, compression=8, predictor=3, model_type_1024=1, crs_key_id=3072, crs_epsg=26911,
        )
        # Measure exact delineated area of our synthetic bowl first so S2 tests exact 7.5% (>5% C1, <=10% coarse)!
        probe_delin = delineate_closed_watershed(
            z_closed, {"E_min": 500000.0, "E_max": 502100.0, "N_min": 4000000.0, "N_max": 4002100.0},
            501062.5, 4000612.5, 0.635, dx_m=25.0,
        )
        exact_area_km2 = probe_delin["metrics"]["area_delin_km2"]
        s1_rec = build_offline_s1_verified_entry(SITE_ROSTER[0])
        # Build (a) S2 already T0-promoted backup failing strict Gate C1 (7.5% > 5%) -> HOLD_GATE_C1_FAIL,
        # and (b) clean 9/9 passing roster proving manifest_9site_frozen.json counts inside 30 MiB cap!
        def _make_h6_roster(s2_fail_c1: bool) -> Path:
            sites_9 = [s1_rec]
            for k in range(2, 10):
                base_s = SITE_ROSTER[k - 1]
                p_cand = base_s["backup"] if (k == 2 and s2_fail_c1) else base_s["primary"]
                sites_9.append(
                    {
                        "site_id": f"S{k}",
                        "slug": str(p_cand.get("slug", base_s["slug"])),
                        "split": base_s["split"],
                        "split_group": base_s["split_group"],
                        "selected_role": ("BACKUP_PROMOTED" if (k == 2 and s2_fail_c1) else "PRIMARY"),
                        "promoted_backup": bool(k == 2 and s2_fail_c1),
                        "candidate_id": str(p_cand["candidate_id"]),
                        "name": p_cand["name"],
                        "state": p_cand["state"],
                        "province": p_cand["province"],
                        "evidence": {
                            "utm_zone": 11,
                            "utm_bounds_750m": {"E_min": 500000.0, "E_max": 502100.0, "N_min": 4000000.0, "N_max": 4002100.0},
                            "outlet_utm_e_m": 501062.5,
                            "outlet_utm_n_m": 4000612.5,
                            "area_pub_km2": (exact_area_km2 / 1.075) if (k == 2 and s2_fail_c1) else exact_area_km2,
                            "path_a_range_ready": False,
                            "path_b_live_verified": True,
                            "cog_tiles": [],
                        },
                        "kill_switches": {"prelocked_priors": compute_regime_p_parameters(p_cand["LithClass"], p_cand["ClimateClass"], p_cand["U_lit_mm_yr"])},
                    }
                )
            robj: Dict[str, Any] = {"gate_t0_passed": True, "n_verified": 9, "sites": sites_9}
            robj["roster_sha256"] = hashlib.sha256(json.dumps(robj, sort_keys=True).encode("utf-8")).hexdigest()
            rp = tmp_h6 / ("t0_roster_fail_c1.json" if s2_fail_c1 else "t0_roster_pass.json")
            rp.write_text(json.dumps(robj), encoding="utf-8")
            return rp

        r_fail_path = _make_h6_roster(s2_fail_c1=True)
        c_t1_mock = BoundedFederalHttpClient(
            stage="T1",
            transport=lambda m, u, h, t: MockHTTPResponse(200, tif_funnel, {"Content-Length": str(len(tif_funnel))}),
        )
        man_c1 = run_gate_t1_pipeline(r_fail_path, tmp_h6 / "out_c1", http_client=c_t1_mock, freeze_chmod_0444=False)
        assert man_c1["gate_c1_all_9_passed"] is False
        assert man_c1["gate_t1_status"] == "HOLD_GATE_C1_FAIL"
        assert any(fs["site_id"] == "S2" and "rel_area_err_le_0p05" in fs["failed_checks"] for fs in man_c1["gate_c1_failed_sites"])
        assert (tmp_h6 / "out_c1" / "t1_http_ledger.json").is_file()
        assert (tmp_h6 / "out_c1" / "t1_failure_report.json").is_file()
        assert not (tmp_h6 / "out_c1" / "frozen_dems" / "S2_fir_creek_or_25m_frozen.npz").exists()

        # Verify clean 9/9 passing run writes manifest_9site_frozen.json AND manifest pushes archive over tight cap!
        r_pass_path = _make_h6_roster(s2_fail_c1=False)
        c_t1_pass = BoundedFederalHttpClient(
            stage="T1",
            transport=lambda m, u, h, t: MockHTTPResponse(200, tif_funnel, {"Content-Length": str(len(tif_funnel))}),
        )
        man_pass = run_gate_t1_pipeline(r_pass_path, tmp_h6 / "out_pass", http_client=c_t1_pass, freeze_chmod_0444=False)
        assert man_pass["gate_c1_all_9_passed"] is True and man_pass["manifest_bytes"] > 0
        assert man_pass["actual_output_dir_bytes"] >= man_pass["total_frozen_archive_bytes"]

        c_t1_cap = BoundedFederalHttpClient(
            stage="T1",
            transport=lambda m, u, h, t: MockHTTPResponse(200, tif_funnel, {"Content-Length": str(len(tif_funnel))}),
        )
        tight_cap = man_pass["actual_output_dir_bytes"] - 100  # smaller than total incl. manifest!
        try:
            run_gate_t1_pipeline(r_pass_path, tmp_h6 / "out_cap", http_client=c_t1_cap, freeze_chmod_0444=False, max_archive_bytes=tight_cap)
            raise AssertionError("H6 REGRESSION: Manifest size was excluded from 30 MiB archive cap!")
        except Cp117bError as exc:
            assert exc.code == "FROZEN_ARCHIVE_EXCEEDS_30MIB"
    finally:
        shutil.rmtree(tmp_h6, ignore_errors=True)

    return {
        "H1_layer3_order3_huc12_winona": True,
        "H2_fail_closed_ks3_to_ks6": True,
        "H3_aborted_wire_bytes_charged": True,
        "H4_backup_promo_and_finally_ledger": True,
        "H5_filtered_nldi_tot_and_site_get_cap": True,
        "H6_http_guards_full_c1_and_manifest_cap": True,
    }


# ==============================================================================
# T9: ADVERSARIAL REGRESSION SUITE PROVING R2 CLOSURES (TNM 2026, HUC8/WINONA, CASE-INSENSITIVE GUARDS)
# ==============================================================================

def test_t9_r2_h1_to_h5_regression_suite() -> Dict[str, Any]:
    # --- R2-H2: Direct negative-sentinel injection into evaluate_kill_switches MUST FAIL ALL FOUR KS-3..KS-5b ---
    s5_cand = get_site_by_id("S5")["primary"]
    ks_neg_direct = evaluate_kill_switches(
        s5_cand,
        {
            "ks1_lock_ok": True, "datum": "NAD83", "outlet_lat": 40.3, "outlet_lon": -77.4,
            "proj_err_m": 0.0, "area_pub_km2": 38.9,
            "streamcat_dam_verified": True, "damdensws": -9999.0, "nabd_densws": -9999.0,
            "est_n_dams": -9999.0, "est_nabd_dams": -9999.0, "upstream_max_storage_acre_ft": -8.1,
            "waterbody_verified": True, "upstream_reservoir_count": 0, "excluded_waterbody_hits": 0,
            "urban_pct": -39996.0, "total_ag_pct": -9939.0,
            "glacial_pct": -9999.0, "ks5a_verified": True,
            "karst_pct": -9999.0, "ks5b_verified": True, "nhd_sink_verified": True,
            "upstream_sink_count": 0, "karst_piracy_systems": -9999,
            "dem_coverage_frac": 1.0, "wesm_verified": True, "path_a_range_ready": True, "est_fetch_bytes": 1000,
        },
    )
    for kname in ("KS-3", "KS-4", "KS-5a", "KS-5b"):
        assert ks_neg_direct["checks"][kname]["passed"] is False, f"R2-H2 REGRESSION: {kname} passed negative sentinel!"

    # --- R2-H3: Real archived USGS TNM JSONs (cand_1, cand_2, cand_3) select 2026 LiDAR tiles + truncation fail-closed ---
    tnm_dir = resolve_phase3_path("v4_20_option_b_public_catalog_eligibility_screen/metadata_queries")
    real_tnm_checks = [
        ("cand_1_tnm_10m_products_roi.json", [("n38w111", "USGS_13_n38w111_20260630.tif", 441876036)]),
        (
            "cand_2_tnm_10m_products_roi.json",
            [
                ("n44w113", "USGS_13_n44w113_20260407.tif", 357085446),
                ("n44w114", "USGS_13_n44w114_20260407.tif", 401507781),
            ],
        ),
        ("cand_3_tnm_10m_products_roi.json", [("n36w112", "USGS_13_n36w112_20260601.tif", 376605313)]),
    ]
    tnm_real_verified = 0
    for fname, tile_expectations in real_tnm_checks:
        tnm_payload = json.loads((tnm_dir / fname).read_text(encoding="utf-8"))
        for tk, want_suffix, want_size in tile_expectations:
            chosen = select_best_tnm_13arcsec_tile(tnm_payload["items"], tk)
            assert chosen is not None, f"R2-H3: No tile selected for {fname} {tk}"
            assert chosen["url"].endswith(want_suffix), f"R2-H3 REGRESSION on {fname}/{tk}: got {chosen['url']}"
            assert chosen["sizeInBytes"] == want_size
            assert "2013" not in chosen["url"]
            tnm_real_verified += 1
    assert tnm_real_verified == 4

    tnm_urls_seen: List[str] = []

    def _tnm_trunc_transport(method: str, url: str, headers: Dict[str, str], timeout_s: float) -> MockHTTPResponse:
        tnm_urls_seen.append(url)
        if "tnmaccess.nationalmap.gov" in url:
            assert "max=50" in url
            return MockHTTPResponse(200, json.dumps({"total": 60, "items": []}).encode("utf-8"))
        if "3DEPElevationIndex/MapServer/24/query" in url:
            return MockHTTPResponse(200, json.dumps({"features": [{"attributes": {"workunit": "UT_Test"}}]}).encode("utf-8"))
        return MockHTTPResponse(500, b"err")

    c_trunc = BoundedFederalHttpClient(stage="T0", transport=_tnm_trunc_transport)
    probe_trunc = _probe_3dep_coverage_and_streamability(
        c_trunc, "S7", {"E_min": 500000.0, "E_max": 505000.0, "N_min": 4200000.0, "N_max": 4205000.0}, 12
    )
    assert probe_trunc["tnm_truncated"] is True and probe_trunc["path_a_range_ready"] is False

    # --- R2-H4: Zero hardcoded 12-digit huc12_scope + spatial WBDHU12 + Lake Winona filter (iii) ---
    expected_huc8 = {"S4-B": ["05020004"], "S7": ["15040001"]}
    for rc in get_rule_sub_d0_candidates():
        rcfg = rc["rule_sub_d0"]
        assert "huc12_scope" not in rcfg, f"R2-H4 REGRESSION: Unverified huc12_scope left in {rc['candidate_id']}"
        assert rcfg["huc8_scope"] == expected_huc8[rc["candidate_id"]]
        assert bool(rcfg.get("state_abbr"))

    s6_cand = _RULE_SUB_D0_WINONA_FIXTURE
    probe4_wb_calls = 0

    def _probe4_transport(method: str, url: str, headers: Dict[str, str], timeout_s: float) -> MockHTTPResponse:
        nonlocal probe4_wb_calls
        if "NHDPlus_HR/MapServer/12/query" in url:
            unq = urllib.parse.unquote_plus(url)
            assert "geometry=" in unq and "huc12 LIKE '08040203%'" in unq and "huc12 IN" not in unq
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "features": [
                            {
                                "attributes": {"huc12": "080402030201", "name": "Upper Alum Fork", "states": "AR"},
                                "geometry": {"rings": [[[-93.01, 34.75], [-92.79, 34.75], [-92.79, 34.87], [-93.01, 34.87], [-93.01, 34.75]]]},
                            }
                        ]
                    }
                ).encode("utf-8"),
            )
        if "NHDPlus_HR/MapServer/9/query" in url:
            probe4_wb_calls += 1
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "features": [
                            {
                                "attributes": {"gnis_name": "Lake Winona", "ftype": 436, "fcode": 43600, "areasqkm": 4.2},
                                "geometry": {"rings": [[[-92.87, 34.78], [-92.84, 34.78], [-92.84, 34.81], [-92.87, 34.81], [-92.87, 34.78]]]},
                            }
                        ]
                    }
                ).encode("utf-8"),
            )
        if "NHDPlus_HR/MapServer/3/query" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "features": [
                            {"attributes": {"nhdplusid": 2001, "gnis_name": "Alum Creek", "totdasqkm": 34.0, "streamorde": 3, "tonode": 21, "reachcode": "08040203000100", "ftype": 460, "fcode": 46006}, "geometry": {"paths": [[[-92.835, 34.79], [-92.82, 34.79]]]}},
                            {"attributes": {"nhdplusid": 2002, "gnis_name": "Alum Creek", "totdasqkm": 22.4, "streamorde": 3, "tonode": 22, "reachcode": "08040203000200", "ftype": 460, "fcode": 46006}, "geometry": {"paths": [[[-92.96, 34.84], [-92.91, 34.82]]]}},
                        ]
                    }
                ).encode("utf-8"),
            )
        if "comid/position" in url:
            comid_out = "77001" if "-92.82" in url else "77002"
            return MockHTTPResponse(200, json.dumps({"features": [{"properties": {"identifier": comid_out}}]}).encode("utf-8"))
        if "/comid/77001/basin" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "type": "FeatureCollection",
                        "features": [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-92.99, 34.77], [-92.81, 34.77], [-92.81, 34.86], [-92.99, 34.86], [-92.99, 34.77]]]}}],
                    }
                ).encode("utf-8"),
            )
        if "/comid/77002/basin" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "type": "FeatureCollection",
                        "features": [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-92.99, 34.82], [-92.89, 34.82], [-92.89, 34.86], [-92.99, 34.86], [-92.99, 34.82]]]}}],
                    }
                ).encode("utf-8"),
            )
        if "api.epa.gov/StreamCat/streams/metrics" in url:
            return MockHTTPResponse(200, _mock_streamcat_json("77002"))
        if "NHDPlus_HR/MapServer/1/query" in url:
            return MockHTTPResponse(200, json.dumps({"features": []}).encode("utf-8"))
        if "tnmaccess.nationalmap.gov" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "total": 1,
                        "items": [
                            {
                                "title": "USGS 1/3 Arc Second n35w093 20260401",
                                "publicationDate": "2026-04-01",
                                "sizeInBytes": 412000000,
                                "downloadURL": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n35w093/USGS_13_n35w093.tif",
                            }
                        ],
                    }
                ).encode("utf-8"),
            )
        if "prd-tnm.s3.amazonaws.com" in url and method == "HEAD":
            return MockHTTPResponse(200, b"", {"Accept-Ranges": "bytes", "Content-Length": "412000000"})
        if "3DEPElevationIndex/MapServer/24/query" in url:
            return MockHTTPResponse(200, json.dumps({"features": [{"attributes": {"workunit": "AR_Ouachita_2021"}}]}).encode("utf-8"))
        return MockHTTPResponse(404, b"{}")

    c_p4 = BoundedFederalHttpClient(stage="T0", transport=_probe4_transport)
    ev_p4 = collect_candidate_evidence(c_p4, "S6", s6_cand)
    ks_p4 = evaluate_kill_switches(s6_cand, ev_p4)
    assert ks_p4["all_passed"] is True, f"R2-H4 REGRESSION: S6 upstream reach failed: {ks_p4['failed_kill_switches']}"
    assert ev_p4["outlet_meta"]["NHDPlusID"] == 2002 and abs(ev_p4["area_pub_km2"] - 22.4) < 1e-6
    assert len(ev_p4["outlet_meta"]["skipped_waterbody_candidates"]) == 1
    assert ev_p4["outlet_meta"]["skipped_waterbody_candidates"][0]["NHDPlusID"] == 2001
    assert probe4_wb_calls == 1, f"R2-H4: MapServer/9 should be deduplicated to 1 call, got {probe4_wb_calls}"
    assert c_p4.site_get_counts["S6"] <= T0_MAX_GETS_PER_SITE

    # --- R2-H5: Case-insensitive ArcGIS REST query guards & isascii() Content-Length ---
    c_r2h5_t1 = BoundedFederalHttpClient(stage="T1", transport=lambda m, u, h, t: MockHTTPResponse(200, b"ok"))
    try:
        c_r2h5_t1.get(
            "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?size=100,100&SIZE=99999,99999"
        )
        raise AssertionError("R2-H5 REGRESSION: Case-variant duplicate SIZE= bypassed guard!")
    except HttpGuardError as exc:
        assert exc.code == "T1_IMAGESERVER_SIZE_DUPLICATE"

    c_r2h5_t0 = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"{}"))
    try:
        c_r2h5_t0.get(
            "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer?f=json&F=image"
        )
        raise AssertionError("R2-H5 REGRESSION: Case-variant F=image bypassed T0 f=json guard!")
    except HttpGuardError as exc:
        assert exc.code == "T0_IMAGESERVER_META_NOT_JSON"

    c_r2h5_uni = BoundedFederalHttpClient(
        stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"ok", {"Content-Length": "\u00b2"})
    )
    try:
        c_r2h5_uni.get("https://waterservices.usgs.gov/nwis/site/")
        raise AssertionError("R2-H5 REGRESSION: Non-ASCII Unicode digit Content-Length bypassed guard!")
    except HttpGuardError as exc:
        assert exc.code == "INVALID_CONTENT_LENGTH"

    return {
        "R2_H2_nodata_neg9999_fail_closed_all4": True,
        "R2_H3_real_usgs_tnm_3of3_2026_selected": tnm_real_verified,
        "R2_H4_huc8_spatial_and_winona_filter_iii": True,
        "R2_H4_s6_probe4_gets": c_p4.site_get_counts["S6"],
        "R2_H5_case_insensitive_qs_and_ascii_cl": True,
    }


# ==============================================================================
# T10: ADVERSARIAL REGRESSION SUITE PROVING R3 CLOSURES (3-CANDIDATE PROBE E & R3-N1)
# ==============================================================================

def test_t10_r3_h3_and_r3_n1_regression_suite() -> Dict[str, Any]:
    # --- R3-H3 / R5-H3: Probe E (Cand 1 skipped + Cand 2 skipped w/ within_sb=False + Cand 3 w/ within_sb=False + 2x504 retries!) ---
    assert T0_MAX_GETS_PER_SITE == 20 and T0_MAX_GETS_TOTAL == 160
    s6_cand = _RULE_SUB_D0_WINONA_FIXTURE
    s6_tnm_calls = {"n": 0}

    def _probe_e_transport(method: str, url: str, headers: Dict[str, str], timeout_s: float) -> MockHTTPResponse:
        if "NHDPlus_HR/MapServer/12/query" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "features": [
                            {
                                "attributes": {"huc12": "080402030201", "name": "Upper Alum Fork", "states": "AR"},
                                "geometry": {"rings": [[[-93.01, 34.75], [-92.79, 34.75], [-92.79, 34.87], [-93.01, 34.87], [-93.01, 34.75]]]},
                            }
                        ]
                    }
                ).encode("utf-8"),
            )
        if "NHDPlus_HR/MapServer/9/query" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "features": [
                            {
                                "attributes": {"gnis_name": "Lake Winona", "ftype": 436, "fcode": 43600, "areasqkm": 4.2},
                                "geometry": {"rings": [[[-92.87, 34.78], [-92.84, 34.78], [-92.84, 34.81], [-92.87, 34.81], [-92.87, 34.78]]]},
                            }
                        ]
                    }
                ).encode("utf-8"),
            )
        if "NHDPlus_HR/MapServer/3/query" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "features": [
                            {"attributes": {"nhdplusid": 3001, "gnis_name": "Alum Creek", "totdasqkm": 34.0, "streamorde": 3, "tonode": 31, "reachcode": "08040203000100", "ftype": 460, "fcode": 46006}, "geometry": {"paths": [[[-92.835, 34.79], [-92.82, 34.79]]]}},
                            {"attributes": {"nhdplusid": 3002, "gnis_name": "Alum Creek", "totdasqkm": 28.0, "streamorde": 3, "tonode": 32, "reachcode": "08040203000200", "ftype": 460, "fcode": 46006}, "geometry": {"paths": [[[-92.85, 34.80], [-92.83, 34.80]]]}},
                            {"attributes": {"nhdplusid": 3003, "gnis_name": "Alum Creek", "totdasqkm": 21.2, "streamorde": 3, "tonode": 33, "reachcode": "08040203000300", "ftype": 460, "fcode": 46006}, "geometry": {"paths": [[[-92.97, 34.84], [-92.92, 34.83]]]}},
                        ]
                    }
                ).encode("utf-8"),
            )
        if "comid/position" in url:
            if "-92.82" in url:
                cid_out = "88001"
            elif "-92.83" in url:
                cid_out = "88002"
            else:
                cid_out = "88003"
            return MockHTTPResponse(200, json.dumps({"features": [{"properties": {"identifier": cid_out}}]}).encode("utf-8"))
        if "/comid/88001/basin" in url:
            return MockHTTPResponse(200, json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-92.99, 34.77], [-92.81, 34.77], [-92.81, 34.86], [-92.99, 34.86], [-92.99, 34.77]]]}}]}).encode("utf-8"))
        if "/comid/88002/basin" in url:
            return MockHTTPResponse(200, json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-93.03, 34.77], [-92.82, 34.77], [-92.82, 34.86], [-93.03, 34.86], [-93.03, 34.77]]]}}]}).encode("utf-8"))
        if "/comid/88003/basin" in url:
            return MockHTTPResponse(200, json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-93.03, 34.82], [-92.90, 34.82], [-92.90, 34.86], [-93.03, 34.86], [-93.03, 34.82]]]}}]}).encode("utf-8"))
        if "api.epa.gov/StreamCat/streams/metrics" in url:
            return MockHTTPResponse(200, _mock_streamcat_json("88003"))
        if "NHDPlus_HR/MapServer/1/query" in url:
            return MockHTTPResponse(200, json.dumps({"features": []}).encode("utf-8"))
        if "tnmaccess.nationalmap.gov" in url:
            s6_tnm_calls["n"] += 1
            if s6_tnm_calls["n"] <= 2:
                return MockHTTPResponse(504, b"504 Gateway Timeout")
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "total": 2,
                        "items": [
                            {"title": "USGS 1/3 Arc Second n35w093 20260401", "publicationDate": "2026-04-01", "sizeInBytes": 412000000, "downloadURL": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n35w093/USGS_13_n35w093.tif"},
                            {"title": "USGS 1/3 Arc Second n35w094 20260401", "publicationDate": "2026-04-01", "sizeInBytes": 412000000, "downloadURL": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n35w094/USGS_13_n35w094.tif"},
                        ],
                    }
                ).encode("utf-8"),
            )
        if "prd-tnm.s3.amazonaws.com" in url and method == "HEAD":
            return MockHTTPResponse(200, b"", {"Accept-Ranges": "bytes", "Content-Length": "412000000"})
        if "3DEPElevationIndex/MapServer/24/query" in url:
            return MockHTTPResponse(200, json.dumps({"features": [{"attributes": {"workunit": "AR_Ouachita_2021"}}]}).encode("utf-8"))
        return MockHTTPResponse(404, b"{}")

    c_pe = BoundedFederalHttpClient(stage="T0", transport=_probe_e_transport)
    ev_pe = collect_candidate_evidence(c_pe, "S6", s6_cand)
    ks_pe = evaluate_kill_switches(s6_cand, ev_pe)
    assert ks_pe["all_passed"] is True, f"R3-H3 REGRESSION: Candidate #3 failed: {ks_pe['failed_kill_switches']}"
    assert ev_pe["outlet_meta"]["NHDPlusID"] == 3003
    assert len(ev_pe["outlet_meta"]["skipped_waterbody_candidates"]) == 2
    assert s6_tnm_calls["n"] == 3 and c_pe.site_get_counts["S6"] == 17 <= T0_MAX_GETS_PER_SITE

    # --- R3-N1: Sub-unit negative float (-0.01) FAILS CLOSED on every integer/float kill-switch field ---
    s5_cand = get_site_by_id("S5")["primary"]
    base_clean = {
        "ks1_lock_ok": True, "datum": "NAD83", "outlet_lat": 40.3, "outlet_lon": -77.4,
        "proj_err_m": 0.0, "area_pub_km2": 38.9,
        "streamcat_dam_verified": True, "damdensws": 0.0, "nabd_densws": 0.0,
        "est_n_dams": 0.0, "est_nabd_dams": 0.0, "upstream_max_storage_acre_ft": 0.0,
        "waterbody_verified": True, "upstream_reservoir_count": 0, "excluded_waterbody_hits": 0,
        "urban_pct": 1.0, "total_ag_pct": 5.0,
        "glacial_pct": 0.0, "ks5a_verified": True,
        "karst_pct": 0.0, "ks5b_verified": True, "nhd_sink_verified": True,
        "upstream_sink_count": 0, "underground_conduit_count": 0, "karst_piracy_systems": 0,
        "dem_coverage_frac": 1.0, "wesm_verified": True, "path_a_range_ready": True, "est_fetch_bytes": 1000,
    }
    assert evaluate_kill_switches(s5_cand, base_clean)["all_passed"] is True
    for fld, ks_id in (
        ("est_n_dams", "KS-3"),
        ("est_nabd_dams", "KS-3"),
        ("upstream_max_storage_acre_ft", "KS-3"),
        ("upstream_reservoir_count", "KS-3"),
        ("excluded_waterbody_hits", "KS-3"),
        ("karst_piracy_systems", "KS-5b"),
        ("upstream_sink_count", "KS-5b"),
        ("underground_conduit_count", "KS-5b"),
        ("est_fetch_bytes", "KS-6"),
    ):
        bad_ev = dict(base_clean)
        bad_ev[fld] = -0.01
        res_bad = evaluate_kill_switches(s5_cand, bad_ev)
        assert res_bad["checks"][ks_id]["passed"] is False, f"R3-N1 REGRESSION: {fld}=-0.01 passed {ks_id}!"

    return {
        "R3_H3_probe_e_3cands_out_of_bbox_gets": c_pe.site_get_counts["S6"],
        "R3_N1_sub_unit_neg_float_9_fields_blocked": True,
    }


# ==============================================================================
# T11: R5 EPA STREAMCAT API, PATH-SCOPING, SENTINEL FAIL-CLOSED & TRANSIENT RETRY SUITE
# ==============================================================================

def test_t11_r5_streamcat_and_retry_suite() -> Dict[str, Any]:
    # 1. Strict api.epa.gov path, query, method, stage & redirect scoping
    valid_sc_url = build_streamcat_metrics_url("1920776")
    c_epa_t0 = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"{}"))
    assert c_epa_t0.get(valid_sc_url, site_id="S4").status_code == 200

    # Block any non-canonical path/case/trailing-slash on api.epa.gov, extra bulk params, whitespace/non-numeric comid,
    # empty/malformed commas in name=, wrong/padded AOI, HEAD, and T1! (R5-H2!)
    for bad_url, expected_code in (
        ("https://api.epa.gov/StreamCat/streams/other?name=damdens&areaOfInterest=watershed&comid=1920776", "T0_EPA_PATH_FORBIDDEN"),
        ("https://api.epa.gov/enviro/efservice/test", "T0_EPA_PATH_FORBIDDEN"),
        ("https://api.epa.gov/STREAMCAT/streams/metrics?name=damdens&areaOfInterest=watershed&comid=1920776", "T0_EPA_PATH_FORBIDDEN"),
        ("https://api.epa.gov/streamcat/STREAMS/METRICS?name=damdens&areaOfInterest=watershed&comid=1920776", "T0_EPA_PATH_FORBIDDEN"),
        ("https://api.epa.gov/StreamCat/streams/metrics/?name=damdens&areaOfInterest=watershed&comid=1920776", "T0_EPA_PATH_FORBIDDEN"),
        ("https://api.epa.gov/StreamCat/streams/metrics///?name=damdens&areaOfInterest=watershed&comid=1920776", "T0_EPA_PATH_FORBIDDEN"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=damdens&areaOfInterest=watershed&comid=1920776&state=OH", "T0_EPA_EXTRA_PARAMS_FORBIDDEN"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=damdens&areaOfInterest=watershed&comid=1920776&conus=true", "T0_EPA_EXTRA_PARAMS_FORBIDDEN"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=damdens&areaOfInterest=catchment&comid=1920776", "T0_EPA_AOI_INVALID"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=damdens&areaOfInterest=%20watershed%20&comid=1920776", "T0_EPA_AOI_INVALID"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=damdens&areaOfInterest=watershed&comid=abc", "T0_EPA_COMID_INVALID"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=damdens&areaOfInterest=watershed", "T0_EPA_COMID_INVALID"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=damdens&areaOfInterest=watershed&comid=%201920776%20", "T0_EPA_COMID_INVALID"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=&areaOfInterest=watershed&comid=1920776", "T0_EPA_NAME_INVALID"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=,,,&areaOfInterest=watershed&comid=1920776", "T0_EPA_NAME_INVALID"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=damdens,&areaOfInterest=watershed&comid=1920776", "T0_EPA_NAME_INVALID"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=,damdens&areaOfInterest=watershed&comid=1920776", "T0_EPA_NAME_INVALID"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=damdens,,pctcrop2019&areaOfInterest=watershed&comid=1920776", "T0_EPA_NAME_INVALID"),
        ("https://api.epa.gov/StreamCat/streams/metrics?name=damdens;drop&areaOfInterest=watershed&comid=1920776", "T0_EPA_NAME_INVALID"),
    ):
        try:
            c_epa_t0.get(bad_url, site_id="S4")
            raise AssertionError(f"R6/R5-H2 REGRESSION: Allowed forbidden EPA URL {bad_url}")
        except HttpGuardError as exc:
            assert exc.code == expected_code, f"Expected {expected_code} for {bad_url}, got {exc.code}"

    try:
        c_epa_t0.head(valid_sc_url, site_id="S4")
        raise AssertionError("R5 REGRESSION: Allowed HEAD on api.epa.gov!")
    except HttpGuardError as exc:
        assert exc.code == "STAGE_HOST_FORBIDDEN"

    c_epa_t1 = BoundedFederalHttpClient(stage="T1", transport=lambda m, u, h, t: MockHTTPResponse(200, b"{}"))
    try:
        c_epa_t1.get(valid_sc_url, site_id="S4")
        raise AssertionError("R5 REGRESSION: Allowed api.epa.gov in stage T1!")
    except HttpGuardError as exc:
        assert exc.code == "STAGE_HOST_FORBIDDEN"

    c_epa_redir = BoundedFederalHttpClient(
        stage="T0",
        transport=lambda m, u, h, t: MockHTTPResponse(302, b"", {"Location": "https://evil.example.org/pwn"}),
    )
    try:
        c_epa_redir.get(valid_sc_url, site_id="S4")
        raise AssertionError("R5 REGRESSION: Allowed off-allowlist redirect from api.epa.gov!")
    except HttpGuardError as exc:
        assert exc.code == "REDIRECT_HOST_BLOCKED"

    # 2. Real live-captured S4 (comid=1920776, Upper Twin Creek, OH, 31.5979 km^2) StreamCat fixture!
    s4_cand = get_site_by_id("S4")["primary"]
    s4_comid = parse_nldi_nwissite_comid({"type": "FeatureCollection", "features": [{"properties": {"comid": "1920776"}}]})
    assert s4_comid == "1920776"
    s4_live_sc = {
        "items": [
            {
                "comid": 1920776,
                "damdensws": 0.0,
                "damnrmstorws": 0.0,
                "damnidstorws": 0.0,
                "nabd_densws": 0.0,
                "pcturbop2019ws": 2.85,
                "pcturblo2019ws": 0.25,
                "pcturbmd2019ws": 0.05,
                "pcturbhi2019ws": 0.0,
                "pctcrop2019ws": 0.40,
                "pcthay2019ws": 1.50,
                "pctcarbresidws": 0.0,
                "pctglactilclayws": 0.0,
                "pctglactilloamws": 0.0,
                "pctglactilcrsws": 0.0,
                "pctglaclakefinews": 0.0,
                "pctglaclakecrsws": 0.0,
                "pctice2019ws": 0.0,
            }
        ]
    }
    p_s4 = parse_streamcat_watershed_metrics(s4_live_sc, "1920776", 31.597855)
    assert p_s4["streamcat_valid"] is True
    assert abs(p_s4["urban_pct"] - 3.15) < 1e-9
    assert abs(p_s4["total_ag_pct"] - 1.90) < 1e-9
    assert p_s4["glacial_pct"] == 0.0 and p_s4["karst_pct"] == 0.0 and p_s4["max_storage_acre_ft"] == 0.0

    def _ev_from_sc(parsed: Mapping[str, Any]) -> Dict[str, Any]:
        ok = bool(parsed["streamcat_valid"])
        return {
            "ks1_lock_ok": True, "datum": "NAD83", "outlet_lat": 38.645, "outlet_lon": -83.215,
            "proj_err_m": 0.0, "area_pub_km2": 31.597855,
            "streamcat_dam_verified": ok and (parsed["max_storage_acre_ft"] is not None),
            "damdensws": parsed["damdensws"], "nabd_densws": parsed["nabd_densws"],
            "est_n_dams": parsed["est_n_dams"], "est_nabd_dams": parsed["est_nabd_dams"],
            "upstream_max_storage_acre_ft": parsed["max_storage_acre_ft"],
            "waterbody_verified": True, "upstream_reservoir_count": 0, "excluded_waterbody_hits": 0,
            "urban_pct": parsed["urban_pct"], "total_ag_pct": parsed["total_ag_pct"],
            "glacial_pct": parsed["glacial_pct"], "ks5a_verified": ok and (parsed["glacial_pct"] is not None),
            "karst_pct": parsed["karst_pct"], "ks5b_verified": ok and (parsed["karst_pct"] is not None),
            "nhd_sink_verified": True, "upstream_sink_count": 0, "underground_conduit_count": 0,
            "karst_piracy_systems": 0,
            "dem_coverage_frac": 1.0, "wesm_verified": True, "path_a_range_ready": True, "est_fetch_bytes": 10_000_000,
        }

    ks_s4 = evaluate_kill_switches(s4_cand, _ev_from_sc(p_s4))
    assert ks_s4["all_passed"] is True, f"Expected S4 StreamCat fixture to pass: {ks_s4['failed_kill_switches']}"

    # 3. Exhaustive Fail-Closed StreamCat Sentinel, Missing-Key, Mismatch & Threshold Violations
    base_item = dict(s4_live_sc["items"][0])
    # (a) -9999, "NA", None, missing key, mismatched comid, pct > 100, 60% crop + -9999 hay -> ALL streamcat_valid=False!
    bad_payloads = [
        {"items": [{**base_item, "pcturbop2019ws": -9999}]},
        {"items": [{**base_item, "pctcarbresidws": "NA"}]},
        {"items": [{**base_item, "pctglactilloamws": None}]},
        {"items": [{k: v for k, v in base_item.items() if k != "pctice2019ws"}]},
        {"items": [{**base_item, "comid": 9999999}]},
        {"items": [{**base_item, "pcthay2019ws": 105.0}]},
        {"items": [{**base_item, "pctcrop2019ws": 60.0, "pcthay2019ws": -9999}]},
        {"items": []},
    ]
    for bp in bad_payloads:
        res_bad = parse_streamcat_watershed_metrics(bp, "1920776", 31.597855)
        assert res_bad["streamcat_valid"] is False
        ks_bad = evaluate_kill_switches(s4_cand, _ev_from_sc(res_bad))
        for kname in ("KS-3", "KS-4", "KS-5a", "KS-5b"):
            assert ks_bad["checks"][kname]["passed"] is False

    # (b) Threshold exceedances: karst 25% (>10%), glacial 12% (>5%), AND R5-H1 exact 50.0 acre-ft KS-3 lock!
    p_karst_fail = parse_streamcat_watershed_metrics({"items": [{**base_item, "pctcarbresidws": 25.0}]}, "1920776", 31.597855)
    assert p_karst_fail["streamcat_valid"] is True and evaluate_kill_switches(s4_cand, _ev_from_sc(p_karst_fail))["checks"]["KS-5b"]["passed"] is False

    p_glac_fail = parse_streamcat_watershed_metrics({"items": [{**base_item, "pctglactilloamws": 12.0}]}, "1920776", 31.597855)
    assert p_glac_fail["streamcat_valid"] is True and evaluate_kill_switches(s4_cand, _ev_from_sc(p_glac_fail))["checks"]["KS-5a"]["passed"] is False

    # R5-H1: 50.1 acre-ft and 55.0 acre-ft MUST FAIL KS-3 (CP117-A R2 §1.2 exact 50.0 acre-ft lock!), while 50.0 passes!
    stor_55_m3_km2 = (55.0 * 1233.48184) / 31.597855
    p_dam_55 = parse_streamcat_watershed_metrics({"items": [{**base_item, "damdensws": 0.05, "damnrmstorws": stor_55_m3_km2}]}, "1920776", 31.597855)
    assert p_dam_55["streamcat_valid"] is True and abs(p_dam_55["max_storage_acre_ft"] - 55.0) < 1e-6
    assert evaluate_kill_switches(s4_cand, _ev_from_sc(p_dam_55))["checks"]["KS-3"]["passed"] is False

    ev_50p1 = _ev_from_sc(p_s4)
    ev_50p1["upstream_max_storage_acre_ft"] = 50.1
    assert evaluate_kill_switches(s4_cand, ev_50p1)["checks"]["KS-3"]["passed"] is False

    ev_50p0 = _ev_from_sc(p_s4)
    ev_50p0["upstream_max_storage_acre_ft"] = 50.0
    assert evaluate_kill_switches(s4_cand, ev_50p0)["checks"]["KS-3"]["passed"] is True

    # R5-N1: Mixed-case "COMID" key in StreamCat response parses cleanly
    upper_comid_item = {("COMID" if k == "comid" else k): v for k, v in base_item.items()}
    p_upper_c = parse_streamcat_watershed_metrics({"items": [upper_comid_item]}, "1920776", 31.597855)
    assert p_upper_c["streamcat_valid"] is True and p_upper_c["streamcat_comid"] == "1920776"

    # 4. Bounded Transient Retry (504 -> 504 -> 200 succeeds; Timeout -> 200 succeeds; 404 NO retry; 3x504 fails closed!)
    assert HTTP_MAX_TRANSIENT_RETRIES == 2
    seq_504 = {"n": 0}

    def _tr_504_then_200(m: str, u: str, h: Dict[str, str], t: float) -> MockHTTPResponse:
        seq_504["n"] += 1
        if seq_504["n"] <= 2:
            return MockHTTPResponse(504, b"504 Gateway Timeout")
        return MockHTTPResponse(200, b'{"items": []}')

    c_r504 = BoundedFederalHttpClient(stage="T0", transport=_tr_504_then_200)
    resp_ok = c_r504.get("https://tnmaccess.nationalmap.gov/api/v1/products?max=50", site_id="S9")
    assert resp_ok.status_code == 200
    assert len(c_r504.calls) == 3 and [e["attempt"] for e in c_r504.calls] == [1, 2, 3]
    assert c_r504.get_count == 3 and c_r504.site_get_counts["S9"] == 3
    expected_wire = 2 * len(b"504 Gateway Timeout") + len(b'{"items": []}')
    assert c_r504.total_bytes == expected_wire and c_r504.site_bytes["S9"] == expected_wire

    # Timeout -> 200 succeeds and logs both attempts
    seq_to = {"n": 0}

    def _tr_timeout_then_200(m: str, u: str, h: Dict[str, str], t: float) -> MockHTTPResponse:
        seq_to["n"] += 1
        if seq_to["n"] == 1:
            raise TimeoutError("simulated read timeout")
        return MockHTTPResponse(200, b"ok")

    c_rto = BoundedFederalHttpClient(stage="T0", transport=_tr_timeout_then_200)
    assert c_rto.get("https://tnmaccess.nationalmap.gov/api/v1/products?max=50", site_id="S9").status_code == 200
    assert len(c_rto.calls) == 2 and c_rto.get_count == 2

    # 404 MUST NOT retry (1 attempt only!)
    c_r404 = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(404, b"not found"))
    assert c_r404.get("https://api.water.usgs.gov/nldi/linked-data/test", site_id="S7-B").status_code == 404
    assert len(c_r404.calls) == 1 and c_r404.get_count == 1

    # Persistent 504 stops after 1 + 2 = 3 attempts and returns 504 fail-closed!
    c_r504_fail = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(504, b"gateway"))
    assert c_r504_fail.get("https://tnmaccess.nationalmap.gov/api/v1/products?max=50", site_id="S9").status_code == 504
    assert len(c_r504_fail.calls) == 3 and c_r504_fail.get_count == 3

    # R11: (a) Connection: close header is ALWAYS sent!
    seen_hdrs: List[Dict[str, str]] = []

    def _hdr_capture_transport(m: str, u: str, h: Dict[str, str], t: float) -> MockHTTPResponse:
        seen_hdrs.append(dict(h))
        return MockHTTPResponse(200, b"ok")

    c_r11_hdr = BoundedFederalHttpClient(stage="T0", transport=_hdr_capture_transport)
    assert c_r11_hdr.get(
        "https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07362579",
        site_id="S6",
        extra_headers={"connection": "keep-alive", "X-Test": "1"},
    ).status_code == 200
    assert len(seen_hdrs) == 1 and seen_hdrs[0].get("Connection") == "close"
    assert "connection" not in seen_hdrs[0] and seen_hdrs[0].get("X-Test") == "1"

    # R12 (R11-H1): requests.exceptions.ConnectTimeout (subclass of BOTH ConnectionError & Timeout!) MUST retry!
    seq_ct = {"n": 0}

    def _tr_connect_timeout_then_200(m: str, u: str, h: Dict[str, str], t: float) -> MockHTTPResponse:
        seq_ct["n"] += 1
        if seq_ct["n"] == 1:
            raise requests.exceptions.ConnectTimeout("simulated TCP connect timeout")
        return MockHTTPResponse(200, b"recovered_connect_timeout")

    c_r12_ct = BoundedFederalHttpClient(stage="T0", transport=_tr_connect_timeout_then_200)
    resp_ct = c_r12_ct.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07362579", site_id="S6")
    assert resp_ct.status_code == 200 and resp_ct.content == b"recovered_connect_timeout"
    assert len(c_r12_ct.calls) == 2 and c_r12_ct.get_count == 2 and c_r12_ct.site_get_counts["S6"] == 2

    # R12: Mid-stream RemoteDisconnected after yielding partial chunk resets dest_file cleanly & charges ALL wire bytes!
    class _MidStreamDropResp:
        def __init__(self) -> None:
            self.status_code = 200
            self.headers = {"Content-Type": "text/plain"}
        def iter_content(self, chunk_size: int = 65536) -> Iterable[bytes]:
            yield b"PARTIAL_10"
            raise http.client.RemoteDisconnected("mid-stream close")
        def close(self) -> None:
            pass

    seq_ms = {"n": 0}

    def _tr_midstream_drop_then_200(m: str, u: str, h: Dict[str, str], t: float) -> Any:
        seq_ms["n"] += 1
        if seq_ms["n"] == 1:
            return _MidStreamDropResp()
        return MockHTTPResponse(200, b"CLEAN_FULL_BODY")

    c_r12_ms = BoundedFederalHttpClient(stage="T0", transport=_tr_midstream_drop_then_200)
    buf_ms = io.BytesIO()
    assert c_r12_ms.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07362579", site_id="S6", dest_file=buf_ms).status_code == 200
    assert buf_ms.getvalue() == b"CLEAN_FULL_BODY"
    assert len(c_r12_ms.calls) == 2 and c_r12_ms.total_bytes == len(b"PARTIAL_10") + len(b"CLEAN_FULL_BODY")

    # R11: (b) ConnectionError wrapping RemoteDisconnected (exact urllib3/requests nested-tuple shape) retries & succeeds!
    seq_rd = {"n": 0}

    def _tr_remote_disconnected_then_200(m: str, u: str, h: Dict[str, str], t: float) -> MockHTTPResponse:
        seq_rd["n"] += 1
        if seq_rd["n"] == 1:
            inner = Exception("Connection aborted.", http.client.RemoteDisconnected("Remote end closed connection without response"))
            raise requests.exceptions.ConnectionError(inner)
        return MockHTTPResponse(200, b"recovered_nwis")

    c_r11_rd = BoundedFederalHttpClient(stage="T0", transport=_tr_remote_disconnected_then_200)
    resp_rd = c_r11_rd.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07362579", site_id="S6")
    assert resp_rd.status_code == 200 and resp_rd.content == b"recovered_nwis"
    assert len(c_r11_rd.calls) == 2 and c_r11_rd.get_count == 2 and c_r11_rd.site_get_counts["S6"] == 2

    # Also verify ConnectionResetError wrapped in ConnectionError retries & resets dest_file cleanly!
    seq_cr = {"n": 0}

    def _tr_conn_reset_then_200(m: str, u: str, h: Dict[str, str], t: float) -> MockHTTPResponse:
        seq_cr["n"] += 1
        if seq_cr["n"] == 1:
            raise requests.exceptions.ConnectionError(ConnectionResetError(54, "Connection reset by peer"))
        return MockHTTPResponse(200, b"clean_body")

    c_r11_cr = BoundedFederalHttpClient(stage="T0", transport=_tr_conn_reset_then_200)
    buf_cr = io.BytesIO()
    assert c_r11_cr.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07362579", site_id="S6", dest_file=buf_cr).status_code == 200
    assert buf_cr.getvalue() == b"clean_body" and len(c_r11_cr.calls) == 2

    # R11 / R11-N1: DNS NameResolutionError, SSLError, generic ConnectionError, AND mixed SSLError+RemoteDisconnected MUST NOT retry!
    class _MockNameResolutionError(Exception):
        pass

    class _MockMaxRetryWithReason(Exception):
        def __init__(self, reason: Exception) -> None:
            super().__init__("max retries")
            self.reason = reason

    mixed_ssl_rd = requests.exceptions.ConnectionError(
        (
            http.client.RemoteDisconnected("closed"),
            _MockMaxRetryWithReason(requests.exceptions.SSLError("tls handshake failed")),
        )
    )
    for non_retry_exc in (
        requests.exceptions.ConnectionError(_MockNameResolutionError("Failed to resolve host")),
        requests.exceptions.SSLError("certificate verify failed"),
        requests.exceptions.ConnectionError("Connection refused"),
        mixed_ssl_rd,
    ):
        def _tr_no_retry(m: str, u: str, h: Dict[str, str], t: float, _e: Exception = non_retry_exc) -> MockHTTPResponse:
            raise _e

        c_nr = BoundedFederalHttpClient(stage="T0", transport=_tr_no_retry)
        try:
            c_nr.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07362579", site_id="S6")
            raise AssertionError("Expected non-retryable ConnectionError/SSLError to raise!")
        except requests.exceptions.RequestException:
            pass
        assert len(c_nr.calls) == 1 and c_nr.get_count == 1, f"R11 REGRESSION: Retried {non_retry_exc!r} ({len(c_nr.calls)} calls)!"

    # HttpGuardError and HttpBudgetExceededError NEVER retry (1 attempt only!)
    c_no_retry_guard = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(504, b"x"))
    try:
        c_no_retry_guard.get("https://evil.example.org/pwn", site_id="S9")
        raise AssertionError("Expected HttpGuardError")
    except HttpGuardError:
        pass
    assert len(c_no_retry_guard.calls) == 1 and c_no_retry_guard.get_count == 0

    c_no_retry_cap = BoundedFederalHttpClient(
        stage="T0",
        max_bytes_per_request=8,
        transport=lambda m, u, h, t: MockHTTPResponse(200, b"0123456789ABCDEF", {"Content-Length": "16"}),
    )
    try:
        c_no_retry_cap.get("https://tnmaccess.nationalmap.gov/api/v1/products?max=50", site_id="S9")
        raise AssertionError("Expected HttpBudgetExceededError")
    except HttpBudgetExceededError:
        pass
    assert len(c_no_retry_cap.calls) == 1 and c_no_retry_cap.get_count == 1

    # Bool injection on float fields fails closed in evaluate_kill_switches
    for bool_fld, ks_id, bool_val in (
        ("urban_pct", "KS-4", False),
        ("glacial_pct", "KS-5a", False),
        ("karst_pct", "KS-5b", False),
        ("dem_coverage_frac", "KS-6", True),
    ):
        ev_bool = _ev_from_sc(p_s4)
        ev_bool[bool_fld] = bool_val
        assert evaluate_kill_switches(s4_cand, ev_bool)["checks"][ks_id]["passed"] is False

    # 5. R5-H3 & R5-N2: S7 worst-case 3-candidate (parent NWIS + Cand1 non-numeric comid R5-N2 / Cand1 out-of-bbox + Cand2 out-of-bbox + Cand3 out-of-bbox)
    #    + 2 transient TNM 504 retries MUST succeed cleanly under T0_MAX_GETS_PER_SITE=20 without SITE_GET_COUNT_CAP_EXCEEDED!
    s7_cand = get_site_by_id("S7")["primary"]
    s7_tnm_calls = {"n": 0}

    def _s7_worst_case_retry_transport(method: str, url: str, headers: Dict[str, str], timeout: float) -> MockHTTPResponse:
        if "waterservices.usgs.gov/nwis/site" in url:
            return MockHTTPResponse(
                200,
                b"agency_cd\tsite_no\tstation_nm\tdec_lat_va\tdec_long_va\tdec_coord_datum_cd\tdrain_area_va\talt_va\talt_datum_cd\n"
                b"5s\t15s\t50s\t12s\t12s\t6s\t10s\t10s\t10s\n"
                b"USGS\t09430600\tMOGOLLON CREEK NEAR CLIFF, NM\t33.167\t-108.650\tNAD83\t69.0\t5440.0\tNAVD88\n",
            )
        if "NHDPlus_HR/MapServer/12/query" in url:
            return MockHTTPResponse(
                200,
                json.dumps({"features": [{"attributes": {"huc12": "150400010501", "name": "Upper Mogollon", "states": "NM"}, "geometry": {"rings": [[[-108.76, 33.14], [-108.48, 33.14], [-108.48, 33.36], [-108.76, 33.36], [-108.76, 33.14]]]}}]}).encode("utf-8"),
            )
        if "NHDPlus_HR/MapServer/9/query" in url:
            # One reservoir intersecting Cand 1 & Cand 2 basins, zero in Cand 3
            return MockHTTPResponse(
                200,
                json.dumps({"features": [{"attributes": {"gnis_name": "Mock Stock Pond", "ftype": 436, "fcode": 43600, "areasqkm": 0.25}, "geometry": {"rings": [[[-108.64, 33.17], [-108.62, 33.17], [-108.62, 33.19], [-108.64, 33.19], [-108.64, 33.17]]]}}]}).encode("utf-8"),
            )
        if "NHDPlus_HR/MapServer/3/query" in url:
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "features": [
                            {"attributes": {"nhdplusid": 7001, "gnis_name": "Mogollon Creek", "totdasqkm": 38.0, "streamorde": 4, "tonode": 71, "reachcode": "150400010001"}, "geometry": {"paths": [[[-108.65, 33.20], [-108.65, 33.18]]]}},
                            {"attributes": {"nhdplusid": 7002, "gnis_name": "Mogollon Creek", "totdasqkm": 31.0, "streamorde": 3, "tonode": 72, "reachcode": "150400010002"}, "geometry": {"paths": [[[-108.61, 33.24], [-108.61, 33.22]]]}},
                            {"attributes": {"nhdplusid": 7003, "gnis_name": "Mogollon Creek", "totdasqkm": 24.5, "streamorde": 3, "tonode": 73, "reachcode": "150400010003"}, "geometry": {"paths": [[[-108.56, 33.29], [-108.56, 33.27]]]}},
                        ]
                    }
                ).encode("utf-8"),
            )
        if "/comid/position" in url:
            if "-108.65" in url:
                return MockHTTPResponse(200, json.dumps({"features": [{"properties": {"identifier": "77001"}}]}).encode("utf-8"))
            if "-108.61" in url:
                return MockHTTPResponse(200, json.dumps({"features": [{"properties": {"identifier": "77002"}}]}).encode("utf-8"))
            return MockHTTPResponse(200, json.dumps({"features": [{"properties": {"identifier": "77003"}}]}).encode("utf-8"))
        if "/comid/77001/basin" in url:
            # Out-of-search-bbox (triggers extra_wb) + contains Mock Stock Pond -> skipped
            return MockHTTPResponse(200, json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-108.78, 33.16], [-108.55, 33.16], [-108.55, 33.32], [-108.78, 33.32], [-108.78, 33.16]]]}}]}).encode("utf-8"))
        if "/comid/77002/basin" in url:
            # Out-of-search-bbox (triggers extra_wb) + contains Mock Stock Pond -> skipped
            return MockHTTPResponse(200, json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-108.78, 33.16], [-108.55, 33.16], [-108.55, 33.34], [-108.78, 33.34], [-108.78, 33.16]]]}}]}).encode("utf-8"))
        if "/comid/77003/basin" in url:
            # Out-of-search-bbox (triggers extra_wb) + reservoir-free -> SELECTED!
            return MockHTTPResponse(200, json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[-108.60, 33.24], [-108.45, 33.24], [-108.45, 33.36], [-108.60, 33.36], [-108.60, 33.24]]]}}]}).encode("utf-8"))
        if "api.epa.gov/StreamCat/streams/metrics" in url:
            return MockHTTPResponse(200, _mock_streamcat_json("77003"))
        if "NHDPlus_HR/MapServer/1/query" in url:
            return MockHTTPResponse(200, json.dumps({"features": []}).encode("utf-8"))
        if "tnmaccess.nationalmap.gov" in url:
            s7_tnm_calls["n"] += 1
            if s7_tnm_calls["n"] <= 2:
                return MockHTTPResponse(504, b"504 Gateway Timeout")
            return MockHTTPResponse(
                200,
                json.dumps(
                    {
                        "total": 1,
                        "items": [
                            {"title": "USGS 1/3 Arc Second n34w109 20260401", "publicationDate": "2026-04-01", "sizeInBytes": 412000000, "downloadURL": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n34w109/USGS_13_n34w109.tif"},
                        ],
                    }
                ).encode("utf-8"),
            )
        if "prd-tnm.s3.amazonaws.com" in url and method == "HEAD":
            return MockHTTPResponse(200, b"", {"Accept-Ranges": "bytes", "Content-Length": "412000000"})
        if "3DEPElevationIndex/MapServer/24/query" in url:
            return MockHTTPResponse(200, json.dumps({"features": [{"attributes": {"workunit": "NM_Gila_2021"}}]}).encode("utf-8"))
        return MockHTTPResponse(404, b"{}")

    c_s7 = BoundedFederalHttpClient(stage="T0", transport=_s7_worst_case_retry_transport)
    ev_s7 = collect_candidate_evidence(c_s7, "S7", s7_cand)
    ks_s7 = evaluate_kill_switches(s7_cand, ev_s7)
    assert ks_s7["all_passed"] is True, f"R5-H3 REGRESSION: S7 3-cand+2x504 failed: {ks_s7['failed_kill_switches']}"
    assert ev_s7["outlet_meta"]["NHDPlusID"] == 7003
    assert s7_tnm_calls["n"] == 3 and c_s7.site_get_counts["S7"] == 19 <= T0_MAX_GETS_PER_SITE

    # R5-N2: Non-numeric comid from /comid/position is skipped cleanly BEFORE hitting /basin!
    basin_hits_bad_comid: List[str] = []

    def _s7_bad_comid_transport(method: str, url: str, headers: Dict[str, str], timeout: float) -> MockHTTPResponse:
        if "/comid/position" in url and "-108.65" in url:
            return MockHTTPResponse(200, json.dumps({"features": [{"properties": {"identifier": "bad-comid"}}]}).encode("utf-8"))
        if "/comid/bad-comid/basin" in url:
            basin_hits_bad_comid.append(url)
        return _s7_worst_case_retry_transport(method, url, headers, timeout)

    s7_tnm_calls["n"] = 0
    c_s7_n2 = BoundedFederalHttpClient(stage="T0", transport=_s7_bad_comid_transport)
    ev_s7_n2 = collect_candidate_evidence(c_s7_n2, "S7", s7_cand)
    assert len(basin_hits_bad_comid) == 0, "R5-N2 REGRESSION: Issued /basin for non-numeric comid!"
    assert ev_s7_n2["outlet_meta"]["skipped_waterbody_candidates"][0]["reason"] == "NLDI_COMID_INVALID"
    assert ev_s7_n2["outlet_meta"]["NHDPlusID"] == 7003

    return {
        "R5_H1_exact_50af_ks3_lock": True,
        "R5_H2_exact_canonical_epa_scoping": True,
        "R5_H3_s7_3cand_out_of_bbox_plus_2x504_gets": c_s7.site_get_counts["S7"],
        "R5_N1_uppercase_comid_parsed": True,
        "R5_N2_non_numeric_pos_comid_skipped_pre_basin": True,
        "s4_comid_1920776_exact_pass": True,
        "streamcat_sentinel_and_threshold_fail_closed": True,
        "transient_504_and_timeout_retries_logged": True,
        "r11_r12_connect_timeout_midstream_and_ssl_graph_guards": True,
        "guard_and_cap_non_retry_and_bool_fail_closed": True,
        "s5b_backup_gage_01627400": True,
    }


# ==============================================================================
# T12: R8 DETERMINISTIC GATE-9S-T1 GATE-C1-FAIL -> PREREGISTERED S_k-B PROMOTION SUITE
# ==============================================================================

def test_t12_r8_t1_backup_promotion_suite() -> Dict[str, Any]:
    """Prove all 4 R8 T1 backup promotion invariants offline with zero real network calls."""
    # Build clean synthetic closed bowl 10 m GeoTIFF (210x210 px -> 84x84 @ 25 m)
    ny_f, nx_f = 84, 84
    yy_f, xx_f = np.mgrid[0:ny_f, 0:nx_f].astype(np.float64)
    rad = np.hypot(yy_f - 42.0, xx_f - 42.0)
    in_bowl = rad <= 18.0
    z_in = 500.0 + 6.0 * np.hypot(yy_f - 24.0, xx_f - 42.0)
    z_out = 760.0 - 5.0 * (rad - 18.0)
    z_closed = np.where(in_bowl, z_in, z_out)
    for rr_slot in range(0, 25):
        z_closed[rr_slot, 42] = 440.0 + 2.5 * float(rr_slot)
    z_10m_s2n = np.repeat(np.repeat(z_closed, 5, axis=0), 5, axis=1)[::2, ::2].astype(np.float32)
    z_10m_n2s = z_10m_s2n[::-1, :]
    tif_ok = build_synthetic_geotiff_bytes(
        z_10m_n2s, x_tie=500000.0, y_tie=4002100.0, sx=10.0, sy=10.0,
        tiled=False, tile_h=21, compression=8, predictor=3, model_type_1024=1, crs_key_id=3072, crs_epsg=26915,
    )
    probe_delin = delineate_closed_watershed(
        z_closed, {"E_min": 500000.0, "E_max": 502100.0, "N_min": 4000000.0, "N_max": 4002100.0},
        501062.5, 4000612.5, 0.635, dx_m=25.0,
    )
    exact_area_km2 = probe_delin["metrics"]["area_delin_km2"]
    s1_rec = build_offline_s1_verified_entry(SITE_ROSTER[0])

    def _build_roster(
        tmp_dir: Path,
        name: str,
        *,
        s6_area_factor: float = 1.162,
        s6_already_backup: bool = False,
        t0_bytes: Any = 542815,
        t0_gets: Any = 102,
        t0_heads: Any = 13,
        omit_key: Optional[str] = None,
    ) -> Path:
        sites_9 = [s1_rec]
        for k in range(2, 10):
            base_s = SITE_ROSTER[k - 1]
            use_bkp = (k == 6 and s6_already_backup)
            cand = base_s["backup"] if use_bkp else base_s["primary"]
            sites_9.append(
                {
                    "site_id": f"S{k}",
                    "slug": str(cand.get("slug", base_s["slug"])),
                    "split": base_s["split"],
                    "split_group": base_s["split_group"],
                    "selected_role": ("BACKUP_PROMOTED" if use_bkp else "PRIMARY"),
                    "promoted_backup": bool(use_bkp),
                    "candidate_id": str(cand["candidate_id"]),
                    "name": cand["name"],
                    "state": cand["state"],
                    "province": cand["province"],
                    "evidence": {
                        "utm_zone": 15,
                        "utm_bounds_750m": {"E_min": 500000.0, "E_max": 502100.0, "N_min": 4000000.0, "N_max": 4002100.0},
                        "outlet_utm_e_m": 501062.5,
                        "outlet_utm_n_m": 4000612.5,
                        "area_pub_km2": (exact_area_km2 / s6_area_factor) if k == 6 else exact_area_km2,
                        "path_a_range_ready": False,
                        "path_b_live_verified": True,
                        "cog_tiles": [],
                    },
                    "kill_switches": {"prelocked_priors": compute_regime_p_parameters(cand["LithClass"], cand["ClimateClass"], cand["U_lit_mm_yr"])},
                }
            )
        robj: Dict[str, Any] = {
            "gate_t0_passed": True,
            "n_verified": 9,
            "t0_http_total_bytes": t0_bytes,
            "t0_http_get_requests": t0_gets,
            "t0_http_head_requests": t0_heads,
            "sites": sites_9,
        }
        if omit_key is not None:
            robj.pop(omit_key, None)
        robj["roster_sha256"] = hashlib.sha256(json.dumps(robj, sort_keys=True).encode("utf-8")).hexdigest()
        rp = tmp_dir / name
        rp.write_text(json.dumps(robj), encoding="utf-8")
        return rp

    def _make_bkp_t0_ev(cand: Mapping[str, Any], *, pass_t0: bool = True, area_for_t1: float = exact_area_km2) -> Dict[str, Any]:
        # Note: KS-2 requires area_pub_km2 in [8, 45] km^2, while T1 synthetic DEM delineates exact_area_km2;
        # we test KS-1..KS-7 via real evaluate_kill_switches, and for T1 synthetic DEM closure we scale the
        # synthetic GeoTIFF's published area ONLY via a clean T0 evidence dict or test KS-2 separately.
        return {
            "ks1_lock_ok": True,
            "datum": "NAD83",
            "outlet_lat": 35.72,
            "outlet_lon": -92.95,
            "outlet_utm_e_m": 501062.5,
            "outlet_utm_n_m": 4000612.5,
            "utm_zone": 15,
            "utm_bounds_750m": {"E_min": 500000.0, "E_max": 502100.0, "N_min": 4000000.0, "N_max": 4002100.0},
            "proj_err_m": 0.0,
            "area_pub_km2": area_for_t1,
            "streamcat_valid": True,
            "streamcat_dam_verified": True,
            "damdensws": 0.0,
            "nabd_densws": 0.0,
            "damnrmstorws": 0.0,
            "damnidstorws": 0.0,
            "est_n_dams": 0.0,
            "est_nabd_dams": 0.0,
            "upstream_max_storage_acre_ft": 0.0,
            "waterbody_verified": True,
            "upstream_reservoir_count": 0,
            "excluded_waterbody_hits": 0,
            "urban_pct": 1.0,
            "total_ag_pct": (42.0 if not pass_t0 else 3.0),
            "glacial_pct": 0.0,
            "ks5a_verified": True,
            "karst_pct": 0.0,
            "ks5b_verified": True,
            "nhd_sink_verified": True,
            "upstream_sink_count": 0,
            "underground_conduit_count": 0,
            "karst_piracy_systems": 0,
            "dem_coverage_frac": 1.0,
            "wesm_verified": True,
            "path_a_range_ready": False,
            "path_b_live_verified": True,
            "est_fetch_bytes": len(tif_ok),
            "cog_tiles": [],
        }

    # Build a synthetic bowl with realistic ~12.25 km^2 area (so KS-2 [8, 45] km^2 passes natively too!)
    # Rather than building a huge GeoTIFF, scale dx_m=25 m on a 256x256 (6.4 km x 6.4 km) grid -> ~16 km^2!
    ny_b, nx_b = 256, 256
    yy_b, xx_b = np.mgrid[0:ny_b, 0:nx_b].astype(np.float64)
    rad_b = np.hypot(yy_b - 128.0, xx_b - 128.0)
    in_b = rad_b <= 90.0  # pi * (90*25)^2 = 15.90 km^2 (cleanly inside KS-2 [8, 45] km^2 AND >= 950 m 4-side collar!)
    z_in_b = 400.0 + 3.0 * np.hypot(yy_b - 38.0, xx_b - 128.0)
    z_out_b = 980.0 - 4.0 * (rad_b - 90.0)
    z_big = np.where(in_b, z_in_b, z_out_b)
    for rr_s in range(0, 39):
        z_big[rr_s, 128] = 350.0 + 1.2 * float(rr_s)
    # 10 m UTM GeoTIFF for [500000..506400, 4000000..4006400] -> 640 x 640 px float32 Deflate+P3 (~150 KiB!)
    z_big_10m = np.repeat(np.repeat(z_big, 5, axis=0), 5, axis=1)[::2, ::2].astype(np.float32)[::-1, :]
    tif_big = build_synthetic_geotiff_bytes(
        z_big_10m, x_tie=500000.0, y_tie=4006400.0, sx=10.0, sy=10.0,
        tiled=False, tile_h=64, compression=8, predictor=3, model_type_1024=1, crs_key_id=3072, crs_epsg=26915,
    )
    probe_big = delineate_closed_watershed(
        z_big, {"E_min": 500000.0, "E_max": 506400.0, "N_min": 4000000.0, "N_max": 4006400.0},
        500000.0 + 128.5 * 25.0, 4000000.0 + 38.5 * 25.0, 15.9, dx_m=25.0,
    )
    big_area_km2 = probe_big["metrics"]["area_delin_km2"]
    assert 14.0 <= big_area_km2 <= 18.0 and probe_big["gate_c1_all_passed"] is True

    tmp_r8 = Path(tempfile.mkdtemp(prefix="cp117b_t12_r8_"))
    try:
        # (a) Primary S6 fails Gate C1 (+16.2% rel_area_err > 10% hard closure!) -> primary .npz unlinked ->
        #     strict stage="T0" client runs KS-1..KS-7 on S6-B -> S6-B passes T0 + 13/13 Gate C1 ->
        #     promoted_at_stage="T1", primary+backup T1 wire bytes charged against S6 80 MB/site cap,
        #     and t1_backup_t0_http_ledger.json persisted inside finally: and counted inside 30 MiB archive!
        def _t1_tr_big(m: str, u: str, h: Dict[str, str], t: float) -> MockHTTPResponse:
            if "4006400" in u or "506400" in u:
                return MockHTTPResponse(200, tif_big, {"Content-Length": str(len(tif_big))})
            return MockHTTPResponse(200, tif_ok, {"Content-Length": str(len(tif_ok))})

        r_a = _build_roster(tmp_r8, "r_a.json", s6_area_factor=1.162, s6_already_backup=False)
        t0_calls_seen: List[str] = []

        def _bkp_t0_collector_pass(t0_c: BoundedFederalHttpClient, bkp_cid: str, bkp_spec: Mapping[str, Any]) -> Dict[str, Any]:
            assert t0_c.stage == "T0"
            t0_c.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07056000", site_id=bkp_cid)
            t0_calls_seen.append(bkp_cid)
            ev = _make_bkp_t0_ev(bkp_spec, pass_t0=True, area_for_t1=big_area_km2)
            ev["utm_bounds_750m"] = {"E_min": 500000.0, "E_max": 506400.0, "N_min": 4000000.0, "N_max": 4006400.0}
            ev["outlet_utm_e_m"] = 500000.0 + 128.5 * 25.0
            ev["outlet_utm_n_m"] = 4000000.0 + 38.5 * 25.0
            return ev

        c_t1_a = BoundedFederalHttpClient(stage="T1", transport=_t1_tr_big)
        c_t0_a = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"mock_nwis"))
        out_a = tmp_r8 / "case_a"
        man_a = run_gate_t1_pipeline(
            r_a, out_a, http_client=c_t1_a, backup_t0_client=c_t0_a,
            backup_t0_collector=_bkp_t0_collector_pass, freeze_chmod_0444=False,
        )
        assert man_a["gate_c1_all_9_passed"] is True and man_a["gate_t1_status"] == "PASS_9_OF_9_GATE_C1"
        assert man_a["n_backups_promoted_t1"] == 1 and t0_calls_seen == ["S6-B"]
        s6_a = {s["site_id"]: s for s in man_a["sites"]}["S6"]
        assert s6_a["candidate_id"] == "S6-B" and s6_a["promoted_backup"] is True and s6_a["promoted_at_stage"] == "T1"
        assert s6_a["t1_primary_failure_receipt"]["candidate_id"] == "S6"
        assert s6_a["t1_primary_failure_receipt"]["primary_npz_unlinked"] is True
        # Primary failed .npz MUST NOT exist; promoted backup .npz MUST exist!
        assert not (out_a / "frozen_dems" / "S6_south_alum_creek_ar_25m_frozen.npz").exists()
        assert (out_a / "frozen_dems" / "S6_jack_creek_ar_25m_frozen.npz").is_file()
        # Both primary + backup T1 wire bytes charged honestly to site_id="S6" AND total_bytes!
        expected_s6_wire = len(tif_ok) + len(tif_big)
        assert c_t1_a.site_bytes["S6"] == expected_s6_wire and s6_a["http_bytes_fetched"] == expected_s6_wire
        assert (out_a / "t1_backup_t0_http_ledger.json").is_file()
        assert man_a["backup_t0_http_ledger"]["filename"] == "t1_backup_t0_http_ledger.json"

        # Verify stage="T1" client rejected if passed as backup_t0_client!
        try:
            run_gate_t1_pipeline(
                r_a, tmp_r8 / "bad_stage",
                http_client=BoundedFederalHttpClient(stage="T1", transport=_t1_tr_big),
                backup_t0_client=BoundedFederalHttpClient(stage="T1", transport=_t1_tr_big),
                freeze_chmod_0444=False,
            )
            raise AssertionError("R8 REGRESSION: Accepted stage='T1' as backup_t0_client!")
        except HttpGuardError as exc:
            assert exc.code == "T1_BACKUP_T0_CLIENT_WRONG_STAGE"

        # (b) Already T0-promoted backup (promoted_backup=True) fails T1 -> NO second backup attempted -> HOLD_GATE_C1_FAIL!
        r_b = _build_roster(tmp_r8, "r_b.json", s6_area_factor=1.162, s6_already_backup=True)
        b_t0_called = {"n": 0}

        def _bkp_t0_should_not_run(t0_c: BoundedFederalHttpClient, cid: str, spec: Mapping[str, Any]) -> Dict[str, Any]:
            b_t0_called["n"] += 1
            return _make_bkp_t0_ev(spec)

        out_b = tmp_r8 / "case_b"
        man_b = run_gate_t1_pipeline(
            r_b, out_b,
            http_client=BoundedFederalHttpClient(stage="T1", transport=_t1_tr_big),
            backup_t0_client=BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"x")),
            backup_t0_collector=_bkp_t0_should_not_run,
            freeze_chmod_0444=True,  # Must NOT chmod 0444 on HOLD!
        )
        assert b_t0_called["n"] == 0, "R8 REGRESSION: Attempted second backup on already-T0-promoted backup!"
        assert man_b["gate_c1_all_9_passed"] is False and man_b["gate_t1_status"] == "HOLD_GATE_C1_FAIL"
        assert man_b["n_sites_frozen"] == 8 and man_b["n_sites_failed"] == 1  # evaluated ALL 9 sites!
        assert (out_b / "t1_failure_report.json").is_file() and (out_b / "t1_http_ledger.json").is_file()
        assert not (out_b / "t1_backup_t0_http_ledger.json").exists()
        assert (out_b / "t1_failure_report.json").stat().st_mode & 0o200  # still writable (NO 0o444 freeze!)

        # (c) Backup S6-B fails T0 (ag=42% > 35%) -> evaluates remaining sites S7..S9 -> writes failure report + BOTH ledgers -> HOLD!
        out_c = tmp_r8 / "case_c"
        c_t0_fail = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"mock_t0"))

        def _bkp_t0_fail_ks4(t0_c: BoundedFederalHttpClient, cid: str, spec: Mapping[str, Any]) -> Dict[str, Any]:
            t0_c.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07056000", site_id=cid)
            return _make_bkp_t0_ev(spec, pass_t0=False, area_for_t1=big_area_km2)

        man_c = run_gate_t1_pipeline(
            r_a, out_c,
            http_client=BoundedFederalHttpClient(stage="T1", transport=_t1_tr_big),
            backup_t0_client=c_t0_fail,
            backup_t0_collector=_bkp_t0_fail_ks4,
            freeze_chmod_0444=True,
        )
        assert man_c["gate_c1_all_9_passed"] is False and man_c["gate_t1_status"] == "HOLD_GATE_C1_FAIL"
        assert man_c["n_sites_frozen"] == 8 and man_c["n_sites_failed"] == 1
        assert "KS-4" in man_c["gate_c1_failed_sites"][0]["failed_checks"]
        assert (out_c / "t1_failure_report.json").is_file()
        assert (out_c / "t1_http_ledger.json").is_file()
        assert (out_c / "t1_backup_t0_http_ledger.json").is_file()
        assert (out_c / "t1_failure_report.json").stat().st_mode & 0o200  # NO 0o444 freeze!

        # (c2) Backup S6-B passes T0, then FAILS T1 Gate C1 (area mismatch) -> unlinks backup .npz, evaluates S7..S9 -> HOLD!
        out_c2 = tmp_r8 / "case_c2"
        c_t0_c2 = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"mock_t0"))

        def _bkp_t0_pass_but_t1_c1_fail(t0_c: BoundedFederalHttpClient, cid: str, spec: Mapping[str, Any]) -> Dict[str, Any]:
            t0_c.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07056000", site_id=cid)
            ev = _make_bkp_t0_ev(spec, pass_t0=True, area_for_t1=big_area_km2 / 1.08)  # 8% > 5% strict Gate C1!
            ev["utm_bounds_750m"] = {"E_min": 500000.0, "E_max": 506400.0, "N_min": 4000000.0, "N_max": 4006400.0}
            ev["outlet_utm_e_m"] = 500000.0 + 128.5 * 25.0
            ev["outlet_utm_n_m"] = 4000000.0 + 38.5 * 25.0
            return ev

        man_c2 = run_gate_t1_pipeline(
            r_a, out_c2,
            http_client=BoundedFederalHttpClient(stage="T1", transport=_t1_tr_big),
            backup_t0_client=c_t0_c2,
            backup_t0_collector=_bkp_t0_pass_but_t1_c1_fail,
            freeze_chmod_0444=True,
        )
        assert man_c2["gate_c1_all_9_passed"] is False and man_c2["gate_t1_status"] == "HOLD_GATE_C1_FAIL"
        assert man_c2["n_sites_frozen"] == 8 and man_c2["n_sites_failed"] == 1
        assert "rel_area_err_le_0p05" in man_c2["gate_c1_failed_sites"][0]["failed_checks"]
        assert not (out_c2 / "frozen_dems" / "S6_jack_creek_ar_25m_frozen.npz").exists()
        assert (out_c2 / "t1_failure_report.json").stat().st_mode & 0o200  # NO 0o444 freeze!

        # (d) HttpBudgetExceededError AND HttpGuardError during T1 MUST abort immediately (NEVER caught as Gate C1 fallback!)
        out_d = tmp_r8 / "case_d"
        c_t1_tiny_cap = BoundedFederalHttpClient(
            stage="T1",
            max_bytes_per_site=len(tif_ok) + 100,  # primary S6 fits, backup S6-B blows 80 MB/site cap!
            transport=_t1_tr_big,
        )
        c_t0_d = BoundedFederalHttpClient(stage="T0", transport=lambda m, u, h, t: MockHTTPResponse(200, b"mock_t0"))
        try:
            run_gate_t1_pipeline(
                r_a, out_d,
                http_client=c_t1_tiny_cap,
                backup_t0_client=c_t0_d,
                backup_t0_collector=_bkp_t0_collector_pass,
                freeze_chmod_0444=False,
            )
            raise AssertionError("R8 REGRESSION: Swallowed HttpBudgetExceededError during T1 backup fetch!")
        except HttpBudgetExceededError:
            pass
        assert (out_d / "t1_http_ledger.json").is_file()
        assert (out_d / "t1_backup_t0_http_ledger.json").is_file()

        # HttpGuardError (e.g. redirect off allowlist on S2) aborts immediately without promoting S2-B!
        out_d2 = tmp_r8 / "case_d2"
        c_t1_guard = BoundedFederalHttpClient(
            stage="T1",
            transport=lambda m, u, h, t: MockHTTPResponse(302, b"", {"Location": "https://evil.example.org/pwn"}),
        )
        try:
            run_gate_t1_pipeline(r_a, out_d2, http_client=c_t1_guard, freeze_chmod_0444=False)
            raise AssertionError("R8 REGRESSION: Swallowed HttpGuardError during T1!")
        except HttpGuardError as exc:
            assert exc.code == "REDIRECT_HOST_BLOCKED"
        assert (out_d2 / "t1_http_ledger.json").is_file()
        assert not (out_d2 / "t1_backup_t0_http_ledger.json").exists()

        # (e) R8-H1: Default backup_t0_client=None cumulative byte/GET/HEAD caps & fail-closed prior-counter validation!
        # (i) Live R6 counters (542,815 B, 102 GETs, 13 HEADs) -> exact remaining (2,812,628 B, 58 GETs, 35 HEADs)!
        observed_default_caps: Dict[str, int] = {}

        def _inspect_default_client_collector(t0_c: BoundedFederalHttpClient, cid: str, spec: Mapping[str, Any]) -> Dict[str, Any]:
            assert t0_c.stage == "T0"
            observed_default_caps["max_total_bytes"] = t0_c.max_total_bytes
            observed_default_caps["max_requests"] = t0_c.max_requests
            observed_default_caps["max_head_requests"] = t0_c.max_head_requests
            observed_default_caps["max_gets_per_site"] = t0_c.max_gets_per_site
            # Attach mock transport in-memory (0 real sockets!) and verify normal request works cleanly
            t0_c.transport = lambda m, u, h, t: MockHTTPResponse(200, b"mock_nwis_r9")
            t0_c.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07056000", site_id=cid)
            ev = _make_bkp_t0_ev(spec, pass_t0=True, area_for_t1=big_area_km2)
            ev["utm_bounds_750m"] = {"E_min": 500000.0, "E_max": 506400.0, "N_min": 4000000.0, "N_max": 4006400.0}
            ev["outlet_utm_e_m"] = 500000.0 + 128.5 * 25.0
            ev["outlet_utm_n_m"] = 4000000.0 + 38.5 * 25.0
            ev["outlet_meta"] = {"NHDPlusID": 66001, "ToNode": 661, "nldi_comid": "777001"}
            ev["wesm_projects"] = ["AR_Ozark_2021"]
            return ev

        out_e1 = tmp_r8 / "case_e1"
        man_e1 = run_gate_t1_pipeline(
            r_a, out_e1,
            http_client=BoundedFederalHttpClient(stage="T1", transport=_t1_tr_big),
            backup_t0_client=None,
            backup_t0_collector=_inspect_default_client_collector,
            freeze_chmod_0444=False,
        )
        assert man_e1["gate_c1_all_9_passed"] is True
        assert observed_default_caps == {
            "max_total_bytes": T0_MAX_TOTAL_BYTES - 542815,
            "max_requests": 58,
            "max_head_requests": 35,
            "max_gets_per_site": T0_MAX_GETS_PER_SITE,
        }
        s6_e1 = {s["site_id"]: s for s in man_e1["sites"]}["S6"]
        assert s6_e1["t1_backup_outlet_meta"]["nldi_comid"] == "777001"  # R8-N1
        assert s6_e1["t1_backup_wesm_projects"] == ["AR_Ozark_2021"]      # R8-N1
        assert "(SITE_WATERSHED_CLOSURE_FAILED)" in s6_e1["backup_promotion_reason"]  # R8-N2

        # (ii) prior_gets=158 -> allows 2 GETs, blocks GET #3 (161 > 160) with GET_COUNT_CAP_EXCEEDED!
        r_e2 = _build_roster(tmp_r8, "r_e2.json", t0_bytes=542815, t0_gets=158, t0_heads=48)
        e2_gets_succeeded = {"n": 0}

        def _fire_3_gets_on_default(t0_c: BoundedFederalHttpClient, cid: str, spec: Mapping[str, Any]) -> Dict[str, Any]:
            assert t0_c.max_requests == 2 and t0_c.max_head_requests == 0
            t0_c.transport = lambda m, u, h, t: MockHTTPResponse(200, b"ok")
            # HEAD #1 immediately fails with HEAD_COUNT_CAP_EXCEEDED because prior_heads==48!
            try:
                t0_c.head("https://prd-tnm.s3.amazonaws.com/StagedProducts/test.tif", site_id=cid)
                raise AssertionError("R8-H1 REGRESSION: Allowed HEAD when prior_heads==48!")
            except HttpBudgetExceededError as exc:
                assert exc.code == "HEAD_COUNT_CAP_EXCEEDED"
            for _ in range(3):
                t0_c.get("https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=07056000", site_id=cid)
                e2_gets_succeeded["n"] += 1
            return _make_bkp_t0_ev(spec)

        try:
            run_gate_t1_pipeline(
                r_e2, tmp_r8 / "case_e2",
                http_client=BoundedFederalHttpClient(stage="T1", transport=_t1_tr_big),
                backup_t0_client=None,
                backup_t0_collector=_fire_3_gets_on_default,
                freeze_chmod_0444=False,
            )
            raise AssertionError("R8-H1 REGRESSION: Allowed GET #3 past cumulative 160 GET cap!")
        except HttpBudgetExceededError as exc:
            assert exc.code == "GET_COUNT_CAP_EXCEEDED"
        assert e2_gets_succeeded["n"] == 2
        assert (tmp_r8 / "case_e2" / "t1_backup_t0_http_ledger.json").is_file()

        # (iii) Exhausted or invalid/missing/negative/bool prior T0 counters fail closed IMMEDIATELY!
        for case_lbl, r_kwargs, expected_exc_cls, expected_code in (
            ("bytes_exhausted", {"t0_bytes": T0_MAX_TOTAL_BYTES, "t0_gets": 10, "t0_heads": 5}, HttpBudgetExceededError, "T0_CUMULATIVE_BUDGET_EXHAUSTED"),
            ("gets_exhausted", {"t0_bytes": 500000, "t0_gets": T0_MAX_GETS_TOTAL, "t0_heads": 5}, HttpBudgetExceededError, "T0_CUMULATIVE_GET_BUDGET_EXHAUSTED"),
            ("heads_over", {"t0_bytes": 500000, "t0_gets": 10, "t0_heads": 49}, HttpBudgetExceededError, "T0_CUMULATIVE_HEAD_BUDGET_EXHAUSTED"),
            ("missing_gets", {"omit_key": "t0_http_get_requests"}, Cp117bError, "T0_ROSTER_BUDGET_METADATA_INVALID"),
            ("missing_bytes", {"omit_key": "t0_http_total_bytes"}, Cp117bError, "T0_ROSTER_BUDGET_METADATA_INVALID"),
            ("missing_heads", {"omit_key": "t0_http_head_requests"}, Cp117bError, "T0_ROSTER_BUDGET_METADATA_INVALID"),
            ("neg_bytes", {"t0_bytes": -1}, Cp117bError, "T0_ROSTER_BUDGET_METADATA_INVALID"),
            ("bool_gets", {"t0_gets": True}, Cp117bError, "T0_ROSTER_BUDGET_METADATA_INVALID"),
            ("none_heads", {"t0_heads": None}, Cp117bError, "T0_ROSTER_BUDGET_METADATA_INVALID"),
        ):
            r_bad = _build_roster(tmp_r8, f"r_{case_lbl}.json", **r_kwargs)
            try:
                run_gate_t1_pipeline(
                    r_bad, tmp_r8 / f"out_{case_lbl}",
                    http_client=BoundedFederalHttpClient(stage="T1", transport=_t1_tr_big),
                    backup_t0_client=None,
                    backup_t0_collector=_inspect_default_client_collector,
                    freeze_chmod_0444=False,
                )
                raise AssertionError(f"R8-H1 REGRESSION: {case_lbl} did not fail closed!")
            except expected_exc_cls as exc:
                assert exc.code == expected_code, f"{case_lbl}: expected {expected_code}, got {exc.code}"

        # (f) R10: Also prove T1 backup promotion on RULE-SUB-D0 site S7 -> S7-B (Red Butte Creek, USGS_GAGE) cleanly!
        sites_s7 = [s1_rec]
        for k in range(2, 10):
            base_s = SITE_ROSTER[k - 1]
            cand = base_s["primary"]
            sites_s7.append(
                {
                    "site_id": f"S{k}",
                    "slug": str(cand.get("slug", base_s["slug"])),
                    "split": base_s["split"],
                    "split_group": base_s["split_group"],
                    "selected_role": "PRIMARY",
                    "promoted_backup": False,
                    "candidate_id": str(cand["candidate_id"]),
                    "name": cand["name"],
                    "state": cand["state"],
                    "province": cand["province"],
                    "evidence": {
                        "utm_zone": 15,
                        "utm_bounds_750m": {"E_min": 500000.0, "E_max": 502100.0, "N_min": 4000000.0, "N_max": 4002100.0},
                        "outlet_utm_e_m": 501062.5,
                        "outlet_utm_n_m": 4000612.5,
                        "area_pub_km2": (exact_area_km2 / 1.15) if k == 7 else exact_area_km2,
                        "path_a_range_ready": False,
                        "path_b_live_verified": True,
                        "cog_tiles": [],
                    },
                    "kill_switches": {"prelocked_priors": compute_regime_p_parameters(cand["LithClass"], cand["ClimateClass"], cand["U_lit_mm_yr"])},
                }
            )
        r_s7_obj: Dict[str, Any] = {
            "gate_t0_passed": True, "n_verified": 9,
            "t0_http_total_bytes": 542815, "t0_http_get_requests": 102, "t0_http_head_requests": 13,
            "sites": sites_s7,
        }
        r_s7_obj["roster_sha256"] = hashlib.sha256(json.dumps(r_s7_obj, sort_keys=True).encode("utf-8")).hexdigest()
        r_s7_path = tmp_r8 / "r_s7_rule.json"
        r_s7_path.write_text(json.dumps(r_s7_obj), encoding="utf-8")
        out_s7 = tmp_r8 / "case_s7_rule"
        man_s7 = run_gate_t1_pipeline(
            r_s7_path, out_s7,
            http_client=BoundedFederalHttpClient(stage="T1", transport=_t1_tr_big),
            backup_t0_client=None,
            backup_t0_collector=_inspect_default_client_collector,
            freeze_chmod_0444=False,
        )
        assert man_s7["gate_c1_all_9_passed"] is True and man_s7["n_backups_promoted_t1"] == 1
        s7_f = {s["site_id"]: s for s in man_s7["sites"]}["S7"]
        assert s7_f["candidate_id"] == "S7-B" and s7_f["promoted_at_stage"] == "T1"
        assert not (out_s7 / "frozen_dems" / "S7_upper_mogollon_creek_nm_25m_frozen.npz").exists()
        assert (out_s7 / "frozen_dems" / "S7_red_butte_creek_ut_25m_frozen.npz").is_file()
    finally:
        shutil.rmtree(tmp_r8, ignore_errors=True)

    return {
        "case_a_t1_primary_fail_promotes_s6b_pass": True,
        "case_a_s6_combined_wire_bytes": expected_s6_wire,
        "case_b_t0_backup_no_second_promo_hold": True,
        "case_c_bkp_t0_and_t1_fail_diag_all9_and_ledgers": True,
        "case_d_budget_and_guard_errors_abort_immediately": True,
        "case_e_r8_h1_default_t0_cumulative_caps_and_fail_closed": True,
        "case_s7_r10_rule_sub_d0_to_s7b_promo": True,
    }


# ==============================================================================
# T7: ZERO-TOLERANCE PUBLIC-EXPORT HYGIENE, AST IMPORT & CLEANLINESS SCAN
# ==============================================================================

def test_t7_public_export_hygiene_and_ast_scan() -> Dict[str, Any]:
    def _h(s: str) -> str:
        return bytes.fromhex(s).decode("ascii")

    forbidden_gis_modules = {
        _h("726173746572696f"),
        _h("6f7367656f"),
        _h("6764616c"),
        _h("707970726f6a"),
        _h("7469666666696c65"),
        _h("73686170656c79"),
        _h("637479706573"),
        _h("63666669"),
    }

    cur_user = getpass.getuser()
    forbidden_text_patterns = [
        ("user_home_path", re.compile(_h("2f55736572732f"))),
        ("linux_home_path", re.compile(_h("2f686f6d652f"))),
        ("os_username", re.compile(re.escape(cur_user), re.I)),
        ("uuid_hex", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)),
        ("priv_host_1", re.compile(_h("4170706c652053696c69636f6e"), re.I)),
        ("priv_host_2", re.compile(_h("4170706c65204d") + r"[1-9]", re.I)),
        ("priv_host_3", re.compile(_h("502d636f726573"), re.I)),
        ("priv_host_4", re.compile(_h("452d636f726573"), re.I)),
        ("priv_host_5", re.compile(_h("4170706c6520436c616e67"), re.I)),
        ("priv_host_6", re.compile(_h("6d61634f53"), re.I)),
        ("priv_host_7", re.compile(_h("4d6163426f6f6b"), re.I)),
        ("legacy_1", re.compile(r"\b" + _h("7365616c6564") + r"\b", re.I)),
        ("legacy_2", re.compile(r"\b" + _h("636173655f66") + r"\b", re.I)),
        ("legacy_3", re.compile(r"\b" + _h("636173652d66") + r"\b", re.I)),
        ("legacy_4", re.compile(r"\b" + _h("726f756e6435") + r"\b", re.I)),
        ("legacy_5", re.compile(r"\b" + _h("726f756e645f35") + r"\b", re.I)),
        ("legacy_6", re.compile(r"\b" + _h("34306d") + r"\b", re.I)),
        ("legacy_7", re.compile(r"\b" + _h("6e6f746368") + r"\b", re.I)),
    ]

    pycache_hits = [str(p) for p in PACKAGE_DIR.rglob("__pycache__")] + [str(p) for p in PACKAGE_DIR.rglob("*.pyc")]
    assert not pycache_hits, f"Found bytecode leftovers: {pycache_hits}"

    files_scanned = 0
    py_ast_scanned = 0
    hygiene_hits: List[str] = []

    for path in sorted(PACKAGE_DIR.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".py", ".md"):
            continue
        files_scanned += 1
        text = path.read_text(encoding="utf-8")
        for label, pat in forbidden_text_patterns:
            m = pat.search(text)
            if m:
                hygiene_hits.append(f"{path.name}:{label}:matched={m.group(0)!r}")

        if path.suffix.lower() == ".py":
            py_ast_scanned += 1
            tree = ast.parse(text, filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.split(".")[0] in forbidden_gis_modules:
                            hygiene_hits.append(f"{path.name}:forbidden_import:{alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    if node.module.split(".")[0] in forbidden_gis_modules:
                        hygiene_hits.append(f"{path.name}:forbidden_import_from:{node.module}")

    assert not hygiene_hits, f"Hygiene / AST violations found: {hygiene_hits}"
    assert files_scanned >= 5 and py_ast_scanned == 5
    return {
        "files_scanned": files_scanned,
        "py_ast_scanned": py_ast_scanned,
        "hygiene_hits": 0,
        "bytecode_leftovers": 0,
    }


def main() -> int:
    tests: List[Tuple[str, Callable[[], Dict[str, Any]]]] = [
        ("T1_ANCHORS_AND_126_CELL_ALGEBRA", test_t1_anchors_and_126_cell_algebra),
        ("T2_KRUGER_TM_PRECISION", test_t2_kruger_tm_precision),
        ("T3_SYNTHETIC_TIFF_COG_SEAM_PATHB", test_t3_synthetic_tiff_cog_seam_and_path_b),
        ("T4_HTTP_SECURITY_BUDGET_UNLINK", test_t4_http_security_budget_and_unlink_guards),
        ("T5_REAL_ATT105D2_ELDER_CREEK", test_t5_real_att105d2_elder_creek_end_to_end),
        ("T6_RULE_SUB_D0_AND_KILL_SWITCHES", test_t6_rule_sub_d0_and_kill_switches),
        ("T8_H1_TO_H6_REGRESSION_SUITE", test_t8_h1_to_h6_regression_suite),
        ("T9_R2_H1_TO_H5_REGRESSION_SUITE", test_t9_r2_h1_to_h5_regression_suite),
        ("T10_R3_H3_AND_R3_N1_REGRESSION_SUITE", test_t10_r3_h3_and_r3_n1_regression_suite),
        ("T11_R5_R6_STREAMCAT_AND_RETRY_SUITE", test_t11_r5_streamcat_and_retry_suite),
        ("T12_R8_R9_T1_BACKUP_PROMOTION_SUITE", test_t12_r8_t1_backup_promotion_suite),
        ("T7_HYGIENE_AND_AST_SCAN", test_t7_public_export_hygiene_and_ast_scan),
    ]
    for name, fn in tests:
        res = fn()
        print(f"[PASS] {name}: {json.dumps(res, sort_keys=True)}")
    print(f"\nALL {len(tests)}/{len(tests)} CP117-B R12 OFFLINE READINESS TESTS PASSED (0 live network calls).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
