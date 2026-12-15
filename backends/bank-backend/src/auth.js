/**
 * Who is calling the loan operations, read from the token the gateway forwarded.
 *
 * The signature is NOT checked here: the gateway already did, and it is the only
 * way into this service, so this is authorization from an unverified token, sound
 * only for that reason (the deployment checks that this service's own host does
 * not answer). Do not use this for anything the gateway does not stand in front of.
 *
 * Three kinds of caller, and the default is "none of them" (403):
 *  - owner:  carries a scope under `apex:bank:loans:own:`. Sees only its own
 *            applications. Wins over every other scope in the same token, so no
 *            mix of scopes widens access.
 *  - staff:  carries a scope under `apex:bank:loans:staff:`. Sees everything but
 *            may only make an officer's changes (routes/loans.js).
 *  - system: carries one of the older scopes `apex:bank:loans:create|read|update`
 *            (the lending MCP server's client, tests). Unchanged behaviour.
 * A token-less caller counts as system only when BANK_BACKEND_ALLOW_NO_TOKEN=true
 * AND this service listens on the loopback address: a switch for local runs.
 */
const OWN = 'apex:bank:loans:own:';
const STAFF = 'apex:bank:loans:staff:';
const SYSTEM = ['apex:bank:loans:create', 'apex:bank:loans:read', 'apex:bank:loans:update'];
export const DECIDE_SCOPE = 'apex:bank:loans:decide';

const LOOPBACK = new Set(['127.0.0.1', 'localhost', '::1']);

/** The decoded claims of the forwarded bearer token, or null when there is none. */
function claimsOf(req) {
  const [type, token] = String(req.headers.authorization ?? '').split(' ');
  if (type?.toLowerCase() !== 'bearer' || !token) return null;
  try {
    const claims = JSON.parse(Buffer.from(token.split('.')[1], 'base64url').toString('utf8'));
    return claims !== null && typeof claims === 'object' && !Array.isArray(claims) ? claims : null;
  } catch {
    return null;
  }
}

/** Every scope the token names, from `scope` and `scp` together (a string or a list), so splitting scopes across the two claims cannot hide one. */
const scopesOf = (claims) =>
  [claims.scope, claims.scp].flatMap((raw) => {
    if (typeof raw === 'string') return raw.split(' ').filter(Boolean);
    if (Array.isArray(raw)) return raw.filter((s) => typeof s === 'string');
    return [];
  });

const noTokenAllowed = () =>
  process.env.BANK_BACKEND_ALLOW_NO_TOKEN === 'true' && LOOPBACK.has(process.env.HOST ?? '127.0.0.1');

/**
 * The caller of a request: { kind: 'owner'|'staff'|'system', sub, businessId, scopes, has(scope) },
 * or null when the request is not allowed in at all.
 */
export function callerOf(req) {
  const claims = claimsOf(req);
  if (!claims) {
    // Token-less means no Authorization header at all; a malformed one is never let in.
    if (req.headers.authorization !== undefined || !noTokenAllowed()) return null;
    return caller('system', null, null, []);
  }
  const scopes = scopesOf(claims);
  const sub = typeof claims.sub === 'string' && claims.sub ? claims.sub : null;
  const businessId = typeof claims.business_id === 'string' && claims.business_id ? claims.business_id : null;
  if (scopes.some((s) => s.startsWith(OWN))) return sub ? caller('owner', sub, businessId, scopes) : null;
  if (scopes.some((s) => s.startsWith(STAFF))) return caller('staff', sub, businessId, scopes);
  if (scopes.some((s) => SYSTEM.includes(s))) return caller('system', sub, businessId, scopes);
  return null;
}

const caller = (kind, sub, businessId, scopes) => ({ kind, sub, businessId, scopes, has: (scope) => scopes.includes(scope) });
