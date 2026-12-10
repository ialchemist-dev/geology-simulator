'use strict';

// Verification test suite for landscape.cjs (Node v22 built-in node:test, zero dependencies).
// Note: execution requires the external supervisor (e.g. `node --test landscape.test.cjs`).

const test = require('node:test');
const assert = require('node:assert/strict');
const { evolve, computeFlow, DEFAULT_PARAMS } = require('./landscape.cjs');
const structure = require('./structure.cjs');

function makePlane(nx, ny, dx, slopeX, z0 = 200) {
  const arr = new Float64Array(nx * ny);
  for (let y = 0; y < ny; y++) {
    for (let x = 0; x < nx; x++) {
      arr[x + nx * y] = z0 - slopeX * (x * dx);
    }
  }
  return arr;
}

function makeBowl(nx, ny, dx, dy, depth = 80) {
  const arr = new Float64Array(nx * ny);
  const cx = (nx - 1) * 0.5 * dx;
  const cy = (ny - 1) * 0.5 * dy;
  const rMax = Math.hypot(cx, cy) || 1;
  for (let y = 0; y < ny; y++) {
    for (let x = 0; x < nx; x++) {
      const r = Math.hypot(x * dx - cx, y * dy - cy) / rMax;
      arr[x + nx * y] = 100 + depth * r * r;
    }
  }
  return arr;
}

test('flat surface produces zero forcing, zero erosion, and zero residual', () => {
  const nx = 6;
  const ny = 5;
  const bedrock = new Float64Array(nx * ny).fill(350);
  const active = new Uint8Array(nx * ny).fill(1);

  const res = evolve({
    nx,
    ny,
    dx: 20,
    dy: 20,
    bedrock,
    active,
    params: { enabled: true, years: 10000, steps: 10, K: 5e-5, m: 0.5, n: 1.0, settle: 0.05, boundary: 'open' }
  });

  for (let i = 0; i < bedrock.length; i++) {
    assert.equal(res.bedrock[i], 350);
    assert.equal(res.sediment[i], 0);
    assert.equal(res.flow.receiver[i], -1);
    assert.equal(res.flow.slope[i], 0);
    assert.equal(res.flow.area[i], 400);
  }
  assert.equal(res.budget.total.finalIncisedM3, 0);
  assert.equal(res.budget.total.finalStoredSedimentM3, 0);
  assert.equal(res.budget.total.boundaryExportM3, 0);
  assert.equal(res.budget.total.residualM3, 0);
});

test('D8 routing uses exact metric distances for non-square cells', () => {
  const nx = 3;
  const ny = 3;
  const dx = 10;
  const dy = 20;
  const active = new Uint8Array(nx * ny).fill(1);

  // Center (1,1) = 10; east (2,1) = 9 -> slope 1/10 = 0.1; south (1,2) = 8.5 -> slope 1.5/20 = 0.075.
  const eta1 = new Float64Array(nx * ny).fill(20);
  eta1[1 + 3 * 1] = 10;
  eta1[2 + 3 * 1] = 9;
  eta1[1 + 3 * 2] = 8.5;
  const fl1 = computeFlow(nx, ny, dx, dy, eta1, active, 'open');
  assert.equal(fl1.receiver[4], 5);
  assert.ok(Math.abs(fl1.slope[4] - 0.1) < 1e-12);

  // Make southeast diagonal (2,2) = 7 -> slope 3 / hypot(10, 20) ~= 0.134164 > 0.1.
  eta1[2 + 3 * 2] = 7;
  const fl2 = computeFlow(nx, ny, dx, dy, eta1, active, 'open');
  assert.equal(fl2.receiver[4], 8);
  assert.ok(Math.abs(fl2.slope[4] - 3 / Math.hypot(10, 20)) < 1e-12);
});

test('analytic short uniformly sloping plane matches exact drainage area and incised volume', () => {
  const nx = 6;
  const ny = 4;
  const dx = 10;
  const dy = 10;
  const cellArea = dx * dy;
  const slope0 = 0.1;
  const K = 1e-4;
  const m = 0.5;
  const n = 1.0;
  const dt = 1;

  const bedrock = makePlane(nx, ny, dx, slope0, 100);
  const active = new Uint8Array(nx * ny).fill(1);

  const res = evolve({
    nx,
    ny,
    dx,
    dy,
    bedrock,
    active,
    params: { enabled: true, years: dt, steps: 1, K, m, n, settle: 0, boundary: 'open' }
  });

  assert.equal(res.budget.perStep.length, 1);
  assert.equal(res.budget.perStep[0].substeps, 1);

  let expectedTotalVol = 0;
  for (let y = 0; y < ny; y++) {
    for (let x = 0; x < nx; x++) {
      const i = x + nx * y;
      const expectedArea = (x + 1) * cellArea;
      assert.ok(Math.abs(res.flow.area[i] - expectedArea) < 1e-9);

      if (x < nx - 1) {
        const expectedIncision = K * Math.pow(expectedArea, m) * Math.pow(slope0, n) * dt;
        const actualIncision = bedrock[i] - res.bedrock[i];
        assert.ok(Math.abs(actualIncision - expectedIncision) < 1e-12);
        expectedTotalVol += expectedIncision * cellArea;
      } else {
        // Open boundary outlet column does not incise.
        assert.equal(res.bedrock[i], bedrock[i]);
        assert.equal(res.flow.outletMask[i], 1);
      }
      assert.equal(res.sediment[i], 0);
    }
  }

  assert.ok(Math.abs(res.budget.total.finalIncisedM3 - expectedTotalVol) < 1e-9);
  assert.equal(res.budget.total.finalStoredSedimentM3, 0);
  assert.ok(Math.abs(res.budget.total.boundaryExportM3 - expectedTotalVol) < 1e-9);
  assert.ok(Math.abs(res.budget.total.residualM3) < 1e-9);
});

