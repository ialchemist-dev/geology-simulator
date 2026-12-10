'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { solve, sampleNearest, createExactSampler } = require('../model.cjs');

// Fixed meter-scale fixture; no values or IDs derived from the implementation.
function fixture(throwM = -35, zMax = 400) {
  return {
    version: 1,
    name: 'P45 oblique-strike reference',
    domain: { width: 400, depth: 160, zMin: 0, zMax, nx: 10, ny: 8, nz: 20 },
    layers: [
      { name: 'Lower', color: '#aa5522', thickness: 60 },
      { name: 'Upper', color: '#2255aa', thickness: 80 }
    ],
    base: { points: [{ x: 0, z: 180 }, { x: 400, z: 180 }], strikeSlope: 0 },
    events: [{
      type: 'planarFault', name: 'P45', x0: 180, z0: 200, dipDeg: 45, dipDir: 1,
      strikeSlope: 0.25, throw: throwM, dragWidth: 0, yCenter: 80, strikeLength: 0
    }],
    landscape: { enabled: false, years: 0, steps: 1, K: 0, m: 0.5, n: 1, settle: 0 }
  };
}

// At 45°, the signed plane equation is x+z = 380 + (y-80)/4.
// Independently classify points by this equation, then by precomputed contacts.
function expected(x, y, z, edited = false) {
  const hw = x + z > 380 + (y - 80) / 4;
  const [base, contact, roof] = !hw ? [180, 240, 320] : edited ? [105, 165, 245] : [145, 205, 285];
  return [z < base ? 65534 : z < contact ? 1 : z < roof ? 2 : 0, hw ? 1 : 0];
}

test('45° fault: intersecting marker moves 35 m down and 35 m east on the hanging wall only', () => {
  const exact = createExactSampler(fixture());
  const h = exact.forward(300, 80, 240);
  const f = exact.forward(60, 80, 240);
  assert.ok(Math.abs(h.x - 335) < 1e-9);
  assert.equal(h.y, 80);
  assert.equal(h.z, 205);
  assert.deepEqual([f.x, f.y, f.z], [60, 80, 240]);
  for (const [x, y, z, id, block] of [
    [60, 80, 239.5, 1, 0], [60, 80, 240.5, 2, 0],
    [335, 80, 204.5, 1, 1], [335, 80, 205.5, 2, 1],
    // At x+z=380, y=40 is 10 m inside hanging wall; y=120 is 10 m inside footwall.
    [140, 40, 240, 2, 1], [140, 120, 240, 2, 0]
  ]) {
    const a = exact.sample(x, y, z);
    assert.deepEqual([a.id, a.block], [id, block], `at ${x},${y},${z}`);
  }
});

test('solved x-fast voxel grids match an independent oracle before and after editing throw', () => {
  const project = fixture();
  const original = solve(project);
  project.events[0].throw = -75;
  const edited = solve(project);
  const db = edited.arrays;
  const ob = original.arrays;
  let changed = 0;
  for (let iz = 0; iz < 20; iz++) for (let iy = 0; iy < 8; iy++) for (let ix = 0; ix < 10; ix++) {
    const k = ix + 10 * (iy + 8 * iz);
    const x = 20 + 40 * ix, y = 10 + 20 * iy, z = 10 + 20 * iz;
    const first = expected(x, y, z);
    const next = expected(x, y, z, true);
    assert.deepEqual([ob.volume[k], ob.blocks[k]], first, `baseline voxel ${ix},${iy},${iz}`);
    assert.deepEqual([db.volume[k], db.blocks[k]], next, `edited voxel ${ix},${iy},${iz}`);
    if (ob.volume[k] !== db.volume[k]) changed++;
  }
  assert.equal(original.project.events[0].throw, -35, 'previous solution remains an immutable snapshot of the input');
  // Count the hanging-wall centers in swept slabs [105,145), [165,205), [245,285).
  assert.equal(changed, 56 + 80 + 112);
  const picked = sampleNearest(edited, 380, 70, 180);
  assert.deepEqual([picked.inBounds, picked.id, picked.block, picked.center.z], [true, 2, 1, 190]);
});

test('clipped roof is flagged independently of the modeled contact and bounds are enforced', () => {
  const full = solve(fixture());
  const truncated = solve(fixture(-35, 250));
  const fwCol = 0 + 10 * 3;
  const hwCol = 9 + 10 * 3;
  // Complete roofs in the two far-field columns, within declared bisection interval.
  const tol = full.gridCoarseness.surfaceBisectPrecisionM + 1e-9;
  assert.ok(Math.abs(full.arrays.initialSurface[fwCol] - 320) <= tol);
  assert.ok(Math.abs(full.arrays.initialSurface[hwCol] - 285) <= tol);
  assert.equal(full.metadata.clipping.roofTouchedColumns, 0);
  assert.equal(truncated.metadata.clipping.roofTouchedColumns, 80);
  for (let i = 0; i < 80; i++) {
    assert.equal(truncated.arrays.initialSurface[i], 250);
    assert.equal(truncated.arrays.surfaceFlags[i] & 2, 2, `core roof flag column ${i}`);
  }
  assert.equal(sampleNearest(truncated, 380, 70, 250).inBounds, true);
  assert.equal(sampleNearest(truncated, 380, 70, 250.001).inBounds, false);
});
