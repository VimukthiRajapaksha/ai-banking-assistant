import { describe, expect, it } from 'vitest';

import { areaOf, claimsOf } from './area';
import { approvePayload, declinePayload, editPayload, effectiveRecommendation, sendBackPayload } from './decision';
import { MAX_FILE_BYTES, MAX_TOTAL_BYTES, checkFiles, toUpload } from './files';
import { formatAmount, formatCover, formatMonthly, formatRate, formatYears, waiting } from './money';
import { isTakingLonger, pollDelay, shouldPoll } from './poll';
import { CHIPS, OWNER_COPY, chipOf, officerActions, ownerSteps, paperAction, paperLabel } from './status';
import type { OwnerStatus, Recommendation, StaffStatus } from '../types';

const jwt = (claims: object) => `h.${btoa(JSON.stringify(claims)).replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_')}.s`;

describe('which area', () => {
  it('chooses by scope, with owner scopes winning as in the backend', () => {
    expect(areaOf(['apex:bank:loans:own:read'])).toBe('owner');
    expect(areaOf(['apex:bank:loans:staff:read', 'apex:bank:loans:decide'])).toBe('officer');
    expect(areaOf(['apex:bank:loans:own:read', 'apex:bank:loans:staff:read'])).toBe('owner');
    expect(areaOf(['openid'])).toBe('none');
    expect(areaOf(['apex:bank:loans:decide'])).toBe('none');
    expect(areaOf(['apex:bank:loans:staff:edit'])).toBe('none');
  });
  it('reads scopes and claims from an access token, and nothing from a bad one', () => {
    const t = jwt({ scope: 'openid apex:bank:loans:own:read', sub: 'u1', business_id: 'biz-greenleaf', given_name: 'Alex' });
    expect(claimsOf(t)).toEqual({ scopes: ['openid', 'apex:bank:loans:own:read'], sub: 'u1', businessId: 'biz-greenleaf', name: 'Alex' });
    expect(claimsOf(jwt({ scp: ['a', 'b'], scope: 'c' })).scopes).toEqual(['c', 'a', 'b']);
    expect(claimsOf('not a token')).toEqual({ scopes: [] });
    expect(claimsOf('')).toEqual({ scopes: [] });
  });
});

describe('what the owner sees', () => {
  const all: OwnerStatus[] = ['SUBMITTED', 'WAITING_FOR_OWNER', 'PAPERS_COMPLETE', 'IN_REVIEW', 'APPROVED', 'DECLINED', 'ACCEPTED'];
  it('has wording and four steps for every status', () => {
    for (const s of all) {
      expect(OWNER_COPY[s].title.length).toBeGreaterThan(3);
      expect(ownerSteps(s)).toHaveLength(4);
      expect(ownerSteps(s).filter((x) => x.state === 'current').length).toBeLessThanOrEqual(1);
    }
  });
  it('moves the current step along and marks the earlier ones done', () => {
    expect(ownerSteps('SUBMITTED').map((s) => s.state)).toEqual(['current', 'todo', 'todo', 'todo']);
    expect(ownerSteps('IN_REVIEW').map((s) => s.state)).toEqual(['done', 'done', 'current', 'todo']);
    expect(ownerSteps('APPROVED').map((s) => s.state)).toEqual(['done', 'done', 'done', 'current']);
    expect(ownerSteps('ACCEPTED').map((s) => s.state)).toEqual(['done', 'done', 'done', 'done']);
  });
  it('never mentions screening, watch lists or the agents in the owner wording', () => {
    const text = JSON.stringify(OWNER_COPY).toLowerCase();
    for (const word of ['screen', 'watch', 'agent', 'manual', 'refer']) expect(text).not.toContain(word);
  });
  it('words what to do about each paper without using the agent\'s own notes', () => {
    expect(paperLabel('bank_statements')).toBe('Bank statements');
    expect(paperLabel('passport_copy')).toBe('Passport copy');
    expect(paperAction('MISSING')).toMatch(/upload/i);
    expect(paperAction('UNREADABLE')).toMatch(/clearer/i);
    expect(paperAction('PRESENT')).toBe('Received');
  });
});

