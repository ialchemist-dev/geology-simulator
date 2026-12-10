# Integrated 3D Geological Simulator API & Client Contract (`model.cjs`, `server.cjs`)

## Scope & Honest Framing
- **Model class**: Synthetic benchmarked 3D kinematic forward geological model (native Node v22 CommonJS, zero external dependencies, localhost-only).
- **Not claimed**: No geomechanical stress/strain solver, no field calibration, no Landlab SPACE equivalence, no production claims.
- **SI Units & Axes**: Length in meters (`m`), area in `m^2`, volume in `m^3`, time in years (`yr`), right-handed `(x, y, z)` with `z` **positive upwards**.
- **Public attribution references only** (never installed or depended on):
  - Natali et al. (2014): https://vis.uib.no/publications/Natali14Rapid/
- Kinematic normal-fault geometry background, A method for automatically determining normal fault geometry at depth: https://agupubs.onlinelibrary.wiley.com/doi/10.1029/91JB02565
- Shobe, Tucker & Barnhart (2017), The SPACE 1.0 model (reference only; not implemented as SPACE here): https://gmd.copernicus.org/articles/10/4577/2017/
  - `morluto/rea` (evidence/comparison reference only): https://github.com/morluto/rea

---

## Programmatic Solver Interface (`model.cjs`)

```js
const model = require('./model.cjs');
const solution = model.solve(projectJson);
const payload = model.serializeSolution(solution, { encoding: 'base64' });
```

### Exports
- `solve(input)` — Re-evaluates `input` from scratch (never mutates `input`, no hidden caching). Validates schema via `structure.cjs` and enforces `LIMITS`, samples the 3D kinematic structure volume, extracts initial surface heights via interval bracketing + 16-iteration bisection, runs `landscape.cjs` erosion/sedimentation, and applies the evolved surface back to the 3D volume.
- `validateInput(input)` — Validates project JSON and compute budget; throws `Error` with `statusCode = 422` and `code = 'VALIDATION_ERROR' | 'BUDGET_EXCEEDED'`.
- `createExactSampler(project)` / `sampleExact(project, x, y, z)` — Exact continuous inverse pullback sampling at arbitrary `(x, y, z)` coordinates in meters (`m`).
- `sampleNearest(solution, x, y, z)` — Nearest voxel-center lookup into a solved 3D volume, paired with `solution.gridCoarseness` (`dx`, `dy`, `dz`, `maxNearestErrorM`).
- `serializeSolution(solution, { encoding: 'base64' | 'array' })` — Converts typed arrays to little-endian base64 strings (default) or JSON number arrays with explicit layout metadata.
- `encodeTypedArrayBase64(typedArray)` / `decodeTypedArrayBase64(b64, dtype)` — Portable little-endian base64 helpers for `uint16`, `float64`, and `uint8`.
- `LIMITS`, `MODEL_INFO`, `defaults`, `AIR_ID = 0`, `BASEMENT_ID = 65534`, `SEDIMENT_ID = 65535`, and surface flag bit constants (`SURFACE_FLAG_HOLE = 1`, `SURFACE_FLAG_ROOF_CLIPPED = 2`, `SURFACE_FLAG_BASE_CLIPPED = 4`, `SURFACE_FLAG_SEDIMENT_CLIPPED = 8`).

### Strict Finite Grid & Compute Budget (`LIMITS`)
| Limit | Value | Scope |
| --- | ---: | --- |
| `minDim` | `2` | Minimum `nx`, `ny`, `nz` |
| `maxDim` | `256` | Maximum `nx`, `ny`, `nz` |
| `maxSurfaceCells` | `40000` | Maximum `nx * ny` |
| `maxVoxels` | `1000000` | Maximum `nx * ny * nz` |
| `maxLandscapeSteps` | `2000` | Maximum `landscape.steps` when enabled and `years > 0` |
| `maxLandscapeWork` | `25000000` | Maximum `nx * ny * landscape.steps` when enabled and `years > 0` |
| `maxEvents` | `12` | Maximum tectonic events |
| `maxLayers` | `64` | Maximum stratigraphic layers |

### 3D Volume Layout & Surface-to-Volume Coupling
- **3D Volume Order**: `x`-fast, then `y`, then `z`:
  - `idx = ix + nx * (iy + ny * iz)` (`0 <= ix < nx`, `0 <= iy < ny`, `0 <= iz < nz`)
  - Voxel centers: `x = (ix + 0.5) * dx`, `y = (iy + 0.5) * dy`, `z = zMin + (iz + 0.5) * dz`
- **2D Surface Order**: `x`-fast, then `y`:
  - `col = ix + nx * iy`
- **Material IDs (`Uint16`)**:
  - `0` (`AIR_ID`): Air
  - `1 .. layers.length`: Stratigraphic units (oldest to youngest)
  - `65534` (`BASEMENT_ID`): Undifferentiated basement below basal horizon
  - `65535` (`SEDIMENT_ID`): Post-tectonic deposited sediment
- **Surface Extraction (Bracket/Bisect)**:
  - For each `(ix, iy)` column, the highest non-air voxel interval is bracketed and bisected (`16` iterations, precision `dz / 2^17`).
  - Columns where rock reaches `zMax` are clamped to `zMax` and flagged with `SURFACE_FLAG_ROOF_CLIPPED` (`2`).
  - All-air columns are marked inactive (`active[col] = 0`) and flagged with `SURFACE_FLAG_HOLE` (`1`).
