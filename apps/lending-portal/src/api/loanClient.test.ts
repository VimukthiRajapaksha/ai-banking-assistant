import { describe, expect, it, vi } from 'vitest';

import { ApiError, createLoanClient } from './loanClient';

function client(respond: (url: string, init: RequestInit) => Response | Promise<Response>) {
  const calls: { url: string; init: RequestInit }[] = [];
  const fetchFn = (async (url: string, init: RequestInit) => {
    calls.push({ url, init });
    return respond(url, init);
  }) as unknown as typeof fetch;
  return { api: createLoanClient({ baseUrl: 'https://gw/apex-bank', getToken: async () => 'TOKEN123', fetchFn }), calls };
}
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

describe('the loan client', () => {
  it('sends the bearer token and calls the right operation', async () => {
    const { api, calls } = client(() => json([]));
    await api.listOwn();
    await api.getFull('app-1a2b3c4d');
    await api.business('biz-greenleaf');
    expect(calls.map((c) => `${c.init.method} ${c.url}`)).toEqual([
      'GET https://gw/apex-bank/applications',
      'GET https://gw/apex-bank/applications/app-1a2b3c4d',
      'GET https://gw/apex-bank/businesses/biz-greenleaf',
    ]);
    for (const c of calls) expect((c.init.headers as Record<string, string>).Authorization).toBe('Bearer TOKEN123');
  });
  it('creates with both consents and the papers, and sends nothing the owner could not choose', async () => {
    const { api, calls } = client(() => json({ id: 'app-1' }, 201));
    await api.create({ businessId: 'biz-greenleaf', amount: 250000, termYears: 5, purpose: 'Equipment', documents: [{ name: 'a.pdf', contentType: 'application/pdf', content: 'JVBERi0=' }] });
    expect(JSON.parse(calls[0].init.body as string)).toEqual({
      businessId: 'biz-greenleaf', amount: 250000, termYears: 5, purpose: 'Equipment',
      documents: [{ name: 'a.pdf', contentType: 'application/pdf', content: 'JVBERi0=' }],
      consent: { accounting: true, transactions: true },
    });
    expect((calls[0].init.headers as Record<string, string>)['Content-Type']).toBe('application/json');
  });
  it('uses the narrow owner operations, and escapes ids', async () => {
    const { api, calls } = client(() => json({}));
    await api.addPapers('app-1', [{ name: 'a.pdf', contentType: 'application/pdf', content: 'x' }]);
    await api.accept('app-1');
    await api.getOwn('a/b?c');
    expect(calls.map((c) => `${c.init.method} ${c.url.replace('https://gw/apex-bank', '')}`)).toEqual([
      'POST /applications/app-1/papers', 'POST /applications/app-1/acceptance', 'GET /applications/a%2Fb%3Fc',
    ]);
    expect(calls[1].init.body).toBeUndefined();
  });
  it('patches with the body it is given', async () => {
    const { api, calls } = client(() => json({}));
    await api.patch('app-1', { status: 'ANALYSIS', note: 'again' });
    expect(calls[0].init.method).toBe('PATCH');
    expect(JSON.parse(calls[0].init.body as string)).toEqual({ status: 'ANALYSIS', note: 'again' });
  });
  it('returns a paper as a PDF Blob whatever type the response claims', async () => {
    const { api } = client(() => new Response(new Uint8Array([37, 80, 68, 70]), { status: 200, headers: { 'Content-Type': 'text/html' } }));
    const blob = await api.paper('app-1', 'doc-1');
    expect(blob.type).toBe('application/pdf');
    expect(blob.size).toBe(4);
  });
});

const rejected = async (p: Promise<unknown>): Promise<ApiError> => {
  try {
    await p;
  } catch (e) {
    return e as ApiError;
  }
  throw new Error('expected the call to fail');
};

describe('failures in plain words', () => {
  const failWith = async (status: number, body?: unknown) => {
    const { api } = client(() => (body === undefined ? new Response('<html>boom</html>', { status }) : json(body, status)));
    return rejected(api.getOwn('app-1'));
  };
  it('uses fixed wording for server and gateway failures, never the response text', async () => {
    for (const status of [401, 403, 404, 413, 500, 502, 504]) {
      const e = await failWith(status);
      expect(e).toBeInstanceOf(ApiError);
      expect(e.status).toBe(status);
      expect(e.message).not.toMatch(/<|html|boom/i);
    }
    expect((await failWith(401)).message).toMatch(/sign in again/i);
    expect((await failWith(404)).message).toMatch(/could not find/i);
    expect((await failWith(500)).message).toMatch(/try again/i);
  });
  it('passes on the API\'s own short sentence for a refused request, and only that', async () => {
    expect((await failWith(409, { error: 'Papers can only be added while the application is waiting for them' })).message).toMatch(/waiting for them/);
    expect((await failWith(400, { error: 'x'.repeat(400) })).message).toMatch(/check what you entered/i);
    expect((await failWith(409, { error: 5 })).message).toMatch(/moved on/i);
    expect((await failWith(403, { error: 'internal detail' })).message).not.toMatch(/internal/);
  });
  it('explains a network failure', async () => {
    const api = createLoanClient({ baseUrl: 'https://gw', getToken: async () => 't', fetchFn: (async () => { throw new TypeError('fail'); }) as unknown as typeof fetch });
    const e = await rejected(api.listOwn());
    expect(e.status).toBe(0);
    expect(e.message).toMatch(/could not reach/i);
  });
  it('never logs a token or a body', async () => {
    const spies = (['log', 'info', 'warn', 'error', 'debug'] as const).map((m) => vi.spyOn(console, m).mockImplementation(() => {}));
    const { api } = client(() => json({ error: 'nope' }, 409));
    await api.patch('app-1', { note: 'secret-note' }).catch(() => {});
    for (const s of spies) expect(s).not.toHaveBeenCalled();
    spies.forEach((s) => s.mockRestore());
  });
});
