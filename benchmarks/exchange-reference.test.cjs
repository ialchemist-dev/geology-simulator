'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { solve, serializeSolution } = require('../model.cjs');
const { parseVtk, sample } = require('./verify-vtk.cjs');

// Execute the unchanged exporter bodies in a small Node VM. Synthetic project
// state is the real solver's output; triggerDownload only captures Blob bytes.
// This is a code-path regression, not a browser download or import test.
const source = fs.readFileSync(path.join(__dirname, '..', 'app.js'), 'utf8');
function appFunction(name) {
  const match = source.match(new RegExp('^  function ' + name + '\\([^\\n]*?\\) \\{\\n[\\s\\S]*?^  \\}', 'm'));
  assert.ok(match, 'App serializer declaration changed: ' + name);
  return match[0];
}
function capture(state, operation) {
  const sent = [];
  const context = vm.createContext({
    state, Blob,
    triggerDownload(filename, blob) { sent.push({ filename, blob }); }
  });
  vm.runInContext([
    'safeFilename', 'canExportFull', 'saveProjectJson', 'exportVtkStructuredPoints'
  ].map(appFunction).join('\n') + '\n' + operation + '();', context);
  return sent;
}

function reference(throwM = -35) {
  return {
    version: 1, name: 'Oblique VTK fixture',
    domain: { width: 400, depth: 160, zMin: -20, zMax: 400, nx: 10, ny: 8, nz: 20 },
    layers: [
      { name: 'Lower', color: '#aa5522', thickness: 60 },
      { name: 'Upper', color: '#2255aa', thickness: 80 }
    ],
    base: { points: [{ x: 0, z: 180 }, { x: 400, z: 180 }], strikeSlope: 0 },
    events: [{ type: 'planarFault', name: 'P45', x0: 180.25, z0: 200, dipDeg: 45, dipDir: 1,
      strikeSlope: 0.25, throw: throwM, dragWidth: 0, yCenter: 80, strikeLength: 0 }],
    landscape: { enabled: false, years: 0, steps: 1, K: 0, m: 0.5, n: 1, settle: 0, boundary: 'open' }
  };
}
function exportState(solution) {
  return { project: solution.project, solution, status: 'solved', displayedStage: { full: true },
    solvedSignature: JSON.stringify(solution.project) };
}

test('actual app VTK serializer emits centered SI coordinates and all 1,600 x-fast material and fault-block samples', async () => {
  const sol = solve(reference());
  const [packet] = capture(exportState(sol), 'exportVtkStructuredPoints');
  assert.match(packet.filename, /volume\.vtk$/);
  const parsed = parseVtk(await packet.blob.text());
  assert.deepEqual(parsed.dimensions, [10, 8, 20]);
  assert.deepEqual(parsed.origin, [20, 10, -9.5]);
  assert.deepEqual(parsed.spacing, [40, 20, 21]);
  assert.equal(parsed.count, 1600);
  // Independent plane/contact oracle. The quarter-meter intercept keeps samples off the exact fault plane. Do not compare the serializer with itself.
  for (let iz = 0; iz < 20; iz++) for (let iy = 0; iy < 8; iy++) for (let ix = 0; ix < 10; ix++) {
    const x = 20 + ix * 40, y = 10 + iy * 20, z = -9.5 + iz * 21;
    const hw = x + z > 380.25 + (y - 80) / 4;
    const [base, contact, roof] = hw ? [145, 205, 285] : [180, 240, 320];
    const expectedId = z < base ? 65534 : z < contact ? 1 : z < roof ? 2 : 0;
    const got = sample(parsed, ix, iy, iz);
    assert.deepEqual(got.coordinate, [x, y, z]);
    assert.equal(got.index, ix + 10 * iy + 80 * iz);
    assert.equal(got.materialId, expectedId, `material at ${x},${y},${z}`);
    assert.equal(got.faultBlock, Number(hw), `fault block at ${x},${y},${z}`);
  }
  assert.throws(() => sample(parsed, 10, 0, 0), /outside grid/);
});

test('project JSON captured from the app re-solves to byte-identical canonical arrays and VTK', async () => {
  const sol = solve(reference(-75));
  const [file] = capture(exportState(sol), 'saveProjectJson');
  assert.match(file.filename, /project\.json$/);
  const projectBytes = await file.blob.text();
  const restored = JSON.parse(projectBytes);
  assert.equal(restored.events[0].throw, -75);
  assert.deepEqual(restored, sol.project);
  const rerun = solve(restored);
  const a = serializeSolution(sol);
  const b = serializeSolution(rerun);
  assert.deepEqual(b.arrays, a.arrays, 'canonical little-endian material, block, and surface arrays');
  assert.equal(JSON.stringify(rerun.project, null, 2), projectBytes);
  const [before] = capture(exportState(sol), 'exportVtkStructuredPoints');
  const [after] = capture(exportState(rerun), 'exportVtkStructuredPoints');
  assert.equal(await after.blob.text(), await before.blob.text());
});

test('actual full-export gate rejects stale, edited and staged snapshots', () => {
  const sol = solve(reference());
  const state = exportState(sol);
  assert.equal(capture({ ...state, status: 'stale' }, 'exportVtkStructuredPoints').length, 0);
  assert.equal(capture({ ...state, displayedStage: { full: false } }, 'exportVtkStructuredPoints').length, 0);
  assert.equal(capture({ ...state, project: { ...sol.project, name: 'Edited' } }, 'exportVtkStructuredPoints').length, 0);
  assert.equal(capture(state, 'exportVtkStructuredPoints').length, 1);
});

test('independent parser rejects missing samples and inconsistent physical headers', async () => {
  const [file] = capture(exportState(solve(reference())), 'exportVtkStructuredPoints');
  const text = await file.blob.text();
  assert.throws(() => parseVtk(text.replace('POINT_DATA 1600', 'POINT_DATA 1599')), /DIMENSIONS product/);
  assert.throws(() => parseVtk(text.replace('SPACING 40 20 21', 'SPACING 40 0 21')), /SPACING/);
  assert.throws(() => parseVtk(text.replace(/\d+\s*$/, '')), /missing fault_block sample/);
});
