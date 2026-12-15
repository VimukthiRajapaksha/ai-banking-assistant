import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { TestClientProvider } from './api/ClientContext';
import { Routed } from './App';
import { OWN, STAFF, fakeClient, sessionOf } from './test-utils';
import { SessionContext } from './session';

function app(scopes: string[], path = '/') {
  window.history.pushState({}, '', path);
  const client = fakeClient({ listOwn: vi.fn(async () => []), listAll: vi.fn(async () => []) });
  return render(
    <SessionContext.Provider value={sessionOf(scopes)}>
      <TestClientProvider value={client}><Routed /></TestClientProvider>
    </SessionContext.Provider>,
  );
}

describe('the area follows the token', () => {
  it('shows an owner their own pages, and sends them home from an officer URL', async () => {
    app(OWN, '/review/app-1');
    expect(await screen.findByRole('heading', { name: 'Your loan applications' })).toBeInTheDocument();
    expect(screen.getByText('Business loans')).toBeInTheDocument();
  });
  it('shows an officer the workbench, and sends them home from an owner URL', async () => {
    app(STAFF, '/apply');
    expect(await screen.findByRole('heading', { name: 'Applications' })).toBeInTheDocument();
    expect(screen.getByText('Credit officer workbench')).toBeInTheDocument();
  });
  it('shows a page with no loan scope that there is no access, rather than guessing an area', async () => {
    app(['openid']);
    expect(await screen.findByRole('heading', { name: "You don't have access yet" })).toBeInTheDocument();
  });
  it('offers sign out', async () => {
    const session = sessionOf(OWN);
    window.history.pushState({}, '', '/');
    render(<SessionContext.Provider value={session}><TestClientProvider value={fakeClient({ listOwn: vi.fn(async () => []) })}><Routed /></TestClientProvider></SessionContext.Provider>);
    (await screen.findByRole('button', { name: 'Sign out' })).click();
    expect(session.signOut).toHaveBeenCalled();
  });
});

describe('the source', () => {
  const files = (dir: string): string[] => readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? files(p) : /\.(ts|tsx)$/.test(n) && !/\.test\./.test(n) ? [p] : [];
  });
  it('never sets inner HTML, evaluates strings or stores tokens in web storage', () => {
    for (const f of files(join(__dirname))) {
      const text = readFileSync(f, 'utf8');
      expect(text, f).not.toMatch(/dangerouslySetInnerHTML|innerHTML\s*=|\beval\(|new Function\(/);
      if (!f.includes('/dev/') && !f.includes('auth/')) expect(text, f).not.toMatch(/localStorage\.setItem|sessionStorage\.setItem/);
    }
  });
});

describe('the server\'s security headers', () => {
  it('allow only what the app needs', async () => {
    // @ts-expect-error a plain .mjs module shared with server.mjs
    const { contentSecurityPolicy, securityHeaders } = await import('../csp.mjs');
    const csp: string = contentSecurityPolicy({ authBaseUrl: 'https://idp.example.com/path', loanApiBaseUrl: 'https://gw.example.com/apex-bank' });
    expect(csp).toContain("script-src 'self'");
    expect(csp).not.toMatch(/script-src[^;]*unsafe/);
    expect(csp).toContain("connect-src 'self' https://idp.example.com https://gw.example.com");
    expect(csp).toContain("object-src 'none'");
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).toContain("img-src 'self' data: blob:");
    expect(csp).toContain("font-src 'self' data: https://fonts.gstatic.com");
    const headers = securityHeaders({ authBaseUrl: 'x', loanApiBaseUrl: 'y' });
    expect(headers['X-Content-Type-Options']).toBe('nosniff');
    expect(headers['X-Frame-Options']).toBe('DENY');
    expect(Object.keys(headers)).toContain('Content-Security-Policy');
  });
});
