// DEVELOPMENT ONLY. A stand-in for the API gateway's interceptor policy, so the whole flow runs locally.
//
// There is no gateway on a laptop, so nothing would start the Document and Credit agents. This sits in front of the
// local bank backend (the app and the lending MCP server both call it instead) and, after each successful write,
// posts the response to the right agent's webhook exactly as the real attachments do (ADR 0021/0022):
//   POST /applications               -> Document agent
//   POST /applications/{id}/papers   -> Document agent
//   PATCH /applications/{id}         -> Credit agent
//
//   BACKEND=http://127.0.0.1:18030 PORT=18031 \
//   DOCUMENT_WEBHOOK=http://127.0.0.1:18050/webhooks/loan-api/handle-response \
//   CREDIT_WEBHOOK=http://127.0.0.1:18070/webhooks/loan-api/handle-response node dev/gateway-shim.mjs
import { createServer } from 'node:http';

const BACKEND = process.env.BACKEND ?? 'http://127.0.0.1:18030';
const PORT = Number(process.env.PORT ?? 18031);
const DOCUMENT = process.env.DOCUMENT_WEBHOOK ?? 'http://127.0.0.1:18050/webhooks/loan-api/handle-response';
const CREDIT = process.env.CREDIT_WEBHOOK ?? 'http://127.0.0.1:18070/webhooks/loan-api/handle-response';
// Like the gateway's policy: wait a short time for the agent, and let the caller's response through whatever happens.
const WEBHOOK_TIMEOUT_MS = 3000;

function triggerFor(method, path) {
  if (method === 'POST' && path === '/applications') return { url: DOCUMENT, template: '/applications' };
  if (method === 'POST' && /^\/applications\/[^/]+\/papers$/.test(path)) return { url: DOCUMENT, template: '/applications/{id}/papers' };
  if (method === 'PATCH' && /^\/applications\/[^/]+$/.test(path)) return { url: CREDIT, template: '/applications/{id}' };
  return null;
}

createServer(async (req, res) => {
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  const body = Buffer.concat(chunks);
  const headers = { ...req.headers };
  delete headers.host;
  for (const h of ['content-length', 'transfer-encoding', 'connection']) delete headers[h];
  const upstream = await fetch(`${BACKEND}${req.url}`, {
    method: req.method,
    headers,
    body: ['GET', 'HEAD'].includes(req.method) ? undefined : body,
  }).catch(() => null);
  if (!upstream) {
    res.writeHead(502).end();
    return;
  }
  const payload = Buffer.from(await upstream.arrayBuffer());
  const path = new URL(req.url, 'http://x').pathname;
  const trigger = upstream.ok ? triggerFor(req.method, path) : null;
  if (trigger) {
    await fetch(trigger.url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        responseCode: upstream.status,
        responseBody: payload.toString('base64'),
        invocationContext: { method: req.method, pathTemplate: trigger.template },
      }),
      signal: AbortSignal.timeout(WEBHOOK_TIMEOUT_MS),
    }).catch((e) => console.warn(`webhook ${trigger.url} failed: ${e.name}`));
  }
  const out = Object.fromEntries([...upstream.headers].filter(([k]) => !['content-length', 'content-encoding', 'transfer-encoding', 'connection'].includes(k)));
  res.writeHead(upstream.status, out).end(payload);
}).listen(PORT, '127.0.0.1', () => console.log(`gateway shim on http://127.0.0.1:${PORT} -> ${BACKEND}`));
