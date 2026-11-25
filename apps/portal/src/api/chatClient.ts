import { config } from '../config';
import type { ChatResponse } from '../types';
import { ApiError, authedFetch, continueTrace, newTraceparent } from './httpClient';
import { browserSessionId } from './session';

export interface ElicitationAnswer {
  key: string;
  action: 'accept' | 'decline';
  content?: Record<string, unknown>;
}

/** The trace of the question currently being answered.
 *
 * A consent prompt splits one question into several /chat requests -- the
 * question, then each answer. Answers continue the question's trace rather
 * than starting their own, so the agent can hang every round under the one
 * span the question opened, and the question reads as one trace in AMP. */
let questionTraceId: string | undefined;

/** A turn the agent is running in the background (`Prefer: respond-async`). */
interface TurnResponse extends Omit<ChatResponse, 'status'> {
  turn_id: string;
  status: ChatResponse['status'] | 'running';
}

/** How often to ask whether a background turn has finished. */
const POLL_INTERVAL_MS = 1500;

/** Give up on a turn after this long. The agent abandons one at ten minutes;
 * nothing legitimate comes close to two. */
const POLL_LIMIT_MS = 120_000;

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Send a message, or an answer to a form, and resolve with the finished turn.
 *
 * The turn runs in the background: the gateway in front of the agent cuts any
 * request after 15 seconds, and a turn that approves a consent and then reads
 * several accounts takes longer. So the request asks for `respond-async`, gets
 * a turn id straight back, and short polls collect the result. An agent that
 * answers with the finished turn (200) is handled too. */
export async function sendChatMessage(
  token: string,
  sessionId: string | undefined,
  message: string,
  elicitationResponse?: ElicitationAnswer,
): Promise<ChatResponse> {
  // One question, one trace. The session id is the browser's own, not the
  // agent's conversation id -- it exists from the first request and spans
  // the whole sitting, and it rides baggage so it reaches services the
  // browser never calls.
  const traceparent = traceFor(elicitationResponse);
  const traceId = traceparent.split('-')[1];
  const turn = await authedFetch<TurnResponse>(
    config.agent.chatUrl,
    token,
    {
      method: 'POST',
      headers: { Prefer: 'respond-async' },
      body: JSON.stringify({
        session_id: sessionId,
        message,
        elicitation_response: elicitationResponse,
      }),
    },
    { traceparent, sessionId: browserSessionId() },
  );
  return turn.status === 'running' ? pollTurn(token, turn.turn_id, traceId) : (turn as ChatResponse);
}

/** Poll a background turn until it finishes. Each poll continues the
 * question's trace, so the whole exchange reads as one trace. */
async function pollTurn(token: string, turnId: string, traceId: string): Promise<ChatResponse> {
  const deadline = Date.now() + POLL_LIMIT_MS;
  while (Date.now() < deadline) {
    await sleep(POLL_INTERVAL_MS);
    const turn = await authedFetch<TurnResponse>(
      `${config.agent.chatUrl}/turns/${encodeURIComponent(turnId)}`,
      token,
      { method: 'GET' },
      { traceparent: continueTrace(traceId), sessionId: browserSessionId() },
    );
    if (turn.status !== 'running') return turn as ChatResponse;
  }
  throw new ApiError(504, 'The assistant took too long to answer');
}

function traceFor(elicitationResponse: ElicitationAnswer | undefined): string {
  if (elicitationResponse && questionTraceId) {
    return continueTrace(questionTraceId);
  }
  const traceparent = newTraceparent();
  questionTraceId = traceparent.split('-')[1];
  return traceparent;
}
