'use strict';

// Deterministic 2D surface-process module (native Node v22 CommonJS, zero dependencies).
// SI units: length in meters (m), time in years (yr), z positive upwards.
// Honest scope: simplified kinematic stream-power incision + metric-scaled solid settling (porosity = 0).
// Not equivalent to Landlab SPACE, not a hydrodynamic/geomechanical solver, and not field-calibrated.

const DEFAULT_PARAMS = Object.freeze({
  enabled: true,
  years: 50000,
  steps: 50,
  K: 2e-5,
  m: 0.5,
  n: 1.0,
  settle: 0.05,
  boundary: 'open'
});

const SETTLE_REF_LENGTH_M = 1000;
const MAX_DROP_FRACTION = 0.25;
const MAX_DROP_CAP = 0.5;
const MAX_SUBSTEPS_PER_STEP = 64;
const MAX_GRID_DIM = 4096;

const OFF_X = [1, -1, 0, 0, 1, -1, 1, -1];
const OFF_Y = [0, 0, 1, -1, 1, 1, -1, -1];

function isFiniteNum(v) {
  return typeof v === 'number' && Number.isFinite(v);
}

function assertFinite(v, label) {
  if (!isFiniteNum(v)) throw new Error(`${label} must be a finite number`);
  return v;
}

function assertPositive(v, label) {
  assertFinite(v, label);
  if (v <= 0) throw new Error(`${label} must be > 0`);
  return v;
}

function assertNonNegative(v, label) {
  assertFinite(v, label);
  if (v < 0) throw new Error(`${label} must be >= 0`);
  return v;
}

function assertIntRange(v, min, max, label) {
  if (!Number.isInteger(v) || v < min || v > max) {
    throw new Error(`${label} must be an integer in [${min}, ${max}]`);
  }
  return v;
}

function isArrayLike(a) {
  return Array.isArray(a) || ArrayBuffer.isView(a);
}

function validateParams(raw) {
  if (raw !== undefined && raw !== null && (typeof raw !== 'object' || Array.isArray(raw))) {
    throw new Error('params must be an object');
  }
  const src = raw || {};
  const enabled = src.enabled === undefined ? DEFAULT_PARAMS.enabled : src.enabled;
  if (typeof enabled !== 'boolean') throw new Error('params.enabled must be boolean');

  const years = assertNonNegative(src.years === undefined ? DEFAULT_PARAMS.years : src.years, 'params.years');
  const steps = assertIntRange(src.steps === undefined ? DEFAULT_PARAMS.steps : src.steps, 1, 10000, 'params.steps');
  // Dimension of K: m^(1 - 2*m) / yr so that E = K * A^m * S^n has units m/yr.
  const K = assertNonNegative(src.K === undefined ? DEFAULT_PARAMS.K : src.K, 'params.K');
  const m = assertNonNegative(src.m === undefined ? DEFAULT_PARAMS.m : src.m, 'params.m');
  const n = assertPositive(src.n === undefined ? DEFAULT_PARAMS.n : src.n, 'params.n');
  const settle = assertNonNegative(src.settle === undefined ? DEFAULT_PARAMS.settle : src.settle, 'params.settle');
  const boundary = src.boundary === undefined ? DEFAULT_PARAMS.boundary : src.boundary;
  if (boundary !== 'open' && boundary !== 'closed') {
    throw new Error('params.boundary must be "open" or "closed"');
  }

  return { enabled, years, steps, K, m, n, settle, boundary };
}

