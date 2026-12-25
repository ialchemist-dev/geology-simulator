# `CP117-B R12` (`BENCH-9SITE-V1`) — Bounded Public DEM Intake & Freeze Package Readiness Specification (Revision 12 — Closing `R11-H1` & `R11-N1`)

> **STAGE, SCOPE & OFFLINE READINESS BANNER (`OFFLINE_READINESS_ONLY`):**
> `CP117-B R12 / BENCH-9SITE-V1 BOUNDED PUBLIC DEM INTAKE & FREEZE PACKAGE (MINIMAL 1-LINE MRO FIX SIBLING OF R11) — 100% OFFLINE BUILD & VERIFICATION ONLY: ZERO LIVE NETWORK CALLS, ZERO FEDERAL DOWNLOADS, ZERO Gate-9S-T0 OR Gate-9S-T1 LIVE EXECUTIONS, ZERO C++ EDITS/BUILDS, ZERO .DYLIB LOADS, ZERO MODIFICATIONS TO R1–R11 (v10_7_cp117b_9site_dem_intake/..v10_7_cp117b_r11_9site_dem_intake/ INCL. R11 REVIEW a2ad8caa...) OR ANY UPSTREAM IMMUTABLE ANCHOR (CP117A_R2 3cd9a463..., CP117A_R2 REVIEW 73eda994..., att105d2 955ff7d6..., att105d2 RECEIPT 97b1fbca..., att105d_r3 5cbb95b2..., CP108–CP116, E0_LOCKED) — KEEPS BOTH RUNNERS (run_cp117b_gate_t0_metadata.py 968063f8... AND run_cp117b_gate_t1_dem_freeze.py 817b7218...) 100% BYTE-IDENTICAL (cmp -s) TO CLEARED R10/R11 AND CLOSES THE SOLE R11 BLOCKER R11-H1 (ConnectTimeout MRO RETRY PRESERVATION) PLUS R11-N1 (FULL-GRAPH SSLError & .reason SCAN) — ZERO EXTERNAL GIS DEPENDENCIES — ZERO PUBLIC-EXPORT HYGIENE HITS — REQUIRES FRESH INDEPENDENT NON-AUTHOR R12 READINESS CLEARANCE BEFORE LIVE WAVE 1A & 1B EXECUTION.`

- **Package Directory (Repo-Relative):** `inverse-pilot/terrain-fit-overnight/phase3_local_detail/v10_7_cp117b_r12_9site_dem_intake/`
- **Byte-Identical Runners vs Cleared R10/R11 (`2/2` Runners 0-Byte Diff):**
  - `run_cp117b_gate_t0_metadata.py`: **100% byte-identical** to cleared R6–R11 (`89,378 B`, SHA-256 `968063f81b4a97debdfc77c4aa4ee6f1f7b6c8b5f544249641856fb0cd2d573b`)
  - `run_cp117b_gate_t1_dem_freeze.py`: **100% byte-identical** to cleared R9–R11 (`53,675 B`, SHA-256 `817b721848bda132198097582e4628fbe4f73610729a594e8ea8b71a15b2ef49`)
- **Neutral Public Scope ID:** `BENCH-9SITE-V1` (`CP117-B-R12`)
- **Zero-Install Verified Runtime Stack:** Python 3 standard library + `numpy`, `scipy.ndimage`, `PIL`, `matplotlib`, `requests` ONLY (always run with `PYTHONDONTWRITEBYTECODE=1 python3 -B`).

---

## 1. Traceable Closure Matrix for `R11-H1` & `R11-N1` (Audit `a2ad8caa…`)

| Item | R11 Audit Finding (`a2ad8caa…`) | Exact `CP117-B R12` Closure (`cp117b_gis_core.py`) | Offline Proof (`T11`) |
|---|---|---|---|
| **`R11-H1`** | `requests.exceptions.ConnectTimeout` inherits from `(ConnectionError, Timeout)`, so `isinstance(exc, ConnectionError) and not _is_stale_socket_disconnect(exc)` accidentally re-raised `ConnectTimeout` without retry. | Updated `BoundedFederalHttpClient.request()` to `if isinstance(exc, requests.exceptions.ConnectionError) and not isinstance(exc, requests.exceptions.Timeout) and not _is_stale_socket_disconnect(exc): raise`, restoring bounded retry on `ConnectTimeout` while keeping DNS/SSL/generic `ConnectionError` strictly non-retryable. | **`T11`**: proves `ConnectTimeout -> 200` retries & recovers cleanly (`2` logged calls, `get_count == 2`). |
| **`R11-N1`** | `_is_stale_socket_disconnect(exc)` returned `True` on the first disconnect node before scanning remaining graph nodes for `SSLError`, and did not follow `getattr(cur, "reason", None)` on `MaxRetryError`. | Scanned the **entire** exception graph (`__cause__`, `__context__`, `.reason`, `.args`), returning `False` immediately if ANY node is `requests.exceptions.SSLError` or `ssl.SSLError`, and returning `found_disconnect` only after full scan. | **`T11`**: proves mixed `(RemoteDisconnected, MaxRetry(reason=SSLError))` never retries (`1` call); also proves `extra_headers={"connection": "keep-alive"}` still sends `"Connection": "close"` and mid-stream `RemoteDisconnected` resets `dest_file` & charges partial wire bytes. |

