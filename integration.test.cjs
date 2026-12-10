'use strict';

// Integration test suite for model.cjs and server.cjs (Node v22 built-in test runner, zero dependencies).
// Execution requires the external supervisor: `node --test integration.test.cjs`.

const { describe, it, before, after } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const structure = require('./structure.cjs');
const model = require('./model.cjs');
const serverMod = require('./server.cjs');

function httpRequest({ port, method = 'GET', reqPath = '/', headers = {}, body = null }) {
  return new Promise((resolve, reject) => {
    const req = http.request(
      {
        hostname: '127.0.0.1',
        port,
        path: reqPath,
        method,
        headers
      },
      (res) => {
        const chunks = [];
        res.on('data', (c) => chunks.push(c));
        res.on('end', () => {
          const raw = Buffer.concat(chunks).toString('utf8');
          let json = null;
          try {
            json = JSON.parse(raw);
          } catch {
            // non-JSON response
          }
          resolve({ status: res.statusCode, headers: res.headers, raw, json });
        });
      }
    );
    req.on('error', reject);
    if (body !== null) req.write(body);
    req.end();
  });
}

describe('model.cjs direct solver integration', () => {
  it('solves nonempty default project with SI units, honest metadata, and exact unit count sum', () => {
    const proj = structure.defaults();
    const sol = model.solve(proj);

    assert.equal(sol.extents.nx, proj.domain.nx);
    assert.equal(sol.extents.ny, proj.domain.ny);
    assert.equal(sol.extents.nz, proj.domain.nz);
    assert.equal(sol.metadata.siUnits.length, 'm');
    assert.equal(sol.metadata.siUnits.time, 'yr');
    assert.equal(sol.metadata.siUnits.zAxis, 'positive upwards');
    assert.ok(sol.metadata.disclaimers.length >= 2);

    const totalVoxels = proj.domain.nx * proj.domain.ny * proj.domain.nz;
    assert.equal(sol.arrays.volume.length, totalVoxels);
    assert.equal(sol.arrays.blocks.length, totalVoxels);
    assert.equal(sol.arrays.bedrock.length, proj.domain.nx * proj.domain.ny);

    const sumCounts = sol.units.reduce((acc, u) => acc + u.voxelCount, 0);
    assert.equal(sumCounts, totalVoxels);

    // Every stratigraphic layer, air, and basement should be present in the default volume.
    for (let id = 1; id <= proj.layers.length; id++) {
      const unit = sol.units.find((u) => u.id === id);
      assert.ok(unit && unit.voxelCount > 0, `expected non-empty layer ${id}`);
    }
    const basement = sol.units.find((u) => u.id === model.BASEMENT_ID);
    const air = sol.units.find((u) => u.id === model.AIR_ID);
    assert.ok(basement.voxelCount > 0);
    assert.ok(air.voxelCount > 0);
    assert.ok(sol.metadata.solidVoxels > 0);

    // Landscape budget residual should be near zero.
    assert.ok(Math.abs(sol.budget.landscape.total.residualM3) < 1e-6);
  });

  it('maintains deterministic state round-trip and base64/array serialization fidelity', () => {
    const original = structure.defaults();
    original.domain.nx = 24;
    original.domain.ny = 16;
    original.domain.nz = 20;
    original.landscape.steps = 10;

    const copy = JSON.parse(JSON.stringify(original));
    const solA = model.solve(original);
    const solB = model.solve(copy);

    assert.deepEqual(solA.arrays.volume, solB.arrays.volume);
    assert.deepEqual(solA.arrays.blocks, solB.arrays.blocks);
    assert.deepEqual(solA.arrays.bedrock, solB.arrays.bedrock);
    assert.deepEqual(solA.arrays.sediment, solB.arrays.sediment);
    assert.deepEqual(solA.budget.landscape.total, solB.budget.landscape.total);

    const serB64 = model.serializeSolution(solA, { encoding: 'base64' });
    assert.equal(serB64.layout.encoding, 'base64');
    const decVol = model.decodeTypedArrayBase64(serB64.arrays.volume, 'uint16');
    const decBed = model.decodeTypedArrayBase64(serB64.arrays.bedrock, 'float64');
    const decFlags = model.decodeTypedArrayBase64(serB64.arrays.surfaceFlags, 'uint8');
    assert.deepEqual(decVol, solA.arrays.volume);
    assert.deepEqual(decBed, solA.arrays.bedrock);
    assert.deepEqual(decFlags, solA.arrays.surfaceFlags);

    const serArr = model.serializeSolution(solA, { encoding: 'array' });
    assert.equal(serArr.layout.encoding, 'array');
    assert.deepEqual(Uint16Array.from(serArr.arrays.volume), solA.arrays.volume);
  });

  it('matches 3D volume slices against exact structure.makeSampler with landscape disabled and enabled', () => {
    const proj = structure.defaults();
    proj.domain.nx = 30;
    proj.domain.ny = 18;
    proj.domain.nz = 24;
    proj.landscape.enabled = false;

    const solNoErosion = model.solve(proj);
    const sampler = structure.makeSampler(proj);
    const exact = model.createExactSampler(proj);
    const { nx, ny, nz, dx, dy, dz, zMin } = solNoErosion.extents;

    // Verify full x-z slice at mid-y matches exact sampler voxel-for-voxel.
    const iySlice = Math.floor(ny / 2);
    const yc = (iySlice + 0.5) * dy;
    for (let iz = 0; iz < nz; iz++) {
      const zc = zMin + (iz + 0.5) * dz;
      for (let ix = 0; ix < nx; ix++) {
        const xc = (ix + 0.5) * dx;
        const idx = ix + nx * (iySlice + ny * iz);
        const expected = sampler(xc, yc, zc);
        assert.equal(solNoErosion.arrays.volume[idx], expected.id);
        assert.equal(solNoErosion.arrays.blocks[idx], expected.block);

        const nearest = model.sampleNearest(solNoErosion, xc, yc, zc);
        assert.equal(nearest.inBounds, true);
        assert.equal(nearest.id, expected.id);
      }
    }

    // Arbitrary coordinate exact inverse map check.
    const probe = exact.sample(731.25, 412.5, 385.1);
    const fwd = exact.forward(probe.pullback.x, probe.pullback.y, probe.pullback.z);
    assert.ok(Math.abs(fwd.x - 731.25) < 1e-9);
    assert.ok(Math.abs(fwd.y - 412.5) < 1e-9);
    assert.ok(Math.abs(fwd.z - 385.1) < 1e-9);

    // Now enable landscape erosion + sedimentation and verify below-bedrock consistency.
    proj.landscape.enabled = true;
    proj.landscape.steps = 20;
    const solEroded = model.solve(proj);

    for (let iz = 0; iz < nz; iz++) {
      const zc = zMin + (iz + 0.5) * dz;
      for (let ix = 0; ix < nx; ix++) {
        const xc = (ix + 0.5) * dx;
        const col = ix + nx * iySlice;
        const idx = col + nx * ny * iz;
        const zBed = solEroded.arrays.bedrock[col];
        const zRoof = zBed + solEroded.arrays.sediment[col];

        if (zc > zRoof) {
          assert.equal(solEroded.arrays.volume[idx], model.AIR_ID);
        } else if (zc > zBed) {
          assert.equal(solEroded.arrays.volume[idx], model.SEDIMENT_ID);
        } else {
          const expected = sampler(xc, yc, zc);
          assert.equal(solEroded.arrays.volume[idx], expected.id);
          assert.equal(solEroded.arrays.blocks[idx], expected.block);
        }
      }
    }
  });

  it('extracts surface via bracket/bisect, reports roof-touched and footprint holes, and preserves internal air below bedrock', () => {
    // 1. Exact bracket/bisect accuracy on flat layer (top at z = 317.4 m).
    const flatProj = {
      version: 1,
      name: 'Flat Bisect Test',
      domain: { width: 1000, depth: 500, zMin: 0, zMax: 500, nx: 10, ny: 6, nz: 20 },
      layers: [{ name: 'Bed', color: '#cccccc', thickness: 217.4 }],
      base: { points: [{ x: 0, z: 100 }, { x: 1000, z: 100 }], strikeSlope: 0 },
      events: [],
      landscape: { enabled: false, years: 0, steps: 1, K: 0, m: 0.5, n: 1, settle: 0 }
    };
    const flatSol = model.solve(flatProj);
    for (let i = 0; i < flatSol.arrays.initialSurface.length; i++) {
      assert.ok(Math.abs(flatSol.arrays.initialSurface[i] - 317.4) < 1e-3);
      assert.equal(flatSol.arrays.active[i], 1);
    }

    // 2. Roof-touched clipping report.
    const roofProj = JSON.parse(JSON.stringify(flatProj));
    roofProj.layers[0].thickness = 600; // top at 700 > zMax (500)
    const roofSol = model.solve(roofProj);
    assert.equal(roofSol.metadata.clipping.roofTouchedColumns, 60);
    assert.equal(roofSol.arrays.initialSurface[0], 500);
    assert.ok((roofSol.arrays.surfaceFlags[0] & model.SURFACE_FLAG_ROOF_CLIPPED) !== 0);

    // 3. Footprint hole report (all-air domain where zMin is above top of rock).
    const holeProj = JSON.parse(JSON.stringify(flatProj));
    holeProj.domain.zMin = 400;
    holeProj.domain.zMax = 600;
    const holeSol = model.solve(holeProj);
    assert.equal(holeSol.metadata.clipping.footprintHoleColumns, 60);
    assert.equal(holeSol.arrays.active[0], 0);
    assert.ok((holeSol.arrays.surfaceFlags[0] & model.SURFACE_FLAG_HOLE) !== 0);

    // 4. Reverse-fault overhang creates genuine internal air below bedrock; erosion/sediment must NOT overwrite it.
    const overhangProj = {
      version: 1,
      name: 'Reverse Fault Overhang',
      domain: { width: 1000, depth: 400, zMin: 0, zMax: 600, nx: 40, ny: 8, nz: 30 },
      layers: [{ name: 'UnitA', color: '#aa8866', thickness: 150 }],
      base: { points: [{ x: 0, z: 100 }, { x: 1000, z: 100 }], strikeSlope: 0 },
      events: [
        {
          type: 'planarFault',
          name: 'Low-Angle Reverse',
          x0: 500,
          z0: 300,
          dipDeg: 30,
          dipDir: 1,
          strikeSlope: 0,
          throw: 150,
          dragWidth: 0,
          yCenter: 200,
          strikeLength: 0
        }
      ],
      landscape: { enabled: true, years: 20000, steps: 20, K: 1e-5, m: 0.5, n: 1.0, settle: 0.2, boundary: 'closed' }
    };
    const overSol = model.solve(overhangProj);
    assert.ok(overSol.metadata.clipping.internalAirVoxels > 0, 'expected internal air pocket beneath reverse fault');

    const sampler = structure.makeSampler(overhangProj);
    const { nx, ny, nz, dx, dy, dz, zMin } = overSol.extents;
    let verifiedInternalAir = 0;
    for (let iy = 0; iy < ny; iy++) {
      const yc = (iy + 0.5) * dy;
      for (let ix = 0; ix < nx; ix++) {
        const xc = (ix + 0.5) * dx;
        const col = ix + nx * iy;
        const zBed = overSol.arrays.bedrock[col];
        for (let iz = 0; iz < nz; iz++) {
          const zc = zMin + (iz + 0.5) * dz;
          if (zc <= zBed && sampler(xc, yc, zc).id === model.AIR_ID) {
            const idx = col + nx * ny * iz;
            assert.equal(overSol.arrays.volume[idx], model.AIR_ID, 'internal air below bedrock must never be overwritten');
            verifiedInternalAir++;
          }
        }
      }
    }
    assert.ok(verifiedInternalAir > 0);
  });

  it('rejects out-of-budget grids and invalid configs with statusCode 422', () => {
    const big = structure.defaults();
    big.domain.nx = 200;
    big.domain.ny = 200;
    big.domain.nz = 200;
    assert.throws(
      () => model.solve(big),
      (err) => err.statusCode === 422 && err.code === 'BUDGET_EXCEEDED'
    );

    const bad = structure.defaults();
    bad.domain.zMin = 1000;
    bad.domain.zMax = 500;
    assert.throws(
      () => model.solve(bad),
      (err) => err.statusCode === 422 && err.code === 'VALIDATION_ERROR'
    );
  });
});