function computeFlow(nx, ny, dx, dy, eta, active, boundary) {
  const count = nx * ny;
  const cellArea = dx * dy;
  const diagDist = Math.hypot(dx, dy);
  const offDist = [dx, dx, dy, dy, diagDist, diagDist, diagDist, diagDist];

  const receiver = new Int32Array(count);
  receiver.fill(-1);
  const slope = new Float64Array(count);
  const dist = new Float64Array(count);
  const area = new Float64Array(count);
  const outletMask = new Uint8Array(count);

  let activeCount = 0;
  for (let i = 0; i < count; i++) {
    if (active[i]) activeCount++;
  }

  const order = new Int32Array(activeCount);
  let cursor = 0;

  for (let y = 0; y < ny; y++) {
    const rowOff = y * nx;
    const isEdgeY = y === 0 || y === ny - 1;
    for (let x = 0; x < nx; x++) {
      const i = x + rowOff;
      if (!active[i]) continue;
      order[cursor++] = i;
      area[i] = cellArea;

      const zHere = eta[i];
      let bestSlope = 0;
      let bestIdx = -1;
      let bestDist = 0;

      for (let k = 0; k < 8; k++) {
        const nx2 = x + OFF_X[k];
        const ny2 = y + OFF_Y[k];
        if (nx2 < 0 || nx2 >= nx || ny2 < 0 || ny2 >= ny) continue;
        const j = nx2 + ny2 * nx;
        if (!active[j]) continue;
        const dz = zHere - eta[j];
        if (dz <= 0) continue;
        const s = dz / offDist[k];
        if (s > bestSlope) {
          bestSlope = s;
          bestIdx = j;
          bestDist = offDist[k];
        }
      }

      receiver[i] = bestIdx;
      slope[i] = bestSlope;
      dist[i] = bestDist;

      if (bestIdx === -1 && boundary === 'open' && (isEdgeY || x === 0 || x === nx - 1)) {
        outletMask[i] = 1;
      }
    }
  }

  // Strictly descending elevation order with deterministic index tie-breaker.
  order.sort((a, b) => (eta[b] - eta[a]) || (a - b));

  // Accumulate drainage area (m^2) along strictly downslope acyclic graph.
  for (let p = 0; p < activeCount; p++) {
    const i = order[p];
    const r = receiver[i];
    if (r !== -1) area[r] += area[i];
  }

  return { receiver, area, slope, dist, order, outletMask };
}

function assertAllFinite(arr, label) {
  for (let i = 0; i < arr.length; i++) {
    if (!Number.isFinite(arr[i])) throw new Error(`non-finite output in ${label}[${i}]`);
  }
}

