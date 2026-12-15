/** Which part of the app a signed-in person sees. Navigation only: the loan API decides what they may do. */
export type Area = 'owner' | 'officer' | 'none';

export const OWN_READ = 'apex:bank:loans:own:read';
export const STAFF_READ = 'apex:bank:loans:staff:read';
export const STAFF_EDIT = 'apex:bank:loans:staff:edit';
export const DECIDE = 'apex:bank:loans:decide';

/** The same precedence as the backend: an owner scope wins over a staff scope in one token. */
export function areaOf(scopes: readonly string[]): Area {
  if (scopes.some((s) => s.startsWith('apex:bank:loans:own:'))) return 'owner';
  if (scopes.includes(STAFF_READ)) return 'officer';
  return 'none';
}

/** The scopes named in a JWT access token's payload, or [] when it is not a readable JWT. */
export function claimsOf(token: string): { scopes: string[]; sub?: string; businessId?: string; name?: string } {
  try {
    const segment = token.split('.')[1] ?? '';
    const json = decodeURIComponent(
      atob(segment.replace(/-/g, '+').replace(/_/g, '/')).split('').map((c) => `%${c.charCodeAt(0).toString(16).padStart(2, '0')}`).join(''),
    );
    const claims = JSON.parse(json) as Record<string, unknown>;
    const raw = [claims.scope, claims.scp].flatMap((v) => (typeof v === 'string' ? v.split(' ') : Array.isArray(v) ? v : []));
    const text = (v: unknown) => (typeof v === 'string' && v ? v : undefined);
    return {
      scopes: raw.filter((s): s is string => typeof s === 'string' && s.length > 0),
      sub: text(claims.sub),
      businessId: text(claims.business_id),
      name: text(claims.name) ?? text(claims.given_name),
    };
  } catch {
    return { scopes: [] };
  }
}