---

## 2. Cryptographic R12 Source Manifest & Pinned Immutable Anchors (`16/16` Exact)

All paths resolve dynamically from `Path(__file__).resolve()` (zero hardcoded user paths).

| File (Inside `v10_7_cp117b_r12_9site_dem_intake/`) | Role | Bytes | SHA-256 |
|---|---|---:|---|
| `run_cp117b_gate_t0_metadata.py` | **100% BYTE-IDENTICAL TO CLEARED R6–R11 (`cmp -s` OK)** | `89,378` | `968063f81b4a97debdfc77c4aa4ee6f1f7b6c8b5f544249641856fb0cd2d573b` |
| `run_cp117b_gate_t1_dem_freeze.py` | **100% BYTE-IDENTICAL TO CLEARED R9–R11 (`cmp -s` OK)** | `53,675` | `817b721848bda132198097582e4628fbe4f73610729a594e8ea8b71a15b2ef49` |
| `cp117b_gis_core.py` | Closes `R11-H1` (`not isinstance(exc, requests.exceptions.Timeout)`) & `R11-N1` (full-graph `SSLError` + `.reason` scan); all geodesy, TIFF/COG, Path A/B, 4-PF hydrology, `M_SUB_MATCH`, `IC400`/`IC_BC`, and URL/budget guards unchanged | `124,901` | `b57ace142527d7122b5d1165ec3b40503f8d531e6d463f603de18f7a988038f7` |
| `cp117b_site_roster_config.py` | 16th anchor `CP117B_R11_REVIEW` (`a2ad8caa…`) + `CP117-B-R12`; all `9` sites, `8` backups, caps, and `126/126` priors unchanged | `44,005` | `e4a934f652f613205e1eceab0763e5cfb652c64889676f7ff73811ea284fa2f7` |
| `test_cp117b_offline_readiness.py` | 100% offline verification suite (`T1–T12`, `16/16` anchors, adding `ConnectTimeout -> 200`, `connection: keep-alive` strip, mid-stream `RemoteDisconnected` `dest_file` reset + wire bytes, and mixed `SSLError`+`RemoteDisconnected` non-retry) | `156,461` | `9f80aa6400c5e7c0e6425eab236a4bab5991b06750606de14ab252d8304a86fd` |

### Verified Immutable Upstream & R1–R11 Review Anchors (`16/16` Exact)

