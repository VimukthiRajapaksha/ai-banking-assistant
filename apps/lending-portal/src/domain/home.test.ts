import { describe, expect, it } from 'vitest';

import { OWNER_CHIP, STAFF_TONE, attentionItems, isOverADay, longWait, officerTiles, ownerCounts } from './home';
import type { OwnerStatus, OwnerSummary, StaffStatus, StaffSummary } from '../types';

describe('landing page figures', () => {
  const NOW = Date.parse('2026-12-16T12:00:00Z');
  const ago = (ms: number) => new Date(NOW - ms).toISOString();
  const H = 3600_000;
  const own = (id: string, status: OwnerStatus, since = ago(H)): OwnerSummary => ({ id, amount: 1000, termYears: 2, status, statusSince: since, updatedAt: since });
  const staff = (id: string, status: StaffStatus, since = ago(H)): StaffSummary => ({ id, businessId: 'b', businessName: 'B', amount: 1000, termYears: 2, status, statusSince: since, suggestion: null, updatedAt: since });

  it('counts an owner\'s open applications, offers and papers', () => {
    const c = ownerCounts([own('1', 'APPROVED'), own('2', 'WAITING_FOR_OWNER'), own('3', 'IN_REVIEW'), own('4', 'SUBMITTED'), own('5', 'ACCEPTED'), own('6', 'DECLINED')]);
    expect(c).toEqual({ open: 4, reviewing: 2, offers: 1, needPapers: 1 });
  });

  it('puts the offer first and the oldest wait first within a kind', () => {
    const items = attentionItems([own('p-new', 'WAITING_FOR_OWNER', ago(H)), own('o', 'APPROVED', ago(5 * H)), own('p-old', 'WAITING_FOR_OWNER', ago(9 * H)), own('x', 'IN_REVIEW')]);
    expect(items.map((i) => i.id)).toEqual(['o', 'p-old', 'p-new']);
  });

  it('has a chip for every owner and staff status', () => {
    for (const s of ['SUBMITTED', 'WAITING_FOR_OWNER', 'PAPERS_COMPLETE', 'IN_REVIEW', 'APPROVED', 'DECLINED', 'ACCEPTED'] as OwnerStatus[]) expect(OWNER_CHIP[s].label).toBeTruthy();
    for (const s of ['SUBMITTED', 'WAITING_FOR_OWNER', 'PAPERS_COMPLETE', 'ANALYSIS', 'READY_FOR_DECISION', 'MANUAL_WORK', 'APPROVED', 'DECLINED', 'ACCEPTED'] as StaffStatus[]) expect(STAFF_TONE[s]).toBeTruthy();
  });

  it('measures the officer\'s tiles on the applications ready for a decision', () => {
    const t = officerTiles([staff('a', 'READY_FOR_DECISION', ago(51 * H)), staff('b', 'READY_FOR_DECISION', ago(30 * H)), staff('c', 'READY_FOR_DECISION', ago(2 * H)), staff('d', 'MANUAL_WORK'), staff('e', 'ANALYSIS'), staff('f', 'APPROVED', ago(900 * H))], NOW);
    expect(t).toMatchObject({ ready: 3, manual: 1, progress: 1, overADay: 2, oldest: { id: 'a', ms: 51 * H } });
  });

  it('has no oldest when nothing is ready, and ignores a date it cannot read', () => {
    expect(officerTiles([staff('d', 'MANUAL_WORK')], NOW).oldest).toBeNull();
    expect(officerTiles([staff('x', 'READY_FOR_DECISION', 'not a date')], NOW)).toMatchObject({ ready: 1, overADay: 0, oldest: null });
  });

  it('says how long, with the hours kept', () => {
    expect(longWait(30_000)).toBe('0 min');
    expect(longWait(12 * 60_000)).toBe('12 min');
    expect(longWait(5 * H)).toBe('5 h');
    expect(longWait(51 * H)).toBe('2 d 3 h');
    expect(longWait(48 * H)).toBe('2 d');
    expect(isOverADay(ago(25 * H), NOW)).toBe(true);
    expect(isOverADay(ago(23 * H), NOW)).toBe(false);
  });
});