- **3D Volume Update Rule (Internal-Air Safe)**:
  - For each active column with eroded bedrock `zBed` and sediment roof `zRoof = zBed + sediment`:
    - `zc > zRoof`: carved to `AIR_ID` (`blocks[idx] = 0`).
    - `zBed < zc <= zRoof`: filled with `SEDIMENT_ID` (`blocks[idx] = 0`).
    - `zc <= zBed`: **untouched** — preserves stratigraphy, fault blocks, and any internal `AIR_ID` pockets below bedrock (e.g. beneath reverse-fault overhangs).
- **Clipping & Approximation Report** (`metadata.clipping`): reports `roofTouchedColumns`, `footprintHoleColumns`, `baseClippedColumns`, `sedimentClippedColumns`, `internalAirVoxels`, `erodedVoxels`, `sedimentVoxels`, `surfacePrecisionM`, and `hasApproximationOrClipping`.

---

## HTTP Server Contract (`server.cjs`)

- **Bind address**: `127.0.0.1` only (loopback).
- **Port**: `8766` by default, or numeric `PORT` env var (`0..65535`).
- **In-memory only**: No disk writes, no external network calls, no analytics, no automatic browser launch.
- **Security Headers** (on all responses):
  - `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'`
  - `X-Content-Type-Options: nosniff`
  - `Referrer-Policy: no-referrer`
  - `Cache-Control: no-store`
- **Host & Origin Validation**:
  - `Host` header must be loopback (`127.0.0.1`, `localhost`, or `[::1]` with optional `:port`); otherwise `403`.
  - If `Origin` header is present, it must use `http:` and match the loopback `Host` (including port); otherwise `403`.

### Allowed Routes
| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/`, `/index.html` | Allowlisted UI HTML (`text/html; charset=utf-8`) |
| `GET` | `/app.js` | Allowlisted UI script (`application/javascript; charset=utf-8`) |
| `GET` | `/app.css` | Allowlisted UI stylesheet (`text/css; charset=utf-8`) |
| `GET` | `/api/example` | Returns `{ project, limits, metadata }` with default valid project JSON |
| `POST` | `/api/solve` | Re-evaluates project in memory and returns serialized 3D volume + surfaces + budget |

All other paths return `404`. Unsupported methods on allowed routes return `405`.

### `POST /api/solve` Request & Response
- **Headers**: `Content-Type: application/json` (otherwise `415`).
- **Max Body Size**: `262144` bytes (`256 KiB`; larger payloads return `413`).
- **Body**: Either a raw Project JSON object (`{ version: 1, ... }`) or a wrapper `{ "project": { ... }, "encoding": "base64" | "array" }` (default `"base64"`).
- **Success (`200 OK`)**:
  ```json
  {
    "project": { "...normalized project JSON..." },
    "metadata": { "modelClass": "...", "siUnits": {}, "clipping": {}, "elapsedMs": 12.3 },
    "extents": { "xMin": 0, "xMax": 2000, "nx": 80, "ny": 48, "nz": 40, "dx": 25, "dy": 25, "dz": 25 },
    "gridCoarseness": { "dx": 25, "dy": 25, "dz": 25, "maxNearestErrorM": 21.65 },
    "layout": {
      "volumeOrder": "x-fast, then y, then z",
      "volumeIndexFormula": "ix + nx * (iy + ny * iz)",
      "surfaceOrder": "x-fast, then y",
      "surfaceIndexFormula": "ix + nx * iy",
      "endianness": "little-endian",
      "encoding": "base64",
      "fields": { "volume": { "dtype": "uint16", "length": 153600, "bytesPerElement": 2 } }
    },
    "units": [{ "id": 0, "name": "Air", "kind": "air", "voxelCount": 0, "volumeM3": 0 }],
    "budget": { "landscape": {}, "voxelized": {}, "limits": {}, "usage": {} },
    "arrays": {
      "volume": "<base64 uint16 LE>",
      "blocks": "<base64 uint16 LE>",
      "initialSurface": "<base64 float64 LE>",
      "bedrock": "<base64 float64 LE>",
      "sediment": "<base64 float64 LE>",
      "topography": "<base64 float64 LE>",
      "active": "<base64 uint8>",
      "surfaceFlags": "<base64 uint8>",
      "flowArea": "<base64 float64 LE>",
      "flowSlope": "<base64 float64 LE>"
    }
  }
  ```
- **Error Responses**:
  - `400`: Malformed JSON (`INVALID_JSON`)
  - `403`: Non-loopback `Host` or mismatched `Origin` (`FORBIDDEN_ORIGIN_OR_HOST`)
  - `404`: Path not in allowlist (`NOT_FOUND`)
  - `405`: Wrong HTTP method (`METHOD_NOT_ALLOWED`)
  - `413`: Body exceeds `MAX_JSON_BYTES` (`PAYLOAD_TOO_LARGE`)
  - `415`: Non-JSON `Content-Type` (`UNSUPPORTED_MEDIA_TYPE`)
  - `422`: Invalid project parameters (`VALIDATION_ERROR`) or exceeded grid/compute caps (`BUDGET_EXCEEDED`), returning `{ "error": { "code", "message", "limits" } }`

### Client Base64 Decoding Example (Browser JS)
```js
function decodeBase64TypedArray(b64, TypedArrayCtor) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new TypedArrayCtor(bytes.buffer);
}
```

---

## Verification
Integration tests are provided in `integration.test.cjs` covering direct `model.cjs` execution (default nonempty volume, unit totals, state round-trip, slice-vs-sampler consistency, bracket/bisect accuracy, roof-touched/hole clipping, reverse-fault internal-air preservation, and `422` validation/budget rejection) and real HTTP tests against `server.cjs` on ephemeral loopback `127.0.0.1`.

Test execution requires the external supervisor (e.g. `node --test integration.test.cjs`); no tests were executed during generation of these files.
