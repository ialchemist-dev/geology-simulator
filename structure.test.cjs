'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const S = require('./structure.cjs');

function baseProject(events = []) {
  return {
    version: 1,
    name: 'Test Project',
    domain: { width: 1000, depth: 600, zMin: 0, zMax: 600, nx: 20, ny: 12, nz: 12 },
    layers: [
      { name: 'UnitA', color: '#aa5522', thickness: 100 },
      { name: 'UnitB', color: '#2255aa', thickness: 100 }
    ],
    base: { points: [{ x: 0, z: 200 }, { x: 1000, z: 200 }], strikeSlope: 0 },
    events,
    landscape: { enabled: false, years: 0, steps: 1, K: 0, m: 0.5, n: 1.0, settle: 0 }
  };
}

function det3(m) {
  return (
    m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) -
    m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) +
    m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
  );
}

function numericJacobianDet(fn, x, y, z, h = 1e-4) {
  const px1 = fn(x + h, y, z), px0 = fn(x - h, y, z);
  const py1 = fn(x, y + h, z), py0 = fn(x, y - h, z);
  const pz1 = fn(x, y, z + h), pz0 = fn(x, y, z - h);
  const inv2h = 1 / (2 * h);
  return det3([
    [(px1.x - px0.x) * inv2h, (py1.x - py0.x) * inv2h, (pz1.x - pz0.x) * inv2h],
    [(px1.y - px0.y) * inv2h, (py1.y - py0.y) * inv2h, (pz1.y - pz0.y) * inv2h],
    [(px1.z - px0.z) * inv2h, (py1.z - py0.z) * inv2h, (pz1.z - pz0.z) * inv2h]
  ]);
}

test('numeric known planar fault geometry and strike slope', () => {
  // 45 deg dip to +x: F(z) = 500 - (z - 300) = 800 - z; strikeSlope = 0.2 shifts x by 0.2*(y-300).
  const proj = baseProject([{
    type: 'planarFault', name: 'P45', x0: 500, z0: 300, dipDeg: 45, dipDir: 1,
    strikeSlope: 0.2, throw: 50, dragWidth: 0, yCenter: 300, strikeLength: 0
  }]);
  const sample = S.makeSampler(proj);

  // At y=300, fault at z=250 is x=550. Footwall x=200 unmoved: base=200, U1=[200,300), U2=[300,400).
  assert.deepEqual(sample(200, 300, 190), { id: S.BASEMENT_ID, block: 0 });
  assert.deepEqual(sample(200, 300, 250), { id: 1, block: 0 });
  assert.deepEqual(sample(200, 300, 350), { id: 2, block: 0 });
  assert.deepEqual(sample(200, 300, 410), { id: S.AIR_ID, block: 0 });

  // Hanging wall x=800 shifted up by +50: base=250, U1=[250,350), U2=[350,450).
  assert.deepEqual(sample(800, 300, 240), { id: S.BASEMENT_ID, block: 1 });
  assert.deepEqual(sample(800, 300, 260), { id: 1, block: 1 });
  assert.deepEqual(sample(800, 300, 360), { id: 2, block: 1 });
  assert.deepEqual(sample(800, 300, 460), { id: S.AIR_ID, block: 1 });

  // At y=500, strikeTerm = 0.2*(200) = +40, so fault at z=300 is at x=540.
  assert.equal(sample(535, 500, 300).block, 0);
  assert.equal(sample(545, 500, 300).block, 1);
});

test('asymmetric side invariance for both dipDir = +1 and dipDir = -1', () => {
  for (const dipDir of [1, -1]) {
    const proj = baseProject([{
      type: 'planarFault', name: 'Asym', x0: 500, z0: 300, dipDeg: 60, dipDir,
      strikeSlope: 0, throw: -80, dragWidth: 250, yCenter: 300, strikeLength: 0
    }]);
    // Footwall point: dipDir * (x - 500) < 0 at z=300
    const xFw = dipDir === 1 ? 200 : 800;
    const xHw = dipDir === 1 ? 800 : 200;
    const fw = S.forwardPoint(proj, xFw, 300, 300);
    assert.equal(fw.x, xFw);
    assert.equal(fw.y, 300);
    assert.equal(fw.z, 300);
    assert.equal(fw.block, 0);

    const hw = S.forwardPoint(proj, xHw, 300, 300);
    assert.equal(hw.block, 1);
    assert.ok(hw.z < 300, 'normal fault hanging wall must drop');
  }
});

