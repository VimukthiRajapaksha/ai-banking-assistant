import { ConsentDetailSkeleton } from '@/components/consent/ConsentDetailSkeleton';

/** Shown the moment a consent is opened, while the server reads it from the
 * consent store -- a round trip that can take a couple of seconds. It is also
 * where a link prefetch stops: without it, Next.js renders the whole page
 * behind every consent in view, each a call to the consent store, competing
 * with the one the customer actually clicked. */
export default function Loading() {
  return <ConsentDetailSkeleton />;
}
