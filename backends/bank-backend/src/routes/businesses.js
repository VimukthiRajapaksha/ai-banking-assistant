/** Business customers: their record and their account activity. */
import { Router } from 'express';

import { businessTransactions, findBusiness, pageTransactions } from '../store.js';

export const businessesRouter = Router();

/** The customer record: when the business joined, and whether screening found
 * a match on a watch list. */
businessesRouter.get('/:id', (req, res) => {
  const business = findBusiness(req.params.id);
  if (!business) return res.status(404).json({ error: 'Business not found' });
  res.json(business);
});

/** Transactions, newest first, with the same `from`, `to`, `limit` and `offset`
 * as the retail endpoint. The default page holds a business's whole seeded
 * history. */
businessesRouter.get('/:id/transactions', (req, res) => {
  const all = businessTransactions(req.params.id);
  if (!all) return res.status(404).json({ error: 'Business not found' });
  const page = pageTransactions(all, req.query, { defaultLimit: 100, maxLimit: 200 });
  if (page.error) return res.status(400).json({ error: page.error });
  res.json(page);
});
