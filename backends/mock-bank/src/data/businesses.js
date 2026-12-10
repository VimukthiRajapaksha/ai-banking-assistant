/** The bank's customer records for small businesses.
 *
 * Stands in for the bank's customer and screening systems: when the customer
 * joined, and whether screening found a match on a watch list. A caller reads
 * this as data; the decision about a match stays with a person.
 *
 * Three businesses, so the demo has an approval, a decline, and one record
 * that carries a watch-list match to exercise that branch.
 */
export const businessSeed = [
  { id: 'biz-greenleaf', name: 'GreenLeaf Packaging Ltd', customerSince: '2019-03-14', watchListMatch: false },
  { id: 'biz-northside', name: 'Northside Print Co', customerSince: '2021-06-02', watchListMatch: false },
  { id: 'biz-harbour', name: 'Harbour Foods', customerSince: '2018-09-20', watchListMatch: true },
];
