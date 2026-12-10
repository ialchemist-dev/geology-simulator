# Structure Kernel Contract (`structure.cjs`)

## Scope & Honest Framing
- **Model class**: Synthetic benchmarked 3D kinematic forward geological model (native Node v22 CommonJS, zero dependencies, localhost-only).
- **Not claimed**: Not a geomechanical stress/strain solver, not a validated fault-bend fold mechanism, not field-calibrated, no production claims.
- **Units & Axes**: SI meters (`m`) for length, years (`yr`) for time, right-handed `(x, y, z)` with `x` across-strike `[0, width]`, `y` along-strike `[0, depth]`, and `z` **positive upwards** `[zMin, zMax]`.
- **Public attribution references only** (not installed or depended on):
  - Natali et al. (2014), Rapid modelling of interactive geological illustrations: https://vis.uib.no/publications/Natali14Rapid/
- Kinematic normal-fault geometry background, A method for automatically determining normal fault geometry at depth: https://agupubs.onlinelibrary.wiley.com/doi/10.1029/91JB02565
- Shobe, Tucker & Barnhart (2017), The SPACE 1.0 model (reference only; not implemented as SPACE here): https://gmd.copernicus.org/articles/10/4577/2017/
  - `morluto/rea` (evidence/comparison reference only): https://github.com/morluto/rea

## Public Exports
- `defaults()` -> returns a fresh valid project JSON object with 5 layers and 3 ordered events (`fold`, `planarFault`, `listricFault`) spanning the default volume.
- `validate(project)` -> pure function returning a normalized deep copy of `project`, or throwing an `Error` on invalid/singular/nonphysical inputs (never emits silent `NaN`).
- `makeSampler(validatedProject)` -> returns `(x, y, z) => { id, block }`.
- `forwardPoint(validatedProject, x, y, z)` / `pullbackPoint(validatedProject, x, y, z)` -> exact forward and inverse kinematic coordinate maps returning `{ x, y, z, block }`.
- Constants: `AIR_ID = 0`, `BASEMENT_ID = 65534`, `SEDIMENT_ID = 65535`, `MAX_EVENTS = 12`, `MAX_LAYERS = 64`.

## Voxel Material ID & Block Conventions (Uint16-compatible)
- `0` (`AIR_ID`): Roof air above the top of the youngest stratigraphic unit (`z0 >= zBase + sum(thickness)`).
- `1 .. layers.length`: Depositional stack units in chronological order (`1` = oldest/basal unit, `layers.length` = youngest/top unit).
- `65534` (`BASEMENT_ID`): Undifferentiated basement rock strictly below the basal horizon (`z0 < zBase`). Ensures the user-editable basal horizon is an explicit, observable boundary and avoids air-under-rock artifacts during uplift.
- `65535` (`SEDIMENT_ID`): Reserved exclusively for downstream landscape/sedimentation integrator; never emitted by `structure.cjs`.
- `block`: Non-negative integer bitmask where bit `i` (`1 << i`) is `1` if the point lies in the hanging wall of `events[i]` (for fault events) and `0` otherwise.

## Project JSON Schema (Version 1)
```json
{
  "version": 1,
  "name": "string (non-empty)",
  "domain": { "width": ">0", "depth": ">0", "zMin": "finite", "zMax": ">zMin", "nx": "2..512", "ny": "2..512", "nz": "2..512" },
  "layers": [{ "name": "non-empty", "color": "#rrggbb", "thickness": ">0" }],
  "base": { "points": [{ "x": "strictly increasing", "z": "finite" }], "strikeSlope": "-5..5" },
  "events": [ /* 0..12 ordered oldest-to-youngest */ ],
  "landscape": { "enabled": "boolean", "years": ">=0", "steps": "1..10000", "K": ">=0", "m": ">=0", "n": ">0", "settle": ">=0" }
}
```
- **Basal horizon**: Piecewise-linear interpolation of `base.points` in `x` (clamped to endpoint `z` outside the point x-range) plus `base.strikeSlope * (y - domain.depth / 2)`.

## Kinematic Event Specifications (Ordered, Reversible Pullbacks)
Events are applied in array order `0 .. N-1` in forward time, and inverted in reverse order `N-1 .. 0` during pullback sampling.

### 1. Fault Coordinate Frame (`planarFault` and `listricFault`)
- Fault surface: `x_F(y, z) = F(z) + strikeSlope * (y - depth / 2)`.
- Signed horizontal distance: `d = x - x_F(y, z)`.
- **Hanging-wall convention (z upwards)**: `dipDir = +1` dips toward `+x` as `z` decreases (`F'(z) < 0`), so points vertically above the fault have `d > 0`. `dipDir = -1` dips toward `-x` (`F'(z) > 0`), so points above the fault have `d < 0`. Thus hanging wall is `s = dipDir * d > 0`; footwall is `s <= 0`.
- **Forward map**: Footwall (`s <= 0`) is strictly invariant. Hanging wall (`s > 0`) maps `(d, y, z) -> (d, y, z + throw * strikeFactor(y) * dragFactor(s))`, preserving `d`, so `x' = d + F(z') + strikeSlope * (y - depth / 2)`.
- **Properties**: Zero gap/overlap, zero footwall movement, exact analytic inverse (`z = z' - dz`), Jacobian determinant `det(J) === 1` on each smooth block side (`s < 0` and `s > 0`).
- **Modulators**:
  - `strikeFactor(y)`: `1` if `strikeLength === 0`, else smooth cosine bell `0.5*(1 + cos(pi * |y - yCenter| / (strikeLength / 2)))` for `|y - yCenter| < strikeLength / 2`, `0` outside.
  - `dragFactor(s)`: `1` if `dragWidth === 0` (rigid hanging wall), else `exp(-(s / dragWidth)^2)`.

