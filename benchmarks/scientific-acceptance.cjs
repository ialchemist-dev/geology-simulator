'use strict';

// Deterministic JSON release ledger. Run via Node 22 from any directory.
// Exit 1 means a verified-demo check failed, NOT that a research screen failed.
const { createHash } = require('node:crypto');
const { solve } = require('../model.cjs');

// Frozen independently of UI defaults so changing a preset cannot silently change
// the acceptance case. Synthetic SI units, z-up, rock-only initial surface.
const fixture = {
  version: 1,
  name: 'Default Kinematic Basin',
  domain: { width: 2000, depth: 1200, zMin: 0, zMax: 1000, nx: 80, ny: 48, nz: 40 },
  layers: [
    { name: 'Sandstone', color: '#d8b365', thickness: 140 },
    { name: 'Shale', color: '#7f8c8d', thickness: 110 },
    { name: 'Limestone', color: '#80b1d3', thickness: 130 },
    { name: 'Siltstone', color: '#c98a5b', thickness: 120 },
    { name: 'Conglomerate', color: '#a6611a', thickness: 120 }
  ],
  base: { points: [{ x: 0, z: 140 }, { x: 1000, z: 160 }, { x: 2000, z: 130 }], strikeSlope: 0.02 },
  events: [
    { type: 'fold', name: 'Gentle Anticline', x0: 950, amplitude: 55, wavelength: 1400, phase: 0, strikeSlope: 0.05, envelopeWidth: 900, yCenter: 600, strikeLength: 0 },
    { type: 'planarFault', name: 'Reverse Fault', x0: 700, z0: 500, dipDeg: 58, dipDir: 1, strikeSlope: 0.08, throw: 95, dragWidth: 0, yCenter: 600, strikeLength: 0 },
    { type: 'listricFault', name: 'Listric Normal Fault', x0: 1250, z0: 800, zDetachment: 120, surfaceDipDeg: 62, minDipDeg: 10, dipDir: 1, strikeSlope: -0.05, throw: -110, dragWidth: 500, yCenter: 600, strikeLength: 0 }
  ],
  landscape: { enabled: true, years: 50000, steps: 50, K: 2e-5, m: 0.5, n: 1, settle: 0.05, boundary: 'open' }
};

const thresholds = {
  absoluteClosureM3: 1e-5,
  relativeClosure: 1e-12,
  fixedGridRegressionRelative: 1e-8,
  spatialScreenRelative: { incision: 0.05, stored: 0.05, export: 0.05 }
};
const pinnedExpectedM3 = {
  incision: 39001883.180092566,
  stored: 16088650.303238546,
  export: 22913232.876854002
};
const cases = [
  { id: 'pinned-25m', nx: 80, ny: 48, dx: 25, dy: 25 },
  { id: 'refined-16.67m', nx: 120, ny: 72, dx: 2000 / 120, dy: 1200 / 72 }
];
const pass = p => p ? 'pass' : 'fail';
const difference = (reference, measured) => (measured - reference) / Math.abs(reference);

function compensatedSum(values) {
  let sum = 0;
  let correction = 0;
  for (const value of values) {
    const corrected = value - correction;
    const next = sum + corrected;
    correction = (next - sum) - corrected;
    sum = next;
  }
  return sum;
}

function deterministicDigest(result) {
  const hash = createHash('sha256');
  for (const name of Object.keys(result.arrays).sort()) {
    const arr = result.arrays[name];
    hash.update(JSON.stringify([name, arr.length]));
    const bytes = Buffer.alloc(arr.length * 8);
    for (let i = 0; i < arr.length; i++) bytes.writeDoubleLE(arr[i], i * 8);
    hash.update(bytes);
  }
  // Include deterministic budget, not execution timing or process metadata.
  hash.update(JSON.stringify(result.budget));
  return hash.digest('hex');
}