describe('what the officer sees', () => {
  it('puts every status in one chip', () => {
    const map: Record<StaffStatus, string> = {
      SUBMITTED: 'PROGRESS', WAITING_FOR_OWNER: 'PROGRESS', PAPERS_COMPLETE: 'PROGRESS', ANALYSIS: 'PROGRESS',
      READY_FOR_DECISION: 'READY', MANUAL_WORK: 'MANUAL', APPROVED: 'DECIDED', DECLINED: 'DECIDED', ACCEPTED: 'DECIDED',
    };
    for (const [status, chip] of Object.entries(map)) expect(chipOf(status as StaffStatus)).toBe(chip);
    expect(CHIPS).toHaveLength(4);
  });
  it('offers the same actions as the backend allows, status by status', () => {
    const none = { edit: false, sendBack: false, approve: false, decline: false };
    for (const s of ['SUBMITTED', 'WAITING_FOR_OWNER', 'PAPERS_COMPLETE', 'ANALYSIS', 'APPROVED', 'DECLINED', 'ACCEPTED'] as StaffStatus[]) {
      expect(officerActions(s)).toEqual(none);
    }
    expect(officerActions('READY_FOR_DECISION')).toEqual({ edit: true, sendBack: true, approve: true, decline: true });
    expect(officerActions('MANUAL_WORK')).toEqual({ edit: false, sendBack: false, approve: false, decline: true });
  });
});

describe('polling', () => {
  it('goes quickly first, then gently, and stops at an answer', () => {
    expect(pollDelay(0)).toBe(5000);
    expect(pollDelay(11)).toBe(5000);
    expect(pollDelay(12)).toBe(15000);
    expect(shouldPoll('IN_REVIEW')).toBe(true);
    expect(shouldPoll('WAITING_FOR_OWNER')).toBe(true);
    for (const s of ['APPROVED', 'DECLINED', 'ACCEPTED'] as OwnerStatus[]) expect(shouldPoll(s)).toBe(false);
  });
  it('says "taking longer" only for the statuses an agent should clear quickly', () => {
    const now = Date.parse('2026-12-15T10:00:00Z');
    const old = '2026-12-15T09:50:00Z';
    const fresh = '2026-12-15T09:58:00Z';
    expect(isTakingLonger('SUBMITTED', old, now)).toBe(true);
    expect(isTakingLonger('PAPERS_COMPLETE', old, now)).toBe(true);
    expect(isTakingLonger('SUBMITTED', fresh, now)).toBe(false);
    for (const s of ['IN_REVIEW', 'WAITING_FOR_OWNER', 'APPROVED'] as OwnerStatus[]) expect(isTakingLonger(s, old, now)).toBe(false);
    expect(isTakingLonger('SUBMITTED', 'garbage', now)).toBe(false);
  });
});

describe('numbers', () => {
  it('shows a rate given as a fraction as a percentage', () => {
    expect(formatRate(0.085)).toBe('8.5%');
    expect(formatRate(0.1)).toBe('10%');
  });
  it('formats money, cover and time', () => {
    expect(formatAmount(250000)).toBe('$250,000');
    expect(formatMonthly(5129.13)).toBe('$5,129.13');
    expect(formatCover(1.18)).toBe('1.18×');
    expect(formatYears(1)).toBe('1 year');
    expect(formatYears(5)).toBe('5 years');
    const now = Date.parse('2026-12-15T10:00:00Z');
    expect(waiting('2026-12-15T09:48:00Z', now)).toBe('12 min');
    expect(waiting('2026-12-15T07:00:00Z', now)).toBe('3 h');
    expect(waiting('2026-12-10T10:00:00Z', now)).toBe('5 days');
    expect(waiting('nonsense', now)).toBe('');
  });
});

