'use strict';

// Integrated 3D kinematic structure + surface-process volume solver (Node v22 CommonJS, zero dependencies).
// SI units: length in meters (m), area in m^2, volume in m^3, time in years (yr), z positive upwards.
// Honest scope: synthetic benchmarked kinematic forward model; not a stress/strain solver,
// not field-calibrated, and makes no production claims.
// Public attribution references (not installed or depended on):
// - Natali et al. (2014): https://vis.uib.no/publications/Natali14Rapid/
// - Background: kinematic normal-fault geometry: https://agupubs.onlinelibrary.wiley.com/doi/10.1029/91JB02565
// - Shobe, Tucker & Barnhart (2017), SPACE (reference only): https://gmd.copernicus.org/articles/10/4577/2017/
// - morluto/rea (evidence/comparison reference only): https://github.com/morluto/rea

const os = require('os');
const structure = require('./structure.cjs');
const landscape = require('./landscape.cjs');

const AIR_ID = structure.AIR_ID;
const BASEMENT_ID = structure.BASEMENT_ID;
const SEDIMENT_ID = structure.SEDIMENT_ID;

const SURFACE_FLAG_HOLE = 1;
const SURFACE_FLAG_ROOF_CLIPPED = 2;
const SURFACE_FLAG_BASE_CLIPPED = 4;
const SURFACE_FLAG_SEDIMENT_CLIPPED = 8;

const BISECT_ITERATIONS = 16;

const LIMITS = Object.freeze({
  minDim: 2,
  maxDim: 256,
  maxVoxels: 1000000,
  maxSurfaceCells: 40000,
  maxLandscapeSteps: 2000,
  maxLandscapeWork: 25000000,
  maxEvents: structure.MAX_EVENTS,
  maxLayers: structure.MAX_LAYERS
});

const MODEL_INFO = Object.freeze({
  modelClass: 'synthetic benchmarked 3D kinematic forward geological model',
  disclaimers: [
    'Kinematic forward model only; no geomechanical stress or strain solver.',
    'Not field-calibrated; no production or subsurface engineering claims.',
    'Landscape module is a simplified stream-power + settling law, not Landlab SPACE.'
  ],
  siUnits: {
    length: 'm',
    area: 'm^2',
    volume: 'm^3',
    time: 'yr',
    zAxis: 'positive upwards'
  },
  references: [
    'https://vis.uib.no/publications/Natali14Rapid/',
    'https://agupubs.onlinelibrary.wiley.com/doi/10.1029/91JB02565',
    'https://gmd.copernicus.org/articles/10/4577/2017/',
    'https://github.com/morluto/rea'
  ]
});

const IS_LITTLE_ENDIAN = os.endianness() === 'LE';

function createValidationError(message, code) {
  const err = new Error(message);
  err.code = code || 'VALIDATION_ERROR';
  err.statusCode = 422;
  return err;
}

function validateInput(input) {
  let cfg;
  try {
    cfg = structure.validate(input);
  } catch (err) {
    throw createValidationError(err.message, 'VALIDATION_ERROR');
  }

  const rawBoundary = input && input.landscape ? input.landscape.boundary : undefined;
  let lsCfg;
  try {
    lsCfg = landscape.validateParams({ ...cfg.landscape, boundary: rawBoundary });
  } catch (err) {
    throw createValidationError(err.message, 'VALIDATION_ERROR');
  }
  cfg.landscape = lsCfg;

  const { nx, ny, nz } = cfg.domain;
  if (nx > LIMITS.maxDim || ny > LIMITS.maxDim || nz > LIMITS.maxDim) {
    throw createValidationError(
      `Grid dimensions (${nx}x${ny}x${nz}) exceed maxDim=${LIMITS.maxDim}`,
      'BUDGET_EXCEEDED'
    );
  }

  const surfaceCells = nx * ny;
  if (surfaceCells > LIMITS.maxSurfaceCells) {
    throw createValidationError(
      `Surface cell count (${surfaceCells}) exceeds maxSurfaceCells=${LIMITS.maxSurfaceCells}`,
      'BUDGET_EXCEEDED'
    );
  }

  const voxels = surfaceCells * nz;
  if (voxels > LIMITS.maxVoxels) {
    throw createValidationError(
      `Voxel count (${voxels}) exceeds maxVoxels=${LIMITS.maxVoxels}`,
      'BUDGET_EXCEEDED'
    );
  }

  if (cfg.landscape.enabled && cfg.landscape.years > 0) {
    if (cfg.landscape.steps > LIMITS.maxLandscapeSteps) {
      throw createValidationError(
        `landscape.steps (${cfg.landscape.steps}) exceeds maxLandscapeSteps=${LIMITS.maxLandscapeSteps}`,
        'BUDGET_EXCEEDED'
      );
    }
    const work = surfaceCells * cfg.landscape.steps;
    if (work > LIMITS.maxLandscapeWork) {
      throw createValidationError(
        `Aggregate landscape work nx*ny*steps (${work}) exceeds maxLandscapeWork=${LIMITS.maxLandscapeWork}`,
        'BUDGET_EXCEEDED'
      );
    }
  }

  return cfg;
}

