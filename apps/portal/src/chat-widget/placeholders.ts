/** Placeholders for the chat input: example questions, a different one each
 * time the panel opens.
 *
 * A real question says more than a description would: it shows that this is
 * an assistant you talk to, and what it can do, in the customer's own words.
 * So each one has to be something the assistant can do today, for any
 * customer: none names a particular person another customer may not have
 * saved. The payment example names a kind of bill, the commonest thing people
 * ask a banking assistant to pay; it goes if payments are switched off
 * (MCP_READ_ONLY). */
const PLACEHOLDERS = [
  "What's my balance?",
  'How much did I spend on groceries this month?',
  'Show my last 5 transactions.',
  'When did I last get paid?',
  'What did I spend at Amazon recently?',
  'Who are my saved payees?',
  'When did I last pay my landlord?',
  'Pay my electricity bill.',
  'What loans do you offer?',
  "What's your savings interest rate?",
];

/** Where the rotation starts, so it does not always open on the same one. */
const FIRST_PLACEHOLDER = Math.floor(Math.random() * PLACEHOLDERS.length);

/** The placeholder for the nth opening of the panel. Stepping through the list
 * rather than drawing at random shows every one before any repeats, and is a
 * pure function of the count -- a random draw at render time would run twice
 * under StrictMode and lose track of what was last shown. */
export function placeholderFor(opening: number): string {
  return PLACEHOLDERS[(FIRST_PLACEHOLDER + opening) % PLACEHOLDERS.length];
}