test('exact inverse (pullback o forward = id and forward o pullback = id)', () => {
  const proj = S.defaults();
  // Enable strikeLength taper on one event to test full feature set
  proj.events[2].strikeLength = 1000;
  const pts = [
    [150, 200, 120], [500, 600, 450], [950, 900, 700],
    [1400, 300, 500], [1750, 600, 80], [1850, 1100, 850]
  ];
  for (const [x, y, z] of pts) {
    const fwd = S.forwardPoint(proj, x, y, z);
    const back = S.pullbackPoint(proj, fwd.x, fwd.y, fwd.z);
    assert.ok(Math.abs(back.x - x) < 1e-9, `x roundtrip err=${Math.abs(back.x - x)}`);
    assert.ok(Math.abs(back.y - y) < 1e-9);
    assert.ok(Math.abs(back.z - z) < 1e-9, `z roundtrip err=${Math.abs(back.z - z)}`);

    const pb = S.pullbackPoint(proj, x, y, z);
    const fw2 = S.forwardPoint(proj, pb.x, pb.y, pb.z);
    assert.ok(Math.abs(fw2.x - x) < 1e-9);
    assert.ok(Math.abs(fw2.y - y) < 1e-9);
    assert.ok(Math.abs(fw2.z - z) < 1e-9);
  }
});

test('finite-difference Jacobian determinant equals 1 away from fault surfaces', () => {
  const proj = S.defaults();
  proj.events[1].dragWidth = 400;
  proj.events[1].strikeLength = 1100;
  proj.events[2].strikeLength = 1100;
  const smoothPts = [
    [120, 300, 250],   // footwall of both faults
    [900, 600, 500],   // between planar and listric faults
    [1600, 550, 650],  // hanging wall of listric above detachment
    [1850, 550, 40]    // below detachment continuation
  ];
  for (const [x, y, z] of smoothPts) {
    const detF = numericJacobianDet((a, b, c) => S.forwardPoint(proj, a, b, c), x, y, z);
    const detP = numericJacobianDet((a, b, c) => S.pullbackPoint(proj, a, b, c), x, y, z);
    assert.ok(Math.abs(detF - 1) < 1e-6, `forward det=${detF} at (${x},${y},${z})`);
    assert.ok(Math.abs(detP - 1) < 1e-6, `pullback det=${detP} at (${x},${y},${z})`);
  }
});

test('listric fault dip curve flattens toward horizontal as z deepens', () => {
  const ev = {
    type: 'listricFault', name: 'L', x0: 400, z0: 800, zDetachment: 100,
    surfaceDipDeg: 60, minDipDeg: 10, dipDir: 1, strikeSlope: 0,
    throw: -100, dragWidth: 0, yCenter: 300, strikeLength: 0
  };
  const c = S.compileEvent(ev, 300);
  const dipAt = (z) => {
    const h = 1e-3;
    const dFdz = (S.evalFaultX(c, z + h) - S.evalFaultX(c, z - h)) / (2 * h);
    // z upwards: tan(dip) = |dz/dx| = 1 / |dF/dz|
    return Math.atan(1 / Math.abs(dFdz)) * (180 / Math.PI);
  };
  const dTop = dipAt(800);
  const dMid = dipAt(450);
  const dLow = dipAt(200);
  const dDet = dipAt(100.01);
  const dBelow = dipAt(50);

  assert.ok(Math.abs(dTop - 60) < 1e-3, `surface dip=${dTop}`);
  assert.ok(dTop > dMid && dMid > dLow && dLow > dDet, `dip must decrease with depth: ${dTop}, ${dMid}, ${dLow}, ${dDet}`);
  assert.ok(Math.abs(dDet - 10) < 0.05, `detachment dip=${dDet}`);
  assert.ok(Math.abs(dBelow - 10) < 1e-3, `continuation dip=${dBelow}`);
  assert.ok(Number.isFinite(S.evalFaultX(c, -200)));
});

