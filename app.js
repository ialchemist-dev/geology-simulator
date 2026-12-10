'use strict';

(function () {
  const MAX_IMPORT_BYTES = 256 * 1024;
  const AIR_ID = 0;
  const BASEMENT_ID = 65534;
  const SEDIMENT_ID = 65535;
  const MAX_QUADS = 350000;

  const DEFAULT_LIMITS = {
    minDim: 2,
    maxDim: 256,
    maxVoxels: 1000000,
    maxSurfaceCells: 40000,
    maxLandscapeSteps: 2000,
    maxLandscapeWork: 25000000,
    maxEvents: 12,
    maxLayers: 64
  };

  const state = {
    project: null,
    limits: { ...DEFAULT_LIMITS },
    solution: null,
    solvedSignature: '',
    replaySelection: null,
    displayedStage: null,
    requestVersion: 0,
    status: 'stale', // 'stale' | 'solving' | 'solved' | 'error'
    cuts: { ix: 0, iy: 0, iz: 0 },
    view: {
      yaw: -0.75,
      pitch: 0.48,
      dist: 2.05,
      vExag: 1.0,
      hiddenMaterials: new Set(),
      explode: 0,
      blockShade: false
    },
    pick: null,
    measureA: null,
    measureB: null,
    sketchDragIdx: -1,
    meshDirty: true,
    meshStride: 1,
    meshQuadCount: 0,
    meshTruncated: false
  };

  const dom = {
    solveStatus: document.getElementById('solve-status'),
    replaySlider: document.getElementById('rng-replay'),
    replayLabel: document.getElementById('lbl-replay'),
    replayState: document.getElementById('replay-state'),
    btnFullStage: document.getElementById('btn-full-stage'),
    btnSolve: document.getElementById('btn-solve'),
    btnExample: document.getElementById('btn-example'),
    btnBlank: document.getElementById('btn-blank'),
    btnOpen: document.getElementById('btn-open'),
    fileOpen: document.getElementById('file-open'),
    btnSave: document.getElementById('btn-save'),
    btnExportVtk: document.getElementById('btn-export-vtk'),
    btnExportBudget: document.getElementById('btn-export-budget'),
    errorBanner: document.getElementById('error-banner'),
    errorCode: document.getElementById('error-code'),
    errorMessage: document.getElementById('error-message'),
    btnDismissError: document.getElementById('btn-dismiss-error'),

    inpName: document.getElementById('inp-name'),
    inpWidth: document.getElementById('inp-width'),
    inpDepth: document.getElementById('inp-depth'),
    inpZmin: document.getElementById('inp-zmin'),
    inpZmax: document.getElementById('inp-zmax'),
    inpNx: document.getElementById('inp-nx'),
    inpNy: document.getElementById('inp-ny'),
    inpNz: document.getElementById('inp-nz'),
    budgetPreview: document.getElementById('budget-preview'),

    canvasSketch: document.getElementById('canvas-base-sketch'),
    inpBaseSlope: document.getElementById('inp-base-slope'),
    btnAddBasePt: document.getElementById('btn-add-base-pt'),
    basePointsTbody: document.getElementById('base-points-tbody'),

    btnAddLayer: document.getElementById('btn-add-layer'),
    layersList: document.getElementById('layers-list'),

    btnAddFold: document.getElementById('btn-add-fold'),
    btnAddPlanar: document.getElementById('btn-add-planar'),
    btnAddListric: document.getElementById('btn-add-listric'),
    eventsList: document.getElementById('events-list'),

    inpLsEnabled: document.getElementById('inp-ls-enabled'),
    inpLsYears: document.getElementById('inp-ls-years'),
    inpLsSteps: document.getElementById('inp-ls-steps'),
    inpLsK: document.getElementById('inp-ls-k'),
    inpLsM: document.getElementById('inp-ls-m'),
    inpLsN: document.getElementById('inp-ls-n'),
    inpLsSettle: document.getElementById('inp-ls-settle'),
    inpLsBoundary: document.getElementById('inp-ls-boundary'),

    rendererBadge: document.getElementById('renderer-badge'),
    solveMeta: document.getElementById('solve-meta'),
    materialControls: document.getElementById('material-controls'),
    rngExplode: document.getElementById('rng-explode'),
    lblExplode: document.getElementById('lbl-explode'),
    btnResetMaterials: document.getElementById('btn-reset-materials'),
    chkBlockShade: document.getElementById('chk-block-shade'),
    selVexag: document.getElementById('sel-vexag'),
    btnZoomIn: document.getElementById('btn-zoom-in'),
    btnZoomOut: document.getElementById('btn-zoom-out'),
    btnResetView: document.getElementById('btn-reset-view'),
    canvas3d: document.getElementById('canvas-3d'),
    hud3d: document.getElementById('hud-3d'),

    rngCutX: document.getElementById('rng-cut-x'),
    rngCutY: document.getElementById('rng-cut-y'),
    rngCutZ: document.getElementById('rng-cut-z'),
    lblCutX: document.getElementById('lbl-cut-x'),
    lblCutY: document.getElementById('lbl-cut-y'),
    lblCutZ: document.getElementById('lbl-cut-z'),

    canvasSecXZ: document.getElementById('canvas-sec-xz'),
    canvasSecYZ: document.getElementById('canvas-sec-yz'),
    canvasSecXY: document.getElementById('canvas-sec-xy'),
    lblSecXZ: document.getElementById('lbl-sec-xz'),
    lblSecYZ: document.getElementById('lbl-sec-yz'),
    lblSecXY: document.getElementById('lbl-sec-xy'),

    btnClearMeasure: document.getElementById('btn-clear-measure'),
    pickPanel: document.getElementById('pick-panel'),
    legendPanel: document.getElementById('legend-panel'),
    budgetPanel: document.getElementById('budget-panel'),
    assumptionsPanel: document.getElementById('assumptions-panel')
  };

  // --- Utilities ---

  function el(tag, props, children) {
    const node = document.createElement(tag);
    if (props) {
      for (const [k, v] of Object.entries(props)) {
        if (v === undefined || v === null) continue;
        if (k === 'className') node.className = v;
        else if (k === 'textContent') node.textContent = String(v);
        else if (k === 'value') node.value = v;
        else if (k === 'checked') node.checked = Boolean(v);
        else if (k === 'disabled') node.disabled = Boolean(v);
        else node.setAttribute(k, String(v));
      }
    }
    if (children) {
      for (const c of children) {
        if (c === null || c === undefined) continue;
        if (typeof c === 'string') node.appendChild(document.createTextNode(c));
        else node.appendChild(c);
      }
    }
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function fmtNum(v, digits) {
    if (typeof v !== 'number' || !Number.isFinite(v)) return '-';
    if (Math.abs(v) >= 1e6 || (Math.abs(v) > 0 && Math.abs(v) < 1e-3)) {
      return v.toExponential(digits !== undefined ? digits : 3);
    }
    return v.toFixed(digits !== undefined ? digits : 2);
  }

  function fmtInt(v) {
    if (typeof v !== 'number' || !Number.isFinite(v)) return '-';
    return Math.round(v).toLocaleString('en-US');
  }

  function parseHexRgb(hex) {
    const clean = typeof hex === 'string' && /^#[0-9a-fA-F]{6}$/.test(hex) ? hex : '#8899aa';
    return [
      parseInt(clean.slice(1, 3), 16) / 255,
      parseInt(clean.slice(3, 5), 16) / 255,
      parseInt(clean.slice(5, 7), 16) / 255
    ];
  }

  function decodeBase64TypedArray(b64, TypedArrayCtor) {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TypedArrayCtor(bytes.buffer);
  }

  function makeBlankProject() {
    return {
      version: 1,
      name: 'Blank Kinematic Project',
      domain: {
        width: 2000,
        depth: 1200,
        zMin: 0,
        zMax: 1000,
        nx: 48,
        ny: 32,
        nz: 28
      },
      layers: [
        { name: 'Lower Unit', color: '#c9a66b', thickness: 180 },
        { name: 'Upper Unit', color: '#6f9cb8', thickness: 160 }
      ],
      base: {
        points: [
          { x: 0, z: 180 },
          { x: 2000, z: 180 }
        ],
        strikeSlope: 0
      },
      events: [],
      landscape: {
        enabled: false,
        years: 20000,
        steps: 20,
        K: 2e-5,
        m: 0.5,
        n: 1.0,
        settle: 0.05,
        boundary: 'open'
      }
    };
  }

  function showError(code, message) {
    dom.errorCode.textContent = String(code || 'ERROR');
    dom.errorMessage.textContent = String(message || 'Unknown error');
    dom.errorBanner.hidden = false;
  }

  function clearError() {
    dom.errorBanner.hidden = true;
    dom.errorCode.textContent = '';
    dom.errorMessage.textContent = '';
  }

  // Stages use real forward solves. Intermediate inputs are derived without
  // mutating the editor's project or inserting presentation data into its JSON.
  function replayPlan(project) {
    const count = project.events.length;
    const hasSurface = project.landscape.enabled && Number(project.landscape.years) > 0;
    const fullIndex = count + (hasSurface ? 1 : 0);
    return { count, hasSurface, fullIndex };
  }

  function replayStage(project, index) {
    const { count, hasSurface, fullIndex } = replayPlan(project);
    const safe = Math.max(0, Math.min(fullIndex, Number.isInteger(index) ? index : fullIndex));
    const eventCount = Math.min(safe, count);
    const surface = hasSurface && safe > count;
    const full = safe === fullIndex;
    let label = 'Initial layers · no tectonic events';
    if (surface) label = 'Full model · after erosion and deposition';
    else if (eventCount > 0) label = `${eventCount} / ${count} events · ${project.events[eventCount - 1].name}${hasSurface ? ' · before erosion' : ''}`;
    if (full && !surface) label = 'Full model · ' + label;
    return { index: safe, eventCount, surface, full, label };
  }

  function projectForStage(project, stage) {
    if (stage.full) return project;
    return {
      ...project,
      events: project.events.slice(0, stage.eventCount),
      landscape: { ...project.landscape, enabled: false }
    };
  }

  function syncReplayControls() {
    const project = state.project;
    if (!project) return;
    const plan = replayPlan(project);
    const stage = replayStage(project, state.replaySelection);
    const shown = state.displayedStage;
    dom.replaySlider.max = String(plan.fullIndex);
    dom.replaySlider.value = String(stage.index);
    dom.replaySlider.disabled = plan.fullIndex === 0;
    dom.replaySlider.setAttribute('aria-valuetext', stage.label);
    dom.replayLabel.textContent = stage.label;
    dom.btnFullStage.disabled = stage.full && (state.status === 'solving' || !shown || shown.full);
    if (state.status === 'solving') {
      dom.replayState.textContent = `Solving ${stage.full ? 'the full model' : 'this stage'}…${shown ? ' The viewport still shows the previous result.' : ''}`;
    } else if (state.status === 'solved' && stage.full) {
      dom.replayState.textContent = plan.fullIndex ? 'Full project shown. Move the slider to recompute an earlier stage.' : 'Full project shown. Add an event or enable surface evolution to compare stages.';
    } else if (state.status === 'solved') {
      dom.replayState.textContent = 'Stage preview only. Save JSON keeps all edits and events. Return to the full model to export VTK or the budget.';
    } else if (shown) {
      dom.replayState.textContent = 'The viewport shows a previous solve. Solve the current project or select a stage to update it.';
    } else {
      dom.replayState.textContent = 'Solve the current project or choose a stage to generate a volume.';
    }
  }

  function canExportFull() {
    return state.status === 'solved' && state.displayedStage?.full &&
      state.solvedSignature === JSON.stringify(state.project);
  }

  function setStatus(status) {
    state.status = status;
    dom.solveStatus.className = 'status-badge';
    dom.btnSolve.classList.remove('needs-solve');
    if (status === 'solved') {
      dom.solveStatus.classList.add('status-solved');
      dom.solveStatus.textContent = state.displayedStage?.full ? 'SOLVED' : 'STAGE PREVIEW';
    } else if (status === 'solving') {
      dom.solveStatus.classList.add('status-solving');
      dom.solveStatus.textContent = 'SOLVING...';
    } else if (status === 'error') {
      dom.solveStatus.classList.add('status-error');
      dom.solveStatus.textContent = 'ERROR (STALE)';
      dom.btnSolve.classList.add('needs-solve');
    } else {
      dom.solveStatus.classList.add('status-stale');
      dom.solveStatus.textContent = state.solution ? 'STALE (UNSOLVED EDITS)' : 'NOT SOLVED';
      dom.btnSolve.classList.add('needs-solve');
    }
    dom.btnSolve.disabled = status === 'solving';
    const canExport = canExportFull();
    dom.btnExportVtk.disabled = !canExport;
    dom.btnExportBudget.disabled = !canExport;
    syncReplayControls();
  }

  function markEdited() {
    updateBudgetPreview();
    drawBaseSketch();
    const sig = JSON.stringify(state.project);
    if (state.solution && sig === state.solvedSignature && state.status === 'solved') {
      return;
    }
    ++state.requestVersion;
    state.replaySelection = null;
    setStatus('stale');
  }

  function updateBudgetPreview() {
    if (!state.project) return;
    const d = state.project.domain;
    const ls = state.project.landscape;
    const lim = state.limits;
    const nx = Number(d.nx) || 0;
    const ny = Number(d.ny) || 0;
    const nz = Number(d.nz) || 0;
    const surf = nx * ny;
    const vox = surf * nz;
    const work = ls.enabled && Number(ls.years) > 0 ? surf * (Number(ls.steps) || 0) : 0;

    const over =
      nx < lim.minDim || ny < lim.minDim || nz < lim.minDim ||
      nx > lim.maxDim || ny > lim.maxDim || nz > lim.maxDim ||
      surf > lim.maxSurfaceCells ||
      vox > lim.maxVoxels ||
      (ls.enabled && Number(ls.years) > 0 && (Number(ls.steps) > lim.maxLandscapeSteps || work > lim.maxLandscapeWork));

    dom.budgetPreview.classList.toggle('over-limit', over);
    const dx = nx > 0 ? d.width / nx : 0;
    const dy = ny > 0 ? d.depth / ny : 0;
    const dz = nz > 0 ? (d.zMax - d.zMin) / nz : 0;
    dom.budgetPreview.textContent =
      `Voxels: ${fmtInt(vox)} / ${fmtInt(lim.maxVoxels)} | ` +
      `Surface: ${fmtInt(surf)} / ${fmtInt(lim.maxSurfaceCells)} | ` +
      `LS work: ${fmtInt(work)} / ${fmtInt(lim.maxLandscapeWork)} | ` +
      `Spacing: ${fmtNum(dx, 1)} x ${fmtNum(dy, 1)} x ${fmtNum(dz, 1)} m` +
      (over ? ' [EXCEEDS BUDGET]' : '');
  }

  // --- Tabs ---

  function initTabs() {
    const buttons = document.querySelectorAll('.tab-btn');
    const panels = document.querySelectorAll('.tab-panel');
    buttons.forEach((btn) => {
      btn.addEventListener('click', () => {
        const targetId = btn.getAttribute('data-tab');
        buttons.forEach((b) => {
          const active = b === btn;
          b.classList.toggle('active', active);
          b.setAttribute('aria-selected', active ? 'true' : 'false');
        });
        panels.forEach((p) => {
          const active = p.id === targetId;
          p.hidden = !active;
          p.classList.toggle('active', active);
        });
        if (targetId === 'tab-base') drawBaseSketch();
      });
    });
  }

  // --- Form Synchronization ---

  function syncFormsFromProject() {
    const p = state.project;
    if (!p) return;
    dom.inpName.value = p.name;
    dom.inpWidth.value = p.domain.width;
    dom.inpDepth.value = p.domain.depth;
    dom.inpZmin.value = p.domain.zMin;
    dom.inpZmax.value = p.domain.zMax;
    dom.inpNx.value = p.domain.nx;
    dom.inpNy.value = p.domain.ny;
    dom.inpNz.value = p.domain.nz;
    dom.inpBaseSlope.value = p.base.strikeSlope;

    dom.inpLsEnabled.checked = Boolean(p.landscape.enabled);
    dom.inpLsYears.value = p.landscape.years;
    dom.inpLsSteps.value = p.landscape.steps;
    dom.inpLsK.value = p.landscape.K;
    dom.inpLsM.value = p.landscape.m;
    dom.inpLsN.value = p.landscape.n;
    dom.inpLsSettle.value = p.landscape.settle;
    dom.inpLsBoundary.value = p.landscape.boundary || 'open';

    renderBasePointsTable();
    renderLayersList();
    renderEventsList();
    updateBudgetPreview();
    drawBaseSketch();
  }

  function bindStaticInputs() {
    dom.inpName.addEventListener('input', () => {
      state.project.name = dom.inpName.value;
      markEdited();
    });

    const domainNums = [
      [dom.inpWidth, 'width', false],
      [dom.inpDepth, 'depth', false],
      [dom.inpZmin, 'zMin', false],
      [dom.inpZmax, 'zMax', false],
      [dom.inpNx, 'nx', true],
      [dom.inpNy, 'ny', true],
      [dom.inpNz, 'nz', true]
    ];
    for (const [inp, key, isInt] of domainNums) {
      inp.addEventListener('input', () => {
        const val = isInt ? parseInt(inp.value, 10) : parseFloat(inp.value);
        state.project.domain[key] = Number.isFinite(val) ? val : NaN;
        markEdited();
      });
      if (key === 'depth' || key === 'zMin' || key === 'zMax') {
        inp.addEventListener('change', renderEventsList);
      }
    }

    dom.inpBaseSlope.addEventListener('input', () => {
      state.project.base.strikeSlope = parseFloat(dom.inpBaseSlope.value);
      markEdited();
    });

    dom.inpLsEnabled.addEventListener('change', () => {
      state.project.landscape.enabled = dom.inpLsEnabled.checked;
      markEdited();
    });

    const lsNums = [
      [dom.inpLsYears, 'years', false],
      [dom.inpLsSteps, 'steps', true],
      [dom.inpLsK, 'K', false],
      [dom.inpLsM, 'm', false],
      [dom.inpLsN, 'n', false],
      [dom.inpLsSettle, 'settle', false]
    ];
    for (const [inp, key, isInt] of lsNums) {
      inp.addEventListener('input', () => {
        const val = isInt ? parseInt(inp.value, 10) : parseFloat(inp.value);
        state.project.landscape[key] = Number.isFinite(val) ? val : NaN;
        markEdited();
      });
    }

    dom.inpLsBoundary.addEventListener('change', () => {
      state.project.landscape.boundary = dom.inpLsBoundary.value;
      markEdited();
    });
  }

  // --- Basal Horizon Table & Interactive Sketcher ---

  function renderBasePointsTable() {
    clearNode(dom.basePointsTbody);
    const pts = state.project.base.points;
    pts.forEach((pt, idx) => {
      const inpX = el('input', {
        type: 'number',
        step: '10',
        value: Number(pt.x.toFixed(2)),
        'aria-label': `Base point ${idx + 1} x in meters`
      });
      const inpZ = el('input', {
        type: 'number',
        step: '5',
        value: Number(pt.z.toFixed(2)),
        'aria-label': `Base point ${idx + 1} z in meters`
      });
      inpX.addEventListener('input', () => {
        pt.x = parseFloat(inpX.value);
        markEdited();
      });
      inpZ.addEventListener('input', () => {
        pt.z = parseFloat(inpZ.value);
        markEdited();
      });

      const btnDel = el('button', {
        type: 'button',
        className: 'btn btn-small btn-danger',
        textContent: 'Del',
        disabled: pts.length <= 2
      });
      btnDel.addEventListener('click', () => {
        if (pts.length <= 2) return;
        pts.splice(idx, 1);
        renderBasePointsTable();
        markEdited();
      });

      const tr = el('tr', null, [
        el('td', { textContent: String(idx + 1) }),
        el('td', null, [inpX]),
        el('td', null, [inpZ]),
        el('td', null, [btnDel])
      ]);
      dom.basePointsTbody.appendChild(tr);
    });
  }

  function addBasePointMidway() {
    const pts = state.project.base.points;
    let bestIdx = 0;
    let bestGap = -1;
    for (let i = 0; i < pts.length - 1; i++) {
      const gap = pts[i + 1].x - pts[i].x;
      if (gap > bestGap) {
        bestGap = gap;
        bestIdx = i;
      }
    }
    const a = pts[bestIdx];
    const b = pts[bestIdx + 1];
    pts.splice(bestIdx + 1, 0, {
      x: Math.round((a.x + b.x) * 0.5),
      z: Math.round((a.z + b.z) * 0.5)
    });
    renderBasePointsTable();
    markEdited();
  }

  const SKETCH_PAD = { left: 42, right: 14, top: 14, bottom: 26 };

  function sketchToCanvas(x, z, w, h) {
    const d = state.project.domain;
    const pw = Math.max(1, w - SKETCH_PAD.left - SKETCH_PAD.right);
    const ph = Math.max(1, h - SKETCH_PAD.top - SKETCH_PAD.bottom);
    const u = d.width > 0 ? x / d.width : 0;
    const v = d.zMax > d.zMin ? (z - d.zMin) / (d.zMax - d.zMin) : 0;
    return {
      cx: SKETCH_PAD.left + u * pw,
      cy: SKETCH_PAD.top + (1 - v) * ph
    };
  }

  function canvasToSketch(cx, cy, w, h) {
    const d = state.project.domain;
    const pw = Math.max(1, w - SKETCH_PAD.left - SKETCH_PAD.right);
    const ph = Math.max(1, h - SKETCH_PAD.top - SKETCH_PAD.bottom);
    const u = Math.max(0, Math.min(1, (cx - SKETCH_PAD.left) / pw));
    const v = Math.max(0, Math.min(1, 1 - (cy - SKETCH_PAD.top) / ph));
    return {
      x: u * d.width,
      z: d.zMin + v * (d.zMax - d.zMin)
    };
  }

  function drawBaseSketch() {
    const canvas = dom.canvasSketch;
    if (!canvas || !state.project) return;
    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;
    const d = state.project.domain;
    const pts = state.project.base.points;

    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = '#fbfcfe';
    ctx.fillRect(0, 0, w, h);

    const plotW = w - SKETCH_PAD.left - SKETCH_PAD.right;
    const plotH = h - SKETCH_PAD.top - SKETCH_PAD.bottom;

    // Grid
    ctx.strokeStyle = '#e5ebf2';
    ctx.lineWidth = 1;
    ctx.fillStyle = '#556274';
    ctx.font = '10px ui-monospace, monospace';
    for (let i = 0; i <= 4; i++) {
      const gx = SKETCH_PAD.left + (plotW * i) / 4;
      ctx.beginPath();
      ctx.moveTo(gx, SKETCH_PAD.top);
      ctx.lineTo(gx, SKETCH_PAD.top + plotH);
      ctx.stroke();
      ctx.textAlign = 'center';
      ctx.fillText(`${Math.round((d.width * i) / 4)}m`, gx, h - 8);

      const gy = SKETCH_PAD.top + (plotH * i) / 4;
      ctx.beginPath();
      ctx.moveTo(SKETCH_PAD.left, gy);
      ctx.lineTo(SKETCH_PAD.left + plotW, gy);
      ctx.stroke();
      const zv = d.zMax - ((d.zMax - d.zMin) * i) / 4;
      ctx.textAlign = 'right';
      ctx.fillText(`${Math.round(zv)}`, SKETCH_PAD.left - 5, gy + 3);
    }

    ctx.strokeStyle = '#b9c6d6';
    ctx.strokeRect(SKETCH_PAD.left, SKETCH_PAD.top, plotW, plotH);

    if (!pts.length || !Number.isFinite(d.width) || d.width <= 0 || d.zMax <= d.zMin) return;

    // Undeformed layer stack preview above basal horizon
    let accThick = 0;
    for (const layer of state.project.layers) {
      const prevThick = accThick;
      accThick += Number.isFinite(layer.thickness) && layer.thickness > 0 ? layer.thickness : 0;
      ctx.beginPath();
      pts.forEach((p, idx) => {
        const c = sketchToCanvas(p.x, p.z + prevThick, w, h);
        if (idx === 0) ctx.moveTo(c.cx, c.cy);
        else ctx.lineTo(c.cx, c.cy);
      });
      for (let idx = pts.length - 1; idx >= 0; idx--) {
        const c = sketchToCanvas(pts[idx].x, pts[idx].z + accThick, w, h);
        ctx.lineTo(c.cx, c.cy);
      }
      ctx.closePath();
      ctx.fillStyle = layer.color + '44';
      ctx.fill();
    }

    // Basal horizon polyline
    ctx.beginPath();
    pts.forEach((p, idx) => {
      const c = sketchToCanvas(p.x, p.z, w, h);
      if (idx === 0) ctx.moveTo(c.cx, c.cy);
      else ctx.lineTo(c.cx, c.cy);
    });
    ctx.strokeStyle = '#1d5fa7';
    ctx.lineWidth = 2.5;
    ctx.stroke();

    // Control handles
    pts.forEach((p, idx) => {
      const c = sketchToCanvas(p.x, p.z, w, h);
      ctx.beginPath();
      ctx.arc(c.cx, c.cy, idx === state.sketchDragIdx ? 6.5 : 5, 0, Math.PI * 2);
      ctx.fillStyle = idx === state.sketchDragIdx ? '#d97706' : '#ffffff';
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = '#1d5fa7';
      ctx.stroke();
    });
  }

  function initBaseSketcher() {
    const canvas = dom.canvasSketch;

    function getLocalCoords(evt) {
      const rect = canvas.getBoundingClientRect();
      return {
        cx: ((evt.clientX - rect.left) / rect.width) * canvas.width,
        cy: ((evt.clientY - rect.top) / rect.height) * canvas.height
      };
    }

    canvas.addEventListener('pointerdown', (evt) => {
      if (!state.project) return;
      const { cx, cy } = getLocalCoords(evt);
      const pts = state.project.base.points;

      let hit = -1;
      let bestDist = 14;
      for (let i = 0; i < pts.length; i++) {
        const c = sketchToCanvas(pts[i].x, pts[i].z, canvas.width, canvas.height);
        const dist = Math.hypot(cx - c.cx, cy - c.cy);
        if (dist < bestDist) {
          bestDist = dist;
          hit = i;
        }
      }

      if (hit >= 0) {
        state.sketchDragIdx = hit;
        canvas.setPointerCapture(evt.pointerId);
        drawBaseSketch();
        return;
      }

      // Click empty plot area -> insert new control point in sorted x order
      const pos = canvasToSketch(cx, cy, canvas.width, canvas.height);
      const minGap = Math.max(1, state.project.domain.width * 0.01);
      for (const p of pts) {
        if (Math.abs(p.x - pos.x) < minGap) return;
      }
      pts.push({ x: Math.round(pos.x), z: Math.round(pos.z) });
      pts.sort((a, b) => a.x - b.x);
      state.sketchDragIdx = pts.findIndex((p) => p.x === Math.round(pos.x) && p.z === Math.round(pos.z));
      canvas.setPointerCapture(evt.pointerId);
      renderBasePointsTable();
      markEdited();
    });

    canvas.addEventListener('pointermove', (evt) => {
      if (state.sketchDragIdx < 0 || !state.project) return;
      const { cx, cy } = getLocalCoords(evt);
      const pts = state.project.base.points;
      const idx = state.sketchDragIdx;
      const d = state.project.domain;
      const pos = canvasToSketch(cx, cy, canvas.width, canvas.height);

      const minGap = Math.max(1, d.width * 0.01);
      const minX = idx === 0 ? 0 : pts[idx - 1].x + minGap;
      const maxX = idx === pts.length - 1 ? d.width : pts[idx + 1].x - minGap;

      pts[idx].x = Math.round(Math.max(minX, Math.min(maxX, pos.x)));
      pts[idx].z = Math.round(Math.max(d.zMin, Math.min(d.zMax, pos.z)));
      renderBasePointsTable();
      markEdited();
    });

    function endDrag(evt) {
      if (state.sketchDragIdx >= 0) {
        state.sketchDragIdx = -1;
        if (canvas.hasPointerCapture(evt.pointerId)) {
          canvas.releasePointerCapture(evt.pointerId);
        }
        drawBaseSketch();
      }
    }

    canvas.addEventListener('pointerup', endDrag);
    canvas.addEventListener('pointercancel', endDrag);
  }

  // --- Layers Editor ---

  function renderLayersList() {
    clearNode(dom.layersList);
    const layers = state.project.layers;
    layers.forEach((layer, idx) => {
      const inpColor = el('input', {
        type: 'color',
        value: layer.color,
        'aria-label': `Layer ${idx + 1} color`
      });
      const inpName = el('input', {
        type: 'text',
        value: layer.name,
        maxlength: '64',
        'aria-label': `Layer ${idx + 1} name`
      });
      const inpThick = el('input', {
        type: 'number',
        step: '10',
        min: '1',
        value: layer.thickness,
        'aria-label': `Layer ${idx + 1} thickness in meters`
      });

      inpColor.addEventListener('input', () => {
        layer.color = inpColor.value.toLowerCase();
        markEdited();
      });
      inpName.addEventListener('input', () => {
        layer.name = inpName.value;
        markEdited();
      });
      inpThick.addEventListener('input', () => {
        layer.thickness = parseFloat(inpThick.value);
        markEdited();
      });

      const btnUp = el('button', {
        type: 'button',
        className: 'btn btn-small',
        textContent: '\u2191',
        title: 'Move older (down)',
        disabled: idx === 0
      });
      const btnDown = el('button', {
        type: 'button',
        className: 'btn btn-small',
        textContent: '\u2193',
        title: 'Move younger (up)',
        disabled: idx === layers.length - 1
      });
      const btnDel = el('button', {
        type: 'button',
        className: 'btn btn-small btn-danger',
        textContent: '\u2715',
        title: 'Delete layer',
        disabled: layers.length <= 1
      });

      btnUp.addEventListener('click', () => {
        const tmp = layers[idx - 1];
        layers[idx - 1] = layers[idx];
        layers[idx] = tmp;
        renderLayersList();
        markEdited();
      });
      btnDown.addEventListener('click', () => {
        const tmp = layers[idx + 1];
        layers[idx + 1] = layers[idx];
        layers[idx] = tmp;
        renderLayersList();
        markEdited();
      });
      btnDel.addEventListener('click', () => {
        if (layers.length <= 1) return;
        layers.splice(idx, 1);
        renderLayersList();
        markEdited();
      });

      const card = el('div', { className: 'item-card' }, [
        el('div', { className: 'item-head' }, [
          el('span', { className: 'item-title', textContent: `ID ${idx + 1} (${idx === 0 ? 'Basal' : idx === layers.length - 1 ? 'Top' : 'Unit'})` }),
          el('div', { className: 'btn-group' }, [btnUp, btnDown, btnDel])
        ]),
        el('div', { className: 'layer-row' }, [
          inpColor,
          inpName,
          inpThick,
          el('span', { className: 'meta-text', textContent: 'm' })
        ])
      ]);
      dom.layersList.appendChild(card);
    });
  }

  function addLayer() {
    if (state.project.layers.length >= state.limits.maxLayers) {
      showError('LIMIT', `Maximum ${state.limits.maxLayers} layers allowed.`);
      return;
    }
    const palette = ['#d8b365', '#7f8c8d', '#80b1d3', '#c98a5b', '#a6611a', '#7aa674', '#b07aa1'];
    const n = state.project.layers.length + 1;
    state.project.layers.push({
      name: `Unit ${n}`,
      color: palette[(n - 1) % palette.length],
      thickness: 100
    });
    renderLayersList();
    markEdited();
  }

  // --- Events Editor ---

  function makeNumField(label, obj, key, step, min, max) {
    const inp = el('input', {
      type: 'number',
      step: step !== undefined ? step : '10',
      min: min !== undefined ? min : undefined,
      max: max !== undefined ? max : undefined,
      value: obj[key]
    });
    inp.addEventListener('input', () => {
      obj[key] = parseFloat(inp.value);
      markEdited();
    });
    return el('label', { className: 'field' }, [
      el('span', { textContent: label }),
      inp
    ]);
  }

  function makeDipDirField(obj) {
    const sel = el('select', null, [
      el('option', { value: '1', textContent: '+1 (dips toward +X)' }),
      el('option', { value: '-1', textContent: '-1 (dips toward -X)' })
    ]);
    sel.value = String(obj.dipDir);
    sel.addEventListener('change', () => {
      obj.dipDir = parseInt(sel.value, 10);
      markEdited();
    });
    return el('label', { className: 'field' }, [
      el('span', { textContent: 'Dip Direction' }),
      sel
    ]);
  }


  const PROFILE_MAX_KNOTS = 128;
  const PROFILE_PAD = { left: 59, right: 13, top: 15, bottom: 41 };

  function throwProfileBounds(domain) {
    const height = domain.zMax - domain.zMin;
    return Number.isFinite(domain.depth) && domain.depth > 0 && Number.isFinite(height) && height > 0
      ? { depth: domain.depth, height } : null;
  }

  function throwProfileProblem(profile, bounds) {
    if (!bounds) return 'Set a positive Y depth and Z extent first.';
    if (!Array.isArray(profile) || profile.length < 2 || profile.length > PROFILE_MAX_KNOTS) {
      return 'A profile needs between 2 and 128 knots.';
    }
    for (let i = 0; i < profile.length; i++) {
      const knot = profile[i];
      if (!knot || !Number.isFinite(knot.y) || knot.y < 0 || knot.y > bounds.depth) {
        return `Knot ${i + 1}: enter Y between 0 and ${bounds.depth} m.`;
      }
      if (i && knot.y <= profile[i - 1].y) return 'Knot Y values must be strictly increasing.';
      if (!Number.isFinite(knot.throw) || Math.abs(knot.throw) > bounds.height) {
        return `Knot ${i + 1}: enter throw between −${bounds.height} and +${bounds.height} m.`;
      }
    }
    return '';
  }

  function sameThrowProfile(reference, actual) {
    return Array.isArray(actual) && actual.length === reference.length && reference.every((p, i) =>
      p.y === actual[i]?.y && p.throw === actual[i]?.throw);
  }

  function defaultThrowProfile(scalar, bounds) {
    const value = Math.max(-bounds.height, Math.min(bounds.height, Number.isFinite(scalar) ? scalar : 0));
    return [{ y: 0, throw: value }, { y: bounds.depth, throw: value }];
  }

  function isFault(event) {
    return event.type === 'planarFault' || event.type === 'listricFault';
  }

  function isThrowProfileEnabled(event) {
    return Object.hasOwn(event, 'throwProfile');
  }

  function renderThrowProfileEditor(event, index) {
    const title = `Vary throw along strike (fault ${index + 1})`;
    const enabled = el('input', { type: 'checkbox', checked: isThrowProfileEnabled(event) });
    const settings = el('div', { className: 'throw-settings' });
    settings.hidden = !enabled.checked;
    const status = el('p', { className: 'throw-status', role: 'status', 'aria-live': 'polite' });
    const canvas = el('canvas', {
      width: 480, height: 189, className: 'throw-canvas',
      role: 'img', 'aria-label': 'Green plot of along-strike Y versus signed vertical throw. Equivalent controls are in the knot table.'
    });
    const tableBody = el('tbody');
    const table = el('table', { className: 'throw-table', 'aria-label': 'Along-strike throw knots' }, [
      el('thead', null, [el('tr', null, [
        el('th', { scope: 'col', textContent: 'Y along strike (m)' }),
        el('th', { scope: 'col', textContent: 'Throw (m)' }),
        el('th', { scope: 'col', textContent: 'Action' })
      ])]),
      tableBody
    ]);
    const add = el('button', { type: 'button', className: 'btn btn-small', textContent: 'Add knot' });
    const reset = el('button', { type: 'button', className: 'btn btn-small', textContent: 'Reset to scalar throw' });
    const help = el('p', { className: 'hint', textContent: 'Draw the signed vertical offset of the hanging wall, not a horizontal slip or landslide. Positive is reverse; negative is normal. Click to add a knot; drag to edit.' });
    const method = el('p', { className: 'hint', textContent: 'The green profile replaces the scalar while enabled. It is interpolated linearly, held flat past the first and last knots, then multiplied by the strike and drag tapers. Turning it off removes the knots and uses the scalar.' });
    settings.appendChild(help);
    settings.appendChild(canvas);
    settings.appendChild(method);
    settings.appendChild(el('div', { className: 'throw-tools' }, [add, reset]));
    settings.appendChild(table);
    const outer = el('fieldset', { className: 'throw-editor' }, [
      el('legend', { textContent: 'Hanging-wall throw' }),
      el('label', { className: 'inline-check throw-enable' }, [enabled, el('span', { textContent: title })]),
      status,
      settings
    ]);

    let drag = null;
    let rows = [];
    const bounds = () => throwProfileBounds(state.project.domain);
    const setNote = (text, invalid = false) => {
      status.textContent = text;
      status.classList.toggle('throw-invalid', invalid);
    };

    function plotState() {
      const limits = bounds();
      const profile = event.throwProfile;
      if (throwProfileProblem(profile, limits)) return null;
      const amp = Math.max(...profile.map(p => Math.abs(p.throw)));
      const range = drag?.range || Math.min(limits.height, Math.max(limits.height * 0.18, amp * 1.3));
      return {
        limits, profile, range,
        pw: canvas.width - PROFILE_PAD.left - PROFILE_PAD.right,
        ph: canvas.height - PROFILE_PAD.top - PROFILE_PAD.bottom
      };
    }

    function xy(y, value, plot) {
      return [
        PROFILE_PAD.left + (y / plot.limits.depth) * plot.pw,
        PROFILE_PAD.top + (1 - value / plot.range) * plot.ph * 0.5
      ];
    }

    function draw() {
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      const w = canvas.width, h = canvas.height;
      const plot = plotState();
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = '#f7fbf8';
      ctx.fillRect(0, 0, w, h);
      ctx.font = '11px system-ui, sans-serif';
      ctx.fillStyle = '#3e5c50';
      if (!plot) {
        ctx.textAlign = 'center';
        ctx.fillText('Enter valid knot values to show the profile.', w / 2, h / 2);
        return;
      }
      const { limits, profile, range, pw, ph } = plot;
      const number = n => Number(n.toPrecision(4)).toString();
      ctx.strokeStyle = '#c3d8cf';
      ctx.strokeRect(PROFILE_PAD.left, PROFILE_PAD.top, pw, ph);
      ctx.beginPath();
      ctx.moveTo(PROFILE_PAD.left, PROFILE_PAD.top + ph / 2);
      ctx.lineTo(PROFILE_PAD.left + pw, PROFILE_PAD.top + ph / 2);
      ctx.stroke();
      ctx.textAlign = 'right';
      for (const value of [range, 0, -range]) {
        const [, y] = xy(0, value, plot);
        ctx.fillText(number(value), PROFILE_PAD.left - 5, y + 4);
      }
      ctx.save();
      ctx.textAlign = 'center';
      ctx.translate(12, PROFILE_PAD.top + ph / 2);
      ctx.rotate(-Math.PI / 2);
      ctx.fillText('Throw (m)', 0, 0);
      ctx.restore();
      ctx.textAlign = 'left';
      ctx.fillText('0', PROFILE_PAD.left, h - 24);
      ctx.textAlign = 'right';
      ctx.fillText(number(limits.depth), w - PROFILE_PAD.right, h - 24);
      ctx.textAlign = 'center';
      ctx.fillText('Y along strike (m)', PROFILE_PAD.left + pw / 2, h - 7);

      ctx.strokeStyle = '#147347';
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.moveTo(...xy(0, profile[0].throw, plot));
      for (const knot of profile) ctx.lineTo(...xy(knot.y, knot.throw, plot));
      ctx.lineTo(...xy(limits.depth, profile[profile.length - 1].throw, plot));
      ctx.stroke();
      for (const knot of profile) {
        ctx.beginPath();
        ctx.arc(...xy(knot.y, knot.throw, plot), 4.5, 0, Math.PI * 2);
        ctx.fillStyle = '#fff';
        ctx.fill();
        ctx.stroke();
      }
    }

    function renderTable() {
      clearNode(tableBody);
      rows = [];
      const profile = event.throwProfile;
      const limits = bounds();
      const problem = throwProfileProblem(profile, limits);
      add.disabled = Boolean(problem) || profile.length >= PROFILE_MAX_KNOTS;
      reset.disabled = !limits;
      if (problem) {
        setNote(problem + ' You can reset to the scalar throw.', true);
        draw();
        return;
      }
      setNote(`${profile.length} knots. Allowed throw: −${limits.height} to +${limits.height} m. The scalar field remains part of the project for use when the profile is off.`);
      profile.forEach((knot, i) => {
        const fields = {};
        for (const key of ['y', 'throw']) {
          const label = key === 'y' ? 'Y along strike' : 'Throw';
          const input = el('input', {
            type: 'number', step: 'any', required: '',
            min: key === 'y' ? 0 : -limits.height, max: key === 'y' ? limits.depth : limits.height,
            value: knot[key],
            'aria-label': `Fault ${index + 1}, knot ${i + 1}: ${label} (m)`
          });
          input.addEventListener('change', () => {
            const value = input.value === '' ? NaN : Number(input.value);
            const next = profile.map((p, j) => j === i ? { ...p, [key]: value } : p);
            const error = throwProfileProblem(next, bounds());
            if (error) {
              input.value = String(knot[key]);
              setNote(error + ' Previous value kept.', true);
              return;
            }
            knot[key] = value;
            setNote(`Knot ${i + 1} updated. Solve the model to apply the profile.`);
            draw();
            markEdited();
          });
          fields[key] = input;
        }
        rows.push(fields);
        const remove = el('button', {
          type: 'button', className: 'btn btn-small btn-danger', textContent: 'Remove',
          'aria-label': `Remove knot ${i + 1}`, disabled: profile.length <= 2
        });
        remove.addEventListener('click', () => {
          if (profile.length <= 2) return;
          profile.splice(i, 1);
          renderTable();
          rows[Math.min(i, rows.length - 1)]?.y.focus();
          markEdited();
        });
        tableBody.appendChild(el('tr', null, [
          el('td', null, [fields.y]), el('td', null, [fields.throw]), el('td', null, [remove])
        ]));
      });
      draw();
    }

    function insertKnot(y, value) {
      const profile = event.throwProfile;
      if (profile.length >= PROFILE_MAX_KNOTS || profile.some(p => p.y === y)) return -1;
      const next = [...profile, { y, throw: value }].sort((a, b) => a.y - b.y);
      if (throwProfileProblem(next, bounds())) return -1;
      const at = next.findIndex(p => p.y === y);
      profile.splice(at, 0, next[at]);
      renderTable();
      markEdited();
      return at;
    }

    // Numeric-only users can add a point to the widest available interval,
    // then replace both coordinates exactly. Initial value keeps the curve.
    add.addEventListener('click', () => {
      const profile = event.throwProfile;
      const limits = bounds();
      if (throwProfileProblem(profile, limits) || profile.length >= PROFILE_MAX_KNOTS) return;
      const stops = [{ y: 0, throw: profile[0].throw }, ...profile, { y: limits.depth, throw: profile.at(-1).throw }];
      let a = stops[0], b = stops[1];
      for (let i = 1; i < stops.length - 1; i++) {
        if (stops[i + 1].y - stops[i].y > b.y - a.y) [a, b] = [stops[i], stops[i + 1]];
      }
      const at = insertKnot(a.y + (b.y - a.y) / 2, (a.throw + b.throw) / 2);
      if (at >= 0) rows[at].y.focus();
    });

    reset.addEventListener('click', () => {
      const limits = bounds();
      if (!limits) return;
      event.throwProfile = defaultThrowProfile(event.throw, limits);
      renderTable();
      markEdited();
    });
    enabled.addEventListener('change', () => {
      const limits = bounds();
      if (enabled.checked && !limits) {
        enabled.checked = false;
        setNote('Set a positive Y depth and Z extent first.', true);
        return;
      }
      if (enabled.checked) event.throwProfile = defaultThrowProfile(event.throw, limits);
      else delete event.throwProfile;
      settings.hidden = !enabled.checked;
      if (enabled.checked) renderTable();
      else setNote('Profile off. The fault uses its scalar throw.');
      markEdited();
    });

    function localPoint(e) {
      const rect = canvas.getBoundingClientRect();
      return [(e.clientX - rect.left) * canvas.width / rect.width, (e.clientY - rect.top) * canvas.height / rect.height];
    }
    const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
    const rounded = n => Math.round(n * 100) / 100;
    function fromPoint([cx, cy], plot) {
      const y = rounded((cx - PROFILE_PAD.left) / plot.pw * plot.limits.depth);
      const value = rounded((1 - 2 * (cy - PROFILE_PAD.top) / plot.ph) * plot.range);
      return {
        y: clamp(y, 0, plot.limits.depth),
        throw: clamp(value, -plot.limits.height, plot.limits.height)
      };
    }

    canvas.addEventListener('pointerdown', e => {
      if (drag || e.button !== 0 || !enabled.checked) return;
      const plot = plotState();
      if (!plot) return;
      const [cx, cy] = localPoint(e);
      if (cx < PROFILE_PAD.left - 10 || cx > PROFILE_PAD.left + plot.pw + 10 ||
          cy < PROFILE_PAD.top - 10 || cy > PROFILE_PAD.top + plot.ph + 10) return;
      let hit = -1, distance = 11;
      plot.profile.forEach((p, i) => {
        const [px, py] = xy(p.y, p.throw, plot);
        const d = Math.hypot(cx - px, cy - py);
        if (d < distance) { hit = i; distance = d; }
      });
      if (hit < 0) {
        const pt = fromPoint([cx, cy], plot);
        hit = insertKnot(pt.y, pt.throw);
      }
      if (hit < 0) return;
      drag = { index: hit, pointerId: e.pointerId, range: plot.range };
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener('pointermove', e => {
      if (!drag || e.pointerId !== drag.pointerId) return;
      const plot = plotState();
      if (!plot) return;
      const pt = fromPoint(localPoint(e), plot);
      const i = drag.index, profile = plot.profile;
      const knot = profile[i];
      // Crossing another knot would change interpolation ordering. Keep Y
      // unchanged in that case, but allow the requested vertical motion.
      if ((i === 0 || pt.y > profile[i - 1].y) && (i === profile.length - 1 || pt.y < profile[i + 1].y)) knot.y = pt.y;
      knot.throw = pt.throw;
      rows[i].y.value = String(knot.y);
      rows[i].throw.value = String(knot.throw);
      setNote(`Knot ${i + 1} updated. Solve the model to apply the profile.`);
      draw();
      markEdited();
    });
    const endDrag = e => {
      if (!drag || e.pointerId !== drag.pointerId) return;
      drag = null;
      if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
      draw();
    };
    canvas.addEventListener('pointerup', endDrag);
    canvas.addEventListener('pointercancel', endDrag);
    canvas.addEventListener('lostpointercapture', endDrag);
    if (enabled.checked) renderTable();
    else setNote('Profile off. The fault uses its scalar throw.');
    return outer;
  }

  function renderEventsList() {
    clearNode(dom.eventsList);
    const events = state.project.events;
    if (!events.length) {
      dom.eventsList.appendChild(
        el('p', { className: 'hint', textContent: 'No tectonic events defined. Model will contain undeformed strata above the basal horizon.' })
      );
      return;
    }

    events.forEach((ev, idx) => {
      const btnUp = el('button', { type: 'button', className: 'btn btn-small', textContent: '\u2191', disabled: idx === 0 });
      const btnDown = el('button', { type: 'button', className: 'btn btn-small', textContent: '\u2193', disabled: idx === events.length - 1 });
      const btnDel = el('button', { type: 'button', className: 'btn btn-small btn-danger', textContent: '\u2715' });

      btnUp.addEventListener('click', () => {
        const tmp = events[idx - 1];
        events[idx - 1] = events[idx];
        events[idx] = tmp;
        renderEventsList();
        markEdited();
      });
      btnDown.addEventListener('click', () => {
        const tmp = events[idx + 1];
        events[idx + 1] = events[idx];
        events[idx] = tmp;
        renderEventsList();
        markEdited();
      });
      btnDel.addEventListener('click', () => {
        events.splice(idx, 1);
        renderEventsList();
        markEdited();
      });

      const inpName = el('input', { type: 'text', value: ev.name || ev.type, maxlength: '64' });
      inpName.addEventListener('input', () => {
        ev.name = inpName.value;
        markEdited();
      });

      const fields = [
        el('label', { className: 'field field-wide' }, [
          el('span', { textContent: 'Event Name' }),
          inpName
        ])
      ];

      if (ev.type === 'fold') {
        fields.push(
          makeNumField('Axis x0 (m)', ev, 'x0', 25),
          makeNumField('Amplitude (m)', ev, 'amplitude', 5),
          makeNumField('Wavelength (m, >0)', ev, 'wavelength', 50, 1),
          makeNumField('Phase (rad)', ev, 'phase', 0.1),
          makeNumField('Envelope Width (m, 0=inf)', ev, 'envelopeWidth', 50, 0),
          makeNumField('Strike Slope (-5..5)', ev, 'strikeSlope', 0.02, -5, 5),
          makeNumField('yCenter (m)', ev, 'yCenter', 25),
          makeNumField('Strike Length (m, 0=inf)', ev, 'strikeLength', 50, 0)
        );
      } else if (ev.type === 'planarFault') {
        fields.push(
          makeNumField('Pivot x0 (m)', ev, 'x0', 25),
          makeNumField('Pivot z0 (m)', ev, 'z0', 25),
          makeNumField('Dip (deg, 5..89)', ev, 'dipDeg', 1, 5, 89),
          makeDipDirField(ev),
          makeNumField('Throw (m, +rev/-norm)', ev, 'throw', 10),
          makeNumField('Drag Width (m, 0=rigid)', ev, 'dragWidth', 25, 0),
          makeNumField('Strike Slope (-5..5)', ev, 'strikeSlope', 0.02, -5, 5),
          makeNumField('yCenter (m)', ev, 'yCenter', 25),
          makeNumField('Strike Length (m, 0=inf)', ev, 'strikeLength', 50, 0)
        );
      } else if (ev.type === 'listricFault') {
        fields.push(
          makeNumField('Top x0 (m)', ev, 'x0', 25),
          makeNumField('Top z0 (m)', ev, 'z0', 25),
          makeNumField('zDetachment (< z0, m)', ev, 'zDetachment', 20),
          makeNumField('Surface Dip (deg, <=89)', ev, 'surfaceDipDeg', 1, 2, 89),
          makeNumField('Min Dip (deg, 1..<surf)', ev, 'minDipDeg', 1, 1, 88),
          makeDipDirField(ev),
          makeNumField('Throw (m, +rev/-norm)', ev, 'throw', 10),
          makeNumField('Drag Width (m, 0=rigid)', ev, 'dragWidth', 25, 0),
          makeNumField('Strike Slope (-5..5)', ev, 'strikeSlope', 0.02, -5, 5),
          makeNumField('yCenter (m)', ev, 'yCenter', 25),
          makeNumField('Strike Length (m, 0=inf)', ev, 'strikeLength', 50, 0)
        );
      }

      const card = el('div', { className: 'item-card' }, [
        el('div', { className: 'item-head' }, [
          el('span', { className: 'item-title', textContent: `#${idx + 1} [${ev.type}] (bit ${1 << idx})` }),
          el('div', { className: 'btn-group' }, [btnUp, btnDown, btnDel])
        ]),
        el('div', { className: 'form-grid' }, fields),
        isFault(ev) ? renderThrowProfileEditor(ev, idx) : null
      ]);
      dom.eventsList.appendChild(card);
    });
  }

  function addEvent(type) {
    if (state.project.events.length >= state.limits.maxEvents) {
      showError('LIMIT', `Maximum ${state.limits.maxEvents} events allowed.`);
      return;
    }
    const d = state.project.domain;
    const h = d.zMax - d.zMin;
    let ev;
    if (type === 'fold') {
      ev = {
        type: 'fold',
        name: `Fold ${state.project.events.length + 1}`,
        x0: Math.round(d.width * 0.5),
        amplitude: Math.round(h * 0.06),
        wavelength: Math.round(d.width * 0.7),
        phase: 0,
        strikeSlope: 0,
        envelopeWidth: Math.round(d.width * 0.45),
        yCenter: Math.round(d.depth * 0.5),
        strikeLength: 0
      };
    } else if (type === 'planarFault') {
      ev = {
        type: 'planarFault',
        name: `Planar Fault ${state.project.events.length + 1}`,
        x0: Math.round(d.width * 0.4),
        z0: Math.round(d.zMin + h * 0.5),
        dipDeg: 55,
        dipDir: 1,
        strikeSlope: 0,
        throw: Math.round(h * 0.09),
        dragWidth: 0,
        yCenter: Math.round(d.depth * 0.5),
        strikeLength: 0
      };
    } else {
      ev = {
        type: 'listricFault',
        name: `Listric Fault ${state.project.events.length + 1}`,
        x0: Math.round(d.width * 0.62),
        z0: Math.round(d.zMin + h * 0.8),
        zDetachment: Math.round(d.zMin + h * 0.14),
        surfaceDipDeg: 62,
        minDipDeg: 10,
        dipDir: 1,
        strikeSlope: 0,
        throw: -Math.round(h * 0.1),
        dragWidth: Math.round(d.width * 0.22),
        yCenter: Math.round(d.depth * 0.5),
        strikeLength: 0
      };
    }
    state.project.events.push(ev);
    renderEventsList();
    markEdited();
  }

  // --- Backend API ---

  async function loadExample() {
    clearError();
    const request = ++state.requestVersion;
    try {
      const resp = await fetch('/api/example', { method: 'GET', cache: 'no-store' });
      const data = await resp.json();
      if (request !== state.requestVersion) return;
      if (!resp.ok) {
        const err = data && data.error ? data.error : { code: `HTTP_${resp.status}`, message: 'Failed to fetch example' };
        showError(err.code, err.message);
        return;
      }
      if (data.limits) state.limits = data.limits;
      resetMaterialInspection();
      state.project = data.project;
      if (!state.project.landscape.boundary) state.project.landscape.boundary = 'open';
      syncFormsFromProject();
      await solveCurrentProject();
    } catch (err) {
      if (request === state.requestVersion) showError('NETWORK_ERROR', err.message || 'Unable to reach local server');
    }
  }

  function decodeSolutionPayload(raw) {
    const arr = raw.arrays;
    const isB64 = raw.layout && raw.layout.encoding === 'base64';
    const decoded = {
      volume: isB64 ? decodeBase64TypedArray(arr.volume, Uint16Array) : Uint16Array.from(arr.volume),
      blocks: isB64 ? decodeBase64TypedArray(arr.blocks, Uint16Array) : Uint16Array.from(arr.blocks),
      initialSurface: isB64 ? decodeBase64TypedArray(arr.initialSurface, Float64Array) : Float64Array.from(arr.initialSurface),
      bedrock: isB64 ? decodeBase64TypedArray(arr.bedrock, Float64Array) : Float64Array.from(arr.bedrock),
      sediment: isB64 ? decodeBase64TypedArray(arr.sediment, Float64Array) : Float64Array.from(arr.sediment),
      topography: isB64 ? decodeBase64TypedArray(arr.topography, Float64Array) : Float64Array.from(arr.topography),
      active: isB64 ? decodeBase64TypedArray(arr.active, Uint8Array) : Uint8Array.from(arr.active),
      surfaceFlags: isB64 ? decodeBase64TypedArray(arr.surfaceFlags, Uint8Array) : Uint8Array.from(arr.surfaceFlags),
      flowArea: isB64 ? decodeBase64TypedArray(arr.flowArea, Float64Array) : Float64Array.from(arr.flowArea),
      flowSlope: isB64 ? decodeBase64TypedArray(arr.flowSlope, Float64Array) : Float64Array.from(arr.flowSlope)
    };

    const unitMap = new Map();
    const rgbMap = new Map();
    for (const u of raw.units) {
      unitMap.set(u.id, u);
      rgbMap.set(u.id, parseHexRgb(u.color));
    }

    return {
      ...raw,
      arrays: decoded,
      unitMap,
      rgbMap
    };
  }

  async function solveCurrentProject() {
    await solveStage(null);
  }

  async function solveStage(index) {
    if (!state.project) return;
    const request = ++state.requestVersion;
    const sig = JSON.stringify(state.project);
    const stage = replayStage(state.project, index);
    const solveInput = projectForStage(state.project, stage);
    state.replaySelection = stage.full ? null : stage.index;
    clearError();
    const limits = throwProfileBounds(solveInput.domain);
    for (const [index, event] of solveInput.events.entries()) {
      if (!isFault(event) || !isThrowProfileEnabled(event)) continue;
      const problem = throwProfileProblem(event.throwProfile, limits) || (!Number.isFinite(event.throw) ? 'Keep a finite scalar throw for when the profile is off.' : '');
      if (!problem) continue;
      showError('INVALID_THROW_PROFILE', `Fault ${index + 1}: ${problem}`);
      setStatus('error');
      return;
    }
    setStatus('solving');

    try {
      const resp = await fetch('/api/solve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ project: solveInput, encoding: 'base64' })
      });
      const data = await resp.json();
      if (request !== state.requestVersion || sig !== JSON.stringify(state.project)) return;
      if (!resp.ok) {
        const err = data && data.error ? data.error : { code: `HTTP_${resp.status}`, message: 'Solve failed' };
        if (err.limits) state.limits = err.limits;
        showError(err.code, err.message);
        setStatus('error');
        return;
      }

      // A legacy server can silently discard unknown fields. Never present its
      // scalar-only volume as a solve of a profile or overwrite the editor.
      if (solveInput.events.some((event, i) => isFault(event) && isThrowProfileEnabled(event) &&
          !sameThrowProfile(event.throwProfile, data.project?.events?.[i]?.throwProfile))) {
        showError('THROW_PROFILE_UNSUPPORTED', 'The solver did not preserve the throw profile. No model or project was replaced. Use a server that supports along-strike profiles.');
        setStatus('error');
        return;
      }
      const sol = decodeSolutionPayload(data);
      const previous = state.solution?.extents;
      state.solution = sol;
      state.displayedStage = stage;
      if (stage.full) state.project = JSON.parse(JSON.stringify(sol.project));
      state.solvedSignature = JSON.stringify(state.project);
      if (sol.budget && sol.budget.limits) state.limits = sol.budget.limits;

      // Clamp or initialize orthogonal cuts to full volume when dimensions change
      const ex = sol.extents;
      dom.rngCutX.max = String(ex.nx - 1);
      dom.rngCutY.max = String(ex.ny - 1);
      dom.rngCutZ.max = String(ex.nz - 1);
      if (previous?.nx !== ex.nx || state.cuts.ix >= ex.nx) state.cuts.ix = ex.nx - 1;
      if (previous?.ny !== ex.ny || state.cuts.iy >= ex.ny) state.cuts.iy = ex.ny - 1;
      if (previous?.nz !== ex.nz || state.cuts.iz >= ex.nz) state.cuts.iz = ex.nz - 1;
      dom.rngCutX.value = String(state.cuts.ix);
      dom.rngCutY.value = String(state.cuts.iy);
      dom.rngCutZ.value = String(state.cuts.iz);

      state.pick = null;
      state.measureA = null;
      state.measureB = null;
      state.meshDirty = true;

      if (stage.full) syncFormsFromProject();
      setStatus('solved');
      updateCutLabels();
      renderLegend();
      renderBudgetPanel();
      renderAssumptionsPanel();
      renderPickPanel();
      renderAllSections();
      render3D();
    } catch (err) {
      if (request !== state.requestVersion) return;
      showError('SOLVE_REQUEST_ERROR', err.message || 'Network or decode failure');
      setStatus('error');
    }
  }

  // --- 3D Renderer (WebGL2 Exposed-Face Mesher + Canvas 2D Fallback) ---

  let glCtx = null;
  let glProg = null;
  let glLineProg = null;
  let glVbo = null;
  let glLineVbo = null;
  let glVertCount = 0;
  let glLineVertCount = 0;

  function compileShader(gl, type, src) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      const log = gl.getShaderInfoLog(sh);
      gl.deleteShader(sh);
      throw new Error(`Shader compile error: ${log}`);
    }
    return sh;
  }

  function createProgram(gl, vsSrc, fsSrc) {
    const vs = compileShader(gl, gl.VERTEX_SHADER, vsSrc);
    const fs = compileShader(gl, gl.FRAGMENT_SHADER, fsSrc);
    const prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    gl.deleteShader(vs);
    gl.deleteShader(fs);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
      throw new Error(`Program link error: ${gl.getProgramInfoLog(prog)}`);
    }
    return prog;
  }

  function init3DRenderer() {
    const gl = dom.canvas3d.getContext('webgl2', { antialias: true, preserveDrawingBuffer: false });
    if (!gl) {
      dom.rendererBadge.textContent = 'Canvas 2D Orthographic Fallback';
      return;
    }
    try {
      const vsFace = `#version 300 es
        layout(location = 0) in vec3 aPos;
        layout(location = 1) in vec3 aColor;
        layout(location = 2) in float aShade;
        uniform mat4 uMvp;
        out vec3 vColor;
        void main() {
          gl_Position = uMvp * vec4(aPos, 1.0);
          vColor = aColor * aShade;
        }
      `;
      const fsFace = `#version 300 es
        precision mediump float;
        in vec3 vColor;
        out vec4 outColor;
        void main() {
          outColor = vec4(vColor, 1.0);
        }
      `;
      const vsLine = `#version 300 es
        layout(location = 0) in vec3 aPos;
        layout(location = 1) in vec3 aColor;
        uniform mat4 uMvp;
        out vec3 vColor;
        void main() {
          gl_Position = uMvp * vec4(aPos, 1.0);
          vColor = aColor;
        }
      `;
      const fsLine = `#version 300 es
        precision mediump float;
        in vec3 vColor;
        out vec4 outColor;
        void main() {
          outColor = vec4(vColor, 1.0);
        }
      `;
      glProg = createProgram(gl, vsFace, fsFace);
      glLineProg = createProgram(gl, vsLine, fsLine);
      glVbo = gl.createBuffer();
      glLineVbo = gl.createBuffer();
      glCtx = gl;
      dom.rendererBadge.textContent = 'WebGL2 Exposed-Face Mesher';
    } catch {
      glCtx = null;
      dom.rendererBadge.textContent = 'Canvas 2D Orthographic Fallback';
    }
  }

  function mat4Mul(a, b) {
    const out = new Float32Array(16);
    for (let c = 0; c < 4; c++) {
      for (let r = 0; r < 4; r++) {
        out[c * 4 + r] =
          a[0 * 4 + r] * b[c * 4 + 0] +
          a[1 * 4 + r] * b[c * 4 + 1] +
          a[2 * 4 + r] * b[c * 4 + 2] +
          a[3 * 4 + r] * b[c * 4 + 3];
      }
    }
    return out;
  }

  function mat4Perspective(fovRad, aspect, near, far) {
    const f = 1 / Math.tan(fovRad * 0.5);
    const nf = 1 / (near - far);
    const m = new Float32Array(16);
    m[0] = f / aspect;
    m[5] = f;
    m[10] = (far + near) * nf;
    m[11] = -1;
    m[14] = 2 * far * near * nf;
    return m;
  }

  function mat4LookAt(eye, target, up) {
    let fx = target[0] - eye[0];
    let fy = target[1] - eye[1];
    let fz = target[2] - eye[2];
    const fl = Math.hypot(fx, fy, fz) || 1;
    fx /= fl; fy /= fl; fz /= fl;

    let sx = fy * up[2] - fz * up[1];
    let sy = fz * up[0] - fx * up[2];
    let sz = fx * up[1] - fy * up[0];
    const sl = Math.hypot(sx, sy, sz) || 1;
    sx /= sl; sy /= sl; sz /= sl;

    const ux = sy * fz - sz * fy;
    const uy = sz * fx - sx * fz;
    const uz = sx * fy - sy * fx;

    const m = new Float32Array(16);
    m[0] = sx;  m[4] = sy;  m[8] = sz;   m[12] = -(sx * eye[0] + sy * eye[1] + sz * eye[2]);
    m[1] = ux;  m[5] = uy;  m[9] = uz;   m[13] = -(ux * eye[0] + uy * eye[1] + uz * eye[2]);
    m[2] = -fx; m[6] = -fy; m[10] = -fz; m[14] = (fx * eye[0] + fy * eye[1] + fz * eye[2]);
    m[3] = 0;   m[7] = 0;   m[11] = 0;   m[15] = 1;
    return m;
  }

  function materialKey(unit) {
    return `${unit.id}:${unit.name}`;
  }

  function materialIsVisible(sol, view, id) {
    if (id === AIR_ID) return false;
    const unit = sol.unitMap.get(id);
    return !unit || !view.hiddenMaterials.has(materialKey(unit));
  }

  function materialOffsets(sol, explode) {
    const ids = sol.units.map(unit => unit.id).filter(id => id !== AIR_ID);
    // Lithology IDs follow editable bottom-to-top layer order; reserved
    // basement and sediment IDs sit outside that sequence.
    ids.sort((a, b) => (a === BASEMENT_ID ? -1 : a) - (b === BASEMENT_ID ? -1 : b));
    const spreadM = sol.extents.height * explode;
    const last = ids.length - 1;
    return new Map(ids.map((id, rank) => [id, last > 0 ? (rank / last - 0.5) * spreadM : 0]));
  }

  const VOXEL_FACES = [
    [0, 0, 1, [4, 5, 6, 7], 1.0],
    [0, 0, -1, [0, 3, 2, 1], 0.52],
    [1, 0, 0, [1, 2, 6, 5], 0.86],
    [-1, 0, 0, [0, 4, 7, 3], 0.72],
    [0, 1, 0, [3, 7, 6, 2], 0.78],
    [0, -1, 0, [0, 1, 5, 4], 0.92]
  ];

  function visitVisibleVoxelFaces(sol, cuts, view, stride, limit, emit) {
    const ex = sol.extents;
    const { nx, ny, nz } = ex;
    const { volume, blocks } = sol.arrays;
    const cutX = Math.min(nx - 1, cuts.ix);
    const cutY = Math.min(ny - 1, cuts.iy);
    const cutZ = Math.min(nz - 1, cuts.iz);
    const sx = Math.ceil((cutX + 1) / stride);
    const sy = Math.ceil((cutY + 1) / stride);
    const sz = Math.ceil((cutZ + 1) / stride);
    const offsets = materialOffsets(sol, view.explode);
    const visible = new Set(sol.units.filter(u => materialIsVisible(sol, view, u.id)).map(u => u.id));
    const separated = view.explode > 0 && offsets.size > 1;

    // Clip against source voxel indices before any displacement. Even the
    // coarsened mesh ends exactly on the selected voxel boundary; its final
    // stride step samples that cut voxel rather than a voxel outside it.
    const sampleIndex = (g, count, cut) => g === count - 1 ? cut : g * stride;
    const index = (gx, gy, gz) => sampleIndex(gx, sx, cutX) + nx *
      (sampleIndex(gy, sy, cutY) + ny * sampleIndex(gz, sz, cutZ));
    function retainedMaterial(gx, gy, gz) {
      if (gx < 0 || gy < 0 || gz < 0 || gx >= sx || gy >= sy || gz >= sz) return AIR_ID;
      return volume[index(gx, gy, gz)];
    }

    let count = 0;
    for (let gz = 0; gz < sz; gz++) {
      const baseZ = gz * stride * ex.dz;
      const topZ = Math.min((gz + 1) * stride, cutZ + 1) * ex.dz;
      for (let gy = 0; gy < sy; gy++) {
        const y0 = gy * stride * ex.dy;
        const y1 = Math.min((gy + 1) * stride, cutY + 1) * ex.dy;
        for (let gx = 0; gx < sx; gx++) {
          const i = index(gx, gy, gz);
          const id = volume[i];
          if (!visible.has(id)) continue;
          let corners;
          for (const [dx, dy, dz, cornerIndices, shade] of VOXEL_FACES) {
            const neighbor = retainedMaterial(gx + dx, gy + dy, gz + dz);
            if (visible.has(neighbor) && (!separated || offsets.get(neighbor) === offsets.get(id))) continue;
            if (count === limit) return { count, truncated: true };
            if (!corners) {
              const x0 = gx * stride * ex.dx;
              const x1 = Math.min((gx + 1) * stride, cutX + 1) * ex.dx;
              const shift = offsets.get(id) || 0;
              const z0 = baseZ + shift;
              const z1 = topZ + shift;
              corners = [
                [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]
              ];
            }
            emit(id, blocks[i], corners, cornerIndices, shade);
            count++;
          }
        }
      }
    }
    return { count, truncated: false };
  }

  function buildExposedFaceMesh() {
    const sol = state.solution;
    if (!sol || !glCtx) return;
    const ex = sol.extents;
    const maxSpan = Math.max(ex.width, ex.depth, ex.height * state.view.vExag) || 1;
    const activeCells = (state.cuts.ix + 1) * (state.cuts.iy + 1) * (state.cuts.iz + 1);
    const stride = activeCells > 600000 ? 2 : 1;

    // 7 floats per vertex (x, y, z, r, g, b, shade), 6 vertices per quad.
    let capQuads = 16384;
    let buf = new Float32Array(capQuads * 42);
    let quadCount = 0;
    const triangles = [0, 1, 2, 0, 2, 3];
    const stats = visitVisibleVoxelFaces(sol, state.cuts, state.view, stride, MAX_QUADS, (id, block, corners, indices, shade) => {
      if (quadCount >= capQuads) {
        capQuads = Math.min(MAX_QUADS, capQuads * 2);
        const next = new Float32Array(capQuads * 42);
        next.set(buf);
        buf = next;
      }
      let [r, g, b] = sol.rgbMap.get(id) || [0.6, 0.6, 0.6];
      if (state.view.blockShade && block > 0) {
        const bitMod = ((block * 37) % 5) * 0.04;
        r = Math.min(1, r * 0.85 + 0.14 + bitMod);
        g = Math.max(0, g * 0.88);
        b = Math.min(1, b * 0.9 + 0.08);
      }
      let o = quadCount * 42;
      for (const vertex of triangles) {
        const pt = corners[indices[vertex]];
        buf[o++] = (pt[0] - ex.width * 0.5) / maxSpan;
        buf[o++] = (pt[1] - ex.depth * 0.5) / maxSpan;
        buf[o++] = ((pt[2] - ex.height * 0.5) * state.view.vExag) / maxSpan;
        buf[o++] = r; buf[o++] = g; buf[o++] = b; buf[o++] = shade;
      }
      quadCount++;
    });

    glCtx.bindBuffer(glCtx.ARRAY_BUFFER, glVbo);
    glCtx.bufferData(glCtx.ARRAY_BUFFER, buf.subarray(0, quadCount * 42), glCtx.STATIC_DRAW);
    glVertCount = quadCount * 6;
    state.meshStride = stride;
    state.meshQuadCount = quadCount;
    state.meshTruncated = stats.truncated;

    // Domain wireframe box + XYZ axes (X=red, Y=green, Z=blue upwards)
    const hx = 0.5 * (ex.width / maxSpan);
    const hy = 0.5 * (ex.depth / maxSpan);
    const hz = 0.5 * ((ex.height * state.view.vExag) / maxSpan);
    const lines = [];
    function addLine(a, b, c) {
      lines.push(a[0], a[1], a[2], c[0], c[1], c[2], b[0], b[1], b[2], c[0], c[1], c[2]);
    }
    const gCol = [0.35, 0.45, 0.56];
    const corners = [
      [-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
      [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz]
    ];
    const edges = [
      [0, 1], [1, 2], [2, 3], [3, 0],
      [4, 5], [5, 6], [6, 7], [7, 4],
      [0, 4], [1, 5], [2, 6], [3, 7]
    ];
    for (const [i, j] of edges) addLine(corners[i], corners[j], gCol);

    // Axis triad at origin corner (-hx, -hy, -hz)
    const axLen = 0.22;
    addLine([-hx, -hy, -hz], [-hx + axLen, -hy, -hz], [0.95, 0.3, 0.3]);
    addLine([-hx, -hy, -hz], [-hx, -hy + axLen, -hz], [0.3, 0.9, 0.4]);
    addLine([-hx, -hy, -hz], [-hx, -hy, -hz + axLen], [0.35, 0.65, 1.0]);

    const lineArr = new Float32Array(lines);
    glCtx.bindBuffer(glCtx.ARRAY_BUFFER, glLineVbo);
    glCtx.bufferData(glCtx.ARRAY_BUFFER, lineArr, glCtx.STATIC_DRAW);
    glLineVertCount = lineArr.length / 6;
    state.meshDirty = false;
  }

  function render3DCanvasFallback() {
    const canvas = dom.canvas3d;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const w = canvas.width;
    const h = canvas.height;
    ctx.fillStyle = '#101720';
    ctx.fillRect(0, 0, w, h);

    const sol = state.solution;
    if (!sol) return;
    const ex = sol.extents;
    const sinY = Math.sin(state.view.yaw);
    const cosY = Math.cos(state.view.yaw);
    const sinP = Math.sin(state.view.pitch);
    const cosP = Math.cos(state.view.pitch);
    const cameraDist = state.view.dist * (1 + 0.4 * state.view.explode);
    const scale = (Math.min(w, h) * 1.06) / cameraDist;
    const maxSpan = Math.max(ex.width, ex.depth, ex.height * state.view.vExag) || 1;

    function projectFacePoint(pt) {
      const x = (pt[0] - ex.width * 0.5) / maxSpan;
      const y = (pt[1] - ex.depth * 0.5) / maxSpan;
      const z = ((pt[2] - ex.height * 0.5) * state.view.vExag) / maxSpan;
      const toward = x * cosY + y * sinY;
      const screenX = y * cosY - x * sinY;
      return [w * 0.5 + screenX * scale, h * 0.5 - (z * cosP - toward * sinP) * scale,
        toward * cosP + z * sinP];
    }

    // Painter's order: same bounded, visibility-aware faces as WebGL,
    // not a second approximation to where the geological cut is made.
    const stride = Math.max(1, Math.ceil(Math.max(ex.nx, ex.ny, ex.nz) / 52));
    const faces = [];
    const stats = visitVisibleVoxelFaces(sol, state.cuts, state.view, stride, 60000, (id, block, corners, indices, shade) => {
      const projected = indices.map(i => projectFacePoint(corners[i]));
      const depth = projected.reduce((sum, p) => sum + p[2], 0) / 4;
      let [r, g, b] = sol.rgbMap.get(id) || [0.6, 0.6, 0.6];
      if (state.view.blockShade && block > 0) {
        r = Math.min(1, r * 0.85 + 0.14);
        g *= 0.88;
        b = Math.min(1, b * 0.9 + 0.08);
      }
      const color = [r, g, b].map(value => Math.round(255 * shade * value));
      faces.push({ projected, depth, color });
    });
    faces.sort((a, b) => a.depth - b.depth);
    for (const { projected, color } of faces) {
      ctx.beginPath();
      ctx.moveTo(projected[0][0], projected[0][1]);
      for (let i = 1; i < projected.length; i++) ctx.lineTo(projected[i][0], projected[i][1]);
      ctx.closePath();
      ctx.fillStyle = `rgb(${color.join(',')})`;
      ctx.fill();
    }
    dom.hud3d.textContent =
      `Canvas fallback | Faces: ${fmtInt(stats.count)}` +
      (stride > 1 ? ` (stride ${stride})` : '') +
      (stats.truncated ? ' | Render limit reached; use exact 2D sections' : '');
  }

  function render3D() {
    const canvas = dom.canvas3d;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = canvas.getBoundingClientRect();
    const targetW = Math.max(300, Math.round(rect.width * dpr));
    const targetH = Math.max(240, Math.round(rect.height * dpr));
    if (canvas.width !== targetW || canvas.height !== targetH) {
      canvas.width = targetW;
      canvas.height = targetH;
    }

    if (!glCtx) {
      render3DCanvasFallback();
      return;
    }

    const gl = glCtx;
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0.063, 0.09, 0.125, 1.0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    if (!state.solution) return;

    if (state.meshDirty) buildExposedFaceMesh();

    const distance = state.view.dist * (1 + 0.4 * state.view.explode);
    const eye = [
      distance * Math.cos(state.view.pitch) * Math.cos(state.view.yaw),
      distance * Math.cos(state.view.pitch) * Math.sin(state.view.yaw),
      distance * Math.sin(state.view.pitch)
    ];
    const viewM = mat4LookAt(eye, [0, 0, 0], [0, 0, 1]);
    const projM = mat4Perspective((42 * Math.PI) / 180, canvas.width / canvas.height, 0.05, 25);
    const mvp = mat4Mul(projM, viewM);

    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);
    gl.disable(gl.CULL_FACE);

    // Draw exposed voxel faces
    if (glVertCount > 0) {
      gl.useProgram(glProg);
      gl.uniformMatrix4fv(gl.getUniformLocation(glProg, 'uMvp'), false, mvp);
      gl.bindBuffer(gl.ARRAY_BUFFER, glVbo);
      const strideBytes = 7 * 4;
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 3, gl.FLOAT, false, strideBytes, 0);
      gl.enableVertexAttribArray(1);
      gl.vertexAttribPointer(1, 3, gl.FLOAT, false, strideBytes, 3 * 4);
      gl.enableVertexAttribArray(2);
      gl.vertexAttribPointer(2, 1, gl.FLOAT, false, strideBytes, 6 * 4);
      gl.drawArrays(gl.TRIANGLES, 0, glVertCount);
    }

    // Draw domain bounding box & XYZ axes
    if (glLineVertCount > 0) {
      gl.useProgram(glLineProg);
      gl.uniformMatrix4fv(gl.getUniformLocation(glLineProg, 'uMvp'), false, mvp);
      gl.bindBuffer(gl.ARRAY_BUFFER, glLineVbo);
      const lStride = 6 * 4;
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 3, gl.FLOAT, false, lStride, 0);
      gl.enableVertexAttribArray(1);
      gl.vertexAttribPointer(1, 3, gl.FLOAT, false, lStride, 3 * 4);
      gl.disableVertexAttribArray(2);
      gl.drawArrays(gl.LINES, 0, glLineVertCount);
    }

    dom.hud3d.textContent =
      `Drag: orbit | Wheel: zoom | Faces: ${fmtInt(state.meshQuadCount)}` +
      (state.meshStride > 1 ? ` (stride ${state.meshStride})` : '') +
      (state.meshTruncated ? ' | Render limit reached; use exact 2D sections' : '') +
      ` | X=Red Y=Green Z=Blue (up)`;
  }

  function updateExplosionLabel() {
    if (!state.solution) return;
    const spread = state.solution.extents.height * state.view.explode;
    dom.lblExplode.textContent = spread === 0 ? '0% · assembled' : `${Math.round(100 * state.view.explode)}% · ${fmtNum(spread, 1)} m total vertical spread`;
    dom.rngExplode.value = String(Math.round(state.view.explode * 100));
    dom.rngExplode.setAttribute('aria-valuetext', dom.lblExplode.textContent);
  }

  function resetMaterialInspection() {
    state.view.hiddenMaterials.clear();
    state.view.explode = 0;
    state.meshDirty = true;
  }

  function renderMaterialControls() {
    clearNode(dom.materialControls);
    const sol = state.solution;
    dom.rngExplode.disabled = !sol;
    dom.btnResetMaterials.disabled = !sol;
    if (!sol) {
      dom.rngExplode.value = '0';
      dom.lblExplode.textContent = '0% · assembled';
      dom.materialControls.textContent = 'Solve the project to inspect its materials.';
      return;
    }
    for (const unit of sol.units) {
      if (unit.id === AIR_ID) continue;
      const key = materialKey(unit);
      const input = el('input', { type: 'checkbox', checked: !state.view.hiddenMaterials.has(key) });
      const swatch = el('span', { className: 'swatch', 'aria-hidden': 'true' });
      swatch.style.backgroundColor = unit.color;
      input.addEventListener('change', () => {
        if (input.checked) state.view.hiddenMaterials.delete(key);
        else state.view.hiddenMaterials.add(key);
        state.meshDirty = true;
        render3D();
      });
      dom.materialControls.appendChild(el('label', { className: 'material-choice' }, [
        input, swatch, el('span', { textContent: unit.name })
      ]));
    }
    updateExplosionLabel();
  }

  function init3DControls() {
    const canvas = dom.canvas3d;
    let dragging = false;
    let lastX = 0;
    let lastY = 0;

    canvas.addEventListener('pointerdown', (evt) => {
      dragging = true;
      lastX = evt.clientX;
      lastY = evt.clientY;
      canvas.setPointerCapture(evt.pointerId);
    });

    canvas.addEventListener('pointermove', (evt) => {
      if (!dragging) return;
      const dx = evt.clientX - lastX;
      const dy = evt.clientY - lastY;
      lastX = evt.clientX;
      lastY = evt.clientY;
      state.view.yaw -= dx * 0.008;
      state.view.pitch = Math.max(-1.48, Math.min(1.48, state.view.pitch + dy * 0.008));
      render3D();
    });

    function endOrbit(evt) {
      if (!dragging) return;
      dragging = false;
      if (canvas.hasPointerCapture(evt.pointerId)) canvas.releasePointerCapture(evt.pointerId);
    }
    canvas.addEventListener('pointerup', endOrbit);
    canvas.addEventListener('pointercancel', endOrbit);

    canvas.addEventListener('wheel', (evt) => {
      evt.preventDefault();
      const factor = evt.deltaY > 0 ? 1.08 : 0.92;
      state.view.dist = Math.max(0.7, Math.min(5.0, state.view.dist * factor));
      render3D();
    }, { passive: false });

    dom.btnZoomIn.addEventListener('click', () => {
      state.view.dist = Math.max(0.7, state.view.dist * 0.85);
      render3D();
    });
    dom.btnZoomOut.addEventListener('click', () => {
      state.view.dist = Math.min(5.0, state.view.dist * 1.18);
      render3D();
    });
    dom.btnResetView.addEventListener('click', () => {
      state.view.yaw = -0.75;
      state.view.pitch = 0.48;
      state.view.dist = 2.05;
      render3D();
    });

    dom.rngExplode.addEventListener('input', () => {
      state.view.explode = Number(dom.rngExplode.value) / 100;
      updateExplosionLabel();
      state.meshDirty = true;
      render3D();
    });
    dom.btnResetMaterials.addEventListener('click', () => {
      resetMaterialInspection();
      renderMaterialControls();
      render3D();
    });
    dom.chkBlockShade.addEventListener('change', () => {
      state.view.blockShade = dom.chkBlockShade.checked;
      state.meshDirty = true;
      render3D();
      renderAllSections();
    });
    dom.selVexag.addEventListener('change', () => {
      state.view.vExag = parseFloat(dom.selVexag.value) || 1.0;
      state.meshDirty = true;
      render3D();
    });

    const onCutChange = () => {
      state.cuts.ix = parseInt(dom.rngCutX.value, 10) || 0;
      state.cuts.iy = parseInt(dom.rngCutY.value, 10) || 0;
      state.cuts.iz = parseInt(dom.rngCutZ.value, 10) || 0;
      state.meshDirty = true;
      updateCutLabels();
      renderAllSections();
      render3D();
    };
    dom.rngCutX.addEventListener('input', onCutChange);
    dom.rngCutY.addEventListener('input', onCutChange);
    dom.rngCutZ.addEventListener('input', onCutChange);
  }

  function updateCutLabels() {
    if (!state.solution) return;
    const ex = state.solution.extents;
    const xc = (state.cuts.ix + 0.5) * ex.dx;
    const yc = (state.cuts.iy + 0.5) * ex.dy;
    const zc = ex.zMin + (state.cuts.iz + 0.5) * ex.dz;
    dom.lblCutX.textContent = `${fmtNum(xc, 1)} m (ix=${state.cuts.ix})`;
    dom.lblCutY.textContent = `${fmtNum(yc, 1)} m (iy=${state.cuts.iy})`;
    dom.lblCutZ.textContent = `${fmtNum(zc, 1)} m (iz=${state.cuts.iz})`;
    dom.lblSecXZ.textContent = `y = ${fmtNum(yc, 1)} m`;
    dom.lblSecYZ.textContent = `x = ${fmtNum(xc, 1)} m`;
    dom.lblSecXY.textContent = `z = ${fmtNum(zc, 1)} m`;
  }

  // --- 2D Orthogonal Sections & Interactive Pick/Measure ---

  const SEC_PAD = { left: 38, right: 8, top: 8, bottom: 22 };

  function drawSectionCanvas(canvas, mode) {
    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = '#f8fafc';
    ctx.fillRect(0, 0, w, h);

    const sol = state.solution;
    if (!sol) return;
    const ex = sol.extents;
    const vol = sol.arrays.volume;
    const blk = sol.arrays.blocks;

    const plotW = w - SEC_PAD.left - SEC_PAD.right;
    const plotH = h - SEC_PAD.top - SEC_PAD.bottom;

    let nu, nv, uMax, vMin, vMax, uLabel, vLabel;
    if (mode === 'xz') {
      nu = ex.nx; nv = ex.nz; uMax = ex.width; vMin = ex.zMin; vMax = ex.zMax; uLabel = 'X'; vLabel = 'Z';
    } else if (mode === 'yz') {
      nu = ex.ny; nv = ex.nz; uMax = ex.depth; vMin = ex.zMin; vMax = ex.zMax; uLabel = 'Y'; vLabel = 'Z';
    } else {
      nu = ex.nx; nv = ex.ny; uMax = ex.width; vMin = 0; vMax = ex.depth; uLabel = 'X'; vLabel = 'Y';
    }

    const cw = plotW / nu;
    const ch = plotH / nv;

    for (let iv = 0; iv < nv; iv++) {
      const py = SEC_PAD.top + (nv - 1 - iv) * ch;
      for (let iu = 0; iu < nu; iu++) {
        let ix, iy, iz;
        if (mode === 'xz') { ix = iu; iy = state.cuts.iy; iz = iv; }
        else if (mode === 'yz') { ix = state.cuts.ix; iy = iu; iz = iv; }
        else { ix = iu; iy = iv; iz = state.cuts.iz; }

        const idx = ix + ex.nx * (iy + ex.ny * iz);
        const id = vol[idx];
        const u = sol.unitMap.get(id);
        let fill = id === AIR_ID ? '#eef4fa' : (u ? u.color : '#8899aa');
        ctx.fillStyle = fill;
        ctx.fillRect(SEC_PAD.left + iu * cw, py, Math.ceil(cw), Math.ceil(ch));

        if (state.view.blockShade && id !== AIR_ID && blk[idx] > 0) {
          ctx.fillStyle = 'rgba(20, 40, 80, 0.16)';
          ctx.fillRect(SEC_PAD.left + iu * cw, py, Math.ceil(cw), Math.ceil(ch));
        }
      }
    }

    // Overlay initial structural surface (dashed) and final bedrock (solid) on XZ and YZ
    if (mode === 'xz' || mode === 'yz') {
      const drawSurfaceLine = (arr, color, dashed) => {
        ctx.beginPath();
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.5;
        ctx.setLineDash(dashed ? [4, 3] : []);
        let started = false;
        for (let iu = 0; iu < nu; iu++) {
          const col = mode === 'xz' ? (iu + ex.nx * state.cuts.iy) : (state.cuts.ix + ex.nx * iu);
          if (!sol.arrays.active[col]) { started = false; continue; }
          const zVal = arr[col];
          const sx = SEC_PAD.left + (iu + 0.5) * cw;
          const sy = SEC_PAD.top + (1 - (zVal - ex.zMin) / ex.height) * plotH;
          if (!started) { ctx.moveTo(sx, sy); started = true; }
          else ctx.lineTo(sx, sy);
        }
        ctx.stroke();
        ctx.setLineDash([]);
      };
      drawSurfaceLine(sol.arrays.initialSurface, '#1e293b', true);
      drawSurfaceLine(sol.arrays.bedrock, '#b91c1c', false);
    }

    // Orthogonal cut crosshairs
    ctx.strokeStyle = 'rgba(29, 95, 167, 0.7)';
    ctx.lineWidth = 1;
    ctx.setLineDash([3, 3]);
    if (mode === 'xz') {
      const cx = SEC_PAD.left + (state.cuts.ix + 0.5) * cw;
      const cz = SEC_PAD.top + (nv - 1 - state.cuts.iz + 0.5) * ch;
      ctx.beginPath(); ctx.moveTo(cx, SEC_PAD.top); ctx.lineTo(cx, SEC_PAD.top + plotH); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(SEC_PAD.left, cz); ctx.lineTo(SEC_PAD.left + plotW, cz); ctx.stroke();
    } else if (mode === 'yz') {
      const cy = SEC_PAD.left + (state.cuts.iy + 0.5) * cw;
      const cz = SEC_PAD.top + (nv - 1 - state.cuts.iz + 0.5) * ch;
      ctx.beginPath(); ctx.moveTo(cy, SEC_PAD.top); ctx.lineTo(cy, SEC_PAD.top + plotH); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(SEC_PAD.left, cz); ctx.lineTo(SEC_PAD.left + plotW, cz); ctx.stroke();
    } else {
      const cx = SEC_PAD.left + (state.cuts.ix + 0.5) * cw;
      const cy = SEC_PAD.top + (nv - 1 - state.cuts.iy + 0.5) * ch;
      ctx.beginPath(); ctx.moveTo(cx, SEC_PAD.top); ctx.lineTo(cx, SEC_PAD.top + plotH); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(SEC_PAD.left, cy); ctx.lineTo(SEC_PAD.left + plotW, cy); ctx.stroke();
    }
    ctx.setLineDash([]);

    // Draw pick & measurement markers if in this slice
    const drawMarker = (pt, color) => {
      if (!pt) return;
      let mu = -1, mv = -1;
      if (mode === 'xz' && pt.iy === state.cuts.iy) { mu = pt.ix; mv = pt.iz; }
      else if (mode === 'yz' && pt.ix === state.cuts.ix) { mu = pt.iy; mv = pt.iz; }
      else if (mode === 'xy' && pt.iz === state.cuts.iz) { mu = pt.ix; mv = pt.iy; }
      if (mu < 0) return;
      const px = SEC_PAD.left + (mu + 0.5) * cw;
      const py = SEC_PAD.top + (nv - 1 - mv + 0.5) * ch;
      ctx.beginPath();
      ctx.arc(px, py, 4.5, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.fill();
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.5;
      ctx.stroke();
      return [px, py];
    };

    const pA = drawMarker(state.measureA, '#d97706');
    const pB = drawMarker(state.measureB, '#dc2626');
    if (pA && pB) {
      ctx.beginPath();
      ctx.moveTo(pA[0], pA[1]);
      ctx.lineTo(pB[0], pB[1]);
      ctx.strokeStyle = '#dc2626';
      ctx.lineWidth = 1.8;
      ctx.stroke();
    }
    drawMarker(state.pick, '#111827');

    // Border & axis ticks
    ctx.strokeStyle = '#94a3b8';
    ctx.lineWidth = 1;
    ctx.strokeRect(SEC_PAD.left, SEC_PAD.top, plotW, plotH);

    ctx.fillStyle = '#475569';
    ctx.font = '10px ui-monospace, monospace';
    ctx.textAlign = 'left';
    ctx.fillText(`0`, SEC_PAD.left, h - 6);
    ctx.textAlign = 'center';
    ctx.fillText(`${uLabel} (m)`, SEC_PAD.left + plotW * 0.5, h - 6);
    ctx.textAlign = 'right';
    ctx.fillText(`${Math.round(uMax)}`, SEC_PAD.left + plotW, h - 6);

    ctx.textAlign = 'right';
    ctx.fillText(`${Math.round(vMax)}`, SEC_PAD.left - 4, SEC_PAD.top + 9);
    ctx.fillText(`${vLabel}`, SEC_PAD.left - 4, SEC_PAD.top + plotH * 0.5 + 3);
    ctx.fillText(`${Math.round(vMin)}`, SEC_PAD.left - 4, SEC_PAD.top + plotH);
  }

  function renderAllSections() {
    drawSectionCanvas(dom.canvasSecXZ, 'xz');
    drawSectionCanvas(dom.canvasSecYZ, 'yz');
    drawSectionCanvas(dom.canvasSecXY, 'xy');
  }

  function bindSectionPick(canvas, mode) {
    canvas.addEventListener('click', (evt) => {
      const sol = state.solution;
      if (!sol) return;
      const ex = sol.extents;
      const rect = canvas.getBoundingClientRect();
      const cx = ((evt.clientX - rect.left) / rect.width) * canvas.width;
      const cy = ((evt.clientY - rect.top) / rect.height) * canvas.height;
      const plotW = canvas.width - SEC_PAD.left - SEC_PAD.right;
      const plotH = canvas.height - SEC_PAD.top - SEC_PAD.bottom;
      const uFrac = (cx - SEC_PAD.left) / plotW;
      const vFrac = 1 - (cy - SEC_PAD.top) / plotH;
      if (uFrac < 0 || uFrac > 1 || vFrac < 0 || vFrac > 1) return;

      let ix, iy, iz;
      if (mode === 'xz') {
        ix = Math.min(ex.nx - 1, Math.max(0, Math.floor(uFrac * ex.nx)));
        iy = state.cuts.iy;
        iz = Math.min(ex.nz - 1, Math.max(0, Math.floor(vFrac * ex.nz)));
      } else if (mode === 'yz') {
        ix = state.cuts.ix;
        iy = Math.min(ex.ny - 1, Math.max(0, Math.floor(uFrac * ex.ny)));
        iz = Math.min(ex.nz - 1, Math.max(0, Math.floor(vFrac * ex.nz)));
      } else {
        ix = Math.min(ex.nx - 1, Math.max(0, Math.floor(uFrac * ex.nx)));
        iy = Math.min(ex.ny - 1, Math.max(0, Math.floor(vFrac * ex.ny)));
        iz = state.cuts.iz;
      }

      const pt = {
        ix, iy, iz,
        x: (ix + 0.5) * ex.dx,
        y: (iy + 0.5) * ex.dy,
        z: ex.zMin + (iz + 0.5) * ex.dz
      };

      if (evt.shiftKey) {
        if (!state.measureA || state.measureB) {
          state.measureA = pt;
          state.measureB = null;
        } else {
          state.measureB = pt;
        }
      }
      state.pick = pt;
      renderPickPanel();
      renderAllSections();
    });
  }

  // --- Info Panels (Pick, Legend, Budget, Assumptions) ---

  function makeKvRow(k, v, warn) {
    return el('div', { className: 'kv-row' }, [
      el('span', { className: 'kv-key', textContent: k }),
      el('span', { className: warn ? 'kv-val kv-warn' : 'kv-val', textContent: v })
    ]);
  }

  function renderPickPanel() {
    clearNode(dom.pickPanel);
    const sol = state.solution;
    if (!sol || !state.pick) {
      dom.pickPanel.appendChild(
        el('span', { className: 'hint', textContent: 'Click any 2D orthogonal section to inspect voxel coordinates, unit ID, fault block, and surface column data.' })
      );
      return;
    }

    const ex = sol.extents;
    const p = state.pick;
    const idx = p.ix + ex.nx * (p.iy + ex.ny * p.iz);
    const col = p.ix + ex.nx * p.iy;
    const id = sol.arrays.volume[idx];
    const block = sol.arrays.blocks[idx];
    const unit = sol.unitMap.get(id);

    const hwEvents = [];
    for (let i = 0; i < sol.project.events.length; i++) {
      if ((block & (1 << i)) !== 0) hwEvents.push(sol.project.events[i].name);
    }

    dom.pickPanel.appendChild(makeKvRow('Voxel Center (x, y, z)', `${fmtNum(p.x, 1)}, ${fmtNum(p.y, 1)}, ${fmtNum(p.z, 1)} m`));
    dom.pickPanel.appendChild(makeKvRow('Grid Index (ix, iy, iz)', `${p.ix}, ${p.iy}, ${p.iz} (\u00B1${fmtNum(sol.gridCoarseness.maxNearestErrorM, 1)} m)`));
    dom.pickPanel.appendChild(makeKvRow('Material Unit', `ID ${id} \u2014 ${unit ? unit.name : 'Unknown'}`));
    dom.pickPanel.appendChild(makeKvRow('Fault Block Bitmask', `${block}${hwEvents.length ? ' (HW: ' + hwEvents.join(', ') + ')' : ' (footwall/undeformed)'}`));
    dom.pickPanel.appendChild(makeKvRow('Initial Structural Surface', `${fmtNum(sol.arrays.initialSurface[col], 2)} m`));
    dom.pickPanel.appendChild(makeKvRow('Final Bedrock / Topography', `${fmtNum(sol.arrays.bedrock[col], 2)} m / ${fmtNum(sol.arrays.topography[col], 2)} m`));
    dom.pickPanel.appendChild(makeKvRow('Deposited Sediment', `${fmtNum(sol.arrays.sediment[col], 2)} m`));
    dom.pickPanel.appendChild(makeKvRow('Drainage Area / Slope', `${fmtNum(sol.arrays.flowArea[col], 0)} m\u00B2 / ${fmtNum(sol.arrays.flowSlope[col], 4)}`));

    if (state.measureA && state.measureB) {
      const a = state.measureA;
      const b = state.measureB;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dz = b.z - a.z;
      const horiz = Math.hypot(dx, dy);
      const dist = Math.hypot(horiz, dz);
      const dipDeg = horiz > 0 ? (Math.atan2(Math.abs(dz), horiz) * 180) / Math.PI : 90;
      dom.pickPanel.appendChild(makeKvRow('Measure \u0394L (3D)', `${fmtNum(dist, 2)} m (\u0394x=${fmtNum(dx, 1)}, \u0394y=${fmtNum(dy, 1)}, \u0394z=${fmtNum(dz, 1)} m)`));
      dom.pickPanel.appendChild(makeKvRow('Apparent Dip Angle', `${fmtNum(dipDeg, 1)}\u00B0`));
    }
  }

  function renderLegend() {
    renderMaterialControls();
    clearNode(dom.legendPanel);
    const sol = state.solution;
    if (!sol) return;
    for (const u of sol.units) {
      const swatch = el('span', { className: 'swatch' });
      swatch.style.backgroundColor = u.color;
      const label = u.thicknessM ? `${u.name} (ID ${u.id}, ${u.thicknessM} m)` : `${u.name} (ID ${u.id})`;
      const volText = `${fmtNum(u.volumeM3, 2)} m\u00B3 (${(u.gridFraction * 100).toFixed(1)}%)`;
      dom.legendPanel.appendChild(
        el('div', { className: 'legend-row' }, [
          swatch,
          el('span', { textContent: label }),
          el('span', { className: 'legend-vol', textContent: volText })
        ])
      );
    }
  }

  function renderBudgetPanel() {
    clearNode(dom.budgetPanel);
    const sol = state.solution;
    if (!sol) return;
    const b = sol.budget;
    const lt = b.landscape.total;
    const clip = sol.metadata.clipping;

    dom.solveMeta.textContent = `Solved in ${fmtNum(sol.metadata.elapsedMs, 1)} ms \u00B7 ${sol.extents.nx}\u00D7${sol.extents.ny}\u00D7${sol.extents.nz}`;

    dom.budgetPanel.appendChild(makeKvRow('Landscape Boundary / Porosity', `${b.landscape.boundary} / \u03C6 = ${b.landscape.porosity}`));
    dom.budgetPanel.appendChild(makeKvRow('Heightfield Incised Volume', `${fmtNum(lt.finalIncisedM3, 2)} m\u00B3`));
    dom.budgetPanel.appendChild(makeKvRow('Heightfield Stored Sediment', `${fmtNum(lt.finalStoredSedimentM3, 2)} m\u00B3`));
    dom.budgetPanel.appendChild(makeKvRow('Boundary Exported Sediment', `${fmtNum(lt.boundaryExportM3, 2)} m\u00B3`));
    dom.budgetPanel.appendChild(makeKvRow('Mass-Balance Residual', `${fmtNum(lt.residualM3, 3)} m\u00B3`, Math.abs(lt.residualM3) > 1e-3));
    dom.budgetPanel.appendChild(makeKvRow('Voxelized Eroded / Sediment', `${fmtInt(b.voxelized.erodedVoxels)} / ${fmtInt(b.voxelized.sedimentVoxels)} vox`));
    dom.budgetPanel.appendChild(makeKvRow('Surface Bisect Precision', `${fmtNum(clip.surfacePrecisionM, 4)} m (${clip.bisectIterations} iter)`));
    dom.budgetPanel.appendChild(makeKvRow('Roof / Base / Hole Clipped Cols', `${clip.roofTouchedColumns} / ${clip.baseClippedColumns} / ${clip.footprintHoleColumns}`, clip.roofTouchedColumns > 0 || clip.baseClippedColumns > 0 || clip.footprintHoleColumns > 0));
    dom.budgetPanel.appendChild(makeKvRow('Internal Air Voxels Preserved', `${fmtInt(clip.internalAirVoxels)}`));
  }

  function renderAssumptionsPanel() {
    clearNode(dom.assumptionsPanel);
    const sol = state.solution;
    const meta = sol ? sol.metadata : null;
    dom.assumptionsPanel.appendChild(
      el('strong', { textContent: meta ? meta.modelClass : 'Synthetic benchmarked 3D kinematic forward geological model' })
    );
    const list = el('ul');
    const items = (meta && Array.isArray(meta.disclaimers)) ? meta.disclaimers : [
      'Kinematic forward model only; no geomechanical stress or strain solver.',
      'Not field-calibrated; no production or subsurface engineering claims.',
      'Landscape module is a simplified stream-power + settling law, not Landlab SPACE.'
    ];
    for (const d of items) {
      list.appendChild(el('li', { textContent: d }));
    }
    list.appendChild(el('li', { textContent: 'Out of scope: borehole/seismic conditioning, finite fault tips, stress-balanced restoration.' }));
    dom.assumptionsPanel.appendChild(list);
  }

  // --- Save / Open / Export ---

  function triggerDownload(filename, blob) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function safeFilename(base, ext) {
    const slug = String(base || 'geological-model')
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, '-')
      .replace(/^-+|-+$/g, '') || 'geological-model';
    return `${slug}.${ext}`;
  }

  function saveProjectJson() {
    if (!state.project) return;
    const text = JSON.stringify(state.project, null, 2);
    triggerDownload(
      safeFilename(state.project.name, 'project.json'),
      new Blob([text], { type: 'application/json;charset=utf-8' })
    );
  }

  function openProjectJsonFile(file) {
    clearError();
    if (!file) return;
    if (file.size > MAX_IMPORT_BYTES) {
      showError('IMPORT_TOO_LARGE', `Project JSON exceeds ${MAX_IMPORT_BYTES} bytes (${file.size} bytes).`);
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const text = String(reader.result || '');
        if (new Blob([text]).size > MAX_IMPORT_BYTES) {
          showError('IMPORT_TOO_LARGE', `Project JSON exceeds ${MAX_IMPORT_BYTES} bytes.`);
          return;
        }
        const parsed = JSON.parse(text);
        if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed) || parsed.version !== 1) {
          showError('INVALID_PROJECT', 'Imported file must be a version 1 project JSON object.');
          return;
        }
        if (!parsed.domain || !Array.isArray(parsed.layers) || !parsed.base || !Array.isArray(parsed.events) || !parsed.landscape) {
          showError('INVALID_PROJECT', 'Imported project JSON is missing required top-level fields.');
          return;
        }
        ++state.requestVersion;
        state.replaySelection = null;
        resetMaterialInspection();
        renderMaterialControls();
        state.project = parsed;
        if (!state.project.landscape.boundary) state.project.landscape.boundary = 'open';
        syncFormsFromProject();
        setStatus('stale');
      } catch (err) {
        showError('INVALID_JSON', `Failed to parse JSON: ${err.message}`);
      }
    };
    reader.onerror = () => showError('READ_ERROR', 'Failed to read selected file.');
    reader.readAsText(file);
  }

  function exportVtkStructuredPoints() {
    const sol = state.solution;
    if (!canExportFull()) return;
    const ex = sol.extents;
    const vol = sol.arrays.volume;
    const blk = sol.arrays.blocks;
    const n = vol.length;
    const ox = ex.xMin + 0.5 * ex.dx;
    const oy = ex.yMin + 0.5 * ex.dy;
    const oz = ex.zMin + 0.5 * ex.dz;

    const parts = [
      '# vtk DataFile Version 3.0\n',
      'Geology Simulator (SI meters, z upwards, x-fast then y then z)\n',
      'ASCII\n',
      'DATASET STRUCTURED_POINTS\n',
      `DIMENSIONS ${ex.nx} ${ex.ny} ${ex.nz}\n`,
      `ORIGIN ${ox} ${oy} ${oz}\n`,
      `SPACING ${ex.dx} ${ex.dy} ${ex.dz}\n`,
      `POINT_DATA ${n}\n`,
      'SCALARS material_id unsigned_short 1\n',
      'LOOKUP_TABLE default\n'
    ];

    const chunkSize = 16;
    for (let i = 0; i < n; i += chunkSize) {
      const end = Math.min(n, i + chunkSize);
      const row = [];
      for (let j = i; j < end; j++) row.push(vol[j]);
      parts.push(row.join(' ') + '\n');
    }

    parts.push('SCALARS fault_block unsigned_short 1\n');
    parts.push('LOOKUP_TABLE default\n');
    for (let i = 0; i < n; i += chunkSize) {
      const end = Math.min(n, i + chunkSize);
      const row = [];
      for (let j = i; j < end; j++) row.push(blk[j]);
      parts.push(row.join(' ') + '\n');
    }

    triggerDownload(
      safeFilename(sol.project.name, 'volume.vtk'),
      new Blob(parts, { type: 'text/plain;charset=utf-8' })
    );
  }

  function exportBudgetJson() {
    const sol = state.solution;
    if (!canExportFull()) return;
    const report = {
      exportedAt: new Date().toISOString(),
      projectName: sol.project.name,
      metadata: sol.metadata,
      extents: sol.extents,
      gridCoarseness: sol.gridCoarseness,
      units: sol.units,
      budget: sol.budget
    };
    triggerDownload(
      safeFilename(sol.project.name, 'budget.json'),
      new Blob([JSON.stringify(report, null, 2)], { type: 'application/json;charset=utf-8' })
    );
  }

  // --- Bootstrap ---

  function init() {
    initTabs();
    bindStaticInputs();
    initBaseSketcher();
    init3DRenderer();
    init3DControls();

    bindSectionPick(dom.canvasSecXZ, 'xz');
    bindSectionPick(dom.canvasSecYZ, 'yz');
    bindSectionPick(dom.canvasSecXY, 'xy');

    dom.btnDismissError.addEventListener('click', clearError);
    dom.btnSolve.addEventListener('click', solveCurrentProject);
    dom.btnFullStage.addEventListener('click', solveCurrentProject);
    dom.replaySlider.addEventListener('input', () => {
      if (!state.project) return;
      const stage = replayStage(state.project, Number(dom.replaySlider.value));
      dom.replaySlider.setAttribute('aria-valuetext', stage.label);
      dom.replayLabel.textContent = stage.label;
    });
    dom.replaySlider.addEventListener('change', () => solveStage(Number(dom.replaySlider.value)));
    dom.btnExample.addEventListener('click', loadExample);
    dom.btnBlank.addEventListener('click', () => {
      clearError();
      ++state.requestVersion;
      resetMaterialInspection();
      state.project = makeBlankProject();
      state.solution = null;
      state.solvedSignature = '';
      state.replaySelection = null;
      state.displayedStage = null;
      syncFormsFromProject();
      setStatus('stale');
      renderPickPanel();
      renderLegend();
      renderBudgetPanel();
      dom.solveMeta.textContent = '';
      renderAllSections();
      render3D();
    });

    dom.btnAddBasePt.addEventListener('click', addBasePointMidway);
    dom.btnAddLayer.addEventListener('click', addLayer);
    dom.btnAddFold.addEventListener('click', () => addEvent('fold'));
    dom.btnAddPlanar.addEventListener('click', () => addEvent('planarFault'));
    dom.btnAddListric.addEventListener('click', () => addEvent('listricFault'));

    dom.btnSave.addEventListener('click', saveProjectJson);
    dom.btnOpen.addEventListener('click', () => dom.fileOpen.click());
    dom.fileOpen.addEventListener('change', () => {
      const f = dom.fileOpen.files && dom.fileOpen.files[0];
      dom.fileOpen.value = '';
      openProjectJsonFile(f);
    });
    dom.btnExportVtk.addEventListener('click', exportVtkStructuredPoints);
    dom.btnExportBudget.addEventListener('click', exportBudgetJson);

    dom.btnClearMeasure.addEventListener('click', () => {
      state.measureA = null;
      state.measureB = null;
      renderPickPanel();
      renderAllSections();
    });

    window.addEventListener('resize', () => {
      render3D();
    });

    renderAssumptionsPanel();
    renderMaterialControls();
    loadExample();
  }

  init();
})();
