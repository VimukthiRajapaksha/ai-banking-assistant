// Static file server for the built portal (dist/), with no dependencies.
//
// The WSO2 Developer Platform runs containers as a non-root user on a
// read-only filesystem, which rules out the Vite dev server (it writes its
// cache under node_modules) and stock nginx (it writes temp files). This
// writes nothing. Unknown paths that are not files get index.html, so client
// routes such as /oauth/callback survive a reload.
//
// Text files are sent compressed when the browser accepts it, from the .br and
// .gz copies scripts/precompress.mjs writes at build time. Every file carries
// an ETag, so a no-cache file the browser already holds costs a 304, not a
// second download.
import { createReadStream, readFileSync } from 'node:fs';
import { stat } from 'node:fs/promises';
import { createServer } from 'node:http';
import { extname, join, normalize, sep } from 'node:path';

import { securityHeaders } from './csp.mjs';

const ROOT = join(import.meta.dirname, 'dist');
const PORT = Number(process.env.PORT ?? 18080);
// The path prefix the app was built for (vite `base`), stripped from each
// request before it is looked up in dist/. Empty for the root.
const BASE_PATH = (process.env.BASE_PATH ?? '').replace(/\/+$/, '');

// /config.js from the environment: every VITE_* variable, as src/config.ts
// reads window.configs. Built once at start; with no VITE_* variable set, the
// file in dist/ is served instead. Environment variables, rather than a
// mounted file, so the same image serves any environment unchanged.
// Everything here reaches the browser: no secrets.
const runtimeConfig = Object.fromEntries(
  Object.entries(process.env).filter(([key]) => key.startsWith('VITE_')),
);
const CONFIG_JS = Object.keys(runtimeConfig).length
  ? `window.configs = ${JSON.stringify(runtimeConfig, null, 2)};\n`
  : null;

// The settings the browser will use, for the CSP's connect-src: the run-time VITE_* variables, else the config.js baked
// into dist/ at build time (--build-arg PORTAL_CONFIG), which is plain JSON after `window.configs =`.
function configured() {
  if (Object.keys(runtimeConfig).length) return runtimeConfig;
  try {
    const text = readFileSync(join(ROOT, 'config.js'), 'utf8');
    return JSON.parse(text.slice(text.indexOf('{'), text.lastIndexOf('}') + 1));
  } catch {
    return {};
  }
}
const SETTINGS = configured();
const SECURITY = securityHeaders({ authBaseUrl: SETTINGS.VITE_AUTH__BASE_URL, loanApiBaseUrl: SETTINGS.VITE_LOAN_API__BASE_URL });

const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.ico': 'image/x-icon',
  '.woff2': 'font/woff2',
};

async function fileAt(path) {
  try {
    const info = await stat(path);
    return info.isFile() ? info : null;
  } catch {
    return null;
  }
}

// normalize() resolves `..`, and the prefix check keeps the result inside ROOT.
// A malformed escape (`%E0%A4%A`) must not throw: an uncaught error in the request handler would end the process.
function pathFor(urlPath) {
  let decoded;
  try {
    decoded = decodeURIComponent(urlPath);
  } catch {
    return null;
  }
  const path = normalize(join(ROOT, decoded));
  // ROOT plus a separator, so a sibling folder that merely starts with the same letters (dist2) is outside.
  return path === ROOT || path.startsWith(ROOT + sep) ? path : null;
}

// The codings the browser accepts, without the ones it refuses with q=0.
function accepted(header = '') {
  return new Set(
    header
      .split(',')
      .map((part) => part.trim().split(';'))
      .filter(([, q]) => !q || Number(q.trim().replace(/^q=/, '')) > 0)
      .map(([coding]) => coding.trim().toLowerCase()),
  );
}

// Best first. The precompressed copy is used only when it exists: images have none.
const CODINGS = [
  ['br', '.br'],
  ['gzip', '.gz'],
];

async function variantOf(path, acceptEncoding) {
  const accepts = accepted(acceptEncoding);
  for (const [coding, suffix] of CODINGS) {
    if (!accepts.has(coding)) continue;
    const info = await fileAt(path + suffix);
    if (info) return { path: path + suffix, info, coding };
  }
  return null;
}

async function handle(req, res) {
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    res.writeHead(405, { Allow: 'GET, HEAD', ...SECURITY }).end();
    return;
  }
  let urlPath = new URL(req.url ?? '/', 'http://localhost').pathname;
  if (BASE_PATH) {
    if (urlPath !== BASE_PATH && !urlPath.startsWith(`${BASE_PATH}/`)) {
      res.writeHead(404, SECURITY).end();
      return;
    }
    urlPath = urlPath.slice(BASE_PATH.length) || '/';
  }
  if (urlPath === '/config.js' && CONFIG_JS) {
    res.writeHead(200, {
      ...SECURITY,
      'Content-Type': TYPES['.js'],
      'Cache-Control': 'no-cache',
    });
    res.end(req.method === 'HEAD' ? undefined : CONFIG_JS);
    return;
  }
  // Hashed assets never change; index.html and the per-environment config.js
  // must be re-read on every load.
  const immutable = urlPath.startsWith('/assets/');
  const requested = pathFor(urlPath);
  const found = requested && (await fileAt(requested)) ? requested : null;
  if (!found && immutable) {
    // A missing asset is a stale page asking for an old build's file: say so,
    // rather than answering with index.html as JavaScript.
    res.writeHead(404, SECURITY).end();
    return;
  }
  const path = found ?? join(ROOT, 'index.html');
  const variant = await variantOf(path, req.headers['accept-encoding']);
  const sent = variant ?? { path, info: await fileAt(path), coding: null };
  // Weak, and per coding: the compressed and plain bodies differ byte for byte.
  const etag = `W/"${sent.info.size.toString(16)}-${Math.trunc(sent.info.mtimeMs).toString(16)}${sent.coding ? `-${sent.coding}` : ''}"`;
  const headers = {
    ...SECURITY,
    'Content-Type': TYPES[extname(path)] ?? 'application/octet-stream',
    'Cache-Control': immutable ? 'public, max-age=31536000, immutable' : 'no-cache',
    ETag: etag,
    'Last-Modified': sent.info.mtime.toUTCString(),
    // Caches must keep the plain and compressed responses apart.
    Vary: 'Accept-Encoding',
    'X-Content-Type-Options': 'nosniff',
  };
  if (sent.coding) headers['Content-Encoding'] = sent.coding;
  const tags = (req.headers['if-none-match'] ?? '').split(',').map((tag) => tag.trim());
  if (tags.includes(etag) || tags.includes('*')) {
    res.writeHead(304, headers).end();
    return;
  }
  res.writeHead(200, { ...headers, 'Content-Length': sent.info.size });
  if (req.method === 'HEAD') {
    res.end();
    return;
  }
  createReadStream(sent.path).pipe(res);
}

// Whatever goes wrong in a request ends that request, never the process.
createServer((req, res) => {
  handle(req, res).catch(() => {
    if (!res.headersSent) res.writeHead(500, SECURITY);
    res.end();
  });
}).listen(PORT, '0.0.0.0', () => console.log(`Lending portal on http://0.0.0.0:${PORT}`));
