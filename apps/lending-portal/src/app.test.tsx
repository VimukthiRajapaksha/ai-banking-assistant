import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { OxygenUIThemeProvider } from '@wso2/oxygen-ui';
import { theme } from './theme';
import { TestClientProvider } from './api/ClientContext';
import { Routed } from './App';
import { OWN, STAFF, fakeClient, sessionOf } from './test-utils';
import { SessionContext } from './session';

function app(scopes: string[], path = '/') {
  window.history.pushState({}, '', path);
  const client = fakeClient({ listOwn: vi.fn(async () => []), listAll: vi.fn(async () => []) });
  return render(
    <OxygenUIThemeProvider theme={theme}>
      <SessionContext.Provider value={sessionOf(scopes)}>
        <TestClientProvider value={client}><Routed /></TestClientProvider>
      </SessionContext.Provider>
    </OxygenUIThemeProvider>,
  );
}

describe('the area follows the token', () => {
  it('shows an owner their own pages, and sends them home from an officer URL', async () => {
    app(OWN, '/review/app-1');
    expect(await screen.findByRole('heading', { name: 'Welcome back, Alex' })).toBeInTheDocument();
    expect(screen.getByText('Business loans')).toBeInTheDocument();
    expect(screen.getAllByText('Apply for a loan').length).toBeGreaterThan(0);
  });
  it('shows an officer the workbench, and sends them home from an owner URL', async () => {
    app(STAFF, '/apply');
    expect(await screen.findByRole('heading', { name: 'Applications' })).toBeInTheDocument();
    expect(screen.getByText('Credit desk')).toBeInTheDocument();
    expect(screen.queryByText('Apply for a loan')).toBeNull();
  });
  it('shows a page with no loan scope that there is no access, rather than guessing an area', async () => {
    app(['openid']);
    expect(await screen.findByRole('heading', { name: "You don't have access yet" })).toBeInTheDocument();
  });
  it('offers sign out in the account menu, which names the person and their role', async () => {
    const session = sessionOf(OWN);
    window.history.pushState({}, '', '/');
    render(<OxygenUIThemeProvider theme={theme}><SessionContext.Provider value={session}><TestClientProvider value={fakeClient({ listOwn: vi.fn(async () => []) })}><Routed /></TestClientProvider></SessionContext.Provider></OxygenUIThemeProvider>);
    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: 'Account menu' }));
    expect(screen.getByText('Alex Morgan')).toBeInTheDocument();
    expect(screen.getByText('alex.morgan@example.test')).toBeInTheDocument();
    expect(screen.getByText('Business owner')).toBeInTheDocument();
    await user.click(screen.getByRole('menuitem', { name: 'Sign out' }));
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
