/**
 * Loan applications. Each application is one document: its papers, extracted
 * figures, recommendation and decision all live inside it, and its status says
 * where it stands.
 *
 * Who may do what depends on the caller (auth.js):
 *  - owner (a business owner's token): creates an application for their own
 *    business, reads only their own, adds papers when asked and accepts an offer,
 *    through three narrow operations. An owner can never PATCH.
 *  - staff (a credit officer's token): reads everything and makes only an
 *    officer's changes, each from the right status: edit the recommendation, send
 *    an application back, approve or decline (the last two need the decide scope).
 *  - system (the lending MCP server's client, tests): the original behaviour. Whoever
 *    does a step PATCHes the status that follows, with no transition rules; the
 *    only guard is the decision, which needs the decide scope.
 * Anything else is refused. The gateway checks scopes per operation; the rules here
 * are the ones it cannot express (whose application, which status, which field).
 */
import { randomUUID } from 'node:crypto';

import { Router } from 'express';

import { DECIDE_SCOPE, callerOf } from '../auth.js';
import { fullView, ownerSummary, ownerView, staffSummary } from '../loan-view.js';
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
/** The lending MCP server reads at most this many bytes of a paper, so a larger one could not be read. */
const MAX_FILE_BYTES = 5_000_000;

/** Fields a system PATCH may change, by how they are combined. */
const SCALARS = ['amount', 'termYears', 'purpose', 'description', 'status', 'note'];
const OBJECTS = ['checklist', 'figures', 'recommendation', 'decision'];

const isObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const positive = (v) => typeof v === 'number' && Number.isFinite(v) && v > 0;
const text = (v, max) => typeof v === 'string' && v.trim().length > 0 && v.length <= max;
const BASE64 = /^[A-Za-z0-9+/]+={0,2}$/;

const forbid = (res, message) => res.status(403).json({ error: message });

/** Set a status, stamping when it changed. */
function setStatus(app, status) {
  if (app.status !== status) {
    app.status = status;
    app.statusSince = now();
  }
}

/** Validate new papers and turn them into stored documents, or return an error.
 * Only PDFs are accepted: that is all the Document agent can read, and an uploaded
 * HTML or SVG file opened in a browser could run script in the officer's session. */
function toDocuments(list) {
  if (!Array.isArray(list)) return { error: 'documents must be a list' };
  const documents = [];
  for (const doc of list) {
    if (!isObject(doc) || typeof doc.name !== 'string' || !doc.name || typeof doc.contentType !== 'string') {
      return { error: 'each document needs a name, a contentType and base64 content' };
    }
    if (doc.contentType !== 'application/pdf') return { error: `document "${doc.name}" must be a PDF (application/pdf)` };
    if (typeof doc.content !== 'string' || doc.content.length % 4 !== 0 || !BASE64.test(doc.content)) {
      return { error: `document "${doc.name}" content is not valid base64` };
    }
    const bytes = Buffer.from(doc.content, 'base64');
    if (bytes.length > MAX_FILE_BYTES) return { error: `document "${doc.name}" is larger than ${MAX_FILE_BYTES} bytes` };
    if (bytes.subarray(0, 5).toString('latin1') !== '%PDF-') return { error: `document "${doc.name}" is not a PDF` };
    documents.push({ id: `doc-${randomUUID().slice(0, 8)}`, name: doc.name, contentType: doc.contentType, content: doc.content, size: bytes.length });
  }
  return { documents };
}

/** The caller, or answer 403. `scope` is the scope an owner or staff caller must carry for this operation. */
function authorize(req, res, { owner, staff }) {
  const caller = callerOf(req);
  if (!caller) {
    forbid(res, 'This token is not allowed to use loan applications');
    return null;
  }
  const needed = caller.kind === 'owner' ? owner : caller.kind === 'staff' ? staff : undefined;
  if (needed === null || (needed && !caller.has(needed))) {
    forbid(res, 'This token is not allowed to do this');
    return null;
  }
  return caller;
}

/** The application, if this caller may see it; owners see only their own (others read as missing). */
function visible(caller, id) {
  const app = state.applications.get(id);
  if (!app) return null;
  if (caller.kind === 'owner' && app.ownerId !== caller.sub) return null;
  return app;
}

const present = (caller, app) => (caller.kind === 'owner' ? ownerView(app) : fullView(app));