| Anchor ID | Phase-3 Relative Path | Bytes | Verified SHA-256 |
|---|---|---:|---|
| `CP117A_R2_DESIGN` | `v10_7_cp117a_9site_benchmark_design/CP117A_R2_9SITE_BENCHMARK_PREREGISTRATION_DESIGN.md` | `72,961` | `3cd9a46308667fcd944682b077a66ca7e152c2182079a453d068f1dd519df5ba` |
| `CP117A_R2_REVIEW` | `v10_7_cp117a_9site_benchmark_design/CP117A_R2_INDEPENDENT_9SITE_DESIGN_REVIEW.md` | `27,947` | `73eda9941730584c97245ab9dbedaa4cc2811be33894857d820fe9e8cd0027a0` |
| `S1_ATT105D2_NPZ` | `v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_obsH_25m_frozen.npz` | `1,196,841` | `955ff7d67ad5b6aeb0248ddb17b3e2b520f58060dc0bfe2260493a2899ca697f` |
| `S1_ATT105D2_RECEIPT` | `v9_5_att105d2_elder_creek_intake_execution/results/att105d2_elder_creek_post_intake_receipt.json` | `30,056` | `97b1fbca36447111aafe3075875ef2ccb8e996dfb0ec3d6ee9a326e527daf601` |
| `ATT105D_R3_REFERENCE` | `v9_5_att105d1_r3_elder_creek_intake_readiness_runner/run_att105d_r3_elder_creek_intake.py` | `276,416` | `5cbb95b2a6f83bb16e6a5b1ed342d61da005aae7af649eaf1518606d68067f8c` |
| `CP117B_R1_REVIEW` | `v10_7_cp117b_9site_dem_intake/CP117B_INDEPENDENT_READINESS_REVIEW.md` | `29,847` | `cd6a9595eec39daf1543110fdb9193d398f29acfcf4f5a47a2d7f402d028ab17` |
| `CP117B_R2_REVIEW` | `v10_7_cp117b_r2_9site_dem_intake/CP117B_R2_INDEPENDENT_READINESS_REVIEW.md` | `26,059` | `1f825768fd62575d8cecfd50f44dc022969a65035d45cf7338b107dcf2d008de` |
| `CP117B_R3_REVIEW` | `v10_7_cp117b_r3_9site_dem_intake/CP117B_R3_INDEPENDENT_READINESS_REVIEW.md` | `26,518` | `56d4620b8e69ecef9d5bae95c964c9679a36b34a35349cad4d7beb1b3c10edd4` |
| `CP117B_R4_REVIEW` | `v10_7_cp117b_r4_9site_dem_intake/CP117B_R4_INDEPENDENT_READINESS_REVIEW.md` | `20,316` | `f1b9aa5c770948ccc25576e749cb31731f78444bc4bf25aac52d044da8a17a57` |
| `CP117B_R5_REVIEW` | `v10_7_cp117b_r5_9site_dem_intake/CP117B_R5_INDEPENDENT_READINESS_REVIEW.md` | `20,736` | `dd9549fe686eea88b62a7c1a0471e7ba9324c9b178ab4860b55df4d8b059f758` |
| `CP117B_R6_REVIEW` | `v10_7_cp117b_r6_9site_dem_intake/CP117B_R6_INDEPENDENT_READINESS_REVIEW.md` | `17,266` | `ebcd346881c740704973c41b30f2eba8a621f8a85660cf079b6efff3f6b376fb` |
| `CP117B_R7_REVIEW` | `v10_7_cp117b_r7_9site_dem_intake/CP117B_R7_INDEPENDENT_READINESS_REVIEW.md` | `13,601` | `de6d34208fadeaa59f1636ad4ba8d1db9cc14d1d77daf85a67906fea63fe0ff9` |
| `CP117B_R8_REVIEW` | `v10_7_cp117b_r8_9site_dem_intake/CP117B_R8_INDEPENDENT_READINESS_REVIEW.md` | `17,799` | `21b3cde12904eba0c9acacd4535449439c672fb26fe0ee9cab507b099092592c` |
| `CP117B_R9_REVIEW` | `v10_7_cp117b_r9_9site_dem_intake/CP117B_R9_INDEPENDENT_READINESS_REVIEW.md` | `13,423` | `e5e5622418990b8b69777f896a2d409adb01d650757a374941b5c97025978fcf` |
| `CP117B_R10_REVIEW` | `v10_7_cp117b_r10_9site_dem_intake/CP117B_R10_INDEPENDENT_READINESS_REVIEW.md` | `11,451` | `4920568bd44faaa34e6b5ed3f6590197a42fe92481757664dd79539bed4a6c6e` |
| `CP117B_R11_REVIEW` | `v10_7_cp117b_r11_9site_dem_intake/CP117B_R11_INDEPENDENT_READINESS_REVIEW.md` | `15,788` | `a2ad8caa9102c982b59ea81d9d6c028a575fff9b68312af9c5dbd63c5d60145c` |

---

## 3. Offline Verification Summary (`12/12` Test Suites Passed, `0` Live Network Calls)

- **`T1`–`T12`:** `16/16` anchors exact; `126/126` Table 3.3B cells exact; `T11` proves `ConnectTimeout -> 200` retry, `extra_headers={"connection": "keep-alive"}` override stripping, mid-stream `RemoteDisconnected` `dest_file` reset + partial wire-byte charging, and mixed `SSLError` + `RemoteDisconnected` full-graph rejection; `T7` scanned all `6/6` R12 files & `5/5` ASTs (`0` forbidden imports, `0` hygiene hits, `0` `__pycache__`/`.pyc`).

---

## 4. Exact Gated Live Execution Commands (DO NOT RUN UNTIL FRESH INDEPENDENT R12 CLEARANCE)

Execute sequentially from `v10_7_cp117b_r12_9site_dem_intake/` ONLY after fresh independent non-author R12 readiness approval:

```bash
# 0. Offline readiness & dry-run checks (0 network calls, 0 writes)
PYTHONDONTWRITEBYTECODE=1 python3 -B test_cp117b_offline_readiness.py
PYTHONDONTWRITEBYTECODE=1 python3 -B run_cp117b_gate_t0_metadata.py
PYTHONDONTWRITEBYTECODE=1 python3 -B run_cp117b_gate_t1_dem_freeze.py

# 1. Wave 1A — Gate-9S-T0 Metadata Screening (9/9 verified incl. USGS 07362579)
PYTHONDONTWRITEBYTECODE=1 python3 -B run_cp117b_gate_t0_metadata.py \
  --execute-live-gate-t0 \
  --output-dir ./results_t0

# 2. Wave 1B — Gate-9S-T1 Bounded Public DEM Freeze (9/9 FULL 13/13 Gate C1!)
PYTHONDONTWRITEBYTECODE=1 python3 -B run_cp117b_gate_t1_dem_freeze.py \
  --execute-live-gate-t1 \
  --t0-roster ./results_t0/t0_verified_9site_roster.json \
  --output-dir ./results_t1
```
