'use strict';

const assert = require('node:assert/strict');
const { test } = require('node:test');
const { createHash } = require('node:crypto');
const { defaults, validate, makeSampler, forwardPoint, pullbackPoint } = require('./structure.cjs');

const EPS = 1e-9;
function near(actual, expected) {
  assert.ok(Math.abs(actual - expected) <= EPS, `${actual} != ${expected}`);
}

const planar = { type: 'planarFault', name: 'shear', x0: 800, z0: 650, dipDeg: 45, dipDir: 1, strikeSlope: 0.075, throw: 99 };
const listric = { type: 'listricFault', name: 'curve', x0: 800, z0: 650, zDetachment: 300, surfaceDipDeg: 60, minDipDeg: 20, dipDir: -1, strikeSlope: 0.075, throw: 99 };
const knots = [{ y: 100, throw: 22 }, { y: 400, throw: -14 }, { y: 900, throw: 10 }];
function fixture(event, extras = {}) {
  const p = defaults();
  p.events = [{ ...event, throwProfile: structuredClone(knots), ...extras }];
  return p;
}

// Straight 45° or independently integrated listric cotangent profile.
function face(p, z, y) {
  const event = p.events[0];
  const { x0, z0, zDetachment, dipDir, strikeSlope } = event;
  const shift = strikeSlope * (y - p.domain.depth / 2);
  if (event.type === 'planarFault') {
    return (x0 - dipDir * (1 / Math.tan(Math.PI / 4)) * (z - z0)) + shift;
  }
  const topCot = 1 / Math.tan(Math.PI / 3);
  const deepCot = 1 / Math.tan(Math.PI / 9);
  const height = z0 - zDetachment;
  const a = height / ((deepCot / topCot) ** 2 - 1);
  const total = 2 * topCot * Math.sqrt(height + a);
  const integrateTo = depth => total * (Math.sqrt(height + a) - Math.sqrt(depth + a));
  const h = z - zDetachment;
  return (x0 + dipDir * (h < 0 ? integrateTo(0) - deepCot * h : integrateTo(h))) + shift;
}

for (const event of [planar, listric]) {
  test(`${event.type}: signed knots, physical y, interpolation, extrapolation and exact block inverse`, () => {
    const p = fixture(event);
    const sample = makeSampler(p);
    const undisturbed = makeSampler({ ...p, events: [] });
    // Listric points straddle the detachment during both normal and reverse motion.
    for (const [y, dz] of [[0, 22], [100, 22], [250, 4], [400, -14], [650, -2], [900, 10], [1200, 10]]) {
      const z = 305;
      const wall = face(p, z, y);
      const x = wall + 60 * event.dipDir;
      const moved = forwardPoint(p, x, y, z);
      near(moved.z, z + dz);
      near(moved.x, face(p, z + dz, y) + 60 * event.dipDir);
      assert.equal(moved.y, y);
      assert.equal(moved.block, 1);
      const inverse = pullbackPoint(p, moved.x, y, moved.z);
      near(inverse.x, x);
      near(inverse.z, z);
      assert.equal(inverse.block, 1);
      assert.deepEqual(sample(moved.x, y, moved.z), { id: undisturbed(x, y, z).id, block: 1 });
      const stable = wall - 60 * event.dipDir;
      const expected = { x: stable, y, z, block: 0 };
      assert.deepEqual(forwardPoint(p, stable, y, z), expected);
      assert.deepEqual(pullbackPoint(p, stable, y, z), expected);
    }
  });
}

test('modeled fault face is exactly stationary under a profile, with either dip direction', () => {
  for (const p of [fixture(planar), fixture(listric)]) {
    // At z0 the face x coordinate is x0 exactly before adding the strike shift.
    for (const y of [100, 250, 400, 650, 900]) {
      const { x0, z0: z, strikeSlope, dipDir } = p.events[0];
      const x = x0 + strikeSlope * (y - p.domain.depth / 2);
      const expected = { x, y, z, block: 0 };
      assert.deepEqual(forwardPoint(p, x, y, z), expected);
      assert.deepEqual(pullbackPoint(p, x, y, z), expected);
      assert.equal(makeSampler(p)(x, y, z).block, 0);
      assert.equal(forwardPoint(p, x + dipDir * 1e-6, y, z).block, 1);
      assert.equal(forwardPoint(p, x - dipDir * 1e-6, y, z).block, 0);
    }
  }
});