function bisectSurface(sampler, xc, yc, zLo, zHi) {
  let lo = zLo;
  let hi = zHi;
  for (let k = 0; k < BISECT_ITERATIONS; k++) {
    const mid = 0.5 * (lo + hi);
    if (sampler(xc, yc, mid).id !== AIR_ID) {
      lo = mid;
    } else {
      hi = mid;
    }
  }
  return 0.5 * (lo + hi);
}

function createExactSampler(project) {
  const cfg = validateInput(project);
  const sampleFn = structure.makeSampler(cfg);
  return {
    units: 'm',
    sample(x, y, z) {
      if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z)) {
        throw createValidationError('Coordinates (x, y, z) must be finite numbers', 'VALIDATION_ERROR');
      }
      const res = sampleFn(x, y, z);
      const pb = structure.pullbackPoint(cfg, x, y, z);
      return {
        x,
        y,
        z,
        units: 'm',
        id: res.id,
        block: res.block,
        pullback: { x: pb.x, y: pb.y, z: pb.z, block: pb.block }
      };
    },
    pullback(x, y, z) {
      return structure.pullbackPoint(cfg, x, y, z);
    },
    forward(x, y, z) {
      return structure.forwardPoint(cfg, x, y, z);
    }
  };
}

function sampleExact(project, x, y, z) {
  return createExactSampler(project).sample(x, y, z);
}

function sampleNearest(solution, x, y, z) {
  if (!solution || !solution.extents || !solution.arrays) {
    throw new Error('sampleNearest requires a solve() result object');
  }
  if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z)) {
    throw new Error('Coordinates (x, y, z) must be finite numbers');
  }
  const ex = solution.extents;
  if (x < ex.xMin || x > ex.xMax || y < ex.yMin || y > ex.yMax || z < ex.zMin || z > ex.zMax) {
    return {
      inBounds: false,
      x,
      y,
      z,
      units: 'm',
      id: AIR_ID,
      block: 0
    };
  }
  const ix = Math.min(ex.nx - 1, Math.max(0, Math.floor((x - ex.xMin) / ex.dx)));
  const iy = Math.min(ex.ny - 1, Math.max(0, Math.floor((y - ex.yMin) / ex.dy)));
  const iz = Math.min(ex.nz - 1, Math.max(0, Math.floor((z - ex.zMin) / ex.dz)));
  const idx = ix + ex.nx * (iy + ex.ny * iz);
  return {
    inBounds: true,
    x,
    y,
    z,
    units: 'm',
    ix,
    iy,
    iz,
    center: {
      x: ex.xMin + (ix + 0.5) * ex.dx,
      y: ex.yMin + (iy + 0.5) * ex.dy,
      z: ex.zMin + (iz + 0.5) * ex.dz
    },
    id: solution.arrays.volume[idx],
    block: solution.arrays.blocks[idx]
  };
}

function buildUnitSummary(cfg, volume, voxelVolumeM3) {
  const counts = new Map();
  counts.set(AIR_ID, 0);
  for (let i = 1; i <= cfg.layers.length; i++) counts.set(i, 0);
  counts.set(BASEMENT_ID, 0);
  counts.set(SEDIMENT_ID, 0);

  for (let i = 0; i < volume.length; i++) {
    const id = volume[i];
    counts.set(id, (counts.get(id) || 0) + 1);
  }

  const totalVoxels = volume.length;
  const airCount = counts.get(AIR_ID) || 0;
  const solidVoxels = totalVoxels - airCount;

  const makeEntry = (id, name, kind, color, thicknessM) => {
    const voxelCount = counts.get(id) || 0;
    return {
      id,
      name,
      kind,
      color,
      thicknessM,
      voxelCount,
      volumeM3: voxelCount * voxelVolumeM3,
      gridFraction: totalVoxels > 0 ? voxelCount / totalVoxels : 0,
      solidFraction: kind === 'air' ? 0 : (solidVoxels > 0 ? voxelCount / solidVoxels : 0)
    };
  };

  const units = [makeEntry(AIR_ID, 'Air', 'air', '#ffffff', null)];
  for (let i = 0; i < cfg.layers.length; i++) {
    const layer = cfg.layers[i];
    units.push(makeEntry(i + 1, layer.name, 'layer', layer.color, layer.thickness));
  }
  units.push(makeEntry(BASEMENT_ID, 'Basement', 'basement', '#4a4e54', null));
  units.push(makeEntry(SEDIMENT_ID, 'Deposited Sediment', 'sediment', '#e6c88a', null));

  return { units, totalVoxels, solidVoxels, airVoxels: airCount };
}

