'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { defaults, validate } = require('./structure.cjs');
const { startServer } = require('./server.cjs');

function node(tag) {
  const ctx = new Proxy({}, { get(target, key) { return target[key] || (() => {}); } });
  return {
    tag, children: [], attrs: {}, handlers: {},
    classList: { toggle() {} },
    get firstChild() { return this.children[0]; },
    removeChild(child) { this.children = this.children.filter(c => c !== child); },
    appendChild(child) { this.children.push(child); },
    addEventListener(name, fn) { this.handlers[name] = fn; },
    setAttribute(name, value) {
      this.attrs[name] = value;
      if (name === 'width' || name === 'height') this[name] = Number(value);
    },
    focus() { this.focused = true; },
    getContext() { return ctx; },
    getBoundingClientRect() { return { left: 0, top: 0, width: this.width, height: this.height }; },
    setPointerCapture(id) { this.capture = id; },
    hasPointerCapture(id) { return this.capture === id; },
    releasePointerCapture() { this.capture = null; },
    fire(name, e = {}) { return this.handlers[name]?.(e); }
  };
}

function mount(project, fetch = () => { throw Error('No fetch expected'); }) {
  const asset = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const script = asset.replace(/\n  init\(\);\n\}\)\(\);\s*$/, `
  markEdited = () => { state.status = 'stale'; globalThis.edits++; };
  clearError = () => { globalThis.error = null; };
  showError = (code, text) => { globalThis.error = { code, text }; };
  setStatus = status => { state.status = status; };
  syncFormsFromProject = updateCutLabels = renderLegend = renderBudgetPanel = renderAssumptionsPanel = renderPickPanel = renderAllSections = render3D = () => {};
  globalThis.profileTest = { state, renderThrowProfileEditor, throwProfileBounds, throwProfileProblem,
    defaultThrowProfile, sameThrowProfile, isFault, solveCurrentProject };
})();`);
  assert.notEqual(asset, script);
  const context = { document: { getElementById: () => node('control'), createElement: node }, fetch, atob, edits: 0 };
  vm.runInNewContext(script, context, { filename: 'app.js' });
  const api = context.profileTest;
  api.state.project = project;
  return { api, context };
}

const plain = value => JSON.parse(JSON.stringify(value));

test('optional fault controls enable legacy scalar-based defaults, edit exact knots, and disable', () => {
  const project = defaults();
  const event = project.events.find(e => e.type === 'planarFault');
  const { api, context } = mount(project);
  const root = api.renderThrowProfileEditor(event, 1);
  const [, checkboxLabel, status, settings] = root.children;
  const checkbox = checkboxLabel.children[0];
  assert.equal(settings.hidden, true);
  assert.equal(Object.hasOwn(event, 'throwProfile'), false);
  assert.equal(api.isFault({type:'fold'}), false);
  assert.equal(api.isFault({type:'listricFault'}), true);
  checkbox.checked = true;
  checkbox.fire('change');
  assert.equal(settings.hidden, false);
  assert.deepEqual(plain(event.throwProfile), [
    { y: 0, throw: event.throw }, { y: project.domain.depth, throw: event.throw }
  ]);
  assert.equal(context.edits, 1);

  const [, , , tools, table] = settings.children;
  tools.children[0].fire('click');
  const middle = table.children[1].children[1];
  const yInput = middle.children[0].children[0];
  const throwInput = middle.children[1].children[0];
  const remove = middle.children[2].children[0];
  assert.equal(yInput.focused, true);
  yInput.value = '0'; yInput.fire('change');
  assert.match(status.textContent, /strictly increasing/i);
  assert.equal(context.edits, 2, 'rejected values do not alter the project');
  assert.equal(Number(yInput.value), project.domain.depth / 2);
  throwInput.value = '-120.125'; throwInput.fire('change');
  assert.equal(event.throwProfile[1].throw, -120.125);
  assert.ok(event.throw !== -120.125, 'numeric scalar retained');
  assert.equal(context.edits, 3);
  remove.fire('click');
  assert.equal(event.throwProfile.length, 2);

  checkbox.checked = false;
  checkbox.fire('change');
  assert.equal(Object.hasOwn(event, 'throwProfile'), false);
  assert.equal(settings.hidden, true);
  assert.equal(context.edits, 5);
});

