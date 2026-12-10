'use strict';

// Synthetic benchmarked kinematic forward structure kernel (zero dependencies, Node v22 CommonJS).
// SI units: length in meters (m), time in years (yr), z positive upwards.
// Honest scope: prescribed kinematic forward model; not a stress solver or field-calibrated inversion.

const AIR_ID = 0;
const BASEMENT_ID = 65534;
const SEDIMENT_ID = 65535;
const MAX_EVENTS = 12;
const MAX_LAYERS = 64;
const MAX_THROW_PROFILE_KNOTS = 128;
const DEG_TO_RAD = Math.PI / 180;

function isFiniteNum(v) {
  return typeof v === 'number' && Number.isFinite(v);
}

function assertFinite(v, label) {
  if (!isFiniteNum(v)) throw new Error(`${label} must be a finite number`);
  return v;
}

function assertPositive(v, label) {
  assertFinite(v, label);
  if (v <= 0) throw new Error(`${label} must be > 0`);
  return v;
}

function assertNonNegative(v, label) {
  assertFinite(v, label);
  if (v < 0) throw new Error(`${label} must be >= 0`);
  return v;
}

function assertIntRange(v, min, max, label) {
  if (!Number.isInteger(v) || v < min || v > max) {
    throw new Error(`${label} must be an integer in [${min}, ${max}]`);
  }
  return v;
}

function defaults() {
  return {
    version: 1,
    name: 'Default Kinematic Basin',
    domain: {
      width: 2000,
      depth: 1200,
      zMin: 0,
      zMax: 1000,
      nx: 80,
      ny: 48,
      nz: 40
    },
    layers: [
      { name: 'Sandstone', color: '#d8b365', thickness: 140 },
      { name: 'Shale', color: '#7f8c8d', thickness: 110 },
      { name: 'Limestone', color: '#80b1d3', thickness: 130 },
      { name: 'Siltstone', color: '#c98a5b', thickness: 120 },
      { name: 'Conglomerate', color: '#a6611a', thickness: 120 }
    ],
    base: {
      points: [
        { x: 0, z: 140 },
        { x: 1000, z: 160 },
        { x: 2000, z: 130 }
      ],
      strikeSlope: 0.02
    },
    events: [
      {
        type: 'fold',
        name: 'Gentle Anticline',
        x0: 950,
        amplitude: 55,
        wavelength: 1400,
        phase: 0,
        strikeSlope: 0.05,
        envelopeWidth: 900,
        yCenter: 600,
        strikeLength: 0
      },
      {
        type: 'planarFault',
        name: 'Reverse Fault',
        x0: 700,
        z0: 500,
        dipDeg: 58,
        dipDir: 1,
        strikeSlope: 0.08,
        throw: 95,
        dragWidth: 0,
        yCenter: 600,
        strikeLength: 0
      },
      {
        type: 'listricFault',
        name: 'Listric Normal Fault',
        x0: 1250,
        z0: 800,
        zDetachment: 120,
        surfaceDipDeg: 62,
        minDipDeg: 10,
        dipDir: 1,
        strikeSlope: -0.05,
        throw: -110,
        dragWidth: 500,
        yCenter: 600,
        strikeLength: 0
      }
    ],
    landscape: {
      enabled: true,
      years: 50000,
      steps: 50,
      K: 2e-5,
      m: 0.5,
      n: 1.0,
      settle: 0.05
    }
  };
}