/** Create an application. It starts as SUBMITTED. */
loansRouter.post('/', (req, res) => {
  const caller = authorize(req, res, { owner: 'apex:bank:loans:own:create', staff: null });
  if (!caller) return;
  const { businessId, amount, termYears, purpose, description, consent, documents } = req.body ?? {};
  // The ownership check comes first, so an owner cannot tell which business ids exist.
  if (caller.kind === 'owner' && caller.businessId !== businessId) {
    return forbid(res, 'An application can only be made for your own business');
  }
  if (typeof businessId !== 'string' || !findBusiness(businessId)) {
    return res.status(400).json({ error: 'businessId must be the id of a known business' });
  }
  if (!positive(amount) || !positive(termYears)) {
    return res.status(400).json({ error: 'amount and termYears must be positive numbers' });
  }
  if (typeof purpose !== 'string' || !purpose || purpose.length > 300) {
    return res.status(400).json({ error: 'purpose is required (up to 300 characters)' });
  }
  if (description !== undefined && (typeof description !== 'string' || description.length > 2000)) {
    return res.status(400).json({ error: 'description must be text (up to 2000 characters)' });
  }
  if (consent?.accounting !== true || consent?.transactions !== true) {
    return res.status(400).json({ error: 'consent.accounting and consent.transactions must both be true' });
  }
  const papers = toDocuments(documents ?? []);
  if (papers.error) return res.status(400).json({ error: papers.error });

  const stamp = now();
  const app = {
    id: `app-${randomUUID().slice(0, 8)}`,
    ownerId: caller.kind === 'owner' ? caller.sub : null,
    businessId,
    amount,
    termYears,
    purpose,
    description: description ?? null,
    consent: { accounting: true, transactions: true, at: stamp },
    status: 'SUBMITTED',
    statusSince: stamp,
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
  res.status(201).json(present(caller, app));
});

/** List applications, newest change first, filtered by business or status. */
loansRouter.get('/', (req, res) => {
  const caller = authorize(req, res, { owner: 'apex:bank:loans:own:read', staff: 'apex:bank:loans:staff:read' });
  if (!caller) return;
  const { businessId, status } = req.query;
  const listable = caller.kind === 'owner' ? ['SUBMITTED', 'WAITING_FOR_OWNER', 'PAPERS_COMPLETE', 'IN_REVIEW', 'APPROVED', 'DECLINED', 'ACCEPTED'] : STATUSES;
  if (status !== undefined && !listable.includes(status)) {
    return res.status(400).json({ error: `status must be one of ${listable.join(', ')}` });
  }
  if (businessId !== undefined && typeof businessId !== 'string') {
    return res.status(400).json({ error: 'businessId must be text' });
  }
  const mine = [...state.applications.values()].filter((a) => caller.kind !== 'owner' || a.ownerId === caller.sub);
  const matching = mine
    .filter((a) => businessId === undefined || a.businessId === businessId)
    .filter((a) => status === undefined || (caller.kind === 'owner' ? ownerView(a).status : a.status) === status)
    .sort((a, b) => (a.updatedAt < b.updatedAt ? 1 : a.updatedAt > b.updatedAt ? -1 : 0));
  res.json(matching.map(caller.kind === 'owner' ? ownerSummary : staffSummary));
});

loansRouter.get('/:id', (req, res) => {
  const caller = authorize(req, res, { owner: 'apex:bank:loans:own:read', staff: 'apex:bank:loans:staff:read' });
  if (!caller) return;
  const app = visible(caller, req.params.id);
  if (!app) return res.status(404).json({ error: 'Application not found' });
  res.json(present(caller, app));
});

/** One stored paper, as the file itself. Always a download, never shown inline by the browser. */
loansRouter.get('/:id/documents/:docId', (req, res) => {
  const caller = authorize(req, res, { owner: 'apex:bank:loans:own:read', staff: 'apex:bank:loans:staff:read' });
  if (!caller) return;
  const app = visible(caller, req.params.id);
  const doc = app?.documents.find((d) => d.id === req.params.docId);
  if (!doc) return res.status(404).json({ error: 'Document not found' });
  res.set('Content-Type', doc.contentType);
  res.set('X-Content-Type-Options', 'nosniff');
  res.set('Content-Disposition', `attachment; filename="${doc.name.replace(/[^\w. -]/g, '_')}"`);
  res.send(Buffer.from(doc.content, 'base64'));
});

/** An owner adds the papers the agents asked for. The application goes back to SUBMITTED, which starts the Document agent again. */
loansRouter.post('/:id/papers', (req, res) => {
  const caller = authorize(req, res, { owner: 'apex:bank:loans:own:add-papers', staff: null });
  if (!caller || caller.kind !== 'owner') return caller ? forbid(res, 'Only the business owner can add papers') : undefined;
  const app = visible(caller, req.params.id);
  if (!app) return res.status(404).json({ error: 'Application not found' });
  if (app.status !== 'WAITING_FOR_OWNER') return res.status(409).json({ error: 'Papers can only be added while the application is waiting for them' });
  const list = req.body?.documents;
  if (!Array.isArray(list) || list.length === 0) return res.status(400).json({ error: 'documents must be a list with at least one paper' });
  const papers = toDocuments(list);
  if (papers.error) return res.status(400).json({ error: papers.error });
  app.documents.push(...papers.documents);
  setStatus(app, 'SUBMITTED');
  app.updatedAt = now();
  res.json(ownerView(app));
});

/** An owner accepts an approved offer. */
loansRouter.post('/:id/acceptance', (req, res) => {
  const caller = authorize(req, res, { owner: 'apex:bank:loans:own:accept', staff: null });
  if (!caller || caller.kind !== 'owner') return caller ? forbid(res, 'Only the business owner can accept an offer') : undefined;
  const app = visible(caller, req.params.id);
  if (!app) return res.status(404).json({ error: 'Application not found' });
  if (app.status !== 'APPROVED') return res.status(409).json({ error: 'Only an approved application can be accepted' });
  setStatus(app, 'ACCEPTED');
  app.updatedAt = now();
  res.json(ownerView(app));
});

/** What an officer may change, and from which status. Everything else is refused. */
function staffPatch(req, res, app, caller) {
  if (!caller.has('apex:bank:loans:staff:edit') || !caller.sub) return forbid(res, 'This token is not allowed to change applications');
  const body = req.body;
  const keys = Object.keys(body).sort().join(',');
  const stamp = now();
  const by = caller.sub;

  // Edit the recommendation: kept beside the agent's text, never over it.
  if (keys === 'recommendation') {
    const rec = body.recommendation;
    const edit = isObject(rec) && Object.keys(rec).join() === 'officerEdit' ? rec.officerEdit : null;
    if (!isObject(edit) || Object.keys(edit).length === 0 || Object.keys(edit).some((k) => !['summary', 'conditions'].includes(k))) {
      return forbid(res, 'An officer may only edit the summary and the conditions');
    }
    if (('summary' in edit && !text(edit.summary, 2000)) || ('conditions' in edit && (typeof edit.conditions !== 'string' || edit.conditions.length > 1000))) {
      return res.status(400).json({ error: 'summary must be text (up to 2000 characters) and conditions text (up to 1000)' });
    }
    if (app.status !== 'READY_FOR_DECISION' || !app.recommendation) {
      return res.status(409).json({ error: 'The recommendation can only be edited while the application is ready for decision' });
    }
    // A field left out keeps what the officer last wrote (while it still rests on the agent's current summary), else the agent's text.
    const last = app.recommendation.officerEdit?.basedOnSummary === app.recommendation.summary ? app.recommendation.officerEdit : null;
    app.recommendation = {
      ...app.recommendation,
      officerEdit: {
        summary: edit.summary ?? last?.summary ?? app.recommendation.summary,
        conditions: edit.conditions ?? last?.conditions ?? app.recommendation.conditions ?? '',
        at: stamp,
        by,
        basedOnSummary: app.recommendation.summary,
      },
    };
    app.updatedAt = stamp;
    return res.json(fullView(app));
  }

  // Send back to the Credit agent, with a note.
  if (keys === 'note,status' && body.status === 'ANALYSIS') {
    if (!text(body.note, 1000)) return res.status(400).json({ error: 'a send-back needs a note (up to 1000 characters)' });
    if (app.status !== 'READY_FOR_DECISION') return res.status(409).json({ error: 'Only an application that is ready for decision can be sent back' });
    app.note = body.note;
    setStatus(app, 'ANALYSIS');
    app.updatedAt = stamp;
    return res.json(fullView(app));
  }

  // Approve or decline: the officer's decision.
  if (['APPROVED', 'DECLINED'].includes(body.status) && Object.keys(body).every((k) => ['status', 'decision'].includes(k))) {
    if (!caller.has(DECIDE_SCOPE)) return forbid(res, `Approving or declining needs the ${DECIDE_SCOPE} scope`);
    if (app.ownerId && app.ownerId === caller.sub) return forbid(res, 'Nobody can decide on their own application');
    const input = 'decision' in body ? body.decision : {};
    if (!isObject(input)) return res.status(400).json({ error: 'decision must be an object' });
    if (body.status === 'APPROVED') {
      if (Object.keys(input).some((k) => !['conditions', 'note'].includes(k))) return res.status(400).json({ error: 'an approval takes only conditions and a note' });
      if (['conditions', 'note'].some((k) => k in input && (typeof input[k] !== 'string' || input[k].length > 1000))) {
        return res.status(400).json({ error: 'conditions and note must be text (up to 1000 characters)' });
      }
      if (app.status !== 'READY_FOR_DECISION') return res.status(409).json({ error: 'Only an application that is ready for decision can be approved' });
      const assessed = app.recommendation?.affordability;
      if (!Number.isFinite(assessed?.rate) || !Number.isFinite(assessed?.monthlyRepayment)) {
        return res.status(409).json({ error: 'There is no complete assessment to take the terms from' });
      }
      app.decision = {
        kind: 'APPROVED',
        decidedAt: stamp,
        decidedBy: by,
        terms: { amount: app.amount, termYears: app.termYears, rate: assessed.rate, monthlyRepayment: assessed.monthlyRepayment },
        ...Object.fromEntries(Object.entries(input).filter(([k, v]) => v !== '' && ['conditions', 'note'].includes(k))),
      };
    } else {
      if (Object.keys(input).some((k) => !['reasonsForOwner', 'note'].includes(k))) return res.status(400).json({ error: 'a decline takes only reasonsForOwner and a note' });
      if (!text(input.reasonsForOwner, 2000)) return res.status(400).json({ error: 'a decline needs reasonsForOwner (up to 2000 characters)' });
      if ('note' in input && (typeof input.note !== 'string' || input.note.length > 1000)) return res.status(400).json({ error: 'note must be text (up to 1000 characters)' });
      if (!['READY_FOR_DECISION', 'MANUAL_WORK'].includes(app.status)) return res.status(409).json({ error: 'Only an application that is ready for decision or with a person can be declined' });
      app.decision = { kind: 'DECLINED', decidedAt: stamp, decidedBy: by, reasonsForOwner: input.reasonsForOwner, ...('note' in input && input.note ? { note: input.note } : {}) };
    }
    setStatus(app, body.status);
    app.updatedAt = stamp;
    return res.json(fullView(app));
  }

  return forbid(res, 'An officer may only edit the recommendation, send an application back, approve it or decline it');
}

/** The original, unrestricted change for system callers: send only what changes.
 *
 *  - simple fields replace the old value
 *  - `checklist`, `figures`, `recommendation` and `decision` merge into the
 *    stored object, one level deep
 *  - `documents` are added to the existing ones, never replace them
 */
function systemPatch(req, res, app, caller) {
  const body = req.body;
  if (body.status === 'APPROVED' || body.status === 'DECLINED' || 'decision' in body) {
    if (!caller.has(DECIDE_SCOPE)) {
      return forbid(res, `Approving, declining or writing a decision needs the ${DECIDE_SCOPE} scope`);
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

  for (const key of SCALARS) {
    if (!(key in body)) continue;
    if (key === 'status') setStatus(app, body.status);
    else app[key] = body[key];
  }
  for (const key of OBJECTS) if (key in body) app[key] = { ...(app[key] ?? {}), ...body[key] };
  if ('decision' in body) {
    // Who decided and when is the backend's word, whatever the caller sent.
    app.decision = { ...app.decision, decidedAt: now(), decidedBy: caller.sub ?? 'system' };
  }
  app.documents.push(...papers.documents);
  app.updatedAt = now();
  res.json(fullView(app));
}

loansRouter.patch('/:id', (req, res) => {
  const caller = callerOf(req);
  if (!caller) return forbid(res, 'This token is not allowed to use loan applications');
  if (caller.kind === 'owner') return forbid(res, 'An owner changes an application only by adding papers or accepting an offer');
  const app = state.applications.get(req.params.id);
  if (!app) return res.status(404).json({ error: 'Application not found' });
  if (!isObject(req.body) || Object.keys(req.body).length === 0) {
    return res.status(400).json({ error: 'send a JSON object with the fields to change' });
  }
  return caller.kind === 'staff' ? staffPatch(req, res, app, caller) : systemPatch(req, res, app, caller);
});
