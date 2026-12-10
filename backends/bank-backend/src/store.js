/**
 * All mutable state of the bank backend, retail and lending, in one place.
 *
 * In memory on purpose: this stands in for the bank's own systems, and a demo
 * that persisted would need migrations and a reset story for no extra
 * fidelity. `reset()` rebuilds every piece of state from pristine copies of the
 * seeds, so the same walkthrough can be run again without a restart.
 *
 * Read `state.…` on every call and never keep a reference: `reset()` replaces
 * the objects, so a saved reference would point at stale data.
 */
import { accountSeed, transactionSeed } from './data/accounts.js';
import { businessSeed } from './data/businesses.js';
import { businessTransactionSeed } from './data/business-transactions.js';
import { daysAgo, today } from './data/utils.js';

const fresh = () => ({
  /** Retail accounts. A payment changes `balance` in place. */
  accounts: structuredClone(accountSeed),
  /** Payments executed since the last reset, by account id, newest first.
   * A restart or reset puts every balance back to its seed value, which is the
   * behaviour you want when the same walkthrough is run twice. */
  executed: {},
  /** Loan applications by id, each one a single document. */
  applications: new Map(),
});

export const state = fresh();

/** Put all data back to its defaults: seeds restored, no applications. */
export const reset = () => {
  Object.assign(state, fresh());
};

// -- Retail ------------------------------------------------------------------

export const findAccount = (accountId) => state.accounts.find((a) => a.id === accountId) ?? null;

/** Payments this process has executed for an account, newest first. */
export const executedFor = (accountId) => (state.executed[accountId] ?? []).map((t) => ({ ...t }));

/** Transactions for one account, newest first, resolved to real dates now. */
export const transactionsFor = (accountId) => {
  const account = findAccount(accountId);
  if (!account) return null;
  const live = executedFor(accountId).map((txn, index) => ({
    id: `txn-${accountId.slice(-4)}-new-${index + 1}`,
    accountId,
    accountName: account.name,
    accountNumber: account.accountNumber,
    date: txn.date,
    description: txn.description,
    category: txn.category,
    amount: txn.amount,
    currency: account.currency,
  }));
  return live.concat(
    transactionSeed[accountId].map((txn, index) => ({
      id: `txn-${accountId.slice(-4)}-${index + 1}`,
      accountId,
      accountName: account.name,
      accountNumber: account.accountNumber,
      date: daysAgo(txn.days),
      description: txn.description,
      category: txn.category,
      amount: txn.amount,
      currency: account.currency,
    })),
  );
};

/** Every transaction across every account, newest first, dates resolved now.
 *
 * Built once per call rather than cached: the dates are relative to today, and
 * a cached list would drift the moment the process outlived a day boundary.
 */
export const allTransactions = () =>
  state.accounts
    .flatMap((account) => (transactionsFor(account.id) ?? []).map((t) => ({ ...t })))
    .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));

/** Debit `account` and record the payment, or return an error reason.
 *
 * Balance and transaction list move together here rather than in the route, so
 * there is no way to answer "it worked" while the statement still disagrees.
 * The check is `>` not `>=`: paying a balance to exactly zero is legitimate.
 */
export const executePayment = ({ accountId, payee, amount, reference }) => {
  const account = findAccount(accountId);
  if (!account) return { error: 'ACCOUNT_NOT_FOUND' };
  const value = Number(amount);
  if (!Number.isFinite(value) || value <= 0) return { error: 'INVALID_AMOUNT' };
  // Money is compared in minor units: 0.1 + 0.2 > 0.3 in binary floating point,
  // and a payment refused for a rounding artefact is a bug the customer sees.
  if (Math.round(value * 100) > Math.round(account.balance * 100)) {
    return { error: 'INSUFFICIENT_FUNDS', balance: account.balance };
  }
  account.balance = Math.round((account.balance - value) * 100) / 100;
  const record = {
    date: today(),
    description: `Payment to ${payee}`,
    category: 'Transfer',
    amount: -value,
    reference: reference || undefined,
  };
  (state.executed[accountId] ??= []).unshift(record);
  return { balance: account.balance, transaction: record };
};

// -- Business ----------------------------------------------------------------

export const findBusiness = (businessId) => businessSeed.find((b) => b.id === businessId) ?? null;

/** A business account's transactions, newest first, dates resolved now. */
export const businessTransactions = (businessId) => {
  if (!findBusiness(businessId)) return null;
  return (businessTransactionSeed[businessId] ?? [])
    .map((txn, index) => ({
      id: `txn-${businessId.slice(4, 8)}-${index + 1}`,
      businessId,
      date: daysAgo(txn.days),
      description: txn.description,
      category: txn.category,
      amount: txn.amount,
      currency: 'USD',
    }))
    .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
};

// -- Transaction filter, shared by the retail and business endpoints ---------

const isIsoDate = (value) =>
  typeof value === 'string' &&
  /^\d{4}-\d{2}-\d{2}$/.test(value) &&
  !Number.isNaN(Date.parse(value)) &&
  new Date(value).toISOString().startsWith(value);

/** Filter by the optional `from` and `to` dates (inclusive), then page.
 *
 * One function for both transaction endpoints so they cannot drift apart.
 * Filtering comes before paging, so `total` is the count after the filter --
 * a pager cannot render without it. Returns `{ error }` for a bad filter.
 */
export function pageTransactions(all, query, { defaultLimit, maxLimit }) {
  const { from, to } = query;
  if (from !== undefined && !isIsoDate(from)) return { error: 'from must be a date in YYYY-MM-DD form' };
  if (to !== undefined && !isIsoDate(to)) return { error: 'to must be a date in YYYY-MM-DD form' };
  if (from !== undefined && to !== undefined && from > to) return { error: 'from must not be after to' };
  const matching = all.filter((t) => (from === undefined || t.date >= from) && (to === undefined || t.date <= to));
  const limit = Math.min(Math.max(Number(query.limit) || defaultLimit, 1), maxLimit);
  const offset = Math.max(Number(query.offset) || 0, 0);
  return { items: matching.slice(offset, offset + limit), total: matching.length, limit, offset };
}
