// The Content-Security-Policy and the other security headers server.mjs sends. Pure, so a test can check them.
//
// What the app needs, and nothing more: its own scripts only (no inline script, no eval), styles from itself and
// inline (Oxygen UI injects styles at run time) plus Google Fonts, fonts from itself, data: (Oxygen UI embeds its fonts) and Google, images from itself, data: and
// blob:, and requests to itself, the identity server and the bank API. No plugins, no framing, no changing <base>.

const origin = (url) => {
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
};

export function contentSecurityPolicy({ authBaseUrl, loanApiBaseUrl }) {
  const connect = ["'self'", origin(authBaseUrl), origin(loanApiBaseUrl)].filter(Boolean);
  return [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' data: https://fonts.gstatic.com",
    "img-src 'self' data: blob:",
    `connect-src ${[...new Set(connect)].join(' ')}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join('; ');
}

export function securityHeaders(settings) {
  return {
    'Content-Security-Policy': contentSecurityPolicy(settings),
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'no-referrer',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
  };
}
