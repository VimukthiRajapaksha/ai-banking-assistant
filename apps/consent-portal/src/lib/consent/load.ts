import 'server-only';
import { getConsent, listConsents, purposeVersion } from '../asgardeo/consents';
import { toView, type ConsentView } from './model';

/** Server-side loaders for the pages: Asgardeo records in, view models out.
 * Only the view model crosses to the browser -- never raw records, and never
 * another customer's. */

export async function loadViews(subject: string): Promise<ConsentView[]> {
  const consents = await listConsents(subject);
  warmPurposeVersions(consents);
  return consents.map((consent) => toView(consent, subject));
}

/** Starts fetching the purpose versions the listed consents were given under,
 * without waiting for them. Opening a consent then needs one call to the
 * consent store instead of two in a row; there are few versions, and they
 * are cached (purposeVersion), so this costs a call per version, not per row. */
function warmPurposeVersions(consents: Awaited<ReturnType<typeof listConsents>>) {
  const seen = new Set<string>();
  for (const purpose of consents.flatMap((consent) => consent.purposes ?? [])) {
    const key = `${purpose.id}/${purpose.versionId}`;
    if (seen.has(key) || !purpose.versionId) continue;
    seen.add(key);
    void purposeVersion(purpose.id, purpose.versionId);
  }
}

export async function loadView(subject: string, id: string): Promise<ConsentView | undefined> {
  const consent = await getConsent(subject, id);
  if (!consent) return undefined;
  const purpose = consent.purposes?.[0];
  const version = purpose ? await purposeVersion(purpose.id, purpose.versionId) : undefined;
  return toView(consent, subject, version);
}