function validateThrowProfile(profile, idx, domain) {
  const label = `events[${idx}].throwProfile`;
  if (!Array.isArray(profile) || profile.length < 2 || profile.length > MAX_THROW_PROFILE_KNOTS) {
    throw new Error(`${label} must be an array with 2..${MAX_THROW_PROFILE_KNOTS} knots`);
  }
  const verticalSpan = domain.zMax - domain.zMin;
  if (!Number.isFinite(verticalSpan)) throw new Error(`${label} requires a finite domain vertical span`);
  const knots = [];
  for (let i = 0; i < profile.length; i++) {
    const knot = profile[i];
    if (!knot || typeof knot !== 'object' || Array.isArray(knot)) {
      throw new Error(`${label}[${i}] must be an object with y and throw`);
    }
    const y = assertFinite(knot.y, `${label}[${i}].y`);
    const thr = assertFinite(knot.throw, `${label}[${i}].throw`);
    if (y < 0 || y > domain.depth) throw new Error(`${label}[${i}].y must be within [0, domain.depth]`);
    if (i > 0 && y <= knots[i - 1].y) throw new Error(`${label} knots must be strictly increasing in y`);
    if (Math.abs(thr) > verticalSpan) throw new Error(`${label}[${i}].throw exceeds the domain vertical span`);
    knots.push({ y, throw: thr });
  }
  return knots;
}

function validateEvent(ev, idx, domain) {
  if (!ev || typeof ev !== 'object') throw new Error(`events[${idx}] must be an object`);
  const name = typeof ev.name === 'string' && ev.name.trim() ? ev.name.trim() : `${ev.type || 'event'}-${idx + 1}`;
  const strikeSlope = assertFinite(ev.strikeSlope ?? 0, `events[${idx}].strikeSlope`);
  if (Math.abs(strikeSlope) > 5) throw new Error(`events[${idx}].strikeSlope must be in [-5, 5]`);
  const yCenter = assertFinite(ev.yCenter ?? 0, `events[${idx}].yCenter`);
  const strikeLength = assertNonNegative(ev.strikeLength ?? 0, `events[${idx}].strikeLength`);

  if (ev.type === 'planarFault') {
    const x0 = assertFinite(ev.x0, `events[${idx}].x0`);
    const z0 = assertFinite(ev.z0, `events[${idx}].z0`);
    const dipDeg = assertFinite(ev.dipDeg, `events[${idx}].dipDeg`);
    if (dipDeg < 5 || dipDeg > 89) throw new Error(`events[${idx}].dipDeg must be in [5, 89]`);
    if (ev.dipDir !== 1 && ev.dipDir !== -1) throw new Error(`events[${idx}].dipDir must be 1 or -1`);
    const thr = assertFinite(ev.throw, `events[${idx}].throw`);
    const dragWidth = assertNonNegative(ev.dragWidth ?? 0, `events[${idx}].dragWidth`);
    const normalized = { type: 'planarFault', name, x0, z0, dipDeg, dipDir: ev.dipDir, strikeSlope, throw: thr, dragWidth, yCenter, strikeLength };
    if (ev.throwProfile !== undefined) normalized.throwProfile = validateThrowProfile(ev.throwProfile, idx, domain);
    return normalized;
  }

  if (ev.type === 'listricFault') {
    const x0 = assertFinite(ev.x0, `events[${idx}].x0`);
    const z0 = assertFinite(ev.z0, `events[${idx}].z0`);
    const zDetachment = assertFinite(ev.zDetachment, `events[${idx}].zDetachment`);
    if (z0 <= zDetachment) throw new Error(`events[${idx}].z0 must be > zDetachment`);
    const surfaceDipDeg = assertFinite(ev.surfaceDipDeg, `events[${idx}].surfaceDipDeg`);
    const minDipDeg = assertFinite(ev.minDipDeg, `events[${idx}].minDipDeg`);
    if (minDipDeg < 1 || minDipDeg >= surfaceDipDeg || surfaceDipDeg > 89) {
      throw new Error(`events[${idx}] requires 1 <= minDipDeg < surfaceDipDeg <= 89`);
    }
    if (ev.dipDir !== 1 && ev.dipDir !== -1) throw new Error(`events[${idx}].dipDir must be 1 or -1`);
    const thr = assertFinite(ev.throw, `events[${idx}].throw`);
    const dragWidth = assertNonNegative(ev.dragWidth ?? 0, `events[${idx}].dragWidth`);
    const normalized = {
      type: 'listricFault', name, x0, z0, zDetachment, surfaceDipDeg, minDipDeg,
      dipDir: ev.dipDir, strikeSlope, throw: thr, dragWidth, yCenter, strikeLength
    };
    if (ev.throwProfile !== undefined) normalized.throwProfile = validateThrowProfile(ev.throwProfile, idx, domain);
    return normalized;
  }

  if (ev.type === 'fold') {
    if (ev.throwProfile !== undefined) throw new Error(`events[${idx}].throwProfile is only supported on faults`);
    const x0 = assertFinite(ev.x0, `events[${idx}].x0`);
    const amplitude = assertFinite(ev.amplitude, `events[${idx}].amplitude`);
    const wavelength = assertPositive(ev.wavelength, `events[${idx}].wavelength`);
    const phase = assertFinite(ev.phase ?? 0, `events[${idx}].phase`);
    const envelopeWidth = assertNonNegative(ev.envelopeWidth ?? 0, `events[${idx}].envelopeWidth`);
    return { type: 'fold', name, x0, amplitude, wavelength, phase, strikeSlope, envelopeWidth, yCenter, strikeLength };
  }

  throw new Error(`events[${idx}].type must be planarFault, listricFault, or fold`);
}

