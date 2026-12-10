'use strict';

// Exercises the browser app's state machine without a rendered DOM. Requests
// go through the real loopback server and real solver. No browser/browser
// automation dependencies; this does not substitute for visual QA.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const { startServer } = require('./server.cjs');

function uiHarness(fetch) {
  const nodes = new Map();
  const doc = { getElementById(id) {
    if (!nodes.has(id)) nodes.set(id, { classList: { add() {}, remove() {} }, setAttribute() {} });
    return nodes.get(id);
  } };
  const asset = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const source = asset.replace(/\n  init\(\);\n\}\)\(\);\s*$/, `
  syncFormsFromProject = () => {};
  updateBudgetPreview = () => {};
  drawBaseSketch = () => {};
  updateCutLabels = () => {};
  renderLegend = () => {};
  renderBudgetPanel = () => {};
  renderAssumptionsPanel = () => {};
  renderPickPanel = () => {};
  renderAllSections = () => {};
  render3D = () => {};
  globalThis.testUI = { state, dom, solveStage, solveCurrentProject, markEdited, canExportFull, replayPlan };
})();`);
  assert.notEqual(source, asset, 'expected app IIFE entry');
  const context = { document: doc, atob, fetch };
  vm.runInNewContext(source, context, { filename: 'app.js' });
  return context.testUI;
}

test('stage previews solve a real prefix, preserve the editor, and guard full exports', async (t) => {
  const { server, host, port } = await startServer({ port: 0 });
  t.after(() => new Promise((resolve, reject) => {
    server.close(err => err ? reject(err) : resolve());
    server.closeAllConnections();
  }));
  const endpoint = 'http://' + host + ':' + port;
  const { project } = await (await fetch(endpoint + '/api/example')).json();
  assert.ok(project.events.length > 1 && project.landscape.enabled);
  const requests = [];
  let delay = null;
  const ui = uiHarness(async (route, options) => {
    requests.push(JSON.parse(options.body).project);
    const response = await fetch(endpoint + route, options);
    if (delay) await delay;
    return response;
  });
  ui.state.project = project;
  await ui.solveCurrentProject();
  const full = JSON.stringify(ui.state.project);
  const fullVolume = Uint16Array.from(ui.state.solution.arrays.volume);
  assert.equal(ui.dom.solveStatus.textContent, 'SOLVED');
  assert.equal(ui.canExportFull(), true);
  assert.equal(ui.dom.btnExportVtk.disabled, false);

  await ui.solveStage(0);
  assert.deepEqual(requests.at(-1).events, []);
  assert.equal(requests.at(-1).landscape.enabled, false);
  assert.equal(ui.dom.solveStatus.textContent, 'STAGE PREVIEW');
  assert.notDeepEqual(Uint16Array.from(ui.state.solution.arrays.volume), fullVolume);
  assert.equal(JSON.stringify(ui.state.project), full);
  assert.equal(ui.dom.btnExportVtk.disabled, true);
  assert.equal(ui.dom.btnExportBudget.disabled, true);

  await ui.solveStage(1);
  assert.deepEqual(requests.at(-1).events.map(evt => evt.type), project.events.slice(0, 1).map(evt => evt.type));
  assert.equal(requests.at(-1).landscape.enabled, false);
  assert.equal(JSON.stringify(ui.state.project), full);
  await ui.solveStage(project.events.length);
  assert.equal(requests.at(-1).events.length, project.events.length);
  assert.equal(requests.at(-1).landscape.enabled, false);
  assert.equal(ui.state.solution.budget.landscape.total.finalIncisedM3, 0);
  assert.equal(JSON.stringify(ui.state.project), full);

  await ui.solveCurrentProject();
  assert.equal(requests.at(-1).landscape.enabled, true);
  assert.equal(ui.canExportFull(), true);
  assert.deepEqual(Uint16Array.from(ui.state.solution.arrays.volume), fullVolume);
  assert.ok(ui.state.solution.budget.landscape.total.finalIncisedM3 > 0);

  // A slower request must not overwrite an edit made after it began.
  let release;
  delay = new Promise(resolve => { release = resolve; });
  const pending = ui.solveStage(0);
  ui.state.project.name = 'Edited while solving';
  ui.markEdited();
  release();
  await pending;
  assert.equal(ui.state.status, 'stale');
  assert.equal(ui.state.project.name, 'Edited while solving');
  assert.equal(ui.state.displayedStage.full, true);
  assert.equal(ui.dom.btnExportVtk.disabled, true);

  ui.state.project.landscape.enabled = false;
  delay = null;
  await ui.solveCurrentProject();
  const plan = ui.replayPlan(ui.state.project);
  assert.equal(plan.fullIndex, project.events.length);
  assert.equal(plan.hasSurface, false);
  assert.equal(ui.canExportFull(), true);
});
