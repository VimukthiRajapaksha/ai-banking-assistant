/**
 * Loan applications. Each application is one document: its papers, extracted
 * figures, recommendation and decision all live inside it, and its status says
 * where it stands.
 *
 * Whoever does a step changes the application with PATCH and sets the status
 * that follows. There are no transition rules and no history: this is a demo
 * backend, and the order of steps is the demo's, not this service's.
 *
 * The one guard here is the decision: setting APPROVED or DECLINED, or writing
 * `decision`, needs the `apex:bank:loans:decide` scope. The gateway can only
 * check scopes per operation, and every change is one PATCH, so the check on
 * this field lives here.
 */
import { randomUUID } from 'node:crypto';

import { Router } from 'express';

import { now } from '../data/utils.js';
import { findBusiness, state } from '../store.js';

export const loansRouter = Router();

const STATUSES = [
  'SUBMITTED',
  'WAITING_FOR_OWNER',
  'PAPERS_COMPLETE',
  'ANALYSIS',
  'READY_FOR_DECISION',
  'APPROVED',
  'DECLINED',
  'ACCEPTED',
  'MANUAL_WORK',
];
const DECIDE_SCOPE = 'apex:bank:loans:decide';
const MAX_FILE_BYTES = 5 * 1024 * 1024;

/** Fields a PATCH may change, by how they are combined. */
const SCALARS = ['amount', 'termYears', 'purpose', 'description', 'status', 'note'];
const OBJECTS = ['checklist', 'figures', 'recommendation', 'decision'];

const isObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const positive = (v) => typeof v === 'number' && Number.isFinite(v) && v > 0;
const BASE64 = /^[A-Za-z0-9+/]+={0,2}$/;

/** The scopes in the token the gateway forwarded, or null if there is none.
 *
 * The signature is not checked here: the gateway already did, and it is the
 * only way into this service. This is authorization from an unverified token,
 * which is only sound for that reason.
 */
function tokenScopes(req) {
  const [type, token] = String(req.headers.authorization ?? '').split(' ');
  if (type?.toLowerCase() !== 'bearer' || !token) return null;
  try {
    const claims = JSON.parse(Buffer.from(token.split('.')[1], 'base64url').toString('utf8'));
    const scopes = claims.scope ?? claims.scp;
    if (typeof scopes === 'string') return scopes.split(' ');
    if (Array.isArray(scopes)) return scopes;
    return null;
  } catch {
    return null;
  }
}

/** Validate new papers and turn them into stored documents, or return an error. */
function toDocuments(list) {
  if (!Array.isArray(list)) return { error: 'documents must be a list' };
  const documents = [];
  for (const doc of list) {
    if (!isObject(doc) || typeof doc.name !== 'string' || !doc.name || typeof doc.contentType !== 'string') {
      return { error: 'each document needs a name, a contentType and base64 content' };
    }
    if (typeof doc.content !== 'string' || doc.content.length % 4 !== 0 || !BASE64.test(doc.content)) {
      return { error: `document "${doc.name}" content is not valid base64` };
    }
    const size = Buffer.from(doc.content, 'base64').length;
    if (size > MAX_FILE_BYTES) return { error: `document "${doc.name}" is larger than 5 MB` };
    documents.push({ id: `doc-${randomUUID().slice(0, 8)}`, name: doc.name, contentType: doc.contentType, content: doc.content, size });
  }
  return { documents };
}

/** An application as callers see it: papers listed, never their content. */
const view = (app) => ({
  ...app,
  documents: app.documents.map(({ id, name, contentType, size }) => ({ id, name, contentType, size })),
});

const summary = (app) => ({
  id: app.id,
  businessId: app.businessId,
  amount: app.amount,
  termYears: app.termYears,
  status: app.status,
  updatedAt: app.updatedAt,
});

/** Create an application. It starts as SUBMITTED. */
loansRouter.post('/', (req, res) => {
  const { businessId, amount, termYears, purpose, description, consent, documents } = req.body ?? {};
  if (typeof businessId !== 'string' || !findBusiness(businessId)) {
    return res.status(400).json({ error: 'businessId must be the id of a known business' });
  }
  if (!positive(amount) || !positive(termYears)) {
    return res.status(400).json({ error: 'amount and termYears must be positive numbers' });
  }
  if (typeof purpose !== 'string' || !purpose) {
    return res.status(400).json({ error: 'purpose is required' });
  }
  if (description !== undefined && typeof description !== 'string') {
    return res.status(400).json({ error: 'description must be text' });
  }
  if (consent?.accounting !== true || consent?.transactions !== true) {
    return res.status(400).json({ error: 'consent.accounting and consent.transactions must both be true' });
  }
  const papers = toDocuments(documents ?? []);
  if (papers.error) return res.status(400).json({ error: papers.error });

  const stamp = now();
  const app = {
    id: `app-${randomUUID().slice(0, 8)}`,
    businessId,
    amount,
    termYears,
    purpose,
    description: description ?? null,
    consent: { accounting: true, transactions: true, at: stamp },
    status: 'SUBMITTED',
    documents: papers.documents,
    checklist: {},
    figures: {},
    recommendation: null,
    decision: null,
    note: null,
    createdAt: stamp,
    updatedAt: stamp,
  };
  state.applications.set(app.id, app);
  res.status(201).json(view(app));
});