function validate(project) {
  if (!project || typeof project !== 'object') throw new Error('project must be an object');
  if (project.version !== 1) throw new Error('project.version must be 1');
  if (typeof project.name !== 'string' || !project.name.trim()) throw new Error('project.name must be a non-empty string');

  const d = project.domain;
  if (!d || typeof d !== 'object') throw new Error('project.domain must be an object');
  const domain = {
    width: assertPositive(d.width, 'domain.width'),
    depth: assertPositive(d.depth, 'domain.depth'),
    zMin: assertFinite(d.zMin, 'domain.zMin'),
    zMax: assertFinite(d.zMax, 'domain.zMax'),
    nx: assertIntRange(d.nx, 2, 512, 'domain.nx'),
    ny: assertIntRange(d.ny, 2, 512, 'domain.ny'),
    nz: assertIntRange(d.nz, 2, 512, 'domain.nz')
  };
  if (domain.zMin >= domain.zMax) throw new Error('domain.zMin must be < domain.zMax');

  if (!Array.isArray(project.layers) || project.layers.length < 1 || project.layers.length > MAX_LAYERS) {
    throw new Error(`project.layers must have 1..${MAX_LAYERS} items`);
  }
  const layers = project.layers.map((l, i) => {
    if (!l || typeof l !== 'object') throw new Error(`layers[${i}] must be an object`);
    if (typeof l.name !== 'string' || !l.name.trim()) throw new Error(`layers[${i}].name must be non-empty`);
    if (typeof l.color !== 'string' || !/^#[0-9a-fA-F]{6}$/.test(l.color)) {
      throw new Error(`layers[${i}].color must be #RRGGBB`);
    }
    return { name: l.name.trim(), color: l.color.toLowerCase(), thickness: assertPositive(l.thickness, `layers[${i}].thickness`) };
  });

  const b = project.base;
  if (!b || typeof b !== 'object' || !Array.isArray(b.points) || b.points.length < 2) {
    throw new Error('project.base.points must have at least 2 points');
  }
  const points = b.points.map((p, i) => {
    if (!p || typeof p !== 'object') throw new Error(`base.points[${i}] must be an object`);
    return { x: assertFinite(p.x, `base.points[${i}].x`), z: assertFinite(p.z, `base.points[${i}].z`) };
  });
  for (let i = 1; i < points.length; i++) {
    if (points[i].x <= points[i - 1].x) throw new Error('base.points must have strictly increasing x');
  }
  const baseStrikeSlope = assertFinite(b.strikeSlope ?? 0, 'base.strikeSlope');
  if (Math.abs(baseStrikeSlope) > 5) throw new Error('base.strikeSlope must be in [-5, 5]');

  if (!Array.isArray(project.events) || project.events.length > MAX_EVENTS) {
    throw new Error(`project.events must be an array of length 0..${MAX_EVENTS}`);
  }
  const events = project.events.map((ev, idx) => validateEvent(ev, idx, domain));

  const ls = project.landscape;
  if (!ls || typeof ls !== 'object') throw new Error('project.landscape must be an object');
  if (typeof ls.enabled !== 'boolean') throw new Error('landscape.enabled must be boolean');
  const landscape = {
    enabled: ls.enabled,
    years: assertNonNegative(ls.years, 'landscape.years'),
    steps: assertIntRange(ls.steps, 1, 10000, 'landscape.steps'),
    K: assertNonNegative(ls.K, 'landscape.K'),
    m: assertNonNegative(ls.m, 'landscape.m'),
    n: assertPositive(ls.n, 'landscape.n'),
    settle: assertNonNegative(ls.settle, 'landscape.settle')
  };

  return {
    version: 1,
    name: project.name.trim(),
    domain,
    layers,
    base: { points, strikeSlope: baseStrikeSlope },
    events,
    landscape
  };
}