test('analytic fold vertical-shear displacement matches closed form', () => {
  const ev = {
    type: 'fold', name: 'F1', x0: 500, amplitude: 60, wavelength: 400,
    phase: 0.4, strikeSlope: 0.1, envelopeWidth: 300, yCenter: 300, strikeLength: 0
  };
  const proj = baseProject([ev]);
  const x = 620, y = 400, z = 250;
  const u = x - (500 + 0.1 * (y - 300));
  const expectedDz = 60 * Math.cos((2 * Math.PI * u) / 400 + 0.4) * Math.exp(-((u / 300) ** 2));
  const fwd = S.forwardPoint(proj, x, y, z);
  assert.equal(fwd.x, x);
  assert.equal(fwd.y, y);
  assert.ok(Math.abs((fwd.z - z) - expectedDz) < 1e-12);

  // Basal contact (z=200) moves to 200 + expectedDz
  const sample = S.makeSampler(proj);
  assert.equal(sample(x, y, 200 + expectedDz - 0.5).id, S.BASEMENT_ID);
  assert.equal(sample(x, y, 200 + expectedDz + 0.5).id, 1);
});

test('defaults cover all units/blocks and real edits change outcomes without mutating input', () => {
  const raw = S.defaults();
  const snapshot = JSON.stringify(raw);
  const cfg = S.validate(raw);
  assert.equal(JSON.stringify(raw), snapshot, 'validate must have no side effects');

  const sampleA = S.makeSampler(cfg);
  const ids = new Set();
  const blocks = new Set();
  for (let ix = 0; ix < 16; ix++) {
    for (let iz = 0; iz < 16; iz++) {
      const r = sampleA((ix + 0.5) * (cfg.domain.width / 16), 600, (iz + 0.5) * (cfg.domain.zMax / 16));
      ids.add(r.id);
      blocks.add(r.block);
    }
  }
  assert.ok(ids.has(S.AIR_ID) && ids.has(S.BASEMENT_ID), 'defaults must include air and basement');
  for (let i = 1; i <= cfg.layers.length; i++) assert.ok(ids.has(i), `defaults missing layer ${i}`);
  assert.ok(blocks.size >= 3, `defaults must exhibit multiple fault blocks, got ${blocks.size}`);

  // Edit fault throw and verify voxel IDs actually change
  const edited = S.defaults();
  edited.events[1].throw = -140;
  const sampleB = S.makeSampler(edited);
  let diffs = 0;
  for (let ix = 0; ix < 16; ix++) {
    for (let iz = 0; iz < 16; iz++) {
      const x = (ix + 0.5) * (cfg.domain.width / 16);
      const z = (iz + 0.5) * (cfg.domain.zMax / 16);
      if (sampleA(x, 600, z).id !== sampleB(x, 600, z).id) diffs++;
    }
  }
  assert.ok(diffs > 10, `expected real edit to change volume samples, diffs=${diffs}`);
});

test('validate rejects singular, nonphysical, and malformed configurations', () => {
  const badCases = [
    (p) => { p.version = 2; },
    (p) => { p.domain.zMin = 1000; p.domain.zMax = 500; },
    (p) => { p.domain.nx = 1; },
    (p) => { p.layers = []; },
    (p) => { p.layers[0].thickness = 0; },
    (p) => { p.base.points = [{ x: 500, z: 100 }, { x: 500, z: 120 }]; },
    (p) => { p.events = Array.from({ length: 13 }, () => ({ ...p.events[0] })); },
    (p) => { p.events[1].dipDeg = 90; },
    (p) => { p.events[1].dipDir = 0; },
    (p) => { p.events[2].z0 = p.events[2].zDetachment; },
    (p) => { p.events[2].minDipDeg = p.events[2].surfaceDipDeg; },
    (p) => { p.events[0].wavelength = -10; },
    (p) => { p.events[1].throw = Number.NaN; },
    (p) => { p.landscape.steps = 0; }
  ];
  for (const mutate of badCases) {
    const p = S.defaults();
    mutate(p);
    assert.throws(() => S.validate(p));
  }
});
