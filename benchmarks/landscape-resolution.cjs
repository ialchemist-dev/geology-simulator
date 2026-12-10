'use strict';

// Diagnostic, not a convergence gate. Run from any cwd with Node 22.
const assert = require('node:assert/strict');
const { computeFlow, evolve } = require('../landscape.cjs');
const { defaults, solve } = require('../model.cjs');

const project = defaults();
const { width, depth } = project.domain;
const cellSizesM = [50, 25, 50 / 3, 12.5];
const planeSlope = 0.08;

function grid(h) {
  const nx = Math.round(width / h);
  const ny = Math.round(depth / h);
  return { nx, ny, dx: width / nx, dy: depth / ny };
}

function drainage(flow, active, dx, dy) {
  let openOutlets = 0;
  let interiorSinks = 0;
  let openAreaM2 = 0;
  let activeCells = 0;
  for (let i = 0; i < active.length; i++) {
    if (!active[i]) continue;
    activeCells++;
    if (flow.outletMask[i]) {
      openOutlets++;
      openAreaM2 += flow.area[i];
    } else if (flow.receiver[i] === -1) {
      interiorSinks++;
    }
  }
  return { activeCells, openOutlets, interiorSinks, openAreaFraction: openAreaM2 / (activeCells * dx * dy) };
}

function summarize(cellSizeM, profile, scenario, res, active, dx, dy) {
  const { finalIncisedM3: incisedM3, finalStoredSedimentM3: storedM3, boundaryExportM3: exportM3, residualM3 } = res.budget.total;
  const scale = Math.max(1, Math.abs(incisedM3), Math.abs(storedM3) + Math.abs(exportM3));
  assert.ok(Math.abs(residualM3) / scale < 1e-7, `${profile}/${scenario}/${cellSizeM}: failed volume closure`);
  const substeps = res.budget.perStep.map(s => s.substeps);
  return {
    cellSizeM, profile, scenario, incisedM3, storedM3, exportM3, residualM3,
    substeps: substeps.reduce((a, b) => a + b, 0),
    outerStepsAt64: substeps.filter(n => n === 64).length,
    finalDrainage: drainage(res.flow, active, dx, dy)
  };
}

// Independent discrete plane reference: each row flows east and contributes an
// additional dx*dy per travelled cell. The final column is an outlet.
function planeExact({ nx, ny, dx, dy }, { K, n, m, years }) {
  const cellArea = dx * dy;
  let volumePerRow = 0;
  for (let i = 1; i < nx; i++) volumePerRow += K * (i * cellArea) ** m * planeSlope ** n * years * cellArea;
  return volumePerRow * ny;
}

const records = [];
for (const h of cellSizesM) {
  const mesh = grid(h);
  const { nx, ny, dx, dy } = mesh;
  const plane = Float64Array.from({ length: nx * ny }, (_, i) => 500 - planeSlope * (i % nx + 0.5) * dx);
  const allActive = new Uint8Array(plane.length).fill(1);
  for (const m of [0, 0.5]) {
    const params = { enabled: true, years: 10, steps: 1, K: project.landscape.K, m, n: 1, settle: 0, boundary: 'open' };
    const res = evolve({ ...mesh, bedrock: plane, active: allActive, params });
    const row = summarize(h, 'plane', `ten-year-m${m}`, res, allActive, dx, dy);
    const expectedM3 = planeExact(mesh, params);
    assert.equal(row.substeps, 1);
    assert.ok(Math.abs(row.incisedM3 - expectedM3) / expectedM3 < 1e-7, `plane oracle failed at h=${h}, m=${m}`);
    assert.ok(Math.abs(row.exportM3 - expectedM3) / expectedM3 < 1e-7, `plane export oracle failed at h=${h}, m=${m}`);
    records.push({ ...row, expectedM3, widthNormalizedM3: row.incisedM3 * (25 / dy) ** m });
  }

  const base = solve({ ...project, domain: { ...project.domain, nx, ny }, landscape: { ...project.landscape, enabled: false } });
  const { initialSurface: bedrock, active, surfaceFlags } = base.arrays;
  const initialFlow = computeFlow(nx, ny, dx, dy, bedrock, active, 'open');
  const initialDrainage = drainage(initialFlow, active, dx, dy);
  const initialQuality = {
    holes: surfaceFlags.reduce((n, f) => n + Number(Boolean(f & 1)), 0),
    roofClipped: surfaceFlags.reduce((n, f) => n + Number(Boolean(f & 2)), 0)
  };
  const variants = {
    'one-year-detachment': { years: 1, steps: 1, settle: 0 },
    'default': {},
    'half-dt': { steps: 2 * project.landscape.steps },
    'no-settling': { settle: 0 }
  };
  for (const [scenario, overrides] of Object.entries(variants)) {
    const params = { ...project.landscape, boundary: 'open', ...overrides };
    const res = evolve({ ...mesh, bedrock, active, params });
    const row = summarize(h, 'default-structure', scenario, res, active, dx, dy);
    records.push({ ...row, initialDrainage, initialQuality });
  }
}
console.log(JSON.stringify({ node: process.version, domainM: [width, depth], nz: project.domain.nz, records }, null, 2));
