import { ConsentListSkeleton } from '@/components/consent/ConsentListSkeleton';

/** Shown at once while the page reads the customer's consents from the
 * consent store (a second or more), instead of the previous page staying up
 * with no sign the click registered. */
export default function Loading() {
  return <ConsentListSkeleton />;
}
