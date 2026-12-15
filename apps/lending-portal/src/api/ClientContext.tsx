import { createContext, useContext, useMemo, type ReactNode } from 'react';
import { config } from '../config';
import { useSession } from '../session';
import { createLoanClient, type LoanClient } from './loanClient';

const ClientContext = createContext<LoanClient | null>(null);

/** The loan client for the signed-in person. Tests provide a fake with `ClientContext.Provider`. */
export function LoanClientProvider({ children }: { children: ReactNode }) {
  const { getToken } = useSession();
  const client = useMemo(() => createLoanClient({ baseUrl: config.loanApi.baseUrl, getToken }), [getToken]);
  return <ClientContext.Provider value={client}>{children}</ClientContext.Provider>;
}

export const TestClientProvider = ClientContext.Provider;

export function useLoanClient(): LoanClient {
  const client = useContext(ClientContext);
  if (!client) throw new Error('useLoanClient must be used inside a LoanClientProvider');
  return client;
}
