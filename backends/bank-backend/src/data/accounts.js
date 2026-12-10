/** Seed data only: the working copies, and every function that reads or
 * changes them, live in ../store.js so one reset restores them all.
 *
 * Two accounts, so "my savings" and "my checking" are both answerable and the
 * assistant has to actually pick one rather than guessing. */
export const accountSeed = [
  {
    id: 'acc-chk-1120',
    accountNumber: '50318021120',
    name: 'Everyday Checking',
    type: 'CURRENT',
    currency: 'USD',
    balance: 8450.32,
  },
  {
    id: 'acc-sav-8842',
    accountNumber: '50318048842',
    name: 'High-Yield Savings',
    type: 'SAVINGS',
    currency: 'USD',
    balance: 24310.87,
  },
];

/** Transactions, newest first -- which is the order "last 10" implies.
 *
 * `days` is an offset from today rather than a date, so the list always reads
 * as recent activity. Amounts are negative for money out, positive for money
 * in; one sign convention is easier to reason about than a separate
 * debit/credit indicator.
 */
export const transactionSeed = {
  'acc-chk-1120': [
    { days: 1, description: 'Whole Foods Market', category: 'Groceries', amount: -86.42 },
    { days: 2, description: 'Payroll Deposit', category: 'Income', amount: 3200.0 },
    { days: 3, description: 'Shell Gas Station', category: 'Transport', amount: -54.1 },
    { days: 4, description: 'Netflix', category: 'Subscription', amount: -15.99 },
    { days: 6, description: 'Amazon', category: 'Shopping', amount: -128.76 },
    { days: 8, description: 'Transfer to Savings', category: 'Transfer', amount: -500.0 },
    { days: 9, description: 'Gym Membership', category: 'Health', amount: -45.0 },
    { days: 11, description: 'Blue Bottle Coffee', category: 'Dining', amount: -6.75 },
    { days: 14, description: 'Electric Bill', category: 'Utilities', amount: -142.3 },
    { days: 17, description: 'Payroll Deposit', category: 'Income', amount: 3200.0 },
    { days: 21, description: 'Pharmacy', category: 'Health', amount: -38.6 },
    { days: 30, description: 'Rent', category: 'Housing', amount: -1850.0 },
  ],
  'acc-sav-8842': [
    { days: 2, description: 'Interest Payment', category: 'Interest', amount: 41.22 },
    { days: 8, description: 'Transfer from Checking', category: 'Transfer', amount: 500.0 },
    { days: 33, description: 'Interest Payment', category: 'Interest', amount: 39.87 },
    { days: 40, description: 'Transfer from Checking', category: 'Transfer', amount: 250.0 },
    { days: 63, description: 'Interest Payment', category: 'Interest', amount: 38.1 },
    { days: 71, description: 'Transfer to Checking', category: 'Transfer', amount: -1200.0 },
    { days: 94, description: 'Interest Payment', category: 'Interest', amount: 44.05 },
    { days: 110, description: 'Transfer from Checking', category: 'Transfer', amount: 800.0 },
    { days: 125, description: 'Interest Payment', category: 'Interest', amount: 36.91 },
    { days: 180, description: 'Opening Deposit', category: 'Deposit', amount: 20000.0 },
  ],
};