function solve(input) {
  const t0 = performance.now();
  const cfg = validateInput(input);

  const { width, depth, zMin, zMax, nx, ny, nz } = cfg.domain;
  const dx = width / nx;
  const dy = depth / ny;
  const dz = (zMax - zMin) / nz;
  const cellAreaM2 = dx * dy;
  const voxelVolumeM3 = cellAreaM2 * dz;
  const surfaceCount = nx * ny;
  const voxelCount = surfaceCount * nz;

  const sampler = structure.makeSampler(cfg);

  // Volume layout: x-fast, then y, then z -> idx = ix + nx * (iy + ny * iz).
  const volume = new Uint16Array(voxelCount);
  const blocks = new Uint16Array(voxelCount);

  for (let iz = 0; iz < nz; iz++) {
    const zc = zMin + (iz + 0.5) * dz;
    const zOff = iz * surfaceCount;
    for (let iy = 0; iy < ny; iy++) {
      const yc = (iy + 0.5) * dy;
      const yzOff = zOff + iy * nx;
      for (let ix = 0; ix < nx; ix++) {
        const xc = (ix + 0.5) * dx;
        const s = sampler(xc, yc, zc);
        const idx = yzOff + ix;
        volume[idx] = s.id;
        blocks[idx] = s.block;
      }
    }
  }

  // Extract top-of-rock surface heights by bracketing voxel intervals and bisecting.
  const initialSurface = new Float64Array(surfaceCount);
  const active = new Uint8Array(surfaceCount);
  const surfaceFlags = new Uint8Array(surfaceCount);

  let roofTouchedColumns = 0;
  let footprintHoleColumns = 0;
  let internalAirVoxels = 0;

  for (let iy = 0; iy < ny; iy++) {
    const yc = (iy + 0.5) * dy;
    const rowOff = iy * nx;
    for (let ix = 0; ix < nx; ix++) {
      const xc = (ix + 0.5) * dx;
      const col = rowOff + ix;

      let izTop = -1;
      for (let iz = nz - 1; iz >= 0; iz--) {
        if (volume[col + iz * surfaceCount] !== AIR_ID) {
          izTop = iz;
          break;
        }
      }

      if (izTop > 0) {
        for (let iz = 0; iz < izTop; iz++) {
          if (volume[col + iz * surfaceCount] === AIR_ID) internalAirVoxels++;
        }
      }

      if (izTop === -1) {
        if (sampler(xc, yc, zMin).id !== AIR_ID) {
          initialSurface[col] = bisectSurface(sampler, xc, yc, zMin, zMin + 0.5 * dz);
          active[col] = 1;
        } else {
          initialSurface[col] = zMin;
          active[col] = 0;
          surfaceFlags[col] |= SURFACE_FLAG_HOLE;
          footprintHoleColumns++;
        }
      } else if (izTop === nz - 1) {
        active[col] = 1;
        if (sampler(xc, yc, zMax).id !== AIR_ID) {
          initialSurface[col] = zMax;
          surfaceFlags[col] |= SURFACE_FLAG_ROOF_CLIPPED;
          roofTouchedColumns++;
        } else {
          initialSurface[col] = bisectSurface(sampler, xc, yc, zMin + (nz - 0.5) * dz, zMax);
        }
      } else {
        active[col] = 1;
        const zLo = zMin + (izTop + 0.5) * dz;
        const zHi = zMin + (izTop + 1.5) * dz;
        initialSurface[col] = bisectSurface(sampler, xc, yc, zLo, zHi);
      }
    }
  }

  // Run 2D landscape evolution on extracted structural bedrock surface.
  const lsResult = landscape.evolve({
    nx,
    ny,
    dx,
    dy,
    bedrock: initialSurface,
    active,
    params: cfg.landscape
  });

  // Apply evolved bedrock and sediment to 3D volume:
  // - Only carve voxels strictly above modeled surface roof (bedrock + sediment).
  // - Only fill SEDIMENT_ID strictly above eroded bedrock and <= modeled sediment roof.
  // - Never overwrite voxels at or below bedrock (preserves stratigraphy and internal air below bedrock).
  const bedrock = lsResult.bedrock;
  const sediment = lsResult.sediment;
  const topography = new Float64Array(surfaceCount);

  let baseClippedColumns = 0;
  let sedimentClippedColumns = 0;
  let erodedVoxels = 0;
  let sedimentVoxels = 0;

  for (let col = 0; col < surfaceCount; col++) {
    const zBed = bedrock[col];
    const sed = sediment[col];
    const zRoof = zBed + sed;
    topography[col] = zRoof;

    if (!active[col]) continue;
    if (zBed < zMin) {
      surfaceFlags[col] |= SURFACE_FLAG_BASE_CLIPPED;
      baseClippedColumns++;
    }
    if (zRoof > zMax) {
      surfaceFlags[col] |= SURFACE_FLAG_SEDIMENT_CLIPPED;
      sedimentClippedColumns++;
    }

    for (let iz = 0; iz < nz; iz++) {
      const zc = zMin + (iz + 0.5) * dz;
      const idx = col + iz * surfaceCount;
      if (zc > zRoof) {
        if (volume[idx] !== AIR_ID) {
          volume[idx] = AIR_ID;
          blocks[idx] = 0;
          erodedVoxels++;
        }
      } else if (zc > zBed) {
        if (volume[idx] !== AIR_ID) {
          erodedVoxels++;
        }
        volume[idx] = SEDIMENT_ID;
        blocks[idx] = 0;
        sedimentVoxels++;
      }
    }
  }

  const unitSummary = buildUnitSummary(cfg, volume, voxelVolumeM3);
  const elapsedMs = performance.now() - t0;

  const extents = {
    xMin: 0,
    xMax: width,
    yMin: 0,
    yMax: depth,
    zMin,
    zMax,
    width,
    depth,
    height: zMax - zMin,
    nx,
    ny,
    nz,
    dx,
    dy,
    dz,
    cellAreaM2,
    voxelVolumeM3
  };

  const gridCoarseness = {
    dx,
    dy,
    dz,
    cellAreaM2,
    voxelVolumeM3,
    maxNearestErrorM: 0.5 * Math.hypot(dx, dy, dz),
    surfaceBisectPrecisionM: dz / Math.pow(2, BISECT_ITERATIONS + 1)
  };

  const layout = {
    volumeOrder: 'x-fast, then y, then z',
    volumeIndexFormula: 'ix + nx * (iy + ny * iz)',
    surfaceOrder: 'x-fast, then y',
    surfaceIndexFormula: 'ix + nx * iy',
    voxelCenterFormula: 'x=(ix+0.5)*dx, y=(iy+0.5)*dy, z=zMin+(iz+0.5)*dz',
    endianness: 'little-endian',
    fields: {
      volume: { dtype: 'uint16', length: voxelCount, bytesPerElement: 2 },
      blocks: { dtype: 'uint16', length: voxelCount, bytesPerElement: 2 },
      initialSurface: { dtype: 'float64', length: surfaceCount, bytesPerElement: 8 },
      bedrock: { dtype: 'float64', length: surfaceCount, bytesPerElement: 8 },
      sediment: { dtype: 'float64', length: surfaceCount, bytesPerElement: 8 },
      topography: { dtype: 'float64', length: surfaceCount, bytesPerElement: 8 },
      active: { dtype: 'uint8', length: surfaceCount, bytesPerElement: 1 },
      surfaceFlags: { dtype: 'uint8', length: surfaceCount, bytesPerElement: 1 },
      flowArea: { dtype: 'float64', length: surfaceCount, bytesPerElement: 8 },
      flowSlope: { dtype: 'float64', length: surfaceCount, bytesPerElement: 8 }
    }
  };

  const clipping = {
    bisectIterations: BISECT_ITERATIONS,
    surfacePrecisionM: gridCoarseness.surfaceBisectPrecisionM,
    roofTouchedColumns,
    footprintHoleColumns,
    baseClippedColumns,
    sedimentClippedColumns,
    internalAirVoxels,
    erodedVoxels,
    sedimentVoxels,
    hasApproximationOrClipping:
      roofTouchedColumns > 0 ||
      footprintHoleColumns > 0 ||
      baseClippedColumns > 0 ||
      sedimentClippedColumns > 0 ||
      internalAirVoxels > 0
  };

  const budget = {
    landscape: lsResult.budget,
    voxelized: {
      erodedVoxels,
      sedimentVoxels,
      erodedVolumeM3: erodedVoxels * voxelVolumeM3,
      sedimentVolumeM3: sedimentVoxels * voxelVolumeM3,
      heightfieldIncisedM3: lsResult.budget.total.finalIncisedM3,
      heightfieldStoredSedimentM3: lsResult.budget.total.finalStoredSedimentM3
    },
    limits: LIMITS,
    usage: {
      voxels: voxelCount,
      surfaceCells: surfaceCount,
      landscapeSteps: cfg.landscape.enabled && cfg.landscape.years > 0 ? cfg.landscape.steps : 0,
      landscapeWork: cfg.landscape.enabled && cfg.landscape.years > 0 ? surfaceCount * cfg.landscape.steps : 0
    }
  };

  return {
    project: cfg,
    metadata: {
      ...MODEL_INFO,
      elapsedMs,
      totalVoxels: unitSummary.totalVoxels,
      solidVoxels: unitSummary.solidVoxels,
      airVoxels: unitSummary.airVoxels,
      clipping,
      surfaceFlagBits: {
        HOLE: SURFACE_FLAG_HOLE,
        ROOF_CLIPPED: SURFACE_FLAG_ROOF_CLIPPED,
        BASE_CLIPPED: SURFACE_FLAG_BASE_CLIPPED,
        SEDIMENT_CLIPPED: SURFACE_FLAG_SEDIMENT_CLIPPED
      },
      materialIds: {
        AIR_ID,
        BASEMENT_ID,
        SEDIMENT_ID,
        layerIdRange: [1, cfg.layers.length]
      }
    },
    extents,
    gridCoarseness,
    layout,
    units: unitSummary.units,
    budget,
    arrays: {
      volume,
      blocks,
      initialSurface,
      bedrock,
      sediment,
      topography,
      active,
      surfaceFlags,
      flowArea: lsResult.flow.area,
      flowSlope: lsResult.flow.slope
    }
  };
}

