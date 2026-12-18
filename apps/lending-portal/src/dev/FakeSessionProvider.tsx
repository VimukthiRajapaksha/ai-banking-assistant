/** DEVELOPMENT ONLY. Signs in as a demo persona with an UNSIGNED token, against the local bank backend (which reads a token's
 * claims without verifying them, so its ownership rules run for real). main.tsx loads this file only when
 * `import.meta.env.DEV` and VITE_DEV_FAKE_AUTH are both set; a production build contains none of it (a test checks). */
import { useMemo, useState, type ReactNode } from 'react';
import { Box, Button, Stack, Typography } from '@wso2/oxygen-ui';
import { areaOf, claimsOf } from '../domain/area';
import { SessionContext, type Session } from '../session';

const OWN = ['create', 'read', 'add-papers', 'accept'].map((a) => `apex:bank:loans:own:${a}`);
const STAFF = ['apex:bank:loans:staff:read', 'apex:bank:loans:staff:edit', 'apex:bank:loans:decide', 'apex:bank:business:read'];

export const PERSONAS = [
  { id: 'greenleaf', label: 'Alex Morgan, owner of GreenLeaf Packaging (an approval)', sub: 'dev-owner-greenleaf', business: 'biz-greenleaf', name: 'Alex', full: 'Alex Morgan', email: 'alex.morgan@example.test', scopes: OWN },
  { id: 'northside', label: 'Priya Nair, owner of Northside Print (a decline)', sub: 'dev-owner-northside', business: 'biz-northside', name: 'Priya', full: 'Priya Nair', email: 'priya.nair@example.test', scopes: OWN },
  { id: 'harbour', label: 'Marcus Webb, owner of Harbour Foods (a watch-list case)', sub: 'dev-owner-harbour', business: 'biz-harbour', name: 'Marcus', full: 'Marcus Webb', email: 'marcus.webb@example.test', scopes: OWN },
  { id: 'officer', label: 'Naomi Whitfield, credit officer', sub: 'dev-officer', business: undefined, name: 'Naomi', full: 'Naomi Whitfield', email: 'naomi.whitfield@example.test', scopes: STAFF },
] as const;

const b64 = (o: object) => btoa(JSON.stringify(o)).replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
export const fakeToken = (p: (typeof PERSONAS)[number]) =>
  `${b64({ alg: 'none' })}.${b64({ sub: p.sub, business_id: p.business, scope: p.scopes.join(' '), given_name: p.name })}.dev`;

const KEY = 'lending-dev-persona';

export function FakeSessionProvider({ children }: { children: ReactNode }) {
  const [personaId, setPersonaId] = useState<string | null>(() => sessionStorage.getItem(KEY));
  const persona = PERSONAS.find((p) => p.id === personaId) ?? null;

  const session = useMemo<Session>(() => {
    const token = persona ? fakeToken(persona) : '';
    const claims = persona ? claimsOf(token) : { scopes: [] as string[] };
    return {
      ready: true,
      signedIn: persona !== null,
      area: areaOf(claims.scopes),
      scopes: claims.scopes,
      sub: claims.sub,
      businessId: claims.businessId,
      name: claims.name,
      fullName: persona?.full,
      email: persona?.email,
      getToken: async () => token,
      signOut: () => {
        sessionStorage.removeItem(KEY);
        setPersonaId(null);
      },
    };
  }, [persona]);

  if (!persona) {
    return (
      <Box sx={{ minHeight: '100vh', display: 'grid', placeItems: 'center', p: 2 }}>
        <Stack spacing={2} sx={{ maxWidth: 520 }}>
          <Typography variant="h5">Development sign-in</Typography>
          <Typography color="text.secondary">Local only. Pick a demo person; the app sends an unsigned token to the local bank backend.</Typography>
          {PERSONAS.map((p) => (
            <Button
              key={p.id}
              variant="outlined"
              onClick={() => {
                sessionStorage.setItem(KEY, p.id);
                setPersonaId(p.id);
              }}
            >
              {p.label}
            </Button>
          ))}
        </Stack>
      </Box>
    );
  }
  return <SessionContext.Provider value={session}>{children}</SessionContext.Provider>;
}
