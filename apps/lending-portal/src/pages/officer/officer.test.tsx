import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/loanClient';
import { STAFF, fakeClient, fullApp, renderAt, sessionOf } from '../../test-utils';
import type { StaffSummary } from '../../types';
import { Queue } from './Queue';
import { Review } from './Review';

const session = sessionOf(STAFF);
const row = (over: Partial<StaffSummary> = {}): StaffSummary => ({
  id: 'app-1', businessId: 'biz-greenleaf', businessName: 'GreenLeaf Packaging Ltd', amount: 250000, termYears: 5,
  status: 'READY_FOR_DECISION', statusSince: new Date(Date.now() - 12 * 60_000).toISOString(), suggestion: 'APPROVE', updatedAt: '', ...over,
});

describe('Queue', () => {
  const rows = [
    row({ id: 'app-1' }),
    row({ id: 'app-2', businessName: 'Northside Print Co', suggestion: 'DECLINE', statusSince: new Date(Date.now() - 40 * 60_000).toISOString() }),
    row({ id: 'app-3', businessName: 'Harbour Foods', status: 'MANUAL_WORK', suggestion: null }),
    row({ id: 'app-4', status: 'ANALYSIS', suggestion: null }),
    row({ id: 'app-5', status: 'APPROVED' }),
  ];
  const queue = () => renderAt(<Queue />, { client: fakeClient({ listAll: vi.fn(async () => rows) }), session });

  it('counts each group, starts on Ready for decision, longest wait first', async () => {
    queue();
    expect(await screen.findByRole('button', { name: /Ready for decision \(2\)/ })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: /Do by hand \(1\)/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /In progress \(1\)/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Decided \(1\)/ })).toBeInTheDocument();
    const body = within(screen.getByRole('table', { name: 'Applications' })).getAllByRole('row').slice(1);
    expect(body.map((r) => within(r).getAllByRole('cell')[0].textContent)).toEqual(['app-2', 'app-1']);
    expect(screen.getByText('Decline')).toBeInTheDocument();
  });
  it('filters by group and says what the agent did on a stopped one', async () => {
    const user = userEvent.setup();
    queue();
    await user.click(await screen.findByRole('button', { name: /Do by hand/ }));
    expect(screen.getByText('Harbour Foods')).toBeInTheDocument();
    expect(screen.getByText('Stopped · do by hand')).toBeInTheDocument();
    expect(screen.queryByText('Northside Print Co')).toBeNull();
    await user.click(screen.getByRole('button', { name: /All \(5\)/ }));
    expect(within(screen.getByRole('table', { name: 'Applications' })).getAllByRole('row')).toHaveLength(6);
  });
  it('shows a business name as text only', async () => {
    renderAt(<Queue />, { client: fakeClient({ listAll: vi.fn(async () => [row({ businessName: '<img src=x onerror=alert(1)>' })]) }), session });
    expect(await screen.findByText('<img src=x onerror=alert(1)>')).toBeInTheDocument();
    expect(document.querySelector('img')).toBeNull();
  });
  it('says plainly when it cannot load, and offers to try again', async () => {
    renderAt(<Queue />, { client: fakeClient({ listAll: vi.fn(async () => { throw new ApiError(500, 'Something went wrong on our side. Please try again.'); }) }), session });
    expect(await screen.findByText(/Something went wrong/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
  });
});

const review = (app = fullApp(), extra: Record<string, unknown> = {}) =>
  renderAt(<Review />, {
    path: '/review/app-1a2b3c4d', route: '/review/:id', session,
    client: fakeClient({ getFull: vi.fn(async () => app), business: vi.fn(async () => ({ id: 'biz-greenleaf', name: 'GreenLeaf Packaging Ltd', customerSince: '2019-03-14', watchListMatch: false })), ...extra }),
  });

