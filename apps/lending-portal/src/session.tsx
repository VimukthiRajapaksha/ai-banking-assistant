import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { useAsgardeo } from '@asgardeo/react';
import { areaOf, claimsOf, type Area } from './domain/area';
import { clearLocalSession, signOutUrl } from './auth/signOut';

/** Who is signed in and how to get a token for them. The app reads only this, so the real sign-in and the
 * development fake are interchangeable. */
export interface Session {
  ready: boolean;
  signedIn: boolean;
  area: Area;
  scopes: string[];
  sub?: string;
  businessId?: string;
  /** The given name, for a greeting. */
  name?: string;
  /** The whole name and the email, for the account menu. Either can be missing: the identity server may send neither. */
  fullName?: string;
  email?: string;
  getToken: () => Promise<string>;
  signOut: () => void;
}

export const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error('useSession must be used inside a session provider');
  return session;
}

/** The real sign-in: the identity server's access token, read for its scopes and claims. */
export function AsgardeoSessionProvider({ children }: { children: ReactNode }) {
  const { isInitialized, isSignedIn, getAccessToken, getDecodedIdToken } = useAsgardeo();
  const [claims, setClaims] = useState<ReturnType<typeof claimsOf> & { fullName?: string; email?: string }>({ scopes: [] });
  // True once the token has been read (or reading it failed): a person whose token cannot be read gets the
  // "no access" page rather than a spinner that never ends.
  const [loaded, setLoaded] = useState(false);

  // The SDK hands back new functions on every render; hold them in a ref so the effect depends on sign-in alone.
  const sdk = useRef({ getAccessToken, getDecodedIdToken });
  useEffect(() => {
    sdk.current = { getAccessToken, getDecodedIdToken };
  });

  useEffect(() => {
    if (!isSignedIn) {
      setClaims({ scopes: [] });
      setLoaded(false);
      return;
    }
    let cancelled = false;
    void (async () => {
      try {
        const token = await sdk.current.getAccessToken();
        const fromToken = claimsOf(token);
        const id = (await sdk.current.getDecodedIdToken().catch(() => null)) as
          | { given_name?: string; family_name?: string; name?: string; email?: string }
          | null;
        const text = (v: unknown) => (typeof v === 'string' && v.trim() ? v.trim() : undefined);
        const fullName = text(id?.name) ?? text([id?.given_name, id?.family_name].filter(Boolean).join(' '));
        if (!cancelled) {
          setClaims({
            ...fromToken,
            name: text(id?.given_name) ?? text(id?.name) ?? fromToken.name,
            fullName: fullName ?? fromToken.name,
            email: text(id?.email),
          });
        }
      } catch {
        if (!cancelled) setClaims({ scopes: [] });
      } finally {
        if (!cancelled) setLoaded(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [isSignedIn]);

  const value = useMemo<Session>(
    () => ({
      ready: isInitialized && (!isSignedIn || loaded),
      signedIn: isSignedIn,
      area: areaOf(claims.scopes),
      scopes: claims.scopes,
      sub: claims.sub,
      businessId: claims.businessId,
      name: claims.name,
      fullName: claims.fullName,
      email: claims.email,
      getToken: () => sdk.current.getAccessToken(),
      signOut: () => {
        clearLocalSession();
        window.location.assign(signOutUrl());
      },
    }),
    [isInitialized, isSignedIn, claims, loaded],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
