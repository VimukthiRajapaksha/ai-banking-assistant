import type { OwnerStatus, StaffStatus } from '../types';

export type StepState = 'done' | 'current' | 'todo';
export interface Step { key: string; label: string; state: StepState }

const STEPS = [
  { key: 'submitted', label: 'Submitted' },
  { key: 'papers', label: 'Papers checked' },
  { key: 'review', label: 'Under review' },
  { key: 'decision', label: 'Decision' },
] as const;

/** Which step is current for each status an owner can see; earlier steps are done. */
const CURRENT: Record<OwnerStatus, number> = {
  SUBMITTED: 0,
  WAITING_FOR_OWNER: 1,
  PAPERS_COMPLETE: 2,
  IN_REVIEW: 2,
  APPROVED: 3,
  DECLINED: 3,
  ACCEPTED: 4, // past the last step: everything is done
};

export function ownerSteps(status: OwnerStatus): Step[] {
  const at = CURRENT[status];
  return STEPS.map((step, i) => ({ ...step, state: i < at ? 'done' : i === at ? 'current' : 'todo' }));
}

export const isFinalForOwner = (status: OwnerStatus) => status === 'APPROVED' || status === 'DECLINED' || status === 'ACCEPTED';

/** Plain words for the owner, per status. Nothing here reveals why an application is under review. */
export const OWNER_COPY: Record<OwnerStatus, { title: string; body: string }> = {
  SUBMITTED: { title: 'We have your application', body: "We're checking your papers. You don't need to do anything right now." },
  WAITING_FOR_OWNER: { title: 'Action needed', body: 'We need something more from you before we can go on.' },
  PAPERS_COMPLETE: { title: 'Your papers are checked', body: 'We are preparing your application for review.' },
  IN_REVIEW: { title: 'Under review', body: 'Your application is being reviewed. You will see the decision here.' },
  APPROVED: { title: 'Your offer is ready', body: 'We can offer you this loan. Check the terms and accept if they suit you.' },
  DECLINED: { title: "We can't offer this loan right now", body: 'A credit officer reviewed your application and decided not to offer it at this time.' },
  ACCEPTED: { title: 'Offer accepted', body: 'Thank you. We will be in touch about the next steps.' },
};

export const PAPER_LABEL: Record<string, string> = {
  annual_accounts: 'Annual accounts',
  tax_return: 'Tax return',
  bank_statements: 'Bank statements',
};
export const paperLabel = (paper: string) => PAPER_LABEL[paper] ?? paper.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());

/** What to tell the owner to do about one required paper. Fixed wording: the agents' own notes are never shown to owners. */
export function paperAction(state: 'PRESENT' | 'MISSING' | 'UNREADABLE'): string {
  return state === 'PRESENT' ? 'Received' : state === 'UNREADABLE' ? "We couldn't read this one. Please upload a clearer PDF." : 'Please upload this paper as a PDF.';
}

export type Chip = 'READY' | 'MANUAL' | 'PROGRESS' | 'DECIDED';
export const CHIP_LABEL: Record<Chip, string> = { READY: 'Ready for decision', MANUAL: 'Do by hand', PROGRESS: 'In progress', DECIDED: 'Decided' };
export const CHIPS: Chip[] = ['READY', 'MANUAL', 'PROGRESS', 'DECIDED'];

export function chipOf(status: StaffStatus): Chip {
  if (status === 'READY_FOR_DECISION') return 'READY';
  if (status === 'MANUAL_WORK') return 'MANUAL';
  if (status === 'APPROVED' || status === 'DECLINED' || status === 'ACCEPTED') return 'DECIDED';
  return 'PROGRESS';
}

export const STAFF_LABEL: Record<StaffStatus, string> = {
  SUBMITTED: 'Submitted',
  WAITING_FOR_OWNER: 'Waiting for owner',
  PAPERS_COMPLETE: 'Papers complete',
  ANALYSIS: 'Analysis',
  READY_FOR_DECISION: 'Ready for decision',
  APPROVED: 'Approved',
  DECLINED: 'Declined',
  ACCEPTED: 'Accepted',
  MANUAL_WORK: 'Manual work',
};

/** Which actions an officer is offered for a status (the backend enforces the same table). */
export function officerActions(status: StaffStatus): { edit: boolean; sendBack: boolean; approve: boolean; decline: boolean } {
  return {
    edit: status === 'READY_FOR_DECISION',
    sendBack: status === 'READY_FOR_DECISION',
    approve: status === 'READY_FOR_DECISION',
    decline: status === 'READY_FOR_DECISION' || status === 'MANUAL_WORK',
  };
}
