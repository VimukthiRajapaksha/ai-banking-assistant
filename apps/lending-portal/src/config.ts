/** Typed wrapper over the app's settings -- see .env.example and config.js.example.
 *
 * Each key is read from `window.configs` first (served as /config.js, fixed at build time on the WSO2
 * Developer Platform), then from Vite's build-time `import.meta.env`. Nothing here is secret: it all
 * reaches the browser.
 */
declare global {
  interface Window {
    configs?: Record<string, string | undefined>;
  }
}

function read(key: string): string | undefined {
  return window.configs?.[key] || import.meta.env[key];
}

function required(key: string): string {
  const value = read(key);
  if (!value) throw new Error(`Missing required setting: ${key}`);
  return value;
}

/** Development only, and read from `import.meta.env` alone: never from `window.configs`, which the platform
 * fills from run-time variables. `import.meta.env.DEV` is false in a production build, so the whole branch (and
 * the fake sign-in it loads) is removed from the bundle. */
export const DEV_FAKE_AUTH = import.meta.env.DEV && import.meta.env.VITE_DEV_FAKE_AUTH === 'true';

const trimSlash = (url: string) => url.replace(/\/$/, '');

export const config = {
  auth: {
    // Not needed when the fake sign-in is on, so a local run needs only the loan API address.
    baseUrl: DEV_FAKE_AUTH ? (read('VITE_AUTH__BASE_URL') ?? 'http://localhost') : required('VITE_AUTH__BASE_URL'),
    clientId: DEV_FAKE_AUTH ? (read('VITE_AUTH__CLIENT_ID') ?? 'dev') : required('VITE_AUTH__CLIENT_ID'),
    afterSignInUrl: DEV_FAKE_AUTH ? 'http://localhost/oauth/callback' : required('VITE_AUTH__AFTER_SIGN_IN_URL'),
    // The path half of that URL: the one route that is only ever a waypoint.
    callbackPath: new URL(DEV_FAKE_AUTH ? 'http://localhost/oauth/callback' : required('VITE_AUTH__AFTER_SIGN_IN_URL')).pathname,
    afterSignOutUrl: DEV_FAKE_AUTH ? 'http://localhost' : required('VITE_AUTH__AFTER_SIGN_OUT_URL'),
    // The scopes asked for at sign-in. The identity server grants only what the person's role allows.
    loginScopes: (DEV_FAKE_AUTH ? 'openid' : required('VITE_AUTH__LOGIN_SCOPES')).split(' ').filter(Boolean),
    endSessionUrl: `${DEV_FAKE_AUTH ? 'http://localhost' : required('VITE_AUTH__BASE_URL')}/oauth2/logout`,
    // The resource indicator on the sign-in request: without it ThunderID issues a token with none of these scopes.
    audience: DEV_FAKE_AUTH ? 'urn:apex:lending' : required('VITE_AUTH__AUDIENCE'),
  },
  loanApi: {
    // Root of the bank API; every resource is a path beneath it.
    baseUrl: trimSlash(required('VITE_LOAN_API__BASE_URL')),
  },
};