test('open vs closed boundary and interior bowl conserve mass independently', () => {
  const nx = 10;
  const ny = 6;
  const dx = 25;
  const dy = 25;
  const active = new Uint8Array(nx * ny).fill(1);
  const plane = makePlane(nx, ny, dx, 0.08, 300);

  // Open sloped plane with settling: both storage and boundary export are positive.
  const openRes = evolve({
    nx, ny, dx, dy, bedrock: plane, active,
    params: { enabled: true, years: 5000, steps: 20, K: 2e-5, m: 0.5, n: 1.0, settle: 0.05, boundary: 'open' }
  });
  assert.ok(openRes.budget.total.finalIncisedM3 > 0);
  assert.ok(openRes.budget.total.finalStoredSedimentM3 > 0);
  assert.ok(openRes.budget.total.boundaryExportM3 > 0);
  assert.ok(Math.abs(openRes.budget.total.residualM3) < 1e-6);

  // Closed sloped plane: zero boundary export, all incised volume stored as sediment.
  const closedRes = evolve({
    nx, ny, dx, dy, bedrock: plane, active,
    params: { enabled: true, years: 5000, steps: 20, K: 2e-5, m: 0.5, n: 1.0, settle: 0.05, boundary: 'closed' }
  });
  assert.ok(closedRes.budget.total.finalIncisedM3 > 0);
  assert.equal(closedRes.budget.total.boundaryExportM3, 0);
  assert.ok(Math.abs(closedRes.budget.total.finalIncisedM3 - closedRes.budget.total.finalStoredSedimentM3) < 1e-6);
  assert.ok(Math.abs(closedRes.budget.total.residualM3) < 1e-6);

  // Interior closed bowl in open mode: interior pit retains all sediment, zero export.
  const bowl = makeBowl(9, 9, 20, 20, 60);
  const bowlActive = new Uint8Array(81).fill(1);
  const bowlRes = evolve({
    nx: 9, ny: 9, dx: 20, dy: 20, bedrock: bowl, active: bowlActive,
    params: { enabled: true, years: 4000, steps: 16, K: 2e-5, m: 0.5, n: 1.0, settle: 0.02, boundary: 'open' }
  });
  assert.ok(bowlRes.budget.total.finalIncisedM3 > 0);
  assert.equal(bowlRes.budget.total.boundaryExportM3, 0);
  assert.ok(Math.abs(bowlRes.budget.total.finalIncisedM3 - bowlRes.budget.total.finalStoredSedimentM3) < 1e-6);
  assert.ok(Math.abs(bowlRes.budget.total.residualM3) < 1e-6);
});

test('large dt stays bounded via adaptive substeps and drop cap with no negative sediment', () => {
  const nx = 10;
  const ny = 5;
  const dx = 20;
  const dy = 20;
  const plane = makePlane(nx, ny, dx, 0.25, 400);
  const active = new Uint8Array(nx * ny).fill(1);

  const res = evolve({
    nx, ny, dx, dy, bedrock: plane, active,
    params: { enabled: true, years: 200000, steps: 2, K: 1e-4, m: 0.5, n: 1.0, settle: 0.05, boundary: 'open' }
  });

  assert.ok(res.budget.perStep[0].substeps > 1);
  for (let i = 0; i < plane.length; i++) {
    assert.ok(Number.isFinite(res.bedrock[i]));
    assert.ok(Number.isFinite(res.sediment[i]));
    assert.ok(res.sediment[i] >= 0);
    assert.ok(res.bedrock[i] <= plane[i]);
  }
  assert.ok(Math.abs(res.budget.total.residualM3) < 1e-5);
});

