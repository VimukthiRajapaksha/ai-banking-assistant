const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 });
const usdCents = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 2 });

/** Whole dollars, as the application asks for them. The demo's loans are in US dollars. */
export const formatAmount = (n: number) => usd.format(n);
/** Dollars and cents, for a monthly figure. */
export const formatMonthly = (n: number) => usdCents.format(n);
/** The API gives a rate as a fraction: 0.085 is 8.5%. */
export const formatRate = (fraction: number) => `${+(fraction * 100).toFixed(2)}%`;
export const formatCover = (n: number) => `${n.toFixed(2)}×`;
export const formatYears = (n: number) => `${n} year${n === 1 ? '' : 's'}`;
export const formatPercent = (n: number) => `${+n.toFixed(1)}%`;

const day = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
export function formatDate(iso: string): string {
  const t = Date.parse(iso);
  return Number.isFinite(t) ? day.format(t) : '';
}

/** "12 min", "2 h", "3 days": how long ago something happened. */
export function waiting(iso: string, now: number = Date.now()): string {
  const t = Date.parse(iso);
  if (!Number.isFinite(t)) return '';
  const minutes = Math.max(0, Math.round((now - t) / 60000));
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${hours} h`;
  return `${Math.round(hours / 24)} days`;
}