#### `planarFault` Required Fields
`type: "planarFault"`, `name`, `x0`, `z0`, `dipDeg` (`[5, 89]`), `dipDir` (`1 | -1`), `strikeSlope` (`[-5, 5]`), `throw` (`>0` reverse, `<0` normal), `dragWidth` (`>=0`), `yCenter`, `strikeLength` (`>=0`).
- Curve: `F(z) = x0 - dipDir * cot(dipDeg) * (z - z0)`.

#### `listricFault` Required Fields
`type: "listricFault"`, `name`, `x0`, `z0`, `zDetachment` (`< z0`), `surfaceDipDeg` (`<= 89`), `minDipDeg` (`1 <= minDipDeg < surfaceDipDeg`), `dipDir` (`1 | -1`), `strikeSlope` (`[-5, 5]`), `throw`, `dragWidth` (`>=0`), `yCenter`, `strikeLength` (`>=0`).
- **Dip convention (z upwards)**: Local dip angle `delta(z)` satisfies `tan(delta) = |dz/dx| = 1 / |F'(z)|`. Flattening toward horizontal as depth increases requires `|F'(z)|` to increase as `z` decreases.
- **Curve (`C^1` globally bounded sqrt branch + detachment continuation)**:
  Let `H = z0 - zDetachment`, `r = cot(minDipDeg) / cot(surfaceDipDeg) > 1`, `eps = H / (r^2 - 1)`, `A = 2 * sqrt(H + eps) * cot(surfaceDipDeg)`.
  - For `z >= zDetachment`: `F(z) = x0 + dipDir * A * (sqrt(H + eps) - sqrt((z - zDetachment) + eps))`. Dip decreases monotonically from `surfaceDipDeg` at `z0` to `minDipDeg` at `zDetachment`.
  - For `z < zDetachment`: `C^1` linear continuation `F(z) = F(zDetachment) - dipDir * cot(minDipDeg) * (z - zDetachment)`.

#### Optional fault throw profile

Both fault types accept `"throwProfile": [{"y": 0, "throw": -10}, {"y": 100, "throw": 20}]`. It prescribes **vertical throw as a function of along-strike position**, not movement in the y direction.

- Provide 2–128 knots, strictly increasing in finite `y` (absolute project metres in `[0, domain.depth]`). Each `throw` is finite in metres, and its magnitude cannot exceed the finite project vertical span `zMax - zMin`. Zero and changes of sign are allowed; the field is not supported for folds.
- Interpolate linearly between knots (exact at a knot); hold the nearest endpoint value beyond the outer knots. For zero displacement beyond the prescribed interval, use zero-valued outer knots or explicitly set a finite strike taper.
- With a profile, the interpolated value **replaces** scalar `throw` before multiplication by the same strike and drag factors above. The scalar remains a required fallback for version 1 projects; omit the profile to restore the original scalar behavior. Where no profile is supplied the original numerical path is unchanged.
- Neither y nor signed fault-relative offset changes during the map. The hanging-wall displacement is therefore the same function of y and offset in both directions, making the inverse an exact subtraction analytically (subject to floating-point precision). A point on the modeled fault face is assigned to the stationary footwall. At a knot the derivative in y may change; a smooth-side Jacobian claim applies only where differentiable. The profile is prescribed, not fitted from data.

### 2. `fold` (Prescribed Area-Preserving Vertical-Shear Fold)
Required fields: `type: "fold"`, `name`, `x0`, `amplitude`, `wavelength` (`>0`), `phase`, `strikeSlope` (`[-5, 5]`), `envelopeWidth` (`>=0`), `yCenter`, `strikeLength` (`>=0`).
- Axis: `u = x - (x0 + strikeSlope * (y - depth / 2))`.
- Forward map: `(x, y, z) -> (x, y, z + dz(x, y))`, where `dz = amplitude * cos(2*pi*u/wavelength + phase) * env(u) * strikeFactor(y)` and `env(u) = 1` if `envelopeWidth === 0` else `exp(-(u / envelopeWidth)^2)`.
- Exact analytic inverse: `z = z' - dz(x', y')`. Cross-sectional area and 3D volume preserving (`det(J) === 1`).

## Contracts for Downstream Phases
- **Voxelizer / Integrator**: Allocate `Uint16Array(nx * ny * nz)` using `makeSampler(validate(project))`. Preserve `AIR_ID = 0`, `1..layers.length`, `BASEMENT_ID = 65534`; write deposited sediment as `SEDIMENT_ID = 65535`.
- **Landscape Evolution**: Read `project.landscape` from `validate(project)` output; never mutate `project` in place.
- **UI / Persistence**: Round-trip project JSON through `validate(project)` before saving or sampling; surface thrown `Error.message` directly as user validation feedback.
