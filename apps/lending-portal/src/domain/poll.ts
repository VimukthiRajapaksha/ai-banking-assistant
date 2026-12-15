import type { OwnerStatus } from '../types';
import { isFinalForOwner } from './status';

/** How long to wait before the next look at an application: quickly at first, then gently. */
export const pollDelay = (attempt: number) => (attempt < 12 ? 5_000 : 15_000);

/** Keep looking until the owner has an answer; there is nothing more to wait for after that. */
export const shouldPoll = (status: OwnerStatus) => !isFinalForOwner(status);

export const STALL_AFTER_MS = 5 * 60 * 1000;

/** An agent should clear SUBMITTED and PAPERS_COMPLETE within a minute or so. Longer, and one may have stopped
 * (nothing retries). IN_REVIEW is excluded: it lasts hours or days while a person decides. */
export function isTakingLonger(status: OwnerStatus, statusSince: string, now: number = Date.now()): boolean {
  if (status !== 'SUBMITTED' && status !== 'PAPERS_COMPLETE') return false;
  const since = Date.parse(statusSince);
  return Number.isFinite(since) && now - since > STALL_AFTER_MS;
}