/** List applications, newest change first, filtered by business or status. */
loansRouter.get('/', (req, res) => {
  const { businessId, status } = req.query;
  if (status !== undefined && !STATUSES.includes(status)) {
    return res.status(400).json({ error: `status must be one of ${STATUSES.join(', ')}` });
  }
  if (businessId !== undefined && typeof businessId !== 'string') {
    return res.status(400).json({ error: 'businessId must be text' });
  }
  const matching = [...state.applications.values()]
    .filter((a) => (businessId === undefined || a.businessId === businessId) && (status === undefined || a.status === status))
    .sort((a, b) => (a.updatedAt < b.updatedAt ? 1 : a.updatedAt > b.updatedAt ? -1 : 0));
  res.json(matching.map(summary));
});

loansRouter.get('/:id', (req, res) => {
  const app = state.applications.get(req.params.id);
  if (!app) return res.status(404).json({ error: 'Application not found' });
  res.json(view(app));
});

/** One stored paper, as the file itself. */
loansRouter.get('/:id/documents/:docId', (req, res) => {
  const app = state.applications.get(req.params.id);
  const doc = app?.documents.find((d) => d.id === req.params.docId);
  if (!doc) return res.status(404).json({ error: 'Document not found' });
  res.set('Content-Type', doc.contentType);
  res.set('Content-Disposition', `inline; filename="${doc.name.replace(/[^\w. -]/g, '_')}"`);
  res.send(Buffer.from(doc.content, 'base64'));
});

/** Change an application: send only what changes.
 *
 *  - simple fields replace the old value
 *  - `checklist`, `figures`, `recommendation` and `decision` merge into the
 *    stored object, one level deep
 *  - `documents` are added to the existing ones, never replace them
 */
loansRouter.patch('/:id', (req, res) => {
  const app = state.applications.get(req.params.id);
  if (!app) return res.status(404).json({ error: 'Application not found' });
  const body = req.body;
  if (!isObject(body) || Object.keys(body).length === 0) {
    return res.status(400).json({ error: 'send a JSON object with the fields to change' });
  }

  if (body.status === 'APPROVED' || body.status === 'DECLINED' || 'decision' in body) {
    if (!tokenScopes(req)?.includes(DECIDE_SCOPE)) {
      return res.status(403).json({ error: `Approving, declining or writing a decision needs the ${DECIDE_SCOPE} scope` });
    }
  }

  const allowed = [...SCALARS, ...OBJECTS, 'documents'];
  const unknown = Object.keys(body).find((key) => !allowed.includes(key));
  if (unknown) return res.status(400).json({ error: `"${unknown}" cannot be changed` });
  if (Object.values(body).some((v) => v === null)) return res.status(400).json({ error: 'null is not allowed' });

  if ('amount' in body && !positive(body.amount)) return res.status(400).json({ error: 'amount must be a positive number' });
  if ('termYears' in body && !positive(body.termYears)) return res.status(400).json({ error: 'termYears must be a positive number' });
  for (const key of ['purpose', 'description', 'note']) {
    if (key in body && typeof body[key] !== 'string') return res.status(400).json({ error: `${key} must be text` });
  }
  if ('status' in body && !STATUSES.includes(body.status)) {
    return res.status(400).json({ error: `status must be one of ${STATUSES.join(', ')}` });
  }
  for (const key of OBJECTS) {
    if (key in body && !isObject(body[key])) return res.status(400).json({ error: `${key} must be an object` });
  }
  const papers = 'documents' in body ? toDocuments(body.documents) : { documents: [] };
  if (papers.error) return res.status(400).json({ error: papers.error });

  for (const key of SCALARS) if (key in body) app[key] = body[key];
  for (const key of OBJECTS) if (key in body) app[key] = { ...(app[key] ?? {}), ...body[key] };
  app.documents.push(...papers.documents);
  app.updatedAt = now();
  res.json(view(app));
});
