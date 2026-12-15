import type {
  Application, Business, OwnerApplication, OwnerSummary, StaffSummary, Upload,
} from '../types';

/** A failed call, with words an owner or an officer can read. */
export class ApiError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

const GENERIC: Record<number, string> = {
  401: 'Your session has ended. Please sign in again.',
  403: "You aren't allowed to do that.",
  404: 'We could not find that.',
  413: 'Those files are too large to send together.',
};

/** Words for a failure. A 400 or 409 carries the API's own short sentence, which is ours and plain; every
 * other failure gets fixed wording, so a server error page can never reach the screen. */
function words(status: number, serverMessage: unknown): string {
  if ((status === 400 || status === 409) && typeof serverMessage === 'string' && serverMessage.length <= 300) return serverMessage;
  if (status === 400) return 'That could not be saved. Please check what you entered.';
  if (status === 409) return 'This application has moved on, so that is not possible now. Please refresh.';
  return GENERIC[status] ?? 'Something went wrong on our side. Please try again.';
}

export interface LoanClientOptions {
  baseUrl: string;
  getToken: () => Promise<string>;
  fetchFn?: typeof fetch;
}

/** One typed function per loan-API operation. It never logs, and never puts a token or a body anywhere but the request. */
export function createLoanClient({ baseUrl, getToken, fetchFn = (...a) => fetch(...a) }: LoanClientOptions) {
  async function request(method: string, path: string, body?: unknown): Promise<Response> {
    let response: Response;
    try {
      response = await fetchFn(`${baseUrl}${path}`, {
        method,
        headers: {
          Authorization: `Bearer ${await getToken()}`,
          ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new ApiError(0, 'We could not reach the bank. Please check your connection and try again.');
    }
    if (!response.ok) {
      let message: unknown;
      try { message = ((await response.json()) as { error?: unknown }).error; } catch { /* not JSON */ }
      throw new ApiError(response.status, words(response.status, message));
    }
    return response;
  }
  const json = async <T>(method: string, path: string, body?: unknown) => (await request(method, path, body)).json() as Promise<T>;
  const enc = encodeURIComponent;

  return {
    /** An owner's own applications. */
    listOwn: () => json<OwnerSummary[]>('GET', '/applications'),
    /** Every application, for an officer. */
    listAll: () => json<StaffSummary[]>('GET', '/applications'),
    getOwn: (id: string) => json<OwnerApplication>('GET', `/applications/${enc(id)}`),
    getFull: (id: string) => json<Application>('GET', `/applications/${enc(id)}`),
    business: (id: string) => json<Business>('GET', `/businesses/${enc(id)}`),
    create: (input: {
      businessId: string; amount: number; termYears: number; purpose: string; description?: string; documents: Upload[];
    }) => json<OwnerApplication>('POST', '/applications', { ...input, consent: { accounting: true, transactions: true } }),
    addPapers: (id: string, documents: Upload[]) => json<OwnerApplication>('POST', `/applications/${enc(id)}/papers`, { documents }),
    accept: (id: string) => json<OwnerApplication>('POST', `/applications/${enc(id)}/acceptance`),
    patch: (id: string, body: unknown) => json<Application>('PATCH', `/applications/${enc(id)}`, body),
    /** A paper as a PDF Blob whose type the app sets itself, never the response header's. */
    async paper(id: string, docId: string): Promise<Blob> {
      const response = await request('GET', `/applications/${enc(id)}/documents/${enc(docId)}`);
      return new Blob([await response.arrayBuffer()], { type: 'application/pdf' });
    },
  };
}

export type LoanClient = ReturnType<typeof createLoanClient>;