test('profile replaces scalar value but still combines with the strike and drag tapers', () => {
  const p = fixture(planar, { yCenter: 250, strikeLength: 600, dragWidth: 50 });
  const z = 550;
  const y = 400;
  const x = face(p, z, y) + 50;
  const moved = forwardPoint(p, x, y, z);
  near(moved.z, z - 14 * 0.5 * Math.exp(-1));
  near(pullbackPoint(p, moved.x, y, moved.z).x, x);
  near(pullbackPoint(p, moved.x, y, moved.z).z, z);
  const endpoint = 550;
  const endX = face(p, z, endpoint) + 50;
  assert.deepEqual(forwardPoint(p, endX, endpoint, z), { x: endX, y: endpoint, z, block: 1 });
  const zero = fixture(planar, { throwProfile: [{ y: 100, throw: -20 }, { y: 400, throw: 20 }] });
  assert.deepEqual(forwardPoint(zero, face(zero, z, 250) + 50, 250, z),
    { x: face(zero, z, 250) + 50, y: 250, z, block: 1 });
});

test('profile validation rejects malformed and out-of-extent data and preserves normalized knots', () => {
  const p = fixture(planar);
  const v = validate(p);
  assert.deepEqual(v.events[0].throwProfile, knots);
  assert.notEqual(v.events[0].throwProfile, p.events[0].throwProfile);
  assert.notEqual(v.events[0].throwProfile[0], p.events[0].throwProfile[0]);
  assert.deepEqual(validate(JSON.parse(JSON.stringify(v))), v);
  const a = { y: 0, throw: -1000 };
  const b = { y: 1200, throw: 1000 };
  assert.doesNotThrow(() => validate(fixture(planar, { throwProfile: [a, b] })));
  for (const invalid of [null, [], [a], [a, a], [b, a], [a, { y: -1, throw: 0 }],
    [a, { y: 1201, throw: 0 }], [a, { y: Infinity, throw: 0 }], [a, { y: 1, throw: Infinity }],
    [a, { y: 1, throw: -1001 }], [a, { y: 1, throw: '1' }], [a, , b], [a, null],
    Array.from({ length: 129 }, (_, y) => ({ y, throw: 0 }))]) {
    assert.throws(() => validate(fixture(planar, { throwProfile: invalid })), /throwProfile/);
  }
  const fold = defaults().events[0];
  assert.throws(() => validate(fixture(fold)), /throwProfile is only supported on faults/);
});

function legacyDigest(kernel, roundCoordinates = true) {
  // Round the portable CI fixture below floating-point differences between V8
  // builds; an exact unrounded comparison against the parent was run locally.
  function pack({ x, y, z, block }) {
    return roundCoordinates ? [x.toFixed(8), y.toFixed(8), z.toFixed(8), block] : [x, y, z, block];
  }
  const cfg = kernel.defaults();
  const sample = kernel.makeSampler(cfg);
  const pieces = [JSON.stringify(kernel.validate(cfg))];
  for (const x of [0, 529, 899.25, 1250, 1820.75, 2000]) {
    for (const y of [0, 3.25, 600, 1199.75, 1200]) {
      for (const z of [0, 119.5, 215, 580.75, 800, 1000]) {
        const fwd = kernel.forwardPoint(cfg, x, y, z);
        pieces.push(JSON.stringify([sample(x, y, z), pack(fwd), pack(kernel.pullbackPoint(cfg, fwd.x, fwd.y, fwd.z))]));
      }
    }
  }
  return createHash('sha256').update(pieces.join('\n')).digest('hex');
}

test('no-profile coordinates, labels and normalization match the pinned legacy fixture', () => {
  assert.equal(legacyDigest({ defaults, makeSampler, validate, forwardPoint, pullbackPoint }), '5dd16265d4d684dda159113f342c19a1c0bcaa71d54adb01e81b3dde28c56470');
});
