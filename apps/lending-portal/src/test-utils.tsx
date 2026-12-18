import type { ReactElement } from 'react';
import { render } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { vi } from 'vitest';
import { TestClientProvider } from './api/ClientContext';
import type { LoanClient } from './api/loanClient';
import { SessionContext, type Session } from './session';
import { areaOf } from './domain/area';
import type { Application, OwnerApplication } from './types';

export const OWN = ['create', 'read', 'add-papers', 'accept'].map((a) => `apex:bank:loans:own:${a}`);
export const STAFF = ['apex:bank:loans:staff:read', 'apex:bank:loans:staff:edit', 'apex:bank:loans:decide', 'apex:bank:business:read'];

export const sessionOf = (scopes: string[], over: Partial<Session> = {}): Session => ({
  ready: true, signedIn: true, area: areaOf(scopes), scopes, sub: 'u1', businessId: 'biz-greenleaf', name: 'Alex', fullName: 'Alex Morgan', email: 'alex.morgan@example.test',
  getToken: async () => 'tok', signOut: vi.fn(), ...over,
});

/** A loan client whose every call is a spy returning what the test says; an unset call fails the test loudly. */
export function fakeClient(over: Partial<Record<keyof LoanClient, unknown>> = {}) {
  const unset = (name: string) => vi.fn(async () => { throw new Error(`unexpected call: ${name}`); });
  const names = ['listOwn', 'listAll', 'getOwn', 'getFull', 'business', 'create', 'addPapers', 'accept', 'patch', 'paper'] as const;
  const client = Object.fromEntries(names.map((n) => [n, n in over ? over[n] : unset(n)])) as unknown as LoanClient;
  return client;
}

export function renderAt(ui: ReactElement, opts: { path?: string; route?: string; client: LoanClient; session?: Session }) {
  const { path = '/', route = '/', client, session = sessionOf(OWN) } = opts;
  return render(
    <SessionContext.Provider value={session}>
      <TestClientProvider value={client}>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path={route} element={ui} />
            <Route path="*" element={<div>elsewhere</div>} />
          </Routes>
        </MemoryRouter>
      </TestClientProvider>
    </SessionContext.Provider>,
  );
}

export const ownerApp = (over: Partial<OwnerApplication> = {}): OwnerApplication => ({
  id: 'app-1a2b3c4d', businessId: 'biz-greenleaf', amount: 250000, termYears: 5, purpose: 'Equipment', description: null,
  status: 'SUBMITTED', statusSince: new Date().toISOString(), documents: [{ id: 'doc-1', name: 'accounts.pdf', contentType: 'application/pdf', size: 12345 }],
  createdAt: '2026-12-15T09:00:00Z', updatedAt: '2026-12-15T09:00:00Z', ...over,
});

export const fullApp = (over: Partial<Application> = {}): Application => ({
  id: 'app-1a2b3c4d', ownerId: 'o1', businessId: 'biz-greenleaf', amount: 250000, termYears: 5, purpose: 'Equipment', description: null,
  consent: { accounting: true, transactions: true, at: 'x' }, status: 'READY_FOR_DECISION', statusSince: new Date().toISOString(),
  documents: [{ id: 'doc-1', name: 'accounts.pdf', contentType: 'application/pdf', size: 12345 }],
  checklist: { annual_accounts: { status: 'PRESENT', documentId: 'doc-1', note: 'Looks complete' } },
  figures: { turnover_2025: { value: 1170006, unit: 'USD', documentId: 'doc-1', page: 1, confidence: 'HIGH' } },
  recommendation: {
    suggestion: 'APPROVE', summary: 'The business can carry the repayment.', conditions: 'Review in a year.',
    reasons: [{ point: 'Cash cover is 1.18', evidence: 'assessment: cashCover 1.18' }], screening: { watchListMatch: false },
    affordability: { monthlyCash: 6054.5, monthsCovered: 12, oneOffExcluded: 0, largestSource: 'Acme Ltd', largestSourcePercent: 38, feeCount: 3, monthlyRepayment: 5129.13, rate: 0.085, cashCover: 1.18, verdict: 'TIGHT', reasonCodes: [] },
  },
  decision: null, note: null, createdAt: '2026-12-15T09:00:00Z', updatedAt: '2026-12-15T09:00:00Z', ...over,
});

export const pdfFile = (name = 'a.pdf', size = 1000) => {
  const file = new File(['%PDF-1.4 test'], name, { type: 'application/pdf' });
  Object.defineProperty(file, 'size', { value: size });
  return file;
};
