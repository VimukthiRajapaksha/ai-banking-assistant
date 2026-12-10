/** Twelve months of business account activity, built from a short list of
 * recurring items rather than written out line by line.
 *
 * Each month is a 30-day block counting back from today (block 0 is the most
 * recent). `day` places an item inside its block; `days` is the resulting
 * offset from today, resolved to a real date when read, as the retail data is.
 * Amounts are positive for money in and negative for money out. All figures are
 * invented.
 *
 * GreenLeaf Packaging: about $1.17m paid in over the year, one customer
 * (Acme Retail) paying about 38% of it, one weak month, one large one-off
 * equipment sale, and about $6,055 a month left once the one-off is set aside.
 * That gives a cash cover of 1.18 over 5 years and 1.53 over 7 on $250,000.
 *
 * Northside Print: about $5,000 a month left and three overdraft fees, so a
 * $400,000 loan stays below a cover of 1.1 whatever the term.
 */

const monthly = (months, items) =>
  Array.from({ length: months }, (_, block) =>
    items.map((item) => ({
      days: block * 30 + item.day,
      description: item.description,
      category: item.category,
      amount: item.dip && block === item.dip.block ? Math.round(item.amount * item.dip.factor) : item.amount,
    })),
  ).flat();

const dip = { block: 11, factor: 0.75 };

const greenleaf = [
  ...monthly(12, [
    { day: 3, description: 'Acme Retail Ltd', category: 'Sales', amount: 37839, dip },
    { day: 9, description: 'Brightside Grocers', category: 'Sales', amount: 33500, dip },
    { day: 18, description: 'Delta Foods Co', category: 'Sales', amount: 28236, dip },
    { day: 1, description: 'Rent', category: 'Premises', amount: -9500 },
    { day: 12, description: 'Supplies', category: 'Materials', amount: -39946 },
    { day: 25, description: 'Payroll', category: 'Staff', amount: -42000 },
  ]),
  { days: 8 * 30 + 14, description: 'Equipment sale: old press', category: 'One-off', amount: 60000 },
];

const northside = [
  ...monthly(12, [
    { day: 4, description: 'Printworks Ltd', category: 'Sales', amount: 34000 },
    { day: 10, description: 'Metro Media', category: 'Sales', amount: 26000 },
    { day: 20, description: 'Local Council', category: 'Sales', amount: 20000 },
    { day: 1, description: 'Rent', category: 'Premises', amount: -7000 },
    { day: 14, description: 'Supplies', category: 'Materials', amount: -32000 },
    { day: 26, description: 'Payroll', category: 'Staff', amount: -36000 },
  ]),
  { days: 1 * 30 + 27, description: 'Overdraft fee', category: 'Fees', amount: -35 },
  { days: 2 * 30 + 27, description: 'Overdraft fee', category: 'Fees', amount: -35 },
  { days: 4 * 30 + 27, description: 'Overdraft fee', category: 'Fees', amount: -35 },
];

/** Harbour Foods only exists to carry a watch-list match; a few lines suffice. */
const harbour = monthly(3, [
  { day: 5, description: 'Wholesale receipts', category: 'Sales', amount: 18000 },
  { day: 15, description: 'Supplies', category: 'Materials', amount: -12000 },
]);

export const businessTransactionSeed = {
  'biz-greenleaf': greenleaf,
  'biz-northside': northside,
  'biz-harbour': harbour,
};
