import type { OwnerStatus, OwnerSummary, StaffStatus, StaffSummary } from '../types';
import { chipOf } from './status';

/** A ready application that has waited this long gets a warning. A demo figure, not a bank policy. */
export const OVER_A_DAY_MS = 24 * 60 * 60 * 1000;

export type Tone = 'default' | 'info' | 'success' | 'warning' | 'error';

/** The owner's chip per status: short words, and a colour that says whether the owner has to act. */
export const OWNER_CHIP: Record<OwnerStatus, { label: string; tone: Tone }> = {
  SUBMITTED: { label: 'Submitted', tone: 'info' },
  WAITING_FOR_OWNER: { label: 'Papers needed', tone: 'warning' },
  PAPERS_COMPLETE: { label: 'Papers checked', tone: 'info' },
  IN_REVIEW: { label: 'Under review', tone: 'info' },
  APPROVED: { label: 'Offer ready', tone: 'success' },
  DECLINED: { label: 'Declined', tone: 'error' },
  ACCEPTED: { label: 'Offer accepted', tone: 'default' },
};

export const STAFF_TONE: Record<StaffStatus, Tone> = {
  SUBMITTED: 'default',
  WAITING_FOR_OWNER: 'default',
  PAPERS_COMPLETE: 'default',
  ANALYSIS: 'default',
  READY_FOR_DECISION: 'info',
  MANUAL_WORK: 'warning',
  APPROVED: 'success',
  DECLINED: 'error',
  ACCEPTED: 'success',
};

const REVIEWING: OwnerStatus[] = ['SUBMITTED', 'PAPERS_COMPLETE', 'IN_REVIEW'];

/** The owner's counts. "Open" is everything not yet closed: an offer waiting for an answer still counts. */
export function ownerCounts(list: readonly OwnerSummary[]) {
  return {
    open: list.filter((a) => a.status !== 'DECLINED' && a.status !== 'ACCEPTED').length,
    reviewing: list.filter((a) => REVIEWING.includes(a.status)).length,
    offers: list.filter((a) => a.status === 'APPROVED').length,
    needPapers: list.filter((a) => a.status === 'WAITING_FOR_OWNER').length,
  };
}

/** What needs the owner now: an offer to answer, then papers to fix. The list has no more than the status,
 * so nothing about the rate or which paper is shown here; the application's own page has it. */
export function attentionItems(list: readonly OwnerSummary[]): OwnerSummary[] {
  const rank = (s: OwnerStatus) => (s === 'APPROVED' ? 0 : 1);
  return list
    .filter((a) => a.status === 'APPROVED' || a.status === 'WAITING_FOR_OWNER')
    .sort((a, b) => rank(a.status) - rank(b.status) || Date.parse(a.statusSince) - Date.parse(b.statusSince));
}

/** The officer's tiles. "Waiting" is measured on the ones ready for a decision: those are the ones a person is holding up. */
export function officerTiles(rows: readonly StaffSummary[], now: number = Date.now()) {
  const ready = rows.filter((r) => chipOf(r.status) === 'READY');
  const age = (r: StaffSummary) => now - Date.parse(r.statusSince);
  const known = ready.filter((r) => Number.isFinite(age(r)));
  const oldest = known.reduce<StaffSummary | null>((best, r) => (best === null || age(r) > age(best) ? r : best), null);
  return {
    ready: ready.length,
    manual: rows.filter((r) => chipOf(r.status) === 'MANUAL').length,
    progress: rows.filter((r) => chipOf(r.status) === 'PROGRESS').length,
    overADay: known.filter((r) => age(r) > OVER_A_DAY_MS).length,
    oldest: oldest ? { id: oldest.id, ms: age(oldest) } : null,
  };
}

export const isOverADay = (statusSince: string, now: number = Date.now()) => now - Date.parse(statusSince) > OVER_A_DAY_MS;

/** "2 d 3 h", "5 h", "12 min": a wait for a tile, where "2 days" would hide the hours. */
export function longWait(ms: number): string {
  const minutes = Math.max(0, Math.floor(ms / 60000));
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} h`;
  const days = Math.floor(hours / 24);
  const rest = hours % 24;
  return rest ? `${days} d ${rest} h` : `${days} d`;
}