function compileEvent(ev, yMid) {
  if (ev.type === 'planarFault') {
    const cotDip = 1 / Math.tan(ev.dipDeg * DEG_TO_RAD);
    return { ...ev, yMid, cotDip };
  }
  if (ev.type === 'listricFault') {
    const H = ev.z0 - ev.zDetachment;
    const cot0 = 1 / Math.tan(ev.surfaceDipDeg * DEG_TO_RAD);
    const cotMin = 1 / Math.tan(ev.minDipDeg * DEG_TO_RAD);
    const r = cotMin / cot0;
    const eps = H / (r * r - 1);
    const sqrtTop = Math.sqrt(H + eps);
    const sqrtBot = Math.sqrt(eps);
    const A = 2 * sqrtTop * cot0;
    const fAtDetachment = ev.x0 + ev.dipDir * A * (sqrtTop - sqrtBot);
    return { ...ev, yMid, cotMin, eps, sqrtTop, A, fAtDetachment };
  }
  return { ...ev, yMid };
}

function evalFaultX(c, z) {
  if (c.type === 'planarFault') return c.x0 - c.dipDir * c.cotDip * (z - c.z0);
  if (z >= c.zDetachment) return c.x0 + c.dipDir * c.A * (c.sqrtTop - Math.sqrt((z - c.zDetachment) + c.eps));
  return c.fAtDetachment - c.dipDir * c.cotMin * (z - c.zDetachment);
}

function strikeFactor(y, yCenter, strikeLength) {
  if (strikeLength === 0) return 1;
  const u = Math.abs(y - yCenter) / (strikeLength * 0.5);
  return u >= 1 ? 0 : 0.5 * (1 + Math.cos(Math.PI * u));
}

function dragFactor(s, dragWidth) {
  if (dragWidth === 0) return 1;
  const t = s / dragWidth;
  return Math.exp(-t * t);
}

function interpolateThrow(profile, y) {
  let lo = 0;
  let hi = profile.length - 1;
  if (y <= profile[lo].y) return profile[lo].throw;
  if (y >= profile[hi].y) return profile[hi].throw;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (y < profile[mid].y) hi = mid;
    else lo = mid;
  }
  const a = profile[lo];
  if (y === a.y) return a.throw;
  const b = profile[hi];
  const t = (y - a.y) / (b.y - a.y);
  return (1 - t) * a.throw + t * b.throw;
}