function evolve(input) {
  if (!input || typeof input !== 'object' || Array.isArray(input)) {
    throw new Error('evolve input must be an object');
  }

  const nx = assertIntRange(input.nx, 2, MAX_GRID_DIM, 'nx');
  const ny = assertIntRange(input.ny, 2, MAX_GRID_DIM, 'ny');
  const dx = assertPositive(input.dx, 'dx');
  const dy = assertPositive(input.dy, 'dy');
  const count = nx * ny;
  const cellArea = dx * dy;

  if (!isArrayLike(input.bedrock) || input.bedrock.length !== count) {
    throw new Error(`bedrock must be an array or typed array of length ${count}`);
  }
  const bedrock = new Float64Array(count);
  const bedrock0 = new Float64Array(count);
  for (let i = 0; i < count; i++) {
    const v = assertFinite(input.bedrock[i], `bedrock[${i}]`);
    bedrock[i] = v;
    bedrock0[i] = v;
  }

  const active = new Uint8Array(count);
  if (input.active === undefined || input.active === null) {
    active.fill(1);
  } else {
    if (!isArrayLike(input.active) || input.active.length !== count) {
      throw new Error(`active must be an array or typed array of length ${count}`);
    }
    for (let i = 0; i < count; i++) {
      const v = input.active[i];
      if (typeof v === 'boolean') {
        active[i] = v ? 1 : 0;
      } else if (isFiniteNum(v)) {
        active[i] = v !== 0 ? 1 : 0;
      } else {
        throw new Error(`active[${i}] must be a boolean or finite number`);
      }
    }
  }

  const sediment = new Float64Array(count);
  const sediment0 = new Float64Array(count);
  if (input.sediment !== undefined && input.sediment !== null) {
    if (!isArrayLike(input.sediment) || input.sediment.length !== count) {
      throw new Error(`sediment must be an array or typed array of length ${count}`);
    }
    for (let i = 0; i < count; i++) {
      const v = assertNonNegative(input.sediment[i], `sediment[${i}]`);
      sediment[i] = v;
      sediment0[i] = v;
    }
  }

  const cfg = validateParams(input.params);

  const eta = new Float64Array(count);
  for (let i = 0; i < count; i++) {
    eta[i] = bedrock[i] + sediment[i];
  }

  const perStep = [];
  let cumIncised = 0;
  let cumStoredDelta = 0;
  let cumExport = 0;

  if (cfg.enabled && cfg.years > 0) {
    const dtStep = cfg.years / cfg.steps;
    const rate = new Float64Array(count);
    const qIn = new Float64Array(count);

    for (let step = 1; step <= cfg.steps; step++) {
      let tRem = dtStep;
      let substeps = 0;
      let stepIncised = 0;
      let stepStoredDelta = 0;
      let stepExport = 0;

      while (tRem > 1e-15 * dtStep && substeps < MAX_SUBSTEPS_PER_STEP) {
        substeps++;
        const fl = computeFlow(nx, ny, dx, dy, eta, active, cfg.boundary);
        const order = fl.order;
        const receiver = fl.receiver;
        const area = fl.area;
        const slope = fl.slope;
        const dist = fl.dist;
        const outletMask = fl.outletMask;

        let dtLimit = tRem;
        for (let p = 0; p < order.length; p++) {
          const i = order[p];
          const r = receiver[i];
          if (r === -1 || cfg.K === 0) {
            rate[i] = 0;
            continue;
          }
          const eRate = cfg.K * Math.pow(area[i], cfg.m) * Math.pow(slope[i], cfg.n);
          rate[i] = eRate;
          if (eRate > 0) {
            const drop = eta[i] - eta[r];
            const dtCell = (MAX_DROP_FRACTION * drop) / eRate;
            if (dtCell < dtLimit) dtLimit = dtCell;
          }
        }

        const remAllowed = MAX_SUBSTEPS_PER_STEP - substeps + 1;
        const dtSub = Math.min(tRem, Math.max(dtLimit, tRem / remAllowed));

        qIn.fill(0);

        for (let p = 0; p < order.length; p++) {
          const i = order[p];
          const r = receiver[i];
          const incoming = qIn[i];

          if (r === -1) {
            if (outletMask[i]) {
              stepExport += incoming;
            } else if (incoming > 0) {
              sediment[i] += incoming / cellArea;
              eta[i] = bedrock[i] + sediment[i];
              stepStoredDelta += incoming;
            }
            continue;
          }

          const drop = eta[i] - eta[r];
          let eTot = Math.min(rate[i] * dtSub, MAX_DROP_CAP * drop);
          if (eTot < 0) eTot = 0;

          const eSed = Math.min(sediment[i], eTot);
          const eBed = eTot - eSed;
          sediment[i] -= eSed;
          bedrock[i] -= eBed;

          const eVol = eTot * cellArea;
          stepIncised += eBed * cellArea;
          stepStoredDelta -= eSed * cellArea;

          let depVol = 0;
          if (incoming > 0 && cfg.settle > 0) {
            const sEff = slope[i] > 1e-6 ? slope[i] : 1e-6;
            const fDep = 1 - Math.exp(-(cfg.settle * dist[i]) / (sEff * SETTLE_REF_LENGTH_M));
            depVol = incoming * fDep;
            sediment[i] += depVol / cellArea;
            stepStoredDelta += depVol;
          }

          eta[i] = bedrock[i] + sediment[i];
          qIn[r] += (incoming - depVol) + eVol;
        }

        tRem -= dtSub;
      }

      cumIncised += stepIncised;
      cumStoredDelta += stepStoredDelta;
      cumExport += stepExport;

      perStep.push({
        step,
        timeYr: step * dtStep,
        dtYr: dtStep,
        substeps,
        incisedM3: stepIncised,
        storedDeltaM3: stepStoredDelta,
        boundaryExportM3: stepExport,
        residualM3: stepIncised - (stepStoredDelta + stepExport)
      });
    }
  }

  // Recompute flow on final topography so returned flow matches returned fields.
  const finalFlow = computeFlow(nx, ny, dx, dy, eta, active, cfg.boundary);

  // Independent mass-balance audit from final fields vs initial fields.
  let finalIncisedM3 = 0;
  let finalStoredSedimentM3 = 0;
  for (let i = 0; i < count; i++) {
    if (!active[i]) continue;
    finalIncisedM3 += (bedrock0[i] - bedrock[i]) * cellArea;
    finalStoredSedimentM3 += (sediment[i] - sediment0[i]) * cellArea;
  }
  const residualM3 = finalIncisedM3 - (finalStoredSedimentM3 + cumExport);

  assertAllFinite(bedrock, 'bedrock');
  assertAllFinite(sediment, 'sediment');
  assertAllFinite(finalFlow.area, 'flow.area');
  assertAllFinite(finalFlow.slope, 'flow.slope');
  assertFinite(finalIncisedM3, 'budget.total.finalIncisedM3');
  assertFinite(finalStoredSedimentM3, 'budget.total.finalStoredSedimentM3');
  assertFinite(cumExport, 'budget.total.boundaryExportM3');
  assertFinite(residualM3, 'budget.total.residualM3');

  return {
    bedrock,
    sediment,
    budget: {
      porosity: 0,
      boundary: cfg.boundary,
      perStep,
      total: {
        incisedM3: cumIncised,
        storedSedimentM3: cumStoredDelta,
        boundaryExportM3: cumExport,
        finalIncisedM3,
        finalStoredSedimentM3,
        residualM3
      }
    },
    flow: {
      receiver: finalFlow.receiver,
      area: finalFlow.area,
      slope: finalFlow.slope,
      outletMask: finalFlow.outletMask
    }
  };
}

module.exports = {
  evolve,
  computeFlow,
  validateParams,
  DEFAULT_PARAMS,
  SETTLE_REF_LENGTH_M
};
