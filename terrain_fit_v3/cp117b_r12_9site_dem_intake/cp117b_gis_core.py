#!/usr/bin/env python3
"""
CP117-B R6 (BENCH-9SITE-V1) — Pure-Python Geospatial, COG/TIFF, Hydrology & Network-Guard Core.

Zero external GIS dependencies: uses ONLY Python stdlib, numpy, scipy.ndimage, and requests.
NEVER imports rasterio, osgeo, gdal, pyproj, tifffile, shapely, ctypes, or cffi.

Preserves all independently verified bit-exact R1–R5 math/GIS/TIFF/hydrology components while
applying R6 audit closure R5-H2:
  - Exact case-sensitive path-scoping on 10th US Federal host `api.epa.gov` restricted strictly
    to T0 `GET /StreamCat/streams/metrics` (rejecting case variants, trailing slashes, bulk/extra
    params, whitespace-padded `comid`, empty/malformed comma `name=`, `HEAD`, and stage `T1`).
  - Clean bounded transient retry (`HTTP 502/503/504` & `Timeout`, `max_transient_retries=2`,
    `retry_backoff_s=(2.0, 5.0)` auto-zeroed for mock transports) logging every attempt honestly
    in `self.calls` (`self.ledger`) and charging all wire bytes & request counts permanently.
  - Preserves H3 live per-chunk wire-byte accounting, H5 separate GET/HEAD + per-site GET caps,
    H6/R2-H5 case-insensitive ArcGIS REST query guards, `isascii()` `Content-Length`, and single-hop
    `max_redirects=1`.
"""

from __future__ import annotations

from collections import deque
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import heapq
import http.client
import io
import json
import math
import os
from pathlib import Path
import re
import ssl
import struct
import tempfile
import time
from typing import Any, Callable, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, Tuple, Union
import urllib.parse
import warnings
import zlib

import numpy as np
from scipy import ndimage

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message=".*OpenSSL.*")
    import requests

from cp117b_site_roster_config import (
    ALL_AUTHORIZED_FEDERAL_HOSTS,
    GATE_C1_THRESHOLDS,
    HTTP_DEFAULT_TIMEOUT_S,
    HTTP_MAX_REDIRECT_HOPS,
    HTTP_MAX_TRANSIENT_RETRIES,
    HTTP_RETRY_BACKOFF_S,
    IC400_SIGMA_M,
    IC_BC_BAND_WIDTH_CELLS,
    M_SUB_MATCH_SPEC,
    T0_HEAD_ONLY_HOSTS,
    T0_IMAGESERVER_META_ONLY_HOSTS,
    T0_MAX_BYTES_PER_REQUEST,
    T0_MAX_BYTES_PER_SITE,
    T0_MAX_GETS_PER_SITE,
    T0_MAX_GETS_TOTAL,
    T0_MAX_HEADS_TOTAL,
    T0_MAX_TOTAL_BYTES,
    T0_METADATA_GET_HOSTS,
    T0_STREAMCAT_GET_ONLY_HOSTS,
    T1_DEM_ALLOWED_HOSTS,
    T1_MAX_BYTES_PER_SITE,
    T1_MAX_COG_HEADER_BYTES,
    T1_MAX_TOTAL_BYTES,
    T1_PATH_B_MAX_DIM_PX,
    TARGET_DX_M,
)


# ==============================================================================
# 0. EXCEPTIONS & UTILITIES
# ==============================================================================