function stepEvent(c, x, y, z, sign) {
  if (c.type === 'fold') {
    const u = x - (c.x0 + c.strikeSlope * (y - c.yMid));
    const env = c.envelopeWidth === 0 ? 1 : Math.exp(-((u / c.envelopeWidth) ** 2));
    const dz = c.amplitude * Math.cos((2 * Math.PI * u) / c.wavelength + c.phase) * env * strikeFactor(y, c.yCenter, c.strikeLength);
    return { x, y, z: z + sign * dz, hw: false };
  }
  const strikeTerm = c.strikeSlope * (y - c.yMid);
  if (c.throwProfile) {
    // Subtract the same grouped face position as the one used for reconstruction.
    const d = x - (evalFaultX(c, z) + strikeTerm);
    const s = c.dipDir * d;
    if (s <= 0) return { x, y, z, hw: false };
    const dz = interpolateThrow(c.throwProfile, y) * strikeFactor(y, c.yCenter, c.strikeLength) * dragFactor(s, c.dragWidth);
    if (dz === 0) return { x, y, z, hw: true };
    const zNext = z + sign * dz;
    return { x: (evalFaultX(c, zNext) + strikeTerm) + d, y, z: zNext, hw: true };
  }
  // Keep the scalar path and its arithmetic order unchanged for existing projects.
  const d = x - evalFaultX(c, z) - strikeTerm;
  const s = c.dipDir * d;
  if (s <= 0) return { x, y, z, hw: false };
  const dz = c.throw * strikeFactor(y, c.yCenter, c.strikeLength) * dragFactor(s, c.dragWidth);
  const zNext = z + sign * dz;
  const xNext = d + evalFaultX(c, zNext) + strikeTerm;
  return { x: xNext, y, z: zNext, hw: true };
}

function evalBaseZ(base, domain, x, y) {
  const pts = base.points;
  let z0;
  if (x <= pts[0].x) z0 = pts[0].z;
  else if (x >= pts[pts.length - 1].x) z0 = pts[pts.length - 1].z;
  else {
    let i = 0;
    while (i + 1 < pts.length - 1 && x > pts[i + 1].x) i++;
    const t = (x - pts[i].x) / (pts[i + 1].x - pts[i].x);
    z0 = pts[i].z + t * (pts[i + 1].z - pts[i].z);
  }
  return z0 + base.strikeSlope * (y - domain.depth * 0.5);
}

function forwardPoint(validatedProject, x, y, z) {
  const cfg = validate(validatedProject);
  const yMid = cfg.domain.depth * 0.5;
  let px = x, py = y, pz = z, block = 0;
  for (let i = 0; i < cfg.events.length; i++) {
    const r = stepEvent(compileEvent(cfg.events[i], yMid), px, py, pz, 1);
    px = r.x; py = r.y; pz = r.z;
    if (r.hw) block |= (1 << i);
  }
  return { x: px, y: py, z: pz, block };
}

function pullbackPoint(validatedProject, x, y, z) {
  const cfg = validate(validatedProject);
  const yMid = cfg.domain.depth * 0.5;
  let px = x, py = y, pz = z, block = 0;
  for (let i = cfg.events.length - 1; i >= 0; i--) {
    const r = stepEvent(compileEvent(cfg.events[i], yMid), px, py, pz, -1);
    px = r.x; py = r.y; pz = r.z;
    if (r.hw) block |= (1 << i);
  }
  return { x: px, y: py, z: pz, block };
}

function makeSampler(validatedProject) {
  const cfg = validate(validatedProject);
  const yMid = cfg.domain.depth * 0.5;
  const compiled = cfg.events.map((ev) => compileEvent(ev, yMid));
  const tops = [];
  let acc = 0;
  for (const l of cfg.layers) {
    acc += l.thickness;
    tops.push(acc);
  }
  const totalThickness = acc;

  return function sample(x, y, z) {
    let px = x, py = y, pz = z, block = 0;
    for (let i = compiled.length - 1; i >= 0; i--) {
      const r = stepEvent(compiled[i], px, py, pz, -1);
      px = r.x; py = r.y; pz = r.z;
      if (r.hw) block |= (1 << i);
    }
    const relZ = pz - evalBaseZ(cfg.base, cfg.domain, px, py);
    if (relZ < 0) return { id: BASEMENT_ID, block };
    if (relZ >= totalThickness) return { id: AIR_ID, block };
    for (let i = 0; i < tops.length; i++) {
      if (relZ < tops[i]) return { id: i + 1, block };
    }
    return { id: AIR_ID, block };
  };
}

module.exports = {
  AIR_ID,
  BASEMENT_ID,
  SEDIMENT_ID,
  MAX_EVENTS,
  MAX_LAYERS,
  defaults,
  validate,
  makeSampler,
  forwardPoint,
  pullbackPoint,
  compileEvent,
  evalFaultX,
  evalBaseZ
};
