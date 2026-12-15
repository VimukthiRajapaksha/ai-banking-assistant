/**
 * How a loan application is shown to each kind of caller.
 *
 * Staff and system callers get the whole record. An owner gets a projection:
 * nothing the agents wrote (recommendation, figures, checklist, screening, their
 * notes), no internal ids, and the internal statuses folded into IN_REVIEW. IN_REVIEW
 * is not a trigger status for either agent, so an owner response can never start one
 * by accident; `id` and `status` stay because the gateway passes these responses on
 * to the agents.
 */
import { findBusiness } from './store.js';

export const REQUIRED_PAPERS = () =>
  (process.env.BANK_BACKEND_REQUIRED_PAPERS ?? 'annual_accounts,tax_return,bank_statements')
    .split(',')
    .map((p) => p.trim())
    .filter(Boolean);

const IN_REVIEW = new Set(['ANALYSIS', 'READY_FOR_DECISION', 'MANUAL_WORK']);
export const ownerStatus = (status) => (IN_REVIEW.has(status) ? 'IN_REVIEW' : status);

/** An application as staff and system callers see it: papers listed, never their content. */
export const fullView = (app) => ({
  ...app,
  documents: app.documents.map(({ id, name, contentType, size }) => ({ id, name, contentType, size })),
});

/** For each required paper: PRESENT, MISSING or UNREADABLE, from the checklist and the papers on file.
 * A paper counts as present only if the document the checklist names is among the application's papers
 * (the agent's own rule), and a paper never checked counts as missing. */
function toFix(app) {
  const onFile = new Set(app.documents.map((d) => d.id));
  return REQUIRED_PAPERS().map((paper) => {
    const entry = app.checklist?.[paper];
    if (!entry) return { paper, status: 'MISSING' };
    if (entry.status === 'PRESENT') return { paper, status: onFile.has(entry.documentId) ? 'PRESENT' : 'MISSING' };
    return { paper, status: entry.status === 'UNREADABLE' ? 'UNREADABLE' : 'MISSING' };
  });
}

/** An application as its owner sees it. */
export function ownerView(app) {
  const view = {
    id: app.id,
    businessId: app.businessId,
    amount: app.amount,
    termYears: app.termYears,
    purpose: app.purpose,
    description: app.description,
    status: ownerStatus(app.status),
    statusSince: app.statusSince,
    documents: app.documents.map(({ id, name, contentType, size }) => ({ id, name, contentType, size })),
    createdAt: app.createdAt,
    updatedAt: app.updatedAt,
  };
  if (app.status === 'WAITING_FOR_OWNER') view.toFix = toFix(app);
  if (['APPROVED', 'DECLINED', 'ACCEPTED'].includes(app.status) && app.decision) {
    const { kind, terms, conditions, note, reasonsForOwner } = app.decision;
    view.decision = Object.fromEntries(
      Object.entries({ kind, terms, conditions, note, reasonsForOwner }).filter(([, v]) => v !== undefined),
    );
  }
  return view;
}

export const ownerSummary = (app) => ({
  id: app.id,
  amount: app.amount,
  termYears: app.termYears,
  status: ownerStatus(app.status),
  statusSince: app.statusSince,
  updatedAt: app.updatedAt,
});

/** One line of the staff list. */
export const staffSummary = (app) => ({
  id: app.id,
  businessId: app.businessId,
  businessName: findBusiness(app.businessId)?.name ?? null,
  amount: app.amount,
  termYears: app.termYears,
  status: app.status,
  statusSince: app.statusSince,
  suggestion: app.recommendation?.suggestion ?? null,
  updatedAt: app.updatedAt,
});