describe('server.cjs real HTTP loopback integration', () => {
  let srv;
  let port;
  let tmpStaticDir;

  before(async () => {
    tmpStaticDir = fs.mkdtempSync(path.join(os.tmpdir(), 'geosim-static-'));
    fs.writeFileSync(path.join(tmpStaticDir, 'index.html'), '<!doctype html><html><body>ok</body></html>');
    fs.writeFileSync(path.join(tmpStaticDir, 'app.js'), 'console.log("ok");');
    fs.writeFileSync(path.join(tmpStaticDir, 'app.css'), 'body { margin: 0; }');
    fs.writeFileSync(path.join(tmpStaticDir, 'secret.txt'), 'do not serve');

    const started = await serverMod.startServer({ port: 0, staticDir: tmpStaticDir });
    srv = started.server;
    port = started.port;
    assert.equal(started.host, '127.0.0.1');
    assert.ok(port > 0);
  });

  after(async () => {
    if (srv) {
      await new Promise((resolve) => srv.close(resolve));
    }
    if (tmpStaticDir) {
      fs.rmSync(tmpStaticDir, { recursive: true, force: true });
    }
  });

  it('serves GET /api/example with CSP header and valid default project', async () => {
    const res = await httpRequest({ port, method: 'GET', reqPath: '/api/example' });
    assert.equal(res.status, 200);
    assert.ok(res.headers['content-security-policy'].includes("default-src 'self'"));
    assert.equal(res.json.project.version, 1);
    assert.ok(res.json.limits.maxVoxels > 0);
  });

  it('solves POST /api/solve over HTTP and matches direct model.solve()', async () => {
    const proj = structure.defaults();
    proj.domain.nx = 20;
    proj.domain.ny = 12;
    proj.domain.nz = 16;
    proj.landscape.steps = 10;

    const payload = JSON.stringify({ project: proj, encoding: 'base64' });
    const res = await httpRequest({
      port,
      method: 'POST',
      reqPath: '/api/solve',
      headers: {
        'Content-Type': 'application/json',
        'Origin': `http://127.0.0.1:${port}`,
        'Content-Length': Buffer.byteLength(payload)
      },
      body: payload
    });

    assert.equal(res.status, 200);
    assert.equal(res.json.layout.encoding, 'base64');
    const direct = model.solve(proj);
    const decodedVol = model.decodeTypedArrayBase64(res.json.arrays.volume, 'uint16');
    const decodedBed = model.decodeTypedArrayBase64(res.json.arrays.bedrock, 'float64');
    assert.deepEqual(decodedVol, direct.arrays.volume);
    assert.deepEqual(decodedBed, direct.arrays.bedrock);
  });

  it('returns 422 on invalid config and budget overflow, 400 on bad JSON, 413 on oversized body, 415 on wrong content-type', async () => {
    const badProj = structure.defaults();
    badProj.layers = [];
    const r422a = await httpRequest({
      port,
      method: 'POST',
      reqPath: '/api/solve',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(badProj)
    });
    assert.equal(r422a.status, 422);
    assert.equal(r422a.json.error.code, 'VALIDATION_ERROR');

    const bigProj = structure.defaults();
    bigProj.domain.nx = 250;
    bigProj.domain.ny = 250;
    bigProj.domain.nz = 250;
    const r422b = await httpRequest({
      port,
      method: 'POST',
      reqPath: '/api/solve',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(bigProj)
    });
    assert.equal(r422b.status, 422);
    assert.equal(r422b.json.error.code, 'BUDGET_EXCEEDED');

    const r400 = await httpRequest({
      port,
      method: 'POST',
      reqPath: '/api/solve',
      headers: { 'Content-Type': 'application/json' },
      body: '{not-valid-json'
    });
    assert.equal(r400.status, 400);

    const r415 = await httpRequest({
      port,
      method: 'POST',
      reqPath: '/api/solve',
      headers: { 'Content-Type': 'text/plain' },
      body: '{}'
    });
    assert.equal(r415.status, 415);

    const huge = '{"pad":"' + 'a'.repeat(serverMod.MAX_JSON_BYTES + 1024) + '"}';
    const r413 = await httpRequest({
      port,
      method: 'POST',
      reqPath: '/api/solve',
      headers: { 'Content-Type': 'application/json' },
      body: huge
    });
    assert.equal(r413.status, 413);
  });

  it('enforces static allowlist, method restrictions, and loopback Host/Origin checks', async () => {
    const rIndex = await httpRequest({ port, method: 'GET', reqPath: '/' });
    assert.equal(rIndex.status, 200);
    assert.ok(rIndex.headers['content-type'].startsWith('text/html'));

    const rJs = await httpRequest({ port, method: 'GET', reqPath: '/app.js' });
    assert.equal(rJs.status, 200);
    assert.ok(rJs.headers['content-type'].startsWith('application/javascript'));

    const rCss = await httpRequest({ port, method: 'GET', reqPath: '/app.css' });
    assert.equal(rCss.status, 200);
    assert.ok(rCss.headers['content-type'].startsWith('text/css'));

    const rSecret = await httpRequest({ port, method: 'GET', reqPath: '/secret.txt' });
    assert.equal(rSecret.status, 404);

    const rModel = await httpRequest({ port, method: 'GET', reqPath: '/model.cjs' });
    assert.equal(rModel.status, 404);

    const rMethod = await httpRequest({ port, method: 'GET', reqPath: '/api/solve' });
    assert.equal(rMethod.status, 405);

    const rBadHost = await httpRequest({
      port,
      method: 'GET',
      reqPath: '/api/example',
      headers: { Host: 'evil.example.com' }
    });
    assert.equal(rBadHost.status, 403);

    const rBadOrigin = await httpRequest({
      port,
      method: 'GET',
      reqPath: '/api/example',
      headers: { Origin: 'https://evil.example.com' }
    });
    assert.equal(rBadOrigin.status, 403);

    const rWrongPortOrigin = await httpRequest({
      port,
      method: 'GET',
      reqPath: '/api/example',
      headers: { Origin: 'http://127.0.0.1:9999' }
    });
    assert.equal(rWrongPortOrigin.status, 403);
  });
});
