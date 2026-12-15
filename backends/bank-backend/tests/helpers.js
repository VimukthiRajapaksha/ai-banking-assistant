/** A test server: the loan router mounted as in server.js, on a random port, with unsigned test tokens. */
import { once } from 'node:events';

import express from 'express';

import { businessesRouter } from '../src/routes/businesses.js';
import { loansRouter } from '../src/routes/loans.js';
import { reset, state } from '../src/store.js';

const app = express();
app.use('/applications', express.json({ limit: '15mb' }), loansRouter);
app.use('/businesses', express.json(), businessesRouter);
const server = app.listen(0, '127.0.0.1');
await once(server, 'listening');
export const base = `http://127.0.0.1:${server.address().port}`;
export const close = () => server.close();
export { reset, state };

const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
/** An unsigned JWT: the backend reads claims without verifying (the gateway already did). */
export const jwt = (claims) => `${b64({ alg: 'none' })}.${b64(claims)}.x`;

export const OWN = ['create', 'read', 'add-papers', 'accept'].map((a) => `apex:bank:loans:own:${a}`);
export const STAFF = ['apex:bank:loans:staff:read', 'apex:bank:loans:staff:edit'];
export const DECIDE = 'apex:bank:loans:decide';
export const SYSTEM = ['apex:bank:loans:create', 'apex:bank:loans:read', 'apex:bank:loans:update'];

export const owner = (sub = 'owner-a', business = 'biz-greenleaf', scopes = OWN) =>
  jwt({ sub, business_id: business, scope: scopes.join(' ') });
export const staff = (sub = 'officer-1', scopes = [...STAFF, DECIDE, 'apex:bank:business:read']) => jwt({ sub, scope: scopes.join(' ') });
export const system = (scopes = SYSTEM) => jwt({ sub: 'mcp-client', scope: scopes.join(' ') });

export async function call(method, path, token, body) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(base + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  const raw = Buffer.from(await res.arrayBuffer());
  let json = null;
  try { json = JSON.parse(raw.toString()); } catch { /* a file */ }
  return { status: res.status, body: json, raw, headers: res.headers };
}

export const pdf = (name = 'paper.pdf', extra = '') => ({
  name,
  contentType: 'application/pdf',
  content: Buffer.from(`%PDF-1.4\n% test ${extra}\n%%EOF`).toString('base64'),
});

export const newApplication = (over = {}) => ({
  businessId: 'biz-greenleaf',
  amount: 250000,
  termYears: 5,
  purpose: 'Equipment',
  consent: { accounting: true, transactions: true },
  documents: [pdf('accounts.pdf'), pdf('tax.pdf'), pdf('bank.pdf')],
  ...over,
});

/** An owner's application, created through the API; returns its id. */
export async function createApplication(sub = 'owner-a', business = 'biz-greenleaf', over = {}) {
  const res = await call('POST', '/applications', owner(sub, business), newApplication({ businessId: business, ...over }));
  if (res.status !== 201) throw new Error(`create failed: ${res.status} ${JSON.stringify(res.body)}`);
  return res.body.id;
}

/** Put an application in a state, as the agents and officers would leave it. */
export function setState(id, patch) {
  Object.assign(state.applications.get(id), patch);
}

export const recommendation = (over = {}) => ({
  suggestion: 'APPROVE',
  summary: 'The business can carry the repayment.',
  reasons: [{ point: 'Cash cover is 1.18', evidence: 'assessment' }],
  conditions: 'Review in a year.',
  screening: { watchListMatch: false },
  affordability: { monthlyCash: 6054.5, monthlyRepayment: 5129.13, rate: 0.085, cashCover: 1.18, verdict: 'TIGHT' },
  ...over,
});