test('time-step (dt) refinement converges monotonically', () => {
  const nx = 12;
  const ny = 4;
  const dx = 25;
  const dy = 25;
  const plane = makePlane(nx, ny, dx, 0.06, 250);
  const active = new Uint8Array(nx * ny).fill(1);

  const run = (steps) => evolve({
    nx, ny, dx, dy, bedrock: plane, active,
    params: { enabled: true, years: 2000, steps, K: 2e-5, m: 0.5, n: 1.0, settle: 0.05, boundary: 'open' }
  });

  const rCoarse = run(2);
  const rMid = run(8);
  const rFine = run(32);

  const maxDiff = (a, b) => {
    let m = 0;
    for (let i = 0; i < a.length; i++) m = Math.max(m, Math.abs(a[i] - b[i]));
    return m;
  };

  const errCoarse = maxDiff(rCoarse.bedrock, rFine.bedrock);
  const errMid = maxDiff(rMid.bedrock, rFine.bedrock);
  assert.ok(errCoarse > 0);
  assert.ok(errMid < errCoarse);
});

test('grid (dx) refinement converges for both incised volume and settled sediment', () => {
  const Lx = 500;
  const ny = 3;
  const dy = 25;

  const runGrid = (nx) => {
    const dx = Lx / (nx - 1);
    const plane = makePlane(nx, ny, dx, 0.08, 300);
    const active = new Uint8Array(nx * ny).fill(1);
    return evolve({
      nx, ny, dx, dy, bedrock: plane, active,
      params: { enabled: true, years: 1500, steps: 15, K: 1e-5, m: 0.5, n: 1.0, settle: 0.05, boundary: 'open' }
    });
  };

  const g1 = runGrid(11);
  const g2 = runGrid(21);
  const g3 = runGrid(41);

  const dInc1 = Math.abs(g1.budget.total.finalIncisedM3 - g3.budget.total.finalIncisedM3);
  const dInc2 = Math.abs(g2.budget.total.finalIncisedM3 - g3.budget.total.finalIncisedM3);
  assert.ok(dInc2 < dInc1);

  const dSed1 = Math.abs(g1.budget.total.finalStoredSedimentM3 - g3.budget.total.finalStoredSedimentM3);
  const dSed2 = Math.abs(g2.budget.total.finalStoredSedimentM3 - g3.budget.total.finalStoredSedimentM3);
  assert.ok(dSed2 < dSed1);
});

test('active mask, non-mutation, determinism, and 01 contract params compatibility', () => {
  const nx = 6;
  const ny = 4;
  const plane = makePlane(nx, ny, 20, 0.08, 250);
  const planeCopy = new Float64Array(plane);
  const active = new Uint8Array(nx * ny).fill(1);
  active[0] = 0;
  active[nx * ny - 1] = 0;

  const proj = structure.validate(structure.defaults());
  const params = { ...proj.landscape, years: 1000, steps: 5 };

  const r1 = evolve({ nx, ny, dx: 20, dy: 20, bedrock: plane, active, params });
  const r2 = evolve({ nx, ny, dx: 20, dy: 20, bedrock: plane, active, params });

  // Input untouched.
  assert.deepEqual(plane, planeCopy);
  // Inactive cells untouched.
  assert.equal(r1.bedrock[0], plane[0]);
  assert.equal(r1.sediment[0], 0);
  assert.equal(r1.flow.area[0], 0);
  assert.equal(r1.bedrock[nx * ny - 1], plane[nx * ny - 1]);
  // Deterministic bit-for-bit equality.
  assert.deepEqual(r1.bedrock, r2.bedrock);
  assert.deepEqual(r1.sediment, r2.sediment);
  assert.deepEqual(r1.budget, r2.budget);
  assert.equal(DEFAULT_PARAMS.boundary, 'open');
});

test('invalid inputs throw descriptive Errors', () => {
  const validBedrock = new Float64Array(12).fill(100);
  const validActive = new Uint8Array(12).fill(1);

  assert.throws(() => evolve(null));
  assert.throws(() => evolve({ nx: 1, ny: 4, dx: 10, dy: 10, bedrock: new Float64Array(4), active: new Uint8Array(4) }));
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 0, dy: 10, bedrock: validBedrock, active: validActive }));
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: -5, bedrock: validBedrock, active: validActive }));
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: 10, bedrock: new Float64Array(10), active: validActive }));
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: 10, bedrock: validBedrock, active: new Uint8Array(5) }));

  const nanBed = new Float64Array(validBedrock);
  nanBed[3] = Number.NaN;
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: 10, bedrock: nanBed, active: validActive }));

  const infBed = new Float64Array(validBedrock);
  infBed[2] = Number.POSITIVE_INFINITY;
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: 10, bedrock: infBed, active: validActive }));

  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: 10, bedrock: validBedrock, active: validActive, params: { K: -1 } }));
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: 10, bedrock: validBedrock, active: validActive, params: { n: 0 } }));
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: 10, bedrock: validBedrock, active: validActive, params: { steps: 0 } }));
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: 10, bedrock: validBedrock, active: validActive, params: { settle: -0.1 } }));
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: 10, bedrock: validBedrock, active: validActive, params: { boundary: 'periodic' } }));
  assert.throws(() => evolve({ nx: 4, ny: 3, dx: 10, dy: 10, bedrock: validBedrock, active: validActive, params: { enabled: 'yes' } }));
});