describe('files', () => {
  const pdf = (name = 'a.pdf', size = 1000) => ({ name, type: 'application/pdf', size });
  it('accepts PDFs within the size limits', () => {
    expect(checkFiles([pdf(), pdf('b.pdf')])).toBeNull();
    expect(checkFiles([{ name: 'scan.PDF', type: '', size: 10 }])).toBeNull();
  });
  it('refuses anything else, with a reason', () => {
    expect(checkFiles([{ name: 'a.png', type: 'image/png', size: 10 }])).toMatch(/not a PDF/);
    expect(checkFiles([{ name: 'a.html', type: 'text/html', size: 10 }])).toMatch(/not a PDF/);
    expect(checkFiles([pdf('e.pdf', 0)])).toMatch(/empty/);
    expect(checkFiles([pdf('big.pdf', MAX_FILE_BYTES + 1)])).toMatch(/larger than 5 MB/);
    expect(checkFiles([pdf('a.pdf', MAX_FILE_BYTES), pdf('b.pdf', MAX_FILE_BYTES), pdf('c.pdf', 1)])).toMatch(/Together/);
    expect(MAX_TOTAL_BYTES).toBeGreaterThan(MAX_FILE_BYTES);
  });
  it('turns a PDF into a base64 upload and refuses a file that only claims to be one', async () => {
    const ok = new window.File(['%PDF-1.4 hello'], 'a.pdf', { type: 'application/pdf' });
    const up = await toUpload(ok);
    expect(up).toEqual({ name: 'a.pdf', contentType: 'application/pdf', content: btoa('%PDF-1.4 hello') });
    const fake = new window.File(['<html>'], 'a.pdf', { type: 'application/pdf' });
    await expect(toUpload(fake)).rejects.toThrow(/does not look like a PDF/);
  });
});

describe('officer payloads', () => {
  it('leaves empty text out and sends no terms or stamps', () => {
    expect(approvePayload({ conditions: 'Monthly accounts.', note: '' })).toEqual({ status: 'APPROVED', decision: { conditions: 'Monthly accounts.' } });
    expect(approvePayload({})).toEqual({ status: 'APPROVED', decision: {} });
    expect(declinePayload({ reasonsForOwner: 'The repayment is too high.', note: ' ' })).toEqual({ status: 'DECLINED', decision: { reasonsForOwner: 'The repayment is too high.' } });
    expect(sendBackPayload('Check the fees.')).toEqual({ status: 'ANALYSIS', note: 'Check the fees.' });
    expect(editPayload({ summary: 's' })).toEqual({ recommendation: { officerEdit: { summary: 's' } } });
    const body = JSON.stringify([approvePayload({ conditions: 'c' }), declinePayload({ reasonsForOwner: 'r' })]);
    for (const forbidden of ['terms', 'decidedBy', 'decidedAt', 'kind']) expect(body).not.toContain(forbidden);
  });
  const rec = (over: Partial<Recommendation> = {}): Recommendation => ({ suggestion: 'APPROVE', summary: 'Agent summary', reasons: [], conditions: 'Agent conditions', ...over });
  it('shows the officer\'s edit only while it rests on the agent\'s current summary', () => {
    const edit = { summary: 'Mine', conditions: 'My conditions', at: 't', by: 'o', basedOnSummary: 'Agent summary' };
    expect(effectiveRecommendation(rec({ officerEdit: edit }))).toEqual({ summary: 'Mine', conditions: 'My conditions', edited: true, staleEdit: false });
    expect(effectiveRecommendation(rec({ summary: 'A new agent summary', officerEdit: edit }))).toEqual({ summary: 'A new agent summary', conditions: 'Agent conditions', edited: false, staleEdit: true });
    expect(effectiveRecommendation(rec())).toEqual({ summary: 'Agent summary', conditions: 'Agent conditions', edited: false, staleEdit: false });
  });
});
