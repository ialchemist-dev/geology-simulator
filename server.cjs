'use strict';

// Localhost-only HTTP server for the 3D kinematic geological simulator (Node v22 CommonJS, zero dependencies).
// Binds strictly to 127.0.0.1, serves allowlisted static files and in-memory JSON API endpoints only.
// No external connections, no automatic disk writes, no analytics, no automatic browser launch.

const http = require('http');
const fs = require('fs');
const path = require('path');
const model = require('./model.cjs');

const DEFAULT_HOST = '127.0.0.1';
const DEFAULT_PORT = 8766;
const MAX_JSON_BYTES = 256 * 1024;

const ALLOWED_STATIC = Object.freeze({
  '/': { file: 'index.html', contentType: 'text/html; charset=utf-8' },
  '/index.html': { file: 'index.html', contentType: 'text/html; charset=utf-8' },
  '/app.js': { file: 'app.js', contentType: 'application/javascript; charset=utf-8' },
  '/app.css': { file: 'app.css', contentType: 'text/css; charset=utf-8' }
});

const CSP_HEADER = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self' data: blob:",
  "connect-src 'self'",
  "font-src 'self'",
  "object-src 'none'",
  "base-uri 'none'",
  "frame-ancestors 'none'",
  "form-action 'self'"
].join('; ');

function parsePort(raw) {
  if (raw === undefined || raw === null || raw === '') return DEFAULT_PORT;
  const str = String(raw).trim();
  if (!/^\d+$/.test(str)) {
    throw new Error(`Invalid PORT "${raw}": must be an integer in [0, 65535]`);
  }
  const num = Number(str);
  if (!Number.isInteger(num) || num < 0 || num > 65535) {
    throw new Error(`Invalid PORT "${raw}": must be an integer in [0, 65535]`);
  }
  return num;
}

function isLoopbackHostname(hostname) {
  const h = String(hostname || '').toLowerCase();
  return h === '127.0.0.1' || h === 'localhost' || h === '[::1]' || h === '::1';
}

function validateHostAndOrigin(req) {
  const rawHost = req.headers.host;
  if (typeof rawHost !== 'string' || !rawHost.trim() || /[\s/\\@]/.test(rawHost)) {
    return { ok: false, reason: 'Missing or invalid Host header' };
  }

  let hostUrl;
  try {
    hostUrl = new URL(`http://${rawHost}`);
  } catch {
    return { ok: false, reason: 'Malformed Host header' };
  }

  if (!isLoopbackHostname(hostUrl.hostname) || hostUrl.host.toLowerCase() !== rawHost.toLowerCase()) {
    return { ok: false, reason: 'Host header must be loopback (127.0.0.1, localhost, or [::1])' };
  }

  const rawOrigin = req.headers.origin;
  if (rawOrigin !== undefined) {
    if (typeof rawOrigin !== 'string' || !rawOrigin.trim()) {
      return { ok: false, reason: 'Invalid Origin header' };
    }
    let originUrl;
    try {
      originUrl = new URL(rawOrigin);
    } catch {
      return { ok: false, reason: 'Malformed Origin header' };
    }
    if (
      originUrl.protocol !== 'http:' ||
      !isLoopbackHostname(originUrl.hostname) ||
      originUrl.host.toLowerCase() !== hostUrl.host.toLowerCase()
    ) {
      return { ok: false, reason: 'Origin header must match loopback same-origin Host' };
    }
  }

  return { ok: true };
}

function setSecurityHeaders(res) {
  res.setHeader('Content-Security-Policy', CSP_HEADER);
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'no-referrer');
  res.setHeader('Cache-Control', 'no-store');
}

function sendJson(res, statusCode, payload) {
  const body = Buffer.from(JSON.stringify(payload), 'utf8');
  setSecurityHeaders(res);
  res.writeHead(statusCode, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': body.length
  });
  res.end(body);
}

function sendError(res, statusCode, code, message, extra) {
  const errObj = { code, message };
  if (extra) Object.assign(errObj, extra);
  sendJson(res, statusCode, { error: errObj });
}

function readJsonBody(req, maxBytes) {
  return new Promise((resolve, reject) => {
    const contentLength = req.headers['content-length'];
    if (contentLength !== undefined) {
      const len = Number(contentLength);
      if (Number.isFinite(len) && len > maxBytes) {
        const err = new Error(`JSON request body exceeds ${maxBytes} bytes`);
        err.statusCode = 413;
        err.code = 'PAYLOAD_TOO_LARGE';
        reject(err);
        return;
      }
    }

    const chunks = [];
    let total = 0;
    let settled = false;

    req.on('data', (chunk) => {
      if (settled) return;
      total += chunk.length;
      if (total > maxBytes) {
        settled = true;
        const err = new Error(`JSON request body exceeds ${maxBytes} bytes`);
        err.statusCode = 413;
        err.code = 'PAYLOAD_TOO_LARGE';
        req.pause();
        reject(err);
        return;
      }
      chunks.push(chunk);
    });

    req.on('end', () => {
      if (settled) return;
      settled = true;
      const text = Buffer.concat(chunks, total).toString('utf8');
      if (!text.trim()) {
        const err = new Error('Request body must be non-empty JSON');
        err.statusCode = 400;
        err.code = 'INVALID_JSON';
        reject(err);
        return;
      }
      try {
        resolve(JSON.parse(text));
      } catch {
        const err = new Error('Malformed JSON request body');
        err.statusCode = 400;
        err.code = 'INVALID_JSON';
        reject(err);
      }
    });

    req.on('error', (err) => {
      if (settled) return;
      settled = true;
      err.statusCode = 400;
      err.code = 'READ_ERROR';
      reject(err);
    });
  });
}

