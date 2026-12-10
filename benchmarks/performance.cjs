'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const os = require('node:os');
const { performance } = require('node:perf_hooks');
const { defaults, solve, serializeSolution } = require('../model.cjs');

const USAGE = 'Usage: node benchmarks/performance.cjs [--samples=12] [--warmup=3]';
const HIGH_RESOLUTION = Object.freeze({ nx: 120, ny: 72, nz: 60 });

function readOptions(args) {
  const options = { samples: 12, warmup: 3 };
  for (const arg of args) {
    const match = /^--(samples|warmup)=(\d+)$/.exec(arg);
    if (!match || !Number.isSafeInteger(Number(match[2]))) throw new Error(USAGE);
    const [, key, raw] = match;
    options[key] = Number(raw);
  }
  if (options.samples < 5 || options.samples > 100 || options.warmup < 1 || options.warmup > 20)
    throw new Error('Expected samples in [5, 100] and warmup in [1, 20]. ' + USAGE);
  return options;
}

function metric(values) {
  const n = values.length;
  const sorted = [...values].sort((a, b) => a - b);
  return {
    minMs: sorted[0],
    medianMs: (sorted[(n - 1) >> 1] + sorted[n >> 1]) / 2,
    p95Ms: sorted[Math.ceil(n * 0.95) - 1],
    maxMs: sorted[n - 1]
  };
}

function validateAndHash(result, domain) {
  const { nx, ny, nz } = domain;
  const cells = nx * ny;
  const voxels = cells * nz;
  const { arrays, budget, metadata } = result;
  const { finalIncisedM3, finalStoredSedimentM3, boundaryExportM3, residualM3 } = budget.landscape.total;
  const expectedResidualM3 = finalIncisedM3 - (finalStoredSedimentM3 + boundaryExportM3);
  assert.equal(metadata.totalVoxels, voxels);
  assert.ok(metadata.solidVoxels > 0 && metadata.airVoxels > 0);
  assert.equal(metadata.solidVoxels + metadata.airVoxels, voxels);
  assert.equal(arrays.volume.length, voxels);
  assert.equal(arrays.blocks.length, voxels);
  assert.equal(arrays.active.length, cells);
  assert.equal(arrays.bedrock.length, cells);
  assert.equal(arrays.sediment.length, cells);
  for (const [label, value] of Object.entries({ finalIncisedM3, finalStoredSedimentM3, boundaryExportM3 })) {
    assert.ok(Number.isFinite(value) && value >= 0, label);
  }
  assert.ok(Number.isFinite(residualM3));
  assert.ok(Math.abs(residualM3 - expectedResidualM3) <= 1e-6, 'Reported budget is inconsistent');
  assert.ok(Math.abs(expectedResidualM3) <= Math.max(1e-6, finalIncisedM3 * 1e-10), 'Sediment mass is not conserved');

  const digest = createHash('sha256');
  for (const name of Object.keys(result.layout.fields)) {
    const field = result.layout.fields[name];
    const data = arrays[name];
    assert.equal(data.length, field.length, name + ' length');
    assert.equal(data.BYTES_PER_ELEMENT, field.bytesPerElement, name + ' element size');
    // Canonical bytes make the comparison independent of host byte order.
    digest.update(name + ':');
    digest.update(serializeArrayForHash(data));
  }
  return {
    digest: digest.digest('hex'), cells, voxels, solidVoxels: metadata.solidVoxels,
    finalIncisedM3, finalStoredSedimentM3, boundaryExportM3, residualM3
  };
}

function serializeArrayForHash(data) {
  if (os.endianness() === 'LE' || data.BYTES_PER_ELEMENT === 1)
    return Buffer.from(data.buffer, data.byteOffset, data.byteLength);
  const view = Buffer.from(Buffer.from(data.buffer, data.byteOffset, data.byteLength));
  if (data.BYTES_PER_ELEMENT === 2) return view.swap16();
  if (data.BYTES_PER_ELEMENT === 8) return view.swap64();
  throw new Error('Unsupported array element size');
}

function sample(project) {
  const startSolve = performance.now();
  const result = solve(project);
  const solveMs = performance.now() - startSolve;

  // Include base64 conversion + JSON stringify to approximate the API CPU work.
  // Exclude HTTP, network, drawing, QA digest, and byte counting from both timers.
  const startSerialize = performance.now();
  const wire = JSON.stringify(serializeSolution(result, { encoding: 'base64' }));
  const serializeMs = performance.now() - startSerialize;
  const sanity = validateAndHash(result, project.domain);
  const payloadBytes = Buffer.byteLength(wire, 'utf8');
  assert.ok(payloadBytes > sanity.voxels * 4, 'Incomplete base64 payload');
  return { solveMs, serializeMs, payloadBytes, sanity };
}

function run(name, project, { samples, warmup }) {
  const original = JSON.stringify(project);
  const reference = sample(project);
  for (let i = 1; i < warmup; i++) {
    assert.equal(sample(project).sanity.digest, reference.sanity.digest);
  }
  const solveMs = [], serializeMs = [];
  for (let i = 0; i < samples; i++) {
    const row = sample(project);
    assert.equal(row.sanity.digest, reference.sanity.digest, name + ' output changed');
    assert.equal(row.sanity.residualM3, reference.sanity.residualM3);
    solveMs.push(row.solveMs);
    serializeMs.push(row.serializeMs);
  }
  assert.equal(JSON.stringify(project), original, name + ' mutated the project');
  return {
    name,
    grid: [project.domain.nx, project.domain.ny, project.domain.nz],
    landscapeYears: project.landscape.years,
    landscapeSteps: project.landscape.steps,
    solve: metric(solveMs),
    serialization: metric(serializeMs),
    samplePayloadBytes: reference.payloadBytes,
    sanity: reference.sanity
  };
}

function main() {
  const args = process.argv.slice(2);
  if (args.length === 1 && args[0] === '--help') {
    console.log(USAGE);
    return;
  }
  const settings = readOptions(args);
  const base = defaults();
  const high = structuredClone(base);
  Object.assign(high.domain, HIGH_RESOLUTION);
  const result = {
    runtime: { node: process.version, platform: process.platform, arch: process.arch },
    settings,
    notes: [
      'Synthetic, same domain, structure and landscape settings; grid resolution changes only.',
      'Single process, sequential cases, warm samples; p95 is nearest rank.',
      'Timing is indicative, not a regression threshold; excludes HTTP, rendering and sanity checks.',
      'Digest checks deterministic arrays within each case, not agreement between grid resolutions.'
    ],
    cases: [run('default', base, settings), run('higher-resolution', high, settings)]
  };
  console.log(JSON.stringify(result, null, 2));
}

main();