function encodeTypedArrayBase64(typedArray) {
  const bytes = Buffer.from(typedArray.buffer, typedArray.byteOffset, typedArray.byteLength);
  if (IS_LITTLE_ENDIAN || typedArray.BYTES_PER_ELEMENT === 1) {
    return bytes.toString('base64');
  }
  const copy = Buffer.from(bytes);
  if (typedArray.BYTES_PER_ELEMENT === 2) copy.swap16();
  else if (typedArray.BYTES_PER_ELEMENT === 4) copy.swap32();
  else if (typedArray.BYTES_PER_ELEMENT === 8) copy.swap64();
  return copy.toString('base64');
}

function decodeTypedArrayBase64(b64, dtype) {
  const buf = Buffer.from(b64, 'base64');
  const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
  if (!IS_LITTLE_ENDIAN) {
    const view = Buffer.from(ab);
    if (dtype === 'uint16') view.swap16();
    else if (dtype === 'float64') view.swap64();
  }
  if (dtype === 'uint16') return new Uint16Array(ab);
  if (dtype === 'float64') return new Float64Array(ab);
  if (dtype === 'uint8') return new Uint8Array(ab);
  throw new Error(`Unsupported dtype: ${dtype}`);
}

function serializeSolution(solution, options) {
  const encoding = (options && options.encoding) || 'base64';
  if (encoding !== 'base64' && encoding !== 'array') {
    throw createValidationError('encoding must be "base64" or "array"', 'VALIDATION_ERROR');
  }

  const encodedArrays = {};
  for (const [key, arr] of Object.entries(solution.arrays)) {
    encodedArrays[key] = encoding === 'base64' ? encodeTypedArrayBase64(arr) : Array.from(arr);
  }

  return {
    project: solution.project,
    metadata: solution.metadata,
    extents: solution.extents,
    gridCoarseness: solution.gridCoarseness,
    layout: {
      ...solution.layout,
      encoding
    },
    units: solution.units,
    budget: solution.budget,
    arrays: encodedArrays
  };
}

module.exports = {
  AIR_ID,
  BASEMENT_ID,
  SEDIMENT_ID,
  SURFACE_FLAG_HOLE,
  SURFACE_FLAG_ROOF_CLIPPED,
  SURFACE_FLAG_BASE_CLIPPED,
  SURFACE_FLAG_SEDIMENT_CLIPPED,
  LIMITS,
  MODEL_INFO,
  defaults: structure.defaults,
  validateInput,
  solve,
  createExactSampler,
  sampleExact,
  sampleNearest,
  serializeSolution,
  encodeTypedArrayBase64,
  decodeTypedArrayBase64
};