class Cp117bError(RuntimeError):
    """Base error for CP117-B bounded intake and geospatial processing."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message


class HttpGuardError(Cp117bError):
    """Raised when an HTTP request violates host, scheme, stage, header, or redirect guards."""


class HttpBudgetExceededError(Cp117bError):
    """Raised immediately when Content-Length, request count, or streamed wire bytes exceed a cap."""


class TiffDecodeError(Cp117bError):
    """Raised on corrupt, unsupported, or non-conformant TIFF/GeoTIFF inputs."""


class WatershedClosureError(Cp117bError):
    """Raised when watershed closure or NoData invariants fail."""


@contextmanager
def transient_tif_context(tmp_dir: Path, prefix: str = "cp117b_transient_") -> Iterator[Path]:
    """Create a transient .tif path and UNCONDITIONALLY unlink it in finally:."""
    tmp_dir.mkdir(parents=True, exist_ok=True)
    fd, raw_path = tempfile.mkstemp(prefix=prefix, suffix=".tif", dir=str(tmp_dir))
    os.close(fd)
    tif_path = Path(raw_path)
    try:
        yield tif_path
    finally:
        try:
            if tif_path.exists() or tif_path.is_symlink():
                tif_path.unlink()
        except OSError:
            pass


# ==============================================================================
# 1. STRICT ALLOWLISTED FEDERAL HTTP CLIENT (BoundedFederalHttpClient — H3/H5/H6)
# ==============================================================================

_RANGE_HEADER_RE = re.compile(r"^bytes=(\d+)-(\d+)$")
_TRANSIENT_HTTP_STATUSES = frozenset((502, 503, 504))


def _is_stale_socket_disconnect(exc: BaseException) -> bool:
    """Return True iff full exception graph wraps RemoteDisconnected/ConnectionResetError and ZERO SSLErrors (R11-N1)."""
    if isinstance(exc, (requests.exceptions.SSLError, ssl.SSLError)):
        return False
    seen = set()
    stack: List[Any] = [exc]
    found_disconnect = False
    while stack:
        cur = stack.pop()
        if cur is None or id(cur) in seen:
            continue
        seen.add(id(cur))
        if isinstance(cur, (requests.exceptions.SSLError, ssl.SSLError)):
            return False
        if isinstance(cur, (http.client.RemoteDisconnected, ConnectionResetError)):
            found_disconnect = True
        if isinstance(cur, BaseException):
            if cur.__cause__ is not None:
                stack.append(cur.__cause__)
            if cur.__context__ is not None:
                stack.append(cur.__context__)
            reason = getattr(cur, "reason", None)
            if reason is not None:
                stack.append(reason)
            for arg in getattr(cur, "args", ()):
                if isinstance(arg, (BaseException, tuple, list)):
                    stack.append(arg)
        elif isinstance(cur, (tuple, list)):
            stack.extend(cur)
    return found_disconnect


def _parse_query_casefold(query_str: str) -> Dict[str, List[str]]:
    """Parse URL query string with case-folded keys to match case-insensitive ArcGIS REST parsing (R2-H5)."""
    out: Dict[str, List[str]] = {}
    for k, v in urllib.parse.parse_qsl(query_str, keep_blank_values=True):
        out.setdefault(k.lower(), []).append(v)
    return out
_T0_BANNED_URL_EXTS: Tuple[str, ...] = (
    ".tif", ".tiff", ".zip", ".gz", ".tar", ".laz", ".las",
    ".npz", ".npy", ".gpkg", ".shp", ".gdb", ".h5", ".nc", ".dem",
)
_T0_BANNED_MAGIC_PREFIXES: Tuple[bytes, ...] = (
    b"II*\x00",       # Classic TIFF LE
    b"MM\x00*",       # Classic TIFF BE
    b"II+\x00",       # BigTIFF LE
    b"MM\x00+",       # BigTIFF BE
    b"PK\x03\x04",    # ZIP
    b"\x1f\x8b",      # GZIP
    b"\x89HDF\r\n",   # HDF5
    b"LASF",          # LAS/LAZ
)


class HttpResponseRecord:
    """Normalized HTTP response returned by BoundedFederalHttpClient."""

    def __init__(
        self,
        *,
        status_code: int,
        headers: Mapping[str, str],
        content: bytes,
        url: str,
        final_url: str,
        redirect_chain: List[str],
        sha256: str,
        elapsed_s: float,
    ) -> None:
        self.status_code = int(status_code)
        self.headers = {k.lower(): v for k, v in headers.items()}
        self.content = content
        self.url = url
        self.final_url = final_url
        self.redirect_chain = list(redirect_chain)
        self.sha256 = sha256
        self.elapsed_s = float(elapsed_s)

    def text(self, encoding: str = "utf-8") -> str:
        return self.content.decode(encoding, errors="replace")

    def json(self) -> Any:
        return json.loads(self.content.decode("utf-8"))


class BoundedFederalHttpClient:
    """Fail-closed HTTPS client enforcing CP117-A R2 §1.2 allowlist, single-hop redirect & byte caps.

    Closes R1 blockers H3 (live per-chunk wire-byte accounting across aborts/fallbacks),
    H5 (separate GET vs HEAD caps + enforced per-site GET cap), and H6 (duplicate size=,
    lowercase range extra_header, negative Content-Length, single-hop redirect default).
    """

    def __init__(
        self,
        *,
        stage: str,
        max_total_bytes: Optional[int] = None,
        max_bytes_per_site: Optional[int] = None,
        max_bytes_per_request: Optional[int] = None,
        max_requests: Optional[int] = None,
        max_gets_per_site: Optional[int] = None,
        max_head_requests: Optional[int] = None,
        max_redirects: int = HTTP_MAX_REDIRECT_HOPS,
        max_transient_retries: int = HTTP_MAX_TRANSIENT_RETRIES,
        retry_backoff_s: Sequence[float] = HTTP_RETRY_BACKOFF_S,
        timeout_s: float = HTTP_DEFAULT_TIMEOUT_S,
        transport: Optional[Callable[[str, str, Dict[str, str], float], Any]] = None,
        user_agent: str = "BENCH-9SITE-V1-CP117B-R6-BoundedIntake/1.5",
    ) -> None:
        st = stage.upper()
        if st not in ("T0", "T1"):
            raise ValueError(f"stage must be 'T0' or 'T1', got {stage!r}")
        self.stage = st
        self.max_redirects = int(max_redirects)
        self.max_transient_retries = max(0, int(max_transient_retries))
        self.retry_backoff_s: Tuple[float, ...] = (
            tuple(0.0 for _ in retry_backoff_s) if transport is not None else tuple(float(x) for x in retry_backoff_s)
        )
        self.timeout_s = float(timeout_s)
        self.transport = transport
        self.user_agent = user_agent

        if st == "T0":
            self.max_total_bytes = int(T0_MAX_TOTAL_BYTES if max_total_bytes is None else max_total_bytes)
            self.max_bytes_per_site = int(T0_MAX_BYTES_PER_SITE if max_bytes_per_site is None else max_bytes_per_site)
            self.max_bytes_per_request = int(
                T0_MAX_BYTES_PER_REQUEST if max_bytes_per_request is None else max_bytes_per_request
            )
            self.max_requests = int(T0_MAX_GETS_TOTAL if max_requests is None else max_requests)
            self.max_gets_per_site = int(T0_MAX_GETS_PER_SITE if max_gets_per_site is None else max_gets_per_site)
            self.max_head_requests = int(T0_MAX_HEADS_TOTAL if max_head_requests is None else max_head_requests)
        else:
            self.max_total_bytes = int(T1_MAX_TOTAL_BYTES if max_total_bytes is None else max_total_bytes)
            self.max_bytes_per_site = int(T1_MAX_BYTES_PER_SITE if max_bytes_per_site is None else max_bytes_per_site)
            self.max_bytes_per_request = int(
                T1_MAX_BYTES_PER_SITE if max_bytes_per_request is None else max_bytes_per_request
            )
            self.max_requests = int(2000 if max_requests is None else max_requests)
            self.max_gets_per_site = int(500 if max_gets_per_site is None else max_gets_per_site)
            self.max_head_requests = int(128 if max_head_requests is None else max_head_requests)

        self.total_bytes: int = 0
        self.site_bytes: Dict[str, int] = {}
        self.get_count: int = 0
        self.head_count: int = 0
        self.site_get_counts: Dict[str, int] = {}
        self.request_count: int = 0
        self.ledger: List[Dict[str, Any]] = []
        self.calls: List[Dict[str, Any]] = self.ledger
        self._session: Optional[requests.Session] = None if transport is not None else requests.Session()

    def close(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None

    def __enter__(self) -> "BoundedFederalHttpClient":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def _allowed_hosts_for(self, method: str) -> Tuple[str, ...]:
        m = method.upper()
        if self.stage == "T0":
            if m == "HEAD":
                return T0_METADATA_GET_HOSTS + T0_HEAD_ONLY_HOSTS
            if m == "GET":
                return T0_METADATA_GET_HOSTS + T0_IMAGESERVER_META_ONLY_HOSTS + T0_STREAMCAT_GET_ONLY_HOSTS
            raise HttpGuardError("UNSUPPORTED_METHOD", f"Method {m!r} forbidden in stage T0")
        if m in ("GET", "HEAD"):
            return T1_DEM_ALLOWED_HOSTS
        raise HttpGuardError("UNSUPPORTED_METHOD", f"Method {m!r} forbidden in stage T1")

    def _validate_url_and_headers(
        self,
        method: str,
        url: str,
        range_header: Optional[str],
        *,
        is_redirect: bool = False,
    ) -> Tuple[str, urllib.parse.ParseResult]:
        if "\\" in url:
            raise HttpGuardError("URL_BACKSLASH_FORBIDDEN", f"Backslash forbidden in URL: {url!r}")
        parsed = urllib.parse.urlsplit(url)
        scheme = parsed.scheme.lower()
        if scheme != "https":
            code = "REDIRECT_SCHEME_BLOCKED" if is_redirect else "SCHEME_NOT_HTTPS"
            raise HttpGuardError(code, f"Only HTTPS allowed; blocked scheme {scheme!r} on {url!r}")
        if parsed.username is not None or parsed.password is not None:
            raise HttpGuardError("URL_USERINFO_FORBIDDEN", f"URL userinfo forbidden: {url!r}")
        try:
            port_val = parsed.port
        except ValueError as exc:
            raise HttpGuardError("MALFORMED_PORT", f"Malformed port in {url!r}") from exc
        if port_val not in (None, 443):
            raise HttpGuardError("NON_STANDARD_PORT_FORBIDDEN", f"Port {port_val} forbidden on {url!r}")
        host = (parsed.hostname or "").lower()
        if not host:
            raise HttpGuardError("EMPTY_HOST", f"Missing host in {url!r}")

        if host not in ALL_AUTHORIZED_FEDERAL_HOSTS:
            code = "REDIRECT_HOST_BLOCKED" if is_redirect else "HOST_NOT_ALLOWLISTED"
            raise HttpGuardError(
                code,
                f"Host {host!r} is NOT in CP117-A R2 §1.2 federal allowlist",
            )

        allowed_stage = self._allowed_hosts_for(method)
        if host not in allowed_stage:
            code = "REDIRECT_STAGE_HOST_BLOCKED" if is_redirect else "STAGE_HOST_FORBIDDEN"
            raise HttpGuardError(
                code,
                f"Host {host!r} is forbidden for {method.upper()} in stage {self.stage}",
            )

        path_lower = parsed.path.lower()
        if self.stage == "T0" and method.upper() == "GET":
            for ext in _T0_BANNED_URL_EXTS:
                if path_lower.endswith(ext):
                    raise HttpGuardError(
                        "T0_BINARY_EXT_FORBIDDEN",
                        f"Binary/raster extension {ext!r} forbidden in T0 GET: {url!r}",
                    )
            if host == "elevation.nationalmap.gov":
                # Strictly allow ONLY 0-B-DEM JSON ImageServer service metadata probe in T0
                if "exportimage" in path_lower or not path_lower.endswith("/3depelevation/imageserver"):
                    raise HttpGuardError(
                        "T0_DEM_EXPORT_FORBIDDEN",
                        f"elevation.nationalmap.gov in T0 is restricted strictly to ImageServer?f=json metadata: {url!r}",
                    )
                qs_ci = _parse_query_casefold(parsed.query)
                f_vals = [v.strip().lower() for v in qs_ci.get("f", [])]
                if f_vals != ["json"]:
                    raise HttpGuardError(
                        "T0_IMAGESERVER_META_NOT_JSON",
                        f"T0 ImageServer probe requires exactly one f=json (case-insensitive): {url!r}",
                    )
            elif host == "api.epa.gov":
                # R5/R5-H2: Strictly exact case-sensitive path-scope api.epa.gov to T0 GET /StreamCat/streams/metrics!
                if parsed.path != "/StreamCat/streams/metrics":
                    raise HttpGuardError(
                        "T0_EPA_PATH_FORBIDDEN",
                        f"api.epa.gov requires exact path '/StreamCat/streams/metrics' in stage T0: {url!r}",
                    )
                qs_ci = _parse_query_casefold(parsed.query)
                extra_keys = sorted(set(qs_ci.keys()) - {"name", "areaofinterest", "comid"})
                if extra_keys:
                    raise HttpGuardError(
                        "T0_EPA_EXTRA_PARAMS_FORBIDDEN",
                        f"EPA StreamCat query forbids bulk/extra parameters {extra_keys!r}: {url!r}",
                    )
                aoi_vals = qs_ci.get("areaofinterest", [])
                if aoi_vals != ["watershed"]:
                    raise HttpGuardError(
                        "T0_EPA_AOI_INVALID",
                        f"EPA StreamCat query requires exact areaOfInterest=watershed (no whitespace): {url!r}",
                    )
                comid_vals = qs_ci.get("comid", [])
                if len(comid_vals) != 1 or not (comid_vals[0].isascii() and comid_vals[0].isdigit()):
                    raise HttpGuardError(
                        "T0_EPA_COMID_INVALID",
                        f"EPA StreamCat query requires exactly one unpadded ASCII-digit comid: {url!r}",
                    )
                name_vals = qs_ci.get("name", [])
                if (
                    len(name_vals) != 1
                    or not re.fullmatch(r"[A-Za-z0-9_]+(?:,[A-Za-z0-9_]+)*", name_vals[0])
                ):
                    raise HttpGuardError(
                        "T0_EPA_NAME_INVALID",
                        f"EPA StreamCat query requires valid comma-separated ASCII metric tokens in name=: {url!r}",
                    )

        if self.stage == "T1" and method.upper() == "GET":
            if host == "prd-tnm.s3.amazonaws.com":
                if not range_header:
                    raise HttpGuardError(
                        "T1_FULL_TILE_GET_FORBIDDEN",
                        "Full-tile GET without Range header is HARD-FORBIDDEN on prd-tnm.s3.amazonaws.com",
                    )
                m_rng = _RANGE_HEADER_RE.match(range_header.strip())
                if not m_rng:
                    raise HttpGuardError(
                        "T1_INVALID_RANGE_HEADER",
                        f"Range header must match 'bytes=start-end', got {range_header!r}",
                    )
                r_start, r_end = int(m_rng.group(1)), int(m_rng.group(2))
                if r_end < r_start:
                    raise HttpGuardError("T1_INVALID_RANGE_BOUNDS", f"Range end {r_end} < start {r_start}")
                req_span = r_end - r_start + 1
                if req_span > self.max_bytes_per_request:
                    raise HttpBudgetExceededError(
                        "REQUEST_RANGE_EXCEEDS_CAP",
                        f"Requested range {req_span} B > per-request cap {self.max_bytes_per_request} B",
                    )
            elif host == "elevation.nationalmap.gov":
                if "exportimage" not in path_lower:
                    raise HttpGuardError(
                        "T1_IMAGESERVER_ENDPOINT_INVALID",
                        f"elevation.nationalmap.gov T1 GET must target exportImage: {url!r}",
                    )
                qs_ci = _parse_query_casefold(parsed.query)
                size_vals = qs_ci.get("size", [])
                if not size_vals:
                    raise HttpGuardError("T1_IMAGESERVER_SIZE_MISSING", "exportImage requires explicit size=W,H")
                # H6/R2-H5: Reject duplicate size= query parameters across ANY casing (e.g. size= & SIZE=)!
                if len(size_vals) != 1:
                    raise HttpGuardError(
                        "T1_IMAGESERVER_SIZE_DUPLICATE",
                        f"Duplicate exportImage size parameters forbidden (case-insensitive): {size_vals!r}",
                    )
                parts = size_vals[0].split(",")
                if len(parts) != 2:
                    raise HttpGuardError("T1_IMAGESERVER_SIZE_INVALID", f"Invalid size={size_vals[0]!r}")
                try:
                    w_px, h_px = int(parts[0]), int(parts[1])
                except ValueError as exc:
                    raise HttpGuardError("T1_IMAGESERVER_SIZE_INVALID", f"Non-integer size={size_vals[0]!r}") from exc
                if not (1 <= w_px <= T1_PATH_B_MAX_DIM_PX and 1 <= h_px <= T1_PATH_B_MAX_DIM_PX):
                    raise HttpGuardError(
                        "T1_IMAGESERVER_SIZE_OVER_CAP",
                        f"exportImage size {w_px}x{h_px} exceeds {T1_PATH_B_MAX_DIM_PX}x{T1_PATH_B_MAX_DIM_PX}",
                    )

        return host, parsed

    def _raw_send(self, method: str, url: str, headers: Dict[str, str]) -> Any:
        if self.transport is not None:
            return self.transport(method, url, headers, self.timeout_s)
        assert self._session is not None
        return self._session.request(
            method=method,
            url=url,
            headers=headers,
            timeout=self.timeout_s,
            allow_redirects=False,
            stream=True,
        )

    def _remaining_caps(self, site_id: str) -> Tuple[int, int, int, int]:
        rem_total = self.max_total_bytes - self.total_bytes
        rem_req = self.max_bytes_per_request
        effective_site_cap = self.max_bytes_per_site
        rem_site = effective_site_cap - self.site_bytes.get(site_id, 0)
        return rem_req, rem_site, rem_total, effective_site_cap

    def _execute_single_attempt(
        self,
        m: str,
        url: str,
        *,
        site_id: str,
        range_header: Optional[str],
        extra_headers: Optional[Mapping[str, str]],
        dest_file: Optional[io.BufferedIOBase],
        attempt: int,
    ) -> HttpResponseRecord:
        """Execute one bounded, allowlisted, single-hop-redirect-verified HTTPS attempt."""
        t0 = time.monotonic()
        seq = len(self.ledger) + 1
        ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        redirect_chain: List[str] = []
        current_url = url
        status_code = 0
        content_type = ""
        bytes_received = 0
        sha_hex = hashlib.sha256(b"").hexdigest()
        err_msg: Optional[str] = None

        try:
            # H5: Separate GET vs HEAD request budgeting + per-site GET cap enforcement
            if m == "HEAD":
                if self.head_count >= self.max_head_requests:
                    raise HttpBudgetExceededError(
                        "HEAD_COUNT_CAP_EXCEEDED",
                        f"Stage {self.stage} HEAD cap reached ({self.head_count}/{self.max_head_requests})",
                    )
            else:
                if self.get_count >= self.max_requests:
                    raise HttpBudgetExceededError(
                        "GET_COUNT_CAP_EXCEEDED",
                        f"Stage {self.stage} GET cap reached ({self.get_count}/{self.max_requests})",
                    )
                cur_site_gets = self.site_get_counts.get(site_id, 0)
                if cur_site_gets >= self.max_gets_per_site:
                    raise HttpBudgetExceededError(
                        "SITE_GET_COUNT_CAP_EXCEEDED",
                        f"Site {site_id} GET cap reached ({cur_site_gets}/{self.max_gets_per_site})",
                    )

            # H6: Reject any case-insensitive "range" header smuggled via extra_headers
            if extra_headers:
                for k in extra_headers.keys():
                    if str(k).strip().lower() == "range":
                        raise HttpGuardError(
                            "EXTRA_HEADER_RANGE_FORBIDDEN",
                            f"Pass Range exclusively via validated range_header=, not extra_headers[{k!r}]",
                        )

            self._validate_url_and_headers(m, current_url, range_header, is_redirect=False)

            req_headers: Dict[str, str] = {"User-Agent": self.user_agent}
            if extra_headers:
                for k, v in extra_headers.items():
                    if str(k).strip().lower() != "connection":
                        req_headers[str(k)] = str(v)
            # R11: Always close sockets to avoid stale keep-alive RemoteDisconnected errors on federal APIs
            req_headers["Connection"] = "close"
            if range_header:
                req_headers["Range"] = range_header

            # Charge request count immediately before outbound send so Timeout/504 attempts count honestly!
            if m == "HEAD":
                self.head_count += 1
            else:
                self.get_count += 1
                self.site_get_counts[site_id] = self.site_get_counts.get(site_id, 0) + 1
            self.request_count = self.get_count + self.head_count

            resp = None
            hops = 0
            while True:
                resp = self._raw_send(m, current_url, req_headers)
                status_code = int(getattr(resp, "status_code", 0))
                raw_hdrs = {str(k).lower(): str(v) for k, v in getattr(resp, "headers", {}).items()}
                content_type = raw_hdrs.get("content-type", "")

                if status_code in (301, 302, 303, 307, 308):
                    loc = raw_hdrs.get("location")
                    if hasattr(resp, "close"):
                        resp.close()
                    if not loc:
                        raise HttpGuardError("REDIRECT_MISSING_LOCATION", f"HTTP {status_code} missing Location")
                    hops += 1
                    if hops > self.max_redirects:
                        raise HttpGuardError(
                            "REDIRECT_LIMIT_EXCEEDED",
                            f"Exceeded max {self.max_redirects} redirect hop(s) from {url!r}",
                        )
                    next_url = urllib.parse.urljoin(current_url, loc)
                    self._validate_url_and_headers(m, next_url, range_header, is_redirect=True)
                    redirect_chain.append(next_url)
                    current_url = next_url
                    continue
                break

            try:
                if m == "HEAD":
                    content = b""
                    bytes_received = 0
                    sha_hex = hashlib.sha256(b"").hexdigest()
                else:
                    rem_req, rem_site, rem_total, effective_site_cap = self._remaining_caps(site_id)
                    effective_cap = min(rem_req, rem_site, rem_total)
                    if effective_cap <= 0:
                        raise HttpBudgetExceededError(
                            "CUMULATIVE_OR_SITE_CAP_EXHAUSTED",
                            f"Remaining cap <= 0 (req={rem_req}, site={rem_site}, total={rem_total})",
                        )

                    cl_raw = raw_hdrs.get("content-length")
                    if cl_raw is not None:
                        cl_s = cl_raw.strip()
                        # H6/R2-H5: Strictly reject negative, empty, non-ASCII (e.g. '²'), or non-digit Content-Length
                        if not cl_s or not (cl_s.isascii() and cl_s.isdigit()):
                            raise HttpGuardError(
                                "INVALID_CONTENT_LENGTH",
                                f"Invalid, non-ASCII, or negative Content-Length={cl_raw!r}",
                            )
                        cl_int = int(cl_s)
                        if cl_int > rem_req:
                            raise HttpBudgetExceededError(
                                "CONTENT_LENGTH_EXCEEDS_REQUEST_CAP",
                                f"Content-Length {cl_int} B > request cap {rem_req} B",
                            )
                        if cl_int > rem_site:
                            raise HttpBudgetExceededError(
                                "CONTENT_LENGTH_EXCEEDS_SITE_CAP",
                                f"Content-Length {cl_int} B > remaining site cap {rem_site} B for {site_id}",
                            )
                        if cl_int > rem_total:
                            raise HttpBudgetExceededError(
                                "CONTENT_LENGTH_EXCEEDS_TOTAL_CAP",
                                f"Content-Length {cl_int} B > remaining total cap {rem_total} B",
                            )

                    hasher = hashlib.sha256()
                    buf = bytearray() if dest_file is None else None
                    first_bytes = bytearray()

                    chunk_iter = resp.iter_content(chunk_size=65536)
                    for chunk in chunk_iter:
                        if not chunk:
                            continue
                        n_chunk = len(chunk)
                        # H3: Permanently charge ACTUAL wire bytes IMMEDIATELY on every received chunk
                        # BEFORE raising any cap/magic error so aborted transfers ALWAYS count!
                        bytes_received += n_chunk
                        self.total_bytes += n_chunk
                        self.site_bytes[site_id] = self.site_bytes.get(site_id, 0) + n_chunk

                        if bytes_received > rem_req:
                            raise HttpBudgetExceededError(
                                "STREAM_EXCEEDS_REQUEST_CAP",
                                f"Streamed {bytes_received} B > request cap {rem_req} B",
                            )
                        if self.site_bytes[site_id] > effective_site_cap:
                            raise HttpBudgetExceededError(
                                "STREAM_EXCEEDS_SITE_CAP",
                                f"Site {site_id} wire bytes {self.site_bytes[site_id]} B > site cap {effective_site_cap} B",
                            )
                        if self.total_bytes > self.max_total_bytes:
                            raise HttpBudgetExceededError(
                                "STREAM_EXCEEDS_TOTAL_CAP",
                                f"Total wire bytes {self.total_bytes} B > total cap {self.max_total_bytes} B",
                            )

                        if self.stage == "T0" and len(first_bytes) < 16:
                            first_bytes.extend(chunk[: 16 - len(first_bytes)])
                            fb = bytes(first_bytes)
                            for magic in _T0_BANNED_MAGIC_PREFIXES:
                                if fb.startswith(magic):
                                    raise HttpGuardError(
                                        "T0_BINARY_MAGIC_BLOCKED",
                                        f"Binary payload signature {magic!r} blocked in stage T0",
                                    )

                        hasher.update(chunk)
                        if dest_file is not None:
                            dest_file.write(chunk)
                        else:
                            assert buf is not None
                            buf.extend(chunk)

                    sha_hex = hasher.hexdigest()
                    content = b"" if dest_file is not None else bytes(buf)
            finally:
                if resp is not None and hasattr(resp, "close"):
                    resp.close()

            elapsed_s = time.monotonic() - t0
            return HttpResponseRecord(
                status_code=status_code,
                headers=raw_hdrs,
                content=content,
                url=url,
                final_url=current_url,
                redirect_chain=redirect_chain,
                sha256=sha_hex,
                elapsed_s=elapsed_s,
            )
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            self.ledger.append(
                {
                    "seq": seq,
                    "attempt": attempt,
                    "timestamp_utc": ts_utc,
                    "site_id": site_id,
                    "stage": self.stage,
                    "method": m,
                    "url": url,
                    "final_url": current_url,
                    "redirect_chain": redirect_chain,
                    "range_header": range_header,
                    "status_code": status_code,
                    "content_type": content_type,
                    "bytes_received": bytes_received,
                    "sha256": sha_hex,
                    "elapsed_s": round(time.monotonic() - t0, 6),
                    "error": err_msg,
                }
            )

    def request(
        self,
        method: str,
        url: str,
        *,
        site_id: str = "GLOBAL",
        range_header: Optional[str] = None,
        extra_headers: Optional[Mapping[str, str]] = None,
        dest_file: Optional[io.BufferedIOBase] = None,
    ) -> HttpResponseRecord:
        """Execute bounded allowlisted HTTPS request with bounded transient retry on 502/503/504 & Timeout (R5)."""
        m = method.upper()
        attempts_allowed = 1 + self.max_transient_retries
        last_rec: Optional[HttpResponseRecord] = None
        for attempt_idx in range(attempts_allowed):
            try:
                rec = self._execute_single_attempt(
                    m,
                    url,
                    site_id=site_id,
                    range_header=range_header,
                    extra_headers=extra_headers,
                    dest_file=dest_file,
                    attempt=attempt_idx + 1,
                )
                last_rec = rec
                if rec.status_code in _TRANSIENT_HTTP_STATUSES and (attempt_idx + 1) < attempts_allowed:
                    if dest_file is not None:
                        dest_file.seek(0)
                        dest_file.truncate(0)
                    if self.retry_backoff_s:
                        delay = self.retry_backoff_s[min(attempt_idx, len(self.retry_backoff_s) - 1)]
                        if delay > 0.0:
                            time.sleep(delay)
                    continue
                return rec
            except (HttpGuardError, HttpBudgetExceededError):
                raise
            except (
                requests.exceptions.Timeout,
                TimeoutError,
                requests.exceptions.ConnectionError,
                http.client.RemoteDisconnected,
                ConnectionResetError,
            ) as exc:
                # R11-H1: Preserve ConnectTimeout (subclass of BOTH ConnectionError & Timeout!) + retry stale disconnects ONLY!
                if (
                    isinstance(exc, requests.exceptions.ConnectionError)
                    and not isinstance(exc, requests.exceptions.Timeout)
                    and not _is_stale_socket_disconnect(exc)
                ):
                    raise
                if dest_file is not None:
                    dest_file.seek(0)
                    dest_file.truncate(0)
                if (attempt_idx + 1) < attempts_allowed:
                    if self.retry_backoff_s:
                        delay = self.retry_backoff_s[min(attempt_idx, len(self.retry_backoff_s) - 1)]
                        if delay > 0.0:
                            time.sleep(delay)
                    continue
                raise
        assert last_rec is not None
        return last_rec

    def get(
        self,
        url: str,
        *,
        site_id: str = "GLOBAL",
        range_header: Optional[str] = None,
        extra_headers: Optional[Mapping[str, str]] = None,
        dest_file: Optional[io.BufferedIOBase] = None,
    ) -> HttpResponseRecord:
        return self.request(
            "GET",
            url,
            site_id=site_id,
            range_header=range_header,
            extra_headers=extra_headers,
            dest_file=dest_file,
        )

    def head(
        self,
        url: str,
        *,
        site_id: str = "GLOBAL",
        extra_headers: Optional[Mapping[str, str]] = None,
    ) -> HttpResponseRecord:
        return self.request("HEAD", url, site_id=site_id, extra_headers=extra_headers)

    def export_ledger(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "authorized_hosts": list(ALL_AUTHORIZED_FEDERAL_HOSTS),
            "max_total_bytes": self.max_total_bytes,
            "max_bytes_per_site": self.max_bytes_per_site,
            "max_get_requests": self.max_requests,
            "max_gets_per_site": self.max_gets_per_site,
            "max_head_requests": self.max_head_requests,
            "max_redirects": self.max_redirects,
            "total_get_requests": self.get_count,
            "total_head_requests": self.head_count,
            "total_requests": self.request_count,
            "per_site_get_requests": dict(sorted(self.site_get_counts.items())),
            "total_bytes_received": self.total_bytes,
            "per_site_bytes_received": dict(sorted(self.site_bytes.items())),
            "calls": list(self.ledger),
        }

    def write_ledger(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(self.export_ledger(), f, indent=2)


# ==============================================================================
# 2. 6TH-ORDER KRUGER NAD83 (GRS80) EPSG:4269 <-> EPSG:269xx TRANSVERSE MERCATOR
# ==============================================================================

GRS80_A: float = 6378137.0
GRS80_F: float = 1.0 / 298.257222101
GRS80_N: float = GRS80_F / (2.0 - GRS80_F)
GRS80_E2: float = GRS80_F * (2.0 - GRS80_F)
GRS80_E: float = math.sqrt(GRS80_E2)
UTM_K0: float = 0.9996
UTM_FE: float = 500000.0
UTM_FN_NORTH: float = 0.0

_N = GRS80_N
_N2 = _N * _N
_N3 = _N2 * _N
_N4 = _N3 * _N
_N5 = _N4 * _N
_N6 = _N5 * _N

_KRUGER_A: float = (GRS80_A / (1.0 + _N)) * (1.0 + _N2 / 4.0 + _N4 / 64.0 + _N6 / 256.0)

_KRUGER_ALPHA: Tuple[float, ...] = (
    (1.0 / 2.0) * _N
    - (2.0 / 3.0) * _N2
    + (5.0 / 16.0) * _N3
    + (41.0 / 180.0) * _N4
    - (127.0 / 288.0) * _N5
    + (7891.0 / 37800.0) * _N6,
    (13.0 / 48.0) * _N2
    - (3.0 / 5.0) * _N3
    + (557.0 / 1440.0) * _N4
    + (281.0 / 630.0) * _N5
    - (1983433.0 / 1935360.0) * _N6,
    (61.0 / 240.0) * _N3
    - (103.0 / 140.0) * _N4
    + (15061.0 / 26880.0) * _N5
    + (167603.0 / 181440.0) * _N6,
    (49561.0 / 161280.0) * _N4
    - (179.0 / 168.0) * _N5
    + (6601661.0 / 7257600.0) * _N6,
    (34729.0 / 80640.0) * _N5
    - (3418889.0 / 1995840.0) * _N6,
    (212378941.0 / 319334400.0) * _N6,
)

_KRUGER_BETA: Tuple[float, ...] = (
    (1.0 / 2.0) * _N
    - (2.0 / 3.0) * _N2
    + (37.0 / 96.0) * _N3
    - (1.0 / 360.0) * _N4
    - (81.0 / 512.0) * _N5
    + (96199.0 / 604800.0) * _N6,
    (1.0 / 48.0) * _N2
    + (1.0 / 15.0) * _N3
    - (437.0 / 1440.0) * _N4
    + (46.0 / 105.0) * _N5
    - (1118711.0 / 3870720.0) * _N6,
    (17.0 / 480.0) * _N3
    - (37.0 / 840.0) * _N4
    - (209.0 / 4480.0) * _N5
    + (5569.0 / 90720.0) * _N6,
    (4397.0 / 161280.0) * _N4
    - (11.0 / 504.0) * _N5
    - (830251.0 / 7257600.0) * _N6,
    (4583.0 / 161280.0) * _N5
    - (108847.0 / 3991680.0) * _N6,
    (20648693.0 / 638668800.0) * _N6,
)


def utm_zone_from_lon(lon_deg: float) -> int:
    """Standard UTM zone number (1..60) from longitude in degrees."""
    return int(math.floor((float(lon_deg) + 180.0) / 6.0)) % 60 + 1


def utm_central_meridian_deg(zone: int) -> float:
    """Central meridian in degrees for UTM zone 1..60."""
    if not (1 <= int(zone) <= 60):
        raise ValueError(f"UTM zone must be in 1..60, got {zone!r}")
    return -183.0 + 6.0 * float(zone)


def latlon_to_utm_nad83(
    lat_deg: Union[float, np.ndarray],
    lon_deg: Union[float, np.ndarray],
    zone: int,
) -> Tuple[Union[float, np.ndarray], Union[float, np.ndarray]]:
    """Vectorized 6th-order Kruger TM forward: NAD83 EPSG:4269 -> EPSG:269xx (m)."""
    is_scalar = np.ndim(lat_deg) == 0 and np.ndim(lon_deg) == 0
    phi = np.deg2rad(np.asarray(lat_deg, dtype=np.float64))
    dlon = np.deg2rad(np.asarray(lon_deg, dtype=np.float64) - utm_central_meridian_deg(zone))

    tau = np.tan(phi)
    sin_phi = tau / np.sqrt(1.0 + tau * tau)
    sigma = np.sinh(GRS80_E * np.arctanh(GRS80_E * sin_phi))
    tau_p = tau * np.sqrt(1.0 + sigma * sigma) - sigma * np.sqrt(1.0 + tau * tau)

    cos_dlon = np.cos(dlon)
    sin_dlon = np.sin(dlon)
    xi_p = np.arctan2(tau_p, cos_dlon)
    eta_p = np.arcsinh(sin_dlon / np.hypot(tau_p, cos_dlon))

    xi = xi_p.copy()
    eta = eta_p.copy()
    for j, aj in enumerate(_KRUGER_ALPHA, start=1):
        two_j = 2.0 * j
        xi = xi + aj * np.sin(two_j * xi_p) * np.cosh(two_j * eta_p)
        eta = eta + aj * np.cos(two_j * xi_p) * np.sinh(two_j * eta_p)

    easting = UTM_FE + UTM_K0 * _KRUGER_A * eta
    northing = UTM_FN_NORTH + UTM_K0 * _KRUGER_A * xi
    if is_scalar:
        return float(easting), float(northing)
    return easting, northing


def utm_to_latlon_nad83(
    easting_m: Union[float, np.ndarray],
    northing_m: Union[float, np.ndarray],
    zone: int,
) -> Tuple[Union[float, np.ndarray], Union[float, np.ndarray]]:
    """Vectorized 6th-order Kruger TM inverse: EPSG:269xx (m) -> NAD83 EPSG:4269 (deg)."""
    is_scalar = np.ndim(easting_m) == 0 and np.ndim(northing_m) == 0
    eta = (np.asarray(easting_m, dtype=np.float64) - UTM_FE) / (UTM_K0 * _KRUGER_A)
    xi = (np.asarray(northing_m, dtype=np.float64) - UTM_FN_NORTH) / (UTM_K0 * _KRUGER_A)

    xi_p = xi.copy()
    eta_p = eta.copy()
    for j, bj in enumerate(_KRUGER_BETA, start=1):
        two_j = 2.0 * j
        xi_p = xi_p - bj * np.sin(two_j * xi) * np.cosh(two_j * eta)
        eta_p = eta_p - bj * np.cos(two_j * xi) * np.sinh(two_j * eta)

    sinh_eta_p = np.sinh(eta_p)
    cos_xi_p = np.cos(xi_p)
    sin_xi_p = np.sin(xi_p)
    dlon = np.arctan2(sinh_eta_p, cos_xi_p)
    tau_p = sin_xi_p / np.hypot(sinh_eta_p, cos_xi_p)

    tau = tau_p.copy()
    e2 = GRS80_E2
    e = GRS80_E
    for _ in range(5):
        hypot_tau = np.sqrt(1.0 + tau * tau)
        sigma = np.sinh(e * np.arctanh(e * tau / hypot_tau))
        tau_i = tau * np.sqrt(1.0 + sigma * sigma) - sigma * hypot_tau
        dtau = ((tau_p - tau_i) / np.sqrt(1.0 + tau_i * tau_i)) * (
            (1.0 + (1.0 - e2) * tau * tau) / ((1.0 - e2) * hypot_tau)
        )
        tau = tau + dtau

    lat_deg = np.rad2deg(np.arctan(tau))
    lon_deg = utm_central_meridian_deg(zone) + np.rad2deg(dlon)
    if is_scalar:
        return float(lat_deg), float(lon_deg)
    return lat_deg, lon_deg


def utm_areal_distortion_pct(lat_deg: float, lon_deg: float, zone: int) -> float:
    """Compute local UTM point scale factor k and areal distortion |k^2 - 1| in percent."""
    phi = math.radians(float(lat_deg))
    dlon = math.radians(float(lon_deg) - utm_central_meridian_deg(zone))
    cos_phi = math.cos(phi)
    ep2 = GRS80_E2 / (1.0 - GRS80_E2)
    c = ep2 * cos_phi * cos_phi
    t = math.tan(phi)
    a_term = dlon * cos_phi
    k = UTM_K0 * (1.0 + 0.5 * (1.0 + c) * a_term * a_term + (5.0 - 4.0 * t * t + 42.0 * c) * (a_term ** 4) / 24.0)
    return abs(k * k - 1.0) * 100.0


# ==============================================================================
# 3. PURE-PYTHON TIFF / BIGTIFF PARSER, DECODER & HTTP-RANGE COG STREAMER
# ==============================================================================

_TIFF_TYPE_INFO: Dict[int, Tuple[int, str]] = {
    1: (1, "B"),
    2: (1, "s"),
    3: (2, "H"),
    4: (4, "I"),
    5: (8, "II"),
    6: (1, "b"),
    7: (1, "B"),
    8: (2, "h"),
    9: (4, "i"),
    10: (8, "ii"),
    11: (4, "f"),
    12: (8, "d"),
    16: (8, "Q"),
    17: (8, "q"),
    18: (8, "Q"),
}


class RandomAccessReader:
    """Minimal byte-range read interface shared by streams and HTTP-Range COG adapters."""

    def size(self) -> Optional[int]:
        raise NotImplementedError

    def read_at(self, offset: int, length: int) -> bytes:
        raise NotImplementedError


class StreamRangeReader(RandomAccessReader):
    """RandomAccessReader over any seekable binary stream (file or io.BytesIO)."""

    def __init__(self, stream: io.BufferedIOBase) -> None:
        self._stream = stream
        stream.seek(0, io.SEEK_END)
        self._size = int(stream.tell())

    def size(self) -> int:
        return self._size

    def read_at(self, offset: int, length: int) -> bytes:
        if offset < 0 or length < 0 or offset + length > self._size:
            raise TiffDecodeError(
                "TIFF_RANGE_OOB",
                f"Read [{offset}:{offset + length}] outside size {self._size}",
            )
        self._stream.seek(offset)
        data = self._stream.read(length)
        if len(data) != length:
            raise TiffDecodeError("TIFF_SHORT_READ", f"Read {len(data)} B != requested {length} B")
        return data


class HttpRangeCogReader(RandomAccessReader):
    """On-demand HTTP Range: bytes=start-end COG reader with interval caching."""

    def __init__(
        self,
        http_client: BoundedFederalHttpClient,
        url: str,
        *,
        site_id: str,
        initial_window_bytes: int = 65536,
        max_header_bytes: int = T1_MAX_COG_HEADER_BYTES,
    ) -> None:
        self.http_client = http_client
        self.url = url
        self.site_id = site_id
        self.max_header_bytes = int(max_header_bytes)
        self._file_size: Optional[int] = None
        self._cache: List[Tuple[int, bytes]] = []
        self.header_bytes_fetched: int = 0
        self.tile_bytes_fetched: int = 0
        self.range_requests: int = 0

        self._fetch_range(0, max(1, int(initial_window_bytes)), is_header=True)

    def size(self) -> Optional[int]:
        return self._file_size

    def _parse_content_range_total(self, headers: Mapping[str, str]) -> Optional[int]:
        cr = headers.get("content-range", "")
        if "/" in cr:
            tail = cr.rsplit("/", 1)[-1].strip()
            if tail.isdigit():
                return int(tail)
        return None

    def _fetch_range(self, offset: int, length: int, *, is_header: bool) -> bytes:
        if length <= 0:
            return b""
        end = offset + length - 1
        if self._file_size is not None:
            if offset >= self._file_size:
                raise TiffDecodeError("COG_RANGE_OOB", f"Offset {offset} >= file size {self._file_size}")
            end = min(end, self._file_size - 1)
        if is_header and (self.header_bytes_fetched + (end - offset + 1) > self.max_header_bytes):
            raise TiffDecodeError(
                "COG_HEADER_BUDGET_EXCEEDED",
                f"Header/IFD reads would exceed {self.max_header_bytes} B cap",
            )
        rng = f"bytes={offset}-{end}"
        resp = self.http_client.get(self.url, site_id=self.site_id, range_header=rng)
        if resp.status_code not in (206, 200):
            raise TiffDecodeError(
                "COG_HTTP_STATUS_ERROR",
                f"Expected HTTP 206 for {rng} on {self.url}, got {resp.status_code}",
            )
        if resp.status_code == 200 and offset > 0:
            raise TiffDecodeError(
                "COG_RANGE_UNSUPPORTED",
                f"Server ignored Range header and returned HTTP 200 on {self.url}",
            )
        total = self._parse_content_range_total(resp.headers)
        if total is not None:
            self._file_size = total
        elif resp.status_code == 200:
            self._file_size = len(resp.content)

        data = resp.content
        self.range_requests += 1
        if is_header:
            self.header_bytes_fetched += len(data)
        else:
            self.tile_bytes_fetched += len(data)
        self._cache.append((offset, data))
        return data

    def _try_cache(self, offset: int, length: int) -> Optional[bytes]:
        end = offset + length
        for c_off, c_data in self._cache:
            if c_off <= offset and end <= c_off + len(c_data):
                rel = offset - c_off
                return c_data[rel : rel + length]
        return None

    def prefetch_span(self, offset: int, length: int, *, is_header: bool = False) -> None:
        if self._try_cache(offset, length) is not None:
            return
        self._fetch_range(offset, length, is_header=is_header)

    def read_at(self, offset: int, length: int, *, is_header: bool = True) -> bytes:
        cached = self._try_cache(offset, length)
        if cached is not None:
            return cached
        data = self._fetch_range(offset, length, is_header=is_header)
        if len(data) < length:
            raise TiffDecodeError(
                "COG_SHORT_RANGE_READ",
                f"Got {len(data)} B < requested {length} B at offset {offset}",
            )
        return data[:length]


def decode_tiff_lzw(data: bytes) -> bytes:
    """Linear-time O(N) pure-Python MSB-first TIFF 6.0 LZW decoder."""
    if not data:
        return b""
    out = bytearray()
    out_extend = out.extend
    bit_buf = 0
    bits_in_buf = 0
    pos = 0
    n = len(data)
    code_size = 9
    code_mask = 511

    base_table: List[bytes] = [bytes((i,)) for i in range(256)] + [b"", b""]
    table: List[bytes] = list(base_table)
    table_append = table.append
    table_len = 258
    old_entry = b""

    while True:
        while bits_in_buf < code_size:
            if pos >= n:
                code = 257
                break
            bit_buf = (bit_buf << 8) | data[pos]
            pos += 1
            bits_in_buf += 8
        else:
            bits_in_buf -= code_size
            code = (bit_buf >> bits_in_buf) & code_mask
            bit_buf &= (1 << bits_in_buf) - 1

        if code == 257:
            break
        if code == 256:
            table = list(base_table)
            table_append = table.append
            table_len = 258
            code_size = 9
            code_mask = 511
            while True:
                while bits_in_buf < code_size:
                    if pos >= n:
                        code = 257
                        break
                    bit_buf = (bit_buf << 8) | data[pos]
                    pos += 1
                    bits_in_buf += 8
                else:
                    bits_in_buf -= code_size
                    code = (bit_buf >> bits_in_buf) & code_mask
                    bit_buf &= (1 << bits_in_buf) - 1
                if code != 256:
                    break
            if code == 257:
                break
            if code >= table_len:
                raise TiffDecodeError("TIFF_LZW_CORRUPT", f"Invalid initial LZW code {code}")
            entry = table[code]
            out_extend(entry)
            old_entry = entry
            continue

        if code < table_len:
            entry = table[code]
            out_extend(entry)
            if old_entry and table_len < 4096:
                table_append(old_entry + entry[:1])
                table_len += 1
        elif code == table_len and old_entry and table_len < 4096:
            entry = old_entry + old_entry[:1]
            out_extend(entry)
            table_append(entry)
            table_len += 1
        else:
            raise TiffDecodeError("TIFF_LZW_CORRUPT", f"Out-of-table LZW code {code} (len={table_len})")

        old_entry = entry
        if table_len == 511 and code_size == 9:
            code_size = 10
            code_mask = 1023
        elif table_len == 1023 and code_size == 10:
            code_size = 11
            code_mask = 2047
        elif table_len == 2047 and code_size == 11:
            code_size = 12
            code_mask = 4095

    return bytes(out)


def _unpredict_block_to_float64(
    raw_bytes: bytes,
    height: int,
    width: int,
    *,
    bits_per_sample: int,
    sample_format: int,
    predictor: int,
    endian: str,
) -> np.ndarray:
    """Undo TIFF Tag 317 predictor (1=None, 2=Horizontal diff, 3=IEEE float32/float64 TN3)."""
    bps_bytes = bits_per_sample // 8
    expected_bytes = height * width * bps_bytes
    if len(raw_bytes) < expected_bytes:
        raise TiffDecodeError(
            "TIFF_BLOCK_TRUNCATED",
            f"Decoded {len(raw_bytes)} B < expected {expected_bytes} B ({height}x{width}x{bps_bytes})",
        )
    buf = raw_bytes[:expected_bytes]

    if sample_format == 3 and bits_per_sample == 32:
        dt_str, u_str = "f4", "u4"
    elif sample_format == 3 and bits_per_sample == 64:
        dt_str, u_str = "f8", "u8"
    elif sample_format == 2 and bits_per_sample == 16:
        dt_str, u_str = "i2", "u2"
    elif sample_format == 1 and bits_per_sample == 16:
        dt_str, u_str = "u2", "u2"
    elif sample_format == 2 and bits_per_sample == 32:
        dt_str, u_str = "i4", "u4"
    else:
        raise TiffDecodeError(
            "TIFF_UNSUPPORTED_SAMPLE_FORMAT",
            f"Unsupported SampleFormat={sample_format}, BitsPerSample={bits_per_sample}",
        )

    if predictor == 1:
        arr = np.frombuffer(buf, dtype=np.dtype(endian + dt_str)).reshape(height, width)
        return arr.astype(np.float64, copy=True)

    if predictor == 2:
        u_arr = np.frombuffer(buf, dtype=np.dtype(endian + u_str)).reshape(height, width)
        if bps_bytes == 2:
            restored = np.cumsum(u_arr, axis=1, dtype=np.uint32).astype(np.uint16)
        elif bps_bytes == 4:
            restored = np.cumsum(u_arr, axis=1, dtype=np.uint64).astype(np.uint32)
        else:
            restored = np.cumsum(u_arr, axis=1, dtype=np.uint64)
        return restored.view(np.dtype("=" + dt_str)).astype(np.float64, copy=True)

    if predictor == 3:
        if sample_format != 3 or bits_per_sample not in (32, 64):
            raise TiffDecodeError(
                "TIFF_INVALID_PREDICTOR3",
                f"Predictor 3 requires IEEE float32/float64, got sf={sample_format}, bps={bits_per_sample}",
            )
        n_planes = bps_bytes
        u8 = np.frombuffer(buf, dtype=np.uint8).reshape(height, n_planes * width)
        shuf = np.cumsum(u8, axis=1, dtype=np.uint16).astype(np.uint8)
        planes = shuf.reshape(height, n_planes, width)
        be_bytes = np.ascontiguousarray(planes.transpose(0, 2, 1))
        be_dt = ">f4" if n_planes == 4 else ">f8"
        return be_bytes.view(be_dt).reshape(height, width).astype(np.float64, copy=True)

    raise TiffDecodeError("TIFF_UNSUPPORTED_PREDICTOR", f"Unsupported Predictor tag 317={predictor}")


def parse_tiff_ifd_from_reader(reader: RandomAccessReader) -> Dict[str, Any]:
    """Pure-Python struct parser for Classic TIFF (42) and BigTIFF (43), LE & BE."""
    hdr = reader.read_at(0, 16)
    bom = hdr[:2]
    if bom == b"II":
        endian = "<"
    elif bom == b"MM":
        endian = ">"
    else:
        raise TiffDecodeError("INVALID_TIFF_BOM", f"Invalid byte-order marker {bom!r}")

    version = int(struct.unpack_from(endian + "H", hdr, 2)[0])
    if version == 42:
        is_bigtiff = False
        ifd_off = int(struct.unpack_from(endian + "I", hdr, 4)[0])
        inline_limit = 4
        entry_size = 12
        cnt_len = 2
    elif version == 43:
        is_bigtiff = True
        off_sz, reserved = struct.unpack_from(endian + "HH", hdr, 4)
        if off_sz != 8 or reserved != 0:
            raise TiffDecodeError("INVALID_BIGTIFF", f"Bad BigTIFF header off_sz={off_sz}, res={reserved}")
        ifd_off = int(struct.unpack_from(endian + "Q", hdr, 8)[0])
        inline_limit = 8
        entry_size = 20
        cnt_len = 8
    else:
        raise TiffDecodeError("UNSUPPORTED_TIFF_VERSION", f"Unsupported TIFF version {version}")

    if ifd_off <= 0:
        raise TiffDecodeError("INVALID_IFD_OFFSET", f"IFD offset {ifd_off} <= 0")

    cnt_bytes = reader.read_at(ifd_off, cnt_len)
    num_entries = int(struct.unpack(endian + ("Q" if is_bigtiff else "H"), cnt_bytes)[0])
    if num_entries <= 0 or num_entries > 4096:
        raise TiffDecodeError("INVALID_IFD_COUNT", f"Implausible IFD entry count {num_entries}")

    entries_raw = reader.read_at(ifd_off + cnt_len, num_entries * entry_size)

    tags: Dict[int, Any] = {}
    raw_ascii_tags: Dict[int, str] = {}

    for i in range(num_entries):
        base = i * entry_size
        if is_bigtiff:
            tag_id, ftype, count = struct.unpack_from(endian + "HHQ", entries_raw, base)
            val_field = entries_raw[base + 12 : base + 20]
        else:
            tag_id, ftype, count = struct.unpack_from(endian + "HHI", entries_raw, base)
            val_field = entries_raw[base + 8 : base + 12]

        if ftype not in _TIFF_TYPE_INFO or count == 0:
            continue
        tsize, tcode = _TIFF_TYPE_INFO[ftype]
        total_sz = tsize * count
        if total_sz <= inline_limit:
            raw_val = val_field[:total_sz]
        else:
            val_off = int(struct.unpack(endian + ("Q" if is_bigtiff else "I"), val_field)[0])
            raw_val = reader.read_at(val_off, total_sz)

        if ftype == 2:
            s_full = raw_val.decode("ascii", errors="replace")
            raw_ascii_tags[int(tag_id)] = s_full
            tags[int(tag_id)] = s_full.rstrip("\x00")
        elif ftype in (5, 10):
            vals_r: List[float] = []
            for k in range(count):
                num, den = struct.unpack_from(endian + tcode, raw_val, k * tsize)
                vals_r.append(float(num) / float(den) if den != 0 else float("nan"))
            tags[int(tag_id)] = vals_r
        else:
            tags[int(tag_id)] = list(struct.unpack(endian + f"{count}{tcode}", raw_val))

    geokeys: Dict[int, Union[int, float, str, List[float]]] = {}
    gkd = tags.get(34735)
    gdouble = tags.get(34736, [])
    gascii_raw = raw_ascii_tags.get(34737, "")
    if gkd is not None:
        if len(gkd) < 4:
            raise TiffDecodeError("INVALID_GEOKEY_DIR", "GeoKeyDirectoryTag shorter than 4 shorts")
        gk_ver, _rev, _minor, nkeys = int(gkd[0]), int(gkd[1]), int(gkd[2]), int(gkd[3])
        if gk_ver != 1 or len(gkd) < 4 + 4 * nkeys:
            raise TiffDecodeError("INVALID_GEOKEY_DIR", f"Bad GeoKeyDirectory header ver={gk_ver}, n={nkeys}")
        for k in range(nkeys):
            key_id, loc, cnt, val_off = (
                int(gkd[4 + 4 * k]),
                int(gkd[4 + 4 * k + 1]),
                int(gkd[4 + 4 * k + 2]),
                int(gkd[4 + 4 * k + 3]),
            )
            if loc == 0:
                geokeys[key_id] = int(val_off)
            elif loc == 34736:
                if val_off < 0 or val_off + cnt > len(gdouble):
                    raise TiffDecodeError("INVALID_GEOKEY_DOUBLE", f"GeoKey {key_id} double slice OOB")
                geokeys[key_id] = (
                    float(gdouble[val_off]) if cnt == 1 else [float(x) for x in gdouble[val_off : val_off + cnt]]
                )
            elif loc == 34737:
                if val_off < 0 or val_off + cnt > len(gascii_raw):
                    raise TiffDecodeError("INVALID_GEOKEY_ASCII", f"GeoKey {key_id} ASCII slice OOB")
                geokeys[key_id] = gascii_raw[val_off : val_off + cnt].rstrip("|\x00")
            else:
                raise TiffDecodeError("INVALID_GEOKEY_LOC", f"Unsupported GeoKey location {loc}")

    gdal_nodata_raw = tags.get(42113)
    gdal_nodata_val: Optional[float] = None
    if gdal_nodata_raw is not None:
        s_nd = str(gdal_nodata_raw).strip().rstrip("\x00").strip()
        if s_nd:
            try:
                gdal_nodata_val = float(s_nd)
            except ValueError as exc:
                raise TiffDecodeError("INVALID_GDAL_NODATA", f"Unparseable GDAL_NODATA={s_nd!r}") from exc

    is_tiled = (322 in tags) and (323 in tags) and (324 in tags)
    is_stripped = 273 in tags
    if is_tiled == is_stripped:
        raise TiffDecodeError("INVALID_TIFF_LAYOUT", "TIFF must be strictly tiled OR stripped")

    return {
        "file_size_bytes": reader.size(),
        "endian": endian,
        "version": version,
        "is_bigtiff": is_bigtiff,
        "layout": "tiled" if is_tiled else "stripped",
        "width": int(tags.get(256, [0])[0]),
        "height": int(tags.get(257, [0])[0]),
        "bits_per_sample": int(tags.get(258, [0])[0]),
        "compression": int(tags.get(259, [1])[0]),
        "samples_per_pixel": int(tags.get(277, [1])[0]),
        "predictor": int(tags.get(317, [1])[0]),
        "sample_format": int(tags.get(339, [1])[0]),
        "tags": tags,
        "geokeys": geokeys,
        "gdal_nodata": gdal_nodata_val,
    }


def extract_geotiff_grid_info(ifd: Mapping[str, Any]) -> Dict[str, Any]:
    """Extract normalized outer-corner geotransform, honoring GTRasterTypeGeoKey = 1025."""
    tags = ifd["tags"]
    geokeys = ifd["geokeys"]
    if 34264 in tags:
        raise TiffDecodeError("ROTATED_GEOTIFF_UNSUPPORTED", "ModelTransformationTag (34264) rejected")

    scale = tags.get(33550)
    tie = tags.get(33922)
    if scale is None or len(scale) < 2 or float(scale[0]) <= 0.0 or float(scale[1]) <= 0.0:
        raise TiffDecodeError("MISSING_PIXEL_SCALE", f"Invalid ModelPixelScaleTag (33550): {scale!r}")
    if tie is None or len(tie) != 6 or any(not math.isfinite(float(v)) for v in tie):
        raise TiffDecodeError("INVALID_TIEPOINT", f"ModelTiepointTag (33922) must have 6 finite values: {tie!r}")

    sx, sy = float(scale[0]), float(scale[1])
    raster_type = int(geokeys.get(1025, 1))
    if raster_type not in (1, 2):
        raise TiffDecodeError("INVALID_RASTER_TYPE_1025", f"GTRasterTypeGeoKey (1025)={raster_type} not in (1, 2)")

    x_tie = float(tie[3]) - float(tie[0]) * sx
    y_tie = float(tie[4]) + float(tie[1]) * sy

    if raster_type == 2:
        x_ul = x_tie - 0.5 * sx
        y_ul = y_tie + 0.5 * sy
    else:
        x_ul = x_tie
        y_ul = y_tie

    w = int(ifd["width"])
    h = int(ifd["height"])
    return {
        "width": w,
        "height": h,
        "sx": sx,
        "sy": sy,
        "raster_type_1025": raster_type,
        "x_ul": x_ul,
        "y_ul": y_ul,
        "x_min": x_ul,
        "x_max": x_ul + w * sx,
        "y_min": y_ul - h * sy,
        "y_max": y_ul,
        "model_type_1024": geokeys.get(1024),
        "gcs_2048": geokeys.get(2048),
        "pcs_3072": geokeys.get(3072),
    }


def _apply_nodata_nan_f64(arr: np.ndarray, gdal_nodata: Optional[float], bits_per_sample: int, sample_format: int) -> np.ndarray:
    out = np.array(arr, dtype=np.float64, copy=False)
    bad = ~np.isfinite(out)
    if gdal_nodata is not None and math.isfinite(gdal_nodata):
        if sample_format == 3 and bits_per_sample == 32:
            with np.errstate(over="ignore"):
                nd_cmp = float(np.float32(gdal_nodata))
            if math.isfinite(nd_cmp):
                tol = max(1.0e-6 * abs(nd_cmp), 1.0e-12)
                bad = bad | (np.abs(out - nd_cmp) <= tol)
            else:
                bad = bad | (out == float(gdal_nodata))
        else:
            bad = bad | (out == float(gdal_nodata))
    if np.any(bad):
        out = out.copy()
        out[bad] = np.nan
    return out


def decode_tiff_window_float64(
    reader: RandomAccessReader,
    ifd: Mapping[str, Any],
    row_start: int,
    row_end: int,
    col_start: int,
    col_end: int,
    *,
    max_coalesce_bytes: int = 4 * 1024 * 1024,
) -> np.ndarray:
    """Decode ONLY strips/tiles intersecting [row_start:row_end, col_start:col_end] to float64 (NaN=NoData)."""
    w = int(ifd["width"])
    h = int(ifd["height"])
    if not (0 <= row_start < row_end <= h and 0 <= col_start < col_end <= w):
        raise TiffDecodeError(
            "TIFF_WINDOW_OOB",
            f"Window [{row_start}:{row_end}, {col_start}:{col_end}] outside {h}x{w}",
        )
    if int(ifd["samples_per_pixel"]) != 1:
        raise TiffDecodeError("TIFF_MULTI_BAND_UNSUPPORTED", f"SamplesPerPixel={ifd['samples_per_pixel']} != 1")

    comp = int(ifd["compression"])
    pred = int(ifd["predictor"])
    bps = int(ifd["bits_per_sample"])
    sfmt = int(ifd["sample_format"])
    endian = str(ifd["endian"])
    tags = ifd["tags"]
    gd_nd = ifd.get("gdal_nodata")

    def _decompress(raw: bytes) -> bytes:
        if comp == 1:
            return raw
        if comp == 5:
            return decode_tiff_lzw(raw)
        if comp in (8, 32946):
            try:
                return zlib.decompress(raw)
            except zlib.error as exc:
                raise TiffDecodeError("TIFF_DEFLATE_CORRUPT", f"Corrupt Deflate stream: {exc}") from exc
        raise TiffDecodeError("TIFF_UNSUPPORTED_COMPRESSION", f"Unsupported compression={comp}")

    out = np.full((row_end - row_start, col_end - col_start), np.nan, dtype=np.float64)

    if ifd["layout"] == "tiled":
        tw = int(tags[322][0])
        th = int(tags[323][0])
        if tw <= 0 or th <= 0:
            raise TiffDecodeError("TIFF_INVALID_TILE_DIMS", f"TileWidth={tw}, TileLength={th}")
        t_offs = tags[324]
        t_bcs = tags.get(325)
        tiles_across = (w + tw - 1) // tw

        tr0 = row_start // th
        tr1 = (row_end - 1) // th
        tc0 = col_start // tw
        tc1 = (col_end - 1) // tw

        needed_blocks: List[Tuple[int, int, int, int, int]] = []
        for tr in range(tr0, tr1 + 1):
            for tc in range(tc0, tc1 + 1):
                tidx = tr * tiles_across + tc
                if tidx >= len(t_offs):
                    raise TiffDecodeError("TIFF_TILE_IDX_OOB", f"Tile index {tidx} >= {len(t_offs)}")
                off = int(t_offs[tidx])
                bc = int(t_bcs[tidx]) if t_bcs is not None else (tw * th * (bps // 8))
                if off == 0 and bc == 0:
                    continue
                needed_blocks.append((off, bc, tr, tc, tidx))

        if isinstance(reader, HttpRangeCogReader) and needed_blocks:
            sorted_b = sorted(needed_blocks, key=lambda x: x[0])
            span_start = sorted_b[0][0]
            span_end = sorted_b[0][0] + sorted_b[0][1]
            for off, bc, _, _, _ in sorted_b[1:]:
                gap = off - span_end
                cand_end = max(span_end, off + bc)
                if 0 <= gap <= 4096 and (cand_end - span_start) <= max_coalesce_bytes:
                    span_end = cand_end
                else:
                    reader.prefetch_span(span_start, span_end - span_start, is_header=False)
                    span_start, span_end = off, off + bc
            reader.prefetch_span(span_start, span_end - span_start, is_header=False)

        for off, bc, tr, tc, _ in needed_blocks:
            ty, tx = tr * th, tc * tw
            ir0, ir1 = max(row_start, ty), min(row_end, ty + th)
            ic0, ic1 = max(col_start, tx), min(col_end, tx + tw)
            chunk = (
                reader.read_at(off, bc, is_header=False)
                if isinstance(reader, HttpRangeCogReader)
                else reader.read_at(off, bc)
            )
            block = _unpredict_block_to_float64(
                _decompress(chunk), th, tw,
                bits_per_sample=bps, sample_format=sfmt, predictor=pred, endian=endian,
            )
            block = _apply_nodata_nan_f64(block, gd_nd, bps, sfmt)
            out[ir0 - row_start : ir1 - row_start, ic0 - col_start : ic1 - col_start] = block[
                ir0 - ty : ir1 - ty, ic0 - tx : ic1 - tx
            ]
    else:
        s_offs = tags[273]
        s_bcs = tags.get(279)
        rps = int(tags.get(278, [h])[0])
        if rps <= 0:
            raise TiffDecodeError("TIFF_INVALID_RPS", f"RowsPerStrip={rps}")
        s0 = row_start // rps
        s1 = (row_end - 1) // rps
        for sidx in range(s0, s1 + 1):
            if sidx >= len(s_offs):
                raise TiffDecodeError("TIFF_STRIP_IDX_OOB", f"Strip {sidx} >= {len(s_offs)}")
            y0 = sidx * rps
            rows_here = min(rps, h - y0)
            off = int(s_offs[sidx])
            bc = int(s_bcs[sidx]) if s_bcs is not None else (rows_here * w * (bps // 8))
            if off == 0 and bc == 0:
                continue
            chunk = (
                reader.read_at(off, bc, is_header=False)
                if isinstance(reader, HttpRangeCogReader)
                else reader.read_at(off, bc)
            )
            block = _unpredict_block_to_float64(
                _decompress(chunk), rows_here, w,
                bits_per_sample=bps, sample_format=sfmt, predictor=pred, endian=endian,
            )
            block = _apply_nodata_nan_f64(block, gd_nd, bps, sfmt)
            ir0, ir1 = max(row_start, y0), min(row_end, y0 + rows_here)
            out[ir0 - row_start : ir1 - row_start, :] = block[ir0 - y0 : ir1 - y0, col_start:col_end]

    return out


def compute_utm_roi_bounds(
    lon_min: float,
    lat_min: float,
    lon_max: float,
    lat_max: float,
    utm_zone: int,
    *,
    collar_m: float = 750.0,
    dx_m: float = TARGET_DX_M,
) -> Dict[str, float]:
    """Project a geographic bounding box to UTM EPSG:269xx, add collar, snap outward to dx_m."""
    lons = np.linspace(lon_min, lon_max, 9)
    lats = np.linspace(lat_min, lat_max, 9)
    e_pts: List[float] = []
    n_pts: List[float] = []
    for la in lats:
        for lo in (lon_min, lon_max):
            e, n = latlon_to_utm_nad83(float(la), float(lo), utm_zone)
            e_pts.append(float(e))
            n_pts.append(float(n))
    for lo in lons:
        for la in (lat_min, lat_max):
            e, n = latlon_to_utm_nad83(float(la), float(lo), utm_zone)
            e_pts.append(float(e))
            n_pts.append(float(n))

    e_min = math.floor((min(e_pts) - collar_m) / dx_m) * dx_m
    e_max = math.ceil((max(e_pts) + collar_m) / dx_m) * dx_m
    n_min = math.floor((min(n_pts) - collar_m) / dx_m) * dx_m
    n_max = math.ceil((max(n_pts) + collar_m) / dx_m) * dx_m
    return {"E_min": float(e_min), "E_max": float(e_max), "N_min": float(n_min), "N_max": float(n_max)}


def utm_bounds_to_geo_bbox(utm_bounds: Mapping[str, float], utm_zone: int) -> Tuple[float, float, float, float]:
    """Compute tight NAD83 (lon_min, lat_min, lon_max, lat_max) enclosing a UTM ROI."""
    es = np.linspace(float(utm_bounds["E_min"]), float(utm_bounds["E_max"]), 9)
    ns = np.linspace(float(utm_bounds["N_min"]), float(utm_bounds["N_max"]), 9)
    eg, ng = np.meshgrid(es, ns)
    lats, lons = utm_to_latlon_nad83(eg, ng, utm_zone)
    return float(np.min(lons)), float(np.min(lats)), float(np.max(lons)), float(np.max(lats))


def intersecting_1deg_tile_keys(
    lon_min: float,
    lat_min: float,
    lon_max: float,
    lat_max: float,
) -> List[Dict[str, Any]]:
    """Enumerate all intersecting 1-degree USGS 3DEP tiles (1, 2, or 4 tiles across seams)."""
    lon_lo = int(math.floor(lon_min))
    lon_hi = int(math.floor(lon_max - 1.0e-12))
    lat_lo = int(math.floor(lat_min))
    lat_hi = int(math.floor(lat_max - 1.0e-12))
    tiles: List[Dict[str, Any]] = []
    for lat_s in range(lat_lo, lat_hi + 1):
        lat_n = lat_s + 1
        ns_code = f"n{abs(lat_n):02d}" if lat_n >= 0 else f"s{abs(lat_n):02d}"
        for lon_w in range(lon_lo, lon_hi + 1):
            ew_code = f"w{abs(lon_w):03d}" if lon_w < 0 else f"e{abs(lon_w):03d}"
            tile_key = f"{ns_code}{ew_code}"
            tiles.append(
                {
                    "tile_key": tile_key,
                    "lon_w": float(lon_w),
                    "lon_e": float(lon_w + 1),
                    "lat_s": float(lat_s),
                    "lat_n": float(lat_s + 1),
                    "canonical_url": (
                        f"https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/"
                        f"TIFF/current/{tile_key}/USGS_13_{tile_key}.tif"
                    ),
                }
            )
    return tiles


def mosaic_and_resample_cogs_to_utm25m(
    cog_readers: Sequence[Tuple[str, RandomAccessReader]],
    utm_bounds: Mapping[str, float],
    utm_zone: int,
    *,
    dx_m: float = TARGET_DX_M,
    quadrature_n: int = 5,
) -> Dict[str, Any]:
    """Stream ONLY intersecting tiles from 1, 2, or 4 1-deg geographic COGs and conservatively
    resample via 5x5 sub-cell Kruger TM quadrature onto 25.0 m UTM (origin='lower', float64).
    """
    if not cog_readers:
        raise TiffDecodeError("NO_COG_SOURCES", "At least one COG reader is required")

    e_min = float(utm_bounds["E_min"])
    e_max = float(utm_bounds["E_max"])
    n_min = float(utm_bounds["N_min"])
    n_max = float(utm_bounds["N_max"])
    nx = int(round((e_max - e_min) / dx_m))
    ny = int(round((n_max - n_min) / dx_m))
    if nx <= 0 or ny <= 0:
        raise TiffDecodeError("INVALID_UTM_ROI", f"Non-positive grid dims ({ny}, {nx})")

    geo_lon_min, geo_lat_min, geo_lon_max, geo_lat_max = utm_bounds_to_geo_bbox(utm_bounds, utm_zone)

    loaded_tiles: List[Dict[str, Any]] = []
    for label, reader in cog_readers:
        ifd = parse_tiff_ifd_from_reader(reader)
        ginfo = extract_geotiff_grid_info(ifd)
        sx, sy = ginfo["sx"], ginfo["sy"]
        pad_lon, pad_lat = 3.0 * sx, 3.0 * sy

        ix_min = max(geo_lon_min - pad_lon, ginfo["x_min"])
        ix_max = min(geo_lon_max + pad_lon, ginfo["x_max"])
        iy_min = max(geo_lat_min - pad_lat, ginfo["y_min"])
        iy_max = min(geo_lat_max + pad_lat, ginfo["y_max"])
        if ix_min >= ix_max or iy_min >= iy_max:
            continue

        c0 = max(0, int(math.floor((ix_min - ginfo["x_ul"]) / sx)))
        c1 = min(ginfo["width"], int(math.ceil((ix_max - ginfo["x_ul"]) / sx)))
        r0 = max(0, int(math.floor((ginfo["y_ul"] - iy_max) / sy)))
        r1 = min(ginfo["height"], int(math.ceil((ginfo["y_ul"] - iy_min) / sy)))
        if c0 >= c1 or r0 >= r1:
            continue

        win = decode_tiff_window_float64(reader, ifd, r0, r1, c0, c1)
        win_x_ul = ginfo["x_ul"] + c0 * sx
        win_y_ul = ginfo["y_ul"] - r0 * sy

        cx_mid = 0.5 * (ginfo["x_min"] + ginfo["x_max"])
        cy_mid = 0.5 * (ginfo["y_min"] + ginfo["y_max"])
        prim_lon_w = float(math.floor(cx_mid))
        prim_lat_s = float(math.floor(cy_mid))

        loaded_tiles.append(
            {
                "label": label,
                "ifd": ifd,
                "ginfo": ginfo,
                "r0": r0,
                "r1": r1,
                "c0": c0,
                "c1": c1,
                "win": win,
                "win_x_ul": win_x_ul,
                "win_y_ul": win_y_ul,
                "sx": sx,
                "sy": sy,
                "prim_bounds": (prim_lon_w, prim_lat_s, prim_lon_w + 1.0, prim_lat_s + 1.0),
                "header_bytes": getattr(reader, "header_bytes_fetched", 0),
                "tile_bytes": getattr(reader, "tile_bytes_fetched", 0),
                "range_requests": getattr(reader, "range_requests", 0),
            }
        )

    if not loaded_tiles:
        raise TiffDecodeError("COG_NO_COVERAGE", "Zero COG tiles intersect the requested UTM ROI")

    seam_diagnostics: List[Dict[str, Any]] = []
    for i in range(len(loaded_tiles)):
        for j in range(i + 1, len(loaded_tiles)):
            ti, tj = loaded_tiles[i], loaded_tiles[j]
            ov_x0 = max(ti["win_x_ul"], tj["win_x_ul"])
            ov_x1 = min(ti["win_x_ul"] + ti["win"].shape[1] * ti["sx"], tj["win_x_ul"] + tj["win"].shape[1] * tj["sx"])
            ov_y0 = max(ti["win_y_ul"] - ti["win"].shape[0] * ti["sy"], tj["win_y_ul"] - tj["win"].shape[0] * tj["sy"])
            ov_y1 = min(ti["win_y_ul"], tj["win_y_ul"])
            if ov_x1 > ov_x0 + 0.5 * ti["sx"] and ov_y1 > ov_y0 + 0.5 * ti["sy"]:
                xs = np.linspace(ov_x0 + 0.25 * ti["sx"], ov_x1 - 0.25 * ti["sx"], 16)
                ys = np.linspace(ov_y0 + 0.25 * ti["sy"], ov_y1 - 0.25 * ti["sy"], 16)
                xg, yg = np.meshgrid(xs, ys)
                ci = np.clip(np.floor((xg - ti["win_x_ul"]) / ti["sx"]).astype(np.int64), 0, ti["win"].shape[1] - 1)
                ri = np.clip(np.floor((ti["win_y_ul"] - yg) / ti["sy"]).astype(np.int64), 0, ti["win"].shape[0] - 1)
                cj = np.clip(np.floor((xg - tj["win_x_ul"]) / tj["sx"]).astype(np.int64), 0, tj["win"].shape[1] - 1)
                rj = np.clip(np.floor((tj["win_y_ul"] - yg) / tj["sy"]).astype(np.int64), 0, tj["win"].shape[0] - 1)
                vi = ti["win"][ri, ci]
                vj = tj["win"][rj, cj]
                fin = np.isfinite(vi) & np.isfinite(vj)
                if np.any(fin):
                    diff = vi[fin] - vj[fin]
                    seam_diagnostics.append(
                        {
                            "pair": [ti["label"], tj["label"]],
                            "overlap_samples": int(np.sum(fin)),
                            "max_abs_diff_m": float(np.max(np.abs(diff))),
                            "rmse_m": float(np.sqrt(np.mean(diff * diff))),
                        }
                    )

    q_n = int(quadrature_n)
    sub_dx = dx_m / float(q_n)
    e_sub = e_min + (np.arange(nx * q_n, dtype=np.float64) + 0.5) * sub_dx

    obsH_25m = np.empty((ny, nx), dtype=np.float64)
    band_rows = 32
    src_weighted_sum = 0.0
    src_weight_total = 0.0

    for r0_25 in range(0, ny, band_rows):
        r1_25 = min(ny, r0_25 + band_rows)
        n_sub = n_min + (np.arange(r0_25 * q_n, r1_25 * q_n, dtype=np.float64) + 0.5) * sub_dx
        eg, ng = np.meshgrid(e_sub, n_sub)
        lat_q, lon_q = utm_to_latlon_nad83(eg, ng, utm_zone)

        z_sub = np.full(lat_q.shape, np.nan, dtype=np.float64)
        filled = np.zeros(lat_q.shape, dtype=bool)

        for t in loaded_tiles:
            plon0, plat0, plon1, plat1 = t["prim_bounds"]
            win_h, win_w = t["win"].shape
            c_idx = np.floor((lon_q - t["win_x_ul"]) / t["sx"]).astype(np.int64)
            r_idx = np.floor((t["win_y_ul"] - lat_q) / t["sy"]).astype(np.int64)
            in_win = (c_idx >= 0) & (c_idx < win_w) & (r_idx >= 0) & (r_idx < win_h)
            in_prim = (lon_q >= plon0) & (lon_q < plon1) & (lat_q >= plat0) & (lat_q < plat1)
            sel = (~filled) & in_prim & in_win
            if np.any(sel):
                z_sub[sel] = t["win"][r_idx[sel], c_idx[sel]]
                filled[sel] = True

        if not np.all(filled):
            for t in loaded_tiles:
                win_h, win_w = t["win"].shape
                c_idx = np.floor((lon_q - t["win_x_ul"]) / t["sx"]).astype(np.int64)
                r_idx = np.floor((t["win_y_ul"] - lat_q) / t["sy"]).astype(np.int64)
                in_win = (c_idx >= 0) & (c_idx < win_w) & (r_idx >= 0) & (r_idx < win_h)
                sel = (~filled) & in_win
                if np.any(sel):
                    z_sub[sel] = t["win"][r_idx[sel], c_idx[sel]]
                    filled[sel] = True

        fin_sub = np.isfinite(z_sub)
        if np.any(fin_sub):
            w_cos = np.cos(np.deg2rad(lat_q[fin_sub]))
            src_weighted_sum += float(np.sum(z_sub[fin_sub] * w_cos))
            src_weight_total += float(np.sum(w_cos))

        nb = r1_25 - r0_25
        blocks = z_sub.reshape(nb, q_n, nx, q_n)
        any_nan = np.any(~np.isfinite(blocks), axis=(1, 3))
        means = np.mean(np.where(np.isfinite(blocks), blocks, 0.0), axis=(1, 3))
        obsH_25m[r0_25:r1_25, :] = np.where(any_nan, np.nan, means)

    n_nodata = int(np.sum(~np.isfinite(obsH_25m)))
    mean_25m = float(np.nanmean(obsH_25m)) if n_nodata < obsH_25m.size else float("nan")
    mean_src_metric = src_weighted_sum / src_weight_total if src_weight_total > 0.0 else float("nan")
    mean_conservation_err_m = (
        abs(mean_25m - mean_src_metric) if (math.isfinite(mean_25m) and math.isfinite(mean_src_metric)) else float("nan")
    )

    lat_mid = 0.5 * (geo_lat_min + geo_lat_max)
    lon_mid = 0.5 * (geo_lon_min + geo_lon_max)
    return {
        "acquisition_path": "PATH_A_COG_HTTP_RANGE",
        "obsH_25m": np.ascontiguousarray(obsH_25m, dtype=np.float64),
        "utm_bounds": {"E_min": e_min, "E_max": e_max, "N_min": n_min, "N_max": n_max},
        "utm_zone": int(utm_zone),
        "horizontal_crs": f"EPSG:{26900 + int(utm_zone)}",
        "vertical_datum": "NAVD88 [USGS 3DEP 1/3-arcsec]",
        "dx_m": float(dx_m),
        "ny": int(ny),
        "nx": int(nx),
        "n_nodata_roi": int(n_nodata),
        "tiles_used": [
            {
                "label": t["label"],
                "raster_type_1025": int(t["ginfo"]["raster_type_1025"]),
                "compression": int(t["ifd"]["compression"]),
                "predictor": int(t["ifd"]["predictor"]),
                "window_rc": [int(t["r0"]), int(t["r1"]), int(t["c0"]), int(t["c1"])],
                "header_bytes": int(t["header_bytes"]),
                "tile_bytes": int(t["tile_bytes"]),
                "range_requests": int(t["range_requests"]),
            }
            for t in loaded_tiles
        ],
        "seam_diagnostics": seam_diagnostics,
        "mean_conservation_err_m": float(mean_conservation_err_m),
        "utm_areal_distortion_pct": float(utm_areal_distortion_pct(lat_mid, lon_mid, utm_zone)),
    }


def resample_utm10m_to_utm25m_exact(
    arr_10m_n2s: np.ndarray,
    ginfo_10m: Mapping[str, Any],
    utm_bounds: Mapping[str, float],
    *,
    dx_m: float = TARGET_DX_M,
) -> np.ndarray:
    """Exact 5 m-GCD 5x5 conservative cell-area aggregation from 10.0 m UTM -> 25.0 m UTM (origin='lower')."""
    e_min = float(utm_bounds["E_min"])
    e_max = float(utm_bounds["E_max"])
    n_min = float(utm_bounds["N_min"])
    n_max = float(utm_bounds["N_max"])
    nx = int(round((e_max - e_min) / dx_m))
    ny = int(round((n_max - n_min) / dx_m))
    q_n = 5
    sub_dx = dx_m / float(q_n)

    e_sub = e_min + (np.arange(nx * q_n, dtype=np.float64) + 0.5) * sub_dx
    n_sub = n_min + (np.arange(ny * q_n, dtype=np.float64) + 0.5) * sub_dx

    sx, sy = float(ginfo_10m["sx"]), float(ginfo_10m["sy"])
    x_ul, y_ul = float(ginfo_10m["x_ul"]), float(ginfo_10m["y_ul"])
    h10, w10 = arr_10m_n2s.shape

    c_idx = np.floor((e_sub - x_ul) / sx).astype(np.int64)
    r_idx = np.floor((y_ul - n_sub) / sy).astype(np.int64)
    if np.any((c_idx < 0) | (c_idx >= w10)) or np.any((r_idx < 0) | (r_idx >= h10)):
        raise TiffDecodeError(
            "PATH_B_EXTENT_SHORT",
            "10 m UTM GeoTIFF does not fully cover requested 25 m UTM ROI",
        )

    sampled = arr_10m_n2s[r_idx[:, None], c_idx[None, :]]
    blocks = sampled.reshape(ny, q_n, nx, q_n)
    any_nan = np.any(~np.isfinite(blocks), axis=(1, 3))
    means = np.mean(np.where(np.isfinite(blocks), blocks, 0.0), axis=(1, 3))
    return np.ascontiguousarray(np.where(any_nan, np.nan, means), dtype=np.float64)


def fetch_and_resample_imageserver_utm25m(
    http_client: BoundedFederalHttpClient,
    site_id: str,
    utm_bounds: Mapping[str, float],
    utm_zone: int,
    tmp_dir: Path,
    *,
    dx_m: float = TARGET_DX_M,
    src_px_m: float = 10.0,
) -> Dict[str, Any]:
    """Fallback Path B: cropped 10 m float32 UTM GeoTIFF from elevation.nationalmap.gov ImageServer."""
    e_min = float(utm_bounds["E_min"])
    e_max = float(utm_bounds["E_max"])
    n_min = float(utm_bounds["N_min"])
    n_max = float(utm_bounds["N_max"])

    req_e_min = math.floor(e_min / src_px_m) * src_px_m
    req_e_max = math.ceil(e_max / src_px_m) * src_px_m
    req_n_min = math.floor(n_min / src_px_m) * src_px_m
    req_n_max = math.ceil(n_max / src_px_m) * src_px_m
    w10 = int(round((req_e_max - req_e_min) / src_px_m))
    h10 = int(round((req_n_max - req_n_min) / src_px_m))
    if w10 > T1_PATH_B_MAX_DIM_PX or h10 > T1_PATH_B_MAX_DIM_PX:
        raise TiffDecodeError(
            "PATH_B_EXCEEDS_4000PX",
            f"Requested ImageServer exportImage size {w10}x{h10} exceeds {T1_PATH_B_MAX_DIM_PX}x{T1_PATH_B_MAX_DIM_PX}",
        )

    epsg_code = 26900 + int(utm_zone)
    params = urllib.parse.urlencode(
        {
            "bbox": f"{req_e_min:.1f},{req_n_min:.1f},{req_e_max:.1f},{req_n_max:.1f}",
            "bboxSR": str(epsg_code),
            "imageSR": str(epsg_code),
            "size": f"{w10},{h10}",
            "format": "tiff",
            "pixelType": "F32",
            "interpolation": "RSP_BilinearInterpolation",
            "f": "image",
        }
    )
    url = (
        "https://elevation.nationalmap.gov/arcgis/rest/services/"
        f"3DEPElevation/ImageServer/exportImage?{params}"
    )

    with transient_tif_context(tmp_dir, prefix=f"cp117b_pathb_{site_id}_") as tif_path:
        with tif_path.open("wb") as fout:
            resp = http_client.get(url, site_id=site_id, dest_file=fout)
        if resp.status_code != 200:
            raise TiffDecodeError("PATH_B_HTTP_ERROR", f"ImageServer returned HTTP {resp.status_code}")

        with tif_path.open("rb") as fin:
            reader = StreamRangeReader(fin)
            ifd = parse_tiff_ifd_from_reader(reader)
            ginfo = extract_geotiff_grid_info(ifd)
            pcs = ginfo.get("pcs_3072")
            if pcs is not None and int(pcs) != epsg_code:
                raise TiffDecodeError("PATH_B_CRS_MISMATCH", f"GeoKey 3072={pcs} != expected {epsg_code}")
            arr_10m = decode_tiff_window_float64(reader, ifd, 0, int(ifd["height"]), 0, int(ifd["width"]))

        obsH_25m = resample_utm10m_to_utm25m_exact(arr_10m, ginfo, utm_bounds, dx_m=dx_m)
        bytes_fetched = int(tif_path.stat().st_size)

    n_nodata = int(np.sum(~np.isfinite(obsH_25m)))
    geo_lon_min, geo_lat_min, geo_lon_max, geo_lat_max = utm_bounds_to_geo_bbox(utm_bounds, utm_zone)
    return {
        "acquisition_path": "PATH_B_IMAGESERVER_10M_UTM",
        "obsH_25m": obsH_25m,
        "utm_bounds": {"E_min": e_min, "E_max": e_max, "N_min": n_min, "N_max": n_max},
        "utm_zone": int(utm_zone),
        "horizontal_crs": f"EPSG:{epsg_code}",
        "vertical_datum": "NAVD88 (inherited from USGS 3DEP ImageServer documentation; vertical GeoKeys omitted)",
        "dx_m": float(dx_m),
        "ny": int(obsH_25m.shape[0]),
        "nx": int(obsH_25m.shape[1]),
        "n_nodata_roi": int(n_nodata),
        "imageserver_url": url,
        "imageserver_size_px": [w10, h10],
        "imageserver_bytes": bytes_fetched,
        "transient_tif_unlinked": True,
        "utm_areal_distortion_pct": float(
            utm_areal_distortion_pct(0.5 * (geo_lat_min + geo_lat_max), 0.5 * (geo_lon_min + geo_lon_max), utm_zone)
        ),
    }


# ==============================================================================
# 4. PURE-PYTHON POLYGON GEOMETRY HELPERS (FOR WBD HUC12 & WATERBODY FILTERS)
# ==============================================================================

def point_in_ring(lon: float, lat: float, ring: Sequence[Sequence[float]]) -> bool:
    """Standard ray-casting point-in-polygon check (inclusive of boundary)."""
    n = len(ring)
    if n < 3:
        return False
    inside = False
    x, y = float(lon), float(lat)
    x1, y1 = float(ring[0][0]), float(ring[0][1])
    for i in range(1, n + 1):
        x2, y2 = float(ring[i % n][0]), float(ring[i % n][1])
        # Boundary tolerance
        if min(x1, x2) - 1e-12 <= x <= max(x1, x2) + 1e-12 and min(y1, y2) - 1e-12 <= y <= max(y1, y2) + 1e-12:
            cross = (x - x1) * (y2 - y1) - (y - y1) * (x2 - x1)
            if abs(cross) <= 1e-12:
                return True
        if (y1 > y) != (y2 > y):
            x_int = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_int:
                inside = not inside
        x1, y1 = x2, y2
    return inside


def point_in_esri_rings(lon: float, lat: float, rings: Sequence[Sequence[Sequence[float]]]) -> bool:
    """Even-odd point containment across Esri JSON polygon rings (outer + holes)."""
    inside = False
    for ring in rings:
        if point_in_ring(lon, lat, ring):
            inside = not inside
    return inside


def point_in_geojson_polygon(lon: float, lat: float, geojson_obj: Mapping[str, Any]) -> bool:
    """Point containment across GeoJSON Polygon, MultiPolygon, Feature, or FeatureCollection."""
    gtype = geojson_obj.get("type")
    if gtype == "FeatureCollection":
        return any(point_in_geojson_polygon(lon, lat, f) for f in geojson_obj.get("features", []))
    if gtype == "Feature":
        geom = geojson_obj.get("geometry")
        return bool(geom) and point_in_geojson_polygon(lon, lat, geom)
    if gtype == "Polygon":
        coords = geojson_obj.get("coordinates", [])
        if not coords:
            return False
        if not point_in_ring(lon, lat, coords[0]):
            return False
        return not any(point_in_ring(lon, lat, hole) for hole in coords[1:])
    if gtype == "MultiPolygon":
        for poly in geojson_obj.get("coordinates", []):
            if poly and point_in_ring(lon, lat, poly[0]) and not any(point_in_ring(lon, lat, h) for h in poly[1:]):
                return True
        return False
    return False


# ==============================================================================
# 5. HYDROLOGY (4-PF BARNES PRIORITY-FLOOD, D8, D-INF), M_SUB_MATCH, IC400 & MORPHOMETRY
# ==============================================================================

SQRT2: float = math.sqrt(2.0)

D8_DIRS: Tuple[Tuple[str, int, int, float, float], ...] = (
    ("E", 0, 1, 1.0, 0.0),
    ("SE", -1, 1, SQRT2, 7.0 * math.pi / 4.0),
    ("S", -1, 0, 1.0, 3.0 * math.pi / 2.0),
    ("SW", -1, -1, SQRT2, 5.0 * math.pi / 4.0),
    ("W", 0, -1, 1.0, math.pi),
    ("NW", 1, -1, SQRT2, 3.0 * math.pi / 4.0),
    ("N", 1, 0, 1.0, math.pi / 2.0),
    ("NE", 1, 1, SQRT2, math.pi / 4.0),
)
D8_DIRS_REV: Tuple[Tuple[str, int, int, float, float], ...] = tuple(reversed(D8_DIRS))

DINF_FACETS_8: Tuple[Tuple[int, str, int, int, int, int, int, int], ...] = (
    (0, "E-NE", 0, 1, 1, 1, 0, 1),
    (1, "N-NE", 1, 0, 1, 1, 1, -1),
    (2, "N-NW", 1, 0, 1, -1, 1, 1),
    (3, "W-NW", 0, -1, 1, -1, 2, -1),
    (4, "W-SW", 0, -1, -1, -1, 2, 1),
    (5, "S-SW", -1, 0, -1, -1, 3, -1),
    (6, "S-SE", -1, 0, -1, 1, 3, 1),
    (7, "E-SE", 0, 1, -1, 1, 4, -1),
)

PF_VARIANT_NAMES_4: Tuple[str, ...] = (
    "PF_EPS1E5_FWD",
    "PF_EPS1E5_REV",
    "PF_EPS1E4_FWD",
    "PF_EPS0_BFS",
)


def _build_edge_masks(ny: int, nx: int) -> Tuple[np.ndarray, np.ndarray]:
    perim = np.zeros((ny, nx), dtype=bool)
    perim[0, :] = True
    perim[-1, :] = True
    perim[:, 0] = True
    perim[:, -1] = True

    edge_ring1 = np.zeros((ny, nx), dtype=bool)
    edge_ring1[:2, :] = True
    edge_ring1[-2:, :] = True
    edge_ring1[:, :2] = True
    edge_ring1[:, -2:] = True
    return perim, edge_ring1


def priority_flood_variant(z_raw: np.ndarray, variant: str = "PF_EPS1E5_FWD") -> Tuple[np.ndarray, np.ndarray]:
    """Deterministic Barnes (2014) Priority-Flood matching att105d2 exact 4-PF conventions."""
    if variant == "PF_EPS1E5_FWD":
        eps, dirs, rev_tie = 1.0e-5, D8_DIRS, False
    elif variant == "PF_EPS1E5_REV":
        eps, dirs, rev_tie = 1.0e-5, D8_DIRS_REV, True
    elif variant == "PF_EPS1E4_FWD":
        eps, dirs, rev_tie = 1.0e-4, D8_DIRS, False
    elif variant == "PF_EPS0_BFS":
        eps, dirs, rev_tie = 0.0, D8_DIRS, False
    else:
        raise ValueError(f"Unknown Priority-Flood variant: {variant!r}")

    z = np.ascontiguousarray(z_raw, dtype=np.float64)
    ny, nx = z.shape
    n = ny * nx
    z_flat = z.ravel().tolist()
    zf_flat = [0.0] * n
    visited = bytearray(n)

    heap: List[Tuple[float, int, int, int]] = []
    heappush = heapq.heappush
    heappop = heapq.heappop

    for r in range(ny):
        row_off = r * nx
        cols = range(nx) if (r == 0 or r == ny - 1) else (0, nx - 1)
        for c in cols:
            idx = row_off + c
            zv = z_flat[idx]
            zf_flat[idx] = zv
            visited[idx] = 1
            if rev_tie:
                heappush(heap, (zv, -r, -c, idx))
            else:
                heappush(heap, (zv, r, c, idx))

    nbrs = tuple((dr, dc, eps * df) for _, dr, dc, df, _ in dirs)
    ny_m1, nx_m1 = ny - 1, nx - 1

    if eps > 0.0:
        if rev_tie:
            while heap:
                zu, neg_r, neg_c, _ = heappop(heap)
                r, c = -neg_r, -neg_c
                for dr, dc, step_eps in nbrs:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr <= ny_m1 and 0 <= nc <= nx_m1:
                        nidx = nr * nx + nc
                        if not visited[nidx]:
                            visited[nidx] = 1
                            z_cand = z_flat[nidx]
                            z_min = zu + step_eps
                            if z_cand < z_min:
                                z_cand = z_min
                            zf_flat[nidx] = z_cand
                            heappush(heap, (z_cand, -nr, -nc, nidx))
        else:
            while heap:
                zu, r, c, _ = heappop(heap)
                for dr, dc, step_eps in nbrs:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr <= ny_m1 and 0 <= nc <= nx_m1:
                        nidx = nr * nx + nc
                        if not visited[nidx]:
                            visited[nidx] = 1
                            z_cand = z_flat[nidx]
                            z_min = zu + step_eps
                            if z_cand < z_min:
                                z_cand = z_min
                            zf_flat[nidx] = z_cand
                            heappush(heap, (z_cand, nr, nc, nidx))
    else:
        while heap:
            zu, r, c, _ = heappop(heap)
            for dr, dc, _ in nbrs:
                nr, nc = r + dr, c + dc
                if 0 <= nr <= ny_m1 and 0 <= nc <= nx_m1:
                    nidx = nr * nx + nc
                    if not visited[nidx]:
                        visited[nidx] = 1
                        z_cand = z_flat[nidx]
                        if z_cand < zu:
                            z_cand = zu
                        zf_flat[nidx] = z_cand
                        heappush(heap, (z_cand, nr, nc, nidx))

    z_filled = np.asarray(zf_flat, dtype=np.float64).reshape(ny, nx)
    return z_filled, (z_filled - z) > 0.05


def _resolve_flats_bfs(
    z_filled: np.ndarray,
    recv: np.ndarray,
    L_cell: np.ndarray,
    theta: np.ndarray,
    dx: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    ny, nx = z_filled.shape
    n = ny * nx
    zf_l = z_filled.ravel().tolist()
    rcv_l = recv.ravel().tolist()
    l_l = L_cell.ravel().tolist()
    th_l = theta.ravel().tolist()
    perim, _ = _build_edge_masks(ny, nx)
    perim_l = perim.ravel().tolist()

    resolved = bytearray(n)
    q: deque[int] = deque()
    for idx in range(n):
        if perim_l[idx] or rcv_l[idx] >= 0:
            resolved[idx] = 1
            q.append(idx)

    nbr_steps = tuple((-dr, -dc, dx * df, az) for _, dr, dc, df, az in D8_DIRS)
    popleft = q.popleft
    append = q.append

    while q:
        u = popleft()
        ur, uc = divmod(u, nx)
        zu = zf_l[u]
        for step_r, step_c, seg_len, az in nbr_steps:
            nr, nc = ur + step_r, uc + step_c
            if 0 <= nr < ny and 0 <= nc < nx:
                nb = nr * nx + nc
                if not resolved[nb] and zf_l[nb] == zu:
                    resolved[nb] = 1
                    rcv_l[nb] = u
                    l_l[nb] = seg_len
                    th_l[nb] = az
                    append(nb)

    return (
        np.asarray(rcv_l, dtype=np.int32).reshape(ny, nx),
        np.asarray(l_l, dtype=np.float64).reshape(ny, nx),
        np.asarray(th_l, dtype=np.float64).reshape(ny, nx),
    )


def extract_d8(
    z_filled: np.ndarray,
    dx: float = TARGET_DX_M,
    *,
    reverse_dirs: bool = False,
    resolve_flats_bfs: bool = False,
) -> Dict[str, Any]:
    """Deterministic D8 steepest descent with Kahn topological accumulation."""
    zf = np.ascontiguousarray(z_filled, dtype=np.float64)
    ny, nx = zf.shape
    n = ny * nx
    dA = dx * dx
    dirs = D8_DIRS_REV if reverse_dirs else D8_DIRS

    best_slope = np.zeros((ny - 2, nx - 2), dtype=np.float64)
    best_k = np.full((ny - 2, nx - 2), -1, dtype=np.int32)
    z_center = zf[1:-1, 1:-1]

    for k, (_, dr, dc, df, _) in enumerate(dirs):
        z_nb = zf[1 + dr : ny - 1 + dr, 1 + dc : nx - 1 + dc]
        sl = (z_center - z_nb) / (dx * df)
        strictly_better = sl > best_slope
        best_slope = np.where(strictly_better, sl, best_slope)
        best_k = np.where(strictly_better, k, best_k)

    recv = np.full((ny, nx), -1, dtype=np.int32)
    L_cell = np.zeros((ny, nx), dtype=np.float64)
    S_d8 = np.zeros((ny, nx), dtype=np.float64)
    theta = np.full((ny, nx), np.nan, dtype=np.float64)

    dr_lut = np.array([d[1] for d in dirs], dtype=np.int32)
    dc_lut = np.array([d[2] for d in dirs], dtype=np.int32)
    df_lut = np.array([d[3] for d in dirs], dtype=np.float64)
    az_lut = np.array([d[4] for d in dirs], dtype=np.float64)

    valid_int = best_k >= 0
    rr_int = np.broadcast_to(np.arange(1, ny - 1, dtype=np.int32)[:, None], (ny - 2, nx - 2))
    cc_int = np.broadcast_to(np.arange(1, nx - 1, dtype=np.int32)[None, :], (ny - 2, nx - 2))
    k_safe = np.where(valid_int, best_k, 0)
    nr_int = rr_int + dr_lut[k_safe]
    nc_int = cc_int + dc_lut[k_safe]

    recv[1:-1, 1:-1] = np.where(valid_int, nr_int * nx + nc_int, -1)
    L_cell[1:-1, 1:-1] = np.where(valid_int, dx * df_lut[k_safe], 0.0)
    S_d8[1:-1, 1:-1] = np.where(valid_int, best_slope, 0.0)
    theta[1:-1, 1:-1] = np.where(valid_int, az_lut[k_safe], np.nan)

    if resolve_flats_bfs:
        recv, L_cell, theta = _resolve_flats_bfs(zf, recv, L_cell, theta, dx)

    leftover_pits = int(np.sum(recv[1:-1, 1:-1] < 0))
    recv_flat = recv.ravel()
    zf_flat = zf.ravel()
    active_u = np.flatnonzero(recv_flat >= 0)
    upslope_links = (
        int(np.sum(zf_flat[recv_flat[active_u]] > zf_flat[active_u]))
        if resolve_flats_bfs
        else int(np.sum(zf_flat[recv_flat[active_u]] >= zf_flat[active_u]))
    )

    indeg = np.bincount(recv_flat[active_u], minlength=n).astype(np.int32)
    q: deque[int] = deque(np.flatnonzero(indeg == 0).tolist())
    recv_list = recv_flat.tolist()
    indeg_list = indeg.tolist()
    topo_order: List[int] = []
    while q:
        u = q.popleft()
        topo_order.append(u)
        v = recv_list[u]
        if v >= 0:
            indeg_list[v] -= 1
            if indeg_list[v] == 0:
                q.append(v)
    flow_cycles = int(n - len(topo_order))

    perim, edge_ring1 = _build_edge_masks(ny, nx)
    er1_flat = edge_ring1.ravel().tolist()
    A_list = [dA] * n
    edge_list = list(er1_flat)
    for u in topo_order:
        v = recv_list[u]
        if v >= 0:
            A_list[v] += A_list[u]
            if edge_list[u]:
                edge_list[v] = True

    A_arr = np.asarray(A_list, dtype=np.float64).reshape(ny, nx)
    touches_edge = np.asarray(edge_list, dtype=bool).reshape(ny, nx)
    perim_sum = float(np.sum(A_arr[perim]))
    expected_total = float(n) * dA
    area_rel_err = abs(perim_sum - expected_total) / expected_total

    return {
        "recv": recv,
        "A_m2": A_arr,
        "L_cell": L_cell,
        "S_d8": S_d8,
        "theta": theta,
        "topo_order": topo_order,
        "touches_edge_ring1": touches_edge,
        "leftover_pits": leftover_pits,
        "upslope_links": upslope_links,
        "flow_cycles": flow_cycles,
        "area_conservation_rel_err": float(area_rel_err),
    }


def extract_dinf(z_filled: np.ndarray, dx: float = TARGET_DX_M) -> Dict[str, Any]:
    """Tarboton (1997) 8-facet D-infinity extractor (origin='lower')."""
    zf = np.ascontiguousarray(z_filled, dtype=np.float64)
    ny, nx = zf.shape
    n = ny * nx
    dA = dx * dx
    pi_over_4 = math.pi / 4.0
    sqrt2_dx = SQRT2 * dx

    z0 = zf[1:-1, 1:-1]
    ny_i, nx_i = ny - 2, nx - 2
    best_s = np.zeros((ny_i, nx_i), dtype=np.float64)
    best_r = np.zeros((ny_i, nx_i), dtype=np.float64)
    best_f = np.full((ny_i, nx_i), -1, dtype=np.int32)

    for f_idx, _, e1_dr, e1_dc, e2_dr, e2_dc, _, _ in DINF_FACETS_8:
        e1 = zf[1 + e1_dr : ny - 1 + e1_dr, 1 + e1_dc : nx - 1 + e1_dc]
        e2 = zf[1 + e2_dr : ny - 1 + e2_dr, 1 + e2_dc : nx - 1 + e2_dc]
        s1 = (z0 - e1) / dx
        s2 = (e1 - e2) / dx
        rf = np.arctan2(s2, s1)
        lt0 = rf < 0.0
        gt45 = rf > pi_over_4
        rf_clamped = np.where(lt0, 0.0, np.where(gt45, pi_over_4, rf))
        sf = np.where(lt0, s1, np.where(gt45, (z0 - e2) / sqrt2_dx, np.hypot(s1, s2)))
        better = sf > best_s
        best_s = np.where(better, sf, best_s)
        best_r = np.where(better, rf_clamped, best_r)
        best_f = np.where(better, f_idx, best_f)

    valid_int = best_f >= 0
    f_safe = np.where(valid_int, best_f, 0)
    e1_dr_lut = np.array([t[2] for t in DINF_FACETS_8], dtype=np.int32)
    e1_dc_lut = np.array([t[3] for t in DINF_FACETS_8], dtype=np.int32)
    e2_dr_lut = np.array([t[4] for t in DINF_FACETS_8], dtype=np.int32)
    e2_dc_lut = np.array([t[5] for t in DINF_FACETS_8], dtype=np.int32)

    rr_int = np.broadcast_to(np.arange(1, ny - 1, dtype=np.int32)[:, None], (ny_i, nx_i))
    cc_int = np.broadcast_to(np.arange(1, nx - 1, dtype=np.int32)[None, :], (ny_i, nx_i))
    v1_r = rr_int + e1_dr_lut[f_safe]
    v1_c = cc_int + e1_dc_lut[f_safe]
    v2_r = rr_int + e2_dr_lut[f_safe]
    v2_c = cc_int + e2_dc_lut[f_safe]

    a2 = np.clip(best_r / pi_over_4, 0.0, 1.0)
    a1 = 1.0 - a2
    a1 = np.where((~valid_int) | (a1 <= 1.0e-12) | (zf[v1_r, v1_c] >= z0), 0.0, a1)
    a2 = np.where((~valid_int) | (a2 <= 1.0e-12) | (zf[v2_r, v2_c] >= z0), 0.0, a2)
    wsum = a1 + a2
    has_out = wsum > 0.0
    wsum_safe = np.where(has_out, wsum, 1.0)
    a1 = np.where(has_out, a1 / wsum_safe, 0.0)
    a2 = np.where(has_out, a2 / wsum_safe, 0.0)

    recv1 = np.full((ny, nx), -1, dtype=np.int32)
    recv2 = np.full((ny, nx), -1, dtype=np.int32)
    alpha1 = np.zeros((ny, nx), dtype=np.float64)
    alpha2 = np.zeros((ny, nx), dtype=np.float64)
    recv1[1:-1, 1:-1] = np.where(a1 > 0.0, v1_r * nx + v1_c, -1)
    recv2[1:-1, 1:-1] = np.where(a2 > 0.0, v2_r * nx + v2_c, -1)
    alpha1[1:-1, 1:-1] = a1
    alpha2[1:-1, 1:-1] = a2

    rows = np.repeat(np.arange(ny, dtype=np.int32), nx)
    cols = np.tile(np.arange(nx, dtype=np.int32), ny)
    order = np.lexsort((-cols, -rows, -zf.ravel())).tolist()

    r1_l = recv1.ravel().tolist()
    r2_l = recv2.ravel().tolist()
    a1_l = alpha1.ravel().tolist()
    a2_l = alpha2.ravel().tolist()

    perim, edge_ring1 = _build_edge_masks(ny, nx)
    er1_flat = edge_ring1.ravel().tolist()
    A_list = [dA] * n
    edge_list = list(er1_flat)
    for u in order:
        w1 = a1_l[u]
        if w1 > 0.0:
            v1 = r1_l[u]
            A_list[v1] += w1 * A_list[u]
            if edge_list[u]:
                edge_list[v1] = True
        w2 = a2_l[u]
        if w2 > 0.0:
            v2 = r2_l[u]
            A_list[v2] += w2 * A_list[u]
            if edge_list[u]:
                edge_list[v2] = True

    A_arr = np.asarray(A_list, dtype=np.float64).reshape(ny, nx)
    touches_edge = np.asarray(edge_list, dtype=bool).reshape(ny, nx)
    return {
        "recv1": recv1,
        "alpha1": alpha1,
        "recv2": recv2,
        "alpha2": alpha2,
        "A_m2": A_arr,
        "touches_edge_ring1": touches_edge,
        "leftover_pits": int(np.sum(~has_out)),
    }


def _build_d8_donors(recv: np.ndarray) -> List[List[int]]:
    ny, nx = recv.shape
    donors: List[List[int]] = [[] for _ in range(ny * nx)]
    for u, v in enumerate(recv.ravel().tolist()):
        if v >= 0:
            donors[v].append(u)
    return donors


def _delineate_upstream_mask(root_idx: int, donors: Sequence[Sequence[int]], ny: int, nx: int) -> np.ndarray:
    mask = np.zeros(ny * nx, dtype=bool)
    mask[root_idx] = True
    q: deque[int] = deque([root_idx])
    while q:
        u = q.popleft()
        for p in donors[u]:
            if not mask[p]:
                mask[p] = True
                q.append(p)
    return mask.reshape(ny, nx)


def snap_pour_point_d8(
    A_d8_m2: np.ndarray,
    e_outlet: float,
    n_outlet: float,
    e_min: float,
    n_min: float,
    dx: float,
    a_pub_km2: float,
    *,
    search_radius_m: float = 150.0,
) -> Tuple[int, int, float]:
    """Deterministic outlet snapper within bounded search radius (default <= 150 m / 6 px)."""
    ny, nx = A_d8_m2.shape
    rr = np.arange(ny, dtype=np.float64)[:, None]
    cc = np.arange(nx, dtype=np.float64)[None, :]
    ec = e_min + (cc + 0.5) * dx
    nc = n_min + (rr + 0.5) * dx
    dist = np.hypot(ec - e_outlet, nc - n_outlet)

    in_rad = dist <= float(search_radius_m)
    a_km2 = A_d8_m2 / 1.0e6
    rel_err = np.abs(a_km2 - float(a_pub_km2)) / max(float(a_pub_km2), 1.0e-9)

    tight_match = in_rad & (rel_err <= 0.10)
    if np.any(tight_match):
        cand_coords = np.argwhere(tight_match)
        best = min(
            cand_coords,
            key=lambda rc: (
                float(dist[int(rc[0]), int(rc[1])]),
                float(rel_err[int(rc[0]), int(rc[1])]),
                -float(A_d8_m2[int(rc[0]), int(rc[1])]),
                int(rc[0]),
                int(rc[1]),
            ),
        )
    else:
        hi_acc = in_rad & (a_km2 >= 0.50 * float(a_pub_km2))
        if np.any(hi_acc):
            cand_coords = np.argwhere(hi_acc)
            best = min(
                cand_coords,
                key=lambda rc: (
                    float(dist[int(rc[0]), int(rc[1])]),
                    -float(A_d8_m2[int(rc[0]), int(rc[1])]),
                    int(rc[0]),
                    int(rc[1]),
                ),
            )
        elif np.any(in_rad):
            cand_coords = np.argwhere(in_rad)
            best = min(
                cand_coords,
                key=lambda rc: (
                    -float(A_d8_m2[int(rc[0]), int(rc[1])]),
                    float(dist[int(rc[0]), int(rc[1])]),
                    int(rc[0]),
                    int(rc[1]),
                ),
            )
        else:
            flat_max = int(np.argmax(A_d8_m2))
            br, bc = divmod(flat_max, nx)
            return int(br), int(bc), float(dist[br, bc])

    br, bc = int(best[0]), int(best[1])
    return br, bc, float(dist[br, bc])


def delineate_closed_watershed(
    obsH_25m: np.ndarray,
    utm_bounds: Mapping[str, float],
    e_outlet: float,
    n_outlet: float,
    a_pub_km2: float,
    *,
    dx_m: float = TARGET_DX_M,
    search_radius_m: float = GATE_C1_THRESHOLDS["snap_search_radius_m"],
) -> Dict[str, Any]:
    """Run full 4-PF Barnes Priority-Flood + D8 + D-inf watershed delineation and 13/13 Gate C1 audit."""
    z_orig = np.ascontiguousarray(obsH_25m, dtype=np.float64)
    ny, nx = z_orig.shape
    n_nodata = int(np.sum(~np.isfinite(z_orig)))
    if n_nodata > 0:
        raise WatershedClosureError("ROI_CONTAINS_NODATA", f"Found {n_nodata} NoData pixels in ROI")

    pf_results: Dict[str, Dict[str, Any]] = {}
    for vname in PF_VARIANT_NAMES_4:
        zf_v, _ = priority_flood_variant(z_orig, variant=vname)
        d8_v = extract_d8(
            zf_v,
            dx=dx_m,
            reverse_dirs=(vname == "PF_EPS1E5_REV"),
            resolve_flats_bfs=(vname == "PF_EPS0_BFS"),
        )
        pf_results[vname] = {"z_filled": zf_v, "d8": d8_v}

    prim_zf = pf_results["PF_EPS1E5_FWD"]["z_filled"]
    prim_d8 = pf_results["PF_EPS1E5_FWD"]["d8"]
    prim_dinf = extract_dinf(prim_zf, dx=dx_m)

    e_min = float(utm_bounds["E_min"])
    n_min = float(utm_bounds["N_min"])
    r_out, c_out, snap_dist_m = snap_pour_point_d8(
        prim_d8["A_m2"], e_outlet, n_outlet, e_min, n_min, dx_m, a_pub_km2, search_radius_m=search_radius_m
    )

    donors = _build_d8_donors(prim_d8["recv"])
    m_basin = _delineate_upstream_mask(r_out * nx + c_out, donors, ny, nx)
    n_basin = int(np.sum(m_basin))
    a_delin_km2 = float(n_basin) * dx_m * dx_m / 1.0e6
    rel_area_err = abs(a_delin_km2 - float(a_pub_km2)) / max(float(a_pub_km2), 1.0e-9)

    b_rc = np.argwhere(m_basin)
    r_min_b, r_max_b = int(np.min(b_rc[:, 0])), int(np.max(b_rc[:, 0]))
    c_min_b, c_max_b = int(np.min(b_rc[:, 1])), int(np.max(b_rc[:, 1]))
    margins_px = {
        "south": r_min_b,
        "north": (ny - 1) - r_max_b,
        "west": c_min_b,
        "east": (nx - 1) - c_max_b,
    }
    min_margin_px = min(margins_px.values())
    min_collar_m = float(min_margin_px) * dx_m

    outer2 = np.zeros((ny, nx), dtype=bool)
    outer2[:2, :] = True
    outer2[-2:, :] = True
    outer2[:, :2] = True
    outer2[:, -2:] = True
    outer_2px_touches = int(np.sum(m_basin & outer2))

    f_edge_d8 = float(np.sum(m_basin & prim_d8["touches_edge_ring1"])) / float(n_basin)
    f_edge_dinf = float(np.sum(m_basin & prim_dinf["touches_edge_ring1"])) / float(n_basin)

    m_flat = m_basin.ravel()
    recv_f = prim_d8["recv"].ravel()
    outside_ch_d8 = (~m_flat) & (prim_d8["A_m2"].ravel() >= 0.10e6) & (recv_f >= 0)
    l_in_d8 = float(np.sum(prim_d8["L_cell"].ravel()[outside_ch_d8 & m_flat[np.maximum(recv_f, 0)]]))

    r1_f = prim_dinf["recv1"].ravel()
    a1_f = prim_dinf["alpha1"].ravel()
    r2_f = prim_dinf["recv2"].ravel()
    a2_f = prim_dinf["alpha2"].ravel()
    out_ch_dinf = (~m_flat) & (prim_dinf["A_m2"].ravel() >= 0.10e6)
    e1_in = out_ch_dinf & (a1_f > 0.0) & (r1_f >= 0) & m_flat[np.maximum(r1_f, 0)]
    e2_in = out_ch_dinf & (a2_f > 0.0) & (r2_f >= 0) & m_flat[np.maximum(r2_f, 0)]
    l_in_dinf = float(np.sum(a1_f[e1_in]) * dx_m + np.sum(a2_f[e2_in]) * SQRT2 * dx_m)
    l_inward_m = max(l_in_d8, l_in_dinf)

    b_idx = np.flatnonzero(m_flat)
    b_rcv = recv_f[b_idx]
    n_outlets_d8 = int(np.sum((b_rcv < 0) | (~m_flat[np.maximum(b_rcv, 0)])))

    pit_depth = np.maximum(0.0, prim_zf - z_orig)[m_basin]
    f_pit = float(np.sum(pit_depth > 0.05)) / float(n_basin)
    d_pit_p99 = float(np.percentile(pit_depth, 99.0))

    pf_closed_all = True
    ch05_masks: List[np.ndarray] = []
    for vname in PF_VARIANT_NAMES_4:
        d8_v = pf_results[vname]["d8"]
        rv_out, cv_out, _ = snap_pour_point_d8(
            d8_v["A_m2"], e_outlet, n_outlet, e_min, n_min, dx_m, a_pub_km2, search_radius_m=search_radius_m
        )
        donors_v = _build_d8_donors(d8_v["recv"])
        mb_v = _delineate_upstream_mask(rv_out * nx + cv_out, donors_v, ny, nx)
        mb_v_flat = mb_v.ravel()
        bv_idx = np.flatnonzero(mb_v_flat)
        bv_rcv = d8_v["recv"].ravel()[bv_idx]
        nv_out = int(np.sum((bv_rcv < 0) | (~mb_v_flat[np.maximum(bv_rcv, 0)])))
        edge_v = int(np.sum(mb_v & d8_v["touches_edge_ring1"]))
        if nv_out != 1 or edge_v != 0:
            pf_closed_all = False
        ch05_masks.append(m_basin & (d8_v["A_m2"] >= 0.05e6))

    unanimous_4pf = 1 if pf_closed_all else 0
    ious: List[float] = []
    for i in range(len(ch05_masks)):
        for j in range(i + 1, len(ch05_masks)):
            inter = int(np.sum(ch05_masks[i] & ch05_masks[j]))
            union = int(np.sum(ch05_masks[i] | ch05_masks[j]))
            ious.append(float(inter) / float(union) if union > 0 else 0.0)
    min_iou_4pf = float(min(ious)) if ious else 0.0

    t = GATE_C1_THRESHOLDS
    gate_c1_checks = {
        "n_nodata_roi_eq_0": n_nodata <= int(t["max_n_nodata_roi"]),
        "outer_2px_border_zero_touch": outer_2px_touches == 0,
        "min_exterior_collar_ge_500m": min_collar_m >= float(t["min_exterior_collar_margin_m"]),
        "f_edge_d8_eq_0": f_edge_d8 <= float(t["max_f_edge_area_d8"]),
        "f_edge_dinf_eq_0": f_edge_dinf <= float(t["max_f_edge_area_dinf"]),
        "L_inward_entry_eq_0": l_inward_m <= float(t["max_L_inward_entry_m"]),
        "n_basin_outlets_d8_eq_1": n_outlets_d8 == int(t["required_n_basin_outlets_d8"]),
        "outlet_snap_dist_le_75m": snap_dist_m <= float(t["strict_outlet_snap_dist_m"]),
        "rel_area_err_le_0p05": rel_area_err <= float(t["strict_rel_area_err_vs_pub"]),
        "f_pit_area_le_0p05": f_pit <= float(t["max_f_pit_area_basin"]),
        "d_pit_p99_le_5m": d_pit_p99 <= float(t["max_d_pit_p99_basin_m"]),
        "unanimous_4PF_eq_1": unanimous_4pf == int(t["required_unanimous_4PF_flag"]),
        "min_basin_chan05_IoU_ge_0p90": min_iou_4pf >= float(t["min_basin_chan05_IoU_4PF"]),
    }

    tight_edges = [edge for edge, px in margins_px.items() if px * dx_m < float(t["min_exterior_collar_margin_m"])]
    failed_c1_keys = [k for k, ok in gate_c1_checks.items() if not ok]

    return {
        "M_BASIN": m_basin,
        "outlet_rc": (int(r_out), int(c_out)),
        "z_outlet_m": float(z_orig[r_out, c_out]),
        "A_d8_m2": prim_d8["A_m2"],
        "A_d8_km2": prim_d8["A_m2"] / 1.0e6,
        "OBS_DD_CH": m_basin & (prim_d8["A_m2"] >= 0.10e6),
        "OBS_MAIN_CH": m_basin & (prim_d8["A_m2"] >= 0.25e6),
        "d8": prim_d8,
        "dinf": prim_dinf,
        "z_filled": prim_zf,
        "donors": donors,
        "metrics": {
            "n_basin_cells": n_basin,
            "area_delin_km2": a_delin_km2,
            "area_pub_km2": float(a_pub_km2),
            "rel_area_err_vs_pub": rel_area_err,
            "outlet_snap_dist_m": float(snap_dist_m),
            "min_exterior_collar_margin_m": min_collar_m,
            "edge_margins_px": margins_px,
            "tight_edges": tight_edges,
            "outer_2px_border_touches": outer_2px_touches,
            "f_edge_area_into_watershed_d8": f_edge_d8,
            "f_edge_area_into_watershed_dinf": f_edge_dinf,
            "L_inward_entry_m": l_inward_m,
            "n_basin_outlets_d8": n_outlets_d8,
            "f_pit_area_basin": f_pit,
            "d_pit_p99_basin_m": d_pit_p99,
            "unanimous_4PF_closure_flag": unanimous_4pf,
            "min_basin_chan05_IoU_4PF": min_iou_4pf,
            "n_nodata_roi": n_nodata,
        },
        "gate_c1_checks": gate_c1_checks,
        "gate_c1_failed_checks": failed_c1_keys,
        "gate_c1_all_passed": len(failed_c1_keys) == 0,
        "hard_intake_closure_passed": (
            (n_nodata == 0)
            and (outer_2px_touches == 0)
            and (n_outlets_d8 == 1)
            and (f_edge_d8 == 0.0)
            and (rel_area_err <= float(t["max_rel_area_err_coarse"]))
        ),
    }


def extract_m_sub_match(
    obsH_25m: np.ndarray,
    m_basin: np.ndarray,
    d8: Mapping[str, Any],
    *,
    dx_m: float = TARGET_DX_M,
    min_area_km2: float = M_SUB_MATCH_SPEC["min_area_km2"],
    max_area_km2: float = M_SUB_MATCH_SPEC["max_area_km2"],
    target_area_km2: float = M_SUB_MATCH_SPEC["target_area_km2"],
    max_subcatchments: int = M_SUB_MATCH_SPEC["max_subcatchments"],
    donors: Optional[Sequence[Sequence[int]]] = None,
) -> Dict[str, Any]:
    """Deterministic scale-matched M_SUB_MATCH extraction (CP117-A R2 §4.3 + Review Note N4)."""
    z = np.ascontiguousarray(obsH_25m, dtype=np.float64)
    mb = np.asarray(m_basin, dtype=bool)
    ny, nx = z.shape
    n = ny * nx
    recv = d8["recv"]
    recv_l = recv.ravel().tolist()
    topo_order = d8["topo_order"]
    if donors is None:
        donors = _build_d8_donors(recv)

    mb_l = mb.ravel().tolist()
    z_l = z.ravel().tolist()
    cnt_up = [1 if flg else 0 for flg in mb_l]
    zsum_up = [z_l[i] if mb_l[i] else 0.0 for i in range(n)]
    for u in topo_order:
        if not mb_l[u]:
            continue
        v = recv_l[u]
        if v >= 0 and mb_l[v]:
            cnt_up[v] += cnt_up[u]
            zsum_up[v] += zsum_up[u]

    cell_area_km2 = (dx_m * dx_m) / 1.0e6
    candidates: List[Tuple[float, float, int, float, float]] = []
    for idx in np.flatnonzero(mb.ravel()).tolist():
        c = cnt_up[idx]
        if c <= 0:
            continue
        a_km2 = float(c) * cell_area_km2
        if float(min_area_km2) <= a_km2 <= float(max_area_km2):
            mean_z = zsum_up[idx] / float(c)
            candidates.append((abs(a_km2 - float(target_area_km2)), -mean_z, int(idx), a_km2, mean_z))

    candidates.sort(key=lambda t: (t[0], t[1], t[2]))

    selected_masks: List[np.ndarray] = []
    selected_meta: List[Dict[str, Any]] = []
    union_mask = np.zeros((ny, nx), dtype=bool)
    labels = np.zeros((ny, nx), dtype=np.int8)
    fallback_used = False
    fallback_reason: Optional[str] = None

    for _, _, idx, a_km2, mean_z in candidates:
        if len(selected_masks) >= int(max_subcatchments):
            break
        sub_m = _delineate_upstream_mask(idx, donors, ny, nx) & mb
        if bool(np.any(sub_m & union_mask)):
            continue
        sub_id = len(selected_masks) + 1
        selected_masks.append(sub_m)
        union_mask |= sub_m
        labels[sub_m] = sub_id
        r, c = divmod(idx, nx)
        zv = z[sub_m]
        selected_meta.append(
            {
                "sub_id": sub_id,
                "outlet_rc": [int(r), int(c)],
                "outlet_flat_idx": int(idx),
                "n_cells": int(np.sum(sub_m)),
                "area_km2": float(a_km2),
                "mean_z_m": float(mean_z),
                "relief_m": float(np.max(zv) - np.min(zv)),
                "z_min_m": float(np.min(zv)),
                "z_max_m": float(np.max(zv)),
            }
        )

    if not selected_masks:
        fallback_used = True
        basin_area_km2 = float(np.sum(mb)) * cell_area_km2
        fb_min = float(M_SUB_MATCH_SPEC["fallback_min_area_km2"])
        fb_max = float(M_SUB_MATCH_SPEC["fallback_max_area_km2"])
        fb_cands: List[Tuple[float, float, int, float, float]] = []
        for idx in np.flatnonzero(mb.ravel()).tolist():
            c = cnt_up[idx]
            a_km2 = float(c) * cell_area_km2
            if fb_min <= a_km2 <= fb_max:
                mean_z = zsum_up[idx] / float(c)
                fb_cands.append((-a_km2, -mean_z, int(idx), a_km2, mean_z))
        if fb_cands:
            fb_cands.sort(key=lambda t: (t[0], t[1], t[2]))
            _, _, idx, a_km2, mean_z = fb_cands[0]
            sub_m = _delineate_upstream_mask(idx, donors, ny, nx) & mb
            fallback_reason = "SUB_MATCH_FALLBACK_LARGEST_2_TO_10_KM2"
            r, c = divmod(idx, nx)
        elif basin_area_km2 <= fb_max:
            max_idx = max(np.flatnonzero(mb.ravel()).tolist(), key=lambda i: (cnt_up[i], -i))
            sub_m = mb.copy()
            idx = int(max_idx)
            a_km2 = basin_area_km2
            mean_z = float(np.mean(z[sub_m]))
            fallback_reason = "SUB_MATCH_FALLBACK_FULL_BASIN_LE_10_KM2"
            r, c = divmod(idx, nx)
        else:
            any_cands = [
                (-float(cnt_up[i]) * cell_area_km2, -zsum_up[i] / float(cnt_up[i]), int(i))
                for i in np.flatnonzero(mb.ravel()).tolist()
                if 0 < float(cnt_up[i]) * cell_area_km2 <= fb_max
            ]
            any_cands.sort()
            _, _, idx = any_cands[0]
            sub_m = _delineate_upstream_mask(idx, donors, ny, nx) & mb
            a_km2 = float(np.sum(sub_m)) * cell_area_km2
            mean_z = float(np.mean(z[sub_m]))
            fallback_reason = "SUB_MATCH_FALLBACK_LARGEST_BELOW_10_KM2"
            r, c = divmod(idx, nx)

        selected_masks.append(sub_m)
        union_mask |= sub_m
        labels[sub_m] = 1
        zv = z[sub_m]
        selected_meta.append(
            {
                "sub_id": 1,
                "outlet_rc": [int(r), int(c)],
                "outlet_flat_idx": int(idx),
                "n_cells": int(np.sum(sub_m)),
                "area_km2": float(a_km2),
                "mean_z_m": float(mean_z),
                "relief_m": float(np.max(zv) - np.min(zv)),
                "z_min_m": float(np.min(zv)),
                "z_max_m": float(np.max(zv)),
            }
        )

    outlets_rc = np.asarray([m["outlet_rc"] for m in selected_meta], dtype=np.int64)
    return {
        "n_subcatchments": len(selected_masks),
        "sub_match_fallback": bool(fallback_used),
        "sub_match_tag": fallback_reason if fallback_used else "SUB_MATCH_PRIMARY_3_TO_10_KM2",
        "masks": selected_masks,
        "union_mask": union_mask,
        "labels": labels,
        "outlets_rc": outlets_rc,
        "subcatchments": selected_meta,
    }


def build_ic400_and_ic_bc(
    obsH_25m: np.ndarray,
    *,
    dx_m: float = TARGET_DX_M,
    sigma_m: float = IC400_SIGMA_M,
    band_width_cells: int = IC_BC_BAND_WIDTH_CELLS,
) -> Dict[str, Any]:
    """Build exact CP108/CP109 IC400 Gaussian initial condition and 200 m edge-blend IC_BC."""
    obs = np.ascontiguousarray(obsH_25m, dtype=np.float64)
    ny, nx = obs.shape
    sigma_cells = float(sigma_m) / float(dx_m)
    ic400 = np.ascontiguousarray(
        ndimage.gaussian_filter(obs, sigma=sigma_cells, mode="reflect", truncate=4.0),
        dtype=np.float64,
    )
    r = np.arange(ny, dtype=np.int64)[:, None]
    c = np.arange(nx, dtype=np.int64)[None, :]
    d_edge = np.minimum(np.minimum(r, ny - 1 - r), np.minimum(c, nx - 1 - c))
    w_cells = int(band_width_cells)
    band = d_edge < w_cells
    w = 1.0 - d_edge.astype(np.float64) / float(w_cells)
    ic_bc = ic400.copy()
    ic_bc[band] = w[band] * obs[band] + (1.0 - w[band]) * ic400[band]
    return {
        "IC400": ic400,
        "IC_BC": np.ascontiguousarray(ic_bc, dtype=np.float64),
        "M_BAND": band,
        "sigma_m": float(sigma_m),
        "sigma_cells": float(sigma_cells),
        "band_width_cells": w_cells,
    }


def _morphometrics_for_mask(
    obsH_25m: np.ndarray,
    d8: Mapping[str, Any],
    mask: np.ndarray,
    dx_m: float,
    ic400: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    z = np.asarray(obsH_25m, dtype=np.float64)
    m = np.asarray(mask, dtype=bool)
    n_cells = int(np.sum(m))
    if n_cells == 0:
        return {"n_cells": 0, "area_km2": 0.0}

    gy, gx = np.gradient(z, dx_m)
    cgrad = np.hypot(gx, gy)
    zv = z[m]
    z_min = float(np.min(zv))
    z_max = float(np.max(zv))
    relief = z_max - z_min
    p95_p05 = float(np.percentile(zv, 95.0) - np.percentile(zv, 5.0))
    hi = float(np.mean((zv - z_min) / relief)) if relief > 1.0e-12 else 0.0

    slp = cgrad[m]
    s50 = float(np.median(slp))
    s90 = float(np.percentile(slp, 90.0))
    s_iqr = float(np.percentile(slp, 75.0) - np.percentile(slp, 25.0))

    area_km2 = float(n_cells) * dx_m * dx_m / 1.0e6
    A_m2 = d8["A_m2"]
    L_m = d8["L_cell"]
    S_d8 = d8["S_d8"]

    ch010 = m & (A_m2 >= 0.10e6)
    dd = float(np.sum(L_m[ch010]) / 1000.0) / area_km2 if area_km2 > 0.0 else 0.0
    lv_m = float(2.0 * np.median(ndimage.distance_transform_edt(~ch010)[m]) * dx_m) if np.any(ch010) else None

    sel_k = ch010 & (S_d8 > 1.0e-4)
    ksn_045 = float(np.median(S_d8[sel_k] * (A_m2[sel_k] ** 0.45))) if np.any(sel_k) else None
    ksn_050 = float(np.median(S_d8[sel_k] * np.sqrt(A_m2[sel_k]))) if np.any(sel_k) else None

    sel_t = m & (A_m2 >= 0.25e6) & (S_d8 > 1.0e-4)
    theta = None
    if int(np.sum(sel_t)) >= 5:
        xt = np.log10(A_m2[sel_t])
        yt = np.log10(S_d8[sel_t])
        if float(np.std(xt)) > 1.0e-12:
            slope_t, _ = np.polyfit(xt, yt, 1)
            theta = float(-slope_t)

    out: Dict[str, Any] = {
        "n_cells": n_cells,
        "area_km2": area_km2,
        "z_min_m": z_min,
        "z_max_m": z_max,
        "R_basin_m": relief,
        "p95_minus_p05_m": p95_p05,
        "hypsometric_integral": hi,
        "slope_q50": s50,
        "slope_q90": s90,
        "slope_IQR": s_iqr,
        "Dd_km_per_km2": dd,
        "L_v_m": lv_m,
        "k_sn_045_m": ksn_045,
        "k_sn_050_m": ksn_050,
        "theta": theta,
    }

    if ic400 is not None:
        ic_v = np.asarray(ic400, dtype=np.float64)[m]
        diff = ic_v - zv
        rmse_b0 = float(np.sqrt(np.mean(diff * diff)))
        var_z = float(np.var(zv))
        r2_b0 = float(1.0 - float(np.mean(diff * diff)) / var_z) if var_z > 1.0e-12 else 0.0
        out["RMSE_B0_m"] = rmse_b0
        out["rel_RMSE_B0_pct"] = (100.0 * rmse_b0 / relief) if relief > 1.0e-12 else 0.0
        out["R2_B0"] = r2_b0
        out["sigma_IC_over_Lv"] = (IC400_SIGMA_M / lv_m) if (lv_m is not None and lv_m > 1.0e-9) else None

    return out


def compute_morphometric_summary(
    obsH_25m: np.ndarray,
    d8: Mapping[str, Any],
    m_basin: np.ndarray,
    sub_match_res: Mapping[str, Any],
    ic400: np.ndarray,
    *,
    dx_m: float = TARGET_DX_M,
) -> Dict[str, Any]:
    """Compute complete M_BASIN + per-subcatchment & equal-weight mean M_SUB_MATCH morphometry."""
    basin_m = _morphometrics_for_mask(obsH_25m, d8, m_basin, dx_m, ic400=ic400)
    per_sub: List[Dict[str, Any]] = []
    for sub_meta, sub_mask in zip(sub_match_res["subcatchments"], sub_match_res["masks"]):
        sm = _morphometrics_for_mask(obsH_25m, d8, sub_mask, dx_m, ic400=ic400)
        sm["sub_id"] = int(sub_meta["sub_id"])
        sm["outlet_rc"] = list(sub_meta["outlet_rc"])
        per_sub.append(sm)

    agg_keys = (
        "area_km2", "R_basin_m", "p95_minus_p05_m", "hypsometric_integral",
        "slope_q50", "slope_q90", "slope_IQR", "Dd_km_per_km2", "L_v_m",
        "k_sn_045_m", "k_sn_050_m", "theta", "RMSE_B0_m", "rel_RMSE_B0_pct",
    )
    sub_mean: Dict[str, Optional[float]] = {}
    for k in agg_keys:
        vals = [float(s[k]) for s in per_sub if s.get(k) is not None and math.isfinite(float(s[k]))]
        sub_mean[k] = float(np.mean(vals)) if vals else None

    return {
        "M_BASIN": basin_m,
        "M_SUB_MATCH_n": len(per_sub),
        "M_SUB_MATCH_tag": str(sub_match_res["sub_match_tag"]),
        "M_SUB_MATCH_fallback": bool(sub_match_res["sub_match_fallback"]),
        "M_SUB_MATCH_equal_weight_mean": sub_mean,
        "M_SUB_MATCH_per_subcatchment": per_sub,
    }
