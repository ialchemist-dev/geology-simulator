#!/usr/bin/env node
'use strict';

const fs = require('node:fs');

const MAX_POINTS = 1_000_000;
const MAX_BYTES = 32 * 1024 * 1024;

function requireThat(condition, message) {
  if (!condition) throw new Error(message);
}

function parseVtk(text) {
  requireThat(typeof text === 'string' && Buffer.byteLength(text) <= MAX_BYTES, 'Expected a VTK text file <=32 MiB');
  const lines = text.split(/\r?\n/);
  requireThat(/^# vtk DataFile Version \d+\.\d+$/i.test(lines[0] || ''), 'Missing legacy VTK version header');
  requireThat(Boolean(lines[1]?.trim()), 'Missing title');
  requireThat(lines[2]?.trim() === 'ASCII', 'Expected ASCII');
  requireThat(lines[3]?.trim() === 'DATASET STRUCTURED_POINTS', 'Expected STRUCTURED_POINTS');
  function header(row, expected, length, numbers) {
    const fields = (lines[row] || '').trim().split(/\s+/);
    requireThat(fields.shift() === expected && fields.length === length, `Invalid ${expected} header`);
    const parsed = fields.map(x => Number(x));
    requireThat(parsed.every((x, i) => Number.isFinite(x) && numbers(x) && /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(fields[i])), `Invalid ${expected} values`);
    return parsed;
  }
  const dimensions = header(4, 'DIMENSIONS', 3, x => Number.isSafeInteger(x) && x >= 2);
  const origin = header(5, 'ORIGIN', 3, () => true);
  const spacing = header(6, 'SPACING', 3, x => x > 0);
  const [declared] = header(7, 'POINT_DATA', 1, Number.isSafeInteger);
  const count = dimensions.reduce((a, b) => a * b, 1);
  requireThat(count <= MAX_POINTS && declared === count, 'POINT_DATA must equal the supported DIMENSIONS product');
  const tokens = lines.slice(8).join(' ').trim().split(/\s+/);
  let i = 0;
  function readScalars(name) {
    for (const part of ['SCALARS', name, 'unsigned_short', '1', 'LOOKUP_TABLE', 'default']) {
      requireThat(tokens[i++] === part, `Expected ${name} unsigned_short scalar declaration`);
    }
    const values = new Uint16Array(count);
    for (let k = 0; k < count; k++) {
      const raw = tokens[i++];
      requireThat(/^\d{1,5}$/.test(raw || '') && Number(raw) <= 65535, `Invalid or missing ${name} sample at index ${k}`);
      values[k] = Number(raw);
    }
    return values;
  }
  const material = readScalars('material_id');
  const block = readScalars('fault_block');
  requireThat(i === tokens.length, 'Unexpected trailing data');
  return { dimensions, origin, spacing, count, material, block };
}

function sample(parsed, x, y, z) {
  const indices = [x, y, z];
  requireThat(indices.every((i, axis) => Number.isInteger(i) && i >= 0 && i < parsed.dimensions[axis]), 'Sample indices outside grid');
  const [nx, ny] = parsed.dimensions;
  const index = x + nx * (y + ny * z);
  return { index, coordinate: parsed.origin.map((v, axis) => v + parsed.spacing[axis] * indices[axis]), materialId: parsed.material[index], faultBlock: parsed.block[index] };
}

if (require.main === module) {
  try {
    const [file, ...probe] = process.argv.slice(2);
    requireThat(file && (probe.length === 0 || probe.length === 3), 'Usage: node benchmarks/verify-vtk.cjs file.vtk [ix iy iz]');
    const stat = fs.statSync(file);
    requireThat(stat.isFile() && stat.size <= MAX_BYTES, 'Expected a regular VTK file <=32 MiB');
    const p = parseVtk(fs.readFileSync(file, 'utf8'));
    const counts = new Map();
    for (const id of p.material) counts.set(id, (counts.get(id) || 0) + 1);
    const report = { dimensions: p.dimensions, originM: p.origin, spacingM: p.spacing, count: p.count, materialCounts: Object.fromEntries(counts) };
    if (probe.length) {
      requireThat(probe.every(x => /^\d+$/.test(x)), 'Probe indices must be nonnegative integers');
      report.sample = sample(p, ...probe.map(Number));
    }
    console.log(JSON.stringify(report, null, 2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}

module.exports = { parseVtk, sample };
