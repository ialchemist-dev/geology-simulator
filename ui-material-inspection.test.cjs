'use strict';

// Test the geometry shared by the WebGL and Canvas paths with a known voxel
// volume. No GPU or test-only export is shipped in the production script.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const original = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
const script = original.replace(/\n  init\(\);\n\}\)\(\);\s*$/, `
  render3D = () => { globalThis.renderCount++; };
  renderAllSections = () => { globalThis.sectionCount++; };
  globalThis.materialGeometry = { visitVisibleVoxelFaces, materialOffsets, materialKey, state, dom, init3DControls, renderMaterialControls };
})();`);
assert.notEqual(script, original);
function mockElement() {
  return {
    children: [], handlers: new Map(), style: {},
    get firstChild() { return this.children[0]; },
    removeChild(node) { this.children = this.children.filter(x => x !== node); },
    appendChild(node) { this.children.push(node); },
    addEventListener(type, cb) { this.handlers.set(type, cb); },
    setAttribute(key, value) { this[key] = value; }
  };
}
const context = {
  document: { getElementById: mockElement, createElement: mockElement }, renderCount: 0, sectionCount: 0
};
vm.runInNewContext(script, context, { filename: 'app.js' });
const { visitVisibleVoxelFaces, materialOffsets, materialKey } = context.materialGeometry;

function volumeModel(nx, ny, nz, cells, units) {
  return {
    extents: { nx, ny, nz, dx: 3, dy: 4, dz: 5, width: nx * 3, depth: ny * 4, height: nz * 5 },
    arrays: { volume: Uint16Array.from(cells), blocks: new Uint16Array(cells.length) },
    units,
    unitMap: new Map(units.map(unit => [unit.id, unit]))
  };
}

function readFaces(sol, cuts, view = {}, stride = 1, limit = 1000) {
  const faces = [];
  const stats = visitVisibleVoxelFaces(sol, cuts, Object.assign({ hiddenMaterials: new Set(), explode: 0 }, view), stride, limit,
    (id, _block, corners, indices) => {
      faces.push({ id, points: Array.from(indices, i => Array.from(corners[i])) });
    });
  assert.equal(faces.length, stats.count);
  return { faces, truncated: stats.truncated };
}

const units = [{id:0,name:'Air'}, {id:1,name:'Lower'}, {id:2,name:'Upper'}];
const base = volumeModel(2, 2, 2, [1, 1, 1, 1, 2, 2, 2, 2], units);

test('explosion exposes material interfaces and only translates each material vertically', () => {
  const cut = { ix: 1, iy: 1, iz: 1 };
  const assembled = readFaces(base, cut);
  const exploded = readFaces(base, cut, { explode: 0.5 });
  assert.equal(assembled.faces.length, 24);
  assert.equal(exploded.faces.length, 32);
  const offsets = materialOffsets(base, 0.5);
  assert.equal(offsets.get(1), -2.5);
  assert.equal(offsets.get(2), 2.5);
  const cap = (id, z) => exploded.faces.filter(f => f.id === id && f.points.every(p => p[2] === z));
  assert.equal(cap(1, 2.5).length, 4, 'lower now has a distinct top');
  assert.equal(cap(2, 7.5).length, 4, 'upper now has a distinct bottom');
  const explodedRestored = new Set(exploded.faces.map(f => JSON.stringify(
    [f.id, f.points.map(([x,y,z]) => [x,y,z - offsets.get(f.id)])]
  )));
  assert.ok(assembled.faces.every(f => explodedRestored.has(JSON.stringify([f.id, f.points]))));
});

