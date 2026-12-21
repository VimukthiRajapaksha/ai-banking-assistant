import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/loanClient';
import { fakeClient, ownerApp, pdfFile, renderAt, sessionOf, OWN } from '../../test-utils';
import { Apply } from './Apply';
import { MyApplications } from './MyApplications';
import { OwnerApplicationPage } from './OwnerApplicationPage';

afterEach(() => vi.useRealTimers());

async function fillApply(user: ReturnType<typeof userEvent.setup>, opts: { files?: File[]; consent?: boolean } = {}) {
  await user.type(screen.getByLabelText(/Amount/), '250000');
  await user.type(screen.getByLabelText(/What is the loan for/), 'Equipment');
  const input = document.querySelector('input[type=file]') as HTMLInputElement;
  await user.upload(input, opts.files ?? [pdfFile('accounts.pdf'), pdfFile('tax.pdf')]);
  if (opts.consent !== false) {
    await user.click(screen.getByLabelText(/accounting records/));
    await user.click(screen.getByLabelText(/transactions on my Apex/));
  }
}

describe('Apply', () => {
  it('keeps Submit off until the form is complete, and says what is missing', async () => {
    const user = userEvent.setup();
    renderAt(<Apply />, { client: fakeClient() });
    const submit = screen.getByRole('button', { name: 'Submit application' });
    expect(submit).toBeDisabled();
    expect(screen.getByText(/Before you submit/)).toHaveTextContent(/amount/i);
    await fillApply(user, { consent: false });
    expect(submit).toBeDisabled();
    expect(screen.getByText(/Before you submit/)).toHaveTextContent(/agree to both/i);
    await user.click(screen.getByLabelText(/accounting records/));
    await user.click(screen.getByLabelText(/transactions on my Apex/));
    expect(submit).toBeEnabled();
  });
  it('sends the whole application once, with the business from the token, and goes to its page', async () => {
    const user = userEvent.setup();
    const create = vi.fn(async () => ownerApp({ id: 'app-9' }));
    renderAt(<Apply />, { client: fakeClient({ create }), session: sessionOf(OWN, { businessId: 'biz-northside' }) });
    await fillApply(user);
    await user.click(screen.getByRole('button', { name: 'Submit application' }));
    await waitFor(() => expect(create).toHaveBeenCalledTimes(1));
    const arg = (create.mock.calls[0] as unknown as [Record<string, unknown>])[0];
    expect(arg).toMatchObject({ businessId: 'biz-northside', amount: 250000, termYears: 5, purpose: 'Equipment' });
    expect((arg.documents as { contentType: string }[]).map((d) => d.contentType)).toEqual(['application/pdf', 'application/pdf']);
    expect(await screen.findByText('elsewhere')).toBeInTheDocument();
  });
  it('is disabled while sending, so it cannot be submitted twice', async () => {
    const user = userEvent.setup({ pointerEventsCheck: 0 });
    let release!: (a: ReturnType<typeof ownerApp>) => void;
    const create = vi.fn(() => new Promise<ReturnType<typeof ownerApp>>((r) => { release = r; }));
    renderAt(<Apply />, { client: fakeClient({ create }) });
    await fillApply(user);
    await user.click(screen.getByRole('button', { name: 'Submit application' }));
    expect(await screen.findByRole('button', { name: 'Sending…' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Sending…' }));
    expect(create).toHaveBeenCalledTimes(1);
    await act(async () => release(ownerApp()));
  });
  it('after a timeout looks for the application, and goes to it if it was saved after all', async () => {
    const user = userEvent.setup();
    const create = vi.fn(async () => { throw new ApiError(504, 'Something went wrong on our side. Please try again.'); });
    const listOwn = vi.fn(async () => [{ id: 'app-77', amount: 250000, termYears: 5, status: 'SUBMITTED' as const, statusSince: new Date(Date.now() + 1000).toISOString(), updatedAt: '' }]);
    renderAt(<Apply />, { client: fakeClient({ create, listOwn }) });
    await fillApply(user);
    await user.click(screen.getByRole('button', { name: 'Submit application' }));
    expect(await screen.findByText('elsewhere')).toBeInTheDocument();
    expect(create).toHaveBeenCalledTimes(1);
    expect(listOwn).toHaveBeenCalled();
  });
  it('after a timeout with nothing saved does not retry, and says it may still arrive', async () => {
    const user = userEvent.setup();
    const create = vi.fn(async () => { throw new ApiError(504, 'Something went wrong on our side. Please try again.'); });
    renderAt(<Apply />, { client: fakeClient({ create, listOwn: vi.fn(async () => []) }) });
    await fillApply(user);
    await user.click(screen.getByRole('button', { name: 'Submit application' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/may still arrive/);
    expect(create).toHaveBeenCalledTimes(1);
  });
  it('refuses a file that is not a PDF, with a reason, and sends nothing', async () => {
    const user = userEvent.setup({ applyAccept: false });
    renderAt(<Apply />, { client: fakeClient() });
    const input = document.querySelector('input[type=file]') as HTMLInputElement;
    await user.upload(input, new File(['x'], 'photo.png', { type: 'image/png' }));
    expect((await screen.findAllByText(/not a PDF/)).length).toBeGreaterThan(0);
    expect(screen.getByRole('button', { name: 'Submit application' })).toBeDisabled();
  });
  it('says so when the sign-in is not linked to a business', () => {
    renderAt(<Apply />, { client: fakeClient(), session: sessionOf(OWN, { businessId: undefined }) });
    expect(screen.getByText(/not linked to a business/)).toBeInTheDocument();
  });
});

describe('My applications', () => {
  it('lists the owner\'s applications in plain words, or says there are none', async () => {
    const { unmount } = renderAt(<MyApplications />, { client: fakeClient({ listOwn: vi.fn(async () => []) }) });
    expect(await screen.findByText(/no applications yet/i)).toBeInTheDocument();
    unmount();
    const rows = [{ id: 'app-1', amount: 250000, termYears: 5, status: 'IN_REVIEW' as const, statusSince: new Date().toISOString(), updatedAt: '' }];
    renderAt(<MyApplications />, { client: fakeClient({ listOwn: vi.fn(async () => rows) }) });
    expect(await screen.findByRole('link', { name: 'app-1' })).toBeInTheDocument();
    expect(screen.getByText('Under review')).toBeInTheDocument();
    expect(screen.getByText('$250,000')).toBeInTheDocument();
  });
});

const page = (app: ReturnType<typeof ownerApp>, extra: Record<string, unknown> = {}) =>
  renderAt(<OwnerApplicationPage />, { path: '/applications/app-1a2b3c4d', route: '/applications/:id', client: fakeClient({ getOwn: vi.fn(async () => app), ...extra }) });

describe('an owner\'s application', () => {
  it('shows each status in plain words with the steps', async () => {
    page(ownerApp({ status: 'IN_REVIEW' }));
    expect(await screen.findByRole('heading', { name: 'Under review' })).toBeInTheDocument();
    const steps = screen.getByRole('list', { name: 'Progress' });
    expect(within(steps).getAllByRole('listitem')).toHaveLength(4);
    expect(steps.querySelector('[aria-current="step"]')).toHaveTextContent('Under review');
    expect(document.body.textContent?.toLowerCase()).not.toMatch(/watch list|screening|manual/);
  });
  it('says "taking longer" only for an agent status that has lasted too long', async () => {
    const old = new Date(Date.now() - 10 * 60_000).toISOString();
    const { unmount } = page(ownerApp({ status: 'SUBMITTED', statusSince: old }));
    expect(await screen.findByText(/taking longer than usual/)).toBeInTheDocument();
    unmount();
    page(ownerApp({ status: 'IN_REVIEW', statusSince: old }));
    await screen.findByRole('heading', { name: 'Under review' });
    expect(screen.queryByText(/taking longer/)).toBeNull();
  });
  it('keeps looking until there is an answer, then stops', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const statuses = ['SUBMITTED', 'IN_REVIEW', 'APPROVED'] as const;
    let n = 0;
    const getOwn = vi.fn(async () => ownerApp({ status: statuses[Math.min(n++, 2)], decision: { kind: 'APPROVED', terms: { amount: 250000, termYears: 5, rate: 0.085, monthlyRepayment: 5129.13 } } }));
    renderAt(<OwnerApplicationPage />, { path: '/applications/app-1a2b3c4d', route: '/applications/:id', client: fakeClient({ getOwn }) });
    await screen.findByRole('heading', { name: 'We have your application' });
    await act(async () => { await vi.advanceTimersByTimeAsync(5_000); });
    await screen.findByRole('heading', { name: 'Under review' });
    await act(async () => { await vi.advanceTimersByTimeAsync(5_000); });
    await screen.findByRole('heading', { name: 'Your offer is ready' });
    const calls = getOwn.mock.calls.length;
    await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });
    expect(getOwn.mock.calls.length).toBe(calls);
  });
  it('lists what to fix in fixed wording and sends new papers', async () => {
    const user = userEvent.setup();
    const addPapers = vi.fn(async () => ownerApp({ status: 'SUBMITTED' }));
    page(
      ownerApp({ status: 'WAITING_FOR_OWNER', toFix: [{ paper: 'annual_accounts', status: 'PRESENT' }, { paper: 'tax_return', status: 'UNREADABLE' }, { paper: 'bank_statements', status: 'MISSING' }] }),
      { addPapers },
    );
    expect(await screen.findByRole('heading', { name: 'Action needed' })).toBeInTheDocument();
    expect(screen.getByText('Tax return')).toBeInTheDocument();
    expect(screen.getByText(/clearer PDF/)).toBeInTheDocument();
    expect(screen.getByText('Could not read')).toBeInTheDocument();
    const input = document.querySelector('input[type=file]') as HTMLInputElement;
    await user.upload(input, pdfFile('tax.pdf'));
    await user.click(screen.getByRole('button', { name: 'Send these papers' }));
    await waitFor(() => expect(addPapers).toHaveBeenCalledTimes(1));
    const [id, docs] = addPapers.mock.calls[0] as unknown as [string, { name: string }[]];
    expect(id).toBe('app-1a2b3c4d');
    expect(docs[0].name).toBe('tax.pdf');
  });
  it('shows the offer\'s terms and accepts only after a confirmation', async () => {
    const user = userEvent.setup();
    const accept = vi.fn(async () => ownerApp({ status: 'ACCEPTED' }));
    page(ownerApp({ status: 'APPROVED', decision: { kind: 'APPROVED', terms: { amount: 250000, termYears: 7, rate: 0.085, monthlyRepayment: 3959.03 }, conditions: 'Send monthly accounts.' } }), { accept });
    expect(await screen.findByText('$3,959.03')).toBeInTheDocument();
    expect(screen.getByText('8.5% a year')).toBeInTheDocument();
    expect(screen.getByText('Send monthly accounts.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Accept this offer' }));
    expect(accept).not.toHaveBeenCalled();
    await user.click(await screen.findByRole('button', { name: 'Yes, accept' }));
    await waitFor(() => expect(accept).toHaveBeenCalledWith('app-1a2b3c4d'));
  });
  it('shows the reasons for a decline, and the confirmation after acceptance', async () => {
    const { unmount } = page(ownerApp({ status: 'DECLINED', decision: { kind: 'DECLINED', reasonsForOwner: 'The monthly repayment is more than the cash the business has left.' } }));
    expect(await screen.findByText(/more than the cash the business has left/)).toBeInTheDocument();
    unmount();
    page(ownerApp({ status: 'ACCEPTED' }));
    expect(await screen.findByRole('heading', { name: 'Offer accepted' })).toBeInTheDocument();
  });
  it('shows text from the application as text, never as markup or a link', async () => {
    page(ownerApp({
      status: 'DECLINED', purpose: '<img src=x onerror=alert(1)>', description: '[click](javascript:alert(1)) <script>alert(2)</script>',
      decision: { kind: 'DECLINED', reasonsForOwner: '**bold** <b>x</b> https://evil.example' },
      documents: [{ id: 'd', name: '<svg onload=alert(3)>.pdf', contentType: 'application/pdf', size: 10 }],
    }));
    await screen.findByText(/img src=x/);
    expect(document.querySelector('script, img, b, [onload], [onerror]')).toBeNull();
    expect(document.querySelectorAll('a[href^="javascript"], a[href*="evil"]')).toHaveLength(0);
    expect(screen.getByText(/\*\*bold\*\*/)).toBeInTheDocument();
  });
  it('offers to sign in again when the session has ended, instead of a dead end', async () => {
    const session = sessionOf(OWN);
    renderAt(<OwnerApplicationPage />, { path: '/applications/x', route: '/applications/:id', session, client: fakeClient({ getOwn: vi.fn(async () => { throw new ApiError(401, 'Your session has ended. Please sign in again.'); }) }) });
    const button = await screen.findByRole('button', { name: 'Sign in again' });
    button.click();
    expect(session.signOut).toHaveBeenCalled();
  });
  it('says plainly when the application cannot be loaded', async () => {
    renderAt(<OwnerApplicationPage />, { path: '/applications/x', route: '/applications/:id', client: fakeClient({ getOwn: vi.fn(async () => { throw new ApiError(404, 'We could not find that.'); }) }) });
    expect(await screen.findByText('We could not find that.')).toBeInTheDocument();
  });
});

describe('The owner\'s landing page', () => {
  const ago = (h: number) => new Date(Date.now() - h * 3600_000).toISOString();
  const summary = (id: string, status: 'APPROVED' | 'WAITING_FOR_OWNER' | 'IN_REVIEW' | 'ACCEPTED' | 'DECLINED', h = 1) =>
    ({ id, amount: 60000, termYears: 2, status, statusSince: ago(h), updatedAt: '' });

  it('greets by name, counts what is open, and puts what needs the owner first', async () => {
    const rows = [summary('app-offer', 'APPROVED', 24), summary('app-fix', 'WAITING_FOR_OWNER', 2), summary('app-wait', 'IN_REVIEW'), summary('app-done', 'ACCEPTED'), summary('app-no', 'DECLINED')];
    renderAt(<MyApplications />, { client: fakeClient({ listOwn: vi.fn(async () => rows) }) });
    expect(await screen.findByRole('heading', { name: 'Welcome back, Alex' })).toBeInTheDocument();
    const attention = screen.getByRole('region', { name: 'Needs your attention' });
    const lines = within(attention).getAllByRole('link');
    expect(lines.map((l) => l.getAttribute('aria-label'))).toEqual(['View offer for app-offer', 'Upload papers for app-fix']);
    expect(within(attention).getByText(/Your offer is ready: \$60,000 over 2 years/)).toBeInTheDocument();
    expect(screen.getByText('Open applications').nextElementSibling).toHaveTextContent('3');
    expect(screen.getByText('Before you apply')).toBeInTheDocument();
  });

  it('shows no attention panel when nothing needs the owner, and no AI note under the table', async () => {
    renderAt(<MyApplications />, { client: fakeClient({ listOwn: vi.fn(async () => [summary('app-wait', 'IN_REVIEW')]) }) });
    expect(await screen.findByRole('link', { name: 'app-wait' })).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'Needs your attention' })).toBeNull();
    expect(screen.queryByText(/A person makes every decision/)).toBeNull();
  });

  it('pages a long list', async () => {
    const user = userEvent.setup();
    const rows = Array.from({ length: 12 }, (_, i) => summary(`app-${String(i).padStart(2, '0')}`, 'IN_REVIEW'));
    renderAt(<MyApplications />, { client: fakeClient({ listOwn: vi.fn(async () => rows) }) });
    expect(await screen.findByRole('link', { name: 'app-00' })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'app-11' })).toBeNull();
    await user.click(screen.getByRole('button', { name: /next page/i }));
    expect(await screen.findByRole('link', { name: 'app-11' })).toBeInTheDocument();
  });
});

describe('What to fix', () => {
  it('says "Received" once for a paper that is fine, and what to do only for one that is not', async () => {
    page(ownerApp({ status: 'WAITING_FOR_OWNER', toFix: [{ paper: 'annual_accounts', status: 'PRESENT' }, { paper: 'bank_statements', status: 'MISSING' }] }));
    const region = await screen.findByRole('region', { name: 'What to fix' });
    expect(within(region).getAllByText('Received')).toHaveLength(1);
    expect(within(region).getByText('Missing')).toBeInTheDocument();
    expect(within(region).getByText('Please upload this paper as a PDF.')).toBeInTheDocument();
  });
});
