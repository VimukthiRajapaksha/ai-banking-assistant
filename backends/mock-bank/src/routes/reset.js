/** Put every piece of data back to its defaults, so a walkthrough can be run again. */
import { Router } from 'express';

import { reset } from '../store.js';

export const resetRouter = Router();

resetRouter.post('/', (_req, res) => {
  reset();
  res.status(204).end();
});