function createAppServer(options) {
  const opts = options || {};
  const staticDir = path.resolve(opts.staticDir || __dirname);
  const maxJsonBytes = Number.isInteger(opts.maxJsonBytes) && opts.maxJsonBytes > 0
    ? opts.maxJsonBytes
    : MAX_JSON_BYTES;

  return http.createServer(async (req, res) => {
    const check = validateHostAndOrigin(req);
    if (!check.ok) {
      sendError(res, 403, 'FORBIDDEN_ORIGIN_OR_HOST', check.reason);
      return;
    }

    let pathname;
    try {
      const parsed = new URL(req.url || '/', `http://${req.headers.host}`);
      pathname = parsed.pathname;
    } catch {
      sendError(res, 400, 'BAD_REQUEST', 'Malformed request URL');
      return;
    }

    // API: GET /api/example
    if (pathname === '/api/example') {
      if (req.method !== 'GET') {
        res.setHeader('Allow', 'GET');
        sendError(res, 405, 'METHOD_NOT_ALLOWED', 'GET required for /api/example');
        return;
      }
      sendJson(res, 200, {
        project: model.defaults(),
        limits: model.LIMITS,
        metadata: model.MODEL_INFO
      });
      return;
    }

    // API: POST /api/solve (in-memory only)
    if (pathname === '/api/solve') {
      if (req.method !== 'POST') {
        res.setHeader('Allow', 'POST');
        sendError(res, 405, 'METHOD_NOT_ALLOWED', 'POST required for /api/solve');
        return;
      }

      const contentType = String(req.headers['content-type'] || '').toLowerCase();
      if (!contentType.startsWith('application/json')) {
        sendError(res, 415, 'UNSUPPORTED_MEDIA_TYPE', 'Content-Type must be application/json');
        return;
      }

      let body;
      try {
        body = await readJsonBody(req, maxJsonBytes);
      } catch (err) {
        sendError(res, err.statusCode || 400, err.code || 'BAD_REQUEST', err.message);
        return;
      }

      if (!body || typeof body !== 'object' || Array.isArray(body)) {
        sendError(res, 422, 'VALIDATION_ERROR', 'Request JSON must be a project object or { project, encoding }');
        return;
      }

      const hasWrapper = Object.prototype.hasOwnProperty.call(body, 'project');
      const projectInput = hasWrapper ? body.project : body;
      const encoding = hasWrapper && body.encoding !== undefined ? body.encoding : 'base64';

      try {
        const solved = model.solve(projectInput);
        const serialized = model.serializeSolution(solved, { encoding });
        sendJson(res, 200, serialized);
      } catch (err) {
        if (err && err.statusCode === 422) {
          sendError(res, 422, err.code || 'VALIDATION_ERROR', err.message, { limits: model.LIMITS });
          return;
        }
        sendError(res, 500, 'SOLVER_ERROR', 'Internal solver error');
      }
      return;
    }

    // Static allowlist: index.html, app.js, app.css only
    if (Object.prototype.hasOwnProperty.call(ALLOWED_STATIC, pathname)) {
      if (req.method !== 'GET') {
        res.setHeader('Allow', 'GET');
        sendError(res, 405, 'METHOD_NOT_ALLOWED', 'GET required for static assets');
        return;
      }
      const entry = ALLOWED_STATIC[pathname];
      const fullPath = path.resolve(staticDir, entry.file);
      if (path.dirname(fullPath) !== staticDir) {
        sendError(res, 403, 'FORBIDDEN_PATH', 'Path outside static directory');
        return;
      }
      fs.readFile(fullPath, (err, data) => {
        if (err) {
          sendError(res, 404, 'NOT_FOUND', `Static asset ${entry.file} not found`);
          return;
        }
        setSecurityHeaders(res);
        res.writeHead(200, {
          'Content-Type': entry.contentType,
          'Content-Length': data.length
        });
        res.end(data);
      });
      return;
    }

    sendError(res, 404, 'NOT_FOUND', 'Endpoint not found');
  });
}

function startServer(options) {
  const opts = options || {};
  const port = opts.port !== undefined ? parsePort(opts.port) : parsePort(process.env.PORT);
  const server = createAppServer(opts);
  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, DEFAULT_HOST, () => {
      server.removeListener('error', reject);
      const addr = server.address();
      resolve({ server, host: DEFAULT_HOST, port: addr.port });
    });
  });
}

if (require.main === module) {
  startServer()
    .then(({ host, port }) => {
      process.stdout.write(`Geological simulator server listening on http://${host}:${port}\n`);
    })
    .catch((err) => {
      process.stderr.write(`Failed to start server: ${err.message}\n`);
      process.exitCode = 1;
    });
}

module.exports = {
  DEFAULT_HOST,
  DEFAULT_PORT,
  MAX_JSON_BYTES,
  ALLOWED_STATIC,
  CSP_HEADER,
  parsePort,
  isLoopbackHostname,
  validateHostAndOrigin,
  createAppServer,
  startServer
};