describe('Review', () => {
  it('shows what the agents prepared: suggestion, reasons with evidence, the calculator numbers and the papers', async () => {
    review();
    expect(await screen.findByRole('heading', { name: 'GreenLeaf Packaging Ltd' })).toBeInTheDocument();
    expect(screen.getByText('Credit agent suggests: Approve')).toBeInTheDocument();
    expect(screen.getByText('The business can carry the repayment.')).toBeInTheDocument();
    expect(screen.getByText('assessment: cashCover 1.18')).toBeInTheDocument();
    const calc = screen.getByRole('table', { name: 'Credit calculator' });
    expect(within(calc).getByText('$5,129.13')).toBeInTheDocument();
    expect(within(calc).getByText('8.5% a year')).toBeInTheDocument();
    expect(within(calc).getByText(/1\.18× · tight/)).toBeInTheDocument();
    expect(within(calc).getByText('Screened: no match')).toBeInTheDocument();
    expect(screen.getAllByText(/not from the AI/).length).toBeGreaterThan(0);
    expect(screen.getByText('Looks complete')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Download accounts.pdf' })).toBeInTheDocument();
  });
  it('offers actions only where the backend allows them', async () => {
    const buttons = () => ['Approve', 'Decline', 'Send back to the agent with a note', 'Edit'].map((n) => screen.queryByRole('button', { name: n }) !== null);
    const { unmount } = review(fullApp({ status: 'READY_FOR_DECISION' }));
    await screen.findByRole('heading', { name: 'GreenLeaf Packaging Ltd' });
    expect(buttons()).toEqual([true, true, true, true]);
    unmount();
    const manual = review(fullApp({ status: 'MANUAL_WORK', recommendation: null, note: 'Referred to a person: the business matched the bank\'s screening.' }));
    await screen.findByText(/Referred to a person/);
    expect(buttons()).toEqual([false, true, false, false]);
    manual.unmount();
    for (const status of ['ANALYSIS', 'SUBMITTED', 'APPROVED'] as const) {
      const r = review(fullApp({ status }));
      await screen.findByRole('heading', { name: 'GreenLeaf Packaging Ltd' });
      expect(buttons()).toEqual([false, false, false, false]);
      r.unmount();
    }
  });
  it('approves with only conditions and a note: the backend builds the terms and stamps who decided', async () => {
    const user = userEvent.setup();
    const patch = vi.fn(async () => fullApp({ status: 'APPROVED' }));
    review(fullApp(), { patch });
    await user.click(await screen.findByRole('button', { name: 'Approve' }));
    const dialog = await screen.findByRole('dialog', { name: 'Approve this loan?' });
    expect(within(dialog).getByText('$5,129.13')).toBeInTheDocument();
    expect(within(dialog).getByLabelText(/Conditions/)).toHaveValue('Review in a year.');
    await user.type(within(dialog).getByLabelText(/note for the owner/i), 'Welcome aboard.');
    await user.click(within(dialog).getByRole('button', { name: 'Approve' }));
    await waitFor(() => expect(patch).toHaveBeenCalledTimes(1));
    expect(patch).toHaveBeenCalledWith('app-1a2b3c4d', { status: 'APPROVED', decision: { conditions: 'Review in a year.', note: 'Welcome aboard.' } });
  });
  it('declines only with reasons for the owner', async () => {
    const user = userEvent.setup();
    const patch = vi.fn(async () => fullApp({ status: 'DECLINED' }));
    review(fullApp(), { patch });
    await user.click(await screen.findByRole('button', { name: 'Decline' }));
    const dialog = await screen.findByRole('dialog', { name: 'Decline this loan?' });
    const confirm = within(dialog).getByRole('button', { name: 'Decline' });
    expect(confirm).toBeDisabled();
    await user.type(within(dialog).getByLabelText(/Reasons the owner will see/), 'The repayment is too high.');
    await user.click(confirm);
    await waitFor(() => expect(patch).toHaveBeenCalledWith('app-1a2b3c4d', { status: 'DECLINED', decision: { reasonsForOwner: 'The repayment is too high.' } }));
  });
  it('sends back only with a note', async () => {
    const user = userEvent.setup();
    const patch = vi.fn(async () => fullApp({ status: 'ANALYSIS' }));
    review(fullApp(), { patch });
    await user.click(await screen.findByRole('button', { name: 'Send back to the agent with a note' }));
    const dialog = await screen.findByRole('dialog', { name: 'Send back to the agent' });
    expect(within(dialog).getByRole('button', { name: 'Send back' })).toBeDisabled();
    await user.type(within(dialog).getByLabelText(/Note for the Credit agent/), 'Look at the fees again.');
    await user.click(within(dialog).getByRole('button', { name: 'Send back' }));
    await waitFor(() => expect(patch).toHaveBeenCalledWith('app-1a2b3c4d', { status: 'ANALYSIS', note: 'Look at the fees again.' }));
  });
  it('shows a refusal from the API inside the dialog and keeps it open', async () => {
    const user = userEvent.setup();
    const patch = vi.fn(async () => { throw new ApiError(409, 'Only an application that is ready for decision can be approved'); });
    review(fullApp(), { patch });
    await user.click(await screen.findByRole('button', { name: 'Approve' }));
    const dialog = await screen.findByRole('dialog');
    await user.click(within(dialog).getByRole('button', { name: 'Approve' }));
    expect(await within(dialog).findByRole('alert')).toHaveTextContent(/ready for decision/);
    expect(screen.getByRole('dialog')).toBeInTheDocument();
  });
  it('saves an edit beside the agent\'s text, and shows it as the officer\'s', async () => {
    const user = userEvent.setup();
    const patch = vi.fn(async () => fullApp());
    review(fullApp(), { patch });
    await user.click(await screen.findByRole('button', { name: 'Edit' }));
    const summary = screen.getByLabelText('Summary');
    await user.clear(summary);
    await user.type(summary, 'My wording.');
    await user.click(screen.getByRole('button', { name: 'Save my edit' }));
    await waitFor(() => expect(patch).toHaveBeenCalledWith('app-1a2b3c4d', { recommendation: { officerEdit: { summary: 'My wording.', conditions: 'Review in a year.' } } }));
  });
  it('shows an edit only while it rests on the agent\'s current summary', async () => {
    const rec = fullApp().recommendation!;
    const edit = { summary: 'Officer wording', conditions: 'Officer conditions', at: 't', by: 'o', basedOnSummary: rec.summary };
    const { unmount } = review(fullApp({ recommendation: { ...rec, officerEdit: edit } }));
    expect(await screen.findByText('Officer wording')).toBeInTheDocument();
    expect(screen.getByText('Edited by you')).toBeInTheDocument();
    unmount();
    review(fullApp({ recommendation: { ...rec, summary: 'A new agent summary', officerEdit: edit } }));
    expect(await screen.findByText('A new agent summary')).toBeInTheDocument();
    expect(screen.queryByText('Officer wording')).toBeNull();
    expect(screen.getByText(/earlier edit is not shown/)).toBeInTheDocument();
  });
  it('shows what the agents and the papers say as text, never as markup or a link', async () => {
    const rec = fullApp().recommendation!;
    review(fullApp({
      note: '<b>bold</b>',
      recommendation: { ...rec, summary: '<script>alert(1)</script> [x](javascript:alert(2))', reasons: [{ point: '<img src=x onerror=alert(3)>', evidence: 'https://evil.example **x**' }] },
      checklist: { tax_return: { status: 'UNREADABLE', documentId: 'd', note: '<svg onload=alert(4)>' } },
    }));
    await screen.findByText(/script>alert\(1\)/);
    expect(document.querySelector('script, img, b, [onload], [onerror]')).toBeNull();
    expect(document.querySelectorAll('a[href*="evil"], a[href^="javascript"]')).toHaveLength(0);
  });
  it('shows the reason codes, and warns when a sent-back application has not been picked up', async () => {
    const rec = fullApp().recommendation!;
    const long = new Date(Date.now() - 10 * 60_000).toISOString();
    review(fullApp({ status: 'ANALYSIS', statusSince: long, recommendation: { ...rec, affordability: { ...rec.affordability!, reasonCodes: ['CASH_COVER_BELOW_1_1'] } } }));
    expect(await screen.findByText(/has not finished this yet/)).toBeInTheDocument();
    expect(screen.getByText('CASH_COVER_BELOW_1_1')).toBeInTheDocument();
    expect(screen.getByText(/Analysis for 10 min/)).toBeInTheDocument();
  });
  it('shows the screening result even when there are no calculator numbers', async () => {
    const rec = fullApp().recommendation!;
    review(fullApp({ recommendation: { ...rec, affordability: undefined } }));
    expect(await screen.findByText(/screened, no match/)).toBeInTheDocument();
  });
  it('says plainly when it cannot load', async () => {
    renderAt(<Review />, { path: '/review/x', route: '/review/:id', session, client: fakeClient({ getFull: vi.fn(async () => { throw new ApiError(404, 'We could not find that.'); }) }) });
    expect(await screen.findByText('We could not find that.')).toBeInTheDocument();
  });
});

describe('The officer\'s landing page', () => {
  const hours = (h: number) => new Date(Date.now() - h * 3600_000).toISOString();

  it('shows tiles, a warning on a wait over a day, and no AI note under the table', async () => {
    const rows = [row({ id: 'app-old', statusSince: hours(51) }), row({ id: 'app-new', statusSince: hours(1) }), row({ id: 'app-h', status: 'MANUAL_WORK', suggestion: null })];
    renderAt(<Queue />, { client: fakeClient({ listAll: vi.fn(async () => rows) }), session });
    expect(await screen.findByRole('heading', { name: 'Welcome back, Alex' })).toBeInTheDocument();
    const tile = (label: string) => screen.getAllByText(label).find((e) => e.tagName === 'SPAN')!.parentElement!;
    expect(tile('Ready for decision')).toHaveTextContent('2');
    expect(tile('Ready for decision')).toHaveTextContent('1 waiting over a day');
    expect(tile('Do by hand')).toHaveTextContent('1');
    expect(tile('Oldest waiting')).toHaveTextContent('2 d 3 h');
    expect(tile('Oldest waiting')).toHaveTextContent('app-old');
    expect(screen.queryByText(/Every number comes from the bank's calculator/)).toBeNull();
    expect(screen.queryByText('Decided', { selector: 'span' })).toBeNull(); // no decided tile
  });

  it('shows a dash for the oldest wait when nothing is ready', async () => {
    renderAt(<Queue />, { client: fakeClient({ listAll: vi.fn(async () => [row({ id: 'app-h', status: 'MANUAL_WORK', suggestion: null })]) }), session });
    await screen.findByRole('heading', { name: 'Welcome back, Alex' });
    const tile = screen.getAllByText('Oldest waiting').find((e) => e.tagName === 'SPAN')!.parentElement!;
    expect(tile).toHaveTextContent('—');
  });

  it('pages the queue, and starts again from the first page when the filter changes', async () => {
    const user = userEvent.setup();
    const rows = Array.from({ length: 12 }, (_, i) => row({ id: `app-${String(i).padStart(2, '0')}`, statusSince: hours(30 - i) }));
    renderAt(<Queue />, { client: fakeClient({ listAll: vi.fn(async () => rows) }), session });
    await screen.findByRole('link', { name: 'Open app-00' });
    expect(screen.queryByRole('link', { name: 'Open app-11' })).toBeNull();
    await user.click(screen.getByRole('button', { name: /next page/i }));
    expect(await screen.findByRole('link', { name: 'Open app-11' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /All \(12\)/ }));
    expect(await screen.findByRole('link', { name: 'Open app-00' })).toBeInTheDocument();
  });
});