test('all three cut bounds apply before material translation and hidden units produce no faces', () => {
  const cut = { ix: 0, iy: 0, iz: 0 };
  const known = Array.from(base.arrays.volume);
  const exploded = readFaces(base, cut, { explode: 1 }).faces;
  assert.equal(exploded.length, 6);
  const offset = materialOffsets(base, 1).get(1);
  for (const { id, points } of exploded) {
    assert.equal(id, 1);
    for (const [x, y, z] of points) {
      assert.ok(x >= 0 && x <= 3);
      assert.ok(y >= 0 && y <= 4);
      assert.ok(z - offset >= 0 && z - offset <= 5);
    }
  }
  const view = { explode: 1, hiddenMaterials: new Set([materialKey(units[2])]) };
  const visible = readFaces(base, { ix: 0, iy: 0, iz: 1 }, view).faces;
  assert.equal(visible.length, 6);
  assert.deepEqual(visible, exploded, 'hidden physical interfaces do not leave ghost caps');
  assert.equal(readFaces(base, cut, { hiddenMaterials: new Set([materialKey(units[1])]) }).faces.length, 0);
  assert.deepEqual(Array.from(base.arrays.volume), known);
});

test('basement and sediment rank at the ends and hidden material keeps spacing stable', () => {
  const special = [{ id: 65535, name: 'Sediment' }, units[2], { id: 65534, name: 'Basement' }, units[1]];
  const sol = volumeModel(1, 1, 4, [65534, 1, 2, 65535], special);
  const offsets = materialOffsets(sol, 1);
  assert.deepEqual(Array.from(offsets.keys()), [65534, 1, 2, 65535]);
  const cut = { ix: 0, iy: 0, iz: 3 };
  const mask = new Set([materialKey(units[2])]);
  const fullById = readFaces(sol, cut, { explode: 1 }).faces.filter(face => face.id !== 2);
  assert.deepEqual(readFaces(sol, cut, { explode: 1, hiddenMaterials: mask }).faces, fullById);
});

test('coarsening terminates exactly on an odd cut and marks intentional face caps', () => {
  const sample = volumeModel(5, 1, 1, [1, 1, 2, 1, 1], units);
  const cut = { ix: 2, iy: 0, iz: 0 };
  const { faces } = readFaces(sample, cut, {}, 2);
  assert.equal(Math.max(...faces.flatMap(f => f.points.map(p => p[0]))), 9);
  assert.equal(faces.filter(f => f.id === 2 && f.points.every(p => p[0] === 9)).length, 1);
  const hidden = readFaces(sample, cut, { hiddenMaterials: new Set([materialKey(units[2])]) }, 2);
  assert.equal(Math.max(...hidden.faces.flatMap(f => f.points.map(p => p[0]))), 6);
  const limited = readFaces(sample, cut, {}, 2, 2);
  assert.equal(limited.faces.length, 2);
  assert.equal(limited.truncated, true);
});


test('material controls redraw only the inspection view and preserve edited project and solved payload', () => {
  const { state, dom, init3DControls, renderMaterialControls } = context.materialGeometry;
  state.project = { layers: units };
  state.solution = base;
  state.status = 'solved';
  state.solvedSignature = JSON.stringify(state.project);
  state.cuts = { ix: 1, iy: 1, iz: 1 };
  const previousProject = state.project;
  const previousPayload = state.solution;
  init3DControls();
  renderMaterialControls();
  dom.rngExplode.value = '55';
  dom.rngExplode.handlers.get('input')();
  assert.equal(state.view.explode, 0.55);
  const checkbox = dom.materialControls.children[1].children[0];
  checkbox.checked = false;
  checkbox.handlers.get('change')();
  assert.ok(state.view.hiddenMaterials.has(materialKey(units[2])));
  assert.equal(state.meshDirty, true);
  assert.equal(context.renderCount, 2);
  assert.equal(context.sectionCount, 0);
  assert.equal(state.project, previousProject);
  assert.equal(state.solution, previousPayload);
  assert.equal(state.status, 'solved');
  assert.equal(state.solvedSignature, JSON.stringify(previousProject));
  assert.deepEqual(state.cuts, { ix: 1, iy: 1, iz: 1 });
  dom.btnResetMaterials.handlers.get('click')();
  assert.equal(state.view.explode, 0);
  assert.equal(state.view.hiddenMaterials.size, 0);
  assert.equal(context.renderCount, 3);
});