function assess(c) {
  const input = () => {
    const p = structuredClone(fixture);
    p.domain.nx = c.nx;
    p.domain.ny = c.ny;
    return p;
  };
  const first = solve(input());
  const second = solve(input());
  const digest = deterministicDigest(first);
  const repeatDigest = deterministicDigest(second);
  const { initialSurface, bedrock, sediment, active } = first.arrays;
  const { extents } = first;
  const area = extents.dx * extents.dy;
  const { total, perStep } = first.budget.landscape;
  const elapsedYears = perStep.at(-1)?.timeYr ?? 0;
  const validGrid = extents.dx === c.dx && extents.dy === c.dy && extents.nx === c.nx && extents.ny === c.ny && extents.nz === 40;
  const activeCells = active.reduce((n, mask) => n + Number(Boolean(mask)), 0);
  let fieldsValid = activeCells === c.nx * c.ny;
  const incisionVolumes = [];
  const storedVolumes = [];
  for (let i = 0; i < active.length; i++) {
    if (!active[i]) continue;
    const eroded = initialSurface[i] - bedrock[i];
    fieldsValid &&= Number.isFinite(eroded) && Number.isFinite(sediment[i]) && eroded >= 0 && sediment[i] >= 0;
    incisionVolumes.push(eroded * area);
    storedVolumes.push(sediment[i] * area);
  }
  const volumesM3 = {
    incision: compensatedSum(incisionVolumes),
    stored: compensatedSum(storedVolumes),
    // Export cannot be reconstructed from domain fields alone. Independently
    // sum recorded step exports, then compare to the reported total.
    export: compensatedSum(perStep.map(s => s.boundaryExportM3))
  };
  const residualM3 = volumesM3.incision - volumesM3.stored - volumesM3.export;
  const scale = Math.max(1, Math.abs(volumesM3.incision), Math.abs(volumesM3.stored) + Math.abs(volumesM3.export));
  const limitM3 = Math.max(thresholds.absoluteClosureM3, thresholds.relativeClosure * scale);
  const perStepIncision = compensatedSum(perStep.map(s => s.incisedM3));
  const perStepStored = compensatedSum(perStep.map(s => s.storedDeltaM3));
  const reportedErrorM3 = Math.max(
    Math.abs(volumesM3.incision - total.finalIncisedM3),
    Math.abs(volumesM3.incision - total.incisedM3),
    Math.abs(volumesM3.incision - perStepIncision),
    Math.abs(volumesM3.stored - total.finalStoredSedimentM3),
    Math.abs(volumesM3.stored - total.storedSedimentM3),
    Math.abs(volumesM3.stored - perStepStored),
    Math.abs(volumesM3.export - total.boundaryExportM3),
    Math.abs(residualM3 - total.residualM3)
  );
  const maxStepResidualM3 = Math.max(0, ...perStep.map(s => Math.abs(s.incisedM3 - s.storedDeltaM3 - s.boundaryExportM3)));
  const schedulePass = perStep.length === fixture.landscape.steps && elapsedYears === fixture.landscape.years;
  const fluxPass = perStep.every(s => s.incisedM3 >= 0 && s.boundaryExportM3 >= 0);
  const conservationPass = fieldsValid && schedulePass && fluxPass &&
    Math.abs(residualM3) <= limitM3 && reportedErrorM3 <= limitM3 && maxStepResidualM3 <= limitM3;
  const clipping = first.metadata.clipping;
  const clippingPass = ['roofTouchedColumns', 'footprintHoleColumns', 'baseClippedColumns', 'sedimentClippedColumns']
    .every(k => clipping[k] === 0);
  return {
    id: c.id,
    spacingM: [extents.dx, extents.dy, extents.dz],
    cells: [extents.nx, extents.ny, extents.nz],
    activeCells,
    volumesM3,
    checks: {
      grid: pass(validGrid),
      noBoundaryClipping: pass(clippingPass),
      conservation: {
        status: pass(conservationPass), residualM3, limitM3, reportedErrorM3, maxStepResidualM3,
        fieldsFiniteAndNonnegative: fieldsValid, scheduleMatches: schedulePass, nonnegativeIncisionAndExport: fluxPass
      },
      repeatability: { status: pass(digest === repeatDigest), runs: 2, digest, repeatDigest }
    },
    internalAirVoxels: clipping.internalAirVoxels
  };
}

function ledger() {
  const results = cases.map(assess);
  const [pinned, refined] = results;
  const metrics = Object.keys(pinnedExpectedM3);
  const regression = Object.fromEntries(metrics.map(k => [k, difference(pinnedExpectedM3[k], pinned.volumesM3[k])]));
  const regressionPass = metrics.every(k => Math.abs(regression[k]) <= thresholds.fixedGridRegressionRelative);
  const demoPass = regressionPass && results.every(({ checks }) => [checks.grid, checks.noBoundaryClipping, checks.conservation.status, checks.repeatability.status].every(x => x === 'pass'));
  const computedVolumesFinite = results.every(r => metrics.every(k => Number.isFinite(r.volumesM3[k]))) &&
    metrics.every(k => pinned.volumesM3[k] > 0);
  const spatial = Object.fromEntries(metrics.map(k => {
    const delta = computedVolumesFinite ? difference(pinned.volumesM3[k], refined.volumesM3[k]) : null;
    const limit = thresholds.spatialScreenRelative[k];
    return [k, { signedRelativeChange: delta, limit, status: delta === null ? 'unresolved' : pass(Math.abs(delta) <= limit) }];
  }));
  const screenStatus = !demoPass || !computedVolumesFinite ? 'unresolved' :
    pass(metrics.every(k => spatial[k].status === 'pass'));
  return {
    schemaVersion: 1,
    fixtureId: 'synthetic-default-kinematic-basin-v1',
    fixture,
    thresholds,
    cases: results,
    demoGate: {
      status: pass(demoPass), affectsExitCode: true,
      fixedGridRegression: { status: pass(regressionPass), expectedM3: pinnedExpectedM3, signedRelativeChange: regression }
    },
    researchGate: {
      status: 'unresolved',
      affectsExitCode: false,
      twoGridSpatialScreen: { status: screenStatus, measures: spatial },
      restrictions: [
        'Two grids screen for sensitivity; they cannot demonstrate continuum convergence.',
        'Do not compare quantitative volumes across mesh spacings without resolution validation.',
        'Synthetic uncalibrated workbench: no field prediction, engineering decision, or research-grade claim.'
      ]
    }
  };
}

try {
  const output = ledger();
  process.stdout.write(JSON.stringify(output, null, 2) + '\n');
  process.exitCode = output.demoGate.status === 'pass' ? 0 : 1;
} catch (error) {
  process.stdout.write(JSON.stringify({
    schemaVersion: 1,
    demoGate: { status: 'fail', affectsExitCode: true, executionError: error.message },
    researchGate: { status: 'unresolved', affectsExitCode: false }
  }, null, 2) + '\n');
  process.exitCode = 1;
}
