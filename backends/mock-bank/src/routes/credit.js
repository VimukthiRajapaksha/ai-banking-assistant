/**
 * The bank's credit calculator, as simple as it can be to explain aloud.
 *
 *   Monthly repayment: the standard loan formula at a fixed 8.5% a year.
 *   Cash cover: the cash the business has left each month, divided by that
 *     repayment. "How many times over can it pay this?"
 *   Verdict: 1.5 or more is comfortable, 1.1 up to 1.5 is tight, below 1.1 is
 *     not affordable.
 *
 * No risk grade and no rate table. Every number a recommendation quotes comes
 * from here, never from the AI.
 */
import { Router } from 'express';

export const creditRouter = Router();

const ANNUAL_RATE = 0.085;
const COMFORTABLE = 1.5;
const TIGHT = 1.1;

const round2 = (value) => Math.round(value * 100) / 100;
const finite = (v) => typeof v === 'number' && Number.isFinite(v);

creditRouter.post('/assessment', (req, res) => {
  const { amount, termYears, monthlyCashAvailable } = req.body ?? {};
  if (!finite(amount) || amount <= 0 || !finite(termYears) || termYears <= 0) {
    return res.status(400).json({ error: 'amount and termYears must be numbers above 0' });
  }
  if (!finite(monthlyCashAvailable) || monthlyCashAvailable < 0) {
    return res.status(400).json({ error: 'monthlyCashAvailable must be a number, 0 or more' });
  }

  const monthlyRate = ANNUAL_RATE / 12;
  const months = termYears * 12;
  const repayment = (amount * monthlyRate) / (1 - Math.pow(1 + monthlyRate, -months));
  // Rounded before the limits are applied, so floating point noise cannot flip a verdict.
  const cashCover = round2(monthlyCashAvailable / repayment);

  let verdict = 'COMFORTABLE';
  const reasonCodes = [];
  if (cashCover < TIGHT) {
    verdict = 'NOT_AFFORDABLE';
    reasonCodes.push('CASH_COVER_BELOW_1_1');
  } else if (cashCover < COMFORTABLE) {
    verdict = 'TIGHT';
  }
  res.json({ monthlyRepayment: round2(repayment), rate: ANNUAL_RATE, cashCover, verdict, reasonCodes });
});