test('green plot click and pointer dragging edit a bounded, ordered real profile', () => {
  const project = defaults();
  const event = project.events.find(e => e.type === 'listricFault');
  const { api, context } = mount(project);
  const root = api.renderThrowProfileEditor(event, 2);
  const enabled = root.children[1].children[0];
  enabled.checked = true;
  enabled.fire('change');
  const canvas = root.children[3].children[1];
  const midX = 59 + (480 - 59 - 13) / 2;
  canvas.fire('pointerdown', { button: 0, pointerId: 1, clientX: midX, clientY: 15 + 66.5 });
  assert.equal(event.throwProfile.length, 3);
  assert.equal(event.throwProfile[1].y, project.domain.depth / 2);
  assert.equal(event.throwProfile[1].throw, 0);
  canvas.fire('pointermove', { pointerId: 1, clientX: 480, clientY: 20 });
  assert.equal(event.throwProfile[1].y, project.domain.depth / 2, 'cannot cross final knot');
  assert.ok(event.throwProfile[1].throw > 0);
  canvas.fire('pointerup', { pointerId: 1 });
  assert.equal(canvas.capture, null);
  assert.equal(context.edits, 3);
});

test('reject profile knots that are excessive, unordered, non-finite or outside the domain', () => {
  const { api } = mount(defaults());
  const b = api.throwProfileBounds({ depth: 7.2, zMin: 1.6, zMax: 3.6 });
  assert.equal(api.throwProfileProblem([{ y: 1.2, throw: -2 }, { y: 7.2, throw: 2 }], b), '');
  for (const knots of [
    [{ y: 0, throw: 0 }], [{ y: 1, throw: 1 }, { y: 1, throw: 1 }],
    [{ y: 1, throw: 3 }, { y: 2, throw: 0 }],
    [{ y: 1, throw: Infinity }, { y: 2, throw: 0 }],
    [{ y: -0.01, throw: 2 }, { y: 2, throw: 0 }],
    [{ y: 0, throw: 2 }, { y: 8, throw: 0 }],
    Array.from({length: 129}, (_, i) => ({ y: i * 7.2 / 129, throw: 0 }))
  ]) assert.notEqual(api.throwProfileProblem(knots, b), '');
});

test('refuse a legacy-server result which discarded profile knots, without overwriting the editor', async t => {
  const { server, host, port } = await startServer({ port: 0 });
  t.after(() => new Promise((resolve, reject) => {
    server.close(err => err ? reject(err) : resolve());
    server.closeAllConnections();
  }));
  const root = 'http://' + host + ':' + port;
  const { project } = await (await fetch(root + '/api/example')).json();
  const idx = project.events.findIndex(e => e.type === 'planarFault');
  const event = project.events[idx];
  let sent = null;
  const { api, context } = mount(project, async (route, options) => {
    sent = JSON.parse(options.body);
    const legacyInput = plain(sent);
    delete legacyInput.project.events[idx].throwProfile;
    return fetch(root + route, { ...options, body: JSON.stringify(legacyInput) });
  });
  event.throwProfile = [{ y: 0, throw: 0 }, { y: project.domain.depth, throw: -43 }];
  await api.solveCurrentProject();
  assert.deepEqual(sent.project.events[idx].throwProfile, event.throwProfile);
  assert.equal(context.error.code, 'THROW_PROFILE_UNSUPPORTED');
  assert.equal(api.state.project, project);
  assert.equal(api.state.solution, null);
  assert.equal(api.state.status, 'error');
  assert.equal(api.sameThrowProfile(event.throwProfile, sent.project.events[idx].throwProfile), true);
  event.throwProfile[1].throw = Infinity;
  sent = null;
  await api.solveCurrentProject();
  assert.equal(context.error.code, 'INVALID_THROW_PROFILE');
  assert.equal(sent, null);
});


test('integrated editor receives the real volume and keeps the exact authored profile', async t => {
  const authored = defaults();
  const idx = authored.events.findIndex(e => e.type === 'planarFault');
  authored.events[idx].throwProfile = [{ y: 0, throw: -60 }, { y: authored.domain.depth, throw: 180 }];
  if (!Object.hasOwn(validate(authored).events[idx], 'throwProfile')) {
    t.skip('Only available when combined with the structural solver profile branch');
    return;
  }
  const { server, host, port } = await startServer({ port: 0 });
  t.after(() => new Promise((resolve, reject) => {
    server.close(err => err ? reject(err) : resolve());
    server.closeAllConnections();
  }));
  const root = 'http://' + host + ':' + port;
  const { project } = await (await fetch(root + '/api/example')).json();
  const { api, context } = mount(project, (route, opts) => fetch(root + route, opts));
  await api.solveCurrentProject();
  assert.equal(context.error, null);
  const before = Uint16Array.from(api.state.solution.arrays.volume);
  const originalScalarThrow = api.state.project.events[idx].throw;
  api.state.project.events[idx].throwProfile = authored.events[idx].throwProfile;
  await api.solveCurrentProject();
  assert.equal(context.error, null);
  assert.equal(api.state.status, 'solved');
  assert.equal(api.state.project.events[idx].throw, originalScalarThrow);
  assert.deepEqual(plain(api.state.project.events[idx].throwProfile), authored.events[idx].throwProfile);
  assert.notDeepEqual(Uint16Array.from(api.state.solution.arrays.volume), before);
});
